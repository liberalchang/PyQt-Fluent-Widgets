# PySide6-Fluent-Kit

[![PyPI version](https://img.shields.io/pypi/v/PySide6-Fluent-Kit.svg?cacheSeconds=3600&v=2.1.2)](https://pypi.org/project/PySide6-Fluent-Kit/)
[![PyPI downloads](https://img.shields.io/pypi/dm/PySide6-Fluent-Kit.svg?cacheSeconds=3600)](https://pypi.org/project/PySide6-Fluent-Kit/)
[![GitHub release](https://img.shields.io/github/v/release/liberalchang/PySide6-Fluent-Kit?cacheSeconds=3600&v=2.1.2)](https://github.com/liberalchang/PySide6-Fluent-Kit/releases)
[![Docs](https://img.shields.io/badge/docs-online-1bc7d4)](https://liberalchang.github.io/PySide6-Fluent-Kit/)
[![License](https://img.shields.io/badge/license-GPLv3-blue.svg)](LICENSE)

面向 **PySide6（Qt 6）** 桌面应用的现代 **Fluent Design / WinUI 3 风格**控件库，提供 **PySide6 Fluent Widgets / Fluent UI** 所需的基础与扩展控件，可作为 `PySide6-Fluent-Widgets`（`qfluentwidgets`）的独立替代方案并与其安全共存；原生支持 Windows 11 Mica / Mica Alt / Acrylic 窗口材质与无边框窗口。PyPI 分发包名为 `PySide6-Fluent-Kit`，Python 导入包名为 `fluentkit`，配套无边框窗口库为 [PySide6-Frameless-Kit](https://github.com/liberalchang/PySide6-Frameless-Kit)（导入名 `framelesskit`）。

[简体中文](README.md) | [English](README.en.md) | [English Docs](https://liberalchang.github.io/PySide6-Fluent-Kit/en/) | [在线文档](https://liberalchang.github.io/PySide6-Fluent-Kit/) | [llms.txt](https://liberalchang.github.io/PySide6-Fluent-Kit/llms.txt) | [更新日志](CHANGELOG.md)

## 界面预览

以下为 **Liber Gallery** 在 Windows 11 下的不同窗口材质与主题实机效果：

| Mica 云母 · 浅色 | Mica Alt 云母 · 深色 |
| --- | --- |
| ![Liber Gallery Mica Light](docs/image/liber_gallery_mica_light.png) | ![Liber Gallery Mica Alt Dark](docs/image/liber_gallery_mica_alt_dark.png) |

| Acrylic 亚克力 · 浅色 | Acrylic 亚克力 · 深色 |
| --- | --- |
| ![Liber Gallery Acrylic Light](docs/image/liber_gallery_acrylic_light.png) | ![Liber Gallery Acrylic Dark](docs/image/liber_gallery_acrylic_dark.png) |

## 核心特性

- **完整的 Fluent 控件体系**：覆盖按钮、输入、导航、反馈、表格、布局、日期与媒体等全套桌面控件；顶层采用按需懒加载，基础导入不预加载 `numpy`、`vispy`、`PIL`、`QtWebEngine` 等可选重型依赖
- **统一窗口材质与主题系统**：支持 `Solid`、`Mica`、`Mica Alt`、`Acrylic` 与高对比度模式，提供深浅色与强调色切换、三档界面密度、内置主题设计器及 Windows 原生暗色标题栏同步
- **自适应窗口导航（可选开启）**：`FluentWindow` / `SplitFluentWindow` / `FilledFluentWindow` / `FilledSplitFluentWindow` 支持 `autoExpandWidth`、`autoResizeNavigation` 与 `autoDetectContentMinimumWidth` 构造参数，按导航文本自动计算展开宽度，并在窗口缩放时结合内容区最小宽度自动展开/折叠（迟滞区间防抖）
- **统一 Liber Gallery**：集成 **13 个功能类别**、**294 个控件级入口**，支持实时检索、来源筛选、交互式属性编辑、示例代码复制与材质/主题实时预览，并包含自适应侧栏宽度与内容最小宽度约束演示
- **业务与专业组件**：按需提供数据工作区（分页表格、远程可搜索选择器、异步表单向导）、多文档停靠工作区、Vispy 2D/3D 工程可视化与 `DrawingView` 二维绘图、ECharts 图表、AI 对话工作台及 QML Hybrid 混合窗口

完整控件说明、导入路径约定与使用指南请查阅 [在线文档](https://liberalchang.github.io/PySide6-Fluent-Kit/)（源码位于 [`docs/site/`](docs/site/)）。

## 快速上手

```python
import sys
from PySide6.QtWidgets import QApplication
from fluentkit import FluentWindow, PushButton

app = QApplication(sys.argv)
window = FluentWindow()
window.setWindowTitle("PySide6-Fluent-Kit")
window.resize(800, 520)
window.show()
sys.exit(app.exec())
```

## 获取 Gallery

无需配置 Python 环境时，可从 GitHub Releases 查看可用预编译安装包（若有对应版本资产）；也可以在本地从源码直接启动 **Liber Gallery**：

| 渠道 | 链接 / 说明 |
| --- | --- |
| GitHub Releases | https://github.com/liberalchang/PySide6-Fluent-Kit/releases |
| PyPI 项目页（当前版本 `2.1.2`） | https://pypi.org/project/PySide6-Fluent-Kit/ |
| 本地直接启动 | `.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py` |
| 本地打包安装包 | `.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --mode prod --installer full` |

## 安装

环境要求：`Python >= 3.9`、`PySide6 >= 6.5.0`、`PySide6-Frameless-Kit==1.0.2`、`darkdetect`。

### 方式一：PyPI 安装

精简版（基础控件无需 `numpy`）：

```shell
pip install PySide6-Fluent-Kit==2.1.2
```

完整版（含 `vispy`、`numpy`、`PyOpenGL`、`scipy`、`pillow`、`colorthief`、`PySide6-Addons` 等可选依赖）：

```shell
pip install "PySide6-Fluent-Kit[full]==2.1.2"
```

### 方式二：本地源码安装

在同一父目录下克隆配套窗口库与控件库，使用控件库下的 `.venv` 进行可编辑安装：

```shell
git clone https://github.com/liberalchang/PySide6-Frameless-Kit.git
git clone https://github.com/liberalchang/PySide6-Fluent-Kit.git
cd PySide6-Fluent-Kit
python -m venv .venv
.venv\Scripts\activate
python -m pip install -U pip
python -m pip install -e ../PySide6-Frameless-Kit
python -m pip install -r requirements.txt
pip install -e .
# 如需完整可选依赖：
# pip install -e ".[full]"
```

> [!TIP]
> 本包自 `2.0.1`（配套 `PySide6-Frameless-Kit==1.0.1`）起使用独立导入包名 `fluentkit` / `framelesskit` 且无旧包名兼容垫片，可与官方 `PySide6-Fluent-Widgets`（导入名 `qfluentwidgets`）在同一虚拟环境中安全共存。
> 若此前误装了包含旧包文件的首版 `2.0.0` / `1.0.0`，请先执行 `pip uninstall -y PySide6-Fluent-Kit PySide6-Frameless-Kit` 再安装 `2.1.2` + `1.0.2`；若同环境装有上游 `PySide6-Fluent-Widgets`，升级后请执行 `pip install --force-reinstall PySide6-Fluent-Widgets` 核对并恢复上游文件。
> **旧配置保护说明**：自 `2.0.2` 起，`QConfig` 提供 `QFluentWidgets` → `FluentKit` 自动迁移并在首次 `save()` 前生成 `<配置文件>.legacy-backup` 备份（新组键值优先）。若仍使用旧版 `2.0.1`，请务必在首次运行前手工备份原配置文件并将顶层键迁移为 `FluentKit`。详见 [升级指南](docs/设计文档/升级指南.md)。

## 运行示例

通过统一 **Liber Gallery** 浏览并交互体验全部控件、主题设计器与窗口材质切换：

```powershell
.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py
# 或以模块方式启动：
.\.venv\Scripts\python.exe -B -m examples.liber_gallery
```

> [!NOTE]
> 三维可视化页面需要完整依赖（`pip install -e ".[full]"`，压缩 PCD 另需可选 `open3d`），图表与流式对话页需要 `PySide6-Addons`（QtWebEngine）；缺少对应依赖时页面会自动降级提示。

## 打包与构建

- **Python 发行包（wheel / sdist）**：完整构建与发布步骤见 [`docs/build_whl.md`](docs/build_whl.md)。
- **Windows Gallery 安装包**：支持通过 Nuitka + Inno Setup 6 本地构建（配置位于 [`packaging/`](packaging/)）：

```powershell
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --dry-run
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --mode prod --installer full
```

## 问题反馈

欢迎在 [GitHub Issues](https://github.com/liberalchang/PySide6-Fluent-Kit/issues) 提交反馈，或发送邮件至 [changxianglong@outlook.com](mailto:changxianglong@outlook.com)（请附操作系统、版本号、最小复现代码与步骤）。

## 仓库

| 用途 | 地址 |
| --- | --- |
| 控件库 | https://github.com/liberalchang/PySide6-Fluent-Kit |
| 配套窗口库 | https://github.com/liberalchang/PySide6-Frameless-Kit |
| 在线文档 | https://liberalchang.github.io/PySide6-Fluent-Kit/ |

## 许可证

非商业用途遵循 [GPLv3](LICENSE)；维护者：liber。

Originally derived from [zhiyiYo/PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets) (GPLv3).
