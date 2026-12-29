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

- 基于官方 PySide6 分支扩展，本版 `1.11.3.post6`（对齐官方 `1.11.3`），集成 **M10–M29** 全部阶段能力：稳定性与生命周期修复、按需导入与性能治理、无障碍与自适应布局、模块边界拆分与类型治理、常用业务组合及发布检查工具
- **131 项官方 PRO 对标控件全覆盖**：新增 **112 项**扩展 Fluent 控件（填充/描边/文本/圆角/玻璃/辉光按钮、多选/树状/字体下拉框、`RangeSlider`、`CodeEdit`/`PinBox`/`TokenLineEdit`、`WaterfallLayout`、`Toast`/`ProgressInfoBar`/`RadialGauge`/`StepProgressBar`、`Round/Line/Grid` 表格与卡片列表、轮播/时间线/分页/过滤器、图像裁剪/对比/放大镜/水印/音频波形、4 种拖放选择器、扩展设置卡/颜色选择器、`GuideWindow`/`FluentMainWindow` 等），连同既有 10 项同名与 9 项等价实现达成 131 / 131 覆盖；顶层公开导出 **731 项**，基础导入不预加载 `numpy` / `scipy` / `PIL` / `colorthief` / `vispy` / `OpenGL` / `open3d` / `QtWebEngineWidgets`
- **稳定性、性能与无障碍（M18–M20 / M24–M26）**：修复销毁期 `destroyed` 回调安全、组合框身份与模型同步、乐观锁两阶段撤销及导入异常恢复；启用 PEP 562 按需导出、共享 `RoundMenu` 批量布局与 10 万行异步可取消筛选；25 项 P1 控件统一设计令牌、三档密度、对比度与双语无障碍，并改进 `RoundTabBar` 与业务页窄屏自适应及 `LocaleChange` 动态文案切换
- **M28 常用业务组合（`qfluentwidgets.components.data_workspace`）**：提供按需导出的 **`RemoteSearchSelector`**（`RemoteSingleSelector` / `RemoteMultiSelector`，业务 ID 保真、跨页保留已选、失效项解释与清理、密集已选弹层与有界扫描）和 **`AsyncFormWizard`**（同步+异步双阶段校验、提交前校验、草稿快照恢复、取消重入与幂等重试），详见 [M28 使用与键盘操作指南](docs/设计文档/M28常用业务组合使用与键盘操作指南.md)
- **统一 Liber Gallery（G1–G5 重构）**：**13 个功能类别**、**294 个控件级入口**，兼容 **53 个原始演示**，支持暗色主题适配、搜索、来源筛选、属性编辑与 M28 示例按需启动入口
- **Fluent 材质、可视化与 AI / Hybrid**：统一 `WindowMaterialController` 与表面系统（`solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast`）、M13 双区主题设计器与 Windows 原生暗色标题栏同步 API；内置 Vispy / `DrawingViewWorkbench`、ECharts、`StreamingChatView` / 多会话工作区与 QML Hybrid 混合窗口

完整控件说明见 [在线文档](https://liberalchang.github.io/PyQt-Fluent-Widgets/)（源码位于 [`docs/site/`](docs/site/)）；版本变更见 [`CHANGELOG.md`](CHANGELOG.md)；性能样本、验证范围与兼容边界见 [兼容矩阵](docs/设计文档/M17长期支持与兼容矩阵.md) 与各阶段验收记录。

## 下载 Gallery

无需配置 Python 环境即可体验全部官方、增强与二开控件（13 个功能类别、294 个控件级入口、53 个原始演示、M13 主题设计器与 M28 业务组合入口）：

| 渠道 | 链接 |
| --- | --- |
| Windows x64 安装包（`v1.11.3.post6`） | [PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post6_x64.exe](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post6/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post6_x64.exe) |
| GitHub Release 页面（`v1.11.3.post6`） | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post6 |
| GitHub Releases 全部版本 | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases |
| PyPI 项目页 | https://pypi.org/project/PySide6-Fluent-Widgets-Liber/ |

> [!NOTE]
> 安装包与发行包校验和以对应 Release 的 `SHA256SUMS.txt` 为准。如需自行编译 Windows x64 安装包，可使用 `packaging/build_gallery_installer.py`（见下方「Gallery 演示安装包打包」）。

## 安装

环境与核心依赖（`setup.py`）：`python_requires=">=3.9"`、`PySide6>=6.5.0`、`PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0`（Python 导入名 `qframelesswindow_liber`）与 `darkdetect`。控件库导入名仍为 `qfluentwidgets`。

### 方式一：PyPI 安装

如果软件源暂未收录 `1.11.3.post6`，可下载 [GitHub Release 中的 wheel](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post6/pyside6_fluent_widgets_liber-1.11.3.post6-py3-none-any.whl)，在下载目录运行 `python -m pip install ./pyside6_fluent_widgets_liber-1.11.3.post6-py3-none-any.whl`。

精简版（基础控件无须 `numpy`；三维场景数据组件按需安装 `numpy`，压缩 PCD 另需可选 `open3d`）：

```shell
pip install PySide6-Fluent-Widgets-Liber==1.11.3.post6 -i https://pypi.org/simple/
```

完整版（含 `vispy` / `numpy` / `PyOpenGL` / `scipy` / `pillow` / `colorthief` / `PySide6-Addons` 等）：

```shell
pip install "PySide6-Fluent-Widgets-Liber[full]==1.11.3.post6" -i https://pypi.org/simple/
```

### 方式二：本地源码安装

在同一父目录放置两个 PySide6 仓库，共用控件库的 `.venv`，先安装配套窗口源码再解析依赖。已有仓库可跳过克隆步骤。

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
$whl = (Get-Item dist\pyside6_fluent_widgets_liber-1.11.3.post6-py3-none-any.whl).FullName
python -m pip install --find-links ./dist $whl
# 如需三维数据组件，另装 numpy；完整版：
# pip install "${whl}[full]"
```

> [!WARNING]
> 不要同时安装 `PyQt-Fluent-Widgets`、`PyQt6-Fluent-Widgets`、`PySide2-Fluent-Widgets`、官方 `PySide6-Fluent-Widgets` 与本包 `PySide6-Fluent-Widgets-Liber`，它们的导入包名均为 `qfluentwidgets`。从上游迁移前建议先执行 `pip uninstall -y PySideSix-Frameless-Window`。

如需升级核对、离线 wheelhouse 安装或回退至历史版本 `v1.11.3.post5`，详见 [`docs/设计文档/升级指南.md`](docs/设计文档/升级指南.md)。

## 本地开发

直接使用窗口库的代码需要把 `qframelesswindow` 及其子模块替换为 `qframelesswindow_liber`。请勿在同一窗口混用两套类型。详见 [Fluent 窗口材质与控件适配架构方案](docs/设计文档/Fluent窗口材质与控件适配架构方案.md)。

```shell
python -m pip check
python -c "import qframelesswindow_liber as fw, qfluentwidgets as ui; print(fw.__file__, ui.__file__)"
```

## 运行示例

### 统一 Liber Gallery

`examples/liber_gallery` 提供 **13 个功能类别**与 **294 个控件级入口**，兼容全部 **53 个原始演示**（17 个官方、5 个增强、31 个二开），支持搜索、来源筛选、属性编辑、浅/深主题、三档密度、减少动效与顶栏「主题设计器」入口。完整导航与兼容 API 见 [`docs/设计文档/Liber Gallery 使用指南.md`](docs/设计文档/Liber%20Gallery%20使用指南.md)。

```powershell
.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py
# 或
.\.venv\Scripts\python.exe -B -m examples.liber_gallery
# 旧入口默认转发至统一 Gallery，也可加 --legacy 启动上游旧版：
.\.venv\Scripts\python.exe -B examples\gallery\demo.py
```

### 体验 M28 常用业务组合

两个 M28 业务组合位于 `qfluentwidgets.components.data_workspace` 子包（支持按需显式导入）：

```python
from qfluentwidgets.components.data_workspace import (
    AsyncFormWizard,
    Deterministic100kRemoteOptionSource,
    RemoteMultiSelector,
    RemoteSingleSelector,
)
```

可通过以下三种方式直接体验：

```powershell
# 远程可搜索单/多选选择器（10 万条分页检索、业务 ID 保真、密集已选弹层、失效项清理）
.\.venv\Scripts\python.exe -B examples\app_workflows\remote_selector_app.py

# 异步表单步骤向导（同步+异步校验、提交前校验、草稿快照恢复、取消重入与幂等重试）
.\.venv\Scripts\python.exe -B examples\app_workflows\async_form_wizard_app.py
```

也可在 Liber Gallery 左侧进入 **「分页数据工作区 (M14)」**，点击按需启动按钮打开上述两个示例窗口。完整 API 与键盘快捷键见 [`M28 常用业务组合使用与键盘操作指南`](docs/设计文档/M28常用业务组合使用与键盘操作指南.md)。

### 其他组合示例

| 示例 | 启动命令 | 内容 |
|---|---|---|
| M3 通用状态与输入 | `.\.venv\Scripts\python.exe -B examples\widgets\status_input_demo.py` | 状态视图、输入与路径选择 |
| M4 数据与表单 | `.\.venv\Scripts\python.exe -B examples\widgets\data_form_demo.py` | 文件管理组合（表格、属性、表单） |
| M5 专业布局 | `.\.venv\Scripts\python.exe -B examples\layout\professional_layout_demo.py` | 自适应布局、列表详情、停靠面板 |
| M6 命令体系 | `.\.venv\Scripts\python.exe -B examples\widgets\command_system_demo.py` | 命令管理器、命令面板、命令栏 |
| M7 工程可视化 | `.\.venv\Scripts\python.exe -B examples\vispy\m7_scene_viewer_demo.py` | 三维查看器（图层、视角、测量、属性） |
| M8 AI 辅助 | `.\.venv\Scripts\python.exe -B examples\widgets\ai_assistant_demo.py` | 模拟流式、工具调用、Diff、审批、引用 |
| M13 主题设计器 | `.\.venv\Scripts\python.exe -B examples\layout\theme_designer_demo.py` | 双区主题设计器、令牌编辑与动效预览 |
| M14 工作区与数据 | `.\.venv\Scripts\python.exe -B -m examples.workspace.m14_workspace_demo` / `examples\data_workspace\m14_data_workspace_demo.py` | 多文档快照、异步分页、筛选器与冻结列 |
| M15 三维流式/工程/拾取 | `.\.venv\Scripts\python.exe -B examples\vispy\m15_stream_demo.py` / `m15_project_demo.py` / `m15_surface_pick_demo.py` | 分块点云、场景工程与 OBJ/XYZ/LAS、表面拾取测量 |
| M16 AI 交互 2.0 | `.\.venv\Scripts\python.exe -B examples\widgets\m16_conversations_demo.py` | 多会话事件流、虚拟化消息列表与离线回放 |
| M22 应用级工作流 | `.\.venv\Scripts\python.exe -B examples\app_workflows\filter_batch_edit_app.py` / `drop_import_pipeline_app.py` | 10 万行筛选/批量编辑/冲突恢复、多文件拖放导入流水线 |

> [!NOTE]
> 真实三维渲染需安装完整依赖（`pip install -e ".[full]"`，含 `vispy`；压缩 PCD 另需可选 `open3d`），图表页需 QtWebEngine（`PySide6-Addons`）；缺少对应依赖时示例会自动降级提示。各操作系统、Python 版本、读屏与人工检查范围见 [`M17 长期支持与兼容矩阵`](docs/设计文档/M17长期支持与兼容矩阵.md)。

自动化测试清单见 [`tests/TESTS_SUMMARY.md`](tests/TESTS_SUMMARY.md)。

## 文档

```shell
.venv\Scripts\activate
pip install sphinx sphinx-rtd-theme sphinx-markdown-tables recommonmark
build_docs.bat
# 或：python build_docs.py
```

更多说明见 [`docs/README.md`](docs/README.md)。上游用法也可参考 [qfluentwidgets.com](https://qfluentwidgets.com/zh/)。

常用工程与验收文档：

- 升级、回退与离线安装指南：[`docs/设计文档/升级指南.md`](docs/设计文档/升级指南.md)
- 长期支持与兼容矩阵：[`docs/设计文档/M17长期支持与兼容矩阵.md`](docs/设计文档/M17长期支持与兼容矩阵.md)
- M28 常用业务组合使用与键盘操作指南：[`docs/设计文档/M28常用业务组合使用与键盘操作指南.md`](docs/设计文档/M28常用业务组合使用与键盘操作指南.md)
- 读屏与键盘手工验收脚本：[`docs/设计文档/读屏与键盘手工验收脚本.md`](docs/设计文档/读屏与键盘手工验收脚本.md)
- M10–M17 设计索引与验收：[`docs/设计文档/M10-M17/README.md`](docs/设计文档/M10-M17/README.md)、[`M10–M17 集成验收记录`](docs/设计文档/M10-M17集成验收记录.md)
- M18–M29 验收记录：[M18](docs/设计文档/M18稳定性与正确性验收记录.md) · [M19](docs/设计文档/M19性能优化验收记录.md) · [M20](docs/设计文档/M20视觉键盘与无障碍验收记录.md) · [M21](docs/设计文档/M21API与持续集成验收记录.md) · [M22](docs/设计文档/M22应用级组合验收记录.md) · [M23](docs/设计文档/M23兼容与发布验证验收记录.md) · [M24](docs/设计文档/M24数据正确性与异常恢复验收记录.md) · [M25](docs/设计文档/M25菜单与查询性能验收记录.md) · [M26](docs/设计文档/M26页面适配与无障碍验收记录.md) · [M27](docs/设计文档/M27模块边界与API治理验收记录.md) · [M28](docs/设计文档/M28常用业务组合验收记录.md) · [M29](docs/设计文档/M29发布与长期支持验收记录.md)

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

完整步骤（版本号、干净构建、验证、TestPyPI / PyPI 上传、清理）见 [`docs/build_whl.md`](docs/build_whl.md)。

## Gallery 演示安装包打包（Windows x64）

预编译 Windows x64 安装包通过 [GitHub Releases (`v1.11.3.post6`)](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post6) 分发。如需在本地构建，支持通过 Nuitka + Inno Setup 6 打包为独立安装包（默认输出到仓库内 `build/gallery_installer/` 目录，已在 `.gitignore` 中忽略）：

```powershell
# 预览 Nuitka 与 Inno Setup 命令
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --dry-run

# 执行完整编译与安装包构建（需本机安装 Nuitka、MSVC 与 Inno Setup 6）
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --mode prod --installer full

# 仅基于已有 standalone dist 重新生成安装包
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --installer-only --output-dir <构建目录>
```

打包配置位于 [`packaging/`](packaging/)。预编译安装包通过 [GitHub Releases](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases) 按版本分发，仓库内不存放构建产物。

## 问题反馈

二次开发相关问题，请先查阅文档与上游说明。若确认为本库 bug，请将以下信息发至 [changxianglong@outlook.com](mailto:changxianglong@outlook.com)：

- 操作系统信息
- 组件库版本（如 `1.11.3.post6`）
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
