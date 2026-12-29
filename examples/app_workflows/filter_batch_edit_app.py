# coding:utf-8
"""M22 Application-Level Workflow 1:
Filter -> Pagination -> Cross-page Selection -> Batch Edit -> Conflict Recovery
over a 100,000-row simulated data source.

Reusable imports:
    from examples.app_workflows.filter_batch_edit_app import (
        BatchEditWorkflowResult,
        ConflictRecord,
        Deterministic100kPagedDataSource,
        FilterBatchEditPage,
        FilterBatchEditWindow,
        WorkflowPagedController,
        measure_100k_filtered_search,
        measure_100k_performance,
    )

Run standalone:
    python examples/app_workflows/filter_batch_edit_app.py
"""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import statistics
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple
import uuid

from PySide6.QtCore import QCoreApplication, QEvent, QLocale, QObject, QTimer, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    Chip,
    DataColumn,
    DataColumnType,
    DragOnlySplitter,
    FluentDataGrid,
    FluentForm,
    FluentIcon as FIF,
    FormFieldSpec,
    FormFieldType,
    InfoBar,
    InfoBarPosition,
    MultiSelectionComboBox,
    Pager,
    PrimaryPushButton,
    PushButton,
    RangeSlider,
    SearchLineEdit,
    SemanticColor,
    StrongBodyLabel,
    ViewState,
    colorToQss,
    designTokens,
    semanticColor,
)
from qfluentwidgets.common.material_surface import is_high_contrast
from qfluentwidgets.components.layout import FlowLayout
from qfluentwidgets.components.data_workspace import (
    DataSourceQuery,
    DataSourceResponse,
    FilterCondition,
    FilterFieldSpec,
    FilterFieldType,
    FilterGroup,
    FilterOperator,
    MutationRequest,
    MutationResult,
    PagedDataSourceController,
    RequestEpochGuard,
    RequestToken,
    SubmissionLock,
    default_file_filter_schema,
    evaluate_filter,
    validate_filter,
)
from qfluentwidgets.components.widgets._m3_utils import isQtValid


# ---------------------------------------------------------------------------
# Constants & Bilingual Copy
# ---------------------------------------------------------------------------

_CATEGORIES = ("文件夹", "配置", "点云", "文档", "图像", "日志")
_CATEGORIES_LOWER = tuple(c.lower() for c in _CATEGORIES)
_EXTS = {
    "文件夹": "",
    "配置": ".json",
    "点云": ".pcd",
    "文档": ".md",
    "图像": ".png",
    "日志": ".log",
}
_IS_FOLDER = tuple(c == "文件夹" for c in _CATEGORIES)
_EXTS_LIST = tuple(_EXTS[c] for c in _CATEGORIES)
_PREFIXES = tuple("folder_" if _IS_FOLDER[s] else "asset_" for s in range(6))
_SLOT_NAME_CHARS = tuple(frozenset(_PREFIXES[s] + "0123456789" + _EXTS_LIST[s].lower()) for s in range(6))
_STATUSES = ("ready", "processing", "warning", "error", "archived")
_OWNERS = ("liber", "lidar-team", "qa", "vision", "system", "docs")
_BASE_TIME = datetime(2026, 12, 23, 18, 0)
_DEFAULT_SEARCH_FIELDS = ("name", "type_label", "owner", "status", "notes")
_SCAN_CHUNK_SIZE = 1024
_BATCH_INFLIGHT_KEY = "__filter_batch_inflight__"

MAX_SYNTHETIC_SIZE_KB = 4600

_I18N: Dict[str, Dict[str, str]] = {
    "zh_CN": {
        "window_title": "M22 批量编辑与冲突恢复工作流（10万行分页）",
        "page_title": "数据筛选与批量编辑工作流",
        "search_ph": "搜索名称 / 负责人 / 状态… (Ctrl+F)",
        "search_a11y": "搜索关键词筛选",
        "status_ph": "状态多选筛选",
        "status_a11y": "状态多选筛选器",
        "size_label": "大小 (KB)",
        "size_a11y": "文件大小范围筛选",
        "apply_filters": "应用筛选",
        "apply_filters_a11y": "应用筛选条件",
        "reset_filters": "重置筛选",
        "reset_filters_a11y": "重置全部筛选条件",
        "lang_toggle": "EN",
        "lang_toggle_a11y": "切换到英文界面 (Alt+L)",
        "pager_a11y": "数据分页导航",
        "pager_jump_a11y": "跳转到指定页码",
        "batch_title": "批量编辑 (Ctrl+E)",
        "batch_hint": "留空或选择“保持不变”的字段不会被覆盖；Ctrl+Enter 提交",
        "keep_unchanged": "保持不变",
        "field_status": "状态",
        "field_owner": "负责人",
        "field_priority": "优先级",
        "field_readonly": "只读",
        "field_notes": "批量备注",
        "field_notes_ph": "可选批量备注",
        "grid_col_id": "ID",
        "grid_col_name": "名称",
        "grid_col_type": "类型",
        "grid_col_status": "状态",
        "grid_col_size": "大小(KB)",
        "grid_col_owner": "负责人",
        "grid_col_priority": "优先级",
        "grid_col_readonly": "只读",
        "grid_col_notes": "备注",
        "grid_type_folder": "文件夹",
        "grid_type_config": "配置",
        "grid_type_point_cloud": "点云",
        "grid_type_document": "文档",
        "grid_type_image": "图像",
        "grid_type_log": "日志",
        "submit_batch": "提交批量编辑",
        "submit_batch_a11y": "提交批量编辑 (Ctrl+Enter)",
        "undo_btn": "撤销",
        "undo_a11y": "撤销上次批量编辑 (Ctrl+Z)",
        "clear_sel_btn": "清空勾选",
        "clear_sel_a11y": "清空跨页勾选记录",
        "conflict_title": "检测到乐观锁修订冲突",
        "conflict_desc": "以下记录在提交前已被远端修改，未冲突的记录已安全提交。请选择处理方式：",
        "conflict_table_a11y": "修订冲突对比表",
        "col_id": "ID",
        "col_name": "名称",
        "col_local": "本地拟写入",
        "col_remote": "远端当前值",
        "col_revs": "本地/远端版本",
        "keep_remote": "保留远端 (Alt+K)",
        "keep_remote_a11y": "保留远端值并放弃冲突项的本地修改",
        "force_overwrite": "强制覆盖 (Alt+O)",
        "force_overwrite_a11y": "使用最新远端版本号强制覆盖冲突项",
        "conflict_undo": "撤销 (Ctrl+Z)",
        "retry_btn": "重试 (Alt+T)",
        "retry_a11y": "重试失败的请求",
        "empty_title": "未找到匹配记录",
        "empty_desc": "当前筛选条件没有匹配结果，可按 Enter 或点击重置筛选恢复数据。",
        "fault_title": "故障注入控制",
        "fault_slow": "慢响应/乱序",
        "fault_error": "注入查询错误",
        "fault_save_err": "注入保存错误",
        "fault_empty": "模拟空结果",
        "fault_conflict": "模拟远端冲突",
        "fault_dup": "重复提交测试",
        "fault_a11y_slow": "注入慢响应乱序故障",
        "fault_a11y_error": "注入查询失败故障",
        "fault_a11y_save_err": "注入批量保存失败故障",
        "fault_a11y_empty": "应用无匹配条件模拟空结果",
        "fault_a11y_conflict": "提升首条勾选记录远端版本以模拟冲突",
        "fault_a11y_dup": "触发相同幂等键的重复批量提交测试",
        "grid_a11y": "十万行数据表格，方向键移动，空格勾选",
        "form_a11y": "批量编辑表单",
        "status_ready": "就绪",
        "bool_true": "是",
        "bool_false": "否",
        "selected_chip": "跨页已选: {n}",
        "cache_chip": "缓存页: {cur}/{max}",
        "writes_chip": "后端写入: {n}",
        "err_banner_query": "查询失败（已保留现有数据与筛选）：{msg}",
        "err_banner_batch": "批量保存失败（已保留编辑草稿）：{msg}",
        "msg_no_selection": "请先勾选至少一条记录（可在表格中按空格勾选）。",
        "msg_no_changes": "请至少修改一个批量编辑字段后再提交。",
        "msg_batch_ok": "已提交 {n} 条记录的批量修改。",
        "msg_batch_conflict": "已提交 {ok} 条，检测到 {cf} 条修订冲突，请在冲突面板处理。",
        "msg_dup_blocked": "检测到重复提交（飞行中或幂等键已处理），已拦截未重复写入。",
        "msg_keep_remote": "已保留远端数据（共 {n} 条冲突记录已同步）。",
        "msg_force_ok": "已强制覆盖 {n} 条冲突记录。",
        "msg_undo_ok": "已撤销上次批量编辑（恢复 {n} 条记录）。",
        "msg_undo_conflict": "撤销部分完成：已恢复 {ok} 条，检测到 {cf} 条冲突或失败（已保留在撤销栈中）。",
        "msg_nothing_undo": "当前没有可撤销的批量编辑。",
        "msg_slow_dropped": "已丢弃过期乱序响应（忽略计数：{n}）。",
    },
    "en_US": {
        "window_title": "M22 Batch Edit & Conflict Recovery Workflow (100k Rows)",
        "page_title": "Filter, Pagination & Batch Edit Workflow",
        "search_ph": "Search name / owner / status… (Ctrl+F)",
        "search_a11y": "Search keyword filter",
        "status_ph": "Status multi-select",
        "status_a11y": "Status multi-select filter",
        "size_label": "Size (KB)",
        "size_a11y": "File size range filter",
        "apply_filters": "Apply Filters",
        "apply_filters_a11y": "Apply filter criteria",
        "reset_filters": "Reset Filters",
        "reset_filters_a11y": "Reset all filter criteria",
        "lang_toggle": "中文",
        "lang_toggle_a11y": "Switch UI language to Chinese (Alt+L)",
        "pager_a11y": "Data pagination controls",
        "pager_jump_a11y": "Jump to page number",
        "batch_title": "Batch Edit (Ctrl+E)",
        "batch_hint": "Empty or 'Keep unchanged' fields are skipped; Ctrl+Enter to submit",
        "keep_unchanged": "Keep unchanged",
        "field_status": "Status",
        "field_owner": "Owner",
        "field_priority": "Priority",
        "field_readonly": "Read-only",
        "field_notes": "Batch Notes",
        "field_notes_ph": "Optional batch note",
        "grid_col_id": "ID",
        "grid_col_name": "Name",
        "grid_col_type": "Type",
        "grid_col_status": "Status",
        "grid_col_size": "Size (KB)",
        "grid_col_owner": "Owner",
        "grid_col_priority": "Priority",
        "grid_col_readonly": "Read-only",
        "grid_col_notes": "Notes",
        "grid_type_folder": "Folder",
        "grid_type_config": "Config",
        "grid_type_point_cloud": "Point Cloud",
        "grid_type_document": "Document",
        "grid_type_image": "Image",
        "grid_type_log": "Log",
        "submit_batch": "Submit Batch Edit",
        "submit_batch_a11y": "Submit batch edit (Ctrl+Enter)",
        "undo_btn": "Undo",
        "undo_a11y": "Undo last batch edit (Ctrl+Z)",
        "clear_sel_btn": "Clear Checked",
        "clear_sel_a11y": "Clear cross-page checked rows",
        "conflict_title": "Optimistic-Concurrency Conflict Detected",
        "conflict_desc": "These records were modified remotely before submit. Non-conflicting updates were saved. Choose recovery:",
        "conflict_table_a11y": "Revision conflict comparison table",
        "col_id": "ID",
        "col_name": "Name",
        "col_local": "Local Draft",
        "col_remote": "Remote Current",
        "col_revs": "Local/Remote Rev",
        "keep_remote": "Keep Remote (Alt+K)",
        "keep_remote_a11y": "Keep remote values and discard conflicting local edits",
        "force_overwrite": "Force Overwrite (Alt+O)",
        "force_overwrite_a11y": "Overwrite conflicting records using latest remote revisions",
        "conflict_undo": "Undo (Ctrl+Z)",
        "retry_btn": "Retry (Alt+T)",
        "retry_a11y": "Retry failed request",
        "empty_title": "No Matching Records",
        "empty_desc": "No rows match the active filters. Click Reset Filters or press Enter to restore data.",
        "fault_title": "Fault Injection Controls",
        "fault_slow": "Slow / Out-of-Order",
        "fault_error": "Inject Query Error",
        "fault_save_err": "Inject Save Error",
        "fault_empty": "Simulate Empty",
        "fault_conflict": "Simulate Conflict",
        "fault_dup": "Duplicate Submit",
        "fault_a11y_slow": "Inject slow out-of-order response fault",
        "fault_a11y_error": "Inject query failure fault",
        "fault_a11y_save_err": "Inject batch save failure fault",
        "fault_a11y_empty": "Apply non-matching filter to simulate empty result",
        "fault_a11y_conflict": "Bump remote revision of first checked row to simulate conflict",
        "fault_a11y_dup": "Trigger duplicate batch submit with identical idempotency key",
        "grid_a11y": "100k-row data grid, arrows move focus, Space toggles checkbox",
        "form_a11y": "Batch edit form",
        "status_ready": "Ready",
        "bool_true": "True",
        "bool_false": "False",
        "selected_chip": "Cross-page checked: {n}",
        "cache_chip": "Cached pages: {cur}/{max}",
        "writes_chip": "Backend writes: {n}",
        "err_banner_query": "Query failed (existing rows & filters preserved): {msg}",
        "err_banner_batch": "Batch save failed (edit draft preserved): {msg}",
        "msg_no_selection": "Check at least one record first (press Space on a grid row).",
        "msg_no_changes": "Change at least one batch edit field before submitting.",
        "msg_batch_ok": "Committed batch edit for {n} record(s).",
        "msg_batch_conflict": "Saved {ok} record(s); detected {cf} conflict(s). Resolve in the conflict panel.",
        "msg_dup_blocked": "Duplicate submit blocked (in-flight or idempotency key already applied).",
        "msg_keep_remote": "Kept remote values for {n} conflicting record(s).",
        "msg_force_ok": "Force-overwrote {n} conflicting record(s).",
        "msg_undo_ok": "Undid last batch edit ({n} record(s) restored).",
        "msg_undo_conflict": "Undo incomplete: restored {ok} record(s); {cf} conflict(s) or failure(s) kept in undo stack.",
        "msg_nothing_undo": "Nothing to undo.",
        "msg_slow_dropped": "Discarded stale out-of-order response (ignored: {n}).",
    },
}


_GRID_COLUMN_TITLE_KEYS = {
    "id": "grid_col_id",
    "name": "grid_col_name",
    "type_label": "grid_col_type",
    "status": "grid_col_status",
    "size_kb": "grid_col_size",
    "owner": "grid_col_owner",
    "priority": "grid_col_priority",
    "readonly": "grid_col_readonly",
    "notes": "grid_col_notes",
}

_GRID_TYPE_LABEL_KEYS = {
    "文件夹": "grid_type_folder",
    "配置": "grid_type_config",
    "点云": "grid_type_point_cloud",
    "文档": "grid_type_document",
    "图像": "grid_type_image",
    "日志": "grid_type_log",
}


def _display_type_label(value: Any, language: str) -> str:
    if value is None:
        return ""
    text = str(value)
    key = _GRID_TYPE_LABEL_KEYS.get(text)
    if key is None:
        return text
    table = _I18N.get(language, _I18N["zh_CN"])
    return table.get(key, text)


def _type_column_formatter(language: str):
    def _format(value: Any, _record: Optional[Mapping[str, Any]] = None) -> str:
        return _display_type_label(value, language)

    return _format


def workflow_columns(language: str = "zh_CN") -> List[DataColumn]:
    """Grid columns reused by FilterBatchEditPage and performance benchmarks."""
    lang = language if language in _I18N else "zh_CN"
    titles = _I18N[lang]
    return [
        DataColumn(key="id", title=titles["grid_col_id"], columnType=DataColumnType.NUMBER, width=76),
        DataColumn(key="name", title=titles["grid_col_name"], columnType=DataColumnType.TEXT, stretch=True),
        DataColumn(
            key="type_label",
            title=titles["grid_col_type"],
            columnType=DataColumnType.TEXT,
            width=88,
            formatter=_type_column_formatter(lang),
        ),
        DataColumn(key="status", title=titles["grid_col_status"], columnType=DataColumnType.TEXT, width=102),
        DataColumn(key="size_kb", title=titles["grid_col_size"], columnType=DataColumnType.NUMBER, width=96),
        DataColumn(key="owner", title=titles["grid_col_owner"], columnType=DataColumnType.TEXT, width=100),
        DataColumn(key="priority", title=titles["grid_col_priority"], columnType=DataColumnType.NUMBER, width=68),
        DataColumn(key="readonly", title=titles["grid_col_readonly"], columnType=DataColumnType.BOOLEAN, width=60),
        DataColumn(key="notes", title=titles["grid_col_notes"], columnType=DataColumnType.TEXT, width=140),
    ]


def workflow_filter_schema() -> Dict[str, FilterFieldSpec]:
    """Extended FilterBuilder schema matching Deterministic100kPagedDataSource."""
    schema = default_file_filter_schema()
    schema["priority"] = FilterFieldSpec("priority", "优先级", FilterFieldType.NUMBER)
    schema["notes"] = FilterFieldSpec("notes", "备注", FilterFieldType.TEXT)
    return schema


def _encode_cursor(offset: int, revision: int) -> str:
    return f"r{int(revision)}:o{max(0, int(offset))}"


def _decode_cursor(cursor: Optional[str], expected_revision: int) -> int:
    if not cursor or not isinstance(cursor, str) or ":" not in cursor:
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


def _filter_uses_field(node: Any, field_name: str) -> bool:
    if node is None:
        return False
    if isinstance(node, FilterCondition):
        return node.field == field_name
    if isinstance(node, FilterGroup):
        return any(_filter_uses_field(child, field_name) for child in node.conditions)
    return False


class _AsyncFetchBridge(QObject):
    """Qt main-thread signal bridge for delivering background scan results."""

    responseReady = Signal(int, object)


class _ResponsiveFlowLayout(FlowLayout):
    """Non-animated FlowLayout respecting item.minimumSize() to prevent overlap."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        hSpacing: int = 8,
        vSpacing: int = 6,
        margins: Tuple[int, int, int, int] = (0, 0, 0, 0),
        isTight: bool = True,
    ):
        super().__init__(parent=parent, needAni=False, isTight=isTight)
        self.setHorizontalSpacing(hSpacing)
        self.setVerticalSpacing(vSpacing)
        self.setContentsMargins(*margins)

    def _effectiveItemSize(self, item):
        sz = item.sizeHint().expandedTo(item.minimumSize())
        w = item.widget()
        if w is not None:
            sz = sz.expandedTo(w.minimumSize())
        return sz

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            item = self._items.pop(index)
            w = item.widget()
            return w if w is not None else item
        return None

    def _doLayout(self, rect, move: bool):
        margin = self.contentsMargins()
        x = rect.x() + margin.left()
        y = rect.y() + margin.top()
        right = rect.right() - margin.right()
        rowHeight = 0
        spaceX = self.horizontalSpacing()
        spaceY = self.verticalSpacing()

        for item in self._items:
            w = item.widget()
            if w is not None and w.isHidden() and self.isTight:
                continue

            itemSize = self._effectiveItemSize(item)
            nextX = x + itemSize.width() + spaceX

            if nextX - spaceX > right and rowHeight > 0:
                x = rect.x() + margin.left()
                y = y + rowHeight + spaceY
                nextX = x + itemSize.width() + spaceX
                rowHeight = 0

            if move:
                from PySide6.QtCore import QPoint, QRect

                item.setGeometry(QRect(QPoint(x, y), itemSize))

            x = nextX
            rowHeight = max(rowHeight, itemSize.height())

        return y + rowHeight + margin.bottom() - rect.y()

    def minimumSize(self):
        from PySide6.QtCore import QSize

        size = QSize(0, 0)
        for item in self._items:
            w = item.widget()
            if w is not None and w.isHidden() and self.isTight:
                continue
            size = size.expandedTo(item.minimumSize())
            if w is not None:
                size = size.expandedTo(w.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def sizeHint(self):
        return self.minimumSize()


# ---------------------------------------------------------------------------
# Data Contracts for Batch Edit & Conflict Recovery
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ConflictRecord:
    """Single row optimistic-concurrency conflict snapshot."""

    rowId: Any
    name: str
    localChanges: Dict[str, Any]
    remoteRecord: Dict[str, Any]
    expectedRevision: int
    serverRevision: int
    beforeSnapshot: Dict[str, Any]


@dataclass(frozen=True)
class BatchUndoItem:
    """Single row undo record inside a batch mutation."""

    rowId: Any
    before: Dict[str, Any]
    after: Dict[str, Any]
    beforeRevision: int
    afterRevision: int


@dataclass
class BatchEditWorkflowResult:
    """Aggregated outcome of a batch edit submission."""

    idempotencyKey: str
    deduplicated: bool = False
    inFlightBlocked: bool = False
    error: str = ""
    committed: List[MutationResult] = field(default_factory=list)
    conflicts: List[ConflictRecord] = field(default_factory=list)
    failed: List[MutationResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.error and not self.failed and not self.conflicts and not self.inFlightBlocked


# ---------------------------------------------------------------------------
# Deterministic 100k Paged Data Source with Controllable Fault Injection
# ---------------------------------------------------------------------------

class Deterministic100kPagedDataSource:
    """100,000-row lazy-synthesized paged source with explicit fault injection.

    Supports:
    - O(pageSize) fast-path pagination & direct page jumps when unfiltered/unsorted.
    - Optimistic-concurrency revision tracking per row.
    - Idempotent batch commit (duplicate key & in-flight submit protection).
    - Fault modes: slow/out-of-order fetch, fetch error, batch error, conflict bump,
      and duplicate/in-flight batch submit holding.
    - Clean timer cancellation on ``dispose()``.
    """

    def __init__(
        self,
        totalRows: int = 100_000,
        *,
        idField: str = "id",
        sourceId: str = "m22-100k-source",
        searchFields: Sequence[str] = _DEFAULT_SEARCH_FIELDS,
        asyncFilteredQueries: bool = True,
        asyncScanThreshold: int = 2000,
    ):
        self._sourceId = str(sourceId)
        self._idField = str(idField)
        self._totalRows = max(0, int(totalRows))
        self._schema = workflow_filter_schema()
        self._searchFields = tuple(searchFields)
        self._defaultSearchFieldsOnly = (self._searchFields == _DEFAULT_SEARCH_FIELDS)
        self._asyncFilteredQueries = bool(asyncFilteredQueries)
        self._asyncScanThreshold = max(0, int(asyncScanThreshold))

        # Sparse mutations (keeps 100k source memory tiny)
        self._stateLock = threading.RLock()
        self._bridgeLock = threading.RLock()
        self._overrides: Dict[Any, Dict[str, Any]] = {}
        self._revisions: Dict[Any, int] = {}

        # Async background scan state (lazily initialized executor)
        self._executor: Optional[ThreadPoolExecutor] = None
        self._asyncBridge: Optional[_AsyncFetchBridge] = _AsyncFetchBridge()
        self._asyncBridge.responseReady.connect(self._onAsyncResponseReady, Qt.QueuedConnection)
        self._cancelEvents: Dict[int, threading.Event] = {}
        self._asyncFutures: Dict[int, Future] = {}
        self._asyncCallbacks: Dict[int, Tuple[Callable[[DataSourceResponse], None], float]] = {}

        # Fault-injection state
        self._disposed = False
        self._holdNextFetch = False
        self._slowNextDelayMs: Optional[int] = None
        self._failNextFetchError: Optional[str] = None
        self._failNextBatchError: Optional[str] = None
        self._holdNextBatch = False
        self._pendingFetches: Dict[int, Tuple[DataSourceQuery, Callable[[DataSourceResponse], None]]] = {}
        self._cancelledIds: Set[int] = set()
        self._pendingBatches: List[Tuple[str, List[MutationRequest], Callable[[List[MutationResult], str], None]]] = []
        self._timers: List[QTimer] = []

        # Idempotency & telemetry
        self._processedKeys: Dict[str, Tuple[List[MutationResult], str]] = {}
        self._inFlightKeys: Set[str] = set()
        self.requestCount = 0
        self.completedFetchCount = 0
        self.cancelledCount = 0
        self.abortedScanCount = 0
        self.asyncFetchCount = 0
        self.lastMainThreadDispatchMs = 0.0
        self.lastEndToEndMs = 0.0
        self.backendWriteCount = 0
        self.duplicateRejectedCount = 0
        self.batchSubmitAttemptCount = 0

    # ------------------------------------------------------------------
    # Protocol properties
    # ------------------------------------------------------------------
    @property
    def sourceId(self) -> str:
        return self._sourceId

    @property
    def idField(self) -> str:
        return self._idField

    @property
    def totalRows(self) -> int:
        return self._totalRows

    def filterSchema(self) -> Dict[str, FilterFieldSpec]:
        return dict(self._schema)

    def isOffline(self) -> bool:
        return False

    # ------------------------------------------------------------------
    # Row synthesis & revision helpers
    # ------------------------------------------------------------------
    def _synthesize_row_from_snapshot(
        self,
        idx: int,
        overrides: Mapping[Any, Dict[str, Any]],
        *,
        include_mtime: bool = True,
    ) -> Dict[str, Any]:
        rid = idx + 1
        ov = overrides.get(rid)
        if ov is not None:
            return dict(ov)
        slot = idx % 6
        cat = _CATEGORIES[slot]
        is_folder = _IS_FOLDER[slot]
        name = f"folder_{idx:05d}" if is_folder else f"asset_{idx:05d}{_EXTS_LIST[slot]}"
        row: Dict[str, Any] = {
            self._idField: rid,
            "name": name,
            "type_label": cat,
            "status": _STATUSES[idx % 5],
            "size_kb": 0.0 if is_folder else round(8.0 + ((idx * 37.3) % 4500.0), 1),
            "owner": _OWNERS[slot],
            "priority": (idx % 5) + 1,
            "readonly": (idx % 9 == 0),
            "notes": "",
        }
        if include_mtime:
            row["mtime"] = _BASE_TIME - timedelta(minutes=idx * 5)
        return row

    def _synthesize_row(self, idx: int) -> Dict[str, Any]:
        rid = idx + 1
        with self._stateLock:
            ov = self._overrides.get(rid)
            if ov is not None:
                return dict(ov)
        return self._synthesize_row_from_snapshot(idx, {})

    def _snapshot_state(self) -> Tuple[Dict[Any, Dict[str, Any]], Dict[Any, int]]:
        with self._stateLock:
            overrides_snap = {k: dict(v) for k, v in self._overrides.items()}
            revisions_snap = dict(self._revisions)
        return overrides_snap, revisions_snap

    def getRecordById(self, rowId: Any) -> Optional[Dict[str, Any]]:
        with self._stateLock:
            ov = self._overrides.get(rowId)
            if ov is not None:
                return dict(ov)
        if isinstance(rowId, int) and 1 <= rowId <= self._totalRows:
            return self._synthesize_row_from_snapshot(rowId - 1, {})
        return None

    def getRevision(self, rowId: Any) -> int:
        with self._stateLock:
            return int(self._revisions.get(rowId, 1))

    def bumpRevision(self, rowId: Any, patch: Optional[Mapping[str, Any]] = None) -> int:
        """Simulate an external/remote edit increasing row revision."""
        with self._stateLock:
            rec = self.getRecordById(rowId)
            if rec is None:
                raise KeyError(f"Unknown rowId: {rowId!r}")
            if patch:
                rec.update(dict(patch))
            self._overrides[rowId] = rec
            new_rev = int(self._revisions.get(rowId, 1)) + 1
            self._revisions[rowId] = new_rev
            return new_rev

    # ------------------------------------------------------------------
    # Fault-injection controls
    # ------------------------------------------------------------------
    def holdNextFetch(self, enabled: bool = True):
        """Hold ONLY the next fetch in pending queue so a later query finishes first."""
        self._holdNextFetch = bool(enabled)

    def injectSlowNextFetch(self, delayMs: int = 180):
        """Delay ONLY the next fetch by ``delayMs`` milliseconds."""
        self._slowNextDelayMs = max(1, int(delayMs))

    def failNextFetch(self, message: str = "Simulated 503 backend error"):
        """Make ONLY the next fetch fail with ``message``."""
        self._failNextFetchError = str(message)

    def failNextBatchSubmit(self, message: str = "Simulated batch save error"):
        """Make ONLY the next batch commit fail with ``message``."""
        self._failNextBatchError = str(message)

    def holdNextBatchSubmit(self, enabled: bool = True):
        """Hold ONLY the next batch commit in-flight until dispatched."""
        self._holdNextBatch = bool(enabled)

    def pendingRequestIds(self) -> List[int]:
        return list(self._pendingFetches.keys())

    def pendingBatchCount(self) -> int:
        return len(self._pendingBatches)

    def dispatchFetch(self, requestId: int, *, error: Optional[str] = None) -> Optional[DataSourceResponse]:
        """Manually deliver a held fetch response (tests out-of-order delivery)."""
        entry = self._pendingFetches.pop(requestId, None)
        if entry is None or self._disposed:
            return None
        query, cb = entry
        resp = self._build_response(query, force_error=error)
        self.completedFetchCount += 1
        cb(resp)
        return resp

    def dispatchPendingBatch(self, *, error: Optional[str] = None) -> int:
        """Deliver the oldest held batch commit."""
        if not self._pendingBatches or self._disposed:
            return 0
        key, requests, cb = self._pendingBatches.pop(0)
        results, err_msg = self._execute_batch(key, requests, force_error=error)
        cb(results, err_msg)
        return 1

    # ------------------------------------------------------------------
    # Query build & fetch
    # ------------------------------------------------------------------
    def _ensure_executor(self) -> ThreadPoolExecutor:
        with self._stateLock:
            if self._executor is None:
                self._executor = ThreadPoolExecutor(
                    max_workers=2,
                    thread_name_prefix="qfw-100k-search",
                )
            return self._executor

    def _query_requires_scan(self, query: DataSourceQuery) -> bool:
        if query.searchText.strip():
            return True
        if query.filters is not None and not (
            isinstance(query.filters, FilterGroup) and query.filters.isEmpty()
        ):
            return True
        return bool(query.sort)

    def hasPendingAsyncFetches(self) -> bool:
        """Return True if any background filtered/sorted scan is still pending."""
        with self._stateLock:
            return bool(self._asyncCallbacks)

    def waitForPendingFetches(self, timeoutMs: int = 5000) -> bool:
        """Pump the Qt event loop until all active async scans complete."""
        deadline = time.perf_counter() + max(0.0, float(timeoutMs) / 1000.0)
        app = QApplication.instance()
        while self.hasPendingAsyncFetches():
            if self._disposed:
                return False
            if app is not None:
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
                QApplication.processEvents()
            if not self.hasPendingAsyncFetches():
                return True
            if time.perf_counter() >= deadline:
                return False
            time.sleep(0.002)
        return True

    def _build_response(self, query: DataSourceQuery, force_error: Optional[str] = None) -> DataSourceResponse:
        overrides_snap, revisions_snap = self._snapshot_state()
        resp = self._build_response_from_snapshot(
            query,
            overrides_snap,
            revisions_snap,
            force_error=force_error,
            cancel_event=None,
        )
        assert resp is not None
        return resp

    def _compile_default_needle(
        self, needle: str, has_space: bool
    ) -> Tuple[Tuple[bool, ...], Tuple[bool, ...], Tuple[bool, ...]]:
        """Precompute exact per-slot and per-status predicates for default search fields."""
        if has_space:
            return (False,) * 6, (False,) * 5, (True,) * 6
        needle_chars = frozenset(needle)
        slot_always_hit = tuple(
            (needle in _CATEGORIES_LOWER[s])
            or (needle in _OWNERS[s])
            or (needle in _PREFIXES[s])
            or (needle in _EXTS_LIST[s])
            for s in range(6)
        )
        status_hit = tuple(needle in _STATUSES[s] for s in range(5))
        slot_needs_name = tuple(
            (not slot_always_hit[s]) and (needle_chars <= _SLOT_NAME_CHARS[s])
            for s in range(6)
        )
        return slot_always_hit, status_hit, slot_needs_name

    def _matches_default_needle(
        self,
        idx: int,
        needle: str,
        has_space: bool,
        slot_always_hit: Tuple[bool, ...],
        status_hit: Tuple[bool, ...],
        slot_needs_name: Tuple[bool, ...],
    ) -> bool:
        slot = idx % 6
        if not has_space:
            if slot_always_hit[slot]:
                return True
            if status_hit[idx % 5]:
                return True
            if not slot_needs_name[slot]:
                return False
            return needle in f"{_PREFIXES[slot]}{idx:05d}{_EXTS_LIST[slot]}"
        name = f"{_PREFIXES[slot]}{idx:05d}{_EXTS_LIST[slot]}"
        hay = f"{name} {_CATEGORIES_LOWER[slot]} {_OWNERS[slot]} {_STATUSES[idx % 5]} "
        return needle in hay

    def _build_response_from_snapshot(
        self,
        query: DataSourceQuery,
        overrides: Mapping[Any, Dict[str, Any]],
        revisions: Mapping[Any, int],
        *,
        force_error: Optional[str] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> Optional[DataSourceResponse]:
        if force_error is not None:
            return DataSourceResponse(
                requestId=query.requestId,
                queryRevision=query.queryRevision,
                cursor=query.cursor,
                sourceId=self._sourceId,
                error=force_error,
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
                    error=f"Invalid filter: {exc}",
                )

        needle = query.searchText.strip().lower()
        has_space = " " in needle
        has_filter = query.filters is not None and not (
            isinstance(query.filters, FilterGroup) and query.filters.isEmpty()
        )
        has_sort = bool(query.sort)
        total_rows = self._totalRows
        offset = _decode_cursor(query.cursor, query.queryRevision)
        end = offset + query.pageSize
        id_field = self._idField
        search_fields = self._searchFields
        default_fields_only = self._defaultSearchFieldsOnly

        # Fast path: O(pageSize) direct slice over 100k rows
        if not needle and not has_filter and not has_sort:
            total = total_rows
            slice_end = min(total, end)
            rows = tuple(
                self._synthesize_row_from_snapshot(i, overrides, include_mtime=True)
                for i in range(offset, slice_end)
            )
            revs = {r[id_field]: int(revisions.get(r[id_field], 1)) for r in rows}
            next_c = _encode_cursor(slice_end, query.queryRevision) if slice_end < total else None
            prev_c = _encode_cursor(max(0, offset - query.pageSize), query.queryRevision) if offset > 0 else None
            return DataSourceResponse(
                requestId=query.requestId,
                queryRevision=query.queryRevision,
                records=rows,
                nextCursor=next_c,
                prevCursor=prev_c,
                totalCount=total,
                cursor=query.cursor,
                sourceId=self._sourceId,
                revisions=revs,
            )

        filter_needs_mtime = has_filter and _filter_uses_field(query.filters, "mtime")
        has_overrides = bool(overrides)
        if needle and default_fields_only:
            slot_always_hit, status_hit, slot_needs_name = self._compile_default_needle(needle, has_space)
        else:
            slot_always_hit = (False,) * 6
            status_hit = (False,) * 5
            slot_needs_name = (False,) * 6

        # Unsorted scan: O(pageSize) memory streaming — only materialize rows in [offset, end)
        if not has_sort:
            page_list: List[Dict[str, Any]] = []
            matched_count = 0
            for idx in range(total_rows):
                if cancel_event is not None and (idx & (_SCAN_CHUNK_SIZE - 1)) == 0:
                    if cancel_event.is_set() or self._disposed:
                        return None
                rid = idx + 1
                ov = overrides.get(rid) if has_overrides else None
                if ov is not None:
                    if needle:
                        hay = " ".join(str(ov.get(f, "")) for f in search_fields).lower()
                        if needle not in hay:
                            continue
                    if has_filter and not evaluate_filter(query.filters, ov):
                        continue
                    if offset <= matched_count < end:
                        page_list.append(dict(ov))
                    matched_count += 1
                    continue

                if needle:
                    if default_fields_only:
                        if not self._matches_default_needle(
                            idx, needle, has_space, slot_always_hit, status_hit, slot_needs_name
                        ):
                            continue
                    else:
                        rec_check = self._synthesize_row_from_snapshot(idx, overrides, include_mtime=False)
                        hay = " ".join(str(rec_check.get(f, "")) for f in search_fields).lower()
                        if needle not in hay:
                            continue
                        if has_filter and not evaluate_filter(
                            query.filters,
                            self._synthesize_row_from_snapshot(idx, overrides, include_mtime=True)
                            if filter_needs_mtime
                            else rec_check,
                        ):
                            continue
                        if offset <= matched_count < end:
                            if filter_needs_mtime:
                                page_list.append(self._synthesize_row_from_snapshot(idx, overrides, include_mtime=True))
                            else:
                                rec_check["mtime"] = _BASE_TIME - timedelta(minutes=idx * 5)
                                page_list.append(rec_check)
                        matched_count += 1
                        continue

                if has_filter:
                    rec_f = self._synthesize_row_from_snapshot(idx, overrides, include_mtime=filter_needs_mtime)
                    if not evaluate_filter(query.filters, rec_f):
                        continue
                    if offset <= matched_count < end:
                        if not filter_needs_mtime:
                            rec_f["mtime"] = _BASE_TIME - timedelta(minutes=idx * 5)
                        page_list.append(rec_f)
                    matched_count += 1
                    continue

                if offset <= matched_count < end:
                    page_list.append(self._synthesize_row_from_snapshot(idx, overrides, include_mtime=True))
                matched_count += 1

            if cancel_event is not None and (cancel_event.is_set() or self._disposed):
                return None

            total = matched_count
            slice_end = min(total, end)
            page_rows = tuple(page_list)
            revs = {r[id_field]: int(revisions.get(r[id_field], 1)) for r in page_rows}
            next_c = _encode_cursor(slice_end, query.queryRevision) if slice_end < total else None
            prev_c = _encode_cursor(max(0, offset - query.pageSize), query.queryRevision) if offset > 0 else None
            return DataSourceResponse(
                requestId=query.requestId,
                queryRevision=query.queryRevision,
                records=page_rows,
                nextCursor=next_c,
                prevCursor=prev_c,
                totalCount=total,
                cursor=query.cursor,
                sourceId=self._sourceId,
                revisions=revs,
            )

        # Sorted scan: store compact sort-key tuples, drop immediately after page slice
        sort_keys = tuple(k for k, _d in query.sort)
        need_mtime = filter_needs_mtime or ("mtime" in sort_keys) or (id_field == "mtime")
        entries: List[Tuple[Any, ...]] = []
        for idx in range(total_rows):
            if cancel_event is not None and (idx & (_SCAN_CHUNK_SIZE - 1)) == 0:
                if cancel_event.is_set() or self._disposed:
                    return None
            rid = idx + 1
            ov = overrides.get(rid) if has_overrides else None
            if ov is not None:
                if needle:
                    hay = " ".join(str(ov.get(f, "")) for f in search_fields).lower()
                    if needle not in hay:
                        continue
                if has_filter and not evaluate_filter(query.filters, ov):
                    continue
                entries.append(
                    (idx, _sort_key_value(ov.get(id_field)), *(_sort_key_value(ov.get(k)) for k in sort_keys))
                )
                continue

            if needle and default_fields_only:
                if not self._matches_default_needle(
                    idx, needle, has_space, slot_always_hit, status_hit, slot_needs_name
                ):
                    continue
                rec = self._synthesize_row_from_snapshot(idx, overrides, include_mtime=need_mtime)
                if has_filter and not evaluate_filter(query.filters, rec):
                    continue
            else:
                rec = self._synthesize_row_from_snapshot(idx, overrides, include_mtime=need_mtime)
                if needle:
                    hay = " ".join(str(rec.get(f, "")) for f in search_fields).lower()
                    if needle not in hay:
                        continue
                if has_filter and not evaluate_filter(query.filters, rec):
                    continue

            entries.append(
                (idx, _sort_key_value(rec.get(id_field)), *(_sort_key_value(rec.get(k)) for k in sort_keys))
            )

        if cancel_event is not None and (cancel_event.is_set() or self._disposed):
            return None

        entries.sort(key=lambda e: e[1])
        for pos in range(len(sort_keys) - 1, -1, -1):
            if cancel_event is not None and (cancel_event.is_set() or self._disposed):
                return None
            direction = query.sort[pos][1]
            col_idx = pos + 2
            entries.sort(key=lambda e, p=col_idx: e[p], reverse=(direction == "desc"))

        if cancel_event is not None and (cancel_event.is_set() or self._disposed):
            return None

        total = len(entries)
        slice_end = min(total, end)
        page_rows = tuple(
            self._synthesize_row_from_snapshot(e[0], overrides, include_mtime=True)
            for e in entries[offset:slice_end]
        )
        del entries
        revs = {r[id_field]: int(revisions.get(r[id_field], 1)) for r in page_rows}
        next_c = _encode_cursor(slice_end, query.queryRevision) if slice_end < total else None
        prev_c = _encode_cursor(max(0, offset - query.pageSize), query.queryRevision) if offset > 0 else None
        return DataSourceResponse(
            requestId=query.requestId,
            queryRevision=query.queryRevision,
            records=page_rows,
            nextCursor=next_c,
            prevCursor=prev_c,
            totalCount=total,
            cursor=query.cursor,
            sourceId=self._sourceId,
            revisions=revs,
        )

    def _onAsyncResponseReady(self, requestId: int, response: DataSourceResponse):
        with self._stateLock:
            ev = self._cancelEvents.pop(requestId, None)
            self._asyncFutures.pop(requestId, None)
            cb_entry = self._asyncCallbacks.pop(requestId, None)
            is_cancelled = (requestId in self._cancelledIds) or (ev is not None and ev.is_set())
            self._cancelledIds.discard(requestId)
            disposed = self._disposed
            if disposed or cb_entry is None:
                return
            if is_cancelled:
                self.abortedScanCount += 1
                return
            cb, start_t = cb_entry
            self.completedFetchCount += 1
            self.lastEndToEndMs = (time.perf_counter() - start_t) * 1000.0
        cb(response)

    def _run_async_scan(
        self,
        query: DataSourceQuery,
        overrides_snap: Mapping[Any, Dict[str, Any]],
        revisions_snap: Mapping[Any, int],
        cancel_event: threading.Event,
    ):
        req_id = query.requestId
        if cancel_event.is_set() or self._disposed:
            with self._stateLock:
                if self._cancelEvents.pop(req_id, None) is not None:
                    self._asyncFutures.pop(req_id, None)
                    self._asyncCallbacks.pop(req_id, None)
                    self._cancelledIds.discard(req_id)
                    self.abortedScanCount += 1
            return

        try:
            resp = self._build_response_from_snapshot(
                query,
                overrides_snap,
                revisions_snap,
                force_error=None,
                cancel_event=cancel_event,
            )
        except Exception as exc:
            resp = DataSourceResponse(
                requestId=req_id,
                queryRevision=query.queryRevision,
                cursor=query.cursor,
                sourceId=self._sourceId,
                error=f"Async query error: {exc}",
            )

        if resp is None or cancel_event.is_set() or self._disposed:
            with self._stateLock:
                if self._cancelEvents.pop(req_id, None) is not None:
                    self._asyncFutures.pop(req_id, None)
                    self._asyncCallbacks.pop(req_id, None)
                    self._cancelledIds.discard(req_id)
                    self.abortedScanCount += 1
            return

        with self._bridgeLock:
            bridge = self._asyncBridge
            if self._disposed or bridge is None or cancel_event.is_set():
                with self._stateLock:
                    if self._cancelEvents.pop(req_id, None) is not None:
                        self._asyncFutures.pop(req_id, None)
                        self._asyncCallbacks.pop(req_id, None)
                        self._cancelledIds.discard(req_id)
                        self.abortedScanCount += 1
                return
            try:
                bridge.responseReady.emit(req_id, resp)
            except RuntimeError:
                with self._stateLock:
                    if self._cancelEvents.pop(req_id, None) is not None:
                        self._asyncFutures.pop(req_id, None)
                        self._asyncCallbacks.pop(req_id, None)
                        self._cancelledIds.discard(req_id)
                        self.abortedScanCount += 1

    def _schedule_timer(self, delay_ms: int, fn: Callable[[], None]):
        if self._disposed:
            return
        timer = QTimer()
        timer.setSingleShot(True)

        def _on_timeout():
            if timer in self._timers:
                self._timers.remove(timer)
            timer.deleteLater()
            if not self._disposed:
                fn()

        timer.timeout.connect(_on_timeout)
        self._timers.append(timer)
        timer.start(delay_ms)

    def fetch(self, query: DataSourceQuery, callback: Callable[[DataSourceResponse], None]) -> None:
        if self._disposed:
            return
        t0 = time.perf_counter()
        self.requestCount += 1
        forced_err = self._failNextFetchError
        self._failNextFetchError = None

        if self._holdNextFetch:
            self._holdNextFetch = False
            self._pendingFetches[query.requestId] = (query, callback)
            self.lastMainThreadDispatchMs = (time.perf_counter() - t0) * 1000.0
            return

        delay = self._slowNextDelayMs
        self._slowNextDelayMs = None
        if delay is not None:
            self._pendingFetches[query.requestId] = (query, callback)

            def _deliver(rid=query.requestId, err=forced_err):
                # Do NOT discard from _pendingFetches if already dispatched manually
                entry = self._pendingFetches.pop(rid, None)
                if entry is None:
                    return
                q, cb = entry
                if rid in self._cancelledIds:
                    self._cancelledIds.discard(rid)
                    return
                resp = self._build_response(q, force_error=err)
                self.completedFetchCount += 1
                cb(resp)

            self._schedule_timer(delay, _deliver)
            self.lastMainThreadDispatchMs = (time.perf_counter() - t0) * 1000.0
            return

        use_async = (
            forced_err is None
            and self._asyncFilteredQueries
            and self._totalRows >= self._asyncScanThreshold
            and self._query_requires_scan(query)
        )
        if use_async:
            overrides_snap, revisions_snap = self._snapshot_state()
            cancel_event = threading.Event()
            with self._stateLock:
                if self._disposed:
                    return
                # Supersede and cancel any older in-flight async scans
                for old_id, old_ev in list(self._cancelEvents.items()):
                    if old_id != query.requestId and not old_ev.is_set():
                        old_ev.set()
                        self._cancelledIds.add(old_id)
                        self.cancelledCount += 1
                        old_fut = self._asyncFutures.get(old_id)
                        if old_fut is not None and not old_fut.done() and old_fut.cancel():
                            self._cancelEvents.pop(old_id, None)
                            self._asyncFutures.pop(old_id, None)
                            self._asyncCallbacks.pop(old_id, None)
                            self._cancelledIds.discard(old_id)
                            self.abortedScanCount += 1

                self._cancelEvents[query.requestId] = cancel_event
                self._asyncCallbacks[query.requestId] = (callback, t0)
                self.asyncFetchCount += 1
                executor = self._ensure_executor()
                fut = executor.submit(
                    self._run_async_scan,
                    query,
                    overrides_snap,
                    revisions_snap,
                    cancel_event,
                )
                self._asyncFutures[query.requestId] = fut
            self.lastMainThreadDispatchMs = (time.perf_counter() - t0) * 1000.0
            return

        resp = self._build_response(query, force_error=forced_err)
        self.completedFetchCount += 1
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.lastMainThreadDispatchMs = elapsed_ms
        self.lastEndToEndMs = elapsed_ms
        callback(resp)

    def cancel(self, requestId: int) -> bool:
        with self._stateLock:
            self._cancelledIds.add(requestId)
            found = False
            ev = self._cancelEvents.get(requestId)
            if ev is not None:
                ev.set()
                found = True
            fut = self._asyncFutures.get(requestId)
            if fut is not None and not fut.done():
                found = True
                if fut.cancel():
                    self._cancelEvents.pop(requestId, None)
                    self._asyncFutures.pop(requestId, None)
                    self._asyncCallbacks.pop(requestId, None)
                    self._cancelledIds.discard(requestId)
                    self.abortedScanCount += 1
            if requestId in self._pendingFetches:
                found = True
            if found:
                self.cancelledCount += 1
            return found

    # ------------------------------------------------------------------
    # Single & Batch Mutations with Idempotency & Optimistic Concurrency
    # ------------------------------------------------------------------
    def _apply_single(self, request: MutationRequest) -> MutationResult:
        with self._stateLock:
            current = self.getRecordById(request.rowId)
            if current is None:
                return MutationResult(
                    requestId=request.requestId,
                    rowId=request.rowId,
                    ok=False,
                    error=f"Record not found: {request.rowId!r}",
                )
            server_rev = int(self._revisions.get(request.rowId, 1))
            if int(request.expectedRevision) != server_rev:
                return MutationResult(
                    requestId=request.requestId,
                    rowId=request.rowId,
                    ok=False,
                    conflict=True,
                    serverRecord=dict(current),
                    serverRevision=server_rev,
                    error=f"Revision conflict: local v{request.expectedRevision}, remote v{server_rev}",
                )

            updated = dict(current)
            for k, v in request.changes.items():
                if k != self._idField:
                    updated[k] = v
            new_rev = server_rev + 1
            self._overrides[request.rowId] = updated
            self._revisions[request.rowId] = new_rev
            self.backendWriteCount += 1
            return MutationResult(
                requestId=request.requestId,
                rowId=request.rowId,
                ok=True,
                newRevision=new_rev,
                record=dict(updated),
            )

    def commitUpdate(self, request: MutationRequest, callback: Callable[[MutationResult], None]) -> None:
        callback(self._apply_single(request))

    def _execute_batch(
        self,
        idempotencyKey: str,
        requests: Sequence[MutationRequest],
        *,
        force_error: Optional[str] = None,
    ) -> Tuple[List[MutationResult], str]:
        self._inFlightKeys.discard(idempotencyKey)
        if force_error is not None:
            return [], force_error
        results: List[MutationResult] = []
        for req in requests:
            results.append(self._apply_single(req))
        # Cache idempotency outcome for retry/duplicate deduplication
        self._processedKeys[idempotencyKey] = ([r for r in results], "")
        return results, ""

    def commitBatch(
        self,
        requests: Sequence[MutationRequest],
        *,
        idempotencyKey: str,
        callback: Callable[[List[MutationResult], str, bool], None],
    ) -> None:
        """Commit a batch mutation guarded by ``idempotencyKey``.

        Callback signature: ``callback(results, error_message, deduplicated)``.
        """
        if self._disposed:
            return
        self.batchSubmitAttemptCount += 1
        key = str(idempotencyKey).strip() or uuid.uuid4().hex

        if key in self._processedKeys:
            self.duplicateRejectedCount += 1
            cached_results, cached_err = self._processedKeys[key]
            callback(list(cached_results), cached_err, True)
            return

        if key in self._inFlightKeys:
            self.duplicateRejectedCount += 1
            callback([], "", True)
            return

        forced_err = self._failNextBatchError
        self._failNextBatchError = None

        if self._holdNextBatch:
            self._holdNextBatch = False
            self._inFlightKeys.add(key)
            req_copy = list(requests)

            def _finish(res: List[MutationResult], err: str):
                callback(res, err, False)

            self._pendingBatches.append((key, req_copy, _finish))
            return

        self._inFlightKeys.add(key)
        results, err_msg = self._execute_batch(key, requests, force_error=forced_err)
        callback(results, err_msg, False)

    def dispose(self):
        """Stop all pending timers, cancel background scans, and release bridge/executor."""
        with self._stateLock:
            self._disposed = True
            for ev in self._cancelEvents.values():
                ev.set()
            for fut in self._asyncFutures.values():
                if not fut.done():
                    fut.cancel()
            self._cancelEvents.clear()
            self._asyncFutures.clear()
            self._asyncCallbacks.clear()
            self._cancelledIds.clear()
            executor = self._executor
            self._executor = None

        if executor is not None:
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except TypeError:
                executor.shutdown(wait=False)

        with self._bridgeLock:
            bridge = self._asyncBridge
            self._asyncBridge = None
        if bridge is not None:
            try:
                bridge.responseReady.disconnect(self._onAsyncResponseReady)
            except (RuntimeError, TypeError):
                pass
            try:
                bridge.deleteLater()
            except RuntimeError:
                pass

        for timer in list(self._timers):
            try:
                timer.stop()
                timer.deleteLater()
            except RuntimeError:
                pass
        self._timers.clear()
        self._pendingFetches.clear()
        self._pendingBatches.clear()
        self._inFlightKeys.clear()


# ---------------------------------------------------------------------------
# Workflow Controller: adds direct page jumps & bounded cache telemetry
# ---------------------------------------------------------------------------

class WorkflowPagedController(PagedDataSourceController):
    """Extends PagedDataSourceController with direct 1-based page jumps and
    peak resident page/row tracking for 100k-scale verification.
    """

    staleResponseIgnored = Signal(int)  # total ignored count

    def __init__(self, *args, epochGuard: Optional[RequestEpochGuard] = None, **kwargs):
        self._epochGuard = epochGuard if epochGuard is not None else RequestEpochGuard()
        self._requestTokens: Dict[int, RequestToken] = {}
        self._activeQueryToken: Optional[RequestToken] = None
        self._startingFetch = False
        super().__init__(*args, **kwargs)
        self.maxResidentPages = 0
        self.maxResidentRows = 0
        self.requestEpoch = 0
        self.pageLoaded.connect(self._updatePeakStats)

    def epochGuard(self) -> RequestEpochGuard:
        return self._epochGuard

    def _updatePeakStats(self, *_args):
        stats = self._model.pageCacheStats()
        resident_pages = int(stats["residentPages"])
        resident_rows = 0
        for cached_records, _revs, _nc, _pc, _tc in self._model._pageCache.values():
            resident_rows += len(cached_records)
        if resident_pages > self.maxResidentPages:
            self.maxResidentPages = resident_pages
        if resident_rows > self.maxResidentRows:
            self.maxResidentRows = resident_rows

    def _cancelActive(self):
        if not self._startingFetch:
            active_req = self._activeRequestId
            if active_req is not None:
                self._requestTokens.pop(active_req, None)
            if self._activeQueryToken is not None:
                self._epochGuard.cancel("query")
                self._activeQueryToken = None
        super()._cancelActive()

    def cancelActiveQuery(self) -> bool:
        """Cancel any active query request and invalidate its RequestEpochGuard token."""
        had_active = self._activeRequestId is not None or self._activeQueryToken is not None
        self._cancelActive()
        return had_active

    def _handleResponse(self, response: DataSourceResponse, expectedSourceId: str):
        token = self._requestTokens.pop(response.requestId, None)
        if token is not None:
            if not self._epochGuard.accept(token):
                self.ignoredResponseCount += 1
                if isQtValid(self) and not self._disposed:
                    self.staleResponseIgnored.emit(self.ignoredResponseCount)
                return
            if self._activeQueryToken == token:
                self._epochGuard.release(token)
                self._activeQueryToken = None
        elif self._activeRequestId is None or response.requestId != self._activeRequestId:
            self._epochGuard.accept(None)
            self.ignoredResponseCount += 1
            if isQtValid(self) and not self._disposed:
                self.staleResponseIgnored.emit(self.ignoredResponseCount)
            return

        before_ignored = self.ignoredResponseCount
        super()._handleResponse(response, expectedSourceId)
        if self.ignoredResponseCount > before_ignored and isQtValid(self) and not self._disposed:
            self.staleResponseIgnored.emit(self.ignoredResponseCount)

    def fetchCurrentPage(self, *, cursor: Optional[str] = None, bypassCache: bool = False):
        if self._disposed:
            return
        self._cancelActive()
        req_id_for_token = self._nextRequestId
        token = self._epochGuard.begin("query")
        self._activeQueryToken = token
        self.requestEpoch = token.epoch
        self._requestTokens[req_id_for_token] = token
        self._startingFetch = True
        try:
            super().fetchCurrentPage(cursor=cursor, bypassCache=bypassCache)
        finally:
            self._startingFetch = False
        # Cache hit or synchronous fetch error left no active request pending.
        if self._nextRequestId == req_id_for_token or (
            self._activeRequestId is None and self._activeQueryToken == token
        ):
            self._requestTokens.pop(req_id_for_token, None)
            if self._activeQueryToken == token:
                self._epochGuard.release(token)
                self._activeQueryToken = None

    def goToPage(self, page_number: int) -> bool:
        """Jump directly to a 1-based page number while keeping cross-page checks."""
        if self._disposed:
            return False
        total_pages = self.totalPages()
        if total_pages is not None and total_pages > 0:
            target = max(1, min(int(page_number), total_pages))
        else:
            target = max(1, int(page_number))

        target_idx = target - 1
        offset = target_idx * self._pageSize
        cursor = None if target_idx == 0 else _encode_cursor(offset, self._queryRevision)
        self._pageIndex = target_idx
        self._currentCursor = cursor
        self._cursorStack = [
            (None if i == 0 else _encode_cursor(i * self._pageSize, self._queryRevision))
            for i in range(target_idx)
        ]
        self.fetchCurrentPage(cursor=cursor)
        return True

    def currentPage(self) -> int:
        return self._pageIndex + 1

    def forceApplyRows(self, updates: Sequence[Tuple[Any, Dict[str, Any], int]]):
        """Update model, page cache, and view for committed or synced rows."""
        self._suppressCellEditSignal = True
        try:
            for row_id, changes, new_rev in updates:
                self._model.applyRowUpdate(row_id, changes, int(new_rev))
        finally:
            self._suppressCellEditSignal = False

    def peakMetrics(self) -> Dict[str, int]:
        return {
            "max_resident_pages": self.maxResidentPages,
            "max_resident_rows": self.maxResidentRows,
        }


# ---------------------------------------------------------------------------
# FilterBatchEditPage & FilterBatchEditWindow
# ---------------------------------------------------------------------------

class FilterBatchEditPage(QWidget):
    """Complete end-to-end M22 workflow widget:
    Filter -> Pagination -> Cross-page Selection -> Batch Edit -> Conflict Recovery.
    """

    languageChanged = Signal(str)
    workflowStatusChanged = Signal(str)
    batchEditCompleted = Signal(object)  # BatchEditWorkflowResult
    conflictStateChanged = Signal(bool)

    def __init__(
        self,
        source: Optional[Deterministic100kPagedDataSource] = None,
        *,
        totalRows: int = 100_000,
        pageSize: int = 100,
        maxCachedPages: int = 3,
        language: str = "zh_CN",
        autoFetch: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("m22FilterBatchEditPage")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._lang = language if language in _I18N else "zh_CN"
        self._pageSize = max(1, int(pageSize))
        self._maxCachedPages = max(1, int(maxCachedPages))
        self._disposed = False
        self._epochGuard = RequestEpochGuard()
        self._submissionLock = SubmissionLock()
        self._activeBatchToken: Optional[RequestToken] = None
        self._activeBatchScope: Optional[str] = None
        self._activeBatchLockKey: Optional[str] = None
        self._batchInFlight = False
        self._lastFailedAction: Optional[str] = None  # "query" | "batch"
        self._lastBatchKey: Optional[str] = None
        self._activeIdempotencyKey: Optional[str] = None
        self._lastBatchRequests: List[MutationRequest] = []
        self._lastBatchSnapshots: Dict[Any, Dict[str, Any]] = {}
        self._checkedSnapshots: Dict[Any, Tuple[int, Dict[str, Any]]] = {}
        self._activeConflicts: List[ConflictRecord] = []
        self._batchUndoStack: List[List[BatchUndoItem]] = []
        self._filterChips: List[Chip] = []
        self._activeInfoBars: List[InfoBar] = []
        self._shortcuts: List[QShortcut] = []
        self._lastStatusMessage = ""

        self._source = source if source is not None else Deterministic100kPagedDataSource(totalRows=totalRows)

        self._buildUi()
        self._installShortcuts()
        self._installKeyboardFilter()
        self._connectSignals()
        self._applyLanguage()
        self._applyStyle()
        designTokens.subscribe(self, self._applyStyle)

        # Safe zero-arg destroyed closure
        self.destroyed[()].connect(self._onDestroyed)

        if autoFetch:
            self.controller.fetchCurrentPage()
            self._syncPager()
            self._refreshTelemetryChips()

    # ------------------------------------------------------------------
    # I18N helpers
    # ------------------------------------------------------------------
    def _tr(self, key: str, **kwargs) -> str:
        table = _I18N.get(self._lang, _I18N["zh_CN"])
        text = table.get(key, _I18N["en_US"].get(key, key))
        return text.format(**kwargs) if kwargs else text

    def language(self) -> str:
        return self._lang

    def setLanguage(self, lang: str):
        if lang not in _I18N or lang == self._lang:
            return
        self._lang = lang
        self._applyLanguage()
        self.languageChanged.emit(self._lang)

    def toggleLanguage(self):
        self.setLanguage("en_US" if self._lang == "zh_CN" else "zh_CN")

    def _enumOptions(self, field_key: str) -> List[Tuple[str, str]]:
        keep = self._tr("keep_unchanged")
        if field_key == "status":
            return [("", keep)] + [(s, s) for s in _STATUSES]
        if field_key == "priority":
            return [("", keep)] + [(str(i), str(i)) for i in range(1, 6)]
        if field_key == "readonly":
            return [("", keep), ("true", "True"), ("false", "False")]
        return []

    def _syncEnumOptionLabels(self):
        for field_key in ("status", "priority", "readonly"):
            combo = self.batchForm.fieldWidget(field_key)
            if combo is None:
                continue
            prev_blocked = combo.blockSignals(True)
            try:
                for idx, (_value, label) in enumerate(self._enumOptions(field_key)):
                    if idx < combo.count() and combo.itemText(idx) != label:
                        combo.setItemText(idx, label)
            finally:
                combo.blockSignals(prev_blocked)

    def _syncFormFieldLabels(self):
        for field_key, tr_key in (
            ("status", "field_status"),
            ("owner", "field_owner"),
            ("priority", "field_priority"),
            ("readonly", "field_readonly"),
            ("notes", "field_notes"),
        ):
            fw = self.batchForm.fieldWidget(field_key)
            if fw is None:
                continue
            text = self._tr(tr_key)
            fw.setAccessibleName(text)
            row = fw.parentWidget()
            label = getattr(row, "_label", None)
            if isinstance(label, QLabel) and label.text() != text:
                label.setText(text)
                if hasattr(row, "updateGeometry"):
                    row.updateGeometry()
            spec = getattr(row, "spec", None)
            if spec is not None and spec.label != text:
                spec.label = text
        notes_w = self.batchForm.fieldWidget("notes")
        if notes_w is not None and hasattr(notes_w, "setPlaceholderText"):
            placeholder = self._tr("field_notes_ph")
            if notes_w.placeholderText() != placeholder:
                notes_w.setPlaceholderText(placeholder)

    def _formatTypeCell(self, value: Any, _record: Optional[Mapping[str, Any]] = None) -> str:
        return _display_type_label(value, self._lang)

    def _applyGridLanguage(self):
        if self._disposed or not isQtValid(self):
            return
        model = self.grid.sourceModel()
        columns = self.grid.columns() if isQtValid(self.grid) else []
        titles = _I18N.get(self._lang, _I18N["zh_CN"])
        type_col_index = -1
        for idx, col in enumerate(columns):
            title_key = _GRID_COLUMN_TITLE_KEYS.get(col.key)
            if title_key is not None:
                title = titles.get(title_key, col.title)
                if col.title != title:
                    col.title = title
            if col.key == "type_label":
                type_col_index = idx
                col.formatter = self._formatTypeCell
        if model is None or not columns:
            return
        model.headerDataChanged.emit(Qt.Horizontal, 0, max(0, model.columnCount() - 1))
        if type_col_index >= 0 and model.rowCount() > 0:
            offset = model.columnOffset() if hasattr(model, "columnOffset") else 0
            model_col = type_col_index + offset
            model.dataChanged.emit(
                model.index(0, model_col),
                model.index(model.rowCount() - 1, model_col),
                [Qt.DisplayRole, Qt.ToolTipRole],
            )

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _buildUi(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)
        self._responsiveLayouts: List[FlowLayout] = []
        self._splitterInitialApplied = False
        self._escapeTargets: Set[QWidget] = set()

        # Header row: wrapping title + telemetry chips, language button pinned top-right
        header = QHBoxLayout()
        header.setSpacing(8)
        header.setContentsMargins(0, 0, 0, 0)
        self._headerFlow = _ResponsiveFlowLayout(hSpacing=8, vSpacing=6, margins=(0, 0, 0, 0))
        self.titleLabel = StrongBodyLabel("", self)
        self.titleLabel.setObjectName("m22TitleLabel")
        self.selectedChip = Chip("", self, closable=False, checkable=False)
        self.selectedChip.setObjectName("m22SelectedChip")
        self.cacheChip = Chip("", self, closable=False, checkable=False)
        self.cacheChip.setObjectName("m22CacheChip")
        self.writesChip = Chip("", self, closable=False, checkable=False)
        self.writesChip.setObjectName("m22WritesChip")
        self._headerFlow.addWidget(self.titleLabel)
        self._headerFlow.addWidget(self.selectedChip)
        self._headerFlow.addWidget(self.cacheChip)
        self._headerFlow.addWidget(self.writesChip)
        self._responsiveLayouts.append(self._headerFlow)
        header.addLayout(self._headerFlow, 1)

        self.langButton = PushButton("", self)
        self.langButton.setObjectName("m22LangButton")
        self.langButton.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.langButton.clicked.connect(self.toggleLanguage)
        header.addWidget(self.langButton, 0, Qt.AlignTop | Qt.AlignRight)
        root.addLayout(header)

        # Filter bar (wrapping responsive FlowLayout)
        self.filterFrame = QFrame(self)
        self.filterFrame.setObjectName("m22FilterFrame")
        fl = _ResponsiveFlowLayout(self.filterFrame, hSpacing=8, vSpacing=6, margins=(8, 6, 8, 6))
        self._filterFlow = fl
        self._responsiveLayouts.append(fl)

        self.searchEdit = SearchLineEdit(self.filterFrame)
        self.searchEdit.setObjectName("m22SearchEdit")
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.setMinimumWidth(170)
        fl.addWidget(self.searchEdit)

        self.statusFilter = MultiSelectionComboBox(self.filterFrame)
        self.statusFilter.setObjectName("m22StatusFilter")
        self.statusFilter.addItems(_STATUSES)
        self.statusFilter.setMinimumWidth(135)
        fl.addWidget(self.statusFilter)

        self.sizeWidget = QWidget(self.filterFrame)
        self.sizeWidget.setObjectName("m22SizeWidget")
        size_wrap = QVBoxLayout(self.sizeWidget)
        size_wrap.setContentsMargins(0, 0, 0, 0)
        size_wrap.setSpacing(2)
        self.sizeLabel = CaptionLabel("", self.sizeWidget)
        self.sizeSlider = RangeSlider(Qt.Horizontal, self.sizeWidget)
        self.sizeSlider.setObjectName("m22SizeSlider")
        self.sizeSlider.setRange(0, MAX_SYNTHETIC_SIZE_KB)
        self.sizeSlider.setValues(0, MAX_SYNTHETIC_SIZE_KB)
        self.sizeSlider.setMinimumWidth(140)
        self.sizeSlider.setFocusPolicy(Qt.StrongFocus)
        size_wrap.addWidget(self.sizeLabel)
        size_wrap.addWidget(self.sizeSlider)
        self.sizeWidget.setMinimumWidth(140)
        fl.addWidget(self.sizeWidget)

        self.applyFilterBtn = PrimaryPushButton("", self.filterFrame, FIF.FILTER)
        self.applyFilterBtn.setObjectName("m22ApplyFilterBtn")
        self.applyFilterBtn.clicked.connect(self.applyFilters)
        fl.addWidget(self.applyFilterBtn)

        self.resetFilterBtn = PushButton("", self.filterFrame, FIF.SYNC)
        self.resetFilterBtn.setObjectName("m22ResetFilterBtn")
        self.resetFilterBtn.clicked.connect(self.resetFilters)
        fl.addWidget(self.resetFilterBtn)
        root.addWidget(self.filterFrame)

        # Active filter chips row
        self.chipsBar = _ResponsiveFlowLayout(hSpacing=6, vSpacing=4, margins=(0, 0, 0, 0))
        self.chipsContainer = QWidget(self)
        self.chipsContainer.setLayout(self.chipsBar)
        self.chipsContainer.setVisible(False)
        self._responsiveLayouts.append(self.chipsBar)
        root.addWidget(self.chipsContainer)

        # Fault injection toolbar (wrapping responsive FlowLayout)
        self.faultFrame = QFrame(self)
        self.faultFrame.setObjectName("m22FaultFrame")
        ft = _ResponsiveFlowLayout(self.faultFrame, hSpacing=6, vSpacing=6, margins=(8, 6, 8, 6))
        self._faultFlow = ft
        self._responsiveLayouts.append(ft)
        self.faultLabel = CaptionLabel("", self.faultFrame)
        self.faultLabel.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        ft.addWidget(self.faultLabel)

        self.faultSlowBtn = PushButton("", self.faultFrame)
        self.faultSlowBtn.setObjectName("m22FaultSlowBtn")
        self.faultSlowBtn.clicked.connect(self._onUiFaultSlow)
        self.faultErrorBtn = PushButton("", self.faultFrame)
        self.faultErrorBtn.setObjectName("m22FaultErrorBtn")
        self.faultErrorBtn.clicked.connect(self._onUiFaultError)
        self.faultSaveErrBtn = PushButton("", self.faultFrame)
        self.faultSaveErrBtn.setObjectName("m22FaultSaveErrBtn")
        self.faultSaveErrBtn.clicked.connect(self._onUiFaultSaveError)
        self.faultEmptyBtn = PushButton("", self.faultFrame)
        self.faultEmptyBtn.setObjectName("m22FaultEmptyBtn")
        self.faultEmptyBtn.clicked.connect(self._onUiFaultEmpty)
        self.faultConflictBtn = PushButton("", self.faultFrame)
        self.faultConflictBtn.setObjectName("m22FaultConflictBtn")
        self.faultConflictBtn.clicked.connect(self._onUiFaultConflict)
        self.faultDupBtn = PushButton("", self.faultFrame)
        self.faultDupBtn.setObjectName("m22FaultDupBtn")
        self.faultDupBtn.clicked.connect(self._onUiFaultDuplicate)
        for b in (
            self.faultSlowBtn,
            self.faultErrorBtn,
            self.faultSaveErrBtn,
            self.faultEmptyBtn,
            self.faultConflictBtn,
            self.faultDupBtn,
        ):
            ft.addWidget(b)
        root.addWidget(self.faultFrame)

        # Recoverable Error Banner (preserves usable grid rows & draft)
        self.errorBanner = QFrame(self)
        self.errorBanner.setObjectName("m22ErrorBanner")
        eb = QHBoxLayout(self.errorBanner)
        eb.setContentsMargins(10, 6, 10, 6)
        eb.setSpacing(8)
        self.errorBannerLabel = BodyLabel("", self.errorBanner)
        self.errorBannerLabel.setObjectName("m22ErrorBannerLabel")
        self.errorBannerLabel.setWordWrap(True)
        eb.addWidget(self.errorBannerLabel, 1)
        self.retryButton = PrimaryPushButton("", self.errorBanner)
        self.retryButton.setObjectName("m22RetryButton")
        self.retryButton.clicked.connect(self.retryLastFailed)
        eb.addWidget(self.retryButton)
        self.errorBanner.setVisible(False)
        root.addWidget(self.errorBanner)

        # Main workspace splitter: Grid (left) + Batch Edit / Conflict panel (right)
        self.splitter = DragOnlySplitter(Qt.Horizontal, self)
        self.splitter.setHandleWidth(6)
        self.splitter.setChildrenCollapsible(False)

        self.gridPane = QWidget(self.splitter)
        self.gridPane.setMinimumWidth(420)
        gl = QVBoxLayout(self.gridPane)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(6)

        self.grid = FluentDataGrid(
            columns=workflow_columns(self._lang),
            records=[],
            checkable=True,
            editable=True,
            idField="id",
            showToolbar=False,
            showFooter=True,
            parent=self.gridPane,
        )
        self.grid.setObjectName("m22DataGrid")
        self.grid.view().setFocusPolicy(Qt.StrongFocus)
        self.grid.view().setTabKeyNavigation(False)
        gl.addWidget(self.grid, 1)

        self.controller = WorkflowPagedController(
            self.grid,
            self._source,
            columns=workflow_columns(self._lang),
            pageSize=self._pageSize,
            maxCachedPages=self._maxCachedPages,
            checkable=True,
            editable=True,
            epochGuard=self._epochGuard,
            parent=self,
        )

        # Pagination bar reusing Pager (responsive FlowLayout inside grid_pane)
        pager_container = QWidget(self.gridPane)
        pager_container.setObjectName("m22PagerContainer")
        pager_row = _ResponsiveFlowLayout(pager_container, hSpacing=8, vSpacing=4, margins=(0, 0, 0, 0))
        self._pagerFlow = pager_row
        self._responsiveLayouts.append(pager_row)
        self.pager = Pager(
            pageCount=1,
            parent=pager_container,
            maxVisiblePages=7,
            showFirstLast=True,
            showJumpInput=True,
            showTotalText=True,
        )
        self.pager.setObjectName("m22Pager")
        self.pager.setPageSize(self._pageSize)
        pager_row.addWidget(self.pager)
        self.pageStatusLabel = CaptionLabel("", pager_container)
        self.pageStatusLabel.setObjectName("m22PageStatusLabel")
        self.pageStatusLabel.setWordWrap(True)
        pager_row.addWidget(self.pageStatusLabel)
        gl.addWidget(pager_container)

        self.splitter.addWidget(self.gridPane)

        # Right side: vertical QScrollArea holding Batch Edit form + Conflict Recovery panel
        self.rightPane = QWidget(self.splitter)
        self.rightPane.setMinimumWidth(290)
        outer_rl = QVBoxLayout(self.rightPane)
        outer_rl.setContentsMargins(6, 0, 0, 0)
        outer_rl.setSpacing(0)

        self.rightScrollArea = QScrollArea(self.rightPane)
        self.rightScrollArea.setObjectName("m22RightScrollArea")
        self.rightScrollArea.setWidgetResizable(True)
        self.rightScrollArea.setFrameShape(QFrame.NoFrame)
        self.rightScrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.rightScrollArea.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.rightScrollArea.setFocusPolicy(Qt.NoFocus)

        self._rightScrollContent = QWidget(self.rightScrollArea)
        self._rightScrollContent.setObjectName("m22RightScrollContent")
        rl = QVBoxLayout(self._rightScrollContent)
        rl.setContentsMargins(0, 0, 4, 0)
        rl.setSpacing(8)

        self.batchFrame = QFrame(self._rightScrollContent)
        self.batchFrame.setObjectName("m22BatchFrame")
        bl = QVBoxLayout(self.batchFrame)
        bl.setContentsMargins(10, 10, 10, 10)
        bl.setSpacing(8)

        self.batchTitleLabel = StrongBodyLabel("", self.batchFrame)
        self.batchHintLabel = CaptionLabel("", self.batchFrame)
        self.batchHintLabel.setWordWrap(True)
        bl.addWidget(self.batchTitleLabel)
        bl.addWidget(self.batchHintLabel)

        self.batchForm = FluentForm(
            [
                FormFieldSpec(
                    "status",
                    self._tr("field_status"),
                    FormFieldType.ENUM,
                    options=self._enumOptions("status"),
                    default="",
                ),
                FormFieldSpec(
                    "owner",
                    self._tr("field_owner"),
                    FormFieldType.TEXT,
                    default="",
                    placeholder="lidar-team / qa / ...",
                ),
                FormFieldSpec(
                    "priority",
                    self._tr("field_priority"),
                    FormFieldType.ENUM,
                    options=self._enumOptions("priority"),
                    default="",
                ),
                FormFieldSpec(
                    "readonly",
                    self._tr("field_readonly"),
                    FormFieldType.ENUM,
                    options=self._enumOptions("readonly"),
                    default="",
                ),
                FormFieldSpec(
                    "notes",
                    self._tr("field_notes"),
                    FormFieldType.TEXT,
                    default="",
                    placeholder=self._tr("field_notes_ph"),
                ),
            ],
            parent=self.batchFrame,
        )
        self.batchForm.setObjectName("m22BatchForm")
        bl.addWidget(self.batchForm)

        btn_row = _ResponsiveFlowLayout(hSpacing=6, vSpacing=6, margins=(0, 0, 0, 0))
        self._batchBtnFlow = btn_row
        self._responsiveLayouts.append(btn_row)
        self.submitBatchBtn = PrimaryPushButton("", self.batchFrame, FIF.SAVE)
        self.submitBatchBtn.setObjectName("m22SubmitBatchBtn")
        self.submitBatchBtn.clicked.connect(lambda: self.submitBatchEdit())
        self.undoBtn = PushButton("", self.batchFrame, FIF.CANCEL)
        self.undoBtn.setObjectName("m22UndoBtn")
        self.undoBtn.setEnabled(False)
        self.undoBtn.clicked.connect(self.undoLastBatch)
        self.clearSelBtn = PushButton("", self.batchFrame)
        self.clearSelBtn.setObjectName("m22ClearSelBtn")
        self.clearSelBtn.clicked.connect(self.clearCrossPageSelection)
        btn_row.addWidget(self.submitBatchBtn)
        btn_row.addWidget(self.undoBtn)
        btn_row.addWidget(self.clearSelBtn)
        bl.addLayout(btn_row)
        rl.addWidget(self.batchFrame)

        # Conflict recovery panel
        self.conflictFrame = QFrame(self._rightScrollContent)
        self.conflictFrame.setObjectName("m22ConflictFrame")
        cl = QVBoxLayout(self.conflictFrame)
        cl.setContentsMargins(10, 10, 10, 10)
        cl.setSpacing(6)

        self.conflictTitleLabel = StrongBodyLabel("", self.conflictFrame)
        self.conflictTitleLabel.setObjectName("m22ConflictTitleLabel")
        self.conflictDescLabel = CaptionLabel("", self.conflictFrame)
        self.conflictDescLabel.setWordWrap(True)
        cl.addWidget(self.conflictTitleLabel)
        cl.addWidget(self.conflictDescLabel)

        self.conflictTable = QTableWidget(0, 5, self.conflictFrame)
        self.conflictTable.setObjectName("m22ConflictTable")
        self.conflictTable.setEditTriggers(QTableWidget.NoEditTriggers)
        self.conflictTable.setSelectionBehavior(QTableWidget.SelectRows)
        self.conflictTable.verticalHeader().hide()
        self.conflictTable.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.conflictTable.setMinimumHeight(110)
        cl.addWidget(self.conflictTable)

        c_btns = _ResponsiveFlowLayout(hSpacing=6, vSpacing=6, margins=(0, 0, 0, 0))
        self._conflictBtnFlow = c_btns
        self._responsiveLayouts.append(c_btns)
        self.keepRemoteBtn = PushButton("", self.conflictFrame)
        self.keepRemoteBtn.setObjectName("m22KeepRemoteBtn")
        self.keepRemoteBtn.clicked.connect(self.resolveConflictsKeepRemote)
        self.forceOverwriteBtn = PrimaryPushButton("", self.conflictFrame)
        self.forceOverwriteBtn.setObjectName("m22ForceOverwriteBtn")
        self.forceOverwriteBtn.clicked.connect(self.resolveConflictsForceOverwrite)
        self.conflictUndoBtn = PushButton("", self.conflictFrame)
        self.conflictUndoBtn.setObjectName("m22ConflictUndoBtn")
        self.conflictUndoBtn.clicked.connect(self.undoLastBatch)
        c_btns.addWidget(self.keepRemoteBtn)
        c_btns.addWidget(self.forceOverwriteBtn)
        c_btns.addWidget(self.conflictUndoBtn)
        cl.addLayout(c_btns)

        self.conflictFrame.setVisible(False)
        rl.addWidget(self.conflictFrame)
        rl.addStretch(1)

        self.rightScrollArea.setWidget(self._rightScrollContent)
        outer_rl.addWidget(self.rightScrollArea)

        self.splitter.addWidget(self.rightPane)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        self.splitter.splitterMoved.connect(lambda _pos, _idx: self._reflowResponsiveLayouts())
        root.addWidget(self.splitter, 1)

        # Deterministic Tab order: header -> filter -> fault -> error -> grid -> pager -> batch -> conflict
        form_widgets = [
            self.batchForm.fieldWidget(k)
            for k in ("status", "owner", "priority", "readonly", "notes")
        ]
        order_chain = [
            self.langButton,
            self.searchEdit,
            self.statusFilter,
            self.sizeSlider,
            self.applyFilterBtn,
            self.resetFilterBtn,
            self.faultSlowBtn,
            self.faultErrorBtn,
            self.faultSaveErrBtn,
            self.faultEmptyBtn,
            self.faultConflictBtn,
            self.faultDupBtn,
            self.retryButton,
            self.grid.view(),
            self.pager,
            self.pager.jumpEdit,
            *form_widgets,
            self.submitBatchBtn,
            self.undoBtn,
            self.clearSelBtn,
            self.conflictTable,
            self.keepRemoteBtn,
            self.forceOverwriteBtn,
            self.conflictUndoBtn,
        ]
        prev = None
        for w in order_chain:
            if w is None:
                continue
            if prev is not None:
                QWidget.setTabOrder(prev, w)
            prev = w

    def _installShortcuts(self):
        bindings = [
            ("Ctrl+F", self.focusSearch),
            ("Ctrl+Shift+R", self.resetFilters),
            ("Alt+Left", self.prevPage),
            ("Alt+Right", self.nextPage),
            ("Ctrl+E", self.focusBatchForm),
            ("Ctrl+Return", lambda: self.submitBatchEdit()),
            ("Ctrl+Enter", lambda: self.submitBatchEdit()),
            ("Ctrl+Z", self.undoLastBatch),
            ("Alt+K", self.resolveConflictsKeepRemote),
            ("Alt+O", self.resolveConflictsForceOverwrite),
            ("Alt+T", self.retryLastFailed),
            ("Alt+L", self.toggleLanguage),
        ]
        for seq, handler in bindings:
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(handler)
            self._shortcuts.append(sc)

    def _installKeyboardFilter(self):
        targets: List[QWidget] = [
            self.grid.view(),
            self.searchEdit,
            self.statusFilter,
            self.sizeSlider,
            self.batchForm,
            self.conflictTable,
        ]
        for child in self.batchForm.findChildren(QWidget):
            targets.append(child)
        for key in ("status", "owner", "priority", "readonly", "notes"):
            fw = self.batchForm.fieldWidget(key)
            if fw is not None:
                targets.append(fw)
        for w in targets:
            if w is not None and w not in self._escapeTargets:
                w.installEventFilter(self)
                self._escapeTargets.add(w)

    def _isEscapeFocusTarget(self, obj) -> bool:
        if obj in (self.searchEdit, self.statusFilter, self.sizeSlider, self.batchForm, self.conflictTable):
            return True
        if isinstance(obj, QWidget) and (
            obj in self._escapeTargets and obj is not self.grid.view()
        ):
            return True
        return False

    def eventFilter(self, obj, event):
        if not self._disposed and event is not None and event.type() == QEvent.KeyPress:
            if obj is self.grid.view() and event.key() == Qt.Key_Space:
                self.toggleCurrentRowChecked()
                return True
            if obj is self.searchEdit and event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.applyFilters()
                return True
            if event.key() == Qt.Key_Escape and self._isEscapeFocusTarget(obj):
                self.grid.view().setFocus(Qt.ShortcutFocusReason)
                return True
        return super().eventFilter(obj, event)

    def _connectSignals(self):
        self.controller.pageLoaded.connect(self._onPageLoaded)
        self.controller.loadFailed.connect(self._onLoadFailed)
        self.controller.staleResponseIgnored.connect(self._onStaleIgnored)
        self.controller.model().crossPageCheckedChanged.connect(self._onCrossPageCheckedChanged)
        self.controller.selectionCleared.connect(self._onSelectionCleared)
        self.pager.currentPageChanged.connect(self._onPagerPageChanged)
        self.sizeSlider.valueChanged.connect(lambda lo, hi: self._updateSizeLabel(lo, hi))
        self.batchForm.valuesChanged.connect(self._onBatchDraftChanged)

    # ------------------------------------------------------------------
    # Language & Styling
    # ------------------------------------------------------------------
    def _updateSizeLabel(self, lo: int, hi: int):
        self.sizeLabel.setText(f"{self._tr('size_label')}: {lo}–{hi}")

    def _applyLanguage(self):
        if self._lang == "zh_CN":
            self.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
        else:
            self.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        self.titleLabel.setText(self._tr("page_title"))
        self.searchEdit.setPlaceholderText(self._tr("search_ph"))
        self.searchEdit.setAccessibleName(self._tr("search_a11y"))
        self.statusFilter.setPlaceholderText(self._tr("status_ph"))
        self.statusFilter.setAccessibleName(self._tr("status_a11y"))
        self._updateSizeLabel(*self.sizeSlider.values())
        self.sizeSlider.setAccessibleName(self._tr("size_a11y"))
        self.applyFilterBtn.setText(self._tr("apply_filters"))
        self.applyFilterBtn.setAccessibleName(self._tr("apply_filters_a11y"))
        self.resetFilterBtn.setText(self._tr("reset_filters"))
        self.resetFilterBtn.setAccessibleName(self._tr("reset_filters_a11y"))
        self.langButton.setText(self._tr("lang_toggle"))
        self.langButton.setAccessibleName(self._tr("lang_toggle_a11y"))
        self._syncPagerAccessibleNames()
        self.grid.view().setAccessibleName(self._tr("grid_a11y"))
        self._applyGridLanguage()

        self.batchTitleLabel.setText(self._tr("batch_title"))
        self.batchHintLabel.setText(self._tr("batch_hint"))
        self.batchForm.setAccessibleName(self._tr("form_a11y"))
        self._syncFormFieldLabels()
        self._syncEnumOptionLabels()
        self.submitBatchBtn.setText(self._tr("submit_batch"))
        self.submitBatchBtn.setAccessibleName(self._tr("submit_batch_a11y"))
        self.undoBtn.setText(self._tr("undo_btn"))
        self.undoBtn.setAccessibleName(self._tr("undo_a11y"))
        self.clearSelBtn.setText(self._tr("clear_sel_btn"))
        self.clearSelBtn.setAccessibleName(self._tr("clear_sel_a11y"))

        self.conflictTitleLabel.setText(self._tr("conflict_title"))
        self.conflictDescLabel.setText(self._tr("conflict_desc"))
        self.conflictTable.setAccessibleName(self._tr("conflict_table_a11y"))
        self.conflictTable.setHorizontalHeaderLabels(
            [
                self._tr("col_id"),
                self._tr("col_name"),
                self._tr("col_local"),
                self._tr("col_remote"),
                self._tr("col_revs"),
            ]
        )
        self.keepRemoteBtn.setText(self._tr("keep_remote"))
        self.keepRemoteBtn.setAccessibleName(self._tr("keep_remote_a11y"))
        self.forceOverwriteBtn.setText(self._tr("force_overwrite"))
        self.forceOverwriteBtn.setAccessibleName(self._tr("force_overwrite_a11y"))
        self.conflictUndoBtn.setText(self._tr("conflict_undo"))
        self.conflictUndoBtn.setAccessibleName(self._tr("undo_a11y"))
        self.retryButton.setText(self._tr("retry_btn"))
        self.retryButton.setAccessibleName(self._tr("retry_a11y"))

        self.faultLabel.setText(self._tr("fault_title") + ":")
        self.faultSlowBtn.setText(self._tr("fault_slow"))
        self.faultSlowBtn.setAccessibleName(self._tr("fault_a11y_slow"))
        self.faultErrorBtn.setText(self._tr("fault_error"))
        self.faultErrorBtn.setAccessibleName(self._tr("fault_a11y_error"))
        self.faultSaveErrBtn.setText(self._tr("fault_save_err"))
        self.faultSaveErrBtn.setAccessibleName(self._tr("fault_a11y_save_err"))
        self.faultEmptyBtn.setText(self._tr("fault_empty"))
        self.faultEmptyBtn.setAccessibleName(self._tr("fault_a11y_empty"))
        self.faultConflictBtn.setText(self._tr("fault_conflict"))
        self.faultConflictBtn.setAccessibleName(self._tr("fault_a11y_conflict"))
        self.faultDupBtn.setText(self._tr("fault_dup"))
        self.faultDupBtn.setAccessibleName(self._tr("fault_a11y_dup"))

        self.grid.stateView().configureState(
            ViewState.EMPTY,
            title=self._tr("empty_title"),
            description=self._tr("empty_desc"),
            icon=FIF.SEARCH,
            primaryText=self._tr("reset_filters"),
            primaryCallback=self.resetFilters,
        )
        self._refreshTelemetryChips()
        self._applyResponsiveSplitterAndPager(force_splitter=self.splitter.width() > 0)
        self._reflowResponsiveLayouts()

    def _applyStyle(self, *_args):
        if self._disposed or not isQtValid(self):
            return
        hc = is_high_contrast(self)
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        fg_sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        border_tok = SemanticColor.BORDER_STRONG if hc else SemanticColor.BORDER_SUBTLE
        border = colorToQss(semanticColor(border_tok, widget=self))
        border_w = 2 if hc else 1
        err_fg = colorToQss(semanticColor(SemanticColor.ERROR, widget=self))
        err_bg = colorToQss(semanticColor(SemanticColor.ERROR_BG, widget=self))
        warn_fg = colorToQss(semanticColor(SemanticColor.WARNING, widget=self))
        warn_bg = colorToQss(semanticColor(SemanticColor.WARNING_BG, widget=self))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        text_on_accent = colorToQss(semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self))
        self.setStyleSheet(
            f"""
            QWidget#m22FilterBatchEditPage {{
                background-color: {bg};
                color: {fg};
            }}
            QFrame#m22FilterFrame, QFrame#m22FaultFrame, QFrame#m22BatchFrame {{
                background-color: {surface};
                border: {border_w}px solid {border};
                border-radius: 6px;
            }}
            QFrame#m22ErrorBanner {{
                background-color: {err_bg};
                border: {border_w}px solid {err_fg};
                border-radius: 6px;
            }}
            QLabel#m22ErrorBannerLabel {{
                color: {err_fg};
                background: transparent;
            }}
            QFrame#m22ConflictFrame {{
                background-color: {warn_bg};
                border: {border_w}px solid {warn_fg};
                border-radius: 6px;
            }}
            QLabel#m22ConflictTitleLabel {{
                color: {warn_fg};
                background: transparent;
            }}
            QScrollArea#m22RightScrollArea, QWidget#m22RightScrollContent {{
                background: transparent;
                border: none;
            }}
            QLabel#m22TitleLabel {{
                color: {fg};
                background: transparent;
            }}
            QLabel#m22PageStatusLabel {{
                color: {fg_sec};
                background: transparent;
            }}
            QTableWidget#m22ConflictTable {{
                background-color: {surface};
                color: {fg};
                border: {border_w}px solid {border};
                gridline-color: {border};
                selection-background-color: {accent};
                selection-color: {text_on_accent};
            }}
            """
        )

    # ------------------------------------------------------------------
    # Responsive Layout Helpers
    # ------------------------------------------------------------------
    def _preferredRightPaneWidth(self) -> int:
        action_w = max(
            self.submitBatchBtn.sizeHint().width(),
            self.forceOverwriteBtn.sizeHint().width(),
            self.keepRemoteBtn.sizeHint().width(),
        )
        # Account for right pane left margin (6), frame margins (20), scroll padding (4), scrollbar (~18)
        needed = action_w + 54
        return max(310, min(420, needed))

    def _syncPagerAccessibleNames(self):
        if self._disposed or not isQtValid(self) or not isQtValid(self.pager):
            return
        self.pager.setAccessibleName(self._tr("pager_a11y"))
        if hasattr(self.pager, "jumpEdit") and self.pager.jumpEdit is not None:
            self.pager.jumpEdit.setAccessibleName(self._tr("pager_jump_a11y"))

    def _applyResponsiveSplitterAndPager(self, *, force_splitter: bool = False):
        if self._disposed or not isQtValid(self):
            return
        splitter_laid_out = self.splitter.width() > 0
        avail = self.splitter.width() if splitter_laid_out else max(960, self.width()) - 24
        handle_w = self.splitter.handleWidth()
        preferred_right = self._preferredRightPaneWidth()
        right_w = min(preferred_right, max(290, avail - handle_w - 420))
        if self.width() >= 1180:
            right_w = max(right_w, min(420, int(avail * 0.34)))
        left_w = max(420, avail - handle_w - right_w)

        if (force_splitter or not self._splitterInitialApplied) and avail > handle_w + 200:
            self.splitter.setSizes([left_w, right_w])
            if splitter_laid_out:
                self._splitterInitialApplied = True

        sizes = self.splitter.sizes()
        if splitter_laid_out and len(sizes) == 2 and sum(sizes) > 0:
            grid_w = sizes[0]
        else:
            grid_w = left_w

        # Keep Pager completely inside grid_pane without clipping at compact widths
        show_total = grid_w >= 540
        max_vis = 7 if grid_w >= 620 else 5
        if self.pager._showTotalText != show_total:
            self.pager.setShowTotalText(show_total)
        if self.pager._maxVisiblePages != max_vis:
            self.pager.setMaxVisiblePages(max_vis)
        if self.pager.layout() is not None:
            self.pager.layout().activate()
            if self.pager.layout().minimumSize().width() > max(0, grid_w - 4):
                if self.pager._showTotalText:
                    self.pager.setShowTotalText(False)
                    self.pager.layout().activate()
                if (
                    self.pager._maxVisiblePages > 5
                    and self.pager.layout().minimumSize().width() > max(0, grid_w - 4)
                ):
                    self.pager.setMaxVisiblePages(5)
                    self.pager.layout().activate()
        self._syncPagerAccessibleNames()

    def _reflowResponsiveLayouts(self):
        if self._disposed or not isQtValid(self):
            return
        for fl in self._responsiveLayouts:
            fl.invalidate()
            fl.activate()
        if isQtValid(self._rightScrollContent) and self._rightScrollContent.layout() is not None:
            self._rightScrollContent.layout().invalidate()
            self._rightScrollContent.layout().activate()
            self._rightScrollContent.updateGeometry()
        if self.layout() is not None:
            self.layout().invalidate()
            self.layout().activate()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._disposed and isQtValid(self):
            self._applyResponsiveSplitterAndPager(force_splitter=not self._splitterInitialApplied)
            self._reflowResponsiveLayouts()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._disposed and isQtValid(self):
            self._applyResponsiveSplitterAndPager(force_splitter=self.splitter.width() > 0)
            self._reflowResponsiveLayouts()

    # ------------------------------------------------------------------
    # Notifications (zero dangling timers: duration=-1)
    # ------------------------------------------------------------------
    def _clearInfoBars(self):
        for bar in list(self._activeInfoBars):
            if isQtValid(bar):
                try:
                    bar.close()
                    bar.deleteLater()
                except RuntimeError:
                    pass
        self._activeInfoBars.clear()

    def _notify(self, message: str, level: str = "info"):
        self._lastStatusMessage = message
        self.pageStatusLabel.setText(message)
        self.workflowStatusChanged.emit(message)
        if not self.isVisible():
            return
        self._clearInfoBars()
        fn = {
            "success": InfoBar.success,
            "warning": InfoBar.warning,
            "error": InfoBar.error,
        }.get(level, InfoBar.info)
        bar = fn(
            title="",
            content=message,
            orient=Qt.Horizontal,
            isClosable=True,
            duration=-1,
            position=InfoBarPosition.TOP_RIGHT,
            parent=self,
        )
        self._activeInfoBars.append(bar)

    def lastStatusMessage(self) -> str:
        return self._lastStatusMessage

    # ------------------------------------------------------------------
    # Keyboard Focus Helpers
    # ------------------------------------------------------------------
    def focusSearch(self):
        self.searchEdit.setFocus(Qt.ShortcutFocusReason)
        self.searchEdit.selectAll()

    def focusBatchForm(self):
        target = self.batchForm.fieldWidget("owner") or self.batchForm.fieldWidget("status")
        if target is not None:
            target.setFocus(Qt.ShortcutFocusReason)

    def toggleCurrentRowChecked(self) -> bool:
        rid = self.grid.currentRowId()
        if rid is None:
            if self.grid.filteredRecordCount() > 0:
                self.grid.view().selectRow(0)
                rid = self.grid.rowIdFromProxyRow(0)
            if rid is None:
                return False
        checked = set(self.controller.model().crossPageCheckedIds())
        target_state = rid not in checked
        return self.controller.model().setRowChecked(rid, target_state)

    # ------------------------------------------------------------------
    # Filtering & Active Filter Chips
    # ------------------------------------------------------------------
    def _buildFilterGroup(self) -> Optional[FilterGroup]:
        conditions = []
        selected_statuses = self.statusFilter.selectedTexts()
        if selected_statuses:
            if len(selected_statuses) == 1:
                conditions.append(FilterCondition("status", FilterOperator.EQ, selected_statuses[0]))
            else:
                conditions.append(
                    FilterGroup(
                        "OR",
                        tuple(FilterCondition("status", FilterOperator.EQ, s) for s in selected_statuses),
                    )
                )
        lo, hi = self.sizeSlider.values()
        if lo > 0:
            conditions.append(FilterCondition("size_kb", FilterOperator.GTE, float(lo)))
        if hi < MAX_SYNTHETIC_SIZE_KB:
            conditions.append(FilterCondition("size_kb", FilterOperator.LTE, float(hi)))
        if not conditions:
            return None
        return FilterGroup("AND", tuple(conditions))

    def _rebuildFilterChips(self):
        for chip in list(self._filterChips):
            self.chipsBar.removeWidget(chip)
            chip.deleteLater()
        self._filterChips.clear()

        def _add_chip(label: str, on_close: Callable[[], None]):
            c = Chip(label, self.chipsContainer, closable=True, checkable=False)
            c.closed.connect(on_close)
            self.chipsBar.addWidget(c)
            self._filterChips.append(c)

        kw = self.searchEdit.text().strip()
        if kw:
            _add_chip(f"Q: {kw}", self._clearSearchChip)
        for st in self.statusFilter.selectedTexts():
            _add_chip(f"status: {st}", lambda s=st: self._removeStatusChip(s))
        lo, hi = self.sizeSlider.values()
        if lo > 0 or hi < MAX_SYNTHETIC_SIZE_KB:
            _add_chip(f"size: {lo}–{hi}", self._clearSizeChip)

        self.chipsContainer.setVisible(bool(self._filterChips))

    def _clearSearchChip(self):
        self.searchEdit.clear()
        self.applyFilters()

    def _removeStatusChip(self, status: str):
        remaining = [s for s in self.statusFilter.selectedTexts() if s != status]
        self.statusFilter.setSelectedTexts(remaining)
        self.applyFilters()

    def _clearSizeChip(self):
        self.sizeSlider.setValues(0, MAX_SYNTHETIC_SIZE_KB)
        self.applyFilters()

    def applyFilters(self):
        self._lastFailedAction = None
        self.errorBanner.setVisible(False)
        kw = self.searchEdit.text().strip()
        fg = self._buildFilterGroup()
        self._rebuildFilterChips()
        self.controller.setSearchText(kw, fetch=False)
        self.controller.setFilters(fg, fetch=True)
        self._syncPager()
        self._refreshTelemetryChips()

    def resetFilters(self):
        self._lastFailedAction = None
        self.errorBanner.setVisible(False)
        self.searchEdit.clear()
        self.statusFilter.clearSelection()
        self.sizeSlider.setValues(0, MAX_SYNTHETIC_SIZE_KB)
        self._rebuildFilterChips()
        self.controller.resetQuery(fetch=True)
        self._syncPager()
        self._refreshTelemetryChips()
        self._notify(self._tr("status_ready"), "info")

    # ------------------------------------------------------------------
    # Pagination
    # ------------------------------------------------------------------
    def _syncPager(self):
        total = self.controller.totalCount()
        self.pager.blockSignals(True)
        try:
            self.pager.setPageSize(self._pageSize)
            if total is None:
                self.pager.setPageCount(0)
            else:
                self.pager.setTotalItems(total)
            if self.pager.pageCount() > 0:
                self.pager.setCurrentPage(self.controller.currentPage())
        finally:
            self.pager.blockSignals(False)
        self._syncPagerAccessibleNames()

    def _onPagerPageChanged(self, page_num: int):
        if page_num > 0 and page_num != self.controller.currentPage():
            self.goToPage(page_num)

    def goToPage(self, page_num: int) -> bool:
        ok = self.controller.goToPage(page_num)
        self._syncPager()
        self._refreshTelemetryChips()
        return ok

    def nextPage(self) -> bool:
        if self.controller.totalPages() and self.controller.currentPage() < self.controller.totalPages():
            return self.goToPage(self.controller.currentPage() + 1)
        return False

    def prevPage(self) -> bool:
        if self.controller.currentPage() > 1:
            return self.goToPage(self.controller.currentPage() - 1)
        return False

    # ------------------------------------------------------------------
    # Controller callbacks & selection snapshots
    # ------------------------------------------------------------------
    def _onPageLoaded(self, response: DataSourceResponse):
        if self._disposed:
            return
        if self._lastFailedAction == "query":
            self._lastFailedAction = None
            self.errorBanner.setVisible(False)
        self._syncPager()
        self._refreshTelemetryChips()
        if not response.records:
            self.grid.setState(ViewState.EMPTY)
            reset_btn = self.grid.stateView().statusPanel().primaryButton()
            if reset_btn is not None:
                reset_btn.setAccessibleName(self._tr("reset_filters_a11y"))
        else:
            self.grid.setState(ViewState.CONTENT)

    def _onLoadFailed(self, error_msg: str, _query: DataSourceQuery):
        if self._disposed:
            return
        self._lastFailedAction = "query"
        self.errorBannerLabel.setText(self._tr("err_banner_query", msg=error_msg))
        self.errorBanner.setVisible(True)
        self._notify(self._tr("err_banner_query", msg=error_msg), "error")

    def _onStaleIgnored(self, total_ignored: int):
        self._notify(self._tr("msg_slow_dropped", n=total_ignored), "info")

    def _onCrossPageCheckedChanged(self, checked_ids: List[Any]):
        id_set = set(checked_ids)
        # Drop unchecked snapshots
        for rid in list(self._checkedSnapshots.keys()):
            if rid not in id_set:
                self._checkedSnapshots.pop(rid, None)
        # Capture revision & row snapshot while row is resident on page/cache
        model = self.controller.model()
        for rid in id_set:
            if rid not in self._checkedSnapshots:
                rec = model.recordById(rid)
                if rec is not None:
                    self._checkedSnapshots[rid] = (model.rowRevision(rid), dict(rec))
        self._refreshTelemetryChips()

    def _onSelectionCleared(self, _removed: List[Any], _reason: str):
        self._checkedSnapshots.clear()
        self._refreshTelemetryChips()

    def clearCrossPageSelection(self):
        self.controller.model().clearCrossPageChecks("user_clear")
        self._checkedSnapshots.clear()
        self._refreshTelemetryChips()

    def _refreshTelemetryChips(self):
        n_sel = len(self.controller.model().crossPageCheckedIds())
        cache_stats = self.controller.model().pageCacheStats()
        chip_values = (
            (self.selectedChip, self._tr("selected_chip", n=n_sel)),
            (
                self.cacheChip,
                self._tr("cache_chip", cur=cache_stats["residentPages"], max=cache_stats["maxCachedPages"]),
            ),
            (self.writesChip, self._tr("writes_chip", n=self._source.backendWriteCount)),
        )
        changed = False
        for chip, text in chip_values:
            if chip.text() != text:
                chip.setText(text)
                chip.setAccessibleName(text)
                chip.setMinimumWidth(0)
                needed_w = chip.sizeHint().width() + 4
                chip.setMinimumWidth(needed_w)
                chip.updateGeometry()
                changed = True
            elif chip.accessibleName() != text:
                chip.setAccessibleName(text)
        self.undoBtn.setEnabled(bool(self._batchUndoStack))
        self.conflictUndoBtn.setEnabled(bool(self._batchUndoStack))
        if changed:
            self._headerFlow.invalidate()
            self._headerFlow.activate()

    # ------------------------------------------------------------------
    # Batch Edit Form & Submission
    # ------------------------------------------------------------------
    def epochGuard(self) -> RequestEpochGuard:
        return self._epochGuard

    def submissionLock(self) -> SubmissionLock:
        return self._submissionLock

    def _tryAcquireBatch(self, key: str) -> Optional[str]:
        """Acquire both the in-flight batch slot and ``key`` via SubmissionLock.

        Returns None on success, ``"in_flight"`` when another submission is active,
        or ``"duplicate"`` when ``key`` has already been committed.
        """
        if not self._submissionLock.acquire(_BATCH_INFLIGHT_KEY):
            return "in_flight"
        if not self._submissionLock.acquire(key):
            self._submissionLock.complete(_BATCH_INFLIGHT_KEY, succeeded=False)
            if self._submissionLock.isCommitted(key):
                return "duplicate"
            return "in_flight"
        return None

    def _releaseBatch(self, key: str, *, succeeded: bool) -> None:
        self._submissionLock.complete(key, succeeded=succeeded)
        self._submissionLock.complete(_BATCH_INFLIGHT_KEY, succeeded=False)

    def _clearActiveBatchTracking(self, token: Optional[RequestToken] = None) -> None:
        if token is None or self._activeBatchToken == token:
            self._activeBatchToken = None
            self._activeBatchScope = None
            self._activeBatchLockKey = None
            self._batchInFlight = False

    def cancelActiveBatch(self) -> bool:
        """Cancel an in-flight batch or undo submission and release its SubmissionLock."""
        token = self._activeBatchToken
        scope = self._activeBatchScope
        key = self._activeBatchLockKey
        had_active = token is not None or self._submissionLock.isInFlight(_BATCH_INFLIGHT_KEY)
        if scope is not None:
            self._epochGuard.cancel(scope)
        else:
            self._epochGuard.cancel("batch")
            self._epochGuard.cancel("undo")
        if key is not None:
            self._submissionLock.complete(key, succeeded=False)
        self._submissionLock.complete(_BATCH_INFLIGHT_KEY, succeeded=False)
        self._clearActiveBatchTracking(None)
        return had_active

    def _onBatchDraftChanged(self, _values: Dict[str, Any]):
        # New user edit generates a fresh idempotency key for the next submit
        self._activeIdempotencyKey = None

    def extractBatchChanges(self) -> Dict[str, Any]:
        vals = self.batchForm.values()
        changes: Dict[str, Any] = {}
        st = str(vals.get("status") or "").strip()
        if st:
            changes["status"] = st
        owner = str(vals.get("owner") or "").strip()
        if owner:
            changes["owner"] = owner
        prio = str(vals.get("priority") or "").strip()
        if prio:
            changes["priority"] = int(prio)
        ro = str(vals.get("readonly") or "").strip()
        if ro in ("true", "false"):
            changes["readonly"] = (ro == "true")
        notes = str(vals.get("notes") or "").strip()
        if notes:
            changes["notes"] = notes
        return changes

    def submitBatchEdit(
        self,
        *,
        idempotencyKey: Optional[str] = None,
        changesOverride: Optional[Mapping[str, Any]] = None,
    ) -> BatchEditWorkflowResult:
        if self._batchInFlight or self._submissionLock.isInFlight(_BATCH_INFLIGHT_KEY):
            self._submissionLock.acquire(_BATCH_INFLIGHT_KEY)
            self._source.duplicateRejectedCount += 1
            msg = self._tr("msg_dup_blocked")
            self._notify(msg, "warning")
            self._refreshTelemetryChips()
            res = BatchEditWorkflowResult(
                idempotencyKey=idempotencyKey or self._activeIdempotencyKey or "",
                inFlightBlocked=True,
            )
            self.batchEditCompleted.emit(res)
            return res

        checked_ids = self.controller.model().crossPageCheckedIds()
        if not checked_ids:
            msg = self._tr("msg_no_selection")
            self._notify(msg, "warning")
            res = BatchEditWorkflowResult(idempotencyKey="", error=msg)
            self.batchEditCompleted.emit(res)
            return res

        changes = dict(changesOverride) if changesOverride is not None else self.extractBatchChanges()
        if not changes:
            msg = self._tr("msg_no_changes")
            self._notify(msg, "warning")
            res = BatchEditWorkflowResult(idempotencyKey="", error=msg)
            self.batchEditCompleted.emit(res)
            return res

        key = idempotencyKey if idempotencyKey is not None else (self._activeIdempotencyKey or uuid.uuid4().hex)
        lock_err = self._tryAcquireBatch(key)
        if lock_err is not None:
            self._source.duplicateRejectedCount += 1
            msg = self._tr("msg_dup_blocked")
            self._notify(msg, "warning")
            self._refreshTelemetryChips()
            res = BatchEditWorkflowResult(
                idempotencyKey=key,
                deduplicated=(lock_err == "duplicate"),
                inFlightBlocked=(lock_err == "in_flight"),
            )
            self.batchEditCompleted.emit(res)
            return res

        self._activeIdempotencyKey = key
        self._lastBatchKey = key

        requests: List[MutationRequest] = []
        before_snaps: Dict[Any, Dict[str, Any]] = {}
        for idx, rid in enumerate(sorted(checked_ids, key=lambda x: str(x)), start=1):
            snap = self._checkedSnapshots.get(rid)
            if snap is not None:
                exp_rev, before_rec = snap[0], dict(snap[1])
            else:
                rec = self.controller.model().recordById(rid) or self._source.getRecordById(rid) or {}
                exp_rev = self.controller.model().rowRevision(rid)
                before_rec = dict(rec)
            before_snaps[rid] = before_rec
            requests.append(
                MutationRequest(
                    requestId=idx,
                    rowId=rid,
                    expectedRevision=exp_rev,
                    changes=dict(changes),
                )
            )

        self._lastBatchRequests = list(requests)
        self._lastBatchSnapshots = dict(before_snaps)
        token = self._epochGuard.begin("batch")
        self._activeBatchToken = token
        self._activeBatchScope = "batch"
        self._activeBatchLockKey = key
        self._batchInFlight = True
        captured: List[BatchEditWorkflowResult] = []

        def _on_batch_done(results: List[MutationResult], err_msg: str, deduplicated: bool):
            if not self._epochGuard.accept(token):
                self._notify(self._tr("msg_slow_dropped", n=self._epochGuard.staleDroppedCount), "info")
                return
            self._epochGuard.release(token)
            self._releaseBatch(key, succeeded=(not err_msg))
            self._clearActiveBatchTracking(token)
            outcome = self._processBatchOutcome(key, requests, before_snaps, results, err_msg, deduplicated)
            captured.append(outcome)

        try:
            self._source.commitBatch(requests, idempotencyKey=key, callback=_on_batch_done)
        except Exception:
            if self._activeBatchToken == token:
                self._epochGuard.release(token)
                self._releaseBatch(key, succeeded=False)
                self._clearActiveBatchTracking(token)
            raise

        if captured:
            return captured[0]
        return BatchEditWorkflowResult(idempotencyKey=key)

    def _processBatchOutcome(
        self,
        key: str,
        requests: Sequence[MutationRequest],
        before_snaps: Mapping[Any, Dict[str, Any]],
        results: Sequence[MutationResult],
        err_msg: str,
        deduplicated: bool,
    ) -> BatchEditWorkflowResult:
        outcome = BatchEditWorkflowResult(idempotencyKey=key, deduplicated=deduplicated, error=err_msg)
        if deduplicated:
            self._notify(self._tr("msg_dup_blocked"), "warning")
            self._refreshTelemetryChips()
            self.batchEditCompleted.emit(outcome)
            return outcome

        if err_msg:
            self._lastFailedAction = "batch"
            self.errorBannerLabel.setText(self._tr("err_banner_batch", msg=err_msg))
            self.errorBanner.setVisible(True)
            self._notify(self._tr("err_banner_batch", msg=err_msg), "error")
            self._refreshTelemetryChips()
            self.batchEditCompleted.emit(outcome)
            return outcome

        if self._lastFailedAction == "batch":
            self._lastFailedAction = None
            self.errorBanner.setVisible(False)

        req_by_id = {r.rowId: r for r in requests}
        undo_items: List[BatchUndoItem] = []
        row_updates: List[Tuple[Any, Dict[str, Any], int]] = []
        conflicts: List[ConflictRecord] = []

        for res in results:
            req = req_by_id.get(res.rowId)
            before = dict(before_snaps.get(res.rowId, {}))
            if res.ok and res.record is not None:
                new_rev = int(res.newRevision or (req.expectedRevision + 1 if req else 2))
                row_updates.append((res.rowId, dict(res.record), new_rev))
                self._checkedSnapshots[res.rowId] = (new_rev, dict(res.record))
                if req is not None:
                    undo_items.append(
                        BatchUndoItem(
                            rowId=res.rowId,
                            before={k: before.get(k) for k in req.changes.keys()},
                            after=dict(req.changes),
                            beforeRevision=req.expectedRevision,
                            afterRevision=new_rev,
                        )
                    )
                outcome.committed.append(res)
            elif res.conflict and req is not None:
                srv_rec = dict(res.serverRecord or {})
                srv_rev = int(res.serverRevision or req.expectedRevision)
                conflicts.append(
                    ConflictRecord(
                        rowId=res.rowId,
                        name=str(srv_rec.get("name") or before.get("name") or res.rowId),
                        localChanges=dict(req.changes),
                        remoteRecord=srv_rec,
                        expectedRevision=req.expectedRevision,
                        serverRevision=srv_rev,
                        beforeSnapshot=before,
                    )
                )
                outcome.conflicts.append(conflicts[-1])
            else:
                outcome.failed.append(res)

        if row_updates:
            self.controller.forceApplyRows(row_updates)
        if undo_items:
            self._batchUndoStack.append(undo_items)

        if conflicts:
            self._showConflicts(conflicts)
            self._notify(
                self._tr("msg_batch_conflict", ok=len(outcome.committed), cf=len(conflicts)),
                "warning",
            )
        else:
            self._clearConflicts()
            self._notify(self._tr("msg_batch_ok", n=len(outcome.committed)), "success")

        self._refreshTelemetryChips()
        self.batchEditCompleted.emit(outcome)
        return outcome

    def retryLastFailed(self):
        if self._lastFailedAction == "query":
            self.controller.retryLastQuery()
            return
        if self._lastFailedAction == "batch" and self._lastBatchRequests:
            key = self._lastBatchKey or uuid.uuid4().hex
            lock_err = self._tryAcquireBatch(key)
            if lock_err is not None:
                self._source.duplicateRejectedCount += 1
                self._notify(self._tr("msg_dup_blocked"), "warning")
                self._refreshTelemetryChips()
                return
            token = self._epochGuard.begin("batch")
            self._activeBatchToken = token
            self._activeBatchScope = "batch"
            self._activeBatchLockKey = key
            self._batchInFlight = True

            def _done(results, err_msg, dedup):
                if not self._epochGuard.accept(token):
                    self._notify(self._tr("msg_slow_dropped", n=self._epochGuard.staleDroppedCount), "info")
                    return
                self._epochGuard.release(token)
                self._releaseBatch(key, succeeded=(not err_msg))
                self._clearActiveBatchTracking(token)
                self._processBatchOutcome(key, self._lastBatchRequests, self._lastBatchSnapshots, results, err_msg, dedup)

            try:
                self._source.commitBatch(self._lastBatchRequests, idempotencyKey=key, callback=_done)
            except Exception:
                if self._activeBatchToken == token:
                    self._epochGuard.release(token)
                    self._releaseBatch(key, succeeded=False)
                    self._clearActiveBatchTracking(token)
                raise

    # ------------------------------------------------------------------
    # Conflict Recovery (Keep Remote / Force Overwrite / Undo)
    # ------------------------------------------------------------------
    def activeConflicts(self) -> List[ConflictRecord]:
        return list(self._activeConflicts)

    def _showConflicts(self, conflicts: List[ConflictRecord]):
        self._activeConflicts = list(conflicts)
        self.conflictTable.setRowCount(len(conflicts))
        for row_i, c in enumerate(conflicts):
            local_txt = ", ".join(f"{k}={v}" for k, v in c.localChanges.items())
            remote_txt = ", ".join(f"{k}={c.remoteRecord.get(k)}" for k in c.localChanges.keys())
            rev_txt = f"v{c.expectedRevision} / v{c.serverRevision}"
            self.conflictTable.setItem(row_i, 0, QTableWidgetItem(str(c.rowId)))
            self.conflictTable.setItem(row_i, 1, QTableWidgetItem(c.name))
            self.conflictTable.setItem(row_i, 2, QTableWidgetItem(local_txt))
            self.conflictTable.setItem(row_i, 3, QTableWidgetItem(remote_txt))
            self.conflictTable.setItem(row_i, 4, QTableWidgetItem(rev_txt))
        self.conflictFrame.setVisible(True)
        self._applyResponsiveSplitterAndPager(force_splitter=True)
        self._reflowResponsiveLayouts()
        self.conflictStateChanged.emit(True)

    def _clearConflicts(self):
        self._activeConflicts.clear()
        self.conflictTable.setRowCount(0)
        self.conflictFrame.setVisible(False)
        self._reflowResponsiveLayouts()
        self.conflictStateChanged.emit(False)

    def resolveConflictsKeepRemote(self) -> int:
        if not self._activeConflicts:
            return 0
        count = len(self._activeConflicts)
        updates: List[Tuple[Any, Dict[str, Any], int]] = []
        for c in self._activeConflicts:
            updates.append((c.rowId, dict(c.remoteRecord), int(c.serverRevision)))
            self._checkedSnapshots[c.rowId] = (int(c.serverRevision), dict(c.remoteRecord))
        self.controller.forceApplyRows(updates)
        self._clearConflicts()
        self._refreshTelemetryChips()
        self._notify(self._tr("msg_keep_remote", n=count), "info")
        return count

    def resolveConflictsForceOverwrite(self) -> BatchEditWorkflowResult:
        if not self._activeConflicts:
            return BatchEditWorkflowResult(idempotencyKey="", inFlightBlocked=False)
        key = f"force-{uuid.uuid4().hex}"
        lock_err = self._tryAcquireBatch(key)
        if lock_err is not None:
            self._source.duplicateRejectedCount += 1
            self._notify(self._tr("msg_dup_blocked"), "warning")
            return BatchEditWorkflowResult(
                idempotencyKey=key,
                deduplicated=(lock_err == "duplicate"),
                inFlightBlocked=(lock_err == "in_flight"),
            )
        conflicts = list(self._activeConflicts)
        requests: List[MutationRequest] = []
        before_snaps: Dict[Any, Dict[str, Any]] = {}
        for idx, c in enumerate(conflicts, start=1):
            before_snaps[c.rowId] = dict(c.remoteRecord)
            requests.append(
                MutationRequest(
                    requestId=idx,
                    rowId=c.rowId,
                    expectedRevision=int(c.serverRevision),
                    changes=dict(c.localChanges),
                )
            )
        token = self._epochGuard.begin("batch")
        self._activeBatchToken = token
        self._activeBatchScope = "batch"
        self._activeBatchLockKey = key
        self._batchInFlight = True
        captured: List[BatchEditWorkflowResult] = []

        def _done(results: List[MutationResult], err_msg: str, dedup: bool):
            if not self._epochGuard.accept(token):
                self._notify(self._tr("msg_slow_dropped", n=self._epochGuard.staleDroppedCount), "info")
                return
            self._epochGuard.release(token)
            self._releaseBatch(key, succeeded=(not err_msg))
            self._clearActiveBatchTracking(token)
            res = self._processBatchOutcome(key, requests, before_snaps, results, err_msg, dedup)
            if not res.conflicts and not res.error:
                self._notify(self._tr("msg_force_ok", n=len(res.committed)), "success")
            captured.append(res)

        try:
            self._source.commitBatch(requests, idempotencyKey=key, callback=_done)
        except Exception:
            if self._activeBatchToken == token:
                self._epochGuard.release(token)
                self._releaseBatch(key, succeeded=False)
                self._clearActiveBatchTracking(token)
            raise
        return captured[0] if captured else BatchEditWorkflowResult(idempotencyKey=key)

    def _advanceUndoChain(
        self,
        rowId: Any,
        prevBeforeRev: int,
        newRev: int,
        *,
        skip_batch: Optional[List[BatchUndoItem]] = None,
    ):
        for batch in self._batchUndoStack:
            if batch is skip_batch:
                continue
            for i, entry in enumerate(batch):
                if entry.rowId == rowId and entry.afterRevision == prevBeforeRev:
                    batch[i] = BatchUndoItem(
                        rowId=entry.rowId,
                        before=dict(entry.before),
                        after=dict(entry.after),
                        beforeRevision=entry.beforeRevision,
                        afterRevision=int(newRev),
                    )

    def undoLastBatch(self) -> int:
        if self._disposed:
            return 0
        if not self._batchUndoStack:
            self._notify(self._tr("msg_nothing_undo"), "info")
            return 0
        if self._batchInFlight:
            self._notify(self._tr("msg_dup_blocked"), "warning")
            return 0

        original_batch = self._batchUndoStack[-1]
        items = list(original_batch)
        requests: List[MutationRequest] = []
        item_by_id: Dict[Any, BatchUndoItem] = {}
        for idx, item in enumerate(items, start=1):
            item_by_id[item.rowId] = item
            requests.append(
                MutationRequest(
                    requestId=idx,
                    rowId=item.rowId,
                    expectedRevision=int(item.afterRevision),
                    changes=dict(item.before),
                )
            )

        key = f"undo-{uuid.uuid4().hex}"
        lock_err = self._tryAcquireBatch(key)
        if lock_err is not None:
            self._notify(self._tr("msg_dup_blocked"), "warning")
            return 0
        token = self._epochGuard.begin("undo")
        self._activeBatchToken = token
        self._activeBatchScope = "undo"
        self._activeBatchLockKey = key
        self._batchInFlight = True
        callback_ran = False
        restored = 0

        def _done(results: List[MutationResult], err_msg: str, _dedup: bool):
            nonlocal restored, callback_ran
            if not self._epochGuard.accept(token):
                return
            self._epochGuard.release(token)
            self._releaseBatch(key, succeeded=(not err_msg))
            self._clearActiveBatchTracking(token)
            callback_ran = True
            if self._disposed or not isQtValid(self):
                return

            if err_msg:
                self.errorBannerLabel.setText(self._tr("err_banner_batch", msg=err_msg))
                self.errorBanner.setVisible(True)
                self._notify(self._tr("err_banner_batch", msg=err_msg), "error")
                self._refreshTelemetryChips()
                return

            updates: List[Tuple[Any, Dict[str, Any], int]] = []
            succeeded_ids: Set[Any] = set()
            remaining_items: List[BatchUndoItem] = []
            new_conflicts: Dict[Any, ConflictRecord] = {}
            failed_count = 0
            seen_ids: Set[Any] = set()

            for r in results:
                seen_ids.add(r.rowId)
                item = item_by_id.get(r.rowId)
                if r.ok and r.record is not None:
                    new_rev = int(r.newRevision if r.newRevision is not None else (item.afterRevision + 1 if item else 1))
                    updates.append((r.rowId, dict(r.record), new_rev))
                    if r.rowId in self._checkedSnapshots:
                        self._checkedSnapshots[r.rowId] = (new_rev, dict(r.record))
                    succeeded_ids.add(r.rowId)
                    restored += 1
                    if item is not None:
                        self._advanceUndoChain(item.rowId, item.beforeRevision, new_rev, skip_batch=original_batch)
                elif r.conflict and item is not None:
                    srv_rec = dict(r.serverRecord or {})
                    srv_rev = int(r.serverRevision if r.serverRevision is not None else item.afterRevision)
                    snap = self._checkedSnapshots.get(r.rowId)
                    snap_rec = snap[1] if snap is not None else {}
                    new_conflicts[r.rowId] = ConflictRecord(
                        rowId=r.rowId,
                        name=str(srv_rec.get("name") or snap_rec.get("name") or r.rowId),
                        localChanges=dict(item.before),
                        remoteRecord=srv_rec,
                        expectedRevision=int(item.afterRevision),
                        serverRevision=srv_rev,
                        beforeSnapshot=dict(item.after),
                    )
                    remaining_items.append(item)
                else:
                    if item is not None:
                        remaining_items.append(item)
                    failed_count += 1

            for item in items:
                if item.rowId not in seen_ids:
                    remaining_items.append(item)
                    failed_count += 1

            if updates:
                self.controller.forceApplyRows(updates)

            # Update undo stack ONLY after commit finishes
            target_idx = -1
            for i in range(len(self._batchUndoStack) - 1, -1, -1):
                if self._batchUndoStack[i] is original_batch:
                    target_idx = i
                    break
            if target_idx >= 0:
                if not remaining_items:
                    self._batchUndoStack.pop(target_idx)
                else:
                    self._batchUndoStack[target_idx] = remaining_items

            # Preserve unrelated conflicts; only remove rowIds that succeeded
            merged_conflicts: List[ConflictRecord] = []
            replaced_ids: Set[Any] = set()
            for existing in self._activeConflicts:
                if existing.rowId in succeeded_ids:
                    continue
                if existing.rowId in new_conflicts:
                    merged_conflicts.append(new_conflicts[existing.rowId])
                    replaced_ids.add(existing.rowId)
                else:
                    merged_conflicts.append(existing)
            for rid, rec in new_conflicts.items():
                if rid not in replaced_ids:
                    merged_conflicts.append(rec)

            if merged_conflicts:
                self._showConflicts(merged_conflicts)
            else:
                self._clearConflicts()

            self._refreshTelemetryChips()
            if new_conflicts or failed_count:
                self._notify(
                    self._tr("msg_undo_conflict", ok=restored, cf=len(new_conflicts) + failed_count),
                    "warning",
                )
            else:
                self._notify(self._tr("msg_undo_ok", n=restored), "info")

        try:
            self._source.commitBatch(requests, idempotencyKey=key, callback=_done)
        except Exception:
            if self._activeBatchToken == token:
                self._epochGuard.release(token)
                self._releaseBatch(key, succeeded=False)
                self._clearActiveBatchTracking(token)
            raise
        if callback_ran:
            return restored
        return 0

    # ------------------------------------------------------------------
    # UI Fault-Injection Triggers
    # ------------------------------------------------------------------
    def _onUiFaultSlow(self):
        self._source.injectSlowNextFetch(220)
        self.controller.fetchCurrentPage(bypassCache=True)

    def _onUiFaultError(self):
        self._source.failNextFetch("Simulated 503 backend error")
        self.controller.fetchCurrentPage(bypassCache=True)

    def _onUiFaultSaveError(self):
        self._source.failNextBatchSubmit("Simulated batch save error")
        self.submitBatchEdit()

    def _onUiFaultEmpty(self):
        self.searchEdit.setText("__NO_MATCH_SENTINEL__")
        self.applyFilters()

    def _onUiFaultConflict(self):
        checked = self.controller.model().crossPageCheckedIds()
        if not checked:
            self._notify(self._tr("msg_no_selection"), "warning")
            return
        rid = checked[0]
        self._source.bumpRevision(rid, {"owner": "remote-bot", "notes": "edited remotely"})
        self._notify(f"Remote bumped revision of row {rid}.", "warning")

    def _onUiFaultDuplicate(self):
        if not self._lastBatchKey:
            self.submitBatchEdit()
        else:
            self.submitBatchEdit(idempotencyKey=self._lastBatchKey)

    # ------------------------------------------------------------------
    # Accessors & Lifecycle
    # ------------------------------------------------------------------
    def dataSource(self) -> Deterministic100kPagedDataSource:
        return self._source

    def hasPendingAsyncFetches(self) -> bool:
        return self._source.hasPendingAsyncFetches()

    def waitForPendingFetches(self, timeoutMs: int = 5000) -> bool:
        return self._source.waitForPendingFetches(timeoutMs=timeoutMs)

    def isBatchInFlight(self) -> bool:
        return self._batchInFlight or self._submissionLock.isInFlight(_BATCH_INFLIGHT_KEY)

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        self.cancelActiveBatch()
        self._clearInfoBars()
        for w in list(self._escapeTargets):
            try:
                if isQtValid(w):
                    w.removeEventFilter(self)
            except RuntimeError:
                pass
        self._escapeTargets.clear()
        self._source.dispose()
        self.controller.dispose()

    def _onDestroyed(self):
        self.dispose()

    def closeEvent(self, event):
        self.dispose()
        super().closeEvent(event)


class FilterBatchEditWindow(QMainWindow):
    """Standalone runnable window hosting FilterBatchEditPage."""

    def __init__(
        self,
        *,
        totalRows: int = 100_000,
        pageSize: int = 100,
        maxCachedPages: int = 3,
        language: str = "zh_CN",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("m22FilterBatchEditWindow")
        self.page = FilterBatchEditPage(
            totalRows=totalRows,
            pageSize=pageSize,
            maxCachedPages=maxCachedPages,
            language=language,
            parent=self,
        )
        self.setCentralWidget(self.page)
        self.setMinimumSize(960, 680)
        self.resize(1260, 800)
        self.page.languageChanged.connect(self._syncTitle)
        self._syncTitle(language)

    def _syncTitle(self, lang: str):
        self.setWindowTitle(_I18N.get(lang, _I18N["zh_CN"])["window_title"])

    def closeEvent(self, event):
        self.page.dispose()
        super().closeEvent(event)


# ---------------------------------------------------------------------------
# 100,000-Row Performance Measurement Helper
# ---------------------------------------------------------------------------

def measure_100k_performance(
    page_size: int = 100,
    max_cached_pages: int = 3,
) -> Dict[str, Any]:
    """Measure first-screen load, page-jump latency, and bounded cache footprint
    across a 100,000-row simulated dataset.
    """
    app = QApplication.instance()
    if app is None:
        raise RuntimeError("QApplication must exist before calling measure_100k_performance()")

    source = Deterministic100kPagedDataSource(totalRows=100_000)
    page = FilterBatchEditPage(
        source=source,
        totalRows=100_000,
        pageSize=page_size,
        maxCachedPages=max_cached_pages,
        autoFetch=False,
    )
    try:
        t0 = time.perf_counter()
        page.controller.fetchCurrentPage()
        page._syncPager()
        QApplication.processEvents()
        first_screen_ms = (time.perf_counter() - t0) * 1000.0

        jump_pages = [1, 2, 500, 1000, 1]
        t1 = time.perf_counter()
        for p in jump_pages:
            page.goToPage(p)
            sb = page.grid.view().verticalScrollBar()
            if sb is not None:
                sb.setValue(sb.maximum())
                sb.setValue(0)
            QApplication.processEvents()
        scroll_and_jump_ms = (time.perf_counter() - t1) * 1000.0

        peaks = page.controller.peakMetrics()
        return {
            "total_rows": source.totalRows,
            "page_size": int(page_size),
            "max_cached_pages": int(max_cached_pages),
            "pages_visited": jump_pages,
            "first_screen_ms": round(first_screen_ms, 3),
            "scroll_and_jump_ms": round(scroll_and_jump_ms, 3),
            "max_resident_pages": int(peaks["max_resident_pages"]),
            "max_resident_rows": int(peaks["max_resident_rows"]),
            "fetch_count": int(source.requestCount),
        }
    finally:
        page.dispose()
        page.close()
        page.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()


def measure_100k_filtered_search(
    queries: Sequence[str] = ("asset", "asset_01234", "no_match_999999", "folder", "asset_999"),
    page_size: int = 100,
    max_cached_pages: int = 3,
    timeout_ms: int = 10_000,
) -> Dict[str, Any]:
    """Measure main-thread initiation latency, end-to-end completion latency,
    event-loop heartbeat stall, and bounded cache footprint for async filtered
    queries over a 100,000-row dataset.
    """
    app = QApplication.instance()
    if app is None:
        raise RuntimeError("QApplication must exist before calling measure_100k_filtered_search()")

    source = Deterministic100kPagedDataSource(totalRows=100_000)
    page = FilterBatchEditPage(
        source=source,
        totalRows=100_000,
        pageSize=page_size,
        maxCachedPages=max_cached_pages,
        autoFetch=True,
    )
    QApplication.processEvents()

    per_query_init: Dict[str, float] = {}
    per_query_e2e: Dict[str, float] = {}
    total_counts: Dict[str, Optional[int]] = {}
    max_stall_ms = 0.0
    heartbeat_ticks = 0

    heartbeat = QTimer()
    heartbeat.setTimerType(Qt.PreciseTimer)
    heartbeat.setInterval(5)
    last_tick = [time.perf_counter()]

    def _on_tick():
        nonlocal max_stall_ms, heartbeat_ticks
        now = time.perf_counter()
        gap_ms = (now - last_tick[0]) * 1000.0
        last_tick[0] = now
        heartbeat_ticks += 1
        if gap_ms > max_stall_ms:
            max_stall_ms = gap_ms

    heartbeat.timeout.connect(_on_tick)

    try:
        for q in queries:
            last_tick[0] = time.perf_counter()
            heartbeat.start()

            t0 = time.perf_counter()
            page.searchEdit.setText(q)
            page.applyFilters()
            init_ms = (time.perf_counter() - t0) * 1000.0
            per_query_init[q] = round(init_ms, 3)

            gap_after_init = (time.perf_counter() - last_tick[0]) * 1000.0
            if gap_after_init > max_stall_ms:
                max_stall_ms = gap_after_init

            deadline = time.perf_counter() + (max(1, int(timeout_ms)) / 1000.0)
            while source.hasPendingAsyncFetches():
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
                QApplication.processEvents()
                if not source.hasPendingAsyncFetches():
                    break
                if time.perf_counter() >= deadline:
                    raise TimeoutError(f"Async 100k search timed out for query {q!r}")
                time.sleep(0)

            e2e_ms = (time.perf_counter() - t0) * 1000.0
            per_query_e2e[q] = round(e2e_ms, 3)
            total_counts[q] = page.controller.totalCount()
            heartbeat.stop()

        init_vals = list(per_query_init.values())
        e2e_vals = list(per_query_e2e.values())
        peaks = page.controller.peakMetrics()
        return {
            "total_rows": source.totalRows,
            "page_size": int(page_size),
            "max_cached_pages": int(max_cached_pages),
            "queries": list(queries),
            "main_thread_init_ms": per_query_init,
            "main_thread_init_median_ms": round(statistics.median(init_vals), 3) if init_vals else 0.0,
            "end_to_end_ms": per_query_e2e,
            "end_to_end_median_ms": round(statistics.median(e2e_vals), 3) if e2e_vals else 0.0,
            "max_event_loop_stall_ms": round(max_stall_ms, 3),
            "heartbeat_ticks": int(heartbeat_ticks),
            "total_counts": total_counts,
            "max_resident_pages": int(peaks["max_resident_pages"]),
            "max_resident_rows": int(peaks["max_resident_rows"]),
            "async_fetch_count": int(source.asyncFetchCount),
            "aborted_scan_count": int(source.abortedScanCount),
        }
    finally:
        heartbeat.stop()
        heartbeat.deleteLater()
        page.dispose()
        page.close()
        page.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    win = FilterBatchEditWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
