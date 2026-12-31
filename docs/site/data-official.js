window.DOCS_OFFICIAL = [
  {
    "id": "buttons",
    "title": "按钮",
    "category": "基本输入",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.button",
    "importHint": "from fluentkit import PushButton, PrimaryPushButton, ...",
    "origin": "official",
    "lead": "提供全部面向用户的按钮变体（对应 `button.py` 的 26 个导出，其中 `ToggleButton` 与 `SplitWidgetBase` 为内部基类）。每个常用控件均可由类名锚点直达并查看对应预览图。",
    "widgetGroups": [
      {
        "title": "普通按钮",
        "widgets": [
          {
            "id": "PushButton",
            "name": "PushButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-push.png",
                "alt": "PushButton 文字与带图标样式",
                "caption": "PushButton：无图标 / 带图标"
              }
            ],
            "summary": "用于显示文本（可选前置图标）的标准 Fluent 按钮，接口兼容 `QPushButton`。",
            "difference": "相比 `PrimaryPushButton` 视觉权重更低，适合次要操作；纯图标场景请使用 `ToolButton`。",
            "api": {
              "importPath": "from fluentkit import PushButton, FluentIcon",
              "signature": "PushButton(icon, text, parent=None) | PushButton(text, parent=None)",
              "methods": "`setIcon(icon)`、`setText(text)`、`setIconSize(size)`",
              "signals": "继承 `QPushButton.clicked`",
              "scenes": "对话框次要按钮、表单辅助操作"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PushButton, FluentIcon\n\nbtn_text = PushButton(\"Standard push button\")\nbtn_icon = PushButton(FluentIcon.FOLDER, \"With icon\")"
          },
          {
            "id": "ToolButton",
            "name": "ToolButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-tool.png",
                "alt": "ToolButton 纯图标按钮",
                "caption": "ToolButton：纯图标紧凑按钮"
              }
            ],
            "summary": "仅显示图标的紧凑型按钮，适合工具栏、卡片右上角或表格操作列。",
            "difference": "默认不显示文字，宽高更小；突出核心动作请改用 `PrimaryToolButton`。",
            "api": {
              "importPath": "from fluentkit import ToolButton, FluentIcon",
              "signature": "ToolButton(icon, parent=None)",
              "methods": "`setIcon(icon)`、`setIconSize(QSize)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import ToolButton, FluentIcon\n\nbtn = ToolButton(FluentIcon.SETTING)"
          },
          {
            "id": "PrimaryPushButton",
            "name": "PrimaryPushButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-primary-push.png",
                "alt": "PrimaryPushButton 主题强调色按钮",
                "caption": "PrimaryPushButton：强调色主操作按钮"
              }
            ],
            "summary": "使用主题强调色填充的主操作按钮，自动跟随 `setThemeColor()` 联动。",
            "difference": "同一操作区通常只放 1 个主按钮，用于引导核心操作（提交、保存、运行）。",
            "api": {
              "importPath": "from fluentkit import PrimaryPushButton, FluentIcon",
              "signature": "PrimaryPushButton(icon, text, parent=None) | PrimaryPushButton(text, parent=None)"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PrimaryPushButton, FluentIcon\n\nbtn = PrimaryPushButton(FluentIcon.UPDATE, \"Accent button with icon\")"
          },
          {
            "id": "PrimaryToolButton",
            "name": "PrimaryToolButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-primary-tool.png",
                "alt": "PrimaryToolButton 强调色纯图标按钮",
                "caption": "PrimaryToolButton：强调色纯图标按钮"
              }
            ],
            "summary": "只用于显示图标的强调色按钮，使用方式与 `QToolButton` 相同，当你想突出某项图标操作时使用。",
            "api": {
              "importPath": "from fluentkit import PrimaryToolButton, FluentIcon",
              "signature": "PrimaryToolButton(icon, parent=None)"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtGui import QIcon\nfrom fluentkit import PrimaryToolButton, FluentIcon\n\nb1 = PrimaryToolButton(FluentIcon.SETTING)\nb2 = PrimaryToolButton(QIcon(\"/path/to/icon.png\"))"
          },
          {
            "id": "TransparentPushButton",
            "name": "TransparentPushButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-transparent-push.png",
                "alt": "TransparentPushButton 透明按钮",
                "caption": "TransparentPushButton：无边框透明按钮"
              }
            ],
            "summary": "默认无边框无底色、悬停时浮现柔和背景的文本/图标按钮，使用方式与 `QPushButton` 相同。",
            "api": {
              "importPath": "from fluentkit import TransparentPushButton, FluentIcon",
              "signature": "TransparentPushButton(icon, text, parent=None) | TransparentPushButton(text, parent=None)"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TransparentPushButton, FluentIcon\n\nb1 = TransparentPushButton(\"Transparent push button\")\nb2 = TransparentPushButton(FluentIcon.BOOK_SHELF, \"Transparent with icon\")"
          },
          {
            "id": "TransparentToolButton",
            "name": "TransparentToolButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-transparent-tool.png",
                "alt": "TransparentToolButton 透明纯图标按钮",
                "caption": "TransparentToolButton：标题栏与操作条常用"
              }
            ],
            "summary": "透明背景的纯图标按钮，广泛用于标题栏、消息操作栏与轻量工具条。",
            "api": {
              "importPath": "from fluentkit import TransparentToolButton, FluentIcon",
              "signature": "TransparentToolButton(icon, parent=None)"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TransparentToolButton, FluentIcon\n\nmore_btn = TransparentToolButton(FluentIcon.MORE)"
          },
          {
            "id": "HyperlinkButton",
            "name": "HyperlinkButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-hyperlink.png",
                "alt": "HyperlinkButton 超链接按钮",
                "caption": "HyperlinkButton：文字 / 带图标超链接按钮"
              }
            ],
            "summary": "强调色文字超链接按钮，点击后默认用系统浏览器打开目标 URL。",
            "difference": "内嵌于正文行内时推荐使用 `HyperlinkLabel`；独立动作区使用 `HyperlinkButton`。",
            "api": {
              "importPath": "from fluentkit import HyperlinkButton, FluentIcon",
              "signature": "HyperlinkButton(url: str, text: str, parent=None, icon=None)",
              "methods": "`setUrl(url)`、`getUrl()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import HyperlinkButton, FluentIcon\n\nlink = HyperlinkButton(\n    \"https://github.com/liberalchang/PySide6-Fluent-Kit\",\n    \"GitHub 仓库\",\n    icon=FluentIcon.LINK\n)"
          }
        ]
      },
      {
        "title": "状态开关与胶囊按钮",
        "widgets": [
          {
            "id": "TogglePushButton",
            "name": "TogglePushButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-toggle.png",
                "alt": "Toggle 切换按钮系列",
                "caption": "含 TogglePushButton / ToggleToolButton / TransparentToggle 变体"
              }
            ],
            "summary": "可保持按下/选中状态的切换按钮，选中态以主题强调色呈现。",
            "api": {
              "importPath": "from fluentkit import TogglePushButton, FluentIcon",
              "methods": "`setChecked(bool)`、`isChecked()`",
              "signals": "`toggled(bool)`、`clicked(bool)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TogglePushButton, FluentIcon\n\npin = TogglePushButton(FluentIcon.SEND, \"Checked\")\npin.setChecked(True)",
            "aliases": [
              "ToggleButton"
            ],
            "notes": [
              "`ToggleButton` 为 `TogglePushButton` 的公开别名（`fluentkit.ToggleButton is fluentkit.TogglePushButton` 为 `True`），可直接搜索直达。"
            ]
          },
          {
            "id": "ToggleToolButton",
            "name": "ToggleToolButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-toggle.png",
                "alt": "ToggleToolButton 选中状态预览",
                "caption": "共用 Toggle 系列图：左 3 心形为 ToggleToolButton"
              }
            ],
            "summary": "纯图标切换按钮，适合收藏、静音、锁定等布尔工具状态。",
            "api": {
              "importPath": "from fluentkit import ToggleToolButton, FluentIcon",
              "signals": "`toggled(bool)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import ToggleToolButton, FluentIcon\n\nfav = ToggleToolButton(FluentIcon.HEART)\nfav.setChecked(True)"
          },
          {
            "id": "TransparentTogglePushButton",
            "name": "TransparentTogglePushButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-toggle.png",
                "alt": "TransparentTogglePushButton 透明切换按钮",
                "caption": "共用 Toggle 系列图：左 4 Pin 为 TransparentTogglePushButton"
              }
            ],
            "summary": "未选中时完全透明、选中后高亮的文本/图标切换按钮。",
            "api": {
              "importPath": "from fluentkit import TransparentTogglePushButton, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TransparentTogglePushButton, FluentIcon\n\nbtn = TransparentTogglePushButton(FluentIcon.PIN, \"Pin\")\nbtn.setChecked(True)"
          },
          {
            "id": "TransparentToggleToolButton",
            "name": "TransparentToggleToolButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-toggle.png",
                "alt": "TransparentToggleToolButton 预览",
                "caption": "共用 Toggle 系列图：最右 Flag 为 TransparentToggleToolButton"
              }
            ],
            "summary": "透明背景的纯图标切换按钮，适合编辑器或画布轻量工具栏。",
            "api": {
              "importPath": "from fluentkit import TransparentToggleToolButton, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TransparentToggleToolButton, FluentIcon\n\nflag = TransparentToggleToolButton(FluentIcon.FLAG)\nflag.setChecked(True)"
          },
          {
            "id": "PillPushButton",
            "name": "PillPushButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-pill.png",
                "alt": "PillPushButton 与 PillToolButton 胶囊按钮",
                "caption": "PillPushButton（选中 / 未选中）与 PillToolButton"
              }
            ],
            "summary": "完全圆角（胶囊形）切换按钮，适合筛选标签与 Chip 组。",
            "api": {
              "importPath": "from fluentkit import PillPushButton, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PillPushButton, FluentIcon\n\ntag = PillPushButton(FluentIcon.TAG, \"Pill active\")\ntag.setChecked(True)"
          },
          {
            "id": "PillToolButton",
            "name": "PillToolButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-pill.png",
                "alt": "PillToolButton 胶囊图标按钮",
                "caption": "共用 Pill 系列图：右侧筛选图标为 PillToolButton"
              }
            ],
            "summary": "圆形胶囊图标切换按钮。",
            "api": {
              "importPath": "from fluentkit import PillToolButton, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PillToolButton, FluentIcon\n\nfilt = PillToolButton(FluentIcon.FILTER)\nfilt.setChecked(True)"
          }
        ]
      },
      {
        "title": "下拉、拆分与单选按钮",
        "widgets": [
          {
            "id": "DropDownPushButton",
            "name": "DropDownPushButton",
            "aliases": [
              "PrimaryDropDownPushButton",
              "TransparentDropDownPushButton"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-dropdown.png",
                "alt": "DropDown 按钮全变体预览",
                "caption": "从左至右：DropDownPushButton / Primary / Transparent / DropDownToolButton / PrimaryDropDownToolButton"
              }
            ],
            "summary": "点击按钮任意位置即弹出关联 `RoundMenu`。同族提供 `PrimaryDropDownPushButton` 与 `TransparentDropDownPushButton`。",
            "api": {
              "importPath": "from fluentkit import DropDownPushButton, PrimaryDropDownPushButton, TransparentDropDownPushButton, RoundMenu, Action, FluentIcon",
              "methods": "`setMenu(menu)`、`menu()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import DropDownPushButton, RoundMenu, Action, FluentIcon\n\nmenu = RoundMenu()\nmenu.addAction(Action(FluentIcon.SEND, \"Send\"))\nmenu.addAction(Action(FluentIcon.SAVE, \"Save\"))\n\ndd = DropDownPushButton(FluentIcon.MAIL, \"DropDown\")\ndd.setMenu(menu)"
          },
          {
            "id": "DropDownToolButton",
            "name": "DropDownToolButton",
            "aliases": [
              "PrimaryDropDownToolButton",
              "TransparentDropDownToolButton"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-dropdown.png",
                "alt": "DropDownToolButton 图标下拉按钮",
                "caption": "共用 DropDown 图：右二与最右为 ToolButton 变体"
              }
            ],
            "summary": "纯图标下拉按钮。同族提供 `PrimaryDropDownToolButton` 与 `TransparentDropDownToolButton`。",
            "api": {
              "importPath": "from fluentkit import DropDownToolButton, PrimaryDropDownToolButton, TransparentDropDownToolButton, RoundMenu, Action, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import DropDownToolButton, RoundMenu, Action, FluentIcon\n\nmenu = RoundMenu()\nmenu.addAction(Action(FluentIcon.SETTING, \"选项\"))\nbtn = DropDownToolButton(FluentIcon.SETTING)\nbtn.setMenu(menu)"
          },
          {
            "id": "SplitPushButton",
            "name": "SplitPushButton",
            "aliases": [
              "PrimarySplitPushButton"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-split.png",
                "alt": "Split 拆分按钮全变体预览",
                "caption": "从左至右：SplitPushButton / PrimarySplitPushButton / SplitToolButton / PrimarySplitToolButton"
              }
            ],
            "summary": "左侧主区域直接执行默认动作，右侧箭头展开浮层或菜单（`setFlyout()`）。另有主色变体 `PrimarySplitPushButton`。",
            "api": {
              "importPath": "from fluentkit import SplitPushButton, PrimarySplitPushButton, RoundMenu, Action, FluentIcon",
              "methods": "`setFlyout(flyout_or_menu)`",
              "signals": "`clicked()`（左侧主区域）"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PrimarySplitPushButton, RoundMenu, Action, FluentIcon\n\nmenu = RoundMenu()\nmenu.addAction(Action(FluentIcon.SAVE_AS, \"另存为\"))\n\nsplit = PrimarySplitPushButton(FluentIcon.SAVE, \"保存\")\nsplit.setFlyout(menu)"
          },
          {
            "id": "SplitToolButton",
            "name": "SplitToolButton",
            "aliases": [
              "PrimarySplitToolButton"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-split.png",
                "alt": "SplitToolButton 图标拆分按钮",
                "caption": "共用 Split 图：右侧两个为 SplitToolButton / PrimarySplitToolButton"
              }
            ],
            "summary": "纯图标拆分按钮，另有主色强调变体 `PrimarySplitToolButton`。",
            "api": {
              "importPath": "from fluentkit import SplitToolButton, PrimarySplitToolButton"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import SplitToolButton, RoundMenu, Action, FluentIcon\n\nmenu = RoundMenu()\nmenu.addAction(Action(FluentIcon.EDIT, \"重命名\"))\nsp = SplitToolButton(FluentIcon.EDIT)\nsp.setFlyout(menu)"
          },
          {
            "id": "RadioButton",
            "name": "RadioButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/btn-radio.png",
                "alt": "RadioButton 互斥单选按钮预览",
                "caption": "RadioButton：同一容器内互斥单选"
              }
            ],
            "summary": "互斥单选按钮，同一父容器（或同一 `QButtonGroup`）内仅允许选中一项。",
            "api": {
              "importPath": "from fluentkit import RadioButton",
              "signature": "RadioButton(text: str=\"\", parent=None)",
              "signals": "`toggled(bool)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import RadioButton\n\nr1 = RadioButton(\"Option A\")\nr2 = RadioButton(\"Option B\")\nr1.setChecked(True)"
          }
        ]
      },
      {
        "title": "扩展控件（PRO 对标）",
        "widgets": [
          {
            "id": "FilledPushButton",
            "name": "FilledPushButton",
            "origin": "custom",
            "summary": "填充按钮。可通过 `from fluentkit import FilledPushButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import FilledPushButton",
              "signature": "FilledPushButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`, `setFillColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "FilledPushButton 示例",
            "code": "from fluentkit import FilledPushButton\n\nwidget = FilledPushButton(\"保存\")",
            "images": [
              {
                "src": "assets/widgets/buttons/FilledPushButton.png",
                "alt": "FilledPushButton 控件截图",
                "caption": "FilledPushButton"
              }
            ]
          },
          {
            "id": "FilledToolButton",
            "name": "FilledToolButton",
            "origin": "custom",
            "summary": "填充工具按钮。可通过 `from fluentkit import FilledToolButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import FilledToolButton",
              "signature": "FilledToolButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`, `setFillColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "FilledToolButton 示例",
            "code": "from fluentkit import FilledToolButton, FluentIcon\n\nwidget = FilledToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/widgets/buttons/FilledToolButton.png",
                "alt": "FilledToolButton 控件截图",
                "caption": "FilledToolButton"
              }
            ]
          },
          {
            "id": "OutlinedPushButton",
            "name": "OutlinedPushButton",
            "origin": "custom",
            "summary": "描边按钮。可通过 `from fluentkit import OutlinedPushButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import OutlinedPushButton",
              "signature": "OutlinedPushButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`, `setOutlineColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "OutlinedPushButton 示例",
            "code": "from fluentkit import OutlinedPushButton\n\nwidget = OutlinedPushButton(\"保存\")",
            "images": [
              {
                "src": "assets/widgets/buttons/OutlinedPushButton.png",
                "alt": "OutlinedPushButton 控件截图",
                "caption": "OutlinedPushButton"
              }
            ]
          },
          {
            "id": "OutlinedToolButton",
            "name": "OutlinedToolButton",
            "origin": "custom",
            "summary": "描边工具按钮。可通过 `from fluentkit import OutlinedToolButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import OutlinedToolButton",
              "signature": "OutlinedToolButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`, `setOutlineColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "OutlinedToolButton 示例",
            "code": "from fluentkit import OutlinedToolButton, FluentIcon\n\nwidget = OutlinedToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/widgets/buttons/OutlinedToolButton.png",
                "alt": "OutlinedToolButton 控件截图",
                "caption": "OutlinedToolButton"
              }
            ]
          },
          {
            "id": "TextPushButton",
            "name": "TextPushButton",
            "origin": "custom",
            "summary": "文本按钮。可通过 `from fluentkit import TextPushButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import TextPushButton",
              "signature": "TextPushButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TextPushButton 示例",
            "code": "from fluentkit import TextPushButton\n\nwidget = TextPushButton(\"保存\")",
            "images": [
              {
                "src": "assets/widgets/buttons/TextPushButton.png",
                "alt": "TextPushButton 控件截图",
                "caption": "TextPushButton"
              }
            ]
          },
          {
            "id": "TextToolButton",
            "name": "TextToolButton",
            "origin": "custom",
            "summary": "文本工具按钮。可通过 `from fluentkit import TextToolButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import TextToolButton",
              "signature": "TextToolButton(parent=None)",
              "methods": "`setVariant`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TextToolButton 示例",
            "code": "from fluentkit import TextToolButton, FluentIcon\n\nwidget = TextToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/widgets/buttons/TextToolButton.png",
                "alt": "TextToolButton 控件截图",
                "caption": "TextToolButton"
              }
            ]
          },
          {
            "id": "RoundPushButton",
            "name": "RoundPushButton",
            "origin": "custom",
            "summary": "圆角按钮。可通过 `from fluentkit import RoundPushButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import RoundPushButton",
              "signature": "RoundPushButton(parent=None)",
              "methods": "`setBorderRadius`, `setAccent`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "RoundPushButton 示例",
            "code": "from fluentkit import RoundPushButton\n\nwidget = RoundPushButton(\"保存\")",
            "images": [
              {
                "src": "assets/widgets/buttons/RoundPushButton.png",
                "alt": "RoundPushButton 控件截图",
                "caption": "RoundPushButton"
              }
            ]
          },
          {
            "id": "RoundToolButton",
            "name": "RoundToolButton",
            "origin": "custom",
            "summary": "圆角工具按钮。可通过 `from fluentkit import RoundToolButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import RoundToolButton",
              "signature": "RoundToolButton(parent=None)",
              "methods": "`setBorderRadius`, `setAccent`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "RoundToolButton 示例",
            "code": "from fluentkit import RoundToolButton, FluentIcon\n\nwidget = RoundToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/widgets/buttons/RoundToolButton.png",
                "alt": "RoundToolButton 控件截图",
                "caption": "RoundToolButton"
              }
            ]
          },
          {
            "id": "HyperlinkToolButton",
            "name": "HyperlinkToolButton",
            "origin": "custom",
            "summary": "超链接工具按钮。可通过 `from fluentkit import HyperlinkToolButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import HyperlinkToolButton",
              "signature": "HyperlinkToolButton(parent=None)",
              "methods": "`setUrl`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "HyperlinkToolButton 示例",
            "code": "from fluentkit import HyperlinkToolButton, FluentIcon\n\nwidget = HyperlinkToolButton(\"https://liberalchang.github.io/PySide6-Fluent-Kit/\", FluentIcon.LINK)",
            "images": [
              {
                "src": "assets/widgets/buttons/HyperlinkToolButton.png",
                "alt": "HyperlinkToolButton 控件截图",
                "caption": "HyperlinkToolButton"
              }
            ]
          },
          {
            "id": "GlassPushButton",
            "name": "GlassPushButton",
            "origin": "custom",
            "summary": "玻璃质感按钮。可通过 `from fluentkit import GlassPushButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import GlassPushButton",
              "signature": "GlassPushButton(parent=None)",
              "methods": "`setBorderRadius`, `setTintColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "GlassPushButton 示例",
            "code": "from fluentkit import GlassPushButton\n\nwidget = GlassPushButton(\"保存\")",
            "images": [
              {
                "src": "assets/widgets/buttons/GlassPushButton.png",
                "alt": "GlassPushButton 控件截图",
                "caption": "GlassPushButton"
              }
            ]
          },
          {
            "id": "LuminaPushButton",
            "name": "LuminaPushButton",
            "origin": "custom",
            "summary": "辉光按钮。可通过 `from fluentkit import LuminaPushButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import LuminaPushButton",
              "signature": "LuminaPushButton(parent=None)",
              "methods": "`setBorderRadius`, `setGlowColors`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "LuminaPushButton 示例",
            "code": "from fluentkit import LuminaPushButton\n\nwidget = LuminaPushButton(\"保存\")",
            "images": [
              {
                "src": "assets/widgets/buttons/LuminaPushButton.png",
                "alt": "LuminaPushButton 控件截图",
                "caption": "LuminaPushButton"
              }
            ]
          },
          {
            "id": "TransparentCircleToolButton",
            "name": "TransparentCircleToolButton",
            "origin": "custom",
            "summary": "透明圆形工具按钮。可通过 `from fluentkit import TransparentCircleToolButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import TransparentCircleToolButton",
              "signature": "TransparentCircleToolButton(parent=None)",
              "methods": "`setEnabled`, `setVisible`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TransparentCircleToolButton 示例",
            "code": "from fluentkit import TransparentCircleToolButton, FluentIcon\n\nwidget = TransparentCircleToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/widgets/buttons/TransparentCircleToolButton.png",
                "alt": "TransparentCircleToolButton 控件截图",
                "caption": "TransparentCircleToolButton"
              }
            ]
          },
          {
            "id": "Chip",
            "name": "Chip",
            "origin": "custom",
            "summary": "纸片组件。可通过 `from fluentkit import Chip` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import Chip",
              "signature": "Chip(parent=None)",
              "methods": "`setText`, `setIcon`, `setIconSize`, `setUserData`",
              "signals": "`clicked`, `toggled`, `closed`"
            },
            "codeKind": "snippet",
            "codeTitle": "Chip 示例",
            "code": "from fluentkit import Chip\n\nwidget = Chip(\"仅看已完成\", checked=True)",
            "images": [
              {
                "src": "assets/widgets/buttons/Chip.png",
                "alt": "Chip 控件截图",
                "caption": "Chip"
              }
            ]
          }
        ]
      }
    ]
  },
  {
    "id": "selection",
    "title": "复选框与开关",
    "category": "基本输入",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{check_box, switch_button}",
    "origin": "official",
    "lead": "涵盖三态复选框 `CheckBox` 与带滑动指示动画的 `SwitchButton`。",
    "widgets": [
      {
        "id": "CheckBox",
        "name": "CheckBox",
        "origin": "official",
        "images": [
          {
            "src": "assets/official-inputs-basic.png",
            "alt": "CheckBox 与 SwitchButton 组合预览",
            "caption": "左侧两个为 CheckBox（Checked / Tristate），紧邻为 SwitchButton"
          }
        ],
        "summary": "Fluent 风格复选框，支持两态与三态（`Qt.PartiallyChecked`）。",
        "api": {
          "importPath": "from fluentkit import CheckBox",
          "signature": "CheckBox(text: str=\"\", parent=None)",
          "methods": "`setTristate(bool)`、`setCheckState(Qt.CheckState)`、`isChecked()`",
          "signals": "`stateChanged(int)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom fluentkit import CheckBox\n\ncb = CheckBox(\"启用自动保存\")\ncb.setTristate(True)\ncb.setCheckState(Qt.PartiallyChecked)"
      },
      {
        "id": "SwitchButton",
        "name": "SwitchButton",
        "origin": "official",
        "images": [
          {
            "src": "assets/official-inputs-basic.png",
            "alt": "SwitchButton 开关预览",
            "caption": "共用输入组合图：中间开关为 SwitchButton"
          }
        ],
        "summary": "适合立即生效的布尔开关，配合 `IndicatorPosition.LEFT/RIGHT` 调整圆点位置。",
        "difference": "相比 `CheckBox`，`SwitchButton` 语义是立即启停某功能；表单提交前勾选请用 `CheckBox`。",
        "api": {
          "importPath": "from fluentkit import SwitchButton, IndicatorPosition",
          "signature": "SwitchButton(text=\"Off\", parent=None, indicatorPos=IndicatorPosition.LEFT)",
          "methods": "`setChecked(bool)`、`setOnText(str)`、`setOffText(str)`",
          "signals": "`checkedChanged(bool)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SwitchButton, IndicatorPosition\n\nsw = SwitchButton(indicatorPos=IndicatorPosition.RIGHT)\nsw.setOnText(\"已启用\")\nsw.setOffText(\"已关闭\")\nsw.setChecked(True)"
      },
      {
        "id": "SubtitleCheckBox",
        "name": "SubtitleCheckBox",
        "origin": "custom",
        "summary": "带子标题的复选框。可通过 `from fluentkit import SubtitleCheckBox` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import SubtitleCheckBox",
          "signature": "SubtitleCheckBox(parent=None)",
          "methods": "`setSubtitle`, `setCheckedColor`, `setSubtitleFont`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "SubtitleCheckBox 示例",
        "code": "from fluentkit import SubtitleCheckBox\n\nwidget = SubtitleCheckBox()",
        "images": [
          {
            "src": "assets/widgets/selection/SubtitleCheckBox.png",
            "alt": "SubtitleCheckBox 控件截图",
            "caption": "SubtitleCheckBox"
          }
        ]
      },
      {
        "id": "SubtitleRadioButton",
        "name": "SubtitleRadioButton",
        "origin": "custom",
        "summary": "子标题单选按钮。可通过 `from fluentkit import SubtitleRadioButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import SubtitleRadioButton",
          "signature": "SubtitleRadioButton(parent=None)",
          "methods": "`setSubtitle`, `setIndicatorColor`, `setSubtitleFont`",
          "signals": "`clicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "SubtitleRadioButton 示例",
        "code": "from fluentkit import SubtitleRadioButton\n\nwidget = SubtitleRadioButton()",
        "images": [
          {
            "src": "assets/widgets/selection/SubtitleRadioButton.png",
            "alt": "SubtitleRadioButton 控件截图",
            "caption": "SubtitleRadioButton"
          }
        ]
      }
    ]
  },
  {
    "id": "combos",
    "title": "下拉框",
    "category": "基本输入",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{combo_box, model_combo_box}",
    "origin": "official",
    "lead": "提供常规下拉框、可编辑下拉框以及直接绑定 Qt Model 的 `ModelComboBox`。",
    "widgets": [
      {
        "id": "ComboBox",
        "name": "ComboBox",
        "origin": "official",
        "images": [
          {
            "src": "assets/combos-preview.png",
            "alt": "三种下拉框并排预览",
            "caption": "左：ComboBox / 中：EditableComboBox / 右：ModelComboBox"
          }
        ],
        "summary": "圆角下拉菜单选择框，支持图标项与 `userData` 数据绑定。",
        "api": {
          "importPath": "from fluentkit import ComboBox",
          "methods": "`addItem(text, icon=None, userData=None)`、`addItems(list)`、`setCurrentIndex(i)`、`currentData()`",
          "signals": "`currentIndexChanged(int)`、`currentTextChanged(str)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ComboBox\n\ncombo = ComboBox()\ncombo.addItems([\"Light\", \"Dark\", \"Auto\"])"
      },
      {
        "id": "EditableComboBox",
        "name": "EditableComboBox",
        "origin": "official",
        "images": [
          {
            "src": "assets/combos-preview.png",
            "alt": "EditableComboBox 预览",
            "caption": "共用下拉框图：中间为 EditableComboBox"
          }
        ],
        "summary": "允许用户在下拉框中直接输入自定义值或筛选已有项。",
        "api": {
          "importPath": "from fluentkit import EditableComboBox"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import EditableComboBox\n\nedit_combo = EditableComboBox()\nedit_combo.addItems([\"PySide6\", \"Qt 6.12\"])\nedit_combo.setPlaceholderText(\"选择或输入\")"
      },
      {
        "id": "ModelComboBox",
        "name": "ModelComboBox",
        "aliases": [
          "EditableModelComboBox"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/combos-preview.png",
            "alt": "ModelComboBox 预览",
            "caption": "共用下拉框图：右侧为 ModelComboBox"
          }
        ],
        "summary": "绑定 `QAbstractItemModel` 的下拉框（另有可编辑变体 `EditableModelComboBox`），适合动态模型数据源。",
        "api": {
          "importPath": "from fluentkit import ModelComboBox, EditableModelComboBox",
          "methods": "`setModel(model)`、`setCurrentIndex(int)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import QStringListModel\nfrom fluentkit import ModelComboBox\n\nmodel = QStringListModel([\"COM1\", \"COM3\", \"COM7\"])\ncombo = ModelComboBox()\ncombo.setModel(model)"
      },
      {
        "id": "ComboBoxMenu",
        "name": "ComboBoxMenu",
        "origin": "official",
        "extraDep": "子模块导入",
        "keywords": "ComboMenu ComboBoxMenu 下拉框菜单",
        "summary": "供 `ComboBox` / `EditableComboBox` / `ModelComboBox` 使用的圆角下拉菜单类，继承 `RoundMenu`。",
        "difference": "原站组件列表页曾写作 `ComboMenu`（旧名/笔误）；当前仓库实际类名为 `ComboBoxMenu`，位于 `fluentkit.components.widgets.combo_box`。",
        "api": {
          "importPath": "from fluentkit.components.widgets.combo_box import ComboBoxMenu",
          "signature": "ComboBoxMenu(parent=None)",
          "methods": "`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`（其余继承 `RoundMenu`）",
          "signals": "继承 `RoundMenu` 与 `QMenu` 信号"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import QPoint\nfrom fluentkit import Action, FluentIcon\nfrom fluentkit.components.widgets.combo_box import ComboBoxMenu\n\n# parent 为有效父级 QWidget\nmenu = ComboBoxMenu(parent)\nmenu.addAction(Action(FluentIcon.ACCEPT, \"Light\"))\nmenu.addAction(Action(FluentIcon.CLOSE, \"Dark\"))\n# menu.exec(parent.mapToGlobal(QPoint(0, parent.height())))"
      },
      {
        "id": "FontComboBox",
        "name": "FontComboBox",
        "origin": "custom",
        "summary": "字体下拉框。可通过 `from fluentkit import FontComboBox` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import FontComboBox",
          "signature": "FontComboBox(parent=None, *, populate=True)",
          "methods": "`setPreviewInButton`, `setCurrentFont`",
          "signals": "`currentFontChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FontComboBox 示例",
        "code": "from fluentkit import FontComboBox\n\nwidget = FontComboBox()",
        "images": [
          {
            "src": "assets/widgets/combos/FontComboBox.png",
            "alt": "FontComboBox 控件截图",
            "caption": "FontComboBox"
          }
        ]
      },
      {
        "id": "MultiSelectionComboBox",
        "name": "MultiSelectionComboBox",
        "origin": "custom",
        "summary": "多选下拉框。可通过 `from fluentkit import MultiSelectionComboBox` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import MultiSelectionComboBox",
          "signature": "MultiSelectionComboBox(parent=None)",
          "methods": "`addItem`, `addItems`, `insertItem`, `removeItem`",
          "signals": "`selectedItemsChanged`, `selectionChanged`, `itemSelectionChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiSelectionComboBox 示例",
        "code": "from fluentkit import MultiSelectionComboBox\n\nwidget = MultiSelectionComboBox()\nwidget.addItems([\"设计\", \"开发\"])",
        "images": [
          {
            "src": "assets/widgets/combos/MultiSelectionComboBox.png",
            "alt": "MultiSelectionComboBox 控件截图",
            "caption": "MultiSelectionComboBox"
          }
        ]
      },
      {
        "id": "TransparentComboBox",
        "name": "TransparentComboBox",
        "origin": "custom",
        "summary": "透明下拉框。可通过 `from fluentkit import TransparentComboBox` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import TransparentComboBox",
          "signature": "TransparentComboBox(parent=None)",
          "methods": "`setEnabled`, `setVisible`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "TransparentComboBox 示例",
        "code": "from fluentkit import TransparentComboBox\n\nwidget = TransparentComboBox()",
        "images": [
          {
            "src": "assets/widgets/combos/TransparentComboBox.png",
            "alt": "TransparentComboBox 控件截图",
            "caption": "TransparentComboBox"
          }
        ]
      },
      {
        "id": "TreeComboBox",
        "name": "TreeComboBox",
        "origin": "custom",
        "summary": "树状下拉框。可通过 `from fluentkit import TreeComboBox` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import TreeComboBox",
          "signature": "TreeComboBox(parent=None)",
          "methods": "`setShowFullPath`, `showFullPath`, `setLeafOnly`, `setCurrentItem`",
          "signals": "`currentItemChanged`, `currentTextChanged`, `currentPathChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "TreeComboBox 示例",
        "code": "from fluentkit import TreeComboBox\n\nwidget = TreeComboBox()",
        "images": [
          {
            "src": "assets/widgets/combos/TreeComboBox.png",
            "alt": "TreeComboBox 控件截图",
            "caption": "TreeComboBox"
          }
        ]
      },
      {
        "id": "MultiSelectionTreeComboBox",
        "name": "MultiSelectionTreeComboBox",
        "origin": "custom",
        "summary": "多选树状下拉框。可通过 `from fluentkit import MultiSelectionTreeComboBox` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import MultiSelectionTreeComboBox",
          "signature": "MultiSelectionTreeComboBox(parent=None)",
          "methods": "`setCascadeCheck`, `setLeafOnlyResult`, `addTopLevelItem`, `addChildItem`",
          "signals": "`checkedItemsChanged`, `selectionChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiSelectionTreeComboBox 示例",
        "code": "from fluentkit import MultiSelectionTreeComboBox\n\nwidget = MultiSelectionTreeComboBox()",
        "images": [
          {
            "src": "assets/widgets/combos/MultiSelectionTreeComboBox.png",
            "alt": "MultiSelectionTreeComboBox 控件截图",
            "caption": "MultiSelectionTreeComboBox"
          }
        ]
      }
    ]
  },
  {
    "id": "sliders",
    "title": "滑动条与数值输入",
    "category": "基本输入",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{slider, spin_box}",
    "origin": "enhanced",
    "lead": "官方提供 `Slider` 与全套 `SpinBox` 家族；二开版补充点击直达的 `ClickableSlider` 与拖动悬浮提示的 `ToolTipSlider`。",
    "widgets": [
      {
        "id": "Slider",
        "name": "Slider",
        "origin": "official",
        "images": [
          {
            "src": "assets/sliders-preview.png",
            "alt": "Slider / ClickableSlider / SpinBox 预览",
            "caption": "上排：Slider、ClickableSlider；下排：SpinBox、DoubleSpinBox、CompactSpinBox"
          }
        ],
        "summary": "Fluent 风格水平/垂直滑动条，支持 `setThemeColor()` 定制进度色，内置 `clicked(int)` 信号。",
        "api": {
          "importPath": "from fluentkit import Slider",
          "signature": "Slider(orientation=Qt.Horizontal, parent=None)",
          "methods": "`setRange(min, max)`、`setValue(val)`、`setThemeColor(color)`",
          "signals": "`valueChanged(int)`、`clicked(int)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom fluentkit import Slider\n\ns = Slider(Qt.Horizontal)\ns.setRange(0, 100)\ns.setValue(60)"
      },
      {
        "id": "ClickableSlider",
        "name": "ClickableSlider",
        "origin": "enhanced",
        "images": [
          {
            "src": "assets/widgets/sliders/ClickableSlider.png",
            "alt": "ClickableSlider 控件截图",
            "caption": "ClickableSlider"
          }
        ],
        "summary": "继承原生 `QSlider`，点击轨道任意位置即可直接跳转数值，同时发出 `clicked(int)`。",
        "api": {
          "importPath": "from fluentkit import ClickableSlider",
          "signals": "`clicked(int)`、`valueChanged(int)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom fluentkit import ClickableSlider\n\ncs = ClickableSlider(Qt.Horizontal)\ncs.setRange(0, 100)\ncs.setValue(45)"
      },
      {
        "id": "ToolTipSlider",
        "name": "ToolTipSlider",
        "origin": "enhanced",
        "images": [
          {
            "src": "assets/widgets/sliders/ToolTipSlider.png",
            "alt": "ToolTipSlider 控件截图",
            "caption": "ToolTipSlider"
          }
        ],
        "summary": "继承 Fluent `Slider`，按住或拖动时自动弹出格式化数值气泡。",
        "api": {
          "importPath": "from fluentkit import ToolTipSlider",
          "signature": "ToolTipSlider(orientation=Qt.Horizontal, parent=None)",
          "methods": "`setToolTipFormat(fmt)`（如 `\"{value}%\"`）、`setToolTipDelay(ms)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom fluentkit import ToolTipSlider\n\nslider = ToolTipSlider(Qt.Horizontal)\nslider.setRange(0, 100)\nslider.setToolTipFormat(\"{value}%\")\nslider.setToolTipDelay(80)"
      },
      {
        "id": "SpinBox",
        "name": "SpinBox / DoubleSpinBox / Compact 系列",
        "aliases": [
          "DoubleSpinBox",
          "CompactSpinBox",
          "CompactDoubleSpinBox",
          "DateEdit",
          "TimeEdit",
          "DateTimeEdit",
          "CompactDateEdit",
          "CompactTimeEdit",
          "CompactDateTimeEdit"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/sliders-preview.png",
            "alt": "SpinBox 数值微调框预览",
            "caption": "共用图：下排为 SpinBox / DoubleSpinBox / CompactSpinBox"
          }
        ],
        "summary": "包含 `SpinBox`、`DoubleSpinBox`、`DateEdit`、`TimeEdit`、`DateTimeEdit` 及对应紧凑变体 `CompactSpinBox`、`CompactDoubleSpinBox`、`CompactDateEdit`、`CompactTimeEdit`、`CompactDateTimeEdit`。",
        "difference": "紧凑型将上下箭头收窄叠放，适合属性表与窄列工具条。",
        "api": {
          "importPath": "from fluentkit import SpinBox, DoubleSpinBox, CompactSpinBox, CompactDoubleSpinBox, DateEdit, TimeEdit, DateTimeEdit, CompactDateEdit, CompactTimeEdit, CompactDateTimeEdit"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SpinBox, DoubleSpinBox, CompactSpinBox\n\nn = SpinBox()\nn.setRange(1, 200)\nd = DoubleSpinBox()\nd.setDecimals(2)\ncompact = CompactSpinBox()"
      },
      {
        "id": "HollowHandleStyle",
        "name": "HollowHandleStyle",
        "origin": "official",
        "summary": "继承 `QProxyStyle` 的中空圆环滑块样式代理，可用于定制原生 `QSlider` 的轨道与把手绘制（`Slider` 内部默认使用该样式）。",
        "api": {
          "importPath": "from fluentkit import HollowHandleStyle",
          "signature": "HollowHandleStyle(config: dict = None)",
          "methods": "`subControlRect(cc, opt, sc, widget)`、`drawComplexControl(cc, opt, painter, widget)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtGui import QColor\nfrom PySide6.QtWidgets import QSlider\nfrom fluentkit import HollowHandleStyle\n\nslider = QSlider(Qt.Horizontal)\nslider.setStyle(HollowHandleStyle({\n    \"groove.height\": 4,\n    \"handle.color\": QColor(\"#009faa\"),\n}))"
      },
      {
        "id": "RangeSlider",
        "name": "RangeSlider",
        "origin": "custom",
        "summary": "带两个滑块的范围滑动条。可通过 `from fluentkit import RangeSlider` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import RangeSlider",
          "signature": "RangeSlider(parent=None)",
          "methods": "`setOrientation`, `setMinimum`, `setMaximum`, `setRange`",
          "signals": "`valueChanged`, `lowValueChanged`, `highValueChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "RangeSlider 示例",
        "code": "from fluentkit import RangeSlider\n\nwidget = RangeSlider()\nwidget.setValues(20, 80)",
        "images": [
          {
            "src": "assets/widgets/sliders/RangeSlider.png",
            "alt": "RangeSlider 控件截图",
            "caption": "RangeSlider"
          }
        ]
      }
    ]
  },
  {
    "id": "text-inputs",
    "title": "文本与标签输入",
    "category": "基本输入",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{line_edit, label_line_edit}",
    "origin": "enhanced",
    "lead": "覆盖单行输入、搜索框、密码框、多行编辑（`TextEdit`、`PlainTextEdit`、`TextBrowser`）以及二开 `LabelLineEdit`。",
    "widgets": [
      {
        "id": "LineEdit",
        "name": "LineEdit / SearchLineEdit / PasswordLineEdit",
        "aliases": [
          "SearchLineEdit",
          "PasswordLineEdit"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/official-inputs-text.png",
            "alt": "LineEdit / SearchLineEdit / PasswordLineEdit 预览",
            "caption": "左：LineEdit / 中：SearchLineEdit / 右：PasswordLineEdit"
          }
        ],
        "summary": "`LineEdit` 带底部主题焦点条与清除按钮；`SearchLineEdit` 内置搜索图标与 `searchSignal(str)`；`PasswordLineEdit` 内置明密文切换。",
        "api": {
          "importPath": "from fluentkit import LineEdit, SearchLineEdit, PasswordLineEdit",
          "signals": "`SearchLineEdit.searchSignal(str)`、`clearSignal()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import LineEdit, SearchLineEdit, PasswordLineEdit\n\nedit = LineEdit()\nedit.setClearButtonEnabled(True)\n\nsearch = SearchLineEdit()\nsearch.setPlaceholderText(\"搜索控件...\")\nsearch.searchSignal.connect(lambda q: print(\"search:\", q))\n\npwd = PasswordLineEdit()"
      },
      {
        "id": "TextEdit",
        "name": "TextEdit / PlainTextEdit / TextBrowser",
        "aliases": [
          "PlainTextEdit",
          "TextBrowser"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/text-edit-preview.png",
            "alt": "TextEdit / PlainTextEdit / TextBrowser 预览",
            "caption": "左：TextEdit（富文本）/ 中：PlainTextEdit（纯文本）/ 右：TextBrowser（只读浏览）"
          }
        ],
        "summary": "多行富文本、纯文本与只读浏览框，统一 Fluent 边框、焦点高亮与平滑滚动条。",
        "api": {
          "importPath": "from fluentkit import TextEdit, PlainTextEdit, TextBrowser"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import TextEdit, PlainTextEdit, TextBrowser\n\nte = TextEdit()\nte.setPlaceholderText(\"支持富文本编辑\")\npte = PlainTextEdit()\nbrowser = TextBrowser()"
      },
      {
        "id": "LabelLineEdit",
        "name": "LabelLineEdit",
        "origin": "enhanced",
        "images": [
          {
            "src": "assets/widgets/text-inputs/LabelLineEdit.png",
            "alt": "LabelLineEdit 控件截图",
            "caption": "LabelLineEdit"
          }
        ],
        "summary": "二开新增的内联前缀/后缀标签输入框（继承 `LineEdit`），无需手写外层布局。",
        "api": {
          "importPath": "from fluentkit import LabelLineEdit",
          "signature": "LabelLineEdit(parent=None, prefix: str=None, suffix: str=None)",
          "methods": "`setLabel(...)`、`setPrefix(prefix)`、`setSuffix(suffix)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import LabelLineEdit\n\ndist = LabelLineEdit(prefix=\"距离\", suffix=\"m\")\ndist.setText(\"2.40\")"
      },
      {
        "id": "CodeEdit",
        "name": "CodeEdit",
        "origin": "custom",
        "summary": "代码编辑框。可通过 `from fluentkit import CodeEdit` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import CodeEdit",
          "signature": "CodeEdit(parent=None)",
          "methods": "`setLineNumbersVisible`, `setCurrentLineHighlighted`, `setTabSize`, `setUseSpaces`",
          "signals": "`lineCountChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "CodeEdit 示例",
        "code": "from fluentkit import CodeEdit\n\nwidget = CodeEdit()",
        "images": [
          {
            "src": "assets/widgets/text-inputs/CodeEdit.png",
            "alt": "CodeEdit 控件截图",
            "caption": "CodeEdit"
          }
        ]
      },
      {
        "id": "PinBox",
        "name": "PinBox",
        "origin": "custom",
        "summary": "PIN 码输入框。可通过 `from fluentkit import PinBox` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import PinBox",
          "signature": "PinBox(length=6, parent=None, *, numericOnly=True, masked=False, spacing=8)",
          "methods": "`setLength`, `setNumericOnly`, `setAllowedPattern`, `setMasked`",
          "signals": "`textChanged`, `pinCompleted`, `completed`"
        },
        "codeKind": "snippet",
        "codeTitle": "PinBox 示例",
        "code": "from fluentkit import PinBox\n\nwidget = PinBox()",
        "images": [
          {
            "src": "assets/widgets/text-inputs/PinBox.png",
            "alt": "PinBox 控件截图",
            "caption": "PinBox"
          }
        ]
      },
      {
        "id": "TokenLineEdit",
        "name": "TokenLineEdit",
        "origin": "custom",
        "summary": "标签输入框。可通过 `from fluentkit import TokenLineEdit` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import TokenLineEdit",
          "signature": "TokenLineEdit(parent=None, *, allowDuplicates=False, maxTokens=-1, delimiters=(',', ';'))",
          "methods": "`setTokens`, `addToken`, `removeToken`, `clearTokens`",
          "signals": "`tokensChanged`, `tokenAdded`, `tokenRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "TokenLineEdit 示例",
        "code": "from fluentkit import TokenLineEdit\n\nwidget = TokenLineEdit()\nwidget.setTokens([\"设计\", \"开发\"])",
        "images": [
          {
            "src": "assets/widgets/text-inputs/TokenLineEdit.png",
            "alt": "TokenLineEdit 控件截图",
            "caption": "TokenLineEdit"
          }
        ]
      },
      {
        "id": "OutlinedTextEdit",
        "name": "OutlinedTextEdit",
        "origin": "custom",
        "summary": "描边富文本框。可通过 `from fluentkit import OutlinedTextEdit` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import OutlinedTextEdit",
          "signature": "OutlinedTextEdit(parent=None)",
          "methods": "`setBorderRadius`, `setError`, `setCustomFocusedBorderColor`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "OutlinedTextEdit 示例",
        "code": "from fluentkit import OutlinedTextEdit\n\nwidget = OutlinedTextEdit()",
        "images": [
          {
            "src": "assets/widgets/text-inputs/OutlinedTextEdit.png",
            "alt": "OutlinedTextEdit 控件截图",
            "caption": "OutlinedTextEdit"
          }
        ]
      },
      {
        "id": "OutlinedPlainTextEdit",
        "name": "OutlinedPlainTextEdit",
        "origin": "custom",
        "summary": "描边纯文本编辑框。可通过 `from fluentkit import OutlinedPlainTextEdit` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import OutlinedPlainTextEdit",
          "signature": "OutlinedPlainTextEdit(parent=None)",
          "methods": "`setBorderRadius`, `setError`, `setCustomFocusedBorderColor`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "OutlinedPlainTextEdit 示例",
        "code": "from fluentkit import OutlinedPlainTextEdit\n\nwidget = OutlinedPlainTextEdit()",
        "images": [
          {
            "src": "assets/widgets/text-inputs/OutlinedPlainTextEdit.png",
            "alt": "OutlinedPlainTextEdit 控件截图",
            "caption": "OutlinedPlainTextEdit"
          }
        ]
      },
      {
        "id": "OutlinedTextBrowser",
        "name": "OutlinedTextBrowser",
        "origin": "custom",
        "summary": "描边富文本浏览器。可通过 `from fluentkit import OutlinedTextBrowser` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import OutlinedTextBrowser",
          "signature": "OutlinedTextBrowser(parent=None)",
          "methods": "`setBorderRadius`, `setError`, `setCustomFocusedBorderColor`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "OutlinedTextBrowser 示例",
        "code": "from fluentkit import OutlinedTextBrowser\n\nwidget = OutlinedTextBrowser()",
        "images": [
          {
            "src": "assets/widgets/text-inputs/OutlinedTextBrowser.png",
            "alt": "OutlinedTextBrowser 控件截图",
            "caption": "OutlinedTextBrowser"
          }
        ]
      }
    ]
  },
  {
    "id": "labels-icons",
    "title": "标签与图标",
    "category": "基本输入",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{label, icon_widget}",
    "origin": "official",
    "lead": "提供 Windows 11 字阶规范的排版标签、头像与图片标签及主题自适应图标控件。内置图标与自定义图标教程见 [图标指南](#/icon)，扩展图标库见 [AntDesignIcon 与 DrawIcon](#/extra-icons)。",
    "widgets": [
      {
        "id": "Labels",
        "name": "DisplayLabel / TitleLabel / BodyLabel / HyperlinkLabel",
        "aliases": [
          "DisplayLabel",
          "LargeTitleLabel",
          "TitleLabel",
          "SubtitleLabel",
          "StrongBodyLabel",
          "BodyLabel",
          "CaptionLabel",
          "HyperlinkLabel"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/official-labels-icons.png",
            "alt": "排版标签与三套图标预览",
            "caption": "上排为各字阶标签；下排对比 FluentIcon / AntDesignIcon / DrawIcon"
          }
        ],
        "summary": "完整字阶：`DisplayLabel`、`LargeTitleLabel`、`TitleLabel`、`SubtitleLabel`、`StrongBodyLabel`、`BodyLabel`、`CaptionLabel` 与 `HyperlinkLabel`（底层基类 `FluentLabelBase`）。",
        "api": {
          "importPath": "from fluentkit import DisplayLabel, LargeTitleLabel, TitleLabel, SubtitleLabel, StrongBodyLabel, BodyLabel, CaptionLabel, HyperlinkLabel"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel\n\ntitle = TitleLabel(\"系统配置\")\nsub = SubtitleLabel(\"外观\")\nbody = BodyLabel(\"所有修改在保存后生效\")\ncap = CaptionLabel(\"1.11.3.post6\")"
      },
      {
        "id": "IconWidget",
        "name": "IconWidget / AvatarWidget / ImageLabel",
        "aliases": [
          "AvatarWidget",
          "ImageLabel"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/avatar-image-preview.png",
            "alt": "AvatarWidget 与 ImageLabel 真实预览",
            "caption": "左：文字与渐变 AvatarWidget；右：圆角 ImageLabel"
          },
          {
            "src": "assets/official-labels-icons.png",
            "alt": "IconWidget 渲染三套图标预览",
            "caption": "下排均由 IconWidget 渲染"
          }
        ],
        "summary": "`IconWidget` 自动渲染 `FluentIcon`、`AntDesignIcon` 或 `DrawIcon`；`AvatarWidget` 显示圆形头像；`ImageLabel` 支持圆角图片缩放。",
        "api": {
          "importPath": "from fluentkit import IconWidget, AvatarWidget, ImageLabel, FluentIcon",
          "signature": "IconWidget(icon, parent=None)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import IconWidget, AvatarWidget, FluentIcon\n\nicon = IconWidget(FluentIcon.GITHUB)\nicon.setFixedSize(20, 20)\navatar = AvatarWidget()"
      },
      {
        "id": "PixmapLabel",
        "name": "PixmapLabel",
        "origin": "official",
        "summary": "高 DPI 位图显示标签（`QLabel` 子类），适合在固定或自适应区域清晰渲染 `QPixmap`。",
        "api": {
          "importPath": "from fluentkit import PixmapLabel",
          "signature": "PixmapLabel(parent=None)",
          "methods": "`setPixmap(pixmap)`、`pixmap()`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtGui import QPixmap\nfrom fluentkit import PixmapLabel\n\nlabel = PixmapLabel()\nlabel.setPixmap(QPixmap(\"preview.png\"))"
      }
    ]
  },
  {
    "id": "cards-layout",
    "title": "卡片与布局",
    "category": "布局与卡片",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.card_widget / components.layout",
    "origin": "official",
    "lead": "涵盖三层卡片、分组卡片、流式/自适应布局与分割线。",
    "widgetGroups": [
      {
        "title": "核心卡片与布局",
        "widgets": [
          {
            "id": "CardWidget",
            "name": "CardWidget / ElevatedCardWidget / HeaderCardWidget",
            "aliases": [
              "ElevatedCardWidget",
              "SimpleCardWidget",
              "HeaderCardWidget",
              "CardGroupWidget",
              "GroupHeaderCardWidget"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/official-cards.png",
                "alt": "三种卡片控件预览",
                "caption": "左：CardWidget / 中：ElevatedCardWidget / 右：HeaderCardWidget"
              }
            ],
            "summary": "`CardWidget` 为基础圆角面片；`ElevatedCardWidget` 悬停微抬升阴影；`HeaderCardWidget` 自带标题栏与分割线。同族还包含 `SimpleCardWidget`、`CardGroupWidget`、`GroupHeaderCardWidget`。",
            "api": {
              "importPath": "from fluentkit import CardWidget, ElevatedCardWidget, SimpleCardWidget, HeaderCardWidget, CardGroupWidget, GroupHeaderCardWidget",
              "methods": "`HeaderCardWidget.setTitle(title)`、`card.viewLayout.addWidget(w)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import HeaderCardWidget, BodyLabel\n\ncard = HeaderCardWidget()\ncard.setTitle(\"运行状态\")\ncard.viewLayout.addWidget(BodyLabel(\"服务正常\"))"
          },
          {
            "id": "FlowLayout",
            "name": "FlowLayout / AdaptiveFlowLayout / ExpandLayout / Separator",
            "aliases": [
              "AdaptiveFlowLayout",
              "ExpandLayout",
              "HorizontalSeparator",
              "VerticalSeparator"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/flow-layout-preview.png",
                "alt": "FlowLayout 自动折行与 HorizontalSeparator 预览",
                "caption": "FlowLayout 多行折行布局与 HorizontalSeparator 分割线"
              }
            ],
            "summary": "`FlowLayout` 自动折行；`AdaptiveFlowLayout` 自动拉伸行内宽度铺满容器；`ExpandLayout` 配合展开设置卡动态伸缩；`HorizontalSeparator` / `VerticalSeparator` 提供细分割线。",
            "api": {
              "importPath": "from fluentkit import FlowLayout, AdaptiveFlowLayout, ExpandLayout, HorizontalSeparator, VerticalSeparator"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import AdaptiveFlowLayout, PushButton\n\nflow = AdaptiveFlowLayout()\nflow.setHorizontalSpacing(12)\nflow.setVerticalSpacing(12)\nfor i in range(6):\n    flow.addWidget(PushButton(f\"Item {i + 1}\"))"
          }
        ]
      },
      {
        "title": "子类与基类速查",
        "widgets": [
          {
            "id": "CardSeparator",
            "name": "CardSeparator",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "用于 `GroupHeaderCardWidget` 内部各分组行之间的 1px 细分割线，自动适配亮/暗主题。",
            "api": {
              "importPath": "from fluentkit.components.widgets.card_widget import CardSeparator",
              "signature": "CardSeparator(parent=None)"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.widgets.card_widget import CardSeparator\n\n# parent 为卡片容器 QWidget\nsep = CardSeparator(parent)"
          },
          {
            "id": "VBoxLayout",
            "name": "VBoxLayout",
            "origin": "official",
            "summary": "继承 `QVBoxLayout` 的垂直布局辅助类，提供批量添加与安全移除/销毁子控件的便捷方法，默认顶部对齐。",
            "api": {
              "importPath": "from fluentkit import VBoxLayout",
              "signature": "VBoxLayout(parent)",
              "methods": "`addWidget(widget, stretch=0, alignment=Qt.AlignTop)`、`addWidgets(widgets, stretch=0, alignment=Qt.AlignTop)`、`removeWidget(widget)`、`deleteWidget(widget)`、`removeAllWidget()`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtWidgets import QWidget\nfrom fluentkit import VBoxLayout, BodyLabel\n\nbox = QWidget()\nlayout = VBoxLayout(box)\nlayout.addWidgets([BodyLabel(\"第一行\"), BodyLabel(\"第二行\")])"
          }
        ]
      },
      {
        "title": "扩展控件（PRO 对标）",
        "widgets": [
          {
            "id": "WaterfallLayout",
            "name": "WaterfallLayout",
            "origin": "custom",
            "summary": "瀑布流布局。可通过 `from fluentkit import WaterfallLayout` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import WaterfallLayout",
              "signature": "WaterfallLayout(parent=None, *, column_width=200, column_count=0, horizontal_spacing=12, vertical_spacing=12, need_ani=False, is_tight=True)",
              "methods": "`setColumnWidth`, `setColumnCount`, `setMinColumnCount`, `setMaxColumnCount`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "WaterfallLayout 示例",
            "code": "from fluentkit import WaterfallLayout\n\nwidget = WaterfallLayout()",
            "images": [
              {
                "src": "assets/widgets/cards-layout/WaterfallLayout.png",
                "alt": "WaterfallLayout 控件截图",
                "caption": "WaterfallLayout"
              }
            ]
          },
          {
            "id": "AccentCardWidget",
            "name": "AccentCardWidget",
            "origin": "custom",
            "summary": "渐变背景卡片组件。可通过 `from fluentkit import AccentCardWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import AccentCardWidget",
              "signature": "AccentCardWidget(parent=None, startColor=None, endColor=None, angle=135.0)",
              "methods": "`setGradientColors`, `setAccentColor`, `clearCustomGradient`, `setGradientAngle`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "AccentCardWidget 示例",
            "code": "from fluentkit import AccentCardWidget\n\nwidget = AccentCardWidget()",
            "images": [
              {
                "src": "assets/widgets/cards-layout/AccentCardWidget.png",
                "alt": "AccentCardWidget 控件截图",
                "caption": "AccentCardWidget"
              }
            ]
          },
          {
            "id": "DashboardCardWidget",
            "name": "DashboardCardWidget",
            "origin": "custom",
            "summary": "仪表盘卡片。可通过 `from fluentkit import DashboardCardWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import DashboardCardWidget",
              "signature": "DashboardCardWidget(title='', value='', subtitle='', icon=None, parent=None)",
              "methods": "`setTitle`, `setValue`, `setSubtitle`, `setTrend`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "DashboardCardWidget 示例",
            "code": "from fluentkit import DashboardCardWidget\n\nwidget = DashboardCardWidget(\"项目\", \"12\")",
            "images": [
              {
                "src": "assets/widgets/cards-layout/DashboardCardWidget.png",
                "alt": "DashboardCardWidget 控件截图",
                "caption": "DashboardCardWidget"
              }
            ]
          },
          {
            "id": "ContentDashboardCardWidget",
            "name": "ContentDashboardCardWidget",
            "origin": "custom",
            "summary": "带内容区的仪表盘卡片。可通过 `from fluentkit import ContentDashboardCardWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ContentDashboardCardWidget",
              "signature": "ContentDashboardCardWidget(title='', value='', subtitle='', icon=None, footerText='', parent=None)",
              "methods": "`addContentWidget`, `setContentWidget`, `setFooterText`, `addFooterWidget`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ContentDashboardCardWidget 示例",
            "code": "from fluentkit import ContentDashboardCardWidget\n\nwidget = ContentDashboardCardWidget(\"项目\", \"12\")",
            "images": [
              {
                "src": "assets/widgets/cards-layout/ContentDashboardCardWidget.png",
                "alt": "ContentDashboardCardWidget 控件截图",
                "caption": "ContentDashboardCardWidget"
              }
            ]
          }
        ]
      }
    ]
  },
  {
    "id": "windows",
    "title": "Fluent 窗口",
    "category": "窗口与导航",
    "topGroup": "official",
    "module": "fluentkit.window.{fluent_window, splash_screen}",
    "origin": "official",
    "lead": "提供 WinUI 3 风格的侧边导航主窗口与启动页。二开水平顶部导航请查阅「顶部导航」，四向抽屉请查阅「抽屉窗口」。",
    "widgets": [
      {
        "id": "FluentWindow",
        "name": "FluentWindow / MSFluentWindow / SplitFluentWindow",
        "aliases": [
          "MSFluentWindow",
          "SplitFluentWindow"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/acrylic-nav.png",
            "alt": "侧边亚克力导航窗口实拍",
            "caption": "侧边导航 FluentWindow 亚克力效果参考（非顶部水平导航）"
          }
        ],
        "summary": "`FluentWindow` 为标准可展开侧栏主窗口；`MSFluentWindow` 采用 Store 风格紧凑常驻导航栏；`SplitFluentWindow` 为左右分栏主窗口（侧栏与菜单均位于完整标题栏下方）。二开版增加 `showReturnButton=True` 与 `setMenuBar()`，并支持可选自适应侧栏导航。",
        "api": {
          "importPath": "from fluentkit import FluentWindow, MSFluentWindow, SplitFluentWindow, FluentIcon, NavigationItemPosition",
          "signature": "FluentWindow(parent=None, showReturnButton=True, autoResizeNavigation=False, autoExpandWidth=False, autoDetectContentMinimumWidth=False)",
          "methods": "`addSubInterface(widget, icon, text, position=...)`、`removeInterface(widget)`、`switchTo(widget)`、`setMenuBar(menuBar)`；自适应导航：`navigationInterface.setAutoExpandWidthEnabled(bool)`、`setAutoResizeEnabled(bool)`、`setAutoDetectContentMinimumWidthEnabled(bool)`、`getAutoResizeRange()`、`effectiveExpandWidth()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom fluentkit import FluentWindow, FluentIcon, NavigationItemPosition\n\nclass MainWin(FluentWindow):\n    def __init__(self):\n        super().__init__(showReturnButton=True)\n        self.resize(900, 600)\n        home_page = QWidget(self)\n        home_page.setObjectName(\"homePage\")\n        settings_page = QWidget(self)\n        settings_page.setObjectName(\"settingsPage\")\n        self.addSubInterface(home_page, FluentIcon.HOME, \"首页\")\n        self.addSubInterface(\n            settings_page, FluentIcon.SETTING, \"设置\",\n            position=NavigationItemPosition.BOTTOM\n        )\n\nif __name__ == \"__main__\":\n    app = QApplication(sys.argv)\n    win = MainWin()\n    win.show()\n    sys.exit(app.exec())"
      },
      {
        "id": "SplashScreen",
        "name": "SplashScreen",
        "origin": "official",
        "images": [
          {
            "src": "assets/splash-screen-preview.png",
            "alt": "SplashScreen 启动页真实渲染预览",
            "caption": "SplashScreen 宿主窗口启动过渡页"
          }
        ],
        "summary": "应用冷启动过渡页，初始化完成后调用 `finish()` 淡出。QML 动效启动页见 `HybridSplashScreen`。",
        "api": {
          "importPath": "from fluentkit import SplashScreen, FluentIcon",
          "signature": "SplashScreen(icon, parent=None, enableShadow=True)",
          "methods": "`setIconSize(QSize)`、`finish()`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import QSize\nfrom fluentkit import SplashScreen, FluentIcon\n\n# window 为已创建的 FluentWindow 实例\nsplash = SplashScreen(FluentIcon.APPLICATION, window)\nsplash.setIconSize(QSize(96, 96))\nsplash.finish()"
      },
      {
        "id": "FluentWidget",
        "name": "FluentWidget",
        "origin": "official",
        "summary": "无内置导航栏的流畅无边框窗口基类（继承 `BackgroundAnimationWidget` 与 `FramelessWindow`），支持 Mica/Acrylic 背景材质、圆角偏好与自定义标题栏配色。适合登录页、向导、独立工具窗或自行搭建布局的主窗体。",
        "api": {
          "importPath": "from fluentkit import FluentWidget",
          "signature": "FluentWidget(parent=None)",
          "methods": "`setMaterialMode(mode)`、`setMicaEffectEnabled(isEnabled, isAlt=False)`、`setAcrylicEffectEnabled(isEnabled)`、`setCustomBackgroundColor(light, dark)`、`setTitleBar(titleBar)`、`setWindowEffect(effect)`、`setWindowTitleBarColor(color)`、`setRoundedCornersEnabled(isEnabled=True)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtWidgets import QVBoxLayout\nfrom fluentkit import FluentWidget, TitleLabel\n\nclass ToolWindow(FluentWidget):\n    def __init__(self):\n        super().__init__()\n        self.setWindowTitle(\"独立工具窗口\")\n        self.resize(640, 420)\n        layout = QVBoxLayout(self)\n        layout.setContentsMargins(24, 56, 24, 24)\n        layout.addWidget(TitleLabel(\"无导航栏 FluentWidget\", self))"
      },
      {
        "id": "FluentTitleBar",
        "name": "FluentTitleBar",
        "origin": "official",
        "summary": "`FluentWindow` 默认使用的标准流畅标题栏（继承 `TitleBar`），内含应用图标、标题文本，并在二开版中支持可选返回按钮与内嵌 `MenuBar`。",
        "api": {
          "importPath": "from fluentkit import FluentTitleBar",
          "signature": "FluentTitleBar(parent)",
          "methods": "`setTitle(title)`、`setIcon(icon)`、`setMenuBar(menuBar)`、`setReturnButtonVisible(isVisible)`、`menuBar()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentWidget, FluentTitleBar\n\nwin = FluentWidget()\nbar = FluentTitleBar(win)\nbar.setTitle(\"自定义标题栏示例\")\nwin.setTitleBar(bar)"
      },
      {
        "id": "MSFluentTitleBar",
        "name": "MSFluentTitleBar",
        "origin": "official",
        "summary": "继承 `FluentTitleBar` 的微软商店（Microsoft Store）风格标题栏，配合 `MSFluentWindow` 布局调整图标与标题间距。",
        "api": {
          "importPath": "from fluentkit import MSFluentTitleBar",
          "signature": "MSFluentTitleBar(parent)",
          "methods": "继承 `FluentTitleBar`（`setTitle`、`setIcon`、`setMenuBar`、`setReturnButtonVisible`）"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import MSFluentWindow, MSFluentTitleBar\n\nwin = MSFluentWindow()\nwin.setTitleBar(MSFluentTitleBar(win))\nwin.setWindowTitle(\"Store 风格窗口\")"
      },
      {
        "id": "SplitTitleBar",
        "name": "SplitTitleBar",
        "origin": "official",
        "summary": "配合 `SplitFluentWindow` 使用的拆分样式标题栏（继承 `TitleBar`），为左侧延伸到顶部的导航栏预留空间。",
        "api": {
          "importPath": "from fluentkit import SplitTitleBar",
          "signature": "SplitTitleBar(parent)",
          "methods": "`setTitle(title)`、`setIcon(icon)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SplitFluentWindow, SplitTitleBar\n\nwin = SplitFluentWindow()\nwin.setTitleBar(SplitTitleBar(win))\nwin.setWindowTitle(\"拆分标题栏窗口\")"
      },
      {
        "id": "FilledFluentWindow",
        "name": "FilledFluentWindow",
        "origin": "custom",
        "summary": "填充流畅窗口。可通过 `from fluentkit import FilledFluentWindow` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import FilledFluentWindow",
          "signature": "FilledFluentWindow(parent=None, showReturnButton=True)",
          "methods": "`addSubInterface`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FilledFluentWindow 示例",
        "code": "from fluentkit import FilledFluentWindow\n\nwidget = FilledFluentWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/windows/FilledFluentWindow.png",
            "alt": "FilledFluentWindow 控件截图",
            "caption": "FilledFluentWindow"
          }
        ]
      },
      {
        "id": "FilledMSFluentWindow",
        "name": "FilledMSFluentWindow",
        "origin": "custom",
        "summary": "填充微软商店样式的流畅窗口。可通过 `from fluentkit import FilledMSFluentWindow` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import FilledMSFluentWindow",
          "signature": "FilledMSFluentWindow(parent=None)",
          "methods": "`addSubInterface`, `switchTo`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FilledMSFluentWindow 示例",
        "code": "from fluentkit import FilledMSFluentWindow\n\nwidget = FilledMSFluentWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/windows/FilledMSFluentWindow.png",
            "alt": "FilledMSFluentWindow 控件截图",
            "caption": "FilledMSFluentWindow"
          }
        ]
      },
      {
        "id": "FilledSplitFluentWindow",
        "name": "FilledSplitFluentWindow",
        "origin": "custom",
        "summary": "填充拆分流畅窗口。可通过 `from fluentkit import FilledSplitFluentWindow` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import FilledSplitFluentWindow",
          "signature": "FilledSplitFluentWindow(parent=None)",
          "methods": "`addSubInterface`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FilledSplitFluentWindow 示例",
        "code": "from fluentkit import FilledSplitFluentWindow\n\nwidget = FilledSplitFluentWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/windows/FilledSplitFluentWindow.png",
            "alt": "FilledSplitFluentWindow 控件截图",
            "caption": "FilledSplitFluentWindow"
          }
        ]
      },
      {
        "id": "FluentMainWindow",
        "name": "FluentMainWindow",
        "origin": "custom",
        "summary": "流畅主窗口。可通过 `from fluentkit import FluentMainWindow` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import FluentMainWindow",
          "signature": "FluentMainWindow(parent=None)",
          "methods": "`setMenuBar`, `addMenu`, `setMenuBarVisible`, `addToolBar`",
          "signals": "`statusMessageChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FluentMainWindow 示例",
        "code": "from fluentkit import FluentMainWindow\n\nwidget = FluentMainWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/windows/FluentMainWindow.png",
            "alt": "FluentMainWindow 控件截图",
            "caption": "FluentMainWindow"
          }
        ]
      },
      {
        "id": "GuideWindow",
        "name": "GuideWindow",
        "origin": "custom",
        "summary": "分步引导窗口。可通过 `from fluentkit import GuideWindow` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import GuideWindow",
          "signature": "GuideWindow(parent=None, showReturnButton=False, *, prevText='上一步', nextText='下一步', finishText='完成')",
          "methods": "`addStep`, `addSubInterface`, `removeInterface`, `setCurrentIndex`",
          "signals": "`stepChanged`, `finished`"
        },
        "codeKind": "snippet",
        "codeTitle": "GuideWindow 示例",
        "code": "from fluentkit import GuideWindow\n\nwidget = GuideWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/windows/GuideWindow.png",
            "alt": "GuideWindow 控件截图",
            "caption": "GuideWindow"
          }
        ]
      },
      {
        "id": "FluentWidgetTitleBar",
        "name": "FluentWidgetTitleBar / FluentTitleBarButton",
        "aliases": [
          "FluentTitleBarButton",
          "FluentBackgroundTheme"
        ],
        "origin": "official",
        "summary": "独立无边框控件窗口 `FluentWidget` 配套的标题栏 `FluentWidgetTitleBar`、标题栏图标按钮 `FluentTitleBarButton`（v1.11.0 新增）以及背景主题配色表 `FluentBackgroundTheme`。",
        "api": {
          "importPath": "from fluentkit import FluentWidgetTitleBar, FluentTitleBarButton, FluentBackgroundTheme",
          "signature": "FluentWidgetTitleBar(parent) / FluentTitleBarButton(icon, parent=None)",
          "methods": "`FluentTitleBarButton.setIcon(icon)`、`icon()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentIcon, FluentTitleBarButton, FluentBackgroundTheme\n\nbtn = FluentTitleBarButton(FluentIcon.SETTING)\nprint(FluentBackgroundTheme.DEFAULT_BLUE)"
      }
    ]
  },
  {
    "id": "navigation-widgets",
    "title": "导航组件",
    "category": "窗口与导航",
    "topGroup": "official",
    "module": "fluentkit.components.navigation",
    "origin": "official",
    "lead": "涵盖侧边导航核心（`NavigationInterface`、`NavigationBar`、`NavigationPanel`）、头像与树状导航项、页内 `Pivot`、`SegmentedWidget` 与 `BreadcrumbBar`，并在文末附带子类与基类速查。",
    "widgetGroups": [
      {
        "title": "核心导航组件",
        "widgets": [
          {
            "id": "NavigationInterface",
            "name": "NavigationInterface / NavigationBar / NavigationPanel",
            "aliases": [
              "NavigationBar",
              "NavigationPanel"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/windows-nav-preview.png",
                "alt": "NavigationBar 与 NavigationInterface 真实预览",
                "caption": "左：紧凑 NavigationBar / 右：展开态 NavigationInterface（含 NavigationPanel）"
              }
            ],
            "summary": "`NavigationInterface` 与 `NavigationPanel` 是 `FluentWindow` 内部使用的可展开侧栏导航组件；`NavigationBar` 为 Store 风格紧凑竖向图标导航栏。",
            "api": {
              "importPath": "from fluentkit import NavigationInterface, NavigationBar, NavigationPanel, NavigationItemPosition, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationInterface, NavigationBar, NavigationItemPosition, FluentIcon\n\nbar = NavigationBar()\nbar.addItem(\"home\", FluentIcon.HOME, \"Home\")\nbar.addItem(\"cfg\", FluentIcon.SETTING, \"Settings\", position=NavigationItemPosition.BOTTOM)\nbar.setCurrentItem(\"home\")\n\nnav = NavigationInterface(showMenuButton=True, showReturnButton=True)\nnav.addItem(\"overview\", FluentIcon.HOME, \"Overview\")"
          },
          {
            "id": "NavigationAvatarWidget",
            "name": "NavigationAvatarWidget",
            "origin": "official",
            "summary": "侧边导航栏头像组件（继承 `NavigationWidget`），常放置在导航栏底部用于展示当前用户头像与名称并响应点击打开账户菜单或个人页。",
            "api": {
              "importPath": "from fluentkit import NavigationAvatarWidget, NavigationItemPosition",
              "signature": "NavigationAvatarWidget(name: str, avatar: str | QPixmap | QImage = None, parent=None)",
              "methods": "`setName(name)`、`setAvatar(avatar)`",
              "signals": "继承 `NavigationWidget.clicked(bool)`、`selectedChanged(bool)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationInterface, NavigationAvatarWidget, NavigationItemPosition\n\nnav = NavigationInterface()\nnav.addWidget(\n    routeKey=\"avatar\",\n    widget=NavigationAvatarWidget(\"Liber\", \":/icon/images/logo.png\"),\n    onClick=lambda: print(\"open profile\"),\n    position=NavigationItemPosition.BOTTOM,\n)"
          },
          {
            "id": "NavigationTreeWidget",
            "name": "NavigationTreeWidget",
            "origin": "official",
            "summary": "支持多级折叠展开的侧边导航树状节点（继承 `NavigationTreeWidgetBase`），可嵌套子节点并记忆展开状态。",
            "api": {
              "importPath": "from fluentkit import NavigationTreeWidget, FluentIcon",
              "signature": "NavigationTreeWidget(icon, text: str, isSelectable: bool, parent=None)",
              "methods": "`addChild(child)`、`insertChild(index, child)`、`removeChild(child)`、`childItems()`、`setExpanded(isExpanded, ani=False)`、`isRoot()`、`isLeaf()`、`setRememberExpandState(remember)`",
              "signals": "`expanded()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationTreeWidget, FluentIcon\n\nroot = NavigationTreeWidget(FluentIcon.FOLDER, \"组件库\", isSelectable=False)\nchild = NavigationTreeWidget(FluentIcon.DOCUMENT, \"按钮文档\", isSelectable=True)\nroot.addChild(child)\nroot.setExpanded(True)"
          },
          {
            "id": "Pivot",
            "name": "Pivot / SegmentedWidget",
            "aliases": [
              "SegmentedWidget",
              "SegmentedToolWidget",
              "SegmentedToggleToolWidget"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/official-navigation.png",
                "alt": "Pivot 与 SegmentedWidget 预览",
                "caption": "上：Pivot 下划线导航 / 中：SegmentedWidget 分段器（下排为 TabBar / PipsPager）"
              }
            ],
            "summary": "`Pivot` 为下划线式轻量导航；`SegmentedWidget` 为带滑块胶囊分段选择器（另有图标版 `SegmentedToolWidget`、`SegmentedToggleToolWidget`）。",
            "api": {
              "importPath": "from fluentkit import Pivot, SegmentedWidget, SegmentedToolWidget, SegmentedToggleToolWidget",
              "methods": "`addItem(routeKey, text, onClick=None, icon=None)`、`setCurrentItem(routeKey)`",
              "signals": "`currentItemChanged(str)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import Pivot, SegmentedWidget\n\npivot = Pivot()\npivot.addItem(\"overview\", \"概览\")\npivot.addItem(\"api\", \"API\")\npivot.setCurrentItem(\"overview\")\n\nseg = SegmentedWidget()\nseg.addItem(\"day\", \"按天\")\nseg.addItem(\"week\", \"按周\")\nseg.setCurrentItem(\"week\")"
          },
          {
            "id": "BreadcrumbBar",
            "name": "BreadcrumbBar",
            "origin": "official",
            "images": [
              {
                "src": "assets/breadcrumb-preview.png",
                "alt": "BreadcrumbBar 真实面包屑预览",
                "caption": "BreadcrumbBar：Workspace > Docs > Widgets > BreadcrumbBar"
              }
            ],
            "summary": "层级路径面包屑，空间不足时自动折叠前置节点。",
            "api": {
              "importPath": "from fluentkit import BreadcrumbBar",
              "methods": "`addItem(routeKey, text)`、`setCurrentItem(routeKey)`、`clear()`",
              "signals": "`currentItemChanged(str)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import BreadcrumbBar\n\nbc = BreadcrumbBar()\nbc.addItem(\"root\", \"工作区\")\nbc.addItem(\"docs\", \"文档\")\nbc.currentItemChanged.connect(lambda key: print(\"jump:\", key))"
          }
        ]
      },
      {
        "title": "子类与基类速查",
        "widgets": [
          {
            "id": "NavigationWidget",
            "name": "NavigationWidget",
            "origin": "official",
            "summary": "所有侧边导航项的抽象基类（继承 `QWidget`），定义折叠态、选中态、文本颜色与指示条颜色协议，自定义导航项时继承此类。",
            "api": {
              "importPath": "from fluentkit import NavigationWidget",
              "signature": "NavigationWidget(isSelectable: bool, parent=None)",
              "methods": "`click()`、`setCompacted(isCompacted)`、`setSelected(isSelected)`、`setTextColor(light, dark)`、`setLightTextColor(color)`、`setDarkTextColor(color)`、`setIndicatorColor(light, dark)`、`indicatorRect()`",
              "signals": "`clicked(bool)`、`selectedChanged(bool)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationWidget\n\nclass CustomNavItem(NavigationWidget):\n    def __init__(self, parent=None):\n        super().__init__(isSelectable=True, parent=parent)\n        self.setFixedHeight(40)"
          },
          {
            "id": "NavigationPushButton",
            "name": "NavigationPushButton",
            "origin": "official",
            "summary": "标准侧边导航按钮（继承 `NavigationWidget`），用于 `NavigationInterface` / `NavigationPanel` 显示图标与文本。",
            "api": {
              "importPath": "from fluentkit import NavigationPushButton, FluentIcon",
              "signature": "NavigationPushButton(icon, text: str, isSelectable: bool, parent=None)",
              "methods": "`text()`、`setText(text)`、`icon()`、`setIcon(icon)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationPushButton, FluentIcon\n\nitem = NavigationPushButton(FluentIcon.HOME, \"首页\", isSelectable=True)"
          },
          {
            "id": "NavigationToolButton",
            "name": "NavigationToolButton",
            "origin": "official",
            "summary": "侧边导航栏紧凑图标工具按钮（继承 `NavigationPushButton`），用于顶部菜单按钮、返回按钮等纯图标操作。",
            "api": {
              "importPath": "from fluentkit import NavigationToolButton, FluentIcon",
              "signature": "NavigationToolButton(icon, parent=None)",
              "methods": "`setCompacted(isCompacted)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationToolButton, FluentIcon\n\nbtn = NavigationToolButton(FluentIcon.MENU)"
          },
          {
            "id": "NavigationBarPushButton",
            "name": "NavigationBarPushButton",
            "origin": "official",
            "summary": "`NavigationBar` 内部使用的竖向图标+文字导航按钮（继承 `NavigationPushButton`），支持单独指定选中态图标与颜色。",
            "api": {
              "importPath": "from fluentkit import NavigationBarPushButton, FluentIcon",
              "signature": "NavigationBarPushButton(icon, text: str, isSelectable: bool, selectedIcon=None, parent=None)",
              "methods": "`selectedIcon()`、`setSelectedIcon(icon)`、`setSelectedColor(light, dark)`、`setSelectedTextVisible(isVisible)`、`indicatorRect()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationBarPushButton, FluentIcon\n\nbtn = NavigationBarPushButton(FluentIcon.HOME, \"首页\", isSelectable=True, selectedIcon=FluentIcon.HOME_FILL)"
          },
          {
            "id": "NavigationSeparator",
            "name": "NavigationSeparator",
            "origin": "official",
            "summary": "侧边导航栏水平分隔线（继承 `NavigationWidget`），用于区分导航分组。",
            "api": {
              "importPath": "from fluentkit import NavigationSeparator",
              "signature": "NavigationSeparator(parent=None)",
              "methods": "`setCompacted(isCompacted)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationSeparator\n\nsep = NavigationSeparator()"
          },
          {
            "id": "BreadcrumbWidget",
            "name": "BreadcrumbWidget",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "面包屑按钮与省略按钮的共同基类（继承 `QWidget`），仅暴露 `clicked` 信号。",
            "api": {
              "importPath": "from fluentkit.components.navigation.breadcrumb import BreadcrumbWidget",
              "signature": "BreadcrumbWidget(parent=None)",
              "signals": "`clicked()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.navigation.breadcrumb import BreadcrumbWidget\n\nclass CustomCrumb(BreadcrumbWidget):\n    pass"
          },
          {
            "id": "BreadcrumbItem",
            "name": "BreadcrumbItem",
            "origin": "official",
            "summary": "`BreadcrumbBar` 的单个路径节点（继承 `BreadcrumbWidget`），管理 `routeKey`、文本、根节点与选中态。",
            "api": {
              "importPath": "from fluentkit import BreadcrumbItem",
              "signature": "BreadcrumbItem(routeKey: str, text: str, index: int, parent=None)",
              "methods": "`setText(text)`、`isRoot()`、`setSelected(isSelected)`、`setFont(font)`、`setSpacing(spacing)`",
              "signals": "继承 `BreadcrumbWidget.clicked()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import BreadcrumbItem\n\nitem = BreadcrumbItem(\"docs\", \"文档\", index=0)"
          },
          {
            "id": "PivotItem",
            "name": "PivotItem",
            "origin": "official",
            "summary": "`Pivot` 导航栏中的单项标签按钮（继承 `PushButton`），支持 `isSelected` 状态切换与 `itemClicked` 信号。",
            "api": {
              "importPath": "from fluentkit import PivotItem",
              "signature": "PivotItem(parent=None)",
              "methods": "`setSelected(isSelected)`",
              "signals": "`itemClicked(PivotItem)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PivotItem\n\nitem = PivotItem()\nitem.setText(\"概览\")\nitem.setSelected(True)"
          },
          {
            "id": "SegmentedItem",
            "name": "SegmentedItem",
            "origin": "official",
            "summary": "`SegmentedWidget` 的胶囊分段项（继承 `PivotItem`），复用 `setSelected()` 与 `itemClicked` 信号并采用分段样式。",
            "api": {
              "importPath": "from fluentkit import SegmentedItem",
              "signature": "SegmentedItem(parent=None)",
              "methods": "继承 `PivotItem.setSelected(isSelected)`",
              "signals": "继承 `PivotItem.itemClicked(PivotItem)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import SegmentedItem\n\nitem = SegmentedItem()\nitem.setText(\"按天\")"
          },
          {
            "id": "NavigationItemHeader",
            "name": "NavigationItemHeader / NavigationUserCard / NavigationDisplayMode",
            "aliases": [
              "NavigationUserCard",
              "NavigationDisplayMode"
            ],
            "origin": "official",
            "summary": "侧边导航分组标题 `NavigationItemHeader`、底部用户卡片 `NavigationUserCard`（v1.10.0 新增）以及导航展开模式枚举 `NavigationDisplayMode`（`MINIMAL` / `COMPACT` / `EXPAND` / `MENU` / `AUTO`）。",
            "api": {
              "importPath": "from fluentkit import NavigationItemHeader, NavigationUserCard, NavigationDisplayMode",
              "signature": "NavigationItemHeader(text, parent=None) / NavigationUserCard(parent=None)",
              "methods": "`NavigationItemHeader.setText(text)`、`setCompacted(bool)`；`NavigationUserCard.setTitle(text)`、`setSubtitle(text)`、`setAvatarIcon(icon)`、`setAvatarBackgroundColor(color)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationItemHeader, NavigationUserCard, NavigationDisplayMode, FluentIcon\n\nheader = NavigationItemHeader(\"工作区\")\ncard = NavigationUserCard()\ncard.setTitle(\"liber\")\ncard.setSubtitle(\"PySide6\")\ncard.setAvatarIcon(FluentIcon.ROBOT)"
          },
          {
            "id": "SegmentedToolItem",
            "name": "SegmentedToolItem / SegmentedToggleToolItem",
            "aliases": [
              "SegmentedToggleToolItem"
            ],
            "origin": "official",
            "summary": "`SegmentedToolWidget` 与 `SegmentedToggleToolWidget` 的内部按钮项实现，支持选中态切换与图标展示。",
            "api": {
              "importPath": "from fluentkit import SegmentedToolItem, SegmentedToggleToolItem",
              "signature": "SegmentedToolItem(parent=None) / SegmentedToggleToolItem(parent=None)",
              "methods": "`setSelected(bool)`",
              "signals": "`itemClicked(item)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import SegmentedToolWidget, SegmentedToggleToolWidget, FluentIcon\n\nseg = SegmentedToggleToolWidget()\nseg.addItem(\"list\", FluentIcon.MENU)\nseg.addItem(\"grid\", FluentIcon.TILES)"
          }
        ]
      },
      {
        "title": "扩展控件（PRO 对标）",
        "widgets": [
          {
            "id": "FilledNavigationBar",
            "name": "FilledNavigationBar",
            "origin": "custom",
            "summary": "填充导航栏。可通过 `from fluentkit import FilledNavigationBar` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import FilledNavigationBar",
              "signature": "FilledNavigationBar(parent=None)",
              "methods": "`removeWidget`, `insertItem`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "FilledNavigationBar 示例",
            "code": "from fluentkit import FilledNavigationBar\n\nwidget = FilledNavigationBar()",
            "images": [
              {
                "src": "assets/widgets/navigation-widgets/FilledNavigationBar.png",
                "alt": "FilledNavigationBar 控件截图",
                "caption": "FilledNavigationBar"
              }
            ]
          },
          {
            "id": "FilledMSNavigationBar",
            "name": "FilledMSNavigationBar",
            "origin": "custom",
            "summary": "填充微软商店样式导航栏。可通过 `from fluentkit import FilledMSNavigationBar` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import FilledMSNavigationBar",
              "signature": "FilledMSNavigationBar(parent=None)",
              "methods": "`removeWidget`, `insertItem`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "FilledMSNavigationBar 示例",
            "code": "from fluentkit import FilledMSNavigationBar\n\nwidget = FilledMSNavigationBar()",
            "images": [
              {
                "src": "assets/widgets/navigation-widgets/FilledMSNavigationBar.png",
                "alt": "FilledMSNavigationBar 控件截图",
                "caption": "FilledMSNavigationBar"
              }
            ]
          },
          {
            "id": "ExclusiveLiteFilter",
            "name": "ExclusiveLiteFilter",
            "origin": "custom",
            "summary": "互斥过滤器。可通过 `from fluentkit import ExclusiveLiteFilter` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ExclusiveLiteFilter",
              "signature": "ExclusiveLiteFilter(items=None, parent=None, *, deselectable=False)",
              "methods": "`setDeselectable`, `setCurrentIndex`, `setCurrentText`, `clearSelection`",
              "signals": "`currentChanged`, `selectionChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ExclusiveLiteFilter 示例",
            "code": "from fluentkit import ExclusiveLiteFilter\n\nwidget = ExclusiveLiteFilter([\"设计\", \"开发\"])",
            "images": [
              {
                "src": "assets/widgets/navigation-widgets/ExclusiveLiteFilter.png",
                "alt": "ExclusiveLiteFilter 控件截图",
                "caption": "ExclusiveLiteFilter"
              }
            ]
          },
          {
            "id": "MultiSelectionLiteFilter",
            "name": "MultiSelectionLiteFilter",
            "origin": "custom",
            "summary": "多选过滤器。可通过 `from fluentkit import MultiSelectionLiteFilter` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import MultiSelectionLiteFilter",
              "signature": "MultiSelectionLiteFilter(items=None, parent=None)",
              "methods": "`setItemSelected`, `setSelectedIndexes`, `setSelectedTexts`, `clearSelection`",
              "signals": "`itemToggled`, `selectionChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "MultiSelectionLiteFilter 示例",
            "code": "from fluentkit import MultiSelectionLiteFilter\n\nwidget = MultiSelectionLiteFilter([\"设计\", \"开发\"])",
            "images": [
              {
                "src": "assets/widgets/navigation-widgets/MultiSelectionLiteFilter.png",
                "alt": "MultiSelectionLiteFilter 控件截图",
                "caption": "MultiSelectionLiteFilter"
              }
            ]
          },
          {
            "id": "OutlinedExclusiveLiteFilter",
            "name": "OutlinedExclusiveLiteFilter",
            "origin": "custom",
            "summary": "描边互斥过滤器。可通过 `from fluentkit import OutlinedExclusiveLiteFilter` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import OutlinedExclusiveLiteFilter",
              "signature": "OutlinedExclusiveLiteFilter(items=None, parent=None, *, deselectable=False)",
              "methods": "`setDeselectable`, `setCurrentIndex`, `setCurrentText`, `clearSelection`",
              "signals": "`currentChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "OutlinedExclusiveLiteFilter 示例",
            "code": "from fluentkit import OutlinedExclusiveLiteFilter\n\nwidget = OutlinedExclusiveLiteFilter([\"设计\", \"开发\"])",
            "images": [
              {
                "src": "assets/widgets/navigation-widgets/OutlinedExclusiveLiteFilter.png",
                "alt": "OutlinedExclusiveLiteFilter 控件截图",
                "caption": "OutlinedExclusiveLiteFilter"
              }
            ]
          },
          {
            "id": "OutlinedMultiSelectionLiteFilter",
            "name": "OutlinedMultiSelectionLiteFilter",
            "origin": "custom",
            "summary": "描边多选过滤器。可通过 `from fluentkit import OutlinedMultiSelectionLiteFilter` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import OutlinedMultiSelectionLiteFilter",
              "signature": "OutlinedMultiSelectionLiteFilter(items=None, parent=None)",
              "methods": "`setItemSelected`, `setSelectedIndexes`, `setSelectedTexts`, `clearSelection`",
              "signals": "`itemToggled`"
            },
            "codeKind": "snippet",
            "codeTitle": "OutlinedMultiSelectionLiteFilter 示例",
            "code": "from fluentkit import OutlinedMultiSelectionLiteFilter\n\nwidget = OutlinedMultiSelectionLiteFilter([\"设计\", \"开发\"])",
            "images": [
              {
                "src": "assets/widgets/navigation-widgets/OutlinedMultiSelectionLiteFilter.png",
                "alt": "OutlinedMultiSelectionLiteFilter 控件截图",
                "caption": "OutlinedMultiSelectionLiteFilter"
              }
            ]
          }
        ]
      }
    ]
  },
  {
    "id": "feedback",
    "title": "消息条与徽标",
    "category": "反馈与浮层",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{info_bar, info_badge, state_tool_tip}",
    "origin": "official",
    "lead": "覆盖非阻塞通知消息条、数字/红点徽标与后台任务状态浮窗。",
    "widgets": [
      {
        "id": "InfoBar",
        "name": "InfoBar",
        "origin": "official",
        "images": [
          {
            "src": "assets/official-feedback.png",
            "alt": "InfoBar 消息条与徽标预览",
            "caption": "上方两条为 InfoBar（Success / Warning），左下为 InfoBadge / DotInfoBadge"
          }
        ],
        "summary": "提供 `info`、`success`、`warning`、`error` 四个便捷类方法，支持自动消失、手动关闭与 6 个停靠方位（`InfoBarPosition`）。嵌入普通布局时使用 `position=InfoBarPosition.NONE`。",
        "api": {
          "importPath": "from fluentkit import InfoBar, InfoBarPosition"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import InfoBar, InfoBarPosition\n\n# window 为有效的父级 QWidget\nInfoBar.success(\n    title=\"保存成功\",\n    content=\"配置已写入本地文件\",\n    position=InfoBarPosition.TOP_RIGHT,\n    duration=2500,\n    parent=window\n)"
      },
      {
        "id": "InfoBadge",
        "name": "InfoBadge / DotInfoBadge / IconInfoBadge",
        "aliases": [
          "DotInfoBadge",
          "IconInfoBadge"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/official-feedback.png",
            "alt": "InfoBadge 与 DotInfoBadge 预览",
            "caption": "共用反馈图：NEW / 12 / 3 为 InfoBadge，蓝点为 DotInfoBadge"
          }
        ],
        "summary": "展示未读计数、状态标签或圆点提醒，可通过 `InfoBadge.make(...)` 贴合目标控件边角。",
        "api": {
          "importPath": "from fluentkit import InfoBadge, DotInfoBadge, IconInfoBadge"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import InfoBadge, DotInfoBadge\n\nbadge = InfoBadge.error(\"3\")\ndot = DotInfoBadge.info()"
      },
      {
        "id": "StateToolTip",
        "name": "StateToolTip",
        "origin": "official",
        "images": [
          {
            "src": "assets/flyout-menu-preview.png",
            "alt": "StateToolTip 实拍预览",
            "caption": "右侧为 StateToolTip 正在导出状态浮窗"
          }
        ],
        "summary": "悬浮在窗口角落展示耗时后台任务状态，完成后调用 `setState(True)` 自动切换勾选并退出。",
        "api": {
          "importPath": "from fluentkit import StateToolTip",
          "signature": "StateToolTip(title, content, parent=None)",
          "methods": "`setTitle(t)`、`setContent(c)`、`setState(isDone)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import StateToolTip\n\n# window 为有效的父级 QWidget\ntip = StateToolTip(\"正在导出\", \"请稍候...\", parent=window)\ntip.move(tip.getSuitablePos())\ntip.show()"
      },
      {
        "id": "Toast",
        "name": "Toast",
        "origin": "custom",
        "summary": "吐司通知。可通过 `from fluentkit import Toast` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import Toast",
          "signature": "Toast(title, content='', icon=InfoBarIcon.INFORMATION, duration=3000, isClosable=True, pauseOnHover=True, position=InfoBarPosition.TOP_RIGHT, parent=None)",
          "methods": "`setTitle`, `setContent`, `setIcon`, `setDuration`",
          "signals": "`closed`, `clicked`, `timedOut`"
        },
        "codeKind": "snippet",
        "codeTitle": "Toast 示例",
        "code": "from fluentkit import Toast\n\nwidget = Toast(\"文件校验\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/feedback/Toast.png",
            "alt": "Toast 控件截图",
            "caption": "Toast"
          }
        ]
      },
      {
        "id": "ProgressToast",
        "name": "ProgressToast",
        "origin": "custom",
        "summary": "进度吐司通知。可通过 `from fluentkit import ProgressToast` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import ProgressToast",
          "signature": "ProgressToast(title, content='', icon=InfoBarIcon.INFORMATION, minimum=0, maximum=100, duration=-1, isClosable=True, autoCloseOnFinish=False, position=InfoBarPosition.TOP_RIGHT, parent=None)",
          "methods": "`setRange`, `setValue`, `setProgress`, `setPercentVisible`",
          "signals": "`valueChanged`, `finished`, `closed`"
        },
        "codeKind": "snippet",
        "codeTitle": "ProgressToast 示例",
        "code": "from fluentkit import ProgressToast\n\nwidget = ProgressToast(\"文件校验\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/feedback/ProgressToast.png",
            "alt": "ProgressToast 控件截图",
            "caption": "ProgressToast"
          }
        ]
      },
      {
        "id": "IndeterminateProgressToast",
        "name": "IndeterminateProgressToast",
        "origin": "custom",
        "summary": "不确定进度吐司通知。可通过 `from fluentkit import IndeterminateProgressToast` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import IndeterminateProgressToast",
          "signature": "IndeterminateProgressToast(title, content='', icon=InfoBarIcon.INFORMATION, duration=-1, isClosable=True, position=InfoBarPosition.TOP_RIGHT, parent=None, start=True)",
          "methods": "`start`, `setTitle`, `setContent`, `setIcon`",
          "signals": "`closed`, `clicked`, `timedOut`"
        },
        "codeKind": "snippet",
        "codeTitle": "IndeterminateProgressToast 示例",
        "code": "from fluentkit import IndeterminateProgressToast\n\nwidget = IndeterminateProgressToast(\"文件校验\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/feedback/IndeterminateProgressToast.png",
            "alt": "IndeterminateProgressToast 控件截图",
            "caption": "IndeterminateProgressToast"
          }
        ]
      },
      {
        "id": "SimpleToastView",
        "name": "SimpleToastView",
        "origin": "custom",
        "summary": "简易吐司通知视图。可通过 `from fluentkit import SimpleToastView` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import SimpleToastView",
          "signature": "SimpleToastView(text='', icon=None, title='', isClosable=False, parent=None)",
          "methods": "`setText`, `setTitle`, `setClosable`, `setBorderRadius`",
          "signals": "`closed`"
        },
        "codeKind": "snippet",
        "codeTitle": "SimpleToastView 示例",
        "code": "from fluentkit import SimpleToastView\n\nwidget = SimpleToastView(\"保存完成\")",
        "images": [
          {
            "src": "assets/widgets/feedback/SimpleToastView.png",
            "alt": "SimpleToastView 控件截图",
            "caption": "SimpleToastView"
          }
        ]
      },
      {
        "id": "ProgressInfoBar",
        "name": "ProgressInfoBar",
        "origin": "custom",
        "summary": "进度消息条。可通过 `from fluentkit import ProgressInfoBar` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import ProgressInfoBar",
          "signature": "ProgressInfoBar(icon, title, content='', orient=Qt.Vertical, isClosable=True, duration=-1, position=InfoBarPosition.TOP_RIGHT, parent=None, minimum=0, maximum=100, autoCloseOnFinish=False)",
          "methods": "`setRange`, `setValue`, `setProgress`, `setProgressTextVisible`",
          "signals": "`valueChanged`, `finished`"
        },
        "codeKind": "snippet",
        "codeTitle": "ProgressInfoBar 示例",
        "code": "from fluentkit import ProgressInfoBar, InfoBarIcon\n\nwidget = ProgressInfoBar(InfoBarIcon.INFORMATION, \"进度\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/feedback/ProgressInfoBar.png",
            "alt": "ProgressInfoBar 控件截图",
            "caption": "ProgressInfoBar"
          }
        ]
      },
      {
        "id": "RoundProgressInfoBar",
        "name": "RoundProgressInfoBar",
        "origin": "custom",
        "summary": "圆角进度消息条。可通过 `from fluentkit import RoundProgressInfoBar` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import RoundProgressInfoBar",
          "signature": "RoundProgressInfoBar(icon, title, content='', orient=Qt.Horizontal, isClosable=True, duration=-1, position=InfoBarPosition.TOP_RIGHT, parent=None, minimum=0, maximum=100, autoCloseOnFinish=False)",
          "methods": "`setRange`, `setValue`, `pause`, `setProgress`",
          "signals": "`valueChanged`, `finished`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundProgressInfoBar 示例",
        "code": "from fluentkit import RoundProgressInfoBar, InfoBarIcon\n\nwidget = RoundProgressInfoBar(InfoBarIcon.INFORMATION, \"进度\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/widgets/feedback/RoundProgressInfoBar.png",
            "alt": "RoundProgressInfoBar 控件截图",
            "caption": "RoundProgressInfoBar"
          }
        ]
      },
      {
        "id": "NoInternetStatusWidget",
        "name": "NoInternetStatusWidget",
        "origin": "custom",
        "summary": "无网络连接状态组件。可通过 `from fluentkit import NoInternetStatusWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import NoInternetStatusWidget",
          "signature": "NoInternetStatusWidget(title='无网络连接', description='无法连接到网络，请检查您的网络设置后重试。', retryText='重试', parent=None, *, showRetryButton=True, icon=None)",
          "methods": "`setRetryText`, `setShowRetryButton`",
          "signals": "`retryRequested`"
        },
        "codeKind": "snippet",
        "codeTitle": "NoInternetStatusWidget 示例",
        "code": "from fluentkit import NoInternetStatusWidget\n\nwidget = NoInternetStatusWidget()",
        "images": [
          {
            "src": "assets/widgets/feedback/NoInternetStatusWidget.png",
            "alt": "NoInternetStatusWidget 控件截图",
            "caption": "NoInternetStatusWidget"
          }
        ]
      },
      {
        "id": "ArticleSkeleton",
        "name": "ArticleSkeleton",
        "origin": "custom",
        "summary": "文章信息骨架。可通过 `from fluentkit import ArticleSkeleton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import ArticleSkeleton",
          "signature": "ArticleSkeleton(parent=None, showImage=True, showMeta=True, lineCount=3, animated=True)",
          "methods": "`setShowImage`, `setShowMeta`, `setLineCount`, `setAnimated`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "ArticleSkeleton 示例",
        "code": "from fluentkit import ArticleSkeleton\n\nwidget = ArticleSkeleton()",
        "images": [
          {
            "src": "assets/widgets/feedback/ArticleSkeleton.png",
            "alt": "ArticleSkeleton 控件截图",
            "caption": "ArticleSkeleton"
          }
        ]
      },
      {
        "id": "CirclePersonaSkeleton",
        "name": "CirclePersonaSkeleton",
        "origin": "custom",
        "summary": "圆形用户信息骨架。可通过 `from fluentkit import CirclePersonaSkeleton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import CirclePersonaSkeleton",
          "signature": "CirclePersonaSkeleton(parent=None, avatarSize=44, lineCount=2, showAction=False, animated=True)",
          "methods": "`setAvatarSize`, `setLineCount`, `setShowAction`, `setAnimated`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "CirclePersonaSkeleton 示例",
        "code": "from fluentkit import CirclePersonaSkeleton\n\nwidget = CirclePersonaSkeleton()",
        "images": [
          {
            "src": "assets/widgets/feedback/CirclePersonaSkeleton.png",
            "alt": "CirclePersonaSkeleton 控件截图",
            "caption": "CirclePersonaSkeleton"
          }
        ]
      },
      {
        "id": "SquarePersonaSkeleton",
        "name": "SquarePersonaSkeleton",
        "origin": "custom",
        "summary": "方形用户信息骨架。可通过 `from fluentkit import SquarePersonaSkeleton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import SquarePersonaSkeleton",
          "signature": "SquarePersonaSkeleton(parent=None, avatarSize=44, avatarRadius=8, lineCount=2, showAction=False, animated=True)",
          "methods": "`setAvatarSize`, `setAvatarRadius`, `setLineCount`, `setShowAction`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "SquarePersonaSkeleton 示例",
        "code": "from fluentkit import SquarePersonaSkeleton\n\nwidget = SquarePersonaSkeleton()",
        "images": [
          {
            "src": "assets/widgets/feedback/SquarePersonaSkeleton.png",
            "alt": "SquarePersonaSkeleton 控件截图",
            "caption": "SquarePersonaSkeleton"
          }
        ]
      },
      {
        "id": "StarWidget",
        "name": "StarWidget",
        "origin": "custom",
        "summary": "星型组件。可通过 `from fluentkit import StarWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import StarWidget",
          "signature": "StarWidget(fillRatio=1.0, size=24, parent=None, interactive=False)",
          "methods": "`setFillRatio`, `setStarSize`, `setActiveColor`, `setInactiveColor`",
          "signals": "`clicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "StarWidget 示例",
        "code": "from fluentkit import StarWidget\n\nwidget = StarWidget()",
        "images": [
          {
            "src": "assets/widgets/feedback/StarWidget.png",
            "alt": "StarWidget 控件截图",
            "caption": "StarWidget"
          }
        ]
      },
      {
        "id": "SingleScoreWidget",
        "name": "SingleScoreWidget",
        "origin": "custom",
        "summary": "评分组件。可通过 `from fluentkit import SingleScoreWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import SingleScoreWidget",
          "signature": "SingleScoreWidget(maxScore=5, score=0.0, allowHalf=True, readOnly=False, starSize=24, spacing=4, showValueText=False, allowClear=False, parent=None)",
          "methods": "`setScore`, `setMaxScore`, `setReadOnly`, `setAllowHalf`",
          "signals": "`scoreChanged`, `hoverScoreChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "SingleScoreWidget 示例",
        "code": "from fluentkit import SingleScoreWidget\n\nwidget = SingleScoreWidget()",
        "images": [
          {
            "src": "assets/widgets/feedback/SingleScoreWidget.png",
            "alt": "SingleScoreWidget 控件截图",
            "caption": "SingleScoreWidget"
          }
        ]
      },
      {
        "id": "MultiScoreWidget",
        "name": "MultiScoreWidget",
        "origin": "custom",
        "summary": "可交互评分组件。可通过 `from fluentkit import MultiScoreWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import MultiScoreWidget",
          "signature": "MultiScoreWidget(items=None, maxScore=5, allowHalf=True, readOnly=False, showAverage=True, starSize=20, parent=None)",
          "methods": "`setItems`, `addItem`, `removeItem`, `setScore`",
          "signals": "`scoreChanged`, `scoresChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiScoreWidget 示例",
        "code": "from fluentkit import MultiScoreWidget\n\nwidget = MultiScoreWidget([(\"体验\", 4.5), (\"速度\", 4)])",
        "images": [
          {
            "src": "assets/widgets/feedback/MultiScoreWidget.png",
            "alt": "MultiScoreWidget 控件截图",
            "caption": "MultiScoreWidget"
          }
        ]
      },
      {
        "id": "FeedbackHelpers",
        "name": "InfoLevel / InfoBadgePosition / InfoBadgeManager / InfoBarManager",
        "aliases": [
          "InfoLevel",
          "InfoBadgePosition",
          "InfoBadgeManager",
          "InfoBarManager"
        ],
        "origin": "official",
        "summary": "信息徽标与消息条配套的语义级别枚举、角标定位枚举及布局管理器（用于在目标控件四周自动排布多个 `InfoBadge` 或堆叠 `InfoBar`）。",
        "api": {
          "importPath": "from fluentkit import InfoLevel, InfoBadgePosition, InfoBadgeManager, InfoBarManager",
          "methods": "`InfoLevel`（`INFOAMTION` / `SUCCESS` / `ATTENTION` / `WARNING` / `ERROR`）；`InfoBadgePosition`（`TOP_RIGHT` / `BOTTOM_RIGHT` / `RIGHT` 等）；`InfoBadgeManager.make(position, target, badge)`；`InfoBarManager.make(position)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import InfoLevel, InfoBadgePosition, InfoBadge, PushButton\n\nbtn = PushButton(\"消息\")\nbadge = InfoBadge.attension(3, parent=btn, target=btn, position=InfoBadgePosition.TOP_RIGHT)"
      }
    ]
  },
  {
    "id": "flyout-menu",
    "title": "提示、浮出与菜单",
    "category": "反馈与浮层",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{tool_tip, teaching_tip, flyout, menu}",
    "origin": "official",
    "lead": "涵盖 `ToolTip` 与悬停提示过滤器、带箭头引导气泡（`TeachingTip`、`TeachingTipView`、`PopupTeachingTip`）、轻量浮窗（`Flyout`、`FlyoutView`）与圆角菜单家族。",
    "widgetGroups": [
      {
        "title": "提示、浮出与菜单控件",
        "widgets": [
          {
            "id": "ToolTipFilter",
            "name": "ToolTipFilter / TeachingTip / Flyout",
            "aliases": [
              "FlyoutView",
              "TeachingTipView",
              "TeachingTip",
              "PopupTeachingTip",
              "Flyout"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/flyout-menu-preview.png",
                "alt": "FlyoutView 与 StateToolTip 预览",
                "caption": "左：FlyoutView 自定义内容浮层；右：StateToolTip"
              }
            ],
            "summary": "`ToolTipFilter` 通过事件过滤器启用 Fluent 悬停提示；`TeachingTip` / `PopupTeachingTip`（内容视图 `TeachingTipView`）带指向箭头；`Flyout`（内容视图 `FlyoutView`）适合轻量自定义交互面板。",
            "api": {
              "importPath": "from fluentkit import ToolTipFilter, ToolTipPosition, TeachingTip, TeachingTipView, PopupTeachingTip, Flyout, FlyoutView, FluentIcon"
            },
            "codeKind": "standalone",
            "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom fluentkit import PushButton, ToolTipFilter, ToolTipPosition, Flyout, FluentIcon\n\napp = QApplication(sys.argv)\nwindow = QWidget()\nwindow.resize(420, 260)\nbtn = PushButton(\"点击提示\", window)\nbtn.setToolTip(\"打开高级设置\")\nbtn.installEventFilter(ToolTipFilter(btn, showDelay=200, position=ToolTipPosition.TOP))\n\nlayout = QVBoxLayout(window)\nlayout.addWidget(btn)\nbtn.clicked.connect(lambda: Flyout.create(\n    icon=FluentIcon.INFO,\n    title=\"提示\",\n    content=\"已自动保存草稿\",\n    target=btn,\n    parent=window\n))\nwindow.show()\nsys.exit(app.exec())"
          },
          {
            "id": "ToolTip",
            "name": "ToolTip",
            "origin": "official",
            "summary": "Fluent 风格悬浮提示气泡本体（继承 `QFrame`），可单独创建并在指定目标控件旁定位显示；通常配合 `ToolTipFilter` 按延迟自动弹出与隐藏。",
            "api": {
              "importPath": "from fluentkit import ToolTip, ToolTipPosition",
              "signature": "ToolTip(text='', parent=None)",
              "methods": "`text()`、`setText(text)`、`duration()`、`setDuration(duration)`、`adjustPos(widget, position)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import ToolTip, ToolTipPosition\n\n# window 为父级 QWidget，btn 为目标按钮\ntip = ToolTip(\"快捷键：Ctrl+K\", parent=window)\ntip.setDuration(2000)\ntip.adjustPos(btn, ToolTipPosition.TOP)\ntip.show()"
          },
          {
            "id": "RoundMenu",
            "name": "RoundMenu / CheckableMenu / SystemTrayMenu",
            "aliases": [
              "CheckableMenu",
              "SystemTrayMenu",
              "CheckableSystemTrayMenu",
              "LineEditMenu"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/round-menu-preview.png",
                "alt": "RoundMenu 展开圆角菜单预览",
                "caption": "RoundMenu：带图标、分割线与柔和阴影的圆角菜单"
              }
            ],
            "summary": "带圆角、阴影与入场动画的菜单，另含 `CheckableSystemTrayMenu` 与输入框右键菜单 `LineEditMenu`（`DWMMenu` 为 Windows 内部基类）。",
            "api": {
              "importPath": "from fluentkit import RoundMenu, CheckableMenu, SystemTrayMenu, CheckableSystemTrayMenu, LineEditMenu, Action, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import RoundMenu, Action, FluentIcon\n\n# window 为父级 QWidget\nmenu = RoundMenu(parent=window)\nmenu.addAction(Action(FluentIcon.COPY, \"复制\"))\nmenu.addAction(Action(FluentIcon.PASTE, \"粘贴\"))"
          }
        ]
      },
      {
        "title": "子类与基类速查",
        "widgets": [
          {
            "id": "CompleterMenu",
            "name": "CompleterMenu",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "`LineEdit` 自动补全弹出菜单（继承 `RoundMenu`），支持绑定 `QAbstractItemModel` 或字符串列表并响应候选激活。",
            "api": {
              "importPath": "from fluentkit.components.widgets.line_edit import CompleterMenu",
              "signature": "CompleterMenu(lineEdit: LineEdit)",
              "methods": "`setCompletion(model, column=0)`、`setItems(items)`、`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`、`popup()`",
              "signals": "`activated(str)`、`indexActivated(QModelIndex)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import LineEdit\nfrom fluentkit.components.widgets.line_edit import CompleterMenu\n\nedit = LineEdit()\ncompleter = CompleterMenu(edit)\ncompleter.setItems([\"Python\", \"PySide6\", \"PySide6-Fluent-Kit\"])"
          },
          {
            "id": "TextEditMenu",
            "name": "TextEditMenu",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "多行文本编辑框 `QTextEdit` 专用的 Fluent 右键菜单（继承 `EditMenu`），内置撤销/剪切/复制/粘贴/全选等动作。",
            "api": {
              "importPath": "from fluentkit.components.widgets.menu import TextEditMenu",
              "signature": "TextEditMenu(parent: QTextEdit)",
              "methods": "`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TextEdit\nfrom fluentkit.components.widgets.menu import TextEditMenu\n\neditor = TextEdit()\nmenu = TextEditMenu(editor)"
          },
          {
            "id": "FlyoutMenuHelpers",
            "name": "TeachingTipTailPosition / FlyoutAnimation* / Menu*Delegate",
            "aliases": [
              "TeachingTipTailPosition",
              "FlyoutAnimationType",
              "FlyoutAnimationManager",
              "MenuAnimationManager",
              "MenuItemDelegate",
              "IndicatorMenuItemDelegate",
              "ShortcutMenuItemDelegate"
            ],
            "origin": "official",
            "summary": "提示气泡尾巴方向、浮出与菜单动画策略以及 `RoundMenu` 三种菜单项绘制委托（标准 / 指示条 / 快捷键右对齐）。",
            "api": {
              "importPath": "from fluentkit import TeachingTipTailPosition, FlyoutAnimationType, FlyoutAnimationManager, MenuAnimationManager, MenuItemDelegate, IndicatorMenuItemDelegate, ShortcutMenuItemDelegate"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TeachingTipTailPosition, FlyoutAnimationType, RoundMenu, IndicatorMenuItemDelegate\n\nmenu = RoundMenu()\nmenu.view.setItemDelegate(IndicatorMenuItemDelegate())"
          }
        ]
      }
    ]
  },
  {
    "id": "progress",
    "title": "进度指示",
    "category": "反馈与浮层",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{progress_bar, progress_ring}",
    "origin": "official",
    "lead": "提供确定进度与不确定加载态两种线形与环形指示器。",
    "widgets": [
      {
        "id": "ProgressBar",
        "name": "ProgressBar / IndeterminateProgressBar",
        "aliases": [
          "IndeterminateProgressBar"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/progress-preview.png",
            "alt": "进度条与环形进度预览",
            "caption": "上：ProgressBar / IndeterminateProgressBar；下：ProgressRing / IndeterminateProgressRing"
          }
        ],
        "summary": "线性进度条，支持 `pause()`、`resume()`、`error()` 语义状态切换。",
        "api": {
          "importPath": "from fluentkit import ProgressBar, IndeterminateProgressBar"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ProgressBar, IndeterminateProgressBar\n\nbar = ProgressBar()\nbar.setValue(68)\nloading = IndeterminateProgressBar()"
      },
      {
        "id": "ProgressRing",
        "name": "ProgressRing / IndeterminateProgressRing",
        "aliases": [
          "IndeterminateProgressRing"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/progress-preview.png",
            "alt": "ProgressRing 与加载环预览",
            "caption": "共用进度图：下排为 ProgressRing（72%）与 IndeterminateProgressRing"
          }
        ],
        "summary": "环形进度指示器，`ProgressRing` 支持 `setTextVisible(True)` 显示百分比文本。",
        "api": {
          "importPath": "from fluentkit import ProgressRing, IndeterminateProgressRing"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ProgressRing, IndeterminateProgressRing\n\nring = ProgressRing()\nring.setValue(72)\nring.setTextVisible(True)\nring.setFixedSize(64, 64)\nspinner = IndeterminateProgressRing()"
      },
      {
        "id": "FilledProgressBar",
        "name": "FilledProgressBar",
        "origin": "custom",
        "summary": "填充进度条。可通过 `from fluentkit import FilledProgressBar` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import FilledProgressBar",
          "signature": "FilledProgressBar(parent=None, useAni=True, height=18)",
          "methods": "`setVal`, `setUseAni`, `setBorderRadius`, `setCustomBarColor`",
          "signals": "`valueChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FilledProgressBar 示例",
        "code": "from fluentkit import FilledProgressBar\n\nwidget = FilledProgressBar()",
        "images": [
          {
            "src": "assets/widgets/progress/FilledProgressBar.png",
            "alt": "FilledProgressBar 控件截图",
            "caption": "FilledProgressBar"
          }
        ]
      },
      {
        "id": "ProgressPushButton",
        "name": "ProgressPushButton",
        "origin": "custom",
        "summary": "进度按钮。可通过 `from fluentkit import ProgressPushButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import ProgressPushButton",
          "signature": "ProgressPushButton(text='', parent=None, icon=None, minimum=0, maximum=100, useAni=True)",
          "methods": "`setRange`, `setValue`, `setProgress`, `setUseAni`",
          "signals": "`valueChanged`, `progressChanged`, `finished`"
        },
        "codeKind": "snippet",
        "codeTitle": "ProgressPushButton 示例",
        "code": "from fluentkit import ProgressPushButton\n\nwidget = ProgressPushButton(\"保存\")\nwidget.setValue(60)",
        "images": [
          {
            "src": "assets/widgets/progress/ProgressPushButton.png",
            "alt": "ProgressPushButton 控件截图",
            "caption": "ProgressPushButton"
          }
        ]
      },
      {
        "id": "IndeterminateProgressPushButton",
        "name": "IndeterminateProgressPushButton",
        "origin": "custom",
        "summary": "加载状态按钮。可通过 `from fluentkit import IndeterminateProgressPushButton` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import IndeterminateProgressPushButton",
          "signature": "IndeterminateProgressPushButton(text='', parent=None, icon=None, loadingText='', disableWhileLoading=True)",
          "methods": "`setText`, `setLoadingText`, `setLoading`, `start`",
          "signals": "`loadingChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "IndeterminateProgressPushButton 示例",
        "code": "from fluentkit import IndeterminateProgressPushButton\n\nwidget = IndeterminateProgressPushButton(\"保存\")\nwidget.start()",
        "images": [
          {
            "src": "assets/widgets/progress/IndeterminateProgressPushButton.png",
            "alt": "IndeterminateProgressPushButton 控件截图",
            "caption": "IndeterminateProgressPushButton"
          }
        ]
      },
      {
        "id": "StepProgressBar",
        "name": "StepProgressBar",
        "origin": "custom",
        "summary": "步骤进度条。可通过 `from fluentkit import StepProgressBar` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import StepProgressBar",
          "signature": "StepProgressBar(steps=None, parent=None, orientation=Qt.Horizontal)",
          "methods": "`setSteps`, `addStep`, `setCurrentStep`, `nextStep`",
          "signals": "`currentStepChanged`, `stepClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "StepProgressBar 示例",
        "code": "from fluentkit import StepProgressBar\n\nwidget = StepProgressBar([\"选择文件\", \"校验\", \"完成\"])\nwidget.setCurrentStep(1)",
        "images": [
          {
            "src": "assets/widgets/progress/StepProgressBar.png",
            "alt": "StepProgressBar 控件截图",
            "caption": "StepProgressBar"
          }
        ]
      },
      {
        "id": "MultiSegmentProgressRing",
        "name": "MultiSegmentProgressRing",
        "origin": "custom",
        "summary": "分段进度环。可通过 `from fluentkit import MultiSegmentProgressRing` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import MultiSegmentProgressRing",
          "signature": "MultiSegmentProgressRing(parent=None, strokeWidth=10, gapAngle=2.0, useAni=True)",
          "methods": "`setSegments`, `addSegment`, `clearSegments`, `setTotal`",
          "signals": "`segmentsChanged`, `segmentClicked`, `segmentHovered`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiSegmentProgressRing 示例",
        "code": "from fluentkit import MultiSegmentProgressRing\n\nwidget = MultiSegmentProgressRing()",
        "images": [
          {
            "src": "assets/widgets/progress/MultiSegmentProgressRing.png",
            "alt": "MultiSegmentProgressRing 控件截图",
            "caption": "MultiSegmentProgressRing"
          }
        ]
      },
      {
        "id": "RadialGauge",
        "name": "RadialGauge",
        "origin": "custom",
        "summary": "仪表盘。可通过 `from fluentkit import RadialGauge` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import RadialGauge",
          "signature": "RadialGauge(parent=None, minimum=0.0, maximum=100.0, unit='', title='', useAni=True)",
          "methods": "`setRange`, `setValue`, `setUnit`, `setTitle`",
          "signals": "`valueChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "RadialGauge 示例",
        "code": "from fluentkit import RadialGauge\n\nwidget = RadialGauge()",
        "images": [
          {
            "src": "assets/widgets/progress/RadialGauge.png",
            "alt": "RadialGauge 控件截图",
            "caption": "RadialGauge"
          }
        ]
      }
    ]
  },
  {
    "id": "data-views",
    "title": "列表、树与表格",
    "category": "数据视图与滚动",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{list_view, tree_view, table_view, cycle_list_widget}",
    "origin": "enhanced",
    "lead": "统一 Qt 视图控件的 Fluent 委托与平滑滚动；二开版新增三态智能排序表格方案。",
    "widgets": [
      {
        "id": "ListAndTree",
        "name": "ListWidget / ListView / TreeWidget / TreeView",
        "aliases": [
          "ListWidget",
          "ListView",
          "TreeWidget",
          "TreeView",
          "CycleListWidget"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/official-data-views.png",
            "alt": "列表、树与表格预览",
            "caption": "左：ListWidget / 中：TreeWidget / 右：TableWidget"
          }
        ],
        "summary": "内置选中指示竖条、悬停底色与圆角行高亮；时间滚轮底层列表 `CycleListWidget` 也可直接复用。",
        "api": {
          "importPath": "from fluentkit import ListWidget, ListView, TreeWidget, TreeView, CycleListWidget"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtWidgets import QListWidgetItem\nfrom fluentkit import ListWidget\n\nlw = ListWidget()\nlw.addItem(QListWidgetItem(\"PushButton\"))\nlw.addItem(QListWidgetItem(\"ComboBox\"))"
      },
      {
        "id": "TableWidget",
        "name": "TableWidget / TableView",
        "aliases": [
          "TableView"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/official-data-views.png",
            "alt": "TableWidget 预览",
            "caption": "共用数据视图图：右侧为标准 TableWidget"
          }
        ],
        "summary": "基础 Fluent 表格。若需要按列智能排序（含文件大小/时间），请使用下方 `SortableTableWidget`。",
        "api": {
          "importPath": "from fluentkit import TableWidget, TableView"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtWidgets import QTableWidgetItem\nfrom fluentkit import TableWidget\n\ntbl = TableWidget()\ntbl.setColumnCount(2)\ntbl.setRowCount(1)\ntbl.setHorizontalHeaderLabels([\"组件\", \"数量\"])\ntbl.setItem(0, 0, QTableWidgetItem(\"Button\"))\ntbl.setItem(0, 1, QTableWidgetItem(\"26\"))"
      },
      {
        "id": "SortableTableWidget",
        "name": "SortableTableWidget / SortableTableView",
        "aliases": [
          "SortableTableView",
          "SortableHeaderView"
        ],
        "origin": "enhanced",
        "images": [
          {
            "src": "assets/widgets/data-views/SortableTableWidget.png",
            "alt": "SortableTableWidget / SortableTableView 控件截图",
            "caption": "SortableTableWidget / SortableTableView"
          }
        ],
        "summary": "二开新增的可排序表格组件，配合 `SortableHeaderView`、`make_table_sortable()`、`get_file_sort_key()`、`create_file_sort_adapter()` 实现升序 → 降序 → 恢复原序的三态表头排序。",
        "api": {
          "importPath": "from fluentkit import SortableTableWidget, SortableTableView, SortableHeaderView, make_table_sortable, get_file_sort_key",
          "methods": "`setSortKeyFunction(fn)`、`getSortColumn()`、`getSortOrder()`、`saveOriginalData()`",
          "signals": "`SortableHeaderView.sortRequested(int, object)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtWidgets import QTableWidgetItem\nfrom fluentkit import SortableTableWidget\n\ntable = SortableTableWidget()\ntable.setColumnCount(3)\ntable.setHorizontalHeaderLabels([\"文件名\", \"大小\", \"修改时间\"])\ntable.setRowCount(2)\ntable.setItem(0, 0, QTableWidgetItem(\"backup.tar.gz\"))\ntable.setItem(0, 1, QTableWidgetItem(\"45.6 MB\"))\ntable.setItem(0, 2, QTableWidgetItem(\"2024-01-07 07:30:00\"))\ntable.setItem(1, 0, QTableWidgetItem(\"file.txt\"))\ntable.setItem(1, 1, QTableWidgetItem(\"1.2 KB\"))\ntable.setItem(1, 2, QTableWidgetItem(\"2024-01-15 10:30:00\"))\ntable.saveOriginalData()"
      },
      {
        "id": "RoundListWidget",
        "name": "RoundListWidget",
        "origin": "custom",
        "summary": "圆角列表组件。可通过 `from fluentkit import RoundListWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import RoundListWidget",
          "signature": "RoundListWidget(parent=None, radius=10)",
          "methods": "`setBorderRadius`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundListWidget 示例",
        "code": "from fluentkit import RoundListWidget\n\nwidget = RoundListWidget()",
        "images": [
          {
            "src": "assets/widgets/data-views/RoundListWidget.png",
            "alt": "RoundListWidget 控件截图",
            "caption": "RoundListWidget"
          }
        ]
      },
      {
        "id": "RoundListView",
        "name": "RoundListView",
        "origin": "custom",
        "summary": "圆角列表视图。可通过 `from fluentkit import RoundListView` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import RoundListView",
          "signature": "RoundListView(parent=None, radius=10)",
          "methods": "`setBorderRadius`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundListView 示例",
        "code": "from fluentkit import RoundListView\n\nwidget = RoundListView()",
        "images": [
          {
            "src": "assets/widgets/data-views/RoundListView.png",
            "alt": "RoundListView 控件截图",
            "caption": "RoundListView"
          }
        ]
      },
      {
        "id": "TransparentRoundListWidget",
        "name": "TransparentRoundListWidget",
        "origin": "custom",
        "summary": "透明描边圆角列表组件。可通过 `from fluentkit import TransparentRoundListWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import TransparentRoundListWidget",
          "signature": "TransparentRoundListWidget(parent=None, radius=10)",
          "methods": "`addItem`, `setCurrentRow`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "TransparentRoundListWidget 示例",
        "code": "from fluentkit import TransparentRoundListWidget\n\nwidget = TransparentRoundListWidget()",
        "images": [
          {
            "src": "assets/widgets/data-views/TransparentRoundListWidget.png",
            "alt": "TransparentRoundListWidget 控件截图",
            "caption": "TransparentRoundListWidget"
          }
        ]
      },
      {
        "id": "TransparentRoundListView",
        "name": "TransparentRoundListView",
        "origin": "custom",
        "summary": "透明描边圆角列表视图。可通过 `from fluentkit import TransparentRoundListView` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import TransparentRoundListView",
          "signature": "TransparentRoundListView(parent=None, radius=10)",
          "methods": "`setModel`, `setCurrentIndex`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "TransparentRoundListView 示例",
        "code": "from fluentkit import TransparentRoundListView\n\nwidget = TransparentRoundListView()",
        "images": [
          {
            "src": "assets/widgets/data-views/TransparentRoundListView.png",
            "alt": "TransparentRoundListView 控件截图",
            "caption": "TransparentRoundListView"
          }
        ]
      },
      {
        "id": "CategoryCardListWidget",
        "name": "CategoryCardListWidget",
        "origin": "custom",
        "summary": "分类卡片列表组件。可通过 `from fluentkit import CategoryCardListWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import CategoryCardListWidget",
          "signature": "CategoryCardListWidget(parent=None)",
          "methods": "`addCardItem`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "CategoryCardListWidget 示例",
        "code": "from fluentkit import CategoryCardListWidget\n\nwidget = CategoryCardListWidget()",
        "images": [
          {
            "src": "assets/widgets/data-views/CategoryCardListWidget.png",
            "alt": "CategoryCardListWidget 控件截图",
            "caption": "CategoryCardListWidget"
          }
        ]
      },
      {
        "id": "CategoryCardListView",
        "name": "CategoryCardListView",
        "origin": "custom",
        "summary": "分类卡片列表视图。可通过 `from fluentkit import CategoryCardListView` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import CategoryCardListView",
          "signature": "CategoryCardListView(parent=None)",
          "methods": "`setModel`, `setCurrentIndex`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "CategoryCardListView 示例",
        "code": "from fluentkit import CategoryCardListView\n\nwidget = CategoryCardListView()",
        "images": [
          {
            "src": "assets/widgets/data-views/CategoryCardListView.png",
            "alt": "CategoryCardListView 控件截图",
            "caption": "CategoryCardListView"
          }
        ]
      },
      {
        "id": "RoundTableWidget",
        "name": "RoundTableWidget",
        "origin": "custom",
        "summary": "圆角表格组件。可通过 `from fluentkit import RoundTableWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import RoundTableWidget",
          "signature": "RoundTableWidget(parent=None, radius=10)",
          "methods": "`setBorderRadius`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundTableWidget 示例",
        "code": "from fluentkit import RoundTableWidget\n\nwidget = RoundTableWidget()",
        "images": [
          {
            "src": "assets/widgets/data-views/RoundTableWidget.png",
            "alt": "RoundTableWidget 控件截图",
            "caption": "RoundTableWidget"
          }
        ]
      },
      {
        "id": "RoundTableView",
        "name": "RoundTableView",
        "origin": "custom",
        "summary": "圆角表格视图。可通过 `from fluentkit import RoundTableView` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import RoundTableView",
          "signature": "RoundTableView(parent=None, radius=10)",
          "methods": "`setBorderRadius`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundTableView 示例",
        "code": "from fluentkit import RoundTableView\n\nwidget = RoundTableView()",
        "images": [
          {
            "src": "assets/widgets/data-views/RoundTableView.png",
            "alt": "RoundTableView 控件截图",
            "caption": "RoundTableView"
          }
        ]
      },
      {
        "id": "LineTableWidget",
        "name": "LineTableWidget",
        "origin": "custom",
        "summary": "下边框表格组件。可通过 `from fluentkit import LineTableWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import LineTableWidget",
          "signature": "LineTableWidget(parent=None)",
          "methods": "`setItem`, `setRowCount`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "LineTableWidget 示例",
        "code": "from fluentkit import LineTableWidget\n\nwidget = LineTableWidget()",
        "images": [
          {
            "src": "assets/widgets/data-views/LineTableWidget.png",
            "alt": "LineTableWidget 控件截图",
            "caption": "LineTableWidget"
          }
        ]
      },
      {
        "id": "LineTableView",
        "name": "LineTableView",
        "origin": "custom",
        "summary": "下边框表格视图。可通过 `from fluentkit import LineTableView` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import LineTableView",
          "signature": "LineTableView(parent=None)",
          "methods": "`setModel`, `setCurrentIndex`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "LineTableView 示例",
        "code": "from fluentkit import LineTableView\n\nwidget = LineTableView()",
        "images": [
          {
            "src": "assets/widgets/data-views/LineTableView.png",
            "alt": "LineTableView 控件截图",
            "caption": "LineTableView"
          }
        ]
      },
      {
        "id": "GridTableWidget",
        "name": "GridTableWidget",
        "origin": "custom",
        "summary": "网状表格组件。可通过 `from fluentkit import GridTableWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import GridTableWidget",
          "signature": "GridTableWidget(parent=None)",
          "methods": "`setItem`, `setRowCount`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "GridTableWidget 示例",
        "code": "from fluentkit import GridTableWidget\n\nwidget = GridTableWidget()",
        "images": [
          {
            "src": "assets/widgets/data-views/GridTableWidget.png",
            "alt": "GridTableWidget 控件截图",
            "caption": "GridTableWidget"
          }
        ]
      },
      {
        "id": "GridTableView",
        "name": "GridTableView",
        "origin": "custom",
        "summary": "网状表格视图。可通过 `from fluentkit import GridTableView` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import GridTableView",
          "signature": "GridTableView(parent=None)",
          "methods": "`setModel`, `setCurrentIndex`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "GridTableView 示例",
        "code": "from fluentkit import GridTableView\n\nwidget = GridTableView()",
        "images": [
          {
            "src": "assets/widgets/data-views/GridTableView.png",
            "alt": "GridTableView 控件截图",
            "caption": "GridTableView"
          }
        ]
      },
      {
        "id": "ViewDelegates",
        "name": "ListItemDelegate / TableItemDelegate / TreeItemDelegate",
        "aliases": [
          "ListItemDelegate",
          "TableItemDelegate",
          "TreeItemDelegate"
        ],
        "origin": "official",
        "summary": "`ListView`/`ListWidget`、`TableView`/`TableWidget`、`TreeView`/`TreeWidget` 配套的 Fluent 绘制委托基类，支持主题化悬停、选中指示条与材质表面缓存。",
        "api": {
          "importPath": "from fluentkit import ListItemDelegate, TableItemDelegate, TreeItemDelegate"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import ListView, ListItemDelegate\n\nview = ListView()\nview.setItemDelegate(ListItemDelegate(view))"
      }
    ]
  },
  {
    "id": "tabs-scroll",
    "title": "标签页、翻页与滚动",
    "category": "数据视图与滚动",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{tab_view, flip_view, pips_pager, scroll_area, scroll_bar, stacked_widget}",
    "origin": "official",
    "lead": "提供多文档标签栏、轮播图片视图与代理、页码点指示、平滑滚动容器/代理及 Fluent 滚动条。",
    "widgetGroups": [
      {
        "title": "核心标签、翻页与滚动控件",
        "widgets": [
          {
            "id": "TabBar",
            "name": "TabBar / TabWidget",
            "aliases": [
              "TabWidget"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/tabs-scroll-preview.png",
                "alt": "TabBar / PipsPager / SmoothScrollArea 预览",
                "caption": "上：TabBar；左下：PipsPager；右下：SmoothScrollArea"
              }
            ],
            "summary": "类似浏览器风格的可拖拽、可关闭标签栏与组合容器。",
            "api": {
              "importPath": "from fluentkit import TabBar, TabWidget, TabCloseButtonDisplayMode"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TabBar, FluentIcon\n\ntabs = TabBar()\ntabs.addTab(\"t1\", \"日志\", icon=FluentIcon.DOCUMENT)\ntabs.addTab(\"t2\", \"性能\", icon=FluentIcon.SPEED_HIGH)"
          },
          {
            "id": "SmoothScrollArea",
            "name": "ScrollArea / SingleDirectionScrollArea / SmoothScrollArea",
            "aliases": [
              "ScrollArea",
              "SingleDirectionScrollArea"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/tabs-scroll-preview.png",
                "alt": "SmoothScrollArea 滚动容器预览",
                "caption": "共用图：右下为 SmoothScrollArea"
              }
            ],
            "summary": "`ScrollArea` 为透明底色 Fluent 滚动容器；`SingleDirectionScrollArea` 支持锁定单轴滚动；`SmoothScrollArea` 提供滚轮平滑阻尼。",
            "api": {
              "importPath": "from fluentkit import ScrollArea, SingleDirectionScrollArea, SmoothScrollArea"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import SmoothScrollArea\n\nscroll = SmoothScrollArea()"
          },
          {
            "id": "SmoothScroll",
            "name": "SmoothScroll",
            "origin": "official",
            "summary": "作用于 `QScrollArea` 的平滑滚动控制器，通过拦截滚轮事件并按 `SmoothMode` 阻尼插值驱动滚动条，支持开启动态帧率/缓动引擎。",
            "api": {
              "importPath": "from fluentkit import SmoothScroll, SmoothMode",
              "signature": "SmoothScroll(widget: QScrollArea, orient=Qt.Vertical, dynamicEngineEnabled=True)",
              "methods": "`setSmoothMode(smoothMode)`、`setDynamicEngineEnabled(isEnabled)`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QScrollArea\nfrom fluentkit import SmoothScroll, SmoothMode\n\narea = QScrollArea()\nsmooth = SmoothScroll(area, Qt.Vertical)\nsmooth.setSmoothMode(SmoothMode.COSINE)"
          },
          {
            "id": "SmoothScrollDelegate",
            "name": "SmoothScrollDelegate",
            "origin": "official",
            "summary": "面向任意 `QAbstractScrollArea`（如 `QListView`、`QTreeWidget`、`QTextEdit`）的平滑滚动与 Fluent 滚动条挂载代理，可在不更换基类的前提下启用流畅滚动。",
            "api": {
              "importPath": "from fluentkit import SmoothScrollDelegate",
              "signature": "SmoothScrollDelegate(parent: QAbstractScrollArea, useAni=False)",
              "methods": "`setVerticalScrollBarPolicy(policy)`、`setHorizontalScrollBarPolicy(policy)`、`eventFilter(obj, e)`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtWidgets import QListWidget\nfrom fluentkit import SmoothScrollDelegate\n\nlw = QListWidget()\nlw.addItems([f\"条目 {i}\" for i in range(50)])\ndelegate = SmoothScrollDelegate(lw, useAni=True)"
          },
          {
            "id": "FlipAndPager",
            "name": "FlipView / PipsPager / TransitionStackedWidget",
            "aliases": [
              "FlipView",
              "HorizontalFlipView",
              "VerticalFlipView",
              "PipsPager",
              "HorizontalPipsPager",
              "VerticalPipsPager",
              "PopUpAniStackedWidget",
              "OpacityAniStackedWidget",
              "TransitionStackedWidget",
              "EntranceTransitionStackedWidget",
              "DrillInTransitionStackedWidget"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/flip-pager-preview.png",
                "alt": "HorizontalFlipView 与 PipsPager 组合预览",
                "caption": "上：HorizontalFlipView 图片轮播；下：PipsPager 页码点指示（堆栈动画切换容器为无固定外观的页面容器）"
              }
            ],
            "summary": "轮播支持 `FlipView` / `HorizontalFlipView` / `VerticalFlipView`；翻页指示支持 `PipsPager` / `HorizontalPipsPager` / `VerticalPipsPager`；切换动画堆栈含 `PopUpAniStackedWidget`、`OpacityAniStackedWidget`、`TransitionStackedWidget`、`EntranceTransitionStackedWidget`、`DrillInTransitionStackedWidget`。",
            "api": {
              "importPath": "from fluentkit import HorizontalFlipView, VerticalFlipView, PipsPager, HorizontalPipsPager, VerticalPipsPager, PopUpAniStackedWidget, OpacityAniStackedWidget, TransitionStackedWidget"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PipsPager\n\npager = PipsPager()\npager.setPageNumber(6)\npager.setCurrentIndex(2)"
          },
          {
            "id": "FlipImageDelegate",
            "name": "FlipImageDelegate",
            "origin": "official",
            "summary": "`FlipView` 的默认图片绘制代理（继承 `QStyledItemDelegate`），负责圆角裁切与按比例渲染轮播图片。可通过 `setBorderRadius()` 调整圆角或继承自定义绘制逻辑。",
            "api": {
              "importPath": "from fluentkit import FlipImageDelegate",
              "signature": "FlipImageDelegate(parent=None)",
              "methods": "`itemSize(index)`、`setBorderRadius(radius)`、`paint(painter, option, index)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import HorizontalFlipView, FlipImageDelegate\n\nflip = HorizontalFlipView()\ndelegate = FlipImageDelegate(flip)\ndelegate.setBorderRadius(10)\nflip.setItemDelegate(delegate)"
          }
        ]
      },
      {
        "title": "子类与基类速查",
        "widgets": [
          {
            "id": "ScrollBar",
            "name": "ScrollBar",
            "origin": "official",
            "summary": "悬浮式 Fluent 滚动条（继承 `QWidget`），默认窄条显示、悬停自动展开，支持自定义滑块/箭头/轨道颜色与显示模式。",
            "api": {
              "importPath": "from fluentkit import ScrollBar",
              "signature": "ScrollBar(orient: Qt.Orientation, parent: QAbstractScrollArea)",
              "methods": "`setValue(value)`、`setRange(min, max)`、`setPageStep(step)`、`setSingleStep(step)`、`setHandleColor(light, dark)`、`setArrowColor(light, dark)`、`setGrooveColor(light, dark)`、`setHandleDisplayMode(mode)`、`expand()`、`collapse()`、`setForceHidden(isHidden)`",
              "signals": "`rangeChanged(tuple)`、`valueChanged(int)`、`sliderPressed()`、`sliderReleased()`、`sliderMoved()`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QScrollArea\nfrom fluentkit import ScrollBar\n\narea = QScrollArea()\nbar = ScrollBar(Qt.Vertical, area)"
          },
          {
            "id": "SmoothScrollBar",
            "name": "SmoothScrollBar",
            "origin": "official",
            "summary": "继承 `ScrollBar` 的平滑滚动条，内置属性动画实现 `scrollValue()` / `scrollTo()` 缓动滚动。",
            "api": {
              "importPath": "from fluentkit import SmoothScrollBar",
              "signature": "SmoothScrollBar(orient: Qt.Orientation, parent)",
              "methods": "`setValue(value, useAni=True)`、`scrollValue(value, useAni=True)`、`scrollTo(value, useAni=True)`、`resetValue(value)`、`setScrollAnimation(duration, easing=QEasingCurve.OutCubic)`",
              "signals": "继承 `ScrollBar` 信号"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtCore import Qt, QEasingCurve\nfrom PySide6.QtWidgets import QScrollArea\nfrom fluentkit import SmoothScrollBar\n\narea = QScrollArea()\nbar = SmoothScrollBar(Qt.Vertical, area)\nbar.setScrollAnimation(350, QEasingCurve.OutCubic)"
          },
          {
            "id": "ScrollDisplayModes",
            "name": "ScrollBarHandleDisplayMode / PipsScrollButtonDisplayMode",
            "aliases": [
              "ScrollBarHandleDisplayMode",
              "PipsScrollButtonDisplayMode"
            ],
            "origin": "official",
            "summary": "滚动条手柄显示模式（`ALWAYS` / `ON_HOVER`）与圆点翻页器 `PipsPager` 箭头按钮显示模式枚举（`ALWAYS` / `ON_HOVER` / `NEVER`）。",
            "api": {
              "importPath": "from fluentkit import ScrollBarHandleDisplayMode, PipsScrollButtonDisplayMode"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PipsPager, PipsScrollButtonDisplayMode, ScrollBarHandleDisplayMode\n\npager = PipsPager()\npager.setNextButtonDisplayMode(PipsScrollButtonDisplayMode.ON_HOVER)\npager.setPreviousButtonDisplayMode(PipsScrollButtonDisplayMode.ON_HOVER)"
          }
        ]
      },
      {
        "title": "扩展控件（PRO 对标）",
        "widgets": [
          {
            "id": "RoundTabBar",
            "name": "RoundTabBar",
            "origin": "custom",
            "summary": "圆角标签栏。可通过 `from fluentkit import RoundTabBar` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import RoundTabBar",
              "signature": "RoundTabBar(parent=None)",
              "methods": "`setTabBorderRadius`, `setTabSpacing`, `insertTab`, `setCurrentIndex`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "RoundTabBar 示例",
            "code": "from fluentkit import RoundTabBar\n\nwidget = RoundTabBar()",
            "images": [
              {
                "src": "assets/widgets/tabs-scroll/RoundTabBar.png",
                "alt": "RoundTabBar 控件截图",
                "caption": "RoundTabBar"
              }
            ]
          },
          {
            "id": "RoundTabWidget",
            "name": "RoundTabWidget",
            "origin": "custom",
            "summary": "圆角标签页组件。可通过 `from fluentkit import RoundTabWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import RoundTabWidget",
              "signature": "RoundTabWidget(parent=None, autoClose=False)",
              "methods": "`setAutoCloseEnabled`, `insertTab`, `removeTab`, `clear`",
              "signals": "`currentChanged`, `tabCloseRequested`, `tabMoved`"
            },
            "codeKind": "snippet",
            "codeTitle": "RoundTabWidget 示例",
            "code": "from fluentkit import RoundTabWidget\n\nwidget = RoundTabWidget()",
            "images": [
              {
                "src": "assets/widgets/tabs-scroll/RoundTabWidget.png",
                "alt": "RoundTabWidget 控件截图",
                "caption": "RoundTabWidget"
              }
            ]
          },
          {
            "id": "Pager",
            "name": "Pager",
            "origin": "custom",
            "summary": "分页组件。可通过 `from fluentkit import Pager` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import Pager",
              "signature": "Pager(pageCount=1, parent=None, maxVisiblePages=7, showFirstLast=True, showJumpInput=False, showTotalText=False)",
              "methods": "`setPageCount`, `setTotalItems`, `setPageSize`, `setCurrentPage`",
              "signals": "`currentPageChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "Pager 示例",
            "code": "from fluentkit import Pager\n\nwidget = Pager(pageCount=18)",
            "images": [
              {
                "src": "assets/widgets/tabs-scroll/Pager.png",
                "alt": "Pager 控件截图",
                "caption": "Pager"
              }
            ]
          },
          {
            "id": "HorizontalCarousel",
            "name": "HorizontalCarousel",
            "origin": "custom",
            "summary": "水平轮播图。可通过 `from fluentkit import HorizontalCarousel` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import HorizontalCarousel",
              "signature": "HorizontalCarousel(parent=None)",
              "methods": "`addWidget`, `addImage`, `insertWidget`, `removeWidget`",
              "signals": "`currentIndexChanged`, `itemClicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "HorizontalCarousel 示例",
            "code": "from fluentkit import HorizontalCarousel\n\nwidget = HorizontalCarousel()",
            "images": [
              {
                "src": "assets/widgets/tabs-scroll/HorizontalCarousel.png",
                "alt": "HorizontalCarousel 控件截图",
                "caption": "HorizontalCarousel"
              }
            ]
          },
          {
            "id": "VerticalCarousel",
            "name": "VerticalCarousel",
            "origin": "custom",
            "summary": "垂直轮播图。可通过 `from fluentkit import VerticalCarousel` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import VerticalCarousel",
              "signature": "VerticalCarousel(parent=None)",
              "methods": "`addWidget`, `addImage`, `insertWidget`, `removeWidget`",
              "signals": "`currentIndexChanged`, `itemClicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "VerticalCarousel 示例",
            "code": "from fluentkit import VerticalCarousel\n\nwidget = VerticalCarousel()",
            "images": [
              {
                "src": "assets/widgets/tabs-scroll/VerticalCarousel.png",
                "alt": "VerticalCarousel 控件截图",
                "caption": "VerticalCarousel"
              }
            ]
          },
          {
            "id": "SqueezeCarousel",
            "name": "SqueezeCarousel",
            "origin": "custom",
            "summary": "挤压式轮播图。可通过 `from fluentkit import SqueezeCarousel` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import SqueezeCarousel",
              "signature": "SqueezeCarousel(parent=None, *, orientation=Qt.Horizontal, item_spacing=8, squeeze_ratio=0.62)",
              "methods": "`setItemSpacing`, `setSqueezeRatio`, `insertWidget`, `removeAt`",
              "signals": "`currentIndexChanged`, `itemClicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "SqueezeCarousel 示例",
            "code": "from fluentkit import SqueezeCarousel\n\nwidget = SqueezeCarousel()",
            "images": [
              {
                "src": "assets/widgets/tabs-scroll/SqueezeCarousel.png",
                "alt": "SqueezeCarousel 控件截图",
                "caption": "SqueezeCarousel"
              }
            ]
          },
          {
            "id": "TimeLineWidget",
            "name": "TimeLineWidget",
            "origin": "custom",
            "summary": "时间线组件。可通过 `from fluentkit import TimeLineWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import TimeLineWidget",
              "signature": "TimeLineWidget(parent=None, *, item_spacing=12, indicator_side='left', reverse_order=False)",
              "methods": "`setItemSpacing`, `setIndicatorSide`, `setReverseOrder`, `setLineWidth`",
              "signals": "`itemClicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TimeLineWidget 示例",
            "code": "from fluentkit import TimeLineWidget\n\nwidget = TimeLineWidget()",
            "images": [
              {
                "src": "assets/widgets/tabs-scroll/TimeLineWidget.png",
                "alt": "TimeLineWidget 控件截图",
                "caption": "TimeLineWidget"
              }
            ]
          },
          {
            "id": "TimeLineCard",
            "name": "TimeLineCard",
            "origin": "custom",
            "summary": "时间线卡片。可通过 `from fluentkit import TimeLineCard` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import TimeLineCard",
              "signature": "TimeLineCard(title='', description='', timestamp='', parent=None, *, icon=None, status='default', dot_size=12, content_widget=None)",
              "methods": "`setTitle`, `setDescription`, `setTimestamp`, `setIcon`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TimeLineCard 示例",
            "code": "from fluentkit import TimeLineCard\n\nwidget = TimeLineCard(\"开始测试\")",
            "images": [
              {
                "src": "assets/widgets/tabs-scroll/TimeLineCard.png",
                "alt": "TimeLineCard 控件截图",
                "caption": "TimeLineCard"
              }
            ]
          },
          {
            "id": "ToolBox",
            "name": "ToolBox",
            "origin": "custom",
            "summary": "工具箱。可通过 `from fluentkit import ToolBox` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ToolBox",
              "signature": "ToolBox(parent=None, *, multipleExpand=False)",
              "methods": "`setMultipleExpand`, `addItem`, `insertItem`, `removeItem`",
              "signals": "`currentChanged`, `itemToggled`"
            },
            "codeKind": "snippet",
            "codeTitle": "ToolBox 示例",
            "code": "from fluentkit import ToolBox\n\nwidget = ToolBox()",
            "images": [
              {
                "src": "assets/widgets/tabs-scroll/ToolBox.png",
                "alt": "ToolBox 控件截图",
                "caption": "ToolBox"
              }
            ]
          }
        ]
      }
    ]
  },
  {
    "id": "date-time",
    "title": "日期与时间",
    "category": "日期与弹窗",
    "topGroup": "official",
    "module": "fluentkit.components.date_time",
    "origin": "official",
    "lead": "提供下拉日历选择器以及中英文滚轮式日期/时间选择器，文末附带 `DatePickerBase` 与 `TimePickerBase` 基类速查。",
    "widgetGroups": [
      {
        "title": "日期与时间控件",
        "widgets": [
          {
            "id": "CalendarPicker",
            "name": "CalendarPicker / FastCalendarPicker",
            "aliases": [
              "FastCalendarPicker"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/official-datetime.png",
                "alt": "日期时间控件组合预览",
                "caption": "上：CalendarPicker / TimePicker；下：DatePicker / ZhDatePicker"
              }
            ],
            "summary": "点击弹出月历视图；`FastCalendarPicker` 优化大跨度年份快速跳转。",
            "api": {
              "importPath": "from fluentkit import CalendarPicker, FastCalendarPicker",
              "signals": "`dateChanged(QDate)`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtCore import QDate\nfrom fluentkit import CalendarPicker\n\ncp = CalendarPicker()\ncp.setDate(QDate(2026, 12, 23))"
          },
          {
            "id": "DatePicker",
            "name": "DatePicker / ZhDatePicker / TimePicker / AMTimePicker",
            "aliases": [
              "ZhDatePicker",
              "TimePicker",
              "AMTimePicker"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/official-datetime.png",
                "alt": "滚轮日期时间选择器预览",
                "caption": "共用日期时间图"
              }
            ],
            "summary": "滚轮式日期/时间选择器，`ZhDatePicker` 使用年月日中文列序，`AMTimePicker` 提供 12 小时制选择。",
            "api": {
              "importPath": "from fluentkit import DatePicker, ZhDatePicker, TimePicker, AMTimePicker"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtCore import QDate, QTime\nfrom fluentkit import ZhDatePicker, TimePicker\n\ndp = ZhDatePicker()\ndp.setDate(QDate(2026, 12, 23))\ntp = TimePicker()\ntp.setTime(QTime(14, 30))"
          }
        ]
      },
      {
        "title": "子类与基类速查",
        "widgets": [
          {
            "id": "DatePickerBase",
            "name": "DatePickerBase",
            "origin": "official",
            "summary": "`DatePicker` 与 `ZhDatePicker` 的公共基类（继承 `PickerBase`），封装日期读写与年/月/日列格式化器（`PickerColumnFormatter`）接口。",
            "api": {
              "importPath": "from fluentkit import DatePickerBase",
              "signature": "DatePickerBase(parent=None)",
              "methods": "`getDate()`、`setDate(date: QDate)`、`setYearFormatter(formatter)`、`setMonthFormatter(formatter)`、`setDayFormatter(formatter)`、`yearFormatter()`、`monthFormatter()`、`dayFormatter()`",
              "signals": "`dateChanged(QDate)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import DatePickerBase\n\nclass CustomDatePicker(DatePickerBase):\n    def __init__(self, parent=None):\n        super().__init__(parent)"
          },
          {
            "id": "TimePickerBase",
            "name": "TimePickerBase",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "`TimePicker` 与 `AMTimePicker` 的公共基类（继承 `PickerBase`），管理 `QTime` 读写及秒列显示开关。",
            "api": {
              "importPath": "from fluentkit.components.date_time.time_picker import TimePickerBase",
              "signature": "TimePickerBase(parent=None, showSeconds=False)",
              "methods": "`getTime()`、`setTime(time: QTime)`、`isSecondVisible()`、`setSecondVisible(isVisible)`",
              "signals": "`timeChanged(QTime)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.date_time.time_picker import TimePickerBase\n\nclass CustomTimePicker(TimePickerBase):\n    def __init__(self, parent=None):\n        super().__init__(parent, showSeconds=True)"
          }
        ]
      },
      {
        "title": "扩展控件（PRO 对标）",
        "widgets": [
          {
            "id": "ProCalendarPicker",
            "name": "ProCalendarPicker",
            "origin": "custom",
            "summary": "高级日历选择器。可通过 `from fluentkit import ProCalendarPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ProCalendarPicker",
              "signature": "ProCalendarPicker(parent=None)",
              "methods": "`setDate`, `reset`, `setDateFormat`, `setResetEnabled`",
              "signals": "`dateChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ProCalendarPicker 示例",
            "code": "from fluentkit import ProCalendarPicker\n\nwidget = ProCalendarPicker()\nwidget.setDisabledWeekdays([6, 7])",
            "images": [
              {
                "src": "assets/widgets/date-time/ProCalendarPicker.png",
                "alt": "ProCalendarPicker 控件截图",
                "caption": "ProCalendarPicker"
              }
            ]
          },
          {
            "id": "RangeCalendarPicker",
            "name": "RangeCalendarPicker",
            "origin": "custom",
            "summary": "日历范围选择器。可通过 `from fluentkit import RangeCalendarPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import RangeCalendarPicker",
              "signature": "RangeCalendarPicker(parent=None)",
              "methods": "`startDate`, `setDateRangeValues`, `reset`, `setDateFormat`",
              "signals": "`rangeChanged`, `startDateChanged`, `endDateChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "RangeCalendarPicker 示例",
            "code": "from fluentkit import RangeCalendarPicker\n\nwidget = RangeCalendarPicker()",
            "images": [
              {
                "src": "assets/widgets/date-time/RangeCalendarPicker.png",
                "alt": "RangeCalendarPicker 控件截图",
                "caption": "RangeCalendarPicker"
              }
            ]
          },
          {
            "id": "CalendarTimePicker",
            "name": "CalendarTimePicker",
            "origin": "custom",
            "summary": "日期时间选择器。可通过 `from fluentkit import CalendarTimePicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import CalendarTimePicker",
              "signature": "CalendarTimePicker(parent=None, *, show_seconds=False)",
              "methods": "`setDateTime`, `setDate`, `setTime`, `setSecondVisible`",
              "signals": "`dateTimeChanged`, `dateChanged`, `timeChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "CalendarTimePicker 示例",
            "code": "from fluentkit import CalendarTimePicker\n\nwidget = CalendarTimePicker()",
            "images": [
              {
                "src": "assets/widgets/date-time/CalendarTimePicker.png",
                "alt": "CalendarTimePicker 控件截图",
                "caption": "CalendarTimePicker"
              }
            ]
          }
        ]
      }
    ]
  },
  {
    "id": "dialogs",
    "title": "弹窗与对话框",
    "category": "日期与弹窗",
    "topGroup": "official",
    "module": "fluentkit.components.dialog_box",
    "origin": "official",
    "lead": "基于遮罩层的 Fluent 模态对话框体系。扩展取色组件（`CircleColorPicker`、`ScreenColorPicker` 等）详见左侧「扩展颜色选择器」。",
    "widgetGroups": [
      {
        "title": "对话框控件",
        "widgets": [
          {
            "id": "MessageBox",
            "name": "MessageBox / Dialog / MessageDialog / MessageBoxBase",
            "aliases": [
              "Dialog",
              "MessageDialog",
              "MessageBoxBase"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/dialogs-preview.png",
                "alt": "MessageBoxBase 表单对话框预览",
                "caption": "RenameDialog（继承 MessageBoxBase）表单外观预览"
              }
            ],
            "summary": "`MessageBox` 在父窗口内弹出带遮罩提示框；`Dialog` 为独立无边框弹窗；`MessageDialog` 为简化消息框；自定义表单请继承 `MessageBoxBase`。注意 `MessageBoxBase` 构造时必须传入有效的 `parent`（内部调用 `parent.width()`）。",
            "api": {
              "importPath": "from fluentkit import MessageBox, Dialog, MessageDialog, MessageBoxBase, SubtitleLabel, LineEdit",
              "methods": "`validate()`、`exec()`、`widget.setMinimumWidth(px)`"
            },
            "codeKind": "standalone",
            "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom fluentkit import MessageBoxBase, SubtitleLabel, LineEdit\n\nclass RenameDialog(MessageBoxBase):\n    def __init__(self, parent):\n        super().__init__(parent)\n        self.titleLabel = SubtitleLabel(\"重命名项目\", self)\n        self.nameEdit = LineEdit(self)\n        self.nameEdit.setPlaceholderText(\"输入新名称\")\n        self.viewLayout.addWidget(self.titleLabel)\n        self.viewLayout.addWidget(self.nameEdit)\n        self.widget.setMinimumWidth(360)\n\n    def validate(self):\n        return bool(self.nameEdit.text().strip())\n\nif __name__ == \"__main__\":\n    app = QApplication(sys.argv)\n    window = QWidget()\n    window.resize(640, 480)\n    window.show()\n    dlg = RenameDialog(window)\n    print(\"accepted:\", dlg.exec())"
          },
          {
            "id": "FolderListDialog",
            "name": "FolderListDialog / ColorDialog",
            "aliases": [
              "ColorDialog"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/folder-list-dialog-preview.png",
                "alt": "FolderListDialog 目录管理对话框预览",
                "caption": "FolderListDialog：目录白名单列表管理弹窗"
              },
              {
                "src": "assets/folder-color-dialog-preview.png",
                "alt": "ColorDialog 取色对话框预览",
                "caption": "ColorDialog：HSV 色盘与 RGB/HEX 取色对话框"
              }
            ],
            "summary": "`FolderListDialog` 管理目录列表；`ColorDialog` 提供 HSV 色盘、RGB/HEX 输入与透明通道调节（同样需传入有效父窗口）。",
            "api": {
              "importPath": "from fluentkit import FolderListDialog, ColorDialog",
              "signals": "`ColorDialog.colorChanged(QColor)`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtGui import QColor\nfrom fluentkit import ColorDialog\n\n# window 为有效的父级 QWidget\ndlg = ColorDialog(QColor(\"#009faa\"), \"选择主题色\", window, enableAlpha=False)\ndlg.colorChanged.connect(lambda c: print(c.name()))"
          }
        ]
      },
      {
        "title": "子类与基类速查",
        "widgets": [
          {
            "id": "MaskDialogBase",
            "name": "MaskDialogBase",
            "origin": "official",
            "summary": "带半透明遮罩层与柔和阴影的对话框基类（继承 `QDialog`），`MessageBoxBase`、`ColorDialog`、`FolderListDialog` 均基于此类构建。支持拖拽移动与点击遮罩关闭。",
            "api": {
              "importPath": "from fluentkit import MaskDialogBase",
              "signature": "MaskDialogBase(parent=None)",
              "methods": "`setShadowEffect(blurRadius=60, offset=(0, 10), color=...)`、`setMaskColor(color)`、`setClosableOnMaskClicked(isClosable)`、`isClosableOnMaskClicked()`、`setDraggable(draggable)`、`isDraggable()`、`done(code)`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtWidgets import QVBoxLayout\nfrom fluentkit import MaskDialogBase, BodyLabel, PrimaryPushButton\n\nclass CustomMaskDialog(MaskDialogBase):\n    def __init__(self, parent):\n        super().__init__(parent)\n        self.setClosableOnMaskClicked(True)\n        self.setDraggable(True)\n        lay = QVBoxLayout(self.widget)\n        lay.addWidget(BodyLabel(\"自定义遮罩弹窗内容\", self.widget))\n        ok = PrimaryPushButton(\"关闭\", self.widget)\n        ok.clicked.connect(self.accept)\n        lay.addWidget(ok)"
          }
        ]
      },
      {
        "title": "扩展控件（PRO 对标）",
        "widgets": [
          {
            "id": "FlyoutDialog",
            "name": "FlyoutDialog",
            "origin": "custom",
            "summary": "弹出对话框。可通过 `from fluentkit import FlyoutDialog` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import FlyoutDialog",
              "signature": "FlyoutDialog(title='', content='', icon=None, image=None, isClosable=True, parent=None, *, yesText='确定', cancelText='取消', showButtons=True, target=None)",
              "methods": "`setTitle`, `setContent`, `setIcon`, `setImage`",
              "signals": "`closed`"
            },
            "codeKind": "snippet",
            "codeTitle": "FlyoutDialog 示例",
            "code": "from fluentkit import FlyoutDialog\n\nwidget = FlyoutDialog(parent=parent)\nwidget.show()",
            "images": [
              {
                "src": "assets/widgets/dialogs/FlyoutDialog.png",
                "alt": "FlyoutDialog 控件截图",
                "caption": "FlyoutDialog"
              }
            ]
          },
          {
            "id": "TopNavigationDialog",
            "name": "TopNavigationDialog",
            "origin": "custom",
            "summary": "顶部导航对话框。可通过 `from fluentkit import TopNavigationDialog` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import TopNavigationDialog",
              "signature": "TopNavigationDialog(title='', parent=None, *, showButtons=True, yesText='确定', cancelText='取消')",
              "methods": "`setTitle`, `addSubInterface`, `removeInterface`, `setCurrentIndex`",
              "signals": "`currentChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "TopNavigationDialog 示例",
            "code": "from fluentkit import TopNavigationDialog\n\nwidget = TopNavigationDialog(parent=parent)\nwidget.show()",
            "images": [
              {
                "src": "assets/widgets/dialogs/TopNavigationDialog.png",
                "alt": "TopNavigationDialog 控件截图",
                "caption": "TopNavigationDialog"
              }
            ]
          },
          {
            "id": "IndeterminateProgressRingDialog",
            "name": "IndeterminateProgressRingDialog",
            "origin": "custom",
            "summary": "等待对话框。可通过 `from fluentkit import IndeterminateProgressRingDialog` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import IndeterminateProgressRingDialog",
              "signature": "IndeterminateProgressRingDialog(title='Please wait', content='', parent=None, cancelable=True, ringSize=48)",
              "methods": "`setTitle`, `setContent`, `setCancelButtonVisible`, `setCancelButtonText`",
              "signals": "`canceled`"
            },
            "codeKind": "snippet",
            "codeTitle": "IndeterminateProgressRingDialog 示例",
            "code": "from fluentkit import IndeterminateProgressRingDialog\n\nwidget = IndeterminateProgressRingDialog(parent=parent)\nwidget.show()",
            "images": [
              {
                "src": "assets/widgets/dialogs/IndeterminateProgressRingDialog.png",
                "alt": "IndeterminateProgressRingDialog 控件截图",
                "caption": "IndeterminateProgressRingDialog"
              }
            ]
          },
          {
            "id": "ShortcutPicker",
            "name": "ShortcutPicker",
            "origin": "custom",
            "summary": "快捷键选择器。可通过 `from fluentkit import ShortcutPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ShortcutPicker",
              "signature": "ShortcutPicker(shortcut='', parent=None, *, clearButtonVisible=True, requireModifier=False, validator=None)",
              "methods": "`setShortcut`, `setKeySequence`, `clear`, `startRecording`",
              "signals": "`shortcutChanged`, `keySequenceChanged`, `recordingChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ShortcutPicker 示例",
            "code": "from fluentkit import ShortcutPicker\n\nwidget = ShortcutPicker(\"Ctrl+K\")",
            "images": [
              {
                "src": "assets/widgets/dialogs/ShortcutPicker.png",
                "alt": "ShortcutPicker 控件截图",
                "caption": "ShortcutPicker"
              }
            ]
          },
          {
            "id": "ShortcutDialog",
            "name": "ShortcutDialog",
            "origin": "custom",
            "summary": "快捷键对话框。可通过 `from fluentkit import ShortcutDialog` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ShortcutDialog",
              "signature": "ShortcutDialog(title='Set Shortcut', content='Press the key combination you want to assign.', shortcut='', parent=None, *, requireModifier=False, validator=None)",
              "methods": "`setShortcut`, `setKeySequence`, `clear`",
              "signals": "`shortcutChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ShortcutDialog 示例",
            "code": "from fluentkit import ShortcutDialog\n\nwidget = ShortcutDialog(parent=parent)\nwidget.show()",
            "images": [
              {
                "src": "assets/widgets/dialogs/ShortcutDialog.png",
                "alt": "ShortcutDialog 控件截图",
                "caption": "ShortcutDialog"
              }
            ]
          }
        ]
      }
    ]
  },
  {
    "id": "settings",
    "title": "设置卡片",
    "category": "设置、材质与媒体",
    "topGroup": "official",
    "module": "fluentkit.components.settings",
    "origin": "official",
    "lead": "面向软件设置页面的开箱即用卡片组，支持直接绑定 `qconfig` 实现自动持久化。",
    "widgets": [
      {
        "id": "SettingCardGroup",
        "name": "SettingCardGroup / SettingCard 系列",
        "aliases": [
          "SettingCard",
          "SwitchSettingCard",
          "ComboBoxSettingCard",
          "RangeSettingCard",
          "PushSettingCard",
          "PrimaryPushSettingCard",
          "HyperlinkCard",
          "ColorSettingCard",
          "CustomColorSettingCard",
          "OptionsSettingCard",
          "FolderListSettingCard",
          "ExpandSettingCard",
          "ExpandGroupSettingCard",
          "SimpleExpandGroupSettingCard"
        ],
        "origin": "official",
        "images": [
          {
            "src": "assets/official-settings.png",
            "alt": "设置卡片组真实渲染预览",
            "caption": "SettingCardGroup + Switch / ComboBox / Range SettingCard"
          }
        ],
        "summary": "完整家族包括：`SettingCard`、`SwitchSettingCard`、`ComboBoxSettingCard`、`RangeSettingCard`、`PushSettingCard`、`PrimaryPushSettingCard`、`HyperlinkCard`、`ColorSettingCard`、`CustomColorSettingCard`、`OptionsSettingCard`、`FolderListSettingCard`、`ExpandSettingCard`、`ExpandGroupSettingCard`、`SimpleExpandGroupSettingCard`。",
        "api": {
          "importPath": "from fluentkit import SettingCardGroup, SettingCard, SwitchSettingCard, ComboBoxSettingCard, RangeSettingCard, PushSettingCard, PrimaryPushSettingCard, HyperlinkCard, ColorSettingCard, CustomColorSettingCard, OptionsSettingCard, FolderListSettingCard, ExpandSettingCard, ExpandGroupSettingCard, SimpleExpandGroupSettingCard, FluentIcon",
          "methods": "`group.addSettingCard(card)`、`group.addSettingCards(cards)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SettingCardGroup, SwitchSettingCard, FluentIcon\n\ngroup = SettingCardGroup(\"常规\")\nauto_check = SwitchSettingCard(\n    icon=FluentIcon.UPDATE,\n    title=\"启动时检查更新\",\n    content=\"自动拉取最新兼容版本信息\"\n)\ngroup.addSettingCard(auto_check)"
      },
      {
        "id": "AcrylicComboBoxSettingCard",
        "name": "AcrylicComboBoxSettingCard",
        "origin": "official",
        "extraDep": "子模块导入",
        "summary": "使用 `AcrylicComboBox` 弹出亚克力下拉菜单的设置卡片（继承 `SettingCard`），直接绑定 `OptionsConfigItem` 实现配置读写。",
        "api": {
          "importPath": "from fluentkit.components.material import AcrylicComboBoxSettingCard",
          "signature": "AcrylicComboBoxSettingCard(configItem: OptionsConfigItem, icon, title, content=None, texts=None, parent=None)",
          "methods": "`setValue(value)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentIcon, qconfig\nfrom fluentkit.components.material import AcrylicComboBoxSettingCard\n\ncard = AcrylicComboBoxSettingCard(\n    configItem=qconfig.themeMode,\n    icon=FluentIcon.BRUSH,\n    title=\"应用主题\",\n    content=\"选择浅色、深色或跟随系统\",\n    texts=[\"浅色\", \"深色\", \"跟随系统\"],\n)"
      },
      {
        "id": "MultiSelectionComboBoxSettingCard",
        "name": "MultiSelectionComboBoxSettingCard",
        "origin": "custom",
        "summary": "多选下拉框设置卡。可通过 `from fluentkit import MultiSelectionComboBoxSettingCard` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import MultiSelectionComboBoxSettingCard",
          "signature": "MultiSelectionComboBoxSettingCard(configItem, icon, title, content=None, texts=None, options=None, parent=None)",
          "methods": "`setValue`",
          "signals": "`selectionChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiSelectionComboBoxSettingCard 示例",
        "code": "from fluentkit import MultiSelectionComboBoxSettingCard, ConfigItem, FluentIcon\n\nconfig = ConfigItem(\"Demo\", \"Option\", [])\nwidget = MultiSelectionComboBoxSettingCard(config, FluentIcon.SETTING, \"多选下拉框设置卡\", texts=[\"设计\", \"开发\"])",
        "images": [
          {
            "src": "assets/widgets/settings/MultiSelectionComboBoxSettingCard.png",
            "alt": "MultiSelectionComboBoxSettingCard 控件截图",
            "caption": "MultiSelectionComboBoxSettingCard"
          }
        ]
      },
      {
        "id": "ShortcutSettingCard",
        "name": "ShortcutSettingCard",
        "origin": "custom",
        "summary": "快捷键设置卡。可通过 `from fluentkit import ShortcutSettingCard` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import ShortcutSettingCard",
          "signature": "ShortcutSettingCard(configItem, icon, title, content=None, defaultShortcut=None, parent=None, *, requireModifier=False)",
          "methods": "`setValue`, `resetToDefault`",
          "signals": "`shortcutChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "ShortcutSettingCard 示例",
        "code": "from fluentkit import ShortcutSettingCard, ConfigItem, FluentIcon\n\nconfig = ConfigItem(\"Demo\", \"Option\", \"Ctrl+K\")\nwidget = ShortcutSettingCard(config, FluentIcon.SETTING, \"快捷键设置卡\")",
        "images": [
          {
            "src": "assets/widgets/settings/ShortcutSettingCard.png",
            "alt": "ShortcutSettingCard 控件截图",
            "caption": "ShortcutSettingCard"
          }
        ]
      },
      {
        "id": "ColorPaletteSettingCard",
        "name": "ColorPaletteSettingCard",
        "origin": "custom",
        "summary": "下拉调色盘设置卡。可通过 `from fluentkit import ColorPaletteSettingCard` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import ColorPaletteSettingCard",
          "signature": "ColorPaletteSettingCard(configItem, icon, title, content=None, parent=None)",
          "methods": "`setValue`",
          "signals": "`colorChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "ColorPaletteSettingCard 示例",
        "code": "from fluentkit import ColorPaletteSettingCard, ColorConfigItem, FluentIcon\n\nconfig = ColorConfigItem(\"Demo\", \"Option\", \"#0078d4\")\nwidget = ColorPaletteSettingCard(config, FluentIcon.SETTING, \"下拉调色盘设置卡\")",
        "images": [
          {
            "src": "assets/widgets/settings/ColorPaletteSettingCard.png",
            "alt": "ColorPaletteSettingCard 控件截图",
            "caption": "ColorPaletteSettingCard"
          }
        ]
      },
      {
        "id": "CustomColorPaletteSettingCard",
        "name": "CustomColorPaletteSettingCard",
        "origin": "custom",
        "summary": "自定义下拉调色盘设置卡。可通过 `from fluentkit import CustomColorPaletteSettingCard` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import CustomColorPaletteSettingCard",
          "signature": "CustomColorPaletteSettingCard(configItem, icon, title, content=None, paletteColors=None, customColors=None, enableAlpha=False, showResetButton=True, parent=None)",
          "methods": "`setPaletteColors`, `setCustomColors`, `resetToDefault`, `setValue`",
          "signals": "`colorChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomColorPaletteSettingCard 示例",
        "code": "from fluentkit import CustomColorPaletteSettingCard, ColorConfigItem, FluentIcon\n\nconfig = ColorConfigItem(\"Demo\", \"Option\", \"#0078d4\")\nwidget = CustomColorPaletteSettingCard(config, FluentIcon.SETTING, \"自定义下拉调色盘设置卡\")",
        "images": [
          {
            "src": "assets/widgets/settings/CustomColorPaletteSettingCard.png",
            "alt": "CustomColorPaletteSettingCard 控件截图",
            "caption": "CustomColorPaletteSettingCard"
          }
        ]
      },
      {
        "id": "ColorPickerSettingCard",
        "name": "ColorPickerSettingCard",
        "origin": "custom",
        "summary": "下拉拾色器设置卡。可通过 `from fluentkit import ColorPickerSettingCard` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import ColorPickerSettingCard",
          "signature": "ColorPickerSettingCard(configItem, icon, title, content=None, parent=None, enableAlpha=False)",
          "methods": "`setValue`",
          "signals": "`colorChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "ColorPickerSettingCard 示例",
        "code": "from fluentkit import ColorPickerSettingCard, ColorConfigItem, FluentIcon\n\nconfig = ColorConfigItem(\"Demo\", \"Option\", \"#0078d4\")\nwidget = ColorPickerSettingCard(config, FluentIcon.SETTING, \"下拉拾色器设置卡\")",
        "images": [
          {
            "src": "assets/widgets/settings/ColorPickerSettingCard.png",
            "alt": "ColorPickerSettingCard 控件截图",
            "caption": "ColorPickerSettingCard"
          }
        ]
      },
      {
        "id": "CustomColorPickerSettingCard",
        "name": "CustomColorPickerSettingCard",
        "origin": "custom",
        "summary": "自定义下拉拾色器设置卡。可通过 `from fluentkit import CustomColorPickerSettingCard` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
        "api": {
          "importPath": "from fluentkit import CustomColorPickerSettingCard",
          "signature": "CustomColorPickerSettingCard(configItem, icon, title, content=None, customColors=None, enableAlpha=True, showResetButton=True, parent=None)",
          "methods": "`setCustomColors`, `resetToDefault`, `setValue`",
          "signals": "`colorChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomColorPickerSettingCard 示例",
        "code": "from fluentkit import CustomColorPickerSettingCard, ColorConfigItem, FluentIcon\n\nconfig = ColorConfigItem(\"Demo\", \"Option\", \"#0078d4\")\nwidget = CustomColorPickerSettingCard(config, FluentIcon.SETTING, \"自定义下拉拾色器设置卡\")",
        "images": [
          {
            "src": "assets/widgets/settings/CustomColorPickerSettingCard.png",
            "alt": "CustomColorPickerSettingCard 控件截图",
            "caption": "CustomColorPickerSettingCard"
          }
        ]
      },
      {
        "id": "ColorPickerButton",
        "name": "ColorPickerButton",
        "origin": "official",
        "summary": "设置卡片 `ColorSettingCard` 内置的颜色选择按钮，点击弹出 `ColorDialog` 选择颜色（与 `dialog_box` 下多功能二开 `ColorButton` 不同）。",
        "api": {
          "importPath": "from fluentkit import ColorPickerButton",
          "signature": "ColorPickerButton(color, title, parent=None, enableAlpha=False)",
          "methods": "`setColor(color)`",
          "signals": "`colorChanged(QColor)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtGui import QColor\nfrom fluentkit import ColorPickerButton\n\nbtn = ColorPickerButton(QColor(\"#009faa\"), \"选择主题色\", enableAlpha=True)\nbtn.colorChanged.connect(lambda c: print(c.name()))"
      }
    ]
  },
  {
    "id": "material-media",
    "title": "亚克力与多媒体",
    "category": "设置、材质与媒体",
    "topGroup": "official",
    "module": "fluentkit.components.material / fluentkit.multimedia",
    "origin": "official",
    "extraDep": "非顶层导出 / 部分需 [full]",
    "lead": "这两个子包默认不在顶层 `fluentkit` 自动导出，请显式从子包导入。文末附带亚克力菜单变体与多媒体基类速查表。",
    "widgetGroups": [
      {
        "title": "核心亚克力与多媒体组件",
        "widgets": [
          {
            "id": "Acrylic",
            "name": "AcrylicMenu / AcrylicLineEdit / AcrylicComboBox / AcrylicLabel",
            "aliases": [
              "AcrylicMenu",
              "AcrylicLineEdit",
              "AcrylicSearchLineEdit",
              "AcrylicComboBox",
              "AcrylicEditableComboBox",
              "AcrylicFlyout",
              "AcrylicToolTip",
              "AcrylicLabel"
            ],
            "origin": "official",
            "extraDep": "AcrylicLabel 需 [full]",
            "images": [
              {
                "src": "assets/material-media-preview.png",
                "alt": "亚克力输入与多媒体控制条预览",
                "caption": "上：AcrylicLineEdit / AcrylicComboBox；下：SimpleMediaPlayBar"
              }
            ],
            "summary": "`components.material` 提供 `AcrylicMenu`、`AcrylicLineEdit`、`AcrylicSearchLineEdit`、`AcrylicComboBox`、`AcrylicEditableComboBox`、`AcrylicFlyout`、`AcrylicToolTip` 等。`AcrylicLabel` 位于 `fluentkit.components.widgets.acrylic_label`，依赖 `scipy`/`pillow`/`colorthief`。",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicMenu, AcrylicLineEdit, AcrylicSearchLineEdit, AcrylicComboBox, AcrylicEditableComboBox, AcrylicFlyout, AcrylicToolTip"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.material import AcrylicMenu\nfrom fluentkit import Action, FluentIcon\n\n# window 为父级 QWidget\nmenu = AcrylicMenu(parent=window)\nmenu.addAction(Action(FluentIcon.SYNC, \"刷新\"))"
          },
          {
            "id": "AcrylicBrush",
            "name": "AcrylicBrush",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "亚克力效果核心画刷（支持 DPR 裁剪、异步模糊与有界缓存），可在任意 `QWidget.paintEvent()` 中抓取背景并绘制半透明毛玻璃纹理与噪点叠加。",
            "api": {
              "importPath": "from fluentkit.components.widgets.acrylic_label import AcrylicBrush",
              "signature": "AcrylicBrush(device: QWidget, blurRadius: int, tintColor=QColor(242, 242, 242, 150), luminosityColor=QColor(255, 255, 255, 10), noiseOpacity=0.03)",
              "methods": "`setBlurRadius(radius)`、`setTintColor(color)`、`setLuminosityColor(color)`、`setClipPath(path)`、`setImage(image)`、`grabImage(rect, host=None, asyncBlur=True)`、`paint(painter=None)`、`isAvailable()`、`invalidateCache()`、`dispose()`、`waitForBlur(timeoutMs=2000)`"
            },
            "notes": [
              "也可通过 `from fluentkit.components.material import AcrylicBrush` 导入同一实现。",
              "当模糊依赖不可用或材质策略禁用弹窗特效时会自动降级为纯色表面，避免绘制崩溃。"
            ],
            "codeKind": "snippet",
            "code": "from PySide6.QtGui import QColor, QPainter\nfrom PySide6.QtWidgets import QWidget\nfrom fluentkit.components.widgets.acrylic_label import AcrylicBrush\n\nclass FrostedPanel(QWidget):\n    def __init__(self, parent=None):\n        super().__init__(parent)\n        self.brush = AcrylicBrush(\n            self, blurRadius=25, tintColor=QColor(255, 255, 255, 160)\n        )\n\n    def paintEvent(self, e):\n        painter = QPainter(self)\n        self.brush.paint(painter)\n        super().paintEvent(e)"
          },
          {
            "id": "AcrylicWidget",
            "name": "AcrylicWidget",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "亚克力混入基类，内置 `self.acrylicBrush = AcrylicBrush(self, 30)` 并在 `paintEvent` 中自动适配亮/暗主题与弹窗材质策略。重写 `acrylicClipPath()` 可定制圆角裁剪区域。",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicWidget",
              "signature": "AcrylicWidget(*args, **kwargs)",
              "methods": "`acrylicClipPath() -> QPainterPath`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtGui import QPainterPath\nfrom PySide6.QtWidgets import QWidget\nfrom fluentkit.components.material import AcrylicWidget\n\nclass AcrylicCard(AcrylicWidget, QWidget):\n    def acrylicClipPath(self):\n        path = QPainterPath()\n        path.addRoundedRect(self.rect(), 8, 8)\n        return path"
          },
          {
            "id": "Multimedia",
            "name": "MediaPlayer / StandardMediaPlayBar / SimpleMediaPlayBar / VideoWidget",
            "aliases": [
              "MediaPlayer",
              "StandardMediaPlayBar",
              "SimpleMediaPlayBar",
              "VideoWidget"
            ],
            "origin": "official",
            "images": [
              {
                "src": "assets/material-media-preview.png",
                "alt": "SimpleMediaPlayBar 预览",
                "caption": "共用图：下方为 SimpleMediaPlayBar 播放控制条"
              }
            ],
            "summary": "基于 `QtMultimedia` 的音频与视频播放组件。",
            "api": {
              "importPath": "from fluentkit.multimedia import MediaPlayer, VideoWidget, StandardMediaPlayBar, SimpleMediaPlayBar"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.multimedia import VideoWidget, StandardMediaPlayBar, SimpleMediaPlayBar\n\nvideo = VideoWidget()\nbar_std = StandardMediaPlayBar()\nbar_simple = SimpleMediaPlayBar()"
          }
        ]
      },
      {
        "title": "子类与基类速查",
        "widgets": [
          {
            "id": "AcrylicCheckableMenu",
            "name": "AcrylicCheckableMenu",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "亚克力可选中菜单（多继承 `AcrylicMenuBase` 与 `CheckableMenu`），支持勾选或单选指示器。",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicCheckableMenu",
              "signature": "AcrylicCheckableMenu(title='', parent=None, indicatorType=MenuIndicatorType.CHECK)",
              "methods": "`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import Action, MenuIndicatorType\nfrom fluentkit.components.material import AcrylicCheckableMenu\n\nmenu = AcrylicCheckableMenu(indicatorType=MenuIndicatorType.CHECK)\nact = Action(\"启用自动保存\", checkable=True)\nmenu.addAction(act)"
          },
          {
            "id": "AcrylicSystemTrayMenu",
            "name": "AcrylicSystemTrayMenu",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "面向系统托盘的亚克力圆角菜单（继承 `AcrylicMenu`）。",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicSystemTrayMenu",
              "signature": "AcrylicSystemTrayMenu(title='', parent=None)",
              "methods": "继承 `AcrylicMenu` 与 `RoundMenu` 方法"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import Action\nfrom fluentkit.components.material import AcrylicSystemTrayMenu\n\ntray_menu = AcrylicSystemTrayMenu()\ntray_menu.addAction(Action(\"显示主窗口\"))"
          },
          {
            "id": "AcrylicCheckableSystemTrayMenu",
            "name": "AcrylicCheckableSystemTrayMenu",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "支持选中态指示的系统托盘亚克力菜单（继承 `AcrylicCheckableMenu`）。",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicCheckableSystemTrayMenu",
              "signature": "AcrylicCheckableSystemTrayMenu(title='', parent=None, indicatorType=MenuIndicatorType.CHECK)",
              "methods": "继承 `AcrylicCheckableMenu` 方法"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import Action\nfrom fluentkit.components.material import AcrylicCheckableSystemTrayMenu\n\nmenu = AcrylicCheckableSystemTrayMenu()\nmenu.addAction(Action(\"静音\", checkable=True))"
          },
          {
            "id": "AcrylicCompleterMenu",
            "name": "AcrylicCompleterMenu",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "用于 `AcrylicLineEdit` 的亚克力自动补全菜单（多继承 `AcrylicMenuBase` 与 `CompleterMenu`）。",
            "api": {
              "importPath": "from fluentkit.components.material.acrylic_menu import AcrylicCompleterMenu",
              "signature": "AcrylicCompleterMenu(lineEdit: LineEdit)",
              "methods": "`setItems(items)`、`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.material import AcrylicLineEdit\nfrom fluentkit.components.material.acrylic_menu import AcrylicCompleterMenu\n\nedit = AcrylicLineEdit()\ncompleter = AcrylicCompleterMenu(edit)\ncompleter.setItems([\"Mica\", \"Acrylic\", \"Solid\"])"
          },
          {
            "id": "AcrylicLineEditMenu",
            "name": "AcrylicLineEditMenu",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "单行输入框的亚克力右键菜单（多继承 `AcrylicMenuBase` 与 `LineEditMenu`）。",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicLineEditMenu",
              "signature": "AcrylicLineEditMenu(parent: QLineEdit)",
              "methods": "`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.material import AcrylicLineEdit, AcrylicLineEditMenu\n\nedit = AcrylicLineEdit()\nmenu = AcrylicLineEditMenu(edit)"
          },
          {
            "id": "MediaPlayerBase",
            "name": "MediaPlayerBase",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "媒体播放器抽象基类（继承 `QObject`），统一封装播放状态、进度、倍速、音量与视频输出信号与方法。",
            "api": {
              "importPath": "from fluentkit.multimedia import MediaPlayerBase",
              "signature": "MediaPlayerBase(parent=None)",
              "methods": "`play()`、`pause()`、`stop()`、`isPlaying()`、`setSource(url)`、`setPosition(pos)`、`setVolume(volume)`、`setMuted(isMuted)`、`setPlaybackRate(rate)`、`setVideoOutput(output)`",
              "signals": "`mediaStatusChanged`、`playbackRateChanged`、`positionChanged`、`durationChanged`、`sourceChanged`、`volumeChanged`、`mutedChanged`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.multimedia import MediaPlayerBase\n\nclass CustomPlayer(MediaPlayerBase):\n    pass"
          },
          {
            "id": "MediaPlayBarBase",
            "name": "MediaPlayBarBase",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "媒体播放控制栏基类（继承 `QWidget`），`SimpleMediaPlayBar` 与 `StandardMediaPlayBar` 均继承此类并绑定 `MediaPlayerBase`。",
            "api": {
              "importPath": "from fluentkit.multimedia.media_play_bar import MediaPlayBarBase",
              "signature": "MediaPlayBarBase(parent=None)",
              "methods": "`setMediaPlayer(player)`、`fadeIn()`、`fadeOut()`、`play()`、`pause()`、`stop()`、`togglePlayState()`、`setVolume(volume)`、`setPosition(position)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.multimedia.media_play_bar import MediaPlayBarBase\n\nclass CustomPlayBar(MediaPlayBarBase):\n    def __init__(self, parent=None):\n        super().__init__(parent)"
          },
          {
            "id": "MediaPlayBarButton",
            "name": "MediaPlayBarButton",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "播放栏内使用的透明工具按钮（继承 `TransparentToolButton`），统一播放/暂停/音量等图标按钮外观。",
            "api": {
              "importPath": "from fluentkit.multimedia import MediaPlayBarButton",
              "signature": "MediaPlayBarButton(parent=None)",
              "methods": "继承 `TransparentToolButton` 方法"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import FluentIcon\nfrom fluentkit.multimedia import MediaPlayBarButton\n\nbtn = MediaPlayBarButton()\nbtn.setIcon(FluentIcon.PLAY)"
          },
          {
            "id": "VolumeView",
            "name": "VolumeView",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "音量调节弹出视图（继承 `FlyoutViewBase`），内置静音按钮与音量滑动条，配合播放栏 `Flyout` 使用。",
            "api": {
              "importPath": "from fluentkit.multimedia.media_play_bar import VolumeView",
              "signature": "VolumeView(parent=None)",
              "methods": "`setMuted(isMute)`、`setVolume(volume)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.multimedia.media_play_bar import VolumeView\n\nvol = VolumeView()\nvol.setVolume(60)"
          },
          {
            "id": "GraphicsVideoItem",
            "name": "GraphicsVideoItem",
            "origin": "official",
            "extraDep": "子模块导入",
            "summary": "`VideoWidget` 内部使用的视频图元（继承 `QGraphicsVideoItem`），重写 `paint()` 以配合流畅圆角与渲染控制。",
            "api": {
              "importPath": "from fluentkit.multimedia.video_widget import GraphicsVideoItem",
              "signature": "GraphicsVideoItem(*args, **kwargs)",
              "methods": "`paint(painter, option, widget)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.multimedia.video_widget import GraphicsVideoItem\n\nitem = GraphicsVideoItem()"
          },
          {
            "id": "AcrylicFlyoutView",
            "name": "AcrylicFlyoutView / AcrylicFlyoutViewBase / AcrylicLineEditBase / AcrylicToolTipFilter",
            "aliases": [
              "AcrylicFlyoutViewBase",
              "AcrylicLineEditBase",
              "AcrylicToolTipFilter"
            ],
            "origin": "official",
            "extraDep": "非顶层导出",
            "summary": "亚克力浮出视图基类与标准实现、亚克力输入框基类，以及支持亚克力背景的工具提示事件过滤器（位于 `fluentkit.components.material`）。",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicFlyoutView, AcrylicFlyoutViewBase, AcrylicLineEditBase, AcrylicToolTipFilter",
              "signature": "AcrylicToolTipFilter(parent, showDelay=300, position=ToolTipPosition.TOP)",
              "methods": "`AcrylicFlyoutView.acrylicClipPath()`、`paintEvent(e)`；`AcrylicLineEditBase.setCompleter(c)`、`contextMenuEvent(e)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PushButton\nfrom fluentkit.components.material import AcrylicFlyoutView, AcrylicToolTipFilter\n\nbtn = PushButton(\"悬停提示\")\nbtn.installEventFilter(AcrylicToolTipFilter(btn, showDelay=250))\nview = AcrylicFlyoutView(title=\"提示\", content=\"亚克力浮出视图\")"
          }
        ]
      },
      {
        "title": "扩展控件（PRO 对标）",
        "widgets": [
          {
            "id": "AvatarPicker",
            "name": "AvatarPicker",
            "origin": "custom",
            "summary": "头像选择器。可通过 `from fluentkit import AvatarPicker` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import AvatarPicker",
              "signature": "AvatarPicker(parent=None, *, size=96, shape=CropShape.CIRCLE, placeholder_text='')",
              "methods": "`setAvatarSize`, `setShape`, `setPlaceholderText`, `setAutoCropOnSelect`",
              "signals": "`avatarChanged`, `fileSelected`, `cleared`"
            },
            "codeKind": "snippet",
            "codeTitle": "AvatarPicker 示例",
            "code": "from fluentkit import AvatarPicker\n\nwidget = AvatarPicker()",
            "images": [
              {
                "src": "assets/widgets/material-media/AvatarPicker.png",
                "alt": "AvatarPicker 控件截图",
                "caption": "AvatarPicker"
              }
            ]
          },
          {
            "id": "ImageCropper",
            "name": "ImageCropper",
            "origin": "custom",
            "summary": "图像裁剪器。可通过 `from fluentkit import ImageCropper` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ImageCropper",
              "signature": "ImageCropper(parent=None, *, shape=CropShape.RECTANGLE)",
              "methods": "`setImage`, `cropShape`, `setCropShape`, `setCornerRadius`",
              "signals": "`cropRectChanged`, `cropShapeChanged`, `imageChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ImageCropper 示例",
            "code": "from fluentkit import ImageCropper\n\nwidget = ImageCropper()",
            "images": [
              {
                "src": "assets/widgets/material-media/ImageCropper.png",
                "alt": "ImageCropper 控件截图",
                "caption": "ImageCropper"
              }
            ]
          },
          {
            "id": "ImageComparisonSlider",
            "name": "ImageComparisonSlider",
            "origin": "custom",
            "summary": "图像对比滑块。可通过 `from fluentkit import ImageComparisonSlider` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ImageComparisonSlider",
              "signature": "ImageComparisonSlider(parent=None, *, orientation=Qt.Horizontal, split_position=0.5)",
              "methods": "`setBeforeImage`, `setAfterImage`, `setSplitPosition`, `setOrientation`",
              "signals": "`splitPositionChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ImageComparisonSlider 示例",
            "code": "from fluentkit import ImageComparisonSlider\n\nwidget = ImageComparisonSlider()",
            "images": [
              {
                "src": "assets/widgets/material-media/ImageComparisonSlider.png",
                "alt": "ImageComparisonSlider 控件截图",
                "caption": "ImageComparisonSlider"
              }
            ]
          },
          {
            "id": "ImageMagnifierWidget",
            "name": "ImageMagnifierWidget",
            "origin": "custom",
            "summary": "图像放大镜组件。可通过 `from fluentkit import ImageMagnifierWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ImageMagnifierWidget",
              "signature": "ImageMagnifierWidget(parent=None, *, zoom_factor=2.0, lens_radius=56.0)",
              "methods": "`setImage`, `setZoomFactor`, `setLensRadius`, `setLensShape`",
              "signals": "`zoomFactorChanged`, `lensPositionChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ImageMagnifierWidget 示例",
            "code": "from fluentkit import ImageMagnifierWidget\n\nwidget = ImageMagnifierWidget()",
            "images": [
              {
                "src": "assets/widgets/material-media/ImageMagnifierWidget.png",
                "alt": "ImageMagnifierWidget 控件截图",
                "caption": "ImageMagnifierWidget"
              }
            ]
          },
          {
            "id": "TextWatermarkWidget",
            "name": "TextWatermarkWidget",
            "origin": "custom",
            "summary": "文本水印组件。可通过 `from fluentkit import TextWatermarkWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import TextWatermarkWidget",
              "signature": "TextWatermarkWidget(text='WATERMARK', parent=None)",
              "methods": "`setText`, `setWatermarkFont`, `setColor`, `setImage`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "TextWatermarkWidget 示例",
            "code": "from fluentkit import TextWatermarkWidget\n\nwidget = TextWatermarkWidget()",
            "images": [
              {
                "src": "assets/widgets/material-media/TextWatermarkWidget.png",
                "alt": "TextWatermarkWidget 控件截图",
                "caption": "TextWatermarkWidget"
              }
            ]
          },
          {
            "id": "ImageWatermarkWidget",
            "name": "ImageWatermarkWidget",
            "origin": "custom",
            "summary": "图片水印组件。可通过 `from fluentkit import ImageWatermarkWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import ImageWatermarkWidget",
              "signature": "ImageWatermarkWidget(parent=None, *, watermark=None)",
              "methods": "`setWatermarkImage`, `setWatermarkScale`, `setImage`, `setOpacity`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ImageWatermarkWidget 示例",
            "code": "from fluentkit import ImageWatermarkWidget\n\nwidget = ImageWatermarkWidget()",
            "images": [
              {
                "src": "assets/widgets/material-media/ImageWatermarkWidget.png",
                "alt": "ImageWatermarkWidget 控件截图",
                "caption": "ImageWatermarkWidget"
              }
            ]
          },
          {
            "id": "AudiowaveformWidget",
            "name": "AudiowaveformWidget",
            "origin": "custom",
            "summary": "音频波形组件。可通过 `from fluentkit import AudiowaveformWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import AudiowaveformWidget",
              "signature": "AudiowaveformWidget(parent=None, *, samples=None, style='bars')",
              "methods": "`setSamples`, `clearSamples`, `setAutoScale`, `setSampleRange`",
              "signals": "`progressChanged`, `seekRequested`, `samplesChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "AudiowaveformWidget 示例",
            "code": "from fluentkit import AudiowaveformWidget\n\nwidget = AudiowaveformWidget()",
            "images": [
              {
                "src": "assets/widgets/material-media/AudiowaveformWidget.png",
                "alt": "AudiowaveformWidget 控件截图",
                "caption": "AudiowaveformWidget"
              }
            ]
          },
          {
            "id": "DropSingleFileWidget",
            "name": "DropSingleFileWidget",
            "origin": "custom",
            "summary": "拖放单文件组件。可通过 `from fluentkit import DropSingleFileWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import DropSingleFileWidget",
              "signature": "DropSingleFileWidget(parent=None, *, title=None, description=None, allowed_extensions=None, file_filter='')",
              "methods": "`setAllowedExtensions`, `setFileFilter`, `setFilePath`, `setTitle`",
              "signals": "`fileSelected`, `pathChanged`, `rejected`"
            },
            "codeKind": "snippet",
            "codeTitle": "DropSingleFileWidget 示例",
            "code": "from fluentkit import DropSingleFileWidget\n\nwidget = DropSingleFileWidget()",
            "images": [
              {
                "src": "assets/widgets/material-media/DropSingleFileWidget.png",
                "alt": "DropSingleFileWidget 控件截图",
                "caption": "DropSingleFileWidget"
              }
            ]
          },
          {
            "id": "DropMultiFilesWidget",
            "name": "DropMultiFilesWidget",
            "origin": "custom",
            "summary": "拖放多文件组件。可通过 `from fluentkit import DropMultiFilesWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import DropMultiFilesWidget",
              "signature": "DropMultiFilesWidget(parent=None, *, title=None, description=None, allowed_extensions=None, file_filter='', max_files=0, append_mode=True)",
              "methods": "`setAllowedExtensions`, `setFileFilter`, `setMaxItems`, `setAppendMode`",
              "signals": "`filesSelected`, `pathsChanged`, `rejected`"
            },
            "codeKind": "snippet",
            "codeTitle": "DropMultiFilesWidget 示例",
            "code": "from fluentkit import DropMultiFilesWidget\n\nwidget = DropMultiFilesWidget()",
            "images": [
              {
                "src": "assets/widgets/material-media/DropMultiFilesWidget.png",
                "alt": "DropMultiFilesWidget 控件截图",
                "caption": "DropMultiFilesWidget"
              }
            ]
          },
          {
            "id": "DropSingleFolderWidget",
            "name": "DropSingleFolderWidget",
            "origin": "custom",
            "summary": "拖放单文件夹组件。可通过 `from fluentkit import DropSingleFolderWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import DropSingleFolderWidget",
              "signature": "DropSingleFolderWidget(parent=None, *, title=None, description=None)",
              "methods": "`setFolderPath`, `setTitle`, `setDescription`, `setButtonText`",
              "signals": "`folderSelected`, `pathChanged`, `rejected`"
            },
            "codeKind": "snippet",
            "codeTitle": "DropSingleFolderWidget 示例",
            "code": "from fluentkit import DropSingleFolderWidget\n\nwidget = DropSingleFolderWidget()",
            "images": [
              {
                "src": "assets/widgets/material-media/DropSingleFolderWidget.png",
                "alt": "DropSingleFolderWidget 控件截图",
                "caption": "DropSingleFolderWidget"
              }
            ]
          },
          {
            "id": "DropMultiFoldersWidget",
            "name": "DropMultiFoldersWidget",
            "origin": "custom",
            "summary": "拖放多文件夹组件。可通过 `from fluentkit import DropMultiFoldersWidget` 直接导入（已纳入 Liber Gallery 交互预览与回归测试）。",
            "api": {
              "importPath": "from fluentkit import DropMultiFoldersWidget",
              "signature": "DropMultiFoldersWidget(parent=None, *, title=None, description=None, max_folders=0, append_mode=True)",
              "methods": "`setMaxItems`, `setAppendMode`, `setFolderPaths`, `addFolderPaths`",
              "signals": "`foldersSelected`, `pathsChanged`, `rejected`"
            },
            "codeKind": "snippet",
            "codeTitle": "DropMultiFoldersWidget 示例",
            "code": "from fluentkit import DropMultiFoldersWidget\n\nwidget = DropMultiFoldersWidget()",
            "images": [
              {
                "src": "assets/widgets/material-media/DropMultiFoldersWidget.png",
                "alt": "DropMultiFoldersWidget 控件截图",
                "caption": "DropMultiFoldersWidget"
              }
            ]
          }
        ]
      }
    ],
    "callout": {
      "type": "info",
      "text": "官方 Gallery 聚合演示入口 `official-material` 对应 `examples.gallery.app.view.material_interface.MaterialInterface`。"
    },
    "keywords": "MaterialInterface official-material 材质效果"
  },
  {
    "id": "common-utils",
    "title": "主题、配置与路由",
    "category": "通用与扩展图标",
    "topGroup": "official",
    "module": "fluentkit.common",
    "origin": "official",
    "lead": "提供全局配置持久化、主题切换与系统深浅色监听、页面路由与国际化翻译（非视觉 API）。专题详解请分别查阅 [图标指南](#/icon)、[主题与样式](#/theme)、[QConfig 配置](#/config) 与 [国际化与翻译](#/i18n)。",
    "widgets": [
      {
        "id": "ThemeAndConfig",
        "name": "setTheme / setThemeColor / qconfig / FluentTranslator",
        "origin": "official",
        "summary": "全局控制主题与主强调色，配合 `SystemThemeListener` 实现跟随系统动态切换；`qconfig` 提供 JSON 配置读写与校验器（`BoolValidator`、`OptionsValidator`、`RangeValidator`）。",
        "api": {
          "importPath": "from fluentkit import setTheme, toggleTheme, setThemeColor, Theme, SystemThemeListener, FluentTranslator, qconfig, qrouter"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import (\n    setTheme, setThemeColor, Theme,\n    SystemThemeListener, FluentTranslator\n)\n\n# app 为 QApplication，window 为主窗口实例\nsetTheme(Theme.AUTO)\nsetThemeColor(\"#009faa\")\ntranslator = FluentTranslator()\napp.installTranslator(translator)\n\nlistener = SystemThemeListener(window)\nlistener.start()"
      },
      {
        "id": "WindowMaterialAPIs",
        "name": "Fluent 窗口材质与表面解析 API",
        "aliases": [
          "WindowMaterialController",
          "MaterialMode",
          "MaterialPolicy",
          "MaterialDecision",
          "MaterialEnvironment",
          "SystemConstraints",
          "MaterialCapabilities",
          "WindowMaterialApplyResult",
          "SurfaceRole",
          "SurfaceState",
          "SurfaceSpec",
          "VALID_MATERIALS",
          "TRANSLUCENT_MATERIALS",
          "effective_material",
          "is_high_contrast",
          "is_translucent_material",
          "effects_allowed",
          "set_surface_material_override",
          "surface_spec",
          "surface_color",
          "surface_border_color",
          "control_state_spec",
          "paint_focus_ring",
          "has_user_custom_qss",
          "subscribe_material_surface",
          "unsubscribe_material_surface",
          "clear_surface_cache",
          "surface_cache_stats",
          "normalize_material_mode",
          "probe_environment",
          "probe_system_constraints",
          "active_controllers",
          "apply_native_backdrop",
          "controller_for",
          "forget_native_hwnd",
          "has_native_backdrop_api",
          "WindowEffect",
          "WindowMaterialPage"
        ],
        "origin": "custom",
        "extraDep": "非顶层导出",
        "summary": "自 `1.11.3.post3` 起引入的统一原生窗口材质控制器与控件表面解析系统，支持 `solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast` 模式及 `BASE` / `NAV` / `CONTENT` / `CARD` / `INPUT` / `POPUP` / `DATA` 七类表面角色与 `NORMAL` / `HOVER` / `PRESSED` / `FOCUS` / `SELECTED` / `DISABLED` / `ERROR` 状态。",
        "api": {
          "importPath": "from fluentkit.common.material_policy import MaterialMode, MaterialPolicy, MaterialDecision, MaterialEnvironment, SystemConstraints, WindowEffect, normalize_material_mode, probe_environment, probe_system_constraints\nfrom fluentkit.common.material_surface import SurfaceRole, SurfaceState, SurfaceSpec, VALID_MATERIALS, TRANSLUCENT_MATERIALS, effective_material, is_high_contrast, is_translucent_material, effects_allowed, set_surface_material_override, surface_spec, surface_color, surface_border_color, control_state_spec, paint_focus_ring, has_user_custom_qss, subscribe_material_surface, unsubscribe_material_surface, clear_surface_cache, surface_cache_stats\nfrom fluentkit.window.material_controller import WindowMaterialController, MaterialCapabilities, WindowMaterialApplyResult, active_controllers, apply_native_backdrop, controller_for, forget_native_hwnd, has_native_backdrop_api"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.common.material_surface import (\n    SurfaceRole, SurfaceState, control_state_spec, effective_material, is_high_contrast\n)\n\nmode = effective_material(widget)\nspec = control_state_spec(widget, SurfaceRole.CARD, SurfaceState.NORMAL)\nprint(mode, is_high_contrast(widget), spec.background.name())",
        "notes": [
          "Gallery 验收页入口：`drawer-window/window-material`，对应 `examples.liber_gallery.pages.window_material_page.WindowMaterialPage(parent=None, *, controller_factory=None, surface_resolver=None, effects_checker=None)`。"
        ],
        "images": [
          {
            "src": "assets/widgets/common-utils/WindowMaterialAPIs.png",
            "alt": "Fluent 窗口材质与表面解析 API 控件截图",
            "caption": "Fluent 窗口材质与表面解析 API"
          }
        ]
      },
      {
        "id": "DesignTokensAndStyleHelpers",
        "name": "设计令牌、样式表与辅助工具全量 API",
        "aliases": [
          "MotionToken",
          "SemanticColor",
          "MOTION_DURATIONS",
          "DENSITY_METRICS",
          "DesignTokensManager",
          "colorToQss",
          "isReducedMotion",
          "setSemanticColorOverride",
          "clearSemanticColorOverride",
          "setMetricOverride",
          "clearMetricOverride",
          "setMotionDurationOverride",
          "clearMotionDurationOverride",
          "setWidgetDensity",
          "setWidgetReducedMotion",
          "setWidgetSemanticColor",
          "setWidgetMetric",
          "setWidgetMotionDuration",
          "clearWidgetDesignOverrides",
          "widgetDensity",
          "widgetReducedMotion",
          "semanticColor",
          "designMetrics",
          "designMetric",
          "motionDuration",
          "ThemeColor",
          "FluentThemeColor",
          "FluentSystemColor",
          "ConfigSerializer",
          "ConfigValidator",
          "StyleSheetBase",
          "StyleSheetCompose",
          "getStyleSheet",
          "applyThemeColor",
          "renderQss",
          "fontStyleSheet",
          "TextWrap",
          "exceptionHandler",
          "getIconColor",
          "drawSvgIcon",
          "drawIcon",
          "writeSvg"
        ],
        "origin": "enhanced",
        "summary": "M2/M13 设计令牌管理器（语义色、尺寸、三档密度、动效时长、局部控件覆盖）、主题色枚举、样式表渲染、字体/文本换行、配置校验序列化以及 SVG 绘制辅助 API。",
        "api": {
          "importPath": "from fluentkit import DesignTokensManager, SemanticColor, MotionToken, MOTION_DURATIONS, DENSITY_METRICS, semanticColor, designMetrics, designMetric, motionDuration, isReducedMotion, colorToQss, setSemanticColorOverride, clearSemanticColorOverride, setMetricOverride, clearMetricOverride, setMotionDurationOverride, clearMotionDurationOverride, setWidgetDensity, setWidgetReducedMotion, setWidgetSemanticColor, setWidgetMetric, setWidgetMotionDuration, clearWidgetDesignOverrides, widgetDensity, widgetReducedMotion\nfrom fluentkit import ThemeColor, FluentThemeColor, FluentSystemColor, ConfigSerializer, ConfigValidator, StyleSheetBase, StyleSheetCompose, getStyleSheet, applyThemeColor, renderQss, fontStyleSheet, TextWrap, exceptionHandler, getIconColor, drawSvgIcon, drawIcon, writeSvg"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SemanticColor, MotionToken, semanticColor, motionDuration, setWidgetDensity, DensityMode\n\naccent = semanticColor(SemanticColor.ACCENT)\ndur_ms = motionDuration(MotionToken.FAST)\nsetWidgetDensity(panel, DensityMode.COMPACT)",
        "images": [
          {
            "src": "assets/widgets/common-utils/DesignTokensAndStyleHelpers.png",
            "alt": "设计令牌、样式表与辅助工具全量 API 控件截图",
            "caption": "设计令牌、样式表与辅助工具全量 API"
          }
        ]
      }
    ]
  }
];
