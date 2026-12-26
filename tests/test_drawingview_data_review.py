# coding:utf-8
"""Regression tests for DrawingView data-layer review fixes.

Covers:
1. Bound path endpoint constraints (native QTest drag on p_1 midpoint, preview rollback,
   updatePrimitive linkage/rejection, handle editing rejection).
2. Atomic single-commit/single-undo multi-entity move (multi-station, shared path,
   mixed selection, persistent fixed-length rollback, path lengthM metadata, lock constraints).
3. Empty history undo()/redo() return False (document & widget).
4. Snapshot reload preserves exact DrawingDocument identity across workbench, canvas,
   interaction_manager, export adapters, and batch_renderer.
5. Canvas default_drawing_layer_id and interactive station/path hidden/locked guards.
6. Undo/redo rebuilds spatial pick cache, trims selection, and updates handles.
7. removeLayer validates last-layer & cross-layer path references before destroying visuals.
"""
import copy
import importlib.util
import json
import math
import unittest

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, StyleData
from qfluentwidgets.components.vispy.drawing.document import DrawingDocument
from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench
from tests._drawing_helpers import SignalRecorder, ensure_qapp


def _w2s_qpoint(cs, wx: float, wy: float) -> QPoint:
    sx, sy = cs.worldToScreen(wx, wy)
    return QPoint(int(round(sx)), int(round(sy)))


@unittest.skipUnless(importlib.util.find_spec("vispy"), "Requires Vispy")
class TestDrawingViewDataReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    # ---------- 2. Empty history undo/redo ----------

    def test_empty_history_undo_redo_return_false(self):
        doc = DrawingDocument()
        self.assertFalse(doc.can_undo())
        self.assertFalse(doc.can_redo())
        self.assertFalse(doc.undo())
        self.assertFalse(doc.redo())

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            self.assertFalse(w.canUndo())
            self.assertFalse(w.canRedo())
            self.assertFalse(w.undo())
            self.assertFalse(w.redo())

            rid = w.addRectangle((1.0, 1.0), (2.0, 2.0))
            self.assertTrue(w.canUndo())
            self.assertFalse(w.canRedo())
            self.assertFalse(w.redo())
            self.assertTrue(w.undo())
            self.assertIsNone(w.canvas.getPrimitive(rid))
            self.assertFalse(w.canUndo())
            self.assertFalse(w.undo())
            self.assertTrue(w.canRedo())
            self.assertTrue(w.redo())
            self.assertIsNotNone(w.canvas.getPrimitive(rid))
            self.assertFalse(w.canRedo())
            self.assertFalse(w.redo())

            w.canvas.document.clear_history()
            self.assertFalse(w.canUndo())
            self.assertFalse(w.canRedo())
            self.assertFalse(w.undo())
            self.assertFalse(w.redo())
        finally:
            w.shutdown()
            w.deleteLater()

    # ---------- 1. Bound path drag, updatePrimitive, atomic multi-move ----------

    def test_workbench_qtest_drag_bound_path_p1_stays_attached(self):
        wb = DrawingViewWorkbench()
        wb.resize(1280, 800)
        wb.show()
        QTest.qWait(60)
        try:
            cv = wb.drawingWidget.canvas
            cs = cv.coordinate_system
            nw = cv.native_widget
            conflicts = SignalRecorder().connect(wb.drawingWidget.constraintConflict)

            orig_a = (float(cv.document.entities["st_a01"].data.x), float(cv.document.entities["st_a01"].data.y))
            orig_b = (float(cv.document.entities["st_a02"].data.x), float(cv.document.entities["st_a02"].data.y))
            orig_len = cv.document.relations["rel:p_1"].metadata["lengthM"]
            wb.drawingWidget.setInteractionMode(InteractionMode.MOVE)
            wb.drawingWidget.clearSelection()

            # Native QTest drag p_1 midpoint (7.8, 8.9) -> (7.8, 7.9)
            p0 = _w2s_qpoint(cs, 7.8, 8.9)
            p1 = _w2s_qpoint(cs, 7.8, 7.9)
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            QTest.mouseMove(nw, p1)
            QApplication.processEvents()
            # During drag preview, batch_renderer entry must NOT shift off stations
            if cv.batch_renderer is not None and "p_1" in cv.batch_renderer._entries:
                br_pts = np.asarray(cv.batch_renderer._entries["p_1"].data.points, dtype=np.float64)
                np.testing.assert_allclose(br_pts[0], orig_a, atol=1e-6)
                np.testing.assert_allclose(br_pts[1], orig_b, atol=1e-6)

            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            QApplication.processEvents()

            # Model, layer_manager, relation metadata, and history remain unchanged
            pts_doc = np.asarray(cv.document.entities["p_1"].data.points, dtype=np.float64)
            pts_lm = np.asarray(cv.layer_manager.getPrimitive("p_1").data.points, dtype=np.float64)
            np.testing.assert_allclose(pts_doc[0], orig_a, atol=1e-6)
            np.testing.assert_allclose(pts_doc[1], orig_b, atol=1e-6)
            np.testing.assert_allclose(pts_lm[0], orig_a, atol=1e-6)
            np.testing.assert_allclose(pts_lm[1], orig_b, atol=1e-6)
            self.assertAlmostEqual(cv.document.relations["rel:p_1"].metadata["lengthM"], orig_len, places=6)
            self.assertEqual(cv.document.history_counts()[0], 0)
            self.assertGreaterEqual(conflicts.count, 1)
            self.assertEqual(conflicts.events[-1][0].issues[0].code, "BOUND_PATH_MOVE_BLOCKED")
            self.assertEqual(len(cv._drag_preview_snapshots), 0)

            # Direct handle commit on bound path is also blocked
            fake = copy.deepcopy(cv.document.entities["p_1"].data)
            fake.points = np.array([[0.0, 0.0], [1.0, 1.0]], dtype=np.float64)
            cv._onHandlePreviewUpdated("p_1", fake)
            cv._onHandleCommitted("p_1", fake)
            pts_after = np.asarray(cv.document.entities["p_1"].data.points, dtype=np.float64)
            np.testing.assert_allclose(pts_after[0], orig_a, atol=1e-6)
            np.testing.assert_allclose(pts_after[1], orig_b, atol=1e-6)
            self.assertEqual(cv.document.history_counts()[0], 0)
        finally:
            wb.shutdown()
            wb.close()
            wb.deleteLater()

    def test_update_primitive_station_links_paths_and_rejects_detaching_path(self):
        wb = DrawingViewWorkbench()
        try:
            cv = wb.drawingWidget.canvas
            st_a_y = float(cv.document.entities["st_a01"].data.y)
            st_b_pos = (float(cv.document.entities["st_a02"].data.x), float(cv.document.entities["st_a02"].data.y))
            orig_x = float(cv.document.entities["st_a01"].data.x)
            orig_len = cv.document.relations["rel:p_1"].metadata["lengthM"]

            # Moving station via updatePrimitive links p_1 in ONE undo step
            self.assertTrue(wb.drawingWidget.updatePrimitive("st_a01", x=2.0))
            expected_len = math.hypot(st_b_pos[0] - 2.0, st_b_pos[1] - st_a_y)
            p1_pts = np.asarray(cv.document.entities["p_1"].data.points, dtype=np.float64)
            np.testing.assert_allclose(p1_pts[0], (2.0, st_a_y), atol=1e-6)
            np.testing.assert_allclose(p1_pts[1], st_b_pos, atol=1e-6)
            self.assertAlmostEqual(cv.document.relations["rel:p_1"].metadata["lengthM"], expected_len, places=6)
            self.assertAlmostEqual(cv.document.entities["p_1"].extensions["map"]["lengthM"], expected_len, places=6)
            self.assertEqual(cv.document.history_counts()[0], 1)

            # Undo restores both station and path + metadata in ONE step
            self.assertTrue(wb.drawingWidget.undo())
            self.assertAlmostEqual(cv.document.entities["st_a01"].data.x, orig_x, places=6)
            p1_back = np.asarray(cv.document.entities["p_1"].data.points, dtype=np.float64)
            np.testing.assert_allclose(p1_back[0], (orig_x, st_a_y), atol=1e-6)
            self.assertAlmostEqual(cv.document.relations["rel:p_1"].metadata["lengthM"], orig_len, places=6)
            self.assertAlmostEqual(cv.document.entities["p_1"].extensions["map"]["lengthM"], orig_len, places=6)

            # Redo reapplies both
            self.assertTrue(wb.drawingWidget.redo())
            self.assertAlmostEqual(cv.document.entities["st_a01"].data.x, 2.0, places=6)
            self.assertAlmostEqual(cv.document.relations["rel:p_1"].metadata["lengthM"], expected_len, places=6)

            # Direct updatePrimitive on bound path points detaching it MUST fail
            with self.assertRaises(ValueError):
                wb.drawingWidget.updatePrimitive("p_1", points=np.array([[0.0, 0.0], [1.0, 1.0]], dtype=np.float64))

            # Persistent fixed-length conflict via updatePrimitive MUST fail without mutating
            cv.document.relations["rel:p_1"].metadata["persistentFixedLengthM"] = expected_len
            with self.assertRaises(ValueError):
                wb.drawingWidget.updatePrimitive("st_a01", x=0.5)
            self.assertAlmostEqual(cv.document.entities["st_a01"].data.x, 2.0, places=6)
        finally:
            wb.shutdown()
            wb.deleteLater()

    def test_multi_station_mixed_selection_shared_path_and_undo_atomic(self):
        wb = DrawingViewWorkbench()
        wb.resize(1280, 800)
        wb.show()
        QTest.qWait(60)
        try:
            cv = wb.drawingWidget.canvas
            cs = cv.coordinate_system
            nw = cv.native_widget

            a0 = (float(cv.document.entities["st_a01"].data.x), float(cv.document.entities["st_a01"].data.y))
            b0 = (float(cv.document.entities["st_a02"].data.x), float(cv.document.entities["st_a02"].data.y))
            c0 = (float(cv.document.entities["st_a03"].data.x), float(cv.document.entities["st_a03"].data.y))
            d0 = (float(cv.document.entities["st_b01"].data.x), float(cv.document.entities["st_b01"].data.y))
            z0 = tuple(cv.document.entities["zone_a"].data.pos)
            p1_len0 = cv.document.relations["rel:p_1"].metadata["lengthM"]
            p2_len0 = cv.document.relations["rel:p_2"].metadata["lengthM"]
            p3_len0 = cv.document.relations["rel:p_3"].metadata["lengthM"]

            # Persistent fixed length on shared path p_1 MUST ALLOW dragging both endpoints together!
            cv.document.relations["rel:p_1"].metadata["persistentFixedLengthM"] = p1_len0

            # Multi-select two stations + unbound zone_a (mixed selection)
            wb.drawingWidget.setInteractionMode(InteractionMode.MOVE)
            cv.selection_manager.setSelection(["st_a01", "st_a02", "zone_a"])

            p0 = _w2s_qpoint(cs, a0[0], a0[1])
            p1 = _w2s_qpoint(cs, a0[0] + 1.0, a0[1] - 1.5)
            dx_actual = cs.screenToWorld(p1.x(), p1.y())[0] - cs.screenToWorld(p0.x(), p0.y())[0]
            dy_actual = cs.screenToWorld(p1.x(), p1.y())[1] - cs.screenToWorld(p0.x(), p0.y())[1]

            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            QTest.mouseMove(nw, p1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            QApplication.processEvents()

            # MUST produce EXACTLY 1 history step!
            self.assertEqual(cv.document.history_counts()[0], 1)

            a1 = (float(cv.document.entities["st_a01"].data.x), float(cv.document.entities["st_a01"].data.y))
            b1 = (float(cv.document.entities["st_a02"].data.x), float(cv.document.entities["st_a02"].data.y))
            z1 = tuple(cv.document.entities["zone_a"].data.pos)
            np.testing.assert_allclose(a1, (a0[0] + dx_actual, a0[1] + dy_actual), atol=1e-4)
            np.testing.assert_allclose(b1, (b0[0] + dx_actual, b0[1] + dy_actual), atol=1e-4)
            np.testing.assert_allclose(z1, (z0[0] + dx_actual, z0[1] + dy_actual), atol=1e-4)

            # Shared path p_1 moved ONCE and kept exact lengthM
            p1_pts = np.asarray(cv.document.entities["p_1"].data.points, dtype=np.float64)
            np.testing.assert_allclose(p1_pts[0], a1, atol=1e-6)
            np.testing.assert_allclose(p1_pts[1], b1, atol=1e-6)
            self.assertAlmostEqual(cv.document.relations["rel:p_1"].metadata["lengthM"], p1_len0, places=5)
            # Adjacent paths p_2 & p_3 stretched cleanly with updated lengthM
            expected_p2 = math.hypot(c0[0] - b1[0], c0[1] - b1[1])
            expected_p3 = math.hypot(d0[0] - b1[0], d0[1] - b1[1])
            self.assertAlmostEqual(cv.document.relations["rel:p_2"].metadata["lengthM"], expected_p2, places=5)
            self.assertAlmostEqual(cv.document.relations["rel:p_3"].metadata["lengthM"], expected_p3, places=5)
            self.assertAlmostEqual(cv.document.entities["p_2"].extensions["map"]["lengthM"], expected_p2, places=5)

            # ONE undo restores BOTH stations, ALL 3 paths, ALL metadata, AND zone_a!
            self.assertTrue(wb.drawingWidget.undo())
            self.assertEqual(cv.document.history_counts()[0], 0)
            np.testing.assert_allclose((cv.document.entities["st_a01"].data.x, cv.document.entities["st_a01"].data.y), a0, atol=1e-6)
            np.testing.assert_allclose((cv.document.entities["st_a02"].data.x, cv.document.entities["st_a02"].data.y), b0, atol=1e-6)
            np.testing.assert_allclose(cv.document.entities["zone_a"].data.pos, z0, atol=1e-6)
            self.assertAlmostEqual(cv.document.relations["rel:p_1"].metadata["lengthM"], p1_len0, places=6)
            self.assertAlmostEqual(cv.document.relations["rel:p_2"].metadata["lengthM"], p2_len0, places=6)
            self.assertAlmostEqual(cv.document.relations["rel:p_3"].metadata["lengthM"], p3_len0, places=6)
            np.testing.assert_allclose(cv.document.entities["p_1"].data.points, [a0, b0], atol=1e-6)
        finally:
            wb.shutdown()
            wb.close()
            wb.deleteLater()

    def test_mixed_selection_conflict_and_lock_rollback_atomically(self):
        wb = DrawingViewWorkbench()
        try:
            cv = wb.drawingWidget.canvas
            conflicts = SignalRecorder().connect(wb.drawingWidget.constraintConflict)

            a0 = (float(cv.document.entities["st_a01"].data.x), float(cv.document.entities["st_a01"].data.y))
            b0 = (float(cv.document.entities["st_a02"].data.x), float(cv.document.entities["st_a02"].data.y))
            z0 = tuple(cv.document.entities["zone_a"].data.pos)
            p1_len0 = cv.document.relations["rel:p_1"].metadata["lengthM"]

            # 1. Persistent fixed-length conflict on [st_a01, zone_a] rolls back BOTH atomically
            cv.document.relations["rel:p_1"].metadata["persistentFixedLengthM"] = p1_len0
            cv._onDragPreviewMoved(["st_a01", "zone_a"], 1.0, 0.5)
            cv._onPrimitiveMoved(["st_a01", "zone_a"], 1.0, 0.5)
            self.assertEqual(cv.document.history_counts()[0], 0)
            np.testing.assert_allclose((cv.document.entities["st_a01"].data.x, cv.document.entities["st_a01"].data.y), a0, atol=1e-6)
            np.testing.assert_allclose(cv.document.entities["zone_a"].data.pos, z0, atol=1e-6)
            self.assertEqual(conflicts.count, 1)
            self.assertEqual(conflicts.events[-1][0].issues[0].code, "PERSISTENT_LENGTH_CONFLICT")
            self.assertEqual(len(cv._drag_preview_snapshots), 0)

            # 2. Locked linked path blocks moving station (even without persistentFixedLengthM)
            cv.document.relations["rel:p_1"].metadata["persistentFixedLengthM"] = None
            wb.drawingWidget.setLayerLocked("paths", True)
            cv._onDragPreviewMoved(["st_a01", "zone_a"], 1.0, 0.0)
            self.assertEqual(len(cv._drag_preview_snapshots), 0)
            cv._onPrimitiveMoved(["st_a01", "zone_a"], 1.0, 0.0)
            self.assertEqual(cv.document.history_counts()[0], 0)
            np.testing.assert_allclose((cv.document.entities["st_a01"].data.x, cv.document.entities["st_a01"].data.y), a0, atol=1e-6)
            np.testing.assert_allclose(cv.document.entities["zone_a"].data.pos, z0, atol=1e-6)
            self.assertEqual(conflicts.events[-1][0].issues[0].code, "LINKED_PATH_LOCKED")
            wb.drawingWidget.setLayerLocked("paths", False)

            # 3. Selecting [st_a01, p_1] moves station and keeps p_1 bound without double-shifting
            cv._onDragPreviewMoved(["st_a01", "p_1"], 0.5, 0.0)
            cv._onPrimitiveMoved(["st_a01", "p_1"], 0.5, 0.0)
            self.assertEqual(cv.document.history_counts()[0], 1)
            p1_pts = np.asarray(cv.document.entities["p_1"].data.points, dtype=np.float64)
            np.testing.assert_allclose(p1_pts[0], (a0[0] + 0.5, a0[1]), atol=1e-6)
            np.testing.assert_allclose(p1_pts[1], b0, atol=1e-6)
            self.assertTrue(wb.drawingWidget.undo())

            # 4. Locked station st_a02 in [st_a01, st_a02] keeps st_a02 fixed, moves st_a01 atomically
            cv.document.entities["st_a02"].data.locked = True
            cv.layer_manager.getPrimitive("st_a02").data.locked = True
            cv._onPrimitiveMoved(["st_a01", "st_a02"], 1.0, 0.0)
            self.assertEqual(cv.document.history_counts()[0], 1)
            np.testing.assert_allclose((cv.document.entities["st_a01"].data.x, cv.document.entities["st_a01"].data.y), (a0[0] + 1.0, a0[1]), atol=1e-6)
            np.testing.assert_allclose((cv.document.entities["st_a02"].data.x, cv.document.entities["st_a02"].data.y), b0, atol=1e-6)
            np.testing.assert_allclose(cv.document.entities["p_1"].data.points, [(a0[0] + 1.0, a0[1]), b0], atol=1e-6)
        finally:
            wb.shutdown()
            wb.deleteLater()

    # ---------- 3. Snapshot reload keeps document identity consistent ----------

    def test_snapshot_reload_preserves_document_identity_and_caches(self):
        wb = DrawingViewWorkbench()
        try:
            w = wb.drawingWidget
            cv = w.canvas
            orig_doc = wb.document
            self.assertIs(orig_doc, cv.document)
            self.assertIs(orig_doc, cv.interaction_manager.document)

            snap = json.loads(json.dumps(w.saveDocumentSnapshot()))
            snap["documentId"] = "reloaded_doc_id"
            snap_entity_count = len(snap["entities"])
            snap_rel_count = len(snap["relations"])

            # Mutate before reload so we prove replace restores old state
            w.updatePrimitive("st_a01", x=0.5)
            self.assertTrue(w.canUndo())

            self.assertTrue(w.loadDocumentSnapshot(snap))

            # Exact same DrawingDocument object across EVERY holder!
            self.assertIs(wb.document, orig_doc)
            self.assertIs(cv.document, orig_doc)
            self.assertIs(cv.interaction_manager.document, orig_doc)
            self.assertEqual(wb.document.document_id, "reloaded_doc_id")
            self.assertEqual(len(wb.document.entities), snap_entity_count)
            self.assertEqual(len(wb.document.relations), snap_rel_count)
            self.assertFalse(w.canUndo())
            self.assertFalse(w.undo())

            # Exports & batch_renderer match reloaded state
            exported = w.exportMapSnapshot()
            self.assertEqual(exported["documentId"], "reloaded_doc_id")
            self.assertEqual(len(exported["entities"]), snap_entity_count)
            self.assertIsNotNone(cv.getBasemapCalibration())
            if cv.batch_renderer is not None:
                for dlyr in cv.document.ordered_layers():
                    self.assertEqual(cv.batch_renderer._layer_zorders.get(dlyr.id), dlyr.zorder)
                    self.assertEqual(cv.batch_renderer._layer_visible.get(dlyr.id), dlyr.visible)
                    if cv.document.ordered_entities_in_layer(dlyr.id):
                        self.assertIn(dlyr.id, cv.batch_renderer._batches)
                        self.assertEqual(cv.batch_renderer._batches[dlyr.id].zorder, dlyr.zorder)
                        self.assertEqual(cv.batch_renderer._batches[dlyr.id].visible, dlyr.visible)

            # Signal connection stays live (subsequent edit + undo still syncs)
            orig_x = float(wb.document.entities["st_a01"].data.x)
            self.assertTrue(w.updatePrimitive("st_a01", x=3.25))
            self.assertTrue(w.canUndo())
            self.assertTrue(w.undo())
            self.assertAlmostEqual(wb.document.entities["st_a01"].data.x, orig_x, places=6)
        finally:
            wb.shutdown()
            wb.deleteLater()

    # ---------- 4. default_drawing_layer_id & interactive station/path layer guards ----------

    def test_default_drawing_layer_id_and_layer_guards(self):
        wb = DrawingViewWorkbench()
        try:
            w = wb.drawingWidget
            cv = w.canvas
            conflicts = SignalRecorder().connect(w.constraintConflict)

            self.assertEqual(cv.default_drawing_layer_id, "zones")

            # Normal creation goes to zones
            rid = w.createRectangleWithSize((2.0, 2.0), "1000mm", "1000mm")
            self.assertTrue(bool(rid))
            self.assertEqual(cv.document.entities[rid].layer_id, "zones")

            # Lock zones -> both addPrimitive & createRectangleWithSize refused, selection unchanged
            w.selectPrimitive(rid, append=False)
            w.setLayerLocked("zones", True)
            self.assertEqual(w.addRectangle((3.0, 3.0), (1.0, 1.0)), "")
            self.assertEqual(w.createRectangleWithSize((3.0, 3.0), "1000mm", "1000mm"), "")
            self.assertEqual(conflicts.events[-1][0].issues[0].code, "TARGET_LAYER_UNAVAILABLE")

            # Hidden zones -> refused
            w.setLayerLocked("zones", False)
            w.setLayerVisible("zones", False)
            self.assertEqual(w.addRectangle((4.0, 4.0), (1.0, 1.0)), "")
            self.assertEqual(conflicts.events[-1][0].issues[0].code, "TARGET_LAYER_UNAVAILABLE")

            # Explicit basemap initialization still works even though basemap is locked
            bm_id = cv.addPrimitive(
                RectangleData(pos=(0.0, 0.0), size=(1.0, 1.0), style=StyleData()),
                layer_id="basemap",
                record_history=False,
            )
            self.assertTrue(bool(bm_id))
            self.assertEqual(cv.document.entities[bm_id].layer_id, "basemap")

            # Interactive station/path creation respects hidden/locked stations & paths layers
            st_count = len([e for e in cv.document.entities.values() if e.kind == "station"])
            w.setLayerLocked("stations", True)
            cv._onStationRequested(10.0, 10.0)
            self.assertEqual(len([e for e in cv.document.entities.values() if e.kind == "station"]), st_count)
            w.setLayerLocked("stations", False)
            w.setLayerVisible("stations", False)
            cv._onStationRequested(10.0, 10.0)
            self.assertEqual(len([e for e in cv.document.entities.values() if e.kind == "station"]), st_count)

            p_count = len([e for e in cv.document.entities.values() if e.kind == "path"])
            w.setLayerLocked("paths", True)
            cv._onPathRequested("st_a01", "st_b02", None)
            self.assertEqual(len([e for e in cv.document.entities.values() if e.kind == "path"]), p_count)
            w.setLayerLocked("paths", False)
            w.setLayerVisible("paths", False)
            cv._onPathRequested("st_a01", "st_b02", None)
            self.assertEqual(len([e for e in cv.document.entities.values() if e.kind == "path"]), p_count)
        finally:
            wb.shutdown()
            wb.deleteLater()

    # ---------- 5. Undo/redo spatial pick cache, selection, handles ----------

    def test_undo_redo_rebuilds_pick_cache_and_handles(self):
        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            cv = w.canvas
            sm = cv.selection_manager
            self.assertIsNone(cv.default_drawing_layer_id)
            rid = w.addRectangle((1.0, 1.0), (3.0, 3.0))
            sm.selectPrimitive(rid, append=False)
            w.setCreateHandles(True)

            self.assertTrue(w.updatePrimitive(rid, pos=(13.0, 14.0)))
            self.assertEqual(sm.pickPrimitive(14.0, 15.0), rid)
            self.assertIsNone(sm.pickPrimitive(2.0, 2.0))

            # Undo MUST immediately rebuild spatial index without manual invalidateSpatialIndex()
            self.assertTrue(w.undo())
            self.assertEqual(sm.pickPrimitive(2.0, 2.0), rid)
            self.assertIsNone(sm.pickPrimitive(14.0, 15.0))
            handles_undo = cv.interaction_manager.getActiveHandles()
            self.assertTrue(any(abs(h.world_pos[0] - 1.0) < 1e-6 and abs(h.world_pos[1] - 1.0) < 1e-6 for h in handles_undo))

            # Redo MUST immediately rebuild spatial index in reverse too
            self.assertTrue(w.redo())
            self.assertEqual(sm.pickPrimitive(14.0, 15.0), rid)
            self.assertIsNone(sm.pickPrimitive(2.0, 2.0))
            handles_redo = cv.interaction_manager.getActiveHandles()
            self.assertTrue(any(abs(h.world_pos[0] - 13.0) < 1e-6 and abs(h.world_pos[1] - 14.0) < 1e-6 for h in handles_redo))
        finally:
            w.shutdown()
            w.deleteLater()

    # ---------- 6. removeLayer validates before destroying visuals & cross-layer refs ----------

    def test_remove_layer_validates_last_layer_and_cross_layer_refs(self):
        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            cv = w.canvas
            only_layer = w.getAllLayers()[0]
            rid = w.addRectangle((1.0, 1.0), (2.0, 2.0))
            self.assertIn(rid, cv.view_cache._entries)

            # Removing the last layer MUST raise BEFORE destroying visuals or view_cache
            with self.assertRaises(ValueError):
                w.removeLayer(only_layer.id)
            self.assertIsNotNone(cv.getPrimitive(rid))
            self.assertIn(rid, cv.view_cache._entries)
            if cv.batch_renderer is not None:
                self.assertIn(only_layer.id, cv.batch_renderer._batches)

            # Cross-layer station->path reference blocks removing stations layer (map enabled)
            blocked = SignalRecorder().connect(w.deleteBlocked)
            w.addStation(1.0, 2.0, name="S1", station_id="S1", layer_id="stations")
            w.addStation(5.0, 2.0, name="S2", station_id="S2", layer_id="stations")
            w.addPath("S1", "S2", path_id="P1", layer_id="paths")
            self.assertIsNone(w.removeLayer("stations"))
            self.assertEqual(blocked.count, 1)
            self.assertIn("S1", cv.document.entities)
            self.assertIn("P1", cv.document.entities)
            self.assertIn("rel:P1", cv.document.relations)
            self.assertIn("S1", cv.view_cache._entries)

            # Even with map extension disabled, removing stations layer must NOT corrupt cross-layer refs
            w.setMapEnabled(False)
            self.assertIsNone(w.removeLayer("stations"))
            self.assertEqual(blocked.count, 2)
            self.assertIn("S1", cv.document.entities)
            self.assertIn("rel:P1", cv.document.relations)

            # Removing paths layer first succeeds, then removing stations layer succeeds
            self.assertIsNotNone(w.removeLayer("paths"))
            self.assertNotIn("P1", cv.document.entities)
            self.assertNotIn("rel:P1", cv.document.relations)
            self.assertIsNotNone(w.removeLayer("stations"))
            self.assertNotIn("S1", cv.document.entities)
        finally:
            w.shutdown()
            w.deleteLater()

    # ---------- 7. Path deletion relation cleanup & cascade lock guard ----------

    def test_path_delete_cleans_relation_and_cascade_respects_lock(self):
        wb = DrawingViewWorkbench()
        try:
            w = wb.drawingWidget
            cv = w.canvas
            conflicts = SignalRecorder().connect(w.constraintConflict)

            # 1. removePrimitives(["p_1"]) removes rel:p_1 so redraw works; undo restores both
            self.assertIn("rel:p_1", cv.document.relations)
            self.assertEqual(w.removePrimitives(["p_1"]), 1)
            self.assertNotIn("p_1", cv.document.entities)
            self.assertNotIn("rel:p_1", cv.document.relations)

            # Undo restores both p_1 and rel:p_1
            self.assertTrue(w.undo())
            self.assertIn("p_1", cv.document.entities)
            self.assertIn("rel:p_1", cv.document.relations)

            # Delete again and redraw same station pair -> must NOT raise duplicate path!
            self.assertEqual(w.removePrimitives(["p_1"]), 1)
            new_pid = w.addPath("st_a01", "st_a02", path_id="p_1_new")
            self.assertEqual(new_pid, "p_1_new")
            self.assertIn("rel:p_1_new", cv.document.relations)

            # 2. Locking paths layer blocks removePrimitives(["st_a01"], cascade=True) atomically
            w.setLayerLocked("paths", True)
            self.assertEqual(w.removePrimitives(["st_a01"], cascade=True), 0)
            self.assertIn("st_a01", cv.document.entities)
            self.assertIn("p_1_new", cv.document.entities)
            self.assertIn("rel:p_1_new", cv.document.relations)
            self.assertGreaterEqual(conflicts.count, 1)
            self.assertEqual(conflicts.events[-1][0].issues[0].code, "CASCADE_TARGET_LOCKED")

            # Unlock paths -> cascade delete succeeds atomically & undo restores both
            w.setLayerLocked("paths", False)
            self.assertEqual(w.removePrimitives(["st_a01"], cascade=True), 2)
            self.assertNotIn("st_a01", cv.document.entities)
            self.assertNotIn("p_1_new", cv.document.entities)
            self.assertNotIn("rel:p_1_new", cv.document.relations)
            self.assertTrue(w.undo())
            self.assertIn("st_a01", cv.document.entities)
            self.assertIn("p_1_new", cv.document.entities)
            self.assertIn("rel:p_1_new", cv.document.relations)
        finally:
            wb.shutdown()
            wb.deleteLater()


if __name__ == "__main__":
    unittest.main()
