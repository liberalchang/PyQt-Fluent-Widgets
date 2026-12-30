# coding:utf-8
"""Shared internal helpers for M4 data and form widgets."""
from decimal import Decimal
from enum import Enum
import math
from typing import Any, List, Mapping, Optional, Sequence, Tuple, Union

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea, QWidget

from ._m3_utils import isQtValid


def valuesEqual(a: Any, b: Any) -> bool:
    """Strict equality preserving bool vs int distinction and NaN safety."""
    if type(a) is bool or type(b) is bool:
        return (type(a) is bool and type(b) is bool) and (a is b)
    if isinstance(a, Enum) or isinstance(b, Enum):
        return type(a) is type(b) and a == b
    if isinstance(a, float) and math.isnan(a):
        return isinstance(b, float) and math.isnan(b)
    if isinstance(b, float) and math.isnan(b):
        return False
    if isinstance(a, Decimal) and a.is_nan():
        return isinstance(b, Decimal) and b.is_nan()
    if isinstance(b, Decimal) and b.is_nan():
        return False
    if isinstance(a, (int, float, Decimal)) and isinstance(b, (int, float, Decimal)):
        return type(a) is type(b) and a == b
    return a == b


def isEmptyValue(value: Any, *, stripStrings: bool = True) -> bool:
    """Return True if value is considered empty for required checks.

    0, 0.0, Decimal(0), and False are explicitly NOT empty.
    """
    if value is None:
        return True
    if isinstance(value, bool):
        return False
    if isinstance(value, float):
        return math.isnan(value)
    if isinstance(value, Decimal):
        return value.is_nan()
    if isinstance(value, (int, complex)):
        return False
    if isinstance(value, str):
        return len(value.strip()) == 0 if stripStrings else len(value) == 0
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) == 0
    return False


def normalizeEnumOptions(
    options: Union[None, type, Sequence[Any], Mapping[Any, str]],
) -> List[Tuple[Any, str]]:
    """Normalize enum options into a list of (typed_value, display_label) tuples."""
    if options is None:
        return []
    if isinstance(options, type) and issubclass(options, Enum):
        return [(member, str(member.name)) for member in options]
    if isinstance(options, Mapping):
        return [(k, str(v)) for k, v in options.items()]
    result: List[Tuple[Any, str]] = []
    for item in options:
        if isinstance(item, tuple) and len(item) == 2:
            val, label = item
            result.append((val, str(label)))
        elif isinstance(item, Enum):
            result.append((item, str(item.name)))
        else:
            result.append((item, str(item)))
    return result


def findFocusableWidget(widget: Optional[QWidget]) -> Optional[QWidget]:
    """Find the most appropriate focusable control inside a composite widget."""
    if widget is None or not isQtValid(widget):
        return None
    # Prefer internal lineEdit() on NumberBox / UnitSpinBox / PathPicker
    if hasattr(widget, "lineEdit") and callable(widget.lineEdit):
        le = widget.lineEdit()
        if isinstance(le, QWidget) and isQtValid(le) and le.isEnabled():
            if le.focusPolicy() != Qt.NoFocus:
                return le
    # Prefer focusProxy if explicitly set
    proxy = widget.focusProxy()
    if proxy is not None and isQtValid(proxy) and proxy.isEnabled():
        if proxy.focusPolicy() != Qt.NoFocus:
            return proxy
    if widget.focusPolicy() != Qt.NoFocus and widget.isEnabled():
        return widget
    for child in widget.findChildren(QWidget):
        if isQtValid(child) and child.isEnabled() and child.isVisibleTo(widget):
            if child.focusPolicy() != Qt.NoFocus:
                return child
    return widget


def ensureWidgetVisibleInScrollArea(widget: Optional[QWidget]):
    """Scroll any enclosing QScrollArea so widget is visible."""
    if widget is None or not isQtValid(widget):
        return
    cur = widget.parentWidget()
    while cur is not None and isQtValid(cur):
        if isinstance(cur, QScrollArea):
            cur.ensureWidgetVisible(widget, 16, 24)
        cur = cur.parentWidget()


def coerceNumericValue(raw: Any, targetType: type) -> Tuple[bool, Any, str]:
    """Parse raw text or numeric input into targetType (int, float, or Decimal)."""
    if targetType is bool:
        if isinstance(raw, bool):
            return True, raw, ""
        text = str(raw).strip().lower()
        if text in ("true", "1", "yes", "是", "开"):
            return True, True, ""
        if text in ("false", "0", "no", "否", "关"):
            return True, False, ""
        return False, None, "请输入有效的布尔值"

    if raw is None or isinstance(raw, bool):
        return False, None, "请输入有效数字"
    try:
        if isinstance(raw, str):
            text = raw.strip()
            if not text:
                return False, None, "请输入有效数字"
            dec = Decimal(text)
        else:
            dec = raw if isinstance(raw, Decimal) else Decimal(str(raw))
        if not dec.is_finite():
            return False, None, "请输入有限数字"
    except Exception:
        return False, None, "请输入有效数字"

    if targetType is int:
        if dec != dec.to_integral_value():
            return False, None, "请输入整数"
        return True, int(dec), ""
    if targetType is Decimal:
        if not dec.is_finite():
            return False, None, "请输入有限数字"
        return True, dec, ""
    try:
        fval = float(dec)
    except (OverflowError, ValueError, TypeError):
        return False, None, "数值超出可表示范围"
    if not math.isfinite(fval):
        return False, None, "数值超出可表示范围"
    return True, fval, ""
