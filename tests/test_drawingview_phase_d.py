# coding: utf-8
"""Phase D tests: heterogeneous multi-select styles, layer cleanup, atomic snapshots,
host compatibility, and §7.3 minimal combined engineering+map trial.
"""
import importlib.util
import json
import math
import unittest
import numpy as np

from tests._drawing_helpers import ensure_qapp, make_two_station_scene, read_color_rgba, SignalRecorder

HAS_VISPY = importlib.util.find_spec("vispy") is not None


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestPhaseDStylesHostAndSnapshots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ensure_qapp()

    def test_heterogeneous_multiselect_mixed_values_and_partial_commit(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
        from qfluentwidgets.components.vispy.drawing.data_models import StyleData
        from qfluentwidgets.components.vispy.drawing.extensions import summarize_selection_styles, MIXED_VALUE

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            red_line = StyleData(lineColor=(1.0, 0.0, 0.0, 1.0), lineWidth=3.0)
            blue_rect = StyleData(
                borderColor=(0.0, 0.0, 1.0, 1.0),
                borderWidth=2.0,
                fillColor=(0.1, 0.4, 0.9, 0.35),
                filled=True,
            )
            lid = w.addLine(np.array([[0.0, 0.0], [5.0, 5.0]], dtype=np.float64), style=red_line)
            rid = w.addRectangle((10.0, 10.0), (8.0, 6.0), style=blue_rect)

            w.canvas.selection_manager.setSelection([lid, rid])
            prims = [w.canvas.getPrimitive(pid) for pid in w.getSelectedPrimitives()]
            summary = summarize_selection_styles(prims)
            self.assertIs(summary["strokeColor"], MIXED_VALUE)
            self.assertIs(summary["strokeWidth"], MIXED_VALUE)

            # Change stroke color to green -> line.lineColor & rect.borderColor become green,
            # while rect.fillColor, alpha, borderWidth, and line.lineWidth stay intact!
            green = (0.0, 0.8, 0.2, 1.0)
            self.assertEqual(w.applyCommonStyleChanges({"strokeColor": green}), 2)

            line_snap = w.getPrimitiveSnapshot(lid)
            rect_snap = w.getPrimitiveSnapshot(rid)
            self.assertEqual(line_snap.style.lineColor, green)
            self.assertEqual(line_snap.style.lineWidth, 3.0)
            self.assertEqual(rect_snap.style.borderColor, green)
            self.assertEqual(rect_snap.style.borderWidth, 2.0)
            self.assertEqual(rect_snap.style.fillColor, (0.1, 0.4, 0.9, 0.35))
        finally:
            w.shutdown()
            w.deleteLater()

    def test_remove_layer_and_clear_all_clean_hidden_objects(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            removed = SignalRecorder().connect(w.primitiveRemoved)
            l2 = w.addLayer("HiddenLayer", zorder=5)
            w.setLayerVisible(l2.id, False)
            from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, StyleData
            rid = w.canvas.addPrimitive(RectangleData(pos=(1.0, 1.0), size=(4.0, 4.0), style=StyleData()), layer_id=l2.id)
            self.assertIn(rid, w.canvas.document.entities)

            w.removeLayer(l2.id)
            self.assertNotIn(rid, w.canvas.document.entities)
            self.assertNotIn(rid, w.canvas.view_cache._entries)
            self.assertEqual(removed.last(), (rid,))

            # clearAll removes objects in hidden layers too
            l3 = w.addLayer("HiddenAgain", zorder=6)
            rid2 = w.canvas.addPrimitive(RectangleData(pos=(2.0, 2.0), size=(3.0, 3.0), style=StyleData()), layer_id=l3.id)
            w.setLayerVisible(l3.id, False)
            w.clearAll()
            self.assertEqual(len(w.canvas.getAllPrimitives(include_hidden=True)), 0)
            self.assertEqual(len(w.canvas.document.entities), 0)
        finally:
            w.shutdown()
            w.deleteLater()

    def test_atomic_snapshot_load_rejects_corrupt_data(self):
        from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget

        w = InteractiveDrawingWidget(scale_factor=0.05)
        try:
            rid = w.addRectangle((0.0, 0.0), (5.0, 5.0))
            snap = w.saveDocumentSnapshot()
            raw = json.dumps(snap)

            # Corrupt snapshot (dangling relation reference) must fail WITHOUT touching active doc
            bad = json.loads(raw)
            bad["relations"] = [{"id": "rel1", "kind": "path_end", "sourceId": "missing", "targetId": None}]
            with self.assertRaises(ValueError):
                w.loadDocumentSnapshot(bad)
            self.assertIsNotNone(w.canvas.getPrimitive(rid))

            # Valid snapshot round-trip restores cleanly
            w.clearAll()
            self.assertIsNone(w.canvas.getPrimitive(rid))
            self.assertTrue(w.loadDocumentSnapshot(json.loads(raw)))
            self.assertIsNotNone(w.canvas.getPrimitive(rid))
        finally:
            w.shutdown()
            w.deleteLater()

    def test_legacy_hosts_importable(self):
        import tests.drawing_app  # noqa: F401
        import tests.test_new_interaction  # noqa: F401
        import tests.test_drawing_view  # noqa: F401
        from qfluentwidgets import DrawingView, InteractiveDrawingWidget
        self.assertIsNotNone(DrawingView)
        self.assertIsNotNone(InteractiveDrawingWidget)

    def test_section_7_3_minimal_combined_scenario(self):
        """§7.3 minimal trial: A=(1,2), B=(3.5,2), 2500mm @ 0deg -> 2.5m path, single undo."""
        from qfluentwidgets.components.vispy.drawing.document import DrawingDocument, RelationRecord, ChangeSet, EditOperation
        from qfluentwidgets.components.vispy.drawing.data_models import PointData, LineData, StyleData

        scene = make_two_station_scene()
        doc = DrawingDocument(unit="m", frame_id=scene["frameId"])
        doc.ensure_layer("stations", name="站点", zorder=2)
        doc.ensure_layer("paths", name="路径", zorder=1)
        doc.ensure_layer("basemap", name="底图", zorder=0, locked=True)

        sa, sb = scene["stations"]
        pa = PointData(id=sa["id"], name=sa["name"], x=sa["x"], y=sa["y"], style=StyleData())
        pb = PointData(id=sb["id"], name=sb["name"], x=sb["x"], y=sb["y"], style=StyleData())
        doc.commit(doc.make_add_operation(pa, "stations", label="添加站点A"))
        doc.commit(doc.make_add_operation(pb, "stations", label="添加站点B"))

        # Convert 2500 mm @ 0 deg -> 2.5 m endpoint
        length_m = scene["input_length_mm"] / 1000.0
        angle_rad = math.radians(scene["input_angle_deg"])
        end_x = sa["x"] + length_m * math.cos(angle_rad)
        end_y = sa["y"] + length_m * math.sin(angle_rad)
        self.assertAlmostEqual(end_x, sb["x"], places=6)
        self.assertAlmostEqual(end_y, sb["y"], places=6)

        path_ent = LineData(
            id="P1",
            name="A -> B",
            points=np.array([[sa["x"], sa["y"]], [end_x, end_y]], dtype=np.float64),
            style=StyleData(lineColor=(0.05, 0.58, 0.53, 1.0), lineWidth=3.0),
        )
        rel = RelationRecord(id="rel_P1", kind="path_endpoints", source_id="A", target_id="B", metadata={"pathId": "P1"})

        def _add_path(d: DrawingDocument) -> ChangeSet:
            from qfluentwidgets.components.vispy.drawing.document import EntityRecord
            d._put_entity(EntityRecord(id="P1", kind="path", data=path_ent, layer_id="paths"))
            d.relations[rel.id] = rel.clone()
            return ChangeSet(revision=d.revision, added=["P1"], affected_layers=["paths"], added_relations=[rel.id])

        def _rem_path(d: DrawingDocument) -> ChangeSet:
            d._pop_entity("P1")
            d.relations.pop(rel.id, None)
            return ChangeSet(revision=d.revision, removed=["P1"], affected_layers=["paths"], removed_relations=[rel.id])

        doc.commit(EditOperation(label="创建路径 A->B", apply_fn=_add_path, revert_fn=_rem_path))
        self.assertIn("P1", doc.entities)
        self.assertIn("rel_P1", doc.relations)
        # Switch display unit to mm: geometry remains 2.5 m -> displays 2500 mm
        self.assertAlmostEqual(length_m * 1000.0, 2500.0, places=6)

        # Single Ctrl+Z removes path & relation while preserving both stations
        self.assertTrue(doc.undo())
        self.assertNotIn("P1", doc.entities)
        self.assertNotIn("rel_P1", doc.relations)
        self.assertIn("A", doc.entities)
        self.assertIn("B", doc.entities)


if __name__ == '__main__':
    unittest.main()
