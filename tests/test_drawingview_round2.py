# coding: utf-8
"""Round-2 review regression tests: GL painter's order, Esc single-layer,
batched 2D rendering, real QTest workbench interactions, conflict buttons,
and legacy host QTest drag.
"""
import importlib.util
import os
import unittest
import numpy as np

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.style_sheet import setTheme
from tests._drawing_helpers import ensure_qapp, SignalRecorder

HAS_VISPY = importlib.util.find_spec("vispy") is not None
IS_OFFSCREEN = os.environ.get("QT_QPA_PLATFORM") == "offscreen"


def _w2s_qpoint(cs, wx: float, wy: float) -> QPoint:
    sx, sy = cs.worldToScreen(wx, wy)
    return QPoint(int(round(sx)), int(round(sy)))


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestDrawingViewRound2Events(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    def test_blocker_b_esc_single_layer_keeps_canvas_visible_on_three_widgets(self):
        from qfluentwidgets import DrawingView, InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        # 1. InteractiveDrawingWidget
        iw = InteractiveDrawingWidget(scale_factor=0.05)
        iw.resize(640, 480)
        iw.show()
        QTest.qWait(40)
        try:
            rid = iw.addRectangle((0.0, 0.0), (5.0, 5.0))
            iw.selectPrimitive(rid)
            iw.setInteractionMode(InteractionMode.DRAW_LINE)
            im = iw.canvas.interaction_manager
            nw = iw.canvas.native_widget
            nw.setFocus()
            im.handleMousePress(100, 100, "left")
            im.handleMousePress(200, 100, "left")
            self.assertEqual(len(im._points), 2)

            QTest.keyClick(nw, Qt.Key_Escape)
            QApplication.processEvents()
            self.assertTrue(nw.isVisible())
            self.assertEqual(iw.getInteractionMode(), InteractionMode.DRAW_LINE)
            self.assertEqual(len(im._points), 0)

            QTest.keyClick(nw, Qt.Key_Escape)
            QApplication.processEvents()
            self.assertTrue(nw.isVisible())
            self.assertEqual(iw.getInteractionMode(), InteractionMode.MOVE)
        finally:
            iw.shutdown(); iw.close(); iw.deleteLater()

        # 2. DrawingView
        dv = DrawingView()
        dv.resize(800, 560)
        dv.show()
        QTest.qWait(40)
        try:
            dv.drawingWidget.setInteractionMode(InteractionMode.DRAW_LINE)
            nw = dv.drawingWidget.canvas.native_widget
            nw.setFocus()
            dv.drawingWidget.canvas.interaction_manager.handleMousePress(100, 100, "left")
            QTest.keyClick(nw, Qt.Key_Escape)
            QApplication.processEvents()
            self.assertTrue(nw.isVisible())
            self.assertEqual(len(dv.drawingWidget.canvas.interaction_manager._points), 0)
            self.assertEqual(dv.drawingWidget.getInteractionMode(), InteractionMode.DRAW_LINE)

            QTest.keyClick(nw, Qt.Key_Escape)
            QApplication.processEvents()
            self.assertTrue(nw.isVisible())
            self.assertEqual(dv.drawingWidget.getInteractionMode(), InteractionMode.MOVE)
        finally:
            dv.shutdown(); dv.close(); dv.deleteLater()

        # 3. DrawingViewWorkbench
        wb = DrawingViewWorkbench()
        wb.resize(1280, 760)
        wb.show()
        QTest.qWait(40)
        try:
            nw = wb.drawingWidget.canvas.native_widget
            nw.setFocus()
            wb.set_tool("line")
            wb.drawingWidget.canvas.interaction_manager.handleMousePress(120, 120, "left")
            QTest.keyClick(nw, Qt.Key_Escape)
            QApplication.processEvents()
            self.assertTrue(nw.isVisible())
            self.assertEqual(wb.current_tool(), "line")
            QTest.keyClick(nw, Qt.Key_Escape)
            QApplication.processEvents()
            self.assertTrue(nw.isVisible())
            self.assertEqual(wb.current_tool(), "select")
        finally:
            wb.shutdown(); wb.close(); wb.deleteLater()

    def test_blocker_c_batched_1000_objects_node_count_and_slice_cancel(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, LineData, StyleData

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            cv = w.canvas
            st = StyleData(fillColor=(0.2, 0.5, 0.9, 0.4), borderColor=(0.1, 0.4, 0.8, 1.0))
            ids = []
            with cv.batch_build():
                for i in range(1000):
                    x, y = float((i % 40) * 3), float((i // 40) * 3)
                    if i % 2 == 0:
                        ids.append(cv.addPrimitive(RectangleData(pos=(x, y), size=(2.0, 1.5), style=st.copy()), record_history=False))
                    else:
                        ids.append(cv.addPrimitive(LineData(points=np.array([[x, y], [x + 2.0, y + 1.0]], dtype=np.float32), style=st.copy()), record_history=False))
            # Batched scene graph must stay tiny (1 fill mesh + <=2 stroke lines + grid), NOT 1,500 visuals!
            self.assertLessEqual(len(cv.view.scene.children), 10)
            selected = ids[:20]
            cv.selection_manager.setSelection(selected)
            orig_pos = w.getPrimitiveSnapshot(ids[0]).pos
            cv._onDragPreviewMoved(selected, 5.0, 3.0)
            cv._onDragCancelled(selected)
            self.assertEqual(w.getPrimitiveSnapshot(ids[0]).pos, orig_pos)
            # Batch mesh vertices restored to original
            batch = list(cv.batch_renderer._batches.values())[0]
            ent_slice = cv.batch_renderer._entries[ids[0]]
            v0, _ = ent_slice.v_slice
            run = batch.runs[ent_slice.run_idx]
            ox, oy = cv.batch_renderer.get_origin()
            self.assertAlmostEqual(float(run.verts_f32[v0, 0]) + ox, orig_pos[0], places=4)
        finally:
            w.shutdown(); w.deleteLater()

    def test_blocker_e_workbench_conflict_buttons_and_rect_anchor(self):
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from qfluentwidgets.components.vispy.drawing.data_models import RectangleData

        wb = DrawingViewWorkbench()
        wb.resize(1280, 760)
        try:
            cv = wb.drawingWidget.canvas
            # Add conflicting station B2 at 2.52m from st_a01
            sa = cv.document.entities["st_a01"].data
            cv.addStation(sa.x + 2.52, sa.y, name="CX", station_id="st_cx", layer_id="stations")
            wb.set_tool("path")
            im = cv.interaction_manager
            cs = cv.coordinate_system
            # Start at st_a01 via real coordinate press
            p_a = cs.worldToScreen(sa.x, sa.y)
            im.handleMousePress(p_a[0], p_a[1], "left")
            # Input 2500 mm @ 0 deg and click apply button
            wb.engUnitCombo.setCurrentText("mm")
            wb.engEdit1.setText("2500")
            wb.engEdit2.setText("0")
            wb.engApplyBtn.click()
            # Conflict buttons shown!
            self.assertFalse(wb.conflictOpt1Btn.isHidden())
            self.assertFalse(wb.conflictOpt2Btn.isHidden())
            # Click Option 1 (keep 2.50m, re-pick): NO path created, conflict cleared, feedback shown
            n_paths_before = len([e for e in cv.document.entities.values() if e.kind == "path"])
            wb.conflictOpt2Btn.click()
            self.assertEqual(len([e for e in cv.document.entities.values() if e.kind == "path"]), n_paths_before)
            self.assertIn("保留约束长度", wb.noticeLabel.text())

            # Re-trigger conflict and click Option 0 (adopt actual distance 2.52m -> creates path + relation!)
            wb.engApplyBtn.click()
            wb.conflictOpt1Btn.click()
            self.assertEqual(len([e for e in cv.document.entities.values() if e.kind == "path"]), n_paths_before + 1)

            # Exact rect input bar anchors at _last_cursor_world (NOT hardcoded 4,4)
            wb.set_tool("rect")
            wb._last_cursor_world = (9.5, 6.5)
            wb.engEdit1.setText("2400")
            wb.engEdit2.setText("1200")
            wb.engApplyBtn.click()
            sel_id = wb.drawingWidget.getSelectedPrimitives()[0]
            r_data = wb.drawingWidget.getPrimitiveSnapshot(sel_id)
            self.assertIsInstance(r_data, RectangleData)
            self.assertEqual(r_data.pos, (9.5, 6.5))
            self.assertAlmostEqual(r_data.size[0], 2.4, places=5)
            self.assertAlmostEqual(r_data.size[1], 1.2, places=5)

            # Layout sanity at 1440x900
            wb.resize(1440, 900)
            QApplication.processEvents()
            self.assertGreaterEqual(wb.toolRail.width(), 72)
            self.assertGreaterEqual(wb.sidePanel.width(), 280)
        finally:
            wb.shutdown(); wb.deleteLater()

    def test_blocker_e_workbench_qtest_flows(self):
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from qfluentwidgets.components.vispy.drawing.data_models import RectangleData

        wb = DrawingViewWorkbench()
        wb.resize(1280, 760)
        wb.show()
        QTest.qWait(80)
        try:
            cv = wb.drawingWidget.canvas
            nw = cv.native_widget
            cs = cv.coordinate_system
            nw.setFocus()

            # 1. Click select zone_a, Shift+click zone_review, Ctrl+click toggle zone_a
            zp = cv.document.entities["zone_a"].data
            zc = cv.document.entities["zone_review"].data
            p_pick = _w2s_qpoint(cs, zp.pos[0] + zp.size[0] * 0.5, zp.pos[1] + zp.size[1] * 0.5)
            p_check = _w2s_qpoint(cs, zc.pos[0] + zc.size[0] * 0.5, zc.pos[1] + zc.size[1] * 0.5)
            QTest.mouseClick(nw, Qt.LeftButton, Qt.NoModifier, p_pick)
            QApplication.processEvents()
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_a"])
            QTest.mouseClick(nw, Qt.LeftButton, Qt.ShiftModifier, p_check)
            QApplication.processEvents()
            self.assertEqual(set(wb.drawingWidget.getSelectedPrimitives()), {"zone_a", "zone_review"})
            QTest.mouseClick(nw, Qt.LeftButton, Qt.ControlModifier, p_pick)
            QApplication.processEvents()
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_review"])

            # 2. Drag move + Esc rollback keeps selection & original position
            orig_pos = wb.drawingWidget.getPrimitiveSnapshot("zone_review").pos
            p_dest = _w2s_qpoint(cs, zc.pos[0] + zc.size[0] * 0.5 + 1.5, zc.pos[1] + zc.size[1] * 0.5)
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p_check)
            QTest.mouseMove(nw, p_dest)
            QTest.keyClick(nw, Qt.Key_Escape)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p_dest)
            QApplication.processEvents()
            self.assertTrue(nw.isVisible())
            self.assertEqual(wb.drawingWidget.getSelectedPrimitives(), ["zone_review"])
            self.assertAlmostEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_review").pos[0], orig_pos[0], places=3)

            # 3. Shortcuts R -> H -> V -> Space temp pan
            QTest.keyClick(wb, Qt.Key_R)
            QApplication.processEvents()
            self.assertEqual(wb.current_tool(), "rect")
            QTest.keyClick(wb, Qt.Key_H)
            QApplication.processEvents()
            self.assertEqual(wb.current_tool(), "pan")
            QTest.keyClick(wb, Qt.Key_V)
            QApplication.processEvents()
            self.assertEqual(wb.current_tool(), "select")

            # 4. Real drag draw rectangle -> auto select -> undo -> redo
            wb.set_tool("rect")
            u0 = cv.document.history_counts()[0]
            ra = _w2s_qpoint(cs, 10.0, 2.0)
            rb = _w2s_qpoint(cs, 12.0, 4.0)
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, ra)
            QTest.mouseMove(nw, rb)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, rb)
            QApplication.processEvents()
            self.assertEqual(cv.document.history_counts()[0], u0 + 1)
            new_id = wb.drawingWidget.getSelectedPrimitives()[0]
            self.assertIsInstance(wb.drawingWidget.getPrimitiveSnapshot(new_id), RectangleData)
            self.assertTrue(wb.drawingWidget.undo())
            self.assertNotIn(new_id, cv.document.entities)
            self.assertTrue(wb.drawingWidget.redo())
            self.assertIn(new_id, cv.document.entities)

            # 5. Box select: left->right partial contain (starts in blank space) vs right->left intersect
            wb.set_tool("select")
            wb.drawingWidget.clearSelection()
            # Drag left->right from blank left-below into part of zone_a: must NOT select zone_a
            bx0 = _w2s_qpoint(cs, zp.pos[0] - 0.5, zp.pos[1] - 0.5)
            bx1 = _w2s_qpoint(cs, zp.pos[0] + 1.5, zp.pos[1] + 1.5)
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, bx0)
            QTest.mouseMove(nw, bx1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, bx1)
            QApplication.processEvents()
            self.assertNotIn("zone_a", wb.drawingWidget.getSelectedPrimitives())
            # Drag right->left from blank right across zone_a edge: MUST intersect-select zone_a
            rx0 = _w2s_qpoint(cs, zp.pos[0] + zp.size[0] + 0.6, zp.pos[1] + 0.5)
            rx1 = _w2s_qpoint(cs, zp.pos[0] + zp.size[0] - 1.0, zp.pos[1] + 2.0)
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, rx0)
            QTest.mouseMove(nw, rx1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, rx1)
            QApplication.processEvents()
            self.assertIn("zone_a", wb.drawingWidget.getSelectedPrimitives())

            # 6. Delete referenced station blocked; reset restores
            wb.drawingWidget.selectPrimitive("st_a01", append=False)
            wb.delete_selected()
            self.assertIn("st_a01", cv.document.entities)
            wb.reset_demo_scene()
            self.assertIn("zone_a", cv.document.entities)
            self.assertNotIn(new_id, cv.document.entities)
        finally:
            wb.shutdown(); wb.close(); wb.deleteLater()

    def test_blocker_e_real_qtest_drag_on_widget_and_persistent_length_conflict(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        w = InteractiveDrawingWidget(scale_factor=0.05)
        w.resize(800, 600)
        w.show()
        QTest.qWait(50)
        try:
            cv = w.canvas
            cv.view.camera.rect = (-2.0, -2.0, 20.0, 15.0)
            cs = cv.coordinate_system
            nw = cv.native_widget
            w.setInteractionMode(InteractionMode.MOVE)
            rid = w.addRectangle((2.0, 2.0), (4.0, 3.0))
            orig = w.getPrimitiveSnapshot(rid).pos

            # Real QTest press -> move -> release drag on native widget
            p0 = _w2s_qpoint(cs, 4.0, 3.5)
            p1 = _w2s_qpoint(cs, 6.0, 5.5)
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            QTest.mouseMove(nw, p1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            QApplication.processEvents()
            moved = w.getPrimitiveSnapshot(rid).pos
            self.assertGreater(moved[0], orig[0] + 1.0)
            self.assertTrue(w.undo())
            self.assertAlmostEqual(w.getPrimitiveSnapshot(rid).pos[0], orig[0], places=3)

            # Conflict 3 via REAL QTest drag on bound station with persistent fixed length
            conflicts = SignalRecorder().connect(w.constraintConflict)
            w.addStation(1.0, 8.0, name="S1", station_id="S1")
            w.addStation(4.0, 8.0, name="S2", station_id="S2")
            w.addPath("S1", "S2", path_id="PS", persistent_fixed_length_m=3.0)
            ps0 = _w2s_qpoint(cs, 4.0, 8.0)
            ps1 = _w2s_qpoint(cs, 6.0, 8.0)
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, ps0)
            QTest.mouseMove(nw, ps1)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, ps1)
            QApplication.processEvents()
            self.assertAlmostEqual(cv.document.entities["S2"].data.x, 4.0, places=4)
            self.assertGreaterEqual(conflicts.count, 1)
        finally:
            w.shutdown(); w.close(); w.deleteLater()

    @unittest.skipIf(IS_OFFSCREEN, "需要原生 OpenGL 上下文")
    def test_round3_interleaved_painter_order_markers_symbol_and_local_origin(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.data_models import (
            ImageData,
            LineData,
            MarkersData,
            RectangleData,
            StyleData,
        )

        def _render_center_rgb(setup_fn):
            w = InteractiveDrawingWidget(scale_factor=0.05)
            w.resize(400, 300)
            w.show()
            QTest.qWait(80)
            try:
                cv = w.canvas
                cv.view.camera.rect = (0.0, -15.0, 20.0, 12.0)
                if getattr(cv, "grid", None) is not None:
                    cv.grid.visible = False
                setup_fn(w, cv)
                img = cv.canvas.render()
                sx, sy = cv.coordinate_system.worldToScreen(8.0, -7.0)
                dpr_x = img.shape[1] / max(1.0, float(cv.canvas.size[0]))
                dpr_y = img.shape[0] / max(1.0, float(cv.canvas.size[1]))
                return img[int(round(sy * dpr_y)), int(round(sx * dpr_x)), :3].astype(int), img
            finally:
                w.shutdown(); w.close(); w.deleteLater()

        # 1a. Opaque line -> rect: rect covers line (center = red)
        rgb_lr, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(LineData(points=np.array([[1, -7], [15, -7]], dtype=np.float64), style=StyleData(lineWidth=14.0, lineColor=(0, 0, 1, 1)))),
            cv.addPrimitive(RectangleData(pos=(5, -10), size=(6, 6), style=StyleData(filled=True, fillColor=(1, 0, 0, 1), showBorder=False))),
        ))
        self.assertGreater(rgb_lr[0], 200)
        self.assertLess(rgb_lr[2], 40)

        # 1b. Opaque rect -> line: line covers rect (center = blue)
        rgb_rl, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(RectangleData(pos=(5, -10), size=(6, 6), style=StyleData(filled=True, fillColor=(1, 0, 0, 1), showBorder=False))),
            cv.addPrimitive(LineData(points=np.array([[1, -7], [15, -7]], dtype=np.float64), style=StyleData(lineWidth=14.0, lineColor=(0, 0, 1, 1)))),
        ))
        self.assertGreater(rgb_rl[2], 200)
        self.assertLess(rgb_rl[0], 40)

        # 1c. Translucent line (0.6 blue) vs rect (0.5 red): order changes blended RGB predictably
        rgb_tlr, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(LineData(points=np.array([[1, -7], [15, -7]], dtype=np.float64), style=StyleData(lineWidth=14.0, lineColor=(0, 0, 1, 0.6)))),
            cv.addPrimitive(RectangleData(pos=(5, -10), size=(6, 6), style=StyleData(filled=True, fillColor=(1, 0, 0, 0.5), showBorder=False))),
        ))
        rgb_trl, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(RectangleData(pos=(5, -10), size=(6, 6), style=StyleData(filled=True, fillColor=(1, 0, 0, 0.5), showBorder=False))),
            cv.addPrimitive(LineData(points=np.array([[1, -7], [15, -7]], dtype=np.float64), style=StyleData(lineWidth=14.0, lineColor=(0, 0, 1, 0.6)))),
        ))
        self.assertNotEqual(tuple(rgb_tlr), tuple(rgb_trl))
        # Red on top -> higher R than blue on top; blue on top -> higher B than red on top
        self.assertGreater(rgb_tlr[0], rgb_trl[0])
        self.assertGreater(rgb_trl[2], rgb_tlr[2])

        # 1d. Different line widths: wide blue (20px) -> thin red (6px) vs reversed
        rgb_wt, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(LineData(points=np.array([[1, -7], [15, -7]], dtype=np.float64), style=StyleData(lineWidth=20.0, lineColor=(0, 0, 1, 1)))),
            cv.addPrimitive(LineData(points=np.array([[1, -7], [15, -7]], dtype=np.float64), style=StyleData(lineWidth=6.0, lineColor=(1, 0, 0, 1)))),
        ))
        rgb_tw, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(LineData(points=np.array([[1, -7], [15, -7]], dtype=np.float64), style=StyleData(lineWidth=6.0, lineColor=(1, 0, 0, 1)))),
            cv.addPrimitive(LineData(points=np.array([[1, -7], [15, -7]], dtype=np.float64), style=StyleData(lineWidth=20.0, lineColor=(0, 0, 1, 1)))),
        ))
        self.assertGreater(rgb_wt[0], 200)
        self.assertGreater(rgb_tw[2], 200)

        # 1e. Marker vs rect overlap
        rgb_mr, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(MarkersData(positions=np.array([[8.0, -7.0]], dtype=np.float64), sizes=np.array([50.0]), symbol="s", style=StyleData(fillColor=(0, 0, 1, 1), showBorder=False))),
            cv.addPrimitive(RectangleData(pos=(5, -10), size=(6, 6), style=StyleData(filled=True, fillColor=(1, 0, 0, 1), showBorder=False))),
        ))
        rgb_rm, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(RectangleData(pos=(5, -10), size=(6, 6), style=StyleData(filled=True, fillColor=(1, 0, 0, 1), showBorder=False))),
            cv.addPrimitive(MarkersData(positions=np.array([[8.0, -7.0]], dtype=np.float64), sizes=np.array([50.0]), symbol="s", style=StyleData(fillColor=(0, 0, 1, 1), showBorder=False))),
        ))
        self.assertGreater(rgb_mr[0], 200)
        self.assertGreater(rgb_rm[2], 200)

        # 1f. Same-layer Image vs rect overlap
        green_img = np.zeros((10, 10, 4), dtype=np.uint8)
        green_img[..., 1] = 255
        green_img[..., 3] = 255
        rgb_ir, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(ImageData(data=green_img, pos=(3.0, -12.0))),
            cv.addPrimitive(RectangleData(pos=(5, -10), size=(6, 6), style=StyleData(filled=True, fillColor=(1, 0, 0, 1), showBorder=False))),
        ))
        rgb_ri, _ = _render_center_rgb(lambda w, cv: (
            cv.addPrimitive(RectangleData(pos=(5, -10), size=(6, 6), style=StyleData(filled=True, fillColor=(1, 0, 0, 1), showBorder=False))),
            cv.addPrimitive(ImageData(data=green_img, pos=(3.0, -12.0))),
        ))
        self.assertGreater(rgb_ir[0], 200)
        self.assertGreater(rgb_ri[1], 200)

        # 2. MarkersData.symbol ('o', 's', '^', 'd') produces distinct rendered shapes
        sym_counts = {}
        for sym in ("o", "s", "^", "d"):
            _, img = _render_center_rgb(lambda w, cv, s=sym: (
                cv.addPrimitive(MarkersData(
                    positions=np.array([[10.0, -7.0]], dtype=np.float64),
                    sizes=np.array([60.0]),
                    symbol=s,
                    style=StyleData(fillColor=(1, 0, 0, 1), showBorder=False),
                )),
            ))
            sym_counts[sym] = int(((img[..., 0] > 200) & (img[..., 1] < 50) & (img[..., 2] < 50)).sum())
        self.assertGreater(sym_counts["s"], sym_counts["o"])
        self.assertGreater(sym_counts["o"], sym_counts["^"])
        self.assertGreater(sym_counts["d"], 500)
        self.assertEqual(len(set(sym_counts.values())), 4, f"Expected 4 distinct marker pixel counts, got {sym_counts}")

        # 3. Local rendering origin at 1e6 keeps 0.02 m square visible, pickable & draggable in float64
        w = InteractiveDrawingWidget(scale_factor=0.05)
        w.resize(400, 400)
        w.show()
        QTest.qWait(80)
        try:
            cv = w.canvas
            ox, oy = 1_000_000.0, 2_000_000.0
            cv.setWorldViewRect(ox - 1.0, oy - 1.0, 2.0, 2.0)
            self.assertEqual(cv.getRenderOrigin(), (ox, oy))
            rid = cv.addPrimitive(RectangleData(
                pos=(ox + 0.01, oy + 0.02),
                size=(0.04, 0.04),
                style=StyleData(filled=True, fillColor=(1, 0, 0, 1), showBorder=False),
            ))
            img = cv.canvas.render()
            red_px = int(((img[..., 0] > 200) & (img[..., 1] < 50) & (img[..., 2] < 50)).sum())
            self.assertGreater(red_px, 20)
            sx, sy = cv.coordinate_system.worldToScreen(ox + 0.03, oy + 0.04)
            wx, wy = cv.coordinate_system.screenToWorld(sx, sy)
            self.assertAlmostEqual(wx, ox + 0.03, places=9)
            self.assertAlmostEqual(wy, oy + 0.04, places=9)
            self.assertEqual(cv.selection_manager.pickPrimitive(wx, wy), rid)
            cv._onPrimitiveMoved([rid], 0.05, 0.03)
            snap = w.getPrimitiveSnapshot(rid)
            self.assertAlmostEqual(snap.pos[0], ox + 0.06, places=9)
            self.assertAlmostEqual(snap.pos[1], oy + 0.05, places=9)
        finally:
            w.shutdown(); w.close(); w.deleteLater()

    @unittest.skipIf(IS_OFFSCREEN, "需要原生 OpenGL 上下文")
    def test_blocker_a_native_gl_painter_order_and_dark_floor(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.data_models import StyleData
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        w = InteractiveDrawingWidget(scale_factor=0.05)
        w.resize(640, 480)
        w.show()
        QTest.qWait(120)
        try:
            w.canvas.view.camera.rect = (0, -18, 16, 12)
            w.addRectangle((1, -15), (10, 8), style=StyleData(fillColor=(0.0, 0.0, 1.0, 1.0), borderColor=(0.0, 0.0, 1.0, 1.0)))
            w.addRectangle((4, -11), (4, 3), style=StyleData(fillColor=(1.0, 0.0, 0.0, 1.0), borderColor=(1.0, 0.0, 0.0, 1.0)))
            img = w.canvas.canvas.render()
            red_px = int(((img[..., 0] > 200) & (img[..., 1] < 50) & (img[..., 2] < 50)).sum())
            blue_px = int(((img[..., 2] > 200) & (img[..., 0] < 50) & (img[..., 1] < 50)).sum())
            self.assertGreater(red_px, 500)
            self.assertGreater(blue_px, 500)
        finally:
            w.shutdown(); w.close(); w.deleteLater()

        wb = DrawingViewWorkbench()
        wb.resize(1280, 760)
        setTheme(Theme.DARK)
        wb.show()
        QTest.qWait(160)
        try:
            gl_img = wb.drawingWidget.canvas.canvas.render()
            unique_colors = len(np.unique(gl_img[..., :3].reshape(-1, 3), axis=0))
            self.assertGreaterEqual(unique_colors, 12)
            h, wd, _ = gl_img.shape
            floor_px = gl_img[int(h * 0.55), int(wd * 0.35), :3]
            self.assertLess(int(floor_px.mean()), 70)
        finally:
            setTheme(Theme.LIGHT)
            wb.shutdown(); wb.close(); wb.deleteLater()


if __name__ == "__main__":
    unittest.main()
