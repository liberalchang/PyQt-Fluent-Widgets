# coding:utf-8
"""PagedDataGridModel & PagedDataSourceController.

Adapts FluentDataGrid (via setSourceModel) to immutable cursor-paged async
data sources WITHOUT modifying qfluentwidgets/components/widgets/data_grid.py.
"""

from collections import OrderedDict
from dataclasses import dataclass
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from PySide6.QtCore import QObject, QThread, Qt, Signal

from ..widgets._m3_utils import isQtValid
from ..widgets.data_grid import DataColumn, FluentDataGrid, FluentDataGridModel
from ..widgets.state_view import ViewState
from .contracts import (
    DataEditEntry,
    DataEditHistory,
    DataSourceQuery,
    DataSourceResponse,
    MutationRequest,
    MutationResult,
    PagedDataSource,
    SelectionSnapshot,
)
from .filter_builder import FilterGroup


class PagedDataGridModel(FluentDataGridModel):
    """FluentDataGridModel subclass adding revision tracking, bounded LRU page cache,
    and explicit cross-page check state distinct from current/selected rows.
    """

    crossPageCheckedChanged = Signal(list)
    selectionCleared = Signal(list, str)  # removed_ids, reason

    def __init__(
        self,
        columns: Optional[Sequence[DataColumn]] = None,
        *,
        checkable: bool = True,
        idField: str = "id",
        editable: bool = True,
        maxCachedPages: int = 3,
        parent: Optional[QObject] = None,
    ):
        super().__init__(
            columns=columns,
            records=[],
            checkable=checkable,
            idField=idField,
            editable=editable,
            parent=parent,
        )
        self._maxCachedPages = max(1, int(maxCachedPages))
        self._pageCache: "OrderedDict[Tuple[int, Optional[str]], Tuple[List[dict], Dict[Any, int], Optional[str], Optional[str], Optional[int]]]" = OrderedDict()
        self._rowRevisions: Dict[Any, int] = {}
        self._totalCount: Optional[int] = None
        self._crossPageCheckedIds: Set[Any] = set()
        self._currentQueryRevision: int = 0
        self._syncingPage = False

    def totalCount(self) -> Optional[int]:
        return self._totalCount

    def rowRevision(self, rowId: Any) -> int:
        return int(self._rowRevisions.get(rowId, 1))

    def crossPageCheckedIds(self) -> List[Any]:
        return list(self._crossPageCheckedIds)

    def clearCrossPageChecks(self, reason: str = "query_changed") -> List[Any]:
        if not self._crossPageCheckedIds:
            return []
        removed = list(self._crossPageCheckedIds)
        self._crossPageCheckedIds.clear()
        self._syncingPage = True
        try:
            super().setCheckedIds([])
        finally:
            self._syncingPage = False
        self.crossPageCheckedChanged.emit([])
        self.selectionCleared.emit(removed, reason)
        return removed

    def cachePage(
        self,
        queryRevision: int,
        cursor: Optional[str],
        records: Sequence[Mapping[str, Any]],
        revisions: Mapping[Any, int],
        nextCursor: Optional[str],
        prevCursor: Optional[str],
        totalCount: Optional[int],
    ):
        key = (int(queryRevision), cursor)
        if key in self._pageCache:
            self._pageCache.move_to_end(key)
        self._pageCache[key] = (
            [dict(r) for r in records],
            dict(revisions),
            nextCursor,
            prevCursor,
            totalCount,
        )
        while len(self._pageCache) > self._maxCachedPages:
            self._pageCache.popitem(last=False)

    def getCachedPage(self, queryRevision: int, cursor: Optional[str]):
        key = (int(queryRevision), cursor)
        entry = self._pageCache.get(key)
        if entry is not None:
            self._pageCache.move_to_end(key)
        return entry

    def clearPageCache(self):
        self._pageCache.clear()

    def pageCacheStats(self) -> Dict[str, int]:
        return {
            "residentPages": len(self._pageCache),
            "maxCachedPages": self._maxCachedPages,
        }

    def applyPage(
        self,
        records: Sequence[Mapping[str, Any]],
        *,
        queryRevision: int,
        revisions: Optional[Mapping[Any, int]] = None,
        totalCount: Optional[int] = None,
        clearChecksOnNewRevision: bool = True,
    ):
        rev_changed = int(queryRevision) != self._currentQueryRevision
        if rev_changed:
            self._currentQueryRevision = int(queryRevision)
            # Drop stale cache entries from previous query revisions
            stale_keys = [k for k in self._pageCache.keys() if k[0] != self._currentQueryRevision]
            for k in stale_keys:
                self._pageCache.pop(k, None)
            if clearChecksOnNewRevision and self._crossPageCheckedIds:
                removed = list(self._crossPageCheckedIds)
                self._crossPageCheckedIds.clear()
                self.crossPageCheckedChanged.emit([])
                self.selectionCleared.emit(removed, "query_changed")

        self._totalCount = totalCount
        if revisions:
            for rid, rv in revisions.items():
                self._rowRevisions[rid] = int(rv)
        id_field = self.idField() or "id"
        for r in records:
            rid = r.get(id_field)
            if rid is not None and rid not in self._rowRevisions:
                self._rowRevisions[rid] = 1

        self._syncingPage = True
        try:
            self.setRecords(records, idField=self._idField)
            page_ids = [self.rowIdAt(i) for i in range(self.rowCount())]
            restored = [rid for rid in page_ids if rid in self._crossPageCheckedIds]
            super().setCheckedIds(restored)
        finally:
            self._syncingPage = False

    def setRowChecked(self, rowId: Any, checked: bool) -> bool:
        ok = super().setRowChecked(rowId, checked)
        if ok and not self._syncingPage:
            if checked:
                self._crossPageCheckedIds.add(rowId)
            else:
                self._crossPageCheckedIds.discard(rowId)
            self.crossPageCheckedChanged.emit(list(self._crossPageCheckedIds))
        return ok

    def setCheckedIds(self, rowIds: Sequence[Any]):
        # FluentDataGrid.selectAllVisible calls setCheckedIds with current visible page IDs
        visible_ids = {self.rowIdAt(i) for i in range(self.rowCount()) if self.rowIdAt(i) is not None}
        incoming = set(rowIds)
        if not self._syncingPage:
            # Update cross-page set strictly for currently visible rows (never clear other pages)
            self._crossPageCheckedIds.difference_update(visible_ids)
            self._crossPageCheckedIds.update(incoming & visible_ids)
        super().setCheckedIds(list(incoming & visible_ids))
        if not self._syncingPage:
            self.crossPageCheckedChanged.emit(list(self._crossPageCheckedIds))

    def setCrossPageCheckedIds(self, rowIds: Sequence[Any]):
        """Explicitly replace cross-page checked IDs (used when restoring validated IDs)."""
        self._crossPageCheckedIds = set(rowIds)
        page_ids = [self.rowIdAt(i) for i in range(self.rowCount())]
        self._syncingPage = True
        try:
            super().setCheckedIds([rid for rid in page_ids if rid in self._crossPageCheckedIds])
        finally:
            self._syncingPage = False
        self.crossPageCheckedChanged.emit(list(self._crossPageCheckedIds))

    def applyRowUpdate(self, rowId: Any, changes: Mapping[str, Any], newRevision: int) -> bool:
        self._rowRevisions[rowId] = int(newRevision)
        id_field = self.idField() or "id"
        # Keep cached pages coherent across page turns so cache hits never show stale pre-edit data
        for _key, (cached_records, cached_revs, _nc, _pc, _tc) in self._pageCache.items():
            for rec in cached_records:
                if rec.get(id_field) == rowId:
                    for k, v in changes.items():
                        if k != id_field:
                            rec[k] = v
                    cached_revs[rowId] = int(newRevision)
                    break
        if self.rowIndexById(rowId) < 0:
            return False
        ok, _err = self.updateRecord(rowId, changes, validate=False)
        return ok


@dataclass
class _PendingMutation:
    requestId: int
    rowId: Any
    expectedRevision: int
    changes: Dict[str, Any]
    beforeMap: Dict[str, Any]
    recordUndo: bool
    description: str
    onComplete: Optional[Callable[[MutationResult], None]]
    historyAction: Optional[str] = None
    historyEntry: Optional[DataEditEntry] = None


@dataclass
class _RetainedDraft:
    changes: Dict[str, Any]
    expectedRevision: int
    serverRevision: Optional[int] = None
    lastError: str = ""
    isConflict: bool = False


class PagedDataSourceController(QObject):
    """Coordinates FluentDataGrid + PagedDataGridModel + PagedDataSource.

    Guarantees:
    - Monotonic requestId and queryRevision; stale/duplicate/late responses ignored.
    - Query change cancels old request, resets cursor, and clears out-of-scope checks.
    - Server-side sorting without local proxy re-sorting of the current page.
    - Error responses preserve usable data and expose retryLastQuery().
    - Optimistic-concurrency mutations with conflict retention and undo/redo history.
    - Clean disconnect/offline handling and safe dispose().
    """

    pageLoaded = Signal(object)  # DataSourceResponse
    loadFailed = Signal(str, object)  # error_message, DataSourceQuery
    loadingChanged = Signal(bool)
    queryChanged = Signal(object)  # DataSourceQuery
    selectionSnapshotChanged = Signal(object)  # SelectionSnapshot
    selectionCleared = Signal(list, str)
    offlineChanged = Signal(bool)
    editCommitted = Signal(object, dict, int)  # rowId, changes, newRevision
    editConflict = Signal(object, dict, dict, int)  # rowId, draftChanges, serverRecord, serverRevision
    editFailed = Signal(object, str)  # rowId, error
    historyChanged = Signal(bool, bool)  # canUndo, canRedo

    # Internal thread-marshaling signals (always queued back to GUI thread)
    _responseReceived = Signal(object, str)
    _mutationReceived = Signal(object, int)

    def __init__(
        self,
        grid: FluentDataGrid,
        source: PagedDataSource,
        *,
        columns: Optional[Sequence[DataColumn]] = None,
        pageSize: int = 100,
        maxCachedPages: int = 3,
        checkable: bool = True,
        editable: bool = True,
        history: Optional[DataEditHistory] = None,
        useCache: bool = True,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent or grid)
        self._grid = grid
        self._source = source
        self._pageSize = max(1, int(pageSize))
        self._useCache = bool(useCache)
        self._history = history if history is not None else DataEditHistory()
        self._disposed = False
        self._offline = False
        self._loading = False
        self._suppressSortSignal = False
        self._suppressCellEditSignal = False

        # Query state
        self._filters: Optional[FilterGroup] = None
        self._searchText = ""
        self._sort: Tuple[Tuple[str, str], ...] = ()
        self._queryRevision = 1
        self._nextRequestId = 1
        self._nextMutationId = 1
        self._activeRequestId: Optional[int] = None
        self._expectedCursor: Optional[str] = None
        self._currentCursor: Optional[str] = None
        self._nextCursor: Optional[str] = None
        self._prevCursor: Optional[str] = None
        self._cursorStack: List[Optional[str]] = []
        self._pageIndex = 0
        self._totalCount: Optional[int] = None
        self._lastQuery: Optional[DataSourceQuery] = None
        self._lastError: Optional[str] = None
        self._retainedDrafts: Dict[Any, _RetainedDraft] = {}
        self._pendingMutations: Dict[int, _PendingMutation] = {}
        self._historyActionInFlight: Optional[str] = None

        # Telemetry
        self.requestCount = 0
        self.acceptedResponseCount = 0
        self.ignoredResponseCount = 0
        self.ignoredMutationCount = 0
        self.firstLoadMs: Optional[float] = None
        self.lastPageTurnMs: Optional[float] = None
        self._pendingStartTime: Optional[float] = None

        # Install PagedDataGridModel onto existing FluentDataGrid via setSourceModel
        cols = list(columns) if columns is not None else grid.columns()
        self._model = PagedDataGridModel(
            columns=cols,
            checkable=checkable,
            idField=source.idField,
            editable=editable,
            maxCachedPages=maxCachedPages,
            parent=grid,
        )
        self._grid.setSourceModel(self._model)
        self._grid.proxyModel().sort(-1, Qt.AscendingOrder)

        # Wire signals
        self._responseReceived.connect(self._handleResponse, Qt.QueuedConnection)
        self._mutationReceived.connect(self._handleMutationResult, Qt.QueuedConnection)
        self._model.crossPageCheckedChanged.connect(self._emitSelectionSnapshot)
        self._model.selectionCleared.connect(self.selectionCleared.emit)
        self._grid.selectionChanged.connect(self._emitSelectionSnapshot)
        self._grid.currentRecordChanged.connect(self._emitSelectionSnapshot)
        self._grid.sortChanged.connect(self._onGridSortChanged)
        self._grid.cellEdited.connect(self._onGridCellEdited)
        self.destroyed.connect(lambda *_a: self._markDisposedOnDestroy())

    # ------------------------------------------------------------------
    # Accessors & telemetry
    # ------------------------------------------------------------------
    def grid(self) -> FluentDataGrid:
        return self._grid

    def model(self) -> PagedDataGridModel:
        return self._model

    def source(self) -> PagedDataSource:
        return self._source

    def history(self) -> DataEditHistory:
        return self._history

    def isLoading(self) -> bool:
        return self._loading

    def isOffline(self) -> bool:
        return self._offline

    def lastError(self) -> Optional[str]:
        return self._lastError

    def queryRevision(self) -> int:
        return self._queryRevision

    def pageSize(self) -> int:
        return self._pageSize

    def pageIndex(self) -> int:
        return self._pageIndex

    def totalCount(self) -> Optional[int]:
        return self._totalCount

    def totalPages(self) -> Optional[int]:
        if self._totalCount is None:
            return None
        return max(1, (self._totalCount + self._pageSize - 1) // self._pageSize)

    def hasNextPage(self) -> bool:
        return self._nextCursor is not None

    def hasPrevPage(self) -> bool:
        return bool(self._cursorStack)

    def currentSort(self) -> Tuple[Tuple[str, str], ...]:
        return self._sort

    def currentFilters(self) -> Optional[FilterGroup]:
        return self._filters

    def retainedDraft(self, rowId: Any) -> Optional[Dict[str, Any]]:
        d = self._retainedDrafts.get(rowId)
        return dict(d.changes) if d is not None else None

    def retainedDrafts(self) -> Dict[Any, Dict[str, Any]]:
        return {rid: dict(d.changes) for rid, d in self._retainedDrafts.items()}

    def retainedDraftRevision(self, rowId: Any) -> Optional[int]:
        d = self._retainedDrafts.get(rowId)
        if d is None:
            return None
        return d.serverRevision if d.isConflict and d.serverRevision is not None else d.expectedRevision

    def discardDraft(self, rowId: Any) -> bool:
        return self._retainedDrafts.pop(rowId, None) is not None

    def retryDraft(
        self,
        rowId: Any,
        *,
        useServerRevision: bool = False,
        onComplete: Optional[Callable[[MutationResult], None]] = None,
    ) -> bool:
        draft = self._retainedDrafts.get(rowId)
        if draft is None or self._disposed:
            return False
        exp_rev = (
            int(draft.serverRevision)
            if (useServerRevision and draft.serverRevision is not None)
            else int(draft.expectedRevision)
        )
        self.submitEdit(
            rowId,
            draft.changes,
            expectedRevision=exp_rev,
            recordUndo=True,
            description=f"重试草稿 {rowId}",
            onComplete=onComplete,
        )
        return True

    def metrics(self) -> Dict[str, Any]:
        cache_stats = self._model.pageCacheStats()
        return {
            "requestCount": self.requestCount,
            "acceptedResponseCount": self.acceptedResponseCount,
            "ignoredResponseCount": self.ignoredResponseCount,
            "residentPages": cache_stats["residentPages"],
            "maxCachedPages": cache_stats["maxCachedPages"],
            "firstLoadMs": self.firstLoadMs,
            "lastPageTurnMs": self.lastPageTurnMs,
            "queryRevision": self._queryRevision,
        }

    def selectionSnapshot(self) -> SelectionSnapshot:
        return SelectionSnapshot(
            currentRowId=self._grid.currentRowId(),
            selectedRowIds=tuple(self._grid.selectedRowIds()),
            checkedRowIds=tuple(self._model.crossPageCheckedIds()),
            pageCheckedRowIds=tuple(self._model.checkedRowIds()),
        )

    def _emitSelectionSnapshot(self, *_args):
        if not self._disposed:
            self.selectionSnapshotChanged.emit(self.selectionSnapshot())

    # ------------------------------------------------------------------
    # Query lifecycle & pagination
    # ------------------------------------------------------------------
    def _cancelActive(self):
        req_id = self._activeRequestId
        # Always clear active identity & loading BEFORE calling source.cancel(),
        # so synchronous re-entrant callbacks inside cancel() cannot be accepted.
        self._activeRequestId = None
        self._expectedCursor = None
        self._pendingStartTime = None
        self._setLoading(False)
        if req_id is not None:
            try:
                self._source.cancel(req_id)
            except Exception:
                pass

    def _bumpRevisionAndResetCursor(self):
        self._cancelActive()
        self._queryRevision += 1
        self._currentCursor = None
        self._nextCursor = None
        self._prevCursor = None
        self._cursorStack.clear()
        self._pageIndex = 0
        self._model.clearPageCache()
        self._model.clearCrossPageChecks("query_changed")

    def setFilters(self, filters: Optional[FilterGroup], *, fetch: bool = True):
        self._filters = filters
        self._bumpRevisionAndResetCursor()
        if fetch:
            self.fetchCurrentPage()

    def setSearchText(self, text: str, *, fetch: bool = True):
        self._searchText = "" if text is None else str(text)
        self._bumpRevisionAndResetCursor()
        if fetch:
            self.fetchCurrentPage()

    def setSort(self, key: str, order: Optional[Qt.SortOrder], *, fetch: bool = True):
        if not key or order is None:
            self._sort = ()
            self._syncHeaderSortIndicator("", None)
        else:
            direction = "desc" if order == Qt.DescendingOrder else "asc"
            self._sort = ((str(key), direction),)
            self._syncHeaderSortIndicator(str(key), order)
        # Ensure Qt proxy model NEVER re-sorts current page locally
        self._grid.proxyModel().sort(-1, Qt.AscendingOrder)
        self._bumpRevisionAndResetCursor()
        if fetch:
            self.fetchCurrentPage()

    def setPageSize(self, pageSize: int, *, fetch: bool = True):
        self._pageSize = max(1, int(pageSize))
        self._bumpRevisionAndResetCursor()
        if fetch:
            self.fetchCurrentPage()

    def resetQuery(self, *, fetch: bool = True):
        self._filters = None
        self._searchText = ""
        self._sort = ()
        self._syncHeaderSortIndicator("", None)
        self._grid.proxyModel().sort(-1, Qt.AscendingOrder)
        self._bumpRevisionAndResetCursor()
        if fetch:
            self.fetchCurrentPage()

    def _syncHeaderSortIndicator(self, key: str, order: Optional[Qt.SortOrder]):
        header = self._grid.view().horizontalHeader()
        if not key or order is None:
            header.setSortIndicator(-1, Qt.AscendingOrder)
            return
        mcol = self._model.modelColumnForKey(key)
        if mcol >= 0:
            header.setSortIndicator(mcol, order)

    def _onGridSortChanged(self, col_key: str, order):
        if self._disposed or self._suppressSortSignal:
            return
        # Immediately undo proxy sorting so only the data source sorts!
        self._grid.proxyModel().sort(-1, Qt.AscendingOrder)
        self._suppressSortSignal = True
        try:
            if not col_key or order is None:
                self._sort = ()
                self._syncHeaderSortIndicator("", None)
            else:
                direction = "desc" if order == Qt.DescendingOrder else "asc"
                self._sort = ((str(col_key), direction),)
                self._syncHeaderSortIndicator(str(col_key), order)
            self._bumpRevisionAndResetCursor()
            self.fetchCurrentPage()
        finally:
            self._suppressSortSignal = False

    def nextPage(self) -> bool:
        if self._nextCursor is None:
            return False
        self._cursorStack.append(self._currentCursor)
        self._currentCursor = self._nextCursor
        self._pageIndex += 1
        self.fetchCurrentPage()
        return True

    def prevPage(self) -> bool:
        if not self._cursorStack:
            return False
        self._currentCursor = self._cursorStack.pop()
        self._pageIndex = max(0, self._pageIndex - 1)
        self.fetchCurrentPage()
        return True

    def refresh(self):
        self._model.clearPageCache()
        self.fetchCurrentPage()

    def retryLastQuery(self) -> bool:
        if self._lastQuery is None:
            self.fetchCurrentPage()
            return True
        self.fetchCurrentPage(cursor=self._lastQuery.cursor)
        return True

    def fetchCurrentPage(self, *, cursor: Optional[str] = None, bypassCache: bool = False):
        if self._disposed:
            return
        # Always cancel any in-flight request BEFORE checking cache, so a late
        # async nextPage() response can never overwrite a cached prevPage().
        self._cancelActive()
        target_cursor = self._currentCursor if cursor is None else cursor

        if self._useCache and not bypassCache:
            cached = self._model.getCachedPage(self._queryRevision, target_cursor)
            if cached is not None:
                records, revs, next_c, prev_c, total = cached
                self._nextCursor = next_c
                self._prevCursor = prev_c
                self._totalCount = total
                self._lastError = None
                self._suppressCellEditSignal = True
                try:
                    self._model.applyPage(
                        records,
                        queryRevision=self._queryRevision,
                        revisions=revs,
                        totalCount=total,
                    )
                finally:
                    self._suppressCellEditSignal = False
                self._grid.proxyModel().sort(-1, Qt.AscendingOrder)
                self._setLoading(False)
                self._grid.setState(ViewState.CONTENT)
                synth = DataSourceResponse(
                    requestId=0,
                    queryRevision=self._queryRevision,
                    records=tuple(records),
                    nextCursor=next_c,
                    prevCursor=prev_c,
                    totalCount=total,
                    cursor=target_cursor,
                    sourceId=self._source.sourceId,
                    revisions=revs,
                )
                self.pageLoaded.emit(synth)
                return

        # Clear _nextCursor while target page is unconfirmed so fast double-clicking
        # nextPage() cannot push duplicate cursors or desynchronize _pageIndex.
        self._nextCursor = None
        req_id = self._nextRequestId
        self._nextRequestId += 1
        self._activeRequestId = req_id
        self._expectedCursor = target_cursor

        query = DataSourceQuery(
            requestId=req_id,
            queryRevision=self._queryRevision,
            filters=self._filters,
            sort=self._sort,
            pageSize=self._pageSize,
            cursor=target_cursor,
            searchText=self._searchText,
        )
        self._lastQuery = query
        self.requestCount += 1
        self._pendingStartTime = time.perf_counter()
        self._setLoading(True)
        self.queryChanged.emit(query)

        expected_source = self._source.sourceId
        try:
            self._source.fetch(
                query,
                lambda resp, _src=expected_source: self._dispatchResponse(resp, _src),
            )
        except Exception as exc:
            # Handle synchronous fetch() exception cleanly without leaving loading stuck True
            if self._activeRequestId == req_id and not self._disposed:
                self._activeRequestId = None
                self._expectedCursor = None
                self._pendingStartTime = None
                self._lastError = str(exc) or "查询请求异常"
                self._setLoading(False)
                if isQtValid(self):
                    self.loadFailed.emit(self._lastError, query)

    def _dispatchResponse(self, response: DataSourceResponse, expectedSourceId: str):
        if self._disposed or not isQtValid(self):
            self.ignoredResponseCount += 1
            return
        if QThread.currentThread() == self.thread():
            self._handleResponse(response, expectedSourceId)
            return
        try:
            self._responseReceived.emit(response, expectedSourceId)
        except RuntimeError:
            self.ignoredResponseCount += 1

    def _markDisposedOnDestroy(self):
        self._disposed = True
        self._pendingMutations.clear()
        self._historyActionInFlight = None
        self._cancelActive()

    def _setLoading(self, loading: bool):
        loading = bool(loading)
        if loading != self._loading:
            self._loading = loading
            if isQtValid(self) and not self._disposed:
                self.loadingChanged.emit(loading)

    def _handleResponse(self, response: DataSourceResponse, expectedSourceId: str):
        if self._disposed or not isQtValid(self) or not isQtValid(self._grid) or not isQtValid(self._model):
            self.ignoredResponseCount += 1
            return

        # Strict O(1) acceptance guard: clearing _activeRequestId BEFORE emitting signals
        # rejects stale, cancelled, re-entrant, and duplicate responses without unbounded sets.
        if (
            self._activeRequestId is None
            or response.sourceId != expectedSourceId
            or response.sourceId != self._source.sourceId
            or response.queryRevision != self._queryRevision
            or response.requestId != self._activeRequestId
            or response.cursor != self._expectedCursor
        ):
            self.ignoredResponseCount += 1
            return

        elapsed_ms = (time.perf_counter() - self._pendingStartTime) * 1000.0 if self._pendingStartTime else 0.0
        self._activeRequestId = None
        self._expectedCursor = None
        self._pendingStartTime = None
        if self.firstLoadMs is None:
            self.firstLoadMs = elapsed_ms
        self.lastPageTurnMs = elapsed_ms
        self._setLoading(False)

        if not response.ok:
            # Preserve current usable data on error!
            self._lastError = response.error or "未知查询错误"
            if self._source.isOffline() if hasattr(self._source, "isOffline") else False:
                self._setOffline(True)
            self.loadFailed.emit(self._lastError, self._lastQuery)
            return

        self._setOffline(False)
        self._lastError = None
        self.acceptedResponseCount += 1
        self._nextCursor = response.nextCursor
        self._prevCursor = response.prevCursor
        self._totalCount = response.totalCount

        if self._useCache:
            self._model.cachePage(
                response.queryRevision,
                response.cursor,
                response.records,
                response.revisions,
                response.nextCursor,
                response.prevCursor,
                response.totalCount,
            )

        self._suppressCellEditSignal = True
        try:
            self._model.applyPage(
                response.records,
                queryRevision=response.queryRevision,
                revisions=response.revisions,
                totalCount=response.totalCount,
            )
        finally:
            self._suppressCellEditSignal = False

        # Guarantee proxy never re-sorts current page locally
        self._grid.proxyModel().sort(-1, Qt.AscendingOrder)
        self._grid.setState(ViewState.CONTENT)
        self.pageLoaded.emit(response)

    # ------------------------------------------------------------------
    # Offline / local fallback
    # ------------------------------------------------------------------
    def _setOffline(self, offline: bool):
        offline = bool(offline)
        if offline != self._offline:
            self._offline = offline
            self.offlineChanged.emit(offline)

    def disconnectSource(self):
        self._cancelActive()
        self._setLoading(False)
        self._setOffline(True)

    def fallbackToLocalRecords(self) -> List[dict]:
        """Detach remote fetching and populate a standard local FluentDataGridModel."""
        snapshot = self._model.records()
        cols = self._model.columns()
        id_field = self._model.idField()
        self.dispose()
        local_model = FluentDataGridModel(
            columns=cols,
            records=snapshot,
            checkable=True,
            idField=id_field,
            editable=True,
            parent=self._grid,
        )
        self._grid.setSourceModel(local_model)
        return snapshot

    # ------------------------------------------------------------------
    # Optimistic-concurrency editing & Undo/Redo
    # ------------------------------------------------------------------
    def _onGridCellEdited(self, rowId: Any, key: str, oldVal: Any, newVal: Any):
        if self._disposed or self._suppressCellEditSignal:
            return
        # Submit optimistic mutation; revert cell if rejected/conflicted while retaining draft
        self.submitEdit(rowId, {key: newVal}, previousValues={key: oldVal}, recordUndo=True)

    def submitEdit(
        self,
        rowId: Any,
        changes: Mapping[str, Any],
        *,
        expectedRevision: Optional[int] = None,
        previousValues: Optional[Mapping[str, Any]] = None,
        recordUndo: bool = True,
        description: str = "",
        onComplete: Optional[Callable[[MutationResult], None]] = None,
    ):
        self._submitMutation(
            rowId,
            changes,
            expectedRevision=expectedRevision,
            previousValues=previousValues,
            recordUndo=recordUndo,
            description=description,
            onComplete=onComplete,
        )

    def _submitMutation(
        self,
        rowId: Any,
        changes: Mapping[str, Any],
        *,
        expectedRevision: Optional[int] = None,
        previousValues: Optional[Mapping[str, Any]] = None,
        recordUndo: bool = True,
        description: str = "",
        onComplete: Optional[Callable[[MutationResult], None]] = None,
        historyAction: Optional[str] = None,
        historyEntry: Optional[DataEditEntry] = None,
    ):
        if self._disposed:
            if historyAction is not None:
                self._historyActionInFlight = None
            return
        exp_rev = self._model.rowRevision(rowId) if expectedRevision is None else int(expectedRevision)
        clean_changes = dict(changes)
        before_map = dict(previousValues) if previousValues is not None else {}
        if not before_map:
            rec = self._model.recordById(rowId)
            if rec is not None:
                before_map = {k: rec.get(k) for k in clean_changes.keys()}

        req_id = self._nextMutationId
        self._nextMutationId += 1
        req = MutationRequest(
            requestId=req_id,
            rowId=rowId,
            expectedRevision=exp_rev,
            changes=clean_changes,
        )
        self._pendingMutations[req_id] = _PendingMutation(
            requestId=req_id,
            rowId=rowId,
            expectedRevision=exp_rev,
            changes=clean_changes,
            beforeMap=before_map,
            recordUndo=recordUndo,
            description=description,
            onComplete=onComplete,
            historyAction=historyAction,
            historyEntry=historyEntry,
        )

        try:
            self._source.commitUpdate(
                req,
                lambda result, _rid=req_id: self._dispatchMutationResult(result, _rid),
            )
        except Exception as exc:
            self._handleMutationResult(
                MutationResult(
                    requestId=req_id,
                    rowId=rowId,
                    ok=False,
                    error=str(exc) or "保存请求异常",
                ),
                req_id,
            )

    def _dispatchMutationResult(self, result: MutationResult, req_id: int):
        if self._disposed or not isQtValid(self):
            self.ignoredMutationCount += 1
            return
        if QThread.currentThread() == self.thread():
            self._handleMutationResult(result, req_id)
            return
        try:
            self._mutationReceived.emit(result, req_id)
        except RuntimeError:
            self.ignoredMutationCount += 1

    def _handleMutationResult(self, result: MutationResult, req_id: int):
        if self._disposed or not isQtValid(self) or not isQtValid(self._model):
            self.ignoredMutationCount += 1
            return
        pending = self._pendingMutations.pop(req_id, None)
        if pending is None or result.requestId != req_id:
            self.ignoredMutationCount += 1
            return

        if pending.historyAction is not None:
            self._historyActionInFlight = None

        rowId = pending.rowId
        exp_rev = pending.expectedRevision
        clean_changes = pending.changes
        before_map = pending.beforeMap

        if result.ok:
            new_rev = int(result.newRevision if result.newRevision is not None else exp_rev + 1)
            self._retainedDrafts.pop(rowId, None)
            self._suppressCellEditSignal = True
            try:
                self._model.applyRowUpdate(rowId, clean_changes, new_rev)
            finally:
                self._suppressCellEditSignal = False
            if pending.historyAction == "undo":
                committed = self._history.commitUndo(new_rev, expectedEntry=pending.historyEntry)
                if committed is not None:
                    self.historyChanged.emit(self._history.canUndo(), self._history.canRedo())
            elif pending.historyAction == "redo":
                committed = self._history.commitRedo(new_rev, expectedEntry=pending.historyEntry)
                if committed is not None:
                    self.historyChanged.emit(self._history.canUndo(), self._history.canRedo())
            elif pending.recordUndo:
                self._history.push(
                    DataEditEntry(
                        rowId=rowId,
                        before=before_map,
                        after=clean_changes,
                        beforeRevision=exp_rev,
                        afterRevision=new_rev,
                        description=pending.description or f"编辑记录 {rowId}",
                    )
                )
                self.historyChanged.emit(self._history.canUndo(), self._history.canRedo())
            self.editCommitted.emit(rowId, dict(clean_changes), new_rev)
        elif result.conflict:
            srv_rec = dict(result.serverRecord or {})
            srv_rev = int(result.serverRevision if result.serverRevision is not None else exp_rev)
            self._retainedDrafts[rowId] = _RetainedDraft(
                changes=dict(clean_changes),
                expectedRevision=exp_rev,
                serverRevision=srv_rev,
                lastError=result.error or "修订冲突",
                isConflict=True,
            )
            self._suppressCellEditSignal = True
            try:
                if srv_rec:
                    self._model.applyRowUpdate(rowId, srv_rec, srv_rev)
                elif before_map and pending.historyAction is None:
                    self._model.applyRowUpdate(rowId, before_map, exp_rev)
            finally:
                self._suppressCellEditSignal = False
            self.editConflict.emit(rowId, dict(clean_changes), srv_rec, srv_rev)
        else:
            self._retainedDrafts[rowId] = _RetainedDraft(
                changes=dict(clean_changes),
                expectedRevision=exp_rev,
                lastError=result.error or "保存失败",
                isConflict=False,
            )
            self._suppressCellEditSignal = True
            try:
                if before_map and pending.historyAction is None:
                    self._model.applyRowUpdate(rowId, before_map, exp_rev)
            finally:
                self._suppressCellEditSignal = False
            self.editFailed.emit(rowId, result.error or "保存失败")

        if pending.onComplete is not None:
            pending.onComplete(result)

    def undo(self) -> bool:
        if self._disposed or self._historyActionInFlight is not None:
            return False
        entry = self._history.peekUndo()
        if entry is None:
            return False
        self._historyActionInFlight = "undo"
        self._submitMutation(
            entry.rowId,
            entry.before,
            expectedRevision=int(entry.afterRevision),
            previousValues=entry.after,
            recordUndo=False,
            description=entry.description,
            historyAction="undo",
            historyEntry=entry,
        )
        return True

    def redo(self) -> bool:
        if self._disposed or self._historyActionInFlight is not None:
            return False
        entry = self._history.peekRedo()
        if entry is None:
            return False
        self._historyActionInFlight = "redo"
        self._submitMutation(
            entry.rowId,
            entry.after,
            expectedRevision=int(entry.beforeRevision),
            previousValues=entry.before,
            recordUndo=False,
            description=entry.description,
            historyAction="redo",
            historyEntry=entry,
        )
        return True

    # ------------------------------------------------------------------
    # Teardown
    # ------------------------------------------------------------------
    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        self._pendingMutations.clear()
        self._historyActionInFlight = None
        self._cancelActive()
        self._setLoading(False)
        pairs = (
            (self._responseReceived, self._handleResponse),
            (self._mutationReceived, self._handleMutationResult),
            (self._model.crossPageCheckedChanged, self._emitSelectionSnapshot),
            (self._model.selectionCleared, self.selectionCleared.emit),
            (self._grid.selectionChanged, self._emitSelectionSnapshot),
            (self._grid.currentRecordChanged, self._emitSelectionSnapshot),
            (self._grid.sortChanged, self._onGridSortChanged),
            (self._grid.cellEdited, self._onGridCellEdited),
        )
        for sig, slot in pairs:
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
