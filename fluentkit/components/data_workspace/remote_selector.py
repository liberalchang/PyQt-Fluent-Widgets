# coding:utf-8
"""Reusable searchable remote single/multi selector with 100k paged caching.

Provides:
- Data models: ``RemoteOption``, ``RemoteOptionPage``
- Source protocol: ``RemoteOptionSource``
- Deterministic 100k virtual source: ``Deterministic100kRemoteOptionSource``
- Widgets: ``RemoteSearchSelector``, ``RemoteSingleSelector``, ``RemoteMultiSelector``

Key guarantees:
- Business-ID-first selection keyed strictly by ``option.id`` (never by label text).
- Cross-page and cross-search selection persistence.
- Latest-query-wins gating via ``RequestEpochGuard`` and bounded LRU paging via
  ``AsyncPagedWindowCache``.
- Invalidated / deleted selected option detection with inline explanation,
  accessible tooltip/name, and one-click removal.
- Keyboard-first interaction, bilingual copy (``zh_CN`` / ``en_US``), Light / Dark /
  High Contrast styling, and zero heavy optional dependencies.
"""

from __future__ import annotations

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import threading
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Optional,
    Protocol,
    Sequence,
    Set,
    Tuple,
    runtime_checkable,
)
import weakref

from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QObject,
    QThread,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    semanticColor,
)
from ...common.material_surface import (
    control_state_spec,
    is_high_contrast,
    subscribe_material_surface,
    unsubscribe_material_surface,
)
from ..layout.flow_layout import FlowLayout
from ..widgets._m3_utils import isQtValid
from ..widgets.button import PrimaryPushButton, PushButton
from ..widgets.feedback_notification import Pager
from ..widgets.inputs_selection import Chip
from ..widgets.label import BodyLabel, CaptionLabel, StrongBodyLabel
from ..widgets.line_edit import SearchLineEdit
from ._remote_selector_views import (
    _RemoteOptionDelegate,
    _SelectedOptionsPopup,
)
from .workflow_guard import (
    AsyncPagedWindowCache,
    RequestEpochGuard,
    RequestToken,
)

_MAX_INDEX_CACHE = 16
_MAX_CHIP_ROWS = 2
_SCAN_EXECUTOR: Optional[ThreadPoolExecutor] = None
_SCAN_EXECUTOR_LOCK = threading.Lock()


def _get_scan_executor() -> ThreadPoolExecutor:
    global _SCAN_EXECUTOR
    with _SCAN_EXECUTOR_LOCK:
        if _SCAN_EXECUTOR is None:
            _SCAN_EXECUTOR = ThreadPoolExecutor(
                max_workers=2,
                thread_name_prefix="fluent-remote-scan",
            )
        return _SCAN_EXECUTOR


class _GuiCallbackBridge(QObject):
    """Marshals callbacks emitted from background threads onto the application thread.

    The bridge is always bound to ``QCoreApplication.instance().thread()`` even when
    the owning source is constructed (or first used) on a background thread whose
    event loop exits immediately afterwards.
    """

    invoke = Signal(object)

    def __init__(self):
        super().__init__()
        app = QCoreApplication.instance()
        if app is not None and self.thread() != app.thread():
            self.moveToThread(app.thread())
        self.invoke.connect(self._run, Qt.ConnectionType.QueuedConnection)

    def _run(self, callback: object) -> None:
        if callable(callback):
            callback()


# ---------------------------------------------------------------------------
# Data Models & Source Protocol
# ---------------------------------------------------------------------------


@dataclass
class RemoteOption:
    """Single option returned by a remote option source."""

    id: str
    label: str
    description: str = ""
    group: str = ""
    enabled: bool = True
    invalid: bool = False
    invalidReason: str = ""
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RemoteOptionPage:
    """One 1-indexed page of remote options."""

    items: List[RemoteOption]
    totalCount: int
    page: int
    pageSize: int
    query: str = ""


@runtime_checkable
class RemoteOptionSource(Protocol):
    """Async/deferred source protocol returning cancellation callables."""

    def fetchPage(
        self,
        query: str,
        page: int,
        pageSize: int,
        onSuccess: Callable[[RemoteOptionPage], None],
        onError: Callable[[str], None],
    ) -> Callable[[], None]:
        ...

    def resolveByIds(
        self,
        ids: Sequence[str],
        onSuccess: Callable[[Dict[str, RemoteOption]], None],
        onError: Callable[[str], None],
    ) -> Callable[[], None]:
        ...


# ---------------------------------------------------------------------------
# Deterministic 100k Virtual Source with Fault Injection
# ---------------------------------------------------------------------------

_GROUPS: Tuple[str, ...] = (
    "Sensors",
    "LiDAR",
    "Vision",
    "Actuators",
    "Gateways",
    "Storage",
)
_GROUP_ZH: Tuple[str, ...] = (
    "标准传感器",
    "激光雷达",
    "视觉相机",
    "伺服执行器",
    "边缘网关",
    "归档存储",
)
_LABEL_PREFIX: Tuple[str, ...] = (
    "Sensor Node",
    "LiDAR Scanner",
    "Vision Camera",
    "Servo Actuator",
    "Edge Gateway",
    "Archive Volume",
)
_ZONES: Tuple[str, ...] = ("A", "B", "C", "D", "E", "F", "G", "H")
_GROUP_TOKENS_LOWER: Tuple[str, ...] = tuple(g.lower() for g in _GROUPS)
_GROUP_ZH_TOKENS_LOWER: Tuple[str, ...] = tuple(z.lower() for z in _GROUP_ZH)
_LABEL_PREFIX_TOKENS_LOWER: Tuple[str, ...] = tuple(p.lower() for p in _LABEL_PREFIX)
_ZONE_STR_LOWER: Tuple[str, ...] = tuple(f"zone {z.lower()}" for z in _ZONES)


@dataclass
class _PendingCallback:
    kind: str
    description: str
    deliver: Callable[[], None]
    cancelled: bool = False


class Deterministic100kRemoteOptionSource:
    """Deterministic virtual 100,000-record option source with zero heavy deps.

    Features:
    - O(1) virtual page generation for empty queries.
    - Compact filtered scan cached by normalized query string.
    - Intentional duplicate display labels (``"Standard Sensor"``) with distinct
      business IDs (``OPT-000001``, ``OPT-000002``, ``OPT-000003``, ...).
    - Dynamic server-side invalidation, deletion, and restoration by business ID.
    - Deterministic fault injection for out-of-order responses, errors, and empty results.
    """

    def __init__(self, totalCount: int = 100_000):
        self._totalCount = max(0, int(totalCount))
        self._invalidated: Dict[str, str] = {}
        self._deleted: Dict[str, str] = {}
        self._queryIndexCache: "OrderedDict[str, List[int]]" = OrderedDict()
        self._pending: List[_PendingCallback] = []
        self._slowOutOfOrder: bool = False
        self._holdNextQuery: bool = False
        self._holdArmedForSlow: bool = False
        self._injectQueryError: bool = False
        self._errorMessage: str = "Simulated remote query failure"
        self._simulateEmpty: bool = False
        self._cancelledCount: int = 0
        self._fetchCallCount: int = 0
        self._resolveCallCount: int = 0
        self._dataVersion: int = 0
        self._lock = threading.RLock()
        self._callbackBridge: Optional[_GuiCallbackBridge] = None
        if QCoreApplication.instance() is not None:
            self._callbackBridge = _GuiCallbackBridge()

    @property
    def totalCount(self) -> int:
        with self._lock:
            return self._totalCount

    @property
    def slowOutOfOrder(self) -> bool:
        with self._lock:
            return self._slowOutOfOrder

    @slowOutOfOrder.setter
    def slowOutOfOrder(self, enabled: bool) -> None:
        self.setSlowOutOfOrder(enabled)

    @property
    def injectQueryError(self) -> bool:
        with self._lock:
            return self._injectQueryError

    @injectQueryError.setter
    def injectQueryError(self, enabled: bool) -> None:
        self.setInjectQueryError(enabled)

    @property
    def simulateEmpty(self) -> bool:
        with self._lock:
            return self._simulateEmpty

    @simulateEmpty.setter
    def simulateEmpty(self, enabled: bool) -> None:
        self.setSimulateEmpty(enabled)

    @property
    def cancelledCount(self) -> int:
        with self._lock:
            return self._cancelledCount

    @property
    def fetchCallCount(self) -> int:
        with self._lock:
            return self._fetchCallCount

    @property
    def resolveCallCount(self) -> int:
        with self._lock:
            return self._resolveCallCount

    def setSlowOutOfOrder(self, enabled: bool) -> None:
        flag = bool(enabled)
        with self._lock:
            self._slowOutOfOrder = flag
            self._holdArmedForSlow = flag

    def setHoldNextQuery(self, enabled: bool = True) -> None:
        with self._lock:
            self._holdNextQuery = bool(enabled)

    def setInjectQueryError(self, enabled: bool, message: Optional[str] = None) -> None:
        with self._lock:
            self._injectQueryError = bool(enabled)
            if message is not None:
                self._errorMessage = str(message)

    def setSimulateEmpty(self, enabled: bool) -> None:
        with self._lock:
            self._simulateEmpty = bool(enabled)

    def clearFaults(self) -> None:
        with self._lock:
            self._slowOutOfOrder = False
            self._holdNextQuery = False
            self._holdArmedForSlow = False
            self._injectQueryError = False
            self._simulateEmpty = False

    def pendingCount(self) -> int:
        with self._lock:
            return len(self._pending)

    def flushPending(
        self,
        *,
        oldestFirst: bool = True,
        includeCancelled: bool = True,
    ) -> int:
        """Deliver held async responses deterministically.

        Defaults to ``includeCancelled=True`` to simulate unstoppable in-flight
        network responses arriving late so callers can prove epoch-guard rejection.
        """
        with self._lock:
            if not self._pending:
                return 0
            batch = list(self._pending)
            self._pending.clear()
        if not oldestFirst:
            batch.reverse()
        delivered = 0
        for entry in batch:
            if entry.cancelled and not includeCancelled:
                continue
            entry.deliver()
            delivered += 1
        return delivered

    def invalidateOption(
        self,
        optionId: str,
        reason: str = "Option invalidated on server",
    ) -> None:
        key = str(optionId).strip()
        if not key:
            return
        with self._lock:
            self._invalidated[key] = str(reason) or "Option invalidated on server"

    def deleteOption(
        self,
        optionId: str,
        reason: str = "Option deleted on server",
    ) -> None:
        key = str(optionId).strip()
        if not key:
            return
        with self._lock:
            self._deleted[key] = str(reason) or "Option deleted on server"
            self._invalidated.pop(key, None)
            self._dataVersion += 1
            self._queryIndexCache.clear()

    def restoreOption(self, optionId: str) -> None:
        key = str(optionId).strip()
        with self._lock:
            self._invalidated.pop(key, None)
            if key in self._deleted:
                self._deleted.pop(key, None)
                self._dataVersion += 1
                self._queryIndexCache.clear()

    @staticmethod
    def _parse_id_index(optionId: str, totalCount: int) -> Optional[int]:
        if not optionId.startswith("OPT-"):
            return None
        raw = optionId[4:]
        if not raw.isdigit():
            return None
        idx = int(raw) - 1
        if 0 <= idx < totalCount:
            return idx
        return None

    def _index_for_id(self, optionId: str) -> Optional[int]:
        with self._lock:
            return self._parse_id_index(optionId, self._totalCount)

    def _build_option(self, index: int, *, includeDeletedAsInvalid: bool = False) -> Optional[RemoteOption]:
        opt_id = f"OPT-{index + 1:06d}"
        if opt_id in self._deleted:
            if not includeDeletedAsInvalid:
                return None
            reason = self._deleted[opt_id]
            base_opt = self._build_raw_option(index, opt_id)
            base_opt.enabled = False
            base_opt.invalid = True
            base_opt.invalidReason = reason
            return base_opt

        opt = self._build_raw_option(index, opt_id)
        if opt_id in self._invalidated:
            opt.enabled = False
            opt.invalid = True
            opt.invalidReason = self._invalidated[opt_id]
        return opt

    @staticmethod
    def _build_raw_option(index: int, opt_id: str) -> RemoteOption:
        if index < 3:
            zone = _ZONES[index]
            return RemoteOption(
                id=opt_id,
                label="Standard Sensor",
                description=f"Standard Sensor · Bay {index + 1:02d} · Zone {zone} · 标准传感器",
                group="Sensors",
                enabled=True,
                meta={"index": index, "zone": zone, "alias_zh": "标准传感器"},
            )
        bucket = index % 6
        group = _GROUPS[bucket]
        zh_alias = _GROUP_ZH[bucket]
        zone = _ZONES[index % len(_ZONES)]
        seq = index // 6
        if bucket == 0 and (index % 18 == 0):
            label = "Standard Sensor"
        else:
            label = f"{_LABEL_PREFIX[bucket]} {seq:05d}"
        return RemoteOption(
            id=opt_id,
            label=label,
            description=f"{group} · Zone {zone} · Bay {(index % 16) + 1:02d} · {zh_alias}",
            group=group,
            enabled=True,
            meta={"index": index, "zone": zone, "alias_zh": zh_alias},
        )

    def _peek_index_cache(self, query_lower: str) -> Optional[List[int]]:
        with self._lock:
            cached = self._queryIndexCache.get(query_lower)
            if cached is not None:
                self._queryIndexCache.move_to_end(query_lower)
                return cached
            return None

    def _store_index_cache(self, query_lower: str, result: List[int]) -> None:
        with self._lock:
            if query_lower in self._queryIndexCache:
                self._queryIndexCache[query_lower] = result
                self._queryIndexCache.move_to_end(query_lower)
            else:
                self._queryIndexCache[query_lower] = result
                while len(self._queryIndexCache) > _MAX_INDEX_CACHE:
                    self._queryIndexCache.popitem(last=False)

    def _compute_matching_indices(
        self,
        query_lower: str,
        deleted_ids: Sequence[str],
        total: int,
    ) -> List[int]:
        deleted_set = set(deleted_ids)
        if query_lower.startswith("opt-") and query_lower[4:].isdigit() and len(query_lower) == 10:
            idx = self._parse_id_index(query_lower.upper(), total)
            if idx is not None and f"OPT-{idx + 1:06d}" not in deleted_set:
                return [idx]
            return []

        deleted_indices = {
            idx
            for opt_id in deleted_set
            for idx in (self._parse_id_index(opt_id, total),)
            if idx is not None
        }
        if query_lower == "":
            return [index for index in range(total) if index not in deleted_indices]

        matches: List[int] = []
        std_sensor = query_lower in "standard sensor"
        small_constant = (
            std_sensor
            or query_lower in "sensors"
            or query_lower in "标准传感器"
        )
        bucket_match = tuple(
            query_lower in _GROUP_TOKENS_LOWER[b]
            or query_lower in _GROUP_ZH_TOKENS_LOWER[b]
            or query_lower in _LABEL_PREFIX_TOKENS_LOWER[b]
            for b in range(len(_GROUPS))
        )
        zone_match = tuple(query_lower in z for z in _ZONE_STR_LOWER)
        for index in range(min(3, total)):
            if index in deleted_indices:
                continue
            if (
                small_constant
                or query_lower in f"opt-{index + 1:06d}"
                or query_lower in f"bay {index + 1:02d}"
                or query_lower in f"zone {_ZONES[index].lower()}"
            ):
                matches.append(index)
        for index in range(3, total):
            if index in deleted_indices:
                continue
            bucket = index % 6
            if bucket_match[bucket]:
                matches.append(index)
                continue
            if bucket == 0 and (index % 18 == 0) and std_sensor:
                matches.append(index)
                continue
            if query_lower in f"opt-{index + 1:06d}":
                matches.append(index)
                continue
            if zone_match[index % 8]:
                matches.append(index)
                continue
            if query_lower in f"{index // 6:05d}":
                matches.append(index)
        return matches

    def _matching_indices(self, query_lower: str) -> List[int]:
        cached = self._peek_index_cache(query_lower)
        if cached is not None:
            return cached
        with self._lock:
            deleted_ids = tuple(self._deleted.keys())
            total = self._totalCount
        result = self._compute_matching_indices(query_lower, deleted_ids, total)
        self._store_index_cache(query_lower, result)
        return result

    def _should_hold_query(self) -> bool:
        with self._lock:
            if self._holdNextQuery:
                self._holdNextQuery = False
                return True
            if self._slowOutOfOrder and self._holdArmedForSlow and not self._pending:
                self._holdArmedForSlow = False
                return True
            return False

    def _ensure_bridge(self) -> Optional[_GuiCallbackBridge]:
        app = QCoreApplication.instance()
        if app is None:
            return None
        target_thread = app.thread()
        with self._lock:
            bridge = self._callbackBridge
            if bridge is None or bridge.thread() != target_thread:
                bridge = _GuiCallbackBridge()
                self._callbackBridge = bridge
            return bridge

    def _build_direct_page(
        self,
        total: int,
        p_size: int,
        req_page: int,
        norm_query: str,
    ) -> RemoteOptionPage:
        page_count = max(1, (total + p_size - 1) // p_size) if total > 0 else 1
        safe_page = min(req_page, page_count)
        start = (safe_page - 1) * p_size
        end = min(total, start + p_size)
        items = [
            opt
            for idx in range(start, end)
            for opt in (self._build_option(idx),)
            if opt is not None
        ]
        return RemoteOptionPage(
            items=items,
            totalCount=total,
            page=safe_page,
            pageSize=p_size,
            query=norm_query,
        )

    def _build_indices_page(
        self,
        indices: Sequence[int],
        p_size: int,
        req_page: int,
        norm_query: str,
    ) -> RemoteOptionPage:
        total = len(indices)
        page_count = max(1, (total + p_size - 1) // p_size) if total > 0 else 1
        safe_page = min(req_page, page_count)
        start = (safe_page - 1) * p_size
        end = min(total, start + p_size)
        items = [
            opt
            for idx in indices[start:end]
            for opt in (self._build_option(idx),)
            if opt is not None
        ]
        return RemoteOptionPage(
            items=items,
            totalCount=total,
            page=safe_page,
            pageSize=p_size,
            query=norm_query,
        )

    def fetchPage(
        self,
        query: str,
        page: int,
        pageSize: int,
        onSuccess: Callable[[RemoteOptionPage], None],
        onError: Callable[[str], None],
    ) -> Callable[[], None]:
        with self._lock:
            self._fetchCallCount += 1
        norm_query = str(query or "").strip()
        q_low = norm_query.lower()
        p_size = max(1, int(pageSize))
        req_page = max(1, int(page))

        cancelled = {"flag": False}
        cancel_event = threading.Event()
        pending_holder: List[Optional[_PendingCallback]] = [None]
        bridge = self._ensure_bridge()

        def _cancel() -> None:
            with self._lock:
                if cancelled["flag"]:
                    return
                cancelled["flag"] = True
                self._cancelledCount += 1
            cancel_event.set()
            entry = pending_holder[0]
            if entry is not None:
                entry.cancelled = True

        def _deliver(fn: Callable[[], None]) -> None:
            if bridge is not None and QThread.currentThread() != bridge.thread():
                bridge.invoke.emit(fn)
            else:
                fn()

        def _deliver_success(page_obj: RemoteOptionPage, check_cancelled: bool) -> None:
            def _cb() -> None:
                if check_cancelled and cancelled["flag"]:
                    return
                onSuccess(page_obj)

            _deliver(_cb)

        def _deliver_error(message: str, check_cancelled: bool) -> None:
            def _cb() -> None:
                if check_cancelled and cancelled["flag"]:
                    return
                onError(message)

            _deliver(_cb)

        def _report_scan_error(error_text: str) -> None:
            if cancelled["flag"]:
                return
            onError(error_text)

        def _on_scan_done(
            result: List[int],
            data_version: int,
        ) -> None:
            if cancelled["flag"]:
                return
            with self._lock:
                inject_now = self._injectQueryError
                error_now = self._errorMessage
                empty_now = self._simulateEmpty
                version_now = self._dataVersion
                next_deleted = tuple(self._deleted.keys())
                next_total = self._totalCount
            if inject_now:
                onError(error_now)
                return
            if empty_now:
                onSuccess(
                    RemoteOptionPage(
                        items=[],
                        totalCount=0,
                        page=1,
                        pageSize=p_size,
                        query=norm_query,
                    )
                )
                return
            if data_version != version_now:
                # Dataset changed while scanning: rescan asynchronously instead of
                # blocking the GUI thread with a synchronous 100k scan.
                _schedule_scan(next_deleted, next_total, version_now)
                return
            self._store_index_cache(q_low, result)
            onSuccess(self._build_indices_page(result, p_size, req_page, norm_query))

        def _schedule_scan(
            deleted_ids: Sequence[str],
            total: int,
            scan_version: int,
        ) -> None:
            if cancel_event.is_set() or cancelled["flag"]:
                return

            def _worker() -> None:
                if cancel_event.is_set():
                    return
                try:
                    result = self._compute_matching_indices(q_low, deleted_ids, total)
                except Exception as exc:
                    error_text = str(exc)
                    if cancel_event.is_set() or cancelled["flag"]:
                        return
                    if bridge is not None:
                        bridge.invoke.emit(lambda: _report_scan_error(error_text))
                    else:
                        _report_scan_error(error_text)
                    return
                if cancel_event.is_set() or cancelled["flag"]:
                    return
                if bridge is not None:
                    bridge.invoke.emit(lambda: _on_scan_done(result, scan_version))
                else:
                    _on_scan_done(result, scan_version)

            try:
                _get_scan_executor().submit(_worker)
            except Exception as exc:
                error_text = str(exc)
                if not (cancel_event.is_set() or cancelled["flag"]):
                    if bridge is not None:
                        bridge.invoke.emit(lambda: _report_scan_error(error_text))
                    else:
                        _report_scan_error(error_text)

        def _execute(allow_async: bool, check_cancelled: bool) -> None:
            with self._lock:
                inject_error = self._injectQueryError
                error_message = self._errorMessage
                simulate_empty = self._simulateEmpty
                deleted_ids = tuple(self._deleted.keys())
                total = self._totalCount
                data_version = self._dataVersion
            if inject_error:
                _deliver_error(error_message, check_cancelled)
                return
            if simulate_empty:
                _deliver_success(
                    RemoteOptionPage(
                        items=[],
                        totalCount=0,
                        page=1,
                        pageSize=p_size,
                        query=norm_query,
                    ),
                    check_cancelled,
                )
                return

            if not q_low and not deleted_ids:
                _deliver_success(
                    self._build_direct_page(total, p_size, req_page, norm_query),
                    check_cancelled,
                )
                return

            cached = self._peek_index_cache(q_low)
            if cached is not None:
                _deliver_success(
                    self._build_indices_page(cached, p_size, req_page, norm_query),
                    check_cancelled,
                )
                return

            if q_low.startswith("opt-") and q_low[4:].isdigit() and len(q_low) == 10:
                result = self._compute_matching_indices(q_low, deleted_ids, total)
                self._store_index_cache(q_low, result)
                _deliver_success(
                    self._build_indices_page(result, p_size, req_page, norm_query),
                    check_cancelled,
                )
                return

            if not allow_async or bridge is None:
                result = self._compute_matching_indices(q_low, deleted_ids, total)
                self._store_index_cache(q_low, result)
                _deliver_success(
                    self._build_indices_page(result, p_size, req_page, norm_query),
                    check_cancelled,
                )
                return

            _schedule_scan(deleted_ids, total, data_version)

        if self._should_hold_query():
            entry = _PendingCallback(
                kind="fetchPage",
                description=f"query={norm_query!r} page={req_page}",
                deliver=lambda: _execute(allow_async=False, check_cancelled=False),
            )
            pending_holder[0] = entry
            with self._lock:
                self._pending.append(entry)
        else:
            _execute(allow_async=True, check_cancelled=True)

        return _cancel

    def resolveByIds(
        self,
        ids: Sequence[str],
        onSuccess: Callable[[Dict[str, RemoteOption]], None],
        onError: Callable[[str], None],
    ) -> Callable[[], None]:
        with self._lock:
            self._resolveCallCount += 1
            invalidated = dict(self._invalidated)
            deleted = dict(self._deleted)
            total = self._totalCount
        req_ids = [str(i) for i in ids if str(i)]
        cancelled = {"flag": False}
        bridge = self._ensure_bridge()

        def _cancel() -> None:
            with self._lock:
                if not cancelled["flag"]:
                    cancelled["flag"] = True
                    self._cancelledCount += 1

        resolved: Dict[str, RemoteOption] = {}
        for opt_id in req_ids:
            idx = self._parse_id_index(opt_id, total)
            if idx is not None:
                opt = self._build_option(idx, includeDeletedAsInvalid=True)
                if opt is not None:
                    resolved[opt_id] = opt
            elif opt_id in deleted:
                resolved[opt_id] = RemoteOption(
                    id=opt_id,
                    label=opt_id,
                    enabled=False,
                    invalid=True,
                    invalidReason=deleted[opt_id],
                )
            else:
                reason = invalidated.get(opt_id, "Option no longer exists")
                resolved[opt_id] = RemoteOption(
                    id=opt_id,
                    label=opt_id,
                    enabled=False,
                    invalid=True,
                    invalidReason=reason,
                )

        def _deliver_resolve() -> None:
            if cancelled["flag"]:
                return
            onSuccess(resolved)

        if bridge is not None and QThread.currentThread() != bridge.thread():
            bridge.invoke.emit(_deliver_resolve)
        else:
            _deliver_resolve()
        return _cancel


# ---------------------------------------------------------------------------
# Serialization helpers for AsyncPagedWindowCache
# ---------------------------------------------------------------------------


def _option_to_dict(opt: RemoteOption) -> Dict[str, Any]:
    return {
        "id": str(opt.id),
        "label": str(opt.label),
        "description": str(opt.description),
        "group": str(opt.group),
        "enabled": bool(opt.enabled),
        "invalid": bool(opt.invalid),
        "invalidReason": str(opt.invalidReason),
        "meta": dict(opt.meta) if opt.meta else {},
    }


def _option_from_dict(data: Dict[str, Any]) -> RemoteOption:
    return RemoteOption(
        id=str(data.get("id", "")),
        label=str(data.get("label", "")),
        description=str(data.get("description", "")),
        group=str(data.get("group", "")),
        enabled=bool(data.get("enabled", True)),
        invalid=bool(data.get("invalid", False)),
        invalidReason=str(data.get("invalidReason", "")),
        meta=dict(data.get("meta") or {}),
    )


# ---------------------------------------------------------------------------
# Bilingual Text Table
# ---------------------------------------------------------------------------

_I18N: Dict[str, Dict[str, str]] = {
    "zh_CN": {
        "search_placeholder": "按名称、分组或业务 ID 搜索（如 Standard Sensor / lidar / OPT-000500）",
        "search_a11y": "远程选项搜索框",
        "search_tip": "输入关键词过滤远程选项；方向键移动高亮，Enter 选择，PageUp/PageDown 翻页，Esc 返回或清空",
        "refresh_btn": "刷新",
        "refresh_a11y": "刷新当前查询",
        "refresh_tip": "重新请求当前页并校验已选业务 ID",
        "clear_sel_btn": "清空已选",
        "clear_sel_a11y": "清空全部已选项",
        "clear_sel_tip": "移除所有已选中的业务 ID",
        "list_a11y": "远程选项列表",
        "list_tip": "按业务 ID 唯一标识；同名选项可独立选中",
        "loading_title": "正在加载远程选项...",
        "empty_title": "未找到匹配的选项",
        "empty_clear_btn": "清空搜索",
        "empty_clear_a11y": "清空搜索条件",
        "error_title": "远程查询失败",
        "retry_btn": "重试",
        "retry_a11y": "重试远程查询",
        "retry_tip": "重新发起刚才失败的远程查询",
        "remove_invalid_btn": "移除失效项",
        "remove_invalid_a11y": "移除全部失效已选项",
        "remove_invalid_tip": "一键移除所有已在服务端失效或删除的已选业务 ID",
        "invalid_summary": "已选 {count} 项已失效：{detail}",
        "invalid_chip_prefix": "⚠ ",
        "invalid_chip_reason": "失效原因：{reason}",
        "invalid_badge": "已失效",
        "disabled_badge": "已禁用",
        "selected_badge": "已选",
        "pager_a11y": "远程选项分页控件",
        "pager_jump_a11y": "跳转页码输入框",
        "page_info": "第 {page} / {pages} 页 · 共 {total:,} 项 · 已选 {selected} 项",
        "page_info_empty": "共 0 项 · 已选 {selected} 项",
        "selected_empty_hint": "尚未选择任何选项",
        "remove_chip_a11y": "移除 {label}（{id}）",
        "chips_overflow": "另外 {count} 项",
        "chips_overflow_a11y": "查看全部已选项：共 {total} 项，另外 {count} 项未显示",
        "chips_overflow_tip": "打开完整已选项列表以定位并移除未显示项",
        "selected_list_title": "全部已选项（{count}）",
        "selected_list_a11y": "完整已选项列表",
        "selected_list_hint": "方向键定位，Delete / Backspace / Enter 移除当前项，Esc 关闭",
        "selected_list_empty": "尚未选择任何选项",
    },
    "en_US": {
        "search_placeholder": "Search by label, group, or ID (e.g. Standard Sensor / lidar / OPT-000500)",
        "search_a11y": "Remote option search input",
        "search_tip": "Filter remote options; Up/Down move highlight, Enter toggles by ID, PageUp/PageDown paginate, Esc returns focus",
        "refresh_btn": "Refresh",
        "refresh_a11y": "Refresh current query",
        "refresh_tip": "Re-fetch the current page from the remote source",
        "clear_sel_btn": "Clear",
        "clear_sel_a11y": "Clear all selected options",
        "clear_sel_tip": "Remove all selected business IDs",
        "list_a11y": "Remote options list",
        "list_tip": "Options are keyed strictly by business ID; duplicate labels stay distinct",
        "loading_title": "Loading remote options...",
        "empty_title": "No matching options found",
        "empty_clear_btn": "Clear Search",
        "empty_clear_a11y": "Clear search query",
        "error_title": "Remote query failed",
        "retry_btn": "Retry",
        "retry_a11y": "Retry failed query",
        "retry_tip": "Retry the failed remote query",
        "remove_invalid_btn": "Remove Invalid",
        "remove_invalid_a11y": "Remove all invalid selected options",
        "remove_invalid_tip": "Remove all selected business IDs that were invalidated or deleted",
        "invalid_summary": "{count} selected option(s) invalid: {detail}",
        "invalid_chip_prefix": "⚠ ",
        "invalid_chip_reason": "Invalid reason: {reason}",
        "invalid_badge": "Invalid",
        "disabled_badge": "Disabled",
        "selected_badge": "Selected",
        "pager_a11y": "Remote options pagination",
        "pager_jump_a11y": "Jump to page input",
        "page_info": "Page {page} / {pages} · {total:,} items · {selected} selected",
        "page_info_empty": "0 items · {selected} selected",
        "selected_empty_hint": "No options selected",
        "remove_chip_a11y": "Remove {label} ({id})",
        "chips_overflow": "{count} more",
        "chips_overflow_a11y": "Show all selected options: {total} total, {count} more hidden",
        "chips_overflow_tip": "Open the full selected-options list to locate and remove hidden items",
        "selected_list_title": "All Selected Options ({count})",
        "selected_list_a11y": "Full selected options list",
        "selected_list_hint": "Arrow keys navigate, Delete / Backspace / Enter removes the current item, Esc closes",
        "selected_list_empty": "No options selected",
    },
}


# ---------------------------------------------------------------------------
# RemoteSearchSelector & Convenience Subclasses
# ---------------------------------------------------------------------------


class RemoteSearchSelector(QWidget):
    """Reusable remote searchable single/multi selector keyed by business ID."""

    selectionChanged = Signal(list)         # List[RemoteOption]
    selectedIdsChanged = Signal(list)       # List[str]
    invalidSelectionChanged = Signal(list)  # List[RemoteOption]
    queryStateChanged = Signal(str)         # idle | loading | ready | empty | error

    def __init__(
        self,
        source: Optional[RemoteOptionSource] = None,
        *,
        mode: str = "multi",
        pageSize: int = 50,
        maxCachedPages: int = 3,
        debounceMs: int = 0,
        language: str = "zh_CN",
        autoFetch: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent=parent)
        norm_mode = str(mode or "multi").strip().lower()
        if norm_mode not in ("single", "multi"):
            raise ValueError(f"Invalid mode {mode!r}; expected 'single' or 'multi'")

        self._mode = norm_mode
        self._language = "en_US" if str(language).lower().startswith("en") else "zh_CN"
        self._source: RemoteOptionSource = (
            source if source is not None else Deterministic100kRemoteOptionSource()
        )
        self._pageSize = max(1, int(pageSize))
        self._maxCachedPages = max(1, int(maxCachedPages))
        self._debounceMs = max(0, int(debounceMs))

        self._epochGuard = RequestEpochGuard()
        self._queryScope = f"remote_selector_query:{id(self)}"
        self._resolveScope = f"remote_selector_resolve:{id(self)}"
        self._cache = AsyncPagedWindowCache(
            totalCount=0,
            pageSize=self._pageSize,
            maxCachedPages=self._maxCachedPages,
            guard=self._epochGuard,
            parent=self,
        )

        self._selected: "OrderedDict[str, RemoteOption]" = OrderedDict()
        self._selectionVersions: Dict[str, int] = {}
        self._selectionVersionCounter: int = 0
        self._lastInvalidIds: Tuple[str, ...] = ()
        self._currentItems: List[RemoteOption] = []
        self._query: str = ""
        self._currentPage: int = 1
        self._totalCount: int = 0
        self._totalPages: int = 1
        self._queryState: str = "idle"
        self._lastError: str = ""
        self._ignoredStaleCount: int = 0
        self._activeCancel: Optional[Callable[[], None]] = None
        self._activeResolveCancel: Optional[Callable[[], None]] = None
        self._activeQueryToken: Optional[RequestToken] = None
        self._activeResolveToken: Optional[RequestToken] = None
        self._activeCachePage: Optional[int] = None
        self._activeCacheToken: Optional[RequestToken] = None
        self._chips: List[Chip] = []
        self._chipById: Dict[str, Chip] = {}
        self._layoutChipOrder: List[QWidget] = []
        self._hiddenChipCount: int = 0
        self.selectedListPopup: Optional[_SelectedOptionsPopup] = None
        self._retiredPopups: List[_SelectedOptionsPopup] = []
        self._resizeSyncPending: bool = False
        self._disposed = False
        self._callbackBridge = _GuiCallbackBridge()

        self._debounceTimer = QTimer(self)
        self._debounceTimer.setSingleShot(True)
        self._debounceTimer.timeout.connect(self._onDebounceTimeout)
        self._chipResizeTimer = QTimer(self)
        self._chipResizeTimer.setSingleShot(True)
        self._chipResizeTimer.setInterval(0)
        self._chipResizeTimer.timeout.connect(self._on_resize_chips_sync)

        self._build_ui()
        self._wire_signals()
        self._apply_texts()
        self._apply_styles()
        subscribe_material_surface(self, self._apply_styles)

        self_ref = weakref.ref(self)

        def _on_destroyed() -> None:
            obj = self_ref()
            if obj is not None:
                obj.dispose()

        self._destroyed_handler = _on_destroyed
        self._destroyed_connected = True
        self.destroyed[()].connect(_on_destroyed)

        if autoFetch:
            self._execute_page_fetch(resetCache=True, page=1)

    # ------------------------------------------------------------------
    # Properties & Inspection API
    # ------------------------------------------------------------------

    @property
    def ignoredStaleCount(self) -> int:
        return self._ignoredStaleCount

    def mode(self) -> str:
        return self._mode

    def queryState(self) -> str:
        return self._queryState

    def lastError(self) -> str:
        return self._lastError

    def currentPage(self) -> int:
        return self._currentPage

    def totalPages(self) -> int:
        return self._totalPages

    def totalCount(self) -> int:
        return self._totalCount

    def pageSize(self) -> int:
        return self._pageSize

    def searchText(self) -> str:
        return self._query

    def source(self) -> RemoteOptionSource:
        return self._source

    def epochGuard(self) -> RequestEpochGuard:
        return self._epochGuard

    def cache(self) -> AsyncPagedWindowCache:
        return self._cache

    def cacheStats(self) -> Dict[str, int]:
        c_stats = self._cache.stats()
        g_stats = self._epochGuard.stats()
        return {
            **c_stats,
            "activeScopes": g_stats["activeScopes"],
            "guardStaleDropped": g_stats["staleDroppedCount"],
            "ignoredStaleCount": self._ignoredStaleCount,
        }

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _tr(self, key: str, **kwargs: Any) -> str:
        template = _I18N[self._language].get(key, key)
        return template.format(**kwargs) if kwargs else template

    def _build_ui(self) -> None:
        self.setObjectName(f"remoteSelector_{self._mode}")
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(6)

        # Row 1: Search bar + Refresh + Clear selection
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        self.searchEdit = SearchLineEdit(self)
        self.searchEdit.setObjectName(f"{self.objectName()}_searchEdit")
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.searchEdit.installEventFilter(self)

        self.refreshBtn = PushButton(self)
        self.refreshBtn.setObjectName(f"{self.objectName()}_refreshBtn")
        self.refreshBtn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        self.clearSelectionBtn = PushButton(self)
        self.clearSelectionBtn.setObjectName(f"{self.objectName()}_clearSelectionBtn")
        self.clearSelectionBtn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        top_row.addWidget(self.searchEdit, 1)
        top_row.addWidget(self.refreshBtn, 0)
        top_row.addWidget(self.clearSelectionBtn, 0)
        root_lay.addLayout(top_row)

        # Row 2: Selected business-ID chips strip
        self.chipsContainer = QFrame(self)
        self.chipsContainer.setObjectName(f"{self.objectName()}_chipsContainer")
        self.chipsContainer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self.chipsLayout = FlowLayout(self.chipsContainer, needAni=False, isTight=True)
        self.chipsLayout.setContentsMargins(6, 4, 6, 4)
        self.chipsLayout.setHorizontalSpacing(6)
        self.chipsLayout.setVerticalSpacing(4)
        self.selectedEmptyLabel = CaptionLabel(self.chipsContainer)
        self.selectedEmptyLabel.setObjectName(f"{self.objectName()}_selectedEmptyLabel")
        self.chipsLayout.addWidget(self.selectedEmptyLabel)
        self.chipsOverflowBtn = PushButton(self.chipsContainer)
        self.chipsOverflowBtn.setObjectName(f"{self.objectName()}_chipsOverflowBtn")
        self.chipsOverflowBtn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.chipsOverflowBtn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.chipsOverflowBtn.setProperty("remoteOverflow", True)
        self.chipsOverflowBtn.setVisible(False)
        root_lay.addWidget(self.chipsContainer)

        # Row 3: Invalid-selection notice banner (hidden unless invalid items exist)
        self.invalidBanner = QFrame(self)
        self.invalidBanner.setObjectName(f"{self.objectName()}_invalidBanner")
        banner_lay = QHBoxLayout(self.invalidBanner)
        banner_lay.setContentsMargins(8, 6, 8, 6)
        banner_lay.setSpacing(8)
        self.invalidLabel = BodyLabel(self.invalidBanner)
        self.invalidLabel.setObjectName(f"{self.objectName()}_invalidLabel")
        self.invalidLabel.setWordWrap(True)
        self.removeInvalidBtn = PushButton(self.invalidBanner)
        self.removeInvalidBtn.setObjectName(f"{self.objectName()}_removeInvalidBtn")
        self.removeInvalidBtn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        banner_lay.addWidget(self.invalidLabel, 1)
        banner_lay.addWidget(self.removeInvalidBtn, 0)
        self.invalidBanner.setVisible(False)
        root_lay.addWidget(self.invalidBanner)

        # Row 4: Options list & Loading / Empty / Error stack
        self.contentStack = QStackedWidget(self)
        self.contentStack.setObjectName(f"{self.objectName()}_contentStack")
        self.contentStack.setMinimumHeight(140)
        self.contentStack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.optionsList = QListWidget(self.contentStack)
        self.optionsList.setObjectName(f"{self.objectName()}_optionsList")
        self.optionsList.setAlternatingRowColors(False)
        self.optionsList.setUniformItemSizes(True)
        self.optionsList.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.optionsList.setSpacing(0)
        self._optionDelegate = _RemoteOptionDelegate(self)
        self.optionsList.setItemDelegate(self._optionDelegate)
        self.optionsList.installEventFilter(self)

        # Loading page
        self.loadingPage = QWidget(self.contentStack)
        loading_lay = QVBoxLayout(self.loadingPage)
        loading_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loadingLabel = BodyLabel(self.loadingPage)
        self.loadingLabel.setObjectName(f"{self.objectName()}_loadingLabel")
        self.loadingLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        loading_lay.addWidget(self.loadingLabel)

        # Empty page
        self.emptyPage = QWidget(self.contentStack)
        empty_lay = QVBoxLayout(self.emptyPage)
        empty_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_lay.setSpacing(8)
        self.emptyLabel = BodyLabel(self.emptyPage)
        self.emptyLabel.setObjectName(f"{self.objectName()}_emptyLabel")
        self.emptyLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.emptyClearBtn = PushButton(self.emptyPage)
        self.emptyClearBtn.setObjectName(f"{self.objectName()}_emptyClearBtn")
        self.emptyClearBtn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        empty_lay.addWidget(self.emptyLabel, 0, Qt.AlignmentFlag.AlignCenter)
        empty_lay.addWidget(self.emptyClearBtn, 0, Qt.AlignmentFlag.AlignCenter)

        # Error page
        self.errorPage = QWidget(self.contentStack)
        error_lay = QVBoxLayout(self.errorPage)
        error_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        error_lay.setSpacing(8)
        self.errorTitleLabel = StrongBodyLabel(self.errorPage)
        self.errorTitleLabel.setObjectName(f"{self.objectName()}_errorTitleLabel")
        self.errorTitleLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.errorDetailLabel = CaptionLabel(self.errorPage)
        self.errorDetailLabel.setObjectName(f"{self.objectName()}_errorDetailLabel")
        self.errorDetailLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.errorDetailLabel.setWordWrap(True)
        self.retryBtn = PrimaryPushButton(self.errorPage)
        self.retryBtn.setObjectName(f"{self.objectName()}_retryBtn")
        self.retryBtn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        error_lay.addWidget(self.errorTitleLabel, 0, Qt.AlignmentFlag.AlignCenter)
        error_lay.addWidget(self.errorDetailLabel, 0, Qt.AlignmentFlag.AlignCenter)
        error_lay.addWidget(self.retryBtn, 0, Qt.AlignmentFlag.AlignCenter)

        self.contentStack.addWidget(self.optionsList)  # index 0
        self.contentStack.addWidget(self.loadingPage)  # index 1
        self.contentStack.addWidget(self.emptyPage)    # index 2
        self.contentStack.addWidget(self.errorPage)    # index 3
        root_lay.addWidget(self.contentStack, 1)

        # Row 5: Pagination footer (stacked cleanly for narrow side-by-side widths)
        footer_col = QVBoxLayout()
        footer_col.setContentsMargins(0, 0, 0, 0)
        footer_col.setSpacing(4)

        self.pageInfoLabel = CaptionLabel(self)
        self.pageInfoLabel.setObjectName(f"{self.objectName()}_pageInfoLabel")
        self.pageInfoLabel.setWordWrap(True)
        self.pager = Pager(
            pageCount=1,
            parent=self,
            maxVisiblePages=5,
            showFirstLast=False,
            showJumpInput=True,
            showTotalText=False,
        )
        self.pager.setObjectName(f"{self.objectName()}_pager")
        self.pager.setPageSize(self._pageSize)

        footer_col.addWidget(self.pageInfoLabel)
        footer_col.addWidget(self.pager, 0, Qt.AlignmentFlag.AlignLeft)
        root_lay.addLayout(footer_col)

        self._update_clear_button_enabled()

    def _wire_signals(self) -> None:
        self.searchEdit.textEdited.connect(self._onSearchTextEdited)
        self.searchEdit.clearSignal.connect(self._onSearchCleared)
        self.searchEdit.searchSignal.connect(self._onSearchSubmitted)
        self.refreshBtn.clicked.connect(self.refresh)
        self.clearSelectionBtn.clicked.connect(self.clearSelection)
        self.chipsOverflowBtn.clicked.connect(self.openSelectedList)
        self.removeInvalidBtn.clicked.connect(self.removeInvalidSelections)
        self.emptyClearBtn.clicked.connect(self._onSearchCleared)
        self.retryBtn.clicked.connect(self.refresh)
        self.optionsList.itemClicked.connect(self._onOptionItemClicked)
        self.pager.currentPageChanged.connect(self._onPagerChanged)

    # ------------------------------------------------------------------
    # Localization & Material Styling
    # ------------------------------------------------------------------

    def setLanguage(self, lang: str) -> None:
        norm = "en_US" if str(lang).lower().startswith("en") else "zh_CN"
        if norm == self._language:
            return
        self._language = norm
        self._apply_texts()
        self._rebuild_chips()
        self._render_option_items()
        self._update_invalid_banner()
        self._update_page_info()
        if self.selectedListPopup is not None and isQtValid(self.selectedListPopup):
            self.selectedListPopup.refresh()

    def _apply_texts(self) -> None:
        self.searchEdit.setPlaceholderText(self._tr("search_placeholder"))
        self.searchEdit.setAccessibleName(self._tr("search_a11y"))
        self.searchEdit.setToolTip(self._tr("search_tip"))

        self.refreshBtn.setText(self._tr("refresh_btn"))
        self.refreshBtn.setAccessibleName(self._tr("refresh_a11y"))
        self.refreshBtn.setToolTip(self._tr("refresh_tip"))

        self.clearSelectionBtn.setText(self._tr("clear_sel_btn"))
        self.clearSelectionBtn.setAccessibleName(self._tr("clear_sel_a11y"))
        self.clearSelectionBtn.setToolTip(self._tr("clear_sel_tip"))

        self.optionsList.setAccessibleName(self._tr("list_a11y"))
        self.optionsList.setToolTip(self._tr("list_tip"))

        self.loadingLabel.setText(self._tr("loading_title"))
        self.emptyLabel.setText(self._tr("empty_title"))
        self.emptyClearBtn.setText(self._tr("empty_clear_btn"))
        self.emptyClearBtn.setAccessibleName(self._tr("empty_clear_a11y"))

        self.errorTitleLabel.setText(self._tr("error_title"))
        self.retryBtn.setText(self._tr("retry_btn"))
        self.retryBtn.setAccessibleName(self._tr("retry_a11y"))
        self.retryBtn.setToolTip(self._tr("retry_tip"))

        self.removeInvalidBtn.setText(self._tr("remove_invalid_btn"))
        self.removeInvalidBtn.setAccessibleName(self._tr("remove_invalid_a11y"))
        self.removeInvalidBtn.setToolTip(self._tr("remove_invalid_tip"))

        self.selectedEmptyLabel.setText(self._tr("selected_empty_hint"))
        self._update_overflow_button_text()

        self.pager.setAccessibleName(self._tr("pager_a11y"))
        if hasattr(self.pager, "jumpEdit") and self.pager.jumpEdit is not None:
            self.pager.jumpEdit.setAccessibleName(self._tr("pager_jump_a11y"))
            self.pager.jumpEdit.setToolTip(self._tr("pager_jump_a11y"))

        self._update_page_info()

    def _apply_styles(self) -> None:
        if self._disposed or not isQtValid(self):
            return
        card_spec = control_state_spec(self, "card")
        input_spec = control_state_spec(self, "input")
        err_fg = semanticColor(SemanticColor.ERROR, widget=self)
        err_bg = semanticColor(SemanticColor.ERROR_BG, widget=self)
        text_primary = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        text_secondary = semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)
        hc = is_high_contrast(self)
        bw = 2 if hc else 1

        self.chipsContainer.setStyleSheet(
            f"QFrame#{self.chipsContainer.objectName()} {{"
            f"  background-color: {colorToQss(card_spec.background)};"
            f"  border: {bw}px solid {colorToQss(card_spec.border)};"
            f"  border-radius: 6px;"
            f"}}"
        )
        self.selectedEmptyLabel.setStyleSheet(
            f"color: {colorToQss(text_secondary)}; background: transparent;"
        )
        self.invalidBanner.setStyleSheet(
            f"QFrame#{self.invalidBanner.objectName()} {{"
            f"  background-color: {colorToQss(err_bg)};"
            f"  border: {max(bw, 1)}px solid {colorToQss(err_fg)};"
            f"  border-radius: 6px;"
            f"}}"
        )
        self.invalidLabel.setStyleSheet(
            f"color: {colorToQss(err_fg)}; background: transparent;"
        )
        self.optionsList.setStyleSheet(
            f"QListWidget#{self.optionsList.objectName()} {{"
            f"  background-color: {colorToQss(input_spec.background)};"
            f"  color: {colorToQss(text_primary)};"
            f"  border: {bw}px solid {colorToQss(input_spec.border)};"
            f"  border-radius: 6px;"
            f"  outline: 0;"
            f"}}"
        )
        self._style_chips()
        self._render_option_items()
        if isQtValid(self.optionsList):
            self.optionsList.viewport().update()
        if self.selectedListPopup is not None and isQtValid(self.selectedListPopup):
            self.selectedListPopup._applyStyle()
            self.selectedListPopup.listWidget.viewport().update()

    def _style_chips(self) -> None:
        if not isQtValid(self):
            return
        err_fg = semanticColor(SemanticColor.ERROR, widget=self)
        err_bg = semanticColor(SemanticColor.ERROR_BG, widget=self)
        hc = is_high_contrast(self)
        bw = 2 if hc else 1
        for chip in self._chips:
            if not isQtValid(chip):
                continue
            is_invalid = bool(chip.property("remoteInvalid"))
            if is_invalid:
                chip.setStyleSheet(
                    f"Chip {{"
                    f"  background-color: {colorToQss(err_bg)};"
                    f"  color: {colorToQss(err_fg)};"
                    f"  border: {bw}px solid {colorToQss(err_fg)};"
                    f"  border-radius: 12px;"
                    f"}}"
                )
            else:
                chip.setStyleSheet("")

    # ------------------------------------------------------------------
    # Selection Management (Business-ID-First)
    # ------------------------------------------------------------------

    def selectedIds(self) -> List[str]:
        return list(self._selected.keys())

    def validSelectedIds(self) -> List[str]:
        return [opt_id for opt_id, opt in self._selected.items() if not opt.invalid]

    def invalidSelectedIds(self) -> List[str]:
        return [opt_id for opt_id, opt in self._selected.items() if opt.invalid]

    def selectedOptions(self) -> List[RemoteOption]:
        return list(self._selected.values())

    def disposed(self) -> bool:
        return self._disposed

    def _bump_selection_version(self, opt_id: str) -> None:
        self._selectionVersionCounter += 1
        self._selectionVersions[opt_id] = self._selectionVersionCounter

    def _drop_selection_version(self, opt_id: str) -> None:
        self._selectionVersions.pop(opt_id, None)

    def setSelectedOptions(self, options: Sequence[RemoteOption]) -> None:
        new_sel: "OrderedDict[str, RemoteOption]" = OrderedDict()
        for opt in options:
            opt_id = str(opt.id)
            if not opt_id:
                continue
            if self._mode == "single":
                new_sel.clear()
            new_sel[opt_id] = opt
        removed = [oid for oid in self._selected if oid not in new_sel]
        for opt_id in removed:
            self._drop_selection_version(opt_id)
        self._selected = new_sel
        for opt_id in new_sel:
            self._bump_selection_version(opt_id)
        self._sync_selection_ui(emit=True)

    def selectOption(self, option: RemoteOption) -> None:
        opt_id = str(option.id)
        if not opt_id:
            return
        if option.invalid:
            # Allow selecting invalid option programmatically only via setSelectedOptions
            # or updating an already-selected item.
            if opt_id not in self._selected:
                return
        if self._mode == "single":
            for old_id in list(self._selected.keys()):
                if old_id != opt_id:
                    self._drop_selection_version(old_id)
            self._selected = OrderedDict([(opt_id, option)])
        else:
            self._selected[opt_id] = option
        self._bump_selection_version(opt_id)
        self._sync_selection_ui(emit=True)

    def toggleOption(self, option: RemoteOption) -> None:
        opt_id = str(option.id)
        if not opt_id:
            return
        if opt_id in self._selected:
            if self._mode == "single":
                # Keep explicit selection semantics on Enter/click in single mode
                # or replace cleanly; do not silently clear unless close/clear is used.
                return
            del self._selected[opt_id]
            self._drop_selection_version(opt_id)
            self._sync_selection_ui(emit=True)
            return
        if not option.enabled or option.invalid:
            return
        self.selectOption(option)

    def deselectById(self, optionId: str) -> bool:
        key = str(optionId)
        if key not in self._selected:
            return False
        del self._selected[key]
        self._drop_selection_version(key)
        self._sync_selection_ui(emit=True)
        return True

    def removeInvalidSelections(self) -> int:
        to_remove = [opt_id for opt_id, opt in self._selected.items() if opt.invalid]
        if not to_remove:
            return 0
        for opt_id in to_remove:
            del self._selected[opt_id]
            self._drop_selection_version(opt_id)
        self._sync_selection_ui(emit=True)
        return len(to_remove)

    def clearSelection(self) -> None:
        if not self._selected:
            return
        self._selected.clear()
        self._selectionVersions.clear()
        self._sync_selection_ui(emit=True)

    def revalidateSelection(self) -> None:
        """Re-resolve currently selected business IDs and merge by per-item version."""
        if self._disposed:
            return
        ids = list(self._selected.keys())
        if not ids:
            self._update_invalid_banner()
            return
        snapshot_versions = {
            opt_id: self._selectionVersions.get(opt_id, 0) for opt_id in ids
        }

        self._cancel_active_resolve()
        token = self._epochGuard.begin(self._resolveScope)
        self._activeResolveToken = token

        def _on_success(resolved: Dict[str, RemoteOption]) -> None:
            self._deliver_callback(lambda: _handle_resolve_success(resolved))

        def _on_error(_msg: str) -> None:
            self._deliver_callback(lambda: _handle_resolve_error(_msg))

        def _handle_resolve_success(resolved: Dict[str, RemoteOption]) -> None:
            if self._disposed:
                return
            if not self._epochGuard.accept(token):
                self._ignoredStaleCount += 1
                return
            self._epochGuard.release(token)
            if self._activeResolveToken == token:
                self._activeResolveToken = None
            self._activeResolveCancel = None

            updated = False
            for opt_id in ids:
                if opt_id not in self._selected:
                    continue
                if self._selectionVersions.get(opt_id, 0) != snapshot_versions.get(opt_id, 0):
                    continue
                if opt_id in resolved:
                    fresh = resolved[opt_id]
                    prev = self._selected[opt_id]
                    if (
                        fresh.label != prev.label
                        or fresh.invalid != prev.invalid
                        or fresh.invalidReason != prev.invalidReason
                        or fresh.enabled != prev.enabled
                        or fresh.description != prev.description
                    ):
                        self._selected[opt_id] = fresh
                        self._bump_selection_version(opt_id)
                        updated = True
                else:
                    prev = self._selected[opt_id]
                    if not prev.invalid:
                        self._selected[opt_id] = RemoteOption(
                            id=prev.id,
                            label=prev.label,
                            description=prev.description,
                            group=prev.group,
                            enabled=False,
                            invalid=True,
                            invalidReason="Option no longer exists",
                            meta=dict(prev.meta),
                        )
                        self._bump_selection_version(opt_id)
                        updated = True
            if updated:
                self._sync_selection_ui(emit=True)
            else:
                self._update_invalid_banner()

        def _handle_resolve_error(_msg: str) -> None:
            if self._disposed:
                return
            if not self._epochGuard.accept(token):
                self._ignoredStaleCount += 1
                return
            self._epochGuard.release(token)
            if self._activeResolveToken == token:
                self._activeResolveToken = None
            self._activeResolveCancel = None

        try:
            cancel_fn = self._source.resolveByIds(ids, _on_success, _on_error)
            if self._activeResolveToken == token and callable(cancel_fn):
                self._activeResolveCancel = cancel_fn
        except Exception as exc:
            _on_error(str(exc))

    def _sync_selection_ui(self, *, emit: bool) -> None:
        self._rebuild_chips()
        self._update_invalid_banner()
        self._render_option_items()
        self._update_clear_button_enabled()
        self._update_page_info()
        if self.selectedListPopup is not None and isQtValid(self.selectedListPopup):
            self.selectedListPopup.refresh()
        if emit:
            opts = self.selectedOptions()
            ids = [o.id for o in opts]
            invalids = [o for o in opts if o.invalid]
            invalid_ids = tuple(o.id for o in invalids)
            self.selectionChanged.emit(opts)
            self.selectedIdsChanged.emit(ids)
            if invalid_ids != self._lastInvalidIds or invalids:
                self._lastInvalidIds = invalid_ids
                self.invalidSelectionChanged.emit(invalids)

    def _update_clear_button_enabled(self) -> None:
        self.clearSelectionBtn.setEnabled(bool(self._selected))

    def _option_tooltip_text(self, opt: RemoteOption) -> str:
        tip_parts = [f"{opt.label} ({opt.id})"]
        if opt.group:
            tip_parts.append(opt.group)
        if opt.description:
            tip_parts.append(opt.description)
        if opt.invalid:
            reason = opt.invalidReason or self._tr("invalid_badge")
            tip_parts.append(self._tr("invalid_chip_reason", reason=reason))
        elif not opt.enabled:
            tip_parts.append(self._tr("disabled_badge"))
        return " — ".join(tip_parts)

    def _option_display_text(self, opt: RemoteOption) -> str:
        badges: List[str] = []
        if opt.invalid:
            badges.append(self._tr("invalid_badge"))
        elif not opt.enabled:
            badges.append(self._tr("disabled_badge"))
        if opt.group:
            badges.append(opt.group)
        suffix = f"  ({', '.join(badges)})" if badges else ""
        return f"{opt.label}  ·  {opt.id}{suffix}"

    def _option_a11y_texts(self, opt: RemoteOption) -> Tuple[str, str]:
        base = f"{opt.label} ({opt.id})"
        desc_parts: List[str] = []
        if opt.invalid:
            reason = opt.invalidReason or self._tr("invalid_badge")
            name = f"{self._tr('invalid_badge')}: {base}"
            desc_parts.append(self._tr("invalid_chip_reason", reason=reason))
        elif not opt.enabled:
            name = f"{self._tr('disabled_badge')}: {base}"
            desc_parts.append(self._tr("disabled_badge"))
        else:
            name = base
        if opt.group:
            desc_parts.append(opt.group)
        if opt.description:
            desc_parts.append(opt.description)
        return name, " — ".join(desc_parts)

    def _update_overflow_button_text(self, remaining: Optional[int] = None) -> None:
        if not hasattr(self, "chipsOverflowBtn") or not isQtValid(self.chipsOverflowBtn):
            return
        total = len(self._selected)
        count = self._hiddenChipCount if remaining is None else max(0, int(remaining))
        if count <= 0:
            count = max(1, total) if total > 1 else 1
        self.chipsOverflowBtn.setText(self._tr("chips_overflow", count=count))
        self.chipsOverflowBtn.setAccessibleName(
            self._tr("chips_overflow_a11y", total=total, count=count)
        )
        self.chipsOverflowBtn.setToolTip(self._tr("chips_overflow_tip"))

    def _create_chip_for(self, opt: RemoteOption) -> Chip:
        prefix = self._tr("invalid_chip_prefix") if opt.invalid else ""
        chip = Chip(
            f"{prefix}{opt.label} · {opt.id}",
            parent=self.chipsContainer,
            closable=True,
            checkable=False,
        )
        chip.setObjectName(f"{self.objectName()}_chip_{opt.id}")
        chip.setProperty("businessId", opt.id)
        chip.closed.connect(lambda _opt_id=opt.id: self.deselectById(_opt_id))
        self._update_chip_content(chip, opt)
        self._chipById[opt.id] = chip
        return chip

    def _update_chip_content(self, chip: Chip, opt: RemoteOption) -> None:
        if not isQtValid(chip):
            return
        prefix = self._tr("invalid_chip_prefix") if opt.invalid else ""
        chip_text = f"{prefix}{opt.label} · {opt.id}"
        if chip.text() != chip_text:
            chip.setText(chip_text)
        chip.setProperty("businessId", opt.id)
        chip.setProperty("remoteInvalid", opt.invalid)
        chip.setToolTip(self._option_tooltip_text(opt))
        if opt.invalid:
            reason = opt.invalidReason or self._tr("invalid_badge")
            chip_a11y = f"{self._tr('invalid_badge')}: {opt.label} ({opt.id}) — {reason}"
        else:
            chip_a11y = f"{opt.label} ({opt.id})"
        chip.setAccessibleName(chip_a11y)
        remove_text = self._tr("remove_chip_a11y", label=opt.label, id=opt.id)
        chip.closeButton.setAccessibleName(remove_text)
        chip.closeButton.setToolTip(remove_text)

    def _detach_chip_widget(self, chip: Chip) -> None:
        if chip in self._layoutChipOrder:
            self.chipsLayout.removeWidget(chip)
            self._layoutChipOrder = [w for w in self._layoutChipOrder if w is not chip]
        if not isQtValid(chip):
            return
        self.chipsLayout.removeWidget(chip)
        chip.hide()
        chip.setParent(None)
        chip.deleteLater()

    @staticmethod
    def _simulate_chip_rows(
        widths: Sequence[int],
        overflow_width: int,
        include_overflow: bool,
        available: int,
        spacing: int,
    ) -> int:
        rows = 1
        x = 0
        for w in widths:
            if x > 0 and x + spacing + w > available:
                rows += 1
                x = w
            else:
                x = w if x == 0 else x + spacing + w
        if include_overflow and overflow_width > 0:
            if x > 0 and x + spacing + overflow_width > available:
                rows += 1
                x = overflow_width
            else:
                x = overflow_width if x == 0 else x + spacing + overflow_width
        return rows

    def _place_chips_in_layout(self, chips: Sequence[Chip], show_overflow: bool) -> None:
        if not isQtValid(self.chipsLayout) or not isQtValid(self.chipsContainer):
            return
        desired: List[QWidget] = list(chips)
        if show_overflow and isQtValid(self.chipsOverflowBtn):
            desired.append(self.chipsOverflowBtn)
        if desired != self._layoutChipOrder:
            for widget in list(self._layoutChipOrder):
                if isQtValid(widget):
                    self.chipsLayout.removeWidget(widget)
            for widget in desired:
                if isQtValid(widget):
                    self.chipsLayout.addWidget(widget)
            self._layoutChipOrder = desired
        for chip in chips:
            if isQtValid(chip):
                chip.setVisible(True)
        if isQtValid(self.chipsOverflowBtn):
            self.chipsOverflowBtn.setVisible(bool(show_overflow))
        self.chipsLayout.invalidate()
        self.chipsContainer.updateGeometry()

    def _rebuild_chips(self) -> None:
        if not isQtValid(self.chipsContainer):
            return
        selected_items = list(self._selected.items())
        total = len(selected_items)
        has_items = total > 0
        self.selectedEmptyLabel.setVisible(not has_items)

        for opt_id in list(self._chipById.keys()):
            if opt_id not in self._selected:
                self._detach_chip_widget(self._chipById.pop(opt_id))

        if not has_items:
            self._chips = []
            self._hiddenChipCount = 0
            self._update_overflow_button_text(0)
            self._place_chips_in_layout([], False)
            self.chipsContainer.updateGeometry()
            return

        width = self.chipsContainer.width()
        if width <= 1 or not self.chipsContainer.isVisible():
            width = self.width()
        if width <= 1:
            width = 640
        margins = self.chipsLayout.contentsMargins()
        available = max(80, int(width) - margins.left() - margins.right())
        spacing = max(0, int(self.chipsLayout.horizontalSpacing()))

        # Reserve overflow width using the worst-case count so trimming never
        # produces a third row once the actual remaining count is set.
        self.chipsOverflowBtn.setText(self._tr("chips_overflow", count=max(1, total)))
        overflow_width = int(self.chipsOverflowBtn.sizeHint().width())

        visible_ids: List[str] = []
        visible_chips: List[Chip] = []
        widths: List[int] = []
        for idx, (opt_id, opt) in enumerate(selected_items):
            chip = self._chipById.get(opt_id)
            created = False
            if chip is None:
                chip = self._create_chip_for(opt)
                created = True
            else:
                self._update_chip_content(chip, opt)
            chip_w = int(chip.sizeHint().width())
            remaining_after = total - idx - 1
            trial_widths = widths + [chip_w]
            rows = self._simulate_chip_rows(
                trial_widths,
                overflow_width if remaining_after > 0 else 0,
                remaining_after > 0,
                available,
                spacing,
            )
            if rows <= _MAX_CHIP_ROWS or not visible_ids:
                widths = trial_widths
                visible_ids.append(opt_id)
                visible_chips.append(chip)
            else:
                self._chipById.pop(opt_id, None)
                self._detach_chip_widget(chip)
                break

        visible_set = set(visible_ids)
        for opt_id in list(self._chipById.keys()):
            if opt_id not in visible_set:
                self._detach_chip_widget(self._chipById.pop(opt_id))

        remaining = total - len(visible_ids)
        self._hiddenChipCount = remaining
        self._chips = visible_chips
        self._style_chips()
        self._update_overflow_button_text(remaining)
        self._place_chips_in_layout(visible_chips, remaining > 0)
        self.chipsContainer.updateGeometry()

    def openSelectedList(self) -> None:
        if self._disposed or not self._selected:
            return
        existing = self.selectedListPopup
        if existing is not None and isQtValid(existing) and existing.isVisible():
            existing.raise_()
            existing.listWidget.setFocus(Qt.FocusReason.OtherFocusReason)
            return
        if existing is not None and isQtValid(existing):
            existing.close()
        anchor: QWidget = (
            self.chipsOverflowBtn
            if isQtValid(self.chipsOverflowBtn) and self.chipsOverflowBtn.isVisible()
            else self.chipsContainer
        )
        popup = _SelectedOptionsPopup(self, anchor)
        self.selectedListPopup = popup
        popup.showAt(anchor)

    def _focus_after_selected_list_closed(self, anchor: Optional[QWidget]) -> None:
        if self._disposed or not isQtValid(self):
            return
        target: Optional[QWidget] = None
        if anchor is not None and isQtValid(anchor) and anchor.isVisible():
            target = anchor
        elif isQtValid(self.chipsOverflowBtn) and self.chipsOverflowBtn.isVisible():
            target = self.chipsOverflowBtn
        elif isQtValid(self.searchEdit):
            target = self.searchEdit
        if target is not None:
            target.setFocus(Qt.FocusReason.OtherFocusReason)

    def _on_selected_list_popup_closed(self, popup: _SelectedOptionsPopup) -> None:
        if self.selectedListPopup is popup:
            self.selectedListPopup = None
        if not isQtValid(popup):
            return
        if self._disposed:
            popup.deleteLater()
            return
        popup.hide()
        if popup not in self._retiredPopups:
            self._retiredPopups.append(popup)

    def _update_invalid_banner(self) -> None:
        invalids = [opt for opt in self._selected.values() if opt.invalid]
        if not invalids:
            self.invalidBanner.setVisible(False)
            self.invalidLabel.setText("")
            return
        details = "; ".join(
            f"{opt.id} ({opt.invalidReason or self._tr('invalid_badge')})"
            for opt in invalids
        )
        msg = self._tr("invalid_summary", count=len(invalids), detail=details)
        self.invalidLabel.setText(msg)
        self.invalidLabel.setToolTip(msg)
        self.invalidLabel.setAccessibleName(msg)
        self.invalidBanner.setVisible(True)

    # ------------------------------------------------------------------
    # Search, Paging & Epoch-Gated Fetching
    # ------------------------------------------------------------------

    def setSearchText(self, text: str) -> None:
        norm = str(text or "")
        self.searchEdit.blockSignals(True)
        self.searchEdit.setText(norm)
        self.searchEdit.blockSignals(False)
        self._debounceTimer.stop()
        self._apply_search_query(norm)

    def goToPage(self, page: int) -> None:
        if self._disposed:
            return
        target = max(1, int(page))
        if self._totalPages > 0:
            target = min(target, self._totalPages)
        if target == self._currentPage and self._queryState == "ready":
            return
        self._currentPage = target
        self._execute_page_fetch(resetCache=False, page=target)

    def refresh(self) -> None:
        if self._disposed:
            return
        self._debounceTimer.stop()
        self._query = self.searchEdit.text().strip()
        self._execute_page_fetch(resetCache=True, page=self._currentPage)

    def _onSearchTextEdited(self, text: str) -> None:
        if self._disposed:
            return
        if self._debounceMs > 0:
            self._debounceTimer.start(self._debounceMs)
        else:
            self._apply_search_query(text)

    def _onSearchSubmitted(self, text: str) -> None:
        self._debounceTimer.stop()
        self._apply_search_query(text)

    def _onSearchCleared(self) -> None:
        self._debounceTimer.stop()
        self.searchEdit.blockSignals(True)
        self.searchEdit.setText("")
        self.searchEdit.blockSignals(False)
        self._apply_search_query("")

    def _onDebounceTimeout(self) -> None:
        self._apply_search_query(self.searchEdit.text())

    def _onPagerChanged(self, page: int) -> None:
        if self._disposed:
            return
        target = max(1, int(page))
        if target == self._currentPage:
            return
        self._currentPage = target
        self._execute_page_fetch(resetCache=False, page=target)

    def _apply_search_query(self, raw_text: str) -> None:
        if self._disposed:
            return
        new_query = str(raw_text or "").strip()
        if new_query == self._query and self._queryState in ("ready", "empty"):
            return
        self._query = new_query
        self._currentPage = 1
        self._execute_page_fetch(resetCache=True, page=1)

    def _cancel_active_fetch(self) -> None:
        cancel_fn = self._activeCancel
        self._activeCancel = None
        cache_page = self._activeCachePage
        cache_token = self._activeCacheToken
        self._activeCachePage = None
        self._activeCacheToken = None
        if self._activeQueryToken is not None:
            self._epochGuard.cancel(self._queryScope)
            self._activeQueryToken = None
        if cache_token is not None and cache_page is not None:
            try:
                self._cache.cancelPage(cache_page)
            except RuntimeError:
                pass
        if callable(cancel_fn):
            try:
                cancel_fn()
            except Exception:
                pass

    def _cancel_active_resolve(self) -> None:
        cancel_fn = self._activeResolveCancel
        self._activeResolveCancel = None
        if self._activeResolveToken is not None:
            self._epochGuard.cancel(self._resolveScope)
            self._activeResolveToken = None
        if callable(cancel_fn):
            try:
                cancel_fn()
            except Exception:
                pass

    def _deliver_callback(self, fn: Callable[[], None]) -> None:
        """Run a source callback on the selector's GUI thread.

        Synchronous calls already on the GUI thread stay synchronous; calls from
        custom background source threads are queued and guarded against a
        disposed or deleted selector.
        """
        if self._disposed:
            return
        bridge = getattr(self, "_callbackBridge", None)
        if bridge is not None and QThread.currentThread() != bridge.thread():
            def _guarded() -> None:
                if self._disposed or not isQtValid(self):
                    return
                fn()

            bridge.invoke.emit(_guarded)
            return
        if not isQtValid(self):
            return
        fn()

    def _set_query_state(self, state: str) -> None:
        if state == self._queryState:
            self._sync_stack_for_state(state)
            return
        self._queryState = state
        self._sync_stack_for_state(state)
        self.queryStateChanged.emit(state)

    def _sync_stack_for_state(self, state: str) -> None:
        idx_map = {
            "idle": 0,
            "ready": 0,
            "loading": 1,
            "empty": 2,
            "error": 3,
        }
        self.contentStack.setCurrentIndex(idx_map.get(state, 0))

    def _execute_page_fetch(self, *, resetCache: bool, page: int) -> None:
        if self._disposed:
            return

        # Cancel any prior in-flight query and advance query epoch.
        self._cancel_active_fetch()
        req_query = self._query
        req_page = max(1, int(page))
        page_idx = req_page - 1

        if resetCache:
            self._cache.clear()
        else:
            cached_rows = self._cache.peekPage(page_idx)
            if cached_rows is not None:
                items = [_option_from_dict(r) for r in cached_rows]
                self._currentItems = items
                self._currentPage = req_page
                self._lastError = ""
                self._render_option_items()
                self._update_pager()
                self._update_page_info()
                self._set_query_state("ready" if items else "empty")
                return

        query_token = self._epochGuard.begin(self._queryScope)
        self._activeQueryToken = query_token
        self._lastError = ""
        self._set_query_state("loading")
        # A reentrant queryStateChanged("loading") slot may have started another
        # request or disposed the selector; only continue if we still own the token.
        if self._disposed or self._activeQueryToken is not query_token:
            return

        cache_token: Optional[RequestToken] = None
        if self._cache.totalCount() > page_idx * self._pageSize:
            cache_token = self._cache.beginPageFetch(page_idx)
            if cache_token is not None:
                self._activeCachePage = page_idx
                self._activeCacheToken = cache_token

        def _release_active_tracking() -> None:
            nonlocal cache_token
            if self._activeQueryToken == query_token:
                self._activeQueryToken = None
            self._activeCancel = None
            if cache_token is not None and self._activeCacheToken == cache_token:
                self._activeCachePage = None
                self._activeCacheToken = None
            cache_token = None

        def _on_success(pageObj: RemoteOptionPage) -> None:
            self._deliver_callback(lambda: _handle_success(pageObj))

        def _handle_success(pageObj: RemoteOptionPage) -> None:
            if self._disposed:
                return
            if not self._epochGuard.accept(query_token):
                self._ignoredStaleCount += 1
                return
            self._epochGuard.release(query_token)
            owned_cache_token = cache_token
            owned_cache_page = page_idx
            _release_active_tracking()

            total = max(0, int(pageObj.totalCount))
            safe_page_size = max(1, int(pageObj.pageSize or self._pageSize))
            total_pages = max(1, (total + safe_page_size - 1) // safe_page_size) if total > 0 else 1
            safe_page = max(1, min(int(pageObj.page or req_page), total_pages))
            safe_page_idx = safe_page - 1
            items = list(pageObj.items)

            # Update cache bounds if total count changed; avoid wiping valid cached pages.
            if total != self._cache.totalCount():
                if resetCache and owned_cache_token is not None:
                    self._cache.cancelPage(owned_cache_page)
                    owned_cache_token = None
                self._cache.setTotalCount(total, clearCache=resetCache)

            if total > 0 and items:
                serialized = [_option_to_dict(opt) for opt in items]
                stored = False
                if owned_cache_token is not None and safe_page_idx == owned_cache_page:
                    stored = self._cache.completePageFetch(
                        safe_page_idx,
                        owned_cache_token,
                        serialized,
                    )
                else:
                    if owned_cache_token is not None:
                        self._cache.cancelPage(owned_cache_page)
                if not stored:
                    tok = self._cache.beginPageFetch(safe_page_idx)
                    if tok is not None:
                        self._cache.completePageFetch(safe_page_idx, tok, serialized)
            elif owned_cache_token is not None:
                self._cache.cancelPage(owned_cache_page)

            self._totalCount = total
            self._totalPages = total_pages
            self._currentPage = safe_page
            self._currentItems = items
            self._lastError = ""

            self._render_option_items()
            self._update_pager()
            self._update_page_info()
            self._set_query_state("empty" if (total == 0 or not items) else "ready")

        def _on_error(error_msg: str) -> None:
            self._deliver_callback(lambda: _handle_error(error_msg))

        def _handle_error(error_msg: str) -> None:
            if self._disposed:
                return
            if not self._epochGuard.accept(query_token):
                self._ignoredStaleCount += 1
                return
            self._epochGuard.release(query_token)
            owned_cache_token = cache_token
            owned_cache_page = page_idx
            _release_active_tracking()
            if owned_cache_token is not None:
                self._cache.failPageFetch(
                    owned_cache_page,
                    owned_cache_token,
                    str(error_msg),
                )

            self._lastError = str(error_msg or self._tr("error_title"))
            self.errorDetailLabel.setText(self._lastError)
            self._set_query_state("error")

        try:
            cancel_fn = self._source.fetchPage(
                req_query,
                req_page,
                self._pageSize,
                _on_success,
                _on_error,
            )
            if self._activeQueryToken == query_token and callable(cancel_fn):
                self._activeCancel = cancel_fn
        except Exception as exc:
            _on_error(str(exc))

    # ------------------------------------------------------------------
    # Rendering Helpers
    # ------------------------------------------------------------------

    def _render_option_items(self) -> None:
        if not isQtValid(self.optionsList):
            return
        prev_row = self.optionsList.currentRow()
        self.optionsList.blockSignals(True)

        err_fg = semanticColor(SemanticColor.ERROR, widget=self)
        text_disabled = semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
        text_primary = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)

        target_count = len(self._currentItems)
        # Update existing QListWidgetItem objects in place whenever possible so
        # callers holding item references never see dangling C++ objects.
        while self.optionsList.count() > target_count:
            removed = self.optionsList.takeItem(self.optionsList.count() - 1)
            del removed

        for idx, opt in enumerate(self._currentItems):
            is_selected = opt.id in self._selected
            display = self._option_display_text(opt)

            if idx < self.optionsList.count():
                item = self.optionsList.item(idx)
                item.setText(display)
            else:
                item = QListWidgetItem(display, self.optionsList)
            item.setData(Qt.ItemDataRole.UserRole, opt.id)
            item.setData(Qt.ItemDataRole.UserRole + 1, opt)
            item.setFlags(
                item.flags()
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsUserCheckable
            )
            item.setData(
                Qt.ItemDataRole.CheckStateRole,
                Qt.CheckState.Checked if is_selected else Qt.CheckState.Unchecked,
            )
            a11y_name, a11y_desc = self._option_a11y_texts(opt)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, a11y_name)
            item.setData(Qt.ItemDataRole.AccessibleDescriptionRole, a11y_desc)
            item.setToolTip(self._option_tooltip_text(opt))

            if opt.invalid:
                item.setForeground(QColor(err_fg))
            elif not opt.enabled:
                item.setForeground(QColor(text_disabled))
            else:
                item.setForeground(QColor(text_primary))

        if self._currentItems:
            restore_row = prev_row if 0 <= prev_row < len(self._currentItems) else 0
            self.optionsList.setCurrentRow(restore_row)
        self.optionsList.blockSignals(False)
        if isQtValid(self.optionsList):
            self.optionsList.viewport().update()

    def _update_pager(self) -> None:
        self.pager.blockSignals(True)
        self.pager.setPageCount(self._totalPages if self._totalCount > 0 else 1)
        self.pager.setCurrentPage(self._currentPage if self._totalCount > 0 else 1)
        self.pager.blockSignals(False)
        self.pager.setEnabled(self._totalCount > 0 and self._totalPages > 1)
        # Ensure multi-digit page buttons (e.g. "2000") satisfy QPushButton sizeHint
        # so layout/clipping audits never flag them as narrowed, and expand pager width
        # by the exact delta so sibling nav/jump controls never overlap.
        total_extra = 0
        for pw in getattr(self.pager, "_pageWidgets", ()):
            if hasattr(pw, "text") and callable(pw.text):
                txt = str(pw.text() or "").strip()
                if len(txt) > 3:
                    cur_w = int(pw.width())
                    hint_w = int(pw.sizeHint().width())
                    if cur_w < hint_w:
                        pw.setFixedWidth(hint_w)
                        total_extra += (hint_w - cur_w)
        if total_extra > 0:
            self.pager.setMinimumWidth(int(self.pager.sizeHint().width()) + total_extra)
            if getattr(self.pager, "pagesLayout", None) is not None:
                self.pager.pagesLayout.invalidate()
            if self.pager.layout() is not None:
                self.pager.layout().invalidate()
                self.pager.layout().activate()
            self.pager.updateGeometry()
        else:
            self.pager.setMinimumWidth(0)

    def _update_page_info(self) -> None:
        sel_count = len(self._selected)
        if self._totalCount <= 0:
            self.pageInfoLabel.setText(self._tr("page_info_empty", selected=sel_count))
        else:
            self.pageInfoLabel.setText(
                self._tr(
                    "page_info",
                    page=self._currentPage,
                    pages=self._totalPages,
                    total=self._totalCount,
                    selected=sel_count,
                )
            )

    # ------------------------------------------------------------------
    # Item Interaction & Keyboard Navigation
    # ------------------------------------------------------------------

    def _option_by_item(self, item: Optional[QListWidgetItem]) -> Optional[RemoteOption]:
        if item is None:
            return None
        opt_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not opt_id:
            return None
        for opt in self._currentItems:
            if opt.id == opt_id:
                return opt
        stored = item.data(Qt.ItemDataRole.UserRole + 1)
        if isinstance(stored, RemoteOption) and stored.id == opt_id:
            return stored
        return None

    def _onOptionItemClicked(self, item: QListWidgetItem) -> None:
        opt = self._option_by_item(item)
        if opt is None:
            return
        self.toggleOption(opt)

    def _move_highlight(self, delta: int) -> None:
        count = self.optionsList.count()
        if count <= 0:
            return
        cur = self.optionsList.currentRow()
        if cur < 0:
            nxt = 0 if delta >= 0 else count - 1
        else:
            nxt = max(0, min(count - 1, cur + delta))
        self.optionsList.setCurrentRow(nxt)

    def _activate_highlighted(self) -> bool:
        item = self.optionsList.currentItem()
        opt = self._option_by_item(item)
        if opt is None:
            return False
        self.toggleOption(opt)
        return True

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if self._disposed or event.type() != QEvent.Type.KeyPress:
            return super().eventFilter(obj, event)
        ke = event
        if not isinstance(ke, QKeyEvent):
            return super().eventFilter(obj, event)
        key = ke.key()

        if obj is self.searchEdit:
            if key == Qt.Key.Key_Down:
                self._move_highlight(1)
                return True
            if key == Qt.Key.Key_Up:
                self._move_highlight(-1)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if self._debounceTimer.isActive():
                    self._debounceTimer.stop()
                    self._apply_search_query(self.searchEdit.text())
                    return True
                if self._queryState == "ready" and self._activate_highlighted():
                    return True
                return True
            if key == Qt.Key.Key_PageDown:
                self.goToPage(self._currentPage + 1)
                return True
            if key == Qt.Key.Key_PageUp:
                self.goToPage(self._currentPage - 1)
                return True
            if key == Qt.Key.Key_Escape:
                if self.searchEdit.text():
                    self._onSearchCleared()
                self.searchEdit.setFocus(Qt.FocusReason.OtherFocusReason)
                return True
            if key == Qt.Key.Key_Backspace and not self.searchEdit.text() and self._mode == "multi":
                if self._selected:
                    last_id = next(reversed(self._selected))
                    self.deselectById(last_id)
                    return True

        elif obj is self.optionsList:
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
                if self._activate_highlighted():
                    return True
            elif key == Qt.Key.Key_PageDown:
                self.goToPage(self._currentPage + 1)
                return True
            elif key == Qt.Key.Key_PageUp:
                self.goToPage(self._currentPage - 1)
                return True
            elif key == Qt.Key.Key_Escape:
                self.searchEdit.setFocus(Qt.FocusReason.OtherFocusReason)
                return True

        return super().eventFilter(obj, event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.searchEdit.setFocus(Qt.FocusReason.OtherFocusReason)
            event.accept()
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event: QEvent) -> None:
        super().resizeEvent(event)
        if not self._disposed and self._selected and not self._resizeSyncPending:
            self._resizeSyncPending = True
            self._chipResizeTimer.start()

    def _on_resize_chips_sync(self) -> None:
        self._resizeSyncPending = False
        if self._disposed or not isQtValid(self):
            return
        if self._selected:
            self._rebuild_chips()

    # ------------------------------------------------------------------
    # Safe Lifecycle / Cleanup
    # ------------------------------------------------------------------

    def dispose(self) -> None:
        """Cancel pending requests, stop timers, dispose cache, and unsubscribe."""
        if self._disposed:
            return
        self._disposed = True
        try:
            self._debounceTimer.stop()
            self._chipResizeTimer.stop()
        except RuntimeError:
            pass
        popup = self.selectedListPopup
        self.selectedListPopup = None
        if popup is not None:
            try:
                if isQtValid(popup):
                    popup.close()
                    popup.deleteLater()
            except RuntimeError:
                pass
        for retired in list(self._retiredPopups):
            try:
                if isQtValid(retired):
                    retired.close()
                    retired.deleteLater()
            except RuntimeError:
                pass
        self._retiredPopups.clear()
        self._cancel_active_fetch()
        self._cancel_active_resolve()
        try:
            self._cache.dispose()
        except RuntimeError:
            pass
        try:
            unsubscribe_material_surface(self)
        except Exception:
            pass
        if getattr(self, "_destroyed_connected", False):
            self._destroyed_connected = False
            try:
                self.destroyed[()].disconnect(self._destroyed_handler)
            except (RuntimeError, TypeError):
                pass


class RemoteSingleSelector(RemoteSearchSelector):
    """Convenience single-selection remote searchable selector."""

    def __init__(
        self,
        source: Optional[RemoteOptionSource] = None,
        *,
        pageSize: int = 50,
        maxCachedPages: int = 3,
        debounceMs: int = 0,
        language: str = "zh_CN",
        autoFetch: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(
            source=source,
            mode="single",
            pageSize=pageSize,
            maxCachedPages=maxCachedPages,
            debounceMs=debounceMs,
            language=language,
            autoFetch=autoFetch,
            parent=parent,
        )


class RemoteMultiSelector(RemoteSearchSelector):
    """Convenience multi-selection remote searchable selector."""

    def __init__(
        self,
        source: Optional[RemoteOptionSource] = None,
        *,
        pageSize: int = 50,
        maxCachedPages: int = 3,
        debounceMs: int = 0,
        language: str = "zh_CN",
        autoFetch: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(
            source=source,
            mode="multi",
            pageSize=pageSize,
            maxCachedPages=maxCachedPages,
            debounceMs=debounceMs,
            language=language,
            autoFetch=autoFetch,
            parent=parent,
        )


__all__ = [
    "RemoteOption",
    "RemoteOptionPage",
    "RemoteOptionSource",
    "Deterministic100kRemoteOptionSource",
    "RemoteSearchSelector",
    "RemoteSingleSelector",
    "RemoteMultiSelector",
]
