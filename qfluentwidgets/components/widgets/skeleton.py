# coding:utf-8
"""Skeleton loading placeholder supporting text lines, rects, circles, and image blocks."""
from enum import Enum
import math
from typing import Optional, Union

from PySide6.QtCore import (
    Property,
    QAbstractAnimation,
    QEvent,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from ...common.design_tokens import (
    MotionToken,
    SemanticColor,
    designMetric,
    designTokens,
    motionDuration,
    semanticColor,
    widgetReducedMotion,
)
from ._m3_utils import blendColors, isQtValid


class SkeletonShape(Enum):
    """Supported Skeleton placeholder shapes."""

    TEXT = "text"
    RECT = "rect"
    CIRCLE = "circle"
    IMAGE = "image"


_SHAPE_ALIASES = {
    "text": SkeletonShape.TEXT,
    "line": SkeletonShape.TEXT,
    "rect": SkeletonShape.RECT,
    "rectangle": SkeletonShape.RECT,
    "circle": SkeletonShape.CIRCLE,
    "avatar": SkeletonShape.CIRCLE,
    "image": SkeletonShape.IMAGE,
}


def _normalizeShape(shape: Union[SkeletonShape, str]) -> SkeletonShape:
    if isinstance(shape, SkeletonShape):
        return shape
    if isinstance(shape, str):
        key = shape.strip().lower()
        if key in _SHAPE_ALIASES:
            return _SHAPE_ALIASES[key]
    raise ValueError(f"Unsupported SkeletonShape: {shape!r}")


class Skeleton(QWidget):
    """Animated loading placeholder honoring MotionToken and reduced motion policy.

    Stops its animation automatically when hidden, reduced-motion is enabled, or destroyed.
    """

    def __init__(
        self,
        shape: Union[SkeletonShape, str] = SkeletonShape.TEXT,
        parent: Optional[QWidget] = None,
        *,
        width: Optional[int] = None,
        height: Optional[int] = None,
        lines: int = 1,
        radius: Optional[int] = None,
        animated: bool = True,
        lineSpacing: Optional[int] = None,
    ):
        super().__init__(parent=parent)
        self._shape = _normalizeShape(shape)
        self._customWidth = int(width) if width is not None else None
        self._customHeight = int(height) if height is not None else None
        self._lineCount = max(1, int(lines))
        self._customRadius = int(radius) if radius is not None else None
        self._lineSpacing = int(lineSpacing) if lineSpacing is not None else None
        self._shouldAnimate = bool(animated)
        self._pulse = 0.0

        self._animation = QPropertyAnimation(self, b"pulse", self)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setLoopCount(-1)

        self.setFocusPolicy(Qt.NoFocus)
        self.setAccessibleName("加载占位")
        if self._shape in (SkeletonShape.TEXT, SkeletonShape.IMAGE):
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        else:
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        designTokens.subscribe(self, self._onTokensChanged)
        self.destroyed.connect(self._cleanup)
        self._applySizeConstraints()
        self._syncAnimation()

    # ------------------------------------------------------------------
    # Qt property for animation
    # ------------------------------------------------------------------
    def _getPulse(self) -> float:
        return self._pulse

    def _setPulse(self, value: float):
        self._pulse = float(value)
        if isQtValid(self):
            self.update()

    pulse = Property(float, _getPulse, _setPulse)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def shape(self) -> SkeletonShape:
        return self._shape

    def setShape(self, shape: Union[SkeletonShape, str]):
        s = _normalizeShape(shape)
        if s == self._shape:
            return
        self._shape = s
        if s in (SkeletonShape.TEXT, SkeletonShape.IMAGE):
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        else:
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._applySizeConstraints()
        self.update()

    def lineCount(self) -> int:
        return self._lineCount

    def setLineCount(self, count: int):
        count = max(1, int(count))
        if count == self._lineCount:
            return
        self._lineCount = count
        self._applySizeConstraints()
        self.update()

    def setBorderRadius(self, radius: Optional[int]):
        self._customRadius = int(radius) if radius is not None else None
        self.update()

    def setPlaceholderSize(self, width: Optional[int] = None, height: Optional[int] = None):
        self._customWidth = int(width) if width is not None else None
        self._customHeight = int(height) if height is not None else None
        self._applySizeConstraints()
        self.update()

    def isAnimated(self) -> bool:
        return self._shouldAnimate

    def setAnimated(self, animated: bool):
        self._shouldAnimate = bool(animated)
        self._syncAnimation()

    def isAnimating(self) -> bool:
        return (
            self._animation is not None
            and isQtValid(self._animation)
            and self._animation.state() == QAbstractAnimation.Running
        )

    def start(self):
        """Request animation start (remains static when reduced motion is active)."""
        self._shouldAnimate = True
        self._syncAnimation()

    def stop(self):
        """Stop animation and reset to calm static appearance."""
        self._shouldAnimate = False
        self._stopAnimationNow()

    # ------------------------------------------------------------------
    # Convenience factories
    # ------------------------------------------------------------------
    @classmethod
    def text(cls, lines: int = 1, parent=None, *, width: Optional[int] = None, animated: bool = True):
        return cls(SkeletonShape.TEXT, parent, width=width, lines=lines, animated=animated)

    @classmethod
    def rectangle(cls, width: int = 160, height: int = 80, parent=None, *, radius: Optional[int] = None, animated: bool = True):
        return cls(SkeletonShape.RECT, parent, width=width, height=height, radius=radius, animated=animated)

    @classmethod
    def circle(cls, size: Optional[int] = None, parent=None, *, animated: bool = True):
        return cls(SkeletonShape.CIRCLE, parent, width=size, height=size, animated=animated)

    @classmethod
    def avatar(cls, size: Optional[int] = None, parent=None, *, animated: bool = True):
        return cls.circle(size=size, parent=parent, animated=animated)

    @classmethod
    def image(cls, width: int = 240, height: int = 140, parent=None, *, radius: Optional[int] = None, animated: bool = True):
        return cls(SkeletonShape.IMAGE, parent, width=width, height=height, radius=radius, animated=animated)

    # ------------------------------------------------------------------
    # Lifecycle & motion sync
    # ------------------------------------------------------------------
    def _stopAnimationNow(self):
        if self._animation is not None and isQtValid(self._animation):
            if self._animation.state() != QAbstractAnimation.Stopped:
                self._animation.stop()
        self._pulse = 0.0
        if isQtValid(self):
            self.update()

    def _syncAnimation(self):
        if not isQtValid(self) or self._animation is None or not isQtValid(self._animation):
            return
        duration = motionDuration(MotionToken.SKELETON, self)
        reduced = widgetReducedMotion(self)
        should_run = self._shouldAnimate and not reduced and duration > 0 and self.isVisible()
        if not should_run:
            self._stopAnimationNow()
            return
        if self._animation.duration() != duration:
            self._animation.setDuration(duration)
        if self._animation.state() != QAbstractAnimation.Running:
            self._animation.start()

    def _cleanup(self, _obj=None):
        designTokens.unsubscribe(self)
        if self._animation is not None and isQtValid(self._animation):
            self._animation.stop()

    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applySizeConstraints()
        self._syncAnimation()
        self.update()

    def _effectiveGap(self) -> int:
        if self._lineSpacing is not None:
            return max(0, self._lineSpacing)
        return int(designMetric("skeletonGap", self, 8))

    def _effectiveHeight(self) -> int:
        if self._shape == SkeletonShape.TEXT:
            lh = self._customHeight if self._customHeight is not None else int(designMetric("skeletonLineHeight", self, 14))
            gap = self._effectiveGap()
            return lh * self._lineCount + gap * (self._lineCount - 1)
        if self._shape == SkeletonShape.CIRCLE:
            return self._customHeight or self._customWidth or int(designMetric("skeletonAvatarSize", self, 40))
        if self._shape == SkeletonShape.IMAGE:
            return self._customHeight if self._customHeight is not None else 140
        return self._customHeight if self._customHeight is not None else int(designMetric("controlHeight", self, 32))

    def _effectiveWidth(self) -> int:
        if self._customWidth is not None:
            return self._customWidth
        if self._shape == SkeletonShape.CIRCLE:
            return self._customHeight or int(designMetric("skeletonAvatarSize", self, 40))
        if self._shape == SkeletonShape.IMAGE:
            return 240
        if self._shape == SkeletonShape.RECT:
            return 160
        return 220

    def _applySizeConstraints(self):
        h = max(4, self._effectiveHeight())
        w = max(4, self._effectiveWidth())
        if self._shape == SkeletonShape.CIRCLE:
            side = max(h, w)
            self.setFixedSize(side, side)
        elif self._shape == SkeletonShape.RECT:
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            self.setFixedSize(w, h)
        else:
            self.setMinimumSize(0, h)
            self.setMaximumSize(16777215, h)
            if self._customWidth is not None:
                self.setFixedWidth(w)
            else:
                self.setMinimumWidth(0)
                self.setMaximumWidth(16777215)
        self.updateGeometry()

    def sizeHint(self) -> QSize:
        return QSize(self._effectiveWidth(), self._effectiveHeight())

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.ParentChange and hasattr(self, "_animation"):
            self._onTokensChanged()

    def showEvent(self, event):
        super().showEvent(event)
        self._syncAnimation()

    def hideEvent(self, event):
        self._stopAnimationNow()
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        base = semanticColor(SemanticColor.BG_ALT, widget=self)
        highlight = semanticColor(SemanticColor.BG_SURFACE, widget=self)
        factor = 0.0
        if self.isAnimating():
            # Smooth sinusoidal pulse between base and highlight
            factor = 0.5 * (1.0 - math.cos(2.0 * math.pi * self._pulse)) * 0.65
        fill = blendColors(base, highlight, factor)

        painter.setPen(Qt.NoPen)
        painter.setBrush(fill)

        ctrl_radius = float(designMetric("controlRadius", self, 4))
        container_radius = float(designMetric("containerRadius", self, 10))
        radius = float(self._customRadius) if self._customRadius is not None else ctrl_radius

        if self._shape == SkeletonShape.TEXT:
            lh = float(self._customHeight if self._customHeight is not None else designMetric("skeletonLineHeight", self, 14))
            gap = float(self._effectiveGap())
            line_radius = float(self._customRadius) if self._customRadius is not None else min(ctrl_radius, lh / 2.0)
            for i in range(self._lineCount):
                w = float(self.width())
                if self._lineCount > 1 and i == self._lineCount - 1:
                    w *= 0.65
                y = i * (lh + gap)
                painter.drawRoundedRect(QRectF(0.0, y, max(0.0, w), lh), line_radius, line_radius)
        elif self._shape == SkeletonShape.CIRCLE:
            side = float(min(self.width(), self.height()))
            rect = QRectF((self.width() - side) / 2.0, (self.height() - side) / 2.0, side, side)
            painter.drawEllipse(rect)
        elif self._shape == SkeletonShape.IMAGE:
            img_radius = float(self._customRadius) if self._customRadius is not None else container_radius
            rect = QRectF(self.rect())
            painter.drawRoundedRect(rect, img_radius, img_radius)
            # Subtle mountain + sun glyph
            icon_color = semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
            s = min(rect.width(), rect.height()) * 0.28
            cx, cy = rect.center().x(), rect.center().y()
            painter.setBrush(icon_color)
            painter.drawEllipse(QPointF(cx - s * 0.45, cy - s * 0.35), s * 0.16, s * 0.16)
            mountains = QPolygonF([
                QPointF(cx - s * 0.9, cy + s * 0.55),
                QPointF(cx - s * 0.25, cy - s * 0.15),
                QPointF(cx + s * 0.15, cy + s * 0.28),
                QPointF(cx + s * 0.48, cy - s * 0.05),
                QPointF(cx + s * 0.9, cy + s * 0.55),
            ])
            painter.drawPolygon(mountains)
        else:
            painter.drawRoundedRect(QRectF(self.rect()), radius, radius)
