window.DOCS_CUSTOM = [
  {
    "id": "top-navigation",
    "title": "顶部导航窗口与导航栏",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "qfluentwidgets.window.fluent_window / components.navigation.top_navigation_bar",
    "importHint": "from qfluentwidgets import TopNavigationFluentWindow, TopNavigationBar",
    "origin": "custom",
    "lead": "在官方侧边导航之外新增水平顶部导航方案，支持响应式双阈值宽度折叠（`hideWidth` / `showWidth`）与返回按钮。",
    "widgets": [
      {
        "id": "TopNavigationFluentWindow",
        "name": "TopNavigationFluentWindow",
        "origin": "custom",
        "images": [
          {
            "src": "assets/top-navigation.png",
            "alt": "完整顶部导航窗口实拍",
            "caption": "TopNavigationFluentWindow 完整水平导航窗口效果"
          }
        ],
        "summary": "继承 `FluentWindowBase` 的水平导航主窗口，将导航项置于标题栏下方，适合希望释放横向空间的数据与工具应用。",
        "difference": "相比左侧竖栏 `FluentWindow`，横向工作区更宽；注意 `setResponsiveWidth(hideWidth, showWidth)` 必须传入两个宽度阈值（迟滞防抖）。",
        "api": {
          "importPath": "from qfluentwidgets import TopNavigationFluentWindow, FluentIcon",
          "signature": "TopNavigationFluentWindow(parent=None, showReturnButton=False)",
          "methods": "`addSubInterface(...)`、`removeInterface(...)`、`setResponsiveWidth(hideWidth, showWidth)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom qfluentwidgets import TopNavigationFluentWindow, FluentIcon\n\nclass TopWindow(TopNavigationFluentWindow):\n    def __init__(self):\n        super().__init__(showReturnButton=False)\n        self.resize(960, 620)\n        self.setResponsiveWidth(820, 900)\n\n        home_page = QWidget(self)\n        home_page.setObjectName(\"homePage\")\n        chart_page = QWidget(self)\n        chart_page.setObjectName(\"chartPage\")\n        log_page = QWidget(self)\n        log_page.setObjectName(\"logPage\")\n\n        self.addSubInterface(home_page, FluentIcon.HOME, \"概览\")\n        self.addSubInterface(chart_page, FluentIcon.PIE_SINGLE, \"图表\")\n        self.addSubInterface(log_page, FluentIcon.DOCUMENT, \"日志\")\n\nif __name__ == \"__main__\":\n    app = QApplication(sys.argv)\n    win = TopWindow()\n    win.show()\n    sys.exit(app.exec())"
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
            "src": "assets/top-nav-bar.png",
            "alt": "TopNavigationBar 真实 Qt 渲染预览",
            "caption": "TopNavigationBar 独立水平导航栏组件"
          }
        ],
        "summary": "可独立嵌入任意 `QWidget` 的水平导航栏组件（子项 `TopNavigationBarPushButton`），支持图标/文字显隐切换、自定义选中色与 `QStackedWidget` 绑定。",
        "api": {
          "importPath": "from qfluentwidgets import TopNavigationBar, FluentIcon",
          "signature": "TopNavigationBar(parent=None, showReturnButton=False)",
          "methods": "`addItem(...)`、`addWidget(...)`、`insertItem(...)`、`removeWidget(...)`、`setCurrentItem(key)`、`setTextVisible(bool)`、`setSelectedColor(color)`、`setResponsiveWidth(hideWidth, showWidth)`、`setReturnButtonVisible(bool)`、`setStackedWidget(sw)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom qfluentwidgets import TopNavigationBar, FluentIcon\n\napp = QApplication(sys.argv)\nbar = TopNavigationBar(showReturnButton=True)\nbar.addItem(\"home\", FluentIcon.HOME, \"Overview\")\nbar.addItem(\"widgets\", FluentIcon.APPLICATION, \"Widgets\")\nbar.setCurrentItem(\"widgets\")\nbar.setResponsiveWidth(760, 840)\nbar.resize(900, 56)\nbar.show()\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "drawer-window",
    "title": "抽屉窗口",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "qfluentwidgets.window.drawer_window",
    "importHint": "from qfluentwidgets import DrawerWindow, Drawer",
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
            "src": "assets/drawer-window.png",
            "alt": "DrawerWindow 右侧滑出抽屉真实预览",
            "caption": "DrawerWindow 右侧抽屉开启状态"
          }
        ],
        "summary": "`DrawerWindow` 内置 `left_drawer`、`right_drawer`、`top_drawer`、`bottom_drawer` 四个 `Drawer` 实例及点击遮罩自动关闭逻辑。",
        "api": {
          "importPath": "from qfluentwidgets import DrawerWindow, Drawer, BodyLabel",
          "signature": "DrawerWindow(parent=None)",
          "methods": "`set_central_widget(widget)`、`show_drawer(direction: str, size: int=300, title: str=None)`、`hide_all_drawers()`；内容添加至 `window.<dir>_drawer.content_layout`"
        },
        "notes": [
          "参数顺序：`show_drawer(direction, size=300, title=None)` 中 `size` 在 `title` 之前，建议显式使用关键字参数。"
        ],
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom qfluentwidgets import DrawerWindow, BodyLabel\n\napp = QApplication(sys.argv)\nwin = DrawerWindow()\nwin.resize(960, 640)\n\nmain_content = QWidget(win)\nQVBoxLayout(main_content).addWidget(BodyLabel(\"主工作区内容\", main_content))\nwin.set_central_widget(main_content)\n\nwin.right_drawer.content_layout.addWidget(BodyLabel(\"属性配置区\"))\nwin.show()\nwin.show_drawer(\"right\", size=320, title=\"属性面板\")\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "hybrid-window",
    "title": "QML Hybrid 混合窗口",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "qfluentwidgets.hybrid",
    "importHint": "from qfluentwidgets.hybrid import FluentHybridWindow, HybridSplashScreen",
    "origin": "custom",
    "extraDep": "非顶层导出 / 需 QtQuick",
    "lead": "结合 Qt Widgets 业务页面与 QML 动效壳层（侧栏、标题栏、启动页）。自 `1.11.3.post2` 起，`qfluentwidgets.hybrid` 包入口已自动导入 `resource_qml`（注册全部 4 个 QML 与 2 个 QSS 资源），并修复了 Qt 6.12+ Windows 下的 QRhi/OpenGL 冲突，直接导入 `FluentHybridWindow` 或 `HybridSplashScreen` 即可使用。",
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
            "src": "assets/hybrid-window.gif",
            "alt": "QML Hybrid 窗口动效预览",
            "caption": "FluentHybridWindow 动效预览（754 KB 轻量化 GIF）"
          }
        ],
        "summary": "继承 `FluentWindowBase`，通过 `qfluentwidgets.hybrid` 内置 QML 壳层与通信桥渲染导航动效。",
        "api": {
          "importPath": "from qfluentwidgets.hybrid import FluentHybridWindow",
          "signature": "FluentHybridWindow(parent=None)",
          "methods": "`addSubInterface(...)`、`toggleSidebar()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom qfluentwidgets.hybrid import FluentHybridWindow  # 1.11.3.post2 自动注册 :/qml 资源\nfrom qfluentwidgets import FluentIcon\n\napp = QApplication(sys.argv)\nwin = FluentHybridWindow()\nwin.resize(960, 620)\nhome_page = QWidget(win)\nhome_page.setObjectName(\"homePage\")\nwin.addSubInterface(home_page, FluentIcon.HOME, \"首页\")\nwin.show()\nsys.exit(app.exec())"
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
            "src": "assets/hybrid-splash.png",
            "alt": "HybridSplashScreen 启动页预览",
            "caption": "QML 动态启动页静态预览"
          }
        ],
        "summary": "QML 实现的带渐变与过渡动画启动页，支持亮暗色、图标颜色、标题与描述文案配置。",
        "api": {
          "importPath": "from qfluentwidgets.hybrid import HybridSplashScreen, QmlSplashScreen",
          "signature": "HybridSplashScreen(parent=None)",
          "methods": "`setIcon(icon)`、`setTitle(text)`、`setDescription(text)`、`setIconColor(color)`、`setDark(bool)`、`showFor(ms)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom qfluentwidgets.hybrid import HybridSplashScreen  # 1.11.3.post2 自动注册 :/qml 资源\n\napp = QApplication(sys.argv)\nsplash = HybridSplashScreen()\nsplash.setTitle(\"Desktop Studio\")\nsplash.setDescription(\"正在初始化工作区...\")\nsplash.setDark(True)\nsplash.showFor(1800)\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "splitter",
    "title": "分割器",
    "category": "布局与卡片",
    "topGroup": "custom",
    "module": "qfluentwidgets.components.layout.splitter",
    "importHint": "from qfluentwidgets import FluentSplitter, DragOnlySplitter",
    "origin": "custom",
    "lead": "扩展原生 `QSplitter`，提供带折叠按钮的 `FluentSplitter` 与极简仅拖拽 `DragOnlySplitter`（手柄类 `FluentSplitterHandle` / `DragOnlySplitterHandle` / `CollapseButton` 为内部子件）。",
    "widgets": [
      {
        "id": "FluentSplitter",
        "name": "FluentSplitter",
        "origin": "custom",
        "images": [
          {
            "src": "assets/splitter.png",
            "alt": "FluentSplitter 与 DragOnlySplitter 实拍预览",
            "caption": "带一键折叠按钮的 FluentSplitter 与极简 DragOnlySplitter"
          }
        ],
        "summary": "使用带 `CollapseButton` 的分割手柄支持一键收起/展开相邻面板。",
        "difference": "需要可折叠侧栏/底部控制台选 `FluentSplitter`；只调整分栏比例且防误点折叠时选 `DragOnlySplitter`。",
        "api": {
          "importPath": "from qfluentwidgets import FluentSplitter",
          "signature": "FluentSplitter(orientation=Qt.Horizontal, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QTextEdit\nfrom qfluentwidgets import FluentSplitter\n\nsplitter = FluentSplitter(Qt.Horizontal)\nsplitter.addWidget(QTextEdit(\"左侧导航\"))\nsplitter.addWidget(QTextEdit(\"主工作区\"))"
      },
      {
        "id": "DragOnlySplitter",
        "name": "DragOnlySplitter",
        "origin": "custom",
        "images": [
          {
            "src": "assets/splitter.png",
            "alt": "DragOnlySplitter 分割器预览",
            "caption": "共用分割器图：无折叠按钮的仅拖拽分割线"
          }
        ],
        "summary": "移除折叠按钮，保留纯净的拖拽调整分栏尺寸体验。",
        "api": {
          "importPath": "from qfluentwidgets import DragOnlySplitter",
          "signature": "DragOnlySplitter(orientation=Qt.Horizontal, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QTextEdit\nfrom qfluentwidgets import DragOnlySplitter\n\ndrag_only = DragOnlySplitter(Qt.Vertical)\ndrag_only.addWidget(QTextEdit(\"上部视图\"))\ndrag_only.addWidget(QTextEdit(\"下部日志\"))"
      }
    ]
  },
  {
    "id": "menu-bar",
    "title": "菜单栏",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "qfluentwidgets.components.widgets.menu_bar",
    "importHint": "from qfluentwidgets import MenuBar, MenuBarItem",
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
            "src": "assets/menu-bar.png",
            "alt": "MenuBar 菜单栏示例预览",
            "caption": "Fluent 风格应用菜单栏"
          }
        ],
        "summary": "替代原生 `QMenuBar`，统一亮暗色背景与圆角弹出菜单（配合 `RoundMenu` / `CheckableMenu`）。",
        "api": {
          "importPath": "from qfluentwidgets import MenuBar, RoundMenu, Action, FluentIcon",
          "signature": "MenuBar(parent=None)",
          "methods": "`addMenu(text, menu)`、`addCheckableMenu(...)`、`insertMenu(...)`、`removeMenu(...)`、`menus()`、`menuItemAt(i)`、`clear()`、`count()`"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets import MenuBar, RoundMenu, Action, FluentIcon\n\nbar = MenuBar()\nfile_menu = RoundMenu(\"文件\", bar)\nfile_menu.addAction(Action(FluentIcon.FOLDER, \"打开工程\"))\nfile_menu.addAction(Action(FluentIcon.SAVE, \"保存\"))\nbar.addMenu(\"文件\", file_menu)"
      }
    ]
  },
  {
    "id": "command-bar",
    "title": "命令栏（官方与增强）",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "qfluentwidgets.components.widgets.{command_bar, command_bar_views}",
    "importHint": "from qfluentwidgets import CommandBar, CommandBarView, VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, DockPosition",
    "origin": "enhanced",
    "lead": "包含官方水平 `CommandBar` / `CommandBarView`，以及二开新增的垂直、响应式自动溢出、四边拖拽停靠命令栏与对应 Flyout View 封装。",
    "widgets": [
      {
        "id": "CommandBar",
        "name": "CommandBar / CommandBarView",
        "aliases": [
          "CommandBarView"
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
          "importPath": "from qfluentwidgets import CommandBar, CommandBarView, Action, FluentIcon",
          "methods": "`addAction(action)`、`addHiddenAction(action)`、`addSeparator()`、`setToolButtonStyle(...)`"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets import CommandBar, Action, FluentIcon\n\nbar = CommandBar()\nbar.addAction(Action(FluentIcon.ADD, \"新建\"))\nbar.addAction(Action(FluentIcon.SAVE, \"保存\"))"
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
            "src": "assets/command-bar.png",
            "alt": "水平与垂直命令栏预览",
            "caption": "VerticalCommandBar 与 ResponsiveCommandBar"
          },
          {
            "src": "assets/command-bar-movable.png",
            "alt": "MovableCommandBar 四边拖拽停靠预览",
            "caption": "MovableCommandBar 四边停靠"
          }
        ],
        "summary": "`VerticalCommandBar` 适合侧边动作列；`ResponsiveCommandBar` 在宽度不足时自动把溢出动作收纳进「更多」菜单；`MovableCommandBar` 支持拖拽停靠至父容器四边（配合 `DockPosition` 枚举）。",
        "api": {
          "importPath": "from qfluentwidgets import VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, DockPosition, Action, FluentIcon",
          "methods": "`setResponsive(bool)`、`isResponsive()`、`setDockPosition(DockPosition)`、`dockPosition()`"
        },
        "notes": [
          "源码注意：`CommandBar` 基类间距方法存在历史拼写 `setSpaing()`；使用 View 封装类时为标准命名 `setSpacing()`。"
        ],
        "codeKind": "snippet",
        "code": "from qfluentwidgets import MovableCommandBar, DockPosition, Action, FluentIcon\n\ncmd = MovableCommandBar()\ncmd.setResponsive(True)\ncmd.setDockPosition(DockPosition.TOP)\ncmd.addAction(Action(FluentIcon.ADD, \"新建\"))\ncmd.addAction(Action(FluentIcon.EDIT, \"编辑\"))\ncmd.addAction(Action(FluentIcon.DELETE, \"删除\"))"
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
            "src": "assets/command-bar-views.png",
            "alt": "三种 CommandBarView 真实 Qt 渲染预览",
            "caption": "左：VerticalCommandBarView；右上：ResponsiveCommandBarView；右下：MovableCommandBarView"
          }
        ],
        "summary": "继承 `FlyoutViewBase` 的命令栏视图封装，未在顶层 `qfluentwidgets` 自动导出。可直接挂载到布局或传入 `Flyout.make(view, target=btn, parent=window)`。",
        "api": {
          "importPath": "from qfluentwidgets.components.widgets.command_bar_views import VerticalCommandBarView, ResponsiveCommandBarView, MovableCommandBarView",
          "methods": "`setButtonTight(bool)`、`setSpacing(int)`、`resizeToSuitableWidth()` / `resizeToSuitableHeight()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout\nfrom qfluentwidgets import Action, FluentIcon, DockPosition\nfrom qfluentwidgets.components.widgets.command_bar_views import (\n    VerticalCommandBarView, ResponsiveCommandBarView, MovableCommandBarView\n)\n\napp = QApplication(sys.argv)\nwin = QWidget()\nlayout = QHBoxLayout(win)\n\nv_view = VerticalCommandBarView()\nv_view.addAction(Action(FluentIcon.ADD, \"Add\"))\nlayout.addWidget(v_view)\n\nr_view = ResponsiveCommandBarView()\nr_view.setResponsive(True)\nr_view.addAction(Action(FluentIcon.COPY, \"Copy\"))\nlayout.addWidget(r_view)\n\nm_view = MovableCommandBarView()\nm_view.setDockPosition(DockPosition.TOP)\nm_view.addAction(Action(FluentIcon.MOVE, \"Move\"))\nlayout.addWidget(m_view)\n\nwin.resize(520, 140)\nwin.show()\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "tool-panel",
    "title": "工具面板",
    "category": "窗口与导航",
    "topGroup": "custom",
    "module": "qfluentwidgets.components.widgets.{tool_panel, tool_panel_views}",
    "importHint": "from qfluentwidgets import VerticalToolPanel",
    "origin": "custom",
    "lead": "面向绘图、标注、CAD 与图像编辑软件的紧凑工具面板，支持数据字典驱动、子工具弹出与互斥选中。",
    "widgets": [
      {
        "id": "VerticalToolPanel",
        "name": "VerticalToolPanel",
        "origin": "custom",
        "images": [
          {
            "src": "assets/tool-panel.png",
            "alt": "VerticalToolPanel 工具面板实拍",
            "caption": "VerticalToolPanel 工具切换效果"
          }
        ],
        "summary": "基于 `ToolPanel` 与 `ToolPanelButton`（支持 `subOptionChanged` 子工具切换），适合放置画笔、矩形、测距、放大等互斥工具。",
        "api": {
          "importPath": "from qfluentwidgets import VerticalToolPanel, DrawIcon",
          "signature": "VerticalToolPanel(parent=None)",
          "methods": "`addTool(data: dict)`、`addTools(list)`、`setTools(list)`、`currentTool()`、`setCurrentTool(btn)`、`clearTools()`",
          "signals": "`toolClicked(ToolPanelButton)`、`toolChanged(ToolPanelButton)`"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets import VerticalToolPanel, DrawIcon\n\npanel = VerticalToolPanel()\npanel.addTools([\n    {\"icon\": DrawIcon.CURSOR, \"text\": \"选择\", \"id\": \"select\"},\n    {\"icon\": DrawIcon.LINE, \"text\": \"直线\", \"id\": \"line\"},\n    {\"icon\": DrawIcon.RECTANGLE, \"text\": \"矩形\", \"id\": \"rect\"},\n])\npanel.toolChanged.connect(lambda btn: print(\"active tool:\", btn.toolData()))"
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
            "src": "assets/tool-panel-views.png",
            "alt": "ToolPanel View 封装家族真实预览",
            "caption": "左：VerticalToolPanelView；右上：HorizontalToolPanelView；右下：ResponsiveToolPanelView"
          }
        ],
        "summary": "分别面向 Flyout 垂直/水平挂载、固定视口滚动（`ScrollableToolPanelView`）以及空间不足自动切换滚动（`ResponsiveToolPanelView`）。",
        "api": {
          "importPath": "from qfluentwidgets.components.widgets.tool_panel_views import VerticalToolPanelView, HorizontalToolPanelView, ScrollableToolPanelView, ResponsiveToolPanelView"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout\nfrom qfluentwidgets import DrawIcon\nfrom qfluentwidgets.components.widgets.tool_panel_views import (\n    VerticalToolPanelView, HorizontalToolPanelView,\n    ScrollableToolPanelView, ResponsiveToolPanelView\n)\n\ntools = [\n    {\"icon\": DrawIcon.CURSOR, \"text\": \"选择\", \"id\": \"select\"},\n    {\"icon\": DrawIcon.LINE, \"text\": \"直线\", \"id\": \"line\"},\n]\n\napp = QApplication(sys.argv)\nwin = QWidget()\nlay = QHBoxLayout(win)\nfor v in [\n    VerticalToolPanelView(),\n    HorizontalToolPanelView(),\n    ScrollableToolPanelView(Qt.Vertical),\n    ResponsiveToolPanelView(Qt.Horizontal),\n]:\n    v.addTools(tools)\n    lay.addWidget(v)\nwin.show()\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "color-pickers",
    "title": "扩展颜色选择器",
    "category": "日期与弹窗",
    "topGroup": "custom",
    "module": "qfluentwidgets.components.dialog_box.{circle_color_picker, color_palette, color_picker_button, screen_color_picker}",
    "importHint": "from qfluentwidgets import CircleColorPicker, ScreenColorPicker, ColorPalette, DropDownColorPalette, ColorButton",
    "origin": "custom",
    "lead": "在官方 `ColorDialog` 基础上补充圆形预设色板、全局屏幕吸色器、下拉色板及四类一体化颜色按钮。",
    "widgets": [
      {
        "id": "CircleColorPicker",
        "name": "CircleColorPicker",
        "origin": "custom",
        "images": [
          {
            "src": "assets/color-picker.png",
            "alt": "圆形预设色板与颜色按钮预览",
            "caption": "顶部圆点列为 CircleColorPicker，下方为 DropDownColorPalette 与 ColorButton"
          }
        ],
        "summary": "横向排列的圆形预设色块组件，支持右键移除、追加自定义颜色及实时选中反馈。",
        "api": {
          "importPath": "from qfluentwidgets import CircleColorPicker",
          "signature": "CircleColorPicker(colors=None, parent=None)",
          "methods": "`setColors(list)`、`setColor(color)`、`color()`、`addColor(color)`、`removeColor(color)`",
          "signals": "`colorChanged(QColor)`、`addColorClicked()`、`colorRemoved(QColor)`、`colorAdded(QColor)`、`colorsChanged(list)`"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets import CircleColorPicker\n\npicker = CircleColorPicker(colors=[\"#009faa\", \"#0f6cbd\", \"#107c10\", \"#d83b01\"])\npicker.colorChanged.connect(lambda c: print(\"selected:\", c.name()))"
      },
      {
        "id": "ScreenColorPicker",
        "name": "ScreenColorPicker",
        "origin": "custom",
        "images": [
          {
            "src": "assets/screen-color-picker.png",
            "alt": "ScreenColorPicker 触发按钮与 HEX 显示预览",
            "caption": "ScreenColorPicker 控件外观；点击吸色按钮后弹出全屏放大镜采样叠层"
          }
        ],
        "summary": "包含颜色预览、HEX 输入与吸色触发按钮，调用 `startPicking()` 或点击按钮启动全屏像素采样（支持滚轮缩放与 `Esc` 取消）。",
        "api": {
          "importPath": "from qfluentwidgets import ScreenColorPicker",
          "signature": "ScreenColorPicker(color=Qt.white, parent=None)",
          "methods": "`startPicking()`、`setColor(color)`",
          "signals": "`colorChanged(QColor)`"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets import ScreenColorPicker\n\neyedropper = ScreenColorPicker()\neyedropper.colorChanged.connect(lambda c: print(\"picked:\", c.name()))\n# 调用 eyedropper.startPicking() 进入全屏吸色模式"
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
            "src": "assets/color-picker.png",
            "alt": "ColorPalette 与 ColorButton 家族预览",
            "caption": "集成吸色、主题色板、预设圆点与 ColorDialog 的一体化颜色按钮"
          }
        ],
        "summary": "`ColorPalette` 为主题色与标准色浮层网格；`DropDownColorPalette` 为其下拉按钮封装；`ColorButton` 集成全部入口，另有单一模式 `ColorDialogButton`、`CircleColorButton`、`ScreenColorButton`。",
        "api": {
          "importPath": "from qfluentwidgets import ColorPalette, DropDownColorPalette, ColorButton, ColorDialogButton, CircleColorButton, ScreenColorButton",
          "signature": "ColorButton(color, title, parent=None, icon=None, showPreview=True, customColors=None)",
          "signals": "`colorChanged(QColor)` / `colorSelected(QColor)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtGui import QColor\nfrom qfluentwidgets import ColorButton, DropDownColorPalette, FluentIcon\n\nbtn = ColorButton(QColor(\"#009faa\"), \"描边颜色\")\nbtn.colorChanged.connect(lambda c: print(c.name()))\ndd_palette = DropDownColorPalette(FluentIcon.PALETTE)"
      },
      {
        "id": "CustomDropDownColorPalette",
        "name": "CustomDropDownColorPalette",
        "origin": "custom",
        "summary": "自定义下拉调色盘。可通过 `from qfluentwidgets import CustomDropDownColorPalette` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from qfluentwidgets import CustomDropDownColorPalette",
          "signature": "CustomDropDownColorPalette(icon=FIF.PALETTE, parent=None, color='#009faa', paletteColors=None, customColors=None, enableAlpha=False)",
          "methods": "`setColor`, `setPaletteColors`, `setCustomColors`, `addCustomColor`",
          "signals": "`colorChanged`, `customColorsUpdated`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomDropDownColorPalette 示例",
        "code": "from qfluentwidgets import CustomDropDownColorPalette\n\nwidget = CustomDropDownColorPalette()",
        "images": [
          {
            "src": "assets/ext/ext-color-pickers.png",
            "alt": "自定义下拉拾色与圆形拾色器总览（5 个真实 Qt 渲染）",
            "caption": "自定义下拉拾色与圆形拾色器总览（5 个真实 Qt 渲染）"
          }
        ]
      },
      {
        "id": "CustomDropDownColorPicker",
        "name": "CustomDropDownColorPicker",
        "origin": "custom",
        "summary": "自定义下拉拾色器。可通过 `from qfluentwidgets import CustomDropDownColorPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from qfluentwidgets import CustomDropDownColorPicker",
          "signature": "CustomDropDownColorPicker(color='#009faa', title='', parent=None, icon=None, showPreview=True, customColors=None, enableAlpha=True)",
          "methods": "`setColor`, `setEnableAlpha`, `setCustomColors`, `addCustomColor`",
          "signals": "`customColorsUpdated`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomDropDownColorPicker 示例",
        "code": "from qfluentwidgets import CustomDropDownColorPicker\n\nwidget = CustomDropDownColorPicker()"
      },
      {
        "id": "HorizontalCircleColorPicker",
        "name": "HorizontalCircleColorPicker",
        "origin": "custom",
        "summary": "水平圆形拾色器。可通过 `from qfluentwidgets import HorizontalCircleColorPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from qfluentwidgets import HorizontalCircleColorPicker",
          "signature": "HorizontalCircleColorPicker(colors=None, parent=None, spacing=10, showAddButton=True)",
          "methods": "`setSpacing`, `setColors`, `addColor`, `removeColor`",
          "signals": "`colorChanged`, `addColorClicked`, `colorRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "HorizontalCircleColorPicker 示例",
        "code": "from qfluentwidgets import HorizontalCircleColorPicker\n\nwidget = HorizontalCircleColorPicker()"
      },
      {
        "id": "VerticalCircleColorPicker",
        "name": "VerticalCircleColorPicker",
        "origin": "custom",
        "summary": "垂直圆形拾色器。可通过 `from qfluentwidgets import VerticalCircleColorPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from qfluentwidgets import VerticalCircleColorPicker",
          "signature": "VerticalCircleColorPicker(colors=None, parent=None, spacing=10, showAddButton=True)",
          "methods": "`setSpacing`, `setColors`, `addColor`, `removeColor`",
          "signals": "`colorChanged`, `addColorClicked`, `colorRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "VerticalCircleColorPicker 示例",
        "code": "from qfluentwidgets import VerticalCircleColorPicker\n\nwidget = VerticalCircleColorPicker()"
      },
      {
        "id": "FlowCircleColorPicker",
        "name": "FlowCircleColorPicker",
        "origin": "custom",
        "summary": "流式圆形拾色器。可通过 `from qfluentwidgets import FlowCircleColorPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from qfluentwidgets import FlowCircleColorPicker",
          "signature": "FlowCircleColorPicker(colors=None, parent=None, horizontalSpacing=10, verticalSpacing=10, showAddButton=True)",
          "methods": "`setHorizontalSpacing`, `setVerticalSpacing`, `setColors`, `addColor`",
          "signals": "`colorChanged`, `addColorClicked`, `colorRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "FlowCircleColorPicker 示例",
        "code": "from qfluentwidgets import FlowCircleColorPicker\n\nwidget = FlowCircleColorPicker()"
      }
    ]
  },
  {
    "id": "vispy",
    "title": "Vispy 2D/3D 与交互绘图",
    "category": "图表与绘图",
    "topGroup": "custom",
    "module": "qfluentwidgets.components.vispy",
    "importHint": "from qfluentwidgets import VispyWidget2D, VispyWidget3D, DrawingView, InteractiveDrawingWidget\nfrom qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench",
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
            "src": "assets/vispy-2d.png",
            "alt": "VispyWidget2D 曲线与散点实拍",
            "caption": "VispyWidget2D 曲线、散点与图形叠加"
          }
        ],
        "summary": "封装 2D 网格、缩放平移相机与常见图元管理接口。",
        "api": {
          "importPath": "from qfluentwidgets import VispyWidget2D, VISPY_AVAILABLE",
          "signature": "VispyWidget2D(parent=None)",
          "methods": "`set_theme(is_dark: bool)`、`add_line(pos, color=\"white\", width=1.0) -> str`、`add_markers(pos, colors=\"white\", sizes=5.0, symbol=\"o\") -> str`、`add_rectangle`、`add_ellipse`、`add_polygon`、`add_image`、`add_text`、`remove_visual(id)`、`update_visual(id, ...)`、`clear_all()`、`auto_range()`",
          "signals": "`visualAdded(str)`、`visualRemoved(str)`"
        },
        "codeKind": "snippet",
        "code": "import numpy as np\nfrom qfluentwidgets import VispyWidget2D, VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    w2d = VispyWidget2D()\n    x = np.linspace(0, 10, 200)\n    line_id = w2d.add_line(np.column_stack([x, np.sin(x)]), color=(0.0, 0.62, 0.67, 1.0))\n    w2d.auto_range()"
      },
      {
        "id": "VispyWidget3D",
        "name": "VispyWidget3D",
        "origin": "custom",
        "extraDep": "需 [full]",
        "images": [
          {
            "src": "assets/vispy-3d.png",
            "alt": "VispyWidget3D 点云与坐标系实拍",
            "caption": "VispyWidget3D 点云与 3D 坐标系"
          }
        ],
        "summary": "封装 3D 相机（默认 `turntable`）与点云、网格、曲面、体渲染能力。注意参数名为 `sizes`（复数）。",
        "api": {
          "importPath": "from qfluentwidgets import VispyWidget3D",
          "signature": "VispyWidget3D(parent=None, camera_mode: str=\"turntable\")",
          "methods": "`add_points(xyz, colors=\"white\", sizes=5.0, symbol=\"disc\") -> str`、`add_line3d`、`add_mesh`、`add_surface`、`add_volume`、`add_axes`、`add_gridlines`、`add_text3d`、`set_view`、`auto_range()`",
          "signals": "`visualAdded(str)`、`visualRemoved(str)`"
        },
        "codeKind": "snippet",
        "code": "import numpy as np\nfrom qfluentwidgets import VispyWidget3D, VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    w3d = VispyWidget3D(camera_mode=\"turntable\")\n    pts = np.random.normal(size=(800, 3))\n    pts_id = w3d.add_points(pts, sizes=4)\n    w3d.add_axes()\n    w3d.auto_range()"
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
            "src": "assets/vispy-drawing.png",
            "alt": "InteractiveDrawingWidget 交互式绘图画布实拍",
            "caption": "InteractiveDrawingWidget 图元绘制与编辑"
          }
        ],
        "summary": "`InteractiveDrawingWidget` 是完整交互画布（含图层、选择、坐标换算、几何图元编辑、站点/路径与方向管理、快照存取与浮动坐标标签开关）；`DrawingView` 在其外层封装了工具面板与属性配置面板（默认激活选择模式，传 `legacy_defaults=True` 可恢复旧版默认平移）。底层 `canvas` 监听 `camera.transform.changed` 并发射 `cameraChanged()` 以驱动叠加层即时同步。",
        "api": {
          "importPath": "from qfluentwidgets import DrawingView, InteractiveDrawingWidget, InteractionMode, LayerManager\nfrom qfluentwidgets.components.vispy.drawing import PATH_DIRECTIONS, PATH_DIRECTION_LABELS, add_path_with_auto_stations, get_path_direction, set_path_direction",
          "signature": "DrawingView(parent=None, scale_factor=0.05, grid_size=5000.0, grid_spacing=1.0, legacy_defaults=False) / InteractiveDrawingWidget(parent=None, scale_factor=1.0, origin_offset=(0.0, 0.0), grid_size=100.0, grid_spacing=10.0, show_coord_label=True)",
          "methods": "`addLine(points, style=None)`、`addBezierCurve(control_points, degree=2, style=None)`、`addArc(center, radius, start_angle, end_angle, style=None)`、`addCircle(center, radius, style=None)`、`addRectangle(pos, size, style=None)`、`addPolygon(vertices, style=None)`、`addMarkers(positions, sizes=None, symbol=\"o\", style=None)`、`addImage(data, ...)`、`addStation(x, y, name=\"\", ...)`、`addPath(start_station_id, end_station_id, direction=\"forward\", ...)`、`setPathDirection(path_id, direction)`、`getPathDirection(path_id)`、`setCoordLabelVisible(visible)`、`isCoordLabelVisible()`、`createRectangleWithSize(pos, width_text, height_text, ...)`、`saveDocumentSnapshot()`、`loadDocumentSnapshot(snapshot)`、`setBasemapCalibration(calibration)`、`setSnapEnabled(enabled)`、`setOrthoEnabled(enabled)`、`removePrimitive(primitive_id)`、`updatePrimitive(primitive_id, **kwargs)`、`clearAll()`、`shutdown()`",
          "signals": "`primitiveAdded(str)`、`primitiveRemoved(str)`、`selectionChanged(list)`、`interactionModeChanged(InteractionMode)`、`primitiveMoved(list, float, float)`、`changeSetCommitted(object)`、`constraintConflict(object)`、`deleteBlocked(object)`（底层 `canvas` 另发射 `mouseMoved` 与 `cameraChanged`）"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets import InteractiveDrawingWidget, VISPY_AVAILABLE\nfrom qfluentwidgets.components.vispy.drawing import (\n    PATH_DIRECTION_BIDIRECTIONAL,\n    PATH_DIRECTION_LABELS,\n)\n\nif VISPY_AVAILABLE:\n    canvas = InteractiveDrawingWidget(\n        scale_factor=1.0,\n        origin_offset=(0.0, 0.0),\n        grid_size=100.0,\n        grid_spacing=10.0,\n        show_coord_label=False,\n    )\n    canvas.addRectangle((0.0, 0.0), (12.0, 8.0))\n    s1 = canvas.addStation(2.0, 4.0, name=\"S1\")\n    s2 = canvas.addStation(8.0, 4.0, name=\"S2\")\n    p1 = canvas.addPath(s1, s2, direction=PATH_DIRECTION_BIDIRECTIONAL)\n    direction = canvas.getPathDirection(p1)\n    print(\"path direction:\", PATH_DIRECTION_LABELS[direction])\n    canvas.constraintConflict.connect(lambda info: print(\"conflict:\", info))"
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
            "src": "assets/liber/drawing-view-workbench.png",
            "alt": "DrawingViewWorkbench 默认仓库示例场景浅色主题实拍",
            "caption": "DrawingViewWorkbench（默认示例场景）：左侧 11 工具导轨、实时标尺、箭头路径、右侧属性/图层/对象面板与无遮挡缩放条"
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
          "importPath": "from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench",
          "signature": "DrawingViewWorkbench(parent=None, *, blank=False)",
          "methods": "`set_tool(tool)`、`current_tool()`、`set_zone_shape(shape)`、`set_zone_preset(preset_key)`、`new_blank_scene()`、`is_blank_scene()`、`load_demo_basemap_only()`、`reset_demo_scene()`、`select_layer(layer_id)`、`toggle_layer_visible(layer_id)`、`toggle_layer_locked(layer_id)`、`delete_selected(cascade=False)`、`clear_selection()`、`fit_view()`、`export_svg_string()`、`export_svg_to_file(path)`、`undo()`、`redo()`、`refresh_ui()`、`show_toast(message)`、`shutdown()`",
          "signals": "无自定义信号（内部 `drawingWidget` 发射 `primitiveAdded` / `primitiveRemoved` / `selectionChanged` / `interactionModeChanged` / `primitiveMoved` / `changeSetCommitted` / `constraintConflict` / `deleteBlocked`；底层 `canvas` 发射 `mouseMoved` / `cameraChanged`）"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench\nfrom qfluentwidgets import VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    wb = DrawingViewWorkbench()  # 默认加载一号仓库示例场景\n    wb.set_tool(\"zone\")\n    wb.set_zone_shape(\"rect\")       # \"rect\" | \"polygon\"\n    wb.set_zone_preset(\"staging\")   # \"zone\" | \"staging\" | \"slot\" | \"review\" | \"charge\"\n    svg_text = wb.export_svg_string()\n    print(\"SVG length:\", len(svg_text))"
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
            "src": "assets/liber/drawing-view-workbench-blank.png",
            "alt": "DrawingViewWorkbench 空白画布浅色主题实拍",
            "caption": "DrawingViewWorkbench(blank=True)：保留四语义空图层、引导文案与图层栏「示例底图」按需载入入口"
          }
        ],
        "summary": "以 `blank=True` 启动（或点击顶栏「空白」按钮 / 调用 `new_blank_scene()`），清空全部示例对象、关系、底图配准与撤销历史，保留 `stations`、`paths`、`zones`、`basemap` 四个语义图层且 SVG/叠加层无示例底图残留，适合从零绘制仓库或平面布局（Gallery 路由：`vispy-2d-3d-drawing/drawing-view-workbench-blank`）。",
        "notes": [
          "从零绘制流程：使用左侧 `Z`（功能区域，支持矩形/多边形与 5 种预设）、`S`（站点）、`A`（路径，空白处自动建站与原子撤销/约束校验）及基础图形工具即可直接创建业务对象。",
          "按需加载底图：点击图层面板标题栏「示例底图」或调用 `load_demo_basemap_only()`，仅向 `basemap` 层载入仓库底图而不影响已有区域/站点/路径；调用 `reset_demo_scene()` 可恢复完整示例场景。"
        ],
        "api": {
          "importPath": "from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench",
          "signature": "DrawingViewWorkbench(parent=None, *, blank=True)",
          "methods": "`new_blank_scene()`、`is_blank_scene()`、`load_demo_basemap_only()`、`reset_demo_scene()`、`set_tool(tool)`、`set_zone_shape(shape)`、`set_zone_preset(preset_key)`、`export_svg_string()`、`undo()`、`redo()`、`fit_view()`、`shutdown()`",
          "signals": "无自定义信号（内部 `drawingWidget` 与 `canvas` 信号同上）"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench\nfrom qfluentwidgets import VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    wb = DrawingViewWorkbench(blank=True)\n    assert wb.is_blank_scene()\n    wb.set_tool(\"zone\")\n    wb.set_zone_shape(\"polygon\")\n    wb.set_zone_preset(\"slot\")\n    # 需要参考底图时按需载入（不影响已绘制的区域/站点/路径）\n    wb.load_demo_basemap_only()"
      }
    ]
  },
  {
    "id": "echarts",
    "title": "ECharts 图表",
    "category": "图表与绘图",
    "topGroup": "custom",
    "module": "qfluentwidgets.components.charts",
    "importHint": "from qfluentwidgets.components.charts import EChartsWidget, register_chart",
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
            "src": "assets/echarts-dynamic.png",
            "alt": "EChartsWidget 动态折线图实拍",
            "caption": "EChartsWidget 动态时序更新"
          }
        ],
        "summary": "`EChartsWidget` 内置右键菜单、点击桥接与增量推送；需要更严格生命周期控制时可用 `echarts_widget_strict.EChartsWidgetStrict`。",
        "api": {
          "importPath": "from qfluentwidgets.components.charts import EChartsWidget",
          "signature": "EChartsWidget(parent=None)  # Windows 下须传有效 QWidget 父对象",
          "methods": "`setOption(option)`、`pushData(data)`、`contextMenuEvent(event)`",
          "signals": "`chartClicked(dict)`、`pageReloaded()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom qfluentwidgets.components.charts import EChartsWidget\nfrom qfluentwidgets.components.charts.presets import basic_line_chart\n\napp = QApplication(sys.argv)\nhost = QWidget()\nhost.resize(860, 520)\nlayout = QVBoxLayout(host)\n\nchart = EChartsWidget(host)\noption = basic_line_chart(\n    x_data=[\"周一\", \"周二\", \"周三\", \"周四\", \"周五\"],\n    y_data=[120, 200, 150, 260, 190],\n    title=\"访问趋势\"\n)\nchart.setOption(option)\nchart.chartClicked.connect(lambda info: print(\"clicked:\", info))\nlayout.addWidget(chart)\n\nhost.show()\nsys.exit(app.exec())"
      },
      {
        "id": "ChartManager",
        "name": "ChartManager 与 presets 预设库",
        "origin": "custom",
        "images": [
          {
            "src": "assets/echarts-view.png",
            "alt": "ChartManager 多图管理与预设实拍",
            "caption": "ChartManager 注册管理与多图预设接口"
          }
        ],
        "summary": "集中管理多个 `EChartsWidget` 的配置注册、热更新、重载与注销；`presets` 子模块内置折线、柱状、环形/饼图、散点、地图、K 线、雷达、树状、仪表盘、3D 与 `managed_*` 预设。",
        "api": {
          "importPath": "from qfluentwidgets.components.charts import ChartManager, get_chart_manager, register_chart, update_chart, reload_chart, reload_all_charts, get_chart_config, unregister_chart, get_registered_charts",
          "signals": "`ChartManager.chartReloaded()`、`dataUpdated(dict)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom qfluentwidgets.components.charts import (\n    EChartsWidget, register_chart, update_chart,\n    reload_chart, get_chart_config, get_registered_charts, unregister_chart\n)\nfrom qfluentwidgets.components.charts.presets import basic_bar_chart\n\napp = QApplication(sys.argv)\nhost = QWidget()\nlayout = QVBoxLayout(host)\nchart = EChartsWidget(host)\nlayout.addWidget(chart)\n\nopt = basic_bar_chart(x_data=[\"A\", \"B\", \"C\"], y_data=[10, 25, 18], title=\"初始\")\nchart.setOption(opt)\nregister_chart(\"sales\", chart, opt)\nprint(\"registered:\", get_registered_charts())\n\nnew_opt = basic_bar_chart(x_data=[\"A\", \"B\", \"C\"], y_data=[14, 30, 22], title=\"更新\")\nupdate_chart(\"sales\", new_opt)\nprint(\"saved title:\", get_chart_config(\"sales\").get(\"title\"))\nreload_chart(\"sales\")\nunregister_chart(\"sales\")"
      }
    ]
  },
  {
    "id": "chat-streaming",
    "title": "流式对话 (WebEngine)",
    "category": "聊天",
    "topGroup": "custom",
    "module": "qfluentwidgets.components.chat_web",
    "importHint": "from qfluentwidgets.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE",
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
            "src": "assets/chat-streaming.png",
            "alt": "StreamingChatView 真实 WebEngine 离屏渲染预览",
            "caption": "StreamingChatView 暗色主题、Markdown 与代码块实拍（QtWebEngine 离屏渲染）"
          }
        ],
        "summary": "面向 LLM 流式回复的高质量对话视图，导出 `WEBENGINE_AVAILABLE` 布尔标记供无 WebEngine 环境自动降级至 `ChatConversationView`。",
        "difference": "原生支持完整 Markdown、表格、LaTeX/KaTeX 公式与多语言高亮；代价是需要 `QtWebEngine` 依赖与更高内存占用。",
        "api": {
          "importPath": "from qfluentwidgets.components.chat_web import StreamingChatView, ChatBridge, WEBENGINE_AVAILABLE",
          "signature": "StreamingChatView(parent=None)",
          "methods": "`setTheme(dark: bool, accent: str=None)`、`appendMessage(role, content_md, msg_id=None, show_actions=False) -> str`、`beginStream(role=\"assistant\", msg_id=None, show_actions=False) -> str`、`appendStream(msg_id, chunk)`、`endStream(msg_id)`、`removeMessage(msg_id)`、`clear()`、`scrollToBottom()`",
          "signals": "`copyRequested(str, str)`、`actionRequested(str, str)`、`pageReady()`、`scrollStateChanged(bool)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom qfluentwidgets import ChatConversationView, ChatRole\nfrom qfluentwidgets.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE\n\napp = QApplication(sys.argv)\n\nif WEBENGINE_AVAILABLE:\n    chat = StreamingChatView()\n    chat.resize(760, 420)\n\n    def start_demo():\n        chat.setTheme(True, \"#1bc7d4\")  # dark: bool，切勿传 \"light\" 字符串\n        chat.appendMessage(\"user\", \"解释一下 PySide6 的信号槽\")\n        msg_id = chat.beginStream(\"assistant\")\n        chat.appendStream(msg_id, \"**信号槽**用于对象间解耦通信：\\n\\n\")\n        chat.appendStream(msg_id, \"```python\\nbtn.clicked.connect(handler)\\n```\")\n        chat.endStream(msg_id)\n\n    chat.pageReady.connect(start_demo)\n    chat.copyRequested.connect(lambda mid, text: print(\"copied:\", len(text)))\n    chat.show()\nelse:\n    fallback = ChatConversationView()\n    fallback.addMessage(ChatRole.USER, \"已自动降级为纯 Qt 原生对话\")\n    fallback.show()\n\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "chat-native",
    "title": "原生对话 (纯 Qt)",
    "category": "聊天",
    "topGroup": "custom",
    "module": "qfluentwidgets.components.widgets.chat",
    "importHint": "from qfluentwidgets import ChatConversationView, ChatMessageWidget, ChatRole",
    "origin": "custom",
    "lead": "无需 WebEngine、零额外第三方依赖的纯 Qt Fluent 2 风格对话气泡与会话视图，已由顶层 `qfluentwidgets` 直接导出。",
    "widgets": [
      {
        "id": "ChatConversationView",
        "name": "ChatConversationView",
        "origin": "custom",
        "images": [
          {
            "src": "assets/chat-native.png",
            "alt": "原生 ChatConversationView 真实 Qt 渲染预览",
            "caption": "ChatConversationView 气泡、时间戳、代码高亮与操作栏"
          }
        ],
        "summary": "继承 `SmoothScrollArea` 的会话容器，内置时间戳标签、自动滚动到底部与消息列表管理。",
        "difference": "启动瞬时完成、无需 `QtWebEngine`；适合日志对话、工单回复或轻量化桌面端。",
        "api": {
          "importPath": "from qfluentwidgets import ChatConversationView, ChatRole",
          "signature": "ChatConversationView(parent=None)",
          "methods": "`addTimestamp(text)`、`addMessage(role, text_or_segments=\"\", avatar=None, show_actions=False)`、`messages()`、`clear()`",
          "signals": "`messageAdded(ChatMessageWidget)`"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets import ChatConversationView, ChatRole\n\ncv = ChatConversationView()\ncv.addTimestamp(\"今天 14:30\")\ncv.addMessage(ChatRole.USER, \"如何切换暗色主题并设置主色？\")\n\n# 注意：text_or_segments 中代码块必须是 (language, code) 二元组，而非 dict\ncv.addMessage(\n    ChatRole.ASSISTANT,\n    [\n        \"调用 setTheme 与 setThemeColor 即可：\",\n        (\"python\", \"setTheme(Theme.DARK)\\nsetThemeColor('#009faa')\"),\n    ],\n    show_actions=True\n)"
      },
      {
        "id": "ChatMessageWidget",
        "name": "ChatMessageWidget / CodeBlockWidget / ChatBubble",
        "aliases": [
          "CodeBlockWidget",
          "ChatBubble",
          "ChatMessageActionBar",
          "ChatTimestampLabel"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/chat-native.png",
            "alt": "ChatMessageWidget 与 CodeBlockWidget 预览",
            "caption": "共用原生对话图：气泡与内置 Python 代码块即由此组组件构成"
          }
        ],
        "summary": "单条消息组件与内置轻量 Python 高亮代码块，配合 `ChatMessageActionBar` 提供复制、编辑、删除信号。",
        "api": {
          "importPath": "from qfluentwidgets import ChatMessageWidget, CodeBlockWidget, ChatBubble, ChatMessageActionBar, ChatTimestampLabel",
          "signature": "ChatMessageWidget(role=ChatRole.USER, text_or_segments=\"\", avatar=None, show_actions=False, parent=None)",
          "methods": "`role()`、`segments()`、`plainText()`、`setSegments(list)`；`CodeBlockWidget.setCode(code)`、`copyCode()`",
          "signals": "`copyClicked()`、`editClicked()`、`deleteClicked()`；`CodeBlockWidget.copied(str)`"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets import CodeBlockWidget\n\nblock = CodeBlockWidget(language=\"python\", code=\"print('hello fluent')\")\nblock.copied.connect(lambda code: print(\"copied chars:\", len(code)))"
      }
    ]
  },
  {
    "id": "extra-icons",
    "title": "AntDesignIcon 与 DrawIcon",
    "category": "通用与扩展图标",
    "topGroup": "custom",
    "module": "qfluentwidgets.common.icon",
    "importHint": "from qfluentwidgets import AntDesignIcon, DrawIcon",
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
            "src": "assets/official-labels-icons.png",
            "alt": "FluentIcon / AntDesignIcon / DrawIcon 实拍对比",
            "caption": "下排并列展示 FluentIcon、AntDesignIcon 与 DrawIcon"
          }
        ],
        "summary": "均继承自 `FluentIconBase`，可直接传入任意按钮、菜单、导航项与 `IconWidget`，自动随亮暗色切换 SVG 着色。",
        "api": {
          "importPath": "from qfluentwidgets import AntDesignIcon, DrawIcon, FluentIcon, ToolButton",
          "methods": "`AntDesignIcon` 共 600 个枚举（名称如 `ZOOMIN` 而非 `ZOOM_IN`，且无 `GITHUB`——GitHub 图标请用 `FluentIcon.GITHUB`）。`DrawIcon` 全部 9 个成员：`CIRCLE`、`CURSOR`、`CURVE`、`ELLIPSE`、`LINE`、`MOVE`、`POINT`、`POLYGON`、`RECTANGLE`。"
        },
        "codeKind": "snippet",
        "code": "from qfluentwidgets import AntDesignIcon, DrawIcon, FluentIcon, ToolButton\n\nzoom_btn = ToolButton(AntDesignIcon.ZOOMIN)\napi_btn = ToolButton(AntDesignIcon.API)\nline_btn = ToolButton(DrawIcon.LINE)\nrect_btn = ToolButton(DrawIcon.RECTANGLE)\ngh_btn = ToolButton(FluentIcon.GITHUB)"
      }
    ]
  }
];
