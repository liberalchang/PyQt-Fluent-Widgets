# coding:utf-8
"""Shared internal helpers for M3 status/feedback and input widgets."""
from typing import Optional, Tuple, Union

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from ...common.design_tokens import (
    SemanticColor,
    designMetric,
    semanticColor,
)
from ...common.icon import FluentIconBase, drawIcon


def isQtValid(obj) -> bool:
    if obj is None:
        return False
    try:
        from shiboken6 import isValid
        return bool(isValid(obj))
    except Exception:
        return True


def elideText(
    widget: QWidget,
    text: str,
    maxWidth: int,
    mode: Qt.TextElideMode = Qt.ElideRight,
) -> Tuple[str, bool]:
    """Elide text using widget fontMetrics and return (displayText, wasElided)."""
    if not text:
        return "", False
    avail = max(0, int(maxWidth))
    if avail <= 0:
        return text, False
    fm = widget.fontMetrics()
    if fm.horizontalAdvance(text) <= avail:
        return text, False
    elided = fm.elidedText(text, mode, avail)
    return elided, elided != text


def blendColors(base: QColor, overlay: QColor, ratio: float) -> QColor:
    """Linearly interpolate between base and overlay QColors."""
    r = max(0.0, min(1.0, float(ratio)))
    return QColor(
        round(base.red() + (overlay.red() - base.red()) * r),
        round(base.green() + (overlay.green() - base.green()) * r),
        round(base.blue() + (overlay.blue() - base.blue()) * r),
        round(base.alpha() + (overlay.alpha() - base.alpha()) * r),
    )


def drawFocusRing(
    painter: QPainter,
    rect: QRectF,
    radius: float,
    widget: QWidget,
    color: Optional[QColor] = None,
    width: Optional[float] = None,
):
    """Paint a crisp keyboard focus ring using M2 design tokens."""
    ring_color = color if color is not None else semanticColor(SemanticColor.FOCUS_RING, widget=widget)
    ring_width = float(width if width is not None else designMetric("focusRingWidth", widget, 2))
    inset = ring_width / 2.0
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(ring_color, ring_width)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(rect.adjusted(inset, inset, -inset, -inset), radius, radius)
    painter.restore()


def paintIcon(
    icon: Union[str, QIcon, FluentIconBase],
    painter: QPainter,
    rect: QRectF,
    color: Optional[QColor] = None,
    enabled: bool = True,
):
    """Draw a QIcon, FluentIconBase, or path icon with optional tint and disabled opacity."""
    if icon is None:
        return
    painter.save()
    if not enabled:
        painter.setOpacity(0.45)
    if isinstance(icon, FluentIconBase):
        if color is not None:
            try:
                icon.render(painter, rect, fill=color.name())
            except Exception:
                drawIcon(icon, painter, rect)
        else:
            drawIcon(icon, painter, rect)
    elif isinstance(icon, QIcon):
        state = QIcon.Normal if enabled else QIcon.Disabled
        icon.paint(painter, rect.toRect(), Qt.AlignCenter, state)
    else:
        qicon = QIcon(icon)
        state = QIcon.Normal if enabled else QIcon.Disabled
        qicon.paint(painter, rect.toRect(), Qt.AlignCenter, state)
    painter.restore()


class ElidedLabel(QLabel):
    """Single-line label that elides overflow text and auto-updates toolTip."""

    def __init__(
        self,
        text: str = "",
        parent: Optional[QWidget] = None,
        elideMode: Qt.TextElideMode = Qt.ElideRight,
    ):
        super().__init__(parent)
        self._fullText = ""
        self._elideMode = elideMode
        self._explicitToolTip: Optional[str] = None
        self._isElided = False
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(0)
        self.setText(text)

    def fullText(self) -> str:
        return self._fullText

    def isElided(self) -> bool:
        return self._isElided

    def setElideMode(self, mode: Qt.TextElideMode):
        self._elideMode = mode
        self._refreshElide()

    def setText(self, text: str):
        self._fullText = "" if text is None else str(text)
        self._refreshElide()
        self.updateGeometry()

    def setToolTip(self, tip: str):
        self._explicitToolTip = tip if tip else None
        super().setToolTip(tip)

    def clearExplicitToolTip(self):
        self._explicitToolTip = None
        self._refreshElide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refreshElide()

    def changeEvent(self, event):
        super().changeEvent(event)
        self._refreshElide()

    def _refreshElide(self):
        w = self.width()
        if w <= 0:
            self._isElided = False
            super().setText(self._fullText)
            if self._explicitToolTip is None:
                super().setToolTip("")
            return
        display, elided = elideText(self, self._fullText, w, self._elideMode)
        self._isElided = elided
        super().setText(display)
        if self._explicitToolTip is None:
            super().setToolTip(self._fullText if elided else "")

    def minimumSizeHint(self):
        sh = super().minimumSizeHint()
        sh.setWidth(0)
        return sh

    def sizeHint(self):
        fm = self.fontMetrics()
        w = fm.horizontalAdvance(self._fullText) if self._fullText else 0
        h = max(fm.height(), super().sizeHint().height())
        return QSize(w, h)
