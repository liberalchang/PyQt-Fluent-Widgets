window.DOCS_OFFICIAL = [
  {
    id: 'buttons',
    title: '按钮',
    category: '基本输入',
    topGroup: 'official',
    module: 'qfluentwidgets.components.widgets.button',
    importHint: 'from qfluentwidgets import PushButton, PrimaryPushButton, ...',
    origin: 'official',
    lead: '提供 26 个官方导出按钮类，覆盖标准、主强调、透明、超链接、切换开关、胶囊、下拉与拆分按钮。下表与条目仅收录当前仓库源码实际存在的类。',
    widgetGroups: [
      {
        title: '普通按钮',
        widgets: [
          {
            id: 'PushButton',
            name: 'PushButton',
            origin: 'official',
            images: [{ src: 'assets/official-buttons-basic.png', alt: '基础按钮系列真实 Qt 渲染预览', caption: 'PushButton / ToolButton / Primary / Transparent / Hyperlink 预览' }],
            summary: '用于显示文本（可选前置图标）的标准 Fluent 按钮，接口兼容 `QPushButton`，适合工具区与表单次要操作。',
            difference: '相比 `PrimaryPushButton` 视觉权重更低，适合「取消」「重置」等非主操作；纯图标场景请使用 `ToolButton`。',
            api: {
              importPath: 'from qfluentwidgets import PushButton, FluentIcon',
              signature: 'PushButton(icon, text, parent=None) | PushButton(text, parent=None)',
              methods: '`setIcon(icon)`、`setText(text)`、`setIconSize(size)`',
              signals: '继承 `QPushButton.clicked`',
              scenes: '对话框次要按钮、列表项操作按钮'
            },
            examples: [
              {
                label: '不带图标与带图标的按钮',
                code: `from qfluentwidgets import PushButton, FluentIcon

btn_text = PushButton("Standard")
btn_icon = PushButton(FluentIcon.FOLDER, "With icon")`
              }
            ]
          },
          {
            id: 'ToolButton',
            name: 'ToolButton',
            origin: 'official',
            summary: '仅显示图标的紧凑型按钮，适合工具栏、卡片右上角或表格操作列。',
            difference: '默认不展示文字，宽高更小；若需突出显示关键图标动作请用 `PrimaryToolButton`。',
            api: {
              importPath: 'from qfluentwidgets import ToolButton, FluentIcon',
              signature: 'ToolButton(icon, parent=None)',
              methods: '`setIcon(icon)`、`setIconSize(QSize)`',
              scenes: '设置、关闭、更多操作等图标入口'
            },
            code: `from qfluentwidgets import ToolButton, FluentIcon

btn = ToolButton(FluentIcon.SETTING)`
          },
          {
            id: 'PrimaryPushButton',
            name: 'PrimaryPushButton',
            origin: 'official',
            summary: '使用主题强调色填充的主操作按钮，自动跟随 `setThemeColor()` 变化。',
            difference: '一个视图区域通常只放置 1 个主操作按钮（如「保存」「提交」「立即运行」），其余动作使用 `PushButton` 或 `TransparentPushButton`。',
            api: {
              importPath: 'from qfluentwidgets import PrimaryPushButton, FluentIcon',
              signature: 'PrimaryPushButton(icon, text, parent=None) | PrimaryPushButton(text, parent=None)',
              scenes: '表单提交、弹窗确认、主 CTA'
            },
            code: `from qfluentwidgets import PrimaryPushButton, FluentIcon

btn = PrimaryPushButton(FluentIcon.UPDATE, "检查更新")`
          },
          {
            id: 'PrimaryToolButton',
            name: 'PrimaryToolButton',
            origin: 'official',
            summary: '带主题强调色背景的纯图标按钮，使用方式与 `QToolButton` 一致。',
            difference: '比 `ToolButton` 更具焦点权重，常用于发送消息、开始执行等图标型主动作。',
            api: {
              importPath: 'from qfluentwidgets import PrimaryToolButton, FluentIcon',
              signature: 'PrimaryToolButton(icon, parent=None)',
              scenes: '发送按钮、启动按钮'
            },
            code: `from PySide6.QtGui import QIcon
from qfluentwidgets import PrimaryToolButton, FluentIcon

PrimaryToolButton(FluentIcon.SEND)
PrimaryToolButton(QIcon("/path/to/icon.png"))`
          },
          {
            id: 'TransparentPushButton',
            name: 'TransparentPushButton',
            origin: 'official',
            summary: '默认无边框无底色、悬停时浮现柔和背景的文本/图标按钮。',
            difference: '在工具条或卡片底部比 `PushButton` 更轻盈，减少视觉噪声。',
            api: {
              importPath: 'from qfluentwidgets import TransparentPushButton, FluentIcon',
              signature: 'TransparentPushButton(icon, text, parent=None) | TransparentPushButton(text, parent=None)',
              scenes: '辅助导航、轻量操作栏'
            },
            code: `from qfluentwidgets import TransparentPushButton, FluentIcon

TransparentPushButton("Transparent")
TransparentPushButton(FluentIcon.BOOK_SHELF, "查看文档")`
          },
          {
            id: 'TransparentToolButton',
            name: 'TransparentToolButton',
            origin: 'official',
            summary: '透明背景的纯图标按钮，广泛用于标题栏、工具栏与消息操作条。',
            api: {
              importPath: 'from qfluentwidgets import TransparentToolButton, FluentIcon',
              signature: 'TransparentToolButton(icon, parent=None)',
              scenes: '更多菜单、复制图标按钮'
            },
            code: `from qfluentwidgets import TransparentToolButton, FluentIcon

more_btn = TransparentToolButton(FluentIcon.MORE)`
          },
          {
            id: 'HyperlinkButton',
            name: 'HyperlinkButton',
            origin: 'official',
            summary: '强调色文字超链接按钮，点击后默认通过系统浏览器打开目标 URL。',
            difference: '内嵌于正文行内时推荐使用 `HyperlinkLabel`；独立动作区使用 `HyperlinkButton`。',
            api: {
              importPath: 'from qfluentwidgets import HyperlinkButton, FluentIcon',
              signature: 'HyperlinkButton(url: str, text: str, parent=None, icon=None)',
              methods: '`setUrl(url)`、`getUrl()`'
            },
            code: `from qfluentwidgets import HyperlinkButton, FluentIcon

link = HyperlinkButton(
    "https://liberalchang.github.io/PyQt-Fluent-Widgets/",
    "在线文档",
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
            name: 'TogglePushButton / ToggleToolButton',
            origin: 'official',
            images: [{ src: 'assets/official-buttons-toggle.png', alt: '切换与胶囊按钮预览', caption: 'TogglePushButton / TransparentToggle / PillPushButton / PillToolButton' }],
            summary: '可保持按下/选中状态的切换按钮（继承 `ToggleButton`），选中态以主题强调色呈现；透明变体为 `TransparentTogglePushButton` 与 `TransparentToggleToolButton`。',
            difference: '与 `SwitchButton` 相比更适合工具栏状态（如「置顶」「加粗」「筛选模式」）；纯圆形标签切换请选 `PillPushButton`。',
            api: {
              importPath: 'from qfluentwidgets import TogglePushButton, ToggleToolButton, TransparentTogglePushButton, TransparentToggleToolButton',
              signature: 'TogglePushButton(icon, text, parent=None)',
              methods: '`setChecked(bool)`、`isChecked()`',
              signals: '`toggled(bool)`、`clicked(bool)`'
            },
            code: `from qfluentwidgets import TogglePushButton, ToggleToolButton, FluentIcon

pin = TogglePushButton(FluentIcon.PIN, "置顶窗口")
pin.setChecked(True)
fav = ToggleToolButton(FluentIcon.HEART)`
          },
          {
            id: 'PillPushButton',
            name: 'PillPushButton / PillToolButton',
            origin: 'official',
            summary: '完全圆角（胶囊形）的切换按钮，适合筛选标签、分类 Chip 与多选状态栏。',
            api: {
              importPath: 'from qfluentwidgets import PillPushButton, PillToolButton, FluentIcon',
              signature: 'PillPushButton(icon, text, parent=None)',
              methods: '`setChecked(bool)`、`isChecked()`'
            },
            code: `from qfluentwidgets import PillPushButton, PillToolButton, FluentIcon

tag = PillPushButton(FluentIcon.TAG, "PySide6")
tag.setChecked(True)
filt = PillToolButton(FluentIcon.FILTER)`
          }
        ]
      },
      {
        title: '下拉、拆分与单选按钮',
        widgets: [
          {
            id: 'DropDownPushButton',
            name: 'DropDownPushButton / PrimaryDropDownPushButton',
            origin: 'official',
            images: [{ src: 'assets/official-buttons-menu.png', alt: '下拉、拆分与单选按钮预览', caption: 'DropDown / Split / Primary 变体与 RadioButton' }],
            summary: '点击按钮任意位置即弹出关联 `RoundMenu`。同族提供 `DropDownToolButton`、`PrimaryDropDownToolButton`、`TransparentDropDownPushButton` 与 `TransparentDropDownToolButton`。',
            difference: '点击整个按钮都打开菜单；若希望左半区直接执行默认动作、右半区箭头才展开菜单，请改用 `SplitPushButton`。',
            api: {
              importPath: 'from qfluentwidgets import DropDownPushButton, PrimaryDropDownPushButton, RoundMenu, Action',
              methods: '`setMenu(menu)`、`menu()`'
            },
            code: `from qfluentwidgets import DropDownPushButton, RoundMenu, Action, FluentIcon

menu = RoundMenu()
menu.addAction(Action(FluentIcon.SEND, "发送"))
menu.addAction(Action(FluentIcon.SAVE, "保存"))

dd = DropDownPushButton(FluentIcon.MAIL, "更多操作")
dd.setMenu(menu)`
          },
          {
            id: 'SplitPushButton',
            name: 'SplitPushButton / PrimarySplitPushButton',
            origin: 'official',
            summary: '左侧主按钮触发默认命令，右侧独立箭头展开浮层或菜单（`setFlyout()`）。另有图标版 `SplitToolButton` 与 `PrimarySplitToolButton`。',
            api: {
              importPath: 'from qfluentwidgets import SplitPushButton, PrimarySplitPushButton',
              methods: '`setFlyout(flyout_or_menu)`',
              signals: '`clicked()`（左侧主区域）'
            },
            code: `from qfluentwidgets import PrimarySplitPushButton, RoundMenu, Action, FluentIcon

menu = RoundMenu()
menu.addAction(Action(FluentIcon.SAVE_AS, "另存为"))

split = PrimarySplitPushButton(FluentIcon.SAVE, "保存")
split.setFlyout(menu)`
          },
          {
            id: 'RadioButton',
            name: 'RadioButton',
            origin: 'official',
            summary: '互斥单选按钮，同一父容器（或同一 `QButtonGroup`）内仅允许选中一项。',
            api: {
              importPath: 'from qfluentwidgets import RadioButton',
              signature: 'RadioButton(text: str="", parent=None)',
              signals: '`toggled(bool)`'
            },
            code: `from qfluentwidgets import RadioButton

r1 = RadioButton("浅色模式")
r2 = RadioButton("深色模式")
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
    images: [{ src: 'assets/official-inputs-basic.png', alt: '复选框、开关、下拉与滑块预览', caption: 'CheckBox / SwitchButton / ComboBox / EditableComboBox / Slider / SpinBox' }],
    widgets: [
      {
        id: 'CheckBox',
        name: 'CheckBox',
        origin: 'official',
        summary: 'Fluent 风格复选框，支持两态与三态（`Qt.PartiallyChecked`）。',
        api: {
          importPath: 'from qfluentwidgets import CheckBox',
          signature: 'CheckBox(text: str="", parent=None)',
          methods: '`setTristate(bool)`、`setCheckState(Qt.CheckState)`、`isChecked()`',
          signals: '`stateChanged(int)`'
        },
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
        summary: '适合立即生效的布尔开关，配合 `IndicatorPosition.LEFT/RIGHT` 调整圆点位置。',
        difference: '相比 `CheckBox`，`SwitchButton` 语义是「立即切换功能启停」，常用于设置项；表单提交前勾选请用 `CheckBox`。',
        api: {
          importPath: 'from qfluentwidgets import SwitchButton, IndicatorPosition',
          signature: 'SwitchButton(text="Off", parent=None, indicatorPos=IndicatorPosition.LEFT)',
          methods: '`setChecked(bool)`、`setOnText(str)`、`setOffText(str)`',
          signals: '`checkedChanged(bool)`'
        },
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
        name: 'ComboBox / EditableComboBox',
        origin: 'official',
        summary: '`ComboBox` 展示圆角下拉菜单，支持图标项与 `userData` 绑定；`EditableComboBox` 在此基础上允许用户输入过滤或自定义值。',
        api: {
          importPath: 'from qfluentwidgets import ComboBox, EditableComboBox',
          methods: '`addItem(text, icon=None, userData=None)`、`addItems(list)`、`setCurrentIndex(i)`、`currentData()`',
          signals: '`currentIndexChanged(int)`、`currentTextChanged(str)`'
        },
        code: `from qfluentwidgets import ComboBox, EditableComboBox

combo = ComboBox()
combo.addItems(["浅色", "深色", "跟随系统"])

edit_combo = EditableComboBox()
edit_combo.addItems(["PySide6", "Qt 6.12"])
edit_combo.setPlaceholderText("选择或输入")`
      },
      {
        id: 'ModelComboBox',
        name: 'ModelComboBox / EditableModelComboBox',
        origin: 'official',
        summary: '绑定 `QAbstractItemModel` 的下拉选择框，适合动态数据源或大数据量下拉场景。',
        api: {
          importPath: 'from qfluentwidgets import ModelComboBox, EditableModelComboBox',
          methods: '`setModel(model)`、`setCurrentIndex(int)`',
          scenes: '数据库字典项、实时更新的设备列表'
        },
        code: `from PySide6.QtCore import QStringListModel
from qfluentwidgets import ModelComboBox

model = QStringListModel(["COM1", "COM3", "COM7"])
combo = ModelComboBox()
combo.setModel(model)`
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
    lead: '官方提供 `Slider` 与全套 `SpinBox` 家族；二开版在此基础上补充了点击直达的 `ClickableSlider` 与拖动悬浮提示的 `ToolTipSlider`。',
    widgets: [
      {
        id: 'Slider',
        name: 'Slider',
        origin: 'official',
        summary: 'Fluent 风格水平/垂直滑动条，支持 `setThemeColor()` 定制进度色，内置 `clicked(int)` 信号。',
        api: {
          importPath: 'from qfluentwidgets import Slider',
          signature: 'Slider(orientation=Qt.Horizontal, parent=None)',
          methods: '`setRange(min, max)`、`setValue(val)`、`setThemeColor(color)`',
          signals: '`valueChanged(int)`、`clicked(int)`'
        },
        code: `from PySide6.QtCore import Qt
from qfluentwidgets import Slider

s = Slider(Qt.Horizontal)
s.setRange(0, 100)
s.setValue(60)`
      },
      {
        id: 'ToolTipSlider',
        name: 'ClickableSlider / ToolTipSlider',
        origin: 'enhanced',
        images: [{ src: 'assets/tooltip-slider.png', alt: '带提示滑动条效果预览', caption: 'ToolTipSlider 实时数值气泡' }],
        summary: '`ClickableSlider` 继承原生 `QSlider` 并支持点击轨道直接跳转到目标值；`ToolTipSlider` 继承 `Slider`，在按住或拖动时自动显示格式化数值气泡。',
        difference: '原生 `QSlider` 点击轨道只步进一页；`ClickableSlider` 保留极简原生外观但支持直达；`ToolTipSlider` 拥有 Fluent 样式和动态提示气泡。',
        api: {
          importPath: 'from qfluentwidgets import ClickableSlider, ToolTipSlider',
          signature: 'ToolTipSlider(orientation=Qt.Horizontal, parent=None)',
          methods: '`setToolTipFormat(fmt)`（如 `"{value}%"`）、`setToolTipDelay(ms)`',
          signals: '`ClickableSlider.clicked(int)`、`valueChanged(int)`'
        },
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
        origin: 'official',
        summary: '数值与日期时间微调框，提供 `SpinBox`、`DoubleSpinBox`、`DateEdit`、`TimeEdit`、`DateTimeEdit` 及其紧凑型 `Compact*` 变体。',
        difference: '标准型将加减按钮置右且宽度较大；空间受限的工具栏或属性表推荐使用 `CompactSpinBox` / `CompactDoubleSpinBox`。',
        api: {
          importPath: 'from qfluentwidgets import SpinBox, DoubleSpinBox, CompactSpinBox, CompactDoubleSpinBox',
          methods: '`setRange(min, max)`、`setSingleStep(step)`、`setSuffix(str)`'
        },
        code: `from qfluentwidgets import SpinBox, DoubleSpinBox, CompactSpinBox

n = SpinBox()
n.setRange(1, 200)
d = DoubleSpinBox()
d.setDecimals(2)
compact = CompactSpinBox()`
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
    lead: '覆盖单行输入、搜索框、密码框、多行编辑，以及二开增强的前后缀标签输入框 `LabelLineEdit`。',
    images: [{ src: 'assets/official-inputs-text.png', alt: '文本输入系列预览', caption: 'LineEdit / SearchLineEdit / PasswordLineEdit' }],
    widgets: [
      {
        id: 'LineEdit',
        name: 'LineEdit / SearchLineEdit / PasswordLineEdit',
        origin: 'official',
        summary: '`LineEdit` 带底部主题色焦点条与可选清除按钮；`SearchLineEdit` 内置搜索触发按钮与 `searchSignal(str)`；`PasswordLineEdit` 内置显隐切换图标。多行输入请使用 `TextEdit`、`PlainTextEdit`、`TextBrowser`。',
        api: {
          importPath: 'from qfluentwidgets import LineEdit, SearchLineEdit, PasswordLineEdit',
          methods: '`setClearButtonEnabled(bool)`、`setPlaceholderText(str)`',
          signals: '`SearchLineEdit.searchSignal(str)`、`clearSignal()`'
        },
        code: `from qfluentwidgets import LineEdit, SearchLineEdit, PasswordLineEdit

edit = LineEdit()
edit.setClearButtonEnabled(True)

search = SearchLineEdit()
search.setPlaceholderText("搜索控件...")
search.searchSignal.connect(lambda q: print("search:", q))

pwd = PasswordLineEdit()`
      },
      {
        id: 'LabelLineEdit',
        name: 'LabelLineEdit',
        origin: 'enhanced',
        images: [{ src: 'assets/label-line-edit.png', alt: '带标签输入框预览', caption: 'LabelLineEdit 前后缀标签样式' }],
        summary: '二开新增的内联前缀/后缀标签输入框（继承 `LineEdit`），无需外部额外拼装 `QHBoxLayout + QLabel`。',
        api: {
          importPath: 'from qfluentwidgets import LabelLineEdit',
          signature: 'LabelLineEdit(parent=None, prefix: str=None, suffix: str=None)',
          methods: '`setLabel(text, ...)`、`setPrefix(prefix)`、`setSuffix(suffix)`',
          scenes: '工程参数输入（如「距离 | 12.5 | m」、「超时 | 500 | ms」）'
        },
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
    lead: '提供符合 Windows 11 字阶规范的排版标签、图片/头像标签及主题自适应图标控件。',
    images: [{ src: 'assets/official-labels-icons.png', alt: '字阶标签与三套图标预览', caption: '排版标签 + FluentIcon / AntDesignIcon / DrawIcon 实拍' }],
    widgets: [
      {
        id: 'Labels',
        name: 'FluentLabel 排版标签家族',
        origin: 'official',
        summary: '内置 `DisplayLabel`、`LargeTitleLabel`、`TitleLabel`、`SubtitleLabel`、`StrongBodyLabel`、`BodyLabel`、`CaptionLabel` 与 `HyperlinkLabel`，自动适配亮暗色对比度。',
        api: {
          importPath: 'from qfluentwidgets import TitleLabel, SubtitleLabel, StrongBodyLabel, BodyLabel, CaptionLabel, HyperlinkLabel',
          scenes: '统一应用字阶层次，避免到处硬编码字体大小与颜色'
        },
        code: `from qfluentwidgets import TitleLabel, BodyLabel, CaptionLabel

title = TitleLabel("系统配置")
body = BodyLabel("所有修改在保存后生效")
cap = CaptionLabel("当前版本 1.11.3.post1")`
      },
      {
        id: 'IconWidget',
        name: 'IconWidget / AvatarWidget / ImageLabel',
        origin: 'official',
        summary: '`IconWidget` 自动渲染任意 `FluentIcon`、`AntDesignIcon` 或 `DrawIcon`；`AvatarWidget` 显示圆形头像；`ImageLabel` 支持圆角图片缩放。',
        api: {
          importPath: 'from qfluentwidgets import IconWidget, AvatarWidget, ImageLabel, FluentIcon',
          signature: 'IconWidget(icon, parent=None)'
        },
        code: `from qfluentwidgets import IconWidget, FluentIcon

icon = IconWidget(FluentIcon.GITHUB)
icon.setFixedSize(20, 20)`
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
    lead: '涵盖三层卡片容器、自动换行流式布局（含 v1.11.2 合入的 `AdaptiveFlowLayout`）、折叠高度布局与分割线。',
    images: [{ src: 'assets/official-cards.png', alt: '三种卡片控件预览', caption: 'CardWidget / ElevatedCardWidget / HeaderCardWidget' }],
    widgets: [
      {
        id: 'CardWidget',
        name: 'CardWidget / ElevatedCardWidget / HeaderCardWidget',
        origin: 'official',
        summary: '`CardWidget` 为基础圆角面片；`ElevatedCardWidget` 支持悬停微抬升阴影反馈；`HeaderCardWidget` 内置顶部标题栏与分割线（另有 `SimpleCardWidget`、`CardGroupWidget`、`GroupHeaderCardWidget`）。',
        api: {
          importPath: 'from qfluentwidgets import CardWidget, ElevatedCardWidget, HeaderCardWidget',
          methods: '`HeaderCardWidget.setTitle(title)`、`card.viewLayout.addWidget(w)`'
        },
        code: `from qfluentwidgets import HeaderCardWidget, BodyLabel

card = HeaderCardWidget()
card.setTitle("运行状态")
card.viewLayout.addWidget(BodyLabel("服务正常"))`
      },
      {
        id: 'FlowLayout',
        name: 'FlowLayout / AdaptiveFlowLayout / ExpandLayout',
        origin: 'official',
        summary: '`FlowLayout` 实现随窗口宽度自动折行；`AdaptiveFlowLayout` 自动拉伸每行项目填满容器宽度；`ExpandLayout` 配合展开设置卡动态调整高度；`HorizontalSeparator` / `VerticalSeparator` 提供细分割线。',
        api: {
          importPath: 'from qfluentwidgets import FlowLayout, AdaptiveFlowLayout, ExpandLayout, HorizontalSeparator',
          methods: '`setHorizontalSpacing(px)`、`setVerticalSpacing(px)`、`setAnimation(...)`'
        },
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
    id: 'windows',
    title: 'Fluent 窗口',
    category: '窗口与导航',
    topGroup: 'official',
    module: 'qfluentwidgets.window.{fluent_window, splash_screen}',
    origin: 'official',
    lead: '提供 WinUI 3 风格的侧边导航主窗口框架与冷启动页；二开新增 `TopNavigationFluentWindow` 与 `DrawerWindow` 详见左侧独立页面。',
    widgets: [
      {
        id: 'FluentWindow',
        name: 'FluentWindow / MSFluentWindow / SplitFluentWindow',
        origin: 'official',
        summary: '`FluentWindow` 为标准可展开侧栏主窗口；`MSFluentWindow` 采用 Microsoft Store 风格紧凑常驻导航栏；`SplitFluentWindow` 将侧栏延伸至标题栏顶部。',
        difference: '注意 `FluentWindow` 二开增加了 `showReturnButton=True` 与 `setMenuBar()` 方法，可在标题栏直接嵌入 `MenuBar`。',
        api: {
          importPath: 'from qfluentwidgets import FluentWindow, MSFluentWindow, SplitFluentWindow, FluentIcon',
          signature: 'FluentWindow(parent=None, showReturnButton=True)',
          methods: '`addSubInterface(widget, icon, text, position=...)`、`removeInterface(widget)`、`switchTo(widget)`、`setMenuBar(menuBar)`'
        },
        code: `from qfluentwidgets import FluentWindow, FluentIcon, NavigationItemPosition

class MainWin(FluentWindow):
    def __init__(self):
        super().__init__(showReturnButton=True)
        self.addSubInterface(home_page, FluentIcon.HOME, "首页")
        self.addSubInterface(
            settings_page, FluentIcon.SETTING, "设置",
            position=NavigationItemPosition.BOTTOM
        )`
      },
      {
        id: 'SplashScreen',
        name: 'SplashScreen',
        origin: 'official',
        summary: '应用冷启动过渡页，初始化完成后调用 `finish()` 淡出。若需要 QML 动效启动页请查阅 `HybridSplashScreen`。',
        api: {
          importPath: 'from qfluentwidgets import SplashScreen, FluentIcon',
          signature: 'SplashScreen(icon, parent=None, enableShadow=True)',
          methods: '`setIconSize(QSize)`、`finish()`'
        },
        code: `from PySide6.QtCore import QSize
from qfluentwidgets import SplashScreen, FluentIcon

splash = SplashScreen(FluentIcon.APPLICATION, self)
splash.setIconSize(QSize(96, 96))
# ...加载数据后...
splash.finish()`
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
    lead: '提供页面内切换标签、分段选择器与路径面包屑。',
    images: [{ src: 'assets/official-navigation.png', alt: '导航控件预览', caption: 'Pivot / SegmentedWidget / TabBar / PipsPager' }],
    widgets: [
      {
        id: 'Pivot',
        name: 'Pivot / SegmentedWidget',
        origin: 'official',
        summary: '`Pivot` 为下划线式轻量页内导航栏；`SegmentedWidget` 为带底框滑块的胶囊分段选择器（另有 `SegmentedToolWidget`、`SegmentedToggleToolWidget`）。',
        api: {
          importPath: 'from qfluentwidgets import Pivot, SegmentedWidget',
          methods: '`addItem(routeKey, text, onClick=None, icon=None)`、`setCurrentItem(routeKey)`',
          signals: '`currentItemChanged(str)`'
        },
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
        summary: '层级路径面包屑，当空间不足时自动折叠前置节点。',
        api: {
          importPath: 'from qfluentwidgets import BreadcrumbBar',
          methods: '`addItem(routeKey, text)`、`setCurrentItem(routeKey)`、`clear()`',
          signals: '`currentItemChanged(str)`'
        },
        code: `from qfluentwidgets import BreadcrumbBar

bc = BreadcrumbBar()
bc.addItem("root", "工作区")
bc.addItem("docs", "文档")
bc.currentItemChanged.connect(lambda key: print("jump:", key))`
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
    images: [{ src: 'assets/official-feedback.png', alt: '消息条、徽标与进度预览', caption: 'InfoBar / InfoBadge / DotInfoBadge / ProgressBar / ProgressRing' }],
    widgets: [
      {
        id: 'InfoBar',
        name: 'InfoBar',
        origin: 'official',
        summary: '提供 `info`、`success`、`warning`、`error` 四个便捷类方法，支持自动消失、手动关闭与 6 个停靠方位（`InfoBarPosition`）。嵌入普通布局时使用 `position=InfoBarPosition.NONE`。',
        api: {
          importPath: 'from qfluentwidgets import InfoBar, InfoBarPosition',
          methods: '`InfoBar.success(title, content, orient=..., isClosable=True, position=..., duration=2000, parent=win)`'
        },
        code: `from qfluentwidgets import InfoBar, InfoBarPosition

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
        origin: 'official',
        summary: '用于展示未读计数、状态标签或圆点提醒，可通过 `InfoBadge.make(...)` 贴合目标控件边角。',
        api: {
          importPath: 'from qfluentwidgets import InfoBadge, DotInfoBadge, IconInfoBadge',
          methods: '`success()`、`attension()`、`warning()`、`error()`、`info()`、`custom()`'
        },
        code: `from qfluentwidgets import InfoBadge, DotInfoBadge

badge = InfoBadge.error("3")
dot = DotInfoBadge.info()`
      },
      {
        id: 'StateToolTip',
        name: 'StateToolTip',
        origin: 'official',
        summary: '悬浮在窗口角落展示耗时后台任务状态，完成后调用 `setState(True)` 自动切换勾选并退出。',
        api: {
          importPath: 'from qfluentwidgets import StateToolTip',
          signature: 'StateToolTip(title, content, parent=None)',
          methods: '`setTitle(t)`、`setContent(c)`、`setState(isDone)`'
        },
        code: `from qfluentwidgets import StateToolTip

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
    lead: '涵盖悬停提示过滤器、带箭头引导气泡、轻量浮窗与圆角右键菜单。',
    widgets: [
      {
        id: 'ToolTipFilter',
        name: 'ToolTipFilter / TeachingTip / Flyout',
        origin: 'official',
        summary: '`ToolTipFilter` 通过事件过滤器为任意 Qt 控件启用 Fluent 悬浮提示；`TeachingTip` 带指向箭头适合新手引导；`Flyout` 适合承载自定义轻量交互面板。',
        api: {
          importPath: 'from qfluentwidgets import ToolTipFilter, ToolTipPosition, TeachingTip, Flyout',
          methods: '`widget.installEventFilter(ToolTipFilter(widget, showDelay=300, position=ToolTipPosition.TOP))`'
        },
        code: `from qfluentwidgets import ToolTipFilter, ToolTipPosition, Flyout, FluentIcon

btn.setToolTip("打开高级设置")
btn.installEventFilter(ToolTipFilter(btn, showDelay=200, position=ToolTipPosition.TOP))

Flyout.create(
    icon=FluentIcon.INFO,
    title="提示",
    content="已自动保存草稿",
    target=btn,
    parent=window
)`
      },
      {
        id: 'RoundMenu',
        name: 'RoundMenu / CheckableMenu / SystemTrayMenu',
        origin: 'official',
        summary: '带圆角、阴影与入场动画的菜单，支持图标、快捷键、子菜单、勾选状态与托盘场景。',
        api: {
          importPath: 'from qfluentwidgets import RoundMenu, CheckableMenu, Action, FluentIcon',
          methods: '`addAction(action)`、`addSubMenu(menu)`、`exec(pos)`'
        },
        code: `from qfluentwidgets import RoundMenu, Action, FluentIcon

menu = RoundMenu(parent=window)
menu.addAction(Action(FluentIcon.COPY, "复制"))
menu.addAction(Action(FluentIcon.PASTE, "粘贴"))`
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
        origin: 'official',
        summary: '线性进度条，支持 `pause()`、`resume()`、`error()` 语义色切换。',
        api: {
          importPath: 'from qfluentwidgets import ProgressBar, IndeterminateProgressBar',
          methods: '`setRange(min, max)`、`setValue(val)`、`setCustomBarColor(light, dark)`'
        },
        code: `from qfluentwidgets import ProgressBar, IndeterminateProgressBar

bar = ProgressBar()
bar.setValue(68)
loading = IndeterminateProgressBar()`
      },
      {
        id: 'ProgressRing',
        name: 'ProgressRing / IndeterminateProgressRing',
        origin: 'official',
        summary: '环形进度指示器，`ProgressRing` 支持 `setTextVisible(True)` 显示百分比。',
        api: {
          importPath: 'from qfluentwidgets import ProgressRing, IndeterminateProgressRing',
          methods: '`setValue(v)`、`setStrokeWidth(px)`、`setTextVisible(bool)`'
        },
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
    module: 'qfluentwidgets.components.widgets.{list_view, tree_view, table_view}',
    origin: 'enhanced',
    lead: '统一 Qt 视图控件的 Fluent 委托与平滑滚动；二开版额外在 `table_view.py` 中新增了完整的三态智能排序表格方案。',
    images: [{ src: 'assets/official-data-views.png', alt: '列表、树、表格预览', caption: 'ListWidget / TreeWidget / TableWidget' }],
    widgets: [
      {
        id: 'ListAndTree',
        name: 'ListWidget / ListView / TreeWidget / TreeView',
        origin: 'official',
        summary: '内置选中指示竖条、悬停底色与圆角行高亮，与 Qt 原生 API 完全一致。',
        api: {
          importPath: 'from qfluentwidgets import ListWidget, ListView, TreeWidget, TreeView',
          scenes: '文件浏览器、导航树、候选项列表'
        },
        code: `from PySide6.QtWidgets import QListWidgetItem
from qfluentwidgets import ListWidget

lw = ListWidget()
lw.addItem(QListWidgetItem("PushButton"))
lw.addItem(QListWidgetItem("ComboBox"))`
      },
      {
        id: 'TableWidget',
        name: 'TableWidget / TableView',
        origin: 'official',
        summary: '基础 Fluent 表格，支持边框圆角开关与右键选中行。需要按列智能排序（含文件大小/时间）请使用下方 `SortableTableWidget`。',
        api: {
          importPath: 'from qfluentwidgets import TableWidget, TableView',
          methods: '`setBorderVisible(bool)`、`setBorderRadius(px)`、`setSelectRightClickedRow(bool)`'
        },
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
        origin: 'enhanced',
        images: [{ src: 'assets/sortable-table.png', alt: '可排序表格实拍预览', caption: 'SortableTableWidget 三态表头排序与文件大小/日期适配' }],
        summary: '二开新增的可排序表格组件，配合 `SortableHeaderView`、`make_table_sortable()`、`get_file_sort_key()`、`create_file_sort_adapter()` 实现升序 → 降序 → 恢复原序的三态表头排序。',
        difference: '相比 `TableWidget`，内置原数据快照、排序指示箭头及自定义排序键适配，避免直接调用 Qt `sortItems()` 导致 `10 KB` 排在 `2 KB` 前面。',
        api: {
          importPath: 'from qfluentwidgets import SortableTableWidget, SortableTableView, make_table_sortable, get_file_sort_key',
          methods: '`setSortKeyFunction(fn)`、`getSortColumn()`、`getSortOrder()`、`saveOriginalData()`',
          signals: '`SortableHeaderView.sortRequested(int, object)`'
        },
        code: `from PySide6.QtWidgets import QTableWidgetItem
from qfluentwidgets import SortableTableWidget, make_table_sortable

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
    module: 'qfluentwidgets.components.widgets.{tab_view, flip_view, pips_pager, scroll_area, stacked_widget}',
    origin: 'official',
    lead: '提供多文档标签栏、轮播图片视图、页码点指示、平滑滚动容器与动画切换堆栈。',
    widgets: [
      {
        id: 'TabBar',
        name: 'TabBar / TabWidget',
        origin: 'official',
        summary: '类似浏览器风格的可拖拽、可关闭标签栏与组合视图。',
        api: {
          importPath: 'from qfluentwidgets import TabBar, TabWidget, TabCloseButtonDisplayMode',
          methods: '`addTab(routeKey, text, icon=None)`、`setMovable(bool)`、`setAddButtonVisible(bool)`',
          signals: '`tabCloseRequested(int)`、`tabAddRequested()`'
        },
        code: `from qfluentwidgets import TabBar, FluentIcon

tabs = TabBar()
tabs.addTab("t1", "日志", icon=FluentIcon.DOCUMENT)
tabs.addTab("t2", "性能", icon=FluentIcon.SPEED_HIGH)`
      },
      {
        id: 'SmoothScrollArea',
        name: 'SmoothScrollArea / FlipView / PipsPager / TransitionStackedWidget',
        origin: 'official',
        summary: '`SmoothScrollArea` 提供平滑滚轮阻尼；`FlipView` 用于图片翻页轮播；`PipsPager` 为圆点翻页指示器；`PopUpAniStackedWidget` / `OpacityAniStackedWidget` / `TransitionStackedWidget` 用于带过渡动画的页面切换。',
        api: {
          importPath: 'from qfluentwidgets import SmoothScrollArea, HorizontalFlipView, PipsPager, PopUpAniStackedWidget'
        },
        code: `from qfluentwidgets import SmoothScrollArea, PipsPager

scroll = SmoothScrollArea()
pager = PipsPager()
pager.setPageNumber(6)
pager.setCurrentIndex(2)`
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
    lead: '提供下拉日历选择器以及中英文滚轮式日期/时间选择器。',
    images: [{ src: 'assets/official-datetime.png', alt: '日期时间控件预览', caption: 'CalendarPicker / TimePicker / DatePicker / ZhDatePicker' }],
    widgets: [
      {
        id: 'CalendarPicker',
        name: 'CalendarPicker / FastCalendarPicker',
        origin: 'official',
        summary: '点击弹出月历视图；`FastCalendarPicker` 优化大跨度年份快速跳转。',
        api: {
          importPath: 'from qfluentwidgets import CalendarPicker, FastCalendarPicker',
          methods: '`setDate(QDate)`、`getDate()`、`setDateFormat(fmt)`',
          signals: '`dateChanged(QDate)`'
        },
        code: `from PySide6.QtCore import QDate
from qfluentwidgets import CalendarPicker

cp = CalendarPicker()
cp.setDate(QDate(2026, 12, 23))`
      },
      {
        id: 'DatePicker',
        name: 'DatePicker / ZhDatePicker / TimePicker / AMTimePicker',
        origin: 'official',
        summary: '滚轮式日期/时间选择器，`ZhDatePicker` 使用年月日中文列序，`AMTimePicker` 提供 12 小时制选择。',
        api: {
          importPath: 'from qfluentwidgets import DatePicker, ZhDatePicker, TimePicker, AMTimePicker',
          methods: '`setDate(QDate)`、`setTime(QTime)`'
        },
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
    id: 'dialogs',
    title: '弹窗与对话框',
    category: '日期与弹窗',
    topGroup: 'official',
    module: 'qfluentwidgets.components.dialog_box',
    origin: 'official',
    lead: '基于遮罩层的 Fluent 模态对话框体系。扩展取色组件（`CircleColorPicker`、`ScreenColorPicker` 等）详见「扩展颜色选择器」页面。',
    widgets: [
      {
        id: 'MessageBox',
        name: 'MessageBox / Dialog / MessageBoxBase',
        origin: 'official',
        summary: '`MessageBox` 在父窗口内弹出带遮罩提示框；`Dialog` 为独立无边框窗口弹窗；自定义表单对话框请继承 `MessageBoxBase` 并向 `self.viewLayout` 添加控件。',
        api: {
          importPath: 'from qfluentwidgets import MessageBox, Dialog, MessageBoxBase, SubtitleLabel, LineEdit',
          methods: '`validate()`（重写做表单校验）、`exec()`、`widget.setMinimumWidth(px)`'
        },
        code: `from qfluentwidgets import MessageBoxBase, SubtitleLabel, LineEdit

class RenameDialog(MessageBoxBase):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.titleLabel = SubtitleLabel("重命名项目", self)
        self.nameEdit = LineEdit(self)
        self.nameEdit.setPlaceholderText("输入新名称")
        self.viewLayout.addWidget(self.titleLabel)
        self.viewLayout.addWidget(self.nameEdit)
        self.widget.setMinimumWidth(360)

    def validate(self):
        return bool(self.nameEdit.text().strip())`
      },
      {
        id: 'FolderListDialog',
        name: 'FolderListDialog / ColorDialog',
        origin: 'official',
        summary: '`FolderListDialog` 管理目录白名单列表；`ColorDialog` 提供 HSV 色盘、RGB/HEX 输入与透明通道调节。',
        api: {
          importPath: 'from qfluentwidgets import FolderListDialog, ColorDialog',
          signals: '`ColorDialog.colorChanged(QColor)`'
        },
        code: `from PySide6.QtGui import QColor
from qfluentwidgets import ColorDialog

dlg = ColorDialog(QColor("#009faa"), "选择主题色", window, enableAlpha=False)
dlg.colorChanged.connect(lambda c: print(c.name()))`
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
    images: [{ src: 'assets/official-settings.png', alt: '设置卡片组实拍预览', caption: 'SettingCardGroup + Switch / ComboBox / Range SettingCard' }],
    widgets: [
      {
        id: 'SettingCardGroup',
        name: 'SettingCardGroup / SettingCard 系列',
        origin: 'official',
        summary: '内置 `SwitchSettingCard`、`ComboBoxSettingCard`、`RangeSettingCard`、`PushSettingCard`、`PrimaryPushSettingCard`、`HyperlinkCard`、`ColorSettingCard`、`ExpandSettingCard`、`OptionsSettingCard`、`FolderListSettingCard`、`CustomColorSettingCard`。',
        api: {
          importPath: 'from qfluentwidgets import SettingCardGroup, SwitchSettingCard, ComboBoxSettingCard, RangeSettingCard, FluentIcon',
          methods: '`group.addSettingCard(card)`、`group.addSettingCards(cards)`'
        },
        code: `from qfluentwidgets import (
    SettingCardGroup, SwitchSettingCard, FluentIcon
)

group = SettingCardGroup("常规")
auto_check = SwitchSettingCard(
    icon=FluentIcon.UPDATE,
    title="启动时检查更新",
    content="自动拉取最新兼容版本信息"
)
group.addSettingCard(auto_check)`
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
    extraDep: '部分需 [full]',
    lead: '以上两个子包默认不在顶层 `qfluentwidgets` 自动导出，请按需从子包导入。',
    widgets: [
      {
        id: 'Acrylic',
        name: 'AcrylicMenu / AcrylicFlyout / AcrylicLabel',
        origin: 'official',
        extraDep: 'AcrylicLabel 需 [full]',
        summary: '提供半透明磨砂材质的菜单、输入框、下拉框、浮层与提示。注意 `AcrylicLabel` 位于 `qfluentwidgets.components.widgets.acrylic_label`，依赖 `scipy`、`pillow`、`colorthief`。',
        api: {
          importPath: 'from qfluentwidgets.components.material import AcrylicMenu, AcrylicLineEdit, AcrylicComboBox, AcrylicFlyout'
        },
        code: `from qfluentwidgets.components.material import AcrylicMenu
from qfluentwidgets import Action, FluentIcon

menu = AcrylicMenu(parent=window)
menu.addAction(Action(FluentIcon.SYNC, "刷新"))`
      },
      {
        id: 'Multimedia',
        name: 'MediaPlayer / StandardMediaPlayBar / VideoWidget',
        origin: 'official',
        summary: '基于 QtMultimedia 的视频与音频播放控制条组件（另有简化版 `SimpleMediaPlayBar`）。',
        api: {
          importPath: 'from qfluentwidgets.multimedia import VideoWidget, StandardMediaPlayBar, SimpleMediaPlayBar'
        },
        code: `from qfluentwidgets.multimedia import VideoWidget, StandardMediaPlayBar

video = VideoWidget()
bar = StandardMediaPlayBar()`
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
    lead: '提供全局配置持久化、主题切换与系统深浅色监听、页面路由与国际化翻译。',
    widgets: [
      {
        id: 'ThemeAndConfig',
        name: 'setTheme / setThemeColor / qconfig / FluentTranslator',
        origin: 'official',
        summary: '全局控制主题与主强调色，配合 `SystemThemeListener` 实现跟随系统动态切换；`qconfig` 提供 JSON 配置读写与校验器（`BoolValidator`、`OptionsValidator`、`RangeValidator`）。',
        api: {
          importPath: 'from qfluentwidgets import setTheme, toggleTheme, setThemeColor, Theme, SystemThemeListener, FluentTranslator, qconfig, qrouter'
        },
        code: `from qfluentwidgets import (
    setTheme, setThemeColor, Theme,
    SystemThemeListener, FluentTranslator
)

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
