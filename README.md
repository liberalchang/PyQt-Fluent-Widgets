# PySide6-Fluent-Widgets-Liber

基于 [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets) 的 **PySide6** 分支二次开发版本，面向桌面应用快速构建 Fluent Design 风格界面。为与官方 PyPI 包区分，分发包名使用 `PySide6-Fluent-Widgets-Liber`（Python 导入名仍为 `qfluentwidgets`）。

> [!IMPORTANT]
> **仓库已迁移至 GitHub，Gitee 不再维护。**
>
> 当前维护地址：https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6
>
> 在线文档：https://liberalchang.github.io/PyQt-Fluent-Widgets/
>
> Gitee 旧地址仅作存档：https://gitee.com/liberalchang/pyside6-fluent-widgets

[简体中文](README.md) | [English](README.en.md) | [在线文档](https://liberalchang.github.io/PyQt-Fluent-Widgets/)

## 特性

- 基于官方 PySide6 分支扩展，当前版本 `1.11.3.post5`（发布日期 `2026-12-29`，对齐官方 `1.11.3`），完整集成 **M10–M17**（稳定性与治理、启动性能、架构解耦、M13 设计体系与主题设计器双区重构、M14 数据与工作区、M15 工程可视化、M16 AI 交互 2.0、M17 开发者工具与离线交付）
- **131 项官方 PRO 对标控件全覆盖**：新增 **112 项**扩展 Fluent 控件（含填充/描边/文本/圆角/玻璃/辉光按钮、多选/树状/字体下拉框、`RangeSlider`、`CodeEdit`/`PinBox`/`TokenLineEdit`、`WaterfallLayout`、`Toast`/`ProgressInfoBar`/`RadialGauge`/`StepProgressBar`、`Round/Line/Grid` 表格与卡片列表、轮播/时间线/分页/过滤器、图像裁剪/对比/放大镜/水印/音频波形、4 种拖放选择器、扩展设置卡/颜色选择器与 `GuideWindow`/`FluentMainWindow` 等），连同既有 10 项同名与 9 项等价实现达成 131 / 131 全覆盖；顶层公开导出 **731 项**，基础控件仍不依赖 `numpy` / `vispy`
- **统一 Liber Gallery（G1–G5 重构）**：**13 个功能类别**、**294 个控件级入口**，兼容 **53 个原始演示**，支持暗色主题适配、搜索、来源筛选与属性编辑；Windows 预编译安装包已通过 [GitHub Releases](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post5) 分发
- **Fluent 材质与原生窗口体验**：统一 `WindowMaterialController` 与材质表面系统支持 `solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast`，按角色与交互状态解析控件表面；M13 双区主题设计器支持中文目录、行内编辑、7 类动效预览、草稿合并与冲突检测及 Windows 原生暗色标题栏同步 API
- **Vispy 与 DrawingView 工作台**：2D/3D 绘图、Fluent `DrawingViewWorkbench`（功能区域 `Z`、空白画布、路径自动建站与正/反/双向、SVG 导出）、分块点云流式读取、表面拾取测量、相机与坐标转换、交互式绘图框架
- **ECharts**：动态图表、时序更新、预设库与 View 管理接口
- **流式对话**：`StreamingChatView`（WebEngine / Markdown / KaTeX）、原生 `ChatConversationView` 与 M16 多会话工作区
- **QML Hybrid**：启动窗口与混合 FluentWindow 实现（已自动注册 `resource_qml` 并修复 Qt 6.12+ QRhi 兼容）
- **扩展控件**：可排序表格、`FluentDataGrid`、`PropertyGrid`、`FluentForm`、响应式/可停靠命令栏、工具面板、分割器、颜色选择器、顶部导航、抽屉窗口、菜单栏、带标签输入框、带提示滑动条等

完整控件说明与使用示例见 [在线文档](https://liberalchang.github.io/PyQt-Fluent-Widgets/)（源码位于 [`docs/site/`](docs/site/)），版本变更见 [`CHANGELOG.md`](CHANGELOG.md)。

## 下载 Gallery

无需配置 Python 环境即可体验全部官方、增强与二开控件（含 M10–M17、112 项扩展 Fluent 控件、13 个功能类别、294 个控件级入口与 M13 主题设计器）：

| 渠道 | 链接 |
| --- | --- |
| Windows x64 安装包直链（`v1.11.3.post5`） | [PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post5_x64.exe](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post5/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post5_x64.exe) |
| GitHub Release 页面（`v1.11.3.post5`） | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post5 |
| GitHub Releases 全部版本 | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases |
| PyPI 新版本页（`1.11.3.post5`） | https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post5/ |

> [!NOTE]
> 预编译 Windows 安装包现已通过 GitHub Releases 按版本分发；如需自行编译，本地仍可使用 `packaging/build_gallery_installer.py` 构建（见下方「Gallery 演示安装包打包」）。

## 安装

自 `1.11.3.post3` 起，控件库依赖切换为独立维护的 [PySide6-Frameless-Window-Liber](https://github.com/liberalchang/PyQt-Frameless-Window/tree/PySide6) `0.8.2.post1`（已发布至 PyPI，Python 导入名 `qframelesswindow_liber`），两个仓库与分发包需配套使用；控件库导入名仍为 `qfluentwidgets`。

### 方式一：PyPI 安装

当前最新版本为 [`1.11.3.post5`](https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post5/)（[PyPI 项目页](https://pypi.org/project/PySide6-Fluent-Widgets-Liber/)）。

精简版（基础控件无须 `numpy`；三维场景数据组件按需安装 `numpy`，压缩 PCD 另需可选 `open3d`）：

```shell
pip install PySide6-Fluent-Widgets-Liber==1.11.3.post5 -i https://pypi.org/simple/
# 或默认安装最新版本：
# pip install PySide6-Fluent-Widgets-Liber -i https://pypi.org/simple/
```

完整版（含 vispy / numpy / PyOpenGL / scipy / pillow / colorthief 等）：

```shell
pip install "PySide6-Fluent-Widgets-Liber[full]==1.11.3.post5" -i https://pypi.org/simple/
```

### 方式二：本地源码安装

在同一父目录放置两个 PySide6 仓库。共用控件库的 `.venv`，先安装配套窗口源码再解析依赖。已有仓库可跳过克隆步骤。

```shell
git clone -b PySide6 --single-branch https://github.com/liberalchang/PyQt-Frameless-Window.git
git clone -b PySide6 --single-branch https://github.com/liberalchang/PyQt-Fluent-Widgets.git
cd PyQt-Fluent-Widgets
python -m venv .venv
.venv\Scripts\activate
python -m pip install -U pip
python -m pip install -e ../PyQt-Frameless-Window
python -m pip install -r requirements.txt
# 精简版可编辑安装（推荐开发期使用）
pip install -e .
# 如需完整依赖（vispy / numpy / PyOpenGL 等）
# pip install -e ".[full]"
```

也可以在本地构建 wheel 后安装（Windows PowerShell 不会展开 `pip` 参数中的 `*`，请先解析唯一 wheel 文件名后再安装）：

```powershell
pip install -U build wheel
python -m build --wheel --outdir ./dist ../PyQt-Frameless-Window
python -m build --sdist --wheel
$whl = (Get-Item dist\pyside6_fluent_widgets_liber-1.11.3.post5-py3-none-any.whl).FullName
python -m pip install --find-links ./dist $whl
# 如需三维数据组件，另装 numpy；完整版：
# pip install "${whl}[full]"
```

> [!WARNING]
> 不要同时安装 `PyQt-Fluent-Widgets`、`PyQt6-Fluent-Widgets`、`PySide2-Fluent-Widgets`、官方 `PySide6-Fluent-Widgets` 与本包 `PySide6-Fluent-Widgets-Liber`，它们的导入包名均为 `qfluentwidgets`。

## 本地开发

直接使用窗口库的代码需要把 `qframelesswindow` 及其子模块替换为 `qframelesswindow_liber`。请勿在同一窗口混用两套类型。详见 [Fluent 窗口材质与控件适配架构方案](docs/设计文档/Fluent窗口材质与控件适配架构方案.md)。

```shell
python -m pip check
python -c "import qframelesswindow_liber as fw, qfluentwidgets as ui; print(fw.__file__, ui.__file__)"
```

## 运行示例

统一示例入口为 **Liber 统一桌面 Gallery**（`examples/liber_gallery`，已完成 G1–G5 重构与暗色主题适配）。新版左侧提供 **搜索框、来源筛选（全部来源 / 官方 / 增强 / 二开）、重置、左上 13 个功能类别网格与左下同类控件列表**，右侧实时展示选中控件的演示、示例代码、API 与说明及属性编辑页。兼容全部 **53 个原始演示**（17 个官方、5 个增强、31 个二开）与 **294 个控件级入口**，支持 `Ctrl+K` / `Esc` / `Tab` / 方向键操作、浅/深主题、强调色、三档密度、减少动效与顶栏「主题设计器」入口。完整导航、兼容 API、M14–M16 入口与验证说明见 [`docs/设计文档/Liber Gallery 使用指南.md`](docs/设计文档/Liber%20Gallery%20使用指南.md)。

从仓库根目录启动（Windows PowerShell；已激活 `.venv` 时可直接用 `python`）：

```powershell
.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py
# 或
.\.venv\Scripts\python.exe -B -m examples.liber_gallery
```

旧版启动入口 `examples/gallery/demo.py` 已默认转发到统一 Gallery：

```powershell
.\.venv\Scripts\python.exe -B examples\gallery\demo.py
# 仍可启动旧版上游 Gallery：
.\.venv\Scripts\python.exe -B examples\gallery\demo.py --legacy
```

各里程碑组合示例（均在仓库根目录执行）：

| 示例 | 启动命令 | 内容 |
|---|---|---|
| M3 通用状态与输入 | `.\.venv\Scripts\python.exe -B examples\widgets\status_input_demo.py` | 状态视图、输入与路径选择 |
| M4 数据与表单 | `.\.venv\Scripts\python.exe -B examples\widgets\data_form_demo.py` | 文件管理组合（表格、属性、表单） |
| M5 专业布局 | `.\.venv\Scripts\python.exe -B examples\layout\professional_layout_demo.py` | 自适应布局、列表详情、停靠面板 |
| M6 命令体系 | `.\.venv\Scripts\python.exe -B examples\widgets\command_system_demo.py` | 命令管理器、命令面板、命令栏 |
| M7 工程可视化 | `.\.venv\Scripts\python.exe -B examples\vispy\m7_scene_viewer_demo.py` | 三维查看器（图层、视角、测量、属性） |
| M8 AI 辅助 | `.\.venv\Scripts\python.exe -B examples\widgets\ai_assistant_demo.py` | 模拟流式、工具调用、Diff、审批、引用 |
| M9 统一 Gallery | `.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py` | 13 个功能类别、控件级导航（兼容 53 个原始演示：17 官方 + 5 增强 + 31 二开） |
| M10 治理与稳定性 | `.\.venv\Scripts\python.exe -B scripts\check_resources.py` / `tests\test_m10_scene.py` | 资源一致性、干净构建、Vispy 异步取消与句柄释放；[Vispy 指南](docs/设计文档/M10Vispy异步取消与文件释放使用指南.md)、[资源与治理指南](docs/设计文档/M10资源安装与工程治理使用指南.md) |
| M11 启动性能与缓存 | `.\.venv\Scripts\python.exe -B scripts\benchmark_gallery.py --samples 5` | 图像懒加载、`prewarmAcrylicBlur`、QSS/SVG 缓存与多进程基准；[M11 指南](docs/设计文档/M11启动性能与资源优化使用指南.md)、[优化后样本](docs/设计文档/M11优化后性能样本.json) |
| M12 核心架构与兼容 | `.\.venv\Scripts\python.exe -B scripts\check_public_api.py --verify tests\fixtures\m12_public_api_manifest.json` / `scripts\scaffold_component.py` | `py.typed`、公开 API 清单、废弃提示与组件脚手架；[核心架构指南](docs/设计文档/M12核心架构与兼容迁移使用指南.md)、[控件模块化指南](docs/设计文档/M12数据网格与复杂控件模块化使用指南.md)、[回归与生命周期指南](docs/设计文档/M12集成回归与控件生命周期指南.md) |
| M13 设计体系与主题设计器 | `.\.venv\Scripts\python.exe -B examples\layout\theme_designer_demo.py` | 双区主题设计器、令牌迁色、无障碍与 24 组合矩阵；[M13 指南](docs/设计文档/M13Fluent设计体系与主题设计器使用指南.md)、[原生验证记录](docs/设计文档/M13原生验证记录.md) |
| M14 多文档与数据工作区 | `.\.venv\Scripts\python.exe -B -m examples.workspace.m14_workspace_demo` / `examples\data_workspace\m14_data_workspace_demo.py` | 快照恢复、响应式工作区、多文档、异步分页、筛选器与冻结列；[多文档与工作区指南](docs/设计文档/M14多文档与工作区使用指南.md)、[数据与表单工作区指南](docs/设计文档/M14数据与表单工作区使用指南.md) |
| M15 三维流式/工程/拾取 | `.\.venv\Scripts\python.exe -B examples\vispy\m15_stream_demo.py` / `m15_project_demo.py` / `m15_surface_pick_demo.py` | 分块点云、场景工程与 OBJ/XYZ/LAS、表面拾取测量；[分块点云指南](docs/设计文档/M15分块点云与渲染预算使用指南.md)、[场景工程指南](docs/设计文档/M15场景工程与扩展格式使用指南.md)、[表面拾取指南](docs/设计文档/M15真实表面拾取与测量使用指南.md) |
| M16 AI 交互 2.0 | `.\.venv\Scripts\python.exe -B examples\widgets\m16_conversations_demo.py` | 多会话事件流、虚拟化消息列表与离线回放；[M16 指南](docs/设计文档/M16AI交互组件2.0使用指南.md)、[原生验证记录](docs/设计文档/M16原生验证记录.md) |
| M17 开发者工具与离线交付 | `.\.venv\Scripts\python.exe -B scripts\m17_devtools.py validate` / `api-diff` / `release-dry-run` | 元数据校验、API 差异报告、站点同步、脚手架与发布演练；[M17 指南](docs/设计文档/M17开发者工具与离线交付使用指南.md)、[长期支持与兼容矩阵](docs/设计文档/M17长期支持与兼容矩阵.md) |

> [!NOTE]
> 真实三维渲染需安装完整依赖（`pip install -e ".[full]"`，含 vispy；压缩 PCD 另需可选 `open3d`），图表页需 QtWebEngine（PySide6-Addons）；缺少对应依赖时 Gallery 与示例会自动降级提示，其余示例仍可正常使用。
>
> Windows 桌面演示安装包（`PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post5_x64.exe`，包含官方、增强与二开全部演示）现已通过 [GitHub Releases](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post5) 按版本分发，直接下载见上方「下载 Gallery」；本地构建方式见下方「Gallery 演示安装包打包」。

二次开发组件自动化测试与说明见 `tests/`，清单：[`tests/TESTS_SUMMARY.md`](tests/TESTS_SUMMARY.md)。

## 文档

```shell
.venv\Scripts\activate
pip install sphinx sphinx-rtd-theme sphinx-markdown-tables recommonmark
build_docs.bat
# 或：python build_docs.py
```

更多说明见 [`docs/README.md`](docs/README.md)。上游用法也可参考 [qfluentwidgets.com](https://qfluentwidgets.com/zh/)。

M10–M17 规划、验收与追踪入口：

- 设计索引与状态总览：[`docs/设计文档/M10-M17/README.md`](docs/设计文档/M10-M17/README.md)
- 后续优化计划：[`docs/设计文档/M10-M17后续优化计划.md`](docs/设计文档/M10-M17后续优化计划.md)
- 后续优化追踪表：[`docs/设计文档/M10-M17后续优化追踪表.md`](docs/设计文档/M10-M17后续优化追踪表.md)
- 集成验收记录：[`docs/设计文档/M10-M17集成验收记录.md`](docs/设计文档/M10-M17集成验收记录.md)
- 长期支持与兼容矩阵：[`docs/设计文档/M17长期支持与兼容矩阵.md`](docs/设计文档/M17长期支持与兼容矩阵.md)

## pip 打包

开发期优先可编辑安装：`pip install -e .`。需要分发 wheel / 源码包时：

```powershell
.venv\Scripts\activate
pip install -U build wheel twine
python -m build --sdist --wheel
$wheels = @(Get-ChildItem dist\pyside6_fluent_widgets_liber-*-py3-none-any.whl)
if ($wheels.Count -ne 1) { throw "期望唯一 wheel，实际找到 $($wheels.Count) 个，请清理 dist\ 后重试" }
pip install $wheels[0].FullName
# 如需三维数据组件，另装 numpy；完整版：pip install "$($wheels[0].FullName)[full]"
```

完整步骤（版本号、验证、TestPyPI / PyPI 上传、清理）见 [`docs/build_whl.md`](docs/build_whl.md)。

## Gallery 演示安装包打包（Windows x64）

统一桌面 Gallery（13 个功能类别，294 个控件级入口，兼容官方 + 增强 + 二开 53 个原始演示）已通过 [GitHub Releases](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post5) 按版本分发预编译 Windows x64 安装包（[直链下载 `PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post5_x64.exe`](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post5/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post5_x64.exe)）。如需在本地构建，支持通过 Nuitka + Inno Setup 6 打包为独立安装包（默认输出到仓库内 `build/gallery_installer/` 目录，已在 `.gitignore` 中配置忽略，不提交、不推送到远程）：

```powershell
# 预览 Nuitka 与 Inno Setup 命令
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --dry-run

# 执行完整编译与安装包构建（需本机安装 Nuitka、MSVC 与 Inno Setup 6）
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --mode prod --installer full

# 仅基于已有 standalone dist 重新生成安装包
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --installer-only --output-dir <构建目录>
```

打包配置位于 [`packaging/`](packaging/)（`build_gallery_installer.py`、`gallery_entry.py`、`installer/gallery.iss`、`installer/ChineseSimplified.isl`、`assets/gallery.ico`）。预编译安装包通过 [GitHub Releases](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases) 按版本分发，仓库内不存放构建产物。

## 问题反馈

二次开发相关问题，请先查阅文档与上游说明。若确认为本库 bug，请将以下信息发至 [changxianglong@outlook.com](mailto:changxianglong@outlook.com)：

- 操作系统信息
- 组件库版本（`1.11.3.post5` 等）
- 最小复现代码
- 复现步骤

也可在 GitHub 提 Issue：https://github.com/liberalchang/PyQt-Fluent-Widgets/issues

## 仓库

| 用途 | 地址 |
| --- | --- |
| 本项目（维护中） | https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6 |
| 官方上游 | https://github.com/zhiyiYo/PyQt-Fluent-Widgets/tree/PySide6 |
| Gitee 存档（已停维） | https://gitee.com/liberalchang/pyside6-fluent-widgets |

## 许可证

非商业用途遵循 [GPLv3](LICENSE)；商用授权请参考上游 [QFluentWidgets](https://qfluentwidgets.com/zh/price) 说明。上游版权归 zhiyiYo；本仓库二次开发部分由 liber 维护。
