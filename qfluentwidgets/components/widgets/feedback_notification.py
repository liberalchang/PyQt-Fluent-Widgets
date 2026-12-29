# coding:utf-8
"""Progress InfoBars, Toast notifications, SimpleToastView, and Pager controls."""

from typing import List, Optional, Union

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QLocale,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.config import Theme
from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.font import setFont
from ...common.icon import FluentIcon as FIF
from ...common.icon import FluentIconBase
from ...common.material_surface import (
    SurfaceRole,
    SurfaceState,
    is_high_contrast,
    paint_focus_ring,
    subscribe_material_surface,
    surface_spec,
)
from ...common.style_sheet import isDarkTheme, themeColor
from ...common.theme_a11y import composite_color, contrast_ratio
from .button import TransparentToolButton
from .info_bar import InfoBar, InfoBarIcon, InfoBarPosition, InfoIconWidget
from .label import BodyLabel
from .progress_bar import IndeterminateProgressBar, ProgressBar
from .progress_ring import ProgressRing


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _themeEnum() -> Theme:
    return Theme.DARK if isDarkTheme() else Theme.LIGHT


def _bestForeground(bg: QColor, preferred: Optional[QColor] = None,
                    minRatio: float = 4.5, fallback: Optional[QColor] = None) -> QColor:
    """Return an opaque foreground color with highest contrast against ``bg``."""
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


def _syncBarHighContrast(owner: QWidget, bar, active_flag_attr: str):
    """Apply semantic high-contrast bar color while active, restoring prior custom colors on exit."""
    hc = is_high_contrast(owner)
    applied = getattr(owner, active_flag_attr, False)
    saved_attr = f"{active_flag_attr}_saved"
    if hc:
        if not applied:
            prev_light = QColor(getattr(bar, "_lightBarColor", QColor()))
            prev_dark = QColor(getattr(bar, "_darkBarColor", QColor()))
            setattr(owner, saved_attr, (prev_light, prev_dark))
        theme = _themeEnum()
        accent = semanticColor(SemanticColor.ACCENT, theme, owner)
        bar.setCustomBarColor(accent, accent)
        setattr(owner, active_flag_attr, True)
    elif applied:
        prev = getattr(owner, saved_attr, (QColor(), QColor()))
        bar.setCustomBarColor(prev[0], prev[1])
        setattr(owner, saved_attr, (QColor(), QColor()))
        setattr(owner, active_flag_attr, False)


class ProgressInfoBar(InfoBar):
    """Information bar containing a determinate ProgressBar."""

    valueChanged = Signal(int)
    finished = Signal()

    def __init__(self, icon: Union[InfoBarIcon, FluentIconBase, QIcon, str],
                 title: str, content: str = "",
                 orient: Qt.Orientation = Qt.Vertical,
                 isClosable: bool = True, duration: int = -1,
                 position: InfoBarPosition = InfoBarPosition.TOP_RIGHT,
                 parent: Optional[QWidget] = None,
                 minimum: int = 0, maximum: int = 100,
                 autoCloseOnFinish: bool = False):
        """Initialize a ProgressInfoBar.

        Parameters
        ----------
        icon: InfoBarIcon | FluentIconBase | QIcon | str
            Leading status icon.
        title: str
            Notification title.
        content: str
            Optional secondary message text.
        orient: Qt.Orientation
            Layout direction of title/content/progress area.
        isClosable: bool
            Whether to show the close button.
        duration: int
            Auto-dismiss timeout in ms. Values ``< 0`` keep the bar open.
        position: InfoBarPosition
            Display position handled by InfoBarManager.
        parent: QWidget, optional
            Parent widget.
        minimum, maximum: int
            Progress range bounds.
        autoCloseOnFinish: bool
            Close automatically when value reaches maximum.
        """
        self._autoCloseOnFinish = bool(autoCloseOnFinish)
        self._autoTimer = None
        self._isClosing = False
        # Pass duration=-1 to base InfoBar so we manage timer safely ourselves.
        super().__init__(icon, title, content, orient, isClosable, -1, position, parent)
        self.duration = int(duration)

        self.progressBar = ProgressBar(self, useAni=False)
        self.progressBar.setMinimumWidth(180)
        self.progressBar.setRange(int(minimum), max(int(minimum), int(maximum)))
        self.progressBar.setValue(int(minimum))
        self.progressTextLabel = BodyLabel("", self)
        setFont(self.progressTextLabel, 11)
        self.progressTextLabel.setVisible(False)

        self._barRow = QHBoxLayout()
        self._barRow.setContentsMargins(0, 4, 0, 2)
        self._barRow.setSpacing(8)
        self._barRow.addWidget(self.progressBar, 1)
        self._barRow.addWidget(self.progressTextLabel, 0, Qt.AlignVCenter)
        self.textLayout.addLayout(self._barRow)

        self._autoTimer = QTimer(self)
        self._autoTimer.setSingleShot(True)
        self._autoTimer.timeout.connect(self._fadeOutSafe)
        self.opacityAni.finished.connect(self.close)
        self.destroyed.connect(self._stopTimers)
        self._hcBarApplied = False
        self.closeButton.setFocusPolicy(Qt.StrongFocus)
        subscribe_material_surface(self, self._applyMetricsAndContrast)
        self._applyMetricsAndContrast()
        self._updatePercentText()
        self._updateA11y()
        self.adjustSize()

    def _applyMetricsAndContrast(self):
        ctrl_h = int(designMetric("controlHeight", self, 32))
        spacing = int(designMetric("spacing", self, 8))
        icon_sz = int(designMetric("iconSize", self, 16))
        font_sz = int(designMetric("statusBarFontSize", self, 11))
        bar_min_w = 140 if ctrl_h <= 28 else (200 if ctrl_h >= 40 else 180)
        self.progressBar.setMinimumWidth(bar_min_w)
        setFont(self.progressTextLabel, font_sz)
        self._barRow.setSpacing(max(4, min(12, spacing)))
        btn_sz = ctrl_h if ctrl_h != 32 else 36
        self.closeButton.setFixedSize(btn_sz, btn_sz)
        self.closeButton.setIconSize(QSize(max(10, icon_sz - 4), max(10, icon_sz - 4)))
        _syncBarHighContrast(self, self.progressBar, "_hcBarApplied")
        self.update()

    def _updateA11y(self):
        title_txt = self.title or _locText(self, "进度通知", "Progress notification")
        self.setAccessibleName(title_txt)
        self.closeButton.setAccessibleName(_locText(self, "关闭通知", "Close notification"))
        self.closeButton.setToolTip(_locText(self, "关闭", "Close"))
        self.progressBar.setAccessibleName(_locText(self, "进度", "Progress"))
        span = self.maximum() - self.minimum()
        pct = int(round(self.progress() * 100)) if span > 0 else 0
        if self.progressBar.isError():
            state = _locText(self, "出错", "Error")
        elif self.progressBar.isPaused():
            state = _locText(self, "已暂停", "Paused")
        else:
            state = _locText(self, "进行中", "In progress")
        desc = f"{pct}% - {state}" if span > 0 else state
        self.progressBar.setAccessibleDescription(desc)
        self.setAccessibleDescription(f"{self.content} ({desc})".strip() if self.content else desc)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "progressBar"):
            self._updateA11y()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.isClosable:
            self.close()
            e.accept()
            return
        super().keyPressEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if is_high_contrast(self) and self.progressBar.isError():
            spec = surface_spec(self, SurfaceRole.POPUP, SurfaceState.ERROR)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(spec.border, spec.borderWidth))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0), 6.0, 6.0)
        if self.hasFocus():
            paint_focus_ring(painter, self, 6.0)

    def _stopTimers(self, _obj=None):
        if self._autoTimer is not None:
            self._autoTimer.stop()

    def _fadeOutSafe(self):
        if self._isClosing:
            return
        self._isClosing = True
        self.opacityAni.stop()
        self.opacityAni.setDuration(180)
        self.opacityAni.setStartValue(self.opacityEffect.opacity())
        self.opacityAni.setEndValue(0.0)
        self.opacityAni.start()

    def showEvent(self, e):
        # Suppress InfoBar's singleShot so hiding the widget cancels dismissal.
        duration, self.duration = self.duration, -1
        try:
            super().showEvent(e)
        finally:
            self.duration = duration
        self._isClosing = False
        self.opacityEffect.setOpacity(1)
        if duration >= 0:
            self._autoTimer.start(duration)

    def hideEvent(self, e):
        self._stopTimers()
        self.opacityAni.stop()
        super().hideEvent(e)

    def closeEvent(self, e):
        self._stopTimers()
        self.opacityAni.stop()
        super().closeEvent(e)

    def minimum(self) -> int:
        """Return progress minimum."""
        return self.progressBar.minimum()

    def maximum(self) -> int:
        """Return progress maximum."""
        return self.progressBar.maximum()

    def setRange(self, minimum: int, maximum: int):
        """Set progress range and clamp current value."""
        mn = int(minimum)
        mx = max(mn, int(maximum))
        previous = self.value()
        self.progressBar.setRange(mn, mx)
        self.setValue(previous)

    def value(self) -> int:
        """Return current progress value."""
        return self.progressBar.value()

    def setValue(self, value: int):
        """Set progress value clamped to [minimum, maximum]."""
        mn, mx = self.minimum(), self.maximum()
        clamped = int(_clamp(value, mn, mx))
        old = self.progressBar.value()
        self.progressBar.setValue(clamped)
        self._updatePercentText()
        self._updateA11y()
        if clamped != old:
            self.valueChanged.emit(clamped)
        if clamped != old and mx > mn and clamped >= mx:
            self.finished.emit()
            if self._autoCloseOnFinish:
                if self._autoTimer is not None:
                    self._autoTimer.start(350)

    def progress(self) -> float:
        """Return normalized progress in [0.0, 1.0]."""
        span = self.maximum() - self.minimum()
        if span <= 0:
            return 0.0
        return _clamp((self.value() - self.minimum()) / span, 0.0, 1.0)

    def setProgress(self, ratio: float):
        """Set progress using a normalized float in [0.0, 1.0]."""
        r = _clamp(float(ratio), 0.0, 1.0)
        span = self.maximum() - self.minimum()
        self.setValue(int(round(self.minimum() + span * r)))

    def setProgressTextVisible(self, visible: bool):
        """Show or hide percentage label beside the progress bar."""
        self.progressTextLabel.setVisible(bool(visible))
        self._updatePercentText()

    def _updatePercentText(self):
        span = self.maximum() - self.minimum()
        if span <= 0:
            self.progressTextLabel.setText("")
            return
        pct = int(round(self.progress() * 100))
        self.progressTextLabel.setText(f"{pct}%")

    def setTitle(self, title: str):
        """Update notification title."""
        self.title = str(title)
        self.titleLabel.setText(self.title)
        self.titleLabel.setVisible(bool(self.title))
        self._updateA11y()

    def setContent(self, content: str):
        """Update notification content text."""
        self.content = str(content)
        self.contentLabel.setText(self.content)
        self.contentLabel.setVisible(bool(self.content))
        self._updateA11y()

    def setAutoCloseOnFinish(self, autoClose: bool):
        """Automatically dismiss when value reaches maximum."""
        self._autoCloseOnFinish = bool(autoClose)

    def pause(self):
        """Set progress bar into paused visual state."""
        self.progressBar.pause()
        self._updateA11y()

    def resume(self):
        """Resume progress bar from paused/error state."""
        self.progressBar.resume()
        self._updateA11y()

    def error(self):
        """Set progress bar into error visual state."""
        self.progressBar.error()
        self._updateA11y()

    @classmethod
    def new(cls, icon, title, content="", orient=Qt.Vertical, isClosable=True,
            duration=-1, position=InfoBarPosition.TOP_RIGHT, parent=None,
            minimum=0, maximum=100, autoCloseOnFinish=False):
        """Create and immediately show a ProgressInfoBar."""
        w = cls(icon, title, content, orient, isClosable, duration, position,
                parent, minimum, maximum, autoCloseOnFinish)
        w.show()
        return w


class RoundProgressInfoBar(ProgressInfoBar):
    """Rounded pill-style ProgressInfoBar featuring a compact ProgressRing."""

    def __init__(self, icon: Union[InfoBarIcon, FluentIconBase, QIcon, str],
                 title: str, content: str = "",
                 orient: Qt.Orientation = Qt.Horizontal,
                 isClosable: bool = True, duration: int = -1,
                 position: InfoBarPosition = InfoBarPosition.TOP_RIGHT,
                 parent: Optional[QWidget] = None,
                 minimum: int = 0, maximum: int = 100,
                 autoCloseOnFinish: bool = False):
        """Initialize a rounded ProgressInfoBar with an embedded ProgressRing."""
        super().__init__(icon, title, content, orient, isClosable, duration,
                         position, parent, minimum, maximum, autoCloseOnFinish)
        self.borderRadius = 18
        self.progressRing = ProgressRing(self, useAni=False)
        self.progressRing.setFixedSize(28, 28)
        self.progressRing.setStrokeWidth(3)
        self.progressRing.setTextVisible(False)
        self.progressRing.setRange(self.minimum(), self.maximum())
        self.progressRing.setValue(self.value())

        # Replace linear progress bar visually with compact ring
        self.progressBar.hide()
        self.progressTextLabel.setVisible(False)
        self.iconWidget.hide()
        self.hBoxLayout.insertWidget(0, self.progressRing, 0, Qt.AlignVCenter)
        self.hBoxLayout.insertSpacing(1, 10)
        self.hBoxLayout.setContentsMargins(14, 8, 10, 8)
        self._applyRoundMetrics()
        self.adjustSize()

    def _applyRoundMetrics(self):
        if not hasattr(self, "progressRing"):
            return
        ctrl_h = int(designMetric("controlHeight", self, 32))
        ring_sz = 24 if ctrl_h <= 28 else (34 if ctrl_h >= 40 else 28)
        self.progressRing.setFixedSize(ring_sz, ring_sz)

    def _applyMetricsAndContrast(self):
        super()._applyMetricsAndContrast()
        self._applyRoundMetrics()

    def setRange(self, minimum: int, maximum: int):
        super().setRange(minimum, maximum)
        if hasattr(self, "progressRing"):
            self.progressRing.setRange(self.minimum(), self.maximum())
            self.progressRing.setValue(self.value())

    def setValue(self, value: int):
        super().setValue(value)
        if hasattr(self, "progressRing"):
            self.progressRing.setValue(self.value())

    def pause(self):
        super().pause()
        if hasattr(self, "progressRing"):
            self.progressRing.pause()

    def resume(self):
        super().resume()
        if hasattr(self, "progressRing"):
            self.progressRing.resume()

    def error(self):
        super().error()
        if hasattr(self, "progressRing"):
            self.progressRing.error()

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        state = SurfaceState.ERROR if self.progressBar.isError() else SurfaceState.NORMAL
        spec = surface_spec(self, SurfaceRole.POPUP, state)
        bg = (self.darkBackgroundColor if isDarkTheme() else self.lightBackgroundColor) or spec.background
        painter.setBrush(bg)
        painter.setPen(QPen(spec.border, spec.borderWidth))
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        r = min(float(self.borderRadius), rect.height() / 2.0)
        painter.drawRoundedRect(rect, r, r)
        if self.hasFocus():
            paint_focus_ring(painter, self, r)


class SimpleToastView(QFrame):
    """Lightweight compact toast notification view."""

    closed = Signal()

    def __init__(self, text: str = "", icon: Union[InfoBarIcon, FluentIconBase, QIcon, str, None] = None,
                 title: str = "", isClosable: bool = False,
                 parent: Optional[QWidget] = None):
        """Initialize a SimpleToastView.

        Parameters
        ----------
        text: str
            Primary toast message.
        icon: InfoBarIcon | FluentIconBase | QIcon | str, optional
            Optional leading icon.
        title: str
            Optional short heading.
        isClosable: bool
            Whether to display a close button.
        parent: QWidget, optional
            Parent widget.
        """
        super().__init__(parent)
        self._icon = icon
        self._borderRadius = 8
        self._lightBg: Optional[QColor] = None
        self._darkBg: Optional[QColor] = None

        self.iconWidget: Optional[QWidget] = None
        self.titleLabel = BodyLabel(title, self)
        self.textLabel = BodyLabel(text, self)
        self.closeButton = TransparentToolButton(FIF.CLOSE, self)

        setFont(self.titleLabel, 13, QFont.DemiBold)
        setFont(self.textLabel, 13, QFont.Normal)
        self.titleLabel.setVisible(bool(title))
        self.textLabel.setVisible(bool(text))
        self.textLabel.setWordWrap(True)

        self.closeButton.setFixedSize(24, 24)
        self.closeButton.setIconSize(QSize(10, 10))
        self.closeButton.setFocusPolicy(Qt.StrongFocus)
        self.closeButton.setVisible(bool(isClosable))
        self.closeButton.clicked.connect(self._onClose)

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(14, 10, 12, 10)
        self.hBoxLayout.setSpacing(10)

        self._textLayout = QVBoxLayout()
        self._textLayout.setContentsMargins(0, 0, 0, 0)
        self._textLayout.setSpacing(2)
        self._textLayout.addWidget(self.titleLabel)
        self._textLayout.addWidget(self.textLabel)

        if icon is not None:
            self.iconWidget = InfoIconWidget(icon, self)
            self.iconWidget.setFixedSize(20, 20)
            self.hBoxLayout.addWidget(self.iconWidget, 0, Qt.AlignVCenter)
        self.hBoxLayout.addLayout(self._textLayout, 1)
        self.hBoxLayout.addWidget(self.closeButton, 0, Qt.AlignVCenter)

        subscribe_material_surface(self, self._applyMetrics)
        self._applyMetrics()
        self._updateA11y()
        self.adjustSize()

    def _applyMetrics(self):
        ctrl_h = int(designMetric("controlHeight", self, 32))
        spacing = int(designMetric("spacing", self, 8))
        pad_x = 10 if ctrl_h <= 28 else (18 if ctrl_h >= 40 else 14)
        pad_y = 6 if ctrl_h <= 28 else (14 if ctrl_h >= 40 else 10)
        self.hBoxLayout.setContentsMargins(pad_x, pad_y, max(8, pad_x - 2), pad_y)
        self.hBoxLayout.setSpacing(max(6, min(14, spacing + 2)))
        btn_sz = 22 if ctrl_h <= 28 else (30 if ctrl_h >= 40 else 24)
        self.closeButton.setFixedSize(btn_sz, btn_sz)
        self.update()

    def _updateA11y(self):
        name = self.titleLabel.text() or self.textLabel.text() or _locText(self, "提示", "Toast")
        self.setAccessibleName(name)
        self.closeButton.setAccessibleName(_locText(self, "关闭提示", "Close toast"))
        self.closeButton.setToolTip(_locText(self, "关闭", "Close"))

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "closeButton"):
            self._updateA11y()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.closeButton.isVisible():
            self._onClose()
            e.accept()
            return
        super().keyPressEvent(e)

    def _onClose(self):
        self.closed.emit()
        self.close()

    def text(self) -> str:
        """Return toast message text."""
        return self.textLabel.text()

    def setText(self, text: str):
        """Set toast message text."""
        self.textLabel.setText(str(text))
        self.textLabel.setVisible(bool(text))
        self.adjustSize()

    def title(self) -> str:
        """Return toast title text."""
        return self.titleLabel.text()

    def setTitle(self, title: str):
        """Set toast title text."""
        self.titleLabel.setText(str(title))
        self.titleLabel.setVisible(bool(title))
        self.adjustSize()

    def setClosable(self, closable: bool):
        """Show or hide close button."""
        self.closeButton.setVisible(bool(closable))

    def setBorderRadius(self, radius: int):
        """Set corner radius in logical pixels."""
        self._borderRadius = max(0, int(radius))
        self.update()

    def setCustomBackgroundColor(self, light, dark):
        """Set custom background colors for light and dark themes."""
        self._lightBg = QColor(light)
        self._darkBg = QColor(dark)
        self.update()

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        spec = surface_spec(self, SurfaceRole.POPUP, SurfaceState.NORMAL)
        if self._lightBg is not None and self._darkBg is not None:
            bg = self._darkBg if isDarkTheme() else self._lightBg
        else:
            bg = spec.background
        painter.setBrush(bg)
        painter.setPen(QPen(spec.border, spec.borderWidth))
        painter.drawRoundedRect(
            QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0),
            float(self._borderRadius),
            float(self._borderRadius),
        )
        if self.hasFocus():
            paint_focus_ring(painter, self, float(self._borderRadius))


class Toast(QFrame):
    """Fluent floating toast notification with timeout, pause-on-hover, and animations."""

    closed = Signal()
    clicked = Signal()
    timedOut = Signal()

    def __init__(self, title: str, content: str = "",
                 icon: Union[InfoBarIcon, FluentIconBase, QIcon, str, None] = InfoBarIcon.INFORMATION,
                 duration: int = 3000, isClosable: bool = True,
                 pauseOnHover: bool = True,
                 position: InfoBarPosition = InfoBarPosition.TOP_RIGHT,
                 parent: Optional[QWidget] = None):
        """Initialize a Toast notification.

        Parameters
        ----------
        title: str
            Notification title.
        content: str
            Notification body text.
        icon: InfoBarIcon | FluentIconBase | QIcon | str, optional
            Optional leading icon.
        duration: int
            Auto-close timeout in ms. Values ``<= 0`` keep the toast persistent.
        isClosable: bool
            Whether to show the close button.
        pauseOnHover: bool
            Pause auto-dismiss timer while pointer hovers over the toast.
        position: InfoBarPosition
            Display position hint when parented to a window.
        parent: QWidget, optional
            Parent widget.
        """
        super().__init__(parent)
        self._title = str(title)
        self._content = str(content)
        self._icon = icon
        self._duration = int(duration)
        self._isClosable = bool(isClosable)
        self._pauseOnHover = bool(pauseOnHover)
        self._position = position
        self._remainingMs = max(0, self._duration)
        self._isClosing = False
        self._borderRadius = 8
        self._lightBg: Optional[QColor] = None
        self._darkBg: Optional[QColor] = None

        self.opacityEffect = QGraphicsOpacityEffect(self)
        self.opacityEffect.setOpacity(1.0)
        self.setGraphicsEffect(self.opacityEffect)

        self.opacityAni = QPropertyAnimation(self.opacityEffect, b"opacity", self)
        self.opacityAni.setDuration(180)
        self.opacityAni.setEasingCurve(QEasingCurve.OutCubic)

        self._dismissTimer = QTimer(self)
        self._dismissTimer.setSingleShot(True)
        self._dismissTimer.timeout.connect(self._onTimeout)

        self.iconWidget = InfoIconWidget(icon, self) if icon is not None else None
        if self.iconWidget is not None:
            self.iconWidget.setFixedSize(32, 32)
        self.titleLabel = BodyLabel(self._title, self)
        self.contentLabel = BodyLabel(self._content, self)
        self.closeButton = TransparentToolButton(FIF.CLOSE, self)

        setFont(self.titleLabel, 13, QFont.DemiBold)
        setFont(self.contentLabel, 12, QFont.Normal)
        self.titleLabel.setVisible(bool(self._title))
        self.contentLabel.setVisible(bool(self._content))
        self.contentLabel.setWordWrap(True)

        self.closeButton.setFixedSize(28, 28)
        self.closeButton.setIconSize(QSize(11, 11))
        self.closeButton.setCursor(Qt.PointingHandCursor)
        self.closeButton.setFocusPolicy(Qt.StrongFocus)
        self.closeButton.setVisible(self._isClosable)
        self.closeButton.clicked.connect(self.dismiss)

        self.mainLayout = QVBoxLayout(self)
        self.mainLayout.setContentsMargins(12, 10, 10, 10)
        self.mainLayout.setSpacing(6)

        self.topLayout = QHBoxLayout()
        self.topLayout.setContentsMargins(0, 0, 0, 0)
        self.topLayout.setSpacing(8)
        if self.iconWidget is not None:
            self.topLayout.addWidget(self.iconWidget, 0, Qt.AlignTop)

        self.textLayout = QVBoxLayout()
        self.textLayout.setContentsMargins(0, 2, 0, 0)
        self.textLayout.setSpacing(3)
        self.textLayout.addWidget(self.titleLabel)
        self.textLayout.addWidget(self.contentLabel)
        self.topLayout.addLayout(self.textLayout, 1)

        self.actionLayout = QHBoxLayout()
        self.actionLayout.setContentsMargins(0, 0, 0, 0)
        self.actionLayout.setSpacing(6)
        self.topLayout.addLayout(self.actionLayout)
        self.topLayout.addWidget(self.closeButton, 0, Qt.AlignTop)

        self.mainLayout.addLayout(self.topLayout)
        self.setMinimumWidth(240)
        self.setMaximumWidth(460)
        self.setFocusPolicy(Qt.TabFocus)
        subscribe_material_surface(self, self._applyMetrics)
        self.destroyed.connect(self._stopTimers)
        self._applyMetrics()
        self._updateA11y()
        self.adjustSize()

    def _applyMetrics(self):
        ctrl_h = int(designMetric("controlHeight", self, 32))
        spacing = int(designMetric("spacing", self, 8))
        icon_sz = int(designMetric("iconSize", self, 16))
        font_sz = int(designMetric("inputFontSize", self, 13))
        pad_x = 10 if ctrl_h <= 28 else (16 if ctrl_h >= 40 else 12)
        pad_y = 8 if ctrl_h <= 28 else (14 if ctrl_h >= 40 else 10)
        self.mainLayout.setContentsMargins(pad_x, pad_y, max(8, pad_x - 2), pad_y)
        self.mainLayout.setSpacing(max(4, min(10, spacing - 2 if spacing > 6 else spacing)))
        self.topLayout.setSpacing(max(6, min(12, spacing)))
        btn_sz = 24 if ctrl_h <= 28 else (34 if ctrl_h >= 40 else 28)
        self.closeButton.setFixedSize(btn_sz, btn_sz)
        self.closeButton.setIconSize(QSize(max(10, icon_sz - 5), max(10, icon_sz - 5)))
        if self.iconWidget is not None:
            ic_box = 26 if ctrl_h <= 28 else (38 if ctrl_h >= 40 else 32)
            self.iconWidget.setFixedSize(ic_box, ic_box)
        setFont(self.titleLabel, font_sz, QFont.DemiBold)
        setFont(self.contentLabel, max(11, font_sz - 1), QFont.Normal)
        self._borderRadius = int(designMetric("overlayRadius", self, 8))
        self.updateGeometry()
        self.update()

    def _updateA11y(self):
        name = self._title or _locText(self, "通知", "Toast notification")
        self.setAccessibleName(name)
        if self._content:
            self.setAccessibleDescription(self._content)
        self.closeButton.setAccessibleName(_locText(self, "关闭通知", "Close toast"))
        self.closeButton.setToolTip(_locText(self, "关闭", "Close"))

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "closeButton"):
            self._updateA11y()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self._isClosable:
            self.dismiss()
            e.accept()
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit()
            e.accept()
            return
        super().keyPressEvent(e)

    def _stopTimers(self, _obj=None):
        if self._dismissTimer is not None:
            self._dismissTimer.stop()
        if self.opacityAni is not None:
            self.opacityAni.stop()

    def title(self) -> str:
        """Return toast title."""
        return self._title

    def setTitle(self, title: str):
        """Set toast title."""
        self._title = str(title)
        self.titleLabel.setText(self._title)
        self.titleLabel.setVisible(bool(self._title))
        self._updateA11y()
        self.adjustSize()

    def content(self) -> str:
        """Return toast content text."""
        return self._content

    def setContent(self, content: str):
        """Set toast content text."""
        self._content = str(content)
        self.contentLabel.setText(self._content)
        self.contentLabel.setVisible(bool(self._content))
        self._updateA11y()
        self.adjustSize()

    def setIcon(self, icon: Union[InfoBarIcon, FluentIconBase, QIcon, str, None]):
        """Update toast leading icon."""
        self._icon = icon
        if self.iconWidget is not None:
            self.iconWidget.icon = icon
            self.iconWidget.setVisible(icon is not None)
            self.iconWidget.update()
        elif icon is not None:
            self.iconWidget = InfoIconWidget(icon, self)
            self.iconWidget.setFixedSize(32, 32)
            self.topLayout.insertWidget(0, self.iconWidget, 0, Qt.AlignTop)

    def duration(self) -> int:
        """Return configured timeout in milliseconds."""
        return self._duration

    def setDuration(self, duration: int):
        """Update auto-dismiss duration in ms (``<= 0`` disables auto-dismiss)."""
        self._duration = int(duration)
        self._remainingMs = max(0, self._duration)
        if self._duration <= 0:
            self._dismissTimer.stop()
        elif self.isVisible():
            self._dismissTimer.start(self._duration)

    def isClosable(self) -> bool:
        """Return whether close button is shown."""
        return self._isClosable

    def setClosable(self, closable: bool):
        """Show or hide close button."""
        self._isClosable = bool(closable)
        self.closeButton.setVisible(self._isClosable)

    def position(self) -> InfoBarPosition:
        """Return display position preference."""
        return self._position

    def addWidget(self, widget: QWidget, stretch: int = 0):
        """Add an action widget (e.g., button) to the toast."""
        self.actionLayout.addWidget(widget, stretch, Qt.AlignVCenter)
        self.adjustSize()

    def setCustomBackgroundColor(self, light, dark):
        """Set custom background colors for light and dark themes."""
        self._lightBg = QColor(light)
        self._darkBg = QColor(dark)
        self.update()

    def _startDismissTimer(self, ms: int):
        if ms > 0 and not self._isClosing:
            self._dismissTimer.start(ms)

    def _onTimeout(self):
        self.timedOut.emit()
        self.dismiss()

    def dismiss(self):
        """Close the toast immediately and emit closed."""
        if self._isClosing:
            return
        self._isClosing = True
        self._stopTimers()
        self.closed.emit()
        self.close()

    def fadeOut(self, duration: int = 180):
        """Animate opacity to zero then close."""
        if self._isClosing:
            return
        self._isClosing = True
        self._dismissTimer.stop()
        try:
            self.opacityAni.stop()
            self.opacityAni.setDuration(max(1, int(duration)))
            self.opacityAni.setStartValue(self.opacityEffect.opacity())
            self.opacityAni.setEndValue(0.0)
            self.opacityAni.finished.connect(self._finishFadeOut)
            self.opacityAni.start()
        except RuntimeError:
            self.close()

    def _finishFadeOut(self):
        self.closed.emit()
        self.close()

    def enterEvent(self, e):
        if self._pauseOnHover and self._dismissTimer.isActive():
            self._remainingMs = max(50, self._dismissTimer.remainingTime())
            self._dismissTimer.stop()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self._pauseOnHover and self._duration > 0 and not self._isClosing and not self._dismissTimer.isActive():
            self._startDismissTimer(self._remainingMs)
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)

    def _positionInParent(self):
        p = self.parentWidget()
        if p is None or self._position == InfoBarPosition.NONE:
            return
        m = 20
        pw, ph = p.width(), p.height()
        w, h = self.width(), self.height()
        if self._position == InfoBarPosition.TOP:
            self.move((pw - w) // 2, m)
        elif self._position == InfoBarPosition.BOTTOM:
            self.move((pw - w) // 2, max(m, ph - h - m))
        elif self._position == InfoBarPosition.TOP_LEFT:
            self.move(m, m)
        elif self._position == InfoBarPosition.BOTTOM_LEFT:
            self.move(m, max(m, ph - h - m))
        elif self._position == InfoBarPosition.BOTTOM_RIGHT:
            self.move(max(m, pw - w - m), max(m, ph - h - m))
        else:
            self.move(max(m, pw - w - m), m)

    def showEvent(self, e):
        self._isClosing = False
        self.adjustSize()
        self._positionInParent()
        super().showEvent(e)
        if self._duration > 0:
            self._remainingMs = self._duration
            self._startDismissTimer(self._duration)

    def hideEvent(self, e):
        self._dismissTimer.stop()
        super().hideEvent(e)

    def closeEvent(self, e):
        self._stopTimers()
        super().closeEvent(e)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        state = SurfaceState.ERROR if self._icon == InfoBarIcon.ERROR else SurfaceState.NORMAL
        spec = surface_spec(self, SurfaceRole.POPUP, state)
        if self._lightBg is not None and self._darkBg is not None:
            bg = self._darkBg if isDarkTheme() else self._lightBg
        else:
            bg = spec.background
        painter.setBrush(bg)
        painter.setPen(QPen(spec.border, spec.borderWidth))
        painter.drawRoundedRect(
            QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0),
            float(self._borderRadius),
            float(self._borderRadius),
        )
        if self.hasFocus():
            paint_focus_ring(painter, self, float(self._borderRadius))

    @classmethod
    def new(cls, title: str, content: str = "", icon=InfoBarIcon.INFORMATION,
            duration: int = 3000, isClosable: bool = True,
            position: InfoBarPosition = InfoBarPosition.TOP_RIGHT,
            parent: Optional[QWidget] = None):
        """Create and show a Toast notification."""
        w = cls(title, content, icon, duration, isClosable, True, position, parent)
        w.show()
        return w

    @classmethod
    def info(cls, title: str, content: str = "", duration: int = 3000,
             position: InfoBarPosition = InfoBarPosition.TOP_RIGHT, parent=None):
        """Create and show an informational Toast."""
        return cls.new(title, content, InfoBarIcon.INFORMATION, duration, True, position, parent)

    @classmethod
    def success(cls, title: str, content: str = "", duration: int = 3000,
                position: InfoBarPosition = InfoBarPosition.TOP_RIGHT, parent=None):
        """Create and show a success Toast."""
        return cls.new(title, content, InfoBarIcon.SUCCESS, duration, True, position, parent)

    @classmethod
    def warning(cls, title: str, content: str = "", duration: int = 3000,
                position: InfoBarPosition = InfoBarPosition.TOP_RIGHT, parent=None):
        """Create and show a warning Toast."""
        return cls.new(title, content, InfoBarIcon.WARNING, duration, True, position, parent)

    @classmethod
    def error(cls, title: str, content: str = "", duration: int = 3000,
              position: InfoBarPosition = InfoBarPosition.TOP_RIGHT, parent=None):
        """Create and show an error Toast."""
        return cls.new(title, content, InfoBarIcon.ERROR, duration, True, position, parent)


class ProgressToast(Toast):
    """Toast notification with an integrated determinate ProgressBar."""

    valueChanged = Signal(int)
    finished = Signal()

    def __init__(self, title: str, content: str = "",
                 icon=InfoBarIcon.INFORMATION,
                 minimum: int = 0, maximum: int = 100,
                 duration: int = -1, isClosable: bool = True,
                 autoCloseOnFinish: bool = False,
                 position: InfoBarPosition = InfoBarPosition.TOP_RIGHT,
                 parent: Optional[QWidget] = None):
        """Initialize a determinate ProgressToast."""
        self._autoCloseOnFinish = bool(autoCloseOnFinish)
        self._finishTimer = None
        super().__init__(title, content, icon, duration, isClosable, True, position, parent)

        self.progressBar = ProgressBar(self, useAni=False)
        self.progressBar.setRange(int(minimum), max(int(minimum), int(maximum)))
        self.progressBar.setValue(int(minimum))
        self.percentLabel = BodyLabel("0%", self)
        setFont(self.percentLabel, 11)

        barRow = QHBoxLayout()
        barRow.setContentsMargins(0, 0, 0, 0)
        barRow.setSpacing(8)
        barRow.addWidget(self.progressBar, 1)
        barRow.addWidget(self.percentLabel, 0, Qt.AlignVCenter)
        self.mainLayout.addLayout(barRow)

        self._finishTimer = QTimer(self)
        self._finishTimer.setSingleShot(True)
        self._finishTimer.timeout.connect(self.dismiss)
        self._hcBarApplied = False
        self._barRow = barRow
        self._applyProgressMetrics()
        self._updatePercent()
        self._updateA11y()
        self.adjustSize()

    def _applyProgressMetrics(self):
        if not hasattr(self, "progressBar"):
            return
        spacing = int(designMetric("spacing", self, 8))
        font_sz = int(designMetric("statusBarFontSize", self, 11))
        self._barRow.setSpacing(max(4, min(12, spacing)))
        setFont(self.percentLabel, font_sz)
        _syncBarHighContrast(self, self.progressBar, "_hcBarApplied")

    def _applyMetrics(self):
        super()._applyMetrics()
        self._applyProgressMetrics()

    def _updateA11y(self):
        super()._updateA11y()
        if not hasattr(self, "progressBar"):
            return
        self.progressBar.setAccessibleName(_locText(self, "进度", "Progress"))
        span = self.maximum() - self.minimum()
        pct = int(round(self.progress() * 100)) if span > 0 else 0
        if self.progressBar.isError():
            state = _locText(self, "出错", "Error")
        elif self.progressBar.isPaused():
            state = _locText(self, "已暂停", "Paused")
        else:
            state = _locText(self, "进行中", "In progress")
        desc = f"{pct}% - {state}" if span > 0 else state
        self.progressBar.setAccessibleDescription(desc)
        self.setAccessibleDescription(f"{self._content} ({desc})".strip() if self._content else desc)

    def _stopTimers(self, _obj=None):
        if self._finishTimer is not None:
            self._finishTimer.stop()
        super()._stopTimers(_obj)

    def minimum(self) -> int:
        """Return progress minimum."""
        return self.progressBar.minimum()

    def maximum(self) -> int:
        """Return progress maximum."""
        return self.progressBar.maximum()

    def setRange(self, minimum: int, maximum: int):
        """Set progress range and clamp current value."""
        mn = int(minimum)
        mx = max(mn, int(maximum))
        previous = self.value()
        self.progressBar.setRange(mn, mx)
        self.setValue(previous)

    def value(self) -> int:
        """Return current progress value."""
        return self.progressBar.value()

    def setValue(self, value: int):
        """Set progress value clamped to [minimum, maximum]."""
        mn, mx = self.minimum(), self.maximum()
        clamped = int(_clamp(value, mn, mx))
        old = self.progressBar.value()
        self.progressBar.setValue(clamped)
        self._updatePercent()
        self._updateA11y()
        if clamped != old:
            self.valueChanged.emit(clamped)
        if clamped != old and mx > mn and clamped >= mx:
            self.finished.emit()
            if self._autoCloseOnFinish and self._finishTimer is not None:
                self._finishTimer.start(350)

    def progress(self) -> float:
        """Return normalized progress in [0.0, 1.0]."""
        span = self.maximum() - self.minimum()
        if span <= 0:
            return 0.0
        return _clamp((self.value() - self.minimum()) / span, 0.0, 1.0)

    def setProgress(self, ratio: float):
        """Set progress using normalized float in [0.0, 1.0]."""
        span = self.maximum() - self.minimum()
        self.setValue(int(round(self.minimum() + span * _clamp(float(ratio), 0.0, 1.0))))

    def setPercentVisible(self, visible: bool):
        """Show or hide percentage readout."""
        self.percentLabel.setVisible(bool(visible))

    def setAutoCloseOnFinish(self, autoClose: bool):
        """Automatically dismiss shortly after reaching maximum."""
        self._autoCloseOnFinish = bool(autoClose)

    def pause(self):
        """Set progress bar to paused state."""
        self.progressBar.pause()
        self._updateA11y()

    def resume(self):
        """Resume progress bar from paused/error state."""
        self.progressBar.resume()
        self._updateA11y()

    def error(self):
        """Set progress bar to error state."""
        self.progressBar.error()
        self._updateA11y()

    def _updatePercent(self):
        span = self.maximum() - self.minimum()
        if span <= 0:
            self.percentLabel.setText("0%")
            return
        self.percentLabel.setText(f"{int(round(self.progress() * 100))}%")


class IndeterminateProgressToast(Toast):
    """Toast notification with an integrated IndeterminateProgressBar."""

    def __init__(self, title: str, content: str = "",
                 icon=InfoBarIcon.INFORMATION,
                 duration: int = -1, isClosable: bool = True,
                 position: InfoBarPosition = InfoBarPosition.TOP_RIGHT,
                 parent: Optional[QWidget] = None,
                 start: bool = True):
        """Initialize an indeterminate progress toast notification."""
        self._autoStart = bool(start)
        self._doneTimer = None
        super().__init__(title, content, icon, duration, isClosable, True, position, parent)

        self.progressBar = IndeterminateProgressBar(self, start=False)
        self.mainLayout.addWidget(self.progressBar)

        self._doneTimer = QTimer(self)
        self._doneTimer.setSingleShot(True)
        self._doneTimer.timeout.connect(self.dismiss)
        self._hcBarApplied = False
        self._applyMetrics()
        self.adjustSize()

        if start:
            self.progressBar.start()

    def _applyMetrics(self):
        super()._applyMetrics()
        if hasattr(self, "progressBar") and self.progressBar is not None:
            _syncBarHighContrast(self, self.progressBar, "_hcBarApplied")

    def _updateA11y(self):
        super()._updateA11y()
        if hasattr(self, "progressBar") and self.progressBar is not None:
            self.progressBar.setAccessibleName(
                _locText(self, "出错", "Error")
                if self.progressBar.isError()
                else _locText(self, "正在处理", "In progress")
            )

    def _stopTimers(self, _obj=None):
        if self._doneTimer is not None:
            self._doneTimer.stop()
        if hasattr(self, "progressBar") and self.progressBar is not None:
            self.progressBar.stop()
        super()._stopTimers(_obj)

    def start(self):
        """Start the indeterminate animation."""
        self.progressBar.start()

    def stop(self):
        """Stop the indeterminate animation."""
        self.progressBar.stop()

    def isRunning(self) -> bool:
        """Return whether the busy animation is running."""
        return self.progressBar.isStarted()

    def complete(self, title: Optional[str] = None, content: Optional[str] = None,
                 autoCloseDelay: int = 1200):
        """Mark the task as completed, stop spinner, and optionally auto-dismiss."""
        self.stop()
        self.setIcon(InfoBarIcon.SUCCESS)
        if title is not None:
            self.setTitle(title)
        if content is not None:
            self.setContent(content)
        if autoCloseDelay > 0 and self._doneTimer is not None:
            self._doneTimer.start(int(autoCloseDelay))

    def fail(self, title: Optional[str] = None, content: Optional[str] = None):
        """Mark the task as failed and show error state."""
        self.progressBar.error()
        self.setIcon(InfoBarIcon.ERROR)
        if title is not None:
            self.setTitle(title)
        if content is not None:
            self.setContent(content)

    def showEvent(self, e):
        super().showEvent(e)
        if self._autoStart and not self.progressBar.isError() and not self.progressBar.isStarted():
            self.progressBar.start()

    def hideEvent(self, e):
        self.progressBar.stop()
        super().hideEvent(e)

    def closeEvent(self, e):
        self.progressBar.stop()
        super().closeEvent(e)


class _PagerButton(QPushButton):
    """Internal themed button used by Pager."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None,
                 isNav: bool = False):
        super().__init__(text, parent)
        self._isNav = isNav
        self._isActive = False
        self._radius = 6.0
        self.setCheckable(False)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        setFont(self, 12, QFont.Medium)
        subscribe_material_surface(self, self.update)

    def applyMetrics(self, width: int, height: int, fontSize: int, radius: float):
        self._radius = float(radius)
        setFont(self, fontSize, QFont.Medium)
        self.setFixedSize(max(24, int(width)), max(24, int(height)))

    def setActive(self, active: bool):
        self._isActive = bool(active)
        self.update()

    def isActive(self) -> bool:
        return self._isActive

    def _resolvedState(self) -> SurfaceState:
        if not self.isEnabled():
            return SurfaceState.DISABLED
        if self.isDown():
            return SurfaceState.PRESSED
        if self.underMouse():
            return SurfaceState.HOVER
        if self._isActive:
            return SurfaceState.SELECTED
        return SurfaceState.NORMAL

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.42)

        dark = isDarkTheme()
        hc = is_high_contrast(self)
        state = self._resolvedState()
        spec = surface_spec(self, SurfaceRole.INPUT, state)
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        r = self._radius

        if self._isActive:
            accent = spec.accent
            painter.setBrush(accent)
            if hc:
                painter.setPen(QPen(spec.border, spec.borderWidth))
            else:
                painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(rect, r, r)
            on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, _themeEnum(), self)
            fg = _bestForeground(accent, preferred=on_accent, minRatio=4.5)
        else:
            if hc:
                bg = spec.background
                painter.setPen(QPen(spec.border, spec.borderWidth))
            else:
                if self.isDown() and self.isEnabled():
                    bg = QColor(255, 255, 255, 26) if dark else QColor(0, 0, 0, 18)
                elif self.underMouse() and self.isEnabled():
                    bg = QColor(255, 255, 255, 16) if dark else QColor(0, 0, 0, 10)
                else:
                    bg = QColor(0, 0, 0, 0)
                painter.setPen(Qt.NoPen)
            painter.setBrush(bg)
            painter.drawRoundedRect(rect, r, r)
            fg = spec.foreground

        painter.setPen(fg)
        painter.setFont(self.font())
        painter.drawText(rect, Qt.AlignCenter, self.text())

        if self.hasFocus():
            paint_focus_ring(painter, self, r)


class Pager(QWidget):
    """Pagination control with first/prev/next/last, smart ellipsis, and page jump."""

    currentPageChanged = Signal(int)

    def __init__(self, pageCount: int = 1, parent: Optional[QWidget] = None,
                 maxVisiblePages: int = 7, showFirstLast: bool = True,
                 showJumpInput: bool = False, showTotalText: bool = False):
        """Initialize a Pager widget.

        Parameters
        ----------
        pageCount: int
            Total number of pages (0 indicates empty data).
        parent: QWidget, optional
            Parent widget.
        maxVisiblePages: int
            Maximum number of numeric page slots including first/last before ellipsis.
        showFirstLast: bool
            Show jump-to-first and jump-to-last navigation buttons.
        showJumpInput: bool
            Show a quick page jump input box.
        showTotalText: bool
            Show a summary label such as ``Page 1 / 10``.
        """
        super().__init__(parent)
        self._totalItems: Optional[int] = None
        self._pageSize = 10
        self._pageCount = max(0, int(pageCount))
        self._currentPage = 1 if self._pageCount > 0 else 0
        self._maxVisiblePages = max(5, int(maxVisiblePages))
        self._showFirstLast = bool(showFirstLast)
        self._showJumpInput = bool(showJumpInput)
        self._showTotalText = bool(showTotalText)
        self._constrainedWidth: Optional[int] = None
        self._lastRenderKey = None

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.hBoxLayout.setSpacing(4)

        self.firstButton = _PagerButton("«", self, isNav=True)
        self.prevButton = _PagerButton("‹", self, isNav=True)
        self.nextButton = _PagerButton("›", self, isNav=True)
        self.lastButton = _PagerButton("»", self, isNav=True)

        self.firstButton.clicked.connect(self.firstPage)
        self.prevButton.clicked.connect(self.previousPage)
        self.nextButton.clicked.connect(self.nextPage)
        self.lastButton.clicked.connect(self.lastPage)

        self.pagesLayout = QHBoxLayout()
        self.pagesLayout.setContentsMargins(0, 0, 0, 0)
        self.pagesLayout.setSpacing(4)

        self.totalLabel = BodyLabel(self)
        self.totalLabel.setAlignment(Qt.AlignCenter)
        setFont(self.totalLabel, 12)
        self.jumpEdit = QLineEdit(self)
        self.jumpEdit.setFixedSize(48, 28)
        self.jumpEdit.setAlignment(Qt.AlignCenter)
        self.jumpEdit.returnPressed.connect(self._onJumpSubmitted)

        self.hBoxLayout.addWidget(self.totalLabel)
        self.hBoxLayout.addWidget(self.firstButton)
        self.hBoxLayout.addWidget(self.prevButton)
        self.hBoxLayout.addLayout(self.pagesLayout)
        self.hBoxLayout.addWidget(self.nextButton)
        self.hBoxLayout.addWidget(self.lastButton)
        self.hBoxLayout.addWidget(self.jumpEdit)

        self._pageWidgets: List[QWidget] = []
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.StrongFocus)
        subscribe_material_surface(self, self._onSurfaceChanged)
        self._rebuild()

    def _onSurfaceChanged(self):
        self._lastRenderKey = None
        self._rebuild()

    def _densityMetrics(self):
        ctrl_h = int(designMetric("controlHeight", self, 32))
        btn_h = 28 if ctrl_h <= 28 else (40 if ctrl_h >= 40 else 32)
        spacing = 2 if ctrl_h <= 28 else (6 if ctrl_h >= 40 else 4)
        font_sz = int(designMetric("navFontSize", self, 12))
        radius = float(designMetric("controlRadius", self, 4))
        if ctrl_h == 32 and radius == 4.0:
            radius = 6.0
        ellipsis_w = max(16, btn_h - 10)
        jump_w = 42 if ctrl_h <= 28 else (56 if ctrl_h >= 40 else 48)
        jump_h = max(24, btn_h - 4)
        return btn_h, spacing, font_sz, radius, ellipsis_w, jump_w, jump_h

    def _measureButtonWidth(self, text: str, baseSize: int, fontSize: int) -> int:
        f = QFont(self.font())
        f.setPixelSize(fontSize)
        f.setWeight(QFont.Medium)
        w = QFontMetrics(f).horizontalAdvance(text) + 12
        return max(baseSize, w)

    def _totalDisplayText(self) -> str:
        if self._totalItems is not None:
            return f"{self._currentPage} / {self._pageCount} ({self._totalItems})"
        return f"{self._currentPage} / {self._pageCount}"

    def _measureTotalWidth(self, text: str, fontSize: int) -> int:
        f = QFont(self.font())
        f.setPixelSize(fontSize)
        return QFontMetrics(f).horizontalAdvance(text) + 10

    def _updateA11yTexts(self):
        first_txt = _locText(self, "第一页", "First page")
        prev_txt = _locText(self, "上一页", "Previous page")
        next_txt = _locText(self, "下一页", "Next page")
        last_txt = _locText(self, "最后一页", "Last page")
        jump_ph = _locText(self, "跳转", "Go")
        jump_name = _locText(self, "跳转到页码", "Jump to page")

        self.firstButton.setToolTip(first_txt)
        self.firstButton.setAccessibleName(first_txt)
        self.prevButton.setToolTip(prev_txt)
        self.prevButton.setAccessibleName(prev_txt)
        self.nextButton.setToolTip(next_txt)
        self.nextButton.setAccessibleName(next_txt)
        self.lastButton.setToolTip(last_txt)
        self.lastButton.setAccessibleName(last_txt)

        self.jumpEdit.setPlaceholderText(jump_ph)
        self.jumpEdit.setAccessibleName(jump_name)
        if self._pageCount > 0:
            self.jumpEdit.setAccessibleDescription(
                _locText(
                    self,
                    f"输入 1 到 {self._pageCount} 的页码并按回车跳转",
                    f"Enter a page number from 1 to {self._pageCount} and press Enter",
                )
            )
            summary = _locText(
                self,
                f"第 {self._currentPage} 页，共 {self._pageCount} 页",
                f"Page {self._currentPage} of {self._pageCount}",
            )
            if self._totalItems is not None:
                summary += _locText(self, f"，共 {self._totalItems} 项", f" ({self._totalItems} items)")
        else:
            self.jumpEdit.setAccessibleDescription(_locText(self, "暂无分页", "No pages available"))
            summary = _locText(self, "暂无分页", "No pages")

        self.setAccessibleName(_locText(self, "分页导航", "Pagination"))
        self.setAccessibleDescription(summary)
        self.totalLabel.setAccessibleName(summary)

    def _computeTokensForMax(self, maxVis: int) -> List[Optional[int]]:
        total = self._pageCount
        if total <= 0:
            return []
        cur = max(1, min(self._currentPage, total))
        if total <= maxVis:
            return list(range(1, total + 1))

        innerSlots = max(1, maxVis - 2)
        half = innerSlots // 2

        leftBound = 2
        rightBound = total - 1

        start = max(leftBound, cur - half)
        end = start + innerSlots - 1
        if end > rightBound:
            end = rightBound
            start = max(leftBound, end - innerSlots + 1)

        tokens: List[Optional[int]] = [1]
        if start > leftBound:
            tokens.append(None)
            start = min(end, start + 1)
        if end < rightBound:
            end = max(start, end - 1)
        tokens.extend(range(start, end + 1))
        if end < rightBound:
            tokens.append(None)
        tokens.append(total)
        return tokens

    def pageNumbers(self, maxVisible: Optional[int] = None) -> List[Optional[int]]:
        """Compute displayed page tokens where ``None`` represents an ellipsis."""
        maxVis = self._maxVisiblePages if maxVisible is None else max(3, int(maxVisible))
        return self._computeTokensForMax(maxVis)

    def _estimatePlanWidth(self, showTotal: bool, showFirstLast: bool,
                           showJump: bool, tokens: List[Optional[int]],
                           btnSize: int, spacing: int, fontSize: int,
                           ellipsisW: int, jumpW: int, totalText: str) -> int:
        parts: List[int] = []
        if showTotal:
            parts.append(self._measureTotalWidth(totalText, fontSize))
        if showFirstLast:
            parts.append(btnSize)
        parts.append(btnSize)  # prev
        for tok in tokens:
            if tok is None:
                parts.append(ellipsisW)
            else:
                parts.append(self._measureButtonWidth(str(tok), btnSize, fontSize))
        parts.append(btnSize)  # next
        if showFirstLast:
            parts.append(btnSize)
        if showJump:
            parts.append(jumpW)
        if not parts:
            return 0
        return sum(parts) + spacing * (len(parts) - 1)

    def _resolveResponsivePlan(self, availableWidth: Optional[int]):
        """Select the richest layout plan fitting within ``availableWidth``."""
        btnH, spacing, fontSize, radius, ellipsisW, jumpW, jumpH = self._densityMetrics()
        totalText = self._totalDisplayText()
        fullTokens = self._computeTokensForMax(self._maxVisiblePages)

        def _make(showTot, showFL, showJmp, toks, bSize, sp, ellW, totTxt=totalText):
            return (showTot, showFL, showJmp, toks, bSize, sp, ellW, totTxt)

        if availableWidth is None or availableWidth <= 0:
            return _make(self._showTotalText, self._showFirstLast, self._showJumpInput,
                         fullTokens, btnH, spacing, ellipsisW)

        w = int(availableWidth)
        compactTotal = f"{self._currentPage} / {self._pageCount}"

        # Build candidate plans from fullest to most compact; every tier keeps prev, next, current, total
        candidates = [
            _make(self._showTotalText, self._showFirstLast, self._showJumpInput, fullTokens, btnH, spacing, ellipsisW),
        ]
        if self._showJumpInput:
            candidates.append(_make(self._showTotalText, self._showFirstLast, False, fullTokens, btnH, spacing, ellipsisW))
        if self._showFirstLast:
            candidates.append(_make(self._showTotalText, False, False, fullTokens, btnH, spacing, ellipsisW))

        # Shrink numeric slots down to 5: [1, ..., cur, ..., total]
        if self._maxVisiblePages > 5:
            t5 = self._computeTokensForMax(5)
            candidates.append(_make(self._showTotalText, False, False, t5, btnH, spacing, ellipsisW))
        else:
            t5 = fullTokens

        # Compact spacing and outer controls while keeping 5-slot numeric summary
        compactSp = max(2, min(spacing, 4))
        compactEll = max(14, ellipsisW - 4)
        compactBtn = max(26, min(btnH, 32))
        if self._pageCount > 0:
            if self._showTotalText:
                candidates.append(_make(True, False, False, t5, btnH, compactSp, compactEll, compactTotal))
                candidates.append(_make(True, False, False, t5, compactBtn, compactSp, compactEll, compactTotal))
            else:
                candidates.append(_make(False, False, False, t5, btnH, compactSp, compactEll))
                candidates.append(_make(False, False, False, t5, compactBtn, compactSp, compactEll))

            # Fold outer number slots; keep prev + current + total + next
            minimalToks: List[Optional[int]] = []
            if self._currentPage != self._pageCount:
                minimalToks = [self._currentPage, self._pageCount]
            else:
                minimalToks = [self._pageCount]
            candidates.append(_make(True, False, False, [], btnH, compactSp, compactEll, compactTotal))
            candidates.append(_make(True, False, False, [], compactBtn, compactSp, compactEll, compactTotal))
            if not self._showTotalText and len(minimalToks) >= 1:
                candidates.append(_make(False, False, False, minimalToks, compactBtn, compactSp, compactEll))
            # Ultra-compact final fallback: [prev] [current / total] [next]
            candidates.append(_make(True, False, False, [], 24, 2, 12, compactTotal))
        else:
            candidates.append(_make(self._showTotalText, False, False, [], compactBtn, compactSp, compactEll, compactTotal))

        for cand in candidates:
            showTot, showFL, showJmp, toks, bSize, sp, ellW, totTxt = cand
            needed = self._estimatePlanWidth(showTot, showFL, showJmp, toks, bSize, sp, fontSize, ellW, jumpW, totTxt)
            if needed <= w:
                return cand
        return candidates[-1]

    def sizeHint(self) -> QSize:
        btnH, spacing, fontSize, _radius, ellipsisW, jumpW, _jumpH = self._densityMetrics()
        tokens = self._computeTokensForMax(self._maxVisiblePages)
        w = self._estimatePlanWidth(
            self._showTotalText, self._showFirstLast, self._showJumpInput,
            tokens, btnH, spacing, fontSize, ellipsisW, jumpW, self._totalDisplayText(),
        )
        return QSize(max(120, w), btnH)

    def minimumSizeHint(self) -> QSize:
        btnH, _spacing, fontSize, _radius, _ellipsisW, _jumpW, _jumpH = self._densityMetrics()
        compactTotal = f"{self._currentPage} / {self._pageCount}"
        minW = self._estimatePlanWidth(True, False, False, [], 24, 2, fontSize, 12, 0, compactTotal)
        return QSize(max(96, minW), btnH)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        newW = e.size().width()
        if newW > 0 and newW != self._constrainedWidth:
            self._constrainedWidth = newW
            self._rebuild()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "firstButton"):
            self._updateA11yTexts()
            self._lastRenderKey = None
            self._rebuild()

    def _clearPageWidgets(self):
        while self.pagesLayout.count():
            item = self.pagesLayout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._pageWidgets.clear()

    def _rebuild(self):
        btnH, _baseSpacing, fontSize, radius, _ellipsisW, jumpW, jumpH = self._densityMetrics()
        effWidth = self._constrainedWidth if (self._constrainedWidth is not None and self._constrainedWidth > 0) else None
        showTot, showFL, showJmp, tokens, bSize, sp, ellW, totTxt = self._resolveResponsivePlan(effWidth)
        hc = is_high_contrast(self)
        renderKey = (
            self._pageCount, self._currentPage, self._totalItems,
            showTot, showFL, showJmp, tuple(tokens), bSize, btnH, sp, ellW, fontSize, radius, totTxt, hc,
            _isZhLocale(self),
        )
        hasPages = self._pageCount > 0
        if renderKey == self._lastRenderKey:
            self.firstButton.setEnabled(hasPages and self._currentPage > 1)
            self.prevButton.setEnabled(hasPages and self._currentPage > 1)
            self.nextButton.setEnabled(hasPages and self._currentPage < self._pageCount)
            self.lastButton.setEnabled(hasPages and self._currentPage < self._pageCount)
            self.jumpEdit.setEnabled(hasPages)
            self._updateA11yTexts()
            return
        self._lastRenderKey = renderKey

        self.hBoxLayout.setSpacing(sp)
        self.pagesLayout.setSpacing(sp)

        for navBtn in (self.firstButton, self.prevButton, self.nextButton, self.lastButton):
            navBtn.applyMetrics(bSize, btnH, fontSize, radius)

        self._clearPageWidgets()
        for tok in tokens:
            if tok is None:
                lbl = BodyLabel("…", self)
                lbl.setFixedSize(ellW, btnH)
                lbl.setAlignment(Qt.AlignCenter)
                setFont(lbl, fontSize)
                lbl.setAccessibleName(_locText(self, "省略页码", "More pages"))
                self.pagesLayout.addWidget(lbl)
                self._pageWidgets.append(lbl)
            else:
                btn_w = self._measureButtonWidth(str(tok), bSize, fontSize)
                btn = _PagerButton(str(tok), self)
                btn.applyMetrics(btn_w, btnH, fontSize, radius)
                btn.setActive(tok == self._currentPage)
                if tok == self._currentPage:
                    btn.setAccessibleName(
                        _locText(self, f"第 {tok} 页，当前页", f"Page {tok}, current page")
                    )
                else:
                    btn.setAccessibleName(
                        _locText(self, f"跳转到第 {tok} 页", f"Go to page {tok}")
                    )
                btn.clicked.connect(lambda _checked=False, p=tok: self.setCurrentPage(p))
                self.pagesLayout.addWidget(btn)
                self._pageWidgets.append(btn)

        self.firstButton.setVisible(showFL)
        self.lastButton.setVisible(showFL)
        self.firstButton.setEnabled(hasPages and self._currentPage > 1)
        self.prevButton.setEnabled(hasPages and self._currentPage > 1)
        self.nextButton.setEnabled(hasPages and self._currentPage < self._pageCount)
        self.lastButton.setEnabled(hasPages and self._currentPage < self._pageCount)

        self.totalLabel.setVisible(showTot)
        if showTot:
            self.totalLabel.setText(totTxt)
            self.totalLabel.setFixedWidth(self._measureTotalWidth(totTxt, fontSize))
            setFont(self.totalLabel, fontSize)

        self.jumpEdit.setFixedSize(jumpW, jumpH)
        self.jumpEdit.setVisible(showJmp)
        self.jumpEdit.setEnabled(hasPages)
        self._updateA11yTexts()
        self.updateGeometry()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.hasFocus():
            painter = QPainter(self)
            painter.setRenderHints(QPainter.Antialiasing)
            radius = float(designMetric("controlRadius", self, 4))
            paint_focus_ring(painter, self, radius)

    def _onJumpSubmitted(self):
        raw = self.jumpEdit.text().strip()
        if not raw:
            return
        try:
            page = int(raw)
        except ValueError:
            self.jumpEdit.clear()
            return
        self.jumpEdit.clear()
        self.setCurrentPage(page)

    def pageCount(self) -> int:
        """Return total number of pages."""
        return self._pageCount

    def setPageCount(self, count: int):
        """Set total number of pages and clamp current page."""
        self._totalItems = None
        self._applyPageCount(count)

    def _applyPageCount(self, count: int):
        self._pageCount = max(0, int(count))
        oldPage = self._currentPage
        if self._pageCount == 0:
            self._currentPage = 0
        elif self._currentPage < 1:
            self._currentPage = 1
        elif self._currentPage > self._pageCount:
            self._currentPage = self._pageCount
        self._rebuild()
        if self._currentPage != oldPage:
            self.currentPageChanged.emit(self._currentPage)

    def totalItems(self) -> Optional[int]:
        """Return total item count when configured, else None."""
        return self._totalItems

    def setTotalItems(self, total: int):
        """Compute pageCount from total items and current pageSize."""
        self._totalItems = max(0, int(total))
        self._applyPageCount((self._totalItems + self._pageSize - 1) // self._pageSize)

    def pageSize(self) -> int:
        """Return items per page."""
        return self._pageSize

    def setPageSize(self, size: int):
        """Set items per page and recompute pageCount if totalItems is set."""
        self._pageSize = max(1, int(size))
        if self._totalItems is not None:
            self.setTotalItems(self._totalItems)

    def currentPage(self) -> int:
        """Return current 1-based page index (0 when pageCount == 0)."""
        return self._currentPage

    def setCurrentPage(self, page: int):
        """Set current 1-based page index, clamped to valid range."""
        if self._pageCount == 0:
            newPage = 0
        else:
            newPage = int(_clamp(page, 1, self._pageCount))
        if newPage != self._currentPage:
            self._currentPage = newPage
            self._rebuild()
            self.currentPageChanged.emit(self._currentPage)
        else:
            self._rebuild()

    def nextPage(self):
        """Navigate to the next page if available."""
        if self._pageCount > 0 and self._currentPage < self._pageCount:
            self.setCurrentPage(self._currentPage + 1)

    def previousPage(self):
        """Navigate to the previous page if available."""
        if self._pageCount > 0 and self._currentPage > 1:
            self.setCurrentPage(self._currentPage - 1)

    def firstPage(self):
        """Navigate to the first page."""
        if self._pageCount > 0:
            self.setCurrentPage(1)

    def lastPage(self):
        """Navigate to the last page."""
        if self._pageCount > 0:
            self.setCurrentPage(self._pageCount)

    def setMaxVisiblePages(self, count: int):
        """Set maximum number of page slots before inserting ellipsis."""
        self._maxVisiblePages = max(5, int(count))
        self._rebuild()

    def setShowFirstLast(self, show: bool):
        """Show or hide first/last navigation buttons."""
        self._showFirstLast = bool(show)
        self._rebuild()

    def setShowJumpInput(self, show: bool):
        """Show or hide quick page jump input."""
        self._showJumpInput = bool(show)
        self._rebuild()

    def setShowTotalText(self, show: bool):
        """Show or hide page summary label."""
        self._showTotalText = bool(show)
        self._rebuild()

    def keyPressEvent(self, e):
        if not self.isEnabled() or self._pageCount == 0:
            return super().keyPressEvent(e)
        if e.key() == Qt.Key_Left:
            self.previousPage()
            e.accept()
        elif e.key() == Qt.Key_Right:
            self.nextPage()
            e.accept()
        elif e.key() == Qt.Key_Home:
            self.firstPage()
            e.accept()
        elif e.key() == Qt.Key_End:
            self.lastPage()
            e.accept()
        elif e.key() == Qt.Key_PageUp:
            self.previousPage()
            e.accept()
        elif e.key() == Qt.Key_PageDown:
            self.nextPage()
            e.accept()
        else:
            super().keyPressEvent(e)
