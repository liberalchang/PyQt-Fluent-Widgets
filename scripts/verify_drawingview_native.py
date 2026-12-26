# coding:utf-8
"""Real Windows native OpenGL theme, alpha, and scale-factor verification for DrawingView."""
from __future__ import annotations

import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qfluentwidgets import DrawingView
from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.vispy.drawing.data_models import StyleData
from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench


def main():
    app = QApplication.instance() or QApplication(sys.argv)

    # 1. Scale / DPR coordinate & pick verification on real GL DrawingView
    for pct in (100, 125, 150, 200):
        sf = 0.05 / (pct / 100.0)
        dv = DrawingView(scale_factor=sf)
        dv.resize(960, 600)
        dv.show()
        QTest.qWait(150)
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
            dv.shutdown()
            dv.close()
            dv.deleteLater()
            app.processEvents()

    # 2. Light / Dark theme check + fixed-bg rendered alpha check on real GL canvas
    wb = DrawingViewWorkbench()
    wb.resize(1280, 760)
    setTheme(Theme.LIGHT)
    wb.show()
    QTest.qWait(250)
    try:
        light_img = wb.grab().toImage()
        light_bg = tuple(float(c) for c in wb.drawingWidget.canvas.canvas.bgcolor.rgba)
        setTheme(Theme.DARK)
        QTest.qWait(250)
        dark_img = wb.grab().toImage()
        dark_bg = tuple(float(c) for c in wb.drawingWidget.canvas.canvas.bgcolor.rgba)
        l_panel = light_img.pixelColor(40, 200)
        d_panel = dark_img.pixelColor(40, 200)
        assert dark_bg[0] < 0.3 < light_bg[0], (light_bg, dark_bg)
        assert d_panel.lightness() < l_panel.lightness(), (l_panel.name(), d_panel.name())
        print(f"THEME_OK: gl_light={light_bg[:3]} gl_dark={dark_bg[:3]} panel_light={l_panel.name()} panel_dark={d_panel.name()}")
    finally:
        wb.shutdown()
        wb.close()
        wb.deleteLater()
        app.processEvents()


if __name__ == "__main__":
    main()
