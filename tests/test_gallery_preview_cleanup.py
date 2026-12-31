# coding:utf-8
"""Regression tests for FluentKit-only Gallery previews and per-control preview factories."""

from __future__ import annotations

import ast
import importlib.util
import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from fluentkit import (
    ClickableSlider,
    DensityMode,
    LabelLineEdit,
    SimpleCardWidget,
    Theme,
    ToolTipSlider,
    resetDesignTokens,
    setDensity,
    setTheme,
)

BANNED_NATIVE_WIDGETS = frozenset(
    {
        "QLabel",
        "QPushButton",
        "QComboBox",
        "QSlider",
        "QSpinBox",
        "QLineEdit",
        "QCheckBox",
        "QRadioButton",
        "QTabWidget",
        "QSplitter",
        "QScrollArea",
        "QFrame",
        "QGroupBox",
    }
)

DEMO_SOURCE_FILES = (
    "previews.py",
    "extra_previews.py",
    "custom_targets.py",
    "_official_target_base.py",
    "_official_embedded_targets.py",
    "_official_extra_targets.py",
    "_custom_m14_m16_targets.py",
    "_custom_vispy_targets.py",
    "extended_targets.py",
    "_adaptive_nav_window_demo.py",
    "pages/window_material_page.py",
    "pages/file_manager_page.py",
    "pages/scene_viewer_page.py",
)

ERROR_FALLBACK_TEXTS = ("预览加载失败", "未注册控件目标", "未注册预览", "未找到官方控件示例")


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app = QApplication.instance()
    if app is not None:
        app.processEvents()


def _scan_banned_native_widgets(tree: ast.AST, label: str) -> list[str]:
    hits: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and "QtWidgets" in node.module:
            for alias in node.names:
                if alias.name in BANNED_NATIVE_WIDGETS:
                    hits.append(f"{label}:{node.lineno} imports {alias.name}")
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else "")
            if name in BANNED_NATIVE_WIDGETS:
                hits.append(f"{label}:{node.lineno} instantiates {name}")
        elif isinstance(node, ast.ClassDef):
            for base in node.bases:
                name = base.id if isinstance(base, ast.Name) else (base.attr if isinstance(base, ast.Attribute) else "")
                if name in BANNED_NATIVE_WIDGETS:
                    hits.append(f"{label}:{node.lineno} subclasses {name}")
    return hits


class TestGalleryPreviewCleanup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv[:1])

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT, save=False)
        setDensity(DensityMode.STANDARD)
        _flush()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT, save=False)
        setDensity(DensityMode.STANDARD)
        _flush()

    def test_demo_sources_free_of_banned_native_widgets(self):
        gallery_dir = REPO_ROOT / "examples" / "liber_gallery"
        hits: list[str] = []
        for rel in DEMO_SOURCE_FILES:
            path = gallery_dir / rel
            self.assertTrue(path.is_file(), f"missing demo source: {rel}")
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            hits.extend(_scan_banned_native_widgets(tree, rel))
        self.assertEqual(hits, [], "Native Qt widgets remain in Gallery demo/preview sources:\n" + "\n".join(hits))

    def test_doc_code_snippets_use_fluentkit_controls(self):
        from examples.liber_gallery import custom_items, official_items
        from examples.liber_gallery.catalog import ALL_ENTRIES

        snippets: list[tuple[str, str]] = []
        for entry in ALL_ENTRIES:
            snippets.append((str(entry["id"]), str(entry.get("code") or "")))
        for source_name, specs in (("custom", custom_items.SPECS), ("official", official_items.SPECS)):
            for entry_id, spec_list in specs.items():
                for spec in spec_list:
                    snippets.append((f"{source_name}:{entry_id}/{spec.get('targetKey', '')}", str(spec.get("code") or "")))

        hits: list[str] = []
        for label, code in snippets:
            if not code.strip():
                continue
            try:
                tree = ast.parse(code, filename=label)
            except SyntaxError as exc:
                self.fail(f"{label}: snippet syntax error: {exc}")
            hits.extend(_scan_banned_native_widgets(tree, label))
        self.assertEqual(hits, [], "Doc snippets still reference native Qt widgets:\n" + "\n".join(hits))

    def test_preview_manifest_maps_factories_to_controls(self):
        from examples.liber_gallery import preview_manifest as manifest
        from examples.liber_gallery import gallery_navigation as navigation
        from examples.liber_gallery.official_loader import is_official_factory
        from examples.liber_gallery.previews import PREVIEW_FACTORIES

        nav_rows = [row for row in manifest.MANIFEST if row["isNavigationItem"]]
        self.assertEqual(len(nav_rows), len(navigation.ITEMS))
        self.assertEqual({row["itemId"] for row in nav_rows}, {item["itemId"] for item in navigation.ITEMS})

        factory_map = manifest.PREVIEW_FACTORY_MAP
        enhanced = factory_map.get("enhanced_inputs")
        self.assertIsNotNone(enhanced)
        self.assertTrue(enhanced["isOverview"])
        names = {w["name"] for w in enhanced["widgets"]}
        self.assertTrue({"LabelLineEdit", "ClickableSlider", "ToolTipSlider"} <= names)

        for key, expected_widget in (
            ("label_line_edit", "enhanced-inputs/label-line-edit"),
            ("clickable_slider", "enhanced-inputs/clickable-slider"),
            ("tool_tip_slider", "enhanced-inputs/tool-tip-slider"),
            ("command_manager", "command-palette/command-manager"),
            ("scene_property_binder", "scene-property-panel/scene-property-binder"),
            ("chart_manager", "echarts-chart/chart-manager"),
            ("menu_bar_item", "menu-bar/menu-bar-item"),
            ("hybrid_splash_screen", "hybrid-window/hybrid-splash-screen"),
        ):
            self.assertIn(key, PREVIEW_FACTORIES)
            entry = factory_map.get(key)
            self.assertIsNotNone(entry, f"manifest missing factory key {key}")
            self.assertFalse(entry["isOverview"], f"{key} should be a per-control factory")
            self.assertIn(expected_widget, [w["itemId"] for w in entry["widgets"]])

        # Every per-control row resolves either to a direct factory or a split navigation target.
        for row in manifest.per_control_rows():
            key = row["previewKey"]
            self.assertTrue(key, f"empty previewKey for {row['itemId']}")
            self.assertTrue(
                key in PREVIEW_FACTORIES or key in navigation.BY_ID or is_official_factory(key),
                f"unresolvable previewKey {key!r} for {row['itemId']}",
            )

    def test_split_item_ids_resolve_through_create_preview_widget(self):
        from examples.liber_gallery.previews import create_preview_widget

        for item_id, cls in (
            ("enhanced-inputs/label-line-edit", LabelLineEdit),
            ("enhanced-inputs/clickable-slider", ClickableSlider),
            ("enhanced-inputs/tool-tip-slider", ToolTipSlider),
        ):
            w = create_preview_widget(item_id)
            try:
                _flush()
                self.assertIsNotNone(w.findChild(cls), f"{item_id} did not render {cls.__name__}")
                texts = [lb.text() for lb in w.findChildren(QLabel)]
                for bad in ERROR_FALLBACK_TEXTS:
                    self.assertNotIn(bad, texts)
            finally:
                w.close()
                w.deleteLater()
                _flush()

    def test_per_control_preview_factories_create_themed_cards(self):
        from examples.liber_gallery.widget_previews import create_widget_preview

        per_control_keys = (
            "label_line_edit",
            "clickable_slider",
            "tool_tip_slider",
            "enhanced_inputs",
            "command_manager",
            "chart_manager",
            "menu_bar_item",
            "hybrid_splash_screen",
            "scene_property_binder",
            "enhanced-inputs/label-line-edit",
            "enhanced-inputs/clickable-slider",
            "enhanced-inputs/tool-tip-slider",
            "command-palette/command-manager",
            "menu-bar/menu-bar-item",
        )
        before_visible = {w for w in self.app.topLevelWidgets() if w.isVisible()}

        for key in per_control_keys:
            with self.subTest(key=key):
                w = create_widget_preview(key)
                try:
                    self.assertIsInstance(w, QWidget)
                    self.assertIsInstance(
                        w,
                        SimpleCardWidget,
                        f"{key} preview root must be a themed FluentKit card, got {type(w).__name__}",
                    )
                    new_visible = {x for x in self.app.topLevelWidgets() if x.isVisible()} - before_visible
                    self.assertEqual(new_visible, set(), f"{key} opened windows on creation")
                    w.resize(900, 560)
                    w.show()
                    _flush()
                    texts = [lb.text() for lb in w.findChildren(QLabel)]
                    for bad in ERROR_FALLBACK_TEXTS:
                        self.assertNotIn(bad, texts, f"{key} hit error fallback: {texts}")
                finally:
                    cleanup = getattr(w, "cleanup", None)
                    if callable(cleanup):
                        cleanup()
                    w.close()
                    w.deleteLater()
                    _flush()

        # Combined overview factory stays available for legacy/overview pages.
        combined = create_widget_preview("enhanced_inputs")
        try:
            self.assertIsNotNone(combined.findChild(LabelLineEdit))
            self.assertIsNotNone(combined.findChild(ClickableSlider))
            self.assertIsNotNone(combined.findChild(ToolTipSlider))
        finally:
            combined.close()
            combined.deleteLater()
            _flush()

        # Focused component checks.
        label_widget = create_widget_preview("label_line_edit")
        try:
            self.assertIsNotNone(label_widget.findChild(LabelLineEdit))
        finally:
            label_widget.deleteLater()

        menu_widget = create_widget_preview("menu_bar_item")
        try:
            self.assertTrue(hasattr(menu_widget, "menuBarItem"))
        finally:
            menu_widget.deleteLater()

        chart_widget = create_widget_preview("chart_manager")
        try:
            self.assertTrue(hasattr(chart_widget, "chartManager"))
        finally:
            chart_widget.cleanup()
            chart_widget.deleteLater()

        if importlib.util.find_spec("vispy") is not None:
            binder_widget = create_widget_preview("scene_property_binder")
            try:
                self.assertTrue(hasattr(binder_widget, "binder"))
                self.assertIs(binder_widget.binder.scene(), binder_widget.sceneView)
            finally:
                binder_widget.cleanup()
                binder_widget.deleteLater()

    def test_new_chart_and_vispy_preview_factories_registered(self):
        import json
        import re

        from examples.liber_gallery import preview_i18n as pi
        from examples.liber_gallery.widget_shot_previews import WIDGET_SHOT_FACTORIES, _build_chart_option, get_preview_factory

        new_ids = {
            "LineChart", "AreaChart", "BarChart", "PieChart", "DonutChart", "ScatterChart",
            "RadarChart", "GaugeChart", "CandlestickChart", "TreemapChart", "MapChart", "Chart3D",
            "VispySceneView", "ImageAsset", "PcdAsset", "PlyAsset", "StlAsset", "GlbAsset", "ColorBar",
        }
        self.assertTrue(new_ids <= set(WIDGET_SHOT_FACTORIES))
        for wid in sorted(new_ids):
            self.assertTrue(callable(get_preview_factory(wid)), wid)

        chart_ids = {
            "LineChart", "AreaChart", "BarChart", "PieChart", "DonutChart", "ScatterChart",
            "RadarChart", "GaugeChart", "CandlestickChart", "TreemapChart", "MapChart", "Chart3D",
        }
        previous = pi.preview_language()
        try:
            pi.set_preview_language("en")
            for wid in sorted(chart_ids):
                with self.subTest(id=wid):
                    option, _pre_js = _build_chart_option(wid)
                    self.assertIn("title", option)
                    self.assertTrue(option.get("title", {}).get("text"))
                    self.assertTrue(option.get("series"))
                    blob = json.dumps(option, ensure_ascii=False)
                    self.assertIsNone(re.search(r"[\u4e00-\u9fff]", blob), f"{wid} English option contains CJK")
        finally:
            pi.set_preview_language(previous)

    def test_preview_root_background_follows_dark_theme(self):
        from examples.liber_gallery.widget_previews import create_widget_preview

        setTheme(Theme.DARK, save=False)
        _flush()
        w = create_widget_preview("label_line_edit")
        try:
            w.resize(420, 240)
            w.show()
            _flush()
            img = w.grab().toImage()
            pixel = img.pixelColor(6, img.height() // 2)
            self.assertLess(
                pixel.lightness(),
                120,
                f"Dark preview root should not paint a light surface, got {pixel.name()}",
            )
        finally:
            w.close()
            w.deleteLater()
            _flush()


if __name__ == "__main__":
    unittest.main()
