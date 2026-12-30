# coding:utf-8
"""Tests for G1/G4 custom/enhanced Gallery specs (custom_items.py) and factories (custom_targets.py)."""

from __future__ import annotations

import ast
import importlib
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from examples.liber_gallery.catalog import CATALOG
from examples.liber_gallery import custom_items
from examples.liber_gallery.custom_targets import create_target, has_custom_target
from examples.liber_gallery.dev_metadata import (
    VALID_KINDS,
    VALID_TYPE_IDS,
    _ENTRY_TYPE_ASSIGNMENTS,
)
from fluentkit import DensityMode, Theme, resetDesignTokens, setDensity, setTheme


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app = QApplication.instance()
    if app is not None:
        app.processEvents()


def _build_merged_custom_items():
    """Merge catalog.CATALOG with custom_items.SPECS per the unified navigation contract."""
    items = []
    for entry in CATALOG:
        eid = str(entry["id"])
        default_type, default_kind, _doc_page, default_aliases = _ENTRY_TYPE_ASSIGNMENTS[eid]
        specs = custom_items.SPECS.get(eid)
        if not specs:
            merged = dict(entry)
            merged.update(
                {
                    "entryId": eid,
                    "itemId": eid,
                    "typeId": default_type,
                    "displayName": str(entry["title"]),
                    "kind": default_kind,
                    "aliases": list(default_aliases),
                    "targetKey": "",
                    "snippetKey": eid,
                }
            )
            items.append(merged)
            continue
        for sp in specs:
            tk = str(sp["targetKey"])
            iid = eid if tk == "" else f"{eid}/{tk}"
            merged = dict(entry)
            merged.update(sp)
            merged.update(
                {
                    "entryId": eid,
                    "itemId": iid,
                    "typeId": str(sp.get("typeId") or default_type),
                    "kind": str(sp.get("kind") or default_kind),
                    "origin": entry["origin"],
                    "snippetKey": iid,
                }
            )
            items.append(merged)
    return items


class TestCustomItemsPureData(unittest.TestCase):
    def test_custom_items_imports_pure_python_in_subprocess(self):
        code = (
            "import sys; "
            "from examples.liber_gallery import custom_items; "
            "bad = [m for m in sys.modules if m.startswith(('PySide6','PyQt','numpy','vispy','PIL'))]; "
            "assert not bad, bad; "
            "print(len(custom_items.SPECS))"
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO_ROOT)
        res = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
            check=False,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr or res.stdout)
        self.assertGreaterEqual(int(res.stdout.strip()), 1)

    def test_specs_schema_uniqueness_and_protected_ids(self):
        cat_map = {str(e["id"]): e for e in CATALOG}
        self.assertEqual(len(cat_map), 36)
        for key in custom_items.SPECS:
            self.assertIn(key, cat_map, f"Unknown entryId in custom_items.SPECS: {key}")

        req_str = (
            "targetKey",
            "displayName",
            "code",
            "summary",
            "module",
            "importPath",
            "signature",
            "methods",
            "signals",
        )
        slug_re = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        seen_ids = set()

        for eid, specs in custom_items.SPECS.items():
            self.assertIsInstance(specs, list)
            self.assertGreaterEqual(len(specs), 1)
            seen_tk = set()
            for idx, sp in enumerate(specs):
                for k in req_str:
                    self.assertIn(k, sp, f"{eid}: missing {k}")
                    self.assertIsInstance(sp[k], str, f"{eid}: {k} not str")
                    if k != "targetKey":
                        self.assertTrue(sp[k].strip(), f"{eid}: empty {k}")
                tk = sp["targetKey"]
                if tk == "":
                    self.assertEqual(idx, 0, f"{eid}: empty targetKey must be first row")
                else:
                    self.assertRegex(tk, slug_re, f"{eid}: invalid targetKey {tk!r}")
                self.assertNotIn(tk, seen_tk, f"{eid}: duplicate targetKey {tk!r}")
                seen_tk.add(tk)
                self.assertIsInstance(sp.get("aliases"), list)
                self.assertTrue(all(isinstance(a, str) for a in sp["aliases"]))
                self.assertIn(sp.get("typeId"), VALID_TYPE_IDS, f"{eid}/{tk}: bad typeId")
                self.assertIn(sp.get("kind", "control"), VALID_KINDS, f"{eid}/{tk}: bad kind")

                ast.parse(sp["code"], filename=f"{eid}/{tk}")
                mod_rel = Path(*sp["module"].split("."))
                exists = (REPO_ROOT / mod_rel.with_suffix(".py")).exists() or (
                    REPO_ROOT / mod_rel / "__init__.py"
                ).exists()
                self.assertTrue(exists, f"{eid}/{tk}: missing module {sp['module']}")

                iid = eid if tk == "" else f"{eid}/{tk}"
                self.assertNotIn(iid, seen_ids, f"duplicate itemId {iid}")
                seen_ids.add(iid)

        merged = _build_merged_custom_items()
        merged_ids = {m["itemId"] for m in merged}
        self.assertEqual(len(merged_ids), len(merged))

        # Protected IDs & M14-M16 augmented parent defaults preserved
        for protected in (
            "number-box",
            "unit-spin-box",
            "path-picker",
            "chat-input",
            "sortable-table",
            "fluent-data-grid",
            "property-grid",
            "fluent-form",
            "top-navigation-bar",
            "command-bar",
            "command-palette",
            "menu-bar",
            "list-details-view",
            "fluent-dock-widget",
            "hybrid-window",
            "top-navigation-window",
            "echarts-chart",
            "scene-property-panel",
            "assistant-panel",
            "chat-streaming-web",
            "file-manager-page",
            "scene-viewer-page",
        ):
            self.assertIn(protected, merged_ids, f"Protected itemId missing: {protected}")

        # All 6 M14-M16 directions present
        for m_id in (
            "file-manager-page/paged-data-workspace",
            "fluent-dock-widget/multi-doc-workspace",
            "scene-viewer-page/pointcloud-streaming",
            "scene-viewer-page/surface-picking",
            "scene-viewer-page/scene-project",
            "assistant-panel/multi-conversation",
        ):
            self.assertIn(m_id, merged_ids, f"Missing M14-M16 itemId: {m_id}")

        # Parent origin preserved for every merged item
        for item in merged:
            self.assertEqual(item["origin"], cat_map[item["entryId"]]["origin"])

    def test_code_and_import_paths_resolve(self):
        for eid, specs in custom_items.SPECS.items():
            for sp in specs:
                tree = ast.parse(sp["code"], filename=f"{eid}/{sp['targetKey']}")
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module:
                        mod = importlib.import_module(node.module)
                        for alias in node.names:
                            if alias.name == "*":
                                continue
                            self.assertTrue(
                                hasattr(mod, alias.name),
                                f"{eid}/{sp['targetKey']}: {node.module} missing {alias.name}",
                            )
                for stmt in sp["importPath"].split(";"):
                    stmt = stmt.strip()
                    if not stmt:
                        continue
                    itree = ast.parse(stmt)
                    for node in ast.walk(itree):
                        if isinstance(node, ast.ImportFrom) and node.module:
                            mod = importlib.import_module(node.module)
                            for alias in node.names:
                                self.assertTrue(
                                    hasattr(mod, alias.name),
                                    f"{eid}/{sp['targetKey']}: importPath {node.module} missing {alias.name}",
                                )


class TestCustomTargets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.merged = _build_merged_custom_items()

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setDensity(DensityMode.STANDARD)
        _flush()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setDensity(DensityMode.STANDARD)
        _flush()

    def _assert_no_error_fallback(self, widget: QWidget, item_id: str) -> None:
        texts = [lb.text() for lb in widget.findChildren(QLabel)]
        for bad in ("预览加载失败", "未注册控件目标", "未注册预览"):
            self.assertNotIn(bad, texts, f"{item_id} hit error fallback: {texts}")

    def test_custom_targets_lazy_import_subprocess(self):
        code = (
            "import sys; "
            "from examples.liber_gallery import custom_targets; "
            "heavy = [m for m in sys.modules if m.startswith(("
            "'numpy','vispy','PySide6.QtWebEngineWidgets',"
            "'fluentkit.components.data_workspace',"
            "'fluentkit.components.workspace',"
            "'fluentkit.components.conversations'))]; "
            "assert not heavy, heavy; "
            "print('OK')"
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = f"{REPO_ROOT}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else str(REPO_ROOT)
        env["QT_QPA_PLATFORM"] = "offscreen"
        res = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
            check=False,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr or res.stdout)
        self.assertEqual(res.stdout.strip(), "OK")

    def test_all_merged_custom_items_create_real_widgets(self):
        for item in self.merged:
            iid = item["itemId"]
            if item["targetKey"]:
                self.assertTrue(has_custom_target(item["entryId"], item["targetKey"]), iid)
            w = create_target(item)
            try:
                self.assertIsInstance(w, QWidget, iid)
                self._assert_no_error_fallback(w, iid)
            finally:
                fn = getattr(w, "cleanup", None)
                if callable(fn):
                    fn()
                    fn()  # idempotency check
                w.close()
                w.deleteLater()
                _flush()

    def test_unknown_target_returns_fallback(self):
        w = create_target({"entryId": "enhanced-inputs", "targetKey": "no-such-target", "previewFactory": "enhanced_inputs"})
        try:
            texts = [lb.text() for lb in w.findChildren(QLabel)]
            self.assertTrue(any("未注册控件目标" in t for t in texts), texts)
        finally:
            w.close()
            w.deleteLater()
            _flush()

    def test_split_interactive_smoke(self):
        by_id = {m["itemId"]: m for m in self.merged}

        # LabelLineEdit
        w = create_target(by_id["enhanced-inputs/label-line-edit"])
        try:
            self.assertEqual(w.labelLineEdit.text(), "github")
            w.labelLineEdit.setText("liber")
            self.assertEqual(w.labelLineEdit.text(), "liber")
        finally:
            w.deleteLater()

        # Sliders
        for iid in ("enhanced-inputs/clickable-slider", "enhanced-inputs/tool-tip-slider"):
            w = create_target(by_id[iid])
            try:
                w.slider.setValue(77)
                self.assertEqual(w.slider.value(), 77)
            finally:
                w.deleteLater()

        # ToolPanel targets all populated with >= 5 buttons and positive height
        for iid in (
            "tool-panel/vertical-tool-panel",
            "tool-panel/vertical-tool-panel-view",
            "tool-panel/horizontal-tool-panel-view",
            "tool-panel/scrollable-tool-panel-view",
            "tool-panel/responsive-tool-panel-view",
        ):
            w = create_target(by_id[iid])
            w.resize(800, 400)
            w.show()
            _flush()
            try:
                btns = w.toolPanel.toolButtons() if callable(w.toolPanel.toolButtons) else w.toolPanel.toolButtons
                self.assertGreaterEqual(len(btns), 5, iid)
                self.assertGreater(w.toolPanel.height(), 30, iid)
            finally:
                w.close()
                w.deleteLater()

        # Single-library icon browsers
        for iid, expected_count in (
            ("extra-icons/ant-design-icon", 600),
            ("extra-icons/draw-icon", 9),
            ("extra-icons/fluent-icon", 174),
        ):
            w = create_target(by_id[iid])
            try:
                self.assertEqual(w.iconCount, expected_count, iid)
                w.searchEdit.setText("HOME")
                _flush()
                self.assertGreaterEqual(w.iconGrid.count(), 1, iid)
            finally:
                w.deleteLater()

        # DiffView mode switch
        w = create_target(by_id["ai-cards-diff/diff-view"])
        try:
            from fluentkit import DiffViewMode

            w.diffView.setViewMode(DiffViewMode.SPLIT)
            w.diffView.setViewMode(DiffViewMode.UNIFIED)
        finally:
            w.deleteLater()

        _flush()

    def test_m14_m16_no_autospawn_and_on_demand_launch_cleanup(self):
        by_id = {m["itemId"]: m for m in self.merged}
        launcher_ids = (
            "file-manager-page/paged-data-workspace",
            "fluent-dock-widget/multi-doc-workspace",
            "scene-viewer-page/pointcloud-streaming",
            "scene-viewer-page/surface-picking",
            "assistant-panel/multi-conversation",
        )
        for iid in launcher_ids:
            before_wins = set(QApplication.topLevelWidgets())
            before_threads = threading.active_count()
            card = create_target(by_id[iid])
            _flush()
            try:
                self.assertEqual(card._missing_deps, [], iid)
                # No window or thread spawned merely by displaying the preview
                new_wins = [w for w in set(QApplication.topLevelWidgets()) - before_wins if w.isVisible()]
                self.assertEqual(new_wins, [], f"{iid} spawned visible windows on creation")
                self.assertEqual(threading.active_count(), before_threads, f"{iid} spawned threads on creation")

                # Launch on demand
                spawned = card._launch_demo()
                _flush()
                self.assertIsNotNone(spawned, f"{iid} failed to launch")
                self.assertTrue(spawned.isVisible(), f"{iid} window not visible")

                # Re-clicking reuses the same window
                reused = card._launch_demo()
                self.assertIs(reused, spawned, f"{iid} created duplicate window")
                self.assertEqual(len(card._spawned_windows), 1)

                # Cleanup closes & empties spawned windows cleanly
                card.cleanup()
                _flush()
                self.assertEqual(card._spawned_windows, [])
            finally:
                card.cleanup()
                card.close()
                card.deleteLater()
                _flush()

    def test_m15_scene_project_inline_runner(self):
        by_id = {m["itemId"]: m for m in self.merged}
        card = create_target(by_id["scene-viewer-page/scene-project"])
        _flush()
        try:
            self.assertEqual(card._missing_deps, [])
            self.assertEqual(card._log_box.toPlainText(), "")
            res = card._run_demo_flow()
            self.assertTrue(res.get("ok"), res)
            self.assertEqual(res.get("loaded_layers"), 9)
            self.assertEqual(res.get("missing_before_relink"), 1)
            self.assertGreaterEqual(len(res.get("relinked_layers", [])), 1)
            self.assertEqual(res.get("layers_after_relink"), 9)
            self.assertEqual(res.get("exported_file"), "exported_pcd.xyz")
            self.assertIn("导出完成", card._log_box.toPlainText())
        finally:
            card.cleanup()
            card.close()
            card.deleteLater()
            _flush()

    def test_missing_optional_dependency_graceful_degradation(self):
        by_id = {m["itemId"]: m for m in self.merged}
        # Simulate missing vispy for Vispy target
        real_import = __import__

        def _block_vispy(name, *args, **kwargs):
            if name == "vispy" or name.startswith("vispy."):
                raise ImportError("mocked missing vispy")
            return real_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=_block_vispy):
            w = create_target(by_id["vispy-2d-3d-drawing/vispy-widget-2d"])
            try:
                texts = [lb.text() for lb in w.findChildren(QLabel)]
                self.assertTrue(any("缺少" in t for t in texts), texts)
            finally:
                w.close()
                w.deleteLater()
                _flush()

        # Simulate missing vispy for M15 launcher card
        with mock.patch("examples.liber_gallery._custom_m14_m16_targets._module_available", return_value=False):
            card = create_target(by_id["scene-viewer-page/pointcloud-streaming"])
            try:
                self.assertFalse(card._launch_button.isEnabled())
                self.assertIn("numpy", card._missing_deps)
                self.assertIn("vispy", card._missing_deps)
            finally:
                card.cleanup()
                card.close()
                card.deleteLater()
                _flush()

    def test_metadata_methods_signals_and_snippets_execute(self):
        """Verify documented methods/signals exist on target classes and every split snippet executes."""
        import tempfile
        from PySide6.QtWidgets import QDialog, QMenu
        from shiboken6 import isValid

        # 1. methods/signals existence check (same logic as coordinator compare.py)
        bad_meta = []
        for eid, specs in custom_items.SPECS.items():
            for sp in specs:
                if not sp["targetKey"]:
                    continue
                ns = {}
                exec(sp["importPath"], ns)
                cls = ns.get(sp["displayName"])
                if not cls:
                    continue
                bad = [
                    m
                    for field in ("methods", "signals")
                    for m in re.findall(r"\b(\w+)\(", sp[field])
                    if not hasattr(cls, m)
                ]
                if bad:
                    bad_meta.append((f"{eid}/{sp['targetKey']}", bad))
        self.assertEqual(bad_meta, [], f"Invalid methods/signals metadata: {bad_meta}")

        # 2. Execute every non-empty split code snippet cleanly
        orig_dlg_exec = QDialog.exec
        orig_menu_exec = QMenu.exec
        QDialog.exec = lambda self, *a: 0
        QMenu.exec = lambda self, *a: None
        fails = []
        old_cwd = os.getcwd()
        try:
            with tempfile.TemporaryDirectory(prefix="liber_custom_snips_") as tmp:
                os.chdir(tmp)
                try:
                    for eid, specs in custom_items.SPECS.items():
                        for sp in specs:
                            if not sp["targetKey"]:
                                continue
                            key = f"{eid}/{sp['targetKey']}"
                            host = QWidget()
                            env = {"parent_window": host, "parent": host, "app": self.app}
                            try:
                                exec(compile(sp["code"], key, "exec"), env)
                            except BaseException as exc:
                                fails.append((key, type(exc).__name__, str(exc)))
                            for w in list(self.app.topLevelWidgets()):
                                if isValid(w) and not w.parent():
                                    fn = getattr(w, "cleanup", None)
                                    if callable(fn):
                                        fn()
                                    fn = getattr(w, "shutdown", None)
                                    if callable(fn):
                                        fn()
                                    w.close()
                                    w.deleteLater()
                            _flush()
                            env.clear()
                finally:
                    os.chdir(old_cwd)
        finally:
            os.chdir(old_cwd)
            QDialog.exec = orig_dlg_exec
            QMenu.exec = orig_menu_exec
        self.assertEqual(fails, [], f"Snippet execution failures: {fails}")

    def test_empty_state_and_color_palettes_wire_real_signals(self):
        by_id = {m["itemId"]: m for m in self.merged}

        # EmptyState primary action button wired to setPrimaryAction
        es = create_target(by_id["state-feedback/empty-state"])
        try:
            self.assertIsNotNone(es.emptyState.primaryButton())
        finally:
            es.deleteLater()

        # ColorPalette & DropDownColorPalette use colorSelected
        cp = create_target(by_id["color-pickers/color-palette"])
        try:
            self.assertTrue(hasattr(cp.palette, "colorSelected"))
        finally:
            cp.deleteLater()

        dd = create_target(by_id["color-pickers/drop-down-color-palette"])
        try:
            self.assertTrue(hasattr(dd.dropDownPalette, "colorSelected"))
        finally:
            dd.deleteLater()

        _flush()


if __name__ == "__main__":
    unittest.main()
