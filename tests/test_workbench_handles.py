# coding:utf-8
"""Regression tests for temporary 8-handle editing on editable geometries in DrawingViewWorkbench."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtWidgets import QApplication

from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench
from tests._drawing_helpers import ensure_qapp

HAS_VISPY = importlib.util.find_spec("vispy") is not None


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestWorkbenchHandles(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = ensure_qapp()

    def _make_wb(self) -> DrawingViewWorkbench:
        wb = DrawingViewWorkbench()
        wb.resize(1280, 760)
        wb.show()
        QApplication.processEvents()
        return wb

    def _close_wb(self, wb: DrawingViewWorkbench) -> None:
        wb.shutdown()
        wb.close()
        wb.deleteLater()
        QApplication.processEvents()

    def test_default_zone_a_has_8_handles_and_syncs_on_selection_change(self) -> None:
        wb = self._make_wb()
        try:
            cv = wb.drawingWidget.canvas
            im = cv.interaction_manager

            # Default selected zone_a (editable rectangle) has 8 handles
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_a"])
            self.assertTrue(wb.drawingWidget.getCreateHandles())
            handles = im.getActiveHandles()
            self.assertEqual(len(handles), 8)

            # Station -> handles disabled
            cv.selection_manager.setSelection(["st_a01"])
            QApplication.processEvents()
            self.assertFalse(wb.drawingWidget.getCreateHandles())
            self.assertEqual(len(im.getActiveHandles()), 0)

            # Bound path -> handles disabled
            cv.selection_manager.setSelection(["p_1"])
            QApplication.processEvents()
            self.assertFalse(wb.drawingWidget.getCreateHandles())
            self.assertEqual(len(im.getActiveHandles()), 0)

            # Basemap -> handles disabled
            cv.selection_manager.setSelection(["bm_walls"])
            QApplication.processEvents()
            self.assertFalse(wb.drawingWidget.getCreateHandles())
            self.assertEqual(len(im.getActiveHandles()), 0)

            # Multi-select -> handles disabled
            wb.select_layer("zones")
            QApplication.processEvents()
            self.assertFalse(wb.drawingWidget.getCreateHandles())
            self.assertEqual(len(im.getActiveHandles()), 0)

            # Back to single editable zone -> 8 handles re-enabled
            cv.selection_manager.setSelection(["zone_review"])
            QApplication.processEvents()
            self.assertTrue(wb.drawingWidget.getCreateHandles())
            self.assertEqual(len(im.getActiveHandles()), 8)

            # Locking the layer disables handles (and clears locked selection)
            wb.toggle_layer_locked("zones")
            QApplication.processEvents()
            self.assertFalse(wb.drawingWidget.getCreateHandles())
            self.assertEqual(len(im.getActiveHandles()), 0)

            # Unlocking and re-selecting re-enables 8 handles
            wb.toggle_layer_locked("zones")
            cv.selection_manager.setSelection(["zone_review"])
            QApplication.processEvents()
            self.assertTrue(wb.drawingWidget.getCreateHandles())
            self.assertEqual(len(im.getActiveHandles()), 8)
        finally:
            self._close_wb(wb)

    def test_drag_zone_a_corner_handle_resizes_and_undoes(self) -> None:
        wb = self._make_wb()
        try:
            cv = wb.drawingWidget.canvas
            cs = cv.coordinate_system
            im = cv.interaction_manager

            orig = wb.drawingWidget.getPrimitiveSnapshot("zone_a")
            orig_pos = orig.pos
            orig_size = orig.size

            # Find top-right corner handle (index 2: x+w, y+h)
            corner = next(h for h in im.getActiveHandles() if h.role == "corner" and h.index == 2)
            s_start = cs.worldToScreen(*corner.world_pos)
            s_end = cs.worldToScreen(corner.world_pos[0] + 1.5, corner.world_pos[1] + 1.0)

            im.handleMousePress(s_start[0], s_start[1], "left")
            im.handleMouseMove(s_end[0], s_end[1])
            im.handleMouseRelease(s_end[0], s_end[1], "left")
            QApplication.processEvents()

            after = wb.drawingWidget.getPrimitiveSnapshot("zone_a")
            self.assertAlmostEqual(after.pos[0], orig_pos[0], places=3)
            self.assertAlmostEqual(after.pos[1], orig_pos[1], places=3)
            self.assertAlmostEqual(after.size[0], orig_size[0] + 1.5, places=2)
            self.assertAlmostEqual(after.size[1], orig_size[1] + 1.0, places=2)

            self.assertTrue(wb.drawingWidget.canUndo())
            wb.undo()
            undone = wb.drawingWidget.getPrimitiveSnapshot("zone_a")
            self.assertAlmostEqual(undone.pos[0], orig_pos[0], places=3)
            self.assertAlmostEqual(undone.pos[1], orig_pos[1], places=3)
            self.assertAlmostEqual(undone.size[0], orig_size[0], places=3)
            self.assertAlmostEqual(undone.size[1], orig_size[1], places=3)
        finally:
            self._close_wb(wb)


if __name__ == "__main__":
    unittest.main()
