# coding:utf-8
"""Pure-Python split & M14-M16 extension specs for the 36 enhanced/custom Gallery entries.

IMPORTANT: This module MUST stay pure Python (no Qt, NumPy, Vispy, or WebEngine
imports at module level). It exports ``SPECS: dict[str, list[dict]]`` keyed by
original ``entryId`` from ``catalog.CATALOG``.

- Unsplit single-control and protected entries (``number-box``, ``fluent-data-grid``,
  ``echarts-chart``, etc.) are intentionally omitted so they keep their original
  ``itemId == entryId`` and preview factory.
- Entries augmented with M14-M16 runnable demo launchers keep a leading default
  row with ``targetKey == ""`` so the original ``itemId`` and factory stay intact.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .extended_items import extensions


SPECS: Dict[str, List[Dict[str, Any]]] = {
    # ---------------- 输入：enhanced-inputs (enhanced) ----------------
    "enhanced-inputs": [
        {
            "targetKey": "label-line-edit",
            "displayName": "LabelLineEdit",
            "typeId": "input",
            "kind": "control",
            "aliases": ["前后缀输入框", "标签输入框", "带前缀输入框"],
            "keywords": "input enhanced labellineedit lineedit prefix suffix 前缀 后缀 输入框",
            "summary": "带前缀和后缀标签区域的增强单行输入框，适合域名、端口、单位等固定格式录入。",
            "module": "qfluentwidgets.components.widgets.label_line_edit",
            "importPath": "from qfluentwidgets import LabelLineEdit",
            "signature": "LabelLineEdit(parent=None, prefix=None, suffix=None)",
            "methods": "text(), setText(s), setPlaceholderText(s), setPrefix(text), setSuffix(text), setLabel(text)",
            "signals": "textChanged(str), editingFinished()",
            "code": """from qfluentwidgets import LabelLineEdit

edit = LabelLineEdit(prefix="https://", suffix=".com")
edit.setPlaceholderText("输入域名")
edit.setText("github")
edit.textChanged.connect(lambda t: print("text:", t))
""",
        },
        {
            "targetKey": "clickable-slider",
            "displayName": "ClickableSlider",
            "typeId": "input",
            "kind": "control",
            "aliases": ["可点击跳转滑动条", "点击定位滑块"],
            "keywords": "input enhanced clickableslider slider jump 滑动条 滑块 点击跳转",
            "summary": "增强滑动条，点击轨道任意位置可直接跳转到对应数值，减少拖动操作成本。",
            "module": "qfluentwidgets.components.widgets.slider",
            "importPath": "from qfluentwidgets import ClickableSlider",
            "signature": "ClickableSlider(orientation=Qt.Horizontal, parent=None)",
            "methods": "value(), setValue(v), setRange(lo, hi), setSingleStep(step)",
            "signals": "valueChanged(int), sliderMoved(int)",
            "code": """from PySide6.QtCore import Qt
from qfluentwidgets import ClickableSlider

slider = ClickableSlider(Qt.Horizontal)
slider.setRange(0, 100)
slider.setValue(35)
slider.valueChanged.connect(lambda v: print("value:", v))
""",
        },
        {
            "targetKey": "tool-tip-slider",
            "displayName": "ToolTipSlider",
            "typeId": "input",
            "kind": "control",
            "aliases": ["提示浮标滑动条", "带数值提示滑块"],
            "keywords": "input enhanced tooltipslider slider tooltip 滑动条 滑块 浮标 提示",
            "summary": "在拖动与悬停时跟随显示当前数值气泡的增强滑动条。",
            "module": "qfluentwidgets.components.widgets.slider",
            "importPath": "from qfluentwidgets import ToolTipSlider",
            "signature": "ToolTipSlider(orientation=Qt.Horizontal, parent=None)",
            "methods": "value(), setValue(v), setRange(lo, hi)",
            "signals": "valueChanged(int), sliderMoved(int)",
            "code": """from PySide6.QtCore import Qt
from qfluentwidgets import ToolTipSlider

slider = ToolTipSlider(Qt.Horizontal)
slider.setRange(0, 100)
slider.setValue(60)
slider.valueChanged.connect(lambda v: print("value:", v))
""",
        },
    ],
    # ---------------- 输入：color-pickers (custom) ----------------
    "color-pickers": [
        {
            "targetKey": "circle-color-picker",
            "displayName": "CircleColorPicker",
            "typeId": "input",
            "kind": "control",
            "aliases": ["预设色环选择器", "圆形颜色选择"],
            "keywords": "color picker circle preset 颜色 色环 预设",
            "summary": "基于预设色板圆点的轻量颜色选择器，点击即可切换并派发 QColor。",
            "module": "qfluentwidgets.components.dialog_box.circle_color_picker",
            "importPath": "from qfluentwidgets import CircleColorPicker",
            "signature": "CircleColorPicker(colors=None, parent=None)",
            "methods": "color(), setColor(c)",
            "signals": "colorChanged(QColor)",
            "code": """from qfluentwidgets import CircleColorPicker

picker = CircleColorPicker(["#009faa", "#0078d4", "#107c10", "#d83b01", "#744da9"])
picker.colorChanged.connect(lambda c: print("color:", c.name()))
""",
        },
        {
            "targetKey": "color-button",
            "displayName": "ColorButton",
            "typeId": "input",
            "kind": "control",
            "aliases": ["颜色按钮", "取色按钮"],
            "keywords": "color button picker 颜色按钮 取色",
            "summary": "带颜色预览块与弹窗拾色器的 Fluent 按钮组件。",
            "module": "qfluentwidgets.components.dialog_box.color_picker_button",
            "importPath": "from qfluentwidgets import ColorButton, FluentIcon",
            "signature": "ColorButton(color, title, parent=None, icon=None, showPreview=True, customColors=None)",
            "methods": "color(), setColor(c)",
            "signals": "colorChanged(QColor)",
            "code": """from qfluentwidgets import ColorButton, FluentIcon

btn = ColorButton("#009faa", "选择主色调", icon=FluentIcon.PALETTE)
btn.colorChanged.connect(lambda c: print("color:", c.name()))
""",
        },
        {
            "targetKey": "screen-color-picker",
            "displayName": "ScreenColorPicker",
            "typeId": "input",
            "kind": "control",
            "aliases": ["屏幕吸管", "吸管取色器"],
            "keywords": "color screen picker eyedropper 屏幕 吸管 取色",
            "summary": "支持从屏幕任意像素采集颜色的吸管取色控件。",
            "module": "qfluentwidgets.components.dialog_box.screen_color_picker",
            "importPath": "from qfluentwidgets import ScreenColorPicker",
            "signature": "ScreenColorPicker(color=Qt.white, parent=None)",
            "methods": "setColor(c), startPicking()",
            "signals": "colorChanged(QColor)",
            "code": """from PySide6.QtGui import QColor
from qfluentwidgets import ScreenColorPicker

picker = ScreenColorPicker(QColor("#0078d4"))
picker.colorChanged.connect(lambda c: print("picked:", c.name()))
""",
        },
        {
            "targetKey": "color-palette",
            "displayName": "ColorPalette",
            "typeId": "input",
            "kind": "control",
            "aliases": ["调色板", "颜色面板"],
            "keywords": "color palette swatch 调色板 颜色面板",
            "summary": "内嵌展示主题色与自定义色块的调色板控件。",
            "module": "qfluentwidgets.components.dialog_box.color_palette",
            "importPath": "from qfluentwidgets import ColorPalette",
            "signature": "ColorPalette(customColors=None, parent=None)",
            "methods": "setAutoColor(color), addWidget(widget)",
            "signals": "colorSelected(QColor), customColorsChanged(list)",
            "code": """from qfluentwidgets import ColorPalette

palette = ColorPalette()
palette.colorSelected.connect(lambda c: print("color:", c.name()))
""",
        },
        {
            "targetKey": "drop-down-color-palette",
            "displayName": "DropDownColorPalette",
            "typeId": "input",
            "kind": "control",
            "aliases": ["下拉调色板", "下拉颜色选择"],
            "keywords": "color dropdown palette 下拉 调色板 颜色",
            "summary": "以工具按钮形式展开的下拉调色板控件，适合工具栏内紧致布局。",
            "module": "qfluentwidgets.components.dialog_box.color_palette",
            "importPath": "from qfluentwidgets import DropDownColorPalette, FluentIcon",
            "signature": "DropDownColorPalette(icon, parent=None)",
            "methods": "showFlyout()",
            "signals": "colorSelected(QColor)",
            "code": """from qfluentwidgets import DropDownColorPalette, FluentIcon

btn = DropDownColorPalette(FluentIcon.BRUSH)
btn.colorSelected.connect(lambda c: print("color:", c.name()))
""",
        },
    ],
    # ---------------- 数据：file-manager-page + M14 分页数据工作区 ----------------
    "file-manager-page": [
        {
            "targetKey": "",
            "displayName": "文件管理页",
            "typeId": "data",
            "kind": "composite",
            "aliases": [
                "文件管理页",
                "数据管理组合页",
                "数据管理页",
                "文件管理组合",
                "数据管理页（文件管理组合）",
            ],
            "keywords": "data file manager composite pagination filter 文件管理 分页 组合页 3.1 数据管理 数据管理页 文件管理页 文件管理组合 数据管理组合页",
            "summary": "文件管理组合工作页：标题与总项数、主操作「新建」、CommandBar 辅助命令、FluentDataGrid 数据表格（行高/斑马纹/分隔线/筛选/排序/多选）、底部已选数与分页，以及 StateView 四态切换。",
            "module": "examples.liber_gallery.pages.file_manager_page",
            "importPath": "from examples.liber_gallery.pages.file_manager_page import FileManagerPage",
            "signature": "FileManagerPage(parent=None, *, totalItems=128, pageSize=20)",
            "methods": "setPage(page), createRecord(name, category), setViewMode(state), setGridRowHeight(px)",
            "signals": "recordCountChanged(int), selectionSummaryChanged(str)",
            "code": """from examples.liber_gallery.pages.file_manager_page import FileManagerPage

page = FileManagerPage(totalItems=128, pageSize=20)
page.show()
""",
        },
        {
            "targetKey": "paged-data-workspace",
            "displayName": "分页数据工作区 (M14)",
            "typeId": "data",
            "kind": "composite",
            "aliases": [
                "M14 数据工作区",
                "PagedDataSource",
                "FilterBuilder",
                "PropertyInspector",
                "FluentTreeGrid",
                "VirtualListView",
                "FrozenColumnTableView",
            ],
            "keywords": "m14 data workspace paged async filter treegrid virtual list frozen grouping 分页 数据工作区 树网格 虚拟列表 冻结列",
            "summary": "M14 数据工作区按需演示入口：复用 10 万条异步分页 MockPagedDataSource + FilterBuilder + 多选 PropertyInspector + 懒加载树网格 + 虚拟列表 + 冻结列分组。",
            "module": "examples.data_workspace.m14_data_workspace_demo",
            "importPath": "from examples.data_workspace.m14_data_workspace_demo import build_demo_window",
            "signature": "build_demo_window() -> QWidget",
            "methods": "attachDataSource(source, pageSize=100, showFilterBuilder=True), inspectObjects(selected)",
            "signals": "通过 FileManagerPage / FluentDataGrid / PropertyInspector 信号联动",
            "code": """from examples.data_workspace.m14_data_workspace_demo import build_demo_window

win = build_demo_window()
win.show()
""",
        },
    ],
    # ---------------- 布局：adaptive-layout (custom) ----------------
    "adaptive-layout": [
        {
            "targetKey": "adaptive-layout",
            "displayName": "AdaptiveLayout",
            "typeId": "layout",
            "kind": "control",
            "aliases": ["自适应布局", "断点响应式布局"],
            "keywords": "layout adaptive responsive breakpoint 自适应 响应式 断点 布局",
            "summary": "根据容器宽度在宽/中/窄断点间自动切换方向或排列规则的自适应容器布局。",
            "module": "qfluentwidgets.components.layout.adaptive_layout",
            "importPath": "from qfluentwidgets import AdaptiveLayout",
            "signature": "AdaptiveLayout(parent=None, breakpoints=None, isTight=True)",
            "methods": "addWidget(w), currentBreakpoint(), setBreakpoints(bp)",
            "signals": "breakpointChanged(object)",
            "code": """from PySide6.QtWidgets import QWidget, QLabel
from qfluentwidgets import AdaptiveLayout, CardWidget

host = QWidget()
layout = AdaptiveLayout(host)
for i in range(4):
    card = CardWidget(host)
    layout.addWidget(card)
""",
        },
        {
            "targetKey": "adaptive-grid-layout",
            "displayName": "AdaptiveGridLayout",
            "typeId": "layout",
            "kind": "control",
            "aliases": ["自适应网格布局", "等高卡片网格"],
            "keywords": "layout adaptive grid responsive equal height 自适应 网格 卡片 布局",
            "summary": "按最小/最大卡片宽度与断点自动计算列数的响应式网格布局，支持等高行排列。",
            "module": "qfluentwidgets.components.layout.adaptive_layout",
            "importPath": "from qfluentwidgets import AdaptiveGridLayout, CardWidget",
            "signature": "AdaptiveGridLayout(parent=None, minItemWidth=200, maxItemWidth=None, breakpoints=None, isTight=True, equalRowHeight=True)",
            "methods": "addWidget(w), currentBreakpoint(), currentColumnCount(), columnCountForWidth(w)",
            "signals": "breakpointChanged(object), columnCountChanged(int)",
            "code": """from qfluentwidgets import AdaptiveGridLayout, CardWidget

grid = AdaptiveGridLayout(minItemWidth=160, equalRowHeight=True)
for i in range(6):
    grid.addWidget(CardWidget())
""",
        },
        {
            "targetKey": "adaptive-panel",
            "displayName": "AdaptivePanel",
            "typeId": "layout",
            "kind": "control",
            "aliases": ["自适应侧面板", "响应式抽屉面板"],
            "keywords": "layout adaptive panel drawer contract 自适应 面板 抽屉 侧边",
            "summary": "宽屏展开侧栏、中屏收缩、窄屏自动折叠为抽屉的响应式双区面板。",
            "module": "qfluentwidgets.components.layout._adaptive_layout.panel",
            "importPath": "from qfluentwidgets import AdaptivePanel",
            "signature": "AdaptivePanel(parent=None, panelTitle='面板', panelSide='right', breakpoints=None, expandedPanelWidth=320, mediumPanelWidth=240, drawerWidth=300)",
            "methods": "setContentWidget(w), setPanelWidget(w), openPanel(), closePanel(), togglePanel(), breakpoint(), panelMode()",
            "signals": "breakpointChanged(object), panelModeChanged(object), panelOpenChanged(bool), panelCollapsedChanged(bool)",
            "code": """from PySide6.QtWidgets import QLabel
from qfluentwidgets import AdaptivePanel

panel = AdaptivePanel(panelTitle="属性面板", panelSide="right")
panel.setContentWidget(QLabel("主内容区"))
panel.setPanelWidget(QLabel("自适应侧面板"))
""",
        },
    ],
    # ---------------- 布局：fluent-dock-widget + M14 多文档工作区 ----------------
    "fluent-dock-widget": [
        {
            "targetKey": "",
            "displayName": "FluentDockWidget",
            "typeId": "layout",
            "kind": "control",
            "aliases": ["停靠面板", "Dock"],
            "keywords": "layout dock panel float 停靠 浮动 工作区",
            "summary": "适配 Fluent 主题与设计令牌的 QDockWidget，支持四向停靠、浮动、标签合并与默认布局恢复。",
            "module": "qfluentwidgets.components.layout.fluent_dock_widget",
            "importPath": "from qfluentwidgets import FluentDockWidget",
            "signature": "FluentDockWidget(title='', parent=None, objectName=None, widget=None, useCustomTitleBar=True)",
            "methods": "setWidget(w), setFloating(bool), toggleViewAction()",
            "signals": "dockLocationChanged(area), topLevelChanged(bool)",
            "code": """from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMainWindow, QLabel
from qfluentwidgets import FluentDockWidget

win = QMainWindow()
dock = FluentDockWidget("属性", win, objectName="propDock", widget=QLabel("停靠内容"))
win.addDockWidget(Qt.RightDockWidgetArea, dock)
""",
        },
        {
            "targetKey": "multi-doc-workspace",
            "displayName": "多文档工作区 (M14)",
            "typeId": "layout",
            "kind": "composite",
            "aliases": [
                "M14 多文档工作区",
                "WorkspaceManager",
                "DocumentTabView",
                "AutoHideDockManager",
                "TaskCenter",
                "LogConsole",
                "NotificationCenter",
            ],
            "keywords": "m14 workspace multidoc document tab autohide dock preset undo log task notification 多文档 工作区 预设 撤销 任务 日志 通知",
            "summary": "M14 多文档与工作区按需演示入口：复用 WorkspaceDemoWindow（DocumentTabView + FluentDockHost + 自动隐藏停靠 + 撤销/重做 + 任务/日志/通知中心 + 命令面板）。",
            "module": "examples.workspace.m14_workspace_demo",
            "importPath": "from examples.workspace.m14_workspace_demo import WorkspaceDemoWindow",
            "signature": "WorkspaceDemoWindow(parent=None)",
            "methods": "openCommandPalette()",
            "signals": "通过 WorkspaceManager / DocumentTabView / CommandManager 信号联动",
            "code": """from examples.workspace.m14_workspace_demo import WorkspaceDemoWindow

win = WorkspaceDemoWindow()
win.show()
""",
        },
    ],
    # ---------------- 布局：fluent-splitter (custom) ----------------
    "fluent-splitter": [
        {
            "targetKey": "fluent-splitter",
            "displayName": "FluentSplitter",
            "typeId": "layout",
            "kind": "control",
            "aliases": ["Fluent 分割器", "可折叠分割条"],
            "keywords": "layout splitter fluent collapse 分割器 折叠 分栏",
            "summary": "定制 Fluent 样式分割器，支持折叠按钮、主题化拖拽手柄与多栏伸缩。",
            "module": "qfluentwidgets.components.layout.splitter",
            "importPath": "from qfluentwidgets import FluentSplitter",
            "signature": "FluentSplitter(orientation=Qt.Horizontal, parent=None)",
            "methods": "addWidget(w), setSizes(list), setOrientation(o)",
            "signals": "splitterMoved(int, int)",
            "code": """from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel
from qfluentwidgets import FluentSplitter

splitter = FluentSplitter(Qt.Horizontal)
splitter.addWidget(QLabel("左栏"))
splitter.addWidget(QLabel("主区"))
splitter.setSizes([200, 480])
""",
        },
        {
            "targetKey": "drag-only-splitter",
            "displayName": "DragOnlySplitter",
            "typeId": "layout",
            "kind": "control",
            "aliases": ["极简拖拽分割器", "无按钮分隔线"],
            "keywords": "layout splitter dragonly minimal 拖拽 分割器 分隔线",
            "summary": "极简拖拽分隔线分割器，去除折叠按钮，适合日志面板与紧凑分栏场景。",
            "module": "qfluentwidgets.components.layout.splitter",
            "importPath": "from qfluentwidgets import DragOnlySplitter",
            "signature": "DragOnlySplitter(orientation=Qt.Horizontal, parent=None)",
            "methods": "addWidget(w), setSizes(list), setOrientation(o)",
            "signals": "splitterMoved(int, int)",
            "code": """from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel
from qfluentwidgets import DragOnlySplitter

splitter = DragOnlySplitter(Qt.Horizontal)
splitter.addWidget(QLabel("日志输出"))
splitter.addWidget(QLabel("控制台"))
splitter.setSizes([360, 360])
""",
        },
    ],
    # ---------------- 命令：command-bar-variants (enhanced) ----------------
    "command-bar-variants": [
        {
            "targetKey": "responsive-command-bar",
            "displayName": "ResponsiveCommandBar",
            "typeId": "command",
            "kind": "control",
            "aliases": ["响应式命令栏", "自动溢出命令栏"],
            "keywords": "commandbar responsive overflow 响应式 命令栏 溢出",
            "summary": "随宽度自动将低优先级动作收入溢出菜单的水平命令栏。",
            "module": "qfluentwidgets.components.widgets.command_bar",
            "importPath": "from qfluentwidgets import ResponsiveCommandBar, Action, FluentIcon",
            "signature": "ResponsiveCommandBar(parent=None)",
            "methods": "addAction(action), addHiddenAction(action), addSeparator()",
            "signals": "action.triggered",
            "code": """from qfluentwidgets import ResponsiveCommandBar, Action, FluentIcon

bar = ResponsiveCommandBar()
bar.addAction(Action(FluentIcon.ADD, "新建"))
bar.addAction(Action(FluentIcon.SAVE, "保存"))
bar.addAction(Action(FluentIcon.DELETE, "删除"))
""",
        },
        {
            "targetKey": "vertical-command-bar",
            "displayName": "VerticalCommandBar",
            "typeId": "command",
            "kind": "control",
            "aliases": ["垂直命令栏", "竖向工具栏"],
            "keywords": "commandbar vertical 垂直 命令栏 工具栏",
            "summary": "纵向排列命令按钮的 Fluent 命令栏，适合侧边工具带。",
            "module": "qfluentwidgets.components.widgets.command_bar",
            "importPath": "from qfluentwidgets import VerticalCommandBar, Action, FluentIcon",
            "signature": "VerticalCommandBar(parent=None)",
            "methods": "addAction(action), addHiddenAction(action), addSeparator()",
            "signals": "action.triggered",
            "code": """from qfluentwidgets import VerticalCommandBar, Action, FluentIcon

bar = VerticalCommandBar()
bar.addAction(Action(FluentIcon.ADD, "新建"))
bar.addAction(Action(FluentIcon.EDIT, "编辑"))
bar.addAction(Action(FluentIcon.SAVE, "保存"))
""",
        },
        {
            "targetKey": "movable-command-bar",
            "displayName": "MovableCommandBar",
            "typeId": "command",
            "kind": "control",
            "aliases": ["可拖拽命令栏", "排序命令栏"],
            "keywords": "commandbar movable drag reorder 可拖拽 命令栏 排序",
            "summary": "支持拖拽重新排序命令按钮的增强命令栏。",
            "module": "qfluentwidgets.components.widgets.command_bar",
            "importPath": "from qfluentwidgets import MovableCommandBar, Action, FluentIcon",
            "signature": "MovableCommandBar(parent=None)",
            "methods": "addAction(action), addHiddenAction(action), addSeparator()",
            "signals": "action.triggered",
            "code": """from qfluentwidgets import MovableCommandBar, Action, FluentIcon

bar = MovableCommandBar()
bar.addAction(Action(FluentIcon.ADD, "新建"))
bar.addAction(Action(FluentIcon.EDIT, "编辑"))
bar.addAction(Action(FluentIcon.SHARE, "分享"))
""",
        },
        {
            "targetKey": "vertical-command-bar-view",
            "displayName": "VerticalCommandBarView",
            "typeId": "command",
            "kind": "control",
            "aliases": ["垂直命令栏视图", "竖向浮出命令栏"],
            "keywords": "commandbarview vertical 垂直 命令栏 视图 浮出",
            "summary": "适合 Flyout 浮出容器的带圆角阴影垂直命令栏视图。",
            "module": "qfluentwidgets.components.widgets.command_bar_views",
            "importPath": "from qfluentwidgets.components.widgets.command_bar_views import VerticalCommandBarView",
            "signature": "VerticalCommandBarView(parent=None)",
            "methods": "addAction(action), resizeToSuitableHeight()",
            "signals": "action.triggered",
            "code": """from qfluentwidgets import Action, FluentIcon
from qfluentwidgets.components.widgets.command_bar_views import VerticalCommandBarView

view = VerticalCommandBarView()
view.addAction(Action(FluentIcon.ADD, "新建"))
view.addAction(Action(FluentIcon.SAVE, "保存"))
view.resizeToSuitableHeight()
""",
        },
        {
            "targetKey": "responsive-command-bar-view",
            "displayName": "ResponsiveCommandBarView",
            "typeId": "command",
            "kind": "control",
            "aliases": ["响应式命令栏视图", "自适应浮出命令栏"],
            "keywords": "commandbarview responsive 响应式 命令栏 视图 浮出",
            "summary": "带 Fluent 卡片外观的响应式溢出命令栏视图，适合 Flyout 场景。",
            "module": "qfluentwidgets.components.widgets.command_bar_views",
            "importPath": "from qfluentwidgets.components.widgets.command_bar_views import ResponsiveCommandBarView",
            "signature": "ResponsiveCommandBarView(parent=None)",
            "methods": "addAction(action), addHiddenAction(action)",
            "signals": "action.triggered",
            "code": """from qfluentwidgets import Action, FluentIcon
from qfluentwidgets.components.widgets.command_bar_views import ResponsiveCommandBarView

view = ResponsiveCommandBarView()
view.addAction(Action(FluentIcon.ADD, "新建"))
view.addAction(Action(FluentIcon.SHARE, "分享"))
""",
        },
        {
            "targetKey": "movable-command-bar-view",
            "displayName": "MovableCommandBarView",
            "typeId": "command",
            "kind": "control",
            "aliases": ["可拖拽命令栏视图", "浮出排序命令栏"],
            "keywords": "commandbarview movable drag 可拖拽 命令栏 视图",
            "summary": "带卡片外观、支持拖拽重排动作的命令栏视图。",
            "module": "qfluentwidgets.components.widgets.command_bar_views",
            "importPath": "from qfluentwidgets.components.widgets.command_bar_views import MovableCommandBarView",
            "signature": "MovableCommandBarView(parent=None)",
            "methods": "addAction(action), addSeparator()",
            "signals": "action.triggered",
            "code": """from qfluentwidgets import Action, FluentIcon
from qfluentwidgets.components.widgets.command_bar_views import MovableCommandBarView

view = MovableCommandBarView()
view.addAction(Action(FluentIcon.ADD, "新建"))
view.addAction(Action(FluentIcon.EDIT, "编辑"))
""",
        },
    ],
    # ---------------- 命令：tool-panel (custom) ----------------
    "tool-panel": [
        {
            "targetKey": "vertical-tool-panel",
            "displayName": "VerticalToolPanel",
            "typeId": "command",
            "kind": "control",
            "aliases": ["垂直工具面板", "绘图工具栏"],
            "keywords": "toolpanel vertical 垂直 工具面板 绘图",
            "summary": "面向绘图与编辑器的紧凑垂直图标工具栏面板。",
            "module": "qfluentwidgets.components.widgets.tool_panel",
            "importPath": "from qfluentwidgets import VerticalToolPanel, DrawIcon",
            "signature": "VerticalToolPanel(parent=None)",
            "methods": "addTool(data_dict), addSeparator(), addWidget(widget), toolButtons()",
            "signals": "通过 addTool 返回按钮的 clicked 信号触发",
            "code": """from qfluentwidgets import VerticalToolPanel, DrawIcon

panel = VerticalToolPanel()
panel.addTool({"icon": DrawIcon.CURSOR, "tooltip": "选择"})
panel.addTool({"icon": DrawIcon.LINE, "tooltip": "直线"})
panel.addTool({"icon": DrawIcon.RECTANGLE, "tooltip": "矩形"})
""",
        },
        {
            "targetKey": "vertical-tool-panel-view",
            "displayName": "VerticalToolPanelView",
            "typeId": "command",
            "kind": "control",
            "aliases": ["垂直工具面板视图", "浮出竖向工具栏"],
            "keywords": "toolpanelview vertical 垂直 工具面板 视图",
            "summary": "带卡片阴影外观的垂直工具面板视图，适合浮动工具箱。",
            "module": "qfluentwidgets.components.widgets.tool_panel_views",
            "importPath": "from qfluentwidgets.components.widgets.tool_panel_views import VerticalToolPanelView",
            "signature": "VerticalToolPanelView(parent=None)",
            "methods": "addTool(data_dict), resizeToSuitableHeight(), toolButtons()",
            "signals": "通过 addTool 返回按钮的 clicked 信号触发",
            "code": """from qfluentwidgets import DrawIcon
from qfluentwidgets.components.widgets.tool_panel_views import VerticalToolPanelView

view = VerticalToolPanelView()
view.addTool({"icon": DrawIcon.CURSOR, "tooltip": "选择"})
view.addTool({"icon": DrawIcon.CIRCLE, "tooltip": "圆形"})
view.resizeToSuitableHeight()
""",
        },
        {
            "targetKey": "horizontal-tool-panel-view",
            "displayName": "HorizontalToolPanelView",
            "typeId": "command",
            "kind": "control",
            "aliases": ["水平工具面板视图", "横向浮动工具栏"],
            "keywords": "toolpanelview horizontal 水平 工具面板 视图",
            "summary": "横向排列工具按钮的卡片工具面板视图。",
            "module": "qfluentwidgets.components.widgets.tool_panel_views",
            "importPath": "from qfluentwidgets.components.widgets.tool_panel_views import HorizontalToolPanelView",
            "signature": "HorizontalToolPanelView(parent=None)",
            "methods": "addTool(data_dict), resizeToSuitableWidth(), toolButtons()",
            "signals": "通过 addTool 返回按钮的 clicked 信号触发",
            "code": """from qfluentwidgets import DrawIcon
from qfluentwidgets.components.widgets.tool_panel_views import HorizontalToolPanelView

view = HorizontalToolPanelView()
view.addTool({"icon": DrawIcon.CURSOR, "tooltip": "选择"})
view.addTool({"icon": DrawIcon.POLYGON, "tooltip": "多边形"})
view.resizeToSuitableWidth()
""",
        },
        {
            "targetKey": "scrollable-tool-panel-view",
            "displayName": "ScrollableToolPanelView",
            "typeId": "command",
            "kind": "control",
            "aliases": ["可滚动工具面板视图", "滚动工具条"],
            "keywords": "toolpanelview scrollable 滚动 工具面板 视图",
            "summary": "工具数量较多时支持平滑滚动的紧凑工具面板视图。",
            "module": "qfluentwidgets.components.widgets.tool_panel_views",
            "importPath": "from qfluentwidgets.components.widgets.tool_panel_views import ScrollableToolPanelView",
            "signature": "ScrollableToolPanelView(orientation=Qt.Vertical, parent=None)",
            "methods": "addTool(data_dict), resizeToSuitableSize(), toolButtons()",
            "signals": "通过 addTool 返回按钮的 clicked 信号触发",
            "code": """from PySide6.QtCore import Qt
from qfluentwidgets import DrawIcon
from qfluentwidgets.components.widgets.tool_panel_views import ScrollableToolPanelView

view = ScrollableToolPanelView(Qt.Horizontal)
view.addTool({"icon": DrawIcon.LINE, "tooltip": "直线"})
view.addTool({"icon": DrawIcon.RECTANGLE, "tooltip": "矩形"})
view.resizeToSuitableSize()
""",
        },
        {
            "targetKey": "responsive-tool-panel-view",
            "displayName": "ResponsiveToolPanelView",
            "typeId": "command",
            "kind": "control",
            "aliases": ["响应式工具面板视图", "自动折叠工具条"],
            "keywords": "toolpanelview responsive 响应式 工具面板 视图",
            "summary": "随可用空间自动调整可见工具并收纳溢出项的响应式工具面板视图。",
            "module": "qfluentwidgets.components.widgets.tool_panel_views",
            "importPath": "from qfluentwidgets.components.widgets.tool_panel_views import ResponsiveToolPanelView",
            "signature": "ResponsiveToolPanelView(orientation=Qt.Vertical, parent=None)",
            "methods": "addTool(data_dict), resizeToSuitableSize(), toolButtons()",
            "signals": "通过 addTool 返回按钮的 clicked 信号触发",
            "code": """from PySide6.QtCore import Qt
from qfluentwidgets import DrawIcon
from qfluentwidgets.components.widgets.tool_panel_views import ResponsiveToolPanelView

view = ResponsiveToolPanelView(Qt.Horizontal)
view.addTool({"icon": DrawIcon.CURSOR, "tooltip": "选择"})
view.addTool({"icon": DrawIcon.CIRCLE, "tooltip": "圆形"})
view.resizeToSuitableSize()
""",
        },
    ],
    # ---------------- 窗口：drawer-window (custom) ----------------
    "drawer-window": [
        {
            "targetKey": "drawer",
            "displayName": "Drawer",
            "typeId": "windows",
            "kind": "control",
            "aliases": ["抽屉面板", "滑出抽屉"],
            "keywords": "window drawer slide panel 抽屉 滑出 侧边",
            "summary": "可从容器左/右侧滑出的抽屉控件，适合过滤条件、导航与详情查看。",
            "module": "qfluentwidgets.window.drawer_window",
            "importPath": "from qfluentwidgets import Drawer",
            "signature": "Drawer(parent_container, direction)",
            "methods": "show_drawer(), hide_drawer()",
            "signals": "继承 QWidget",
            "code": """from PySide6.QtWidgets import QWidget
from qfluentwidgets import Drawer

container = QWidget()
drawer = Drawer(container, "right")
drawer.title_label.setText("右侧抽屉")
drawer.show_drawer()
""",
        },
        {
            "targetKey": "drawer-window",
            "displayName": "DrawerWindow",
            "typeId": "windows",
            "kind": "control",
            "aliases": ["抽屉窗口", "带抽屉主窗口"],
            "keywords": "window drawerwindow 抽屉窗口 主窗口",
            "summary": "集成左右滑出抽屉容器能力的独立应用窗口框架，支持按需启动演示。",
            "module": "qfluentwidgets.window.drawer_window",
            "importPath": "from qfluentwidgets import DrawerWindow",
            "signature": "DrawerWindow(parent=None)",
            "methods": "show(), close()",
            "signals": "继承 FluentWindow",
            "code": """from qfluentwidgets import DrawerWindow

win = DrawerWindow()
win.setWindowTitle("DrawerWindow 示例")
win.resize(820, 520)
win.show()
""",
        },
        {
            "targetKey": "window-material",
            "displayName": "窗口与材质验收页",
            "typeId": "windows",
            "kind": "composite",
            "aliases": ["窗口与材质", "材质验收", "Mica", "Mica Alt", "Acrylic", "窗口材质诊断"],
            "keywords": "window material mica mica_alt acrylic solid high_contrast backdrop dwm diagnostic fluentwindow 窗口 材质 云母 亚克力 实色 诊断 对照",
            "summary": "窗口与材质验收入口：左侧选择材质请求/窗口类型/深浅/强调色并启动独立 FluentWindow 与普通 QWidget 对照，中心同屏展示导航/表单/表格/图表/弹层，右侧列出后端、回读、系统限制、局部模糊依赖与所选控件表面诊断。",
            "module": "examples.liber_gallery.pages.window_material_page",
            "importPath": "from examples.liber_gallery.pages.window_material_page import WindowMaterialPage",
            "signature": "WindowMaterialPage(parent=None, *, controller_factory=None, surface_resolver=None, effects_checker=None)",
            "methods": "applyRequestToHostWindow(), clearHostWindowRequest(), applyRequestGlobally(), openStandaloneFluentWindow(), openStandalonePlainWindow(), setDiagnosticMode(bool), refreshDiagnostics()",
            "signals": "通过统一材质控制器 resultChanged 与 showcase diagnosisChanged 联动",
            "code": """from examples.liber_gallery.pages.window_material_page import WindowMaterialPage

page = WindowMaterialPage()
page.show()
""",
        },
    ],
    # ---------------- 反馈：state-feedback (custom) ----------------
    "state-feedback": [
        {
            "targetKey": "state-view",
            "displayName": "StateView",
            "typeId": "feedback",
            "kind": "control",
            "aliases": ["多态状态容器", "状态视图"],
            "keywords": "feedback stateview viewstate loading empty error offline 状态 容器 切换 重试",
            "summary": "统一的数据状态容器，支持正常、加载中、空态、错误、离线等状态无缝切换与重试回调。",
            "module": "qfluentwidgets.components.widgets.state_view",
            "importPath": "from qfluentwidgets import StateView, ViewState",
            "signature": "StateView(content=None, state=ViewState.CONTENT, parent=None)",
            "methods": "setState(state), configureState(state, title=..., description=...), setRetryCallback(fn)",
            "signals": "stateChanged(object), retryRequested()",
            "code": """from PySide6.QtWidgets import QLabel
from qfluentwidgets import StateView, ViewState

sv = StateView(content=QLabel("数据内容"), state=ViewState.CONTENT)
sv.setState(ViewState.LOADING)
sv.setState(ViewState.EMPTY)
sv.setState(ViewState.ERROR)
""",
        },
        {
            "targetKey": "empty-state",
            "displayName": "EmptyState",
            "typeId": "feedback",
            "kind": "control",
            "aliases": ["空状态提示", "缺省页"],
            "keywords": "feedback emptystate empty 空态 缺省页 提示",
            "summary": "用于无数据、无搜索结果或缺少可选依赖场景的居中说明与操作组件。",
            "module": "qfluentwidgets.components.widgets.state_view",
            "importPath": "from qfluentwidgets import EmptyState, FluentIcon",
            "signature": "EmptyState(title='', description='', icon=None, parent=None)",
            "methods": "setTitle(text), setDescription(text), setPrimaryAction(text, callback), setSecondaryAction(text, callback), clearPrimaryAction()",
            "signals": "通过主/次操作按钮回调触发",
            "code": """from qfluentwidgets import EmptyState, FluentIcon

empty = EmptyState(
    title="暂无数据",
    description="当前筛选条件下没有匹配记录。",
    icon=FluentIcon.DOCUMENT,
)
empty.setPrimaryAction("重新加载", lambda: print("retry"))
""",
        },
        {
            "targetKey": "skeleton",
            "displayName": "Skeleton",
            "typeId": "feedback",
            "kind": "control",
            "aliases": ["骨架屏", "占位加载条"],
            "keywords": "feedback skeleton loading placeholder 骨架屏 加载 占位",
            "summary": "在数据加载阶段展示文本/矩形/圆形占位形状的骨架屏控件，支持动画开关。",
            "module": "qfluentwidgets.components.widgets.skeleton",
            "importPath": "from qfluentwidgets import Skeleton, SkeletonShape",
            "signature": "Skeleton(shape=SkeletonShape.TEXT, parent=None, *, width=None, height=None, lines=1, radius=None, animated=True)",
            "methods": "setAnimated(bool), shape()",
            "signals": "无",
            "code": """from qfluentwidgets import Skeleton, SkeletonShape

sk = Skeleton(SkeletonShape.TEXT, lines=3, animated=True)
""",
        },
    ],
    # ---------------- 反馈：status-indicators (custom) ----------------
    "status-indicators": [
        {
            "targetKey": "status-badge",
            "displayName": "StatusBadge",
            "typeId": "feedback",
            "kind": "control",
            "aliases": ["语义状态徽标", "状态标签圆点"],
            "keywords": "feedback statusbadge badge dot level 徽标 状态 圆点",
            "summary": "带语义色圆点或图标的状态徽标组件（就绪、信息、警告、错误、默认）。",
            "module": "qfluentwidgets.components.widgets.status_badge",
            "importPath": "from qfluentwidgets import StatusBadge, StatusLevel",
            "signature": "StatusBadge(text='', level=StatusLevel.NEUTRAL, parent=None, *, icon=None, showDot=False)",
            "methods": "setLevel(level), setText(text)",
            "signals": "无",
            "code": """from qfluentwidgets import StatusBadge, StatusLevel

badge = StatusBadge("就绪", level=StatusLevel.SUCCESS, showDot=True)
""",
        },
        {
            "targetKey": "tag",
            "displayName": "Tag",
            "typeId": "feedback",
            "kind": "control",
            "aliases": ["语义标签", "可关闭标签", "可勾选标签"],
            "keywords": "feedback tag closable checkable 标签 可关闭 可勾选",
            "summary": "支持语义配色、可选中与可关闭操作的轻量标签组件。",
            "module": "qfluentwidgets.components.widgets.tag",
            "importPath": "from qfluentwidgets import Tag, TagVariant",
            "signature": "Tag(text='', variant=TagVariant.NEUTRAL, parent=None, *, icon=None, closable=False, checkable=False, checked=False)",
            "methods": "setVariant(v), setChecked(bool), text()",
            "signals": "closed(), toggled(bool)",
            "code": """from qfluentwidgets import Tag, TagVariant

tag = Tag("PCD", variant=TagVariant.INFO, closable=True, checkable=True)
tag.closed.connect(lambda: print("closed"))
""",
        },
        {
            "targetKey": "status-bar",
            "displayName": "StatusBar",
            "typeId": "feedback",
            "kind": "control",
            "aliases": ["底部状态栏", "消息状态条"],
            "keywords": "feedback statusbar persistent message 状态栏 消息",
            "summary": "支持持久消息、临时通知与右侧常驻控件区的 Fluent 底部状态栏。",
            "module": "qfluentwidgets.components.widgets.status_bar",
            "importPath": "from qfluentwidgets import StatusBar, StatusBadge, StatusLevel",
            "signature": "StatusBar(parent=None)",
            "methods": "setPersistentMessage(msg), showMessage(msg, timeoutMs), addPermanentWidget(w)",
            "signals": "无",
            "code": """from qfluentwidgets import StatusBar, StatusBadge, StatusLevel

bar = StatusBar()
bar.setPersistentMessage("5 个图层 · 就绪")
bar.addPermanentWidget(StatusBadge("在线", level=StatusLevel.SUCCESS, showDot=True))
""",
        },
    ],
    # ---------------- 图标：extra-icons (custom) ----------------
    "extra-icons": [
        {
            "targetKey": "ant-design-icon",
            "displayName": "AntDesignIcon",
            "typeId": "icons",
            "kind": "family",
            "aliases": ["Ant Design 图标库", "600 扩展图标"],
            "keywords": "icon antdesign ant 图标库 600",
            "summary": "内置 600 个 Ant Design 风格矢量图标枚举，支持实时搜索、分页浏览与点击复制枚举名。",
            "module": "qfluentwidgets.common.icon",
            "importPath": "from qfluentwidgets import AntDesignIcon, ToolButton",
            "signature": "AntDesignIcon.HOME",
            "methods": "icon(theme=Theme.AUTO), qicon(), render(painter, rect)",
            "signals": "配合 ToolButton 点击事件复制枚举名",
            "code": """from qfluentwidgets import AntDesignIcon, ToolButton

btn = ToolButton(AntDesignIcon.HOME)
btn.setToolTip("AntDesignIcon.HOME")
""",
        },
        {
            "targetKey": "draw-icon",
            "displayName": "DrawIcon",
            "typeId": "icons",
            "kind": "family",
            "aliases": ["绘图工具图标库", "CAD 图标"],
            "keywords": "icon drawicon draw cad 绘图 图标",
            "summary": "面向二维绘图与编辑器的 9 个专用矢量图标枚举（选择、直线、矩形、圆形、多边形等）。",
            "module": "qfluentwidgets.common.icon",
            "importPath": "from qfluentwidgets import DrawIcon, ToolButton",
            "signature": "DrawIcon.LINE",
            "methods": "icon(theme=Theme.AUTO), qicon(), render(painter, rect)",
            "signals": "配合 ToolButton 点击事件复制枚举名",
            "code": """from qfluentwidgets import DrawIcon, ToolButton

btn = ToolButton(DrawIcon.LINE)
btn.setToolTip("DrawIcon.LINE")
""",
        },
        {
            "targetKey": "fluent-icon",
            "displayName": "FluentIcon",
            "typeId": "icons",
            "kind": "family",
            "aliases": ["Fluent 图标浏览器", "系统图标枚举"],
            "keywords": "icon fluenticon fluent 图标 搜索 复制",
            "summary": "以分页与搜索模式浏览 174 个 FluentIcon 图标枚举，点击可一键复制枚举名（与官方图标库互补）。",
            "module": "qfluentwidgets.common.icon",
            "importPath": "from qfluentwidgets import FluentIcon, ToolButton",
            "signature": "FluentIcon.ADD",
            "methods": "icon(theme=Theme.AUTO), qicon(), render(painter, rect)",
            "signals": "配合 ToolButton 点击事件复制枚举名",
            "code": """from qfluentwidgets import FluentIcon, ToolButton

btn = ToolButton(FluentIcon.ADD)
btn.setToolTip("FluentIcon.ADD")
""",
        },
    ],
    # ---------------- 绘图与三维：scene-viewer-page + M15 三项体验入口 ----------------
    "scene-viewer-page": [
        {
            "targetKey": "",
            "displayName": "三维文件查看器",
            "typeId": "drawing",
            "kind": "composite",
            "extraDep": "可选 numpy / vispy / Pillow",
            "aliases": [
                "三维文件查看器",
                "三维文件查看器（组合页）",
                "三维查看器",
                "SceneViewerPage",
                "SceneView",
            ],
            "keywords": "drawing 3d vispy scene viewer layer property measure 三维 查看器 组合页 三维文件查看器 文件查看器 场景 工程",
            "summary": "三维文件查看工作区组合：CommandBar + LayerPanel + VispySceneView（无 vispy 时自动降级）+ AxisIndicator / ViewCube / ScaleBar + MeasureTool + ScenePropertyPanel 三栏联动。",
            "module": "examples.liber_gallery.pages.scene_viewer_page",
            "importPath": "from examples.liber_gallery.pages.scene_viewer_page import SceneViewerPage",
            "signature": "SceneViewerPage(parent=None, *, autoLoadSamples=True)",
            "methods": "loadAllSamples(), resetSelectedMaterial(), runDemoMeasure(), cleanup()",
            "signals": "layersChanged, layerSelectionChanged(str)",
            "code": """from examples.liber_gallery.pages.scene_viewer_page import SceneViewerPage

viewer = SceneViewerPage(autoLoadSamples=True)
viewer.show()
""",
        },
        {
            "targetKey": "pointcloud-streaming",
            "displayName": "分块点云流式加载 (M15)",
            "typeId": "drawing",
            "kind": "composite",
            "extraDep": "可选 numpy / vispy",
            "aliases": ["M15 点云分块", "StreamingSceneView", "LOD 流式加载"],
            "keywords": "m15 pointcloud stream chunk lod frustum budget pcd 点云 分块 流式 预算 视锥裁剪",
            "summary": "M15 分块二进制 PCD 流式加载按需演示入口：复用 M15StreamDemoWindow，支持首块到达、进度监控、LOD/视锥裁剪切换、取消加载与预算回收（默认不自动加载 GPU）。",
            "module": "examples.vispy.m15_stream_demo",
            "importPath": "from examples.vispy.m15_stream_demo import M15StreamDemoWindow",
            "signature": "M15StreamDemoWindow(sample_points=200000)",
            "methods": "startDemoLoad(), cancelDemoLoad(), clearScene(), toggleLod(), toggleFrustum(), cleanup()",
            "signals": "firstFrameReady, progressChanged, streamFinished, streamCancelled, streamFailed",
            "code": """from examples.vispy.m15_stream_demo import M15StreamDemoWindow

win = M15StreamDemoWindow(sample_points=200_000)
win.show()
""",
        },
        {
            "targetKey": "surface-picking",
            "displayName": "表面拾取与测量 (M15)",
            "typeId": "drawing",
            "kind": "composite",
            "extraDep": "可选 numpy / vispy",
            "aliases": ["M15 表面拾取", "SurfacePicker", "角度面积测量", "剖切面"],
            "keywords": "m15 surface picker ray mesh pointcloud clip plane annotation gizmo 表面拾取 射线 测量 剖切 标注 双视口",
            "summary": "M15 真实表面拾取与测量交互按需演示入口：复用 M15SurfacePickDemo，涵盖网格/点云/玻璃层拾取、距离/角度/面积测量、剖切穿透、三维标注与主从双视口联动。",
            "module": "examples.vispy.m15_surface_pick_demo",
            "importPath": "from examples.vispy.m15_surface_pick_demo import M15SurfacePickDemo",
            "signature": "M15SurfacePickDemo()",
            "methods": "closeEvent() 自动释放所有交互控制器与视口资源",
            "signals": "通过 SurfacePicker / MeasureTool / ViewportInteractionController 信号联动",
            "code": """from examples.vispy.m15_surface_pick_demo import M15SurfacePickDemo

win = M15SurfacePickDemo()
win.show()
""",
        },
        {
            "targetKey": "scene-project",
            "displayName": "场景工程与导出 (M15)",
            "typeId": "drawing",
            "kind": "composite",
            "extraDep": "可选 numpy / vispy",
            "aliases": ["M15 场景工程", "SceneProject", "重连缺失资源", "图层导出"],
            "keywords": "m15 scene project json relink export obj xyz las 场景工程 保存 恢复 重连 导出",
            "summary": "M15 场景工程与扩展格式导出按需体验入口：支持在临时目录一键生成 8 类样例资产（PCD/STL/PLY/GLB/PNG/OBJ/XYZ/LAS）、保存 .fluent3d.json 工程、模拟目录移动与缺失源重连及图层导出。",
            "module": "examples.vispy.m15_project_demo",
            "importPath": "from qfluentwidgets.components.vispy.scene_project import SceneProject, save_scene_project, load_and_apply_scene_project, relink_resource",
            "signature": "SceneProject(name='...', unit='m')",
            "methods": "add_group(...), add_resource(...), add_layer_instance(...), save_scene_project(...), relink_resource(...)",
            "signals": "无（纯数据清单与场景应用函数）",
            "code": """from pathlib import Path
from qfluentwidgets.components.vispy.scene_project import SceneProject, save_scene_project

project = SceneProject(name="示例场景", unit="m")
group = project.add_group("主图层")
res = project.add_resource(Path("map.pcd"), base_dir=Path("."))
project.add_layer_instance(res.resource_id, layer_id="pcd_1", name="点云实例", group_id=group.group_id)
save_scene_project(project, Path("demo.fluent3d.json"))
""",
        },
    ],
    # ---------------- 绘图与三维：scene-overlays-measure (custom) ----------------
    "scene-overlays-measure": [
        {
            "targetKey": "layer-panel",
            "displayName": "LayerPanel",
            "typeId": "drawing",
            "kind": "control",
            "extraDep": "可选 numpy / vispy",
            "aliases": ["图层面板", "三维图层列表"],
            "keywords": "drawing vispy layer panel 图层 面板 列表 可见性",
            "summary": "与 VispySceneView 双向同步的三维图层管理列表，支持选中、显隐与移除。",
            "module": "qfluentwidgets.components.vispy.layer_panel",
            "importPath": "from qfluentwidgets import LayerPanel, VispySceneView",
            "signature": "LayerPanel(scene_view=None, parent=None)",
            "methods": "bind_scene(scene), unbind_scene()",
            "signals": "继承 QWidget",
            "code": """from qfluentwidgets import VispySceneView, LayerPanel

scene = VispySceneView()
layers = LayerPanel(scene)
""",
        },
        {
            "targetKey": "axis-indicator",
            "displayName": "AxisIndicator",
            "typeId": "drawing",
            "kind": "control",
            "extraDep": "可选 numpy / vispy",
            "aliases": ["坐标轴指示器", "三轴方向HUD"],
            "keywords": "drawing vispy axis indicator hud 坐标轴 指示器",
            "summary": "随三维相机姿态实时旋转的 XYZ 坐标轴方向指示器。",
            "module": "qfluentwidgets.components.vispy.scene_overlays",
            "importPath": "from qfluentwidgets import AxisIndicator, VispySceneView",
            "signature": "AxisIndicator(scene_view=None, parent=None)",
            "methods": "bind_scene(scene), unbind_scene()",
            "signals": "继承 QWidget",
            "code": """from qfluentwidgets import VispySceneView, AxisIndicator

scene = VispySceneView()
axis = AxisIndicator(scene)
""",
        },
        {
            "targetKey": "view-cube",
            "displayName": "ViewCube",
            "typeId": "drawing",
            "kind": "control",
            "extraDep": "可选 numpy / vispy",
            "aliases": ["视角立方体", "方位切换器"],
            "keywords": "drawing vispy viewcube camera 视角 立方体 方位",
            "summary": "可点击切换前/后/左/右/顶/底标准视角的交互式视角立方体。",
            "module": "qfluentwidgets.components.vispy.scene_overlays",
            "importPath": "from qfluentwidgets import ViewCube, VispySceneView",
            "signature": "ViewCube(scene_view=None, parent=None)",
            "methods": "bind_scene(scene), unbind_scene()",
            "signals": "继承 QWidget",
            "code": """from qfluentwidgets import VispySceneView, ViewCube

scene = VispySceneView()
cube = ViewCube(scene)
""",
        },
        {
            "targetKey": "scale-bar",
            "displayName": "ScaleBar",
            "typeId": "drawing",
            "kind": "control",
            "extraDep": "可选 numpy / vispy",
            "aliases": ["比例尺", "场景标尺"],
            "keywords": "drawing vispy scalebar scale 比例尺 标尺",
            "summary": "根据当前相机缩放自动换算长度单位的屏幕比例尺。",
            "module": "qfluentwidgets.components.vispy.scene_overlays",
            "importPath": "from qfluentwidgets import ScaleBar, VispySceneView",
            "signature": "ScaleBar(scene_view=None, *, unit='', parent=None)",
            "methods": "bind_scene(scene), unbind_scene()",
            "signals": "继承 QWidget",
            "code": """from qfluentwidgets import VispySceneView, ScaleBar

scene = VispySceneView()
scale = ScaleBar(scene, unit="m")
""",
        },
        {
            "targetKey": "measure-tool",
            "displayName": "MeasureTool",
            "typeId": "drawing",
            "kind": "control",
            "extraDep": "可选 numpy / vispy",
            "aliases": ["三维测量工具", "测距工具"],
            "keywords": "drawing vispy measure distance angle area 测量 测距 工具",
            "summary": "绑定 VispySceneView 的三维测量工具，支持距离、夹角、面积计算与实时结果通知。",
            "module": "qfluentwidgets.components.vispy.measure_tool",
            "importPath": "from qfluentwidgets import MeasureTool, VispySceneView",
            "signature": "MeasureTool(scene_view=None, *, unit='', unit_scale=1.0, measurement_mode='distance', parent=None)",
            "methods": "add_point((x, y, z)), clear(), summary(), destroy()",
            "signals": "measurementChanged(dict)",
            "code": """from qfluentwidgets import VispySceneView, MeasureTool

scene = VispySceneView()
measure = MeasureTool(scene, unit="m")
measure.measurementChanged.connect(lambda d: print(d["formatted_total"]))
measure.add_point((0, 0, 0))
measure.add_point((3, 4, 0))
""",
        },
    ],
    # ---------------- 绘图与三维：vispy-2d-3d-drawing (custom) ----------------
    "vispy-2d-3d-drawing": [
        {
            "targetKey": "vispy-widget-2d",
            "displayName": "VispyWidget2D",
            "typeId": "drawing",
            "kind": "control",
            "extraDep": "需 numpy + vispy（pip install -e \".[full]\"）",
            "aliases": ["二维 Vispy 画布", "2D 绘图控件"],
            "keywords": "vispy 2d plot line canvas 二维 绘图 画布",
            "summary": "基于 Vispy GPU 加速的二维折线与散点绘图控件。",
            "module": "qfluentwidgets.components.vispy.vispy_widget",
            "importPath": "from qfluentwidgets import VispyWidget2D",
            "signature": "VispyWidget2D(parent=None)",
            "methods": "add_line(pos, color='white', width=1.0), add_polygon(pos, color='white', border_color=None), clear_all(), auto_range()",
            "signals": "visualAdded(str), visualRemoved(str)",
            "code": """import numpy as np
from qfluentwidgets import VispyWidget2D

w2d = VispyWidget2D()
xs = np.linspace(0, 10, 120)
w2d.add_line(np.column_stack([xs, np.sin(xs)]), color="#009faa", width=2.5)
""",
        },
        {
            "targetKey": "vispy-widget-3d",
            "displayName": "VispyWidget3D",
            "typeId": "drawing",
            "kind": "control",
            "extraDep": "需 numpy + vispy（pip install -e \".[full]\"）",
            "aliases": ["三维 Vispy 画布", "3D 视口控件"],
            "keywords": "vispy 3d points line3d turntable 三维 视口 点云",
            "summary": "基于 Vispy 的三维点云、折线与坐标轴视口控件，支持 turntable 相机漫游。",
            "module": "qfluentwidgets.components.vispy.vispy_widget",
            "importPath": "from qfluentwidgets import VispyWidget3D",
            "signature": "VispyWidget3D(parent=None, camera_mode='turntable')",
            "methods": "add_axes(size=1.0), add_line3d(pos, color='white', width=1.0), add_points(xyz, colors='white', sizes=5.0, symbol='disc'), auto_range()",
            "signals": "visualAdded(str), visualRemoved(str)",
            "code": """import numpy as np
from qfluentwidgets import VispyWidget3D

w3d = VispyWidget3D()
t = np.linspace(0, 4 * np.pi, 180)
w3d.add_axes(2.0)
w3d.add_line3d(np.column_stack([np.cos(t), np.sin(t), np.linspace(-1, 1, 180)]), color="#009faa", width=2.5)
w3d.auto_range()
""",
        },
        {
            "targetKey": "drawing-view-workbench",
            "displayName": "DrawingView 工作台",
            "typeId": "drawing",
            "kind": "composite",
            "extraDep": "需 numpy + vispy（pip install -e \".[full]\"）",
            "aliases": ["二维矢量编辑器工作台", "一号仓库布局工作台"],
            "keywords": "vispy drawingview workbench agv station path zone direction rename camera sync svg 工作台 仓库 功能区域 站点 路径 方向 重命名 工程",
            "summary": "原生 Fluent 二维绘图工作台：集成选择/平移/功能区域(Z)/站点(S)/路径(A)与基础图形工具、对象重命名、路径自动建站与约束校验（STATION_LENGTH_CONFLICT 双选项、单步原子撤销）、正向/反向/双向路径方向（箭头与 SVG 导出）、实时相机同步（隐藏旧浮动坐标标签避免重合）、透明度棋盘取色与空白画布切换。",
            "module": "qfluentwidgets.components.vispy.drawing.workbench",
            "importPath": "from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench",
            "signature": "DrawingViewWorkbench(parent=None, *, blank=False)",
            "methods": "set_tool(tool), current_tool(), set_zone_shape(shape), set_zone_preset(preset_key), new_blank_scene(), is_blank_scene(), load_demo_basemap_only(), reset_demo_scene(), fit_view(), export_svg_string(), undo(), redo(), shutdown()",
            "signals": "无自定义信号（内部 drawingWidget 发射 primitiveAdded / primitiveRemoved / selectionChanged / interactionModeChanged / primitiveMoved / changeSetCommitted / constraintConflict / deleteBlocked；canvas 发射 mouseMoved / cameraChanged）",
            "code": """from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

workbench = DrawingViewWorkbench()
""",
        },
        {
            "targetKey": "drawing-view-workbench-blank",
            "displayName": "DrawingView 空白画布",
            "typeId": "drawing",
            "kind": "composite",
            "extraDep": "需 numpy + vispy（pip install -e \".[full]\"）",
            "aliases": ["空白绘图画布", "新建空白画布", "从零绘制工作台"],
            "keywords": "vispy drawingview workbench blank empty zone start scratch station path direction 空白 画布 新建 从零绘制 功能区域 站点 路径 方向",
            "summary": "直接打开空白 DrawingViewWorkbench（无示例对象、关系、底图配准与历史，保留四语义图层且无底图残留），可从零使用功能区域(Z，含矩形/多边形与 5 种预设)、站点(S)、路径(A，自动建站/约束校验/原子撤销与正反双向方向)绘制，支持按需载入示例底图或恢复示例场景。",
            "module": "qfluentwidgets.components.vispy.drawing.workbench",
            "importPath": "from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench",
            "signature": "DrawingViewWorkbench(parent=None, *, blank=True)",
            "methods": "new_blank_scene(), is_blank_scene(), load_demo_basemap_only(), reset_demo_scene(), set_tool(tool), set_zone_shape(shape), set_zone_preset(preset_key), export_svg_string(), undo(), redo(), shutdown()",
            "signals": "无自定义信号（内部 drawingWidget 发射 primitiveAdded / primitiveRemoved / selectionChanged / interactionModeChanged / primitiveMoved / changeSetCommitted / constraintConflict / deleteBlocked；canvas 发射 mouseMoved / cameraChanged）",
            "code": """from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

workbench = DrawingViewWorkbench(blank=True)
""",
        },
        {
            "targetKey": "drawing-view",
            "displayName": "DrawingView",
            "typeId": "drawing",
            "kind": "control",
            "extraDep": "需 numpy + vispy（pip install -e \".[full]\"）",
            "aliases": ["二维绘图视图", "网格画布视图"],
            "keywords": "vispy drawingview grid canvas 绘图 视图 网格",
            "summary": "带缩放标尺与网格背景的 Vispy 二维绘图视图容器（默认激活选择模式，传 legacy_defaults=True 可恢复旧版默认平移）。",
            "module": "qfluentwidgets.components.vispy.drawing_view",
            "importPath": "from qfluentwidgets import DrawingView",
            "signature": "DrawingView(parent=None, scale_factor=0.05, grid_size=5000.0, grid_spacing=1.0, legacy_defaults=False)",
            "methods": "setCreateHandles(enabled), shutdown()（内部 drawingWidget 提供图元/图层/选择/路径方向/坐标标签显隐/快照/撤销接口）",
            "signals": "无自定义信号（内部 drawingWidget 发射 primitiveAdded / primitiveRemoved / selectionChanged / interactionModeChanged / primitiveMoved / changeSetCommitted / constraintConflict / deleteBlocked）",
            "code": """from qfluentwidgets import DrawingView

view = DrawingView(scale_factor=0.05, grid_size=5000.0, grid_spacing=1.0)
""",
        },
        {
            "targetKey": "interactive-drawing-widget",
            "displayName": "InteractiveDrawingWidget",
            "typeId": "drawing",
            "kind": "control",
            "extraDep": "需 numpy + vispy（pip install -e \".[full]\"）",
            "aliases": ["交互式绘图画布", "图元绘制控件"],
            "keywords": "vispy interactive drawing rectangle circle line polygon station path direction coordlabel 交互 绘图 图元 站点 路径 方向",
            "summary": "支持添加并交互编辑矩形、圆、折线、多边形、站点与方向路径的 Vispy 绘图控件，提供浮动坐标标签显隐开关、文档快照读写、精确宽高建矩与约束冲突通知。",
            "module": "qfluentwidgets.components.vispy.drawing.drawing_widget",
            "importPath": "from qfluentwidgets import InteractiveDrawingWidget",
            "signature": "InteractiveDrawingWidget(parent=None, scale_factor=1.0, origin_offset=(0.0, 0.0), grid_size=100.0, grid_spacing=10.0, show_coord_label=True)",
            "methods": "addRectangle(pos, size, style=None), addCircle(center, radius, style=None), addLine(points, style=None), addPolygon(vertices, style=None), addBezierCurve(control_points, degree=2, style=None), addArc(center, radius, start_angle, end_angle, style=None), addMarkers(positions, sizes=None, symbol='o', style=None), addStation(x, y, name=''), addPath(start_station_id, end_station_id, direction='forward'), setPathDirection(path_id, direction), getPathDirection(path_id), setCoordLabelVisible(visible), isCoordLabelVisible(), createRectangleWithSize(pos, width_text, height_text), saveDocumentSnapshot(), loadDocumentSnapshot(snapshot)",
            "signals": "primitiveAdded(str), primitiveRemoved(str), selectionChanged(list), interactionModeChanged(InteractionMode), primitiveMoved(list, float, float), changeSetCommitted(object), constraintConflict(object), deleteBlocked(object)",
            "code": """import numpy as np
from qfluentwidgets import InteractiveDrawingWidget

widget = InteractiveDrawingWidget(show_coord_label=False)
widget.addRectangle((-30.0, -20.0), (28.0, 20.0))
widget.addCircle((22.0, 10.0), 12.0)
widget.addPolygon(np.array([[-10.0, -28.0], [10.0, -28.0], [0.0, -12.0]], dtype=float))
""",
        },
    ],
    # ---------------- AI 对话：assistant-panel + M16 多会话工作台 ----------------
    "assistant-panel": [
        {
            "targetKey": "",
            "displayName": "AssistantPanel（模拟流式）",
            "typeId": "ai",
            "kind": "control",
            "aliases": ["AI 助手面板", "流式助手"],
            "keywords": "ai assistant streaming chat 助手 流式 对话",
            "summary": "无 WebEngine 依赖的原生桌面 AI 助手面板：内置建议卡片、消息流、流式输出/停止/失败重试、代码块复制与引用点击。",
            "module": "qfluentwidgets.components.widgets.assistant_panel",
            "importPath": "from qfluentwidgets import AssistantPanel, SuggestionItem, CitationItem",
            "signature": "AssistantPanel(parent=None, *, title='AI 助手', suggestions=(), shortcutMode=SendShortcutMode.ENTER)",
            "methods": "beginStream(prompt=...), appendStream(delta, msg_id=...), endStream(msg_id=...), addToolCall(...), addDiff(...), addApproval(...)",
            "signals": "sendRequested(str), stopRequested(), retryRequested(str), citationClicked(object)",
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
            "targetKey": "multi-conversation",
            "displayName": "多会话协作工作台 (M16)",
            "typeId": "ai",
            "kind": "composite",
            "aliases": [
                "M16 多会话",
                "ConversationWorkspace",
                "ConversationCoordinator",
                "VirtualMessageList",
                "MockEventReplayer",
            ],
            "keywords": "m16 ai conversation multi session replay virtual list approval citation 多会话 工作台 回放 虚拟列表 审批 引用",
            "summary": "M16 AI 多会话离线组合按需演示入口：复用 M16ConversationsDemoWindow，支持并发会话切换、模拟事件流回放、万级虚拟化长列表、快照保存重载与 M14/M15 桥接（无网络/无 WebEngine）。",
            "module": "examples.widgets.m16_conversations_demo",
            "importPath": "from examples.widgets.m16_conversations_demo import M16ConversationsDemoWindow",
            "signature": "M16ConversationsDemoWindow(parent=None)",
            "methods": "closeEvent() 自动停止回放并释放临时目录与 workspace",
            "signals": "通过 ConversationCoordinator / ConversationWorkspace 信号联动",
            "code": """from examples.widgets.m16_conversations_demo import M16ConversationsDemoWindow

win = M16ConversationsDemoWindow()
win.show()
""",
        },
    ],
    # ---------------- AI 对话：ai-cards-diff (custom) ----------------
    "ai-cards-diff": [
        {
            "targetKey": "tool-call-card",
            "displayName": "ToolCallCard",
            "typeId": "ai",
            "kind": "control",
            "aliases": ["工具调用卡片", "Tool 卡片"],
            "keywords": "ai toolcall card status 工具调用 卡片",
            "summary": "展示 AI 工具调用名称、状态、耗时、参数与结果的可展开状态卡片。",
            "module": "qfluentwidgets.components.widgets.ai_cards",
            "importPath": "from qfluentwidgets import ToolCallCard, ToolCallStatus",
            "signature": "ToolCallCard(toolName, parent=None, *, status=ToolCallStatus.PENDING, arguments=None, result=None, error='', durationMs=None)",
            "methods": "setStatus(st), setResult(res), setExpanded(bool)",
            "signals": "继承 CardWidget",
            "code": """from qfluentwidgets import ToolCallCard, ToolCallStatus

card = ToolCallCard(
    "read_asset",
    status=ToolCallStatus.SUCCEEDED,
    durationMs=18,
    result={"points": 100, "format": "pcd"},
)
""",
        },
        {
            "targetKey": "diff-view",
            "displayName": "DiffView",
            "typeId": "ai",
            "kind": "control",
            "aliases": ["代码差异视图", "Diff 对比"],
            "keywords": "ai diff view unified split 代码 差异 对比",
            "summary": "支持统一（UNIFIED）与并排（SPLIT）两种模式的代码补丁差异视图。",
            "module": "qfluentwidgets.components.widgets.diff_view",
            "importPath": "from qfluentwidgets import DiffView, DiffViewMode",
            "signature": "DiffView(diff_text='', parent=None, *, mode=DiffViewMode.UNIFIED, maxHeight=380)",
            "methods": "setDiff(text), setViewMode(mode)",
            "signals": "继承 QWidget",
            "code": """from qfluentwidgets import DiffView, DiffViewMode

diff_text = (
    "--- a/config.py\\n"
    "+++ b/config.py\\n"
    "@@ -1,2 +1,2 @@\\n"
    "-old_value = 1\\n"
    "+new_value = 2\\n"
)
view = DiffView(diff_text, mode=DiffViewMode.UNIFIED)
""",
        },
        {
            "targetKey": "approval-card",
            "displayName": "ApprovalCard",
            "typeId": "ai",
            "kind": "control",
            "aliases": ["人工审批卡片", "确认执行卡片"],
            "keywords": "ai approval card approve reject 审批 确认 卡片",
            "summary": "用于 AI 高风险动作人工确认的审批卡片，支持批准/拒绝、风险等级与补丁预览。",
            "module": "qfluentwidgets.components.widgets.ai_cards",
            "importPath": "from qfluentwidgets import ApprovalCard",
            "signature": "ApprovalCard(title, description='', parent=None, *, riskLevel='', details='', diff='', approveText='批准执行', rejectText='拒绝')",
            "methods": "approve(), reject()",
            "signals": "decided(object, str), approved(), rejected()",
            "code": """from qfluentwidgets import ApprovalCard

card = ApprovalCard("应用补丁", "将修改 1 个配置文件", riskLevel="low")
card.approved.connect(lambda: print("approved"))
card.rejected.connect(lambda: print("rejected"))
""",
        },
        {
            "targetKey": "citation-view",
            "displayName": "CitationView",
            "typeId": "ai",
            "kind": "control",
            "aliases": ["引用来源列表", "参考资料卡片"],
            "keywords": "ai citation view source 引用 来源 列表",
            "summary": "展示 AI 回答参考来源编号、标题、路径与摘录的可点击引用列表。",
            "module": "qfluentwidgets.components.widgets.ai_cards",
            "importPath": "from qfluentwidgets import CitationView, CitationItem",
            "signature": "CitationView(citations=(), parent=None, *, title='引用来源')",
            "methods": "setCitations(items)",
            "signals": "citationActivated(int)",
            "code": """from qfluentwidgets import CitationView, CitationItem

view = CitationView([
    CitationItem(1, "设计文档", "docs/项目分析与开发规划.md", "3.1 / 4.2 说明"),
])
view.citationActivated.connect(lambda idx: print("clicked:", idx))
""",
        },
    ],
    # ---------------- AI 对话：chat-native (custom) ----------------
    "chat-native": [
        {
            "targetKey": "chat-conversation-view",
            "displayName": "ChatConversationView",
            "typeId": "ai",
            "kind": "control",
            "aliases": ["原生对话视图", "多轮消息列表"],
            "keywords": "ai chat native conversation view 原生 对话 视图 消息流",
            "summary": "零 WebEngine 依赖的纯 Qt 多轮对话消息流容器，支持富文本与代码块混合渲染。",
            "module": "qfluentwidgets.components.widgets.chat",
            "importPath": "from qfluentwidgets import ChatConversationView, ChatRole",
            "signature": "ChatConversationView(parent=None)",
            "methods": "addMessage(role, text_or_segments, avatar=None, show_actions=False), clear()",
            "signals": "代码块复制与动作回调",
            "code": """from qfluentwidgets import ChatConversationView, ChatRole

conv = ChatConversationView()
conv.addMessage(ChatRole.USER, "你好，演示原生对话")
conv.addMessage(ChatRole.ASSISTANT, "已渲染纯 Qt 多轮消息流。")
""",
        },
        {
            "targetKey": "chat-message-widget",
            "displayName": "ChatMessageWidget",
            "typeId": "ai",
            "kind": "control",
            "aliases": ["单条对话消息", "消息行控件"],
            "keywords": "ai chat message widget 单条 消息 控件",
            "summary": "承载单条用户或助手消息（含头像、气泡、操作栏）的纯 Qt 消息组件。",
            "module": "qfluentwidgets.components.widgets.chat",
            "importPath": "from qfluentwidgets import ChatMessageWidget, ChatRole",
            "signature": "ChatMessageWidget(role=ChatRole.USER, text_or_segments='', avatar=None, show_actions=False, parent=None)",
            "methods": "角色与内容片段初始化渲染",
            "signals": "复制与操作回调",
            "code": """from qfluentwidgets import ChatMessageWidget, ChatRole

msg = ChatMessageWidget(ChatRole.ASSISTANT, "这是一条带操作栏的消息。", show_actions=True)
""",
        },
        {
            "targetKey": "code-block-widget",
            "displayName": "CodeBlockWidget",
            "typeId": "ai",
            "kind": "control",
            "aliases": ["代码块控件", "语法高亮代码框"],
            "keywords": "ai chat codeblock widget copy 代码块 高亮 复制",
            "summary": "纯 Qt 原生代码块展示组件，支持语言标签与一键复制代码。",
            "module": "qfluentwidgets.components.widgets.chat",
            "importPath": "from qfluentwidgets import CodeBlockWidget",
            "signature": "CodeBlockWidget(language='', code='', parent=None)",
            "methods": "支持语言标注与复制按钮",
            "signals": "copy 按钮触发剪贴板复制",
            "code": """from qfluentwidgets import CodeBlockWidget

block = CodeBlockWidget("python", "print('Hello Liber Gallery')")
""",
        },
        {
            "targetKey": "chat-bubble",
            "displayName": "ChatBubble",
            "typeId": "ai",
            "kind": "control",
            "aliases": ["对话气泡", "消息气泡"],
            "keywords": "ai chat bubble 对话 气泡",
            "summary": "区分用户与助手配色的轻量原生对话气泡容器。",
            "module": "qfluentwidgets.components.widgets.chat",
            "importPath": "from qfluentwidgets import ChatBubble, ChatRole",
            "signature": "ChatBubble(role, parent=None)",
            "methods": "addText(text)",
            "signals": "继承 QFrame",
            "code": """from qfluentwidgets import ChatBubble, ChatRole

bubble = ChatBubble(ChatRole.USER)
bubble.addText("ChatBubble 气泡组件示例")
""",
        },
    ],
}

for _entry, _spec in extensions():
    SPECS[_entry].append(_spec)
