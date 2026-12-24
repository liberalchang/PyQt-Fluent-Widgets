# coding:utf-8
"""NumberBox numeric input with Decimal stepping, keyboard support, validation, and design tokens."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ._m3_utils import drawFocusRing, isQtValid


def _toDecimal(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _parseFiniteDecimal(value) -> Decimal:
    """Convert value to a finite Decimal, raising ValueError on NaN, ±inf, bool, None, or invalid input."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"Invalid numeric value: {value!r}")
    if isinstance(value, Decimal):
        dec = value
    else:
        try:
            text = str(value).strip()
            if not text:
                raise ValueError(f"Invalid numeric value: {value!r}")
            dec = Decimal(text)
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ValueError(f"Invalid numeric value: {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"Non-finite numeric value: {value!r}")
    return dec


def _quantize(value: Decimal, decimals: int) -> Decimal:
    if decimals <= 0:
        return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    fmt = "1." + ("0" * decimals)
    return value.quantize(Decimal(fmt), rounding=ROUND_HALF_UP)


def _formatDecimal(value: Decimal, decimals: int) -> str:
    q = _quantize(value, decimals)
    if decimals <= 0:
        return str(int(q))
    return f"{q:.{decimals}f}"


class _StepArrowButton(QAbstractButton):
    """Compact up/down stepper button with no Tab stop (arrows handle keyboard stepping)."""

    def __init__(self, direction: int, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._direction = 1 if direction >= 0 else -1
        self._hovered = False
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setAutoRepeat(True)
        self.setAutoRepeatDelay(350)
        self.setAutoRepeatInterval(60)
        self.setAccessibleName("增加" if self._direction > 0 else "减少")

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect())

        if self.isEnabled() and (self.isDown() or self._hovered):
            token = SemanticColor.BG_PRESSED if self.isDown() else SemanticColor.BG_HOVER
            painter.setPen(Qt.NoPen)
            painter.setBrush(semanticColor(token, widget=self))
            painter.drawRoundedRect(rect.adjusted(1, 2, -1, -2), 3, 3)

        fg = semanticColor(
            SemanticColor.TEXT_PRIMARY if self.isEnabled() else SemanticColor.TEXT_DISABLED,
            widget=self,
        )
        cx, cy = rect.center().x(), rect.center().y()
        hw, hh = 3.5, 2.0
        pen = QPen(fg, 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        if self._direction > 0:
            painter.drawPolyline([QPointF(cx - hw, cy + hh), QPointF(cx, cy - hh), QPointF(cx + hw, cy + hh)])
        else:
            painter.drawPolyline([QPointF(cx - hw, cy - hh), QPointF(cx, cy + hh), QPointF(cx + hw, cy - hh)])


class _InputFrame(QWidget):
    """Themed rounded container that renders surface, border, error state, and focus ring."""

    def __init__(self, owner: QWidget, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._owner = owner
        self._focused = False
        self._error = False

    def setFocused(self, focused: bool):
        focused = bool(focused)
        if focused != self._focused:
            self._focused = focused
            self.update()

    def setError(self, error: bool):
        error = bool(error)
        if error != self._error:
            self._error = error
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        enabled = self.isEnabled() and self._owner.isEnabled()
        radius = float(designMetric("controlRadius", self._owner, 4))
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        bg = semanticColor(
            SemanticColor.BG_SURFACE if enabled else SemanticColor.BG_DISABLED,
            widget=self._owner,
        )
        if not enabled:
            border = semanticColor(SemanticColor.BORDER_DISABLED, widget=self._owner)
        elif self._error:
            border = semanticColor(SemanticColor.ERROR, widget=self._owner)
        elif self._focused:
            border = semanticColor(SemanticColor.FOCUS_RING, widget=self._owner)
        else:
            border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self._owner)

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        if self._focused and enabled:
            ring_color = semanticColor(
                SemanticColor.ERROR if self._error else SemanticColor.FOCUS_RING,
                widget=self._owner,
            )
            drawFocusRing(painter, QRectF(self.rect()), radius, self._owner, color=ring_color)


class _NumberLineEdit(QLineEdit):
    """Internal QLineEdit forwarding numeric keyboard shortcuts to NumberBox."""

    def __init__(self, box: "NumberBox", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._box = box
        self.setFrame(False)
        self.setStyleSheet("QLineEdit { background: transparent; border: none; padding: 0px; }")
        self.setFocusPolicy(Qt.StrongFocus)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self._box._onEditFocusChanged(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._box._onEditFocusChanged(False)
        self._box._commitText(emitEditingFinished=True)

    def keyPressEvent(self, event: QKeyEvent):
        if not self._box.isEnabled():
            event.ignore()
            return
        key = event.key()
        if key == Qt.Key_Up:
            if not self.isReadOnly():
                self._box.stepUp()
            event.accept()
            return
        if key == Qt.Key_Down:
            if not self.isReadOnly():
                self._box.stepDown()
            event.accept()
            return
        if key == Qt.Key_PageUp:
            if not self.isReadOnly():
                self._box.stepBy(10)
            event.accept()
            return
        if key == Qt.Key_PageDown:
            if not self.isReadOnly():
                self._box.stepBy(-10)
            event.accept()
            return
        if key == Qt.Key_Home:
            if not self.isReadOnly():
                self._box.setValue(self._box.minimum())
                self._box.clearError()
            event.accept()
            return
        if key == Qt.Key_End:
            if not self.isReadOnly():
                self._box.setValue(self._box.maximum())
                self._box.clearError()
            event.accept()
            return
        if key in (Qt.Key_Return, Qt.Key_Enter):
            self._box._commitText(emitEditingFinished=True)
            event.accept()
            return
        if key == Qt.Key_Escape:
            self._box._revertText()
            self._box.clearError()
            event.accept()
            return
        super().keyPressEvent(event)


class NumberBox(QWidget):
    """Fluent numeric input box with Decimal precision, keyboard stepping, and inline validation.

    Does not modify existing SpinBox / DoubleSpinBox behavior.
    """

    valueChanged = Signal(float)
    editingFinished = Signal()
    validationErrorChanged = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        value: float = 0.0,
        minimum: float = 0.0,
        maximum: float = 100.0,
        step: float = 1.0,
        decimals: int = 0,
        clampOnOutOfRange: bool = True,
        placeholder: str = "",
        buttonsVisible: bool = True,
    ):
        super().__init__(parent=parent)
        min_d = _parseFiniteDecimal(minimum)
        max_d = _parseFiniteDecimal(maximum)
        if min_d > max_d:
            raise ValueError(f"minimum ({minimum}) cannot be greater than maximum ({maximum})")
        step_d = _parseFiniteDecimal(step)
        if step_d <= 0:
            raise ValueError(f"step must be positive, got {step!r}")
        if isinstance(decimals, bool):
            raise ValueError(f"Invalid decimals: {decimals!r}")
        try:
            dec_places = int(decimals)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid decimals: {decimals!r}") from exc
        if dec_places < 0:
            raise ValueError(f"decimals must be non-negative, got {decimals!r}")

        self._minimum = min_d
        self._maximum = max_d
        self._step = max(Decimal("0.0000001"), abs(step_d))
        self._decimals = dec_places
        self._clampOnOutOfRange = bool(clampOnOutOfRange)
        self._buttonsVisible = bool(buttonsVisible)
        self._errorMessage = ""
        self._explicitAccessibleName: Optional[str] = None
        initial_error = ""
        try:
            self._value = _quantize(self._clampDecimal(_parseFiniteDecimal(value)), self._decimals)
        except ValueError:
            self._value = _quantize(self._clampDecimal(Decimal("0")), self._decimals)
            initial_error = "请输入有效数字"

        self._outerLayout = QVBoxLayout(self)
        self._outerLayout.setContentsMargins(0, 0, 0, 0)
        self._outerLayout.setSpacing(2)

        self._frame = _InputFrame(self, self)
        self._frameLayout = QHBoxLayout(self._frame)
        self._frameLayout.setContentsMargins(8, 0, 2, 0)
        self._frameLayout.setSpacing(2)

        self._lineEdit = _NumberLineEdit(self, self._frame)
        self._lineEdit.setPlaceholderText(placeholder)

        self._suffixLayout = QHBoxLayout()
        self._suffixLayout.setContentsMargins(0, 0, 0, 0)
        self._suffixLayout.setSpacing(2)

        self._upButton = _StepArrowButton(1, self._frame)
        self._downButton = _StepArrowButton(-1, self._frame)
        self._upButton.clicked.connect(self.stepUp)
        self._downButton.clicked.connect(self.stepDown)

        self._frameLayout.addWidget(self._lineEdit, 1)
        self._frameLayout.addLayout(self._suffixLayout, 0)
        self._frameLayout.addWidget(self._upButton, 0)
        self._frameLayout.addWidget(self._downButton, 0)

        self._errorLabel = QLabel(self)
        self._errorLabel.setWordWrap(True)
        self._errorLabel.hide()

        self._outerLayout.addWidget(self._frame)
        self._outerLayout.addWidget(self._errorLabel)

        self.setFocusProxy(self._lineEdit)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        designTokens.subscribe(self, self._onTokensChanged)
        self._applyMetrics()
        self._applyColors()
        self._updateDisplayText()
        self._syncButtonStates()
        self._updateAccessibleName()
        if initial_error:
            self._setError(initial_error)

    # ------------------------------------------------------------------
    # Properties / API
    # ------------------------------------------------------------------
    def lineEdit(self) -> QLineEdit:
        return self._lineEdit

    def inputFrame(self) -> QWidget:
        return self._frame

    def suffixLayout(self) -> QHBoxLayout:
        return self._suffixLayout

    def upButton(self) -> QAbstractButton:
        return self._upButton

    def downButton(self) -> QAbstractButton:
        return self._downButton

    def value(self) -> float:
        return float(_quantize(self._value, self._decimals))

    def decimalValue(self) -> Decimal:
        return _quantize(self._value, self._decimals)

    def setValue(self, value: float, *, clamp: bool = True):
        try:
            dec = _parseFiniteDecimal(value)
        except ValueError:
            self._updateDisplayText()
            self._setError("请输入有效数字")
            return
        if not clamp and (dec < self._minimum or dec > self._maximum):
            self._setError(self._rangeErrorText())
            return
        clamped = self._clampDecimal(dec)
        q_new = _quantize(clamped, self._decimals)
        q_old = _quantize(self._value, self._decimals)
        self._value = q_new
        self._updateDisplayText()
        self.clearError()
        self._syncButtonStates()
        if q_new != q_old:
            self.valueChanged.emit(float(q_new))

    def minimum(self) -> float:
        return float(self._minimum)

    def setMinimum(self, minimum: float):
        dec = _parseFiniteDecimal(minimum)
        self._minimum = dec
        if self._maximum < dec:
            self._maximum = dec
        self._applyBoundsClamp()

    def maximum(self) -> float:
        return float(self._maximum)

    def setMaximum(self, maximum: float):
        dec = _parseFiniteDecimal(maximum)
        self._maximum = dec
        if self._minimum > dec:
            self._minimum = dec
        self._applyBoundsClamp()

    def setRange(self, minimum: float, maximum: float):
        min_d = _parseFiniteDecimal(minimum)
        max_d = _parseFiniteDecimal(maximum)
        if min_d > max_d:
            raise ValueError(f"minimum ({minimum}) cannot be greater than maximum ({maximum})")
        self._minimum = min_d
        self._maximum = max_d
        self._applyBoundsClamp()

    def step(self) -> float:
        return float(self._step)

    def setStep(self, step: float):
        dec = _parseFiniteDecimal(step)
        if dec <= 0:
            raise ValueError("step must be positive")
        self._step = dec

    def decimals(self) -> int:
        return self._decimals

    def setDecimals(self, decimals: int):
        if isinstance(decimals, bool):
            raise ValueError(f"Invalid decimals: {decimals!r}")
        try:
            dec_places = int(decimals)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid decimals: {decimals!r}") from exc
        if dec_places < 0:
            raise ValueError(f"decimals must be non-negative, got {decimals!r}")
        if dec_places == self._decimals:
            return
        self._decimals = dec_places
        self._value = _quantize(self._clampDecimal(self._value), self._decimals)
        self._updateDisplayText()

    def clampOnOutOfRange(self) -> bool:
        return self._clampOnOutOfRange

    def setClampOnOutOfRange(self, enabled: bool):
        self._clampOnOutOfRange = bool(enabled)

    def isReadOnly(self) -> bool:
        return self._lineEdit.isReadOnly()

    def setReadOnly(self, readOnly: bool):
        self._lineEdit.setReadOnly(bool(readOnly))
        self._syncButtonStates()
        self._frame.update()

    def setButtonsVisible(self, visible: bool):
        self._buttonsVisible = bool(visible)
        self._upButton.setVisible(self._buttonsVisible)
        self._downButton.setVisible(self._buttonsVisible)

    def isButtonsVisible(self) -> bool:
        return self._buttonsVisible

    def placeholderText(self) -> str:
        return self._lineEdit.placeholderText()

    def setPlaceholderText(self, text: str):
        self._lineEdit.setPlaceholderText("" if text is None else str(text))

    def stepBy(self, steps: int):
        if not self.isEnabled() or self.isReadOnly():
            return
        # If the user typed a valid number before pressing arrow, start from it
        raw = self._lineEdit.text().strip()
        base = self._value
        if raw:
            try:
                parsed = _parseFiniteDecimal(raw)
                if self._minimum <= parsed <= self._maximum:
                    base = parsed
            except ValueError:
                pass
        target = self._clampDecimal(base + self._step * Decimal(int(steps)))
        self.setValue(target)

    def stepUp(self):
        self.stepBy(1)

    def stepDown(self):
        self.stepBy(-1)

    def isError(self) -> bool:
        return bool(self._errorMessage)

    def errorMessage(self) -> str:
        return self._errorMessage

    def clearError(self):
        self._setError("")

    def setAccessibleName(self, name: str):
        self._explicitAccessibleName = name if name else None
        self._updateAccessibleName()

    # ------------------------------------------------------------------
    # Validation & internals
    # ------------------------------------------------------------------
    def _clampDecimal(self, val: Decimal) -> Decimal:
        if val < self._minimum:
            return self._minimum
        if val > self._maximum:
            return self._maximum
        return val

    def _applyBoundsClamp(self):
        clamped = self._clampDecimal(self._value)
        if clamped != self._value:
            self.setValue(clamped)
        else:
            self._syncButtonStates()

    def _rangeErrorText(self) -> str:
        min_s = _formatDecimal(self._minimum, self._decimals)
        max_s = _formatDecimal(self._maximum, self._decimals)
        return f"数值需在 {min_s} 到 {max_s} 之间"

    def _setError(self, message: str):
        message = "" if message is None else str(message)
        changed = message != self._errorMessage
        self._errorMessage = message
        self._frame.setError(bool(message))
        self._errorLabel.setText(message)
        self._errorLabel.setVisible(bool(message))
        self.updateGeometry()
        if changed:
            self.validationErrorChanged.emit(message)

    def _updateDisplayText(self):
        formatted = _formatDecimal(self._value, self._decimals)
        if self._lineEdit.text() != formatted:
            self._lineEdit.setText(formatted)

    def _revertText(self):
        self._updateDisplayText()

    def _commitText(self, emitEditingFinished: bool = False):
        if self.isReadOnly() or not self.isEnabled():
            return
        raw = self._lineEdit.text().strip()
        if not raw:
            self._revertText()
            self._setError("请输入有效数字")
            if emitEditingFinished:
                self.editingFinished.emit()
            return
        try:
            parsed = _parseFiniteDecimal(raw)
        except ValueError:
            self._revertText()
            self._setError("请输入有效数字")
            if emitEditingFinished:
                self.editingFinished.emit()
            return

        if parsed < self._minimum or parsed > self._maximum:
            if self._clampOnOutOfRange:
                self.setValue(parsed, clamp=True)
            else:
                self._setError(self._rangeErrorText())
        else:
            self.setValue(parsed, clamp=True)

        if emitEditingFinished:
            self.editingFinished.emit()

    def _syncButtonStates(self):
        can_edit = self.isEnabled() and not self.isReadOnly()
        self._upButton.setVisible(self._buttonsVisible)
        self._downButton.setVisible(self._buttonsVisible)
        self._upButton.setEnabled(can_edit and self._value < self._maximum)
        self._downButton.setEnabled(can_edit and self._value > self._minimum)

    def _onEditFocusChanged(self, focused: bool):
        self._frame.setFocused(focused)

    def _updateAccessibleName(self):
        name = self._explicitAccessibleName or "数字输入"
        super().setAccessibleName(name)
        self._lineEdit.setAccessibleName(name)

    # ------------------------------------------------------------------
    # Design tokens sync
    # ------------------------------------------------------------------
    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applyMetrics()
        self._applyColors()
        self._frame.update()

    def _applyMetrics(self):
        h = int(designMetric("controlHeight", self, 32))
        font_size = int(designMetric("inputFontSize", self, 13))
        pad_x = int(designMetric("inputPaddingX", self, 10))
        btn_w = int(designMetric("spinStepButtonWidth", self, 28))
        err_size = int(designMetric("errorFontSize", self, 12))

        self._frame.setFixedHeight(h)
        self._frameLayout.setContentsMargins(pad_x, 0, 2, 0)
        self._lineEdit.setFont(getFont(font_size))
        self._errorLabel.setFont(getFont(err_size))
        btn_h = max(16, h - 6)
        self._upButton.setFixedSize(btn_w, btn_h)
        self._downButton.setFixedSize(btn_w, btn_h)
        self.updateGeometry()

    def _applyColors(self):
        enabled = self.isEnabled()
        text_color = semanticColor(
            SemanticColor.TEXT_PRIMARY if enabled else SemanticColor.TEXT_DISABLED,
            widget=self,
        )
        pal = self._lineEdit.palette()
        pal.setColor(self._lineEdit.foregroundRole(), text_color)
        pal.setColor(pal.ColorRole.PlaceholderText, semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self._lineEdit.setPalette(pal)

        e_pal = self._errorLabel.palette()
        e_pal.setColor(self._errorLabel.foregroundRole(), semanticColor(SemanticColor.ERROR, widget=self))
        self._errorLabel.setPalette(e_pal)
        self._frame.update()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange and hasattr(self, "_frame"):
            self._syncButtonStates()
            self._applyColors()
        elif event.type() == QEvent.ParentChange and hasattr(self, "_frame"):
            self._onTokensChanged()

    def sizeHint(self) -> QSize:
        h = int(designMetric("controlHeight", self, 32))
        extra_h = self._errorLabel.sizeHint().height() + 2 if self._errorLabel.isVisible() else 0
        return QSize(180, h + extra_h)
