# M13 Fluent 设计体系 2.0 与主题设计器使用指南

本文说明 M13 批落地的全部 A–D 交付能力：设计令牌审计与批处理刷新、版本计数（供 M11 缓存失效）、可撤销与隔离预览的 **Theme Designer（主题设计器）**、草稿 JSON 导入/导出/校验/回滚、无障碍与 WCAG 对比度检查、材质降级（Mica/Acrylic/高对比度）以及解耦的 QSS 适配层。

> 所有新增模块均采用**显式子模块导入**，未修改全局 `qfluentwidgets/__init__.py`，也未修改其他并行组负责的 `data_grid.py`、`command_bar.py`、`menu.py`、`adaptive_layout.py`、`style_sheet.py` 与 `icon.py`。

## 1. 模块清单与导入路径

| 模块 | 职责 |
|---|---|
| `qfluentwidgets.common.design_tokens` | 扩展 `MaterialMode`、`batchTokenUpdates()`、`designTokens.version()`、M11 缓存失效钩子 `registerCacheInvalidator()`、全局/局部 `snapshot` / `restore`、来源查询（`colorSource` / `metricSource` / `motionSource`）与高对比度默认调色板；完整保留 M2 既有 API |
| `qfluentwidgets.common.theme_draft` | 声明式草稿模型 `ThemeDraft`（`schemaVersion=1`）、严格校验（禁止脚本/任意 QSS 注入与未来版本覆盖）、结构化差异 `diff_drafts()`、原子 JSON 读写、`DraftHistory`（滑动合并撤销/重做）及原子批提交 |
| `qfluentwidgets.common.theme_a11y` | WCAG 2.1 相对亮度与对比度（含透明合成）、核心语义对审计 `audit_theme_contrast()`、诚实的平台材质探测与降级 `detect_material_support()` / `resolve_effective_material()`、原生 Windows DWM Mica/Acrylic 窗口材质应用与恢复 `apply_window_material_effect()` / `restore_window_material_effect()`、DPI 与字体度量快照 `dpi_scale_snapshot()`、交互控件无障碍扫描 `audit_widget_accessibility()` 及 M13.1 审计表 |
| `qfluentwidgets.common.theme_qss_adapter` | 解耦 QSS 适配层（页面层次 / 导航 / 命令栏 / 输入与报错 / 数据网格 / 状态反馈）、旧 `--ThemeColor*` 与 `--FontFamilies` QSS 兼容渲染 `render_legacy_compat_qss()` 以及自动订阅/销毁的 `ThemeQssAdapter` |
| `qfluentwidgets.components.theme_designer.catalog` | 统一中文设置目录（29 颜色 + 99 尺寸 + 7 动效 + 6 常用，100% 中文覆盖）、别名与精确优先排序搜索 |
| `qfluentwidgets.components.theme_designer.editors` | 可复用行内编辑与辅助组件（分段 0–5000 ms 动效滑块、主题色色块选择器、三行密度示意、字体回退编辑器、修改清单、导入合并/替换差异对话框、外部冲突确认对话框、只读检查详情） |
| `qfluentwidgets.components.theme_designer.specimens` | `StateSpecimenPanel`（「预览示例 · 项目管理」模拟示例页，全部假数据且按钮不写文件）、七类动效上下文单次演示舞台（`MotionContextPreview`）、示例状态切换及独立标准状态样例（兼容旧版 API） |
| `qfluentwidgets.components.theme_designer.designer_window` | `ThemeDesignerWidget` / `ThemeDesignerDialog` 双区重构设计器（左侧设置 + 右侧实时预览 + 固定底栏、三档响应式断点、原效果对比、隔离草稿求值、显式槽位移除、外部冲突三方合并） |
| `examples/liber_gallery/gallery_window.py` | 仅在顶栏 `paramBar` 增加「主题设计器」按钮及 `openThemeDesigner()` 方法，并在 `cleanup()` 两处 `qconfig` 断开块之间对称关闭对话框 |
| `examples/layout/theme_designer_demo.py` | 可运行组合示例（设计器 + `TopNavigationBar` + `CommandBar` + `FluentForm` + `FluentDataGrid`） |

## 2. M13.1 令牌与硬编码基线审计表

基于当前仓库源码静态盘点（`qfluentwidgets/_rc/qss/light/*.qss` 与 `dark/*.qss` 合计 449 处 hex/`rgba` 字面量）：

| 控件 | 状态覆盖 | 对应令牌 | 当前硬编码基线 | 文件 | 当前状态 |
|---|---|---|---|---|---|
| `TopNavigationBar` / `PageTab` | 普通 / 悬停 / 选中 / 焦点 | `BG_HOVER` / `BG_SELECTED` / `FOCUS_RING` / `navItemHeight` | `lightSelectedColor` / `darkSelectedColor` 初始为空 `QColor()` | `qfluentwidgets/components/navigation/top_navigation_bar.py` | 已接入令牌，待进一步统一焦点环对比度 |
| `CommandBar` / `CommandButton` | 普通 / 按下 / 禁用 / 溢出 | `commandBarHeight` / `commandSpacing` / `BG_HOVER` / `BG_PRESSED` | `menu.setShadowEffect(..., QColor(0,0,0,0))` 1 处 | `qfluentwidgets/components/widgets/command_bar.py` | 已订阅 `designTokens`，本轮经适配层验证 |
| `RoundMenu` / `CheckableMenu` | 边框 / 文字 / 阴影 | `BORDER_SUBTLE` / `TEXT_PRIMARY` / `BG_ELEVATED` | 3 处 `QColor` 字面量（边框 alpha=25、文字 alpha=200/153、阴影 alpha=30） | `qfluentwidgets/components/widgets/menu.py` | 解耦，建议菜单负责人按需迁移 |
| `PushButton` / `PrimaryPushButton` | 普通 / 悬停 / 按下 / 禁用 | `TEXT_PRIMARY` / `BG_SURFACE` / `ACCENT` / `BG_DISABLED` | `button.qss`（浅色）含 28 处 hex/rgba | `qfluentwidgets/_rc/qss/light/button.qss` | 已提供 `render_legacy_compat_qss()` 兼容桥接 |
| `LineEdit` / `SpinBox` / `ComboBox` | 普通 / 焦点 / 错误 / 禁用 | `BORDER_DEFAULT` / `FOCUS_RING` / `ERROR` / `ERROR_BG` | `line_edit.qss`(13) / `spin_box.qss`(13) / `combo_box.qss`(12) | `qfluentwidgets/_rc/qss/light/*.qss` | 已提供 `build_input_form_qss()` 适配器 |
| `FluentDataGrid` | 表头 / 交替行 / 选中 / 状态列 | `gridHeaderHeight` / `tableRowHeight` / `BG_SELECTED` | 0 处 hex 硬编码 | `qfluentwidgets/components/widgets/data_grid.py` | 已订阅 `designTokens`，本轮经适配器验证 |
| `FluentForm` | 标签 / 帮助 / 报错 / 聚焦 | `formFieldSpacing` / `formLabelFontSize` / `ERROR` / `ERROR_BG` | 0 处 hex 硬编码 | `qfluentwidgets/components/widgets/fluent_form.py` | 已订阅 `designTokens`，建议后续完善错误字段读屏关联 |
| `AdaptiveLayout` | 断点边距 / 折叠栏 | `adaptiveGutter` / `adaptiveCompactMargin` / `adaptivePanelCollapsedWidth` | 0 处硬编码色值 | `qfluentwidgets/components/layout/adaptive_layout.py` | 解耦，保持原 API |
| `LiberGalleryWindow` | 顶栏 / 侧栏 / 标签页 | `BG_BASE` / `BG_ALT` / `BG_SURFACE` / `BORDER_SUBTLE` / `ACCENT` | `ACCENT_PRESETS` 5 组预设 hex | `examples/liber_gallery/gallery_window.py` | 顶栏新增主题设计器入口 |

当前令牌规模：29 个语义色、99 个尺寸令牌、7 个动效令牌、4 种材质模式（`SOLID` / `MICA` / `ACRYLIC` / `HIGH_CONTRAST`）。

## 3. 批处理刷新与 M11 缓存失效契约

```python
from qfluentwidgets.common.design_tokens import (
    DensityMode, MaterialMode, SemanticColor,
    batchTokenUpdates, designTokens, setDensity, setMaterialMode, setSemanticColorOverride,
)

def on_cache_invalidated(reasons: frozenset, scope):
    # 进入回调前 designTokens.version() 已完成递增
    print(designTokens.version(), reasons, scope)

designTokens.registerCacheInvalidator(on_cache_invalidated)

with batchTokenUpdates():
    setDensity(DensityMode.COMPACT)
    setMaterialMode(MaterialMode.HIGH_CONTRAST)
    setSemanticColorOverride(SemanticColor.FOCUS_RING, light="#005A9E", dark="#76C9FF")
# 退出批处理时：version() 仅 +1，回调与订阅者各触发 1 次
```

`designTokens.version() -> int` 规则：
- 新建管理器初始为 `0`；
- 非批量有效变更（全局、局部子树、主题或主题色切换）每次 `+1`；
- 批量更新包含至少一次有效变更时，在退出最外层 `batchUpdate()` 时**仅 `+1` 一次**；无变更空批量 `+0`；
- 递增发生在 `_emitCacheInvalidation()` 调用回调**之前**；
- `reset()` 保持版本号单调递增，不归零。

> **上游隐患记录（未直接改动 `config.py`）**：`qfluentwidgets/common/config.py:372` 在 `qconfig.load(path, cfg)` 替换 `qconfig._cfg` 后只转发了 `themeChanged`，未转发 `themeColorChanged`。`design_tokens.py` 已在内部通过弱引用连接 `qconfig._cfg.themeColorChanged` 做防御性兜底，建议在 `config.py` 集成时补一行 `self._cfg.themeColorChanged.connect(self.themeColorChanged)`。

## 4. Theme Designer 使用与草稿格式

### 打开方式

1. 从 **Liber Gallery** 顶栏点击「主题设计器」按钮；
2. 或直接运行组合示例：

```powershell
./.venv/Scripts/python.exe -B examples/layout/theme_designer_demo.py
```

3. 或在代码中嵌入 `ThemeDesignerWidget` / `ThemeDesignerDialog`：

```python
from qfluentwidgets.components.theme_designer import ThemeDesignerDialog

dlg = ThemeDesignerDialog(parent, saveConfigOnApply=False)
dlg.exec()
```

### 界面结构与交互特性（双区重构）

- **标题与顶栏**：标题统一为「主题设计器」，顶栏提供 `撤销`、`重做`、`导入主题…`、`导出草稿…`（窄屏与中等宽度自动折入「更多」菜单）。
- **左侧设置区（常用 / 颜色 / 字体 / 尺寸 / 动效）**：
  - 首页「常用」直达外观模式、主题色（5 个命名色块 + `＋` 自定义取色）、界面密度（含三行示意）、字体、窗口材质（行内展开，支持 Windows 原生 DWM 云母 Mica / 亚克力 Acrylic 实时预览、应用到宿主窗口、取消恢复与平台降级如实说明）、减少动效；
  - 颜色、尺寸、动效页采用中文条目**原位展开行内编辑**（数值输入采用 Fluent `SpinBox`，滚动条与下拉/菜单均采用 Fluent `ScrollArea` / `SmoothScrollDelegate` / `ComboBox` / `DropDownPushButton` + `RoundMenu`），展开下一行自动收起上一行；数值修改局部刷新行文本与预览，不重建列表、不跳滚动、不丢焦点；
  - 跨分类搜索支持中文名、别名、用途、英文键名与完整路径，忽略英文大小写，精确命中优先；无结果提示「没有找到相关设置」与「清空搜索」；支持筛选「仅已改」。
- **右侧实时预览区**：
  - 默认展示「**预览示例 · 项目管理**（仅演示）」模拟界面：**这不是真实的项目管理功能**，而是内置的业务风格示例页，表格与方案数据全部为假数据，仅用于直观预览主题色、字体、密度、状态色与动效。示例中的 `＋ 新建`、`筛选`、`导出`、`取消`、`保存修改` 等按钮仅演示交互反馈，**不会读写任何项目或文件，也不会提交设计器草稿**；下方可切换示例状态（`正常 / 悬停 / 聚焦 / 禁用 / 错误`）；
  - 动效页绑定当前选中动作（`PRESS` / `HOVER` / `INDICATOR` / `MENU` / `PAGE` / `DRAWER` / `SKELETON`），播放真实读取选中键时长；分段滑块覆盖 `0–5000 ms`（`0–500 ms` 细调，骨架屏默认 `1200 ms` 可达）；开启减少动效时实际时长 `0 ms` 并提示「已暂停」及「关闭减少动效」按钮；手动设为 `0 ms` 提示「已设为立即完成」；
  - 提供「跟随草稿 / 仅看浅色 / 仅看深色」独立预览切换（不影响草稿、不计历史）与「查看原效果 / 返回修改后」对比切换（继续编辑自动退出对比）；
  - 「检查详情」只读展示 WCAG 对比度配对（可点击「调整」跳转对应颜色项）、DPR/DPI、字体度量、材质请求与实际结果及键名；收起时入口仍显示提醒数量；
  - 宿主传入 `customPreview` 时可切换「内置示例 / 应用示例」。
- **底部栏与保存范围区分**：
  - 左侧显示「暂无修改」或可展开的「查看 N 项修改」清单（展示设置/打开时/修改后/保存范围，支持逐项定位、撤回与放弃全部修改）；存在输入错误时显示「定位错误」并阻止应用与导出；
  - 明确区分三种结果：`应用主题`（仅当前运行提交）、`保存基础设置到配置`（**仅写入外观模式、主题色、字体栈**；混合修改提示「其余设置请导出草稿」，仅改非基础项时禁用选项并提示「要保留这些设置，请导出草稿」）、`导出草稿…`（生成可导入 JSON，不自动加载）；
  - 若运行时提交成功但配置文件写入失败，明确提示「已应用，配置未保存」并提供「重试保存」。
- **主题色与单独配色隔离**：
  - 切换主题色时若浅色或深色 `colors.ACCENT` 已单独指定，保留单独配色并提示「跟随主题色」；点击仅清除当前模式槽位，另一模式保持不变，且一次撤销可恢复。
- **导入合并/替换与外部冲突**：
  - 导入草稿先校验并展示中文差异预览，默认「合并到当前草稿」（仅更新文件中出现字段与槽位），「替换全部草稿」作为独立选项并列出将被移除的自定义项；拒绝未知未来版本与损坏 JSON；
  - 非模态打开期间若外部窗口修改主题，提交前执行三方比对：自动保留外部独立修改，同项冲突弹出确认对话框；取消仅释放本地预览，不覆盖外部修改。
- **三档响应式布局**：
  - `≥ 1080 px`：左约 360 px（可拖动分隔条 320–440 px）+ 右余宽，独立滚动；
  - `860–1079 px`：左约 312 px，文件操作折入「更多」；
  - `< 860 px`：单页「设置 / 预览」切换，默认设置页并附带小型反馈条，「查看效果」进入预览，返回恢复编辑焦点与滚动位置。
- **键盘快捷键**：
  - `Ctrl+F` 聚焦搜索；`Ctrl+Z` / `Ctrl+Y` 撤销/重做草稿（输入框有文本撤销历史时优先文本撤销）；`Esc` 按「关闭弹层/清单/详情 → 清空搜索 → 关闭确认」顺序执行；输入框回车不误触全局提交。

### 原生窗口暗色标题栏同步（Windows）

普通 `QWidget` / `QDialog` 的系统原生标题栏（非无边框窗口）会随 `qfluentwidgets` 主题自动切换深浅色，无需业务代码干预：

- `setTheme()` / `qconfig.themeChanged` 触发时调用 `syncNativeWindowFrames()`，对已存在且有原生边框的顶层窗口设置 `DWMWA_USE_IMMERSIVE_DARK_MODE`（Windows 11/10 2004+ 用属性 20，旧版回退属性 19）；
- 首次创建 Fluent 控件时自动安装应用级事件过滤器，新窗口首次显示/句柄变化（`Show` / `WinIdChange`）时按当前主题同步；
- 跳过无边框、`Popup`、`Tool`、`ToolTip` 等窗口；非 Windows 或 `offscreen/minimal` 平台安全空操作。

可手动调用公共 API（已从 `qfluentwidgets` 顶层导出）：

```python
from qfluentwidgets import (
    applyNativeWindowFrameTheme,  # (widget_or_hwnd, isDark=None) -> bool
    syncNativeWindowFrames,       # (app=None, *, isDark=None) -> int
    installNativeWindowFrameSync, # (app=None) -> bool
)

applyNativeWindowFrameTheme(my_window, True)  # 显式强制暗色标题栏
syncNativeWindowFrames(isDark=True)           # 同步全部原生边框顶层窗口
```

### 草稿 JSON 示例（`schemaVersion: 1`）

```json
{
  "schemaVersion": 1,
  "name": "高对比紧凑方案",
  "baseTheme": "dark",
  "accentColor": "#0078D4",
  "density": "compact",
  "reducedMotion": true,
  "materialMode": "high_contrast",
  "fontFamilies": ["Segoe UI", "Microsoft YaHei"],
  "colors": {
    "FOCUS_RING": {"light": "#005A9E", "dark": "#76C9FF"}
  },
  "metrics": {"controlHeight": 30, "spacing": 6},
  "motionMs": {"PAGE": 180}
}
```

## 5. 给并行模块的集成落点建议

以下文件本轮未直接修改，可通过现有令牌或 `theme_qss_adapter.py` 无痛接入：

1. `qfluentwidgets/common/config.py:372`：补充 `self._cfg.themeColorChanged.connect(self.themeColorChanged)`。
2. `qfluentwidgets/components/widgets/menu.py`：将 3 处 `QColor` 字面量（138、173、364 行）替换为 `BORDER_SUBTLE` / `TEXT_PRIMARY` / `BG_MASK`。
3. `qfluentwidgets/components/widgets/command_bar.py`：在 `m13` 样式统一时可复用 `build_command_bar_qss()` 中的焦点环/选中态区分规则（`FOCUS_RING` vs `BG_SELECTED`）。
4. `qfluentwidgets/components/widgets/data_grid.py`：表头/行高/焦点左边框规则已由 `build_data_grid_qss()` 验证；后续可在高对比度模式下加粗选中边框。
5. `qfluentwidgets/common/style_sheet.py`：可在后续版本将 `renderQss()` 与 `render_legacy_compat_qss()` 对齐，统一读取 `SemanticColor.ACCENT` 派生色阶。
6. `qfluentwidgets/components/widgets/fluent_form.py`：建议字段校验失败时同步设置 `widget.setAccessibleDescription(error_message)`，修复后清空，与 `StateSpecimenPanel` 保持一致。

## 6. 自动化测试与验证命令

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:PYTHONPATH = (Get-Location).Path
./.venv/Scripts/python.exe -B -m unittest tests/test_m13_theme.py -v
./.venv/Scripts/python.exe -B -m unittest tests/test_m2_design_tokens.py -v
./.venv/Scripts/python.exe -B -m unittest tests/test_m6_command_system.py -v
```

`tests/test_m13_theme.py` 覆盖 13 组专项验证：

1. `version()` 单调计数、批处理 `+1`、空批量 `+0`、回调前递增与 M11 缓存失效钩子（含 `qconfig.load` 后主题色信号兜底）；
2. 草稿 JSON 往返、原子写入、未知字段告警、未来版本拒绝、损坏/缺失文件容错及脚本/QSS 注入拦截；
3. `DraftHistory` 连续滑动合并、撤销/重做与结构化差异；
4. Theme Designer 隔离预览、取消零副作用、窄屏 `<860px` 单页「设置 / 预览」切换及焦点与滚动位置恢复、原子应用、重复应用与单项重置；
5. WCAG 2.1 对比度、高对比度模式浅/深全核心对通过、材质能力探测与离屏降级；
6. 旧 `--ThemeColor*` / `--FontFamilies` QSS 兼容渲染与作用域 `ThemeQssAdapter` 刷新/解绑；
7. `StateSpecimenPanel` 错误清除与读屏描述联动、禁用阻断、减少动效直达终态且回调仅触发 1 次、无障碍命名检查及 `2 主题 × 3 密度 × 4 逻辑 DPR (100%/125%/150%/200%) = 24` 组合离屏渲染校验；
8. Gallery 顶栏入口复用与对称关闭、组合示例冒烟、无 NumPy/PIL/SciPy/Vispy 精简环境子进程导入；
9. 统一中文目录 100% 覆盖检查（29 颜色、99 尺寸、7 动效、4 材质、3 密度）、精确优先搜索排序、空结果与清空恢复、编辑不重建列表/不丢滚动位置；
10. 全部 7 类动效上下文绑定与中文文案、分段滑块 0–5000 ms（含骨架屏 1200 ms）往返精度、按下反馈 140 ms 与页面切换 250 ms 隔离播放、连续重播无回调累积、减少动效 0 ms 暂停与一键恢复、手动 0 ms「已设为立即完成」；
11. 主题色与单独配色隔离、仅清除浅色槽位深色保持不变、单步撤销恢复、查看原效果/切换预览明暗不增历史、字体局部预览不污染全局、恢复原值与使用默认值语义区分；
12. 无效颜色保留输入与阻止应用/导出/定位错误、基础配置保存选项动态禁用与文案提示、合并/替换与外部修改三方冲突检测、取消保留外部更新、配置写入失败提示「已应用，配置未保存」与重试入口；
13. 基础配置保存后新进程 `qconfig.load` 验证加载、`2 主题 × 3 密度 × 4 材质 = 24` 组合预览矩阵、三档响应式断点及 `Ctrl+F`/`Esc` 快捷键。

## 7. 未验实机边界

本轮所有自动化测试均在 `QT_QPA_PLATFORM=offscreen` 下执行，以下项目仍需真实 Windows 桌面环境人工复核：

- Windows 10 / 11 原生 **Mica / Acrylic** 材质在激活/失焦、主题切换及高对比度系统设置下的视觉表现；
- 跨显示器真实 **100% / 125% / 150% / 200% DPI** 动态拖动与字体清晰度（离屏测试仅覆盖逻辑 `QImage.setDevicePixelRatio` 渲染）；
- 真实读屏器（**Narrator / NVDA**）对 `StateSpecimenPanel`、错误提示关联及 Theme Designer 面板的播报结果；
- 中文输入法（IME）在令牌搜索、颜色输入、表单字段与字体栈输入中的候选框定位；
- 真实窗口下窄屏切换、鼠标拖拽滑块及 `QColorDialog` 原生取色交互手感；
- 本轮已补充 Windows 原生平台离屏外截图核查（浅/深、`760×680` / `960×700` / `1180×740` / `1440×900` 及颜色/字体/动效/检查详情/修改清单视图），但跨屏实时 DPI 拖拽、Narrator/NVDA 播报与 IME 候选框仍待人工实机验收。
- **已知限制**：完整主题（动效/密度/材质/细项）的启动自动恢复仍需宿主接入草稿加载流程，当前「保存基础设置到配置」仅覆盖外观模式、主题色与字体栈。
