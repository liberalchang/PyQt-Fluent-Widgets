# GitHub Pages 待更新控件与指南梳理

> 核对基准：`https://qfluentwidgets.com/zh/` 全部 **66 个中文页面**（51 个 `/zh/pages/components/*` 控件页 + 15 个指南/汇总页），对比当前仓库 `docs/site/` 与 `qfluentwidgets/` 源码。
> 生成日期：2026-12-28

## 一、统计总览

| 统计项 | 数量 | 说明 |
| --- | ---: | --- |
| 原站开源控件类总数（去重） | 203 | 来源：`/zh/pages/componentlist/` 15 张表 + 51 个控件页非 PRO 标题 |
| 已在 `docs/site` 正式控件页记录 | 160 | 分布在 `data-official.js` / `data-custom.js` / `data-liber.js` |
| **仅在指南页提及（待迁入正式控件页）** | **9** | 仅出现在 `changelog` 或 `differences` |
| **在 `docs/site` 中完全缺失** | **34** | 含原站旧名/笔误 `ComboMenu`（源码为 `ComboBoxMenu`） |
| 原站独立指南页、本地尚未拆页的主题 | 6 | `designer`、`i18n`、`faq`、`icon`、`theme`、`components/config` |

> 注：`TogglePushButton` 在源码 `qfluentwidgets/components/widgets/button.py` 中为 `ToggleButton` 的别名，源码和文档（`buttons` 页）均已覆盖，不计入缺失。

## 二、仅在指南页提及、待迁入正式控件页（9 个）

这些类在源码中均已存在，但目前只在 `guides:changelog` 或 `guides:differences` 里出现，尚未进入正式控件页（`official`）中提供 API 与示例。

| 优先级 | 类名 | 当前仅见于 | 建议迁入页面 (`docs/site/pages/`) | 原站来源 | 源码路径 | 补充说明 |
| :---: | --- | --- | --- | --- | --- | --- |
| P1 | `AcrylicBrush` | `changelog` | `material-media.html` | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/widgets/acrylic_label.py` | 亚克力核心画刷，建议在亚克力章节补独立小节与用法示例 |
| P1 | `FluentWidget` | `changelog` | `windows.html` | [`fluentwindow`](https://qfluentwidgets.com/zh/pages/components/fluentwindow/) | `qfluentwidgets/window/fluent_window.py` | 无导航栏流畅窗口基类，建议补到 Fluent 窗口页 |
| P1 | `ToolTip` | `changelog` | `flyout-menu.html` | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/widgets/tool_tip.py` | 补充 `ToolTip` 本体 API 与 `ToolTipFilter` 的配合说明 |
| P2 | `BreadcrumbItem` | `differences` | `navigation-widgets.html` | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/breadcrumb.py` | 在 BreadcrumbBar 小节补充子项类说明 |
| P2 | `MaskDialogBase` | `differences` | `dialogs.html` | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/dialog_box/mask_dialog_base.py` | 在弹窗与对话框页补充自定义遮罩弹窗基类说明 |
| P2 | `PivotItem` | `differences` | `navigation-widgets.html` | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/pivot.py` | 在 Pivot 小节补充子项类说明 |
| P2 | `SegmentedItem` | `differences` | `navigation-widgets.html` | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/segmented_widget.py` | 在 SegmentedWidget 小节补充子项类说明 |
| P3 | `DatePickerBase` | `differences` | `date-time.html` | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/date_time/date_picker.py` | 在日期与时间页补充基类继承说明 |
| P3 | `NavigationWidget` | `differences` | `navigation-widgets.html` | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/navigation_widget.py` | 在侧边导航小节补充导航项基类说明 |

## 三、在 `docs/site` 中完全缺失的官方开源控件（34 个）

按建议迁入的 `docs/site` 目标页面分组整理，方便逐页批量补齐。

### 亚克力与多媒体 (`material-media.html`)（11 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P2 | `AcrylicCheckableMenu` | 亚克力可选中菜单 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/material/acrylic_menu.py` | 亚克力菜单变体，建议在 AcrylicMenu 小节以表格补充 |
| P2 | `AcrylicCheckableSystemTrayMenu` | 亚克力可选中系统托盘菜单 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/material/acrylic_menu.py` | 亚克力托盘菜单变体，建议在 AcrylicMenu 小节以表格补充 |
| P2 | `AcrylicSystemTrayMenu` | 亚克力系统托盘菜单 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/material/acrylic_menu.py` | 亚克力系统托盘菜单，建议归入亚克力菜单变体表 |
| P2 | `AcrylicWidget` | 亚克力组件基类 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/material/acrylic_widget.py` | 亚克力组件基类，建议补充自定义亚克力控件示例 |
| P3 | `AcrylicCompleterMenu` | 亚克力补全菜单 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/material/acrylic_menu.py` | 亚克力补全菜单，建议归入亚克力菜单变体表 |
| P3 | `AcrylicLineEditMenu` | 亚克力单行编辑框菜单 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/material/acrylic_menu.py` | 亚克力输入框右键菜单，建议归入亚克力菜单变体表 |
| P3 | `GraphicsVideoItem` | 视频图元 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/multimedia/video_widget.py` | 视频图元，归入视频播放器小节 |
| P3 | `MediaPlayBarBase` | 播放栏基类 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/multimedia/media_play_bar.py` | 播放栏基类，归入多媒体小节 |
| P3 | `MediaPlayBarButton` | 播放栏按钮 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/multimedia/media_play_bar.py` | 播放栏按钮，归入多媒体小节 |
| P3 | `MediaPlayerBase` | 播放器基类 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/multimedia/media_player.py` | 播放器基类，归入多媒体小节 |
| P3 | `VolumeView` | 音量弹出视图 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/multimedia/media_play_bar.py` | 音量弹出视图，归入多媒体小节 |

### 导航组件 (`navigation-widgets.html`)（7 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P2 | `NavigationAvatarWidget` | 导航头像组件 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/navigation_widget.py` | 侧边导航头像组件，实用度高，建议补充示例 |
| P2 | `NavigationTreeWidget` | 导航树状组件 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/navigation_widget.py` | 侧边导航树状组件（支持多级菜单），建议补充示例 |
| P3 | `BreadcrumbWidget` | 面包屑导航按钮基类 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/breadcrumb.py` | 面包屑子项基类，归入 BreadcrumbBar 子类说明表 |
| P3 | `NavigationBarPushButton` | 侧边导航栏按钮 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/navigation_bar.py` | NavigationBar 内部按钮类 |
| P3 | `NavigationPushButton` | 导航按钮 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/navigation_widget.py` | NavigationInterface 导航按钮类 |
| P3 | `NavigationSeparator` | 导航分隔符 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/navigation_widget.py` | 导航分隔符类 |
| P3 | `NavigationToolButton` | 导航工具按钮 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/navigation/navigation_widget.py` | 导航工具按钮类 |

### Fluent 窗口 (`windows.html`)（3 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P2 | `FluentTitleBar` | 流畅标题栏 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/window/fluent_window.py` | 流畅窗口标准标题栏，定制标题栏高频用到 |
| P2 | `MSFluentTitleBar` | 微软商店样式流畅标题栏 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/window/fluent_window.py` | 微软商店样式窗口标题栏 |
| P2 | `SplitTitleBar` | 拆分标题栏 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/window/fluent_window.py` | 拆分样式窗口标题栏 |

### 标签页、翻页与滚动 (`tabs-scroll.html`)（5 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P2 | `FlipImageDelegate` | — | [`flipview`](https://qfluentwidgets.com/zh/pages/components/flipview/) | `qfluentwidgets/components/widgets/flip_view.py` | 原站 `flipview` 页独立小节，FlipView 图片代理 |
| P2 | `SmoothScroll` | — | [`scrollarea`](https://qfluentwidgets.com/zh/pages/components/scrollarea/) | `qfluentwidgets/common/smooth_scroll.py` | 原站 `scrollarea` 页独立小节，补充平滑滚动原理 |
| P2 | `SmoothScrollDelegate` | 平滑滚动代理 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) / [`scrollarea`](https://qfluentwidgets.com/zh/pages/components/scrollarea/) | `qfluentwidgets/components/widgets/scroll_bar.py` | 原站 `scrollarea` 页独立小节，可给任意控件挂载平滑滚动 |
| P3 | `ScrollBar` | 滚动条 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/widgets/scroll_bar.py` | Fluent 滚动条，归入滚动章节 |
| P3 | `SmoothScrollBar` | 平滑滚动条 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/widgets/scroll_bar.py` | 平滑滚动条，归入滚动章节 |

### 提示、浮出与菜单 (`flyout-menu.html`)（2 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P3 | `CompleterMenu` | 补全菜单 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/widgets/line_edit.py` | 补全菜单，归入 RoundMenu 变体表 |
| P3 | `TextEditMenu` | 多行编辑框菜单 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/widgets/menu.py` | 多行编辑框右键菜单，归入 RoundMenu 变体表 |

### 卡片与布局 (`cards-layout.html`)（2 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P3 | `CardSeparator` | 卡片分隔符 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/widgets/card_widget.py` | 卡片分隔符，归入卡片与布局页 |
| P3 | `VBoxLayout` | 垂直布局 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/layout/v_box_layout.py` | 垂直布局辅助类，归入卡片与布局页 |

### 设置卡片 (`settings.html`)（1 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P2 | `AcrylicComboBoxSettingCard` | 亚克力下拉框设置卡 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/material/acrylic_combo_box.py` | 亚克力设置卡，建议补充至设置卡片页或亚克力页 |

### 下拉框 (`combos.html`)（1 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P2 | `ComboMenu` | 下拉框菜单 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/widgets/combo_box.py`（类名为 `ComboBoxMenu`） | 原站 `componentlist` 旧名/笔误；实际源码类为 `ComboBoxMenu`（`components/widgets/combo_box.py`），文档应以 `ComboBoxMenu` 收录并备注原站差异 |

### 滑动条与数值输入 (`sliders.html`)（1 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P3 | `HollowHandleStyle` | 中空滑块样式代理 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/widgets/slider.py` | 中空滑块样式代理，归入 Slider 小节 |

### 日期与时间 (`date-time.html`)（1 个）

| 优先级 | 类名 | 原站描述 | 原站来源 | 源码路径 | 补充建议 |
| :---: | --- | --- | --- | --- | --- |
| P3 | `TimePickerBase` | 时间选择器基类 | [`componentlist`](https://qfluentwidgets.com/zh/pages/componentlist/) | `qfluentwidgets/components/date_time/time_picker.py` | 时间选择器基类，归入日期与时间页 |

## 四、建议补充的独立指南主题（6 个）

原站具有独立页面，当前 `docs/site` 尚未拆出对应页面（或仅简略合并在 `common-utils.html` / `labels-icons.html` 中）：

| 优先级 | 原站页面 | 原站主要小节 | 当前文档覆盖情况 | 建议动作 |
| :---: | --- | --- | --- | --- |
| P1 | [`/zh/pages/icon/`](https://qfluentwidgets.com/zh/pages/icon/) | 内置图标、适配 Qt 原生组件、自定义图标（改色/SVG/图标字体） | 仅在 `labels-icons.html` 简略提及 | 独立拆页或扩充为图标指南，与 `extra-icons.html` 互链 |
| P1 | [`/zh/pages/theme/`](https://qfluentwidgets.com/zh/pages/theme/) | 切换主题、样式表、跟随系统主题、自定义样式、主题色、字体 | 合并在 `common-utils.html` | 补全主题与样式表完整教程（含系统主题色监听与自定义 QSS） |
| P1 | [`/zh/pages/components/config/`](https://qfluentwidgets.com/zh/pages/components/config/) | 设计原理、使用方式 | 合并在 `common-utils.html` | 补充 `QConfig` / `ConfigItem` 完整建模与持久化示例 |
| P2 | [`/zh/pages/designer/`](https://qfluentwidgets.com/zh/pages/designer/) | 使用 Client、提升控件、复杂示例 | 未收录 | 如需面向 Qt Designer 用户，新增提升控件步骤页 |
| P2 | [`/zh/pages/i18n/`](https://qfluentwidgets.com/zh/pages/i18n/) | 国际化与贡献翻译 | 未收录 | 补充 `FluentTranslator` + 自定义 `.qm` 翻译加载示例 |
| P2 | [`/zh/pages/faq/`](https://qfluentwidgets.com/zh/pages/faq/) | 常见问题排查（9 节） | 未收录 | 汇总安装、背景失效、高分屏、打包等高频问题 |

## 五、推荐更新顺序

1. **P1（核心高价值）**：补齐 `AcrylicBrush`、`FluentWidget`、`ToolTip`，并扩充/拆分「图标」「主题与样式」「`QConfig` 配置」指南。
2. **P2（常用组件与子类）**：补齐 `FluentTitleBar` / `MSFluentTitleBar` / `SplitTitleBar`、`NavigationAvatarWidget` / `NavigationTreeWidget`、`SmoothScroll` / `SmoothScrollDelegate`、`FlipImageDelegate`、`MaskDialogBase`、`BreadcrumbItem` / `PivotItem` / `SegmentedItem`、亚克力菜单/设置卡变体，以及修正收录 `ComboBoxMenu`（备注原站 `ComboMenu`）。
3. **P3（基类与内部辅助类）**：以「子类与基类速查表」形式批量补入对应页面末尾，避免打断正文阅读动线。

## 六、同步说明（可选补充）

本次核对还发现仓库源码已实现 **10 个与原站 PRO 同名** 的控件与 **9 个等价/相近** 控件（详见同目录 `官方控件支持与未支持清单.md`），其中 `CircleColorPicker`、`DropDownColorPalette`、`ScreenColorPicker`、`Drawer`、`LabelLineEdit`、`MenuBar`、`Skeleton`、`Tag`、`ToolTipSlider`、`TopNavigationBar` 均已在 `docs/site` 的 `custom` / `liber` 栏目有文档，后续可在 `differences.html` 中增加与原站 PRO 清单的对照状态。
