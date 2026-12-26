# coding: utf-8
"""Traceable regression suite for DrawingView defects D01–D12.

Originally captured baseline failures in Phase A; switched to assert fixed
target behavior from Phase C onward.
"""
import importlib.util
import unittest
from unittest.mock import patch
import numpy as np

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget

from tests._drawing_helpers import (
    ensure_qapp,
    make_two_station_scene,
    read_color_rgba,
    SignalRecorder,
)

HAS_VISPY = importlib.util.find_spec("vispy") is not None


class _MockCoordinateSystem:
    """Deterministic 2D coordinate system for GL-free testing."""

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
class TestDrawingViewD01ToD12Fixed(unittest.TestCase):
    """Verify all defects D01–D12 are resolved."""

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

    def test_d01_mode_semantics_and_toolbar_default_select(self):
        """D01: explicit DEFAULT remains pan, MOVE picks; DrawingView defaults to MOVE."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from qfluentwidgets.components.vispy.drawing_view import DrawingView

        lm, cs, sm, im, RectangleData, _, StyleData, _, Primitive = self._make_gl_free_stack()
        rect = RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData())
        lm.addPrimitive(Primitive(id=rect.id, data=rect, visual=None))
        sx, sy = cs.worldToScreen(5.0, 5.0)

        im.setMode(InteractionMode.DEFAULT)
        self.assertFalse(im.handleMousePress(sx, sy, button='left').get('handled'))
        im.setMode(InteractionMode.MOVE)
        im.handleMousePress(sx, sy, button='left')
        im.handleMouseRelease(sx, sy, button='left')
        self.assertEqual(sm.getSelectedPrimitives(), [rect.id])

        dv = DrawingView()
        try:
            self.assertEqual(dv.drawingWidget.getInteractionMode(), InteractionMode.MOVE)
        finally:
            dv.shutdown()
            dv.deleteLater()

    def test_d02_ctrl_multiselect_works(self):
        """D02: Ctrl+click toggles second item into selection."""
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
        self.assertEqual(set(sm.getSelectedPrimitives()), {r1.id, r2.id})

    def test_d03_drag_cancel_emits_no_committed_move(self):
        """D03: Drag emits preview only; cancel emits zero committed primitiveMoved."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, RectangleData, _, StyleData, _, Primitive = self._make_gl_free_stack()
        rect = RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData())
        lm.addPrimitive(Primitive(id=rect.id, data=rect, visual=None))
        moved = SignalRecorder().connect(im.primitiveMoved)
        preview = SignalRecorder().connect(im.dragPreviewMoved)

        im.setMode(InteractionMode.MOVE)
        sx, sy = cs.worldToScreen(5.0, 5.0)
        im.handleMousePress(sx, sy, 'left')
        im.handleMouseMove(sx + 85, sy + 15)
        self.assertGreater(preview.count, 0)
        im.cancelCurrentOperation()
        self.assertEqual(moved.count, 0)

    def test_d04_box_select_emits_single_selection_signal(self):
        """D04: Box selecting 2 rects emits selectionChanged exactly once."""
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
        self.assertEqual(rec.count, 1)
        self.assertEqual(len(rec.events[0][0]), 2)

    def test_d05_color_picker_enables_alpha_and_preserves_original(self):
        """D05: ColorPickerButton opens ColorDialog with enableAlpha=True and keeps exact alpha."""
        from qfluentwidgets.components.vispy.drawing_view import ColorPickerButton

        host = QWidget()
        btn = ColorPickerButton((0.0, 0.6, 1.0, 0.3), parent=host)

        class _FakeDlg:
            def __init__(self, color, title, parent=None, enableAlpha=False):
                assert enableAlpha is True
                self.color = QColor(color)

            def exec(self):
                return True

        with patch("qfluentwidgets.components.vispy.drawing_view.ColorDialog", _FakeDlg):
            btn._showColorDialog()
        self.assertAlmostEqual(btn.getColor()[3], 0.3, places=6)
        btn.deleteLater()
        host.deleteLater()

    def test_d06_update_primitive_style_syncs_model_and_visual(self):
        """D06: updatePrimitive(style=...) syncs both model and Visual fill_color."""
        from qfluentwidgets.components.vispy.drawing.data_models import StyleData
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            blue = StyleData(fillColor=(0.0, 0.0, 1.0, 1.0), borderColor=(0.0, 0.0, 1.0, 1.0))
            red = StyleData(fillColor=(1.0, 0.0, 0.0, 1.0), borderColor=(1.0, 0.0, 0.0, 1.0))
            pid = w.addRectangle((0.0, 0.0), (10.0, 10.0), style=blue)
            prim = w.canvas.getPrimitive(pid)
            self.assertTrue(w.updatePrimitive(pid, style=red))
            self.assertEqual(prim.data.style.fillColor, (1.0, 0.0, 0.0, 1.0))
            if prim.visual is not None:
                self.assertEqual(read_color_rgba(prim.visual.fill_color), (1.0, 0.0, 0.0, 1.0))
        finally:
            w.shutdown()
            w.deleteLater()

    def test_d07_create_handles_does_not_spawn_extra_primitives(self):
        """D07: setCreateHandles(True) uses overlay handles, zero orphan PointData."""
        from qfluentwidgets.components.vispy.drawing.data_models import StyleData, RectangleData, CircleData
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            w.setCreateHandles(True)
            rid = w.canvas.addPrimitive(
                RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData(), with_handles=True)
            )
            cid = w.canvas.addPrimitive(
                CircleData(center=(20.0, 20.0), radius=5.0, style=StyleData(), with_handles=True)
            )
            self.assertEqual(len(w.canvas.getAllPrimitives()), 2)
            w.removePrimitive(rid)
            self.assertEqual(len(w.canvas.getAllPrimitives()), 1)
            w.removePrimitive(cid)
            self.assertEqual(len(w.canvas.getAllPrimitives()), 0)
        finally:
            w.shutdown()
            w.deleteLater()

    def test_d08_box_select_skips_locked_layer(self):
        """D08: locked layer blocks pick, boxSelect, and programmatic select."""
        lm, cs, sm, _, RectangleData, _, StyleData, _, Primitive = self._make_gl_free_stack()
        layer = lm.getAllLayers()[0]
        rect = RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData())
        lm.addPrimitive(Primitive(id=rect.id, data=rect, visual=None), layer.id)
        layer.locked = True

        self.assertIsNone(sm.pickPrimitive(5.0, 5.0))
        self.assertEqual(sm.boxSelect(-5.0, -5.0, 15.0, 15.0), [])
        self.assertFalse(sm.selectPrimitive(rect.id))

    def test_d09_hollow_rect_and_diagonal_bbox_miss(self):
        """D09: hollow rectangle interior misses; diagonal bbox empty corner misses."""
        lm, cs, sm, _, RectangleData, LineData, StyleData, _, Primitive = self._make_gl_free_stack()
        hollow_style = StyleData(filled=False, fillColor=(0, 0, 0, 0), showBorder=True, borderWidth=2.0)
        rect = RectangleData(pos=(0.0, 0.0), size=(20.0, 20.0), style=hollow_style)
        lm.addPrimitive(Primitive(id=rect.id, data=rect, visual=None))
        self.assertIsNone(sm.pickPrimitive(10.0, 10.0))

        lm2, cs2, sm2, _, _, LineData2, StyleData2, _, Primitive2 = self._make_gl_free_stack()
        diag = LineData2(points=np.array([[0.0, 0.0], [10.0, 10.0]], dtype=np.float64), style=StyleData2())
        lm2.addPrimitive(Primitive2(id=diag.id, data=diag, visual=None))
        self.assertEqual(sm2.boxSelect(0.0, 8.0, 2.0, 10.0, mode='intersect'), [])

    def test_d10_polygon_close_threshold_uses_logical_pixels(self):
        """D10: polygon does NOT prematurely close at 30 px when threshold is 6 logical px."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, _, _, _, _, _ = self._make_gl_free_stack()
        created = SignalRecorder().connect(im.primitiveCreated)
        im.setMode(InteractionMode.DRAW_POLYGON)
        p0 = cs.worldToScreen(0.0, 0.0)
        p1 = cs.worldToScreen(10.0, 0.0)
        p2 = cs.worldToScreen(5.0, 10.0)
        p3 = cs.worldToScreen(1.5, 0.0)  # 30 px away
        for px, py in (p0, p1, p2, p3):
            im.handleMousePress(px, py, 'left')
            im.handleMouseRelease(px, py, 'left')
        self.assertEqual(created.count, 0)

    def test_d11_interactive_create_and_remove_emit_widget_signals(self):
        """D11: interactive creation and removal both emit widget signals once."""
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            added = SignalRecorder().connect(w.primitiveAdded)
            removed = SignalRecorder().connect(w.primitiveRemoved)
            w.setInteractionMode(InteractionMode.DRAW_RECTANGLE)
            s1 = w.canvas.coordinate_system.worldToScreen(0.0, 0.0)
            s2 = w.canvas.coordinate_system.worldToScreen(10.0, 10.0)
            w.canvas.interaction_manager.handleMousePress(s1[0], s1[1], 'left')
            w.canvas.interaction_manager.handleMouseMove(s2[0], s2[1])
            w.canvas.interaction_manager.handleMouseRelease(s2[0], s2[1], 'left')
            self.assertEqual(added.count, 1)
            rid = added.events[0][0]
            self.assertTrue(w.removePrimitive(rid))
            self.assertEqual(removed.count, 1)
        finally:
            w.shutdown()
            w.deleteLater()

    def test_d12_rect_press_release_without_move_creates_rect(self):
        """D12: press + release with no intermediate Move still creates rectangle using release point."""
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, _, _, _, _, _ = self._make_gl_free_stack()
        created = SignalRecorder().connect(im.primitiveCreated)
        im.setMode(InteractionMode.DRAW_RECTANGLE)
        im.handleMousePress(160, 130, 'left')
        res = im.handleMouseRelease(365, 300, 'left')
        self.assertTrue(res.get('created', False))
        self.assertEqual(created.count, 1)


if __name__ == '__main__':
    unittest.main()
