# coding: utf-8
"""Comprehensive rework round-1 regression tests covering Blockers 1–5."""
import importlib.util
import unittest
import numpy as np

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from tests._drawing_helpers import ensure_qapp, SignalRecorder

HAS_VISPY = importlib.util.find_spec("vispy") is not None


class _MockCS:
    def __init__(self, scale_factor: float = 1.0):
        self.scale_factor = scale_factor

    def screenToWorld(self, x: float, y: float):
        return (x * self.scale_factor, -y * self.scale_factor)

    def worldToScreen(self, wx: float, wy: float):
        return (wx / self.scale_factor, -wy / self.scale_factor)

    def distanceScreenToWorld(self, d: float) -> float:
        return d * self.scale_factor

    def distanceWorldToScreen(self, d: float) -> float:
        return d / self.scale_factor


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestDrawingViewReworkRound1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    # ---------- Blocker 3.1: large point / marker / thick line picking ----------

    def test_blocker3_large_point_marker_and_thick_line_pick(self):
        from qfluentwidgets.components.vispy.drawing.layer_manager import LayerManager, Primitive
        from qfluentwidgets.components.vispy.drawing.selection_manager import SelectionManager
        from qfluentwidgets.components.vispy.drawing.data_models import PointData, MarkersData, LineData, StyleData

        lm = LayerManager()
        cs = _MockCS(scale_factor=1.0)
        sm = SelectionManager(lm, cs, parent_view=None)

        pt = PointData(x=1.0, y=1.0, radius=10.0, style=StyleData(pointSize=20.0))
        lm.addPrimitive(Primitive(id=pt.id, data=pt, visual=None))
        # Exact reproducer from review: 8 px offset MUST hit (radius=10px > 5px threshold)
        self.assertEqual(sm.pickPrimitive(9.0, 1.0), pt.id)

        mk = MarkersData(positions=np.array([[50.0, 50.0]], dtype=np.float64), sizes=np.array([24.0]), style=StyleData())
        lm.addPrimitive(Primitive(id=mk.id, data=mk, visual=None))
        self.assertEqual(sm.pickPrimitive(60.0, 50.0), mk.id)  # 10 px offset inside 12 px radius

        ln = LineData(points=np.array([[100.0, 0.0], [120.0, 0.0]], dtype=np.float64), style=StyleData(lineWidth=18.0))
        lm.addPrimitive(Primitive(id=ln.id, data=ln, visual=None))
        self.assertEqual(sm.pickPrimitive(110.0, 8.0), ln.id)  # 8 px offset inside 9 px half-width

    # ---------- Blocker 2: REAL editor §7.3 end-to-end flow & all 5 conflicts ----------

    def test_blocker2_real_editor_section_7_3_end_to_end(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from qfluentwidgets.components.vispy.drawing.engineering import format_length
        from qfluentwidgets.components.vispy.drawing.map_extension import BasemapCalibration

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            w.setBasemapCalibration(BasemapCalibration(width=200, height=100, resolution=0.05, origin=(0.0, 0.0)))
            w.addStation(1.0, 2.0, name="A", station_id="A")
            w.addStation(3.5, 2.0, name="B", station_id="B")

            cv = w.canvas
            im = cv.interaction_manager
            cs = cv.coordinate_system
            w.setInteractionMode(InteractionMode.DRAW_PATH)

            # Start path by actually clicking station A (snapped via MapSnapProvider)
            sa = cs.worldToScreen(1.0, 2.0)
            res_start = im.handleMousePress(sa[0], sa[1], "left")
            self.assertTrue(res_start.get("handled"))
            self.assertEqual(res_start.get("start_station_id"), "A")
            self.assertEqual(res_start["snap"].source, "station")

            # Enter 2500 mm @ 0 deg and confirm via real editor path flow
            w.setPathConstraints(2500.0, 0.0)
            sb = cs.worldToScreen(3.5, 2.0)
            im.handleMouseMove(sb[0], sb[1])
            self.assertIsNotNone(im.active_snap)
            self.assertEqual(im.active_snap.target_entity_id, "B")
            self.assertIn("B", im.active_snap.label)

            res_end = im.confirmPathWithConstraint()
            self.assertTrue(res_end.get("created"))
            path_ents = [e for e in cv.document.entities.values() if e.kind == "path"]
            self.assertEqual(len(path_ents), 1)
            pid = path_ents[0].id
            rel = cv.document.relations[f"rel:{pid}"]
            self.assertEqual(rel.source_id, "A")
            self.assertEqual(rel.target_id, "B")
            self.assertEqual(format_length(rel.metadata["lengthM"], "m", "mm"), "2500 mm")

            # Single undo removes path & relation while preserving both stations
            self.assertTrue(w.undo())
            self.assertNotIn(pid, cv.document.entities)
            self.assertNotIn(f"rel:{pid}", cv.document.relations)
            self.assertIn("A", cv.document.entities)
            self.assertIn("B", cv.document.entities)
        finally:
            w.shutdown()
            w.deleteLater()

    def test_blocker2_real_editor_conflicts_tab_cycle_and_calibration(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from qfluentwidgets.components.vispy.drawing.map_extension import BasemapCalibration

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            conflicts = SignalRecorder().connect(w.constraintConflict)
            blocked = SignalRecorder().connect(w.deleteBlocked)
            w.addStation(1.0, 2.0, name="A", station_id="A")
            w.addStation(3.52, 2.0, name="B", station_id="B")

            cv = w.canvas
            im = cv.interaction_manager
            cs = cv.coordinate_system
            w.setInteractionMode(InteractionMode.DRAW_PATH)

            # Conflict 2: grid & station both within snap radius -> station wins, Tab cycles to grid
            s_near_a = cs.worldToScreen(1.01, 2.01)
            im.handleMouseMove(s_near_a[0], s_near_a[1])
            self.assertEqual(im.active_snap.source, "station")
            if len(im.snap_candidates) > 1:
                cycled = im.cycleSnapCandidate()
                self.assertIsNotNone(cycled)
                self.assertNotEqual(cycled.source, "station")

            # Conflict 1: B=(3.52,2) vs fixed 2500 mm -> conflict with 2 options, zero path created
            sa = cs.worldToScreen(1.0, 2.0)
            im.handleMousePress(sa[0], sa[1], "left")
            w.setPathConstraints(2500.0, 0.0)
            res = im.confirmPathWithConstraint()
            self.assertFalse(res.get("created", False))
            self.assertEqual(conflicts.count, 1)
            self.assertEqual(len(res["conflict"].issues[0].options), 2)
            self.assertEqual(len([e for e in cv.document.entities.values() if e.kind == "path"]), 0)

            # Valid path with persistent fixed length
            pid = w.addPath("A", "B", path_id="P1", persistent_fixed_length_m=2.52)
            # Conflict 4: delete referenced station blocked
            self.assertEqual(w.removePrimitives(["A"], cascade=False), 0)
            self.assertEqual(blocked.count, 1)
            # Conflict 3: moving station violates persistent fixed length -> blocked!
            cv._onPrimitiveMoved(["B"], 1.0, 0.0)
            self.assertAlmostEqual(cv.document.entities["B"].data.x, 3.52, places=6)
            self.assertEqual(conflicts.count, 2)

            # Conflict 5: incomplete basemap blocks exportMapSnapshot
            w.setBasemapCalibration(BasemapCalibration(width=100, height=100, resolution=None, origin=None))
            with self.assertRaises(ValueError):
                w.exportMapSnapshot()
            # Complete basemap -> planBasemapReplacement returns >=2 anchors without mutating doc
            w.setBasemapCalibration(BasemapCalibration(width=200, height=100, resolution=0.05, origin=(0.0, 0.0)))
            plan = w.planBasemapReplacement(BasemapCalibration(width=200, height=100, resolution=0.05, origin=(1.0, 1.0), rotation_deg=10.0), check_pixels=((0, 99), (199, 0)))
            self.assertEqual(len(plan["anchors"]), 2)
            self.assertAlmostEqual(cv.document.entities["B"].data.x, 3.52, places=6)
        finally:
            w.shutdown()
            w.deleteLater()

    # ---------- Blocker 3.2: Workbench property undo discipline ----------

    def test_blocker3_workbench_property_undo_noop_and_slider_single_step(self):
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        wb = DrawingViewWorkbench()
        try:
            cv = wb.drawingWidget.canvas
            self.assertEqual(cv.document.history_counts()[0], 0)

            # Unchanged geom edit must NOT push history
            wb._on_geom_edited("x", wb.spinX.value())
            self.assertEqual(cv.document.history_counts()[0], 0)

            # Unchanged stroke width commit must NOT push history
            wb._on_stroke_width_committed()
            self.assertEqual(cv.document.history_counts()[0], 0)

            # Opacity slider drag preview -> ZERO history until released -> EXACTLY ONE undo step
            orig_a = wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor[3]
            wb._on_opacity_slider_pressed()
            wb._on_opacity_slider_preview(55)
            wb._on_opacity_slider_preview(65)
            self.assertEqual(cv.document.history_counts()[0], 0)
            wb.opacitySlider.setValue(65)
            wb._on_opacity_slider_released()
            self.assertEqual(cv.document.history_counts()[0], 1)
            self.assertAlmostEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor[3], 0.65, places=2)
            self.assertTrue(wb.undo())
            self.assertAlmostEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").style.fillColor[3], orig_a, places=2)
        finally:
            wb.shutdown()
            wb.deleteLater()

    # ---------- Blocker 3.3: Space temp pan, clearAll signals, legacy incremental move ----------

    def test_blocker3_space_pan_clear_all_signals_and_legacy_incremental_move(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            im = w.canvas.interaction_manager
            cs = w.canvas.coordinate_system
            w.setInteractionMode(InteractionMode.DRAW_LINE)
            p1 = cs.worldToScreen(0.0, 0.0)
            im.handleMousePress(p1[0], p1[1], "left")
            self.assertEqual(len(im._points), 1)
            # Space temp pan must NOT add vertex & preserves draft
            im.setSpacePressed(True)
            im.handleMousePress(100, 100, "left")
            im.handleMouseMove(150, 120)
            im.handleMouseRelease(150, 120, "left")
            im.setSpacePressed(False)
            self.assertEqual(len(im._points), 1)

            # Late release with wrong gesture_id discarded
            gid = im._active_gesture_id
            stale_res = im.handleMouseRelease(200, 200, "left", gesture_id=gid + 99)
            self.assertTrue(stale_res.get("stale"))

            # clearAll emits primitiveRemoved once per removed ID (including hidden layer!)
            removed = SignalRecorder().connect(w.primitiveRemoved)
            r1 = w.addRectangle((0.0, 0.0), (5.0, 5.0))
            hl = w.addLayer("Hidden", zorder=5)
            from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, StyleData
            r2 = w.canvas.addPrimitive(RectangleData(pos=(10.0, 0.0), size=(5.0, 5.0), style=StyleData()), layer_id=hl.id)
            w.setLayerVisible(hl.id, False)
            w.clearAll()
            self.assertEqual({e[0] for e in removed.events}, {r1, r2})

            # legacy_incremental_move compensates total so sum of deltas == exact displacement
            rid = w.addRectangle((0.0, 0.0), (10.0, 10.0))
            w.setLegacyIncrementalMove(True)
            w.setInteractionMode(InteractionMode.MOVE)
            w.selectPrimitive(rid)
            deltas = []
            im.primitiveMoved.connect(lambda _ids, dx, dy: deltas.append((dx, dy)))
            s0 = cs.worldToScreen(5.0, 5.0)
            im.handleMousePress(s0[0], s0[1], "left")
            im.handleMouseMove(s0[0] + 40, s0[1])
            im.handleMouseMove(s0[0] + 80, s0[1])
            im.handleMouseRelease(s0[0] + 100, s0[1], "left")
            sum_dx = sum(d[0] for d in deltas)
            expected_dx = cs.screenToWorld(s0[0] + 100, s0[1])[0] - cs.screenToWorld(s0[0], s0[1])[0]
            self.assertAlmostEqual(sum_dx, expected_dx, places=4)
        finally:
            w.shutdown()
            w.deleteLater()

    # ---------- Blocker 4: object tree hidden locate, interaction log, exports ----------

    def test_blocker4_object_tree_log_and_subpackage_exports(self):
        from qfluentwidgets.components.vispy import drawing as drw
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        for sym in ("DrawingDocument", "EditorSession", "ExtensionRegistry", "EngineeringSnapProvider", "MapSnapProvider", "BasemapCalibration", "rgba_float", "rgba_u8"):
            self.assertTrue(hasattr(drw, sym), sym)

        wb = DrawingViewWorkbench()
        try:
            wb.toggle_layer_visible("zones")
            labels = [wb.objectList.item(i).text() for i in range(wb.objectList.count())]
            self.assertTrue(any("备货区 A" in t and "隐藏" in t for t in labels))
            self.assertIsNone(wb.drawingWidget.canvas.selection_manager.pickPrimitive(4.0, 4.0))
            wb.logToggleBtn.setChecked(True)
            wb._record_event("selection", "test")
            self.assertIn("rev", wb.logText.toPlainText())
        finally:
            wb.shutdown()
            wb.deleteLater()

    # ---------- Blocker 5: 3 host samples real edit round-trip ----------

    def test_blocker5_three_hosts_real_edit_roundtrip(self):
        from qfluentwidgets import DrawingView, InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from tests.drawing_app import DrawingApp

        for host_name, factory in (
            ("DrawingView", lambda: DrawingView()),
            ("InteractiveDrawingWidget", lambda: InteractiveDrawingWidget(scale_factor=0.05)),
            ("DrawingApp", lambda: DrawingApp()),
        ):
            host = factory()
            dw = host if isinstance(host, InteractiveDrawingWidget) else host.drawingWidget
            try:
                dw.setInteractionMode(InteractionMode.MOVE)
                rid = dw.addRectangle((0.0, 0.0), (10.0, 10.0))
                dw.selectPrimitive(rid)
                orig = dw.getPrimitiveSnapshot(rid).pos
                dw.canvas._onPrimitiveMoved([rid], 3.0, 2.0)
                self.assertEqual(dw.getPrimitiveSnapshot(rid).pos, (orig[0] + 3.0, orig[1] + 2.0))
                self.assertTrue(dw.undo())
                self.assertEqual(dw.getPrimitiveSnapshot(rid).pos, orig)
            finally:
                if hasattr(host, "shutdown"):
                    host.shutdown()
                elif hasattr(dw, "shutdown"):
                    dw.shutdown()
                host.deleteLater()


if __name__ == "__main__":
    unittest.main()
