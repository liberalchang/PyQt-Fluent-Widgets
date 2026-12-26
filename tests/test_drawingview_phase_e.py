# coding: utf-8
"""Phase E tests: workbench UI/interactions, SVG export, 30x lifecycle, dark/light theme, and perf gate."""
import importlib.util
import time
import unittest
import xml.etree.ElementTree as ET
import numpy as np

from PySide6.QtWidgets import QApplication

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.style_sheet import setTheme
from tests._drawing_helpers import ensure_qapp

HAS_VISPY = importlib.util.find_spec("vispy") is not None


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestPhaseEWorkbenchLifecycleAndPerf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    def test_workbench_demo_color_popover_delete_protection_and_svg(self):
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        wb = DrawingViewWorkbench()
        wb.resize(1280, 760)
        try:
            # Demo scene loaded
            self.assertIn("zone_a", wb.objects)
            self.assertIn("st_a01", wb.objects)
            self.assertEqual(len([o for o in wb.objects.values() if o.kind == "path"]), 4)
            self.assertEqual(wb.selected_ids, ["zone_a"])

            # Color popover preserves exact alpha when unchanged OK (D05)
            orig_fill = wb.objects["zone_a"].fill
            wb._open_color_popover("fill")
            wb.color_popover.accept()
            self.assertEqual(wb.objects["zone_a"].fill, orig_fill)
            self.assertEqual(len(wb._undo_stack), 0)

            # Cancel color popover rolls back preview with zero history
            wb._open_color_popover("fill")
            wb.color_popover.alphaSlider.setValue(80)
            self.assertAlmostEqual(wb.objects["zone_a"].fill[3], 0.80, places=2)
            wb.color_popover.cancel()
            self.assertEqual(wb.objects["zone_a"].fill, orig_fill)
            self.assertEqual(len(wb._undo_stack), 0)

            # Commit color change creates exactly one undo entry
            wb._open_color_popover("fill")
            wb.color_popover.alphaSlider.setValue(45)
            wb.color_popover.accept()
            self.assertAlmostEqual(wb.objects["zone_a"].fill[3], 0.45, places=2)
            self.assertEqual(len(wb._undo_stack), 1)
            self.assertTrue(wb.undo())
            self.assertEqual(wb.objects["zone_a"].fill, orig_fill)

            # Map toggle hides station/path tools and switches away if active
            wb.set_tool("path")
            wb.agvSwitch.setChecked(False)
            QApplication.processEvents()
            self.assertEqual(wb.tool, "select")
            wb.agvSwitch.setChecked(True)
            QApplication.processEvents()

            # Deleting a station referenced by a path is blocked by default
            wb.selected_ids = ["st_a02"]
            self.assertFalse(wb.delete_selected(cascade=False))
            self.assertIn("st_a02", wb.objects)

            # Cascade delete succeeds and single undo restores station + all referencing paths
            self.assertTrue(wb.delete_selected(cascade=True))
            self.assertNotIn("st_a02", wb.objects)
            self.assertTrue(wb.undo())
            self.assertIn("st_a02", wb.objects)
            self.assertEqual(len([o for o in wb.objects.values() if o.kind == "path"]), 4)

            # Valid SVG export
            svg = wb.export_svg_string()
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))

            # Theme switch light <-> dark does NOT alter explicit object colors
            color_before = wb.objects["zone_a"].color
            setTheme(Theme.DARK)
            QApplication.processEvents()
            self.assertEqual(wb.objects["zone_a"].color, color_before)
            setTheme(Theme.LIGHT)
            QApplication.processEvents()
            self.assertEqual(wb.objects["zone_a"].color, color_before)
        finally:
            wb.shutdown()
            wb.deleteLater()

    def test_workbench_lifecycle_30_cycles_no_listener_leak(self):
        from qfluentwidgets.common.config import qconfig
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        # PySide6 doesn't expose raw slot list directly; check clean repeated shutdown & theme emit
        for _ in range(30):
            wb = DrawingViewWorkbench()
            wb.resize(800, 560)
            wb.shutdown()
            wb.shutdown()  # idempotent
            wb.deleteLater()
        QApplication.processEvents()
        # Emitting themeChangedFinished must succeed with zero dead-object errors
        qconfig.themeChangedFinished.emit()

    def test_perf_10k_segments_blank_pick_under_5ms(self):
        from scripts.benchmark_drawingview import bench_blank_pick
        med, p95, _ = bench_blank_pick(10000, warmup=5, trials=40)
        self.assertLessEqual(p95, 5.0, f"10k blank pick P95 too slow: {p95:.3f} ms (median {med:.3f} ms)")

    def test_gallery_workbench_factory_builds(self):
        from examples.liber_gallery._custom_vispy_targets import VISPY_TARGET_FACTORIES

        key = ("vispy-2d-3d-drawing", "drawing-view-workbench")
        self.assertIn(key, VISPY_TARGET_FACTORIES)
        page = VISPY_TARGET_FACTORIES[key](None)
        try:
            self.assertTrue(hasattr(page, "wb"))
        finally:
            if hasattr(page, "wb"):
                page.wb.shutdown()
            page.deleteLater()


if __name__ == '__main__':
    unittest.main()
