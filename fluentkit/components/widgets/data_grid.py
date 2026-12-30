# coding:utf-8
"""FluentDataGrid: Qt model/proxy-backed data grid with typed sorting, filtering,
column configuration, batch selection, inline editing, delegates, and M3 states.

Implementation modules live under ``_data_grid/`` (M12.3):
- ``_data_grid.types``: roles, ``DataColumnType``, ``DataColumn``, pure helpers
- ``_data_grid.model``: ``FluentDataGridModel``
- ``_data_grid.proxy``: ``FluentDataGridProxyModel``
- ``_data_grid.delegates``: header view and item delegates
"""
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
import math
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple, Union

from PySide6.QtCore import (
    QAbstractItemModel,
    QAbstractTableModel,
    QDate,
    QDateTime,
    QEvent,
    QItemSelection,
    QItemSelectionModel,
    QLocale as _QLocale,
    QModelIndex,
    QObject,
    QPoint,
    QRect,
    QRectF,
    QSize,
    QSortFilterProxyModel,
    QTime,
    Qt,
    Signal,
)
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QIcon, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QStackedWidget,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    MaterialMode as _MaterialMode,
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
    widgetMaterialMode as _widgetMaterialMode,
)
from ...common.font import getFont
from ...common.icon import FluentIcon as FIF
from .button import PushButton, ToolButton, TransparentToolButton
from .check_box import CheckBoxIcon
from .line_edit import LineEdit, SearchLineEdit
from .menu import CheckableMenu, RoundMenu
from .number_box import NumberBox
from .state_view import EmptyState, StateView, ViewState
from .status_badge import StatusLevel
from .table_view import (
    SortableHeaderView,
    TableItemDelegate,
    TableView,
    _build_data_surface_cache,
    _resolve_effective_material,
    _resolve_surface_color,
    _subscribe_surface,
)
from ._m3_utils import isQtValid
from ._m4_utils import coerceNumericValue, valuesEqual
from ._data_grid.types import (
    ColumnSpecRole,
    ColumnTypeRole,
    DataColumn,
    DataColumnType,
    RawValueRole,
    RowIdRole,
    SortValueRole,
    StatusLevelRole,
    _compareSortable,
    _formatDateValue,
    _normalizeValidationResult,
    _parseDateValue,
    _resolveStatusAppearance,
    _toSortableValue,
)
from ._data_grid.model import FluentDataGridModel
from ._data_grid.proxy import FluentDataGridProxyModel
from ._data_grid.delegates import (
    DataGridDateDelegate,
    DataGridDelegateBase,
    DataGridNumberDelegate,
    DataGridStatusDelegate,
    DataGridTextDelegate,
    _DataGridDispatcherDelegate,
    _DataGridHeaderView,
    _NumberEditorEventFilter,
)


def _is_zh_locale(widget: Optional[QWidget] = None) -> bool:
    try:
        loc_name = (widget.locale().name() if widget is not None else _QLocale().name()).lower()
    except Exception:
        loc_name = ""
    if not loc_name or loc_name == "c":
        try:
            loc_name = _QLocale.system().name().lower()
        except Exception:
            loc_name = "en_us"
    return loc_name.startswith("zh")


def _loc_text(widget: Optional[QWidget], zh: str, en: str) -> str:
    return zh if _is_zh_locale(widget) else en


class FluentDataGrid(QWidget):
    """Data grid built on Qt source/proxy models, TableView, M2 tokens, and M3 StateView.

    Maintains strict source-row identity across sorting, filtering, editing, and deletions.
    """

    selectionChanged = Signal()
    checkedChanged = Signal(list)
    currentRecordChanged = Signal(object)
    cellEdited = Signal(object, str, object, object)
    editRejected = Signal(object, str, str)
    sortChanged = Signal(str, object)
    filterChanged = Signal(str)
    columnVisibilityChanged = Signal(dict)
    stateChanged = Signal(object)
    retryRequested = Signal()
    rowDoubleClicked = Signal(object)

    def __init__(
        self,
        columns: Optional[Sequence[DataColumn]] = None,
        records: Optional[Sequence[dict]] = None,
        *,
        checkable: bool = True,
        editable: bool = True,
        idField: Optional[str] = None,
        showToolbar: bool = True,
        showFooter: bool = True,
        emptyTitle: str = "暂无数据",
        emptyDescription: str = "当前列表为空，可先新增或导入记录。",
        noResultsTitle: str = "未找到匹配结果",
        noResultsDescription: str = "请调整筛选关键词或清除筛选条件。",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._explicitState: Optional[ViewState] = None
        self._isNoResults = False
        self._columnDelegates: Dict[str, QAbstractItemDelegate] = {}
        self._defaultVisibility: Dict[str, bool] = {}
        self._visibility: Dict[str, bool] = {}
        self._sortKey = ""
        self._sortOrder: Optional[Qt.SortOrder] = None
        self._externalSourceModel = False
        self._emptyTitle = emptyTitle
        self._emptyDescription = emptyDescription
        self._noResultsTitle = noResultsTitle
        self._noResultsDescription = noResultsDescription
        self._rowHeightOverride: Optional[int] = None
        self._sourceSignalsConnected: List[Tuple[Any, Any]] = []

        self._sourceModel: QAbstractItemModel = FluentDataGridModel(
            columns=columns,
            records=records,
            checkable=checkable,
            idField=idField,
            editable=editable,
            parent=self,
        )
        self._proxyModel = FluentDataGridProxyModel(self)
        self._proxyModel.setSourceModel(self._sourceModel)

        self._buildUi(showToolbar=showToolbar, showFooter=showFooter)
        self._connectSourceModel(self._sourceModel)
        self._syncDefaultColumnConfig()
        self._applyColumnLayout()
        self._applyMetrics()
        self._applyColors()
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

        _subscribe_surface(self, self._onTokensChanged)

    def showEvent(self, event):
        super().showEvent(event)
        _subscribe_surface(self, self._onTokensChanged)
        self._applyColors()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event is None:
            return
        if event.type() == QEvent.Type.LocaleChange:
            if isQtValid(self) and hasattr(self, "_selectionSummaryLabel"):
                self._refreshFooter()
            return
        if event.type() in (
            QEvent.Type.ParentChange,
            QEvent.Type.DynamicPropertyChange,
        ):
            if event.type() == QEvent.Type.ParentChange:
                _subscribe_surface(self, self._onTokensChanged)
            self._applyColors()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _buildUi(self, *, showToolbar: bool, showFooter: bool):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # Toolbar
        self._toolbar = QWidget(self)
        tb_layout = QHBoxLayout(self._toolbar)
        tb_layout.setContentsMargins(0, 0, 0, 0)
        tb_layout.setSpacing(8)

        self._searchEdit = SearchLineEdit(self._toolbar)
        self._searchEdit.setPlaceholderText("搜索筛选…")
        self._searchEdit.setClearButtonEnabled(True)
        self._searchEdit.setMinimumWidth(180)
        self._searchEdit.setAccessibleName("筛选数据")
        self._searchEdit.textChanged.connect(self._onSearchTextChanged)
        tb_layout.addWidget(self._searchEdit, 1)

        self._clearSortBtn = TransparentToolButton(FIF.SYNC, self._toolbar)
        self._clearSortBtn.setToolTip("恢复默认顺序（清除排序）")
        self._clearSortBtn.setAccessibleName("清除排序")
        self._clearSortBtn.clicked.connect(self.clearSort)
        self._clearSortBtn.setEnabled(False)
        tb_layout.addWidget(self._clearSortBtn)

        self._colConfigBtn = PushButton("列设置", self._toolbar, FIF.SETTING)
        self._colConfigBtn.setAccessibleName("列显示设置")
        self._colConfigBtn.clicked.connect(lambda: self.showColumnConfigMenu())
        tb_layout.addWidget(self._colConfigBtn)

        self._toolbar.setVisible(bool(showToolbar))
        root.addWidget(self._toolbar)

        # Content stack switching between table view and no-results state inside StateView
        self._contentStack = QStackedWidget(self)
        self._tableView = TableView(self._contentStack)
        self._header = _DataGridHeaderView(Qt.Horizontal, self._tableView)
        self._header.sortRequested.connect(self._onHeaderSortRequested)
        self._header.selectAllToggled.connect(self._onHeaderSelectAllToggled)
        self._tableView.setHorizontalHeader(self._header)
        self._tableView.verticalHeader().hide()
        self._tableView.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._tableView.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._tableView.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
        )
        self._tableView.setSortingEnabled(False)  # managed explicitly via _header.sortRequested
        self._tableView.setModel(self._proxyModel)

        self._dispatcherDelegate = _DataGridDispatcherDelegate(self, self._tableView)
        self._tableView.setItemDelegate(self._dispatcherDelegate)
        self._tableView.doubleClicked.connect(self._onViewDoubleClicked)

        sel_model = self._tableView.selectionModel()
        if sel_model is not None:
            sel_model.selectionChanged.connect(self._onViewSelectionChanged)
            sel_model.currentRowChanged.connect(self._onViewCurrentRowChanged)

        self._noResultsView = EmptyState(
            title=self._noResultsTitle,
            description=self._noResultsDescription,
            icon=FIF.SEARCH,
            parent=self._contentStack,
        )
        self._noResultsView.setPrimaryAction("清除筛选", self.clearFilter)

        self._contentStack.addWidget(self._tableView)
        self._contentStack.addWidget(self._noResultsView)

        # StateView wrapping content stack
        self._stateView = StateView(content=self._contentStack, state=ViewState.CONTENT, parent=self)
        self._stateView.configureState(
            ViewState.EMPTY,
            title=self._emptyTitle,
            description=self._emptyDescription,
            icon=FIF.DOCUMENT,
        )
        self._stateView.retryRequested.connect(self.retryRequested.emit)
        self._stateView.stateChanged.connect(self.stateChanged.emit)
        root.addWidget(self._stateView, 1)

        # Footer
        self._footer = QWidget(self)
        ft_layout = QHBoxLayout(self._footer)
        ft_layout.setContentsMargins(4, 2, 4, 2)
        ft_layout.setSpacing(12)

        self._selectionSummaryLabel = QLabel(self._footer)
        self._selectionSummaryLabel.setAccessibleName("已选数量")
        self._countSummaryLabel = QLabel(self._footer)
        self._countSummaryLabel.setAccessibleName("记录数量")
        ft_layout.addWidget(self._selectionSummaryLabel)
        ft_layout.addStretch(1)
        ft_layout.addWidget(self._countSummaryLabel)
        self._footer.setVisible(bool(showFooter))
        root.addWidget(self._footer)

        # Proxy model signals
        self._proxyModel.modelReset.connect(self._onModelOrProxyChanged)
        self._proxyModel.rowsInserted.connect(self._onModelOrProxyChanged)
        self._proxyModel.rowsRemoved.connect(self._onModelOrProxyChanged)
        self._proxyModel.layoutChanged.connect(self._onModelOrProxyChanged)
        self._proxyModel.dataChanged.connect(self._onProxyDataChanged)

    def _disconnectSourceModel(self):
        for sig, slot in self._sourceSignalsConnected:
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._sourceSignalsConnected.clear()

    def _connectSourceModel(self, model: QAbstractItemModel):
        self._disconnectSourceModel()
        if isinstance(model, FluentDataGridModel):
            pairs = [
                (model.cellEdited, self.cellEdited.emit),
                (model.editRejected, self.editRejected.emit),
                (model.checkedChanged, self._onSourceCheckedChanged),
                (model.modelReset, self._onSourceReset),
            ]
            for sig, slot in pairs:
                sig.connect(slot)
                self._sourceSignalsConnected.append((sig, slot))

    # ------------------------------------------------------------------
    # Design tokens
    # ------------------------------------------------------------------
    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applyMetrics()
        self._applyColors()
        self._tableView.viewport().update()
        self._header.viewport().update()

    def _applyMetrics(self):
        row_h = (
            self._rowHeightOverride
            if self._rowHeightOverride is not None
            else designMetric("tableRowHeight", self, 36)
        )
        header_h = designMetric("gridHeaderHeight", self, 36)
        check_w = designMetric("gridCheckColumnWidth", self, 42)
        font_size = designMetric("gridFontSize", self, 13)
        self._tableView.verticalHeader().setDefaultSectionSize(row_h)
        self._header.setFixedHeight(header_h)
        font = getFont(font_size)
        self._tableView.setFont(font)
        self._header.setFont(getFont(max(11, font_size - 1)))
        if isinstance(self._sourceModel, FluentDataGridModel) and self._sourceModel.isCheckable():
            self._tableView.setColumnWidth(0, check_w)
        summary_font = getFont(designMetric("statusBarFontSize", self, 12))
        self._selectionSummaryLabel.setFont(summary_font)
        self._countSummaryLabel.setFont(summary_font)

    def _applyColors(self):
        self._tableView._fluentDataSurfaceCache = None
        cache = _build_data_surface_cache(self._tableView)
        self._tableView._fluentDataSurfaceCache = cache
        high_contrast = (
            cache["hc"]
            or _widgetMaterialMode(self) == _MaterialMode.HIGH_CONTRAST
        )
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        fg = cache["textPrimary"]
        bg = cache["normal"]
        alt = cache["altBase"]
        sel = cache["selected"]
        focus = cache["focusRing"]
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        border_w = 2 if high_contrast else 1
        self._selectionSummaryLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self._countSummaryLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        # Update palette rather than replacing FluentStyleSheet.TABLE_VIEW via setStyleSheet
        pal = self._tableView.palette()
        pal.setColor(QPalette.Base, bg)
        pal.setColor(QPalette.AlternateBase, alt)
        pal.setColor(QPalette.Text, fg)
        pal.setColor(QPalette.Window, bg)
        pal.setColor(QPalette.Highlight, sel)
        pal.setColor(QPalette.HighlightedText, fg)
        self._tableView.setPalette(pal)
        self._tableView.viewport().setPalette(pal)
        self._tableView.viewport().setAutoFillBackground(True)
        delegate = self._tableView.itemDelegate()
        if hasattr(delegate, "lightCheckedColor") and hasattr(delegate, "darkCheckedColor"):
            if high_contrast:
                delegate.lightCheckedColor = QColor(focus)
                delegate.darkCheckedColor = QColor(focus)
            else:
                delegate.lightCheckedColor = QColor()
                delegate.darkCheckedColor = QColor()
        self._header.setStyleSheet(
            f"QHeaderView::section {{ background: {colorToQss(alt)}; color: {colorToQss(fg)}; border: none; "
            f"border-bottom: {border_w}px solid {border}; padding: 0px 8px; }}"
        )

    # ------------------------------------------------------------------
    # Public accessors
    # ------------------------------------------------------------------
    def view(self) -> TableView:
        return self._tableView

    def sourceModel(self) -> QAbstractItemModel:
        return self._sourceModel

    def proxyModel(self) -> FluentDataGridProxyModel:
        return self._proxyModel

    def stateView(self) -> StateView:
        return self._stateView

    def setToolbarVisible(self, visible: bool):
        self._toolbar.setVisible(bool(visible))

    def setFooterVisible(self, visible: bool):
        self._footer.setVisible(bool(visible))

    def setRowHeight(self, height: Optional[int]):
        """Configure explicit table row height in px, or None to follow design token."""
        if height is None:
            self._rowHeightOverride = None
        else:
            self._rowHeightOverride = max(20, int(height))
        self._applyMetrics()
        self._tableView.doItemsLayout()
        self._tableView.viewport().update()

    def rowHeight(self) -> int:
        return int(self._tableView.verticalHeader().defaultSectionSize())

    def setAlternatingRowColors(self, enabled: bool):
        """Toggle alternating row background colors."""
        self._tableView.setAlternatingRowColors(bool(enabled))
        self._tableView.viewport().update()

    def alternatingRowColors(self) -> bool:
        return bool(self._tableView.alternatingRowColors())

    def setShowHorizontalGridLines(self, enabled: bool):
        """Toggle subtle horizontal row divider lines (default True)."""
        self._tableView._qfwShowHorizontalGridLines = bool(enabled)
        self._tableView.viewport().update()

    def showHorizontalGridLines(self) -> bool:
        return bool(getattr(self._tableView, "_qfwShowHorizontalGridLines", True))

    def setShowVerticalGridLines(self, enabled: bool):
        """Toggle subtle vertical column divider lines (default False)."""
        self._tableView._qfwShowVerticalGridLines = bool(enabled)
        self._tableView.viewport().update()

    def showVerticalGridLines(self) -> bool:
        return bool(getattr(self._tableView, "_qfwShowVerticalGridLines", False))

    def setSearchPlaceholder(self, text: str):
        self._searchEdit.setPlaceholderText(str(text))

    def setEditable(self, editable: bool):
        if isinstance(self._sourceModel, FluentDataGridModel):
            self._sourceModel.setEditable(editable)

    def isEditable(self) -> bool:
        if isinstance(self._sourceModel, FluentDataGridModel):
            return self._sourceModel.isEditable()
        return False

    def setSourceModel(self, model: QAbstractItemModel):
        """Attach an external QAbstractTableModel as source model."""
        if model is self._sourceModel:
            return
        had_sort = bool(self._sortKey) or self._proxyModel.sortColumn() >= 0
        self._disconnectSourceModel()
        self._sortKey = ""
        self._sortOrder = None
        # Clear proxy sort state BEFORE binding new model so new rows are never silently reordered
        self._proxyModel.sort(-1, Qt.AscendingOrder)
        self._sourceModel = model
        self._externalSourceModel = not isinstance(model, FluentDataGridModel)
        self._proxyModel.setSourceModel(model)
        self._proxyModel.sort(-1, Qt.AscendingOrder)
        self._connectSourceModel(model)
        self._header.setSortIndicator(-1, Qt.AscendingOrder)
        self._clearSortBtn.setEnabled(False)
        self._syncDefaultColumnConfig()
        self._applyColumnLayout()
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()
        if had_sort:
            self.sortChanged.emit("", None)

    # ------------------------------------------------------------------
    # Column configuration & delegates
    # ------------------------------------------------------------------
    def _syncDefaultColumnConfig(self):
        self._defaultVisibility.clear()
        self._visibility.clear()
        if isinstance(self._sourceModel, FluentDataGridModel):
            for col in self._sourceModel.columns():
                self._defaultVisibility[col.key] = bool(col.visible)
                self._visibility[col.key] = bool(col.visible)
        else:
            for c in range(self._sourceModel.columnCount()):
                key = str(self._sourceModel.headerData(c, Qt.Horizontal, Qt.DisplayRole) or c)
                self._defaultVisibility[key] = True
                self._visibility[key] = True

    def _applyColumnLayout(self):
        if isinstance(self._sourceModel, FluentDataGridModel):
            checkable = self._sourceModel.isCheckable()
            self._header.setCheckColumnIndex(0 if checkable else -1)
            if checkable:
                check_w = designMetric("gridCheckColumnWidth", self, 42)
                self._header.setSectionResizeMode(0, QHeaderView.Fixed)
                self._tableView.setColumnWidth(0, check_w)
                self._tableView.setColumnHidden(0, False)

            offset = self._sourceModel.columnOffset()
            for i, col in enumerate(self._sourceModel.columns()):
                mcol = i + offset
                vis = self._visibility.get(col.key, col.visible)
                self._tableView.setColumnHidden(mcol, not vis)
                if col.stretch:
                    self._header.setSectionResizeMode(mcol, QHeaderView.Stretch)
                else:
                    self._header.setSectionResizeMode(mcol, QHeaderView.Interactive)
                    if col.width is not None:
                        self._tableView.setColumnWidth(mcol, max(col.minWidth, int(col.width)))
        else:
            self._header.setCheckColumnIndex(-1)
            for c in range(self._sourceModel.columnCount()):
                key = str(self._sourceModel.headerData(c, Qt.Horizontal, Qt.DisplayRole) or c)
                self._tableView.setColumnHidden(c, not self._visibility.get(key, True))

    def columns(self) -> List[DataColumn]:
        if isinstance(self._sourceModel, FluentDataGridModel):
            return self._sourceModel.columns()
        return []

    def setColumns(self, columns: Sequence[DataColumn]):
        if not isinstance(self._sourceModel, FluentDataGridModel):
            raise TypeError("setColumns requires FluentDataGridModel as source model")
        prev_key = self._sortKey
        prev_order = self._sortOrder
        # Reset proxy sort before resetting columns so old column index cannot mis-sort new columns
        self._proxyModel.sort(-1, Qt.AscendingOrder)
        self._sourceModel.setColumns(columns)
        self._syncDefaultColumnConfig()
        self._applyColumnLayout()

        relocated = False
        if prev_key and prev_order is not None:
            new_mcol = self._sourceModel.modelColumnForKey(prev_key)
            spec = self._sourceModel.columnSpecForModelColumn(new_mcol) if new_mcol >= 0 else None
            if spec is not None and spec.sortable:
                self._applySort(new_mcol, prev_key, prev_order)
                relocated = True

        if not relocated:
            had_sort = bool(prev_key) or (prev_order is not None)
            self._sortKey = ""
            self._sortOrder = None
            self._header.setSortIndicator(-1, Qt.AscendingOrder)
            self._clearSortBtn.setEnabled(False)
            if had_sort:
                self.sortChanged.emit("", None)

        self._refreshDisplayState()
        self._refreshFooter()

    def setColumnDelegate(self, key: str, delegate: Optional[QAbstractItemDelegate]):
        if delegate is None:
            self._columnDelegates.pop(key, None)
        else:
            self._columnDelegates[key] = delegate
        self._tableView.viewport().update()

    def columnDelegate(self, key: str) -> Optional[QAbstractItemDelegate]:
        return self._columnDelegates.get(key)

    def columnConfig(self) -> Dict[str, bool]:
        return dict(self._visibility)

    def visibleColumnKeys(self) -> List[str]:
        return [k for k, v in self._visibility.items() if v]

    def isColumnVisible(self, key: str) -> bool:
        return bool(self._visibility.get(key, False))

    def setColumnVisible(self, key: str, visible: bool, *, allowHideAll: bool = False) -> bool:
        if key not in self._visibility:
            return False
        visible = bool(visible)
        if not visible and not allowHideAll:
            if sum(1 for v in self._visibility.values() if v) <= 1 and self._visibility[key]:
                return False
        if self._visibility[key] == visible:
            return True
        self._visibility[key] = visible
        self._applyColumnLayout()
        self.columnVisibilityChanged.emit(dict(self._visibility))
        return True

    def resetColumns(self):
        if self._visibility == self._defaultVisibility:
            return
        self._visibility = dict(self._defaultVisibility)
        self._applyColumnLayout()
        self.columnVisibilityChanged.emit(dict(self._visibility))

    def showColumnConfigMenu(self, globalPos: Optional[QPoint] = None):
        menu = CheckableMenu(parent=self)
        cols = self.columns()
        if cols:
            for col in cols:
                act = QAction(col.title, menu)
                act.setCheckable(True)
                vis = self.isColumnVisible(col.key)
                act.setChecked(vis)
                # Prevent hiding the last remaining visible column
                if vis and len(self.visibleColumnKeys()) <= 1:
                    act.setEnabled(False)
                act.triggered.connect(lambda checked, k=col.key: self.setColumnVisible(k, checked))
                menu.addAction(act)
        else:
            for key, vis in self._visibility.items():
                act = QAction(key, menu)
                act.setCheckable(True)
                act.setChecked(vis)
                if vis and len(self.visibleColumnKeys()) <= 1:
                    act.setEnabled(False)
                act.triggered.connect(lambda checked, k=key: self.setColumnVisible(k, checked))
                menu.addAction(act)

        menu.addSeparator()
        reset_act = QAction("恢复默认列", menu)
        reset_act.triggered.connect(self.resetColumns)
        menu.addAction(reset_act)

        pos = globalPos if globalPos is not None else self._colConfigBtn.mapToGlobal(
            QPoint(0, self._colConfigBtn.height())
        )
        menu.exec(pos)

    # ------------------------------------------------------------------
    # Record CRUD (always bound to source model / stable ID)
    # ------------------------------------------------------------------
    def _requireGridModel(self) -> FluentDataGridModel:
        if not isinstance(self._sourceModel, FluentDataGridModel):
            raise TypeError("Operation requires FluentDataGridModel")
        return self._sourceModel

    def setRecords(self, records: Sequence[dict], idField: Optional[str] = None):
        self._requireGridModel().setRecords(records, idField=idField)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def records(self) -> List[dict]:
        return self._requireGridModel().records()

    def recordCount(self) -> int:
        return self._sourceModel.rowCount()

    def filteredRecordCount(self) -> int:
        return self._proxyModel.rowCount()

    def appendRecord(self, record: dict) -> Any:
        rid = self._requireGridModel().appendRecord(record)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()
        return rid

    def updateRecord(self, rowId: Any, values: Mapping[str, Any], *, validate: bool = True) -> Tuple[bool, str]:
        return self._requireGridModel().updateRecord(rowId, values, validate=validate)

    def removeRecordById(self, rowId: Any) -> int:
        return self.removeRecordsByIds([rowId])

    def removeRecordsByIds(self, rowIds: Sequence[Any]) -> int:
        removed = self._requireGridModel().removeRowsByIds(rowIds)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()
        return removed

    def removeSourceRows(self, sourceRows: Sequence[int]) -> int:
        removed = self._requireGridModel().removeSourceRows(sourceRows)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()
        return removed

    def clearRecords(self):
        self._requireGridModel().clearRecords()
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    # ------------------------------------------------------------------
    # Source <-> Proxy mapping
    # ------------------------------------------------------------------
    def sourceIndexFromProxy(self, proxyIndex: QModelIndex) -> QModelIndex:
        if not proxyIndex.isValid():
            return QModelIndex()
        return self._proxyModel.mapToSource(proxyIndex)

    def proxyIndexFromSource(self, sourceIndex: QModelIndex) -> QModelIndex:
        if not sourceIndex.isValid():
            return QModelIndex()
        return self._proxyModel.mapFromSource(sourceIndex)

    def sourceRowFromProxyRow(self, proxyRow: int) -> int:
        if not (0 <= proxyRow < self._proxyModel.rowCount()):
            return -1
        pidx = self._proxyModel.index(proxyRow, 0)
        sidx = self._proxyModel.mapToSource(pidx)
        return sidx.row() if sidx.isValid() else -1

    def proxyRowFromSourceRow(self, sourceRow: int) -> int:
        if not (0 <= sourceRow < self._sourceModel.rowCount()):
            return -1
        sidx = self._sourceModel.index(sourceRow, 0)
        pidx = self._proxyModel.mapFromSource(sidx)
        return pidx.row() if pidx.isValid() else -1

    def rowIdFromProxyRow(self, proxyRow: int) -> Any:
        srow = self.sourceRowFromProxyRow(proxyRow)
        if srow < 0:
            return None
        return self.rowIdFromSourceRow(srow)

    def rowIdFromSourceRow(self, sourceRow: int) -> Any:
        if isinstance(self._sourceModel, FluentDataGridModel):
            return self._sourceModel.rowIdAt(sourceRow)
        return sourceRow if 0 <= sourceRow < self._sourceModel.rowCount() else None

    def sourceRowById(self, rowId: Any) -> int:
        if isinstance(self._sourceModel, FluentDataGridModel):
            return self._sourceModel.rowIndexById(rowId)
        return int(rowId) if isinstance(rowId, int) and 0 <= rowId < self._sourceModel.rowCount() else -1

    def recordAtSourceRow(self, sourceRow: int) -> Optional[dict]:
        return self._requireGridModel().recordAt(sourceRow)

    def recordById(self, rowId: Any) -> Optional[dict]:
        return self._requireGridModel().recordById(rowId)

    # ------------------------------------------------------------------
    # Filtering
    # ------------------------------------------------------------------
    def filterText(self) -> str:
        return self._proxyModel.filterText()

    def setFilterText(self, text: str):
        text = "" if text is None else str(text)
        if self._searchEdit.text() != text:
            self._searchEdit.blockSignals(True)
            self._searchEdit.setText(text)
            self._searchEdit.blockSignals(False)
        self._proxyModel.setFilterText(text)
        self.filterChanged.emit(self._proxyModel.filterText())
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def setFilterColumns(self, keys: Optional[Sequence[str]]):
        self._proxyModel.setFilterColumns(keys)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def setFilterPredicate(self, predicate: Optional[Callable[[dict, Any], bool]]):
        self._proxyModel.setFilterPredicate(predicate)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def clearFilter(self):
        changed = bool(self._proxyModel.filterText()) or (self._proxyModel._filterPredicate is not None)
        if self._searchEdit.text():
            self._searchEdit.blockSignals(True)
            self._searchEdit.clear()
            self._searchEdit.blockSignals(False)
        self._proxyModel.setFilterPredicate(None)
        self._proxyModel.setFilterText("")
        if changed:
            self.filterChanged.emit("")
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def _onSearchTextChanged(self, text: str):
        self._proxyModel.setFilterText(text)
        self.filterChanged.emit(self._proxyModel.filterText())
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    # ------------------------------------------------------------------
    # Sorting
    # ------------------------------------------------------------------
    def sortColumnKey(self) -> str:
        return self._sortKey

    def sortOrder(self) -> Optional[Qt.SortOrder]:
        return self._sortOrder

    def _onHeaderSortRequested(self, logicalColumn: int, order):
        if isinstance(self._sourceModel, FluentDataGridModel):
            if self._sourceModel.isCheckColumn(logicalColumn):
                return
            spec = self._sourceModel.columnSpecForModelColumn(logicalColumn)
            if spec is None or not spec.sortable:
                return
            key = spec.key
        else:
            key = str(self._sourceModel.headerData(logicalColumn, Qt.Horizontal, Qt.DisplayRole) or logicalColumn)

        if order is None:
            self.clearSort()
        else:
            self._applySort(logicalColumn, key, order)

    def _applySort(self, modelColumn: int, key: str, order: Qt.SortOrder):
        self._sortKey = key
        self._sortOrder = order
        self._proxyModel.sort(modelColumn, order)
        self._header.setSortIndicator(modelColumn, order)
        self._clearSortBtn.setEnabled(True)
        self.sortChanged.emit(key, order)

    def sortBy(self, key: str, order: Qt.SortOrder = Qt.AscendingOrder) -> bool:
        if isinstance(self._sourceModel, FluentDataGridModel):
            mcol = self._sourceModel.modelColumnForKey(key)
            if mcol < 0:
                return False
            spec = self._sourceModel.columnSpecForModelColumn(mcol)
            if spec is None or not spec.sortable:
                return False
            self._applySort(mcol, key, order)
            return True
        for c in range(self._sourceModel.columnCount()):
            h = str(self._sourceModel.headerData(c, Qt.Horizontal, Qt.DisplayRole) or c)
            if h == key:
                self._applySort(c, key, order)
                return True
        return False

    def clearSort(self):
        self._sortKey = ""
        self._sortOrder = None
        self._proxyModel.sort(-1, Qt.AscendingOrder)
        self._header.setSortIndicator(-1, Qt.AscendingOrder)
        self._clearSortBtn.setEnabled(False)
        self.sortChanged.emit("", None)

    # ------------------------------------------------------------------
    # Batch checkbox & view selection (strictly mapped to source IDs)
    # ------------------------------------------------------------------
    def _onHeaderSelectAllToggled(self):
        if not isinstance(self._sourceModel, FluentDataGridModel) or not self._sourceModel.isCheckable():
            return
        vis_ids = self.visibleRowIds()
        if not vis_ids:
            return
        all_checked = all(self._sourceModel.isRowChecked(rid) for rid in vis_ids)
        current = set(self._sourceModel.checkedRowIds())
        if all_checked:
            current.difference_update(vis_ids)
        else:
            current.update(vis_ids)
        self._sourceModel.setCheckedIds(list(current))
        self._refreshHeaderCheckState()

    def visibleRowIds(self) -> List[Any]:
        ids = []
        for prow in range(self._proxyModel.rowCount()):
            rid = self.rowIdFromProxyRow(prow)
            if rid is not None:
                ids.append(rid)
        return ids

    def setRowChecked(self, rowId: Any, checked: bool) -> bool:
        ok = self._requireGridModel().setRowChecked(rowId, checked)
        self._refreshHeaderCheckState()
        return ok

    def isRowChecked(self, rowId: Any) -> bool:
        return self._requireGridModel().isRowChecked(rowId)

    def setCheckedIds(self, rowIds: Sequence[Any]):
        self._requireGridModel().setCheckedIds(rowIds)
        self._refreshHeaderCheckState()

    def selectAllVisible(self):
        model = self._requireGridModel()
        current = set(model.checkedRowIds())
        current.update(self.visibleRowIds())
        model.setCheckedIds(list(current))
        self._refreshHeaderCheckState()

    def clearChecked(self):
        self._requireGridModel().setCheckedIds([])
        self._refreshHeaderCheckState()

    def checkedRowIds(self) -> List[Any]:
        return self._requireGridModel().checkedRowIds()

    def checkedSourceRows(self) -> List[int]:
        return self._requireGridModel().checkedSourceRows()

    def checkedRecords(self) -> List[dict]:
        return self._requireGridModel().checkedRecords()

    def selectedSourceRows(self) -> List[int]:
        sel_model = self._tableView.selectionModel()
        if sel_model is None:
            return []
        rows: Set[int] = set()
        for pidx in sel_model.selectedRows():
            srow = self.sourceRowFromProxyRow(pidx.row())
            if srow >= 0:
                rows.add(srow)
        if not rows:
            for pidx in sel_model.selectedIndexes():
                srow = self.sourceRowFromProxyRow(pidx.row())
                if srow >= 0:
                    rows.add(srow)
        return sorted(rows)

    def selectedRowIds(self) -> List[Any]:
        return [self.rowIdFromSourceRow(r) for r in self.selectedSourceRows()]

    def selectedRecords(self) -> List[dict]:
        if not isinstance(self._sourceModel, FluentDataGridModel):
            return []
        out = []
        for srow in self.selectedSourceRows():
            rec = self._sourceModel.recordAt(srow)
            if rec is not None:
                out.append(rec)
        return out

    def currentRowId(self) -> Any:
        curr = self._tableView.currentIndex()
        if not curr.isValid():
            return None
        return self.rowIdFromProxyRow(curr.row())

    def currentRecord(self) -> Optional[dict]:
        rid = self.currentRowId()
        if rid is None or not isinstance(self._sourceModel, FluentDataGridModel):
            return None
        return self._sourceModel.recordById(rid)

    def selectRecordById(self, rowId: Any) -> bool:
        srow = self.sourceRowById(rowId)
        if srow < 0:
            return False
        prow = self.proxyRowFromSourceRow(srow)
        if prow < 0:
            return False
        first_col = 1 if (isinstance(self._sourceModel, FluentDataGridModel) and self._sourceModel.isCheckable() and self._sourceModel.columnCount() > 1) else 0
        pidx = self._proxyModel.index(prow, first_col)
        sel_model = self._tableView.selectionModel()
        if sel_model is not None:
            sel_model.clearSelection()
            sel_model.select(pidx, QItemSelectionModel.Select | QItemSelectionModel.Rows)
            sel_model.setCurrentIndex(pidx, QItemSelectionModel.NoUpdate)
        self._tableView.updateSelectedRows()
        self._tableView.scrollTo(pidx)
        return True

    def _refreshHeaderCheckState(self):
        if not isinstance(self._sourceModel, FluentDataGridModel) or not self._sourceModel.isCheckable():
            self._header.setHeaderCheckState(Qt.Unchecked)
            return
        vis_ids = self.visibleRowIds()
        if not vis_ids:
            self._header.setHeaderCheckState(Qt.Unchecked)
            return
        checked_count = sum(1 for rid in vis_ids if self._sourceModel.isRowChecked(rid))
        if checked_count == 0:
            self._header.setHeaderCheckState(Qt.Unchecked)
        elif checked_count == len(vis_ids):
            self._header.setHeaderCheckState(Qt.Checked)
        else:
            self._header.setHeaderCheckState(Qt.PartiallyChecked)

    # ------------------------------------------------------------------
    # State switching (loading / empty / no-results / content / error)
    # ------------------------------------------------------------------
    def setLoading(self, loading: bool):
        if loading:
            self._explicitState = ViewState.LOADING
        elif self._explicitState == ViewState.LOADING:
            self._explicitState = None
        self._refreshDisplayState()

    def setState(self, state: Union[ViewState, str], **kwargs):
        from .state_view import _normalizeState
        norm = _normalizeState(state)
        if norm == ViewState.CONTENT:
            self._explicitState = None
        else:
            self._explicitState = norm
        if norm != ViewState.CONTENT and kwargs:
            self._stateView.configureState(norm, **kwargs)
        self._refreshDisplayState()

    def viewState(self) -> ViewState:
        return self._stateView.state()

    def isNoResults(self) -> bool:
        return self._isNoResults

    def setRetryCallback(self, callback: Optional[Callable[[], None]]):
        self._stateView.setRetryCallback(callback)

    def _refreshDisplayState(self):
        if self._explicitState is not None:
            self._isNoResults = False
            self._stateView.setState(self._explicitState)
            return

        total = self._sourceModel.rowCount()
        visible = self._proxyModel.rowCount()
        if total == 0:
            self._isNoResults = False
            self._stateView.setState(ViewState.EMPTY)
        elif visible == 0:
            self._isNoResults = True
            self._contentStack.setCurrentWidget(self._noResultsView)
            self._stateView.setState(ViewState.CONTENT)
        else:
            self._isNoResults = False
            self._contentStack.setCurrentWidget(self._tableView)
            self._stateView.setState(ViewState.CONTENT)

    def _refreshFooter(self):
        total = self._sourceModel.rowCount()
        visible = self._proxyModel.rowCount()
        checked_n = len(self._sourceModel.checkedRowIds()) if isinstance(self._sourceModel, FluentDataGridModel) else 0
        sel_n = len(self.selectedSourceRows())
        if isinstance(self._sourceModel, FluentDataGridModel) and self._sourceModel.isCheckable():
            self._selectionSummaryLabel.setText(
                _loc_text(
                    self,
                    f"已勾选 {checked_n} 项 · 已选中 {sel_n} 项",
                    f"Checked {checked_n} · Selected {sel_n}",
                )
            )
        else:
            self._selectionSummaryLabel.setText(_loc_text(self, f"已选中 {sel_n} 项", f"Selected {sel_n}"))
        if visible != total:
            self._countSummaryLabel.setText(
                _loc_text(self, f"显示 {visible} / {total} 条", f"Showing {visible} / {total}")
            )
        else:
            self._countSummaryLabel.setText(_loc_text(self, f"共 {total} 条", f"{total} rows"))
        self._selectionSummaryLabel.setAccessibleName(_loc_text(self, "已选数量", "Selection summary"))
        self._countSummaryLabel.setAccessibleName(_loc_text(self, "记录数量", "Record count"))

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    def _onSourceCheckedChanged(self, ids: list):
        self._refreshHeaderCheckState()
        self._refreshFooter()
        self.checkedChanged.emit(list(ids))

    def _onSourceReset(self):
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def _onModelOrProxyChanged(self, *_args):
        self._tableView.updateSelectedRows()
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def _onProxyDataChanged(self, *_args):
        self._refreshHeaderCheckState()
        self._refreshFooter()

    def _onViewSelectionChanged(self, *_args):
        self._tableView.updateSelectedRows()
        self._refreshFooter()
        self.selectionChanged.emit()

    def _onViewCurrentRowChanged(self, current: QModelIndex, _previous: QModelIndex):
        if not current.isValid():
            self.currentRecordChanged.emit(None)
            return
        if isinstance(self._sourceModel, FluentDataGridModel):
            rid = self.rowIdFromProxyRow(current.row())
            rec = self._sourceModel.recordById(rid) if rid is not None else None
            self.currentRecordChanged.emit(rec)
        else:
            self.currentRecordChanged.emit(self.sourceRowFromProxyRow(current.row()))

    def _onViewDoubleClicked(self, proxyIndex: QModelIndex):
        if not proxyIndex.isValid():
            return
        if isinstance(self._sourceModel, FluentDataGridModel):
            if self._sourceModel.isCheckColumn(proxyIndex.column()):
                return
            rid = self.rowIdFromProxyRow(proxyIndex.row())
            self.rowDoubleClicked.emit(self._sourceModel.recordById(rid) if rid is not None else None)
        else:
            self.rowDoubleClicked.emit(self.sourceRowFromProxyRow(proxyIndex.row()))


__all__ = [
    # Historical public classes/enums/roles/helpers
    "RawValueRole",
    "SortValueRole",
    "RowIdRole",
    "StatusLevelRole",
    "ColumnTypeRole",
    "ColumnSpecRole",
    "DataColumnType",
    "DataColumn",
    "FluentDataGridModel",
    "FluentDataGridProxyModel",
    "DataGridDelegateBase",
    "DataGridTextDelegate",
    "DataGridNumberDelegate",
    "DataGridDateDelegate",
    "DataGridStatusDelegate",
    "FluentDataGrid",
    # Historical baseline re-exports (32106e2 wildcard compatibility)
    "Any",
    "Callable",
    "CheckBoxIcon",
    "CheckableMenu",
    "Decimal",
    "Dict",
    "EmptyState",
    "Enum",
    "FIF",
    "LineEdit",
    "List",
    "Mapping",
    "NumberBox",
    "Optional",
    "PushButton",
    "QAbstractItemDelegate",
    "QAbstractItemModel",
    "QAbstractItemView",
    "QAbstractTableModel",
    "QAction",
    "QBrush",
    "QColor",
    "QDate",
    "QDateTime",
    "QEvent",
    "QFont",
    "QHBoxLayout",
    "QHeaderView",
    "QIcon",
    "QItemSelection",
    "QItemSelectionModel",
    "QLabel",
    "QMenu",
    "QModelIndex",
    "QObject",
    "QPainter",
    "QPalette",
    "QPen",
    "QPoint",
    "QRect",
    "QRectF",
    "QSize",
    "QSortFilterProxyModel",
    "QStackedWidget",
    "QStyle",
    "QStyleOptionViewItem",
    "QStyledItemDelegate",
    "QTime",
    "QVBoxLayout",
    "QWidget",
    "Qt",
    "RoundMenu",
    "SearchLineEdit",
    "SemanticColor",
    "Sequence",
    "Set",
    "Signal",
    "SortableHeaderView",
    "StateView",
    "StatusLevel",
    "TableItemDelegate",
    "TableView",
    "ToolButton",
    "TransparentToolButton",
    "Tuple",
    "Union",
    "ViewState",
    "coerceNumericValue",
    "colorToQss",
    "dataclass",
    "date",
    "datetime",
    "designMetric",
    "designTokens",
    "field",
    "getFont",
    "isQtValid",
    "math",
    "semanticColor",
    "time",
    "valuesEqual",
]
