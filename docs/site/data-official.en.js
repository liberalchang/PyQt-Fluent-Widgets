window.DOCS_OFFICIAL_EN = [
  {
    "id": "buttons",
    "title": "Buttons",
    "category": "Basic Input",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.button",
    "importHint": "from fluentkit import PushButton, PrimaryPushButton, ...",
    "origin": "official",
    "lead": "Provides all user-facing button variants (corresponding to the 26 exports of `button.py`, where `ToggleButton` and `SplitWidgetBase` are internal base classes). Every common widget can be jumped to directly via its class-name anchor to see the matching preview image.",
    "widgetGroups": [
      {
        "title": "Standard buttons",
        "widgets": [
          {
            "id": "PushButton",
            "name": "PushButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/en/btn-push.png",
                "alt": "PushButton text and icon styles",
                "caption": "PushButton: without icon / with icon"
              }
            ],
            "summary": "A standard Fluent button that displays text (with an optional leading icon); API-compatible with `QPushButton`.",
            "difference": "Has lower visual weight than `PrimaryPushButton`, suited to secondary actions; for icon-only cases use `ToolButton`.",
            "api": {
              "importPath": "from fluentkit import PushButton, FluentIcon",
              "signature": "PushButton(icon, text, parent=None) | PushButton(text, parent=None)",
              "methods": "`setIcon(icon)`, `setText(text)`, `setIconSize(size)`",
              "signals": "Inherits `QPushButton.clicked`",
              "scenes": "Secondary dialog buttons, auxiliary form actions"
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
                "src": "assets/en/btn-tool.png",
                "alt": "ToolButton icon-only button",
                "caption": "ToolButton: compact icon-only button"
              }
            ],
            "summary": "A compact icon-only button, suited to toolbars, card top-right corners, or table action columns.",
            "difference": "Displays no text by default and is smaller in both width and height; use `PrimaryToolButton` to emphasize a primary action.",
            "api": {
              "importPath": "from fluentkit import ToolButton, FluentIcon",
              "signature": "ToolButton(icon, parent=None)",
              "methods": "`setIcon(icon)`, `setIconSize(QSize)`"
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
                "src": "assets/en/btn-primary-push.png",
                "alt": "PrimaryPushButton theme accent button",
                "caption": "PrimaryPushButton: accent-color primary action button"
              }
            ],
            "summary": "A primary action button filled with the theme accent color, automatically following `setThemeColor()`.",
            "difference": "Usually place only one primary button per action area to guide the core action (submit, save, run).",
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
                "src": "assets/en/btn-primary-tool.png",
                "alt": "PrimaryToolButton accent-colored icon-only button",
                "caption": "PrimaryToolButton: accent-colored icon-only button"
              }
            ],
            "summary": "An accent-colored icon-only button used the same way as `QToolButton`; use it when you want to highlight an icon action.",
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
                "src": "assets/en/btn-transparent-push.png",
                "alt": "TransparentPushButton transparent button",
                "caption": "TransparentPushButton: borderless transparent button"
              }
            ],
            "summary": "A text/icon button with no border or background by default, showing a soft background on hover; used the same way as `QPushButton`.",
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
                "src": "assets/en/btn-transparent-tool.png",
                "alt": "TransparentToolButton transparent icon-only button",
                "caption": "TransparentToolButton: commonly used in title bars and action bars"
              }
            ],
            "summary": "A transparent-background icon-only button widely used in title bars, message action bars, and lightweight toolbars.",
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
                "src": "assets/en/btn-hyperlink.png",
                "alt": "HyperlinkButton hyperlink button",
                "caption": "HyperlinkButton: text / icon hyperlink button"
              }
            ],
            "summary": "An accent-colored text hyperlink button; clicking opens the target URL in the system browser by default.",
            "difference": "Use `HyperlinkLabel` when embedding inline in body text; use `HyperlinkButton` for a standalone action area.",
            "api": {
              "importPath": "from fluentkit import HyperlinkButton, FluentIcon",
              "signature": "HyperlinkButton(url: str, text: str, parent=None, icon=None)",
              "methods": "`setUrl(url)`, `getUrl()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import HyperlinkButton, FluentIcon\n\nlink = HyperlinkButton(\n    \"https://github.com/liberalchang/PySide6-Fluent-Kit\",\n    \"GitHub repository\",\n    icon=FluentIcon.LINK\n)"
          }
        ]
      },
      {
        "title": "Toggle and pill buttons",
        "widgets": [
          {
            "id": "TogglePushButton",
            "name": "TogglePushButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/en/btn-toggle.png",
                "alt": "Toggle button series",
                "caption": "Includes TogglePushButton / ToggleToolButton / TransparentToggle variants"
              }
            ],
            "summary": "A toggle button that can stay pressed/selected, with the selected state shown in the theme accent color.",
            "api": {
              "importPath": "from fluentkit import TogglePushButton, FluentIcon",
              "methods": "`setChecked(bool)`, `isChecked()`",
              "signals": "`toggled(bool)`, `clicked(bool)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TogglePushButton, FluentIcon\n\npin = TogglePushButton(FluentIcon.SEND, \"Checked\")\npin.setChecked(True)",
            "aliases": [
              "ToggleButton"
            ],
            "notes": [
              "`ToggleButton` is a public alias for `TogglePushButton` (`fluentkit.ToggleButton is fluentkit.TogglePushButton` is `True`) and can be found directly in search."
            ]
          },
          {
            "id": "ToggleToolButton",
            "name": "ToggleToolButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/en/btn-toggle.png",
                "alt": "ToggleToolButton selected-state preview",
                "caption": "Shared Toggle series image: the three hearts on the left are ToggleToolButton"
              }
            ],
            "summary": "An icon-only toggle button suited to boolean tool states such as favorites, mute, or lock.",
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
                "src": "assets/en/btn-toggle.png",
                "alt": "TransparentTogglePushButton transparent toggle button",
                "caption": "Shared Toggle series image: the four Pins on the left are TransparentTogglePushButton"
              }
            ],
            "summary": "A text/icon toggle button that is fully transparent when unchecked and highlighted when checked.",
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
                "src": "assets/en/btn-toggle.png",
                "alt": "TransparentToggleToolButton preview",
                "caption": "Shared Toggle series image: the rightmost Flag is TransparentToggleToolButton"
              }
            ],
            "summary": "A transparent-background icon-only toggle button, suited to lightweight toolbars in editors or canvases.",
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
                "src": "assets/en/btn-pill.png",
                "alt": "PillPushButton and PillToolButton pill buttons",
                "caption": "PillPushButton (selected / unselected) and PillToolButton"
              }
            ],
            "summary": "A fully rounded (pill-shaped) toggle button suited to filter tags and Chip groups.",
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
                "src": "assets/en/btn-pill.png",
                "alt": "PillToolButton pill icon button",
                "caption": "Shared Pill series image: the filter icon on the right is PillToolButton"
              }
            ],
            "summary": "A circular pill icon toggle button.",
            "api": {
              "importPath": "from fluentkit import PillToolButton, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PillToolButton, FluentIcon\n\nfilt = PillToolButton(FluentIcon.FILTER)\nfilt.setChecked(True)"
          }
        ]
      },
      {
        "title": "Drop-down, split, and radio buttons",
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
                "src": "assets/en/btn-dropdown.png",
                "alt": "Preview of all DropDown button variants",
                "caption": "From left to right: DropDownPushButton / Primary / Transparent / DropDownToolButton / PrimaryDropDownToolButton"
              }
            ],
            "summary": "Clicking anywhere on the button pops up the associated `RoundMenu`. The family also provides `PrimaryDropDownPushButton` and `TransparentDropDownPushButton`.",
            "api": {
              "importPath": "from fluentkit import DropDownPushButton, PrimaryDropDownPushButton, TransparentDropDownPushButton, RoundMenu, Action, FluentIcon",
              "methods": "`setMenu(menu)`, `menu()`"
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
                "src": "assets/en/btn-dropdown.png",
                "alt": "DropDownToolButton icon drop-down button",
                "caption": "Shared DropDown image: the second-from-right and rightmost are the ToolButton variants"
              }
            ],
            "summary": "An icon-only drop-down button. The family also provides `PrimaryDropDownToolButton` and `TransparentDropDownToolButton`.",
            "api": {
              "importPath": "from fluentkit import DropDownToolButton, PrimaryDropDownToolButton, TransparentDropDownToolButton, RoundMenu, Action, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import DropDownToolButton, RoundMenu, Action, FluentIcon\n\nmenu = RoundMenu()\nmenu.addAction(Action(FluentIcon.SETTING, \"Options\"))\nbtn = DropDownToolButton(FluentIcon.SETTING)\nbtn.setMenu(menu)"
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
                "src": "assets/en/btn-split.png",
                "alt": "Preview of all Split button variants",
                "caption": "From left to right: SplitPushButton / PrimarySplitPushButton / SplitToolButton / PrimarySplitToolButton"
              }
            ],
            "summary": "The left main area performs the default action directly, while the right arrow opens a flyout or menu (`setFlyout()`). A primary-color variant `PrimarySplitPushButton` is also available.",
            "api": {
              "importPath": "from fluentkit import SplitPushButton, PrimarySplitPushButton, RoundMenu, Action, FluentIcon",
              "methods": "`setFlyout(flyout_or_menu)`",
              "signals": "`clicked()` (left main area)"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PrimarySplitPushButton, RoundMenu, Action, FluentIcon\n\nmenu = RoundMenu()\nmenu.addAction(Action(FluentIcon.SAVE_AS, \"Save as\"))\n\nsplit = PrimarySplitPushButton(FluentIcon.SAVE, \"Save\")\nsplit.setFlyout(menu)"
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
                "src": "assets/en/btn-split.png",
                "alt": "SplitToolButton icon split button",
                "caption": "Shared Split image: the two on the right are SplitToolButton / PrimarySplitToolButton"
              }
            ],
            "summary": "An icon-only split button; a primary-color emphasis variant `PrimarySplitToolButton` is also available.",
            "api": {
              "importPath": "from fluentkit import SplitToolButton, PrimarySplitToolButton"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import SplitToolButton, RoundMenu, Action, FluentIcon\n\nmenu = RoundMenu()\nmenu.addAction(Action(FluentIcon.EDIT, \"Rename\"))\nsp = SplitToolButton(FluentIcon.EDIT)\nsp.setFlyout(menu)"
          },
          {
            "id": "RadioButton",
            "name": "RadioButton",
            "origin": "official",
            "images": [
              {
                "src": "assets/en/btn-radio.png",
                "alt": "RadioButton mutually exclusive radio button preview",
                "caption": "RadioButton: mutually exclusive selection within the same container"
              }
            ],
            "summary": "A mutually exclusive radio button; only one item can be selected within the same parent container (or the same `QButtonGroup`).",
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
        "title": "Extended widgets (PRO parity)",
        "widgets": [
          {
            "id": "FilledPushButton",
            "name": "FilledPushButton",
            "origin": "custom",
            "summary": "A filled button. Can be imported directly via `from fluentkit import FilledPushButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import FilledPushButton",
              "signature": "FilledPushButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`, `setFillColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "FilledPushButton example",
            "code": "from fluentkit import FilledPushButton\n\nwidget = FilledPushButton(\"Save\")",
            "images": [
              {
                "src": "assets/en/widgets/buttons/FilledPushButton.png",
                "alt": "FilledPushButton screenshot",
                "caption": "FilledPushButton"
              }
            ]
          },
          {
            "id": "FilledToolButton",
            "name": "FilledToolButton",
            "origin": "custom",
            "summary": "A filled tool button. Can be imported directly via `from fluentkit import FilledToolButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import FilledToolButton",
              "signature": "FilledToolButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`, `setFillColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "FilledToolButton example",
            "code": "from fluentkit import FilledToolButton, FluentIcon\n\nwidget = FilledToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/en/widgets/buttons/FilledToolButton.png",
                "alt": "FilledToolButton screenshot",
                "caption": "FilledToolButton"
              }
            ]
          },
          {
            "id": "OutlinedPushButton",
            "name": "OutlinedPushButton",
            "origin": "custom",
            "summary": "An outlined button. Can be imported directly via `from fluentkit import OutlinedPushButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import OutlinedPushButton",
              "signature": "OutlinedPushButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`, `setOutlineColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "OutlinedPushButton example",
            "code": "from fluentkit import OutlinedPushButton\n\nwidget = OutlinedPushButton(\"Save\")",
            "images": [
              {
                "src": "assets/en/widgets/buttons/OutlinedPushButton.png",
                "alt": "OutlinedPushButton screenshot",
                "caption": "OutlinedPushButton"
              }
            ]
          },
          {
            "id": "OutlinedToolButton",
            "name": "OutlinedToolButton",
            "origin": "custom",
            "summary": "An outlined tool button. Can be imported directly via `from fluentkit import OutlinedToolButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import OutlinedToolButton",
              "signature": "OutlinedToolButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`, `setOutlineColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "OutlinedToolButton example",
            "code": "from fluentkit import OutlinedToolButton, FluentIcon\n\nwidget = OutlinedToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/en/widgets/buttons/OutlinedToolButton.png",
                "alt": "OutlinedToolButton screenshot",
                "caption": "OutlinedToolButton"
              }
            ]
          },
          {
            "id": "TextPushButton",
            "name": "TextPushButton",
            "origin": "custom",
            "summary": "A text button. Can be imported directly via `from fluentkit import TextPushButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import TextPushButton",
              "signature": "TextPushButton(parent=None)",
              "methods": "`setVariant`, `setBorderRadius`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TextPushButton example",
            "code": "from fluentkit import TextPushButton\n\nwidget = TextPushButton(\"Save\")",
            "images": [
              {
                "src": "assets/en/widgets/buttons/TextPushButton.png",
                "alt": "TextPushButton screenshot",
                "caption": "TextPushButton"
              }
            ]
          },
          {
            "id": "TextToolButton",
            "name": "TextToolButton",
            "origin": "custom",
            "summary": "A text tool button. Can be imported directly via `from fluentkit import TextToolButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import TextToolButton",
              "signature": "TextToolButton(parent=None)",
              "methods": "`setVariant`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TextToolButton example",
            "code": "from fluentkit import TextToolButton, FluentIcon\n\nwidget = TextToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/en/widgets/buttons/TextToolButton.png",
                "alt": "TextToolButton screenshot",
                "caption": "TextToolButton"
              }
            ]
          },
          {
            "id": "RoundPushButton",
            "name": "RoundPushButton",
            "origin": "custom",
            "summary": "A rounded button. Can be imported directly via `from fluentkit import RoundPushButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import RoundPushButton",
              "signature": "RoundPushButton(parent=None)",
              "methods": "`setBorderRadius`, `setAccent`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "RoundPushButton example",
            "code": "from fluentkit import RoundPushButton\n\nwidget = RoundPushButton(\"Save\")",
            "images": [
              {
                "src": "assets/en/widgets/buttons/RoundPushButton.png",
                "alt": "RoundPushButton screenshot",
                "caption": "RoundPushButton"
              }
            ]
          },
          {
            "id": "RoundToolButton",
            "name": "RoundToolButton",
            "origin": "custom",
            "summary": "A rounded tool button. Can be imported directly via `from fluentkit import RoundToolButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import RoundToolButton",
              "signature": "RoundToolButton(parent=None)",
              "methods": "`setBorderRadius`, `setAccent`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "RoundToolButton example",
            "code": "from fluentkit import RoundToolButton, FluentIcon\n\nwidget = RoundToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/en/widgets/buttons/RoundToolButton.png",
                "alt": "RoundToolButton screenshot",
                "caption": "RoundToolButton"
              }
            ]
          },
          {
            "id": "HyperlinkToolButton",
            "name": "HyperlinkToolButton",
            "origin": "custom",
            "summary": "A hyperlink tool button. Can be imported directly via `from fluentkit import HyperlinkToolButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import HyperlinkToolButton",
              "signature": "HyperlinkToolButton(parent=None)",
              "methods": "`setUrl`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "HyperlinkToolButton example",
            "code": "from fluentkit import HyperlinkToolButton, FluentIcon\n\nwidget = HyperlinkToolButton(\"https://liberalchang.github.io/PySide6-Fluent-Kit/\", FluentIcon.LINK)",
            "images": [
              {
                "src": "assets/en/widgets/buttons/HyperlinkToolButton.png",
                "alt": "HyperlinkToolButton screenshot",
                "caption": "HyperlinkToolButton"
              }
            ]
          },
          {
            "id": "GlassPushButton",
            "name": "GlassPushButton",
            "origin": "custom",
            "summary": "A glass-textured button. Can be imported directly via `from fluentkit import GlassPushButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import GlassPushButton",
              "signature": "GlassPushButton(parent=None)",
              "methods": "`setBorderRadius`, `setTintColor`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "GlassPushButton example",
            "code": "from fluentkit import GlassPushButton\n\nwidget = GlassPushButton(\"Save\")",
            "images": [
              {
                "src": "assets/en/widgets/buttons/GlassPushButton.png",
                "alt": "GlassPushButton screenshot",
                "caption": "GlassPushButton"
              }
            ]
          },
          {
            "id": "LuminaPushButton",
            "name": "LuminaPushButton",
            "origin": "custom",
            "summary": "A glow button. Can be imported directly via `from fluentkit import LuminaPushButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import LuminaPushButton",
              "signature": "LuminaPushButton(parent=None)",
              "methods": "`setBorderRadius`, `setGlowColors`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "LuminaPushButton example",
            "code": "from fluentkit import LuminaPushButton\n\nwidget = LuminaPushButton(\"Save\")",
            "images": [
              {
                "src": "assets/en/widgets/buttons/LuminaPushButton.png",
                "alt": "LuminaPushButton screenshot",
                "caption": "LuminaPushButton"
              }
            ]
          },
          {
            "id": "TransparentCircleToolButton",
            "name": "TransparentCircleToolButton",
            "origin": "custom",
            "summary": "A transparent circular tool button. Can be imported directly via `from fluentkit import TransparentCircleToolButton` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import TransparentCircleToolButton",
              "signature": "TransparentCircleToolButton(parent=None)",
              "methods": "`setEnabled`, `setVisible`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TransparentCircleToolButton example",
            "code": "from fluentkit import TransparentCircleToolButton, FluentIcon\n\nwidget = TransparentCircleToolButton(FluentIcon.ADD)",
            "images": [
              {
                "src": "assets/en/widgets/buttons/TransparentCircleToolButton.png",
                "alt": "TransparentCircleToolButton screenshot",
                "caption": "TransparentCircleToolButton"
              }
            ]
          },
          {
            "id": "Chip",
            "name": "Chip",
            "origin": "custom",
            "summary": "A chip widget. Can be imported directly via `from fluentkit import Chip` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import Chip",
              "signature": "Chip(parent=None)",
              "methods": "`setText`, `setIcon`, `setIconSize`, `setUserData`",
              "signals": "`clicked`, `toggled`, `closed`"
            },
            "codeKind": "snippet",
            "codeTitle": "Chip example",
            "code": "from fluentkit import Chip\n\nwidget = Chip(\"Completed only\", checked=True)",
            "images": [
              {
                "src": "assets/en/widgets/buttons/Chip.png",
                "alt": "Chip screenshot",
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
    "title": "Checkboxes and Switches",
    "category": "Basic Input",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{check_box, switch_button}",
    "origin": "official",
    "lead": "Covers the tri-state `CheckBox` and the `SwitchButton` with an animated sliding indicator.",
    "widgets": [
      {
        "id": "CheckBox",
        "name": "CheckBox",
        "origin": "official",
        "images": [
          {
            "src": "assets/en/official-inputs-basic.png",
            "alt": "Combined preview of CheckBox and SwitchButton",
            "caption": "The left two are CheckBox (Checked / Tristate), immediately followed by SwitchButton"
          }
        ],
        "summary": "A Fluent-style checkbox supporting two and three states (`Qt.PartiallyChecked`).",
        "api": {
          "importPath": "from fluentkit import CheckBox",
          "signature": "CheckBox(text: str=\"\", parent=None)",
          "methods": "`setTristate(bool)`, `setCheckState(Qt.CheckState)`, `isChecked()`",
          "signals": "`stateChanged(int)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom fluentkit import CheckBox\n\ncb = CheckBox(\"Enable auto-save\")\ncb.setTristate(True)\ncb.setCheckState(Qt.PartiallyChecked)"
      },
      {
        "id": "SwitchButton",
        "name": "SwitchButton",
        "origin": "official",
        "images": [
          {
            "src": "assets/en/official-inputs-basic.png",
            "alt": "SwitchButton toggle preview",
            "caption": "Shared input composite image: the middle switch is SwitchButton"
          }
        ],
        "summary": "A boolean toggle suited to changes that take effect immediately; use `IndicatorPosition.LEFT/RIGHT` to adjust the knob position.",
        "difference": "Compared with `CheckBox`, `SwitchButton` means enabling or disabling a feature immediately; use `CheckBox` for selections confirmed on form submit.",
        "api": {
          "importPath": "from fluentkit import SwitchButton, IndicatorPosition",
          "signature": "SwitchButton(text=\"Off\", parent=None, indicatorPos=IndicatorPosition.LEFT)",
          "methods": "`setChecked(bool)`, `setOnText(str)`, `setOffText(str)`",
          "signals": "`checkedChanged(bool)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SwitchButton, IndicatorPosition\n\nsw = SwitchButton(indicatorPos=IndicatorPosition.RIGHT)\nsw.setOnText(\"Enabled\")\nsw.setOffText(\"Disabled\")\nsw.setChecked(True)"
      },
      {
        "id": "SubtitleCheckBox",
        "name": "SubtitleCheckBox",
        "origin": "custom",
        "summary": "A checkbox with a subtitle. Can be imported directly via `from fluentkit import SubtitleCheckBox` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import SubtitleCheckBox",
          "signature": "SubtitleCheckBox(parent=None)",
          "methods": "`setSubtitle`, `setCheckedColor`, `setSubtitleFont`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "SubtitleCheckBox example",
        "code": "from fluentkit import SubtitleCheckBox\n\nwidget = SubtitleCheckBox()",
        "images": [
          {
            "src": "assets/en/widgets/selection/SubtitleCheckBox.png",
            "alt": "SubtitleCheckBox screenshot",
            "caption": "SubtitleCheckBox"
          }
        ]
      },
      {
        "id": "SubtitleRadioButton",
        "name": "SubtitleRadioButton",
        "origin": "custom",
        "summary": "A radio button with a subtitle. Can be imported directly via `from fluentkit import SubtitleRadioButton` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import SubtitleRadioButton",
          "signature": "SubtitleRadioButton(parent=None)",
          "methods": "`setSubtitle`, `setIndicatorColor`, `setSubtitleFont`",
          "signals": "`clicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "SubtitleRadioButton example",
        "code": "from fluentkit import SubtitleRadioButton\n\nwidget = SubtitleRadioButton()",
        "images": [
          {
            "src": "assets/en/widgets/selection/SubtitleRadioButton.png",
            "alt": "SubtitleRadioButton screenshot",
            "caption": "SubtitleRadioButton"
          }
        ]
      }
    ]
  },
  {
    "id": "combos",
    "title": "Combo Boxes",
    "category": "Basic Input",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{combo_box, model_combo_box}",
    "origin": "official",
    "lead": "Provides the standard combo box, the editable combo box, and `ModelComboBox`, which binds directly to a Qt model.",
    "widgets": [
      {
        "id": "ComboBox",
        "name": "ComboBox",
        "origin": "official",
        "images": [
          {
            "src": "assets/en/combos-preview.png",
            "alt": "Side-by-side preview of three combo box variants",
            "caption": "Left: ComboBox / Center: EditableComboBox / Right: ModelComboBox"
          }
        ],
        "summary": "A rounded drop-down selection box supporting icon items and `userData` binding.",
        "api": {
          "importPath": "from fluentkit import ComboBox",
          "methods": "`addItem(text, icon=None, userData=None)`, `addItems(list)`, `setCurrentIndex(i)`, `currentData()`",
          "signals": "`currentIndexChanged(int)`, `currentTextChanged(str)`"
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
            "src": "assets/en/combos-preview.png",
            "alt": "EditableComboBox preview",
            "caption": "Shared combo box image: the middle one is EditableComboBox"
          }
        ],
        "summary": "Lets users type a custom value directly in the combo box or filter existing items.",
        "api": {
          "importPath": "from fluentkit import EditableComboBox"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import EditableComboBox\n\nedit_combo = EditableComboBox()\nedit_combo.addItems([\"PySide6\", \"Qt 6.12\"])\nedit_combo.setPlaceholderText(\"Select or type\")"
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
            "src": "assets/en/combos-preview.png",
            "alt": "ModelComboBox preview",
            "caption": "Shared combo box image: the right one is ModelComboBox"
          }
        ],
        "summary": "A combo box bound to a `QAbstractItemModel` (an editable variant, `EditableModelComboBox`, is also available), suited to dynamic model data sources.",
        "api": {
          "importPath": "from fluentkit import ModelComboBox, EditableModelComboBox",
          "methods": "`setModel(model)`, `setCurrentIndex(int)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import QStringListModel\nfrom fluentkit import ModelComboBox\n\nmodel = QStringListModel([\"COM1\", \"COM3\", \"COM7\"])\ncombo = ModelComboBox()\ncombo.setModel(model)"
      },
      {
        "id": "ComboBoxMenu",
        "name": "ComboBoxMenu",
        "origin": "official",
        "extraDep": "Submodule import",
        "keywords": "ComboMenu ComboBoxMenu drop-down menu",
        "summary": "The rounded drop-down menu class used by `ComboBox` / `EditableComboBox` / `ModelComboBox`; inherits `RoundMenu`.",
        "difference": "The original site's component list once wrote `ComboMenu` (an old name or typo); the actual class name in this repository is `ComboBoxMenu`, located in `fluentkit.components.widgets.combo_box`.",
        "api": {
          "importPath": "from fluentkit.components.widgets.combo_box import ComboBoxMenu",
          "signature": "ComboBoxMenu(parent=None)",
          "methods": "`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)` (all other methods inherited from `RoundMenu`)",
          "signals": "Inherits the signals of `RoundMenu` and `QMenu`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import QPoint\nfrom fluentkit import Action, FluentIcon\nfrom fluentkit.components.widgets.combo_box import ComboBoxMenu\n\n# parent must be a valid parent QWidget\nmenu = ComboBoxMenu(parent)\nmenu.addAction(Action(FluentIcon.ACCEPT, \"Light\"))\nmenu.addAction(Action(FluentIcon.CLOSE, \"Dark\"))\n# menu.exec(parent.mapToGlobal(QPoint(0, parent.height())))"
      },
      {
        "id": "FontComboBox",
        "name": "FontComboBox",
        "origin": "custom",
        "summary": "A font combo box. Can be imported directly via `from fluentkit import FontComboBox` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import FontComboBox",
          "signature": "FontComboBox(parent=None, *, populate=True)",
          "methods": "`setPreviewInButton`, `setCurrentFont`",
          "signals": "`currentFontChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FontComboBox example",
        "code": "from fluentkit import FontComboBox\n\nwidget = FontComboBox()",
        "images": [
          {
            "src": "assets/en/widgets/combos/FontComboBox.png",
            "alt": "FontComboBox screenshot",
            "caption": "FontComboBox"
          }
        ]
      },
      {
        "id": "MultiSelectionComboBox",
        "name": "MultiSelectionComboBox",
        "origin": "custom",
        "summary": "A multi-select combo box. Can be imported directly via `from fluentkit import MultiSelectionComboBox` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import MultiSelectionComboBox",
          "signature": "MultiSelectionComboBox(parent=None)",
          "methods": "`addItem`, `addItems`, `insertItem`, `removeItem`",
          "signals": "`selectedItemsChanged`, `selectionChanged`, `itemSelectionChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiSelectionComboBox example",
        "code": "from fluentkit import MultiSelectionComboBox\n\nwidget = MultiSelectionComboBox()\nwidget.addItems([\"Design\", \"Development\"])",
        "images": [
          {
            "src": "assets/en/widgets/combos/MultiSelectionComboBox.png",
            "alt": "MultiSelectionComboBox screenshot",
            "caption": "MultiSelectionComboBox"
          }
        ]
      },
      {
        "id": "TransparentComboBox",
        "name": "TransparentComboBox",
        "origin": "custom",
        "summary": "A transparent combo box. Can be imported directly via `from fluentkit import TransparentComboBox` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import TransparentComboBox",
          "signature": "TransparentComboBox(parent=None)",
          "methods": "`setEnabled`, `setVisible`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "TransparentComboBox example",
        "code": "from fluentkit import TransparentComboBox\n\nwidget = TransparentComboBox()",
        "images": [
          {
            "src": "assets/en/widgets/combos/TransparentComboBox.png",
            "alt": "TransparentComboBox screenshot",
            "caption": "TransparentComboBox"
          }
        ]
      },
      {
        "id": "TreeComboBox",
        "name": "TreeComboBox",
        "origin": "custom",
        "summary": "A tree combo box. Can be imported directly via `from fluentkit import TreeComboBox` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import TreeComboBox",
          "signature": "TreeComboBox(parent=None)",
          "methods": "`setShowFullPath`, `showFullPath`, `setLeafOnly`, `setCurrentItem`",
          "signals": "`currentItemChanged`, `currentTextChanged`, `currentPathChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "TreeComboBox example",
        "code": "from fluentkit import TreeComboBox\n\nwidget = TreeComboBox()",
        "images": [
          {
            "src": "assets/en/widgets/combos/TreeComboBox.png",
            "alt": "TreeComboBox screenshot",
            "caption": "TreeComboBox"
          }
        ]
      },
      {
        "id": "MultiSelectionTreeComboBox",
        "name": "MultiSelectionTreeComboBox",
        "origin": "custom",
        "summary": "A multi-select tree combo box. Can be imported directly via `from fluentkit import MultiSelectionTreeComboBox` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import MultiSelectionTreeComboBox",
          "signature": "MultiSelectionTreeComboBox(parent=None)",
          "methods": "`setCascadeCheck`, `setLeafOnlyResult`, `addTopLevelItem`, `addChildItem`",
          "signals": "`checkedItemsChanged`, `selectionChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiSelectionTreeComboBox example",
        "code": "from fluentkit import MultiSelectionTreeComboBox\n\nwidget = MultiSelectionTreeComboBox()",
        "images": [
          {
            "src": "assets/en/widgets/combos/MultiSelectionTreeComboBox.png",
            "alt": "MultiSelectionTreeComboBox screenshot",
            "caption": "MultiSelectionTreeComboBox"
          }
        ]
      }
    ]
  },
  {
    "id": "sliders",
    "title": "Sliders and Numeric Input",
    "category": "Basic Input",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{slider, spin_box}",
    "origin": "enhanced",
    "lead": "The official set provides `Slider` and the full `SpinBox` family; the extended edition adds `ClickableSlider` for click-to-seek and `ToolTipSlider` with a drag tooltip.",
    "widgets": [
      {
        "id": "Slider",
        "name": "Slider",
        "origin": "official",
        "images": [
          {
            "src": "assets/en/sliders-preview.png",
            "alt": "Slider / ClickableSlider / SpinBox preview",
            "caption": "Top row: Slider, ClickableSlider; bottom row: SpinBox, DoubleSpinBox, CompactSpinBox"
          }
        ],
        "summary": "A Fluent-style horizontal/vertical slider that supports customizing the progress color with `setThemeColor()` and provides a built-in `clicked(int)` signal.",
        "api": {
          "importPath": "from fluentkit import Slider",
          "signature": "Slider(orientation=Qt.Horizontal, parent=None)",
          "methods": "`setRange(min, max)`, `setValue(val)`, `setThemeColor(color)`",
          "signals": "`valueChanged(int)`, `clicked(int)`"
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
            "src": "assets/en/widgets/sliders/ClickableSlider.png",
            "alt": "ClickableSlider screenshot",
            "caption": "ClickableSlider"
          }
        ],
        "summary": "Inherits the native `QSlider`; clicking anywhere on the track jumps straight to that value and also emits `clicked(int)`.",
        "api": {
          "importPath": "from fluentkit import ClickableSlider",
          "signals": "`clicked(int)`, `valueChanged(int)`"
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
            "src": "assets/en/widgets/sliders/ToolTipSlider.png",
            "alt": "ToolTipSlider screenshot",
            "caption": "ToolTipSlider"
          }
        ],
        "summary": "Inherits the Fluent `Slider` and automatically shows a formatted value tooltip while pressed or dragged.",
        "api": {
          "importPath": "from fluentkit import ToolTipSlider",
          "signature": "ToolTipSlider(orientation=Qt.Horizontal, parent=None)",
          "methods": "`setToolTipFormat(fmt)` (for example `\"{value}%\"`), `setToolTipDelay(ms)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom fluentkit import ToolTipSlider\n\nslider = ToolTipSlider(Qt.Horizontal)\nslider.setRange(0, 100)\nslider.setToolTipFormat(\"{value}%\")\nslider.setToolTipDelay(80)"
      },
      {
        "id": "SpinBox",
        "name": "SpinBox / DoubleSpinBox / Compact Series",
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
            "src": "assets/en/sliders-preview.png",
            "alt": "SpinBox numeric spin box preview",
            "caption": "Shared image: the bottom row shows SpinBox / DoubleSpinBox / CompactSpinBox"
          }
        ],
        "summary": "Includes `SpinBox`, `DoubleSpinBox`, `DateEdit`, `TimeEdit`, `DateTimeEdit` and their compact variants `CompactSpinBox`, `CompactDoubleSpinBox`, `CompactDateEdit`, `CompactTimeEdit`, `CompactDateTimeEdit`.",
        "difference": "The compact variants narrow and stack the up/down arrows, suited to property tables and narrow toolbar columns.",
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
        "summary": "A hollow-ring slider handle style proxy inheriting `QProxyStyle`, usable for customizing the track and handle drawing of a native `QSlider` (`Slider` uses this style internally by default).",
        "api": {
          "importPath": "from fluentkit import HollowHandleStyle",
          "signature": "HollowHandleStyle(config: dict = None)",
          "methods": "`subControlRect(cc, opt, sc, widget)`, `drawComplexControl(cc, opt, painter, widget)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtGui import QColor\nfrom PySide6.QtWidgets import QSlider\nfrom fluentkit import HollowHandleStyle\n\nslider = QSlider(Qt.Horizontal)\nslider.setStyle(HollowHandleStyle({\n    \"groove.height\": 4,\n    \"handle.color\": QColor(\"#009faa\"),\n}))"
      },
      {
        "id": "RangeSlider",
        "name": "RangeSlider",
        "origin": "custom",
        "summary": "A range slider with two handles. Can be imported directly via `from fluentkit import RangeSlider` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import RangeSlider",
          "signature": "RangeSlider(parent=None)",
          "methods": "`setOrientation`, `setMinimum`, `setMaximum`, `setRange`",
          "signals": "`valueChanged`, `lowValueChanged`, `highValueChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "RangeSlider example",
        "code": "from fluentkit import RangeSlider\n\nwidget = RangeSlider()\nwidget.setValues(20, 80)",
        "images": [
          {
            "src": "assets/en/widgets/sliders/RangeSlider.png",
            "alt": "RangeSlider screenshot",
            "caption": "RangeSlider"
          }
        ]
      }
    ]
  },
  {
    "id": "text-inputs",
    "title": "Text and Label Input",
    "category": "Basic Input",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{line_edit, label_line_edit}",
    "origin": "enhanced",
    "lead": "Covers single-line input, search boxes, password boxes, multi-line editors (`TextEdit`, `PlainTextEdit`, `TextBrowser`), and the extended `LabelLineEdit`.",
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
            "src": "assets/en/official-inputs-text.png",
            "alt": "LineEdit / SearchLineEdit / PasswordLineEdit preview",
            "caption": "Left: LineEdit / Center: SearchLineEdit / Right: PasswordLineEdit"
          }
        ],
        "summary": "`LineEdit` has a bottom themed focus bar and a clear button; `SearchLineEdit` has a built-in search icon and `searchSignal(str)`; `PasswordLineEdit` has a built-in show/hide password toggle.",
        "api": {
          "importPath": "from fluentkit import LineEdit, SearchLineEdit, PasswordLineEdit",
          "signals": "`SearchLineEdit.searchSignal(str)`, `clearSignal()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import LineEdit, SearchLineEdit, PasswordLineEdit\n\nedit = LineEdit()\nedit.setClearButtonEnabled(True)\n\nsearch = SearchLineEdit()\nsearch.setPlaceholderText(\"Search widgets...\")\nsearch.searchSignal.connect(lambda q: print(\"search:\", q))\n\npwd = PasswordLineEdit()"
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
            "src": "assets/en/text-edit-preview.png",
            "alt": "TextEdit / PlainTextEdit / TextBrowser preview",
            "caption": "Left: TextEdit (rich text) / Center: PlainTextEdit (plain text) / Right: TextBrowser (read-only view)"
          }
        ],
        "summary": "Multi-line rich text, plain text, and read-only browser views with unified Fluent borders, focus highlighting, and smooth scrollbars.",
        "api": {
          "importPath": "from fluentkit import TextEdit, PlainTextEdit, TextBrowser"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import TextEdit, PlainTextEdit, TextBrowser\n\nte = TextEdit()\nte.setPlaceholderText(\"Supports rich text editing\")\npte = PlainTextEdit()\nbrowser = TextBrowser()"
      },
      {
        "id": "LabelLineEdit",
        "name": "LabelLineEdit",
        "origin": "enhanced",
        "images": [
          {
            "src": "assets/en/widgets/text-inputs/LabelLineEdit.png",
            "alt": "LabelLineEdit screenshot",
            "caption": "LabelLineEdit"
          }
        ],
        "summary": "An inline prefix/suffix label input added in the extended edition (inherits `LineEdit`), so no outer layout needs to be hand-written.",
        "api": {
          "importPath": "from fluentkit import LabelLineEdit",
          "signature": "LabelLineEdit(parent=None, prefix: str=None, suffix: str=None)",
          "methods": "`setLabel(...)`, `setPrefix(prefix)`, `setSuffix(suffix)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import LabelLineEdit\n\ndist = LabelLineEdit(prefix=\"Distance\", suffix=\"m\")\ndist.setText(\"2.40\")"
      },
      {
        "id": "CodeEdit",
        "name": "CodeEdit",
        "origin": "custom",
        "summary": "A code editor box. Can be imported directly via `from fluentkit import CodeEdit` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import CodeEdit",
          "signature": "CodeEdit(parent=None)",
          "methods": "`setLineNumbersVisible`, `setCurrentLineHighlighted`, `setTabSize`, `setUseSpaces`",
          "signals": "`lineCountChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "CodeEdit example",
        "code": "from fluentkit import CodeEdit\n\nwidget = CodeEdit()",
        "images": [
          {
            "src": "assets/en/widgets/text-inputs/CodeEdit.png",
            "alt": "CodeEdit screenshot",
            "caption": "CodeEdit"
          }
        ]
      },
      {
        "id": "PinBox",
        "name": "PinBox",
        "origin": "custom",
        "summary": "A PIN code input box. Can be imported directly via `from fluentkit import PinBox` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import PinBox",
          "signature": "PinBox(length=6, parent=None, *, numericOnly=True, masked=False, spacing=8)",
          "methods": "`setLength`, `setNumericOnly`, `setAllowedPattern`, `setMasked`",
          "signals": "`textChanged`, `pinCompleted`, `completed`"
        },
        "codeKind": "snippet",
        "codeTitle": "PinBox example",
        "code": "from fluentkit import PinBox\n\nwidget = PinBox()",
        "images": [
          {
            "src": "assets/en/widgets/text-inputs/PinBox.png",
            "alt": "PinBox screenshot",
            "caption": "PinBox"
          }
        ]
      },
      {
        "id": "TokenLineEdit",
        "name": "TokenLineEdit",
        "origin": "custom",
        "summary": "A token input box. Can be imported directly via `from fluentkit import TokenLineEdit` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import TokenLineEdit",
          "signature": "TokenLineEdit(parent=None, *, allowDuplicates=False, maxTokens=-1, delimiters=(',', ';'))",
          "methods": "`setTokens`, `addToken`, `removeToken`, `clearTokens`",
          "signals": "`tokensChanged`, `tokenAdded`, `tokenRemoved`"
        },
        "codeKind": "snippet",
        "codeTitle": "TokenLineEdit example",
        "code": "from fluentkit import TokenLineEdit\n\nwidget = TokenLineEdit()\nwidget.setTokens([\"Design\", \"Development\"])",
        "images": [
          {
            "src": "assets/en/widgets/text-inputs/TokenLineEdit.png",
            "alt": "TokenLineEdit screenshot",
            "caption": "TokenLineEdit"
          }
        ]
      },
      {
        "id": "OutlinedTextEdit",
        "name": "OutlinedTextEdit",
        "origin": "custom",
        "summary": "An outlined rich text edit box. Can be imported directly via `from fluentkit import OutlinedTextEdit` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import OutlinedTextEdit",
          "signature": "OutlinedTextEdit(parent=None)",
          "methods": "`setBorderRadius`, `setError`, `setCustomFocusedBorderColor`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "OutlinedTextEdit example",
        "code": "from fluentkit import OutlinedTextEdit\n\nwidget = OutlinedTextEdit()",
        "images": [
          {
            "src": "assets/en/widgets/text-inputs/OutlinedTextEdit.png",
            "alt": "OutlinedTextEdit screenshot",
            "caption": "OutlinedTextEdit"
          }
        ]
      },
      {
        "id": "OutlinedPlainTextEdit",
        "name": "OutlinedPlainTextEdit",
        "origin": "custom",
        "summary": "An outlined plain text edit box. Can be imported directly via `from fluentkit import OutlinedPlainTextEdit` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import OutlinedPlainTextEdit",
          "signature": "OutlinedPlainTextEdit(parent=None)",
          "methods": "`setBorderRadius`, `setError`, `setCustomFocusedBorderColor`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "OutlinedPlainTextEdit example",
        "code": "from fluentkit import OutlinedPlainTextEdit\n\nwidget = OutlinedPlainTextEdit()",
        "images": [
          {
            "src": "assets/en/widgets/text-inputs/OutlinedPlainTextEdit.png",
            "alt": "OutlinedPlainTextEdit screenshot",
            "caption": "OutlinedPlainTextEdit"
          }
        ]
      },
      {
        "id": "OutlinedTextBrowser",
        "name": "OutlinedTextBrowser",
        "origin": "custom",
        "summary": "An outlined rich text browser. Can be imported directly via `from fluentkit import OutlinedTextBrowser` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import OutlinedTextBrowser",
          "signature": "OutlinedTextBrowser(parent=None)",
          "methods": "`setBorderRadius`, `setError`, `setCustomFocusedBorderColor`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "OutlinedTextBrowser example",
        "code": "from fluentkit import OutlinedTextBrowser\n\nwidget = OutlinedTextBrowser()",
        "images": [
          {
            "src": "assets/en/widgets/text-inputs/OutlinedTextBrowser.png",
            "alt": "OutlinedTextBrowser screenshot",
            "caption": "OutlinedTextBrowser"
          }
        ]
      }
    ]
  },
  {
    "id": "labels-icons",
    "title": "Labels and Icons",
    "category": "Basic Input",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{label, icon_widget}",
    "origin": "official",
    "lead": "Provides typography labels following the Windows 11 type ramp, avatar and image labels, and theme-adaptive icon widgets. See the [Icon Guide](#/icon) for built-in and custom icons, and [AntDesignIcon and DrawIcon](#/extra-icons) for the extended icon library.",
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
            "src": "assets/en/official-labels-icons.png",
            "alt": "Preview of typography labels and three icon sets",
            "caption": "Top row shows the label type ramp; bottom row compares FluentIcon / AntDesignIcon / DrawIcon"
          }
        ],
        "summary": "Full type ramp: `DisplayLabel`, `LargeTitleLabel`, `TitleLabel`, `SubtitleLabel`, `StrongBodyLabel`, `BodyLabel`, `CaptionLabel` and `HyperlinkLabel` (base class `FluentLabelBase`).",
        "api": {
          "importPath": "from fluentkit import DisplayLabel, LargeTitleLabel, TitleLabel, SubtitleLabel, StrongBodyLabel, BodyLabel, CaptionLabel, HyperlinkLabel"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel\n\ntitle = TitleLabel(\"System Settings\")\nsub = SubtitleLabel(\"Appearance\")\nbody = BodyLabel(\"All changes take effect after saving\")\ncap = CaptionLabel(\"1.11.3.post6\")"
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
            "src": "assets/en/avatar-image-preview.png",
            "alt": "Real preview of AvatarWidget and ImageLabel",
            "caption": "Left: text and gradient AvatarWidget; right: rounded ImageLabel"
          },
          {
            "src": "assets/en/official-labels-icons.png",
            "alt": "Preview of IconWidget rendering three icon sets",
            "caption": "The bottom row is all rendered by IconWidget"
          }
        ],
        "summary": "`IconWidget` renders `FluentIcon`, `AntDesignIcon`, or `DrawIcon` automatically; `AvatarWidget` shows a circular avatar; `ImageLabel` supports rounded-corner image scaling.",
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
        "summary": "A high-DPI bitmap display label (`QLabel` subclass) for crisp `QPixmap` rendering in fixed or adaptive areas.",
        "api": {
          "importPath": "from fluentkit import PixmapLabel",
          "signature": "PixmapLabel(parent=None)",
          "methods": "`setPixmap(pixmap)`, `pixmap()`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtGui import QPixmap\nfrom fluentkit import PixmapLabel\n\nlabel = PixmapLabel()\nlabel.setPixmap(QPixmap(\"preview.png\"))"
      }
    ]
  },
  {
    "id": "cards-layout",
    "title": "Cards and Layouts",
    "category": "Layouts and Cards",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.card_widget / components.layout",
    "origin": "official",
    "lead": "Covers the three card layers, grouped cards, flow/adaptive layouts, and separators.",
    "widgetGroups": [
      {
        "title": "Core cards and layouts",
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
                "src": "assets/en/official-cards.png",
                "alt": "Preview of three card widgets",
                "caption": "Left: CardWidget / Center: ElevatedCardWidget / Right: HeaderCardWidget"
              }
            ],
            "summary": "`CardWidget` is a basic rounded surface; `ElevatedCardWidget` lifts slightly with a shadow on hover; `HeaderCardWidget` has its own title bar and separator line. The family also includes `SimpleCardWidget`, `CardGroupWidget`, and `GroupHeaderCardWidget`.",
            "api": {
              "importPath": "from fluentkit import CardWidget, ElevatedCardWidget, SimpleCardWidget, HeaderCardWidget, CardGroupWidget, GroupHeaderCardWidget",
              "methods": "`HeaderCardWidget.setTitle(title)`, `card.viewLayout.addWidget(w)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import HeaderCardWidget, BodyLabel\n\ncard = HeaderCardWidget()\ncard.setTitle(\"Running status\")\ncard.viewLayout.addWidget(BodyLabel(\"Service is healthy\"))"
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
                "src": "assets/en/flow-layout-preview.png",
                "alt": "Preview of FlowLayout wrapping and HorizontalSeparator",
                "caption": "Multi-row wrapping layout with FlowLayout and a HorizontalSeparator line"
              }
            ],
            "summary": "`FlowLayout` wraps items automatically; `AdaptiveFlowLayout` stretches row items to fill the container width; `ExpandLayout` grows and shrinks with expandable setting cards; `HorizontalSeparator` / `VerticalSeparator` provide thin separators.",
            "api": {
              "importPath": "from fluentkit import FlowLayout, AdaptiveFlowLayout, ExpandLayout, HorizontalSeparator, VerticalSeparator"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import AdaptiveFlowLayout, PushButton\n\nflow = AdaptiveFlowLayout()\nflow.setHorizontalSpacing(12)\nflow.setVerticalSpacing(12)\nfor i in range(6):\n    flow.addWidget(PushButton(f\"Item {i + 1}\"))"
          }
        ]
      },
      {
        "title": "Subclasses and base class reference",
        "widgets": [
          {
            "id": "CardSeparator",
            "name": "CardSeparator",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "A 1px thin separator used between group rows inside `GroupHeaderCardWidget`; adapts automatically to light and dark themes.",
            "api": {
              "importPath": "from fluentkit.components.widgets.card_widget import CardSeparator",
              "signature": "CardSeparator(parent=None)"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.widgets.card_widget import CardSeparator\n\n# parent is the card container QWidget\nsep = CardSeparator(parent)"
          },
          {
            "id": "VBoxLayout",
            "name": "VBoxLayout",
            "origin": "official",
            "summary": "A vertical layout helper inheriting `QVBoxLayout`, offering convenient methods to add widgets in bulk and safely remove/delete child widgets; top-aligned by default.",
            "api": {
              "importPath": "from fluentkit import VBoxLayout",
              "signature": "VBoxLayout(parent)",
              "methods": "`addWidget(widget, stretch=0, alignment=Qt.AlignTop)`, `addWidgets(widgets, stretch=0, alignment=Qt.AlignTop)`, `removeWidget(widget)`, `deleteWidget(widget)`, `removeAllWidget()`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtWidgets import QWidget\nfrom fluentkit import VBoxLayout, BodyLabel\n\nbox = QWidget()\nlayout = VBoxLayout(box)\nlayout.addWidgets([BodyLabel(\"First row\"), BodyLabel(\"Second row\")])"
          }
        ]
      },
      {
        "title": "Extended widgets (PRO parity)",
        "widgets": [
          {
            "id": "WaterfallLayout",
            "name": "WaterfallLayout",
            "origin": "custom",
            "summary": "A waterfall (masonry) layout. Can be imported directly via `from fluentkit import WaterfallLayout` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import WaterfallLayout",
              "signature": "WaterfallLayout(parent=None, *, column_width=200, column_count=0, horizontal_spacing=12, vertical_spacing=12, need_ani=False, is_tight=True)",
              "methods": "`setColumnWidth`, `setColumnCount`, `setMinColumnCount`, `setMaxColumnCount`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "WaterfallLayout example",
            "code": "from fluentkit import WaterfallLayout\n\nwidget = WaterfallLayout()",
            "images": [
              {
                "src": "assets/en/widgets/cards-layout/WaterfallLayout.png",
                "alt": "WaterfallLayout screenshot",
                "caption": "WaterfallLayout"
              }
            ]
          },
          {
            "id": "AccentCardWidget",
            "name": "AccentCardWidget",
            "origin": "custom",
            "summary": "A gradient-background card widget. Can be imported directly via `from fluentkit import AccentCardWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import AccentCardWidget",
              "signature": "AccentCardWidget(parent=None, startColor=None, endColor=None, angle=135.0)",
              "methods": "`setGradientColors`, `setAccentColor`, `clearCustomGradient`, `setGradientAngle`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "AccentCardWidget example",
            "code": "from fluentkit import AccentCardWidget\n\nwidget = AccentCardWidget()",
            "images": [
              {
                "src": "assets/en/widgets/cards-layout/AccentCardWidget.png",
                "alt": "AccentCardWidget screenshot",
                "caption": "AccentCardWidget"
              }
            ]
          },
          {
            "id": "DashboardCardWidget",
            "name": "DashboardCardWidget",
            "origin": "custom",
            "summary": "A dashboard card. Can be imported directly via `from fluentkit import DashboardCardWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import DashboardCardWidget",
              "signature": "DashboardCardWidget(title='', value='', subtitle='', icon=None, parent=None)",
              "methods": "`setTitle`, `setValue`, `setSubtitle`, `setTrend`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "DashboardCardWidget example",
            "code": "from fluentkit import DashboardCardWidget\n\nwidget = DashboardCardWidget(\"Projects\", \"12\")",
            "images": [
              {
                "src": "assets/en/widgets/cards-layout/DashboardCardWidget.png",
                "alt": "DashboardCardWidget screenshot",
                "caption": "DashboardCardWidget"
              }
            ]
          },
          {
            "id": "ContentDashboardCardWidget",
            "name": "ContentDashboardCardWidget",
            "origin": "custom",
            "summary": "A dashboard card with a content area. Can be imported directly via `from fluentkit import ContentDashboardCardWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ContentDashboardCardWidget",
              "signature": "ContentDashboardCardWidget(title='', value='', subtitle='', icon=None, footerText='', parent=None)",
              "methods": "`addContentWidget`, `setContentWidget`, `setFooterText`, `addFooterWidget`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ContentDashboardCardWidget example",
            "code": "from fluentkit import ContentDashboardCardWidget\n\nwidget = ContentDashboardCardWidget(\"Projects\", \"12\")",
            "images": [
              {
                "src": "assets/en/widgets/cards-layout/ContentDashboardCardWidget.png",
                "alt": "ContentDashboardCardWidget screenshot",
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
    "title": "Fluent Windows",
    "category": "Windows and Navigation",
    "topGroup": "official",
    "module": "fluentkit.window.{fluent_window, splash_screen}",
    "origin": "official",
    "lead": "Provides WinUI 3-style main windows with side navigation and a splash screen. For the extended horizontal top navigation, see \"Top Navigation\"; for the four-way drawer, see \"Drawer Window\".",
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
            "src": "assets/en/acrylic-nav.png",
            "alt": "Live capture of a window with acrylic side navigation",
            "caption": "Acrylic effect reference for the side-navigation FluentWindow (not the horizontal top navigation)"
          }
        ],
        "summary": "`FluentWindow` is the standard main window with an expandable sidebar; `MSFluentWindow` uses a Store-style compact persistent navigation bar; `SplitFluentWindow` is a split main window (both sidebar and menu sit below the full title bar). The extended edition adds `showReturnButton=True` and `setMenuBar()`, plus an optional adaptive sidebar navigation.",
        "api": {
          "importPath": "from fluentkit import FluentWindow, MSFluentWindow, SplitFluentWindow, FluentIcon, NavigationItemPosition",
          "signature": "FluentWindow(parent=None, showReturnButton=True, autoResizeNavigation=False, autoExpandWidth=False, autoDetectContentMinimumWidth=False)",
          "methods": "`addSubInterface(widget, icon, text, position=...)`, `removeInterface(widget)`, `switchTo(widget)`, `setMenuBar(menuBar)`; adaptive navigation: `navigationInterface.setAutoExpandWidthEnabled(bool)`, `setAutoResizeEnabled(bool)`, `setAutoDetectContentMinimumWidthEnabled(bool)`, `getAutoResizeRange()`, `effectiveExpandWidth()`"
        },
        "codeKind": "standalone",
        "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom fluentkit import FluentWindow, FluentIcon, NavigationItemPosition\n\nclass MainWin(FluentWindow):\n    def __init__(self):\n        super().__init__(showReturnButton=True)\n        self.resize(900, 600)\n        home_page = QWidget(self)\n        home_page.setObjectName(\"homePage\")\n        settings_page = QWidget(self)\n        settings_page.setObjectName(\"settingsPage\")\n        self.addSubInterface(home_page, FluentIcon.HOME, \"Home\")\n        self.addSubInterface(\n            settings_page, FluentIcon.SETTING, \"Settings\",\n            position=NavigationItemPosition.BOTTOM\n        )\n\nif __name__ == \"__main__\":\n    app = QApplication(sys.argv)\n    win = MainWin()\n    win.show()\n    sys.exit(app.exec())"
      },
      {
        "id": "SplashScreen",
        "name": "SplashScreen",
        "origin": "official",
        "images": [
          {
            "src": "assets/en/splash-screen-preview.png",
            "alt": "Real render preview of the SplashScreen startup page",
            "caption": "SplashScreen as the host window's startup transition page"
          }
        ],
        "summary": "A cold-start transition page that fades out when initialization finishes by calling `finish()`. For a QML-animated splash screen, see `HybridSplashScreen`.",
        "api": {
          "importPath": "from fluentkit import SplashScreen, FluentIcon",
          "signature": "SplashScreen(icon, parent=None, enableShadow=True)",
          "methods": "`setIconSize(QSize)`, `finish()`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtCore import QSize\nfrom fluentkit import SplashScreen, FluentIcon\n\n# window is an already created FluentWindow instance\nsplash = SplashScreen(FluentIcon.APPLICATION, window)\nsplash.setIconSize(QSize(96, 96))\nsplash.finish()"
      },
      {
        "id": "FluentWidget",
        "name": "FluentWidget",
        "origin": "official",
        "summary": "A frameless Fluent window base class without a built-in navigation bar (inherits `BackgroundAnimationWidget` and `FramelessWindow`), supporting Mica/Acrylic background materials, rounded-corner preference, and custom title bar colors. Suitable for login pages, wizards, standalone tool windows, or main windows with a custom layout.",
        "api": {
          "importPath": "from fluentkit import FluentWidget",
          "signature": "FluentWidget(parent=None)",
          "methods": "`setMaterialMode(mode)`, `setMicaEffectEnabled(isEnabled, isAlt=False)`, `setAcrylicEffectEnabled(isEnabled)`, `setCustomBackgroundColor(light, dark)`, `setTitleBar(titleBar)`, `setWindowEffect(effect)`, `setWindowTitleBarColor(color)`, `setRoundedCornersEnabled(isEnabled=True)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtWidgets import QVBoxLayout\nfrom fluentkit import FluentWidget, TitleLabel\n\nclass ToolWindow(FluentWidget):\n    def __init__(self):\n        super().__init__()\n        self.setWindowTitle(\"Standalone tool window\")\n        self.resize(640, 420)\n        layout = QVBoxLayout(self)\n        layout.setContentsMargins(24, 56, 24, 24)\n        layout.addWidget(TitleLabel(\"FluentWidget without navigation bar\", self))"
      },
      {
        "id": "FluentTitleBar",
        "name": "FluentTitleBar",
        "origin": "official",
        "summary": "The standard Fluent title bar used by `FluentWindow` by default (inherits `TitleBar`), containing the app icon and title text, with optional return button and embedded `MenuBar` support added in the extended edition.",
        "api": {
          "importPath": "from fluentkit import FluentTitleBar",
          "signature": "FluentTitleBar(parent)",
          "methods": "`setTitle(title)`, `setIcon(icon)`, `setMenuBar(menuBar)`, `setReturnButtonVisible(isVisible)`, `menuBar()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentWidget, FluentTitleBar\n\nwin = FluentWidget()\nbar = FluentTitleBar(win)\nbar.setTitle(\"Custom title bar example\")\nwin.setTitleBar(bar)"
      },
      {
        "id": "MSFluentTitleBar",
        "name": "MSFluentTitleBar",
        "origin": "official",
        "summary": "A Microsoft Store-style title bar inheriting `FluentTitleBar`; works with the `MSFluentWindow` layout to adjust icon and title spacing.",
        "api": {
          "importPath": "from fluentkit import MSFluentTitleBar",
          "signature": "MSFluentTitleBar(parent)",
          "methods": "Inherits `FluentTitleBar` (`setTitle`, `setIcon`, `setMenuBar`, `setReturnButtonVisible`)"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import MSFluentWindow, MSFluentTitleBar\n\nwin = MSFluentWindow()\nwin.setTitleBar(MSFluentTitleBar(win))\nwin.setWindowTitle(\"Store-style window\")"
      },
      {
        "id": "SplitTitleBar",
        "name": "SplitTitleBar",
        "origin": "official",
        "summary": "A split-style title bar used with `SplitFluentWindow` (inherits `TitleBar`), leaving room for the navigation bar on the left that extends to the top.",
        "api": {
          "importPath": "from fluentkit import SplitTitleBar",
          "signature": "SplitTitleBar(parent)",
          "methods": "`setTitle(title)`, `setIcon(icon)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SplitFluentWindow, SplitTitleBar\n\nwin = SplitFluentWindow()\nwin.setTitleBar(SplitTitleBar(win))\nwin.setWindowTitle(\"Split title bar window\")"
      },
      {
        "id": "FilledFluentWindow",
        "name": "FilledFluentWindow",
        "origin": "custom",
        "summary": "A filled Fluent window. Can be imported directly via `from fluentkit import FilledFluentWindow` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import FilledFluentWindow",
          "signature": "FilledFluentWindow(parent=None, showReturnButton=True)",
          "methods": "`addSubInterface`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FilledFluentWindow example",
        "code": "from fluentkit import FilledFluentWindow\n\nwidget = FilledFluentWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/windows/FilledFluentWindow.png",
            "alt": "FilledFluentWindow screenshot",
            "caption": "FilledFluentWindow"
          }
        ]
      },
      {
        "id": "FilledMSFluentWindow",
        "name": "FilledMSFluentWindow",
        "origin": "custom",
        "summary": "A filled Microsoft Store-style Fluent window. Can be imported directly via `from fluentkit import FilledMSFluentWindow` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import FilledMSFluentWindow",
          "signature": "FilledMSFluentWindow(parent=None)",
          "methods": "`addSubInterface`, `switchTo`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FilledMSFluentWindow example",
        "code": "from fluentkit import FilledMSFluentWindow\n\nwidget = FilledMSFluentWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/windows/FilledMSFluentWindow.png",
            "alt": "FilledMSFluentWindow screenshot",
            "caption": "FilledMSFluentWindow"
          }
        ]
      },
      {
        "id": "FilledSplitFluentWindow",
        "name": "FilledSplitFluentWindow",
        "origin": "custom",
        "summary": "A filled split Fluent window. Can be imported directly via `from fluentkit import FilledSplitFluentWindow` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import FilledSplitFluentWindow",
          "signature": "FilledSplitFluentWindow(parent=None)",
          "methods": "`addSubInterface`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FilledSplitFluentWindow example",
        "code": "from fluentkit import FilledSplitFluentWindow\n\nwidget = FilledSplitFluentWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/windows/FilledSplitFluentWindow.png",
            "alt": "FilledSplitFluentWindow screenshot",
            "caption": "FilledSplitFluentWindow"
          }
        ]
      },
      {
        "id": "FluentMainWindow",
        "name": "FluentMainWindow",
        "origin": "custom",
        "summary": "A Fluent main window. Can be imported directly via `from fluentkit import FluentMainWindow` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import FluentMainWindow",
          "signature": "FluentMainWindow(parent=None)",
          "methods": "`setMenuBar`, `addMenu`, `setMenuBarVisible`, `addToolBar`",
          "signals": "`statusMessageChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FluentMainWindow example",
        "code": "from fluentkit import FluentMainWindow\n\nwidget = FluentMainWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/windows/FluentMainWindow.png",
            "alt": "FluentMainWindow screenshot",
            "caption": "FluentMainWindow"
          }
        ]
      },
      {
        "id": "GuideWindow",
        "name": "GuideWindow",
        "origin": "custom",
        "summary": "A step-by-step guide window. Can be imported directly via `from fluentkit import GuideWindow` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import GuideWindow",
          "signature": "GuideWindow(parent=None, showReturnButton=False, *, prevText='上一步', nextText='下一步', finishText='完成')",
          "methods": "`addStep`, `addSubInterface`, `removeInterface`, `setCurrentIndex`",
          "signals": "`stepChanged`, `finished`"
        },
        "codeKind": "snippet",
        "codeTitle": "GuideWindow example",
        "code": "from fluentkit import GuideWindow\n\nwidget = GuideWindow()\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/windows/GuideWindow.png",
            "alt": "GuideWindow screenshot",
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
        "summary": "The title bar `FluentWidgetTitleBar` paired with the standalone frameless `FluentWidget` window, the title bar icon button `FluentTitleBarButton` (new in v1.11.0), and the background theme color table `FluentBackgroundTheme`.",
        "api": {
          "importPath": "from fluentkit import FluentWidgetTitleBar, FluentTitleBarButton, FluentBackgroundTheme",
          "signature": "FluentWidgetTitleBar(parent) / FluentTitleBarButton(icon, parent=None)",
          "methods": "`FluentTitleBarButton.setIcon(icon)`, `icon()`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentIcon, FluentTitleBarButton, FluentBackgroundTheme\n\nbtn = FluentTitleBarButton(FluentIcon.SETTING)\nprint(FluentBackgroundTheme.DEFAULT_BLUE)"
      }
    ]
  },
  {
    "id": "navigation-widgets",
    "title": "Navigation Widgets",
    "category": "Windows and Navigation",
    "topGroup": "official",
    "module": "fluentkit.components.navigation",
    "origin": "official",
    "lead": "Covers the core side navigation pieces (`NavigationInterface`, `NavigationBar`, `NavigationPanel`), avatar and tree navigation items, in-page `Pivot`, `SegmentedWidget`, and `BreadcrumbBar`, with a subclass and base class reference at the end.",
    "widgetGroups": [
      {
        "title": "Core navigation widgets",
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
                "src": "assets/en/windows-nav-preview.png",
                "alt": "Real preview of NavigationBar and NavigationInterface",
                "caption": "Left: compact NavigationBar / right: expanded NavigationInterface (with NavigationPanel)"
              }
            ],
            "summary": "`NavigationInterface` and `NavigationPanel` are the expandable sidebar navigation components used inside `FluentWindow`; `NavigationBar` is the Store-style compact vertical icon navigation bar.",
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
            "summary": "A sidebar navigation avatar widget (inherits `NavigationWidget`), often placed at the bottom of the navigation bar to show the current user's avatar and name, and to open the account menu or profile page on click.",
            "api": {
              "importPath": "from fluentkit import NavigationAvatarWidget, NavigationItemPosition",
              "signature": "NavigationAvatarWidget(name: str, avatar: str | QPixmap | QImage = None, parent=None)",
              "methods": "`setName(name)`, `setAvatar(avatar)`",
              "signals": "Inherits `NavigationWidget.clicked(bool)`, `selectedChanged(bool)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationInterface, NavigationAvatarWidget, NavigationItemPosition\n\nnav = NavigationInterface()\nnav.addWidget(\n    routeKey=\"avatar\",\n    widget=NavigationAvatarWidget(\"Liber\", \":/icon/images/logo.png\"),\n    onClick=lambda: print(\"open profile\"),\n    position=NavigationItemPosition.BOTTOM,\n)"
          },
          {
            "id": "NavigationTreeWidget",
            "name": "NavigationTreeWidget",
            "origin": "official",
            "summary": "A sidebar navigation tree node supporting multi-level collapse/expand (inherits `NavigationTreeWidgetBase`); can nest child nodes and remember expand state.",
            "api": {
              "importPath": "from fluentkit import NavigationTreeWidget, FluentIcon",
              "signature": "NavigationTreeWidget(icon, text: str, isSelectable: bool, parent=None)",
              "methods": "`addChild(child)`, `insertChild(index, child)`, `removeChild(child)`, `childItems()`, `setExpanded(isExpanded, ani=False)`, `isRoot()`, `isLeaf()`, `setRememberExpandState(remember)`",
              "signals": "`expanded()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationTreeWidget, FluentIcon\n\nroot = NavigationTreeWidget(FluentIcon.FOLDER, \"Component library\", isSelectable=False)\nchild = NavigationTreeWidget(FluentIcon.DOCUMENT, \"Button docs\", isSelectable=True)\nroot.addChild(child)\nroot.setExpanded(True)"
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
                "src": "assets/en/official-navigation.png",
                "alt": "Preview of Pivot and SegmentedWidget",
                "caption": "Top: Pivot underline navigation / middle: SegmentedWidget segmented control (bottom row: TabBar / PipsPager)"
              }
            ],
            "summary": "`Pivot` is a lightweight underline-style navigation; `SegmentedWidget` is a segmented selector with a sliding pill (icon variants `SegmentedToolWidget` and `SegmentedToggleToolWidget` are also available).",
            "api": {
              "importPath": "from fluentkit import Pivot, SegmentedWidget, SegmentedToolWidget, SegmentedToggleToolWidget",
              "methods": "`addItem(routeKey, text, onClick=None, icon=None)`, `setCurrentItem(routeKey)`",
              "signals": "`currentItemChanged(str)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import Pivot, SegmentedWidget\n\npivot = Pivot()\npivot.addItem(\"overview\", \"Overview\")\npivot.addItem(\"api\", \"API\")\npivot.setCurrentItem(\"overview\")\n\nseg = SegmentedWidget()\nseg.addItem(\"day\", \"By day\")\nseg.addItem(\"week\", \"By week\")\nseg.setCurrentItem(\"week\")"
          },
          {
            "id": "BreadcrumbBar",
            "name": "BreadcrumbBar",
            "origin": "official",
            "images": [
              {
                "src": "assets/en/breadcrumb-preview.png",
                "alt": "Live BreadcrumbBar breadcrumb preview",
                "caption": "BreadcrumbBar: Workspace > Docs > Widgets > BreadcrumbBar"
              }
            ],
            "summary": "A hierarchical-path breadcrumb that automatically collapses leading nodes when space is insufficient.",
            "api": {
              "importPath": "from fluentkit import BreadcrumbBar",
              "methods": "`addItem(routeKey, text)`, `setCurrentItem(routeKey)`, `clear()`",
              "signals": "`currentItemChanged(str)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import BreadcrumbBar\n\nbc = BreadcrumbBar()\nbc.addItem(\"root\", \"Workspace\")\nbc.addItem(\"docs\", \"Docs\")\nbc.currentItemChanged.connect(lambda key: print(\"jump:\", key))"
          }
        ]
      },
      {
        "title": "Subclasses and base class reference",
        "widgets": [
          {
            "id": "NavigationWidget",
            "name": "NavigationWidget",
            "origin": "official",
            "summary": "The abstract base class for all sidebar navigation items (inherits `QWidget`), defining the protocol for compacted state, selected state, text color, and indicator bar color. Inherit from it to build custom navigation items.",
            "api": {
              "importPath": "from fluentkit import NavigationWidget",
              "signature": "NavigationWidget(isSelectable: bool, parent=None)",
              "methods": "`click()`, `setCompacted(isCompacted)`, `setSelected(isSelected)`, `setTextColor(light, dark)`, `setLightTextColor(color)`, `setDarkTextColor(color)`, `setIndicatorColor(light, dark)`, `indicatorRect()`",
              "signals": "`clicked(bool)`, `selectedChanged(bool)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationWidget\n\nclass CustomNavItem(NavigationWidget):\n    def __init__(self, parent=None):\n        super().__init__(isSelectable=True, parent=parent)\n        self.setFixedHeight(40)"
          },
          {
            "id": "NavigationPushButton",
            "name": "NavigationPushButton",
            "origin": "official",
            "summary": "The standard sidebar navigation button (inherits `NavigationWidget`), used by `NavigationInterface` / `NavigationPanel` to show an icon and text.",
            "api": {
              "importPath": "from fluentkit import NavigationPushButton, FluentIcon",
              "signature": "NavigationPushButton(icon, text: str, isSelectable: bool, parent=None)",
              "methods": "`text()`, `setText(text)`, `icon()`, `setIcon(icon)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationPushButton, FluentIcon\n\nitem = NavigationPushButton(FluentIcon.HOME, \"Home\", isSelectable=True)"
          },
          {
            "id": "NavigationToolButton",
            "name": "NavigationToolButton",
            "origin": "official",
            "summary": "A compact icon tool button for the sidebar navigation bar (inherits `NavigationPushButton`), used for icon-only actions such as top menu buttons and back buttons.",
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
            "summary": "The vertical icon+text navigation button used internally by `NavigationBar` (inherits `NavigationPushButton`); supports specifying a selected-state icon and color independently.",
            "api": {
              "importPath": "from fluentkit import NavigationBarPushButton, FluentIcon",
              "signature": "NavigationBarPushButton(icon, text: str, isSelectable: bool, selectedIcon=None, parent=None)",
              "methods": "`selectedIcon()`, `setSelectedIcon(icon)`, `setSelectedColor(light, dark)`, `setSelectedTextVisible(isVisible)`, `indicatorRect()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationBarPushButton, FluentIcon\n\nbtn = NavigationBarPushButton(FluentIcon.HOME, \"Home\", isSelectable=True, selectedIcon=FluentIcon.HOME_FILL)"
          },
          {
            "id": "NavigationSeparator",
            "name": "NavigationSeparator",
            "origin": "official",
            "summary": "A horizontal separator line for the sidebar navigation bar (inherits `NavigationWidget`), used to separate navigation groups.",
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
            "extraDep": "Submodule import",
            "summary": "The common base class for breadcrumb buttons and ellipsis buttons (inherits `QWidget`); only exposes the `clicked` signal.",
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
            "summary": "A single path node of `BreadcrumbBar` (inherits `BreadcrumbWidget`), managing `routeKey`, text, root status, and selected state.",
            "api": {
              "importPath": "from fluentkit import BreadcrumbItem",
              "signature": "BreadcrumbItem(routeKey: str, text: str, index: int, parent=None)",
              "methods": "`setText(text)`, `isRoot()`, `setSelected(isSelected)`, `setFont(font)`, `setSpacing(spacing)`",
              "signals": "Inherits `BreadcrumbWidget.clicked()`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import BreadcrumbItem\n\nitem = BreadcrumbItem(\"docs\", \"Docs\", index=0)"
          },
          {
            "id": "PivotItem",
            "name": "PivotItem",
            "origin": "official",
            "summary": "A single item tab button in the `Pivot` navigation bar (inherits `PushButton`), supporting `isSelected` state changes and the `itemClicked` signal.",
            "api": {
              "importPath": "from fluentkit import PivotItem",
              "signature": "PivotItem(parent=None)",
              "methods": "`setSelected(isSelected)`",
              "signals": "`itemClicked(PivotItem)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PivotItem\n\nitem = PivotItem()\nitem.setText(\"Overview\")\nitem.setSelected(True)"
          },
          {
            "id": "SegmentedItem",
            "name": "SegmentedItem",
            "origin": "official",
            "summary": "A pill segmented item of `SegmentedWidget` (inherits `PivotItem`), reusing `setSelected()` and the `itemClicked` signal with segmented styling.",
            "api": {
              "importPath": "from fluentkit import SegmentedItem",
              "signature": "SegmentedItem(parent=None)",
              "methods": "Inherits `PivotItem.setSelected(isSelected)`",
              "signals": "Inherits `PivotItem.itemClicked(PivotItem)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import SegmentedItem\n\nitem = SegmentedItem()\nitem.setText(\"By day\")"
          },
          {
            "id": "NavigationItemHeader",
            "name": "NavigationItemHeader / NavigationUserCard / NavigationDisplayMode",
            "aliases": [
              "NavigationUserCard",
              "NavigationDisplayMode"
            ],
            "origin": "official",
            "summary": "The sidebar navigation group title `NavigationItemHeader`, the bottom user card `NavigationUserCard` (new in v1.10.0), and the navigation display mode enum `NavigationDisplayMode` (`MINIMAL` / `COMPACT` / `EXPAND` / `MENU` / `AUTO`).",
            "api": {
              "importPath": "from fluentkit import NavigationItemHeader, NavigationUserCard, NavigationDisplayMode",
              "signature": "NavigationItemHeader(text, parent=None) / NavigationUserCard(parent=None)",
              "methods": "`NavigationItemHeader.setText(text)`, `setCompacted(bool)`; `NavigationUserCard.setTitle(text)`, `setSubtitle(text)`, `setAvatarIcon(icon)`, `setAvatarBackgroundColor(color)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import NavigationItemHeader, NavigationUserCard, NavigationDisplayMode, FluentIcon\n\nheader = NavigationItemHeader(\"Workspace\")\ncard = NavigationUserCard()\ncard.setTitle(\"liber\")\ncard.setSubtitle(\"PySide6\")\ncard.setAvatarIcon(FluentIcon.ROBOT)"
          },
          {
            "id": "SegmentedToolItem",
            "name": "SegmentedToolItem / SegmentedToggleToolItem",
            "aliases": [
              "SegmentedToggleToolItem"
            ],
            "origin": "official",
            "summary": "The internal button item implementation of `SegmentedToolWidget` and `SegmentedToggleToolWidget`, supporting selected-state changes and icon display.",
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
        "title": "Extended widgets (PRO parity)",
        "widgets": [
          {
            "id": "FilledNavigationBar",
            "name": "FilledNavigationBar",
            "origin": "custom",
            "summary": "A filled navigation bar. Can be imported directly via `from fluentkit import FilledNavigationBar` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import FilledNavigationBar",
              "signature": "FilledNavigationBar(parent=None)",
              "methods": "`removeWidget`, `insertItem`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "FilledNavigationBar example",
            "code": "from fluentkit import FilledNavigationBar\n\nwidget = FilledNavigationBar()",
            "images": [
              {
                "src": "assets/en/widgets/navigation-widgets/FilledNavigationBar.png",
                "alt": "FilledNavigationBar screenshot",
                "caption": "FilledNavigationBar"
              }
            ]
          },
          {
            "id": "FilledMSNavigationBar",
            "name": "FilledMSNavigationBar",
            "origin": "custom",
            "summary": "A filled Microsoft Store-style navigation bar. Can be imported directly via `from fluentkit import FilledMSNavigationBar` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import FilledMSNavigationBar",
              "signature": "FilledMSNavigationBar(parent=None)",
              "methods": "`removeWidget`, `insertItem`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "FilledMSNavigationBar example",
            "code": "from fluentkit import FilledMSNavigationBar\n\nwidget = FilledMSNavigationBar()",
            "images": [
              {
                "src": "assets/en/widgets/navigation-widgets/FilledMSNavigationBar.png",
                "alt": "FilledMSNavigationBar screenshot",
                "caption": "FilledMSNavigationBar"
              }
            ]
          },
          {
            "id": "ExclusiveLiteFilter",
            "name": "ExclusiveLiteFilter",
            "origin": "custom",
            "summary": "An exclusive filter. Can be imported directly via `from fluentkit import ExclusiveLiteFilter` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ExclusiveLiteFilter",
              "signature": "ExclusiveLiteFilter(items=None, parent=None, *, deselectable=False)",
              "methods": "`setDeselectable`, `setCurrentIndex`, `setCurrentText`, `clearSelection`",
              "signals": "`currentChanged`, `selectionChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ExclusiveLiteFilter example",
            "code": "from fluentkit import ExclusiveLiteFilter\n\nwidget = ExclusiveLiteFilter([\"Design\", \"Development\"])",
            "images": [
              {
                "src": "assets/en/widgets/navigation-widgets/ExclusiveLiteFilter.png",
                "alt": "ExclusiveLiteFilter screenshot",
                "caption": "ExclusiveLiteFilter"
              }
            ]
          },
          {
            "id": "MultiSelectionLiteFilter",
            "name": "MultiSelectionLiteFilter",
            "origin": "custom",
            "summary": "A multi-select filter. Can be imported directly via `from fluentkit import MultiSelectionLiteFilter` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import MultiSelectionLiteFilter",
              "signature": "MultiSelectionLiteFilter(items=None, parent=None)",
              "methods": "`setItemSelected`, `setSelectedIndexes`, `setSelectedTexts`, `clearSelection`",
              "signals": "`itemToggled`, `selectionChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "MultiSelectionLiteFilter example",
            "code": "from fluentkit import MultiSelectionLiteFilter\n\nwidget = MultiSelectionLiteFilter([\"Design\", \"Development\"])",
            "images": [
              {
                "src": "assets/en/widgets/navigation-widgets/MultiSelectionLiteFilter.png",
                "alt": "MultiSelectionLiteFilter screenshot",
                "caption": "MultiSelectionLiteFilter"
              }
            ]
          },
          {
            "id": "OutlinedExclusiveLiteFilter",
            "name": "OutlinedExclusiveLiteFilter",
            "origin": "custom",
            "summary": "An outlined exclusive filter. Can be imported directly via `from fluentkit import OutlinedExclusiveLiteFilter` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import OutlinedExclusiveLiteFilter",
              "signature": "OutlinedExclusiveLiteFilter(items=None, parent=None, *, deselectable=False)",
              "methods": "`setDeselectable`, `setCurrentIndex`, `setCurrentText`, `clearSelection`",
              "signals": "`currentChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "OutlinedExclusiveLiteFilter example",
            "code": "from fluentkit import OutlinedExclusiveLiteFilter\n\nwidget = OutlinedExclusiveLiteFilter([\"Design\", \"Development\"])",
            "images": [
              {
                "src": "assets/en/widgets/navigation-widgets/OutlinedExclusiveLiteFilter.png",
                "alt": "OutlinedExclusiveLiteFilter screenshot",
                "caption": "OutlinedExclusiveLiteFilter"
              }
            ]
          },
          {
            "id": "OutlinedMultiSelectionLiteFilter",
            "name": "OutlinedMultiSelectionLiteFilter",
            "origin": "custom",
            "summary": "An outlined multi-select filter. Can be imported directly via `from fluentkit import OutlinedMultiSelectionLiteFilter` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import OutlinedMultiSelectionLiteFilter",
              "signature": "OutlinedMultiSelectionLiteFilter(items=None, parent=None)",
              "methods": "`setItemSelected`, `setSelectedIndexes`, `setSelectedTexts`, `clearSelection`",
              "signals": "`itemToggled`"
            },
            "codeKind": "snippet",
            "codeTitle": "OutlinedMultiSelectionLiteFilter example",
            "code": "from fluentkit import OutlinedMultiSelectionLiteFilter\n\nwidget = OutlinedMultiSelectionLiteFilter([\"Design\", \"Development\"])",
            "images": [
              {
                "src": "assets/en/widgets/navigation-widgets/OutlinedMultiSelectionLiteFilter.png",
                "alt": "OutlinedMultiSelectionLiteFilter screenshot",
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
    "title": "Info Bars and Badges",
    "category": "Feedback and Overlays",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{info_bar, info_badge, state_tool_tip}",
    "origin": "official",
    "lead": "Covers non-blocking notification info bars, numeric/dot badges, and background task status toasts.",
    "widgets": [
      {
        "id": "InfoBar",
        "name": "InfoBar",
        "origin": "official",
        "images": [
          {
            "src": "assets/en/official-feedback.png",
            "alt": "Preview of InfoBar notifications and badges",
            "caption": "The top two are InfoBar (Success / Warning); bottom-left is InfoBadge / DotInfoBadge"
          }
        ],
        "summary": "Provides four convenience class methods `info`, `success`, `warning`, and `error`, supporting auto-dismiss, manual close, and 6 docking positions (`InfoBarPosition`). Use `position=InfoBarPosition.NONE` when embedding in a normal layout.",
        "api": {
          "importPath": "from fluentkit import InfoBar, InfoBarPosition"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import InfoBar, InfoBarPosition\n\n# window is a valid parent QWidget\nInfoBar.success(\n    title=\"Saved successfully\",\n    content=\"The configuration has been written to a local file\",\n    position=InfoBarPosition.TOP_RIGHT,\n    duration=2500,\n    parent=window\n)"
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
            "src": "assets/en/official-feedback.png",
            "alt": "Preview of InfoBadge and DotInfoBadge",
            "caption": "Shared feedback image: NEW / 12 / 3 are InfoBadge, the blue dot is DotInfoBadge"
          }
        ],
        "summary": "Displays unread counts, status labels, or dot reminders; use `InfoBadge.make(...)` to attach it to the corner of a target widget.",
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
            "src": "assets/en/flyout-menu-preview.png",
            "alt": "Live capture preview of StateToolTip",
            "caption": "On the right is the StateToolTip showing an exporting status"
          }
        ],
        "summary": "Floats in a window corner to show the status of a long-running background task; call `setState(True)` when done to switch to a check mark and dismiss automatically.",
        "api": {
          "importPath": "from fluentkit import StateToolTip",
          "signature": "StateToolTip(title, content, parent=None)",
          "methods": "`setTitle(t)`, `setContent(c)`, `setState(isDone)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import StateToolTip\n\n# window is a valid parent QWidget\ntip = StateToolTip(\"Exporting\", \"Please wait...\", parent=window)\ntip.move(tip.getSuitablePos())\ntip.show()"
      },
      {
        "id": "Toast",
        "name": "Toast",
        "origin": "custom",
        "summary": "A toast notification. Can be imported directly via `from fluentkit import Toast` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import Toast",
          "signature": "Toast(title, content='', icon=InfoBarIcon.INFORMATION, duration=3000, isClosable=True, pauseOnHover=True, position=InfoBarPosition.TOP_RIGHT, parent=None)",
          "methods": "`setTitle`, `setContent`, `setIcon`, `setDuration`",
          "signals": "`closed`, `clicked`, `timedOut`"
        },
        "codeKind": "snippet",
        "codeTitle": "Toast example",
        "code": "from fluentkit import Toast\n\nwidget = Toast(\"File validation\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/Toast.png",
            "alt": "Toast screenshot",
            "caption": "Toast"
          }
        ]
      },
      {
        "id": "ProgressToast",
        "name": "ProgressToast",
        "origin": "custom",
        "summary": "A progress toast notification. Can be imported directly via `from fluentkit import ProgressToast` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import ProgressToast",
          "signature": "ProgressToast(title, content='', icon=InfoBarIcon.INFORMATION, minimum=0, maximum=100, duration=-1, isClosable=True, autoCloseOnFinish=False, position=InfoBarPosition.TOP_RIGHT, parent=None)",
          "methods": "`setRange`, `setValue`, `setProgress`, `setPercentVisible`",
          "signals": "`valueChanged`, `finished`, `closed`"
        },
        "codeKind": "snippet",
        "codeTitle": "ProgressToast example",
        "code": "from fluentkit import ProgressToast\n\nwidget = ProgressToast(\"File validation\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/ProgressToast.png",
            "alt": "ProgressToast screenshot",
            "caption": "ProgressToast"
          }
        ]
      },
      {
        "id": "IndeterminateProgressToast",
        "name": "IndeterminateProgressToast",
        "origin": "custom",
        "summary": "An indeterminate progress toast notification. Can be imported directly via `from fluentkit import IndeterminateProgressToast` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import IndeterminateProgressToast",
          "signature": "IndeterminateProgressToast(title, content='', icon=InfoBarIcon.INFORMATION, duration=-1, isClosable=True, position=InfoBarPosition.TOP_RIGHT, parent=None, start=True)",
          "methods": "`start`, `setTitle`, `setContent`, `setIcon`",
          "signals": "`closed`, `clicked`, `timedOut`"
        },
        "codeKind": "snippet",
        "codeTitle": "IndeterminateProgressToast example",
        "code": "from fluentkit import IndeterminateProgressToast\n\nwidget = IndeterminateProgressToast(\"File validation\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/IndeterminateProgressToast.png",
            "alt": "IndeterminateProgressToast screenshot",
            "caption": "IndeterminateProgressToast"
          }
        ]
      },
      {
        "id": "SimpleToastView",
        "name": "SimpleToastView",
        "origin": "custom",
        "summary": "A simple toast notification view. Can be imported directly via `from fluentkit import SimpleToastView` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import SimpleToastView",
          "signature": "SimpleToastView(text='', icon=None, title='', isClosable=False, parent=None)",
          "methods": "`setText`, `setTitle`, `setClosable`, `setBorderRadius`",
          "signals": "`closed`"
        },
        "codeKind": "snippet",
        "codeTitle": "SimpleToastView example",
        "code": "from fluentkit import SimpleToastView\n\nwidget = SimpleToastView(\"Saved\")",
        "images": [
          {
            "src": "assets/en/widgets/feedback/SimpleToastView.png",
            "alt": "SimpleToastView screenshot",
            "caption": "SimpleToastView"
          }
        ]
      },
      {
        "id": "ProgressInfoBar",
        "name": "ProgressInfoBar",
        "origin": "custom",
        "summary": "A progress info bar. Can be imported directly via `from fluentkit import ProgressInfoBar` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import ProgressInfoBar",
          "signature": "ProgressInfoBar(icon, title, content='', orient=Qt.Vertical, isClosable=True, duration=-1, position=InfoBarPosition.TOP_RIGHT, parent=None, minimum=0, maximum=100, autoCloseOnFinish=False)",
          "methods": "`setRange`, `setValue`, `setProgress`, `setProgressTextVisible`",
          "signals": "`valueChanged`, `finished`"
        },
        "codeKind": "snippet",
        "codeTitle": "ProgressInfoBar example",
        "code": "from fluentkit import ProgressInfoBar, InfoBarIcon\n\nwidget = ProgressInfoBar(InfoBarIcon.INFORMATION, \"Progress\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/ProgressInfoBar.png",
            "alt": "ProgressInfoBar screenshot",
            "caption": "ProgressInfoBar"
          }
        ]
      },
      {
        "id": "RoundProgressInfoBar",
        "name": "RoundProgressInfoBar",
        "origin": "custom",
        "summary": "A rounded progress info bar. Can be imported directly via `from fluentkit import RoundProgressInfoBar` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import RoundProgressInfoBar",
          "signature": "RoundProgressInfoBar(icon, title, content='', orient=Qt.Horizontal, isClosable=True, duration=-1, position=InfoBarPosition.TOP_RIGHT, parent=None, minimum=0, maximum=100, autoCloseOnFinish=False)",
          "methods": "`setRange`, `setValue`, `pause`, `setProgress`",
          "signals": "`valueChanged`, `finished`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundProgressInfoBar example",
        "code": "from fluentkit import RoundProgressInfoBar, InfoBarIcon\n\nwidget = RoundProgressInfoBar(InfoBarIcon.INFORMATION, \"Progress\", parent=parent)\nwidget.show()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/RoundProgressInfoBar.png",
            "alt": "RoundProgressInfoBar screenshot",
            "caption": "RoundProgressInfoBar"
          }
        ]
      },
      {
        "id": "NoInternetStatusWidget",
        "name": "NoInternetStatusWidget",
        "origin": "custom",
        "summary": "A no-internet-connection status widget. Can be imported directly via `from fluentkit import NoInternetStatusWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import NoInternetStatusWidget",
          "signature": "NoInternetStatusWidget(title='无网络连接', description='无法连接到网络，请检查您的网络设置后重试。', retryText='重试', parent=None, *, showRetryButton=True, icon=None)",
          "methods": "`setRetryText`, `setShowRetryButton`",
          "signals": "`retryRequested`"
        },
        "codeKind": "snippet",
        "codeTitle": "NoInternetStatusWidget example",
        "code": "from fluentkit import NoInternetStatusWidget\n\nwidget = NoInternetStatusWidget()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/NoInternetStatusWidget.png",
            "alt": "NoInternetStatusWidget screenshot",
            "caption": "NoInternetStatusWidget"
          }
        ]
      },
      {
        "id": "ArticleSkeleton",
        "name": "ArticleSkeleton",
        "origin": "custom",
        "summary": "An article info skeleton. Can be imported directly via `from fluentkit import ArticleSkeleton` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import ArticleSkeleton",
          "signature": "ArticleSkeleton(parent=None, showImage=True, showMeta=True, lineCount=3, animated=True)",
          "methods": "`setShowImage`, `setShowMeta`, `setLineCount`, `setAnimated`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "ArticleSkeleton example",
        "code": "from fluentkit import ArticleSkeleton\n\nwidget = ArticleSkeleton()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/ArticleSkeleton.png",
            "alt": "ArticleSkeleton screenshot",
            "caption": "ArticleSkeleton"
          }
        ]
      },
      {
        "id": "CirclePersonaSkeleton",
        "name": "CirclePersonaSkeleton",
        "origin": "custom",
        "summary": "A circular user info skeleton. Can be imported directly via `from fluentkit import CirclePersonaSkeleton` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import CirclePersonaSkeleton",
          "signature": "CirclePersonaSkeleton(parent=None, avatarSize=44, lineCount=2, showAction=False, animated=True)",
          "methods": "`setAvatarSize`, `setLineCount`, `setShowAction`, `setAnimated`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "CirclePersonaSkeleton example",
        "code": "from fluentkit import CirclePersonaSkeleton\n\nwidget = CirclePersonaSkeleton()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/CirclePersonaSkeleton.png",
            "alt": "CirclePersonaSkeleton screenshot",
            "caption": "CirclePersonaSkeleton"
          }
        ]
      },
      {
        "id": "SquarePersonaSkeleton",
        "name": "SquarePersonaSkeleton",
        "origin": "custom",
        "summary": "A square user info skeleton. Can be imported directly via `from fluentkit import SquarePersonaSkeleton` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import SquarePersonaSkeleton",
          "signature": "SquarePersonaSkeleton(parent=None, avatarSize=44, avatarRadius=8, lineCount=2, showAction=False, animated=True)",
          "methods": "`setAvatarSize`, `setAvatarRadius`, `setLineCount`, `setShowAction`",
          "signals": "`objectNameChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "SquarePersonaSkeleton example",
        "code": "from fluentkit import SquarePersonaSkeleton\n\nwidget = SquarePersonaSkeleton()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/SquarePersonaSkeleton.png",
            "alt": "SquarePersonaSkeleton screenshot",
            "caption": "SquarePersonaSkeleton"
          }
        ]
      },
      {
        "id": "StarWidget",
        "name": "StarWidget",
        "origin": "custom",
        "summary": "A star widget. Can be imported directly via `from fluentkit import StarWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import StarWidget",
          "signature": "StarWidget(fillRatio=1.0, size=24, parent=None, interactive=False)",
          "methods": "`setFillRatio`, `setStarSize`, `setActiveColor`, `setInactiveColor`",
          "signals": "`clicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "StarWidget example",
        "code": "from fluentkit import StarWidget\n\nwidget = StarWidget()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/StarWidget.png",
            "alt": "StarWidget screenshot",
            "caption": "StarWidget"
          }
        ]
      },
      {
        "id": "SingleScoreWidget",
        "name": "SingleScoreWidget",
        "origin": "custom",
        "summary": "A rating widget. Can be imported directly via `from fluentkit import SingleScoreWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import SingleScoreWidget",
          "signature": "SingleScoreWidget(maxScore=5, score=0.0, allowHalf=True, readOnly=False, starSize=24, spacing=4, showValueText=False, allowClear=False, parent=None)",
          "methods": "`setScore`, `setMaxScore`, `setReadOnly`, `setAllowHalf`",
          "signals": "`scoreChanged`, `hoverScoreChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "SingleScoreWidget example",
        "code": "from fluentkit import SingleScoreWidget\n\nwidget = SingleScoreWidget()",
        "images": [
          {
            "src": "assets/en/widgets/feedback/SingleScoreWidget.png",
            "alt": "SingleScoreWidget screenshot",
            "caption": "SingleScoreWidget"
          }
        ]
      },
      {
        "id": "MultiScoreWidget",
        "name": "MultiScoreWidget",
        "origin": "custom",
        "summary": "An interactive rating widget. Can be imported directly via `from fluentkit import MultiScoreWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import MultiScoreWidget",
          "signature": "MultiScoreWidget(items=None, maxScore=5, allowHalf=True, readOnly=False, showAverage=True, starSize=20, parent=None)",
          "methods": "`setItems`, `addItem`, `removeItem`, `setScore`",
          "signals": "`scoreChanged`, `scoresChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiScoreWidget example",
        "code": "from fluentkit import MultiScoreWidget\n\nwidget = MultiScoreWidget([(\"Experience\", 4.5), (\"Speed\", 4)])",
        "images": [
          {
            "src": "assets/en/widgets/feedback/MultiScoreWidget.png",
            "alt": "MultiScoreWidget screenshot",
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
        "summary": "Semantic level enums, badge position enums, and layout managers for info badges and info bars (used to automatically arrange multiple `InfoBadge` widgets around a target widget or stack `InfoBar` notifications).",
        "api": {
          "importPath": "from fluentkit import InfoLevel, InfoBadgePosition, InfoBadgeManager, InfoBarManager",
          "methods": "`InfoLevel` (`INFOAMTION` / `SUCCESS` / `ATTENTION` / `WARNING` / `ERROR`); `InfoBadgePosition` (`TOP_RIGHT` / `BOTTOM_RIGHT` / `RIGHT`, etc.); `InfoBadgeManager.make(position, target, badge)`; `InfoBarManager.make(position)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import InfoLevel, InfoBadgePosition, InfoBadge, PushButton\n\nbtn = PushButton(\"Messages\")\nbadge = InfoBadge.attension(3, parent=btn, target=btn, position=InfoBadgePosition.TOP_RIGHT)"
      }
    ]
  },
  {
    "id": "flyout-menu",
    "title": "Tooltips, Flyouts, and Menus",
    "category": "Feedback and Overlays",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{tool_tip, teaching_tip, flyout, menu}",
    "origin": "official",
    "lead": "Covers `ToolTip` and the hover-tooltip filter, arrow-anchored teaching tips (`TeachingTip`, `TeachingTipView`, `PopupTeachingTip`), lightweight flyouts (`Flyout`, `FlyoutView`), and the rounded menu family.",
    "widgetGroups": [
      {
        "title": "Tooltip, flyout, and menu widgets",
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
                "src": "assets/en/flyout-menu-preview.png",
                "alt": "Preview of FlyoutView and StateToolTip",
                "caption": "Left: FlyoutView custom content flyout; right: StateToolTip"
              }
            ],
            "summary": "`ToolTipFilter` enables Fluent hover tooltips through an event filter; `TeachingTip` / `PopupTeachingTip` (content view `TeachingTipView`) have a pointing arrow; `Flyout` (content view `FlyoutView`) is suited to lightweight custom interaction panels.",
            "api": {
              "importPath": "from fluentkit import ToolTipFilter, ToolTipPosition, TeachingTip, TeachingTipView, PopupTeachingTip, Flyout, FlyoutView, FluentIcon"
            },
            "codeKind": "standalone",
            "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\nfrom fluentkit import PushButton, ToolTipFilter, ToolTipPosition, Flyout, FluentIcon\n\napp = QApplication(sys.argv)\nwindow = QWidget()\nwindow.resize(420, 260)\nbtn = PushButton(\"Click for tooltip\", window)\nbtn.setToolTip(\"Open advanced settings\")\nbtn.installEventFilter(ToolTipFilter(btn, showDelay=200, position=ToolTipPosition.TOP))\n\nlayout = QVBoxLayout(window)\nlayout.addWidget(btn)\nbtn.clicked.connect(lambda: Flyout.create(\n    icon=FluentIcon.INFO,\n    title=\"Notice\",\n    content=\"Draft saved automatically\",\n    target=btn,\n    parent=window\n))\nwindow.show()\nsys.exit(app.exec())"
          },
          {
            "id": "ToolTip",
            "name": "ToolTip",
            "origin": "official",
            "summary": "The Fluent-style hover tooltip bubble itself (inherits `QFrame`), which can be created standalone and positioned next to a target widget; usually paired with `ToolTipFilter` for delayed show/hide.",
            "api": {
              "importPath": "from fluentkit import ToolTip, ToolTipPosition",
              "signature": "ToolTip(text='', parent=None)",
              "methods": "`text()`, `setText(text)`, `duration()`, `setDuration(duration)`, `adjustPos(widget, position)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import ToolTip, ToolTipPosition\n\n# window is the parent QWidget, btn is the target button\ntip = ToolTip(\"Shortcut: Ctrl+K\", parent=window)\ntip.setDuration(2000)\ntip.adjustPos(btn, ToolTipPosition.TOP)\ntip.show()"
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
                "src": "assets/en/round-menu-preview.png",
                "alt": "Preview of an expanded RoundMenu with rounded corners",
                "caption": "RoundMenu: a rounded menu with icons, separators, and a soft shadow"
              }
            ],
            "summary": "A menu with rounded corners, shadow, and entrance animation; also includes `CheckableSystemTrayMenu` and the line edit context menu `LineEditMenu` (`DWMMenu` is the internal Windows base class).",
            "api": {
              "importPath": "from fluentkit import RoundMenu, CheckableMenu, SystemTrayMenu, CheckableSystemTrayMenu, LineEditMenu, Action, FluentIcon"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import RoundMenu, Action, FluentIcon\n\n# window is the parent QWidget\nmenu = RoundMenu(parent=window)\nmenu.addAction(Action(FluentIcon.COPY, \"Copy\"))\nmenu.addAction(Action(FluentIcon.PASTE, \"Paste\"))"
          }
        ]
      },
      {
        "title": "Subclasses and base class reference",
        "widgets": [
          {
            "id": "CompleterMenu",
            "name": "CompleterMenu",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The auto-complete popup menu for `LineEdit` (inherits `RoundMenu`); can bind a `QAbstractItemModel` or a string list and responds to candidate activation.",
            "api": {
              "importPath": "from fluentkit.components.widgets.line_edit import CompleterMenu",
              "signature": "CompleterMenu(lineEdit: LineEdit)",
              "methods": "`setCompletion(model, column=0)`, `setItems(items)`, `exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`, `popup()`",
              "signals": "`activated(str)`, `indexActivated(QModelIndex)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import LineEdit\nfrom fluentkit.components.widgets.line_edit import CompleterMenu\n\nedit = LineEdit()\ncompleter = CompleterMenu(edit)\ncompleter.setItems([\"Python\", \"PySide6\", \"PySide6-Fluent-Kit\"])"
          },
          {
            "id": "TextEditMenu",
            "name": "TextEditMenu",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The Fluent context menu dedicated to the multi-line `QTextEdit` (inherits `EditMenu`), with built-in undo/cut/copy/paste/select-all actions.",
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
            "summary": "Tooltip tail direction, flyout and menu animation policies, and three menu-item drawing delegates for `RoundMenu` (standard / indicator bar / right-aligned shortcut).",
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
    "title": "Progress Indicators",
    "category": "Feedback and Overlays",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{progress_bar, progress_ring}",
    "origin": "official",
    "lead": "Provides linear and circular indicators in both determinate and indeterminate loading states.",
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
            "src": "assets/en/progress-preview.png",
            "alt": "Preview of progress bars and circular progress",
            "caption": "Top: ProgressBar / IndeterminateProgressBar; bottom: ProgressRing / IndeterminateProgressRing"
          }
        ],
        "summary": "A linear progress bar supporting the semantic states `pause()`, `resume()`, and `error()`.",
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
            "src": "assets/en/progress-preview.png",
            "alt": "Preview of ProgressRing and loading rings",
            "caption": "Shared progress image: the bottom row shows ProgressRing (72%) and IndeterminateProgressRing"
          }
        ],
        "summary": "A circular progress indicator; `ProgressRing` supports `setTextVisible(True)` to show a percentage label.",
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
        "summary": "A filled progress bar. Can be imported directly via `from fluentkit import FilledProgressBar` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import FilledProgressBar",
          "signature": "FilledProgressBar(parent=None, useAni=True, height=18)",
          "methods": "`setVal`, `setUseAni`, `setBorderRadius`, `setCustomBarColor`",
          "signals": "`valueChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "FilledProgressBar example",
        "code": "from fluentkit import FilledProgressBar\n\nwidget = FilledProgressBar()",
        "images": [
          {
            "src": "assets/en/widgets/progress/FilledProgressBar.png",
            "alt": "FilledProgressBar screenshot",
            "caption": "FilledProgressBar"
          }
        ]
      },
      {
        "id": "ProgressPushButton",
        "name": "ProgressPushButton",
        "origin": "custom",
        "summary": "A progress button. Can be imported directly via `from fluentkit import ProgressPushButton` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import ProgressPushButton",
          "signature": "ProgressPushButton(text='', parent=None, icon=None, minimum=0, maximum=100, useAni=True)",
          "methods": "`setRange`, `setValue`, `setProgress`, `setUseAni`",
          "signals": "`valueChanged`, `progressChanged`, `finished`"
        },
        "codeKind": "snippet",
        "codeTitle": "ProgressPushButton example",
        "code": "from fluentkit import ProgressPushButton\n\nwidget = ProgressPushButton(\"Save\")\nwidget.setValue(60)",
        "images": [
          {
            "src": "assets/en/widgets/progress/ProgressPushButton.png",
            "alt": "ProgressPushButton screenshot",
            "caption": "ProgressPushButton"
          }
        ]
      },
      {
        "id": "IndeterminateProgressPushButton",
        "name": "IndeterminateProgressPushButton",
        "origin": "custom",
        "summary": "A loading-state button. Can be imported directly via `from fluentkit import IndeterminateProgressPushButton` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import IndeterminateProgressPushButton",
          "signature": "IndeterminateProgressPushButton(text='', parent=None, icon=None, loadingText='', disableWhileLoading=True)",
          "methods": "`setText`, `setLoadingText`, `setLoading`, `start`",
          "signals": "`loadingChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "IndeterminateProgressPushButton example",
        "code": "from fluentkit import IndeterminateProgressPushButton\n\nwidget = IndeterminateProgressPushButton(\"Save\")\nwidget.start()",
        "images": [
          {
            "src": "assets/en/widgets/progress/IndeterminateProgressPushButton.png",
            "alt": "IndeterminateProgressPushButton screenshot",
            "caption": "IndeterminateProgressPushButton"
          }
        ]
      },
      {
        "id": "StepProgressBar",
        "name": "StepProgressBar",
        "origin": "custom",
        "summary": "A step progress bar. Can be imported directly via `from fluentkit import StepProgressBar` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import StepProgressBar",
          "signature": "StepProgressBar(steps=None, parent=None, orientation=Qt.Horizontal)",
          "methods": "`setSteps`, `addStep`, `setCurrentStep`, `nextStep`",
          "signals": "`currentStepChanged`, `stepClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "StepProgressBar example",
        "code": "from fluentkit import StepProgressBar\n\nwidget = StepProgressBar([\"Select file\", \"Validate\", \"Done\"])\nwidget.setCurrentStep(1)",
        "images": [
          {
            "src": "assets/en/widgets/progress/StepProgressBar.png",
            "alt": "StepProgressBar screenshot",
            "caption": "StepProgressBar"
          }
        ]
      },
      {
        "id": "MultiSegmentProgressRing",
        "name": "MultiSegmentProgressRing",
        "origin": "custom",
        "summary": "A segmented progress ring. Can be imported directly via `from fluentkit import MultiSegmentProgressRing` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import MultiSegmentProgressRing",
          "signature": "MultiSegmentProgressRing(parent=None, strokeWidth=10, gapAngle=2.0, useAni=True)",
          "methods": "`setSegments`, `addSegment`, `clearSegments`, `setTotal`",
          "signals": "`segmentsChanged`, `segmentClicked`, `segmentHovered`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiSegmentProgressRing example",
        "code": "from fluentkit import MultiSegmentProgressRing\n\nwidget = MultiSegmentProgressRing()",
        "images": [
          {
            "src": "assets/en/widgets/progress/MultiSegmentProgressRing.png",
            "alt": "MultiSegmentProgressRing screenshot",
            "caption": "MultiSegmentProgressRing"
          }
        ]
      },
      {
        "id": "RadialGauge",
        "name": "RadialGauge",
        "origin": "custom",
        "summary": "A radial gauge. Can be imported directly via `from fluentkit import RadialGauge` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import RadialGauge",
          "signature": "RadialGauge(parent=None, minimum=0.0, maximum=100.0, unit='', title='', useAni=True)",
          "methods": "`setRange`, `setValue`, `setUnit`, `setTitle`",
          "signals": "`valueChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "RadialGauge example",
        "code": "from fluentkit import RadialGauge\n\nwidget = RadialGauge()",
        "images": [
          {
            "src": "assets/en/widgets/progress/RadialGauge.png",
            "alt": "RadialGauge screenshot",
            "caption": "RadialGauge"
          }
        ]
      }
    ]
  },
  {
    "id": "data-views",
    "title": "Lists, Trees, and Tables",
    "category": "Data Views and Scrolling",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{list_view, tree_view, table_view, cycle_list_widget}",
    "origin": "enhanced",
    "lead": "Fluent delegates and smooth scrolling for standard Qt view widgets; the extended edition adds a tri-state smart-sorting table solution.",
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
            "src": "assets/en/official-data-views.png",
            "alt": "Preview of lists, trees, and tables",
            "caption": "Left: ListWidget / Center: TreeWidget / Right: TableWidget"
          }
        ],
        "summary": "Built-in vertical selection indicator bar, hover background, and rounded row highlight; the time-wheel backing list `CycleListWidget` can also be reused directly.",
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
            "src": "assets/en/official-data-views.png",
            "alt": "TableWidget preview",
            "caption": "Shared data view image: the right one is the standard TableWidget"
          }
        ],
        "summary": "The basic Fluent table. For smart per-column sorting (including file sizes and timestamps), use `SortableTableWidget` below.",
        "api": {
          "importPath": "from fluentkit import TableWidget, TableView"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtWidgets import QTableWidgetItem\nfrom fluentkit import TableWidget\n\ntbl = TableWidget()\ntbl.setColumnCount(2)\ntbl.setRowCount(1)\ntbl.setHorizontalHeaderLabels([\"Component\", \"Count\"])\ntbl.setItem(0, 0, QTableWidgetItem(\"Button\"))\ntbl.setItem(0, 1, QTableWidgetItem(\"26\"))"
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
            "src": "assets/en/widgets/data-views/SortableTableWidget.png",
            "alt": "SortableTableWidget / SortableTableView screenshot",
            "caption": "SortableTableWidget / SortableTableView"
          }
        ],
        "summary": "A sortable table widget added in the extended edition; together with `SortableHeaderView`, `make_table_sortable()`, `get_file_sort_key()`, and `create_file_sort_adapter()`, it provides tri-state header sorting: ascending → descending → original order.",
        "api": {
          "importPath": "from fluentkit import SortableTableWidget, SortableTableView, SortableHeaderView, make_table_sortable, get_file_sort_key",
          "methods": "`setSortKeyFunction(fn)`, `getSortColumn()`, `getSortOrder()`, `saveOriginalData()`",
          "signals": "`SortableHeaderView.sortRequested(int, object)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtWidgets import QTableWidgetItem\nfrom fluentkit import SortableTableWidget\n\ntable = SortableTableWidget()\ntable.setColumnCount(3)\ntable.setHorizontalHeaderLabels([\"File name\", \"Size\", \"Modified\"])\ntable.setRowCount(2)\ntable.setItem(0, 0, QTableWidgetItem(\"backup.tar.gz\"))\ntable.setItem(0, 1, QTableWidgetItem(\"45.6 MB\"))\ntable.setItem(0, 2, QTableWidgetItem(\"2024-01-07 07:30:00\"))\ntable.setItem(1, 0, QTableWidgetItem(\"file.txt\"))\ntable.setItem(1, 1, QTableWidgetItem(\"1.2 KB\"))\ntable.setItem(1, 2, QTableWidgetItem(\"2024-01-15 10:30:00\"))\ntable.saveOriginalData()"
      },
      {
        "id": "RoundListWidget",
        "name": "RoundListWidget",
        "origin": "custom",
        "summary": "A rounded list widget. Can be imported directly via `from fluentkit import RoundListWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import RoundListWidget",
          "signature": "RoundListWidget(parent=None, radius=10)",
          "methods": "`setBorderRadius`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundListWidget example",
        "code": "from fluentkit import RoundListWidget\n\nwidget = RoundListWidget()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/RoundListWidget.png",
            "alt": "RoundListWidget screenshot",
            "caption": "RoundListWidget"
          }
        ]
      },
      {
        "id": "RoundListView",
        "name": "RoundListView",
        "origin": "custom",
        "summary": "A rounded list view. Can be imported directly via `from fluentkit import RoundListView` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import RoundListView",
          "signature": "RoundListView(parent=None, radius=10)",
          "methods": "`setBorderRadius`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundListView example",
        "code": "from fluentkit import RoundListView\n\nwidget = RoundListView()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/RoundListView.png",
            "alt": "RoundListView screenshot",
            "caption": "RoundListView"
          }
        ]
      },
      {
        "id": "TransparentRoundListWidget",
        "name": "TransparentRoundListWidget",
        "origin": "custom",
        "summary": "A transparent outlined rounded list widget. Can be imported directly via `from fluentkit import TransparentRoundListWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import TransparentRoundListWidget",
          "signature": "TransparentRoundListWidget(parent=None, radius=10)",
          "methods": "`addItem`, `setCurrentRow`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "TransparentRoundListWidget example",
        "code": "from fluentkit import TransparentRoundListWidget\n\nwidget = TransparentRoundListWidget()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/TransparentRoundListWidget.png",
            "alt": "TransparentRoundListWidget screenshot",
            "caption": "TransparentRoundListWidget"
          }
        ]
      },
      {
        "id": "TransparentRoundListView",
        "name": "TransparentRoundListView",
        "origin": "custom",
        "summary": "A transparent outlined rounded list view. Can be imported directly via `from fluentkit import TransparentRoundListView` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import TransparentRoundListView",
          "signature": "TransparentRoundListView(parent=None, radius=10)",
          "methods": "`setModel`, `setCurrentIndex`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "TransparentRoundListView example",
        "code": "from fluentkit import TransparentRoundListView\n\nwidget = TransparentRoundListView()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/TransparentRoundListView.png",
            "alt": "TransparentRoundListView screenshot",
            "caption": "TransparentRoundListView"
          }
        ]
      },
      {
        "id": "CategoryCardListWidget",
        "name": "CategoryCardListWidget",
        "origin": "custom",
        "summary": "A categorized card list widget. Can be imported directly via `from fluentkit import CategoryCardListWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import CategoryCardListWidget",
          "signature": "CategoryCardListWidget(parent=None)",
          "methods": "`addCardItem`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "CategoryCardListWidget example",
        "code": "from fluentkit import CategoryCardListWidget\n\nwidget = CategoryCardListWidget()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/CategoryCardListWidget.png",
            "alt": "CategoryCardListWidget screenshot",
            "caption": "CategoryCardListWidget"
          }
        ]
      },
      {
        "id": "CategoryCardListView",
        "name": "CategoryCardListView",
        "origin": "custom",
        "summary": "A categorized card list view. Can be imported directly via `from fluentkit import CategoryCardListView` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import CategoryCardListView",
          "signature": "CategoryCardListView(parent=None)",
          "methods": "`setModel`, `setCurrentIndex`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "CategoryCardListView example",
        "code": "from fluentkit import CategoryCardListView\n\nwidget = CategoryCardListView()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/CategoryCardListView.png",
            "alt": "CategoryCardListView screenshot",
            "caption": "CategoryCardListView"
          }
        ]
      },
      {
        "id": "RoundTableWidget",
        "name": "RoundTableWidget",
        "origin": "custom",
        "summary": "A rounded table widget. Can be imported directly via `from fluentkit import RoundTableWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import RoundTableWidget",
          "signature": "RoundTableWidget(parent=None, radius=10)",
          "methods": "`setBorderRadius`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundTableWidget example",
        "code": "from fluentkit import RoundTableWidget\n\nwidget = RoundTableWidget()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/RoundTableWidget.png",
            "alt": "RoundTableWidget screenshot",
            "caption": "RoundTableWidget"
          }
        ]
      },
      {
        "id": "RoundTableView",
        "name": "RoundTableView",
        "origin": "custom",
        "summary": "A rounded table view. Can be imported directly via `from fluentkit import RoundTableView` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import RoundTableView",
          "signature": "RoundTableView(parent=None, radius=10)",
          "methods": "`setBorderRadius`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "RoundTableView example",
        "code": "from fluentkit import RoundTableView\n\nwidget = RoundTableView()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/RoundTableView.png",
            "alt": "RoundTableView screenshot",
            "caption": "RoundTableView"
          }
        ]
      },
      {
        "id": "LineTableWidget",
        "name": "LineTableWidget",
        "origin": "custom",
        "summary": "A bottom-bordered table widget. Can be imported directly via `from fluentkit import LineTableWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import LineTableWidget",
          "signature": "LineTableWidget(parent=None)",
          "methods": "`setItem`, `setRowCount`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "LineTableWidget example",
        "code": "from fluentkit import LineTableWidget\n\nwidget = LineTableWidget()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/LineTableWidget.png",
            "alt": "LineTableWidget screenshot",
            "caption": "LineTableWidget"
          }
        ]
      },
      {
        "id": "LineTableView",
        "name": "LineTableView",
        "origin": "custom",
        "summary": "A bottom-bordered table view. Can be imported directly via `from fluentkit import LineTableView` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import LineTableView",
          "signature": "LineTableView(parent=None)",
          "methods": "`setModel`, `setCurrentIndex`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "LineTableView example",
        "code": "from fluentkit import LineTableView\n\nwidget = LineTableView()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/LineTableView.png",
            "alt": "LineTableView screenshot",
            "caption": "LineTableView"
          }
        ]
      },
      {
        "id": "GridTableWidget",
        "name": "GridTableWidget",
        "origin": "custom",
        "summary": "A grid table widget. Can be imported directly via `from fluentkit import GridTableWidget` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import GridTableWidget",
          "signature": "GridTableWidget(parent=None)",
          "methods": "`setItem`, `setRowCount`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "GridTableWidget example",
        "code": "from fluentkit import GridTableWidget\n\nwidget = GridTableWidget()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/GridTableWidget.png",
            "alt": "GridTableWidget screenshot",
            "caption": "GridTableWidget"
          }
        ]
      },
      {
        "id": "GridTableView",
        "name": "GridTableView",
        "origin": "custom",
        "summary": "A grid table view. Can be imported directly via `from fluentkit import GridTableView` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import GridTableView",
          "signature": "GridTableView(parent=None)",
          "methods": "`setModel`, `setCurrentIndex`",
          "signals": "`clicked`, `doubleClicked`"
        },
        "codeKind": "snippet",
        "codeTitle": "GridTableView example",
        "code": "from fluentkit import GridTableView\n\nwidget = GridTableView()",
        "images": [
          {
            "src": "assets/en/widgets/data-views/GridTableView.png",
            "alt": "GridTableView screenshot",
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
        "summary": "Fluent drawing delegate base classes for `ListView`/`ListWidget`, `TableView`/`TableWidget`, and `TreeView`/`TreeWidget`, supporting themed hover, selection indicator bars, and material surface caching.",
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
    "title": "Tabs, Paging, and Scrolling",
    "category": "Data Views and Scrolling",
    "topGroup": "official",
    "module": "fluentkit.components.widgets.{tab_view, flip_view, pips_pager, scroll_area, scroll_bar, stacked_widget}",
    "origin": "official",
    "lead": "Provides multi-document tab bars, carousel image views and delegates, page indicator dots, smooth scroll containers/delegates, and Fluent scrollbars.",
    "widgetGroups": [
      {
        "title": "Core tab, paging, and scrolling widgets",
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
                "src": "assets/en/tabs-scroll-preview.png",
                "alt": "Preview of TabBar / PipsPager / SmoothScrollArea",
                "caption": "Top: TabBar; bottom-left: PipsPager; bottom-right: SmoothScrollArea"
              }
            ],
            "summary": "A browser-style draggable, closable tab bar and composite container.",
            "api": {
              "importPath": "from fluentkit import TabBar, TabWidget, TabCloseButtonDisplayMode"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import TabBar, FluentIcon\n\ntabs = TabBar()\ntabs.addTab(\"t1\", \"Logs\", icon=FluentIcon.DOCUMENT)\ntabs.addTab(\"t2\", \"Performance\", icon=FluentIcon.SPEED_HIGH)"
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
                "src": "assets/en/tabs-scroll-preview.png",
                "alt": "SmoothScrollArea scroll container preview",
                "caption": "Shared image: bottom-right is SmoothScrollArea"
              }
            ],
            "summary": "`ScrollArea` is a transparent Fluent scroll container; `SingleDirectionScrollArea` supports locking scrolling to one axis; `SmoothScrollArea` adds smooth wheel damping.",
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
            "summary": "A smooth scrolling controller for `QScrollArea` that intercepts wheel events and drives the scroll bars with damped interpolation according to `SmoothMode`; supports enabling the dynamic frame-rate/easing engine.",
            "api": {
              "importPath": "from fluentkit import SmoothScroll, SmoothMode",
              "signature": "SmoothScroll(widget: QScrollArea, orient=Qt.Vertical, dynamicEngineEnabled=True)",
              "methods": "`setSmoothMode(smoothMode)`, `setDynamicEngineEnabled(isEnabled)`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QScrollArea\nfrom fluentkit import SmoothScroll, SmoothMode\n\narea = QScrollArea()\nsmooth = SmoothScroll(area, Qt.Vertical)\nsmooth.setSmoothMode(SmoothMode.COSINE)"
          },
          {
            "id": "SmoothScrollDelegate",
            "name": "SmoothScrollDelegate",
            "origin": "official",
            "summary": "A smooth-scrolling and Fluent scrollbar attachment delegate for any `QAbstractScrollArea` (such as `QListView`, `QTreeWidget`, `QTextEdit`), enabling smooth scrolling without changing the base class.",
            "api": {
              "importPath": "from fluentkit import SmoothScrollDelegate",
              "signature": "SmoothScrollDelegate(parent: QAbstractScrollArea, useAni=False)",
              "methods": "`setVerticalScrollBarPolicy(policy)`, `setHorizontalScrollBarPolicy(policy)`, `eventFilter(obj, e)`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtWidgets import QListWidget\nfrom fluentkit import SmoothScrollDelegate\n\nlw = QListWidget()\nlw.addItems([f\"Item {i}\" for i in range(50)])\ndelegate = SmoothScrollDelegate(lw, useAni=True)"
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
                "src": "assets/en/flip-pager-preview.png",
                "alt": "Combined preview of HorizontalFlipView and PipsPager",
                "caption": "Top: HorizontalFlipView image carousel; bottom: PipsPager page indicator dots (stacked animation containers have no fixed appearance)"
              }
            ],
            "summary": "Carousels support `FlipView` / `HorizontalFlipView` / `VerticalFlipView`; page indicators support `PipsPager` / `HorizontalPipsPager` / `VerticalPipsPager`; the transition animation stack includes `PopUpAniStackedWidget`, `OpacityAniStackedWidget`, `TransitionStackedWidget`, `EntranceTransitionStackedWidget`, and `DrillInTransitionStackedWidget`.",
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
            "summary": "The default image drawing delegate for `FlipView` (inherits `QStyledItemDelegate`), responsible for rounded-corner clipping and proportional rendering of carousel images. Use `setBorderRadius()` to adjust the corners or subclass it to customize drawing logic.",
            "api": {
              "importPath": "from fluentkit import FlipImageDelegate",
              "signature": "FlipImageDelegate(parent=None)",
              "methods": "`itemSize(index)`, `setBorderRadius(radius)`, `paint(painter, option, index)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import HorizontalFlipView, FlipImageDelegate\n\nflip = HorizontalFlipView()\ndelegate = FlipImageDelegate(flip)\ndelegate.setBorderRadius(10)\nflip.setItemDelegate(delegate)"
          }
        ]
      },
      {
        "title": "Subclasses and base class reference",
        "widgets": [
          {
            "id": "ScrollBar",
            "name": "ScrollBar",
            "origin": "official",
            "summary": "An overlay Fluent scrollbar (inherits `QWidget`): shown as a narrow bar by default and expands automatically on hover, with customizable handle/arrow/track colors and display modes.",
            "api": {
              "importPath": "from fluentkit import ScrollBar",
              "signature": "ScrollBar(orient: Qt.Orientation, parent: QAbstractScrollArea)",
              "methods": "`setValue(value)`, `setRange(min, max)`, `setPageStep(step)`, `setSingleStep(step)`, `setHandleColor(light, dark)`, `setArrowColor(light, dark)`, `setGrooveColor(light, dark)`, `setHandleDisplayMode(mode)`, `expand()`, `collapse()`, `setForceHidden(isHidden)`",
              "signals": "`rangeChanged(tuple)`, `valueChanged(int)`, `sliderPressed()`, `sliderReleased()`, `sliderMoved()`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtCore import Qt\nfrom PySide6.QtWidgets import QScrollArea\nfrom fluentkit import ScrollBar\n\narea = QScrollArea()\nbar = ScrollBar(Qt.Vertical, area)"
          },
          {
            "id": "SmoothScrollBar",
            "name": "SmoothScrollBar",
            "origin": "official",
            "summary": "A smooth scrollbar inheriting `ScrollBar`, with built-in property animations implementing eased scrolling in `scrollValue()` / `scrollTo()`.",
            "api": {
              "importPath": "from fluentkit import SmoothScrollBar",
              "signature": "SmoothScrollBar(orient: Qt.Orientation, parent)",
              "methods": "`setValue(value, useAni=True)`, `scrollValue(value, useAni=True)`, `scrollTo(value, useAni=True)`, `resetValue(value)`, `setScrollAnimation(duration, easing=QEasingCurve.OutCubic)`",
              "signals": "Inherits `ScrollBar` signals"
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
            "summary": "Enums for scrollbar handle display modes (`ALWAYS` / `ON_HOVER`) and for the arrow-button display modes of the dot pager `PipsPager` (`ALWAYS` / `ON_HOVER` / `NEVER`).",
            "api": {
              "importPath": "from fluentkit import ScrollBarHandleDisplayMode, PipsScrollButtonDisplayMode"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PipsPager, PipsScrollButtonDisplayMode, ScrollBarHandleDisplayMode\n\npager = PipsPager()\npager.setNextButtonDisplayMode(PipsScrollButtonDisplayMode.ON_HOVER)\npager.setPreviousButtonDisplayMode(PipsScrollButtonDisplayMode.ON_HOVER)"
          }
        ]
      },
      {
        "title": "Extended widgets (PRO parity)",
        "widgets": [
          {
            "id": "RoundTabBar",
            "name": "RoundTabBar",
            "origin": "custom",
            "summary": "A rounded tab bar. Can be imported directly via `from fluentkit import RoundTabBar` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import RoundTabBar",
              "signature": "RoundTabBar(parent=None)",
              "methods": "`setTabBorderRadius`, `setTabSpacing`, `insertTab`, `setCurrentIndex`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "RoundTabBar example",
            "code": "from fluentkit import RoundTabBar\n\nwidget = RoundTabBar()",
            "images": [
              {
                "src": "assets/en/widgets/tabs-scroll/RoundTabBar.png",
                "alt": "RoundTabBar screenshot",
                "caption": "RoundTabBar"
              }
            ]
          },
          {
            "id": "RoundTabWidget",
            "name": "RoundTabWidget",
            "origin": "custom",
            "summary": "A rounded tab widget. Can be imported directly via `from fluentkit import RoundTabWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import RoundTabWidget",
              "signature": "RoundTabWidget(parent=None, autoClose=False)",
              "methods": "`setAutoCloseEnabled`, `insertTab`, `removeTab`, `clear`",
              "signals": "`currentChanged`, `tabCloseRequested`, `tabMoved`"
            },
            "codeKind": "snippet",
            "codeTitle": "RoundTabWidget example",
            "code": "from fluentkit import RoundTabWidget\n\nwidget = RoundTabWidget()",
            "images": [
              {
                "src": "assets/en/widgets/tabs-scroll/RoundTabWidget.png",
                "alt": "RoundTabWidget screenshot",
                "caption": "RoundTabWidget"
              }
            ]
          },
          {
            "id": "Pager",
            "name": "Pager",
            "origin": "custom",
            "summary": "A pagination widget. Can be imported directly via `from fluentkit import Pager` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import Pager",
              "signature": "Pager(pageCount=1, parent=None, maxVisiblePages=7, showFirstLast=True, showJumpInput=False, showTotalText=False)",
              "methods": "`setPageCount`, `setTotalItems`, `setPageSize`, `setCurrentPage`",
              "signals": "`currentPageChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "Pager example",
            "code": "from fluentkit import Pager\n\nwidget = Pager(pageCount=18)",
            "images": [
              {
                "src": "assets/en/widgets/tabs-scroll/Pager.png",
                "alt": "Pager screenshot",
                "caption": "Pager"
              }
            ]
          },
          {
            "id": "HorizontalCarousel",
            "name": "HorizontalCarousel",
            "origin": "custom",
            "summary": "A horizontal carousel. Can be imported directly via `from fluentkit import HorizontalCarousel` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import HorizontalCarousel",
              "signature": "HorizontalCarousel(parent=None)",
              "methods": "`addWidget`, `addImage`, `insertWidget`, `removeWidget`",
              "signals": "`currentIndexChanged`, `itemClicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "HorizontalCarousel example",
            "code": "from fluentkit import HorizontalCarousel\n\nwidget = HorizontalCarousel()",
            "images": [
              {
                "src": "assets/en/widgets/tabs-scroll/HorizontalCarousel.png",
                "alt": "HorizontalCarousel screenshot",
                "caption": "HorizontalCarousel"
              }
            ]
          },
          {
            "id": "VerticalCarousel",
            "name": "VerticalCarousel",
            "origin": "custom",
            "summary": "A vertical carousel. Can be imported directly via `from fluentkit import VerticalCarousel` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import VerticalCarousel",
              "signature": "VerticalCarousel(parent=None)",
              "methods": "`addWidget`, `addImage`, `insertWidget`, `removeWidget`",
              "signals": "`currentIndexChanged`, `itemClicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "VerticalCarousel example",
            "code": "from fluentkit import VerticalCarousel\n\nwidget = VerticalCarousel()",
            "images": [
              {
                "src": "assets/en/widgets/tabs-scroll/VerticalCarousel.png",
                "alt": "VerticalCarousel screenshot",
                "caption": "VerticalCarousel"
              }
            ]
          },
          {
            "id": "SqueezeCarousel",
            "name": "SqueezeCarousel",
            "origin": "custom",
            "summary": "A squeeze-style carousel. Can be imported directly via `from fluentkit import SqueezeCarousel` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import SqueezeCarousel",
              "signature": "SqueezeCarousel(parent=None, *, orientation=Qt.Horizontal, item_spacing=8, squeeze_ratio=0.62)",
              "methods": "`setItemSpacing`, `setSqueezeRatio`, `insertWidget`, `removeAt`",
              "signals": "`currentIndexChanged`, `itemClicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "SqueezeCarousel example",
            "code": "from fluentkit import SqueezeCarousel\n\nwidget = SqueezeCarousel()",
            "images": [
              {
                "src": "assets/en/widgets/tabs-scroll/SqueezeCarousel.png",
                "alt": "SqueezeCarousel screenshot",
                "caption": "SqueezeCarousel"
              }
            ]
          },
          {
            "id": "TimeLineWidget",
            "name": "TimeLineWidget",
            "origin": "custom",
            "summary": "A timeline widget. Can be imported directly via `from fluentkit import TimeLineWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import TimeLineWidget",
              "signature": "TimeLineWidget(parent=None, *, item_spacing=12, indicator_side='left', reverse_order=False)",
              "methods": "`setItemSpacing`, `setIndicatorSide`, `setReverseOrder`, `setLineWidth`",
              "signals": "`itemClicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TimeLineWidget example",
            "code": "from fluentkit import TimeLineWidget\n\nwidget = TimeLineWidget()",
            "images": [
              {
                "src": "assets/en/widgets/tabs-scroll/TimeLineWidget.png",
                "alt": "TimeLineWidget screenshot",
                "caption": "TimeLineWidget"
              }
            ]
          },
          {
            "id": "TimeLineCard",
            "name": "TimeLineCard",
            "origin": "custom",
            "summary": "A timeline card. Can be imported directly via `from fluentkit import TimeLineCard` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import TimeLineCard",
              "signature": "TimeLineCard(title='', description='', timestamp='', parent=None, *, icon=None, status='default', dot_size=12, content_widget=None)",
              "methods": "`setTitle`, `setDescription`, `setTimestamp`, `setIcon`",
              "signals": "`clicked`"
            },
            "codeKind": "snippet",
            "codeTitle": "TimeLineCard example",
            "code": "from fluentkit import TimeLineCard\n\nwidget = TimeLineCard(\"Start testing\")",
            "images": [
              {
                "src": "assets/en/widgets/tabs-scroll/TimeLineCard.png",
                "alt": "TimeLineCard screenshot",
                "caption": "TimeLineCard"
              }
            ]
          },
          {
            "id": "ToolBox",
            "name": "ToolBox",
            "origin": "custom",
            "summary": "A toolbox widget. Can be imported directly via `from fluentkit import ToolBox` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ToolBox",
              "signature": "ToolBox(parent=None, *, multipleExpand=False)",
              "methods": "`setMultipleExpand`, `addItem`, `insertItem`, `removeItem`",
              "signals": "`currentChanged`, `itemToggled`"
            },
            "codeKind": "snippet",
            "codeTitle": "ToolBox example",
            "code": "from fluentkit import ToolBox\n\nwidget = ToolBox()",
            "images": [
              {
                "src": "assets/en/widgets/tabs-scroll/ToolBox.png",
                "alt": "ToolBox screenshot",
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
    "title": "Date and Time",
    "category": "Date and Dialogs",
    "topGroup": "official",
    "module": "fluentkit.components.date_time",
    "origin": "official",
    "lead": "Provides drop-down calendar pickers and wheel-style date/time pickers with Chinese and English layouts, plus a reference for the `DatePickerBase` and `TimePickerBase` base classes at the end.",
    "widgetGroups": [
      {
        "title": "Date and time widgets",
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
                "src": "assets/en/official-datetime.png",
                "alt": "Combined preview of date and time widgets",
                "caption": "Top: CalendarPicker / TimePicker; bottom: DatePicker / ZhDatePicker"
              }
            ],
            "summary": "Click to open a monthly calendar view; `FastCalendarPicker` optimizes quick jumps across wide year ranges.",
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
                "src": "assets/en/official-datetime.png",
                "alt": "Preview of wheel-style date and time pickers",
                "caption": "Shared date and time image"
              }
            ],
            "summary": "Wheel-style date/time pickers; `ZhDatePicker` uses the Chinese year-month-day column order, and `AMTimePicker` provides 12-hour selection.",
            "api": {
              "importPath": "from fluentkit import DatePicker, ZhDatePicker, TimePicker, AMTimePicker"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtCore import QDate, QTime\nfrom fluentkit import ZhDatePicker, TimePicker\n\ndp = ZhDatePicker()\ndp.setDate(QDate(2026, 12, 23))\ntp = TimePicker()\ntp.setTime(QTime(14, 30))"
          }
        ]
      },
      {
        "title": "Subclasses and base class reference",
        "widgets": [
          {
            "id": "DatePickerBase",
            "name": "DatePickerBase",
            "origin": "official",
            "summary": "The common base class for `DatePicker` and `ZhDatePicker` (inherits `PickerBase`); encapsulates date read/write and the year/month/day column formatter (`PickerColumnFormatter`) interfaces.",
            "api": {
              "importPath": "from fluentkit import DatePickerBase",
              "signature": "DatePickerBase(parent=None)",
              "methods": "`getDate()`, `setDate(date: QDate)`, `setYearFormatter(formatter)`, `setMonthFormatter(formatter)`, `setDayFormatter(formatter)`, `yearFormatter()`, `monthFormatter()`, `dayFormatter()`",
              "signals": "`dateChanged(QDate)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import DatePickerBase\n\nclass CustomDatePicker(DatePickerBase):\n    def __init__(self, parent=None):\n        super().__init__(parent)"
          },
          {
            "id": "TimePickerBase",
            "name": "TimePickerBase",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The common base class for `TimePicker` and `AMTimePicker` (inherits `PickerBase`); manages `QTime` read/write and the seconds-column visibility toggle.",
            "api": {
              "importPath": "from fluentkit.components.date_time.time_picker import TimePickerBase",
              "signature": "TimePickerBase(parent=None, showSeconds=False)",
              "methods": "`getTime()`, `setTime(time: QTime)`, `isSecondVisible()`, `setSecondVisible(isVisible)`",
              "signals": "`timeChanged(QTime)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.date_time.time_picker import TimePickerBase\n\nclass CustomTimePicker(TimePickerBase):\n    def __init__(self, parent=None):\n        super().__init__(parent, showSeconds=True)"
          }
        ]
      },
      {
        "title": "Extended widgets (PRO parity)",
        "widgets": [
          {
            "id": "ProCalendarPicker",
            "name": "ProCalendarPicker",
            "origin": "custom",
            "summary": "An advanced calendar picker. Can be imported directly via `from fluentkit import ProCalendarPicker` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ProCalendarPicker",
              "signature": "ProCalendarPicker(parent=None)",
              "methods": "`setDate`, `reset`, `setDateFormat`, `setResetEnabled`",
              "signals": "`dateChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ProCalendarPicker example",
            "code": "from fluentkit import ProCalendarPicker\n\nwidget = ProCalendarPicker()\nwidget.setDisabledWeekdays([6, 7])",
            "images": [
              {
                "src": "assets/en/widgets/date-time/ProCalendarPicker.png",
                "alt": "ProCalendarPicker screenshot",
                "caption": "ProCalendarPicker"
              }
            ]
          },
          {
            "id": "RangeCalendarPicker",
            "name": "RangeCalendarPicker",
            "origin": "custom",
            "summary": "A calendar range picker. Can be imported directly via `from fluentkit import RangeCalendarPicker` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import RangeCalendarPicker",
              "signature": "RangeCalendarPicker(parent=None)",
              "methods": "`startDate`, `setDateRangeValues`, `reset`, `setDateFormat`",
              "signals": "`rangeChanged`, `startDateChanged`, `endDateChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "RangeCalendarPicker example",
            "code": "from fluentkit import RangeCalendarPicker\n\nwidget = RangeCalendarPicker()",
            "images": [
              {
                "src": "assets/en/widgets/date-time/RangeCalendarPicker.png",
                "alt": "RangeCalendarPicker screenshot",
                "caption": "RangeCalendarPicker"
              }
            ]
          },
          {
            "id": "CalendarTimePicker",
            "name": "CalendarTimePicker",
            "origin": "custom",
            "summary": "A date-time picker. Can be imported directly via `from fluentkit import CalendarTimePicker` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import CalendarTimePicker",
              "signature": "CalendarTimePicker(parent=None, *, show_seconds=False)",
              "methods": "`setDateTime`, `setDate`, `setTime`, `setSecondVisible`",
              "signals": "`dateTimeChanged`, `dateChanged`, `timeChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "CalendarTimePicker example",
            "code": "from fluentkit import CalendarTimePicker\n\nwidget = CalendarTimePicker()",
            "images": [
              {
                "src": "assets/en/widgets/date-time/CalendarTimePicker.png",
                "alt": "CalendarTimePicker screenshot",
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
    "title": "Pop-ups and Dialogs",
    "category": "Date and Dialogs",
    "topGroup": "official",
    "module": "fluentkit.components.dialog_box",
    "origin": "official",
    "lead": "A Fluent modal dialog system built on an overlay mask. For extended color picker widgets (`CircleColorPicker`, `ScreenColorPicker`, etc.), see \"Extended Color Pickers\" in the sidebar.",
    "widgetGroups": [
      {
        "title": "Dialog widgets",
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
                "src": "assets/en/dialogs-preview.png",
                "alt": "Preview of the MessageBoxBase form dialog",
                "caption": "RenameDialog (inherits MessageBoxBase) form appearance preview"
              }
            ],
            "summary": "`MessageBox` shows a masked prompt inside the parent window; `Dialog` is a standalone frameless dialog; `MessageDialog` is a simplified message box; for custom forms, inherit `MessageBoxBase`. Note that `MessageBoxBase` requires a valid `parent` in its constructor (it calls `parent.width()` internally).",
            "api": {
              "importPath": "from fluentkit import MessageBox, Dialog, MessageDialog, MessageBoxBase, SubtitleLabel, LineEdit",
              "methods": "`validate()`, `exec()`, `widget.setMinimumWidth(px)`"
            },
            "codeKind": "standalone",
            "code": "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom fluentkit import MessageBoxBase, SubtitleLabel, LineEdit\n\nclass RenameDialog(MessageBoxBase):\n    def __init__(self, parent):\n        super().__init__(parent)\n        self.titleLabel = SubtitleLabel(\"Rename project\", self)\n        self.nameEdit = LineEdit(self)\n        self.nameEdit.setPlaceholderText(\"Enter a new name\")\n        self.viewLayout.addWidget(self.titleLabel)\n        self.viewLayout.addWidget(self.nameEdit)\n        self.widget.setMinimumWidth(360)\n\n    def validate(self):\n        return bool(self.nameEdit.text().strip())\n\nif __name__ == \"__main__\":\n    app = QApplication(sys.argv)\n    window = QWidget()\n    window.resize(640, 480)\n    window.show()\n    dlg = RenameDialog(window)\n    print(\"accepted:\", dlg.exec())"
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
                "src": "assets/en/folder-list-dialog-preview.png",
                "alt": "Preview of the FolderListDialog directory management dialog",
                "caption": "FolderListDialog: directory whitelist list management popup"
              },
              {
                "src": "assets/en/folder-color-dialog-preview.png",
                "alt": "Preview of the ColorDialog color picker",
                "caption": "ColorDialog: HSV color wheel and RGB/HEX color picker dialog"
              }
            ],
            "summary": "`FolderListDialog` manages a directory list; `ColorDialog` provides an HSV color wheel, RGB/HEX input, and an alpha channel slider (likewise requires a valid parent window).",
            "api": {
              "importPath": "from fluentkit import FolderListDialog, ColorDialog",
              "signals": "`ColorDialog.colorChanged(QColor)`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtGui import QColor\nfrom fluentkit import ColorDialog\n\n# window is a valid parent QWidget\ndlg = ColorDialog(QColor(\"#009faa\"), \"Choose theme color\", window, enableAlpha=False)\ndlg.colorChanged.connect(lambda c: print(c.name()))"
          }
        ]
      },
      {
        "title": "Subclasses and base class reference",
        "widgets": [
          {
            "id": "MaskDialogBase",
            "name": "MaskDialogBase",
            "origin": "official",
            "summary": "The base class for dialogs with a translucent mask and soft shadow (inherits `QDialog`); `MessageBoxBase`, `ColorDialog`, and `FolderListDialog` are all built on it. Supports dragging to move and clicking the mask to close.",
            "api": {
              "importPath": "from fluentkit import MaskDialogBase",
              "signature": "MaskDialogBase(parent=None)",
              "methods": "`setShadowEffect(blurRadius=60, offset=(0, 10), color=...)`, `setMaskColor(color)`, `setClosableOnMaskClicked(isClosable)`, `isClosableOnMaskClicked()`, `setDraggable(draggable)`, `isDraggable()`, `done(code)`"
            },
            "codeKind": "snippet",
            "code": "from PySide6.QtWidgets import QVBoxLayout\nfrom fluentkit import MaskDialogBase, BodyLabel, PrimaryPushButton\n\nclass CustomMaskDialog(MaskDialogBase):\n    def __init__(self, parent):\n        super().__init__(parent)\n        self.setClosableOnMaskClicked(True)\n        self.setDraggable(True)\n        lay = QVBoxLayout(self.widget)\n        lay.addWidget(BodyLabel(\"Custom masked dialog content\", self.widget))\n        ok = PrimaryPushButton(\"Close\", self.widget)\n        ok.clicked.connect(self.accept)\n        lay.addWidget(ok)"
          }
        ]
      },
      {
        "title": "Extended widgets (PRO parity)",
        "widgets": [
          {
            "id": "FlyoutDialog",
            "name": "FlyoutDialog",
            "origin": "custom",
            "summary": "A flyout dialog. Can be imported directly via `from fluentkit import FlyoutDialog` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import FlyoutDialog",
              "signature": "FlyoutDialog(title='', content='', icon=None, image=None, isClosable=True, parent=None, *, yesText='确定', cancelText='取消', showButtons=True, target=None)",
              "methods": "`setTitle`, `setContent`, `setIcon`, `setImage`",
              "signals": "`closed`"
            },
            "codeKind": "snippet",
            "codeTitle": "FlyoutDialog example",
            "code": "from fluentkit import FlyoutDialog\n\nwidget = FlyoutDialog(parent=parent)\nwidget.show()",
            "images": [
              {
                "src": "assets/en/widgets/dialogs/FlyoutDialog.png",
                "alt": "FlyoutDialog screenshot",
                "caption": "FlyoutDialog"
              }
            ]
          },
          {
            "id": "TopNavigationDialog",
            "name": "TopNavigationDialog",
            "origin": "custom",
            "summary": "A top-navigation dialog. Can be imported directly via `from fluentkit import TopNavigationDialog` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import TopNavigationDialog",
              "signature": "TopNavigationDialog(title='', parent=None, *, showButtons=True, yesText='确定', cancelText='取消')",
              "methods": "`setTitle`, `addSubInterface`, `removeInterface`, `setCurrentIndex`",
              "signals": "`currentChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "TopNavigationDialog example",
            "code": "from fluentkit import TopNavigationDialog\n\nwidget = TopNavigationDialog(parent=parent)\nwidget.show()",
            "images": [
              {
                "src": "assets/en/widgets/dialogs/TopNavigationDialog.png",
                "alt": "TopNavigationDialog screenshot",
                "caption": "TopNavigationDialog"
              }
            ]
          },
          {
            "id": "IndeterminateProgressRingDialog",
            "name": "IndeterminateProgressRingDialog",
            "origin": "custom",
            "summary": "A waiting dialog. Can be imported directly via `from fluentkit import IndeterminateProgressRingDialog` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import IndeterminateProgressRingDialog",
              "signature": "IndeterminateProgressRingDialog(title='Please wait', content='', parent=None, cancelable=True, ringSize=48)",
              "methods": "`setTitle`, `setContent`, `setCancelButtonVisible`, `setCancelButtonText`",
              "signals": "`canceled`"
            },
            "codeKind": "snippet",
            "codeTitle": "IndeterminateProgressRingDialog example",
            "code": "from fluentkit import IndeterminateProgressRingDialog\n\nwidget = IndeterminateProgressRingDialog(parent=parent)\nwidget.show()",
            "images": [
              {
                "src": "assets/en/widgets/dialogs/IndeterminateProgressRingDialog.png",
                "alt": "IndeterminateProgressRingDialog screenshot",
                "caption": "IndeterminateProgressRingDialog"
              }
            ]
          },
          {
            "id": "ShortcutPicker",
            "name": "ShortcutPicker",
            "origin": "custom",
            "summary": "A shortcut key picker. Can be imported directly via `from fluentkit import ShortcutPicker` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ShortcutPicker",
              "signature": "ShortcutPicker(shortcut='', parent=None, *, clearButtonVisible=True, requireModifier=False, validator=None)",
              "methods": "`setShortcut`, `setKeySequence`, `clear`, `startRecording`",
              "signals": "`shortcutChanged`, `keySequenceChanged`, `recordingChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ShortcutPicker example",
            "code": "from fluentkit import ShortcutPicker\n\nwidget = ShortcutPicker(\"Ctrl+K\")",
            "images": [
              {
                "src": "assets/en/widgets/dialogs/ShortcutPicker.png",
                "alt": "ShortcutPicker screenshot",
                "caption": "ShortcutPicker"
              }
            ]
          },
          {
            "id": "ShortcutDialog",
            "name": "ShortcutDialog",
            "origin": "custom",
            "summary": "A shortcut key dialog. Can be imported directly via `from fluentkit import ShortcutDialog` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ShortcutDialog",
              "signature": "ShortcutDialog(title='Set Shortcut', content='Press the key combination you want to assign.', shortcut='', parent=None, *, requireModifier=False, validator=None)",
              "methods": "`setShortcut`, `setKeySequence`, `clear`",
              "signals": "`shortcutChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ShortcutDialog example",
            "code": "from fluentkit import ShortcutDialog\n\nwidget = ShortcutDialog(parent=parent)\nwidget.show()",
            "images": [
              {
                "src": "assets/en/widgets/dialogs/ShortcutDialog.png",
                "alt": "ShortcutDialog screenshot",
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
    "title": "Settings Cards",
    "category": "Settings, Materials, and Media",
    "topGroup": "official",
    "module": "fluentkit.components.settings",
    "origin": "official",
    "lead": "Ready-to-use card groups for application settings pages, supporting direct binding to `qconfig` for automatic persistence.",
    "widgets": [
      {
        "id": "SettingCardGroup",
        "name": "SettingCardGroup / SettingCard Series",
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
            "src": "assets/en/official-settings.png",
            "alt": "Real render preview of a settings card group",
            "caption": "SettingCardGroup + Switch / ComboBox / Range SettingCard"
          }
        ],
        "summary": "The full family includes: `SettingCard`, `SwitchSettingCard`, `ComboBoxSettingCard`, `RangeSettingCard`, `PushSettingCard`, `PrimaryPushSettingCard`, `HyperlinkCard`, `ColorSettingCard`, `CustomColorSettingCard`, `OptionsSettingCard`, `FolderListSettingCard`, `ExpandSettingCard`, `ExpandGroupSettingCard`, `SimpleExpandGroupSettingCard`.",
        "api": {
          "importPath": "from fluentkit import SettingCardGroup, SettingCard, SwitchSettingCard, ComboBoxSettingCard, RangeSettingCard, PushSettingCard, PrimaryPushSettingCard, HyperlinkCard, ColorSettingCard, CustomColorSettingCard, OptionsSettingCard, FolderListSettingCard, ExpandSettingCard, ExpandGroupSettingCard, SimpleExpandGroupSettingCard, FluentIcon",
          "methods": "`group.addSettingCard(card)`, `group.addSettingCards(cards)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SettingCardGroup, SwitchSettingCard, FluentIcon\n\ngroup = SettingCardGroup(\"General\")\nauto_check = SwitchSettingCard(\n    icon=FluentIcon.UPDATE,\n    title=\"Check for updates on startup\",\n    content=\"Automatically fetch the latest compatible version information\"\n)\ngroup.addSettingCard(auto_check)"
      },
      {
        "id": "AcrylicComboBoxSettingCard",
        "name": "AcrylicComboBoxSettingCard",
        "origin": "official",
        "extraDep": "Submodule import",
        "summary": "A settings card using `AcrylicComboBox` to show an acrylic drop-down menu (inherits `SettingCard`); binds directly to `OptionsConfigItem` for config read/write.",
        "api": {
          "importPath": "from fluentkit.components.material import AcrylicComboBoxSettingCard",
          "signature": "AcrylicComboBoxSettingCard(configItem: OptionsConfigItem, icon, title, content=None, texts=None, parent=None)",
          "methods": "`setValue(value)`"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import FluentIcon, qconfig\nfrom fluentkit.components.material import AcrylicComboBoxSettingCard\n\ncard = AcrylicComboBoxSettingCard(\n    configItem=qconfig.themeMode,\n    icon=FluentIcon.BRUSH,\n    title=\"App theme\",\n    content=\"Choose light, dark, or follow system\",\n    texts=[\"Light\", \"Dark\", \"Follow system\"],\n)"
      },
      {
        "id": "MultiSelectionComboBoxSettingCard",
        "name": "MultiSelectionComboBoxSettingCard",
        "origin": "custom",
        "summary": "A multi-select combo box settings card. Can be imported directly via `from fluentkit import MultiSelectionComboBoxSettingCard` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import MultiSelectionComboBoxSettingCard",
          "signature": "MultiSelectionComboBoxSettingCard(configItem, icon, title, content=None, texts=None, options=None, parent=None)",
          "methods": "`setValue`",
          "signals": "`selectionChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "MultiSelectionComboBoxSettingCard example",
        "code": "from fluentkit import MultiSelectionComboBoxSettingCard, ConfigItem, FluentIcon\n\nconfig = ConfigItem(\"Demo\", \"Option\", [])\nwidget = MultiSelectionComboBoxSettingCard(config, FluentIcon.SETTING, \"Multi-select combo box settings card\", texts=[\"Design\", \"Development\"])",
        "images": [
          {
            "src": "assets/en/widgets/settings/MultiSelectionComboBoxSettingCard.png",
            "alt": "MultiSelectionComboBoxSettingCard screenshot",
            "caption": "MultiSelectionComboBoxSettingCard"
          }
        ]
      },
      {
        "id": "ShortcutSettingCard",
        "name": "ShortcutSettingCard",
        "origin": "custom",
        "summary": "A shortcut key settings card. Can be imported directly via `from fluentkit import ShortcutSettingCard` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import ShortcutSettingCard",
          "signature": "ShortcutSettingCard(configItem, icon, title, content=None, defaultShortcut=None, parent=None, *, requireModifier=False)",
          "methods": "`setValue`, `resetToDefault`",
          "signals": "`shortcutChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "ShortcutSettingCard example",
        "code": "from fluentkit import ShortcutSettingCard, ConfigItem, FluentIcon\n\nconfig = ConfigItem(\"Demo\", \"Option\", \"Ctrl+K\")\nwidget = ShortcutSettingCard(config, FluentIcon.SETTING, \"Shortcut settings card\")",
        "images": [
          {
            "src": "assets/en/widgets/settings/ShortcutSettingCard.png",
            "alt": "ShortcutSettingCard screenshot",
            "caption": "ShortcutSettingCard"
          }
        ]
      },
      {
        "id": "ColorPaletteSettingCard",
        "name": "ColorPaletteSettingCard",
        "origin": "custom",
        "summary": "A drop-down color palette settings card. Can be imported directly via `from fluentkit import ColorPaletteSettingCard` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import ColorPaletteSettingCard",
          "signature": "ColorPaletteSettingCard(configItem, icon, title, content=None, parent=None)",
          "methods": "`setValue`",
          "signals": "`colorChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "ColorPaletteSettingCard example",
        "code": "from fluentkit import ColorPaletteSettingCard, ColorConfigItem, FluentIcon\n\nconfig = ColorConfigItem(\"Demo\", \"Option\", \"#0078d4\")\nwidget = ColorPaletteSettingCard(config, FluentIcon.SETTING, \"Drop-down color palette settings card\")",
        "images": [
          {
            "src": "assets/en/widgets/settings/ColorPaletteSettingCard.png",
            "alt": "ColorPaletteSettingCard screenshot",
            "caption": "ColorPaletteSettingCard"
          }
        ]
      },
      {
        "id": "CustomColorPaletteSettingCard",
        "name": "CustomColorPaletteSettingCard",
        "origin": "custom",
        "summary": "A custom drop-down color palette settings card. Can be imported directly via `from fluentkit import CustomColorPaletteSettingCard` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import CustomColorPaletteSettingCard",
          "signature": "CustomColorPaletteSettingCard(configItem, icon, title, content=None, paletteColors=None, customColors=None, enableAlpha=False, showResetButton=True, parent=None)",
          "methods": "`setPaletteColors`, `setCustomColors`, `resetToDefault`, `setValue`",
          "signals": "`colorChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomColorPaletteSettingCard example",
        "code": "from fluentkit import CustomColorPaletteSettingCard, ColorConfigItem, FluentIcon\n\nconfig = ColorConfigItem(\"Demo\", \"Option\", \"#0078d4\")\nwidget = CustomColorPaletteSettingCard(config, FluentIcon.SETTING, \"Custom drop-down color palette settings card\")",
        "images": [
          {
            "src": "assets/en/widgets/settings/CustomColorPaletteSettingCard.png",
            "alt": "CustomColorPaletteSettingCard screenshot",
            "caption": "CustomColorPaletteSettingCard"
          }
        ]
      },
      {
        "id": "ColorPickerSettingCard",
        "name": "ColorPickerSettingCard",
        "origin": "custom",
        "summary": "A drop-down color picker settings card. Can be imported directly via `from fluentkit import ColorPickerSettingCard` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import ColorPickerSettingCard",
          "signature": "ColorPickerSettingCard(configItem, icon, title, content=None, parent=None, enableAlpha=False)",
          "methods": "`setValue`",
          "signals": "`colorChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "ColorPickerSettingCard example",
        "code": "from fluentkit import ColorPickerSettingCard, ColorConfigItem, FluentIcon\n\nconfig = ColorConfigItem(\"Demo\", \"Option\", \"#0078d4\")\nwidget = ColorPickerSettingCard(config, FluentIcon.SETTING, \"Drop-down color picker settings card\")",
        "images": [
          {
            "src": "assets/en/widgets/settings/ColorPickerSettingCard.png",
            "alt": "ColorPickerSettingCard screenshot",
            "caption": "ColorPickerSettingCard"
          }
        ]
      },
      {
        "id": "CustomColorPickerSettingCard",
        "name": "CustomColorPickerSettingCard",
        "origin": "custom",
        "summary": "A custom drop-down color picker settings card. Can be imported directly via `from fluentkit import CustomColorPickerSettingCard` (included in Liber Gallery interactive previews and regression tests).",
        "api": {
          "importPath": "from fluentkit import CustomColorPickerSettingCard",
          "signature": "CustomColorPickerSettingCard(configItem, icon, title, content=None, customColors=None, enableAlpha=True, showResetButton=True, parent=None)",
          "methods": "`setCustomColors`, `resetToDefault`, `setValue`",
          "signals": "`colorChanged`"
        },
        "codeKind": "snippet",
        "codeTitle": "CustomColorPickerSettingCard example",
        "code": "from fluentkit import CustomColorPickerSettingCard, ColorConfigItem, FluentIcon\n\nconfig = ColorConfigItem(\"Demo\", \"Option\", \"#0078d4\")\nwidget = CustomColorPickerSettingCard(config, FluentIcon.SETTING, \"Custom drop-down color picker settings card\")",
        "images": [
          {
            "src": "assets/en/widgets/settings/CustomColorPickerSettingCard.png",
            "alt": "CustomColorPickerSettingCard screenshot",
            "caption": "CustomColorPickerSettingCard"
          }
        ]
      },
      {
        "id": "ColorPickerButton",
        "name": "ColorPickerButton",
        "origin": "official",
        "summary": "The built-in color picker button of the `ColorSettingCard` settings card; clicking it opens a `ColorDialog` to choose a color (different from the multi-purpose extended `ColorButton` under `dialog_box`).",
        "api": {
          "importPath": "from fluentkit import ColorPickerButton",
          "signature": "ColorPickerButton(color, title, parent=None, enableAlpha=False)",
          "methods": "`setColor(color)`",
          "signals": "`colorChanged(QColor)`"
        },
        "codeKind": "snippet",
        "code": "from PySide6.QtGui import QColor\nfrom fluentkit import ColorPickerButton\n\nbtn = ColorPickerButton(QColor(\"#009faa\"), \"Choose theme color\", enableAlpha=True)\nbtn.colorChanged.connect(lambda c: print(c.name()))"
      }
    ]
  },
  {
    "id": "material-media",
    "title": "Acrylic and Multimedia",
    "category": "Settings, Materials, and Media",
    "topGroup": "official",
    "module": "fluentkit.components.material / fluentkit.multimedia",
    "origin": "official",
    "extraDep": "Not a top-level export / some require [full]",
    "lead": "These two subpackages are not auto-exported from the top-level `fluentkit` by default; import them explicitly from the subpackages. The acrylic menu variants and multimedia base classes reference is at the end.",
    "widgetGroups": [
      {
        "title": "Core acrylic and multimedia widgets",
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
            "extraDep": "AcrylicLabel requires [full]",
            "images": [
              {
                "src": "assets/en/material-media-preview.png",
                "alt": "Preview of acrylic inputs and a multimedia control bar",
                "caption": "Top: AcrylicLineEdit / AcrylicComboBox; bottom: SimpleMediaPlayBar"
              }
            ],
            "summary": "`components.material` provides `AcrylicMenu`, `AcrylicLineEdit`, `AcrylicSearchLineEdit`, `AcrylicComboBox`, `AcrylicEditableComboBox`, `AcrylicFlyout`, `AcrylicToolTip`, and more. `AcrylicLabel` lives in `fluentkit.components.widgets.acrylic_label` and depends on `scipy`/`pillow`/`colorthief`.",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicMenu, AcrylicLineEdit, AcrylicSearchLineEdit, AcrylicComboBox, AcrylicEditableComboBox, AcrylicFlyout, AcrylicToolTip"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.material import AcrylicMenu\nfrom fluentkit import Action, FluentIcon\n\n# window is the parent QWidget\nmenu = AcrylicMenu(parent=window)\nmenu.addAction(Action(FluentIcon.SYNC, \"Refresh\"))"
          },
          {
            "id": "AcrylicBrush",
            "name": "AcrylicBrush",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The core acrylic effect brush (supports DPR clipping, async blur, and bounded caching); can grab the background in any `QWidget.paintEvent()` and paint a translucent frosted-glass texture with noise overlay.",
            "api": {
              "importPath": "from fluentkit.components.widgets.acrylic_label import AcrylicBrush",
              "signature": "AcrylicBrush(device: QWidget, blurRadius: int, tintColor=QColor(242, 242, 242, 150), luminosityColor=QColor(255, 255, 255, 10), noiseOpacity=0.03)",
              "methods": "`setBlurRadius(radius)`, `setTintColor(color)`, `setLuminosityColor(color)`, `setClipPath(path)`, `setImage(image)`, `grabImage(rect, host=None, asyncBlur=True)`, `paint(painter=None)`, `isAvailable()`, `invalidateCache()`, `dispose()`, `waitForBlur(timeoutMs=2000)`"
            },
            "notes": [
              "The same implementation can also be imported via `from fluentkit.components.material import AcrylicBrush`.",
              "When the blur backend is unavailable or the material policy disables popup effects, it automatically falls back to a solid-color surface to avoid paint crashes."
            ],
            "codeKind": "snippet",
            "code": "from PySide6.QtGui import QColor, QPainter\nfrom PySide6.QtWidgets import QWidget\nfrom fluentkit.components.widgets.acrylic_label import AcrylicBrush\n\nclass FrostedPanel(QWidget):\n    def __init__(self, parent=None):\n        super().__init__(parent)\n        self.brush = AcrylicBrush(\n            self, blurRadius=25, tintColor=QColor(255, 255, 255, 160)\n        )\n\n    def paintEvent(self, e):\n        painter = QPainter(self)\n        self.brush.paint(painter)\n        super().paintEvent(e)"
          },
          {
            "id": "AcrylicWidget",
            "name": "AcrylicWidget",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "An acrylic mixin base class with a built-in `self.acrylicBrush = AcrylicBrush(self, 30)` that automatically adapts to light/dark themes and popup material policy in `paintEvent`. Override `acrylicClipPath()` to customize the rounded clipping region.",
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
                "src": "assets/en/material-media-preview.png",
                "alt": "SimpleMediaPlayBar preview",
                "caption": "Shared image: the bottom is the SimpleMediaPlayBar playback control bar"
              }
            ],
            "summary": "Audio and video playback components based on `QtMultimedia`.",
            "api": {
              "importPath": "from fluentkit.multimedia import MediaPlayer, VideoWidget, StandardMediaPlayBar, SimpleMediaPlayBar"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.multimedia import VideoWidget, StandardMediaPlayBar, SimpleMediaPlayBar\n\nvideo = VideoWidget()\nbar_std = StandardMediaPlayBar()\nbar_simple = SimpleMediaPlayBar()"
          }
        ]
      },
      {
        "title": "Subclasses and base class reference",
        "widgets": [
          {
            "id": "AcrylicCheckableMenu",
            "name": "AcrylicCheckableMenu",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "An acrylic checkable menu (multiple-inherits `AcrylicMenuBase` and `CheckableMenu`), supporting check or radio indicators.",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicCheckableMenu",
              "signature": "AcrylicCheckableMenu(title='', parent=None, indicatorType=MenuIndicatorType.CHECK)",
              "methods": "`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import Action, MenuIndicatorType\nfrom fluentkit.components.material import AcrylicCheckableMenu\n\nmenu = AcrylicCheckableMenu(indicatorType=MenuIndicatorType.CHECK)\nact = Action(\"Enable auto-save\", checkable=True)\nmenu.addAction(act)"
          },
          {
            "id": "AcrylicSystemTrayMenu",
            "name": "AcrylicSystemTrayMenu",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "An acrylic rounded menu for system trays (inherits `AcrylicMenu`).",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicSystemTrayMenu",
              "signature": "AcrylicSystemTrayMenu(title='', parent=None)",
              "methods": "Inherits `AcrylicMenu` and `RoundMenu` methods"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import Action\nfrom fluentkit.components.material import AcrylicSystemTrayMenu\n\ntray_menu = AcrylicSystemTrayMenu()\ntray_menu.addAction(Action(\"Show main window\"))"
          },
          {
            "id": "AcrylicCheckableSystemTrayMenu",
            "name": "AcrylicCheckableSystemTrayMenu",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "A system tray acrylic menu supporting a selected-state indicator (inherits `AcrylicCheckableMenu`).",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicCheckableSystemTrayMenu",
              "signature": "AcrylicCheckableSystemTrayMenu(title='', parent=None, indicatorType=MenuIndicatorType.CHECK)",
              "methods": "Inherits `AcrylicCheckableMenu` methods"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import Action\nfrom fluentkit.components.material import AcrylicCheckableSystemTrayMenu\n\nmenu = AcrylicCheckableSystemTrayMenu()\nmenu.addAction(Action(\"Mute\", checkable=True))"
          },
          {
            "id": "AcrylicCompleterMenu",
            "name": "AcrylicCompleterMenu",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The acrylic auto-complete menu for `AcrylicLineEdit` (multiple-inherits `AcrylicMenuBase` and `CompleterMenu`).",
            "api": {
              "importPath": "from fluentkit.components.material.acrylic_menu import AcrylicCompleterMenu",
              "signature": "AcrylicCompleterMenu(lineEdit: LineEdit)",
              "methods": "`setItems(items)`, `exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.components.material import AcrylicLineEdit\nfrom fluentkit.components.material.acrylic_menu import AcrylicCompleterMenu\n\nedit = AcrylicLineEdit()\ncompleter = AcrylicCompleterMenu(edit)\ncompleter.setItems([\"Mica\", \"Acrylic\", \"Solid\"])"
          },
          {
            "id": "AcrylicLineEditMenu",
            "name": "AcrylicLineEditMenu",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The acrylic context menu for single-line input boxes (multiple-inherits `AcrylicMenuBase` and `LineEditMenu`).",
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
            "extraDep": "Submodule import",
            "summary": "An abstract media player base class (inherits `QObject`) unifying playback state, position, playback rate, volume, and video output signals and methods.",
            "api": {
              "importPath": "from fluentkit.multimedia import MediaPlayerBase",
              "signature": "MediaPlayerBase(parent=None)",
              "methods": "`play()`, `pause()`, `stop()`, `isPlaying()`, `setSource(url)`, `setPosition(pos)`, `setVolume(volume)`, `setMuted(isMuted)`, `setPlaybackRate(rate)`, `setVideoOutput(output)`",
              "signals": "`mediaStatusChanged`, `playbackRateChanged`, `positionChanged`, `durationChanged`, `sourceChanged`, `volumeChanged`, `mutedChanged`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.multimedia import MediaPlayerBase\n\nclass CustomPlayer(MediaPlayerBase):\n    pass"
          },
          {
            "id": "MediaPlayBarBase",
            "name": "MediaPlayBarBase",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The media playback control bar base class (inherits `QWidget`); both `SimpleMediaPlayBar` and `StandardMediaPlayBar` inherit from it and bind to `MediaPlayerBase`.",
            "api": {
              "importPath": "from fluentkit.multimedia.media_play_bar import MediaPlayBarBase",
              "signature": "MediaPlayBarBase(parent=None)",
              "methods": "`setMediaPlayer(player)`, `fadeIn()`, `fadeOut()`, `play()`, `pause()`, `stop()`, `togglePlayState()`, `setVolume(volume)`, `setPosition(position)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.multimedia.media_play_bar import MediaPlayBarBase\n\nclass CustomPlayBar(MediaPlayBarBase):\n    def __init__(self, parent=None):\n        super().__init__(parent)"
          },
          {
            "id": "MediaPlayBarButton",
            "name": "MediaPlayBarButton",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The transparent tool button used inside playback bars (inherits `TransparentToolButton`), unifying the look of play/pause/volume icon buttons.",
            "api": {
              "importPath": "from fluentkit.multimedia import MediaPlayBarButton",
              "signature": "MediaPlayBarButton(parent=None)",
              "methods": "Inherits `TransparentToolButton` methods"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import FluentIcon\nfrom fluentkit.multimedia import MediaPlayBarButton\n\nbtn = MediaPlayBarButton()\nbtn.setIcon(FluentIcon.PLAY)"
          },
          {
            "id": "VolumeView",
            "name": "VolumeView",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The volume adjustment popup view (inherits `FlyoutViewBase`), with a built-in mute button and volume slider, used with the playback bar's `Flyout`.",
            "api": {
              "importPath": "from fluentkit.multimedia.media_play_bar import VolumeView",
              "signature": "VolumeView(parent=None)",
              "methods": "`setMuted(isMute)`, `setVolume(volume)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit.multimedia.media_play_bar import VolumeView\n\nvol = VolumeView()\nvol.setVolume(60)"
          },
          {
            "id": "GraphicsVideoItem",
            "name": "GraphicsVideoItem",
            "origin": "official",
            "extraDep": "Submodule import",
            "summary": "The video graphics item used internally by `VideoWidget` (inherits `QGraphicsVideoItem`); overrides `paint()` to work with Fluent rounded corners and render control.",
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
            "extraDep": "Not a top-level export",
            "summary": "The acrylic flyout view base class and standard implementation, the acrylic line edit base class, and a tooltip event filter supporting acrylic backgrounds (located in `fluentkit.components.material`).",
            "api": {
              "importPath": "from fluentkit.components.material import AcrylicFlyoutView, AcrylicFlyoutViewBase, AcrylicLineEditBase, AcrylicToolTipFilter",
              "signature": "AcrylicToolTipFilter(parent, showDelay=300, position=ToolTipPosition.TOP)",
              "methods": "`AcrylicFlyoutView.acrylicClipPath()`, `paintEvent(e)`; `AcrylicLineEditBase.setCompleter(c)`, `contextMenuEvent(e)`"
            },
            "codeKind": "snippet",
            "code": "from fluentkit import PushButton\nfrom fluentkit.components.material import AcrylicFlyoutView, AcrylicToolTipFilter\n\nbtn = PushButton(\"Hover tooltip\")\nbtn.installEventFilter(AcrylicToolTipFilter(btn, showDelay=250))\nview = AcrylicFlyoutView(title=\"Notice\", content=\"Acrylic flyout view\")"
          }
        ]
      },
      {
        "title": "Extended widgets (PRO parity)",
        "widgets": [
          {
            "id": "AvatarPicker",
            "name": "AvatarPicker",
            "origin": "custom",
            "summary": "An avatar picker. Can be imported directly via `from fluentkit import AvatarPicker` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import AvatarPicker",
              "signature": "AvatarPicker(parent=None, *, size=96, shape=CropShape.CIRCLE, placeholder_text='')",
              "methods": "`setAvatarSize`, `setShape`, `setPlaceholderText`, `setAutoCropOnSelect`",
              "signals": "`avatarChanged`, `fileSelected`, `cleared`"
            },
            "codeKind": "snippet",
            "codeTitle": "AvatarPicker example",
            "code": "from fluentkit import AvatarPicker\n\nwidget = AvatarPicker()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/AvatarPicker.png",
                "alt": "AvatarPicker screenshot",
                "caption": "AvatarPicker"
              }
            ]
          },
          {
            "id": "ImageCropper",
            "name": "ImageCropper",
            "origin": "custom",
            "summary": "An image cropper. Can be imported directly via `from fluentkit import ImageCropper` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ImageCropper",
              "signature": "ImageCropper(parent=None, *, shape=CropShape.RECTANGLE)",
              "methods": "`setImage`, `cropShape`, `setCropShape`, `setCornerRadius`",
              "signals": "`cropRectChanged`, `cropShapeChanged`, `imageChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ImageCropper example",
            "code": "from fluentkit import ImageCropper\n\nwidget = ImageCropper()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/ImageCropper.png",
                "alt": "ImageCropper screenshot",
                "caption": "ImageCropper"
              }
            ]
          },
          {
            "id": "ImageComparisonSlider",
            "name": "ImageComparisonSlider",
            "origin": "custom",
            "summary": "An image comparison slider. Can be imported directly via `from fluentkit import ImageComparisonSlider` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ImageComparisonSlider",
              "signature": "ImageComparisonSlider(parent=None, *, orientation=Qt.Horizontal, split_position=0.5)",
              "methods": "`setBeforeImage`, `setAfterImage`, `setSplitPosition`, `setOrientation`",
              "signals": "`splitPositionChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ImageComparisonSlider example",
            "code": "from fluentkit import ImageComparisonSlider\n\nwidget = ImageComparisonSlider()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/ImageComparisonSlider.png",
                "alt": "ImageComparisonSlider screenshot",
                "caption": "ImageComparisonSlider"
              }
            ]
          },
          {
            "id": "ImageMagnifierWidget",
            "name": "ImageMagnifierWidget",
            "origin": "custom",
            "summary": "An image magnifier widget. Can be imported directly via `from fluentkit import ImageMagnifierWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ImageMagnifierWidget",
              "signature": "ImageMagnifierWidget(parent=None, *, zoom_factor=2.0, lens_radius=56.0)",
              "methods": "`setImage`, `setZoomFactor`, `setLensRadius`, `setLensShape`",
              "signals": "`zoomFactorChanged`, `lensPositionChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ImageMagnifierWidget example",
            "code": "from fluentkit import ImageMagnifierWidget\n\nwidget = ImageMagnifierWidget()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/ImageMagnifierWidget.png",
                "alt": "ImageMagnifierWidget screenshot",
                "caption": "ImageMagnifierWidget"
              }
            ]
          },
          {
            "id": "TextWatermarkWidget",
            "name": "TextWatermarkWidget",
            "origin": "custom",
            "summary": "A text watermark widget. Can be imported directly via `from fluentkit import TextWatermarkWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import TextWatermarkWidget",
              "signature": "TextWatermarkWidget(text='WATERMARK', parent=None)",
              "methods": "`setText`, `setWatermarkFont`, `setColor`, `setImage`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "TextWatermarkWidget example",
            "code": "from fluentkit import TextWatermarkWidget\n\nwidget = TextWatermarkWidget()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/TextWatermarkWidget.png",
                "alt": "TextWatermarkWidget screenshot",
                "caption": "TextWatermarkWidget"
              }
            ]
          },
          {
            "id": "ImageWatermarkWidget",
            "name": "ImageWatermarkWidget",
            "origin": "custom",
            "summary": "An image watermark widget. Can be imported directly via `from fluentkit import ImageWatermarkWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import ImageWatermarkWidget",
              "signature": "ImageWatermarkWidget(parent=None, *, watermark=None)",
              "methods": "`setWatermarkImage`, `setWatermarkScale`, `setImage`, `setOpacity`",
              "signals": "`objectNameChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "ImageWatermarkWidget example",
            "code": "from fluentkit import ImageWatermarkWidget\n\nwidget = ImageWatermarkWidget()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/ImageWatermarkWidget.png",
                "alt": "ImageWatermarkWidget screenshot",
                "caption": "ImageWatermarkWidget"
              }
            ]
          },
          {
            "id": "AudiowaveformWidget",
            "name": "AudiowaveformWidget",
            "origin": "custom",
            "summary": "An audio waveform widget. Can be imported directly via `from fluentkit import AudiowaveformWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import AudiowaveformWidget",
              "signature": "AudiowaveformWidget(parent=None, *, samples=None, style='bars')",
              "methods": "`setSamples`, `clearSamples`, `setAutoScale`, `setSampleRange`",
              "signals": "`progressChanged`, `seekRequested`, `samplesChanged`"
            },
            "codeKind": "snippet",
            "codeTitle": "AudiowaveformWidget example",
            "code": "from fluentkit import AudiowaveformWidget\n\nwidget = AudiowaveformWidget()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/AudiowaveformWidget.png",
                "alt": "AudiowaveformWidget screenshot",
                "caption": "AudiowaveformWidget"
              }
            ]
          },
          {
            "id": "DropSingleFileWidget",
            "name": "DropSingleFileWidget",
            "origin": "custom",
            "summary": "A single-file drag-and-drop widget. Can be imported directly via `from fluentkit import DropSingleFileWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import DropSingleFileWidget",
              "signature": "DropSingleFileWidget(parent=None, *, title=None, description=None, allowed_extensions=None, file_filter='')",
              "methods": "`setAllowedExtensions`, `setFileFilter`, `setFilePath`, `setTitle`",
              "signals": "`fileSelected`, `pathChanged`, `rejected`"
            },
            "codeKind": "snippet",
            "codeTitle": "DropSingleFileWidget example",
            "code": "from fluentkit import DropSingleFileWidget\n\nwidget = DropSingleFileWidget()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/DropSingleFileWidget.png",
                "alt": "DropSingleFileWidget screenshot",
                "caption": "DropSingleFileWidget"
              }
            ]
          },
          {
            "id": "DropMultiFilesWidget",
            "name": "DropMultiFilesWidget",
            "origin": "custom",
            "summary": "A multi-file drag-and-drop widget. Can be imported directly via `from fluentkit import DropMultiFilesWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import DropMultiFilesWidget",
              "signature": "DropMultiFilesWidget(parent=None, *, title=None, description=None, allowed_extensions=None, file_filter='', max_files=0, append_mode=True)",
              "methods": "`setAllowedExtensions`, `setFileFilter`, `setMaxItems`, `setAppendMode`",
              "signals": "`filesSelected`, `pathsChanged`, `rejected`"
            },
            "codeKind": "snippet",
            "codeTitle": "DropMultiFilesWidget example",
            "code": "from fluentkit import DropMultiFilesWidget\n\nwidget = DropMultiFilesWidget()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/DropMultiFilesWidget.png",
                "alt": "DropMultiFilesWidget screenshot",
                "caption": "DropMultiFilesWidget"
              }
            ]
          },
          {
            "id": "DropSingleFolderWidget",
            "name": "DropSingleFolderWidget",
            "origin": "custom",
            "summary": "A single-folder drag-and-drop widget. Can be imported directly via `from fluentkit import DropSingleFolderWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import DropSingleFolderWidget",
              "signature": "DropSingleFolderWidget(parent=None, *, title=None, description=None)",
              "methods": "`setFolderPath`, `setTitle`, `setDescription`, `setButtonText`",
              "signals": "`folderSelected`, `pathChanged`, `rejected`"
            },
            "codeKind": "snippet",
            "codeTitle": "DropSingleFolderWidget example",
            "code": "from fluentkit import DropSingleFolderWidget\n\nwidget = DropSingleFolderWidget()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/DropSingleFolderWidget.png",
                "alt": "DropSingleFolderWidget screenshot",
                "caption": "DropSingleFolderWidget"
              }
            ]
          },
          {
            "id": "DropMultiFoldersWidget",
            "name": "DropMultiFoldersWidget",
            "origin": "custom",
            "summary": "A multi-folder drag-and-drop widget. Can be imported directly via `from fluentkit import DropMultiFoldersWidget` (included in Liber Gallery interactive previews and regression tests).",
            "api": {
              "importPath": "from fluentkit import DropMultiFoldersWidget",
              "signature": "DropMultiFoldersWidget(parent=None, *, title=None, description=None, max_folders=0, append_mode=True)",
              "methods": "`setMaxItems`, `setAppendMode`, `setFolderPaths`, `addFolderPaths`",
              "signals": "`foldersSelected`, `pathsChanged`, `rejected`"
            },
            "codeKind": "snippet",
            "codeTitle": "DropMultiFoldersWidget example",
            "code": "from fluentkit import DropMultiFoldersWidget\n\nwidget = DropMultiFoldersWidget()",
            "images": [
              {
                "src": "assets/en/widgets/material-media/DropMultiFoldersWidget.png",
                "alt": "DropMultiFoldersWidget screenshot",
                "caption": "DropMultiFoldersWidget"
              }
            ]
          }
        ]
      }
    ],
    "callout": {
      "type": "info",
      "text": "The official Gallery aggregate demo entry `official-material` corresponds to `examples.gallery.app.view.material_interface.MaterialInterface`."
    },
    "keywords": "MaterialInterface official-material material effects"
  },
  {
    "id": "common-utils",
    "title": "Theme, Config, and Routing",
    "category": "General and Extended Icons",
    "topGroup": "official",
    "module": "fluentkit.common",
    "origin": "official",
    "lead": "Provides global config persistence, theme switching and system light/dark monitoring, page routing, and i18n translation (non-visual APIs). For detailed guides, see [Icon Guide](#/icon), [Theme and Styles](#/theme), [QConfig Configuration](#/config), and [Internationalization and Translation](#/i18n).",
    "widgets": [
      {
        "id": "ThemeAndConfig",
        "name": "setTheme / setThemeColor / qconfig / FluentTranslator",
        "origin": "official",
        "summary": "Globally controls the theme and primary accent color, and works with `SystemThemeListener` to follow dynamic system theme changes; `qconfig` provides JSON config read/write and validators (`BoolValidator`, `OptionsValidator`, `RangeValidator`).",
        "api": {
          "importPath": "from fluentkit import setTheme, toggleTheme, setThemeColor, Theme, SystemThemeListener, FluentTranslator, qconfig, qrouter"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import (\n    setTheme, setThemeColor, Theme,\n    SystemThemeListener, FluentTranslator\n)\n\n# app is the QApplication, window is the main window instance\nsetTheme(Theme.AUTO)\nsetThemeColor(\"#009faa\")\ntranslator = FluentTranslator()\napp.installTranslator(translator)\n\nlistener = SystemThemeListener(window)\nlistener.start()"
      },
      {
        "id": "WindowMaterialAPIs",
        "name": "Fluent Window Material and Surface Resolver API",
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
        "extraDep": "Not a top-level export",
        "summary": "A unified native window material controller and widget surface resolver system introduced in `1.11.3.post3`, supporting `solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast` modes, the seven surface roles `BASE` / `NAV` / `CONTENT` / `CARD` / `INPUT` / `POPUP` / `DATA`, and the states `NORMAL` / `HOVER` / `PRESSED` / `FOCUS` / `SELECTED` / `DISABLED` / `ERROR`.",
        "api": {
          "importPath": "from fluentkit.common.material_policy import MaterialMode, MaterialPolicy, MaterialDecision, MaterialEnvironment, SystemConstraints, WindowEffect, normalize_material_mode, probe_environment, probe_system_constraints\nfrom fluentkit.common.material_surface import SurfaceRole, SurfaceState, SurfaceSpec, VALID_MATERIALS, TRANSLUCENT_MATERIALS, effective_material, is_high_contrast, is_translucent_material, effects_allowed, set_surface_material_override, surface_spec, surface_color, surface_border_color, control_state_spec, paint_focus_ring, has_user_custom_qss, subscribe_material_surface, unsubscribe_material_surface, clear_surface_cache, surface_cache_stats\nfrom fluentkit.window.material_controller import WindowMaterialController, MaterialCapabilities, WindowMaterialApplyResult, active_controllers, apply_native_backdrop, controller_for, forget_native_hwnd, has_native_backdrop_api"
        },
        "codeKind": "snippet",
        "code": "from fluentkit.common.material_surface import (\n    SurfaceRole, SurfaceState, control_state_spec, effective_material, is_high_contrast\n)\n\nmode = effective_material(widget)\nspec = control_state_spec(widget, SurfaceRole.CARD, SurfaceState.NORMAL)\nprint(mode, is_high_contrast(widget), spec.background.name())",
        "notes": [
          "Gallery acceptance page entry: `drawer-window/window-material`, corresponding to `examples.liber_gallery.pages.window_material_page.WindowMaterialPage(parent=None, *, controller_factory=None, surface_resolver=None, effects_checker=None)`."
        ],
        "images": [
          {
            "src": "assets/en/widgets/common-utils/WindowMaterialAPIs.png",
            "alt": "Fluent Window Material and Surface Resolver API screenshot",
            "caption": "Fluent Window Material and Surface Resolver API"
          }
        ]
      },
      {
        "id": "DesignTokensAndStyleHelpers",
        "name": "Design Tokens, Stylesheets, and Helper Utilities Full API",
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
        "summary": "M2/M13 design token manager (semantic colors, dimensions, three density levels, motion durations, per-widget overrides), theme color enums, stylesheet rendering, font/text wrapping, config validation and serialization, and SVG drawing helper APIs.",
        "api": {
          "importPath": "from fluentkit import DesignTokensManager, SemanticColor, MotionToken, MOTION_DURATIONS, DENSITY_METRICS, semanticColor, designMetrics, designMetric, motionDuration, isReducedMotion, colorToQss, setSemanticColorOverride, clearSemanticColorOverride, setMetricOverride, clearMetricOverride, setMotionDurationOverride, clearMotionDurationOverride, setWidgetDensity, setWidgetReducedMotion, setWidgetSemanticColor, setWidgetMetric, setWidgetMotionDuration, clearWidgetDesignOverrides, widgetDensity, widgetReducedMotion\nfrom fluentkit import ThemeColor, FluentThemeColor, FluentSystemColor, ConfigSerializer, ConfigValidator, StyleSheetBase, StyleSheetCompose, getStyleSheet, applyThemeColor, renderQss, fontStyleSheet, TextWrap, exceptionHandler, getIconColor, drawSvgIcon, drawIcon, writeSvg"
        },
        "codeKind": "snippet",
        "code": "from fluentkit import SemanticColor, MotionToken, semanticColor, motionDuration, setWidgetDensity, DensityMode\n\naccent = semanticColor(SemanticColor.ACCENT)\ndur_ms = motionDuration(MotionToken.FAST)\nsetWidgetDensity(panel, DensityMode.COMPACT)",
        "images": [
          {
            "src": "assets/en/widgets/common-utils/DesignTokensAndStyleHelpers.png",
            "alt": "Design Tokens, Stylesheets, and Helper Utilities Full API screenshot",
            "caption": "Design Tokens, Stylesheets, and Helper Utilities Full API"
          }
        ]
      }
    ]
  }
];
