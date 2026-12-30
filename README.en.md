# PySide6-Fluent-Widgets-Liber

A secondary development of the **PySide6** branch of [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets) for building modern Fluent Design desktop UIs. Published as `PySide6-Fluent-Widgets-Liber` (the Python import name remains `qfluentwidgets`), paired with the companion frameless window library [PyQt-Frameless-Window](https://github.com/liberalchang/PyQt-Frameless-Window) (`PySide6-Frameless-Window-Liber`, import name `qframelesswindow_liber`).

[简体中文](README.md) | [English](README.en.md) | [Docs](https://liberalchang.github.io/PyQt-Fluent-Widgets/) | [Changelog](CHANGELOG.md)

> [!IMPORTANT]
> Active development has moved to GitHub (`PySide6` branch). The legacy Gitee mirror is read-only and no longer maintained.

## Preview

Live **Liber Gallery** screenshots on Windows 11 across window materials and themes:

| Mica · Light | Mica Alt · Dark |
| --- | --- |
| ![Liber Gallery Mica Light](docs/image/liber_gallery_mica_light.png) | ![Liber Gallery Mica Alt Dark](docs/image/liber_gallery_mica_alt_dark.png) |

| Acrylic · Light | Acrylic · Dark |
| --- | --- |
| ![Liber Gallery Acrylic Light](docs/image/liber_gallery_acrylic_light.png) | ![Liber Gallery Acrylic Dark](docs/image/liber_gallery_acrylic_dark.png) |

## Key Features

- **Comprehensive Fluent Widget Set**: Extended from upstream PySide6 `1.11.3` (current version `1.11.3.post6`), covering buttons, inputs, navigation, feedback, tables, layouts, date/time, and media controls; top-level exports use lazy loading so basic imports avoid preloading optional heavy dependencies (`numpy`, `vispy`, `PIL`, `QtWebEngine`, etc.)
- **Unified Window Materials & Theming**: Supports `Solid`, `Mica`, `Mica Alt`, `Acrylic`, and high-contrast modes, with light/dark & accent switching, three UI densities, a built-in Theme Designer, and native Windows dark title bar sync
- **Unified Liber Gallery**: **13 functional categories** and **294 control-level entries** with live search, origin filtering, interactive property editing, code snippets, and live theme/material preview
- **Domain & Professional Components**: Explicit subpackages for data workspaces (paged tables, remote searchable selectors, async form wizard), multi-document docking workspaces, Vispy 2D/3D engineering visualization & `DrawingView`, ECharts, multi-session AI chat workspaces, and QML Hybrid windows

See the [online documentation](https://liberalchang.github.io/PyQt-Fluent-Widgets/) (source in [`docs/site/`](docs/site/)) for full widget guides and import rules.

## Download Gallery

Try all controls and window materials on Windows x64 without setting up Python:

| Channel | Link |
| --- | --- |
| Windows x64 Installer (`v1.11.3.post6`) | [PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post6_x64.exe](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post6/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post6_x64.exe) |
| GitHub Releases | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases |
| PyPI Project | https://pypi.org/project/PySide6-Fluent-Widgets-Liber/ |

## Installation

Requirements: `Python >= 3.9`, `PySide6 >= 6.5.0`, `PySide6-Frameless-Window-Liber >= 0.8.2.post1,<0.9.0`, `darkdetect`.

### Option 1: Install from PyPI

Lite (basic widgets do not require `numpy`):

```shell
pip install PySide6-Fluent-Widgets-Liber==1.11.3.post6 -i https://pypi.org/simple/
```

Full (includes optional `vispy`, `numpy`, `PyOpenGL`, `scipy`, `pillow`, `colorthief`, `PySide6-Addons`, etc.):

```shell
pip install "PySide6-Fluent-Widgets-Liber[full]==1.11.3.post6" -i https://pypi.org/simple/
```

### Option 2: Install from Local Source

Clone both repositories side by side and install in editable mode inside the widget repo's `.venv`:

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
# With optional full dependencies:
# pip install -e ".[full]"
```

> [!WARNING]
> Do not install this package alongside official `PySide6-Fluent-Widgets` (or `PyQt-Fluent-Widgets` / `PyQt6-Fluent-Widgets` / `PySide2-Fluent-Widgets`) in the same environment, as they all share the `qfluentwidgets` import name. When migrating from upstream, run `pip uninstall -y PySideSix-Frameless-Window` first.

## Run Examples

Launch **Liber Gallery** to browse and interactively test all widgets, the Theme Designer, and window materials (**13 functional categories**, **294 control-level entries**):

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

Open an issue on [GitHub Issues](https://github.com/liberalchang/PyQt-Fluent-Widgets/issues) or email [changxianglong@outlook.com](mailto:changxianglong@outlook.com) with your OS, library version, minimal reproducer, and steps to reproduce.

## Repositories

| Role | URL |
| --- | --- |
| Widgets Library (maintained) | https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6 |
| Companion Frameless Window (maintained) | https://github.com/liberalchang/PyQt-Frameless-Window/tree/PySide6 |
| Upstream | https://github.com/zhiyiYo/PyQt-Fluent-Widgets/tree/PySide6 |
| Gitee Archive (read-only) | https://gitee.com/liberalchang/pyside6-fluent-widgets |

## License

Non-commercial use under [GPLv3](LICENSE). For commercial licensing, see upstream [QFluentWidgets](https://qfluentwidgets.com/price). Upstream copyright belongs to zhiyiYo; secondary development in this repository is maintained by liber.
