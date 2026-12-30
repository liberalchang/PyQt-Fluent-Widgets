# coding:utf-8
"""Progress InfoBars, Toast notifications, SimpleToastView, and Pager controls."""

from typing import List, Optional, Union

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import designMetric
from ...common.font import setFont
from ...common.icon import FluentIcon as FIF
from ...common.icon import FluentIconBase
from ...common.material_surface import subscribe_material_surface
from .button import TransparentToolButton
from .info_bar import InfoBar, InfoBarIcon, InfoBarPosition, InfoIconWidget
from .label import BodyLabel
from .progress_bar import IndeterminateProgressBar, ProgressBar
from .progress_ring import ProgressRing
from ._feedback_notification.behaviors import (
    _DeterminateProgressMixin,
    _PagerBehaviorMixin,
    _ToastBehaviorMixin,
)
from ._feedback_notification.common import (
    best_foreground as _bestForeground,
    connect_destroyed_cleanup,
    loc_text as _locText,
    progress_state_description,
    sync_bar_high_contrast as _syncBarHighContrast,
)
from ._feedback_notification.pager_widgets import _PagerButton
from ._feedback_notification.painting import (
    paint_pager_focus,
    paint_progress_info_bar,
    paint_round_progress_info_bar,
    paint_toast_surface,
)


class ProgressInfoBar(_DeterminateProgressMixin, InfoBar):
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
        """Initialize a ProgressInfoBar."""
        self._autoCloseOnFinish = bool(autoCloseOnFinish)
        self._autoTimer = None
        self._isClosing = False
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
        connect_destroyed_cleanup(self, "_stopTimers")
        self._hcBarApplied = False
        self.closeButton.setFocusPolicy(Qt.StrongFocus)
        subscribe_material_surface(self, self._applyMetricsAndContrast)
        self._applyMetricsAndContrast()
        self._updatePercentText()
        self._updateA11y()
        self.adjustSize()

    def _onProgressDisplayUpdated(self):
        self._updatePercentText()

    def _autoCloseTimer(self):
        return self._autoTimer

    def _applyMetricsAndContrast(self):
        ctrl_h = int(designMetric("controlHeight", self, 32))
        spacing = int(designMetric("spacing", self, 8))
        icon_sz = int(designMetric("iconSize", self, 16))
        font_sz = int(designMetric("statusBarFontSize", self, 11))
        self.progressBar.setMinimumWidth(140 if ctrl_h <= 28 else (200 if ctrl_h >= 40 else 180))
        setFont(self.progressTextLabel, font_sz)
        self._barRow.setSpacing(max(4, min(12, spacing)))
        btn_sz = ctrl_h if ctrl_h != 32 else 36
        self.closeButton.setFixedSize(btn_sz, btn_sz)
        self.closeButton.setIconSize(QSize(max(10, icon_sz - 4), max(10, icon_sz - 4)))
        _syncBarHighContrast(self, self.progressBar, "_hcBarApplied")
        self.update()

    def _updateA11y(self):
        self.setAccessibleName(self.title or _locText(self, "进度通知", "Progress notification"))
        self.closeButton.setAccessibleName(_locText(self, "关闭通知", "Close notification"))
        self.closeButton.setToolTip(_locText(self, "关闭", "Close"))
        self.progressBar.setAccessibleName(_locText(self, "进度", "Progress"))
        desc = progress_state_description(self, self.minimum(), self.maximum(), self.progress(), self.progressBar)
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
        paint_progress_info_bar(self, QPainter(self))

    def _stopTimers(self):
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

    def setProgressTextVisible(self, visible: bool):
        self.progressTextLabel.setVisible(bool(visible))
        self._updatePercentText()

    def _updatePercentText(self):
        span = self.maximum() - self.minimum()
        self.progressTextLabel.setText("" if span <= 0 else f"{int(round(self.progress() * 100))}%")

    def setTitle(self, title: str):
        self.title = str(title)
        self.titleLabel.setText(self.title)
        self.titleLabel.setVisible(bool(self.title))
        self._updateA11y()

    def setContent(self, content: str):
        self.content = str(content)
        self.contentLabel.setText(self.content)
        self.contentLabel.setVisible(bool(self.content))
        self._updateA11y()

    @classmethod
    def new(cls, icon, title, content="", orient=Qt.Vertical, isClosable=True,
            duration=-1, position=InfoBarPosition.TOP_RIGHT, parent=None,
            minimum=0, maximum=100, autoCloseOnFinish=False):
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
        paint_round_progress_info_bar(self, QPainter(self))


class SimpleToastView(QFrame):
    """Lightweight compact toast notification view."""

    closed = Signal()

    def __init__(self, text: str = "", icon: Union[InfoBarIcon, FluentIconBase, QIcon, str, None] = None,
                 title: str = "", isClosable: bool = False,
                 parent: Optional[QWidget] = None):
        """Initialize a SimpleToastView."""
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
        self.setAccessibleName(self.titleLabel.text() or self.textLabel.text() or _locText(self, "提示", "Toast"))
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
        return self.textLabel.text()

    def setText(self, text: str):
        self.textLabel.setText(str(text))
        self.textLabel.setVisible(bool(text))
        self.adjustSize()

    def title(self) -> str:
        return self.titleLabel.text()

    def setTitle(self, title: str):
        self.titleLabel.setText(str(title))
        self.titleLabel.setVisible(bool(title))
        self.adjustSize()

    def setClosable(self, closable: bool):
        self.closeButton.setVisible(bool(closable))

    def setBorderRadius(self, radius: int):
        self._borderRadius = max(0, int(radius))
        self.update()

    def setCustomBackgroundColor(self, light, dark):
        self._lightBg = QColor(light)
        self._darkBg = QColor(dark)
        self.update()

    def paintEvent(self, e):
        paint_toast_surface(
            self, QPainter(self), border_radius=self._borderRadius, light_bg=self._lightBg, dark_bg=self._darkBg
        )


class Toast(_ToastBehaviorMixin, QFrame):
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
        """Initialize a Toast notification."""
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
        connect_destroyed_cleanup(self, "_stopTimers")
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
        self.setAccessibleName(self._title or _locText(self, "通知", "Toast notification"))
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

    def _stopTimers(self):
        if self._dismissTimer is not None:
            self._dismissTimer.stop()
        if self.opacityAni is not None:
            self.opacityAni.stop()

    def paintEvent(self, e):
        paint_toast_surface(
            self,
            QPainter(self),
            is_error=(self._icon == InfoBarIcon.ERROR),
            border_radius=self._borderRadius,
            light_bg=self._lightBg,
            dark_bg=self._darkBg,
        )

    @classmethod
    def new(cls, title: str, content: str = "", icon=InfoBarIcon.INFORMATION,
            duration: int = 3000, isClosable: bool = True,
            position: InfoBarPosition = InfoBarPosition.TOP_RIGHT,
            parent: Optional[QWidget] = None):
        w = cls(title, content, icon, duration, isClosable, True, position, parent)
        w.show()
        return w

    @classmethod
    def info(cls, title: str, content: str = "", duration: int = 3000,
             position: InfoBarPosition = InfoBarPosition.TOP_RIGHT, parent=None):
        return cls.new(title, content, InfoBarIcon.INFORMATION, duration, True, position, parent)

    @classmethod
    def success(cls, title: str, content: str = "", duration: int = 3000,
                position: InfoBarPosition = InfoBarPosition.TOP_RIGHT, parent=None):
        return cls.new(title, content, InfoBarIcon.SUCCESS, duration, True, position, parent)

    @classmethod
    def warning(cls, title: str, content: str = "", duration: int = 3000,
                position: InfoBarPosition = InfoBarPosition.TOP_RIGHT, parent=None):
        return cls.new(title, content, InfoBarIcon.WARNING, duration, True, position, parent)

    @classmethod
    def error(cls, title: str, content: str = "", duration: int = 3000,
              position: InfoBarPosition = InfoBarPosition.TOP_RIGHT, parent=None):
        return cls.new(title, content, InfoBarIcon.ERROR, duration, True, position, parent)


class ProgressToast(_DeterminateProgressMixin, Toast):
    """Toast notification with an integrated determinate ProgressBar."""

    valueChanged = Signal(int)
    finished = Signal()

    def __init__(self, title: str, content: str = "",
                 icon: Union[InfoBarIcon, FluentIconBase, QIcon, str, None] = InfoBarIcon.INFORMATION,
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

    def _onProgressDisplayUpdated(self):
        self._updatePercent()

    def _autoCloseTimer(self):
        return self._finishTimer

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
        desc = progress_state_description(self, self.minimum(), self.maximum(), self.progress(), self.progressBar)
        self.progressBar.setAccessibleDescription(desc)
        self.setAccessibleDescription(f"{self._content} ({desc})".strip() if self._content else desc)

    def _stopTimers(self):
        if self._finishTimer is not None:
            self._finishTimer.stop()
        super()._stopTimers()

    def setPercentVisible(self, visible: bool):
        self.percentLabel.setVisible(bool(visible))

    def _updatePercent(self):
        span = self.maximum() - self.minimum()
        self.percentLabel.setText("0%" if span <= 0 else f"{int(round(self.progress() * 100))}%")


class IndeterminateProgressToast(Toast):
    """Toast notification with an integrated IndeterminateProgressBar."""

    def __init__(self, title: str, content: str = "",
                 icon: Union[InfoBarIcon, FluentIconBase, QIcon, str, None] = InfoBarIcon.INFORMATION,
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

    def _stopTimers(self):
        if self._doneTimer is not None:
            self._doneTimer.stop()
        if hasattr(self, "progressBar") and self.progressBar is not None:
            self.progressBar.stop()
        super()._stopTimers()

    def start(self):
        self.progressBar.start()

    def stop(self):
        self.progressBar.stop()

    def isRunning(self) -> bool:
        return self.progressBar.isStarted()

    def complete(self, title: Optional[str] = None, content: Optional[str] = None,
                 autoCloseDelay: int = 1200):
        self.stop()
        self.setIcon(InfoBarIcon.SUCCESS)
        if title is not None:
            self.setTitle(title)
        if content is not None:
            self.setContent(content)
        if autoCloseDelay > 0 and self._doneTimer is not None:
            self._doneTimer.start(int(autoCloseDelay))

    def fail(self, title: Optional[str] = None, content: Optional[str] = None):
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


class Pager(_PagerBehaviorMixin, QWidget):
    """Pagination control with first/prev/next/last, smart ellipsis, and page jump."""

    currentPageChanged = Signal(int)

    def __init__(self, pageCount: int = 1, parent: Optional[QWidget] = None,
                 maxVisiblePages: int = 7, showFirstLast: bool = True,
                 showJumpInput: bool = False, showTotalText: bool = False):
        """Initialize a Pager widget."""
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

    def paintEvent(self, e):
        super().paintEvent(e)
        paint_pager_focus(self, QPainter(self))
