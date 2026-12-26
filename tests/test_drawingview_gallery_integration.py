# coding: utf-8
"""End-to-end checks across the Gallery host, workbench, editor and document."""

import importlib.util
import os
import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


@unittest.skipUnless(
    importlib.util.find_spec("vispy") and os.environ.get("QT_QPA_PLATFORM") not in ("offscreen", "minimal"),
    "Requires native Qt and Vispy",
)
class TestDrawingGalleryIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from examples.liber_gallery.gallery_window import LiberGalleryWindow

        self.win = LiberGalleryWindow(
            initialEntryId="vispy-2d-3d-drawing/drawing-view-workbench", cacheMode="none"
        )
        self.addCleanup(self.close_window)
        self.win.resize(1280, 800)
        self.win.show()
        QTest.qWait(250)
        self.wb = self.win.currentPreview().wb
        self.editor = self.wb.drawingWidget
        self.canvas = self.editor.canvas
        self.native = self.canvas.native_widget

    def close_window(self):
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()

    def screen_point(self, x, y):
        px, py = self.canvas.coordinate_system.worldToScreen(x, y)
        point = QPoint(round(px), round(py))
        self.assertTrue(self.native.rect().contains(point), (point, self.native.rect()))
        return point

    def draw_rect(self):
        start = self.screen_point(8.5, 7.0)
        end = self.screen_point(10.0, 5.5)
        QTest.mousePress(self.native, Qt.LeftButton, Qt.NoModifier, start)
        QTest.mouseMove(self.native, end)
        QTest.mouseRelease(self.native, Qt.LeftButton, Qt.NoModifier, end)
        self.app.processEvents()

    def test_fit_and_draw_on_managed_layer(self):
        # A real embedded canvas is substantially smaller than the standalone editor.
        for tool in ("select", "rect"):
            self.wb.set_tool(tool)
            QTest.qWait(100)
            lower_right = self.screen_point(22, 0)
            self.assertLess(self.native.mapTo(self.wb.canvasStage, lower_right).y(), self.wb.zoomBar.y())
            self.screen_point(22, 15.05)
            origin = self.screen_point(10, 7)
            diagonal = self.screen_point(12, 9)
            self.assertAlmostEqual(diagonal.x() - origin.x(), origin.y() - diagonal.y(), delta=2)

        doc = self.wb.document
        before = set(doc.entities)
        self.draw_rect()
        added = set(doc.entities) - before
        self.assertEqual(len(added), 1)
        rid = added.pop()
        self.assertEqual(doc.entities[rid].layer_id, "zones")
        self.assertEqual(self.editor.getSelectedPrimitives(), [rid])

        exported = self.wb.export_svg_string()
        self.wb.toggle_layer_visible("zones")
        self.assertNotIn(rid, self.editor.getSelectedPrimitives())
        self.assertNotEqual(self.wb.export_svg_string(), exported)
        self.wb.toggle_layer_visible("zones")
        self.wb.toggle_layer_locked("zones")
        self.wb.set_tool("rect")
        QTest.qWait(100)
        self.draw_rect()
        self.assertEqual(set(doc.entities), before | {rid})

    def test_locked_layers_do_not_report_successful_precision_input(self):
        self.wb.set_tool("rect")
        self.wb.toggle_layer_locked("zones")
        before = set(self.wb.document.entities)
        self.wb.engApplyBtn.click()
        self.assertEqual(set(self.wb.document.entities), before)
        self.assertIn("锁定", self.wb.noticeLabel.text())

        # Use a fresh endpoint so the duplicate path check does not reject the request first.
        self.canvas.addStation(7.25, 8.9, name="CX", station_id="st_cx", layer_id="stations")
        before = set(self.wb.document.entities)
        self.wb.set_tool("path")
        self.wb.toggle_layer_locked("paths")
        QTest.qWait(100)
        QTest.mouseClick(self.native, Qt.LeftButton, Qt.NoModifier, self.screen_point(4.75, 8.9))
        self.wb.engUnitCombo.setCurrentText("mm")
        self.wb.engEdit1.setText("2500")
        self.wb.engEdit2.setText("0")
        self.wb.engApplyBtn.click()
        self.assertEqual(set(self.wb.document.entities), before)
        self.assertIn("锁定", self.wb.noticeLabel.text())

    def test_reload_updates_the_displayed_document_and_export(self):
        snapshot = self.editor.saveDocumentSnapshot()
        old_svg = self.wb.export_svg_string()
        self.wb.set_tool("point")
        QTest.mouseClick(self.native, Qt.LeftButton, Qt.NoModifier, self.screen_point(9, 6))
        self.app.processEvents()
        self.assertNotEqual(self.wb.export_svg_string(), old_svg)
        self.assertTrue(self.editor.loadDocumentSnapshot(snapshot))
        self.assertIs(self.wb.document, self.canvas.document)
        self.assertEqual(self.wb.export_svg_string(), old_svg)
        self.assertFalse(self.editor.canUndo())
        self.assertTrue(self.editor.selectPrimitive("zone_a"))
        self.assertEqual(self.wb.identityTitle.text(), "备货区 A")
