window.DOCS_OFFICIAL = [
  {
    id: 'buttons',
    title: '按钮',
    category: '基本输入',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.button',
    importHint: 'from qfluentwidgets import PushButton, PrimaryPushButton, ...',
    origin: 'official',
    lead: '提供全部面向用户的按钮变体（对应 `button.py` 的 26 个导出，其中 `ToggleButton` 与 `SplitWidgetBase` 为内部基类）。每个常用控件均可由类名锚点直达并查看对应预览图。',
    widgetGroups: [
      {
        title: '普通按钮',
        widgets: [
          {
            id: 'PushButton',
            name: 'PushButton',
            origin: 'official',
            images: [{ src: 'assets/btn-push.png', alt: 'PushButton 文字与带图标样式', caption: 'PushButton：无图标 / 带图标' }],
            summary: '用于显示文本（可选前置图标）的标准 Fluent 按钮，接口兼容 `QPushButton`。',
            difference: '相比 `PrimaryPushButton` 视觉权重更低，适合次要操作；纯图标场景请使用 `ToolButton`。',
            api: {
              importPath: 'from qfluentwidgets import PushButton, FluentIcon',
              signature: 'PushButton(icon, text, parent=None) | PushButton(text, parent=None)',
              methods: '`setIcon(icon)`、`setText(text)`、`setIconSize(size)`',
              signals: '继承 `QPushButton.clicked`',
              scenes: '对话框次要按钮、表单辅助操作'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import PushButton, FluentIcon

btn_text = PushButton("Standard push button")
btn_icon = PushButton(FluentIcon.FOLDER, "With icon")`
          },
          {
            id: 'ToolButton',
            name: 'ToolButton',
            origin: 'official',
            images: [{ src: 'assets/btn-tool.png', alt: 'ToolButton 纯图标按钮', caption: 'ToolButton：纯图标紧凑按钮' }],
            summary: '仅显示图标的紧凑型按钮，适合工具栏、卡片右上角或表格操作列。',
            difference: '默认不显示文字，宽高更小；突出核心动作请改用 `PrimaryToolButton`。',
            api: {
              importPath: 'from qfluentwidgets import ToolButton, FluentIcon',
              signature: 'ToolButton(icon, parent=None)',
              methods: '`setIcon(icon)`、`setIconSize(QSize)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import ToolButton, FluentIcon

btn = ToolButton(FluentIcon.SETTING)`
          },
          {
            id: 'PrimaryPushButton',
            name: 'PrimaryPushButton',
            origin: 'official',
            images: [{ src: 'assets/btn-primary-push.png', alt: 'PrimaryPushButton 主题强调色按钮', caption: 'PrimaryPushButton：强调色主操作按钮' }],
            summary: '使用主题强调色填充的主操作按钮，自动跟随 `setThemeColor()` 联动。',
            difference: '同一操作区通常只放 1 个主按钮，用于引导核心操作（提交、保存、运行）。',
            api: {
              importPath: 'from qfluentwidgets import PrimaryPushButton, FluentIcon',
              signature: 'PrimaryPushButton(icon, text, parent=None) | PrimaryPushButton(text, parent=None)'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import PrimaryPushButton, FluentIcon

btn = PrimaryPushButton(FluentIcon.UPDATE, "Accent button with icon")`
          },
          {
            id: 'PrimaryToolButton',
            name: 'PrimaryToolButton',
            origin: 'official',
            images: [{ src: 'assets/btn-primary-tool.png', alt: 'PrimaryToolButton 强调色纯图标按钮', caption: 'PrimaryToolButton：强调色纯图标按钮' }],
            summary: '只用于显示图标的强调色按钮，使用方式与 `QToolButton` 相同，当你想突出某项图标操作时使用。',
            api: {
              importPath: 'from qfluentwidgets import PrimaryToolButton, FluentIcon',
              signature: 'PrimaryToolButton(icon, parent=None)'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtGui import QIcon
from qfluentwidgets import PrimaryToolButton, FluentIcon

b1 = PrimaryToolButton(FluentIcon.SETTING)
b2 = PrimaryToolButton(QIcon("/path/to/icon.png"))`
          },
          {
            id: 'TransparentPushButton',
            name: 'TransparentPushButton',
            origin: 'official',
            images: [{ src: 'assets/btn-transparent-push.png', alt: 'TransparentPushButton 透明按钮', caption: 'TransparentPushButton：无边框透明按钮' }],
            summary: '默认无边框无底色、悬停时浮现柔和背景的文本/图标按钮，使用方式与 `QPushButton` 相同。',
            api: {
              importPath: 'from qfluentwidgets import TransparentPushButton, FluentIcon',
              signature: 'TransparentPushButton(icon, text, parent=None) | TransparentPushButton(text, parent=None)'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import TransparentPushButton, FluentIcon

b1 = TransparentPushButton("Transparent push button")
b2 = TransparentPushButton(FluentIcon.BOOK_SHELF, "Transparent with icon")`
          },
          {
            id: 'TransparentToolButton',
            name: 'TransparentToolButton',
            origin: 'official',
            images: [{ src: 'assets/btn-transparent-tool.png', alt: 'TransparentToolButton 透明纯图标按钮', caption: 'TransparentToolButton：标题栏与操作条常用' }],
            summary: '透明背景的纯图标按钮，广泛用于标题栏、消息操作栏与轻量工具条。',
            api: {
              importPath: 'from qfluentwidgets import TransparentToolButton, FluentIcon',
              signature: 'TransparentToolButton(icon, parent=None)'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import TransparentToolButton, FluentIcon

more_btn = TransparentToolButton(FluentIcon.MORE)`
          },
          {
            id: 'HyperlinkButton',
            name: 'HyperlinkButton',
            origin: 'official',
            images: [{ src: 'assets/btn-hyperlink.png', alt: 'HyperlinkButton 超链接按钮', caption: 'HyperlinkButton：文字 / 带图标超链接按钮' }],
            summary: '强调色文字超链接按钮，点击后默认用系统浏览器打开目标 URL。',
            difference: '内嵌于正文行内时推荐使用 `HyperlinkLabel`；独立动作区使用 `HyperlinkButton`。',
            api: {
              importPath: 'from qfluentwidgets import HyperlinkButton, FluentIcon',
              signature: 'HyperlinkButton(url: str, text: str, parent=None, icon=None)',
              methods: '`setUrl(url)`、`getUrl()`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import HyperlinkButton, FluentIcon

link = HyperlinkButton(
    "https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6",
    "GitHub 仓库",
    icon=FluentIcon.LINK
)`
          }
        ]
      },
      {
        title: '状态开关与胶囊按钮',
        widgets: [
          {
            id: 'TogglePushButton',
            name: 'TogglePushButton',
            origin: 'official',
            images: [{ src: 'assets/btn-toggle.png', alt: 'Toggle 切换按钮系列', caption: '含 TogglePushButton / ToggleToolButton / TransparentToggle 变体' }],
            summary: '可保持按下/选中状态的切换按钮，选中态以主题强调色呈现。',
            api: {
              importPath: 'from qfluentwidgets import TogglePushButton, FluentIcon',
              methods: '`setChecked(bool)`、`isChecked()`',
              signals: '`toggled(bool)`、`clicked(bool)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import TogglePushButton, FluentIcon

pin = TogglePushButton(FluentIcon.SEND, "Checked")
pin.setChecked(True)`
          },
          {
            id: 'ToggleToolButton',
            name: 'ToggleToolButton',
            origin: 'official',
            images: [{ src: 'assets/btn-toggle.png', alt: 'ToggleToolButton 选中状态预览', caption: '共用 Toggle 系列图：左 3 心形为 ToggleToolButton' }],
            summary: '纯图标切换按钮，适合收藏、静音、锁定等布尔工具状态。',
            api: {
              importPath: 'from qfluentwidgets import ToggleToolButton, FluentIcon',
              signals: '`toggled(bool)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import ToggleToolButton, FluentIcon

fav = ToggleToolButton(FluentIcon.HEART)
fav.setChecked(True)`
          },
          {
            id: 'TransparentTogglePushButton',
            name: 'TransparentTogglePushButton',
            origin: 'official',
            images: [{ src: 'assets/btn-toggle.png', alt: 'TransparentTogglePushButton 透明切换按钮', caption: '共用 Toggle 系列图：左 4 Pin 为 TransparentTogglePushButton' }],
            summary: '未选中时完全透明、选中后高亮的文本/图标切换按钮。',
            api: {
              importPath: 'from qfluentwidgets import TransparentTogglePushButton, FluentIcon'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import TransparentTogglePushButton, FluentIcon

btn = TransparentTogglePushButton(FluentIcon.PIN, "Pin")
btn.setChecked(True)`
          },
          {
            id: 'TransparentToggleToolButton',
            name: 'TransparentToggleToolButton',
            origin: 'official',
            images: [{ src: 'assets/btn-toggle.png', alt: 'TransparentToggleToolButton 预览', caption: '共用 Toggle 系列图：最右 Flag 为 TransparentToggleToolButton' }],
            summary: '透明背景的纯图标切换按钮，适合编辑器或画布轻量工具栏。',
            api: {
              importPath: 'from qfluentwidgets import TransparentToggleToolButton, FluentIcon'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import TransparentToggleToolButton, FluentIcon

flag = TransparentToggleToolButton(FluentIcon.FLAG)
flag.setChecked(True)`
          },
          {
            id: 'PillPushButton',
            name: 'PillPushButton',
            origin: 'official',
            images: [{ src: 'assets/btn-pill.png', alt: 'PillPushButton 与 PillToolButton 胶囊按钮', caption: 'PillPushButton（选中 / 未选中）与 PillToolButton' }],
            summary: '完全圆角（胶囊形）切换按钮，适合筛选标签与 Chip 组。',
            api: {
              importPath: 'from qfluentwidgets import PillPushButton, FluentIcon'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import PillPushButton, FluentIcon

tag = PillPushButton(FluentIcon.TAG, "Pill active")
tag.setChecked(True)`
          },
          {
            id: 'PillToolButton',
            name: 'PillToolButton',
            origin: 'official',
            images: [{ src: 'assets/btn-pill.png', alt: 'PillToolButton 胶囊图标按钮', caption: '共用 Pill 系列图：右侧筛选图标为 PillToolButton' }],
            summary: '圆形胶囊图标切换按钮。',
            api: {
              importPath: 'from qfluentwidgets import PillToolButton, FluentIcon'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import PillToolButton, FluentIcon

filt = PillToolButton(FluentIcon.FILTER)
filt.setChecked(True)`
          }
        ]
      },
      {
        title: '下拉、拆分与单选按钮',
        widgets: [
          {
            id: 'DropDownPushButton',
            name: 'DropDownPushButton',
            aliases: ['PrimaryDropDownPushButton', 'TransparentDropDownPushButton'],
            origin: 'official',
            images: [{ src: 'assets/btn-dropdown.png', alt: 'DropDown 按钮全变体预览', caption: '从左至右：DropDownPushButton / Primary / Transparent / DropDownToolButton / PrimaryDropDownToolButton' }],
            summary: '点击按钮任意位置即弹出关联 `RoundMenu`。同族提供 `PrimaryDropDownPushButton` 与 `TransparentDropDownPushButton`。',
            api: {
              importPath: 'from qfluentwidgets import DropDownPushButton, PrimaryDropDownPushButton, TransparentDropDownPushButton, RoundMenu, Action, FluentIcon',
              methods: '`setMenu(menu)`、`menu()`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import DropDownPushButton, RoundMenu, Action, FluentIcon

menu = RoundMenu()
menu.addAction(Action(FluentIcon.SEND, "Send"))
menu.addAction(Action(FluentIcon.SAVE, "Save"))

dd = DropDownPushButton(FluentIcon.MAIL, "DropDown")
dd.setMenu(menu)`
          },
          {
            id: 'DropDownToolButton',
            name: 'DropDownToolButton',
            aliases: ['PrimaryDropDownToolButton', 'TransparentDropDownToolButton'],
            origin: 'official',
            images: [{ src: 'assets/btn-dropdown.png', alt: 'DropDownToolButton 图标下拉按钮', caption: '共用 DropDown 图：右二与最右为 ToolButton 变体' }],
            summary: '纯图标下拉按钮。同族提供 `PrimaryDropDownToolButton` 与 `TransparentDropDownToolButton`。',
            api: {
              importPath: 'from qfluentwidgets import DropDownToolButton, PrimaryDropDownToolButton, TransparentDropDownToolButton, RoundMenu, Action, FluentIcon'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import DropDownToolButton, RoundMenu, Action, FluentIcon

menu = RoundMenu()
menu.addAction(Action(FluentIcon.SETTING, "选项"))
btn = DropDownToolButton(FluentIcon.SETTING)
btn.setMenu(menu)`
          },
          {
            id: 'SplitPushButton',
            name: 'SplitPushButton',
            aliases: ['PrimarySplitPushButton'],
            origin: 'official',
            images: [{ src: 'assets/btn-split.png', alt: 'Split 拆分按钮全变体预览', caption: '从左至右：SplitPushButton / PrimarySplitPushButton / SplitToolButton / PrimarySplitToolButton' }],
            summary: '左侧主区域直接执行默认动作，右侧箭头展开浮层或菜单（`setFlyout()`）。另有主色变体 `PrimarySplitPushButton`。',
            api: {
              importPath: 'from qfluentwidgets import SplitPushButton, PrimarySplitPushButton, RoundMenu, Action, FluentIcon',
              methods: '`setFlyout(flyout_or_menu)`',
              signals: '`clicked()`（左侧主区域）'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import PrimarySplitPushButton, RoundMenu, Action, FluentIcon

menu = RoundMenu()
menu.addAction(Action(FluentIcon.SAVE_AS, "另存为"))

split = PrimarySplitPushButton(FluentIcon.SAVE, "保存")
split.setFlyout(menu)`
          },
          {
            id: 'SplitToolButton',
            name: 'SplitToolButton',
            aliases: ['PrimarySplitToolButton'],
            origin: 'official',
            images: [{ src: 'assets/btn-split.png', alt: 'SplitToolButton 图标拆分按钮', caption: '共用 Split 图：右侧两个为 SplitToolButton / PrimarySplitToolButton' }],
            summary: '纯图标拆分按钮，另有主色强调变体 `PrimarySplitToolButton`。',
            api: {
              importPath: 'from qfluentwidgets import SplitToolButton, PrimarySplitToolButton'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import SplitToolButton, RoundMenu, Action, FluentIcon

menu = RoundMenu()
menu.addAction(Action(FluentIcon.EDIT, "重命名"))
sp = SplitToolButton(FluentIcon.EDIT)
sp.setFlyout(menu)`
          },
          {
            id: 'RadioButton',
            name: 'RadioButton',
            origin: 'official',
            images: [{ src: 'assets/btn-radio.png', alt: 'RadioButton 互斥单选按钮预览', caption: 'RadioButton：同一容器内互斥单选' }],
            summary: '互斥单选按钮，同一父容器（或同一 `QButtonGroup`）内仅允许选中一项。',
            api: {
              importPath: 'from qfluentwidgets import RadioButton',
              signature: 'RadioButton(text: str="", parent=None)',
              signals: '`toggled(bool)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import RadioButton

r1 = RadioButton("Option A")
r2 = RadioButton("Option B")
r1.setChecked(True)`
          }
        ]
      }
    ]
  },

  {
    id: 'selection',
    title: '复选框与开关',
    category: '基本输入',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{check_box, switch_button}',
    origin: 'official',
    lead: '涵盖三态复选框 `CheckBox` 与带滑动指示动画的 `SwitchButton`。',
    widgets: [
      {
        id: 'CheckBox',
        name: 'CheckBox',
        origin: 'official',
        images: [{ src: 'assets/official-inputs-basic.png', alt: 'CheckBox 与 SwitchButton 组合预览', caption: '左侧两个为 CheckBox（Checked / Tristate），紧邻为 SwitchButton' }],
        summary: 'Fluent 风格复选框，支持两态与三态（`Qt.PartiallyChecked`）。',
        api: {
          importPath: 'from qfluentwidgets import CheckBox',
          signature: 'CheckBox(text: str="", parent=None)',
          methods: '`setTristate(bool)`、`setCheckState(Qt.CheckState)`、`isChecked()`',
          signals: '`stateChanged(int)`'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtCore import Qt
from qfluentwidgets import CheckBox

cb = CheckBox("启用自动保存")
cb.setTristate(True)
cb.setCheckState(Qt.PartiallyChecked)`
      },
      {
        id: 'SwitchButton',
        name: 'SwitchButton',
        origin: 'official',
        images: [{ src: 'assets/official-inputs-basic.png', alt: 'SwitchButton 开关预览', caption: '共用输入组合图：中间开关为 SwitchButton' }],
        summary: '适合立即生效的布尔开关，配合 `IndicatorPosition.LEFT/RIGHT` 调整圆点位置。',
        difference: '相比 `CheckBox`，`SwitchButton` 语义是立即启停某功能；表单提交前勾选请用 `CheckBox`。',
        api: {
          importPath: 'from qfluentwidgets import SwitchButton, IndicatorPosition',
          signature: 'SwitchButton(text="Off", parent=None, indicatorPos=IndicatorPosition.LEFT)',
          methods: '`setChecked(bool)`、`setOnText(str)`、`setOffText(str)`',
          signals: '`checkedChanged(bool)`'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import SwitchButton, IndicatorPosition

sw = SwitchButton(indicatorPos=IndicatorPosition.RIGHT)
sw.setOnText("已启用")
sw.setOffText("已关闭")
sw.setChecked(True)`
      }
    ]
  },

  {
    id: 'combos',
    title: '下拉框',
    category: '基本输入',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{combo_box, model_combo_box}',
    origin: 'official',
    lead: '提供常规下拉框、可编辑下拉框以及直接绑定 Qt Model 的 `ModelComboBox`。',
    widgets: [
      {
        id: 'ComboBox',
        name: 'ComboBox',
        origin: 'official',
        images: [{ src: 'assets/combos-preview.png', alt: '三种下拉框并排预览', caption: '左：ComboBox / 中：EditableComboBox / 右：ModelComboBox' }],
        summary: '圆角下拉菜单选择框，支持图标项与 `userData` 数据绑定。',
        api: {
          importPath: 'from qfluentwidgets import ComboBox',
          methods: '`addItem(text, icon=None, userData=None)`、`addItems(list)`、`setCurrentIndex(i)`、`currentData()`',
          signals: '`currentIndexChanged(int)`、`currentTextChanged(str)`'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import ComboBox

combo = ComboBox()
combo.addItems(["Light", "Dark", "Auto"])`
      },
      {
        id: 'EditableComboBox',
        name: 'EditableComboBox',
        origin: 'official',
        images: [{ src: 'assets/combos-preview.png', alt: 'EditableComboBox 预览', caption: '共用下拉框图：中间为 EditableComboBox' }],
        summary: '允许用户在下拉框中直接输入自定义值或筛选已有项。',
        api: {
          importPath: 'from qfluentwidgets import EditableComboBox'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import EditableComboBox

edit_combo = EditableComboBox()
edit_combo.addItems(["PySide6", "Qt 6.12"])
edit_combo.setPlaceholderText("选择或输入")`
      },
      {
        id: 'ModelComboBox',
        name: 'ModelComboBox',
        aliases: ['EditableModelComboBox'],
        origin: 'official',
        images: [{ src: 'assets/combos-preview.png', alt: 'ModelComboBox 预览', caption: '共用下拉框图：右侧为 ModelComboBox' }],
        summary: '绑定 `QAbstractItemModel` 的下拉框（另有可编辑变体 `EditableModelComboBox`），适合动态模型数据源。',
        api: {
          importPath: 'from qfluentwidgets import ModelComboBox, EditableModelComboBox',
          methods: '`setModel(model)`、`setCurrentIndex(int)`'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtCore import QStringListModel
from qfluentwidgets import ModelComboBox

model = QStringListModel(["COM1", "COM3", "COM7"])
combo = ModelComboBox()
combo.setModel(model)`
      },
      {
        id: 'ComboBoxMenu',
        name: 'ComboBoxMenu',
        origin: 'official',
        extraDep: '子模块导入',
        keywords: 'ComboMenu ComboBoxMenu 下拉框菜单',
        summary: '供 `ComboBox` / `EditableComboBox` / `ModelComboBox` 使用的圆角下拉菜单类，继承 `RoundMenu`。',
        difference: '原站组件列表页曾写作 `ComboMenu`（旧名/笔误）；当前仓库实际类名为 `ComboBoxMenu`，位于 `qfluentwidgets.components.widgets.combo_box`。',
        api: {
          importPath: 'from qfluentwidgets.components.widgets.combo_box import ComboBoxMenu',
          signature: 'ComboBoxMenu(parent=None)',
          methods: '`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`（其余继承 `RoundMenu`）',
          signals: '继承 `RoundMenu` 与 `QMenu` 信号'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtCore import QPoint
from qfluentwidgets import Action, FluentIcon
from qfluentwidgets.components.widgets.combo_box import ComboBoxMenu

# parent 为有效父级 QWidget
menu = ComboBoxMenu(parent)
menu.addAction(Action(FluentIcon.ACCEPT, "Light"))
menu.addAction(Action(FluentIcon.CLOSE, "Dark"))
# menu.exec(parent.mapToGlobal(QPoint(0, parent.height())))`
      }
    ]
  },

  {
    id: 'sliders',
    title: '滑动条与数值输入',
    category: '基本输入',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{slider, spin_box}',
    origin: 'enhanced',
    lead: '官方提供 `Slider` 与全套 `SpinBox` 家族；二开版补充点击直达的 `ClickableSlider` 与拖动悬浮提示的 `ToolTipSlider`。',
    widgets: [
      {
        id: 'Slider',
        name: 'Slider',
        origin: 'official',
        images: [{ src: 'assets/sliders-preview.png', alt: 'Slider / ClickableSlider / SpinBox 预览', caption: '上排：Slider、ClickableSlider；下排：SpinBox、DoubleSpinBox、CompactSpinBox' }],
        summary: 'Fluent 风格水平/垂直滑动条，支持 `setThemeColor()` 定制进度色，内置 `clicked(int)` 信号。',
        api: {
          importPath: 'from qfluentwidgets import Slider',
          signature: 'Slider(orientation=Qt.Horizontal, parent=None)',
          methods: '`setRange(min, max)`、`setValue(val)`、`setThemeColor(color)`',
          signals: '`valueChanged(int)`、`clicked(int)`'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtCore import Qt
from qfluentwidgets import Slider

s = Slider(Qt.Horizontal)
s.setRange(0, 100)
s.setValue(60)`
      },
      {
        id: 'ClickableSlider',
        name: 'ClickableSlider',
        origin: 'enhanced',
        images: [{ src: 'assets/sliders-preview.png', alt: 'ClickableSlider 预览', caption: '共用图：上排右为 ClickableSlider（极简原生外观 + 点击直达）' }],
        summary: '继承原生 `QSlider`，点击轨道任意位置即可直接跳转数值，同时发出 `clicked(int)`。',
        api: {
          importPath: 'from qfluentwidgets import ClickableSlider',
          signals: '`clicked(int)`、`valueChanged(int)`'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtCore import Qt
from qfluentwidgets import ClickableSlider

cs = ClickableSlider(Qt.Horizontal)
cs.setRange(0, 100)
cs.setValue(45)`
      },
      {
        id: 'ToolTipSlider',
        name: 'ToolTipSlider',
        origin: 'enhanced',
        images: [{ src: 'assets/tooltip-slider.png', alt: 'ToolTipSlider 拖动数值提示实拍', caption: 'ToolTipSlider：拖动时实时显示格式化气泡' }],
        summary: '继承 Fluent `Slider`，按住或拖动时自动弹出格式化数值气泡。',
        api: {
          importPath: 'from qfluentwidgets import ToolTipSlider',
          signature: 'ToolTipSlider(orientation=Qt.Horizontal, parent=None)',
          methods: '`setToolTipFormat(fmt)`（如 `"{value}%"`）、`setToolTipDelay(ms)`'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtCore import Qt
from qfluentwidgets import ToolTipSlider

slider = ToolTipSlider(Qt.Horizontal)
slider.setRange(0, 100)
slider.setToolTipFormat("{value}%")
slider.setToolTipDelay(80)`
      },
      {
        id: 'SpinBox',
        name: 'SpinBox / DoubleSpinBox / Compact 系列',
        aliases: ['DoubleSpinBox', 'CompactSpinBox', 'CompactDoubleSpinBox', 'DateEdit', 'TimeEdit', 'DateTimeEdit', 'CompactDateEdit', 'CompactTimeEdit', 'CompactDateTimeEdit'],
        origin: 'official',
        images: [{ src: 'assets/sliders-preview.png', alt: 'SpinBox 数值微调框预览', caption: '共用图：下排为 SpinBox / DoubleSpinBox / CompactSpinBox' }],
        summary: '包含 `SpinBox`、`DoubleSpinBox`、`DateEdit`、`TimeEdit`、`DateTimeEdit` 及对应紧凑变体 `CompactSpinBox`、`CompactDoubleSpinBox`、`CompactDateEdit`、`CompactTimeEdit`、`CompactDateTimeEdit`。',
        difference: '紧凑型将上下箭头收窄叠放，适合属性表与窄列工具条。',
        api: {
          importPath: 'from qfluentwidgets import SpinBox, DoubleSpinBox, CompactSpinBox, CompactDoubleSpinBox, DateEdit, TimeEdit, DateTimeEdit, CompactDateEdit, CompactTimeEdit, CompactDateTimeEdit'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import SpinBox, DoubleSpinBox, CompactSpinBox

n = SpinBox()
n.setRange(1, 200)
d = DoubleSpinBox()
d.setDecimals(2)
compact = CompactSpinBox()`
      },
      {
        id: 'HollowHandleStyle',
        name: 'HollowHandleStyle',
        origin: 'official',
        summary: '继承 `QProxyStyle` 的中空圆环滑块样式代理，可用于定制原生 `QSlider` 的轨道与把手绘制（`Slider` 内部默认使用该样式）。',
        api: {
          importPath: 'from qfluentwidgets import HollowHandleStyle',
          signature: 'HollowHandleStyle(config: dict = None)',
          methods: '`subControlRect(cc, opt, sc, widget)`、`drawComplexControl(cc, opt, painter, widget)`'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QSlider
from qfluentwidgets import HollowHandleStyle

slider = QSlider(Qt.Horizontal)
slider.setStyle(HollowHandleStyle({
    "groove.height": 4,
    "handle.color": QColor("#009faa"),
}))`
      }
    ]
  },

  {
    id: 'text-inputs',
    title: '文本与标签输入',
    category: '基本输入',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{line_edit, label_line_edit}',
    origin: 'enhanced',
    lead: '覆盖单行输入、搜索框、密码框、多行编辑（`TextEdit`、`PlainTextEdit`、`TextBrowser`）以及二开 `LabelLineEdit`。',
    widgets: [
      {
        id: 'LineEdit',
        name: 'LineEdit / SearchLineEdit / PasswordLineEdit',
        aliases: ['SearchLineEdit', 'PasswordLineEdit'],
        origin: 'official',
        images: [{ src: 'assets/official-inputs-text.png', alt: 'LineEdit / SearchLineEdit / PasswordLineEdit 预览', caption: '左：LineEdit / 中：SearchLineEdit / 右：PasswordLineEdit' }],
        summary: '`LineEdit` 带底部主题焦点条与清除按钮；`SearchLineEdit` 内置搜索图标与 `searchSignal(str)`；`PasswordLineEdit` 内置明密文切换。',
        api: {
          importPath: 'from qfluentwidgets import LineEdit, SearchLineEdit, PasswordLineEdit',
          signals: '`SearchLineEdit.searchSignal(str)`、`clearSignal()`'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import LineEdit, SearchLineEdit, PasswordLineEdit

edit = LineEdit()
edit.setClearButtonEnabled(True)

search = SearchLineEdit()
search.setPlaceholderText("搜索控件...")
search.searchSignal.connect(lambda q: print("search:", q))

pwd = PasswordLineEdit()`
      },
      {
        id: 'TextEdit',
        name: 'TextEdit / PlainTextEdit / TextBrowser',
        aliases: ['PlainTextEdit', 'TextBrowser'],
        origin: 'official',
        images: [{ src: 'assets/text-edit-preview.png', alt: 'TextEdit / PlainTextEdit / TextBrowser 预览', caption: '左：TextEdit（富文本）/ 中：PlainTextEdit（纯文本）/ 右：TextBrowser（只读浏览）' }],
        summary: '多行富文本、纯文本与只读浏览框，统一 Fluent 边框、焦点高亮与平滑滚动条。',
        api: {
          importPath: 'from qfluentwidgets import TextEdit, PlainTextEdit, TextBrowser'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import TextEdit, PlainTextEdit, TextBrowser

te = TextEdit()
te.setPlaceholderText("支持富文本编辑")
pte = PlainTextEdit()
browser = TextBrowser()`
      },
      {
        id: 'LabelLineEdit',
        name: 'LabelLineEdit',
        origin: 'enhanced',
        images: [{ src: 'assets/label-line-edit.png', alt: 'LabelLineEdit 前后缀标签输入框实拍', caption: 'LabelLineEdit：内联前缀 / 后缀标签' }],
        summary: '二开新增的内联前缀/后缀标签输入框（继承 `LineEdit`），无需手写外层布局。',
        api: {
          importPath: 'from qfluentwidgets import LabelLineEdit',
          signature: 'LabelLineEdit(parent=None, prefix: str=None, suffix: str=None)',
          methods: '`setLabel(...)`、`setPrefix(prefix)`、`setSuffix(suffix)`'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import LabelLineEdit

dist = LabelLineEdit(prefix="距离", suffix="m")
dist.setText("2.40")`
      }
    ]
  },

  {
    id: 'labels-icons',
    title: '标签与图标',
    category: '基本输入',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{label, icon_widget}',
    origin: 'official',
    lead: '提供 Windows 11 字阶规范的排版标签、头像与图片标签及主题自适应图标控件。内置图标与自定义图标教程见 [图标指南](#/icon)，扩展图标库见 [AntDesignIcon 与 DrawIcon](#/extra-icons)。',
    widgets: [
      {
        id: 'Labels',
        name: 'DisplayLabel / TitleLabel / BodyLabel / HyperlinkLabel',
        aliases: ['DisplayLabel', 'LargeTitleLabel', 'TitleLabel', 'SubtitleLabel', 'StrongBodyLabel', 'BodyLabel', 'CaptionLabel', 'HyperlinkLabel'],
        origin: 'official',
        images: [{ src: 'assets/official-labels-icons.png', alt: '排版标签与三套图标预览', caption: '上排为各字阶标签；下排对比 FluentIcon / AntDesignIcon / DrawIcon' }],
        summary: '完整字阶：`DisplayLabel`、`LargeTitleLabel`、`TitleLabel`、`SubtitleLabel`、`StrongBodyLabel`、`BodyLabel`、`CaptionLabel` 与 `HyperlinkLabel`（底层基类 `FluentLabelBase`）。',
        api: {
          importPath: 'from qfluentwidgets import DisplayLabel, LargeTitleLabel, TitleLabel, SubtitleLabel, StrongBodyLabel, BodyLabel, CaptionLabel, HyperlinkLabel'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel

title = TitleLabel("系统配置")
sub = SubtitleLabel("外观")
body = BodyLabel("所有修改在保存后生效")
cap = CaptionLabel("1.11.3.post2")`
      },
      {
        id: 'IconWidget',
        name: 'IconWidget / AvatarWidget / ImageLabel',
        aliases: ['AvatarWidget', 'ImageLabel'],
        origin: 'official',
        images: [
          { src: 'assets/avatar-image-preview.png', alt: 'AvatarWidget 与 ImageLabel 真实预览', caption: '左：文字与渐变 AvatarWidget；右：圆角 ImageLabel' },
          { src: 'assets/official-labels-icons.png', alt: 'IconWidget 渲染三套图标预览', caption: '下排均由 IconWidget 渲染' }
        ],
        summary: '`IconWidget` 自动渲染 `FluentIcon`、`AntDesignIcon` 或 `DrawIcon`；`AvatarWidget` 显示圆形头像；`ImageLabel` 支持圆角图片缩放。',
        api: {
          importPath: 'from qfluentwidgets import IconWidget, AvatarWidget, ImageLabel, FluentIcon',
          signature: 'IconWidget(icon, parent=None)'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import IconWidget, AvatarWidget, FluentIcon

icon = IconWidget(FluentIcon.GITHUB)
icon.setFixedSize(20, 20)
avatar = AvatarWidget()`
      }
    ]
  },

  {
    id: 'cards-layout',
    title: '卡片与布局',
    category: '布局与卡片',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.card_widget / components.layout',
    origin: 'official',
    lead: '涵盖三层卡片、分组卡片、流式/自适应布局与分割线。',
    widgetGroups: [
      {
        title: '核心卡片与布局',
        widgets: [
          {
            id: 'CardWidget',
            name: 'CardWidget / ElevatedCardWidget / HeaderCardWidget',
            aliases: ['ElevatedCardWidget', 'SimpleCardWidget', 'HeaderCardWidget', 'CardGroupWidget', 'GroupHeaderCardWidget'],
            origin: 'official',
            images: [{ src: 'assets/official-cards.png', alt: '三种卡片控件预览', caption: '左：CardWidget / 中：ElevatedCardWidget / 右：HeaderCardWidget' }],
            summary: '`CardWidget` 为基础圆角面片；`ElevatedCardWidget` 悬停微抬升阴影；`HeaderCardWidget` 自带标题栏与分割线。同族还包含 `SimpleCardWidget`、`CardGroupWidget`、`GroupHeaderCardWidget`。',
            api: {
              importPath: 'from qfluentwidgets import CardWidget, ElevatedCardWidget, SimpleCardWidget, HeaderCardWidget, CardGroupWidget, GroupHeaderCardWidget',
              methods: '`HeaderCardWidget.setTitle(title)`、`card.viewLayout.addWidget(w)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import HeaderCardWidget, BodyLabel

card = HeaderCardWidget()
card.setTitle("运行状态")
card.viewLayout.addWidget(BodyLabel("服务正常"))`
          },
          {
            id: 'FlowLayout',
            name: 'FlowLayout / AdaptiveFlowLayout / ExpandLayout / Separator',
            aliases: ['AdaptiveFlowLayout', 'ExpandLayout', 'HorizontalSeparator', 'VerticalSeparator'],
            origin: 'official',
            images: [{ src: 'assets/flow-layout-preview.png', alt: 'FlowLayout 自动折行与 HorizontalSeparator 预览', caption: 'FlowLayout 多行折行布局与 HorizontalSeparator 分割线' }],
            summary: '`FlowLayout` 自动折行；`AdaptiveFlowLayout` 自动拉伸行内宽度铺满容器；`ExpandLayout` 配合展开设置卡动态伸缩；`HorizontalSeparator` / `VerticalSeparator` 提供细分割线。',
            api: {
              importPath: 'from qfluentwidgets import FlowLayout, AdaptiveFlowLayout, ExpandLayout, HorizontalSeparator, VerticalSeparator'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import AdaptiveFlowLayout, PushButton

flow = AdaptiveFlowLayout()
flow.setHorizontalSpacing(12)
flow.setVerticalSpacing(12)
for i in range(6):
    flow.addWidget(PushButton(f"Item {i + 1}"))`
          }
        ]
      },
      {
        title: '子类与基类速查',
        widgets: [
          {
            id: 'CardSeparator',
            name: 'CardSeparator',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '用于 `GroupHeaderCardWidget` 内部各分组行之间的 1px 细分割线，自动适配亮/暗主题。',
            api: {
              importPath: 'from qfluentwidgets.components.widgets.card_widget import CardSeparator',
              signature: 'CardSeparator(parent=None)'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.components.widgets.card_widget import CardSeparator

# parent 为卡片容器 QWidget
sep = CardSeparator(parent)`
          },
          {
            id: 'VBoxLayout',
            name: 'VBoxLayout',
            origin: 'official',
            summary: '继承 `QVBoxLayout` 的垂直布局辅助类，提供批量添加与安全移除/销毁子控件的便捷方法，默认顶部对齐。',
            api: {
              importPath: 'from qfluentwidgets import VBoxLayout',
              signature: 'VBoxLayout(parent)',
              methods: '`addWidget(widget, stretch=0, alignment=Qt.AlignTop)`、`addWidgets(widgets, stretch=0, alignment=Qt.AlignTop)`、`removeWidget(widget)`、`deleteWidget(widget)`、`removeAllWidget()`'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtWidgets import QWidget
from qfluentwidgets import VBoxLayout, BodyLabel

box = QWidget()
layout = VBoxLayout(box)
layout.addWidgets([BodyLabel("第一行"), BodyLabel("第二行")])`
          }
        ]
      }
    ]
  },

  {
    id: 'windows',
    title: 'Fluent 窗口',
    category: '窗口与导航',
    topGroup: 'official',
    module: 'qfluentwidgets.window.{fluent_window, splash_screen}',
    origin: 'official',
    lead: '提供 WinUI 3 风格的侧边导航主窗口与启动页。二开水平顶部导航请查阅「顶部导航」，四向抽屉请查阅「抽屉窗口」。',
    widgets: [
      {
        id: 'FluentWindow',
        name: 'FluentWindow / MSFluentWindow / SplitFluentWindow',
        aliases: ['MSFluentWindow', 'SplitFluentWindow'],
        origin: 'official',
        images: [{ src: 'assets/acrylic-nav.png', alt: '侧边亚克力导航窗口实拍', caption: '侧边导航 FluentWindow 亚克力效果参考（非顶部水平导航）' }],
        summary: '`FluentWindow` 为标准可展开侧栏主窗口；`MSFluentWindow` 采用 Store 风格紧凑常驻导航栏；`SplitFluentWindow` 将侧栏延伸至标题栏顶部。二开版增加 `showReturnButton=True` 与 `setMenuBar()`。',
        api: {
          importPath: 'from qfluentwidgets import FluentWindow, MSFluentWindow, SplitFluentWindow, FluentIcon, NavigationItemPosition',
          signature: 'FluentWindow(parent=None, showReturnButton=True)',
          methods: '`addSubInterface(widget, icon, text, position=...)`、`removeInterface(widget)`、`switchTo(widget)`、`setMenuBar(menuBar)`'
        },
        codeKind: 'standalone',
        code: `import sys
from PySide6.QtWidgets import QApplication, QWidget
from qfluentwidgets import FluentWindow, FluentIcon, NavigationItemPosition

class MainWin(FluentWindow):
    def __init__(self):
        super().__init__(showReturnButton=True)
        self.resize(900, 600)
        home_page = QWidget(self)
        home_page.setObjectName("homePage")
        settings_page = QWidget(self)
        settings_page.setObjectName("settingsPage")
        self.addSubInterface(home_page, FluentIcon.HOME, "首页")
        self.addSubInterface(
            settings_page, FluentIcon.SETTING, "设置",
            position=NavigationItemPosition.BOTTOM
        )

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWin()
    win.show()
    sys.exit(app.exec())`
      },
      {
        id: 'SplashScreen',
        name: 'SplashScreen',
        origin: 'official',
        images: [{ src: 'assets/splash-screen-preview.png', alt: 'SplashScreen 启动页真实渲染预览', caption: 'SplashScreen 宿主窗口启动过渡页' }],
        summary: '应用冷启动过渡页，初始化完成后调用 `finish()` 淡出。QML 动效启动页见 `HybridSplashScreen`。',
        api: {
          importPath: 'from qfluentwidgets import SplashScreen, FluentIcon',
          signature: 'SplashScreen(icon, parent=None, enableShadow=True)',
          methods: '`setIconSize(QSize)`、`finish()`'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtCore import QSize
from qfluentwidgets import SplashScreen, FluentIcon

# window 为已创建的 FluentWindow 实例
splash = SplashScreen(FluentIcon.APPLICATION, window)
splash.setIconSize(QSize(96, 96))
splash.finish()`
      },
      {
        id: 'FluentWidget',
        name: 'FluentWidget',
        origin: 'official',
        summary: '无内置导航栏的流畅无边框窗口基类（继承 `BackgroundAnimationWidget` 与 `FramelessWindow`），支持 Mica/Acrylic 背景材质、圆角偏好与自定义标题栏配色。适合登录页、向导、独立工具窗或自行搭建布局的主窗体。',
        api: {
          importPath: 'from qfluentwidgets import FluentWidget',
          signature: 'FluentWidget(parent=None)',
          methods: '`setMaterialMode(mode)`、`setMicaEffectEnabled(isEnabled, isAlt=False)`、`setAcrylicEffectEnabled(isEnabled)`、`setCustomBackgroundColor(light, dark)`、`setTitleBar(titleBar)`、`setWindowEffect(effect)`、`setWindowTitleBarColor(color)`、`setRoundedCornersEnabled(isEnabled=True)`'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtWidgets import QVBoxLayout
from qfluentwidgets import FluentWidget, TitleLabel

class ToolWindow(FluentWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("独立工具窗口")
        self.resize(640, 420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 56, 24, 24)
        layout.addWidget(TitleLabel("无导航栏 FluentWidget", self))`
      },
      {
        id: 'FluentTitleBar',
        name: 'FluentTitleBar',
        origin: 'official',
        summary: '`FluentWindow` 默认使用的标准流畅标题栏（继承 `TitleBar`），内含应用图标、标题文本，并在二开版中支持可选返回按钮与内嵌 `MenuBar`。',
        api: {
          importPath: 'from qfluentwidgets import FluentTitleBar',
          signature: 'FluentTitleBar(parent)',
          methods: '`setTitle(title)`、`setIcon(icon)`、`setMenuBar(menuBar)`、`setReturnButtonVisible(isVisible)`、`menuBar()`'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import FluentWidget, FluentTitleBar

win = FluentWidget()
bar = FluentTitleBar(win)
bar.setTitle("自定义标题栏示例")
win.setTitleBar(bar)`
      },
      {
        id: 'MSFluentTitleBar',
        name: 'MSFluentTitleBar',
        origin: 'official',
        summary: '继承 `FluentTitleBar` 的微软商店（Microsoft Store）风格标题栏，配合 `MSFluentWindow` 布局调整图标与标题间距。',
        api: {
          importPath: 'from qfluentwidgets import MSFluentTitleBar',
          signature: 'MSFluentTitleBar(parent)',
          methods: '继承 `FluentTitleBar`（`setTitle`、`setIcon`、`setMenuBar`、`setReturnButtonVisible`）'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import MSFluentWindow, MSFluentTitleBar

win = MSFluentWindow()
win.setTitleBar(MSFluentTitleBar(win))
win.setWindowTitle("Store 风格窗口")`
      },
      {
        id: 'SplitTitleBar',
        name: 'SplitTitleBar',
        origin: 'official',
        summary: '配合 `SplitFluentWindow` 使用的拆分样式标题栏（继承 `TitleBar`），为左侧延伸到顶部的导航栏预留空间。',
        api: {
          importPath: 'from qfluentwidgets import SplitTitleBar',
          signature: 'SplitTitleBar(parent)',
          methods: '`setTitle(title)`、`setIcon(icon)`'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import SplitFluentWindow, SplitTitleBar

win = SplitFluentWindow()
win.setTitleBar(SplitTitleBar(win))
win.setWindowTitle("拆分标题栏窗口")`
      }
    ]
  },

  {
    id: 'navigation-widgets',
    title: '导航组件',
    category: '窗口与导航',
    topGroup: 'official',
    module: 'qfluentwidgets.components.navigation',
    origin: 'official',
    lead: '涵盖侧边导航核心（`NavigationInterface`、`NavigationBar`、`NavigationPanel`）、头像与树状导航项、页内 `Pivot`、`SegmentedWidget` 与 `BreadcrumbBar`，并在文末附带子类与基类速查。',
    widgetGroups: [
      {
        title: '核心导航组件',
        widgets: [
          {
            id: 'NavigationInterface',
            name: 'NavigationInterface / NavigationBar / NavigationPanel',
            aliases: ['NavigationBar', 'NavigationPanel'],
            origin: 'official',
            images: [{ src: 'assets/windows-nav-preview.png', alt: 'NavigationBar 与 NavigationInterface 真实预览', caption: '左：紧凑 NavigationBar / 右：展开态 NavigationInterface（含 NavigationPanel）' }],
            summary: '`NavigationInterface` 与 `NavigationPanel` 是 `FluentWindow` 内部使用的可展开侧栏导航组件；`NavigationBar` 为 Store 风格紧凑竖向图标导航栏。',
            api: {
              importPath: 'from qfluentwidgets import NavigationInterface, NavigationBar, NavigationPanel, NavigationItemPosition, FluentIcon'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import NavigationInterface, NavigationBar, NavigationItemPosition, FluentIcon

bar = NavigationBar()
bar.addItem("home", FluentIcon.HOME, "Home")
bar.addItem("cfg", FluentIcon.SETTING, "Settings", position=NavigationItemPosition.BOTTOM)
bar.setCurrentItem("home")

nav = NavigationInterface(showMenuButton=True, showReturnButton=True)
nav.addItem("overview", FluentIcon.HOME, "Overview")`
          },
          {
            id: 'NavigationAvatarWidget',
            name: 'NavigationAvatarWidget',
            origin: 'official',
            summary: '侧边导航栏头像组件（继承 `NavigationWidget`），常放置在导航栏底部用于展示当前用户头像与名称并响应点击打开账户菜单或个人页。',
            api: {
              importPath: 'from qfluentwidgets import NavigationAvatarWidget, NavigationItemPosition',
              signature: 'NavigationAvatarWidget(name: str, avatar: str | QPixmap | QImage = None, parent=None)',
              methods: '`setName(name)`、`setAvatar(avatar)`',
              signals: '继承 `NavigationWidget.clicked(bool)`、`selectedChanged(bool)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import NavigationInterface, NavigationAvatarWidget, NavigationItemPosition

nav = NavigationInterface()
nav.addWidget(
    routeKey="avatar",
    widget=NavigationAvatarWidget("Liber", ":/qfluentwidgets/images/logo.png"),
    onClick=lambda: print("open profile"),
    position=NavigationItemPosition.BOTTOM,
)`
          },
          {
            id: 'NavigationTreeWidget',
            name: 'NavigationTreeWidget',
            origin: 'official',
            summary: '支持多级折叠展开的侧边导航树状节点（继承 `NavigationTreeWidgetBase`），可嵌套子节点并记忆展开状态。',
            api: {
              importPath: 'from qfluentwidgets import NavigationTreeWidget, FluentIcon',
              signature: 'NavigationTreeWidget(icon, text: str, isSelectable: bool, parent=None)',
              methods: '`addChild(child)`、`insertChild(index, child)`、`removeChild(child)`、`childItems()`、`setExpanded(isExpanded, ani=False)`、`isRoot()`、`isLeaf()`、`setRememberExpandState(remember)`',
              signals: '`expanded()`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import NavigationTreeWidget, FluentIcon

root = NavigationTreeWidget(FluentIcon.FOLDER, "组件库", isSelectable=False)
child = NavigationTreeWidget(FluentIcon.DOCUMENT, "按钮文档", isSelectable=True)
root.addChild(child)
root.setExpanded(True)`
          },
          {
            id: 'Pivot',
            name: 'Pivot / SegmentedWidget',
            aliases: ['SegmentedWidget', 'SegmentedToolWidget', 'SegmentedToggleToolWidget'],
            origin: 'official',
            images: [{ src: 'assets/official-navigation.png', alt: 'Pivot 与 SegmentedWidget 预览', caption: '上：Pivot 下划线导航 / 中：SegmentedWidget 分段器（下排为 TabBar / PipsPager）' }],
            summary: '`Pivot` 为下划线式轻量导航；`SegmentedWidget` 为带滑块胶囊分段选择器（另有图标版 `SegmentedToolWidget`、`SegmentedToggleToolWidget`）。',
            api: {
              importPath: 'from qfluentwidgets import Pivot, SegmentedWidget, SegmentedToolWidget, SegmentedToggleToolWidget',
              methods: '`addItem(routeKey, text, onClick=None, icon=None)`、`setCurrentItem(routeKey)`',
              signals: '`currentItemChanged(str)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import Pivot, SegmentedWidget

pivot = Pivot()
pivot.addItem("overview", "概览")
pivot.addItem("api", "API")
pivot.setCurrentItem("overview")

seg = SegmentedWidget()
seg.addItem("day", "按天")
seg.addItem("week", "按周")
seg.setCurrentItem("week")`
          },
          {
            id: 'BreadcrumbBar',
            name: 'BreadcrumbBar',
            origin: 'official',
            images: [{ src: 'assets/breadcrumb-preview.png', alt: 'BreadcrumbBar 真实面包屑预览', caption: 'BreadcrumbBar：Workspace > Docs > Widgets > BreadcrumbBar' }],
            summary: '层级路径面包屑，空间不足时自动折叠前置节点。',
            api: {
              importPath: 'from qfluentwidgets import BreadcrumbBar',
              methods: '`addItem(routeKey, text)`、`setCurrentItem(routeKey)`、`clear()`',
              signals: '`currentItemChanged(str)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import BreadcrumbBar

bc = BreadcrumbBar()
bc.addItem("root", "工作区")
bc.addItem("docs", "文档")
bc.currentItemChanged.connect(lambda key: print("jump:", key))`
          }
        ]
      },
      {
        title: '子类与基类速查',
        widgets: [
          {
            id: 'NavigationWidget',
            name: 'NavigationWidget',
            origin: 'official',
            summary: '所有侧边导航项的抽象基类（继承 `QWidget`），定义折叠态、选中态、文本颜色与指示条颜色协议，自定义导航项时继承此类。',
            api: {
              importPath: 'from qfluentwidgets import NavigationWidget',
              signature: 'NavigationWidget(isSelectable: bool, parent=None)',
              methods: '`click()`、`setCompacted(isCompacted)`、`setSelected(isSelected)`、`setTextColor(light, dark)`、`setLightTextColor(color)`、`setDarkTextColor(color)`、`setIndicatorColor(light, dark)`、`indicatorRect()`',
              signals: '`clicked(bool)`、`selectedChanged(bool)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import NavigationWidget

class CustomNavItem(NavigationWidget):
    def __init__(self, parent=None):
        super().__init__(isSelectable=True, parent=parent)
        self.setFixedHeight(40)`
          },
          {
            id: 'NavigationPushButton',
            name: 'NavigationPushButton',
            origin: 'official',
            summary: '标准侧边导航按钮（继承 `NavigationWidget`），用于 `NavigationInterface` / `NavigationPanel` 显示图标与文本。',
            api: {
              importPath: 'from qfluentwidgets import NavigationPushButton, FluentIcon',
              signature: 'NavigationPushButton(icon, text: str, isSelectable: bool, parent=None)',
              methods: '`text()`、`setText(text)`、`icon()`、`setIcon(icon)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import NavigationPushButton, FluentIcon

item = NavigationPushButton(FluentIcon.HOME, "首页", isSelectable=True)`
          },
          {
            id: 'NavigationToolButton',
            name: 'NavigationToolButton',
            origin: 'official',
            summary: '侧边导航栏紧凑图标工具按钮（继承 `NavigationPushButton`），用于顶部菜单按钮、返回按钮等纯图标操作。',
            api: {
              importPath: 'from qfluentwidgets import NavigationToolButton, FluentIcon',
              signature: 'NavigationToolButton(icon, parent=None)',
              methods: '`setCompacted(isCompacted)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import NavigationToolButton, FluentIcon

btn = NavigationToolButton(FluentIcon.MENU)`
          },
          {
            id: 'NavigationBarPushButton',
            name: 'NavigationBarPushButton',
            origin: 'official',
            summary: '`NavigationBar` 内部使用的竖向图标+文字导航按钮（继承 `NavigationPushButton`），支持单独指定选中态图标与颜色。',
            api: {
              importPath: 'from qfluentwidgets import NavigationBarPushButton, FluentIcon',
              signature: 'NavigationBarPushButton(icon, text: str, isSelectable: bool, selectedIcon=None, parent=None)',
              methods: '`selectedIcon()`、`setSelectedIcon(icon)`、`setSelectedColor(light, dark)`、`setSelectedTextVisible(isVisible)`、`indicatorRect()`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import NavigationBarPushButton, FluentIcon

btn = NavigationBarPushButton(FluentIcon.HOME, "首页", isSelectable=True, selectedIcon=FluentIcon.HOME_FILL)`
          },
          {
            id: 'NavigationSeparator',
            name: 'NavigationSeparator',
            origin: 'official',
            summary: '侧边导航栏水平分隔线（继承 `NavigationWidget`），用于区分导航分组。',
            api: {
              importPath: 'from qfluentwidgets import NavigationSeparator',
              signature: 'NavigationSeparator(parent=None)',
              methods: '`setCompacted(isCompacted)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import NavigationSeparator

sep = NavigationSeparator()`
          },
          {
            id: 'BreadcrumbWidget',
            name: 'BreadcrumbWidget',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '面包屑按钮与省略按钮的共同基类（继承 `QWidget`），仅暴露 `clicked` 信号。',
            api: {
              importPath: 'from qfluentwidgets.components.navigation.breadcrumb import BreadcrumbWidget',
              signature: 'BreadcrumbWidget(parent=None)',
              signals: '`clicked()`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.components.navigation.breadcrumb import BreadcrumbWidget

class CustomCrumb(BreadcrumbWidget):
    pass`
          },
          {
            id: 'BreadcrumbItem',
            name: 'BreadcrumbItem',
            origin: 'official',
            summary: '`BreadcrumbBar` 的单个路径节点（继承 `BreadcrumbWidget`），管理 `routeKey`、文本、根节点与选中态。',
            api: {
              importPath: 'from qfluentwidgets import BreadcrumbItem',
              signature: 'BreadcrumbItem(routeKey: str, text: str, index: int, parent=None)',
              methods: '`setText(text)`、`isRoot()`、`setSelected(isSelected)`、`setFont(font)`、`setSpacing(spacing)`',
              signals: '继承 `BreadcrumbWidget.clicked()`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import BreadcrumbItem

item = BreadcrumbItem("docs", "文档", index=0)`
          },
          {
            id: 'PivotItem',
            name: 'PivotItem',
            origin: 'official',
            summary: '`Pivot` 导航栏中的单项标签按钮（继承 `PushButton`），支持 `isSelected` 状态切换与 `itemClicked` 信号。',
            api: {
              importPath: 'from qfluentwidgets import PivotItem',
              signature: 'PivotItem(parent=None)',
              methods: '`setSelected(isSelected)`',
              signals: '`itemClicked(PivotItem)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import PivotItem

item = PivotItem()
item.setText("概览")
item.setSelected(True)`
          },
          {
            id: 'SegmentedItem',
            name: 'SegmentedItem',
            origin: 'official',
            summary: '`SegmentedWidget` 的胶囊分段项（继承 `PivotItem`），复用 `setSelected()` 与 `itemClicked` 信号并采用分段样式。',
            api: {
              importPath: 'from qfluentwidgets import SegmentedItem',
              signature: 'SegmentedItem(parent=None)',
              methods: '继承 `PivotItem.setSelected(isSelected)`',
              signals: '继承 `PivotItem.itemClicked(PivotItem)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import SegmentedItem

item = SegmentedItem()
item.setText("按天")`
          }
        ]
      }
    ]
  },

  {
    id: 'feedback',
    title: '消息条与徽标',
    category: '反馈与浮层',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{info_bar, info_badge, state_tool_tip}',
    origin: 'official',
    lead: '覆盖非阻塞通知消息条、数字/红点徽标与后台任务状态浮窗。',
    widgets: [
      {
        id: 'InfoBar',
        name: 'InfoBar',
        origin: 'official',
        images: [{ src: 'assets/official-feedback.png', alt: 'InfoBar 消息条与徽标预览', caption: '上方两条为 InfoBar（Success / Warning），左下为 InfoBadge / DotInfoBadge' }],
        summary: '提供 `info`、`success`、`warning`、`error` 四个便捷类方法，支持自动消失、手动关闭与 6 个停靠方位（`InfoBarPosition`）。嵌入普通布局时使用 `position=InfoBarPosition.NONE`。',
        api: {
          importPath: 'from qfluentwidgets import InfoBar, InfoBarPosition'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import InfoBar, InfoBarPosition

# window 为有效的父级 QWidget
InfoBar.success(
    title="保存成功",
    content="配置已写入本地文件",
    position=InfoBarPosition.TOP_RIGHT,
    duration=2500,
    parent=window
)`
      },
      {
        id: 'InfoBadge',
        name: 'InfoBadge / DotInfoBadge / IconInfoBadge',
        aliases: ['DotInfoBadge', 'IconInfoBadge'],
        origin: 'official',
        images: [{ src: 'assets/official-feedback.png', alt: 'InfoBadge 与 DotInfoBadge 预览', caption: '共用反馈图：NEW / 12 / 3 为 InfoBadge，蓝点为 DotInfoBadge' }],
        summary: '展示未读计数、状态标签或圆点提醒，可通过 `InfoBadge.make(...)` 贴合目标控件边角。',
        api: {
          importPath: 'from qfluentwidgets import InfoBadge, DotInfoBadge, IconInfoBadge'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import InfoBadge, DotInfoBadge

badge = InfoBadge.error("3")
dot = DotInfoBadge.info()`
      },
      {
        id: 'StateToolTip',
        name: 'StateToolTip',
        origin: 'official',
        images: [{ src: 'assets/flyout-menu-preview.png', alt: 'StateToolTip 实拍预览', caption: '右侧为 StateToolTip 正在导出状态浮窗' }],
        summary: '悬浮在窗口角落展示耗时后台任务状态，完成后调用 `setState(True)` 自动切换勾选并退出。',
        api: {
          importPath: 'from qfluentwidgets import StateToolTip',
          signature: 'StateToolTip(title, content, parent=None)',
          methods: '`setTitle(t)`、`setContent(c)`、`setState(isDone)`'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import StateToolTip

# window 为有效的父级 QWidget
tip = StateToolTip("正在导出", "请稍候...", parent=window)
tip.move(tip.getSuitablePos())
tip.show()`
      }
    ]
  },

  {
    id: 'flyout-menu',
    title: '提示、浮出与菜单',
    category: '反馈与浮层',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{tool_tip, teaching_tip, flyout, menu}',
    origin: 'official',
    lead: '涵盖 `ToolTip` 与悬停提示过滤器、带箭头引导气泡（`TeachingTip`、`TeachingTipView`、`PopupTeachingTip`）、轻量浮窗（`Flyout`、`FlyoutView`）与圆角菜单家族。',
    widgetGroups: [
      {
        title: '提示、浮出与菜单控件',
        widgets: [
          {
            id: 'ToolTipFilter',
            name: 'ToolTipFilter / TeachingTip / Flyout',
            aliases: ['FlyoutView', 'TeachingTipView', 'TeachingTip', 'PopupTeachingTip', 'Flyout'],
            origin: 'official',
            images: [{ src: 'assets/flyout-menu-preview.png', alt: 'FlyoutView 与 StateToolTip 预览', caption: '左：FlyoutView 自定义内容浮层；右：StateToolTip' }],
            summary: '`ToolTipFilter` 通过事件过滤器启用 Fluent 悬停提示；`TeachingTip` / `PopupTeachingTip`（内容视图 `TeachingTipView`）带指向箭头；`Flyout`（内容视图 `FlyoutView`）适合轻量自定义交互面板。',
            api: {
              importPath: 'from qfluentwidgets import ToolTipFilter, ToolTipPosition, TeachingTip, TeachingTipView, PopupTeachingTip, Flyout, FlyoutView, FluentIcon'
            },
            codeKind: 'standalone',
            code: `import sys
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout
from qfluentwidgets import PushButton, ToolTipFilter, ToolTipPosition, Flyout, FluentIcon

app = QApplication(sys.argv)
window = QWidget()
window.resize(420, 260)
btn = PushButton("点击提示", window)
btn.setToolTip("打开高级设置")
btn.installEventFilter(ToolTipFilter(btn, showDelay=200, position=ToolTipPosition.TOP))

layout = QVBoxLayout(window)
layout.addWidget(btn)
btn.clicked.connect(lambda: Flyout.create(
    icon=FluentIcon.INFO,
    title="提示",
    content="已自动保存草稿",
    target=btn,
    parent=window
))
window.show()
sys.exit(app.exec())`
          },
          {
            id: 'ToolTip',
            name: 'ToolTip',
            origin: 'official',
            summary: 'Fluent 风格悬浮提示气泡本体（继承 `QFrame`），可单独创建并在指定目标控件旁定位显示；通常配合 `ToolTipFilter` 按延迟自动弹出与隐藏。',
            api: {
              importPath: 'from qfluentwidgets import ToolTip, ToolTipPosition',
              signature: "ToolTip(text='', parent=None)",
              methods: '`text()`、`setText(text)`、`duration()`、`setDuration(duration)`、`adjustPos(widget, position)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import ToolTip, ToolTipPosition

# window 为父级 QWidget，btn 为目标按钮
tip = ToolTip("快捷键：Ctrl+K", parent=window)
tip.setDuration(2000)
tip.adjustPos(btn, ToolTipPosition.TOP)
tip.show()`
          },
          {
            id: 'RoundMenu',
            name: 'RoundMenu / CheckableMenu / SystemTrayMenu',
            aliases: ['CheckableMenu', 'SystemTrayMenu', 'CheckableSystemTrayMenu', 'LineEditMenu'],
            origin: 'official',
            images: [{ src: 'assets/round-menu-preview.png', alt: 'RoundMenu 展开圆角菜单预览', caption: 'RoundMenu：带图标、分割线与柔和阴影的圆角菜单' }],
            summary: '带圆角、阴影与入场动画的菜单，另含 `CheckableSystemTrayMenu` 与输入框右键菜单 `LineEditMenu`（`DWMMenu` 为 Windows 内部基类）。',
            api: {
              importPath: 'from qfluentwidgets import RoundMenu, CheckableMenu, SystemTrayMenu, CheckableSystemTrayMenu, LineEditMenu, Action, FluentIcon'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import RoundMenu, Action, FluentIcon

# window 为父级 QWidget
menu = RoundMenu(parent=window)
menu.addAction(Action(FluentIcon.COPY, "复制"))
menu.addAction(Action(FluentIcon.PASTE, "粘贴"))`
          }
        ]
      },
      {
        title: '子类与基类速查',
        widgets: [
          {
            id: 'CompleterMenu',
            name: 'CompleterMenu',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '`LineEdit` 自动补全弹出菜单（继承 `RoundMenu`），支持绑定 `QAbstractItemModel` 或字符串列表并响应候选激活。',
            api: {
              importPath: 'from qfluentwidgets.components.widgets.line_edit import CompleterMenu',
              signature: 'CompleterMenu(lineEdit: LineEdit)',
              methods: '`setCompletion(model, column=0)`、`setItems(items)`、`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`、`popup()`',
              signals: '`activated(str)`、`indexActivated(QModelIndex)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import LineEdit
from qfluentwidgets.components.widgets.line_edit import CompleterMenu

edit = LineEdit()
completer = CompleterMenu(edit)
completer.setItems(["Python", "PySide6", "QFluentWidgets"])`
          },
          {
            id: 'TextEditMenu',
            name: 'TextEditMenu',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '多行文本编辑框 `QTextEdit` 专用的 Fluent 右键菜单（继承 `EditMenu`），内置撤销/剪切/复制/粘贴/全选等动作。',
            api: {
              importPath: 'from qfluentwidgets.components.widgets.menu import TextEditMenu',
              signature: 'TextEditMenu(parent: QTextEdit)',
              methods: '`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import TextEdit
from qfluentwidgets.components.widgets.menu import TextEditMenu

editor = TextEdit()
menu = TextEditMenu(editor)`
          }
        ]
      }
    ]
  },

  {
    id: 'progress',
    title: '进度指示',
    category: '反馈与浮层',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{progress_bar, progress_ring}',
    origin: 'official',
    lead: '提供确定进度与不确定加载态两种线形与环形指示器。',
    widgets: [
      {
        id: 'ProgressBar',
        name: 'ProgressBar / IndeterminateProgressBar',
        aliases: ['IndeterminateProgressBar'],
        origin: 'official',
        images: [{ src: 'assets/progress-preview.png', alt: '进度条与环形进度预览', caption: '上：ProgressBar / IndeterminateProgressBar；下：ProgressRing / IndeterminateProgressRing' }],
        summary: '线性进度条，支持 `pause()`、`resume()`、`error()` 语义状态切换。',
        api: {
          importPath: 'from qfluentwidgets import ProgressBar, IndeterminateProgressBar'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import ProgressBar, IndeterminateProgressBar

bar = ProgressBar()
bar.setValue(68)
loading = IndeterminateProgressBar()`
      },
      {
        id: 'ProgressRing',
        name: 'ProgressRing / IndeterminateProgressRing',
        aliases: ['IndeterminateProgressRing'],
        origin: 'official',
        images: [{ src: 'assets/progress-preview.png', alt: 'ProgressRing 与加载环预览', caption: '共用进度图：下排为 ProgressRing（72%）与 IndeterminateProgressRing' }],
        summary: '环形进度指示器，`ProgressRing` 支持 `setTextVisible(True)` 显示百分比文本。',
        api: {
          importPath: 'from qfluentwidgets import ProgressRing, IndeterminateProgressRing'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import ProgressRing, IndeterminateProgressRing

ring = ProgressRing()
ring.setValue(72)
ring.setTextVisible(True)
ring.setFixedSize(64, 64)
spinner = IndeterminateProgressRing()`
      }
    ]
  },

  {
    id: 'data-views',
    title: '列表、树与表格',
    category: '数据视图与滚动',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{list_view, tree_view, table_view, cycle_list_widget}',
    origin: 'enhanced',
    lead: '统一 Qt 视图控件的 Fluent 委托与平滑滚动；二开版新增三态智能排序表格方案。',
    widgets: [
      {
        id: 'ListAndTree',
        name: 'ListWidget / ListView / TreeWidget / TreeView',
        aliases: ['ListWidget', 'ListView', 'TreeWidget', 'TreeView', 'CycleListWidget'],
        origin: 'official',
        images: [{ src: 'assets/official-data-views.png', alt: '列表、树与表格预览', caption: '左：ListWidget / 中：TreeWidget / 右：TableWidget' }],
        summary: '内置选中指示竖条、悬停底色与圆角行高亮；时间滚轮底层列表 `CycleListWidget` 也可直接复用。',
        api: {
          importPath: 'from qfluentwidgets import ListWidget, ListView, TreeWidget, TreeView, CycleListWidget'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtWidgets import QListWidgetItem
from qfluentwidgets import ListWidget

lw = ListWidget()
lw.addItem(QListWidgetItem("PushButton"))
lw.addItem(QListWidgetItem("ComboBox"))`
      },
      {
        id: 'TableWidget',
        name: 'TableWidget / TableView',
        aliases: ['TableView'],
        origin: 'official',
        images: [{ src: 'assets/official-data-views.png', alt: 'TableWidget 预览', caption: '共用数据视图图：右侧为标准 TableWidget' }],
        summary: '基础 Fluent 表格。若需要按列智能排序（含文件大小/时间），请使用下方 `SortableTableWidget`。',
        api: {
          importPath: 'from qfluentwidgets import TableWidget, TableView'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtWidgets import QTableWidgetItem
from qfluentwidgets import TableWidget

tbl = TableWidget()
tbl.setColumnCount(2)
tbl.setRowCount(1)
tbl.setHorizontalHeaderLabels(["组件", "数量"])
tbl.setItem(0, 0, QTableWidgetItem("Button"))
tbl.setItem(0, 1, QTableWidgetItem("26"))`
      },
      {
        id: 'SortableTableWidget',
        name: 'SortableTableWidget / SortableTableView',
        aliases: ['SortableTableView', 'SortableHeaderView'],
        origin: 'enhanced',
        images: [{ src: 'assets/sortable-table.png', alt: 'SortableTableWidget 智能排序表格实拍', caption: 'SortableTableWidget 三态表头排序与文件大小/日期适配' }],
        summary: '二开新增的可排序表格组件，配合 `SortableHeaderView`、`make_table_sortable()`、`get_file_sort_key()`、`create_file_sort_adapter()` 实现升序 → 降序 → 恢复原序的三态表头排序。',
        api: {
          importPath: 'from qfluentwidgets import SortableTableWidget, SortableTableView, SortableHeaderView, make_table_sortable, get_file_sort_key',
          methods: '`setSortKeyFunction(fn)`、`getSortColumn()`、`getSortOrder()`、`saveOriginalData()`',
          signals: '`SortableHeaderView.sortRequested(int, object)`'
        },
        codeKind: 'snippet',
        code: `from PySide6.QtWidgets import QTableWidgetItem
from qfluentwidgets import SortableTableWidget

table = SortableTableWidget()
table.setColumnCount(3)
table.setHorizontalHeaderLabels(["文件名", "大小", "修改时间"])
table.setRowCount(2)
table.setItem(0, 0, QTableWidgetItem("backup.tar.gz"))
table.setItem(0, 1, QTableWidgetItem("45.6 MB"))
table.setItem(0, 2, QTableWidgetItem("2024-01-07 07:30:00"))
table.setItem(1, 0, QTableWidgetItem("file.txt"))
table.setItem(1, 1, QTableWidgetItem("1.2 KB"))
table.setItem(1, 2, QTableWidgetItem("2024-01-15 10:30:00"))
table.saveOriginalData()`
      }
    ]
  },

  {
    id: 'tabs-scroll',
    title: '标签页、翻页与滚动',
    category: '数据视图与滚动',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.{tab_view, flip_view, pips_pager, scroll_area, scroll_bar, stacked_widget}',
    origin: 'official',
    lead: '提供多文档标签栏、轮播图片视图与代理、页码点指示、平滑滚动容器/代理及 Fluent 滚动条。',
    widgetGroups: [
      {
        title: '核心标签、翻页与滚动控件',
        widgets: [
          {
            id: 'TabBar',
            name: 'TabBar / TabWidget',
            aliases: ['TabWidget'],
            origin: 'official',
            images: [{ src: 'assets/tabs-scroll-preview.png', alt: 'TabBar / PipsPager / SmoothScrollArea 预览', caption: '上：TabBar；左下：PipsPager；右下：SmoothScrollArea' }],
            summary: '类似浏览器风格的可拖拽、可关闭标签栏与组合容器。',
            api: {
              importPath: 'from qfluentwidgets import TabBar, TabWidget, TabCloseButtonDisplayMode'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import TabBar, FluentIcon

tabs = TabBar()
tabs.addTab("t1", "日志", icon=FluentIcon.DOCUMENT)
tabs.addTab("t2", "性能", icon=FluentIcon.SPEED_HIGH)`
          },
          {
            id: 'SmoothScrollArea',
            name: 'ScrollArea / SingleDirectionScrollArea / SmoothScrollArea',
            aliases: ['ScrollArea', 'SingleDirectionScrollArea'],
            origin: 'official',
            images: [{ src: 'assets/tabs-scroll-preview.png', alt: 'SmoothScrollArea 滚动容器预览', caption: '共用图：右下为 SmoothScrollArea' }],
            summary: '`ScrollArea` 为透明底色 Fluent 滚动容器；`SingleDirectionScrollArea` 支持锁定单轴滚动；`SmoothScrollArea` 提供滚轮平滑阻尼。',
            api: {
              importPath: 'from qfluentwidgets import ScrollArea, SingleDirectionScrollArea, SmoothScrollArea'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import SmoothScrollArea

scroll = SmoothScrollArea()`
          },
          {
            id: 'SmoothScroll',
            name: 'SmoothScroll',
            origin: 'official',
            summary: '作用于 `QScrollArea` 的平滑滚动控制器，通过拦截滚轮事件并按 `SmoothMode` 阻尼插值驱动滚动条，支持开启动态帧率/缓动引擎。',
            api: {
              importPath: 'from qfluentwidgets import SmoothScroll, SmoothMode',
              signature: 'SmoothScroll(widget: QScrollArea, orient=Qt.Vertical, dynamicEngineEnabled=True)',
              methods: '`setSmoothMode(smoothMode)`、`setDynamicEngineEnabled(isEnabled)`'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea
from qfluentwidgets import SmoothScroll, SmoothMode

area = QScrollArea()
smooth = SmoothScroll(area, Qt.Vertical)
smooth.setSmoothMode(SmoothMode.COSINE)`
          },
          {
            id: 'SmoothScrollDelegate',
            name: 'SmoothScrollDelegate',
            origin: 'official',
            summary: '面向任意 `QAbstractScrollArea`（如 `QListView`、`QTreeWidget`、`QTextEdit`）的平滑滚动与 Fluent 滚动条挂载代理，可在不更换基类的前提下启用流畅滚动。',
            api: {
              importPath: 'from qfluentwidgets import SmoothScrollDelegate',
              signature: 'SmoothScrollDelegate(parent: QAbstractScrollArea, useAni=False)',
              methods: '`setVerticalScrollBarPolicy(policy)`、`setHorizontalScrollBarPolicy(policy)`、`eventFilter(obj, e)`'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtWidgets import QListWidget
from qfluentwidgets import SmoothScrollDelegate

lw = QListWidget()
lw.addItems([f"条目 {i}" for i in range(50)])
delegate = SmoothScrollDelegate(lw, useAni=True)`
          },
          {
            id: 'FlipAndPager',
            name: 'FlipView / PipsPager / TransitionStackedWidget',
            aliases: ['FlipView', 'HorizontalFlipView', 'VerticalFlipView', 'PipsPager', 'HorizontalPipsPager', 'VerticalPipsPager', 'PopUpAniStackedWidget', 'OpacityAniStackedWidget', 'TransitionStackedWidget', 'EntranceTransitionStackedWidget', 'DrillInTransitionStackedWidget'],
            origin: 'official',
            images: [{ src: 'assets/flip-pager-preview.png', alt: 'HorizontalFlipView 与 PipsPager 组合预览', caption: '上：HorizontalFlipView 图片轮播；下：PipsPager 页码点指示（堆栈动画切换容器为无固定外观的页面容器）' }],
            summary: '轮播支持 `FlipView` / `HorizontalFlipView` / `VerticalFlipView`；翻页指示支持 `PipsPager` / `HorizontalPipsPager` / `VerticalPipsPager`；切换动画堆栈含 `PopUpAniStackedWidget`、`OpacityAniStackedWidget`、`TransitionStackedWidget`、`EntranceTransitionStackedWidget`、`DrillInTransitionStackedWidget`。',
            api: {
              importPath: 'from qfluentwidgets import HorizontalFlipView, VerticalFlipView, PipsPager, HorizontalPipsPager, VerticalPipsPager, PopUpAniStackedWidget, OpacityAniStackedWidget, TransitionStackedWidget'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import PipsPager

pager = PipsPager()
pager.setPageNumber(6)
pager.setCurrentIndex(2)`
          },
          {
            id: 'FlipImageDelegate',
            name: 'FlipImageDelegate',
            origin: 'official',
            summary: '`FlipView` 的默认图片绘制代理（继承 `QStyledItemDelegate`），负责圆角裁切与按比例渲染轮播图片。可通过 `setBorderRadius()` 调整圆角或继承自定义绘制逻辑。',
            api: {
              importPath: 'from qfluentwidgets import FlipImageDelegate',
              signature: 'FlipImageDelegate(parent=None)',
              methods: '`itemSize(index)`、`setBorderRadius(radius)`、`paint(painter, option, index)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import HorizontalFlipView, FlipImageDelegate

flip = HorizontalFlipView()
delegate = FlipImageDelegate(flip)
delegate.setBorderRadius(10)
flip.setItemDelegate(delegate)`
          }
        ]
      },
      {
        title: '子类与基类速查',
        widgets: [
          {
            id: 'ScrollBar',
            name: 'ScrollBar',
            origin: 'official',
            summary: '悬浮式 Fluent 滚动条（继承 `QWidget`），默认窄条显示、悬停自动展开，支持自定义滑块/箭头/轨道颜色与显示模式。',
            api: {
              importPath: 'from qfluentwidgets import ScrollBar',
              signature: 'ScrollBar(orient: Qt.Orientation, parent: QAbstractScrollArea)',
              methods: '`setValue(value)`、`setRange(min, max)`、`setPageStep(step)`、`setSingleStep(step)`、`setHandleColor(light, dark)`、`setArrowColor(light, dark)`、`setGrooveColor(light, dark)`、`setHandleDisplayMode(mode)`、`expand()`、`collapse()`、`setForceHidden(isHidden)`',
              signals: '`rangeChanged(tuple)`、`valueChanged(int)`、`sliderPressed()`、`sliderReleased()`、`sliderMoved()`'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea
from qfluentwidgets import ScrollBar

area = QScrollArea()
bar = ScrollBar(Qt.Vertical, area)`
          },
          {
            id: 'SmoothScrollBar',
            name: 'SmoothScrollBar',
            origin: 'official',
            summary: '继承 `ScrollBar` 的平滑滚动条，内置属性动画实现 `scrollValue()` / `scrollTo()` 缓动滚动。',
            api: {
              importPath: 'from qfluentwidgets import SmoothScrollBar',
              signature: 'SmoothScrollBar(orient: Qt.Orientation, parent)',
              methods: '`setValue(value, useAni=True)`、`scrollValue(value, useAni=True)`、`scrollTo(value, useAni=True)`、`resetValue(value)`、`setScrollAnimation(duration, easing=QEasingCurve.OutCubic)`',
              signals: '继承 `ScrollBar` 信号'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtCore import Qt, QEasingCurve
from PySide6.QtWidgets import QScrollArea
from qfluentwidgets import SmoothScrollBar

area = QScrollArea()
bar = SmoothScrollBar(Qt.Vertical, area)
bar.setScrollAnimation(350, QEasingCurve.OutCubic)`
          }
        ]
      }
    ]
  },

  {
    id: 'date-time',
    title: '日期与时间',
    category: '日期与弹窗',
    topGroup: 'official',
    module: 'qfluentwidgets.components.date_time',
    origin: 'official',
    lead: '提供下拉日历选择器以及中英文滚轮式日期/时间选择器，文末附带 `DatePickerBase` 与 `TimePickerBase` 基类速查。',
    widgetGroups: [
      {
        title: '日期与时间控件',
        widgets: [
          {
            id: 'CalendarPicker',
            name: 'CalendarPicker / FastCalendarPicker',
            aliases: ['FastCalendarPicker'],
            origin: 'official',
            images: [{ src: 'assets/official-datetime.png', alt: '日期时间控件组合预览', caption: '上：CalendarPicker / TimePicker；下：DatePicker / ZhDatePicker' }],
            summary: '点击弹出月历视图；`FastCalendarPicker` 优化大跨度年份快速跳转。',
            api: {
              importPath: 'from qfluentwidgets import CalendarPicker, FastCalendarPicker',
              signals: '`dateChanged(QDate)`'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtCore import QDate
from qfluentwidgets import CalendarPicker

cp = CalendarPicker()
cp.setDate(QDate(2026, 12, 23))`
          },
          {
            id: 'DatePicker',
            name: 'DatePicker / ZhDatePicker / TimePicker / AMTimePicker',
            aliases: ['ZhDatePicker', 'TimePicker', 'AMTimePicker'],
            origin: 'official',
            images: [{ src: 'assets/official-datetime.png', alt: '滚轮日期时间选择器预览', caption: '共用日期时间图' }],
            summary: '滚轮式日期/时间选择器，`ZhDatePicker` 使用年月日中文列序，`AMTimePicker` 提供 12 小时制选择。',
            api: {
              importPath: 'from qfluentwidgets import DatePicker, ZhDatePicker, TimePicker, AMTimePicker'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtCore import QDate, QTime
from qfluentwidgets import ZhDatePicker, TimePicker

dp = ZhDatePicker()
dp.setDate(QDate(2026, 12, 23))
tp = TimePicker()
tp.setTime(QTime(14, 30))`
          }
        ]
      },
      {
        title: '子类与基类速查',
        widgets: [
          {
            id: 'DatePickerBase',
            name: 'DatePickerBase',
            origin: 'official',
            summary: '`DatePicker` 与 `ZhDatePicker` 的公共基类（继承 `PickerBase`），封装日期读写与年/月/日列格式化器（`PickerColumnFormatter`）接口。',
            api: {
              importPath: 'from qfluentwidgets import DatePickerBase',
              signature: 'DatePickerBase(parent=None)',
              methods: '`getDate()`、`setDate(date: QDate)`、`setYearFormatter(formatter)`、`setMonthFormatter(formatter)`、`setDayFormatter(formatter)`、`yearFormatter()`、`monthFormatter()`、`dayFormatter()`',
              signals: '`dateChanged(QDate)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import DatePickerBase

class CustomDatePicker(DatePickerBase):
    def __init__(self, parent=None):
        super().__init__(parent)`
          },
          {
            id: 'TimePickerBase',
            name: 'TimePickerBase',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '`TimePicker` 与 `AMTimePicker` 的公共基类（继承 `PickerBase`），管理 `QTime` 读写及秒列显示开关。',
            api: {
              importPath: 'from qfluentwidgets.components.date_time.time_picker import TimePickerBase',
              signature: 'TimePickerBase(parent=None, showSeconds=False)',
              methods: '`getTime()`、`setTime(time: QTime)`、`isSecondVisible()`、`setSecondVisible(isVisible)`',
              signals: '`timeChanged(QTime)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.components.date_time.time_picker import TimePickerBase

class CustomTimePicker(TimePickerBase):
    def __init__(self, parent=None):
        super().__init__(parent, showSeconds=True)`
          }
        ]
      }
    ]
  },

  {
    id: 'dialogs',
    title: '弹窗与对话框',
    category: '日期与弹窗',
    topGroup: 'official',
    module: 'qfluentwidgets.components.dialog_box',
    origin: 'official',
    lead: '基于遮罩层的 Fluent 模态对话框体系。扩展取色组件（`CircleColorPicker`、`ScreenColorPicker` 等）详见左侧「扩展颜色选择器」。',
    widgetGroups: [
      {
        title: '对话框控件',
        widgets: [
          {
            id: 'MessageBox',
            name: 'MessageBox / Dialog / MessageDialog / MessageBoxBase',
            aliases: ['Dialog', 'MessageDialog', 'MessageBoxBase'],
            origin: 'official',
            images: [{ src: 'assets/dialogs-preview.png', alt: 'MessageBoxBase 表单对话框预览', caption: 'RenameDialog（继承 MessageBoxBase）表单外观预览' }],
            summary: '`MessageBox` 在父窗口内弹出带遮罩提示框；`Dialog` 为独立无边框弹窗；`MessageDialog` 为简化消息框；自定义表单请继承 `MessageBoxBase`。注意 `MessageBoxBase` 构造时必须传入有效的 `parent`（内部调用 `parent.width()`）。',
            api: {
              importPath: 'from qfluentwidgets import MessageBox, Dialog, MessageDialog, MessageBoxBase, SubtitleLabel, LineEdit',
              methods: '`validate()`、`exec()`、`widget.setMinimumWidth(px)`'
            },
            codeKind: 'standalone',
            code: `import sys
from PySide6.QtWidgets import QApplication, QWidget
from qfluentwidgets import MessageBoxBase, SubtitleLabel, LineEdit

class RenameDialog(MessageBoxBase):
    def __init__(self, parent):
        super().__init__(parent)
        self.titleLabel = SubtitleLabel("重命名项目", self)
        self.nameEdit = LineEdit(self)
        self.nameEdit.setPlaceholderText("输入新名称")
        self.viewLayout.addWidget(self.titleLabel)
        self.viewLayout.addWidget(self.nameEdit)
        self.widget.setMinimumWidth(360)

    def validate(self):
        return bool(self.nameEdit.text().strip())

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = QWidget()
    window.resize(640, 480)
    window.show()
    dlg = RenameDialog(window)
    print("accepted:", dlg.exec())`
          },
          {
            id: 'FolderListDialog',
            name: 'FolderListDialog / ColorDialog',
            aliases: ['ColorDialog'],
            origin: 'official',
            images: [
              { src: 'assets/folder-list-dialog-preview.png', alt: 'FolderListDialog 目录管理对话框预览', caption: 'FolderListDialog：目录白名单列表管理弹窗' },
              { src: 'assets/folder-color-dialog-preview.png', alt: 'ColorDialog 取色对话框预览', caption: 'ColorDialog：HSV 色盘与 RGB/HEX 取色对话框' }
            ],
            summary: '`FolderListDialog` 管理目录列表；`ColorDialog` 提供 HSV 色盘、RGB/HEX 输入与透明通道调节（同样需传入有效父窗口）。',
            api: {
              importPath: 'from qfluentwidgets import FolderListDialog, ColorDialog',
              signals: '`ColorDialog.colorChanged(QColor)`'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtGui import QColor
from qfluentwidgets import ColorDialog

# window 为有效的父级 QWidget
dlg = ColorDialog(QColor("#009faa"), "选择主题色", window, enableAlpha=False)
dlg.colorChanged.connect(lambda c: print(c.name()))`
          }
        ]
      },
      {
        title: '子类与基类速查',
        widgets: [
          {
            id: 'MaskDialogBase',
            name: 'MaskDialogBase',
            origin: 'official',
            summary: '带半透明遮罩层与柔和阴影的对话框基类（继承 `QDialog`），`MessageBoxBase`、`ColorDialog`、`FolderListDialog` 均基于此类构建。支持拖拽移动与点击遮罩关闭。',
            api: {
              importPath: 'from qfluentwidgets import MaskDialogBase',
              signature: 'MaskDialogBase(parent=None)',
              methods: '`setShadowEffect(blurRadius=60, offset=(0, 10), color=...)`、`setMaskColor(color)`、`setClosableOnMaskClicked(isClosable)`、`isClosableOnMaskClicked()`、`setDraggable(draggable)`、`isDraggable()`、`done(code)`'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtWidgets import QVBoxLayout
from qfluentwidgets import MaskDialogBase, BodyLabel, PrimaryPushButton

class CustomMaskDialog(MaskDialogBase):
    def __init__(self, parent):
        super().__init__(parent)
        self.setClosableOnMaskClicked(True)
        self.setDraggable(True)
        lay = QVBoxLayout(self.widget)
        lay.addWidget(BodyLabel("自定义遮罩弹窗内容", self.widget))
        ok = PrimaryPushButton("关闭", self.widget)
        ok.clicked.connect(self.accept)
        lay.addWidget(ok)`
          }
        ]
      }
    ]
  },

  {
    id: 'settings',
    title: '设置卡片',
    category: '设置、材质与媒体',
    topGroup: 'official',
    module: 'qfluentwidgets.components.settings',
    origin: 'official',
    lead: '面向软件设置页面的开箱即用卡片组，支持直接绑定 `qconfig` 实现自动持久化。',
    widgets: [
      {
        id: 'SettingCardGroup',
        name: 'SettingCardGroup / SettingCard 系列',
        aliases: ['SettingCard', 'SwitchSettingCard', 'ComboBoxSettingCard', 'RangeSettingCard', 'PushSettingCard', 'PrimaryPushSettingCard', 'HyperlinkCard', 'ColorSettingCard', 'CustomColorSettingCard', 'OptionsSettingCard', 'FolderListSettingCard', 'ExpandSettingCard', 'ExpandGroupSettingCard', 'SimpleExpandGroupSettingCard'],
        origin: 'official',
        images: [{ src: 'assets/official-settings.png', alt: '设置卡片组真实渲染预览', caption: 'SettingCardGroup + Switch / ComboBox / Range SettingCard' }],
        summary: '完整家族包括：`SettingCard`、`SwitchSettingCard`、`ComboBoxSettingCard`、`RangeSettingCard`、`PushSettingCard`、`PrimaryPushSettingCard`、`HyperlinkCard`、`ColorSettingCard`、`CustomColorSettingCard`、`OptionsSettingCard`、`FolderListSettingCard`、`ExpandSettingCard`、`ExpandGroupSettingCard`、`SimpleExpandGroupSettingCard`。',
        api: {
          importPath: 'from qfluentwidgets import SettingCardGroup, SettingCard, SwitchSettingCard, ComboBoxSettingCard, RangeSettingCard, PushSettingCard, PrimaryPushSettingCard, HyperlinkCard, ColorSettingCard, CustomColorSettingCard, OptionsSettingCard, FolderListSettingCard, ExpandSettingCard, ExpandGroupSettingCard, SimpleExpandGroupSettingCard, FluentIcon',
          methods: '`group.addSettingCard(card)`、`group.addSettingCards(cards)`'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import SettingCardGroup, SwitchSettingCard, FluentIcon

group = SettingCardGroup("常规")
auto_check = SwitchSettingCard(
    icon=FluentIcon.UPDATE,
    title="启动时检查更新",
    content="自动拉取最新兼容版本信息"
)
group.addSettingCard(auto_check)`
      },
      {
        id: 'AcrylicComboBoxSettingCard',
        name: 'AcrylicComboBoxSettingCard',
        origin: 'official',
        extraDep: '子模块导入',
        summary: '使用 `AcrylicComboBox` 弹出亚克力下拉菜单的设置卡片（继承 `SettingCard`），直接绑定 `OptionsConfigItem` 实现配置读写。',
        api: {
          importPath: 'from qfluentwidgets.components.material import AcrylicComboBoxSettingCard',
          signature: 'AcrylicComboBoxSettingCard(configItem: OptionsConfigItem, icon, title, content=None, texts=None, parent=None)',
          methods: '`setValue(value)`'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import FluentIcon, qconfig
from qfluentwidgets.components.material import AcrylicComboBoxSettingCard

card = AcrylicComboBoxSettingCard(
    configItem=qconfig.themeMode,
    icon=FluentIcon.BRUSH,
    title="应用主题",
    content="选择浅色、深色或跟随系统",
    texts=["浅色", "深色", "跟随系统"],
)`
      }
    ]
  },

  {
    id: 'material-media',
    title: '亚克力与多媒体',
    category: '设置、材质与媒体',
    topGroup: 'official',
    module: 'qfluentwidgets.components.material / qfluentwidgets.multimedia',
    origin: 'official',
    extraDep: '非顶层导出 / 部分需 [full]',
    lead: '这两个子包默认不在顶层 `qfluentwidgets` 自动导出，请显式从子包导入。文末附带亚克力菜单变体与多媒体基类速查表。',
    widgetGroups: [
      {
        title: '核心亚克力与多媒体组件',
        widgets: [
          {
            id: 'Acrylic',
            name: 'AcrylicMenu / AcrylicLineEdit / AcrylicComboBox / AcrylicLabel',
            aliases: ['AcrylicMenu', 'AcrylicLineEdit', 'AcrylicSearchLineEdit', 'AcrylicComboBox', 'AcrylicEditableComboBox', 'AcrylicFlyout', 'AcrylicToolTip', 'AcrylicLabel'],
            origin: 'official',
            extraDep: 'AcrylicLabel 需 [full]',
            images: [{ src: 'assets/material-media-preview.png', alt: '亚克力输入与多媒体控制条预览', caption: '上：AcrylicLineEdit / AcrylicComboBox；下：SimpleMediaPlayBar' }],
            summary: '`components.material` 提供 `AcrylicMenu`、`AcrylicLineEdit`、`AcrylicSearchLineEdit`、`AcrylicComboBox`、`AcrylicEditableComboBox`、`AcrylicFlyout`、`AcrylicToolTip` 等。`AcrylicLabel` 位于 `qfluentwidgets.components.widgets.acrylic_label`，依赖 `scipy`/`pillow`/`colorthief`。',
            api: {
              importPath: 'from qfluentwidgets.components.material import AcrylicMenu, AcrylicLineEdit, AcrylicSearchLineEdit, AcrylicComboBox, AcrylicEditableComboBox, AcrylicFlyout, AcrylicToolTip'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.components.material import AcrylicMenu
from qfluentwidgets import Action, FluentIcon

# window 为父级 QWidget
menu = AcrylicMenu(parent=window)
menu.addAction(Action(FluentIcon.SYNC, "刷新"))`
          },
          {
            id: 'AcrylicBrush',
            name: 'AcrylicBrush',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '亚克力效果核心画刷（支持 DPR 裁剪、异步模糊与有界缓存），可在任意 `QWidget.paintEvent()` 中抓取背景并绘制半透明毛玻璃纹理与噪点叠加。',
            api: {
              importPath: 'from qfluentwidgets.components.widgets.acrylic_label import AcrylicBrush',
              signature: 'AcrylicBrush(device: QWidget, blurRadius: int, tintColor=QColor(242, 242, 242, 150), luminosityColor=QColor(255, 255, 255, 10), noiseOpacity=0.03)',
              methods: '`setBlurRadius(radius)`、`setTintColor(color)`、`setLuminosityColor(color)`、`setClipPath(path)`、`setImage(image)`、`grabImage(rect, host=None, asyncBlur=True)`、`paint(painter=None)`、`isAvailable()`、`invalidateCache()`、`dispose()`、`waitForBlur(timeoutMs=2000)`'
            },
            notes: [
              '也可通过 `from qfluentwidgets.components.material import AcrylicBrush` 导入同一实现。',
              '当模糊依赖不可用或材质策略禁用弹窗特效时会自动降级为纯色表面，避免绘制崩溃。'
            ],
            codeKind: 'snippet',
            code: `from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget
from qfluentwidgets.components.widgets.acrylic_label import AcrylicBrush

class FrostedPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.brush = AcrylicBrush(
            self, blurRadius=25, tintColor=QColor(255, 255, 255, 160)
        )

    def paintEvent(self, e):
        painter = QPainter(self)
        self.brush.paint(painter)
        super().paintEvent(e)`
          },
          {
            id: 'AcrylicWidget',
            name: 'AcrylicWidget',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '亚克力混入基类，内置 `self.acrylicBrush = AcrylicBrush(self, 30)` 并在 `paintEvent` 中自动适配亮/暗主题与弹窗材质策略。重写 `acrylicClipPath()` 可定制圆角裁剪区域。',
            api: {
              importPath: 'from qfluentwidgets.components.material import AcrylicWidget',
              signature: 'AcrylicWidget(*args, **kwargs)',
              methods: '`acrylicClipPath() -> QPainterPath`'
            },
            codeKind: 'snippet',
            code: `from PySide6.QtGui import QPainterPath
from PySide6.QtWidgets import QWidget
from qfluentwidgets.components.material import AcrylicWidget

class AcrylicCard(AcrylicWidget, QWidget):
    def acrylicClipPath(self):
        path = QPainterPath()
        path.addRoundedRect(self.rect(), 8, 8)
        return path`
          },
          {
            id: 'Multimedia',
            name: 'MediaPlayer / StandardMediaPlayBar / SimpleMediaPlayBar / VideoWidget',
            aliases: ['MediaPlayer', 'StandardMediaPlayBar', 'SimpleMediaPlayBar', 'VideoWidget'],
            origin: 'official',
            images: [{ src: 'assets/material-media-preview.png', alt: 'SimpleMediaPlayBar 预览', caption: '共用图：下方为 SimpleMediaPlayBar 播放控制条' }],
            summary: '基于 `QtMultimedia` 的音频与视频播放组件。',
            api: {
              importPath: 'from qfluentwidgets.multimedia import MediaPlayer, VideoWidget, StandardMediaPlayBar, SimpleMediaPlayBar'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.multimedia import VideoWidget, StandardMediaPlayBar, SimpleMediaPlayBar

video = VideoWidget()
bar_std = StandardMediaPlayBar()
bar_simple = SimpleMediaPlayBar()`
          }
        ]
      },
      {
        title: '子类与基类速查',
        widgets: [
          {
            id: 'AcrylicCheckableMenu',
            name: 'AcrylicCheckableMenu',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '亚克力可选中菜单（多继承 `AcrylicMenuBase` 与 `CheckableMenu`），支持勾选或单选指示器。',
            api: {
              importPath: 'from qfluentwidgets.components.material import AcrylicCheckableMenu',
              signature: "AcrylicCheckableMenu(title='', parent=None, indicatorType=MenuIndicatorType.CHECK)",
              methods: '`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import Action, MenuIndicatorType
from qfluentwidgets.components.material import AcrylicCheckableMenu

menu = AcrylicCheckableMenu(indicatorType=MenuIndicatorType.CHECK)
act = Action("启用自动保存", checkable=True)
menu.addAction(act)`
          },
          {
            id: 'AcrylicSystemTrayMenu',
            name: 'AcrylicSystemTrayMenu',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '面向系统托盘的亚克力圆角菜单（继承 `AcrylicMenu`）。',
            api: {
              importPath: 'from qfluentwidgets.components.material import AcrylicSystemTrayMenu',
              signature: "AcrylicSystemTrayMenu(title='', parent=None)",
              methods: '继承 `AcrylicMenu` 与 `RoundMenu` 方法'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import Action
from qfluentwidgets.components.material import AcrylicSystemTrayMenu

tray_menu = AcrylicSystemTrayMenu()
tray_menu.addAction(Action("显示主窗口"))`
          },
          {
            id: 'AcrylicCheckableSystemTrayMenu',
            name: 'AcrylicCheckableSystemTrayMenu',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '支持选中态指示的系统托盘亚克力菜单（继承 `AcrylicCheckableMenu`）。',
            api: {
              importPath: 'from qfluentwidgets.components.material import AcrylicCheckableSystemTrayMenu',
              signature: "AcrylicCheckableSystemTrayMenu(title='', parent=None, indicatorType=MenuIndicatorType.CHECK)",
              methods: '继承 `AcrylicCheckableMenu` 方法'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import Action
from qfluentwidgets.components.material import AcrylicCheckableSystemTrayMenu

menu = AcrylicCheckableSystemTrayMenu()
menu.addAction(Action("静音", checkable=True))`
          },
          {
            id: 'AcrylicCompleterMenu',
            name: 'AcrylicCompleterMenu',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '用于 `AcrylicLineEdit` 的亚克力自动补全菜单（多继承 `AcrylicMenuBase` 与 `CompleterMenu`）。',
            api: {
              importPath: 'from qfluentwidgets.components.material.acrylic_menu import AcrylicCompleterMenu',
              signature: 'AcrylicCompleterMenu(lineEdit: LineEdit)',
              methods: '`setItems(items)`、`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.components.material import AcrylicLineEdit
from qfluentwidgets.components.material.acrylic_menu import AcrylicCompleterMenu

edit = AcrylicLineEdit()
completer = AcrylicCompleterMenu(edit)
completer.setItems(["Mica", "Acrylic", "Solid"])`
          },
          {
            id: 'AcrylicLineEditMenu',
            name: 'AcrylicLineEditMenu',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '单行输入框的亚克力右键菜单（多继承 `AcrylicMenuBase` 与 `LineEditMenu`）。',
            api: {
              importPath: 'from qfluentwidgets.components.material import AcrylicLineEditMenu',
              signature: 'AcrylicLineEditMenu(parent: QLineEdit)',
              methods: '`exec(pos, ani=True, aniType=MenuAnimationType.DROP_DOWN)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.components.material import AcrylicLineEdit, AcrylicLineEditMenu

edit = AcrylicLineEdit()
menu = AcrylicLineEditMenu(edit)`
          },
          {
            id: 'MediaPlayerBase',
            name: 'MediaPlayerBase',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '媒体播放器抽象基类（继承 `QObject`），统一封装播放状态、进度、倍速、音量与视频输出信号与方法。',
            api: {
              importPath: 'from qfluentwidgets.multimedia import MediaPlayerBase',
              signature: 'MediaPlayerBase(parent=None)',
              methods: '`play()`、`pause()`、`stop()`、`isPlaying()`、`setSource(url)`、`setPosition(pos)`、`setVolume(volume)`、`setMuted(isMuted)`、`setPlaybackRate(rate)`、`setVideoOutput(output)`',
              signals: '`mediaStatusChanged`、`playbackRateChanged`、`positionChanged`、`durationChanged`、`sourceChanged`、`volumeChanged`、`mutedChanged`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.multimedia import MediaPlayerBase

class CustomPlayer(MediaPlayerBase):
    pass`
          },
          {
            id: 'MediaPlayBarBase',
            name: 'MediaPlayBarBase',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '媒体播放控制栏基类（继承 `QWidget`），`SimpleMediaPlayBar` 与 `StandardMediaPlayBar` 均继承此类并绑定 `MediaPlayerBase`。',
            api: {
              importPath: 'from qfluentwidgets.multimedia.media_play_bar import MediaPlayBarBase',
              signature: 'MediaPlayBarBase(parent=None)',
              methods: '`setMediaPlayer(player)`、`fadeIn()`、`fadeOut()`、`play()`、`pause()`、`stop()`、`togglePlayState()`、`setVolume(volume)`、`setPosition(position)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.multimedia.media_play_bar import MediaPlayBarBase

class CustomPlayBar(MediaPlayBarBase):
    def __init__(self, parent=None):
        super().__init__(parent)`
          },
          {
            id: 'MediaPlayBarButton',
            name: 'MediaPlayBarButton',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '播放栏内使用的透明工具按钮（继承 `TransparentToolButton`），统一播放/暂停/音量等图标按钮外观。',
            api: {
              importPath: 'from qfluentwidgets.multimedia import MediaPlayBarButton',
              signature: 'MediaPlayBarButton(parent=None)',
              methods: '继承 `TransparentToolButton` 方法'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets import FluentIcon
from qfluentwidgets.multimedia import MediaPlayBarButton

btn = MediaPlayBarButton()
btn.setIcon(FluentIcon.PLAY)`
          },
          {
            id: 'VolumeView',
            name: 'VolumeView',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '音量调节弹出视图（继承 `FlyoutViewBase`），内置静音按钮与音量滑动条，配合播放栏 `Flyout` 使用。',
            api: {
              importPath: 'from qfluentwidgets.multimedia.media_play_bar import VolumeView',
              signature: 'VolumeView(parent=None)',
              methods: '`setMuted(isMute)`、`setVolume(volume)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.multimedia.media_play_bar import VolumeView

vol = VolumeView()
vol.setVolume(60)`
          },
          {
            id: 'GraphicsVideoItem',
            name: 'GraphicsVideoItem',
            origin: 'official',
            extraDep: '子模块导入',
            summary: '`VideoWidget` 内部使用的视频图元（继承 `QGraphicsVideoItem`），重写 `paint()` 以配合流畅圆角与渲染控制。',
            api: {
              importPath: 'from qfluentwidgets.multimedia.video_widget import GraphicsVideoItem',
              signature: 'GraphicsVideoItem(*args, **kwargs)',
              methods: '`paint(painter, option, widget)`'
            },
            codeKind: 'snippet',
            code: `from qfluentwidgets.multimedia.video_widget import GraphicsVideoItem

item = GraphicsVideoItem()`
          }
        ]
      }
    ]
  },

  {
    id: 'common-utils',
    title: '主题、配置与路由',
    category: '通用与扩展图标',
    topGroup: 'official',
    module: 'qfluentwidgets.common',
    origin: 'official',
    lead: '提供全局配置持久化、主题切换与系统深浅色监听、页面路由与国际化翻译（非视觉 API）。专题详解请分别查阅 [图标指南](#/icon)、[主题与样式](#/theme)、[QConfig 配置](#/config) 与 [国际化与翻译](#/i18n)。',
    widgets: [
      {
        id: 'ThemeAndConfig',
        name: 'setTheme / setThemeColor / qconfig / FluentTranslator',
        origin: 'official',
        summary: '全局控制主题与主强调色，配合 `SystemThemeListener` 实现跟随系统动态切换；`qconfig` 提供 JSON 配置读写与校验器（`BoolValidator`、`OptionsValidator`、`RangeValidator`）。',
        api: {
          importPath: 'from qfluentwidgets import setTheme, toggleTheme, setThemeColor, Theme, SystemThemeListener, FluentTranslator, qconfig, qrouter'
        },
        codeKind: 'snippet',
        code: `from qfluentwidgets import (
    setTheme, setThemeColor, Theme,
    SystemThemeListener, FluentTranslator
)

# app 为 QApplication，window 为主窗口实例
setTheme(Theme.AUTO)
setThemeColor("#009faa")
translator = FluentTranslator()
app.installTranslator(translator)

listener = SystemThemeListener(window)
listener.start()`
      }
    ]
  }
];
