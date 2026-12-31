# PySide6-Fluent-Kit

[![PyPI version](https://img.shields.io/pypi/v/PySide6-Fluent-Kit.svg?cacheSeconds=3600&v=2.1.2)](https://pypi.org/project/PySide6-Fluent-Kit/)
[![PyPI downloads](https://img.shields.io/pypi/dm/PySide6-Fluent-Kit.svg?cacheSeconds=3600)](https://pypi.org/project/PySide6-Fluent-Kit/)
[![GitHub release](https://img.shields.io/github/v/release/liberalchang/PySide6-Fluent-Kit?cacheSeconds=3600&v=2.1.2)](https://github.com/liberalchang/PySide6-Fluent-Kit/releases)
[![Docs](https://img.shields.io/badge/docs-online-1bc7d4)](https://liberalchang.github.io/PySide6-Fluent-Kit/)
[![License](https://img.shields.io/badge/license-GPLv3-blue.svg)](LICENSE)

A modern **Fluent Design / WinUI 3 style** widget library for **PySide6 (Qt 6)** desktop applications and a complete **PySide6 Fluent Widgets / Fluent UI** library, serving as an independent alternative to `PySide6-Fluent-Widgets` (`qfluentwidgets`) that can safely coexist with upstream; it includes native Windows 11 Mica, Mica Alt and Acrylic window materials and frameless windows. Published on PyPI as `PySide6-Fluent-Kit` with the Python import package `fluentkit`, paired with [PySide6-Frameless-Kit](https://github.com/liberalchang/PySide6-Frameless-Kit) (import name `framelesskit`).

[简体中文](README.md) | [English](README.en.md) | [Docs (English)](https://liberalchang.github.io/PySide6-Fluent-Kit/en/) | [Docs (中文)](https://liberalchang.github.io/PySide6-Fluent-Kit/) | [llms.txt](https://liberalchang.github.io/PySide6-Fluent-Kit/llms.txt) | [Changelog](CHANGELOG.md)

## Preview

Live **Liber Gallery** screenshots on Windows 11 across window materials and themes:

| Mica · Light | Mica Alt · Dark |
| --- | --- |
| ![Liber Gallery Mica Light](docs/image/liber_gallery_mica_light.png) | ![Liber Gallery Mica Alt Dark](docs/image/liber_gallery_mica_alt_dark.png) |

| Acrylic · Light | Acrylic · Dark |
| --- | --- |
| ![Liber Gallery Acrylic Light](docs/image/liber_gallery_acrylic_light.png) | ![Liber Gallery Acrylic Dark](docs/image/liber_gallery_acrylic_dark.png) |

## Key Features

- **Comprehensive Fluent Widget Set**: Covers buttons, inputs, navigation, feedback, tables, layouts, date/time, and media controls; top-level exports use lazy loading so basic imports avoid preloading optional heavy dependencies (`numpy`, `vispy`, `PIL`, `QtWebEngine`, etc.)
- **Unified Window Materials & Theming**: Supports `Solid`, `Mica`, `Mica Alt`, `Acrylic`, and high-contrast modes, with light/dark & accent switching, three UI densities, a built-in Theme Designer, and native Windows dark title bar sync
- **Adaptive Window Navigation (opt-in)**: `FluentWindow` / `SplitFluentWindow` / `FilledFluentWindow` / `FilledSplitFluentWindow` accept `autoExpandWidth`, `autoResizeNavigation`, and `autoDetectContentMinimumWidth` constructor options to compute the expanded navigation width from item labels and expand or collapse automatically during window resize with content minimum-width awareness and hysteresis
- **Unified Liber Gallery**: **13 functional categories** and **294 control-level entries** with live search, origin filtering, interactive property editing, code snippets, and live theme/material preview, plus adaptive sidebar width and content minimum-width demos
- **Domain & Professional Components**: Explicit subpackages for data workspaces (paged tables, remote searchable selectors, async form wizard), multi-document docking workspaces, Vispy 2D/3D engineering visualization & `DrawingView`, ECharts, multi-session AI chat workspaces, and QML Hybrid windows

See the [online documentation](https://liberalchang.github.io/PySide6-Fluent-Kit/) (source in [`docs/site/`](docs/site/)) for full widget guides and import rules.

## Quick Start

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

## Gallery App

Check GitHub Releases for any published prebuilt installer assets, or launch **Liber Gallery** directly from local source:

| Channel | Link / Command |
| --- | --- |
| GitHub Releases | https://github.com/liberalchang/PySide6-Fluent-Kit/releases |
| PyPI Project (current version `2.1.2`) | https://pypi.org/project/PySide6-Fluent-Kit/ |
| Run locally from source | `.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py` |
| Build installer locally | `.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --mode prod --installer full` |

## Installation

Requirements: `Python >= 3.9`, `PySide6 >= 6.5.0`, `PySide6-Frameless-Kit==1.0.2`, `darkdetect`.

### Option 1: Install from PyPI

Lite (basic widgets do not require `numpy`):

```shell
pip install PySide6-Fluent-Kit==2.1.2
```

Full (includes optional `vispy`, `numpy`, `PyOpenGL`, `scipy`, `pillow`, `colorthief`, `PySide6-Addons`, etc.):

```shell
pip install "PySide6-Fluent-Kit[full]==2.1.2"
```

### Option 2: Install from Local Source

Clone both repositories side by side and install in editable mode inside the widget repo's `.venv`:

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
# With optional full dependencies:
# pip install -e ".[full]"
```

> [!TIP]
> Starting from the clean baseline `2.0.1` (paired with `PySide6-Frameless-Kit==1.0.1`), this package uses the independent import namespace `fluentkit` (`framelesskit` for the window package) with no legacy compatibility shim, so it can coexist safely with upstream `PySide6-Fluent-Widgets` (`qfluentwidgets`) in the same virtual environment.
> If you previously installed the polluted first releases `2.0.0` / `1.0.0`, run `pip uninstall -y PySide6-Fluent-Kit PySide6-Frameless-Kit` and install `2.1.2` + `1.0.2`; if upstream `PySide6-Fluent-Widgets` shares the same environment, reinstall it afterwards (`pip install --force-reinstall PySide6-Fluent-Widgets`) to restore any overwritten files.
> **Legacy config notice**: Starting from `2.0.2`, `QConfig` automatically migrates legacy `QFluentWidgets` keys to `FluentKit` (new group keys take priority) and writes `<config>.legacy-backup` before the first `save()`. If you are still on `2.0.1`, manually back up your config file before running and migrate the top-level `QFluentWidgets` group to `FluentKit`. See the [Upgrade Guide](docs/设计文档/升级指南.md).

## Run Examples

Launch **Liber Gallery** to browse and interactively test all widgets, the Theme Designer, and window materials:

```powershell
.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py
# Or run as a module:
.\.venv\Scripts\python.exe -B -m examples.liber_gallery
```

> [!NOTE]
> 3D visualization pages require the full extras (`pip install -e ".[full]"`, plus optional `open3d` for compressed PCD), and chart/streaming chat pages require `PySide6-Addons` (QtWebEngine). Missing optional dependencies fall back gracefully with guidance.

## Packaging & Build

- **Python Packages (wheel / sdist)**: See [`docs/build_whl.md`](docs/build_whl.md).
- **Windows Gallery Installer**: Build locally with Nuitka + Inno Setup 6 (scripts in [`packaging/`](packaging/)):

```powershell
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --dry-run
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --mode prod --installer full
```

## Issue Reporting

Open an issue on [GitHub Issues](https://github.com/liberalchang/PySide6-Fluent-Kit/issues) or email [changxianglong@outlook.com](mailto:changxianglong@outlook.com) with your OS, library version, minimal reproducer, and steps to reproduce.

## Repositories

| Role | URL |
| --- | --- |
| Widgets Library | https://github.com/liberalchang/PySide6-Fluent-Kit |
| Companion Frameless Window | https://github.com/liberalchang/PySide6-Frameless-Kit |
| Documentation | https://liberalchang.github.io/PySide6-Fluent-Kit/ |

## License

Non-commercial use under [GPLv3](LICENSE). Maintained by liber.

Originally derived from [zhiyiYo/PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets) (GPLv3).
