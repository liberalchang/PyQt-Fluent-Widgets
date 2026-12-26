# coding: utf-8
"""Phase B tests: core document/session/transaction architecture & rectangle workflow."""
import importlib.util
import unittest
from unittest.mock import patch
import numpy as np

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget

from tests._drawing_helpers import ensure_qapp, read_color_rgba, replay_key, SignalRecorder

HAS_VISPY = importlib.util.find_spec("vispy") is not None


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestPhaseBColorAndDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    def test_color_explicit_float_and_u8_no_ambiguity(self):
        from qfluentwidgets.components.vispy.drawing.color_utils import (
            rgba_float,
            rgba_u8,
            normalize_legacy_color,
            rgba_to_hex,
            rgba_from_hex,
            rgba_to_qcolor,
            qcolor_to_rgba,
        )

        # (1, 0, 0, 1) all-int legacy tuple must be interpreted as 8-bit, NOT opaque red float
        c_u8_like = normalize_legacy_color((1, 0, 0, 1))
        self.assertAlmostEqual(c_u8_like[0], 1 / 255.0, places=6)
        self.assertAlmostEqual(c_u8_like[3], 1 / 255.0, places=6)

        c_red_f = rgba_float(1.0, 0.0, 0.0, 1.0)
        self.assertEqual(c_red_f, (1.0, 0.0, 0.0, 1.0))
        c_red_u8 = rgba_u8(255, 0, 0, 128)
        self.assertAlmostEqual(c_red_u8[3], 128 / 255.0, places=6)

        self.assertEqual(rgba_to_hex((0.0, 0.6, 1.0, 0.3)), "#0099FF")
        parsed = rgba_from_hex("#0099FF", alpha=0.3)
        self.assertAlmostEqual(parsed[3], 0.3, places=6)

        qc = rgba_to_qcolor((0.0, 0.6, 1.0, 0.3))
        rt = qcolor_to_rgba(qc)
        self.assertAlmostEqual(rt[3], 0.3, places=2)

        with self.assertRaises(ValueError):
            rgba_float(1.5, 0.0, 0.0, 1.0)
        with self.assertRaises(ValueError):
            rgba_u8(256, 0, 0, 255)
        with self.assertRaises(ValueError):
            rgba_u8(1.0, 0, 0, 255)  # type: ignore[arg-type]

    def test_d05_color_picker_button_preserves_alpha_and_cancels_cleanly(self):
        from qfluentwidgets.components.vispy.drawing_view import ColorPickerButton

        host = QWidget()
        btn = ColorPickerButton((0.0, 0.6, 1.0, 0.3), parent=host)
        rec = SignalRecorder().connect(btn.colorChanged)

        class _FakeDialogUnchanged:
            def __init__(self, color, title, parent=None, enableAlpha=False):
                assert enableAlpha is True
                self.color = QColor(color)

            def exec(self):
                return True

        class _FakeDialogCancel:
            def __init__(self, color, title, parent=None, enableAlpha=False):
                assert enableAlpha is True
                self.color = QColor(255, 0, 0, 255)

            def exec(self):
                return False

        with patch("qfluentwidgets.components.vispy.drawing_view.ColorDialog", _FakeDialogUnchanged):
            btn._showColorDialog()
        self.assertEqual(rec.count, 0)
        self.assertAlmostEqual(btn.getColor()[3], 0.3, places=6)

        with patch("qfluentwidgets.components.vispy.drawing_view.ColorDialog", _FakeDialogCancel):
            btn._showColorDialog()
        self.assertEqual(rec.count, 0)
        self.assertAlmostEqual(btn.getColor()[3], 0.3, places=6)

        btn.deleteLater()
        host.deleteLater()

    def test_document_noop_commit_and_snapshot_roundtrip(self):
        from qfluentwidgets.components.vispy.drawing.document import (
            DrawingDocument,
            EditOperation,
            ChangeSet,
        )
        from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, LineData, StyleData

        doc = DrawingDocument(unit="m", frame_id="world")
        doc.ensure_layer("L1", name="Main", zorder=0)
        rect = RectangleData(pos=(1.0, 2.0), size=(3.0, 4.0), style=StyleData(fillColor=(0.0, 0.6, 1.0, 0.3)))
        line = LineData(points=np.array([[0.0, 0.0], [5.0, 5.0]]), style=StyleData())
        doc.commit(doc.make_add_operation(rect, "L1"))
        doc.commit(doc.make_add_operation(line, "L1"))
        rev_before = doc.revision
        undo_before, _ = doc.history_counts()

        # No-op operation must not bump revision or push undo stack
        noop = EditOperation(
            label="noop",
            apply_fn=lambda d: ChangeSet(revision=d.revision),
            revert_fn=lambda d: ChangeSet(revision=d.revision),
        )
        doc.commit(noop)
        self.assertEqual(doc.revision, rev_before)
        self.assertEqual(doc.history_counts()[0], undo_before)

        # Round-trip JSON-safe snapshot preserves cross-type order, IDs, and float alpha
        snap = doc.to_snapshot()
        import json
        encoded = json.dumps(snap)
        restored = DrawingDocument.from_snapshot(json.loads(encoded))
        self.assertEqual([e.id for e in restored.ordered_entities()], [rect.id, line.id])
        self.assertAlmostEqual(restored.entities[rect.id].data.style.fillColor[3], 0.3, places=6)

        # Invalid snapshot rejected cleanly
        bad_snap = dict(snap, schemaVersion=999)
        with self.assertRaises(ValueError):
            DrawingDocument.from_snapshot(bad_snap)

    def test_rectangle_full_lifecycle_d03_d06_d07_d11_d12(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
        from qfluentwidgets.components.vispy.drawing.data_models import StyleData

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            added = SignalRecorder().connect(w.primitiveAdded)
            removed = SignalRecorder().connect(w.primitiveRemoved)
            moved = SignalRecorder().connect(w.primitiveMoved)

            # 1. D12: draw rectangle with press + release and NO intermediate Move
            w.setInteractionMode(InteractionMode.DRAW_RECTANGLE)
            im = w.canvas.interaction_manager
            im.handleMousePress(160, 130, 'left')
            res = im.handleMouseRelease(365, 300, 'left')
            self.assertTrue(res.get('created'))
            self.assertEqual(added.count, 1)  # D11
            rid = added.events[0][0]
            self.assertEqual(w.getSelectedPrimitives(), [rid])  # auto-selected

            # Degenerate rect rejected (no empty history)
            undo_count_before = w.canvas.document.history_counts()[0]
            im.handleMousePress(200, 200, 'left')
            res_deg = im.handleMouseRelease(200, 200, 'left')
            self.assertFalse(res_deg.get('created', False))
            self.assertEqual(w.canvas.document.history_counts()[0], undo_count_before)

            # 2. D06: updatePrimitive(style=...) syncs model and Visual; rejects unknown fields
            red = StyleData(fillColor=(1.0, 0.0, 0.0, 0.5), borderColor=(0.2, 0.2, 0.2, 1.0))
            self.assertTrue(w.updatePrimitive(rid, style=red))
            snap = w.getPrimitiveSnapshot(rid)
            self.assertEqual(snap.style.fillColor, (1.0, 0.0, 0.0, 0.5))
            # Mutating snapshot must not mutate internal data
            snap.pos = (999.0, 999.0)
            self.assertNotEqual(w.getPrimitiveSnapshot(rid).pos, (999.0, 999.0))
            prim = w.canvas.getPrimitive(rid)
            if prim.visual is not None:
                self.assertEqual(read_color_rgba(prim.visual.fill_color), (1.0, 0.0, 0.0, 0.5))
            with self.assertRaises(ValueError):
                w.updatePrimitive(rid, nonexistent_field=123)

            # setDefaultStyle only affects new objects
            w.setDefaultStyle(StyleData(fillColor=(0.0, 1.0, 0.0, 1.0)))
            self.assertEqual(w.getPrimitiveSnapshot(rid).style.fillColor, (1.0, 0.0, 0.0, 0.5))

            # 3. D03: drag move -> cancel with Esc restores position and keeps selection
            orig_pos = w.getPrimitiveSnapshot(rid).pos
            w.setInteractionMode(InteractionMode.MOVE)
            w.selectPrimitive(rid, append=False)
            cs = w.canvas.coordinate_system
            cx = orig_pos[0] + w.getPrimitiveSnapshot(rid).size[0] / 2
            cy = orig_pos[1] + w.getPrimitiveSnapshot(rid).size[1] / 2
            sx, sy = cs.worldToScreen(cx, cy)
            im.handleMousePress(sx, sy, 'left')
            im.handleMouseMove(sx + 80, sy + 20)
            im.cancelCurrentOperation()
            im.handleMouseRelease(sx + 80, sy + 20, 'left')
            self.assertEqual(moved.count, 0)
            self.assertEqual(w.getPrimitiveSnapshot(rid).pos, orig_pos)
            self.assertEqual(w.getSelectedPrimitives(), [rid])

            # 4. D07: setCreateHandles(True) does not spawn extra PointData primitives
            w.setCreateHandles(True)
            rid2 = w.addRectangle((20.0, 20.0), (5.0, 5.0))
            self.assertEqual(len(w.canvas.getAllPrimitives()), 2)
            # Explicit command still works when requested
            h_ids = w.generateHandlePoints(rid2)
            self.assertEqual(len(h_ids), 4)
            w.removePrimitives(h_ids)
            w.removePrimitive(rid2)

            # 5. D11: delete via Delete key emits primitiveRemoved once & undo restores ID
            w.selectPrimitive(rid, append=False)
            self.assertTrue(w.removePrimitives([rid]) == 1)
            self.assertEqual(removed.last()[0], rid)
            self.assertIsNone(w.canvas.getPrimitive(rid))

            # Undo restores rectangle with exact same ID
            self.assertTrue(w.undo())
            self.assertIsNotNone(w.canvas.getPrimitive(rid))
            self.assertEqual(w.getPrimitiveSnapshot(rid).style.fillColor, (1.0, 0.0, 0.0, 0.5))

            # Redo deletes again
            self.assertTrue(w.redo())
            self.assertIsNone(w.canvas.getPrimitive(rid))
        finally:
            w.deleteLater()

    def test_d07_config_panel_handles_checkbox_sync(self):
        from qfluentwidgets.components.vispy.drawing_view import ConfigPanel

        panel = ConfigPanel()
        rec = SignalRecorder().connect(panel.handlesChanged)
        panel.stack.setCurrentIndex(4)
        panel.shapeHandles.setChecked(True)
        self.assertEqual(rec.last(), (True,))
        self.assertTrue(panel.lineHandles.isChecked())
        panel.setHandlesState(False)
        self.assertFalse(panel.shapeHandles.isChecked())
        self.assertFalse(panel.lineHandles.isChecked())
        panel.deleteLater()


if __name__ == '__main__':
    unittest.main()
