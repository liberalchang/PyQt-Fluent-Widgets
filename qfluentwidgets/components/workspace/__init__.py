# coding:utf-8
"""Independent M14 workspace subpackage (explicitly imported; not re-exported globally)."""

from ._utils import (
    atomicWriteJson,
    atomicWriteText,
    clampRectToScreens,
    currentScreenDicts,
    readJsonFile,
)
from .document_tab_view import (
    CloseDecision,
    DocumentRecord,
    DocumentTabView,
    promptDirtyDocumentClose,
)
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
from .undo_redo import UndoCommand, UndoRedoManager, UndoStack
from .workspace_manager import RestoreReport, WorkspaceManager, resolveDataViewAnchor

__all__ = [
    "WORKSPACE_SCHEMA_VERSION",
    "ScreenReference",
    "DataViewSnapshot",
    "DocumentSnapshot",
    "WorkspaceSnapshot",
    "PresetStore",
    "SnapshotValidationError",
    "UnsupportedSchemaError",
    "CloseDecision",
    "DocumentRecord",
    "DocumentTabView",
    "promptDirtyDocumentClose",
    "UndoCommand",
    "UndoStack",
    "UndoRedoManager",
    "RestoreReport",
    "WorkspaceManager",
    "resolveDataViewAnchor",
    "atomicWriteText",
    "atomicWriteJson",
    "readJsonFile",
    "clampRectToScreens",
    "currentScreenDicts",
]
