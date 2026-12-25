# coding:utf-8
"""Tests for G1/G4 official_items.py and official_targets.py."""

from __future__ import annotations

import ast
import os
from pathlib import Path
import re
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QWidget

from examples.liber_gallery.catalog import OFFICIAL_DEMOS
from examples.liber_gallery.dev_metadata import (
    OFFICIAL_SUPPLEMENT_ITEMS,
    VALID_KINDS,
    VALID_TYPE_IDS,
    _ENTRY_TYPE_ASSIGNMENTS,
)
from examples.liber_gallery.official_items import SPECS


EMBEDDED_12 = frozenset({
    "official-basic-input",
    "official-date-time",
    "official-dialogs",
    "official-icons",
    "official-layout",
    "official-material",
    "official-menus",
    "official-navigation",
    "official-scroll",
    "official-status-info",
    "official-text",
    "official-view",
})

REQUIRED_SPEC_KEYS = (
    "targetKey",
    "displayName",
    "aliases",
    "code",
    "summary",
    "module",
    "importPath",
    "signature",
    "methods",
    "signals",
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _get_app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv[:1])
    return app


def _flush() -> None:
    app = QApplication.instance()
    if app is not None:
        app.processEvents()


def _build_merged_official_items() -> list[dict]:
    items: list[dict] = []
    for entry in OFFICIAL_DEMOS:
        eid = str(entry["id"])
        default_type, default_kind, _doc_page, default_aliases = _ENTRY_TYPE_ASSIGNMENTS[eid]
        specs = SPECS.get(eid)
        if not specs:
            merged = dict(entry)
            merged.update({
                "entryId": eid,
                "itemId": eid,
                "typeId": default_type,
                "displayName": str(entry["title"]),
                "kind": default_kind,
                "aliases": list(default_aliases),
                "targetKey": "",
                "snippetKey": "",
            })
            items.append(merged)
            continue
        for spec in specs:
            tk = str(spec["targetKey"])
            merged = dict(entry)
            merged.update(spec)
            merged["entryId"] = eid
            merged["itemId"] = f"{eid}/{tk}" if tk else eid
            merged["typeId"] = str(spec.get("typeId") or default_type)
            merged["kind"] = str(spec.get("kind") or "control")
            merged["targetKey"] = tk
            merged["snippetKey"] = tk
            items.append(merged)
    return items


class TestOfficialItemsContract(unittest.TestCase):
    def test_specs_pure_python_and_valid_schema(self):
        # Verify official_items itself contains no top-level Qt/NumPy/Vispy imports
        src = (REPO_ROOT / "examples" / "liber_gallery" / "official_items.py").read_text(encoding="utf-8")
        tree = ast.parse(src, filename="official_items.py")
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertFalse(
                        alias.name.startswith(("PySide6", "PyQt", "numpy", "vispy")),
                        f"Non-pure import in official_items.py: {alias.name}",
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertFalse(
                    node.module.startswith(("PySide6", "PyQt", "numpy", "vispy")),
                    f"Non-pure import in official_items.py: {node.module}",
                )

        official_ids = {str(e["id"]) for e in OFFICIAL_DEMOS}
        self.assertTrue(set(SPECS.keys()).issubset(official_ids))
        seen_ids: set[str] = set()

        for eid, specs in SPECS.items():
            self.assertIsInstance(specs, list)
            self.assertGreater(len(specs), 0, f"Empty SPECS list for {eid}")
            for spec in specs:
                for key in REQUIRED_SPEC_KEYS:
                    self.assertIn(key, spec, f"{eid} item missing {key}")
                tk = spec["targetKey"]
                self.assertRegex(tk, r"^[a-z0-9-]+$")
                iid = f"{eid}/{tk}"
                self.assertNotIn(iid, seen_ids, f"Duplicate itemId: {iid}")
                seen_ids.add(iid)
                self.assertIsInstance(spec["aliases"], list)
                for str_key in ("displayName", "code", "summary", "module", "importPath", "signature", "methods", "signals"):
                    self.assertIsInstance(spec[str_key], str)
                    self.assertTrue(spec[str_key].strip(), f"{iid} has empty {str_key}")
                if "typeId" in spec:
                    self.assertIn(spec["typeId"], VALID_TYPE_IDS)
                if "kind" in spec:
                    self.assertIn(spec["kind"], VALID_KINDS)
                # Valid Python code snippet
                ast.parse(spec["code"], filename=f"<{iid}>")
                # Module exists on disk
                mod_rel = Path(*spec["module"].split("."))
                self.assertTrue(
                    (REPO_ROOT / mod_rel.with_suffix(".py")).exists()
                    or (REPO_ROOT / mod_rel / "__init__.py").exists(),
                    f"{iid} module path missing: {spec['module']}",
                )

    def test_supplement_matches_dev_metadata_exactly(self):
        supp = SPECS["official-supplement"]
        self.assertEqual(len(supp), 16)
        self.assertEqual(len(supp), len(OFFICIAL_SUPPLEMENT_ITEMS))
        for expected, actual in zip(OFFICIAL_SUPPLEMENT_ITEMS, supp):
            self.assertEqual(actual["targetKey"], expected["targetKey"])
            self.assertEqual(actual["displayName"], expected["displayName"])
            self.assertEqual(actual["typeId"], expected["typeId"])
            self.assertEqual(actual.get("kind", "control"), expected["kind"])
            self.assertEqual(actual["aliases"], list(expected["aliases"]))

    def test_unsplit_icons_and_material_and_plan_named_controls(self):
        self.assertNotIn("official-icons", SPECS)
        self.assertNotIn("official-material", SPECS)
        # Named controls called out in design doc sections 3.3 / 3.4 / A03
        all_ids = {it["itemId"] for it in _build_merged_official_items()}
        for required_id in (
            "official-basic-input/push-button",
            "official-basic-input/check-box",
            "official-basic-input/slider",
            "official-text/line-edit",
            "official-text/search-line-edit",
            "official-text/password-line-edit",
            "official-layout/flow-layout",
            "official-settings/switch-setting-card",
            "official-settings/range-setting-card",
            "official-supplement/header-card-widget",
            "official-supplement/elevated-card-widget",
            "official-supplement/model-combo-box",
            "official-supplement/plain-text-edit",
            "official-supplement/acrylic-line-edit",
            "official-supplement/acrylic-combo-box",
            "official-supplement/adaptive-flow-layout",
            "official-supplement/transition-stacked-widget",
            "official-supplement/navigation-interface",
            "official-supplement/navigation-panel",
            "official-supplement/dot-info-badge",
            "official-supplement/icon-info-badge",
            "official-supplement/folder-list-dialog",
            "official-supplement/system-tray-menu",
            "official-supplement/acrylic-menu",
            "official-supplement/text-browser",
            "official-icons",
            "official-material",
        ):
            self.assertIn(required_id, all_ids, f"Missing required item {required_id}")


class TestOfficialTargetsRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_all_official_targets_build_and_embedded_are_gallery_interface(self):
        from examples.gallery.app.view.gallery_interface import GalleryInterface
        from examples.liber_gallery.official_targets import create_target, supported_item_ids

        items = _build_merged_official_items()
        split_ids = {it["itemId"] for it in items if it["targetKey"]}
        self.assertEqual(split_ids, supported_item_ids())

        for it in items:
            iid = it["itemId"]
            eid = it["entryId"]
            with self.subTest(itemId=iid):
                before_dialogs = {w for w in self.app.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible()}
                widget = create_target(it)
                _flush()
                try:
                    self.assertIsInstance(widget, QWidget)
                    if eid in EMBEDDED_12:
                        self.assertIsInstance(widget, GalleryInterface, f"{iid} must be a GalleryInterface")
                    texts = [lb.text() for lb in widget.findChildren(QLabel)]
                    self.assertNotIn("预览加载失败", texts, f"{iid} hit error fallback")
                    self.assertNotIn("未找到官方控件示例", texts, f"{iid} was unregistered")
                    after_dialogs = {w for w in self.app.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible()}
                    self.assertEqual(after_dialogs - before_dialogs, set(), f"{iid} unexpectedly opened a dialog")
                finally:
                    cleanup = getattr(widget, "cleanup", None)
                    if callable(cleanup):
                        cleanup()
                    widget.close()
                    widget.deleteLater()
                    _flush()

    def test_media_targets_graceful_fallback_without_qtmultimedia(self):
        import builtins
        from examples.liber_gallery.official_targets import create_target

        media_items = [it for it in _build_merged_official_items() if it["entryId"] == "official-media"]
        self.assertEqual(len(media_items), 3)
        real_import = builtins.__import__

        def _block_multimedia(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "PySide6.QtMultimedia" or (name == "PySide6" and "QtMultimedia" in (fromlist or ())):
                raise ImportError("mocked missing QtMultimedia")
            return real_import(name, globals, locals, fromlist, level)

        with mock.patch("builtins.__import__", side_effect=_block_multimedia):
            for it in media_items:
                widget = create_target(it)
                _flush()
                try:
                    self.assertIsInstance(widget, QWidget)
                    texts = [lb.text() for lb in widget.findChildren(QLabel)]
                    self.assertTrue(
                        any("多媒体依赖不可用" in t for t in texts),
                        f"{it['itemId']} did not show dependency fallback",
                    )
                finally:
                    widget.close()
                    widget.deleteLater()
                    _flush()

    def test_all_official_metadata_apis_and_snippets_run(self):
        from PySide6.QtCore import QCoreApplication, QEvent
        from PySide6.QtWidgets import QMenu
        from shiboken6 import isValid

        items = _build_merged_official_items()
        # 1. Verify every documented method/signal exists on the target class
        for it in items:
            if not it["targetKey"]:
                continue
            ns = {}
            exec(it["importPath"], ns)
            cls = ns.get(it["displayName"])
            self.assertIsNotNone(cls, f"{it['itemId']} missing class {it['displayName']} in importPath")
            for field in ("methods", "signals"):
                for name in re.findall(r"\b(\w+)\(", it[field]):
                    self.assertTrue(
                        hasattr(cls, name),
                        f"{it['itemId']} metadata {field} references nonexistent {cls.__name__}.{name}()",
                    )

        # 2. Execute every snippet standalone without injected parent_window/anchor_button
        with mock.patch("PySide6.QtWidgets.QDialog.exec", return_value=0), mock.patch(
            "PySide6.QtWidgets.QMenu.exec", return_value=None
        ):
            for it in items:
                if not it["targetKey"]:
                    continue
                with self.subTest(snippet=it["itemId"]):
                    env: dict = {}
                    exec(compile(it["code"], it["itemId"], "exec"), env)
                    for w in list(self.app.topLevelWidgets()):
                        if isValid(w) and not w.parent():
                            cleanup = getattr(w, "cleanup", None)
                            if callable(cleanup):
                                cleanup()
                            w.close()
                            w.deleteLater()
                    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                    _flush()
                    env.clear()

    def test_key_controls_are_interactive_and_isolated(self):
        from qfluentwidgets import (
            HeaderCardWidget,
            LineEdit,
            RangeSettingCard,
            SearchLineEdit,
            Slider,
            SwitchSettingCard,
            TransitionStackedWidget,
        )
        from examples.liber_gallery.official_targets import create_target

        by_id = {it["itemId"]: it for it in _build_merged_official_items()}

        # LineEdit -> SearchLineEdit isolation & typing
        w_line = create_target(by_id["official-text/line-edit"])
        w_search = create_target(by_id["official-text/search-line-edit"])
        try:
            le = w_line.findChild(LineEdit)
            se = w_search.findChild(SearchLineEdit)
            self.assertIsNotNone(le)
            self.assertIsNotNone(se)
            le.setText("hello-official")
            self.assertEqual(le.text(), "hello-official")
            self.assertEqual(se.text(), "")
        finally:
            w_line.cleanup()
            w_search.cleanup()
            w_line.deleteLater()
            w_search.deleteLater()

        # HeaderCardWidget stands directly without tabs
        w_hc = create_target(by_id["official-supplement/header-card-widget"])
        try:
            self.assertIsNotNone(w_hc.findChild(HeaderCardWidget))
        finally:
            w_hc.deleteLater()

        # TransitionStackedWidget target switches cleanly without NotImplementedError
        w_ts = create_target(by_id["official-supplement/transition-stacked-widget"])
        try:
            stack = w_ts.findChild(TransitionStackedWidget)
            self.assertIsNotNone(stack)
            w_ts.switchButton.click()
            _flush()
        finally:
            w_ts.close()
            w_ts.deleteLater()

        # Setting cards operate in-memory
        w_sw = create_target(by_id["official-settings/switch-setting-card"])
        w_rg = create_target(by_id["official-settings/range-setting-card"])
        try:
            self.assertIsNotNone(w_sw.findChild(SwitchSettingCard))
            self.assertIsNotNone(w_rg.findChild(RangeSettingCard))
        finally:
            w_sw.deleteLater()
            w_rg.deleteLater()

        # Slider accepts value change
        w_sl = create_target(by_id["official-basic-input/slider"])
        try:
            sliders = w_sl.findChildren(Slider)
            self.assertGreaterEqual(len(sliders), 1)
            h_slider = next(s for s in sliders if s.orientation() == Qt.Horizontal)
            h_slider.setValue(77)
            self.assertEqual(h_slider.value(), 77)
        finally:
            w_sl.cleanup()
            w_sl.deleteLater()

        _flush()


if __name__ == "__main__":
    unittest.main()
