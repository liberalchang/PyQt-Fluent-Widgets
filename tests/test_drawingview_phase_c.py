# coding: utf-8
"""Phase C tests: verify D01–D12 are fixed plus state-machine, hit-testing, and handle editing."""
import importlib.util
import unittest
import numpy as np

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from tests._drawing_helpers import ensure_qapp, read_color_rgba, SignalRecorder

HAS_VISPY = importlib.util.find_spec("vispy") is not None


class _MockCS:
    def __init__(self, scale_factor: float = 0.05, width: int = 1020, height: int = 590):
        self.scale_factor = scale_factor
        self.width = width
        self.height = height

    def screenToWorld(self, x: float, y: float):
        return ((x - self.width / 2.0) * self.scale_factor, (self.height / 2.0 - y) * self.scale_factor)

    def worldToScreen(self, wx: float, wy: float):
        return (wx / self.scale_factor + self.width / 2.0, self.height / 2.0 - wy / self.scale_factor)

    def distanceScreenToWorld(self, d: float) -> float:
        return d * self.scale_factor

    def distanceWorldToScreen(self, d: float) -> float:
        return d / self.scale_factor


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestPhaseCAllDefectsFixed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    def _stack(self, scale=0.05):
        from qfluentwidgets.components.vispy.drawing.layer_manager import LayerManager, Primitive
        from qfluentwidgets.components.vispy.drawing.selection_manager import SelectionManager
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionManager

        lm = LayerManager()
        cs = _MockCS(scale_factor=scale)
        sm = SelectionManager(lm, cs, parent_view=None)
        im = InteractionManager(cs, sm)
        return lm, cs, sm, im, Primitive

    def test_d01_drawing_view_default_select_and_legacy_opt_in(self):
        from qfluentwidgets.components.vispy.drawing_view import DrawingView
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        dv_modern = DrawingView()
        dv_legacy = DrawingView(legacy_defaults=True)
        try:
            self.assertEqual(dv_modern.drawingWidget.getInteractionMode(), InteractionMode.MOVE)
            self.assertEqual(dv_legacy.drawingWidget.getInteractionMode(), InteractionMode.DEFAULT)
        finally:
            dv_modern.shutdown()
            dv_modern.deleteLater()
            dv_legacy.shutdown()
            dv_legacy.deleteLater()

    def test_d02_ctrl_shift_modifiers_and_ctrl_precedence(self):
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, StyleData

        lm, cs, sm, im, Primitive = self._stack()
        r1 = RectangleData(pos=(-10.0, 0.0), size=(6.0, 6.0), style=StyleData())
        r2 = RectangleData(pos=(4.0, 0.0), size=(6.0, 6.0), style=StyleData())
        lm.addPrimitive(Primitive(id=r1.id, data=r1, visual=None))
        lm.addPrimitive(Primitive(id=r2.id, data=r2, visual=None))

        im.setMode(InteractionMode.MOVE)
        s1 = cs.worldToScreen(-7.0, 3.0)
        s2 = cs.worldToScreen(7.0, 3.0)
        blank = cs.worldToScreen(-30.0, -20.0)

        im.handleMousePress(s1[0], s1[1], 'left')
        im.handleMouseRelease(s1[0], s1[1], 'left')
        self.assertEqual(sm.getSelectedPrimitives(), [r1.id])

        # Shift adds r2
        im.handleMousePress(s2[0], s2[1], 'left', modifiers={'Shift'})
        im.handleMouseRelease(s2[0], s2[1], 'left')
        self.assertEqual(set(sm.getSelectedPrimitives()), {r1.id, r2.id})

        # Blank Shift click preserves selection
        im.handleMousePress(blank[0], blank[1], 'left', modifiers={'shift'})
        im.handleMouseRelease(blank[0], blank[1], 'left')
        self.assertEqual(set(sm.getSelectedPrimitives()), {r1.id, r2.id})

        # Ctrl+Shift together: Ctrl wins (toggles r2 OFF)
        im.handleMousePress(s2[0], s2[1], 'left', modifiers={'control', 'shift'})
        im.handleMouseRelease(s2[0], s2[1], 'left')
        self.assertEqual(sm.getSelectedPrimitives(), [r1.id])

    def test_d03_d04_drag_cancel_and_single_selection_signal_box_select(self):
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, StyleData

        lm, cs, sm, im, Primitive = self._stack()
        r1 = RectangleData(pos=(-10.0, -3.0), size=(6.0, 6.0), style=StyleData())
        r2 = RectangleData(pos=(4.0, -3.0), size=(6.0, 6.0), style=StyleData())
        lm.addPrimitive(Primitive(id=r1.id, data=r1, visual=None))
        lm.addPrimitive(Primitive(id=r2.id, data=r2, visual=None))

        sel_rec = SignalRecorder().connect(sm.selectionChanged)
        move_rec = SignalRecorder().connect(im.primitiveMoved)
        im.setMode(InteractionMode.MOVE)

        # Left -> Right box select (contain)
        s1 = cs.worldToScreen(-20.0, 10.0)
        s2 = cs.worldToScreen(20.0, -10.0)
        im.handleMousePress(s1[0], s1[1], 'left')
        im.handleMouseMove(s2[0], s2[1])
        im.handleMouseRelease(s2[0], s2[1], 'left')
        self.assertEqual(sel_rec.count, 1)  # D04: EXACTLY ONCE
        self.assertEqual(set(sm.getSelectedPrimitives()), {r1.id, r2.id})

        # Drag multi-selection -> Esc cancels without committing move & keeps multi-selection
        c1 = cs.worldToScreen(-7.0, 0.0)
        im.handleMousePress(c1[0], c1[1], 'left')
        im.handleMouseMove(c1[0] + 60, c1[1] + 20)
        self.assertEqual(set(sm.getSelectedPrimitives()), {r1.id, r2.id})
        self.assertTrue(im.handleEscape())
        im.handleMouseRelease(c1[0] + 60, c1[1] + 20, 'left')
        self.assertEqual(move_rec.count, 0)
        self.assertEqual(set(sm.getSelectedPrimitives()), {r1.id, r2.id})

        # Second Esc clears selection
        self.assertTrue(im.handleEscape())
        self.assertEqual(sm.getSelectedPrimitives(), [])
        # Third Esc hands off to host
        self.assertFalse(im.handleEscape())

    def test_d08_locked_and_hidden_layer_filter_everything(self):
        from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, StyleData

        lm, cs, sm, _, Primitive = self._stack()
        layer = lm.getAllLayers()[0]
        rect = RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData())
        lm.addPrimitive(Primitive(id=rect.id, data=rect, visual=None), layer.id)

        layer.locked = True
        self.assertIsNone(sm.pickPrimitive(5.0, 5.0))
        self.assertEqual(sm.boxSelect(-5.0, -5.0, 15.0, 15.0), [])
        self.assertFalse(sm.selectPrimitive(rect.id))

        layer.locked = False
        self.assertTrue(sm.selectPrimitive(rect.id))
        layer.visible = False
        sm.trimSelection()
        self.assertEqual(sm.getSelectedPrimitives(), [])

    def test_d09_exact_hit_hollow_rect_concave_poly_and_direction_box(self):
        from qfluentwidgets.components.vispy.drawing.data_models import (
            RectangleData, LineData, PolygonData, StyleData,
        )

        lm, cs, sm, _, Primitive = self._stack()
        hollow = RectangleData(
            pos=(0.0, 0.0),
            size=(20.0, 20.0),
            style=StyleData(filled=False, fillColor=(0, 0, 0, 0), showBorder=True, borderWidth=2.0),
        )
        diag = LineData(points=np.array([[30.0, 0.0], [40.0, 10.0]], dtype=np.float64), style=StyleData())
        # U-shaped concave polygon
        u_poly = PolygonData(
            vertices=np.array([
                [50.0, 0.0], [60.0, 0.0], [60.0, 10.0], [57.0, 10.0],
                [57.0, 3.0], [53.0, 3.0], [53.0, 10.0], [50.0, 10.0],
            ], dtype=np.float64),
            style=StyleData(filled=True, fillColor=(0.2, 0.5, 0.9, 0.8)),
        )
        lm.addPrimitive(Primitive(id=hollow.id, data=hollow, visual=None))
        lm.addPrimitive(Primitive(id=diag.id, data=diag, visual=None))
        lm.addPrimitive(Primitive(id=u_poly.id, data=u_poly, visual=None))

        # Hollow rect interior misses; edge hits
        self.assertIsNone(sm.pickPrimitive(10.0, 10.0))
        self.assertEqual(sm.pickPrimitive(0.0, 10.0), hollow.id)

        # U-polygon notch misses; leg hits
        self.assertIsNone(sm.pickPrimitive(55.0, 7.0))
        self.assertEqual(sm.pickPrimitive(51.5, 7.0), u_poly.id)

        # Empty corner of diagonal bbox does NOT intersect diagonal line
        self.assertEqual(sm.boxSelect(30.0, 8.0, 32.0, 10.0, mode='intersect'), [])
        # Crossing middle of diagonal hits in intersect mode, misses in contain mode
        self.assertEqual(sm.boxSelect(34.0, 4.0, 36.0, 6.0, mode='intersect'), [diag.id])
        self.assertEqual(sm.boxSelect(34.0, 4.0, 36.0, 6.0, mode='contain'), [])
        self.assertEqual(sm.boxSelect(29.0, -1.0, 41.0, 11.0, mode='contain'), [diag.id])

    def test_d10_polygon_close_radius_uses_logical_pixels(self):
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, _ = self._stack(scale=0.05)
        created = SignalRecorder().connect(im.primitiveCreated)
        im.setMode(InteractionMode.DRAW_POLYGON)
        p0 = cs.worldToScreen(0.0, 0.0)
        p1 = cs.worldToScreen(10.0, 0.0)
        p2 = cs.worldToScreen(5.0, 10.0)
        p_far = cs.worldToScreen(1.5, 0.0)  # 30 px away -> MUST NOT close!
        for px, py in (p0, p1, p2, p_far):
            im.handleMousePress(px, py, 'left')
            im.handleMouseRelease(px, py, 'left')
        self.assertEqual(created.count, 0)

        # Within 6 logical px (e.g. 4 px) -> MUST close!
        im.handleMousePress(p0[0] + 4.0, p0[1], 'left')
        im.handleMouseRelease(p0[0] + 4.0, p0[1], 'left')
        self.assertEqual(created.count, 1)

    def test_double_click_finish_no_duplicate_and_backspace(self):
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        lm, cs, sm, im, _ = self._stack()
        created = SignalRecorder().connect(im.primitiveCreated)
        im.setMode(InteractionMode.DRAW_LINE)
        p1 = cs.worldToScreen(0.0, 0.0)
        p2 = cs.worldToScreen(10.0, 0.0)
        p3 = cs.worldToScreen(20.0, 5.0)
        for px, py in (p1, p2, p3):
            im.handleMousePress(px, py, 'left')
            im.handleMouseRelease(px, py, 'left')
        self.assertTrue(im.handleBackspace())
        # Second click of double-click at p2
        im.handleMousePress(p2[0], p2[1], 'left')
        im.handleDoubleClick(p2[0], p2[1])
        self.assertEqual(created.count, 1)
        line_data = created.events[0][0]
        self.assertEqual(len(line_data.points), 2)

    def test_alt_cycle_pick_and_handle_drag_rect(self):
        from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, StyleData
        from qfluentwidgets.components.vispy.drawing.geometry import extract_edit_handles, apply_handle_drag

        lm, cs, sm, im, Primitive = self._stack()
        r1 = RectangleData(pos=(0.0, 0.0), size=(10.0, 10.0), style=StyleData())
        r2 = RectangleData(pos=(2.0, 2.0), size=(6.0, 6.0), style=StyleData())
        lm.addPrimitive(Primitive(id=r1.id, data=r1, visual=None))
        lm.addPrimitive(Primitive(id=r2.id, data=r2, visual=None))

        first = sm.cyclePick(5.0, 5.0)
        second = sm.cyclePick(5.0, 5.0)
        self.assertEqual(first, r2.id)
        self.assertEqual(second, r1.id)

        # Corner handle 2 (top-right) fixes opposite corner (0, 0)
        handles = extract_edit_handles(r1)
        corner2 = [h for h in handles if h.role == "corner" and h.index == 2][0]
        resized = apply_handle_drag(r1, corner2, (15.0, 20.0))
        self.assertEqual(resized.pos, (0.0, 0.0))
        self.assertEqual(resized.size, (15.0, 20.0))

    def test_d11_and_d12_via_widget_api(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            added = SignalRecorder().connect(w.primitiveAdded)
            w.setInteractionMode(InteractionMode.DRAW_RECTANGLE)
            im = w.canvas.interaction_manager
            im.handleMousePress(100, 100, 'left')
            res = im.handleMouseRelease(260, 220, 'left')
            self.assertTrue(res.get('created'))
            self.assertEqual(added.count, 1)
        finally:
            w.shutdown()
            w.deleteLater()


if __name__ == '__main__':
    unittest.main()
