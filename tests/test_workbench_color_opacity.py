# coding:utf-8
"""Regression tests for multi-select RGB preservation, mixed popover OK no-op,
and non-drag opacity slider keyboard commits in DrawingViewWorkbench.
"""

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

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench
from tests._drawing_helpers import ensure_qapp

HAS_VISPY = importlib.util.find_spec("vispy") is not None


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestWorkbenchColorOpacity(unittest.TestCase):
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

    def _zone_fills(self, wb: DrawingViewWorkbench) -> dict:
        return {
            zid: tuple(float(c) for c in wb.drawingWidget.getPrimitiveSnapshot(zid).style.fillColor)
            for zid in ("zone_a", "zone_review", "zone_charge")
        }

    def _zone_borders(self, wb: DrawingViewWorkbench) -> dict:
        return {
            zid: tuple(float(c) for c in wb.drawingWidget.getPrimitiveSnapshot(zid).style.borderColor)
            for zid in ("zone_a", "zone_review", "zone_charge")
        }

    def test_multiselect_alpha_spin_preserves_rgb_and_single_undo(self) -> None:
        wb = self._make_wb()
        try:
            orig = self._zone_fills(wb)
            wb.select_layer("zones")
            self.assertEqual(set(wb.drawingWidget.getSelectedPrimitives()), set(orig.keys()))

            wb.alphaSpin.setValue(53.0)
            wb.alphaSpin.editingFinished.emit()
            QApplication.processEvents()

            after = self._zone_fills(wb)
            for zid, orig_rgba in orig.items():
                self.assertEqual(after[zid][:3], orig_rgba[:3], f"{zid} RGB overwritten!")
                self.assertAlmostEqual(after[zid][3], 0.53, places=4)

            self.assertTrue(wb.drawingWidget.canUndo())
            wb.undo()
            undone = self._zone_fills(wb)
            for zid, orig_rgba in orig.items():
                self.assertEqual(undone[zid], orig_rgba)
            self.assertFalse(wb.drawingWidget.canUndo())
        finally:
            self._close_wb(wb)

    def test_multiselect_opacity_slider_drag_preserves_rgb_and_single_undo(self) -> None:
        wb = self._make_wb()
        try:
            orig = self._zone_fills(wb)
            wb.select_layer("zones")

            wb.opacitySlider.sliderPressed.emit()
            wb.opacitySlider.setValue(40)
            wb.opacitySlider.setValue(53)
            # During drag, document is not mutated yet
            self.assertFalse(wb.drawingWidget.canUndo())
            wb.opacitySlider.sliderReleased.emit()
            QApplication.processEvents()

            after = self._zone_fills(wb)
            for zid, orig_rgba in orig.items():
                self.assertEqual(after[zid][:3], orig_rgba[:3], f"{zid} RGB overwritten on drag!")
                self.assertAlmostEqual(after[zid][3], 0.53, places=4)

            self.assertTrue(wb.drawingWidget.canUndo())
            wb.undo()
            undone = self._zone_fills(wb)
            for zid, orig_rgba in orig.items():
                self.assertEqual(undone[zid], orig_rgba)
            self.assertFalse(wb.drawingWidget.canUndo())
        finally:
            self._close_wb(wb)

    def test_mixed_fill_and_stroke_popover_ok_unchanged_is_noop(self) -> None:
        wb = self._make_wb()
        try:
            orig_fills = self._zone_fills(wb)
            orig_borders = self._zone_borders(wb)
            rev_before = wb.drawingWidget.canvas.document.revision
            wb.select_layer("zones")

            # Mixed fill colors: open -> OK unchanged -> zero change, zero history
            wb._open_color_popover("fillColor")
            self.assertTrue(wb.color_popover.is_open)
            wb.color_popover.accept()
            QApplication.processEvents()
            self.assertEqual(self._zone_fills(wb), orig_fills)
            self.assertFalse(wb.drawingWidget.canUndo())
            self.assertEqual(wb.drawingWidget.canvas.document.revision, rev_before)

            # Mixed stroke colors: open -> OK unchanged -> zero change, zero history
            wb._open_color_popover("strokeColor")
            self.assertTrue(wb.color_popover.is_open)
            wb.color_popover.accept()
            QApplication.processEvents()
            self.assertEqual(self._zone_borders(wb), orig_borders)
            self.assertFalse(wb.drawingWidget.canUndo())
            self.assertEqual(wb.drawingWidget.canvas.document.revision, rev_before)

            # Mixed fill colors: open -> edit ONLY alpha slider -> OK -> RGB preserved per entity
            wb._open_color_popover("fillColor")
            wb.color_popover.alphaSlider.setValue(60)
            wb.color_popover.accept()
            QApplication.processEvents()
            after_alpha = self._zone_fills(wb)
            for zid, orig_rgba in orig_fills.items():
                self.assertEqual(after_alpha[zid][:3], orig_rgba[:3])
                self.assertAlmostEqual(after_alpha[zid][3], 0.60, places=4)
            self.assertTrue(wb.drawingWidget.canUndo())
            wb.undo()
            self.assertEqual(self._zone_fills(wb), orig_fills)

            # Mixed fill colors: open -> edit ONLY HEX -> OK -> alpha preserved per entity
            wb._open_color_popover("fillColor")
            wb.color_popover.hexEdit.setText("#AA3355")
            wb.color_popover.hexEdit.textEdited.emit("#AA3355")
            wb.color_popover.accept()
            QApplication.processEvents()
            after_rgb = self._zone_fills(wb)
            for zid, orig_rgba in orig_fills.items():
                self.assertAlmostEqual(after_rgb[zid][3], orig_rgba[3], places=4)
                self.assertNotEqual(after_rgb[zid][:3], orig_rgba[:3])
            wb.undo()
            self.assertEqual(self._zone_fills(wb), orig_fills)
        finally:
            self._close_wb(wb)

    def test_single_select_keyboard_right_on_opacity_slider_commits(self) -> None:
        wb = self._make_wb()
        try:
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_a"])
            orig = wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor
            self.assertAlmostEqual(orig[3], 0.18, places=4)
            self.assertFalse(wb.drawingWidget.canUndo())

            wb.opacitySlider.setFocus()
            QTest.keyClick(wb.opacitySlider, Qt.Key_Right)
            QApplication.processEvents()

            self.assertEqual(int(round(wb.alphaSpin.value())), 19)
            self.assertEqual(wb.opacitySlider.value(), 19)
            after = wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor
            self.assertEqual(after[:3], orig[:3])
            self.assertAlmostEqual(after[3], 0.19, places=4)
            self.assertTrue(wb.drawingWidget.canUndo())

            wb.undo()
            undone = wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor
            self.assertAlmostEqual(undone[3], 0.18, places=4)
            self.assertFalse(wb.drawingWidget.canUndo())
        finally:
            self._close_wb(wb)


if __name__ == "__main__":
    unittest.main()
