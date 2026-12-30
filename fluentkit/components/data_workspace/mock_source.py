# coding:utf-8
"""Controllable local async paged data source simulator (zero network dependency).

Supports 100,000+ records via deterministic lazy generation, opaque cursors,
out-of-order/duplicate/late response delivery, error injection, offline mode,
and optimistic-concurrency revision conflict simulation.
"""

from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from PySide6.QtCore import QTimer

from .contracts import (
    DataSourceQuery,
    DataSourceResponse,
    MutationRequest,
    MutationResult,
)
from .filter_builder import (
    FilterFieldSpec,
    FilterFieldType,
    FilterGroup,
    evaluate_filter,
    validate_filter,
)


def default_file_filter_schema() -> Dict[str, FilterFieldSpec]:
    """Standard FilterBuilder schema matching FileManagerPage records."""
    return {
        "name": FilterFieldSpec("name", "名称", FilterFieldType.TEXT),
        "type_label": FilterFieldSpec(
            "type_label",
            "类型",
            FilterFieldType.ENUM,
            options=("文件夹", "配置", "点云", "文档", "图像", "日志"),
        ),
        "status": FilterFieldSpec(
            "status",
            "状态",
            FilterFieldType.ENUM,
            options=("ready", "processing", "warning", "error", "archived"),
        ),
        "size_kb": FilterFieldSpec("size_kb", "大小 (KB)", FilterFieldType.NUMBER),
        "owner": FilterFieldSpec("owner", "负责人", FilterFieldType.TEXT),
        "readonly": FilterFieldSpec("readonly", "只读", FilterFieldType.BOOL),
        "mtime": FilterFieldSpec("mtime", "修改时间", FilterFieldType.DATE),
    }


def _encode_cursor(offset: int, revision: int) -> str:
    return f"r{revision}:o{max(0, int(offset))}"


def _decode_cursor(cursor: Optional[str], expected_revision: int) -> int:
    if not cursor:
        return 0
    if not isinstance(cursor, str) or ":" not in cursor:
        return 0
    rev_part, off_part = cursor.split(":", 1)
    if not rev_part.startswith("r") or not off_part.startswith("o"):
        return 0
    try:
        rev = int(rev_part[1:])
        off = int(off_part[1:])
    except ValueError:
        return 0
    if rev != expected_revision:
        return 0
    return max(0, off)


def _sort_key_value(val: Any):
    if val is None:
        return (1, "")
    if isinstance(val, datetime):
        return (0, (val.year, val.month, val.day, val.hour, val.minute, val.second, val.microsecond))
    if isinstance(val, bool):
        return (0, int(val))
    if isinstance(val, (int, float)):
        return (0, float(val))
    return (0, str(val).lower())


_CATEGORIES = ("文件夹", "配置", "点云", "文档", "图像", "日志")
_EXTS = {
    "文件夹": "",
    "配置": ".json",
    "点云": ".pcd",
    "文档": ".md",
    "图像": ".png",
    "日志": ".log",
}
_STATUSES = ("ready", "processing", "warning", "error", "archived")
_OWNERS = ("liber", "lidar-team", "qa", "vision", "system", "docs")
_BASE_TIME = datetime(2026, 12, 23, 18, 0)


class MockPagedDataSource:
    """Deterministic async-capable data source simulator.

    For large synthetic datasets (e.g. 100,000 rows), records are generated lazily
    by index unless mutated, avoiding expensive upfront copies in tests and demos.
    """

    def __init__(
        self,
        records: Optional[Sequence[Mapping[str, Any]]] = None,
        *,
        totalSynthetic: int = 100_000,
        idField: str = "id",
        sourceId: str = "mock-source",
        schema: Optional[Mapping[str, FilterFieldSpec]] = None,
        delayMs: int = 0,
        manualDispatch: bool = False,
        searchFields: Sequence[str] = ("name", "type_label", "owner", "status"),
    ):
        self._sourceId = str(sourceId)
        self._idField = str(idField)
        self._schema = dict(schema) if schema is not None else default_file_filter_schema()
        self._delayMs = max(0, int(delayMs))
        self._manualDispatch = bool(manualDispatch)
        self._searchFields = tuple(searchFields)

        if records is not None:
            self._staticRecords: Optional[List[Dict[str, Any]]] = [dict(r) for r in records]
            self._totalSynthetic = len(self._staticRecords)
        else:
            self._staticRecords = None
            self._totalSynthetic = max(0, int(totalSynthetic))

        self._overrides: Dict[Any, Dict[str, Any]] = {}
        self._revisions: Dict[Any, int] = {}
        self._deletedIds: set = set()
        self._pending: Dict[int, Tuple[DataSourceQuery, Callable[[DataSourceResponse], None]]] = {}
        self._cancelledIds: set = set()
        self._failNextError: Optional[str] = None
        self._offline = False
        self._nextTimerHandles: List[QTimer] = []

        # Telemetry
        self.requestCount = 0
        self.cancelledCount = 0
        self.completedCount = 0
        self.mutationCount = 0

    # ------------------------------------------------------------------
    # Protocol properties
    # ------------------------------------------------------------------
    @property
    def sourceId(self) -> str:
        return self._sourceId

    @property
    def idField(self) -> str:
        return self._idField

    def filterSchema(self) -> Dict[str, FilterFieldSpec]:
        return dict(self._schema)

    def totalAvailableCount(self) -> int:
        if self._staticRecords is not None:
            return sum(1 for r in self._staticRecords if r.get(self._idField) not in self._deletedIds)
        return self._totalSynthetic - len(self._deletedIds)

    # ------------------------------------------------------------------
    # Record synthesis & lookup
    # ------------------------------------------------------------------
    def _synthesize_row(self, idx: int) -> Dict[str, Any]:
        rid = idx + 1
        if rid in self._overrides:
            return dict(self._overrides[rid])
        cat = _CATEGORIES[idx % len(_CATEGORIES)]
        is_folder = cat == "文件夹"
        ext = _EXTS[cat]
        name = f"folder_{idx:05d}" if is_folder else f"asset_{idx:05d}{ext}"
        return {
            self._idField: rid,
            "name": name,
            "type_label": cat,
            "size_kb": None if is_folder else round(8.0 + ((idx * 37.3) % 4500.0), 1),
            "mtime": _BASE_TIME - timedelta(minutes=idx * 5),
            "status": _STATUSES[idx % len(_STATUSES)],
            "readonly": (idx % 9 == 0),
            "owner": _OWNERS[idx % len(_OWNERS)],
        }

    def getRecordById(self, rowId: Any) -> Optional[Dict[str, Any]]:
        if rowId in self._deletedIds:
            return None
        if rowId in self._overrides:
            return dict(self._overrides[rowId])
        if self._staticRecords is not None:
            for r in self._staticRecords:
                if r.get(self._idField) == rowId:
                    return dict(r)
            return None
        if isinstance(rowId, int) and 1 <= rowId <= self._totalSynthetic:
            return self._synthesize_row(rowId - 1)
        return None

    def getRevision(self, rowId: Any) -> int:
        return int(self._revisions.get(rowId, 1))

    def bumpRevision(self, rowId: Any, patch: Optional[Mapping[str, Any]] = None) -> int:
        """Simulate an external/server-side concurrent edit raising the row revision."""
        rec = self.getRecordById(rowId)
        if rec is None:
            raise KeyError(f"Unknown rowId: {rowId!r}")
        if patch:
            rec.update(dict(patch))
        self._overrides[rowId] = rec
        new_rev = self.getRevision(rowId) + 1
        self._revisions[rowId] = new_rev
        return new_rev

    # ------------------------------------------------------------------
    # Control knobs for testing / demos
    # ------------------------------------------------------------------
    def setOffline(self, offline: bool):
        self._offline = bool(offline)

    def isOffline(self) -> bool:
        return self._offline

    def failNextFetch(self, message: str = "模拟网络超时"):
        self._failNextError = str(message)

    def pendingRequestIds(self) -> List[int]:
        return list(self._pending.keys())

    def inFlightCount(self) -> int:
        return len(self._pending)

    def _build_response(self, query: DataSourceQuery, force_error: Optional[str] = None) -> DataSourceResponse:
        if force_error is not None:
            return DataSourceResponse(
                requestId=query.requestId,
                queryRevision=query.queryRevision,
                cursor=query.cursor,
                sourceId=self._sourceId,
                error=force_error,
            )
        if self._offline:
            return DataSourceResponse(
                requestId=query.requestId,
                queryRevision=query.queryRevision,
                cursor=query.cursor,
                sourceId=self._sourceId,
                error="数据源离线",
            )

        if query.filters is not None:
            try:
                validate_filter(query.filters, self._schema)
            except Exception as exc:
                return DataSourceResponse(
                    requestId=query.requestId,
                    queryRevision=query.queryRevision,
                    cursor=query.cursor,
                    sourceId=self._sourceId,
                    error=f"筛选条件无效：{exc}",
                )

        needle = query.searchText.strip().lower()
        has_filter = query.filters is not None and not (
            isinstance(query.filters, FilterGroup) and query.filters.isEmpty()
        )
        has_sort = bool(query.sort)

        # Fast path: synthetic source with no filter/search/sort slices O(pageSize)!
        if (
            self._staticRecords is None
            and not needle
            and not has_filter
            and not has_sort
            and not self._deletedIds
        ):
            total = self._totalSynthetic
            offset = _decode_cursor(query.cursor, query.queryRevision)
            end = min(total, offset + query.pageSize)
            rows = tuple(self._synthesize_row(i) for i in range(offset, end))
            revs = {r[self._idField]: self.getRevision(r[self._idField]) for r in rows}
            next_cursor = _encode_cursor(end, query.queryRevision) if end < total else None
            prev_cursor = _encode_cursor(max(0, offset - query.pageSize), query.queryRevision) if offset > 0 else None
            return DataSourceResponse(
                requestId=query.requestId,
                queryRevision=query.queryRevision,
                records=rows,
                nextCursor=next_cursor,
                prevCursor=prev_cursor,
                totalCount=total,
                cursor=query.cursor,
                sourceId=self._sourceId,
                revisions=revs,
            )

        # General path: scan + filter + stable sort (with id tie-breaker)
        if self._staticRecords is not None:
            source_iter = (
                self._overrides.get(r.get(self._idField), r)
                for r in self._staticRecords
                if r.get(self._idField) not in self._deletedIds
            )
        else:
            source_iter = (
                self._synthesize_row(i)
                for i in range(self._totalSynthetic)
                if (i + 1) not in self._deletedIds
            )

        matched: List[Dict[str, Any]] = []
        for rec in source_iter:
            if needle:
                hay = " ".join(str(rec.get(f, "")) for f in self._searchFields).lower()
                if needle not in hay:
                    continue
            if has_filter and not evaluate_filter(query.filters, rec):
                continue
            matched.append(dict(rec))

        if has_sort:
            # Stable multi-key sort with id as final tie-breaker
            matched.sort(key=lambda r: _sort_key_value(r.get(self._idField)))
            for key, direction in reversed(query.sort):
                reverse = direction == "desc"
                matched.sort(key=lambda r, k=key: _sort_key_value(r.get(k)), reverse=reverse)

        total = len(matched)
        offset = _decode_cursor(query.cursor, query.queryRevision)
        end = min(total, offset + query.pageSize)
        page_rows = tuple(matched[offset:end])
        revs = {r[self._idField]: self.getRevision(r[self._idField]) for r in page_rows}
        next_cursor = _encode_cursor(end, query.queryRevision) if end < total else None
        prev_cursor = _encode_cursor(max(0, offset - query.pageSize), query.queryRevision) if offset > 0 else None
        return DataSourceResponse(
            requestId=query.requestId,
            queryRevision=query.queryRevision,
            records=page_rows,
            nextCursor=next_cursor,
            prevCursor=prev_cursor,
            totalCount=total,
            cursor=query.cursor,
            sourceId=self._sourceId,
            revisions=revs,
        )

    # ------------------------------------------------------------------
    # Async fetch / manual dispatch / cancel
    # ------------------------------------------------------------------
    def fetch(
        self,
        query: DataSourceQuery,
        callback: Callable[[DataSourceResponse], None],
    ) -> None:
        self.requestCount += 1
        err = self._failNextError
        self._failNextError = None

        if self._manualDispatch:
            self._pending[query.requestId] = (query, callback)
            if err is not None:
                # Attach forced error for when dispatched
                self._pending[query.requestId] = (query, lambda resp, _e=err, _cb=callback: _cb(
                    DataSourceResponse(
                        requestId=resp.requestId,
                        queryRevision=resp.queryRevision,
                        cursor=resp.cursor,
                        sourceId=self._sourceId,
                        error=_e,
                    )
                ))
            return

        if self._delayMs > 0:
            self._pending[query.requestId] = (query, callback)

            def _fire(rid=query.requestId, _err=err):
                if rid not in self._pending:
                    return
                q, cb = self._pending.pop(rid)
                if rid in self._cancelledIds:
                    self._cancelledIds.discard(rid)
                    return
                resp = self._build_response(q, force_error=_err)
                self.completedCount += 1
                cb(resp)

            QTimer.singleShot(self._delayMs, _fire)
            return

        # Immediate non-blocking dispatch
        resp = self._build_response(query, force_error=err)
        self.completedCount += 1
        callback(resp)

    def dispatch(self, requestId: int, *, error: Optional[str] = None, keepPending: bool = False) -> Optional[DataSourceResponse]:
        """Manually deliver a pending response (for out-of-order/duplicate/late tests)."""
        entry = self._pending.get(requestId)
        if entry is None:
            return None
        query, cb = entry
        if not keepPending:
            self._pending.pop(requestId, None)
        resp = self._build_response(query, force_error=error)
        self.completedCount += 1
        cb(resp)
        return resp

    def cancel(self, requestId: int) -> bool:
        self._cancelledIds.add(requestId)
        if requestId in self._pending:
            self.cancelledCount += 1
            if not self._manualDispatch:
                self._pending.pop(requestId, None)
            return True
        return False

    def commitUpdate(
        self,
        request: MutationRequest,
        callback: Callable[[MutationResult], None],
    ) -> None:
        self.mutationCount += 1
        if self._offline:
            callback(
                MutationResult(
                    requestId=request.requestId,
                    rowId=request.rowId,
                    ok=False,
                    error="数据源离线，无法保存修改",
                )
            )
            return

        current = self.getRecordById(request.rowId)
        if current is None:
            callback(
                MutationResult(
                    requestId=request.requestId,
                    rowId=request.rowId,
                    ok=False,
                    error=f"记录不存在：{request.rowId!r}",
                )
            )
            return

        server_rev = self.getRevision(request.rowId)
        if int(request.expectedRevision) != server_rev:
            callback(
                MutationResult(
                    requestId=request.requestId,
                    rowId=request.rowId,
                    ok=False,
                    conflict=True,
                    serverRecord=dict(current),
                    serverRevision=server_rev,
                    error=f"修订冲突：本地 v{request.expectedRevision}，远端 v{server_rev}",
                )
            )
            return

        updated = dict(current)
        for k, v in request.changes.items():
            if k == self._idField:
                continue
            updated[k] = v
        new_rev = server_rev + 1
        self._overrides[request.rowId] = updated
        self._revisions[request.rowId] = new_rev
        callback(
            MutationResult(
                requestId=request.requestId,
                rowId=request.rowId,
                ok=True,
                newRevision=new_rev,
                record=dict(updated),
            )
        )
