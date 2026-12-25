# coding:utf-8
"""M14.4 D per-document isolated UndoRedoManager."""
from dataclasses import dataclass, field
import time
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QObject, Signal


@dataclass
class UndoCommand:
    """One reversible operation inside a document's undo stack."""

    label: str
    undoFn: Callable[[], None]
    redoFn: Callable[[], None]
    mergeId: Optional[str] = None
    mergeFn: Optional[Callable[["UndoCommand"], bool]] = None
    timestamp: float = field(default_factory=time.monotonic)


class UndoStack:
    """Bounded undo/redo stack supporting mergeId coalescing and macro grouping."""

    def __init__(self, maxDepth: int = 100):
        self._maxDepth = max(1, int(maxDepth))
        self._undoList: List[UndoCommand] = []
        self._redoList: List[UndoCommand] = []
        self._macroDepth = 0
        self._macroLabel = ""
        self._macroCommands: List[UndoCommand] = []

    def maxDepth(self) -> int:
        return self._maxDepth

    def setMaxDepth(self, maxDepth: int):
        self._maxDepth = max(1, int(maxDepth))
        if len(self._undoList) > self._maxDepth:
            self._undoList = self._undoList[-self._maxDepth :]

    def push(self, command: UndoCommand, *, execute: bool = False):
        if execute:
            command.redoFn()

        if self._macroDepth > 0:
            self._macroCommands.append(command)
            return

        self._redoList.clear()

        if self._undoList and command.mergeId is not None:
            top = self._undoList[-1]
            if top.mergeId == command.mergeId:
                if top.mergeFn is not None:
                    if top.mergeFn(command):
                        return
                else:
                    # Default merge: preserve original undoFn, advance redoFn and label
                    top.redoFn = command.redoFn
                    top.label = command.label
                    top.timestamp = command.timestamp
                    return

        self._undoList.append(command)
        if len(self._undoList) > self._maxDepth:
            self._undoList = self._undoList[-self._maxDepth :]

    def beginMacro(self, label: str):
        if self._macroDepth == 0:
            self._macroLabel = str(label)
            self._macroCommands = []
        self._macroDepth += 1

    def endMacro(self) -> Optional[UndoCommand]:
        if self._macroDepth == 0:
            return None
        self._macroDepth -= 1
        if self._macroDepth > 0:
            return None
        cmds = list(self._macroCommands)
        label = self._macroLabel
        self._macroCommands.clear()
        self._macroLabel = ""
        if not cmds:
            return None
        if len(cmds) == 1:
            self.push(cmds[0])
            return cmds[0]

        def _undo_all():
            for c in reversed(cmds):
                c.undoFn()

        def _redo_all():
            for c in cmds:
                c.redoFn()

        compound = UndoCommand(label=label, undoFn=_undo_all, redoFn=_redo_all)
        self.push(compound)
        return compound

    def undo(self) -> Optional[UndoCommand]:
        if not self._undoList:
            return None
        cmd = self._undoList.pop()
        cmd.undoFn()
        self._redoList.append(cmd)
        return cmd

    def redo(self) -> Optional[UndoCommand]:
        if not self._redoList:
            return None
        cmd = self._redoList.pop()
        cmd.redoFn()
        self._undoList.append(cmd)
        return cmd

    def canUndo(self) -> bool:
        return bool(self._undoList)

    def canRedo(self) -> bool:
        return bool(self._redoList)

    def undoText(self) -> str:
        return self._undoList[-1].label if self._undoList else ""

    def redoText(self) -> str:
        return self._redoList[-1].label if self._redoList else ""

    def undoCount(self) -> int:
        return len(self._undoList)

    def redoCount(self) -> int:
        return len(self._redoList)

    def clear(self):
        self._undoList.clear()
        self._redoList.clear()
        self._macroDepth = 0
        self._macroCommands.clear()
        self._macroLabel = ""


class _MacroContext:
    def __init__(self, manager: "UndoRedoManager", documentId: Optional[str], label: str):
        self._manager = manager
        self._documentId = documentId
        self._label = label

    def __enter__(self):
        self._manager.beginMacro(self._label, documentId=self._documentId)
        return self

    def __exit__(self, exc_type, exc, tb):
        self._manager.endMacro(documentId=self._documentId)
        return False


class UndoRedoManager(QObject):
    """Manages isolated UndoStack instances keyed by document ID."""

    activeDocumentChanged = Signal(str)
    stackChanged = Signal(str)
    canUndoChanged = Signal(bool)
    canRedoChanged = Signal(bool)
    commandUndone = Signal(str, str)  # (documentId, label)
    commandRedone = Signal(str, str)  # (documentId, label)

    def __init__(self, parent: Optional[QObject] = None, *, maxDepth: int = 100):
        super().__init__(parent)
        self._maxDepth = max(1, int(maxDepth))
        self._stacks: Dict[str, UndoStack] = {}
        self._activeDocumentId: Optional[str] = None
        self._lastCanUndo = False
        self._lastCanRedo = False

    def maxDepth(self) -> int:
        return self._maxDepth

    def _resolveDocId(self, documentId: Optional[str]) -> Optional[str]:
        did = self._activeDocumentId if documentId is None else str(documentId).strip()
        return did or None

    def _emitActiveState(self, *, force: bool = False):
        cu = self.canUndo()
        cr = self.canRedo()
        if force or cu != self._lastCanUndo:
            self._lastCanUndo = cu
            self.canUndoChanged.emit(cu)
        if force or cr != self._lastCanRedo:
            self._lastCanRedo = cr
            self.canRedoChanged.emit(cr)

    def activeDocumentId(self) -> Optional[str]:
        return self._activeDocumentId

    def setActiveDocument(self, documentId: Optional[str]):
        did = str(documentId).strip() if documentId else None
        if did == self._activeDocumentId:
            return
        self._activeDocumentId = did
        self.activeDocumentChanged.emit(did or "")
        self._emitActiveState()

    def documentIds(self) -> List[str]:
        return list(self._stacks.keys())

    def stack(self, documentId: Optional[str] = None, *, create: bool = True) -> Optional[UndoStack]:
        did = self._resolveDocId(documentId)
        if did is None:
            return None
        st = self._stacks.get(did)
        if st is None and create:
            st = UndoStack(maxDepth=self._maxDepth)
            self._stacks[did] = st
        return st

    def push(
        self,
        command: UndoCommand,
        *,
        documentId: Optional[str] = None,
        execute: bool = False,
    ) -> bool:
        did = self._resolveDocId(documentId)
        if did is None:
            return False
        st = self.stack(did, create=True)
        assert st is not None
        st.push(command, execute=execute)
        self.stackChanged.emit(did)
        if did == self._activeDocumentId:
            self._emitActiveState()
        return True

    def record(
        self,
        label: str,
        undoFn: Callable[[], None],
        redoFn: Callable[[], None],
        *,
        documentId: Optional[str] = None,
        mergeId: Optional[str] = None,
        mergeFn: Optional[Callable[[UndoCommand], bool]] = None,
        execute: bool = False,
    ) -> bool:
        cmd = UndoCommand(
            label=str(label),
            undoFn=undoFn,
            redoFn=redoFn,
            mergeId=mergeId,
            mergeFn=mergeFn,
        )
        return self.push(cmd, documentId=documentId, execute=execute)

    def beginMacro(self, label: str, *, documentId: Optional[str] = None) -> bool:
        st = self.stack(documentId, create=True)
        if st is None:
            return False
        st.beginMacro(label)
        return True

    def endMacro(self, *, documentId: Optional[str] = None) -> Optional[UndoCommand]:
        did = self._resolveDocId(documentId)
        if did is None:
            return None
        st = self._stacks.get(did)
        if st is None:
            return None
        cmd = st.endMacro()
        if cmd is not None:
            self.stackChanged.emit(did)
            if did == self._activeDocumentId:
                self._emitActiveState()
        return cmd

    def macro(self, label: str, *, documentId: Optional[str] = None) -> _MacroContext:
        return _MacroContext(self, documentId, label)

    def undo(self, documentId: Optional[str] = None) -> bool:
        did = self._resolveDocId(documentId)
        if did is None:
            return False
        st = self._stacks.get(did)
        if st is None or not st.canUndo():
            return False
        cmd = st.undo()
        if cmd is None:
            return False
        self.commandUndone.emit(did, cmd.label)
        self.stackChanged.emit(did)
        if did == self._activeDocumentId:
            self._emitActiveState()
        return True

    def redo(self, documentId: Optional[str] = None) -> bool:
        did = self._resolveDocId(documentId)
        if did is None:
            return False
        st = self._stacks.get(did)
        if st is None or not st.canRedo():
            return False
        cmd = st.redo()
        if cmd is None:
            return False
        self.commandRedone.emit(did, cmd.label)
        self.stackChanged.emit(did)
        if did == self._activeDocumentId:
            self._emitActiveState()
        return True

    def canUndo(self, documentId: Optional[str] = None) -> bool:
        st = self.stack(documentId, create=False)
        return bool(st.canUndo()) if st is not None else False

    def canRedo(self, documentId: Optional[str] = None) -> bool:
        st = self.stack(documentId, create=False)
        return bool(st.canRedo()) if st is not None else False

    def undoText(self, documentId: Optional[str] = None) -> str:
        st = self.stack(documentId, create=False)
        return st.undoText() if st is not None else ""

    def redoText(self, documentId: Optional[str] = None) -> str:
        st = self.stack(documentId, create=False)
        return st.redoText() if st is not None else ""

    def removeDocument(self, documentId: str) -> bool:
        did = str(documentId).strip()
        removed = self._stacks.pop(did, None) is not None
        if removed:
            self.stackChanged.emit(did)
            if did == self._activeDocumentId:
                self._emitActiveState()
        return removed

    def clear(self, documentId: Optional[str] = None):
        if documentId is None:
            ids = list(self._stacks.keys())
            for st in self._stacks.values():
                st.clear()
            self._stacks.clear()
            for did in ids:
                self.stackChanged.emit(did)
            self._emitActiveState()
            return
        did = str(documentId).strip()
        st = self._stacks.get(did)
        if st is not None:
            st.clear()
            self.stackChanged.emit(did)
            if did == self._activeDocumentId:
                self._emitActiveState()
