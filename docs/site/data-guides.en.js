window.DOCS_GUIDES_EN = [
  {
    id: 'about',
    title: 'Project Overview',
    category: 'Getting Started',
    topGroup: 'guide',
    isHome: true,
    lead: '`PySide6-Fluent-Kit` (Python import package `fluentkit`) is a modern PySide6 Fluent Widgets / Fluent UI library for PySide6 desktop applications, serving as an independent alternative to `PySide6-Fluent-Widgets` (`qfluentwidgets`) that can safely coexist with upstream; it is currently at version `2.1.2` (2026-12-31). It covers the full set of base and extended widgets, Fluent window materials and Theme Designer, data workspaces (paged tables, remote selectors, async wizards), Vispy 2D/3D and the `DrawingView` workbench, ECharts charts, multi-session AI conversation workspaces and the QML Hybrid window; the unified desktop Gallery provides 13 functional categories and 294 control-level entries.',
    stats: [
      { num: '2.1.2', label: 'Current semantic version' },
      { num: '13 / 294', label: 'Gallery categories / widget entries' },
      { num: '131 / 131', label: 'PRO parity coverage' },
      { num: '731', label: 'Top-level public exports' }
    ],
    callout: {
      type: 'info',
      text: 'The distribution is named `PySide6-Fluent-Kit` and the top-level Python import package is `fluentkit` (paired window library `PySide6-Frameless-Kit==1.0.2` / `framelesskit`). Since `2.0.1` there is no legacy package compatibility shim, so it can safely coexist with upstream `PySide6-Fluent-Widgets` (`qfluentwidgets`). Base widgets do not require `numpy`; 3D scenes and data visualization components install `[full]` on demand; see [Changelog](#/changelog) for version changes.'
    },
    overviewItems: [
      {
        title: 'Quick Start',
        desc: 'Install `PySide6-Fluent-Kit==2.1.2`, run the minimal `FluentWindow` example and verify subpackage import paths.',
        href: '#/quick-start',
        linkText: 'Open Quick Start'
      },
      {
        title: 'Run / Get Gallery',
        desc: 'Launch the unified desktop Gallery locally from source to explore 13 functional categories and 294 control-level entries, or check GitHub Releases and local packaging scripts.',
        href: '#/quick-start/download-gallery',
        linkText: 'View download options'
      },
      {
        title: 'Install from Source',
        desc: 'Use Python 3.11+ and `.venv` on the `PySide6` branch for editable installs, widget source debugging, launching the unified Gallery or building local wheels.',
        href: '#/source-install',
        linkText: 'View source install'
      },
      {
        title: 'Changelog',
        desc: 'Browse changes in reverse version order: `2.1.2`, `2.1.1`, `2.1.0`, `2.0.2`, `2.0.1` (clean repack revision), `2.0.0`, `1.11.3.post6` and earlier releases.',
        href: '#/changelog',
        linkText: 'View changelog'
      },
      {
        title: 'Data Workspace & M28 App Workflows',
        desc: 'Explore `data_workspace` (54 exports) and `app_workflows` (4 workflow examples / 10 exports): `RemoteSearchSelector`, `AsyncFormWizard`, `FluentTreeGrid`, `FilterBuilder`, `PropertyInspector` and the 100k-row example.',
        href: '#/data-workspace',
        linkText: 'Browse app workflows'
      },
      {
        title: 'Official Widgets',
        desc: 'Per-widget reference for button variants, inputs, card layouts, window navigation, feedback overlays, data views, date/time, dialogs and setting cards.',
        href: '#/buttons',
        linkText: 'Browse official widgets'
      },
      {
        title: 'Custom Widgets',
        desc: 'Browse Vispy, ECharts, `ChartManager`, `StreamingChatView`, `ChatConversationView`, `CommandBarViews` and `ToolPanelViews`.',
        href: '#/vispy',
        linkText: 'Browse custom widgets'
      }
    ],
    sections: [
      {
        id: 'highlights',
        heading: 'Key Capabilities',
        bullets: [
          'Unified Fluent Design visuals and theming: built-in `Theme.LIGHT`, `Theme.DARK` and `Theme.AUTO`, switched with one call to `setTheme()` and `setThemeColor()`.',
          'Fluent window materials and widget surfaces: the unified `WindowMaterialController` supports `solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast`; material surface resolution (`material_surface`) unifies widget backgrounds, borders and overlay sampling by role and interaction state, and adds a `windowMaterial` configuration item (with migration from the legacy `windowEffect`).',
          'Window fixes and adaptive navigation (2.1.0): restores native Mica / Mica Alt / Acrylic transparent compositing on Qt 6.10+ and removes title-bar button ghosting; sidebars and narrow-window MENU layers sit below the full title bar; `FluentWindow` and related windows can opt into `autoExpandWidth`, `autoResizeNavigation` and `autoDetectContentMinimumWidth`, computing expanded width from item text and auto-expanding/collapsing with content minimum-width awareness and hysteresis debounce.',
          'Engineering visualization: `VispyWidget2D`, `VispyWidget3D`, `InteractiveDrawingWidget`, the native Fluent 2D drawing workbench `DrawingViewWorkbench` (feature zone `Z`, blank canvas drawing from scratch, auto-station creation on paths / constraint validation and forward/reverse/bidirectional direction, real-time camera sync and SVG export) and `EChartsWidget` (with `ChartManager` and 10+ preset chart types).',
          'Dual-stack chat components: the WebEngine-powered `StreamingChatView` (Markdown / highlighting / KaTeX streaming rendering) and the pure Qt native `ChatConversationView`.',
          'Window and layout extensions: `TopNavigationFluentWindow`, `DrawerWindow`, `FluentHybridWindow`, `FluentSplitter`, `DragOnlySplitter`, `MenuBar`.',
          'High-frequency interaction upgrades: `SortableTableWidget`, `MovableCommandBar`, `ResponsiveCommandBar`, `VerticalToolPanel`, `LabelLineEdit`, `ToolTipSlider`.',
          'M1-M29 roadmap and refactoring: M1-M9 base extensions, M10-M17 engineering governance / Theme Designer / workspaces / point-cloud streaming / multi-session AI 2.0 / developer tools, M18/M24 destruction safety and data correctness, M19/M25 PEP 562 lazy imports (~79-95 ms base import) and O(N) menu performance for 1000-item menus, M20/M26 adaptive layout and accessibility, M21/M27 module splits and API annotations 505/531, M22/M28 `RemoteSearchSelector` and `AsyncFormWizard`, M23/M29 compatibility matrix and clean-checkout link gate.',
          'Unified desktop Gallery (G1-G5 refactor): 13 functional categories and 294 control-level entries, compatible with 53 original demos (17 official + 5 enhanced + 31 custom), dark-theme adaptation and M14-M16/M28 extension entries; the online docs site keeps its original 11 groups and legacy routes.'
        ]
      },
      {
        id: 'repos',
        heading: 'Repositories & Resources',
        table: {
          headers: ['Purpose', 'Address or Notes'],
          rows: [
            ['Maintained repository (PySide6)', 'https://github.com/liberalchang/PySide6-Fluent-Kit'],
            ['GitHub Releases', 'https://github.com/liberalchang/PySide6-Fluent-Kit/releases'],
            ['Online docs site (GitHub Pages)', 'https://liberalchang.github.io/PySide6-Fluent-Kit/'],
            ['PyPI project page (`2.1.2`)', 'https://pypi.org/project/PySide6-Fluent-Kit/'],
            ['Paired window package on PyPI (`1.0.2`)', 'https://pypi.org/project/PySide6-Frameless-Kit/'],
            ['Upstream repository', 'https://github.com/zhiyiYo/PyQt-Fluent-Widgets/tree/PySide6'],
            ['Gitee legacy archive', 'No longer maintained; kept as a historical archive only']
          ]
        }
      },
      {
        id: 'license',
        heading: 'License & Issue Reporting',
        paragraphs: [
          'Non-commercial use follows the GPLv3 license; maintainer: liber. Originally derived from zhiyiYo/PyQt-Fluent-Widgets (GPLv3).',
          'When reporting an issue, include your operating system, package version (for example `2.1.2`), a minimal reproduction and steps; contact `changxianglong@outlook.com` or open a GitHub Issue.'
        ]
      }
    ]
  },

  {
    id: 'quick-start',
    title: 'Quick Start',
    category: 'Getting Started',
    topGroup: 'install',
    lead: 'Two steps to adopt `PySide6-Fluent-Kit`: install the right dependency set, then import widgets from `fluentkit` or the relevant subpackage.',
    sections: [
      {
        id: 'pypi-install',
        heading: 'Install from PyPI',
        paragraphs: [
          'The currently recommended version is `2.1.2` (paired with `PySide6-Frameless-Kit==1.0.2`; import names `fluentkit` and `framelesskit`). Install directly from PyPI; do not install the first `2.0.0` / `1.0.0` builds that suffered from stale cache contamination. For offline installs, build a local wheel as described in [Install from Source](#/source-install).',
          'Base widgets import directly without `numpy` (M1 isolated `numpy` / `vispy` behind lazy loading, M11 deferred image-processing dependencies, M19 enabled PEP 562 top-level on-demand exports, base import ~79-95 ms). 3D scene data components and some data features depend on `numpy` on demand; real 3D rendering and `AcrylicLabel` require `[full]`, and compressed PCD reading additionally needs optional `open3d`.'
        ],
        switcher: {
          id: 'install-edition',
          label: 'Install edition',
          options: [
            {
              key: 'lite',
              label: 'Lite (base widgets)',
              lang: 'shell',
              note: 'Base dependencies: `PySide6>=6.5.0`, `PySide6-Frameless-Kit==1.0.2`, `darkdetect` (base widgets do not require `numpy`; add `numpy` on demand for 3D data components).',
              code: 'pip install PySide6-Fluent-Kit==2.1.2'
            },
            {
              key: 'full',
              label: 'Full [full]',
              lang: 'shell',
              note: 'Extra dependencies: `scipy`, `pillow`, `colorthief`, `PySide6-Addons`, `vispy>=0.9.0`, `numpy>=1.20.0`, `PyOpenGL>=3.1.0` (compressed PCD additionally needs optional `open3d`).',
              code: 'pip install "PySide6-Fluent-Kit[full]==2.1.2"'
            }
          ]
        },
        callout: {
          type: 'warn',
          text: 'If the first `2.0.0` / `1.0.0` builds were previously installed in this environment (they wrongly bundled `qfluentwidgets` / `qframelesswindow_liber` files), run `pip uninstall -y PySide6-Fluent-Kit PySide6-Frameless-Kit` first, then install `PySide6-Fluent-Kit==2.1.2` and `PySide6-Frameless-Kit==1.0.2`. If upstream `PySide6-Fluent-Widgets` is also installed in the same environment, run `pip install --force-reinstall PySide6-Fluent-Widgets` to verify and restore upstream files. See [Changelog](#/changelog) for version changes.'
        }
      },
      {
        id: 'download-gallery',
        heading: 'Run or Get the Gallery Desktop Demo',
        paragraphs: [
          'The unified desktop **Liber Gallery** integrates 13 functional categories, 294 control-level entries, a dual-pane Theme Designer and live window material switching. You can launch it directly from source or check GitHub Releases for available installers:'
        ],
        table: {
          headers: ['Option', 'Notes or Address'],
          rows: [
            ['Launch directly from local source (recommended)', '`python -B examples/liber_gallery/main.py` (or `python -B -m examples.liber_gallery`)'],
            ['Build the Windows x64 installer locally', '`python -B packaging/build_gallery_installer.py --mode prod --installer full`'],
            ['GitHub Releases', 'https://github.com/liberalchang/PySide6-Fluent-Kit/releases'],
            ['PyPI project page', 'https://pypi.org/project/PySide6-Fluent-Kit/']
          ]
        },
        callout: {
          type: 'info',
          text: 'For local packaging script parameters and self-check commands, see [Install from Source](#/source-install); to inspect the build plan without a full compile check, run `python -B packaging/build_gallery_installer.py --dry-run`.'
        }
      },
      {
        id: 'import-rules',
        heading: 'Import Path Conventions',
        paragraphs: [
          'The following custom or optional-dependency subpackages are not re-exported automatically by top-level `fluentkit/__init__.py`; import them explicitly as shown:'
        ],
        table: {
          headers: ['Module or Capability', 'Top-level Export', 'Recommended Import'],
          rows: [
            ['Official common widgets, windows, `Vispy`, `ChatConversationView`', 'Yes', '`from fluentkit import ...`'],
            ['Streaming chat (WebEngine)', 'No', '`from fluentkit.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE`'],
            ['ECharts charts and management', 'No', '`from fluentkit.components.charts import EChartsWidget, register_chart`'],
            ['ECharts strict lifecycle container', 'No', '`from fluentkit.components.charts.echarts_widget_strict import EChartsWidgetStrict`'],
            ['QML Hybrid window', 'No', '`from fluentkit.hybrid import FluentHybridWindow, HybridSplashScreen`'],
            ['Command bar / tool panel View wrappers', 'No', '`fluentkit.components.widgets.command_bar_views` / `tool_panel_views`'],
            ['Acrylic label `AcrylicLabel`', 'No', '`from fluentkit.components.widgets.acrylic_label import AcrylicLabel`'],
            ['Acrylic materials / multimedia', 'No', '`fluentkit.components.material` / `fluentkit.multimedia`'],
            ['Data workspace / remote selector / async wizard (M14/M22/M28)', 'No', '`from fluentkit.components.data_workspace import RemoteMultiSelector, AsyncFormWizard, FluentTreeGrid`'],
            ['Workspace and docking shell (M14)', 'No', '`from fluentkit.components.workspace import DocumentTabView, WorkspaceManager, ResponsiveWorkspace`'],
            ['Multi-session AI workspace (M16)', 'No', '`from fluentkit.components.conversations import ConversationWorkspace, VirtualMessageList`'],
            ['Theme Designer (M13)', 'No', '`from fluentkit.components.theme_designer import ThemeDesignerWidget, ThemeDesignerDialog`'],
            ['Window material controller and surface resolution', 'No', '`fluentkit.window.material_controller` / `fluentkit.common.material_surface`']
          ]
        }
      },
      {
        id: 'minimal-app',
        heading: 'Minimal Window Example',
        paragraphs: [
          'A complete standalone example: a `FluentWindow` with sidebar navigation, theme toggling and `InfoBar` feedback.'
        ],
        codeBlocks: [
          {
            lang: 'python',
            kind: 'standalone',
            title: 'app.py',
            code: `import sys
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout
from fluentkit import (
    FluentWindow, FluentIcon, PrimaryPushButton,
    SubtitleLabel, Theme, setTheme, setThemeColor, toggleTheme, InfoBar
)


class HomePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setObjectName("homePage")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 36, 36, 36)
        layout.setSpacing(14)
        layout.addWidget(SubtitleLabel("Welcome to PySide6-Fluent-Kit", self))

        btn = PrimaryPushButton(FluentIcon.CONSTRACT, "Toggle light/dark theme", self)
        btn.clicked.connect(lambda: (
            toggleTheme(),
            InfoBar.success("Theme switched", "Theme style updated", parent=self)
        ))
        layout.addWidget(btn)
        layout.addStretch(1)


class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Quick Start")
        self.resize(900, 600)
        self.addSubInterface(HomePage(self), FluentIcon.HOME, "Home")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    setTheme(Theme.DARK)
    setThemeColor("#009faa")
    w = MainWindow()
    w.show()
    sys.exit(app.exec())`
          }
        ]
      },
      {
        id: 'faq',
        heading: 'Troubleshooting',
        bullets: [
          '3D scene data components raise `ModuleNotFoundError: No module named numpy`: base widgets do not require `numpy`; run `pip install numpy` or switch to `[full]`.',
          'Custom widgets cannot be found: confirm the loaded package is `PySide6-Fluent-Kit` (`python -c "import fluentkit as q; print(q.__version__, q.__file__)"`).',
          'Built-in labels are still in English: install `FluentTranslator()` on the `QApplication`.',
          '`StreamingChatView` or `EChartsWidget` reports WebEngine missing: ensure `PySide6-Addons` (which provides `QtWebEngine`) is installed.',
          '`VispyWidget2D` / `VispyWidget3D` or `VispySceneView` reports unavailable: run `pip install "PySide6-Fluent-Kit[full]"` to add `vispy` and `PyOpenGL` (compressed PCD reading also needs `open3d`).'
        ]
      }
    ]
  },

  {
    id: 'source-install',
    title: 'Install from Source',
    category: 'Getting Started',
    topGroup: 'install',
    lead: 'When debugging widget source, validating the latest commit or building an offline wheel for another desktop project, always use the `.venv` at the project root.',
    sections: [
      {
        id: 'clone-venv',
        heading: 'Clone the Repository and Create .venv',
        paragraphs: [
          'The maintained branch is `PySide6`; Python 3.11+ is recommended. This project no longer uses conda; use `.venv` consistently.'
        ],
        codeBlocks: [
          {
            lang: 'shell',
            title: 'Prepare the development virtual environment',
            code: `git clone -b PySide6 --single-branch https://github.com/liberalchang/PySide6-Frameless-Kit.git
git clone -b PySide6 --single-branch https://github.com/liberalchang/PySide6-Fluent-Kit.git
cd PySide6-Fluent-Kit

python -m venv .venv
.venv\\Scripts\\activate
pip install -U pip setuptools wheel
pip install -e ../PySide6-Frameless-Kit
pip install -r requirements.txt`
          }
        ]
      },
      {
        id: 'editable',
        heading: 'Editable Install',
        switcher: {
          id: 'editable-mode',
          label: 'Editable install options',
          options: [
            {
              key: 'lite',
              label: 'Lite editable',
              lang: 'shell',
              note: 'Base widgets on the source branch do not require `numpy` (M1 isolated lazy loading); 3D scene data components need `numpy`, real 3D rendering needs `vispy`, and compressed PCD needs `open3d`.',
              code: 'pip install -e .'
            },
            {
              key: 'full',
              label: 'Full editable [full]',
              lang: 'shell',
              note: 'Also installs `vispy`, `numpy`, `scipy`, `pillow`, `colorthief` and `PyOpenGL`.',
              code: 'pip install -e ".[full]"'
            }
          ]
        },
        paragraphsAfter: [
          'After installation, run one import check from a directory outside the repository to confirm the active package path and version:'
        ],
        codeBlocks: [
          {
            lang: 'shell',
            title: 'Verify install source and version',
            code: `python -c "import fluentkit as q; print(q.__version__, q.__file__)"`
          }
        ]
      },
      {
        id: 'wheel',
        heading: 'Build a Local Wheel',
        paragraphs: [
          'Windows PowerShell does not expand the literal wildcard `*` for `pip`. The script below first verifies that exactly one wheel file exists, then uninstalls the old package and installs the new one so a failed install cannot leave the package uninstalled:'
        ],
        codeBlocks: [
          {
            lang: 'powershell',
            title: 'PEP 517 build and safe install (PowerShell)',
            code: `pip install -U build wheel twine
python -m build --sdist --wheel

$wheels = @(Get-ChildItem dist\\pyside6_fluent_kit-*-py3-none-any.whl)
if ($wheels.Count -ne 1) { throw "Expected exactly one wheel, found $($wheels.Count)" }
$whl = $wheels[0].FullName

pip uninstall -y PySide6-Fluent-Kit
# Base widgets on the source branch do not require numpy; 3D data components need numpy, real 3D rendering needs vispy, compressed PCD needs open3d:
pip install $whl
# For full dependencies:
# pip install "\${whl}[full]"`
          }
        ],
        callout: {
          type: 'warn',
          text: 'Windows long-path note: `fluentkit/components/chat_web/web/vendor/katex/fonts/` contains long file names. Running `python -m build` directly can hit WinError 206 while extracting the sdist to a temporary directory; always pass `--sdist --wheel` explicitly.'
        }
      },
      {
        id: 'examples',
        heading: 'Run Examples and Verification Scripts',
        codeBlocks: [
          {
            lang: 'shell',
            title: 'Run the unified desktop Gallery and custom examples',
            code: `.venv\\Scripts\\activate
# Unified desktop Gallery (merges all official / enhanced / custom demos; run from repository root)
python examples\\liber_gallery\\main.py
# or
python -m examples.liber_gallery

# Legacy entry forwards to the unified Gallery by default
python examples\\gallery\\demo.py
# Legacy upstream Gallery (kept for compatibility only)
python examples\\gallery\\demo.py --legacy

# Custom test examples (see tests/TESTS_SUMMARY.md)
python tests\\test_sortable_table.py
python tests\\test_color_pickers.py
python tests\\test_command_bar_advanced.py`
          }
        ],
        paragraphsAfter: [
          'The unified desktop Gallery shows an "All categories" entry and a grid of 13 functional categories at the top left (inputs, layout, cards and settings, data and forms, navigation, menus and commands, windows, feedback and dialogs, icons, appearance and media, charts, drawing and 3D, AI chat), a list of widgets in the active category at the bottom left (294 control-level entries, compatible with 53 original demos), a persistent search bar with source filtering (All sources / Official / Enhanced / Custom) and reset, and live demo, sample code, API and notes, plus a property editor page on the right. It supports `Ctrl+K` to focus search, `Esc` to clear, `Tab` sequential focus and arrow keys / `Enter` to switch. Compatibility APIs keep `selectEntry()` / `entrySelected` (fired only when the parent demo changes) and `currentPreview()` for original page adaptation, and add `selectItem()` / `itemSelected` / `visibleItemIds()` / `activeItemId()`.',
          'M14-M16 and M22/M28 extension entries keep their own subpackages and offline examples: `python -m examples.workspace.m14_workspace_demo`, `python examples/data_workspace/m14_data_workspace_demo.py`, `python -B examples/app_workflows/filter_batch_edit_app.py`, `python -B examples/app_workflows/drop_import_pipeline_app.py`, `python -B examples/app_workflows/remote_selector_app.py`, `python -B examples/app_workflows/async_form_wizard_app.py`, `python examples/vispy/m15_stream_demo.py`, `python examples/vispy/m15_project_demo.py`, `python examples/vispy/m15_surface_pick_demo.py` and `python examples/widgets/m16_conversations_demo.py`.',
          'Prebuilt Gallery Windows x64 installers are distributed through the GitHub Releases page (https://github.com/liberalchang/PySide6-Fluent-Kit/releases ); if no prebuilt asset is available for the target version, run `python -B examples/liber_gallery/main.py` directly. For local packaging, build with `packaging/build_gallery_installer.py` (Nuitka standalone + Inno Setup 6) and verify the 53 original demos, 12 original `GalleryInterface` pages and all control-level targets with `packaging/gallery_entry.py --smoke-report` (optional `--smoke-items`, `--smoke-items-only`). In the desktop Gallery the drawing workbench provides two entries: `vispy-2d-3d-drawing/drawing-view-workbench` (sample scene) and `vispy-2d-3d-drawing/drawing-view-workbench-blank` (blank canvas drawing from scratch); the two app workflow examples expose on-demand launch entries under `file-manager-page/paged-data-workspace`.'
        ]
      },
      {
        id: 'publish',
        heading: 'Release Validation and PyPI Upload',
        paragraphs: [
          'Before a release, update the semantic version in `fluentkit/_version.py` (current version `2.1.2`); `setup.py` and the package entry share this single version source. Push the matching Git tag `v<version>` first and pass `twine check --strict`:'
        ],
        codeBlocks: [
          {
            lang: 'powershell',
            title: 'Check and upload',
            code: `.\\.venv\\Scripts\\twine.exe check --strict dist\\*

$env:TWINE_USERNAME = "__token__"
$env:TWINE_PASSWORD = "<your-PyPI-token>"
.\\.venv\\Scripts\\twine.exe upload dist\\*`
          }
        ]
      }
    ]
  },

  {
    id: 'changelog',
    title: 'Changelog',
    category: 'Getting Started',
    topGroup: 'guide',
    lead: 'Release notes for `PySide6-Fluent-Kit` (current version `2.1.2`, `2026-12-31`) and historical versions, in reverse chronological order.',
    sections: [
      {
        id: 'v2-1-2',
        heading: '2.1.2 (2026-12-31, Windows dialog-close HWND re-creation fix)',
        paragraphs: [
          'PyPI: `https://pypi.org/project/PySide6-Fluent-Kit/2.1.2/`; paired window dependency: `PySide6-Frameless-Kit==1.0.2` (import name `framelesskit`); GitHub Releases: https://github.com/liberalchang/PySide6-Fluent-Kit/releases .'
        ],
        bullets: [
          'Windows native frame lifecycle fix: resolve native window handles via `internalWinId()` and skip theme sync during transient `WinIdChange` states while a dialog closes or is destroyed, preventing sibling widgets from being promoted to ghost native child HWNDs; event filters and batch sync now only touch already-created windows while the explicit API creation path remains; `DWMMenu` shadow handling on `WinIdChange` avoids `winId()` re-entry.',
          'Regression tests: added close-time apply/filter/sync, menu lifecycle and real-Windows `FluentWindow` dialog-close regression coverage (`tests/test_native_frame_theme.py`).'
        ]
      },
      {
        id: 'v2-1-1',
        heading: '2.1.1 (2026-12-31, PyPI metadata and search discovery patch)',
        paragraphs: [
          'PyPI: `https://pypi.org/project/PySide6-Fluent-Kit/2.1.1/`; paired window dependency: `PySide6-Frameless-Kit==1.0.2` (import name `framelesskit`); GitHub Releases: https://github.com/liberalchang/PySide6-Fluent-Kit/releases .'
        ],
        bullets: [
          'PyPI and package metadata: expanded `setup.py` keywords, description, classifiers and project_urls; README adds badges, Qt 6 / WinUI 3 / Windows 11 Mica/Acrylic keywords and links to the English docs site and llms.txt.',
          'Docs site search discovery: added the English landing page `/en/`, `llms.txt`, Atom release feed `feed.xml`, IndexNow verification and post-deploy submission on Pages; homepage and static pages add SoftwareApplication / BreadcrumbList / FAQPage structured data, og:image and hreflang; homepage adds Bing `msvalidate.01` verification.',
          'Test stability: fixed a false failure in the auto-expand-width font regression test on Linux CI environments without Chinese fonts.',
          'Gallery packaging icon fix: packaging scripts, Inno Setup and the frozen entry point now all use the new multi-size Liber Gallery icon (including 256px), removing the old packaging/assets/gallery.ico.'
        ]
      },
      {
        id: 'v2-1-0',
        heading: '2.1.0 (2026-12-31, window material compositing, title bar and adaptive navigation)',
        paragraphs: [
          'PyPI: `https://pypi.org/project/PySide6-Fluent-Kit/2.1.0/`; paired window dependency: `PySide6-Frameless-Kit==1.0.2` (import name `framelesskit`); GitHub Releases: https://github.com/liberalchang/PySide6-Fluent-Kit/releases .'
        ],
        bullets: [
          'Window material and title bar fixes: restored `Qt.NoTitleBarBackgroundHint` on Qt 6.10+ and cleared `WS_SYSMENU` on the native HWND, removing ghosting on minimize/maximize/close buttons and restoring native transparent Mica / Mica Alt / Acrylic compositing; fixed Filled sidebar and narrow-window MENU layer backgrounds, `DrawerWindow` material wiring and the Hybrid material refresh path; sidebars and narrow-window MENU layers now sit below the full title bar.',
          'Adaptive navigation (opt-in): `FluentWindow` / `SplitFluentWindow` / `FilledFluentWindow` / `FilledSplitFluentWindow` add `autoResizeNavigation` / `autoExpandWidth` / `autoDetectContentMinimumWidth`; `NavigationPanel` / `NavigationInterface` support auto-expanded width, content minimum-width awareness and hysteresis-based auto expand/collapse; `NavigationWidget` adds per-instance `setExpandWidth()`.',
          'Liber Gallery and docs: added adaptive sidebar and content minimum-width demos, updated the Gallery icon and set the Windows taskbar icon; added window title bar / navigation regression tests and Mica/Acrylic narrow-window material tests; documented troubleshooting notes and desktop pixel acceptance scripts.'
        ]
      },
      {
        id: 'v2-0-2',
        heading: '2.0.2 (2026-12-30, packaging isolation, config migration protection and i18n fixes)',
        paragraphs: [
          'PyPI: `https://pypi.org/project/PySide6-Fluent-Kit/2.0.2/`; paired window dependency: `PySide6-Frameless-Kit==1.0.2` (import name `framelesskit`); GitHub Releases: https://github.com/liberalchang/PySide6-Fluent-Kit/releases .'
        ],
        bullets: [
          'Packaging regression guards and strict audit: `setup.py` adds an isolated staging directory `_CleanStageBdistWheel` and atomic write verification; tightened full-archive allowlists and `dist-info` identity audits in `build_and_verify_wheel.py` / `verify_m29_release_candidate.py` / `check_resources.py`.',
          'Config migration and i18n fixes: `QConfig` automatically migrates the legacy `QFluentWidgets` group to `FluentKit` and writes a `.legacy-backup` before the first `save()`; `FluentTranslator` adds language-level fallback (fixing Arabic locales such as `ar_EG` / `ar_SA`) and cleans up failed instances.',
          'Docs, links and test cleanup: corrected documentation versions, download entries and coexistence guidance, fixed SEO sentence fragments, made `tests/test_m15_project.py` self-contained, removed 11 unreferenced legacy manual scripts and added a cleanup regression test.'
        ]
      },
      {
        id: 'v2-0-1',
        heading: '2.0.1 (2026-12-30, clean repack revision)',
        paragraphs: [
          'PyPI: `https://pypi.org/project/PySide6-Fluent-Kit/2.0.1/`; paired window dependency: `PySide6-Frameless-Kit==1.0.1` (import name `framelesskit`); GitHub Releases: https://github.com/liberalchang/PySide6-Fluent-Kit/releases .'
        ],
        bullets: [
          'Packaging fix: tightened `setup.py` package discovery to `find_packages(include=["fluentkit", "fluentkit.*"])` and rebuilt in a clean directory, fixing the first `2.0.0` wheel accidentally bundling legacy `qfluentwidgets` files.',
          'Dependency update: switched to the cleanly repacked `PySide6-Frameless-Kit==1.0.1`.'
        ]
      },
      {
        id: 'v2-0-0',
        heading: '2.0.0 (2026-12-30, full independent naming and versioned migration; superseded by 2.0.1)',
        paragraphs: [
          'Note: the first `2.0.0` and window library `1.0.0` PyPI builds accidentally included stale cached files; use `PySide6-Fluent-Kit==2.0.1` and `PySide6-Frameless-Kit==1.0.1` instead. GitHub Releases: https://github.com/liberalchang/PySide6-Fluent-Kit/releases .'
        ],
        bullets: [
          'Independent package and import names: PyPI distribution renamed to `PySide6-Fluent-Kit`, top-level Python package renamed to `fluentkit`, and legacy forwarding shims removed from the source tree.',
          'Independent versioning and dependencies: semantic version `2.0.0`, paired window library `PySide6-Frameless-Kit==1.0.0`.',
          'Resources and docs site sync: Qt translation resources renamed to `fluentkit.<locale>.ts/.qm` and `resource.py` regenerated; `.ui` promoted widget headers switched to `<header>fluentkit</header>`; docs site branding, canonical URLs, SEO descriptions and static page footer directories fully updated.'
        ]
      },
      {
        id: 'v1-11-3-post6',
        heading: '1.11.3.post6 (2026-12-30, M18-M29 stability, performance, accessibility, API governance and app workflows)',
        paragraphs: [
          'Historical version (distribution name before the rename: `PySide6-Fluent-Widgets-Liber`). Git tag: `v1.11.3.post6`; paired window dependency: `PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0`; see `CHANGELOG.md` in the repository for full history.'
        ],
        bullets: [
          'Stability and data correctness (M18 / M24): eliminated the Windows `0xC0000374` crash caused by PySide6 6.12.1 `destroyed(QObject*)` wrapper recreation during destruction (migrated to zero-argument `destroyed[()]` callbacks); fixed `ComboBoxBase` wrong selection with duplicate items, leading whitespace and out-of-range deletion while open ([Combo Boxes](#/combos)); fixed `ModelComboBoxBase` argument order, falsy values, reversed batch insertion and external model change sync; fixed optimistic-lock undo overwrites in `DataEditHistory` / `PagedDataSourceController` / `FilterBatchEditPage` (added `peekUndo` / `commitUndo`) and `DropImportPipeline` write callback error recovery ([Data Workspace](#/data-workspace)).',
          'Performance and cache governance (M19 / M25): enabled PEP 562 top-level lazy exports, reducing base import from ~514 ms to ~79-95 ms (no heavy optional dependencies preloaded); shared `RoundMenu` O(N) batch layout cut 1000-item single selection from ~3.50 s to ~84 ms (1000-item multi-select ~18 ms, [Tooltips & Menus](#/flyout-menu)); 100k-row filtering now uses async cancellable chunked scanning (~6 ms launch on the main thread, ~25 ms end to end); `AsyncPagedWindowCache` supports token-scoped eviction and bounded shrink trimming ([Data Workspace](#/data-workspace/RequestEpochGuard)).',
          'Page adaptation, accessibility and i18n (M20 / M26): 25 P1 widgets aligned for accessibility, design tokens, three densities and contrast; `RoundTabBar` supports 320px active-tab-first width, bilingual overflow menus and 125%-200% font scaling ([Tabs & Scrolling](#/tabs-scroll)); `DropImportPipeline` (640x520) and `FilterBatchEdit` (960x680) gained responsive layouts and live bilingual switching without resetting edit state, plus `scripts/verify_m26_a11y_layout.py` and a manual screen-reader acceptance script.',
          'Architecture boundaries, API governance and CI (M21 / M27): `fluentkit.components.data_workspace` enabled lazy exports (importing only `workflow_guard` pulls zero `QtWidgets`/`QtGui`); split 6 large files (`workbench.py`, `designer_window.py`, `scene_view.py`, `feedback_progress.py`, `inputs_combos.py`, `feedback_notification.py`); public API stays at **731 entries** (505 of 531 callable candidates fully annotated, 21 partially annotated, only 5 external/Qt ones unannotated); added strict test-category gates and the `scripts/benchmark_m27_trends.py` performance trend benchmark.',
          'Common app workflows (M22 / M28): added [RemoteSearchSelector](#/data-workspace/RemoteSearchSelector) (`RemoteSingleSelector` / `RemoteMultiSelector` with 100k-row paged loading, business ID fidelity, cross-page selection retention, stale-item explanation and one-click cleanup) and [AsyncFormWizard](#/data-workspace/AsyncFormWizard) (sync + async two-phase validation, re-validation before submit with stale approval rollback, draft retention and snapshot restore, cancel re-entry guard, idempotent retry on failure), with standalone examples ([AppWorkflows](#/data-workspace/AppWorkflows)) and an on-demand Gallery launch entry (`file-manager-page/paged-data-workspace`).',
          'Release, docs site completion and LTS (M23 / M29): added the `scripts/check_clean_checkout_links.py` clean-checkout link gate and `scripts/verify_m29_release_candidate.py` traceable candidate hash/resource/platform matrix checks; GitHub Pages added 3 dedicated pages: [Data Workspace (M14/M22/M28)](#/data-workspace), [Workspace & Docking Shell (M5/M14)](#/workspace-tools) and [Multi-session AI Workspace (M8/M16)](#/ai-conversations), plus material APIs, design tokens, DrawingView extension protocol and 12 missing top-level widgets/aliases (57 static pages in total).'
        ]
      },
      {
        id: 'v1-11-3-post5',
        aliases: ['ext-controls-2026-12-29'],
        heading: '1.11.3.post5 (2026-12-29, 112 extended Fluent widgets and GitHub Pages sync)',
        paragraphs: [
          'Historical version (distribution name before the rename: `PySide6-Fluent-Widgets-Liber`, PyPI: `https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post5/`, Git tag: `v1.11.3.post5`). See `CHANGELOG.md` in the repository for full historical links.'
        ],
        bullets: [
          'Completed **112 extended Fluent widgets** (full coverage of the original site 131-item PRO parity list), 11 unit test files and Liber Gallery interactive previews merged (expanded to 13 functional categories, 294 control-level entries, 731 top-level exports).',
          'Fixed hidden carousel not pausing, `QWidget` style retention, and `RoundProgressInfoBar` ring/title spacing issues.',
          'Added 17 real Windows Qt-rendered overview screenshots (`docs/site/assets/ext/*.png`) synced to 16 official widget pages and the [Extended Color Pickers](#/color-pickers) page; full comparison table in [Differences & Coverage](#/differences/ext-pro-parity-112).',
          'Covers [Buttons](#/buttons), [Check Boxes & Toggles](#/selection), [Combo Boxes](#/combos), [Sliders & Numeric Inputs](#/sliders), [Text & Label Inputs](#/text-inputs), [Cards & Layout](#/cards-layout), [Fluent Windows](#/windows), [Navigation Widgets](#/navigation-widgets), [Info Bars & Badges](#/feedback), [Progress Indicators](#/progress), [Lists, Trees & Tables](#/data-views), [Tabs, Paging & Scrolling](#/tabs-scroll), [Date & Time](#/date-time), [Dialogs & MessageBoxes](#/dialogs), [Setting Cards](#/settings) and [Acrylic & Multimedia](#/material-media).'
        ]
      },
      {
        id: 'v1-11-3-post4',
        heading: '1.11.3.post4 (2026-12-28, fix QtQml import crash in Hybrid window on Linux)',
        paragraphs: [
          'Historical version (distribution name before the rename: `PySide6-Fluent-Widgets-Liber`, PyPI: `https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post4/`, Git tag: `v1.11.3.post4`). See `CHANGELOG.md` in the repository for full historical links.'
        ],
        bullets: [
          'Fixed a segfault on Linux/offscreen when first switching to the Hybrid window entry after several UI tests: importing `PySide6.QtQml` after `PySide6.QtQuickWidgets` for the first time triggered the crash. Reordered imports in `fluentkit/hybrid/fluent_hybrid_window.py` to import `QtQml.QQmlPropertyMap` before `QtQuickWidgets.QQuickWidget`.',
          'Behavior and public API are unchanged; this release replaces 1.11.3.post3 with identical content otherwise.'
        ]
      },
      {
        id: 'v1-11-3-post3',
        heading: '1.11.3.post3 (2026-12-28, Fluent materials, DrawingView workbench and docs site expansion)',
        paragraphs: [
          'Historical version (distribution name before the rename: `PySide6-Fluent-Widgets-Liber`, PyPI: `https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post3/`; legacy paired window package on PyPI: `https://pypi.org/project/PySide6-Frameless-Window-Liber/0.8.2.post1/`, Git tag: `v1.11.3.post3`). See `CHANGELOG.md` in the repository for full historical links.'
        ],
        bullets: [
          'Fluent window materials and widget surfaces: added the unified `WindowMaterialController` and `material_policy` / `material_surface` (`surface_spec`, `surface_color`, `effects_allowed`, `subscribe_material_surface`), supporting `solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast` with `base` / `nav` / `content` / `card` / `input` / `popup` / `data` roles and interaction states; the window repository adds DWM SystemBackdrop (attribute 38) with legacy WCA fallback, readback diagnostics and cleanup APIs; added `windowMaterial` config with migration from legacy `windowEffect`.',
          'Material adaptation covers containers, navigation, base widgets, safe sampling for menus/tooltips/drawers/popups and data/professional modules (table paint caching); Gallery adds a window material acceptance page and the Theme Designer bridges materials; fixed Mica hover tooltip dark borders, non-fullscreen scrollbars overlapping widgets, dark scrollbar/popup/high-contrast styles, and dynamic refresh of the left navigation and bottom status bar via `fluentMaterial`.',
          'DrawingView 2D drawing workbench: feature zone `Z`, blank canvas drawing from scratch with on-demand base map, automatic station creation on paths (constraint validation, two-option conflict resolution and atomic undo), forward/reverse/bidirectional path direction (property panel, object list, overlay arrows and SVG markers), object renaming and real-time camera sync; batch delete/recolor/layer visibility and overlay cache optimizations.',
          'Other enhancements and fixes: Vispy wireframe/solid modes, normal lighting, ColorBar and PCD chunked reader registration; added `ResponsiveWorkspace`; fixed M14/M15/M16 demo dark theme and native title bar sync skipping hidden child dialogs.',
          'Docs site and release: GitHub Pages docs site completed 43 official open-source widgets (including `ComboBoxMenu` vs original `ComboMenu` difference notes), added 6 standalone guide pages (Icons, Theme & Styling, QConfig, Qt Designer Promoted Widgets, Internationalization, FAQ) and the PRO coverage comparison table, 54 static pages in total; widget library dependency switched to historical `PySide6-Frameless-Window-Liber==0.8.2.post1`.'
        ]
      },
      {
        id: 'drawing-workbench-2026-12-28',
        heading: '2026-12-28 - DrawingView workbench and interaction enhancement details',
        bullets: [
          'Native Fluent 2D drawing workbench `DrawingViewWorkbench`: the left tool rail integrates Select (`V`) / Pan (`H`) / Feature Zone (`Z`) / Station (`S`) / Path (`A`) / Rectangle (`R`) / Polygon (`G`) / Polyline (`L`) / Ellipse (`O`) / Curve (`B`) / Point (`P`), with a `More tools` scroll hint on short viewports ([Vispy Drawing](#/vispy/DrawingViewWorkbench)).',
          'Feature zone tool (`Z`): the context bar above the canvas switches between rectangle/polygon (`set_zone_shape`) and 5 presets (`zone` feature area / `staging` / `slot` / `review` / `charge`, `set_zone_preset`), committing in a single undoable transaction to the `zones` layer with semantic names, colors and `userData={"role":"zone","zoneType":...}`.',
          'Blank canvas and drawing from scratch: `DrawingViewWorkbench(blank=True)` / `new_blank_scene()` / the top-bar "Blank" action clears sample objects, relationships, base map registration and history while keeping 4 semantic empty layers and ensuring no sample base map remains in SVG/overlays; `load_demo_basemap_only()` / the layer bar "Sample base map" loads the base map on demand, and `reset_demo_scene()` restores the full sample ([Blank Canvas](#/vispy/DrawingViewWorkbenchBlank)).',
          'Path auto-station creation, constraint validation and direction: the path tool (`A`) supports snapping to existing stations and automatic station creation on empty canvas (single atomic undo, `Esc` cancels mid-draw with zero residue, protected by `stations`/`paths` locks or visibility); a fixed-length + fixed-angle conflict with an existing station triggers the two-option `STATION_LENGTH_CONFLICT` with zero commit; fixed-length only truncates along the click direction, fixed-angle only projects onto the ray. Adds forward `forward` / reverse `reverse` / bidirectional `bidirectional` path direction (property panel dropdown, object list suffix, overlay arrows and SVG `marker-start`/`marker-end`, single-step undo and disabled when locked).',
          'Object renaming and real-time camera sync: the property panel "Name" field supports renaming; listening to Vispy `camera.transform.changed` -> `cameraChanged` immediately syncs overlays, point cache, zoom percentage and bottom X/Y readouts (idle hovering skips full overlay repaint); `InteractiveDrawingWidget` adds `show_coord_label`, `setCoordLabelVisible()` / `isCoordLabelVisible()`, `setPathDirection()` / `getPathDirection()`, and the workbench hides the legacy floating coordinate label by default to avoid overlapping the bottom-right zoom bar.'
        ]
      },
      {
        id: 'v1-11-3-post2',
        heading: '1.11.3.post2 (2026-12-26, M10-M17, Gallery G1-G5 and M13 refactor)',
        paragraphs: [
          'Historical version (distribution name before the rename: `PySide6-Fluent-Widgets-Liber`, PyPI: `https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post2/`, Git tag: `v1.11.3.post2`). See `CHANGELOG.md` in the repository for full historical links.'
        ],
        bullets: [
          'M10 stability and engineering governance: Vispy load task handles, per-path file release waiting and full task drain notifications; unified static version source at `fluentkit/_version.py` plus resource consistency checks, clean build / dual-environment wheel verification and CI workflows.',
          'M11 startup performance and resource optimization: defer image-processing dependencies (base imports no longer preload NumPy/PIL/SciPy/colorthief), add QSS and SVG caches, Gallery page reuse strategy and performance benchmarks.',
          'M12 core architecture and compatibility migration: split asset reader, data grid, command bar, layout and menus, keep original import paths and add public API snapshot verification.',
          'M13 design system and dual-pane Theme Designer refactor: left-side settings + right-side live preview + fixed bottom bar with three responsive breakpoints, Chinese catalog (29 colors + 99 sizes + 7 motions + 6 common), inline editing, 7 motion previews, draft partial evaluation, slot clearing, merge and three-way conflict detection, Fluent `SpinBox`/`ScrollArea`/`ComboBox`/`RoundMenu` replacements and real Windows DWM Mica/Acrylic materials with safe degraded restore; the right-side "Preview Sample - Project Management" is explicitly marked as a mock sample page.',
          'M14 data and workspaces: added async paged data source, safe filter AST, form binding, document tabs, docking layout restore and task/log/notification centers (fixed the `density()` import error in `examples/workspace/m14_workspace_demo.py` and completed dark theme adaptation).',
          'M15 engineering visualization: added chunked point-cloud streaming, surface picking, measurement and scene project, with OBJ/XYZ/LAS extension readers registered explicitly ([Drawing Extensions](#/liber-drawing)).',
          'M16 AI interaction components 2.0: added multi-session workspace with offline replay, virtualized long message list, tool approvals and attachment cards ([AI Extensions](#/liber-ai)).',
          'M17 developer ecosystem and delivery: added lazy-loaded property editor pages for `NumberBox`, `FluentDataGrid` and `EChartsWidget` in Liber Gallery, plus project templates, example validation and offline release rehearsal tools.',
          'Liber Gallery G1-G5 refactor and dark adaptation: desktop navigation upgraded to 13 functional categories and 179 control-level entries (compatible with 53 original demos: 17 official + 5 enhanced + 31 custom), with persistent search, source filter and reset; migrated native widgets to `fluentkit` with dark theme adaptation; prebuilt installers distributed via GitHub Releases.',
          'Windows native title bar dark sync: plain `QWidget`/`QDialog` native-frame windows automatically switch the DWM dark title bar with the theme; top-level exports `applyNativeWindowFrameTheme`, `syncNativeWindowFrames`, `installNativeWindowFrameSync` ([Common & Theme](#/common-utils)).',
          'Fixes: `fluentkit.hybrid` auto-imports `resource_qml` and fixes the Qt 6.12+ Windows QRhi/OpenGL conflict ([Hybrid Window](#/hybrid-window)); fixed the `Drawer` close button boolean slot and `DrawerWindow` themed background ([Drawer Window](#/drawer-window)); fixed `FluentIcon.STOP_WATCH` light/dark path casing.'
        ]
      },
      {
        id: 'v1-11-3-post1',
        heading: '1.11.3.post1 (historical baseline: Liber extensions and M1-M9 enhancements)',
        paragraphs: [
          'Maintained on top of upstream `v1.11.3` (`d6f5a01`), retaining all shared modules and extending the custom component library with M1-M9 roadmap capabilities; the unified desktop Gallery provides 13 functional categories and control-level navigation, compatible with 53 original demos (17 official + 5 enhanced + 31 custom) and M14-M16 extension entries (the online docs site keeps its original 11 groups and routes).'
        ],
        bullets: [
          'Data visualization and engineering 3D: `VispyWidget2D` / `VispyWidget3D` / `DrawingView` / `InteractiveDrawingWidget` ([Vispy Drawing](#/vispy)), multi-format 3D scenes `read_asset` / `VispySceneView` / `ScenePropertyPanel` / `LayerPanel` / `AxisIndicator` / `ViewCube` / `ScaleBar` / `MeasureTool` ([Drawing Extensions](#/liber-drawing)), plus `EChartsWidget` / `EChartsWidgetStrict` / `ChartManager` ([ECharts Charts](#/echarts), [Chart Extensions](#/liber-charts)).',
          'Chat and AI assistance: WebEngine streaming chat `StreamingChatView` ([Streaming Chat](#/chat-streaming)), pure Qt native conversation `ChatConversationView` / `ChatMessageWidget` / `CodeBlockWidget` / `ChatBubble` ([Native Chat](#/chat-native)), and native streaming `AssistantPanel` / `ToolCallCard` / `DiffView` / `ApprovalCard` / `CitationView` ([AI Extensions](#/liber-ai)).',
          'Windows and navigation: `TopNavigationFluentWindow` / `TopNavigationBar` and lite mode ([Top Navigation](#/top-navigation), [Navigation Extensions](#/liber-navigation)), `DrawerWindow` / `Drawer` ([Drawer Window](#/drawer-window)), `FluentHybridWindow` / `HybridSplashScreen` ([Hybrid Window](#/hybrid-window)), `MenuBar` / `MenuBarItem` ([Menu Bar](#/menu-bar)), [Window Extensions](#/liber-windows).',
          'Command system and tool panels: `VerticalCommandBar` / `ResponsiveCommandBar` / `MovableCommandBar` and `*CommandBarView` ([Command Bar](#/command-bar)), `CommandManager` / `CommandPalette` ([Command Extensions](#/liber-command)), `VerticalToolPanel` and multiple `ToolPanelView` ([Tool Panel](#/tool-panel)).',
          'Data, forms and layout: `SortableTableWidget` / `SortableTableView` ([Data Views](#/data-views)), `FluentDataGrid` / `PropertyGrid` / `FluentForm` with the file-manager composite page ([Data Extensions](#/liber-data)), `FluentSplitter` / `DragOnlySplitter` ([Splitters](#/splitter)), `AdaptiveLayout` / `AdaptiveGridLayout` / `ListDetailsView` / `FluentDockWidget` ([Layout Extensions](#/liber-layout)).',
          'Inputs, feedback, colors and icons: `LabelLineEdit` ([Text Inputs](#/text-inputs)), `ClickableSlider` / `ToolTipSlider` ([Sliders](#/sliders)), `NumberBox` / `UnitSpinBox` / `PathPicker` / `ChatInput` ([Input Extensions](#/liber-input)), `CircleColorPicker` / `ScreenColorPicker` / `ColorButton` / `ColorPalette` / `DropDownColorPalette` ([Color Pickers](#/color-pickers)), `StateView` / `EmptyState` / `Skeleton` / `StatusBadge` / `Tag` / `StatusBar` ([Feedback Extensions](#/liber-feedback)), `AntDesignIcon` (600) and `DrawIcon` (9) ([Extended Icons](#/extra-icons), [Icon Extensions](#/liber-icons)).',
          'Design tokens and stability: added semantic colors/sizes/three densities/reduced motion (`designTokens`, see [Common & Theme](#/common-utils)), optional lazy loading for `numpy`/`vispy`, Vispy `depth_mask` fixes, `BreadcrumbBar` pixel font-size fix and the unified desktop Gallery.'
        ]
      },
      {
        id: 'v1-11-3',
        heading: 'v1.11.3 (upstream baseline)',
        bullets: [
          'Fixed native shadow rendering issues of `ToolTip` on macOS ([Tooltips & Flyouts](#/flyout-menu)).',
          'Fixed disabled styles for dropdown menu buttons and `Pivot` navigation item positioning ([Navigation Widgets](#/navigation-widgets)).'
        ]
      },
      {
        id: 'v1-11-2',
        heading: 'v1.11.2 (upstream baseline)',
        bullets: [
          'New component: adaptive flow layout `AdaptiveFlowLayout` ([Cards & Layout](#/cards-layout)).',
          'New feature: support setting the maximum image resolution of `AcrylicBrush` ([Acrylic & Multimedia](#/material-media)).',
          'Fix: some dates could not be selected in `FastCalendarPicker` ([Date & Time](#/date-time)).'
        ]
      },
      {
        id: 'v1-11-0',
        heading: 'v1.11.0 (upstream baseline)',
        bullets: [
          'New component: added `FluentTitleBarButton` ([Fluent Windows](#/windows)).',
          'New features: added Polish translation ([Theme & Config](#/common-utils)); improved smooth scrolling performance on high-DPI screens ([Tabs & Scrolling](#/tabs-scroll)).'
        ]
      },
      {
        id: 'v1-10-5',
        heading: 'v1.10.5 (upstream baseline)',
        bullets: [
          'New component: added the `FluentWidget` component ([Fluent Windows](#/windows)).'
        ]
      },
      {
        id: 'v1-10-3',
        heading: 'v1.10.3 (upstream baseline)',
        bullets: [
          'New feature: remember collapsed state of sidebar navigation menus and improved `NavigationBar` indicator animation ([Navigation Widgets](#/navigation-widgets)).'
        ]
      },
      {
        id: 'v1-10-0',
        heading: 'v1.10.0 (upstream baseline)',
        bullets: [
          'New component: added `NavigationUserCard` ([Navigation Widgets](#/navigation-widgets)).',
          'New features: sidebar navigation group headers, continuous date-time scrolling ([Date & Time](#/date-time)), overloaded `FluentWindow` method for adding sub-interfaces ([Fluent Windows](#/windows)), improved indicator sliding animation and fixed tooltip stealing focus.'
        ]
      },
      {
        id: 'v1-9-2',
        heading: 'v1.9.2 (upstream baseline)',
        bullets: [
          'New feature: added quick group insertion to `ExpandGroupSettingCard` ([Setting Cards](#/settings)).',
          'Fix: fixed multi-column tree background painting and `FluentWindow` background when using WebEngine ([Fluent Windows](#/windows)).'
        ]
      },
      {
        id: 'v1-9-1',
        heading: 'v1.9.1 (upstream baseline)',
        bullets: [
          'Fixes: rounded menu styling, tooltip window staying on top ([Tooltips & Menus](#/flyout-menu)), style sheet manager iteration, color dialog cursor position ([Dialogs & MessageBoxes](#/dialogs)) and folder setting card font color ([Setting Cards](#/settings)).'
        ]
      },
      {
        id: 'v1-9-0',
        heading: 'v1.9.0 (upstream baseline)',
        bullets: [
          'New feature: added custom widget library font support ([Theme & Config](#/common-utils)).',
          'Fixes: empty icon layout on buttons, truncated menu shortcut text, macOS theme listener and `InfoBar` packaging RuntimeError ([Info Bars & Badges](#/feedback)).'
        ]
      },
      {
        id: 'v1-8-7',
        heading: 'v1.8.7 (upstream baseline)',
        bullets: [
          'Fix: multi-column tree background overlap ([Lists, Trees & Tables](#/data-views)).'
        ]
      },
      {
        id: 'v1-8-6',
        heading: 'v1.8.6 (upstream baseline)',
        bullets: [
          'New components: model-backed `ModelComboBox` and editable `EditableModelComboBox` ([Combo Boxes](#/combos)).',
          'Fixes: accordion collapse and table setting text color error ([Lists, Trees & Tables](#/data-views)).'
        ]
      },
      {
        id: 'v1-8-4',
        heading: 'v1.8.4 (upstream baseline)',
        bullets: [
          'New feature: dynamically show sidebar scrollbars ([Navigation Widgets](#/navigation-widgets)).',
          'Fixes: avatar size after updating the image ([Labels & Icons](#/labels-icons)) and layout when dynamically adding sidebar submenus.'
        ]
      },
      {
        id: 'v1-8-3',
        heading: 'v1.8.3 (upstream baseline)',
        bullets: [
          'Fixes: media player time formatting ([Acrylic & Multimedia](#/material-media)) and submenus overlapping the parent menu at screen edges ([Tooltips & Menus](#/flyout-menu)).'
        ]
      },
      {
        id: 'v1-8-2',
        heading: 'v1.8.2 (upstream baseline)',
        bullets: [
          'New features: disable `FluentWindow` popup animation ([Fluent Windows](#/windows)), customize scrollbar color and display mode ([Tabs & Scrolling](#/tabs-scroll)).',
          'Fixes: `Flyout` Chinese input method issue on macOS and `TreeWidget` / `TreeView` hover and collapse issues ([Lists, Trees & Tables](#/data-views)).'
        ]
      },
      {
        id: 'v1-8-1',
        heading: 'v1.8.1 (upstream baseline)',
        bullets: [
          'Fix: blurry icon fonts ([Labels & Icons](#/labels-icons)).'
        ]
      },
      {
        id: 'v1-8-0',
        heading: 'v1.8.0 (upstream baseline)',
        bullets: [
          'New features: icon fonts ([Labels & Icons](#/labels-icons)), custom colors for view/navigation/line edit/checkbox/radio/slider/switch/spin box/date picker ([Theme & Config](#/common-utils)), `ScrollArea` smooth scrolling mode ([Tabs & Scrolling](#/tabs-scroll)) and drag-mask dialogs ([Dialogs & MessageBoxes](#/dialogs)).',
          'Fixes: clicking the arrow on `TreeWidget` did not collapse it, and `FastCalendarPicker` did not respond after closing.'
        ]
      },
      {
        id: 'v1-7-7',
        heading: 'v1.7.7 (upstream baseline)',
        bullets: [
          'New feature: added Spanish translation ([Theme & Config](#/common-utils)).',
          'Fix: line edit completion issues ([Text & Label Inputs](#/text-inputs)).'
        ]
      },
      {
        id: 'v1-7-6',
        heading: 'v1.7.6 (upstream baseline)',
        bullets: [
          'New features: support removing `FluentWindow` sub-interfaces ([Fluent Windows](#/windows)) and resetting calendar/time pickers ([Date & Time](#/date-time)).'
        ]
      },
      {
        id: 'v1-7-5',
        heading: 'v1.7.5 (upstream baseline)',
        bullets: [
          'New features: added `InfoBar` desktop notifications ([Info Bars & Badges](#/feedback)) and updated tooltip styling ([Tooltips & Menus](#/flyout-menu)).',
          'Fixes: menu tooltips, duplicate media play button triggers and disabled icon color on `HyperlinkButton`.'
        ]
      },
      {
        id: 'v1-7-4',
        heading: 'v1.7.4 (upstream baseline)',
        bullets: [
          'New component: added `SimpleExpandGroupSettingCard` ([Setting Cards](#/settings)).',
          'New feature: support disabling combo box options ([Combo Boxes](#/combos)); fixed navigation bar scrolling and auto expansion, and `FastCalendarPicker` first-day selection.'
        ]
      },
      {
        id: 'v1-7-3',
        heading: 'v1.7.3 (upstream baseline)',
        bullets: [
          'Fix: table item tooltips not hiding promptly ([Lists, Trees & Tables](#/data-views)).'
        ]
      },
      {
        id: 'v1-7-2',
        heading: 'v1.7.2 (upstream baseline)',
        bullets: [
          'New features: repainted radio buttons ([Check Boxes & Toggles](#/selection)), table item tooltips ([Lists, Trees & Tables](#/data-views)) and line edit Error state ([Text & Label Inputs](#/text-inputs)).',
          'Fixes: `InfoBar` exiting the main process and macOS dark dialog focus frame.'
        ]
      },
      {
        id: 'v1-7-1',
        heading: 'v1.7.1 (upstream baseline)',
        bullets: [
          'New feature: avatar component supports display names ([Labels & Icons](#/labels-icons)).',
          'Fixes: `FlipView` rounded corner clipping ([Tabs & Scrolling](#/tabs-scroll)), `Pivot` layout, list/table non-selectable mode and setting card styling and height calculation.'
        ]
      },
      {
        id: 'v1-7-0',
        heading: 'v1.7.0 (upstream baseline)',
        bullets: [
          'New components: quick calendar picker `FastCalendarPicker` ([Date & Time](#/date-time)) and rich text browser `TextBrowser` ([Text & Label Inputs](#/text-inputs)).',
          'New features: system theme listener ([Theme & Config](#/common-utils)), combo box `activated` signal ([Combo Boxes](#/combos)), custom line edit actions, click-outside mask close and form validation for dialogs ([Dialogs & MessageBoxes](#/dialogs)), any-resolution `ImageLabel` and item text setters for `Pivot`/`BreadcrumbBar`.'
        ]
      },
      {
        id: 'v1-6-0',
        heading: 'v1.6.0 (upstream baseline)',
        bullets: [
          'New component: group card widget `GroupHeaderCardWidget` ([Cards & Layout](#/cards-layout)).',
          'New features: Russian translation ([Theme & Config](#/common-utils)), transparent scroll area background, `FlowLayout` insertion, lazy loading for `FlipView` ([Tabs & Scrolling](#/tabs-scroll)), default light background for `FluentWindow` and light/dark colors for `FluentIconBase`.',
          'Fixes: scroll event interception, `Pivot`/`SegmentedWidget` position offset, `VideoWidget` stop playback, dialog `QPainter::begin` and duplicate signals in `MessageBoxBase`.'
        ]
      }
    ]
  },

  {
    id: 'differences',
    title: 'Differences & Coverage',
    category: 'Getting Started',
    topGroup: 'guide',
    lead: 'This page preserves the module statistics and documentation coverage classification of the `1.11.3.post1` historical baseline relative to upstream `v1.11.3`; the current version is `2.0.0` (all 112 PRO parity extended widgets completed and 3 dedicated app subpackage pages filled in, 57 static pages). See [Changelog](#/changelog) for per-version details.',
    sections: [
      {
        id: 'module-diff',
        heading: 'Module Statistics vs. Upstream',
        table: {
          headers: ['Metric', 'Value', 'Notes'],
          rows: [
            ['Upstream `.py` file count (`upstream/PySide6` `d6f5a01`)', '103', 'Including `__init__.py` and `_rc/resource.py`'],
            ['Current branch `.py` file count (`HEAD`)', '189', '0 upstream files deleted'],
            ['Shared `.py` modules', '103', '85 modified, 18 unchanged'],
            ['New `.py` modules total', '86', '56 custom baseline + 30 new in M1-M9; full breakdown below']
          ]
        }
      },
      {
        id: 'added-groups',
        heading: 'Exact Breakdown of 86 New Modules (56 custom baseline + 30 new in M1-M9)',
        table: {
          headers: ['Module Path', 'New Files', 'Composition and Core Content'],
          rows: [
            ['`fluentkit/components/widgets/`', '25', 'Baseline 6 (`chat`, `command_bar_views`, `label_line_edit`, `menu_bar`, `tool_panel`, `tool_panel_views`) + 19 new in M3/M4/M6/M8 (`number_box`, `unit_spin_box`, `path_picker`, `chat_input`, `data_grid`, `property_grid`, `fluent_form`, `state_view`, `skeleton`, `status_badge`, `status_bar`, `tag`, `command_manager`, `command_palette`, `ai_cards`, `assistant_panel`, `diff_view`, `_m3_utils`, `_m4_utils`)'],
            ['`fluentkit/components/vispy/` + `vispy/drawing/`', '20', 'Baseline 14 (`VispyWidget2D/3D`, `DrawingView`, `InteractiveDrawingWidget`) + 6 new in M7/M9 (`scene_assets`, `scene_view`, `layer_panel`, `scene_overlays`, `measure_tool`, `scene_property_panel`)'],
            ['`fluentkit/components/charts/` + `charts/presets/` + `common/chart_resource.py`', '18', 'Baseline 17 + 1: `EChartsWidget`, `EChartsWidgetStrict`, `ChartManager` and the preset library'],
            ['`fluentkit/hybrid/`', '8', 'Baseline 8: `FluentHybridWindow`, `HybridSplashScreen` and QML bridge'],
            ['`fluentkit/components/layout/`', '5', 'Baseline 1 (`splitter.py`) + 4 new in M5 (`adaptive_layout`, `fluent_dock_widget`, `list_details_view`, `_m5_utils`)'],
            ['`fluentkit/components/dialog_box/`', '4', 'Baseline 4: `circle_color_picker`, `color_palette`, `color_picker_button`, `screen_color_picker`'],
            ['`fluentkit/components/chat_web/`', '3', 'Baseline 3: `__init__.py`, `chat_bridge`, `streaming_chat_view`'],
            ['`fluentkit/common/design_tokens.py`', '1', 'New in M2: unified semantic colors, sizes, three densities and reduced-motion tokens'],
            ['`fluentkit/components/navigation/`', '1', 'Baseline 1: `top_navigation_bar.py`'],
            ['`fluentkit/window/`', '1', 'Baseline 1: `drawer_window.py`']
          ]
        }
      },
      {
        id: 'coverage-policy',
        heading: 'Widget Inclusion and Exceptions',
        table: {
          headers: ['Category', 'Representative Classes / Symbols', 'Documentation Handling'],
          rows: [
            ['User-facing visual widgets', 'All button variants, inputs, navigation, feedback, data views, dialogs, setting cards, Vispy, ECharts, Chat, ToolPanel, etc.', 'Provide class-name anchors/aliases, matching preview images (family variants share a labeled composite image), API specs and examples'],
            ['Public compatibility aliases', '`ToggleButton` (`TogglePushButton`), `CodeBlock` (`CodeBlockWidget`), `QmlSplashScreen` (`HybridSplashScreen`)', 'Listed in the primary widget `aliases`, searchable and linking directly to the primary widget anchor'],
            ['Internal helper widgets / base classes', '`BreadcrumbItem`, `PivotItem`, `SegmentedItem`, `TabItem`, `CircleColorItem`, `FluentTitleBarButton`, `FluentLabelBase`, `MaskDialogBase`, `SplitWidgetBase`, `CommandButton`, `MoreToolsButton`, `LineEditButton`, `NavigationWidget`, `NavigationTreeWidgetBase`, `DragOnlySplitterHandle`, `FluentSplitterHandle`, `CollapseButton`, `PickerBase`, `PickerPanel`, `DatePickerBase`', 'Not given standalone pages as padding; mentioned only in parent widget documentation'],
            ['Non-visual / enum / management APIs', '`qconfig`, `Router`, `Theme`, `FluentTranslator`, `ChartManager`, `WEBENGINE_AVAILABLE`, `VISPY_AVAILABLE`, `DockPosition`, `ChatRole`', 'Signatures and complete usage given on the corresponding feature page']
          ]
        }
      },
      {
        id: 'roadmap-m1-m9',
        heading: 'M1-M9 Roadmap Milestones and Documentation Entries',
        paragraphs: [
          'The `103 / 86 / 189` counts above are complete statistics relative to `upstream/PySide6` (`d6f5a01` / v1.11.3) (56 custom baseline + 30 new in M1-M9). The main capabilities and documentation entries for M1-M9 are listed below (see [Changelog](#/changelog) for full version entries):'
        ],
        table: {
          headers: ['Milestone', 'Key Capabilities and Fixes', 'Docs Entries'],
          rows: [
            ['M1 Stability', 'Fixed `SortableTableWidget` data loss / tri-state sorting, `CommandBar` add/remove, `Drawer` resizing and theming, optional lazy loading for `numpy`/`vispy`, `ChartManager` signal leaks', 'See [Data](#/liber-data), [Commands](#/liber-command), [Charts](#/liber-charts)'],
            ['M2 Design system', 'Unified semantic colors/sizes/three densities/reduced motion (`designTokens`), `TopNavigationBar` lite mode and keyboard focus', 'See [Navigation](#/liber-navigation)'],
            ['M3 Common state and input', '`StateView`, `EmptyState`, `Skeleton`, `StatusBadge`, `Tag`, `StatusBar`, `NumberBox`, `UnitSpinBox`, `PathPicker`', 'See [Feedback](#/liber-feedback), [Inputs](#/liber-input)'],
            ['M4 Data and forms', '`FluentDataGrid` (with optional row height / alternating background / divider configuration), `PropertyGrid`, `FluentForm`', 'See [Data](#/liber-data)'],
            ['M5 Professional layout', '`AdaptiveLayout`, `AdaptiveGridLayout`, `AdaptivePanel`, `ListDetailsView`, `FluentDockWidget`', 'See [Layout](#/liber-layout)'],
            ['M6 Command system', '`CommandManager`, `CommandPalette`, responsive overflow `CommandBar`', 'See [Commands](#/liber-command)'],
            ['M7 Engineering visualization', '`read_asset`, `VispySceneView`, `LayerPanel`, `AxisIndicator`/`ViewCube`/`ScaleBar`, `MeasureTool` and GL `depth_mask` leak fix', 'See [Drawing](#/liber-drawing)'],
            ['M8 AI assistance', 'Native streaming `AssistantPanel`, `ChatInput`, `SuggestionCard`, `ToolCallCard`, `DiffView`, `ApprovalCard`, `CitationView`', 'See [AI](#/liber-ai)'],
            ['M9 Unified Gallery and docs sync', 'Established the unified desktop Gallery (53 original demos: 17 official + 5 enhanced + 31 custom), file-manager composite page, `ScenePropertyPanel` 3D property linkage, `AntDesignIcon`/`DrawIcon` icon browser, `EChartsWidget` config mount fix and docs sync; desktop navigation now uses 13 functional categories and control-level entries compatible with M14-M16 extensions, while the docs site keeps its original 11 groups, legacy routes and screenshot paths; Windows demo installers distributed via GitHub Releases', 'See [Data](#/liber-data), [Drawing](#/liber-drawing), [Icons](#/liber-icons), [Windows](#/liber-windows), [Install from Source](#/source-install)']
          ]
        }
      },
      {
        id: 'pro-coverage',
        heading: 'Same-name / Equivalent PRO Widget Comparison',
        paragraphs: [
          'Beyond all open-source controls, this custom edition provides 10 widgets with the same names as the original site PRO widgets and 9 functionally equivalent or more complete implementations (excluding drag-and-drop upload components; `PathPicker` currently supports click-to-browse path selection only):'
        ],
        table: {
          headers: ['Status', 'Original PRO Class', 'Implementation in This Repository', 'Docs Entry'],
          rows: [
            ['Same name implemented', '`CircleColorPicker`', '`CircleColorPicker`', '[Extended Color Pickers](#/color-pickers)'],
            ['Same name implemented', '`DropDownColorPalette`', '`DropDownColorPalette` / `ColorPalette`', '[Extended Color Pickers](#/color-pickers)'],
            ['Same name implemented', '`ScreenColorPicker`', '`ScreenColorPicker`', '[Extended Color Pickers](#/color-pickers)'],
            ['Same name implemented', '`Drawer`', '`Drawer` / `DrawerWindow`', '[Drawer Window](#/drawer-window)'],
            ['Same name implemented', '`LabelLineEdit`', '`LabelLineEdit`', '[Text & Label Inputs](#/text-inputs)'],
            ['Same name implemented', '`MenuBar`', '`MenuBar` / `MenuBarItem`', '[Menu Bar](#/menu-bar)'],
            ['Same name implemented', '`Skeleton`', '`Skeleton` / `SkeletonShape` (base class and shapes, without preset article-skeleton subclasses)', '[Feedback Extensions](#/liber-feedback)'],
            ['Same name implemented', '`Tag`', '`Tag` / `TagVariant`', '[Feedback Extensions](#/liber-feedback)'],
            ['Same name implemented', '`ToolTipSlider`', '`ToolTipSlider`', '[Sliders & Numeric Inputs](#/sliders)'],
            ['Same name implemented', '`TopNavigationBar`', '`TopNavigationBar` (full and lite modes)', '[Top Navigation](#/top-navigation)'],
            ['Equivalent / similar', '`ChartWidget`', '`EChartsWidget` / `EChartsWidgetStrict` + `ChartManager`', '[ECharts Charts](#/echarts)'],
            ['Equivalent / similar', '`ChatTextEdit` / `SimpleChatTextEdit`', '`ChatInput`', '[AI Assistant & Cards](#/liber-ai)'],
            ['Equivalent / similar', '`ChatWidget`', '`ChatConversationView` / `StreamingChatView` / `AssistantPanel`', '[Native Chat](#/chat-native) / [Streaming Chat](#/chat-streaming)'],
            ['Equivalent / similar', '`DropDownColorPicker`', '`ColorPickerFlyoutView` / `ColorButton` / `ColorDialogButton`', '[Extended Color Pickers](#/color-pickers)'],
            ['Equivalent / similar', '`EmptyStatusWidget`', '`EmptyState` / `StateView`', '[Feedback Extensions](#/liber-feedback)'],
            ['Equivalent / similar', '`SlideAniStackedWidget`', '`TransitionStackedWidget` / `EntranceTransitionStackedWidget` / `DrillInTransitionStackedWidget`', '[Tabs & Scrolling](#/tabs-scroll)'],
            ['Equivalent / similar', '`Splitter`', '`FluentSplitter` / `DragOnlySplitter`', '[Splitters](#/splitter)'],
            ['Equivalent / similar', '`TopFluentWindow`', '`TopNavigationFluentWindow`', '[Top Navigation](#/top-navigation)']
          ]
        }
      },
      {
        id: 'runtime-boundaries',
        aliases: ['preview-coverage'],
        heading: 'Current Verification Boundaries',
        bullets: [
          'All static preview images are real rendered screenshots from the current source; main button variants, top navigation, drawer window, native and WebEngine streaming chat, and command bar / tool panel View wrappers all have corresponding previews.',
          'Some examples running on optional dependencies are constrained by environment boundaries: real OpenGL rendering for `VispyWidget2D/3D` and `InteractiveDrawingWidget` requires users to install `[full]` and verify in a desktop environment with GPU/OpenGL support.',
          '`EChartsWidget` requires `QtWebEngine` and must be instantiated with a valid `QWidget` parent; final chart interaction rendering on Windows desktop and offscreen is best verified with `tests/echarts_test.py`.',
          'The `ScreenColorPicker` preview shows the trigger control; clicking opens a fullscreen magnifier color-picking overlay (supports mouse-wheel zoom and `Esc` to cancel) and must be experienced on a real desktop.'
        ]
      },
      {
        id: 'ext-pro-parity-112',
        heading: 'Complete Extended Coverage (112 PRO Parity Widgets)',
        paragraphs: [
          'All 112 original site PRO parity widgets are implemented in `fluentkit` with unit tests and Liber Gallery interactive previews, synced by category to the corresponding docs pages and real Qt-rendered overview images. Together with the existing 10 same-name and 9 equivalent/similar implementations, the full original 131-item PRO widget list is covered.'
        ],
        table: {
          headers: ['Docs Page', 'New Widgets', 'Main Widgets'],
          rows: [
            ['[Buttons](#/buttons)', '13', '`FilledPushButton`, `OutlinedPushButton`, `TextPushButton`, `RoundPushButton`, `GlassPushButton`, `LuminaPushButton`, `HyperlinkToolButton`, `TransparentCircleToolButton`, `Chip`, etc.'],
            ['[Check Boxes & Toggles](#/selection)', '2', '`SubtitleCheckBox`, `SubtitleRadioButton`'],
            ['[Combo Boxes](#/combos)', '5', '`FontComboBox`, `MultiSelectionComboBox`, `TransparentComboBox`, `TreeComboBox`, `MultiSelectionTreeComboBox`'],
            ['[Sliders & Numeric Inputs](#/sliders)', '1', '`RangeSlider`'],
            ['[Text & Label Inputs](#/text-inputs)', '6', '`CodeEdit`, `PinBox`, `TokenLineEdit`, `OutlinedTextEdit`, `OutlinedPlainTextEdit`, `OutlinedTextBrowser`'],
            ['[Cards & Layout](#/cards-layout)', '4', '`WaterfallLayout`, `AccentCardWidget`, `DashboardCardWidget`, `ContentDashboardCardWidget`'],
            ['[Fluent Windows](#/windows)', '5', '`FilledFluentWindow`, `FilledMSFluentWindow`, `FilledSplitFluentWindow`, `FluentMainWindow`, `GuideWindow`'],
            ['[Navigation Widgets](#/navigation-widgets)', '6', '`FilledNavigationBar`, `FilledMSNavigationBar`, 4 `LiteFilter` variants'],
            ['[Info Bars & Badges](#/feedback)', '13', '`Toast`, `ProgressToast`, `IndeterminateProgressToast`, `SimpleToastView`, `ProgressInfoBar`, `RoundProgressInfoBar`, `NoInternetStatusWidget`, 3 skeleton variants and 3 rating components'],
            ['[Progress Indicators](#/progress)', '6', '`FilledProgressBar`, `ProgressPushButton`, `IndeterminateProgressPushButton`, `StepProgressBar`, `MultiSegmentProgressRing`, `RadialGauge`'],
            ['[Lists, Trees & Tables](#/data-views)', '12', '`RoundList*`, `TransparentRoundList*`, `CategoryCardList*`, `RoundTable*`, `LineTable*`, `GridTable*`'],
            ['[Tabs, Paging & Scrolling](#/tabs-scroll)', '9', '`RoundTabBar`, `RoundTabWidget`, `Pager`, 3 `Carousel` variants, `TimeLineWidget`, `TimeLineCard`, `ToolBox`'],
            ['[Date & Time](#/date-time)', '3', '`ProCalendarPicker`, `RangeCalendarPicker`, `CalendarTimePicker`'],
            ['[Dialogs & MessageBoxes](#/dialogs)', '5', '`FlyoutDialog`, `TopNavigationDialog`, `IndeterminateProgressRingDialog`, `ShortcutPicker`, `ShortcutDialog`'],
            ['[Setting Cards](#/settings)', '6', '`MultiSelectionComboBoxSettingCard`, `ShortcutSettingCard`, 4 color setting cards'],
            ['[Extended Color Pickers](#/color-pickers)', '5', '`CustomDropDownColorPalette`, `CustomDropDownColorPicker`, 3 `CircleColorPicker` variants'],
            ['[Acrylic & Multimedia](#/material-media)', '11', '`AvatarPicker`, `ImageCropper`, `ImageComparisonSlider`, `ImageMagnifierWidget`, `TextWatermarkWidget`, `ImageWatermarkWidget`, `AudiowaveformWidget`, 4 drag-and-drop selectors']
          ]
        }
      },
      {
        id: 'm18-m29-and-subpackages',
        heading: 'M18-M29 Evolution and App Subpackage Coverage Matrix (1.11.3.post6)',
        paragraphs: [
          'In addition to the 731 exports in top-level `fluentkit.__all__`, the `1.11.3.post6` documentation site has verified and completed item-by-item coverage for the following standalone app subpackages, workflow examples and internal/compatibility symbols:'
        ],
        table: {
          headers: ['Module / Subpackage', 'Exports', 'Docs Entry', 'Notes'],
          rows: [
            ['`fluentkit.components.data_workspace`', '54', '[Data Workspace & App Workflows](#/data-workspace)', 'M14 tree/frozen columns/filter/property inspector, M22 guards and cache, M28 `RemoteSearchSelector` & `AsyncFormWizard`'],
            ['`fluentkit.components.workspace`', '38', '[Workspace & Docking Shell](#/workspace-tools)', 'M14 multi-document tabs, snapshot presets, responsive workspace, auto-hide docking, undo/redo, task/log/notification centers'],
            ['`fluentkit.components.conversations`', '60', '[Multi-session AI Workspace](#/ai-conversations)', 'M16 virtual message list, editable approvals, attachments, 3D scene references, event coordinator and replayer'],
            ['`fluentkit.components.theme_designer`', '3', '[Theme & Styling](#/theme)', 'M13 dual-pane Theme Designer and state specimen panel'],
            ['`examples.app_workflows`', '10', '[M22/M28 Examples](#/data-workspace/AppWorkflows)', '100k-row batch editing, drag-import pipeline, remote search selector and async form step wizard'],
            ['`fluentkit.common.material_*` / `window.material_controller`', '40+', '[Common & Theme](#/common-utils/WindowMaterialAPIs)', 'Unified window material modes, policy probing, surface role/state resolution and native DWM controller'],
            ['`fluentkit.components.vispy.drawing` / `workbench`', '76 / 40', '[Vispy Drawing](#/vispy/DrawingWorkbenchAPI)', 'Feature zone `Z`, blank canvas, path direction/auto-station, base map registration, `ColorPopover` and extension protocol'],
            ['`fluentkit.components.vispy.{streaming,surface_picker,scene_project,io_ext}`', '80+', '[M15 Engineering 3D Extensions](#/vispy/VispyM15Extensions)', 'Chunked point-cloud streaming and budgets, surface picking/clip planes, scene project save/relink and OBJ/XYZ/LAS extension loading']
          ]
        },
        bullets: [
          'Explicit exclusions (no standalone widget pages): (1) top-level module re-exports (`color_dialog`, `flow_layout`, `router`, `animation`, `image_utils`, etc., which are in-package submodule references rather than widget classes); (2) Python standard library / Qt re-exports (`List`, `Path`, `Signal`, `deepcopy`, `qVersion`, `QT_VERSION`, `ALERT`); (3) internal sub-widgets / handles / base classes (`CircleColorItem`, `FluentSplitterHandle`, `DragOnlySplitterHandle`, `MoreToolsButton`, `LineEditButton`, `TabItem`, `PickerPanel`, `SplitWidgetBase`), documented only on the parent widget page or here; (4) public compatibility aliases `ToggleButton` (i.e. `TogglePushButton`), `CodeBlock` (i.e. `CodeBlockWidget`), `QmlSplashScreen` (i.e. `HybridSplashScreen`) are listed in the primary widgets aliases and searchable directly.'
        ]
      }
    ]
  },

  {
    id: 'icon',
    title: 'Icon Guide',
    category: 'Common & Extended Icons',
    topGroup: 'official',
    module: 'fluentkit.common.icon',
    importHint: 'from fluentkit import FluentIcon, FluentIconBase, ColoredFluentIcon, IconWidget',
    origin: 'official',
    lead: 'A complete guide to the built-in `FluentIcon` set (174 icons), adapting icons for native Qt widgets, recoloring and `ColoredFluentIcon`, custom SVG enums and icon fonts, and the SVG bitmap cache. For the extended icon libraries see [AntDesignIcon & DrawIcon](#/extra-icons); for the `IconWidget` display component see [Labels & Icons](#/labels-icons).',
    sections: [
      {
        id: 'builtin-icons',
        heading: 'Built-in FluentIcon and Extended Icon Libraries',
        paragraphs: [
          '`FluentIcon` bundles 174 vector SVG icons that automatically switch colors with light/dark themes and can be passed directly to `PushButton`, `ToolButton`, `Action`, `NavigationInterface`, `IconWidget` and all other Fluent widgets. The official Gallery aggregate demo entry `official-icons` corresponds to `examples.gallery.app.view.icon_interface.IconInterface`.',
          'In addition, the custom edition adds two extended icon enums in `fluentkit.common.icon` that inherit from `FluentIconBase`: `AntDesignIcon` (600 icons) and `DrawIcon` (9 drawing-tool icons). See [AntDesignIcon & DrawIcon](#/extra-icons) and [Icon Library Browser](#/liber-icons).'
        ],
        table: {
          headers: ['Icon Class / Tool', 'Count / Purpose', 'Import Path'],
          rows: [
            ['`FluentIcon`', '174 official Fluent SVG icons', '`from fluentkit import FluentIcon`'],
            ['`AntDesignIcon`', '600 Ant Design SVG icons (e.g. `ZOOMIN`, `API`)', '`from fluentkit import AntDesignIcon`'],
            ['`DrawIcon`', '9 2D drawing icons (`LINE`, `RECTANGLE`, etc.)', '`from fluentkit import DrawIcon`'],
            ['`Icon` / `toQIcon`', 'Convert any `FluentIconBase` or path to `QIcon`', '`from fluentkit import Icon` / `from fluentkit.common.icon import toQIcon`']
          ]
        },
        codeBlocks: [
          {
            title: 'Use built-in icons in Fluent widgets',
            lang: 'python',
            kind: 'snippet',
            code: `from fluentkit import PushButton, ToolButton, Action, FluentIcon, Theme

btn = PushButton(FluentIcon.FOLDER, "Open folder")
tool = ToolButton(FluentIcon.SETTING)
action = Action(FluentIcon.SAVE, "Save")

# Explicitly export the QIcon for a specific theme
light_qicon = FluentIcon.GITHUB.icon(Theme.LIGHT)
dark_qicon = FluentIcon.GITHUB.icon(Theme.DARK)`
          }
        ]
      },
      {
        id: 'native-qt',
        heading: 'Adapting Native Qt Widgets',
        paragraphs: [
          'Native `QPushButton`, `QToolButton` and `QAction` take a `QIcon` rather than an enum object. Calling `icon.icon()` or `icon.qicon()` produces a `QIcon` that repaints with the theme automatically (implemented internally via `FluentIconEngine`). If the button sits on an inverted background (such as an accent-colored surface), call `qicon(reverse=True)` to invert the icon color automatically.'
        ],
        codeBlocks: [
          {
            title: 'Pass icons to native QPushButton / QAction',
            lang: 'python',
            kind: 'snippet',
            code: `from PySide6.QtGui import QAction
from PySide6.QtWidgets import QPushButton
from fluentkit import FluentIcon

native_btn = QPushButton(FluentIcon.SEARCH.icon(), "Native button")
# Pass reverse=True so the icon inverts between light and dark themes
act = QAction(FluentIcon.ADD.qicon(reverse=True), "New")`
          }
        ]
      },
      {
        id: 'custom-svg-color',
        heading: 'Custom Icons, Recoloring and Icon Fonts',
        bullets: [
          'One-off recoloring: `FluentIcon.HEART.colored(lightColor, darkColor)` returns a `ColoredFluentIcon` that renders the corresponding color in light/dark themes automatically.',
          'Custom SVG icon sets: inherit `FluentIconBase` and override `path(self, theme=Theme.AUTO) -> str` to return a local or Qt resource path (such as `:/icons/...`).',
          'Custom icon fonts: inherit `FluentFontIconBase`, implement `path()` and `iconNameMapPath()`, and create vector glyph icons via `fromName()` and `bold()`.',
          'SVG render cache: `fluentkit.common.icon` provides `isSvgCacheEnabled()`, `setSvgCacheEnabled()`, `configureSvgCache()`, `clearSvgCache()` and `svgCacheStats()` to control and monitor the SVG bitmap cache (default limit 8 MB).'
        ],
        codeBlocks: [
          {
            title: 'Recolored icons and a custom FluentIconBase enum',
            lang: 'python',
            kind: 'snippet',
            code: `from enum import Enum
from PySide6.QtGui import QColor
from fluentkit import FluentIcon, FluentIconBase, Theme, ToolButton

# 1. Assign light/dark theme colors to a built-in icon
fav_icon = FluentIcon.HEART.colored(QColor("#e81123"), QColor("#ff5b6e"))
fav_btn = ToolButton(fav_icon)

# 2. Custom SVG icon enum
class AppIcon(FluentIconBase, Enum):
    LOGO = "logo"

    def path(self, theme=Theme.AUTO):
        suffix = "dark" if theme == Theme.DARK else "light"
        return f":/app/icons/{self.value}_{suffix}.svg"`
          }
        ]
      }
    ]
  },

  {
    id: 'theme',
    title: 'Theme & Styling',
    category: 'Common & Extended Icons',
    topGroup: 'official',
    module: 'fluentkit.common.{style_sheet, theme_listener, font, design_tokens}',
    importHint: 'from fluentkit import setTheme, setThemeColor, Theme, SystemThemeListener, setCustomStyleSheet',
    origin: 'official',
    lead: 'Systematically covers light/dark/follow-system theme modes, accent colors, Windows native title bar dark sync, custom QSS style sheets, global fonts and the M13 Theme Designer. For a quick API overview see [Theme, Config & Router](#/common-utils).',
    sections: [
      {
        id: 'switch-theme',
        heading: 'Switch Theme and Theme Color',
        paragraphs: [
          'Use `setTheme(Theme.LIGHT | Theme.DARK | Theme.AUTO, save=False, lazy=False)` and `toggleTheme()` to switch the global light/dark mode; use `setThemeColor(color, save=False, lazy=False)` to change the accent color; widgets repaint automatically and refresh QSS.',
          'When the theme changes, the built-in `qconfig.themeChanged` hook automatically syncs the Windows native title bar dark appearance through `applyNativeWindowFrameTheme`.'
        ],
        codeBlocks: [
          {
            title: 'Theme and accent color switching example',
            lang: 'python',
            kind: 'snippet',
            code: `from PySide6.QtGui import QColor
from fluentkit import (
    Theme, setTheme, toggleTheme, setThemeColor,
    isDarkTheme, isDarkThemeMode, themeColor,
)

setTheme(Theme.DARK)            # Switch to the dark theme immediately
setThemeColor(QColor("#009faa"))  # A "#009faa" string also works
toggleTheme()                   # Toggle between light and dark
print("dark?", isDarkTheme(), "mode dark?", isDarkThemeMode(), "accent:", themeColor().name())`
          }
        ]
      },
      {
        id: 'follow-system',
        heading: 'Follow the System Theme (SystemThemeListener)',
        paragraphs: [
          '`setTheme(Theme.AUTO)` matches the operating system light/dark preference at startup; to react live to system theme changes while the app runs, start the `SystemThemeListener` background thread and call `terminate()` when the window closes.'
        ],
        codeBlocks: [
          {
            title: 'Listen for system light/dark changes',
            lang: 'python',
            kind: 'snippet',
            code: `from fluentkit import FluentWindow, SystemThemeListener, Theme, setTheme

class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        setTheme(Theme.AUTO)
        self.themeListener = SystemThemeListener(self)
        self.themeListener.start()

    def closeEvent(self, e):
        self.themeListener.terminate()
        self.themeListener.deleteLater()
        super().closeEvent(e)`
          }
        ]
      },
      {
        id: 'custom-qss',
        heading: 'Custom Style Sheets and Dynamic Refresh',
        paragraphs: [
          'Calling `widget.setStyleSheet(...)` directly overrides the widget built-in Fluent QSS. Prefer `setCustomStyleSheet(widget, lightQss, darkQss)`, `CustomStyleSheet(widget)` or `StyleSheetFile(path)` / `FluentStyleSheet` so custom styles layer correctly with theme switching.',
          'Performance and debugging interfaces: `fluentkit.common.style_sheet` provides `batchStyleSheetUpdates()` to batch and coalesce refreshes, and `setStyleSheetDevMode(True)` to read the packaged `_rc/qss/` source files directly during development.'
        ],
        codeBlocks: [
          {
            title: 'Layer light/dark custom QSS on a widget',
            lang: 'python',
            kind: 'snippet',
            code: `from fluentkit import PushButton, setCustomStyleSheet, StyleSheetFile
from fluentkit.common.style_sheet import addStyleSheet

btn = PushButton("Custom rounded button")
setCustomStyleSheet(
    btn,
    "PushButton { border-radius: 10px; background: #e6f7f8; }",
    "PushButton { border-radius: 10px; background: #163338; }",
)

# You can also append a custom .qss file (preserved across theme switches)
# addStyleSheet(btn, StyleSheetFile("styles/custom.qss"))`
          }
        ]
      },
      {
        id: 'font-and-designer',
        heading: 'Global Fonts, Design Tokens and Theme Designer',
        bullets: [
          'Font helpers (`fluentkit.common.font`): `getFont(fontSize=14, weight=QFont.Normal)`, `setFont(widget, fontSize=14, weight=QFont.Normal)`, `setFontFamilies(families)`, `fontFamilies()`, `fontPixelSize(font)`.',
          'Design tokens (M2/M13): supports `setDensity(DensityMode.COMPACT | STANDARD | COMFORTABLE)`, `setReducedMotion(bool)`, `resetDesignTokens()`.',
          'Theme Designer subpackage (not a top-level export): use `from fluentkit.components.theme_designer import ThemeDesignerWidget, ThemeDesignerDialog, StateSpecimenPanel` to embed it in an app or open it as a dialog to visually debug semantic colors, density, motion and material previews.'
        ],
        codeBlocks: [
          {
            title: 'Configure fonts and open the Theme Designer',
            lang: 'python',
            kind: 'snippet',
            code: `from fluentkit import DensityMode, setDensity, setFontFamilies
from fluentkit.components.theme_designer import ThemeDesignerDialog

setFontFamilies(["Segoe UI", "Microsoft YaHei", "PingFang SC"])
setDensity(DensityMode.STANDARD)

# parent must be a valid main window
# dlg = ThemeDesignerDialog(parent=window)
# dlg.exec()`
          }
        ]
      }
    ]
  },

  {
    id: 'config',
    title: 'QConfig Configuration',
    category: 'Common & Extended Icons',
    topGroup: 'official',
    module: 'fluentkit.common.config',
    importHint: 'from fluentkit import QConfig, ConfigItem, OptionsConfigItem, RangeConfigItem, ColorConfigItem, qconfig',
    origin: 'official',
    lead: 'Build type-safe application configuration models with `QConfig`, `ConfigItem`, validators and serializers, and bind them directly to setting cards for automatic JSON persistence. See [Setting Cards](#/settings) for the related cards.',
    sections: [
      {
        id: 'config-design',
        heading: 'Core Concepts and Types',
        paragraphs: [
          'A configuration item consists of `group`, `name`, `default`, `validator` (validity check and automatic correction) and `serializer` (JSON serialization/deserialization). The global singleton `qconfig` already includes five framework config items: `themeMode`, `themeColor`, `fontFamilies`, `windowEffect` and `windowMaterial`.'
        ],
        table: {
          headers: ['Type', 'Purpose', 'Paired Validators / Serializers'],
          rows: [
            ['`ConfigItem`', 'Generic string, boolean, path or list config item', '`BoolValidator`, `FolderValidator`, `FolderListValidator`'],
            ['`OptionsConfigItem`', 'Enum or fixed-option config item', '`OptionsValidator`, `EnumSerializer`'],
            ['`RangeConfigItem`', 'Numeric config item with lower/upper bounds', '`RangeValidator(min, max)`'],
            ['`ColorConfigItem`', '`QColor` hex color config item', 'Built-in `ColorValidator` and `ColorSerializer`']
          ]
        }
      },
      {
        id: 'config-usage',
        heading: 'Modeling, Loading and Binding to Setting Cards',
        paragraphs: [
          'Subclass `QConfig` and declare class attributes to define application configuration. Call `qconfig.load(path, cfg)` at startup to load JSON (missing files or fields fall back to defaults automatically); read and write with `qconfig.get(item)` / `qconfig.set(item, value, save=True)`, and listen to `item.valueChanged`, `qconfig.themeChanged` or `qconfig.appRestartSig`.'
        ],
        codeBlocks: [
          {
            title: 'Complete QConfig modeling and persistence example',
            lang: 'python',
            kind: 'snippet',
            code: `from enum import Enum
from fluentkit import (
    QConfig, ConfigItem, OptionsConfigItem, RangeConfigItem, ColorConfigItem,
    BoolValidator, OptionsValidator, RangeValidator, EnumSerializer,
    qconfig, SwitchSettingCard, FluentIcon,
)

class ExportFormat(Enum):
    PNG = "png"
    SVG = "svg"

class AppConfig(QConfig):
    autoSave = ConfigItem("General", "AutoSave", True, BoolValidator())
    dpiScale = RangeConfigItem("Display", "DpiScale", 100, RangeValidator(75, 200))
    exportFormat = OptionsConfigItem(
        "Export", "Format", ExportFormat.PNG,
        OptionsValidator(ExportFormat), EnumSerializer(ExportFormat),
        restart=False,
    )
    accentColor = ColorConfigItem("Theme", "Accent", "#009faa")

cfg = AppConfig()
qconfig.load("config/app_config.json", cfg)

# Read and modify (validated automatically, then written to JSON)
print("autoSave:", qconfig.get(cfg.autoSave))
qconfig.set(cfg.dpiScale, 125)

# Bind directly to a setting card
auto_save_card = SwitchSettingCard(
    icon=FluentIcon.SAVE,
    title="Auto save",
    content="Write local configuration automatically after edits",
    configItem=cfg.autoSave,
)`
          }
        ]
      }
    ]
  },

  {
    id: 'designer',
    title: 'Qt Designer Promoted Widgets',
    category: 'Getting Started',
    topGroup: 'guide',
    origin: 'official',
    lead: 'For developers laying out UIs visually with Qt Designer (`.ui` files): how to promote native Qt widgets to `fluentkit` widgets and compile them with `pyside6-uic`.',
    sections: [
      {
        id: 'designer-promote',
        heading: 'Basic Widget Promotion Steps',
        bullets: [
          '1. Drag a semantically matching native base widget into Qt Designer (see the table below).',
          '2. Right-click the widget and choose "Promote to...".',
          '3. Enter the target Fluent class name (such as `PushButton`, `LineEdit`, `CardWidget`) as the "Promoted class name", and enter `fluentkit` as the "Header file" (for subpackage widgets enter the actual submodule path, such as `fluentkit.components.material`).',
          '4. Check "Global include", then click "Add" and "Promote".',
          '5. Generate Python code with `pyside6-uic main_window.ui -o ui_main_window.py` and import it directly.'
        ],
        table: {
          headers: ['Qt Designer Base Class', 'Promote to Fluent Widget', 'Header'],
          rows: [
            ['`QPushButton`', '`PushButton`, `PrimaryPushButton`, `TransparentPushButton`, `HyperlinkButton`, `ToggleButton`', '`fluentkit`'],
            ['`QToolButton`', '`ToolButton`, `PrimaryToolButton`, `TransparentToolButton`', '`fluentkit`'],
            ['`QLineEdit`', '`LineEdit`, `SearchLineEdit`, `PasswordLineEdit`, `LabelLineEdit`', '`fluentkit`'],
            ['`QComboBox`', '`ComboBox`, `EditableComboBox`, `ModelComboBox`', '`fluentkit`'],
            ['`QCheckBox` / `QRadioButton`', '`CheckBox` / `RadioButton`', '`fluentkit`'],
            ['`QSlider` / `QSpinBox`', '`Slider`, `ToolTipSlider` / `SpinBox`, `CompactSpinBox`', '`fluentkit`'],
            ['`QLabel`', '`BodyLabel`, `TitleLabel`, `SubtitleLabel`, `CaptionLabel`, `StrongBodyLabel`', '`fluentkit`'],
            ['`QFrame` / `QWidget`', '`CardWidget`, `ElevatedCardWidget`, `SimpleCardWidget`, `HeaderCardWidget`', '`fluentkit`'],
            ['`QScrollArea`', '`ScrollArea`, `SmoothScrollArea`, `SingleDirectionScrollArea`', '`fluentkit`'],
            ['`QListWidget` / `QTableWidget` / `QTreeWidget`', '`ListWidget` / `TableWidget`, `SortableTableWidget` / `TreeWidget`', '`fluentkit`']
          ]
        }
      },
      {
        id: 'designer-example',
        heading: 'Loading the Compiled UI',
        paragraphs: [
          'When a `.ui` file contains Fluent widget promotion records, the generated `Ui_*.py` automatically emits `from fluentkit import ...` at the bottom. When using a `.ui` inside a `FluentWindow` subpage, set the subpage root widget to a plain `QWidget` and give it a unique `objectName`.'
        ],
        codeBlocks: [
          {
            title: 'Compile and mount a UI file example',
            lang: 'shell',
            code: `pyside6-uic pages/home.ui -o pages/ui_home.py`
          },
          {
            title: 'Mount a subpage in FluentWindow',
            lang: 'python',
            kind: 'snippet',
            code: `from PySide6.QtWidgets import QWidget
from fluentkit import FluentWindow, FluentIcon
# from pages.ui_home import Ui_HomePage

class HomePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("homePage")
        # self.ui = Ui_HomePage()
        # self.ui.setupUi(self)

class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        self.addSubInterface(HomePage(self), FluentIcon.HOME, "Home")`
          }
        ]
      }
    ]
  },

  {
    id: 'i18n',
    title: 'Internationalization & Translation',
    category: 'Getting Started',
    topGroup: 'guide',
    module: 'fluentkit.common.translator',
    importHint: 'from fluentkit import FluentTranslator',
    origin: 'official',
    lead: 'How to use `FluentTranslator` to load the library built-in multilingual translations, and how to combine it with your own `.qm` files for full internationalization.',
    sections: [
      {
        id: 'i18n-builtin',
        heading: 'Built-in Language Packs and FluentTranslator',
        paragraphs: [
          '`FluentTranslator` inherits from `QTranslator` and automatically loads `:/qm/i18n/fluentkit.<locale>.qm` on construction. When no `locale` is passed it defaults to the system `QLocale()`. This repository currently bundles the following 8 language resources (under `fluentkit/_rc/i18n/`):'
        ],
        bullets: [
          'Chinese: `zh_CN`, `zh_TW`, `zh_HK`',
          'English / European languages: `en_US`, `es_ES`, `pl_PL`, `ru_RU`',
          'Arabic: `ar_AR` (`FluentTranslator` supports language-level fallback, so Arabic regional locales such as `ar_EG` and `ar_SA` automatically fall back to `fluentkit.ar_AR.qm`)'
        ]
      },
      {
        id: 'i18n-usage',
        heading: 'Load Both Library and Application Translations',
        paragraphs: [
          'Always install `FluentTranslator` and your application `QTranslator` on the `QApplication` instance **before** creating any window or widget. To let users switch languages with `QConfig`, store the language code and install the translator for that `QLocale` after restart.'
        ],
        codeBlocks: [
          {
            title: 'Load the built-in FluentTranslator and a custom .qm',
            lang: 'python',
            kind: 'snippet',
            code: `import sys
from PySide6.QtCore import QLocale, QTranslator
from PySide6.QtWidgets import QApplication
from fluentkit import FluentTranslator

app = QApplication(sys.argv)

# 1. Install the built-in fluentkit translation (force Simplified Chinese here, or omit to follow the system)
locale = QLocale(QLocale.Chinese, QLocale.China)
fluent_translator = FluentTranslator(locale)
app.installTranslator(fluent_translator)

# 2. Install the application own translation file
app_translator = QTranslator()
if app_translator.load(f":/app/i18n/myapp.{locale.name()}.qm"):
    app.installTranslator(app_translator)`
          }
        ]
      },
      {
        id: 'i18n-extract',
        heading: 'Extract and Compile Application Translations',
        codeBlocks: [
          {
            title: 'PySide6 translation file generation commands',
            lang: 'shell',
            code: `# Extract translatable strings from source into a .ts file
pyside6-lupdate main.py -ts i18n/myapp.zh_CN.ts
# Compile the .ts file into a runtime .qm file
pyside6-lrelease i18n/myapp.zh_CN.ts -qm i18n/myapp.zh_CN.qm`
          }
        ]
      }
    ]
  },

  {
    id: 'faq',
    title: 'Frequently Asked Questions (FAQ)',
    category: 'Getting Started',
    topGroup: 'guide',
    origin: 'official',
    lead: 'Answers to common questions about the relationship to PySide6-Fluent-Widgets / qfluentwidgets and PySide6 Fluent UI alternatives, plus install conflicts, frameless/material backgrounds, high-DPI scaling, missing optional dependencies, PyInstaller/packaging and widget construction caveats.',
    sections: [
      {
        id: 'faq-install',
        heading: '1. First 2.0.0 / 1.0.0 builds installed by mistake, or coexistence issues with the upstream package',
        paragraphs: [
          'Since the clean revisions `PySide6-Fluent-Kit==2.0.1` and `PySide6-Frameless-Kit==1.0.1`, the import names are `fluentkit` and `framelesskit` with no legacy compatibility shim, so they safely coexist with upstream `PySide6-Fluent-Widgets` (import name `qfluentwidgets`). If the first `2.0.0` / `1.0.0` builds were installed by mistake, run `pip uninstall -y PySide6-Fluent-Kit PySide6-Frameless-Kit` and reinstall `2.1.2` + `1.0.2`; if upstream `PySide6-Fluent-Widgets` is installed in the same environment, run `pip install --force-reinstall PySide6-Fluent-Widgets` to verify and restore upstream files.'
        ]
      },
      {
        id: 'faq-numpy',
        heading: '2. Do base widgets require numpy / vispy on import?',
        paragraphs: [
          'No. Base widgets and the `fluentkit` top-level import use lazy-loading isolation and run with the lite install. Install `[full]` or the matching dependency only when you need 3D scenes (`VispyWidget2D/3D`, `VispySceneView`), `AcrylicLabel` Gaussian blur or `EChartsWidget` (which needs `PySide6-Addons` / `QtWebEngine`).'
        ]
      },
      {
        id: 'faq-mica-acrylic',
        heading: '3. Mica / Acrylic background not working or falling back to solid on Windows',
        bullets: [
          'Mica is mainly supported by the Windows 11 system desktop compositor; on Windows 10, Remote Desktop or with Windows High Contrast / Energy Saver enabled it automatically falls back to a solid background according to the material policy.',
          'If your app is a `FluentWidget` / `FluentWindow`, explicitly test with `win.setMaterialMode("mica")` / `"acrylic"` / `"solid"`, and check that Transparency effects are enabled in Windows Personalization settings.',
          '`AcrylicLabel` depends on `scipy`, `pillow` and `colorthief`; when dependencies are missing, `AcrylicBrush.isAvailable()` returns `False` and rendering degrades.'
        ]
      },
      {
        id: 'faq-hidpi',
        heading: '4. High-DPI scaling anomalies or blurry icons',
        paragraphs: [
          'PySide6 (Qt 6) enables high-DPI scaling by default. Set `QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)` before creating `QApplication` to reduce rounding jitter at 125% / 150% scaling; prefer vector `FluentIcon` / `AntDesignIcon` / `DrawIcon` over upscaled low-resolution PNGs.'
        ]
      },
      {
        id: 'faq-parent',
        heading: '5. MessageBoxBase / ColorDialog / EChartsWidget construction errors',
        bullets: [
          '`MessageBoxBase`, `ColorDialog` and `FolderListDialog` rely on the parent window size and mask mounting during construction; always pass a valid top-level `QWidget` as `parent`.',
          'On Windows, `EChartsWidget(parent)` must receive a valid `QWidget` parent attached to a window (the underlying frameless WebEngine bridge accesses `parent.window()`).'
        ]
      },
      {
        id: 'faq-stylesheet',
        heading: '6. Light/dark theme switching stops working after a custom setStyleSheet',
        paragraphs: [
          'Calling native `widget.setStyleSheet(...)` directly overrides the built-in Fluent style and cannot track theme changes. Use `setCustomStyleSheet(widget, lightQss, darkQss)` or `addStyleSheet(widget, ...)` instead (see [Theme & Styling](#/theme)).'
        ]
      },
      {
        id: 'faq-subpackage',
        heading: '7. Why can some acrylic, multimedia or extended classes not be imported from the top level?',
        paragraphs: [
          '`fluentkit.components.material` (such as `AcrylicMenu`, `AcrylicBrush`, `AcrylicWidget`, `AcrylicComboBoxSettingCard`), `fluentkit.multimedia` (such as `MediaPlayer`, `VideoWidget`), `fluentkit.components.theme_designer`, `fluentkit.components.charts`, `fluentkit.components.chat_web` and others are imported on demand from their own subpackages to keep startup time and optional dependency boundaries under control.'
        ]
      },
      {
        id: 'faq-packaging',
        heading: '8. Packaged exe (PyInstaller / Nuitka) is missing resources or QSS',
        bullets: [
          'Make sure `fluentkit/_rc/` is collected in full (including QSS, i18n `.qm`, icons and resources); when using `StreamingChatView`, also include the static assets in `fluentkit/components/chat_web/web/`.',
          'When building a wheel from source, use `python -m build --sdist --wheel`; if Windows long-path errors occur, build from a short repository path or enable LongPathsEnabled.'
        ]
      },
      {
        id: 'faq-chat-theme',
        heading: '9. StreamingChatView.setTheme does not accept strings',
        paragraphs: [
          'The first parameter of `StreamingChatView.setTheme(dark: bool, accent: str = None)` is a boolean (`True` for dark, `False` for light), not the strings `"dark"` / `"light"`. See [Streaming Chat (WebEngine)](#/chat-streaming).'
        ]
      },
      {
        id: 'faq-alternative',
        heading: '10. How does PySide6-Fluent-Kit relate to PySide6-Fluent-Widgets, and is it a PySide6 Fluent UI alternative?',
        paragraphs: [
          '`PySide6-Fluent-Kit` (`fluentkit`) is a modern PySide6 Fluent Widgets / Fluent UI library for PySide6 and Qt 6, derived from zhiyiYo/PyQt-Fluent-Widgets (GPLv3) and independently refactored and extended with 131+ widgets, Windows 11 Mica / Acrylic window materials, Theme Designer, data workspaces, Vispy 2D/3D, ECharts, AI chat and the Liber Gallery desktop demo.',
          'It uses an independent distribution name `PySide6-Fluent-Kit` and import namespace `fluentkit` / `framelesskit`, with no legacy package compatibility shim, so it can safely coexist with upstream `PySide6-Fluent-Widgets` (`qfluentwidgets`) in the same environment. If you are migrating from upstream or looking for a modern PySide6 Fluent Widgets / Fluent UI alternative, start with [Quick Start](#/quick-start) and [Project Overview](#/about).'
        ]
      }
    ]
  }
];
