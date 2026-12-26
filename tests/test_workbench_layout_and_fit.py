# coding:utf-8
"""Regression tests for DrawingViewWorkbench layout (1440x900 & 1280x800),
initial aspect-preserving fit, user zoom preservation, and Gallery metadata.
"""

from __future__ import annotations

import importlib.util
import inspect
import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from examples.liber_gallery import catalog, custom_items
from examples.liber_gallery.gallery_window import LiberGalleryWindow
from tests._drawing_helpers import ensure_qapp

HAS_VISPY = importlib.util.find_spec("vispy") is not None


def _flush(ms: int = 30) -> None:
    QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app = QApplication.instance()
    if app is not None:
        app.processEvents()


def _is_world_rect_visible(wb, x0: float, y0: float, x1: float, y1: float) -> bool:
    cv = wb.drawingWidget.canvas
    r = cv.view.camera.rect
    return (
        r.left <= x0
        and (r.left + r.width) >= x1
        and r.bottom <= y0
        and (r.bottom + r.height) >= y1
    )


def _assert_isotropic(test_case, wb, label: str) -> None:
    cv = wb.drawingWidget.canvas
    r = cv.view.camera.rect
    cw, ch = wb._current_canvas_size()
    wpp_x = float(r.width) / max(1.0, float(cw))
    wpp_y = float(r.height) / max(1.0, float(ch))
    test_case.assertAlmostEqual(
        wpp_x / max(1e-9, wpp_y),
        1.0,
        delta=0.02,
        msg=f"Aspect distortion at {label}: canvas={cw}x{ch}, rect={r.width:.3f}x{r.height:.3f}",
    )


@unittest.skipUnless(HAS_VISPY, "需要 vispy 可选依赖")
class TestWorkbenchLayoutAndFit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = ensure_qapp()

    def _open_in_gallery(self, width: int, height: int) -> LiberGalleryWindow:
        win = LiberGalleryWindow(initialEntryId="number-box", cacheMode="none")
        win.resize(width, height)
        win.show()
        _flush(40)
        self.assertTrue(win.selectItem("vispy-2d-3d-drawing/drawing-view-workbench"))
        _flush(80)
        return win

    def _close_win(self, win: LiberGalleryWindow) -> None:
        win.cleanup() if hasattr(win, "cleanup") else None
        win.close()
        win.deleteLater()
        _flush(20)

    def test_gallery_1440x900_and_1280x800_layout_and_initial_fit(self) -> None:
        for w, h in ((1440, 900), (1280, 800)):
            with self.subTest(size=f"{w}x{h}"):
                win = self._open_in_gallery(w, h)
                try:
                    wb = win.currentPreview().wb
                    # 1. Scrollable panels prevent button overlap & color swatch squishing
                    self.assertTrue(hasattr(wb, "toolRailScroll"))
                    self.assertTrue(hasattr(wb, "sidePanelScroll"))
                    self.assertGreaterEqual(wb.toolRail.width(), 72)
                    self.assertGreaterEqual(wb.sidePanel.width(), 280)

                    # Every left tool button preserves readable height (no squishing/overlap)
                    for tid, btn in wb.toolButtons.items():
                        self.assertGreaterEqual(btn.height(), 44, f"{tid} squished: {btn.height()}")
                    self.assertGreaterEqual(wb.helpBtn.height(), 44)

                    # Verify consecutive buttons do not overlap vertically inside scroll inner widget
                    ordered_btns = sorted(
                        list(wb.toolButtons.values()) + [wb.helpBtn],
                        key=lambda b: b.geometry().top(),
                    )
                    for a, b in zip(ordered_btns, ordered_btns[1:]):
                        self.assertLessEqual(a.geometry().bottom(), b.geometry().top())

                    # Right stroke/fill color controls keep full readable height
                    self.assertGreaterEqual(wb.strokeSwatch.height(), 28)
                    self.assertGreaterEqual(wb.fillSwatch.height(), 28)
                    self.assertGreaterEqual(wb.strokeWidthSpin.height(), 26)
                    self.assertGreaterEqual(wb.alphaSpin.height(), 26)

                    # 2. Entire warehouse (0..22, 0..15.05) AND selected zone_a (1.75..7.75, 2.50..6.10) visible!
                    self.assertTrue(
                        _is_world_rect_visible(wb, 0.0, 0.0, 22.0, 15.05),
                        f"Warehouse clipped at {w}x{h}: rect={wb.drawingWidget.canvas.view.camera.rect}",
                    )
                    self.assertTrue(
                        _is_world_rect_visible(wb, 1.75, 2.50, 7.75, 6.10),
                        f"zone_a clipped at {w}x{h}: rect={wb.drawingWidget.canvas.view.camera.rect}",
                    )
                    # Data layer contract attribute is set
                    self.assertEqual(getattr(wb.drawingWidget.canvas, "default_drawing_layer_id", None), "zones")
                    # Isotropic metric scale (no horizontal/vertical distortion) at settled size
                    _assert_isotropic(self, wb, f"{w}x{h} initial")

                    # Toggling rect tool shows engInputBar & shrinks canvas height -> stays isotropic!
                    wb.set_tool("rect")
                    _flush(60)
                    _assert_isotropic(self, wb, f"{w}x{h} rect tool")
                    self.assertTrue(_is_world_rect_visible(wb, 0.0, 0.0, 22.0, 15.05))
                finally:
                    self._close_win(win)

    def test_resize_preserves_user_zoom_and_edits(self) -> None:
        win = self._open_in_gallery(1440, 900)
        try:
            wb = win.currentPreview().wb
            cv = wb.drawingWidget.canvas

            # Make an edit on zone_a
            wb.drawingWidget.updatePrimitive("zone_a", pos=(2.25, 3.00))
            _flush()
            edited_pos = wb.drawingWidget.getPrimitiveSnapshot("zone_a").pos
            self.assertEqual(edited_pos, (2.25, 3.00))

            # User zooms in
            before_w = float(cv.view.camera.rect.width)
            wb._zoom_by(2.0)
            _flush()
            zoomed_rect = cv.view.camera.rect
            zoomed_cw, zoomed_ch = wb._current_canvas_size()
            zoomed_cx = float(zoomed_rect.left) + float(zoomed_rect.width) * 0.5
            zoomed_cy = float(zoomed_rect.bottom) + float(zoomed_rect.height) * 0.5
            zoomed_wpp = float(zoomed_rect.width) / max(1.0, float(zoomed_cw))
            self.assertLess(float(zoomed_rect.width), before_w * 0.6)

            # Resize window -> user center, zoom level, isotropic aspect, AND edit must be preserved!
            win.resize(1280, 800)
            _flush(80)
            after_rect = cv.view.camera.rect
            after_cw, after_ch = wb._current_canvas_size()
            after_cx = float(after_rect.left) + float(after_rect.width) * 0.5
            after_cy = float(after_rect.bottom) + float(after_rect.height) * 0.5
            after_wpp = float(after_rect.width) / max(1.0, float(after_cw))
            self.assertAlmostEqual(after_cx, zoomed_cx, places=3)
            self.assertAlmostEqual(after_cy, zoomed_cy, places=3)
            self.assertAlmostEqual(after_wpp, zoomed_wpp, delta=zoomed_wpp * 0.02)
            _assert_isotropic(self, wb, "after user zoom resize")
            self.assertEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").pos, (2.25, 3.00))

            # Toggling rect tool after user zoom also keeps center + zoom level + isotropic scale
            wb.set_tool("rect")
            _flush(60)
            after_tool_rect = cv.view.camera.rect
            t_cw, t_ch = wb._current_canvas_size()
            self.assertAlmostEqual(float(after_tool_rect.left) + float(after_tool_rect.width) * 0.5, zoomed_cx, places=3)
            self.assertAlmostEqual(float(after_tool_rect.bottom) + float(after_tool_rect.height) * 0.5, zoomed_cy, places=3)
            self.assertAlmostEqual(float(after_tool_rect.width) / max(1.0, float(t_cw)), zoomed_wpp, delta=zoomed_wpp * 0.02)
            _assert_isotropic(self, wb, "after user zoom + rect tool")

            # Explicit fit_view brings everything back in view without resetting edit
            wb.fit_view()
            _flush()
            self.assertTrue(_is_world_rect_visible(wb, 0.0, 0.0, 22.0, 15.05))
            _assert_isotropic(self, wb, "explicit fit_view")
            self.assertEqual(wb.drawingWidget.getPrimitiveSnapshot("zone_a").pos, (2.25, 3.00))
        finally:
            self._close_win(win)

    def test_gallery_drawing_metadata_matches_real_classes(self) -> None:
        from qfluentwidgets import DrawingView, InteractiveDrawingWidget, VispyWidget2D, VispyWidget3D
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        specs = {s["targetKey"]: s for s in custom_items.SPECS["vispy-2d-3d-drawing"]}

        # DrawingViewWorkbench must NOT list nonexistent stateChanged / cursorMoved / toastRequested signals
        wb_meta = specs["drawing-view-workbench"]
        for fake in ("stateChanged", "cursorMoved", "toastRequested"):
            self.assertNotIn(fake, wb_meta["signals"])
        for real_m in ("set_tool", "reset_demo_scene", "export_svg_string", "undo", "redo", "shutdown"):
            self.assertTrue(callable(getattr(DrawingViewWorkbench, real_m, None)))

        # InteractiveDrawingWidget.addRectangle takes (pos, size), NOT (p1, p2)
        idw_meta = specs["interactive-drawing-widget"]
        self.assertIn("addRectangle(pos, size", idw_meta["methods"])
        self.assertNotIn("addRectangle(p1, p2)", idw_meta["methods"])
        params = list(inspect.signature(InteractiveDrawingWidget.addRectangle).parameters.keys())
        self.assertEqual(params[:3], ["self", "pos", "size"])
        for sig_name in ("primitiveAdded", "primitiveRemoved", "selectionChanged", "interactionModeChanged"):
            self.assertIn(sig_name, idw_meta["signals"])

        # DrawingView signature includes legacy_defaults
        dv_meta = specs["drawing-view"]
        self.assertIn("legacy_defaults", dv_meta["signature"])
        self.assertIn("legacy_defaults", inspect.signature(DrawingView.__init__).parameters)

        # VispyWidget2D / 3D signals match actual class Signal descriptors
        for key, cls in (("vispy-widget-2d", VispyWidget2D), ("vispy-widget-3d", VispyWidget3D)):
            sigs = [k for k, v in cls.__dict__.items() if type(v).__name__ == "Signal"]
            for sname in sigs:
                self.assertIn(sname, specs[key]["signals"])

        # Legacy catalog entry also corrected
        cat_entry = next(e for e in catalog.CATALOG if e["id"] == "vispy-2d-3d-drawing")
        self.assertIn("visualAdded", cat_entry["signals"])
        self.assertIn("primitiveAdded", cat_entry["signals"])
        self.assertIn("legacy_defaults", cat_entry["signature"])
        self.assertIn("addRectangle(pos, size", cat_entry["methods"])


if __name__ == "__main__":
    unittest.main()
