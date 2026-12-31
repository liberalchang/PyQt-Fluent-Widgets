window.DOCS_CUSTOM = [
  {
    "id": "top-navigation",
    "title": "顶部导航窗口与导航栏",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "fluentkit.window.fluent_window / components.navigation.top_navigation_bar",
    "importHint": "from fluentkit import TopNavigationFluentWindow, TopNavigationBar",
    "origin": "custom",
    "lead": "在官方侧边导航之外新增水平顶部导航方案，支持响应式双阈值宽度折叠（`hideWidth` / `showWidth`）与返回按钮。",
    "widgets": [
      {
        "id": "TopNavigationFluentWindow",
        "name": "TopNavigationFluentWindow",
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/top-navigation/TopNavigationFluentWindow.png",
            "alt": "TopNavigationFluentWindow 控件截图",
            "caption": "TopNavigationFluentWindow"
          }
        ],
        "summary": "继承 `FluentWindowBase` 的水平导航主窗口，将导航项置于标题栏下方，适合希望释放横向空间的数据与工具应用。",
        "difference": "相比左侧竖栏 `FluentWindow`，横向工作区更宽；注意 `setResponsiveWidth(hideWidth, showWidth)` 必须传入两个宽度阈值（迟滞防抖）。",
        "api": {
          "importPath": "from fluentkit import TopNavigationFluentWindow, FluentIcon",
          "signature": "TopNavigationFluentWindow(parent=None, showReturnButton=False)",
          "methods": "`addSubInterface(...)`、`removeInterface(...)`、`setResponsiveWidth(hideWidth, showWidth)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom fluentkit import TopNavigationFluentWindow, FluentIcon\n\nclass TopWindow(TopNavigationFluentWindow):\n    def __init__(self):\n        super().__init__(showReturnButton=False)\n        self.resize(960, 620)\n        self.setResponsiveWidth(820, 900)\n\n        home_page = QWidget(self)\n        home_page.setObjectName(\"homePage\")\n        chart_page = QWidget(self)\n        chart_page.setObjectName(\"chartPage\")\n        log_page = QWidget(self)\n        log_page.setObjectName(\"logPage\")\n\n        self.addSubInterface(home_page, FluentIcon.HOME, \"概览\")\n        self.addSubInterface(chart_page, FluentIcon.PIE_SINGLE, \"图表\")\n        self.addSubInterface(log_page, FluentIcon.DOCUMENT, \"日志\")\n\nif __name__ == \"__main__\":\n    app = QApplication(sys.argv)\n    win = TopWindow()\n    win.show()\n    sys.exit(app.exec())"
      },
      {
        "id": "TopNavigationBar",
        "name": "TopNavigationBar",
        "aliases": [
          "TopNavigationBarPushButton"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/top-navigation/TopNavigationBar.png",
            "alt": "TopNavigationBar 控件截图",
            "caption": "TopNavigationBar"
          }
        ],
        "summary": "可独立嵌入任意 `QWidget` 的水平导航栏组件（子项 `TopNavigationBarPushButton`），支持图标/文字显隐切换、自定义选中色与 `QStackedWidget` 绑定。",
        "api": {
          "importPath": "from fluentkit import TopNavigationBar, FluentIcon",
          "signature": "TopNavigationBar(parent=None, showReturnButton=False)",
          "methods": "`addItem(...)`、`addWidget(...)`、`insertItem(...)`、`removeWidget(...)`、`setCurrentItem(key)`、`setTextVisible(bool)`、`setSelectedColor(color)`、`setResponsiveWidth(hideWidth, showWidth)`、`setReturnButtonVisible(bool)`、`setStackedWidget(sw)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit import TopNavigationBar, FluentIcon\n\napp = QApplication(sys.argv)\nbar = TopNavigationBar(showReturnButton=True)\nbar.addItem(\"home\", FluentIcon.HOME, \"Overview\")\nbar.addItem(\"widgets\", FluentIcon.APPLICATION, \"Widgets\")\nbar.setCurrentItem(\"widgets\")\nbar.setResponsiveWidth(760, 840)\nbar.resize(900, 56)\nbar.show()\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "drawer-window",
    "title": "抽屉窗口",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "fluentkit.window.drawer_window",
    "importHint": "from fluentkit import DrawerWindow, Drawer",
    "origin": "custom",
    "lead": "提供带半透明遮罩与平滑滑动动画的四方向抽屉容器，适合属性检查器、筛选面板与临时详情页。",
    "widgets": [
      {
        "id": "DrawerWindow",
        "name": "DrawerWindow / Drawer",
        "aliases": [
          "Drawer"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/drawer-window/DrawerWindow.png",
            "alt": "DrawerWindow / Drawer 控件截图",
            "caption": "DrawerWindow / Drawer"
          }
        ],
        "summary": "`DrawerWindow` 内置 `left_drawer`、`right_drawer`、`top_drawer`、`bottom_drawer` 四个 `Drawer` 实例及点击遮罩自动关闭逻辑。",
        "api": {
          "importPath": "from fluentkit import DrawerWindow, Drawer, BodyLabel",
          "signature": "DrawerWindow(parent=None)",
          "methods": "`set_central_widget(widget)`、`show_drawer(direction: str, size: int=300, title: str=None)`、`hide_all_drawers()`；内容添加至 `window.<dir>_drawer.content_layout`"
        },
        "notes": [
          "参数顺序：`show_drawer(direction, size=300, title=None)` 中 `size` 在 `title` 之前，建议显式使用关键字参数。",
          "Gallery 下 `drawer-window/window-material` 窗口与材质验收页（`WindowMaterialPage`）及 `WindowMaterialController` API 见 [Fluent 窗口材质与表面解析 API](#/common-utils/WindowMaterialAPIs)。"
        ],
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom fluentkit import DrawerWindow, BodyLabel\n\napp = QApplication(sys.argv)\nwin = DrawerWindow()\nwin.resize(960, 640)\n\nmain_content = QWidget(win)\nQVBoxLayout(main_content).addWidget(BodyLabel(\"主工作区内容\", main_content))\nwin.set_central_widget(main_content)\n\nwin.right_drawer.content_layout.addWidget(BodyLabel(\"属性配置区\"))\nwin.show()\nwin.show_drawer(\"right\", size=320, title=\"属性面板\")\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "hybrid-window",
    "title": "QML Hybrid 混合窗口",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "fluentkit.hybrid",
    "importHint": "from fluentkit.hybrid import FluentHybridWindow, HybridSplashScreen",
    "origin": "custom",
    "extraDep": "非顶层导出 / 需 QtQuick",
    "lead": "结合 Qt Widgets 业务页面与 QML 动效壳层（侧栏、标题栏、启动页）。`fluentkit.hybrid` 包入口已自动导入 `resource_qml`（注册全部 4 个 QML 与 2 个 QSS 资源），并修复了 Qt 6.12+ Windows 下的 QRhi/OpenGL 冲突，直接导入 `FluentHybridWindow` 或 `HybridSplashScreen` 即可使用。",
    "callout": {
      "type": "warn",
      "text": "兼容性提示：多窗口模式下每个 Hybrid 窗口各自持有通信桥；自定义 QML 如曾使用全局 `FluentUI.Bridge`，请改用窗口上下文属性 `bridge`。同一进程中同时使用 `FluentHybridWindow` 与 `HybridSplashScreen` 时建议按目标环境实测启动顺序。"
    },
    "widgets": [
      {
        "id": "FluentHybridWindow",
        "name": "FluentHybridWindow",
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/hybrid-window/FluentHybridWindow.png",
            "alt": "FluentHybridWindow 控件截图",
            "caption": "FluentHybridWindow"
          }
        ],
        "summary": "继承 `FluentWindowBase`，通过 `fluentkit.hybrid` 内置 QML 壳层与通信桥渲染导航动效。",
        "api": {
          "importPath": "from fluentkit.hybrid import FluentHybridWindow",
          "signature": "FluentHybridWindow(parent=None)",
          "methods": "`addSubInterface(...)`、`toggleSidebar()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom fluentkit.hybrid import FluentHybridWindow  # 1.11.3.post2 自动注册 :/qml 资源\nfrom fluentkit import FluentIcon\n\napp = QApplication(sys.argv)\nwin = FluentHybridWindow()\nwin.resize(960, 620)\nhome_page = QWidget(win)\nhome_page.setObjectName(\"homePage\")\nwin.addSubInterface(home_page, FluentIcon.HOME, \"首页\")\nwin.show()\nsys.exit(app.exec())"
      },
      {
        "id": "HybridSplashScreen",
        "name": "HybridSplashScreen (别名 QmlSplashScreen)",
        "aliases": [
          "QmlSplashScreen"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/hybrid-window/HybridSplashScreen.png",
            "alt": "HybridSplashScreen (别名 QmlSplashScreen) 控件截图",
            "caption": "HybridSplashScreen (别名 QmlSplashScreen)"
          }
        ],
        "summary": "QML 实现的带渐变与过渡动画启动页，支持亮暗色、图标颜色、标题与描述文案配置。",
        "api": {
          "importPath": "from fluentkit.hybrid import HybridSplashScreen, QmlSplashScreen",
          "signature": "HybridSplashScreen(parent=None)",
          "methods": "`setIcon(icon)`、`setTitle(text)`、`setDescription(text)`、`setIconColor(color)`、`setDark(bool)`、`showFor(ms)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit.hybrid import HybridSplashScreen  # 1.11.3.post2 自动注册 :/qml 资源\n\napp = QApplication(sys.argv)\nsplash = HybridSplashScreen()\nsplash.setTitle(\"Desktop Studio\")\nsplash.setDescription(\"正在初始化工作区...\")\nsplash.setDark(True)\nsplash.showFor(1800)\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "splitter",
    "title": "分割器",
    "category": "布局与卡片",
    "topGroup": "custom",
    "module": "fluentkit.components.layout.splitter",
    "importHint": "from fluentkit import FluentSplitter, DragOnlySplitter",
    "origin": "custom",
    "lead": "扩展原生 `QSplitter`，提供带折叠按钮的 `FluentSplitter` 与极简仅拖拽 `DragOnlySplitter`（手柄类 `FluentSplitterHandle` / `DragOnlySplitterHandle` / `CollapseButton` 为内部子件）。",
    "widgets": [
      {
        "id": "FluentSplitter",
        "name": "FluentSplitter",
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/splitter/FluentSplitter.png",
            "alt": "FluentSplitter 控件截图",
            "caption": "FluentSplitter"
          }
        ],
        "summary": "使用带 `CollapseButton` 的分割手柄支持一键收起/展开相邻面板。",
        "difference": "需要可折叠侧栏/底部控制台选 `FluentSplitter`；只调整分栏比例且防误点折叠时选 `DragOnlySplitter`。",
        "api": {
          "importPath": "from fluentkit import FluentSplitter",
          "signature": "FluentSplitter(orientation=Qt.Horizontal, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QTextEdit\nfrom fluentkit import FluentSplitter\n\nsplitter = FluentSplitter(Qt.Horizontal)\nsplitter.addWidget(QTextEdit(\"左侧导航\"))\nsplitter.addWidget(QTextEdit(\"主工作区\"))"
      },
      {
        "id": "DragOnlySplitter",
        "name": "DragOnlySplitter",
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/splitter/DragOnlySplitter.png",
            "alt": "DragOnlySplitter 控件截图",
            "caption": "DragOnlySplitter"
          }
        ],
        "summary": "移除折叠按钮，保留纯净的拖拽调整分栏尺寸体验。",
        "api": {
          "importPath": "from fluentkit import DragOnlySplitter",
          "signature": "DragOnlySplitter(orientation=Qt.Horizontal, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QTextEdit\nfrom fluentkit import DragOnlySplitter\n\ndrag_only = DragOnlySplitter(Qt.Vertical)\ndrag_only.addWidget(QTextEdit(\"上部视图\"))\ndrag_only.addWidget(QTextEdit(\"下部日志\"))"
      }
    ]
  },
  {
    "id": "menu-bar",
    "title": "菜单栏",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "fluentkit.components.widgets.menu_bar",
    "importHint": "from fluentkit import MenuBar, MenuBarItem",
    "origin": "custom",
    "lead": "贴合 Fluent 视觉样式的应用顶栏菜单，可直接嵌入 `FluentWindow.setMenuBar()`。",
    "widgets": [
      {
        "id": "MenuBar",
        "name": "MenuBar / MenuBarItem",
        "aliases": [
          "MenuBarItem"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/menu-bar/MenuBar.png",
            "alt": "MenuBar / MenuBarItem 控件截图",
            "caption": "MenuBar / MenuBarItem"
          }
        ],
        "summary": "替代原生 `QMenuBar`，统一亮暗色背景与圆角弹出菜单（配合 `RoundMenu` / `CheckableMenu`）。",
        "api": {
          "importPath": "from fluentkit import MenuBar, RoundMenu, Action, FluentIcon",
          "signature": "MenuBar(parent=None)",
          "methods": "`addMenu(text, menu)`、`addCheckableMenu(...)`、`insertMenu(...)`、`removeMenu(...)`、`menus()`、`menuItemAt(i)`、`clear()`、`count()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import MenuBar, RoundMenu, Action, FluentIcon\n\nbar = MenuBar()\nfile_menu = RoundMenu(\"文件\", bar)\nfile_menu.addAction(Action(FluentIcon.FOLDER, \"打开工程\"))\nfile_menu.addAction(Action(FluentIcon.SAVE, \"保存\"))\nbar.addMenu(\"文件\", file_menu)"
      }
    ]
  },
  {
    "id": "command-bar",
    "title": "命令栏（官方与增强）",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "fluentkit.components.widgets.{command_bar, command_bar_views}",
    "importHint": "from fluentkit import CommandBar, CommandBarView, VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, DockPosition",
    "origin": "enhanced",
    "lead": "包含官方水平 `CommandBar` / `CommandBarView`，以及二开新增的垂直、响应式自动溢出、四边拖拽停靠命令栏与对应 Flyout View 封装。",
    "widgets": [
      {
        "id": "CommandBar",
        "name": "CommandBar / CommandBarView",
        "aliases": [
          "CommandBarView",
          "CommandRegistration"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/command-bar.png",
            "alt": "CommandBar 水平与垂直命令栏实拍",
            "caption": "官方 CommandBar 与二开 VerticalCommandBar"
          }
        ],
        "summary": "标准 Fluent 水平动作栏及其 `FlyoutViewBase` 封装（子项 `CommandButton` 为内部辅助类）。",
        "api": {
          "importPath": "from fluentkit import CommandBar, CommandBarView, Action, FluentIcon",
          "methods": "`addAction(action)`、`addHiddenAction(action)`、`addSeparator()`、`setToolButtonStyle(...)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import CommandBar, Action, FluentIcon\n\nbar = CommandBar()\nbar.addAction(Action(FluentIcon.ADD, \"新建\"))\nbar.addAction(Action(FluentIcon.SAVE, \"保存\"))"
      },
      {
        "id": "VerticalCommandBar",
        "name": "VerticalCommandBar / ResponsiveCommandBar / MovableCommandBar",
        "aliases": [
          "EnhancedCommandBars",
          "ResponsiveCommandBar",
          "MovableCommandBar"
        ],
        "origin": "enhanced",
        "images": [
          {
            "src": "assets/widgets/command-bar/VerticalCommandBar.png",
            "alt": "VerticalCommandBar / ResponsiveCommandBar / MovableCommandBar 控件截图",
            "caption": "VerticalCommandBar / ResponsiveCommandBar / MovableCommandBar"
          }
        ],
        "summary": "`VerticalCommandBar` 适合侧边动作列；`ResponsiveCommandBar` 在宽度不足时自动把溢出动作收纳进「更多」菜单；`MovableCommandBar` 支持拖拽停靠至父容器四边（配合 `DockPosition` 枚举）。",
        "api": {
          "importPath": "from fluentkit import VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, DockPosition, Action, FluentIcon",
          "methods": "`setResponsive(bool)`、`isResponsive()`、`setDockPosition(DockPosition)`、`dockPosition()`"
        },
        "notes": [
          "源码注意：`CommandBar` 基类间距方法存在历史拼写 `setSpaing()`；使用 View 封装类时为标准命名 `setSpacing()`。"
        ],
        "codeKind": "snippet",
        "code": "from fluentkit import MovableCommandBar, DockPosition, Action, FluentIcon\n\ncmd = MovableCommandBar()\ncmd.setResponsive(True)\ncmd.setDockPosition(DockPosition.TOP)\ncmd.addAction(Action(FluentIcon.ADD, \"新建\"))\ncmd.addAction(Action(FluentIcon.EDIT, \"编辑\"))\ncmd.addAction(Action(FluentIcon.DELETE, \"删除\"))"
      },
      {
        "id": "VerticalCommandBarView",
        "name": "VerticalCommandBarView / ResponsiveCommandBarView / MovableCommandBarView",
        "aliases": [
          "CommandBarViews",
          "ResponsiveCommandBarView",
          "MovableCommandBarView"
        ],
        "origin": "custom",
        "extraDep": "非顶层导出",
        "images": [
          {
            "src": "assets/widgets/command-bar/VerticalCommandBarView.png",
            "alt": "VerticalCommandBarView / ResponsiveCommandBarView / MovableCommandBarView 控件截图",
            "caption": "VerticalCommandBarView / ResponsiveCommandBarView / MovableCommandBarView"
          }
        ],
        "summary": "继承 `FlyoutViewBase` 的命令栏视图封装，未在顶层 `fluentkit` 自动导出。可直接挂载到布局或传入 `Flyout.make(view, target=btn, parent=window)`。",
        "api": {
          "importPath": "from fluentkit.components.widgets.command_bar_views import VerticalCommandBarView, ResponsiveCommandBarView, MovableCommandBarView",
          "methods": "`setButtonTight(bool)`、`setSpacing(int)`、`resizeToSuitableWidth()` / `resizeToSuitableHeight()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout\nfrom fluentkit import Action, FluentIcon, DockPosition\nfrom fluentkit.components.widgets.command_bar_views import (\n    VerticalCommandBarView, ResponsiveCommandBarView, MovableCommandBarView\n)\n\napp = QApplication(sys.argv)\nwin = QWidget()\nlayout = QHBoxLayout(win)\n\nv_view = VerticalCommandBarView()\nv_view.addAction(Action(FluentIcon.ADD, \"Add\"))\nlayout.addWidget(v_view)\n\nr_view = ResponsiveCommandBarView()\nr_view.setResponsive(True)\nr_view.addAction(Action(FluentIcon.COPY, \"Copy\"))\nlayout.addWidget(r_view)\n\nm_view = MovableCommandBarView()\nm_view.setDockPosition(DockPosition.TOP)\nm_view.addAction(Action(FluentIcon.MOVE, \"Move\"))\nlayout.addWidget(m_view)\n\nwin.resize(520, 140)\nwin.show()\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "tool-panel",
    "title": "工具面板",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "fluentkit.components.widgets.{tool_panel, tool_panel_views}",
    "importHint": "from fluentkit import VerticalToolPanel",
    "origin": "custom",
    "lead": "面向绘图、标注、CAD 与图像编辑软件的紧凑工具面板，支持数据字典驱动、子工具弹出与互斥选中。",
    "widgets": [
      {
        "id": "VerticalToolPanel",
        "name": "VerticalToolPanel",
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/tool-panel/VerticalToolPanel.png",
            "alt": "VerticalToolPanel 控件截图",
            "caption": "VerticalToolPanel"
          }
        ],
        "summary": "基于 `ToolPanel` 与 `ToolPanelButton`（支持 `subOptionChanged` 子工具切换），适合放置画笔、矩形、测距、放大等互斥工具。",
        "api": {
          "importPath": "from fluentkit import VerticalToolPanel, DrawIcon",
          "signature": "VerticalToolPanel(parent=None)",
          "methods": "`addTool(data: dict)`、`addTools(list)`、`setTools(list)`、`currentTool()`、`setCurrentTool(btn)`、`clearTools()`",
          "signals": "`toolClicked(ToolPanelButton)`、`toolChanged(ToolPanelButton)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import VerticalToolPanel, DrawIcon\n\npanel = VerticalToolPanel()\npanel.addTools([\n    {\"icon\": DrawIcon.CURSOR, \"text\": \"选择\", \"id\": \"select\"},\n    {\"icon\": DrawIcon.LINE, \"text\": \"直线\", \"id\": \"line\"},\n    {\"icon\": DrawIcon.RECTANGLE, \"text\": \"矩形\", \"id\": \"rect\"},\n])\npanel.toolChanged.connect(lambda btn: print(\"active tool:\", btn.toolData()))"
      },
      {
        "id": "VerticalToolPanelView",
        "name": "VerticalToolPanelView / HorizontalToolPanelView / Scrollable / Responsive",
        "aliases": [
          "ToolPanelViews",
          "HorizontalToolPanelView",
          "ScrollableToolPanelView",
          "ResponsiveToolPanelView"
        ],
        "origin": "custom",
        "extraDep": "非顶层导出",
        "images": [
          {
            "src": "assets/widgets/tool-panel/VerticalToolPanelView.png",
            "alt": "VerticalToolPanelView / HorizontalToolPanelView / Scrollable / Responsive 控件截图",
            "caption": "VerticalToolPanelView / HorizontalToolPanelView / Scrollable / Responsive"
          }
        ],
        "summary": "分别面向 Flyout 垂直/水平挂载、固定视口滚动（`ScrollableToolPanelView`）以及空间不足自动切换滚动（`ResponsiveToolPanelView`）。",
        "api": {
          "importPath": "from fluentkit.components.widgets.tool_panel_views import VerticalToolPanelView, HorizontalToolPanelView, ScrollableToolPanelView, ResponsiveToolPanelView"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout\nfrom fluentkit import DrawIcon\nfrom fluentkit.components.widgets.tool_panel_views import (\n    VerticalToolPanelView, HorizontalToolPanelView,\n    ScrollableToolPanelView, ResponsiveToolPanelView\n)\n\ntools = [\n    {\"icon\": DrawIcon.CURSOR, \"text\": \"选择\", \"id\": \"select\"},\n    {\"icon\": DrawIcon.LINE, \"text\": \"直线\", \"id\": \"line\"},\n]\n\napp = QApplication(sys.argv)\nwin = QWidget()\nlay = QHBoxLayout(win)\nfor v in [\n    VerticalToolPanelView(),\n    HorizontalToolPanelView(),\n    ScrollableToolPanelView(Qt.Vertical),\n    ResponsiveToolPanelView(Qt.Horizontal),\n]:\n    v.addTools(tools)\n    lay.addWidget(v)\nwin.show()\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "color-pickers",
    "title": "扩展颜色选择器",
    "category": "日期与弹窗",
    "topGroup": "custom",
    "module": "fluentkit.components.dialog_box.{circle_color_picker, color_palette, color_picker_button, screen_color_picker}",
    "importHint": "from fluentkit import CircleColorPicker, ScreenColorPicker, ColorPalette, DropDownColorPalette, ColorButton",
    "origin": "custom",
    "lead": "在官方 `ColorDialog` 基础上补充圆形预设色板、全局屏幕吸色器、下拉色板及四类一体化颜色按钮。",
    "widgets": [
      {
        "id": "CircleColorPicker",
        "name": "CircleColorPicker",
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/color-pickers/CircleColorPicker.png",
            "alt": "CircleColorPicker 控件截图",
            "caption": "CircleColorPicker"
          }
        ],
        "summary": "横向排列的圆形预设色块组件，支持右键移除、追加自定义颜色及实时选中反馈。",
        "api": {
          "importPath": "from fluentkit import CircleColorPicker",
          "signature": "CircleColorPicker(colors=None, parent=None)",
          "methods": "`setColors(list)`、`setColor(color)`、`color()`、`addColor(color)`、`removeColor(color)`",
          "signals": "`colorChanged(QColor)`、`addColorClicked()`、`colorRemoved(QColor)`、`colorAdded(QColor)`、`colorsChanged(list)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import CircleColorPicker\n\npicker = CircleColorPicker(colors=[\"#009faa\", \"#0f6cbd\", \"#107c10\", \"#d83b01\"])\npicker.colorChanged.connect(lambda c: print(\"selected:\", c.name()))"
      },
      {
        "id": "ScreenColorPicker",
        "name": "ScreenColorPicker",
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/color-pickers/ScreenColorPicker.png",
            "alt": "ScreenColorPicker 控件截图",
            "caption": "ScreenColorPicker"
          }
        ],
        "summary": "包含颜色预览、HEX 输入与吸色触发按钮，调用 `startPicking()` 或点击按钮启动全屏像素采样（支持滚轮缩放与 `Esc` 取消）。",
        "api": {
          "importPath": "from fluentkit import ScreenColorPicker",
          "signature": "ScreenColorPicker(color=Qt.white, parent=None)",
          "methods": "`startPicking()`、`setColor(color)`",
          "signals": "`colorChanged(QColor)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ScreenColorPicker\n\neyedropper = ScreenColorPicker()\neyedropper.colorChanged.connect(lambda c: print(\"picked:\", c.name()))\n# 调用 eyedropper.startPicking() 进入全屏吸色模式"
      },
      {
        "id": "ColorButton",
        "name": "ColorButton / ColorPalette / DropDownColorPalette",
        "aliases": [
          "ColorPaletteAndButtons",
          "ColorPalette",
          "DropDownColorPalette",
          "ColorDialogButton",
          "CircleColorButton",
          "ScreenColorButton"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/color-pickers/ColorButton.png",
            "alt": "ColorButton / ColorPalette / DropDownColorPalette 控件截图",
            "caption": "ColorButton / ColorPalette / DropDownColorPalette"
          }
        ],
        "summary": "`ColorPalette` 为主题色与标准色浮层网格；`DropDownColorPalette` 为其下拉按钮封装；`ColorButton` 集成全部入口，另有单一模式 `ColorDialogButton`、`CircleColorButton`、`ScreenColorButton`。",
        "api": {
          "importPath": "from fluentkit import ColorPalette, DropDownColorPalette, ColorButton, ColorDialogButton, CircleColorButton, ScreenColorButton",
          "signature": "ColorButton(color, title, parent=None, icon=None, showPreview=True, customColors=None)",
          "signals": "`colorChanged(QColor)` / `colorSelected(QColor)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtGui import QColor\nfrom fluentkit import ColorButton, DropDownColorPalette, FluentIcon\n\nbtn = ColorButton(QColor(\"#009faa\"), \"描边颜色\")\nbtn.colorChanged.connect(lambda c: print(c.name()))\ndd_palette = DropDownColorPalette(FluentIcon.PALETTE)"
      },
      {
        "id": "CustomDropDownColorPalette",
        "name": "CustomDropDownColorPalette",
        "origin": "custom",
        "summary": "自定义下拉调色盘。可通过 `from fluentkit import CustomDropDownColorPalette` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import CustomDropDownColorPalette",
          "signature": "CustomDropDownColorPalette(icon=FIF.PALETTE, parent=None, color='#009faa', paletteColors=None, customColors=None, enableAlpha=False)",
          "methods": "`setColor`, `setPaletteColors`, `setCustomColors`, `addCustomColor`",
          "signals": "`colorChanged`, `customColorsUpdated`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomDropDownColorPalette 示例",
        "code": "from fluentkit import CustomDropDownColorPalette\n\nwidget = CustomDropDownColorPalette()",
        "images": [
          {
            "src": "assets/widgets/color-pickers/CustomDropDownColorPalette.png",
            "alt": "CustomDropDownColorPalette 控件截图",
            "caption": "CustomDropDownColorPalette"
          }
        ]
      },
      {
        "id": "CustomDropDownColorPicker",
        "name": "CustomDropDownColorPicker",
        "origin": "custom",
        "summary": "自定义下拉拾色器。可通过 `from fluentkit import CustomDropDownColorPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import CustomDropDownColorPicker",
          "signature": "CustomDropDownColorPicker(color='#009faa', title='', parent=None, icon=None, showPreview=True, customColors=None, enableAlpha=True)",
          "methods": "`setColor`, `setEnableAlpha`, `setCustomColors`, `addCustomColor`",
          "signals": "`customColorsUpdated`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomDropDownColorPicker 示例",
        "code": "from fluentkit import CustomDropDownColorPicker\n\nwidget = CustomDropDownColorPicker()",
        "images": [
          {
            "src": "assets/widgets/color-pickers/CustomDropDownColorPicker.png",
            "alt": "CustomDropDownColorPicker 控件截图",
            "caption": "CustomDropDownColorPicker"
          }
        ]
      },
      {
        "id": "HorizontalCircleColorPicker",
        "name": "HorizontalCircleColorPicker",
        "origin": "custom",
        "summary": "水平圆形拾色器。可通过 `from fluentkit import HorizontalCircleColorPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import HorizontalCircleColorPicker",
          "signature": "HorizontalCircleColorPicker(colors=None, parent=None, spacing=10, showAddButton=True)",
          "methods": "`setSpacing`, `setColors`, `addColor`, `removeColor`",
          "signals": "`colorChanged`, `addColorClicked`, `colorRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "HorizontalCircleColorPicker 示例",
        "code": "from fluentkit import HorizontalCircleColorPicker\n\nwidget = HorizontalCircleColorPicker()",
        "images": [
          {
            "src": "assets/widgets/color-pickers/HorizontalCircleColorPicker.png",
            "alt": "HorizontalCircleColorPicker 控件截图",
            "caption": "HorizontalCircleColorPicker"
          }
        ]
      },
      {
        "id": "VerticalCircleColorPicker",
        "name": "VerticalCircleColorPicker",
        "origin": "custom",
        "summary": "垂直圆形拾色器。可通过 `from fluentkit import VerticalCircleColorPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import VerticalCircleColorPicker",
          "signature": "VerticalCircleColorPicker(colors=None, parent=None, spacing=10, showAddButton=True)",
          "methods": "`setSpacing`, `setColors`, `addColor`, `removeColor`",
          "signals": "`colorChanged`, `addColorClicked`, `colorRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "VerticalCircleColorPicker 示例",
        "code": "from fluentkit import VerticalCircleColorPicker\n\nwidget = VerticalCircleColorPicker()",
        "images": [
          {
            "src": "assets/widgets/color-pickers/VerticalCircleColorPicker.png",
            "alt": "VerticalCircleColorPicker 控件截图",
            "caption": "VerticalCircleColorPicker"
          }
        ]
      },
      {
        "id": "FlowCircleColorPicker",
        "name": "FlowCircleColorPicker",
        "origin": "custom",
        "summary": "流式圆形拾色器。可通过 `from fluentkit import FlowCircleColorPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import FlowCircleColorPicker",
          "signature": "FlowCircleColorPicker(colors=None, parent=None, horizontalSpacing=10, verticalSpacing=10, showAddButton=True)",
          "methods": "`setHorizontalSpacing`, `setVerticalSpacing`, `setColors`, `addColor`",
          "signals": "`colorChanged`, `addColorClicked`, `colorRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "FlowCircleColorPicker 示例",
        "code": "from fluentkit import FlowCircleColorPicker\n\nwidget = FlowCircleColorPicker()",
        "images": [
          {
            "src": "assets/widgets/color-pickers/FlowCircleColorPicker.png",
            "alt": "FlowCircleColorPicker 控件截图",
            "caption": "FlowCircleColorPicker"
          }
        ]
      }
    ]
  },
  {
    "id": "vispy",
    "title": "Vispy 2D/3D 与交互绘图",
    "category": "图表与绘图",
    "topGroup": "custom",
    "module": "fluentkit.components.vispy",
    "importHint": "from fluentkit import VispyWidget2D, VispyWidget3D, DrawingView, InteractiveDrawingWidget\nfrom fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench",
    "origin": "custom",
    "extraDep": "需安装 [full]",
    "lead": "基于 Vispy 的 GPU 加速 2D/3D 可视化与交互式图元编辑框架，内置原生 Fluent 风格的 `DrawingViewWorkbench` 二维绘图工作台（支持功能区域工具 `Z`、空白画布从零绘制、路径自动建站与约束校验、正/反/双向路径方向、实时相机同步与 SVG 导出）。注意基础添加方法不接收首位字符串 ID，而是自动生成并返回 `visual_id` / `primitive_id`。",
    "widgets": [
      {
        "id": "VispyWidget2D",
        "name": "VispyWidget2D",
        "origin": "custom",
        "extraDep": "需 [full]",
        "images": [
          {
            "src": "assets/widgets/vispy/VispyWidget2D.png",
            "alt": "VispyWidget2D 控件截图",
            "caption": "VispyWidget2D"
          }
        ],
        "summary": "封装 2D 网格、缩放平移相机与常见图元管理接口。",
        "api": {
          "importPath": "from fluentkit import VispyWidget2D, VISPY_AVAILABLE",
          "signature": "VispyWidget2D(parent=None)",
          "methods": "`set_theme(is_dark: bool)`、`add_line(pos, color=\"white\", width=1.0) -> str`、`add_markers(pos, colors=\"white\", sizes=5.0, symbol=\"o\") -> str`、`add_rectangle`、`add_ellipse`、`add_polygon`、`add_image`、`add_text`、`remove_visual(id)`、`update_visual(id, ...)`、`clear_all()`、`auto_range()`",
          "signals": "`visualAdded(str)`、`visualRemoved(str)`"
        },
        "codeKind": "snippet",
        "code": "import numpy as np\nfrom fluentkit import VispyWidget2D, VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    w2d = VispyWidget2D()\n    x = np.linspace(0, 10, 200)\n    line_id = w2d.add_line(np.column_stack([x, np.sin(x)]), color=(0.0, 0.62, 0.67, 1.0))\n    w2d.auto_range()"
      },
      {
        "id": "VispyWidget3D",
        "name": "VispyWidget3D",
        "origin": "custom",
        "extraDep": "需 [full]",
        "images": [
          {
            "src": "assets/widgets/vispy/VispyWidget3D.png",
            "alt": "VispyWidget3D 控件截图",
            "caption": "VispyWidget3D"
          }
        ],
        "summary": "封装 3D 相机（默认 `turntable`）与点云、网格、曲面、体渲染能力。注意参数名为 `sizes`（复数）。",
        "api": {
          "importPath": "from fluentkit import VispyWidget3D",
          "signature": "VispyWidget3D(parent=None, camera_mode: str=\"turntable\")",
          "methods": "`add_points(xyz, colors=\"white\", sizes=5.0, symbol=\"disc\") -> str`、`add_line3d`、`add_mesh`、`add_surface`、`add_volume`、`add_axes`、`add_gridlines`、`add_text3d`、`set_view`、`auto_range()`",
          "signals": "`visualAdded(str)`、`visualRemoved(str)`"
        },
        "codeKind": "snippet",
        "code": "import numpy as np\nfrom fluentkit import VispyWidget3D, VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    w3d = VispyWidget3D(camera_mode=\"turntable\")\n    pts = np.random.normal(size=(800, 3))\n    pts_id = w3d.add_points(pts, sizes=4)\n    w3d.add_axes()\n    w3d.auto_range()"
      },
      {
        "id": "InteractiveDrawingWidget",
        "name": "DrawingView / InteractiveDrawingWidget",
        "aliases": [
          "DrawingView"
        ],
        "origin": "custom",
        "extraDep": "需 [full]",
        "images": [
          {
            "src": "assets/widgets/vispy/InteractiveDrawingWidget.png",
            "alt": "DrawingView / InteractiveDrawingWidget 控件截图",
            "caption": "DrawingView / InteractiveDrawingWidget"
          }
        ],
        "summary": "`InteractiveDrawingWidget` 是完整交互画布（含图层、选择、坐标换算、几何图元编辑、站点/路径与方向管理、快照存取与浮动坐标标签开关）；`DrawingView` 在其外层封装了工具面板与属性配置面板（默认激活选择模式，传 `legacy_defaults=True` 可恢复旧版默认平移）。底层 `canvas` 监听 `camera.transform.changed` 并发射 `cameraChanged()` 以驱动叠加层即时同步。",
        "api": {
          "importPath": "from fluentkit import DrawingView, InteractiveDrawingWidget, InteractionMode, LayerManager\nfrom fluentkit.components.vispy.drawing import PATH_DIRECTIONS, PATH_DIRECTION_LABELS, add_path_with_auto_stations, get_path_direction, set_path_direction",
          "signature": "DrawingView(parent=None, scale_factor=0.05, grid_size=5000.0, grid_spacing=1.0, legacy_defaults=False) / InteractiveDrawingWidget(parent=None, scale_factor=1.0, origin_offset=(0.0, 0.0), grid_size=100.0, grid_spacing=10.0, show_coord_label=True)",
          "methods": "`addLine(points, style=None)`、`addBezierCurve(control_points, degree=2, style=None)`、`addArc(center, radius, start_angle, end_angle, style=None)`、`addCircle(center, radius, style=None)`、`addRectangle(pos, size, style=None)`、`addPolygon(vertices, style=None)`、`addMarkers(positions, sizes=None, symbol=\"o\", style=None)`、`addImage(data, ...)`、`addStation(x, y, name=\"\", ...)`、`addPath(start_station_id, end_station_id, direction=\"forward\", ...)`、`setPathDirection(path_id, direction)`、`getPathDirection(path_id)`、`setCoordLabelVisible(visible)`、`isCoordLabelVisible()`、`createRectangleWithSize(pos, width_text, height_text, ...)`、`saveDocumentSnapshot()`、`loadDocumentSnapshot(snapshot)`、`setBasemapCalibration(calibration)`、`setSnapEnabled(enabled)`、`setOrthoEnabled(enabled)`、`removePrimitive(primitive_id)`、`updatePrimitive(primitive_id, **kwargs)`、`clearAll()`、`shutdown()`",
          "signals": "`primitiveAdded(str)`、`primitiveRemoved(str)`、`selectionChanged(list)`、`interactionModeChanged(InteractionMode)`、`primitiveMoved(list, float, float)`、`changeSetCommitted(object)`、`constraintConflict(object)`、`deleteBlocked(object)`（底层 `canvas` 另发射 `mouseMoved` 与 `cameraChanged`）"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import InteractiveDrawingWidget, VISPY_AVAILABLE\nfrom fluentkit.components.vispy.drawing import (\n    PATH_DIRECTION_BIDIRECTIONAL,\n    PATH_DIRECTION_LABELS,\n)\n\nif VISPY_AVAILABLE:\n    canvas = InteractiveDrawingWidget(\n        scale_factor=1.0,\n        origin_offset=(0.0, 0.0),\n        grid_size=100.0,\n        grid_spacing=10.0,\n        show_coord_label=False,\n    )\n    canvas.addRectangle((0.0, 0.0), (12.0, 8.0))\n    s1 = canvas.addStation(2.0, 4.0, name=\"S1\")\n    s2 = canvas.addStation(8.0, 4.0, name=\"S2\")\n    p1 = canvas.addPath(s1, s2, direction=PATH_DIRECTION_BIDIRECTIONAL)\n    direction = canvas.getPathDirection(p1)\n    print(\"path direction:\", PATH_DIRECTION_LABELS[direction])\n    canvas.constraintConflict.connect(lambda info: print(\"conflict:\", info))"
      },
      {
        "id": "DrawingViewWorkbench",
        "name": "DrawingViewWorkbench",
        "aliases": [
          "DrawingView 工作台",
          "一号仓库布局工作台"
        ],
        "origin": "custom",
        "extraDep": "非顶层导出 / 需 [full]",
        "images": [
          {
            "src": "assets/widgets/vispy/DrawingViewWorkbench.png",
            "alt": "DrawingViewWorkbench 控件截图",
            "caption": "DrawingViewWorkbench"
          }
        ],
        "summary": "基于 `InteractiveDrawingWidget` 与被动 `QPainter` 叠加层的原生 Fluent 2D 绘图工作台（Gallery 路由：`vispy-2d-3d-drawing/drawing-view-workbench`）。默认加载一号仓库示例场景并选中 `zone_a`；左侧工具栏包含选择(`V`)、平移(`H`)、功能区域(`Z`)、站点(`S`)、路径(`A`)、矩形(`R`)、多边形(`G`)、折线(`L`)、椭圆(`O`)、曲线(`B`)、点(`P`)，视口较矮时提供 `↓ 更多工具` 滚动提示。",
        "notes": [
          "功能区域工具（`Z`）：画布上方上下文栏可切换矩形/多边形与 5 种预设（`zone` 功能区 / `staging` 备货区 / `slot` 库位 / `review` 复核区 / `charge` 充电区），写入 `zones` 图层并赋予递增语义名称、配色与 `userData={\"role\": \"zone\", \"zoneType\": ...}`，一步撤销；矩形模式支持精确宽高创建。",
          "路径工具（`A`）：点击已有站点自动吸附；点击空白处或使用定长/定角输入时自动建站（如 `S1`/`S2`）并与路径、关系作为单步原子事务提交（一次 Ctrl+Z 同步清理，`Esc` 中途取消零残留，受 `stations`/`paths` 锁定或隐藏保护）。定长+定角与已有站点不符时触发 `STATION_LENGTH_CONFLICT` 双选项且未解决前零提交；仅定长沿点击方向截取，仅定角投影至射线。",
          "对象重命名与路径方向：属性面板「名称」支持重命名；单选路径时显示「方向」下拉框（正向 `forward` / 反向 `reverse` / 双向 `bidirectional`），同步对象列表后缀、叠加层箭头（反向指向起点、双向双箭头）与 SVG 导出（`marker-start` / `marker-end`），一步撤销且锁定图层自动禁用。",
          "相机同步与防遮挡：监听 Vispy `camera.transform.changed` -> `cameraChanged` 即时同步叠加层、点阵缓存、缩放百分比与底部 X/Y 读数（空闲悬停跳过全量叠加层重绘）；默认隐藏画布旧浮动 `coordLabel`（`show_coord_label=False`），提示条避让右下角缩放条。"
        ],
        "api": {
          "importPath": "from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench",
          "signature": "DrawingViewWorkbench(parent=None, *, blank=False)",
          "methods": "`set_tool(tool)`、`current_tool()`、`set_zone_shape(shape)`、`set_zone_preset(preset_key)`、`new_blank_scene()`、`is_blank_scene()`、`load_demo_basemap_only()`、`reset_demo_scene()`、`select_layer(layer_id)`、`toggle_layer_visible(layer_id)`、`toggle_layer_locked(layer_id)`、`delete_selected(cascade=False)`、`clear_selection()`、`fit_view()`、`export_svg_string()`、`export_svg_to_file(path)`、`undo()`、`redo()`、`refresh_ui()`、`show_toast(message)`、`shutdown()`",
          "signals": "无自定义信号（内部 `drawingWidget` 发射 `primitiveAdded` / `primitiveRemoved` / `selectionChanged` / `interactionModeChanged` / `primitiveMoved` / `changeSetCommitted` / `constraintConflict` / `deleteBlocked`；底层 `canvas` 发射 `mouseMoved` / `cameraChanged`）"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench\nfrom fluentkit import VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    wb = DrawingViewWorkbench()  # 默认加载一号仓库示例场景\n    wb.set_tool(\"zone\")\n    wb.set_zone_shape(\"rect\")       # \"rect\" | \"polygon\"\n    wb.set_zone_preset(\"staging\")   # \"zone\" | \"staging\" | \"slot\" | \"review\" | \"charge\"\n    svg_text = wb.export_svg_string()\n    print(\"SVG length:\", len(svg_text))"
      },
      {
        "id": "DrawingViewWorkbenchBlank",
        "name": "DrawingViewWorkbench (空白画布)",
        "aliases": [
          "空白画布",
          "从零绘制",
          "DrawingView 空白画布"
        ],
        "origin": "custom",
        "extraDep": "非顶层导出 / 需 [full]",
        "images": [
          {
            "src": "assets/widgets/vispy/DrawingViewWorkbenchBlank.png",
            "alt": "DrawingViewWorkbench (空白画布) 控件截图",
            "caption": "DrawingViewWorkbench (空白画布)"
          }
        ],
        "summary": "以 `blank=True` 启动（或点击顶栏「空白」按钮 / 调用 `new_blank_scene()`），清空全部示例对象、关系、底图配准与撤销历史，保留 `stations`、`paths`、`zones`、`basemap` 四个语义图层且 SVG/叠加层无示例底图残留，适合从零绘制仓库或平面布局（Gallery 路由：`vispy-2d-3d-drawing/drawing-view-workbench-blank`）。",
        "notes": [
          "从零绘制流程：使用左侧 `Z`（功能区域，支持矩形/多边形与 5 种预设）、`S`（站点）、`A`（路径，空白处自动建站与原子撤销/约束校验）及基础图形工具即可直接创建业务对象。",
          "按需加载底图：点击图层面板标题栏「示例底图」或调用 `load_demo_basemap_only()`，仅向 `basemap` 层载入仓库底图而不影响已有区域/站点/路径；调用 `reset_demo_scene()` 可恢复完整示例场景。"
        ],
        "api": {
          "importPath": "from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench",
          "signature": "DrawingViewWorkbench(parent=None, *, blank=True)",
          "methods": "`new_blank_scene()`、`is_blank_scene()`、`load_demo_basemap_only()`、`reset_demo_scene()`、`set_tool(tool)`、`set_zone_shape(shape)`、`set_zone_preset(preset_key)`、`export_svg_string()`、`undo()`、`redo()`、`fit_view()`、`shutdown()`",
          "signals": "无自定义信号（内部 `drawingWidget` 与 `canvas` 信号同上）"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench\nfrom fluentkit import VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    wb = DrawingViewWorkbench(blank=True)\n    assert wb.is_blank_scene()\n    wb.set_tool(\"zone\")\n    wb.set_zone_shape(\"polygon\")\n    wb.set_zone_preset(\"slot\")\n    # 需要参考底图时按需载入（不影响已绘制的区域/站点/路径）\n    wb.load_demo_basemap_only()"
      },
      {
        "id": "VispyCoreModels",
        "name": "Vispy 画布、图层数据模型与场景元数据",
        "aliases": [
          "VispyCanvas2D",
          "VispyCanvas3D",
          "initialize_vispy",
          "AssetFormat",
          "AxisUp",
          "ColorMode",
          "ReadOptions",
          "SceneError",
          "LayerTransform",
          "PointCloudData",
          "SubMeshData",
          "MeshData",
          "ImagePlaneData",
          "SceneAsset",
          "LayerStatus",
          "CameraState",
          "SceneLayerInfo",
          "MeasurementPoint",
          "MeasurementSegment",
          "VisualEntry",
          "MarkersEntry",
          "LineEntry",
          "MeshEntry",
          "ImagePlane3DEntry"
        ],
        "origin": "custom",
        "extraDep": "需 [full]",
        "summary": "`VispyWidget2D`/`VispyWidget3D`、`VispySceneView` 与 `MeasureTool` 共享的底层画布封装、三维资产读取/变换模型、图层状态、相机快照及视觉条目数据结构。",
        "api": {
          "importPath": "from fluentkit import VispyCanvas2D, VispyCanvas3D, initialize_vispy, AssetFormat, AxisUp, ColorMode, ReadOptions, SceneError, LayerTransform, PointCloudData, SubMeshData, MeshData, ImagePlaneData, SceneAsset, LayerStatus, CameraState, SceneLayerInfo, MeasurementPoint, MeasurementSegment, VisualEntry, MarkersEntry, LineEntry, MeshEntry, ImagePlane3DEntry"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ReadOptions, ColorMode, LayerTransform, AssetFormat\n\nopts = ReadOptions(sample_step=2)\ntf = LayerTransform(position=(0.0, 0.0, 1.0))",
        "images": [
          {
            "src": "assets/widgets/vispy/VispyCoreModels.png",
            "alt": "Vispy 画布、图层数据模型与场景元数据 控件截图",
            "caption": "Vispy 画布、图层数据模型与场景元数据"
          }
        ]
      },
      {
        "id": "DrawingWorkbenchAPI",
        "name": "DrawingView 数据模型、颜色浮层与扩展协议",
        "aliases": [
          "ColorPopover",
          "StyleData",
          "PrimitiveData",
          "PointData",
          "LineData",
          "BezierData",
          "ArcData",
          "CircleData",
          "RectangleData",
          "PolygonData",
          "MarkersData",
          "ImageData",
          "Primitive",
          "PrimitiveGroup",
          "Layer",
          "DrawingDocument",
          "EditorSession",
          "EntityRecord",
          "LayerRecord",
          "RelationRecord",
          "ChangeSet",
          "EditOperation",
          "HandleRef",
          "ViewCache",
          "BasemapCalibration",
          "plan_basemap_replacement",
          "PATH_DIRECTION_FORWARD",
          "PATH_DIRECTION_REVERSE",
          "validate_path_direction",
          "parse_polar_endpoint",
          "parse_length_input",
          "parse_size_input",
          "convert_length",
          "format_length",
          "apply_ortho_constraint",
          "segment_intersection",
          "UNIT_TO_METERS",
          "DimensionAnnotation",
          "EngineeringSnapProvider",
          "EngineeringConstraintProvider",
          "EngineeringRelationProvider",
          "MapSnapProvider",
          "MapConstraintProvider",
          "MapRelationProvider",
          "MapDocumentAdapter",
          "ExtensionRegistry",
          "ToolProvider",
          "SnapProvider",
          "ConstraintProvider",
          "PropertyProvider",
          "RelationProvider",
          "DocumentAdapter",
          "SnapCandidate",
          "ValidationIssue",
          "ConstraintResult",
          "PropertyField",
          "MIXED_VALUE",
          "clone_primitive_snapshot",
          "validate_primitive_data",
          "summarize_selection_styles",
          "style_to_visual_kwargs",
          "rgba_float",
          "rgba_u8",
          "rgba_from_hex",
          "rgba_to_hex",
          "rgba_to_qcolor",
          "qcolor_to_rgba",
          "normalize_legacy_color",
          "sample_arc_points",
          "sample_bezier_points"
        ],
        "origin": "custom",
        "extraDep": "需 [full]",
        "summary": "`DrawingView` 与 `DrawingViewWorkbench` 的完整文档模型、样式/颜色辅助、路径方向常量、工程约束/捕捉/底图配准扩展协议，以及工作台内嵌颜色编辑浮层 `ColorPopover`。",
        "api": {
          "importPath": "from fluentkit.components.vispy.drawing import DrawingDocument, EditorSession, EntityRecord, LayerRecord, RelationRecord, ChangeSet, EditOperation, HandleRef, ViewCache, BasemapCalibration, plan_basemap_replacement, PATH_DIRECTION_FORWARD, PATH_DIRECTION_REVERSE, validate_path_direction, parse_polar_endpoint, parse_length_input, parse_size_input, convert_length, format_length, apply_ortho_constraint, segment_intersection, UNIT_TO_METERS, DimensionAnnotation, EngineeringSnapProvider, EngineeringConstraintProvider, EngineeringRelationProvider, MapSnapProvider, MapConstraintProvider, MapRelationProvider, MapDocumentAdapter, ExtensionRegistry, ToolProvider, SnapProvider, ConstraintProvider, PropertyProvider, RelationProvider, DocumentAdapter, SnapCandidate, ValidationIssue, ConstraintResult, PropertyField, MIXED_VALUE, clone_primitive_snapshot, validate_primitive_data, summarize_selection_styles, style_to_visual_kwargs, rgba_float, rgba_u8, rgba_from_hex, rgba_to_hex, rgba_to_qcolor, qcolor_to_rgba, normalize_legacy_color\nfrom fluentkit.components.vispy.drawing.workbench import ColorPopover, sample_arc_points, sample_bezier_points",
          "signature": "ColorPopover(parent=None)",
          "methods": "`ColorPopover.openFor(...)`、`applyTheme(...)`、`accept()`、`cancel()`；`validate_path_direction(direction)`、`parse_polar_endpoint(...)`、`convert_length(...)`、`format_length(...)`",
          "signals": "`ColorPopover.previewChanged`、`committed`、`cancelled`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.vispy.drawing import (\n    PATH_DIRECTION_FORWARD,\n    PATH_DIRECTION_REVERSE,\n    validate_path_direction,\n    convert_length,\n)\n\nassert validate_path_direction(PATH_DIRECTION_FORWARD) == \"forward\"\nprint(\"120 cm in m:\", convert_length(120, \"cm\", \"m\"))",
        "images": [
          {
            "src": "assets/widgets/vispy/DrawingWorkbenchAPI.png",
            "alt": "DrawingView 数据模型、颜色浮层与扩展协议 控件截图",
            "caption": "DrawingView 数据模型、颜色浮层与扩展协议"
          }
        ]
      },
      {
        "id": "VispyM15Extensions",
        "name": "M15 工程三维进阶（StreamingSceneView / SurfacePicker / SceneProject / io_ext）",
        "aliases": [
          "StreamingSceneView",
          "PointCloudStreamController",
          "RenderBudget",
          "LodPolicy",
          "BoundedChunkQueue",
          "SurfacePicker",
          "PickMode",
          "PickOptions",
          "PickResult",
          "ClipPlane",
          "SceneProject",
          "save_scene_project",
          "load_scene_project",
          "apply_scene_project",
          "capture_scene_project",
          "relink_resource",
          "register_extended_readers",
          "read_obj",
          "read_xyz",
          "read_las",
          "export_asset",
          "export_layer",
          "M15StreamDemoWindow",
          "M15SurfacePickDemo"
        ],
        "origin": "custom",
        "extraDep": "非顶层导出 / 需 [full]",
        "summary": "M15 工程三维三大进阶子模块与扩展 I/O：① `streaming`（分块点云流式加载、LOD 与显存/内存预算）；② `surface_picker`（网格射线拾取、点云屏幕拾取、裁剪面与框选）；③ `scene_project`（场景工程 JSON 保存/加载/重链接）；④ `io_ext`（显式注册 OBJ/XYZ/LAS 读取器与导出）。叠加层组件（`AxisIndicator` / `ViewCube` / `ScaleBar` / `MeasureTool`）详见 [图层/视角辅助/测量工具](#/liber-drawing/scene-overlays-measure)。",
        "notes": [
          "Gallery 入口：`scene-viewer-page/pointcloud-streaming`（`M15StreamDemoWindow`）、`scene-viewer-page/surface-picking`（`M15SurfacePickDemo`）、`scene-viewer-page/scene-project`（`examples/vispy/m15_project_demo.py`）。",
          "离线示例：`python examples/vispy/m15_stream_demo.py`、`python examples/vispy/m15_surface_pick_demo.py`、`python examples/vispy/m15_project_demo.py`。"
        ],
        "api": {
          "importPath": "from fluentkit.components.vispy.streaming import StreamingSceneView, PointCloudStreamController, RenderBudget, LodPolicy\nfrom fluentkit.components.vispy.surface_picker import SurfacePicker, PickMode, PickOptions, PickResult, ClipPlane\nfrom fluentkit.components.vispy.scene_project import SceneProject, save_scene_project, load_scene_project, apply_scene_project, capture_scene_project, relink_resource\nfrom fluentkit.components.vispy.io_ext import register_extended_readers, read_obj, read_xyz, read_las, export_asset, export_layer",
          "signature": "M15StreamDemoWindow(*, sample_points=200000) / M15SurfacePickDemo(parent=None)",
          "methods": "`register_extended_readers()`、`save_scene_project(...)`、`load_scene_project(...)`、`apply_scene_project(...)`、`capture_scene_project(...)`、`relink_resource(...)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.vispy.streaming import RenderBudget\nfrom fluentkit.components.vispy.io_ext import register_extended_readers, supported_extensions\n\nregister_extended_readers()\nbudget = RenderBudget()\nprint(\"supported:\", sorted(supported_extensions()))",
        "images": [
          {
            "src": "assets/widgets/vispy/VispyM15Extensions.png",
            "alt": "M15 工程三维进阶（StreamingSceneView / SurfacePicker / SceneProject / io_ext） 控件截图",
            "caption": "M15 工程三维进阶（StreamingSceneView / SurfacePicker / SceneProject / io_ext）"
          }
        ]
      }
    ]
  },
  {
    "id": "echarts",
    "title": "ECharts 图表",
    "category": "图表与绘图",
    "topGroup": "custom",
    "module": "fluentkit.components.charts",
    "importHint": "from fluentkit.components.charts import EChartsWidget, register_chart",
    "origin": "custom",
    "extraDep": "非顶层导出 / 需 QtWebEngine",
    "lead": "基于 `FramelessWebEngineView` 封装 ECharts 容器、全局图表管理器与 10+ 类图表预设。Windows 下创建 `EChartsWidget` 必须传入有效的 `QWidget` 父对象（底层会访问 `parent.window()`）。",
    "widgets": [
      {
        "id": "EChartsWidget",
        "name": "EChartsWidget / EChartsWidgetStrict",
        "aliases": [
          "EChartsWidgetStrict"
        ],
        "origin": "custom",
        "extraDep": "需 QtWebEngine",
        "images": [
          {
            "src": "assets/widgets/echarts/EChartsWidget.png",
            "alt": "EChartsWidget / EChartsWidgetStrict 控件截图",
            "caption": "EChartsWidget / EChartsWidgetStrict"
          }
        ],
        "summary": "`EChartsWidget` 内置右键菜单、点击桥接与增量推送；需要更严格生命周期控制时可用 `echarts_widget_strict.EChartsWidgetStrict`。",
        "api": {
          "importPath": "from fluentkit.components.charts import EChartsWidget",
          "signature": "EChartsWidget(parent=None)  # Windows 下须传有效 QWidget 父对象",
          "methods": "`setOption(option)`、`pushData(data)`、`contextMenuEvent(event)`",
          "signals": "`chartClicked(dict)`、`pageReloaded()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom fluentkit.components.charts import EChartsWidget\nfrom fluentkit.components.charts.presets import basic_line_chart\n\napp = QApplication(sys.argv)\nhost = QWidget()\nhost.resize(860, 520)\nlayout = QVBoxLayout(host)\n\nchart = EChartsWidget(host)\noption = basic_line_chart(\n    x_data=[\"周一\", \"周二\", \"周三\", \"周四\", \"周五\"],\n    y_data=[120, 200, 150, 260, 190],\n    title=\"访问趋势\"\n)\nchart.setOption(option)\nchart.chartClicked.connect(lambda info: print(\"clicked:\", info))\nlayout.addWidget(chart)\n\nhost.show()\nsys.exit(app.exec())"
      },
      {
        "id": "ChartManager",
        "name": "ChartManager 与 presets 预设库",
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/echarts/ChartManager.png",
            "alt": "ChartManager 与 presets 预设库 控件截图",
            "caption": "ChartManager 与 presets 预设库"
          }
        ],
        "summary": "集中管理多个 `EChartsWidget` 的配置注册、热更新、重载与注销；`presets` 子模块内置折线、柱状、环形/饼图、散点、地图、K 线、雷达、树状、仪表盘、3D 与 `managed_*` 预设。",
        "api": {
          "importPath": "from fluentkit.components.charts import ChartManager, get_chart_manager, register_chart, update_chart, reload_chart, reload_all_charts, get_chart_config, unregister_chart, get_registered_charts",
          "signals": "`ChartManager.chartReloaded()`、`dataUpdated(dict)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom fluentkit.components.charts import (\n    EChartsWidget, register_chart, update_chart,\n    reload_chart, get_chart_config, get_registered_charts, unregister_chart\n)\nfrom fluentkit.components.charts.presets import basic_bar_chart\n\napp = QApplication(sys.argv)\nhost = QWidget()\nlayout = QVBoxLayout(host)\nchart = EChartsWidget(host)\nlayout.addWidget(chart)\n\nopt = basic_bar_chart(x_data=[\"A\", \"B\", \"C\"], y_data=[10, 25, 18], title=\"初始\")\nchart.setOption(opt)\nregister_chart(\"sales\", chart, opt)\nprint(\"registered:\", get_registered_charts())\n\nnew_opt = basic_bar_chart(x_data=[\"A\", \"B\", \"C\"], y_data=[14, 30, 22], title=\"更新\")\nupdate_chart(\"sales\", new_opt)\nprint(\"saved title:\", get_chart_config(\"sales\").get(\"title\"))\nreload_chart(\"sales\")\nunregister_chart(\"sales\")"
      }
    ]
  },
  {
    "id": "chat-streaming",
    "title": "流式对话 (WebEngine)",
    "category": "聊天",
    "topGroup": "custom",
    "module": "fluentkit.components.chat_web",
    "importHint": "from fluentkit.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE",
    "origin": "custom",
    "extraDep": "非顶层导出 / 需 QtWebEngine",
    "lead": "基于 `QWebEngineView` + `marked` + `highlight.js` + `KaTeX` 构建的 AI 流式对话组件。注意 `setTheme(dark: bool, accent: str=None)` 第一个参数为布尔值，而非字符串 `\"dark\"` / `\"light\"`。",
    "callout": {
      "type": "info",
      "text": "打包提示：`setup.py` 已将 `chat_web/web/**` 静态资源加入 `package_data`。构建 wheel 时请使用 `python -m build --sdist --wheel` 以避开 Windows 长路径限制。"
    },
    "widgets": [
      {
        "id": "StreamingChatView",
        "name": "StreamingChatView",
        "origin": "custom",
        "extraDep": "需 QtWebEngine",
        "images": [
          {
            "src": "assets/widgets/chat-streaming/StreamingChatView.png",
            "alt": "StreamingChatView 控件截图",
            "caption": "StreamingChatView"
          }
        ],
        "summary": "面向 LLM 流式回复的高质量对话视图，导出 `WEBENGINE_AVAILABLE` 布尔标记供无 WebEngine 环境自动降级至 `ChatConversationView`。",
        "difference": "原生支持完整 Markdown、表格、LaTeX/KaTeX 公式与多语言高亮；代价是需要 `QtWebEngine` 依赖与更高内存占用。",
        "api": {
          "importPath": "from fluentkit.components.chat_web import StreamingChatView, ChatBridge, WEBENGINE_AVAILABLE",
          "signature": "StreamingChatView(parent=None)",
          "methods": "`setTheme(dark: bool, accent: str=None)`、`appendMessage(role, content_md, msg_id=None, show_actions=False) -> str`、`beginStream(role=\"assistant\", msg_id=None, show_actions=False) -> str`、`appendStream(msg_id, chunk)`、`endStream(msg_id)`、`removeMessage(msg_id)`、`clear()`、`scrollToBottom()`",
          "signals": "`copyRequested(str, str)`、`actionRequested(str, str)`、`pageReady()`、`scrollStateChanged(bool)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit import ChatConversationView, ChatRole\nfrom fluentkit.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE\n\napp = QApplication(sys.argv)\n\nif WEBENGINE_AVAILABLE:\n    chat = StreamingChatView()\n    chat.resize(760, 420)\n\n    def start_demo():\n        chat.setTheme(True, \"#1bc7d4\")  # dark: bool，切勿传 \"light\" 字符串\n        chat.appendMessage(\"user\", \"解释一下 PySide6 的信号槽\")\n        msg_id = chat.beginStream(\"assistant\")\n        chat.appendStream(msg_id, \"**信号槽**用于对象间解耦通信：\\n\\n\")\n        chat.appendStream(msg_id, \"```python\\nbtn.clicked.connect(handler)\\n```\")\n        chat.endStream(msg_id)\n\n    chat.pageReady.connect(start_demo)\n    chat.copyRequested.connect(lambda mid, text: print(\"copied:\", len(text)))\n    chat.show()\nelse:\n    fallback = ChatConversationView()\n    fallback.addMessage(ChatRole.USER, \"已自动降级为纯 Qt 原生对话\")\n    fallback.show()\n\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "chat-native",
    "title": "原生对话 (纯 Qt)",
    "category": "聊天",
    "topGroup": "custom",
    "module": "fluentkit.components.widgets.chat",
    "importHint": "from fluentkit import ChatConversationView, ChatMessageWidget, ChatRole",
    "origin": "custom",
    "lead": "无需 WebEngine、零额外第三方依赖的纯 Qt Fluent 2 风格对话气泡与会话视图，已由顶层 `fluentkit` 直接导出。",
    "widgets": [
      {
        "id": "ChatConversationView",
        "name": "ChatConversationView",
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/chat-native/ChatConversationView.png",
            "alt": "ChatConversationView 控件截图",
            "caption": "ChatConversationView"
          }
        ],
        "summary": "继承 `SmoothScrollArea` 的会话容器，内置时间戳标签、自动滚动到底部与消息列表管理。",
        "difference": "启动瞬时完成、无需 `QtWebEngine`；适合日志对话、工单回复或轻量化桌面端。",
        "api": {
          "importPath": "from fluentkit import ChatConversationView, ChatRole",
          "signature": "ChatConversationView(parent=None)",
          "methods": "`addTimestamp(text)`、`addMessage(role, text_or_segments=\"\", avatar=None, show_actions=False)`、`messages()`、`clear()`",
          "signals": "`messageAdded(ChatMessageWidget)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ChatConversationView, ChatRole\n\ncv = ChatConversationView()\ncv.addTimestamp(\"今天 14:30\")\ncv.addMessage(ChatRole.USER, \"如何切换暗色主题并设置主色？\")\n\n# 注意：text_or_segments 中代码块必须是 (language, code) 二元组，而非 dict\ncv.addMessage(\n    ChatRole.ASSISTANT,\n    [\n        \"调用 setTheme 与 setThemeColor 即可：\",\n        (\"python\", \"setTheme(Theme.DARK)\\nsetThemeColor('#009faa')\"),\n    ],\n    show_actions=True\n)"
      },
      {
        "id": "ChatMessageWidget",
        "name": "ChatMessageWidget / CodeBlockWidget / ChatBubble",
        "aliases": [
          "CodeBlockWidget",
          "ChatBubble",
          "ChatMessageActionBar",
          "ChatTimestampLabel",
          "CodeBlock"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/chat-native/ChatMessageWidget.png",
            "alt": "ChatMessageWidget / CodeBlockWidget / ChatBubble 控件截图",
            "caption": "ChatMessageWidget / CodeBlockWidget / ChatBubble"
          }
        ],
        "summary": "单条消息组件与内置轻量 Python 高亮代码块，配合 `ChatMessageActionBar` 提供复制、编辑、删除信号。",
        "api": {
          "importPath": "from fluentkit import ChatMessageWidget, CodeBlockWidget, ChatBubble, ChatMessageActionBar, ChatTimestampLabel",
          "signature": "ChatMessageWidget(role=ChatRole.USER, text_or_segments=\"\", avatar=None, show_actions=False, parent=None)",
          "methods": "`role()`、`segments()`、`plainText()`、`setSegments(list)`；`CodeBlockWidget.setCode(code)`、`copyCode()`",
          "signals": "`copyClicked()`、`editClicked()`、`deleteClicked()`；`CodeBlockWidget.copied(str)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import CodeBlockWidget\n\nblock = CodeBlockWidget(language=\"python\", code=\"print('hello fluent')\")\nblock.copied.connect(lambda code: print(\"copied chars:\", len(code)))",
        "notes": [
          "`CodeBlock` 为 `CodeBlockWidget` 的兼容别名（同一类对象）。"
        ]
      }
    ]
  },
  {
    "id": "extra-icons",
    "title": "AntDesignIcon 与 DrawIcon",
    "category": "通用与扩展图标",
    "topGroup": "custom",
    "module": "fluentkit.common.icon",
    "importHint": "from fluentkit import AntDesignIcon, DrawIcon",
    "origin": "custom",
    "lead": "在官方 `FluentIcon` 之外新增两套主题自适应 SVG 图标枚举：含 600 个常用图标的 `AntDesignIcon`，以及 9 个绘图专用图标的 `DrawIcon`。内置图标、SVG 自定义与图标改色详见 [图标指南](#/icon)，`IconWidget` 用法见 [标签与图标](#/labels-icons)。",
    "widgets": [
      {
        "id": "AntDesignIcon",
        "name": "AntDesignIcon / DrawIcon",
        "aliases": [
          "DrawIcon"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/widgets/extra-icons/AntDesignIcon.png",
            "alt": "AntDesignIcon / DrawIcon 控件截图",
            "caption": "AntDesignIcon / DrawIcon"
          }
        ],
        "summary": "均继承自 `FluentIconBase`，可直接传入任意按钮、菜单、导航项与 `IconWidget`，自动随亮暗色切换 SVG 着色。",
        "api": {
          "importPath": "from fluentkit import AntDesignIcon, DrawIcon, FluentIcon, ToolButton",
          "methods": "`AntDesignIcon` 共 600 个枚举（名称如 `ZOOMIN` 而非 `ZOOM_IN`，且无 `GITHUB`——GitHub 图标请用 `FluentIcon.GITHUB`）。`DrawIcon` 全部 9 个成员：`CIRCLE`、`CURSOR`、`CURVE`、`ELLIPSE`、`LINE`、`MOVE`、`POINT`、`POLYGON`、`RECTANGLE`。"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import AntDesignIcon, DrawIcon, FluentIcon, ToolButton\n\nzoom_btn = ToolButton(AntDesignIcon.ZOOMIN)\napi_btn = ToolButton(AntDesignIcon.API)\nline_btn = ToolButton(DrawIcon.LINE)\nrect_btn = ToolButton(DrawIcon.RECTANGLE)\ngh_btn = ToolButton(FluentIcon.GITHUB)"
      }
    ]
  },
  {
    "id": "data-workspace",
    "title": "数据工作区与业务组合 (M14 / M22 / M28)",
    "category": "数据视图、表格与表单",
    "topGroup": "custom",
    "module": "fluentkit.components.data_workspace / examples.app_workflows",
    "importHint": "from fluentkit.components.data_workspace import RemoteMultiSelector, AsyncFormWizard, FluentTreeGrid, FilterBuilder, RequestEpochGuard, AsyncPagedWindowCache",
    "origin": "custom",
    "extraDep": "非顶层导出 / 惰性加载",
    "lead": "覆盖独立子包 `fluentkit.components.data_workspace` 全部 54 项惰性导出（PEP 562，零 `QtWidgets` 预加载、零重型依赖）及 `examples.app_workflows` 的 4 个可运行工作流示例（共 10 项导出：4 对 Page/Window、`Deterministic100kPagedDataSource` 模拟源与 `measure_100k_performance` 性能函数）。涵盖 **M28 远程可搜索选择器与异步表单步骤向导**、**M14 分页/树形/冻结列/筛选/属性检查器** 以及 **M22 10 万行批量编辑与拖拽导入流水线**。Gallery 中 M14/M28 通过 `file-manager-page/paged-data-workspace` 按需启动。",
    "widgets": [
      {
        "id": "RemoteSearchSelector",
        "name": "RemoteSearchSelector / RemoteSingleSelector / RemoteMultiSelector",
        "aliases": [
          "RemoteSingleSelector",
          "RemoteMultiSelector",
          "RemoteOption",
          "RemoteOptionPage",
          "RemoteOptionSource",
          "Deterministic100kRemoteOptionSource",
          "remote-selector"
        ],
        "origin": "custom",
        "summary": "M28 十万级远程可搜索单/多选选择器。内部以 `OrderedDict[str, RemoteOption]` 严格按业务 ID 索引已选项（同名不串选），支持跨页与跨搜索保留已选、有界 LRU 分页缓存（默认 3 页）、`RequestEpochGuard` 乱序防护、失效项解释与一键清理、双语切换（`zh_CN` / `en_US`）及完整键盘操作。",
        "notes": [
          "键盘操作：搜索框 `Down`/`Up` 移高亮、`Enter` 提交或切换选中、`PageDown`/`PageUp` 翻页、`Esc` 清空搜索、`Backspace`（空搜索且多选）移除最后一项；「另外 N 项」按钮打开完整已选弹窗（`Delete`/`Backspace`/`Enter`/`Space` 移除、`Esc` 关闭）。",
          "独立示例：`python -B examples/app_workflows/remote_selector_app.py`；Gallery 入口：分页数据工作区 (M14) 内的「启动远程搜索选择器示例 (M28)」。"
        ],
        "api": {
          "importPath": "from fluentkit.components.data_workspace import RemoteSearchSelector, RemoteSingleSelector, RemoteMultiSelector, RemoteOption, RemoteOptionPage, RemoteOptionSource, Deterministic100kRemoteOptionSource",
          "signature": "RemoteSearchSelector(source=None, *, mode=\"multi\", pageSize=50, maxCachedPages=3, debounceMs=0, language=\"zh_CN\", autoFetch=True, parent=None)",
          "methods": "`selectedIds()`、`validSelectedIds()`、`invalidSelectedIds()`、`selectedOptions()`、`setSelectedOptions()`、`selectOption()`、`toggleOption()`、`deselectById()`、`removeInvalidSelections()`、`clearSelection()`、`revalidateSelection()`、`setSearchText()`、`goToPage()`、`refresh()`、`openSelectedList()`、`setLanguage(\"zh_CN\"|\"en_US\")`、`cacheStats()`、`epochGuard()`、`cache()`、`dispose()`",
          "signals": "`selectionChanged(list)`、`selectedIdsChanged(list)`、`invalidSelectionChanged(list)`、`queryStateChanged(str)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit.components.data_workspace import (\n    Deterministic100kRemoteOptionSource,\n    RemoteMultiSelector,\n)\n\napp = QApplication(sys.argv)\nsource = Deterministic100kRemoteOptionSource(totalCount=100_000)\nselector = RemoteMultiSelector(source=source, pageSize=50, maxCachedPages=3, language=\"zh_CN\")\nselector.selectedIdsChanged.connect(lambda ids: print(\"Selected IDs:\", ids))\nselector.resize(520, 480)\nselector.show()\nsys.exit(app.exec())",
        "images": [
          {
            "src": "assets/widgets/data-workspace/RemoteSearchSelector.png",
            "alt": "RemoteSearchSelector / RemoteSingleSelector / RemoteMultiSelector 控件截图",
            "caption": "RemoteSearchSelector / RemoteSingleSelector / RemoteMultiSelector"
          }
        ]
      },
      {
        "id": "AsyncFormWizard",
        "name": "AsyncFormWizard",
        "aliases": [
          "WizardStepSpec",
          "WizardValidationResult",
          "WizardDraftSnapshot",
          "async-form-wizard"
        ],
        "origin": "custom",
        "summary": "M28 异步表单步骤向导，集成 `StepProgressBar`、`FluentForm`、`StateView`、`ProgressPushButton` 与 `FlowLayout` 自适应操作栏。支持同步+异步双阶段校验、提交前按顺序复验未通过步骤（修改字段或恢复草稿后旧审批自动失效）、`RequestEpochGuard` 乱序丢弃、草稿快照导出恢复、取消重入以及 `SubmissionLock` 幂等提交与失败重试。",
        "notes": [
          "键盘操作：`Alt+Right` / `Ctrl+Enter` / `Ctrl+Return` 校验并前进或末步提交；`Alt+Left` 返回并保留草稿；`Esc` 取消进行中的异步校验/提交或聚焦当前步首个可交互控件；`Tab`/`Shift+Tab` 顺序遍历。",
          "独立示例：`python -B examples/app_workflows/async_form_wizard_app.py`；Gallery 入口：分页数据工作区 (M14) 内的「启动异步表单步骤向导示例 (M28)」。"
        ],
        "api": {
          "importPath": "from fluentkit.components.data_workspace import AsyncFormWizard, WizardStepSpec, WizardValidationResult, WizardDraftSnapshot",
          "signature": "AsyncFormWizard(steps=None, *, submitHandler=None, epochGuard=None, submissionLock=None, language=None, locale=None, showInfoBars=True, parent=None)",
          "methods": "`setSteps()`、`setSubmitHandler()`、`goNext()`、`goBack()`、`submit()`、`cancelActiveOperation()`、`focusCurrentStep()`、`draftData()`、`setStepFieldValues()`、`exportDraftSnapshot()`、`restoreDraftSnapshot()`、`clearDraft()`、`idempotencyKey()`、`setIdempotencyKey()`、`state()`、`currentStepIndex()`、`stepCount()`、`isLastStep()`、`isOperationActive()`、`activeOperation()`、`completedSteps()`、`ignoredStaleCount()`、`blockedDuplicateCount()`、`submitAttemptCount()`、`epochGuard()`、`submissionLock()`、`setLanguage()`、`dispose()`",
          "signals": "`currentStepChanged(int)`、`stepValidationFailed(int, object)`、`operationCancelled(str)`、`submissionSucceeded(object)`、`submissionFailed(str)`、`draftRestored(object)`、`stateChanged(str)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit.components.data_workspace import (\n    AsyncFormWizard,\n    WizardStepSpec,\n    WizardValidationResult,\n)\nfrom fluentkit.components.widgets.fluent_form import FormFieldSpec, FormFieldType\n\ndef check_name(values, token, on_done, on_error):\n    if str(values.get(\"serviceCode\") or \"\").strip() == \"taken-svc\":\n        on_done(WizardValidationResult(ok=False, fieldErrors={\"serviceCode\": \"已被占用\"}))\n    else:\n        on_done(WizardValidationResult(ok=True))\n\nsteps = [\n    WizardStepSpec(\n        key=\"basic\",\n        title=\"基础信息\",\n        fields=(FormFieldSpec(\"serviceCode\", \"服务编码\", FormFieldType.TEXT, required=True),),\n        asyncValidator=check_name,\n    ),\n    WizardStepSpec(key=\"review\", title=\"确认提交\"),\n]\n\napp = QApplication(sys.argv)\nwizard = AsyncFormWizard(steps=steps, language=\"zh_CN\")\nwizard.resize(760, 520)\nwizard.show()\nsys.exit(app.exec())",
        "images": [
          {
            "src": "assets/widgets/data-workspace/AsyncFormWizard.png",
            "alt": "AsyncFormWizard 控件截图",
            "caption": "AsyncFormWizard"
          }
        ]
      },
      {
        "id": "FluentTreeGrid",
        "name": "FluentTreeGrid / FrozenColumnTableView / LazyTreeGridModel / GroupedDataModel",
        "aliases": [
          "FrozenColumnTableView",
          "LazyTreeGridModel",
          "TreeGridNode",
          "GroupedDataModel",
          "FluentDataGridModel",
          "FluentDataGridProxyModel",
          "DataGridDelegateBase",
          "DataGridTextDelegate",
          "DataGridNumberDelegate",
          "DataGridDateDelegate",
          "DataGridStatusDelegate"
        ],
        "origin": "custom",
        "summary": "M14 树形网格与冻结列视图（及 M4 `FluentDataGrid` 底层模型与类型化委托），支持延迟加载子节点、分组聚合、固定左列同步滚动与大规模表格渲染。",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import FluentTreeGrid, FrozenColumnTableView, LazyTreeGridModel, TreeGridNode, GroupedDataModel\nfrom fluentkit import FluentDataGridModel, FluentDataGridProxyModel, DataGridDelegateBase, DataGridTextDelegate, DataGridNumberDelegate, DataGridDateDelegate, DataGridStatusDelegate",
          "signature": "TreeGridNode(nodeId, data=..., hasChildren=False, children=...) / FluentTreeGrid(columns, roots=None, *, loader=None, showToolbar=True, parent=None) / FrozenColumnTableView(model=None, *, frozenColumnCount=1, parent=None)",
          "methods": "`FluentTreeGrid.expandNodeById(id)`、`collapseNodeById(id)`、`selectNodeById(id)`、`currentNodeId()`、`dispose()`；`FrozenColumnTableView.setFrozenColumnCount(n)`、`setModel(m)`",
          "signals": "`FluentTreeGrid`: `nodeExpanded`、`nodeCollapsed`、`nodeDoubleClicked`、`selectionChanged`；`FrozenColumnTableView`: `selectionChanged`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import FluentTreeGrid, TreeGridNode\n\nroots = [TreeGridNode(nodeId=\"root\", data={\"name\": \"工作区\", \"size\": \"—\"}, children=[])]\ntree = FluentTreeGrid([(\"name\", \"名称\"), (\"size\", \"大小\")], roots=roots)",
        "images": [
          {
            "src": "assets/widgets/data-workspace/FluentTreeGrid.png",
            "alt": "FluentTreeGrid / FrozenColumnTableView / LazyTreeGridModel / GroupedDataModel 控件截图",
            "caption": "FluentTreeGrid / FrozenColumnTableView / LazyTreeGridModel / GroupedDataModel"
          }
        ]
      },
      {
        "id": "VirtualListView",
        "name": "VirtualListView / PagedDataGridModel / PagedDataSourceController",
        "aliases": [
          "VirtualListModel",
          "PagedDataGridModel",
          "PagedDataSource",
          "PagedDataSourceController",
          "MockPagedDataSource",
          "DataSourceQuery",
          "DataSourceResponse",
          "SortDirection"
        ],
        "origin": "custom",
        "summary": "M14 虚拟化分页列表与异步分页数据源控制器，支持按页请求、查询参数对象化、排序方向枚举与模拟数据源测试。",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import VirtualListView, VirtualListModel, PagedDataGridModel, PagedDataSource, PagedDataSourceController, MockPagedDataSource, DataSourceQuery, DataSourceResponse, SortDirection",
          "signature": "VirtualListView(totalCount, provider, *, pageSize=200, maxCachedPages=4, labelField=\"name\", idField=\"id\", formatter=None, showFooter=True, parent=None)",
          "methods": "`VirtualListView.scrollToRow(row)`、`selectRow(row)`、`currentItemId()`",
          "signals": "`currentItemChanged`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import VirtualListView\n\nview = VirtualListView(10000, lambda offset, limit: [{\"id\": i, \"label\": f\"Row {i}\"} for i in range(offset, offset + limit)])",
        "images": [
          {
            "src": "assets/widgets/data-workspace/VirtualListView.png",
            "alt": "VirtualListView / PagedDataGridModel / PagedDataSourceController 控件截图",
            "caption": "VirtualListView / PagedDataGridModel / PagedDataSourceController"
          }
        ]
      },
      {
        "id": "FilterBuilder",
        "name": "FilterBuilder 与安全过滤 AST",
        "aliases": [
          "FilterCondition",
          "FilterFieldSpec",
          "FilterFieldType",
          "FilterGroup",
          "FilterOperator",
          "default_file_filter_schema",
          "evaluate_filter",
          "filter_from_dict",
          "filter_from_json",
          "filter_to_dict",
          "filter_to_json",
          "validate_filter"
        ],
        "origin": "custom",
        "summary": "可视化组合筛选构建器与可序列化安全过滤 AST，支持字段类型校验、嵌套条件组、JSON/dict 双向转换与本地求值。",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import FilterBuilder, FilterCondition, FilterFieldSpec, FilterFieldType, FilterGroup, FilterOperator, default_file_filter_schema, evaluate_filter, filter_from_dict, filter_from_json, filter_to_dict, filter_to_json, validate_filter",
          "signature": "FilterBuilder(schema, ...)",
          "methods": "`addRow()`、`clearConditions()`、`setFilterGroup(group)`、`filterGroup()`、`toJson()`、`loadJson(text)`",
          "signals": "`filterChanged`、`validationError`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import FilterBuilder, default_file_filter_schema\n\nfb = FilterBuilder(default_file_filter_schema())\nfb.filterChanged.connect(lambda g: print(fb.toJson()))",
        "images": [
          {
            "src": "assets/widgets/data-workspace/FilterBuilder.png",
            "alt": "FilterBuilder 与安全过滤 AST 控件截图",
            "caption": "FilterBuilder 与安全过滤 AST"
          }
        ]
      },
      {
        "id": "PropertyInspector",
        "name": "PropertyInspector / DataFormBinder / DataEditHistory",
        "aliases": [
          "DataFormBinder",
          "DataEditHistory",
          "DataEditEntry",
          "HiddenFieldPolicy",
          "SelectionSnapshot",
          "DirtyCloseChoice",
          "MutationRequest",
          "MutationResult",
          "AsyncValidationRequest",
          "AsyncValidationResult",
          "MIXED_PLACEHOLDER"
        ],
        "origin": "custom",
        "summary": "面向单/多选对象的属性检查器与表单数据绑定层，支持混合值占位 `MIXED_PLACEHOLDER`、M24 乐观锁安全撤销（`peekUndo` / `commitUndo`）、异步校验与未保存关闭策略。",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import PropertyInspector, DataFormBinder, DataEditHistory, DataEditEntry, HiddenFieldPolicy, SelectionSnapshot, DirtyCloseChoice, MutationRequest, MutationResult, AsyncValidationRequest, AsyncValidationResult, MIXED_PLACEHOLDER",
          "signature": "PropertyInspector(specs=None, ...)",
          "methods": "`setSpecs(specs)`、`inspectObjects(objs)`、`setPropertyValue(k, v)`、`pendingChanges()`、`mixedKeys()`、`dirtyKeys()`、`resetEdits()`",
          "signals": "`propertiesCommitted`、`valueChanged`、`selectionModeChanged`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import PropertyInspector, DataEditHistory\n\ninspector = PropertyInspector()\nhistory = DataEditHistory()",
        "images": [
          {
            "src": "assets/widgets/data-workspace/PropertyInspector.png",
            "alt": "PropertyInspector / DataFormBinder / DataEditHistory 控件截图",
            "caption": "PropertyInspector / DataFormBinder / DataEditHistory"
          }
        ]
      },
      {
        "id": "RequestEpochGuard",
        "name": "RequestEpochGuard / RequestToken / SubmissionLock / AsyncPagedWindowCache",
        "aliases": [
          "RequestToken",
          "SubmissionLock",
          "AsyncPagedWindowCache",
          "workflow-guard"
        ],
        "origin": "custom",
        "summary": "M22/M25 统一并发与缓存守卫（纯逻辑层，零 `QtWidgets` 依赖）：为异步查询/校验分配代次令牌并丢弃乱序响应、防止重复并发提交，并提供带令牌作用域回收与缩容越界裁切的有界分页 LRU 缓存。",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import RequestEpochGuard, RequestToken, SubmissionLock, AsyncPagedWindowCache",
          "signature": "RequestEpochGuard() / SubmissionLock() / AsyncPagedWindowCache(totalCount=0, *, pageSize=200, maxCachedPages=4, guard=None, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import RequestEpochGuard, SubmissionLock, AsyncPagedWindowCache\n\nguard = RequestEpochGuard()\nlock = SubmissionLock()\ncache = AsyncPagedWindowCache(totalCount=1000, pageSize=100, maxCachedPages=3, guard=guard)",
        "images": [
          {
            "src": "assets/widgets/data-workspace/RequestEpochGuard.png",
            "alt": "RequestEpochGuard / RequestToken / SubmissionLock / AsyncPagedWindowCache 控件截图",
            "caption": "RequestEpochGuard / RequestToken / SubmissionLock / AsyncPagedWindowCache"
          }
        ]
      },
      {
        "id": "AppWorkflows",
        "name": "M22 / M28 完整业务工作流示例 (examples.app_workflows)",
        "aliases": [
          "FilterBatchEditPage",
          "FilterBatchEditWindow",
          "DropImportPipelinePage",
          "DropImportPipelineWindow",
          "Deterministic100kPagedDataSource",
          "measure_100k_performance",
          "RemoteSelectorDemoPage",
          "RemoteSelectorDemoWindow",
          "AsyncFormWizardDemoPage",
          "AsyncFormWizardDemoWindow",
          "build_demo_window"
        ],
        "origin": "custom",
        "summary": "聚合 **4 个**独立可运行的端到端业务工作流示例（`examples.app_workflows` 共 10 项导出：4 对 Page/Window、`Deterministic100kPagedDataSource` 模拟源与 `measure_100k_performance` 性能函数）：10 万行筛选分页批量编辑与冲突恢复（`filter_batch_edit_app.py`）、拖拽预检导入与失败重试流水线（`drop_import_pipeline_app.py`）、远程搜索选择器对照（`remote_selector_app.py`）与异步表单步骤向导（`async_form_wizard_app.py`）。",
        "notes": [
          "运行命令：`python -B examples/app_workflows/filter_batch_edit_app.py`、`python -B examples/app_workflows/drop_import_pipeline_app.py`、`python -B examples/app_workflows/remote_selector_app.py`、`python -B examples/app_workflows/async_form_wizard_app.py`。",
          "M22 示例已完成 640×520 / 960×680 自适应布局、双语动态切换（不重置编辑状态）与无焦点陷阱校验。",
          "M14 分页数据工作区独立示例：`examples/data_workspace/m14_data_workspace_demo.py`（入口函数 `build_demo_window() -> QWidget`），对应 Gallery `file-manager-page/paged-data-workspace`（同时集成 M28 两个按需启动按钮）。"
        ],
        "api": {
          "importPath": "from examples.app_workflows import FilterBatchEditPage, FilterBatchEditWindow, DropImportPipelinePage, DropImportPipelineWindow, Deterministic100kPagedDataSource, measure_100k_performance, RemoteSelectorDemoPage, RemoteSelectorDemoWindow, AsyncFormWizardDemoPage, AsyncFormWizardDemoWindow"
        },
        "codeKind": "snippet",
        "code": "from examples.app_workflows import FilterBatchEditWindow, DropImportPipelineWindow\n\n# 命令行直接启动：\n# python -B examples/app_workflows/filter_batch_edit_app.py\n# python -B examples/app_workflows/drop_import_pipeline_app.py",
        "images": [
          {
            "src": "assets/widgets/data-workspace/AppWorkflows.png",
            "alt": "M22 / M28 完整业务工作流示例 (examples.app_workflows) 控件截图",
            "caption": "M22 / M28 完整业务工作流示例 (examples.app_workflows)"
          }
        ]
      }
    ]
  },
  {
    "id": "workspace-tools",
    "title": "工作区与停靠外壳 (M5 / M14)",
    "category": "布局与卡片",
    "topGroup": "custom",
    "module": "fluentkit.components.workspace",
    "importHint": "from fluentkit.components.workspace import DocumentTabView, WorkspaceManager, ResponsiveWorkspace, AutoHideDockManager, TaskCenter, LogConsole, NotificationCenter",
    "origin": "custom",
    "extraDep": "非顶层导出",
    "lead": "覆盖独立子包 `fluentkit.components.workspace` 全部 38 项导出（多文档标签、工作区快照与预设、响应式三栏壳层、自动隐藏停靠、撤销重做、任务/日志/通知中心与多屏恢复工具），并补齐 M5 `FluentDockHost` 与自适应布局/主从视图配套枚举。",
    "widgets": [
      {
        "id": "DocumentTabView",
        "name": "DocumentTabView / DocumentRecord / CloseDecision",
        "aliases": [
          "DocumentRecord",
          "CloseDecision",
          "promptDirtyDocumentClose",
          "WorkspaceDemoWindow"
        ],
        "origin": "custom",
        "summary": "多文档标签容器，支持脏状态标记、关闭前保存/放弃/取消确认、草稿恢复与视图状态保存钩子。",
        "notes": [
          "M14 多文档工作区独立示例：`examples/workspace/m14_workspace_demo.py`（`WorkspaceDemoWindow(parent=None)`），对应 Gallery `fluent-dock-widget/multi-doc-workspace`。"
        ],
        "api": {
          "importPath": "from fluentkit.components.workspace import DocumentTabView, DocumentRecord, CloseDecision, promptDirtyDocumentClose",
          "signature": "DocumentTabView(parent=None, *, emptyText=\"暂无打开的文档\", movable=True, scrollable=True, showAddButton=True, interactiveClosePrompt=False)",
          "methods": "`openDocument(...)`、`activateDocument(id)`、`saveDocument(id)`、`closeDocument(id)`、`closeAllDocuments()`、`setSaveHandler(fn)`、`setCloseConfirmHandler(fn)`、`setDraftHandlers(...)`",
          "signals": "`documentOpened`、`documentClosed`、`documentActivated`、`documentDirtyChanged`、`documentTitleChanged`、`documentOrderChanged`、`documentCloseRejected`、`documentAddRequested`、`draftSaved`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import DocumentTabView\n\ntabs = DocumentTabView()\ntabs.documentActivated.connect(lambda doc_id: print(\"active:\", doc_id))",
        "images": [
          {
            "src": "assets/widgets/workspace-tools/DocumentTabView.png",
            "alt": "DocumentTabView / DocumentRecord / CloseDecision 控件截图",
            "caption": "DocumentTabView / DocumentRecord / CloseDecision"
          }
        ]
      },
      {
        "id": "WorkspaceManager",
        "name": "WorkspaceManager / WorkspaceSnapshot / PresetStore",
        "aliases": [
          "WORKSPACE_SCHEMA_VERSION",
          "ScreenReference",
          "DataViewSnapshot",
          "DocumentSnapshot",
          "WorkspaceSnapshot",
          "PresetStore",
          "SnapshotValidationError",
          "UnsupportedSchemaError",
          "RestoreReport",
          "resolveDataViewAnchor"
        ],
        "origin": "custom",
        "summary": "工作区布局、文档清单与数据视图锚点的快照持久化管理器，内置 schema 版本校验、预设库与多屏坐标安全恢复。",
        "api": {
          "importPath": "from fluentkit.components.workspace import WORKSPACE_SCHEMA_VERSION, WorkspaceManager, WorkspaceSnapshot, DocumentSnapshot, DataViewSnapshot, ScreenReference, PresetStore, RestoreReport, SnapshotValidationError, UnsupportedSchemaError, resolveDataViewAnchor",
          "signature": "WorkspaceManager(dockHost, *, documentTabs=None, commandManager=None, undoManager=None, autoHideManager=None, responsiveWorkspace=None, presetStore=None, window=None, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentDockHost\nfrom fluentkit.components.workspace import DocumentTabView, WorkspaceManager, WORKSPACE_SCHEMA_VERSION\n\nhost = FluentDockHost()\ntabs = DocumentTabView()\nmgr = WorkspaceManager(dockHost=host, documentTabs=tabs)\nprint(\"schema version:\", WORKSPACE_SCHEMA_VERSION)",
        "images": [
          {
            "src": "assets/widgets/workspace-tools/WorkspaceManager.png",
            "alt": "WorkspaceManager / WorkspaceSnapshot / PresetStore 控件截图",
            "caption": "WorkspaceManager / WorkspaceSnapshot / PresetStore"
          }
        ]
      },
      {
        "id": "ResponsiveWorkspace",
        "name": "ResponsiveWorkspace / CompactPane",
        "aliases": [
          "CompactPane"
        ],
        "origin": "custom",
        "summary": "三栏响应式工作区壳层（导航 / 文档主区 / 属性检查器），在窄屏下自动切换为单区抽屉/标签模式。",
        "api": {
          "importPath": "from fluentkit.components.workspace import ResponsiveWorkspace, CompactPane",
          "methods": "`setNavigationWidget(w)`、`setDocumentWidget(w)`、`setInspectorWidget(w)`、`setDocumentTabs(tabs)`、`setBreakpoints(...)`",
          "signals": "`breakpointChanged`、`compactPaneChanged`、`inspectorModeChanged`、`expandedPresetChanged`",
          "signature": "ResponsiveWorkspace(parent=None, *, navigationWidget=None, documentWidget=None, inspectorWidget=None, documentTabs=None, navigationTitle=\"目录与筛选\", inspectorTitle=\"属性与详情\", ...)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import ResponsiveWorkspace\n\nws = ResponsiveWorkspace()",
        "images": [
          {
            "src": "assets/widgets/workspace-tools/ResponsiveWorkspace.png",
            "alt": "ResponsiveWorkspace / CompactPane 控件截图",
            "caption": "ResponsiveWorkspace / CompactPane"
          }
        ]
      },
      {
        "id": "AutoHideDockManager",
        "name": "AutoHideDockManager / FluentDockHost / M5 布局辅助枚举",
        "aliases": [
          "AutoHideSide",
          "AutoHideEntry",
          "FluentDockHost",
          "isSupportedDockHost",
          "Breakpoint",
          "ResponsiveBreakpoints",
          "AdaptiveLayoutMode",
          "AdaptivePanelMode",
          "AdaptivePanelCompactMode",
          "AdaptivePanelMediumMode",
          "ListDetailsMode",
          "ListDetailItem"
        ],
        "origin": "custom",
        "summary": "自动隐藏停靠面板管理器，以及 M5 停靠宿主 `FluentDockHost`（含布局保存/恢复与 `tabifyDocks`）和自适应布局/主从视图枚举。参见 [自适应与停靠布局 (M5)](#/liber-layout)。",
        "api": {
          "importPath": "from fluentkit.components.workspace import AutoHideDockManager, AutoHideSide, AutoHideEntry\nfrom fluentkit import FluentDockHost, isSupportedDockHost, Breakpoint, ResponsiveBreakpoints, AdaptiveLayoutMode, AdaptivePanelMode, AdaptivePanelCompactMode, AdaptivePanelMediumMode, ListDetailsMode, ListDetailItem",
          "methods": "`AutoHideDockManager.registerDock(...)`、`attachFluentDock(...)`、`expandDock(...)`、`collapseActive()`、`toggleDock(...)`、`setPinned(...)`；`FluentDockHost.addDock(...)`、`tabifyDocks(...)`、`showDock(...)`、`hideDock(...)`",
          "signals": "`AutoHideDockManager`: `dockExpanded`、`dockCollapsed`、`dockPinnedChanged`；`FluentDockHost`: `layoutRestored`、`defaultLayoutRestored`、`dockRegistered`、`dockUnregistered`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentDockHost, isSupportedDockHost\nfrom fluentkit.components.workspace import AutoHideDockManager\n\nhost = FluentDockHost()\nassert isSupportedDockHost(host)",
        "images": [
          {
            "src": "assets/widgets/workspace-tools/AutoHideDockManager.png",
            "alt": "AutoHideDockManager / FluentDockHost / M5 布局辅助枚举 控件截图",
            "caption": "AutoHideDockManager / FluentDockHost / M5 布局辅助枚举"
          }
        ]
      },
      {
        "id": "UndoRedoManager",
        "name": "UndoRedoManager / UndoCommand / UndoStack",
        "aliases": [
          "UndoCommand",
          "UndoStack"
        ],
        "origin": "custom",
        "summary": "轻量通用撤销/重做命令栈管理器，支持多文档上下文隔离与批量撤销。",
        "api": {
          "importPath": "from fluentkit.components.workspace import UndoRedoManager, UndoCommand, UndoStack",
          "signature": "UndoRedoManager(parent=None, *, maxDepth=100)",
          "methods": "`maxDepth()`、`activeDocumentId()`、`setActiveDocument(docId)`、`push(cmd)`、`record(...)`、`beginMacro(text)`、`endMacro()`、`undo()`、`redo()`、`canUndo()`、`canRedo()`、`clear()`",
          "signals": "`activeDocumentChanged`、`stackChanged`、`canUndoChanged`、`canRedoChanged`、`commandUndone`、`commandRedone`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import UndoRedoManager\n\nundo_mgr = UndoRedoManager()",
        "images": [
          {
            "src": "assets/widgets/workspace-tools/UndoRedoManager.png",
            "alt": "UndoRedoManager / UndoCommand / UndoStack 控件截图",
            "caption": "UndoRedoManager / UndoCommand / UndoStack"
          }
        ]
      },
      {
        "id": "TaskCenter",
        "name": "TaskCenter / LogConsole / NotificationCenter",
        "aliases": [
          "TaskStatus",
          "TaskCancelToken",
          "TaskEntry",
          "LogLevel",
          "LogEntry",
          "LogConsole",
          "NotificationLevel",
          "NotificationItem",
          "NotificationCenter"
        ],
        "origin": "custom",
        "summary": "工作区运行状态三件套：后台任务进度与取消/重试中心 `TaskCenter`、分级检索日志控制台 `LogConsole` 以及去重未读计数通知中心 `NotificationCenter`。",
        "api": {
          "importPath": "from fluentkit.components.workspace import TaskCenter, TaskStatus, TaskCancelToken, TaskEntry, LogConsole, LogLevel, LogEntry, NotificationCenter, NotificationLevel, NotificationItem",
          "methods": "`TaskCenter`: `startTask`、`updateTask`、`completeTask`、`failTask`、`cancelTask`、`retryTask`、`clearFinished`；`LogConsole`: `debug`/`info`/`warning`/`error`/`critical`、`setMinLevel`、`setSearchText`；`NotificationCenter`: `notify`、`markRead`、`markAllRead`、`dismiss`、`clear`",
          "signals": "`TaskCenter`: `taskAdded`、`taskUpdated`、`taskCancelRequested`、`taskRetryRequested`、`taskCompleted`；`LogConsole`: `logAppended`、`logsTruncated`、`logsCleared`；`NotificationCenter`: `notificationAdded`、`notificationDeduplicated`、`unreadCountChanged`、`notificationRead`、`notificationsCleared`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import TaskCenter, LogConsole, NotificationCenter\n\ntasks = TaskCenter()\nlogs = LogConsole(maxEntries=500)\nnotifs = NotificationCenter()\nlogs.info(\"工作区已初始化\")",
        "images": [
          {
            "src": "assets/widgets/workspace-tools/TaskCenter.png",
            "alt": "TaskCenter / LogConsole / NotificationCenter 控件截图",
            "caption": "TaskCenter / LogConsole / NotificationCenter"
          }
        ]
      },
      {
        "id": "WorkspaceUtils",
        "name": "原子文件写入与多屏几何辅助函数",
        "aliases": [
          "atomicWriteText",
          "atomicWriteJson",
          "readJsonFile",
          "clampRectToScreens",
          "currentScreenDicts"
        ],
        "origin": "custom",
        "summary": "保障配置与快照安全落盘的原子写函数及多显示器拔插后的窗口矩形夹取工具。",
        "api": {
          "importPath": "from fluentkit.components.workspace import atomicWriteText, atomicWriteJson, readJsonFile, clampRectToScreens, currentScreenDicts"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import currentScreenDicts, atomicWriteJson\n\nprint(\"screens:\", len(currentScreenDicts()))",
        "images": [
          {
            "src": "assets/widgets/workspace-tools/WorkspaceUtils.png",
            "alt": "原子文件写入与多屏几何辅助函数 控件截图",
            "caption": "原子文件写入与多屏几何辅助函数"
          }
        ]
      }
    ]
  },
  {
    "id": "ai-conversations",
    "title": "多会话 AI 协作工作台 (M8 / M16)",
    "category": "聊天与 AI",
    "topGroup": "custom",
    "module": "fluentkit.components.conversations",
    "importHint": "from fluentkit.components.conversations import ConversationWorkspace, ConversationCoordinator, VirtualMessageList, ExtendedToolCallCard, EditableApprovalCard, MockEventReplayer",
    "origin": "custom",
    "extraDep": "非顶层导出",
    "lead": "覆盖独立子包 `fluentkit.components.conversations` 全部 60 项导出（M16 多会话 AI 工作台、虚拟化长消息列表、可编辑审批、附件与三维场景引用、事件协调器与离线回放、Markdown 流式解析与多端适配器），并补齐 M8 顶层配套枚举与卡片组。Gallery 中通过 `assistant-panel/multi-conversation` 启动。",
    "widgets": [
      {
        "id": "ConversationWorkspace",
        "name": "ConversationWorkspace",
        "origin": "custom",
        "summary": "多会话 AI 协作主工作区，支持侧边会话列表、窄屏抽屉自适应、虚拟化消息流、草稿附件、审批与场景引用定位。",
        "notes": [
          "独立示例：`python examples/widgets/m16_conversations_demo.py`。",
          "M16 独立演示窗口：`examples/widgets/m16_conversations_demo.py`（`M16ConversationsDemoWindow(parent=None)`），对应 Gallery `assistant-panel/multi-conversation`。"
        ],
        "api": {
          "importPath": "from fluentkit.components.conversations import ConversationWorkspace, ConversationCoordinator",
          "signature": "ConversationWorkspace(coordinator=None, parent=None, *, narrowBreakpoint=780, shortcutMode=SendShortcutMode.ENTER, virtualizationEnabled=True, stopTimeoutPollMs=500)",
          "methods": "`createConversation(...)`、`switchConversation(id)`、`toggleSidebar()`、`toggleDetails()`、`closeDetails()`、`addDraftAttachment(...)`、`locateCitation(...)`、`dispose()`",
          "signals": "`conversationSwitched`、`citationLocated`、`approvalSubmitted`、`codeCopied`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import ConversationWorkspace\n\nws = ConversationWorkspace()\nws.resize(1120, 700)",
        "aliases": [
          "M16ConversationsDemoWindow"
        ],
        "images": [
          {
            "src": "assets/widgets/ai-conversations/ConversationWorkspace.png",
            "alt": "ConversationWorkspace 控件截图",
            "caption": "ConversationWorkspace"
          }
        ]
      },
      {
        "id": "VirtualMessageList",
        "name": "VirtualMessageList / VirtualMessageRowWidget / ScrollAnchor",
        "aliases": [
          "VirtualMessageRowWidget",
          "ScrollAnchor"
        ],
        "origin": "custom",
        "summary": "面向超长 AI 会话的虚拟化消息列表与对象池行控件，支持增量追加、流式更新、自动跟随底部与按宽度测量行高。",
        "api": {
          "importPath": "from fluentkit.components.conversations import VirtualMessageList, VirtualMessageRowWidget, ScrollAnchor",
          "signature": "VirtualMessageList(parent=None, *, overscan=3, defaultRowHeight=96, ...)",
          "methods": "`setMessages(msgs)`、`appendMessage(msg)`、`updateMessage(msg)`、`setVirtualizationEnabled(bool)`、`totalCount()`、`activeRowCount()`、`poolSize()`、`visibleRange()`、`clear()`",
          "signals": "`retryRequested`、`copyRequested`、`citationClicked`、`attachmentClicked`、`messageSelected`、`followBottomChanged`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import VirtualMessageList\n\nmsg_list = VirtualMessageList(overscan=3)",
        "images": [
          {
            "src": "assets/widgets/ai-conversations/VirtualMessageList.png",
            "alt": "VirtualMessageList / VirtualMessageRowWidget / ScrollAnchor 控件截图",
            "caption": "VirtualMessageList / VirtualMessageRowWidget / ScrollAnchor"
          }
        ]
      },
      {
        "id": "ExtendedToolCallCard",
        "name": "ExtendedToolCallCard / EditableApprovalCard",
        "aliases": [
          "EditableApprovalCard",
          "ToolCallRecord",
          "ApprovalRecord",
          "ApprovalDecisionRequest"
        ],
        "origin": "custom",
        "summary": "M16 扩展工具调用卡片 `ExtendedToolCallCard`（支持进度、参数、结果、耗时与错误展示）与可编辑 Diff 审批卡片 `EditableApprovalCard`（支持草稿修订、决裁原因与过期标记）。",
        "api": {
          "importPath": "from fluentkit.components.conversations import ExtendedToolCallCard, EditableApprovalCard, ToolCallRecord, ApprovalRecord, ApprovalDecisionRequest",
          "signature": "ExtendedToolCallCard(record, parent=None) / EditableApprovalCard(record, parent=None)",
          "methods": "`ExtendedToolCallCard.record()`、`updateRecord(rec)`；`EditableApprovalCard.draftDiff()`、`setViewIndex(idx)`、`copyOriginal()`、`markSuperseded(...)`、`submitDecision(...)`、`updateRecord(rec)`",
          "signals": "`ExtendedToolCallCard`: `copied`；`EditableApprovalCard`: `decisionSubmitted`、`draftChanged`、`copied`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import (\n    ExtendedToolCallCard, EditableApprovalCard, ToolCallRecord, ApprovalRecord\n)\n\ntool_rec = ToolCallRecord(callId=\"call-1\", toolName=\"read_file\", status=\"succeeded\", durationMs=24)\ntool_card = ExtendedToolCallCard(tool_rec)\n\napp_rec = ApprovalRecord(\n    approvalId=\"apr-1\",\n    title=\"应用配置补丁\",\n    diffText=\"--- a/app.cfg\\n+++ b/app.cfg\\n@@ -1 +1 @@\\n-debug=false\\n+debug=true\",\n)\napproval_card = EditableApprovalCard(app_rec)",
        "images": [
          {
            "src": "assets/widgets/ai-conversations/ExtendedToolCallCard.png",
            "alt": "ExtendedToolCallCard / EditableApprovalCard 控件截图",
            "caption": "ExtendedToolCallCard / EditableApprovalCard"
          }
        ]
      },
      {
        "id": "SuggestionCardGroup",
        "name": "SuggestionCardGroup / SuggestionCard / Diff 解析模型 (M8)",
        "aliases": [
          "SuggestionCard",
          "SuggestionLayout",
          "ApprovalStatus",
          "AssistantState",
          "AssistantMessageRole",
          "AssistantMessage",
          "DiffLineType",
          "DiffLine",
          "DiffHunk",
          "DiffFile",
          "parseUnifiedDiff"
        ],
        "origin": "custom",
        "summary": "M8 顶层导出的建议卡片组 `SuggestionCardGroup`、可点击建议卡片 `SuggestionCard`，以及助手状态与统一 Diff 解析模型（`parseUnifiedDiff`）。参见 [AI 助手与卡片 (M8)](#/liber-ai)。",
        "api": {
          "importPath": "from fluentkit import SuggestionCardGroup, SuggestionCard, SuggestionItem, SuggestionLayout, ApprovalStatus, AssistantState, AssistantMessageRole, AssistantMessage, DiffLineType, DiffLine, DiffHunk, DiffFile, parseUnifiedDiff",
          "signature": "SuggestionCardGroup(items=(), parent=None, ...) / SuggestionCard(item_or_title, ...)",
          "methods": "`SuggestionCardGroup.layoutMode()`、`setLayoutMode(...)`、`columns()`、`setColumns(n)`、`cards()`、`setItems(items)`、`addSuggestion(item)`",
          "signals": "`SuggestionCardGroup`: `suggestionSelected`；`SuggestionCard`: `clicked`、`promptSelected`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SuggestionCardGroup, SuggestionItem, parseUnifiedDiff\n\ngroup = SuggestionCardGroup([SuggestionItem(\"总结\", \"提炼关键变更\", \"请总结当前版本改动\")])\nfiles = parseUnifiedDiff(\"--- a/x.py\\n+++ b/x.py\\n@@ -1 +1 @@\\n-a = 1\\n+a = 2\")\nprint(\"parsed files:\", len(files))",
        "images": [
          {
            "src": "assets/widgets/ai-conversations/SuggestionCardGroup.png",
            "alt": "SuggestionCardGroup / SuggestionCard / Diff 解析模型 (M8) 控件截图",
            "caption": "SuggestionCardGroup / SuggestionCard / Diff 解析模型 (M8)"
          }
        ]
      },
      {
        "id": "AttachmentChip",
        "name": "AttachmentChip / AttachmentStrip / SceneCitationCard / SceneCitationList",
        "aliases": [
          "AttachmentStrip",
          "AttachmentRef",
          "AttachmentResolveResult",
          "SceneCitationCard",
          "SceneCitationList",
          "SceneCitationRef",
          "SceneCitationBridge",
          "InMemorySceneCitationBridge",
          "CitationLocateResult"
        ],
        "origin": "custom",
        "summary": "消息附件条与三维场景引用定位卡片，支持异步预览解析、移除附件与跳转到场景对象/坐标。",
        "api": {
          "importPath": "from fluentkit.components.conversations import AttachmentChip, AttachmentStrip, AttachmentRef, AttachmentResolveResult, SceneCitationCard, SceneCitationList, SceneCitationRef, SceneCitationBridge, InMemorySceneCitationBridge, CitationLocateResult",
          "signals": "`AttachmentStrip`: `attachmentClicked`、`attachmentRemoved`；`SceneCitationList`: `locateRequested`、`copied`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import AttachmentStrip, SceneCitationList\n\nstrip = AttachmentStrip(removable=True)\ncites = SceneCitationList()",
        "images": [
          {
            "src": "assets/widgets/ai-conversations/AttachmentChip.png",
            "alt": "AttachmentChip / AttachmentStrip / SceneCitationCard / SceneCitationList 控件截图",
            "caption": "AttachmentChip / AttachmentStrip / SceneCitationCard / SceneCitationList"
          }
        ]
      },
      {
        "id": "ConversationCoordinator",
        "name": "ConversationCoordinator / ConversationRepository / MockEventReplayer",
        "aliases": [
          "ConversationRepository",
          "CoordinatorNotification",
          "MockEventReplayer",
          "ConversationState",
          "MessageRole",
          "AttemptStatus",
          "ResponseAttempt",
          "ConversationMessage",
          "ConversationRecord",
          "formatByteSize",
          "EventKind",
          "IngestStatus",
          "StreamEvent",
          "EventIngestResult",
          "SendRequest",
          "StopRequest",
          "RetryRequest",
          "ReplayRequest",
          "SAMPLE_DIFF",
          "buildSampleEvents",
          "buildInterleavedEvents",
          "loadEventsFromJson",
          "saveEventsToJson",
          "populateLongConversation"
        ],
        "origin": "custom",
        "summary": "多会话事件流协调器、仓储、核心状态模型与离线回放工具（含交错并发流事件构造与长会话压测生成器）。",
        "api": {
          "importPath": "from fluentkit.components.conversations import ConversationCoordinator, ConversationRepository, CoordinatorNotification, MockEventReplayer, ConversationState, MessageRole, AttemptStatus, ResponseAttempt, ConversationMessage, ConversationRecord, formatByteSize, EventKind, IngestStatus, StreamEvent, EventIngestResult, SendRequest, StopRequest, RetryRequest, ReplayRequest, SAMPLE_DIFF, buildSampleEvents, buildInterleavedEvents, loadEventsFromJson, saveEventsToJson, populateLongConversation",
          "signature": "ConversationCoordinator(repository=None, host=None, *, gapWindowSize=8, maxBufferedEvents=64, stopTimeoutSec=5.0, clock=None) / MockEventReplayer(coordinator, events)",
          "methods": "`MockEventReplayer.reset()`、`step()`、`replayAll()`、`play()`、`stopPlayback()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import (\n    ConversationCoordinator, buildSampleEvents, MockEventReplayer\n)\n\ncoordinator = ConversationCoordinator()\nevents = buildSampleEvents()\nreplayer = MockEventReplayer(coordinator, events)\nreplayer.replayAll()",
        "images": [
          {
            "src": "assets/widgets/ai-conversations/ConversationCoordinator.png",
            "alt": "ConversationCoordinator / ConversationRepository / MockEventReplayer 控件截图",
            "caption": "ConversationCoordinator / ConversationRepository / MockEventReplayer"
          }
        ]
      },
      {
        "id": "ConversationAdapters",
        "name": "视图、持久化、任务中心与宿主适配器",
        "aliases": [
          "ConversationViewAdapter",
          "NativeConversationAdapter",
          "WebConversationAdapter",
          "SingleSessionFallbackAdapter",
          "PersistenceAdapter",
          "MemoryPersistenceAdapter",
          "JsonFilePersistenceAdapter",
          "TaskCenterBridge",
          "InMemoryTaskCenterBridge",
          "ConversationHostAdapter",
          "RecordingHostAdapter"
        ],
        "origin": "custom",
        "summary": "解耦多会话核心与具体渲染器（原生 Qt / WebEngine / 单会话回退）、本地持久化（内存 / JSON）、`TaskCenter` 桥接与宿主动作回调。",
        "api": {
          "importPath": "from fluentkit.components.conversations import ConversationViewAdapter, NativeConversationAdapter, WebConversationAdapter, SingleSessionFallbackAdapter, PersistenceAdapter, MemoryPersistenceAdapter, JsonFilePersistenceAdapter, TaskCenterBridge, InMemoryTaskCenterBridge, ConversationHostAdapter, RecordingHostAdapter"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import MemoryPersistenceAdapter, InMemoryTaskCenterBridge\n\nstore = MemoryPersistenceAdapter()\ntask_bridge = InMemoryTaskCenterBridge()",
        "images": [
          {
            "src": "assets/widgets/ai-conversations/ConversationAdapters.png",
            "alt": "视图、持久化、任务中心与宿主适配器 控件截图",
            "caption": "视图、持久化、任务中心与宿主适配器"
          }
        ]
      },
      {
        "id": "StreamingMarkdownParser",
        "name": "StreamingMarkdownParser 与行内渲染",
        "aliases": [
          "MarkdownBlock",
          "MarkdownBlockKind",
          "highlightCodeToHtml",
          "renderInlineMarkdown"
        ],
        "origin": "custom",
        "summary": "面向流式输出增量的轻量 Markdown 分块解析器与代码高亮/行内 HTML 渲染工具。",
        "api": {
          "importPath": "from fluentkit.components.conversations import StreamingMarkdownParser, MarkdownBlock, MarkdownBlockKind, highlightCodeToHtml, renderInlineMarkdown",
          "signature": "StreamingMarkdownParser(*, maxCacheEntries=512)",
          "methods": "`parse(text, *, citationIndices=(), accentColor=\"#0067c0\", dark=False, highlightCode=False)`、`finalize(...)`、`renderHtml(...)`、`rawText()`、`clearCache()`、`cacheStats()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import StreamingMarkdownParser\n\nparser = StreamingMarkdownParser()\nblocks = parser.parse(\"Hello **Fluent**\\n\\n```python\\nprint(1)\\n```\", highlightCode=True)\nhtml = parser.renderHtml(\"Hello **Fluent**\", final=True)\nprint(\"blocks:\", len(blocks), \"html len:\", len(html))",
        "images": [
          {
            "src": "assets/widgets/ai-conversations/StreamingMarkdownParser.png",
            "alt": "StreamingMarkdownParser 与行内渲染 控件截图",
            "caption": "StreamingMarkdownParser 与行内渲染"
          }
        ]
      }
    ]
  }
];
