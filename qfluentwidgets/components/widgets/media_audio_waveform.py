# coding:utf-8
"""Fluent audio waveform widget rendered from numeric samples."""
from typing import List, Optional, Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.font import getFont
from ...common.material_surface import subscribe_material_surface
from ._m3_utils import blendColors, drawFocusRing


class AudiowaveformWidget(QWidget):
    """Audio waveform display and optional scrubber powered by raw numeric samples."""

    progressChanged = Signal(float)
    seekRequested = Signal(float)
    samplesChanged = Signal(int)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        samples: Optional[Sequence[float]] = None,
        style: str = "bars",
    ):
        super().__init__(parent)
        self._samples: List[float] = []
        self._style = "bars"
        self._autoScale = True
        self._minVal = -1.0
        self._maxVal = 1.0
        self._barWidth = 3.0
        self._barSpacing = 2.0
        self._barRadius = 1.5
        self._progress = 0.0
        self._interactive = True
        self._dragging = False
        self._activeColor: Optional[QColor] = None
        self._inactiveColor: Optional[QColor] = None
        self._placeholderText = "No audio samples"

        self.setWaveformStyle(style)
        if samples is not None:
            self.setSamples(samples)

        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(140, 48)
        subscribe_material_surface(self, self.update)

    # --- Samples API ---

    def samples(self) -> List[float]:
        """Return a copy of the stored sample values."""
        return list(self._samples)

    def setSamples(self, samples: Sequence[float]):
        """Replace waveform samples with a numeric sequence."""
        self._samples = [float(x) for x in (samples or [])]
        self.update()
        self.samplesChanged.emit(len(self._samples))

    def appendSamples(self, samples: Sequence[float]):
        """Append new samples to the waveform (useful for streaming TTS output)."""
        if not samples:
            return
        self._samples.extend(float(x) for x in samples)
        self.update()
        self.samplesChanged.emit(len(self._samples))

    def clearSamples(self):
        """Remove all samples from the waveform."""
        if not self._samples:
            return
        self._samples.clear()
        self._progress = 0.0
        self.update()
        self.samplesChanged.emit(0)

    def setAutoScale(self, enabled: bool):
        """Enable or disable automatic amplitude normalization."""
        self._autoScale = bool(enabled)
        self.update()

    def isAutoScale(self) -> bool:
        """Return whether amplitude auto-scaling is enabled."""
        return self._autoScale

    def setSampleRange(self, min_val: float, max_val: float):
        """Set explicit amplitude bounds and disable auto-scaling."""
        self._minVal = float(min_val)
        self._maxVal = float(max_val)
        self._autoScale = False
        self.update()

    # --- Appearance API ---

    def waveformStyle(self) -> str:
        """Return rendering style (`'bars'`, `'mirror'`, or `'line'`)."""
        return self._style

    def setWaveformStyle(self, style: str):
        """Set rendering style (`'bars'`, `'mirror'`, or `'line'`)."""
        s = str(style).strip().lower()
        if s not in ("bars", "mirror", "line"):
            raise ValueError(f"Unsupported waveform style: {style!r}")
        self._style = s
        self.update()

    def barWidth(self) -> float:
        """Return logical bar width in pixels."""
        return self._barWidth

    def setBarWidth(self, width: float):
        """Set logical bar width in pixels."""
        self._barWidth = max(1.0, float(width))
        self.update()

    def barSpacing(self) -> float:
        """Return logical gap between adjacent bars."""
        return self._barSpacing

    def setBarSpacing(self, spacing: float):
        """Set logical gap between adjacent bars."""
        self._barSpacing = max(0.0, float(spacing))
        self.update()

    def barRadius(self) -> float:
        """Return rounded corner radius for bars."""
        return self._barRadius

    def setBarRadius(self, radius: float):
        """Set rounded corner radius for bars."""
        self._barRadius = max(0.0, float(radius))
        self.update()

    def setActiveColor(self, color: Optional[QColor]):
        """Set color for played portion (None uses theme accent)."""
        self._activeColor = QColor(color) if (color is not None and QColor(color).isValid()) else None
        self.update()

    def setInactiveColor(self, color: Optional[QColor]):
        """Set color for unplayed portion (None uses subtle theme neutral)."""
        self._inactiveColor = QColor(color) if (color is not None and QColor(color).isValid()) else None
        self.update()

    def setPlaceholderText(self, text: str):
        """Set placeholder message displayed when no samples are present."""
        self._placeholderText = str(text)
        self.update()

    # --- Progress / Scrubbing API ---

    def progress(self) -> float:
        """Return playback progress in `[0.0, 1.0]`."""
        return self._progress

    def setProgress(self, progress: float):
        """Set playback progress clamped to `[0.0, 1.0]`."""
        val = max(0.0, min(1.0, float(progress)))
        if abs(val - self._progress) > 1e-9:
            self._progress = val
            self.update()
            self.progressChanged.emit(self._progress)

    def isInteractive(self) -> bool:
        """Return whether pointer click/drag scrubbing is enabled."""
        return self._interactive

    def setInteractive(self, enabled: bool):
        """Enable or disable pointer click/drag scrubbing."""
        self._interactive = bool(enabled)

    # --- Bucket computation ---

    def _computeBuckets(self, bucket_count: int) -> List[float]:
        """Aggregate raw samples into normalized [0.0..1.0] magnitudes."""
        n = len(self._samples)
        if n == 0 or bucket_count <= 0:
            return []
        if self._autoScale:
            peak = max((abs(v) for v in self._samples), default=0.0)
            scale = peak if peak > 1e-12 else 1.0
        else:
            span = max(abs(self._minVal), abs(self._maxVal))
            scale = span if span > 1e-12 else 1.0

        buckets: List[float] = []
        for i in range(bucket_count):
            start = int(i * n / bucket_count)
            end = int((i + 1) * n / bucket_count)
            if end <= start:
                end = min(n, start + 1)
            chunk = self._samples[start:end]
            mag = max(abs(v) for v in chunk) if chunk else 0.0
            buckets.append(max(0.0, min(1.0, mag / scale)))
        return buckets

    def _posToProgress(self, x: float) -> float:
        pad = 8.0
        usable = max(1.0, self.width() - pad * 2)
        return max(0.0, min(1.0, (x - pad) / usable))

    # --- Events ---

    def mousePressEvent(self, event: QMouseEvent):
        if self._interactive and self.isEnabled() and event.button() == Qt.LeftButton and self._samples:
            self._dragging = True
            p = self._posToProgress(event.position().x())
            self.setProgress(p)
            self.seekRequested.emit(p)
            self.setFocus()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._dragging and self._interactive and self.isEnabled():
            p = self._posToProgress(event.position().x())
            self.setProgress(p)
            self.seekRequested.emit(p)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._dragging:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not (self._interactive and self.isEnabled() and self._samples):
            super().keyPressEvent(event)
            return
        step = 0.1 if (event.modifiers() & Qt.ShiftModifier) else 0.02
        if event.key() == Qt.Key_Left:
            p = max(0.0, self._progress - step)
            self.setProgress(p)
            self.seekRequested.emit(p)
            event.accept()
            return
        if event.key() == Qt.Key_Right:
            p = min(1.0, self._progress + step)
            self.setProgress(p)
            self.seekRequested.emit(p)
            event.accept()
            return
        super().keyPressEvent(event)

    def sizeHint(self) -> QSize:
        return QSize(320, 72)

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
        active = QColor(self._activeColor) if self._activeColor is not None else semanticColor(
            SemanticColor.ACCENT if enabled else SemanticColor.TEXT_DISABLED,
            widget=self,
        )
        inactive = QColor(self._inactiveColor) if self._inactiveColor is not None else blendColors(
            bg, semanticColor(SemanticColor.TEXT_SECONDARY, widget=self), 0.35
        )
        if not enabled:
            active.setAlpha(120)
            inactive.setAlpha(90)

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(bounds, radius, radius)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)

        inner = bounds.adjusted(8, 8, -8, -8)
        if not self._samples or inner.width() <= 0 or inner.height() <= 0:
            painter.setFont(getFont(12))
            painter.setPen(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
            painter.drawText(inner, Qt.AlignCenter, self._placeholderText)
            return

        mid_y = inner.center().y()
        max_half_h = inner.height() / 2.0
        progress_x = inner.left() + inner.width() * self._progress

        if self._style == "line":
            count = max(2, int(inner.width() / 2.0))
            buckets = self._computeBuckets(count)
            step = inner.width() / max(1, count - 1)
            path = QPainterPath()
            for i, mag in enumerate(buckets):
                x = inner.left() + i * step
                val = self._samples[min(len(self._samples) - 1, int(i * len(self._samples) / count))]
                sign = 1.0 if val >= 0 else -1.0
                y = mid_y - sign * mag * max_half_h
                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(inactive, 1.8))
            painter.drawPath(path)

            painter.save()
            painter.setClipRect(QRectF(inner.left(), inner.top(), progress_x - inner.left(), inner.height()))
            painter.setPen(QPen(active, 1.8))
            painter.drawPath(path)
            painter.restore()
        else:
            pitch = self._barWidth + self._barSpacing
            count = max(1, int((inner.width() + self._barSpacing) / pitch))
            buckets = self._computeBuckets(count)
            total_w = count * self._barWidth + (count - 1) * self._barSpacing
            x = inner.left() + max(0.0, (inner.width() - total_w) / 2.0)

            painter.setPen(Qt.NoPen)
            for mag in buckets:
                bar_h = max(3.0, mag * inner.height())
                if self._style == "mirror":
                    half = max(1.5, mag * max_half_h)
                    rect = QRectF(x, mid_y - half, self._barWidth, half * 2.0)
                else:
                    rect = QRectF(x, mid_y - bar_h / 2.0, self._barWidth, bar_h)
                bar_center = rect.center().x()
                painter.setBrush(active if bar_center <= progress_x else inactive)
                painter.drawRoundedRect(rect, self._barRadius, self._barRadius)
                x += pitch

        # Playhead indicator line
        if 0.0 < self._progress < 1.0:
            painter.setPen(QPen(active, 1.5))
            painter.drawLine(QPointF(progress_x, inner.top()), QPointF(progress_x, inner.bottom()))
