# 扩展控件 UI 设计与开发计划

## 基线和交付范围

按 2026-12-28《官方控件支持与未支持清单》第五节，以 PySide6 分支 `56e9373` 为基线。已有的 203 项开源能力、10 项同名扩展、9 项近似实现保持原接口。下面列出本轮 112 个目标类，P1 / P2 / P3 各 25 / 50 / 37 个。前四批沿用原建议，其中树形选择两项属于 P2。

实现使用仓库已有的 Fluent 控件和 PySide6。验收依据为清单所述用途和本项目的公开接口。没有对商业版进行源码、签名、像素或行为一致性认证。音频波形沿用清单拼写 `AudiowaveformWidget`。

## UI 设计

以用户筛选、导入、查看结果的顺序组织交互。下面的组合用于验证控件在同一页面上的配合。方括号表示可操作区域，实心圆表示可拖动端点。

```text
筛选条件      [项目组 ▾]  [设计 ×] [开发 ×]       [快捷键]
导入时段      [开始日期 — 结束日期 ▾]    20 ━●━━━●━ 80
文件          ┌────────────────────────────────────┐
              │       拖入本地文件或 [浏览]        │
              └────────────────────────────────────┘
处理状态      ● 选择文件 ─── ● 校验 ─── ○ 完成    [ 65% ]
结果          [全部]  [已通过]  [需处理]       [‹] 1 2 … 9 [›]
```

| 部位 | 视觉与布局 | 交互与异常 |
| --- | --- | --- |
| 输入与命令 | 正文与已有 LineEdit 对齐。以 32 逻辑像素为标准输入高度参考，组内间隔 8，组间 16。描边、填充、透明三种层次区分操作强度 | 保留焦点提示，禁用态忽略输入。双端滑块在接近边界时仍可用键盘调整。标签移除与选中分离 |
| 弹层与日历 | 选择项用强调色，范围中间用低对比度底色。当前值与候选项分开 | 无效日期不可提交。取消保留原值，跨月与反向选择需得到有序范围 |
| 状态反馈 | 进度条表达完成比例，步骤标示当前阶段。短通知避免遮挡主要操作 | 区分零进度与未知进度。关闭、隐藏、销毁后释放计时和绘制资源 |
| 数据与导航 | 表格提供网格、分隔线和圆角三种层次。列表和标签页保持选中状态可辨识 | View 使用外部模型，Widget 支持逐项操作。关闭当前页、删除首尾项时校验当前索引与可见内容 |
| 文件与媒体 | 拖放区提供边界和浏览入口。对比、放大、裁剪基于原图坐标。瀑布流按可用宽度计算列数 | 拒绝远程 URL 和错误路径类型，不在控件中执行上传。空图、空集合和容器收窄须能正常显示 |
| 设置与窗口 | 复用设置卡、调色盘、导航和窗口布局。设置区与预览区共享选中值 | 用户操作与外部配置修改应双向同步。检查重复赋值、关闭窗口、重新打开 |

优先使用现有 semanticColor、designMetric 与 Qt 调色板。浅色和深色分别检查文字、焦点、禁用、悬停与选中。绘制按逻辑像素计算，文字按实际字体度量。高 DPI、多屏弹层和原生文件对话框需在桌面环境单独验收。

## 排期和依赖

批次顺序表示优先级和验收次序。无依赖的实现可以并行。先稳定基础输入、进度、日历和列表，再验收依赖它们的设置卡、通知、筛选与窗口。四组分别在 `inputs_*`、`feedback_*`、`media_*`、`views_*` 模块中开发并提供独立测试，集成时统一登记公开接口。

| 批次 | 目标 | 数量 | 验收要点 |
| --- | --- | ---: | --- |
| 1 | 表单与筛选 | 7 | 拖动任一端点时保留合法区间。多选保留已选项。键盘可录入、删除和更正。 |
| 2 | 任务反馈 | 7 | 翻到首页、末页后禁用越界操作。任务从忙碌切换到已知进度，通知可关闭。 |
| 3 | 导入与排布 | 7 | 区分文件与目录，验证整个拖放集合。检查跨月区间和容器缩放后的位置。 |
| 4 | 编辑与导航 | 6 | 检查多行缩进、标签关闭后当前页、父子节点选择和透明底色。 |
| 5 | 输入变体与设置 | 16 | 优先复用已有命令、选择及配置接口。写入一次后再由外部更新，检查回显与信号次数。 |
| 6 | 内容与视图 | 32 | 检查裁剪输出像素和透明区、轮播方向、委托绘制、过滤和评分。空模型与加载态均可呈现。 |
| 7 | 样式与组合 | 37 | 逐项比对基类与变体的差异，检查主题切换、弹窗生命周期、菜单与工具栏、透明区域和禁用日期。 |

### 分批明细

**1 · 表单与筛选**

- P1　`RangeSlider`、`MultiSelectionComboBox`、`FontComboBox`、`TokenLineEdit`、`PinBox`、`Chip`、`ShortcutPicker`

**2 · 任务反馈**

- P1　`Toast`、`ProgressToast`、`ProgressInfoBar`、`ProgressPushButton`、`IndeterminateProgressPushButton`、`StepProgressBar`、`Pager`

**3 · 导入与排布**

- P1　`DropSingleFileWidget`、`DropMultiFilesWidget`、`DropSingleFolderWidget`、`DropMultiFoldersWidget`、`RangeCalendarPicker`、`CalendarTimePicker`、`WaterfallLayout`

**4 · 编辑与导航**

- P1　`CodeEdit`、`RoundTabBar`、`RoundTabWidget`、`TransparentComboBox`
- P2　`TreeComboBox`、`MultiSelectionTreeComboBox`

**5 · 输入变体与设置**

- P2　`FilledPushButton`、`FilledToolButton`、`HyperlinkToolButton`、`OutlinedPushButton`、`OutlinedToolButton`、`RoundPushButton`、`SubtitleRadioButton`、`TextPushButton`、`TextToolButton`、`RoundToolButton`、`SubtitleCheckBox`、`ShortcutDialog`、`ColorPaletteSettingCard`、`ColorPickerSettingCard`、`MultiSelectionComboBoxSettingCard`、`ShortcutSettingCard`

**6 · 内容与视图**

- P2　`AvatarPicker`、`ImageComparisonSlider`、`ImageCropper`、`ImageMagnifierWidget`、`FlyoutDialog`、`TopNavigationDialog`、`ExclusiveLiteFilter`、`MultiSelectionLiteFilter`、`MultiScoreWidget`、`MultiSegmentProgressRing`、`RadialGauge`、`SingleScoreWidget`、`StarWidget`、`CategoryCardListView`、`CategoryCardListWidget`、`GridTableView`、`GridTableWidget`、`HorizontalCarousel`、`LineTableView`、`LineTableWidget`、`NoInternetStatusWidget`、`RoundListView`、`RoundListWidget`、`RoundTableView`、`RoundTableWidget`、`TimeLineCard`、`TimeLineWidget`、`ToolBox`、`VerticalCarousel`、`ArticleSkeleton`、`CirclePersonaSkeleton`、`SquarePersonaSkeleton`

**7 · 样式与组合**

- P3　`GlassPushButton`、`LuminaPushButton`、`TransparentCircleToolButton`、`ImageWatermarkWidget`、`OutlinedPlainTextEdit`、`OutlinedTextBrowser`、`OutlinedTextEdit`、`TextWatermarkWidget`、`ProCalendarPicker`、`AudiowaveformWidget`、`CustomDropDownColorPalette`、`CustomDropDownColorPicker`、`IndeterminateProgressRingDialog`、`FilledMSNavigationBar`、`FilledNavigationBar`、`OutlinedExclusiveLiteFilter`、`OutlinedMultiSelectionLiteFilter`、`GuideWindow`、`FilledFluentWindow`、`FilledMSFluentWindow`、`FilledSplitFluentWindow`、`FluentMainWindow`、`FilledProgressBar`、`IndeterminateProgressToast`、`RoundProgressInfoBar`、`SimpleToastView`、`AccentCardWidget`、`ContentDashboardCardWidget`、`DashboardCardWidget`、`FlowCircleColorPicker`、`HorizontalCircleColorPicker`、`SqueezeCarousel`、`TransparentRoundListView`、`TransparentRoundListWidget`、`VerticalCircleColorPicker`、`CustomColorPaletteSettingCard`、`CustomColorPickerSettingCard`

## 预览和接入

在仓库根目录运行 `python examples/liber_gallery/main.py`。在搜索框中输入类名，可以查看独立预览、源码位置和调用示例。窗口、对话框和通知通过「打开预览」触发。设置卡使用示例配置，媒体预览使用本地生成的测试图和数值样本。

应用从 `qfluentwidgets` 或 `qfluentwidgets.components` 导入控件。下面的表单用两个端点表示筛选范围，按回车添加标签。

```python
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget
from qfluentwidgets import BodyLabel, MultiSelectionComboBox, RangeSlider, TokenLineEdit

app = QApplication([])
page = QWidget()
layout = QVBoxLayout(page)
groups = MultiSelectionComboBox()
groups.addItems(["设计", "开发", "测试"])
groups.setSelectedTexts(["设计"])
interval = RangeSlider()
interval.setRange(0, 100)
interval.setValues(20, 80)
tags = TokenLineEdit()
tags.setPlaceholderText("输入标签后按回车")
summary = BodyLabel()

def refresh():
    low, high = interval.values()
    selection = "、".join(groups.selectedTexts()) or "全部"
    summary.setText(f"{selection} · {low} 至 {high} · {len(tags.tokens())} 个标签")

groups.selectionChanged.connect(refresh)
interval.valueChanged.connect(refresh)
tags.tokensChanged.connect(refresh)
for control in (groups, interval, tags, summary):
    layout.addWidget(control)
refresh()
page.resize(420, 230)
page.show()
app.exec()
```

| 场景 | 调用约定 |
| --- | --- |
| 日历 | `setDateRange()` 限制可选日期，`setDateRangeValues()` 设置选中起止日。拒绝禁用端点，反向输入会交换端点 |
| 拖放 | 仅接受本地路径的复制操作。单选取首个有效项，多选去重，错误类型经 `rejected` 反馈。含远程 URL 的拖放整体忽略 |
| 标签页 | 同一标签栏的 `routeKey` 必须唯一。需要自动关闭时启用 `autoClose=True`。默认由使用者处理 `tabCloseRequested` |
| 分页 | 有内容时页码从 1 开始，无内容时页码为 0。设置条目总数与每页数量时会自动调整当前页 |
| 音频 | `setSamples()` 接收已解码的数值序列，`setProgress()` 接收 0 到 1 的进度。播放和解码由应用处理 |

## 合并检查

1. 核对每个目标类可从 `qfluentwidgets` 导入，保留旧 API 清单和可选依赖的延迟加载。检查新模块名未意外进入顶层通配导出。
2. 在仓库根目录使用已安装项目依赖的 Python，执行以下 PowerShell 命令。按测试文件分别运行可隔离 QApplication 与全局主题状态。

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
python -m unittest discover -s tests -p "test_controls_*.py"
python -m unittest tests.test_m12_public_api
```

3. 在 Gallery 检查交互示例，切换浅色、深色和紧凑密度，缩小可用宽度，检查文本截断、焦点及组件退出后的清理。
4. 在任务分支复核差异、运行回归，确认不含生成资源、个人配置和无关文件后合入本地 PySide6。保留原始清单作为开发前快照。
