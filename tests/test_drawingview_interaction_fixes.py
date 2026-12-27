# coding:utf-8
"""Regression tests for DrawingView interaction fixes:
1. Camera change / wheel zoom immediately refreshes overlay, zoomLabelBtn & X/Y without clicking.
2. Bottom-right overlap: coordLabel disabled in workbench, preserved in standalone widget; toast avoids zoomBar.
3. Auto-station path drawing: blank canvas click-click, Esc cancel, mixed snap, polar auto-end,
   atomic undo/redo, layer guards, linked move, rename & delete protection.
4. Path direction: forward / reverse / bidirectional validation, undirected duplicate check,
   single-step undoable API, workbench UI, overlay arrow geometry, and SVG markers.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.vispy.drawing import (
    DrawingDocument,
    MapConstraintProvider,
    PATH_DIRECTION_BIDIRECTIONAL,
    PATH_DIRECTION_FORWARD,
    PATH_DIRECTION_REVERSE,
    get_path_direction,
    set_path_direction,
    validate_path_direction,
)
from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
from qfluentwidgets.components.vispy.drawing.map_extension import add_path, add_station, move_station_with_linked_paths
from qfluentwidgets.components.vispy.drawing.workbench import (
    DrawingViewWorkbench,
    _compute_path_arrow_segments,
)
from tests._drawing_helpers import ensure_qapp

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HAS_VISPY = importlib.util.find_spec("vispy") is not None


def _w2s_qpoint(cs, wx: float, wy: float) -> QPoint:
    sx, sy = cs.worldToScreen(wx, wy)
    return QPoint(int(round(sx)), int(round(sy)))


def _send_wheel(widget, sx: float, sy: float, delta_y: int = 120) -> None:
    pos = QPointF(float(sx), float(sy))
    gpos = widget.mapToGlobal(pos)
    ev = QWheelEvent(
        pos,
        gpos,
        QPoint(0, 0),
        QPoint(0, int(delta_y)),
        Qt.NoButton,
        Qt.NoModifier,
        Qt.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(widget, ev)


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestDrawingViewInteractionFixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = ensure_qapp()

    def _make_wb(self, *, blank: bool = False, size=(1280, 800)) -> DrawingViewWorkbench:
        wb = DrawingViewWorkbench(blank=blank)
        wb.resize(*size)
        wb.show()
        QTest.qWait(50)
        return wb

    def _close_wb(self, wb: DrawingViewWorkbench) -> None:
        wb.shutdown()
        wb.close()
        wb.deleteLater()
        QApplication.processEvents()

    # ==================== Issue 1: Wheel zoom & camera sync ====================

    def test_wheel_zoom_refreshes_overlay_zoom_label_and_cache_without_click(self) -> None:
        wb = self._make_wb()
        try:
            cv = wb.drawingWidget.canvas
            nw = cv.native_widget
            cs = cv.coordinate_system
            wb.set_tool("select")
            QApplication.processEvents()

            paints = []
            orig_paint = wb.overlay.paintEvent

            def _counting_paint(ev):
                paints.append((wb.zoomLabelBtn.text(), cv.view.camera.rect.width, wb.overlay._dot_cache_key))
                return orig_paint(ev)

            wb.overlay.paintEvent = _counting_paint

            # Record initial cursor screen position and camera state
            sx, sy = cs.worldToScreen(10.0, 7.0)
            wb._on_canvas_mouse_moved((sx, sy), cs.screenToWorld(sx, sy))
            xy_before = wb.xyLabel.text()
            rect_w0 = float(cv.view.camera.rect.width)
            cache_key0 = wb.overlay._dot_cache_key
            zoom0 = wb.zoomLabelBtn.text()
            paints.clear()

            # Send 5 real QWheelEvents WITHOUT clicking canvas, moving mouse, or switching tool
            for _ in range(5):
                _send_wheel(nw, sx, sy, 120)
            QApplication.processEvents()

            rect_w1 = float(cv.view.camera.rect.width)
            expected_pct = int(round((float(wb._fit_rect_width) / max(1e-3, rect_w1)) * 100))
            self.assertLess(rect_w1, rect_w0 * 0.75)
            self.assertGreaterEqual(len(paints), 1, "Overlay must repaint immediately after wheel zoom")
            self.assertNotEqual(wb.zoomLabelBtn.text(), zoom0)
            self.assertEqual(wb.zoomLabelBtn.text(), f"{expected_pct}%")
            if cache_key0 is not None:
                self.assertNotEqual(wb.overlay._dot_cache_key, cache_key0)
            # Last paint happened with current rect (no stale transform)
            self.assertAlmostEqual(paints[-1][1], rect_w1, places=4)
            # Cursor world coordinate readout updated under zoom (or remains valid)
            self.assertTrue(wb.xyLabel.text().startswith("X "))
            _ = xy_before

            # Idle hover AFTER wheel zoom must NOT trigger full overlay repaint
            paints.clear()
            wb._on_canvas_mouse_moved((sx + 6, sy + 6), cs.screenToWorld(sx + 6, sy + 6))
            QApplication.processEvents()
            self.assertEqual(len(paints), 0, "Idle hover with unchanged camera must skip overlay repaint")

            # DEFAULT / pan tool wheel zoom also refreshes overlay & zoom label immediately
            wb.set_tool("pan")
            QApplication.processEvents()
            paints.clear()
            zoom1 = wb.zoomLabelBtn.text()
            _send_wheel(nw, sx, sy, 120)
            QApplication.processEvents()
            self.assertGreaterEqual(len(paints), 1)
            self.assertNotEqual(wb.zoomLabelBtn.text(), zoom1)

            # Space / middle-button temp pan refreshes overlay immediately
            paints.clear()
            rect_l0 = float(cv.view.camera.rect.left)
            cv._onPanDeltaRequested(40.0, 20.0)
            QApplication.processEvents()
            self.assertNotAlmostEqual(float(cv.view.camera.rect.left), rect_l0, places=3)
            self.assertGreaterEqual(len(paints), 1)

            # Dark theme switch invalidates dot grid cache key
            key_light = wb.overlay._dot_cache_key
            setTheme(Theme.DARK)
            QApplication.processEvents()
            if key_light is not None:
                self.assertNotEqual(wb.overlay._dot_cache_key, key_light)
        finally:
            setTheme(Theme.LIGHT)
            self._close_wb(wb)

    # ==================== Issue 2: Bottom-right overlap ====================

    def test_workbench_hides_coord_label_and_avoids_zoombar_overlap(self) -> None:
        for size in ((1280, 800), (1440, 900)):
            with self.subTest(size=size):
                wb = self._make_wb(size=size)
                try:
                    self.assertFalse(wb.drawingWidget.isCoordLabelVisible())
                    cv = wb.drawingWidget.canvas
                    # Simulate repeated canvas mouse moves
                    for dx, dy in ((100, 120), (350, 280), (600, 500)):
                        cv._onCanvasMouseMove(type("E", (), {"pos": (dx, dy)})())
                    QApplication.processEvents()
                    self.assertFalse(wb.drawingWidget.coordLabel.isVisible())
                    # Long toast notice must not intersect zoomBar
                    wb.show_toast("这是一条较长的操作提示信息用于验证右下角缩放条不会与其发生重叠冲突")
                    QApplication.processEvents()
                    self.assertTrue(wb.noticeLabel.isVisible())
                    self.assertFalse(
                        wb.noticeLabel.geometry().intersects(wb.zoomBar.geometry()),
                        f"notice {wb.noticeLabel.geometry()} overlaps zoomBar {wb.zoomBar.geometry()}",
                    )
                finally:
                    self._close_wb(wb)

    def test_standalone_widget_coord_label_default_and_toggle(self) -> None:
        w = InteractiveDrawingWidget(scale_factor=0.05)
        w.resize(640, 480)
        w.show()
        QApplication.processEvents()
        try:
            self.assertTrue(w.isCoordLabelVisible())
            w._onMouseMoved((120, 80), (6.0, -4.0))
            QApplication.processEvents()
            self.assertTrue(w.coordLabel.isVisible())
            self.assertIn("6.00", w.coordLabel.text())

            w.setCoordLabelVisible(False)
            self.assertFalse(w.isCoordLabelVisible())
            self.assertFalse(w.coordLabel.isVisible())
            w._onMouseMoved((200, 150), (10.0, -7.5))
            QApplication.processEvents()
            self.assertFalse(w.coordLabel.isVisible())
        finally:
            w.shutdown()
            w.close()
            w.deleteLater()
            QApplication.processEvents()

    # ==================== Issue 3: Auto-station path drawing ====================

    def test_auto_station_path_blank_esc_mixed_polar_guards_and_linked_ops(self) -> None:
        wb = self._make_wb(blank=True)
        try:
            cv = wb.drawingWidget.canvas
            nw = cv.native_widget
            cs = cv.coordinate_system
            nw.setFocus()

            # 1. Click empty space -> Esc cancels with zero residue
            wb.set_tool("path")
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 3.0, 4.0))
            QApplication.processEvents()
            self.assertTrue(cv.interaction_manager.isBusy())
            self.assertIsNone(cv.interaction_manager.path_start_station_id)
            self.assertEqual(len(cv.document.entities), 0)
            self.assertEqual(cv.document.history_counts()[0], 0)
            QTest.keyClick(nw, Qt.Key_Escape)
            QApplication.processEvents()
            self.assertFalse(cv.interaction_manager.isBusy())
            self.assertEqual(len(cv.document.entities), 0)
            self.assertEqual(len(cv.document.relations), 0)

            # 2. Blank canvas click-click creates 2 auto stations (S1, S2) + 1 path + 1 relation; ONE undo clears all
            wb.set_tool("path")
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 4.0, 5.0))
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 9.0, 5.0))
            QApplication.processEvents()
            stations = sorted([e for e in cv.document.entities.values() if e.kind == "station"], key=lambda e: e.data.name)
            paths = [e for e in cv.document.entities.values() if e.kind == "path"]
            self.assertEqual([s.data.name for s in stations], ["S1", "S2"])
            self.assertEqual(len(paths), 1)
            self.assertEqual(len(cv.document.relations), 1)
            self.assertEqual(cv.document.history_counts()[0], 1)
            rel = cv.document.relations[f"rel:{paths[0].id}"]
            self.assertAlmostEqual(rel.metadata["lengthM"], 5.0, places=1)
            self.assertEqual(stations[0].layer_id, "stations")
            self.assertEqual(paths[0].layer_id, "paths")

            self.assertTrue(wb.undo())
            self.assertEqual(len(cv.document.entities), 0)
            self.assertEqual(len(cv.document.relations), 0)
            self.assertTrue(wb.redo())
            self.assertEqual(len(cv.document.entities), 3)
            self.assertEqual(len(cv.document.relations), 1)

            # 3. Same-point double click rejected with zero residue
            before = set(cv.document.entities)
            p_same = _w2s_qpoint(cs, 15.0, 5.0)
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, p_same)
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, p_same)
            QApplication.processEvents()
            self.assertEqual(set(cv.document.entities), before)
            QTest.keyClick(nw, Qt.Key_Escape)
            QApplication.processEvents()

            # 4. Mixed: start on existing S2 -> end on empty space -> only 1 new station (S3); undo keeps S2!
            s2_id = stations[1].id
            s2_pos = (stations[1].data.x, stations[1].data.y)
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, *s2_pos))
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 9.0, 9.0))
            QApplication.processEvents()
            sts_after = [e for e in cv.document.entities.values() if e.kind == "station"]
            self.assertEqual(len(sts_after), 3)
            self.assertIn("S3", [e.data.name for e in sts_after])
            self.assertTrue(wb.undo())
            self.assertIn(s2_id, cv.document.entities)
            self.assertEqual(len([e for e in cv.document.entities.values() if e.kind == "station"]), 2)

            # 5. Polar fixed length/angle from blank start auto-creates endpoint station
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 4.0, 10.0))
            wb.engUnitCombo.setCurrentText("m")
            wb.engEdit1.setText("3")
            wb.engEdit2.setText("0")
            wb.engApplyBtn.click()
            QApplication.processEvents()
            sts_polar = [e for e in cv.document.entities.values() if e.kind == "station"]
            self.assertEqual(len(sts_polar), 4)
            new_path = cv.document.entities[wb.drawingWidget.getSelectedPrimitives()[0]]
            self.assertAlmostEqual(cv.document.relations[f"rel:{new_path.id}"].metadata["lengthM"], 3.0, places=3)

            # 6. Move auto station -> linked path updates; rename auto station; delete blocked by path ref
            s1_id = stations[0].id
            p1_id = paths[0].id
            old_x = cv.document.entities[s1_id].data.x
            self.assertTrue(wb.drawingWidget.updatePrimitive(s1_id, x=old_x - 1.0))
            self.assertAlmostEqual(cv.document.relations[f"rel:{p1_id}"].metadata["lengthM"], 6.0, places=1)
            self.assertTrue(wb.drawingWidget.updatePrimitive(s1_id, name="自动站A"))
            self.assertEqual(cv.document.entities[s1_id].data.name, "自动站A")
            self.assertEqual(wb.drawingWidget.removePrimitives([s1_id], cascade=False), 0)
            self.assertIn(s1_id, cv.document.entities)

            # 7. Locked or hidden stations/paths layers refuse auto-station path without partial state
            wb.set_tool("path")
            before_lock = set(cv.document.entities)
            wb.toggle_layer_locked("stations")
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 14.0, 2.0))
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 18.0, 2.0))
            QApplication.processEvents()
            self.assertEqual(set(cv.document.entities), before_lock)
            QTest.keyClick(nw, Qt.Key_Escape)
            wb.toggle_layer_locked("stations")

            wb.toggle_layer_visible("paths")
            wb.set_tool("path")
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 14.0, 2.0))
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, _w2s_qpoint(cs, 18.0, 2.0))
            QApplication.processEvents()
            self.assertEqual(set(cv.document.entities), before_lock)
        finally:
            self._close_wb(wb)

    def test_auto_station_path_enforces_constraints_and_conflict_options(self) -> None:
        from tests._drawing_helpers import SignalRecorder

        wb = self._make_wb(blank=True)
        try:
            cv = wb.drawingWidget.canvas
            im = cv.interaction_manager
            cs = cv.coordinate_system
            conflicts = SignalRecorder().connect(wb.drawingWidget.constraintConflict)

            # ---- Case 1: Auto start + existing station B=(3.52, 2.0) + fixed 2500mm/0deg ----
            # Subcase 1a: direct click on B -> STATION_LENGTH_CONFLICT with 2 options, 0 entities created
            cv.addStation(3.52, 2.0, name="B", station_id="st_b", layer_id="stations")
            cv.document.clear_history()
            wb.set_tool("path")
            p_start = cs.worldToScreen(1.0, 2.0)
            p_b = cs.worldToScreen(3.52, 2.0)
            res_start = im.handleMousePress(p_start[0], p_start[1], "left")
            self.assertTrue(res_start.get("start_is_auto"))
            wb.drawingWidget.setPathConstraints(2500.0, 0.0)
            res_click_b = im.handleMousePress(p_b[0], p_b[1], "left")
            self.assertFalse(res_click_b.get("created", False))
            self.assertEqual(conflicts.count, 1)
            issue = res_click_b["conflict"].issues[0]
            self.assertEqual(issue.code, "STATION_LENGTH_CONFLICT")
            self.assertEqual(len(issue.options), 2)
            self.assertAlmostEqual(issue.metadata["actual_length_m"], 2.52, places=2)
            self.assertAlmostEqual(issue.metadata["fixed_length_m"], 2.50, places=2)
            # Zero new entities & zero history while unresolved
            self.assertEqual(set(cv.document.entities.keys()), {"st_b"})
            self.assertEqual(cv.document.history_counts()[0], 0)
            self.assertFalse(wb.conflictOpt1Btn.isHidden())
            self.assertFalse(wb.conflictOpt2Btn.isHidden())

            # Option 1 (keep 2.50m, re-pick): still zero new entities, draft stays active
            wb.conflictOpt2Btn.click()
            QApplication.processEvents()
            self.assertEqual(set(cv.document.entities.keys()), {"st_b"})
            self.assertTrue(im.isBusy())

            # Subcase 1b: workbench precision input apply -> triggers same conflict -> Option 0 adopts 2.52m atomically
            wb.engUnitCombo.setCurrentText("mm")
            wb.engEdit1.setText("2500")
            wb.engEdit2.setText("0")
            wb.engApplyBtn.click()
            QApplication.processEvents()
            self.assertEqual(conflicts.count, 2)
            self.assertEqual(set(cv.document.entities.keys()), {"st_b"})
            self.assertFalse(wb.conflictOpt1Btn.isHidden())
            wb.conflictOpt1Btn.click()
            QApplication.processEvents()
            paths = [e for e in cv.document.entities.values() if e.kind == "path"]
            stations = [e for e in cv.document.entities.values() if e.kind == "station"]
            self.assertEqual(len(paths), 1)
            self.assertEqual(len(stations), 2)
            self.assertAlmostEqual(cv.document.relations[f"rel:{paths[0].id}"].metadata["lengthM"], 2.52, places=2)
            # One undo removes auto start station + path, preserves pre-existing B
            self.assertTrue(wb.undo())
            self.assertEqual(set(cv.document.entities.keys()), {"st_b"})
            self.assertEqual(len(cv.document.relations), 0)

            # ---- Case 2: Blank -> blank with length-only constraint (2.5m, no angle) ----
            wb.new_blank_scene()
            conflicts.events.clear()
            wb.set_tool("path")
            im.setPathConstraints(2500.0, None)
            p1 = cs.worldToScreen(1.0, 2.0)
            p2 = cs.worldToScreen(6.0, 2.0)  # 5m away -> must clamp to 2.5m along click direction!
            im.handleMousePress(p1[0], p1[1], "left")
            res_len = im.handleMousePress(p2[0], p2[1], "left")
            self.assertTrue(res_len.get("created"))
            self.assertEqual(conflicts.count, 0)
            pid_len = res_len["path_id"]
            self.assertAlmostEqual(cv.document.relations[f"rel:{pid_len}"].metadata["lengthM"], 2.5, places=3)
            end_st = cv.document.entities[res_len["end_station_id"]].data
            self.assertAlmostEqual(end_st.x, 3.5, places=3)
            self.assertAlmostEqual(end_st.y, 2.0, places=3)

            # ---- Case 3: Blank -> blank with angle-only constraint (0 deg, no length) ----
            wb.set_tool("path")
            im.setPathConstraints(None, 0.0)
            p3 = cs.worldToScreen(2.0, 8.0)
            p4 = cs.worldToScreen(5.0, 10.5)  # off-axis -> must project onto 0 deg ray (5.0, 8.0)!
            im.handleMousePress(p3[0], p3[1], "left")
            res_ang = im.handleMousePress(p4[0], p4[1], "left")
            self.assertTrue(res_ang.get("created"))
            end_ang = cv.document.entities[res_ang["end_station_id"]].data
            start_ang = cv.document.entities[res_ang["start_station_id"]].data
            self.assertAlmostEqual(end_ang.y, start_ang.y, places=3)
            self.assertGreater(end_ang.x, start_ang.x + 2.5)

            # ---- Case 4: Existing start + auto end with fixed length + angle ----
            wb.set_tool("path")
            im.setPathConstraints(3000.0, 90.0)
            pa = cs.worldToScreen(end_ang.x, end_ang.y)
            im.handleMousePress(pa[0], pa[1], "left")
            res_mix = im.confirmPathWithConstraint()
            self.assertTrue(res_mix.get("created"))
            self.assertEqual(res_mix["start_station_id"], res_ang["end_station_id"])
            self.assertAlmostEqual(cv.document.relations[f"rel:{res_mix['path_id']}"].metadata["lengthM"], 3.0, places=3)
            end_mix = cv.document.entities[res_mix["end_station_id"]].data
            self.assertAlmostEqual(end_mix.x, end_ang.x, places=3)
            self.assertAlmostEqual(end_mix.y, end_ang.y + 3.0, places=3)

            # ---- Case 5: Existing start + existing station mismatch under length-only constraint ----
            wb.set_tool("path")
            im.setPathConstraints(1000.0, None)
            cv.addStation(10.0, 2.0, name="EX", station_id="st_ex", layer_id="stations")
            p_s1 = cs.worldToScreen(start_ang.x, start_ang.y)
            p_ex = cs.worldToScreen(10.0, 2.0)
            im.handleMousePress(p_s1[0], p_s1[1], "left")
            res_ex = im.handleMousePress(p_ex[0], p_ex[1], "left")
            self.assertFalse(res_ex.get("created", False))
            self.assertEqual(res_ex["conflict"].issues[0].code, "STATION_LENGTH_CONFLICT")
            self.assertGreaterEqual(conflicts.count, 1)
        finally:
            self._close_wb(wb)

    # ==================== Issue 4: Path direction support ====================

    def test_path_direction_model_validation_duplicate_roundtrip_and_undo(self) -> None:
        self.assertEqual(validate_path_direction("forward"), PATH_DIRECTION_FORWARD)
        self.assertEqual(validate_path_direction("reverse"), PATH_DIRECTION_REVERSE)
        self.assertEqual(validate_path_direction("bidirectional"), PATH_DIRECTION_BIDIRECTIONAL)
        with self.assertRaises(ValueError):
            validate_path_direction("sideways")

        doc = DrawingDocument(unit="m", frame_id="map")
        add_station(doc, "A", "A", 0.0, 0.0)
        add_station(doc, "B", "B", 3.0, 0.0)
        with self.assertRaises(ValueError):
            add_path(doc, "A", "B", direction="invalid")

        pid = add_path(doc, "A", "B", path_id="P1", direction="forward")
        self.assertEqual(get_path_direction(doc, pid), "forward")

        # Undirected duplicate check rejects B -> A as well as A -> B
        with self.assertRaises(ValueError):
            add_path(doc, "B", "A")
        mc = MapConstraintProvider()
        dup_res = mc.evaluate(doc, {"start_station_id": "B", "end_station_id": "A"})
        self.assertFalse(dup_res.ok)
        self.assertEqual(dup_res.issues[0].code, "DUPLICATE_PATH")

        # No-op direction change returns False and pushes no history
        h0 = doc.history_counts()[0]
        self.assertFalse(set_path_direction(doc, pid, "forward"))
        self.assertEqual(doc.history_counts()[0], h0)

        # Invalid direction or missing path raises ValueError
        with self.assertRaises(ValueError):
            set_path_direction(doc, pid, "bad")
        with self.assertRaises(ValueError):
            set_path_direction(doc, "no_such_path", "reverse")

        # Change to reverse -> 1 undo step, updates both relation and extension
        self.assertTrue(set_path_direction(doc, pid, "reverse"))
        self.assertEqual(doc.history_counts()[0], h0 + 1)
        self.assertEqual(doc.relations["rel:P1"].metadata["direction"], "reverse")
        self.assertEqual(doc.entities["P1"].extensions["map"]["direction"], "reverse")

        # Undo / redo
        self.assertTrue(doc.undo())
        self.assertEqual(get_path_direction(doc, pid), "forward")
        self.assertEqual(doc.entities["P1"].extensions["map"]["direction"], "forward")
        self.assertTrue(doc.redo())
        self.assertEqual(get_path_direction(doc, pid), "reverse")

        # Moving station preserves direction
        move_station_with_linked_paths(doc, "B", 5.0, 0.0)
        self.assertEqual(get_path_direction(doc, pid), "reverse")

        # Change to bidirectional & snapshot roundtrip preserves it
        self.assertTrue(set_path_direction(doc, pid, "bidirectional"))
        snap = json.loads(json.dumps(doc.to_snapshot()))
        loaded = DrawingDocument.from_snapshot(snap)
        self.assertEqual(get_path_direction(loaded, pid), "bidirectional")
        self.assertEqual(loaded.entities["P1"].extensions["map"]["direction"], "bidirectional")

    def test_workbench_direction_ui_arrows_and_svg_markers(self) -> None:
        # Pure geometry check: forward, reverse, bidirectional chevrons differ and point correctly
        fwd = _compute_path_arrow_segments((0.0, 0.0), (100.0, 0.0), "forward")
        rev = _compute_path_arrow_segments((0.0, 0.0), (100.0, 0.0), "reverse")
        bi = _compute_path_arrow_segments((0.0, 0.0), (100.0, 0.0), "bidirectional")
        self.assertEqual(len(fwd), 1)
        self.assertEqual(len(rev), 1)
        self.assertEqual(len(bi), 2)
        # Forward tip points right (+x); reverse tip points left (-x)
        self.assertGreater(fwd[0][1][0], fwd[0][0][0])
        self.assertLess(rev[0][1][0], rev[0][0][0])
        # Bidirectional has one left-pointing and one right-pointing chevron
        left_arrow, right_arrow = bi[0], bi[1]
        self.assertLess(left_arrow[1][0], left_arrow[0][0])
        self.assertGreater(right_arrow[1][0], right_arrow[0][0])

        wb = self._make_wb()
        try:
            dw = wb.drawingWidget
            cv = dw.canvas
            # Non-path selection hides pathDirRow
            self.assertFalse(wb.pathDirRow.isVisible())

            # Select path p_1 -> shows direction combo initialized to 'forward'
            dw.selectPrimitive("p_1", append=False)
            QApplication.processEvents()
            self.assertTrue(wb.pathDirRow.isVisible())
            self.assertEqual(wb.pathDirCombo.currentData(), "forward")
            self.assertIn("正向", wb.connLabel.text())

            # Change to reverse via real combo interaction -> 1 undo step
            h0 = cv.document.history_counts()[0]
            wb.pathDirCombo.setCurrentIndex(wb.pathDirCombo.findData("reverse"))
            QApplication.processEvents()
            self.assertEqual(dw.getPathDirection("p_1"), "reverse")
            self.assertEqual(cv.document.history_counts()[0], h0 + 1)
            self.assertIn("反向", wb.connLabel.text())
            self.assertIn("←", wb.connLabel.text())
            svg_rev = wb.export_svg_string()
            ET.fromstring(svg_rev)
            self.assertIn('marker-start="url(#arrow-start)"', svg_rev)

            # Change to bidirectional -> SVG contains both marker-start and marker-end on the same line
            wb.pathDirCombo.setCurrentIndex(wb.pathDirCombo.findData("bidirectional"))
            QApplication.processEvents()
            self.assertEqual(dw.getPathDirection("p_1"), "bidirectional")
            self.assertIn("双向", wb.connLabel.text())
            self.assertIn("↔", wb.connLabel.text())
            svg_bi = wb.export_svg_string()
            ET.fromstring(svg_bi)
            self.assertIn('marker-start="url(#arrow-start)" marker-end="url(#arrow)"', svg_bi)

            # Ordinary polyline has NO arrow markers
            dw.addLine(np.array([[1.0, 1.0], [3.0, 2.0]]))
            svg_line = wb.export_svg_string()
            root = ET.fromstring(svg_line)
            polylines = [el for el in root.iter() if el.tag.endswith("polyline")]
            self.assertEqual(len(polylines), 1)
            self.assertNotIn("marker-start", polylines[0].attrib)
            self.assertNotIn("marker-end", polylines[0].attrib)

            # Locked paths layer disables pathDirCombo and blocks API mutation
            dw.selectPrimitive("p_1", append=False)
            wb.toggle_layer_locked("paths")
            dw.selectPrimitive("p_1", append=False)
            QApplication.processEvents()
            self.assertFalse(dw.setPathDirection("p_1", "forward"))
            wb.toggle_layer_locked("paths")

            # Multi-selection hides pathDirRow
            cv.selection_manager.setSelection(["p_1", "p_2"])
            QApplication.processEvents()
            self.assertFalse(wb.pathDirRow.isVisible())

            # Undo back to reverse -> forward (first undo removes the added polyline)
            self.assertTrue(wb.undo())
            self.assertTrue(wb.undo())
            self.assertEqual(dw.getPathDirection("p_1"), "reverse")
            self.assertTrue(wb.undo())
            self.assertEqual(dw.getPathDirection("p_1"), "forward")
        finally:
            self._close_wb(wb)


if __name__ == "__main__":
    unittest.main()
