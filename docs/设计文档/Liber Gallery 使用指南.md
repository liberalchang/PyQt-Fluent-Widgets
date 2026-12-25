# Liber Gallery 使用指南

本文说明重构后的 **Liber 统一桌面 Gallery**（`examples/liber_gallery`）的界面导航、筛选交互、键盘操作、兼容 API、M14–M16 扩展入口、文档站同步及打包验证流程。

> 桌面导航采用 **13 个功能类别 + 控件级入口**，默认兼容全部 **53 个原始演示**（17 个官方、5 个增强、31 个二开）及各拆分控件入口（当前共 **179 个**控件级入口，具体总数由 `examples/liber_gallery/gallery_navigation.py` 的 `ITEMS` 动态计算）。在线文档站（`docs/site/`）仍保留原有 11 个分组、旧路由与截图路径，不受桌面重分类影响。
>
> **预编译下载（Windows x64，`v1.11.3.post2`）**：
> - 安装包直链：[PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post2_x64.exe](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post2/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post2_x64.exe)
> - GitHub Release 页面：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post2
> - 全部 Releases：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases

## 1. 快速启动

从仓库根目录启动（Windows PowerShell；已激活 `.venv` 时可直接用 `python`）：

```powershell
.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py
# 或模块化启动
.\.venv\Scripts\python.exe -B -m examples.liber_gallery
# 旧入口默认转发到统一 Gallery
.\.venv\Scripts\python.exe -B examples\gallery\demo.py
# 保留原版上游 Gallery（仅通过 --legacy 进入）
.\.venv\Scripts\python.exe -B examples\gallery\demo.py --legacy
```

## 2. 界面结构与筛选导航

| 区域 | 功能说明 |
|---|---|
| 顶部参数栏 | 保留浅/深主题、强调色、三档密度（Compact / Standard / Comfortable）与减少动效开关。切换参数时保留当前类别、选中控件、代码标签及预览交互状态。 |
| 左侧固定区 | 常驻搜索框（支持中英文、类名、中文别名、关键词与模块路径，精确类名优先排序），下方提供“全部来源 / 官方 / 增强 / 二开”下拉框与“重置”按钮。 |
| 左上功能类别 | 首项为“全部类别”，其余为 13 个按用途划分的功能类别。两列等宽单选网格（窄窗自动切为单列或折叠为下拉），显示符合当前来源与搜索条件的可用数量。不再将“官方控件”单独作为一级类别。 |
| 左下同类控件列表 | 分隔线显示“当前类别 · 结果数”。每行以控件显示名为主、来源文字标签靠右对齐，组合页标注“组合页”。支持从同一演示页拆出的独立控件入口，直接呈现目标控件与匹配代码。 |
| 右侧详情区 | 顶部显示“功能类别 / 当前控件名”、来源标签、可选依赖提示与“复制代码”按钮；中部为可交互实时演示；下部提供“示例代码”“API 与说明”及“属性”标签页（支持上下分隔拖动）。 |
| 底部状态栏 | 实时显示当前类别、来源、可见数量、已选控件及操作反馈，区分控件入口数与原始演示页数。 |

### 空态与恢复

- 当前类别、来源与关键词交集为空时，左下显示“当前筛选无结果”，右侧清空旧标题、来源、依赖、代码与 API，禁用复制并释放旧预览。
- 其他类别存在匹配项时，可点击“在全部类别中搜索”（保留来源与关键词）；存在来源限制时，可切换“全部来源”或点击“重置筛选”。
- 缺少可选依赖（如 `vispy`、`open3d`、`QtWebEngine`）时，仍保留条目与示例代码，并展示明确的依赖安装提示，不会误报为无结果。

### 13 个功能类别

| 功能类别 | `typeId` | 收录范围与主要迁移 |
|---|---|---|
| 输入 | `input` | `NumberBox`、`UnitSpinBox`、`PathPicker`、`ChatInput`、`enhanced-inputs`、`color-pickers`、`official-basic-input`、`official-date-time`、`official-text`（含 `LineEdit` / `SearchLineEdit` / `PushButton` / `LabelLineEdit` 等同类比较） |
| 布局 | `layout` | `adaptive-layout`、`list-details-view`、`fluent-dock-widget`、`fluent-splitter`、`official-layout`（含 `FlowLayout`）、`official-scroll` |
| 卡片与设置 | `cards` | `official-settings`（设置卡片），以及从补齐集拆出的 `ElevatedCardWidget`、`HeaderCardWidget` |
| 数据与表单 | `data` | `file-manager-page`（文件管理组合页）、`sortable-table`、`fluent-data-grid`、`property-grid`、`fluent-form`、`official-view` |
| 导航 | `navigation` | `top-navigation-bar`、`official-navigation`（以及补齐集中的 `NavigationInterface`、`NavigationPanel`） |
| 菜单与命令 | `command` | `command-bar`、`command-palette`、`command-bar-variants`、`tool-panel`、`menu-bar`（由原导航类移入）、`official-menus` |
| 窗口 | `windows` | `drawer-window`、`hybrid-window`、`top-navigation-window`（由原导航类移入）、`official-windows` |
| 反馈与弹窗 | `feedback` | `state-feedback`、`status-indicators`、`official-status-info`、`official-dialogs`（以及补齐集中的 `DotInfoBadge`、`IconInfoBadge`、`FolderListDialog`） |
| 图标 | `icons` | `extra-icons`（AntDesignIcon / DrawIcon / FluentIcon）、`official-icons` |
| 外观与媒体 | `appearance` | `official-material`、`official-labels-avatars`、`official-media`（以及补齐集中的 `TextBrowser`） |
| 图表 | `charts` | `echarts-chart`（`EChartsWidget` / `ChartManager`） |
| 绘图与三维 | `drawing` | `scene-viewer-page`（三维文件查看器组合页）、`scene-property-panel`、`scene-overlays-measure`、`vispy-2d-3d-drawing` |
| AI 对话 | `ai` | `assistant-panel`、`ai-cards-diff`、`chat-streaming-web`、`chat-native` |

> 跨类别合集 `official-supplement` 保留旧演示 ID 与原工厂用于兼容定位；日常列表中直接拆分为对应类别下的独立入口（如 `ModelComboBox`、`PlainTextEdit`、`AcrylicLineEdit`、`AcrylicComboBox`、`ElevatedCardWidget`、`HeaderCardWidget`、`AdaptiveFlowLayout`、`TransitionStackedWidget`、`NavigationInterface`、`NavigationPanel`、`DotInfoBadge`、`IconInfoBadge`、`FolderListDialog`、`SystemTrayMenu`、`AcrylicMenu`、`TextBrowser`）。

## 3. 键盘操作与外观适配

- **快捷键**：`Ctrl+K` 聚焦搜索框；`Esc` 优先清空搜索关键词。
- **Tab 焦点顺序**：搜索框 → 来源筛选 → 重置 → 功能类别网格 → 同类控件列表 → 预览区域 → 右侧详情操作。
- **类别与列表导航**：类别网格支持方向键移动焦点、`Enter` 或空格确认；控件列表支持上下键切换、`Enter` 进入预览。筛选更新不会抢走搜索框焦点。
- **视觉与可访问性**：类别选中、控件选中与键盘焦点采用不同视觉信号（左侧强调线/底色与焦点轮廓）；来源始终附带文字标签，避免仅依赖颜色。支持浅/深主题、三档密度与窄窗自适应折叠。

## 4. 兼容 API 与数据契约

### 4.1 窗口方法与信号

| 接口 | 说明 |
|---|---|
| `categories()` | 返回 13 个功能类别（`ALL`“全部类别”由界面补充）。 |
| `setCategory(cat_id)` | 切换功能类别；传入旧值 `"official"` 时兼容映射为“全部类别 + 官方来源”，不会生成独立“官方控件”类别。 |
| `setOriginFilter(origin)` | 按 `ALL` / `official` / `enhanced` / `custom` 筛选，保持当前功能类别不变。 |
| `setSearchText(text)` | 在当前类别与来源范围内筛选名称、类名、别名、关键词与模块路径；精确类名优先排序。 |
| `visibleItemIds()` / `activeItemId()` | 返回当前可见控件入口 ID 列表与当前选中 `itemId`。 |
| `selectItem(item_id)` / `itemSelected` | 按 `itemId` 精确选中具体控件；重复选中同一入口不重建实例，单次有效切换仅发出一次 `itemSelected`。 |
| `visibleEntryIds()` / `activeEntryId()` | 按可见入口关联的父 `entryId` 去重返回；`activeEntryId()` 返回当前父演示 ID。 |
| `selectEntry(entry_id)` / `entrySelected` | 兼容按原始演示 ID 定位（优先选当前筛选下的默认项或首个可见项）；`entrySelected` 仅在父演示 ID 发生变化时发出。 |
| `currentPreview()` | 保留对 12 个上游嵌入演示的 `GalleryInterface` 页面适配行为。 |

### 4.2 纯 Python 目录模块（零 Qt 依赖）

- `examples/liber_gallery/catalog.py`：保留原有 `CATALOG`（36 项）、`CATEGORIES`（11 个文档分组）、`OFFICIAL_DEMOS`（17 项）、`ALL_ENTRIES`（53 项）、`ALL_CATEGORIES`（12 项）等导出，继续服务 `docs/site/` 与旧版兼容检查。
- `examples/liber_gallery/official_items.py` 与 `custom_items.py`：导出 `SPECS`（`dict[str, list[dict]]`），描述拆分后的控件目标与对应示例代码。
- `examples/liber_gallery/gallery_navigation.py`：纯 Python 导出 `TYPES`（等于 `dev_metadata.FUNCTIONAL_TYPES`）、有序 `ITEMS` 与索引 `BY_ID`。子项 `itemId` 统一为 `entryId/targetKey`，未拆分或默认复用项为 `targetKey=""`、`itemId=entryId`。
- `examples/liber_gallery/gallery_selection.py`：纯函数 `select_state(type_id, origin, query, current_id, recent, preferred_id)`，返回 `visible`、`counts`（含 `ALL`）与 `selected`。

## 5. M14–M16 扩展入口

M14–M16 新增能力保持各自独立可选子包导入，不污染核心库顶层导出；在 Gallery 中挂载额外 M14–M16 入口时，约定挂载在对应原父演示的 `SPECS` 列表内，同时保留一条 `{'targetKey': '', 'displayName': '...'}` 默认项以复用原工厂与原 `itemId`。

| 里程碑 | 独立子包与主要能力 | 独立示例入口 | 专项指南 |
|---|---|---|---|
| M14 工作区与多文档 | `qfluentwidgets.components.workspace`（版本化快照、恢复顺序、多文档草稿、自动隐藏停靠、撤销栈、任务/日志/通知中心） | `python -m examples.workspace.m14_workspace_demo` | [M14 多文档与工作区使用指南](M14多文档与工作区使用指南.md) |
| M14 数据与表单工作区 | `qfluentwidgets.components.data_workspace`（异步分页数据源、安全过滤 AST、草稿与表单联动、多对象属性检查、懒加载树网格、虚拟化列表、冻结列） | `python examples/data_workspace/m14_data_workspace_demo.py` | [M14 数据与表单工作区使用指南](M14数据与表单工作区使用指南.md) |
| M15 分块点云与渲染预算 | `qfluentwidgets.components.vispy.streaming`（二进制 PCD 分块流式读取、视锥裁剪、LOD 与内存预算） | `python examples/vispy/m15_stream_demo.py` | [M15 分块点云与渲染预算使用指南](M15分块点云与渲染预算使用指南.md) |
| M15 场景工程与扩展格式 | `qfluentwidgets.components.vispy.scene_project`、`io_ext`（OBJ / XYZ / LAS / 导出） | `python examples/vispy/m15_project_demo.py` | [M15 场景工程与扩展格式使用指南](M15场景工程与扩展格式使用指南.md) |
| M15 真实表面拾取与测量 | `qfluentwidgets.components.vispy.surface_picker`、`scene_interaction`（射线求交、剖切、角度/面积、多视口联动） | `python examples/vispy/m15_surface_pick_demo.py` | [M15 真实表面拾取与测量使用指南](M15真实表面拾取与测量使用指南.md) |
| M16 AI 交互组件 2.0 | `qfluentwidgets.components.conversations`（多会话事件协调、去重与乱序窗口、流式 Markdown、虚拟化消息列表、离线回放、M14/M15 桥接） | `python examples/widgets/m16_conversations_demo.py` | [M16 AI 交互组件 2.0 使用指南](M16AI交互组件2.0使用指南.md) |

> 更多关于 M17 元数据校验、Gallery 右侧“属性”编辑标签页与离线发布演练的说明见 [M17 开发者工具与离线交付使用指南](M17开发者工具与离线交付使用指南.md)。

## 6. 文档站同步、打包与离线验证

### 6.1 同步文档站

```powershell
# 仅同步 data-liber.js 与已有截图尺寸（纯 Python，不加载 Qt）
.\.venv\Scripts\python.exe -B scripts\sync_liber_docs.py

# 重新生成静态 HTML 页面、sitemap.xml、robots.txt 与 index.html noscript
node docs\site\scripts\generate_seo.mjs

# 离屏重新渲染 Liber 预览截图（建议仅在需要更新截图的集成树运行）
.\.venv\Scripts\python.exe -B scripts\sync_liber_docs.py --screenshots
```

### 6.2 打包与烟雾检查

`packaging/gallery_entry.py` 支持以下检查参数：

- `--smoke-report <path>`：遍历全部 53 个原始演示（`selectEntry()`），对 12 个上游嵌入页面执行真实 `GalleryInterface` 类型校验，并联动检查控件级入口目标（若 `gallery_navigation` 已就绪）。
- `--smoke-items`：配合 `--smoke-report` 强制要求控件级入口检查可用且全部通过（缺少 `gallery_navigation` 或 `selectItem` 时以非零码失败）。
- `--smoke-items-only`：配合 `--smoke-report` 仅重测控件级入口，跳过 53 个原始演示遍历，便于集成复测。

Windows x64 安装包构建命令：

```powershell
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --dry-run
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --mode prod --installer full
```

### 6.3 离线交付验收测试

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -B -m unittest tests/test_gallery_delivery.py -v
.\.venv\Scripts\python.exe -B -m unittest tests/test_m17_dev.py -k "TestM17DocsCheck or TestM17Metadata" -v
```

## 7. 集成树真实 GUI 截图替换清单

文档站保持原有截图路径不变。集成树在真实桌面 GUI 环境重新抓图时，按需替换以下文件后再次运行 `scripts/sync_liber_docs.py` 与 `node docs/site/scripts/generate_seo.mjs` 以同步宽高元数据：

- `docs/site/assets/liber/number-box.png`
- `docs/site/assets/liber/unit-spin-box.png`
- `docs/site/assets/liber/path-picker.png`
- `docs/site/assets/liber/chat-input.png`
- `docs/site/assets/liber/file-manager-page.png`
- `docs/site/assets/liber/sortable-table.png`
- `docs/site/assets/liber/fluent-data-grid.png`
- `docs/site/assets/liber/property-grid.png`
- `docs/site/assets/liber/fluent-form.png`
- `docs/site/assets/liber/top-navigation-bar.png`
- `docs/site/assets/liber/command-bar.png`
- `docs/site/assets/liber/command-palette.png`
- `docs/site/assets/liber/adaptive-layout.png`
- `docs/site/assets/liber/list-details-view.png`
- `docs/site/assets/liber/fluent-dock-widget.png`
- `docs/site/assets/liber/state-feedback.png`
- `docs/site/assets/liber/status-indicators.png`
- `docs/site/assets/liber/scene-viewer-page.png`（需真实 OpenGL 环境）
- `docs/site/assets/liber/scene-property-panel.png`（需真实 OpenGL 环境）
- `docs/site/assets/liber/scene-overlays-measure.png`（需真实 OpenGL 环境）
- `docs/site/assets/liber/echarts-chart.png`（需真实 QtWebEngine 环境）
- `docs/site/assets/liber/assistant-panel.png`
- `docs/site/assets/liber/ai-cards-diff.png`
