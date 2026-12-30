# coding:utf-8
"""Independent M14 workspace subpackage (explicitly imported; not re-exported globally)."""

from ._utils import (
    atomicWriteJson,
    atomicWriteText,
    clampRectToScreens,
    currentScreenDicts,
    readJsonFile,
)
from .auto_hide_dock import AutoHideDockManager, AutoHideEntry, AutoHideSide
from .document_tab_view import (
    CloseDecision,
    DocumentRecord,
    DocumentTabView,
    promptDirtyDocumentClose,
)
from .log_console import LogConsole, LogEntry, LogLevel
from .notification_center import (
    NotificationCenter,
    NotificationItem,
    NotificationLevel,
)
from .responsive_workspace import CompactPane, ResponsiveWorkspace
from .snapshot import (
    WORKSPACE_SCHEMA_VERSION,
    DataViewSnapshot,
    DocumentSnapshot,
    PresetStore,
    ScreenReference,
    SnapshotValidationError,
    UnsupportedSchemaError,
    WorkspaceSnapshot,
)
from .task_center import TaskCancelToken, TaskCenter, TaskEntry, TaskStatus
from .undo_redo import UndoCommand, UndoRedoManager, UndoStack
from .workspace_manager import RestoreReport, WorkspaceManager, resolveDataViewAnchor

__all__ = [
    # M14.3 snapshots & presets
    "WORKSPACE_SCHEMA_VERSION",
    "ScreenReference",
    "DataViewSnapshot",
    "DocumentSnapshot",
    "WorkspaceSnapshot",
    "PresetStore",
    "SnapshotValidationError",
    "UnsupportedSchemaError",
    # M14.4 B document tabs & workspace coordination
    "CloseDecision",
    "DocumentRecord",
    "DocumentTabView",
    "promptDirtyDocumentClose",
    "RestoreReport",
    "WorkspaceManager",
    "resolveDataViewAnchor",
    # M14.1 responsive workspace
    "CompactPane",
    "ResponsiveWorkspace",
    # M14.4 D workspace extensions
    "AutoHideSide",
    "AutoHideEntry",
    "AutoHideDockManager",
    "UndoCommand",
    "UndoStack",
    "UndoRedoManager",
    "TaskStatus",
    "TaskCancelToken",
    "TaskEntry",
    "TaskCenter",
    "LogLevel",
    "LogEntry",
    "LogConsole",
    "NotificationLevel",
    "NotificationItem",
    "NotificationCenter",
    # Utilities
    "atomicWriteText",
    "atomicWriteJson",
    "readJsonFile",
    "clampRectToScreens",
    "currentScreenDicts",
]
