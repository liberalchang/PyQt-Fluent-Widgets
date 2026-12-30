# coding:utf-8
"""Common responsive QLayout base managing breakpoints, filters, and M2 spacing (M12.3)."""
from typing import List, Optional, Union
import weakref

from PySide6.QtCore import QEvent, QObject, QRect, QSize, QTimer, Qt, Signal
from PySide6.QtWidgets import QLayout, QLayoutItem, QWidget, QWidgetItem

from ....common.design_tokens import designMetric, designTokens
from .._m5_utils import (
    Breakpoint,
    BreakpointInput,
    ResponsiveBreakpoints,
    isQtValid,
    normalizeBreakpoints,
)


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
