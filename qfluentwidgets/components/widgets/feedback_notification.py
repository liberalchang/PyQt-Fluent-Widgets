# coding:utf-8
"""Progress InfoBars, Toast notifications, SimpleToastView, and Pager controls."""

from typing import List, Optional, Union

from PySide6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...common.font import setFont
from ...common.icon import FluentIcon as FIF
from ...common.icon import FluentIconBase
from ...common.material_surface import (
    SurfaceRole,
    SurfaceState,
    paint_focus_ring,
    subscribe_material_surface,
    surface_spec,
)
from ...common.style_sheet import isDarkTheme, themeColor
from .button import TransparentToolButton
from .info_bar import InfoBar, InfoBarIcon, InfoBarPosition, InfoIconWidget
from .label import BodyLabel
from .progress_bar import IndeterminateProgressBar, ProgressBar
from .progress_ring import ProgressRing


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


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
        self._updatePercentText()
        self.adjustSize()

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

    def setContent(self, content: str):
        """Update notification content text."""
        self.content = str(content)
        self.contentLabel.setText(self.content)
        self.contentLabel.setVisible(bool(self.content))

    def setAutoCloseOnFinish(self, autoClose: bool):
        """Automatically dismiss when value reaches maximum."""
        self._autoCloseOnFinish = bool(autoClose)

    def pause(self):
        """Set progress bar into paused visual state."""
        self.progressBar.pause()

    def resume(self):
        """Resume progress bar from paused/error state."""
        self.progressBar.resume()

    def error(self):
        """Set progress bar into error visual state."""
        self.progressBar.error()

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
        self.adjustSize()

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

        subscribe_material_surface(self, self.update)
        self.adjustSize()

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
        subscribe_material_surface(self, self.update)
        self.destroyed.connect(self._stopTimers)
        self.adjustSize()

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
        self.adjustSize()

    def content(self) -> str:
        """Return toast content text."""
        return self._content

    def setContent(self, content: str):
        """Set toast content text."""
        self._content = str(content)
        self.contentLabel.setText(self._content)
        self.contentLabel.setVisible(bool(self._content))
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
        self._updatePercent()
        self.adjustSize()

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

    def resume(self):
        """Resume progress bar from paused/error state."""
        self.progressBar.resume()

    def error(self):
        """Set progress bar to error state."""
        self.progressBar.error()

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
        self.adjustSize()

        if start:
            self.progressBar.start()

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
        self.setCheckable(False)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        setFont(self, 12, QFont.Medium)
        subscribe_material_surface(self, self.update)

    def setActive(self, active: bool):
        self._isActive = bool(active)
        self.update()

    def isActive(self) -> bool:
        return self._isActive

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.38)

        dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        r = 6.0

        if self._isActive:
            accent = themeColor()
            painter.setPen(Qt.NoPen)
            painter.setBrush(accent)
            painter.drawRoundedRect(rect, r, r)
            fg = QColor(0, 0, 0) if accent.lightness() > 165 else QColor(255, 255, 255)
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
            fg = QColor(255, 255, 255) if dark else QColor(32, 32, 32)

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

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.hBoxLayout.setSpacing(4)

        self.firstButton = _PagerButton("«", self, isNav=True)
        self.prevButton = _PagerButton("‹", self, isNav=True)
        self.nextButton = _PagerButton("›", self, isNav=True)
        self.lastButton = _PagerButton("»", self, isNav=True)

        self.firstButton.setToolTip(self.tr("First page"))
        self.prevButton.setToolTip(self.tr("Previous page"))
        self.nextButton.setToolTip(self.tr("Next page"))
        self.lastButton.setToolTip(self.tr("Last page"))

        self.firstButton.clicked.connect(self.firstPage)
        self.prevButton.clicked.connect(self.previousPage)
        self.nextButton.clicked.connect(self.nextPage)
        self.lastButton.clicked.connect(self.lastPage)

        self.pagesLayout = QHBoxLayout()
        self.pagesLayout.setContentsMargins(0, 0, 0, 0)
        self.pagesLayout.setSpacing(4)

        self.totalLabel = BodyLabel(self)
        setFont(self.totalLabel, 12)
        self.jumpEdit = QLineEdit(self)
        self.jumpEdit.setFixedSize(48, 28)
        self.jumpEdit.setAlignment(Qt.AlignCenter)
        self.jumpEdit.setPlaceholderText(self.tr("Go"))
        self.jumpEdit.returnPressed.connect(self._onJumpSubmitted)

        self.hBoxLayout.addWidget(self.totalLabel)
        self.hBoxLayout.addWidget(self.firstButton)
        self.hBoxLayout.addWidget(self.prevButton)
        self.hBoxLayout.addLayout(self.pagesLayout)
        self.hBoxLayout.addWidget(self.nextButton)
        self.hBoxLayout.addWidget(self.lastButton)
        self.hBoxLayout.addWidget(self.jumpEdit)

        self._pageWidgets: List[QWidget] = []
        self.setFocusPolicy(Qt.StrongFocus)
        subscribe_material_surface(self, self._rebuild)
        self._rebuild()

    def pageNumbers(self) -> List[Optional[int]]:
        """Compute displayed page tokens where ``None`` represents an ellipsis."""
        total = self._pageCount
        if total <= 0:
            return []
        cur = max(1, min(self._currentPage, total))
        maxVis = self._maxVisiblePages
        if total <= maxVis:
            return list(range(1, total + 1))

        # Always show first and last page.
        # Reserve 2 slots for first and last.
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

    def _clearPageWidgets(self):
        while self.pagesLayout.count():
            item = self.pagesLayout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._pageWidgets.clear()

    def _rebuild(self):
        self._clearPageWidgets()
        tokens = self.pageNumbers()

        for tok in tokens:
            if tok is None:
                lbl = BodyLabel("…", self)
                lbl.setFixedSize(28, 32)
                lbl.setAlignment(Qt.AlignCenter)
                setFont(lbl, 12)
                self.pagesLayout.addWidget(lbl)
                self._pageWidgets.append(lbl)
            else:
                btn = _PagerButton(str(tok), self)
                btn.setActive(tok == self._currentPage)
                btn.clicked.connect(lambda _checked=False, p=tok: self.setCurrentPage(p))
                self.pagesLayout.addWidget(btn)
                self._pageWidgets.append(btn)

        hasPages = self._pageCount > 0
        self.firstButton.setVisible(self._showFirstLast)
        self.lastButton.setVisible(self._showFirstLast)
        self.firstButton.setEnabled(hasPages and self._currentPage > 1)
        self.prevButton.setEnabled(hasPages and self._currentPage > 1)
        self.nextButton.setEnabled(hasPages and self._currentPage < self._pageCount)
        self.lastButton.setEnabled(hasPages and self._currentPage < self._pageCount)

        self.totalLabel.setVisible(self._showTotalText)
        if self._showTotalText:
            if self._totalItems is not None:
                self.totalLabel.setText(f"{self._currentPage} / {self._pageCount} ({self._totalItems})")
            else:
                self.totalLabel.setText(f"{self._currentPage} / {self._pageCount}")

        self.jumpEdit.setVisible(self._showJumpInput)
        self.jumpEdit.setEnabled(hasPages)
        self.updateGeometry()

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
        else:
            super().keyPressEvent(e)
