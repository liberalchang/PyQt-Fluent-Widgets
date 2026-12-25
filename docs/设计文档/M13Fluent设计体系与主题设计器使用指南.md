# M13 Fluent 设计体系 2.0 与主题设计器使用指南

本文说明 M13 批落地的全部 A–D 交付能力：设计令牌审计与批处理刷新、版本计数（供 M11 缓存失效）、可撤销与隔离预览的 **Theme Designer（主题设计器）**、草稿 JSON 导入/导出/校验/回滚、无障碍与 WCAG 对比度检查、材质降级（Mica/Acrylic/高对比度）以及解耦的 QSS 适配层。

> 所有新增模块均采用**显式子模块导入**，未修改全局 `qfluentwidgets/__init__.py`，也未修改其他并行组负责的 `data_grid.py`、`command_bar.py`、`menu.py`、`adaptive_layout.py`、`style_sheet.py` 与 `icon.py`。

## 1. 模块清单与导入路径

| 模块 | 职责 |
|---|---|
| `qfluentwidgets.common.design_tokens` | 扩展 `MaterialMode`、`batchTokenUpdates()`、`designTokens.version()`、M11 缓存失效钩子 `registerCacheInvalidator()`、全局/局部 `snapshot` / `restore`、来源查询（`colorSource` / `metricSource` / `motionSource`）与高对比度默认调色板；完整保留 M2 既有 API |
| `qfluentwidgets.common.theme_draft` | 声明式草稿模型 `ThemeDraft`（`schemaVersion=1`）、严格校验（禁止脚本/任意 QSS 注入与未来版本覆盖）、结构化差异 `diff_drafts()`、原子 JSON 读写、`DraftHistory`（滑动合并撤销/重做）及原子批提交 |
| `qfluentwidgets.common.theme_a11y` | WCAG 2.1 相对亮度与对比度（含透明合成）、核心语义对审计 `audit_theme_contrast()`、诚实的平台材质探测与降级 `detect_material_support()` / `resolve_effective_material()`、DPI 与字体度量快照 `dpi_scale_snapshot()`、交互控件无障碍扫描 `audit_widget_accessibility()` 及 M13.1 审计表 |
| `qfluentwidgets.common.theme_qss_adapter` | 解耦 QSS 适配层（页面层次 / 导航 / 命令栏 / 输入与报错 / 数据网格 / 状态反馈）、旧 `--ThemeColor*` 与 `--FontFamilies` QSS 兼容渲染 `render_legacy_compat_qss()` 以及自动订阅/销毁的 `ThemeQssAdapter` |
| `qfluentwidgets.components.theme_designer.specimens` | `StateSpecimenPanel` 标准状态样例（普通/悬停/按下/焦点/选中/禁用/错误、数值右对齐网格、减少动效单次回调探针、材质与对比度摘要） |
| `qfluentwidgets.components.theme_designer.designer_window` | `ThemeDesignerWidget` / `ThemeDesignerDialog` 独立设计面板（隔离预览、五类令牌编辑、窄窗折叠抽屉、差异预览导入、取消零副作用回滚、批量校验提交） |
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
D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B examples/layout/theme_designer_demo.py
```

3. 或在代码中嵌入 `ThemeDesignerWidget` / `ThemeDesignerDialog`：

```python
from qfluentwidgets.components.theme_designer import ThemeDesignerDialog

dlg = ThemeDesignerDialog(parent, saveConfigOnApply=False)
dlg.exec()
```

### 交互特性

- **隔离预览**：编辑期间所有修改仅写入 `previewContainer` 的局部子树覆盖，不会污染主应用全局状态；
- **两行紧凑顶栏与窄窗抽屉**：窗口宽度 `< 860px` 时左侧分类面板收起，可通过「☰ 分类」按钮按需展开，不挤压预览区；
- **滑动合并撤销/重做**：拖动尺寸或动效滑块时按令牌键合并为单条历史记录，释放后断点生效；
- **差异预览导入与安全校验**：仅接受纯声明式 JSON，检测并提示未知字段，拒绝未来 `schemaVersion`、越界数值及包含 `<script` / `@import` / `url(` / `;` / `{` / `}` 的非法字符串；
- **取消零副作用与原子应用**：取消/关闭完整恢复进入前快照（保留调用方原有覆盖）；应用先校验全量变更集，通过后在单次 `batchTokenUpdates()` 内提交；持久化默认关闭，需显式勾选「同时保存到配置」或导出 JSON。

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
D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m13_theme.py -v
D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m2_design_tokens.py -v
D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m6_command_system.py -v
```

`tests/test_m13_theme.py` 覆盖 8 组专项验证：

1. `version()` 单调计数、批处理 `+1`、空批量 `+0`、回调前递增与 M11 缓存失效钩子（含 `qconfig.load` 后主题色信号兜底）；
2. 草稿 JSON 往返、原子写入、未知字段告警、未来版本拒绝、损坏/缺失文件容错及脚本/QSS 注入拦截；
3. `DraftHistory` 连续滑动合并、撤销/重做与结构化差异；
4. Theme Designer 隔离预览、取消零副作用回滚（保留调用方原有覆盖）、窄窗 `<860px` 抽屉折叠、原子应用与重复应用、单项重置；
5. WCAG 2.1 对比度、高对比度模式浅/深全核心对通过、材质能力探测与离屏降级；
6. 旧 `--ThemeColor*` / `--FontFamilies` QSS 兼容渲染与作用域 `ThemeQssAdapter` 刷新/解绑；
7. `StateSpecimenPanel` 错误清除与读屏描述联动、禁用阻断、减少动效直达终态且回调仅触发 1 次、无障碍命名检查及 `2 主题 × 3 密度 × 4 逻辑 DPR (100%/125%/150%/200%) = 24` 组合离屏渲染校验；
8. Gallery 顶栏入口复用与对称关闭、组合示例冒烟、无 NumPy/PIL/SciPy/Vispy 精简环境子进程导入。

## 7. 未验实机边界

本轮所有自动化测试均在 `QT_QPA_PLATFORM=offscreen` 下执行，以下项目仍需真实 Windows 桌面环境人工复核：

- Windows 10 / 11 原生 **Mica / Acrylic** 材质在激活/失焦、主题切换及高对比度系统设置下的视觉表现；
- 跨显示器真实 **100% / 125% / 150% / 200% DPI** 动态拖动与字体清晰度（离屏测试仅覆盖逻辑 `QImage.setDevicePixelRatio` 渲染）；
- 真实读屏器（**Narrator / NVDA**）对 `StateSpecimenPanel`、错误提示关联及 Theme Designer 面板的播报结果；
- 中文输入法（IME）在令牌搜索、颜色输入、表单字段与字体栈输入中的候选框定位；
- 真实窗口下窄屏切换抽屉、鼠标拖拽滑块及 `QColorDialog` 原生取色交互手感。
