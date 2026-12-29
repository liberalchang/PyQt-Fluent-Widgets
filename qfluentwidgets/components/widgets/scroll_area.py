# coding:utf-8
from typing import Optional

from PySide6.QtCore import QEasingCurve, Qt
from PySide6.QtGui import QPalette, QWheelEvent
from PySide6.QtWidgets import QFrame, QScrollArea, QWidget

from ...common.smooth_scroll import SmoothScroll, SmoothMode
from .scroll_bar import SmoothScrollBar, SmoothScrollDelegate


def _make_transparent_surface(widget: QWidget) -> None:
    """Clear opaque auto-fill and window/base palette brushes without clobbering child QSS."""
    if widget is None:
        return
    widget.setAutoFillBackground(False)
    pal = widget.palette()
    pal.setColor(QPalette.ColorRole.Window, Qt.GlobalColor.transparent)
    pal.setColor(QPalette.ColorRole.Base, Qt.GlobalColor.transparent)
    widget.setPalette(pal)


def _apply_transparent_viewport_qss(vp: QWidget) -> None:
    """Scope viewport transparency QSS so descendants (e.g. QTipLabel) keep opaque palettes."""
    if vp is None or vp.styleSheet():
        return
    vp_name = vp.objectName() or "qt_scrollarea_viewport"
    if not vp.objectName():
        vp.setObjectName(vp_name)
    vp.setStyleSheet(f"QWidget#{vp_name}{{background: transparent;}}")


def _apply_transparent_scroll_area(scroll: QScrollArea) -> None:
    scroll.setProperty("isTransparent", True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    _make_transparent_surface(scroll)
    vp = scroll.viewport()
    if vp is not None:
        _make_transparent_surface(vp)
        _apply_transparent_viewport_qss(vp)
    if not scroll.styleSheet():
        scroll.setStyleSheet("QScrollArea{border: none; background: transparent}")
    inner = scroll.widget()
    if inner is not None:
        inner.setAutoFillBackground(False)


class ScrollArea(QScrollArea):
    """ Smooth scroll area """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._isTransparent = False
        self.scrollDelagate = SmoothScrollDelegate(self)

    def setSmoothMode(self, mode: SmoothMode, orientation: Qt.Orientation):
        """ set smooth mode

        Parameters
        ----------
        mode: SmoothMode
            smooth scroll mode

        orientation: Qt.Orientation
            scroll direction
        """
        if orientation == Qt.Orientation.Vertical:
            self.scrollDelagate.verticalSmoothScroll.setSmoothMode(mode)
        else:
            self.scrollDelagate.horizonSmoothScroll.setSmoothMode(mode)

    def setWidget(self, widget: QWidget):
        super().setWidget(widget)
        if self._isTransparent and widget is not None:
            widget.setAutoFillBackground(False)

    def isTransparent(self) -> bool:
        return bool(self._isTransparent or self.property("isTransparent"))

    def enableTransparentBackground(self):
        self._isTransparent = True
        _apply_transparent_scroll_area(self)


class SingleDirectionScrollArea(QScrollArea):
    """ Single direction scroll area"""

    def __init__(self, parent: Optional[QWidget] = None, orient: Qt.Orientation = Qt.Vertical) -> None:
        """
        Parameters
        ----------
        parent: QWidget
            parent widget

        orient: Orientation
            scroll orientation
        """
        super().__init__(parent)
        self._isTransparent = False
        self.orient = orient
        self.smoothScroll = SmoothScroll(self, orient)
        self.vScrollBar = SmoothScrollBar(Qt.Vertical, self)
        self.hScrollBar = SmoothScrollBar(Qt.Horizontal, self)

    def setVerticalScrollBarPolicy(self, policy):
        super().setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.vScrollBar.setForceHidden(policy == Qt.ScrollBarAlwaysOff)

    def setHorizontalScrollBarPolicy(self, policy):
        super().setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.hScrollBar.setForceHidden(policy == Qt.ScrollBarAlwaysOff)

    def setSmoothMode(self, mode):
        """ set smooth mode

        Parameters
        ----------
        mode: SmoothMode
            smooth scroll mode
        """
        self.smoothScroll.setSmoothMode(mode)

    def keyPressEvent(self, e):
        if e.key() in [Qt.Key_Left, Qt.Key_Right]:
            return

        return super().keyPressEvent(e)

    def wheelEvent(self, e: QWheelEvent):
        if e.angleDelta().x() != 0:
            return

        self.smoothScroll.wheelEvent(e)
        e.setAccepted(True)

    def setWidget(self, widget: QWidget):
        super().setWidget(widget)
        if self._isTransparent and widget is not None:
            widget.setAutoFillBackground(False)

    def isTransparent(self) -> bool:
        return bool(self._isTransparent or self.property("isTransparent"))

    def enableTransparentBackground(self):
        self._isTransparent = True
        _apply_transparent_scroll_area(self)


class SmoothScrollArea(QScrollArea):
    """ Smooth scroll area """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._isTransparent = False
        self.delegate = SmoothScrollDelegate(self, True)

    def setScrollAnimation(self, orient, duration, easing=QEasingCurve.OutCubic):
        """ set scroll animation

        Parameters
        ----------
        orient: Orient
            scroll orientation

        duration: int
            scroll duration

        easing: QEasingCurve
            animation type
        """
        bar = self.delegate.hScrollBar if orient == Qt.Horizontal else self.delegate.vScrollBar
        bar.setScrollAnimation(duration, easing)

    def setWidget(self, widget: QWidget):
        super().setWidget(widget)
        if self._isTransparent and widget is not None:
            widget.setAutoFillBackground(False)

    def isTransparent(self) -> bool:
        return bool(self._isTransparent or self.property("isTransparent"))

    def enableTransparentBackground(self):
        self._isTransparent = True
        _apply_transparent_scroll_area(self)