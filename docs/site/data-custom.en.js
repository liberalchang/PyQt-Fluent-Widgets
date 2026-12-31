window.DOCS_CUSTOM_EN = [
  {
    "id": "top-navigation",
    "title": "Top Navigation Window and Navigation Bar",
    "category": "Window & Navigation",
    "topGroup": "custom",
    "module": "fluentkit.window.fluent_window / components.navigation.top_navigation_bar",
    "importHint": "from fluentkit import TopNavigationFluentWindow, TopNavigationBar",
    "origin": "custom",
    "lead": "Adds a horizontal top-navigation option alongside the official sidebar navigation, with responsive two-threshold width collapsing (`hideWidth` / `showWidth`) and a return button.",
    "widgets": [
      {
        "id": "TopNavigationFluentWindow",
        "name": "TopNavigationFluentWindow",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/top-navigation/TopNavigationFluentWindow.png",
            "alt": "TopNavigationFluentWindow screenshot",
            "caption": "TopNavigationFluentWindow"
          }
        ],
        "summary": "A horizontal-navigation main window derived from `FluentWindowBase` that places navigation items below the title bar, ideal for data and tool applications that want more horizontal workspace.",
        "difference": "Compared with the left vertical-bar `FluentWindow`, the horizontal layout leaves the workspace wider; note that `setResponsiveWidth(hideWidth, showWidth)` requires two width thresholds (hysteresis debounce).",
        "api": {
          "importPath": "from fluentkit import TopNavigationFluentWindow, FluentIcon",
          "signature": "TopNavigationFluentWindow(parent=None, showReturnButton=False)",
          "methods": "`addSubInterface(...)`, `removeInterface(...)`, `setResponsiveWidth(hideWidth, showWidth)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom fluentkit import TopNavigationFluentWindow, FluentIcon\n\nclass TopWindow(TopNavigationFluentWindow):\n    def __init__(self):\n        super().__init__(showReturnButton=False)\n        self.resize(960, 620)\n        self.setResponsiveWidth(820, 900)\n\n        home_page = QWidget(self)\n        home_page.setObjectName(\"homePage\")\n        chart_page = QWidget(self)\n        chart_page.setObjectName(\"chartPage\")\n        log_page = QWidget(self)\n        log_page.setObjectName(\"logPage\")\n\n        self.addSubInterface(home_page, FluentIcon.HOME, \"Overview\")\n        self.addSubInterface(chart_page, FluentIcon.PIE_SINGLE, \"Charts\")\n        self.addSubInterface(log_page, FluentIcon.DOCUMENT, \"Logs\")\n\nif __name__ == \"__main__\":\n    app = QApplication(sys.argv)\n    win = TopWindow()\n    win.show()\n    sys.exit(app.exec())"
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
            "src": "assets/en/widgets/top-navigation/TopNavigationBar.png",
            "alt": "TopNavigationBar screenshot",
            "caption": "TopNavigationBar"
          }
        ],
        "summary": "A horizontal navigation bar component that can be embedded standalone in any `QWidget` (child item `TopNavigationBarPushButton`), supporting icon/text visibility toggling, custom selection color, and `QStackedWidget` binding.",
        "api": {
          "importPath": "from fluentkit import TopNavigationBar, FluentIcon",
          "signature": "TopNavigationBar(parent=None, showReturnButton=False)",
          "methods": "`addItem(...)`, `addWidget(...)`, `insertItem(...)`, `removeWidget(...)`, `setCurrentItem(key)`, `setTextVisible(bool)`, `setSelectedColor(color)`, `setResponsiveWidth(hideWidth, showWidth)`, `setReturnButtonVisible(bool)`, `setStackedWidget(sw)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit import TopNavigationBar, FluentIcon\n\napp = QApplication(sys.argv)\nbar = TopNavigationBar(showReturnButton=True)\nbar.addItem(\"home\", FluentIcon.HOME, \"Overview\")\nbar.addItem(\"widgets\", FluentIcon.APPLICATION, \"Widgets\")\nbar.setCurrentItem(\"widgets\")\nbar.setResponsiveWidth(760, 840)\nbar.resize(900, 56)\nbar.show()\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "drawer-window",
    "title": "Drawer Window",
    "category": "Window & Navigation",
    "topGroup": "custom",
    "module": "fluentkit.window.drawer_window",
    "importHint": "from fluentkit import DrawerWindow, Drawer",
    "origin": "custom",
    "lead": "Provides a four-direction drawer container with a translucent overlay and smooth slide animation, suited to property inspectors, filter panels, and temporary detail panes.",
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
            "src": "assets/en/widgets/drawer-window/DrawerWindow.png",
            "alt": "DrawerWindow / Drawer screenshot",
            "caption": "DrawerWindow / Drawer"
          }
        ],
        "summary": "`DrawerWindow` includes four built-in `Drawer` instances — `left_drawer`, `right_drawer`, `top_drawer`, and `bottom_drawer` — plus automatic closing when the overlay is clicked.",
        "api": {
          "importPath": "from fluentkit import DrawerWindow, Drawer, BodyLabel",
          "signature": "DrawerWindow(parent=None)",
          "methods": "`set_central_widget(widget)`, `show_drawer(direction: str, size: int=300, title: str=None)`, `hide_all_drawers()`; add content to `window.<dir>_drawer.content_layout`"
        },
        "notes": [
          "Argument order: in `show_drawer(direction, size=300, title=None)`, `size` comes before `title`; prefer explicit keyword arguments.",
          "In the Gallery, the `drawer-window/window-material` window and material acceptance page (`WindowMaterialPage`) together with the `WindowMaterialController` API are documented in [Fluent Window Material and Surface Resolution API](#/common-utils/WindowMaterialAPIs)."
        ],
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom fluentkit import DrawerWindow, BodyLabel\n\napp = QApplication(sys.argv)\nwin = DrawerWindow()\nwin.resize(960, 640)\n\nmain_content = QWidget(win)\nQVBoxLayout(main_content).addWidget(BodyLabel(\"Main workspace content\", main_content))\nwin.set_central_widget(main_content)\n\nwin.right_drawer.content_layout.addWidget(BodyLabel(\"Property settings\"))\nwin.show()\nwin.show_drawer(\"right\", size=320, title=\"Properties\")\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "hybrid-window",
    "title": "QML Hybrid Window",
    "category": "Window & Navigation",
    "topGroup": "custom",
    "module": "fluentkit.hybrid",
    "importHint": "from fluentkit.hybrid import FluentHybridWindow, HybridSplashScreen",
    "origin": "custom",
    "extraDep": "Not a top-level export / Requires QtQuick",
    "lead": "Combines Qt Widgets business pages with a QML motion shell (sidebar, title bar, splash screen). The `fluentkit.hybrid` package entry point already imports `resource_qml` automatically (registering all 4 QML and 2 QSS resources) and fixes the QRhi/OpenGL conflict on Windows with Qt 6.12+; simply import `FluentHybridWindow` or `HybridSplashScreen` to use it.",
    "callout": {
      "type": "warn",
      "text": "Compatibility note: in multi-window mode each Hybrid window holds its own communication bridge; if custom QML previously used the global `FluentUI.Bridge`, switch to the window context property `bridge`. When using `FluentHybridWindow` and `HybridSplashScreen` in the same process, test the startup order on your target environment."
    },
    "widgets": [
      {
        "id": "FluentHybridWindow",
        "name": "FluentHybridWindow",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/hybrid-window/FluentHybridWindow.png",
            "alt": "FluentHybridWindow screenshot",
            "caption": "FluentHybridWindow"
          }
        ],
        "summary": "Derived from `FluentWindowBase`, rendering navigation motion through the built-in QML shell and communication bridge of `fluentkit.hybrid`.",
        "api": {
          "importPath": "from fluentkit.hybrid import FluentHybridWindow",
          "signature": "FluentHybridWindow(parent=None)",
          "methods": "`addSubInterface(...)`, `toggleSidebar()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom fluentkit.hybrid import FluentHybridWindow  # 1.11.3.post2 auto-registers :/qml resources\nfrom fluentkit import FluentIcon\n\napp = QApplication(sys.argv)\nwin = FluentHybridWindow()\nwin.resize(960, 620)\nhome_page = QWidget(win)\nhome_page.setObjectName(\"homePage\")\nwin.addSubInterface(home_page, FluentIcon.HOME, \"Home\")\nwin.show()\nsys.exit(app.exec())"
      },
      {
        "id": "HybridSplashScreen",
        "name": "HybridSplashScreen (alias QmlSplashScreen)",
        "aliases": [
          "QmlSplashScreen"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/hybrid-window/HybridSplashScreen.png",
            "alt": "HybridSplashScreen (alias QmlSplashScreen) screenshot",
            "caption": "HybridSplashScreen (alias QmlSplashScreen)"
          }
        ],
        "summary": "A splash screen implemented in QML with gradient and transition animations, supporting light/dark themes, icon color, title, and description text configuration.",
        "api": {
          "importPath": "from fluentkit.hybrid import HybridSplashScreen, QmlSplashScreen",
          "signature": "HybridSplashScreen(parent=None)",
          "methods": "`setIcon(icon)`, `setTitle(text)`, `setDescription(text)`, `setIconColor(color)`, `setDark(bool)`, `showFor(ms)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit.hybrid import HybridSplashScreen  # 1.11.3.post2 auto-registers :/qml resources\n\napp = QApplication(sys.argv)\nsplash = HybridSplashScreen()\nsplash.setTitle(\"Desktop Studio\")\nsplash.setDescription(\"Initializing workspace...\")\nsplash.setDark(True)\nsplash.showFor(1800)\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "splitter",
    "title": "Splitters",
    "category": "Layout & Cards",
    "topGroup": "custom",
    "module": "fluentkit.components.layout.splitter",
    "importHint": "from fluentkit import FluentSplitter, DragOnlySplitter",
    "origin": "custom",
    "lead": "Extends the native `QSplitter` with `FluentSplitter` (with collapse buttons) and the minimal drag-only `DragOnlySplitter` (handle classes `FluentSplitterHandle` / `DragOnlySplitterHandle` / `CollapseButton` are internal child parts).",
    "widgets": [
      {
        "id": "FluentSplitter",
        "name": "FluentSplitter",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/splitter/FluentSplitter.png",
            "alt": "FluentSplitter screenshot",
            "caption": "FluentSplitter"
          }
        ],
        "summary": "Uses splitter handles with a `CollapseButton` to collapse/expand adjacent panes in one click.",
        "difference": "Choose `FluentSplitter` for collapsible sidebars or bottom consoles; choose `DragOnlySplitter` when you only need to resize panes and want to avoid accidental collapse clicks.",
        "api": {
          "importPath": "from fluentkit import FluentSplitter",
          "signature": "FluentSplitter(orientation=Qt.Horizontal, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QTextEdit\nfrom fluentkit import FluentSplitter\n\nsplitter = FluentSplitter(Qt.Horizontal)\nsplitter.addWidget(QTextEdit(\"Left navigation\"))\nsplitter.addWidget(QTextEdit(\"Main workspace\"))"
      },
      {
        "id": "DragOnlySplitter",
        "name": "DragOnlySplitter",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/splitter/DragOnlySplitter.png",
            "alt": "DragOnlySplitter screenshot",
            "caption": "DragOnlySplitter"
          }
        ],
        "summary": "Removes the collapse buttons and keeps a clean drag-to-resize splitter experience.",
        "api": {
          "importPath": "from fluentkit import DragOnlySplitter",
          "signature": "DragOnlySplitter(orientation=Qt.Horizontal, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QTextEdit\nfrom fluentkit import DragOnlySplitter\n\ndrag_only = DragOnlySplitter(Qt.Vertical)\ndrag_only.addWidget(QTextEdit(\"Top view\"))\ndrag_only.addWidget(QTextEdit(\"Bottom logs\"))"
      }
    ]
  },
  {
    "id": "menu-bar",
    "title": "Menu Bar",
    "category": "Window & Navigation",
    "topGroup": "custom",
    "module": "fluentkit.components.widgets.menu_bar",
    "importHint": "from fluentkit import MenuBar, MenuBarItem",
    "origin": "custom",
    "lead": "An application top menu bar styled to match Fluent visuals, embeddable directly via `FluentWindow.setMenuBar()`.",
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
            "src": "assets/en/widgets/menu-bar/MenuBar.png",
            "alt": "MenuBar / MenuBarItem screenshot",
            "caption": "MenuBar / MenuBarItem"
          }
        ],
        "summary": "Replaces the native `QMenuBar` with a unified light/dark background and rounded popup menus (used with `RoundMenu` / `CheckableMenu`).",
        "api": {
          "importPath": "from fluentkit import MenuBar, RoundMenu, Action, FluentIcon",
          "signature": "MenuBar(parent=None)",
          "methods": "`addMenu(text, menu)`, `addCheckableMenu(...)`, `insertMenu(...)`, `removeMenu(...)`, `menus()`, `menuItemAt(i)`, `clear()`, `count()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import MenuBar, RoundMenu, Action, FluentIcon\n\nbar = MenuBar()\nfile_menu = RoundMenu(\"File\", bar)\nfile_menu.addAction(Action(FluentIcon.FOLDER, \"Open Project\"))\nfile_menu.addAction(Action(FluentIcon.SAVE, \"Save\"))\nbar.addMenu(\"File\", file_menu)"
      }
    ]
  },
  {
    "id": "command-bar",
    "title": "Command Bars (Official & Enhanced)",
    "category": "Window & Navigation",
    "topGroup": "custom",
    "module": "fluentkit.components.widgets.{command_bar, command_bar_views}",
    "importHint": "from fluentkit import CommandBar, CommandBarView, VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, DockPosition",
    "origin": "enhanced",
    "lead": "Covers the official horizontal `CommandBar` / `CommandBarView` plus the custom vertical, responsive auto-overflow, and four-side drag-docking command bars with their Flyout View wrappers.",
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
            "src": "assets/en/command-bar.png",
            "alt": "CommandBar horizontal and vertical command bars in action",
            "caption": "Official CommandBar and custom VerticalCommandBar"
          }
        ],
        "summary": "Standard Fluent horizontal action bar and its `FlyoutViewBase` wrapper (child `CommandButton` is an internal helper class).",
        "api": {
          "importPath": "from fluentkit import CommandBar, CommandBarView, Action, FluentIcon",
          "methods": "`addAction(action)`, `addHiddenAction(action)`, `addSeparator()`, `setToolButtonStyle(...)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import CommandBar, Action, FluentIcon\n\nbar = CommandBar()\nbar.addAction(Action(FluentIcon.ADD, \"New\"))\nbar.addAction(Action(FluentIcon.SAVE, \"Save\"))"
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
            "src": "assets/en/widgets/command-bar/VerticalCommandBar.png",
            "alt": "VerticalCommandBar / ResponsiveCommandBar / MovableCommandBar screenshot",
            "caption": "VerticalCommandBar / ResponsiveCommandBar / MovableCommandBar"
          }
        ],
        "summary": "`VerticalCommandBar` is suited to side action columns; `ResponsiveCommandBar` automatically collects overflowing actions into a \"More\" menu when space is tight; `MovableCommandBar` can be dragged to dock against any of the four edges of its parent container (used with the `DockPosition` enum).",
        "api": {
          "importPath": "from fluentkit import VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, DockPosition, Action, FluentIcon",
          "methods": "`setResponsive(bool)`, `isResponsive()`, `setDockPosition(DockPosition)`, `dockPosition()`"
        },
        "notes": [
          "Source note: the `CommandBar` base class spacing method keeps the historical spelling `setSpaing()`; the View wrapper classes use the standard name `setSpacing()`."
        ],
        "codeKind": "snippet",
        "code": "from fluentkit import MovableCommandBar, DockPosition, Action, FluentIcon\n\ncmd = MovableCommandBar()\ncmd.setResponsive(True)\ncmd.setDockPosition(DockPosition.TOP)\ncmd.addAction(Action(FluentIcon.ADD, \"New\"))\ncmd.addAction(Action(FluentIcon.EDIT, \"Edit\"))\ncmd.addAction(Action(FluentIcon.DELETE, \"Delete\"))"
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
        "extraDep": "Not a top-level export",
        "images": [
          {
            "src": "assets/en/widgets/command-bar/VerticalCommandBarView.png",
            "alt": "VerticalCommandBarView / ResponsiveCommandBarView / MovableCommandBarView screenshot",
            "caption": "VerticalCommandBarView / ResponsiveCommandBarView / MovableCommandBarView"
          }
        ],
        "summary": "Command bar view wrappers derived from `FlyoutViewBase`, not auto-exported from top-level `fluentkit`. They can be mounted directly in a layout or passed to `Flyout.make(view, target=btn, parent=window)`.",
        "api": {
          "importPath": "from fluentkit.components.widgets.command_bar_views import VerticalCommandBarView, ResponsiveCommandBarView, MovableCommandBarView",
          "methods": "`setButtonTight(bool)`, `setSpacing(int)`, `resizeToSuitableWidth()` / `resizeToSuitableHeight()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout\nfrom fluentkit import Action, FluentIcon, DockPosition\nfrom fluentkit.components.widgets.command_bar_views import (\n    VerticalCommandBarView, ResponsiveCommandBarView, MovableCommandBarView\n)\n\napp = QApplication(sys.argv)\nwin = QWidget()\nlayout = QHBoxLayout(win)\n\nv_view = VerticalCommandBarView()\nv_view.addAction(Action(FluentIcon.ADD, \"Add\"))\nlayout.addWidget(v_view)\n\nr_view = ResponsiveCommandBarView()\nr_view.setResponsive(True)\nr_view.addAction(Action(FluentIcon.COPY, \"Copy\"))\nlayout.addWidget(r_view)\n\nm_view = MovableCommandBarView()\nm_view.setDockPosition(DockPosition.TOP)\nm_view.addAction(Action(FluentIcon.MOVE, \"Move\"))\nlayout.addWidget(m_view)\n\nwin.resize(520, 140)\nwin.show()\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "tool-panel",
    "title": "Tool Panels",
    "category": "Window & Navigation",
    "topGroup": "custom",
    "module": "fluentkit.components.widgets.{tool_panel, tool_panel_views}",
    "importHint": "from fluentkit import VerticalToolPanel",
    "origin": "custom",
    "lead": "Compact tool panels for drawing, annotation, CAD, and image-editing software, supporting data-dictionary-driven setup, sub-tool popups, and mutually exclusive selection.",
    "widgets": [
      {
        "id": "VerticalToolPanel",
        "name": "VerticalToolPanel",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/tool-panel/VerticalToolPanel.png",
            "alt": "VerticalToolPanel screenshot",
            "caption": "VerticalToolPanel"
          }
        ],
        "summary": "Built on `ToolPanel` and `ToolPanelButton` (supporting `subOptionChanged` sub-tool switching), suited to mutually exclusive tools such as brush, rectangle, distance measurement, and zoom.",
        "api": {
          "importPath": "from fluentkit import VerticalToolPanel, DrawIcon",
          "signature": "VerticalToolPanel(parent=None)",
          "methods": "`addTool(data: dict)`, `addTools(list)`, `setTools(list)`, `currentTool()`, `setCurrentTool(btn)`, `clearTools()`",
          "signals": "`toolClicked(ToolPanelButton)`, `toolChanged(ToolPanelButton)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import VerticalToolPanel, DrawIcon\n\npanel = VerticalToolPanel()\npanel.addTools([\n    {\"icon\": DrawIcon.CURSOR, \"text\": \"Select\", \"id\": \"select\"},\n    {\"icon\": DrawIcon.LINE, \"text\": \"Line\", \"id\": \"line\"},\n    {\"icon\": DrawIcon.RECTANGLE, \"text\": \"Rectangle\", \"id\": \"rect\"},\n])\npanel.toolChanged.connect(lambda btn: print(\"active tool:\", btn.toolData()))"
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
        "extraDep": "Not a top-level export",
        "images": [
          {
            "src": "assets/en/widgets/tool-panel/VerticalToolPanelView.png",
            "alt": "VerticalToolPanelView / HorizontalToolPanelView / Scrollable / Responsive screenshot",
            "caption": "VerticalToolPanelView / HorizontalToolPanelView / Scrollable / Responsive"
          }
        ],
        "summary": "Designed respectively for vertical/horizontal Flyout mounting, fixed-viewport scrolling (`ScrollableToolPanelView`), and automatic scrolling when space is tight (`ResponsiveToolPanelView`).",
        "api": {
          "importPath": "from fluentkit.components.widgets.tool_panel_views import VerticalToolPanelView, HorizontalToolPanelView, ScrollableToolPanelView, ResponsiveToolPanelView"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QApplication, QWidget, QHBoxLayout\nfrom fluentkit import DrawIcon\nfrom fluentkit.components.widgets.tool_panel_views import (\n    VerticalToolPanelView, HorizontalToolPanelView,\n    ScrollableToolPanelView, ResponsiveToolPanelView\n)\n\ntools = [\n    {\"icon\": DrawIcon.CURSOR, \"text\": \"Select\", \"id\": \"select\"},\n    {\"icon\": DrawIcon.LINE, \"text\": \"Line\", \"id\": \"line\"},\n]\n\napp = QApplication(sys.argv)\nwin = QWidget()\nlay = QHBoxLayout(win)\nfor v in [\n    VerticalToolPanelView(),\n    HorizontalToolPanelView(),\n    ScrollableToolPanelView(Qt.Vertical),\n    ResponsiveToolPanelView(Qt.Horizontal),\n]:\n    v.addTools(tools)\n    lay.addWidget(v)\nwin.show()\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "color-pickers",
    "title": "Extended Color Pickers",
    "category": "Date & Dialogs",
    "topGroup": "custom",
    "module": "fluentkit.components.dialog_box.{circle_color_picker, color_palette, color_picker_button, screen_color_picker}",
    "importHint": "from fluentkit import CircleColorPicker, ScreenColorPicker, ColorPalette, DropDownColorPalette, ColorButton",
    "origin": "custom",
    "lead": "Adds circular preset swatches, a global screen color picker, dropdown palettes, and four integrated color buttons on top of the official `ColorDialog`.",
    "widgets": [
      {
        "id": "CircleColorPicker",
        "name": "CircleColorPicker",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/color-pickers/CircleColorPicker.png",
            "alt": "CircleColorPicker screenshot",
            "caption": "CircleColorPicker"
          }
        ],
        "summary": "A horizontal row of circular preset color swatches with right-click removal, adding custom colors, and live selection feedback.",
        "api": {
          "importPath": "from fluentkit import CircleColorPicker",
          "signature": "CircleColorPicker(colors=None, parent=None)",
          "methods": "`setColors(list)`, `setColor(color)`, `color()`, `addColor(color)`, `removeColor(color)`",
          "signals": "`colorChanged(QColor)`, `addColorClicked()`, `colorRemoved(QColor)`, `colorAdded(QColor)`, `colorsChanged(list)`"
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
            "src": "assets/en/widgets/color-pickers/ScreenColorPicker.png",
            "alt": "ScreenColorPicker screenshot",
            "caption": "ScreenColorPicker"
          }
        ],
        "summary": "Includes a color preview, HEX input, and an eyedropper trigger button; call `startPicking()` or click the button to start fullscreen pixel sampling (supports wheel zoom and `Esc` to cancel).",
        "api": {
          "importPath": "from fluentkit import ScreenColorPicker",
          "signature": "ScreenColorPicker(color=Qt.white, parent=None)",
          "methods": "`startPicking()`, `setColor(color)`",
          "signals": "`colorChanged(QColor)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ScreenColorPicker\n\neyedropper = ScreenColorPicker()\neyedropper.colorChanged.connect(lambda c: print(\"picked:\", c.name()))\n# Call eyedropper.startPicking() to enter fullscreen color-picking mode"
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
            "src": "assets/en/widgets/color-pickers/ColorButton.png",
            "alt": "ColorButton / ColorPalette / DropDownColorPalette screenshot",
            "caption": "ColorButton / ColorPalette / DropDownColorPalette"
          }
        ],
        "summary": "`ColorPalette` is a floating grid of theme and standard colors; `DropDownColorPalette` wraps it as a dropdown button; `ColorButton` integrates every entry point, with single-mode variants `ColorDialogButton`, `CircleColorButton`, and `ScreenColorButton`.",
        "api": {
          "importPath": "from fluentkit import ColorPalette, DropDownColorPalette, ColorButton, ColorDialogButton, CircleColorButton, ScreenColorButton",
          "signature": "ColorButton(color, title, parent=None, icon=None, showPreview=True, customColors=None)",
          "signals": "`colorChanged(QColor)` / `colorSelected(QColor)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtGui import QColor\nfrom fluentkit import ColorButton, DropDownColorPalette, FluentIcon\n\nbtn = ColorButton(QColor(\"#009faa\"), \"Stroke color\")\nbtn.colorChanged.connect(lambda c: print(c.name()))\ndd_palette = DropDownColorPalette(FluentIcon.PALETTE)"
      },
      {
        "id": "CustomDropDownColorPalette",
        "name": "CustomDropDownColorPalette",
        "origin": "custom",
        "summary": "Custom dropdown color palette. Can be imported directly via `from fluentkit import CustomDropDownColorPalette` (included in the Liber Gallery interactive preview and regression tests).",
        "api": {
          "importPath": "from fluentkit import CustomDropDownColorPalette",
          "signature": "CustomDropDownColorPalette(icon=FIF.PALETTE, parent=None, color='#009faa', paletteColors=None, customColors=None, enableAlpha=False)",
          "methods": "`setColor`, `setPaletteColors`, `setCustomColors`, `addCustomColor`",
          "signals": "`colorChanged`, `customColorsUpdated`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomDropDownColorPalette example",
        "code": "from fluentkit import CustomDropDownColorPalette\n\nwidget = CustomDropDownColorPalette()",
        "images": [
          {
            "src": "assets/en/widgets/color-pickers/CustomDropDownColorPalette.png",
            "alt": "CustomDropDownColorPalette screenshot",
            "caption": "CustomDropDownColorPalette"
          }
        ]
      },
      {
        "id": "CustomDropDownColorPicker",
        "name": "CustomDropDownColorPicker",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/color-pickers/CustomDropDownColorPicker.png",
            "alt": "CustomDropDownColorPicker screenshot",
            "caption": "CustomDropDownColorPicker"
          }
        ],
        "summary": "Custom dropdown color picker. Can be imported directly via `from fluentkit import CustomDropDownColorPicker` (included in the Liber Gallery interactive preview and regression tests).",
        "api": {
          "importPath": "from fluentkit import CustomDropDownColorPicker",
          "signature": "CustomDropDownColorPicker(color='#009faa', title='', parent=None, icon=None, showPreview=True, customColors=None, enableAlpha=True)",
          "methods": "`setColor`, `setEnableAlpha`, `setCustomColors`, `addCustomColor`",
          "signals": "`customColorsUpdated`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomDropDownColorPicker example",
        "code": "from fluentkit import CustomDropDownColorPicker\n\nwidget = CustomDropDownColorPicker()"
      },
      {
        "id": "HorizontalCircleColorPicker",
        "name": "HorizontalCircleColorPicker",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/color-pickers/HorizontalCircleColorPicker.png",
            "alt": "HorizontalCircleColorPicker screenshot",
            "caption": "HorizontalCircleColorPicker"
          }
        ],
        "summary": "Horizontal circular color picker. Can be imported directly via `from fluentkit import HorizontalCircleColorPicker` (included in the Liber Gallery interactive preview and regression tests).",
        "api": {
          "importPath": "from fluentkit import HorizontalCircleColorPicker",
          "signature": "HorizontalCircleColorPicker(colors=None, parent=None, spacing=10, showAddButton=True)",
          "methods": "`setSpacing`, `setColors`, `addColor`, `removeColor`",
          "signals": "`colorChanged`, `addColorClicked`, `colorRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "HorizontalCircleColorPicker example",
        "code": "from fluentkit import HorizontalCircleColorPicker\n\nwidget = HorizontalCircleColorPicker()"
      },
      {
        "id": "VerticalCircleColorPicker",
        "name": "VerticalCircleColorPicker",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/color-pickers/VerticalCircleColorPicker.png",
            "alt": "VerticalCircleColorPicker screenshot",
            "caption": "VerticalCircleColorPicker"
          }
        ],
        "summary": "Vertical circular color picker. Can be imported directly via `from fluentkit import VerticalCircleColorPicker` (included in the Liber Gallery interactive preview and regression tests).",
        "api": {
          "importPath": "from fluentkit import VerticalCircleColorPicker",
          "signature": "VerticalCircleColorPicker(colors=None, parent=None, spacing=10, showAddButton=True)",
          "methods": "`setSpacing`, `setColors`, `addColor`, `removeColor`",
          "signals": "`colorChanged`, `addColorClicked`, `colorRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "VerticalCircleColorPicker example",
        "code": "from fluentkit import VerticalCircleColorPicker\n\nwidget = VerticalCircleColorPicker()"
      },
      {
        "id": "FlowCircleColorPicker",
        "name": "FlowCircleColorPicker",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/color-pickers/FlowCircleColorPicker.png",
            "alt": "FlowCircleColorPicker screenshot",
            "caption": "FlowCircleColorPicker"
          }
        ],
        "summary": "Flow-layout circular color picker. Can be imported directly via `from fluentkit import FlowCircleColorPicker` (included in the Liber Gallery interactive preview and regression tests).",
        "api": {
          "importPath": "from fluentkit import FlowCircleColorPicker",
          "signature": "FlowCircleColorPicker(colors=None, parent=None, horizontalSpacing=10, verticalSpacing=10, showAddButton=True)",
          "methods": "`setHorizontalSpacing`, `setVerticalSpacing`, `setColors`, `addColor`",
          "signals": "`colorChanged`, `addColorClicked`, `colorRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "FlowCircleColorPicker example",
        "code": "from fluentkit import FlowCircleColorPicker\n\nwidget = FlowCircleColorPicker()"
      }
    ]
  },
  {
    "id": "vispy",
    "title": "Vispy 2D/3D and Interactive Drawing",
    "category": "Charts & Drawing",
    "topGroup": "custom",
    "module": "fluentkit.components.vispy",
    "importHint": "from fluentkit import VispyWidget2D, VispyWidget3D, DrawingView, InteractiveDrawingWidget\nfrom fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench",
    "origin": "custom",
    "extraDep": "Requires [full] installation",
    "lead": "Vispy-based GPU-accelerated 2D/3D visualization and interactive primitive-editing framework, with a native Fluent-style `DrawingViewWorkbench` 2D drawing workbench (supporting the functional-zone tool `Z`, drawing from scratch on a blank canvas, automatic station creation and constraint validation for paths, forward/reverse/bidirectional path directions, live camera sync, and SVG export). Note that the basic add methods do not accept a string ID as the first argument; they generate and return a `visual_id` / `primitive_id` automatically.",
    "widgets": [
      {
        "id": "VispyWidget2D",
        "name": "VispyWidget2D",
        "origin": "custom",
        "extraDep": "Requires [full]",
        "images": [
          {
            "src": "assets/en/widgets/vispy/VispyWidget2D.png",
            "alt": "VispyWidget2D screenshot",
            "caption": "VispyWidget2D"
          }
        ],
        "summary": "Wraps a 2D grid, zoom/pan camera, and common primitive management interfaces.",
        "api": {
          "importPath": "from fluentkit import VispyWidget2D, VISPY_AVAILABLE",
          "signature": "VispyWidget2D(parent=None)",
          "methods": "`set_theme(is_dark: bool)`, `add_line(pos, color=\"white\", width=1.0) -> str`, `add_markers(pos, colors=\"white\", sizes=5.0, symbol=\"o\") -> str`, `add_rectangle`, `add_ellipse`, `add_polygon`, `add_image`, `add_text`, `remove_visual(id)`, `update_visual(id, ...)`, `clear_all()`, `auto_range()`",
          "signals": "`visualAdded(str)`, `visualRemoved(str)`"
        },
        "codeKind": "snippet",
        "code": "import numpy as np\nfrom fluentkit import VispyWidget2D, VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    w2d = VispyWidget2D()\n    x = np.linspace(0, 10, 200)\n    line_id = w2d.add_line(np.column_stack([x, np.sin(x)]), color=(0.0, 0.62, 0.67, 1.0))\n    w2d.auto_range()"
      },
      {
        "id": "VispyWidget3D",
        "name": "VispyWidget3D",
        "origin": "custom",
        "extraDep": "Requires [full]",
        "images": [
          {
            "src": "assets/en/widgets/vispy/VispyWidget3D.png",
            "alt": "VispyWidget3D screenshot",
            "caption": "VispyWidget3D"
          }
        ],
        "summary": "Wraps a 3D camera (default `turntable`) with point cloud, mesh, surface, and volume rendering capabilities. Note the parameter name is `sizes` (plural).",
        "api": {
          "importPath": "from fluentkit import VispyWidget3D",
          "signature": "VispyWidget3D(parent=None, camera_mode: str=\"turntable\")",
          "methods": "`add_points(xyz, colors=\"white\", sizes=5.0, symbol=\"disc\") -> str`, `add_line3d`, `add_mesh`, `add_surface`, `add_volume`, `add_axes`, `add_gridlines`, `add_text3d`, `set_view`, `auto_range()`",
          "signals": "`visualAdded(str)`, `visualRemoved(str)`"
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
        "extraDep": "Requires [full]",
        "images": [
          {
            "src": "assets/en/widgets/vispy/InteractiveDrawingWidget.png",
            "alt": "DrawingView / InteractiveDrawingWidget screenshot",
            "caption": "DrawingView / InteractiveDrawingWidget"
          }
        ],
        "summary": "`InteractiveDrawingWidget` is the full interactive canvas (layers, selection, coordinate conversion, geometric primitive editing, station/path and direction management, snapshot save/load, and a floating coordinate label toggle); `DrawingView` wraps it with a tool panel and property panel (selection mode is active by default; pass `legacy_defaults=True` to restore the legacy default pan mode). The underlying `canvas` listens to `camera.transform.changed` and emits `cameraChanged()` to drive immediate overlay synchronization.",
        "api": {
          "importPath": "from fluentkit import DrawingView, InteractiveDrawingWidget, InteractionMode, LayerManager\nfrom fluentkit.components.vispy.drawing import PATH_DIRECTIONS, PATH_DIRECTION_LABELS, add_path_with_auto_stations, get_path_direction, set_path_direction",
          "signature": "DrawingView(parent=None, scale_factor=0.05, grid_size=5000.0, grid_spacing=1.0, legacy_defaults=False) / InteractiveDrawingWidget(parent=None, scale_factor=1.0, origin_offset=(0.0, 0.0), grid_size=100.0, grid_spacing=10.0, show_coord_label=True)",
          "methods": "`addLine(points, style=None)`, `addBezierCurve(control_points, degree=2, style=None)`, `addArc(center, radius, start_angle, end_angle, style=None)`, `addCircle(center, radius, style=None)`, `addRectangle(pos, size, style=None)`, `addPolygon(vertices, style=None)`, `addMarkers(positions, sizes=None, symbol=\"o\", style=None)`, `addImage(data, ...)`, `addStation(x, y, name=\"\", ...)`, `addPath(start_station_id, end_station_id, direction=\"forward\", ...)`, `setPathDirection(path_id, direction)`, `getPathDirection(path_id)`, `setCoordLabelVisible(visible)`, `isCoordLabelVisible()`, `createRectangleWithSize(pos, width_text, height_text, ...)`, `saveDocumentSnapshot()`, `loadDocumentSnapshot(snapshot)`, `setBasemapCalibration(calibration)`, `setSnapEnabled(enabled)`, `setOrthoEnabled(enabled)`, `removePrimitive(primitive_id)`, `updatePrimitive(primitive_id, **kwargs)`, `clearAll()`, `shutdown()`",
          "signals": "`primitiveAdded(str)`, `primitiveRemoved(str)`, `selectionChanged(list)`, `interactionModeChanged(InteractionMode)`, `primitiveMoved(list, float, float)`, `changeSetCommitted(object)`, `constraintConflict(object)`, `deleteBlocked(object)` (the underlying `canvas` also emits `mouseMoved` and `cameraChanged`)"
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
        "extraDep": "Not a top-level export / Requires [full]",
        "images": [
          {
            "src": "assets/en/widgets/vispy/DrawingViewWorkbench.png",
            "alt": "DrawingViewWorkbench screenshot",
            "caption": "DrawingViewWorkbench"
          }
        ],
        "summary": "A native Fluent 2D drawing workbench built on `InteractiveDrawingWidget` and a passive `QPainter` overlay (Gallery route: `vispy-2d-3d-drawing/drawing-view-workbench`). Loads the No. 1 warehouse sample scene by default with `zone_a` selected; the left toolbar contains Select (`V`), Pan (`H`), Functional Zone (`Z`), Station (`S`), Path (`A`), Rectangle (`R`), Polygon (`G`), Polyline (`L`), Ellipse (`O`), Curve (`B`), and Point (`P`), with a `↓ More tools` scroll hint when the viewport is short.",
        "notes": [
          "Functional zone tool (`Z`): the context bar above the canvas switches between rectangle/polygon shapes and 5 presets (`zone` functional area / `staging` staging area / `slot` storage slot / `review` review area / `charge` charging area), writes into the `zones` layer with auto-incrementing semantic names, colors, and `userData={\"role\": \"zone\", \"zoneType\": ...}`, and supports single-step undo; rectangle mode supports exact width/height creation.",
          "Path tool (`A`): clicking an existing station snaps automatically; clicking empty space or using fixed-length/fixed-angle input creates stations automatically (e.g. `S1`/`S2`) and commits them together with paths and relations as a single atomic transaction (one Ctrl+Z cleans up together, `Esc` cancels mid-way with zero residue, and locked or hidden `stations`/`paths` are protected). When fixed length + fixed angle conflicts with an existing station, a two-option `STATION_LENGTH_CONFLICT` is raised and nothing is committed until resolved; fixed length alone truncates along the click direction, and fixed angle alone projects onto the ray.",
          "Object renaming and path direction: the \"Name\" field in the property panel supports renaming; selecting a single path shows a \"Direction\" dropdown (forward `forward` / reverse `reverse` / bidirectional `bidirectional`) that keeps the object list suffix, overlay arrows (reverse points to the start, bidirectional shows two arrows), and SVG export (`marker-start` / `marker-end`) in sync, with single-step undo and automatic disabling for locked layers.",
          "Camera sync and overlap prevention: listening to Vispy `camera.transform.changed` -> `cameraChanged` immediately syncs the overlay, dot-grid cache, zoom percentage, and bottom X/Y readout (idle hover skips full overlay repaints); the old floating canvas `coordLabel` is hidden by default (`show_coord_label=False`), and the hint bar avoids the bottom-right zoom bar."
        ],
        "api": {
          "importPath": "from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench",
          "signature": "DrawingViewWorkbench(parent=None, *, blank=False)",
          "methods": "`set_tool(tool)`, `current_tool()`, `set_zone_shape(shape)`, `set_zone_preset(preset_key)`, `new_blank_scene()`, `is_blank_scene()`, `load_demo_basemap_only()`, `reset_demo_scene()`, `select_layer(layer_id)`, `toggle_layer_visible(layer_id)`, `toggle_layer_locked(layer_id)`, `delete_selected(cascade=False)`, `clear_selection()`, `fit_view()`, `export_svg_string()`, `export_svg_to_file(path)`, `undo()`, `redo()`, `refresh_ui()`, `show_toast(message)`, `shutdown()`",
          "signals": "No custom signals (the internal `drawingWidget` emits `primitiveAdded` / `primitiveRemoved` / `selectionChanged` / `interactionModeChanged` / `primitiveMoved` / `changeSetCommitted` / `constraintConflict` / `deleteBlocked`; the underlying `canvas` emits `mouseMoved` / `cameraChanged`)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench\nfrom fluentkit import VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    wb = DrawingViewWorkbench()  # Loads the No. 1 warehouse sample scene by default\n    wb.set_tool(\"zone\")\n    wb.set_zone_shape(\"rect\")       # \"rect\" | \"polygon\"\n    wb.set_zone_preset(\"staging\")   # \"zone\" | \"staging\" | \"slot\" | \"review\" | \"charge\"\n    svg_text = wb.export_svg_string()\n    print(\"SVG length:\", len(svg_text))"
      },
      {
        "id": "DrawingViewWorkbenchBlank",
        "name": "DrawingViewWorkbench (Blank Canvas)",
        "aliases": [
          "空白画布",
          "从零绘制",
          "DrawingView 空白画布"
        ],
        "origin": "custom",
        "extraDep": "Not a top-level export / Requires [full]",
        "images": [
          {
            "src": "assets/en/widgets/vispy/DrawingViewWorkbenchBlank.png",
            "alt": "DrawingViewWorkbench (Blank Canvas) screenshot",
            "caption": "DrawingViewWorkbench (Blank Canvas)"
          }
        ],
        "summary": "Launched with `blank=True` (or by clicking the \"Blank\" button in the top bar / calling `new_blank_scene()`), it clears all sample objects, relations, basemap calibration, and undo history while keeping the four semantic layers `stations`, `paths`, `zones`, and `basemap`, with no sample basemap residue in the SVG or overlay; suited to drawing a warehouse or floor layout from scratch (Gallery route: `vispy-2d-3d-drawing/drawing-view-workbench-blank`).",
        "notes": [
          "Drawing from scratch: use the left-side `Z` (functional zone, supporting rectangle/polygon and 5 presets), `S` (station), `A` (path, with automatic station creation on empty space and atomic undo/constraint validation), and basic shape tools to create business objects directly.",
          "Loading the basemap on demand: click \"Sample basemap\" in the layer panel header or call `load_demo_basemap_only()` to load the warehouse basemap into the `basemap` layer only, without affecting existing zones/stations/paths; call `reset_demo_scene()` to restore the full sample scene."
        ],
        "api": {
          "importPath": "from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench",
          "signature": "DrawingViewWorkbench(parent=None, *, blank=True)",
          "methods": "`new_blank_scene()`, `is_blank_scene()`, `load_demo_basemap_only()`, `reset_demo_scene()`, `set_tool(tool)`, `set_zone_shape(shape)`, `set_zone_preset(preset_key)`, `export_svg_string()`, `undo()`, `redo()`, `fit_view()`, `shutdown()`",
          "signals": "No custom signals (the internal `drawingWidget` and `canvas` signals are the same as above)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench\nfrom fluentkit import VISPY_AVAILABLE\n\nif VISPY_AVAILABLE:\n    wb = DrawingViewWorkbench(blank=True)\n    assert wb.is_blank_scene()\n    wb.set_tool(\"zone\")\n    wb.set_zone_shape(\"polygon\")\n    wb.set_zone_preset(\"slot\")\n    # Load the reference basemap on demand without affecting drawn zones/stations/paths\n    wb.load_demo_basemap_only()"
      },
      {
        "id": "VispyCoreModels",
        "name": "Vispy Canvas, Layer Data Models, and Scene Metadata",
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
        "extraDep": "Requires [full]",
        "images": [
          {
            "src": "assets/en/widgets/vispy/VispyCoreModels.png",
            "alt": "Vispy Canvas, Layer Data Models, and Scene Metadata screenshot",
            "caption": "Vispy Canvas, Layer Data Models, and Scene Metadata"
          }
        ],
        "summary": "Low-level canvas wrappers, 3D asset read/transform models, layer statuses, camera snapshots, and visual entry data structures shared by `VispyWidget2D`/`VispyWidget3D`, `VispySceneView`, and `MeasureTool`.",
        "api": {
          "importPath": "from fluentkit import VispyCanvas2D, VispyCanvas3D, initialize_vispy, AssetFormat, AxisUp, ColorMode, ReadOptions, SceneError, LayerTransform, PointCloudData, SubMeshData, MeshData, ImagePlaneData, SceneAsset, LayerStatus, CameraState, SceneLayerInfo, MeasurementPoint, MeasurementSegment, VisualEntry, MarkersEntry, LineEntry, MeshEntry, ImagePlane3DEntry"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ReadOptions, ColorMode, LayerTransform, AssetFormat\n\nopts = ReadOptions(sample_step=2)\ntf = LayerTransform(position=(0.0, 0.0, 1.0))"
      },
      {
        "id": "DrawingWorkbenchAPI",
        "name": "DrawingView Data Models, Color Popover, and Extension Protocols",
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
        "extraDep": "Requires [full]",
        "images": [
          {
            "src": "assets/en/widgets/vispy/DrawingWorkbenchAPI.png",
            "alt": "DrawingView Data Models, Color Popover, and Extension Protocols screenshot",
            "caption": "DrawingView Data Models, Color Popover, and Extension Protocols"
          }
        ],
        "summary": "Complete document models, style/color helpers, path direction constants, engineering constraint/snap/basemap calibration extension protocols for `DrawingView` and `DrawingViewWorkbench`, plus the workbench's embedded color editing popover `ColorPopover`.",
        "api": {
          "importPath": "from fluentkit.components.vispy.drawing import DrawingDocument, EditorSession, EntityRecord, LayerRecord, RelationRecord, ChangeSet, EditOperation, HandleRef, ViewCache, BasemapCalibration, plan_basemap_replacement, PATH_DIRECTION_FORWARD, PATH_DIRECTION_REVERSE, validate_path_direction, parse_polar_endpoint, parse_length_input, parse_size_input, convert_length, format_length, apply_ortho_constraint, segment_intersection, UNIT_TO_METERS, DimensionAnnotation, EngineeringSnapProvider, EngineeringConstraintProvider, EngineeringRelationProvider, MapSnapProvider, MapConstraintProvider, MapRelationProvider, MapDocumentAdapter, ExtensionRegistry, ToolProvider, SnapProvider, ConstraintProvider, PropertyProvider, RelationProvider, DocumentAdapter, SnapCandidate, ValidationIssue, ConstraintResult, PropertyField, MIXED_VALUE, clone_primitive_snapshot, validate_primitive_data, summarize_selection_styles, style_to_visual_kwargs, rgba_float, rgba_u8, rgba_from_hex, rgba_to_hex, rgba_to_qcolor, qcolor_to_rgba, normalize_legacy_color\nfrom fluentkit.components.vispy.drawing.workbench import ColorPopover, sample_arc_points, sample_bezier_points",
          "signature": "ColorPopover(parent=None)",
          "methods": "`ColorPopover.openFor(...)`, `applyTheme(...)`, `accept()`, `cancel()`; `validate_path_direction(direction)`, `parse_polar_endpoint(...)`, `convert_length(...)`, `format_length(...)`",
          "signals": "`ColorPopover.previewChanged`, `committed`, `cancelled`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.vispy.drawing import (\n    PATH_DIRECTION_FORWARD,\n    PATH_DIRECTION_REVERSE,\n    validate_path_direction,\n    convert_length,\n)\n\nassert validate_path_direction(PATH_DIRECTION_FORWARD) == \"forward\"\nprint(\"120 cm in m:\", convert_length(120, \"cm\", \"m\"))"
      },
      {
        "id": "VispyM15Extensions",
        "name": "M15 Engineering 3D Extensions (StreamingSceneView / SurfacePicker / SceneProject / io_ext)",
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
        "extraDep": "Not a top-level export / Requires [full]",
        "images": [
          {
            "src": "assets/en/widgets/vispy/VispyM15Extensions.png",
            "alt": "M15 Engineering 3D Extensions (StreamingSceneView / SurfacePicker / SceneProject / io_ext) screenshot",
            "caption": "M15 Engineering 3D Extensions (StreamingSceneView / SurfacePicker / SceneProject / io_ext)"
          }
        ],
        "summary": "M15's three advanced engineering 3D submodules and extended I/O: (1) `streaming` (chunked point-cloud streaming, LOD, and GPU/memory budgets); (2) `surface_picker` (mesh ray picking, point-cloud screen picking, clipping planes, and box selection); (3) `scene_project` (scene project JSON save/load/relink); (4) `io_ext` (explicitly registered OBJ/XYZ/LAS readers and export). Overlay components (`AxisIndicator` / `ViewCube` / `ScaleBar` / `MeasureTool`) are covered in [Layer Panel / View Aids / Measure Tools](#/liber-drawing/scene-overlays-measure).",
        "notes": [
          "Gallery entries: `scene-viewer-page/pointcloud-streaming` (`M15StreamDemoWindow`), `scene-viewer-page/surface-picking` (`M15SurfacePickDemo`), `scene-viewer-page/scene-project` (`examples/vispy/m15_project_demo.py`).",
          "Offline examples: `python examples/vispy/m15_stream_demo.py`, `python examples/vispy/m15_surface_pick_demo.py`, `python examples/vispy/m15_project_demo.py`."
        ],
        "api": {
          "importPath": "from fluentkit.components.vispy.streaming import StreamingSceneView, PointCloudStreamController, RenderBudget, LodPolicy\nfrom fluentkit.components.vispy.surface_picker import SurfacePicker, PickMode, PickOptions, PickResult, ClipPlane\nfrom fluentkit.components.vispy.scene_project import SceneProject, save_scene_project, load_scene_project, apply_scene_project, capture_scene_project, relink_resource\nfrom fluentkit.components.vispy.io_ext import register_extended_readers, read_obj, read_xyz, read_las, export_asset, export_layer",
          "signature": "M15StreamDemoWindow(*, sample_points=200000) / M15SurfacePickDemo(parent=None)",
          "methods": "`register_extended_readers()`, `save_scene_project(...)`, `load_scene_project(...)`, `apply_scene_project(...)`, `capture_scene_project(...)`, `relink_resource(...)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.vispy.streaming import RenderBudget\nfrom fluentkit.components.vispy.io_ext import register_extended_readers, supported_extensions\n\nregister_extended_readers()\nbudget = RenderBudget()\nprint(\"supported:\", sorted(supported_extensions()))"
      }
    ]
  },
  {
    "id": "echarts",
    "title": "ECharts Charts",
    "category": "Charts & Drawing",
    "topGroup": "custom",
    "module": "fluentkit.components.charts",
    "importHint": "from fluentkit.components.charts import EChartsWidget, register_chart",
    "origin": "custom",
    "extraDep": "Not a top-level export / Requires QtWebEngine",
    "lead": "Wraps an ECharts container, a global chart manager, and 10+ chart preset categories on top of `FramelessWebEngineView`. On Windows, creating `EChartsWidget` requires a valid `QWidget` parent (the internals access `parent.window()`).",
    "widgets": [
      {
        "id": "EChartsWidget",
        "name": "EChartsWidget / EChartsWidgetStrict",
        "aliases": [
          "EChartsWidgetStrict"
        ],
        "origin": "custom",
        "extraDep": "Requires QtWebEngine",
        "images": [
          {
            "src": "assets/en/widgets/echarts/EChartsWidget.png",
            "alt": "EChartsWidget / EChartsWidgetStrict screenshot",
            "caption": "EChartsWidget / EChartsWidgetStrict"
          }
        ],
        "summary": "`EChartsWidget` includes a built-in context menu, click bridge, and incremental push; when stricter lifecycle control is needed, use `echarts_widget_strict.EChartsWidgetStrict`.",
        "api": {
          "importPath": "from fluentkit.components.charts import EChartsWidget",
          "signature": "EChartsWidget(parent=None)  # On Windows, a valid QWidget parent is required",
          "methods": "`setOption(option)`, `pushData(data)`, `contextMenuEvent(event)`",
          "signals": "`chartClicked(dict)`, `pageReloaded()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom fluentkit.components.charts import EChartsWidget\nfrom fluentkit.components.charts.presets import basic_line_chart\n\napp = QApplication(sys.argv)\nhost = QWidget()\nhost.resize(860, 520)\nlayout = QVBoxLayout(host)\n\nchart = EChartsWidget(host)\noption = basic_line_chart(\n    x_data=[\"Mon\", \"Tue\", \"Wed\", \"Thu\", \"Fri\"],\n    y_data=[120, 200, 150, 260, 190],\n    title=\"Traffic Trend\"\n)\nchart.setOption(option)\nchart.chartClicked.connect(lambda info: print(\"clicked:\", info))\nlayout.addWidget(chart)\n\nhost.show()\nsys.exit(app.exec())"
      },
      {
        "id": "ChartManager",
        "name": "ChartManager and the presets Library",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/echarts/ChartManager.png",
            "alt": "ChartManager and the presets Library screenshot",
            "caption": "ChartManager and the presets Library"
          }
        ],
        "summary": "Centrally manages configuration registration, hot updates, reloading, and unregistration for multiple `EChartsWidget` instances; the `presets` submodule provides line, bar, donut/pie, scatter, map, candlestick, radar, treemap, gauge, 3D, and `managed_*` presets.",
        "api": {
          "importPath": "from fluentkit.components.charts import ChartManager, get_chart_manager, register_chart, update_chart, reload_chart, reload_all_charts, get_chart_config, unregister_chart, get_registered_charts",
          "signals": "`ChartManager.chartReloaded()`, `dataUpdated(dict)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom fluentkit.components.charts import (\n    EChartsWidget, register_chart, update_chart,\n    reload_chart, get_chart_config, get_registered_charts, unregister_chart\n)\nfrom fluentkit.components.charts.presets import basic_bar_chart\n\napp = QApplication(sys.argv)\nhost = QWidget()\nlayout = QVBoxLayout(host)\nchart = EChartsWidget(host)\nlayout.addWidget(chart)\n\nopt = basic_bar_chart(x_data=[\"A\", \"B\", \"C\"], y_data=[10, 25, 18], title=\"Initial\")\nchart.setOption(opt)\nregister_chart(\"sales\", chart, opt)\nprint(\"registered:\", get_registered_charts())\n\nnew_opt = basic_bar_chart(x_data=[\"A\", \"B\", \"C\"], y_data=[14, 30, 22], title=\"Updated\")\nupdate_chart(\"sales\", new_opt)\nprint(\"saved title:\", get_chart_config(\"sales\").get(\"title\"))\nreload_chart(\"sales\")\nunregister_chart(\"sales\")"
      }
    ]
  },
  {
    "id": "chat-streaming",
    "title": "Streaming Chat (WebEngine)",
    "category": "Chat",
    "topGroup": "custom",
    "module": "fluentkit.components.chat_web",
    "importHint": "from fluentkit.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE",
    "origin": "custom",
    "extraDep": "Not a top-level export / Requires QtWebEngine",
    "lead": "An AI streaming chat component built on `QWebEngineView` + `marked` + `highlight.js` + `KaTeX`. Note that the first parameter of `setTheme(dark: bool, accent: str=None)` is a boolean, not the string \"dark\" / \"light\".",
    "callout": {
      "type": "info",
      "text": "Packaging tip: `setup.py` already includes the `chat_web/web/**` static assets in `package_data`. When building a wheel, use `python -m build --sdist --wheel` to avoid Windows long-path limits."
    },
    "widgets": [
      {
        "id": "StreamingChatView",
        "name": "StreamingChatView",
        "origin": "custom",
        "extraDep": "Requires QtWebEngine",
        "images": [
          {
            "src": "assets/en/widgets/chat-streaming/StreamingChatView.png",
            "alt": "StreamingChatView screenshot",
            "caption": "StreamingChatView"
          }
        ],
        "summary": "A high-quality chat view for streaming LLM responses that exports the `WEBENGINE_AVAILABLE` boolean flag so environments without WebEngine can gracefully fall back to `ChatConversationView`.",
        "difference": "Natively supports full Markdown, tables, LaTeX/KaTeX formulas, and multi-language syntax highlighting at the cost of a `QtWebEngine` dependency and higher memory usage.",
        "api": {
          "importPath": "from fluentkit.components.chat_web import StreamingChatView, ChatBridge, WEBENGINE_AVAILABLE",
          "signature": "StreamingChatView(parent=None)",
          "methods": "`setTheme(dark: bool, accent: str=None)`, `appendMessage(role, content_md, msg_id=None, show_actions=False) -> str`, `beginStream(role=\"assistant\", msg_id=None, show_actions=False) -> str`, `appendStream(msg_id, chunk)`, `endStream(msg_id)`, `removeMessage(msg_id)`, `clear()`, `scrollToBottom()`",
          "signals": "`copyRequested(str, str)`, `actionRequested(str, str)`, `pageReady()`, `scrollStateChanged(bool)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit import ChatConversationView, ChatRole\nfrom fluentkit.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE\n\napp = QApplication(sys.argv)\n\nif WEBENGINE_AVAILABLE:\n    chat = StreamingChatView()\n    chat.resize(760, 420)\n\n    def start_demo():\n        chat.setTheme(True, \"#1bc7d4\")  # dark: bool; never pass the string \"light\"\n        chat.appendMessage(\"user\", \"Explain PySide6 signals and slots\")\n        msg_id = chat.beginStream(\"assistant\")\n        chat.appendStream(msg_id, \"**Signals and slots** provide decoupled communication between objects:\\n\\n\")\n        chat.appendStream(msg_id, \"```python\\nbtn.clicked.connect(handler)\\n```\")\n        chat.endStream(msg_id)\n\n    chat.pageReady.connect(start_demo)\n    chat.copyRequested.connect(lambda mid, text: print(\"copied:\", len(text)))\n    chat.show()\nelse:\n    fallback = ChatConversationView()\n    fallback.addMessage(ChatRole.USER, \"Automatically fell back to the native Qt conversation view\")\n    fallback.show()\n\nsys.exit(app.exec())"
      }
    ]
  },
  {
    "id": "chat-native",
    "title": "Native Chat (Pure Qt)",
    "category": "Chat",
    "topGroup": "custom",
    "module": "fluentkit.components.widgets.chat",
    "importHint": "from fluentkit import ChatConversationView, ChatMessageWidget, ChatRole",
    "origin": "custom",
    "lead": "Pure Qt Fluent 2-style chat bubbles and conversation view with no WebEngine and no extra third-party dependencies, exported directly from top-level `fluentkit`.",
    "widgets": [
      {
        "id": "ChatConversationView",
        "name": "ChatConversationView",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/chat-native/ChatConversationView.png",
            "alt": "ChatConversationView screenshot",
            "caption": "ChatConversationView"
          }
        ],
        "summary": "A conversation container derived from `SmoothScrollArea` with built-in timestamp labels, auto-scroll to bottom, and message list management.",
        "difference": "Starts instantly with no `QtWebEngine`; suitable for log chats, ticket replies, or lightweight desktop clients.",
        "api": {
          "importPath": "from fluentkit import ChatConversationView, ChatRole",
          "signature": "ChatConversationView(parent=None)",
          "methods": "`addTimestamp(text)`, `addMessage(role, text_or_segments=\"\", avatar=None, show_actions=False)`, `messages()`, `clear()`",
          "signals": "`messageAdded(ChatMessageWidget)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ChatConversationView, ChatRole\n\ncv = ChatConversationView()\ncv.addTimestamp(\"Today 14:30\")\ncv.addMessage(ChatRole.USER, \"How do I switch to the dark theme and set the accent color?\")\n\n# Note: code blocks in text_or_segments must be (language, code) tuples, not dicts\ncv.addMessage(\n    ChatRole.ASSISTANT,\n    [\n        \"Just call setTheme and setThemeColor:\",\n        (\"python\", \"setTheme(Theme.DARK)\\nsetThemeColor('#009faa')\"),\n    ],\n    show_actions=True\n)"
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
            "src": "assets/en/widgets/chat-native/ChatMessageWidget.png",
            "alt": "ChatMessageWidget / CodeBlockWidget / ChatBubble screenshot",
            "caption": "ChatMessageWidget / CodeBlockWidget / ChatBubble"
          }
        ],
        "summary": "Single-message widget and built-in lightweight Python highlighting code block, paired with `ChatMessageActionBar` for copy, edit, and delete signals.",
        "api": {
          "importPath": "from fluentkit import ChatMessageWidget, CodeBlockWidget, ChatBubble, ChatMessageActionBar, ChatTimestampLabel",
          "signature": "ChatMessageWidget(role=ChatRole.USER, text_or_segments=\"\", avatar=None, show_actions=False, parent=None)",
          "methods": "`role()`, `segments()`, `plainText()`, `setSegments(list)`; `CodeBlockWidget.setCode(code)`, `copyCode()`",
          "signals": "`copyClicked()`, `editClicked()`, `deleteClicked()`; `CodeBlockWidget.copied(str)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import CodeBlockWidget\n\nblock = CodeBlockWidget(language=\"python\", code=\"print('hello fluent')\")\nblock.copied.connect(lambda code: print(\"copied chars:\", len(code)))",
        "notes": [
          "`CodeBlock` is a compatibility alias for `CodeBlockWidget` (the same class object)."
        ]
      }
    ]
  },
  {
    "id": "extra-icons",
    "title": "AntDesignIcon and DrawIcon",
    "category": "Common & Extended Icons",
    "topGroup": "custom",
    "module": "fluentkit.common.icon",
    "importHint": "from fluentkit import AntDesignIcon, DrawIcon",
    "origin": "custom",
    "lead": "Adds two theme-adaptive SVG icon enums alongside the official `FluentIcon`: `AntDesignIcon` with 600 common icons, and `DrawIcon` with 9 drawing-specific icons. For built-in icons, custom SVG, and icon recoloring, see the [Icon Guide](#/icon); for `IconWidget` usage, see [Labels and Icons](#/labels-icons).",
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
            "src": "assets/en/widgets/extra-icons/AntDesignIcon.png",
            "alt": "AntDesignIcon / DrawIcon screenshot",
            "caption": "AntDesignIcon / DrawIcon"
          }
        ],
        "summary": "Both inherit from `FluentIconBase` and can be passed directly to any button, menu, navigation item, and `IconWidget`, automatically switching SVG coloring with light/dark themes.",
        "api": {
          "importPath": "from fluentkit import AntDesignIcon, DrawIcon, FluentIcon, ToolButton",
          "methods": "`AntDesignIcon` has 600 members (named like `ZOOMIN` rather than `ZOOM_IN`, and with no `GITHUB` — use `FluentIcon.GITHUB` for the GitHub icon). `DrawIcon` has 9 members in total: `CIRCLE`, `CURSOR`, `CURVE`, `ELLIPSE`, `LINE`, `MOVE`, `POINT`, `POLYGON`, `RECTANGLE`."
        },
        "codeKind": "snippet",
        "code": "from fluentkit import AntDesignIcon, DrawIcon, FluentIcon, ToolButton\n\nzoom_btn = ToolButton(AntDesignIcon.ZOOMIN)\napi_btn = ToolButton(AntDesignIcon.API)\nline_btn = ToolButton(DrawIcon.LINE)\nrect_btn = ToolButton(DrawIcon.RECTANGLE)\ngh_btn = ToolButton(FluentIcon.GITHUB)"
      }
    ]
  },
  {
    "id": "data-workspace",
    "title": "Data Workspace and Business Workflows (M14 / M22 / M28)",
    "category": "Data Views, Tables & Forms",
    "topGroup": "custom",
    "module": "fluentkit.components.data_workspace / examples.app_workflows",
    "importHint": "from fluentkit.components.data_workspace import RemoteMultiSelector, AsyncFormWizard, FluentTreeGrid, FilterBuilder, RequestEpochGuard, AsyncPagedWindowCache",
    "origin": "custom",
    "extraDep": "Not a top-level export / Lazy-loaded",
    "lead": "Covers all 54 lazy exports of the standalone `fluentkit.components.data_workspace` subpackage (PEP 562, zero `QtWidgets` preloading, zero heavy dependencies) and the 4 runnable workflow examples in `examples.app_workflows` (10 exports in total: 4 Page/Window pairs, the `Deterministic100kPagedDataSource` mock source, and the `measure_100k_performance` benchmark function). Includes the **M28 remote searchable selectors and async form step wizard**, **M14 paginated/tree/frozen-column/filter/property inspector components**, and the **M22 100k-row batch editing and drag-import pipeline**. In the Gallery, M14/M28 launch on demand from `file-manager-page/paged-data-workspace`.",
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
        "summary": "M28 100k-scale remote searchable single/multi-select selector. Internally indexes selected options strictly by business ID with `OrderedDict[str, RemoteOption]` (identically named options never cross-select), supports preserving selections across pages and searches, a bounded LRU page cache (3 pages by default), `RequestEpochGuard` out-of-order protection, invalid-item explanations with one-click cleanup, bilingual switching (`zh_CN` / `en_US`), and full keyboard operation.",
        "notes": [
          "Keyboard controls: in the search box, `Down`/`Up` move the highlight, `Enter` submits or toggles selection, `PageDown`/`PageUp` turn pages, `Esc` clears the search, and `Backspace` (with an empty search in multi-select mode) removes the last item; the \"N more\" button opens the full selection popup (`Delete`/`Backspace`/`Enter`/`Space` to remove, `Esc` to close).",
          "Standalone example: `python -B examples/app_workflows/remote_selector_app.py`; Gallery entry: \"Launch Remote Search Selector Demo (M28)\" inside the Paged Data Workspace (M14)."
        ],
        "api": {
          "importPath": "from fluentkit.components.data_workspace import RemoteSearchSelector, RemoteSingleSelector, RemoteMultiSelector, RemoteOption, RemoteOptionPage, RemoteOptionSource, Deterministic100kRemoteOptionSource",
          "signature": "RemoteSearchSelector(source=None, *, mode=\"multi\", pageSize=50, maxCachedPages=3, debounceMs=0, language=\"zh_CN\", autoFetch=True, parent=None)",
          "methods": "`selectedIds()`, `validSelectedIds()`, `invalidSelectedIds()`, `selectedOptions()`, `setSelectedOptions()`, `selectOption()`, `toggleOption()`, `deselectById()`, `removeInvalidSelections()`, `clearSelection()`, `revalidateSelection()`, `setSearchText()`, `goToPage()`, `refresh()`, `openSelectedList()`, `setLanguage(\"zh_CN\"|\"en_US\")`, `cacheStats()`, `epochGuard()`, `cache()`, `dispose()`",
          "signals": "`selectionChanged(list)`, `selectedIdsChanged(list)`, `invalidSelectionChanged(list)`, `queryStateChanged(str)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit.components.data_workspace import (\n    Deterministic100kRemoteOptionSource,\n    RemoteMultiSelector,\n)\n\napp = QApplication(sys.argv)\nsource = Deterministic100kRemoteOptionSource(totalCount=100_000)\nselector = RemoteMultiSelector(source=source, pageSize=50, maxCachedPages=3, language=\"zh_CN\")\nselector.selectedIdsChanged.connect(lambda ids: print(\"Selected IDs:\", ids))\nselector.resize(520, 480)\nselector.show()\nsys.exit(app.exec())",
        "images": [
          {
            "src": "assets/en/widgets/data-workspace/RemoteSearchSelector.png",
            "alt": "RemoteSearchSelector / RemoteSingleSelector / RemoteMultiSelector screenshot",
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
        "summary": "M28 async form step wizard integrating `StepProgressBar`, `FluentForm`, `StateView`, `ProgressPushButton`, and an adaptive `FlowLayout` action bar. Supports two-stage sync + async validation, sequential re-validation of incomplete steps before submit (previous approvals are invalidated after editing fields or restoring a draft), `RequestEpochGuard` stale-response dropping, draft snapshot export/restore, cancel and re-entry, and idempotent submission with failure retry via `SubmissionLock`.",
        "notes": [
          "Keyboard controls: `Alt+Right` / `Ctrl+Enter` / `Ctrl+Return` validates and advances, or submits on the last step; `Alt+Left` goes back and preserves the draft; `Esc` cancels an ongoing async validation/submission or focuses the first interactive control in the current step; `Tab`/`Shift+Tab` traverses controls in order.",
          "Standalone example: `python -B examples/app_workflows/async_form_wizard_app.py`; Gallery entry: \"Launch Async Form Wizard Demo (M28)\" inside the Paged Data Workspace (M14)."
        ],
        "api": {
          "importPath": "from fluentkit.components.data_workspace import AsyncFormWizard, WizardStepSpec, WizardValidationResult, WizardDraftSnapshot",
          "signature": "AsyncFormWizard(steps=None, *, submitHandler=None, epochGuard=None, submissionLock=None, language=None, locale=None, showInfoBars=True, parent=None)",
          "methods": "`setSteps()`, `setSubmitHandler()`, `goNext()`, `goBack()`, `submit()`, `cancelActiveOperation()`, `focusCurrentStep()`, `draftData()`, `setStepFieldValues()`, `exportDraftSnapshot()`, `restoreDraftSnapshot()`, `clearDraft()`, `idempotencyKey()`, `setIdempotencyKey()`, `state()`, `currentStepIndex()`, `stepCount()`, `isLastStep()`, `isOperationActive()`, `activeOperation()`, `completedSteps()`, `ignoredStaleCount()`, `blockedDuplicateCount()`, `submitAttemptCount()`, `epochGuard()`, `submissionLock()`, `setLanguage()`, `dispose()`",
          "signals": "`currentStepChanged(int)`, `stepValidationFailed(int, object)`, `operationCancelled(str)`, `submissionSucceeded(object)`, `submissionFailed(str)`, `draftRestored(object)`, `stateChanged(str)`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication\nfrom fluentkit.components.data_workspace import (\n    AsyncFormWizard,\n    WizardStepSpec,\n    WizardValidationResult,\n)\nfrom fluentkit.components.widgets.fluent_form import FormFieldSpec, FormFieldType\n\ndef check_name(values, token, on_done, on_error):\n    if str(values.get(\"serviceCode\") or \"\").strip() == \"taken-svc\":\n        on_done(WizardValidationResult(ok=False, fieldErrors={\"serviceCode\": \"Already taken\"}))\n    else:\n        on_done(WizardValidationResult(ok=True))\n\nsteps = [\n    WizardStepSpec(\n        key=\"basic\",\n        title=\"Basic Information\",\n        fields=(FormFieldSpec(\"serviceCode\", \"Service code\", FormFieldType.TEXT, required=True),),\n        asyncValidator=check_name,\n    ),\n    WizardStepSpec(key=\"review\", title=\"Review & Submit\"),\n]\n\napp = QApplication(sys.argv)\nwizard = AsyncFormWizard(steps=steps, language=\"zh_CN\")\nwizard.resize(760, 520)\nwizard.show()\nsys.exit(app.exec())",
        "images": [
          {
            "src": "assets/en/widgets/data-workspace/AsyncFormWizard.png",
            "alt": "AsyncFormWizard screenshot",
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
        "images": [
          {
            "src": "assets/en/widgets/data-workspace/FluentTreeGrid.png",
            "alt": "FluentTreeGrid / FrozenColumnTableView / LazyTreeGridModel / GroupedDataModel screenshot",
            "caption": "FluentTreeGrid / FrozenColumnTableView / LazyTreeGridModel / GroupedDataModel"
          }
        ],
        "summary": "M14 tree grid and frozen-column view (plus the M4 `FluentDataGrid` underlying models and typed delegates), supporting lazy loading of child nodes, grouped aggregation, synchronized scrolling for pinned left columns, and large-scale table rendering.",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import FluentTreeGrid, FrozenColumnTableView, LazyTreeGridModel, TreeGridNode, GroupedDataModel\nfrom fluentkit import FluentDataGridModel, FluentDataGridProxyModel, DataGridDelegateBase, DataGridTextDelegate, DataGridNumberDelegate, DataGridDateDelegate, DataGridStatusDelegate",
          "signature": "TreeGridNode(nodeId, data=..., hasChildren=False, children=...) / FluentTreeGrid(columns, roots=None, *, loader=None, showToolbar=True, parent=None) / FrozenColumnTableView(model=None, *, frozenColumnCount=1, parent=None)",
          "methods": "`FluentTreeGrid.expandNodeById(id)`, `collapseNodeById(id)`, `selectNodeById(id)`, `currentNodeId()`, `dispose()`; `FrozenColumnTableView.setFrozenColumnCount(n)`, `setModel(m)`",
          "signals": "`FluentTreeGrid`: `nodeExpanded`, `nodeCollapsed`, `nodeDoubleClicked`, `selectionChanged`; `FrozenColumnTableView`: `selectionChanged`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import FluentTreeGrid, TreeGridNode\n\nroots = [TreeGridNode(nodeId=\"root\", data={\"name\": \"Workspace\", \"size\": \"—\"}, children=[])]\ntree = FluentTreeGrid([(\"name\", \"Name\"), (\"size\", \"Size\")], roots=roots)"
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
        "images": [
          {
            "src": "assets/en/widgets/data-workspace/VirtualListView.png",
            "alt": "VirtualListView / PagedDataGridModel / PagedDataSourceController screenshot",
            "caption": "VirtualListView / PagedDataGridModel / PagedDataSourceController"
          }
        ],
        "summary": "M14 virtualized paginated list and async paged data source controller, supporting page-wise requests, objectified query parameters, a sort direction enum, and mock data source testing.",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import VirtualListView, VirtualListModel, PagedDataGridModel, PagedDataSource, PagedDataSourceController, MockPagedDataSource, DataSourceQuery, DataSourceResponse, SortDirection",
          "signature": "VirtualListView(totalCount, provider, *, pageSize=200, maxCachedPages=4, labelField=\"name\", idField=\"id\", formatter=None, showFooter=True, parent=None)",
          "methods": "`VirtualListView.scrollToRow(row)`, `selectRow(row)`, `currentItemId()`",
          "signals": "`currentItemChanged`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import VirtualListView\n\nview = VirtualListView(10000, lambda offset, limit: [{\"id\": i, \"label\": f\"Row {i}\"} for i in range(offset, offset + limit)])"
      },
      {
        "id": "FilterBuilder",
        "name": "FilterBuilder and Safe Filter AST",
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
        "images": [
          {
            "src": "assets/en/widgets/data-workspace/FilterBuilder.png",
            "alt": "FilterBuilder and Safe Filter AST screenshot",
            "caption": "FilterBuilder and Safe Filter AST"
          }
        ],
        "summary": "Visual composite filter builder and serializable safe filter AST, supporting field type validation, nested condition groups, two-way JSON/dict conversion, and local evaluation.",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import FilterBuilder, FilterCondition, FilterFieldSpec, FilterFieldType, FilterGroup, FilterOperator, default_file_filter_schema, evaluate_filter, filter_from_dict, filter_from_json, filter_to_dict, filter_to_json, validate_filter",
          "signature": "FilterBuilder(schema, ...)",
          "methods": "`addRow()`, `clearConditions()`, `setFilterGroup(group)`, `filterGroup()`, `toJson()`, `loadJson(text)`",
          "signals": "`filterChanged`, `validationError`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import FilterBuilder, default_file_filter_schema\n\nfb = FilterBuilder(default_file_filter_schema())\nfb.filterChanged.connect(lambda g: print(fb.toJson()))"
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
        "images": [
          {
            "src": "assets/en/widgets/data-workspace/PropertyInspector.png",
            "alt": "PropertyInspector / DataFormBinder / DataEditHistory screenshot",
            "caption": "PropertyInspector / DataFormBinder / DataEditHistory"
          }
        ],
        "summary": "Property inspector and form data binding layer for single/multi-selected objects, supporting the mixed-value placeholder `MIXED_PLACEHOLDER`, M24 optimistic-lock safe undo (`peekUndo` / `commitUndo`), async validation, and unsaved-close policies.",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import PropertyInspector, DataFormBinder, DataEditHistory, DataEditEntry, HiddenFieldPolicy, SelectionSnapshot, DirtyCloseChoice, MutationRequest, MutationResult, AsyncValidationRequest, AsyncValidationResult, MIXED_PLACEHOLDER",
          "signature": "PropertyInspector(specs=None, ...)",
          "methods": "`setSpecs(specs)`, `inspectObjects(objs)`, `setPropertyValue(k, v)`, `pendingChanges()`, `mixedKeys()`, `dirtyKeys()`, `resetEdits()`",
          "signals": "`propertiesCommitted`, `valueChanged`, `selectionModeChanged`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import PropertyInspector, DataEditHistory\n\ninspector = PropertyInspector()\nhistory = DataEditHistory()"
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
        "images": [
          {
            "src": "assets/en/widgets/data-workspace/RequestEpochGuard.png",
            "alt": "RequestEpochGuard / RequestToken / SubmissionLock / AsyncPagedWindowCache screenshot",
            "caption": "RequestEpochGuard / RequestToken / SubmissionLock / AsyncPagedWindowCache"
          }
        ],
        "summary": "M22/M25 unified concurrency and cache guards (pure logic layer, zero `QtWidgets` dependency): assign epoch tokens to async queries/validations and drop out-of-order responses, prevent duplicate concurrent submissions, and provide a bounded paged LRU cache with token-scoped eviction and out-of-bounds trimming on shrink.",
        "api": {
          "importPath": "from fluentkit.components.data_workspace import RequestEpochGuard, RequestToken, SubmissionLock, AsyncPagedWindowCache",
          "signature": "RequestEpochGuard() / SubmissionLock() / AsyncPagedWindowCache(totalCount=0, *, pageSize=200, maxCachedPages=4, guard=None, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.data_workspace import RequestEpochGuard, SubmissionLock, AsyncPagedWindowCache\n\nguard = RequestEpochGuard()\nlock = SubmissionLock()\ncache = AsyncPagedWindowCache(totalCount=1000, pageSize=100, maxCachedPages=3, guard=guard)"
      },
      {
        "id": "AppWorkflows",
        "name": "M22 / M28 End-to-End Business Workflow Examples (examples.app_workflows)",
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
        "summary": "Aggregates **4** independently runnable end-to-end business workflow examples (`examples.app_workflows` has 10 exports: 4 Page/Window pairs, the `Deterministic100kPagedDataSource` mock source, and the `measure_100k_performance` benchmark function): 100k-row filtered paginated batch editing with conflict recovery (`filter_batch_edit_app.py`), drag-and-drop precheck import with failure retry pipeline (`drop_import_pipeline_app.py`), remote search selector comparison (`remote_selector_app.py`), and the async form step wizard (`async_form_wizard_app.py`).",
        "notes": [
          "Run commands: `python -B examples/app_workflows/filter_batch_edit_app.py`, `python -B examples/app_workflows/drop_import_pipeline_app.py`, `python -B examples/app_workflows/remote_selector_app.py`, `python -B examples/app_workflows/async_form_wizard_app.py`.",
          "The M22 examples complete adaptive layouts at 640×520 / 960×680, dynamic bilingual switching (without resetting editing state), and focus-trap-free validation.",
          "Standalone M14 paged data workspace example: `examples/data_workspace/m14_data_workspace_demo.py` (entry function `build_demo_window() -> QWidget`), corresponding to Gallery `file-manager-page/paged-data-workspace` (which also integrates the two M28 on-demand launch buttons)."
        ],
        "api": {
          "importPath": "from examples.app_workflows import FilterBatchEditPage, FilterBatchEditWindow, DropImportPipelinePage, DropImportPipelineWindow, Deterministic100kPagedDataSource, measure_100k_performance, RemoteSelectorDemoPage, RemoteSelectorDemoWindow, AsyncFormWizardDemoPage, AsyncFormWizardDemoWindow"
        },
        "codeKind": "snippet",
        "code": "from examples.app_workflows import FilterBatchEditWindow, DropImportPipelineWindow\n\n# Launch directly from the command line:\n# python -B examples/app_workflows/filter_batch_edit_app.py\n# python -B examples/app_workflows/drop_import_pipeline_app.py",
        "images": [
          {
            "src": "assets/en/widgets/data-workspace/AppWorkflows.png",
            "alt": "M22 / M28 End-to-End Business Workflow Examples (examples.app_workflows) screenshot",
            "caption": "M22 / M28 End-to-End Business Workflow Examples (examples.app_workflows)"
          }
        ]
      }
    ]
  },
  {
    "id": "workspace-tools",
    "title": "Workspace and Dock Shell (M5 / M14)",
    "category": "Layout & Cards",
    "topGroup": "custom",
    "module": "fluentkit.components.workspace",
    "importHint": "from fluentkit.components.workspace import DocumentTabView, WorkspaceManager, ResponsiveWorkspace, AutoHideDockManager, TaskCenter, LogConsole, NotificationCenter",
    "origin": "custom",
    "extraDep": "Not a top-level export",
    "lead": "Covers all 38 exports of the standalone `fluentkit.components.workspace` subpackage (multi-document tabs, workspace snapshots and presets, responsive three-pane shell, auto-hide docking, undo/redo, task/log/notification centers, and multi-screen recovery utilities), plus fills in the M5 `FluentDockHost` and the enums accompanying adaptive layout / list-details views.",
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
        "summary": "Multi-document tab container supporting dirty-state indicators, save/discard/cancel confirmation before closing, draft recovery, and view state save hooks.",
        "notes": [
          "Standalone M14 multi-document workspace example: `examples/workspace/m14_workspace_demo.py` (`WorkspaceDemoWindow(parent=None)`), corresponding to Gallery `fluent-dock-widget/multi-doc-workspace`."
        ],
        "api": {
          "importPath": "from fluentkit.components.workspace import DocumentTabView, DocumentRecord, CloseDecision, promptDirtyDocumentClose",
          "signature": "DocumentTabView(parent=None, *, emptyText=\"No open documents\", movable=True, scrollable=True, showAddButton=True, interactiveClosePrompt=False)",
          "methods": "`openDocument(...)`, `activateDocument(id)`, `saveDocument(id)`, `closeDocument(id)`, `closeAllDocuments()`, `setSaveHandler(fn)`, `setCloseConfirmHandler(fn)`, `setDraftHandlers(...)`",
          "signals": "`documentOpened`, `documentClosed`, `documentActivated`, `documentDirtyChanged`, `documentTitleChanged`, `documentOrderChanged`, `documentCloseRejected`, `documentAddRequested`, `draftSaved`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import DocumentTabView\n\ntabs = DocumentTabView()\ntabs.documentActivated.connect(lambda doc_id: print(\"active:\", doc_id))",
        "images": [
          {
            "src": "assets/en/widgets/workspace-tools/DocumentTabView.png",
            "alt": "DocumentTabView / DocumentRecord / CloseDecision screenshot",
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
        "images": [
          {
            "src": "assets/en/widgets/workspace-tools/WorkspaceManager.png",
            "alt": "WorkspaceManager / WorkspaceSnapshot / PresetStore screenshot",
            "caption": "WorkspaceManager / WorkspaceSnapshot / PresetStore"
          }
        ],
        "summary": "Snapshot persistence manager for workspace layout, document lists, and data view anchors, with built-in schema version validation, a preset store, and safe multi-screen coordinate restoration.",
        "api": {
          "importPath": "from fluentkit.components.workspace import WORKSPACE_SCHEMA_VERSION, WorkspaceManager, WorkspaceSnapshot, DocumentSnapshot, DataViewSnapshot, ScreenReference, PresetStore, RestoreReport, SnapshotValidationError, UnsupportedSchemaError, resolveDataViewAnchor",
          "signature": "WorkspaceManager(dockHost, *, documentTabs=None, commandManager=None, undoManager=None, autoHideManager=None, responsiveWorkspace=None, presetStore=None, window=None, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentDockHost\nfrom fluentkit.components.workspace import DocumentTabView, WorkspaceManager, WORKSPACE_SCHEMA_VERSION\n\nhost = FluentDockHost()\ntabs = DocumentTabView()\nmgr = WorkspaceManager(dockHost=host, documentTabs=tabs)\nprint(\"schema version:\", WORKSPACE_SCHEMA_VERSION)"
      },
      {
        "id": "ResponsiveWorkspace",
        "name": "ResponsiveWorkspace / CompactPane",
        "aliases": [
          "CompactPane"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/workspace-tools/ResponsiveWorkspace.png",
            "alt": "ResponsiveWorkspace / CompactPane screenshot",
            "caption": "ResponsiveWorkspace / CompactPane"
          }
        ],
        "summary": "Three-pane responsive workspace shell (navigation / main document area / property inspector) that automatically switches to a single-pane drawer/tab mode on narrow screens.",
        "api": {
          "importPath": "from fluentkit.components.workspace import ResponsiveWorkspace, CompactPane",
          "methods": "`setNavigationWidget(w)`, `setDocumentWidget(w)`, `setInspectorWidget(w)`, `setDocumentTabs(tabs)`, `setBreakpoints(...)`",
          "signals": "`breakpointChanged`, `compactPaneChanged`, `inspectorModeChanged`, `expandedPresetChanged`",
          "signature": "ResponsiveWorkspace(parent=None, *, navigationWidget=None, documentWidget=None, inspectorWidget=None, documentTabs=None, navigationTitle=\"Contents & Filters\", inspectorTitle=\"Properties & Details\", ...)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import ResponsiveWorkspace\n\nws = ResponsiveWorkspace()"
      },
      {
        "id": "AutoHideDockManager",
        "name": "AutoHideDockManager / FluentDockHost / M5 Layout Helper Enums",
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
        "images": [
          {
            "src": "assets/en/widgets/workspace-tools/AutoHideDockManager.png",
            "alt": "AutoHideDockManager / FluentDockHost / M5 Layout Helper Enums screenshot",
            "caption": "AutoHideDockManager / FluentDockHost / M5 Layout Helper Enums"
          }
        ],
        "summary": "Auto-hide dock panel manager, plus the M5 dock host `FluentDockHost` (with layout save/restore and `tabifyDocks`) and adaptive layout / list-details view enums. See [Adaptive and Dock Layout (M5)](#/liber-layout).",
        "api": {
          "importPath": "from fluentkit.components.workspace import AutoHideDockManager, AutoHideSide, AutoHideEntry\nfrom fluentkit import FluentDockHost, isSupportedDockHost, Breakpoint, ResponsiveBreakpoints, AdaptiveLayoutMode, AdaptivePanelMode, AdaptivePanelCompactMode, AdaptivePanelMediumMode, ListDetailsMode, ListDetailItem",
          "methods": "`AutoHideDockManager.registerDock(...)`, `attachFluentDock(...)`, `expandDock(...)`, `collapseActive()`, `toggleDock(...)`, `setPinned(...)`; `FluentDockHost.addDock(...)`, `tabifyDocks(...)`, `showDock(...)`, `hideDock(...)`",
          "signals": "`AutoHideDockManager`: `dockExpanded`, `dockCollapsed`, `dockPinnedChanged`; `FluentDockHost`: `layoutRestored`, `defaultLayoutRestored`, `dockRegistered`, `dockUnregistered`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentDockHost, isSupportedDockHost\nfrom fluentkit.components.workspace import AutoHideDockManager\n\nhost = FluentDockHost()\nassert isSupportedDockHost(host)"
      },
      {
        "id": "UndoRedoManager",
        "name": "UndoRedoManager / UndoCommand / UndoStack",
        "aliases": [
          "UndoCommand",
          "UndoStack"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/workspace-tools/UndoRedoManager.png",
            "alt": "UndoRedoManager / UndoCommand / UndoStack screenshot",
            "caption": "UndoRedoManager / UndoCommand / UndoStack"
          }
        ],
        "summary": "Lightweight general-purpose undo/redo command stack manager supporting multi-document context isolation and batch undo.",
        "api": {
          "importPath": "from fluentkit.components.workspace import UndoRedoManager, UndoCommand, UndoStack",
          "signature": "UndoRedoManager(parent=None, *, maxDepth=100)",
          "methods": "`maxDepth()`, `activeDocumentId()`, `setActiveDocument(docId)`, `push(cmd)`, `record(...)`, `beginMacro(text)`, `endMacro()`, `undo()`, `redo()`, `canUndo()`, `canRedo()`, `clear()`",
          "signals": "`activeDocumentChanged`, `stackChanged`, `canUndoChanged`, `canRedoChanged`, `commandUndone`, `commandRedone`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import UndoRedoManager\n\nundo_mgr = UndoRedoManager()"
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
        "images": [
          {
            "src": "assets/en/widgets/workspace-tools/TaskCenter.png",
            "alt": "TaskCenter / LogConsole / NotificationCenter screenshot",
            "caption": "TaskCenter / LogConsole / NotificationCenter"
          }
        ],
        "summary": "The three workspace runtime-status components: background task progress with cancel/retry in `TaskCenter`, leveled searchable log console `LogConsole`, and deduplicating unread-count notification center `NotificationCenter`.",
        "api": {
          "importPath": "from fluentkit.components.workspace import TaskCenter, TaskStatus, TaskCancelToken, TaskEntry, LogConsole, LogLevel, LogEntry, NotificationCenter, NotificationLevel, NotificationItem",
          "methods": "`TaskCenter`: `startTask`, `updateTask`, `completeTask`, `failTask`, `cancelTask`, `retryTask`, `clearFinished`; `LogConsole`: `debug`/`info`/`warning`/`error`/`critical`, `setMinLevel`, `setSearchText`; `NotificationCenter`: `notify`, `markRead`, `markAllRead`, `dismiss`, `clear`",
          "signals": "`TaskCenter`: `taskAdded`, `taskUpdated`, `taskCancelRequested`, `taskRetryRequested`, `taskCompleted`; `LogConsole`: `logAppended`, `logsTruncated`, `logsCleared`; `NotificationCenter`: `notificationAdded`, `notificationDeduplicated`, `unreadCountChanged`, `notificationRead`, `notificationsCleared`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import TaskCenter, LogConsole, NotificationCenter\n\ntasks = TaskCenter()\nlogs = LogConsole(maxEntries=500)\nnotifs = NotificationCenter()\nlogs.info(\"Workspace initialized\")"
      },
      {
        "id": "WorkspaceUtils",
        "name": "Atomic File Writing and Multi-Screen Geometry Helpers",
        "aliases": [
          "atomicWriteText",
          "atomicWriteJson",
          "readJsonFile",
          "clampRectToScreens",
          "currentScreenDicts"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/workspace-tools/WorkspaceUtils.png",
            "alt": "Atomic File Writing and Multi-Screen Geometry Helpers screenshot",
            "caption": "Atomic File Writing and Multi-Screen Geometry Helpers"
          }
        ],
        "summary": "Atomic write functions for safely persisting configuration and snapshots, plus window rectangle clamping utilities for monitor hot-plugging.",
        "api": {
          "importPath": "from fluentkit.components.workspace import atomicWriteText, atomicWriteJson, readJsonFile, clampRectToScreens, currentScreenDicts"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.workspace import currentScreenDicts, atomicWriteJson\n\nprint(\"screens:\", len(currentScreenDicts()))"
      }
    ]
  },
  {
    "id": "ai-conversations",
    "title": "Multi-Conversation AI Workspace (M8 / M16)",
    "category": "Chat & AI",
    "topGroup": "custom",
    "module": "fluentkit.components.conversations",
    "importHint": "from fluentkit.components.conversations import ConversationWorkspace, ConversationCoordinator, VirtualMessageList, ExtendedToolCallCard, EditableApprovalCard, MockEventReplayer",
    "origin": "custom",
    "extraDep": "Not a top-level export",
    "lead": "Covers all 60 exports of the standalone `fluentkit.components.conversations` subpackage (M16 multi-conversation AI workspace, virtualized long message list, editable approvals, attachments and 3D scene citations, event coordinator and offline replay, streaming Markdown parsing, and multi-target adapters), plus the accompanying M8 top-level enums and card group. Launch it in the Gallery via `assistant-panel/multi-conversation`.",
    "widgets": [
      {
        "id": "ConversationWorkspace",
        "name": "ConversationWorkspace",
        "origin": "custom",
        "summary": "Main multi-conversation AI workspace supporting a sidebar conversation list, narrow-screen drawer adaptation, virtualized message stream, draft attachments, approvals, and scene citation locating.",
        "notes": [
          "Standalone example: `python examples/widgets/m16_conversations_demo.py`.",
          "M16 standalone demo window: `examples/widgets/m16_conversations_demo.py` (`M16ConversationsDemoWindow(parent=None)`), corresponding to Gallery `assistant-panel/multi-conversation`."
        ],
        "api": {
          "importPath": "from fluentkit.components.conversations import ConversationWorkspace, ConversationCoordinator",
          "signature": "ConversationWorkspace(coordinator=None, parent=None, *, narrowBreakpoint=780, shortcutMode=SendShortcutMode.ENTER, virtualizationEnabled=True, stopTimeoutPollMs=500)",
          "methods": "`createConversation(...)`, `switchConversation(id)`, `toggleSidebar()`, `toggleDetails()`, `closeDetails()`, `addDraftAttachment(...)`, `locateCitation(...)`, `dispose()`",
          "signals": "`conversationSwitched`, `citationLocated`, `approvalSubmitted`, `codeCopied`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import ConversationWorkspace\n\nws = ConversationWorkspace()\nws.resize(1120, 700)",
        "aliases": [
          "M16ConversationsDemoWindow"
        ],
        "images": [
          {
            "src": "assets/en/widgets/ai-conversations/ConversationWorkspace.png",
            "alt": "ConversationWorkspace screenshot",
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
        "images": [
          {
            "src": "assets/en/widgets/ai-conversations/VirtualMessageList.png",
            "alt": "VirtualMessageList / VirtualMessageRowWidget / ScrollAnchor screenshot",
            "caption": "VirtualMessageList / VirtualMessageRowWidget / ScrollAnchor"
          }
        ],
        "summary": "Virtualized message list and object-pooled row widgets for very long AI conversations, supporting incremental append, streaming updates, auto-following the bottom, and width-based row height measurement.",
        "api": {
          "importPath": "from fluentkit.components.conversations import VirtualMessageList, VirtualMessageRowWidget, ScrollAnchor",
          "signature": "VirtualMessageList(parent=None, *, overscan=3, defaultRowHeight=96, ...)",
          "methods": "`setMessages(msgs)`, `appendMessage(msg)`, `updateMessage(msg)`, `setVirtualizationEnabled(bool)`, `totalCount()`, `activeRowCount()`, `poolSize()`, `visibleRange()`, `clear()`",
          "signals": "`retryRequested`, `copyRequested`, `citationClicked`, `attachmentClicked`, `messageSelected`, `followBottomChanged`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import VirtualMessageList\n\nmsg_list = VirtualMessageList(overscan=3)"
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
        "images": [
          {
            "src": "assets/en/widgets/ai-conversations/ExtendedToolCallCard.png",
            "alt": "ExtendedToolCallCard / EditableApprovalCard screenshot",
            "caption": "ExtendedToolCallCard / EditableApprovalCard"
          }
        ],
        "summary": "M16 extended tool call card `ExtendedToolCallCard` (showing progress, arguments, results, duration, and errors) and editable diff approval card `EditableApprovalCard` (supporting draft revisions, decision reasons, and superseded marks).",
        "api": {
          "importPath": "from fluentkit.components.conversations import ExtendedToolCallCard, EditableApprovalCard, ToolCallRecord, ApprovalRecord, ApprovalDecisionRequest",
          "signature": "ExtendedToolCallCard(record, parent=None) / EditableApprovalCard(record, parent=None)",
          "methods": "`ExtendedToolCallCard.record()`, `updateRecord(rec)`; `EditableApprovalCard.draftDiff()`, `setViewIndex(idx)`, `copyOriginal()`, `markSuperseded(...)`, `submitDecision(...)`, `updateRecord(rec)`",
          "signals": "`ExtendedToolCallCard`: `copied`; `EditableApprovalCard`: `decisionSubmitted`, `draftChanged`, `copied`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import (\n    ExtendedToolCallCard, EditableApprovalCard, ToolCallRecord, ApprovalRecord\n)\n\ntool_rec = ToolCallRecord(callId=\"call-1\", toolName=\"read_file\", status=\"succeeded\", durationMs=24)\ntool_card = ExtendedToolCallCard(tool_rec)\n\napp_rec = ApprovalRecord(\n    approvalId=\"apr-1\",\n    title=\"Apply config patch\",\n    diffText=\"--- a/app.cfg\\n+++ b/app.cfg\\n@@ -1 +1 @@\\n-debug=false\\n+debug=true\",\n)\napproval_card = EditableApprovalCard(app_rec)"
      },
      {
        "id": "SuggestionCardGroup",
        "name": "SuggestionCardGroup / SuggestionCard / Diff Parsing Models (M8)",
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
        "images": [
          {
            "src": "assets/en/widgets/ai-conversations/SuggestionCardGroup.png",
            "alt": "SuggestionCardGroup / SuggestionCard / Diff Parsing Models (M8) screenshot",
            "caption": "SuggestionCardGroup / SuggestionCard / Diff Parsing Models (M8)"
          }
        ],
        "summary": "M8 top-level exported suggestion card group `SuggestionCardGroup`, clickable suggestion card `SuggestionCard`, plus assistant state and unified diff parsing models (`parseUnifiedDiff`). See [AI Assistant and Cards (M8)](#/liber-ai).",
        "api": {
          "importPath": "from fluentkit import SuggestionCardGroup, SuggestionCard, SuggestionItem, SuggestionLayout, ApprovalStatus, AssistantState, AssistantMessageRole, AssistantMessage, DiffLineType, DiffLine, DiffHunk, DiffFile, parseUnifiedDiff",
          "signature": "SuggestionCardGroup(items=(), parent=None, ...) / SuggestionCard(item_or_title, ...)",
          "methods": "`SuggestionCardGroup.layoutMode()`, `setLayoutMode(...)`, `columns()`, `setColumns(n)`, `cards()`, `setItems(items)`, `addSuggestion(item)`",
          "signals": "`SuggestionCardGroup`: `suggestionSelected`; `SuggestionCard`: `clicked`, `promptSelected`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SuggestionCardGroup, SuggestionItem, parseUnifiedDiff\n\ngroup = SuggestionCardGroup([SuggestionItem(\"Summarize\", \"Highlight key changes\", \"Summarize the changes in the current version\")])\nfiles = parseUnifiedDiff(\"--- a/x.py\\n+++ b/x.py\\n@@ -1 +1 @@\\n-a = 1\\n+a = 2\")\nprint(\"parsed files:\", len(files))"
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
        "images": [
          {
            "src": "assets/en/widgets/ai-conversations/AttachmentChip.png",
            "alt": "AttachmentChip / AttachmentStrip / SceneCitationCard / SceneCitationList screenshot",
            "caption": "AttachmentChip / AttachmentStrip / SceneCitationCard / SceneCitationList"
          }
        ],
        "summary": "Message attachment strip and 3D scene citation locating cards, supporting async preview resolution, removing attachments, and jumping to scene objects/coordinates.",
        "api": {
          "importPath": "from fluentkit.components.conversations import AttachmentChip, AttachmentStrip, AttachmentRef, AttachmentResolveResult, SceneCitationCard, SceneCitationList, SceneCitationRef, SceneCitationBridge, InMemorySceneCitationBridge, CitationLocateResult",
          "signals": "`AttachmentStrip`: `attachmentClicked`, `attachmentRemoved`; `SceneCitationList`: `locateRequested`, `copied`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import AttachmentStrip, SceneCitationList\n\nstrip = AttachmentStrip(removable=True)\ncites = SceneCitationList()"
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
        "images": [
          {
            "src": "assets/en/widgets/ai-conversations/ConversationCoordinator.png",
            "alt": "ConversationCoordinator / ConversationRepository / MockEventReplayer screenshot",
            "caption": "ConversationCoordinator / ConversationRepository / MockEventReplayer"
          }
        ],
        "summary": "Multi-conversation event stream coordinator, repository, core state models, and offline replay tools (including interleaved concurrent stream event builders and a long-conversation stress generator).",
        "api": {
          "importPath": "from fluentkit.components.conversations import ConversationCoordinator, ConversationRepository, CoordinatorNotification, MockEventReplayer, ConversationState, MessageRole, AttemptStatus, ResponseAttempt, ConversationMessage, ConversationRecord, formatByteSize, EventKind, IngestStatus, StreamEvent, EventIngestResult, SendRequest, StopRequest, RetryRequest, ReplayRequest, SAMPLE_DIFF, buildSampleEvents, buildInterleavedEvents, loadEventsFromJson, saveEventsToJson, populateLongConversation",
          "signature": "ConversationCoordinator(repository=None, host=None, *, gapWindowSize=8, maxBufferedEvents=64, stopTimeoutSec=5.0, clock=None) / MockEventReplayer(coordinator, events)",
          "methods": "`MockEventReplayer.reset()`, `step()`, `replayAll()`, `play()`, `stopPlayback()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import (\n    ConversationCoordinator, buildSampleEvents, MockEventReplayer\n)\n\ncoordinator = ConversationCoordinator()\nevents = buildSampleEvents()\nreplayer = MockEventReplayer(coordinator, events)\nreplayer.replayAll()"
      },
      {
        "id": "ConversationAdapters",
        "name": "View, Persistence, Task Center, and Host Adapters",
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
        "images": [
          {
            "src": "assets/en/widgets/ai-conversations/ConversationAdapters.png",
            "alt": "View, Persistence, Task Center, and Host Adapters screenshot",
            "caption": "View, Persistence, Task Center, and Host Adapters"
          }
        ],
        "summary": "Decouples the multi-conversation core from concrete renderers (native Qt / WebEngine / single-session fallback), local persistence (memory / JSON), `TaskCenter` bridging, and host action callbacks.",
        "api": {
          "importPath": "from fluentkit.components.conversations import ConversationViewAdapter, NativeConversationAdapter, WebConversationAdapter, SingleSessionFallbackAdapter, PersistenceAdapter, MemoryPersistenceAdapter, JsonFilePersistenceAdapter, TaskCenterBridge, InMemoryTaskCenterBridge, ConversationHostAdapter, RecordingHostAdapter"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import MemoryPersistenceAdapter, InMemoryTaskCenterBridge\n\nstore = MemoryPersistenceAdapter()\ntask_bridge = InMemoryTaskCenterBridge()"
      },
      {
        "id": "StreamingMarkdownParser",
        "name": "StreamingMarkdownParser and Inline Rendering",
        "aliases": [
          "MarkdownBlock",
          "MarkdownBlockKind",
          "highlightCodeToHtml",
          "renderInlineMarkdown"
        ],
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/ai-conversations/StreamingMarkdownParser.png",
            "alt": "StreamingMarkdownParser and Inline Rendering screenshot",
            "caption": "StreamingMarkdownParser and Inline Rendering"
          }
        ],
        "summary": "Lightweight block-based Markdown parser for streaming output increments, plus code highlighting and inline HTML rendering utilities.",
        "api": {
          "importPath": "from fluentkit.components.conversations import StreamingMarkdownParser, MarkdownBlock, MarkdownBlockKind, highlightCodeToHtml, renderInlineMarkdown",
          "signature": "StreamingMarkdownParser(*, maxCacheEntries=512)",
          "methods": "`parse(text, *, citationIndices=(), accentColor=\"#0067c0\", dark=False, highlightCode=False)`, `finalize(...)`, `renderHtml(...)`, `rawText()`, `clearCache()`, `cacheStats()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.components.conversations import StreamingMarkdownParser\n\nparser = StreamingMarkdownParser()\nblocks = parser.parse(\"Hello **Fluent**\\n\\n```python\\nprint(1)\\n```\", highlightCode=True)\nhtml = parser.renderHtml(\"Hello **Fluent**\", final=True)\nprint(\"blocks:\", len(blocks), \"html len:\", len(html))"
      }
    ]
  }
];
