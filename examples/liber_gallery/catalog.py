# coding:utf-8
"""Single source of truth for Liber Gallery and documentation site metadata.

IMPORTANT: This module must stay pure Python (no Qt, NumPy, Vispy, or WebEngine
imports at module level) so documentation sync scripts and minimal environments
can always import it safely.
"""

from typing import Dict, List, Optional, Tuple


CATEGORIES: List[Dict[str, str]] = [
    {"id": "input", "label": "输入", "pageId": "liber-input", "description": "数值、单位、路径与对话输入控件。"},
    {"id": "data", "label": "数据", "pageId": "liber-data", "description": "数据管理组合页、可排序表格、数据网格、属性表与表单。"},
    {"id": "navigation", "label": "导航", "pageId": "liber-navigation", "description": "顶部水平导航栏轻量模式与响应式文字折叠。"},
    {"id": "command", "label": "命令", "pageId": "liber-command", "description": "共享 QAction 的命令栏、命令管理器与命令面板。"},
    {"id": "layout", "label": "布局", "pageId": "liber-layout", "description": "自适应布局、列表详情与停靠面板。"},
    {"id": "feedback", "label": "反馈", "pageId": "liber-feedback", "description": "状态视图、空态、骨架屏、状态徽标、标签与状态栏。"},
    {"id": "drawing", "label": "绘图", "pageId": "liber-drawing", "description": "三维场景查看器、图层与属性联动、视角辅助与测量。"},
    {"id": "charts", "label": "图表", "pageId": "liber-charts", "description": "ECharts 可视化与图表管理器（缺依赖时优雅提示）。"},
    {"id": "ai", "label": "AI", "pageId": "liber-ai", "description": "原生流式 AI 助手面板、工具调用、Diff、审批与引用。"},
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
        "module": "qfluentwidgets.components.widgets.number_box",
        "importPath": "from qfluentwidgets import NumberBox",
        "signature": "NumberBox(parent=None, *, value=0.0, minimum=0.0, maximum=100.0, step=1.0, decimals=0, clampOnOutOfRange=True)",
        "methods": "value(), setValue(v), minimum(), maximum(), setRange(lo, hi), setStep(step), setDecimals(n)",
        "signals": "valueChanged(float), editingFinished(), validationErrorChanged(str)",
        "previewFactory": "number_box",
        "screenshot": "assets/liber/number-box.png",
        "keywords": "input number spinbox 数值 输入 步进",
        "code": """from qfluentwidgets import NumberBox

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
        "module": "qfluentwidgets.components.widgets.unit_spin_box",
        "importPath": "from qfluentwidgets import UnitSpinBox",
        "signature": "UnitSpinBox(parent=None, *, value=0.0, unit='', units=None, minimum=0.0, maximum=100.0, decimals=2, convertOnUnitChange=True)",
        "methods": "value(), baseValue(), unit(), setUnit(u, convert=True), unitFactors()",
        "signals": "valueChanged(float), unitChanged(str)",
        "previewFactory": "unit_spin_box",
        "screenshot": "assets/liber/unit-spin-box.png",
        "keywords": "input unit spinbox 单位 换算 工程",
        "code": """from qfluentwidgets import UnitSpinBox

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
        "module": "qfluentwidgets.components.widgets.path_picker",
        "importPath": "from qfluentwidgets import PathPicker, PathMode",
        "signature": "PathPicker(parent=None, *, mode=PathMode.FILE, path='', filter='', placeholder='', clearable=True, mustExist=None)",
        "methods": "path(), setPath(p), validate(), setMode(mode), clear()",
        "signals": "pathChanged(str), pathSubmitted(str), validationErrorChanged(str)",
        "previewFactory": "path_picker",
        "screenshot": "assets/liber/path-picker.png",
        "keywords": "input path file folder 路径 文件 选择",
        "code": """from qfluentwidgets import PathPicker, PathMode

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
        "module": "qfluentwidgets.components.widgets.chat_input",
        "importPath": "from qfluentwidgets import ChatInput, SendShortcutMode",
        "signature": "ChatInput(placeholder='输入消息…', parent=None, *, maxLength=4000, shortcutMode=SendShortcutMode.ENTER, minLines=1, maxLines=6)",
        "methods": "text(), setText(s), setStopping(bool), setShortcutMode(mode), clear()",
        "signals": "sendRequested(str), stopRequested()",
        "previewFactory": "chat_input",
        "screenshot": "assets/liber/chat-input.png",
        "keywords": "input chat ai prompt 对话 输入框 发送",
        "code": """from qfluentwidgets import ChatInput, SendShortcutMode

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
        "screenshot": "assets/liber/file-manager-page.png",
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
        "module": "qfluentwidgets.components.widgets.table_view",
        "importPath": "from qfluentwidgets import SortableTableWidget",
        "signature": "SortableTableWidget(parent=None)",
        "methods": "setRowCount(n), setColumnCount(n), setItem(r, c, item), setUpdatesEnabled(bool), beginBatchUpdate()/endBatchUpdate()",
        "signals": "cellChanged(int, int), itemSelectionChanged()",
        "previewFactory": "sortable_table",
        "screenshot": "assets/liber/sortable-table.png",
        "keywords": "data table sort userrole 可排序 表格 P0-01 优先控件",
        "code": """from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableWidgetItem
from qfluentwidgets import SortableTableWidget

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
        "module": "qfluentwidgets.components.widgets.data_grid",
        "importPath": "from qfluentwidgets import FluentDataGrid, DataColumn, DataColumnType",
        "signature": "FluentDataGrid(columns=None, records=None, *, checkable=True, editable=True, idField=None, showToolbar=True, showFooter=True)",
        "methods": "setRecords(rows), setFilterText(q), setRowHeight(px), setAlternatingRowColors(bool), setShowHorizontalGridLines(bool), setShowVerticalGridLines(bool), showColumnConfigMenu()",
        "signals": "currentRecordChanged(object), checkedChanged(list), cellEdited(object, str, object, object)",
        "previewFactory": "fluent_data_grid",
        "screenshot": "assets/liber/fluent-data-grid.png",
        "keywords": "data grid model proxy filter sort 数据网格 表格 列设置",
        "code": """from qfluentwidgets import FluentDataGrid, DataColumn, DataColumnType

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
        "module": "qfluentwidgets.components.widgets.property_grid",
        "importPath": "from qfluentwidgets import PropertyGrid, PropertySpec, PropertyType",
        "signature": "PropertyGrid(properties=None, *, showSearch=True, searchPlaceholder='搜索属性名称…', parent=None)",
        "methods": "setProperties(specs), value(k), setValue(k, v), setDefault(k, v), resetProperty(k), resetAll(), setSearchText(q)",
        "signals": "valueChanged(str, object), unitChanged(str, str), propertyReset(str, object), modifiedChanged(str, bool)",
        "previewFactory": "property_grid",
        "screenshot": "assets/liber/property-grid.png",
        "keywords": "data property inspector grid 属性面板 编辑器",
        "code": """from qfluentwidgets import PropertyGrid, PropertySpec, PropertyType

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
        "module": "qfluentwidgets.components.widgets.fluent_form",
        "importPath": "from qfluentwidgets import FluentForm, FormFieldSpec, FormFieldType",
        "signature": "FluentForm(fields=None, *, validateOnChange=False, revalidateInvalidOnChange=True, parent=None)",
        "methods": "validate(focusFirstError=True), values(), setValues(d), reset()",
        "signals": "fieldChanged(str, object), valuesChanged(dict), validationChanged(bool)",
        "previewFactory": "fluent_form",
        "screenshot": "assets/liber/fluent-form.png",
        "keywords": "data form validation 表单 校验 联动",
        "code": """from qfluentwidgets import FluentForm, FormFieldSpec, FormFieldType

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
        "module": "qfluentwidgets.components.navigation.top_navigation_bar",
        "importPath": "from qfluentwidgets import TopNavigationBar, FluentIcon",
        "signature": "TopNavigationBar(parent=None, showReturnButton=False)",
        "methods": "addItem(key, icon, text), setCurrentItem(key), setItemStyle('card'|'light'), setResponsiveWidth(hideW, showW), setTextVisible(bool)",
        "signals": "returnButton.clicked",
        "previewFactory": "top_navigation_bar",
        "screenshot": "assets/liber/top-navigation-bar.png",
        "keywords": "navigation topbar light responsive 顶部导航 轻量 响应 优先控件",
        "code": """from qfluentwidgets import TopNavigationBar, FluentIcon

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
        "module": "qfluentwidgets.components.widgets.command_bar",
        "importPath": "from qfluentwidgets import CommandBar, Action, FluentIcon",
        "signature": "CommandBar(parent=None)",
        "methods": "addAction(action), addSeparator(), addHiddenAction(action), setToolButtonStyle(style), setSpacing(px)",
        "signals": "action.triggered",
        "previewFactory": "command_bar",
        "screenshot": "assets/liber/command-bar.png",
        "keywords": "command bar toolbar overflow action 命令栏 溢出 优先控件",
        "code": """from qfluentwidgets import CommandBar, Action, FluentIcon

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
        "module": "qfluentwidgets.components.widgets.command_manager / command_palette",
        "importPath": "from qfluentwidgets import CommandManager, CommandPalette",
        "signature": "CommandManager(parent=None, *, maxRecent=10) / CommandPalette(commandManager=None, parent=None)",
        "methods": "registerAction(id, action, group=..., keywords=...), execute(id), openPalette(), showPalette(), executeCommand(id), executeCurrent()",
        "signals": "commandExecuted(str), recentChanged(list)",
        "previewFactory": "command_palette",
        "screenshot": "assets/liber/command-palette.png",
        "keywords": "command manager palette shortcut search 命令面板 快捷键",
        "code": """from PySide6.QtGui import QAction
from qfluentwidgets import CommandManager, CommandPalette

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
        "module": "qfluentwidgets.components.layout.adaptive_layout",
        "importPath": "from qfluentwidgets import AdaptiveLayout, AdaptiveGridLayout, AdaptivePanel",
        "signature": "AdaptiveGridLayout(parent=None, minItemWidth=200, maxItemWidth=None, breakpoints=None, equalRowHeight=True)",
        "methods": "addWidget(w), currentBreakpoint(), currentColumnCount(), columnCountForWidth(w)",
        "signals": "breakpointChanged(object), columnCountChanged(int)",
        "previewFactory": "adaptive_layout",
        "screenshot": "assets/liber/adaptive-layout.png",
        "keywords": "layout adaptive grid responsive 自适应 响应式 布局",
        "code": """from qfluentwidgets import AdaptiveGridLayout, CardWidget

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
        "module": "qfluentwidgets.components.layout.list_details_view",
        "importPath": "from qfluentwidgets import ListDetailsView",
        "signature": "ListDetailsView(parent=None, breakpoints=None, singlePaneMaxWidth=None, listWidth=None)",
        "methods": "setListWidget(w), setDetailWidget(w), showDetail(), showList(), hasDetailOpen()",
        "signals": "breakpointChanged(object), detailOpened(object)",
        "previewFactory": "list_details_view",
        "screenshot": "assets/liber/list-details-view.png",
        "keywords": "layout list details master detail 列表 详情 主从",
        "code": """from PySide6.QtWidgets import QListWidget, QLabel
from qfluentwidgets import ListDetailsView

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
        "module": "qfluentwidgets.components.layout.dock_widget",
        "importPath": "from qfluentwidgets import FluentDockWidget",
        "signature": "FluentDockWidget(title='', parent=None, objectName=None, widget=None, useCustomTitleBar=True)",
        "methods": "setWidget(w), setFloating(bool), toggleViewAction()",
        "signals": "dockLocationChanged(area), topLevelChanged(bool)",
        "previewFactory": "fluent_dock_widget",
        "screenshot": "assets/liber/fluent-dock-widget.png",
        "keywords": "layout dock panel float 停靠 浮动 工作区",
        "code": """from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMainWindow, QLabel
from qfluentwidgets import FluentDockWidget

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
        "module": "qfluentwidgets.components.widgets.state_view / skeleton",
        "importPath": "from qfluentwidgets import StateView, ViewState, EmptyState, Skeleton, SkeletonShape",
        "signature": "StateView(content=None, state=ViewState.CONTENT, parent=None)",
        "methods": "setState(state), configureState(state, title=..., description=...), setRetryCallback(fn)",
        "signals": "stateChanged(object), retryRequested()",
        "previewFactory": "state_feedback",
        "screenshot": "assets/liber/state-feedback.png",
        "keywords": "feedback state empty skeleton loading error 状态 空态 骨架屏 重试",
        "code": """from PySide6.QtWidgets import QLabel
from qfluentwidgets import StateView, ViewState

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
        "module": "qfluentwidgets.components.widgets.status_badge / tag / status_bar",
        "importPath": "from qfluentwidgets import StatusBadge, StatusLevel, Tag, TagVariant, StatusBar",
        "signature": "StatusBadge(text='', level=StatusLevel.NEUTRAL) / Tag(text='', variant=TagVariant.NEUTRAL) / StatusBar(parent=None)",
        "methods": "setLevel(level), setVariant(v), showMessage(msg, timeoutMs), setPersistentMessage(msg), addWidget(w)",
        "signals": "tag.closed(), tag.toggled(bool)",
        "previewFactory": "status_indicators",
        "screenshot": "assets/liber/status-indicators.png",
        "keywords": "feedback badge tag statusbar 状态 徽标 标签 状态栏",
        "code": """from qfluentwidgets import StatusBadge, StatusLevel, Tag, TagVariant, StatusBar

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
        "screenshot": "assets/liber/scene-viewer-page.png",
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
        "module": "qfluentwidgets.components.vispy.scene_property_panel",
        "importPath": "from qfluentwidgets import ScenePropertyPanel, ScenePropertyBinder",
        "signature": "ScenePropertyPanel(scene=None, parent=None, *, showSearch=True)",
        "methods": "bindScene(scene), unbind_scene(), activeLayerId(), refresh(), resetTransform(), resetMaterial(), fitActiveLayer(), shutdown()",
        "signals": "boundLayerChanged(str), propertyApplied(str, str, object)",
        "previewFactory": "scene_property_panel",
        "screenshot": "assets/liber/scene-property-panel.png",
        "keywords": "drawing vispy property inspector transform bounds 属性面板 联动 变换 包围盒",
        "code": """from qfluentwidgets import VispySceneView, ScenePropertyPanel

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
        "module": "qfluentwidgets.components.vispy",
        "importPath": "from qfluentwidgets import LayerPanel, AxisIndicator, ViewCube, ScaleBar, MeasureTool",
        "signature": "LayerPanel(scene, parent=None) / AxisIndicator(scene) / ViewCube(scene) / ScaleBar(scene, unit='m') / MeasureTool(scene, unit='m')",
        "methods": "measureTool.add_point((x, y, z)), measureTool.clear(), layerPanel.unbind_scene()",
        "signals": "measureTool.measurementChanged(dict)",
        "previewFactory": "scene_overlays_measure",
        "screenshot": "assets/liber/scene-overlays-measure.png",
        "keywords": "drawing vispy layer axis viewcube scalebar measure 图层 视角 比例尺 测距",
        "code": """from qfluentwidgets import VispySceneView, AxisIndicator, ViewCube, ScaleBar, MeasureTool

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
        "module": "qfluentwidgets.components.charts",
        "importPath": "from qfluentwidgets.components.charts import EChartsWidget, ChartManager",
        "signature": "EChartsWidget(parent) / ChartManager()",
        "methods": "setOption(opt), register_chart(id, chart, config, update_callback=None), update_chart(id, new_config), unregister_chart(id), reload_chart(id), get_chart_config(id)",
        "signals": "chartClicked(dict), pageReloaded(), chartReloaded(), dataUpdated(dict)",
        "previewFactory": "echarts_chart",
        "screenshot": "assets/liber/echarts-chart.png",
        "keywords": "charts echarts webengine chartmanager 图表 可视化",
        "code": """# 需要可选依赖：PySide6-Addons（提供 QtWebEngine）与 numpy
from PySide6.QtWidgets import QVBoxLayout, QWidget
from qfluentwidgets.components.charts import EChartsWidget, ChartManager

config = {
    "title": {"text": "示例柱状图"},
    "tooltip": {"trigger": "axis"},
    "xAxis": {"type": "category", "data": ["M3", "M4", "M5", "M6", "M7", "M8", "M9"]},
    "yAxis": {"type": "value"},
    "series": [{"name": "用例数", "type": "bar", "data": [52, 70, 90, 103, 118, 122, 134]}],
}

host = QWidget()
layout = QVBoxLayout(host)
# EChartsWidget 必须传入有效的 QWidget 父对象（qframelesswindow 会调用 parent.window()）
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
        "module": "qfluentwidgets.components.widgets.assistant_panel",
        "importPath": "from qfluentwidgets import AssistantPanel, SuggestionItem, CitationItem",
        "signature": "AssistantPanel(parent=None, *, title='AI 助手', suggestions=(), shortcutMode=SendShortcutMode.ENTER)",
        "methods": "beginStream(prompt=...), appendStream(delta, msg_id=...), endStream(msg_id=...), addToolCall(...), addDiff(...), addApproval(...)",
        "signals": "sendRequested(str), stopRequested(), retryRequested(str), citationClicked(object)",
        "previewFactory": "assistant_panel",
        "screenshot": "assets/liber/assistant-panel.png",
        "keywords": "ai assistant streaming chat 助手 流式 对话",
        "code": """from qfluentwidgets import AssistantPanel, SuggestionItem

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
        "module": "qfluentwidgets.components.widgets.ai_cards / diff_view",
        "importPath": "from qfluentwidgets import ToolCallCard, DiffView, ApprovalCard, CitationView, CitationItem",
        "signature": "ToolCallCard(toolName, status=...) / DiffView(diff_text='', mode=DiffViewMode.UNIFIED) / ApprovalCard(title, description='') / CitationView(citations=())",
        "methods": "toolCard.setStatus(st), diffView.setViewMode(mode), approvalCard.approve(), approvalCard.reject()",
        "signals": "approvalCard.decided(object, str), approvalCard.approved(), approvalCard.rejected(), citationView.citationActivated(int)",
        "previewFactory": "ai_cards_diff",
        "screenshot": "assets/liber/ai-cards-diff.png",
        "keywords": "ai toolcall diff approval citation 工具调用 差异 审批 引用",
        "code": """from qfluentwidgets import ToolCallCard, ToolCallStatus, DiffView, DiffViewMode, ApprovalCard, CitationView, CitationItem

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
]

ALL_CATEGORIES: List[Dict[str, str]] = [OFFICIAL_CATEGORY, *CATEGORIES]
ALL_ENTRIES: List[Dict[str, object]] = [*CATALOG, *OFFICIAL_DEMOS]


def get_any_entry(entry_id: str) -> Optional[Dict[str, object]]:
    for item in ALL_ENTRIES:
        if item["id"] == entry_id:
            return item
    return None
