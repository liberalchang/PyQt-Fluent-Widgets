# coding: utf-8
from PySide6.QtCore import Qt, QRect, QRectF
from PySide6.QtGui import QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame

from .acrylic_widget import AcrylicWidget
from ..widgets.acrylic_label import (
    _is_high_contrast_mode,
    _is_qt_valid,
    _popup_border_color,
    _popup_effects_allowed,
    _resolve_host_window,
    _sync_popup_material_property,
)
from ..widgets.tool_tip import ToolTip, ToolTipFilter


class AcrylicToolTipContainer(AcrylicWidget, QFrame):
    """ Acrylic tool tip container """

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setProperty("transparent", True)

    def acrylicClipPath(self):
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect().adjusted(1, 1, -1, -1)), 3, 3)
        return path

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self._drawAcrylic(painter)
        if _is_high_contrast_mode(self) or not _popup_effects_allowed(self):
            painter.setBrush(Qt.NoBrush)
            bw = 2 if _is_high_contrast_mode(self) else 1
            painter.setPen(QPen(_popup_border_color(self), bw))
            painter.drawPath(self.acrylicClipPath())
        painter.end()
        QFrame.paintEvent(self, e)


class AcrylicToolTip(ToolTip):
    """ Acrylic tool tip """

    def _createContainer(self):
        return AcrylicToolTipContainer(self)

    def showEvent(self, e):
        host = _resolve_host_window(self)
        _sync_popup_material_property(self, host=host)
        self.container.acrylicBrush.setHostWidget(host)
        pos = self.pos() + self.container.pos()
        self.container.acrylicBrush.grabImage(QRect(pos, self.container.size()), host=host)
        return super().showEvent(e)

    def hideEvent(self, e):
        if _is_qt_valid(getattr(self, "container", None)) and hasattr(self.container, "acrylicBrush"):
            self.container.acrylicBrush.cancelPendingBlur()
        return super().hideEvent(e)


class AcrylicToolTipFilter(ToolTipFilter):
    """ Acrylic tool tip filter """

    def _createToolTip(self):
        return AcrylicToolTip(self.parent().toolTip(), self.parent().window())
