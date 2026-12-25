# coding:utf-8
"""M16 streaming event envelope and host/bridge interfaces (pure Python)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence, Tuple, Union

from .models import AttachmentRef, SceneCitationRef


class EventKind(Enum):
    """Supported event kinds inside a conversation response attempt."""

    USER_MESSAGE = "user_message"
    STREAM_START = "stream_start"
    DELTA = "delta"
    TOOL_CALL = "tool_call"
    TOOL_PROGRESS = "tool_progress"
    APPROVAL_REQUEST = "approval_request"
    APPROVAL_SUPERSEDE = "approval_supersede"
    CITATION_SET = "citation_set"
    ATTACHMENT_ADD = "attachment_add"
    STOP_ACK = "stop_ack"
    COMPLETE = "complete"
    ERROR = "error"


class IngestStatus(Enum):
    """Outcome of feeding one StreamEvent into ConversationCoordinator."""

    APPLIED = "applied"
    DUPLICATE = "duplicate"
    BUFFERED = "buffered"
    GAP_DETECTED = "gap_detected"
    STALE_ATTEMPT = "stale_attempt"
    STALE_GENERATION = "stale_generation"
    DELETED_CONVERSATION = "deleted_conversation"
    TERMINAL_IGNORED = "terminal_ignored"
    STOPPING_IGNORED = "stopping_ignored"
    INVALID = "invalid"


@dataclass
class StreamEvent:
    """Canonical event envelope specified by M16.2.

    The tuple ``(conversationId, messageId, attemptId)`` identifies a single
    response attempt; ``sequence`` increases monotonically starting from 1.
    """

    conversationId: str
    messageId: str
    attemptId: str
    sequence: int
    kind: str
    payload: Dict[str, Any] = field(default_factory=dict)
    generation: Optional[int] = None
    eventId: str = ""
    timestamp: Optional[float] = None

    def normalizedKind(self) -> Optional[EventKind]:
        raw = self.kind.value if isinstance(self.kind, EventKind) else str(self.kind or "").strip()
        try:
            return EventKind(raw)
        except ValueError:
            return None

    def validate(self) -> Optional[str]:
        if not self.conversationId:
            return "missing conversationId"
        if not self.messageId:
            return "missing messageId"
        if not self.attemptId:
            return "missing attemptId"
        if self.normalizedKind() is None:
            return f"unknown kind: {self.kind!r}"
        if not isinstance(self.sequence, int) or self.sequence < 0:
            return f"invalid sequence: {self.sequence!r}"
        if not isinstance(self.payload, dict):
            return "payload must be a dict"
        return None

    def toDict(self) -> Dict[str, Any]:
        kind_val = self.kind.value if isinstance(self.kind, EventKind) else str(self.kind)
        out: Dict[str, Any] = {
            "conversationId": self.conversationId,
            "messageId": self.messageId,
            "attemptId": self.attemptId,
            "sequence": int(self.sequence),
            "kind": kind_val,
            "payload": dict(self.payload),
        }
        if self.generation is not None:
            out["generation"] = int(self.generation)
        if self.eventId:
            out["eventId"] = self.eventId
        if self.timestamp is not None:
            out["timestamp"] = self.timestamp
        return out

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "StreamEvent":
        seq_raw = data.get("sequence", 0)
        try:
            seq = int(seq_raw)
        except (TypeError, ValueError):
            seq = -1
        gen_raw = data.get("generation")
        gen = int(gen_raw) if gen_raw is not None else None
        payload = data.get("payload")
        return cls(
            conversationId=str(data.get("conversationId", "")),
            messageId=str(data.get("messageId", "")),
            attemptId=str(data.get("attemptId", "")),
            sequence=seq,
            kind=str(data.get("kind", "")),
            payload=dict(payload) if isinstance(payload, dict) else {},
            generation=gen,
            eventId=str(data.get("eventId", "")),
            timestamp=data.get("timestamp"),
        )


@dataclass
class EventIngestResult:
    """Result returned by ConversationCoordinator.ingestEvent."""

    status: IngestStatus
    event: StreamEvent
    reason: str = ""
    missingRanges: List[Tuple[int, int]] = field(default_factory=list)
    replayRequested: bool = False
    drainedCount: int = 0


# ----------------------------------------------------------------------
# Host request / response payloads
# ----------------------------------------------------------------------

@dataclass
class SendRequest:
    conversationId: str
    messageId: str
    attemptId: str
    text: str
    attachments: List[AttachmentRef] = field(default_factory=list)
    generation: int = 1


@dataclass
class StopRequest:
    conversationId: str
    messageId: str
    attemptId: str
    generation: int = 1
    reason: str = "user_requested"


@dataclass
class RetryRequest:
    conversationId: str
    messageId: str
    attemptId: str
    previousAttemptId: str
    prompt: str
    generation: int = 1


@dataclass
class ReplayRequest:
    conversationId: str
    messageId: str
    attemptId: str
    fromSequence: int
    toSequence: int


@dataclass
class ApprovalDecisionRequest:
    conversationId: str
    messageId: str
    approvalId: str
    revision: int
    status: str  # "approved" | "rejected" | "cancelled" | "expired"
    reason: str = ""
    draftDiff: str = ""


@dataclass
class AttachmentResolveResult:
    ok: bool
    attachmentId: str
    previewBytes: Optional[bytes] = None
    mimeType: str = ""
    summary: str = ""
    error: str = ""


@dataclass
class CitationLocateResult:
    ok: bool
    citationId: str
    status: str = "located"  # "located" | "unavailable" | "expired" | "deleted" | "error"
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)


# ----------------------------------------------------------------------
# Injectable Host & Bridge Protocols (decoupled from M14 / M15)
# ----------------------------------------------------------------------

class PersistenceAdapter(Protocol):
    """Storage backend injected into ConversationRepository."""

    def saveSnapshot(self, snapshot: Dict[str, Any]) -> None:
        ...

    def loadSnapshot(self) -> Optional[Dict[str, Any]]:
        ...

    def deleteConversation(self, conversationId: str) -> None:
        ...


class MemoryPersistenceAdapter:
    """Default in-memory persistence adapter."""

    def __init__(self):
        self._snapshot: Optional[Dict[str, Any]] = None
        self.saveCount = 0
        self.deletedIds: List[str] = []

    def saveSnapshot(self, snapshot: Dict[str, Any]) -> None:
        self._snapshot = json.loads(json.dumps(snapshot, ensure_ascii=False))
        self.saveCount += 1

    def loadSnapshot(self) -> Optional[Dict[str, Any]]:
        if self._snapshot is None:
            return None
        return json.loads(json.dumps(self._snapshot, ensure_ascii=False))

    def deleteConversation(self, conversationId: str) -> None:
        self.deletedIds.append(conversationId)
        if self._snapshot and isinstance(self._snapshot.get("conversations"), dict):
            self._snapshot["conversations"].pop(conversationId, None)


class JsonFilePersistenceAdapter:
    """Simple JSON file persistence adapter for offline host apps and tests."""

    def __init__(self, path: Union[str, Path]):
        self.path = Path(path)

    def saveSnapshot(self, snapshot: Dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def loadSnapshot(self) -> Optional[Dict[str, Any]]:
        if not self.path.exists():
            return None
        text = self.path.read_text(encoding="utf-8")
        if not text.strip():
            return None
        data = json.loads(text)
        return data if isinstance(data, dict) else None

    def deleteConversation(self, conversationId: str) -> None:
        snap = self.loadSnapshot()
        if snap and isinstance(snap.get("conversations"), dict):
            snap["conversations"].pop(conversationId, None)
            self.saveSnapshot(snap)


class TaskCenterBridge:
    """Optional bridge interface for M14 TaskCenter without importing M14."""

    def syncTask(
        self,
        taskId: str,
        title: str,
        status: str,
        *,
        progress: Optional[float] = None,
        detail: str = "",
        conversationId: str = "",
    ) -> None:
        pass

    def cancelTask(self, taskId: str) -> bool:
        return False


class InMemoryTaskCenterBridge(TaskCenterBridge):
    """Reference M14 TaskCenter bridge for offline demos and tests."""

    def __init__(self, onCancel: Optional[Callable[[str], bool]] = None):
        self.tasks: Dict[str, Dict[str, Any]] = {}
        self._onCancel = onCancel

    def syncTask(
        self,
        taskId: str,
        title: str,
        status: str,
        *,
        progress: Optional[float] = None,
        detail: str = "",
        conversationId: str = "",
    ) -> None:
        self.tasks[taskId] = {
            "taskId": taskId,
            "title": title,
            "status": status,
            "progress": progress,
            "detail": detail,
            "conversationId": conversationId,
        }

    def cancelTask(self, taskId: str) -> bool:
        task = self.tasks.get(taskId)
        if task is not None:
            task["status"] = "cancelled"
        if self._onCancel is not None:
            return bool(self._onCancel(taskId))
        return task is not None


class SceneCitationBridge:
    """Optional bridge interface for M15 3D scene/layer/camera citation lookup."""

    def isAvailable(self) -> bool:
        return False

    def locateCitation(self, citation: SceneCitationRef) -> CitationLocateResult:
        if citation.deleted:
            return CitationLocateResult(
                ok=False,
                citationId=citation.citationId or f"cite-{citation.index}",
                status="deleted",
                message="目标资源已删除，可复制引用文本保留线索。",
            )
        if citation.expired:
            return CitationLocateResult(
                ok=False,
                citationId=citation.citationId or f"cite-{citation.index}",
                status="expired",
                message="引用已过期，可复制引用文本保留线索。",
            )
        return CitationLocateResult(
            ok=False,
            citationId=citation.citationId or f"cite-{citation.index}",
            status="unavailable",
            message="未接入三维场景宿主（M15），已降级为文本引用。",
        )


class InMemorySceneCitationBridge(SceneCitationBridge):
    """Reference M15 scene bridge simulating live/expired/deleted layers and camera state."""

    def __init__(self, projectOpen: bool = True):
        self._projectOpen = bool(projectOpen)
        self._layers: Dict[str, Dict[str, Any]] = {}
        self.locateHistory: List[Dict[str, Any]] = []

    def isAvailable(self) -> bool:
        return self._projectOpen

    def setProjectOpen(self, opened: bool) -> None:
        self._projectOpen = bool(opened)

    def registerLayer(
        self,
        sceneId: str,
        layerId: str,
        *,
        revision: int = 0,
        cameraState: Optional[Dict[str, Any]] = None,
        deleted: bool = False,
    ) -> None:
        self._layers[f"{sceneId}::{layerId}"] = {
            "sceneId": sceneId,
            "layerId": layerId,
            "revision": int(revision),
            "cameraState": dict(cameraState or {}),
            "deleted": bool(deleted),
        }

    def removeLayer(self, sceneId: str, layerId: str) -> None:
        key = f"{sceneId}::{layerId}"
        if key in self._layers:
            self._layers[key]["deleted"] = True

    def locateCitation(self, citation: SceneCitationRef) -> CitationLocateResult:
        cid = citation.citationId or f"cite-{citation.index}"
        if not self._projectOpen:
            res = CitationLocateResult(
                ok=False,
                citationId=cid,
                status="unavailable",
                message="关联工程已关闭，三维引用已降级为只读文本。",
            )
            self.locateHistory.append({"citationId": cid, "result": res})
            return res
        if citation.deleted:
            res = CitationLocateResult(
                ok=False,
                citationId=cid,
                status="deleted",
                message="引用目标已删除，可复制引用信息。",
            )
            self.locateHistory.append({"citationId": cid, "result": res})
            return res
        key = f"{citation.sceneId}::{citation.layerId}"
        info = self._layers.get(key)
        if info is None or info.get("deleted"):
            res = CitationLocateResult(
                ok=False,
                citationId=cid,
                status="deleted",
                message=f"未找到图层 {citation.layerId or citation.sceneId}，可能已被移除。",
            )
            self.locateHistory.append({"citationId": cid, "result": res})
            return res
        if citation.expired or (
            citation.revision and int(info.get("revision", 0)) > int(citation.revision)
        ):
            res = CitationLocateResult(
                ok=False,
                citationId=cid,
                status="expired",
                message=(
                    f"引用修订号已过期（引用 r{citation.revision} / 当前 r{info['revision']}），"
                    "请刷新或复制引用。"
                ),
            )
            self.locateHistory.append({"citationId": cid, "result": res})
            return res
        res = CitationLocateResult(
            ok=True,
            citationId=cid,
            status="located",
            message=f"已定位到场景 {citation.sceneId} / 图层 {citation.layerId}",
            details={
                "sceneId": citation.sceneId,
                "layerId": citation.layerId,
                "cameraState": citation.cameraState or info.get("cameraState") or {},
            },
        )
        self.locateHistory.append({"citationId": cid, "result": res})
        return res


class ConversationHostAdapter:
    """Host callback contract invoked by ConversationCoordinator.

    UI emits requests; the host decides whether and how to execute them.
    """

    def __init__(
        self,
        *,
        taskBridge: Optional[TaskCenterBridge] = None,
        sceneBridge: Optional[SceneCitationBridge] = None,
    ):
        self.taskBridge: TaskCenterBridge = taskBridge or TaskCenterBridge()
        self.sceneBridge: SceneCitationBridge = sceneBridge or SceneCitationBridge()

    def send(self, request: SendRequest) -> None:
        pass

    def stop(self, request: StopRequest) -> None:
        pass

    def retry(self, request: RetryRequest) -> None:
        pass

    def requestReplay(self, request: ReplayRequest) -> None:
        pass

    def submitApproval(self, request: ApprovalDecisionRequest) -> None:
        pass

    def resolveAttachment(self, attachment: AttachmentRef) -> AttachmentResolveResult:
        if attachment.previewText:
            return AttachmentResolveResult(
                ok=True,
                attachmentId=attachment.attachmentId,
                mimeType=attachment.mimeType,
                summary=attachment.previewText,
            )
        return AttachmentResolveResult(
            ok=True,
            attachmentId=attachment.attachmentId,
            mimeType=attachment.mimeType,
            summary=f"{attachment.name}（{attachment.mimeType}）",
        )

    def locateCitation(self, citation: SceneCitationRef) -> CitationLocateResult:
        if citation.isSceneRef:
            return self.sceneBridge.locateCitation(citation)
        if citation.deleted:
            return CitationLocateResult(
                ok=False,
                citationId=citation.citationId or f"cite-{citation.index}",
                status="deleted",
                message="文档引用已删除，可复制原文。",
            )
        if citation.expired:
            return CitationLocateResult(
                ok=False,
                citationId=citation.citationId or f"cite-{citation.index}",
                status="expired",
                message="文档引用已过期，可复制原文。",
            )
        return CitationLocateResult(
            ok=True,
            citationId=citation.citationId or f"cite-{citation.index}",
            status="located",
            message=f"已定位文档引用：{citation.source or citation.title}",
            details={"source": citation.source, "url": citation.url},
        )


class RecordingHostAdapter(ConversationHostAdapter):
    """Test/demo host adapter that records every request issued by the coordinator."""

    def __init__(
        self,
        *,
        taskBridge: Optional[TaskCenterBridge] = None,
        sceneBridge: Optional[SceneCitationBridge] = None,
    ):
        super().__init__(taskBridge=taskBridge, sceneBridge=sceneBridge)
        self.sendRequests: List[SendRequest] = []
        self.stopRequests: List[StopRequest] = []
        self.retryRequests: List[RetryRequest] = []
        self.replayRequests: List[ReplayRequest] = []
        self.approvalRequests: List[ApprovalDecisionRequest] = []
        self.attachmentBlobs: Dict[str, Tuple[bytes, str]] = {}

    def registerAttachmentBlob(self, attachmentId: str, data: bytes, mimeType: str = "image/png") -> None:
        self.attachmentBlobs[attachmentId] = (bytes(data), mimeType)

    def send(self, request: SendRequest) -> None:
        self.sendRequests.append(request)

    def stop(self, request: StopRequest) -> None:
        self.stopRequests.append(request)

    def retry(self, request: RetryRequest) -> None:
        self.retryRequests.append(request)

    def requestReplay(self, request: ReplayRequest) -> None:
        self.replayRequests.append(request)

    def submitApproval(self, request: ApprovalDecisionRequest) -> None:
        self.approvalRequests.append(request)

    def resolveAttachment(self, attachment: AttachmentRef) -> AttachmentResolveResult:
        blob = self.attachmentBlobs.get(attachment.attachmentId) or self.attachmentBlobs.get(attachment.hostRefId)
        if blob is not None:
            raw, mime = blob
            return AttachmentResolveResult(
                ok=True,
                attachmentId=attachment.attachmentId,
                previewBytes=raw,
                mimeType=mime,
                summary=attachment.previewText or f"内存附件 {attachment.name}",
            )
        return super().resolveAttachment(attachment)
