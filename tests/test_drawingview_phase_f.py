# coding: utf-8
"""Phase F tests: units, exact input parsing, ortho, snap priorities, intersections, and constraint conflicts."""
import math
import unittest
import numpy as np

from qfluentwidgets.components.vispy.drawing.document import DrawingDocument
from qfluentwidgets.components.vispy.drawing.data_models import RectangleData, LineData, CircleData, StyleData
from qfluentwidgets.components.vispy.drawing.engineering import (
    convert_length,
    format_length,
    parse_length_input,
    parse_size_input,
    parse_polar_endpoint,
    apply_ortho_constraint,
    segment_intersection,
    EngineeringSnapProvider,
    EngineeringConstraintProvider,
    EngineeringRelationProvider,
)


class TestPhaseFEngineeringExtension(unittest.TestCase):
    def test_unit_conversion_and_display_formatting(self):
        self.assertAlmostEqual(convert_length(2500.0, "mm", "m"), 2.5, places=9)
        self.assertAlmostEqual(convert_length(2.5, "m", "mm"), 2500.0, places=9)
        self.assertAlmostEqual(convert_length(1.0, "in", "cm"), 2.54, places=9)
        self.assertEqual(format_length(2.5, "m", "mm"), "2500 mm")
        self.assertEqual(format_length(2.5, "m", "m"), "2.50 m")

        # Parse exact inputs
        self.assertEqual(parse_size_input("2400 mm", "1200 mm", target_unit="m"), (2.4, 1.2))
        self.assertAlmostEqual(parse_length_input("3.5m"), 3.5, places=9)
        with self.assertRaises(ValueError):
            parse_length_input("abc")
        with self.assertRaises(ValueError):
            parse_size_input("-10 mm", "100 mm")

    def test_polar_input_and_ortho_constraint(self):
        end = parse_polar_endpoint((1.0, 2.0), 2500.0, 0.0, length_unit="mm", world_unit="m")
        self.assertAlmostEqual(end[0], 3.5, places=9)
        self.assertAlmostEqual(end[1], 2.0, places=9)

        with self.assertRaises(ValueError):
            parse_polar_endpoint((0.0, 0.0), 0.0, 90.0)
        with self.assertRaises(ValueError):
            parse_polar_endpoint((0.0, 0.0), float("nan"), 0.0)

        self.assertEqual(apply_ortho_constraint((0.0, 0.0), (5.0, 1.2)), (5.0, 0.0))
        self.assertEqual(apply_ortho_constraint((0.0, 0.0), (1.0, 4.0)), (0.0, 4.0))

    def test_snap_provider_endpoint_midpoint_center_intersection_grid(self):
        doc = DrawingDocument(unit="m")
        doc.ensure_layer("L1")
        r = RectangleData(id="R1", pos=(0.0, 0.0), size=(4.0, 2.0), style=StyleData())
        l1 = LineData(id="L1a", points=np.array([[1.0, 0.0], [1.0, 4.0]]), style=StyleData())
        l2 = LineData(id="L1b", points=np.array([[0.0, 1.0], [2.0, 1.0]]), style=StyleData())
        c = CircleData(id="C1", center=(10.0, 10.0), radius=2.0, style=StyleData())
        for ent in (r, l1, l2, c):
            doc.commit(doc.make_add_operation(ent, "L1"))

        snap = EngineeringSnapProvider(grid_spacing=0.25)
        # Near corner (0, 0): endpoint beats grid
        cands = snap.find_candidates(doc, (0.02, 0.02), px_to_world=0.05, radius_px=12.0)
        self.assertEqual(cands[0].source, "endpoint")
        self.assertEqual(cands[0].world_pos, (0.0, 0.0))
        self.assertIn("grid", [x.source for x in cands])

        # Midpoint of bottom edge (2, 0)
        mids = snap.find_candidates(doc, (2.01, 0.01), px_to_world=0.05, radius_px=12.0)
        self.assertEqual(mids[0].source, "midpoint")

        # Circle center (10, 10)
        ctrs = snap.find_candidates(doc, (10.01, 10.02), px_to_world=0.05, radius_px=12.0)
        self.assertEqual(ctrs[0].source, "center")

        # Intersection (1, 1)
        ixs = snap.find_candidates(doc, (1.01, 1.01), px_to_world=0.05, radius_px=12.0)
        self.assertIn("intersection", [x.source for x in ixs])

    def test_single_shot_constraint_conflict_and_dimension_annotation(self):
        cp = EngineeringConstraintProvider()
        ok = cp.evaluate(None, {"origin": (1.0, 2.0), "point": (3.5, 2.0), "fixed_length_m": 2.5, "fixed_angle_deg": 0.0})
        self.assertTrue(ok.ok)

        bad = cp.evaluate(None, {"origin": (1.0, 2.0), "point": (3.52, 2.0), "fixed_length_m": 2.5})
        self.assertFalse(bad.ok)
        self.assertEqual(bad.issues[0].code, "LENGTH_CONFLICT")
        self.assertEqual(len(bad.issues[0].options), 2)

        rp = EngineeringRelationProvider()
        dim = rp.compute_line_dimension("P1", (1.0, 2.0), (3.5, 2.0), world_unit="m")
        self.assertEqual(dim.formatted("m"), "2.50 m")
        self.assertEqual(dim.formatted("mm"), "2500 mm")


if __name__ == "__main__":
    unittest.main()
