# M13 Fluent 设计体系 2.0 与主题设计器使用指南

本文说明 M13 的设计令牌审计与批处理刷新、版本计数（供 M11 缓存失效）、可撤销与隔离预览的 **Theme Designer（主题设计器）**、草稿 JSON 导入/导出/校验/回滚、无障碍与 WCAG 对比度检查、材质降级（Mica/Acrylic/高对比度）以及解耦的 QSS 适配层。

> **交付状态说明（已按 P1-1 / P1-5 审计校正）**：核心 A–C 能力与 Theme Designer 重构已完成并回归通过；D 批中的 Python 侧硬编码（`menu.py`、`_menu/delegates.py`、`command_bar.py`）、`config.py` 的 `themeColorChanged` 转发、`FluentForm` 错误读屏描述与 `FluentDataGrid` 高对比度边框/指示色已在本轮落地；`qfluentwidgets/_rc/qss/` 下 62 个文件共 **663 处**色值字面量（16 hex + 433 rgba + 214 rgb）为保持 QRC 一致性采用**显式豁免清单 + 回归检查 + 适配层覆盖**，未声称全部迁移。真机验证现状详见 [M13原生验证记录.md](M13原生验证记录.md)。

> 所有新增 M13 模块均采用**显式子模块导入**，未修改全局 `qfluentwidgets/__init__.py`、`adaptive_layout.py`、`style_sheet.py` 与 `icon.py`。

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

基于当前仓库源码静态盘点（`qfluentwidgets/_rc/qss/light/*.qss` 与 `dark/*.qss` 共 62 个含色值文件，合计 **663 处**字面量：16 `hex` + 433 `rgba` + 214 `rgb`；其中 `hex`+`rgba` 为 449 处）：

| 控件 | 状态覆盖 | 对应令牌 | 当前硬编码基线 | 文件 | 当前状态 |
|---|---|---|---|---|---|
| `TopNavigationBar` / `PageTab` | 普通 / 悬停 / 选中 / 焦点 | `BG_HOVER` / `BG_SELECTED` / `FOCUS_RING` / `navItemHeight` | `lightSelectedColor` / `darkSelectedColor` 初始为空 `QColor()` | `qfluentwidgets/components/navigation/top_navigation_bar.py` | 已接入令牌，支持 `FOCUS_RING` 与局部覆盖 |
| `CommandBar` / `CommandButton` | 普通 / 按下 / 禁用 / 溢出 | `commandBarHeight` / `commandSpacing` / `BG_HOVER` / `BG_PRESSED` | 0 处颜色字面量（禁用阴影已改用 `QColor(Qt.transparent)`） | `qfluentwidgets/components/widgets/command_bar.py` | 已订阅 `designTokens`，无硬编码颜色 |
| `RoundMenu` / `CheckableMenu` | 边框 / 文字 / 阴影 / 单选点 | `BORDER_SUBTLE` / `TEXT_PRIMARY` / `TEXT_SECONDARY` / `BG_MASK` | Python 侧已迁移（0 处 `QColor` 字面量）；`menu.qss`(浅8/深7) 见豁免清单 | `qfluentwidgets/components/widgets/menu.py`、`qfluentwidgets/components/widgets/_menu/delegates.py` | Python 侧已迁移；QSS 底色/边框列入显式豁免 |
| `PushButton` / `PrimaryPushButton` | 普通 / 悬停 / 按下 / 禁用 | `TEXT_PRIMARY` / `BG_SURFACE` / `ACCENT` / `BG_DISABLED` | `button.qss` 浅/深各 43 处色值字面量（3 hex + 25 rgba + 15 rgb） | `qfluentwidgets/_rc/qss/light/button.qss` | 已提供 `render_legacy_compat_qss()` 兼容桥接，QSS 列入显式豁免 |
| `LineEdit` / `SpinBox` / `ComboBox` | 普通 / 焦点 / 错误 / 禁用 | `BORDER_DEFAULT` / `FOCUS_RING` / `ERROR` / `ERROR_BG` | `line_edit.qss`(13) / `spin_box.qss`(13) / `combo_box.qss`(12) | `qfluentwidgets/_rc/qss/light/*.qss` | 已提供 `build_input_form_qss()` 适配器，QSS 列入显式豁免 |
| `FluentDataGrid` | 表头 / 交替行 / 选中 / 状态列 / 高对比度 | `gridHeaderHeight` / `tableRowHeight` / `BG_SELECTED` / `FOCUS_RING` | 0 处 hex 硬编码 | `qfluentwidgets/components/widgets/data_grid.py` | 已订阅 `designTokens`，高对比度下加粗表头边框并采用 `FOCUS_RING` 指示 |
| `FluentForm` | 标签 / 帮助 / 报错 / 聚焦 | `formFieldSpacing` / `formLabelFontSize` / `ERROR` / `ERROR_BG` | 0 处 hex 硬编码 | `qfluentwidgets/components/widgets/fluent_form.py` | 已订阅 `designTokens`，错误态已联结控件 `accessibleDescription` |
| `AdaptiveLayout` | 断点边距 / 折叠栏 | `adaptiveGutter` / `adaptiveCompactMargin` / `adaptivePanelCollapsedWidth` | 0 处硬编码色值 | `qfluentwidgets/components/layout/adaptive_layout.py` | 解耦，保持原 API |
| `LiberGalleryWindow` | 顶栏 / 侧栏 / 标签页 | `BG_BASE` / `BG_ALT` / `BG_SURFACE` / `BORDER_SUBTLE` / `ACCENT` | `ACCENT_PRESETS` 5 组预设 hex | `examples/liber_gallery/gallery_window.py` | 顶栏新增主题设计器入口 |

### QSS 硬编码显式豁免清单与回归门禁

由于 `qfluentwidgets/common/style_sheet.py` 的 `renderQss()` 当前仅替换 `--ThemeColor*` 与 `--FontFamilies`，且 `tests/test_m11_perf.py::test_compiled_qss_drift_report_is_clean` 强制校验 84 个 `.qss` 文件与 `resource.py` 完全一致，本轮**未直接改写 `_rc/qss/*.qss`**，而是建立机读豁免基线 [tests/m13_qss_color_exemptions.json](../../tests/m13_qss_color_exemptions.json) 并在 `tests/test_m13_theme.py` 增加回归门禁：

- `adapter_covered`：24 个文件（294 处字面量），核心语义已由 `theme_qss_adapter.py` 提供作用域适配覆盖；
- `partial_python_migrated`：4 个文件（25 处字面量，`menu.qss` / `menu_bar.qss` 浅深），Python 侧菜单绘制已迁移至 `SemanticColor`；
- `exempt_legacy_qss`：34 个文件（344 处字面量，如颜色选择器、时间选择器、滑块等），暂保留为静态中性/渐变字面量；
- **门禁规则**：任何新增未登记的含色值 `.qss` 文件，或任何既有文件的 `hex`/`rgba`/`rgb` 数量超过基线，测试直接失败。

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

> **`config.py` `themeColorChanged` 转发状态（已落地）**：`qfluentwidgets/common/config.py` 在 `QConfig.load(path, cfg)` 替换 `_cfg` 时已断开旧配置对象连接并同时转发 `themeChanged` 与 `themeColorChanged`（记录 `_forwardedThemeColorCfg`）；`design_tokens.py` 保留的弱引用连接仅作为直接修改 `qconfig._cfg` 时的兜底，避免重复通知与回归。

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

## 5. 集成落点状态

以下集成项的状态如下：

1. `qfluentwidgets/common/config.py`：**已完成**。`qconfig.load()` 替换 `_cfg` 后断开旧连接并转发 `themeChanged` 与 `themeColorChanged`，`design_tokens.py` 兜底仅在绕过 `load()` 直接替换 `_cfg` 时启用，无重复通知。
2. `qfluentwidgets/components/widgets/menu.py` 与 `_menu/delegates.py`：**Python 侧已完成**。阴影默认色由 `SemanticColor.BG_MASK` 按比例派生，分隔线/快捷键/单选点分别改用 `BORDER_SUBTLE`、`TEXT_SECONDARY`、`TEXT_PRIMARY`；`menu.qss` 底色与边框列入豁免清单。
3. `qfluentwidgets/components/widgets/command_bar.py`：**已完成**。禁用阴影由 `QColor(0, 0, 0, 0)` 改为 `QColor(Qt.transparent)`，焦点环/选中态区分规则仍可按需复用 `build_command_bar_qss()`。
4. `qfluentwidgets/components/widgets/data_grid.py`：**已完成**。高对比度模式（`MaterialMode.HIGH_CONTRAST`）下加粗表头底边框至 `2px` 并将选中指示条/调色板高亮切换为 `FOCUS_RING` / `BG_SELECTED`。
5. `qfluentwidgets/common/style_sheet.py`：**待后续版本评估**。可将 `renderQss()` 与 `render_legacy_compat_qss()` 对齐，或在引入语义令牌 QRC 编译流水线后逐步消化豁免清单中的 663 处字面量。
6. `qfluentwidgets/components/widgets/fluent_form.py`：**已完成**。校验失败时同步设置控件 `accessibleDescription`，修复/清除后恢复原始描述，并与 Qt `QAccessible` UIA 桥接验证。

## 6. 24 组合状态矩阵归档与自动化测试

### 24 组合截图与状态归档

归档目录：[docs/设计文档/assets/m13_state_matrix/](assets/m13_state_matrix/)，包含 `2 主题 (light/dark) × 3 密度 (compact/standard/comfortable) × 4 逻辑 DPR (100%/125%/150%/200%) = 24` 张 PNG 截图（共约 `2.29 MiB`，宽 `720 px` 等比缩放以控制仓库体积）及机读元数据 `manifest.json`（含尺寸、SHA-256、行高/导航高/命令栏高、WCAG 对比度通过状态与无障碍警告数）。

复现生成命令（推荐使用原生 Windows 平台以获取真实中文字体，且配合 `WA_DontShowOnScreen` 不干扰桌面）：

```powershell
# 原生字体渲染（推荐）
Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
$env:PYTHONPATH = (Get-Location).Path
& "D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe" -B scripts/generate_m13_state_matrix.py --platform windows

# 或在无桌面 CI 中使用 offscreen（注意缺少系统字体时中文将显示为方框）
$env:QT_QPA_PLATFORM = 'offscreen'
./.venv/Scripts/python.exe -B scripts/generate_m13_state_matrix.py --platform offscreen
```

> **边界提示**：归档通过 `QImage.setDevicePixelRatio()` 验证逻辑缩放渲染（`manifest.json` 中 `isLogicalDprOnly: true`），卡片文字中的 `DPR=1.5` 读取的是当前宿主机主屏硬件 DPR，**不能替代物理多显示器 100%/125%/150%/200% 跨屏拖拽验证**。

### 自动化测试与验证命令

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:PYTHONPATH = (Get-Location).Path
./.venv/Scripts/python.exe -B -m unittest tests/test_m13_theme.py -v
./.venv/Scripts/python.exe -B -m unittest tests/test_m2_design_tokens.py -v
./.venv/Scripts/python.exe -B -m unittest tests/test_m6_command_system.py -v
```

`tests/test_m13_theme.py` 在原有专项验证基础上新增：
- `config.py` `qconfig.load()` 的 `themeColorChanged` 转发、防重复连接与绕过 `load()` 的兜底安全验证；
- `RoundMenu` / `_menu/delegates.py` / `CommandBar` 语义令牌迁移验证；
- `FluentForm` 错误态 `accessibleDescription` 联结与清除恢复（含保留原始描述）；
- `FluentDataGrid` 高对比度模式边框加粗与 `FOCUS_RING` 指示色验证；
- QSS 色值字面量豁免清单回归门禁（`tests/m13_qss_color_exemptions.json`）；
- 24 组合状态矩阵归档完整性与 SHA-256 校验。

## 7. 原生验证现状与未验实机边界

本轮已在真实 Windows 11 Build `26300`（Qt `windows` 后端）运行可复现探针 [verify_m13_native.py](../../scripts/verify_m13_native.py)，完整数据与人工验收清单见 [M13原生验证记录.md](M13原生验证记录.md)：

- **已通过（API/回读/桥接）**：DWM 标题栏暗色同步（属性 20 回读 `1`/`0`）、DWM Mica/Acrylic/高对比度/实色切换与恢复（属性 38 回读）、应用内高对比度 10/10 对比度检查、`FluentForm` 错误态 `QAccessible` 名称/描述暴露与清除、设计器三档断点与减少动效隔离；
- **未验证 / 阻塞（需交互式人工桌面）**：
  - Mica / Acrylic 真实毛玻璃/壁纸采样、激活/失焦与主题切换视觉效果；
  - Windows 系统级高对比度设置切换联动；
  - 跨显示器真实 **100% / 125% / 150% / 200% DPI** 动态拖拽与字体清晰度（当前环境无交互桌面且缺少 125%/200% 硬件屏）；
  - 真实读屏器（**Narrator / NVDA**）语音播报；
  - 中文输入法（IME）候选框定位；
  - 真实鼠标拖拽滑块、窄屏抽屉交互及 `QColorDialog` 原生取色手感。
- **已知限制**：完整主题（动效/密度/材质/细项）的启动自动恢复仍需宿主接入草稿加载流程，当前「保存基础设置到配置」仅覆盖外观模式、主题色与字体栈。
