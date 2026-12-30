# coding:utf-8
"""FluentForm: validated form container with required markers, help text, inline errors,
custom validators, first-error focus/scrolling, field linking, and safe reset.
"""
from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from .combo_box import ComboBox
from .line_edit import LineEdit, PasswordLineEdit, PlainTextEdit
from .number_box import NumberBox, _formatDecimal
from .path_picker import PathMode, PathPicker
from .switch_button import SwitchButton
from .unit_spin_box import UnitSpec, UnitSpinBox
from ._m3_utils import isQtValid
from ._m4_utils import (
    ensureWidgetVisibleInScrollArea,
    findFocusableWidget,
    isEmptyValue,
    normalizeEnumOptions,
    valuesEqual,
)


ValidatorFn = Callable[..., Any]


class FormFieldType(Enum):
    """Supported field widget types for FluentForm."""

    TEXT = "text"
    MULTILINE = "multiline"
    PASSWORD = "password"
    INT = "int"
    FLOAT = "float"
    UNIT_NUMBER = "unit_number"
    BOOL = "bool"
    ENUM = "enum"
    PATH = "path"
    CUSTOM = "custom"


@dataclass
class FormFieldSpec:
    """Field specification for FluentForm."""

    key: str
    label: str = ""
    fieldType: FormFieldType = FormFieldType.TEXT
    default: Any = None
    value: Any = None
    required: bool = False
    requiredMessage: str = ""
    helpText: str = ""
    placeholder: str = ""
    enabled: bool = True
    visible: bool = True
    readOnly: bool = False
    validator: Optional[ValidatorFn] = None
    validators: List[ValidatorFn] = field(default_factory=list)
    options: Any = None
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    step: Optional[float] = None
    decimals: Optional[int] = None
    unit: str = ""
    units: Optional[Union[Sequence[UnitSpec], Mapping[str, float]]] = None
    convertOnUnitChange: bool = True
    clampOnOutOfRange: bool = True
    pathMode: PathMode = PathMode.FILE
    fileFilter: str = ""
    mustExist: Optional[bool] = None
    visibleWhen: Optional[Callable[[Dict[str, Any]], bool]] = None
    enabledWhen: Optional[Callable[[Dict[str, Any]], bool]] = None
    requiredWhen: Optional[Callable[[Dict[str, Any]], bool]] = None
    widget: Optional[QWidget] = None
    getter: Optional[Callable[[], Any]] = None
    setter: Optional[Callable[[Any], None]] = None
    changedSignal: Any = None

    def __post_init__(self):
        if not self.label:
            self.label = self.key
        if not isinstance(self.fieldType, FormFieldType):
            self.fieldType = FormFieldType(str(self.fieldType).lower())
        if self.value is None and self.default is not None:
            self.value = self.default
        elif self.default is None and self.value is not None:
            self.default = self.value
        elif self.value is None and self.default is None:
            if self.fieldType in (FormFieldType.TEXT, FormFieldType.MULTILINE, FormFieldType.PASSWORD, FormFieldType.PATH):
                self.default = ""
                self.value = ""
            elif self.fieldType == FormFieldType.INT:
                self.default = 0
                self.value = 0
            elif self.fieldType in (FormFieldType.FLOAT, FormFieldType.UNIT_NUMBER):
                self.default = 0.0
                self.value = 0.0
            elif self.fieldType == FormFieldType.BOOL:
                self.default = False
                self.value = False


def _normalizeValidatorResult(result: Any) -> Tuple[bool, str]:
    if result is None or result is True:
        return True, ""
    if result is False:
        return False, "输入无效"
    if isinstance(result, str):
        msg = result.strip()
        return (len(msg) == 0), msg
    if isinstance(result, tuple) and len(result) == 2:
        ok, msg = result
        return bool(ok), "" if ok else str(msg or "输入无效")
    return True, ""


def _callValidator(fn: ValidatorFn, value: Any, values: Dict[str, Any]) -> Any:
    """Support both validator(value) and validator(value, values) signatures."""
    import inspect
    try:
        sig = inspect.signature(fn)
        params = [
            p for p in sig.parameters.values()
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values())
        if has_varargs or len(params) >= 2:
            return fn(value, values)
    except (ValueError, TypeError):
        pass
    return fn(value)


class _FormFieldRow(QWidget):
    """Single FluentForm field row containing label, required mark, control, help, and inline error."""

    def __init__(self, spec: FormFieldSpec, control: QWidget, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.spec = spec
        self.control = control
        self._required = bool(spec.required)
        self._error = ""
        self._baseAccessibleDesc = control.accessibleDescription() or ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        label_row = QHBoxLayout()
        label_row.setContentsMargins(0, 0, 0, 0)
        label_row.setSpacing(3)

        self._label = QLabel(spec.label, self)
        self._reqMark = QLabel("*", self)
        self._reqMark.setToolTip("必填项")
        self._reqMark.setVisible(self._required)

        label_row.addWidget(self._label)
        label_row.addWidget(self._reqMark)
        label_row.addStretch(1)
        layout.addLayout(label_row)

        layout.addWidget(control)

        self._helpLabel = QLabel(spec.helpText, self)
        self._helpLabel.setWordWrap(True)
        self._helpLabel.setVisible(bool(spec.helpText))
        layout.addWidget(self._helpLabel)

        self._errorLabel = QLabel(self)
        self._errorLabel.setWordWrap(True)
        self._errorLabel.hide()
        layout.addWidget(self._errorLabel)

        self._applyStyle()
        self._updateAccessibleName()

    def setRequired(self, required: bool):
        self._required = bool(required)
        self._reqMark.setVisible(self._required)
        self._updateAccessibleName()

    def setHelpText(self, text: str):
        text = "" if text is None else str(text)
        self._helpLabel.setText(text)
        self._helpLabel.setVisible(bool(text))

    def setError(self, message: str):
        self._error = "" if message is None else str(message).strip()
        if self._error:
            self._errorLabel.setText(f"⚠ {self._error}")
            self._errorLabel.show()
            self._errorLabel.setAccessibleName(f"{self.spec.label}错误：{self._error}")
            self.control.setAccessibleDescription(f"错误：{self._error}")
        else:
            self._errorLabel.clear()
            self._errorLabel.hide()
            self._errorLabel.setAccessibleName("")
            self.control.setAccessibleDescription(self._baseAccessibleDesc)
        self._updateAccessibleName()
        # Propagate error visual border to supported M3 inputs
        if hasattr(self.control, "setValidationError") and not isinstance(self.control, (NumberBox, PathPicker)):
            pass
        self.control.setProperty("hasError", bool(self._error))

    def error(self) -> str:
        return self._error

    def _updateAccessibleName(self):
        parts = [self.spec.label]
        if self._required:
            parts.append("必填")
        if self._error:
            parts.append(f"错误：{self._error}")
        self.control.setAccessibleName("，".join(parts))

    def _applyStyle(self):
        fs = designMetric("formLabelFontSize", self, 13)
        help_fs = designMetric("formHelpFontSize", self, 12)
        err_fs = designMetric("errorFontSize", self, 12)
        self._label.setFont(getFont(fs))
        self._reqMark.setFont(getFont(fs))
        self._helpLabel.setFont(getFont(help_fs))
        self._errorLabel.setFont(getFont(err_fs))

        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        err = colorToQss(semanticColor(SemanticColor.ERROR, widget=self))
        self._label.setStyleSheet(f"color: {fg}; background: transparent;")
        self._reqMark.setStyleSheet(f"color: {err}; background: transparent; font-weight: bold;")
        self._helpLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self._errorLabel.setStyleSheet(f"color: {err}; background: transparent;")


class _FormFieldEntry:
    def __init__(
        self,
        spec: FormFieldSpec,
        row: _FormFieldRow,
        control: QWidget,
        getter: Callable[[], Any],
        setter: Callable[[Any], None],
        readOnlySetter: Optional[Callable[[bool], None]] = None,
    ):
        self.spec = spec
        self.row = row
        self.control = control
        self.getter = getter
        self.setter = setter
        self.readOnlySetter = readOnlySetter
        self.value = spec.value
        self.default = spec.default
        self.defaultUnit: str = control.unit() if isinstance(control, UnitSpinBox) else ""
        self.visible = bool(spec.visible)
        self.enabled = bool(spec.enabled)
        self.readOnly = bool(spec.readOnly)
        self.required = bool(spec.required)
        self.error = ""


class FluentForm(QWidget):
    """Fluent form container supporting required fields, help text, inline errors,
    custom validators, first-error focus, dynamic field linking, and safe reset.
    """

    fieldChanged = Signal(str, object)
    valuesChanged = Signal(dict)
    validationChanged = Signal(bool, dict)
    fieldErrorChanged = Signal(str, str)
    formReset = Signal()

    def __init__(
        self,
        fields: Optional[Sequence[FormFieldSpec]] = None,
        *,
        validateOnChange: bool = False,
        revalidateInvalidOnChange: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._entries: Dict[str, _FormFieldEntry] = {}
        self._changeCallbacks: Dict[str, List[Callable[[Any, Dict[str, Any]], None]]] = {}
        self._validateOnChange = bool(validateOnChange)
        self._revalidateInvalidOnChange = bool(revalidateInvalidOnChange)
        self._syncing = False
        self._evaluatingLinks = False

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(designMetric("formFieldSpacing", self, 14))
        self._layout.addStretch(1)

        designTokens.subscribe(self, self._onTokensChanged)

        if fields:
            self.setFields(fields)

    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._layout.setSpacing(designMetric("formFieldSpacing", self, 14))
        for entry in self._entries.values():
            entry.row._applyStyle()

    # ------------------------------------------------------------------
    # Field construction
    # ------------------------------------------------------------------
    def setFields(self, fields: Sequence[FormFieldSpec]):
        self.clear()
        for spec in fields:
            self.addField(spec)
        self._evaluateLinks(clearErrorsOnHideOrDisable=True)

    def clear(self):
        for entry in list(self._entries.values()):
            entry.row.deleteLater()
        self._entries.clear()
        self._changeCallbacks.clear()

    def _coerceValue(self, spec: FormFieldSpec, value: Any) -> Any:
        if value is None:
            return None
        if spec.fieldType == FormFieldType.INT:
            if isinstance(value, bool):
                raise TypeError(f"Boolean is not valid for INT field {spec.key!r}")
            return int(value)
        if spec.fieldType in (FormFieldType.FLOAT, FormFieldType.UNIT_NUMBER):
            if isinstance(value, bool):
                raise TypeError(f"Boolean is not valid for numeric field {spec.key!r}")
            return float(value)
        if spec.fieldType == FormFieldType.BOOL:
            return bool(value)
        if spec.fieldType in (FormFieldType.TEXT, FormFieldType.MULTILINE, FormFieldType.PASSWORD, FormFieldType.PATH):
            return str(value)
        return value

    def _createControl(self, spec: FormFieldSpec):
        key = spec.key

        if spec.fieldType == FormFieldType.CUSTOM or spec.widget is not None:
            w = spec.widget
            if w is None:
                raise ValueError(f"CUSTOM field {key!r} requires widget")
            getter = spec.getter or ((lambda c=w: c.value()) if hasattr(w, "value") else (lambda: None))
            setter = spec.setter or ((lambda v, c=w: c.setValue(v)) if hasattr(w, "setValue") else (lambda _v: None))
            if spec.changedSignal is not None:
                spec.changedSignal.connect(lambda *_a, k=key: self._onControlChanged(k))
            else:
                for sig_name in ("valueChanged", "textChanged", "currentIndexChanged", "toggled"):
                    sig = getattr(w, sig_name, None)
                    if sig is not None and hasattr(sig, "connect"):
                        sig.connect(lambda *_a, k=key: self._onControlChanged(k))
                        break
            return w, getter, setter, None

        if spec.fieldType == FormFieldType.MULTILINE:
            w = PlainTextEdit(self)
            w.setPlaceholderText(spec.placeholder)
            w.setMinimumHeight(76)
            w.textChanged.connect(lambda k=key: self._onControlChanged(k))
            return (
                w,
                lambda c=w: str(c.toPlainText()),
                lambda v, c=w: c.setPlainText("" if v is None else str(v)),
                lambda ro, c=w: c.setReadOnly(ro),
            )

        if spec.fieldType == FormFieldType.PASSWORD:
            w = PasswordLineEdit(self)
            w.setPlaceholderText(spec.placeholder)
            w.textChanged.connect(lambda _v, k=key: self._onControlChanged(k))
            return (
                w,
                lambda c=w: str(c.text()),
                lambda v, c=w: c.setText("" if v is None else str(v)),
                lambda ro, c=w: c.setReadOnly(ro),
            )

        if spec.fieldType in (FormFieldType.INT, FormFieldType.FLOAT, FormFieldType.UNIT_NUMBER):
            is_int = spec.fieldType == FormFieldType.INT
            decimals = 0 if is_int else (spec.decimals if spec.decimals is not None else 2)
            minimum = spec.minimum if spec.minimum is not None else (-1e9 if not is_int else -2147483648)
            maximum = spec.maximum if spec.maximum is not None else (1e9 if not is_int else 2147483647)
            step = spec.step if spec.step is not None else (1 if is_int else 0.1)
            init_val = 0 if spec.value is None else spec.value
            if spec.fieldType == FormFieldType.UNIT_NUMBER or spec.unit or spec.units is not None:
                w = UnitSpinBox(
                    parent=self,
                    value=float(init_val),
                    unit=spec.unit,
                    units=spec.units,
                    minimum=float(minimum),
                    maximum=float(maximum),
                    step=float(step),
                    decimals=decimals,
                    clampOnOutOfRange=spec.clampOnOutOfRange,
                    convertOnUnitChange=spec.convertOnUnitChange,
                    placeholder=spec.placeholder,
                )
            else:
                w = NumberBox(
                    parent=self,
                    value=float(init_val),
                    minimum=float(minimum),
                    maximum=float(maximum),
                    step=float(step),
                    decimals=decimals,
                    clampOnOutOfRange=spec.clampOnOutOfRange,
                    placeholder=spec.placeholder,
                )
            w.valueChanged.connect(lambda _v, k=key: self._onControlChanged(k))
            w.validationErrorChanged.connect(lambda _e, k=key: self._onInputValidationError(k, _e))

            def _get_num(c=w, want_int=is_int):
                v = c.value()
                return int(round(v)) if want_int else float(v)

            def _set_num(v, c=w):
                if v is None:
                    return
                c.setValue(float(v), clamp=True)

            return w, _get_num, _set_num, (lambda ro, c=w: c.setReadOnly(ro))

        if spec.fieldType == FormFieldType.BOOL:
            w = SwitchButton(self)
            w.setOnText("开")
            w.setOffText("关")
            w.setChecked(bool(spec.value))
            w._updateText()
            w.checkedChanged.connect(lambda _v, k=key: self._onControlChanged(k))

            def _set_bool(v, c=w):
                c.setChecked(bool(v))
                c._updateText()

            return w, (lambda c=w: bool(c.isChecked())), _set_bool, (
                lambda ro, c=w: c.setEnabled((not ro) and self._entries[key].enabled)
            )

        if spec.fieldType == FormFieldType.ENUM:
            w = ComboBox(self)
            for typed_val, lbl in normalizeEnumOptions(spec.options):
                w.addItem(lbl, userData=typed_val)

            def _set_enum(v, c=w):
                if v is None:
                    c.setCurrentIndex(-1)
                    c.setText("")
                    return
                for i in range(c.count()):
                    if valuesEqual(c.itemData(i), v):
                        c.setCurrentIndex(i)
                        return

            def _get_enum(c=w):
                idx = c.currentIndex()
                return c.itemData(idx) if idx >= 0 else None

            _set_enum(spec.value)
            w.currentIndexChanged.connect(lambda _i, k=key: self._onControlChanged(k))
            return w, _get_enum, _set_enum, (
                lambda ro, c=w: c.setEnabled((not ro) and self._entries[key].enabled)
            )

        if spec.fieldType == FormFieldType.PATH:
            w = PathPicker(
                parent=self,
                mode=spec.pathMode,
                path="" if spec.value is None else str(spec.value),
                filter=spec.fileFilter,
                placeholder=spec.placeholder,
                mustExist=spec.mustExist,
            )
            w.pathChanged.connect(lambda _v, k=key: self._onControlChanged(k))
            w.validationErrorChanged.connect(lambda _e, k=key: self._onInputValidationError(k, _e))
            return (
                w,
                lambda c=w: str(c.path()),
                lambda v, c=w: c.setPath("" if v is None else str(v)),
                lambda ro, c=w: c.setReadOnly(ro),
            )

        # Default: TEXT
        w = LineEdit(self)
        w.setPlaceholderText(spec.placeholder)
        w.setClearButtonEnabled(True)
        w.textChanged.connect(lambda _v, k=key: self._onControlChanged(k))
        return (
            w,
            lambda c=w: str(c.text()),
            lambda v, c=w: c.setText("" if v is None else str(v)),
            lambda ro, c=w: c.setReadOnly(ro),
        )

    def addField(self, spec: FormFieldSpec) -> QWidget:
        if spec.key in self._entries:
            raise ValueError(f"Duplicate form field key: {spec.key!r}")

        control, getter, setter, ro_setter = self._createControl(spec)
        row = _FormFieldRow(spec, control, self)
        insert_idx = max(0, self._layout.count() - 1)
        self._layout.insertWidget(insert_idx, row)

        entry = _FormFieldEntry(spec, row, control, getter, setter, ro_setter)
        raw_val = self._coerceValue(spec, spec.value)
        raw_def = self._coerceValue(spec, spec.default)
        entry.value = raw_val
        entry.default = raw_def
        self._entries[spec.key] = entry

        self._syncing = True
        try:
            setter(entry.value)
            # Synchronize initial value/default with actual editor value
            # (e.g. clamped numeric bounds when default omitted, unselected required enum)
            actual = getter()
            if spec.fieldType in (FormFieldType.INT, FormFieldType.FLOAT, FormFieldType.UNIT_NUMBER):
                entry.value = actual
                if not valuesEqual(raw_val, actual) and valuesEqual(raw_val, raw_def):
                    entry.default = actual
                    entry.spec.default = actual
            elif spec.fieldType == FormFieldType.ENUM:
                entry.value = actual
                if raw_def is None:
                    entry.default = actual
                    entry.spec.default = actual
        finally:
            self._syncing = False

        if entry.readOnly and ro_setter is not None:
            ro_setter(True)
        control.setEnabled(
            entry.enabled and not (entry.readOnly and spec.fieldType in (FormFieldType.BOOL, FormFieldType.ENUM))
        )
        row.setVisible(entry.visible)
        self._evaluateLinks(clearErrorsOnHideOrDisable=True)
        return control

    def addCustomField(
        self,
        key: str,
        label: str,
        widget: QWidget,
        *,
        getter: Optional[Callable[[], Any]] = None,
        setter: Optional[Callable[[Any], None]] = None,
        changedSignal: Any = None,
        default: Any = None,
        value: Any = None,
        required: bool = False,
        helpText: str = "",
        validator: Optional[ValidatorFn] = None,
        visibleWhen: Optional[Callable[[Dict[str, Any]], bool]] = None,
        enabledWhen: Optional[Callable[[Dict[str, Any]], bool]] = None,
        requiredWhen: Optional[Callable[[Dict[str, Any]], bool]] = None,
    ) -> QWidget:
        spec = FormFieldSpec(
            key=key,
            label=label,
            fieldType=FormFieldType.CUSTOM,
            default=default,
            value=value,
            required=required,
            helpText=helpText,
            validator=validator,
            visibleWhen=visibleWhen,
            enabledWhen=enabledWhen,
            requiredWhen=requiredWhen,
            widget=widget,
            getter=getter,
            setter=setter,
            changedSignal=changedSignal,
        )
        return self.addField(spec)

    # ------------------------------------------------------------------
    # Accessors & linking
    # ------------------------------------------------------------------
    def fieldKeys(self) -> List[str]:
        return list(self._entries.keys())

    def fieldWidget(self, key: str) -> Optional[QWidget]:
        entry = self._entries.get(key)
        return entry.control if entry is not None else None

    def value(self, key: str, default: Any = None) -> Any:
        entry = self._entries.get(key)
        return entry.value if entry is not None else default

    def values(self, *, includeHidden: bool = True, includeDisabled: bool = True) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for k, e in self._entries.items():
            if not includeHidden and not e.visible:
                continue
            if not includeDisabled and not e.enabled:
                continue
            out[k] = e.value
        return out

    def _validateSettableValue(self, entry: _FormFieldEntry, value: Any) -> Tuple[bool, Any]:
        """Validate/coerce a programmatic value against type, enum options, finiteness, and bounds."""
        try:
            typed = self._coerceValue(entry.spec, value)
        except (TypeError, ValueError):
            return False, None

        if entry.spec.fieldType == FormFieldType.ENUM:
            cb = entry.control
            if isinstance(cb, ComboBox):
                matched = False
                for i in range(cb.count()):
                    if valuesEqual(cb.itemData(i), typed):
                        matched = True
                        break
                if not matched:
                    return False, None
        elif entry.spec.fieldType in (FormFieldType.INT, FormFieldType.FLOAT, FormFieldType.UNIT_NUMBER):
            if typed is None:
                return False, None
            if not math.isfinite(float(typed)):
                return False, None
            if isinstance(entry.control, NumberBox) and not entry.control.clampOnOutOfRange():
                if float(typed) < entry.control.minimum() or float(typed) > entry.control.maximum():
                    return False, None
        return True, typed

    def setValue(self, key: str, value: Any, *, emitSignal: bool = True) -> bool:
        entry = self._entries.get(key)
        if entry is None:
            return False
        ok, typed = self._validateSettableValue(entry, value)
        if not ok:
            return False
        old_val = entry.value
        self._syncing = True
        try:
            entry.setter(typed)
            # Keep stored value strictly synchronized with actual editor value (e.g. clamped bounds)
            entry.value = entry.getter()
        finally:
            self._syncing = False

        changed = not valuesEqual(old_val, entry.value)
        if changed:
            self._evaluateLinks(clearErrorsOnHideOrDisable=True)
            if self._validateOnChange or (self._revalidateInvalidOnChange and entry.error):
                self.validateField(key)
            if emitSignal:
                self._notifyCallbacks(key, entry.value)
                self.fieldChanged.emit(key, entry.value)
                self.valuesChanged.emit(self.values())
        return True

    def setValues(self, values: Mapping[str, Any], *, emitSignal: bool = True):
        changed_keys: List[str] = []
        self._syncing = True
        try:
            for k, v in values.items():
                entry = self._entries.get(k)
                if entry is None:
                    continue
                ok, typed = self._validateSettableValue(entry, v)
                if not ok:
                    continue
                old_val = entry.value
                entry.setter(typed)
                entry.value = entry.getter()
                if not valuesEqual(old_val, entry.value):
                    changed_keys.append(k)
        finally:
            self._syncing = False

        if changed_keys:
            self._evaluateLinks(clearErrorsOnHideOrDisable=True)
            for k in changed_keys:
                if self._validateOnChange or (self._revalidateInvalidOnChange and self._entries[k].error):
                    self.validateField(k)
                if emitSignal:
                    self._notifyCallbacks(k, self._entries[k].value)
                    self.fieldChanged.emit(k, self._entries[k].value)
            if emitSignal:
                self.valuesChanged.emit(self.values())

    def onFieldChanged(self, key: str, callback: Callable[[Any, Dict[str, Any]], None]):
        self._changeCallbacks.setdefault(key, []).append(callback)

    def _notifyCallbacks(self, key: str, value: Any):
        cbs = self._changeCallbacks.get(key)
        if not cbs:
            return
        vals = self.values()
        for cb in list(cbs):
            cb(value, vals)

    def setFieldVisible(self, key: str, visible: bool):
        entry = self._entries.get(key)
        if entry is None:
            return
        visible = bool(visible)
        entry.visible = visible
        entry.row.setVisible(visible)
        if not visible and entry.error:
            self.clearFieldError(key)

    def isFieldVisible(self, key: str) -> bool:
        entry = self._entries.get(key)
        return entry.visible if entry is not None else False

    def setFieldEnabled(self, key: str, enabled: bool):
        entry = self._entries.get(key)
        if entry is None:
            return
        enabled = bool(enabled)
        entry.enabled = enabled
        entry.control.setEnabled(
            enabled and not (entry.readOnly and entry.spec.fieldType in (FormFieldType.BOOL, FormFieldType.ENUM))
        )
        if not enabled and entry.error:
            self.clearFieldError(key)

    def isFieldEnabled(self, key: str) -> bool:
        entry = self._entries.get(key)
        return entry.enabled if entry is not None else False

    def setFieldRequired(self, key: str, required: bool):
        entry = self._entries.get(key)
        if entry is None:
            return
        entry.required = bool(required)
        entry.row.setRequired(entry.required)

    def isFieldRequired(self, key: str) -> bool:
        entry = self._entries.get(key)
        return entry.required if entry is not None else False

    def setFieldHelpText(self, key: str, text: str):
        entry = self._entries.get(key)
        if entry is not None:
            entry.row.setHelpText(text)

    def _evaluateLinks(self, *, clearErrorsOnHideOrDisable: bool = True):
        if self._evaluatingLinks:
            return
        self._evaluatingLinks = True
        try:
            vals = self.values()
            for key, entry in self._entries.items():
                spec = entry.spec
                if spec.visibleWhen is not None:
                    vis = bool(spec.visibleWhen(vals))
                    if vis != entry.visible:
                        entry.visible = vis
                        entry.row.setVisible(vis)
                        if not vis and clearErrorsOnHideOrDisable and entry.error:
                            self._applyFieldError(entry, "")
                if spec.enabledWhen is not None:
                    en = bool(spec.enabledWhen(vals))
                    if en != entry.enabled:
                        entry.enabled = en
                        entry.control.setEnabled(
                            en and not (entry.readOnly and spec.fieldType in (FormFieldType.BOOL, FormFieldType.ENUM))
                        )
                        if not en and clearErrorsOnHideOrDisable and entry.error:
                            self._applyFieldError(entry, "")
                if spec.requiredWhen is not None:
                    req = bool(spec.requiredWhen(vals))
                    if req != entry.required:
                        entry.required = req
                        entry.row.setRequired(req)
        finally:
            self._evaluatingLinks = False

    # ------------------------------------------------------------------
    # Validation & error handling
    # ------------------------------------------------------------------
    def _applyFieldError(self, entry: _FormFieldEntry, message: str):
        msg = "" if message is None else str(message).strip()
        changed = msg != entry.error
        entry.error = msg
        entry.row.setError(msg)
        if changed:
            self.fieldErrorChanged.emit(entry.spec.key, msg)

    def setFieldError(self, key: str, message: str):
        entry = self._entries.get(key)
        if entry is None:
            return
        self._applyFieldError(entry, message)

    def clearFieldError(self, key: str):
        entry = self._entries.get(key)
        if entry is None:
            return
        self._applyFieldError(entry, "")

    def clearErrors(self):
        for entry in self._entries.values():
            if entry.error:
                self._applyFieldError(entry, "")
        self.validationChanged.emit(True, {})

    def fieldError(self, key: str) -> str:
        entry = self._entries.get(key)
        return entry.error if entry is not None else ""

    def errors(self) -> Dict[str, str]:
        return {k: e.error for k, e in self._entries.items() if e.error}

    def validateField(self, key: str) -> Tuple[bool, str]:
        entry = self._entries.get(key)
        if entry is None:
            return True, ""

        # Disabled and hidden fields are skipped and cleared of stale errors
        if not entry.visible or not entry.enabled:
            self._applyFieldError(entry, "")
            return True, ""

        spec = entry.spec
        val = entry.value

        # Check embedded M3 input validation error (commit pending NumberBox text first)
        if isinstance(entry.control, NumberBox):
            formatted = _formatDecimal(entry.control.decimalValue(), entry.control.decimals())
            if entry.control.lineEdit().text() != formatted and entry.control.isEnabled() and not entry.control.isReadOnly():
                entry.control._commitText(emitEditingFinished=False)
                entry.value = entry.getter()
                val = entry.value
            err = entry.control.errorMessage()
            if err:
                self._applyFieldError(entry, err)
                return False, err
        elif isinstance(entry.control, PathPicker):
            if entry.required and isEmptyValue(val):
                msg = spec.requiredMessage or f"请选择{spec.label}"
                self._applyFieldError(entry, msg)
                return False, msg
            if not isEmptyValue(val):
                ok_p, err_p = entry.control.validate()
                if not ok_p:
                    self._applyFieldError(entry, err_p)
                    return False, err_p

        # Required check: explicitly treats 0, 0.0, and False as VALID non-empty values
        if entry.required and isEmptyValue(val):
            msg = spec.requiredMessage or f"{spec.label}为必填项"
            self._applyFieldError(entry, msg)
            return False, msg

        # Custom validators
        vals = self.values()
        fns: List[ValidatorFn] = []
        if spec.validator is not None:
            fns.append(spec.validator)
        if spec.validators:
            fns.extend(spec.validators)

        for fn in fns:
            try:
                ok, msg = _normalizeValidatorResult(_callValidator(fn, val, vals))
            except Exception as exc:
                ok, msg = False, str(exc) or "校验失败"
            if not ok:
                self._applyFieldError(entry, msg)
                return False, msg

        self._applyFieldError(entry, "")
        return True, ""

    def validate(self, *, focusFirstError: bool = True) -> bool:
        self._evaluateLinks(clearErrorsOnHideOrDisable=True)
        errs: Dict[str, str] = {}
        for key in self._entries.keys():
            ok, msg = self.validateField(key)
            if not ok:
                errs[key] = msg
        is_valid = len(errs) == 0
        self.validationChanged.emit(is_valid, dict(errs))
        if not is_valid and focusFirstError:
            self.focusFirstError()
        return is_valid

    def focusFirstError(self) -> Optional[str]:
        for key, entry in self._entries.items():
            if entry.error and entry.visible and entry.enabled:
                ensureWidgetVisibleInScrollArea(entry.row)
                target = findFocusableWidget(entry.control)
                if target is not None and isQtValid(target):
                    target.setFocus(Qt.OtherFocusReason)
                return key
        return None

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------
    def reset(self, *, clearErrors: bool = True):
        self._syncing = True
        try:
            for entry in self._entries.values():
                if isinstance(entry.control, UnitSpinBox) and entry.defaultUnit and entry.control.unit() != entry.defaultUnit:
                    entry.control.setUnit(entry.defaultUnit, convert=True)
                entry.value = entry.default
                entry.setter(entry.default)
                if isinstance(entry.control, (NumberBox, PathPicker)):
                    entry.control.clearError()
                if isinstance(entry.control, NumberBox):
                    entry.value = entry.getter()
        finally:
            self._syncing = False

        if clearErrors:
            for entry in self._entries.values():
                if entry.error:
                    self._applyFieldError(entry, "")
        self._evaluateLinks(clearErrorsOnHideOrDisable=True)
        self.validationChanged.emit(len(self.errors()) == 0, self.errors())
        self.valuesChanged.emit(self.values())
        self.formReset.emit()

    # ------------------------------------------------------------------
    # Internal slots
    # ------------------------------------------------------------------
    def _onControlChanged(self, key: str):
        if self._syncing or key not in self._entries:
            return
        entry = self._entries[key]
        new_val = entry.getter()
        if valuesEqual(entry.value, new_val):
            return
        entry.value = new_val
        self._evaluateLinks(clearErrorsOnHideOrDisable=True)
        if self._validateOnChange or (self._revalidateInvalidOnChange and entry.error):
            self.validateField(key)
        self._notifyCallbacks(key, entry.value)
        self.fieldChanged.emit(key, entry.value)
        self.valuesChanged.emit(self.values())

    def _onInputValidationError(self, key: str, message: str):
        if self._syncing or key not in self._entries:
            return
        entry = self._entries[key]
        if not entry.visible or not entry.enabled:
            self._applyFieldError(entry, "")
            return
        if message:
            self._applyFieldError(entry, message)
        elif entry.error:
            # Re-run full validation so clearing input error checks required/custom validators
            self.validateField(key)
