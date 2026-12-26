# coding:utf-8
"""Real Windows native OpenGL pixel, theme, Esc, and scale-factor verification for DrawingView."""
from __future__ import annotations

import os
import sys
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qfluentwidgets import DrawingView
from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.vispy.drawing.data_models import StyleData
from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench


def _unique_rgb_count(img: np.ndarray) -> int:
    rgb = img[..., :3].reshape(-1, 3)
    return int(len(np.unique(rgb, axis=0)))


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    shot_dir = os.environ.get("DV_SHOT_DIR", "")

    # 1. Blocker A: Painter's order overlapping rects (red inside blue) in InteractiveDrawingWidget
    iw = InteractiveDrawingWidget(scale_factor=0.05)
    iw.resize(640, 480)
    iw.show()
    QTest.qWait(180)
    try:
        iw.canvas.view.camera.rect = (0, -18, 16, 12)
        iw.addRectangle((1, -15), (10, 8), style=StyleData(fillColor=(0.0, 0.0, 1.0, 1.0), borderColor=(0.0, 0.0, 1.0, 1.0)))
        iw.addRectangle((4, -11), (4, 3), style=StyleData(fillColor=(1.0, 0.0, 0.0, 1.0), borderColor=(1.0, 0.0, 0.0, 1.0)))
        img = iw.canvas.canvas.render()
        red_px = int(((img[..., 0] > 200) & (img[..., 1] < 50) & (img[..., 2] < 50)).sum())
        blue_px = int(((img[..., 2] > 200) & (img[..., 0] < 50) & (img[..., 1] < 50)).sum())
        assert red_px > 500 and blue_px > 500, (red_px, blue_px)
        print(f"OVERLAP_OK: red_px={red_px} blue_px={blue_px}")

        # Blocker B: Esc on InteractiveDrawingWidget keeps canvas visible & consumes 1 layer per press
        iw.setInteractionMode(InteractionMode.DRAW_LINE)
        nw = iw.canvas.native_widget
        nw.setFocus()
        QTest.qWait(40)
        iw.canvas.interaction_manager.handleMousePress(100, 100, "left")
        iw.canvas.interaction_manager.handleMousePress(200, 100, "left")
        QTest.keyClick(nw, Qt.Key_Escape)
        QTest.qWait(40)
        assert nw.isVisible() and iw.getInteractionMode() == InteractionMode.DRAW_LINE and len(iw.canvas.interaction_manager._points) == 0
        QTest.keyClick(nw, Qt.Key_Escape)
        QTest.qWait(40)
        assert nw.isVisible() and iw.getInteractionMode() == InteractionMode.MOVE
        print("ESC_IW_OK: canvas remained visible and consumed 1 layer per press")
    finally:
        iw.shutdown(); iw.close(); iw.deleteLater(); app.processEvents()

    # 2. Scale / DPR coordinate & pick verification on real GL DrawingView
    for pct in (100, 125, 150, 200):
        sf = 0.05 / (pct / 100.0)
        dv = DrawingView(scale_factor=sf)
        dv.resize(960, 600)
        dv.show()
        QTest.qWait(120)
        try:
            cv = dv.drawingWidget.canvas
            cv.view.camera.rect = (-10.0, -6.0, 20.0 / (pct / 100.0), 12.0 / (pct / 100.0))
            cs = cv.coordinate_system
            rid = dv.drawingWidget.addRectangle(
                (0.0, 0.0),
                (4.0, 3.0),
                style=StyleData(fillColor=(0.0, 0.6, 1.0, 0.5), borderColor=(0.0, 0.4, 0.9, 1.0)),
            )
            sx, sy = cs.worldToScreen(2.0, 1.5)
            wx, wy = cs.screenToWorld(sx, sy)
            assert abs(wx - 2.0) < 1e-4 and abs(wy - 1.5) < 1e-4
            assert cv.selection_manager.pickPrimitive(wx, wy) == rid
            print(f"SCALE_{pct}%: roundtrip_err=({abs(wx-2.0):.2e},{abs(wy-1.5):.2e}) pick=OK")
        finally:
            dv.shutdown(); dv.close(); dv.deleteLater(); app.processEvents()

    # 3. DrawingViewWorkbench: ALL entities rendered in GL, dark floor NOT gray, Esc safe, screenshots
    wb = DrawingViewWorkbench()
    wb.resize(1280, 760)
    setTheme(Theme.LIGHT)
    wb.show()
    QTest.qWait(250)
    try:
        cv = wb.drawingWidget.canvas
        light_gl = cv.canvas.render()
        light_colors = _unique_rgb_count(light_gl)
        assert light_colors >= 12, f"Expected all demo entities visible, got {light_colors} colors"
        light_pm = wb.grab()
        if shot_dir:
            os.makedirs(shot_dir, exist_ok=True)
            light_pm.save(os.path.join(shot_dir, "wb_light.png"))

        setTheme(Theme.DARK)
        QTest.qWait(250)
        dark_gl = cv.canvas.render()
        dark_colors = _unique_rgb_count(dark_gl)
        # Verify dark floor center pixel is genuinely dark (no white 35% wash!)
        h, w, _ = dark_gl.shape
        floor_px = dark_gl[int(h * 0.55), int(w * 0.35), :3]
        assert int(floor_px.mean()) < 70, f"Dark mode floor too bright: {floor_px}"
        dark_pm = wb.grab()
        if shot_dir:
            dark_pm.save(os.path.join(shot_dir, "wb_dark.png"))

        # Real Esc on workbench native canvas keeps it visible & clears selection without closing
        wb.set_tool("line")
        nw = cv.native_widget
        nw.setFocus()
        QTest.qWait(40)
        QTest.keyClick(nw, Qt.Key_Escape)
        QTest.qWait(40)
        assert nw.isVisible() and wb.current_tool() == "select"
        print(f"WB_OK: light_colors={light_colors} dark_colors={dark_colors} dark_floor_rgb={floor_px.tolist()} esc_visible={nw.isVisible()}")
    finally:
        wb.shutdown(); wb.close(); wb.deleteLater(); app.processEvents()


if __name__ == "__main__":
    main()
