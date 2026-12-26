# coding: utf-8
"""Phase E tests (updated for real InteractiveDrawingWidget/DrawingDocument workbench)."""
import importlib.util
import unittest
import xml.etree.ElementTree as ET

from PySide6.QtWidgets import QApplication

from qfluentwidgets.common.config import Theme, qconfig
from qfluentwidgets.common.style_sheet import setTheme
from tests._drawing_helpers import ensure_qapp

HAS_VISPY = importlib.util.find_spec("vispy") is not None


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestPhaseEWorkbenchLifecycleAndPerf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    def test_workbench_uses_real_document_vispy_stack_and_svg(self):
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench
        from qfluentwidgets.components.vispy.drawing.drawing_canvas import InteractiveDrawingCanvas

        wb = DrawingViewWorkbench()
        wb.resize(1280, 760)
        try:
            # Must be backed by real InteractiveDrawingCanvas & DrawingDocument
            self.assertIsInstance(wb.drawingWidget.canvas, InteractiveDrawingCanvas)
            self.assertIs(wb.document, wb.drawingWidget.canvas.document)
            self.assertFalse(hasattr(wb, "objects"))
            self.assertFalse(hasattr(wb, "_undo_stack"))
            self.assertIn("zone_a", wb.document.entities)
            self.assertIn("st_a01", wb.document.entities)
            self.assertEqual(len([e for e in wb.document.entities.values() if e.kind == "path"]), 4)
            self.assertEqual(len(wb.document.relations), 4)
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_a"])

            # Color popover preserves exact alpha when unchanged OK (D05) & zero undo
            orig_fill = wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor
            wb._open_color_popover("fillColor")
            wb.color_popover.accept()
            self.assertEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor, orig_fill)
            self.assertFalse(wb.drawingWidget.canUndo())

            # Cancel color popover rolls back preview with zero history
            wb._open_color_popover("fillColor")
            wb.color_popover.alphaSlider.setValue(80)
            wb.color_popover.cancel()
            self.assertEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor, orig_fill)
            self.assertFalse(wb.drawingWidget.canUndo())

            # Commit color change creates exactly one undo entry
            wb._open_color_popover("fillColor")
            wb.color_popover.alphaSlider.setValue(45)
            wb.color_popover.accept()
            self.assertAlmostEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor[3], 0.45, places=2)
            self.assertTrue(wb.drawingWidget.canUndo())
            self.assertTrue(wb.undo())
            self.assertEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor, orig_fill)

            # Deleting a station referenced by paths is blocked by default
            wb.drawingWidget.canvas.selection_manager.setSelection(["st_a02"])
            self.assertFalse(wb.delete_selected(cascade=False))
            self.assertIn("st_a02", wb.document.entities)

            # Cascade delete succeeds and single undo restores station + all referencing paths
            self.assertTrue(wb.delete_selected(cascade=True))
            self.assertNotIn("st_a02", wb.document.entities)
            self.assertTrue(wb.undo())
            self.assertIn("st_a02", wb.document.entities)
            self.assertEqual(len([e for e in wb.document.entities.values() if e.kind == "path"]), 4)

            # Valid SVG export contains full basemap markers & path arrows
            svg = wb.export_svg_string()
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIn('marker-end="url(#arrow)"', svg)

            # Theme switch light <-> dark preserves explicit object colors
            c_before = wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.borderColor
            setTheme(Theme.DARK)
            QApplication.processEvents()
            self.assertEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.borderColor, c_before)
            setTheme(Theme.LIGHT)
            QApplication.processEvents()
            self.assertEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.borderColor, c_before)
        finally:
            wb.shutdown()
            wb.deleteLater()

    def test_workbench_lifecycle_30_cycles_returns_to_baseline(self):
        from qfluentwidgets.components.vispy.drawing.drawing_canvas import active_drawing_canvas_count
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        base_live = active_drawing_canvas_count()
        for _ in range(30):
            wb = DrawingViewWorkbench()
            wb.resize(800, 560)
            self.assertEqual(active_drawing_canvas_count(), base_live + 1)
            wb.shutdown()
            wb.shutdown()  # idempotent
            self.assertEqual(active_drawing_canvas_count(), base_live)
            wb.deleteLater()
        QApplication.processEvents()
        qconfig.themeChangedFinished.emit()
        self.assertEqual(active_drawing_canvas_count(), base_live)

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
            self.assertGreater(len(page.wb.document.entities), 0)
        finally:
            if hasattr(page, "wb"):
                page.wb.shutdown()
            page.deleteLater()


if __name__ == '__main__':
    unittest.main()
