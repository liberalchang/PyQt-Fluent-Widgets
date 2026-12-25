# coding:utf-8
"""Pure-Python declarative property schemas & type-safe code generators (M17.2).

Every editable field must be explicitly declared in a ``WidgetPropertySchema``
with strict type, range/enum bounds, default value, and rebuild flag. Undeclared
fields or arbitrary method invocations are always rejected.

First-batch schemas cover:
  - ``number-box`` (basic widget)
  - ``fluent-data-grid`` (composite data widget, including rebuild-with-state)
  - ``echarts-chart`` (parent-window chart widget with optional WebEngine dep)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple


@dataclass(frozen=True)
class EditableProperty:
    """Explicit declaration for one editable widget property."""

    key: str
    label: str
    valueType: str  # "text" | "int" | "float" | "bool" | "enum"
    default: Any
    group: str = "常规"
    description: str = ""
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    step: Optional[float] = None
    decimals: Optional[int] = None
    options: Tuple[Tuple[str, str], ...] = ()
    maxLength: Optional[int] = None
    nonEmpty: bool = False
    requiresRebuild: bool = False


@dataclass(frozen=True)
class WidgetPropertySchema:
    """Declarative editable schema and safe code builders for one Gallery entry."""

    entryId: str
    displayName: str
    description: str
    properties: Tuple[EditableProperty, ...]
    imports: Tuple[str, ...]
    optionalDep: str = ""
    requiresParentWindow: bool = False
    crossValidator: Optional[Callable[[Mapping[str, Any], str, Any], Optional[str]]] = None
    snippetBuilder: Optional[Callable[[Mapping[str, Any]], str]] = None
    fullProgramBuilder: Optional[Callable[[Mapping[str, Any]], str]] = None

    def field_map(self) -> Dict[str, EditableProperty]:
        return {p.key: p for p in self.properties}

    def defaults(self) -> Dict[str, Any]:
        return {p.key: p.default for p in self.properties}


def validate_property_change(
    schema: WidgetPropertySchema,
    current_values: Mapping[str, Any],
    key: str,
    raw_value: Any,
) -> Tuple[bool, Any, str]:
    """Validate a single property change strictly against ``schema``.

    Returns ``(ok, normalized_value, error_message)``.
    """
    fields = schema.field_map()
    if key not in fields:
        return False, None, f"拒绝未声明的属性：{key}"

    spec = fields[key]
    vtype = spec.valueType

    try:
        if vtype == "bool":
            if not isinstance(raw_value, bool):
                return False, None, f"{spec.label} 需要布尔值"
            norm: Any = raw_value
        elif vtype == "int":
            if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
                return False, None, f"{spec.label} 需要整数"
            if not math.isfinite(float(raw_value)) or float(raw_value) != int(raw_value):
                return False, None, f"{spec.label} 必须为有限整数"
            norm = int(raw_value)
            if spec.minimum is not None and norm < spec.minimum:
                return False, None, f"{spec.label} 不能小于 {int(spec.minimum)}"
            if spec.maximum is not None and norm > spec.maximum:
                return False, None, f"{spec.label} 不能大于 {int(spec.maximum)}"
        elif vtype == "float":
            if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
                return False, None, f"{spec.label} 需要数值"
            fval = float(raw_value)
            if not math.isfinite(fval):
                return False, None, f"{spec.label} 必须为有限数值"
            if spec.minimum is not None and fval < spec.minimum:
                return False, None, f"{spec.label} 不能小于 {spec.minimum:g}"
            if spec.maximum is not None and fval > spec.maximum:
                return False, None, f"{spec.label} 不能大于 {spec.maximum:g}"
            norm = round(fval, spec.decimals if spec.decimals is not None else 6)
        elif vtype == "text":
            if not isinstance(raw_value, str):
                return False, None, f"{spec.label} 需要文本"
            norm = raw_value
            if spec.nonEmpty and not norm.strip():
                return False, None, f"{spec.label} 不能为空"
            if spec.maxLength is not None and len(norm) > spec.maxLength:
                return False, None, f"{spec.label} 长度不能超过 {spec.maxLength} 个字符"
        elif vtype == "enum":
            allowed = {opt[0] for opt in spec.options}
            if raw_value not in allowed:
                return False, None, f"{spec.label} 取值无效：{raw_value!r}（允许：{', '.join(sorted(allowed))}）"
            norm = str(raw_value)
        else:
            return False, None, f"不支持的属性类型：{vtype}"
    except Exception as exc:
        return False, None, f"{spec.label} 校验失败：{exc}"

    if schema.crossValidator is not None:
        candidate = dict(current_values)
        candidate[key] = norm
        cross_err = schema.crossValidator(candidate, key, norm)
        if cross_err:
            return False, None, cross_err

    return True, norm, ""


# ---------------------------------------------------------------------------
# NumberBox
# ---------------------------------------------------------------------------
def _validate_number_box_cross(values: Mapping[str, Any], key: str, _val: Any) -> Optional[str]:
    lo = float(values.get("minimum", 0.0))
    hi = float(values.get("maximum", 200.0))
    if lo > hi:
        if key == "minimum":
            return f"最小值 ({lo:g}) 不能大于最大值 ({hi:g})"
        return f"最大值 ({hi:g}) 不能小于最小值 ({lo:g})"
    step = float(values.get("step", 1.0))
    if step <= 0:
        return "步长必须大于 0"
    return None


def _number_box_snippet(values: Mapping[str, Any]) -> str:
    decimals = int(values["decimals"])
    lines = [
        "from qfluentwidgets import NumberBox",
        "",
        "box = NumberBox(",
        f"    value={float(values['value'])!r},",
        f"    minimum={float(values['minimum'])!r},",
        f"    maximum={float(values['maximum'])!r},",
        f"    step={float(values['step'])!r},",
        f"    decimals={decimals!r},",
        f"    clampOnOutOfRange={bool(values['clampOnOutOfRange'])!r},",
        f"    placeholder={str(values['placeholder'])!r},",
        f"    buttonsVisible={bool(values['buttonsVisible'])!r},",
        ")",
    ]
    if bool(values["readOnly"]):
        lines.append("box.setReadOnly(True)")
    lines.append('box.valueChanged.connect(lambda v: print("value:", v))')
    return "\n".join(lines) + "\n"


def _number_box_full(values: Mapping[str, Any]) -> str:
    snippet = _number_box_snippet(values).strip()
    return (
        "import sys\n"
        "from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget\n"
        + "\n".join(
            [
                "",
                "def main():",
                "    app = QApplication.instance() or QApplication(sys.argv)",
                "    win = QWidget()",
                "    win.setWindowTitle('NumberBox 示例')",
                "    layout = QVBoxLayout(win)",
            ]
        )
        + "\n"
        + "\n".join(f"    {line}" if line else "" for line in snippet.splitlines())
        + "\n"
        + "    layout.addWidget(box)\n"
        + "    win.resize(360, 120)\n"
        + "    win.show()\n"
        + "    try:\n"
        + "        return app.exec()\n"
        + "    finally:\n"
        + "        win.close()\n"
        + "        win.deleteLater()\n"
        + "        app.processEvents()\n\n"
        + "if __name__ == '__main__':\n"
        + "    raise SystemExit(main())\n"
    )


NUMBER_BOX_SCHEMA = WidgetPropertySchema(
    entryId="number-box",
    displayName="NumberBox",
    description="实时调整 NumberBox 的取值、范围、步长、小数位、占位提示与只读状态。",
    imports=("from qfluentwidgets import NumberBox",),
    properties=(
        EditableProperty("value", "当前值", "float", 42.0, group="数值", description="控件当前显示的数值", minimum=-10000.0, maximum=10000.0, step=1.0, decimals=4),
        EditableProperty("minimum", "最小值", "float", 0.0, group="范围与步进", description="允许输入的下限", minimum=-10000.0, maximum=10000.0, step=1.0, decimals=4),
        EditableProperty("maximum", "最大值", "float", 200.0, group="范围与步进", description="允许输入的上限", minimum=-10000.0, maximum=10000.0, step=1.0, decimals=4),
        EditableProperty("step", "步长", "float", 2.0, group="范围与步进", description="上下步进按钮与方向键的增量", minimum=0.01, maximum=1000.0, step=0.5, decimals=4),
        EditableProperty("decimals", "小数位数", "int", 0, group="范围与步进", description="显示与舍入的小数位数", minimum=0, maximum=6, step=1),
        EditableProperty("clampOnOutOfRange", "越界夹取", "bool", True, group="行为", description="输入越界时自动夹取到范围内"),
        EditableProperty("buttonsVisible", "显示步进按钮", "bool", True, group="外观", description="是否显示右侧上下步进按钮"),
        EditableProperty("readOnly", "只读", "bool", False, group="行为", description="禁止用户直接编辑"),
        EditableProperty("placeholder", "占位文本", "text", "", group="外观", description="输入框为空时显示的提示", maxLength=64),
    ),
    crossValidator=_validate_number_box_cross,
    snippetBuilder=_number_box_snippet,
    fullProgramBuilder=_number_box_full,
)


# ---------------------------------------------------------------------------
# FluentDataGrid
# ---------------------------------------------------------------------------
def _data_grid_snippet(values: Mapping[str, Any]) -> str:
    cols_lines = [
        '    DataColumn("name", "名称", DataColumnType.TEXT, stretch=True, editable=True),',
    ]
    if bool(values["showSizeColumn"]):
        cols_lines.append('    DataColumn("size_kb", "大小", DataColumnType.NUMBER, width=100, unit="KB", decimals=1, editable=True),')
    if bool(values["showStatusColumn"]):
        cols_lines.append(
            '    DataColumn("status", "状态", DataColumnType.STATUS, width=96, '
            'statusMap={"ready": "已就绪", "syncing": "同步中", "error": "异常"}, '
            'statusLevelMap={"ready": StatusLevel.SUCCESS, "syncing": StatusLevel.INFO, "error": StatusLevel.ERROR}),'
        )
    lines = [
        "from qfluentwidgets import DataColumn, DataColumnType, FluentDataGrid, StatusLevel",
        "",
        "columns = [",
        *cols_lines,
        "]",
        "records = [",
        '    {"id": 1, "name": "config.json", "size_kb": 12.5, "status": "ready"},',
        '    {"id": 2, "name": "map.pcd", "size_kb": 4280.0, "status": "syncing"},',
        '    {"id": 3, "name": "runtime.log", "size_kb": 88.0, "status": "error"},',
        "]",
        "grid = FluentDataGrid(",
        "    columns=columns,",
        "    records=records,",
        '    idField="id",',
        f"    checkable={bool(values['checkable'])!r},",
        f"    editable={bool(values['editable'])!r},",
        f"    showToolbar={bool(values['showToolbar'])!r},",
        f"    showFooter={bool(values['showFooter'])!r},",
        ")",
        f"grid.setAlternatingRowColors({bool(values['alternatingRowColors'])!r})",
        f"grid.setShowHorizontalGridLines({bool(values['showHorizontalGridLines'])!r})",
        f"grid.setShowVerticalGridLines({bool(values['showVerticalGridLines'])!r})",
        f"grid.setRowHeight({int(values['rowHeight'])!r})",
    ]
    flt = str(values["filterText"])
    if flt:
        lines.append(f"grid.setFilterText({flt!r})")
    return "\n".join(lines) + "\n"


def _data_grid_full(values: Mapping[str, Any]) -> str:
    snippet = _data_grid_snippet(values).strip()
    return (
        "import sys\n"
        "from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget\n"
        + "\n".join(f"{line}" for line in snippet.splitlines()[:1])
        + "\n\n"
        + "def main():\n"
        + "    app = QApplication.instance() or QApplication(sys.argv)\n"
        + "    win = QWidget()\n"
        + "    win.setWindowTitle('FluentDataGrid 示例')\n"
        + "    layout = QVBoxLayout(win)\n"
        + "\n".join(f"    {line}" if line else "" for line in snippet.splitlines()[2:])
        + "\n"
        + "    layout.addWidget(grid, 1)\n"
        + "    win.resize(780, 460)\n"
        + "    win.show()\n"
        + "    try:\n"
        + "        return app.exec()\n"
        + "    finally:\n"
        + "        win.close()\n"
        + "        win.deleteLater()\n"
        + "        app.processEvents()\n\n"
        + "if __name__ == '__main__':\n"
        + "    raise SystemExit(main())\n"
    )


FLUENT_DATA_GRID_SCHEMA = WidgetPropertySchema(
    entryId="fluent-data-grid",
    displayName="FluentDataGrid",
    description="实时切换数据网格的编辑/工具栏/底栏/行高/网格线/列显隐与筛选条件；修改 checkable 会安全重建并保留状态。",
    imports=("from qfluentwidgets import DataColumn, DataColumnType, FluentDataGrid, StatusLevel",),
    properties=(
        EditableProperty("checkable", "启用勾选列（需重建）", "bool", True, group="结构", description="构造参数：变更后重建实例并保留筛选与选中状态", requiresRebuild=True),
        EditableProperty("editable", "允许编辑", "bool", True, group="交互", description="是否允许双击编辑单元格"),
        EditableProperty("showToolbar", "显示工具栏", "bool", True, group="外观", description="控制顶部搜索与列配置工具栏显隐"),
        EditableProperty("showFooter", "显示底栏", "bool", True, group="外观", description="控制底部统计栏显隐"),
        EditableProperty("alternatingRowColors", "斑马纹", "bool", True, group="外观", description="交替行背景色"),
        EditableProperty("showHorizontalGridLines", "横向网格线", "bool", True, group="外观", description="显示行分隔线"),
        EditableProperty("showVerticalGridLines", "纵向网格线", "bool", False, group="外观", description="显示列分隔线"),
        EditableProperty("rowHeight", "行高", "int", 36, group="外观", description="数据行像素高度", minimum=24, maximum=72, step=2),
        EditableProperty("showSizeColumn", "显示大小列", "bool", True, group="列配置", description="切换 size_kb 列可见性"),
        EditableProperty("showStatusColumn", "显示状态列", "bool", True, group="列配置", description="切换 status 列可见性"),
        EditableProperty("filterText", "筛选文本", "text", "", group="交互", description="按关键词实时过滤可见行", maxLength=64),
    ),
    snippetBuilder=_data_grid_snippet,
    fullProgramBuilder=_data_grid_full,
)


# ---------------------------------------------------------------------------
# EChartsWidget (requires parent window & optional QtWebEngine dependency)
# ---------------------------------------------------------------------------
def build_echarts_option_from_props(values: Mapping[str, Any], *, is_dark: bool = False) -> Dict[str, Any]:
    """Build a type-safe ECharts option dict from validated property values."""
    fg = "#e6e6e6" if is_dark else "#262626"
    sub = "#a6a6a6" if is_dark else "#666666"
    line_c = "rgba(255,255,255,0.14)" if is_dark else "rgba(0,0,0,0.10)"
    accent = str(values.get("accentColor", "#2bd6e0" if is_dark else "#009faa"))
    chart_type = str(values.get("chartType", "bar"))
    series_entry: Dict[str, Any] = {
        "name": str(values.get("seriesName", "回归用例")),
        "type": chart_type,
        "data": [52, 70, 90, 103, 118, 122, 134],
        "itemStyle": {"color": accent},
    }
    if chart_type == "bar":
        series_entry["itemStyle"]["borderRadius"] = [4, 4, 0, 0]
    else:
        series_entry["smooth"] = True

    option: Dict[str, Any] = {
        "title": {
            "text": str(values.get("title", "Liber 组件月度示例趋势")),
            "left": "center",
            "textStyle": {"color": fg, "fontSize": 14},
        },
        "tooltip": {"show": bool(values.get("showTooltip", True)), "trigger": "axis"},
        "legend": {"show": bool(values.get("showLegend", False)), "top": 24, "textStyle": {"color": sub}},
        "grid": {"left": 48, "right": 24, "top": int(values.get("gridTop", 48)), "bottom": 36},
        "xAxis": {
            "type": "category",
            "data": ["M3", "M4", "M5", "M6", "M7", "M8", "M9"],
            "axisLabel": {"color": sub},
            "axisLine": {"lineStyle": {"color": line_c}},
        },
        "yAxis": {
            "type": "value",
            "axisLabel": {"color": sub},
            "splitLine": {"lineStyle": {"color": line_c}},
        },
        "series": [series_entry],
    }
    return option


def _echarts_snippet(values: Mapping[str, Any]) -> str:
    opt = build_echarts_option_from_props(values, is_dark=False)
    opt_literal = json.dumps(opt, ensure_ascii=False, indent=4).replace("true", "True").replace("false", "False").replace("null", "None")
    return (
        "# 可选依赖：PySide6-Addons (QtWebEngine) + numpy\n"
        "from qfluentwidgets.components.charts import ChartManager, EChartsWidget\n\n"
        "mgr = ChartManager()\n"
        "chart = EChartsWidget(parent_window)  # 需要宿主页/父窗口\n"
        f"option = {opt_literal}\n"
        'mgr.register_chart("gallery_demo", chart, option)\n'
        "chart.setOption(option)\n"
    )


def _echarts_full(values: Mapping[str, Any]) -> str:
    opt = build_echarts_option_from_props(values, is_dark=False)
    opt_literal = json.dumps(opt, ensure_ascii=False, indent=4).replace("true", "True").replace("false", "False").replace("null", "None")
    indented = "\n".join(f"    {line}" for line in opt_literal.splitlines())
    return (
        "# 可选依赖：pip install PySide6-Addons numpy\n"
        "import sys\n"
        "from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget\n"
        "from qfluentwidgets.components.charts import ChartManager, EChartsWidget\n"
        "from qfluentwidgets.components.charts import echarts_widget as _ec_mod\n\n"
        "def main():\n"
        "    app = QApplication.instance() or QApplication(sys.argv)\n"
        "    win = QWidget()\n"
        "    win.setWindowTitle('EChartsWidget 父窗口示例')\n"
        "    layout = QVBoxLayout(win)\n"
        "    if not getattr(_ec_mod, 'WEBENGINE_AVAILABLE', False):\n"
        "        layout.addWidget(QLabel('缺少 QtWebEngine 依赖，请安装 PySide6-Addons 与 numpy。'))\n"
        "        win.resize(520, 180)\n"
        "        win.show()\n"
        "        return app.exec()\n"
        "    mgr = ChartManager()\n"
        "    chart = EChartsWidget(win)\n"
        f"    option = {indented.lstrip()}\n"
        '    mgr.register_chart("gallery_demo", chart, option)\n'
        "    chart.setOption(option)\n"
        "    layout.addWidget(chart, 1)\n"
        "    win.resize(820, 520)\n"
        "    win.show()\n"
        "    return app.exec()\n\n"
        "if __name__ == '__main__':\n"
        "    raise SystemExit(main())\n"
    )


ECHARTS_SCHEMA = WidgetPropertySchema(
    entryId="echarts-chart",
    displayName="EChartsWidget / ChartManager",
    description="配置需父窗口托管的 ECharts 图表参数；挂载真实图表时即时更新，缺依赖时仍输出完整可降级程序。",
    imports=("from qfluentwidgets.components.charts import ChartManager, EChartsWidget",),
    optionalDep="PySide6-Addons + numpy (QtWebEngine)",
    requiresParentWindow=True,
    properties=(
        EditableProperty("title", "图表标题", "text", "Liber 组件月度示例趋势", group="图表", description="顶部居中标题", maxLength=60),
        EditableProperty("chartType", "图表类型", "enum", "bar", group="图表", description="切换柱状图或折线图", options=(("bar", "柱状图 (bar)"), ("line", "折线图 (line)"))),
        EditableProperty("seriesName", "系列名称", "text", "回归用例", group="数据", description="图例与提示框显示的系列名", maxLength=32, nonEmpty=True),
        EditableProperty("showTooltip", "显示提示框", "bool", True, group="交互", description="悬停时显示数值提示"),
        EditableProperty("showLegend", "显示图例", "bool", False, group="外观", description="显示顶部系列图例"),
        EditableProperty("gridTop", "上边距", "int", 48, group="外观", description="绘图区顶部像素留白", minimum=24, maximum=120, step=4),
        EditableProperty(
            "accentColor",
            "系列主色",
            "enum",
            "#009faa",
            group="外观",
            description="图表主系列配色",
            options=(
                ("#009faa", "默认青绿"),
                ("#0078d4", "Fluent 蓝"),
                ("#107c10", "森林绿"),
                ("#d83b01", "活力橙"),
                ("#744da9", "优雅紫"),
            ),
        ),
    ),
    snippetBuilder=_echarts_snippet,
    fullProgramBuilder=_echarts_full,
)


PROPERTY_SCHEMAS: Dict[str, WidgetPropertySchema] = {
    NUMBER_BOX_SCHEMA.entryId: NUMBER_BOX_SCHEMA,
    FLUENT_DATA_GRID_SCHEMA.entryId: FLUENT_DATA_GRID_SCHEMA,
    ECHARTS_SCHEMA.entryId: ECHARTS_SCHEMA,
}


def get_property_schema(entry_id: str) -> Optional[WidgetPropertySchema]:
    return PROPERTY_SCHEMAS.get(str(entry_id))


def generate_snippet(schema: WidgetPropertySchema, values: Mapping[str, Any]) -> str:
    """Generate type-safe snippet code from validated property values."""
    clean = _coerce_with_defaults(schema, values)
    if schema.snippetBuilder is None:
        return ""
    return schema.snippetBuilder(clean)


def generate_full_program(schema: WidgetPropertySchema, values: Mapping[str, Any]) -> str:
    """Generate complete runnable Python script including QApplication & host window."""
    clean = _coerce_with_defaults(schema, values)
    if schema.fullProgramBuilder is None:
        return generate_snippet(schema, clean)
    return schema.fullProgramBuilder(clean)


def _coerce_with_defaults(schema: WidgetPropertySchema, values: Mapping[str, Any]) -> Dict[str, Any]:
    merged = schema.defaults()
    for key, val in values.items():
        ok, norm, _err = validate_property_change(schema, merged, key, val)
        if ok:
            merged[key] = norm
    return merged
