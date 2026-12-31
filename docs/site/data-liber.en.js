// English translation of data-liber.js (source content from examples/liber_gallery/catalog.py)
// Keep IDs, origins and widget structure in sync with docs/site/data-liber.js.
window.DOCS_LIBER_EN = [
  {
    "id": "liber-input",
    "title": "Input (M3–M9 Extensions)",
    "category": "Basic Input",
    "topGroup": "official",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Input",
    "origin": "custom",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "Numeric, unit, path, enhanced input, color picker, and chat input widgets.",
    "widgets": [
      {
        "id": "number-box",
        "name": "NumberBox",
        "origin": "custom",
        "summary": "A general-purpose numeric input box following Fluent design, supporting min/max bounds, stepping, decimal places, out-of-range clamping, and keyboard stepping.",
        "api": {
          "importPath": "from fluentkit import NumberBox",
          "signature": "NumberBox(parent=None, *, value=0.0, minimum=0.0, maximum=100.0, step=1.0, decimals=0, clampOnOutOfRange=True)",
          "methods": "value(), setValue(v), minimum(), maximum(), setRange(lo, hi), setStep(step), setDecimals(n)",
          "signals": "valueChanged(float), editingFinished(), validationErrorChanged(str)"
        },
        "keywords": "input number spinbox numeric value step",
        "code": "from fluentkit import NumberBox\n\nbox = NumberBox(value=42, minimum=0, maximum=200, step=2, decimals=0)\nbox.valueChanged.connect(lambda v: print(\"value:\", v))",
        "codeKind": "snippet",
        "codeTitle": "NumberBox example",
        "images": [
          {
            "src": "assets/en/widgets/liber-input/number-box.png",
            "alt": "NumberBox screenshot",
            "caption": "NumberBox"
          }
        ]
      },
      {
        "id": "unit-spin-box",
        "name": "UnitSpinBox",
        "origin": "custom",
        "summary": "Numeric input widget with unit switching and factor conversion that automatically maintains the base value `baseValue()`, suited to engineering parameter entry.",
        "api": {
          "importPath": "from fluentkit import UnitSpinBox",
          "signature": "UnitSpinBox(parent=None, *, value=0.0, unit='', units=None, minimum=0.0, maximum=100.0, decimals=2, convertOnUnitChange=True)",
          "methods": "value(), baseValue(), unit(), setUnit(u, convert=True), unitFactors()",
          "signals": "valueChanged(float), unitChanged(str)"
        },
        "keywords": "input unit spinbox unit conversion engineering",
        "code": "from fluentkit import UnitSpinBox\n\nspin = UnitSpinBox(\n    value=12.5,\n    units=[(\"mm\", 1.0), (\"cm\", 10.0), (\"m\", 1000.0)],\n    minimum=0.0,\n    maximum=10000.0,\n    decimals=3,\n)\nspin.unitChanged.connect(lambda u: print(\"unit:\", u, \"base:\", spin.baseValue()))",
        "codeKind": "snippet",
        "codeTitle": "UnitSpinBox example",
        "images": [
          {
            "src": "assets/en/widgets/liber-input/unit-spin-box.png",
            "alt": "UnitSpinBox screenshot",
            "caption": "UnitSpinBox"
          }
        ]
      },
      {
        "id": "path-picker",
        "name": "PathPicker",
        "origin": "custom",
        "summary": "Unified file/directory path picker widget supporting file filters, existence validation, a clear button, and an injectable dialog handler.",
        "api": {
          "importPath": "from fluentkit import PathPicker, PathMode",
          "signature": "PathPicker(parent=None, *, mode=PathMode.FILE, path='', filter='', placeholder='', clearable=True, mustExist=None)",
          "methods": "path(), setPath(p), validate(), setMode(mode), clear()",
          "signals": "pathChanged(str), pathSubmitted(str), validationErrorChanged(str)"
        },
        "keywords": "input path file folder path file select",
        "code": "from fluentkit import PathPicker, PathMode\n\npicker = PathPicker(\n    mode=PathMode.FILE,\n    filter=\"Point Clouds and Models (*.pcd *.stl *.ply *.glb)\",\n    placeholder=\"Select a local asset file...\",\n)\npicker.pathChanged.connect(lambda p: print(\"path:\", p))",
        "codeKind": "snippet",
        "codeTitle": "PathPicker example",
        "images": [
          {
            "src": "assets/en/widgets/liber-input/path-picker.png",
            "alt": "PathPicker screenshot",
            "caption": "PathPicker"
          }
        ]
      },
      {
        "id": "chat-input",
        "name": "ChatInput",
        "origin": "custom",
        "summary": "Multi-line AI chat input widget supporting Enter/Ctrl+Enter send mode switching, character limits, a streaming stop button, and auto-growing height.",
        "api": {
          "importPath": "from fluentkit import ChatInput, SendShortcutMode",
          "signature": "ChatInput(placeholder='Type a message...', parent=None, *, maxLength=4000, shortcutMode=SendShortcutMode.ENTER, minLines=1, maxLines=6)",
          "methods": "text(), setText(s), setStopping(bool), setShortcutMode(mode), clear()",
          "signals": "sendRequested(str), stopRequested()"
        },
        "keywords": "input chat ai prompt chat input send",
        "code": "from fluentkit import ChatInput, SendShortcutMode\n\ninp = ChatInput(\n    placeholder=\"Type a question; Enter to send / Shift+Enter for a new line...\",\n    shortcutMode=SendShortcutMode.ENTER,\n    maxLength=2000,\n)\ninp.sendRequested.connect(lambda text: print(\"send:\", text))",
        "codeKind": "snippet",
        "codeTitle": "ChatInput example",
        "images": [
          {
            "src": "assets/en/widgets/liber-input/chat-input.png",
            "alt": "ChatInput screenshot",
            "caption": "ChatInput"
          }
        ]
      },
      {
        "id": "enhanced-inputs",
        "name": "LabelLineEdit / ClickableSlider / ToolTipSlider",
        "origin": "enhanced",
        "images": [
          {
            "src": "assets/en/widgets/liber-input/enhanced-inputs.png",
            "alt": "LabelLineEdit / ClickableSlider / ToolTipSlider screenshot",
            "caption": "LabelLineEdit / ClickableSlider / ToolTipSlider"
          }
        ],
        "summary": "Enhanced input and slider widgets: prefix/suffix label line edit LabelLineEdit, click-to-jump ClickableSlider, and ToolTipSlider with a numeric tooltip bubble.",
        "api": {
          "importPath": "from fluentkit import LabelLineEdit, ClickableSlider, ToolTipSlider",
          "signature": "LabelLineEdit(parent=None, prefix=None, suffix=None) / ClickableSlider(orientation, parent=None) / ToolTipSlider(orientation=Qt.Horizontal, parent=None)",
          "methods": "setText(s), setRange(lo, hi), setValue(v), value()",
          "signals": "textChanged(str), valueChanged(int)"
        },
        "keywords": "input enhanced labellineedit clickableslider tooltipslider prefix suffix slider tooltip",
        "code": "from PySide6.QtCore import Qt\nfrom fluentkit import LabelLineEdit, ClickableSlider, ToolTipSlider\n\nedit = LabelLineEdit(prefix=\"https://\", suffix=\".com\")\nedit.setText(\"github\")\ns1 = ClickableSlider(Qt.Horizontal)\ns2 = ToolTipSlider(Qt.Horizontal)",
        "codeKind": "snippet",
        "codeTitle": "LabelLineEdit / ClickableSlider / ToolTipSlider example"
      },
      {
        "id": "color-pickers",
        "name": "Extended Color Pickers (Circle / Screen / Palette)",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/liber-input/color-pickers.png",
            "alt": "Extended Color Pickers (Circle / Screen / Palette) screenshot",
            "caption": "Extended Color Pickers (Circle / Screen / Palette)"
          }
        ],
        "summary": "Extended color picker widget suite: CircleColorPicker preset swatches, ScreenColorPicker screen eyedropper, ColorButton color button, ColorPalette palette, and DropDownColorPalette.",
        "api": {
          "importPath": "from fluentkit import CircleColorPicker, ScreenColorPicker, ColorButton, ColorPalette, DropDownColorPalette",
          "signature": "CircleColorPicker(colors=None, parent=None) / ScreenColorPicker(color=Qt.white, parent=None) / ColorButton(color, title, parent=None)",
          "methods": "setColor(c), color()",
          "signals": "colorChanged(QColor)"
        },
        "keywords": "color picker circle screen palette button dropdown color eyedropper",
        "code": "from fluentkit import CircleColorPicker, ColorButton, ScreenColorPicker, ColorPalette, FluentIcon\n\nbtn = ColorButton(\"#009faa\", \"Select color\", icon=FluentIcon.PALETTE)\ncircle = CircleColorPicker([\"#009faa\", \"#0078d4\", \"#107c10\", \"#d83b01\"])\ncircle.colorChanged.connect(lambda c: print(\"color:\", c.name()))",
        "codeKind": "snippet",
        "codeTitle": "Extended Color Pickers (Circle / Screen / Palette) example"
      }
    ]
  },
  {
    "id": "liber-data",
    "title": "Data (M3–M9 Extensions)",
    "category": "Data Views, Tables & Forms",
    "topGroup": "official",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Data",
    "origin": "enhanced",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "Composite data management page, sortable table, data grid, property grid, and form.",
    "widgets": [
      {
        "id": "file-manager-page",
        "name": "Data Management Page (File Manager Composite)",
        "origin": "custom",
        "summary": "Composite work page validated per plan 3.1: title and total item count + primary \"New\" action + CommandBar auxiliary commands + FluentDataGrid row height/zebra striping/grid lines/filter/sort/multi-select + bottom selected count and pagination + StateView four-state switching.",
        "api": {
          "importPath": "from examples.liber_gallery.pages.file_manager_page import FileManagerPage",
          "signature": "FileManagerPage(parent=None, *, totalItems=128, pageSize=20)",
          "methods": "setPage(page), createRecord(name, category), setViewMode(state), setGridRowHeight(px)",
          "signals": "recordCountChanged(int), selectionSummaryChanged(str)"
        },
        "keywords": "data file manager composite pagination filter file manager composite page 3.1",
        "code": "from examples.liber_gallery.pages.file_manager_page import FileManagerPage\n\npage = FileManagerPage(totalItems=128, pageSize=20)\npage.show()",
        "codeKind": "snippet",
        "codeTitle": "Data Management Page (File Manager Composite) example",
        "images": [
          {
            "src": "assets/en/widgets/liber-data/file-manager-page.png",
            "alt": "Data Management Page (File Manager Composite) screenshot",
            "caption": "Data Management Page (File Manager Composite)"
          }
        ]
      },
      {
        "id": "sortable-table",
        "name": "SortableTableWidget",
        "origin": "enhanced",
        "summary": "Sortable table after fixing P0-01/P0-02/P1-01: fully preserves Item, UserRole, icons, check states, and sparse rows, supporting three-state sorting (descending/ascending/source order) and batch updates.",
        "api": {
          "importPath": "from fluentkit import SortableTableWidget",
          "signature": "SortableTableWidget(parent=None)",
          "methods": "setRowCount(n), setColumnCount(n), setItem(r, c, item), setUpdatesEnabled(bool), beginBatchUpdate()/endBatchUpdate()",
          "signals": "cellChanged(int, int), itemSelectionChanged()"
        },
        "keywords": "data table sort userrole sortable table P0-01 priority widget",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QTableWidgetItem\nfrom fluentkit import SortableTableWidget\n\ntable = SortableTableWidget()\ntable.setColumnCount(3)\ntable.setHorizontalHeaderLabels([\"Name\", \"Size (KB)\", \"Status\"])\ntable.setRowCount(3)\nitem = QTableWidgetItem(\"config.json\")\nitem.setData(Qt.UserRole, {\"id\": 101})\ntable.setItem(0, 0, item)",
        "codeKind": "snippet",
        "codeTitle": "SortableTableWidget example",
        "images": [
          {
            "src": "assets/en/widgets/liber-data/sortable-table.png",
            "alt": "SortableTableWidget screenshot",
            "caption": "SortableTableWidget"
          }
        ]
      },
      {
        "id": "fluent-data-grid",
        "name": "FluentDataGrid",
        "origin": "custom",
        "summary": "A Qt model/proxy-model based data grid supporting typed sorting and filtering, column visibility configuration, batch checkboxes, in-place editing, custom delegates, configurable row height/alternating background/grid lines, and loading/empty states.",
        "api": {
          "importPath": "from fluentkit import FluentDataGrid, DataColumn, DataColumnType",
          "signature": "FluentDataGrid(columns=None, records=None, *, checkable=True, editable=True, idField=None, showToolbar=True, showFooter=True)",
          "methods": "setRecords(rows), setFilterText(q), setRowHeight(px), setAlternatingRowColors(bool), setShowHorizontalGridLines(bool), setShowVerticalGridLines(bool), showColumnConfigMenu()",
          "signals": "currentRecordChanged(object), checkedChanged(list), cellEdited(object, str, object, object)"
        },
        "keywords": "data grid model proxy filter sort data grid table column settings",
        "code": "from fluentkit import FluentDataGrid, DataColumn, DataColumnType\n\ncolumns = [\n    DataColumn(\"name\", \"Name\", DataColumnType.TEXT, stretch=True),\n    DataColumn(\"size_kb\", \"Size\", DataColumnType.NUMBER, unit=\"KB\", decimals=1),\n]\ngrid = FluentDataGrid(columns=columns, records=[{\"id\": 1, \"name\": \"map.pcd\", \"size_kb\": 4280.0}], idField=\"id\")\ngrid.setRowHeight(40)\ngrid.setAlternatingRowColors(True)",
        "codeKind": "snippet",
        "codeTitle": "FluentDataGrid example",
        "images": [
          {
            "src": "assets/en/widgets/liber-data/fluent-data-grid.png",
            "alt": "FluentDataGrid screenshot",
            "caption": "FluentDataGrid"
          }
        ]
      },
      {
        "id": "property-grid",
        "name": "PropertyGrid",
        "origin": "custom",
        "summary": "Collapsible grouped, searchable property editor supporting text/integer/float/unit/boolean/enum/path/custom editors, default values, and modified-count indicators.",
        "api": {
          "importPath": "from fluentkit import PropertyGrid, PropertySpec, PropertyType",
          "signature": "PropertyGrid(properties=None, *, showSearch=True, searchPlaceholder='Search property names...', parent=None)",
          "methods": "setProperties(specs), value(k), setValue(k, v), setDefault(k, v), resetProperty(k), resetAll(), setSearchText(q)",
          "signals": "valueChanged(str, object), unitChanged(str, str), propertyReset(str, object), modifiedChanged(str, bool)"
        },
        "keywords": "data property inspector grid property panel editor",
        "code": "from fluentkit import PropertyGrid, PropertySpec, PropertyType\n\npg = PropertyGrid(properties=[\n    PropertySpec(\"host\", \"Host address\", group=\"Connection\", valueType=PropertyType.TEXT, default=\"127.0.0.1\"),\n    PropertySpec(\"timeout\", \"Timeout\", group=\"Connection\", valueType=PropertyType.FLOAT, default=5.0, unit=\"s\"),\n])\npg.valueChanged.connect(lambda k, v: print(k, v))",
        "codeKind": "snippet",
        "codeTitle": "PropertyGrid example",
        "images": [
          {
            "src": "assets/en/widgets/liber-data/property-grid.png",
            "alt": "PropertyGrid screenshot",
            "caption": "PropertyGrid"
          }
        ]
      },
      {
        "id": "fluent-form",
        "name": "FluentForm",
        "origin": "custom",
        "summary": "Declarative form container supporting required validation, inline error messages, auto-focus on the first error, conditional visibility/required linkage, and one-click reset.",
        "api": {
          "importPath": "from fluentkit import FluentForm, FormFieldSpec, FormFieldType",
          "signature": "FluentForm(fields=None, *, validateOnChange=False, revalidateInvalidOnChange=True, parent=None)",
          "methods": "validate(focusFirstError=True), values(), setValues(d), reset()",
          "signals": "fieldChanged(str, object), valuesChanged(dict), validationChanged(bool)"
        },
        "keywords": "data form validation form validate linkage",
        "code": "from fluentkit import FluentForm, FormFieldSpec, FormFieldType\n\nform = FluentForm(fields=[\n    FormFieldSpec(\"name\", \"Name\", FormFieldType.TEXT, required=True, placeholder=\"Enter a name\"),\n    FormFieldSpec(\"readonly\", \"Read only\", FormFieldType.BOOL, default=False),\n    FormFieldSpec(\"reason\", \"Reason\", FormFieldType.TEXT, visibleWhen=lambda v: v.get(\"readonly\"), requiredWhen=lambda v: v.get(\"readonly\")),\n])\nok = form.validate(focusFirstError=True)",
        "codeKind": "snippet",
        "codeTitle": "FluentForm example",
        "images": [
          {
            "src": "assets/en/widgets/liber-data/fluent-form.png",
            "alt": "FluentForm screenshot",
            "caption": "FluentForm"
          }
        ]
      }
    ]
  },
  {
    "id": "liber-navigation",
    "title": "Navigation (M3–M9 Extensions)",
    "category": "Window & Navigation",
    "topGroup": "official",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Navigation",
    "origin": "enhanced",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "Lightweight mode for the top horizontal navigation bar, the top navigation window, and the menu bar.",
    "widgets": [
      {
        "id": "top-navigation-bar",
        "name": "TopNavigationBar Lightweight Mode",
        "origin": "enhanced",
        "summary": "Adds a lightweight (`light`) mode alongside the existing card-style (`card`) selection: a bottom indicator bar is primary with a subtler selection background; supports two-threshold `setResponsiveWidth` responsive text hiding, icon tooltips, and arrow-key focus roaming.",
        "api": {
          "importPath": "from fluentkit import TopNavigationBar, FluentIcon",
          "signature": "TopNavigationBar(parent=None, showReturnButton=False)",
          "methods": "addItem(key, icon, text), setCurrentItem(key), setItemStyle('card'|'light'), setResponsiveWidth(hideW, showW), setTextVisible(bool)",
          "signals": "returnButton.clicked"
        },
        "keywords": "navigation topbar light responsive top navigation lightweight responsive priority widget",
        "code": "from fluentkit import TopNavigationBar, FluentIcon\n\nnav = TopNavigationBar(showReturnButton=False)\nnav.setItemStyle(\"light\")  # Default 'card' stays unchanged\nnav.setResponsiveWidth(760, 960)\nnav.addItem(\"home\", FluentIcon.HOME, \"Overview\")\nnav.addItem(\"data\", FluentIcon.DOCUMENT, \"Data\")\nnav.addItem(\"scene\", FluentIcon.VIEW, \"Scene\")\nnav.setCurrentItem(\"home\")",
        "codeKind": "snippet",
        "codeTitle": "TopNavigationBar Lightweight Mode example",
        "images": [
          {
            "src": "assets/en/widgets/liber-navigation/top-navigation-bar.png",
            "alt": "TopNavigationBar Lightweight Mode screenshot",
            "caption": "TopNavigationBar Lightweight Mode"
          }
        ]
      },
      {
        "id": "top-navigation-window",
        "name": "TopNavigationFluentWindow",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/liber-navigation/top-navigation-window.png",
            "alt": "TopNavigationFluentWindow screenshot",
            "caption": "TopNavigationFluentWindow"
          }
        ],
        "summary": "Top horizontal navigation main window integrating TopNavigationBar, also embedding a side-by-side comparison of card and light styles plus standalone window launch buttons.",
        "api": {
          "importPath": "from fluentkit import TopNavigationFluentWindow",
          "signature": "TopNavigationFluentWindow(parent=None, showReturnButton=False)",
          "methods": "addSubInterface(interface, icon, text, position=...)",
          "signals": "Inherits FluentWindow"
        },
        "keywords": "window top navigation fluent top navigation window",
        "code": "from PySide6.QtWidgets import QWidget\nfrom fluentkit import TopNavigationFluentWindow, FluentIcon\n\nwin = TopNavigationFluentWindow()\npage = QWidget()\npage.setObjectName(\"homePage\")\nwin.addSubInterface(page, FluentIcon.HOME, \"Home\")",
        "codeKind": "snippet",
        "codeTitle": "TopNavigationFluentWindow example"
      },
      {
        "id": "menu-bar",
        "name": "MenuBar / MenuBarItem",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/liber-navigation/menu-bar.png",
            "alt": "MenuBar / MenuBarItem screenshot",
            "caption": "MenuBar / MenuBarItem"
          }
        ],
        "summary": "Application-level top menu bar following Fluent Design, using RoundMenu for File, Edit, View, and other dropdown menus.",
        "api": {
          "importPath": "from fluentkit import MenuBar, MenuBarItem",
          "signature": "MenuBar(parent=None) / MenuBarItem(text, menu=None, parent=None)",
          "methods": "addMenu(text, icon=None), addAction(action), addCheckableMenu(...)",
          "signals": "Actions are triggered via RoundMenu / QAction triggered"
        },
        "keywords": "menu menubar roundmenu menu bar dropdown menu",
        "code": "from fluentkit import MenuBar, Action, FluentIcon\n\nbar = MenuBar()\nfile_menu = bar.addMenu(\"File(&F)\", FluentIcon.FOLDER)\nfile_menu.addAction(Action(FluentIcon.SAVE, \"Save\"))",
        "codeKind": "snippet",
        "codeTitle": "MenuBar / MenuBarItem example"
      }
    ]
  },
  {
    "id": "liber-command",
    "title": "Command (M3–M9 Extensions)",
    "category": "Window & Navigation",
    "topGroup": "official",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Command",
    "origin": "enhanced",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "Command bar sharing QAction, command bar variants, tool panel, and command palette.",
    "widgets": [
      {
        "id": "command-bar",
        "name": "CommandBar",
        "origin": "enhanced",
        "summary": "Fixes P1-02 and upgrades responsive overflow priority: keeps Qt QAction registration in sync with the overflow menu, avoids orphan separators, shows icons and text in wide windows, and keeps icons only or moves items into the overflow menu in narrow windows.",
        "api": {
          "importPath": "from fluentkit import CommandBar, Action, FluentIcon",
          "signature": "CommandBar(parent=None)",
          "methods": "addAction(action), addSeparator(), addHiddenAction(action), setToolButtonStyle(style), setSpacing(px)",
          "signals": "action.triggered"
        },
        "keywords": "command bar toolbar overflow action command bar priority widget",
        "code": "from fluentkit import CommandBar, Action, FluentIcon\n\nbar = CommandBar()\nbar.addAction(Action(FluentIcon.ADD, \"New\", triggered=lambda: print(\"new\")))\nbar.addAction(Action(FluentIcon.SAVE, \"Save\", triggered=lambda: print(\"save\")))\nbar.addSeparator()\nbar.addHiddenAction(Action(FluentIcon.SETTING, \"Settings\", triggered=lambda: print(\"setting\")))",
        "codeKind": "snippet",
        "codeTitle": "CommandBar example",
        "images": [
          {
            "src": "assets/en/widgets/liber-command/command-bar.png",
            "alt": "CommandBar screenshot",
            "caption": "CommandBar"
          }
        ]
      },
      {
        "id": "command-palette",
        "name": "CommandManager / CommandPalette",
        "origin": "custom",
        "summary": "Keeps menus, toolbars, shortcuts, and search palette state in sync from a single real QAction; CommandPalette supports fuzzy search, recent commands, and live enabled-state mapping.",
        "api": {
          "importPath": "from fluentkit import CommandManager, CommandPalette",
          "signature": "CommandManager(parent=None, *, maxRecent=10) / CommandPalette(commandManager=None, parent=None)",
          "methods": "registerAction(id, action, group=..., keywords=...), execute(id), openPalette(), showPalette(), executeCommand(id), executeCurrent()",
          "signals": "commandExecuted(str), recentChanged(list)"
        },
        "keywords": "command manager palette shortcut search command palette shortcut",
        "code": "from PySide6.QtGui import QAction\nfrom fluentkit import CommandManager, CommandPalette\n\nmgr = CommandManager()\nact = QAction(\"Toggle Theme\")\nact.setShortcut(\"Ctrl+T\")\nmgr.registerAction(\"theme.toggle\", act, group=\"View\", keywords=[\"theme\", \"dark\"])\npalette = CommandPalette(mgr)\npalette.showPalette()\n# Or execute directly through the manager/palette:\nmgr.execute(\"theme.toggle\")",
        "codeKind": "snippet",
        "codeTitle": "CommandManager / CommandPalette example",
        "images": [
          {
            "src": "assets/en/widgets/liber-command/command-palette.png",
            "alt": "CommandManager / CommandPalette screenshot",
            "caption": "CommandManager / CommandPalette"
          }
        ]
      },
      {
        "id": "command-bar-variants",
        "name": "Vertical / Responsive / MovableCommandBar & Views",
        "origin": "enhanced",
        "images": [
          {
            "src": "assets/en/widgets/liber-command/command-bar-variants.png",
            "alt": "Vertical / Responsive / MovableCommandBar & Views screenshot",
            "caption": "Vertical / Responsive / MovableCommandBar & Views"
          }
        ],
        "summary": "Enhanced command bar variants and View wrapper set: VerticalCommandBar / ResponsiveCommandBar / MovableCommandBar and the corresponding *CommandBarView classes.",
        "api": {
          "importPath": "from fluentkit import VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar",
          "signature": "VerticalCommandBar(parent=None) / ResponsiveCommandBar(parent=None) / MovableCommandBar(parent=None)",
          "methods": "addAction(action), addHiddenAction(action), addSeparator()",
          "signals": "Triggered via QAction triggered"
        },
        "keywords": "commandbar commandbarview vertical responsive movable command bar vertical responsive draggable",
        "code": "from fluentkit import VerticalCommandBar, ResponsiveCommandBar, MovableCommandBar, Action, FluentIcon\n\nbar = ResponsiveCommandBar()\nbar.addAction(Action(FluentIcon.ADD, \"New\"))\nbar.addAction(Action(FluentIcon.SAVE, \"Save\"))",
        "codeKind": "snippet",
        "codeTitle": "Vertical / Responsive / MovableCommandBar & Views example"
      },
      {
        "id": "tool-panel",
        "name": "VerticalToolPanel / ToolPanelViews",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/liber-command/tool-panel.png",
            "alt": "VerticalToolPanel / ToolPanelViews screenshot",
            "caption": "VerticalToolPanel / ToolPanelViews"
          }
        ],
        "summary": "Compact tool panel for drawing and editors: VerticalToolPanel, HorizontalToolPanelView, ScrollableToolPanelView, and ResponsiveToolPanelView.",
        "api": {
          "importPath": "from fluentkit import VerticalToolPanel",
          "signature": "VerticalToolPanel(parent=None)",
          "methods": "addTool(data_dict), addSeparator(), addWidget(widget)",
          "signals": "tool button clicked()"
        },
        "keywords": "tool panel vertical horizontal scrollable responsive tool panel",
        "code": "from fluentkit import VerticalToolPanel, FluentIcon\n\npanel = VerticalToolPanel()\npanel.addTool({\"icon\": FluentIcon.EDIT, \"tooltip\": \"Draw\"})\npanel.addTool({\"icon\": FluentIcon.ZOOM_IN, \"tooltip\": \"Zoom in\"})",
        "codeKind": "snippet",
        "codeTitle": "VerticalToolPanel / ToolPanelViews example"
      }
    ]
  },
  {
    "id": "liber-windows",
    "title": "Windows (M3–M9 Extensions)",
    "category": "Window & Navigation",
    "topGroup": "custom",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Windows",
    "origin": "custom",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "Drawer window, QML Hybrid window, and multi-form window framework.",
    "widgets": [
      {
        "id": "drawer-window",
        "name": "DrawerWindow / Drawer",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/liber-windows/drawer-window.png",
            "alt": "DrawerWindow / Drawer screenshot",
            "caption": "DrawerWindow / Drawer"
          }
        ],
        "summary": "Window container widget with left/right slide-out drawer panels, providing a live interactive embedded Drawer demo and a standalone DrawerWindow launch entry.",
        "api": {
          "importPath": "from fluentkit import DrawerWindow, Drawer",
          "signature": "DrawerWindow(parent=None) / Drawer(parent_container, direction)",
          "methods": "show_drawer(), hide_drawer()",
          "signals": "Inherits QWidget / FluentWindow"
        },
        "keywords": "drawer window drawer sidebar window",
        "code": "from PySide6.QtWidgets import QWidget\nfrom fluentkit import Drawer\n\ncontainer = QWidget()\ndrawer = Drawer(container, \"left\")\ndrawer.show_drawer()",
        "codeKind": "snippet",
        "codeTitle": "DrawerWindow / Drawer example"
      },
      {
        "id": "hybrid-window",
        "name": "FluentHybridWindow / HybridSplashScreen",
        "origin": "custom",
        "summary": "Desktop window framework combining a QML title bar / animated splash screen with QWidget content pages (gracefully degrades without QtQuick).",
        "api": {
          "importPath": "from fluentkit.hybrid import FluentHybridWindow, HybridSplashScreen",
          "signature": "FluentHybridWindow(parent=None) / HybridSplashScreen(parent=None)",
          "methods": "addSubInterface(...), show()",
          "signals": "Inherits QWidget"
        },
        "keywords": "hybrid qml window splash hybrid window splash screen",
        "code": "from fluentkit.hybrid import FluentHybridWindow\n\nwin = FluentHybridWindow()\nwin.resize(900, 600)\nwin.show()",
        "codeKind": "snippet",
        "codeTitle": "FluentHybridWindow / HybridSplashScreen example",
        "extraDep": "Requires QtQuick / QtQml (PySide6)",
        "images": [
          {
            "src": "assets/en/widgets/liber-windows/hybrid-window.png",
            "alt": "FluentHybridWindow / HybridSplashScreen screenshot",
            "caption": "FluentHybridWindow / HybridSplashScreen"
          }
        ]
      }
    ]
  },
  {
    "id": "liber-layout",
    "title": "Layout (M3–M9 Extensions)",
    "category": "Layout & Cards",
    "topGroup": "official",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Layout",
    "origin": "custom",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "Adaptive layout, list-details view, dock panel, and splitters.",
    "widgets": [
      {
        "id": "adaptive-layout",
        "name": "AdaptiveLayout / AdaptiveGridLayout",
        "origin": "custom",
        "summary": "Automatically adjusts column count and arrangement across wide/medium/narrow breakpoints based on container width, suited to dashboard card grids and responsive workspaces.",
        "api": {
          "importPath": "from fluentkit import AdaptiveLayout, AdaptiveGridLayout, AdaptivePanel",
          "signature": "AdaptiveGridLayout(parent=None, minItemWidth=200, maxItemWidth=None, breakpoints=None, equalRowHeight=True)",
          "methods": "addWidget(w), currentBreakpoint(), currentColumnCount(), columnCountForWidth(w)",
          "signals": "breakpointChanged(object), columnCountChanged(int)"
        },
        "keywords": "layout adaptive grid responsive adaptive responsive layout",
        "code": "from fluentkit import AdaptiveGridLayout, CardWidget\n\ngrid = AdaptiveGridLayout(minItemWidth=160, equalRowHeight=True)\nfor i in range(6):\n    grid.addWidget(CardWidget())",
        "codeKind": "snippet",
        "codeTitle": "AdaptiveLayout / AdaptiveGridLayout example",
        "images": [
          {
            "src": "assets/en/widgets/liber-layout/adaptive-layout.png",
            "alt": "AdaptiveLayout / AdaptiveGridLayout screenshot",
            "caption": "AdaptiveLayout / AdaptiveGridLayout"
          }
        ]
      },
      {
        "id": "list-details-view",
        "name": "ListDetailsView",
        "origin": "custom",
        "summary": "Classic master-detail view: shows list and details side by side on wide screens, automatically switches to single-page drill-down on narrow screens, and preserves the current selection and scroll position.",
        "api": {
          "importPath": "from fluentkit import ListDetailsView",
          "signature": "ListDetailsView(parent=None, breakpoints=None, singlePaneMaxWidth=None, listWidth=None)",
          "methods": "setListWidget(w), setDetailWidget(w), showDetail(), showList(), hasDetailOpen()",
          "signals": "breakpointChanged(object), detailOpened(object)"
        },
        "keywords": "layout list details master detail list detail master-detail",
        "code": "from PySide6.QtWidgets import QListWidget, QLabel\nfrom fluentkit import ListDetailsView\n\nview = ListDetailsView()\nview.setListWidget(QListWidget())\nview.setDetailWidget(QLabel(\"Detail content\"))",
        "codeKind": "snippet",
        "codeTitle": "ListDetailsView example",
        "images": [
          {
            "src": "assets/en/widgets/liber-layout/list-details-view.png",
            "alt": "ListDetailsView screenshot",
            "caption": "ListDetailsView"
          }
        ]
      },
      {
        "id": "fluent-dock-widget",
        "name": "FluentDockWidget",
        "origin": "custom",
        "summary": "A QDockWidget adapted to Fluent themes and design tokens, supporting four-direction docking, floating, tabbed grouping, and default layout restoration.",
        "api": {
          "importPath": "from fluentkit import FluentDockWidget",
          "signature": "FluentDockWidget(title='', parent=None, objectName=None, widget=None, useCustomTitleBar=True)",
          "methods": "setWidget(w), setFloating(bool), toggleViewAction()",
          "signals": "dockLocationChanged(area), topLevelChanged(bool)"
        },
        "keywords": "layout dock panel float dock floating workspace",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QMainWindow, QLabel\nfrom fluentkit import FluentDockWidget\n\nwin = QMainWindow()\ndock = FluentDockWidget(\"Properties\", win, objectName=\"propDock\", widget=QLabel(\"Dock content\"))\nwin.addDockWidget(Qt.RightDockWidgetArea, dock)",
        "codeKind": "snippet",
        "codeTitle": "FluentDockWidget example",
        "images": [
          {
            "src": "assets/en/widgets/liber-layout/fluent-dock-widget.png",
            "alt": "FluentDockWidget screenshot",
            "caption": "FluentDockWidget"
          }
        ]
      },
      {
        "id": "fluent-splitter",
        "name": "FluentSplitter / DragOnlySplitter",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/liber-layout/fluent-splitter.png",
            "alt": "FluentSplitter / DragOnlySplitter screenshot",
            "caption": "FluentSplitter / DragOnlySplitter"
          }
        ],
        "summary": "Custom Fluent-styled splitters: FluentSplitter supports collapse buttons and themed handles, while DragOnlySplitter provides a minimal drag-only divider.",
        "api": {
          "importPath": "from fluentkit import FluentSplitter, DragOnlySplitter",
          "signature": "FluentSplitter(orientation=Qt.Horizontal, parent=None) / DragOnlySplitter(orientation=Qt.Horizontal, parent=None)",
          "methods": "addWidget(w), setSizes(list), setOrientation(o)",
          "signals": "splitterMoved(int, int)"
        },
        "keywords": "splitter fluent dragonly layout splitter layout collapse",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QWidget\nfrom fluentkit import FluentSplitter, DragOnlySplitter\n\nsp = FluentSplitter(Qt.Horizontal)\nsp.addWidget(QWidget())\nsp.addWidget(QWidget())",
        "codeKind": "snippet",
        "codeTitle": "FluentSplitter / DragOnlySplitter example"
      }
    ]
  },
  {
    "id": "liber-feedback",
    "title": "Feedback (M3–M9 Extensions)",
    "category": "Feedback & Overlays",
    "topGroup": "official",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Feedback",
    "origin": "custom",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "State views, empty states, skeletons, status badges, tags, and status bar.",
    "widgets": [
      {
        "id": "state-feedback",
        "name": "StateView / EmptyState / Skeleton",
        "origin": "custom",
        "summary": "Unified data state container: seamlessly switches among six states — content, loading (Skeleton), empty (EmptyState), error, offline, and forbidden — with retry callbacks.",
        "api": {
          "importPath": "from fluentkit import StateView, ViewState, EmptyState, Skeleton, SkeletonShape",
          "signature": "StateView(content=None, state=ViewState.CONTENT, parent=None)",
          "methods": "setState(state), configureState(state, title=..., description=...), setRetryCallback(fn)",
          "signals": "stateChanged(object), retryRequested()"
        },
        "keywords": "feedback state empty skeleton loading error state empty skeleton retry",
        "code": "from PySide6.QtWidgets import QLabel\nfrom fluentkit import StateView, ViewState\n\nsv = StateView(content=QLabel(\"Data content\"), state=ViewState.CONTENT)\nsv.setState(ViewState.LOADING)\nsv.setState(ViewState.EMPTY)\nsv.setState(ViewState.ERROR)",
        "codeKind": "snippet",
        "codeTitle": "StateView / EmptyState / Skeleton example",
        "images": [
          {
            "src": "assets/en/widgets/liber-feedback/state-feedback.png",
            "alt": "StateView / EmptyState / Skeleton screenshot",
            "caption": "StateView / EmptyState / Skeleton"
          }
        ]
      },
      {
        "id": "status-indicators",
        "name": "StatusBadge / Tag / StatusBar",
        "origin": "custom",
        "summary": "Lightweight semantic status widgets: StatusBadge (with semantic dot color), Tag (closable/checkable), and bottom StatusBar (persistent message + temporary notifications + custom widget area).",
        "api": {
          "importPath": "from fluentkit import StatusBadge, StatusLevel, Tag, TagVariant, StatusBar",
          "signature": "StatusBadge(text='', level=StatusLevel.NEUTRAL) / Tag(text='', variant=TagVariant.NEUTRAL) / StatusBar(parent=None)",
          "methods": "setLevel(level), setVariant(v), showMessage(msg, timeoutMs), setPersistentMessage(msg), addWidget(w)",
          "signals": "tag.closed(), tag.toggled(bool)"
        },
        "keywords": "feedback badge tag statusbar status badge tag status bar",
        "code": "from fluentkit import StatusBadge, StatusLevel, Tag, TagVariant, StatusBar\n\nbadge = StatusBadge(\"Ready\", level=StatusLevel.SUCCESS, showDot=True)\ntag = Tag(\"PCD\", variant=TagVariant.INFO, closable=False)\nbar = StatusBar()\nbar.setPersistentMessage(\"Ready\")",
        "codeKind": "snippet",
        "codeTitle": "StatusBadge / Tag / StatusBar example",
        "images": [
          {
            "src": "assets/en/widgets/liber-feedback/status-indicators.png",
            "alt": "StatusBadge / Tag / StatusBar screenshot",
            "caption": "StatusBadge / Tag / StatusBar"
          }
        ]
      }
    ]
  },
  {
    "id": "liber-icons",
    "title": "Icons (M3–M9 Extensions)",
    "category": "Common & Extended Icons",
    "topGroup": "custom",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Icons",
    "origin": "custom",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "Browse the AntDesignIcon (600), DrawIcon (9), and FluentIcon icon libraries.",
    "widgets": [
      {
        "id": "extra-icons",
        "name": "AntDesignIcon / DrawIcon / FluentIcon",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/liber-icons/extra-icons.png",
            "alt": "AntDesignIcon / DrawIcon / FluentIcon screenshot",
            "caption": "AntDesignIcon / DrawIcon / FluentIcon"
          }
        ],
        "summary": "Unified icon browser: includes AntDesignIcon (600), DrawIcon (9), and FluentIcon (174), with category switching, live search, pagination, and click-to-copy enum names.",
        "api": {
          "importPath": "from fluentkit import AntDesignIcon, DrawIcon, FluentIcon",
          "signature": "AntDesignIcon.HOME / DrawIcon.LINE / FluentIcon.ADD",
          "methods": "icon(theme=Theme.AUTO), qicon(), render(painter, rect)",
          "signals": "ToolButton clicked() copies the enum name"
        },
        "keywords": "icon antdesign drawicon fluenticon icon browser search 600",
        "code": "from fluentkit import AntDesignIcon, DrawIcon, FluentIcon, ToolButton\n\nb1 = ToolButton(AntDesignIcon.HOME)\nb2 = ToolButton(DrawIcon.LINE)\nb3 = ToolButton(FluentIcon.ADD)",
        "codeKind": "snippet",
        "codeTitle": "AntDesignIcon / DrawIcon / FluentIcon example"
      }
    ]
  },
  {
    "id": "liber-drawing",
    "title": "Drawing (M3–M9 Extensions)",
    "category": "Charts & Drawing",
    "topGroup": "custom",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Drawing",
    "origin": "custom",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "3D scene viewer, layer and property linkage, view aids, measurement, and Vispy 2D/3D/drawing.",
    "widgets": [
      {
        "id": "scene-viewer-page",
        "name": "3D File Viewer (Composite Page)",
        "origin": "custom",
        "summary": "Complete engineering workspace composition: CommandBar + LayerPanel + VispySceneView (automatic fallback without vispy) + AxisIndicator / ViewCube / ScaleBar + MeasureTool + ScenePropertyPanel in a three-pane linked layout.",
        "api": {
          "importPath": "from examples.liber_gallery.pages.scene_viewer_page import SceneViewerPage",
          "signature": "SceneViewerPage(parent=None, *, autoLoadSamples=True)",
          "methods": "loadAllSamples(), resetSelectedMaterial(), runDemoMeasure(), cleanup()",
          "signals": "layersChanged, layerSelectionChanged(str)"
        },
        "keywords": "drawing 3d vispy scene viewer layer property measure 3d viewer composite page",
        "code": "from examples.liber_gallery.pages.scene_viewer_page import SceneViewerPage\n\nviewer = SceneViewerPage(autoLoadSamples=True)\nviewer.show()",
        "codeKind": "snippet",
        "codeTitle": "3D File Viewer (Composite Page) example",
        "extraDep": "Optional numpy / vispy / Pillow",
        "images": [
          {
            "src": "assets/en/widgets/liber-drawing/scene-viewer-page.png",
            "alt": "3D File Viewer (Composite Page) screenshot",
            "caption": "3D File Viewer (Composite Page)"
          }
        ]
      },
      {
        "id": "scene-property-panel",
        "name": "ScenePropertyPanel / ScenePropertyBinder",
        "origin": "custom",
        "summary": "3D layer property inspector based on PropertyGrid: displays source, format, axis transform, status warnings, world bounding box, and dimensions as read-only; editable visibility, coloring mode, solid color, point size, and position/rotation/scale write back immediately and update the bounding box.",
        "api": {
          "importPath": "from fluentkit import ScenePropertyPanel, ScenePropertyBinder",
          "signature": "ScenePropertyPanel(scene=None, parent=None, *, showSearch=True)",
          "methods": "bindScene(scene), unbind_scene(), activeLayerId(), refresh(), resetTransform(), resetMaterial(), fitActiveLayer(), shutdown()",
          "signals": "boundLayerChanged(str), propertyApplied(str, str, object)"
        },
        "keywords": "drawing vispy property inspector transform bounds property panel linkage transform bounding box",
        "code": "from fluentkit import VispySceneView, ScenePropertyPanel\n\nscene = VispySceneView()\npanel = ScenePropertyPanel(scene)\npanel.propertyApplied.connect(lambda lid, key, val: print(lid, key, val))",
        "codeKind": "snippet",
        "codeTitle": "ScenePropertyPanel / ScenePropertyBinder example",
        "extraDep": "Optional numpy / vispy",
        "images": [
          {
            "src": "assets/en/widgets/liber-drawing/scene-property-panel.png",
            "alt": "ScenePropertyPanel / ScenePropertyBinder screenshot",
            "caption": "ScenePropertyPanel / ScenePropertyBinder"
          }
        ]
      },
      {
        "id": "scene-overlays-measure",
        "name": "LayerPanel / View Aids / Measure Tool",
        "origin": "custom",
        "summary": "Layer list bidirectionally synced with VispySceneView, axis indicator AxisIndicator, view cube ViewCube, scale bar ScaleBar, and measure tool MeasureTool.",
        "api": {
          "importPath": "from fluentkit import LayerPanel, AxisIndicator, ViewCube, ScaleBar, MeasureTool",
          "signature": "LayerPanel(scene, parent=None) / AxisIndicator(scene) / ViewCube(scene) / ScaleBar(scene, unit='m') / MeasureTool(scene, unit='m')",
          "methods": "measureTool.add_point((x, y, z)), measureTool.clear(), layerPanel.unbind_scene()",
          "signals": "measureTool.measurementChanged(dict)"
        },
        "keywords": "drawing vispy layer axis viewcube scalebar measure layer view scale bar measure distance",
        "code": "from fluentkit import VispySceneView, AxisIndicator, ViewCube, ScaleBar, MeasureTool\n\nscene = VispySceneView()\naxis = AxisIndicator(scene)\ncube = ViewCube(scene)\nscale = ScaleBar(scene, unit=\"m\")\nmeasure = MeasureTool(scene, unit=\"m\")\nmeasure.add_point((0, 0, 0))\nmeasure.add_point((3, 4, 0))",
        "codeKind": "snippet",
        "codeTitle": "LayerPanel / View Aids / Measure Tool example",
        "extraDep": "Optional numpy / vispy",
        "images": [
          {
            "src": "assets/en/widgets/liber-drawing/scene-overlays-measure.png",
            "alt": "LayerPanel / View Aids / Measure Tool screenshot",
            "caption": "LayerPanel / View Aids / Measure Tool"
          }
        ]
      },
      {
        "id": "vispy-2d-3d-drawing",
        "name": "VispyWidget2D / 3D / DrawingView / DrawingViewWorkbench / InteractiveDrawingWidget",
        "origin": "custom",
        "summary": "Basic Vispy 2D/3D plotting and interactive canvas suite, presented in aggregated tabs: 2D line plot, 3D viewport, DrawingViewWorkbench (including the functional zone Z tool, drawing from scratch on a blank canvas, automatic path station creation/constraint validation with forward/reverse/bidirectional directions, and live camera sync), DrawingView, and InteractiveDrawingWidget.",
        "api": {
          "importPath": "from fluentkit import VispyWidget2D, VispyWidget3D, DrawingView, InteractiveDrawingWidget",
          "signature": "VispyWidget2D(parent=None) / VispyWidget3D(parent=None, camera_mode='turntable') / DrawingViewWorkbench(parent=None, *, blank=False) / DrawingView(parent=None, scale_factor=0.05, grid_size=5000.0, grid_spacing=1.0, legacy_defaults=False) / InteractiveDrawingWidget(parent=None, scale_factor=1.0, origin_offset=(0.0, 0.0), grid_size=100.0, grid_spacing=10.0, show_coord_label=True)",
          "methods": "add_line(pos, color='white', width=1.0), add_polygon(pos, color='white', border_color=None), addRectangle(pos, size, style=None), addCircle(center, radius, style=None), addStation(x, y, name=''), addPath(start_station_id, end_station_id, direction='forward'), setPathDirection(path_id, direction), getPathDirection(path_id), setCoordLabelVisible(visible), isCoordLabelVisible()",
          "signals": "VispyWidget2D/3D: visualAdded(str), visualRemoved(str); InteractiveDrawingWidget: primitiveAdded(str), primitiveRemoved(str), selectionChanged(list), interactionModeChanged(InteractionMode), primitiveMoved(list, float, float), changeSetCommitted(object), constraintConflict(object), deleteBlocked(object)"
        },
        "keywords": "vispy 2d 3d drawing workbench blank zone station path direction camera interactive canvas drawing canvas workbench blank canvas functional zone station path direction interactive",
        "code": "import numpy as np\nfrom fluentkit import VispyWidget2D\n\nw2d = VispyWidget2D()\nxs = np.linspace(0, 10, 100)\nw2d.add_line(np.column_stack([xs, np.sin(xs)]), color=\"#009faa\", width=2.0)",
        "codeKind": "snippet",
        "codeTitle": "VispyWidget2D / 3D / DrawingView / DrawingViewWorkbench / InteractiveDrawingWidget example",
        "extraDep": "Requires numpy + vispy (pip install -e \".[full]\")",
        "images": [
          {
            "src": "assets/en/widgets/liber-drawing/vispy-2d-3d-drawing.png",
            "alt": "VispyWidget2D / 3D / DrawingView / DrawingViewWorkbench / InteractiveDrawingWidget screenshot",
            "caption": "VispyWidget2D / 3D / DrawingView / DrawingViewWorkbench / InteractiveDrawingWidget"
          }
        ]
      }
    ]
  },
  {
    "id": "liber-charts",
    "title": "Charts (M3–M9 Extensions)",
    "category": "Charts & Drawing",
    "topGroup": "custom",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: Charts",
    "origin": "custom",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "ECharts visualization and chart manager (graceful notice when dependencies are missing).",
    "widgets": [
      {
        "id": "echarts-chart",
        "name": "EChartsWidget / ChartManager",
        "origin": "custom",
        "summary": "ECharts chart widget and unified lifecycle manager ChartManager based on QtWebEngine (PySide6-Addons) (P2-01 unregister signal leak fixed); automatically shows a graceful fallback notice when WebEngine is missing or in offscreen environments.",
        "api": {
          "importPath": "from fluentkit.components.charts import EChartsWidget, ChartManager",
          "signature": "EChartsWidget(parent) / ChartManager()",
          "methods": "setOption(opt), register_chart(id, chart, config, update_callback=None), update_chart(id, new_config), unregister_chart(id), reload_chart(id), get_chart_config(id)",
          "signals": "chartClicked(dict), pageReloaded(), chartReloaded(), dataUpdated(dict)"
        },
        "keywords": "charts echarts webengine chartmanager echartswidgetstrict chart visualization",
        "code": "# Requires optional dependencies: PySide6-Addons (provides QtWebEngine) and numpy\nfrom PySide6.QtWidgets import QVBoxLayout, QWidget\nfrom fluentkit.components.charts import EChartsWidget, ChartManager\n\nconfig = {\n    \"title\": {\"text\": \"Sample Bar Chart\"},\n    \"tooltip\": {\"trigger\": \"axis\"},\n    \"xAxis\": {\"type\": \"category\", \"data\": [\"M3\", \"M4\", \"M5\", \"M6\", \"M7\", \"M8\", \"M9\"]},\n    \"yAxis\": {\"type\": \"value\"},\n    \"series\": [{\"name\": \"Use cases\", \"type\": \"bar\", \"data\": [52, 70, 90, 103, 118, 122, 134]}],\n}\n\nhost = QWidget()\nlayout = QVBoxLayout(host)\n# EChartsWidget requires a valid QWidget parent (framelesskit calls parent.window())\nchart = EChartsWidget(host)\nlayout.addWidget(chart)\n\nmanager = ChartManager(host)\nmanager.register_chart(\"demo\", chart, config)\nchart.setOption(config)\n\nhost.resize(800, 500)\nhost.show()",
        "codeKind": "snippet",
        "codeTitle": "EChartsWidget / ChartManager example",
        "extraDep": "Optional PySide6-Addons (QtWebEngine) / numpy",
        "images": [
          {
            "src": "assets/en/widgets/liber-charts/echarts-chart.png",
            "alt": "EChartsWidget / ChartManager screenshot",
            "caption": "EChartsWidget / ChartManager"
          }
        ]
      }
    ]
  },
  {
    "id": "liber-ai",
    "title": "AI (M3–M9 Extensions)",
    "category": "Chat & AI",
    "topGroup": "custom",
    "module": "examples.liber_gallery.catalog",
    "importHint": "python examples/liber_gallery/main.py  # Category: AI",
    "origin": "custom",
    "callout": {
      "type": "info",
      "text": "This page collects Liber's new and enhanced components, all importable from `fluentkit` or the corresponding subpackage. The unified desktop Gallery navigates by 13 functional categories and widget-level entries, and is compatible with 53 original demos (17 official + 5 enhanced + 31 custom) plus the M14–M16 extension entries. For the release changelog, see [Release Notes](#/changelog)."
    },
    "lead": "Native streaming AI assistant, WebEngine streaming chat, native chat, tool calls, diffs, approvals, and citations.",
    "widgets": [
      {
        "id": "assistant-panel",
        "name": "AssistantPanel (Simulated Streaming)",
        "origin": "custom",
        "summary": "Native desktop AI assistant panel with no WebEngine dependency: built-in suggestion cards, message stream, streaming output/stop/failure retry, code block copy, and citation clicks.",
        "api": {
          "importPath": "from fluentkit import AssistantPanel, SuggestionItem, CitationItem",
          "signature": "AssistantPanel(parent=None, *, title='AI Assistant', suggestions=(), shortcutMode=SendShortcutMode.ENTER)",
          "methods": "beginStream(prompt=...), appendStream(delta, msg_id=...), endStream(msg_id=...), addToolCall(...), addDiff(...), addApproval(...)",
          "signals": "sendRequested(str), stopRequested(), retryRequested(str), citationClicked(object)"
        },
        "keywords": "ai assistant streaming chat assistant streaming chat",
        "code": "from fluentkit import AssistantPanel, SuggestionItem\n\npanel = AssistantPanel(\n    title=\"AI Assistant (Simulated)\",\n    suggestions=[SuggestionItem(\"Explain Code\", \"Analyze the currently selected module\", \"Please explain ScenePropertyPanel\")],\n)\nmsg_id = panel.beginStream(prompt=\"Please explain ScenePropertyPanel\")\npanel.appendStream(\"It links PropertyGrid and VispySceneView bidirectionally.\", msg_id=msg_id)\npanel.endStream(msg_id=msg_id)",
        "codeKind": "snippet",
        "codeTitle": "AssistantPanel (Simulated Streaming) example",
        "images": [
          {
            "src": "assets/en/widgets/liber-ai/assistant-panel.png",
            "alt": "AssistantPanel (Simulated Streaming) screenshot",
            "caption": "AssistantPanel (Simulated Streaming)"
          }
        ]
      },
      {
        "id": "ai-cards-diff",
        "name": "ToolCallCard / DiffView / ApprovalCard / CitationView",
        "origin": "custom",
        "summary": "Complete AI collaboration card family: tool call status card, unified/side-by-side code diff view, human approval card, and citation source list.",
        "api": {
          "importPath": "from fluentkit import ToolCallCard, DiffView, ApprovalCard, CitationView, CitationItem",
          "signature": "ToolCallCard(toolName, status=...) / DiffView(diff_text='', mode=DiffViewMode.UNIFIED) / ApprovalCard(title, description='') / CitationView(citations=())",
          "methods": "toolCard.setStatus(st), diffView.setViewMode(mode), approvalCard.approve(), approvalCard.reject()",
          "signals": "approvalCard.decided(object, str), approvalCard.approved(), approvalCard.rejected(), citationView.citationActivated(int)"
        },
        "keywords": "ai toolcall diff approval citation tool call diff approval citation",
        "code": "from fluentkit import ToolCallCard, ToolCallStatus, DiffView, DiffViewMode, ApprovalCard, CitationView, CitationItem\n\ntool = ToolCallCard(\"read_asset\", status=ToolCallStatus.SUCCEEDED, durationMs=18)\ndiff_text = (\n    \"--- a/config.py\\n\"\n    \"+++ b/config.py\\n\"\n    \"@@ -1,2 +1,2 @@\\n\"\n    \"-old_value = 1\\n\"\n    \"+new_value = 2\\n\"\n)\ndiff = DiffView(diff_text, mode=DiffViewMode.UNIFIED)\napproval = ApprovalCard(\"Apply patch\", \"Will modify 1 file\", diff=diff_text)\ncites = CitationView([CitationItem(1, \"Planning Document\", \"docs/项目分析与开发规划.md\")])",
        "codeKind": "snippet",
        "codeTitle": "ToolCallCard / DiffView / ApprovalCard / CitationView example",
        "images": [
          {
            "src": "assets/en/widgets/liber-ai/ai-cards-diff.png",
            "alt": "ToolCallCard / DiffView / ApprovalCard / CitationView screenshot",
            "caption": "ToolCallCard / DiffView / ApprovalCard / CitationView"
          }
        ]
      },
      {
        "id": "chat-streaming-web",
        "name": "StreamingChatView (WebEngine)",
        "origin": "custom",
        "summary": "QtWebEngine-based streaming chat view (Markdown / KaTeX / code highlighting), degrading safely or mounting manually in offscreen or no-WebEngine environments.",
        "api": {
          "importPath": "from fluentkit.components.chat_web import StreamingChatView",
          "signature": "StreamingChatView(parent=None)",
          "methods": "appendMessage(...), beginStream(...), appendStream(...), endStream(...), clear()",
          "signals": "actionRequested, copyRequested"
        },
        "keywords": "chat streaming webengine markdown katex streaming chat",
        "code": "from PySide6.QtWidgets import QWidget, QVBoxLayout\nfrom fluentkit.components.chat_web import StreamingChatView\n\nhost = QWidget()\nview = StreamingChatView(host)\nQVBoxLayout(host).addWidget(view)\nview.appendMessage(\"user\", \"Hello\")",
        "codeKind": "snippet",
        "codeTitle": "StreamingChatView (WebEngine) example",
        "extraDep": "Requires QtWebEngine (from PySide6-Addons)",
        "images": [
          {
            "src": "assets/en/widgets/liber-ai/chat-streaming-web.png",
            "alt": "StreamingChatView (WebEngine) screenshot",
            "caption": "StreamingChatView (WebEngine)"
          }
        ]
      },
      {
        "id": "chat-native",
        "name": "ChatConversationView / ChatMessageWidget / CodeBlockWidget / ChatBubble",
        "origin": "custom",
        "images": [
          {
            "src": "assets/en/widgets/liber-ai/chat-native.png",
            "alt": "ChatConversationView / ChatMessageWidget / CodeBlockWidget / ChatBubble screenshot",
            "caption": "ChatConversationView / ChatMessageWidget / CodeBlockWidget / ChatBubble"
          }
        ],
        "summary": "Pure Qt native chat widget family (zero WebEngine dependency): multi-turn message stream, message bubbles, and syntax-highlighted code blocks.",
        "api": {
          "importPath": "from fluentkit import ChatConversationView, ChatMessageWidget, CodeBlockWidget, ChatBubble, ChatRole",
          "signature": "ChatConversationView(parent=None) / CodeBlockWidget(language='', code='', parent=None) / ChatBubble(role, parent=None)",
          "methods": "addMessage(role, text_or_segments, avatar=None, show_actions=False)",
          "signals": "Code block copy and action callbacks"
        },
        "keywords": "chat native conversation bubble codeblock native chat bubble code block",
        "code": "from fluentkit import ChatConversationView, ChatRole\n\nconv = ChatConversationView()\nconv.addMessage(ChatRole.USER, \"Hello, native chat demo\")\nconv.addMessage(ChatRole.ASSISTANT, \"Rendered a pure Qt chat message.\")",
        "codeKind": "snippet",
        "codeTitle": "ChatConversationView / ChatMessageWidget / CodeBlockWidget / ChatBubble example"
      }
    ]
  }
];
