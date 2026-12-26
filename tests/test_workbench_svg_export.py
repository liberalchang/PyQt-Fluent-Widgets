# coding:utf-8
"""Regression tests for DrawingViewWorkbench SVG export primitives, styles, bounds, and error handling."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtWidgets import QApplication

from qfluentwidgets.components.vispy.drawing.data_models import StyleData
from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench
from tests._drawing_helpers import ensure_qapp

HAS_VISPY = importlib.util.find_spec("vispy") is not None


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestWorkbenchSvgExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = ensure_qapp()

    def _make_wb(self) -> DrawingViewWorkbench:
        wb = DrawingViewWorkbench()
        wb.resize(1280, 760)
        wb.show()
        QApplication.processEvents()
        return wb

    def _close_wb(self, wb: DrawingViewWorkbench) -> None:
        wb.shutdown()
        wb.close()
        wb.deleteLater()
        QApplication.processEvents()

    def test_export_includes_point_tool_markers_bezier_and_arc(self) -> None:
        wb = self._make_wb()
        try:
            dw = wb.drawingWidget
            before = wb.export_svg_string()

            # 1. set_tool("point") + click -> creates MarkersData -> must appear in SVG
            wb.set_tool("point")
            cs = dw.canvas.coordinate_system
            sx, sy = cs.worldToScreen(5.0, 5.0)
            dw.canvas.interaction_manager.handleMousePress(sx, sy, "left")
            after_pt = wb.export_svg_string()
            self.assertNotEqual(before, after_pt)
            root_pt = ET.fromstring(after_pt)
            self.assertTrue(root_pt.tag.endswith("svg"))
            # Count circles increased by 1
            self.assertEqual(after_pt.count("<circle "), before.count("<circle ") + 1)

            # 2. addMarkers (diamond + square)
            dw.addMarkers(
                np.array([[3.0, 4.0], [6.0, 7.0]]),
                sizes=np.array([10.0, 12.0]),
                symbol="d",
                style=StyleData(fillColor=(1.0, 0.2, 0.1, 0.7), borderColor=(0.0, 0.0, 0.0, 0.5), borderWidth=2.0),
            )
            # 3. addBezierCurve (quadratic & cubic)
            dw.addBezierCurve(
                np.array([[1.0, 1.0], [5.0, 8.0], [9.0, 2.0]]),
                degree=2,
                style=StyleData(lineColor=(0.1, 0.4, 0.9, 0.6), lineWidth=3.0),
            )
            dw.addBezierCurve(
                np.array([[2.0, 2.0], [4.0, 9.0], [8.0, 9.0], [11.0, 3.0]]),
                degree=3,
                style=StyleData(lineColor=(0.8, 0.2, 0.6, 0.5), lineWidth=2.5),
            )
            # 4. addArc
            dw.addArc(
                center=(10.0, 6.0),
                radius=2.5,
                start_angle=0.0,
                end_angle=120.0,
                style=StyleData(lineColor=(0.0, 0.7, 0.3, 0.4), lineWidth=2.0),
            )

            svg = wb.export_svg_string()
            ET.fromstring(svg)  # valid XML
            self.assertIn("<polygon ", svg)
            self.assertIn(" Q ", svg)
            self.assertIn(" C ", svg)
            self.assertIn('stroke-opacity="0.600"', svg)
            self.assertIn('stroke-opacity="0.400"', svg)
            self.assertIn('fill-opacity="0.700"', svg)
            self.assertIn('marker-end="url(#arrow)"', svg)
        finally:
            self._close_wb(wb)

    def test_export_respects_filled_show_border_and_stroke_alpha(self) -> None:
        wb = self._make_wb()
        try:
            dw = wb.drawingWidget
            # Unfilled rectangle with semi-transparent border
            dw.addRectangle(
                (1.0, 1.0),
                (4.0, 3.0),
                style=StyleData(
                    filled=False,
                    fillColor=(1.0, 0.0, 0.0, 0.9),
                    showBorder=True,
                    borderColor=(0.0, 0.5, 1.0, 0.25),
                    borderWidth=3.0,
                ),
            )
            # Filled circle without border
            dw.addCircle(
                (8.0, 8.0),
                1.5,
                style=StyleData(
                    filled=True,
                    fillColor=(0.2, 0.8, 0.4, 0.65),
                    showBorder=False,
                    borderColor=(1.0, 0.0, 0.0, 1.0),
                    borderWidth=4.0,
                ),
            )
            # Unfilled polygon without border (explicitly none/none)
            dw.addPolygon(
                np.array([[2.0, 8.0], [5.0, 9.0], [4.0, 12.0]]),
                style=StyleData(filled=False, showBorder=False),
            )
            # Semi-transparent polyline
            dw.addLine(
                np.array([[1.0, 10.0], [4.0, 11.0], [6.0, 9.0]]),
                style=StyleData(lineColor=(0.9, 0.5, 0.1, 0.35), lineWidth=2.5),
            )

            svg = wb.export_svg_string()
            ET.fromstring(svg)
            self.assertIn('stroke-opacity="0.250"', svg)
            self.assertIn('fill="none"', svg)
            self.assertIn('stroke="none"', svg)
            self.assertIn('fill-opacity="0.650"', svg)
            self.assertIn('stroke-opacity="0.350"', svg)
        finally:
            self._close_wb(wb)

    def test_export_expands_viewbox_for_out_of_bounds_entities(self) -> None:
        wb = self._make_wb()
        try:
            dw = wb.drawingWidget
            dw.addRectangle((-10.0, -8.0), (4.0, 3.0))
            dw.addRectangle((35.0, 22.0), (5.0, 4.0))
            svg = wb.export_svg_string()
            root = ET.fromstring(svg)
            vx, vy, vw, vh = [float(v) for v in root.attrib["viewBox"].split()]
            self.assertLess(vx, 0.0)
            self.assertLess(vy, 0.0)
            self.assertGreater(vx + vw, 1000.0)
            self.assertGreater(vy + vh, 740.0)
        finally:
            self._close_wb(wb)

    def test_export_svg_to_file_handles_unwritable_path(self) -> None:
        wb = self._make_wb()
        try:
            with tempfile.TemporaryDirectory() as td:
                good_path = Path(td) / "ok.svg"
                self.assertTrue(wb.export_svg_to_file(str(good_path)))
                self.assertTrue(good_path.is_file())
                ET.fromstring(good_path.read_text(encoding="utf-8"))

                # Nonexistent directory -> OSError caught, returns False with error toast
                bad_path = Path(td) / "no_such_dir" / "out.svg"
                self.assertFalse(wb.export_svg_to_file(str(bad_path)))
                self.assertIn("导出 SVG 失败", wb.noticeLabel.text())
                self.assertTrue(wb._last_export_error)

                # Directory path itself -> OSError caught cleanly
                self.assertFalse(wb.export_svg_to_file(td))
                self.assertIn("导出 SVG 失败", wb.noticeLabel.text())
        finally:
            self._close_wb(wb)


if __name__ == "__main__":
    unittest.main()
