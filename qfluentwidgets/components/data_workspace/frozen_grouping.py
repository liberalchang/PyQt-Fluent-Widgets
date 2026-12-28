# coding:utf-8
"""FrozenColumnTableView & GroupedDataModel for M14.4 C data extensions.

Provides:
- FrozenColumnTableView: synchronized left frozen columns + main scrollable table
  sharing the exact same QAbstractItemModel, QItemSelectionModel, and vertical scroll.
- GroupedDataModel: collapsible record grouping model preserving stable record IDs.
"""

from collections import OrderedDict
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from PySide6.QtCore import QAbstractItemModel, QEvent, QItemSelectionModel, QModelIndex, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QTableView,
    QWidget,
)

from ...common.design_tokens import SemanticColor, colorToQss, designTokens, semanticColor
from ..widgets.table_view import (
    _resolve_data_row_color,
    _resolve_effective_material,
    _resolve_surface_color,
    _subscribe_surface,
)


class _SyncedTableView(QTableView):
    """QTableView whose selectRow() selects through the shared QItemSelectionModel even with hidden columns."""

    def selectRow(self, row: int):
        model = self.model()
        sel_model = self.selectionModel()
        if model is None or sel_model is None or not (0 <= row < model.rowCount()):
            return
        idx = model.index(row, 0)
        sel_model.select(idx, QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows)
        sel_model.setCurrentIndex(idx, QItemSelectionModel.NoUpdate)


class FrozenColumnTableView(QWidget):
    """Dual QTableView keeping the leftmost N columns frozen with full sync."""

    selectionChanged = Signal()

    def __init__(
        self,
        model: Optional[QAbstractItemModel] = None,
        *,
        frozenColumnCount: int = 1,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._frozenColumnCount = max(0, int(frozenColumnCount))
        self._syncingScroll = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._frozenView = _SyncedTableView(self)
        self._frozenView.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._frozenView.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._frozenView.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._frozenView.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._frozenView.verticalHeader().hide()
        self._frozenView.setFocusPolicy(Qt.NoFocus)

        self._mainView = _SyncedTableView(self)
        self._mainView.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._mainView.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._mainView.verticalHeader().hide()
        self._mainView.horizontalHeader().setStretchLastSection(True)

        layout.addWidget(self._frozenView)
        layout.addWidget(self._mainView, 1)

        # Synchronize vertical scrolling bidirectionally
        self._mainView.verticalScrollBar().valueChanged.connect(self._syncFromMainScroll)
        self._frozenView.verticalScrollBar().valueChanged.connect(self._syncFromFrozenScroll)

        # Synchronize header resize & row heights
        self._frozenView.horizontalHeader().sectionResized.connect(self._updateFrozenGeometry)
        self._mainView.horizontalHeader().sectionResized.connect(self._syncColumnWidth)
        self._mainView.verticalHeader().sectionResized.connect(self._syncRowHeight)

        if model is not None:
            self.setModel(model)

        _subscribe_surface(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def showEvent(self, event):
        super().showEvent(event)
        _subscribe_surface(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event is not None and event.type() in (
            QEvent.Type.ParentChange,
            QEvent.Type.DynamicPropertyChange,
        ):
            if event.type() == QEvent.Type.ParentChange:
                _subscribe_surface(self, self._applyDesignTokens)
            self._applyDesignTokens()

    def _applyDesignTokens(self):
        hc = _resolve_effective_material(self) == "high_contrast"
        bg_c = _resolve_surface_color(self, "data", "normal")
        bg = colorToQss(bg_c)
        alt = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        border_tok = SemanticColor.BORDER_DEFAULT if hc else SemanticColor.BORDER_SUBTLE
        border = colorToQss(semanticColor(border_tok, widget=self))
        sep = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        hover_c = _resolve_data_row_color(
            self, is_selected=False, is_pressed=False, is_hover=True, is_alternate=False
        ) or semanticColor(SemanticColor.BG_HOVER, widget=self)
        sel_c = _resolve_data_row_color(
            self, is_selected=True, is_pressed=False, is_hover=False, is_alternate=False
        ) or semanticColor(SemanticColor.BG_SELECTED, widget=self)
        hover = colorToQss(hover_c)
        sel = colorToQss(sel_c)
        bw = 2 if hc else 1
        common_qss = (
            f"QTableView {{ background-color: {bg}; color: {fg}; gridline-color: {border};"
            f" border: {bw}px solid {border}; selection-background-color: {sel}; selection-color: {fg}; }}"
            f" QTableView QHeaderView::section {{ background-color: {alt}; color: {fg};"
            f" border: none; border-bottom: {bw}px solid {border}; border-right: 1px solid {border}; padding: 4px 8px; }}"
            f" QTableView::item:hover {{ background-color: {hover}; }}"
        )
        frozen_qss = (
            common_qss
            + f" QTableView {{ border-right: {max(bw, 1)}px solid {sep}; }}"
        )
        self._frozenView.setStyleSheet(frozen_qss)
        self._mainView.setStyleSheet(common_qss)

    def frozenView(self) -> QTableView:
        return self._frozenView

    def mainView(self) -> QTableView:
        return self._mainView

    def frozenColumnCount(self) -> int:
        return self._frozenColumnCount

    def setFrozenColumnCount(self, count: int):
        self._frozenColumnCount = max(0, int(count))
        self._applyColumnVisibility()
        self._updateFrozenGeometry()

    def setModel(self, model: QAbstractItemModel):
        self._mainView.setModel(model)
        self._frozenView.setModel(model)
        # Share the EXACT same selection model so selection is always unified!
        sel_model = self._mainView.selectionModel()
        if sel_model is not None:
            self._frozenView.setSelectionModel(sel_model)
            sel_model.selectionChanged.connect(lambda *_a: self.selectionChanged.emit())
        self._applyColumnVisibility()
        self._updateFrozenGeometry()

    def _applyColumnVisibility(self):
        model = self._mainView.model()
        if model is None:
            self._frozenView.hide()
            return
        col_count = model.columnCount()
        freeze = min(self._frozenColumnCount, col_count)
        self._frozenView.setVisible(freeze > 0)
        for c in range(col_count):
            is_frozen = c < freeze
            self._frozenView.setColumnHidden(c, not is_frozen)
            self._mainView.setColumnHidden(c, is_frozen)

    def _updateFrozenGeometry(self, *_args):
        model = self._mainView.model()
        if model is None or self._frozenColumnCount <= 0:
            self._frozenView.setFixedWidth(0)
            return
        freeze = min(self._frozenColumnCount, model.columnCount())
        total_w = sum(self._frozenView.columnWidth(c) for c in range(freeze))
        total_w += 2 * self._frozenView.frameWidth()
        self._frozenView.setFixedWidth(max(1, total_w))

    def _syncColumnWidth(self, col: int, _old: int, new: int):
        if col < self._frozenColumnCount:
            self._frozenView.setColumnWidth(col, new)
            self._updateFrozenGeometry()

    def _syncRowHeight(self, row: int, _old: int, new: int):
        self._frozenView.setRowHeight(row, new)

    def _syncFromMainScroll(self, value: int):
        if self._syncingScroll:
            return
        self._syncingScroll = True
        try:
            self._frozenView.verticalScrollBar().setValue(value)
        finally:
            self._syncingScroll = False

    def _syncFromFrozenScroll(self, value: int):
        if self._syncingScroll:
            return
        self._syncingScroll = True
        try:
            self._mainView.verticalScrollBar().setValue(value)
        finally:
            self._syncingScroll = False


class _GroupChildRef:
    """Persistent wrapper owned by _GroupNode so QModelIndex.internalPointer never dangles."""

    def __init__(self, group: "_GroupNode", row: int):
        self.group = group
        self.row = row


class _GroupNode:
    def __init__(self, key: Any, label: str, items: List[Mapping[str, Any]], row: int):
        self.key = key
        self.label = label
        self.items = items
        self.row = row
        self.childRefs: List[_GroupChildRef] = [_GroupChildRef(self, i) for i in range(len(items))]


class GroupedDataModel(QAbstractItemModel):
    """Two-level grouping QAbstractItemModel mapping flat records into collapsible groups."""

    def __init__(
        self,
        columns: Sequence[Tuple[str, str]],
        records: Sequence[Mapping[str, Any]],
        *,
        groupBy: str,
        idField: str = "id",
        groupLabelFormatter: Optional[Callable[[Any, int], str]] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._columns: List[Tuple[str, str]] = [(str(k), str(t)) for k, t in columns]
        self._groupBy = str(groupBy)
        self._idField = str(idField)
        self._groupLabelFormatter = groupLabelFormatter
        self._groups: List[_GroupNode] = []
        self._build_groups(records)

    def _build_groups(self, records: Sequence[Mapping[str, Any]]):
        buckets: "OrderedDict[Any, List[Mapping[str, Any]]]" = OrderedDict()
        for r in records:
            gk = r.get(self._groupBy, "未分组")
            buckets.setdefault(gk, []).append(dict(r))
        self._groups = []
        for idx, (gk, items) in enumerate(buckets.items()):
            label = (
                self._groupLabelFormatter(gk, len(items))
                if self._groupLabelFormatter is not None
                else f"{gk} ({len(items)})"
            )
            self._groups.append(_GroupNode(gk, label, items, idx))

    def setRecords(self, records: Sequence[Mapping[str, Any]], *, groupBy: Optional[str] = None):
        self.beginResetModel()
        if groupBy is not None:
            self._groupBy = str(groupBy)
        self._build_groups(records)
        self.endResetModel()

    def groupKeys(self) -> List[Any]:
        return [g.key for g in self._groups]

    def groupCount(self) -> int:
        return len(self._groups)

    def groupSize(self, groupKey: Any) -> int:
        for g in self._groups:
            if g.key == groupKey:
                return len(g.items)
        return 0

    def index(self, row: int, column: int, parent: QModelIndex = QModelIndex()) -> QModelIndex:
        if not self.hasIndex(row, column, parent):
            return QModelIndex()
        if not parent.isValid():
            if 0 <= row < len(self._groups):
                return self.createIndex(row, column, self._groups[row])
            return QModelIndex()
        ptr = parent.internalPointer()
        if isinstance(ptr, _GroupNode) and 0 <= row < len(ptr.childRefs):
            return self.createIndex(row, column, ptr.childRefs[row])
        return QModelIndex()

    def parent(self, index: QModelIndex) -> QModelIndex:
        if not index.isValid():
            return QModelIndex()
        ptr = index.internalPointer()
        if isinstance(ptr, _GroupChildRef):
            grp = ptr.group
            return self.createIndex(grp.row, 0, grp)
        return QModelIndex()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.column() > 0:
            return 0
        if not parent.isValid():
            return len(self._groups)
        ptr = parent.internalPointer()
        if isinstance(ptr, _GroupNode):
            return len(ptr.items)
        return 0

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self._columns)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None
        ptr = index.internalPointer()
        if isinstance(ptr, _GroupNode):
            if role == Qt.DisplayRole:
                return ptr.label if index.column() == 0 else ""
            if role == Qt.UserRole:
                return ptr.key
            return None
        if isinstance(ptr, _GroupChildRef):
            rec = ptr.group.items[ptr.row]
            key, _title = self._columns[index.column()]
            if role == Qt.DisplayRole:
                v = rec.get(key)
                return "" if v is None else str(v)
            if role == Qt.UserRole:
                return rec.get(self._idField, ptr.row)
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            if 0 <= section < len(self._columns):
                return self._columns[section][1]
        return None
