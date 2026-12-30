# coding:utf-8
"""Comprehensive tests for M17 developer ecosystem, templates, Designer pilot, and offline release dry-run."""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from xml.etree import ElementTree as ET
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QWidget

from examples.liber_gallery.catalog import ALL_ENTRIES, CATALOG, OFFICIAL_DEMOS
from examples.liber_gallery.dev_metadata import (
    DEFAULT_API_MANIFEST_PATH,
    FUNCTIONAL_TYPES,
    METADATA_SCHEMA_VERSION,
    OFFICIAL_SUPPLEMENT_ITEMS,
    build_versioned_metadata,
    compare_api_with_manifest,
    format_api_diff_markdown,
    read_static_version,
    validate_metadata,
)
from examples.liber_gallery.gallery_window import LiberGalleryWindow
from examples.liber_gallery.property_schemas import (
    ECHARTS_SCHEMA,
    FLUENT_DATA_GRID_SCHEMA,
    NUMBER_BOX_SCHEMA,
    generate_full_program,
    generate_snippet,
    validate_property_change,
)
from examples.qt_designer.fluentkit_plugin import (
    PILOT_WIDGET_SPECS,
    PLUGIN_CLASSES,
    export_sample_ui_xml,
    register_pilot_plugins,
)
from examples.qt_designer.register_plugins import load_ui_xml
from fluentkit import FluentDataGrid, NumberBox, Theme, resetDesignTokens, setTheme, setThemeColor
from scripts.m17_devtools import (
    TEMPLATE_BATCHES,
    inspect_installer_plan,
    run_api_diff,
    run_docs_check,
    run_examples,
    run_release_dry_run,
    scaffold_project,
)


def _get_app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _flush():
    app = _get_app()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    app.processEvents()


def _make_synthetic_wheel(
    dest: Path,
    *,
    version: str,
    include_rc: bool = True,
    include_chat_web: bool = True,
) -> Path:
    """Create a minimal deterministic wheel archive for offline verification tests."""
    dest.mkdir(parents=True, exist_ok=True)
    whl = dest / f"PySide6_Fluent_Kit-{version}-py3-none-any.whl"
    dist_info = f"PySide6_Fluent_Kit-{version}.dist-info"
    with zipfile.ZipFile(whl, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("fluentkit/__init__.py", f'__version__ = "{version}"\n')
        if include_rc:
            zf.writestr("fluentkit/_rc/__init__.py", "")
        if include_chat_web:
            zf.writestr("fluentkit/components/chat_web/web/index.html", "<html></html>")
        zf.writestr(
            f"{dist_info}/METADATA",
            f"Metadata-Version: 2.1\nName: PySide6-Fluent-Kit\nVersion: {version}\n",
        )
        zf.writestr(f"{dist_info}/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        zf.writestr(f"{dist_info}/RECORD", "")
    return whl


class TestM17Metadata(unittest.TestCase):
    def test_pure_python_import_without_qt_or_heavy_deps(self):
        code = (
            "import sys\n"
            "from examples.liber_gallery.dev_metadata import build_versioned_metadata, validate_metadata\n"
            "m = build_versioned_metadata()\n"
            "assert m['entryCount'] == 53\n"
            "for mod in ('PySide6', 'numpy', 'vispy', 'scipy'):\n"
            "    assert mod not in sys.modules, f'unexpected import: {mod}'\n"
            "print('PURE_OK')\n"
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = f"{REPO_ROOT}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else str(REPO_ROOT)
        res = subprocess.run(
            [sys.executable, "-B", "-c", code],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertIn("PURE_OK", res.stdout)

    def test_versioned_metadata_maps_all_53_entries_and_preserves_routes(self):
        meta = build_versioned_metadata()
        self.assertEqual(meta["schemaVersion"], METADATA_SCHEMA_VERSION)
        self.assertEqual(meta["functionalTypeCount"], 13)
        self.assertEqual(len(FUNCTIONAL_TYPES), 13)
        self.assertEqual(meta["entryCount"], len(ALL_ENTRIES))
        self.assertEqual(meta["originCounts"], {"official": len(OFFICIAL_DEMOS), "enhanced": 5, "custom": 31})
        self.assertEqual(meta["navItemCount"], len(ALL_ENTRIES) + len(OFFICIAL_SUPPLEMENT_ITEMS))

        # Every entry maps to valid G1 typeId and keeps legacy categoryId untouched
        valid_types = {t["id"] for t in FUNCTIONAL_TYPES}
        for e in ALL_ENTRIES:
            rec = meta["entries"][e["id"]]
            self.assertIn(rec["typeId"], valid_types)
            self.assertEqual(rec["legacyCategoryId"], e["categoryId"])
            self.assertTrue(rec["docPageId"])

        # Static version alignment
        vers = read_static_version(REPO_ROOT)
        self.assertIsNotNone(vers["setup_py"])
        self.assertEqual(vers["setup_py"], vers["init_py"])

        report = validate_metadata(meta, check_docs=True, check_api=True)
        self.assertTrue(report["ok"], report["errors"])
        self.assertTrue(report["docs"]["ok"])
        self.assertTrue(report["api"]["ok"])
        self.assertEqual(report["warnings"], [], f"expected zero warnings after catalog cleanup, got: {report['warnings']}")
        self.assertIsNotNone(report["apiDiff"])
        self.assertTrue(report["apiDiff"]["ok"], report["apiDiff"]["errors"])
        self.assertEqual(report["apiDiff"]["summary"]["diffCount"], 0)

    def test_catalog_module_paths_have_no_shorthand_and_exist(self):
        from examples.liber_gallery.dev_metadata import _module_exists

        for entry in ALL_ENTRIES:
            mod = str(entry.get("module", "")).strip()
            self.assertNotIn(" / ", mod, f"{entry['id']} still uses shorthand module path: {mod}")
            self.assertNotIn("*", mod, f"{entry['id']} still uses wildcard module path: {mod}")
            if mod.startswith(("fluentkit", "examples")):
                self.assertTrue(_module_exists(mod, REPO_ROOT), f"{entry['id']} module missing on disk: {mod}")

    def test_api_diff_against_m12_manifest_and_anomaly_detection(self):
        meta = build_versioned_metadata()
        diff = compare_api_with_manifest(meta, manifest_path=DEFAULT_API_MANIFEST_PATH, repo_root=REPO_ROOT)
        self.assertTrue(diff["ok"], diff["errors"])
        self.assertTrue(diff["versionMatches"])
        self.assertEqual(diff["summary"]["diffCount"], 0)
        self.assertGreater(diff["summary"]["checkedTopLevelImports"], 40)
        self.assertGreaterEqual(diff["summary"]["checkedSubpackageImports"], 4)
        self.assertGreater(diff["summary"]["confirmedItemCount"], 0)
        self.assertTrue(diff["manualReviewNotes"])

        md = format_api_diff_markdown(diff)
        self.assertIn("0 差异 / 通过", md)
        self.assertIn("人工校订说明", md)

        # CLI helper produces same passing report
        cli_diff = run_api_diff()
        self.assertTrue(cli_diff["ok"])

        # Anomaly 1: missing top-level symbol in manifest
        bad_meta = build_versioned_metadata()
        bad_meta["entries"]["number-box"]["importPath"] = "from fluentkit import NonExistentM17Widget"
        bad_diff = compare_api_with_manifest(bad_meta, manifest_path=DEFAULT_API_MANIFEST_PATH, repo_root=REPO_ROOT)
        self.assertFalse(bad_diff["ok"])
        self.assertTrue(any("NonExistentM17Widget" in e for e in bad_diff["errors"]))

        # Anomaly 2: missing subpackage symbol in AST
        bad_sub = build_versioned_metadata()
        bad_sub["entries"]["echarts-chart"]["importPath"] = "from fluentkit.components.charts import MissingChartSymbol"
        bad_sub_diff = compare_api_with_manifest(bad_sub, manifest_path=DEFAULT_API_MANIFEST_PATH, repo_root=REPO_ROOT)
        self.assertFalse(bad_sub_diff["ok"])
        self.assertTrue(any("MissingChartSymbol" in e for e in bad_sub_diff["errors"]))

        # Anomaly 3: version mismatch with manifest
        with tempfile.TemporaryDirectory(prefix="m17_manifest_") as tmp:
            fake_manifest = Path(tmp) / "manifest.json"
            data = json.loads(DEFAULT_API_MANIFEST_PATH.read_text(encoding="utf-8"))
            data["packageVersion"] = "0.0.1"
            fake_manifest.write_text(json.dumps(data), encoding="utf-8")
            ver_diff = compare_api_with_manifest(meta, manifest_path=fake_manifest, repo_root=REPO_ROOT)
            self.assertFalse(ver_diff["ok"])
            self.assertFalse(ver_diff["versionMatches"])

    def test_static_version_supports_m10_version_module_and_legacy_literal(self):
        with tempfile.TemporaryDirectory(prefix="m17_ver_") as tmp:
            root = Path(tmp)
            pkg = root / "fluentkit"
            pkg.mkdir(parents=True)
            # M10 unified layout: _version.py + _read_version() + re-export
            (pkg / "_version.py").write_text('__version__ = "2.3.4"\n', encoding="utf-8")
            (pkg / "__init__.py").write_text("from ._version import __version__\n", encoding="utf-8")
            (root / "setup.py").write_text(
                "import setuptools\n"
                "def _read_version(): return '2.3.4'\n"
                "setuptools.setup(name='demo', version=_read_version())\n",
                encoding="utf-8",
            )
            (root / "CHANGELOG.md").write_text("# v2.3.4\n", encoding="utf-8")
            vers = read_static_version(root)
            self.assertEqual(vers["version_py"], "2.3.4")
            self.assertEqual(vers["setup_py"], "2.3.4")
            self.assertEqual(vers["init_py"], "2.3.4")
            self.assertEqual(vers["source"], "fluentkit/_version.py")

            # Mismatch between _version.py and __init__.py literal must fail validation
            (pkg / "__init__.py").write_text('__version__ = "2.3.0"\n', encoding="utf-8")
            meta = build_versioned_metadata(repo_root=root)
            report = validate_metadata(meta, check_docs=False, check_api=False, repo_root=root)
            self.assertFalse(report["ok"])
            self.assertTrue(any("_version.py" in e for e in report["errors"]))

    def test_validator_rejects_corrupted_metadata(self):
        meta = build_versioned_metadata()
        # Inject duplicate itemId, orphan entryId, invalid origin, invalid typeId, bad entryId
        meta["navItems"].append(dict(meta["navItems"][0]))
        meta["navItems"].append(
            {"itemId": "orphan/item", "entryId": "nonexistent-entry", "typeId": "input", "origin": "custom"}
        )
        meta["entries"]["number-box"]["origin"] = "unknown-origin"
        meta["entries"]["unit-spin-box"]["typeId"] = "bad-type"
        meta["entries"]["中文标题"] = {
            "entryId": "中文标题",
            "origin": "custom",
            "typeId": "input",
            "kind": "control",
            "previewFactory": "x",
            "hasCode": False,
        }
        report = validate_metadata(meta, check_docs=False, check_api=False)
        self.assertFalse(report["ok"])
        joined = "\n".join(report["errors"])
        self.assertIn("duplicate itemId", joined)
        self.assertIn("orphan entryId", joined)
        self.assertIn("invalid origin", joined)
        self.assertIn("unmapped or invalid typeId", joined)
        self.assertIn("invalid entryId format", joined)
        self.assertIn("missing code snippet", joined)


class TestM17DocsCheck(unittest.TestCase):
    def test_docs_generation_idempotent_and_links_valid(self):
        report = run_docs_check()
        self.assertTrue(report["ok"], report.get("errors"))
        self.assertTrue(report["idempotent"])
        self.assertEqual(report["brokenLinkCount"], 0)
        self.assertGreaterEqual(report["checkedFiles"], 48)

    def test_sync_liber_docs_consumes_dev_metadata_and_keeps_routes(self):
        from scripts import sync_liber_docs

        meta = build_versioned_metadata()
        pages = sync_liber_docs.build_docs_liber_pages(metadata=meta)
        self.assertEqual(len(pages), 11)
        crossref = sync_liber_docs.build_metadata_crossref(metadata=meta)
        self.assertTrue(crossref["validationOk"], crossref["validationErrors"])
        self.assertEqual(crossref["schemaVersion"], METADATA_SCHEMA_VERSION)
        self.assertEqual(crossref["entryCount"], len(ALL_ENTRIES))

        summary = sync_liber_docs.collect_gallery_summary(metadata=meta)
        self.assertEqual(summary["metadataSchemaVersion"], METADATA_SCHEMA_VERSION)
        self.assertEqual(summary["metadataFunctionalTypeCount"], 13)
        self.assertEqual(summary["metadataNavItemCount"], len(ALL_ENTRIES) + len(OFFICIAL_SUPPLEMENT_ITEMS))

        # Mismatched dev_metadata categoryId must raise instead of silently drifting
        broken_meta = build_versioned_metadata()
        broken_meta["entries"]["number-box"]["legacyCategoryId"] = "wrong-category"
        with self.assertRaises(ValueError):
            sync_liber_docs.build_docs_liber_pages(metadata=broken_meta)


class TestM17PropertyEditor(unittest.TestCase):
    def setUp(self):
        _get_app()
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")

    def test_schema_validation_and_safe_code_escaping(self):
        ok, _v, err = validate_property_change(NUMBER_BOX_SCHEMA, NUMBER_BOX_SCHEMA.defaults(), "exec_hack", 1)
        self.assertFalse(ok)
        self.assertIn("未声明", err)

        ok, _v, err = validate_property_change(NUMBER_BOX_SCHEMA, NUMBER_BOX_SCHEMA.defaults(), "value", float("nan"))
        self.assertFalse(ok)
        self.assertIn("有限", err)

        ok, _v, err = validate_property_change(NUMBER_BOX_SCHEMA, NUMBER_BOX_SCHEMA.defaults(), "minimum", 999.0)
        self.assertFalse(ok)
        self.assertIn("最大值", err)

        ok, _v, _e = validate_property_change(ECHARTS_SCHEMA, ECHARTS_SCHEMA.defaults(), "chartType", "pie")
        self.assertFalse(ok)

        ok, _v, _e = validate_property_change(ECHARTS_SCHEMA, ECHARTS_SCHEMA.defaults(), "seriesName", "   ")
        self.assertFalse(ok)

        # Injection attempt in placeholder/title must remain valid Python literal
        evil = "a'); import os; os.system('echo hi'); #\"\nline2"
        vals = dict(NUMBER_BOX_SCHEMA.defaults(), placeholder=evil)
        snippet = generate_snippet(NUMBER_BOX_SCHEMA, vals)
        ast.parse(snippet)
        self.assertIn(repr(evil), snippet)

        full_ec = generate_full_program(ECHARTS_SCHEMA, dict(ECHARTS_SCHEMA.defaults(), title=evil))
        ast.parse(full_ec)
        self.assertIn("QApplication", full_ec)
        self.assertIn("WEBENGINE_AVAILABLE", full_ec)

    def test_gallery_property_editor_number_box_datagrid_echarts(self):
        win = LiberGalleryWindow(initialEntryId="number-box")
        win.show()
        _flush()
        try:
            # Verify property tab exists in detailTabs and switch to it
            tab_labels = [win.detailTabs.tabText(i) for i in range(win.detailTabs.count())]
            self.assertIn("属性", tab_labels)
            win.detailTabs.setCurrentWidget(win.propertyPanel)
            _flush()

            # Collapse & expand toggle
            self.assertFalse(win.propertyPanel.isCollapsed())
            win.propertyPanel.toggleCollapsed()
            self.assertTrue(win.propertyPanel.isCollapsed())
            win.propertyPanel.toggleCollapsed()
            self.assertFalse(win.propertyPanel.isCollapsed())

            # 1) NumberBox live manipulation, validation, rollback, reset
            nb = win.currentPreview().findChild(NumberBox)
            self.assertIsNotNone(nb)
            self.assertTrue(win.propertyPanel.setPropertyValue("value", 75.0))
            self.assertTrue(win.propertyPanel.setPropertyValue("step", 5.0))
            self.assertTrue(win.propertyPanel.setPropertyValue("decimals", 1))
            self.assertTrue(win.propertyPanel.setPropertyValue("readOnly", True))
            self.assertAlmostEqual(nb.value(), 75.0)
            self.assertAlmostEqual(nb.step(), 5.0)
            self.assertEqual(nb.decimals(), 1)
            self.assertTrue(nb.isReadOnly())
            self.assertIn("value=75.0", win.codeView.toPlainText())

            rejected = []
            win.propertyPanel.propertyRejected.connect(lambda *args: rejected.append(args))
            self.assertFalse(win.propertyPanel.setPropertyValue("minimum", 500.0))
            self.assertEqual(len(rejected), 1)
            self.assertAlmostEqual(nb.minimum(), 0.0)
            self.assertTrue(win.propertyPanel.errorLabel.isVisible())

            self.assertFalse(win.propertyPanel.setPropertyValue("undeclaredProp", 123))
            self.assertEqual(len(rejected), 2)

            self.assertTrue(win.propertyPanel.resetProperty("readOnly"))
            self.assertFalse(nb.isReadOnly())
            win.propertyPanel.resetAll()
            self.assertAlmostEqual(nb.value(), 42.0)

            copied_full = win.propertyPanel.copyFullProgram()
            self.assertIn("QApplication", copied_full)
            ast.parse(copied_full)

            # 2) FluentDataGrid live properties + rebuild checkable preserving filter/records
            self.assertTrue(win.selectEntry("fluent-data-grid"))
            _flush()
            grid = win.currentPreview().findChild(FluentDataGrid)
            self.assertIsNotNone(grid)
            self.assertTrue(grid.sourceModel().isCheckable())
            self.assertTrue(win.propertyPanel.setPropertyValue("filterText", "config"))
            self.assertTrue(win.propertyPanel.setPropertyValue("showToolbar", False))
            self.assertTrue(win.propertyPanel.setPropertyValue("showSizeColumn", False))
            self.assertEqual(grid.filteredRecordCount(), 1)
            self.assertFalse(grid.isColumnVisible("size_kb"))

            # Toggle checkable triggers rebuild preserving state
            self.assertTrue(win.propertyPanel.setPropertyValue("checkable", False))
            _flush()
            grid2 = win.currentPreview().findChild(FluentDataGrid)
            self.assertIsNotNone(grid2)
            self.assertFalse(grid2.sourceModel().isCheckable())
            self.assertEqual(grid2.filterText(), "config")
            self.assertEqual(grid2.filteredRecordCount(), 1)
            self.assertFalse(grid2.isColumnVisible("size_kb"))
            self.assertIn("checkable=False", win.codeView.toPlainText())

            # 3) ECharts parent-window example (with stub mounted chart update check)
            self.assertTrue(win.selectEntry("echarts-chart"))
            _flush()
            ec_preview = win.currentPreview()
            updates = []

            class _StubMgr:
                def update_chart(self, cid, opt):
                    updates.append((cid, opt))

            orig_mgr = getattr(ec_preview, "_chart_manager", None)
            orig_mounted = getattr(ec_preview, "_mounted_state", None)
            if isinstance(orig_mounted, dict):
                ec_preview._chart_manager = _StubMgr()
                orig_mounted["chart"] = QWidget(ec_preview)

            self.assertTrue(win.propertyPanel.setPropertyValue("title", "演练趋势图"))
            self.assertTrue(win.propertyPanel.setPropertyValue("chartType", "line"))
            self.assertTrue(win.propertyPanel.setPropertyValue("showLegend", True))
            opt = getattr(ec_preview, "_active_echarts_option", {})
            self.assertEqual(opt["title"]["text"], "演练趋势图")
            self.assertEqual(opt["series"][0]["type"], "line")
            self.assertTrue(opt["legend"]["show"])
            if isinstance(orig_mounted, dict):
                self.assertGreaterEqual(len(updates), 1)
                self.assertEqual(updates[-1][0], "gallery_demo")
                ec_preview._chart_manager = orig_mgr
                orig_mounted["chart"].deleteLater()
                orig_mounted["chart"] = None

            # Theme export reuses designTokens format and tracks live M13/designTokens updates
            setTheme(Theme.DARK)
            setThemeColor("#0078d4")
            from fluentkit import DensityMode, setDensity, setReducedMotion
            setDensity(DensityMode.COMPACT)
            setReducedMotion(True)
            _flush()
            theme_data = json.loads(win.exportThemeJson())
            self.assertEqual(theme_data["format"], "fluentkit.designTokens.v1")
            self.assertEqual(theme_data["theme"], "Dark")
            self.assertEqual(theme_data["themeColor"], "#0078d4")
            self.assertEqual(theme_data["density"], DensityMode.COMPACT.value)
            self.assertTrue(theme_data["reducedMotion"])
            self.assertIn("semanticColors", theme_data)
            self.assertGreater(len(theme_data["semanticColors"]), 5)

            # M11 preview reuse compatibility: edited property state persists across switch away & back
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertTrue(win.propertyPanel.setPropertyValue("value", 81.0))
            self.assertTrue(win.selectEntry("unit-spin-box"))
            _flush()
            self.assertIsNone(win.propertyPanel.currentSchema())
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            nb_rebound = win.currentPreview().findChild(NumberBox)
            self.assertIsNotNone(nb_rebound)
            self.assertAlmostEqual(nb_rebound.value(), 81.0)
            self.assertAlmostEqual(win.propertyPanel.currentValues()["value"], 81.0)
            win.propertyPanel.resetAll()
            self.assertAlmostEqual(nb_rebound.value(), 42.0)

            # Empty search unbinds property panel cleanly
            win.setSearchText("__definitely_no_match_m17__")
            _flush()
            self.assertIsNone(win.propertyPanel.currentSchema())
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()

    def test_gallery_property_panel_lazy_init_when_hidden(self):
        win = LiberGalleryWindow(initialEntryId="number-box")
        win.show()
        _flush()
        try:
            # Default tab is "代码": heavy PropertyGrid & FluentForm MUST NOT be created yet
            self.assertIsNone(win.propertyPanel._property_grid)
            self.assertIsNone(win.propertyPanel._note_form)
            self.assertTrue(win.propertyPanel._grid_dirty)
            self.assertIn("NumberBox", win.propertyPanel.currentSnippet())

            # Switching between editable entries while hidden stays lazy
            self.assertTrue(win.selectEntry("fluent-data-grid"))
            _flush()
            self.assertIsNone(win.propertyPanel._property_grid)
            self.assertIn("FluentDataGrid", win.propertyPanel.currentSnippet())
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertIsNone(win.propertyPanel._property_grid)

            # Programmatic edits work while hidden and stay synced on preview/code/copy
            self.assertTrue(win.propertyPanel.setPropertyValue("value", 66.0))
            nb_hidden = win.currentPreview().findChild(NumberBox)
            self.assertIsNotNone(nb_hidden)
            self.assertAlmostEqual(nb_hidden.value(), 66.0)
            self.assertIn("value=66.0", win.propertyPanel.currentSnippet())
            self.assertIn("value=66.0", win.codeView.toPlainText())
            self.assertIsNone(win.propertyPanel._property_grid)

            # Switch away and back while STILL hidden -> edited value restored to live preview & code
            self.assertTrue(win.selectEntry("fluent-data-grid"))
            _flush()
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertIsNone(win.propertyPanel._property_grid)
            nb_restored = win.currentPreview().findChild(NumberBox)
            self.assertIsNotNone(nb_restored)
            self.assertAlmostEqual(nb_restored.value(), 66.0)
            self.assertIn("value=66.0", win.codeView.toPlainText())

            # First time opening "属性" tab builds editors and displays preserved value
            win.detailTabs.setCurrentWidget(win.propertyPanel)
            _flush()
            self.assertIsNotNone(win.propertyPanel._property_grid)
            self.assertIsNotNone(win.propertyPanel._note_form)
            self.assertFalse(win.propertyPanel._grid_dirty)
            self.assertAlmostEqual(win.propertyPanel.propertyGrid.value("value"), 66.0)

            # Leave "属性" tab, switch to fluent-data-grid, edit checkable=False while hidden,
            # return to number-box then back to fluent-data-grid and open "属性" tab
            win.detailTabs.setCurrentWidget(win.codeView)
            _flush()
            self.assertTrue(win.selectEntry("fluent-data-grid"))
            _flush()
            self.assertTrue(win.propertyPanel._grid_dirty)
            self.assertTrue(win.propertyPanel.setPropertyValue("checkable", False))
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertTrue(win.selectEntry("fluent-data-grid"))
            _flush()
            grid_restored = win.currentPreview().findChild(FluentDataGrid)
            self.assertIsNotNone(grid_restored)
            self.assertFalse(grid_restored.sourceModel().isCheckable())
            win.detailTabs.setCurrentWidget(win.propertyPanel)
            _flush()
            self.assertFalse(win.propertyPanel._grid_dirty)
            self.assertFalse(win.propertyPanel.propertyGrid.value("checkable"))
            self.assertAlmostEqual(win.propertyPanel.currentValues()["checkable"], False)
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()


class TestM17TemplatesAndExamples(unittest.TestCase):
    def test_scaffold_all_templates_chinese_space_path_and_conflict_abort(self):
        with tempfile.TemporaryDirectory(prefix="m17_tpl_") as tmp:
            for tpl in sorted(TEMPLATE_BATCHES):
                dest = Path(tmp) / f"中文 目录 {tpl}" / "应用 示例"
                res = scaffold_project(tpl, dest, app_name=f"测试应用 {tpl}")
                self.assertTrue(res["ok"], res)
                self.assertTrue((dest / "main.py").exists())
                self.assertTrue((dest / "README.md").exists())
                self.assertTrue((dest / "requirements.txt").exists())
                self.assertTrue((dest / "pyproject.toml").exists())
                req_text = (dest / "requirements.txt").read_text(encoding="utf-8")
                expected_pkg = "PySide6-Fluent-Kit[full]>=" if tpl == "scene-3d" else "PySide6-Fluent-Kit>="
                self.assertIn(expected_pkg, req_text)
                ast.parse((dest / "main.py").read_text(encoding="utf-8"))

                # Launch generated template in isolated offscreen subprocess outside repo
                wrapper = (
                    "import os, runpy, sys\n"
                    "os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')\n"
                    "from PySide6.QtCore import QTimer\n"
                    "from PySide6.QtWidgets import QApplication\n"
                    "app = QApplication.instance() or QApplication(sys.argv)\n"
                    "QTimer.singleShot(60, app.quit)\n"
                    f"runpy.run_path({str(dest / 'main.py')!r}, run_name='__main__')\n"
                )
                env = os.environ.copy()
                env["QT_QPA_PLATFORM"] = "offscreen"
                env["PYTHONPATH"] = f"{REPO_ROOT}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else str(REPO_ROOT)
                proc = subprocess.run(
                    [sys.executable, "-B", "-c", wrapper],
                    cwd=str(dest),
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=25,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, f"template {tpl} failed: {proc.stderr}\n{proc.stdout}")

                # Re-running against same non-empty target MUST abort without overwriting
                sentinel = "# DO NOT OVERWRITE\n"
                (dest / "main.py").write_text(sentinel, encoding="utf-8")
                conflict_res = scaffold_project(tpl, dest)
                self.assertFalse(conflict_res["ok"])
                self.assertIn("main.py", conflict_res["conflicts"])
                self.assertEqual((dest / "main.py").read_text(encoding="utf-8"), sentinel)

    def test_run_examples_in_isolated_subprocesses(self):
        report = run_examples(example_ids=["number-box", "fluent-data-grid"])
        self.assertTrue(report["ok"], report)
        for item in report["results"]:
            self.assertTrue(item["ok"], item)
            self.assertTrue(item["importFromExpectedRoot"], item)


class TestM17DesignerPilot(unittest.TestCase):
    def test_designer_pilot_plugins_lightweight_and_ui_loadable(self):
        _get_app()
        names = {s.name for s in PILOT_WIDGET_SPECS}
        self.assertEqual(names, {"NumberBox", "UnitSpinBox", "PathPicker", "StatusBadge", "Tag"})
        # Heavy widgets MUST NOT be registered in the pilot
        for heavy in ("SceneView", "EChartsWidget", "StreamingChatView", "AssistantPanel"):
            self.assertNotIn(heavy, names)

        threads_before = threading.active_count()
        count = register_pilot_plugins()
        self.assertEqual(count, len(PLUGIN_CLASSES))

        for cls in PLUGIN_CLASSES:
            plugin = cls()
            self.assertEqual(plugin.name(), cls._spec.name)
            ET.fromstring(plugin.domXml())

        xml_text = export_sample_ui_xml()
        ET.fromstring(xml_text)
        form = load_ui_xml(xml_text)
        try:
            for spec in PILOT_WIDGET_SPECS:
                w = form.findChild(QWidget, spec._default_object_name())
                self.assertIsNotNone(w, f"Missing widget {spec.name}")
                self.assertEqual(type(w).__name__, spec.name)
        finally:
            form.close()
            form.deleteLater()
            _flush()

        self.assertEqual(threading.active_count(), threads_before)
        # Ensure heavy GPU / WebEngine stacks were not pulled in by plugin pilot
        # (scipy/numpy eager import in fluentkit baseline is tracked separately by M11.2)
        for heavy_mod in ("vispy", "PySide6.QtWebEngineWidgets", "OpenGL"):
            self.assertNotIn(heavy_mod, sys.modules)


class TestM17ReleaseDryRun(unittest.TestCase):
    def test_release_workflow_is_dry_run_only(self):
        wf = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("dry_run", wf)
        self.assertIn("m17_devtools.py", wf)
        self.assertIn("api-diff", wf)
        self.assertIn("build_gallery_installer.py --dry-run", wf)
        self.assertIn("INPUT_RUN_GALLERY_SMOKE", wf)
        self.assertIn("PYTHONUTF8", wf)
        self.assertIn("INPUT_WHEEL_ARTIFACT_PATH", wf)
        self.assertIn("Test-Path", wf)
        self.assertNotIn("twine upload", wf)
        self.assertNotIn("pypa/gh-action-pypi-publish", wf)
        self.assertNotIn("git tag", wf)
        self.assertNotIn("deploy-pages", wf)
        # Ensure workflow_dispatch inputs are NEVER interpolated directly inside run: blocks
        in_run_block = False
        run_indent = 0
        for lineno, line in enumerate(wf.splitlines(), 1):
            stripped = line.lstrip()
            indent = len(line) - len(stripped)
            if in_run_block:
                if stripped and indent <= run_indent:
                    in_run_block = False
                else:
                    self.assertNotIn(
                        "${{ inputs.",
                        line,
                        f"release.yml line {lineno} interpolates inputs directly in run script",
                    )
                    self.assertNotIn(
                        "${{ github.event.inputs.",
                        line,
                        f"release.yml line {lineno} interpolates github.event.inputs directly in run script",
                    )
            if stripped.startswith("run:"):
                in_run_block = True
                run_indent = indent
                if "${{ inputs." in stripped or "${{ github.event.inputs." in stripped:
                    self.fail(f"release.yml line {lineno} interpolates inputs directly on run: line")

    def test_release_dry_run_manifest_wheel_verification_and_rollback(self):
        ver = read_static_version(REPO_ROOT)["init_py"]
        with tempfile.TemporaryDirectory(prefix="m17_rel_") as tmp:
            tmp_dir = Path(tmp)
            prev_manifest = tmp_dir / "prev-manifest.json"
            prev_manifest.write_text(
                json.dumps({"packageVersion": "1.11.2", "gitCommit": "abc1234", "wheel": {"sha256": "deadbeef"}}),
                encoding="utf-8",
            )
            good_whl = _make_synthetic_wheel(tmp_dir, version=str(ver))
            out_dir = tmp_dir / "out"
            res = run_release_dry_run(
                wheel_path=good_whl,
                expected_version=ver,
                tag=f"v{ver}",
                output_dir=out_dir,
                prev_manifest=prev_manifest,
            )
            self.assertTrue(res["ok"], res["manifest"]["errors"])
            self.assertFalse(res["manifest"]["published"])
            self.assertEqual(res["manifest"]["status"], "发布演练通过")
            self.assertTrue(res["manifest"]["wheel"]["smokeImportOk"])
            self.assertEqual(res["manifest"]["metadataValidation"]["apiDiffSummary"]["diffCount"], 0)
            self.assertIn(
                res["manifest"]["installer"]["status"],
                ("dry_run_ready", "degraded_missing_nuitka", "degraded_missing_iscc"),
            )
            self.assertFalse(res["manifest"]["installer"]["built"])
            self.assertFalse(res["manifest"]["installer"]["installed"])
            self.assertTrue(res["manifest"]["installer"]["versionAligned"])
            self.assertTrue(res["manifest"]["installer"]["dryRunOk"])
            self.assertEqual(res["manifest"]["gallerySmoke"]["status"], "not_run")
            self.assertFalse(res["manifest"]["gallerySmoke"]["ran"])
            self.assertEqual(res["rollback"]["previousSnapshot"]["version"], "1.11.2")
            self.assertTrue((out_dir / "release-manifest.json").exists())
            self.assertTrue((out_dir / "rollback-checklist.json").exists())
            self.assertTrue((out_dir / "RELEASE_DRY_RUN.md").exists())
            md_text = (out_dir / "RELEASE_DRY_RUN.md").read_text(encoding="utf-8")
            self.assertIn("API 差异比对", md_text)
            self.assertIn("安装程序检查", md_text)
            self.assertIn("Gallery 冒烟入口", md_text)

            # Direct installer plan inspection reports accurate dry-run status
            inst = inspect_installer_plan(REPO_ROOT, expected_version=ver)
            self.assertEqual(inst["errors"], [])
            self.assertTrue(inst["dryRunOk"])
            self.assertFalse(inst["built"])

            # Version mismatch must fail
            bad_tag = run_release_dry_run(tag="v9.9.9")
            self.assertFalse(bad_tag["ok"])

            # Wheel missing _rc must fail
            bad_whl = _make_synthetic_wheel(tmp_dir / "bad", version=str(ver), include_rc=False)
            bad_res = run_release_dry_run(wheel_path=bad_whl)
            self.assertFalse(bad_res["ok"])
            self.assertTrue(any("_rc" in e for e in bad_res["manifest"]["errors"]))


if __name__ == "__main__":
    unittest.main()
