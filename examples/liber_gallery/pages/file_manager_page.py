# coding:utf-8
"""Data management composite page (Plan 3.1 file manager reference layout).

Demonstrates composing CommandBar + FluentDataGrid + StateView + pagination
around in-memory records reused from examples/widgets/data_form_demo.py,
WITHOUT forcing this layout onto base FluentDataGrid.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Set

from PySide6.QtCore import QDate, QDateTime, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from fluentkit import (
    Action,
    BodyLabel,
    CaptionLabel,
    CheckBox,
    ComboBox,
    CommandBar,
    DataColumn,
    DataColumnType,
    FluentDataGrid,
    FluentIcon,
    LineEdit,
    PrimaryPushButton,
    PushButton,
    SearchLineEdit,
    SemanticColor,
    StateView,
    StatusLevel,
    StrongBodyLabel,
    TransparentToolButton,
    ViewState,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from fluentkit.common.font import getFont
from examples.widgets.data_form_demo import (
    FileCategory,
    FileStatus,
    STATUS_LABELS,
    STATUS_LEVELS,
    build_sample_files,
)
from ..preview_i18n import is_english, t

_CATEGORY_EN = {
    "文档": "Document",
    "配置": "Config",
    "点云": "Point Cloud",
    "图像": "Image",
    "日志": "Log",
    "文件夹": "Folder",
}
_STATUS_EN = {
    "ready": "Ready",
    "syncing": "Syncing",
    "locked": "Locked",
    "error": "Error",
}


def _type_label_display(label: str) -> str:
    if is_english():
        return _CATEGORY_EN.get(str(label), str(label))
    return str(label)


def _status_labels() -> Dict[str, str]:
    if is_english():
        return {str(k): _STATUS_EN.get(str(k), str(v)) for k, v in STATUS_LABELS.items()}
    return STATUS_LABELS


def build_paginated_files(total_items: int = 128) -> List[Dict[str, Any]]:
    """Build deterministic in-memory file records seeded from M4 data_form_demo."""
    base = build_sample_files()
    records: List[Dict[str, Any]] = []
    categories = list(FileCategory) + ["文件夹"]
    statuses = [s.value for s in FileStatus]
    owners = ["liber", "lidar-team", "qa", "vision", "system", "docs"]
    exts = {
        FileCategory.CONFIG: ".json",
        FileCategory.POINT_CLOUD: ".pcd",
        FileCategory.DOCUMENT: ".md",
        FileCategory.IMAGE: ".png",
        FileCategory.LOG: ".log",
        "文件夹": "",
    }
    base_time = datetime(2026, 12, 23, 18, 0)

    for rec in base:
        if len(records) >= total_items:
            break
        copied = dict(rec)
        copied["type_label"] = copied["category"].value if isinstance(copied["category"], FileCategory) else str(copied["category"])
        records.append(copied)

    # Ensure a folder row appears near the top like Plan 3.1 sketch
    if len(records) < total_items:
        records.insert(
            0,
            {
                "id": 100,
                "name": "Documents",
                "category": "文件夹",
                "type_label": "文件夹",
                "size_kb": None,
                "mtime": datetime(2026, 12, 23, 10, 30),
                "status": FileStatus.READY.value,
                "readonly": False,
                "retention_days": 365,
                "owner": "liber",
            },
        )

    idx = 1
    next_id = 1000
    while len(records) < total_items:
        cat = categories[idx % len(categories)]
        type_label = cat.value if isinstance(cat, FileCategory) else str(cat)
        ext = exts[cat]
        is_folder = cat == "文件夹"
        name = f"folder_{idx:03d}" if is_folder else f"asset_{idx:03d}{ext}"
        records.append(
            {
                "id": next_id,
                "name": name,
                "category": cat,
                "type_label": type_label,
                "size_kb": None if is_folder else round(8.0 + (idx * 37.3) % 4500.0, 1),
                "mtime": base_time - timedelta(hours=idx * 3),
                "status": statuses[idx % len(statuses)],
                "readonly": (idx % 9 == 0),
                "retention_days": [7, 14, 30, 90, 180][idx % 5],
                "owner": owners[idx % len(owners)],
            }
        )
        next_id += 1
        idx += 1

    return records


def _format_size(val: Any, _row: dict) -> str:
    if val is None:
        return "—"
    try:
        kb = float(val)
    except (TypeError, ValueError):
        return str(val)
    if kb >= 1024.0:
        return f"{kb / 1024.0:.1f} MB"
    return f"{kb:.1f} KB"


def _parse_mtime_value(raw: Any, row: dict) -> Optional[datetime]:
    """Parse edited mtime safely, applying reference/current year when omitted (e.g. '12-25 10:00')."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, QDateTime):
        return raw.toPython() if raw.isValid() else None
    if isinstance(raw, QDate):
        if not raw.isValid():
            return None
        d = raw.toPython()
        return datetime(d.year, d.month, d.day)
    if isinstance(raw, datetime):
        return raw
    if isinstance(raw, date):
        return datetime(raw.year, raw.month, raw.day)
    text = str(raw).strip()
    orig = row.get("mtime")
    ref_year = orig.year if isinstance(orig, (datetime, date)) else datetime.now().year
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y/%m/%d %H:%M", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    for fmt in ("%m-%d %H:%M", "%m-%d", "%m/%d %H:%M", "%m/%d"):
        try:
            dt = datetime.strptime(text, fmt)
            return dt.replace(year=ref_year)
        except ValueError:
            pass
    raise ValueError(f"无法解析时间格式：{text!r}")


def _date_sort_tuple(val: Any):
    """Windows-safe comparable sort key avoiding datetime.timestamp() OSError for pre-1970 dates."""
    if val is None or val == "":
        return (1, ())
    if isinstance(val, QDateTime):
        if not val.isValid():
            return (1, ())
        val = val.toPython()
    elif isinstance(val, QDate):
        if not val.isValid():
            return (1, ())
        val = val.toPython()
    if isinstance(val, datetime):
        return (0, (val.year, val.month, val.day, val.hour, val.minute, val.second, val.microsecond))
    if isinstance(val, date):
        return (0, (val.year, val.month, val.day, 0, 0, 0, 0))
    if isinstance(val, (int, float)):
        return (0, float(val))
    return (0, str(val).lower())


class FileManagerPage(QWidget):
    """Reference Plan 3.1 file management composite page."""

    recordCountChanged = Signal(int)
    selectionSummaryChanged = Signal(str)
    pageChanged = Signal(int, int)  # current_page, total_pages

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        totalItems: int = 128,
        pageSize: int = 20,
        dataSource: Optional[Any] = None,
    ):
        super().__init__(parent)
        self.setObjectName("FileManagerPage")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._initial_total = max(0, int(totalItems))
        self._page_size = max(1, int(pageSize))
        self._current_page = 1
        self._next_id = 5000
        self._all_records: List[Dict[str, Any]] = build_paginated_files(self._initial_total)
        self._checked_ids: Set[int] = set()
        self._search_text = ""
        self._type_filter = "ALL"
        self._sort_key = ""
        self._sort_order: Optional[Qt.SortOrder] = None
        self._syncing_page_checks = False
        self._view_state = ViewState.CONTENT
        self._show_filters = False
        self._data_controller = None
        self._filter_builder = None
        self._local_model = None
        self._root_layout = None

        root = QVBoxLayout(self)
        self._root_layout = root
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        # ---- Header: Title + total count + primary "新建" ----
        header = QHBoxLayout()
        header.setSpacing(10)

        self.titleLabel = StrongBodyLabel(t("文件管理", "File Manager"), self)
        self.countLabel = CaptionLabel("", self)
        self.countLabel.setAccessibleName(t("项目总数", "Total items"))
        header.addWidget(self.titleLabel)
        header.addWidget(self.countLabel)
        header.addStretch(1)

        self.newButton = PrimaryPushButton(t("新建", "New"), self, FluentIcon.ADD)
        self.newButton.setAccessibleName(t("新建文件", "Create file"))
        self.newButton.clicked.connect(self._toggle_create_bar)
        header.addWidget(self.newButton)
        root.addLayout(header)

        # ---- Collapsible inline create bar (avoids blocking modal dialogs) ----
        self.createBar = QWidget(self)
        cb_layout = QHBoxLayout(self.createBar)
        cb_layout.setContentsMargins(10, 6, 10, 6)
        cb_layout.setSpacing(8)
        self.createNameEdit = LineEdit(self.createBar)
        self.createNameEdit.setPlaceholderText(t("输入文件名或文件夹名，例如：lidar_scan.pcd", "Enter a file or folder name, e.g. lidar_scan.pcd"))
        self.createTypeCombo = ComboBox(self.createBar)
        for cat in list(FileCategory) + ["文件夹"]:
            label = cat.value if isinstance(cat, FileCategory) else str(cat)
            self.createTypeCombo.addItem(_type_label_display(label), userData=label)
        self.createConfirmBtn = PrimaryPushButton(t("确认添加", "Add"), self.createBar)
        self.createConfirmBtn.clicked.connect(self._on_confirm_create)
        self.createCancelBtn = PushButton(t("取消", "Cancel"), self.createBar)
        self.createCancelBtn.clicked.connect(lambda: self.createBar.hide())
        cb_layout.addWidget(CaptionLabel(t("新建：", "New:"), self.createBar))
        cb_layout.addWidget(self.createNameEdit, 1)
        cb_layout.addWidget(self.createTypeCombo)
        cb_layout.addWidget(self.createConfirmBtn)
        cb_layout.addWidget(self.createCancelBtn)
        self.createBar.hide()
        root.addWidget(self.createBar)

        # ---- CommandBar: search + type filter + column settings + refresh + state ----
        self.commandBar = CommandBar(self)
        self.commandBar.setAttribute(Qt.WA_StyledBackground, True)

        self.searchEdit = SearchLineEdit(self.commandBar)
        self.searchEdit.setPlaceholderText(t("搜索文件…", "Search files…"))
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.setMinimumWidth(180)
        self.searchEdit.setMaximumWidth(280)
        self.searchEdit.setAccessibleName(t("搜索文件", "Search files"))
        self.searchEdit.textChanged.connect(self.setSearchText)
        self.commandBar.addWidget(self.searchEdit)

        self.typeFilterCombo = ComboBox(self.commandBar)
        self.typeFilterCombo.addItem(t("全部类型", "All types"), userData="ALL")
        for label in [c.value for c in FileCategory] + ["文件夹"]:
            self.typeFilterCombo.addItem(_type_label_display(label), userData=label)
        self.typeFilterCombo.setAccessibleName(t("按类型筛选", "Filter by type"))
        self.typeFilterCombo.currentIndexChanged.connect(self._on_type_filter_changed)
        self.commandBar.addWidget(self.typeFilterCombo)

        self.filterResetAction = Action(FluentIcon.FILTER, t("重置筛选", "Reset Filters"), triggered=self.resetFilters)
        self.commandBar.addAction(self.filterResetAction)
        self.commandBar.addSeparator()

        self.colSettingsAction = Action(
            FluentIcon.SETTING,
            t("列设置", "Columns"),
            triggered=lambda: self.grid.showColumnConfigMenu(),
        )
        self.commandBar.addAction(self.colSettingsAction)

        self.refreshAction = Action(FluentIcon.SYNC, t("刷新", "Refresh"), triggered=self.refresh)
        self.commandBar.addAction(self.refreshAction)

        self.deleteCheckedAction = Action(
            FluentIcon.DELETE,
            t("删除已选", "Delete Selected"),
            triggered=self.deleteCheckedRecords,
        )
        self.commandBar.addHiddenAction(self.deleteCheckedAction)
        self.commandBar.addHiddenAction(
            Action(FluentIcon.UPDATE, t("恢复示例数据", "Restore Sample Data"), triggered=self.restoreSampleData)
        )
        root.addWidget(self.commandBar)

        # ---- Table display options & StateView demo strip ----
        opts_row = QHBoxLayout()
        opts_row.setSpacing(10)

        opts_row.addWidget(CaptionLabel(t("行高：", "Row height:"), self))
        self.rowHeightCombo = ComboBox(self)
        for px, zh, en in ((28, "28 px 紧凑", "28 px Compact"), (36, "36 px 标准", "36 px Standard"), (44, "44 px 宽松", "44 px Comfortable")):
            self.rowHeightCombo.addItem(t(zh, en), userData=px)
        self.rowHeightCombo.setCurrentIndex(1)
        self.rowHeightCombo.currentIndexChanged.connect(self._on_row_height_changed)
        opts_row.addWidget(self.rowHeightCombo)

        self.altRowCheck = CheckBox(t("交替背景", "Alternating rows"), self)
        self.altRowCheck.setChecked(True)
        self.altRowCheck.toggled.connect(lambda on: self.grid.setAlternatingRowColors(on))
        opts_row.addWidget(self.altRowCheck)

        self.hGridCheck = CheckBox(t("水平分隔线", "Horizontal lines"), self)
        self.hGridCheck.setChecked(True)
        self.hGridCheck.toggled.connect(lambda on: self.grid.setShowHorizontalGridLines(on))
        opts_row.addWidget(self.hGridCheck)

        self.vGridCheck = CheckBox(t("垂直分隔线", "Vertical lines"), self)
        self.vGridCheck.setChecked(False)
        self.vGridCheck.toggled.connect(lambda on: self.grid.setShowVerticalGridLines(on))
        opts_row.addWidget(self.vGridCheck)

        opts_row.addStretch(1)
        opts_row.addWidget(CaptionLabel(t("状态：", "State:"), self))
        self.stateCombo = ComboBox(self)
        for st, zh, en in (
            (ViewState.CONTENT, "正常", "Content"),
            (ViewState.EMPTY, "空态", "Empty"),
            (ViewState.LOADING, "加载中", "Loading"),
            (ViewState.ERROR, "错误", "Error"),
        ):
            self.stateCombo.addItem(t(zh, en), userData=st)
        self.stateCombo.setAccessibleName(t("切换页面状态", "Switch page state"))
        self.stateCombo.currentIndexChanged.connect(self._on_state_combo_changed)
        opts_row.addWidget(self.stateCombo)
        root.addLayout(opts_row)

        # ---- Main content: FluentDataGrid wrapped by outer StateView ----
        self.grid = FluentDataGrid(
            columns=self._build_columns(),
            records=[],
            idField="id",
            checkable=True,
            editable=True,
            showToolbar=False,
            showFooter=False,
            parent=self,
        )
        self.grid.setRowHeight(36)
        self.grid.setAlternatingRowColors(True)
        self.grid.setShowHorizontalGridLines(True)
        self.grid.setShowVerticalGridLines(False)
        self.grid.checkedChanged.connect(self._on_page_checked_changed)
        self.grid.sortChanged.connect(self._on_sort_changed)
        self.grid.cellEdited.connect(self._on_cell_edited)

        self.stateView = StateView(content=self.grid, state=ViewState.CONTENT, parent=self)
        self.stateView.configureState(
            ViewState.EMPTY,
            title=t("暂无文件", "No files"),
            description=t("点击右上角「新建」或重置筛选条件以查看项目。", "Click New in the top-right corner or reset filters to view items."),
            icon=FluentIcon.DOCUMENT,
        )
        self.stateView.configureState(
            ViewState.ERROR,
            title=t("加载文件列表失败", "Failed to load files"),
            description=t("模拟网络或存储读取异常，请点击重试恢复。", "Simulated storage/network read error; click retry to recover."),
            icon=FluentIcon.CANCEL,
        )
        self.stateView.setRetryCallback(self._on_retry_requested)
        root.addWidget(self.stateView, 1)

        # ---- Footer: selected count + pagination (1-20 / 128 < >) ----
        footer = QHBoxLayout()
        footer.setContentsMargins(2, 2, 2, 2)
        footer.setSpacing(8)

        self.selectedLabel = CaptionLabel(t("已选 0 项", "Selected 0"), self)
        self.selectedLabel.setAccessibleName(t("已选数量", "Selection summary"))
        footer.addWidget(self.selectedLabel)
        footer.addStretch(1)

        self.pageInfoLabel = CaptionLabel("", self)
        self.pageInfoLabel.setAccessibleName(t("分页信息", "Pagination info"))
        footer.addWidget(self.pageInfoLabel)

        self.prevPageBtn = TransparentToolButton(FluentIcon.LEFT_ARROW, self)
        self.prevPageBtn.setToolTip(t("上一页", "Previous page"))
        self.prevPageBtn.setAccessibleName(t("上一页", "Previous page"))
        self.prevPageBtn.clicked.connect(self.prevPage)
        footer.addWidget(self.prevPageBtn)

        self.nextPageBtn = TransparentToolButton(FluentIcon.RIGHT_ARROW, self)
        self.nextPageBtn.setToolTip(t("下一页", "Next page"))
        self.nextPageBtn.setAccessibleName(t("下一页", "Next page"))
        self.nextPageBtn.clicked.connect(self.nextPage)
        footer.addWidget(self.nextPageBtn)

        root.addLayout(footer)

        designTokens.subscribe(self, self._apply_style)
        self._apply_style()
        if dataSource is not None:
            self.attachDataSource(dataSource, pageSize=self._page_size)
        else:
            self.refresh()

    # ------------------------------------------------------------------
    # Schema & styling
    # ------------------------------------------------------------------
    def _build_columns(self) -> List[DataColumn]:
        return [
            DataColumn(
                key="name",
                title=t("名称", "Name"),
                columnType=DataColumnType.TEXT,
                editable=True,
                stretch=True,
            ),
            DataColumn(
                key="size_kb",
                title=t("大小", "Size"),
                columnType=DataColumnType.NUMBER,
                width=110,
                formatter=_format_size,
                editable=False,
            ),
            DataColumn(
                key="mtime",
                title=t("修改时间", "Modified"),
                columnType=DataColumnType.DATE,
                width=145,
                dateFormat="%m-%d %H:%M",
                parser=_parse_mtime_value,
            ),
            DataColumn(
                key="type_label",
                title=t("类型", "Type"),
                columnType=DataColumnType.TEXT,
                width=96,
            ),
            DataColumn(
                key="status",
                title=t("状态", "Status"),
                columnType=DataColumnType.STATUS,
                width=96,
                statusMap=_status_labels(),
                statusLevelMap=STATUS_LEVELS,
            ),
            DataColumn(
                key="owner",
                title=t("负责人", "Owner"),
                columnType=DataColumnType.TEXT,
                width=96,
                visible=False,
            ),
        ]

    def _apply_style(self, *_args):
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        surface = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        radius = designMetric("cardRadius", self, 8)
        self.setStyleSheet(
            f"#FileManagerPage {{ background-color: {bg}; }}"
            f"#FileManagerPage QLabel {{ color: {fg}; background: transparent; }}"
        )
        title_font = getFont(18)
        title_font.setBold(True)
        self.titleLabel.setFont(title_font)
        self.countLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self.selectedLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self.pageInfoLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self.commandBar.setStyleSheet(
            f"CommandBar {{ background-color: {surface}; border: 1px solid {border}; border-radius: {radius}px; }}"
        )
        self.createBar.setStyleSheet(
            f"background-color: {surface}; border: 1px solid {border}; border-radius: {radius}px;"
        )

    # ------------------------------------------------------------------
    # Query / pagination / mutations
    # ------------------------------------------------------------------
    def _filtered_records(self) -> List[Dict[str, Any]]:
        needle = self._search_text.strip().lower()
        tfilter = self._type_filter
        items: List[Dict[str, Any]] = []
        for rec in self._all_records:
            if tfilter != "ALL" and rec.get("type_label") != tfilter:
                continue
            if needle:
                hay = f"{rec.get('name', '')} {rec.get('type_label', '')} {rec.get('owner', '')} {STATUS_LABELS.get(rec.get('status'), '')}".lower()
                if needle not in hay:
                    continue
            items.append(rec)

        if self._sort_key and self._sort_order is not None:
            reverse = self._sort_order == Qt.DescendingOrder
            key_name = self._sort_key

            def _sort_val(r: Dict[str, Any]):
                return _date_sort_tuple(r.get(key_name))

            items.sort(key=_sort_val, reverse=reverse)
        return items

    # ------------------------------------------------------------------
    # Optional M14 async paged data source integration
    # ------------------------------------------------------------------
    def isRemoteMode(self) -> bool:
        return self._data_controller is not None

    def dataController(self):
        return self._data_controller

    def filterBuilder(self):
        return self._filter_builder

    def attachDataSource(
        self,
        source: Any,
        *,
        pageSize: Optional[int] = None,
        showFilterBuilder: bool = False,
        maxCachedPages: int = 3,
    ):
        """Attach an M14 PagedDataSource via FluentDataGrid.setSourceModel."""
        from fluentkit.components.data_workspace import (
            FilterBuilder,
            PagedDataSourceController,
        )

        if self._data_controller is not None:
            self.detachDataSource()
        if self._local_model is None:
            self._local_model = self.grid.sourceModel()

        eff_size = max(1, int(pageSize)) if pageSize is not None else self._page_size
        self._page_size = eff_size
        self._data_controller = PagedDataSourceController(
            self.grid,
            source,
            columns=self._build_columns(),
            pageSize=eff_size,
            maxCachedPages=maxCachedPages,
            checkable=True,
            editable=True,
            parent=self,
        )
        self._data_controller.pageLoaded.connect(self._on_remote_page_loaded)
        self._data_controller.loadFailed.connect(self._on_remote_load_failed)
        self._data_controller.loadingChanged.connect(self._on_remote_loading_changed)
        self._data_controller.selectionSnapshotChanged.connect(self._on_remote_selection_changed)

        if showFilterBuilder and self._filter_builder is None and self._root_layout is not None:
            schema = source.filterSchema() if hasattr(source, "filterSchema") else {}
            if schema:
                self._filter_builder = FilterBuilder(schema, parent=self)
                self._filter_builder.filterChanged.connect(self._on_remote_filter_builder_changed)
                # Insert just above the StateView
                sv_idx = self._root_layout.indexOf(self.stateView)
                self._root_layout.insertWidget(max(0, sv_idx), self._filter_builder)

        self._apply_remote_query()
        return self._data_controller

    def detachDataSource(self):
        """Detach remote controller and restore original local M9 mode."""
        if self._data_controller is None:
            return
        ctrl = self._data_controller
        self._data_controller = None
        ctrl.dispose()
        if self._filter_builder is not None:
            self._filter_builder.deleteLater()
            self._filter_builder = None
        if self._local_model is not None:
            self.grid.setSourceModel(self._local_model)
        self.refresh()

    def _compose_remote_filter(self):
        from fluentkit.components.data_workspace import (
            FilterCondition,
            FilterGroup,
            FilterOperator,
        )

        clauses = []
        if self._type_filter and self._type_filter != "ALL":
            clauses.append(FilterCondition("type_label", FilterOperator.EQ, self._type_filter))
        if self._filter_builder is not None:
            fg = self._filter_builder.filterGroup()
            if fg and not fg.isEmpty():
                clauses.append(fg)
        if not clauses:
            return None
        if len(clauses) == 1:
            return clauses[0] if isinstance(clauses[0], FilterGroup) else FilterGroup("AND", (clauses[0],))
        return FilterGroup("AND", tuple(clauses))

    def _apply_remote_query(self):
        if self._data_controller is None:
            return
        ctrl = self._data_controller
        ctrl.setFilters(self._compose_remote_filter(), fetch=False)
        ctrl.setSearchText(self._search_text, fetch=False)
        ctrl.fetchCurrentPage()

    def _on_remote_filter_builder_changed(self, _group):
        if self._data_controller is not None:
            self._data_controller.setFilters(self._compose_remote_filter())

    def _on_remote_loading_changed(self, loading: bool):
        if loading and self._data_controller.model().rowCount() == 0:
            self.setViewMode(ViewState.LOADING)

    def _on_remote_page_loaded(self, response):
        ctrl = self._data_controller
        if ctrl is None:
            return
        total = response.totalCount if response.totalCount is not None else ctrl.model().rowCount()
        count = len(response.records)
        self._current_page = ctrl.pageIndex() + 1
        total_pages = ctrl.totalPages() or 1
        self.countLabel.setText(f"{total} 项" if response.totalCount is not None else f"当前页 {count} 项")
        if count == 0:
            self.pageInfoLabel.setText(f"0 / {total}")
        else:
            start = ctrl.pageIndex() * ctrl.pageSize() + 1
            end = start + count - 1
            total_txt = str(total) if response.totalCount is not None else "?"
            self.pageInfoLabel.setText(f"{start}–{end} / {total_txt}")
        self.prevPageBtn.setEnabled(ctrl.hasPrevPage())
        self.nextPageBtn.setEnabled(ctrl.hasNextPage())
        self.setViewMode(ViewState.CONTENT if count > 0 or total > 0 else ViewState.EMPTY)
        self.recordCountChanged.emit(total)
        self.pageChanged.emit(self._current_page, total_pages)
        self._update_remote_selection_label()

    def _on_remote_load_failed(self, error_msg: str, _query):
        ctrl = self._data_controller
        if ctrl is None:
            return
        self.stateView.configureState(
            ViewState.ERROR,
            title="加载文件列表失败",
            description=error_msg,
            icon=FluentIcon.CANCEL,
        )
        # Preserve existing rows if already loaded; show error overlay only if empty
        if ctrl.model().rowCount() == 0:
            self.setViewMode(ViewState.ERROR)
        else:
            self.pageInfoLabel.setText(f"刷新失败：{error_msg}")

    def _on_remote_selection_changed(self, _snapshot):
        self._update_remote_selection_label()

    def _update_remote_selection_label(self):
        if self._data_controller is None:
            return
        checked_n = len(self._data_controller.model().crossPageCheckedIds())
        sel_text = f"已选 {checked_n} 项"
        self.selectedLabel.setText(sel_text)
        self.selectionSummaryChanged.emit(sel_text)

    def _on_retry_requested(self):
        if self._data_controller is not None:
            self._data_controller.retryLastQuery()
        else:
            self.setViewMode(ViewState.CONTENT)

    def totalRecordCount(self) -> int:
        if self._data_controller is not None:
            tc = self._data_controller.totalCount()
            return tc if tc is not None else self._data_controller.model().rowCount()
        return len(self._all_records)

    def filteredRecordCount(self) -> int:
        if self._data_controller is not None:
            return self.totalRecordCount()
        return len(self._filtered_records())

    def currentPage(self) -> int:
        if self._data_controller is not None:
            return self._data_controller.pageIndex() + 1
        return self._current_page

    def totalPages(self) -> int:
        if self._data_controller is not None:
            return self._data_controller.totalPages() or 1
        cnt = self.filteredRecordCount()
        return max(1, (cnt + self._page_size - 1) // self._page_size)

    def pageSize(self) -> int:
        if self._data_controller is not None:
            return self._data_controller.pageSize()
        return self._page_size

    def checkedIds(self) -> List[int]:
        if self._data_controller is not None:
            return sorted(self._data_controller.model().crossPageCheckedIds())
        return sorted(self._checked_ids)

    def setPage(self, page: int):
        if self._data_controller is not None:
            target = max(1, int(page))
            while self.currentPage() < target and self._data_controller.hasNextPage():
                self._data_controller.nextPage()
            while self.currentPage() > target and self._data_controller.hasPrevPage():
                self._data_controller.prevPage()
            return
        total_p = self.totalPages()
        self._current_page = max(1, min(total_p, int(page)))
        self.refresh()

    def prevPage(self):
        if self._data_controller is not None:
            self._data_controller.prevPage()
            return
        if self._current_page > 1:
            self.setPage(self._current_page - 1)

    def nextPage(self):
        if self._data_controller is not None:
            self._data_controller.nextPage()
            return
        if self._current_page < self.totalPages():
            self.setPage(self._current_page + 1)

    def setSearchText(self, text: str):
        self._search_text = str(text or "")
        if self.searchEdit.text() != self._search_text:
            self.searchEdit.blockSignals(True)
            self.searchEdit.setText(self._search_text)
            self.searchEdit.blockSignals(False)
        if self._data_controller is not None:
            self._data_controller.setSearchText(self._search_text)
            return
        self._current_page = 1
        self.refresh()

    def setTypeFilter(self, type_label: str):
        self._type_filter = type_label or "ALL"
        for i in range(self.typeFilterCombo.count()):
            if self.typeFilterCombo.itemData(i) == self._type_filter:
                self.typeFilterCombo.blockSignals(True)
                self.typeFilterCombo.setCurrentIndex(i)
                self.typeFilterCombo.blockSignals(False)
                break
        if self._data_controller is not None:
            self._data_controller.setFilters(self._compose_remote_filter())
            return
        self._current_page = 1
        self.refresh()

    def resetFilters(self):
        self._search_text = ""
        self._type_filter = "ALL"
        self._sort_key = ""
        self._sort_order = None
        self.searchEdit.blockSignals(True)
        self.searchEdit.clear()
        self.searchEdit.blockSignals(False)
        self.typeFilterCombo.blockSignals(True)
        self.typeFilterCombo.setCurrentIndex(0)
        self.typeFilterCombo.blockSignals(False)
        if self._data_controller is not None:
            if self._filter_builder is not None:
                self._filter_builder.clearConditions()
            self._data_controller.resetQuery()
            return
        self.grid.clearSort()
        self._current_page = 1
        self.refresh()

    def setGridRowHeight(self, px: int):
        self.grid.setRowHeight(px)
        for i in range(self.rowHeightCombo.count()):
            if self.rowHeightCombo.itemData(i) == int(px):
                self.rowHeightCombo.blockSignals(True)
                self.rowHeightCombo.setCurrentIndex(i)
                self.rowHeightCombo.blockSignals(False)
                break

    def setViewMode(self, state: ViewState):
        self._view_state = state
        self.stateView.setState(state)
        for i in range(self.stateCombo.count()):
            if self.stateCombo.itemData(i) == state:
                self.stateCombo.blockSignals(True)
                self.stateCombo.setCurrentIndex(i)
                self.stateCombo.blockSignals(False)
                break

    def createRecord(
        self,
        name: str,
        type_label: str = "文档",
        *,
        size_kb: Optional[float] = 24.0,
        owner: str = "liber",
    ) -> Dict[str, Any]:
        clean = str(name or "").strip() or f"新建文件_{self._next_id}.txt"
        is_folder = type_label == "文件夹"
        rec: Dict[str, Any] = {
            "id": self._next_id,
            "name": clean,
            "category": type_label,
            "type_label": type_label,
            "size_kb": None if is_folder else size_kb,
            "mtime": datetime.now(),
            "status": FileStatus.READY.value,
            "readonly": False,
            "retention_days": 30,
            "owner": owner,
        }
        self._next_id += 1
        self._all_records.insert(0, rec)
        self._current_page = 1
        if self._view_state != ViewState.CONTENT:
            self.setViewMode(ViewState.CONTENT)
        self.refresh()
        return rec

    def deleteCheckedRecords(self) -> int:
        if not self._checked_ids:
            return 0
        before = len(self._all_records)
        self._all_records = [r for r in self._all_records if r["id"] not in self._checked_ids]
        removed = before - len(self._all_records)
        self._checked_ids.clear()
        self.refresh()
        return removed

    def restoreSampleData(self):
        self._all_records = build_paginated_files(self._initial_total)
        self._checked_ids.clear()
        self.resetFilters()
        self.setViewMode(ViewState.CONTENT)

    def refresh(self):
        if self._data_controller is not None:
            self._data_controller.refresh()
            return
        filtered = self._filtered_records()
        total_filtered = len(filtered)
        total_pages = max(1, (total_filtered + self._page_size - 1) // self._page_size)
        if self._current_page > total_pages:
            self._current_page = total_pages

        start_idx = (self._current_page - 1) * self._page_size
        end_idx = min(total_filtered, start_idx + self._page_size)
        page_rows = filtered[start_idx:end_idx]

        # Push current page rows without letting proxy re-sort (global sort handled above)
        self._syncing_page_checks = True
        try:
            display_rows = (
                [dict(r, type_label=_type_label_display(r.get("type_label", ""))) for r in page_rows]
                if is_english()
                else page_rows
            )
            self.grid.setRecords(display_rows, idField="id")
            page_checked = [r["id"] for r in page_rows if r["id"] in self._checked_ids]
            self.grid.setCheckedIds(page_checked)
        finally:
            self._syncing_page_checks = False

        # Update header/footer labels
        if total_filtered == len(self._all_records):
            self.countLabel.setText(t(f"{len(self._all_records)} 项", f"{len(self._all_records)} items"))
        else:
            self.countLabel.setText(t(f"{total_filtered} / {len(self._all_records)} 项", f"{total_filtered} / {len(self._all_records)} items"))

        sel_text = t(f"已选 {len(self._checked_ids)} 项", f"Selected {len(self._checked_ids)}")
        self.selectedLabel.setText(sel_text)

        if total_filtered == 0:
            self.pageInfoLabel.setText("0 / 0")
        else:
            self.pageInfoLabel.setText(f"{start_idx + 1}–{end_idx} / {total_filtered}")

        self.prevPageBtn.setEnabled(self._current_page > 1)
        self.nextPageBtn.setEnabled(self._current_page < total_pages)

        self.recordCountChanged.emit(len(self._all_records))
        self.selectionSummaryChanged.emit(sel_text)
        self.pageChanged.emit(self._current_page, total_pages)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    def _toggle_create_bar(self):
        show = not self.createBar.isVisible()
        self.createBar.setVisible(show)
        if show:
            self.createNameEdit.setFocus()

    def _on_confirm_create(self):
        name = self.createNameEdit.text().strip() or f"新建文档_{self._next_id}.md"
        tlabel = self.createTypeCombo.currentData() or "文档"
        self.createRecord(name, str(tlabel))
        self.createNameEdit.clear()
        self.createBar.hide()

    def _on_type_filter_changed(self, idx: int):
        val = self.typeFilterCombo.itemData(idx)
        self._type_filter = str(val) if val is not None else "ALL"
        if self._data_controller is not None:
            self._data_controller.setFilters(self._compose_remote_filter())
            return
        self._current_page = 1
        self.refresh()

    def _on_row_height_changed(self, idx: int):
        px = self.rowHeightCombo.itemData(idx)
        if px is not None:
            self.grid.setRowHeight(int(px))

    def _on_state_combo_changed(self, idx: int):
        st = self.stateCombo.itemData(idx)
        if isinstance(st, ViewState):
            self._view_state = st
            self.stateView.setState(st)

    def _on_page_checked_changed(self, checked_page_ids: list):
        if self._data_controller is not None:
            self._update_remote_selection_label()
            return
        if self._syncing_page_checks:
            return
        # Update only IDs belonging to the currently displayed slice
        model = self.grid.sourceModel()
        visible_ids = set()
        if hasattr(model, "rowCount") and hasattr(model, "rowIdAt"):
            for r in range(model.rowCount()):
                rid = model.rowIdAt(r)
                if rid is not None:
                    visible_ids.add(rid)
        self._checked_ids.difference_update(visible_ids)
        self._checked_ids.update(checked_page_ids)
        sel_text = t(f"已选 {len(self._checked_ids)} 项", f"Selected {len(self._checked_ids)}")
        self.selectedLabel.setText(sel_text)
        self.selectionSummaryChanged.emit(sel_text)

    def _on_sort_changed(self, col_key: str, order):
        if self._data_controller is not None:
            return
        if self._syncing_page_checks:
            return
        self._sort_key = col_key or ""
        self._sort_order = order
        self._current_page = 1
        self.refresh()

    def _on_cell_edited(self, row_id: Any, key: str, _old: Any, new_val: Any):
        if self._data_controller is not None:
            return
        for rec in self._all_records:
            if rec.get("id") == row_id:
                rec[key] = new_val
                break
