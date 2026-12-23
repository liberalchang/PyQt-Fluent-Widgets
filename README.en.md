# PySide6-Fluent-Widgets-Liber

A secondary development of the **PySide6** branch of [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets), for building Fluent Design desktop UIs quickly. Published under the distribution name `PySide6-Fluent-Widgets-Liber` to distinguish from the official package (the Python import name remains `qfluentwidgets`).

> [!IMPORTANT]
> **This project has moved to GitHub. The Gitee mirror is no longer maintained.**
>
> Active branch: https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6
>
> Docs site URL (live after merging to `PySide6` and enabling GitHub Pages Actions): https://liberalchang.github.io/PyQt-Fluent-Widgets/
>
> Legacy Gitee archive: https://gitee.com/liberalchang/pyside6-fluent-widgets

[简体中文](README.md) | [English](README.en.md) | [Docs (pending deploy)](https://liberalchang.github.io/PyQt-Fluent-Widgets/)

## Features

- Extended from the official PySide6 branch (`1.11.3.post1`, aligned with upstream `1.11.3`)
- **Vispy**: 2D/3D plotting, camera & coordinates, and interactive drawing canvas
- **ECharts**: dynamic charts, time series, presets, and View manager APIs
- **Chat**: `StreamingChatView` (WebEngine / Markdown / KaTeX) and native `ChatConversationView`
- **QML Hybrid**: splash screen and hybrid FluentWindow
- **Extra widgets**: sortable table, responsive/movable command bar, tool panel, splitters, color pickers, top navigation, drawer window, menu bar, labeled line edit, tooltip slider, and more

See the full widget guide and examples in [`docs/site/`](docs/site/) (hosted at [liberalchang.github.io/PyQt-Fluent-Widgets](https://liberalchang.github.io/PyQt-Fluent-Widgets/) once GitHub Pages is enabled).

## Install

You can install from **PyPI** or from **local source**.

### Option 1: Install from PyPI

Lite (`1.11.3.post1` imports `components.vispy` at top level, so a clean environment also needs `numpy`):

```shell
pip install PySide6-Fluent-Widgets-Liber numpy -i https://pypi.org/simple/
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

Or build and install a local wheel (Windows PowerShell does not expand `*` for `pip`, so resolve the exact wheel path first):

```powershell
pip install -U build wheel
python -m build --sdist --wheel
$whl = (Get-Item dist\pyside6_fluent_widgets_liber-1.11.3.post1-py3-none-any.whl).FullName
pip install $whl numpy
# Full extras:
# pip install "${whl}[full]"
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

```powershell
.venv\Scripts\activate
pip install -U build wheel twine
python -m build --sdist --wheel
$wheels = @(Get-ChildItem dist\pyside6_fluent_widgets_liber-*-py3-none-any.whl)
if ($wheels.Count -ne 1) { throw "Expected a unique wheel, found $($wheels.Count); clean dist\ and retry" }
pip install $wheels[0].FullName numpy
```

Full steps (version bump, verify, TestPyPI / PyPI, cleanup): [`docs/build_whl.md`](docs/build_whl.md).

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
