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

    def test_gallery_zone_button_visible_and_clickable_without_scroll(self):
        from examples.liber_gallery.gallery_window import LiberGalleryWindow
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        for entry_id in (
            "vispy-2d-3d-drawing/drawing-view-workbench",
            "vispy-2d-3d-drawing/drawing-view-workbench-blank",
        ):
            win = LiberGalleryWindow(initialEntryId=entry_id, cacheMode="none")
            try:
                for w, h in ((1280, 800), (1440, 900), (1600, 1000), (1920, 1080)):
                    win.resize(w, h)
                    win.show()
                    QTest.qWait(120)
                    wb = win.currentPreview().wb
                    vp = wb.toolRailScroll.viewport()
                    sb = wb.toolRailScroll.verticalScrollBar()
                    self.assertEqual(sb.value(), 0)
                    for tid in ("zone", "station", "path"):
                        btn = wb.toolButtons[tid]
                        top_y = btn.mapTo(vp, QPoint(0, 0)).y()
                        bot_y = btn.mapTo(vp, QPoint(0, btn.height())).y()
                        self.assertGreaterEqual(top_y, 0, f"{entry_id} {w}x{h} {tid} top={top_y}")
                        self.assertLessEqual(bot_y, vp.height(), f"{entry_id} {w}x{h} {tid} bot={bot_y} > vp={vp.height()}")
                    if sb.maximum() > 0:
                        self.assertTrue(wb.toolRailMoreBtn.isVisible())

                # Real mouse click on left 'zone' button on blank entry (1280x800)
                if entry_id.endswith("-blank"):
                    win.resize(1280, 800)
                    QTest.qWait(120)
                    wb = win.currentPreview().wb
                    zbtn = wb.toolButtons["zone"]
                    self.assertEqual(wb.current_tool(), "select")
                    QTest.mouseClick(zbtn, Qt.LeftButton, Qt.NoModifier, zbtn.rect().center())
                    self.app.processEvents()
                    self.assertEqual(wb.current_tool(), "zone")
                    self.assertTrue(wb.zoneOptionBar.isVisible())
                    cv = wb.drawingWidget.canvas
                    nw = cv.native_widget
                    p0 = QPoint(*[round(v) for v in cv.coordinate_system.worldToScreen(3.0, 3.0)])
                    p1 = QPoint(*[round(v) for v in cv.coordinate_system.worldToScreen(8.0, 7.0)])
                    QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
                    QTest.mouseMove(nw, p1)
                    QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
                    self.app.processEvents()
                    self.assertEqual(len(cv.document.entities), 1)
                    ent = next(iter(cv.document.entities.values()))
                    self.assertEqual(ent.layer_id, "zones")
                    self.assertEqual(ent.data.name, "功能区 1")
            finally:
                win.close()
                win.deleteLater()
                self.app.processEvents()

        # Standalone 1280x760 also shows zone/station/path without scroll
        swb = DrawingViewWorkbench(blank=True)
        try:
            swb.resize(1280, 760)
            swb.show()
            QTest.qWait(100)
            vp = swb.toolRailScroll.viewport()
            for tid in ("zone", "station", "path"):
                btn = swb.toolButtons[tid]
                top_y = btn.mapTo(vp, QPoint(0, 0)).y()
                bot_y = btn.mapTo(vp, QPoint(0, btn.height())).y()
                self.assertGreaterEqual(top_y, 0)
                self.assertLessEqual(bot_y, vp.height())
        finally:
            swb.shutdown()
            swb.close()
            swb.deleteLater()
            self.app.processEvents()

    def test_gallery_wheel_sync_no_coord_overlap_and_blank_auto_station_path(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QWheelEvent
        from examples.liber_gallery.gallery_window import LiberGalleryWindow

        # 1. Demo workbench in Gallery: real QWheelEvent immediately syncs overlay & zoomLabelBtn, coordLabel stays hidden
        paints = []
        orig_paint = self.wb.overlay.paintEvent

        def _count_paint(ev):
            paints.append(self.wb.zoomLabelBtn.text())
            return orig_paint(ev)

        self.wb.overlay.paintEvent = _count_paint
        paints.clear()
        z0 = self.wb.zoomLabelBtn.text()
        pt = self.screen_point(10.0, 7.0)
        pos = QPointF(pt)
        gpos = self.native.mapToGlobal(pos)
        for _ in range(4):
            ev = QWheelEvent(pos, gpos, QPoint(0, 0), QPoint(0, 120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
            QApplication.sendEvent(self.native, ev)
        QTest.qWait(60)
        self.assertGreaterEqual(len(paints), 1)
        self.assertNotEqual(self.wb.zoomLabelBtn.text(), z0)
        self.assertFalse(self.editor.coordLabel.isVisible())

        # 2. Blank Gallery workbench: click two empty points in path tool -> 2 stations + 1 path, change direction
        win = LiberGalleryWindow(initialEntryId="vispy-2d-3d-drawing/drawing-view-workbench-blank", cacheMode="none")
        try:
            win.resize(1280, 800)
            win.show()
            QTest.qWait(200)
            wb = win.currentPreview().wb
            cv = wb.drawingWidget.canvas
            nw = cv.native_widget
            cs = cv.coordinate_system
            wb.set_tool("path")
            p1 = QPoint(*[round(v) for v in cs.worldToScreen(5.0, 6.0)])
            p2 = QPoint(*[round(v) for v in cs.worldToScreen(11.0, 6.0)])
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, p1)
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, p2)
            QTest.qWait(60)
            sts = [e for e in cv.document.entities.values() if e.kind == "station"]
            paths = [e for e in cv.document.entities.values() if e.kind == "path"]
            self.assertEqual(len(sts), 2)
            self.assertEqual(len(paths), 1)
            self.assertEqual(len(cv.document.relations), 1)
            self.assertTrue(wb.pathDirRow.isVisible())
            wb.pathDirCombo.setCurrentIndex(wb.pathDirCombo.findData("bidirectional"))
            QTest.qWait(30)
            self.assertEqual(wb.drawingWidget.getPathDirection(paths[0].id), "bidirectional")
            self.assertTrue(wb.undo())
            self.assertEqual(wb.drawingWidget.getPathDirection(paths[0].id), "forward")
            self.assertTrue(wb.undo())
            self.assertEqual(len(cv.document.entities), 0)
        finally:
            win.close()
            win.deleteLater()
            self.app.processEvents()
