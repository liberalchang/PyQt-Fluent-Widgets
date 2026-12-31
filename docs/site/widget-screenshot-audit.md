# 逐控件截图审查报告

本报告覆盖 `docs/site/widget-screenshot-manifest.json` 中全部 486 个控件 × 中英文共 972 张截图。

## 统计摘要

- 控件数：486，截图数：972
- 存在基线问题的控件：361（已修复 361）
- 保留的非视觉 API 信息面板：0；representative 残留：0
- 复核通过（无基线问题）：125
- 问题类型分布：{"过空/过小/其他": 251, "启动前卡片": 76, "元数据面板": 34}
- 启动前卡片残留：0；可视化控件误用元数据面板：0；代码块面板残留：0
- 预览异常：0；宽度/高度异常：0；英文 CJK 残留：0；重复哈希：0
- 遗留问题总数：0

## 已转为可视化演示的控件

原 32 个 representative（代码块/元数据面板）控件已全部改为真实 FluentKit 可视化界面演示：

`AppWorkflows`, `AsyncPagedWindowCache`, `CloseDecision`, `ConversationAdapters`, `ConversationRepository`, `DesignTokensAndStyleHelpers`, `DocumentRecord`, `DrawingWorkbenchAPI`, `FluentTranslator`, `InfoBadgeManager`, `InfoBadgePosition`, `InfoBarManager`, `InfoLevel`, `PresetStore`, `QConfig`, `RequestEpochGuard`, `RequestToken`, `StreamingMarkdownParser`, `SubmissionLock`, `UndoCommand`, `UndoRedoManager`, `UndoStack`, `VispyCoreModels`, `WindowMaterialAPIs`, `WorkspaceSnapshot`, `WorkspaceUtils`, `diff-parsing-models`, `io_ext`, `layout-helper-enums`, `qconfig-singleton`, `setTheme`, `setThemeColor`

## 控件明细

| 控件 id | 分类 | 问题类型 | 修复方式 | 修复后状态 |
| --- | --- | --- | --- | --- |
| `PushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PrimaryPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PrimaryToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TransparentPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TransparentToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `HyperlinkButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TogglePushButton` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ToggleToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TransparentTogglePushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TransparentToggleToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PillPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PillToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DropDownPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DropDownToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SplitPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SplitToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RadioButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `FilledPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `FilledToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `OutlinedPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `OutlinedToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TextPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TextToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RoundPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RoundToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `HyperlinkToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `GlassPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `LuminaPushButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TransparentCircleToolButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `Chip` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CheckBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SwitchButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SubtitleCheckBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SubtitleRadioButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ComboBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `EditableComboBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ModelComboBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ComboBoxMenu` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FontComboBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `MultiSelectionComboBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TransparentComboBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TreeComboBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `MultiSelectionTreeComboBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `LineEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SearchLineEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PasswordLineEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TextEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PlainTextEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TextBrowser` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `LabelLineEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CodeEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PinBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TokenLineEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `OutlinedTextEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `OutlinedPlainTextEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `OutlinedTextBrowser` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `chat-input` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `Slider` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ClickableSlider` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ToolTipSlider` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SpinBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DoubleSpinBox` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CompactSpinBox` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `CompactDoubleSpinBox` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `HollowHandleStyle` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `RangeSlider` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `number-box` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `unit-spin-box` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `CalendarPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `FastCalendarPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DatePicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ZhDatePicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TimePicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AMTimePicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DatePickerBase` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `TimePickerBase` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ProCalendarPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RangeCalendarPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CalendarTimePicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DateEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TimeEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DateTimeEdit` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ColorPickerButton` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `CircleColorPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ScreenColorPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ColorButton` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ColorPalette` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DropDownColorPalette` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CustomDropDownColorPalette` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CustomDropDownColorPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `HorizontalCircleColorPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `VerticalCircleColorPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `FlowCircleColorPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ShortcutPicker` | input | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `path-picker` | input | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FlowLayout` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AdaptiveFlowLayout` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ExpandLayout` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `CardSeparator` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `VBoxLayout` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `WaterfallLayout` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AdaptiveLayout` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AdaptiveGridLayout` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AdaptivePanel` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `FluentSplitter` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DragOnlySplitter` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `list-details-view` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `fluent-dock-widget` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ResponsiveWorkspace` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `CompactPane` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FluentDockHost` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ScrollArea` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SingleDirectionScrollArea` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SmoothScrollArea` | layout | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SmoothScroll` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `SmoothScrollDelegate` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ScrollBar` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `SmoothScrollBar` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ScrollBarHandleDisplayMode` | layout | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `CardWidget` | cards | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ElevatedCardWidget` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `HeaderCardWidget` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AccentCardWidget` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DashboardCardWidget` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ContentDashboardCardWidget` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SettingCardGroup` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SettingCard` | cards | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `SwitchSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ComboBoxSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RangeSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ColorSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PushSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `OptionsSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `MultiSelectionComboBoxSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ShortcutSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ColorPaletteSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CustomColorPaletteSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ColorPickerSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CustomColorPickerSettingCard` | cards | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ListWidget` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ListView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TreeWidget` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TreeView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RoundListWidget` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RoundListView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TransparentRoundListWidget` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TransparentRoundListView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CategoryCardListWidget` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CategoryCardListView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ListItemDelegate` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `TreeItemDelegate` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `TableWidget` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `TableView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SortableTableWidget` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `SortableTableView` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `RoundTableWidget` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RoundTableView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `LineTableWidget` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `LineTableView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `GridTableWidget` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `GridTableView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TableItemDelegate` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FrozenColumnTableView` | data | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `fluent-data-grid` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FluentTreeGrid` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `VirtualListView` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `LazyTreeGridModel` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `GroupedDataModel` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `PagedDataGridModel` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `PagedDataSourceController` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `property-grid` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `fluent-form` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FilterBuilder` | data | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `PropertyInspector` | data | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `DataFormBinder` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `DataEditHistory` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `RemoteSearchSelector` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `RemoteSingleSelector` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `RemoteMultiSelector` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AsyncFormWizard` | data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `Pager` | data | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `NavigationInterface` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `NavigationBar` | navigation | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `NavigationPanel` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `NavigationAvatarWidget` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `NavigationTreeWidget` | navigation | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `NavigationWidget` | navigation | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `NavigationPushButton` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `NavigationToolButton` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `NavigationBarPushButton` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `NavigationSeparator` | navigation | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `NavigationItemHeader` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `NavigationUserCard` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `NavigationDisplayMode` | navigation | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FilledNavigationBar` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `FilledMSNavigationBar` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `Pivot` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SegmentedWidget` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `BreadcrumbBar` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `BreadcrumbWidget` | navigation | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `BreadcrumbItem` | navigation | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `PivotItem` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `SegmentedItem` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `SegmentedToolItem` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `SegmentedToggleToolItem` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `TopNavigationBar` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `SegmentedToggleToolWidget` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TabBar` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TabWidget` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `FlipView` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PipsPager` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TransitionStackedWidget` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `FlipImageDelegate` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `PipsScrollButtonDisplayMode` | navigation | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `RoundTabBar` | navigation | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `RoundTabWidget` | navigation | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `DocumentTabView` | navigation | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `HorizontalPipsPager` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `HorizontalFlipView` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `VerticalFlipView` | navigation | 过空/过小/其他 | 改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。 | 已修复 |
| `ExclusiveLiteFilter` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `MultiSelectionLiteFilter` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `OutlinedExclusiveLiteFilter` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `OutlinedMultiSelectionLiteFilter` | navigation | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RoundMenu` | menu | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `CheckableMenu` | menu | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `SystemTrayMenu` | menu | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `CompleterMenu` | menu | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `TextEditMenu` | menu | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `MenuBar` | menu | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `MenuBarItem` | menu | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `CommandBar` | menu | 过空/过小/其他 | 补全为完整图标+文字命令栏、分隔符与执行状态文案，并扩展铺满内容区。 | 已修复 |
| `CommandBarView` | menu | 过空/过小/其他 | 改为完整命令栏/命令面板/管理面板界面（含命令列表与快捷键）。 | 已修复 |
| `VerticalCommandBar` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `ResponsiveCommandBar` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `MovableCommandBar` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `VerticalCommandBarView` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `ResponsiveCommandBarView` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `MovableCommandBarView` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `CommandManager` | menu | 过空/过小/其他 | 改为完整命令栏/命令面板/管理面板界面（含命令列表与快捷键）。 | 已修复 |
| `CommandPalette` | menu | 过空/过小/其他 | 改为完整命令栏/命令面板/管理面板界面（含命令列表与快捷键）。 | 已修复 |
| `VerticalToolPanel` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `VerticalToolPanelView` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `HorizontalToolPanelView` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `ScrollableToolPanelView` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `ResponsiveToolPanelView` | menu | 启动前卡片 | 改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。 | 已修复 |
| `FluentWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `MSFluentWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `SplitFluentWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `SplashScreen` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `FluentWidget` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `FluentTitleBar` | windows | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `MSFluentTitleBar` | windows | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `SplitTitleBar` | windows | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FilledFluentWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `FilledMSFluentWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `FilledSplitFluentWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `FluentMainWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `FluentWidgetTitleBar` | windows | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FluentTitleBarButton` | windows | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `TopNavigationFluentWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `DrawerWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `Drawer` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `FluentHybridWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `HybridSplashScreen` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `GuideWindow` | windows | 启动前卡片 | 改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。 | 已修复 |
| `InfoBar` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `InfoBadge` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DotInfoBadge` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `IconInfoBadge` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `StateToolTip` | feedback | 启动前卡片 | 改为渲染真实已弹出的提示气泡 / 浮出面板界面。 | 已修复 |
| `Toast` | feedback | 启动前卡片 | 改为嵌入真实 Toast / 进度通知控件界面。 | 已修复 |
| `ProgressToast` | feedback | 启动前卡片 | 改为嵌入真实 Toast / 进度通知控件界面。 | 已修复 |
| `IndeterminateProgressToast` | feedback | 启动前卡片 | 改为嵌入真实 Toast / 进度通知控件界面。 | 已修复 |
| `SimpleToastView` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ProgressInfoBar` | feedback | 启动前卡片 | 改为嵌入真实 Toast / 进度通知控件界面。 | 已修复 |
| `RoundProgressInfoBar` | feedback | 启动前卡片 | 改为嵌入真实 Toast / 进度通知控件界面。 | 已修复 |
| `InfoLevel` | feedback | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `InfoBadgePosition` | feedback | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `InfoBadgeManager` | feedback | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `InfoBarManager` | feedback | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `NoInternetStatusWidget` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ArticleSkeleton` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CirclePersonaSkeleton` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SquarePersonaSkeleton` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `StateView` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `EmptyState` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `Skeleton` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `StatusBadge` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `Tag` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `StatusBar` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `StarWidget` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SingleScoreWidget` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `MultiScoreWidget` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ProgressBar` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `IndeterminateProgressBar` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ProgressRing` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `IndeterminateProgressRing` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `FilledProgressBar` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ProgressPushButton` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `IndeterminateProgressPushButton` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `StepProgressBar` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `MultiSegmentProgressRing` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `RadialGauge` | feedback | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TaskCenter` | feedback | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `LogConsole` | feedback | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `NotificationCenter` | feedback | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `MessageBox` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `Dialog` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `MessageDialog` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `MessageBoxBase` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `FolderListDialog` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `ColorDialog` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `MaskDialogBase` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `FlyoutDialog` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `TopNavigationDialog` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `IndeterminateProgressRingDialog` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `ShortcutDialog` | feedback | 启动前卡片 | 改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。 | 已修复 |
| `ToolTipFilter` | feedback | 启动前卡片 | 改为渲染真实已弹出的提示气泡 / 浮出面板界面。 | 已修复 |
| `TeachingTip` | feedback | 启动前卡片 | 改为渲染真实已弹出的提示气泡 / 浮出面板界面。 | 已修复 |
| `Flyout` | feedback | 启动前卡片 | 改为渲染真实已弹出的提示气泡 / 浮出面板界面。 | 已修复 |
| `ToolTip` | feedback | 启动前卡片 | 改为渲染真实已弹出的提示气泡 / 浮出面板界面。 | 已修复 |
| `TeachingTipTailPosition` | feedback | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `FlyoutAnimation` | feedback | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `MenuDelegate` | feedback | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AntDesignIcon` | icons | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DrawIcon` | icons | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `FluentIcon` | icons | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `icon-browser` | icons | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `icon-guide` | icons | 过空/过小/其他 | 补全真实控件界面与示例内容（主题设置+组件预览、语义色块、图标尺寸阶梯与用法）。 | 已修复 |
| `DisplayLabel` | appearance | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TitleLabel` | appearance | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `BodyLabel` | appearance | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `HyperlinkLabel` | appearance | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SubtitleLabel` | appearance | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `StrongBodyLabel` | appearance | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `CaptionLabel` | appearance | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `IconWidget` | appearance | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AvatarWidget` | appearance | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ImageLabel` | appearance | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `PixmapLabel` | appearance | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `MediaPlayer` | multimedia | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `StandardMediaPlayBar` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SimpleMediaPlayBar` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `VideoWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `MediaPlayerBase` | multimedia | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `MediaPlayBarBase` | multimedia | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `MediaPlayBarButton` | multimedia | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `VolumeView` | multimedia | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `GraphicsVideoItem` | multimedia | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AvatarPicker` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ImageCropper` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ImageComparisonSlider` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ImageMagnifierWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TextWatermarkWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ImageWatermarkWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AudiowaveformWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DropSingleFileWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DropMultiFilesWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DropSingleFolderWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DropMultiFoldersWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `HorizontalCarousel` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `VerticalCarousel` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `SqueezeCarousel` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TimeLineWidget` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `TimeLineCard` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ToolBox` | multimedia | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `EChartsWidget` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `EChartsWidgetStrict` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `LineChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AreaChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `BarChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `PieChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `DonutChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ScatterChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `RadarChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `GaugeChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `CandlestickChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `TreemapChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `MapChart` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `Chart3D` | charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `VispyWidget2D` | drawing | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `VispyWidget3D` | drawing | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DrawingView` | drawing | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `InteractiveDrawingWidget` | drawing | 过空/过小/其他 | 修复绘图画布初始视图矩形与示例图元，使网格与矩形/圆/折线/多边形清晰可见。 | 已修复 |
| `VispySceneView` | drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ImageAsset` | drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `PcdAsset` | drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `PlyAsset` | drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `StlAsset` | drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `GlbAsset` | drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ScenePropertyPanel` | drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ScenePropertyBinder` | drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `LayerPanel` | drawing | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AxisIndicator` | drawing | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ViewCube` | drawing | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ScaleBar` | drawing | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `MeasureTool` | drawing | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ColorBar` | drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ChatConversationView` | ai | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ChatMessageWidget` | ai | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CodeBlockWidget` | ai | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ChatBubble` | ai | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `StreamingChatView` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `assistant-panel` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ExtendedToolCallCard` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `EditableApprovalCard` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `SuggestionCardGroup` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `SuggestionCard` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ToolCallCard` | ai | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `DiffView` | ai | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `ApprovalCard` | ai | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `CitationView` | ai | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AttachmentChip` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AttachmentStrip` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `SceneCitationCard` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `SceneCitationList` | ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `diff-parsing-models` | ai | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `StreamingMarkdownParser` | ai | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `WindowMaterialAPIs` | material | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `WindowMaterialController` | material | 元数据面板 | 改为真实材质控制器窗口 / 材质模式卡片界面。 | 已修复 |
| `material_surface` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `WindowMaterial` | material | 元数据面板 | 改为真实材质控制器窗口 / 材质模式卡片界面。 | 已修复 |
| `window-material-acceptance` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicComboBoxSettingCard` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicMenu` | material | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `AcrylicLineEdit` | material | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AcrylicComboBox` | material | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `AcrylicLabel` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicBrush` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicWidget` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicCheckableMenu` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicSystemTrayMenu` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicCheckableSystemTrayMenu` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicCompleterMenu` | material | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `AcrylicLineEditMenu` | material | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `AcrylicFlyoutView` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicFlyoutViewBase` | material | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `AcrylicLineEditBase` | material | 启动前卡片 | 改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。 | 已修复 |
| `AcrylicToolTipFilter` | material | 启动前卡片 | 改为渲染真实已弹出的提示气泡 / 浮出面板界面。 | 已修复 |
| `setTheme` | material | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `setThemeColor` | material | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `qconfig-singleton` | material | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `FluentTranslator` | material | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `DesignTokensAndStyleHelpers` | material | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `theme-designer` | material | 过空/过小/其他 | 补全真实控件界面与示例内容（主题设置+组件预览、语义色块、图标尺寸阶梯与用法）。 | 已修复 |
| `QConfig` | material | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `theme-style-guide` | material | 过空/过小/其他 | 补全真实控件界面与示例内容（主题设置+组件预览、语义色块、图标尺寸阶梯与用法）。 | 已修复 |
| `RequestEpochGuard` | eng-data | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `RequestToken` | eng-data | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `SubmissionLock` | eng-data | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `AsyncPagedWindowCache` | eng-data | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `AppWorkflows` | eng-data | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `file-manager-page` | eng-data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `paged-data-workspace` | eng-data | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `DocumentRecord` | eng-workspace | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `CloseDecision` | eng-workspace | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `WorkspaceManager` | eng-workspace | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `WorkspaceSnapshot` | eng-workspace | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `PresetStore` | eng-workspace | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `AutoHideDockManager` | eng-workspace | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `layout-helper-enums` | eng-workspace | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `multi-document-workspace` | eng-workspace | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `UndoRedoManager` | eng-workspace | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `UndoCommand` | eng-workspace | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `UndoStack` | eng-workspace | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `WorkspaceUtils` | eng-workspace | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `DrawingViewWorkbench` | eng-drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `DrawingViewWorkbenchBlank` | eng-drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `scene-viewer-page` | eng-drawing | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `VispyCoreModels` | eng-drawing | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `DrawingWorkbenchAPI` | eng-drawing | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `StreamingSceneView` | eng-drawing | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `SurfacePicker` | eng-drawing | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `SceneProject` | eng-drawing | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `io_ext` | eng-drawing | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `ConversationWorkspace` | eng-ai | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `VirtualMessageList` | eng-ai | 过空/过小/其他 | 拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。 | 已修复 |
| `VirtualMessageRowWidget` | eng-ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ScrollAnchor` | eng-ai | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
| `ConversationCoordinator` | eng-ai | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `ConversationRepository` | eng-ai | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `MockEventReplayer` | eng-ai | 启动前卡片 | 改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。 | 已修复 |
| `ConversationAdapters` | eng-ai | 元数据面板 | 改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。 | 已修复 |
| `ChartManager` | eng-charts | — | 原预览已是真实 FluentKit 渲染，复核通过。 | 通过 |
