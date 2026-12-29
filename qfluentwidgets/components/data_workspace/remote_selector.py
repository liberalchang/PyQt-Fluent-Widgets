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
from dataclasses import dataclass, field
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
    QEvent,
    QObject,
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
from .workflow_guard import (
    AsyncPagedWindowCache,
    RequestEpochGuard,
    RequestToken,
)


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
        self._queryIndexCache: Dict[str, List[int]] = {}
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

    @property
    def totalCount(self) -> int:
        return self._totalCount

    @property
    def slowOutOfOrder(self) -> bool:
        return self._slowOutOfOrder

    @slowOutOfOrder.setter
    def slowOutOfOrder(self, enabled: bool) -> None:
        self.setSlowOutOfOrder(enabled)

    @property
    def injectQueryError(self) -> bool:
        return self._injectQueryError

    @injectQueryError.setter
    def injectQueryError(self, enabled: bool) -> None:
        self.setInjectQueryError(enabled)

    @property
    def simulateEmpty(self) -> bool:
        return self._simulateEmpty

    @simulateEmpty.setter
    def simulateEmpty(self, enabled: bool) -> None:
        self.setSimulateEmpty(enabled)

    @property
    def cancelledCount(self) -> int:
        return self._cancelledCount

    @property
    def fetchCallCount(self) -> int:
        return self._fetchCallCount

    @property
    def resolveCallCount(self) -> int:
        return self._resolveCallCount

    def setSlowOutOfOrder(self, enabled: bool) -> None:
        flag = bool(enabled)
        self._slowOutOfOrder = flag
        self._holdArmedForSlow = flag

    def setHoldNextQuery(self, enabled: bool = True) -> None:
        self._holdNextQuery = bool(enabled)

    def setInjectQueryError(self, enabled: bool, message: Optional[str] = None) -> None:
        self._injectQueryError = bool(enabled)
        if message is not None:
            self._errorMessage = str(message)

    def setSimulateEmpty(self, enabled: bool) -> None:
        self._simulateEmpty = bool(enabled)

    def clearFaults(self) -> None:
        self._slowOutOfOrder = False
        self._holdNextQuery = False
        self._holdArmedForSlow = False
        self._injectQueryError = False
        self._simulateEmpty = False

    def pendingCount(self) -> int:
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
        self._invalidated[key] = str(reason) or "Option invalidated on server"

    def deleteOption(
        self,
        optionId: str,
        reason: str = "Option deleted on server",
    ) -> None:
        key = str(optionId).strip()
        if not key:
            return
        self._deleted[key] = str(reason) or "Option deleted on server"
        self._invalidated.pop(key, None)
        self._queryIndexCache.clear()

    def restoreOption(self, optionId: str) -> None:
        key = str(optionId).strip()
        self._invalidated.pop(key, None)
        if key in self._deleted:
            self._deleted.pop(key, None)
            self._queryIndexCache.clear()

    def _index_for_id(self, optionId: str) -> Optional[int]:
        if not optionId.startswith("OPT-"):
            return None
        raw = optionId[4:]
        if not raw.isdigit():
            return None
        idx = int(raw) - 1
        if 0 <= idx < self._totalCount:
            return idx
        return None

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

    def _matching_indices(self, query_lower: str) -> List[int]:
        cached = self._queryIndexCache.get(query_lower)
        if cached is not None:
            return cached

        if query_lower.startswith("opt-") and query_lower[4:].isdigit() and len(query_lower) == 10:
            idx = self._index_for_id(query_lower.upper())
            if idx is not None and f"OPT-{idx + 1:06d}" not in self._deleted:
                result = [idx]
            else:
                result = []
            self._queryIndexCache[query_lower] = result
            return result

        # Precompute static lowercase bucket tokens for fast 100k scan.
        group_tokens = tuple(g.lower() for g in _GROUPS)
        zh_tokens = tuple(z.lower() for z in _GROUP_ZH)
        prefix_tokens = tuple(p.lower() for p in _LABEL_PREFIX)
        deleted_indices = {
            idx for opt_id in self._deleted for idx in (self._index_for_id(opt_id),) if idx is not None
        }

        matches: List[int] = []
        total = self._totalCount
        for index in range(total):
            if index in deleted_indices:
                continue
            if index < 3:
                if (
                    query_lower in "standard sensor"
                    or query_lower in "sensors"
                    or query_lower in "标准传感器"
                    or query_lower in f"opt-{index + 1:06d}"
                    or query_lower in f"bay {index + 1:02d}"
                    or query_lower in f"zone {_ZONES[index].lower()}"
                ):
                    matches.append(index)
                continue

            bucket = index % 6
            if (
                query_lower in group_tokens[bucket]
                or query_lower in zh_tokens[bucket]
                or query_lower in prefix_tokens[bucket]
            ):
                matches.append(index)
                continue
            if bucket == 0 and (index % 18 == 0) and query_lower in "standard sensor":
                matches.append(index)
                continue
            # Check ID / sequence / zone fallback only when query could plausibly match.
            opt_id_low = f"opt-{index + 1:06d}"
            if query_lower in opt_id_low:
                matches.append(index)
                continue
            zone_low = _ZONES[index % 8].lower()
            if query_lower in f"zone {zone_low}":
                matches.append(index)
                continue
            seq_str = f"{index // 6:05d}"
            if query_lower in seq_str:
                matches.append(index)

        if len(self._queryIndexCache) > 16:
            self._queryIndexCache.pop(next(iter(self._queryIndexCache)))
        self._queryIndexCache[query_lower] = matches
        return matches

    def _should_hold_query(self) -> bool:
        if self._holdNextQuery:
            self._holdNextQuery = False
            return True
        if self._slowOutOfOrder and self._holdArmedForSlow and not self._pending:
            self._holdArmedForSlow = False
            return True
        return False

    def fetchPage(
        self,
        query: str,
        page: int,
        pageSize: int,
        onSuccess: Callable[[RemoteOptionPage], None],
        onError: Callable[[str], None],
    ) -> Callable[[], None]:
        self._fetchCallCount += 1
        norm_query = str(query or "").strip()
        q_low = norm_query.lower()
        p_size = max(1, int(pageSize))
        req_page = max(1, int(page))

        cancelled = {"flag": False}
        pending_entry: Optional[_PendingCallback] = None

        def _cancel() -> None:
            if not cancelled["flag"]:
                cancelled["flag"] = True
                self._cancelledCount += 1
                if pending_entry is not None:
                    pending_entry.cancelled = True

        def _execute() -> None:
            if self._injectQueryError:
                onError(self._errorMessage)
                return
            if self._simulateEmpty:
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

            if not q_low:
                if not self._deleted:
                    total = self._totalCount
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
                    onSuccess(
                        RemoteOptionPage(
                            items=items,
                            totalCount=total,
                            page=safe_page,
                            pageSize=p_size,
                            query=norm_query,
                        )
                    )
                    return
                indices = self._matching_indices("")
            else:
                indices = self._matching_indices(q_low)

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
            onSuccess(
                RemoteOptionPage(
                    items=items,
                    totalCount=total,
                    page=safe_page,
                    pageSize=p_size,
                    query=norm_query,
                )
            )

        if self._should_hold_query():
            pending_entry = _PendingCallback(
                kind="fetchPage",
                description=f"query={norm_query!r} page={req_page}",
                deliver=_execute,
            )
            self._pending.append(pending_entry)
        else:
            _execute()

        return _cancel

    def resolveByIds(
        self,
        ids: Sequence[str],
        onSuccess: Callable[[Dict[str, RemoteOption]], None],
        onError: Callable[[str], None],
    ) -> Callable[[], None]:
        self._resolveCallCount += 1
        req_ids = [str(i) for i in ids if str(i)]
        cancelled = {"flag": False}

        def _cancel() -> None:
            if not cancelled["flag"]:
                cancelled["flag"] = True
                self._cancelledCount += 1

        resolved: Dict[str, RemoteOption] = {}
        for opt_id in req_ids:
            idx = self._index_for_id(opt_id)
            if idx is not None:
                opt = self._build_option(idx, includeDeletedAsInvalid=True)
                if opt is not None:
                    resolved[opt_id] = opt
            elif opt_id in self._deleted:
                resolved[opt_id] = RemoteOption(
                    id=opt_id,
                    label=opt_id,
                    enabled=False,
                    invalid=True,
                    invalidReason=self._deleted[opt_id],
                )
            else:
                reason = self._invalidated.get(opt_id, "Option no longer exists")
                resolved[opt_id] = RemoteOption(
                    id=opt_id,
                    label=opt_id,
                    enabled=False,
                    invalid=True,
                    invalidReason=reason,
                )

        onSuccess(resolved)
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
        self._chips: List[Chip] = []
        self._disposed = False

        self._debounceTimer = QTimer(self)
        self._debounceTimer.setSingleShot(True)
        self._debounceTimer.timeout.connect(self._onDebounceTimeout)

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
        self.chipsLayout = FlowLayout(self.chipsContainer, needAni=False)
        self.chipsLayout.setContentsMargins(6, 4, 6, 4)
        self.chipsLayout.setHorizontalSpacing(6)
        self.chipsLayout.setVerticalSpacing(4)
        self.selectedEmptyLabel = CaptionLabel(self.chipsContainer)
        self.selectedEmptyLabel.setObjectName(f"{self.objectName()}_selectedEmptyLabel")
        self.chipsLayout.addWidget(self.selectedEmptyLabel)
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
        accent = semanticColor(SemanticColor.ACCENT, widget=self)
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
            f"QListWidget#{self.optionsList.objectName()}::item {{"
            f"  padding: 5px 8px;"
            f"  border-bottom: 1px solid {colorToQss(card_spec.border)};"
            f"}}"
            f"QListWidget#{self.optionsList.objectName()}::item:selected {{"
            f"  background-color: {colorToQss(accent)};"
            f"  color: {colorToQss(semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self))};"
            f"}}"
        )
        self._style_chips()
        self._render_option_items()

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

    def setSelectedOptions(self, options: Sequence[RemoteOption]) -> None:
        new_sel: "OrderedDict[str, RemoteOption]" = OrderedDict()
        for opt in options:
            opt_id = str(opt.id)
            if not opt_id:
                continue
            if self._mode == "single":
                new_sel.clear()
            new_sel[opt_id] = opt
        self._selected = new_sel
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
            self._selected = OrderedDict([(opt_id, option)])
        else:
            self._selected[opt_id] = option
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
        self._sync_selection_ui(emit=True)
        return True

    def removeInvalidSelections(self) -> int:
        to_remove = [opt_id for opt_id, opt in self._selected.items() if opt.invalid]
        if not to_remove:
            return 0
        for opt_id in to_remove:
            del self._selected[opt_id]
        self._sync_selection_ui(emit=True)
        return len(to_remove)

    def clearSelection(self) -> None:
        if not self._selected:
            return
        self._selected.clear()
        self._sync_selection_ui(emit=True)

    def revalidateSelection(self) -> None:
        """Re-resolve all currently selected business IDs against the remote source."""
        if self._disposed:
            return
        ids = list(self._selected.keys())
        if not ids:
            self._update_invalid_banner()
            return

        self._cancel_active_resolve()
        token = self._epochGuard.begin(self._resolveScope)
        self._activeResolveToken = token

        def _on_success(resolved: Dict[str, RemoteOption]) -> None:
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
            for opt_id in list(self._selected.keys()):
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
                        updated = True
            if updated:
                self._sync_selection_ui(emit=True)
            else:
                self._update_invalid_banner()

        def _on_error(_msg: str) -> None:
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

    def _rebuild_chips(self) -> None:
        # Remove previous chips safely
        for chip in self._chips:
            self.chipsLayout.removeWidget(chip)
            chip.deleteLater()
        self._chips.clear()

        has_items = bool(self._selected)
        self.selectedEmptyLabel.setVisible(not has_items)
        if not has_items:
            return

        for opt in self._selected.values():
            prefix = self._tr("invalid_chip_prefix") if opt.invalid else ""
            chip_text = f"{prefix}{opt.label} · {opt.id}"
            chip = Chip(chip_text, parent=self.chipsContainer, closable=True, checkable=False)
            chip.setObjectName(f"{self.objectName()}_chip_{opt.id}")
            chip.setProperty("businessId", opt.id)
            chip.setProperty("remoteInvalid", opt.invalid)

            tip_parts = [f"{opt.label} ({opt.id})"]
            if opt.group:
                tip_parts.append(opt.group)
            if opt.description:
                tip_parts.append(opt.description)
            if opt.invalid:
                reason = opt.invalidReason or self._tr("invalid_badge")
                tip_parts.append(self._tr("invalid_chip_reason", reason=reason))
            tip_text = " — ".join(tip_parts)
            chip.setToolTip(tip_text)

            if opt.invalid:
                reason = opt.invalidReason or self._tr("invalid_badge")
                chip_a11y = f"{self._tr('invalid_badge')}: {opt.label} ({opt.id}) — {reason}"
            else:
                chip_a11y = f"{opt.label} ({opt.id})"
            chip.setAccessibleName(chip_a11y)
            chip.closeButton.setAccessibleName(
                self._tr("remove_chip_a11y", label=opt.label, id=opt.id)
            )
            chip.closeButton.setToolTip(
                self._tr("remove_chip_a11y", label=opt.label, id=opt.id)
            )
            chip.closed.connect(lambda _opt_id=opt.id: self.deselectById(_opt_id))
            self.chipsLayout.addWidget(chip)
            self._chips.append(chip)

        self._style_chips()
        self.chipsContainer.updateGeometry()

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
        if self._activeQueryToken is not None:
            self._epochGuard.cancel(self._queryScope)
            self._activeQueryToken = None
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

        cache_token: Optional[RequestToken] = None
        if self._cache.totalCount() > page_idx * self._pageSize:
            cache_token = self._cache.beginPageFetch(page_idx)

        def _on_success(pageObj: RemoteOptionPage) -> None:
            if self._disposed:
                return
            if not self._epochGuard.accept(query_token):
                self._ignoredStaleCount += 1
                return
            self._epochGuard.release(query_token)
            if self._activeQueryToken == query_token:
                self._activeQueryToken = None
            self._activeCancel = None

            total = max(0, int(pageObj.totalCount))
            safe_page_size = max(1, int(pageObj.pageSize or self._pageSize))
            total_pages = max(1, (total + safe_page_size - 1) // safe_page_size) if total > 0 else 1
            safe_page = max(1, min(int(pageObj.page or req_page), total_pages))
            safe_page_idx = safe_page - 1
            items = list(pageObj.items)

            # Update cache bounds if total count changed; avoid wiping valid cached pages.
            if total != self._cache.totalCount():
                self._cache.setTotalCount(total, clearCache=resetCache)

            if total > 0 and items:
                serialized = [_option_to_dict(opt) for opt in items]
                if cache_token is not None and safe_page_idx == page_idx:
                    self._cache.completePageFetch(safe_page_idx, cache_token, serialized)
                else:
                    if cache_token is not None:
                        self._cache.cancelPage(page_idx)
                    tok = self._cache.beginPageFetch(safe_page_idx)
                    if tok is not None:
                        self._cache.completePageFetch(safe_page_idx, tok, serialized)
            elif cache_token is not None:
                self._cache.cancelPage(page_idx)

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
            if self._disposed:
                return
            if not self._epochGuard.accept(query_token):
                self._ignoredStaleCount += 1
                return
            self._epochGuard.release(query_token)
            if self._activeQueryToken == query_token:
                self._activeQueryToken = None
            self._activeCancel = None
            if cache_token is not None:
                self._cache.failPageFetch(page_idx, cache_token, str(error_msg))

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
            marker = "[x]" if (self._mode == "multi" and is_selected) else (
                "(*)" if (self._mode == "single" and is_selected) else "[ ]"
            )
            badges: List[str] = []
            if opt.invalid:
                badges.append(self._tr("invalid_badge"))
            elif not opt.enabled:
                badges.append(self._tr("disabled_badge"))
            if opt.group:
                badges.append(opt.group)
            suffix = f"  ({', '.join(badges)})" if badges else ""
            display = f"{marker} {opt.label}  ·  {opt.id}{suffix}"

            if idx < self.optionsList.count():
                item = self.optionsList.item(idx)
                item.setText(display)
            else:
                item = QListWidgetItem(display, self.optionsList)
            item.setData(Qt.ItemDataRole.UserRole, opt.id)
            item.setData(Qt.ItemDataRole.UserRole + 1, opt)

            tip_parts = [f"{opt.label} ({opt.id})"]
            if opt.description:
                tip_parts.append(opt.description)
            if opt.invalid:
                tip_parts.append(
                    self._tr("invalid_chip_reason", reason=opt.invalidReason or self._tr("invalid_badge"))
                )
            item.setToolTip(" — ".join(tip_parts))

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
        except RuntimeError:
            pass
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
