# coding:utf-8
"""M16 data models for multi-session AI conversations (pure Python, no Qt required)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import time
from typing import Any, Dict, List, Optional


class ConversationState(Enum):
    """Lifecycle state for a single conversation (aligned with M8 AssistantState)."""

    IDLE = "idle"
    STREAMING = "streaming"
    STOPPING = "stopping"
    ERROR = "error"


class MessageRole(Enum):
    """Message role (aligned with M8 AssistantMessageRole)."""

    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"
    SYSTEM = "system"


class AttemptStatus(Enum):
    """Terminal and non-terminal states of a single response attempt."""

    STREAMING = "streaming"
    STOPPING = "stopping"
    DONE = "done"
    STOPPED = "stopped"
    ERROR = "error"

    @property
    def isTerminal(self) -> bool:
        return self in (AttemptStatus.DONE, AttemptStatus.STOPPED, AttemptStatus.ERROR)


def _now() -> float:
    return time.time()


def formatByteSize(sizeBytes: int) -> str:
    """Format byte count into a compact human-readable string."""
    size = max(0, int(sizeBytes))
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024.0:.1f} KB"
    if size < 1024 * 1024 * 1024:
        return f"{size / (1024.0 * 1024.0):.1f} MB"
    return f"{size / (1024.0 * 1024.0 * 1024.0):.2f} GB"


@dataclass
class AttachmentRef:
    """Reference to an attachment owned by the host application."""

    attachmentId: str
    name: str
    mimeType: str = "application/octet-stream"
    sizeBytes: int = 0
    hostRefId: str = ""
    kind: str = "file"  # "file" | "image" | "layer" | "data"
    previewText: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def toDict(self) -> Dict[str, Any]:
        return {
            "attachmentId": self.attachmentId,
            "name": self.name,
            "mimeType": self.mimeType,
            "sizeBytes": int(self.sizeBytes),
            "hostRefId": self.hostRefId,
            "kind": self.kind,
            "previewText": self.previewText,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "AttachmentRef":
        return cls(
            attachmentId=str(data.get("attachmentId", "")),
            name=str(data.get("name", "")),
            mimeType=str(data.get("mimeType", "application/octet-stream")),
            sizeBytes=int(data.get("sizeBytes", 0) or 0),
            hostRefId=str(data.get("hostRefId", "")),
            kind=str(data.get("kind", "file")),
            previewText=str(data.get("previewText", "")),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class SceneCitationRef:
    """Citation item supporting both documents and M15 3D scene/layer/camera references."""

    index: int
    title: str
    citationId: str = ""
    source: str = ""
    snippet: str = ""
    url: str = ""
    kind: str = "doc"  # "doc" | "file" | "scene" | "layer"
    sceneId: str = ""
    layerId: str = ""
    cameraState: Optional[Dict[str, Any]] = None
    revision: int = 0
    expired: bool = False
    deleted: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def isSceneRef(self) -> bool:
        return self.kind in ("scene", "layer") or bool(self.sceneId or self.layerId)

    def formatCopyText(self) -> str:
        """Return a stable, plain-text copy representation even if the host target is unavailable."""
        parts = [f"[{self.index}] {self.title}"]
        if self.source:
            parts.append(f"来源: {self.source}")
        if self.sceneId:
            parts.append(f"场景: {self.sceneId}")
        if self.layerId:
            parts.append(f"图层: {self.layerId}")
        if self.cameraState:
            parts.append(f"相机: {self.cameraState}")
        if self.url:
            parts.append(f"链接: {self.url}")
        if self.snippet:
            parts.append(f"摘要: {self.snippet}")
        if self.deleted:
            parts.append("状态: 目标已删除")
        elif self.expired:
            parts.append("状态: 引用已过期")
        return "\n".join(parts)

    def toCitationItem(self):
        """Convert to M8 CitationItem lazily without hard-importing Qt widgets."""
        from ..widgets.ai_cards import CitationItem

        return CitationItem(
            index=self.index,
            title=self.title,
            source=self.source or self.sceneId or self.layerId,
            snippet=self.snippet,
            url=self.url,
            id=self.citationId or f"cite-{self.index}",
            data=self,
        )

    def toDict(self) -> Dict[str, Any]:
        return {
            "index": int(self.index),
            "title": self.title,
            "citationId": self.citationId,
            "source": self.source,
            "snippet": self.snippet,
            "url": self.url,
            "kind": self.kind,
            "sceneId": self.sceneId,
            "layerId": self.layerId,
            "cameraState": dict(self.cameraState) if self.cameraState is not None else None,
            "revision": int(self.revision),
            "expired": bool(self.expired),
            "deleted": bool(self.deleted),
            "metadata": dict(self.metadata),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "SceneCitationRef":
        cam = data.get("cameraState")
        return cls(
            index=int(data.get("index", 1)),
            title=str(data.get("title", "")),
            citationId=str(data.get("citationId", "")),
            source=str(data.get("source", "")),
            snippet=str(data.get("snippet", "")),
            url=str(data.get("url", "")),
            kind=str(data.get("kind", "doc")),
            sceneId=str(data.get("sceneId", "")),
            layerId=str(data.get("layerId", "")),
            cameraState=dict(cam) if isinstance(cam, dict) else None,
            revision=int(data.get("revision", 0) or 0),
            expired=bool(data.get("expired", False)),
            deleted=bool(data.get("deleted", False)),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class ToolCallRecord:
    """Tracked tool invocation record scoped by callId."""

    callId: str
    toolName: str
    status: str = "pending"  # "pending"|"running"|"succeeded"|"failed"|"cancelled"
    arguments: Any = None
    result: Any = None
    error: str = ""
    durationMs: Optional[int] = None
    progress: Optional[float] = None  # 0.0 .. 1.0
    progressText: str = ""
    messageId: str = ""
    attemptId: str = ""
    historical: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    def toDict(self) -> Dict[str, Any]:
        return {
            "callId": self.callId,
            "toolName": self.toolName,
            "status": self.status,
            "arguments": self.arguments,
            "result": self.result,
            "error": self.error,
            "durationMs": self.durationMs,
            "progress": self.progress,
            "progressText": self.progressText,
            "messageId": self.messageId,
            "attemptId": self.attemptId,
            "historical": bool(self.historical),
            "metadata": dict(self.metadata),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "ToolCallRecord":
        return cls(
            callId=str(data.get("callId", "")),
            toolName=str(data.get("toolName", "")),
            status=str(data.get("status", "pending")),
            arguments=data.get("arguments"),
            result=data.get("result"),
            error=str(data.get("error", "")),
            durationMs=data.get("durationMs"),
            progress=data.get("progress"),
            progressText=str(data.get("progressText", "")),
            messageId=str(data.get("messageId", "")),
            attemptId=str(data.get("attemptId", "")),
            historical=bool(data.get("historical", False)),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class ApprovalRecord:
    """Tracked approval request deduplicated by (approvalId, revision)."""

    approvalId: str
    revision: int = 1
    title: str = ""
    description: str = ""
    riskLevel: str = "medium"
    details: str = ""
    diffText: str = ""
    draftDiff: str = ""
    status: str = "pending"  # "pending"|"approved"|"rejected"|"expired"|"cancelled"
    decisionReason: str = ""
    locked: bool = False
    superseded: bool = False
    supersededByRevision: Optional[int] = None
    messageId: str = ""
    callId: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> tuple[str, int]:
        return (self.approvalId, int(self.revision))

    def toDict(self) -> Dict[str, Any]:
        return {
            "approvalId": self.approvalId,
            "revision": int(self.revision),
            "title": self.title,
            "description": self.description,
            "riskLevel": self.riskLevel,
            "details": self.details,
            "diffText": self.diffText,
            "draftDiff": self.draftDiff,
            "status": self.status,
            "decisionReason": self.decisionReason,
            "locked": bool(self.locked),
            "superseded": bool(self.superseded),
            "supersededByRevision": self.supersededByRevision,
            "messageId": self.messageId,
            "callId": self.callId,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "ApprovalRecord":
        return cls(
            approvalId=str(data.get("approvalId", "")),
            revision=int(data.get("revision", 1) or 1),
            title=str(data.get("title", "")),
            description=str(data.get("description", "")),
            riskLevel=str(data.get("riskLevel", "medium")),
            details=str(data.get("details", "")),
            diffText=str(data.get("diffText", "")),
            draftDiff=str(data.get("draftDiff", "")),
            status=str(data.get("status", "pending")),
            decisionReason=str(data.get("decisionReason", "")),
            locked=bool(data.get("locked", False)),
            superseded=bool(data.get("superseded", False)),
            supersededByRevision=data.get("supersededByRevision"),
            messageId=str(data.get("messageId", "")),
            callId=str(data.get("callId", "")),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class ResponseAttempt:
    """Single execution attempt for an assistant message."""

    attemptId: str
    messageId: str
    prompt: str = ""
    status: AttemptStatus = AttemptStatus.STREAMING
    content: str = ""
    error: str = ""
    lastSequence: int = 0
    stopRequested: bool = False
    stopRequestedAt: Optional[float] = None
    stopTimedOut: bool = False
    missingSequences: List[tuple[int, int]] = field(default_factory=list)
    startedAt: float = field(default_factory=_now)
    endedAt: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def toDict(self) -> Dict[str, Any]:
        return {
            "attemptId": self.attemptId,
            "messageId": self.messageId,
            "prompt": self.prompt,
            "status": self.status.value,
            "content": self.content,
            "error": self.error,
            "lastSequence": int(self.lastSequence),
            "stopRequested": bool(self.stopRequested),
            "stopRequestedAt": self.stopRequestedAt,
            "stopTimedOut": bool(self.stopTimedOut),
            "missingSequences": [[a, b] for a, b in self.missingSequences],
            "startedAt": self.startedAt,
            "endedAt": self.endedAt,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "ResponseAttempt":
        raw_status = str(data.get("status", "done"))
        try:
            status = AttemptStatus(raw_status)
        except ValueError:
            status = AttemptStatus.DONE
        missing = []
        for pair in data.get("missingSequences") or []:
            if isinstance(pair, (list, tuple)) and len(pair) == 2:
                missing.append((int(pair[0]), int(pair[1])))
        return cls(
            attemptId=str(data.get("attemptId", "")),
            messageId=str(data.get("messageId", "")),
            prompt=str(data.get("prompt", "")),
            status=status,
            content=str(data.get("content", "")),
            error=str(data.get("error", "")),
            lastSequence=int(data.get("lastSequence", 0) or 0),
            stopRequested=bool(data.get("stopRequested", False)),
            stopRequestedAt=data.get("stopRequestedAt"),
            stopTimedOut=bool(data.get("stopTimedOut", False)),
            missingSequences=missing,
            startedAt=float(data.get("startedAt", _now())),
            endedAt=data.get("endedAt"),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class ConversationMessage:
    """Message record owned by a ConversationRecord."""

    messageId: str
    conversationId: str
    role: MessageRole
    content: str = ""
    status: str = "done"  # "done"|"streaming"|"stopping"|"stopped"|"error"
    error: str = ""
    prompt: str = ""
    activeAttemptId: str = ""
    attempts: Dict[str, ResponseAttempt] = field(default_factory=dict)
    attemptOrder: List[str] = field(default_factory=list)
    citations: List[SceneCitationRef] = field(default_factory=list)
    attachments: List[AttachmentRef] = field(default_factory=list)
    toolCalls: List[ToolCallRecord] = field(default_factory=list)
    approvals: List[ApprovalRecord] = field(default_factory=list)
    createdAt: float = field(default_factory=_now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def currentAttempt(self) -> Optional[ResponseAttempt]:
        if self.activeAttemptId and self.activeAttemptId in self.attempts:
            return self.attempts[self.activeAttemptId]
        return None

    def previousFailureReasons(self) -> List[tuple[str, str]]:
        """Return (attemptId, error) for historical failed attempts."""
        out: List[tuple[str, str]] = []
        for aid in self.attemptOrder:
            att = self.attempts.get(aid)
            if att is not None and att.status == AttemptStatus.ERROR and att.error:
                out.append((aid, att.error))
        return out

    def toDict(self) -> Dict[str, Any]:
        return {
            "messageId": self.messageId,
            "conversationId": self.conversationId,
            "role": self.role.value,
            "content": self.content,
            "status": self.status,
            "error": self.error,
            "prompt": self.prompt,
            "activeAttemptId": self.activeAttemptId,
            "attempts": {k: v.toDict() for k, v in self.attempts.items()},
            "attemptOrder": list(self.attemptOrder),
            "citations": [c.toDict() for c in self.citations],
            "attachments": [a.toDict() for a in self.attachments],
            "toolCalls": [t.toDict() for t in self.toolCalls],
            "approvals": [a.toDict() for a in self.approvals],
            "createdAt": self.createdAt,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "ConversationMessage":
        raw_role = str(data.get("role", "assistant"))
        try:
            role = MessageRole(raw_role)
        except ValueError:
            role = MessageRole.ASSISTANT
        attempts = {
            str(k): ResponseAttempt.fromDict(v)
            for k, v in (data.get("attempts") or {}).items()
            if isinstance(v, dict)
        }
        attempt_order = [str(a) for a in (data.get("attemptOrder") or list(attempts.keys()))]
        return cls(
            messageId=str(data.get("messageId", "")),
            conversationId=str(data.get("conversationId", "")),
            role=role,
            content=str(data.get("content", "")),
            status=str(data.get("status", "done")),
            error=str(data.get("error", "")),
            prompt=str(data.get("prompt", "")),
            activeAttemptId=str(data.get("activeAttemptId", "")),
            attempts=attempts,
            attemptOrder=attempt_order,
            citations=[SceneCitationRef.fromDict(c) for c in (data.get("citations") or [])],
            attachments=[AttachmentRef.fromDict(a) for a in (data.get("attachments") or [])],
            toolCalls=[ToolCallRecord.fromDict(t) for t in (data.get("toolCalls") or [])],
            approvals=[ApprovalRecord.fromDict(a) for a in (data.get("approvals") or [])],
            createdAt=float(data.get("createdAt", _now())),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class ScrollAnchor:
    """Viewport scroll anchor identified by message ID and relative top offset."""

    messageId: str = ""
    offsetPx: int = 0
    followBottom: bool = True

    def toDict(self) -> Dict[str, Any]:
        return {
            "messageId": self.messageId,
            "offsetPx": int(self.offsetPx),
            "followBottom": bool(self.followBottom),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "ScrollAnchor":
        return cls(
            messageId=str(data.get("messageId", "")),
            offsetPx=int(data.get("offsetPx", 0) or 0),
            followBottom=bool(data.get("followBottom", True)),
        )


@dataclass
class ConversationRecord:
    """Full state record for a conversation stored in ConversationRepository."""

    conversationId: str
    title: str = "新会话"
    generation: int = 1
    state: ConversationState = ConversationState.IDLE
    activeMessageId: str = ""
    activeAttemptId: str = ""
    draft: str = ""
    draftAttachments: List[AttachmentRef] = field(default_factory=list)
    selectedMessageId: str = ""
    scrollAnchor: ScrollAnchor = field(default_factory=ScrollAnchor)
    messages: List[ConversationMessage] = field(default_factory=list)
    unreadCount: int = 0
    deleted: bool = False
    createdAt: float = field(default_factory=_now)
    updatedAt: float = field(default_factory=_now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def findMessage(self, messageId: str) -> Optional[ConversationMessage]:
        for msg in self.messages:
            if msg.messageId == messageId:
                return msg
        return None

    def toDict(self) -> Dict[str, Any]:
        return {
            "conversationId": self.conversationId,
            "title": self.title,
            "generation": int(self.generation),
            "state": self.state.value,
            "activeMessageId": self.activeMessageId,
            "activeAttemptId": self.activeAttemptId,
            "draft": self.draft,
            "draftAttachments": [a.toDict() for a in self.draftAttachments],
            "selectedMessageId": self.selectedMessageId,
            "scrollAnchor": self.scrollAnchor.toDict(),
            "messages": [m.toDict() for m in self.messages],
            "unreadCount": int(self.unreadCount),
            "deleted": bool(self.deleted),
            "createdAt": self.createdAt,
            "updatedAt": self.updatedAt,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "ConversationRecord":
        raw_state = str(data.get("state", "idle"))
        try:
            state = ConversationState(raw_state)
        except ValueError:
            state = ConversationState.IDLE
        return cls(
            conversationId=str(data.get("conversationId", "")),
            title=str(data.get("title", "新会话")),
            generation=int(data.get("generation", 1) or 1),
            state=state,
            activeMessageId=str(data.get("activeMessageId", "")),
            activeAttemptId=str(data.get("activeAttemptId", "")),
            draft=str(data.get("draft", "")),
            draftAttachments=[AttachmentRef.fromDict(a) for a in (data.get("draftAttachments") or [])],
            selectedMessageId=str(data.get("selectedMessageId", "")),
            scrollAnchor=ScrollAnchor.fromDict(data.get("scrollAnchor") or {}),
            messages=[ConversationMessage.fromDict(m) for m in (data.get("messages") or [])],
            unreadCount=int(data.get("unreadCount", 0) or 0),
            deleted=bool(data.get("deleted", False)),
            createdAt=float(data.get("createdAt", _now())),
            updatedAt=float(data.get("updatedAt", _now())),
            metadata=dict(data.get("metadata") or {}),
        )
