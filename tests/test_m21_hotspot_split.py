# coding:utf-8
"""Deterministic regression tests for M21 hotspot large-module splitting."""

import os
from pathlib import Path
import subprocess
import sys
import unittest

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

REPO_ROOT = Path(__file__).resolve().parent.parent
APP = QApplication.instance() or QApplication([])

HOTSPOT_MAIN_FILES = [
    REPO_ROOT / "qfluentwidgets/components/vispy/drawing/workbench.py",
    REPO_ROOT / "qfluentwidgets/components/theme_designer/designer_window.py",
    REPO_ROOT / "qfluentwidgets/components/vispy/scene_view.py",
]

HELPER_GLOBS = [
    (REPO_ROOT / "qfluentwidgets/components/vispy/drawing", "_workbench_*.py"),
    (REPO_ROOT / "qfluentwidgets/components/theme_designer", "_designer_*.py"),
    (REPO_ROOT / "qfluentwidgets/components/vispy", "_scene_view_*.py"),
]


class TestHotspotLineCounts(unittest.TestCase):
    """Verify split modules stay comfortably below the 2,000-line hotspot threshold."""

    def test_main_modules_under_threshold(self):
        for path in HOTSPOT_MAIN_FILES:
            self.assertTrue(path.is_file(), f"Missing hotspot file: {path}")
            line_count = len(path.read_text(encoding="utf-8").splitlines())
            self.assertLess(
                line_count,
                2000,
                f"{path.name} has {line_count} lines (must be < 2000)",
            )
            self.assertLess(
                line_count,
                1800,
                f"{path.name} has {line_count} lines (expected comfortably < 1800)",
            )

    def test_helper_submodules_focused_and_under_1500_lines(self):
        total_helpers = 0
        for folder, pattern in HELPER_GLOBS:
            helpers = sorted(folder.glob(pattern))
            self.assertGreaterEqual(
                len(helpers),
                1,
                f"Expected extracted helpers matching {pattern} in {folder}",
            )
            for path in helpers:
                total_helpers += 1
                line_count = len(path.read_text(encoding="utf-8").splitlines())
                self.assertGreater(line_count, 0, f"Empty helper file: {path}")
                self.assertLess(
                    line_count,
                    1500,
                    f"{path.name} has {line_count} lines (must be < 1500)",
                )
        self.assertGreaterEqual(total_helpers, 6)


class TestCompatibilityAndIsolation(unittest.TestCase):
    """Verify public identities, Qt Signal placement, no __all__ leaks, and lazy imports."""

    def test_public_imports_identities_and_modules(self):
        import qfluentwidgets
        from qfluentwidgets.components import vispy as vispy_pkg
        from qfluentwidgets.components import theme_designer as td_pkg
        from qfluentwidgets.components.vispy import scene_view as sv_mod
        from qfluentwidgets.components.vispy.drawing import workbench as wb_mod
        from qfluentwidgets.components.theme_designer import designer_window as dw_mod

        # Class identities across package re-exports and canonical modules
        self.assertIs(vispy_pkg.VispySceneView, sv_mod.VispySceneView)
        self.assertIs(vispy_pkg.LayerStatus, sv_mod.LayerStatus)
        self.assertIs(vispy_pkg.CameraState, sv_mod.CameraState)
        self.assertIs(vispy_pkg.SceneLayerInfo, sv_mod.SceneLayerInfo)
        self.assertIs(td_pkg.ThemeDesignerWidget, dw_mod.ThemeDesignerWidget)
        self.assertIs(td_pkg.ThemeDesignerDialog, dw_mod.ThemeDesignerDialog)

        # Canonical __module__ preserved for public API manifest checks
        for cls in (
            sv_mod.VispySceneView,
            sv_mod.LayerStatus,
            sv_mod.CameraState,
            sv_mod.SceneLayerInfo,
        ):
            self.assertEqual(cls.__module__, "qfluentwidgets.components.vispy.scene_view")

        # Expected re-exports remain importable from original modules
        for name in (
            "is_scene_alive",
            "LoadJobState",
            "LoadTaskHandle",
            "sample_scalar_colormap",
            "scalar_to_colormap_with_range",
            "compute_lambertian_colors",
        ):
            self.assertTrue(hasattr(sv_mod, name), f"Missing {name} on scene_view")

        for name in (
            "parse_compat_draft_json",
            "load_compat_draft_json",
            "_InlineSettingRow",
            "ThemeDesignerWidget",
            "ThemeDesignerDialog",
        ):
            self.assertTrue(hasattr(dw_mod, name), f"Missing {name} on designer_window")

        for name in (
            "DrawingViewWorkbench",
            "ColorPopover",
            "_ToolRailButton",
            "_ColorSwatchButton",
            "_WorkbenchOverlayWidget",
            "_ZONE_PRESETS",
            "_TOOL_SPECS",
        ):
            self.assertTrue(hasattr(wb_mod, name), f"Missing {name} on workbench")

        # No internal helper submodule names leaked into top-level __all__ or dir()
        forbidden_prefixes = ("_workbench_", "_designer_", "_scene_view_")
        leaked_all = [n for n in qfluentwidgets.__all__ if n.startswith(forbidden_prefixes)]
        leaked_dir = [n for n in dir(qfluentwidgets) if n.startswith(forbidden_prefixes)]
        self.assertEqual(leaked_all, [])
        self.assertEqual(leaked_dir, [])

    def test_signals_stay_on_qobject_classes_not_plain_mixins(self):
        from qfluentwidgets.components.vispy import scene_view as sv_mod
        from qfluentwidgets.components.vispy.drawing import workbench as wb_mod
        from qfluentwidgets.components.theme_designer import designer_window as dw_mod

        plain_mixins = (
            sv_mod._SceneViewMaterialMixin,
            sv_mod._SceneViewCameraMixin,
            dw_mod._DesignerPagesMixin,
            dw_mod._DesignerEditorsMixin,
            dw_mod._DesignerPreviewMixin,
            wb_mod._WorkbenchSceneMixin,
            wb_mod._WorkbenchInspectorMixin,
            wb_mod._WorkbenchExportMixin,
        )
        for mixin in plain_mixins:
            self.assertFalse(issubclass(mixin, QObject), f"{mixin} should remain a plain mixin")
            declared_signals = [k for k, v in mixin.__dict__.items() if isinstance(v, Signal)]
            self.assertEqual(declared_signals, [], f"Signals must not live on plain mixin {mixin}")

        # Verify key Signal declarations live directly on their QObject subclasses
        sv_sigs = {k for k, v in sv_mod.VispySceneView.__dict__.items() if isinstance(v, Signal)}
        self.assertTrue(
            {
                "loadStarted",
                "loadFinished",
                "loadFailed",
                "loadCancelled",
                "loadDegraded",
                "loadsDrained",
                "layersChanged",
                "layerAdded",
                "layerRemoved",
                "layerSelectionChanged",
                "layerVisibilityChanged",
                "cameraChanged",
                "measurementChanged",
            }.issubset(sv_sigs)
        )
        dw_sigs = {k for k, v in dw_mod.ThemeDesignerWidget.__dict__.items() if isinstance(v, Signal)}
        self.assertTrue({"applied", "cancelled"}.issubset(dw_sigs))
        cp_sigs = {k for k, v in wb_mod.ColorPopover.__dict__.items() if isinstance(v, Signal)}
        self.assertTrue({"previewChanged", "committed", "cancelled"}.issubset(cp_sigs))
        row_sigs = {k for k, v in dw_mod._InlineSettingRow.__dict__.items() if isinstance(v, Signal)}
        self.assertIn("expandToggled", row_sigs)

    def test_lazy_optional_dependency_isolation(self):
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONPATH"] = str(REPO_ROOT)
        code = (
            "import sys, qfluentwidgets\n"
            "loaded = [m for m in ('numpy', 'vispy', 'open3d', 'PIL') if m in sys.modules]\n"
            "assert not loaded, f'Optional deps eagerly imported: {loaded}'\n"
            "priv = [n for n in qfluentwidgets.__all__ if n.startswith(('_workbench_', '_designer_', '_scene_view_'))]\n"
            "assert not priv, f'Private names leaked into __all__: {priv}'\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)


class TestSmokeWorkflowsOffscreen(unittest.TestCase):
    """Smoke-test instantiation, key workflows, and clean teardown under offscreen."""

    def test_drawing_workbench_smoke(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy not installed")
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        wb = DrawingViewWorkbench(blank=False)
        try:
            wb.resize(1200, 760)
            self.assertFalse(wb.is_blank_scene())
            wb.set_tool("zone")
            self.assertEqual(wb.current_tool(), "zone")
            wb.set_zone_preset("slot")
            wb.set_zone_shape("polygon")
            svg = wb.export_svg_string()
            self.assertIn("<svg", svg)
            self.assertIn("</svg>", svg)
            wb.new_blank_scene()
            self.assertTrue(wb.is_blank_scene())
            wb.load_demo_basemap_only()
            self.assertIn("bm_walls", wb.document.entities)
        finally:
            wb.shutdown()
            wb.deleteLater()
            APP.processEvents()

    def test_theme_designer_smoke(self):
        from qfluentwidgets.components.theme_designer.designer_window import (
            ThemeDesignerDialog,
            ThemeDesignerWidget,
            parse_compat_draft_json,
        )

        designer = ThemeDesignerWidget()
        try:
            designer.resize(1180, 740)
            orig_accent = designer.draft().accentColor
            d = designer.draft()
            d.accentColor = "#2372EA"
            designer.setDraft(d)
            self.assertEqual(designer.draft().accentColor, "#2372EA")
            self.assertTrue(designer.undo())
            self.assertEqual(designer.draft().accentColor, orig_accent)
            self.assertTrue(designer.redo())
            self.assertEqual(designer.draft().accentColor, "#2372EA")

            raw_json = designer.exportDraftJson()
            parsed, issues = parse_compat_draft_json(raw_json)
            self.assertIsNotNone(parsed)
            self.assertFalse([i for i in issues if i.severity == "error"])

            designer.tokenSearch.setText("圆角")
            self.assertEqual(designer.leftStack.currentIndex(), 5)
            designer.tokenSearch.clear()
            designer.selectCategory("metrics")
            designer.selectCategory("common")
        finally:
            designer.cleanup()
            designer.deleteLater()
            APP.processEvents()

        dlg = ThemeDesignerDialog()
        try:
            self.assertIsNotNone(dlg.designer)
        finally:
            dlg.designer.cleanup()
            dlg.deleteLater()
            APP.processEvents()

    def test_vispy_scene_view_smoke(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy not installed")
        from qfluentwidgets.components.vispy.scene_assets import (
            AssetFormat,
            ColorMode,
            PointCloudData,
            SceneAsset,
        )
        from qfluentwidgets.components.vispy.scene_view import CameraState, VispySceneView

        view = VispySceneView()
        try:
            xyz = np.array([[0.0, 0.0, 0.0], [1.0, 2.0, 3.0], [-1.0, 0.5, 1.5]], dtype=np.float32)
            asset = SceneAsset(
                asset_format=AssetFormat.PLY,
                source="smoke.ply",
                name="smoke_cloud",
                payload=PointCloudData(
                    xyz=xyz,
                    raw_point_count=3,
                    point_count=3,
                    bounds=np.vstack([xyz.min(axis=0), xyz.max(axis=0)]),
                ),
                local_bounds=np.vstack([xyz.min(axis=0), xyz.max(axis=0)]),
            )
            lid = view.add_asset(asset, fit=True)
            self.assertEqual(len(view.layers()), 1)
            self.assertTrue(view.set_color_mode(lid, ColorMode.SOLID, color="#336699"))
            self.assertTrue(view.reset_material(lid))
            view.set_view("top")
            cam = view.camera_state
            self.assertIsInstance(cam, CameraState)
            self.assertEqual(cam.view_mode, "top")
            self.assertTrue(view.fit_layer(lid))
            self.assertTrue(view.remove_layer(lid))
            self.assertEqual(len(view.layers()), 0)
            view.clear_scene()
        finally:
            view.shutdown()
            view.deleteLater()
            APP.processEvents()


if __name__ == "__main__":
    unittest.main()
