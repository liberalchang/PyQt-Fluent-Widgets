# coding:utf-8
"""In-memory ConversationRepository with injectable PersistenceAdapter."""
from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional, Sequence
import uuid

from .events import PersistenceAdapter
from .models import (
    ApprovalRecord,
    AttachmentRef,
    ConversationMessage,
    ConversationRecord,
    ConversationState,
    MessageRole,
    SceneCitationRef,
    ScrollAnchor,
    ToolCallRecord,
)


def _newId(prefix: str = "id") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


class ConversationRepository:
    """Authoritative store for conversations, drafts, scroll anchors, tools, and approvals.

    Default backend is in-memory. Applications may inject any ``PersistenceAdapter``
    for disk/database storage, export, and custom deletion policies.
    """

    def __init__(self, persistence: Optional[PersistenceAdapter] = None):
        self._persistence = persistence
        self._conversations: Dict[str, ConversationRecord] = {}
        self._order: List[str] = []
        self._deletedGenerations: Dict[str, int] = {}
        self._observers: List[Callable[[str, str], None]] = []

    def setPersistence(self, persistence: Optional[PersistenceAdapter]) -> None:
        self._persistence = persistence

    def addObserver(self, callback: Callable[[str, str], None]) -> None:
        """Register observer ``(conversationId, reason)``."""
        if callback not in self._observers:
            self._observers.append(callback)

    def removeObserver(self, callback: Callable[[str, str], None]) -> None:
        if callback in self._observers:
            self._observers.remove(callback)

    def _notify(self, conversationId: str, reason: str) -> None:
        for cb in list(self._observers):
            try:
                cb(conversationId, reason)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Lifecycle / CRUD
    # ------------------------------------------------------------------
    def createConversation(
        self,
        title: str = "新会话",
        *,
        conversationId: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ConversationRecord:
        cid = str(conversationId or _newId("conv"))
        if cid in self._conversations and not self._conversations[cid].deleted:
            return self._conversations[cid]
        prev_gen = self._deletedGenerations.pop(cid, 0)
        now = time.time()
        record = ConversationRecord(
            conversationId=cid,
            title=str(title or "新会话"),
            generation=prev_gen + 1,
            state=ConversationState.IDLE,
            createdAt=now,
            updatedAt=now,
            metadata=dict(metadata or {}),
        )
        self._conversations[cid] = record
        if cid not in self._order:
            self._order.append(cid)
        self._notify(cid, "created")
        return record

    def getConversation(self, conversationId: str) -> Optional[ConversationRecord]:
        rec = self._conversations.get(conversationId)
        if rec is None or rec.deleted:
            return None
        return rec

    def hasConversation(self, conversationId: str) -> bool:
        return self.getConversation(conversationId) is not None

    def isDeleted(self, conversationId: str) -> bool:
        if conversationId in self._deletedGenerations:
            return True
        rec = self._conversations.get(conversationId)
        return rec is not None and rec.deleted

    def generationOf(self, conversationId: str) -> Optional[int]:
        rec = self._conversations.get(conversationId)
        if rec is not None and not rec.deleted:
            return rec.generation
        if conversationId in self._deletedGenerations:
            return self._deletedGenerations[conversationId]
        return None

    def listConversations(self) -> List[ConversationRecord]:
        out: List[ConversationRecord] = []
        for cid in self._order:
            rec = self._conversations.get(cid)
            if rec is not None and not rec.deleted:
                out.append(rec)
        return out

    def renameConversation(self, conversationId: str, title: str) -> bool:
        rec = self.getConversation(conversationId)
        if rec is None:
            return False
        rec.title = str(title or rec.title)
        rec.updatedAt = time.time()
        self._notify(conversationId, "renamed")
        return True

    def deleteConversation(self, conversationId: str) -> Optional[int]:
        """Mark conversation deleted, bump tombstone generation, and notify persistence.

        Returns the invalidated generation number, or None if unknown.
        """
        rec = self._conversations.pop(conversationId, None)
        if rec is None:
            if conversationId in self._deletedGenerations:
                return self._deletedGenerations[conversationId]
            return None
        rec.deleted = True
        invalidated_gen = rec.generation
        rec.generation += 1
        self._deletedGenerations[conversationId] = rec.generation
        if conversationId in self._order:
            self._order.remove(conversationId)
        if self._persistence is not None:
            self._persistence.deleteConversation(conversationId)
        self._notify(conversationId, "deleted")
        return invalidated_gen

    # ------------------------------------------------------------------
    # Draft, selection & scroll anchor
    # ------------------------------------------------------------------
    def setDraft(self, conversationId: str, text: str) -> bool:
        rec = self.getConversation(conversationId)
        if rec is None:
            return False
        rec.draft = "" if text is None else str(text)
        return True

    def getDraft(self, conversationId: str) -> str:
        rec = self.getConversation(conversationId)
        return rec.draft if rec is not None else ""

    def setDraftAttachments(
        self,
        conversationId: str,
        attachments: Sequence[AttachmentRef],
    ) -> bool:
        rec = self.getConversation(conversationId)
        if rec is None:
            return False
        rec.draftAttachments = list(attachments or ())
        return True

    def getDraftAttachments(self, conversationId: str) -> List[AttachmentRef]:
        rec = self.getConversation(conversationId)
        return list(rec.draftAttachments) if rec is not None else []

    def setSelectedMessageId(self, conversationId: str, messageId: str) -> bool:
        rec = self.getConversation(conversationId)
        if rec is None:
            return False
        rec.selectedMessageId = str(messageId or "")
        return True

    def getSelectedMessageId(self, conversationId: str) -> str:
        rec = self.getConversation(conversationId)
        return rec.selectedMessageId if rec is not None else ""

    def setScrollAnchor(self, conversationId: str, anchor: ScrollAnchor) -> bool:
        rec = self.getConversation(conversationId)
        if rec is None:
            return False
        rec.scrollAnchor = ScrollAnchor(
            messageId=str(anchor.messageId or ""),
            offsetPx=int(anchor.offsetPx),
            followBottom=bool(anchor.followBottom),
        )
        return True

    def getScrollAnchor(self, conversationId: str) -> ScrollAnchor:
        rec = self.getConversation(conversationId)
        if rec is None:
            return ScrollAnchor()
        return ScrollAnchor(
            messageId=rec.scrollAnchor.messageId,
            offsetPx=rec.scrollAnchor.offsetPx,
            followBottom=rec.scrollAnchor.followBottom,
        )

    def clearUnread(self, conversationId: str) -> None:
        rec = self.getConversation(conversationId)
        if rec is not None:
            rec.unreadCount = 0

    # ------------------------------------------------------------------
    # Messages, tools, approvals, citations
    # ------------------------------------------------------------------
    def getMessages(self, conversationId: str) -> List[ConversationMessage]:
        rec = self.getConversation(conversationId)
        return list(rec.messages) if rec is not None else []

    def getMessage(self, conversationId: str, messageId: str) -> Optional[ConversationMessage]:
        rec = self.getConversation(conversationId)
        return rec.findMessage(messageId) if rec is not None else None

    def addMessage(
        self,
        conversationId: str,
        role: MessageRole,
        content: str = "",
        *,
        messageId: Optional[str] = None,
        status: str = "done",
        error: str = "",
        prompt: str = "",
        attachments: Sequence[AttachmentRef] = (),
        citations: Sequence[SceneCitationRef] = (),
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[ConversationMessage]:
        rec = self.getConversation(conversationId)
        if rec is None:
            return None
        mid = str(messageId or _newId("msg"))
        existing = rec.findMessage(mid)
        if existing is not None:
            return existing
        msg = ConversationMessage(
            messageId=mid,
            conversationId=conversationId,
            role=role,
            content=str(content or ""),
            status=str(status or "done"),
            error=str(error or ""),
            prompt=str(prompt or ""),
            attachments=list(attachments or ()),
            citations=list(citations or ()),
            metadata=dict(metadata or {}),
        )
        rec.messages.append(msg)
        rec.updatedAt = time.time()
        self._notify(conversationId, "message_added")
        return msg

    def upsertToolCall(
        self,
        conversationId: str,
        messageId: str,
        record: ToolCallRecord,
    ) -> Optional[ToolCallRecord]:
        msg = self.getMessage(conversationId, messageId)
        if msg is None:
            return None
        for idx, existing in enumerate(msg.toolCalls):
            if existing.callId == record.callId:
                msg.toolCalls[idx] = record
                self._notify(conversationId, "tool_updated")
                return record
        msg.toolCalls.append(record)
        self._notify(conversationId, "tool_updated")
        return record

    def findToolCall(self, conversationId: str, callId: str) -> Optional[ToolCallRecord]:
        rec = self.getConversation(conversationId)
        if rec is None:
            return None
        for msg in rec.messages:
            for tc in msg.toolCalls:
                if tc.callId == callId:
                    return tc
        return None

    def upsertApproval(
        self,
        conversationId: str,
        messageId: str,
        record: ApprovalRecord,
    ) -> Optional[ApprovalRecord]:
        msg = self.getMessage(conversationId, messageId)
        if msg is None:
            return None
        for idx, existing in enumerate(msg.approvals):
            if existing.approvalId == record.approvalId and existing.revision == record.revision:
                msg.approvals[idx] = record
                self._notify(conversationId, "approval_updated")
                return record
        # Supersede any older revision for the same approvalId in this conversation
        rec = self.getConversation(conversationId)
        if rec is not None:
            for m in rec.messages:
                for prev in m.approvals:
                    if prev.approvalId == record.approvalId and prev.revision < record.revision:
                        prev.superseded = True
                        prev.supersededByRevision = record.revision
                        if not prev.locked and prev.status == "pending":
                            prev.status = "cancelled"
                            prev.decisionReason = f"已被修订版本 r{record.revision} 取代"
                            prev.locked = True
        msg.approvals.append(record)
        self._notify(conversationId, "approval_updated")
        return record

    def findApproval(
        self,
        conversationId: str,
        approvalId: str,
        revision: Optional[int] = None,
    ) -> Optional[ApprovalRecord]:
        rec = self.getConversation(conversationId)
        if rec is None:
            return None
        matches: List[ApprovalRecord] = []
        for msg in rec.messages:
            for ap in msg.approvals:
                if ap.approvalId == approvalId:
                    if revision is not None:
                        if ap.revision == int(revision):
                            return ap
                    else:
                        matches.append(ap)
        if not matches:
            return None
        matches.sort(key=lambda item: item.revision, reverse=True)
        return matches[0]

    def listToolCalls(self, conversationId: str) -> List[ToolCallRecord]:
        rec = self.getConversation(conversationId)
        if rec is None:
            return []
        out: List[ToolCallRecord] = []
        for msg in rec.messages:
            out.extend(msg.toolCalls)
        return out

    def listApprovals(self, conversationId: str) -> List[ApprovalRecord]:
        rec = self.getConversation(conversationId)
        if rec is None:
            return []
        out: List[ApprovalRecord] = []
        for msg in rec.messages:
            out.extend(msg.approvals)
        return out

    def listCitations(self, conversationId: str) -> List[SceneCitationRef]:
        rec = self.getConversation(conversationId)
        if rec is None:
            return []
        out: List[SceneCitationRef] = []
        for msg in rec.messages:
            out.extend(msg.citations)
        return out

    def listAttachments(self, conversationId: str) -> List[AttachmentRef]:
        rec = self.getConversation(conversationId)
        if rec is None:
            return []
        out: List[AttachmentRef] = []
        for msg in rec.messages:
            out.extend(msg.attachments)
        out.extend(rec.draftAttachments)
        return out

    # ------------------------------------------------------------------
    # Snapshot / Persistence (reopening never re-executes historical tools)
    # ------------------------------------------------------------------
    def exportSnapshot(self) -> Dict[str, Any]:
        return {
            "version": 1,
            "order": list(self._order),
            "deletedGenerations": dict(self._deletedGenerations),
            "conversations": {
                cid: rec.toDict()
                for cid, rec in self._conversations.items()
                if not rec.deleted
            },
        }

    def importSnapshot(
        self,
        snapshot: Dict[str, Any],
        *,
        markHistoricalTools: bool = True,
        resetActiveStreams: bool = True,
    ) -> int:
        """Restore conversations from a snapshot dict.

        By default, historical tool calls are tagged ``historical=True`` and
        unfinished streams are finalized as ``stopped`` so reopening never
        re-executes historical tool calls or strands the UI in STREAMING.
        """
        if not isinstance(snapshot, dict):
            return 0
        self._conversations.clear()
        self._order.clear()
        self._deletedGenerations = {
            str(k): int(v) for k, v in (snapshot.get("deletedGenerations") or {}).items()
        }
        raw_convs = snapshot.get("conversations") or {}
        raw_order = snapshot.get("order") or list(raw_convs.keys())
        restored = 0
        for cid in raw_order:
            data = raw_convs.get(cid)
            if not isinstance(data, dict):
                continue
            rec = ConversationRecord.fromDict(data)
            if rec.deleted:
                continue
            if resetActiveStreams and rec.state in (ConversationState.STREAMING, ConversationState.STOPPING):
                rec.state = ConversationState.IDLE
                rec.activeMessageId = ""
                rec.activeAttemptId = ""
                for msg in rec.messages:
                    if msg.status in ("streaming", "stopping"):
                        msg.status = "stopped"
                    for att in msg.attempts.values():
                        if att.status.value in ("streaming", "stopping"):
                            att.status = att.status.STOPPED
            if markHistoricalTools:
                for msg in rec.messages:
                    for tc in msg.toolCalls:
                        tc.historical = True
                        if tc.status in ("pending", "running"):
                            tc.status = "cancelled"
                            if not tc.error:
                                tc.error = "会话重新打开，未重执行历史工具调用"
            self._conversations[rec.conversationId] = rec
            if rec.conversationId not in self._order:
                self._order.append(rec.conversationId)
            restored += 1
        self._notify("", "snapshot_loaded")
        return restored

    def saveToPersistence(self) -> bool:
        if self._persistence is None:
            return False
        self._persistence.saveSnapshot(self.exportSnapshot())
        return True

    def loadFromPersistence(
        self,
        *,
        markHistoricalTools: bool = True,
        resetActiveStreams: bool = True,
    ) -> int:
        if self._persistence is None:
            return 0
        snap = self._persistence.loadSnapshot()
        if snap is None:
            return 0
        return self.importSnapshot(
            snap,
            markHistoricalTools=markHistoricalTools,
            resetActiveStreams=resetActiveStreams,
        )
