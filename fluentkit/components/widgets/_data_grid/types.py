# coding:utf-8
"""Roles, column specifications, and pure conversion/sorting helpers for FluentDataGrid."""
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from decimal import Decimal
from enum import Enum
import math
from typing import Any, Callable, Dict, Optional, Tuple, Union

from PySide6.QtCore import QDate, QDateTime, QTime, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemDelegate, QWidget

from ....common.design_tokens import SemanticColor, semanticColor
from ..status_badge import StatusLevel, _normalizeLevel


RawValueRole = Qt.UserRole + 100
SortValueRole = Qt.UserRole + 101
RowIdRole = Qt.UserRole + 102
StatusLevelRole = Qt.UserRole + 103
ColumnTypeRole = Qt.UserRole + 104
ColumnSpecRole = Qt.UserRole + 105


class DataColumnType(Enum):
    """Built-in column display/sort/edit types for FluentDataGrid."""

    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    STATUS = "status"
    BOOLEAN = "boolean"
    CUSTOM = "custom"


@dataclass
class DataColumn:
    """Column specification for FluentDataGridModel and FluentDataGrid."""

    key: str
    title: str = ""
    columnType: DataColumnType = DataColumnType.TEXT
    width: Optional[int] = None
    minWidth: int = 60
    sortable: bool = True
    filterable: bool = True
    editable: bool = False
    visible: bool = True
    alignment: Optional[Qt.AlignmentFlag] = None
    decimals: Optional[int] = None
    unit: str = ""
    dateFormat: str = "%Y-%m-%d %H:%M"
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    step: float = 1.0
    formatter: Optional[Callable[[Any, dict], str]] = None
    parser: Optional[Callable[[Any, dict], Any]] = None
    validator: Optional[Callable[[Any, dict], Any]] = None
    sortKey: Optional[Callable[[dict], Any]] = None
    statusMap: Dict[Any, str] = field(default_factory=dict)
    statusLevelMap: Dict[Any, Union[StatusLevel, str]] = field(default_factory=dict)
    delegate: Optional[QAbstractItemDelegate] = None
    tooltip: Optional[Callable[[Any, dict], str]] = None
    headerTooltip: str = ""
    stretch: bool = False

    def __post_init__(self):
        if not self.title:
            self.title = self.key
        if not isinstance(self.columnType, DataColumnType):
            self.columnType = DataColumnType(str(self.columnType).lower())
        if self.alignment is None:
            if self.columnType == DataColumnType.NUMBER:
                self.alignment = Qt.AlignRight | Qt.AlignVCenter
            elif self.columnType in (DataColumnType.STATUS, DataColumnType.BOOLEAN):
                self.alignment = Qt.AlignCenter
            else:
                self.alignment = Qt.AlignLeft | Qt.AlignVCenter


def _normalizeValidationResult(result: Any) -> Tuple[bool, str]:
    if result is None or result is True:
        return True, ""
    if result is False:
        return False, "校验未通过"
    if isinstance(result, str):
        msg = result.strip()
        return (len(msg) == 0), msg
    if isinstance(result, tuple) and len(result) == 2:
        ok, msg = result
        return bool(ok), "" if ok else str(msg or "校验未通过")
    return True, ""


def _formatDateValue(value: Any, fmt: str) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, QDateTime):
        return value.toPython().strftime(fmt) if value.isValid() else ""
    if isinstance(value, QDate):
        py_d = value.toPython()
        return py_d.strftime("%Y-%m-%d" if "%H" in fmt else fmt) if value.isValid() else ""
    if isinstance(value, datetime):
        return value.strftime(fmt)
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d" if "%H" in fmt else fmt)
    if isinstance(value, time):
        return value.strftime("%H:%M:%S")
    return str(value)


def _parseDateValue(raw: Any, original: Any, fmt: str) -> Tuple[bool, Any, str]:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return True, None, ""
    if isinstance(raw, (datetime, date, QDateTime, QDate)):
        return True, raw, ""
    text = str(raw).strip()
    candidates = [fmt, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y/%m/%d"]
    parsed_dt: Optional[datetime] = None
    try:
        parsed_dt = datetime.fromisoformat(text)
    except Exception:
        for cand in candidates:
            if not cand:
                continue
            try:
                parsed_dt = datetime.strptime(text, cand)
                break
            except ValueError:
                continue
    if parsed_dt is None:
        return False, None, f"日期格式无效（示例：{datetime(2026, 1, 15, 10, 30).strftime(fmt)}）"

    if isinstance(original, QDateTime):
        return True, QDateTime(parsed_dt), ""
    if isinstance(original, QDate):
        return True, QDate(parsed_dt.year, parsed_dt.month, parsed_dt.day), ""
    if type(original) is date:
        return True, parsed_dt.date(), ""
    if type(original) is datetime:
        return True, parsed_dt, ""
    return True, parsed_dt.date() if "%H" not in fmt and parsed_dt.hour == 0 and parsed_dt.minute == 0 else parsed_dt, ""


def _toSortableValue(value: Any) -> Tuple[bool, Any]:
    """Return (is_missing, normalized_comparable_value)."""
    if value is None:
        return True, None
    if isinstance(value, float) and math.isnan(value):
        return True, None
    if isinstance(value, Decimal) and value.is_nan():
        return True, None
    if isinstance(value, bool):
        return False, (0 if value is False else 1)
    if isinstance(value, (int, float, Decimal)):
        try:
            return False, (Decimal(str(value)) if not isinstance(value, Decimal) else value)
        except Exception:
            return False, float(value)
    if isinstance(value, QDateTime):
        if not value.isValid():
            return True, None
        py_dt = value.toPython()
        if isinstance(py_dt, datetime):
            if py_dt.tzinfo is not None:
                py_dt = py_dt.astimezone(timezone.utc)
            return False, (
                py_dt.toordinal() * 86_400_000_000
                + (py_dt.hour * 3600 + py_dt.minute * 60 + py_dt.second) * 1_000_000
                + py_dt.microsecond
            )
        return False, value.toMSecsSinceEpoch() * 1000
    if isinstance(value, datetime):
        dt = value
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return False, (
            dt.toordinal() * 86_400_000_000
            + (dt.hour * 3600 + dt.minute * 60 + dt.second) * 1_000_000
            + dt.microsecond
        )
    if isinstance(value, QDate):
        if not value.isValid():
            return True, None
        return False, date(value.year(), value.month(), value.day()).toordinal() * 86_400_000_000
    if isinstance(value, date):
        return False, value.toordinal() * 86_400_000_000
    if isinstance(value, QTime):
        if not value.isValid():
            return True, None
        return False, (value.msecsSinceStartOfDay())
    if isinstance(value, time):
        return False, ((value.hour * 3600 + value.minute * 60 + value.second) * 1000 + value.microsecond // 1000)
    if isinstance(value, Enum):
        return False, _toSortableValue(value.value)[1] if isinstance(value.value, (int, float, str)) else value.name.lower()
    if isinstance(value, tuple):
        return False, tuple(_toSortableValue(v) for v in value)
    if isinstance(value, str):
        return False, value.lower()
    return False, value


def _compareSortable(a: Any, b: Any, descending: bool) -> bool:
    """Return True if a < b under typed semantics while keeping None/NaN last."""
    miss_a, va = _toSortableValue(a)
    miss_b, vb = _toSortableValue(b)
    if miss_a and miss_b:
        return False
    if miss_a:
        # In descending mode Qt flips lessThan, so returning True keeps None at the end.
        return descending
    if miss_b:
        return not descending

    # Tuple comparison (e.g., custom sortKey returning (dir_priority, lower_name))
    if isinstance(va, tuple) and isinstance(vb, tuple):
        for ea, eb in zip(va, vb):
            # Each element is (miss, val)
            if ea == eb:
                continue
            return _compareSortable(None if ea[0] else ea[1], None if eb[0] else eb[1], descending)
        return len(va) < len(vb)

    try:
        return bool(va < vb)
    except TypeError:
        return str(va).lower() < str(vb).lower()


def _resolveStatusAppearance(
    value: Any,
    spec: Optional[DataColumn],
    widget: Optional[QWidget] = None,
) -> Tuple[str, StatusLevel, QColor, QColor]:
    """Return (label, level, fgColor, bgColor) for a status value."""
    label = str(value) if value is not None else ""
    level = StatusLevel.NEUTRAL
    if spec is not None:
        if value in spec.statusMap:
            label = str(spec.statusMap[value])
        elif str(value) in spec.statusMap:
            label = str(spec.statusMap[str(value)])
        if value in spec.statusLevelMap:
            level = _normalizeLevel(spec.statusLevelMap[value])
        elif str(value) in spec.statusLevelMap:
            level = _normalizeLevel(spec.statusLevelMap[str(value)])
        else:
            raw_key = value.value if isinstance(value, Enum) else value
            if raw_key in spec.statusLevelMap:
                level = _normalizeLevel(spec.statusLevelMap[raw_key])

    if level == StatusLevel.SUCCESS:
        fg = semanticColor(SemanticColor.SUCCESS, widget=widget)
        bg = semanticColor(SemanticColor.SUCCESS_BG, widget=widget)
    elif level == StatusLevel.WARNING:
        fg = semanticColor(SemanticColor.WARNING, widget=widget)
        bg = semanticColor(SemanticColor.WARNING_BG, widget=widget)
    elif level == StatusLevel.ERROR:
        fg = semanticColor(SemanticColor.ERROR, widget=widget)
        bg = semanticColor(SemanticColor.ERROR_BG, widget=widget)
    elif level == StatusLevel.INFO:
        fg = semanticColor(SemanticColor.INFO, widget=widget)
        bg = semanticColor(SemanticColor.INFO_BG, widget=widget)
    else:
        fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=widget)
        bg = semanticColor(SemanticColor.BG_ALT, widget=widget)
    return label, level, fg, bg
