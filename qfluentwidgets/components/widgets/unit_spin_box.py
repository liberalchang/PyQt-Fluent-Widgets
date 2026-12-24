# coding:utf-8
"""UnitSpinBox numeric input with non-editable unit suffix and optional unit switching/conversion."""
from decimal import Decimal
from typing import Dict, List, Mapping, Optional, Sequence, Tuple, Union

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QLabel, QSizePolicy, QWidget

from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    semanticColor,
)
from ...common.font import getFont
from ._m3_utils import isQtValid
from .number_box import NumberBox, _parseFiniteDecimal


UnitSpec = Union[str, Tuple[str, float]]


class UnitSpinBox(NumberBox):
    """Numeric input displaying a non-editable unit label or selectable unit switcher.

    When conversion factors are provided (`units=[("mm", 0.001), ("m", 1.0)]` or a dict),
    switching units converts value, minimum, maximum, and step using Decimal arithmetic.
    """

    unitChanged = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        value: float = 0.0,
        unit: str = "",
        units: Optional[Union[Sequence[UnitSpec], Mapping[str, float]]] = None,
        minimum: float = 0.0,
        maximum: float = 100.0,
        step: float = 1.0,
        decimals: int = 2,
        clampOnOutOfRange: bool = True,
        convertOnUnitChange: bool = True,
        placeholder: str = "",
        buttonsVisible: bool = True,
    ):
        self._unitNames: List[str] = []
        self._unitFactors: Dict[str, Optional[Decimal]] = {}
        self._currentUnit = ""
        self._convertOnUnitChange = bool(convertOnUnitChange)
        self._baseAccessibleName = "数值"

        self._unitLabel: Optional[QLabel] = None
        self._unitCombo: Optional[QComboBox] = None

        super().__init__(
            parent=parent,
            value=value,
            minimum=minimum,
            maximum=maximum,
            step=step,
            decimals=decimals,
            clampOnOutOfRange=clampOnOutOfRange,
            placeholder=placeholder,
            buttonsVisible=buttonsVisible,
        )

        self._unitLabel = QLabel(self.inputFrame())
        self._unitLabel.setAlignment(Qt.AlignCenter)
        self._unitLabel.setFocusPolicy(Qt.NoFocus)
        self._unitLabel.setTextInteractionFlags(Qt.NoTextInteraction)
        self._unitLabel.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        self._unitLabel.hide()

        self._unitCombo = QComboBox(self.inputFrame())
        self._unitCombo.setEditable(False)
        self._unitCombo.setFocusPolicy(Qt.StrongFocus)
        self._unitCombo.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        self._unitCombo.currentTextChanged.connect(self._onComboUnitChanged)
        self._unitCombo.hide()

        self.suffixLayout().addWidget(self._unitLabel, 0, Qt.AlignVCenter)
        self.suffixLayout().addWidget(self._unitCombo, 0, Qt.AlignVCenter)

        if units is not None:
            self.setUnits(units, current=unit or None)
        elif unit:
            self.setUnits([unit], current=unit)

        self._applyUnitMetrics()
        self._applyUnitColors()
        self._updateAccessibleName()

    # ------------------------------------------------------------------
    # Unit API
    # ------------------------------------------------------------------
    def unit(self) -> str:
        return self._currentUnit

    def units(self) -> List[str]:
        return list(self._unitNames)

    def unitFactors(self) -> Dict[str, Optional[float]]:
        return {k: (float(v) if v is not None else None) for k, v in self._unitFactors.items()}

    def convertOnUnitChange(self) -> bool:
        return self._convertOnUnitChange

    def setConvertOnUnitChange(self, enabled: bool):
        self._convertOnUnitChange = bool(enabled)

    def setUnits(
        self,
        units: Union[Sequence[UnitSpec], Mapping[str, float]],
        current: Optional[str] = None,
    ):
        """Configure available units (single static label or selectable dropdown)."""
        names: List[str] = []
        factors: Dict[str, Optional[Decimal]] = {}

        if isinstance(units, Mapping):
            for name, factor in units.items():
                n = str(name)
                if n not in factors:
                    names.append(n)
                f = _parseFiniteDecimal(factor) if factor is not None else None
                if f is not None and f <= 0:
                    raise ValueError(f"Unit factor for {n!r} must be positive, got {factor}")
                factors[n] = f
        else:
            for item in units:
                if isinstance(item, tuple) and len(item) == 2:
                    n = str(item[0])
                    f = _parseFiniteDecimal(item[1]) if item[1] is not None else None
                    if f is not None and f <= 0:
                        raise ValueError(f"Unit factor for {n!r} must be positive, got {item[1]}")
                else:
                    n = str(item)
                    f = None
                if n not in factors:
                    names.append(n)
                factors[n] = f

        self._unitNames = names
        self._unitFactors = factors

        if current is not None and current in self._unitFactors:
            self._currentUnit = current
        elif self._currentUnit not in self._unitFactors:
            self._currentUnit = names[0] if names else ""

        self._rebuildUnitWidget()
        self._updateAccessibleName()

    def setUnit(self, unit: str, *, convert: Optional[bool] = None):
        """Switch active unit; optionally convert value/bounds/step if factors exist."""
        unit = "" if unit is None else str(unit)
        if not self._unitNames:
            # Allow simple label update when no unit list was configured
            changed = unit != self._currentUnit
            self._currentUnit = unit
            self._unitNames = [unit] if unit else []
            self._unitFactors = {unit: None} if unit else {}
            self._rebuildUnitWidget()
            self._updateAccessibleName()
            if changed:
                self.unitChanged.emit(unit)
            return

        if unit not in self._unitFactors:
            raise ValueError(f"Unknown unit {unit!r}; expected one of {self._unitNames}")
        if unit == self._currentUnit:
            return

        old_unit = self._currentUnit
        do_convert = self._convertOnUnitChange if convert is None else bool(convert)
        old_factor = self._unitFactors.get(old_unit)
        new_factor = self._unitFactors.get(unit)

        self._currentUnit = unit
        if self._unitCombo is not None and isQtValid(self._unitCombo):
            self._unitCombo.blockSignals(True)
            self._unitCombo.setCurrentText(unit)
            self._unitCombo.blockSignals(False)
        if self._unitLabel is not None and isQtValid(self._unitLabel):
            self._unitLabel.setText(unit)

        if do_convert and old_factor is not None and new_factor is not None:
            ratio = old_factor / new_factor
            new_min = self._minimum * ratio
            new_max = self._maximum * ratio
            new_step = max(Decimal("0.0000001"), abs(self._step * ratio))
            new_val = self._value * ratio
            self._minimum = new_min
            self._maximum = new_max
            self._step = new_step
            self.setValue(new_val, clamp=True)

        self._updateAccessibleName()
        self.unitChanged.emit(unit)

    def baseValue(self) -> float:
        """Return value expressed in base unit (value * factor), or raw value if no factor."""
        factor = self._unitFactors.get(self._currentUnit)
        if factor is None:
            return self.value()
        return float(self.decimalValue() * factor)

    # ------------------------------------------------------------------
    # Internal widget sync
    # ------------------------------------------------------------------
    def _rebuildUnitWidget(self):
        if self._unitLabel is None or self._unitCombo is None:
            return
        if not self._unitNames:
            self._unitLabel.hide()
            self._unitCombo.hide()
        elif len(self._unitNames) == 1:
            self._unitCombo.hide()
            self._unitLabel.setText(self._currentUnit)
            self._unitLabel.show()
        else:
            self._unitLabel.hide()
            self._unitCombo.blockSignals(True)
            self._unitCombo.clear()
            self._unitCombo.addItems(self._unitNames)
            self._unitCombo.setCurrentText(self._currentUnit)
            self._unitCombo.blockSignals(False)
            self._unitCombo.show()
        self._syncUnitEnabled()
        self._applyUnitMetrics()

    def _onComboUnitChanged(self, text: str):
        if not text or text == self._currentUnit:
            return
        self.setUnit(text)

    def _syncUnitEnabled(self):
        if self._unitCombo is not None and isQtValid(self._unitCombo):
            self._unitCombo.setEnabled(self.isEnabled() and not self.isReadOnly())
        if self._unitLabel is not None and isQtValid(self._unitLabel):
            self._unitLabel.setEnabled(self.isEnabled())

    def setReadOnly(self, readOnly: bool):
        super().setReadOnly(readOnly)
        self._syncUnitEnabled()

    def setAccessibleName(self, name: str):
        self._baseAccessibleName = name if name else "数值"
        self._updateAccessibleName()

    def _updateAccessibleName(self):
        base = getattr(self, "_baseAccessibleName", "数值")
        full = f"{base} ({self._currentUnit})" if self._currentUnit else base
        QWidget.setAccessibleName(self, full)
        if hasattr(self, "_lineEdit") and isQtValid(self._lineEdit):
            self._lineEdit.setAccessibleName(full)
        if hasattr(self, "_unitCombo") and self._unitCombo is not None and isQtValid(self._unitCombo):
            self._unitCombo.setAccessibleName(f"{base} 单位")

    # ------------------------------------------------------------------
    # Design tokens sync
    # ------------------------------------------------------------------
    def _onTokensChanged(self):
        super()._onTokensChanged()
        if not isQtValid(self):
            return
        self._applyUnitMetrics()
        self._applyUnitColors()

    def _applyUnitMetrics(self):
        if self._unitLabel is None or self._unitCombo is None:
            return
        font_size = int(designMetric("inputFontSize", self, 13))
        min_w = int(designMetric("unitMinWidth", self, 32))
        h = max(18, int(designMetric("controlHeight", self, 32)) - 6)
        self._unitLabel.setFont(getFont(font_size))
        self._unitLabel.setMinimumWidth(min_w)
        self._unitCombo.setFont(getFont(max(11, font_size - 1)))
        self._unitCombo.setFixedHeight(h)
        self._unitCombo.setMinimumWidth(min_w + 18)

    def _applyUnitColors(self):
        if self._unitLabel is None or self._unitCombo is None:
            return
        enabled = self.isEnabled()
        fg = semanticColor(
            SemanticColor.TEXT_SECONDARY if enabled else SemanticColor.TEXT_DISABLED,
            widget=self,
        )
        border = semanticColor(
            SemanticColor.BORDER_SUBTLE if enabled else SemanticColor.BORDER_DISABLED,
            widget=self,
        )
        bg_hover = semanticColor(SemanticColor.BG_HOVER, widget=self)
        bg_surface = semanticColor(SemanticColor.BG_SURFACE, widget=self)
        text_primary = semanticColor(
            SemanticColor.TEXT_PRIMARY if enabled else SemanticColor.TEXT_DISABLED,
            widget=self,
        )

        pal = self._unitLabel.palette()
        pal.setColor(self._unitLabel.foregroundRole(), fg)
        self._unitLabel.setPalette(pal)

        self._unitCombo.setStyleSheet(
            f"QComboBox {{ color: {colorToQss(text_primary)}; background: transparent; "
            f"border: none; border-left: 1px solid {colorToQss(border)}; padding: 0 6px; }}"
            f"QComboBox:hover {{ background: {colorToQss(bg_hover)}; }}"
            f"QComboBox QAbstractItemView {{ background: {colorToQss(bg_surface)}; "
            f"color: {colorToQss(text_primary)}; border: 1px solid {colorToQss(border)}; }}"
        )

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == event.Type.EnabledChange and getattr(self, "_unitCombo", None) is not None:
            self._syncUnitEnabled()
            self._applyUnitColors()
