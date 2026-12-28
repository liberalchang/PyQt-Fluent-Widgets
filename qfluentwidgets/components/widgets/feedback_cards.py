# coding:utf-8
"""Accent/dashboard card widgets and preset animated skeleton placeholders."""

import math
from typing import List, Optional, Union

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.font import setFont
from ...common.icon import FluentIconBase
from ...common.material_surface import (
    paint_focus_ring,
)
from ...common.style_sheet import isDarkTheme, themeColor
from .card_widget import CardWidget
from .icon_widget import IconWidget
from .skeleton import Skeleton


class AccentCardWidget(CardWidget):
    """Card widget rendered with a theme-aware linear gradient background."""

    def __init__(self, parent: Optional[QWidget] = None,
                 startColor: Union[QColor, str, None] = None,
                 endColor: Union[QColor, str, None] = None,
                 angle: float = 135.0):
        """Initialize an AccentCardWidget.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        startColor: QColor | str, optional
            Gradient start color (defaults to tinted themeColor).
        endColor: QColor | str, optional
            Gradient end color (defaults to card/shifted themeColor).
        angle: float
            Gradient direction in degrees (0 = left-to-right, 90 = top-to-bottom).
        """
        super().__init__(parent)
        self._startColor = QColor(startColor) if startColor is not None else QColor()
        self._endColor = QColor(endColor) if endColor is not None else QColor()
        self._angle = float(angle)
        self._lightAlpha = 235
        self._darkAlpha = 180
        self.setBorderRadius(8)

    def setGradientColors(self, startColor: Union[QColor, str], endColor: Union[QColor, str]):
        """Set explicit gradient start and end colors."""
        self._startColor = QColor(startColor)
        self._endColor = QColor(endColor)
        self.update()

    def setAccentColor(self, color: Union[QColor, str]):
        """Derive a two-stop gradient from a single base accent color."""
        base = QColor(color)
        self._startColor = base
        self._endColor = base.darker(128)
        self.update()

    def clearCustomGradient(self):
        """Revert gradient back to active theme color."""
        self._startColor = QColor()
        self._endColor = QColor()
        self.update()

    def gradientColors(self):
        """Return effective ``(startColor, endColor)`` pair for the current theme."""
        dark = isDarkTheme()
        if self._startColor.isValid() and self._endColor.isValid():
            return QColor(self._startColor), QColor(self._endColor)
        accent = themeColor()
        c1 = QColor(accent)
        c2 = accent.darker(135) if dark else accent.lighter(128)
        c1.setAlpha(self._darkAlpha if dark else self._lightAlpha)
        c2.setAlpha(self._darkAlpha if dark else self._lightAlpha)
        return c1, c2

    def gradientAngle(self) -> float:
        """Return gradient angle in degrees."""
        return self._angle

    def setGradientAngle(self, angle: float):
        """Set gradient angle in degrees."""
        self._angle = float(angle)
        self.update()

    def _gradientForRect(self, rect: QRectF) -> QLinearGradient:
        rad = math.radians(self._angle)
        dx = math.cos(rad)
        dy = math.sin(rad)
        cx, cy = rect.center().x(), rect.center().y()
        halfSpan = (abs(rect.width() * dx) + abs(rect.height() * dy)) / 2.0
        p1 = QPointF(cx - dx * halfSpan, cy - dy * halfSpan)
        p2 = QPointF(cx + dx * halfSpan, cy + dy * halfSpan)
        grad = QLinearGradient(p1, p2)
        c1, c2 = self.gradientColors()
        grad.setColorAt(0.0, c1)
        grad.setColorAt(1.0, c2)
        return grad

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.48)

        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        r = float(self.borderRadius)
        grad = self._gradientForRect(rect)

        painter.setPen(Qt.NoPen)
        painter.setBrush(grad)
        painter.drawRoundedRect(rect, r, r)

        # Hover / press highlight overlay
        if self.isEnabled() and (self.isPressed or self.isHover):
            overlay = QColor(0, 0, 0, 28) if self.isPressed else QColor(255, 255, 255, 26)
            painter.setBrush(overlay)
            painter.drawRoundedRect(rect, r, r)

        # Subtle border
        border = QColor(255, 255, 255, 42) if isDarkTheme() else QColor(0, 0, 0, 24)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, r, r)

        if self.hasFocus():
            paint_focus_ring(painter, self, r)


class DashboardCardWidget(CardWidget):
    """Dashboard metric card showing icon, title, value, subtitle, and trend badge."""

    def __init__(self, title: str = "", value: str = "",
                 subtitle: str = "",
                 icon: Union[FluentIconBase, QIcon, str, None] = None,
                 parent: Optional[QWidget] = None):
        """Initialize a DashboardCardWidget.

        Parameters
        ----------
        title: str
            Metric label displayed at the top.
        value: str
            Primary KPI value text.
        subtitle: str
            Optional secondary description text.
        icon: FluentIconBase | QIcon | str, optional
            Optional leading icon.
        parent: QWidget, optional
            Parent widget.
        """
        super().__init__(parent)
        self.setBorderRadius(8)
        self.setMinimumWidth(180)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(18, 16, 18, 16)
        self.vBoxLayout.setSpacing(6)

        self.headerLayout = QHBoxLayout()
        self.headerLayout.setContentsMargins(0, 0, 0, 0)
        self.headerLayout.setSpacing(8)

        self.iconWidget: Optional[IconWidget] = None
        if icon is not None:
            self.iconWidget = IconWidget(icon, self)
            self.iconWidget.setFixedSize(18, 18)
            self.headerLayout.addWidget(self.iconWidget, 0, Qt.AlignVCenter)

        self.titleLabel = QLabel(title, self)
        setFont(self.titleLabel, 13, QFont.Medium)
        self.headerLayout.addWidget(self.titleLabel, 1, Qt.AlignVCenter)

        self.actionLayout = QHBoxLayout()
        self.actionLayout.setContentsMargins(0, 0, 0, 0)
        self.actionLayout.setSpacing(4)
        self.headerLayout.addLayout(self.actionLayout)

        self.valueRow = QHBoxLayout()
        self.valueRow.setContentsMargins(0, 2, 0, 0)
        self.valueRow.setSpacing(8)

        self.valueLabel = QLabel(value, self)
        setFont(self.valueLabel, 24, QFont.DemiBold)
        self.trendLabel = QLabel("", self)
        setFont(self.trendLabel, 12, QFont.DemiBold)
        self.trendLabel.setVisible(False)
        self._trendPositive: Optional[bool] = None

        self.valueRow.addWidget(self.valueLabel, 0, Qt.AlignVCenter)
        self.valueRow.addWidget(self.trendLabel, 0, Qt.AlignBottom)
        self.valueRow.addStretch(1)

        self.subtitleLabel = QLabel(subtitle, self)
        setFont(self.subtitleLabel, 12, QFont.Normal)
        self.subtitleLabel.setWordWrap(True)
        self.subtitleLabel.setVisible(bool(subtitle))

        self.vBoxLayout.addLayout(self.headerLayout)
        self.vBoxLayout.addLayout(self.valueRow)
        self.vBoxLayout.addWidget(self.subtitleLabel)
        self._applyTextColors()

    def _applyTextColors(self):
        dark = isDarkTheme()
        titleColor = "#D0D0D0" if dark else "#5C5C5C"
        valColor = "#FFFFFF" if dark else "#1F1F1F"
        subColor = "#A8A8A8" if dark else "#6E6E6E"
        self.titleLabel.setStyleSheet(f"color: {titleColor}; background: transparent;")
        self.valueLabel.setStyleSheet(f"color: {valColor}; background: transparent;")
        self.subtitleLabel.setStyleSheet(f"color: {subColor}; background: transparent;")
        self._applyTrendColor()

    def _applyTrendColor(self):
        dark = isDarkTheme()
        if self._trendPositive is True:
            color = "#6CCB5F" if dark else "#0F7B0F"
        elif self._trendPositive is False:
            color = "#FF99A4" if dark else "#C42B1C"
        else:
            color = "#CCCCCC" if dark else "#606060"
        self.trendLabel.setStyleSheet(f"color: {color}; background: transparent;")

    def _onMaterialSurfaceChanged(self):
        super()._onMaterialSurfaceChanged()
        if hasattr(self, "titleLabel"):
            self._applyTextColors()

    def title(self) -> str:
        """Return card title text."""
        return self.titleLabel.text()

    def setTitle(self, title: str):
        """Set card title text."""
        self.titleLabel.setText(str(title))

    def value(self) -> str:
        """Return prominent metric value text."""
        return self.valueLabel.text()

    def setValue(self, value: str):
        """Set prominent metric value text."""
        self.valueLabel.setText(str(value))

    def subtitle(self) -> str:
        """Return subtitle text."""
        return self.subtitleLabel.text()

    def setSubtitle(self, subtitle: str):
        """Set subtitle text."""
        self.subtitleLabel.setText(str(subtitle))
        self.subtitleLabel.setVisible(bool(subtitle))

    def trend(self) -> str:
        """Return trend indicator text."""
        return self.trendLabel.text()

    def setTrend(self, text: str, isPositive: Optional[bool] = None):
        """Set trend indicator badge text and sentiment color."""
        self._trendPositive = isPositive
        self.trendLabel.setText(str(text))
        self.trendLabel.setVisible(bool(text))
        self._applyTrendColor()

    def setIcon(self, icon: Union[FluentIconBase, QIcon, str, None]):
        """Set or clear the header icon."""
        if icon is None:
            if self.iconWidget is not None:
                self.iconWidget.hide()
            return
        if self.iconWidget is None:
            self.iconWidget = IconWidget(icon, self)
            self.iconWidget.setFixedSize(18, 18)
            self.headerLayout.insertWidget(0, self.iconWidget, 0, Qt.AlignVCenter)
        else:
            self.iconWidget.setIcon(icon)
            self.iconWidget.show()

    def addActionWidget(self, widget: QWidget):
        """Add an action widget (button/badge) to the top-right header."""
        self.actionLayout.addWidget(widget)


class ContentDashboardCardWidget(DashboardCardWidget):
    """Dashboard card with dedicated body content container and optional footer."""

    def __init__(self, title: str = "", value: str = "",
                 subtitle: str = "",
                 icon: Union[FluentIconBase, QIcon, str, None] = None,
                 footerText: str = "",
                 parent: Optional[QWidget] = None):
        """Initialize a ContentDashboardCardWidget."""
        super().__init__(title, value, subtitle, icon, parent)
        self.contentWidgetContainer = QWidget(self)
        self.contentLayout = QVBoxLayout(self.contentWidgetContainer)
        self.contentLayout.setContentsMargins(0, 8, 0, 4)
        self.contentLayout.setSpacing(6)
        self.vBoxLayout.addWidget(self.contentWidgetContainer, 1)

        self.footerLayout = QHBoxLayout()
        self.footerLayout.setContentsMargins(0, 4, 0, 0)
        self.footerLayout.setSpacing(8)
        self.footerLabel = QLabel(footerText, self)
        setFont(self.footerLabel, 11, QFont.Normal)
        self.footerLabel.setVisible(bool(footerText))
        self.footerLayout.addWidget(self.footerLabel, 1, Qt.AlignLeft | Qt.AlignVCenter)
        self.vBoxLayout.addLayout(self.footerLayout)
        self._applyTextColors()

    def _applyTextColors(self):
        super()._applyTextColors()
        if hasattr(self, "footerLabel"):
            color = "#9E9E9E" if isDarkTheme() else "#757575"
            self.footerLabel.setStyleSheet(f"color: {color}; background: transparent;")

    def addContentWidget(self, widget: QWidget, stretch: int = 0):
        """Append a widget to the card body container."""
        self.contentLayout.addWidget(widget, stretch)

    def setContentWidget(self, widget: QWidget):
        """Replace body container contents with ``widget``."""
        while self.contentLayout.count():
            item = self.contentLayout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
        self.contentLayout.addWidget(widget)

    def footerText(self) -> str:
        """Return footer text."""
        return self.footerLabel.text()

    def setFooterText(self, text: str):
        """Set footer text."""
        self.footerLabel.setText(str(text))
        self.footerLabel.setVisible(bool(text))

    def addFooterWidget(self, widget: QWidget):
        """Append an auxiliary widget to the right side of the footer."""
        self.footerLayout.addWidget(widget, 0, Qt.AlignRight | Qt.AlignVCenter)


class _SkeletonGroupMixin:
    """Helper mixin coordinating animation state across child Skeleton widgets."""

    _skeletons: List[Skeleton]
    _animated: bool

    def _registerSkeleton(self, skel: Skeleton) -> Skeleton:
        self._skeletons.append(skel)
        return skel

    def isAnimated(self) -> bool:
        """Return whether placeholder animation is enabled."""
        return self._animated

    def setAnimated(self, animated: bool):
        """Enable or disable animation on all child skeleton elements."""
        self._animated = bool(animated)
        for s in self._skeletons:
            s.setAnimated(self._animated)

    def isAnimating(self) -> bool:
        """Return True if any child skeleton is currently animating."""
        return any(s.isAnimating() for s in self._skeletons)

    def start(self):
        """Start animation on all child skeleton elements."""
        self._animated = True
        for s in self._skeletons:
            s.start()

    def stop(self):
        """Stop animation on all child skeleton elements."""
        self._animated = False
        for s in self._skeletons:
            s.stop()


class ArticleSkeleton(QWidget, _SkeletonGroupMixin):
    """Preset loading skeleton layout representing an article card or post."""

    def __init__(self, parent: Optional[QWidget] = None,
                 showImage: bool = True, showMeta: bool = True,
                 lineCount: int = 3, animated: bool = True):
        """Initialize an ArticleSkeleton.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        showImage: bool
            Include top banner image placeholder.
        showMeta: bool
            Include author avatar and meta text line.
        lineCount: int
            Number of body paragraph lines.
        animated: bool
            Whether pulse animation is enabled.
        """
        super().__init__(parent)
        self._skeletons: List[Skeleton] = []
        self._animated = bool(animated)

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.vBoxLayout.setSpacing(12)

        self.imageSkeleton = self._registerSkeleton(
            Skeleton.image(width=320, height=140, parent=self, animated=self._animated)
        )
        self.imageSkeleton.setPlaceholderSize(None, 140)
        self.imageSkeleton.setVisible(bool(showImage))

        self.titleSkeleton = self._registerSkeleton(
            Skeleton.text(lines=1, parent=self, animated=self._animated)
        )
        self.titleSkeleton.setPlaceholderSize(None, 20)

        self.metaContainer = QWidget(self)
        metaLayout = QHBoxLayout(self.metaContainer)
        metaLayout.setContentsMargins(0, 0, 0, 0)
        metaLayout.setSpacing(8)
        self.metaAvatarSkeleton = self._registerSkeleton(
            Skeleton.circle(size=24, parent=self.metaContainer, animated=self._animated)
        )
        self.metaTextSkeleton = self._registerSkeleton(
            Skeleton.text(lines=1, parent=self.metaContainer, width=140, animated=self._animated)
        )
        self.metaTextSkeleton.setPlaceholderSize(140, 12)
        metaLayout.addWidget(self.metaAvatarSkeleton, 0, Qt.AlignVCenter)
        metaLayout.addWidget(self.metaTextSkeleton, 0, Qt.AlignVCenter)
        metaLayout.addStretch(1)
        self.metaContainer.setVisible(bool(showMeta))

        self.bodySkeleton = self._registerSkeleton(
            Skeleton.text(lines=max(1, int(lineCount)), parent=self, animated=self._animated)
        )

        self.vBoxLayout.addWidget(self.imageSkeleton)
        self.vBoxLayout.addWidget(self.titleSkeleton)
        self.vBoxLayout.addWidget(self.metaContainer)
        self.vBoxLayout.addWidget(self.bodySkeleton)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def setShowImage(self, show: bool):
        """Show or hide the banner image placeholder."""
        self.imageSkeleton.setVisible(bool(show))

    def setShowMeta(self, show: bool):
        """Show or hide the author/date meta row."""
        self.metaContainer.setVisible(bool(show))

    def setLineCount(self, count: int):
        """Set number of body text lines."""
        self.bodySkeleton.setLineCount(max(1, int(count)))


class CirclePersonaSkeleton(QWidget, _SkeletonGroupMixin):
    """Preset loading skeleton for a user row with a circular avatar."""

    def __init__(self, parent: Optional[QWidget] = None,
                 avatarSize: int = 44, lineCount: int = 2,
                 showAction: bool = False, animated: bool = True):
        """Initialize a CirclePersonaSkeleton."""
        super().__init__(parent)
        self._skeletons: List[Skeleton] = []
        self._animated = bool(animated)

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.hBoxLayout.setSpacing(12)

        self.avatarSkeleton = self._registerSkeleton(
            Skeleton.circle(size=max(20, int(avatarSize)), parent=self, animated=self._animated)
        )
        self.textSkeleton = self._registerSkeleton(
            Skeleton.text(lines=max(1, int(lineCount)), parent=self, animated=self._animated)
        )
        self.actionSkeleton = self._registerSkeleton(
            Skeleton.rectangle(width=64, height=28, parent=self, radius=6, animated=self._animated)
        )
        self.actionSkeleton.setVisible(bool(showAction))

        self.hBoxLayout.addWidget(self.avatarSkeleton, 0, Qt.AlignVCenter)
        self.hBoxLayout.addWidget(self.textSkeleton, 1, Qt.AlignVCenter)
        self.hBoxLayout.addWidget(self.actionSkeleton, 0, Qt.AlignVCenter)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def setAvatarSize(self, size: int):
        """Set circular avatar placeholder diameter."""
        s = max(20, int(size))
        self.avatarSkeleton.setPlaceholderSize(s, s)

    def setLineCount(self, count: int):
        """Set number of text placeholder lines."""
        self.textSkeleton.setLineCount(max(1, int(count)))

    def setShowAction(self, show: bool):
        """Show or hide trailing action button placeholder."""
        self.actionSkeleton.setVisible(bool(show))


class SquarePersonaSkeleton(QWidget, _SkeletonGroupMixin):
    """Preset loading skeleton for a user/entity row with a rounded square avatar."""

    def __init__(self, parent: Optional[QWidget] = None,
                 avatarSize: int = 44, avatarRadius: int = 8,
                 lineCount: int = 2, showAction: bool = False,
                 animated: bool = True):
        """Initialize a SquarePersonaSkeleton."""
        super().__init__(parent)
        self._skeletons: List[Skeleton] = []
        self._animated = bool(animated)

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.hBoxLayout.setSpacing(12)

        size = max(20, int(avatarSize))
        self.avatarSkeleton = self._registerSkeleton(
            Skeleton.rectangle(width=size, height=size, parent=self,
                               radius=max(0, int(avatarRadius)), animated=self._animated)
        )
        self.textSkeleton = self._registerSkeleton(
            Skeleton.text(lines=max(1, int(lineCount)), parent=self, animated=self._animated)
        )
        self.actionSkeleton = self._registerSkeleton(
            Skeleton.rectangle(width=64, height=28, parent=self, radius=6, animated=self._animated)
        )
        self.actionSkeleton.setVisible(bool(showAction))

        self.hBoxLayout.addWidget(self.avatarSkeleton, 0, Qt.AlignVCenter)
        self.hBoxLayout.addWidget(self.textSkeleton, 1, Qt.AlignVCenter)
        self.hBoxLayout.addWidget(self.actionSkeleton, 0, Qt.AlignVCenter)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def setAvatarSize(self, size: int):
        """Set square avatar placeholder side length."""
        s = max(20, int(size))
        self.avatarSkeleton.setPlaceholderSize(s, s)

    def setAvatarRadius(self, radius: int):
        """Set corner radius of the square avatar placeholder."""
        self.avatarSkeleton.setBorderRadius(max(0, int(radius)))

    def setLineCount(self, count: int):
        """Set number of text placeholder lines."""
        self.textSkeleton.setLineCount(max(1, int(count)))

    def setShowAction(self, show: bool):
        """Show or hide trailing action button placeholder."""
        self.actionSkeleton.setVisible(bool(show))
