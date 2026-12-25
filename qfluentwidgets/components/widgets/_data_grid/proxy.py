# coding:utf-8
"""Proxy model for FluentDataGrid handling typed sorting and row filtering."""
from typing import Any, Callable, Optional, Sequence, Set

from PySide6.QtCore import QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtWidgets import QWidget

from .model import FluentDataGridModel
from .types import RawValueRole, SortValueRole, _compareSortable


class FluentDataGridProxyModel(QSortFilterProxyModel):
    """Proxy model providing typed sorting, text filtering, custom predicate filtering, and sort reset."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._filterText = ""
        self._filterColumnKeys: Optional[Set[str]] = None
        self._filterPredicate: Optional[Callable[[dict, Any], bool]] = None
        self._sortColumn = -1
        self._sortOrder = Qt.AscendingOrder
        self.setDynamicSortFilter(True)
        self.setFilterCaseSensitivity(Qt.CaseInsensitive)

    def filterText(self) -> str:
        return self._filterText

    def _invalidateFilterCompat(self):
        if hasattr(self, "beginFilterChange") and hasattr(self, "endFilterChange"):
            self.beginFilterChange()
            direction = getattr(QSortFilterProxyModel, "Direction", None)
            if direction is not None:
                self.endFilterChange(direction.Rows)
            else:
                self.endFilterChange()
        else:
            self.invalidateFilter()

    def setFilterText(self, text: str):
        text = "" if text is None else str(text).strip()
        if text == self._filterText:
            return
        self._filterText = text
        self._invalidateFilterCompat()

    def setFilterColumns(self, keys: Optional[Sequence[str]]):
        new_set = set(keys) if keys is not None else None
        if new_set == self._filterColumnKeys:
            return
        self._filterColumnKeys = new_set
        self._invalidateFilterCompat()

    def setFilterPredicate(self, predicate: Optional[Callable[[dict, Any], bool]]):
        self._filterPredicate = predicate
        self._invalidateFilterCompat()

    def sort(self, column: int, order: Qt.SortOrder = Qt.AscendingOrder):
        self._sortColumn = int(column)
        self._sortOrder = order
        super().sort(column, order)

    def lessThan(self, source_left: QModelIndex, source_right: QModelIndex) -> bool:
        model = self.sourceModel()
        if model is None:
            return False

        left_val = model.data(source_left, SortValueRole)
        right_val = model.data(source_right, SortValueRole)
        if left_val is None and right_val is None and not isinstance(model, FluentDataGridModel):
            left_val = model.data(source_left, Qt.EditRole)
            right_val = model.data(source_right, Qt.EditRole)
            if left_val is None and right_val is None:
                left_val = model.data(source_left, Qt.DisplayRole)
                right_val = model.data(source_right, Qt.DisplayRole)

        descending = self._sortOrder == Qt.DescendingOrder
        return _compareSortable(left_val, right_val, descending)

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        model = self.sourceModel()
        if model is None:
            return False

        if self._filterPredicate is not None:
            if isinstance(model, FluentDataGridModel):
                rec = model.recordAt(source_row) or {}
                rid = model.rowIdAt(source_row)
            else:
                rec = {}
                rid = source_row
            try:
                if not bool(self._filterPredicate(rec, rid)):
                    return False
            except Exception:
                return False

        needle = self._filterText.lower()
        if not needle:
            return True

        col_count = model.columnCount(source_parent)
        is_grid_model = isinstance(model, FluentDataGridModel)
        for col in range(col_count):
            if is_grid_model:
                if model.isCheckColumn(col):
                    continue
                spec = model.columnSpecForModelColumn(col)
                if spec is None or not spec.filterable:
                    continue
                if self._filterColumnKeys is not None and spec.key not in self._filterColumnKeys:
                    continue
            idx = model.index(source_row, col, source_parent)
            display = model.data(idx, Qt.DisplayRole)
            if display is not None and needle in str(display).lower():
                return True
            if is_grid_model:
                raw = model.data(idx, RawValueRole)
                if raw is not None and needle in str(raw).lower():
                    return True
        return False
