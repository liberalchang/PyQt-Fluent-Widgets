# coding: utf-8
"""Baseline regression suite for DrawingView defects D01–D12 (Phase A).

At Phase A baseline, these tests reproduce and assert the existing defects so
every issue is independently traceable before refactoring. In Phases B and C
the assertions switch to verify the fixed target behavior.
"""
import importlib.util
import unittest
import numpy as np

from PySide6.QtCore import Qt

from tests._drawing_helpers import (
    ensure_qapp,
    make_two_station_scene,
    read_color_rgba,
    SignalRecorder,
)

HAS_VISPY = importlib.util.find_spec("vispy") is not None


class _MockCoordinateSystem:
    """Deterministic 2D coordinate system for GL-free baseline testing."""

    def __init__(self, scale_factor: float = 0.05, width: int = 1020, height: int = 590):
        self.scale_factor = scale_factor
        self.width = width
        self.height = height

    def screenToWorld(self, x: float, y: float):
        wx = (x - self.width / 2.0) * self.scale_factor
        wy = (self.height / 2.0 - y) * self.scale_factor
        return (wx, wy)

    def worldToScreen(self, wx: float, wy: float):
        sx = wx / self.scale_factor + self.width / 2.0
        sy = self.height / 2.0 - wy / self.scale_factor
        return (sx, sy)

    def distanceScreenToWorld(self, screen_distance: float) -> float:
        return screen_distance * self.scale_factor

    def distanceWorldToScreen(self, world_distance: float) -> float:
        return world_distance / self.scale_factor


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestDrawingViewBaselineD01ToD12(unittest.TestCase):
    """Phase A: reproduce D01–D12 against the current implementation."""

    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    def _make_gl_free_stack(self):
        from qfluentwidgets.components.vispy.drawing.layer_manager import LayerManager, Primitive
        from qfluentwidgets.components.vispy.drawing.selection_manager import SelectionManager
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionManager
        from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, LineData, StyleData, MarkersData

        lm = LayerManager()
        cs = _MockCoordinateSystem(scale_factor=0.05)
        sm = SelectionManager(lm, cs, parent_view=None)
        im = InteractionManager(cs, sm)
        return lm, cs, sm, im, RectangleData, LineData, StyleData, MarkersData, Primitive

    def test_synthetic_two_station_fixture_contract(self):
        scene = make_two_station_scene()
        self.assertEqual(scene["unit"], "m")
        a, b = scene["stations"]
        dist = float(np.hypot(b["x"] - a["x"], b["y"] - a["y"]))
        self.assertAlmostEqual(dist, scene["expected_path_length_m"], places=6)

    def test_d01_default_vs_move_mode_selection_baseline(self):
        """D01: DEFAULT does not pick objects; MOVE handles picking."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, RectangleData, _, StyleData, _, Primitive = self._make_gl_free_stack()
        rect = RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData())
        lm.addPrimitive(Primitive(id=rect.id, data=rect, visual=None))
        sx, sy = cs.worldToScreen(5.0, 5.0)

        im.setMode(InteractionMode.DEFAULT)
        r_default = im.handleMousePress(sx, sy, button='left')
        self.assertFalse(r_default.get('handled'))
        self.assertEqual(len(sm.getSelectedPrimitives()), 0)

        im.setMode(InteractionMode.MOVE)
        r_move = im.handleMousePress(sx, sy, button='left')
        self.assertTrue(r_move.get('handled'))
        self.assertEqual(sm.getSelectedPrimitives(), [rect.id])

    def test_d02_ctrl_multiselect_and_box_append_baseline(self):
        """D02: Ctrl+click replaces selection because hit branch ignores modifiers."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, RectangleData, _, StyleData, _, Primitive = self._make_gl_free_stack()
        r1 = RectangleData(pos=(-10.0, 0.0), size=(6.0, 6.0), style=StyleData())
        r2 = RectangleData(pos=(4.0, 0.0), size=(6.0, 6.0), style=StyleData())
        lm.addPrimitive(Primitive(id=r1.id, data=r1, visual=None))
        lm.addPrimitive(Primitive(id=r2.id, data=r2, visual=None))

        im.setMode(InteractionMode.MOVE)
        sx1, sy1 = cs.worldToScreen(-7.0, 3.0)
        sx2, sy2 = cs.worldToScreen(7.0, 3.0)
        im.handleMousePress(sx1, sy1, 'left')
        im.handleMouseRelease(sx1, sy1, 'left')
        im.handleMousePress(sx2, sy2, 'left', modifiers={'control'})
        im.handleMouseRelease(sx2, sy2, 'left')
        # Baseline defect: still only 1 selected
        self.assertEqual(len(sm.getSelectedPrimitives()), 1)

    def test_d03_drag_cancel_leaves_moved_deltas_baseline(self):
        """D03: Drag emits incremental primitiveMoved before cancel; cancel does not revert."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, RectangleData, _, StyleData, _, Primitive = self._make_gl_free_stack()
        rect = RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData())
        lm.addPrimitive(Primitive(id=rect.id, data=rect, visual=None))
        moved = SignalRecorder().connect(im.primitiveMoved)

        im.setMode(InteractionMode.MOVE)
        sx, sy = cs.worldToScreen(5.0, 5.0)
        im.handleMousePress(sx, sy, 'left')
        im.handleMouseMove(sx + 85, sy + 15)
        im.cancelCurrentOperation()
        # Baseline defect: primitiveMoved already fired during drag
        self.assertGreater(moved.count, 0)

    def test_d04_box_select_emits_multiple_signals_baseline(self):
        """D04: Box selecting 2 rects emits selectionChanged multiple times (0,0,1,2)."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, RectangleData, _, StyleData, _, Primitive = self._make_gl_free_stack()
        r1 = RectangleData(pos=(-10.0, -5.0), size=(6.0, 6.0), style=StyleData())
        r2 = RectangleData(pos=(4.0, -5.0), size=(6.0, 6.0), style=StyleData())
        lm.addPrimitive(Primitive(id=r1.id, data=r1, visual=None))
        lm.addPrimitive(Primitive(id=r2.id, data=r2, visual=None))

        rec = SignalRecorder().connect(sm.selectionChanged)
        im.setMode(InteractionMode.MOVE)
        s1 = cs.worldToScreen(-20.0, 15.0)
        s2 = cs.worldToScreen(20.0, -15.0)
        im.handleMousePress(s1[0], s1[1], 'left')
        im.handleMouseMove(s2[0], s2[1])
        im.handleMouseRelease(s2[0], s2[1], 'left')
        counts = [len(e[0]) for e in rec.events]
        # Baseline defect: more than 1 signal emitted
        self.assertGreater(len(counts), 1)

    def test_d05_color_dialog_drops_alpha_baseline(self):
        """D05: ColorDialog created without enableAlpha forces alpha to 255."""
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QWidget
        from qfluentwidgets.components.dialog_box.color_dialog import ColorDialog

        host = QWidget()
        src = QColor.fromRgbF(0.0, 0.6, 1.0, 0.3)
        dlg = ColorDialog(src, "选择颜色", host)
        self.assertEqual(dlg.color.alpha(), 255)
        dlg.deleteLater()
        host.deleteLater()

    def test_d06_update_primitive_style_kwarg_mismatch_baseline(self):
        """D06: updatePrimitive(style=...) updates model but StyledRectangleEntry ignores 'style'."""
        from qfluentwidgets.components.vispy.drawing.data_models import StyleData
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            blue = StyleData(fillColor=(0.0, 0.0, 1.0, 1.0), borderColor=(0.0, 0.0, 1.0, 1.0))
            red = StyleData(fillColor=(1.0, 0.0, 0.0, 1.0), borderColor=(1.0, 0.0, 0.0, 1.0))
            pid = w.addRectangle((0.0, 0.0), (10.0, 10.0), style=blue)
            prim = w.canvas.getPrimitive(pid)
            ok = w.updatePrimitive(pid, style=red)
            self.assertTrue(ok)
            self.assertEqual(prim.data.style.fillColor, (1.0, 0.0, 0.0, 1.0))
            if prim.visual is not None:
                # Baseline defect: visual still blue
                self.assertEqual(read_color_rgba(prim.visual.fill_color), (0.0, 0.0, 1.0, 1.0))
        finally:
            w.deleteLater()

    def test_d07_create_handles_spawns_orphan_points_and_circle_error_baseline(self):
        """D07: setCreateHandles(True) creates 4 extra point primitives for a rectangle."""
        from qfluentwidgets.components.vispy.drawing.data_models import StyleData
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            w.setCreateHandles(True)
            from qfluentwidgets.components.vispy.drawing.data_models import RectangleData
            rid = w.canvas.addPrimitive(
                RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData(), with_handles=True)
            )
            # Baseline defect: 1 rect + 4 handle point primitives = 5
            self.assertEqual(len(w.canvas.getAllPrimitives()), 5)
            w.removePrimitive(rid)
            self.assertEqual(len(w.canvas.getAllPrimitives()), 4)
        finally:
            w.deleteLater()

    def test_d08_box_select_ignores_locked_layer_baseline(self):
        """D08: pickPrimitive skips locked layers, but boxSelect still selects them."""
        lm, cs, sm, _, RectangleData, _, StyleData, _, Primitive = self._make_gl_free_stack()
        layer = lm.getAllLayers()[0]
        rect = RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData())
        lm.addPrimitive(Primitive(id=rect.id, data=rect, visual=None), layer.id)
        layer.locked = True

        self.assertIsNone(sm.pickPrimitive(5.0, 5.0))
        selected = sm.boxSelect(-5.0, -5.0, 15.0, 15.0)
        # Baseline defect: locked layer object still selected
        self.assertEqual(selected, [rect.id])

    def test_d09_hollow_rect_and_diagonal_bbox_hit_baseline(self):
        """D09: hollow rectangle interior hits, and boxSelect hits diagonal line bbox corner."""
        lm, cs, sm, _, RectangleData, LineData, StyleData, _, Primitive = self._make_gl_free_stack()
        hollow_style = StyleData(filled=False, fillColor=(0, 0, 0, 0), showBorder=True, borderWidth=2.0)
        rect = RectangleData(pos=(0.0, 0.0), size=(20.0, 20.0), style=hollow_style)
        lm.addPrimitive(Primitive(id=rect.id, data=rect, visual=None))
        # Baseline defect: interior hits even though not filled
        self.assertEqual(sm.pickPrimitive(10.0, 10.0), rect.id)

        lm2, cs2, sm2, _, _, LineData2, StyleData2, _, Primitive2 = self._make_gl_free_stack()
        diag = LineData2(points=np.array([[0.0, 0.0], [10.0, 10.0]], dtype=np.float32), style=StyleData2())
        lm2.addPrimitive(Primitive2(id=diag.id, data=diag, visual=None))
        # Corner box (0..2, 8..10) does not touch diagonal line at all
        hits = sm2.boxSelect(0.0, 8.0, 2.0, 10.0)
        self.assertEqual(hits, [diag.id])

    def test_d10_polygon_close_threshold_uses_world_units_baseline(self):
        """D10: polygon closes at <2.0 world units (40 px at scale=0.05)."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, _, _, _, _, _ = self._make_gl_free_stack()
        created = SignalRecorder().connect(im.primitiveCreated)
        im.setMode(InteractionMode.DRAW_POLYGON)
        p0 = cs.worldToScreen(0.0, 0.0)
        p1 = cs.worldToScreen(10.0, 0.0)
        p2 = cs.worldToScreen(5.0, 10.0)
        p3 = cs.worldToScreen(1.5, 0.0)  # 30 px from p0, 1.5 world units < 2.0
        for px, py in (p0, p1, p2, p3):
            im.handleMousePress(px, py, 'left')
            im.handleMouseRelease(px, py, 'left')
        # Baseline defect: closes prematurely at 30 px
        self.assertEqual(created.count, 1)

    def test_d11_interactive_create_skips_widget_primitive_added_baseline(self):
        """D11: _onPrimitiveCreated on InteractiveDrawingWidget is a no-op."""
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            added = SignalRecorder().connect(w.primitiveAdded)
            w.setInteractionMode(InteractionMode.DRAW_RECTANGLE)
            s1 = w.canvas.coordinate_system.worldToScreen(0.0, 0.0)
            s2 = w.canvas.coordinate_system.worldToScreen(10.0, 10.0)
            w.canvas.interaction_manager.handleMousePress(s1[0], s1[1], 'left')
            w.canvas.interaction_manager.handleMouseMove(s2[0], s2[1])
            w.canvas.interaction_manager.handleMouseRelease(s2[0], s2[1], 'left')
            self.assertEqual(len(w.canvas.getAllPrimitives()), 1)
            # Baseline defect: primitiveAdded never emitted
            self.assertEqual(added.count, 0)
        finally:
            w.deleteLater()

    def test_d12_rect_press_release_without_move_creates_nothing_baseline(self):
        """D12: press + release with no Move leaves _current_pos at press point."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, _, _, _, _, _ = self._make_gl_free_stack()
        created = SignalRecorder().connect(im.primitiveCreated)
        im.setMode(InteractionMode.DRAW_RECTANGLE)
        im.handleMousePress(160, 130, 'left')
        res = im.handleMouseRelease(365, 300, 'left')
        # Baseline defect: fails to create rectangle
        self.assertFalse(res.get('created', False))
        self.assertEqual(created.count, 0)


if __name__ == '__main__':
    unittest.main()
