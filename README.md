# PySide6-Fluent-Widgets-Liber

基于 [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets) 的 **PySide6** 分支二次开发版本，面向桌面应用快速构建现代 Fluent Design 风格界面。分发包名为 `PySide6-Fluent-Widgets-Liber`（Python 导入名仍为 `qfluentwidgets`），窗口底层配套独立仓库 [PyQt-Frameless-Window](https://github.com/liberalchang/PyQt-Frameless-Window)（`PySide6-Frameless-Window-Liber`，导入名 `qframelesswindow_liber`）。

[简体中文](README.md) | [English](README.en.md) | [在线文档](https://liberalchang.github.io/PyQt-Fluent-Widgets/) | [更新日志](CHANGELOG.md)

> [!IMPORTANT]
> 仓库已迁移至 GitHub（维护分支 `PySide6`），Gitee 旧仓库仅作存档不再更新。

## 界面预览

以下为 **Liber Gallery** 在 Windows 11 下的不同窗口材质与主题实机效果：

| Mica 云母 · 浅色 | Mica Alt 云母 · 深色 |
| --- | --- |
| ![Liber Gallery Mica Light](docs/image/liber_gallery_mica_light.png) | ![Liber Gallery Mica Alt Dark](docs/image/liber_gallery_mica_alt_dark.png) |

| Acrylic 亚克力 · 浅色 | Acrylic 亚克力 · 深色 |
| --- | --- |
| ![Liber Gallery Acrylic Light](docs/image/liber_gallery_acrylic_light.png) | ![Liber Gallery Acrylic Dark](docs/image/liber_gallery_acrylic_dark.png) |

## 核心特性

- **丰富的 Fluent 控件体系**：基于官方 PySide6 `1.11.3` 扩展（当前版本 `1.11.3.post6`），覆盖按钮、输入、导航、反馈、表格、布局、日期媒体等全套基础与扩展控件；顶层采用按需懒加载，基础导入不预加载 `numpy`、`vispy`、`PIL`、`QtWebEngine` 等可选重型依赖
- **统一窗口材质与主题系统**：支持 `Solid`、`Mica`、`Mica Alt`、`Acrylic` 与高对比度模式，提供深浅色与强调色切换、三档界面密度、内置主题设计器及 Windows 原生暗色标题栏同步
- **统一 Liber Gallery**：集成 **13 个功能类别**、**294 个控件级入口**，支持实时检索、来源筛选、交互式属性编辑、示例代码复制与材质/主题实时预览
- **业务与专业组件**：按需提供数据工作区（分页表格、远程可搜索选择器、异步表单向导）、多文档停靠工作区、Vispy 2D/3D 工程可视化与 `DrawingView` 二维绘图、ECharts 图表、AI 对话工作台及 QML Hybrid 混合窗口

完整控件说明、导入路径约定与使用指南请查阅 [在线文档](https://liberalchang.github.io/PyQt-Fluent-Widgets/)（源码位于 [`docs/site/`](docs/site/)）。

## 下载 Gallery

无需配置 Python 环境，可直接下载 Windows x64 安装包体验全部控件与材质效果：

| 渠道 | 链接 |
| --- | --- |
| Windows x64 安装包（`v1.11.3.post6`） | [PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post6_x64.exe](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post6/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post6_x64.exe) |
| GitHub Releases | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases |
| PyPI 项目页 | https://pypi.org/project/PySide6-Fluent-Widgets-Liber/ |

## 安装

环境要求：`Python >= 3.9`、`PySide6 >= 6.5.0`、`PySide6-Frameless-Window-Liber >= 0.8.2.post1,<0.9.0`、`darkdetect`。

### 方式一：PyPI 安装

精简版（基础控件无需 `numpy`）：

```shell
pip install PySide6-Fluent-Widgets-Liber==1.11.3.post6 -i https://pypi.org/simple/
```

完整版（含 `vispy`、`numpy`、`PyOpenGL`、`scipy`、`pillow`、`colorthief`、`PySide6-Addons` 等可选依赖）：

```shell
pip install "PySide6-Fluent-Widgets-Liber[full]==1.11.3.post6" -i https://pypi.org/simple/
```

### 方式二：本地源码安装

在同一父目录下克隆配套窗口库与控件库，使用控件库下的 `.venv` 进行可编辑安装：

```shell
git clone -b PySide6 --single-branch https://github.com/liberalchang/PyQt-Frameless-Window.git
git clone -b PySide6 --single-branch https://github.com/liberalchang/PyQt-Fluent-Widgets.git
cd PyQt-Fluent-Widgets
python -m venv .venv
.venv\Scripts\activate
python -m pip install -U pip
python -m pip install -e ../PyQt-Frameless-Window
python -m pip install -r requirements.txt
pip install -e .
# 如需完整可选依赖：
# pip install -e ".[full]"
```

> [!WARNING]
> 请勿在同一环境中同时安装官方 `PySide6-Fluent-Widgets`（或 `PyQt-Fluent-Widgets` / `PyQt6-Fluent-Widgets` / `PySide2-Fluent-Widgets`）与本包，它们的导入包名均为 `qfluentwidgets`。从上游迁移前建议先执行 `pip uninstall -y PySideSix-Frameless-Window`。

## 运行示例

通过统一 **Liber Gallery** 即可浏览并交互体验全部控件、主题设计器与窗口材质切换（13 个功能类别、294 个控件级入口）：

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

欢迎在 [GitHub Issues](https://github.com/liberalchang/PyQt-Fluent-Widgets/issues) 提交反馈，或发送邮件至 [changxianglong@outlook.com](mailto:changxianglong@outlook.com)（请附操作系统、版本号、最小复现代码与步骤）。

## 仓库

| 用途 | 地址 |
| --- | --- |
| 控件库（维护中） | https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6 |
| 配套窗口库（维护中） | https://github.com/liberalchang/PyQt-Frameless-Window/tree/PySide6 |
| 官方上游 | https://github.com/zhiyiYo/PyQt-Fluent-Widgets/tree/PySide6 |
| Gitee 存档（已停维） | https://gitee.com/liberalchang/pyside6-fluent-widgets |

## 许可证

非商业用途遵循 [GPLv3](LICENSE)；商用授权请参考上游 [QFluentWidgets](https://qfluentwidgets.com/zh/price) 说明。上游版权归 zhiyiYo；本仓库二次开发部分由 liber 维护。
