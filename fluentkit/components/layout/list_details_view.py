# coding:utf-8
"""M5 responsive ListDetailsView component with cross-breakpoint state preservation."""
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import QEvent, QObject, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractScrollArea,
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.config import qconfig
from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ..widgets.list_view import ListWidget
from ..widgets.state_view import EmptyState
from ._m5_utils import (
    Breakpoint,
    BreakpointInput,
    ResponsiveBreakpoints,
    findFirstFocusable,
    isQtValid,
    normalizeBreakpoints,
    safeDisconnect,
)

ITEM_ID_ROLE = Qt.UserRole + 101
ITEM_DATA_ROLE = Qt.UserRole + 102


class ListDetailsMode(Enum):
    """Effective display mode of ListDetailsView."""

    SIDE_BY_SIDE = "side_by_side"
    LIST_ONLY = "list_only"
    DETAIL_ONLY = "detail_only"


@dataclass
class ListDetailItem:
    """Normalized record for ListDetailsView built-in list mode."""

    id: Any
    title: str
    subtitle: str = ""
    data: Any = None


def _validateItemId(item_id: Any):
    if item_id is None:
        raise ValueError("列表项 id 不能为 None，以避免与未选中状态混淆。")
    try:
        hash(item_id)
    except TypeError as exc:
        raise ValueError(f"列表项 id 必须可哈希，收到 {type(item_id).__name__}。") from exc


def _coerceItem(raw: Any) -> ListDetailItem:
    if isinstance(raw, ListDetailItem):
        _validateItemId(raw.id)
        return raw
    if isinstance(raw, dict):
        if "id" in raw:
            item_id = raw["id"]
        elif "key" in raw:
            item_id = raw["key"]
        else:
            item_id = raw.get("title", "")
        _validateItemId(item_id)
        title = str(raw.get("title", raw.get("name", item_id)))
        subtitle = str(raw.get("subtitle", raw.get("description", "")))
        return ListDetailItem(id=item_id, title=title, subtitle=subtitle, data=raw)
    if isinstance(raw, tuple) and len(raw) >= 2:
        item_id, title = raw[0], str(raw[1])
        _validateItemId(item_id)
        subtitle = str(raw[2]) if len(raw) >= 3 else ""
        data = raw[3] if len(raw) >= 4 else None
        return ListDetailItem(id=item_id, title=title, subtitle=subtitle, data=data)
    text = str(raw)
    _validateItemId(text)
    return ListDetailItem(id=text, title=text, data=raw)


class ListDetailsView(QFrame):
    """Responsive master-detail view inspired by Windows 11 List-Details.

    Preserves selection, unsaved edits inside detail widgets, and scroll positions
    across COMPACT / MEDIUM / EXPANDED breakpoint switches without recreating widgets.
    """

    breakpointChanged = Signal(object)
    viewModeChanged = Signal(object)
    currentItemChanged = Signal(object, object)  # (item_id, item_data)
    detailOpened = Signal(object)  # (item_id)
    backRequested = Signal()

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        breakpoints: Optional[BreakpointInput] = None,
        singlePaneMaxWidth: Optional[int] = None,
        listWidth: Optional[int] = None,
        mediumListWidth: Optional[int] = None,
    ):
        super().__init__(parent)
        self._breakpoints = normalizeBreakpoints(breakpoints)
        self._singlePaneMaxWidth = int(singlePaneMaxWidth) if singlePaneMaxWidth is not None else None
        self._explicitListWidth = int(listWidth) if listWidth is not None else None
        self._explicitMediumListWidth = int(mediumListWidth) if mediumListWidth is not None else None

        self._currentBreakpoint: Optional[Breakpoint] = None
        self._currentMode: Optional[ListDetailsMode] = None
        self._narrowShowingDetail = False
        self._inSync = False
        self._pendingRestoreTimer: Optional[QTimer] = None
        self._savedListScroll: Tuple[int, int] = (0, 0)
        self._savedDetailScrolls: Dict[int, Tuple[int, int]] = {}
        self._suppressSelectionSignal = False

        # Item storage for built-in list mode
        self._items: List[ListDetailItem] = []
        self._currentItemId: Any = None

        # Detail widget storage
        self._detailWidget: Optional[QWidget] = None
        self._itemDetailWidgets: Dict[Any, QWidget] = {}
        self._factoryCachedIds: set = set()
        self._detailFactory: Optional[Callable[[Any, Any], QWidget]] = None

        # Build UI shell
        self._rootLayout = QVBoxLayout(self)
        self._rootLayout.setContentsMargins(0, 0, 0, 0)
        self._rootLayout.setSpacing(0)

        self._rootStack = QStackedWidget(self)
        self._rootLayout.addWidget(self._rootStack)

        # Side-by-side host (page 0)
        self._sideBySidePage = QWidget(self._rootStack)
        self._sideBySideLayout = QHBoxLayout(self._sideBySidePage)
        self._sideBySideLayout.setContentsMargins(0, 0, 0, 0)
        self._sideBySideLayout.setSpacing(0)

        # Single-pane host (page 1)
        self._singlePanePage = QWidget(self._rootStack)
        self._singlePaneLayout = QVBoxLayout(self._singlePanePage)
        self._singlePaneLayout.setContentsMargins(0, 0, 0, 0)
        self._singlePaneLayout.setSpacing(0)

        self._rootStack.addWidget(self._sideBySidePage)
        self._rootStack.addWidget(self._singlePanePage)

        # Reusable List Pane (reparented between side-by-side and single-pane)
        self._listPane = QFrame(self._sideBySidePage)
        self._listPane.setObjectName("listDetailsListPane")
        self._listPaneLayout = QVBoxLayout(self._listPane)
        self._listPaneLayout.setContentsMargins(0, 0, 0, 0)
        self._listPaneLayout.setSpacing(0)

        self._listHeaderWidget: Optional[QWidget] = None
        self._listStack = QStackedWidget(self._listPane)
        self._listPaneLayout.addWidget(self._listStack, 1)

        # Built-in list widget
        self._connectedBuiltInList: Optional[ListWidget] = None
        self._listWidget: QWidget = ListWidget(self._listStack)
        self._listWidget.setObjectName("listDetailsListWidget")
        self._listWidget.setFocusPolicy(Qt.StrongFocus)
        self._listWidget.setAccessibleName("列表项")
        self._bindBuiltInListSignals(self._listWidget)
        self._listWidget.installEventFilter(self)

        # Empty list state (M3 EmptyState)
        self._emptyListState = EmptyState(
            title="暂无数据",
            description="添加条目后将在此处显示列表内容",
            parent=self._listStack,
        )
        self._listStack.addWidget(self._listWidget)
        self._listStack.addWidget(self._emptyListState)
        self._listStack.setCurrentWidget(self._emptyListState)

        # Reusable Detail Pane (reparented between side-by-side and single-pane)
        self._detailPane = QFrame(self._sideBySidePage)
        self._detailPane.setObjectName("listDetailsDetailPane")
        self._detailPaneLayout = QVBoxLayout(self._detailPane)
        self._detailPaneLayout.setContentsMargins(0, 0, 0, 0)
        self._detailPaneLayout.setSpacing(0)

        # Detail header bar
        self._detailHeader = QFrame(self._detailPane)
        self._detailHeader.setObjectName("listDetailsDetailHeader")
        self._detailHeaderLayout = QHBoxLayout(self._detailHeader)
        self._detailHeaderLayout.setContentsMargins(10, 4, 10, 4)
        self._detailHeaderLayout.setSpacing(8)

        self._backBtn = QPushButton("← 返回", self._detailHeader)
        self._backBtn.setObjectName("listDetailsBackBtn")
        self._backBtn.setFocusPolicy(Qt.StrongFocus)
        self._backBtn.setAccessibleName("返回列表")
        self._backBtn.setToolTip("返回列表（Esc / Alt+Left）")
        # Wrap slot so QPushButton.clicked(bool checked=False) never overrides restoreFocus=True
        self._backBtn.clicked.connect(lambda _checked=False: self.showList(restoreFocus=True))
        self._backBtn.hide()

        self._detailTitleLabel = QLabel("", self._detailHeader)
        self._detailTitleLabel.setObjectName("listDetailsDetailTitle")

        self._detailHeaderActionsLayout = QHBoxLayout()
        self._detailHeaderActionsLayout.setContentsMargins(0, 0, 0, 0)
        self._detailHeaderActionsLayout.setSpacing(6)

        self._detailHeaderLayout.addWidget(self._backBtn)
        self._detailHeaderLayout.addWidget(self._detailTitleLabel, 1)
        self._detailHeaderLayout.addLayout(self._detailHeaderActionsLayout)
        self._detailPaneLayout.addWidget(self._detailHeader)

        # Detail body stack: index 0 = no-selection EmptyState, index 1+ = detail widgets
        self._detailStack = QStackedWidget(self._detailPane)
        self._noSelectionState = EmptyState(
            title="未选择项",
            description="请从左侧列表中选择一项以查看详情",
            parent=self._detailStack,
        )
        self._detailStack.addWidget(self._noSelectionState)
        self._detailStack.setCurrentWidget(self._noSelectionState)
        self._detailPaneLayout.addWidget(self._detailStack, 1)

        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()
        self._syncLayout(force=True)

    # ------------------------------------------------------------------
    # Configuration API
    # ------------------------------------------------------------------
    def breakpoints(self) -> ResponsiveBreakpoints:
        return self._breakpoints

    def setBreakpoints(
        self,
        compactMaxOrSpec: Union[BreakpointInput, int],
        mediumMax: Optional[int] = None,
    ):
        bp = (
            ResponsiveBreakpoints(int(compactMaxOrSpec), int(mediumMax))
            if mediumMax is not None
            else normalizeBreakpoints(compactMaxOrSpec)
        )
        if bp == self._breakpoints:
            return
        self._breakpoints = bp
        self._syncLayout(force=True)

    def setSinglePaneMaxWidth(self, width: Optional[int]):
        val = int(width) if width is not None else None
        if val == self._singlePaneMaxWidth:
            return
        self._singlePaneMaxWidth = val
        self._syncLayout(force=True)

    def singlePaneMaxWidth(self) -> Optional[int]:
        return self._singlePaneMaxWidth

    def setListWidths(self, expanded: Optional[int] = None, medium: Optional[int] = None):
        if expanded is not None:
            self._explicitListWidth = max(120, int(expanded))
        if medium is not None:
            self._explicitMediumListWidth = max(120, int(medium))
        self._syncLayout(force=True)

    def breakpoint(self) -> Breakpoint:
        return self._currentBreakpoint or self._computeBreakpoint()

    def viewMode(self) -> ListDetailsMode:
        return self._currentMode or self._resolveMode(self.breakpoint())

    def isNarrowMode(self) -> bool:
        return self._isSinglePaneWidth()

    def setListHeaderWidget(self, widget: Optional[QWidget]):
        if self._listHeaderWidget is not None and isQtValid(self._listHeaderWidget):
            self._listPaneLayout.removeWidget(self._listHeaderWidget)
            self._listHeaderWidget.setParent(None)
        self._listHeaderWidget = widget
        if widget is not None:
            self._listPaneLayout.insertWidget(0, widget)
            widget.show()

    def addDetailHeaderAction(self, widget: QWidget):
        self._detailHeaderActionsLayout.addWidget(widget)

    def backButton(self) -> QPushButton:
        return self._backBtn

    def emptyListState(self) -> EmptyState:
        return self._emptyListState

    def noSelectionState(self) -> EmptyState:
        return self._noSelectionState

    def setEmptyListText(self, title: str, description: str = ""):
        self._emptyListState.setTitle(title)
        self._emptyListState.setDescription(description)

    def setNoSelectionText(self, title: str, description: str = ""):
        self._noSelectionState.setTitle(title)
        self._noSelectionState.setDescription(description)

    # ------------------------------------------------------------------
    # List widget & item API
    # ------------------------------------------------------------------
    def listWidget(self) -> QWidget:
        return self._listWidget

    def setListWidget(self, widget: QWidget):
        """Inject a custom list widget (e.g. ListView, FluentDataGrid, custom QWidget)."""
        if widget is self._listWidget:
            return
        old = self._listWidget
        self._unbindBuiltInListSignals(old)
        if isQtValid(old):
            old.removeEventFilter(self)
            self._listStack.removeWidget(old)
            old.setParent(None)
        self._listWidget = widget
        if isinstance(widget, ListWidget):
            self._bindBuiltInListSignals(widget)
            if self._items and widget.count() == 0:
                self._rebuildBuiltInList()
                cur_idx = self.currentIndex()
                if cur_idx >= 0:
                    self._suppressSelectionSignal = True
                    try:
                        widget.setCurrentRow(cur_idx)
                    finally:
                        self._suppressSelectionSignal = False
        widget.installEventFilter(self)
        self._listStack.insertWidget(0, widget)
        self._listStack.setCurrentWidget(widget)

    def items(self) -> List[ListDetailItem]:
        return list(self._items)

    def itemCount(self) -> int:
        return len(self._items)

    def _pruneItemDetailCache(self, keepIds: set, *, dropAllFactory: bool = False):
        for cached_id in list(self._itemDetailWidgets.keys()):
            should_drop = (cached_id not in keepIds) or (dropAllFactory and cached_id in self._factoryCachedIds)
            if not should_drop:
                continue
            widget = self._itemDetailWidgets.pop(cached_id, None)
            self._factoryCachedIds.discard(cached_id)
            if widget is not None and isQtValid(widget):
                self._detailStack.removeWidget(widget)
                widget.deleteLater()

    def setItems(self, items: Sequence[Any], preserveSelection: bool = True):
        # Validate all incoming items upfront before mutating state
        new_items: List[ListDetailItem] = []
        seen_ids = set()
        for raw in items:
            entry = _coerceItem(raw)
            if entry.id in seen_ids:
                raise ValueError(f"列表项 id 必须唯一，发现重复 id: {entry.id!r}。")
            seen_ids.add(entry.id)
            new_items.append(entry)

        had_selection = self._currentItemId is not None
        prev_id = self._currentItemId if preserveSelection else None
        prev_scroll = self._captureScroll(self._listWidget) if preserveSelection else (0, 0)

        self._items = new_items
        # Drop stale detail widgets for removed IDs (and stale factory widgets when not preserving)
        self._pruneItemDetailCache(seen_ids, dropAllFactory=not preserveSelection)
        self._rebuildBuiltInList()

        if not self._items:
            self._currentItemId = None
            self._narrowShowingDetail = False
            self._detailTitleLabel.setText("")
            self._listStack.setCurrentWidget(self._emptyListState)
            self._detailStack.setCurrentWidget(self._noSelectionState)
            self._syncLayout(force=True)
            if had_selection or not preserveSelection:
                self.currentItemChanged.emit(None, None)
            return

        self._listStack.setCurrentWidget(self._listWidget)
        if prev_id is not None and self._findItemIndex(prev_id) >= 0:
            self.selectItem(prev_id, openDetailInNarrow=False)
            self._restoreScroll(self._listWidget, prev_scroll)
        else:
            self._currentItemId = None
            self._narrowShowingDetail = False
            self._detailTitleLabel.setText("")
            self._detailStack.setCurrentWidget(self._noSelectionState)
            self._syncLayout(force=True)
            if had_selection:
                self.currentItemChanged.emit(None, None)

    def addItem(self, item: Any):
        entry = _coerceItem(item)
        if self._findItemIndex(entry.id) >= 0:
            raise ValueError(f"列表项 id 必须唯一，发现重复 id: {entry.id!r}。")
        self._items.append(entry)
        if isinstance(self._listWidget, ListWidget):
            self._appendBuiltInListItem(entry)
        self._listStack.setCurrentWidget(self._listWidget)

    def removeItem(self, itemId: Any) -> bool:
        idx = self._findItemIndex(itemId)
        if idx < 0:
            return False
        prev_scroll = self._captureScroll(self._listWidget)
        self._items.pop(idx)
        removed_widget = self._itemDetailWidgets.pop(itemId, None)
        self._factoryCachedIds.discard(itemId)
        if removed_widget is not None and isQtValid(removed_widget):
            self._detailStack.removeWidget(removed_widget)
            removed_widget.deleteLater()
        self._rebuildBuiltInList()
        if not self._items:
            self._currentItemId = None
            self._narrowShowingDetail = False
            self._detailTitleLabel.setText("")
            self._listStack.setCurrentWidget(self._emptyListState)
            self._detailStack.setCurrentWidget(self._noSelectionState)
            self._syncLayout(force=True)
            self.currentItemChanged.emit(None, None)
        elif self._currentItemId == itemId:
            next_idx = min(idx, len(self._items) - 1)
            self.selectItem(self._items[next_idx].id, openDetailInNarrow=False)
            self._restoreScroll(self._listWidget, prev_scroll)
        elif self._currentItemId is not None:
            # Preserve surviving current row and scroll position in the built-in ListWidget
            new_idx = self._findItemIndex(self._currentItemId)
            if new_idx >= 0 and isinstance(self._listWidget, ListWidget):
                self._suppressSelectionSignal = True
                try:
                    self._listWidget.setCurrentRow(new_idx)
                finally:
                    self._suppressSelectionSignal = False
            self._restoreScroll(self._listWidget, prev_scroll)
        else:
            self._restoreScroll(self._listWidget, prev_scroll)
        return True

    def clearItems(self):
        self.setItems([], preserveSelection=False)

    def currentItemId(self) -> Any:
        return self._currentItemId

    def currentIndex(self) -> int:
        if self._currentItemId is None:
            return -1
        return self._findItemIndex(self._currentItemId)

    def currentItem(self) -> Optional[ListDetailItem]:
        idx = self.currentIndex()
        return self._items[idx] if 0 <= idx < len(self._items) else None

    def selectItem(self, itemId: Any, openDetailInNarrow: bool = False):
        idx = self._findItemIndex(itemId)
        if idx < 0:
            return
        entry = self._items[idx]
        changed = self._currentItemId != entry.id
        self._currentItemId = entry.id

        if isinstance(self._listWidget, ListWidget):
            self._suppressSelectionSignal = True
            try:
                self._listWidget.setCurrentRow(idx)
            finally:
                self._suppressSelectionSignal = False

        self._showDetailForEntry(entry)
        if changed:
            self.currentItemChanged.emit(entry.id, entry.data)

        if openDetailInNarrow and self.isNarrowMode():
            self.showDetail(focusDetail=True)

    def clearSelection(self):
        self._currentItemId = None
        if isinstance(self._listWidget, ListWidget):
            self._suppressSelectionSignal = True
            try:
                self._listWidget.clearSelection()
                self._listWidget.setCurrentRow(-1)
            finally:
                self._suppressSelectionSignal = False
        self._detailTitleLabel.setText("")
        self._detailStack.setCurrentWidget(self._noSelectionState)
        if self.isNarrowMode() and self._narrowShowingDetail:
            self._narrowShowingDetail = False
            self._syncLayout(force=True)
        self.currentItemChanged.emit(None, None)

    # ------------------------------------------------------------------
    # Detail widget API
    # ------------------------------------------------------------------
    def detailWidget(self) -> Optional[QWidget]:
        return self._detailWidget

    def setDetailWidget(self, widget: Optional[QWidget]):
        """Set a single reusable detail widget shared across items."""
        if widget is self._detailWidget:
            return
        if self._detailWidget is not None and isQtValid(self._detailWidget):
            self._detailStack.removeWidget(self._detailWidget)
            self._detailWidget.setParent(None)
        self._detailWidget = widget
        if widget is not None:
            self._detailStack.addWidget(widget)
            if self._currentItemId is not None:
                self._detailStack.setCurrentWidget(widget)

    def setItemDetailWidget(self, itemId: Any, widget: QWidget):
        """Register a dedicated detail widget for a specific item ID (preserves per-item edits & scroll)."""
        _validateItemId(itemId)
        old = self._itemDetailWidgets.get(itemId)
        if old is not None and old is not widget and isQtValid(old):
            self._detailStack.removeWidget(old)
            old.setParent(None)
        self._itemDetailWidgets[itemId] = widget
        self._factoryCachedIds.discard(itemId)
        if self._detailStack.indexOf(widget) < 0:
            self._detailStack.addWidget(widget)
        if self._currentItemId == itemId:
            self._detailStack.setCurrentWidget(widget)

    def itemDetailWidget(self, itemId: Any) -> Optional[QWidget]:
        return self._itemDetailWidgets.get(itemId)

    def setDetailFactory(self, factory: Optional[Callable[[Any, Any], QWidget]]):
        """Set a factory fn(itemId, itemData) -> QWidget cached per item ID."""
        self._detailFactory = factory

    def setDetailTitle(self, title: str):
        self._detailTitleLabel.setText(str(title))

    # ------------------------------------------------------------------
    # Narrow navigation
    # ------------------------------------------------------------------
    def showDetail(self, focusDetail: bool = True):
        """Enter detail pane (in narrow mode) and optionally move focus into detail."""
        if self._currentItemId is None:
            return
        self._captureAllScrolls()
        if self.isNarrowMode():
            was_detail = self._narrowShowingDetail
            self._narrowShowingDetail = True
            self._syncLayout(force=True)
            if not was_detail:
                self.detailOpened.emit(self._currentItemId)
        self._restoreAllScrolls()
        if focusDetail:
            target = findFirstFocusable(self._activeDetailWidget()) or self._backBtn
            if target is not None and isQtValid(target) and target.isVisible():
                target.setFocus(Qt.OtherFocusReason)

    def showList(self, restoreFocus: bool = True):
        """Return to list pane (in narrow mode) and restore focus to list."""
        self._captureAllScrolls()
        was_detail = self._narrowShowingDetail
        if self.isNarrowMode() and self._narrowShowingDetail:
            self._narrowShowingDetail = False
            self._syncLayout(force=True)
            if was_detail:
                self.backRequested.emit()
        self._restoreAllScrolls()
        if restoreFocus and isQtValid(self._listWidget) and self._listWidget.isVisible():
            self._listWidget.setFocus(Qt.OtherFocusReason)

    def hasDetailOpen(self) -> bool:
        return self.viewMode() == ListDetailsMode.DETAIL_ONLY

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _bindBuiltInListSignals(self, lw: ListWidget):
        if self._connectedBuiltInList is lw:
            return
        self._unbindBuiltInListSignals(self._connectedBuiltInList)
        lw.currentRowChanged.connect(self._onBuiltInRowChanged)
        lw.itemClicked.connect(self._onBuiltInItemClicked)
        lw.itemActivated.connect(self._onBuiltInItemActivated)
        self._connectedBuiltInList = lw

    def _unbindBuiltInListSignals(self, lw: Optional[QWidget]):
        if lw is None or not isQtValid(lw):
            if self._connectedBuiltInList is lw:
                self._connectedBuiltInList = None
            return
        if isinstance(lw, ListWidget):
            safeDisconnect(lw.currentRowChanged, self._onBuiltInRowChanged)
            safeDisconnect(lw.itemClicked, self._onBuiltInItemClicked)
            safeDisconnect(lw.itemActivated, self._onBuiltInItemActivated)
        if self._connectedBuiltInList is lw:
            self._connectedBuiltInList = None

    def _findItemIndex(self, itemId: Any) -> int:
        for i, entry in enumerate(self._items):
            if entry.id == itemId:
                return i
        return -1

    def _appendBuiltInListItem(self, entry: ListDetailItem):
        display = f"{entry.title}\n{entry.subtitle}" if entry.subtitle else entry.title
        item = QListWidgetItem(display)
        item.setData(ITEM_ID_ROLE, entry.id)
        item.setData(ITEM_DATA_ROLE, entry.data)
        self._listWidget.addItem(item)

    def _rebuildBuiltInList(self):
        if not isinstance(self._listWidget, ListWidget):
            return
        self._suppressSelectionSignal = True
        try:
            self._listWidget.clear()
            for entry in self._items:
                self._appendBuiltInListItem(entry)
        finally:
            self._suppressSelectionSignal = False

    def _onBuiltInRowChanged(self, row: int):
        if self._suppressSelectionSignal or not (0 <= row < len(self._items)):
            return
        entry = self._items[row]
        if entry.id == self._currentItemId:
            return
        self._currentItemId = entry.id
        self._showDetailForEntry(entry)
        self.currentItemChanged.emit(entry.id, entry.data)

    def _onBuiltInItemClicked(self, _item: QListWidgetItem):
        if self._suppressSelectionSignal:
            return
        row = self._listWidget.currentRow()
        if 0 <= row < len(self._items):
            entry = self._items[row]
            if self._currentItemId != entry.id:
                self._currentItemId = entry.id
                self._showDetailForEntry(entry)
                self.currentItemChanged.emit(entry.id, entry.data)
            if self.isNarrowMode():
                self.showDetail(focusDetail=True)

    def _onBuiltInItemActivated(self, _item: QListWidgetItem):
        if self._suppressSelectionSignal:
            return
        if self.isNarrowMode() and self._currentItemId is not None:
            self.showDetail(focusDetail=True)

    def _activeDetailWidget(self) -> Optional[QWidget]:
        cur = self._detailStack.currentWidget()
        return cur if cur is not self._noSelectionState else None

    def _showDetailForEntry(self, entry: ListDetailItem):
        self._detailTitleLabel.setText(entry.title)
        if entry.id in self._itemDetailWidgets:
            w = self._itemDetailWidgets[entry.id]
            if isQtValid(w):
                if self._detailStack.indexOf(w) < 0:
                    self._detailStack.addWidget(w)
                self._detailStack.setCurrentWidget(w)
                return
        if self._detailFactory is not None:
            w = self._detailFactory(entry.id, entry.data)
            if w is not None:
                self._itemDetailWidgets[entry.id] = w
                self._factoryCachedIds.add(entry.id)
                if self._detailStack.indexOf(w) < 0:
                    self._detailStack.addWidget(w)
                self._detailStack.setCurrentWidget(w)
                return
        if self._detailWidget is not None and isQtValid(self._detailWidget):
            self._detailStack.setCurrentWidget(self._detailWidget)
        else:
            self._detailStack.setCurrentWidget(self._noSelectionState)

    def _availableWidth(self) -> int:
        m = self.contentsMargins()
        return max(0, self.width() - m.left() - m.right())

    def _computeBreakpoint(self) -> Breakpoint:
        return self._breakpoints.classify(self._availableWidth())

    def _isSinglePaneWidth(self) -> bool:
        avail = self._availableWidth()
        if self._singlePaneMaxWidth is not None:
            return avail <= self._singlePaneMaxWidth
        return self._breakpoints.classify(avail) == Breakpoint.COMPACT

    def _resolveMode(self, bp: Breakpoint) -> ListDetailsMode:
        if self._isSinglePaneWidth():
            if self._narrowShowingDetail and self._currentItemId is not None:
                return ListDetailsMode.DETAIL_ONLY
            return ListDetailsMode.LIST_ONLY
        return ListDetailsMode.SIDE_BY_SIDE

    def _effectiveListWidth(self, bp: Breakpoint) -> int:
        avail = self._availableWidth()
        min_w = int(designMetric("listDetailsListMinWidth", widget=self, default=240))
        default_w = int(designMetric("listDetailsListWidth", widget=self, default=300))
        if bp == Breakpoint.MEDIUM:
            target = self._explicitMediumListWidth if self._explicitMediumListWidth is not None else max(min_w, int(default_w * 0.85))
        else:
            target = self._explicitListWidth if self._explicitListWidth is not None else default_w
        # Ensure detail pane always keeps meaningful space
        if avail > 0:
            max_allowed = max(min_w, int(avail * 0.48))
            target = min(target, max_allowed)
        return max(120, target)

    # ------------------------------------------------------------------
    # Scroll preservation across breakpoint switches
    # ------------------------------------------------------------------
    def _captureScroll(self, widget: Optional[QWidget]) -> Tuple[int, int]:
        if widget is None or not isQtValid(widget):
            return (0, 0)
        if isinstance(widget, QAbstractScrollArea):
            return (widget.verticalScrollBar().value(), widget.horizontalScrollBar().value())
        for child in widget.findChildren(QAbstractScrollArea):
            if isQtValid(child):
                return (child.verticalScrollBar().value(), child.horizontalScrollBar().value())
        return (0, 0)

    def _restoreScroll(self, widget: Optional[QWidget], pos: Tuple[int, int]):
        if widget is None or not isQtValid(widget):
            return
        v, h = pos
        target = widget if isinstance(widget, QAbstractScrollArea) else None
        if target is None:
            for child in widget.findChildren(QAbstractScrollArea):
                if isQtValid(child):
                    target = child
                    break
        if target is not None and isQtValid(target):
            target.verticalScrollBar().setValue(v)
            target.horizontalScrollBar().setValue(h)

    def _captureAllScrolls(self):
        self._savedListScroll = self._captureScroll(self._listWidget)
        self._savedDetailScrolls.clear()
        for i in range(self._detailStack.count()):
            w = self._detailStack.widget(i)
            if w is None or w is self._noSelectionState or not isQtValid(w):
                continue
            areas = [w] if isinstance(w, QAbstractScrollArea) else []
            areas.extend(a for a in w.findChildren(QAbstractScrollArea) if isQtValid(a))
            for area in areas:
                self._savedDetailScrolls[id(area)] = (
                    area.verticalScrollBar().value(),
                    area.horizontalScrollBar().value(),
                )

    def _restoreAllScrolls(self):
        self._restoreScroll(self._listWidget, self._savedListScroll)
        for i in range(self._detailStack.count()):
            w = self._detailStack.widget(i)
            if w is None or w is self._noSelectionState or not isQtValid(w):
                continue
            areas = [w] if isinstance(w, QAbstractScrollArea) else []
            areas.extend(a for a in w.findChildren(QAbstractScrollArea) if isQtValid(a))
            for area in areas:
                saved = self._savedDetailScrolls.get(id(area))
                if saved is not None:
                    area.verticalScrollBar().setValue(saved[0])
                    area.horizontalScrollBar().setValue(saved[1])

    def _scheduleScrollRestore(self):
        if self._pendingRestoreTimer is not None:
            self._pendingRestoreTimer.stop()
        else:
            self._pendingRestoreTimer = QTimer(self)
            self._pendingRestoreTimer.setSingleShot(True)
            self._pendingRestoreTimer.timeout.connect(self._restoreAllScrolls)
        self._pendingRestoreTimer.start(0)

    # ------------------------------------------------------------------
    # Layout transition
    # ------------------------------------------------------------------
    def _detachPane(self, pane: QWidget):
        self._sideBySideLayout.removeWidget(pane)
        self._singlePaneLayout.removeWidget(pane)

    def _applyMode(self, bp: Breakpoint, mode: ListDetailsMode):
        self._captureAllScrolls()
        if mode == ListDetailsMode.SIDE_BY_SIDE:
            self._backBtn.hide()
            lw = self._effectiveListWidth(bp)
            self._listPane.setMinimumWidth(min(lw, int(designMetric("listDetailsListMinWidth", widget=self, default=200))))
            self._listPane.setMaximumWidth(16777215)
            self._listPane.setFixedWidth(lw)
            # Check layout membership rather than parentWidget(), because initial panes
            # are constructed with _sideBySidePage as parent before being added to its layout.
            if self._sideBySideLayout.indexOf(self._listPane) < 0:
                self._detachPane(self._listPane)
                self._sideBySideLayout.insertWidget(0, self._listPane)
            if self._sideBySideLayout.indexOf(self._detailPane) < 0:
                self._detachPane(self._detailPane)
                self._sideBySideLayout.addWidget(self._detailPane, 1)
            self._listPane.show()
            self._detailPane.show()
            self._rootStack.setCurrentWidget(self._sideBySidePage)
        elif mode == ListDetailsMode.LIST_ONLY:
            self._backBtn.hide()
            self._listPane.setMinimumWidth(0)
            self._listPane.setMaximumWidth(16777215)
            if self._singlePaneLayout.indexOf(self._listPane) < 0:
                self._detachPane(self._listPane)
                self._singlePaneLayout.addWidget(self._listPane, 1)
            self._listPane.show()
            self._rootStack.setCurrentWidget(self._singlePanePage)
        else:  # DETAIL_ONLY
            self._backBtn.show()
            self._detailPane.setMinimumWidth(0)
            self._detailPane.setMaximumWidth(16777215)
            if self._singlePaneLayout.indexOf(self._detailPane) < 0:
                self._detachPane(self._detailPane)
                self._singlePaneLayout.addWidget(self._detailPane, 1)
            self._detailPane.show()
            self._rootStack.setCurrentWidget(self._singlePanePage)

        self._restoreAllScrolls()
        self._scheduleScrollRestore()

    def _syncLayout(self, force: bool = False):
        if self._inSync:
            return
        self._inSync = True
        try:
            bp = self._computeBreakpoint()
            bp_changed = bp != self._currentBreakpoint
            if bp_changed:
                self._currentBreakpoint = bp

            mode = self._resolveMode(bp)
            mode_changed = mode != self._currentMode
            if mode_changed:
                self._currentMode = mode

            if bp_changed or mode_changed or force:
                self._applyMode(bp, mode)

            if bp_changed:
                self.breakpointChanged.emit(bp)
            if mode_changed:
                self.viewModeChanged.emit(mode)
        finally:
            self._inSync = False

    def _applyDesignTokens(self):
        theme = qconfig.theme
        bg_base = colorToQss(semanticColor(SemanticColor.BG_BASE, theme=theme, widget=self))
        bg_surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, theme=theme, widget=self))
        bg_hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, theme=theme, widget=self))
        bg_pressed = colorToQss(semanticColor(SemanticColor.BG_PRESSED, theme=theme, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, theme=theme, widget=self))
        text = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, theme=theme, widget=self))
        focus_ring = colorToQss(semanticColor(SemanticColor.FOCUS_RING, theme=theme, widget=self))

        header_h = int(designMetric("listDetailsHeaderHeight", widget=self, default=42))
        focus_w = int(designMetric("focusRingWidth", widget=self, default=2))
        radius = int(designMetric("controlRadius", widget=self, default=4))
        self._detailHeader.setMinimumHeight(header_h)

        self.setStyleSheet(
            f"""
            ListDetailsView {{
                background: {bg_base};
            }}
            QFrame#listDetailsListPane {{
                background: {bg_surface};
                border-right: 1px solid {border};
            }}
            QFrame#listDetailsDetailPane {{
                background: {bg_base};
            }}
            QFrame#listDetailsDetailPane QScrollArea {{
                background: {bg_base};
                border: none;
            }}
            QFrame#listDetailsDetailPane QScrollArea > QWidget > QWidget {{
                background: {bg_base};
                color: {text};
            }}
            QFrame#listDetailsDetailPane QLabel {{
                color: {text};
                background: transparent;
            }}
            QFrame#listDetailsDetailHeader {{
                background: {bg_surface};
                border-bottom: 1px solid {border};
            }}
            QLabel#listDetailsDetailTitle {{
                color: {text};
                font-weight: 600;
                font-size: 14px;
            }}
            QPushButton#listDetailsBackBtn {{
                color: {text};
                background: transparent;
                border: 1px solid {border};
                border-radius: {radius}px;
                padding: 3px 10px;
            }}
            QPushButton#listDetailsBackBtn:hover {{
                background: {bg_hover};
            }}
            QPushButton#listDetailsBackBtn:pressed {{
                background: {bg_pressed};
            }}
            QPushButton#listDetailsBackBtn:focus {{
                border: {focus_w}px solid {focus_ring};
            }}
            """
        )

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._syncLayout(force=False)

    def showEvent(self, event):
        super().showEvent(event)
        self._syncLayout(force=True)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self._listWidget and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Right) and self.isNarrowMode():
                if self._currentItemId is not None:
                    self.showDetail(focusDetail=True)
                    return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        key = event.key()
        mods = event.modifiers()
        if self.viewMode() == ListDetailsMode.DETAIL_ONLY:
            if key == Qt.Key_Escape or (key == Qt.Key_Left and mods & Qt.AltModifier):
                self.showList(restoreFocus=True)
                event.accept()
                return
        super().keyPressEvent(event)
