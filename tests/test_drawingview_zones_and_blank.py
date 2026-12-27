# coding:utf-8
"""End-to-end tests for DrawingViewWorkbench functional zone tool, blank canvas,
rename, basemap isolation, Gallery blank entry, and performance regressions.
"""
from __future__ import annotations

import importlib.util
import time
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.vispy.drawing.data_models import (
    PolygonData,
    RectangleData,
    StyleData,
)
from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench
from tests._drawing_helpers import ensure_qapp

HAS_VISPY = importlib.util.find_spec("vispy") is not None


def _w2s_qpoint(cs, wx: float, wy: float) -> QPoint:
    sx, sy = cs.worldToScreen(wx, wy)
    return QPoint(int(round(sx)), int(round(sy)))


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestDrawingViewZonesAndBlank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    def _make_wb(self, *, blank: bool = False) -> DrawingViewWorkbench:
        wb = DrawingViewWorkbench(blank=blank)
        wb.resize(1280, 800)
        wb.show()
        QTest.qWait(60)
        return wb

    def _close_wb(self, wb: DrawingViewWorkbench) -> None:
        wb.shutdown()
        wb.close()
        wb.deleteLater()
        QApplication.processEvents()

    def test_default_workbench_preserves_demo_compatibility(self):
        wb = self._make_wb()
        try:
            self.assertFalse(wb.is_blank_scene())
            self.assertIn("zone_a", wb.document.entities)
            self.assertEqual(len(wb.document.entities), 21)
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_a"])
            self.assertEqual(wb.docTitleLabel.text(), "一号仓库布局")
            # New zone button is present and visible in the left rail
            self.assertIn("zone", wb.toolButtons)
            self.assertIn("功能区域", wb.toolButtons["zone"].toolTip())
            self.assertIn("Z", wb.toolButtons["zone"].toolTip())
        finally:
            self._close_wb(wb)

    def test_zone_tool_rect_polygon_presets_rename_and_undo(self):
        wb = self._make_wb(blank=True)
        try:
            cv = wb.drawingWidget.canvas
            nw = cv.native_widget
            cs = cv.coordinate_system
            nw.setFocus()

            # Activate via shortcut Z
            QTest.keyClick(wb, Qt.Key_Z)
            QApplication.processEvents()
            self.assertEqual(wb.current_tool(), "zone")
            self.assertTrue(wb.zoneOptionBar.isVisible())

            # 1. Draw rectangular zone (default preset: zone -> 功能区 1)
            p0 = _w2s_qpoint(cs, 2.0, 2.0)
            p1 = _w2s_qpoint(cs, 7.0, 6.0)
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            QTest.mouseMove(nw, p1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            QApplication.processEvents()

            self.assertEqual(cv.document.history_counts()[0], 1)
            sel = wb.drawingWidget.getSelectedPrimitives()
            self.assertEqual(len(sel), 1)
            z1_id = sel[0]
            z1 = cv.document.entities[z1_id]
            self.assertEqual(z1.layer_id, "zones")
            self.assertIsInstance(z1.data, RectangleData)
            self.assertEqual(z1.data.name, "功能区 1")
            self.assertEqual(z1.data.userData.get("role"), "zone")
            self.assertEqual(wb.identityBadge.text(), "功能区")

            # 2. Polygon zone with preset 'slot' (库位 1)
            wb.set_zone_shape("polygon")
            wb.set_zone_preset("slot")
            self.assertTrue(wb.zonePolyBtn.isChecked())
            self.assertEqual(wb.current_tool(), "zone")
            for wx, wy in ((10.0, 2.0), (14.0, 2.0), (12.0, 6.0)):
                pt = _w2s_qpoint(cs, wx, wy)
                QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, pt)
            QTest.keyClick(nw, Qt.Key_Return)
            QApplication.processEvents()

            self.assertEqual(cv.document.history_counts()[0], 2)
            z2_id = wb.drawingWidget.getSelectedPrimitives()[0]
            self.assertNotEqual(z2_id, z1_id)
            z2 = cv.document.entities[z2_id]
            self.assertEqual(z2.layer_id, "zones")
            self.assertIsInstance(z2.data, PolygonData)
            self.assertEqual(z2.data.name, "库位 1")
            self.assertEqual(z2.data.userData.get("zoneType"), "slot")
            self.assertEqual(wb.identityBadge.text(), "库位")

            # 3. Exact input bar rect zone with preset 'staging' (备货区 1)
            wb.set_zone_shape("rect")
            wb.set_zone_preset("staging")
            wb._last_cursor_world = (15.0, 8.0)
            wb.engUnitCombo.setCurrentText("m")
            wb.engEdit1.setText("3")
            wb.engEdit2.setText("2")
            wb.engApplyBtn.click()
            QApplication.processEvents()

            self.assertEqual(cv.document.history_counts()[0], 3)
            z3_id = wb.drawingWidget.getSelectedPrimitives()[0]
            z3 = cv.document.entities[z3_id]
            self.assertEqual(z3.data.name, "备货区 1")
            self.assertEqual(z3.layer_id, "zones")
            self.assertEqual(z3.data.userData.get("zoneType"), "staging")

            # 4. Rename via properties nameEdit (1 undo step, no-op skip, key isolation)
            wb.nameEdit.setFocus()
            wb.nameEdit.setText("拣货区 A")
            QTest.keyClick(wb.nameEdit, Qt.Key_Z)  # typing Z in nameEdit must NOT change tool!
            wb.nameEdit.setText("拣货区 A")
            wb.nameEdit.editingFinished.emit()
            QApplication.processEvents()
            self.assertEqual(cv.document.entities[z3_id].data.name, "拣货区 A")
            self.assertEqual(wb.identityTitle.text(), "拣货区 A")
            self.assertEqual(cv.document.history_counts()[0], 4)

            # No-op rename pushes zero history
            wb.nameEdit.editingFinished.emit()
            self.assertEqual(cv.document.history_counts()[0], 4)

            # Color + opacity edit in 1 undo step & SVG contains zone labels
            wb._open_color_popover("fillColor")
            wb.color_popover.alphaSlider.setValue(42)
            wb.color_popover.accept()
            self.assertEqual(cv.document.history_counts()[0], 5)
            self.assertAlmostEqual(wb.drawingWidget.getPrimitiveSnapshot(z3_id).style.fillColor[3], 0.42, places=2)

            svg = wb.export_svg_string()
            ET.fromstring(svg)
            self.assertIn("功能区 1", svg)
            self.assertIn("库位 1", svg)
            self.assertIn("拣货区 A", svg)

            # Undo rename + style + exact zone creation
            self.assertTrue(wb.undo())
            self.assertTrue(wb.undo())
            self.assertEqual(cv.document.entities[z3_id].data.name, "备货区 1")
            self.assertTrue(wb.undo())
            self.assertNotIn(z3_id, cv.document.entities)
            self.assertTrue(wb.redo())
            self.assertIn(z3_id, cv.document.entities)

            # Esc from idle zone tool resets cleanly back to select
            wb.set_tool("zone")
            QTest.keyClick(nw, Qt.Key_Escape)
            QApplication.processEvents()
            self.assertEqual(wb.current_tool(), "select")
            self.assertFalse(wb.zoneOptionBar.isVisible())
        finally:
            self._close_wb(wb)

    def test_zone_guards_when_layer_locked_or_hidden(self):
        wb = self._make_wb(blank=True)
        try:
            cv = wb.drawingWidget.canvas
            nw = cv.native_widget
            cs = cv.coordinate_system

            wb.toggle_layer_locked("zones")
            wb.set_tool("zone")
            self.assertIn("锁定", wb.noticeLabel.text())

            p0 = _w2s_qpoint(cs, 2.0, 2.0)
            p1 = _w2s_qpoint(cs, 6.0, 5.0)
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            QTest.mouseMove(nw, p1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            QApplication.processEvents()
            self.assertEqual(len(cv.document.entities), 0)
            self.assertEqual(cv.document.history_counts()[0], 0)

            wb.engApplyBtn.click()
            self.assertEqual(len(cv.document.entities), 0)

            # Hidden guard
            wb.toggle_layer_locked("zones")
            wb.toggle_layer_visible("zones")
            wb.set_tool("zone")
            self.assertIn("隐藏", wb.noticeLabel.text())
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            QTest.mouseMove(nw, p1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            QApplication.processEvents()
            self.assertEqual(len(cv.document.entities), 0)
        finally:
            self._close_wb(wb)

    def test_zone_counter_not_consumed_on_locked_or_hidden_failure(self):
        wb = self._make_wb(blank=True)
        try:
            cv = wb.drawingWidget.canvas
            nw = cv.native_widget
            cs = cv.coordinate_system
            p0 = _w2s_qpoint(cs, 2.0, 2.0)
            p1 = _w2s_qpoint(cs, 7.0, 6.0)

            # Locked layer: drag rect, exact rect, and polygon zone failures must NOT consume counters
            wb.toggle_layer_locked("zones")
            wb.set_tool("zone")
            wb.set_zone_preset("zone")
            wb.set_zone_shape("rect")
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            QTest.mouseMove(nw, p1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            wb.engApplyBtn.click()
            wb.set_zone_shape("polygon")
            for wx, wy in ((2.0, 2.0), (6.0, 2.0), (4.0, 6.0)):
                QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, wx, wy))
            QTest.keyClick(nw, Qt.Key_Return)
            QApplication.processEvents()
            self.assertEqual(len(cv.document.entities), 0)
            self.assertEqual(wb._zone_counters, {})

            # Hidden layer: same check for preset 'slot'
            wb.toggle_layer_locked("zones")
            wb.toggle_layer_visible("zones")
            wb.set_zone_preset("slot")
            wb.set_zone_shape("rect")
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            QTest.mouseMove(nw, p1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            wb.engApplyBtn.click()
            QApplication.processEvents()
            self.assertEqual(len(cv.document.entities), 0)
            self.assertEqual(wb._zone_counters, {})

            # Restore visibility -> first real rect zone MUST be '功能区 1', first slot polygon MUST be '库位 1'
            wb.toggle_layer_visible("zones")
            wb.set_tool("zone")
            wb.set_zone_preset("zone")
            wb.set_zone_shape("rect")
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            QTest.mouseMove(nw, p1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            QApplication.processEvents()
            self.assertEqual(len(cv.document.entities), 1)
            z1 = next(iter(cv.document.entities.values()))
            self.assertEqual(z1.data.name, "功能区 1")
            self.assertEqual(wb._zone_counters, {"zone": 1})

            wb.set_zone_preset("slot")
            wb.set_zone_shape("polygon")
            for wx, wy in ((10.0, 2.0), (14.0, 2.0), (12.0, 6.0)):
                QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, wx, wy))
            QTest.keyClick(nw, Qt.Key_Return)
            QApplication.processEvents()
            self.assertEqual(len(cv.document.entities), 2)
            z2 = cv.document.entities[wb.drawingWidget.getSelectedPrimitives()[0]]
            self.assertEqual(z2.data.name, "库位 1")
            self.assertEqual(wb._zone_counters, {"zone": 1, "slot": 1})
        finally:
            self._close_wb(wb)

    def test_blank_canvas_end_to_end_and_scene_switching(self):
        wb = self._make_wb(blank=True)
        try:
            cv = wb.drawingWidget.canvas
            nw = cv.native_widget
            cs = cv.coordinate_system

            # Clean blank state assertions
            self.assertTrue(wb.is_blank_scene())
            self.assertEqual(len(cv.document.entities), 0)
            self.assertEqual(len(cv.document.relations), 0)
            self.assertIsNone(cv.getBasemapCalibration())
            self.assertFalse(wb.drawingWidget.canUndo())
            self.assertFalse(wb.drawingWidget.canRedo())
            self.assertEqual(wb.objectList.count(), 0)
            self.assertEqual(set(cv.document.layers.keys()), {"stations", "paths", "zones", "basemap"})
            self.assertTrue(cv.layer_manager.getLayer("zones").visible)
            self.assertFalse(cv.layer_manager.getLayer("zones").locked)
            self.assertTrue(cv.layer_manager.getLayer("basemap").locked)
            self.assertEqual(cv.default_drawing_layer_id, "zones")
            self.assertTrue(wb.loadBasemapBtn.isVisible())

            # Blank SVG must contain ZERO demo warehouse residue
            blank_svg = wb.export_svg_string()
            ET.fromstring(blank_svg)
            for residue in ("备货区 A", "复核区", "充电区", "A01", 'marker-end="url(#arrow)"', 'width="880"'):
                self.assertNotIn(residue, blank_svg)

            # Theme switch works safely on blank canvas
            setTheme(Theme.DARK)
            QApplication.processEvents()
            setTheme(Theme.LIGHT)
            QApplication.processEvents()

            # Build a mini layout from scratch: 1 zone + 2 stations + 1 path
            wb.set_tool("zone")
            wb.set_zone_preset("charge")
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 3.0, 3.0))
            QTest.mouseMove(nw, _w2s_qpoint(cs, 8.0, 7.0))
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 8.0, 7.0))
            QApplication.processEvents()

            wb.set_tool("station")
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 4.0, 10.0))
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 10.0, 10.0))
            QApplication.processEvents()

            stations = [e.id for e in cv.document.entities.values() if e.kind == "station"]
            self.assertEqual(len(stations), 2)

            wb.set_tool("path")
            s0 = cv.document.entities[stations[0]].data
            s1 = cv.document.entities[stations[1]].data
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, s0.x, s0.y))
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, s1.x, s1.y))
            QApplication.processEvents()

            self.assertEqual(len([e for e in cv.document.entities.values() if e.kind == "path"]), 1)
            self.assertEqual(len(cv.document.relations), 1)
            self.assertEqual(wb.objectList.count(), 4)

            # Optional load_demo_basemap_only preserves user objects!
            self.assertTrue(wb.load_demo_basemap_only())
            self.assertIn("bm_walls", cv.document.entities)
            self.assertFalse(wb.loadBasemapBtn.isVisible())
            self.assertEqual(wb.objectList.count(), 4)

            # Switch blank -> demo -> blank repeatedly
            for _ in range(3):
                wb.reset_demo_scene()
                self.assertFalse(wb.is_blank_scene())
                self.assertEqual(len(cv.document.entities), 21)
                self.assertIn("zone_a", cv.document.entities)
                self.assertFalse(wb.drawingWidget.canUndo())
                wb.blankBtn.click()
                QApplication.processEvents()
                self.assertTrue(wb.is_blank_scene())
                self.assertEqual(len(cv.document.entities), 0)
                self.assertEqual(len(cv.document.relations), 0)
                self.assertIsNone(cv.getBasemapCalibration())
                self.assertFalse(wb.drawingWidget.canUndo())
        finally:
            self._close_wb(wb)

    def test_gallery_blank_entry_factory(self):
        from examples.liber_gallery._custom_vispy_targets import VISPY_TARGET_FACTORIES
        from examples.liber_gallery import custom_items

        specs = {s["targetKey"]: s for s in custom_items.SPECS["vispy-2d-3d-drawing"]}
        self.assertIn("drawing-view-workbench-blank", specs)
        key = ("vispy-2d-3d-drawing", "drawing-view-workbench-blank")
        self.assertIn(key, VISPY_TARGET_FACTORIES)

        page = VISPY_TARGET_FACTORIES[key](None)
        try:
            self.assertTrue(hasattr(page, "wb"))
            self.assertTrue(page.wb.is_blank_scene())
            self.assertEqual(len(page.wb.document.entities), 0)
            page.cleanup()
            page.cleanup()  # idempotent
        finally:
            page.deleteLater()

    def test_perf_regressions_delete_visibility_style(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            cv = w.canvas
            st = StyleData(fillColor=(0.2, 0.5, 0.9, 0.4), borderColor=(0.1, 0.4, 0.8, 1.0))
            ids = []
            with cv.batch_build():
                for i in range(200):
                    x, y = float((i % 20) * 3), float((i // 20) * 3)
                    ids.append(cv.addPrimitive(RectangleData(pos=(x, y), size=(2.0, 1.5), style=st.copy()), record_history=False))

            # Individual hidden entity must STAY hidden across layer hide/show!
            hidden_eid = ids[0]
            cv.batch_renderer.set_entity_visible(hidden_eid, False)
            lid = cv.layer_manager.getAllLayers()[0].id

            t0 = time.perf_counter()
            w.setLayerVisible(lid, False)
            hide_ms = (time.perf_counter() - t0) * 1000.0
            t0 = time.perf_counter()
            w.setLayerVisible(lid, True)
            show_ms = (time.perf_counter() - t0) * 1000.0
            self.assertLess(hide_ms, 200.0, f"layer hide too slow: {hide_ms:.2f} ms")
            self.assertLess(show_ms, 200.0, f"layer show too slow: {show_ms:.2f} ms")
            self.assertFalse(cv.batch_renderer._entries[hidden_eid].visible)

            # Batch style update 50 of 200
            cv.selection_manager.setSelection(ids[:50])
            t0 = time.perf_counter()
            w.applyCommonStyleChanges({"fillColor": (0.9, 0.2, 0.3, 0.7)})
            style_ms = (time.perf_counter() - t0) * 1000.0
            self.assertLess(style_ms, 250.0, f"batch style update too slow: {style_ms:.2f} ms")
            self.assertAlmostEqual(w.getPrimitiveSnapshot(ids[0]).style.fillColor[0], 0.9, places=4)

            # Batch delete 200
            t0 = time.perf_counter()
            removed = cv.removePrimitives(ids, record_history=False)
            del_ms = (time.perf_counter() - t0) * 1000.0
            self.assertEqual(removed, 200)
            self.assertLess(del_ms, 250.0, f"batch delete too slow: {del_ms:.2f} ms")
        finally:
            w.shutdown()
            w.deleteLater()


if __name__ == "__main__":
    unittest.main()
