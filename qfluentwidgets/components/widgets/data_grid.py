# coding:utf-8
"""FluentDataGrid: Qt model/proxy-backed data grid with typed sorting, filtering,
column configuration, batch selection, inline editing, delegates, and M3 states.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
import math
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple, Union

from PySide6.QtCore import (
    QAbstractItemModel,
    QAbstractTableModel,
    QDate,
    QDateTime,
    QEvent,
    QItemSelection,
    QItemSelectionModel,
    QModelIndex,
    QObject,
    QPoint,
    QRect,
    QRectF,
    QSize,
    QSortFilterProxyModel,
    QTime,
    Qt,
    Signal,
)
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QIcon, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QStackedWidget,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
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
from ...common.icon import FluentIcon as FIF
from .button import PushButton, ToolButton, TransparentToolButton
from .check_box import CheckBoxIcon
from .line_edit import LineEdit, SearchLineEdit
from .menu import CheckableMenu, RoundMenu
from .number_box import NumberBox
from .state_view import EmptyState, StateView, ViewState
from .status_badge import StatusLevel, _normalizeLevel
from .table_view import SortableHeaderView, TableItemDelegate, TableView
from ._m3_utils import isQtValid
from ._m4_utils import coerceNumericValue, valuesEqual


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
                from datetime import timezone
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
            from datetime import timezone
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


class FluentDataGridModel(QAbstractTableModel):
    """Source model storing typed records with stable row IDs and check state."""

    cellEdited = Signal(object, str, object, object)  # row_id, column_key, old_value, new_value
    editRejected = Signal(object, str, str)  # row_id, column_key, error_message
    checkedChanged = Signal(list)  # list of checked row IDs in source order

    def __init__(
        self,
        columns: Optional[Sequence[DataColumn]] = None,
        records: Optional[Sequence[dict]] = None,
        *,
        checkable: bool = True,
        idField: Optional[str] = None,
        editable: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._columns: List[DataColumn] = list(columns) if columns else []
        self._checkable = bool(checkable)
        self._idField = idField
        self._editable = bool(editable)
        self._records: List[dict] = []
        self._rowIds: List[Any] = []
        self._idToRow: Dict[Any, int] = {}
        self._checkedIds: Set[Any] = set()
        self._nextAutoId = 1

        if records is not None:
            self.setRecords(records, idField=idField)

    # ------------------------------------------------------------------
    # Column / configuration helpers
    # ------------------------------------------------------------------
    def isCheckable(self) -> bool:
        return self._checkable

    def setCheckable(self, checkable: bool):
        checkable = bool(checkable)
        if checkable == self._checkable:
            return
        self.beginResetModel()
        self._checkable = checkable
        if not checkable:
            self._checkedIds.clear()
        self.endResetModel()
        if not checkable:
            self.checkedChanged.emit([])

    def columnOffset(self) -> int:
        return 1 if self._checkable else 0

    def isCheckColumn(self, modelColumn: int) -> bool:
        return self._checkable and modelColumn == 0

    def columns(self) -> List[DataColumn]:
        return list(self._columns)

    def setColumns(self, columns: Sequence[DataColumn]):
        self.beginResetModel()
        self._columns = list(columns)
        self.endResetModel()

    def columnSpecForModelColumn(self, modelColumn: int) -> Optional[DataColumn]:
        idx = modelColumn - self.columnOffset()
        if 0 <= idx < len(self._columns):
            return self._columns[idx]
        return None

    def modelColumnForKey(self, key: str) -> int:
        for i, col in enumerate(self._columns):
            if col.key == key:
                return i + self.columnOffset()
        return -1

    def isEditable(self) -> bool:
        return self._editable

    def setEditable(self, editable: bool):
        self._editable = bool(editable)

    def idField(self) -> Optional[str]:
        return self._idField

    # ------------------------------------------------------------------
    # Record / identity management
    # ------------------------------------------------------------------
    def _allocateId(self, record: dict, idField: Optional[str], existing: Set[Any]) -> Any:
        if idField and idField in record and record[idField] is not None:
            rid = record[idField]
            if rid in existing:
                raise ValueError(f"Duplicate row id {rid!r} for idField={idField!r}")
            return rid
        while self._nextAutoId in existing:
            self._nextAutoId += 1
        rid = self._nextAutoId
        self._nextAutoId += 1
        return rid

    def _rebuildIndex(self):
        self._idToRow = {rid: i for i, rid in enumerate(self._rowIds)}

    def setRecords(self, records: Sequence[dict], idField: Optional[str] = None):
        eff_id_field = idField if idField is not None else self._idField

        new_records: List[dict] = []
        new_ids: List[Any] = []
        seen: Set[Any] = set()
        next_auto_id = self._nextAutoId
        for rec in records:
            copied = dict(rec)
            if eff_id_field and eff_id_field in copied and copied[eff_id_field] is not None:
                rid = copied[eff_id_field]
                if rid in seen:
                    raise ValueError(f"Duplicate row id {rid!r} for idField={eff_id_field!r}")
            else:
                while next_auto_id in seen:
                    next_auto_id += 1
                rid = next_auto_id
                next_auto_id += 1
            seen.add(rid)
            new_records.append(copied)
            new_ids.append(rid)

        self.beginResetModel()
        self._idField = eff_id_field
        self._nextAutoId = next_auto_id
        self._records = new_records
        self._rowIds = new_ids
        self._rebuildIndex()
        prev_checked = set(self._checkedIds)
        self._checkedIds &= seen
        self.endResetModel()

        if self._checkedIds != prev_checked:
            self.checkedChanged.emit(self.checkedRowIds())

    def records(self) -> List[dict]:
        return [dict(r) for r in self._records]

    def recordAt(self, sourceRow: int) -> Optional[dict]:
        if 0 <= sourceRow < len(self._records):
            return dict(self._records[sourceRow])
        return None

    def recordById(self, rowId: Any) -> Optional[dict]:
        row = self._idToRow.get(rowId)
        if row is None:
            return None
        return dict(self._records[row])

    def rowIdAt(self, sourceRow: int) -> Any:
        if 0 <= sourceRow < len(self._rowIds):
            return self._rowIds[sourceRow]
        return None

    def rowIndexById(self, rowId: Any) -> int:
        return self._idToRow.get(rowId, -1)

    def appendRecord(self, record: dict) -> Any:
        return self.insertRecord(len(self._records), record)

    def insertRecord(self, sourceRow: int, record: dict) -> Any:
        sourceRow = max(0, min(int(sourceRow), len(self._records)))
        copied = dict(record)
        rid = self._allocateId(copied, self._idField, set(self._idToRow.keys()))
        self.beginInsertRows(QModelIndex(), sourceRow, sourceRow)
        self._records.insert(sourceRow, copied)
        self._rowIds.insert(sourceRow, rid)
        self._rebuildIndex()
        self.endInsertRows()
        return rid

    def updateRecord(self, rowId: Any, values: Mapping[str, Any], *, validate: bool = True) -> Tuple[bool, str]:
        row = self._idToRow.get(rowId)
        if row is None:
            return False, f"未找到行标识: {rowId!r}"
        rec = self._records[row]
        col_map = {c.key: (i + self.columnOffset(), c) for i, c in enumerate(self._columns)}

        # Row identity field is strictly immutable (applies even when validate=False)
        if self._idField and self._idField in values:
            if not valuesEqual(values[self._idField], rec.get(self._idField)):
                err = f"行标识字段 {self._idField!r} 不可修改"
                self.editRejected.emit(rowId, self._idField, err)
                return False, err

        # Validate all fields before mutating so partial corruption never occurs
        pending: List[Tuple[str, Any, Any, int]] = []
        for key, raw_val in values.items():
            if self._idField and key == self._idField:
                continue
            if key not in col_map:
                pending.append((key, rec.get(key), raw_val, -1))
                continue
            mcol, spec = col_map[key]
            ok, coerced, err = self._coerceAndValidate(spec, raw_val, rec) if validate else (True, raw_val, "")
            if not ok:
                self.editRejected.emit(rowId, key, err)
                return False, err
            pending.append((key, rec.get(key), coerced, mcol))

        changed_cols: List[int] = []
        events: List[Tuple[str, Any, Any]] = []
        for key, old_val, new_val, mcol in pending:
            if valuesEqual(old_val, new_val):
                continue
            rec[key] = new_val
            if mcol >= 0:
                changed_cols.append(mcol)
            events.append((key, old_val, new_val))

        if changed_cols:
            top_left = self.index(row, min(changed_cols))
            bottom_right = self.index(row, max(changed_cols))
            self.dataChanged.emit(top_left, bottom_right)
        for key, old_val, new_val in events:
            self.cellEdited.emit(rowId, key, old_val, new_val)
        return True, ""

    def removeRowsByIds(self, rowIds: Sequence[Any]) -> int:
        id_set = set(rowIds)
        rows = sorted([self._idToRow[rid] for rid in id_set if rid in self._idToRow], reverse=True)
        return self.removeSourceRows(rows)

    def removeSourceRows(self, sourceRows: Sequence[int]) -> int:
        valid_rows = sorted({int(r) for r in sourceRows if 0 <= int(r) < len(self._records)}, reverse=True)
        if not valid_rows:
            return 0
        removed_checked = False
        # Batch contiguous ranges descending for clean Qt notifications
        groups: List[Tuple[int, int]] = []
        start = end = valid_rows[0]
        for r in valid_rows[1:]:
            if r == start - 1:
                start = r
            else:
                groups.append((start, end))
                start = end = r
        groups.append((start, end))

        for first, last in groups:
            self.beginRemoveRows(QModelIndex(), first, last)
            for idx in range(last, first - 1, -1):
                rid = self._rowIds.pop(idx)
                self._records.pop(idx)
                if rid in self._checkedIds:
                    self._checkedIds.discard(rid)
                    removed_checked = True
            self._rebuildIndex()
            self.endRemoveRows()

        if removed_checked:
            self.checkedChanged.emit(self.checkedRowIds())
        return len(valid_rows)

    def clearRecords(self):
        if not self._records:
            return
        had_checked = bool(self._checkedIds)
        self.beginResetModel()
        self._records.clear()
        self._rowIds.clear()
        self._idToRow.clear()
        self._checkedIds.clear()
        self.endResetModel()
        if had_checked:
            self.checkedChanged.emit([])

    # ------------------------------------------------------------------
    # Check state management (keyed strictly by stable row ID)
    # ------------------------------------------------------------------
    def isRowChecked(self, rowId: Any) -> bool:
        return rowId in self._checkedIds

    def setRowChecked(self, rowId: Any, checked: bool) -> bool:
        row = self._idToRow.get(rowId)
        if row is None:
            return False
        checked = bool(checked)
        currently = rowId in self._checkedIds
        if checked == currently:
            return True
        if checked:
            self._checkedIds.add(rowId)
        else:
            self._checkedIds.discard(rowId)
        if self._checkable:
            idx = self.index(row, 0)
            self.dataChanged.emit(idx, idx, [Qt.CheckStateRole])
        self.checkedChanged.emit(self.checkedRowIds())
        return True

    def setCheckedIds(self, rowIds: Sequence[Any]):
        new_set = {rid for rid in rowIds if rid in self._idToRow}
        if new_set == self._checkedIds:
            return
        self._checkedIds = new_set
        if self._checkable and self._records:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(len(self._records) - 1, 0),
                [Qt.CheckStateRole],
            )
        self.checkedChanged.emit(self.checkedRowIds())

    def checkedRowIds(self) -> List[Any]:
        return [rid for rid in self._rowIds if rid in self._checkedIds]

    def checkedSourceRows(self) -> List[int]:
        return [i for i, rid in enumerate(self._rowIds) if rid in self._checkedIds]

    def checkedRecords(self) -> List[dict]:
        return [dict(self._records[i]) for i, rid in enumerate(self._rowIds) if rid in self._checkedIds]

    # ------------------------------------------------------------------
    # Coercion & validation
    # ------------------------------------------------------------------
    def _coerceAndValidate(self, spec: DataColumn, raw_value: Any, record: dict) -> Tuple[bool, Any, str]:
        old_val = record.get(spec.key)
        if spec.parser is not None:
            try:
                coerced = spec.parser(raw_value, dict(record))
            except Exception as exc:
                return False, None, str(exc) or "输入格式无效"
        elif spec.columnType == DataColumnType.NUMBER:
            target = type(old_val) if type(old_val) in (int, float, Decimal) else (
                int if spec.decimals == 0 else float
            )
            ok, coerced, err = coerceNumericValue(raw_value, target)
            if not ok:
                return False, None, err
            if spec.minimum is not None and coerced < spec.minimum:
                return False, None, f"数值不能小于 {spec.minimum:g}"
            if spec.maximum is not None and coerced > spec.maximum:
                return False, None, f"数值不能大于 {spec.maximum:g}"
        elif spec.columnType == DataColumnType.DATE:
            ok, coerced, err = _parseDateValue(raw_value, old_val, spec.dateFormat)
            if not ok:
                return False, None, err
        elif spec.columnType == DataColumnType.BOOLEAN:
            ok, coerced, err = coerceNumericValue(raw_value, bool)
            if not ok:
                return False, None, err
        else:
            coerced = raw_value
            if isinstance(old_val, Enum) and not isinstance(raw_val, Enum):
                matched = None
                for member in type(old_val):
                    if raw_value in (member.name, member.value, str(member.value)):
                        matched = member
                        break
                if matched is not None:
                    coerced = matched
                else:
                    return False, None, f"无效的选项: {raw_value!r}"
            elif spec.columnType == DataColumnType.STATUS and spec.statusMap:
                # Accept either raw key or mapped display label
                if raw_value not in spec.statusMap:
                    reverse = {str(v): k for k, v in spec.statusMap.items()}
                    if str(raw_value) in reverse:
                        coerced = reverse[str(raw_value)]

        if spec.validator is not None:
            try:
                ok, msg = _normalizeValidationResult(spec.validator(coerced, dict(record)))
            except Exception as exc:
                return False, None, str(exc) or "校验失败"
            if not ok:
                return False, None, msg

        return True, coerced, ""

    def _formatDisplay(self, spec: DataColumn, value: Any, record: dict) -> str:
        if spec.formatter is not None:
            try:
                return str(spec.formatter(value, dict(record)))
            except Exception:
                return "" if value is None else str(value)
        if value is None:
            return ""
        if spec.columnType == DataColumnType.NUMBER:
            if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
                if isinstance(value, float) and math.isnan(value):
                    return ""
                if spec.decimals is not None:
                    text = f"{value:.{spec.decimals}f}"
                elif isinstance(value, int):
                    text = str(value)
                else:
                    text = f"{value:g}"
                return f"{text} {spec.unit}".strip() if spec.unit else text
            return str(value)
        if spec.columnType == DataColumnType.DATE:
            return _formatDateValue(value, spec.dateFormat)
        if spec.columnType == DataColumnType.STATUS:
            label, _lvl, _fg, _bg = _resolveStatusAppearance(value, spec)
            return label
        if spec.columnType == DataColumnType.BOOLEAN:
            return "是" if bool(value) else "否"
        if isinstance(value, Enum):
            return str(value.value)
        return str(value)

    # ------------------------------------------------------------------
    # QAbstractTableModel interface
    # ------------------------------------------------------------------
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._records)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._columns) + self.columnOffset()

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole):
        if orientation == Qt.Horizontal:
            if self.isCheckColumn(section):
                if role == Qt.DisplayRole:
                    return ""
                if role == Qt.TextAlignmentRole:
                    return Qt.AlignCenter
                if role == Qt.ToolTipRole:
                    return "全选 / 取消全选当前可见行"
                return None
            spec = self.columnSpecForModelColumn(section)
            if spec is None:
                return None
            if role == Qt.DisplayRole:
                return spec.title
            if role == Qt.TextAlignmentRole:
                return int(spec.alignment)
            if role == Qt.ToolTipRole and spec.headerTooltip:
                return spec.headerTooltip
            return None
        if orientation == Qt.Vertical and role == Qt.DisplayRole:
            return str(section + 1)
        return None

    def flags(self, index: QModelIndex) -> Qt.ItemFlags:
        if not index.isValid():
            return Qt.NoItemFlags
        if self.isCheckColumn(index.column()):
            return Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable
        spec = self.columnSpecForModelColumn(index.column())
        base = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if spec is None:
            return base
        if spec.columnType == DataColumnType.BOOLEAN and self._editable and spec.editable:
            return base | Qt.ItemIsUserCheckable
        if self._editable and spec.editable and not (self._idField and spec.key == self._idField):
            return base | Qt.ItemIsEditable
        return base

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None
        row = index.row()
        if not (0 <= row < len(self._records)):
            return None
        rid = self._rowIds[row]
        rec = self._records[row]

        if role == RowIdRole:
            return rid

        if self.isCheckColumn(index.column()):
            if role == Qt.CheckStateRole:
                return Qt.Checked if rid in self._checkedIds else Qt.Unchecked
            if role == Qt.TextAlignmentRole:
                return Qt.AlignCenter
            if role == ColumnTypeRole:
                return DataColumnType.BOOLEAN
            return None

        spec = self.columnSpecForModelColumn(index.column())
        if spec is None:
            return None
        raw = rec.get(spec.key)

        if role == RawValueRole:
            return raw
        if role == ColumnTypeRole:
            return spec.columnType
        if role == ColumnSpecRole:
            return spec
        if role == SortValueRole:
            if spec.sortKey is not None:
                try:
                    return spec.sortKey(dict(rec))
                except Exception:
                    return raw
            return raw
        if role == StatusLevelRole and spec.columnType == DataColumnType.STATUS:
            _label, lvl, _fg, _bg = _resolveStatusAppearance(raw, spec)
            return lvl
        if role == Qt.DisplayRole:
            return self._formatDisplay(spec, raw, rec)
        if role == Qt.EditRole:
            if spec.columnType == DataColumnType.DATE:
                if isinstance(raw, datetime) and raw.second != 0 and "%S" not in spec.dateFormat:
                    return raw.strftime("%Y-%m-%d %H:%M:%S")
                if isinstance(raw, QDateTime) and raw.isValid():
                    py_dt = raw.toPython()
                    if py_dt.second != 0 and "%S" not in spec.dateFormat:
                        return py_dt.strftime("%Y-%m-%d %H:%M:%S")
                return _formatDateValue(raw, spec.dateFormat)
            return "" if raw is None else raw
        if role == Qt.CheckStateRole and spec.columnType == DataColumnType.BOOLEAN:
            return Qt.Checked if bool(raw) else Qt.Unchecked
        if role == Qt.TextAlignmentRole:
            return int(spec.alignment)
        if role == Qt.ToolTipRole:
            if spec.tooltip is not None:
                try:
                    return spec.tooltip(raw, dict(rec))
                except Exception:
                    pass
            return self._formatDisplay(spec, raw, rec)
        return None

    def setData(self, index: QModelIndex, value: Any, role: int = Qt.EditRole) -> bool:
        if not index.isValid():
            return False
        row = index.row()
        if not (0 <= row < len(self._records)):
            return False
        rid = self._rowIds[row]
        rec = self._records[row]

        if self.isCheckColumn(index.column()) and role == Qt.CheckStateRole:
            state = Qt.CheckState(value) if not isinstance(value, Qt.CheckState) else value
            checked = state == Qt.Checked
            return self.setRowChecked(rid, checked)

        spec = self.columnSpecForModelColumn(index.column())
        if spec is None:
            return False
        if not (self._editable and spec.editable):
            return False

        if spec.columnType == DataColumnType.BOOLEAN and role == Qt.CheckStateRole:
            state = Qt.CheckState(value) if not isinstance(value, Qt.CheckState) else value
            raw_input = state == Qt.Checked
        elif role == Qt.EditRole:
            raw_input = value
        else:
            return False

        if self._idField and spec.key == self._idField:
            if not valuesEqual(raw_input, rec.get(self._idField)):
                self.editRejected.emit(rid, spec.key, f"行标识字段 {self._idField!r} 不可修改")
                return False
            return True

        ok, coerced, err = self._coerceAndValidate(spec, raw_input, rec)
        if not ok:
            self.editRejected.emit(rid, spec.key, err)
            return False

        old_val = rec.get(spec.key)
        if valuesEqual(old_val, coerced):
            return True

        rec[spec.key] = coerced
        roles = [Qt.DisplayRole, Qt.EditRole, RawValueRole, SortValueRole, Qt.ToolTipRole]
        if spec.columnType == DataColumnType.BOOLEAN:
            roles.append(Qt.CheckStateRole)
        if spec.columnType == DataColumnType.STATUS:
            roles.append(StatusLevelRole)
        self.dataChanged.emit(index, index, roles)
        self.cellEdited.emit(rid, spec.key, old_val, coerced)
        return True


class FluentDataGridProxyModel(QSortFilterProxyModel):
    """Proxy model providing typed sorting, text filtering, custom predicate filtering, and sort reset."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._filterText = ""
        self._filterColumnKeys: Optional[Set[str]] = None
        self._filterPredicate: Optional[Callable[[dict, Any], bool]] = None
        self._sortColumn = -1
        self._sortOrder = Qt.AscendingOrder
        self.setDynamicSortFilter(True)
        self.setFilterCaseSensitivity(Qt.CaseInsensitive)

    def filterText(self) -> str:
        return self._filterText

    def _invalidateFilterCompat(self):
        if hasattr(self, "beginFilterChange") and hasattr(self, "endFilterChange"):
            self.beginFilterChange()
            direction = getattr(QSortFilterProxyModel, "Direction", None)
            if direction is not None:
                self.endFilterChange(direction.Rows)
            else:
                self.endFilterChange()
        else:
            self.invalidateFilter()

    def setFilterText(self, text: str):
        text = "" if text is None else str(text).strip()
        if text == self._filterText:
            return
        self._filterText = text
        self._invalidateFilterCompat()

    def setFilterColumns(self, keys: Optional[Sequence[str]]):
        new_set = set(keys) if keys is not None else None
        if new_set == self._filterColumnKeys:
            return
        self._filterColumnKeys = new_set
        self._invalidateFilterCompat()

    def setFilterPredicate(self, predicate: Optional[Callable[[dict, Any], bool]]):
        self._filterPredicate = predicate
        self._invalidateFilterCompat()

    def sort(self, column: int, order: Qt.SortOrder = Qt.AscendingOrder):
        self._sortColumn = int(column)
        self._sortOrder = order
        super().sort(column, order)

    def lessThan(self, source_left: QModelIndex, source_right: QModelIndex) -> bool:
        model = self.sourceModel()
        if model is None:
            return False

        left_val = model.data(source_left, SortValueRole)
        right_val = model.data(source_right, SortValueRole)
        if left_val is None and right_val is None and not isinstance(model, FluentDataGridModel):
            left_val = model.data(source_left, Qt.EditRole)
            right_val = model.data(source_right, Qt.EditRole)
            if left_val is None and right_val is None:
                left_val = model.data(source_left, Qt.DisplayRole)
                right_val = model.data(source_right, Qt.DisplayRole)

        descending = self._sortOrder == Qt.DescendingOrder
        return _compareSortable(left_val, right_val, descending)

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        model = self.sourceModel()
        if model is None:
            return False

        if self._filterPredicate is not None:
            if isinstance(model, FluentDataGridModel):
                rec = model.recordAt(source_row) or {}
                rid = model.rowIdAt(source_row)
            else:
                rec = {}
                rid = source_row
            try:
                if not bool(self._filterPredicate(rec, rid)):
                    return False
            except Exception:
                return False

        needle = self._filterText.lower()
        if not needle:
            return True

        col_count = model.columnCount(source_parent)
        is_grid_model = isinstance(model, FluentDataGridModel)
        for col in range(col_count):
            if is_grid_model:
                if model.isCheckColumn(col):
                    continue
                spec = model.columnSpecForModelColumn(col)
                if spec is None or not spec.filterable:
                    continue
                if self._filterColumnKeys is not None and spec.key not in self._filterColumnKeys:
                    continue
            idx = model.index(source_row, col, source_parent)
            display = model.data(idx, Qt.DisplayRole)
            if display is not None and needle in str(display).lower():
                return True
            if is_grid_model:
                raw = model.data(idx, RawValueRole)
                if raw is not None and needle in str(raw).lower():
                    return True
        return False


class _DataGridHeaderView(SortableHeaderView):
    """Sortable header supporting a dedicated non-sortable checkbox column with select-all-visible state."""

    selectAllToggled = Signal()

    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self._checkColumnIndex = -1
        self._headerCheckState = Qt.Unchecked

    def setCheckColumnIndex(self, col: int):
        self._checkColumnIndex = int(col)
        self.viewport().update()

    def checkColumnIndex(self) -> int:
        return self._checkColumnIndex

    def setHeaderCheckState(self, state: Qt.CheckState):
        if state != self._headerCheckState:
            self._headerCheckState = state
            self.viewport().update()

    def headerCheckState(self) -> Qt.CheckState:
        return self._headerCheckState

    def _on_section_clicked(self, logical_index: int):
        if logical_index == self._checkColumnIndex:
            self.selectAllToggled.emit()
            return
        super()._on_section_clicked(logical_index)

    def paintSection(self, painter: QPainter, rect: QRect, logical_index: int):
        super().paintSection(painter, rect, logical_index)
        if logical_index != self._checkColumnIndex:
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        size = 18.0
        x = rect.center().x() - size / 2.0 + 0.5
        y = rect.center().y() - size / 2.0 + 0.5
        box = QRectF(x, y, size, size)
        r = 4.0
        if self._headerCheckState == Qt.Unchecked:
            painter.setBrush(semanticColor(SemanticColor.BG_SURFACE, widget=self))
            painter.setPen(QPen(semanticColor(SemanticColor.BORDER_STRONG, widget=self), 1.0))
            painter.drawRoundedRect(box, r, r)
        else:
            accent = semanticColor(SemanticColor.ACCENT, widget=self)
            painter.setBrush(accent)
            painter.setPen(QPen(accent, 1.0))
            painter.drawRoundedRect(box, r, r)
            if self._headerCheckState == Qt.Checked:
                CheckBoxIcon.ACCEPT.render(painter, box)
            else:
                CheckBoxIcon.PARTIAL_ACCEPT.render(painter, box)
        painter.restore()


class DataGridDelegateBase(TableItemDelegate):
    """Base delegate for FluentDataGrid using M2 semantic colors and clean row painting."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.margin = 1

    def _paintRowBackgroundAndCheck(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        painter.save()
        painter.setPen(Qt.NoPen)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setClipping(True)
        painter.setClipRect(option.rect)

        view = self.parent()
        is_hover = self.hoverRow == index.row()
        is_pressed = self.pressedRow == index.row()
        is_selected = (index.row() in self.selectedRows) or bool(option.state & QStyle.State_Selected)
        is_alternate = (
            view is not None
            and hasattr(view, "alternatingRowColors")
            and view.alternatingRowColors()
            and (index.row() % 2 == 1)
        )

        bg_role = index.data(Qt.BackgroundRole)
        if bg_role:
            painter.setBrush(bg_role)
        elif is_selected:
            painter.setBrush(semanticColor(SemanticColor.BG_SELECTED, widget=view))
        elif is_pressed:
            painter.setBrush(semanticColor(SemanticColor.BG_PRESSED, widget=view))
        elif is_hover:
            painter.setBrush(semanticColor(SemanticColor.BG_HOVER, widget=view))
        elif is_alternate:
            painter.setBrush(semanticColor(SemanticColor.BG_ALT, widget=view))
        else:
            painter.setBrush(semanticColor(SemanticColor.BG_SURFACE, widget=view))

        self._drawBackground(painter, option, index)

        if is_selected and index.column() == 0:
            y, h = option.rect.y(), option.rect.height()
            ph = max(4, round(0.24 * h))
            painter.setBrush(semanticColor(SemanticColor.ACCENT, widget=view))
            painter.drawRoundedRect(3, y + ph, 3, max(4, h - 2 * ph), 1.5, 1.5)

        # Subtle horizontal divider (opt-out via showHorizontalGridLines property)
        show_h = getattr(view, "_qfwShowHorizontalGridLines", True) if view is not None else True
        show_v = getattr(view, "_qfwShowVerticalGridLines", False) if view is not None else False
        if show_h or show_v:
            painter.setPen(QPen(semanticColor(SemanticColor.BORDER_SUBTLE, widget=view), 1.0))
            if show_h:
                painter.drawLine(option.rect.left(), option.rect.bottom(), option.rect.right(), option.rect.bottom())
            if show_v:
                painter.drawLine(option.rect.right(), option.rect.top(), option.rect.right(), option.rect.bottom())
        painter.restore()

    def editorEvent(self, event, model, option, index):
        if (
            index.isValid()
            and index.flags() & Qt.ItemIsUserCheckable
            and index.data(Qt.CheckStateRole) is not None
        ):
            # Support clicking anywhere inside the centered check cell or pressing Space
            if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                if option.rect.contains(event.position().toPoint() if hasattr(event, "position") else event.pos()):
                    cur = Qt.CheckState(index.data(Qt.CheckStateRole))
                    new_state = Qt.Unchecked if cur == Qt.Checked else Qt.Checked
                    return bool(model.setData(index, new_state, Qt.CheckStateRole))
            if event.type() == QEvent.KeyPress and event.key() == Qt.Key_Space:
                cur = Qt.CheckState(index.data(Qt.CheckStateRole))
                new_state = Qt.Unchecked if cur == Qt.Checked else Qt.Checked
                return bool(model.setData(index, new_state, Qt.CheckStateRole))
        return super().editorEvent(event, model, option, index)

    def _drawCenteredCheckBox(self, painter: QPainter, rect: QRect, state: Qt.CheckState):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        size = 18.0
        box = QRectF(
            rect.center().x() - size / 2.0 + 0.5,
            rect.center().y() - size / 2.0 + 0.5,
            size,
            size,
        )
        r = 4.0
        view = self.parent()
        if state == Qt.Unchecked:
            painter.setBrush(semanticColor(SemanticColor.BG_SURFACE, widget=view))
            painter.setPen(QPen(semanticColor(SemanticColor.BORDER_STRONG, widget=view), 1.0))
            painter.drawRoundedRect(box, r, r)
        else:
            accent = semanticColor(SemanticColor.ACCENT, widget=view)
            painter.setBrush(accent)
            painter.setPen(QPen(accent, 1.0))
            painter.drawRoundedRect(box, r, r)
            if state == Qt.Checked:
                CheckBoxIcon.ACCEPT.render(painter, box)
            else:
                CheckBoxIcon.PARTIAL_ACCEPT.render(painter, box)
        painter.restore()

    def initStyleOption(self, option: QStyleOptionViewItem, index: QModelIndex):
        QStyledItemDelegate.initStyleOption(self, option, index)
        view = self.parent()
        font_size = designMetric("gridFontSize", view, 13)
        option.font = index.data(Qt.FontRole) or getFont(font_size)
        fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=view)
        if not (option.state & QStyle.State_Enabled):
            fg = semanticColor(SemanticColor.TEXT_DISABLED, widget=view)
        brush = index.data(Qt.ForegroundRole)
        if brush is not None:
            fg = QBrush(brush).color()
        option.palette.setColor(QPalette.Text, fg)
        option.palette.setColor(QPalette.HighlightedText, fg)


class DataGridTextDelegate(DataGridDelegateBase):
    """Default text delegate for FluentDataGrid cells."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        self._paintRowBackgroundAndCheck(painter, option, index)

        col_type = index.data(ColumnTypeRole)
        check_state = index.data(Qt.CheckStateRole)
        if check_state is not None and col_type == DataColumnType.BOOLEAN:
            self._drawCenteredCheckBox(painter, option.rect, Qt.CheckState(check_state))
            return

        painter.save()
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        painter.setFont(opt.font)
        painter.setPen(opt.palette.color(QPalette.Text))
        text_rect = opt.rect.adjusted(10, 0, -10, 0)
        align = Qt.Alignment(opt.displayAlignment) if opt.displayAlignment else (Qt.AlignLeft | Qt.AlignVCenter)
        text = str(opt.text or "")
        elided = opt.fontMetrics.elidedText(text, Qt.ElideRight, max(0, text_rect.width()))
        painter.drawText(text_rect, int(align), elided)
        painter.restore()


class _NumberEditorEventFilter(QObject):
    """Forward Return/Enter/Escape/Tab from NumberBox's internal lineEdit to item delegate."""

    def __init__(self, delegate: QAbstractItemDelegate, editor: QWidget):
        super().__init__(editor)
        self._delegate = delegate
        self._editor = editor

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            key = event.key()
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self._delegate.commitData.emit(self._editor)
                self._delegate.closeEditor.emit(self._editor, QAbstractItemDelegate.SubmitModelCache)
                return True
            if key == Qt.Key_Escape:
                self._delegate.closeEditor.emit(self._editor, QAbstractItemDelegate.RevertModelCache)
                return True
            if key == Qt.Key_Tab:
                self._delegate.commitData.emit(self._editor)
                self._delegate.closeEditor.emit(self._editor, QAbstractItemDelegate.EditNextItem)
                return True
            if key == Qt.Key_Backtab:
                self._delegate.commitData.emit(self._editor)
                self._delegate.closeEditor.emit(self._editor, QAbstractItemDelegate.EditPreviousItem)
                return True
        return False


class DataGridNumberDelegate(DataGridTextDelegate):
    """Numeric delegate with right alignment, lossless editing, and NumberBox keyboard commit."""

    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem, index: QModelIndex) -> QWidget:
        spec = index.data(ColumnSpecRole)
        raw = index.data(RawValueRole)
        decimals = 0
        minimum = -1e18
        maximum = 1e18
        step = 1.0
        if isinstance(spec, DataColumn):
            if spec.decimals is not None:
                decimals = spec.decimals
            elif isinstance(raw, float):
                decimals = 2
            if spec.minimum is not None:
                minimum = spec.minimum
            if spec.maximum is not None:
                maximum = spec.maximum
            step = spec.step

        init_val = 0.0
        if raw is not None and not isinstance(raw, bool) and isinstance(raw, (int, float, Decimal)):
            try:
                cand = float(raw)
                if math.isfinite(cand):
                    init_val = cand
                    if isinstance(spec, DataColumn):
                        if spec.minimum is None and cand < minimum:
                            minimum = cand - abs(cand) - 1.0
                        if spec.maximum is None and cand > maximum:
                            maximum = cand + abs(cand) + 1.0
            except (OverflowError, ValueError, TypeError):
                pass
        box = NumberBox(
            parent=parent,
            value=init_val,
            minimum=minimum,
            maximum=maximum,
            step=step,
            decimals=decimals,
            clampOnOutOfRange=False,
        )
        # Forward Enter/Escape/Tab from internal QLineEdit so view commits/closes properly
        filt = _NumberEditorEventFilter(self, box)
        box.lineEdit().installEventFilter(filt)
        return box

    def setEditorData(self, editor: QWidget, index: QModelIndex):
        if isinstance(editor, NumberBox):
            raw = index.data(RawValueRole)
            if raw is None or isinstance(raw, bool):
                exact_text = ""
                editor.lineEdit().clear()
            elif isinstance(raw, int):
                exact_text = str(raw)
                editor.lineEdit().setText(exact_text)
            elif isinstance(raw, Decimal):
                exact_text = str(raw)
                editor.lineEdit().setText(exact_text)
            elif isinstance(raw, float):
                exact_text = repr(raw) if math.isfinite(raw) else str(raw)
                editor.lineEdit().setText(exact_text)
            else:
                exact_text = str(raw)
                editor.lineEdit().setText(exact_text)
            editor.setProperty("_m4_initial_text", exact_text)
            editor.lineEdit().selectAll()
        else:
            super().setEditorData(editor, index)

    def setModelData(self, editor: QWidget, model: QAbstractItemModel, index: QModelIndex):
        if isinstance(editor, NumberBox):
            text = editor.lineEdit().text().strip()
            initial = editor.property("_m4_initial_text")
            if initial is not None and text == str(initial).strip():
                # User left editor untouched; avoid rounding/clamping/rewriting original value
                return
            model.setData(index, text, Qt.EditRole)
        else:
            super().setModelData(editor, model, index)


class DataGridDateDelegate(DataGridTextDelegate):
    """Date/datetime delegate formatting dates and preserving untouched values (including seconds)."""

    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem, index: QModelIndex) -> QWidget:
        editor = LineEdit(parent)
        editor.setProperty("transparent", False)
        editor.setClearButtonEnabled(True)
        return editor

    def setEditorData(self, editor: QWidget, index: QModelIndex):
        if isinstance(editor, LineEdit):
            text = str(index.data(Qt.EditRole) or "")
            editor.setText(text)
            editor.setProperty("_m4_initial_text", text)
            editor.selectAll()
        else:
            super().setEditorData(editor, index)

    def setModelData(self, editor: QWidget, model: QAbstractItemModel, index: QModelIndex):
        if isinstance(editor, LineEdit):
            text = editor.text().strip()
            initial = editor.property("_m4_initial_text")
            if initial is not None and text == str(initial).strip():
                # Skip writeback when unmodified so hidden sub-units (e.g. seconds) are never wiped
                return
            model.setData(index, text, Qt.EditRole)
        else:
            super().setModelData(editor, model, index)


class DataGridStatusDelegate(DataGridDelegateBase):
    """Semantic status pill delegate (dot + text, never color alone)."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        self._paintRowBackgroundAndCheck(painter, option, index)

        raw = index.data(RawValueRole)
        if raw is None:
            raw = index.data(Qt.DisplayRole)
        spec = index.data(ColumnSpecRole)
        view = self.parent()
        label, _level, fg, bg = _resolveStatusAppearance(raw, spec if isinstance(spec, DataColumn) else None, widget=view)
        if not label:
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        font_size = designMetric("badgeFontSize", view, 12)
        font = getFont(font_size)
        painter.setFont(font)
        fm = painter.fontMetrics()

        badge_h = min(max(18, option.rect.height() - 8), designMetric("badgeHeight", view, 24))
        pad_x = designMetric("badgePaddingX", view, 8)
        dot_size = designMetric("badgeDotSize", view, 6)
        gap = designMetric("badgeGap", view, 5)
        avail_w = max(24, option.rect.width() - 12)
        text_avail = max(8, avail_w - pad_x * 2 - dot_size - gap)
        display_text = fm.elidedText(label, Qt.ElideRight, text_avail)
        text_w = fm.horizontalAdvance(display_text)
        badge_w = min(avail_w, pad_x * 2 + dot_size + gap + text_w)

        x = option.rect.center().x() - badge_w / 2.0
        y = option.rect.center().y() - badge_h / 2.0
        pill = QRectF(x, y, badge_w, badge_h)

        painter.setPen(Qt.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(pill, badge_h / 2.0, badge_h / 2.0)

        dot_x = pill.left() + pad_x
        dot_y = pill.center().y() - dot_size / 2.0
        painter.setBrush(fg)
        painter.drawEllipse(QRectF(dot_x, dot_y, dot_size, dot_size))

        painter.setPen(fg)
        text_rect = QRectF(dot_x + dot_size + gap, pill.top(), max(0.0, pill.right() - pad_x - (dot_x + dot_size + gap)), pill.height())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, display_text)
        painter.restore()


class _DataGridDispatcherDelegate(DataGridTextDelegate):
    """Per-column delegate router dispatching to built-in or user-supplied delegates."""

    def __init__(self, grid: "FluentDataGrid", view: TableView):
        super().__init__(view)
        self._grid = grid
        self._textDelegate = DataGridTextDelegate(view)
        self._numberDelegate = DataGridNumberDelegate(view)
        self._dateDelegate = DataGridDateDelegate(view)
        self._statusDelegate = DataGridStatusDelegate(view)
        self._connectedDelegates: Set[int] = set()
        for d in (self._textDelegate, self._numberDelegate, self._dateDelegate, self._statusDelegate):
            self._wireDelegateSignals(d)

    def _wireDelegateSignals(self, delegate: QAbstractItemDelegate):
        did = id(delegate)
        if did in self._connectedDelegates:
            return
        self._connectedDelegates.add(did)
        delegate.commitData.connect(self.commitData)
        delegate.closeEditor.connect(self.closeEditor)

    def _syncState(self, delegate: QAbstractItemDelegate):
        if isinstance(delegate, TableItemDelegate):
            delegate.hoverRow = self.hoverRow
            delegate.pressedRow = self.pressedRow
            delegate.selectedRows = self.selectedRows

    def _delegateFor(self, index: QModelIndex) -> QAbstractItemDelegate:
        if not index.isValid():
            return self._textDelegate
        spec = index.data(ColumnSpecRole)
        if isinstance(spec, DataColumn):
            custom = self._grid.columnDelegate(spec.key)
            if custom is not None:
                self._wireDelegateSignals(custom)
                return custom
            if spec.delegate is not None:
                self._wireDelegateSignals(spec.delegate)
                return spec.delegate
            if spec.columnType == DataColumnType.NUMBER:
                return self._numberDelegate
            if spec.columnType == DataColumnType.DATE:
                return self._dateDelegate
            if spec.columnType == DataColumnType.STATUS:
                return self._statusDelegate
        return self._textDelegate

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        delegate = self._delegateFor(index)
        self._syncState(delegate)
        delegate.paint(painter, option, index)

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        delegate = self._delegateFor(index)
        self._syncState(delegate)
        return delegate.sizeHint(option, index)

    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem, index: QModelIndex) -> QWidget:
        delegate = self._delegateFor(index)
        return delegate.createEditor(parent, option, index)

    def setEditorData(self, editor: QWidget, index: QModelIndex):
        delegate = self._delegateFor(index)
        delegate.setEditorData(editor, index)

    def setModelData(self, editor: QWidget, model: QAbstractItemModel, index: QModelIndex):
        delegate = self._delegateFor(index)
        delegate.setModelData(editor, model, index)

    def updateEditorGeometry(self, editor: QWidget, option: QStyleOptionViewItem, index: QModelIndex):
        delegate = self._delegateFor(index)
        delegate.updateEditorGeometry(editor, option, index)

    def editorEvent(self, event, model, option, index):
        delegate = self._delegateFor(index)
        return delegate.editorEvent(event, model, option, index)

    def helpEvent(self, event, view, option, index) -> bool:
        delegate = self._delegateFor(index)
        if hasattr(delegate, "helpEvent"):
            return delegate.helpEvent(event, view, option, index)
        return super().helpEvent(event, view, option, index)


class FluentDataGrid(QWidget):
    """Data grid built on Qt source/proxy models, TableView, M2 tokens, and M3 StateView.

    Maintains strict source-row identity across sorting, filtering, editing, and deletions.
    """

    selectionChanged = Signal()
    checkedChanged = Signal(list)
    currentRecordChanged = Signal(object)
    cellEdited = Signal(object, str, object, object)
    editRejected = Signal(object, str, str)
    sortChanged = Signal(str, object)
    filterChanged = Signal(str)
    columnVisibilityChanged = Signal(dict)
    stateChanged = Signal(object)
    retryRequested = Signal()
    rowDoubleClicked = Signal(object)

    def __init__(
        self,
        columns: Optional[Sequence[DataColumn]] = None,
        records: Optional[Sequence[dict]] = None,
        *,
        checkable: bool = True,
        editable: bool = True,
        idField: Optional[str] = None,
        showToolbar: bool = True,
        showFooter: bool = True,
        emptyTitle: str = "暂无数据",
        emptyDescription: str = "当前列表为空，可先新增或导入记录。",
        noResultsTitle: str = "未找到匹配结果",
        noResultsDescription: str = "请调整筛选关键词或清除筛选条件。",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._explicitState: Optional[ViewState] = None
        self._isNoResults = False
        self._columnDelegates: Dict[str, QAbstractItemDelegate] = {}
        self._defaultVisibility: Dict[str, bool] = {}
        self._visibility: Dict[str, bool] = {}
        self._sortKey = ""
        self._sortOrder: Optional[Qt.SortOrder] = None
        self._externalSourceModel = False
        self._emptyTitle = emptyTitle
        self._emptyDescription = emptyDescription
        self._noResultsTitle = noResultsTitle
        self._noResultsDescription = noResultsDescription
        self._rowHeightOverride: Optional[int] = None
        self._sourceSignalsConnected: List[Tuple[Any, Any]] = []

        self._sourceModel: QAbstractItemModel = FluentDataGridModel(
            columns=columns,
            records=records,
            checkable=checkable,
            idField=idField,
            editable=editable,
            parent=self,
        )
        self._proxyModel = FluentDataGridProxyModel(self)
        self._proxyModel.setSourceModel(self._sourceModel)

        self._buildUi(showToolbar=showToolbar, showFooter=showFooter)
        self._connectSourceModel(self._sourceModel)
        self._syncDefaultColumnConfig()
        self._applyColumnLayout()
        self._applyMetrics()
        self._applyColors()
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

        designTokens.subscribe(self, self._onTokensChanged)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _buildUi(self, *, showToolbar: bool, showFooter: bool):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # Toolbar
        self._toolbar = QWidget(self)
        tb_layout = QHBoxLayout(self._toolbar)
        tb_layout.setContentsMargins(0, 0, 0, 0)
        tb_layout.setSpacing(8)

        self._searchEdit = SearchLineEdit(self._toolbar)
        self._searchEdit.setPlaceholderText("搜索筛选…")
        self._searchEdit.setClearButtonEnabled(True)
        self._searchEdit.setMinimumWidth(180)
        self._searchEdit.setAccessibleName("筛选数据")
        self._searchEdit.textChanged.connect(self._onSearchTextChanged)
        tb_layout.addWidget(self._searchEdit, 1)

        self._clearSortBtn = TransparentToolButton(FIF.SYNC, self._toolbar)
        self._clearSortBtn.setToolTip("恢复默认顺序（清除排序）")
        self._clearSortBtn.setAccessibleName("清除排序")
        self._clearSortBtn.clicked.connect(self.clearSort)
        self._clearSortBtn.setEnabled(False)
        tb_layout.addWidget(self._clearSortBtn)

        self._colConfigBtn = PushButton("列设置", self._toolbar, FIF.SETTING)
        self._colConfigBtn.setAccessibleName("列显示设置")
        self._colConfigBtn.clicked.connect(lambda: self.showColumnConfigMenu())
        tb_layout.addWidget(self._colConfigBtn)

        self._toolbar.setVisible(bool(showToolbar))
        root.addWidget(self._toolbar)

        # Content stack switching between table view and no-results state inside StateView
        self._contentStack = QStackedWidget(self)
        self._tableView = TableView(self._contentStack)
        self._header = _DataGridHeaderView(Qt.Horizontal, self._tableView)
        self._header.sortRequested.connect(self._onHeaderSortRequested)
        self._header.selectAllToggled.connect(self._onHeaderSelectAllToggled)
        self._tableView.setHorizontalHeader(self._header)
        self._tableView.verticalHeader().hide()
        self._tableView.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._tableView.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._tableView.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
        )
        self._tableView.setSortingEnabled(False)  # managed explicitly via _header.sortRequested
        self._tableView.setModel(self._proxyModel)

        self._dispatcherDelegate = _DataGridDispatcherDelegate(self, self._tableView)
        self._tableView.setItemDelegate(self._dispatcherDelegate)
        self._tableView.doubleClicked.connect(self._onViewDoubleClicked)

        sel_model = self._tableView.selectionModel()
        if sel_model is not None:
            sel_model.selectionChanged.connect(self._onViewSelectionChanged)
            sel_model.currentRowChanged.connect(self._onViewCurrentRowChanged)

        self._noResultsView = EmptyState(
            title=self._noResultsTitle,
            description=self._noResultsDescription,
            icon=FIF.SEARCH,
            parent=self._contentStack,
        )
        self._noResultsView.setPrimaryAction("清除筛选", self.clearFilter)

        self._contentStack.addWidget(self._tableView)
        self._contentStack.addWidget(self._noResultsView)

        # StateView wrapping content stack
        self._stateView = StateView(content=self._contentStack, state=ViewState.CONTENT, parent=self)
        self._stateView.configureState(
            ViewState.EMPTY,
            title=self._emptyTitle,
            description=self._emptyDescription,
            icon=FIF.DOCUMENT,
        )
        self._stateView.retryRequested.connect(self.retryRequested.emit)
        self._stateView.stateChanged.connect(self.stateChanged.emit)
        root.addWidget(self._stateView, 1)

        # Footer
        self._footer = QWidget(self)
        ft_layout = QHBoxLayout(self._footer)
        ft_layout.setContentsMargins(4, 2, 4, 2)
        ft_layout.setSpacing(12)

        self._selectionSummaryLabel = QLabel(self._footer)
        self._selectionSummaryLabel.setAccessibleName("已选数量")
        self._countSummaryLabel = QLabel(self._footer)
        self._countSummaryLabel.setAccessibleName("记录数量")
        ft_layout.addWidget(self._selectionSummaryLabel)
        ft_layout.addStretch(1)
        ft_layout.addWidget(self._countSummaryLabel)
        self._footer.setVisible(bool(showFooter))
        root.addWidget(self._footer)

        # Proxy model signals
        self._proxyModel.modelReset.connect(self._onModelOrProxyChanged)
        self._proxyModel.rowsInserted.connect(self._onModelOrProxyChanged)
        self._proxyModel.rowsRemoved.connect(self._onModelOrProxyChanged)
        self._proxyModel.layoutChanged.connect(self._onModelOrProxyChanged)
        self._proxyModel.dataChanged.connect(self._onProxyDataChanged)

    def _disconnectSourceModel(self):
        for sig, slot in self._sourceSignalsConnected:
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._sourceSignalsConnected.clear()

    def _connectSourceModel(self, model: QAbstractItemModel):
        self._disconnectSourceModel()
        if isinstance(model, FluentDataGridModel):
            pairs = [
                (model.cellEdited, self.cellEdited.emit),
                (model.editRejected, self.editRejected.emit),
                (model.checkedChanged, self._onSourceCheckedChanged),
                (model.modelReset, self._onSourceReset),
            ]
            for sig, slot in pairs:
                sig.connect(slot)
                self._sourceSignalsConnected.append((sig, slot))

    # ------------------------------------------------------------------
    # Design tokens
    # ------------------------------------------------------------------
    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applyMetrics()
        self._applyColors()
        self._tableView.viewport().update()
        self._header.viewport().update()

    def _applyMetrics(self):
        row_h = (
            self._rowHeightOverride
            if self._rowHeightOverride is not None
            else designMetric("tableRowHeight", self, 36)
        )
        header_h = designMetric("gridHeaderHeight", self, 36)
        check_w = designMetric("gridCheckColumnWidth", self, 42)
        font_size = designMetric("gridFontSize", self, 13)
        self._tableView.verticalHeader().setDefaultSectionSize(row_h)
        self._header.setFixedHeight(header_h)
        font = getFont(font_size)
        self._tableView.setFont(font)
        self._header.setFont(getFont(max(11, font_size - 1)))
        if isinstance(self._sourceModel, FluentDataGridModel) and self._sourceModel.isCheckable():
            self._tableView.setColumnWidth(0, check_w)
        summary_font = getFont(designMetric("statusBarFontSize", self, 12))
        self._selectionSummaryLabel.setFont(summary_font)
        self._countSummaryLabel.setFont(summary_font)

    def _applyColors(self):
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        bg = semanticColor(SemanticColor.BG_SURFACE, widget=self)
        alt = semanticColor(SemanticColor.BG_ALT, widget=self)
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        self._selectionSummaryLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self._countSummaryLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        # Update palette rather than replacing FluentStyleSheet.TABLE_VIEW via setStyleSheet
        pal = self._tableView.palette()
        pal.setColor(QPalette.Base, bg)
        pal.setColor(QPalette.AlternateBase, alt)
        pal.setColor(QPalette.Text, fg)
        pal.setColor(QPalette.Window, bg)
        self._tableView.setPalette(pal)
        self._tableView.viewport().setPalette(pal)
        self._tableView.viewport().setAutoFillBackground(True)
        self._header.setStyleSheet(
            f"QHeaderView::section {{ background: {colorToQss(alt)}; color: {colorToQss(fg)}; border: none; "
            f"border-bottom: 1px solid {border}; padding: 0px 8px; }}"
        )

    # ------------------------------------------------------------------
    # Public accessors
    # ------------------------------------------------------------------
    def view(self) -> TableView:
        return self._tableView

    def sourceModel(self) -> QAbstractItemModel:
        return self._sourceModel

    def proxyModel(self) -> FluentDataGridProxyModel:
        return self._proxyModel

    def stateView(self) -> StateView:
        return self._stateView

    def setToolbarVisible(self, visible: bool):
        self._toolbar.setVisible(bool(visible))

    def setFooterVisible(self, visible: bool):
        self._footer.setVisible(bool(visible))

    def setRowHeight(self, height: Optional[int]):
        """Configure explicit table row height in px, or None to follow design token."""
        if height is None:
            self._rowHeightOverride = None
        else:
            self._rowHeightOverride = max(20, int(height))
        self._applyMetrics()
        self._tableView.doItemsLayout()
        self._tableView.viewport().update()

    def rowHeight(self) -> int:
        return int(self._tableView.verticalHeader().defaultSectionSize())

    def setAlternatingRowColors(self, enabled: bool):
        """Toggle alternating row background colors."""
        self._tableView.setAlternatingRowColors(bool(enabled))
        self._tableView.viewport().update()

    def alternatingRowColors(self) -> bool:
        return bool(self._tableView.alternatingRowColors())

    def setShowHorizontalGridLines(self, enabled: bool):
        """Toggle subtle horizontal row divider lines (default True)."""
        self._tableView._qfwShowHorizontalGridLines = bool(enabled)
        self._tableView.viewport().update()

    def showHorizontalGridLines(self) -> bool:
        return bool(getattr(self._tableView, "_qfwShowHorizontalGridLines", True))

    def setShowVerticalGridLines(self, enabled: bool):
        """Toggle subtle vertical column divider lines (default False)."""
        self._tableView._qfwShowVerticalGridLines = bool(enabled)
        self._tableView.viewport().update()

    def showVerticalGridLines(self) -> bool:
        return bool(getattr(self._tableView, "_qfwShowVerticalGridLines", False))

    def setSearchPlaceholder(self, text: str):
        self._searchEdit.setPlaceholderText(str(text))

    def setEditable(self, editable: bool):
        if isinstance(self._sourceModel, FluentDataGridModel):
            self._sourceModel.setEditable(editable)

    def isEditable(self) -> bool:
        if isinstance(self._sourceModel, FluentDataGridModel):
            return self._sourceModel.isEditable()
        return False

    def setSourceModel(self, model: QAbstractItemModel):
        """Attach an external QAbstractTableModel as source model."""
        if model is self._sourceModel:
            return
        had_sort = bool(self._sortKey) or self._proxyModel.sortColumn() >= 0
        self._disconnectSourceModel()
        self._sortKey = ""
        self._sortOrder = None
        # Clear proxy sort state BEFORE binding new model so new rows are never silently reordered
        self._proxyModel.sort(-1, Qt.AscendingOrder)
        self._sourceModel = model
        self._externalSourceModel = not isinstance(model, FluentDataGridModel)
        self._proxyModel.setSourceModel(model)
        self._proxyModel.sort(-1, Qt.AscendingOrder)
        self._connectSourceModel(model)
        self._header.setSortIndicator(-1, Qt.AscendingOrder)
        self._clearSortBtn.setEnabled(False)
        self._syncDefaultColumnConfig()
        self._applyColumnLayout()
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()
        if had_sort:
            self.sortChanged.emit("", None)

    # ------------------------------------------------------------------
    # Column configuration & delegates
    # ------------------------------------------------------------------
    def _syncDefaultColumnConfig(self):
        self._defaultVisibility.clear()
        self._visibility.clear()
        if isinstance(self._sourceModel, FluentDataGridModel):
            for col in self._sourceModel.columns():
                self._defaultVisibility[col.key] = bool(col.visible)
                self._visibility[col.key] = bool(col.visible)
        else:
            for c in range(self._sourceModel.columnCount()):
                key = str(self._sourceModel.headerData(c, Qt.Horizontal, Qt.DisplayRole) or c)
                self._defaultVisibility[key] = True
                self._visibility[key] = True

    def _applyColumnLayout(self):
        if isinstance(self._sourceModel, FluentDataGridModel):
            checkable = self._sourceModel.isCheckable()
            self._header.setCheckColumnIndex(0 if checkable else -1)
            if checkable:
                check_w = designMetric("gridCheckColumnWidth", self, 42)
                self._header.setSectionResizeMode(0, QHeaderView.Fixed)
                self._tableView.setColumnWidth(0, check_w)
                self._tableView.setColumnHidden(0, False)

            offset = self._sourceModel.columnOffset()
            for i, col in enumerate(self._sourceModel.columns()):
                mcol = i + offset
                vis = self._visibility.get(col.key, col.visible)
                self._tableView.setColumnHidden(mcol, not vis)
                if col.stretch:
                    self._header.setSectionResizeMode(mcol, QHeaderView.Stretch)
                else:
                    self._header.setSectionResizeMode(mcol, QHeaderView.Interactive)
                    if col.width is not None:
                        self._tableView.setColumnWidth(mcol, max(col.minWidth, int(col.width)))
        else:
            self._header.setCheckColumnIndex(-1)
            for c in range(self._sourceModel.columnCount()):
                key = str(self._sourceModel.headerData(c, Qt.Horizontal, Qt.DisplayRole) or c)
                self._tableView.setColumnHidden(c, not self._visibility.get(key, True))

    def columns(self) -> List[DataColumn]:
        if isinstance(self._sourceModel, FluentDataGridModel):
            return self._sourceModel.columns()
        return []

    def setColumns(self, columns: Sequence[DataColumn]):
        if not isinstance(self._sourceModel, FluentDataGridModel):
            raise TypeError("setColumns requires FluentDataGridModel as source model")
        prev_key = self._sortKey
        prev_order = self._sortOrder
        # Reset proxy sort before resetting columns so old column index cannot mis-sort new columns
        self._proxyModel.sort(-1, Qt.AscendingOrder)
        self._sourceModel.setColumns(columns)
        self._syncDefaultColumnConfig()
        self._applyColumnLayout()

        relocated = False
        if prev_key and prev_order is not None:
            new_mcol = self._sourceModel.modelColumnForKey(prev_key)
            spec = self._sourceModel.columnSpecForModelColumn(new_mcol) if new_mcol >= 0 else None
            if spec is not None and spec.sortable:
                self._applySort(new_mcol, prev_key, prev_order)
                relocated = True

        if not relocated:
            had_sort = bool(prev_key) or (prev_order is not None)
            self._sortKey = ""
            self._sortOrder = None
            self._header.setSortIndicator(-1, Qt.AscendingOrder)
            self._clearSortBtn.setEnabled(False)
            if had_sort:
                self.sortChanged.emit("", None)

        self._refreshDisplayState()
        self._refreshFooter()

    def setColumnDelegate(self, key: str, delegate: Optional[QAbstractItemDelegate]):
        if delegate is None:
            self._columnDelegates.pop(key, None)
        else:
            self._columnDelegates[key] = delegate
        self._tableView.viewport().update()

    def columnDelegate(self, key: str) -> Optional[QAbstractItemDelegate]:
        return self._columnDelegates.get(key)

    def columnConfig(self) -> Dict[str, bool]:
        return dict(self._visibility)

    def visibleColumnKeys(self) -> List[str]:
        return [k for k, v in self._visibility.items() if v]

    def isColumnVisible(self, key: str) -> bool:
        return bool(self._visibility.get(key, False))

    def setColumnVisible(self, key: str, visible: bool, *, allowHideAll: bool = False) -> bool:
        if key not in self._visibility:
            return False
        visible = bool(visible)
        if not visible and not allowHideAll:
            if sum(1 for v in self._visibility.values() if v) <= 1 and self._visibility[key]:
                return False
        if self._visibility[key] == visible:
            return True
        self._visibility[key] = visible
        self._applyColumnLayout()
        self.columnVisibilityChanged.emit(dict(self._visibility))
        return True

    def resetColumns(self):
        if self._visibility == self._defaultVisibility:
            return
        self._visibility = dict(self._defaultVisibility)
        self._applyColumnLayout()
        self.columnVisibilityChanged.emit(dict(self._visibility))

    def showColumnConfigMenu(self, globalPos: Optional[QPoint] = None):
        menu = CheckableMenu(parent=self)
        cols = self.columns()
        if cols:
            for col in cols:
                act = QAction(col.title, menu)
                act.setCheckable(True)
                vis = self.isColumnVisible(col.key)
                act.setChecked(vis)
                # Prevent hiding the last remaining visible column
                if vis and len(self.visibleColumnKeys()) <= 1:
                    act.setEnabled(False)
                act.triggered.connect(lambda checked, k=col.key: self.setColumnVisible(k, checked))
                menu.addAction(act)
        else:
            for key, vis in self._visibility.items():
                act = QAction(key, menu)
                act.setCheckable(True)
                act.setChecked(vis)
                if vis and len(self.visibleColumnKeys()) <= 1:
                    act.setEnabled(False)
                act.triggered.connect(lambda checked, k=key: self.setColumnVisible(k, checked))
                menu.addAction(act)

        menu.addSeparator()
        reset_act = QAction("恢复默认列", menu)
        reset_act.triggered.connect(self.resetColumns)
        menu.addAction(reset_act)

        pos = globalPos if globalPos is not None else self._colConfigBtn.mapToGlobal(
            QPoint(0, self._colConfigBtn.height())
        )
        menu.exec(pos)

    # ------------------------------------------------------------------
    # Record CRUD (always bound to source model / stable ID)
    # ------------------------------------------------------------------
    def _requireGridModel(self) -> FluentDataGridModel:
        if not isinstance(self._sourceModel, FluentDataGridModel):
            raise TypeError("Operation requires FluentDataGridModel")
        return self._sourceModel

    def setRecords(self, records: Sequence[dict], idField: Optional[str] = None):
        self._requireGridModel().setRecords(records, idField=idField)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def records(self) -> List[dict]:
        return self._requireGridModel().records()

    def recordCount(self) -> int:
        return self._sourceModel.rowCount()

    def filteredRecordCount(self) -> int:
        return self._proxyModel.rowCount()

    def appendRecord(self, record: dict) -> Any:
        rid = self._requireGridModel().appendRecord(record)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()
        return rid

    def updateRecord(self, rowId: Any, values: Mapping[str, Any], *, validate: bool = True) -> Tuple[bool, str]:
        return self._requireGridModel().updateRecord(rowId, values, validate=validate)

    def removeRecordById(self, rowId: Any) -> int:
        return self.removeRecordsByIds([rowId])

    def removeRecordsByIds(self, rowIds: Sequence[Any]) -> int:
        removed = self._requireGridModel().removeRowsByIds(rowIds)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()
        return removed

    def removeSourceRows(self, sourceRows: Sequence[int]) -> int:
        removed = self._requireGridModel().removeSourceRows(sourceRows)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()
        return removed

    def clearRecords(self):
        self._requireGridModel().clearRecords()
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    # ------------------------------------------------------------------
    # Source <-> Proxy mapping
    # ------------------------------------------------------------------
    def sourceIndexFromProxy(self, proxyIndex: QModelIndex) -> QModelIndex:
        if not proxyIndex.isValid():
            return QModelIndex()
        return self._proxyModel.mapToSource(proxyIndex)

    def proxyIndexFromSource(self, sourceIndex: QModelIndex) -> QModelIndex:
        if not sourceIndex.isValid():
            return QModelIndex()
        return self._proxyModel.mapFromSource(sourceIndex)

    def sourceRowFromProxyRow(self, proxyRow: int) -> int:
        if not (0 <= proxyRow < self._proxyModel.rowCount()):
            return -1
        pidx = self._proxyModel.index(proxyRow, 0)
        sidx = self._proxyModel.mapToSource(pidx)
        return sidx.row() if sidx.isValid() else -1

    def proxyRowFromSourceRow(self, sourceRow: int) -> int:
        if not (0 <= sourceRow < self._sourceModel.rowCount()):
            return -1
        sidx = self._sourceModel.index(sourceRow, 0)
        pidx = self._proxyModel.mapFromSource(sidx)
        return pidx.row() if pidx.isValid() else -1

    def rowIdFromProxyRow(self, proxyRow: int) -> Any:
        srow = self.sourceRowFromProxyRow(proxyRow)
        if srow < 0:
            return None
        return self.rowIdFromSourceRow(srow)

    def rowIdFromSourceRow(self, sourceRow: int) -> Any:
        if isinstance(self._sourceModel, FluentDataGridModel):
            return self._sourceModel.rowIdAt(sourceRow)
        return sourceRow if 0 <= sourceRow < self._sourceModel.rowCount() else None

    def sourceRowById(self, rowId: Any) -> int:
        if isinstance(self._sourceModel, FluentDataGridModel):
            return self._sourceModel.rowIndexById(rowId)
        return int(rowId) if isinstance(rowId, int) and 0 <= rowId < self._sourceModel.rowCount() else -1

    def recordAtSourceRow(self, sourceRow: int) -> Optional[dict]:
        return self._requireGridModel().recordAt(sourceRow)

    def recordById(self, rowId: Any) -> Optional[dict]:
        return self._requireGridModel().recordById(rowId)

    # ------------------------------------------------------------------
    # Filtering
    # ------------------------------------------------------------------
    def filterText(self) -> str:
        return self._proxyModel.filterText()

    def setFilterText(self, text: str):
        text = "" if text is None else str(text)
        if self._searchEdit.text() != text:
            self._searchEdit.blockSignals(True)
            self._searchEdit.setText(text)
            self._searchEdit.blockSignals(False)
        self._proxyModel.setFilterText(text)
        self.filterChanged.emit(self._proxyModel.filterText())
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def setFilterColumns(self, keys: Optional[Sequence[str]]):
        self._proxyModel.setFilterColumns(keys)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def setFilterPredicate(self, predicate: Optional[Callable[[dict, Any], bool]]):
        self._proxyModel.setFilterPredicate(predicate)
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def clearFilter(self):
        changed = bool(self._proxyModel.filterText()) or (self._proxyModel._filterPredicate is not None)
        if self._searchEdit.text():
            self._searchEdit.blockSignals(True)
            self._searchEdit.clear()
            self._searchEdit.blockSignals(False)
        self._proxyModel.setFilterPredicate(None)
        self._proxyModel.setFilterText("")
        if changed:
            self.filterChanged.emit("")
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def _onSearchTextChanged(self, text: str):
        self._proxyModel.setFilterText(text)
        self.filterChanged.emit(self._proxyModel.filterText())
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    # ------------------------------------------------------------------
    # Sorting
    # ------------------------------------------------------------------
    def sortColumnKey(self) -> str:
        return self._sortKey

    def sortOrder(self) -> Optional[Qt.SortOrder]:
        return self._sortOrder

    def _onHeaderSortRequested(self, logicalColumn: int, order):
        if isinstance(self._sourceModel, FluentDataGridModel):
            if self._sourceModel.isCheckColumn(logicalColumn):
                return
            spec = self._sourceModel.columnSpecForModelColumn(logicalColumn)
            if spec is None or not spec.sortable:
                return
            key = spec.key
        else:
            key = str(self._sourceModel.headerData(logicalColumn, Qt.Horizontal, Qt.DisplayRole) or logicalColumn)

        if order is None:
            self.clearSort()
        else:
            self._applySort(logicalColumn, key, order)

    def _applySort(self, modelColumn: int, key: str, order: Qt.SortOrder):
        self._sortKey = key
        self._sortOrder = order
        self._proxyModel.sort(modelColumn, order)
        self._header.setSortIndicator(modelColumn, order)
        self._clearSortBtn.setEnabled(True)
        self.sortChanged.emit(key, order)

    def sortBy(self, key: str, order: Qt.SortOrder = Qt.AscendingOrder) -> bool:
        if isinstance(self._sourceModel, FluentDataGridModel):
            mcol = self._sourceModel.modelColumnForKey(key)
            if mcol < 0:
                return False
            spec = self._sourceModel.columnSpecForModelColumn(mcol)
            if spec is None or not spec.sortable:
                return False
            self._applySort(mcol, key, order)
            return True
        for c in range(self._sourceModel.columnCount()):
            h = str(self._sourceModel.headerData(c, Qt.Horizontal, Qt.DisplayRole) or c)
            if h == key:
                self._applySort(c, key, order)
                return True
        return False

    def clearSort(self):
        self._sortKey = ""
        self._sortOrder = None
        self._proxyModel.sort(-1, Qt.AscendingOrder)
        self._header.setSortIndicator(-1, Qt.AscendingOrder)
        self._clearSortBtn.setEnabled(False)
        self.sortChanged.emit("", None)

    # ------------------------------------------------------------------
    # Batch checkbox & view selection (strictly mapped to source IDs)
    # ------------------------------------------------------------------
    def _onHeaderSelectAllToggled(self):
        if not isinstance(self._sourceModel, FluentDataGridModel) or not self._sourceModel.isCheckable():
            return
        vis_ids = self.visibleRowIds()
        if not vis_ids:
            return
        all_checked = all(self._sourceModel.isRowChecked(rid) for rid in vis_ids)
        current = set(self._sourceModel.checkedRowIds())
        if all_checked:
            current.difference_update(vis_ids)
        else:
            current.update(vis_ids)
        self._sourceModel.setCheckedIds(list(current))
        self._refreshHeaderCheckState()

    def visibleRowIds(self) -> List[Any]:
        ids = []
        for prow in range(self._proxyModel.rowCount()):
            rid = self.rowIdFromProxyRow(prow)
            if rid is not None:
                ids.append(rid)
        return ids

    def setRowChecked(self, rowId: Any, checked: bool) -> bool:
        ok = self._requireGridModel().setRowChecked(rowId, checked)
        self._refreshHeaderCheckState()
        return ok

    def isRowChecked(self, rowId: Any) -> bool:
        return self._requireGridModel().isRowChecked(rowId)

    def setCheckedIds(self, rowIds: Sequence[Any]):
        self._requireGridModel().setCheckedIds(rowIds)
        self._refreshHeaderCheckState()

    def selectAllVisible(self):
        model = self._requireGridModel()
        current = set(model.checkedRowIds())
        current.update(self.visibleRowIds())
        model.setCheckedIds(list(current))
        self._refreshHeaderCheckState()

    def clearChecked(self):
        self._requireGridModel().setCheckedIds([])
        self._refreshHeaderCheckState()

    def checkedRowIds(self) -> List[Any]:
        return self._requireGridModel().checkedRowIds()

    def checkedSourceRows(self) -> List[int]:
        return self._requireGridModel().checkedSourceRows()

    def checkedRecords(self) -> List[dict]:
        return self._requireGridModel().checkedRecords()

    def selectedSourceRows(self) -> List[int]:
        sel_model = self._tableView.selectionModel()
        if sel_model is None:
            return []
        rows: Set[int] = set()
        for pidx in sel_model.selectedRows():
            srow = self.sourceRowFromProxyRow(pidx.row())
            if srow >= 0:
                rows.add(srow)
        if not rows:
            for pidx in sel_model.selectedIndexes():
                srow = self.sourceRowFromProxyRow(pidx.row())
                if srow >= 0:
                    rows.add(srow)
        return sorted(rows)

    def selectedRowIds(self) -> List[Any]:
        return [self.rowIdFromSourceRow(r) for r in self.selectedSourceRows()]

    def selectedRecords(self) -> List[dict]:
        if not isinstance(self._sourceModel, FluentDataGridModel):
            return []
        out = []
        for srow in self.selectedSourceRows():
            rec = self._sourceModel.recordAt(srow)
            if rec is not None:
                out.append(rec)
        return out

    def currentRowId(self) -> Any:
        curr = self._tableView.currentIndex()
        if not curr.isValid():
            return None
        return self.rowIdFromProxyRow(curr.row())

    def currentRecord(self) -> Optional[dict]:
        rid = self.currentRowId()
        if rid is None or not isinstance(self._sourceModel, FluentDataGridModel):
            return None
        return self._sourceModel.recordById(rid)

    def selectRecordById(self, rowId: Any) -> bool:
        srow = self.sourceRowById(rowId)
        if srow < 0:
            return False
        prow = self.proxyRowFromSourceRow(srow)
        if prow < 0:
            return False
        first_col = 1 if (isinstance(self._sourceModel, FluentDataGridModel) and self._sourceModel.isCheckable() and self._sourceModel.columnCount() > 1) else 0
        pidx = self._proxyModel.index(prow, first_col)
        sel_model = self._tableView.selectionModel()
        if sel_model is not None:
            sel_model.clearSelection()
            sel_model.select(pidx, QItemSelectionModel.Select | QItemSelectionModel.Rows)
            sel_model.setCurrentIndex(pidx, QItemSelectionModel.NoUpdate)
        self._tableView.updateSelectedRows()
        self._tableView.scrollTo(pidx)
        return True

    def _refreshHeaderCheckState(self):
        if not isinstance(self._sourceModel, FluentDataGridModel) or not self._sourceModel.isCheckable():
            self._header.setHeaderCheckState(Qt.Unchecked)
            return
        vis_ids = self.visibleRowIds()
        if not vis_ids:
            self._header.setHeaderCheckState(Qt.Unchecked)
            return
        checked_count = sum(1 for rid in vis_ids if self._sourceModel.isRowChecked(rid))
        if checked_count == 0:
            self._header.setHeaderCheckState(Qt.Unchecked)
        elif checked_count == len(vis_ids):
            self._header.setHeaderCheckState(Qt.Checked)
        else:
            self._header.setHeaderCheckState(Qt.PartiallyChecked)

    # ------------------------------------------------------------------
    # State switching (loading / empty / no-results / content / error)
    # ------------------------------------------------------------------
    def setLoading(self, loading: bool):
        if loading:
            self._explicitState = ViewState.LOADING
        elif self._explicitState == ViewState.LOADING:
            self._explicitState = None
        self._refreshDisplayState()

    def setState(self, state: Union[ViewState, str], **kwargs):
        from .state_view import _normalizeState
        norm = _normalizeState(state)
        if norm == ViewState.CONTENT:
            self._explicitState = None
        else:
            self._explicitState = norm
        if norm != ViewState.CONTENT and kwargs:
            self._stateView.configureState(norm, **kwargs)
        self._refreshDisplayState()

    def viewState(self) -> ViewState:
        return self._stateView.state()

    def isNoResults(self) -> bool:
        return self._isNoResults

    def setRetryCallback(self, callback: Optional[Callable[[], None]]):
        self._stateView.setRetryCallback(callback)

    def _refreshDisplayState(self):
        if self._explicitState is not None:
            self._isNoResults = False
            self._stateView.setState(self._explicitState)
            return

        total = self._sourceModel.rowCount()
        visible = self._proxyModel.rowCount()
        if total == 0:
            self._isNoResults = False
            self._stateView.setState(ViewState.EMPTY)
        elif visible == 0:
            self._isNoResults = True
            self._contentStack.setCurrentWidget(self._noResultsView)
            self._stateView.setState(ViewState.CONTENT)
        else:
            self._isNoResults = False
            self._contentStack.setCurrentWidget(self._tableView)
            self._stateView.setState(ViewState.CONTENT)

    def _refreshFooter(self):
        total = self._sourceModel.rowCount()
        visible = self._proxyModel.rowCount()
        checked_n = len(self._sourceModel.checkedRowIds()) if isinstance(self._sourceModel, FluentDataGridModel) else 0
        sel_n = len(self.selectedSourceRows())
        if isinstance(self._sourceModel, FluentDataGridModel) and self._sourceModel.isCheckable():
            self._selectionSummaryLabel.setText(f"已勾选 {checked_n} 项 · 已选中 {sel_n} 项")
        else:
            self._selectionSummaryLabel.setText(f"已选中 {sel_n} 项")
        if visible != total:
            self._countSummaryLabel.setText(f"显示 {visible} / {total} 条")
        else:
            self._countSummaryLabel.setText(f"共 {total} 条")

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    def _onSourceCheckedChanged(self, ids: list):
        self._refreshHeaderCheckState()
        self._refreshFooter()
        self.checkedChanged.emit(list(ids))

    def _onSourceReset(self):
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def _onModelOrProxyChanged(self, *_args):
        self._tableView.updateSelectedRows()
        self._refreshHeaderCheckState()
        self._refreshDisplayState()
        self._refreshFooter()

    def _onProxyDataChanged(self, *_args):
        self._refreshHeaderCheckState()
        self._refreshFooter()

    def _onViewSelectionChanged(self, *_args):
        self._tableView.updateSelectedRows()
        self._refreshFooter()
        self.selectionChanged.emit()

    def _onViewCurrentRowChanged(self, current: QModelIndex, _previous: QModelIndex):
        if not current.isValid():
            self.currentRecordChanged.emit(None)
            return
        if isinstance(self._sourceModel, FluentDataGridModel):
            rid = self.rowIdFromProxyRow(current.row())
            rec = self._sourceModel.recordById(rid) if rid is not None else None
            self.currentRecordChanged.emit(rec)
        else:
            self.currentRecordChanged.emit(self.sourceRowFromProxyRow(current.row()))

    def _onViewDoubleClicked(self, proxyIndex: QModelIndex):
        if not proxyIndex.isValid():
            return
        if isinstance(self._sourceModel, FluentDataGridModel):
            if self._sourceModel.isCheckColumn(proxyIndex.column()):
                return
            rid = self.rowIdFromProxyRow(proxyIndex.row())
            self.rowDoubleClicked.emit(self._sourceModel.recordById(rid) if rid is not None else None)
        else:
            self.rowDoubleClicked.emit(self.sourceRowFromProxyRow(proxyIndex.row()))
