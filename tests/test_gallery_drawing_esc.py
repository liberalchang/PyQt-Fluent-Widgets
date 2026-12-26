# coding:utf-8
"""Regression tests for Esc shortcut routing in LiberGalleryWindow with embedded DrawingView widgets."""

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

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from examples.liber_gallery.gallery_window import LiberGalleryWindow
from tests._drawing_helpers import ensure_qapp

HAS_VISPY = importlib.util.find_spec("vispy") is not None


def _flush(ms: int = 20) -> None:
    QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app = QApplication.instance()
    if app is not None:
        app.processEvents()


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestGalleryDrawingEscape(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = ensure_qapp()

    def _make_window(self) -> LiberGalleryWindow:
        win = LiberGalleryWindow(initialEntryId="number-box", cacheMode="none")
        win.resize(1440, 900)
        win.show()
        win.activateWindow()
        _flush(30)
        return win

    def _close_window(self, win: LiberGalleryWindow) -> None:
        win.cleanup() if hasattr(win, "cleanup") else None
        win.close()
        win.deleteLater()
        _flush(20)

    def test_drawing_view_esc_three_layers_then_gallery_search(self) -> None:
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        win = self._make_window()
        try:
            win.setSearchText("drawing")
            _flush()
            self.assertTrue(win.selectItem("vispy-2d-3d-drawing/drawing-view"))
            _flush(50)
            preview = win.currentPreview()
            self.assertIsNotNone(preview)
            dv = preview.dv
            dw = dv.drawingWidget
            nw = dw.canvas.native_widget
            im = dw.canvas.interaction_manager

            rid = dw.addRectangle((0.0, 0.0), (5.0, 5.0))
            dw.selectPrimitive(rid)
            # Click DrawingView toolbar button 3 (polyline/line tool) like a real user
            dv.toolPanel.toolButtons[3].click()
            _flush()
            self.assertTrue(dv.toolPanel.toolButtons[3].isChecked())
            self.assertEqual(dw.getInteractionMode(), InteractionMode.DRAW_LINE)
            self.assertEqual(dv.configPanel.stack.currentIndex(), 3)
            nw.setFocus()
            _flush()
            im.handleMousePress(120, 120, "left")
            im.handleMousePress(200, 120, "left")
            self.assertEqual(len(im._points), 2)

            # 1st Esc: cancel active polyline draft only; tool stays line
            QTest.keyClick(nw, Qt.Key_Escape)
            _flush()
            self.assertEqual(len(im._points), 0)
            self.assertEqual(dw.getInteractionMode(), InteractionMode.DRAW_LINE)
            self.assertTrue(dv.toolPanel.toolButtons[3].isChecked())
            self.assertEqual(dv.configPanel.stack.currentIndex(), 3)
            self.assertEqual(dw.getSelectedPrimitives(), [rid])
            self.assertEqual(win.searchEdit.text(), "drawing")

            # 2nd Esc: exit drawing tool back to select (MOVE) and sync toolbar + configPanel
            QTest.keyClick(nw, Qt.Key_Escape)
            _flush()
            self.assertEqual(dw.getInteractionMode(), InteractionMode.MOVE)
            self.assertEqual(dw.getSelectedPrimitives(), [rid])
            self.assertTrue(dv.toolPanel.toolButtons[1].isChecked())
            self.assertFalse(dv.toolPanel.toolButtons[3].isChecked())
            self.assertEqual(dv.configPanel.stack.currentIndex(), 1)
            self.assertEqual(win.searchEdit.text(), "drawing")

            # 3rd Esc: clear selection
            QTest.keyClick(nw, Qt.Key_Escape)
            _flush()
            self.assertEqual(dw.getSelectedPrimitives(), [])
            self.assertEqual(win.searchEdit.text(), "drawing")

            # 4th Esc: unhandled by canvas -> Gallery clears search text
            QTest.keyClick(nw, Qt.Key_Escape)
            _flush()
            self.assertEqual(win.searchEdit.text(), "")
            self.assertEqual(win._search_text, "")
        finally:
            self._close_window(win)

    def test_workbench_esc_three_layers_then_gallery_search(self) -> None:
        win = self._make_window()
        try:
            win.setSearchText("workbench")
            _flush()
            self.assertTrue(win.selectItem("vispy-2d-3d-drawing/drawing-view-workbench"))
            _flush(50)
            preview = win.currentPreview()
            self.assertIsNotNone(preview)
            wb = preview.wb
            nw = wb.drawingWidget.canvas.native_widget
            im = wb.drawingWidget.canvas.interaction_manager

            # Default demo scene selects zone_a
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_a"])
            wb.set_tool("line")
            nw.setFocus()
            _flush()
            im.handleMousePress(150, 150, "left")
            self.assertEqual(len(im._points), 1)

            # 1st Esc: cancel polyline draft
            QTest.keyClick(nw, Qt.Key_Escape)
            _flush()
            self.assertEqual(len(im._points), 0)
            self.assertEqual(wb.current_tool(), "line")
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_a"])
            self.assertEqual(win.searchEdit.text(), "workbench")

            # 2nd Esc: exit line tool to select
            QTest.keyClick(nw, Qt.Key_Escape)
            _flush()
            self.assertEqual(wb.current_tool(), "select")
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_a"])
            self.assertEqual(win.searchEdit.text(), "workbench")

            # 3rd Esc: clear selection
            QTest.keyClick(nw, Qt.Key_Escape)
            _flush()
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), [])
            self.assertEqual(win.searchEdit.text(), "workbench")

            # 4th Esc: Gallery search clears
            QTest.keyClick(nw, Qt.Key_Escape)
            _flush()
            self.assertEqual(win.searchEdit.text(), "")
            self.assertEqual(win._search_text, "")
        finally:
            self._close_window(win)

    def test_esc_respects_text_inputs_and_popover(self) -> None:
        win = self._make_window()
        try:
            win.setSearchText("workbench")
            _flush()
            self.assertTrue(win.selectItem("vispy-2d-3d-drawing/drawing-view-workbench"))
            _flush(50)
            wb = win.currentPreview().wb
            wb.set_tool("rect")
            _flush()
            # Focus inside workbench line edit: Esc must NOT clear Gallery search or exit tool
            wb.engEdit1.setFocus()
            _flush()
            QTest.keyClick(wb.engEdit1, Qt.Key_Escape)
            _flush()
            self.assertEqual(win.searchEdit.text(), "workbench")
            self.assertEqual(wb.current_tool(), "rect")

            # Single-letter tool shortcut inside engEdit1 must NOT switch tool
            QTest.keyClick(wb.engEdit1, Qt.Key_V)
            _flush()
            self.assertEqual(wb.current_tool(), "rect")

            # Open color popover, focus hexEdit: Esc closes popover without clearing Gallery search
            wb.set_tool("select")
            wb._open_color_popover("fillColor")
            _flush()
            self.assertTrue(wb.color_popover.is_open)
            wb.color_popover.hexEdit.setFocus()
            _flush()
            QTest.keyClick(wb.color_popover.hexEdit, Qt.Key_Escape)
            _flush()
            self.assertFalse(wb.color_popover.is_open)
            self.assertEqual(win.searchEdit.text(), "workbench")

            # Esc on Gallery searchEdit still clears search immediately
            win.searchEdit.setFocus()
            _flush()
            QTest.keyClick(win.searchEdit, Qt.Key_Escape)
            _flush()
            self.assertEqual(win.searchEdit.text(), "")
            self.assertEqual(win._search_text, "")
        finally:
            self._close_window(win)


if __name__ == "__main__":
    unittest.main()
