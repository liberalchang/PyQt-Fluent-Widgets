# coding:utf-8
"""FilterBuilder: schema-validated, JSON-serializable AND/OR filter AST and Qt widget.

Strictly forbids arbitrary expression execution (no eval/exec).
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
import json
import math
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ..widgets.button import PushButton, TransparentToolButton
from ..widgets.combo_box import ComboBox
from ..widgets.line_edit import LineEdit
from ...common.icon import FluentIcon as FIF


class FilterFieldType(str, Enum):
    TEXT = "text"
    NUMBER = "number"
    BOOL = "bool"
    ENUM = "enum"
    DATE = "date"


class FilterOperator(str, Enum):
    EQ = "eq"
    NE = "ne"
    CONTAINS = "contains"
    STARTS_WITH = "starts_with"
    ENDS_WITH = "ends_with"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    IN = "in"
    IS_NULL = "is_null"
    NOT_NULL = "not_null"


DEFAULT_OPERATORS_BY_TYPE: Dict[FilterFieldType, Tuple[FilterOperator, ...]] = {
    FilterFieldType.TEXT: (
        FilterOperator.CONTAINS,
        FilterOperator.EQ,
        FilterOperator.NE,
        FilterOperator.STARTS_WITH,
        FilterOperator.ENDS_WITH,
        FilterOperator.IS_NULL,
        FilterOperator.NOT_NULL,
    ),
    FilterFieldType.NUMBER: (
        FilterOperator.EQ,
        FilterOperator.NE,
        FilterOperator.GT,
        FilterOperator.GTE,
        FilterOperator.LT,
        FilterOperator.LTE,
        FilterOperator.IN,
        FilterOperator.IS_NULL,
        FilterOperator.NOT_NULL,
    ),
    FilterFieldType.BOOL: (
        FilterOperator.EQ,
        FilterOperator.NE,
        FilterOperator.IS_NULL,
        FilterOperator.NOT_NULL,
    ),
    FilterFieldType.ENUM: (
        FilterOperator.EQ,
        FilterOperator.NE,
        FilterOperator.IN,
        FilterOperator.IS_NULL,
        FilterOperator.NOT_NULL,
    ),
    FilterFieldType.DATE: (
        FilterOperator.EQ,
        FilterOperator.NE,
        FilterOperator.GT,
        FilterOperator.GTE,
        FilterOperator.LT,
        FilterOperator.LTE,
        FilterOperator.IS_NULL,
        FilterOperator.NOT_NULL,
    ),
}

OPERATOR_LABELS: Dict[FilterOperator, str] = {
    FilterOperator.EQ: "等于",
    FilterOperator.NE: "不等于",
    FilterOperator.CONTAINS: "包含",
    FilterOperator.STARTS_WITH: "开头为",
    FilterOperator.ENDS_WITH: "结尾为",
    FilterOperator.GT: "大于",
    FilterOperator.GTE: "大于等于",
    FilterOperator.LT: "小于",
    FilterOperator.LTE: "小于等于",
    FilterOperator.IN: "属于",
    FilterOperator.IS_NULL: "为空",
    FilterOperator.NOT_NULL: "不为空",
}

VALUELESS_OPERATORS = frozenset((FilterOperator.IS_NULL, FilterOperator.NOT_NULL))


@dataclass(frozen=True)
class FilterFieldSpec:
    """Declarative field schema for FilterBuilder validation and UI."""

    key: str
    label: str = ""
    fieldType: FilterFieldType = FilterFieldType.TEXT
    operators: Optional[Tuple[FilterOperator, ...]] = None
    options: Tuple[Any, ...] = ()

    def __post_init__(self):
        if not self.key:
            raise ValueError("FilterFieldSpec.key cannot be empty")
        if not self.label:
            object.__setattr__(self, "label", self.key)
        ft = self.fieldType if isinstance(self.fieldType, FilterFieldType) else FilterFieldType(str(self.fieldType).lower())
        object.__setattr__(self, "fieldType", ft)
        if self.operators is None:
            object.__setattr__(self, "operators", DEFAULT_OPERATORS_BY_TYPE[ft])
        else:
            ops = tuple(op if isinstance(op, FilterOperator) else FilterOperator(str(op).lower()) for op in self.operators)
            object.__setattr__(self, "operators", ops)
        if not isinstance(self.options, tuple):
            object.__setattr__(self, "options", tuple(self.options))


@dataclass(frozen=True)
class FilterCondition:
    """Single typed comparison predicate."""

    field: str
    op: FilterOperator
    value: Any = None

    def __post_init__(self):
        op = self.op if isinstance(self.op, FilterOperator) else FilterOperator(str(self.op).lower())
        object.__setattr__(self, "op", op)
        object.__setattr__(self, "field", str(self.field))
        if isinstance(self.value, list):
            object.__setattr__(self, "value", tuple(self.value))


@dataclass(frozen=True)
class FilterGroup:
    """Logical AND/OR grouping of conditions and nested groups."""

    logic: str = "AND"
    conditions: Tuple[Union[FilterCondition, "FilterGroup"], ...] = ()

    def __post_init__(self):
        logic = str(self.logic).upper()
        if logic not in ("AND", "OR"):
            raise ValueError(f"FilterGroup logic must be 'AND' or 'OR', got {self.logic!r}")
        object.__setattr__(self, "logic", logic)
        if not isinstance(self.conditions, tuple):
            object.__setattr__(self, "conditions", tuple(self.conditions))

    def isEmpty(self) -> bool:
        if not self.conditions:
            return True
        for item in self.conditions:
            if isinstance(item, FilterGroup):
                if not item.isEmpty():
                    return False
            else:
                return False
        return True


def _normalize_schema(schema: Mapping[str, FilterFieldSpec] | Sequence[FilterFieldSpec]) -> Dict[str, FilterFieldSpec]:
    if isinstance(schema, Mapping):
        return dict(schema)
    return {s.key: s for s in schema}


def _check_scalar_type(val: Any, ftype: FilterFieldType, field_key: str) -> None:
    if ftype == FilterFieldType.TEXT:
        if not isinstance(val, str):
            raise TypeError(f"Field {field_key!r} expects str, got {type(val).__name__}")
    elif ftype == FilterFieldType.NUMBER:
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise TypeError(f"Field {field_key!r} expects number, got {type(val).__name__}")
        if isinstance(val, float) and not math.isfinite(val):
            raise ValueError(f"Field {field_key!r} expects finite number, got {val!r}")
    elif ftype == FilterFieldType.BOOL:
        if not isinstance(val, bool):
            raise TypeError(f"Field {field_key!r} expects bool, got {type(val).__name__}")
    elif ftype == FilterFieldType.DATE:
        if not isinstance(val, (date, datetime, str)):
            raise TypeError(f"Field {field_key!r} expects date/datetime/ISO str, got {type(val).__name__}")
        if isinstance(val, str):
            # Validate ISO format strictly
            try:
                datetime.fromisoformat(val)
            except ValueError as exc:
                raise ValueError(f"Field {field_key!r} has invalid ISO date {val!r}") from exc
    elif ftype == FilterFieldType.ENUM:
        # Enum options checked separately if declared
        pass


def validate_filter(
    node: Optional[Union[FilterGroup, FilterCondition]],
    schema: Mapping[str, FilterFieldSpec] | Sequence[FilterFieldSpec],
) -> None:
    """Validate a filter AST against declared schema. Raises ValueError/TypeError on invalid input."""
    if node is None:
        return
    schema_map = _normalize_schema(schema)

    if isinstance(node, FilterGroup):
        for child in node.conditions:
            validate_filter(child, schema_map)
        return

    if not isinstance(node, FilterCondition):
        raise TypeError(f"Unsupported filter node type: {type(node).__name__}")

    if node.field not in schema_map:
        raise ValueError(f"Unknown filter field: {node.field!r}")
    spec = schema_map[node.field]

    if node.op not in spec.operators:
        raise ValueError(f"Operator {node.op.value!r} is not allowed for field {node.field!r}")

    if node.op in VALUELESS_OPERATORS:
        return

    if node.op == FilterOperator.IN:
        if not isinstance(node.value, (tuple, list, set, frozenset)):
            raise TypeError(f"Operator 'in' for field {node.field!r} expects a sequence")
        for elem in node.value:
            _check_scalar_type(elem, spec.fieldType, node.field)
            if spec.fieldType == FilterFieldType.ENUM and spec.options and elem not in spec.options:
                raise ValueError(f"Invalid enum value {elem!r} for field {node.field!r}")
        return

    _check_scalar_type(node.value, spec.fieldType, node.field)
    if spec.fieldType == FilterFieldType.ENUM and spec.options and node.value not in spec.options:
        raise ValueError(f"Invalid enum value {node.value!r} for field {node.field!r}")


def _serialize_value(val: Any) -> Any:
    if isinstance(val, datetime):
        return val.isoformat()
    if isinstance(val, date):
        return val.isoformat()
    if isinstance(val, Enum):
        return val.value
    if isinstance(val, tuple):
        return [_serialize_value(v) for v in val]
    return val


def filter_to_dict(node: Optional[Union[FilterGroup, FilterCondition]]) -> Optional[Dict[str, Any]]:
    """Serialize a FilterGroup/FilterCondition into a plain JSON-compatible dict."""
    if node is None:
        return None
    if isinstance(node, FilterCondition):
        return {
            "type": "condition",
            "field": node.field,
            "op": node.op.value,
            "value": _serialize_value(node.value),
        }
    if isinstance(node, FilterGroup):
        return {
            "type": "group",
            "logic": node.logic,
            "conditions": [filter_to_dict(c) for c in node.conditions],
        }
    raise TypeError(f"Unsupported filter node type: {type(node).__name__}")


def filter_from_dict(
    data: Optional[Mapping[str, Any]],
    schema: Optional[Mapping[str, FilterFieldSpec] | Sequence[FilterFieldSpec]] = None,
) -> Optional[Union[FilterGroup, FilterCondition]]:
    """Deserialize and optionally schema-validate a filter AST from dict."""
    if data is None:
        return None
    if not isinstance(data, Mapping):
        raise TypeError("Filter payload must be a mapping")
    allowed_keys = {"type", "logic", "conditions", "field", "op", "value"}
    extra = set(data.keys()) - allowed_keys
    if extra:
        raise ValueError(f"Unexpected filter keys: {sorted(extra)!r}")

    node_type = data.get("type")
    if node_type == "group" or ("logic" in data and "conditions" in data):
        children = data.get("conditions", [])
        if not isinstance(children, (list, tuple)):
            raise TypeError("Group 'conditions' must be a list")
        parsed_children = tuple(filter_from_dict(c) for c in children)
        node: Union[FilterGroup, FilterCondition] = FilterGroup(
            logic=str(data.get("logic", "AND")),
            conditions=parsed_children,  # type: ignore[arg-type]
        )
    elif node_type == "condition" or ("field" in data and "op" in data):
        if "field" not in data or "op" not in data:
            raise ValueError("Condition requires 'field' and 'op'")
        node = FilterCondition(
            field=str(data["field"]),
            op=FilterOperator(str(data["op"]).lower()),
            value=data.get("value"),
        )
    else:
        raise ValueError(f"Invalid filter node payload: {data!r}")

    if schema is not None:
        validate_filter(node, schema)
    return node


def filter_to_json(node: Optional[Union[FilterGroup, FilterCondition]]) -> str:
    return json.dumps(filter_to_dict(node), ensure_ascii=False)


def filter_from_json(
    raw: str,
    schema: Optional[Mapping[str, FilterFieldSpec] | Sequence[FilterFieldSpec]] = None,
) -> Optional[Union[FilterGroup, FilterCondition]]:
    payload = json.loads(raw)
    return filter_from_dict(payload, schema=schema)


def _to_comparable_date(val: Any) -> Optional[datetime]:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val
    if isinstance(val, date):
        return datetime(val.year, val.month, val.day)
    if isinstance(val, str):
        try:
            return datetime.fromisoformat(val)
        except ValueError:
            return None
    return None


def evaluate_filter(
    node: Optional[Union[FilterGroup, FilterCondition]],
    record: Mapping[str, Any],
    schema: Optional[Mapping[str, FilterFieldSpec] | Sequence[FilterFieldSpec]] = None,
) -> bool:
    """Evaluate a FilterGroup or FilterCondition against a single record dict."""
    if node is None:
        return True
    if schema is not None:
        validate_filter(node, schema)

    if isinstance(node, FilterGroup):
        if not node.conditions:
            return True
        if node.logic == "AND":
            return all(evaluate_filter(c, record) for c in node.conditions)
        return any(evaluate_filter(c, record) for c in node.conditions)

    raw = record.get(node.field)
    if isinstance(raw, Enum):
        raw = raw.value
    op = node.op
    target = node.value

    if op == FilterOperator.IS_NULL:
        return raw is None or raw == ""
    if op == FilterOperator.NOT_NULL:
        return raw is not None and raw != ""

    if op == FilterOperator.IN:
        if raw is None:
            return False
        return raw in target

    if op == FilterOperator.EQ:
        if isinstance(raw, (date, datetime)) or isinstance(target, (date, datetime)):
            da, db = _to_comparable_date(raw), _to_comparable_date(target)
            return da is not None and db is not None and da == db
        if type(raw) is bool or type(target) is bool:
            return type(raw) is type(target) and raw is target
        return raw == target

    if op == FilterOperator.NE:
        if isinstance(raw, (date, datetime)) or isinstance(target, (date, datetime)):
            da, db = _to_comparable_date(raw), _to_comparable_date(target)
            return da is None or db is None or da != db
        if type(raw) is bool or type(target) is bool:
            return not (type(raw) is type(target) and raw is target)
        return raw != target

    if op in (FilterOperator.CONTAINS, FilterOperator.STARTS_WITH, FilterOperator.ENDS_WITH):
        if raw is None or target is None:
            return False
        hay = str(raw).lower()
        needle = str(target).lower()
        if op == FilterOperator.CONTAINS:
            return needle in hay
        if op == FilterOperator.STARTS_WITH:
            return hay.startswith(needle)
        return hay.endswith(needle)

    # Ordered comparisons
    if raw is None or target is None:
        return False
    if isinstance(raw, (date, datetime)) or isinstance(target, (date, datetime)):
        da, db = _to_comparable_date(raw), _to_comparable_date(target)
        if da is None or db is None:
            return False
        a, b = da, db
    else:
        a, b = raw, target
    try:
        if op == FilterOperator.GT:
            return bool(a > b)
        if op == FilterOperator.GTE:
            return bool(a >= b)
        if op == FilterOperator.LT:
            return bool(a < b)
        if op == FilterOperator.LTE:
            return bool(a <= b)
    except TypeError:
        return False
    return False


class _FilterRowWidget(QWidget):
    """Single editable row inside FilterBuilder."""

    changed = Signal()
    removeRequested = Signal(object)

    def __init__(self, specs: List[FilterFieldSpec], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._specs = specs
        self._specMap = {s.key: s for s in specs}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.fieldCombo = ComboBox(self)
        self.fieldCombo.setMinimumWidth(110)
        for s in specs:
            self.fieldCombo.addItem(s.label, userData=s.key)
        self.fieldCombo.currentIndexChanged.connect(self._onFieldChanged)

        self.opCombo = ComboBox(self)
        self.opCombo.setMinimumWidth(100)
        self.opCombo.currentIndexChanged.connect(self._onOpChanged)

        self.valueEdit = LineEdit(self)
        self.valueEdit.setPlaceholderText("输入值…")
        self.valueEdit.textChanged.connect(lambda _t: self.changed.emit())

        self.valueCombo = ComboBox(self)
        self.valueCombo.setMinimumWidth(110)
        self.valueCombo.currentIndexChanged.connect(lambda _i: self.changed.emit())
        self.valueCombo.hide()

        self.removeBtn = TransparentToolButton(FIF.DELETE, self)
        self.removeBtn.setToolTip("删除条件")
        self.removeBtn.clicked.connect(lambda: self.removeRequested.emit(self))

        layout.addWidget(self.fieldCombo)
        layout.addWidget(self.opCombo)
        layout.addWidget(self.valueEdit, 1)
        layout.addWidget(self.valueCombo, 1)
        layout.addWidget(self.removeBtn)

        self._rebuildOperators()
        self._syncValueEditor()

    def currentSpec(self) -> Optional[FilterFieldSpec]:
        key = self.fieldCombo.currentData()
        return self._specMap.get(key)

    def _onFieldChanged(self, _idx: int):
        self._rebuildOperators()
        self._syncValueEditor()
        self.changed.emit()

    def _onOpChanged(self, _idx: int):
        self._syncValueEditor()
        self.changed.emit()

    def _rebuildOperators(self):
        spec = self.currentSpec()
        self.opCombo.blockSignals(True)
        self.opCombo.clear()
        if spec is not None:
            for op in spec.operators:
                self.opCombo.addItem(OPERATOR_LABELS.get(op, op.value), userData=op)
        self.opCombo.blockSignals(False)

    def _syncValueEditor(self):
        spec = self.currentSpec()
        op = self.opCombo.currentData()
        if op in VALUELESS_OPERATORS:
            self.valueEdit.hide()
            self.valueCombo.hide()
            return
        if spec is not None and spec.fieldType == FilterFieldType.BOOL:
            self.valueEdit.hide()
            self.valueCombo.blockSignals(True)
            self.valueCombo.clear()
            self.valueCombo.addItem("是", userData=True)
            self.valueCombo.addItem("否", userData=False)
            self.valueCombo.blockSignals(False)
            self.valueCombo.show()
        elif spec is not None and spec.fieldType == FilterFieldType.ENUM and spec.options and op != FilterOperator.IN:
            self.valueEdit.hide()
            self.valueCombo.blockSignals(True)
            self.valueCombo.clear()
            for opt in spec.options:
                self.valueCombo.addItem(str(opt), userData=opt)
            self.valueCombo.blockSignals(False)
            self.valueCombo.show()
        else:
            self.valueCombo.hide()
            self.valueEdit.show()

    def toCondition(self) -> Tuple[Optional[FilterCondition], Optional[str]]:
        spec = self.currentSpec()
        op = self.opCombo.currentData()
        if spec is None or op is None:
            return None, "缺少字段或操作符"
        if op in VALUELESS_OPERATORS:
            return FilterCondition(spec.key, op, None), None

        if self.valueCombo.isVisible():
            return FilterCondition(spec.key, op, self.valueCombo.currentData()), None

        raw = self.valueEdit.text().strip()
        if not raw:
            return None, None  # Ignore empty unfinished condition rows in UI

        try:
            if op == FilterOperator.IN:
                parts = [p.strip() for p in raw.split(",") if p.strip()]
                if spec.fieldType == FilterFieldType.NUMBER:
                    parsed: Any = tuple(float(p) if "." in p else int(p) for p in parts)
                else:
                    parsed = tuple(parts)
            elif spec.fieldType == FilterFieldType.NUMBER:
                parsed = float(raw) if "." in raw else int(raw)
            elif spec.fieldType == FilterFieldType.BOOL:
                low = raw.lower()
                if low in ("true", "1", "yes", "是"):
                    parsed = True
                elif low in ("false", "0", "no", "否"):
                    parsed = False
                else:
                    return None, f"布尔值无效：{raw}"
            elif spec.fieldType == FilterFieldType.DATE:
                datetime.fromisoformat(raw)
                parsed = raw
            else:
                parsed = raw
            cond = FilterCondition(spec.key, op, parsed)
            validate_filter(cond, self._specMap)
            return cond, None
        except Exception as exc:
            return None, str(exc)

    def loadCondition(self, cond: FilterCondition):
        for i in range(self.fieldCombo.count()):
            if self.fieldCombo.itemData(i) == cond.field:
                self.fieldCombo.blockSignals(True)
                self.fieldCombo.setCurrentIndex(i)
                self.fieldCombo.blockSignals(False)
                break
        self._rebuildOperators()
        for i in range(self.opCombo.count()):
            if self.opCombo.itemData(i) == cond.op:
                self.opCombo.blockSignals(True)
                self.opCombo.setCurrentIndex(i)
                self.opCombo.blockSignals(False)
                break
        self._syncValueEditor()
        if cond.op in VALUELESS_OPERATORS:
            return
        if self.valueCombo.isVisible():
            for i in range(self.valueCombo.count()):
                if self.valueCombo.itemData(i) == cond.value:
                    self.valueCombo.blockSignals(True)
                    self.valueCombo.setCurrentIndex(i)
                    self.valueCombo.blockSignals(False)
                    break
        else:
            if isinstance(cond.value, (tuple, list)):
                text = ", ".join(str(x) for x in cond.value)
            else:
                text = "" if cond.value is None else str(cond.value)
            self.valueEdit.blockSignals(True)
            self.valueEdit.setText(text)
            self.valueEdit.blockSignals(False)


class FilterBuilder(QWidget):
    """Interactive typed filter builder producing validated FilterGroup ASTs."""

    filterChanged = Signal(object)  # FilterGroup
    validationError = Signal(str)

    def __init__(
        self,
        schema: Sequence[FilterFieldSpec] | Mapping[str, FilterFieldSpec],
        *,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._schema: Dict[str, FilterFieldSpec] = _normalize_schema(schema)
        self._specs: List[FilterFieldSpec] = list(self._schema.values())
        self._rows: List[_FilterRowWidget] = []
        self._syncing = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(QLabel("组合逻辑：", self))
        self.logicCombo = ComboBox(self)
        self.logicCombo.addItem("满足全部 (AND)", userData="AND")
        self.logicCombo.addItem("满足任一 (OR)", userData="OR")
        self.logicCombo.currentIndexChanged.connect(lambda _i: self._emitFilter())
        header.addWidget(self.logicCombo)

        self.addButton = PushButton("添加条件", self, FIF.ADD)
        self.addButton.clicked.connect(lambda: self.addRow())
        header.addWidget(self.addButton)

        self.clearButton = PushButton("清空", self, FIF.DELETE)
        self.clearButton.clicked.connect(self.clearConditions)
        header.addWidget(self.clearButton)
        header.addStretch(1)
        root.addLayout(header)

        self._rowsLayout = QVBoxLayout()
        self._rowsLayout.setSpacing(4)
        root.addLayout(self._rowsLayout)

        self._errorLabel = QLabel(self)
        self._errorLabel.setStyleSheet("color: #c42b1c;")
        self._errorLabel.hide()
        root.addWidget(self._errorLabel)

    def schema(self) -> Dict[str, FilterFieldSpec]:
        return dict(self._schema)

    def addRow(self, condition: Optional[FilterCondition] = None) -> Optional[_FilterRowWidget]:
        if not self._specs:
            return None
        row = _FilterRowWidget(self._specs, self)
        row.changed.connect(self._emitFilter)
        row.removeRequested.connect(self._removeRow)
        if condition is not None:
            validate_filter(condition, self._schema)
            row.loadCondition(condition)
        self._rows.append(row)
        self._rowsLayout.addWidget(row)
        if not self._syncing:
            self._emitFilter()
        return row

    def _removeRow(self, row: _FilterRowWidget):
        if row in self._rows:
            self._rows.remove(row)
        self._rowsLayout.removeWidget(row)
        row.deleteLater()
        self._emitFilter()

    def clearConditions(self):
        self._syncing = True
        try:
            for row in list(self._rows):
                self._rowsLayout.removeWidget(row)
                row.deleteLater()
            self._rows.clear()
            self._errorLabel.hide()
            self._errorLabel.clear()
        finally:
            self._syncing = False
        self.filterChanged.emit(self.filterGroup())

    def setFilterGroup(self, group: Optional[FilterGroup]):
        if group is not None:
            validate_filter(group, self._schema)
        self._syncing = True
        try:
            for row in list(self._rows):
                self._rowsLayout.removeWidget(row)
                row.deleteLater()
            self._rows.clear()
            self._errorLabel.hide()
            self._errorLabel.clear()
            if group is not None:
                for i in range(self.logicCombo.count()):
                    if self.logicCombo.itemData(i) == group.logic:
                        self.logicCombo.blockSignals(True)
                        self.logicCombo.setCurrentIndex(i)
                        self.logicCombo.blockSignals(False)
                        break
                for item in group.conditions:
                    if isinstance(item, FilterCondition):
                        self.addRow(item)
        finally:
            self._syncing = False
        self.filterChanged.emit(self.filterGroup())

    def filterGroup(self) -> FilterGroup:
        logic = str(self.logicCombo.currentData() or "AND")
        conds: List[FilterCondition] = []
        for row in self._rows:
            cond, err = row.toCondition()
            if err:
                continue
            if cond is not None:
                conds.append(cond)
        return FilterGroup(logic=logic, conditions=tuple(conds))

    def toJson(self) -> str:
        return filter_to_json(self.filterGroup())

    def loadJson(self, raw: str):
        parsed = filter_from_json(raw, schema=self._schema)
        if parsed is None:
            self.clearConditions()
        elif isinstance(parsed, FilterGroup):
            self.setFilterGroup(parsed)
        else:
            self.setFilterGroup(FilterGroup("AND", (parsed,)))

    def _emitFilter(self):
        if self._syncing:
            return
        logic = str(self.logicCombo.currentData() or "AND")
        conds: List[FilterCondition] = []
        errors: List[str] = []
        for row in self._rows:
            cond, err = row.toCondition()
            if err:
                errors.append(err)
            elif cond is not None:
                conds.append(cond)
        if errors:
            msg = "；".join(errors)
            self._errorLabel.setText(msg)
            self._errorLabel.show()
            self.validationError.emit(msg)
            return
        self._errorLabel.hide()
        self._errorLabel.clear()
        self.filterChanged.emit(FilterGroup(logic=logic, conditions=tuple(conds)))
