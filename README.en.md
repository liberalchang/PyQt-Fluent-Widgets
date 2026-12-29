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

- Extended from the official PySide6 branch, version `1.11.3.post6` (aligned with upstream `1.11.3`), integrating **M10–M29**: stability and lifecycle fixes, lazy imports and performance governance, accessibility and adaptive layouts, module splits and typing governance, reusable business compositions, and release checks
- **Full 131-control PRO parity**: includes **112** extended Fluent controls (filled/outlined/text/round/glass/lumina buttons, multi-select/tree/font combo boxes, `RangeSlider`, `CodeEdit`/`PinBox`/`TokenLineEdit`, `WaterfallLayout`, `Toast`/`ProgressInfoBar`/`RadialGauge`/`StepProgressBar`, round/line/grid tables & category-card lists, carousels/timeline/pager/filters, image cropper/comparison/magnifier/watermarks/audio waveform, 4 drop pickers, extended setting cards/color pickers, `GuideWindow`/`FluentMainWindow`, etc.), reaching 131 / 131 coverage alongside 10 exact and 9 equivalent controls; **731** top-level exports, and base imports avoid preloading `numpy` / `scipy` / `PIL` / `colorthief` / `vispy` / `OpenGL` / `open3d` / `QtWebEngineWidgets`
- **Stability, performance & accessibility (M18–M20 / M24–M26)**: fixes `destroyed` teardown callback safety, combo-box identity and model sync, two-phase optimistic-locking undo, and import error recovery; enables PEP 562 lazy exports, shared `RoundMenu` bulk layout, and cancellable async 100k-row filtering; aligns 25 P1 controls with design tokens, three densities, contrast, and bilingual accessibility, plus narrow-width `RoundTabBar`/workflow adaptation and live `LocaleChange` labels
- **M28 business compositions (`qfluentwidgets.components.data_workspace`)**: lazily exported **`RemoteSearchSelector`** (`RemoteSingleSelector` / `RemoteMultiSelector`, business-ID fidelity, cross-page selection, invalid-item cleanup, dense selected popup, bounded scan) and **`AsyncFormWizard`** (sync+async validation, pre-submit validation, draft snapshot restore, cancel re-entry, idempotent retry); see the [M28 guide](docs/设计文档/M28常用业务组合使用与键盘操作指南.md)
- **Unified Liber Gallery (G1–G5 refactor)**: **13 functional categories** and **294 control-level entries** compatible with all **53 original demos**, with dark theme adaptation, search, origin filter, property editor, and on-demand M28 launchers
- **Fluent materials, visualization & AI / Hybrid**: unified `WindowMaterialController` and surface system (`solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast`), two-pane M13 Theme Designer and native dark title bar sync APIs; Vispy / `DrawingViewWorkbench`, ECharts, `StreamingChatView` / multi-session conversations, and QML Hybrid windows

See the full widget guide on the [documentation site](https://liberalchang.github.io/PyQt-Fluent-Widgets/) (source in [`docs/site/`](docs/site/)), release notes in [`CHANGELOG.md`](CHANGELOG.md), and benchmark details, supported scope, and manual verification boundaries in the [compatibility matrix](docs/设计文档/M17长期支持与兼容矩阵.md) and milestone acceptance records.

## Download Gallery

Try official, enhanced, and custom widgets without setting up Python (13 functional categories, 294 control-level entries, 53 original demos, M13 Theme Designer, and M28 workflow launchers):

| Channel | Link |
| --- | --- |
| Windows x64 installer (`v1.11.3.post6`) | [PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post6_x64.exe](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post6/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post6_x64.exe) |
| GitHub Release (`v1.11.3.post6`) | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post6 |
| All GitHub Releases | https://github.com/liberalchang/PyQt-Fluent-Widgets/releases |
| PyPI project | https://pypi.org/project/PySide6-Fluent-Widgets-Liber/ |

> [!NOTE]
> Verify installer and package checksums against `SHA256SUMS.txt` on the corresponding release. You can also build the Windows x64 installer locally with `packaging/build_gallery_installer.py` (see "Building the Gallery Installer" below).

## Install

Requirements (`setup.py`): `python_requires=">=3.9"`, `PySide6>=6.5.0`, `PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0` (Python import name `qframelesswindow_liber`), and `darkdetect`. The widgets import name remains `qfluentwidgets`.

### Option 1: Install from PyPI

If your package index does not list `1.11.3.post6` yet, download the [release wheel](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post6/pyside6_fluent_widgets_liber-1.11.3.post6-py3-none-any.whl) and install it with `python -m pip install ./pyside6_fluent_widgets_liber-1.11.3.post6-py3-none-any.whl`.

Lite (basic controls do not require `numpy`; 3D data components use `numpy`, and compressed PCD additionally uses optional `open3d`):

```shell
pip install PySide6-Fluent-Widgets-Liber==1.11.3.post6 -i https://pypi.org/simple/
```

Full (`vispy` / `numpy` / `PyOpenGL` / `scipy` / `pillow` / `colorthief` / `PySide6-Addons`, etc.):

```shell
pip install "PySide6-Fluent-Widgets-Liber[full]==1.11.3.post6" -i https://pypi.org/simple/
```

### Option 2: Install from local source

Keep the two PySide6 checkouts side by side. Use the widget repository's virtual environment. Install the matching window package locally before resolving requirements. Skip cloning for existing checkouts.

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
$whl = (Get-Item dist\pyside6_fluent_widgets_liber-1.11.3.post6-py3-none-any.whl).FullName
python -m pip install --find-links ./dist $whl
# Add numpy for 3D data components, or full extras:
# pip install "${whl}[full]"
```

> [!WARNING]
> Do not install `PyQt-Fluent-Widgets`, `PyQt6-Fluent-Widgets`, `PySide2-Fluent-Widgets`, official `PySide6-Fluent-Widgets`, and `PySide6-Fluent-Widgets-Liber` together — they all share the import name `qfluentwidgets`. When migrating from upstream, run `pip uninstall -y PySideSix-Frameless-Window` first.

For upgrade checks, offline wheelhouse setup, or rollback to historical release `v1.11.3.post5`, see [`docs/设计文档/升级指南.md`](docs/设计文档/升级指南.md).

## Local development

For direct window imports, replace `qframelesswindow` with `qframelesswindow_liber`, including submodules. Do not mix class identities from the two distributions. See the [Fluent material plan](docs/设计文档/Fluent窗口材质与控件适配架构方案.md).

```shell
python -m pip check
python -c "import qframelesswindow_liber as fw, qfluentwidgets as ui; print(fw.__file__, ui.__file__)"
```

## Examples

### Unified Liber Gallery

`examples/liber_gallery` organizes widgets into **13 functional categories** and **294 control-level entries**, compatible with all **53 original demos** (17 official, 5 enhanced, 31 custom), with search, origin filter, property editor, light/dark themes, three densities, reduced motion, and the header "Theme Designer" button. See [`docs/设计文档/Liber Gallery 使用指南.md`](docs/设计文档/Liber%20Gallery%20使用指南.md) for navigation and compatible APIs.

```powershell
.\.venv\Scripts\python.exe -B examples\liber_gallery\main.py
# or
.\.venv\Scripts\python.exe -B -m examples.liber_gallery
# Legacy entry forwards to unified Gallery by default (--legacy opens upstream):
.\.venv\Scripts\python.exe -B examples\gallery\demo.py
```

### Try M28 business compositions

Both M28 compositions are lazily exported from `qfluentwidgets.components.data_workspace`:

```python
from qfluentwidgets.components.data_workspace import (
    AsyncFormWizard,
    Deterministic100kRemoteOptionSource,
    RemoteMultiSelector,
    RemoteSingleSelector,
)
```

Launch either standalone demo directly:

```powershell
# Searchable remote single/multi selector (100k paging, business-ID fidelity, dense popup, invalid-item cleanup)
.\.venv\Scripts\python.exe -B examples\app_workflows\remote_selector_app.py

# Async form wizard (sync+async & pre-submit validation, draft snapshots, cancel re-entry, idempotent retry)
.\.venv\Scripts\python.exe -B examples\app_workflows\async_form_wizard_app.py
```

You can also open both demos on demand from **M14 Paged Data Workspace (`分页数据工作区 (M14)`)** inside Liber Gallery. See the [`M28 guide`](docs/设计文档/M28常用业务组合使用与键盘操作指南.md) for APIs and keyboard shortcuts.

### Other combined demos

| Demo | Command | Contents |
|---|---|---|
| M3 Status & input | `.\.venv\Scripts\python.exe -B examples\widgets\status_input_demo.py` | StateView, inputs and path picker |
| M4 Data & forms | `.\.venv\Scripts\python.exe -B examples\widgets\data_form_demo.py` | File manager combination (grid, properties, form) |
| M5 Professional layout | `.\.venv\Scripts\python.exe -B examples\layout\professional_layout_demo.py` | Adaptive layouts, list-details, docking |
| M6 Commands | `.\.venv\Scripts\python.exe -B examples\widgets\command_system_demo.py` | Command manager, palette and command bar |
| M7 Engineering visualization | `.\.venv\Scripts\python.exe -B examples\vispy\m7_scene_viewer_demo.py` | 3D viewer (layers, views, measurement, properties) |
| M8 AI assistant | `.\.venv\Scripts\python.exe -B examples\widgets\ai_assistant_demo.py` | Mock streaming, tool calls, diff, approval, citations |
| M13 Theme Designer | `.\.venv\Scripts\python.exe -B examples\layout\theme_designer_demo.py` | Two-pane Theme Designer, token edits, motion preview |
| M14 Workspace & data | `.\.venv\Scripts\python.exe -B -m examples.workspace.m14_workspace_demo` / `examples\data_workspace\m14_data_workspace_demo.py` | Multi-doc snapshots, async paging, filter builder, frozen columns |
| M15 3D stream/project/pick | `.\.venv\Scripts\python.exe -B examples\vispy\m15_stream_demo.py` / `m15_project_demo.py` / `m15_surface_pick_demo.py` | Streaming PCD, scene projects, OBJ/XYZ/LAS, surface picking |
| M16 AI conversations 2.0 | `.\.venv\Scripts\python.exe -B examples\widgets\m16_conversations_demo.py` | Multi-session event stream, virtual message list, offline replay |
| M22 Composite workflows | `.\.venv\Scripts\python.exe -B examples\app_workflows\filter_batch_edit_app.py` / `drop_import_pipeline_app.py` | 100k-row filter/batch edit/conflict recovery & drop-import pipeline |

> [!NOTE]
> Real 3D rendering requires the full extras (`pip install -e ".[full]"`, including `vispy`; compressed PCD additionally needs optional `open3d`), and the Charts page requires QtWebEngine (`PySide6-Addons`). Missing optional dependencies show graceful fallback notices. See the [`M17 compatibility matrix`](docs/设计文档/M17长期支持与兼容矩阵.md) for tested OS/Python/PySide6 scope and manual check boundaries.

Automated tests are listed in [`tests/TESTS_SUMMARY.md`](tests/TESTS_SUMMARY.md).

## Documentation

```shell
.venv\Scripts\activate
pip install sphinx sphinx-rtd-theme sphinx-markdown-tables recommonmark
build_docs.bat
# or: python build_docs.py
```

More notes: [`docs/README.md`](docs/README.md). Upstream docs: [qfluentwidgets.com](https://qfluentwidgets.com/). Key Chinese engineering guides:

- Upgrade, rollback & offline install: [`docs/设计文档/升级指南.md`](docs/设计文档/升级指南.md)
- LTS & compatibility matrix: [`docs/设计文档/M17长期支持与兼容矩阵.md`](docs/设计文档/M17长期支持与兼容矩阵.md)
- M28 business compositions & keyboard guide: [`docs/设计文档/M28常用业务组合使用与键盘操作指南.md`](docs/设计文档/M28常用业务组合使用与键盘操作指南.md)
- Screen-reader & keyboard manual script: [`docs/设计文档/读屏与键盘手工验收脚本.md`](docs/设计文档/读屏与键盘手工验收脚本.md)
- M10–M17 index & integration: [`docs/设计文档/M10-M17/README.md`](docs/设计文档/M10-M17/README.md), [`M10–M17 integration record`](docs/设计文档/M10-M17集成验收记录.md)
- M18–M29 records: [M18](docs/设计文档/M18稳定性与正确性验收记录.md) · [M19](docs/设计文档/M19性能优化验收记录.md) · [M20](docs/设计文档/M20视觉键盘与无障碍验收记录.md) · [M21](docs/设计文档/M21API与持续集成验收记录.md) · [M22](docs/设计文档/M22应用级组合验收记录.md) · [M23](docs/设计文档/M23兼容与发布验证验收记录.md) · [M24](docs/设计文档/M24数据正确性与异常恢复验收记录.md) · [M25](docs/设计文档/M25菜单与查询性能验收记录.md) · [M26](docs/设计文档/M26页面适配与无障碍验收记录.md) · [M27](docs/设计文档/M27模块边界与API治理验收记录.md) · [M28](docs/设计文档/M28常用业务组合验收记录.md) · [M29](docs/设计文档/M29发布与长期支持验收记录.md)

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

Full steps (version bump, verification, TestPyPI / PyPI, cleanup): [`docs/build_whl.md`](docs/build_whl.md).

## Building the Gallery Installer (Windows x64)

Prebuilt Windows x64 installers are distributed via [GitHub Releases (`v1.11.3.post6`)](https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post6). You can also build locally with Nuitka and Inno Setup 6. Build artifacts go to `build/gallery_installer/` inside the repository by default (ignored by `.gitignore`):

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
- Library version (e.g. `1.11.3.post6`)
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
