# coding:utf-8
"""Cohesive pure-Python behavior mixins for ``feedback_progress`` widgets."""

from typing import Iterable, List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import QAbstractAnimation, QPointF, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QSizePolicy, QToolTip

from .common import (
    clamp,
    coerce_ring_segment,
    coerce_step_item,
    hit_test_ring_segment,
    hit_test_step_node,
    resolve_bar_color,
    semantic_accent,
    semantic_error,
    step_minimum_size_hint,
    step_size_hint,
)


class _ProgressBarStateMixin:
    """Shared custom-color and paused/error state logic for progress bars and buttons."""

    def setCustomBarColor(self, light, dark):
        self._lightBarColor = QColor(light)
        self._darkBarColor = QColor(dark)
        self.update()

    def _afterStateChange(self) -> None:
        pass

    def pause(self):
        self._isPaused = True
        self._afterStateChange()
        self.update()

    def resume(self):
        self._isPaused = False
        self._isError = False
        self._afterStateChange()
        self.update()

    def setPaused(self, paused: bool):
        self._isPaused = bool(paused)
        self._afterStateChange()
        self.update()

    def isPaused(self) -> bool:
        return self._isPaused

    def error(self):
        self._isError = True
        self._afterStateChange()
        self.update()

    def setError(self, isError: bool):
        self._isError = bool(isError)
        if not self._isError:
            self._isPaused = False
        self._afterStateChange()
        self.update()

    def isError(self) -> bool:
        return self._isError

    def barColor(self) -> QColor:
        return resolve_bar_color(self, self._isError, self._isPaused, self._lightBarColor, self._darkBarColor)


class _StepProgressBehaviorMixin:
    """Step management, sizing, hit-testing, and input navigation for ``StepProgressBar``."""

    def _makeStepItem(self, title: str, description: str = "", status=None):
        return self._STEP_ITEM_CLS(title, description, status)

    def steps(self):
        return [self._makeStepItem(s.title, s.description, s.status) for s in self._steps]

    def count(self) -> int:
        return len(self._steps)

    def setSteps(self, steps: Sequence):
        self._steps = [coerce_step_item(s, self._STEP_ITEM_CLS, self._STEP_STATUS_CLS) for s in steps]
        self._currentStep = 0 if self._steps else -1
        self._updateA11y()
        self.updateGeometry()
        self.update()

    def addStep(self, title: str, description: str = "") -> int:
        self._steps.append(self._makeStepItem(str(title), str(description)))
        if self._currentStep < 0:
            self._currentStep = 0
        self._updateA11y()
        self.updateGeometry()
        self.update()
        return len(self._steps) - 1

    def currentStep(self) -> int:
        return self._currentStep

    def setCurrentStep(self, index: int):
        if not self._steps:
            self._currentStep = -1
            self._updateA11y()
            self.update()
            return
        idx = int(clamp(index, 0, len(self._steps) - 1))
        changed = idx != self._currentStep
        self._currentStep = idx
        self._updateA11y()
        self.update()
        if changed:
            self.currentStepChanged.emit(idx)

    def nextStep(self):
        if self._steps:
            self.setCurrentStep(self._currentStep + 1)

    def previousStep(self):
        if self._steps:
            self.setCurrentStep(self._currentStep - 1)

    def setStepStatus(self, index: int, status):
        if not (0 <= index < len(self._steps)):
            raise IndexError(f"Step index out of range: {index}")
        if status is None:
            self._steps[index].status = None
        elif isinstance(status, self._STEP_STATUS_CLS):
            self._steps[index].status = status
        else:
            self._steps[index].status = self._STEP_STATUS_CLS(str(status).lower())
        self._updateA11y()
        self.update()

    def stepStatus(self, index: int):
        if not (0 <= index < len(self._steps)):
            raise IndexError(f"Step index out of range: {index}")
        explicit = self._steps[index].status
        if explicit is not None:
            return explicit
        if index < self._currentStep:
            return self._STEP_STATUS_CLS.COMPLETED
        return self._STEP_STATUS_CLS.ACTIVE if index == self._currentStep else self._STEP_STATUS_CLS.PENDING

    def reset(self):
        for s in self._steps:
            s.status = None
        self.setCurrentStep(0 if self._steps else -1)

    def setClickable(self, clickable: bool):
        self._clickable = bool(clickable)
        self.setCursor(Qt.PointingHandCursor if self._clickable else Qt.ArrowCursor)

    def isClickable(self) -> bool:
        return self._clickable

    def orientation(self) -> Qt.Orientation:
        return self._orientation

    def setOrientation(self, orientation: Qt.Orientation):
        self._orientation = orientation
        if orientation == Qt.Horizontal:
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        else:
            self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.updateGeometry()
        self.update()

    def setCustomAccentColor(self, light, dark):
        self._lightAccentColor = QColor(light)
        self._darkAccentColor = QColor(dark)
        self.update()

    def _accentColor(self) -> QColor:
        return semantic_accent(self, self._lightAccentColor, self._darkAccentColor)

    def _errorColor(self) -> QColor:
        return semantic_error(self)

    def _hasDescriptions(self) -> bool:
        return any(bool(s.description) for s in self._steps)

    def sizeHint(self) -> QSize:
        return step_size_hint(self, len(self._steps), self._hasDescriptions(), self._orientation)

    def minimumSizeHint(self) -> QSize:
        return step_minimum_size_hint(self, len(self._steps), self._hasDescriptions(), self._orientation)

    def _hitTest(self, pos: QPointF) -> int:
        return hit_test_step_node(self._nodeCenters, self._nodeRadius, pos)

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


class _MultiSegmentRingBehaviorMixin:
    """Segment management, animation, tooltip, and hit-testing for ``MultiSegmentProgressRing``."""

    def segments(self):
        cls = self._SEGMENT_CLS
        return [cls(s.value, QColor(s.color), s.label) for s in self._segments]

    def setSegments(self, segments: Iterable):
        self._segments = [coerce_ring_segment(s, self._SEGMENT_CLS) for s in segments]
        self._restartAni()
        self.segmentsChanged.emit()

    def addSegment(self, value: float, color: Union[QColor, str], label: str = ""):
        self._segments.append(self._SEGMENT_CLS(max(0.0, float(value)), QColor(color), str(label)))
        self._restartAni()
        self.segmentsChanged.emit()

    def clearSegments(self):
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
        if self._total is not None and self._total > 0:
            return float(self._total)
        return sum(s.value for s in self._segments)

    def setTotal(self, total: Optional[float]):
        self._total = float(total) if total is not None else None
        self.update()

    def strokeWidth(self) -> int:
        return self._strokeWidth

    def setStrokeWidth(self, width: int):
        self._strokeWidth = max(2, int(width))
        self.update()

    def gapAngle(self) -> float:
        return self._gapAngle

    def setGapAngle(self, degrees: float):
        self._gapAngle = max(0.0, float(degrees))
        self.update()

    def setCenterText(self, title: str, subtitle: str = ""):
        self._centerTitle = str(title)
        self._centerSubtitle = str(subtitle)
        self.update()

    def setTextVisible(self, visible: bool):
        self._textVisible = bool(visible)
        self.update()

    def isTextVisible(self) -> bool:
        return self._textVisible

    def setCustomBackgroundColor(self, light, dark):
        self.lightBackgroundColor = QColor(light)
        self.darkBackgroundColor = QColor(dark)
        self.update()

    def _hitTestSegment(self, pos: QPointF) -> int:
        return hit_test_ring_segment(self.width(), self.height(), self._strokeWidth, self._arcSpans, pos)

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


class _RadialGaugeBehaviorMixin:
    """Range, value, threshold zone, and styling logic for ``RadialGauge``."""

    def minimum(self) -> float:
        return self._minimum

    def maximum(self) -> float:
        return self._maximum

    def setRange(self, minimum: float, maximum: float):
        self._minimum = float(minimum)
        self._maximum = max(self._minimum, float(maximum))
        self.setValue(self._value)

    def value(self) -> float:
        return self._value

    def setValue(self, value: float):
        clamped = clamp(float(value), self._minimum, self._maximum)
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
        return self._unit

    def setUnit(self, unit: str):
        self._unit = str(unit)
        self.update()

    def title(self) -> str:
        return self._title

    def setTitle(self, title: str):
        self._title = str(title)
        self.update()

    def setStrokeWidth(self, width: float):
        self._strokeWidth = max(2.0, float(width))
        self.update()

    def setAngles(self, startAngle: float, spanAngle: float):
        self._startAngle = float(startAngle)
        self._spanAngle = clamp(float(spanAngle), 30.0, 360.0)
        self.update()

    def setTickCount(self, count: int):
        self._tickCount = max(0, int(count))
        self.update()

    def setShowTicks(self, show: bool):
        self._showTicks = bool(show)
        self.update()

    def setShowNeedle(self, show: bool):
        self._showNeedle = bool(show)
        self.update()

    def setZones(self, zones: Sequence[Tuple[float, Union[QColor, str]]]):
        self._zones = sorted([(float(v), QColor(c)) for v, c in zones], key=lambda item: item[0])
        self.update()

    def setCustomAccentColor(self, light, dark):
        self._lightAccentColor = QColor(light)
        self._darkAccentColor = QColor(dark)
        self.update()

    def _activeColorForValue(self, val: float) -> QColor:
        for threshold, color in self._zones:
            if val <= threshold and color.isValid():
                return color
        if self._zones and self._zones[-1][1].isValid():
            return self._zones[-1][1]
        return semantic_accent(self, self._lightAccentColor, self._darkAccentColor)

    def sizeHint(self) -> QSize:
        return QSize(160, 160)

    def hideEvent(self, e):
        if self._ani.state() == QAbstractAnimation.Running:
            self._ani.stop()
            self._animatedValue = self._value
        super().hideEvent(e)
