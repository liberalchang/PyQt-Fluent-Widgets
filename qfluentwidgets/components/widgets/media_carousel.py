# coding:utf-8
"""Fluent horizontal, vertical, and squeeze carousel widgets."""
from typing import List, Optional, Union

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QEvent,
    QPoint,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QLabel, QWidget

from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.icon import FluentIcon as FIF
from ...common.material_surface import subscribe_material_surface
from ._m3_utils import drawFocusRing
from .button import TransparentToolButton


class _ImageSlide(QLabel):
    """Aspect-ratio-friendly image slide widget."""

    def __init__(self, image: Union[QImage, QPixmap, str], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        if isinstance(image, QPixmap):
            self._pixmap = QPixmap(image)
        elif isinstance(image, QImage):
            self._pixmap = QPixmap.fromImage(image)
        else:
            self._pixmap = QPixmap(str(image)) if image else QPixmap()
        self.setScaledContents(False)

    def paintEvent(self, event):
        if self._pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        scaled = self._pixmap.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)


class _CarouselBase(QWidget):
    """Shared slide management, navigation, indicator dots, and auto-play base."""

    currentIndexChanged = Signal(int)
    itemClicked = Signal(int)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        orientation: Qt.Orientation = Qt.Horizontal,
    ):
        super().__init__(parent)
        self._orientation = orientation
        self._items: List[QWidget] = []
        self._currentIndex = -1
        self._animOffset = 0.0  # signed slide offset during transition (-1..1)
        self._animFromIndex = -1
        self._loopEnabled = True
        self._showNavButtons = True
        self._showIndicators = True
        self._transitionDuration = 260
        self._autoPlayInterval = 3500
        self._autoPlay = False
        self._indicatorRadius = 4.0
        self._indicatorSpacing = 12.0

        self._ani = QPropertyAnimation(self, b"animOffset", self)
        self._ani.setDuration(self._transitionDuration)
        self._ani.setEasingCurve(QEasingCurve.OutCubic)
        self._ani.finished.connect(self._onAniFinished)

        self._autoTimer = QTimer(self)
        self._autoTimer.setInterval(self._autoPlayInterval)
        self._autoTimer.timeout.connect(self.next)

        self._viewport = QWidget(self)
        self._viewport.installEventFilter(self)

        prev_icon = FIF.LEFT_ARROW if orientation == Qt.Horizontal else FIF.UP
        next_icon = FIF.RIGHT_ARROW if orientation == Qt.Horizontal else FIF.DOWN
        self.prevButton = TransparentToolButton(prev_icon, self)
        self.nextButton = TransparentToolButton(next_icon, self)
        self.prevButton.setFixedSize(30, 30)
        self.nextButton.setFixedSize(30, 30)
        self.prevButton.clicked.connect(self.previous)
        self.nextButton.clicked.connect(self.next)
        self.prevButton.raise_()
        self.nextButton.raise_()

        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(200, 140)
        subscribe_material_surface(self, self.update)

    # --- Animation property ---

    def _getAnimOffset(self) -> float:
        return self._animOffset

    def _setAnimOffset(self, value: float):
        self._animOffset = float(value)
        self._layoutSlides()
        self.update()

    animOffset = Property(float, _getAnimOffset, _setAnimOffset)

    def _onAniFinished(self):
        self._animFromIndex = -1
        self._animOffset = 0.0
        self._layoutSlides()
        self.update()

    # --- Public configuration API ---

    def orientation(self) -> Qt.Orientation:
        """Return carousel scroll orientation."""
        return self._orientation

    def count(self) -> int:
        """Return number of slides."""
        return len(self._items)

    def currentIndex(self) -> int:
        """Return the currently active slide index, or -1 if empty."""
        return self._currentIndex

    def itemAt(self, index: int) -> Optional[QWidget]:
        """Return slide widget at `index`, or None if out of bounds."""
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def addWidget(self, widget: QWidget) -> int:
        """Append a widget slide and return its index."""
        return self.insertWidget(len(self._items), widget)

    def addImage(self, image: Union[QImage, QPixmap, str]) -> int:
        """Append an image slide (QImage, QPixmap, or path) and return its index."""
        return self.addWidget(_ImageSlide(image, self._viewport))

    def insertWidget(self, index: int, widget: QWidget) -> int:
        """Insert a widget slide at `index` and return the inserted index."""
        idx = max(0, min(index, len(self._items)))
        widget.setParent(self._viewport)
        widget.show()
        self._items.insert(idx, widget)
        if self._currentIndex == -1:
            self._currentIndex = 0
            self.currentIndexChanged.emit(0)
        elif idx <= self._currentIndex:
            self._currentIndex += 1
        self._layoutSlides()
        self._updateNavVisibility()
        self.update()
        return idx

    def removeWidget(self, widget: QWidget) -> bool:
        """Remove a slide widget from the carousel."""
        for i, item in enumerate(self._items):
            if item is widget:
                self.removeAt(i)
                return True
        return False

    def removeAt(self, index: int) -> Optional[QWidget]:
        """Remove and return the slide widget at `index`."""
        if not (0 <= index < len(self._items)):
            return None
        widget = self._items.pop(index)
        widget.setParent(None)
        if not self._items:
            self._currentIndex = -1
            self._animFromIndex = -1
            self.currentIndexChanged.emit(-1)
        elif index < self._currentIndex:
            self._currentIndex -= 1
        elif index == self._currentIndex:
            self._currentIndex = min(self._currentIndex, len(self._items) - 1)
            self.currentIndexChanged.emit(self._currentIndex)
        self._layoutSlides()
        self._updateNavVisibility()
        self.update()
        return widget

    def clear(self):
        """Remove all slides from the carousel."""
        while self._items:
            w = self._items.pop()
            w.setParent(None)
            w.deleteLater()
        if self._currentIndex != -1:
            self._currentIndex = -1
            self.currentIndexChanged.emit(-1)
        self._animFromIndex = -1
        self._updateNavVisibility()
        self.update()

    def setCurrentIndex(self, index: int, *, animate: bool = True):
        """Switch to slide `index`, optionally animating the transition."""
        if not self._items:
            return
        if self._loopEnabled:
            target = index % len(self._items)
        else:
            target = max(0, min(index, len(self._items) - 1))
        if target == self._currentIndex:
            return

        prev = self._currentIndex
        self._currentIndex = target
        if animate and self.isVisible() and self._transitionDuration > 0 and prev >= 0:
            self._animFromIndex = prev
            direction = 1.0 if (target > prev or (self._loopEnabled and prev == len(self._items) - 1 and target == 0)) else -1.0
            if self._loopEnabled and prev == 0 and target == len(self._items) - 1:
                direction = -1.0
            self._ani.stop()
            self._ani.setDuration(self._transitionDuration)
            self._ani.setStartValue(direction)
            self._ani.setEndValue(0.0)
            self._ani.start()
        else:
            self._ani.stop()
            self._animFromIndex = -1
            self._animOffset = 0.0
            self._layoutSlides()
            self.update()

        self.currentIndexChanged.emit(self._currentIndex)

    def next(self):
        """Advance to the next slide."""
        if not self._items:
            return
        if not self._loopEnabled and self._currentIndex >= len(self._items) - 1:
            return
        self.setCurrentIndex(self._currentIndex + 1)

    def previous(self):
        """Move back to the previous slide."""
        if not self._items:
            return
        if not self._loopEnabled and self._currentIndex <= 0:
            return
        self.setCurrentIndex(self._currentIndex - 1)

    def isLoopEnabled(self) -> bool:
        """Return whether wrapping past first/last slide is enabled."""
        return self._loopEnabled

    def setLoopEnabled(self, enabled: bool):
        """Enable or disable wrap-around looping."""
        self._loopEnabled = bool(enabled)
        self._updateNavVisibility()

    def isAutoPlay(self) -> bool:
        """Return the playback preference, including while temporarily hidden."""
        return self._autoPlay

    def setAutoPlay(self, enabled: bool):
        """Advance automatically while multiple slides are visible."""
        self._autoPlay = bool(enabled)
        self._syncPlayback()

    def _syncPlayback(self):
        if self._autoPlay and self.isVisible() and len(self._items) > 1:
            if not self._autoTimer.isActive():
                self._autoTimer.start()
        else:
            self._autoTimer.stop()

    def showEvent(self, event):
        super().showEvent(event)
        self._syncPlayback()

    def hideEvent(self, event):
        self._autoTimer.stop()
        self._ani.stop()
        self._animOffset = 0.0
        self._animFromIndex = -1
        self._layoutSlides()
        super().hideEvent(event)

    def autoPlayInterval(self) -> int:
        """Return auto-play interval in milliseconds."""
        return self._autoPlayInterval

    def setAutoPlayInterval(self, ms: int):
        """Set auto-play interval in milliseconds."""
        self._autoPlayInterval = max(200, int(ms))
        self._autoTimer.setInterval(self._autoPlayInterval)

    def transitionDuration(self) -> int:
        """Return slide transition animation duration in milliseconds."""
        return self._transitionDuration

    def setTransitionDuration(self, ms: int):
        """Set slide transition animation duration in milliseconds."""
        self._transitionDuration = max(0, int(ms))
        self._ani.setDuration(self._transitionDuration)

    def setNavigationButtonsVisible(self, visible: bool):
        """Show or hide previous/next navigation buttons."""
        self._showNavButtons = bool(visible)
        self._updateNavVisibility()

    def isNavigationButtonsVisible(self) -> bool:
        """Return whether navigation buttons are visible."""
        return self._showNavButtons

    def setIndicatorsVisible(self, visible: bool):
        """Show or hide indicator dots."""
        self._showIndicators = bool(visible)
        self.update()

    def isIndicatorsVisible(self) -> bool:
        """Return whether indicator dots are visible."""
        return self._showIndicators

    # --- Layout helpers ---

    def _updateNavVisibility(self):
        self._syncPlayback()
        has_multi = len(self._items) > 1
        show = self._showNavButtons and has_multi
        self.prevButton.setVisible(show)
        self.nextButton.setVisible(show)
        if show:
            can_prev = self.isEnabled() and (self._loopEnabled or self._currentIndex > 0)
            can_next = self.isEnabled() and (self._loopEnabled or self._currentIndex < len(self._items) - 1)
            self.prevButton.setEnabled(can_prev)
            self.nextButton.setEnabled(can_next)

    def _positionChrome(self):
        self._viewport.setGeometry(self.rect().adjusted(1, 1, -1, -1))
        w, h = self.width(), self.height()
        bw, bh = self.prevButton.width(), self.prevButton.height()
        if self._orientation == Qt.Horizontal:
            self.prevButton.move(8, (h - bh) // 2)
            self.nextButton.move(w - bw - 8, (h - bh) // 2)
        else:
            self.prevButton.move((w - bw) // 2, 8)
            self.nextButton.move((w - bw) // 2, h - bh - 8)
        self.prevButton.raise_()
        self.nextButton.raise_()

    def _layoutSlides(self):
        vw, vh = self._viewport.width(), self._viewport.height()
        if vw <= 0 or vh <= 0:
            return
        for i, item in enumerate(self._items):
            if i == self._currentIndex:
                item.show()
                if self._orientation == Qt.Horizontal:
                    item.setGeometry(QRect(int(round(self._animOffset * vw)), 0, vw, vh))
                else:
                    item.setGeometry(QRect(0, int(round(self._animOffset * vh)), vw, vh))
            elif i == self._animFromIndex and abs(self._animOffset) > 1e-4:
                item.show()
                sign = 1.0 if self._animOffset > 0 else -1.0
                shift = self._animOffset - sign
                if self._orientation == Qt.Horizontal:
                    item.setGeometry(QRect(int(round(shift * vw)), 0, vw, vh))
                else:
                    item.setGeometry(QRect(0, int(round(shift * vh)), vw, vh))
            else:
                item.hide()

    def _indicatorCenters(self) -> List[QPoint]:
        n = len(self._items)
        if n <= 1:
            return []
        total = (n - 1) * self._indicatorSpacing
        pts: List[QPoint] = []
        if self._orientation == Qt.Horizontal:
            start_x = (self.width() - total) / 2.0
            y = self.height() - 14.0
            for i in range(n):
                pts.append(QPoint(int(round(start_x + i * self._indicatorSpacing)), int(round(y))))
        else:
            x = self.width() - 14.0
            start_y = (self.height() - total) / 2.0
            for i in range(n):
                pts.append(QPoint(int(round(x)), int(round(start_y + i * self._indicatorSpacing))))
        return pts

    # --- Events ---

    def eventFilter(self, obj, event):
        if obj is self._viewport and event.type() == QEvent.MouseButtonRelease:
            if event.button() == Qt.LeftButton and self._currentIndex >= 0:
                self.itemClicked.emit(self._currentIndex)
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._positionChrome()
        self._layoutSlides()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange:
            self._updateNavVisibility()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and self.isEnabled() and self._showIndicators:
            pos = event.position().toPoint()
            for idx, center in enumerate(self._indicatorCenters()):
                if (pos - center).manhattanLength() <= 10:
                    self.setCurrentIndex(idx)
                    event.accept()
                    return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return
        if self._orientation == Qt.Horizontal:
            if event.key() == Qt.Key_Left:
                self.previous()
                event.accept()
                return
            if event.key() == Qt.Key_Right:
                self.next()
                event.accept()
                return
        else:
            if event.key() == Qt.Key_Up:
                self.previous()
                event.accept()
                return
            if event.key() == Qt.Key_Down:
                self.next()
                event.accept()
                return
        if event.key() == Qt.Key_Home and self._items:
            self.setCurrentIndex(0)
            event.accept()
            return
        if event.key() == Qt.Key_End and self._items:
            self.setCurrentIndex(len(self._items) - 1)
            event.accept()
            return
        super().keyPressEvent(event)

    def sizeHint(self) -> QSize:
        return QSize(420, 220) if self._orientation == Qt.Horizontal else QSize(260, 320)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        enabled = self.isEnabled()
        radius = float(designMetric("cardRadius", self, 8))
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        bg = semanticColor(
            SemanticColor.BG_SURFACE if enabled else SemanticColor.BG_DISABLED,
            widget=self,
        )
        border = semanticColor(
            SemanticColor.BORDER_DEFAULT if enabled else SemanticColor.BORDER_DISABLED,
            widget=self,
        )
        accent = semanticColor(SemanticColor.ACCENT, widget=self)

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(bounds, radius, radius)

        if self._showIndicators and len(self._items) > 1:
            for idx, center in enumerate(self._indicatorCenters()):
                active = idx == self._currentIndex
                r = self._indicatorRadius + (1.2 if active else 0.0)
                painter.setPen(Qt.NoPen)
                painter.setBrush(accent if active else QColor(140, 140, 140, 150))
                painter.drawEllipse(QRectF(center.x() - r, center.y() - r, r * 2, r * 2))

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)


class HorizontalCarousel(_CarouselBase):
    """Fluent horizontal sliding carousel."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent, orientation=Qt.Horizontal)


class VerticalCarousel(_CarouselBase):
    """Fluent vertical sliding carousel."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent, orientation=Qt.Vertical)


class SqueezeCarousel(_CarouselBase):
    """Accordion-style carousel that expands the active slide and squeezes inactive ones."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        orientation: Qt.Orientation = Qt.Horizontal,
        item_spacing: int = 8,
        squeeze_ratio: float = 0.62,
    ):
        self._itemSpacing = max(0, int(item_spacing))
        self._squeezeRatio = max(0.3, min(0.95, float(squeeze_ratio)))
        self._weights: List[float] = []
        self._startWeights: List[float] = []
        self._targetWeights: List[float] = []
        super().__init__(parent, orientation=orientation)
        self._showNavButtons = True
        self._showIndicators = False
        self._squeezeProgress = 1.0
        self._squeezeAni = QPropertyAnimation(self, b"squeezeProgress", self)
        self._squeezeAni.setDuration(self._transitionDuration)
        self._squeezeAni.setEasingCurve(QEasingCurve.OutCubic)

    def _getSqueezeProgress(self) -> float:
        return self._squeezeProgress

    def _setSqueezeProgress(self, val: float):
        self._squeezeProgress = float(val)
        if self._startWeights and self._targetWeights and len(self._startWeights) == len(self._items):
            self._weights = [
                s + (t - s) * self._squeezeProgress
                for s, t in zip(self._startWeights, self._targetWeights)
            ]
        self._layoutSlides()

    squeezeProgress = Property(float, _getSqueezeProgress, _setSqueezeProgress)

    def itemSpacing(self) -> int:
        """Return gap between squeezed slides in logical pixels."""
        return self._itemSpacing

    def setItemSpacing(self, spacing: int):
        """Set gap between squeezed slides in logical pixels."""
        self._itemSpacing = max(0, int(spacing))
        self._layoutSlides()

    def squeezeRatio(self) -> float:
        """Return target share of viewport space allocated to the active slide (0.3..0.95)."""
        return self._squeezeRatio

    def setSqueezeRatio(self, ratio: float):
        """Set target share of viewport space allocated to the active slide (0.3..0.95)."""
        self._squeezeRatio = max(0.3, min(0.95, float(ratio)))
        self._weights = self._computeTargetWeights()
        self._layoutSlides()

    def _computeTargetWeights(self) -> List[float]:
        n = len(self._items)
        if n == 0:
            return []
        if n == 1:
            return [1.0]
        active = self._squeezeRatio
        inactive = (1.0 - active) / (n - 1)
        return [active if i == self._currentIndex else inactive for i in range(n)]

    def hideEvent(self, event):
        self._squeezeAni.stop()
        self._weights = self._computeTargetWeights()
        super().hideEvent(event)

    def insertWidget(self, index: int, widget: QWidget) -> int:
        idx = super().insertWidget(index, widget)
        widget.installEventFilter(self)
        self._weights = self._computeTargetWeights()
        self._layoutSlides()
        return idx

    def removeAt(self, index: int) -> Optional[QWidget]:
        w = super().removeAt(index)
        if w is not None:
            w.removeEventFilter(self)
        self._weights = self._computeTargetWeights()
        self._layoutSlides()
        return w

    def setCurrentIndex(self, index: int, *, animate: bool = True):
        if not self._items:
            return
        target = (index % len(self._items)) if self._loopEnabled else max(0, min(index, len(self._items) - 1))
        if target == self._currentIndex:
            return
        self._startWeights = list(self._weights) if len(self._weights) == len(self._items) else self._computeTargetWeights()
        self._currentIndex = target
        self._targetWeights = self._computeTargetWeights()
        if animate and self.isVisible() and self._transitionDuration > 0:
            self._squeezeAni.stop()
            self._squeezeAni.setDuration(self._transitionDuration)
            self._squeezeAni.setStartValue(0.0)
            self._squeezeAni.setEndValue(1.0)
            self._squeezeAni.start()
        else:
            self._squeezeAni.stop()
            self._weights = list(self._targetWeights)
            self._squeezeProgress = 1.0
            self._layoutSlides()
        self._updateNavVisibility()
        self.update()
        self.currentIndexChanged.emit(self._currentIndex)

    def _layoutSlides(self):
        n = len(self._items)
        if n == 0:
            return
        vw, vh = self._viewport.width(), self._viewport.height()
        if vw <= 0 or vh <= 0:
            return
        if len(self._weights) != n:
            self._weights = self._computeTargetWeights()
        total_w = sum(self._weights) or 1.0
        gap = self._itemSpacing
        total_gap = gap * (n - 1)
        usable = (vw if self._orientation == Qt.Horizontal else vh) - total_gap
        usable = max(n, usable)

        pos = 0
        for i, item in enumerate(self._items):
            share = self._weights[i] / total_w
            span = int(round(usable * share))
            if i == n - 1:
                span = max(1, (vw if self._orientation == Qt.Horizontal else vh) - pos)
            item.show()
            if self._orientation == Qt.Horizontal:
                item.setGeometry(QRect(pos, 0, max(1, span), vh))
            else:
                item.setGeometry(QRect(0, pos, vw, max(1, span)))
            pos += span + gap

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonRelease and obj in self._items:
            if event.button() == Qt.LeftButton and self.isEnabled():
                idx = self._items.index(obj)
                if idx != self._currentIndex:
                    self.setCurrentIndex(idx)
                self.itemClicked.emit(idx)
                return False
        return super().eventFilter(obj, event)
