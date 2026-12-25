# coding:utf-8
"""Source table model for FluentDataGrid preserving stable row IDs and check state."""
from datetime import datetime
from decimal import Decimal
from enum import Enum
import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from PySide6.QtCore import QAbstractTableModel, QDateTime, QModelIndex, Qt, Signal
from PySide6.QtWidgets import QWidget

from .._m4_utils import coerceNumericValue, valuesEqual
from .types import (
    ColumnSpecRole,
    ColumnTypeRole,
    DataColumn,
    DataColumnType,
    RawValueRole,
    RowIdRole,
    SortValueRole,
    StatusLevelRole,
    _formatDateValue,
    _normalizeValidationResult,
    _parseDateValue,
    _resolveStatusAppearance,
)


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
            if isinstance(old_val, Enum) and not isinstance(raw_value, Enum):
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
