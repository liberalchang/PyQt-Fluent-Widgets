# coding:utf-8
"""M5 responsive layout components: AdaptiveLayout, AdaptiveGridLayout, AdaptivePanel."""
from enum import Enum
from typing import Dict, List, Optional, Tuple, Union
import weakref

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLayout,
    QLayoutItem,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QWidgetItem,
    QLabel,
)

from ...common.config import Theme, qconfig
from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ._m5_utils import (
    Breakpoint,
    BreakpointInput,
    ResponsiveBreakpoints,
    findFirstFocusable,
    isQtValid,
    normalizeBreakpoints,
    safeDisconnect,
)


class AdaptiveLayoutMode(Enum):
    """Layout strategy for AdaptiveLayout at each breakpoint."""

    AUTO = "auto"
    ROW = "row"
    GRID = "grid"
    STACK = "stack"


class AdaptivePanelMode(Enum):
    """Effective presentation mode for AdaptivePanel."""

    SIDE_BY_SIDE = "side_by_side"
    CONTRACTED = "contracted"
    COLLAPSED = "collapsed"
    DRAWER = "drawer"
    SINGLE_PAGE = "single_page"


class AdaptivePanelCompactMode(Enum):
    """Presentation mode used by AdaptivePanel at COMPACT breakpoint."""

    DRAWER = "drawer"
    SINGLE_PAGE = "single_page"


class AdaptivePanelMediumMode(Enum):
    """Presentation mode used by AdaptivePanel at MEDIUM breakpoint."""

    CONTRACT = "contract"
    COLLAPSE = "collapse"
    DRAWER = "drawer"


def _itemWidget(item: Optional[QLayoutItem]) -> Optional[QWidget]:
    if item is None:
        return None
    try:
        return item.widget()
    except RuntimeError:
        return None


def _itemIsVisible(item: QLayoutItem, isTight: bool) -> bool:
    if not isTight:
        return True
    w = _itemWidget(item)
    if w is None:
        return not item.isEmpty()
    if not isQtValid(w):
        return False
    # Use isHidden() when parent is not yet shown so pre-show visibility checks stay accurate.
    parent = w.parentWidget()
    if parent is not None and not parent.isVisible():
        return not w.isHidden()
    return w.isVisible()


class _ResponsiveLayoutBase(QLayout):
    """Common responsive QLayout base managing breakpoints, filters, and M2 spacing."""

    breakpointChanged = Signal(object)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        breakpoints: Optional[BreakpointInput] = None,
        isTight: bool = True,
    ):
        super().__init__(parent)
        self._items: List[QLayoutItem] = []
        self._breakpoints: ResponsiveBreakpoints = normalizeBreakpoints(breakpoints)
        self._currentBreakpoint: Optional[Breakpoint] = None
        self._isTight = bool(isTight)
        self._hSpacing: Optional[int] = None
        self._vSpacing: Optional[int] = None
        self._useTokenSpacing = True
        self._lastSignature = None
        self._inLayout = False
        self._pendingRelayoutTimer: Optional[QTimer] = None
        self._parentFilterTarget: Optional[QWidget] = None
        self._tokenHostRef = None
        self._bindParentFilter(parent)
        self._bindTokenHost(parent)

    # ------------------------------------------------------------------
    # Breakpoints & spacing
    # ------------------------------------------------------------------
    def breakpoints(self) -> ResponsiveBreakpoints:
        return self._breakpoints

    def setBreakpoints(
        self,
        compactMaxOrSpec: Union[BreakpointInput, int],
        mediumMax: Optional[int] = None,
    ):
        if mediumMax is not None:
            bp = ResponsiveBreakpoints(int(compactMaxOrSpec), int(mediumMax))
        else:
            bp = normalizeBreakpoints(compactMaxOrSpec)
        if bp == self._breakpoints:
            return
        self._breakpoints = bp
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def currentBreakpoint(self) -> Breakpoint:
        if self._currentBreakpoint is not None:
            return self._currentBreakpoint
        return self._breakpoints.classify(self._availableWidthForRect(self.geometry()))

    def isTight(self) -> bool:
        return self._isTight

    def setTight(self, tight: bool):
        tight = bool(tight)
        if tight == self._isTight:
            return
        self._isTight = tight
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def horizontalSpacing(self) -> int:
        if self._hSpacing is not None:
            return self._hSpacing
        if self._useTokenSpacing:
            return int(designMetric("adaptiveGutter", widget=self.parentWidget(), default=12))
        s = super().spacing()
        return s if s >= 0 else 8

    def setHorizontalSpacing(self, spacing: int):
        val = max(0, int(spacing))
        if self._hSpacing == val:
            return
        self._hSpacing = val
        self._useTokenSpacing = False
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def verticalSpacing(self) -> int:
        if self._vSpacing is not None:
            return self._vSpacing
        if self._useTokenSpacing:
            return int(designMetric("adaptiveGutter", widget=self.parentWidget(), default=12))
        s = super().spacing()
        return s if s >= 0 else 8

    def setVerticalSpacing(self, spacing: int):
        val = max(0, int(spacing))
        if self._vSpacing == val:
            return
        self._vSpacing = val
        self._useTokenSpacing = False
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def setSpacing(self, spacing: int):
        val = max(0, int(spacing))
        super().setSpacing(val)
        if self._hSpacing == val and self._vSpacing == val and not self._useTokenSpacing:
            return
        self._hSpacing = val
        self._vSpacing = val
        self._useTokenSpacing = False
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def resetSpacingToTokens(self):
        """Re-enable M2 design token spacing (adaptiveGutter)."""
        self._hSpacing = None
        self._vSpacing = None
        self._useTokenSpacing = True
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    # ------------------------------------------------------------------
    # QLayout item management (standard Qt ownership contract)
    # ------------------------------------------------------------------
    def addItem(self, item: QLayoutItem):
        if item is None:
            return
        self._items.append(item)
        w = _itemWidget(item)
        if w is not None:
            self._installWidgetFilter(w)
        self._resetSignature()
        self.invalidate()

    def insertItem(self, index: int, item: QLayoutItem):
        if item is None:
            return
        idx = max(0, min(int(index), len(self._items)))
        self._items.insert(idx, item)
        w = _itemWidget(item)
        if w is not None:
            self._installWidgetFilter(w)
        self._resetSignature()
        self.invalidate()

    def addWidget(self, w: QWidget):
        if w is None:
            return
        for item in self._items:
            if _itemWidget(item) is w:
                return
        super().addWidget(w)

    def insertWidget(self, index: int, w: QWidget):
        if w is None:
            return
        for item in self._items:
            if _itemWidget(item) is w:
                return
        self.addChildWidget(w)
        self.insertItem(index, QWidgetItem(w))

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> Optional[QLayoutItem]:
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> Optional[QLayoutItem]:
        if not (0 <= index < len(self._items)):
            return None
        item = self._items.pop(index)
        w = _itemWidget(item)
        if w is not None and isQtValid(w):
            try:
                w.removeEventFilter(self)
            except RuntimeError:
                pass
            self._onWidgetRemoved(w)
        self._resetSignature()
        self.invalidate()
        self._scheduleRelayout()
        return item

    def removeWidget(self, widget: QWidget):
        for i, item in enumerate(self._items):
            if _itemWidget(item) is widget:
                taken = self.takeAt(i)
                if taken is not None:
                    del taken
                self._relayoutNow()
                return

    def removeAllWidgets(self):
        """Detach all items from the layout without deleting their widgets."""
        while self._items:
            taken = self.takeAt(0)
            if taken is not None:
                del taken
        self._relayoutNow()

    def takeAllWidgets(self):
        """Detach all items from the layout and schedule widget deletion."""
        while self._items:
            taken = self.takeAt(0)
            w = _itemWidget(taken)
            if w is not None and isQtValid(w):
                w.deleteLater()
            if taken is not None:
                del taken
        self._relayoutNow()

    def _onWidgetRemoved(self, widget: QWidget):
        pass

    # ------------------------------------------------------------------
    # Event filtering & token subscription lifecycle
    # ------------------------------------------------------------------
    def _installWidgetFilter(self, w: QWidget):
        if isQtValid(w):
            try:
                w.removeEventFilter(self)
                w.installEventFilter(self)
            except RuntimeError:
                pass
            l_ref = weakref.ref(self)
            w_id = id(w)

            def _onWidgetDestroyed(_obj=None, wid=w_id):
                lay = l_ref()
                if lay is None or not isQtValid(lay):
                    return
                for i in range(len(lay._items) - 1, -1, -1):
                    it = lay._items[i]
                    try:
                        iw = it.widget()
                    except RuntimeError:
                        iw = None
                    if iw is None or id(iw) == wid or not isQtValid(iw):
                        lay._items.pop(i)
                        lay._onDestroyedItemId(wid)
                        lay._resetSignature()
                lay.invalidate()
                lay._scheduleRelayout()

            try:
                w.destroyed.connect(_onWidgetDestroyed)
            except (RuntimeError, TypeError, AttributeError):
                pass
        if self._parentFilterTarget is None:
            pw = self.parentWidget()
            if pw is not None:
                self._bindParentFilter(pw)
                self._bindTokenHost(pw)

    def _onDestroyedItemId(self, widgetId: int):
        pass

    def _bindParentFilter(self, parent: Optional[QWidget]):
        old = self._parentFilterTarget
        if old is parent:
            return
        if old is not None and isQtValid(old):
            try:
                old.removeEventFilter(self)
            except RuntimeError:
                pass
        self._parentFilterTarget = parent if isinstance(parent, QWidget) and isQtValid(parent) else None
        if self._parentFilterTarget is not None:
            try:
                self._parentFilterTarget.installEventFilter(self)
            except RuntimeError:
                pass

    def _bindTokenHost(self, parent: Optional[QWidget]):
        old = self._tokenHostRef() if self._tokenHostRef is not None else None
        if old is parent:
            return
        if old is not None and isQtValid(old):
            designTokens.unsubscribe(old, self._onTokensChanged)
        if isinstance(parent, QWidget) and isQtValid(parent):
            self._tokenHostRef = weakref.ref(parent)
            designTokens.subscribe(parent, self._onTokensChanged)
        else:
            self._tokenHostRef = None

    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def _syncParentIfChanged(self):
        pw = self.parentWidget()
        if pw is not self._parentFilterTarget:
            self._bindParentFilter(pw)
            self._bindTokenHost(pw)
            self._resetSignature()

    def _scheduleRelayout(self):
        if not isQtValid(self):
            return
        if self._pendingRelayoutTimer is None:
            self._pendingRelayoutTimer = QTimer(self)
            self._pendingRelayoutTimer.setSingleShot(True)
            self._pendingRelayoutTimer.timeout.connect(self._onScheduledRelayout)
        if not self._pendingRelayoutTimer.isActive():
            self._pendingRelayoutTimer.start(0)

    def _onScheduledRelayout(self):
        if not isQtValid(self):
            return
        self._resetSignature()
        self._relayoutNow()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if not isQtValid(self):
            return False
        etype = event.type()
        if etype == QEvent.Type.ParentChange:
            self._syncParentIfChanged()
            self.invalidate()
            self._scheduleRelayout()
        elif etype in (
            QEvent.Type.Show,
            QEvent.Type.Hide,
            QEvent.Type.ShowToParent,
            QEvent.Type.HideToParent,
        ):
            self._resetSignature()
            self.invalidate()
            self._scheduleRelayout()
        elif etype == QEvent.Type.LayoutRequest:
            self._resetSignature()
            if obj is self._parentFilterTarget:
                self._scheduleRelayout()
        return super().eventFilter(obj, event)

    # ------------------------------------------------------------------
    # Geometry helpers
    # ------------------------------------------------------------------
    def _resetSignature(self):
        self._lastSignature = None

    def invalidate(self):
        self._resetSignature()
        super().invalidate()

    def _availableWidthForRect(self, rect: QRect) -> int:
        m = self.contentsMargins()
        return max(0, rect.width() - m.left() - m.right())

    def _visibleItems(self) -> List[QLayoutItem]:
        # Re-check live visibility state; never rely solely on stale cached flags
        return [it for it in self._items if _itemIsVisible(it, self._isTight)]

    def _updateBreakpoint(self, availWidth: int) -> Breakpoint:
        bp = self._breakpoints.classify(availWidth)
        if bp != self._currentBreakpoint:
            self._currentBreakpoint = bp
            self.breakpointChanged.emit(bp)
        return bp

    def _relayoutNow(self):
        if self._inLayout or not isQtValid(self):
            return
        rect = self.geometry()
        if rect.isValid() and rect.width() > 0:
            self._applyLayout(rect, force=True)

    def _buildSignature(self, rect: QRect, visible: List[QLayoutItem]):
        m = self.contentsMargins()
        item_sig = tuple(
            (
                id(it),
                it.sizeHint().width(),
                it.sizeHint().height(),
                it.minimumSize().width(),
                it.minimumSize().height(),
                it.hasHeightForWidth(),
            )
            for it in visible
        )
        return (
            rect.x(),
            rect.y(),
            rect.width(),
            rect.height(),
            m.left(),
            m.top(),
            m.right(),
            m.bottom(),
            self.horizontalSpacing(),
            self.verticalSpacing(),
            self._isTight,
            self._breakpoints,
            item_sig,
        )

    def _extraSignature(self):
        return ()

    def _computeGeometry(self, rect: QRect, move: bool) -> int:
        raise NotImplementedError

    def _applyLayout(self, rect: QRect, force: bool = False):
        if self._inLayout:
            return
        self._syncParentIfChanged()
        visible = self._visibleItems()
        sig = (self._buildSignature(rect, visible), self._extraSignature())
        if not force and sig == self._lastSignature:
            return
        self._inLayout = True
        try:
            self._lastSignature = sig
            avail = self._availableWidthForRect(rect)
            self._updateBreakpoint(avail)
            self._computeGeometry(rect, move=True)
        finally:
            self._inLayout = False

    def setGeometry(self, rect: QRect):
        super().setGeometry(rect)
        self._applyLayout(rect, force=False)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._computeGeometry(QRect(0, 0, max(0, int(width)), 0), move=False)

    def expandingDirections(self) -> Qt.Orientations:
        return Qt.Horizontal

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        # Use single-item max minimum width so enclosing windows can shrink
        # cleanly across MEDIUM and COMPACT breakpoints.
        maxW = 0
        maxH = 0
        for item in self._visibleItems():
            ms = item.minimumSize()
            maxW = max(maxW, ms.width())
            maxH = max(maxH, ms.height())
        m = self.contentsMargins()
        return QSize(maxW + m.left() + m.right(), maxH + m.top() + m.bottom())

    def __del__(self):
        # Defensive cleanup if garbage-collected without explicit parent teardown
        try:
            if self._tokenHostRef is not None:
                host = self._tokenHostRef()
                if host is not None and isQtValid(host):
                    designTokens.unsubscribe(host, self._onTokensChanged)
        except Exception:
            pass


class AdaptiveLayout(_ResponsiveLayoutBase):
    """Responsive layout switching between side-by-side row, contracted grid, and vertical stack.

    Default breakpoints (available logical width):
      - COMPACT (0-640):     single-column vertical stack
      - MEDIUM (641-1007):   2-column contracted layout
      - EXPANDED (>=1008):   side-by-side row honoring stretch factors
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        breakpoints: Optional[BreakpointInput] = None,
        isTight: bool = True,
    ):
        super().__init__(parent=parent, breakpoints=breakpoints, isTight=isTight)
        self._modeByBreakpoint: Dict[Breakpoint, AdaptiveLayoutMode] = {
            Breakpoint.COMPACT: AdaptiveLayoutMode.STACK,
            Breakpoint.MEDIUM: AdaptiveLayoutMode.GRID,
            Breakpoint.EXPANDED: AdaptiveLayoutMode.ROW,
        }
        self._mediumColumns = 2
        self._stretches: Dict[int, int] = {}

    def setBreakpointMode(self, breakpoint: Breakpoint, mode: AdaptiveLayoutMode):
        if not isinstance(breakpoint, Breakpoint):
            raise TypeError(f"Expected Breakpoint, got {type(breakpoint).__name__}")
        if not isinstance(mode, AdaptiveLayoutMode):
            raise TypeError(f"Expected AdaptiveLayoutMode, got {type(mode).__name__}")
        if self._modeByBreakpoint.get(breakpoint) == mode:
            return
        self._modeByBreakpoint[breakpoint] = mode
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def breakpointMode(self, breakpoint: Breakpoint) -> AdaptiveLayoutMode:
        return self._modeByBreakpoint[breakpoint]

    def setMediumColumns(self, columns: int):
        cols = max(1, int(columns))
        if cols == self._mediumColumns:
            return
        self._mediumColumns = cols
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def mediumColumns(self) -> int:
        return self._mediumColumns

    def setItemStretch(self, target: Union[QWidget, int], stretch: int):
        s = max(0, int(stretch))
        if isinstance(target, int):
            item = self.itemAt(target)
            w = _itemWidget(item)
            if w is None:
                return
            key = id(w)
        else:
            key = id(target)
        if self._stretches.get(key) == s:
            return
        self._stretches[key] = s
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def itemStretch(self, target: Union[QWidget, int]) -> int:
        if isinstance(target, int):
            item = self.itemAt(target)
            w = _itemWidget(item)
            return self._stretches.get(id(w), 1) if w is not None else 1
        return self._stretches.get(id(target), 1)

    def _onWidgetRemoved(self, widget: QWidget):
        self._stretches.pop(id(widget), None)

    def _onDestroyedItemId(self, widgetId: int):
        self._stretches.pop(widgetId, None)

    def _extraSignature(self):
        return (
            tuple(sorted((bp.value, m.value) for bp, m in self._modeByBreakpoint.items())),
            self._mediumColumns,
            tuple(sorted(self._stretches.items())),
        )

    def _resolveMode(self, bp: Breakpoint) -> AdaptiveLayoutMode:
        mode = self._modeByBreakpoint.get(bp, AdaptiveLayoutMode.AUTO)
        if mode == AdaptiveLayoutMode.AUTO:
            if bp == Breakpoint.COMPACT:
                return AdaptiveLayoutMode.STACK
            if bp == Breakpoint.MEDIUM:
                return AdaptiveLayoutMode.GRID
            return AdaptiveLayoutMode.ROW
        return mode

    def _itemHeightForWidth(self, item: QLayoutItem, width: int) -> int:
        w = max(0, width)
        h = item.heightForWidth(w) if item.hasHeightForWidth() else item.sizeHint().height()
        minH = item.minimumSize().height()
        maxH = item.maximumSize().height()
        h = max(minH, h)
        if maxH > 0:
            h = min(maxH, h)
        return max(0, h)

    def _distributeRowWidths(self, items: List[QLayoutItem], availWidth: int, spaceX: int) -> List[int]:
        n = len(items)
        if n == 0:
            return []
        usable = max(0, availWidth - max(0, n - 1) * spaceX)
        stretches = []
        mins = []
        maxs = []
        for it in items:
            w = _itemWidget(it)
            st = self._stretches.get(id(w), 1) if w is not None else 1
            stretches.append(max(1, st) if st > 0 else 1)
            mins.append(max(0, it.minimumSize().width()))
            mx = it.maximumSize().width()
            maxs.append(mx if mx > 0 else 16777215)

        total_min = sum(mins)
        if usable <= total_min:
            # Share proportionally or honor minimums cleanly without negative widths
            if total_min == 0:
                return [0] * n
            return [max(0, int(usable * m / total_min)) for m in mins]

        widths = list(mins)
        remaining = usable - total_min
        active = list(range(n))
        while remaining > 0 and active:
            total_st = sum(stretches[i] for i in active)
            progressed = False
            next_active = []
            allocated = 0
            for idx_pos, i in enumerate(active):
                cap = max(0, maxs[i] - widths[i])
                if cap == 0:
                    continue
                if idx_pos == len(active) - 1:
                    share = remaining - allocated
                else:
                    share = (remaining * stretches[i]) // total_st
                give = min(cap, max(0, share))
                if give > 0:
                    widths[i] += give
                    allocated += give
                    progressed = True
                if widths[i] < maxs[i]:
                    next_active.append(i)
            remaining -= allocated
            if not progressed or allocated == 0:
                # Distribute leftover 1px rounding to active items
                if next_active and remaining > 0:
                    for i in list(next_active):
                        if remaining <= 0:
                            break
                        if widths[i] < maxs[i]:
                            widths[i] += 1
                            remaining -= 1
                break
            active = next_active
        return widths

    def _computeGeometry(self, rect: QRect, move: bool) -> int:
        m = self.contentsMargins()
        spaceX = self.horizontalSpacing()
        spaceY = self.verticalSpacing()
        avail = max(0, rect.width() - m.left() - m.right())
        left = rect.x() + m.left()
        top = rect.y() + m.top()

        visible = self._visibleItems()
        if not visible:
            return m.top() + m.bottom()

        bp = self._breakpoints.classify(avail)
        mode = self._resolveMode(bp)
        y = top

        if mode == AdaptiveLayoutMode.STACK:
            for idx, item in enumerate(visible):
                h = self._itemHeightForWidth(item, avail)
                if move:
                    item.setGeometry(QRect(left, y, avail, h))
                y += h
                if idx < len(visible) - 1:
                    y += spaceY
            return y + m.bottom() - rect.y()

        if mode == AdaptiveLayoutMode.ROW:
            # Wrap into multiple rows when combined minimum widths exceed available width
            # so widgets never overlap or overflow past the container edge.
            rows: List[List[QLayoutItem]] = []
            cur_row: List[QLayoutItem] = []
            cur_min_sum = 0
            for it in visible:
                it_min = max(0, it.minimumSize().width())
                needed = it_min if not cur_row else cur_min_sum + spaceX + it_min
                if cur_row and needed > avail:
                    rows.append(cur_row)
                    cur_row = [it]
                    cur_min_sum = it_min
                else:
                    cur_row.append(it)
                    cur_min_sum = needed
            if cur_row:
                rows.append(cur_row)

            single_row = len(rows) == 1
            availH = max(0, rect.height() - m.top() - m.bottom())
            for rIdx, rowItems in enumerate(rows):
                widths = self._distributeRowWidths(rowItems, avail, spaceX)
                rowH = max(self._itemHeightForWidth(it, w) for it, w in zip(rowItems, widths))
                if single_row and move and availH > rowH and rect.height() > 0:
                    rowH = availH
                x = left
                for it, w in zip(rowItems, widths):
                    if move:
                        maxH = it.maximumSize().height()
                        h = min(rowH, maxH) if 0 < maxH < 16777215 else rowH
                        it.setGeometry(QRect(x, y, w, h))
                    x += w + spaceX
                y += rowH
                if rIdx < len(rows) - 1:
                    y += spaceY
            return y + m.bottom() - rect.y()

        # GRID (contracted multi-column mode): reduce columns if items' minimum widths
        # do not fit within the available width so siblings never overlap or overflow.
        desired_cols = min(len(visible), max(1, self._mediumColumns))
        cols = desired_cols
        while cols > 1:
            colW_test = (avail - max(0, cols - 1) * spaceX) // cols
            fits = colW_test >= 0 and all(
                max(0, it.minimumSize().width()) <= colW_test for it in visible
            )
            if fits:
                break
            cols -= 1

        colW = max(0, (avail - max(0, cols - 1) * spaceX) // cols)
        rem = max(0, (avail - max(0, cols - 1) * spaceX) - colW * cols)
        for rowStart in range(0, len(visible), cols):
            rowItems = visible[rowStart:rowStart + cols]
            rowWidths = [colW + (1 if c < rem else 0) for c in range(len(rowItems))]
            rowH = max(self._itemHeightForWidth(it, w) for it, w in zip(rowItems, rowWidths))
            x = left
            for it, w in zip(rowItems, rowWidths):
                if move:
                    maxH = it.maximumSize().height()
                    h = min(rowH, maxH) if 0 < maxH < 16777215 else rowH
                    it.setGeometry(QRect(x, y, w, h))
                x += w + spaceX
            y += rowH
            if rowStart + cols < len(visible):
                y += spaceY
        return y + m.bottom() - rect.y()


class AdaptiveGridLayout(_ResponsiveLayoutBase):
    """Responsive grid layout that automatically reflows columns from available logical width."""

    columnCountChanged = Signal(int)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        minItemWidth: int = 200,
        maxItemWidth: Optional[int] = None,
        breakpoints: Optional[BreakpointInput] = None,
        isTight: bool = True,
        equalRowHeight: bool = True,
    ):
        super().__init__(parent=parent, breakpoints=breakpoints, isTight=isTight)
        self._minItemWidth = max(1, int(minItemWidth))
        self._maxItemWidth = int(maxItemWidth) if maxItemWidth is not None else None
        self._minColumns = 1
        self._maxColumns: Optional[int] = None
        self._equalRowHeight = bool(equalRowHeight)
        self._breakpointColumns: Dict[Breakpoint, Optional[int]] = {
            Breakpoint.COMPACT: None,
            Breakpoint.MEDIUM: None,
            Breakpoint.EXPANDED: None,
        }
        self._spans: Dict[int, int] = {}
        self._currentColumns = 1

    # ------------------------------------------------------------------
    # Configuration API
    # ------------------------------------------------------------------
    def minItemWidth(self) -> int:
        return self._minItemWidth

    def setMinItemWidth(self, width: int):
        w = max(1, int(width))
        if w == self._minItemWidth:
            return
        self._minItemWidth = w
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def maxItemWidth(self) -> Optional[int]:
        return self._maxItemWidth

    def setMaxItemWidth(self, width: Optional[int]):
        w = int(width) if width is not None else None
        if w is not None and w < 1:
            raise ValueError(f"maxItemWidth must be >= 1 or None, got {width!r}")
        if w == self._maxItemWidth:
            return
        self._maxItemWidth = w
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def setColumnRange(self, minColumns: int = 1, maxColumns: Optional[int] = None):
        mn = max(1, int(minColumns))
        mx = int(maxColumns) if maxColumns is not None else None
        if mx is not None and mx < mn:
            raise ValueError(f"maxColumns ({mx}) must be >= minColumns ({mn})")
        if mn == self._minColumns and mx == self._maxColumns:
            return
        self._minColumns = mn
        self._maxColumns = mx
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def setBreakpointColumns(
        self,
        compact: Optional[int] = None,
        medium: Optional[int] = None,
        expanded: Optional[int] = None,
    ):
        """Override column counts per breakpoint; None falls back to minItemWidth auto-fit."""
        new_map = {
            Breakpoint.COMPACT: max(1, int(compact)) if compact is not None else None,
            Breakpoint.MEDIUM: max(1, int(medium)) if medium is not None else None,
            Breakpoint.EXPANDED: max(1, int(expanded)) if expanded is not None else None,
        }
        if new_map == self._breakpointColumns:
            return
        self._breakpointColumns = new_map
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def equalRowHeight(self) -> bool:
        return self._equalRowHeight

    def setEqualRowHeight(self, enabled: bool):
        enabled = bool(enabled)
        if enabled == self._equalRowHeight:
            return
        self._equalRowHeight = enabled
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def setItemSpan(self, target: Union[QWidget, int], span: int):
        sp = max(1, int(span))
        if isinstance(target, int):
            item = self.itemAt(target)
            w = _itemWidget(item)
            if w is None:
                return
            key = id(w)
        else:
            key = id(target)
        if self._spans.get(key) == sp:
            return
        self._spans[key] = sp
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def itemSpan(self, target: Union[QWidget, int]) -> int:
        if isinstance(target, int):
            item = self.itemAt(target)
            w = _itemWidget(item)
            return self._spans.get(id(w), 1) if w is not None else 1
        return self._spans.get(id(target), 1)

    def currentColumnCount(self) -> int:
        return self._currentColumns

    def _colsFitItems(
        self,
        cols: int,
        avail: int,
        spaceX: int,
        visible: List[QLayoutItem],
    ) -> bool:
        if cols <= 1:
            return True
        cellW = (avail - max(0, cols - 1) * spaceX) // cols
        if cellW <= 0:
            return False
        for it in visible:
            w = _itemWidget(it)
            span = min(cols, self._spans.get(id(w), 1) if w is not None else 1)
            itemW = span * cellW + max(0, span - 1) * spaceX
            minW = max(0, it.minimumSize().width())
            if itemW < minW:
                return False
        return True

    def columnCountForWidth(self, availableWidth: int) -> int:
        avail = max(0, int(availableWidth))
        bp = self._breakpoints.classify(avail)
        spaceX = self.horizontalSpacing()
        override = self._breakpointColumns.get(bp)
        if override is not None:
            cols = override
        else:
            denom = max(1, self._minItemWidth + spaceX)
            cols = max(1, (avail + spaceX) // denom)
        cols = max(self._minColumns, cols)
        if self._maxColumns is not None:
            cols = min(self._maxColumns, cols)
        cols = max(1, cols)
        # Adaptively reduce columns when actual child minimum widths cannot fit,
        # ensuring widgets never overlap or overflow past the container edge.
        visible = self._visibleItems()
        while cols > 1 and not self._colsFitItems(cols, avail, spaceX, visible):
            cols -= 1
        return max(1, cols)

    def _onWidgetRemoved(self, widget: QWidget):
        self._spans.pop(id(widget), None)

    def _onDestroyedItemId(self, widgetId: int):
        self._spans.pop(widgetId, None)

    def _extraSignature(self):
        return (
            self._minItemWidth,
            self._maxItemWidth,
            self._minColumns,
            self._maxColumns,
            self._equalRowHeight,
            tuple(sorted((bp.value, c) for bp, c in self._breakpointColumns.items())),
            tuple(sorted(self._spans.items())),
        )

    def _computeGeometry(self, rect: QRect, move: bool) -> int:
        m = self.contentsMargins()
        spaceX = self.horizontalSpacing()
        spaceY = self.verticalSpacing()
        avail = max(0, rect.width() - m.left() - m.right())
        left = rect.x() + m.left()
        top = rect.y() + m.top()

        cols = self.columnCountForWidth(avail)
        if move and cols != self._currentColumns:
            self._currentColumns = cols
            self.columnCountChanged.emit(cols)

        visible = self._visibleItems()
        if not visible:
            return m.top() + m.bottom()

        rawCellW = max(0, (avail - max(0, cols - 1) * spaceX) // cols)
        cellW = min(rawCellW, self._maxItemWidth) if self._maxItemWidth is not None else rawCellW

        # When maxItemWidth is smaller than a visible item's actual minimumWidth,
        # expand cellW (and therefore the x step!) uniformly up to rawCellW so items
        # never overlap or overflow past the container edge.
        if self._maxItemWidth is not None and cols >= 1:
            reqCellW = cellW
            for it in visible:
                w = _itemWidget(it)
                span = min(cols, self._spans.get(id(w), 1) if w is not None else 1)
                minW = max(0, it.minimumSize().width())
                needed = minW - max(0, span - 1) * spaceX
                if needed > 0:
                    per_col = (needed + span - 1) // span
                    reqCellW = max(reqCellW, per_col)
            cellW = min(rawCellW, reqCellW)

        # Pack items into rows honoring column spans and actual minimum widths
        rows: List[List[Tuple[QLayoutItem, int, int]]] = []
        currentRow: List[Tuple[QLayoutItem, int, int]] = []
        colCursor = 0
        for it in visible:
            w = _itemWidget(it)
            span = min(cols, self._spans.get(id(w), 1) if w is not None else 1)
            if currentRow and colCursor + span > cols:
                rows.append(currentRow)
                currentRow = []
                colCursor = 0
            currentRow.append((it, colCursor, span))
            colCursor += span
        if currentRow:
            rows.append(currentRow)

        y = top
        for rIdx, row in enumerate(rows):
            heights = []
            widths = []
            for it, colStart, span in row:
                itemW = span * cellW + max(0, span - 1) * spaceX
                widths.append(itemW)
                if it.hasHeightForWidth():
                    h = it.heightForWidth(itemW)
                else:
                    h = it.sizeHint().height()
                h = max(it.minimumSize().height(), h)
                maxH = it.maximumSize().height()
                if 0 < maxH < 16777215:
                    h = min(maxH, h)
                heights.append(max(0, h))
            rowH = max(heights) if heights else 0

            if move:
                for (it, colStart, span), itemW, itemH in zip(row, widths, heights):
                    x = left + colStart * (cellW + spaceX)
                    targetH = rowH if self._equalRowHeight else itemH
                    maxH = it.maximumSize().height()
                    if 0 < maxH < 16777215:
                        targetH = min(maxH, targetH)
                    it.setGeometry(QRect(x, y, itemW, targetH))

            y += rowH
            if rIdx < len(rows) - 1:
                y += spaceY

        return y + m.bottom() - rect.y()


class _EmbeddedPanelDrawer(QFrame):
    """Lightweight drawer wrapper reusing M2 Drawer lazily to avoid circular imports."""

    closed = Signal()

    def __init__(self, parent: QWidget, side: str = "right"):
        super().__init__(parent)
        self._side = "left" if side == "left" else "right"
        self._drawer = None
        self._initError = False
        self.hide()

    def _ensureDrawer(self):
        if self._drawer is not None:
            return self._drawer
        from ...window.drawer_window import Drawer

        outer = self

        class _HookedDrawer(Drawer):
            def hide_drawer(self, _restore_focus: bool = True):
                was_visible = self.is_visible
                super().hide_drawer(_restore_focus=_restore_focus)
                if was_visible and not self.is_visible:
                    outer.closed.emit()

        self._drawer = _HookedDrawer(self.parentWidget(), self._side)
        return self._drawer

    def drawer(self):
        return self._ensureDrawer()

    def setSide(self, side: str):
        new_side = "left" if side == "left" else "right"
        if new_side == self._side:
            return
        self._side = new_side
        if self._drawer is not None:
            self._drawer.direction = new_side
            self._drawer.update_geometry()

    def setTitle(self, title: str):
        if self._drawer is not None:
            self._drawer.set_title(title)

    def attachContent(self, widget: QWidget):
        d = self._ensureDrawer()
        # Keep only this widget in drawer content layout without deleting old ones
        while d.content_layout.count():
            item = d.content_layout.takeAt(0)
            if item is not None:
                del item
        d.content_layout.addWidget(widget)
        widget.show()

    def detachContent(self, widget: QWidget):
        if self._drawer is None:
            return
        d = self._drawer
        for i in range(d.content_layout.count()):
            item = d.content_layout.itemAt(i)
            if item is not None and item.widget() is widget:
                taken = d.content_layout.takeAt(i)
                if taken is not None:
                    del taken
                break

    def showDrawer(self, width: int, title: str, previousFocusRef=None):
        d = self._ensureDrawer()
        d.set_title(title)
        d.show_drawer(size=max(160, int(width)), _previous_focus_ref=previousFocusRef)

    def hideDrawer(self, restoreFocus: bool = True):
        if self._drawer is not None and self._drawer.is_visible:
            self._drawer.hide_drawer(_restore_focus=restoreFocus)

    def isOpen(self) -> bool:
        return bool(self._drawer is not None and self._drawer.is_visible)

    def raiseDrawer(self):
        if self._drawer is not None:
            self._drawer.raise_()

    def updateGeometry(self):
        if self._drawer is not None and self._drawer.is_visible:
            self._drawer.update_geometry()


class AdaptivePanel(QFrame):
    """Responsive container pairing primary content with a secondary panel.

    Default behavior by available logical width:
      - EXPANDED (>=1008): side-by-side (panel can be collapsed)
      - MEDIUM (641-1007): contracted width (configurable: CONTRACT / COLLAPSE / DRAWER)
      - COMPACT (0-640):   overlay drawer (configurable: DRAWER / SINGLE_PAGE)
    """

    breakpointChanged = Signal(object)
    panelModeChanged = Signal(object)
    panelOpenChanged = Signal(bool)
    panelCollapsedChanged = Signal(bool)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        panelTitle: str = "面板",
        panelSide: str = "right",
        breakpoints: Optional[BreakpointInput] = None,
        compactMode: AdaptivePanelCompactMode = AdaptivePanelCompactMode.DRAWER,
        mediumMode: AdaptivePanelMediumMode = AdaptivePanelMediumMode.CONTRACT,
        expandedPanelWidth: int = 320,
        mediumPanelWidth: int = 240,
        drawerWidth: int = 300,
    ):
        super().__init__(parent)
        self._breakpoints = normalizeBreakpoints(breakpoints)
        self._panelSide = "left" if panelSide == "left" else "right"
        self._compactMode = compactMode
        self._mediumMode = mediumMode
        self._expandedPanelWidth = max(120, int(expandedPanelWidth))
        self._mediumPanelWidth = max(120, int(mediumPanelWidth))
        self._drawerWidth = max(160, int(drawerWidth))
        self._panelTitle = str(panelTitle)

        self._currentBreakpoint: Optional[Breakpoint] = None
        self._currentMode: Optional[AdaptivePanelMode] = None
        self._panelCollapsed = False
        self._panelOpen = False
        self._inSync = False
        self._prevFocusRef = None

        self._contentWidget: Optional[QWidget] = None
        self._panelWidget: Optional[QWidget] = None

        # Root layout holds stacked single-page view (page 0 = main+side, page 1 = panel full page)
        self._rootLayout = QVBoxLayout(self)
        self._rootLayout.setContentsMargins(0, 0, 0, 0)
        self._rootLayout.setSpacing(0)

        self._stack = QStackedWidget(self)
        self._rootLayout.addWidget(self._stack)

        # Page 0: horizontal content + optional side panel host
        self._mainPage = QWidget(self._stack)
        self._mainLayout = QHBoxLayout(self._mainPage)
        self._mainLayout.setContentsMargins(0, 0, 0, 0)
        self._mainLayout.setSpacing(0)

        self._contentHost = QWidget(self._mainPage)
        self._contentHostLayout = QVBoxLayout(self._contentHost)
        self._contentHostLayout.setContentsMargins(0, 0, 0, 0)
        self._contentHostLayout.setSpacing(0)

        self._sideHost = QFrame(self._mainPage)
        self._sideHost.setObjectName("adaptivePanelSideHost")
        self._sideHostLayout = QVBoxLayout(self._sideHost)
        self._sideHostLayout.setContentsMargins(0, 0, 0, 0)
        self._sideHostLayout.setSpacing(0)

        self._sideHeader = QFrame(self._sideHost)
        self._sideHeader.setObjectName("adaptivePanelHeader")
        self._sideHeaderLayout = QHBoxLayout(self._sideHeader)
        self._sideHeaderLayout.setContentsMargins(10, 4, 8, 4)
        self._sideHeaderLayout.setSpacing(6)

        self._sideTitleLabel = QLabel(self._panelTitle, self._sideHeader)
        self._sideTitleLabel.setObjectName("adaptivePanelTitle")
        self._collapseBtn = QPushButton("收起", self._sideHeader)
        self._collapseBtn.setObjectName("adaptivePanelToggleBtn")
        self._collapseBtn.setFocusPolicy(Qt.StrongFocus)
        self._collapseBtn.setAccessibleName("切换面板")
        self._collapseBtn.setToolTip("折叠或展开侧边面板")
        self._collapseBtn.clicked.connect(self._onCollapseButtonClicked)

        self._sideHeaderLayout.addWidget(self._sideTitleLabel, 1)
        self._sideHeaderLayout.addWidget(self._collapseBtn)

        self._sideBody = QWidget(self._sideHost)
        self._sideBodyLayout = QVBoxLayout(self._sideBody)
        self._sideBodyLayout.setContentsMargins(0, 0, 0, 0)
        self._sideBodyLayout.setSpacing(0)

        self._sideHostLayout.addWidget(self._sideHeader)
        self._sideHostLayout.addWidget(self._sideBody, 1)

        self._arrangeMainSides()
        self._stack.addWidget(self._mainPage)

        # Page 1: single-page panel view (used in COMPACT + SINGLE_PAGE)
        self._singlePage = QFrame(self._stack)
        self._singlePage.setObjectName("adaptivePanelSinglePage")
        self._singlePageLayout = QVBoxLayout(self._singlePage)
        self._singlePageLayout.setContentsMargins(0, 0, 0, 0)
        self._singlePageLayout.setSpacing(0)

        self._singleHeader = QFrame(self._singlePage)
        self._singleHeader.setObjectName("adaptivePanelSingleHeader")
        self._singleHeaderLayout = QHBoxLayout(self._singleHeader)
        self._singleHeaderLayout.setContentsMargins(8, 4, 8, 4)
        self._singleHeaderLayout.setSpacing(6)

        self._backBtn = QPushButton("返回", self._singleHeader)
        self._backBtn.setObjectName("adaptivePanelBackBtn")
        self._backBtn.setFocusPolicy(Qt.StrongFocus)
        self._backBtn.setAccessibleName("返回主内容")
        self._backBtn.setToolTip("返回主内容（Esc）")
        self._backBtn.clicked.connect(self.closePanel)

        self._singleTitleLabel = QLabel(self._panelTitle, self._singleHeader)
        self._singleTitleLabel.setObjectName("adaptivePanelSingleTitle")
        self._singleHeaderLayout.addWidget(self._backBtn)
        self._singleHeaderLayout.addWidget(self._singleTitleLabel, 1)

        self._singleBody = QWidget(self._singlePage)
        self._singleBodyLayout = QVBoxLayout(self._singleBody)
        self._singleBodyLayout.setContentsMargins(0, 0, 0, 0)
        self._singleBodyLayout.setSpacing(0)

        self._singlePageLayout.addWidget(self._singleHeader)
        self._singlePageLayout.addWidget(self._singleBody, 1)
        self._stack.addWidget(self._singlePage)

        # Scrim mask + lazy M2 Drawer adapter for DRAWER mode
        self._scrim = QFrame(self)
        self._scrim.setObjectName("adaptivePanelScrim")
        self._scrim.hide()
        self._scrim.installEventFilter(self)

        self._drawerHost = _EmbeddedPanelDrawer(self, side=self._panelSide)
        self._drawerHost.closed.connect(self._onDrawerClosed)

        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()
        self._syncLayout(force=True)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def contentWidget(self) -> Optional[QWidget]:
        return self._contentWidget

    def setContentWidget(self, widget: Optional[QWidget]):
        if widget is self._contentWidget:
            return
        if self._contentWidget is not None and isQtValid(self._contentWidget):
            self._contentHostLayout.removeWidget(self._contentWidget)
            self._contentWidget.setParent(None)
        self._contentWidget = widget
        if widget is not None:
            self._contentHostLayout.addWidget(widget)
            widget.show()

    def panelWidget(self) -> Optional[QWidget]:
        return self._panelWidget

    def setPanelWidget(self, widget: Optional[QWidget]):
        if widget is self._panelWidget:
            return
        if self._panelWidget is not None and isQtValid(self._panelWidget):
            self._detachPanelWidget(self._panelWidget)
            self._panelWidget.setParent(None)
        self._panelWidget = widget
        if widget is not None:
            self._placePanelWidgetForMode(self._currentMode or self._resolveMode(self._computeBreakpoint()))

    def contentLayout(self) -> QVBoxLayout:
        return self._contentHostLayout

    def panelLayout(self) -> QVBoxLayout:
        return self._sideBodyLayout

    def panelTitle(self) -> str:
        return self._panelTitle

    def setPanelTitle(self, title: str):
        self._panelTitle = str(title)
        self._sideTitleLabel.setText(self._panelTitle)
        self._singleTitleLabel.setText(self._panelTitle)
        self._drawerHost.setTitle(self._panelTitle)

    def panelSide(self) -> str:
        return self._panelSide

    def setPanelSide(self, side: str):
        s = "left" if side == "left" else "right"
        if s == self._panelSide:
            return
        self._panelSide = s
        self._drawerHost.setSide(s)
        self._arrangeMainSides()
        self._applyDesignTokens()
        self._syncLayout(force=True)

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

    def compactMode(self) -> AdaptivePanelCompactMode:
        return self._compactMode

    def setCompactMode(self, mode: AdaptivePanelCompactMode):
        if mode == self._compactMode:
            return
        self._compactMode = mode
        self._syncLayout(force=True)

    def mediumMode(self) -> AdaptivePanelMediumMode:
        return self._mediumMode

    def setMediumMode(self, mode: AdaptivePanelMediumMode):
        if mode == self._mediumMode:
            return
        self._mediumMode = mode
        self._syncLayout(force=True)

    def setPanelWidths(
        self,
        expanded: Optional[int] = None,
        medium: Optional[int] = None,
        drawer: Optional[int] = None,
    ):
        if expanded is not None:
            self._expandedPanelWidth = max(120, int(expanded))
        if medium is not None:
            self._mediumPanelWidth = max(120, int(medium))
        if drawer is not None:
            self._drawerWidth = max(160, int(drawer))
        self._syncLayout(force=True)

    def breakpoint(self) -> Breakpoint:
        return self._currentBreakpoint or self._computeBreakpoint()

    def panelMode(self) -> AdaptivePanelMode:
        return self._currentMode or self._resolveMode(self.breakpoint())

    def isPanelCollapsed(self) -> bool:
        return self._panelCollapsed

    def setPanelCollapsed(self, collapsed: bool):
        collapsed = bool(collapsed)
        if collapsed == self._panelCollapsed:
            return
        self._panelCollapsed = collapsed
        self.panelCollapsedChanged.emit(collapsed)
        self._syncLayout(force=True)

    def _usesOpenFlag(self, mode: Optional[AdaptivePanelMode] = None) -> bool:
        m = mode if mode is not None else self.panelMode()
        if m in (AdaptivePanelMode.DRAWER, AdaptivePanelMode.SINGLE_PAGE):
            return True
        return (
            self.breakpoint() == Breakpoint.MEDIUM
            and self._mediumMode == AdaptivePanelMediumMode.COLLAPSE
        )

    def isPanelOpen(self) -> bool:
        if self._usesOpenFlag():
            return self._panelOpen
        return not self._panelCollapsed

    def openPanel(self):
        self.setPanelOpen(True)

    def closePanel(self):
        self.setPanelOpen(False)

    def setPanelOpen(self, opened: bool):
        opened = bool(opened)
        mode = self.panelMode()
        if self._usesOpenFlag(mode):
            if opened == self._panelOpen:
                return
            if mode in (AdaptivePanelMode.DRAWER, AdaptivePanelMode.SINGLE_PAGE):
                if opened:
                    self._captureTriggerFocus()
                self._panelOpen = opened
                self._syncLayout(force=True)
                self.panelOpenChanged.emit(opened)
                if not opened:
                    self._restoreTriggerFocus()
            else:
                # MediumMode.COLLAPSE toggles between COLLAPSED and CONTRACTED via _panelOpen
                self._panelOpen = opened
                self._syncLayout(force=True)
                self.panelOpenChanged.emit(opened)
        else:
            target_collapsed = not opened
            if target_collapsed == self._panelCollapsed:
                return
            self.setPanelCollapsed(target_collapsed)
            self.panelOpenChanged.emit(opened)

    def togglePanel(self):
        self.setPanelOpen(not self.isPanelOpen())

    def backButton(self) -> QPushButton:
        return self._backBtn

    def collapseButton(self) -> QPushButton:
        return self._collapseBtn

    # ------------------------------------------------------------------
    # Internal layout & lifecycle
    # ------------------------------------------------------------------
    def _arrangeMainSides(self):
        while self._mainLayout.count():
            item = self._mainLayout.takeAt(0)
            if item is not None:
                del item
        if self._panelSide == "left":
            self._mainLayout.addWidget(self._sideHost)
            self._mainLayout.addWidget(self._contentHost, 1)
        else:
            self._mainLayout.addWidget(self._contentHost, 1)
            self._mainLayout.addWidget(self._sideHost)

    def _computeBreakpoint(self) -> Breakpoint:
        m = self.contentsMargins()
        avail = max(0, self.width() - m.left() - m.right())
        return self._breakpoints.classify(avail)

    def _resolveMode(self, bp: Breakpoint) -> AdaptivePanelMode:
        if bp == Breakpoint.EXPANDED:
            return AdaptivePanelMode.COLLAPSED if self._panelCollapsed else AdaptivePanelMode.SIDE_BY_SIDE
        if bp == Breakpoint.MEDIUM:
            if self._mediumMode == AdaptivePanelMediumMode.DRAWER:
                return AdaptivePanelMode.DRAWER
            if self._mediumMode == AdaptivePanelMediumMode.COLLAPSE:
                return AdaptivePanelMode.COLLAPSED if not self._panelOpen else AdaptivePanelMode.CONTRACTED
            return AdaptivePanelMode.COLLAPSED if self._panelCollapsed else AdaptivePanelMode.CONTRACTED
        # COMPACT
        if self._compactMode == AdaptivePanelCompactMode.SINGLE_PAGE:
            return AdaptivePanelMode.SINGLE_PAGE
        return AdaptivePanelMode.DRAWER

    def _detachPanelWidget(self, w: QWidget):
        if not isQtValid(w):
            return
        self._sideBodyLayout.removeWidget(w)
        self._singleBodyLayout.removeWidget(w)
        self._drawerHost.detachContent(w)

    def _placePanelWidgetForMode(self, mode: AdaptivePanelMode):
        w = self._panelWidget
        if w is None or not isQtValid(w):
            return
        if mode == AdaptivePanelMode.DRAWER:
            drawer = self._drawerHost.drawer()
            if drawer.content_layout.indexOf(w) < 0:
                self._detachPanelWidget(w)
                self._drawerHost.attachContent(w)
        elif mode == AdaptivePanelMode.SINGLE_PAGE:
            if self._singleBodyLayout.indexOf(w) < 0:
                self._detachPanelWidget(w)
                self._singleBodyLayout.addWidget(w)
                w.show()
        else:
            if self._sideBodyLayout.indexOf(w) < 0:
                self._detachPanelWidget(w)
                self._sideBodyLayout.addWidget(w)
                w.show()

    def _applyOpenState(self, mode: AdaptivePanelMode):
        if mode == AdaptivePanelMode.DRAWER:
            self._stack.setCurrentWidget(self._mainPage)
            self._sideHost.hide()
            if self._panelOpen:
                self._placePanelWidgetForMode(mode)
                self._scrim.setGeometry(self.rect())
                self._scrim.show()
                self._scrim.raise_()
                self._drawerHost.showDrawer(
                    width=min(self._drawerWidth, max(160, self.width() - 24)),
                    title=self._panelTitle,
                    previousFocusRef=self._prevFocusRef,
                )
                self._drawerHost.raiseDrawer()
            else:
                self._drawerHost.hideDrawer(restoreFocus=False)
                self._scrim.hide()
        elif mode == AdaptivePanelMode.SINGLE_PAGE:
            self._drawerHost.hideDrawer(restoreFocus=False)
            self._scrim.hide()
            self._sideHost.hide()
            if self._panelOpen:
                self._placePanelWidgetForMode(mode)
                self._stack.setCurrentWidget(self._singlePage)
                focus_target = findFirstFocusable(self._panelWidget) or self._backBtn
                focus_target.setFocus(Qt.OtherFocusReason)
            else:
                self._stack.setCurrentWidget(self._mainPage)
        else:
            self._drawerHost.hideDrawer(restoreFocus=False)
            self._scrim.hide()
            self._stack.setCurrentWidget(self._mainPage)
            self._placePanelWidgetForMode(mode)
            self._sideHost.show()
            if mode == AdaptivePanelMode.COLLAPSED:
                collapsed_w = int(designMetric("adaptivePanelCollapsedWidth", widget=self, default=48))
                self._sideHost.setFixedWidth(collapsed_w)
                self._sideTitleLabel.hide()
                self._sideBody.hide()
                self._collapseBtn.setText("展开")
                self._collapseBtn.setAccessibleName("展开面板")
            elif mode == AdaptivePanelMode.CONTRACTED:
                self._sideHost.setFixedWidth(self._mediumPanelWidth)
                self._sideTitleLabel.show()
                self._sideBody.show()
                self._collapseBtn.setText("收起")
                self._collapseBtn.setAccessibleName("收起面板")
            else:
                self._sideHost.setFixedWidth(self._expandedPanelWidth)
                self._sideTitleLabel.show()
                self._sideBody.show()
                self._collapseBtn.setText("收起")
                self._collapseBtn.setAccessibleName("收起面板")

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
                self._applyOpenState(mode)
            elif mode == AdaptivePanelMode.DRAWER and self._panelOpen:
                self._scrim.setGeometry(self.rect())
                self._drawerHost.updateGeometry()

            if bp_changed:
                self.breakpointChanged.emit(bp)
            if mode_changed:
                self.panelModeChanged.emit(mode)
        finally:
            self._inSync = False

    def _onCollapseButtonClicked(self):
        self.togglePanel()

    def _onDrawerClosed(self):
        if self._panelOpen:
            self._panelOpen = False
            self._scrim.hide()
            self.panelOpenChanged.emit(False)
            self._restoreTriggerFocus()

    def _captureTriggerFocus(self):
        fw = QApplication.focusWidget()
        if fw is not None and fw is not self and not (
            self._panelWidget is not None and (fw is self._panelWidget or self._panelWidget.isAncestorOf(fw))
        ):
            self._prevFocusRef = weakref.ref(fw)

    def _restoreTriggerFocus(self):
        ref = self._prevFocusRef
        self._prevFocusRef = None
        if ref is None:
            return
        w = ref()
        if w is not None and isQtValid(w):
            try:
                if w.isEnabled() and w.isVisible():
                    w.setFocus(Qt.OtherFocusReason)
            except RuntimeError:
                pass

    def _applyDesignTokens(self):
        theme = qconfig.theme
        bg_surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, theme=theme, widget=self))
        bg_base = colorToQss(semanticColor(SemanticColor.BG_BASE, theme=theme, widget=self))
        bg_hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, theme=theme, widget=self))
        bg_pressed = colorToQss(semanticColor(SemanticColor.BG_PRESSED, theme=theme, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, theme=theme, widget=self))
        text = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, theme=theme, widget=self))
        focus_ring = colorToQss(semanticColor(SemanticColor.FOCUS_RING, theme=theme, widget=self))
        scrim_bg = colorToQss(semanticColor(SemanticColor.BG_MASK, theme=theme, widget=self))

        header_h = int(designMetric("adaptivePanelHeaderHeight", widget=self, default=36))
        focus_w = int(designMetric("focusRingWidth", widget=self, default=2))
        radius = int(designMetric("controlRadius", widget=self, default=4))
        border_side = "border-right" if self._panelSide == "left" else "border-left"

        self._sideHeader.setMinimumHeight(header_h)
        self._singleHeader.setMinimumHeight(header_h)
        self._scrim.setStyleSheet(f"QFrame#adaptivePanelScrim {{ background: {scrim_bg}; }}")
        self.setStyleSheet(
            f"""
            AdaptivePanel {{
                background: {bg_base};
            }}
            QFrame#adaptivePanelSideHost {{
                background: {bg_surface};
                {border_side}: 1px solid {border};
            }}
            QFrame#adaptivePanelHeader, QFrame#adaptivePanelSingleHeader {{
                background: {bg_surface};
                border-bottom: 1px solid {border};
            }}
            QLabel#adaptivePanelTitle, QLabel#adaptivePanelSingleTitle {{
                color: {text};
                font-weight: 600;
            }}
            QPushButton#adaptivePanelToggleBtn, QPushButton#adaptivePanelBackBtn {{
                color: {text};
                background: transparent;
                border: 1px solid {border};
                border-radius: {radius}px;
                padding: 2px 8px;
            }}
            QPushButton#adaptivePanelToggleBtn:hover, QPushButton#adaptivePanelBackBtn:hover {{
                background: {bg_hover};
            }}
            QPushButton#adaptivePanelToggleBtn:pressed, QPushButton#adaptivePanelBackBtn:pressed {{
                background: {bg_pressed};
            }}
            QPushButton#adaptivePanelToggleBtn:focus, QPushButton#adaptivePanelBackBtn:focus {{
                border: {focus_w}px solid {focus_ring};
            }}
            """
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._syncLayout(force=False)

    def showEvent(self, event):
        super().showEvent(event)
        self._syncLayout(force=True)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self._scrim and event.type() == QEvent.Type.MouseButtonPress:
            self.closePanel()
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self._panelOpen and self.panelMode() in (
            AdaptivePanelMode.DRAWER,
            AdaptivePanelMode.SINGLE_PAGE,
        ):
            self.closePanel()
            event.accept()
            return
        super().keyPressEvent(event)

    def __del__(self):
        try:
            safeDisconnect(self._drawerHost.closed, self._onDrawerClosed)
        except Exception:
            pass
