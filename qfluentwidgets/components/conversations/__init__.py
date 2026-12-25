# coding:utf-8
"""Explicit M16 multi-session AI conversations subpackage.

Not re-exported at top-level ``qfluentwidgets`` and does not load WebEngine
unless ``WebConversationAdapter`` is instantiated without a mock view.
"""
from .coordinator import ConversationCoordinator, CoordinatorNotification
from .events import (
    ApprovalDecisionRequest,
    AttachmentResolveResult,
    CitationLocateResult,
    ConversationHostAdapter,
    EventIngestResult,
    EventKind,
    IngestStatus,
    InMemorySceneCitationBridge,
    InMemoryTaskCenterBridge,
    JsonFilePersistenceAdapter,
    MemoryPersistenceAdapter,
    PersistenceAdapter,
    RecordingHostAdapter,
    ReplayRequest,
    RetryRequest,
    SceneCitationBridge,
    SendRequest,
    StopRequest,
    StreamEvent,
    TaskCenterBridge,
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
    formatByteSize,
)
from .replay import (
    MockEventReplayer,
    SAMPLE_DIFF,
    buildInterleavedEvents,
    buildSampleEvents,
    loadEventsFromJson,
    populateLongConversation,
    saveEventsToJson,
)
from .repository import ConversationRepository

__all__ = [
    # Models
    "ConversationState",
    "MessageRole",
    "AttemptStatus",
    "AttachmentRef",
    "SceneCitationRef",
    "ToolCallRecord",
    "ApprovalRecord",
    "ResponseAttempt",
    "ConversationMessage",
    "ScrollAnchor",
    "ConversationRecord",
    "formatByteSize",
    # Events & host/bridge interfaces
    "EventKind",
    "IngestStatus",
    "StreamEvent",
    "EventIngestResult",
    "SendRequest",
    "StopRequest",
    "RetryRequest",
    "ReplayRequest",
    "ApprovalDecisionRequest",
    "AttachmentResolveResult",
    "CitationLocateResult",
    "PersistenceAdapter",
    "MemoryPersistenceAdapter",
    "JsonFilePersistenceAdapter",
    "TaskCenterBridge",
    "InMemoryTaskCenterBridge",
    "SceneCitationBridge",
    "InMemorySceneCitationBridge",
    "ConversationHostAdapter",
    "RecordingHostAdapter",
    # Core store & coordinator
    "ConversationRepository",
    "ConversationCoordinator",
    "CoordinatorNotification",
    # Replay
    "MockEventReplayer",
    "SAMPLE_DIFF",
    "buildSampleEvents",
    "buildInterleavedEvents",
    "loadEventsFromJson",
    "saveEventsToJson",
    "populateLongConversation",
]
