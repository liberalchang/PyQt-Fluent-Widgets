# coding:utf-8
from PySide6.QtCore import Qt, Signal, QEasingCurve, QEvent, QRectF
from PySide6.QtGui import QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QAbstractScrollArea

from ..common.design_tokens import MotionToken, motionDuration
from ..common.material_surface import (
    SurfaceRole,
    SurfaceState,
    subscribe_material_surface,
    surface_spec,
)
from ..components.widgets.stacked_widget import PopUpAniStackedWidget



class StackedWidget(QFrame):
    """ Stacked widget """

    currentChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.hBoxLayout = QHBoxLayout(self)
        self.view = PopUpAniStackedWidget(self)
        self._isCardPage = False

        self.hBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.hBoxLayout.addWidget(self.view)

        self.view.setAutoFillBackground(False)
        self.view.currentChanged.connect(self._onCurrentChanged)
        self.setAttribute(Qt.WA_StyledBackground)
        subscribe_material_surface(self, self._onSurfaceChanged)

    def _onCurrentChanged(self, index: int):
        self.update()
        self.currentChanged.emit(index)

    def _onSurfaceChanged(self):
        if motionDuration(MotionToken.PAGE, widget=self) <= 0 and self.view._ani is not None:
            self.view.finishAnimation()
        self.update()

    def isTransparent(self) -> bool:
        return bool(self.property("isTransparent"))

    def setTransparent(self, isTransparent: bool):
        self.setProperty("isTransparent", bool(isTransparent))
        self.update()

    def isCardPage(self) -> bool:
        if self._isCardPage or bool(self.property("fluentCardPage")):
            return True
        cur = self.currentWidget()
        return bool(cur is not None and cur.property("fluentCardPage"))

    def setCardPage(self, isCardPage: bool):
        """Remove intermediate page fill so cards sit directly on the window backdrop."""
        self._isCardPage = bool(isCardPage)
        self.setProperty("fluentCardPage", self._isCardPage)
        self.update()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.ParentChange:
            subscribe_material_surface(self, self._onSurfaceChanged)
            self.update()

    def paintEvent(self, e):
        if self.styleSheet():
            return super().paintEvent(e)
        if self.isTransparent() or self.isCardPage():
            return

        spec = surface_spec(self, SurfaceRole.CONTENT, SurfaceState.NORMAL)
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)

        parent_cls = type(self.parentWidget()).__name__ if self.parentWidget() is not None else ""
        is_split = "SplitFluentWindow" in parent_cls
        radius = 0.0 if is_split else float(max(0, spec.radius))

        rect = QRectF(self.rect())
        bw = float(spec.borderWidth)
        inset = bw / 2.0
        fill_rect = rect.adjusted(inset, 0.0 if is_split else inset, 0.0, 0.0)

        path = QPainterPath()
        if radius > 0.0:
            d = radius * 2.0
            path.moveTo(fill_rect.left(), fill_rect.bottom())
            path.lineTo(fill_rect.left(), fill_rect.top() + radius)
            path.arcTo(fill_rect.left(), fill_rect.top(), d, d, 180.0, -90.0)
            path.lineTo(fill_rect.right(), fill_rect.top())
            path.lineTo(fill_rect.right(), fill_rect.bottom())
            path.closeSubpath()
        else:
            path.addRect(fill_rect)

        painter.setPen(Qt.NoPen)
        painter.setBrush(spec.background)
        painter.drawPath(path)

        # Draw top & left border (or full left border for SplitFluentWindow)
        pen = QPen(spec.border, bw)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        if is_split:
            painter.drawLine(fill_rect.topLeft(), fill_rect.bottomLeft())
        elif radius > 0.0:
            border_path = QPainterPath()
            d = radius * 2.0
            border_path.moveTo(fill_rect.left(), fill_rect.bottom())
            border_path.lineTo(fill_rect.left(), fill_rect.top() + radius)
            border_path.arcTo(fill_rect.left(), fill_rect.top(), d, d, 180.0, -90.0)
            border_path.lineTo(fill_rect.right(), fill_rect.top())
            painter.drawPath(border_path)
        else:
            painter.drawLine(fill_rect.topLeft(), fill_rect.topRight())
            painter.drawLine(fill_rect.topLeft(), fill_rect.bottomLeft())

    def isAnimationEnabled(self) -> bool:
        return self.view.isAnimationEnabled

    def setAnimationEnabled(self, isEnabled: bool):
        """set whether the pop animation is enabled"""
        self.view.setAnimationEnabled(isEnabled)

    def addWidget(self, widget):
        """ add widget to view """
        self.view.addWidget(widget)

    def removeWidget(self, widget):
        """ remove widget from view """
        self.view.removeWidget(widget)

    def widget(self, index: int):
        return self.view.widget(index)

    def setCurrentWidget(self, widget, popOut=True):
        if isinstance(widget, QAbstractScrollArea):
            widget.verticalScrollBar().setValue(0)

        duration = motionDuration(MotionToken.PAGE, widget=self)
        if not popOut:
            self.view.setCurrentWidget(widget, duration=duration)
        else:
            self.view.setCurrentWidget(
                widget, True, False, duration, QEasingCurve.Type.InQuad)

    def setCurrentIndex(self, index, popOut=True):
        self.setCurrentWidget(self.view.widget(index), popOut)

    def currentIndex(self):
        return self.view.currentIndex()

    def currentWidget(self):
        return self.view.currentWidget()

    def indexOf(self, widget):
        return self.view.indexOf(widget)

    def count(self):
        return self.view.count()
