# coding:utf-8
"""Repeatable CPU picking and drag-update benchmark for DrawingView (design §2.4 & §9.3)."""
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
from qfluentwidgets.components.vispy.drawing.geometry import translate_primitive_data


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
    # Force index build once before timed loop (matches steady state after load)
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


def bench_drag_20_of_1000(warmup: int = 10, trials: int = 120):
    total = 1000
    items = []
    style = StyleData()
    for i in range(total):
        x = float((i % 40) * 3)
        y = float((i // 40) * 3)
        if i % 2 == 0:
            items.append(RectangleData(pos=(x, y), size=(2.0, 1.5), style=style))
        else:
            items.append(LineData(points=np.array([[x, y], [x + 2.0, y + 1.0]], dtype=np.float64), style=style))
    selected = items[:20]
    for _ in range(warmup):
        _ = [translate_primitive_data(it, 1.2, -0.5) for it in selected]
    samples = []
    for step in range(trials):
        t0 = time.perf_counter()
        _ = [translate_primitive_data(it, step * 0.1, -step * 0.05) for it in selected]
        samples.append((time.perf_counter() - t0) * 1000.0)
    return statistics.median(samples), _percentile(samples, 95), max(samples)


def main():
    print(f"ENV: Python {platform.python_version()} | NumPy {np.__version__} | OS {platform.platform()} | CPU {platform.processor() or os.cpu_count()}")
    print("Blank pick benchmark (warmup=10, trials=120, scale=0.05):")
    for n in (100, 1000, 10000):
        med, p95, mx = bench_blank_pick(n)
        print(f"  segments={n:>6d} | median={med:.3f} ms | p95={p95:.3f} ms | max={mx:.3f} ms")
    med, p95, mx = bench_dense_overlap_pick(1000)
    print(f"Dense overlap pick (1000 segs) | median={med:.3f} ms | p95={p95:.3f} ms | max={mx:.3f} ms")
    med, p95, mx = bench_drag_20_of_1000()
    print(f"Drag preview compute (20 of 1000 mixed, CPU only) | median={med:.3f} ms | p95={p95:.3f} ms | max={mx:.3f} ms")


if __name__ == "__main__":
    main()
