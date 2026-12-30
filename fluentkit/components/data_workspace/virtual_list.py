# coding:utf-8
"""VirtualListView: windowed LRU virtualized list view for 100,000+ records."""

from collections import OrderedDict
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ...common.design_tokens import SemanticColor, colorToQss, designTokens, semanticColor
from ..widgets.label import CaptionLabel
from ..widgets.list_view import ListView


RangeProviderFn = Callable[[int, int], Sequence[Mapping[str, Any]]]


class VirtualListModel(QAbstractListModel):
    """Virtual QAbstractListModel keeping only a bounded LRU window of pages resident."""

    pageFetched = Signal(int, int)  # page_index, item_count

    def __init__(
        self,
        totalCount: int,
        provider: RangeProviderFn,
        *,
        pageSize: int = 200,
        maxCachedPages: int = 4,
        labelField: str = "name",
        idField: str = "id",
        formatter: Optional[Callable[[Mapping[str, Any]], str]] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._totalCount = max(0, int(totalCount))
        self._provider = provider
        self._pageSize = max(1, int(pageSize))
        self._maxCachedPages = max(1, int(maxCachedPages))
        self._labelField = str(labelField)
        self._idField = str(idField)
        self._formatter = formatter
        self._pages: "OrderedDict[int, List[Mapping[str, Any]]]" = OrderedDict()
        self.fetchCount = 0

    def totalCount(self) -> int:
        return self._totalCount

    def setTotalCount(self, totalCount: int):
        self.beginResetModel()
        self._totalCount = max(0, int(totalCount))
        self._pages.clear()
        self.endResetModel()

    def clearCache(self):
        self._pages.clear()

    def residentPages(self) -> int:
        return len(self._pages)

    def residentItemCount(self) -> int:
        return sum(len(items) for items in self._pages.values())

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return self._totalCount

    def _ensure_page(self, page_idx: int) -> List[Mapping[str, Any]]:
        if page_idx in self._pages:
            self._pages.move_to_end(page_idx)
            return self._pages[page_idx]
        offset = page_idx * self._pageSize
        limit = min(self._pageSize, max(0, self._totalCount - offset))
        items = list(self._provider(offset, limit)) if limit > 0 else []
        self.fetchCount += 1
        self._pages[page_idx] = items
        while len(self._pages) > self._maxCachedPages:
            self._pages.popitem(last=False)
        self.pageFetched.emit(page_idx, len(items))
        return items

    def recordAt(self, row: int) -> Optional[Mapping[str, Any]]:
        if not (0 <= row < self._totalCount):
            return None
        page_idx, sub_idx = divmod(row, self._pageSize)
        page = self._ensure_page(page_idx)
        if 0 <= sub_idx < len(page):
            return page[sub_idx]
        return None

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None
        rec = self.recordAt(index.row())
        if rec is None:
            return None
        if role == Qt.DisplayRole:
            if self._formatter is not None:
                return str(self._formatter(rec))
            return str(rec.get(self._labelField, ""))
        if role == Qt.UserRole:
            return rec.get(self._idField, index.row())
        if role == Qt.UserRole + 1:
            return rec
        return None


class VirtualListView(QWidget):
    """High-scale virtualized list view wrapping Fluent ListView with uniform row heights."""

    currentItemChanged = Signal(object, object)  # itemId, record

    def __init__(
        self,
        totalCount: int,
        provider: RangeProviderFn,
        *,
        pageSize: int = 200,
        maxCachedPages: int = 4,
        labelField: str = "name",
        idField: str = "id",
        formatter: Optional[Callable[[Mapping[str, Any]], str]] = None,
        showFooter: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._model = VirtualListModel(
            totalCount=totalCount,
            provider=provider,
            pageSize=pageSize,
            maxCachedPages=maxCachedPages,
            labelField=labelField,
            idField=idField,
            formatter=formatter,
            parent=self,
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(4)

        self._listView = ListView(self)
        self._listView.setUniformItemSizes(True)
        self._listView.setModel(self._model)
        sel = self._listView.selectionModel()
        if sel is not None:
            sel.currentChanged.connect(self._onCurrentChanged)
        root.addWidget(self._listView, 1)

        self._footer = CaptionLabel(self)
        self._footer.setVisible(bool(showFooter))
        root.addWidget(self._footer)
        self._model.pageFetched.connect(lambda _p, _c: self._refreshFooter())
        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()
        self._refreshFooter()

    def _applyDesignTokens(self):
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self._footer.setStyleSheet(f"color: {sec}; background: transparent; padding: 2px 6px;")

    def view(self) -> ListView:
        return self._listView

    def model(self) -> VirtualListModel:
        return self._model

    def scrollToRow(self, row: int):
        if 0 <= row < self._model.rowCount():
            idx = self._model.index(row, 0)
            self._listView.scrollTo(idx)

    def selectRow(self, row: int) -> bool:
        if not (0 <= row < self._model.rowCount()):
            return False
        idx = self._model.index(row, 0)
        self._listView.setCurrentIndex(idx)
        self._listView.scrollTo(idx)
        return True

    def currentItemId(self) -> Any:
        idx = self._listView.currentIndex()
        return self._model.data(idx, Qt.UserRole) if idx.isValid() else None

    def _onCurrentChanged(self, current: QModelIndex, _prev: QModelIndex):
        if not current.isValid():
            self.currentItemChanged.emit(None, None)
            return
        self.currentItemChanged.emit(
            self._model.data(current, Qt.UserRole),
            self._model.data(current, Qt.UserRole + 1),
        )

    def _refreshFooter(self):
        self._footer.setText(
            f"共 {self._model.totalCount()} 条 · 驻留 {self._model.residentPages()} 页"
            f"（{self._model.residentItemCount()} 项）"
        )
