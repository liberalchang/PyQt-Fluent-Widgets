# coding:utf-8
from PySide6.QtGui import QPainterPath, QPainter, QColor

from ..widgets.acrylic_label import (
    AcrylicBrush,
    _popup_effects_allowed,
    _popup_surface_color,
)
from ...common.style_sheet import isDarkTheme


class AcrylicWidget:
    """ Acrylic widget """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.acrylicBrush = AcrylicBrush(self, 30)

    def _updateAcrylicColor(self):
        base = _popup_surface_color(self, "popup")
        if not _popup_effects_allowed(self):
            tintColor = QColor(base)
            tintColor.setAlpha(255)
            luminosityColor = QColor(0, 0, 0, 0)
        elif isDarkTheme():
            tintColor = QColor(base.red(), base.green(), base.blue(), 200)
            luminosityColor = QColor(0, 0, 0, 0)
        else:
            tintColor = QColor(base.red(), base.green(), base.blue(), 180)
            luminosityColor = QColor(255, 255, 255, 0)

        self.acrylicBrush.tintColor = tintColor
        self.acrylicBrush.luminosityColor = luminosityColor

    def acrylicClipPath(self):
        return QPainterPath()

    def _drawAcrylic(self, painter: QPainter):
        path = self.acrylicClipPath()
        if not path.isEmpty():
            self.acrylicBrush.clipPath = path

        self._updateAcrylicColor()
        self.acrylicBrush.paint(painter)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self._drawAcrylic(painter)
        painter.end()

        super().paintEvent(e)