window.DOCS_CUSTOM = [
  {
    id: 'top-navigation',
    title: '顶部导航窗口与导航栏',
    category: '窗口与导航',
    topGroup: 'custom',
    module: 'qfluentwidgets.window.fluent_window / components.navigation.top_navigation_bar',
    importHint: 'from qfluentwidgets import TopNavigationFluentWindow, TopNavigationBar',
    origin: 'custom',
    lead: '在官方侧边导航之外新增水平顶部导航方案，支持响应式宽度折叠与返回按钮，适合功能模块扁平、希望释放横向空间的数据与工具应用。',
    widgets: [
      {
        id: 'TopNavigationFluentWindow',
        name: 'TopNavigationFluentWindow',
        origin: 'custom',
        images: [
          { src: 'assets/top-navigation.png', alt: '完整顶部导航窗口示例', caption: 'TopNavigationFluentWindow 完整窗口效果' },
          { src: 'assets/acrylic-nav.png', alt: '亚克力导航窗口示例', caption: '亚克力导航窗口效果参考' }
        ],
        summary: '继承 `FluentWindowBase` 的水平导航主窗口，将导航项布置在顶部标题栏下方，可动态配置响应式折叠阈值。',
        difference: '相比 `FluentWindow`（左侧竖栏），横向内容区更宽，适合宽表格、绘图画布与仪表盘。',
        api: {
          importPath: 'from qfluentwidgets import TopNavigationFluentWindow, FluentIcon',
          signature: 'TopNavigationFluentWindow(parent=None, showReturnButton=False)',
          methods: '`addSubInterface(...)`、`removeInterface(...)`、`setResponsiveWidth(width)`',
          scenes: '监控大屏、图表平台、IDE 精简工作台'
        },
        code: `from qfluentwidgets import TopNavigationFluentWindow, FluentIcon

class TopWindow(TopNavigationFluentWindow):
    def __init__(self):
        super().__init__(showReturnButton=False)
        self.setResponsiveWidth(820)
        self.addSubInterface(home_page, FluentIcon.HOME, "概览")
        self.addSubInterface(chart_page, FluentIcon.PIE_SINGLE, "图表")
        self.addSubInterface(log_page, FluentIcon.DOCUMENT, "日志")`
      },
      {
        id: 'TopNavigationBar',
        name: 'TopNavigationBar',
        origin: 'custom',
        images: [{ src: 'assets/top-nav-bar.png', alt: 'TopNavigationBar 真实 Qt 渲染预览', caption: 'TopNavigationBar 组件预览' }],
        summary: '可独立嵌入任意 `QWidget` 的水平导航栏组件（配套 `TopNavigationBarPushButton`），支持图标/文字显隐切换、自定义选中色与 `QStackedWidget` 绑定。',
        api: {
          importPath: 'from qfluentwidgets import TopNavigationBar, FluentIcon',
          signature: 'TopNavigationBar(parent=None, showReturnButton=False)',
          methods: '`addItem(...)`、`addWidget(...)`、`insertItem(...)`、`removeWidget(...)`、`setCurrentItem(key)`、`setTextVisible(bool)`、`setSelectedColor(color)`、`setResponsiveWidth(w)`、`setReturnButtonVisible(bool)`、`setStackedWidget(sw)`'
        },
        code: `from qfluentwidgets import TopNavigationBar, FluentIcon

bar = TopNavigationBar(showReturnButton=True)
bar.addItem("home", FluentIcon.HOME, "Overview")
bar.addItem("widgets", FluentIcon.APPLICATION, "Widgets")
bar.setCurrentItem("widgets")
bar.setResponsiveWidth(760)`
      }
    ]
  },

  {
    id: 'drawer-window',
    title: '抽屉窗口',
    category: '窗口与导航',
    topGroup: 'custom',
    module: 'qfluentwidgets.window.drawer_window',
    importHint: 'from qfluentwidgets import DrawerWindow, Drawer',
    origin: 'custom',
    lead: '提供带半透明遮罩与平滑滑动动画的四方向抽屉容器，适合属性检查器、筛选面板与临时详情页。',
    widgets: [
      {
        id: 'DrawerWindow',
        name: 'DrawerWindow / Drawer',
        origin: 'custom',
        images: [{ src: 'assets/drawer-window.png', alt: 'DrawerWindow 右侧滑出抽屉真实预览', caption: 'DrawerWindow 右侧抽屉开启状态' }],
        summary: '`DrawerWindow` 内置 `left_drawer`、`right_drawer`、`top_drawer`、`bottom_drawer` 四个 `Drawer` 实例及点击遮罩自动关闭逻辑。',
        api: {
          importPath: 'from qfluentwidgets import DrawerWindow, Drawer',
          signature: 'DrawerWindow(parent=None)',
          methods: '`set_central_widget(widget)`、`show_drawer(direction: str, size: int=300, title: str=None)`、`hide_all_drawers()`；内容通过 `window.<dir>_drawer.content_layout` 添加',
          scenes: '侧边属性检查器、高级筛选抽屉、底部日志面板'
        },
        notes: [
          '注意参数顺序：`show_drawer(direction, size=300, title=None)` 中 `size` 在 `title` 之前，传入标题时建议显式写关键字参数 `title="..."`。'
        ],
        code: `from qfluentwidgets import DrawerWindow, BodyLabel

win = DrawerWindow()
win.resize(960, 640)
win.set_central_widget(main_content)

# 向右侧抽屉内容布局添加控件
win.right_drawer.content_layout.addWidget(BodyLabel("属性配置区"))
win.show_drawer("right", size=320, title="属性面板")`
      }
    ]
  },

  {
    id: 'hybrid-window',
    title: 'QML Hybrid 混合窗口',
    category: '窗口与导航',
    topGroup: 'custom',
    module: 'qfluentwidgets.hybrid',
    importHint: 'from qfluentwidgets.hybrid import FluentHybridWindow, HybridSplashScreen',
    origin: 'custom',
    extraDep: '非顶层导出 / 需 QtQuick',
    lead: '结合 Qt Widgets 业务页面与 QML 动效壳层（侧栏、标题栏、启动页），在保留 Widgets 生态的同时提升动效流畅度。',
    widgets: [
      {
        id: 'FluentHybridWindow',
        name: 'FluentHybridWindow',
        origin: 'custom',
        images: [{ src: 'assets/hybrid-window.gif', alt: 'QML Hybrid 窗口动效预览', caption: 'FluentHybridWindow 动效预览（754 KB 轻量化 GIF）' }],
        summary: '继承 `FluentWindowBase`，通过 `qfluentwidgets.hybrid` 内置的 QML 壳层与通信桥渲染导航动效。',
        api: {
          importPath: 'from qfluentwidgets.hybrid import FluentHybridWindow',
          signature: 'FluentHybridWindow(parent=None)',
          methods: '`addSubInterface(...)`、`toggleSidebar()`'
        },
        code: `from qfluentwidgets.hybrid import FluentHybridWindow
from qfluentwidgets import FluentIcon

win = FluentHybridWindow()
win.addSubInterface(home_page, FluentIcon.HOME, "首页")
win.show()`
      },
      {
        id: 'HybridSplashScreen',
        name: 'HybridSplashScreen (别名 QmlSplashScreen)',
        origin: 'custom',
        images: [{ src: 'assets/hybrid-splash.png', alt: 'HybridSplashScreen 启动页预览', caption: 'QML 动态启动页静态预览' }],
        summary: 'QML 实现的带渐变与过渡动画启动页，支持亮暗色、图标颜色、标题与描述文案配置。',
        api: {
          importPath: 'from qfluentwidgets.hybrid import HybridSplashScreen, QmlSplashScreen',
          signature: 'HybridSplashScreen(parent=None)',
          methods: '`setIcon(icon)`、`setTitle(text)`、`setDescription(text)`、`setIconColor(color)`、`setDark(bool)`、`showFor(ms)`'
        },
        code: `from qfluentwidgets.hybrid import HybridSplashScreen

splash = HybridSplashScreen()
splash.setTitle("Desktop Studio")
splash.setDescription("正在初始化工作区...")
splash.setDark(True)
splash.showFor(1800)`
      }
    ]
  },

  {
    id: 'splitter',
    title: '分割器',
    category: '布局与卡片',
    topGroup: 'custom',
    module: 'qfluentwidgets.components.layout.splitter',
    importHint: 'from qfluentwidgets import FluentSplitter, DragOnlySplitter',
    origin: 'custom',
    lead: '扩展原生 `QSplitter`，提供带折叠按钮的 `FluentSplitter` 与极简仅拖拽 `DragOnlySplitter`。',
    widgets: [
      {
        id: 'FluentSplitter',
        name: 'FluentSplitter / DragOnlySplitter',
        origin: 'custom',
        images: [{ src: 'assets/splitter.png', alt: '分割器控件示例预览', caption: 'FluentSplitter（含折叠手柄）与 DragOnlySplitter' }],
        summary: '`FluentSplitter` 使用 `FluentSplitterHandle` 与 `CollapseButton` 支持一键收起/展开相邻面板；`DragOnlySplitter` 移除折叠按钮，提供清爽的拖拽分割线。',
        difference: '需要可折叠侧栏/底部控制台选 `FluentSplitter`；只希望调整画布或分栏比例且避免误点折叠时选 `DragOnlySplitter`。',
        api: {
          importPath: 'from qfluentwidgets import FluentSplitter, DragOnlySplitter',
          signature: 'FluentSplitter(orientation=Qt.Horizontal, parent=None) | DragOnlySplitter(orientation=Qt.Horizontal, parent=None)',
          methods: '兼容 `QSplitter`：`addWidget()`、`setSizes()`、`setOrientation()`'
        },
        code: `from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTextEdit
from qfluentwidgets import FluentSplitter, DragOnlySplitter

splitter = FluentSplitter(Qt.Horizontal)
splitter.addWidget(QTextEdit("左侧导航"))
splitter.addWidget(QTextEdit("主工作区"))

drag_only = DragOnlySplitter(Qt.Vertical)
drag_only.addWidget(QTextEdit("上部视图"))
drag_only.addWidget(QTextEdit("下部日志"))`
      }
    ]
  },

  {
    id: 'menu-bar',
    title: '菜单栏',
    category: '窗口与导航',
    topGroup: 'custom',
    module: 'qfluentwidgets.components.widgets.menu_bar',
    importHint: 'from qfluentwidgets import MenuBar, MenuBarItem',
    origin: 'custom',
    lead: '贴合 Fluent 视觉样式的应用顶栏菜单，可直接嵌入 `FluentWindow.setMenuBar()`。',
    widgets: [
      {
        id: 'MenuBar',
        name: 'MenuBar / MenuBarItem',
        origin: 'custom',
        images: [{ src: 'assets/menu-bar.png', alt: 'MenuBar 菜单栏示例预览', caption: 'Fluent 风格应用菜单栏' }],
        summary: '替代原生 `QMenuBar`，统一亮暗色背景与圆角弹出菜单（配合 `RoundMenu` / `CheckableMenu`）。',
        api: {
          importPath: 'from qfluentwidgets import MenuBar, RoundMenu, Action, FluentIcon',
          signature: 'MenuBar(parent=None)',
          methods: '`addMenu(text, menu)`、`addCheckableMenu(...)`、`insertMenu(...)`、`removeMenu(...)`、`menus()`、`menuItemAt(i)`、`clear()`、`count()`'
        },
        code: `from qfluentwidgets import MenuBar, RoundMenu, Action, FluentIcon

bar = MenuBar()
file_menu = RoundMenu("文件", bar)
file_menu.addAction(Action(FluentIcon.FOLDER, "打开工程"))
file_menu.addAction(Action(FluentIcon.SAVE, "保存"))
bar.addMenu("文件", file_menu)`
      }
    ]
  },

  {
    id: 'command-bar',
    title: '命令栏（增强）',
    category: '窗口与导航',
    topGroup: 'custom',
    module: 'qfluentwidgets.components.widgets.{command_bar, command_bar_views}',
    importHint: 'from qfluentwidgets import VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, DockPosition',
    origin: 'enhanced',
    lead: '在官方水平 `CommandBar` 基础上新增垂直、响应式自动溢出与四边拖拽停靠能力，并提供对应的 Flyout View 封装。',
    widgets: [
      {
        id: 'EnhancedCommandBars',
        name: 'VerticalCommandBar / ResponsiveCommandBar / MovableCommandBar',
        origin: 'enhanced',
        images: [
          { src: 'assets/command-bar.png', alt: '水平与垂直命令栏预览', caption: '水平与垂直命令栏' },
          { src: 'assets/command-bar-movable.png', alt: '可拖拽停靠命令栏预览', caption: 'MovableCommandBar 四边停靠' }
        ],
        summary: '`VerticalCommandBar` 适合侧边工具列；`ResponsiveCommandBar` 在空间不足时自动将溢出动作收纳到「更多」菜单；`MovableCommandBar` 支持拖拽停靠至父容器四边（配合 `DockPosition` 枚举）。',
        api: {
          importPath: 'from qfluentwidgets import VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, DockPosition',
          methods: '`setResponsive(bool)`、`isResponsive()`、`setDockPosition(DockPosition)`、`dockPosition()`、`addAction(action)`、`addHiddenAction(action)`'
        },
        notes: [
          '注意源码现状：`CommandBar` 基类间距设置方法存在历史拼写 `setSpaing()`，使用 View 封装类时已提供标准命名 `setSpacing()`。'
        ],
        code: `from qfluentwidgets import MovableCommandBar, DockPosition, Action, FluentIcon

cmd = MovableCommandBar()
cmd.setResponsive(True)
cmd.setDockPosition(DockPosition.TOP)
cmd.addAction(Action(FluentIcon.ADD, "新建"))
cmd.addAction(Action(FluentIcon.EDIT, "编辑"))
cmd.addAction(Action(FluentIcon.DELETE, "删除"))`
      },
      {
        id: 'CommandBarViews',
        name: 'VerticalCommandBarView / ResponsiveCommandBarView / MovableCommandBarView',
        origin: 'custom',
        extraDep: '非顶层导出',
        summary: '继承 `FlyoutViewBase` 的命令栏视图封装，适合直接传入 `Flyout.make(...)` 使用，未在顶层 `qfluentwidgets` 自动导出。',
        api: {
          importPath: 'from qfluentwidgets.components.widgets.command_bar_views import VerticalCommandBarView, ResponsiveCommandBarView, MovableCommandBarView',
          methods: '`setButtonTight(bool)`、`setSpacing(int)`、`resizeToSuitableWidth()` / `resizeToSuitableHeight()`'
        },
        code: `from qfluentwidgets.components.widgets.command_bar_views import ResponsiveCommandBarView
from qfluentwidgets import Action, FluentIcon

view = ResponsiveCommandBarView()
view.setResponsive(True)
view.addAction(Action(FluentIcon.COPY, "复制"))
view.resizeToSuitableWidth()`
      }
    ]
  },

  {
    id: 'tool-panel',
    title: '工具面板',
    category: '窗口与导航',
    topGroup: 'custom',
    module: 'qfluentwidgets.components.widgets.{tool_panel, tool_panel_views}',
    importHint: 'from qfluentwidgets import VerticalToolPanel',
    origin: 'custom',
    lead: '面向绘图、标注、CAD 与图像编辑软件的紧凑工具面板，支持数据字典驱动、子工具弹出与互斥选中。',
    widgets: [
      {
        id: 'VerticalToolPanel',
        name: 'VerticalToolPanel',
        origin: 'custom',
        images: [{ src: 'assets/tool-panel.png', alt: '垂直工具面板示例预览', caption: 'VerticalToolPanel 工具切换效果' }],
        summary: '基于 `ToolPanel` 与 `ToolPanelButton`（支持 `subOptionChanged` 子工具切换），适合放置画笔、矩形、测距、放大等互斥工具。',
        api: {
          importPath: 'from qfluentwidgets import VerticalToolPanel',
          signature: 'VerticalToolPanel(parent=None)',
          methods: '`addTool(data: dict)`、`addTools(list)`、`setTools(list)`、`currentTool()`、`setCurrentTool(btn)`、`clearTools()`、`setOrientation(orient)`',
          signals: '`toolClicked(ToolPanelButton)`、`toolChanged(ToolPanelButton)`'
        },
        code: `from qfluentwidgets import VerticalToolPanel, FluentIcon, DrawIcon

panel = VerticalToolPanel()
panel.addTools([
    {"icon": DrawIcon.CURSOR, "text": "选择", "id": "select"},
    {"icon": DrawIcon.LINE, "text": "直线", "id": "line"},
    {"icon": DrawIcon.RECTANGLE, "text": "矩形", "id": "rect"},
])
panel.toolChanged.connect(lambda btn: print("active tool:", btn.toolData()))`
      },
      {
        id: 'ToolPanelViews',
        name: 'ToolPanel View 封装家族',
        origin: 'custom',
        extraDep: '非顶层导出',
        summary: '提供 `VerticalToolPanelView`、`HorizontalToolPanelView`（均继承 `FlyoutViewBase`）、`ScrollableToolPanelView` 与 `ResponsiveToolPanelView`（空间不足自动启用滚动条）。',
        api: {
          importPath: 'from qfluentwidgets.components.widgets.tool_panel_views import VerticalToolPanelView, HorizontalToolPanelView, ScrollableToolPanelView, ResponsiveToolPanelView'
        },
        code: `from PySide6.QtCore import Qt
from qfluentwidgets.components.widgets.tool_panel_views import ResponsiveToolPanelView

panel_view = ResponsiveToolPanelView(orientation=Qt.Vertical)
panel_view.setButtonTight(True)`
      }
    ]
  },

  {
    id: 'color-pickers',
    title: '扩展颜色选择器',
    category: '日期与弹窗',
    topGroup: 'custom',
    module: 'qfluentwidgets.components.dialog_box.{circle_color_picker, color_palette, color_picker_button, screen_color_picker}',
    importHint: 'from qfluentwidgets import CircleColorPicker, ScreenColorPicker, ColorPalette, DropDownColorPalette, ColorButton',
    origin: 'custom',
    lead: '在官方 `ColorDialog` 基础上补充圆形预设色板、全局屏幕吸色器、下拉色板及四类一体化颜色按钮。',
    images: [{ src: 'assets/color-picker.png', alt: '扩展颜色选择器集合预览', caption: '圆形色板、下拉色板与一体化颜色按钮' }],
    widgets: [
      {
        id: 'CircleColorPicker',
        name: 'CircleColorPicker',
        origin: 'custom',
        summary: '横向排列的圆形预设色块组件，支持右键移除、追加自定义颜色及实时选中反馈。',
        api: {
          importPath: 'from qfluentwidgets import CircleColorPicker',
          signature: 'CircleColorPicker(colors=None, parent=None)',
          methods: '`setColors(list)`、`setColor(color)`、`color()`、`addColor(color)`、`removeColor(color)`',
          signals: '`colorChanged(QColor)`、`addColorClicked()`、`colorRemoved(QColor)`、`colorAdded(QColor)`、`colorsChanged(list)`'
        },
        code: `from qfluentwidgets import CircleColorPicker

picker = CircleColorPicker(colors=["#009faa", "#0f6cbd", "#107c10", "#d83b01"])
picker.colorChanged.connect(lambda c: print("selected:", c.name()))`
      },
      {
        id: 'ScreenColorPicker',
        name: 'ScreenColorPicker',
        origin: 'custom',
        summary: '全屏放大镜式像素吸色器（基于 `ScreenColorPickerOverlay`），支持滚轮缩放倍率、鼠标取色与 Esc 取消。',
        api: {
          importPath: 'from qfluentwidgets import ScreenColorPicker',
          signature: 'ScreenColorPicker(color=Qt.white, parent=None)',
          methods: '`startPicking()`、`setColor(color)`',
          signals: '`colorChanged(QColor)`'
        },
        code: `from qfluentwidgets import ScreenColorPicker

eyedropper = ScreenColorPicker()
eyedropper.colorChanged.connect(lambda c: print("picked:", c.name()))
eyedropper.startPicking()`
      },
      {
        id: 'ColorPaletteAndButtons',
        name: 'ColorPalette / DropDownColorPalette / ColorButton 家族',
        origin: 'custom',
        summary: '`ColorPalette` 为类似 Office 的主题色与标准色浮层网格；`DropDownColorPalette` 是其下拉按钮封装；`ColorButton` 集成吸色、色板、预设圆点与 `ColorDialog`（另有专注单一入口的 `ColorDialogButton`、`CircleColorButton`、`ScreenColorButton`）。',
        api: {
          importPath: 'from qfluentwidgets import ColorPalette, DropDownColorPalette, ColorButton, ColorDialogButton, CircleColorButton, ScreenColorButton',
          signature: 'ColorButton(color, title, parent=None, icon=None, showPreview=True, customColors=None)',
          signals: '`colorChanged(QColor)` / `colorSelected(QColor)`'
        },
        code: `from PySide6.QtGui import QColor
from qfluentwidgets import ColorButton, DropDownColorPalette, FluentIcon

btn = ColorButton(QColor("#009faa"), "描边颜色")
btn.colorChanged.connect(lambda c: print(c.name()))

dd_palette = DropDownColorPalette(FluentIcon.PALETTE)`
      }
    ]
  },

  {
    id: 'vispy',
    title: 'Vispy 2D/3D 与交互绘图',
    category: '图表与绘图',
    topGroup: 'custom',
    module: 'qfluentwidgets.components.vispy',
    importHint: 'from qfluentwidgets import VispyWidget2D, VispyWidget3D, DrawingView, InteractiveDrawingWidget',
    origin: 'custom',
    extraDep: '需安装 [full]',
    lead: '基于 Vispy 的 GPU 加速 2D/3D 可视化与交互式 CAD/矢量图元编辑框架，已由 `qfluentwidgets` 顶层导出（导入安全，缺失依赖时提供 `VISPY_AVAILABLE` 标记）。',
    widgets: [
      {
        id: 'VispyWidget2D',
        name: 'VispyWidget2D',
        origin: 'custom',
        extraDep: '需 [full]',
        images: [{ src: 'assets/vispy-2d.png', alt: 'Vispy 2D 绘图场景预览', caption: 'VispyWidget2D 曲线、散点与图形叠加' }],
        summary: '封装 2D 网格、缩放平移相机与常见图元管理接口，适合波形监测、轨迹回放与二维标注。',
        api: {
          importPath: 'from qfluentwidgets import VispyWidget2D, VISPY_AVAILABLE',
          signature: 'VispyWidget2D(parent=None)',
          methods: '`set_theme(theme)`、`add_line(...)`、`add_markers(...)`、`add_rectangle(...)`、`add_ellipse(...)`、`add_polygon(...)`、`add_image(...)`、`add_text(...)`、`remove_visual(id)`、`update_visual(...)`、`set_visible(id, bool)`、`clear_all()`、`auto_range()`',
          signals: '`visualAdded(str)`、`visualRemoved(str)`'
        },
        code: `import numpy as np
from qfluentwidgets import VispyWidget2D, VISPY_AVAILABLE

if VISPY_AVAILABLE:
    w2d = VispyWidget2D()
    x = np.linspace(0, 10, 200)
    w2d.add_line("sin", np.column_stack([x, np.sin(x)]), color=(0.0, 0.62, 0.67, 1.0))
    w2d.auto_range()`
      },
      {
        id: 'VispyWidget3D',
        name: 'VispyWidget3D',
        origin: 'custom',
        extraDep: '需 [full]',
        images: [{ src: 'assets/vispy-3d.png', alt: 'Vispy 3D 绘图场景预览', caption: 'VispyWidget3D 点云与 3D 坐标系' }],
        summary: '封装 3D 相机（默认 `turntable`）与点云、网格、曲面、体渲染能力，适合点云查看与传感器仿真可视化。',
        api: {
          importPath: 'from qfluentwidgets import VispyWidget3D',
          signature: 'VispyWidget3D(parent=None, camera_mode: str="turntable")',
          methods: '`add_points(...)`、`add_line3d(...)`、`add_mesh(...)`、`add_surface(...)`、`add_volume(...)`、`add_axes(...)`、`add_gridlines(...)`、`add_text3d(...)`、`set_view(...)`、`auto_range()`',
          signals: '`visualAdded(str)`、`visualRemoved(str)`'
        },
        code: `import numpy as np
from qfluentwidgets import VispyWidget3D

w3d = VispyWidget3D(camera_mode="turntable")
pts = np.random.normal(size=(800, 3))
w3d.add_points("cloud", pts, size=4)
w3d.add_axes()
w3d.auto_range()`
      },
      {
        id: 'InteractiveDrawingWidget',
        name: 'DrawingView / InteractiveDrawingWidget',
        origin: 'custom',
        extraDep: '需 [full]',
        images: [{ src: 'assets/vispy-drawing.png', alt: '交互式几何绘图画布预览', caption: 'InteractiveDrawingWidget 图元绘制与编辑' }],
        summary: '`InteractiveDrawingWidget` 是完整交互画布（含图层、选择、坐标换算与贝塞尔/圆弧/多边形图元管理）；`DrawingView` 在其外层封装了属性配置面板（`ConfigPanel`）。',
        api: {
          importPath: 'from qfluentwidgets import DrawingView, InteractiveDrawingWidget, InteractionMode, LayerManager',
          signature: 'InteractiveDrawingWidget(parent=None, scale_factor=1.0, origin_offset=(0.0, 0.0), grid_size=100.0, grid_spacing=10.0)',
          methods: '`addLine`、`addBezierCurve`、`addArc`、`addCircle`、`addRectangle`、`addPolygon`、`addMarkers`、`addImage`、`addImageFromFile`、`removePrimitive`、`updatePrimitive`、`getPrimitiveData`、`clearAll`',
          signals: '`primitiveAdded(str)`、`primitiveRemoved(str)`、`selectionChanged(list)`、`interactionModeChanged(InteractionMode)`、`primitiveMoved(list, float, float)`'
        },
        code: `from qfluentwidgets import InteractiveDrawingWidget

canvas = InteractiveDrawingWidget(
    scale_factor=1.0,
    origin_offset=(0.0, 0.0),
    grid_size=100.0,
    grid_spacing=10.0
)
canvas.addCircle("c1", center=(0, 0), radius=15)
canvas.primitiveMoved.connect(lambda ids, dx, dy: print("moved:", ids, dx, dy))`
      }
    ]
  },

  {
    id: 'echarts',
    title: 'ECharts 图表',
    category: '图表与绘图',
    topGroup: 'custom',
    module: 'qfluentwidgets.components.charts',
    importHint: 'from qfluentwidgets.components.charts import EChartsWidget, register_chart',
    origin: 'custom',
    extraDep: '非顶层导出 / 需 QtWebEngine',
    lead: '基于 `FramelessWebEngineView` 封装 ECharts 容器、全局图表管理器与 10+ 类图表预设函数。',
    widgets: [
      {
        id: 'EChartsWidget',
        name: 'EChartsWidget / EChartsWidgetStrict',
        origin: 'custom',
        extraDep: '需 QtWebEngine',
        images: [
          { src: 'assets/echarts-dynamic.png', alt: 'ECharts 动态时序折线图预览', caption: 'EChartsWidget 动态数据推送' },
          { src: 'assets/echarts-view.png', alt: 'ChartManager 预设图表预览', caption: 'ChartManager 多图管理与预设' }
        ],
        summary: '`EChartsWidget` 提供内置右键菜单、点击事件桥接与增量推送；需要更严格资源/关闭生命周期控制时可使用 `qfluentwidgets.components.charts.echarts_widget_strict.EChartsWidgetStrict`。',
        api: {
          importPath: 'from qfluentwidgets.components.charts import EChartsWidget',
          signature: 'EChartsWidget(parent=None)',
          methods: '`setOption(option)`、`pushData(data)`、`contextMenuEvent(event)`',
          signals: '`chartClicked(dict)`、`pageReloaded()`'
        },
        code: `from qfluentwidgets.components.charts import EChartsWidget, register_chart
from qfluentwidgets.components.charts.presets import basic_line_chart

chart = EChartsWidget()
option = basic_line_chart(
    x_data=["周一", "周二", "周三", "周四", "周五"],
    y_data=[120, 200, 150, 260, 190],
    title="访问趋势"
)
chart.setOption(option)
register_chart("traffic", chart, option)
chart.chartClicked.connect(lambda info: print("clicked:", info))`
      },
      {
        id: 'ChartManager',
        name: 'ChartManager 与 presets 预设库',
        origin: 'custom',
        summary: '提供 `register_chart`、`update_chart`、`reload_chart`、`reload_all_charts`、`get_chart_config`、`unregister_chart`、`get_registered_charts` 管理多图生命周期。`presets` 子模块包含折线、柱状、环形/饼图、散点、SVG/地理地图、K 线、雷达、树图/矩形树图/旭日图、仪表盘、3D 与 `managed_*` 增强预设。',
        api: {
          importPath: 'from qfluentwidgets.components.charts import ChartManager, get_chart_manager, register_chart, update_chart',
          signals: '`ChartManager.chartReloaded()`、`dataUpdated(dict)`'
        },
        code: `from qfluentwidgets.components.charts.presets import (
    basic_bar_chart, donut_chart, basic_gauge_chart, managed_basic_line_chart
)`
      }
    ]
  },

  {
    id: 'chat-streaming',
    title: '流式对话 (WebEngine)',
    category: '聊天',
    topGroup: 'custom',
    module: 'qfluentwidgets.components.chat_web',
    importHint: 'from qfluentwidgets.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE',
    origin: 'custom',
    extraDep: '非顶层导出 / 需 QtWebEngine',
    lead: '基于 `QWebEngineView` + `marked` + `highlight.js` + `KaTeX` 构建的 AI 流式对话组件，支持离线打包静态前端资源与主题联动。',
    callout: {
      type: 'info',
      text: '打包提示：`setup.py` 已将 `chat_web/web/**` 静态资源加入 `package_data`。构建 wheel 时请使用 `python -m build --sdist --wheel` 以避开 Windows 长路径限制。'
    },
    widgets: [
      {
        id: 'StreamingChatView',
        name: 'StreamingChatView',
        origin: 'custom',
        extraDep: '需 QtWebEngine',
        summary: '面向 LLM 流式回复场景的高质量对话视图，导出 `WEBENGINE_AVAILABLE` 布尔标记供运行时安全降级至原生 `ChatConversationView`。',
        difference: '相比纯 Qt `ChatConversationView`，`StreamingChatView` 原生支持完整 Markdown、表格、LaTeX/KaTeX 数学公式、多语言代码高亮与流式增量 append；代价是需要 `QtWebEngine` 依赖与更高内存占用。',
        api: {
          importPath: 'from qfluentwidgets.components.chat_web import StreamingChatView, ChatBridge, WEBENGINE_AVAILABLE',
          signature: 'StreamingChatView(parent=None)',
          methods: '`setTheme(theme)`、`appendMessage(role, content)`、`beginStream(role)`、`appendStream(msg_id, chunk)`、`endStream(msg_id)`、`removeMessage(msg_id)`、`clear()`、`scrollToBottom()`',
          signals: '`copyRequested(str, str)`、`actionRequested(str, str)`、`pageReady()`、`scrollStateChanged(bool)`'
        },
        code: `from qfluentwidgets.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE

if WEBENGINE_AVAILABLE:
    chat = StreamingChatView()
    chat.setTheme("dark")
    chat.appendMessage("user", "解释一下 PySide6 的信号槽")

    msg_id = chat.beginStream("assistant")
    chat.appendStream(msg_id, "**信号槽**用于对象间解耦通信：\\n\\n")
    chat.appendStream(msg_id, "\`\`\`python\\nbtn.clicked.connect(handler)\\n\`\`\`")
    chat.endStream(msg_id)
    chat.copyRequested.connect(lambda mid, text: print("copied:", len(text)))`
      }
    ]
  },

  {
    id: 'chat-native',
    title: '原生对话 (纯 Qt)',
    category: '聊天',
    topGroup: 'custom',
    module: 'qfluentwidgets.components.widgets.chat',
    importHint: 'from qfluentwidgets import ChatConversationView, ChatMessageWidget, ChatRole',
    origin: 'custom',
    lead: '无需 WebEngine、零额外第三方依赖的纯 Qt Fluent 2 风格对话气泡与会话视图，已由顶层 `qfluentwidgets` 直接导出。',
    images: [{ src: 'assets/chat-native.png', alt: '原生 ChatConversationView 真实 Qt 渲染预览', caption: 'ChatConversationView 气泡、时间戳、代码高亮与操作栏预览' }],
    widgets: [
      {
        id: 'ChatConversationView',
        name: 'ChatConversationView',
        origin: 'custom',
        summary: '继承 `SmoothScrollArea` 的会话容器，内置时间戳标签、自动滚动到底部与消息列表管理。',
        difference: '轻量、启动瞬时完成、无需 `QtWebEngine`；适合日志对话、工单回复或无 WebEngine 部署环境的离线桌面端。',
        api: {
          importPath: 'from qfluentwidgets import ChatConversationView, ChatRole',
          signature: 'ChatConversationView(parent=None)',
          methods: '`addTimestamp(text)`、`addMessage(role, text_or_segments="", avatar=None, show_actions=False)`、`messages()`、`clear()`',
          signals: '`messageAdded(ChatMessageWidget)`'
        },
        code: `from qfluentwidgets import ChatConversationView, ChatRole

cv = ChatConversationView()
cv.addTimestamp("今天 14:30")
cv.addMessage(ChatRole.USER, "如何切换暗色主题并设置主色？")

# 注意：text_or_segments 中代码块必须是 (language, code) 二元组，而非 dict
cv.addMessage(
    ChatRole.ASSISTANT,
    [
        "调用 setTheme 与 setThemeColor 即可：",
        ("python", "setTheme(Theme.DARK)\\nsetThemeColor('#009faa')"),
    ],
    show_actions=True
)`
      },
      {
        id: 'ChatMessageWidget',
        name: 'ChatMessageWidget / CodeBlockWidget / ChatBubble',
        origin: 'custom',
        summary: '单条消息组件与内置轻量 Python 高亮代码块，搭配 `ChatMessageActionBar` 提供复制、编辑、删除三个交互信号。',
        api: {
          importPath: 'from qfluentwidgets import ChatMessageWidget, CodeBlockWidget, ChatBubble, ChatMessageActionBar, ChatTimestampLabel',
          signature: 'ChatMessageWidget(role=ChatRole.USER, text_or_segments="", avatar=None, show_actions=False, parent=None)',
          methods: '`role()`、`segments()`、`plainText()`、`setSegments(list)`；`CodeBlockWidget.setCode(code)`、`copyCode()`',
          signals: '`copyClicked()`、`editClicked()`、`deleteClicked()`；`CodeBlockWidget.copied(str)`'
        },
        code: `from qfluentwidgets import CodeBlockWidget

block = CodeBlockWidget(language="python", code="print('hello fluent')")
block.copied.connect(lambda code: print("copied chars:", len(code)))`
      }
    ]
  },

  {
    id: 'extra-icons',
    title: 'AntDesignIcon 与 DrawIcon',
    category: '通用与扩展图标',
    topGroup: 'custom',
    module: 'qfluentwidgets.common.icon',
    importHint: 'from qfluentwidgets import AntDesignIcon, DrawIcon',
    origin: 'custom',
    lead: '在官方 `FluentIcon` 之外新增两套主题自适应 SVG 图标枚举：包含 600 个常用图标的 `AntDesignIcon`，以及 9 个绘图专用图标的 `DrawIcon`。',
    images: [{ src: 'assets/official-labels-icons.png', alt: '三套图标对比预览', caption: 'FluentIcon / AntDesignIcon / DrawIcon 实拍对比' }],
    widgets: [
      {
        id: 'AntDesignIcon',
        name: 'AntDesignIcon / DrawIcon',
        origin: 'custom',
        summary: '均继承自 `FluentIconBase`，可直接传入任意按钮、菜单、导航项与 `IconWidget`，自动随亮暗色切换 SVG 着色。',
        api: {
          importPath: 'from qfluentwidgets import AntDesignIcon, DrawIcon, ToolButton',
          methods: '`AntDesignIcon` 共 600 个枚举（注意名称如 `ZOOMIN` 而非 `ZOOM_IN`，且无 `GITHUB`——GitHub 图标请用 `FluentIcon.GITHUB`）。`DrawIcon` 全部 9 个成员：`CIRCLE`、`CURSOR`、`CURVE`、`ELLIPSE`、`LINE`、`MOVE`、`POINT`、`POLYGON`、`RECTANGLE`。'
        },
        code: `from qfluentwidgets import AntDesignIcon, DrawIcon, FluentIcon, ToolButton

zoom_btn = ToolButton(AntDesignIcon.ZOOMIN)
api_btn = ToolButton(AntDesignIcon.API)
line_btn = ToolButton(DrawIcon.LINE)
rect_btn = ToolButton(DrawIcon.RECTANGLE)
gh_btn = ToolButton(FluentIcon.GITHUB)`
      }
    ]
  }
];
