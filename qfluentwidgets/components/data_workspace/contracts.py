# coding:utf-8
"""Immutable data contracts, protocols, and state objects for M14 data workspace."""

from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Protocol, Sequence, Tuple, runtime_checkable


class SortDirection(str, Enum):
    """Canonical sort direction for remote queries."""

    ASC = "asc"
    DESC = "desc"


class HiddenFieldPolicy(str, Enum):
    """Submission policy for hidden fields when a form adapts to narrow viewports."""

    INCLUDE = "include"
    OMIT = "omit"
    USE_DEFAULT = "use_default"


class DirtyCloseChoice(str, Enum):
    """User choice when attempting to close a document with unsaved draft changes."""

    SAVE = "save"
    DISCARD = "discard"
    CANCEL = "cancel"


@dataclass(frozen=True)
class DataSourceQuery:
    """Immutable query descriptor sent to a paged data source."""

    requestId: int
    queryRevision: int
    filters: Optional[Any] = None  # Optional[FilterGroup]
    sort: Tuple[Tuple[str, str], ...] = ()
    pageSize: int = 100
    cursor: Optional[str] = None
    searchText: str = ""

    def __post_init__(self):
        if int(self.pageSize) < 1:
            raise ValueError(f"pageSize must be >= 1, got {self.pageSize!r}")
        normalized_sort: List[Tuple[str, str]] = []
        for item in self.sort:
            key, direction = item
            d = direction.value if isinstance(direction, SortDirection) else str(direction).lower()
            if d not in ("asc", "desc"):
                raise ValueError(f"Invalid sort direction {direction!r} for field {key!r}")
            normalized_sort.append((str(key), d))
        object.__setattr__(self, "sort", tuple(normalized_sort))
        object.__setattr__(self, "pageSize", int(self.pageSize))
        object.__setattr__(self, "requestId", int(self.requestId))
        object.__setattr__(self, "queryRevision", int(self.queryRevision))
        object.__setattr__(self, "searchText", "" if self.searchText is None else str(self.searchText))


@dataclass(frozen=True)
class DataSourceResponse:
    """Immutable response envelope returned by a paged data source."""

    requestId: int
    queryRevision: int
    records: Tuple[Mapping[str, Any], ...] = ()
    nextCursor: Optional[str] = None
    prevCursor: Optional[str] = None
    totalCount: Optional[int] = None
    cursor: Optional[str] = None
    sourceId: str = ""
    error: Optional[str] = None
    revisions: Mapping[Any, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass(frozen=True)
class MutationRequest:
    """Optimistic-concurrency record edit request."""

    requestId: int
    rowId: Any
    expectedRevision: int
    changes: Mapping[str, Any]
    documentId: str = ""


@dataclass(frozen=True)
class MutationResult:
    """Outcome of submitting a record mutation to a data source."""

    requestId: int
    rowId: Any
    ok: bool
    newRevision: Optional[int] = None
    record: Optional[Mapping[str, Any]] = None
    conflict: bool = False
    serverRecord: Optional[Mapping[str, Any]] = None
    serverRevision: Optional[int] = None
    error: str = ""


@dataclass(frozen=True)
class AsyncValidationRequest:
    """Versioned async field validation request bound to document + field + value version."""

    requestId: int
    documentId: str
    fieldKey: str
    valueVersion: int
    value: Any


@dataclass(frozen=True)
class AsyncValidationResult:
    """Versioned async field validation result."""

    requestId: int
    documentId: str
    fieldKey: str
    valueVersion: int
    valid: bool
    message: str = ""


@dataclass(frozen=True)
class SelectionSnapshot:
    """Explicit separation of current row, selected rows, and cross-page checked rows."""

    currentRowId: Any = None
    selectedRowIds: Tuple[Any, ...] = ()
    checkedRowIds: Tuple[Any, ...] = ()
    pageCheckedRowIds: Tuple[Any, ...] = ()


@dataclass(frozen=True)
class DataEditEntry:
    """Single undoable mutation entry stored per document."""

    rowId: Any
    before: Mapping[str, Any]
    after: Mapping[str, Any]
    beforeRevision: int
    afterRevision: int
    description: str = ""


class DataEditHistory:
    """Per-document undo/redo history stack."""

    def __init__(self, maxDepth: int = 100):
        self._maxDepth = max(1, int(maxDepth))
        self._undoStack: List[DataEditEntry] = []
        self._redoStack: List[DataEditEntry] = []

    def push(self, entry: DataEditEntry):
        self._undoStack.append(entry)
        if len(self._undoStack) > self._maxDepth:
            self._undoStack.pop(0)
        self._redoStack.clear()

    def canUndo(self) -> bool:
        return bool(self._undoStack)

    def canRedo(self) -> bool:
        return bool(self._redoStack)

    def peekUndo(self) -> Optional[DataEditEntry]:
        return self._undoStack[-1] if self._undoStack else None

    def peekRedo(self) -> Optional[DataEditEntry]:
        return self._redoStack[-1] if self._redoStack else None

    def commitUndo(
        self,
        newRevision: Optional[int] = None,
        *,
        expectedEntry: Optional[DataEditEntry] = None,
    ) -> Optional[DataEditEntry]:
        if not self._undoStack:
            return None
        top = self._undoStack[-1]
        if expectedEntry is not None and top is not expectedEntry and top != expectedEntry:
            return None
        entry = self._undoStack.pop()
        moved = entry
        if newRevision is not None:
            rev = int(newRevision)
            moved = replace(entry, beforeRevision=rev)
            for i, e in enumerate(self._undoStack):
                if e.rowId == entry.rowId and e.afterRevision in (entry.beforeRevision, entry.afterRevision):
                    self._undoStack[i] = replace(e, afterRevision=rev)
            for i, e in enumerate(self._redoStack):
                if e.rowId == entry.rowId and e.beforeRevision == entry.afterRevision:
                    self._redoStack[i] = replace(e, beforeRevision=rev)
        self._redoStack.append(moved)
        return moved

    def commitRedo(
        self,
        newRevision: Optional[int] = None,
        *,
        expectedEntry: Optional[DataEditEntry] = None,
    ) -> Optional[DataEditEntry]:
        if not self._redoStack:
            return None
        top = self._redoStack[-1]
        if expectedEntry is not None and top is not expectedEntry and top != expectedEntry:
            return None
        entry = self._redoStack.pop()
        moved = entry
        if newRevision is not None:
            rev = int(newRevision)
            moved = replace(entry, afterRevision=rev)
            for i, e in enumerate(self._redoStack):
                if e.rowId == entry.rowId and e.beforeRevision == entry.beforeRevision:
                    self._redoStack[i] = replace(e, beforeRevision=rev)
            for i, e in enumerate(self._undoStack):
                if e.rowId == entry.rowId and e.afterRevision == entry.beforeRevision:
                    self._undoStack[i] = replace(e, afterRevision=rev)
        self._undoStack.append(moved)
        return moved

    def popUndo(self) -> Optional[DataEditEntry]:
        if not self._undoStack:
            return None
        entry = self._undoStack.pop()
        self._redoStack.append(entry)
        return entry

    def popRedo(self) -> Optional[DataEditEntry]:
        if not self._redoStack:
            return None
        entry = self._redoStack.pop()
        self._undoStack.append(entry)
        return entry

    def undoDepth(self) -> int:
        return len(self._undoStack)

    def redoDepth(self) -> int:
        return len(self._redoStack)

    def clear(self):
        self._undoStack.clear()
        self._redoStack.clear()


@runtime_checkable
class PagedDataSource(Protocol):
    """Protocol implemented by local simulators and remote data source adapters."""

    @property
    def sourceId(self) -> str: ...

    @property
    def idField(self) -> str: ...

    def filterSchema(self) -> Dict[str, Any]: ...

    def fetch(
        self,
        query: DataSourceQuery,
        callback: Callable[[DataSourceResponse], None],
    ) -> None: ...

    def cancel(self, requestId: int) -> bool: ...

    def commitUpdate(
        self,
        request: MutationRequest,
        callback: Callable[[MutationResult], None],
    ) -> None: ...
