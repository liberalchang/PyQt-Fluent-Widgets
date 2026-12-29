# coding:utf-8
"""Progress buttons, filled/step progress bars, multi-segment ring, radial gauge, and waiting dialog."""

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import (
    Property,
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QPointF,
    QPropertyAnimation,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QIcon, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from ...common.design_tokens import designMetric
from ...common.font import setFont
from ...common.icon import FluentIconBase
from ...common.material_surface import subscribe_material_surface
from ..dialog_box.message_box_base import MessageBoxBase
from .button import PushButton
from .progress_ring import IndeterminateProgressRing
from ._feedback_progress.common import (
    apply_button_density,
    best_foreground as _bestForeground,
    clamp as _clamp,
    coerce_ring_segment,
    coerce_step_item,
    connect_destroyed_cleanup,
    format_progress_text,
    loc_text as _locText,
    semantic_accent as _semanticAccent,
    update_progress_button_a11y,
    update_step_a11y,
)
from ._feedback_progress.controls import (
    _MultiSegmentRingBehaviorMixin,
    _ProgressBarStateMixin,
    _RadialGaugeBehaviorMixin,
    _StepProgressBehaviorMixin,
)
from ._feedback_progress.painting import (
    paint_filled_progress_bar,
    paint_indeterminate_push_button,
    paint_multi_segment_ring,
    paint_progress_push_button,
    paint_radial_gauge,
    paint_step_progress_bar,
)


class ProgressPushButton(_ProgressBarStateMixin, PushButton):
    """Push button displaying determinate progress directly inside the button."""

    valueChanged = Signal(int)
    progressChanged = Signal(float)
    finished = Signal()

    def __init__(self, text: str = "", parent: Optional[QWidget] = None,
                 icon: Union[QIcon, str, FluentIconBase, None] = None,
                 minimum: int = 0, maximum: int = 100, useAni: bool = True):
        """Initialize a determinate progress push button."""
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
        connect_destroyed_cleanup(self, "_cleanupAni")
        subscribe_material_surface(self, self._onSurfaceChanged)
        self._applyDensity()
        self._updateA11y()

    def _onSurfaceChanged(self):
        self._applyDensity()
        self.update()

    def _applyDensity(self):
        apply_button_density(self)

    def _afterStateChange(self):
        self._updateA11y()

    def _updateA11y(self):
        update_progress_button_a11y(
            self, self._minimum, self._maximum, self.progress(), self._isError, self._isPaused
        )

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "_isPaused"):
            self._updateA11y()

    def _cleanupAni(self):
        if self._valueAni is not None:
            self._valueAni.stop()

    def _getAnimatedValue(self) -> float:
        return self._animatedValue

    def _setAnimatedValue(self, val: float):
        self._animatedValue = float(val)
        self.update()

    animatedValue = Property(float, _getAnimatedValue, _setAnimatedValue)

    def minimum(self) -> int:
        return self._minimum

    def maximum(self) -> int:
        return self._maximum

    def setRange(self, minimum: int, maximum: int):
        self._minimum = int(minimum)
        self._maximum = max(self._minimum, int(maximum))
        self.setValue(self._value)

    def value(self) -> int:
        return self._value

    def setValue(self, value: int):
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
        span = self._maximum - self._minimum
        return 0.0 if span <= 0 else _clamp((self._value - self._minimum) / span, 0.0, 1.0)

    def setProgress(self, ratio: float):
        r = _clamp(float(ratio), 0.0, 1.0)
        self.setValue(int(round(self._minimum + (self._maximum - self._minimum) * r)))

    def isUseAni(self) -> bool:
        return self._useAni

    def setUseAni(self, useAni: bool):
        self._useAni = bool(useAni)
        if not self._useAni and self._valueAni is not None:
            self._valueAni.stop()
            self._animatedValue = float(self._value)
            self.update()

    def barStyle(self) -> str:
        return self._barStyle

    def setBarStyle(self, style: str):
        if style not in ("fill", "bottom"):
            raise ValueError(f"Unsupported barStyle: {style!r}")
        self._barStyle = style
        self.update()

    def setProgressTextVisible(self, visible: bool):
        self._showProgressText = bool(visible)
        self.update()

    def isProgressTextVisible(self) -> bool:
        return self._showProgressText

    def setFormat(self, fmt: str):
        self._format = str(fmt)
        self.update()

    def format(self) -> str:
        return self._format

    def reset(self):
        self._isPaused = False
        self._isError = False
        self.setValue(self._minimum)

    def _progressText(self) -> str:
        return format_progress_text(self._format, self._value, self._minimum, self._maximum)

    def hideEvent(self, e):
        if self._valueAni is not None and self._valueAni.state() == QAbstractAnimation.Running:
            self._valueAni.stop()
            self._animatedValue = float(self._value)
        super().hideEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        paint_progress_push_button(self, QPainter(self))


class IndeterminateProgressPushButton(PushButton):
    """Push button displaying an animated indeterminate loading spinner."""

    loadingChanged = Signal(bool)

    def __init__(self, text: str = "", parent: Optional[QWidget] = None,
                 icon: Union[QIcon, str, FluentIconBase, None] = None,
                 loadingText: str = "", disableWhileLoading: bool = True):
        """Initialize an indeterminate progress push button."""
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
        connect_destroyed_cleanup(self, "_cleanupAni")
        subscribe_material_surface(self, self._onSurfaceChanged)
        self._applyDensity()

    def _onSurfaceChanged(self):
        self._applyDensity()
        self.update()

    def _applyDensity(self):
        ctrl_h = apply_button_density(self)
        if not self._customSpinnerSize:
            self._spinnerSize = 12 if ctrl_h <= 28 else (16 if ctrl_h >= 40 else 14)

    def _updateA11y(self):
        self.setAccessibleDescription(_locText(self, "正在加载", "Loading") if self._loading else "")

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.EnabledChange and hasattr(self, "_spinAni"):
            self._syncSpinner()
        elif e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "_loading"):
            self._updateA11y()

    def _cleanupAni(self):
        if self._spinAni is not None:
            self._spinAni.stop()

    def _getSpinAngle(self) -> float:
        return self._spinAngle

    def _setSpinAngle(self, angle: float):
        self._spinAngle = float(angle) % 360.0
        self.update()

    spinAngle = Property(float, _getSpinAngle, _setSpinAngle)

    def setText(self, text: str):
        if not self._loading:
            self._idleText = text
        super().setText(text)

    def loadingText(self) -> str:
        return self._loadingText

    def setLoadingText(self, text: str):
        self._loadingText = text
        if self._loading and self._loadingText:
            super().setText(self._loadingText)
        self.update()

    def isLoading(self) -> bool:
        return self._loading

    def isAnimating(self) -> bool:
        return self._spinAni is not None and self._spinAni.state() == QAbstractAnimation.Running

    def setLoading(self, loading: bool):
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
        self.setLoading(True)

    def stop(self):
        self.setLoading(False)

    def setDisableWhileLoading(self, disable: bool):
        self._disableWhileLoading = bool(disable)

    def isDisableWhileLoading(self) -> bool:
        return self._disableWhileLoading

    def setSpinnerSize(self, size: int):
        self._customSpinnerSize = True
        self._spinnerSize = max(8, int(size))
        self.update()

    def setStrokeWidth(self, width: float):
        self._strokeWidth = max(1.0, float(width))
        self.update()

    def setCustomSpinnerColor(self, light, dark):
        self._lightSpinnerColor = QColor(light)
        self._darkSpinnerColor = QColor(dark)
        self.update()

    def spinnerColor(self) -> QColor:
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
        if self._loading:
            paint_indeterminate_push_button(self, QPainter(self))


class FilledProgressBar(_ProgressBarStateMixin, QProgressBar):
    """Pill-shaped filled progress bar with thick track, optional label, and status colors."""

    def __init__(self, parent: Optional[QWidget] = None, useAni: bool = True,
                 height: int = 18):
        """Initialize a filled progress bar."""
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
        connect_destroyed_cleanup(self, "_cleanupAni")

    def _cleanupAni(self):
        if self._ani is not None:
            self._ani.stop()

    def getVal(self) -> float:
        return self._val

    def setVal(self, v: float):
        self._val = float(v)
        self.update()

    val = Property(float, getVal, setVal)

    def isUseAni(self) -> bool:
        return self._useAni

    def setUseAni(self, useAni: bool):
        self._useAni = bool(useAni)
        if not self._useAni:
            self._ani.stop()
            self._val = float(self.value())
            self.update()

    useAni = Property(bool, isUseAni, setUseAni)

    def borderRadius(self) -> float:
        return float(self._borderRadius) if self._borderRadius is not None else self.height() / 2.0

    def setBorderRadius(self, radius: Optional[int]):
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

    def setCustomBackgroundColor(self, light, dark):
        self.lightBackgroundColor = QColor(light)
        self.darkBackgroundColor = QColor(dark)
        self.update()

    def valText(self) -> str:
        return format_progress_text(
            self.format(), self.value(), self.minimum(), self.maximum(), locale=self.locale()
        )

    def hideEvent(self, e):
        if self._ani.state() == QAbstractAnimation.Running:
            self._ani.stop()
            self._val = float(self.value())
        super().hideEvent(e)

    def paintEvent(self, e):
        paint_filled_progress_bar(self, QPainter(self))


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


class StepProgressBar(_StepProgressBehaviorMixin, QWidget):
    """Multi-step progress indicator supporting horizontal and vertical layouts."""

    currentStepChanged = Signal(int)
    stepClicked = Signal(int)
    _STEP_ITEM_CLS = StepItem
    _STEP_STATUS_CLS = StepStatus

    def __init__(self, steps: Optional[Sequence[Union[str, Tuple[str, str], dict, StepItem]]] = None,
                 parent: Optional[QWidget] = None,
                 orientation: Qt.Orientation = Qt.Horizontal):
        """Initialize a step progress bar."""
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

    def _updateA11y(self):
        update_step_a11y(self, self._steps, self._currentStep, self.stepStatus)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "_steps"):
            self._updateA11y()

    @staticmethod
    def _coerceStep(item) -> StepItem:
        return coerce_step_item(item, StepItem, StepStatus)

    def paintEvent(self, e):
        self._nodeCenters = paint_step_progress_bar(self, QPainter(self), StepStatus)


@dataclass
class RingSegment:
    """Segment descriptor for MultiSegmentProgressRing."""

    value: float
    color: QColor
    label: str = ""


class MultiSegmentProgressRing(_MultiSegmentRingBehaviorMixin, QWidget):
    """Circular progress ring displaying multiple color-coded segments."""

    segmentsChanged = Signal()
    segmentClicked = Signal(int)
    segmentHovered = Signal(int)
    _SEGMENT_CLS = RingSegment

    def __init__(self, parent: Optional[QWidget] = None, strokeWidth: int = 10,
                 gapAngle: float = 2.0, useAni: bool = True):
        """Initialize a multi-segment progress ring."""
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
        connect_destroyed_cleanup(self, "_cleanupAni")

    def _cleanupAni(self):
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
        return coerce_ring_segment(item, RingSegment)

    def paintEvent(self, e):
        self._arcSpans = paint_multi_segment_ring(self, QPainter(self))


class RadialGauge(_RadialGaugeBehaviorMixin, QWidget):
    """Dashboard radial gauge with arc, tick marks, threshold zones, and optional needle."""

    valueChanged = Signal(float)

    def __init__(self, parent: Optional[QWidget] = None, minimum: float = 0.0,
                 maximum: float = 100.0, unit: str = "", title: str = "",
                 useAni: bool = True):
        """Initialize a radial gauge widget."""
        super().__init__(parent)
        self._minimum = float(minimum)
        self._maximum = max(self._minimum, float(maximum))
        self._value = self._minimum
        self._animatedValue = self._minimum
        self._unit = str(unit)
        self._title = str(title)
        self._useAni = bool(useAni)
        self._strokeWidth = 10.0
        self._startAngle = 225.0
        self._spanAngle = 270.0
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
        connect_destroyed_cleanup(self, "_cleanupAni")

    def _cleanupAni(self):
        if self._ani is not None:
            self._ani.stop()

    def _getAnimatedValue(self) -> float:
        return self._animatedValue

    def _setAnimatedValue(self, val: float):
        self._animatedValue = float(val)
        self.update()

    animatedValue = Property(float, _getAnimatedValue, _setAnimatedValue)

    def paintEvent(self, e):
        paint_radial_gauge(self, QPainter(self))


class IndeterminateProgressRingDialog(MessageBoxBase):
    """Fluent modal waiting dialog displaying an IndeterminateProgressRing."""

    canceled = Signal()

    def __init__(self, title: str = "Please wait", content: str = "",
                 parent: Optional[QWidget] = None, cancelable: bool = True,
                 ringSize: int = 48):
        """Initialize an indeterminate progress ring waiting dialog."""
        super().__init__(parent)
        self.titleLabel = QLabel(title, self.widget)
        self.contentLabel = QLabel(content, self.widget)
        self.progressRing = IndeterminateProgressRing(self.widget, start=False)

        setFont(self.titleLabel, 18, QFont.DemiBold)
        setFont(self.contentLabel, 13, QFont.Normal)
        self.contentLabel.setWordWrap(True)
        self.contentLabel.setVisible(bool(content))
        size = max(24, int(ringSize))
        self.progressRing.setFixedSize(size, size)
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
        connect_destroyed_cleanup(self, "_cleanupRing")

    def _cleanupRing(self):
        if self.progressRing is not None:
            self.progressRing.stop()

    def _onRejected(self):
        self.stop()
        if not self._canceledEmitted:
            self._canceledEmitted = True
            self.canceled.emit()

    def title(self) -> str:
        return self.titleLabel.text()

    def setTitle(self, title: str):
        self.titleLabel.setText(str(title))

    def content(self) -> str:
        return self.contentLabel.text()

    def setContent(self, content: str):
        self.contentLabel.setText(str(content))
        self.contentLabel.setVisible(bool(content))

    def setCancelButtonVisible(self, visible: bool):
        self.cancelButton.setVisible(bool(visible))
        self.buttonGroup.setVisible(bool(visible))

    def setCancelButtonText(self, text: str):
        self.cancelButton.setText(str(text))

    def setRingSize(self, size: int):
        s = max(24, int(size))
        self.progressRing.setFixedSize(s, s)

    def setStrokeWidth(self, width: int):
        self.progressRing.setStrokeWidth(max(2, int(width)))

    def start(self):
        self.progressRing.start()

    def stop(self):
        self.progressRing.stop()

    def isRunning(self) -> bool:
        return self.progressRing.aniGroup.state() == QAbstractAnimation.Running

    def finish(self):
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
