# PySide6-Fluent-Widgets-Liber

A secondary development of the **PySide6** branch of [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets), for building Fluent Design desktop UIs quickly. Published under the distribution name `PySide6-Fluent-Widgets-Liber` to distinguish from the official package (the Python import name remains `qfluentwidgets`).

> [!IMPORTANT]
> **This project has moved to GitHub. The Gitee mirror is no longer maintained.**
>
> Active branch: https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6
>
> Documentation site: https://liberalchang.github.io/PyQt-Fluent-Widgets/
>
> Legacy Gitee archive: https://gitee.com/liberalchang/pyside6-fluent-widgets

[简体中文](README.md) | [English](README.en.md) | [Docs](https://liberalchang.github.io/PyQt-Fluent-Widgets/)

## Features

- Extended from the official PySide6 branch (`1.11.3.post5`, released `2026-12-29`, aligned with upstream `1.11.3`), integrating **M10–M17** (stability & governance, startup performance, modular architecture, M13 design system & Theme Designer refactor, M14 data & workspace, M15 engineering visualization, M16 AI conversations 2.0, M17 developer tools & offline delivery)
- **Full 131-control PRO parity**: adds **112** extended Fluent controls (filled/outlined/text/round/glass/lumina buttons, multi-select/tree/font combo boxes, `RangeSlider`, `CodeEdit`/`PinBox`/`TokenLineEdit`, `WaterfallLayout`, `Toast`/`ProgressInfoBar`/`RadialGauge`/`StepProgressBar`, round/line/grid tables & category-card lists, carousels/timeline/pager/filters, image cropper/comparison/magnifier/watermarks/audio waveform, 4 drop pickers, extended setting cards/color pickers, `GuideWindow`/`FluentMainWindow`, etc.), reaching 131 / 131 coverage alongside 10 exact and 9 equivalent controls; **731** top-level exports, base imports remain free of `numpy` / `vispy`
- **Unified Liber Gallery (G1–G5 refactor)**: **13 functional categories** and **294 control-level entries** compatible with all **53 original demos**, dark theme adaptation, search, origin filter, and property editor; prebuilt Windows installer distributed via [GitHub Releases](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post5)
- **Fluent materials & native window chrome**: unified `WindowMaterialController` and surface system supporting `solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast`, resolving widget surfaces by role and state; two-pane M13 Theme Designer with localized catalog, inline editors, 7-action motion preview, draft merge & 3-way conflict handling, and native dark title bar sync APIs
- **Vispy & DrawingView workbench**: 2D/3D plotting, Fluent `DrawingViewWorkbench` (zone tool `Z`, blank canvas, auto-station paths with forward/reverse/bidirectional direction, SVG export), chunked streaming point clouds, surface picking & measurement, camera & coordinates, and interactive drawing canvas
- **ECharts**: dynamic charts, time series, presets, and View manager APIs
- **Chat**: `StreamingChatView` (WebEngine / Markdown / KaTeX), native `ChatConversationView`, and M16 multi-session conversations
- **QML Hybrid**: splash screen and hybrid FluentWindow (auto-registers `resource_qml` with Qt 6.12+ QRhi compatibility)
- **Extra widgets**: sortable table, `FluentDataGrid`, `PropertyGrid`, `FluentForm`, responsive/movable command bar, tool panel, splitters, color pickers, top navigation, drawer window, menu bar, labeled line edit, tooltip slider, and more

See the full widget guide and examples on the [documentation site](https://liberalchang.github.io/PyQt-Fluent-Widgets/) (source in [`docs/site/`](docs/site/)), and release notes in [`CHANGELOG.md`](CHANGELOG.md).

## Download Gallery

Try official, enhanced, and custom widgets (M10–M17, 112 extended Fluent controls, 13 functional categories, 294 control-level entries, and M13 Theme Designer) without setting up Python:

| Channel | Link |
| --- | --- |
| Windows x64 installer (`v1.11.3.post5`) | [PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post5_x64.exe](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post5/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post5_x64.exe) |
| GitHub Release (`v1.11.3.post5`) | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post5 |
| All GitHub Releases | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases |
| PyPI (`1.11.3.post5`) | https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post5/ |

> [!NOTE]
> Prebuilt Windows x64 installers are now distributed via GitHub Releases for each version. You can still build locally with `packaging/build_gallery_installer.py` (see "Building the Gallery Installer" below).

## Install

Starting with `1.11.3.post3`, the widgets package depends on the independently maintained [PySide6-Frameless-Window-Liber](https://github.com/liberalchang/PyQt-Frameless-Window/tree/PySide6) `0.8.2.post1` (published on PyPI, Python import name `qframelesswindow_liber`). Keep both repositories and distributions in pairs; the widgets import remains `qfluentwidgets`.

### Option 1: Install from PyPI

Latest release: [`1.11.3.post5`](https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post5/) ([PyPI project page](https://pypi.org/project/PySide6-Fluent-Widgets-Liber/)).

Lite (basic controls do not require `numpy`; 3D data components use `numpy`, and compressed PCD additionally uses optional `open3d`):

```shell
pip install PySide6-Fluent-Widgets-Liber==1.11.3.post5 -i https://pypi.org/simple/
# Or install the latest version:
# pip install PySide6-Fluent-Widgets-Liber -i https://pypi.org/simple/
```

Full (vispy / numpy / PyOpenGL / scipy / pillow / colorthief, etc.):

```shell
pip install "PySide6-Fluent-Widgets-Liber[full]==1.11.3.post5" -i https://pypi.org/simple/
```

### Option 2: Install from local source

Keep the two PySide6 checkouts side by side. Use the widget repository’s virtual environment. Install the matching window package locally before resolving requirements. Skip cloning for existing checkouts.

```shell
git clone -b PySide6 --single-branch https://github.com/liberalchang/PyQt-Frameless-Window.git
git clone -b PySide6 --single-branch https://github.com/liberalchang/PyQt-Fluent-Widgets.git
cd PyQt-Fluent-Widgets
python -m venv .venv
.venv\Scripts\activate
python -m pip install -U pip
python -m pip install -e ../PyQt-Frameless-Window
python -m pip install -r requirements.txt
# Editable install (recommended for development)
pip install -e .
# With optional full dependencies:
# pip install -e ".[full]"
```

Or build and install a local wheel (Windows PowerShell does not expand `*` for `pip`, so resolve the exact wheel path first):

```powershell
pip install -U build wheel
python -m build --wheel --outdir ./dist ../PyQt-Frameless-Window
python -m build --sdist --wheel
$whl = (Get-Item dist\pyside6_fluent_widgets_liber-1.11.3.post5-py3-none-any.whl).FullName
python -m pip install --find-links ./dist $whl
# Add numpy for 3D data components, or full extras:
# pip install "${whl}[full]"
```

> [!WARNING]
> Do not install `PyQt-Fluent-Widgets`, `PyQt6-Fluent-Widgets`, `PySide2-Fluent-Widgets`, official `PySide6-Fluent-Widgets`, and `PySide6-Fluent-Widgets-Liber` together — they all share the import name `qfluentwidgets`.

## Local development

For direct window imports, replace `qframelesswindow` with `qframelesswindow_liber`, including submodules. Do not mix class identities from the two distributions. See the [Fluent material plan](docs/设计文档/Fluent窗口材质与控件适配架构方案.md).

```shell
python -m pip check
python -c "import qframelesswindow_liber as fw, qfluentwidgets as ui; print(fw.__file__, ui.__file__)"
```

## Examples

The unified desktop Gallery lives in `examples/liber_gallery` (with G1–G5 navigation refactor and full dark theme adaptation). It organizes widgets into **13 functional categories** at the top-left with a **sibling control list** below, a persistent search box, origin filter (`ALL` / Official / Enhanced / Custom), reset action, and a right-hand detail pane (live demo, copyable code, API & notes, and property editor). It preserves compatibility with all **53 original demos** (17 official, 5 enhanced, 31 custom) alongside **294 control-level entries**, keyboard navigation (`Ctrl+K`, `Esc`, `Tab`, arrow keys, `Enter`), live light/dark theme, accent color, three densities, reduced motion, and the header "Theme Designer" button. See [`docs/设计文档/Liber Gallery 使用指南.md`](docs/设计文档/Liber%20Gallery%20使用指南.md) for full details on navigation, compatible APIs, M14–M16 entries, and packaging checks (`--smoke-report`, `--smoke-items`, `--smoke-items-only`).

Run from the repository root (Windows PowerShell; use `python` directly when `.venv` is activated):

```powershell
.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py
# or
.\.venv\Scripts\python.exe -B -m examples.liber_gallery
```

The legacy entry `examples/gallery/demo.py` now forwards to the unified Gallery by default:

```powershell
.\.venv\Scripts\python.exe -B examples\gallery\demo.py
# Original upstream Gallery remains available via:
.\.venv\Scripts\python.exe -B examples\gallery\demo.py --legacy
```

Milestone combined demos (run from the repository root):

| Demo | Command | Contents |
|---|---|---|
| M3 Status & input | `.\.venv\Scripts\python.exe -B examples\widgets\status_input_demo.py` | StateView, inputs and path picker |
| M4 Data & forms | `.\.venv\Scripts\python.exe -B examples\widgets\data_form_demo.py` | File manager combination (grid, properties, form) |
| M5 Professional layout | `.\.venv\Scripts\python.exe -B examples\layout\professional_layout_demo.py` | Adaptive layouts, list-details, docking |
| M6 Commands | `.\.venv\Scripts\python.exe -B examples\widgets\command_system_demo.py` | Command manager, palette and command bar |
| M7 Engineering visualization | `.\.venv\Scripts\python.exe -B examples\vispy\m7_scene_viewer_demo.py` | 3D viewer (layers, views, measurement, properties) |
| M8 AI assistant | `.\.venv\Scripts\python.exe -B examples\widgets\ai_assistant_demo.py` | Mock streaming, tool calls, diff, approval, citations |
| M9 Unified Gallery | `.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py` | 13 functional categories, control-level nav (53 legacy demos: 17 official + 5 enhanced + 31 custom) |
| M14 Workspace & data | `.\.venv\Scripts\python.exe -B -m examples.workspace.m14_workspace_demo` / `examples\data_workspace\m14_data_workspace_demo.py` | Multi-doc snapshots, async paging, filter builder, frozen columns |
| M15 3D stream/project/pick | `.\.venv\Scripts\python.exe -B examples\vispy\m15_stream_demo.py` / `m15_project_demo.py` / `m15_surface_pick_demo.py` | Streaming PCD, scene projects, OBJ/XYZ/LAS, surface picking |
| M16 AI conversations 2.0 | `.\.venv\Scripts\python.exe -B examples\widgets\m16_conversations_demo.py` | Multi-session event stream, virtual message list, offline replay |

> [!NOTE]
> Real 3D rendering requires the full extras (`pip install -e ".[full]"`, including vispy; compressed PCD additionally needs optional `open3d`), and the Charts page requires QtWebEngine (PySide6-Addons). Missing optional dependencies show graceful fallback notices while the rest of the Gallery stays usable.
>
> Prebuilt Windows x64 Gallery installers (`PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post4_x64.exe`, merging official, enhanced, and custom demos) are distributed via [GitHub Releases](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post4); see "Download Gallery" above, or "Building the Gallery Installer" below to build locally.

Automated secondary-development tests live under `tests/`; see [`tests/TESTS_SUMMARY.md`](tests/TESTS_SUMMARY.md).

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
pip install $wheels[0].FullName
# Add numpy for 3D data components, or full extras: pip install "$($wheels[0].FullName)[full]"
```

Full steps (version bump, verify, TestPyPI / PyPI, cleanup): [`docs/build_whl.md`](docs/build_whl.md).

## Building the Gallery Installer (Windows x64)

The unified desktop Gallery (13 functional categories, 179 control-level entries, compatible with 53 legacy demos) is distributed as a prebuilt Windows x64 installer via [GitHub Releases](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post4) ([direct download `PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post4_x64.exe`](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post4/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post4_x64.exe)). You can also build it locally with Nuitka and Inno Setup 6. All build artifacts go to `build/gallery_installer/` inside the repository by default; this directory is ignored by `.gitignore` and is never committed or pushed to the remote:

```powershell
# Preview Nuitka and Inno Setup commands
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --dry-run

# Build standalone executable and installer (requires Nuitka, MSVC, and Inno Setup 6)
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --mode prod --installer full

# Rebuild only the installer from an existing dist directory
.\.venv\Scripts\python.exe -B packaging\build_gallery_installer.py --installer-only --output-dir <build_dir>
```

Packaging files live under [`packaging/`](packaging/). Prebuilt installers are distributed via [GitHub Releases](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases) (no build artifacts are committed to git).

## Issue reporting

For bugs in this fork, email [changxianglong@outlook.com](mailto:changxianglong@outlook.com) with:

- OS information
- Library version (e.g. `1.11.3.post4`)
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
