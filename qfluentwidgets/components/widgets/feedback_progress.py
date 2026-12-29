# coding:utf-8
"""Progress buttons, filled/step progress bars, multi-segment ring, radial gauge, and waiting dialog."""

import math
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import (
    Property,
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QLocale,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from ...common.config import Theme
from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.font import getFont, setFont
from ...common.icon import FluentIconBase
from ...common.material_surface import (
    SurfaceRole,
    SurfaceState,
    control_state_spec,
    is_high_contrast,
    paint_focus_ring,
    subscribe_material_surface,
    surface_spec,
)
from ...common.style_sheet import isDarkTheme, themeColor
from ...common.theme_a11y import composite_color, contrast_ratio
from ..dialog_box.message_box_base import MessageBoxBase
from .button import PushButton
from .progress_ring import IndeterminateProgressRing


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _resolveColor(custom: QColor, fallback: QColor) -> QColor:
    return custom if custom.isValid() else fallback


def _themeEnum() -> Theme:
    return Theme.DARK if isDarkTheme() else Theme.LIGHT


def _semanticAccent(widget: QWidget, customLight: QColor, customDark: QColor) -> QColor:
    custom = customDark if isDarkTheme() else customLight
    if custom.isValid():
        return QColor(custom)
    return surface_spec(widget, SurfaceRole.CONTENT, SurfaceState.NORMAL).accent


def _semanticError(widget: QWidget) -> QColor:
    return semanticColor(SemanticColor.ERROR, _themeEnum(), widget)


def _semanticWarning(widget: QWidget) -> QColor:
    return semanticColor(SemanticColor.WARNING, _themeEnum(), widget)


def _bestForeground(bg: QColor, preferred: Optional[QColor] = None,
                    minRatio: float = 4.5, fallback: Optional[QColor] = None) -> QColor:
    """Choose an opaque foreground color with highest contrast against ``bg``."""
    base_fb = fallback or (QColor("#202020") if isDarkTheme() else QColor("#ffffff"))
    base = bg if bg.alpha() == 255 else composite_color(bg, base_fb)
    if preferred is not None and preferred.isValid() and contrast_ratio(preferred, base) >= minRatio:
        return QColor(preferred)
    black = QColor(0, 0, 0)
    white = QColor(255, 255, 255)
    return black if contrast_ratio(black, base) >= contrast_ratio(white, base) else white


def _isZhLocale(widget: Optional[QWidget] = None) -> bool:
    try:
        loc_name = (widget.locale().name() if widget is not None else QLocale().name()).lower()
    except Exception:
        loc_name = ""
    if not loc_name or loc_name == "c":
        try:
            loc_name = QLocale.system().name().lower()
        except Exception:
            loc_name = "en_us"
    return loc_name.startswith("zh")


def _locText(widget: Optional[QWidget], zh: str, en: str) -> str:
    return zh if _isZhLocale(widget) else en


class ProgressPushButton(PushButton):
    """Push button displaying determinate progress directly inside the button."""

    valueChanged = Signal(int)
    progressChanged = Signal(float)
    finished = Signal()

    def __init__(self, text: str = "", parent: Optional[QWidget] = None,
                 icon: Union[QIcon, str, FluentIconBase, None] = None,
                 minimum: int = 0, maximum: int = 100, useAni: bool = True):
        """Initialize a determinate progress push button.

        Parameters
        ----------
        text: str
            Button display text.
        parent: QWidget, optional
            Parent widget.
        icon: QIcon | str | FluentIconBase, optional
            Optional leading icon.
        minimum: int
            Minimum progress value.
        maximum: int
            Maximum progress value.
        useAni: bool
            Whether value transitions are animated.
        """
        self._minimum = int(minimum)
        self._maximum = max(self._minimum, int(maximum))
        self._value = self._minimum
        self._animatedValue = float(self._minimum)
        self._useAni = bool(useAni)
        self._barStyle = "fill"
        self._isPaused = False
        self._isError = False
        self._showProgressText = False
        self._format = "%p%"
        self._lightBarColor = QColor()
        self._darkBarColor = QColor()
        self._baseText = text
        self._valueAni = None
        super().__init__(parent)
        self.setText(text)
        self.setIcon(icon)

        self._valueAni = QPropertyAnimation(self, b"animatedValue", self)
        self._valueAni.setDuration(180)
        self._valueAni.setEasingCurve(QEasingCurve.OutCubic)
        self.setMinimumHeight(34)
        self.destroyed.connect(self._cleanupAni)
        subscribe_material_surface(self, self._onSurfaceChanged)
        self._applyDensity()
        self._updateA11y()

    def _onSurfaceChanged(self):
        self._applyDensity()
        self.update()

    def _applyDensity(self):
        ctrl_h = int(designMetric("controlHeight", self, 32))
        min_h = 28 if ctrl_h <= 28 else (40 if ctrl_h >= 40 else 34)
        self.setMinimumHeight(min_h)
        self.updateGeometry()

    def _updateA11y(self):
        span = self._maximum - self._minimum
        pct = int(round(self.progress() * 100)) if span > 0 else 0
        if self._isError:
            state = _locText(self, "出错", "Error")
        elif self._isPaused:
            state = _locText(self, "已暂停", "Paused")
        else:
            state = _locText(self, "进度", "Progress")
        self.setAccessibleDescription(f"{state}: {pct}%" if span > 0 else state)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "_isPaused"):
            self._updateA11y()

    def _cleanupAni(self, _obj=None):
        if self._valueAni is not None:
            self._valueAni.stop()

    def _getAnimatedValue(self) -> float:
        return self._animatedValue

    def _setAnimatedValue(self, val: float):
        self._animatedValue = float(val)
        self.update()

    animatedValue = Property(float, _getAnimatedValue, _setAnimatedValue)

    def minimum(self) -> int:
        """Return the minimum progress value."""
        return self._minimum

    def maximum(self) -> int:
        """Return the maximum progress value."""
        return self._maximum

    def setRange(self, minimum: int, maximum: int):
        """Set progress range and clamp the current value."""
        self._minimum = int(minimum)
        self._maximum = max(self._minimum, int(maximum))
        self.setValue(self._value)

    def value(self) -> int:
        """Return the current integer progress value."""
        return self._value

    def setValue(self, value: int):
        """Set progress value clamped to [minimum, maximum]."""
        clamped = int(_clamp(value, self._minimum, self._maximum))
        changed = clamped != self._value
        self._value = clamped

        if self._useAni and self.isVisible() and self._valueAni is not None:
            self._valueAni.stop()
            self._valueAni.setStartValue(self._animatedValue)
            self._valueAni.setEndValue(float(clamped))
            self._valueAni.start()
        else:
            if self._valueAni is not None:
                self._valueAni.stop()
            self._animatedValue = float(clamped)

        self.update()
        self._updateA11y()
        if changed:
            self.valueChanged.emit(clamped)
            self.progressChanged.emit(self.progress())
            if self._maximum > self._minimum and clamped >= self._maximum:
                self.finished.emit()

    def progress(self) -> float:
        """Return normalized progress in [0.0, 1.0]."""
        span = self._maximum - self._minimum
        if span <= 0:
            return 0.0
        return _clamp((self._value - self._minimum) / span, 0.0, 1.0)

    def setProgress(self, ratio: float):
        """Set progress using a normalized float in [0.0, 1.0]."""
        r = _clamp(float(ratio), 0.0, 1.0)
        span = self._maximum - self._minimum
        self.setValue(int(round(self._minimum + span * r)))

    def isUseAni(self) -> bool:
        """Return whether progress updates animate."""
        return self._useAni

    def setUseAni(self, useAni: bool):
        """Enable or disable progress animations."""
        self._useAni = bool(useAni)
        if not self._useAni and self._valueAni is not None:
            self._valueAni.stop()
            self._animatedValue = float(self._value)
            self.update()

    def barStyle(self) -> str:
        """Return bar rendering style ('fill' or 'bottom')."""
        return self._barStyle

    def setBarStyle(self, style: str):
        """Set bar rendering style ('fill' or 'bottom')."""
        if style not in ("fill", "bottom"):
            raise ValueError(f"Unsupported barStyle: {style!r}")
        self._barStyle = style
        self.update()

    def setProgressTextVisible(self, visible: bool):
        """Show or hide formatted percentage text appended to button label."""
        self._showProgressText = bool(visible)
        self.update()

    def isProgressTextVisible(self) -> bool:
        """Return whether formatted progress text is displayed."""
        return self._showProgressText

    def setFormat(self, fmt: str):
        """Set progress text format supporting %p, %v, and %m tokens."""
        self._format = str(fmt)
        self.update()

    def format(self) -> str:
        """Return progress text format string."""
        return self._format

    def setCustomBarColor(self, light, dark):
        """Set custom progress bar colors for light and dark themes."""
        self._lightBarColor = QColor(light)
        self._darkBarColor = QColor(dark)
        self.update()

    def pause(self):
        """Enter paused visual state."""
        self._isPaused = True
        self._updateA11y()
        self.update()

    def resume(self):
        """Clear paused and error visual states."""
        self._isPaused = False
        self._isError = False
        self._updateA11y()
        self.update()

    def setPaused(self, paused: bool):
        """Set paused visual state."""
        self._isPaused = bool(paused)
        self._updateA11y()
        self.update()

    def isPaused(self) -> bool:
        """Return whether the button is in paused state."""
        return self._isPaused

    def error(self):
        """Enter error visual state."""
        self._isError = True
        self._updateA11y()
        self.update()

    def setError(self, isError: bool):
        """Set error visual state."""
        self._isError = bool(isError)
        if not self._isError:
            self._isPaused = False
        self._updateA11y()
        self.update()

    def isError(self) -> bool:
        """Return whether the button is in error state."""
        return self._isError

    def barColor(self) -> QColor:
        """Return the effective progress bar color for the current theme and state."""
        if self._isError:
            return _semanticError(self)
        if self._isPaused:
            return _semanticWarning(self)
        return _semanticAccent(self, self._lightBarColor, self._darkBarColor)

    def reset(self):
        """Reset value to minimum and clear paused/error states."""
        self._isPaused = False
        self._isError = False
        self.setValue(self._minimum)

    def _progressText(self) -> str:
        span = self._maximum - self._minimum
        if span <= 0:
            return ""
        pct = int(round(self.progress() * 100))
        return (
            self._format.replace("%p", str(pct))
            .replace("%v", str(self._value))
            .replace("%m", str(span))
        )

    def hideEvent(self, e):
        if self._valueAni is not None and self._valueAni.state() == QAbstractAnimation.Running:
            self._valueAni.stop()
            self._animatedValue = float(self._value)
        super().hideEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        span = self._maximum - self._minimum
        ratio = 0.0 if span <= 0 else _clamp((self._animatedValue - self._minimum) / span, 0.0, 1.0)

        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)

        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        hc = is_high_contrast(self)
        radius = float(designMetric("controlRadius", self, 4))
        if int(designMetric("controlHeight", self, 32)) == 32 and radius == 4.0:
            radius = 5.0
        state_spec = control_state_spec(
            self,
            SurfaceRole.INPUT,
            hovered=self.isHover,
            pressed=self.isPressed,
            focused=self.hasFocus(),
            disabled=not self.isEnabled(),
            error=self._isError,
        )
        fill_overlay = QColor()
        if ratio > 0.0:
            painter.save()
            if not self.isEnabled():
                painter.setOpacity(0.4)

            clipPath = QPainterPath()
            clipPath.addRoundedRect(rect, radius, radius)
            painter.setClipPath(clipPath)

            color = QColor(self.barColor())
            if self._barStyle == "bottom":
                barH = 4.0 if hc else 3.0
                barRect = QRectF(rect.left(), rect.bottom() - barH, rect.width() * ratio, barH)
                painter.setPen(Qt.NoPen)
                painter.setBrush(color)
                painter.drawRect(barRect)
            else:
                color.setAlpha(64 if hc else (72 if isDarkTheme() else 56))
                fill_overlay = QColor(color)
                fillRect = QRectF(rect.left(), rect.top(), rect.width() * ratio, rect.height())
                painter.setPen(Qt.NoPen)
                painter.setBrush(color)
                painter.drawRect(fillRect)

                # Thin crisp bottom indicator for exact progress visibility
                edge = QColor(self.barColor())
                painter.setBrush(edge)
                edgeH = 3.5 if hc else 2.5
                painter.drawRect(QRectF(rect.left(), rect.bottom() - edgeH, rect.width() * ratio, edgeH))
            painter.restore()

        if self._showProgressText and span > 0:
            ptxt = self._progressText()
            if ptxt:
                painter.save()
                font_sz = max(11, int(designMetric("inputFontSize", self, 13)) - 1)
                painter.setFont(getFont(font_sz, QFont.DemiBold))
                bg_for_text = state_spec.background
                if fill_overlay.isValid() and ratio > 0.8:
                    bg_for_text = composite_color(fill_overlay, state_spec.background)
                fg = _bestForeground(bg_for_text, preferred=state_spec.foreground, minRatio=4.5)
                if not self.isEnabled():
                    fg.setAlpha(95)
                painter.setPen(fg)
                textRect = QRectF(rect.left() + 8, rect.top(), rect.width() - 18, rect.height())
                painter.drawText(textRect, Qt.AlignRight | Qt.AlignVCenter, ptxt)
                painter.restore()

        if self.hasFocus():
            paint_focus_ring(painter, self, radius)


class IndeterminateProgressPushButton(PushButton):
    """Push button displaying an animated indeterminate loading spinner."""

    loadingChanged = Signal(bool)

    def __init__(self, text: str = "", parent: Optional[QWidget] = None,
                 icon: Union[QIcon, str, FluentIconBase, None] = None,
                 loadingText: str = "", disableWhileLoading: bool = True):
        """Initialize an indeterminate progress push button.

        Parameters
        ----------
        text: str
            Idle button label.
        parent: QWidget, optional
            Parent widget.
        icon: QIcon | str | FluentIconBase, optional
            Optional leading icon when idle.
        loadingText: str
            Optional replacement label shown while loading.
        disableWhileLoading: bool
            If True, suppresses click emissions while loading.
        """
        self._loading = False
        self._idleText = text
        self._loadingText = loadingText
        self._disableWhileLoading = bool(disableWhileLoading)
        self._spinnerSize = 14
        self._customSpinnerSize = False
        self._strokeWidth = 2.0
        self._spinAngle = 0.0
        self._lightSpinnerColor = QColor()
        self._darkSpinnerColor = QColor()
        self._spinAni = None
        super().__init__(parent)
        self.setText(text)
        self.setIcon(icon)

        self._spinAni = QPropertyAnimation(self, b"spinAngle", self)
        self._spinAni.setStartValue(0.0)
        self._spinAni.setEndValue(360.0)
        self._spinAni.setDuration(900)
        self._spinAni.setLoopCount(-1)
        self.setMinimumHeight(34)
        self.destroyed.connect(self._cleanupAni)
        subscribe_material_surface(self, self._onSurfaceChanged)
        self._applyDensity()

    def _onSurfaceChanged(self):
        self._applyDensity()
        self.update()

    def _applyDensity(self):
        ctrl_h = int(designMetric("controlHeight", self, 32))
        min_h = 28 if ctrl_h <= 28 else (40 if ctrl_h >= 40 else 34)
        self.setMinimumHeight(min_h)
        if not self._customSpinnerSize:
            self._spinnerSize = 12 if ctrl_h <= 28 else (16 if ctrl_h >= 40 else 14)
        self.updateGeometry()

    def _updateA11y(self):
        if self._loading:
            self.setAccessibleDescription(_locText(self, "正在加载", "Loading"))
        else:
            self.setAccessibleDescription("")

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.EnabledChange and hasattr(self, "_spinAni"):
            self._syncSpinner()
        elif e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "_loading"):
            self._updateA11y()

    def _cleanupAni(self, _obj=None):
        if self._spinAni is not None:
            self._spinAni.stop()

    def _getSpinAngle(self) -> float:
        return self._spinAngle

    def _setSpinAngle(self, angle: float):
        self._spinAngle = float(angle) % 360.0
        self.update()

    spinAngle = Property(float, _getSpinAngle, _setSpinAngle)

    def setText(self, text: str):
        """Set the idle button text."""
        if not self._loading:
            self._idleText = text
        super().setText(text)

    def loadingText(self) -> str:
        """Return text shown while loading."""
        return self._loadingText

    def setLoadingText(self, text: str):
        """Set text shown while loading."""
        self._loadingText = text
        if self._loading and self._loadingText:
            super().setText(self._loadingText)
        self.update()

    def isLoading(self) -> bool:
        """Return whether the button is currently in loading state."""
        return self._loading

    def isAnimating(self) -> bool:
        """Return whether the spinner animation is actively running."""
        return self._spinAni is not None and self._spinAni.state() == QAbstractAnimation.Running

    def setLoading(self, loading: bool):
        """Toggle loading state and update spinner animation lifecycle."""
        loading = bool(loading)
        if loading == self._loading:
            return
        self._loading = loading
        if loading:
            self._idleText = self.text()
            if self._loadingText:
                super().setText(self._loadingText)
            self.setCursor(Qt.WaitCursor)
            self._syncSpinner()
        else:
            super().setText(self._idleText)
            self.unsetCursor()
            self._stopSpinner()
        self._updateA11y()
        self.update()
        self.loadingChanged.emit(loading)

    def start(self):
        """Start loading state and spinner animation."""
        self.setLoading(True)

    def stop(self):
        """Stop loading state and spinner animation."""
        self.setLoading(False)

    def setDisableWhileLoading(self, disable: bool):
        """Control whether clicks are suppressed while loading."""
        self._disableWhileLoading = bool(disable)

    def isDisableWhileLoading(self) -> bool:
        """Return whether clicks are suppressed while loading."""
        return self._disableWhileLoading

    def setSpinnerSize(self, size: int):
        """Set logical spinner diameter in pixels."""
        self._customSpinnerSize = True
        self._spinnerSize = max(8, int(size))
        self.update()

    def setStrokeWidth(self, width: float):
        """Set spinner arc stroke width."""
        self._strokeWidth = max(1.0, float(width))
        self.update()

    def setCustomSpinnerColor(self, light, dark):
        """Set custom spinner colors for light and dark themes."""
        self._lightSpinnerColor = QColor(light)
        self._darkSpinnerColor = QColor(dark)
        self.update()

    def spinnerColor(self) -> QColor:
        """Return effective spinner color."""
        return _semanticAccent(self, self._lightSpinnerColor, self._darkSpinnerColor)

    def _syncSpinner(self):
        if self._spinAni is None:
            return
        if self._loading and self.isVisible() and self.isEnabled():
            if self._spinAni.state() != QAbstractAnimation.Running:
                self._spinAni.start()
        else:
            self._stopSpinner()

    def _stopSpinner(self):
        if self._spinAni is not None and self._spinAni.state() != QAbstractAnimation.Stopped:
            self._spinAni.stop()

    def mousePressEvent(self, e):
        if self._loading and self._disableWhileLoading:
            e.ignore()
            return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if self._loading and self._disableWhileLoading:
            e.ignore()
            return
        super().mouseReleaseEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        self._syncSpinner()

    def hideEvent(self, e):
        self._stopSpinner()
        super().hideEvent(e)

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        min_h = max(28, self.minimumHeight())
        if self._loading and self.text():
            return QSize(hint.width() + self._spinnerSize + 10, max(min_h, hint.height()))
        return QSize(max(hint.width(), min_h), max(min_h, hint.height()))

    def _drawIcon(self, icon, painter, rect, state=QIcon.Off):
        if self._loading:
            return
        super()._drawIcon(icon, painter, rect, state)

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self._loading:
            return

        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.45)

        d = float(self._spinnerSize)
        if self.text():
            fm = self.fontMetrics()
            tw = fm.horizontalAdvance(self.text())
            totalW = d + 8.0 + tw
            sx = max(8.0, (self.width() - totalW) / 2.0 - 10.0)
        else:
            sx = (self.width() - d) / 2.0
        sy = (self.height() - d) / 2.0
        arcRect = QRectF(sx, sy, d, d)

        hc = is_high_contrast(self)
        track = (
            surface_spec(self, SurfaceRole.INPUT, SurfaceState.NORMAL).border
            if hc
            else (QColor(255, 255, 255, 48) if isDarkTheme() else QColor(0, 0, 0, 32))
        )
        painter.setPen(QPen(track, self._strokeWidth, Qt.SolidLine, Qt.RoundCap))
        painter.drawEllipse(arcRect)

        pen = QPen(self.spinnerColor(), self._strokeWidth, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(pen)
        startDeg = int((-self._spinAngle + 90.0) * 16)
        painter.drawArc(arcRect, startDeg, -110 * 16)

        if self.hasFocus():
            radius = float(designMetric("controlRadius", self, 4))
            if int(designMetric("controlHeight", self, 32)) == 32 and radius == 4.0:
                radius = 5.0
            paint_focus_ring(painter, self, radius)


class FilledProgressBar(QProgressBar):
    """Pill-shaped filled progress bar with thick track, optional label, and status colors."""

    def __init__(self, parent: Optional[QWidget] = None, useAni: bool = True,
                 height: int = 18):
        """Initialize a filled progress bar.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        useAni: bool
            Whether value changes animate smoothly.
        height: int
            Logical height of the progress bar in pixels.
        """
        super().__init__(parent)
        self._val = 0.0
        self._useAni = bool(useAni)
        self._isPaused = False
        self._isError = False
        self._borderRadius: Optional[int] = None
        self.lightBackgroundColor = QColor(0, 0, 0, 24)
        self.darkBackgroundColor = QColor(255, 255, 255, 28)
        self._lightBarColor = QColor()
        self._darkBarColor = QColor()
        self._ani = QPropertyAnimation(self, b"val", self)
        self._ani.setDuration(160)
        self._ani.setEasingCurve(QEasingCurve.OutCubic)

        self.setFixedHeight(max(6, int(height)))
        self.setTextVisible(True)
        self.setAlignment(Qt.AlignCenter)
        setFont(self, 11, QFont.DemiBold)
        self.valueChanged.connect(self._onValueChanged)
        self.setValue(0)
        subscribe_material_surface(self, self.update)
        self.destroyed.connect(self._cleanupAni)

    def _cleanupAni(self, _obj=None):
        if self._ani is not None:
            self._ani.stop()

    def getVal(self) -> float:
        return self._val

    def setVal(self, v: float):
        self._val = float(v)
        self.update()

    val = Property(float, getVal, setVal)

    def isUseAni(self) -> bool:
        """Return whether value transitions animate."""
        return self._useAni

    def setUseAni(self, useAni: bool):
        """Enable or disable value transition animation."""
        self._useAni = bool(useAni)
        if not self._useAni:
            self._ani.stop()
            self._val = float(self.value())
            self.update()

    useAni = Property(bool, isUseAni, setUseAni)

    def borderRadius(self) -> float:
        """Return corner radius; defaults to half height for pill appearance."""
        if self._borderRadius is not None:
            return float(self._borderRadius)
        return self.height() / 2.0

    def setBorderRadius(self, radius: Optional[int]):
        """Set explicit corner radius, or None to use pill rounding."""
        self._borderRadius = int(radius) if radius is not None else None
        self.update()

    def _onValueChanged(self, value: int):
        if not self._useAni or not self.isVisible():
            self._ani.stop()
            self._val = float(value)
            self.update()
            return
        self._ani.stop()
        self._ani.setStartValue(self._val)
        self._ani.setEndValue(float(value))
        self._ani.start()

    def setCustomBarColor(self, light, dark):
        """Set custom bar fill colors for light and dark themes."""
        self._lightBarColor = QColor(light)
        self._darkBarColor = QColor(dark)
        self.update()

    def setCustomBackgroundColor(self, light, dark):
        """Set custom track background colors for light and dark themes."""
        self.lightBackgroundColor = QColor(light)
        self.darkBackgroundColor = QColor(dark)
        self.update()

    def pause(self):
        """Enter paused state."""
        self._isPaused = True
        self.update()

    def resume(self):
        """Clear paused and error states."""
        self._isPaused = False
        self._isError = False
        self.update()

    def setPaused(self, paused: bool):
        """Set paused state."""
        self._isPaused = bool(paused)
        self.update()

    def isPaused(self) -> bool:
        """Return whether the bar is paused."""
        return self._isPaused

    def error(self):
        """Enter error state."""
        self._isError = True
        self.update()

    def setError(self, isError: bool):
        """Set error state."""
        self._isError = bool(isError)
        if not self._isError:
            self._isPaused = False
        self.update()

    def isError(self) -> bool:
        """Return whether the bar is in error state."""
        return self._isError

    def barColor(self) -> QColor:
        """Return effective fill color for the current theme and state."""
        if self._isError:
            return _semanticError(self)
        if self._isPaused:
            return _semanticWarning(self)
        return _semanticAccent(self, self._lightBarColor, self._darkBarColor)

    def valText(self) -> str:
        """Return formatted progress string."""
        span = self.maximum() - self.minimum()
        if span <= 0:
            return ""
        locale = self.locale()
        locale.setNumberOptions(locale.numberOptions() | QLocale.OmitGroupSeparator)
        pct = int(round((self.value() - self.minimum()) * 100 / span))
        return (
            self.format()
            .replace("%m", locale.toString(span))
            .replace("%v", locale.toString(self.value()))
            .replace("%p", locale.toString(pct))
        )

    def hideEvent(self, e):
        if self._ani.state() == QAbstractAnimation.Running:
            self._ani.stop()
            self._val = float(self.value())
        super().hideEvent(e)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.45)

        r = self.borderRadius()
        rect = QRectF(self.rect())
        hc = is_high_contrast(self)
        spec = surface_spec(self, SurfaceRole.CONTENT, SurfaceState.ERROR if self._isError else SurfaceState.NORMAL)

        # Track
        bc = spec.background if hc else (self.darkBackgroundColor if isDarkTheme() else self.lightBackgroundColor)
        if hc:
            painter.setPen(QPen(spec.border, spec.borderWidth))
        else:
            painter.setPen(Qt.NoPen)
        painter.setBrush(bc)
        painter.drawRoundedRect(rect, r, r)

        # Fill
        span = self.maximum() - self.minimum()
        if span > 0:
            ratio = _clamp((self._val - self.minimum()) / span, 0.0, 1.0)
            fillW = rect.width() * ratio
            fillColor = self.barColor()
            if fillW > 0:
                clip = QPainterPath()
                clip.addRoundedRect(rect, r, r)
                painter.save()
                painter.setClipPath(clip)
                painter.setPen(Qt.NoPen)
                painter.setBrush(fillColor)
                painter.drawRoundedRect(
                    QRectF(rect.left(), rect.top(), max(fillW, min(rect.height(), fillW)), rect.height()), r, r
                )
                painter.restore()

            if self.isTextVisible():
                txt = self.valText()
                if txt:
                    painter.setFont(self.font())
                    trackFg = _bestForeground(bc, preferred=spec.foreground, minRatio=4.5)
                    fillFg = _bestForeground(fillColor, minRatio=4.5)
                    if fillW <= 0:
                        painter.setPen(trackFg)
                        painter.drawText(rect, Qt.AlignCenter, txt)
                    elif ratio >= 1.0:
                        painter.setPen(fillFg)
                        painter.drawText(rect, Qt.AlignCenter, txt)
                    else:
                        # Two-pass clip draw so centered label keeps high contrast at every ratio
                        painter.save()
                        painter.setClipRect(QRectF(rect.left() + fillW, rect.top(), rect.width() - fillW, rect.height()))
                        painter.setPen(trackFg)
                        painter.drawText(rect, Qt.AlignCenter, txt)
                        painter.restore()

                        painter.save()
                        painter.setClipRect(QRectF(rect.left(), rect.top(), fillW, rect.height()))
                        painter.setPen(fillFg)
                        painter.drawText(rect, Qt.AlignCenter, txt)
                        painter.restore()

        if self.hasFocus():
            paint_focus_ring(painter, self, r)


class StepStatus(Enum):
    """Status enumeration for individual StepProgressBar nodes."""

    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class StepItem:
    """Data describing a single step in a StepProgressBar."""

    title: str
    description: str = ""
    status: Optional[StepStatus] = None


class StepProgressBar(QWidget):
    """Multi-step progress indicator supporting horizontal and vertical layouts."""

    currentStepChanged = Signal(int)
    stepClicked = Signal(int)

    def __init__(self, steps: Optional[Sequence[Union[str, Tuple[str, str], dict, StepItem]]] = None,
                 parent: Optional[QWidget] = None,
                 orientation: Qt.Orientation = Qt.Horizontal):
        """Initialize a step progress bar.

        Parameters
        ----------
        steps: sequence, optional
            Initial step definitions (strings, (title, desc) tuples, dicts, or StepItem).
        parent: QWidget, optional
            Parent widget.
        orientation: Qt.Orientation
            Horizontal or vertical step layout.
        """
        super().__init__(parent)
        self._steps: List[StepItem] = []
        self._currentStep = -1
        self._orientation = orientation
        self._clickable = False
        self._hoverIndex = -1
        self._nodeRadius = 13
        self._lightAccentColor = QColor()
        self._darkAccentColor = QColor()
        self._nodeCenters: List[QPointF] = []

        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        setFont(self, 12)
        if orientation == Qt.Horizontal:
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        else:
            self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        subscribe_material_surface(self, self._onSurfaceChanged)
        self._applyDensity()

        if steps:
            self.setSteps(steps)
        else:
            self._updateA11y()

    def _onSurfaceChanged(self):
        self._applyDensity()
        self.update()

    def _applyDensity(self):
        ctrl_h = int(designMetric("controlHeight", self, 32))
        self._nodeRadius = 11 if ctrl_h <= 28 else (16 if ctrl_h >= 40 else 13)
        self._titleFontSize = 11 if ctrl_h <= 28 else (13 if ctrl_h >= 40 else 12)
        self._descFontSize = 11 if ctrl_h <= 28 else (12 if ctrl_h >= 40 else 11)
        setFont(self, self._titleFontSize)
        self.updateGeometry()

    def _statusLabel(self, status: StepStatus) -> str:
        if status == StepStatus.COMPLETED:
            return _locText(self, "已完成", "completed")
        if status == StepStatus.ACTIVE:
            return _locText(self, "进行中", "active")
        if status == StepStatus.ERROR:
            return _locText(self, "出错", "error")
        return _locText(self, "待处理", "pending")

    def _updateA11y(self):
        self.setAccessibleName(_locText(self, "步骤进度条", "Step progress bar"))
        if not self._steps or self._currentStep < 0:
            self.setAccessibleDescription(_locText(self, "暂无步骤", "No steps"))
            return
        cur = self._steps[self._currentStep]
        st_label = self._statusLabel(self.stepStatus(self._currentStep))
        self.setAccessibleDescription(
            _locText(
                self,
                f"第 {self._currentStep + 1} / {len(self._steps)} 步：{cur.title}（{st_label}）",
                f"Step {self._currentStep + 1} of {len(self._steps)}: {cur.title} ({st_label})",
            )
        )

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "_steps"):
            self._updateA11y()

    @staticmethod
    def _coerceStep(item) -> StepItem:
        if isinstance(item, StepItem):
            return StepItem(item.title, item.description, item.status)
        if isinstance(item, dict):
            raw_status = item.get("status")
            status = None
            if isinstance(raw_status, StepStatus):
                status = raw_status
            elif isinstance(raw_status, str):
                status = StepStatus(raw_status.lower())
            return StepItem(str(item.get("title", "")), str(item.get("description", "")), status)
        if isinstance(item, (tuple, list)):
            title = str(item[0]) if len(item) >= 1 else ""
            desc = str(item[1]) if len(item) >= 2 else ""
            return StepItem(title, desc)
        return StepItem(str(item))

    def steps(self) -> List[StepItem]:
        """Return a copy of the step list."""
        return [StepItem(s.title, s.description, s.status) for s in self._steps]

    def count(self) -> int:
        """Return the number of steps."""
        return len(self._steps)

    def setSteps(self, steps: Sequence[Union[str, Tuple[str, str], dict, StepItem]]):
        """Replace all steps and reset current index to 0 (or -1 if empty)."""
        self._steps = [self._coerceStep(s) for s in steps]
        self._currentStep = 0 if self._steps else -1
        self._updateA11y()
        self.updateGeometry()
        self.update()

    def addStep(self, title: str, description: str = "") -> int:
        """Append a step and return its index."""
        self._steps.append(StepItem(str(title), str(description)))
        if self._currentStep < 0:
            self._currentStep = 0
        self._updateA11y()
        self.updateGeometry()
        self.update()
        return len(self._steps) - 1

    def currentStep(self) -> int:
        """Return current active step index (-1 if no steps)."""
        return self._currentStep

    def setCurrentStep(self, index: int):
        """Set active step index, clamped to valid range."""
        if not self._steps:
            self._currentStep = -1
            self._updateA11y()
            self.update()
            return
        idx = int(_clamp(index, 0, len(self._steps) - 1))
        if idx != self._currentStep:
            self._currentStep = idx
            self._updateA11y()
            self.update()
            self.currentStepChanged.emit(idx)
        else:
            self._updateA11y()
            self.update()

    def nextStep(self):
        """Advance to the next step if possible."""
        if self._steps:
            self.setCurrentStep(self._currentStep + 1)

    def previousStep(self):
        """Move back to the previous step if possible."""
        if self._steps:
            self.setCurrentStep(self._currentStep - 1)

    def setStepStatus(self, index: int, status: Optional[Union[StepStatus, str]]):
        """Override the visual status of a specific step."""
        if not (0 <= index < len(self._steps)):
            raise IndexError(f"Step index out of range: {index}")
        if status is None:
            self._steps[index].status = None
        elif isinstance(status, StepStatus):
            self._steps[index].status = status
        else:
            self._steps[index].status = StepStatus(str(status).lower())
        self._updateA11y()
        self.update()

    def stepStatus(self, index: int) -> StepStatus:
        """Return the effective status of step at ``index``."""
        if not (0 <= index < len(self._steps)):
            raise IndexError(f"Step index out of range: {index}")
        explicit = self._steps[index].status
        if explicit is not None:
            return explicit
        if index < self._currentStep:
            return StepStatus.COMPLETED
        if index == self._currentStep:
            return StepStatus.ACTIVE
        return StepStatus.PENDING

    def reset(self):
        """Clear explicit step statuses and return to step 0."""
        for s in self._steps:
            s.status = None
        self.setCurrentStep(0 if self._steps else -1)

    def setClickable(self, clickable: bool):
        """Enable or disable clicking step nodes to navigate."""
        self._clickable = bool(clickable)
        self.setCursor(Qt.PointingHandCursor if self._clickable else Qt.ArrowCursor)

    def isClickable(self) -> bool:
        """Return whether step nodes accept clicks."""
        return self._clickable

    def orientation(self) -> Qt.Orientation:
        """Return current layout orientation."""
        return self._orientation

    def setOrientation(self, orientation: Qt.Orientation):
        """Set layout orientation (Horizontal or Vertical)."""
        self._orientation = orientation
        if orientation == Qt.Horizontal:
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        else:
            self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.updateGeometry()
        self.update()

    def setCustomAccentColor(self, light, dark):
        """Set custom accent color for active/completed steps."""
        self._lightAccentColor = QColor(light)
        self._darkAccentColor = QColor(dark)
        self.update()

    def _accentColor(self) -> QColor:
        return _semanticAccent(self, self._lightAccentColor, self._darkAccentColor)

    def _errorColor(self) -> QColor:
        return _semanticError(self)

    def _hasDescriptions(self) -> bool:
        return any(bool(s.description) for s in self._steps)

    def sizeHint(self) -> QSize:
        n = max(1, len(self._steps))
        hasDesc = self._hasDescriptions()
        ctrl_h = int(designMetric("controlHeight", self, 32))
        if ctrl_h <= 28:
            h_desc, h_plain, step_w, v_desc, v_plain = 68, 48, 98, 56, 42
        elif ctrl_h >= 40:
            h_desc, h_plain, step_w, v_desc, v_plain = 88, 66, 128, 72, 56
        else:
            h_desc, h_plain, step_w, v_desc, v_plain = 76, 56, 110, 64, 48
        if self._orientation == Qt.Horizontal:
            return QSize(n * step_w, h_desc if hasDesc else h_plain)
        return QSize(220, n * (v_desc if hasDesc else v_plain))

    def minimumSizeHint(self) -> QSize:
        hasDesc = self._hasDescriptions()
        ctrl_h = int(designMetric("controlHeight", self, 32))
        h_desc, h_plain = (62, 44) if ctrl_h <= 28 else ((80, 60) if ctrl_h >= 40 else (70, 52))
        if self._orientation == Qt.Horizontal:
            return QSize(max(1, len(self._steps)) * 56, h_desc if hasDesc else h_plain)
        return QSize(120, max(1, len(self._steps)) * (38 if ctrl_h <= 28 else (50 if ctrl_h >= 40 else 44)))

    def _hitTest(self, pos: QPointF) -> int:
        r = self._nodeRadius + 6
        for i, c in enumerate(self._nodeCenters):
            dx = pos.x() - c.x()
            dy = pos.y() - c.y()
            if dx * dx + dy * dy <= r * r:
                return i
        return -1

    def mouseMoveEvent(self, e):
        idx = self._hitTest(e.position())
        if idx != self._hoverIndex:
            self._hoverIndex = idx
            self.update()
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        if self._hoverIndex != -1:
            self._hoverIndex = -1
            self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self._clickable and self.isEnabled():
            idx = self._hitTest(e.position())
            if idx >= 0:
                self.stepClicked.emit(idx)
                self.setCurrentStep(idx)
                e.accept()
                return
        super().mousePressEvent(e)

    def keyPressEvent(self, e):
        if not self._steps or not self.isEnabled():
            return super().keyPressEvent(e)
        if e.key() in (Qt.Key_Right, Qt.Key_Down):
            self.nextStep()
            e.accept()
        elif e.key() in (Qt.Key_Left, Qt.Key_Up):
            self.previousStep()
            e.accept()
        elif e.key() == Qt.Key_Home:
            self.setCurrentStep(0)
            e.accept()
        elif e.key() == Qt.Key_End:
            self.setCurrentStep(len(self._steps) - 1)
            e.accept()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and self._clickable:
            self.stepClicked.emit(self._currentStep)
            e.accept()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.45)

        n = len(self._steps)
        self._nodeCenters = []
        if n == 0:
            if self.hasFocus():
                paint_focus_ring(painter, self, 6.0)
            return

        dark = isDarkTheme()
        hc = is_high_contrast(self)
        spec = surface_spec(self, SurfaceRole.CONTENT, SurfaceState.NORMAL)
        accent = self._accentColor()
        errorColor = self._errorColor()
        on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, _themeEnum(), self)
        trackColor = spec.border if hc else (QColor(255, 255, 255, 45) if dark else QColor(0, 0, 0, 36))
        textPrimary = spec.foreground
        textSecondary = spec.secondaryForeground
        r = float(self._nodeRadius)

        if self._orientation == Qt.Horizontal:
            marginX = max(r + 24.0, self.width() / (2.0 * n))
            y = r + 8.0
            span = max(0.0, self.width() - 2.0 * marginX)
            for i in range(n):
                cx = self.width() / 2.0 if n == 1 else marginX + span * (i / (n - 1))
                self._nodeCenters.append(QPointF(cx, y))
        else:
            x = r + 10.0
            marginY = r + 12.0
            span = max(0.0, self.height() - 2.0 * marginY)
            for i in range(n):
                cy = marginY if n == 1 else marginY + span * (i / (n - 1))
                self._nodeCenters.append(QPointF(x, cy))

        # Draw connector lines
        for i in range(n - 1):
            p1 = self._nodeCenters[i]
            p2 = self._nodeCenters[i + 1]
            status_i = self.stepStatus(i)
            lineColor = accent if status_i == StepStatus.COMPLETED else trackColor
            painter.setPen(QPen(lineColor, 2.0, Qt.SolidLine, Qt.RoundCap))
            if self._orientation == Qt.Horizontal:
                painter.drawLine(QPointF(p1.x() + r + 4, p1.y()), QPointF(p2.x() - r - 4, p2.y()))
            else:
                painter.drawLine(QPointF(p1.x(), p1.y() + r + 4), QPointF(p2.x(), p2.y() - r - 4))

        # Draw nodes and labels
        for i, step in enumerate(self._steps):
            c = self._nodeCenters[i]
            status = self.stepStatus(i)
            nodeRect = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)

            if status == StepStatus.COMPLETED:
                painter.setPen(QPen(spec.border, spec.borderWidth) if hc else Qt.NoPen)
                painter.setBrush(accent)
                painter.drawEllipse(nodeRect)
                # Checkmark chosen by WCAG contrast_ratio against accent
                checkFg = _bestForeground(accent, preferred=on_accent, minRatio=4.5)
                painter.setPen(QPen(checkFg, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                path = QPainterPath()
                path.moveTo(c.x() - r * 0.4, c.y() + r * 0.02)
                path.lineTo(c.x() - r * 0.1, c.y() + r * 0.34)
                path.lineTo(c.x() + r * 0.42, c.y() - r * 0.3)
                painter.drawPath(path)
            elif status == StepStatus.ERROR:
                painter.setPen(QPen(spec.border, spec.borderWidth) if hc else Qt.NoPen)
                painter.setBrush(errorColor)
                painter.drawEllipse(nodeRect)
                errFg = _bestForeground(errorColor, minRatio=4.5)
                painter.setPen(QPen(errFg, 2.0, Qt.SolidLine, Qt.RoundCap))
                d = r * 0.34
                painter.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
                painter.drawLine(QPointF(c.x() + d, c.y() - d), QPointF(c.x() - d, c.y() + d))
            elif status == StepStatus.ACTIVE:
                nodeBg = spec.background if hc else (QColor(255, 255, 255, 20) if dark else QColor(255, 255, 255))
                effectiveBg = composite_color(nodeBg, spec.background)
                painter.setPen(QPen(accent, 2.5 if hc else 2.0))
                painter.setBrush(nodeBg)
                painter.drawEllipse(nodeRect)
                activeFg = accent if contrast_ratio(accent, effectiveBg) >= 3.0 else _bestForeground(effectiveBg, preferred=textPrimary, minRatio=4.5)
                painter.setFont(getFont(max(10, self._titleFontSize - 1), QFont.DemiBold))
                painter.setPen(activeFg)
                painter.drawText(nodeRect, Qt.AlignCenter, str(i + 1))
            else:
                hoverBg = spec.background if hc else (QColor(255, 255, 255, 18) if dark else QColor(0, 0, 0, 12))
                painter.setPen(QPen(trackColor, float(spec.borderWidth) if hc else 1.5))
                painter.setBrush(hoverBg if (self._clickable and i == self._hoverIndex) else Qt.NoBrush)
                painter.drawEllipse(nodeRect)
                painter.setFont(getFont(max(10, self._titleFontSize - 1), QFont.Normal))
                painter.setPen(textSecondary)
                painter.drawText(nodeRect, Qt.AlignCenter, str(i + 1))

            # Text labels
            titleColor = textPrimary if status in (StepStatus.ACTIVE, StepStatus.COMPLETED) else (
                errorColor if status == StepStatus.ERROR else textSecondary
            )
            titleFont = getFont(self._titleFontSize, QFont.DemiBold if status == StepStatus.ACTIVE else QFont.Normal)
            descFont = getFont(self._descFontSize, QFont.Normal)

            if self._orientation == Qt.Horizontal:
                cellW = max(54.0, self.width() / n - 8.0)
                titleRect = QRectF(c.x() - cellW / 2.0, c.y() + r + 5.0, cellW, 18.0)
                painter.setFont(titleFont)
                painter.setPen(titleColor)
                elided = painter.fontMetrics().elidedText(step.title, Qt.ElideRight, int(cellW))
                painter.drawText(titleRect, Qt.AlignCenter, elided)
                if step.description:
                    descRect = QRectF(c.x() - cellW / 2.0, titleRect.bottom() + 1.0, cellW, 16.0)
                    painter.setFont(descFont)
                    painter.setPen(textSecondary)
                    elidedDesc = painter.fontMetrics().elidedText(step.description, Qt.ElideRight, int(cellW))
                    painter.drawText(descRect, Qt.AlignCenter, elidedDesc)
            else:
                tx = c.x() + r + 12.0
                tw = max(40.0, self.width() - tx - 8.0)
                painter.setFont(titleFont)
                painter.setPen(titleColor)
                ty = c.y() - (16.0 if step.description else 9.0)
                elided = painter.fontMetrics().elidedText(step.title, Qt.ElideRight, int(tw))
                painter.drawText(QRectF(tx, ty, tw, 18.0), Qt.AlignLeft | Qt.AlignVCenter, elided)
                if step.description:
                    painter.setFont(descFont)
                    painter.setPen(textSecondary)
                    elidedDesc = painter.fontMetrics().elidedText(step.description, Qt.ElideRight, int(tw))
                    painter.drawText(QRectF(tx, ty + 18.0, tw, 16.0), Qt.AlignLeft | Qt.AlignVCenter, elidedDesc)

        if self.hasFocus():
            paint_focus_ring(painter, self, 6.0)


@dataclass
class RingSegment:
    """Segment descriptor for MultiSegmentProgressRing."""

    value: float
    color: QColor
    label: str = ""


class MultiSegmentProgressRing(QWidget):
    """Circular progress ring displaying multiple color-coded segments."""

    segmentsChanged = Signal()
    segmentClicked = Signal(int)
    segmentHovered = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None, strokeWidth: int = 10,
                 gapAngle: float = 2.0, useAni: bool = True):
        """Initialize a multi-segment progress ring.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        strokeWidth: int
            Ring stroke thickness in logical pixels.
        gapAngle: float
            Angular gap in degrees separating adjacent segments.
        useAni: bool
            Whether segment updates animate from zero.
        """
        super().__init__(parent)
        self._segments: List[RingSegment] = []
        self._total: Optional[float] = None
        self._strokeWidth = max(2, int(strokeWidth))
        self._gapAngle = max(0.0, float(gapAngle))
        self._useAni = bool(useAni)
        self._animFactor = 1.0
        self._textVisible = True
        self._centerTitle = ""
        self._centerSubtitle = ""
        self._hoverIndex = -1
        self._arcSpans: List[Tuple[float, float]] = []
        self.lightBackgroundColor = QColor(0, 0, 0, 28)
        self.darkBackgroundColor = QColor(255, 255, 255, 32)

        self._ani = QPropertyAnimation(self, b"animFactor", self)
        self._ani.setDuration(260)
        self._ani.setEasingCurve(QEasingCurve.OutCubic)

        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedSize(128, 128)
        subscribe_material_surface(self, self.update)
        self.destroyed.connect(self._cleanupAni)

    def _cleanupAni(self, _obj=None):
        if self._ani is not None:
            self._ani.stop()

    def _getAnimFactor(self) -> float:
        return self._animFactor

    def _setAnimFactor(self, factor: float):
        self._animFactor = float(factor)
        self.update()

    animFactor = Property(float, _getAnimFactor, _setAnimFactor)

    @staticmethod
    def _coerceSegment(item) -> RingSegment:
        if isinstance(item, RingSegment):
            return RingSegment(max(0.0, float(item.value)), QColor(item.color), str(item.label))
        if isinstance(item, dict):
            return RingSegment(
                max(0.0, float(item.get("value", 0.0))),
                QColor(item.get("color", themeColor())),
                str(item.get("label", "")),
            )
        if isinstance(item, (tuple, list)):
            value = max(0.0, float(item[0])) if len(item) >= 1 else 0.0
            color = QColor(item[1]) if len(item) >= 2 else themeColor()
            label = str(item[2]) if len(item) >= 3 else ""
            return RingSegment(value, color, label)
        raise TypeError(f"Unsupported segment specification: {item!r}")

    def segments(self) -> List[RingSegment]:
        """Return a copy of the segment list."""
        return [RingSegment(s.value, QColor(s.color), s.label) for s in self._segments]

    def setSegments(self, segments: Iterable[Union[RingSegment, dict, tuple]]):
        """Replace all ring segments."""
        self._segments = [self._coerceSegment(s) for s in segments]
        self._restartAni()
        self.segmentsChanged.emit()

    def addSegment(self, value: float, color: Union[QColor, str], label: str = ""):
        """Append a segment to the ring."""
        self._segments.append(RingSegment(max(0.0, float(value)), QColor(color), str(label)))
        self._restartAni()
        self.segmentsChanged.emit()

    def clearSegments(self):
        """Remove all segments."""
        self._segments.clear()
        self._arcSpans.clear()
        self._hoverIndex = -1
        self.update()
        self.segmentsChanged.emit()

    def _restartAni(self):
        if self._useAni and self.isVisible():
            self._ani.stop()
            self._ani.setStartValue(0.0)
            self._ani.setEndValue(1.0)
            self._ani.start()
        else:
            self._ani.stop()
            self._animFactor = 1.0
            self.update()

    def total(self) -> float:
        """Return the effective total used to compute segment ratios."""
        if self._total is not None and self._total > 0:
            return float(self._total)
        return sum(s.value for s in self._segments)

    def setTotal(self, total: Optional[float]):
        """Set explicit maximum total, or None to auto-sum segment values."""
        self._total = float(total) if total is not None else None
        self.update()

    def strokeWidth(self) -> int:
        """Return stroke width in logical pixels."""
        return self._strokeWidth

    def setStrokeWidth(self, width: int):
        """Set stroke width in logical pixels."""
        self._strokeWidth = max(2, int(width))
        self.update()

    def gapAngle(self) -> float:
        """Return gap angle between segments in degrees."""
        return self._gapAngle

    def setGapAngle(self, degrees: float):
        """Set gap angle between segments in degrees."""
        self._gapAngle = max(0.0, float(degrees))
        self.update()

    def setCenterText(self, title: str, subtitle: str = ""):
        """Set center readout title and optional subtitle."""
        self._centerTitle = str(title)
        self._centerSubtitle = str(subtitle)
        self.update()

    def setTextVisible(self, visible: bool):
        """Show or hide center text readout."""
        self._textVisible = bool(visible)
        self.update()

    def isTextVisible(self) -> bool:
        """Return whether center text is visible."""
        return self._textVisible

    def setCustomBackgroundColor(self, light, dark):
        """Set custom track colors for light and dark themes."""
        self.lightBackgroundColor = QColor(light)
        self.darkBackgroundColor = QColor(dark)
        self.update()

    def _hitTestSegment(self, pos: QPointF) -> int:
        cx, cy = self.width() / 2.0, self.height() / 2.0
        dx, dy = pos.x() - cx, pos.y() - cy
        dist = math.hypot(dx, dy)
        outerR = min(self.width(), self.height()) / 2.0
        innerR = outerR - self._strokeWidth - 4.0
        if not (innerR <= dist <= outerR + 2.0):
            return -1
        # Angle clockwise from 12 o'clock in [0, 360)
        deg = (math.degrees(math.atan2(dx, -dy)) + 360.0) % 360.0
        for i, (start, span) in enumerate(self._arcSpans):
            if span > 0 and start <= deg <= start + span:
                return i
        return -1

    def mouseMoveEvent(self, e):
        idx = self._hitTestSegment(e.position())
        if idx != self._hoverIndex:
            self._hoverIndex = idx
            self.segmentHovered.emit(idx)
            if 0 <= idx < len(self._segments):
                seg = self._segments[idx]
                tot = self.total()
                pct = (seg.value / tot * 100.0) if tot > 0 else 0.0
                tip = f"{seg.label}: {seg.value:g} ({pct:.1f}%)" if seg.label else f"{seg.value:g} ({pct:.1f}%)"
                QToolTip.showText(e.globalPosition().toPoint(), tip, self)
            else:
                QToolTip.hideText()
            self.update()
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        if self._hoverIndex != -1:
            self._hoverIndex = -1
            self.segmentHovered.emit(-1)
            self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            idx = self._hitTestSegment(e.position())
            if idx >= 0:
                self.segmentClicked.emit(idx)
                e.accept()
                return
        super().mousePressEvent(e)

    def hideEvent(self, e):
        if self._ani.state() == QAbstractAnimation.Running:
            self._ani.stop()
            self._animFactor = 1.0
        super().hideEvent(e)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.45)

        cw = float(self._strokeWidth)
        side = min(self.width(), self.height()) - cw - 6.0
        rc = QRectF((self.width() - side) / 2.0, (self.height() - side) / 2.0, side, side)

        # Track
        bc = self.darkBackgroundColor if isDarkTheme() else self.lightBackgroundColor
        painter.setPen(QPen(bc, cw, Qt.SolidLine, Qt.FlatCap))
        painter.drawArc(rc, 0, 360 * 16)

        self._arcSpans = []
        tot = self.total()
        activeSegs = [s for s in self._segments if s.value > 0]
        if tot > 0 and activeSegs:
            gap = self._gapAngle if len(activeSegs) > 1 else 0.0
            cursor = 0.0
            for i, seg in enumerate(self._segments):
                if seg.value <= 0:
                    self._arcSpans.append((cursor, 0.0))
                    continue
                rawSpan = _clamp(seg.value / tot * 360.0, 0.0, 360.0 - cursor)
                drawSpan = max(0.0, rawSpan - gap) * self._animFactor
                self._arcSpans.append((cursor, rawSpan))
                if drawSpan > 0.1:
                    penW = cw + (2.0 if i == self._hoverIndex else 0.0)
                    color = seg.color.lighter(112) if i == self._hoverIndex else seg.color
                    painter.setPen(QPen(color, penW, Qt.SolidLine, Qt.FlatCap))
                    qtStart = int((90.0 - cursor - gap / 2.0) * 16)
                    painter.drawArc(rc, qtStart, -int(drawSpan * 16))
                cursor += rawSpan

        # Center text
        if self._textVisible:
            spec = surface_spec(self, SurfaceRole.CONTENT, SurfaceState.NORMAL)
            fg = spec.foreground
            subFg = spec.secondaryForeground
            sumVal = sum(s.value for s in self._segments)
            title = self._centerTitle if self._centerTitle else f"{sumVal:g}"
            innerRect = rc.adjusted(cw, cw, -cw, -cw)
            if self._centerSubtitle:
                painter.setFont(getFont(18, QFont.DemiBold))
                painter.setPen(fg)
                painter.drawText(innerRect.adjusted(0, -10, 0, -6), Qt.AlignCenter, title)
                painter.setFont(getFont(11, QFont.Normal))
                painter.setPen(subFg)
                painter.drawText(innerRect.adjusted(0, 16, 0, 8), Qt.AlignCenter, self._centerSubtitle)
            else:
                painter.setFont(getFont(18, QFont.DemiBold))
                painter.setPen(fg)
                painter.drawText(innerRect, Qt.AlignCenter, title)

        if self.hasFocus():
            paint_focus_ring(painter, self, min(self.width(), self.height()) / 2.0)


class RadialGauge(QWidget):
    """Dashboard radial gauge with arc, tick marks, threshold zones, and optional needle."""

    valueChanged = Signal(float)

    def __init__(self, parent: Optional[QWidget] = None, minimum: float = 0.0,
                 maximum: float = 100.0, unit: str = "", title: str = "",
                 useAni: bool = True):
        """Initialize a radial gauge widget.

        Parameters
        ----------
        parent: QWidget, optional
            Parent widget.
        minimum: float
            Minimum gauge value.
        maximum: float
            Maximum gauge value.
        unit: str
            Unit suffix displayed beside or beneath the value.
        title: str
            Optional descriptive label.
        useAni: bool
            Whether value changes animate smoothly.
        """
        super().__init__(parent)
        self._minimum = float(minimum)
        self._maximum = max(self._minimum, float(maximum))
        self._value = self._minimum
        self._animatedValue = self._minimum
        self._unit = str(unit)
        self._title = str(title)
        self._useAni = bool(useAni)
        self._strokeWidth = 10.0
        self._startAngle = 225.0  # degrees, CCW from 3 o'clock (Qt convention)
        self._spanAngle = 270.0   # clockwise sweep magnitude in degrees
        self._tickCount = 5
        self._showTicks = True
        self._showNeedle = False
        self._zones: List[Tuple[float, QColor]] = []
        self._lightAccentColor = QColor()
        self._darkAccentColor = QColor()

        self._ani = QPropertyAnimation(self, b"animatedValue", self)
        self._ani.setDuration(220)
        self._ani.setEasingCurve(QEasingCurve.OutCubic)

        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(120, 120)
        self.resize(160, 160)
        subscribe_material_surface(self, self.update)
        self.destroyed.connect(self._cleanupAni)

    def _cleanupAni(self, _obj=None):
        if self._ani is not None:
            self._ani.stop()

    def _getAnimatedValue(self) -> float:
        return self._animatedValue

    def _setAnimatedValue(self, val: float):
        self._animatedValue = float(val)
        self.update()

    animatedValue = Property(float, _getAnimatedValue, _setAnimatedValue)

    def minimum(self) -> float:
        """Return minimum gauge value."""
        return self._minimum

    def maximum(self) -> float:
        """Return maximum gauge value."""
        return self._maximum

    def setRange(self, minimum: float, maximum: float):
        """Set gauge range and clamp current value."""
        self._minimum = float(minimum)
        self._maximum = max(self._minimum, float(maximum))
        self.setValue(self._value)

    def value(self) -> float:
        """Return current gauge value."""
        return self._value

    def setValue(self, value: float):
        """Set gauge value clamped to [minimum, maximum]."""
        clamped = _clamp(float(value), self._minimum, self._maximum)
        changed = clamped != self._value
        self._value = clamped
        if self._useAni and self.isVisible():
            self._ani.stop()
            self._ani.setStartValue(self._animatedValue)
            self._ani.setEndValue(clamped)
            self._ani.start()
        else:
            self._ani.stop()
            self._animatedValue = clamped
        self.update()
        if changed:
            self.valueChanged.emit(clamped)

    def unit(self) -> str:
        """Return display unit string."""
        return self._unit

    def setUnit(self, unit: str):
        """Set display unit string."""
        self._unit = str(unit)
        self.update()

    def title(self) -> str:
        """Return gauge title."""
        return self._title

    def setTitle(self, title: str):
        """Set gauge title."""
        self._title = str(title)
        self.update()

    def setStrokeWidth(self, width: float):
        """Set arc stroke width."""
        self._strokeWidth = max(2.0, float(width))
        self.update()

    def setAngles(self, startAngle: float, spanAngle: float):
        """Set start angle (Qt degrees CCW from 3 o'clock) and clockwise sweep span."""
        self._startAngle = float(startAngle)
        self._spanAngle = _clamp(float(spanAngle), 30.0, 360.0)
        self.update()

    def setTickCount(self, count: int):
        """Set number of major tick marks along the scale."""
        self._tickCount = max(0, int(count))
        self.update()

    def setShowTicks(self, show: bool):
        """Show or hide scale ticks."""
        self._showTicks = bool(show)
        self.update()

    def setShowNeedle(self, show: bool):
        """Show or hide pointer needle."""
        self._showNeedle = bool(show)
        self.update()

    def setZones(self, zones: Sequence[Tuple[float, Union[QColor, str]]]):
        """Set sorted threshold color zones as ``(upper_value, color)`` pairs."""
        self._zones = sorted([(float(v), QColor(c)) for v, c in zones], key=lambda item: item[0])
        self.update()

    def setCustomAccentColor(self, light, dark):
        """Set custom active arc color for light and dark themes."""
        self._lightAccentColor = QColor(light)
        self._darkAccentColor = QColor(dark)
        self.update()

    def _activeColorForValue(self, val: float) -> QColor:
        for threshold, color in self._zones:
            if val <= threshold and color.isValid():
                return color
        if self._zones and self._zones[-1][1].isValid():
            return self._zones[-1][1]
        return _semanticAccent(self, self._lightAccentColor, self._darkAccentColor)

    def sizeHint(self) -> QSize:
        return QSize(160, 160)

    def hideEvent(self, e):
        if self._ani.state() == QAbstractAnimation.Running:
            self._ani.stop()
            self._animatedValue = self._value
        super().hideEvent(e)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.45)

        dark = isDarkTheme()
        cw = self._strokeWidth
        side = min(self.width(), self.height()) - cw - 12.0
        cx, cy = self.width() / 2.0, self.height() / 2.0
        radius = max(10.0, side / 2.0)
        rc = QRectF(cx - radius, cy - radius, side, side)

        # Background track
        track = QColor(255, 255, 255, 34) if dark else QColor(0, 0, 0, 26)
        painter.setPen(QPen(track, cw, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rc, int(self._startAngle * 16), -int(self._spanAngle * 16))

        span = self._maximum - self._minimum
        ratio = 0.0 if span <= 0 else _clamp((self._animatedValue - self._minimum) / span, 0.0, 1.0)
        activeColor = self._activeColorForValue(self._animatedValue)

        if ratio > 0.0:
            painter.setPen(QPen(activeColor, cw, Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(rc, int(self._startAngle * 16), -int(self._spanAngle * ratio * 16))

        # Ticks
        if self._showTicks and self._tickCount >= 2:
            tickColor = QColor(255, 255, 255, 95) if dark else QColor(0, 0, 0, 80)
            painter.setPen(QPen(tickColor, 1.5, Qt.SolidLine, Qt.RoundCap))
            rOuter = radius - cw / 2.0 - 4.0
            rInner = rOuter - 6.0
            for i in range(self._tickCount):
                t = i / (self._tickCount - 1)
                rad = math.radians(self._startAngle - self._spanAngle * t)
                p1 = QPointF(cx + rInner * math.cos(rad), cy - rInner * math.sin(rad))
                p2 = QPointF(cx + rOuter * math.cos(rad), cy - rOuter * math.sin(rad))
                painter.drawLine(p1, p2)

        # Optional needle
        if self._showNeedle:
            rad = math.radians(self._startAngle - self._spanAngle * ratio)
            nLen = radius - cw - 6.0
            tip = QPointF(cx + nLen * math.cos(rad), cy - nLen * math.sin(rad))
            painter.setPen(QPen(activeColor, 2.5, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(cx, cy), tip)
            painter.setPen(Qt.NoPen)
            painter.setBrush(activeColor)
            painter.drawEllipse(QPointF(cx, cy), 4.0, 4.0)

        # Value readout
        spec = surface_spec(self, SurfaceRole.CONTENT, SurfaceState.NORMAL)
        fg = spec.foreground
        subFg = spec.secondaryForeground
        valText = f"{self._value:g}{self._unit}"
        painter.setFont(getFont(max(12, int(side * 0.17)), QFont.DemiBold))
        painter.setPen(fg)
        valRect = QRectF(cx - radius * 0.75, cy - radius * 0.22, radius * 1.5, radius * 0.48)
        painter.drawText(valRect, Qt.AlignCenter, valText)

        if self._title:
            painter.setFont(getFont(11, QFont.Normal))
            painter.setPen(subFg)
            titleRect = QRectF(cx - radius * 0.85, cy + radius * 0.36, radius * 1.7, 20.0)
            painter.drawText(titleRect, Qt.AlignCenter, self._title)

        if self.hasFocus():
            paint_focus_ring(painter, self, 8.0)


class IndeterminateProgressRingDialog(MessageBoxBase):
    """Fluent modal waiting dialog displaying an IndeterminateProgressRing."""

    canceled = Signal()

    def __init__(self, title: str = "Please wait", content: str = "",
                 parent: Optional[QWidget] = None, cancelable: bool = True,
                 ringSize: int = 48):
        """Initialize an indeterminate progress ring waiting dialog.

        Parameters
        ----------
        title: str
            Dialog heading text.
        content: str
            Optional descriptive status text.
        parent: QWidget, optional
            Parent widget.
        cancelable: bool
            Whether the cancel button is visible.
        ringSize: int
            Logical diameter of the spinner ring.
        """
        super().__init__(parent)
        self.titleLabel = QLabel(title, self.widget)
        self.contentLabel = QLabel(content, self.widget)
        self.progressRing = IndeterminateProgressRing(self.widget, start=False)

        setFont(self.titleLabel, 18, QFont.DemiBold)
        setFont(self.contentLabel, 13, QFont.Normal)
        self.contentLabel.setWordWrap(True)
        self.contentLabel.setVisible(bool(content))
        self.progressRing.setFixedSize(max(24, int(ringSize)), max(24, int(ringSize)))
        self.progressRing.setStrokeWidth(4)

        bodyLayout = QHBoxLayout()
        bodyLayout.setSpacing(18)
        bodyLayout.setContentsMargins(0, 4, 0, 4)
        bodyLayout.addWidget(self.progressRing, 0, Qt.AlignVCenter)

        textLayout = QVBoxLayout()
        textLayout.setSpacing(6)
        textLayout.addWidget(self.titleLabel)
        textLayout.addWidget(self.contentLabel)
        bodyLayout.addLayout(textLayout, 1)

        self.viewLayout.addLayout(bodyLayout)
        self.widget.setMinimumWidth(340)

        self.hideYesButton()
        self.cancelButton.setText(self.tr("Cancel"))
        self.setCancelButtonVisible(cancelable)
        self._canceledEmitted = False
        self.rejected.connect(self._onRejected)
        self.destroyed.connect(self._cleanupRing)

    def _cleanupRing(self, _obj=None):
        if self.progressRing is not None:
            self.progressRing.stop()

    def _onRejected(self):
        self.stop()
        if not self._canceledEmitted:
            self._canceledEmitted = True
            self.canceled.emit()

    def title(self) -> str:
        """Return dialog title."""
        return self.titleLabel.text()

    def setTitle(self, title: str):
        """Set dialog title."""
        self.titleLabel.setText(str(title))

    def content(self) -> str:
        """Return dialog status content."""
        return self.contentLabel.text()

    def setContent(self, content: str):
        """Set dialog status content."""
        self.contentLabel.setText(str(content))
        self.contentLabel.setVisible(bool(content))

    def setCancelButtonVisible(self, visible: bool):
        """Show or hide the cancel button and button bar."""
        self.cancelButton.setVisible(bool(visible))
        self.buttonGroup.setVisible(bool(visible))

    def setCancelButtonText(self, text: str):
        """Set cancel button caption."""
        self.cancelButton.setText(str(text))

    def setRingSize(self, size: int):
        """Set logical spinner ring diameter."""
        s = max(24, int(size))
        self.progressRing.setFixedSize(s, s)

    def setStrokeWidth(self, width: int):
        """Set spinner ring stroke width."""
        self.progressRing.setStrokeWidth(max(2, int(width)))

    def start(self):
        """Start spinner animation."""
        self.progressRing.start()

    def stop(self):
        """Stop spinner animation."""
        self.progressRing.stop()

    def isRunning(self) -> bool:
        """Return whether the spinner animation is active."""
        return self.progressRing.aniGroup.state() == QAbstractAnimation.Running

    def finish(self):
        """Stop the spinner and accept/close the dialog."""
        self.stop()
        self.accept()

    def showEvent(self, e):
        self._canceledEmitted = False
        super().showEvent(e)
        self.start()

    def hideEvent(self, e):
        self.stop()
        super().hideEvent(e)

    def closeEvent(self, e):
        self.stop()
        super().closeEvent(e)

    def accept(self):
        self.stop()
        super().accept()

    def reject(self):
        self.stop()
        if not self._canceledEmitted:
            self._canceledEmitted = True
            self.canceled.emit()
        super().reject()
