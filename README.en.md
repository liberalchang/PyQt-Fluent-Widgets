# PySide6-Fluent-Widgets-Liber

A secondary development of the **PySide6** branch of [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets), for building Fluent Design desktop UIs quickly. Published under the distribution name `PySide6-Fluent-Widgets-Liber` to distinguish from the official package (the Python import name remains `qfluentwidgets`).

> [!IMPORTANT]
> **This project has moved to GitHub. The Gitee mirror is no longer maintained.**  
> Active branch: https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6  
> Legacy Gitee archive: https://gitee.com/liberalchang/pyside6-fluent-widgets

[简体中文](README.md) | [English](README.en.md)

## Features

- Extended from the official PySide6 branch (`1.11.3.post1`, aligned with upstream `1.11.3`)
- **Vispy**: 2D/3D plotting, camera & coordinates, Mica / maximized window support
- **ECharts**: dynamic charts, time series, combined charts, and View APIs
- **QML Hybrid**: splash / quick windows and a QML FluentWindow
- Extra widgets: sortable table, command bar, tool panel, splitter, color pickers, top navigation, and more

## Install

You can install from **PyPI** or from **local source**.

### Option 1: Install from PyPI

Lite:

```shell
pip install PySide6-Fluent-Widgets-Liber -i https://pypi.org/simple/
```

Full (vispy / numpy / PyOpenGL / scipy / pillow / colorthief, etc.):

```shell
pip install "PySide6-Fluent-Widgets-Liber[full]" -i https://pypi.org/simple/
```

### Option 2: Install from local source

Clone the repository and use a project-root `.venv` (conda is not used):

```shell
git clone -b PySide6 https://github.com/liberalchang/PyQt-Fluent-Widgets.git
cd PyQt-Fluent-Widgets
python -m venv .venv
.venv\Scripts\activate
pip install -U pip
pip install -r requirements.txt
# Editable install (recommended for development)
pip install -e .
# With optional full dependencies:
# pip install -e ".[full]"
```

Or build and install a local wheel:

```shell
pip install -U build wheel
python -m build --sdist --wheel
pip install dist\pyside6_fluent_widgets_liber-*-py3-none-any.whl
# Full extras:
# pip install "dist\pyside6_fluent_widgets_liber-*-py3-none-any.whl[full]"
```

> [!WARNING]
> Do not install `PyQt-Fluent-Widgets`, `PyQt6-Fluent-Widgets`, `PySide2-Fluent-Widgets`, official `PySide6-Fluent-Widgets`, and `PySide6-Fluent-Widgets-Liber` together — they all share the import name `qfluentwidgets`.

## Local development

Use a project-root `.venv` (conda is not used):

```shell
python -m venv .venv
.venv\Scripts\activate
pip install -U pip
pip install -r requirements.txt
pip install -e .
```

## Examples

Official gallery:

```shell
.venv\Scripts\activate
cd examples/gallery
python demo.py
```

Secondary-development demos live under `tests/`. See [`tests/TESTS_SUMMARY.md`](tests/TESTS_SUMMARY.md).

## Documentation

```shell
.venv\Scripts\activate
pip install sphinx sphinx-rtd-theme sphinx-markdown-tables recommonmark
build_docs.bat
# or: python build_docs.py
```

More notes: [`docs/README.md`](docs/README.md). Upstream docs: [qfluentwidgets.com](https://qfluentwidgets.com/).

## Packaging with pip

For day-to-day work prefer editable install: `pip install -e .`. To build sdist / wheel:

```shell
.venv\Scripts\activate
pip install -U build wheel twine
python -m build --sdist --wheel
pip install dist\pyside6_fluent_widgets_liber-*-py3-none-any.whl
```

Full steps (version bump, verify, TestPyPI / PyPI, cleanup): [`docs/build_whl.md`](docs/build_whl.md).

## Preview

| Module | Preview |
| --- | --- |
| Vispy 2D / 3D | ![2D](docs/image/2D绘图场景.png) ![3D](docs/image/3D绘图场景.png) |
| Vispy interactive | ![interactive](docs/image/vispy鼠标交互绘图场景.png) |
| ECharts | ![dynamic](docs/image/echarts图表动态更新示例.png) ![view](docs/image/echarts图表view接口.png) |
| Sortable table | ![table](docs/image/排序表格.png) |
| Acrylic / top nav | ![acrylic](docs/image/亚克力导航窗口示例.png) ![top nav](docs/image/完整顶部导航窗口示例.png) |
| Command bar | ![bar](docs/image/水平垂直命令栏.png) ![dock](docs/image/拖拽停靠命令栏.png) |
| Menu / splitter / tool panel | ![menu](docs/image/菜单栏.png) ![splitter](docs/image/分割器.png) ![panel](docs/image/工具面板.png) |
| Inputs & color | ![label](docs/image/带标签输入框.png) ![slider](docs/image/带提示滑动条.png) ![color](docs/image/颜色选择器.png) |
| QML splash / FluentWindow | ![splash](docs/image/动态效果的qml启动窗口.gif) ![window](docs/image/FluentWindow的qml实现.gif) |

## Issue reporting

For bugs in this fork, email [changxianglong@outlook.com](mailto:changxianglong@outlook.com) with:

- OS information
- Library version (e.g. `1.11.3.post1`)
- Minimal reproducible code
- Steps to reproduce

Or open a GitHub issue: https://github.com/liberalchang/PyQt-Fluent-Widgets/issues

## Repositories

| Role | URL |
| --- | --- |
| This project (maintained) | https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6 |
| Upstream | https://github.com/zhiyiYo/PyQt-Fluent-Widgets/tree/PySide6 |
| Gitee archive (read-only) | https://gitee.com/liberalchang/pyside6-fluent-widgets |

## License

Non-commercial use under [GPLv3](LICENSE). For commercial licensing, see upstream [QFluentWidgets](https://qfluentwidgets.com/price). Upstream copyright belongs to zhiyiYo; secondary development in this repo is maintained by liber.
