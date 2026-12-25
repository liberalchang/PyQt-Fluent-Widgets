# coding:utf-8
"""Multi-session ConversationCoordinator (pure Python, deterministic, testable)."""
from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple, Union
import uuid

from .events import (
    ApprovalDecisionRequest,
    ConversationHostAdapter,
    EventIngestResult,
    EventKind,
    IngestStatus,
    ReplayRequest,
    RetryRequest,
    SendRequest,
    StopRequest,
    StreamEvent,
)
from .models import (
    ApprovalRecord,
    AttachmentRef,
    AttemptStatus,
    ConversationMessage,
    ConversationRecord,
    ConversationState,
    MessageRole,
    ResponseAttempt,
    SceneCitationRef,
    ScrollAnchor,
    ToolCallRecord,
)
from .repository import ConversationRepository


def _genId(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


@dataclass
class CoordinatorNotification:
    """Notification emitted to view listeners (active conversation) or global listeners."""

    kind: str  # switched|state|message_added|message_updated|gap|stop_timeout|tool|approval|citation|attachment|deleted|closed
    conversationId: str
    messageId: str = ""
    attemptId: str = ""
    detail: str = ""
    data: Any = None


class ConversationCoordinator:
    """Coordinates multiple concurrent conversations, deduplication, ordering, stop/retry, and approvals.

    Key guarantees (M16.2):
    - Every event updates the target conversation in ``repository`` first.
    - View listeners only receive notifications for ``activeConversationId``.
    - Each ``(conversationId, messageId, attemptId)`` accepts strictly increasing
      sequences and at most one terminal state.
    - Duplicate sequences are ignored; out-of-order events within ``gapWindowSize``
      are buffered and drained once filled; larger gaps emit a gap notice and
      request replay once.
    - When stopping has been requested (``STOPPING``), delta text is ignored and
      late ``complete`` / ``error`` / ``stop_ack`` all settle as ``STOPPED``.
    - Retrying creates a new attempt on the same message without duplicating user
      input; late events for superseded attempts are rejected as ``STALE_ATTEMPT``.
    - Deleting a conversation invalidates its generation so stale callbacks can
      never resurrect it.
    - Approval decisions are deduplicated by ``(conversationId, approvalId, revision)``
      and stale revisions cannot be executed.
    """

    def __init__(
        self,
        repository: Optional[ConversationRepository] = None,
        host: Optional[ConversationHostAdapter] = None,
        *,
        gapWindowSize: int = 8,
        maxBufferedEvents: int = 64,
        stopTimeoutSec: float = 5.0,
        clock: Optional[Callable[[], float]] = None,
    ):
        self.repository = repository or ConversationRepository()
        self.host = host or ConversationHostAdapter()
        self.gapWindowSize = max(1, int(gapWindowSize))
        self.maxBufferedEvents = max(1, int(maxBufferedEvents))
        self.stopTimeoutSec = max(0.0, float(stopTimeoutSec))
        self._clock = clock or time.monotonic

        self._activeConversationId: Optional[str] = None
        self._viewListeners: List[Callable[[CoordinatorNotification], None]] = []
        self._globalListeners: List[Callable[[CoordinatorNotification], None]] = []

        # Per-attempt out-of-order event buffers: (convId, msgId, attemptId) -> {seq: StreamEvent}
        self._buffers: Dict[Tuple[str, str, str], Dict[int, StreamEvent]] = {}
        # Track replay requests already sent per (attemptKey, missingStart)
        self._replaySent: Set[Tuple[str, str, str, int]] = set()
        # Track stop requests sent per attemptKey (guarantee at most one stop call per attempt)
        self._stopSent: Set[Tuple[str, str, str]] = set()
        # Track approval decisions sent per (convId, approvalId, revision)
        self._approvalSubmitted: Set[Tuple[str, str, int]] = set()
        # Track stop timeout notifications already emitted per attemptKey
        self._stopTimeoutNotified: Set[Tuple[str, str, str]] = set()
        self._closed = False

    # ------------------------------------------------------------------
    # Subscriptions
    # ------------------------------------------------------------------
    def subscribeView(self, listener: Callable[[CoordinatorNotification], None]) -> None:
        """Subscribe a listener that receives notifications ONLY for the active conversation."""
        if listener not in self._viewListeners:
            self._viewListeners.append(listener)

    def unsubscribeView(self, listener: Callable[[CoordinatorNotification], None]) -> None:
        if listener in self._viewListeners:
            self._viewListeners.remove(listener)

    def subscribeAll(self, listener: Callable[[CoordinatorNotification], None]) -> None:
        """Subscribe a listener that receives notifications for ALL conversations."""
        if listener not in self._globalListeners:
            self._globalListeners.append(listener)

    def unsubscribeAll(self, listener: Callable[[CoordinatorNotification], None]) -> None:
        if listener in self._globalListeners:
            self._globalListeners.remove(listener)

    def _emit(self, note: CoordinatorNotification, *, forceView: bool = False) -> None:
        for cb in list(self._globalListeners):
            try:
                cb(note)
            except Exception:
                pass
        if forceView or note.conversationId == self._activeConversationId:
            for cb in list(self._viewListeners):
                try:
                    cb(note)
                except Exception:
                    pass

    # ------------------------------------------------------------------
    # Conversation lifecycle & switching
    # ------------------------------------------------------------------
    def activeConversationId(self) -> Optional[str]:
        return self._activeConversationId

    def activeConversation(self) -> Optional[ConversationRecord]:
        if not self._activeConversationId:
            return None
        return self.repository.getConversation(self._activeConversationId)

    def createConversation(
        self,
        title: str = "新会话",
        *,
        conversationId: Optional[str] = None,
        switchTo: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ConversationRecord:
        rec = self.repository.createConversation(
            title,
            conversationId=conversationId,
            metadata=metadata,
        )
        if switchTo or self._activeConversationId is None:
            self.switchConversation(rec.conversationId)
        return rec

    def switchConversation(
        self,
        conversationId: str,
        *,
        saveDraft: Optional[str] = None,
        saveAnchor: Optional[ScrollAnchor] = None,
        saveSelectedMessageId: Optional[str] = None,
    ) -> bool:
        """Switch the active view to ``conversationId`` without stopping background streams."""
        target = self.repository.getConversation(conversationId)
        if target is None:
            return False
        prev_id = self._activeConversationId
        if prev_id and prev_id != conversationId and self.repository.hasConversation(prev_id):
            if saveDraft is not None:
                self.repository.setDraft(prev_id, saveDraft)
            if saveAnchor is not None:
                self.repository.setScrollAnchor(prev_id, saveAnchor)
            if saveSelectedMessageId is not None:
                self.repository.setSelectedMessageId(prev_id, saveSelectedMessageId)
        self._activeConversationId = conversationId
        self.repository.clearUnread(conversationId)
        self._emit(
            CoordinatorNotification(
                kind="switched",
                conversationId=conversationId,
                detail=prev_id or "",
                data=target,
            ),
            forceView=True,
        )
        return True

    def deleteConversation(self, conversationId: str) -> bool:
        """Cancel active task, invalidate generation, drop buffers, and remove conversation."""
        rec = self.repository.getConversation(conversationId)
        if rec is None:
            return False
        if rec.state in (ConversationState.STREAMING, ConversationState.STOPPING) and rec.activeAttemptId:
            key = (conversationId, rec.activeMessageId, rec.activeAttemptId)
            if key not in self._stopSent:
                self._stopSent.add(key)
                self.host.stop(
                    StopRequest(
                        conversationId=conversationId,
                        messageId=rec.activeMessageId,
                        attemptId=rec.activeAttemptId,
                        generation=rec.generation,
                        reason="conversation_deleted",
                    )
                )
            self.host.taskBridge.cancelTask(f"{conversationId}:{rec.activeAttemptId}")
        self._purgeConversationBuffers(conversationId)
        self.repository.deleteConversation(conversationId)
        if self._activeConversationId == conversationId:
            remaining = self.repository.listConversations()
            self._activeConversationId = remaining[0].conversationId if remaining else None
        self._emit(
            CoordinatorNotification(
                kind="deleted",
                conversationId=conversationId,
                detail="conversation_deleted",
            ),
            forceView=True,
        )
        if self._activeConversationId:
            next_rec = self.repository.getConversation(self._activeConversationId)
            if next_rec is not None:
                self._emit(
                    CoordinatorNotification(
                        kind="switched",
                        conversationId=self._activeConversationId,
                        data=next_rec,
                    ),
                    forceView=True,
                )
        return True

    def _purgeConversationBuffers(self, conversationId: str) -> None:
        for key in [k for k in self._buffers if k[0] == conversationId]:
            self._buffers.pop(key, None)
        for key in [k for k in self._replaySent if k[0] == conversationId]:
            self._replaySent.discard(key)
        for key in [k for k in self._stopSent if k[0] == conversationId]:
            self._stopSent.discard(key)
        for key in [k for k in self._stopTimeoutNotified if k[0] == conversationId]:
            self._stopTimeoutNotified.discard(key)
        for key in [k for k in self._approvalSubmitted if k[0] == conversationId]:
            self._approvalSubmitted.discard(key)

    # ------------------------------------------------------------------
    # Send / Stop / Timeout / Retry
    # ------------------------------------------------------------------
    def sendMessage(
        self,
        conversationId: str,
        text: str,
        *,
        attachments: Sequence[AttachmentRef] = (),
        userMessageId: Optional[str] = None,
        assistantMessageId: Optional[str] = None,
        attemptId: Optional[str] = None,
    ) -> Optional[SendRequest]:
        rec = self.repository.getConversation(conversationId)
        if rec is None or self._closed:
            return None
        if rec.state in (ConversationState.STREAMING, ConversationState.STOPPING):
            return None
        cleaned = (text or "").strip()
        if not cleaned and not attachments:
            return None

        user_msg = self.repository.addMessage(
            conversationId,
            MessageRole.USER,
            cleaned,
            messageId=userMessageId,
            status="done",
            attachments=attachments,
        )
        if user_msg is None:
            return None
        rec.draft = ""
        rec.draftAttachments = []
        self._emit(
            CoordinatorNotification(
                kind="message_added",
                conversationId=conversationId,
                messageId=user_msg.messageId,
                data=user_msg,
            )
        )

        aid = str(attemptId or _genId("att"))
        assistant_msg = self.repository.addMessage(
            conversationId,
            MessageRole.ASSISTANT,
            "",
            messageId=assistantMessageId,
            status="streaming",
            prompt=cleaned,
        )
        if assistant_msg is None:
            return None
        att = ResponseAttempt(
            attemptId=aid,
            messageId=assistant_msg.messageId,
            prompt=cleaned,
            status=AttemptStatus.STREAMING,
            startedAt=self._clock(),
        )
        assistant_msg.attempts[aid] = att
        assistant_msg.attemptOrder.append(aid)
        assistant_msg.activeAttemptId = aid
        assistant_msg.status = "streaming"
        assistant_msg.error = ""
        assistant_msg.content = ""

        rec.activeMessageId = assistant_msg.messageId
        rec.activeAttemptId = aid
        rec.state = ConversationState.STREAMING
        rec.updatedAt = time.time()

        self._emit(
            CoordinatorNotification(
                kind="message_added",
                conversationId=conversationId,
                messageId=assistant_msg.messageId,
                attemptId=aid,
                data=assistant_msg,
            )
        )
        self._emit(
            CoordinatorNotification(
                kind="state",
                conversationId=conversationId,
                messageId=assistant_msg.messageId,
                attemptId=aid,
                data=rec.state,
            )
        )
        self.host.taskBridge.syncTask(
            f"{conversationId}:{aid}",
            f"会话 {rec.title} 生成中",
            "running",
            conversationId=conversationId,
            detail=cleaned[:60],
        )

        req = SendRequest(
            conversationId=conversationId,
            messageId=assistant_msg.messageId,
            attemptId=aid,
            text=cleaned,
            attachments=list(attachments or ()),
            generation=rec.generation,
        )
        self.host.send(req)
        return req

    def requestStop(self, conversationId: str, *, reason: str = "user_requested") -> bool:
        """Enter STOPPING and invoke ``host.stop`` strictly once for the active attempt."""
        rec = self.repository.getConversation(conversationId)
        if rec is None or rec.state != ConversationState.STREAMING or not rec.activeAttemptId:
            return False
        msg = rec.findMessage(rec.activeMessageId)
        if msg is None:
            return False
        att = msg.attempts.get(rec.activeAttemptId)
        if att is None or att.status.isTerminal or att.stopRequested:
            return False

        key = (conversationId, msg.messageId, att.attemptId)
        if key in self._stopSent:
            return False

        att.stopRequested = True
        att.stopRequestedAt = self._clock()
        att.status = AttemptStatus.STOPPING
        msg.status = "stopping"
        rec.state = ConversationState.STOPPING
        rec.updatedAt = time.time()
        self._stopSent.add(key)

        # Drop any buffered future events so stopped text cannot keep advancing
        self._buffers.pop(key, None)

        self._emit(
            CoordinatorNotification(
                kind="state",
                conversationId=conversationId,
                messageId=msg.messageId,
                attemptId=att.attemptId,
                data=rec.state,
            )
        )
        self._emit(
            CoordinatorNotification(
                kind="message_updated",
                conversationId=conversationId,
                messageId=msg.messageId,
                attemptId=att.attemptId,
                data=msg,
            )
        )
        self.host.stop(
            StopRequest(
                conversationId=conversationId,
                messageId=msg.messageId,
                attemptId=att.attemptId,
                generation=rec.generation,
                reason=reason,
            )
        )
        return True

    def checkStopTimeouts(self, now: Optional[float] = None) -> List[Tuple[str, str, str]]:
        """Detect attempts stuck in STOPPING longer than ``stopTimeoutSec``."""
        ts = self._clock() if now is None else float(now)
        timed_out: List[Tuple[str, str, str]] = []
        for rec in self.repository.listConversations():
            if rec.state != ConversationState.STOPPING or not rec.activeAttemptId:
                continue
            msg = rec.findMessage(rec.activeMessageId)
            if msg is None:
                continue
            att = msg.attempts.get(rec.activeAttemptId)
            if att is None or att.status != AttemptStatus.STOPPING or att.stopRequestedAt is None:
                continue
            if ts - att.stopRequestedAt < self.stopTimeoutSec:
                continue
            key = (rec.conversationId, msg.messageId, att.attemptId)
            att.stopTimedOut = True
            timed_out.append(key)
            if key not in self._stopTimeoutNotified:
                self._stopTimeoutNotified.add(key)
                self._emit(
                    CoordinatorNotification(
                        kind="stop_timeout",
                        conversationId=rec.conversationId,
                        messageId=msg.messageId,
                        attemptId=att.attemptId,
                        detail="停止响应超时，可解除绑定并回到空闲状态。",
                        data=att,
                    )
                )
        return timed_out

    def forceDetachStop(self, conversationId: str, *, reason: str = "停止超时，已解除绑定") -> bool:
        """Detach a timed-out STOPPING attempt and return the conversation to IDLE."""
        rec = self.repository.getConversation(conversationId)
        if rec is None or rec.state != ConversationState.STOPPING or not rec.activeAttemptId:
            return False
        msg = rec.findMessage(rec.activeMessageId)
        if msg is None:
            return False
        att = msg.attempts.get(rec.activeAttemptId)
        if att is None or att.status.isTerminal:
            return False
        self._finalizeAttempt(rec, msg, att, AttemptStatus.STOPPED, reason=reason)
        return True

    def retryMessage(
        self,
        conversationId: str,
        messageId: Optional[str] = None,
        *,
        attemptId: Optional[str] = None,
    ) -> Optional[RetryRequest]:
        """Start a new attempt for a failed or stopped message without duplicating user input."""
        rec = self.repository.getConversation(conversationId)
        if rec is None or self._closed:
            return None
        if rec.state in (ConversationState.STREAMING, ConversationState.STOPPING):
            return None

        target: Optional[ConversationMessage] = None
        if messageId:
            candidate = rec.findMessage(messageId)
            if candidate is not None and candidate.status in ("error", "stopped"):
                target = candidate
        else:
            for m in reversed(rec.messages):
                if m.role == MessageRole.ASSISTANT and m.status in ("error", "stopped"):
                    target = m
                    break
        if target is None:
            return None

        prev_attempt_id = target.activeAttemptId
        prompt = target.prompt
        if not prompt:
            idx = rec.messages.index(target)
            for prev in reversed(rec.messages[:idx]):
                if prev.role == MessageRole.USER:
                    prompt = prev.content
                    break

        new_aid = str(attemptId or _genId("att"))
        while new_aid in target.attempts:
            new_aid = _genId("att")

        new_att = ResponseAttempt(
            attemptId=new_aid,
            messageId=target.messageId,
            prompt=prompt,
            status=AttemptStatus.STREAMING,
            startedAt=self._clock(),
        )
        # Keep all previous attempts intact for audit/history!
        target.attempts[new_aid] = new_att
        target.attemptOrder.append(new_aid)
        target.activeAttemptId = new_aid
        target.status = "streaming"
        target.error = ""
        target.content = ""

        # Purge buffers of old attempt so nothing leaks into the new attempt
        if prev_attempt_id:
            self._buffers.pop((conversationId, target.messageId, prev_attempt_id), None)

        rec.activeMessageId = target.messageId
        rec.activeAttemptId = new_aid
        rec.state = ConversationState.STREAMING
        rec.updatedAt = time.time()

        self._emit(
            CoordinatorNotification(
                kind="message_updated",
                conversationId=conversationId,
                messageId=target.messageId,
                attemptId=new_aid,
                data=target,
            )
        )
        self._emit(
            CoordinatorNotification(
                kind="state",
                conversationId=conversationId,
                messageId=target.messageId,
                attemptId=new_aid,
                data=rec.state,
            )
        )
        self.host.taskBridge.syncTask(
            f"{conversationId}:{new_aid}",
            f"重试 {rec.title}",
            "running",
            conversationId=conversationId,
            detail=prompt[:60],
        )

        req = RetryRequest(
            conversationId=conversationId,
            messageId=target.messageId,
            attemptId=new_aid,
            previousAttemptId=prev_attempt_id,
            prompt=prompt,
            generation=rec.generation,
        )
        self.host.retry(req)
        return req

    # ------------------------------------------------------------------
    # Approvals (deduplicated by approvalId + revision)
    # ------------------------------------------------------------------
    def submitApprovalDecision(
        self,
        conversationId: str,
        approvalId: str,
        revision: int,
        status: str,
        reason: str = "",
        draftDiff: str = "",
    ) -> bool:
        """Submit an approval decision at most once per ``(conversationId, approvalId, revision)``."""
        rec = self.repository.getConversation(conversationId)
        if rec is None:
            return False
        rev = int(revision)
        dedup_key = (conversationId, approvalId, rev)
        if dedup_key in self._approvalSubmitted:
            return False

        latest = self.repository.findApproval(conversationId, approvalId, revision=None)
        if latest is None:
            return False
        if latest.revision != rev:
            # Stale revision: invalidate quietly and refuse host call
            old = self.repository.findApproval(conversationId, approvalId, revision=rev)
            if old is not None:
                old.superseded = True
                old.supersededByRevision = latest.revision
                old.locked = True
            return False
        if latest.locked or latest.superseded or latest.status != "pending":
            return False

        norm_status = str(status or "").strip().lower()
        if norm_status not in ("approved", "rejected", "cancelled", "expired"):
            return False

        self._approvalSubmitted.add(dedup_key)
        latest.status = norm_status
        latest.decisionReason = str(reason or "")
        if draftDiff:
            latest.draftDiff = draftDiff
        latest.locked = True

        self._emit(
            CoordinatorNotification(
                kind="approval",
                conversationId=conversationId,
                messageId=latest.messageId,
                detail=norm_status,
                data=latest,
            )
        )
        self.host.submitApproval(
            ApprovalDecisionRequest(
                conversationId=conversationId,
                messageId=latest.messageId,
                approvalId=approvalId,
                revision=rev,
                status=norm_status,
                reason=latest.decisionReason,
                draftDiff=latest.draftDiff or latest.diffText,
            )
        )
        return True

    # ------------------------------------------------------------------
    # Event Ingestion (ordering, dedup, bounded gap buffer, stop race)
    # ------------------------------------------------------------------
    def ingestEvent(self, raw_event: Union[StreamEvent, Dict[str, Any]]) -> EventIngestResult:
        event = raw_event if isinstance(raw_event, StreamEvent) else StreamEvent.fromDict(raw_event)
        err = event.validate()
        if err is not None:
            return EventIngestResult(IngestStatus.INVALID, event, reason=err)

        cid = event.conversationId
        if self.repository.isDeleted(cid):
            return EventIngestResult(
                IngestStatus.DELETED_CONVERSATION,
                event,
                reason="conversation was deleted",
            )

        rec = self.repository.getConversation(cid)
        if rec is None:
            return EventIngestResult(
                IngestStatus.INVALID,
                event,
                reason=f"unknown conversationId: {cid}",
            )

        if event.generation is not None and event.generation != rec.generation:
            return EventIngestResult(
                IngestStatus.STALE_GENERATION,
                event,
                reason=f"expected generation {rec.generation}, got {event.generation}",
            )

        kind = event.normalizedKind()
        assert kind is not None

        # User message event creates/ensures user record directly
        if kind == EventKind.USER_MESSAGE:
            text = str(event.payload.get("text", ""))
            atts = [
                a if isinstance(a, AttachmentRef) else AttachmentRef.fromDict(a)
                for a in (event.payload.get("attachments") or [])
            ]
            msg = self.repository.addMessage(
                cid,
                MessageRole.USER,
                text,
                messageId=event.messageId,
                status="done",
                attachments=atts,
            )
            if msg is not None:
                self._emit(
                    CoordinatorNotification(
                        kind="message_added",
                        conversationId=cid,
                        messageId=msg.messageId,
                        data=msg,
                    )
                )
            return EventIngestResult(IngestStatus.APPLIED, event)

        # Ensure message & attempt exist (allow replay without pre-calling sendMessage)
        msg = rec.findMessage(event.messageId)
        if msg is None:
            msg = self.repository.addMessage(
                cid,
                MessageRole.ASSISTANT,
                "",
                messageId=event.messageId,
                status="streaming",
                prompt=str(event.payload.get("prompt", "")),
            )
            assert msg is not None
            self._emit(
                CoordinatorNotification(
                    kind="message_added",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=event.attemptId,
                    data=msg,
                )
            )

        # Reject events belonging to a superseded attempt
        if msg.activeAttemptId and msg.activeAttemptId != event.attemptId:
            return EventIngestResult(
                IngestStatus.STALE_ATTEMPT,
                event,
                reason=f"active attempt is {msg.activeAttemptId}, got {event.attemptId}",
            )

        att = msg.attempts.get(event.attemptId)
        if att is None:
            att = ResponseAttempt(
                attemptId=event.attemptId,
                messageId=msg.messageId,
                prompt=str(event.payload.get("prompt", msg.prompt)),
                status=AttemptStatus.STREAMING,
                startedAt=self._clock(),
            )
            msg.attempts[event.attemptId] = att
            msg.attemptOrder.append(event.attemptId)
            msg.activeAttemptId = event.attemptId
            msg.status = "streaming"
            rec.activeMessageId = msg.messageId
            rec.activeAttemptId = event.attemptId
            rec.state = ConversationState.STREAMING
            self._emit(
                CoordinatorNotification(
                    kind="state",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    data=rec.state,
                )
            )

        if att.status.isTerminal:
            return EventIngestResult(
                IngestStatus.TERMINAL_IGNORED,
                event,
                reason=f"attempt already terminal: {att.status.value}",
            )

        # Stop-race check BEFORE buffering/sequencing so late completion settles as STOPPED
        if att.stopRequested or att.status == AttemptStatus.STOPPING:
            if kind == EventKind.DELTA:
                return EventIngestResult(
                    IngestStatus.STOPPING_IGNORED,
                    event,
                    reason="stop already requested; ignoring delta",
                )
            if kind in (EventKind.STOP_ACK, EventKind.COMPLETE, EventKind.ERROR):
                stop_reason = str(
                    event.payload.get("reason")
                    or ("已按停止请求收尾" if kind != EventKind.STOP_ACK else "")
                )
                self._finalizeAttempt(rec, msg, att, AttemptStatus.STOPPED, reason=stop_reason)
                return EventIngestResult(
                    IngestStatus.APPLIED,
                    event,
                    reason=f"settled as stopped on {kind.value}",
                )

        # Sequence validation for ordered stream events
        seq = int(event.sequence)
        if seq > 0:
            if seq <= att.lastSequence:
                return EventIngestResult(
                    IngestStatus.DUPLICATE,
                    event,
                    reason=f"sequence {seq} <= lastSequence {att.lastSequence}",
                )
            expected = att.lastSequence + 1
            if seq > expected:
                return self._handleGap(rec, msg, att, event, expected)

        # Apply event directly and drain any consecutive buffered events
        self._applyEvent(rec, msg, att, event, kind)
        if seq > att.lastSequence:
            att.lastSequence = seq

        drained = self._drainBuffer(rec, msg, att)
        return EventIngestResult(
            IngestStatus.APPLIED,
            event,
            drainedCount=drained,
        )

    def _handleGap(
        self,
        rec: ConversationRecord,
        msg: ConversationMessage,
        att: ResponseAttempt,
        event: StreamEvent,
        expected: int,
    ) -> EventIngestResult:
        key = (rec.conversationId, msg.messageId, att.attemptId)
        buf = self._buffers.setdefault(key, {})
        seq = int(event.sequence)
        if seq in buf:
            return EventIngestResult(
                IngestStatus.DUPLICATE,
                event,
                reason=f"sequence {seq} already buffered",
            )

        gap_size = seq - expected
        if gap_size > self.gapWindowSize or len(buf) >= self.maxBufferedEvents:
            missing_end = seq - 1
            missing_range = (expected, missing_end)
            if missing_range not in att.missingSequences:
                att.missingSequences.append(missing_range)
            replay_key = (rec.conversationId, msg.messageId, att.attemptId, expected)
            replay_requested = False
            if replay_key not in self._replaySent:
                self._replaySent.add(replay_key)
                replay_requested = True
                self.host.requestReplay(
                    ReplayRequest(
                        conversationId=rec.conversationId,
                        messageId=msg.messageId,
                        attemptId=att.attemptId,
                        fromSequence=expected,
                        toSequence=missing_end,
                    )
                )
            self._emit(
                CoordinatorNotification(
                    kind="gap",
                    conversationId=rec.conversationId,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    detail=f"缺失事件序号 {expected}..{missing_end}",
                    data=missing_range,
                )
            )
            return EventIngestResult(
                IngestStatus.GAP_DETECTED,
                event,
                reason=f"gap {expected}..{missing_end} exceeds window {self.gapWindowSize}",
                missingRanges=[missing_range],
                replayRequested=replay_requested,
            )

        buf[seq] = event
        return EventIngestResult(
            IngestStatus.BUFFERED,
            event,
            reason=f"waiting for sequence {expected}, buffered {seq}",
            missingRanges=[(expected, seq - 1)],
        )

    def _drainBuffer(
        self,
        rec: ConversationRecord,
        msg: ConversationMessage,
        att: ResponseAttempt,
    ) -> int:
        key = (rec.conversationId, msg.messageId, att.attemptId)
        buf = self._buffers.get(key)
        if not buf:
            return 0
        drained = 0
        while not att.status.isTerminal and not att.stopRequested:
            nxt = att.lastSequence + 1
            ev = buf.pop(nxt, None)
            if ev is None:
                break
            kind = ev.normalizedKind()
            if kind is None:
                continue
            self._applyEvent(rec, msg, att, ev, kind)
            att.lastSequence = nxt
            drained += 1
        if not buf:
            self._buffers.pop(key, None)
        return drained

    def _applyEvent(
        self,
        rec: ConversationRecord,
        msg: ConversationMessage,
        att: ResponseAttempt,
        event: StreamEvent,
        kind: EventKind,
    ) -> None:
        payload = event.payload
        cid = rec.conversationId

        if kind == EventKind.STREAM_START:
            msg.status = "streaming"
            att.status = AttemptStatus.STREAMING
            rec.state = ConversationState.STREAMING
            rec.activeMessageId = msg.messageId
            rec.activeAttemptId = att.attemptId
            self._emit(
                CoordinatorNotification(
                    kind="state",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    data=rec.state,
                )
            )
            return

        if kind == EventKind.DELTA:
            chunk = str(payload.get("text", ""))
            att.content += chunk
            msg.content = att.content
            rec.updatedAt = time.time()
            if cid != self._activeConversationId:
                rec.unreadCount += 1
            self._emit(
                CoordinatorNotification(
                    kind="message_updated",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    detail="delta",
                    data=msg,
                )
            )
            return

        if kind == EventKind.TOOL_CALL:
            call_id = str(payload.get("callId") or _genId("tool"))
            tc = ToolCallRecord(
                callId=call_id,
                toolName=str(payload.get("toolName", "tool")),
                status=str(payload.get("status", "running")),
                arguments=payload.get("arguments"),
                result=payload.get("result"),
                error=str(payload.get("error", "")),
                durationMs=payload.get("durationMs"),
                progress=payload.get("progress"),
                progressText=str(payload.get("progressText", "")),
                messageId=msg.messageId,
                attemptId=att.attemptId,
            )
            self.repository.upsertToolCall(cid, msg.messageId, tc)
            self.host.taskBridge.syncTask(
                f"{cid}:tool:{call_id}",
                tc.toolName,
                tc.status,
                progress=tc.progress,
                detail=tc.progressText or tc.error,
                conversationId=cid,
            )
            self._emit(
                CoordinatorNotification(
                    kind="tool",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    data=tc,
                )
            )
            return

        if kind == EventKind.TOOL_PROGRESS:
            call_id = str(payload.get("callId", ""))
            tc = self.repository.findToolCall(cid, call_id)
            if tc is None:
                tc = ToolCallRecord(
                    callId=call_id or _genId("tool"),
                    toolName=str(payload.get("toolName", "tool")),
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                )
            if "status" in payload:
                tc.status = str(payload["status"])
            if "progress" in payload:
                tc.progress = payload["progress"]
            if "progressText" in payload:
                tc.progressText = str(payload["progressText"])
            if "outputChunk" in payload:
                prev = "" if tc.result is None else str(tc.result)
                tc.result = prev + str(payload["outputChunk"])
            if "result" in payload:
                tc.result = payload["result"]
            if "error" in payload:
                tc.error = str(payload["error"])
            if "durationMs" in payload:
                tc.durationMs = payload["durationMs"]
            self.repository.upsertToolCall(cid, msg.messageId, tc)
            self.host.taskBridge.syncTask(
                f"{cid}:tool:{tc.callId}",
                tc.toolName,
                tc.status,
                progress=tc.progress,
                detail=tc.progressText or tc.error,
                conversationId=cid,
            )
            self._emit(
                CoordinatorNotification(
                    kind="tool",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    data=tc,
                )
            )
            return

        if kind == EventKind.APPROVAL_REQUEST:
            aid = str(payload.get("approvalId") or _genId("ap"))
            rev = int(payload.get("revision", 1) or 1)
            ap = ApprovalRecord(
                approvalId=aid,
                revision=rev,
                title=str(payload.get("title", "变更审批")),
                description=str(payload.get("description", "")),
                riskLevel=str(payload.get("riskLevel", "medium")),
                details=str(payload.get("details", "")),
                diffText=str(payload.get("diffText", payload.get("diff", ""))),
                draftDiff=str(payload.get("draftDiff", "")),
                status="pending",
                messageId=msg.messageId,
                callId=str(payload.get("callId", "")),
                metadata=dict(payload.get("metadata") or {}),
            )
            self.repository.upsertApproval(cid, msg.messageId, ap)
            self._emit(
                CoordinatorNotification(
                    kind="approval",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    data=ap,
                )
            )
            return

        if kind == EventKind.APPROVAL_SUPERSEDE:
            aid = str(payload.get("approvalId", ""))
            new_rev = int(payload.get("newRevision", 0) or 0)
            for m in rec.messages:
                for prev in m.approvals:
                    if prev.approvalId == aid and (not new_rev or prev.revision < new_rev):
                        prev.superseded = True
                        prev.supersededByRevision = new_rev or prev.revision + 1
                        if not prev.locked and prev.status == "pending":
                            prev.status = "cancelled"
                            prev.decisionReason = f"修订号已更新至 r{prev.supersededByRevision}"
                            prev.locked = True
                        self._emit(
                            CoordinatorNotification(
                                kind="approval",
                                conversationId=cid,
                                messageId=m.messageId,
                                detail="superseded",
                                data=prev,
                            )
                        )
            return

        if kind == EventKind.CITATION_SET:
            items = [
                c if isinstance(c, SceneCitationRef) else SceneCitationRef.fromDict(c)
                for c in (payload.get("citations") or [])
            ]
            msg.citations = items
            self._emit(
                CoordinatorNotification(
                    kind="citation",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    data=items,
                )
            )
            self._emit(
                CoordinatorNotification(
                    kind="message_updated",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    detail="citations",
                    data=msg,
                )
            )
            return

        if kind == EventKind.ATTACHMENT_ADD:
            raw_att = payload.get("attachment") or payload
            if isinstance(raw_att, dict):
                att_ref = AttachmentRef.fromDict(raw_att)
            elif isinstance(raw_att, AttachmentRef):
                att_ref = raw_att
            else:
                return
            msg.attachments.append(att_ref)
            self._emit(
                CoordinatorNotification(
                    kind="attachment",
                    conversationId=cid,
                    messageId=msg.messageId,
                    attemptId=att.attemptId,
                    data=att_ref,
                )
            )
            return

        if kind == EventKind.COMPLETE:
            self._finalizeAttempt(rec, msg, att, AttemptStatus.DONE)
            return

        if kind == EventKind.STOP_ACK:
            self._finalizeAttempt(
                rec,
                msg,
                att,
                AttemptStatus.STOPPED,
                reason=str(payload.get("reason", "")),
            )
            return

        if kind == EventKind.ERROR:
            self._finalizeAttempt(
                rec,
                msg,
                att,
                AttemptStatus.ERROR,
                error=str(payload.get("error", payload.get("reason", "未知错误"))),
            )

    def _finalizeAttempt(
        self,
        rec: ConversationRecord,
        msg: ConversationMessage,
        att: ResponseAttempt,
        status: AttemptStatus,
        *,
        error: str = "",
        reason: str = "",
    ) -> None:
        att.status = status
        att.endedAt = self._clock()
        if error:
            att.error = error
        if reason:
            att.metadata["stopReason"] = reason

        msg.status = status.value
        msg.error = error if status == AttemptStatus.ERROR else ""

        key = (rec.conversationId, msg.messageId, att.attemptId)
        self._buffers.pop(key, None)

        if rec.activeAttemptId == att.attemptId:
            rec.activeAttemptId = ""
            rec.activeMessageId = ""
        rec.state = ConversationState.ERROR if status == AttemptStatus.ERROR else ConversationState.IDLE
        rec.updatedAt = time.time()

        task_status = {
            AttemptStatus.DONE: "succeeded",
            AttemptStatus.STOPPED: "cancelled",
            AttemptStatus.ERROR: "failed",
        }.get(status, "cancelled")
        self.host.taskBridge.syncTask(
            f"{rec.conversationId}:{att.attemptId}",
            f"会话 {rec.title}",
            task_status,
            progress=1.0 if status == AttemptStatus.DONE else None,
            detail=error or reason,
            conversationId=rec.conversationId,
        )

        self._emit(
            CoordinatorNotification(
                kind="message_updated",
                conversationId=rec.conversationId,
                messageId=msg.messageId,
                attemptId=att.attemptId,
                detail=status.value,
                data=msg,
            )
        )
        self._emit(
            CoordinatorNotification(
                kind="state",
                conversationId=rec.conversationId,
                messageId=msg.messageId,
                attemptId=att.attemptId,
                data=rec.state,
            )
        )

    def close(self) -> None:
        """Cancel any active streams and detach listeners cleanly."""
        if self._closed:
            return
        self._closed = True
        for rec in self.repository.listConversations():
            if rec.state in (ConversationState.STREAMING, ConversationState.STOPPING) and rec.activeAttemptId:
                key = (rec.conversationId, rec.activeMessageId, rec.activeAttemptId)
                if key not in self._stopSent:
                    self._stopSent.add(key)
                    self.host.stop(
                        StopRequest(
                            conversationId=rec.conversationId,
                            messageId=rec.activeMessageId,
                            attemptId=rec.activeAttemptId,
                            generation=rec.generation,
                            reason="coordinator_closed",
                        )
                    )
        self._buffers.clear()
        self._emit(
            CoordinatorNotification(kind="closed", conversationId=self._activeConversationId or ""),
            forceView=True,
        )
        self._viewListeners.clear()
        self._globalListeners.clear()
