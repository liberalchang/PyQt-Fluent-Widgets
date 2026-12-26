# coding: utf-8
"""Phase G tests: rotated basemap calibration (§7.1), all 5 §7.3 conflicts,
station-path linkage, round-trip preserving unknown extension properties.
"""
import json
import math
import unittest

from qfluentwidgets.components.vispy.drawing.document import DrawingDocument
from qfluentwidgets.components.vispy.drawing.extensions import ExtensionRegistry
from qfluentwidgets.components.vispy.drawing.engineering import EngineeringSnapProvider
from qfluentwidgets.components.vispy.drawing.map_extension import (
    BasemapCalibration,
    MapConstraintProvider,
    MapDocumentAdapter,
    MapRelationProvider,
    MapSnapProvider,
    add_path,
    add_station,
    delete_station,
    move_station_with_linked_paths,
    plan_basemap_replacement,
)


class TestPhaseGMapExtension(unittest.TestCase):
    def test_basemap_calibration_formula_and_rotation_roundtrip(self):
        # Exact §7.1 example: H=100, r=0.05, O=(10,20), rot=0 -> pixel (0, 99) center = (10.025, 20.025)
        cal = BasemapCalibration(width=200, height=100, resolution=0.05, origin=(10.0, 20.0), rotation_deg=0.0)
        wx, wy = cal.pixel_to_world(0, 99)
        self.assertAlmostEqual(wx, 10.025, places=6)
        self.assertAlmostEqual(wy, 20.025, places=6)

        # Origin already at pixel center eliminates half-pixel offset
        cal_ctr = BasemapCalibration(width=200, height=100, resolution=0.05, origin=(10.0, 20.0), origin_is_pixel_center=True)
        wx2, wy2 = cal_ctr.pixel_to_world(0, 99)
        self.assertAlmostEqual(wx2, 10.0, places=6)
        self.assertAlmostEqual(wy2, 20.0, places=6)

        # Rotated basemap bidirectional round-trip
        rot = BasemapCalibration(width=200, height=100, resolution=0.05, origin=(5.0, -3.0), rotation_deg=37.0)
        for u, v in ((0, 0), (50, 25), (199, 99)):
            x, y = rot.pixel_to_world(u, v)
            u2, v2 = rot.world_to_pixel(x, y)
            self.assertAlmostEqual(u, u2, places=6)
            self.assertAlmostEqual(v, v2, places=6)

        # Incomplete metadata blocks export
        bad_cal = BasemapCalibration(width=100, height=100, resolution=None, origin=None)
        self.assertFalse(bad_cal.is_georeferenced())
        with self.assertRaises(ValueError):
            bad_cal.pixel_to_world(0, 0)

    def test_section_7_3_all_five_conflict_cases(self):
        doc = DrawingDocument(unit="m", frame_id="map")
        add_station(doc, "A", "A", 1.0, 2.0)
        add_station(doc, "B", "B", 3.52, 2.0)

        # Conflict 1: B at (3.52,2) vs fixed length 2.50 m -> diff +0.02 m & two explicit options
        mc = MapConstraintProvider()
        res = mc.evaluate(doc, {"start_station_id": "A", "end_station_id": "B", "fixed_length_m": 2.50})
        self.assertFalse(res.ok)
        self.assertEqual(res.issues[0].code, "STATION_LENGTH_CONFLICT")
        self.assertIn("2.52", res.issues[0].options[0])
        self.assertIn("2.50", res.issues[0].options[1])

        # Conflict 2: grid & legal station both in snap radius -> station wins priority
        reg = ExtensionRegistry()
        reg.register_snap(EngineeringSnapProvider(grid_spacing=0.25))
        reg.register_snap(MapSnapProvider())
        cands = reg.query_snaps(doc, (1.01, 2.01), px_to_world=0.05, radius_px=16.0)
        self.assertEqual(cands[0].source, "station")
        self.assertEqual(cands[0].target_entity_id, "A")
        self.assertTrue(any(c.source == "grid" for c in cands))

        # Conflict 3: move bound station recomputes path length in ONE undo step;
        # persistent fixed length blocks move
        pid = add_path(doc, "A", "B", path_id="P1")
        move_station_with_linked_paths(doc, "B", 4.0, 2.0)
        self.assertAlmostEqual(doc.relations["rel:P1"].metadata["lengthM"], 3.0, places=6)
        self.assertTrue(doc.undo())
        self.assertAlmostEqual(doc.relations["rel:P1"].metadata["lengthM"], 2.52, places=6)

        # Duplicate path rejected
        with self.assertRaises(ValueError):
            add_path(doc, "A", "B")

        # Persistent fixed-length conflict blocks move
        doc.relations["rel:P1"].metadata["persistentFixedLengthM"] = 2.52
        with self.assertRaises(ValueError):
            move_station_with_linked_paths(doc, "B", 5.0, 2.0)
        self.assertAlmostEqual(doc.entities["B"].data.x, 3.52, places=6)

        # Conflict 4: delete referenced station blocked by default, cascade deletes in ONE undo step
        mr = MapRelationProvider()
        del_issues = mr.validate_delete(doc, ["A"])
        self.assertEqual(del_issues[0].code, "STATION_REFERENCED")
        ok, refs = delete_station(doc, "A", cascade=False)
        self.assertFalse(ok)
        self.assertEqual(refs, ["P1"])
        ok2, refs2 = delete_station(doc, "A", cascade=True)
        self.assertTrue(ok2)
        self.assertNotIn("A", doc.entities)
        self.assertNotIn("P1", doc.entities)
        self.assertTrue(doc.undo())
        self.assertIn("A", doc.entities)
        self.assertIn("P1", doc.entities)

        # Conflict 5: basemap replacement returns metadata + >=2 verification anchors without mutating doc
        old_cal = BasemapCalibration(width=200, height=100, resolution=0.05, origin=(0.0, 0.0))
        new_cal = BasemapCalibration(width=200, height=100, resolution=0.05, origin=(2.0, 1.0), rotation_deg=5.0)
        plan = plan_basemap_replacement(old_cal, new_cal, check_pixels=((0, 99), (199, 0)))
        self.assertEqual(len(plan["anchors"]), 2)
        self.assertFalse(plan["confirmed"])
        self.assertEqual(plan["choices"], ("keep_world", "migrate_by_registration"))

    def test_snapshot_roundtrip_preserves_unknown_extension_data(self):
        doc = DrawingDocument(unit="m", frame_id="map_rot")
        cal = BasemapCalibration(width=100, height=80, resolution=0.05, origin=(1.0, 2.0), rotation_deg=15.0)
        doc.metadata["basemapCalibration"] = cal.to_dict()
        doc.metadata["unknownVendor"] = {"version": 42, "tags": ["keep-me"]}
        add_station(doc, "A", "A", 1.0, 2.0, extra={"customFlag": True})
        add_station(doc, "B", "B", 3.5, 2.0)
        add_path(doc, "A", "B", path_id="P1")
        doc.entities["A"].extensions["customExtension"] = {"nested": [1, 2, 3]}

        adapter = MapDocumentAdapter()
        payload = json.loads(json.dumps(adapter.export_payload(doc)))
        # Load back with generic DrawingDocument (map extension disabled!) -> zero data loss
        loaded = DrawingDocument.from_snapshot(payload)
        self.assertEqual(loaded.metadata["unknownVendor"], {"version": 42, "tags": ["keep-me"]})
        self.assertEqual(loaded.entities["A"].extensions["customExtension"], {"nested": [1, 2, 3]})
        self.assertIn("rel:P1", loaded.relations)


if __name__ == "__main__":
    unittest.main()
