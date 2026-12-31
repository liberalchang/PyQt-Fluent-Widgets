# coding:utf-8
"""Single source of truth for Liber Gallery and documentation site metadata.

IMPORTANT: This module must stay pure Python (no Qt, NumPy, Vispy, or WebEngine
imports at module level) so documentation sync scripts and minimal environments
can always import it safely.
"""

from typing import Dict, List, Optional, Tuple


def adaptive_nav_window_code(cls_name: str, var_name: str = "win") -> str:
    """Shared pure-Python snippet template for sidebar windows with adaptive navigation."""
    v = var_name
    return (
        "from PySide6.QtWidgets import QWidget\n"
        f"from fluentkit import {cls_name}, FluentIcon\n\n"
        f"{v} = {cls_name}(\n"
        "    autoExpandWidth=True,\n"
        "    autoResizeNavigation=True,\n"
        "    autoDetectContentMinimumWidth=True,\n"
        ")\n"
        f"{v}.resize(960, 620)\n"
        "overview = QWidget()\n"
        'overview.setObjectName("overviewInterface")\n'
        "overview.setMinimumWidth(560)\n"
        "detail = QWidget()\n"
        'detail.setObjectName("detailInterface")\n'
        f'{v}.addSubInterface(overview, FluentIcon.HOME, "概览")\n'
        f'{v}.addSubInterface(detail, FluentIcon.DOCUMENT, "自适应详情")\n'
        f"{v}.show()\n"
    )


CATEGORIES: List[Dict[str, str]] = [
    {"id": "input", "label": "输入", "pageId": "liber-input", "description": "数值、单位、路径、增强输入、颜色选择器与对话输入控件。"},
    {"id": "data", "label": "数据", "pageId": "liber-data", "description": "数据管理组合页、可排序表格、数据网格、属性表与表单。"},
    {"id": "navigation", "label": "导航", "pageId": "liber-navigation", "description": "顶部水平导航栏轻量模式、顶部导航窗口与菜单栏。"},
    {"id": "command", "label": "命令", "pageId": "liber-command", "description": "共享 QAction 的命令栏、变体命令栏、工具面板与命令面板。"},
    {"id": "windows", "label": "窗口", "pageId": "liber-windows", "description": "抽屉窗口、QML Hybrid 混合窗口与多形态窗口框架。"},
    {"id": "layout", "label": "布局", "pageId": "liber-layout", "description": "自适应布局、列表详情、停靠面板与分割器。"},
    {"id": "feedback", "label": "反馈", "pageId": "liber-feedback", "description": "状态视图、空态、骨架屏、状态徽标、标签与状态栏。"},
    {"id": "icons", "label": "图标", "pageId": "liber-icons", "description": "AntDesignIcon（600 个）、DrawIcon（9 个）与 FluentIcon 图标库浏览。"},
    {"id": "drawing", "label": "绘图", "pageId": "liber-drawing", "description": "三维场景查看器、图层与属性联动、视角辅助、测量与 Vispy 2D/3D/绘图。"},
    {"id": "charts", "label": "图表", "pageId": "liber-charts", "description": "ECharts 可视化与图表管理器（缺依赖时优雅提示）。"},
    {"id": "ai", "label": "AI", "pageId": "liber-ai", "description": "原生流式 AI 助手、WebEngine 流式对话、原生对话、工具调用、Diff、审批与引用。"},
]

CATEGORY_MAP: Dict[str, Dict[str, str]] = {c["id"]: c for c in CATEGORIES}


CATALOG: List[Dict[str, object]] = [
    # ---------------- 输入 ----------------
    {
        "id": "number-box",
        "title": "NumberBox",
        "category": "输入",
        "categoryId": "input",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "遵循 Fluent 设计的通用数值输入框，支持上下限、步进、小数位、越界夹取与键盘步进。",
        "module": "fluentkit.components.widgets.number_box",
        "importPath": "from fluentkit import NumberBox",
        "signature": "NumberBox(parent=None, *, value=0.0, minimum=0.0, maximum=100.0, step=1.0, decimals=0, clampOnOutOfRange=True)",
        "methods": "value(), setValue(v), minimum(), maximum(), setRange(lo, hi), setStep(step), setDecimals(n)",
        "signals": "valueChanged(float), editingFinished(), validationErrorChanged(str)",
        "previewFactory": "number_box",
        "screenshot": "assets/widgets/liber-input/number-box.png",
        "keywords": "input number spinbox 数值 输入 步进",
        "code": """from fluentkit import NumberBox

box = NumberBox(value=42, minimum=0, maximum=200, step=2, decimals=0)
box.valueChanged.connect(lambda v: print("value:", v))
""",
    },
    {
        "id": "unit-spin-box",
        "title": "UnitSpinBox",
        "category": "输入",
        "categoryId": "input",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "带单位切换与系数换算的数值输入控件，自动维护基准值 baseValue()，适合工程参数录入。",
        "module": "fluentkit.components.widgets.unit_spin_box",
        "importPath": "from fluentkit import UnitSpinBox",
        "signature": "UnitSpinBox(parent=None, *, value=0.0, unit='', units=None, minimum=0.0, maximum=100.0, decimals=2, convertOnUnitChange=True)",
        "methods": "value(), baseValue(), unit(), setUnit(u, convert=True), unitFactors()",
        "signals": "valueChanged(float), unitChanged(str)",
        "previewFactory": "unit_spin_box",
        "screenshot": "assets/widgets/liber-input/unit-spin-box.png",
        "keywords": "input unit spinbox 单位 换算 工程",
        "code": """from fluentkit import UnitSpinBox

spin = UnitSpinBox(
    value=12.5,
    units=[("mm", 1.0), ("cm", 10.0), ("m", 1000.0)],
    minimum=0.0,
    maximum=10000.0,
    decimals=3,
)
spin.unitChanged.connect(lambda u: print("unit:", u, "base:", spin.baseValue()))
""",
    },
    {
        "id": "path-picker",
        "title": "PathPicker",
        "category": "输入",
        "categoryId": "input",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "统一的文件/目录路径选择控件，支持文件过滤、存在性校验、清空按钮与可注入对话框处理器。",
        "module": "fluentkit.components.widgets.path_picker",
        "importPath": "from fluentkit import PathPicker, PathMode",
        "signature": "PathPicker(parent=None, *, mode=PathMode.FILE, path='', filter='', placeholder='', clearable=True, mustExist=None)",
        "methods": "path(), setPath(p), validate(), setMode(mode), clear()",
        "signals": "pathChanged(str), pathSubmitted(str), validationErrorChanged(str)",
        "previewFactory": "path_picker",
        "screenshot": "assets/widgets/liber-input/path-picker.png",
        "keywords": "input path file folder 路径 文件 选择",
        "code": """from fluentkit import PathPicker, PathMode

picker = PathPicker(
    mode=PathMode.FILE,
    filter="点云与模型 (*.pcd *.stl *.ply *.glb)",
    placeholder="请选择本地资源文件…",
)
picker.pathChanged.connect(lambda p: print("path:", p))
""",
    },
    {
        "id": "chat-input",
        "title": "ChatInput",
        "category": "输入",
        "categoryId": "input",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "AI 对话多行输入控件，支持 Enter/Ctrl+Enter 发送模式切换、字符上限、流式停止按钮与自动增高。",
        "module": "fluentkit.components.widgets.chat_input",
        "importPath": "from fluentkit import ChatInput, SendShortcutMode",
        "signature": "ChatInput(placeholder='输入消息…', parent=None, *, maxLength=4000, shortcutMode=SendShortcutMode.ENTER, minLines=1, maxLines=6)",
        "methods": "text(), setText(s), setStopping(bool), setShortcutMode(mode), clear()",
        "signals": "sendRequested(str), stopRequested()",
        "previewFactory": "chat_input",
        "screenshot": "assets/widgets/liber-input/chat-input.png",
        "keywords": "input chat ai prompt 对话 输入框 发送",
        "code": """from fluentkit import ChatInput, SendShortcutMode

inp = ChatInput(
    placeholder="输入问题，Enter 发送 / Shift+Enter 换行…",
    shortcutMode=SendShortcutMode.ENTER,
    maxLength=2000,
)
inp.sendRequested.connect(lambda text: print("send:", text))
""",
    },
    # ---------------- 数据 ----------------
    {
        "id": "file-manager-page",
        "title": "数据管理页（文件管理组合）",
        "category": "数据",
        "categoryId": "data",
        "origin": "custom",
        "extraDep": "",
        "isComposite": True,
        "isPriority": True,
        "summary": "按规划 3.1 验证的组合工作页：标题与总项数 + 主操作「新建」+ CommandBar 辅助命令 + FluentDataGrid 行高/斑马纹/分隔线/筛选/排序/多选 + 底部已选数与分页 + StateView 四态切换。",
        "module": "examples.liber_gallery.pages.file_manager_page",
        "importPath": "from examples.liber_gallery.pages.file_manager_page import FileManagerPage",
        "signature": "FileManagerPage(parent=None, *, totalItems=128, pageSize=20)",
        "methods": "setPage(page), createRecord(name, category), setViewMode(state), setGridRowHeight(px)",
        "signals": "recordCountChanged(int), selectionSummaryChanged(str)",
        "previewFactory": "file_manager_page",
        "screenshot": "assets/widgets/liber-data/file-manager-page.png",
        "keywords": "data file manager composite pagination filter 文件管理 分页 组合页 3.1",
        "code": """from examples.liber_gallery.pages.file_manager_page import FileManagerPage

page = FileManagerPage(totalItems=128, pageSize=20)
page.show()
""",
    },
    {
        "id": "sortable-table",
        "title": "SortableTableWidget",
        "category": "数据",
        "categoryId": "data",
        "origin": "enhanced",
        "extraDep": "",
        "isComposite": False,
        "isPriority": True,
        "summary": "修复 P0-01/P0-02/P1-01 后的可排序表格：完整保留 Item、UserRole、图标、勾选与稀疏行，支持降序/升序/恢复源顺序三态排序与批量更新。",
        "module": "fluentkit.components.widgets.table_view",
        "importPath": "from fluentkit import SortableTableWidget",
        "signature": "SortableTableWidget(parent=None)",
        "methods": "setRowCount(n), setColumnCount(n), setItem(r, c, item), setUpdatesEnabled(bool), beginBatchUpdate()/endBatchUpdate()",
        "signals": "cellChanged(int, int), itemSelectionChanged()",
        "previewFactory": "sortable_table",
        "screenshot": "assets/widgets/liber-data/sortable-table.png",
        "keywords": "data table sort userrole 可排序 表格 P0-01 优先控件",
        "code": """from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableWidgetItem
from fluentkit import SortableTableWidget

table = SortableTableWidget()
table.setColumnCount(3)
table.setHorizontalHeaderLabels(["名称", "大小(KB)", "状态"])
table.setRowCount(3)
item = QTableWidgetItem("config.json")
item.setData(Qt.UserRole, {"id": 101})
table.setItem(0, 0, item)
""",
    },
    {
        "id": "fluent-data-grid",
        "title": "FluentDataGrid",
        "category": "数据",
        "categoryId": "data",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "基于 Qt 模型/代理模型的数据网格，支持类型化排序筛选、列显隐配置、批量勾选、就地编辑、自定义委托、可配置行高/交替背景/分隔线以及加载空态。",
        "module": "fluentkit.components.widgets.data_grid",
        "importPath": "from fluentkit import FluentDataGrid, DataColumn, DataColumnType",
        "signature": "FluentDataGrid(columns=None, records=None, *, checkable=True, editable=True, idField=None, showToolbar=True, showFooter=True)",
        "methods": "setRecords(rows), setFilterText(q), setRowHeight(px), setAlternatingRowColors(bool), setShowHorizontalGridLines(bool), setShowVerticalGridLines(bool), showColumnConfigMenu()",
        "signals": "currentRecordChanged(object), checkedChanged(list), cellEdited(object, str, object, object)",
        "previewFactory": "fluent_data_grid",
        "screenshot": "assets/widgets/liber-data/fluent-data-grid.png",
        "keywords": "data grid model proxy filter sort 数据网格 表格 列设置",
        "code": """from fluentkit import FluentDataGrid, DataColumn, DataColumnType

columns = [
    DataColumn("name", "名称", DataColumnType.TEXT, stretch=True),
    DataColumn("size_kb", "大小", DataColumnType.NUMBER, unit="KB", decimals=1),
]
grid = FluentDataGrid(columns=columns, records=[{"id": 1, "name": "map.pcd", "size_kb": 4280.0}], idField="id")
grid.setRowHeight(40)
grid.setAlternatingRowColors(True)
""",
    },
    {
        "id": "property-grid",
        "title": "PropertyGrid",
        "category": "数据",
        "categoryId": "data",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "分组可折叠、可搜索的属性编辑器，支持文本/整数/浮点/单位/布尔/枚举/路径/自定义编辑器、默认值与修改计数标识。",
        "module": "fluentkit.components.widgets.property_grid",
        "importPath": "from fluentkit import PropertyGrid, PropertySpec, PropertyType",
        "signature": "PropertyGrid(properties=None, *, showSearch=True, searchPlaceholder='搜索属性名称…', parent=None)",
        "methods": "setProperties(specs), value(k), setValue(k, v), setDefault(k, v), resetProperty(k), resetAll(), setSearchText(q)",
        "signals": "valueChanged(str, object), unitChanged(str, str), propertyReset(str, object), modifiedChanged(str, bool)",
        "previewFactory": "property_grid",
        "screenshot": "assets/widgets/liber-data/property-grid.png",
        "keywords": "data property inspector grid 属性面板 编辑器",
        "code": """from fluentkit import PropertyGrid, PropertySpec, PropertyType

pg = PropertyGrid(properties=[
    PropertySpec("host", "主机地址", group="连接", valueType=PropertyType.TEXT, default="127.0.0.1"),
    PropertySpec("timeout", "超时", group="连接", valueType=PropertyType.FLOAT, default=5.0, unit="s"),
])
pg.valueChanged.connect(lambda k, v: print(k, v))
""",
    },
    {
        "id": "fluent-form",
        "title": "FluentForm",
        "category": "数据",
        "categoryId": "data",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "声明式表单容器，支持必填校验、就地错误提示、首个错误自动定位、条件显隐/必填联动以及一键重置。",
        "module": "fluentkit.components.widgets.fluent_form",
        "importPath": "from fluentkit import FluentForm, FormFieldSpec, FormFieldType",
        "signature": "FluentForm(fields=None, *, validateOnChange=False, revalidateInvalidOnChange=True, parent=None)",
        "methods": "validate(focusFirstError=True), values(), setValues(d), reset()",
        "signals": "fieldChanged(str, object), valuesChanged(dict), validationChanged(bool)",
        "previewFactory": "fluent_form",
        "screenshot": "assets/widgets/liber-data/fluent-form.png",
        "keywords": "data form validation 表单 校验 联动",
        "code": """from fluentkit import FluentForm, FormFieldSpec, FormFieldType

form = FluentForm(fields=[
    FormFieldSpec("name", "名称", FormFieldType.TEXT, required=True, placeholder="请输入名称"),
    FormFieldSpec("readonly", "只读", FormFieldType.BOOL, default=False),
    FormFieldSpec("reason", "原因", FormFieldType.TEXT, visibleWhen=lambda v: v.get("readonly"), requiredWhen=lambda v: v.get("readonly")),
])
ok = form.validate(focusFirstError=True)
""",
    },
    # ---------------- 导航 ----------------
    {
        "id": "top-navigation-bar",
        "title": "TopNavigationBar 轻量模式",
        "category": "导航",
        "categoryId": "navigation",
        "origin": "enhanced",
        "extraDep": "",
        "isComposite": False,
        "isPriority": True,
        "summary": "在既有卡片式（card）选中效果之外提供轻量模式（light）：以底部指示条为主、弱化选中背景；支持双阈值 setResponsiveWidth 响应式隐藏文字、图标提示与方向键焦距漫游。",
        "module": "fluentkit.components.navigation.top_navigation_bar",
        "importPath": "from fluentkit import TopNavigationBar, FluentIcon",
        "signature": "TopNavigationBar(parent=None, showReturnButton=False)",
        "methods": "addItem(key, icon, text), setCurrentItem(key), setItemStyle('card'|'light'), setResponsiveWidth(hideW, showW), setTextVisible(bool)",
        "signals": "returnButton.clicked",
        "previewFactory": "top_navigation_bar",
        "screenshot": "assets/widgets/liber-navigation/top-navigation-bar.png",
        "keywords": "navigation topbar light responsive 顶部导航 轻量 响应 优先控件",
        "code": """from fluentkit import TopNavigationBar, FluentIcon

nav = TopNavigationBar(showReturnButton=False)
nav.setItemStyle("light")  # 默认 'card' 保持不变
nav.setResponsiveWidth(760, 960)
nav.addItem("home", FluentIcon.HOME, "概览")
nav.addItem("data", FluentIcon.DOCUMENT, "数据")
nav.addItem("scene", FluentIcon.VIEW, "场景")
nav.setCurrentItem("home")
""",
    },
    # ---------------- 命令 ----------------
    {
        "id": "command-bar",
        "title": "CommandBar",
        "category": "命令",
        "categoryId": "command",
        "origin": "enhanced",
        "extraDep": "",
        "isComposite": False,
        "isPriority": True,
        "summary": "修复 P1-02 并升级响应式溢出优先级：同步 Qt QAction 注册与更多菜单、避免孤立分隔符，宽窗口显示图标与文字、窄窗口仅保留图标或收入溢出菜单。",
        "module": "fluentkit.components.widgets.command_bar",
        "importPath": "from fluentkit import CommandBar, Action, FluentIcon",
        "signature": "CommandBar(parent=None)",
        "methods": "addAction(action), addSeparator(), addHiddenAction(action), setToolButtonStyle(style), setSpacing(px)",
        "signals": "action.triggered",
        "previewFactory": "command_bar",
        "screenshot": "assets/widgets/liber-command/command-bar.png",
        "keywords": "command bar toolbar overflow action 命令栏 溢出 优先控件",
        "code": """from fluentkit import CommandBar, Action, FluentIcon

bar = CommandBar()
bar.addAction(Action(FluentIcon.ADD, "新建", triggered=lambda: print("new")))
bar.addAction(Action(FluentIcon.SAVE, "保存", triggered=lambda: print("save")))
bar.addSeparator()
bar.addHiddenAction(Action(FluentIcon.SETTING, "设置", triggered=lambda: print("setting")))
""",
    },
    {
        "id": "command-palette",
        "title": "CommandManager / CommandPalette",
        "category": "命令",
        "categoryId": "command",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "基于单一真实 QAction 同步菜单、工具栏、快捷键与搜索面板状态；CommandPalette 支持模糊搜索、最近使用与可用状态实时映射。",
        "module": "fluentkit.components.widgets.command_manager",
        "importPath": "from fluentkit import CommandManager, CommandPalette",
        "signature": "CommandManager(parent=None, *, maxRecent=10) / CommandPalette(commandManager=None, parent=None)",
        "methods": "registerAction(id, action, group=..., keywords=...), execute(id), openPalette(), showPalette(), executeCommand(id), executeCurrent()",
        "signals": "commandExecuted(str), recentChanged(list)",
        "previewFactory": "command_palette",
        "screenshot": "assets/widgets/liber-command/command-palette.png",
        "keywords": "command manager palette shortcut search 命令面板 快捷键",
        "code": """from PySide6.QtGui import QAction
from fluentkit import CommandManager, CommandPalette

mgr = CommandManager()
act = QAction("切换主题")
act.setShortcut("Ctrl+T")
mgr.registerAction("theme.toggle", act, group="视图", keywords=["theme", "dark"])
palette = CommandPalette(mgr)
palette.showPalette()
# 或直接通过管理器/面板执行：
mgr.execute("theme.toggle")
""",
    },
    # ---------------- 布局 ----------------
    {
        "id": "adaptive-layout",
        "title": "AdaptiveLayout / AdaptiveGridLayout",
        "category": "布局",
        "categoryId": "layout",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "按容器宽度断点在宽/中/窄三档间自动调整列数与排列方式，适合仪表盘卡片网格与响应式工作区。",
        "module": "fluentkit.components.layout.adaptive_layout",
        "importPath": "from fluentkit import AdaptiveLayout, AdaptiveGridLayout, AdaptivePanel",
        "signature": "AdaptiveGridLayout(parent=None, minItemWidth=200, maxItemWidth=None, breakpoints=None, equalRowHeight=True)",
        "methods": "addWidget(w), currentBreakpoint(), currentColumnCount(), columnCountForWidth(w)",
        "signals": "breakpointChanged(object), columnCountChanged(int)",
        "previewFactory": "adaptive_layout",
        "screenshot": "assets/widgets/liber-layout/adaptive-layout.png",
        "keywords": "layout adaptive grid responsive 自适应 响应式 布局",
        "code": """from fluentkit import AdaptiveGridLayout, CardWidget

grid = AdaptiveGridLayout(minItemWidth=160, equalRowHeight=True)
for i in range(6):
    grid.addWidget(CardWidget())
""",
    },
    {
        "id": "list-details-view",
        "title": "ListDetailsView",
        "category": "布局",
        "categoryId": "layout",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "经典主从视图：宽屏并排显示列表与详情，窄屏自动切为单页下钻，并保留当前选中项与滚动位置。",
        "module": "fluentkit.components.layout.list_details_view",
        "importPath": "from fluentkit import ListDetailsView",
        "signature": "ListDetailsView(parent=None, breakpoints=None, singlePaneMaxWidth=None, listWidth=None)",
        "methods": "setListWidget(w), setDetailWidget(w), showDetail(), showList(), hasDetailOpen()",
        "signals": "breakpointChanged(object), detailOpened(object)",
        "previewFactory": "list_details_view",
        "screenshot": "assets/widgets/liber-layout/list-details-view.png",
        "keywords": "layout list details master detail 列表 详情 主从",
        "code": """from PySide6.QtWidgets import QListWidget, QLabel
from fluentkit import ListDetailsView

view = ListDetailsView()
view.setListWidget(QListWidget())
view.setDetailWidget(QLabel("详情内容"))
""",
    },
    {
        "id": "fluent-dock-widget",
        "title": "FluentDockWidget",
        "category": "布局",
        "categoryId": "layout",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "适配 Fluent 主题与设计令牌的 QDockWidget，支持四向停靠、浮动、标签合并与默认布局恢复。",
        "module": "fluentkit.components.layout.fluent_dock_widget",
        "importPath": "from fluentkit import FluentDockWidget",
        "signature": "FluentDockWidget(title='', parent=None, objectName=None, widget=None, useCustomTitleBar=True)",
        "methods": "setWidget(w), setFloating(bool), toggleViewAction()",
        "signals": "dockLocationChanged(area), topLevelChanged(bool)",
        "previewFactory": "fluent_dock_widget",
        "screenshot": "assets/widgets/liber-layout/fluent-dock-widget.png",
        "keywords": "layout dock panel float 停靠 浮动 工作区",
        "code": """from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMainWindow, QLabel
from fluentkit import FluentDockWidget

win = QMainWindow()
dock = FluentDockWidget("属性", win, objectName="propDock", widget=QLabel("停靠内容"))
win.addDockWidget(Qt.RightDockWidgetArea, dock)
""",
    },
    # ---------------- 反馈 ----------------
    {
        "id": "state-feedback",
        "title": "StateView / EmptyState / Skeleton",
        "category": "反馈",
        "categoryId": "feedback",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "统一的数据状态容器：支持正常、加载中（Skeleton）、空态（EmptyState）、错误、离线与无权限六种状态无缝切换与重试回调。",
        "module": "fluentkit.components.widgets.state_view",
        "importPath": "from fluentkit import StateView, ViewState, EmptyState, Skeleton, SkeletonShape",
        "signature": "StateView(content=None, state=ViewState.CONTENT, parent=None)",
        "methods": "setState(state), configureState(state, title=..., description=...), setRetryCallback(fn)",
        "signals": "stateChanged(object), retryRequested()",
        "previewFactory": "state_feedback",
        "screenshot": "assets/widgets/liber-feedback/state-feedback.png",
        "keywords": "feedback state empty skeleton loading error 状态 空态 骨架屏 重试",
        "code": """from PySide6.QtWidgets import QLabel
from fluentkit import StateView, ViewState

sv = StateView(content=QLabel("数据内容"), state=ViewState.CONTENT)
sv.setState(ViewState.LOADING)
sv.setState(ViewState.EMPTY)
sv.setState(ViewState.ERROR)
""",
    },
    {
        "id": "status-indicators",
        "title": "StatusBadge / Tag / StatusBar",
        "category": "反馈",
        "categoryId": "feedback",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "轻量语义状态组件：StatusBadge（带圆点语义色）、Tag（支持可关闭/可勾选）与底部 StatusBar（持久消息 + 临时通知 + 自定义控件区）。",
        "module": "fluentkit.components.widgets.status_badge",
        "importPath": "from fluentkit import StatusBadge, StatusLevel, Tag, TagVariant, StatusBar",
        "signature": "StatusBadge(text='', level=StatusLevel.NEUTRAL) / Tag(text='', variant=TagVariant.NEUTRAL) / StatusBar(parent=None)",
        "methods": "setLevel(level), setVariant(v), showMessage(msg, timeoutMs), setPersistentMessage(msg), addWidget(w)",
        "signals": "tag.closed(), tag.toggled(bool)",
        "previewFactory": "status_indicators",
        "screenshot": "assets/widgets/liber-feedback/status-indicators.png",
        "keywords": "feedback badge tag statusbar 状态 徽标 标签 状态栏",
        "code": """from fluentkit import StatusBadge, StatusLevel, Tag, TagVariant, StatusBar

badge = StatusBadge("就绪", level=StatusLevel.SUCCESS, showDot=True)
tag = Tag("PCD", variant=TagVariant.INFO, closable=False)
bar = StatusBar()
bar.setPersistentMessage("就绪")
""",
    },
    # ---------------- 绘图 ----------------
    {
        "id": "scene-viewer-page",
        "title": "三维文件查看器（组合页）",
        "category": "绘图",
        "categoryId": "drawing",
        "origin": "custom",
        "extraDep": "可选 numpy / vispy / Pillow",
        "isComposite": True,
        "isPriority": True,
        "summary": "完整的工程工作区组合：CommandBar + LayerPanel + VispySceneView（无 vispy 自动降级）+ AxisIndicator / ViewCube / ScaleBar + MeasureTool + ScenePropertyPanel 三栏联动。",
        "module": "examples.liber_gallery.pages.scene_viewer_page",
        "importPath": "from examples.liber_gallery.pages.scene_viewer_page import SceneViewerPage",
        "signature": "SceneViewerPage(parent=None, *, autoLoadSamples=True)",
        "methods": "loadAllSamples(), resetSelectedMaterial(), runDemoMeasure(), cleanup()",
        "signals": "layersChanged, layerSelectionChanged(str)",
        "previewFactory": "scene_viewer_page",
        "screenshot": "assets/widgets/liber-drawing/scene-viewer-page.png",
        "keywords": "drawing 3d vispy scene viewer layer property measure 三维 查看器 组合页",
        "code": """from examples.liber_gallery.pages.scene_viewer_page import SceneViewerPage

viewer = SceneViewerPage(autoLoadSamples=True)
viewer.show()
""",
    },
    {
        "id": "scene-property-panel",
        "title": "ScenePropertyPanel / ScenePropertyBinder",
        "category": "绘图",
        "categoryId": "drawing",
        "origin": "custom",
        "extraDep": "可选 numpy / vispy",
        "isComposite": False,
        "isPriority": True,
        "summary": "基于 PropertyGrid 的三维图层属性检查器：只读展示来源、格式、坐标轴转换、状态警告、世界包围盒与尺寸；可编辑可见性、着色模式、单色、点大小及位置/旋转/缩放并即时写回更新包围盒。",
        "module": "fluentkit.components.vispy.scene_property_panel",
        "importPath": "from fluentkit import ScenePropertyPanel, ScenePropertyBinder",
        "signature": "ScenePropertyPanel(scene=None, parent=None, *, showSearch=True)",
        "methods": "bindScene(scene), unbind_scene(), activeLayerId(), refresh(), resetTransform(), resetMaterial(), fitActiveLayer(), shutdown()",
        "signals": "boundLayerChanged(str), propertyApplied(str, str, object)",
        "previewFactory": "scene_property_panel",
        "screenshot": "assets/widgets/liber-drawing/scene-property-panel.png",
        "keywords": "drawing vispy property inspector transform bounds 属性面板 联动 变换 包围盒",
        "code": """from fluentkit import VispySceneView, ScenePropertyPanel

scene = VispySceneView()
panel = ScenePropertyPanel(scene)
panel.propertyApplied.connect(lambda lid, key, val: print(lid, key, val))
""",
    },
    {
        "id": "scene-overlays-measure",
        "title": "LayerPanel / 视角辅助 / 测量工具",
        "category": "绘图",
        "categoryId": "drawing",
        "origin": "custom",
        "extraDep": "可选 numpy / vispy",
        "isComposite": False,
        "isPriority": False,
        "summary": "与 VispySceneView 双向同步的图层列表、坐标轴指示器 AxisIndicator、视角立方体 ViewCube、比例尺 ScaleBar 与测距工具 MeasureTool。",
        "module": "fluentkit.components.vispy",
        "importPath": "from fluentkit import LayerPanel, AxisIndicator, ViewCube, ScaleBar, MeasureTool",
        "signature": "LayerPanel(scene, parent=None) / AxisIndicator(scene) / ViewCube(scene) / ScaleBar(scene, unit='m') / MeasureTool(scene, unit='m')",
        "methods": "measureTool.add_point((x, y, z)), measureTool.clear(), layerPanel.unbind_scene()",
        "signals": "measureTool.measurementChanged(dict)",
        "previewFactory": "scene_overlays_measure",
        "screenshot": "assets/widgets/liber-drawing/scene-overlays-measure.png",
        "keywords": "drawing vispy layer axis viewcube scalebar measure 图层 视角 比例尺 测距",
        "code": """from fluentkit import VispySceneView, AxisIndicator, ViewCube, ScaleBar, MeasureTool

scene = VispySceneView()
axis = AxisIndicator(scene)
cube = ViewCube(scene)
scale = ScaleBar(scene, unit="m")
measure = MeasureTool(scene, unit="m")
measure.add_point((0, 0, 0))
measure.add_point((3, 4, 0))
""",
    },
    # ---------------- 图表 ----------------
    {
        "id": "echarts-chart",
        "title": "EChartsWidget / ChartManager",
        "category": "图表",
        "categoryId": "charts",
        "origin": "custom",
        "extraDep": "可选 PySide6-Addons (QtWebEngine) / numpy",
        "isComposite": False,
        "isPriority": False,
        "summary": "基于 QtWebEngine（PySide6-Addons）的 ECharts 图表组件与统一生命周期管理器 ChartManager（已修复 P2-01 注销信号泄漏）；缺失 WebEngine 或离屏环境下自动展示优雅降级提示。",
        "module": "fluentkit.components.charts",
        "importPath": "from fluentkit.components.charts import EChartsWidget, ChartManager",
        "signature": "EChartsWidget(parent) / ChartManager()",
        "methods": "setOption(opt), register_chart(id, chart, config, update_callback=None), update_chart(id, new_config), unregister_chart(id), reload_chart(id), get_chart_config(id)",
        "signals": "chartClicked(dict), pageReloaded(), chartReloaded(), dataUpdated(dict)",
        "previewFactory": "echarts_chart",
        "screenshot": "assets/widgets/liber-charts/echarts-chart.png",
        "keywords": "charts echarts webengine chartmanager echartswidgetstrict 图表 可视化",
        "code": """# 需要可选依赖：PySide6-Addons（提供 QtWebEngine）与 numpy
from PySide6.QtWidgets import QVBoxLayout, QWidget
from fluentkit.components.charts import EChartsWidget, ChartManager

config = {
    "title": {"text": "示例柱状图"},
    "tooltip": {"trigger": "axis"},
    "xAxis": {"type": "category", "data": ["M3", "M4", "M5", "M6", "M7", "M8", "M9"]},
    "yAxis": {"type": "value"},
    "series": [{"name": "用例数", "type": "bar", "data": [52, 70, 90, 103, 118, 122, 134]}],
}

host = QWidget()
layout = QVBoxLayout(host)
# EChartsWidget 必须传入有效的 QWidget 父对象（framelesskit 会调用 parent.window()）
chart = EChartsWidget(host)
layout.addWidget(chart)

manager = ChartManager(host)
manager.register_chart("demo", chart, config)
chart.setOption(config)

host.resize(800, 500)
host.show()
""",
    },
    # ---------------- AI ----------------
    {
        "id": "assistant-panel",
        "title": "AssistantPanel（模拟流式）",
        "category": "AI",
        "categoryId": "ai",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "无 WebEngine 依赖的原生桌面 AI 助手面板：内置建议卡片、消息流、流式输出/停止/失败重试、代码块复制与引用点击。",
        "module": "fluentkit.components.widgets.assistant_panel",
        "importPath": "from fluentkit import AssistantPanel, SuggestionItem, CitationItem",
        "signature": "AssistantPanel(parent=None, *, title='AI 助手', suggestions=(), shortcutMode=SendShortcutMode.ENTER)",
        "methods": "beginStream(prompt=...), appendStream(delta, msg_id=...), endStream(msg_id=...), addToolCall(...), addDiff(...), addApproval(...)",
        "signals": "sendRequested(str), stopRequested(), retryRequested(str), citationClicked(object)",
        "previewFactory": "assistant_panel",
        "screenshot": "assets/widgets/liber-ai/assistant-panel.png",
        "keywords": "ai assistant streaming chat 助手 流式 对话",
        "code": """from fluentkit import AssistantPanel, SuggestionItem

panel = AssistantPanel(
    title="AI 助手（模拟）",
    suggestions=[SuggestionItem("解释代码", "分析当前选中模块", "请解释 ScenePropertyPanel")],
)
msg_id = panel.beginStream(prompt="请解释 ScenePropertyPanel")
panel.appendStream("它基于 PropertyGrid 与 VispySceneView 双向联动。", msg_id=msg_id)
panel.endStream(msg_id=msg_id)
""",
    },
    {
        "id": "ai-cards-diff",
        "title": "ToolCallCard / DiffView / ApprovalCard / CitationView",
        "category": "AI",
        "categoryId": "ai",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "完整的 AI 协作卡片家族：工具调用状态卡片、统一/并排代码差异视图、人工审批确认卡片与引用来源列表。",
        "module": "fluentkit.components.widgets.ai_cards",
        "importPath": "from fluentkit import ToolCallCard, DiffView, ApprovalCard, CitationView, CitationItem",
        "signature": "ToolCallCard(toolName, status=...) / DiffView(diff_text='', mode=DiffViewMode.UNIFIED) / ApprovalCard(title, description='') / CitationView(citations=())",
        "methods": "toolCard.setStatus(st), diffView.setViewMode(mode), approvalCard.approve(), approvalCard.reject()",
        "signals": "approvalCard.decided(object, str), approvalCard.approved(), approvalCard.rejected(), citationView.citationActivated(int)",
        "previewFactory": "ai_cards_diff",
        "screenshot": "assets/widgets/liber-ai/ai-cards-diff.png",
        "keywords": "ai toolcall diff approval citation 工具调用 差异 审批 引用",
        "code": """from fluentkit import ToolCallCard, ToolCallStatus, DiffView, DiffViewMode, ApprovalCard, CitationView, CitationItem

tool = ToolCallCard("read_asset", status=ToolCallStatus.SUCCEEDED, durationMs=18)
diff_text = (
    "--- a/config.py\\n"
    "+++ b/config.py\\n"
    "@@ -1,2 +1,2 @@\\n"
    "-old_value = 1\\n"
    "+new_value = 2\\n"
)
diff = DiffView(diff_text, mode=DiffViewMode.UNIFIED)
approval = ApprovalCard("应用补丁", "将修改 1 个文件", diff=diff_text)
cites = CitationView([CitationItem(1, "规划文档", "docs/项目分析与开发规划.md")])
""",
    },
    # ---------------- 补齐增强与二开遗漏项 ----------------
    {
        "id": "enhanced-inputs",
        "title": "LabelLineEdit / ClickableSlider / ToolTipSlider",
        "category": "输入",
        "categoryId": "input",
        "origin": "enhanced",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "增强输入与滑动条：前后缀标签输入框 LabelLineEdit、支持点击跳转的 ClickableSlider 与带数值浮标提示的 ToolTipSlider。",
        "module": "fluentkit.components.widgets.line_edit",
        "importPath": "from fluentkit import LabelLineEdit, ClickableSlider, ToolTipSlider",
        "signature": "LabelLineEdit(parent=None, prefix=None, suffix=None) / ClickableSlider(orientation, parent=None) / ToolTipSlider(orientation=Qt.Horizontal, parent=None)",
        "methods": "setText(s), setRange(lo, hi), setValue(v), value()",
        "signals": "textChanged(str), valueChanged(int)",
        "previewFactory": "enhanced_inputs",
        "screenshot": "assets/widgets/liber-input/enhanced-inputs.png",
        "keywords": "input enhanced labellineedit clickableslider tooltipslider 前缀 后缀 滑动条 提示",
        "code": """from PySide6.QtCore import Qt
from fluentkit import LabelLineEdit, ClickableSlider, ToolTipSlider

edit = LabelLineEdit(prefix="https://", suffix=".com")
edit.setText("github")
s1 = ClickableSlider(Qt.Horizontal)
s2 = ToolTipSlider(Qt.Horizontal)
""",
    },
    {
        "id": "color-pickers",
        "title": "扩展颜色选择器 (Circle / Screen / Palette)",
        "category": "输入",
        "categoryId": "input",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "扩展颜色选择控件套件：CircleColorPicker 预设色环、ScreenColorPicker 屏幕吸管、ColorButton 颜色按钮、ColorPalette 调色板与 DropDownColorPalette。",
        "module": "fluentkit.components.dialog_box.circle_color_picker",
        "importPath": "from fluentkit import CircleColorPicker, ScreenColorPicker, ColorButton, ColorPalette, DropDownColorPalette",
        "signature": "CircleColorPicker(colors=None, parent=None) / ScreenColorPicker(color=Qt.white, parent=None) / ColorButton(color, title, parent=None)",
        "methods": "setColor(c), color()",
        "signals": "colorChanged(QColor)",
        "previewFactory": "color_pickers",
        "screenshot": "assets/widgets/liber-input/color-pickers.png",
        "keywords": "color picker circle screen palette button dropdown 颜色 选择器 吸管 调色板",
        "code": """from fluentkit import CircleColorPicker, ColorButton, ScreenColorPicker, ColorPalette, FluentIcon

btn = ColorButton("#009faa", "选择颜色", icon=FluentIcon.PALETTE)
circle = CircleColorPicker(["#009faa", "#0078d4", "#107c10", "#d83b01"])
circle.colorChanged.connect(lambda c: print("color:", c.name()))
""",
    },
    {
        "id": "top-navigation-window",
        "title": "TopNavigationFluentWindow",
        "category": "导航",
        "categoryId": "navigation",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "集成 TopNavigationBar 的顶部水平导航主窗口，同时内嵌展示 card 与 light 两种风格对比及独立窗口启动按钮。",
        "module": "fluentkit.window.fluent_window",
        "importPath": "from fluentkit import TopNavigationFluentWindow",
        "signature": "TopNavigationFluentWindow(parent=None, showReturnButton=False)",
        "methods": "addSubInterface(interface, icon, text, position=...)",
        "signals": "继承 FluentWindow",
        "previewFactory": "top_navigation_window",
        "screenshot": "assets/widgets/liber-navigation/top-navigation-window.png",
        "keywords": "window top navigation fluent 顶部 导航 窗口",
        "code": """from PySide6.QtWidgets import QWidget
from fluentkit import TopNavigationFluentWindow, FluentIcon

win = TopNavigationFluentWindow()
page = QWidget()
page.setObjectName("homePage")
win.addSubInterface(page, FluentIcon.HOME, "首页")
""",
    },
    {
        "id": "menu-bar",
        "title": "MenuBar / MenuBarItem",
        "category": "导航",
        "categoryId": "navigation",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "遵循 Fluent Design 的应用级顶部菜单栏，配合 RoundMenu 呈现文件、编辑、视图等下拉菜单。",
        "module": "fluentkit.components.widgets.menu_bar",
        "importPath": "from fluentkit import MenuBar, MenuBarItem",
        "signature": "MenuBar(parent=None) / MenuBarItem(text, menu=None, parent=None)",
        "methods": "addMenu(text, icon=None), addAction(action), addCheckableMenu(...)",
        "signals": "动作通过 RoundMenu / QAction triggered 触发",
        "previewFactory": "menu_bar",
        "screenshot": "assets/widgets/liber-navigation/menu-bar.png",
        "keywords": "menu menubar roundmenu 菜单栏 下拉菜单",
        "code": """from fluentkit import MenuBar, Action, FluentIcon

bar = MenuBar()
file_menu = bar.addMenu("文件(&F)", FluentIcon.FOLDER)
file_menu.addAction(Action(FluentIcon.SAVE, "保存"))
""",
    },
    {
        "id": "command-bar-variants",
        "title": "Vertical / Responsive / MovableCommandBar & Views",
        "category": "命令",
        "categoryId": "command",
        "origin": "enhanced",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "命令栏增强变体及 View 封装集：VerticalCommandBar / ResponsiveCommandBar / MovableCommandBar 及对应 *CommandBarView。",
        "module": "fluentkit.components.widgets.command_bar",
        "importPath": "from fluentkit import VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar",
        "signature": "VerticalCommandBar(parent=None) / ResponsiveCommandBar(parent=None) / MovableCommandBar(parent=None)",
        "methods": "addAction(action), addHiddenAction(action), addSeparator()",
        "signals": "通过 QAction triggered 触发",
        "previewFactory": "command_bar_variants",
        "screenshot": "assets/widgets/liber-command/command-bar-variants.png",
        "keywords": "commandbar commandbarview vertical responsive movable 命令栏 垂直 响应式 可拖拽",
        "code": """from fluentkit import VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, Action, FluentIcon

bar = ResponsiveCommandBar()
bar.addAction(Action(FluentIcon.ADD, "新建"))
bar.addAction(Action(FluentIcon.SAVE, "保存"))
""",
    },
    {
        "id": "tool-panel",
        "title": "VerticalToolPanel / ToolPanelViews",
        "category": "命令",
        "categoryId": "command",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "面向绘图与编辑器的紧凑工具栏面板：VerticalToolPanel、HorizontalToolPanelView、ScrollableToolPanelView 与 ResponsiveToolPanelView。",
        "module": "fluentkit.components.widgets.tool_panel",
        "importPath": "from fluentkit import VerticalToolPanel",
        "signature": "VerticalToolPanel(parent=None)",
        "methods": "addTool(data_dict), addSeparator(), addWidget(widget)",
        "signals": "工具按钮 clicked()",
        "previewFactory": "tool_panel",
        "screenshot": "assets/widgets/liber-command/tool-panel.png",
        "keywords": "tool panel vertical horizontal scrollable responsive 工具面板",
        "code": """from fluentkit import VerticalToolPanel, FluentIcon

panel = VerticalToolPanel()
panel.addTool({"icon": FluentIcon.EDIT, "tooltip": "绘制"})
panel.addTool({"icon": FluentIcon.ZOOM_IN, "tooltip": "放大"})
""",
    },
    {
        "id": "drawer-window",
        "title": "DrawerWindow / Drawer",
        "category": "窗口",
        "categoryId": "windows",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "支持左/右滑出抽屉面板的窗口容器组件，提供内嵌 Drawer 实时交互演示与独立 DrawerWindow 启动入口。",
        "module": "fluentkit.window.drawer_window",
        "importPath": "from fluentkit import DrawerWindow, Drawer",
        "signature": "DrawerWindow(parent=None) / Drawer(parent_container, direction)",
        "methods": "show_drawer(), hide_drawer()",
        "signals": "继承 QWidget / FluentWindow",
        "previewFactory": "drawer_window",
        "screenshot": "assets/widgets/liber-windows/drawer-window.png",
        "keywords": "drawer window 抽屉 侧边 窗口",
        "code": """from PySide6.QtWidgets import QWidget
from fluentkit import Drawer

container = QWidget()
drawer = Drawer(container, "left")
drawer.show_drawer()
""",
    },
    {
        "id": "hybrid-window",
        "title": "FluentHybridWindow / HybridSplashScreen",
        "category": "窗口",
        "categoryId": "windows",
        "origin": "custom",
        "extraDep": "需 QtQuick / QtQml（PySide6）",
        "isComposite": False,
        "isPriority": False,
        "summary": "基于 QML 标题栏/动效启动屏与 QWidget 内容页混合的桌面窗口框架（缺 QtQuick 时优雅降级）。",
        "module": "fluentkit.hybrid.fluent_hybrid_window",
        "importPath": "from fluentkit.hybrid import FluentHybridWindow, HybridSplashScreen",
        "signature": "FluentHybridWindow(parent=None) / HybridSplashScreen(parent=None)",
        "methods": "addSubInterface(...), show()",
        "signals": "继承 QWidget",
        "previewFactory": "hybrid_window",
        "screenshot": "assets/widgets/liber-windows/hybrid-window.png",
        "keywords": "hybrid qml window splash 混合 窗口 启动页",
        "code": """from fluentkit.hybrid import FluentHybridWindow

win = FluentHybridWindow()
win.resize(900, 600)
win.show()
""",
    },
    {
        "id": "fluent-splitter",
        "title": "FluentSplitter / DragOnlySplitter",
        "category": "布局",
        "categoryId": "layout",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "定制 Fluent 样式分割器：FluentSplitter 支持折叠按钮与主题化手柄，DragOnlySplitter 提供极简拖拽分隔线。",
        "module": "fluentkit.components.layout.splitter",
        "importPath": "from fluentkit import FluentSplitter, DragOnlySplitter",
        "signature": "FluentSplitter(orientation=Qt.Horizontal, parent=None) / DragOnlySplitter(orientation=Qt.Horizontal, parent=None)",
        "methods": "addWidget(w), setSizes(list), setOrientation(o)",
        "signals": "splitterMoved(int, int)",
        "previewFactory": "fluent_splitter",
        "screenshot": "assets/widgets/liber-layout/fluent-splitter.png",
        "keywords": "splitter fluent dragonly layout 分割器 布局 折叠",
        "code": """from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget
from fluentkit import FluentSplitter, DragOnlySplitter

sp = FluentSplitter(Qt.Horizontal)
sp.addWidget(QWidget())
sp.addWidget(QWidget())
""",
    },
    {
        "id": "extra-icons",
        "title": "AntDesignIcon / DrawIcon / FluentIcon",
        "category": "图标",
        "categoryId": "icons",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "统一图标浏览器：收录 AntDesignIcon（600 个）、DrawIcon（9 个）与 FluentIcon（174 个），支持分类切换、实时搜索、分页与点击复制枚举名。",
        "module": "fluentkit.common.icon",
        "importPath": "from fluentkit import AntDesignIcon, DrawIcon, FluentIcon",
        "signature": "AntDesignIcon.HOME / DrawIcon.LINE / FluentIcon.ADD",
        "methods": "icon(theme=Theme.AUTO), qicon(), render(painter, rect)",
        "signals": "ToolButton clicked() 复制枚举名",
        "previewFactory": "extra_icons",
        "screenshot": "assets/widgets/liber-icons/extra-icons.png",
        "keywords": "icon antdesign drawicon fluenticon 图标 浏览器 搜索 600",
        "code": """from fluentkit import AntDesignIcon, DrawIcon, FluentIcon, ToolButton

b1 = ToolButton(AntDesignIcon.HOME)
b2 = ToolButton(DrawIcon.LINE)
b3 = ToolButton(FluentIcon.ADD)
""",
    },
    {
        "id": "vispy-2d-3d-drawing",
        "title": "VispyWidget2D / 3D / DrawingView / DrawingViewWorkbench / InteractiveDrawingWidget",
        "category": "绘图",
        "categoryId": "drawing",
        "origin": "custom",
        "extraDep": "需 numpy + vispy（pip install -e \".[full]\"）",
        "isComposite": False,
        "isPriority": False,
        "summary": "基础 Vispy 二维/三维绘图与交互式画布套件，以多标签页聚合展示 2D 折线、3D 视口、DrawingViewWorkbench（含功能区域 Z 工具、空白画布从零绘制、路径自动建站/约束校验与正/反/双向方向、实时相机同步）、DrawingView 与 InteractiveDrawingWidget。",
        "module": "fluentkit.components.vispy",
        "importPath": "from fluentkit import VispyWidget2D, VispyWidget3D, DrawingView, InteractiveDrawingWidget",
        "signature": "VispyWidget2D(parent=None) / VispyWidget3D(parent=None, camera_mode='turntable') / DrawingViewWorkbench(parent=None, *, blank=False) / DrawingView(parent=None, scale_factor=0.05, grid_size=5000.0, grid_spacing=1.0, legacy_defaults=False) / InteractiveDrawingWidget(parent=None, scale_factor=1.0, origin_offset=(0.0, 0.0), grid_size=100.0, grid_spacing=10.0, show_coord_label=True)",
        "methods": "add_line(pos, color='white', width=1.0), add_polygon(pos, color='white', border_color=None), addRectangle(pos, size, style=None), addCircle(center, radius, style=None), addStation(x, y, name=''), addPath(start_station_id, end_station_id, direction='forward'), setPathDirection(path_id, direction), getPathDirection(path_id), setCoordLabelVisible(visible), isCoordLabelVisible()",
        "signals": "VispyWidget2D/3D: visualAdded(str), visualRemoved(str); InteractiveDrawingWidget: primitiveAdded(str), primitiveRemoved(str), selectionChanged(list), interactionModeChanged(InteractionMode), primitiveMoved(list, float, float), changeSetCommitted(object), constraintConflict(object), deleteBlocked(object)",
        "previewFactory": "vispy_2d_3d_drawing",
        "screenshot": "assets/widgets/liber-drawing/vispy-2d-3d-drawing.png",
        "keywords": "vispy 2d 3d drawing workbench blank zone station path direction camera interactive canvas 绘图 画布 工作台 空白画布 功能区域 站点 路径 方向 交互",
        "code": """import numpy as np
from fluentkit import VispyWidget2D

w2d = VispyWidget2D()
xs = np.linspace(0, 10, 100)
w2d.add_line(np.column_stack([xs, np.sin(xs)]), color="#009faa", width=2.0)
""",
    },
    {
        "id": "chat-streaming-web",
        "title": "StreamingChatView (WebEngine)",
        "category": "AI",
        "categoryId": "ai",
        "origin": "custom",
        "extraDep": "需 QtWebEngine（来自 PySide6-Addons）",
        "isComposite": False,
        "isPriority": False,
        "summary": "基于 QtWebEngine 的流式对话视图（Markdown / KaTeX / 代码高亮），在离屏或无 WebEngine 环境安全降级/手动挂载。",
        "module": "fluentkit.components.chat_web.streaming_chat_view",
        "importPath": "from fluentkit.components.chat_web import StreamingChatView",
        "signature": "StreamingChatView(parent=None)",
        "methods": "appendMessage(...), beginStream(...), appendStream(...), endStream(...), clear()",
        "signals": "actionRequested, copyRequested",
        "previewFactory": "chat_streaming_web",
        "screenshot": "assets/widgets/liber-ai/chat-streaming-web.png",
        "keywords": "chat streaming webengine markdown katex 流式 对话",
        "code": """from PySide6.QtWidgets import QWidget, QVBoxLayout
from fluentkit.components.chat_web import StreamingChatView

host = QWidget()
view = StreamingChatView(host)
QVBoxLayout(host).addWidget(view)
view.appendMessage("user", "你好")
""",
    },
    {
        "id": "chat-native",
        "title": "ChatConversationView / ChatMessageWidget / CodeBlockWidget / ChatBubble",
        "category": "AI",
        "categoryId": "ai",
        "origin": "custom",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "纯 Qt 原生对话组件家族（零 WebEngine 依赖）：多轮消息流、消息气泡与语法代码块。",
        "module": "fluentkit.components.widgets.chat",
        "importPath": "from fluentkit import ChatConversationView, ChatMessageWidget, CodeBlockWidget, ChatBubble, ChatRole",
        "signature": "ChatConversationView(parent=None) / CodeBlockWidget(language='', code='', parent=None) / ChatBubble(role, parent=None)",
        "methods": "addMessage(role, text_or_segments, avatar=None, show_actions=False)",
        "signals": "代码块复制与动作回调",
        "previewFactory": "chat_native",
        "screenshot": "assets/widgets/liber-ai/chat-native.png",
        "keywords": "chat native conversation bubble codeblock 原生 对话 气泡 代码块",
        "code": """from fluentkit import ChatConversationView, ChatRole

conv = ChatConversationView()
conv.addMessage(ChatRole.USER, "你好，演示原生对话")
conv.addMessage(ChatRole.ASSISTANT, "已渲染纯 Qt 对话消息。")
""",
    },
]


def get_catalog_entry(entry_id: str) -> Optional[Dict[str, object]]:
    for item in CATALOG:
        if item["id"] == entry_id:
            return item
    return None


def get_catalog_by_category(category_id: str) -> List[Dict[str, object]]:
    return [item for item in CATALOG if item["categoryId"] == category_id]


def category_label(category_id: str) -> str:
    if category_id == OFFICIAL_CATEGORY["id"]:
        return OFFICIAL_CATEGORY["label"]
    info = CATEGORY_MAP.get(category_id)
    return info["label"] if info else category_id


# ---------------- Upstream official Gallery demo pages ----------------
OFFICIAL_CATEGORY: Dict[str, str] = {
    "id": "official",
    "label": "官方控件",
    "pageId": "buttons",
    "description": "复用 examples/gallery 的 12 个上游官方示例页（含真实 ExampleCard 交互、QRC 资源与翻译）。",
}

OFFICIAL_DEMOS: List[Dict[str, object]] = [
    {
        "id": "official-basic-input",
        "title": "基础输入 (Basic Input)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方基础输入控件演示：各类按钮、复选框、单选框、下拉框、开关、滑动条与分隔按钮。",
        "module": "examples.gallery.app.view.basic_input_interface",
        "importPath": "from examples.gallery.app.view.basic_input_interface import BasicInputInterface",
        "signature": "BasicInputInterface(parent=None)",
        "methods": "addExampleCard(title, widget, sourcePath, stretch=0), scrollToCard(index)",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_basic_input",
        "screenshot": "",
        "keywords": "official 官方 button checkbox radio combobox switch slider 输入 按钮",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.basic_input_interface import BasicInputInterface

ensure_official_translators()
page = BasicInputInterface()
page.show()
""",
    },
    {
        "id": "official-date-time",
        "title": "日期与时间 (Date & Time)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方日期时间演示：CalendarPicker、DatePicker、ZhDatePicker 与 TimePicker。",
        "module": "examples.gallery.app.view.date_time_interface",
        "importPath": "from examples.gallery.app.view.date_time_interface import DateTimeInterface",
        "signature": "DateTimeInterface(parent=None)",
        "methods": "addExampleCard(title, widget, sourcePath, stretch=0)",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_date_time",
        "screenshot": "",
        "keywords": "official 官方 date time calendar picker 日期 时间 日历",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.date_time_interface import DateTimeInterface

ensure_official_translators()
page = DateTimeInterface()
page.show()
""",
    },
    {
        "id": "official-dialogs",
        "title": "弹窗与浮出 (Dialogs & Flyouts)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方弹窗与浮出演示：Dialog、MessageBox、自定义对话框、ColorDialog、TeachingTip 与 Flyout。",
        "module": "examples.gallery.app.view.dialog_interface",
        "importPath": "from examples.gallery.app.view.dialog_interface import DialogInterface",
        "signature": "DialogInterface(parent=None)",
        "methods": "showDialog(), showMessageDialog(), showCustomDialog(), showColorDialog()",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_dialogs",
        "screenshot": "",
        "keywords": "official 官方 dialog messagebox flyout teachingtip colordialog 弹窗 浮出",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.dialog_interface import DialogInterface

ensure_official_translators()
page = DialogInterface()
page.show()
""",
    },
    {
        "id": "official-icons",
        "title": "图标库 (Icons)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方 FluentIcon 图标浏览器，支持关键词检索与图标信息面板展示。",
        "module": "examples.gallery.app.view.icon_interface",
        "importPath": "from examples.gallery.app.view.icon_interface import IconInterface",
        "signature": "IconInterface(parent=None)",
        "methods": "addExampleCard(title, widget, sourcePath, stretch=0)",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_icons",
        "screenshot": "",
        "keywords": "official 官方 icon fluenticon 图标 搜索",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.icon_interface import IconInterface

ensure_official_translators()
page = IconInterface()
page.show()
""",
    },
    {
        "id": "official-layout",
        "title": "流式布局 (Layout)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方 FlowLayout 演示：支持无动画与带缓动动画的流式换行布局。",
        "module": "examples.gallery.app.view.layout_interface",
        "importPath": "from examples.gallery.app.view.layout_interface import LayoutInterface",
        "signature": "LayoutInterface(parent=None)",
        "methods": "createWidget(animation=False)",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_layout",
        "screenshot": "",
        "keywords": "official 官方 layout flowlayout 布局 流式",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.layout_interface import LayoutInterface

ensure_official_translators()
page = LayoutInterface()
page.show()
""",
    },
    {
        "id": "official-material",
        "title": "材质效果 (Material)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方 AcrylicLabel 亚克力模糊材质示例（依赖 QRC 图片资源）。",
        "module": "examples.gallery.app.view.material_interface",
        "importPath": "from examples.gallery.app.view.material_interface import MaterialInterface",
        "signature": "MaterialInterface(parent=None)",
        "methods": "onBlurRadiusChanged(radius)",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_material",
        "screenshot": "",
        "keywords": "official 官方 material acrylic 材质 亚克力",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.material_interface import MaterialInterface

ensure_official_translators()
page = MaterialInterface()
page.show()
""",
    },
    {
        "id": "official-menus",
        "title": "菜单与工具栏 (Menus & Toolbars)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方菜单与命令栏演示：RoundMenu、CommandBar、CommandBarView 与头像卡片菜单。",
        "module": "examples.gallery.app.view.menu_interface",
        "importPath": "from examples.gallery.app.view.menu_interface import MenuInterface",
        "signature": "MenuInterface(parent=None)",
        "methods": "createMenu(pos), createCommandBar()",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_menus",
        "screenshot": "",
        "keywords": "official 官方 menu roundmenu commandbar toolbar 菜单 工具栏",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.menu_interface import MenuInterface

ensure_official_translators()
page = MenuInterface()
page.show()
""",
    },
    {
        "id": "official-navigation",
        "title": "导航视图 (Navigation)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方导航控件演示：BreadcrumbBar、Pivot、SegmentedWidget 与 TabBar。",
        "module": "examples.gallery.app.view.navigation_view_interface",
        "importPath": "from examples.gallery.app.view.navigation_view_interface import NavigationViewInterface",
        "signature": "NavigationViewInterface(parent=None)",
        "methods": "createBreadcrumbBar()",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_navigation",
        "screenshot": "",
        "keywords": "official 官方 navigation breadcrumb pivot segmented tabbar 导航",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.navigation_view_interface import NavigationViewInterface

ensure_official_translators()
page = NavigationViewInterface()
page.show()
""",
    },
    {
        "id": "official-scroll",
        "title": "滚动区域 (Scrolling)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方滚动演示：ScrollArea、SmoothScrollArea、SingleDirectionScrollArea 与 PipsPager。",
        "module": "examples.gallery.app.view.scroll_interface",
        "importPath": "from examples.gallery.app.view.scroll_interface import ScrollInterface",
        "signature": "ScrollInterface(parent=None)",
        "methods": "addExampleCard(title, widget, sourcePath, stretch=0)",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_scroll",
        "screenshot": "",
        "keywords": "official 官方 scroll smooth pips pager 滚动 分页",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.scroll_interface import ScrollInterface

ensure_official_translators()
page = ScrollInterface()
page.show()
""",
    },
    {
        "id": "official-status-info",
        "title": "状态与信息 (Status & Info)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方状态反馈演示：ToolTip、StateToolTip、InfoBadge、InfoBar、ProgressBar 与 ProgressRing。",
        "module": "examples.gallery.app.view.status_info_interface",
        "importPath": "from examples.gallery.app.view.status_info_interface import StatusInfoInterface",
        "signature": "StatusInfoInterface(parent=None)",
        "methods": "createTopRightInfoBar(), createInfoBar(), onStateButtonClicked()",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_status_info",
        "screenshot": "",
        "keywords": "official 官方 status info badge infobar progress tooltip 状态 进度",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.status_info_interface import StatusInfoInterface

ensure_official_translators()
page = StatusInfoInterface()
page.show()
""",
    },
    {
        "id": "official-text",
        "title": "文本输入 (Text)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方文本控件演示：LineEdit、PasswordLineEdit、SearchLineEdit、SpinBox、DateEdit 与 TextEdit。",
        "module": "examples.gallery.app.view.text_interface",
        "importPath": "from examples.gallery.app.view.text_interface import TextInterface",
        "signature": "TextInterface(parent=None)",
        "methods": "addExampleCard(title, widget, sourcePath, stretch=0)",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_text",
        "screenshot": "",
        "keywords": "official 官方 text lineedit spinbox textedit search 文本 输入",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.text_interface import TextInterface

ensure_official_translators()
page = TextInterface()
page.show()
""",
    },
    {
        "id": "official-view",
        "title": "数据视图 (View)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方列表、树形、表格与 FlipView 轮播视图演示。",
        "module": "examples.gallery.app.view.view_interface",
        "importPath": "from examples.gallery.app.view.view_interface import ViewInterface",
        "signature": "ViewInterface(parent=None)",
        "methods": "addExampleCard(title, widget, sourcePath, stretch=0)",
        "signals": "继承 GalleryInterface / ScrollArea",
        "previewFactory": "official_view",
        "screenshot": "",
        "keywords": "official 官方 view list tree table flipview 列表 树 表格",
        "code": """from examples.liber_gallery.official_loader import ensure_official_translators
from examples.gallery.app.view.view_interface import ViewInterface

ensure_official_translators()
page = ViewInterface()
page.show()
""",
    },
    {
        "id": "official-windows",
        "title": "Fluent 窗口家族 (Windows)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方窗口框架：FluentWindow、SplitFluentWindow（支持可选 autoExpandWidth / autoResizeNavigation / autoDetectContentMinimumWidth，库默认 False，本示例默认开启）、MSFluentWindow 与 SplashScreen 启动页。",
        "module": "fluentkit.window",
        "importPath": "from fluentkit import FluentWindow, MSFluentWindow, SplitFluentWindow, SplashScreen",
        "signature": "FluentWindow(parent=None, showReturnButton=True, autoResizeNavigation=False, autoExpandWidth=False, autoDetectContentMinimumWidth=False) / MSFluentWindow(parent=None) / SplitFluentWindow(parent=None, autoResizeNavigation=False, autoExpandWidth=False, autoDetectContentMinimumWidth=False)",
        "methods": "addSubInterface(interface, icon, text, position=...)",
        "signals": "继承 QWidget",
        "previewFactory": "official_windows",
        "screenshot": "",
        "keywords": "official 官方 window fluentwindow msfluentwindow splitfluentwindow splashscreen autoExpandWidth autoResizeNavigation autoDetectContentMinimumWidth 自适应 窗口",
        "code": adaptive_nav_window_code("FluentWindow"),
    },
    {
        "id": "official-settings",
        "title": "设置卡片 (SettingCard 系列)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方设置页面组件：SettingCardGroup、Switch/ComboBox/Range/Color/Push/OptionsSettingCard（内存配置不写盘）。",
        "module": "fluentkit.components.settings",
        "importPath": "from fluentkit import SettingCardGroup, SwitchSettingCard, ComboBoxSettingCard, RangeSettingCard, ColorSettingCard, PushSettingCard, OptionsSettingCard",
        "signature": "SettingCardGroup(title, parent=None)",
        "methods": "addSettingCard(card)",
        "signals": "各卡片值变更信号",
        "previewFactory": "official_settings",
        "screenshot": "",
        "keywords": "official 官方 setting settingcard switch range color options 设置 卡片",
        "code": """from fluentkit import SettingCardGroup, SwitchSettingCard, ConfigItem, BoolValidator, FluentIcon

item = ConfigItem("Demo", "AutoSave", True, BoolValidator())
group = SettingCardGroup("常规")
group.addSettingCard(SwitchSettingCard(FluentIcon.SAVE, "自动保存", "示例开关", item, group))
""",
    },
    {
        "id": "official-media",
        "title": "多媒体播放 (MediaPlayer / VideoWidget)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "需 QtMultimedia（来自 PySide6-Addons）",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方多媒体控件：SimpleMediaPlayBar、StandardMediaPlayBar 与 VideoWidget（缺依赖时优雅降级）。",
        "module": "fluentkit.multimedia",
        "importPath": "from fluentkit.multimedia import SimpleMediaPlayBar, StandardMediaPlayBar, VideoWidget",
        "signature": "SimpleMediaPlayBar(parent=None) / StandardMediaPlayBar(parent=None) / VideoWidget(parent=None)",
        "methods": "play(), pause(), stop(), setVolume(v)",
        "signals": "继承 QWidget",
        "previewFactory": "official_media",
        "screenshot": "",
        "keywords": "official 官方 media video player playbar 多媒体 视频 播放",
        "code": """from fluentkit.multimedia import StandardMediaPlayBar, VideoWidget

bar = StandardMediaPlayBar()
video = VideoWidget()
""",
    },
    {
        "id": "official-labels-avatars",
        "title": "标签与头像 (Labels & Avatars)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "上游官方排版标签与图片展示：DisplayLabel、TitleLabel、SubtitleLabel、BodyLabel、HyperlinkLabel、AvatarWidget、ImageLabel 与 IconWidget。",
        "module": "fluentkit.components.widgets.label",
        "importPath": "from fluentkit import DisplayLabel, TitleLabel, BodyLabel, HyperlinkLabel, AvatarWidget, ImageLabel, IconWidget",
        "signature": "DisplayLabel(text, parent=None) / AvatarWidget(parent=None) / ImageLabel(parent=None)",
        "methods": "setImage(img), setRadius(r), setBorderRadius(tl, tr, br, bl)",
        "signals": "clicked()（AvatarWidget / HyperlinkLabel）",
        "previewFactory": "official_labels_avatars",
        "screenshot": "",
        "keywords": "official 官方 label display title body hyperlink avatar image icon 标签 头像 图片",
        "code": """from fluentkit import DisplayLabel, TitleLabel, BodyLabel, AvatarWidget, ImageLabel

title = TitleLabel("标题")
avatar = AvatarWidget()
avatar.setRadius(32)
""",
    },
    {
        "id": "official-supplement",
        "title": "官方控件补齐集 (Combo / Card / Nav / Acrylic)",
        "category": "官方控件",
        "categoryId": "official",
        "origin": "official",
        "extraDep": "",
        "isComposite": False,
        "isPriority": False,
        "summary": "补齐上游 12 个示例页未涵盖的官方控件：ModelComboBox、PlainTextEdit、TextBrowser、ElevatedCardWidget、HeaderCardWidget、AdaptiveFlowLayout、NavigationInterface、NavigationPanel、DotInfoBadge、IconInfoBadge、TransitionStackedWidget、SystemTrayMenu、FolderListDialog、AcrylicLineEdit、AcrylicComboBox 与 AcrylicMenu。",
        "module": "fluentkit.components",
        "importPath": "from fluentkit import ModelComboBox, ElevatedCardWidget, HeaderCardWidget, AdaptiveFlowLayout, NavigationInterface, NavigationPanel, DotInfoBadge, IconInfoBadge, SystemTrayMenu, TransitionStackedWidget, FolderListDialog",
        "signature": "多标签页交互演示（输入与卡片 / 布局与导航 / 徽标·过渡·菜单 / 亚克力材质）",
        "methods": "详见各控件 API 与 docs/site 官方控件文档",
        "signals": "详见各控件信号",
        "previewFactory": "official_supplement",
        "screenshot": "",
        "keywords": "official 官方 ModelComboBox PlainTextEdit TextBrowser ElevatedCardWidget HeaderCardWidget AdaptiveFlowLayout NavigationInterface NavigationPanel DotInfoBadge IconInfoBadge SystemTrayMenu TransitionStackedWidget FolderListDialog AcrylicMenu AcrylicLineEdit AcrylicComboBox",
        "code": """from fluentkit import ElevatedCardWidget, HeaderCardWidget, DotInfoBadge, InfoLevel, TransitionStackedWidget
from fluentkit.components.material import AcrylicLineEdit, AcrylicComboBox, AcrylicMenu

card = ElevatedCardWidget()
header = HeaderCardWidget()
header.setTitle("标题卡片")
badge = DotInfoBadge(level=InfoLevel.SUCCESS)
""",
    },
]

ALL_CATEGORIES: List[Dict[str, str]] = [OFFICIAL_CATEGORY, *CATEGORIES]
ALL_ENTRIES: List[Dict[str, object]] = [*CATALOG, *OFFICIAL_DEMOS]


def get_any_entry(entry_id: str) -> Optional[Dict[str, object]]:
    for item in ALL_ENTRIES:
        if item["id"] == entry_id:
            return item
    return None
