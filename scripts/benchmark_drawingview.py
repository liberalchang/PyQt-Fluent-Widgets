# coding:utf-8
"""Repeatable CPU picking and real end-to-end GL drag-to-frame benchmark (design §2.4 & §9.3)."""
from __future__ import annotations

import os
import platform
import statistics
import sys
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np

from qfluentwidgets.components.vispy.drawing.data_models import LineData, RectangleData, StyleData
from qfluentwidgets.components.vispy.drawing.layer_manager import LayerManager, Primitive
from qfluentwidgets.components.vispy.drawing.selection_manager import SelectionManager


class _BenchCS:
    def __init__(self, scale_factor: float = 0.05):
        self.scale_factor = scale_factor

    def screenToWorld(self, x: float, y: float):
        return (x * self.scale_factor, -y * self.scale_factor)

    def worldToScreen(self, wx: float, wy: float):
        return (wx / self.scale_factor, -wy / self.scale_factor)

    def distanceScreenToWorld(self, d: float) -> float:
        return d * self.scale_factor

    def distanceWorldToScreen(self, d: float) -> float:
        return d / self.scale_factor


def _percentile(values, p: float) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return s[idx]


def bench_blank_pick(count: int, warmup: int = 10, trials: int = 120):
    lm = LayerManager()
    cs = _BenchCS(scale_factor=0.05)
    sm = SelectionManager(lm, cs, parent_view=None)
    style = StyleData()
    for i in range(count):
        x0 = float(i % 100)
        y0 = float(i // 100)
        pts = np.array([[x0, y0], [x0 + 0.6, y0 + 0.6]], dtype=np.float32)
        ld = LineData(points=pts, style=style)
        lm.addPrimitive(Primitive(id=ld.id, data=ld, visual=None))
    sm.pickPrimitive(-5.0, -5.0)
    for _ in range(warmup):
        sm.pickPrimitive(-5.0, -5.0)
    samples = []
    for _ in range(trials):
        t0 = time.perf_counter()
        res = sm.pickPrimitive(-5.0, -5.0)
        samples.append((time.perf_counter() - t0) * 1000.0)
        assert res is None
    return statistics.median(samples), _percentile(samples, 95), max(samples)


def bench_dense_overlap_pick(count: int = 1000, warmup: int = 10, trials: int = 120):
    lm = LayerManager()
    cs = _BenchCS(scale_factor=0.05)
    sm = SelectionManager(lm, cs, parent_view=None)
    style = StyleData()
    for i in range(count):
        off = (i % 10) * 0.05
        pts = np.array([[0.0, off], [10.0, off + 5.0]], dtype=np.float32)
        ld = LineData(points=pts, style=style)
        lm.addPrimitive(Primitive(id=ld.id, data=ld, visual=None))
    sm.pickPrimitive(5.0, 2.5)
    for _ in range(warmup):
        sm.pickPrimitive(5.0, 2.5)
    samples = []
    for _ in range(trials):
        t0 = time.perf_counter()
        res = sm.pickPrimitive(5.0, 2.5)
        samples.append((time.perf_counter() - t0) * 1000.0)
        assert res is not None
    return statistics.median(samples), _percentile(samples, 95), max(samples)


def bench_gl_drag_20_of_1000(warmup: int = 10, trials: int = 60):
    """Measure batched 2D GL drag preview + frame draw on 1,000 mixed objects.

    Reports three separate honest metrics:
    1) ``preview_only``: CPU slice update + batched highlight update + GPU VBO upload
    2) ``preview_plus_draw``: end-to-end input -> GL frame draw (``_draw_scene()``, no readback stall)
    3) ``preview_plus_render``: full ``canvas.render()`` including synchronous ``glReadPixels`` readback
    """
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget

    app = QApplication.instance() or QApplication([])
    w = InteractiveDrawingWidget(scale_factor=0.05)
    w.resize(1024, 640)
    w.show()
    QTest.qWait(200)
    try:
        cv = w.canvas
        cv.view.camera.rect = (-5.0, -5.0, 130.0, 85.0)
        st = StyleData(fillColor=(0.2, 0.5, 0.9, 0.4), borderColor=(0.1, 0.4, 0.8, 1.0))
        ids = []
        with cv.batch_build():
            for i in range(1000):
                x = float((i % 40) * 3)
                y = float((i // 40) * 3)
                if i % 2 == 0:
                    ids.append(cv.addPrimitive(RectangleData(pos=(x, y), size=(2.0, 1.5), style=st.copy()), record_history=False))
                else:
                    ids.append(cv.addPrimitive(LineData(points=np.array([[x, y], [x + 2.0, y + 1.0]], dtype=np.float32), style=st.copy()), record_history=False))
        selected = ids[:20]
        cv.selection_manager.setSelection(selected)

        # Warmup
        for k in range(warmup):
            cv._onDragPreviewMoved(selected, 0.5 * k, 0.2 * k)
            cv.canvas._draw_scene()
            app.processEvents()

        preview_ms, draw_e2e_ms, readback_ms = [], [], []
        for k in range(trials):
            t0 = time.perf_counter()
            cv._onDragPreviewMoved(selected, 0.5 * (k + 1), -0.2 * (k + 1))
            t1 = time.perf_counter()
            cv.canvas._draw_scene()
            t2 = time.perf_counter()
            preview_ms.append((t1 - t0) * 1000.0)
            draw_e2e_ms.append((t2 - t0) * 1000.0)

        for k in range(min(20, trials)):
            t0 = time.perf_counter()
            cv._onDragPreviewMoved(selected, 0.5 * (k + 1), 0.2 * (k + 1))
            _ = cv.canvas.render()
            readback_ms.append((time.perf_counter() - t0) * 1000.0)

        cv._onDragCancelled(selected)
        return {
            "preview_only": (statistics.median(preview_ms), _percentile(preview_ms, 95), max(preview_ms)),
            "preview_plus_draw": (statistics.median(draw_e2e_ms), _percentile(draw_e2e_ms, 95), max(draw_e2e_ms)),
            "preview_plus_render": (statistics.median(readback_ms), _percentile(readback_ms, 95), max(readback_ms)),
        }
    finally:
        w.shutdown()
        w.close()
        w.deleteLater()
        app.processEvents()


def bench_large_layer_ops(count: int = 1000):
    """Benchmark batch add, non-batch add (100), select, multi-style update, layer toggle, and bulk delete."""
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget

    app = QApplication.instance() or QApplication([])
    w = InteractiveDrawingWidget(scale_factor=0.05)
    w.resize(1024, 640)
    w.show()
    QTest.qWait(80)
    results = {}
    try:
        cv = w.canvas
        st = StyleData(fillColor=(0.2, 0.5, 0.9, 0.4), borderColor=(0.1, 0.4, 0.8, 1.0))

        # Non-batch add 100
        nb_ids = []
        t0 = time.perf_counter()
        for i in range(100):
            x, y = float((i % 20) * 3), float((i // 20) * 3)
            nb_ids.append(cv.addPrimitive(RectangleData(pos=(x, y), size=(2.0, 1.5), style=st.copy()), record_history=False))
        results["non_batch_add_100_ms"] = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        cv.removePrimitives(nb_ids, record_history=False)
        results["delete_100_ms"] = (time.perf_counter() - t0) * 1000.0

        # Batch add 1,000 mixed
        ids = []
        t0 = time.perf_counter()
        with cv.batch_build():
            for i in range(count):
                x, y = float((i % 40) * 3), float((i // 40) * 3)
                if i % 2 == 0:
                    ids.append(cv.addPrimitive(RectangleData(pos=(x, y), size=(2.0, 1.5), style=st.copy()), record_history=False))
                else:
                    ids.append(cv.addPrimitive(LineData(points=np.array([[x, y], [x + 2.0, y + 1.0]], dtype=np.float32), style=st.copy()), record_history=False))
        results[f"batch_add_{count}_ms"] = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        cv.selection_manager.setSelection(ids)
        results[f"select_{count}_ms"] = (time.perf_counter() - t0) * 1000.0

        rect_ids = [ids[i] for i in range(0, min(count, 100), 2)]
        cv.selection_manager.setSelection(rect_ids)
        t0 = time.perf_counter()
        w.applyCommonStyleChanges({"fillColor": (0.8, 0.2, 0.3, 0.6)})
        results["style_update_50_ms"] = (time.perf_counter() - t0) * 1000.0

        lid = cv.layer_manager.getAllLayers()[0].id
        t0 = time.perf_counter()
        w.setLayerVisible(lid, False)
        results[f"layer_hide_{count}_ms"] = (time.perf_counter() - t0) * 1000.0
        t0 = time.perf_counter()
        w.setLayerVisible(lid, True)
        results[f"layer_show_{count}_ms"] = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        cv.removePrimitives(ids, record_history=False)
        results[f"delete_{count}_ms"] = (time.perf_counter() - t0) * 1000.0
    finally:
        w.shutdown()
        w.close()
        w.deleteLater()
        app.processEvents()
    return results


def bench_workbench_ops():
    """Benchmark demo/blank switch, idle mousemove, overlay repaint, theme switch, and SVG export (1,000 objs)."""
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from qfluentwidgets.common.config import Theme
    from qfluentwidgets.common.style_sheet import setTheme
    from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

    app = QApplication.instance() or QApplication([])
    wb = DrawingViewWorkbench()
    wb.resize(1280, 800)
    wb.show()
    QTest.qWait(100)
    out = {}
    try:
        t0 = time.perf_counter()
        wb.new_blank_scene()
        out["demo_to_blank_ms"] = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        wb.reset_demo_scene()
        out["blank_to_demo_ms"] = (time.perf_counter() - t0) * 1000.0

        idle_mv = []
        for k in range(30):
            t0 = time.perf_counter()
            wb._on_canvas_mouse_moved((300 + k * 5, 300), (5.0 + k * 0.1, 6.0))
            idle_mv.append((time.perf_counter() - t0) * 1000.0)
        out["idle_mousemove_p95_ms"] = _percentile(idle_mv, 95)

        ov_times = []
        for k in range(15):
            t0 = time.perf_counter()
            wb.overlay.repaint()
            ov_times.append((time.perf_counter() - t0) * 1000.0)
        out["overlay_repaint_median_ms"] = statistics.median(ov_times)
        out["overlay_repaint_p95_ms"] = _percentile(ov_times, 95)

        t0 = time.perf_counter()
        setTheme(Theme.DARK)
        app.processEvents()
        out["theme_dark_ms"] = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        setTheme(Theme.LIGHT)
        app.processEvents()
        out["theme_light_ms"] = (time.perf_counter() - t0) * 1000.0

        cv = wb.drawingWidget.canvas
        st = StyleData(fillColor=(0.2, 0.5, 0.9, 0.4), borderColor=(0.1, 0.4, 0.8, 1.0))
        with cv.batch_build():
            for i in range(1000):
                x, y = float((i % 40) * 3), float((i // 40) * 3)
                cv.addPrimitive(RectangleData(pos=(x, y), size=(2.0, 1.5), style=st.copy()), layer_id="zones", record_history=False)
        t0 = time.perf_counter()
        svg = wb.export_svg_string()
        out["svg_export_1000_ms"] = (time.perf_counter() - t0) * 1000.0
        out["svg_len"] = float(len(svg))
    finally:
        wb.shutdown()
        wb.close()
        wb.deleteLater()
        app.processEvents()
    return out


def bench_qtest_interaction_steps(steps: int = 10):
    """Measure real QTest drag step latency (move + processEvents) on native Windows.

    Separates ``move`` dispatch from ``processEvents()`` presentation/composition
    and compares ``DrawingViewWorkbench`` (overlay visible/hidden) against plain
    ``InteractiveDrawingWidget`` at the exact same canvas size (890x644) and 640x480.
    """
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qfluentwidgets.components.vispy.drawing.drawing_widget import InteractiveDrawingWidget
    from qfluentwidgets.components.vispy.drawing.interaction_manager import InteractionMode
    from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

    app = QApplication.instance() or QApplication([])

    def _measure_drag(nw, p0: QPoint, p1: QPoint, cv=None):
        cnt = [0]
        orig_draw = cv.canvas._draw_scene if cv is not None else None
        if orig_draw is not None:
            def _wrapped(*a, **kw):
                cnt[0] += 1
                return orig_draw(*a, **kw)
            cv.canvas._draw_scene = _wrapped
        move_ts, proc_ts, tot_ts = [], [], []
        try:
            QTest.mousePress(nw, Qt.LeftButton, Qt.NoModifier, p0)
            app.processEvents()
            cnt[0] = 0
            for i in range(1, steps + 1):
                pt = QPoint(
                    round(p0.x() + (p1.x() - p0.x()) * i / steps),
                    round(p0.y() + (p1.y() - p0.y()) * i / steps),
                )
                t0 = time.perf_counter()
                QTest.mouseMove(nw, pt)
                t1 = time.perf_counter()
                app.processEvents()
                t2 = time.perf_counter()
                move_ts.append((t1 - t0) * 1000.0)
                proc_ts.append((t2 - t1) * 1000.0)
                tot_ts.append((t2 - t0) * 1000.0)
            QTest.mouseRelease(nw, Qt.LeftButton, Qt.NoModifier, p1)
            app.processEvents()
        finally:
            if orig_draw is not None:
                cv.canvas._draw_scene = orig_draw
        return {
            "move_med_ms": statistics.median(move_ts),
            "proc_med_ms": statistics.median(proc_ts),
            "tot_med_ms": statistics.median(tot_ts),
            "paintgl_per_step": cnt[0] / float(max(1, steps)),
        }

    out = {}
    wb = DrawingViewWorkbench(blank=True)
    wb.resize(1280, 800)
    wb.show()
    QTest.qWait(150)
    try:
        cv = wb.drawingWidget.canvas
        cs = cv.coordinate_system
        nw = cv.native_widget
        out["dpr"] = float(wb.devicePixelRatioF())
        try:
            from vispy.gloo import gl
            out["gl_renderer"] = str(gl.glGetParameter(gl.GL_RENDERER))
            out["gl_version"] = str(gl.glGetParameter(gl.GL_VERSION))
        except Exception:
            pass
        wb.set_tool("zone")
        QTest.qWait(40)
        p0 = QPoint(*[round(v) for v in cs.worldToScreen(3.0, 3.0)])
        p1 = QPoint(*[round(v) for v in cs.worldToScreen(9.0, 8.0)])
        out["wb_draw_overlay_visible"] = _measure_drag(nw, p0, p1, cv=cv)

        wb.overlay.hide()
        QTest.qWait(40)
        p2 = QPoint(*[round(v) for v in cs.worldToScreen(11.0, 3.0)])
        p3 = QPoint(*[round(v) for v in cs.worldToScreen(16.0, 8.0)])
        out["wb_draw_overlay_hidden"] = _measure_drag(nw, p2, p3, cv=cv)

        wb.overlay.show()
        wb.set_tool("select")
        wb.drawingWidget.clearSelection()
        QTest.qWait(40)
        z0 = list(cv.document.entities.values())[0].data
        c0 = QPoint(*[round(v) for v in cs.worldToScreen(z0.pos[0] + 1.0, z0.pos[1] + 1.0)])
        c1 = QPoint(*[round(v) for v in cs.worldToScreen(z0.pos[0] + 4.0, z0.pos[1] + 2.0)])
        out["wb_move_overlay_visible"] = _measure_drag(nw, c0, c1, cv=cv)
    finally:
        wb.shutdown()
        wb.close()
        wb.deleteLater()
        app.processEvents()

    for label, sz in (("idw_draw_rect_890x644", (890, 644)), ("idw_draw_rect_640x480", (640, 480))):
        iw = InteractiveDrawingWidget(scale_factor=0.05)
        iw.resize(*sz)
        iw.show()
        QTest.qWait(120)
        try:
            iw.setInteractionMode(InteractionMode.DRAW_RECTANGLE)
            QTest.qWait(30)
            out[label] = _measure_drag(iw.canvas.native_widget, QPoint(60, 60), QPoint(310, 210), cv=iw.canvas)
        finally:
            iw.shutdown()
            iw.close()
            iw.deleteLater()
            app.processEvents()
    return out


def main():
    print(f"ENV: Python {platform.python_version()} | NumPy {np.__version__} | OS {platform.platform()} | CPU {platform.processor() or os.cpu_count()}")
    print("Blank pick benchmark (warmup=10, trials=120, scale=0.05):")
    for n in (100, 1000, 10000):
        med, p95, mx = bench_blank_pick(n)
        print(f"  segments={n:>6d} | median={med:.3f} ms | p95={p95:.3f} ms | max={mx:.3f} ms")
    med, p95, mx = bench_dense_overlap_pick(1000)
    print(f"Dense overlap pick (1000 segs) | median={med:.3f} ms | p95={p95:.3f} ms | max={mx:.3f} ms")
    if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
        res = bench_gl_drag_20_of_1000()
        for k, (md, p95, mx) in res.items():
            print(f"Batched GL drag (20 of 1000 mixed) [{k}] | median={md:.2f} ms | p95={p95:.2f} ms | max={mx:.2f} ms")
        print("Large layer ops (1,000 mixed):")
        for k, v in bench_large_layer_ops(1000).items():
            print(f"  {k}={v:.2f}")
        print("Workbench ops:")
        for k, v in bench_workbench_ops().items():
            print(f"  {k}={v:.2f}")
        print("QTest drag step breakdown (native window):")
        for k, v in bench_qtest_interaction_steps().items():
            if isinstance(v, dict):
                print(
                    f"  {k}: move_med={v['move_med_ms']:.2f} ms | proc_med={v['proc_med_ms']:.2f} ms "
                    f"| tot_med={v['tot_med_ms']:.2f} ms | paintgl_per_step={v['paintgl_per_step']:.2f}"
                )
            else:
                print(f"  {k}={v}")
    else:
        print("Skipping GL drag+render benchmark on offscreen platform.")


if __name__ == "__main__":
    main()
