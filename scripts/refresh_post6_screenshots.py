# coding:utf-8
"""Standalone native Windows screenshot refresher for GitHub Pages (v1.11.3.post6).

Design rules:
- Writes ONLY PNG files under docs/site/assets/ and a JSON report under --report-dir.
- NEVER modifies docs/site/asset-dims.js, docs/site/data-*.js, HTML, or existing scripts.
- Enforces Windows native rendering (QT_QPA_PLATFORM=windows) with real OpenGL (Vispy)
  and real QtWebEngine rendering (ECharts / StreamingChatView); disables fallbacks.
- Uses unified Light theme, #009faa accent, Standard density, and Microsoft YaHei font.

Usage:
    set QT_QPA_PLATFORM=windows
    set PYTHONUTF8=1
    set PYTHONPATH=.
    python scripts/refresh_post6_screenshots.py
    python scripts/refresh_post6_screenshots.py --only liber/echarts-chart.png,chat-streaming.png
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

ASSETS_DIR = REPO_ROOT / "docs" / "site" / "assets"
DEFAULT_REPORT_DIR = Path(tempfile.gettempdir()) / "post6-release-op" / "shots-results"


def _ensure_windows_native() -> None:
    plat = os.environ.get("QT_QPA_PLATFORM", "").strip().lower()
    if plat == "offscreen":
        raise RuntimeError("QT_QPA_PLATFORM=offscreen is forbidden for post6 native screenshots.")
    if not plat:
        os.environ["QT_QPA_PLATFORM"] = "windows"


def _png_size(path: Path) -> Tuple[int, int]:
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Invalid PNG: {path}")
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h)


def _image_stats(path: Path) -> Dict[str, Any]:
    import numpy as np
    from PIL import Image

    arr = np.asarray(Image.open(path).convert("RGB"))
    h, w, _ = arr.shape
    flat = arr.reshape(-1, 3)
    # Sample evenly for fast unique RGB estimate
    step = max(1, len(flat) // 25000)
    sampled = flat[::step]
    uniq = int(len(np.unique(sampled, axis=0)))
    std = float(arr.std())
    mean = float(arr.mean())
    # Corner/background coverage ratio
    bg = arr[2, 2].astype(int)
    dist = np.abs(arr.astype(int) - bg).sum(axis=2)
    non_bg_ratio = float((dist > 18).mean())
    return {
        "width": int(w),
        "height": int(h),
        "bytes": int(path.stat().st_size),
        "uniqueColorsSampled": uniq,
        "stdDev": round(std, 2),
        "meanLuma": round(mean, 2),
        "nonBgRatio": round(non_bg_ratio, 4),
    }


def _flush(ms: int = 120) -> None:
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()
    if ms > 0:
        QTest.qWait(ms)
    if app is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()


def _wait_until(predicate: Callable[[], bool], timeout_ms: int = 12000, step_ms: int = 100) -> bool:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    elapsed = 0
    while elapsed < timeout_ms:
        if app is not None:
            app.processEvents()
        if predicate():
            return True
        QTest.qWait(step_ms)
        elapsed += step_ms
    return predicate()


def _wait_js(view, js: str, timeout_ms: int = 8000) -> Any:
    """Evaluate JS inside QWebEngineView and wait briefly for result."""
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    result: Dict[str, Any] = {"done": False, "value": None}

    def _cb(val):
        result["value"] = val
        result["done"] = True

    view.page().runJavaScript(js, _cb)
    app = QApplication.instance()
    elapsed = 0
    while not result["done"] and elapsed < timeout_ms:
        if app is not None:
            app.processEvents()
        QTest.qWait(50)
        elapsed += 50
    return result["value"]


def _cleanup_widget(widget) -> None:
    from PySide6.QtWidgets import QApplication

    if widget is None:
        return
    try:
        cleanup = getattr(widget, "cleanup", None)
        if callable(cleanup):
            cleanup()
        else:
            shutdown = getattr(widget, "shutdown", None)
            if callable(shutdown):
                shutdown()
    except Exception:
        pass
    try:
        widget.close()
    except Exception:
        pass
    try:
        widget.deleteLater()
    except Exception:
        pass
    app = QApplication.instance()
    if app is not None:
        _flush(60)


def _save_grab(widget, out_path: Path, wait_ms: int = 160) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _flush(wait_ms)
    pm = widget.grab()
    if pm.isNull():
        raise RuntimeError(f"Grab returned null pixmap for {out_path}")
    if not pm.save(str(out_path), "PNG"):
        raise RuntimeError(f"Failed saving PNG: {out_path}")


def _set_light_theme() -> None:
    from qfluentwidgets import DensityMode, Theme, resetDesignTokens, setDensity, setReducedMotion, setTheme, setThemeColor

    resetDesignTokens()
    setTheme(Theme.LIGHT)
    setThemeColor("#009faa")
    setDensity(DensityMode.STANDARD)
    setReducedMotion(False)


def _frame_container(child, *, padding: Tuple[int, int, int, int] = (18, 16, 18, 16), bg: str = "#f5f7fa"):
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    host = QWidget()
    host.setObjectName("Post6ShotFrame")
    host.setStyleSheet(f"#Post6ShotFrame {{ background-color: {bg}; }}")
    lay = QVBoxLayout(host)
    lay.setContentsMargins(*padding)
    lay.setSpacing(0)
    lay.addWidget(child)
    return host


def _verify_vispy_backend(scene_view, label: str) -> str:
    backend = getattr(scene_view, "backend", None)
    if backend is None:
        # Check status bar / layer metadata
        layers = scene_view.layers() if hasattr(scene_view, "layers") else []
        if layers:
            b = getattr(layers[0], "backend", None) or getattr(layers[0], "render_backend", None)
            if b:
                backend = str(b)
    if backend is None:
        info = scene_view.status_text() if hasattr(scene_view, "status_text") else ""
        backend = str(info)
    low = str(backend).lower()
    if "fallback" in low or "mock" in low or "none" in low:
        raise RuntimeError(f"[{label}] Non-GL fallback backend detected: {backend}")
    return str(backend)


def _verify_gl_canvas_nonblank(gl_canvas, label: str, min_colors: int = 10) -> int:
    import numpy as np

    img = gl_canvas.render()
    rgb = img[..., :3].reshape(-1, 3)
    uniq = int(len(np.unique(rgb, axis=0)))
    if uniq < min_colors:
        raise RuntimeError(f"[{label}] GL canvas looks blank/flat: only {uniq} unique RGB colors")
    return uniq


# ---------------------------------------------------------------------------
# Capture handlers
# ---------------------------------------------------------------------------

def _make_liber_factory_job(rel_path: str, factory_key: str, size: Tuple[int, int], wait_ms: int = 180, post_hook=None):
    def _run(out_path: Path) -> Dict[str, Any]:
        from examples.liber_gallery.previews import create_preview_widget

        _set_light_theme()
        w = create_preview_widget(factory_key)
        try:
            w.setObjectName("Post6LiberPreview")
            w.setStyleSheet("#Post6LiberPreview { background-color: #f5f7fa; }")
            w.resize(size[0], size[1])
            w.show()
            _flush(wait_ms)
            if post_hook is not None:
                post_hook(w)
                _flush(wait_ms)
            _save_grab(w, out_path, wait_ms=100)
            return {"method": f"examples.liber_gallery.previews:{factory_key}", "backend": "Qt windows"}
        finally:
            _cleanup_widget(w)

    return _run


def _sanitize_scene_sources(scene_view, panel=None) -> None:
    """Replace random temp dir paths in layer metadata with stable relative samples/ paths."""
    import os

    for info in list(getattr(scene_view, "layers", lambda: [])() or []):
        src = str(getattr(info, "source", "") or "")
        if src:
            fname = os.path.basename(src)
            stable = f"samples/{fname}"
            try:
                info.source = stable
            except Exception:
                pass
    # Also update internal layer records if stored separately
    internal_layers = getattr(scene_view, "_layers", None)
    if isinstance(internal_layers, dict):
        for rec in internal_layers.values():
            info_obj = getattr(rec, "info", rec)
            src = str(getattr(info_obj, "source", "") or "")
            if src:
                fname = os.path.basename(src)
                try:
                    info_obj.source = f"samples/{fname}"
                except Exception:
                    pass
    if panel is not None:
        try:
            panel.refresh()
        except Exception:
            pass
        # Fallback: set display text of read-only 'source' editor if still showing temp path
        try:
            pg = getattr(panel, "propertyGrid", None) or getattr(panel, "_grid", None)
            if pg is not None and hasattr(pg, "propertyEditor"):
                ed = pg.propertyEditor("source")
                if ed is not None and hasattr(ed, "text"):
                    cur = str(ed.text() or "")
                    if cur and not cur.startswith("samples/"):
                        fname = os.path.basename(cur)
                        ed.setText(f"samples/{fname}")
        except Exception:
            pass


def _capture_scene_viewer_page(out_path: Path) -> Dict[str, Any]:
    from examples.liber_gallery.pages.scene_viewer_page import SceneViewerPage

    _set_light_theme()
    page = SceneViewerPage(autoLoadSamples=True)
    try:
        page.resize(1360, 800)
        page.show()
        _flush(350)
        layers = page.sceneView.layers()
        if len(layers) < 5:
            raise RuntimeError(f"SceneViewerPage expected >=5 layers, got {len(layers)}")
        _sanitize_scene_sources(page.sceneView, page.propertyPanel)
        page.sceneView.set_camera_state(center=(0.6, 0.2, 0.3), distance=9.2, elevation=26.0, azimuth=42.0)
        _flush(300)
        canvas = getattr(page.sceneView, "_canvas", None)
        gl_colors = _verify_gl_canvas_nonblank(canvas, "scene-viewer-page", min_colors=25) if canvas is not None else -1
        _save_grab(page, out_path, wait_ms=200)
        return {
            "method": "examples.liber_gallery.pages.scene_viewer_page.SceneViewerPage (stable samples/ path)",
            "backend": f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            "layers": len(layers),
            "glUniqueColors": gl_colors,
        }
    finally:
        _cleanup_widget(page)


def _capture_scene_property_panel(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import LayerTransform, ReadOptions, ScenePropertyPanel, VispySceneView, read_asset
    from examples.vispy.m7_scene_viewer_demo import generate_synthetic_samples
    from PySide6.QtWidgets import QHBoxLayout, QWidget

    _set_light_theme()
    tmp = tempfile.TemporaryDirectory(prefix="qfw_post6_prop_")
    scene = None
    panel = None
    outer = QWidget()
    outer.setObjectName("Post6SceneProp")
    outer.setStyleSheet("#Post6SceneProp { background-color: #f5f7fa; }")
    try:
        samples = generate_synthetic_samples(Path(tmp.name))
        lay = QHBoxLayout(outer)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(12)

        scene = VispySceneView(outer)
        pcd_asset = read_asset(samples["pcd"], ReadOptions(sample_step=1))
        scene.add_asset(pcd_asset, transform=LayerTransform(position=(0.0, 0.0, 0.0)), fit=True)

        panel = ScenePropertyPanel(scene, outer, showSearch=True)
        panel.setMinimumWidth(360)
        lay.addWidget(scene, 3)
        lay.addWidget(panel, 2)

        outer.resize(1180, 700)
        outer.show()
        _flush(300)
        _sanitize_scene_sources(scene, panel)
        scene.set_camera_state(center=(0.0, 0.0, 0.2), distance=7.8, elevation=28.0, azimuth=45.0)
        _flush(280)
        canvas = getattr(scene, "_canvas", None)
        gl_colors = _verify_gl_canvas_nonblank(canvas, "scene-property-panel", min_colors=20) if canvas is not None else -1
        _save_grab(outer, out_path, wait_ms=160)
        return {
            "method": "VispySceneView + ScenePropertyPanel (synthetic PCD, stable samples/ path)",
            "backend": f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            "layers": len(scene.layers()),
            "glUniqueColors": gl_colors,
        }
    finally:
        if panel is not None:
            try:
                panel.shutdown()
            except Exception:
                pass
        if scene is not None:
            try:
                scene.shutdown()
            except Exception:
                pass
        _cleanup_widget(outer)
        tmp.cleanup()


def _capture_scene_overlays_measure(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import (
        AxisIndicator,
        CaptionLabel,
        DragOnlySplitter,
        LayerPanel,
        MeasureTool,
        PushButton,
        ReadOptions,
        ScaleBar,
        ViewCube,
        VispySceneView,
        read_asset,
    )
    from examples.vispy.m7_scene_viewer_demo import generate_synthetic_samples
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    tmp = tempfile.TemporaryDirectory(prefix="qfw_post6_overlays_")
    outer = QWidget()
    outer.setObjectName("Post6SceneOverlays")
    outer.setStyleSheet("#Post6SceneOverlays { background-color: #f5f7fa; }")
    scene = None
    layers = None
    measure = None
    try:
        root = QVBoxLayout(outer)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        scene = VispySceneView(outer)
        layers = LayerPanel(scene, outer)
        layers.setMinimumWidth(260)
        layers.setMaximumWidth(300)

        samples = generate_synthetic_samples(Path(tmp.name))
        scene.add_asset(read_asset(samples["pcd"], ReadOptions(sample_step=2)))
        scene.add_asset(read_asset(samples["stl"]))
        scene.add_asset(read_asset(samples["ply"]))
        _sanitize_scene_sources(scene, None)

        splitter = DragOnlySplitter(Qt.Horizontal, outer)
        splitter.setHandleWidth(6)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(layers)

        right = QWidget(splitter)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        rl.addWidget(scene, 1)

        hud = QHBoxLayout()
        hud.setContentsMargins(6, 0, 6, 0)
        hud.setSpacing(10)
        hud.addWidget(AxisIndicator(scene, right))
        hud.addWidget(ViewCube(scene, right))
        hud.addStretch(1)
        hud.addWidget(ScaleBar(scene, unit="m", parent=right))
        rl.addLayout(hud)

        measure = MeasureTool(scene, unit="m", parent=right)
        # Position endpoints in front of models so labels sit in clean open space
        measure.add_point((-3.5, -3.8, 0.0))
        measure.add_point((3.5, -3.8, 0.0))

        mbar = QHBoxLayout()
        summary = CaptionLabel("测距：2 点 · 7.000 m", right)
        measure.measurementChanged.connect(lambda d: summary.setText(f"测距：{d['point_count']} 点 · {d['formatted_total']}"))
        mbar.addWidget(summary, 1)
        mbar.addWidget(PushButton("添加测距点", right))
        mbar.addWidget(PushButton("清除测距", right))
        rl.addLayout(mbar)

        splitter.addWidget(right)
        splitter.setSizes([275, 920])
        root.addWidget(splitter, 1)

        outer.resize(1260, 740)
        outer.show()
        _flush(300)
        scene.set_camera_state(center=(0.2, -0.8, 0.2), distance=13.5, elevation=32.0, azimuth=18.0)
        _flush(280)
        canvas = getattr(scene, "_canvas", None)
        gl_colors = _verify_gl_canvas_nonblank(canvas, "scene-overlays-measure", min_colors=25) if canvas is not None else -1
        _save_grab(outer, out_path, wait_ms=160)
        return {
            "method": "VispySceneView + LayerPanel + AxisIndicator + ViewCube + ScaleBar + MeasureTool",
            "backend": f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            "layers": len(scene.layers()),
            "glUniqueColors": gl_colors,
        }
    finally:
        if layers is not None:
            try:
                layers.unbind_scene()
            except Exception:
                pass
        if measure is not None:
            try:
                measure.destroy()
            except Exception:
                pass
        if scene is not None:
            try:
                scene.shutdown()
            except Exception:
                pass
        _cleanup_widget(outer)
        tmp.cleanup()


def _capture_drawing_workbench(blank: bool) -> Callable[[Path], Dict[str, Any]]:
    def _run(out_path: Path) -> Dict[str, Any]:
        from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

        _set_light_theme()
        wb = DrawingViewWorkbench()
        try:
            wb.resize(1280, 760)
            wb.show()
            _flush(320)
            if blank:
                wb.new_blank_scene()
                _flush(300)
            canvas = wb.drawingWidget.canvas.canvas
            if blank:
                img = canvas.render()
                gl_colors = int(len(__import__("numpy").unique(img[..., :3].reshape(-1, 3), axis=0)))
                if not wb.is_blank_scene():
                    raise RuntimeError("DrawingViewWorkbench did not enter blank scene mode")
            else:
                gl_colors = _verify_gl_canvas_nonblank(canvas, "drawing-workbench-demo", min_colors=12)
            _save_grab(wb, out_path, wait_ms=180)
            return {
                "method": f"DrawingViewWorkbench ({'blank' if blank else 'warehouse demo'})",
                "backend": f"windows native OpenGL (vispy {__import__('vispy').__version__})",
                "glUniqueColors": gl_colors,
            }
        finally:
            _cleanup_widget(wb)

    return _run


def _capture_echarts_liber(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets.components.charts import ChartManager, EChartsWidget
    from qfluentwidgets import CaptionLabel, CardWidget, StatusBadge, StatusLevel, StrongBodyLabel
    from examples.liber_gallery.previews import _build_demo_echarts_option
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6EchartsLiber")
    outer.setStyleSheet("#Post6EchartsLiber { background-color: #f5f7fa; }")
    mgr = ChartManager()
    chart = None
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 14, 18, 16)
        cl.setSpacing(8)
        cl.addWidget(StrongBodyLabel("EChartsWidget / ChartManager", card))
        cl.addWidget(CaptionLabel("统一管理 ECharts 实例生命周期，自动同步 Fluent 亮/暗主题与强调色。", card))
        cl.addWidget(StatusBadge("WebEngine 实时渲染", level=StatusLevel.SUCCESS, parent=card, showDot=True))

        chart = EChartsWidget(card)
        chart.setMinimumHeight(380)
        cfg = _build_demo_echarts_option(is_dark=False)
        cfg["animation"] = False
        cfg["grid"] = {"left": 56, "right": 32, "top": 52, "bottom": 44}
        mgr.register_chart("gallery_demo", chart, cfg)
        chart.setOption(cfg)
        cl.addWidget(chart, 1)
        lay.addWidget(card, 1)

        outer.resize(960, 560)
        outer.show()
        ok = _wait_until(lambda: bool(getattr(chart, "isLoaded", False)), timeout_ms=15000)
        if not ok:
            raise RuntimeError("EChartsWidget failed to finish loading within 15s")
        # Wait for ECharts canvas to actually paint
        _flush(900)
        has_canvas = _wait_js(chart, "!!(document.querySelector('canvas') && document.querySelector('canvas').width > 100)")
        if not has_canvas:
            # Re-push option once in case JS bridge came up right after
            chart.setOption(cfg)
            _flush(900)
            has_canvas = _wait_js(chart, "!!(document.querySelector('canvas') && document.querySelector('canvas').width > 100)")
        if not has_canvas:
            raise RuntimeError("EChartsWidget canvas did not initialize")
        _save_grab(outer, out_path, wait_ms=200)
        return {
            "method": "EChartsWidget + ChartManager (real QtWebEngine)",
            "backend": "windows QtWebEngine Chromium",
            "webCanvasReady": bool(has_canvas),
        }
    finally:
        try:
            mgr.unregister_chart("gallery_demo")
            mgr.clear_all()
        except Exception:
            pass
        _cleanup_widget(outer)


def _capture_echarts_view(out_path: Path) -> Dict[str, Any]:
    """Preset charts overview with clean unclipped axes (no bottom truncation)."""
    from qfluentwidgets.components.charts import ChartManager, EChartsWidget
    from PySide6.QtWidgets import QGridLayout, QVBoxLayout, QWidget
    from qfluentwidgets import CardWidget, StrongBodyLabel, SubtitleLabel

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6EchartsView")
    outer.setStyleSheet("#Post6EchartsView { background-color: #f5f7fa; }")
    mgr = ChartManager()
    charts: List[EChartsWidget] = []
    try:
        root = QVBoxLayout(outer)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)
        root.addWidget(SubtitleLabel("ChartManager 预设图表示例", outer))

        grid = QGridLayout()
        grid.setSpacing(14)
        presets = [
            ("基础折线图", {
                "animation": False,
                "grid": {"left": 48, "right": 20, "top": 36, "bottom": 40},
                "xAxis": {"type": "category", "data": ["1日", "2日", "3日", "4日", "5日", "6日"]},
                "yAxis": {"type": "value"},
                "series": [{"type": "line", "data": [120, 200, 150, 80, 70, 110], "smooth": False, "itemStyle": {"color": "#009faa"}, "lineStyle": {"width": 2.5, "color": "#009faa"}}],
            }),
            ("平滑面积图", {
                "animation": False,
                "grid": {"left": 52, "right": 20, "top": 36, "bottom": 40},
                "xAxis": {"type": "category", "data": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]},
                "yAxis": {"type": "value"},
                "series": [{"type": "line", "data": [820, 932, 901, 934, 1290, 1330, 1320], "smooth": True, "itemStyle": {"color": "#10b981"}, "areaStyle": {"color": "rgba(16,185,129,0.18)"}}],
            }),
            ("分类柱状图", {
                "animation": False,
                "grid": {"left": 48, "right": 20, "top": 36, "bottom": 40},
                "xAxis": {"type": "category", "data": ["输入", "数据", "导航", "布局", "反馈", "绘图"]},
                "yAxis": {"type": "value"},
                "series": [{"type": "bar", "data": [24, 38, 19, 15, 29, 14], "itemStyle": {"color": "#009faa", "borderRadius": [4, 4, 0, 0]}}],
            }),
            ("环形分布图", {
                "animation": False,
                "series": [{
                    "type": "pie", "radius": ["42%", "70%"], "center": ["50%", "52%"],
                    "label": {"formatter": "{b}\n{c}"},
                    "data": [
                        {"value": 17, "name": "官方", "itemStyle": {"color": "#64748b"}},
                        {"value": 36, "name": "二开", "itemStyle": {"color": "#009faa"}},
                        {"value": 12, "name": "绘图/AI", "itemStyle": {"color": "#0ea5e9"}},
                    ],
                }],
            }),
        ]

        for idx, (title, opt) in enumerate(presets):
            card = CardWidget(outer)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(6)
            cl.addWidget(StrongBodyLabel(title, card))
            ec = EChartsWidget(card)
            ec.setMinimumHeight(250)
            mgr.register_chart(f"preset_{idx}", ec, opt)
            ec.setOption(opt)
            charts.append(ec)
            cl.addWidget(ec, 1)
            grid.addWidget(card, idx // 2, idx % 2)

        root.addLayout(grid, 1)
        outer.resize(1240, 720)
        outer.show()
        ok = _wait_until(lambda: all(getattr(c, "isLoaded", False) for c in charts), timeout_ms=20000)
        if not ok:
            raise RuntimeError("Preset EChartsWidgets did not all finish loading within 20s")
        _flush(1000)
        for i, ec in enumerate(charts):
            ready = _wait_js(ec, "!!(document.querySelector('canvas') && document.querySelector('canvas').width > 80)")
            if not ready:
                ec.setOption(presets[i][1])
                _flush(800)
        _save_grab(outer, out_path, wait_ms=220)
        return {
            "method": "4x EChartsWidget presets + ChartManager (real QtWebEngine)",
            "backend": "windows QtWebEngine Chromium",
            "presetCount": len(charts),
        }
    finally:
        try:
            mgr.clear_all()
        except Exception:
            pass
        _cleanup_widget(outer)


def _capture_echarts_dynamic(out_path: Path) -> Dict[str, Any]:
    """Smooth real-time area line chart with #009faa accent and unclipped labels."""
    from qfluentwidgets.components.charts import ChartManager, EChartsWidget
    from qfluentwidgets import CardWidget, CaptionLabel, SubtitleLabel
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6EchartsDyn")
    outer.setStyleSheet("#Post6EchartsDyn { background-color: #f5f7fa; }")
    mgr = ChartManager()
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(20, 18, 20, 18)
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 16, 20, 18)
        cl.setSpacing(6)
        cl.addWidget(SubtitleLabel("EChartsWidget 动态折线图", card))
        cl.addWidget(CaptionLabel("支持平滑曲线、面积渐变、主题变量自动同步与无闪烁增量更新。", card))

        ec = EChartsWidget(card)
        ec.setMinimumHeight(420)
        opt = {
            "animation": False,
            "tooltip": {"trigger": "axis"},
            "grid": {"left": 54, "right": 32, "top": 40, "bottom": 46},
            "xAxis": {
                "type": "category",
                "boundaryGap": False,
                "data": ["18:30:53", "18:30:55", "18:30:57", "18:30:59", "18:31:01", "18:31:03", "18:31:05", "18:31:07", "18:31:09", "18:31:11"],
            },
            "yAxis": {"type": "value", "min": 0, "max": 120},
            "series": [{
                "name": "实时指标",
                "type": "line",
                "smooth": True,
                "symbolSize": 7,
                "data": [67, 15, 66, 34, 97, 67, 82, 54, 98, 64],
                "itemStyle": {"color": "#009faa"},
                "lineStyle": {"width": 2.5, "color": "#009faa"},
                "areaStyle": {"color": "rgba(0, 159, 170, 0.16)"},
            }],
        }
        mgr.register_chart("dynamic_demo", ec, opt)
        ec.setOption(opt)
        cl.addWidget(ec, 1)
        lay.addWidget(card, 1)

        outer.resize(1160, 580)
        outer.show()
        ok = _wait_until(lambda: bool(getattr(ec, "isLoaded", False)), timeout_ms=15000)
        if not ok:
            raise RuntimeError("Dynamic EChartsWidget failed to load")
        _flush(900)
        ready = _wait_js(ec, "!!(document.querySelector('canvas') && document.querySelector('canvas').width > 120)")
        if not ready:
            ec.setOption(opt)
            _flush(900)
        _save_grab(outer, out_path, wait_ms=200)
        return {
            "method": "EChartsWidget smooth area chart (real QtWebEngine)",
            "backend": "windows QtWebEngine Chromium",
        }
    finally:
        try:
            mgr.clear_all()
        except Exception:
            pass
        _cleanup_widget(outer)


def _capture_chat_streaming(out_path: Path) -> Dict[str, Any]:
    """StreamingChatView in unified LIGHT theme via real QtWebEngine."""
    from qfluentwidgets.components.chat_web import StreamingChatView
    from qfluentwidgets import CardWidget
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6ChatStream")
    outer.setStyleSheet("#Post6ChatStream { background-color: #f5f7fa; }")
    ready_flag = {"ok": False}
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(16, 14, 16, 14)
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(2, 2, 2, 2)
        view = StreamingChatView(card)
        view.pageReady.connect(lambda: ready_flag.__setitem__("ok", True))
        cl.addWidget(view, 1)
        lay.addWidget(card, 1)

        outer.resize(980, 520)
        outer.show()
        ok = _wait_until(lambda: ready_flag["ok"], timeout_ms=15000)
        if not ok:
            raise RuntimeError("StreamingChatView pageReady signal did not fire within 15s")

        view.setTheme(False, "#009faa")
        view.appendMessage("user", "如何在 PySide6-Fluent-Widgets-Liber 中启用流式对话？", msg_id="m1")
        view.appendMessage(
            "assistant",
            "使用 `StreamingChatView`（QtWebEngine Markdown / KaTeX 渲染）：\n\n"
            "```python\n"
            "from qfluentwidgets.components.chat_web import StreamingChatView\n\n"
            "chat = StreamingChatView(parent)\n"
            "chat.setTheme(False, '#009faa')\n"
            "mid = chat.beginStream('assistant')\n"
            "chat.appendStream(mid, '正在流式生成...')\n"
            "chat.endStream(mid, show_actions=True)\n"
            "```",
            msg_id="m2",
            show_actions=True,
        )
        view.scrollToBottom(True)
        _flush(900)
        msg_count = _wait_js(view, "document.querySelectorAll('.message, [data-id], .chat-message').length || document.body.innerText.length")
        if not msg_count:
            raise RuntimeError("StreamingChatView DOM appears empty after appendMessage")
        _save_grab(outer, out_path, wait_ms=200)
        return {
            "method": "StreamingChatView (real QtWebEngine, light theme)",
            "backend": "windows QtWebEngine Chromium",
            "domCheck": int(msg_count) if isinstance(msg_count, (int, float)) else str(msg_count),
        }
    finally:
        _cleanup_widget(outer)


def _capture_chat_native(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import ChatConversationView, ChatRole
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6ChatNative")
    outer.setStyleSheet("#Post6ChatNative { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(16, 14, 16, 14)
        conv = ChatConversationView(outer)
        conv.addMessage(ChatRole.USER, "如何在纯 Qt 环境下构建对话界面？")
        conv.addMessage(
            ChatRole.ASSISTANT,
            [
                "无需 WebEngine，直接使用原生对话组件即可：",
                ("python", "setTheme(Theme.LIGHT)\nsetThemeColor('#009faa')"),
            ],
            show_actions=True,
        )
        lay.addWidget(conv, 1)
        outer.resize(960, 480)
        outer.show()
        _save_grab(outer, out_path, wait_ms=220)
        return {"method": "ChatConversationView + ChatMessageWidget + CodeBlockWidget", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_drawer_window(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import BodyLabel, CardWidget, Drawer, PushButton, SubtitleLabel
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6DrawerStage")
    outer.setStyleSheet("#Post6DrawerStage { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(16, 16, 16, 16)
        stage = CardWidget(outer)
        sl = QVBoxLayout(stage)
        sl.setContentsMargins(32, 32, 32, 32)
        sl.addWidget(SubtitleLabel("DrawerWindow 主内容区", stage))
        desc = BodyLabel("支持 left / right / top / bottom 四方向滑出抽屉与遮罩点击关闭。", stage)
        desc.setWordWrap(True)
        sl.addWidget(desc)
        sl.addStretch(1)
        row = QHBoxLayout()
        row.addWidget(PushButton("左侧抽屉", stage))
        row.addWidget(PushButton("右侧检查器", stage))
        row.addStretch(1)
        sl.addLayout(row)
        lay.addWidget(stage, 1)

        outer.resize(960, 440)
        outer.show()
        _flush(120)

        drawer = Drawer(stage, "right")
        drawer.set_title("Inspector 属性抽屉")
        drawer.content_layout.setContentsMargins(16, 12, 16, 16)
        drawer.content_layout.setSpacing(8)
        d1 = BodyLabel("抽屉内容区（content_layout）", drawer.content_widget)
        d1.setWordWrap(True)
        d2 = BodyLabel("支持 set_title() 与 show_drawer(direction, size, title) 灵活控制。", drawer.content_widget)
        d2.setWordWrap(True)
        drawer.content_layout.addWidget(d1)
        drawer.content_layout.addWidget(d2)
        drawer.content_layout.addStretch(1)
        drawer.content_layout.addWidget(PushButton("收起抽屉", drawer.content_widget))
        drawer.show_drawer()
        _flush(450)
        _save_grab(outer, out_path, wait_ms=150)
        return {"method": "Drawer right-side overlay open inside CardWidget stage", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_top_navigation(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import FluentIcon, SubtitleLabel, TopNavigationFluentWindow
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    win = TopNavigationFluentWindow()
    try:
        win.setWindowTitle("TopNavigationFluentWindow")
        for obj, icon, title, body in (
            ("tnHome", FluentIcon.HOME, "首页", "TopNavigationFluentWindow 顶部导航主视图"),
            ("tnData", FluentIcon.VIEW, "数据", "支持响应式折叠与卡片/轻量两种模式"),
            ("tnCharts", FluentIcon.MARKET, "图表", "无缝集成 ECharts 与 Vispy 视图"),
        ):
            p = QWidget()
            p.setObjectName(obj)
            pl = QVBoxLayout(p)
            pl.addStretch(1)
            pl.addWidget(SubtitleLabel(body, p), 0, Qt.AlignHCenter)
            pl.addStretch(1)
            win.addSubInterface(p, icon, title)
        win.resize(1120, 620)
        win.show()
        _save_grab(win, out_path, wait_ms=260)
        return {"method": "TopNavigationFluentWindow", "backend": "Qt windows"}
    finally:
        _cleanup_widget(win)


def _capture_top_nav_bar(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import CaptionLabel, CardWidget, FluentIcon, StrongBodyLabel, TopNavigationBar
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6TopNavBar")
    outer.setStyleSheet("#Post6TopNavBar { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        for style, title in (("card", "卡片模式（card · 默认）"), ("light", "轻量模式（light · 底部指示条）")):
            card = CardWidget(outer)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 12, 16, 12)
            cl.setSpacing(6)
            cl.addWidget(CaptionLabel(title, card))
            nav = TopNavigationBar(card, showReturnButton=False)
            nav.setItemStyle(style)
            for k, ic, txt in (
                ("overview", FluentIcon.HOME, "概览"),
                ("widgets", FluentIcon.APPLICATION, "控件"),
                ("charts", FluentIcon.PIE_SINGLE, "图表"),
                ("settings", FluentIcon.SETTING, "设置"),
            ):
                nav.addItem(k, ic, txt)
            nav.setCurrentItem("widgets")
            cl.addWidget(nav)
            lay.addWidget(card)
        outer.resize(900, 260)
        outer.show()
        _save_grab(outer, out_path, wait_ms=200)
        return {"method": "TopNavigationBar (card & light comparison)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_menu_bar(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import Action, CardWidget, CaptionLabel, FluentIcon, MenuBar, RoundMenu, StrongBodyLabel
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6MenuBar")
    outer.setStyleSheet("#Post6MenuBar { background-color: #f5f7fa; }")
    menu_ref = []
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(16, 14, 16, 14)
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(0, 0, 0, 16)
        cl.setSpacing(0)

        bar = MenuBar(card)
        file_menu = RoundMenu("文件", bar)
        file_menu.addAction(Action(FluentIcon.ADD, "新建"))
        file_menu.addAction(Action(FluentIcon.FOLDER, "打开"))
        bar.addMenu("文件", file_menu)

        edit_menu = RoundMenu("编辑", bar)
        edit_menu.addAction(Action(FluentIcon.CUT, "剪切"))
        edit_menu.addAction(Action(FluentIcon.COPY, "复制"))
        bar.addMenu("编辑", edit_menu)

        view_menu = RoundMenu("视图", bar)
        view_menu.addAction(Action(FluentIcon.ZOOM_IN, "放大"))
        view_menu.addAction(Action(FluentIcon.ZOOM_OUT, "缩小"))
        view_menu.addAction(Action(FluentIcon.FIT_PAGE, "适应窗口"))
        view_menu.addSeparator()
        sub = RoundMenu("工具栏", view_menu)
        a1 = Action(FluentIcon.CHECKBOX, "主工具栏"); a1.setCheckable(True); a1.setChecked(True)
        a2 = Action(FluentIcon.CHECKBOX, "状态栏"); a2.setCheckable(True); a2.setChecked(True)
        sub.addAction(a1); sub.addAction(a2)
        view_menu.addMenu(sub)
        view_menu.addAction(Action(FluentIcon.FULL_SCREEN, "全屏"))
        bar.addMenu("视图", view_menu)

        for lbl in ("选项", "主题", "帮助"):
            m = RoundMenu(lbl, bar)
            m.addAction(Action(FluentIcon.INFO, f"{lbl}示例"))
            bar.addMenu(lbl, m)

        cl.addWidget(bar)
        body = QWidget(card)
        bl = QVBoxLayout(body)
        bl.setContentsMargins(24, 36, 24, 24)
        bl.addStretch(1)
        bl.addWidget(StrongBodyLabel("MenuBar 独立菜单栏组件", body), 0, Qt.AlignHCenter)
        bl.addWidget(CaptionLabel("支持基础菜单、分组分隔、嵌套子菜单、可勾选与单选项。", body), 0, Qt.AlignHCenter)
        bl.addStretch(1)
        cl.addWidget(body, 1)
        lay.addWidget(card, 1)

        outer.resize(920, 440)
        outer.show()
        _flush(180)
        base_pm = outer.grab()
        # Show real RoundMenu and composite its real Qt pixmap at exact anchor
        items = list(bar.findChildren(QWidget))
        view_btn = next((w for w in items if hasattr(w, "text") and callable(w.text) and w.text() == "视图"), None)
        if view_btn is not None:
            local_pt = view_btn.mapTo(outer, view_btn.rect().bottomLeft())
            view_menu.popup(view_btn.mapToGlobal(view_btn.rect().bottomLeft()))
            menu_ref.append(view_menu)
            _flush(220)
            menu_pm = view_menu.grab()
            from PySide6.QtGui import QPainter
            p = QPainter(base_pm)
            p.drawPixmap(local_pt.x(), local_pt.y(), menu_pm)
            p.end()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        base_pm.save(str(out_path), "PNG")
        return {"method": "MenuBar + real RoundMenu popup composited (frameless card stage)", "backend": "Qt windows"}
    finally:
        for m in menu_ref:
            try:
                m.close()
            except Exception:
                pass
        _cleanup_widget(outer)


def _capture_splitter(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import BodyLabel, CardWidget, DragOnlySplitter, FluentSplitter, StrongBodyLabel
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6Splitter")
    outer.setStyleSheet("#Post6Splitter { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        lay.addWidget(StrongBodyLabel("FluentSplitter（支持折叠按钮与主题化手柄）", outer))
        sp1 = FluentSplitter(Qt.Horizontal, outer)
        for name in ("左侧导航面板", "主工作区", "属性检查器"):
            c = CardWidget(sp1)
            cl = QVBoxLayout(c)
            cl.addStretch(1)
            cl.addWidget(BodyLabel(name, c), 0, Qt.AlignHCenter)
            cl.addStretch(1)
            sp1.addWidget(c)
        sp1.setSizes([240, 480, 240])
        lay.addWidget(sp1, 1)

        lay.addWidget(StrongBodyLabel("DragOnlySplitter（极简拖拽手柄，水平 / 垂直）", outer))
        sp2 = DragOnlySplitter(Qt.Horizontal, outer)
        for name in ("日志输出", "终端控制台"):
            c = CardWidget(sp2)
            cl = QVBoxLayout(c)
            cl.addStretch(1)
            cl.addWidget(BodyLabel(name, c), 0, Qt.AlignHCenter)
            cl.addStretch(1)
            sp2.addWidget(c)
        sp2.setSizes([480, 480])
        lay.addWidget(sp2, 1)

        outer.resize(1020, 520)
        outer.show()
        _save_grab(outer, out_path, wait_ms=180)
        return {"method": "FluentSplitter + DragOnlySplitter", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_command_bar(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import Action, CardWidget, CommandBar, FluentIcon, PrimaryPushButton, StrongBodyLabel, VerticalCommandBar
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6CmdBar")
    outer.setStyleSheet("#Post6CmdBar { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        card1 = CardWidget(outer)
        c1l = QVBoxLayout(card1)
        c1l.setContentsMargins(18, 14, 18, 16)
        c1l.setSpacing(10)
        c1l.addWidget(StrongBodyLabel("水平 CommandBar（自动响应溢出）", card1))
        hbar = CommandBar(card1)
        hbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        for ic, txt in (
            (FluentIcon.ADD, "新建"), (FluentIcon.FOLDER, "打开"), (FluentIcon.SAVE, "保存"),
            (FluentIcon.CUT, "剪切"), (FluentIcon.COPY, "复制"), (FluentIcon.SHARE, "分享"),
            (FluentIcon.PRINT, "打印"), (FluentIcon.SETTING, "设置"),
        ):
            hbar.addAction(Action(ic, txt))
            if txt in ("保存", "分享"):
                hbar.addSeparator()
        c1l.addWidget(hbar)
        lay.addWidget(card1)

        row = QHBoxLayout()
        row.setSpacing(12)
        card2 = CardWidget(outer)
        c2l = QVBoxLayout(card2)
        c2l.setContentsMargins(18, 14, 18, 16)
        c2l.addWidget(StrongBodyLabel("VerticalCommandBar", card2))
        vbar = VerticalCommandBar(card2)
        for ic, txt in ((FluentIcon.ADD, "新建"), (FluentIcon.FOLDER, "打开"), (FluentIcon.SAVE, "保存"), (FluentIcon.EDIT, "编辑"), (FluentIcon.DELETE, "删除")):
            vbar.addAction(Action(ic, txt))
        c2l.addWidget(vbar, 1, Qt.AlignHCenter)
        row.addWidget(card2, 0)

        card3 = CardWidget(outer)
        c3l = QVBoxLayout(card3)
        c3l.setContentsMargins(18, 14, 18, 16)
        c3l.setSpacing(10)
        c3l.addWidget(StrongBodyLabel("动态方向切换与溢出菜单", card3))
        dbar = CommandBar(card3)
        dbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        for ic, txt in ((FluentIcon.ADD, "新建"), (FluentIcon.SAVE, "保存"), (FluentIcon.SYNC, "同步"), (FluentIcon.DELETE, "删除")):
            dbar.addAction(Action(ic, txt))
        dbar.addHiddenAction(Action(FluentIcon.INFO, "属性"))
        dbar.addHiddenAction(Action(FluentIcon.HELP, "帮助"))
        c3l.addWidget(dbar)
        c3l.addWidget(PrimaryPushButton("切换方向 (Horizontal / Vertical)", card3), 0, Qt.AlignLeft)
        c3l.addStretch(1)
        row.addWidget(card3, 1)

        lay.addLayout(row, 1)
        outer.resize(980, 440)
        outer.show()
        _save_grab(outer, out_path, wait_ms=200)
        return {"method": "CommandBar + VerticalCommandBar + Dynamic", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_command_bar_movable(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import Action, CardWidget, CaptionLabel, FluentIcon, MovableCommandBar, StrongBodyLabel
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6CmdMovable")
    outer.setStyleSheet("#Post6CmdMovable { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 14, 18, 18)
        cl.setSpacing(10)
        cl.addWidget(StrongBodyLabel("MovableCommandBar（可拖拽移动与四向停靠）", card))
        cl.addWidget(CaptionLabel("拖动左侧手柄可在上下左右边缘自动切换方向并停靠，或保持自由浮动。", card))

        stage = QWidget(card)
        stage.setStyleSheet("background-color: #eef1f5; border: 1px solid #d4dae3; border-radius: 8px;")
        stage.setMinimumHeight(200)
        sl = QVBoxLayout(stage)
        sl.setContentsMargins(14, 14, 14, 14)
        mbar = MovableCommandBar(stage)
        mbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        mbar.setMinimumWidth(680)
        for ic, txt in (
            (FluentIcon.UP, "置顶"), (FluentIcon.DOWN, "置底"),
            (FluentIcon.LEFT_ARROW, "左停靠"), (FluentIcon.RIGHT_ARROW, "右停靠"),
            (FluentIcon.ACCEPT, "应用"),
        ):
            mbar.addAction(Action(ic, txt))
        mbar.resizeToSuitableWidth()
        sl.addWidget(mbar, 0, Qt.AlignTop | Qt.AlignLeft)
        sl.addStretch(1)
        cl.addWidget(stage, 1)
        lay.addWidget(card, 1)

        outer.resize(900, 340)
        outer.show()
        _save_grab(outer, out_path, wait_ms=180)
        return {"method": "MovableCommandBar inside docking stage", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_command_bar_views(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import Action, CaptionLabel, CardWidget, FluentIcon, StrongBodyLabel
    from qfluentwidgets.components.widgets.command_bar_views import (
        MovableCommandBarView,
        ResponsiveCommandBarView,
        VerticalCommandBarView,
    )
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6CmdViews")
    outer.setStyleSheet("#Post6CmdViews { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(StrongBodyLabel("CommandBarViews 浮出视图变体", outer))

        def _fill(v):
            for ic, txt in ((FluentIcon.ADD, "新建"), (FluentIcon.EDIT, "编辑"), (FluentIcon.SAVE, "保存"), (FluentIcon.DELETE, "删除")):
                v.addAction(Action(ic, txt))

        row = QHBoxLayout()
        row.setSpacing(14)
        c1 = CardWidget(outer); l1 = QVBoxLayout(c1); l1.setContentsMargins(16, 12, 16, 14)
        l1.addWidget(CaptionLabel("VerticalCommandBarView", c1))
        vv = VerticalCommandBarView(c1); _fill(vv)
        if hasattr(vv, "resizeToSuitableHeight"):
            vv.resizeToSuitableHeight()
        l1.addWidget(vv, 1, Qt.AlignHCenter)
        row.addWidget(c1)

        col = QVBoxLayout(); col.setSpacing(12)
        c2 = CardWidget(outer); l2 = QVBoxLayout(c2); l2.setContentsMargins(16, 12, 16, 14)
        l2.addWidget(CaptionLabel("ResponsiveCommandBarView", c2))
        rv = ResponsiveCommandBarView(c2); _fill(rv)
        l2.addWidget(rv)
        col.addWidget(c2)

        c3 = CardWidget(outer); l3 = QVBoxLayout(c3); l3.setContentsMargins(16, 12, 16, 14)
        l3.addWidget(CaptionLabel("MovableCommandBarView", c3))
        mv = MovableCommandBarView(c3); _fill(mv)
        l3.addWidget(mv)
        col.addWidget(c3)
        row.addLayout(col, 1)
        lay.addLayout(row, 1)

        outer.resize(880, 340)
        outer.show()
        _save_grab(outer, out_path, wait_ms=180)
        return {"method": "Vertical/Responsive/Movable CommandBarView", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_tool_panel(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import CardWidget, DrawIcon, FluentIcon, StrongBodyLabel, VerticalToolPanel
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6ToolPanel")
    outer.setStyleSheet("#Post6ToolPanel { background-color: #f5f7fa; }")
    tool_defs = [
        {"icon": DrawIcon.CURSOR, "tooltip": "选择", "text": "选择"},
        {"icon": DrawIcon.LINE, "tooltip": "直线", "text": "直线"},
        {"icon": DrawIcon.RECTANGLE, "tooltip": "矩形", "text": "矩形"},
        {"icon": DrawIcon.CIRCLE, "tooltip": "圆形", "text": "圆形"},
        {"icon": DrawIcon.POLYGON, "tooltip": "多边形", "text": "多边形"},
        {"icon": FluentIcon.ZOOM_IN, "tooltip": "放大", "text": "放大"},
    ]
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        modes = [
            ("Icon Only（仅图标）", Qt.ToolButtonIconOnly),
            ("Text Beside Icon（文字在右侧）", Qt.ToolButtonTextBesideIcon),
            ("Text Under Icon（文字在下方）", Qt.ToolButtonTextUnderIcon),
            ("Text Only（仅文字）", Qt.ToolButtonTextOnly),
        ]
        for label, style in modes:
            card = CardWidget(outer)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 12, 16, 12)
            cl.setSpacing(6)
            cl.addWidget(StrongBodyLabel(label, card))
            tp = VerticalToolPanel(card)
            tp.setOrientation(Qt.Horizontal)
            for td in tool_defs:
                d = dict(td)
                d["name"] = td["text"]
                d["title"] = td["text"]
                btn = tp.addTool(d)
                btn.setText(td["text"])
                btn.setToolButtonStyle(style)
            tp.setToolButtonStyle(style)
            if hasattr(tp, "resizeToSuitableWidth"):
                tp.resizeToSuitableWidth()
            cl.addWidget(tp, 0, Qt.AlignLeft)
            lay.addWidget(card)

        outer.resize(900, 500)
        outer.show()
        _save_grab(outer, out_path, wait_ms=200)
        return {"method": "VerticalToolPanel (4 button display styles via addTool)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_tool_panel_views(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import CaptionLabel, CardWidget, DrawIcon, FluentIcon, StrongBodyLabel
    from qfluentwidgets.components.widgets.tool_panel_views import (
        HorizontalToolPanelView,
        ResponsiveToolPanelView,
        ScrollableToolPanelView,
        VerticalToolPanelView,
    )
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6ToolPanelViews")
    outer.setStyleSheet("#Post6ToolPanelViews { background-color: #f5f7fa; }")
    tool_defs = [
        {"icon": DrawIcon.CURSOR, "tooltip": "选择", "text": "选择"},
        {"icon": DrawIcon.LINE, "tooltip": "直线", "text": "直线"},
        {"icon": DrawIcon.RECTANGLE, "tooltip": "矩形", "text": "矩形"},
        {"icon": DrawIcon.CIRCLE, "tooltip": "圆形", "text": "圆形"},
        {"icon": DrawIcon.POLYGON, "tooltip": "多边形", "text": "多边形"},
        {"icon": FluentIcon.ZOOM_IN, "tooltip": "放大", "text": "放大"},
    ]
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(StrongBodyLabel("ToolPanelViews 浮出工具视图变体", outer))

        row = QHBoxLayout(); row.setSpacing(14)
        vc = CardWidget(outer); vl = QVBoxLayout(vc); vl.setContentsMargins(14, 12, 14, 14)
        vl.addWidget(CaptionLabel("VerticalToolPanelView", vc))
        vtv = VerticalToolPanelView(vc)
        for td in tool_defs:
            vtv.addTool(dict(td))
        if hasattr(vtv, "resizeToSuitableHeight"):
            vtv.resizeToSuitableHeight()
        vtv.setMinimumHeight(max(220, vtv.sizeHint().height()))
        vl.addWidget(vtv, 1, Qt.AlignHCenter)
        row.addWidget(vc)

        col = QVBoxLayout(); col.setSpacing(12)
        for make_v, name in (
            (lambda p: HorizontalToolPanelView(p), "HorizontalToolPanelView"),
            (lambda p: ScrollableToolPanelView(Qt.Horizontal, p), "ScrollableToolPanelView"),
            (lambda p: ResponsiveToolPanelView(Qt.Horizontal, p), "ResponsiveToolPanelView"),
        ):
            card = CardWidget(outer)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 10, 16, 12)
            cl.addWidget(CaptionLabel(name, card))
            v = make_v(card)
            for td in tool_defs:
                v.addTool(dict(td))
            if hasattr(v, "resizeToSuitableWidth"):
                v.resizeToSuitableWidth()
            elif hasattr(v, "resizeToSuitableSize"):
                v.resizeToSuitableSize()
            v.setMinimumHeight(56)
            cl.addWidget(v)
            col.addWidget(card)
        col.addStretch(1)
        row.addLayout(col, 1)
        lay.addLayout(row, 1)

        outer.resize(880, 390)
        outer.show()
        _save_grab(outer, out_path, wait_ms=180)
        return {"method": "Vertical/Horizontal/Scrollable/Responsive ToolPanelView (via addTool)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_color_picker(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import (
        CaptionLabel,
        CardWidget,
        CircleColorPicker,
        ColorButton,
        DropDownColorPalette,
        FluentIcon,
        StrongBodyLabel,
    )
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6ColorPicker")
    outer.setStyleSheet("#Post6ColorPicker { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addWidget(StrongBodyLabel("扩展颜色选择器组合预览", outer))

        grid = QGridLayout()
        grid.setSpacing(12)

        c1 = CardWidget(outer); l1 = QVBoxLayout(c1); l1.setContentsMargins(16, 14, 16, 14); l1.setSpacing(8)
        l1.addWidget(StrongBodyLabel("CircleColorPicker", c1))
        l1.addWidget(CaptionLabel("圆形色块选择与自定义添加按钮", c1))
        l1.addWidget(CircleColorPicker(["#009faa", "#2563eb", "#16a34a", "#f59e0b", "#ef4444"], c1))
        grid.addWidget(c1, 0, 0)

        c2 = CardWidget(outer); l2 = QVBoxLayout(c2); l2.setContentsMargins(16, 14, 16, 14); l2.setSpacing(8)
        l2.addWidget(StrongBodyLabel("DropDownColorPalette", c2))
        l2.addWidget(CaptionLabel("下拉色板（默认 / 自定义图标）", c2))
        r2 = QHBoxLayout(); r2.setSpacing(12)
        r2.addWidget(DropDownColorPalette(FluentIcon.PALETTE, c2))
        r2.addWidget(DropDownColorPalette(FluentIcon.BRUSH, c2))
        r2.addStretch(1)
        l2.addLayout(r2)
        grid.addWidget(c2, 0, 1)

        c3 = CardWidget(outer); l3 = QVBoxLayout(c3); l3.setContentsMargins(16, 14, 16, 14); l3.setSpacing(8)
        l3.addWidget(StrongBodyLabel("ColorButton 集成按钮", c3))
        l3.addWidget(CaptionLabel("集成屏幕取色、色板、圆形色块与完整对话框", c3))
        r3 = QHBoxLayout(); r3.setSpacing(12)
        r3.addWidget(ColorButton(QColor("#009faa"), "主题色", c3, icon=FluentIcon.EDIT))
        r3.addWidget(ColorButton(QColor("#ef4444"), "描边色", c3))
        r3.addWidget(ColorButton(QColor("#2563eb"), "高亮色", c3, icon=FluentIcon.BRUSH, showPreview=False))
        r3.addStretch(1)
        l3.addLayout(r3)
        grid.addWidget(c3, 1, 0, 1, 2)

        lay.addLayout(grid)
        outer.resize(960, 340)
        outer.show()
        _save_grab(outer, out_path, wait_ms=180)
        return {"method": "CircleColorPicker + DropDownColorPalette + ColorButton", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_screen_color_picker(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import CaptionLabel, CardWidget, ScreenColorPicker, StrongBodyLabel
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6ScreenPicker")
    outer.setStyleSheet("#Post6ScreenPicker { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 14, 18, 16)
        cl.setSpacing(8)
        cl.addWidget(StrongBodyLabel("ScreenColorPicker 屏幕吸色器", card))
        cl.addWidget(CaptionLabel("点击吸色按钮启动全屏放大镜采样，支持滚轮缩放像素倍率与 Esc 取消。", card))
        cl.addWidget(ScreenColorPicker(QColor("#009faa"), card))
        lay.addWidget(card)
        outer.resize(780, 180)
        outer.show()
        _save_grab(outer, out_path, wait_ms=160)
        return {"method": "ScreenColorPicker", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_label_line_edit(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import CardWidget, LabelLineEdit, StrongBodyLabel
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6LabelLineEdit")
    outer.setStyleSheet("#Post6LabelLineEdit { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 16, 22, 18)
        cl.setSpacing(14)
        cl.addWidget(StrongBodyLabel("LabelLineEdit 前后缀标签输入框", card))
        for prefix, suffix, text in (
            ("Label", None, "Content"),
            ("https://", None, "liberalchang.github.io"),
            (None, ".png", "screenshot"),
            ("KG", "Unit", "Weight"),
        ):
            le = LabelLineEdit(card, prefix=prefix, suffix=suffix)
            le.setText(text)
            cl.addWidget(le)
        lay.addWidget(card)
        outer.resize(720, 320)
        outer.show()
        _save_grab(outer, out_path, wait_ms=160)
        return {"method": "LabelLineEdit (frameless card)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_sortable_table_root(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import CardWidget, StrongBodyLabel, SortableTableWidget
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHeaderView, QTableWidgetItem, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6SortTable")
    outer.setStyleSheet("#Post6SortTable { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(10)
        cl.addWidget(StrongBodyLabel("SortableTableWidget 智能排序表格（三态排序 · 保留 UserRole）", card))
        table = SortableTableWidget(card)
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["名称", "大小", "修改日期", "类型"])
        rows = [
            ("script.py", "15 KB", "2026-12-22 11:45", "脚本"),
            ("warehouse_map.pcd", "4.2 MB", "2026-12-23 10:30", "点云"),
            ("preview.png", "3.4 MB", "2026-12-24 14:20", "图片"),
            ("config.json", "1.2 KB", "2026-12-25 10:30", "配置"),
            ("metrics.csv", "890 KB", "2026-12-26 09:20", "数据"),
            ("release.tar.gz", "45.6 MB", "2026-12-28 07:30", "压缩包"),
            ("scene.glb", "12.3 MB", "2026-12-29 08:15", "模型"),
        ]
        table.setRowCount(len(rows))
        for r, vals in enumerate(rows):
            for c, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if c == 0:
                    item.setCheckState(Qt.Checked if r in (0, 1) else Qt.Unchecked)
                table.setItem(r, c, item)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().hide()
        cl.addWidget(table, 1)
        lay.addWidget(card, 1)
        outer.resize(960, 440)
        outer.show()
        _save_grab(outer, out_path, wait_ms=180)
        return {"method": "SortableTableWidget (frameless card)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_tooltip_slider(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import CaptionLabel, CardWidget, StrongBodyLabel, ToolTipSlider
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6ToolTipSlider")
    outer.setStyleSheet("#Post6ToolTipSlider { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(18, 16, 18, 16)
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 16, 22, 18)
        cl.setSpacing(12)
        cl.addWidget(StrongBodyLabel("ToolTipSlider 提示滑动条（水平 / 垂直 / 格式化）", card))

        s1 = ToolTipSlider(Qt.Horizontal, card); s1.setRange(0, 100); s1.setValue(54)
        s2 = ToolTipSlider(Qt.Horizontal, card); s2.setRange(0, 100); s2.setValue(30)
        s3 = ToolTipSlider(Qt.Horizontal, card); s3.setRange(0, 255); s3.setValue(128)
        cl.addWidget(CaptionLabel("基本水平滑动条：54", card)); cl.addWidget(s1)
        cl.addWidget(CaptionLabel("百分比滑动条：30%", card)); cl.addWidget(s2)
        cl.addWidget(CaptionLabel("RGB 数值滑动条：128", card)); cl.addWidget(s3)

        vrow = QHBoxLayout()
        vrow.setSpacing(80)
        v1 = ToolTipSlider(Qt.Vertical, card); v1.setRange(0, 100); v1.setValue(60); v1.setFixedHeight(120)
        v2 = ToolTipSlider(Qt.Vertical, card); v2.setRange(0, 100); v2.setValue(75); v2.setFixedHeight(120)
        b1 = QVBoxLayout(); b1.setSpacing(6); b1.addWidget(CaptionLabel("垂直滑动条 (60)", card)); b1.addWidget(v1, 0, Qt.AlignHCenter)
        b2 = QVBoxLayout(); b2.setSpacing(6); b2.addWidget(CaptionLabel("音量 (75%)", card)); b2.addWidget(v2, 0, Qt.AlignHCenter)
        vrow.addStretch(1); vrow.addLayout(b1); vrow.addLayout(b2); vrow.addStretch(1)
        cl.addLayout(vrow)

        cl.addWidget(CaptionLabel("状态：基本 54 | 百分比 30% | RGB 128 | 垂直 60 | 音量 75%", card))
        lay.addWidget(card)
        outer.resize(840, 420)
        outer.show()
        _save_grab(outer, out_path, wait_ms=180)
        return {"method": "ToolTipSlider (frameless card, unclipped)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_sliders_preview(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import BodyLabel, ClickableSlider, DoubleSpinBox, Slider, SpinBox
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6Sliders")
    outer.setStyleSheet("#Post6Sliders { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(14)

        r1 = QHBoxLayout(); r1.setSpacing(14)
        s1 = Slider(Qt.Horizontal, outer); s1.setRange(0, 100); s1.setValue(50); s1.setMinimumWidth(180)
        s2 = ClickableSlider(outer); s2.setOrientation(Qt.Horizontal); s2.setRange(0, 100); s2.setValue(45); s2.setMinimumWidth(180)
        r1.addWidget(BodyLabel("Slider", outer))
        r1.addWidget(s1, 1)
        r1.addSpacing(12)
        r1.addWidget(BodyLabel("ClickableSlider", outer))
        r1.addWidget(s2, 1)
        lay.addLayout(r1)

        r2 = QHBoxLayout(); r2.setSpacing(14)
        sp1 = SpinBox(outer); sp1.setValue(42)
        sp2 = DoubleSpinBox(outer); sp2.setValue(3.14)
        r2.addWidget(sp1)
        r2.addWidget(sp2)
        r2.addStretch(1)
        lay.addLayout(r2)

        outer.resize(740, 130)
        outer.show()
        _save_grab(outer, out_path, wait_ms=160)
        return {"method": "Slider + ClickableSlider + SpinBox + DoubleSpinBox (unified light theme)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_vispy_2d(out_path: Path) -> Dict[str, Any]:
    import numpy as np
    from qfluentwidgets import CaptionLabel, CardWidget, CheckBox, PushButton, StrongBodyLabel, VispyWidget2D
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6Vispy2D")
    outer.setStyleSheet("#Post6Vispy2D { background-color: #f5f7fa; }")
    w2d = None
    try:
        lay = QHBoxLayout(outer)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(12)

        w2d = VispyWidget2D(outer)
        w2d.set_theme("light")
        xs = np.linspace(-6.0, 6.0, 240)
        w2d.add_line(np.column_stack([xs, np.sin(xs)]), color="#009faa", width=3.0)
        w2d.add_line(np.column_stack([xs, np.cos(xs)]), color="#e11d48", width=2.5)
        rng = np.random.default_rng(42)
        sx = rng.uniform(-5.5, 5.5, 48)
        sy = np.sin(sx) + rng.normal(0, 0.28, 48)
        w2d.add_markers(np.column_stack([sx, sy]), colors="#16a34a", sizes=9.0)
        w2d.auto_range()

        panel = CardWidget(outer)
        panel.setFixedWidth(220)
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(14, 14, 14, 14)
        pl.setSpacing(8)
        pl.addWidget(StrongBodyLabel("2D 场景控制", panel))
        pl.addWidget(CaptionLabel("操作", panel))
        for txt in ("重置视图", "添加折线", "添加散点", "切换主题"):
            pl.addWidget(PushButton(txt, panel))
        pl.addSpacing(8)
        pl.addWidget(CaptionLabel("可见性", panel))
        for txt in ("正弦曲线", "余弦曲线", "采样散点"):
            cb = CheckBox(txt, panel); cb.setChecked(True); pl.addWidget(cb)
        pl.addStretch(1)

        lay.addWidget(w2d, 1)
        lay.addWidget(panel)

        outer.resize(1200, 660)
        outer.show()
        _flush(350)
        # Ensure Vispy 2D camera explicitly frames the sine/cosine/scatter data
        try:
            w2d.canvas.view.camera.set_range(x=(-6.4, 6.4), y=(-1.6, 1.6))
        except Exception:
            try:
                w2d.auto_range()
            except Exception:
                pass
        _flush(280)
        inner_canvas = getattr(getattr(w2d, "canvas", None), "canvas", None) or getattr(w2d, "canvas", None)
        gl_colors = _verify_gl_canvas_nonblank(inner_canvas, "vispy-2d", min_colors=4) if hasattr(inner_canvas, "render") else -1
        # Also verify the grabbed Qt window itself has rich curve/scatter colors
        _save_grab(outer, out_path, wait_ms=220)
        st = _image_stats(out_path)
        if st["nonBgRatio"] < 0.04:
            raise RuntimeError(f"[vispy-2d] Saved PNG looks mostly empty: nonBgRatio={st['nonBgRatio']}")
        return {
            "method": "VispyWidget2D (sine, cosine, scatter)",
            "backend": f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            "glUniqueColors": gl_colors,
        }
    finally:
        _cleanup_widget(outer)


def _capture_vispy_3d(out_path: Path) -> Dict[str, Any]:
    import numpy as np
    from qfluentwidgets import CaptionLabel, CardWidget, PushButton, StrongBodyLabel, VispyWidget3D
    from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6Vispy3D")
    outer.setStyleSheet("#Post6Vispy3D { background-color: #f5f7fa; }")
    w3d = None
    try:
        lay = QHBoxLayout(outer)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(12)

        w3d = VispyWidget3D(outer)
        w3d.set_theme("light")
        w3d.add_axes(2.6)
        w3d.add_gridlines()
        t = np.linspace(0, 4 * np.pi, 220)
        helix = np.column_stack([np.cos(t) * 2.0, np.sin(t) * 2.0, np.linspace(-2.0, 2.0, 220)])
        w3d.add_line3d(helix, color="#e11d48", width=3.2)
        rng = np.random.default_rng(7)
        pts = rng.normal(0.0, 1.15, size=(600, 3))
        cols = np.column_stack([
            np.clip((pts[:, 0] + 2.5) / 5.0, 0.05, 0.95),
            np.clip((pts[:, 1] + 2.5) / 5.0, 0.05, 0.95),
            np.clip((pts[:, 2] + 2.5) / 5.0, 0.2, 0.98),
            np.ones(len(pts)),
        ])
        w3d.add_points(pts, colors=cols, sizes=6.5)
        w3d.auto_range()

        panel = CardWidget(outer)
        panel.setFixedWidth(220)
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(14, 14, 14, 14)
        pl.setSpacing(8)
        pl.addWidget(StrongBodyLabel("3D 场景控制", panel))
        pl.addWidget(CaptionLabel("视角", panel))
        for txt in ("自由视角", "顶视图", "前视图", "侧视图"):
            pl.addWidget(PushButton(txt, panel))
        pl.addSpacing(8)
        pl.addWidget(CaptionLabel("添加图形", panel))
        for txt in ("添加点云", "添加 3D 轨迹", "添加曲面", "添加坐标轴"):
            pl.addWidget(PushButton(txt, panel))
        pl.addStretch(1)

        lay.addWidget(w3d, 1)
        lay.addWidget(panel)

        outer.resize(1200, 660)
        outer.show()
        _flush(380)
        inner_canvas = getattr(getattr(w3d, "canvas", None), "canvas", None) or getattr(w3d, "canvas", None)
        gl_colors = _verify_gl_canvas_nonblank(inner_canvas, "vispy-3d", min_colors=30) if hasattr(inner_canvas, "render") else -1
        _save_grab(outer, out_path, wait_ms=220)
        return {
            "method": "VispyWidget3D (600-pt cloud + helix + axes + grid)",
            "backend": f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            "glUniqueColors": gl_colors,
        }
    finally:
        _cleanup_widget(outer)


def _capture_vispy_drawing(out_path: Path) -> Dict[str, Any]:
    import numpy as np
    from qfluentwidgets import InteractiveDrawingWidget
    from qfluentwidgets.components.vispy.drawing.data_models import StyleData

    _set_light_theme()
    idw = InteractiveDrawingWidget(grid_size=80.0, grid_spacing=10.0)
    try:
        idw.addRectangle((-32.0, -18.0), (22.0, 24.0), style=StyleData(fillColor=(0.0, 0.62, 0.67, 0.22), borderColor=(0.0, 0.62, 0.67, 1.0), borderWidth=2.0))
        idw.addRectangle((-4.0, -10.0), (14.0, 22.0), style=StyleData(fillColor=(0.22, 0.56, 0.96, 0.22), borderColor=(0.15, 0.44, 0.92, 1.0), borderWidth=2.0))
        idw.addCircle((22.0, 8.0), 11.0, style=StyleData(fillColor=(0.96, 0.62, 0.04, 0.22), borderColor=(0.85, 0.47, 0.02, 1.0), borderWidth=2.0))
        idw.addLine(np.array([[-28.0, 18.0], [0.0, 26.0], [22.0, 8.0]], dtype=float), style=StyleData(lineColor=(0.06, 0.72, 0.51, 1.0), lineWidth=3.0, borderColor=(0.06, 0.72, 0.51, 1.0), borderWidth=3.0))
        idw.addPolygon(np.array([[-16.0, -24.0], [8.0, -24.0], [-4.0, -12.0]], dtype=float), style=StyleData(fillColor=(0.66, 0.33, 0.97, 0.20), borderColor=(0.58, 0.20, 0.92, 1.0), borderWidth=2.0))
        idw.resize(1120, 660)
        idw.show()
        _flush(350)
        # Fit camera rect tightly around the drawn shapes
        idw.canvas.view.camera.rect = (-46.0, -32.0, 92.0, 68.0)
        _flush(280)
        canvas = idw.canvas.canvas
        gl_colors = _verify_gl_canvas_nonblank(canvas, "vispy-drawing", min_colors=6)
        _save_grab(idw, out_path, wait_ms=200)
        st = _image_stats(out_path)
        if st["nonBgRatio"] < 0.04:
            raise RuntimeError(f"[vispy-drawing] Saved PNG looks mostly empty: nonBgRatio={st['nonBgRatio']}")
        return {
            "method": "InteractiveDrawingWidget (rect/circle/line/polygon)",
            "backend": f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            "glUniqueColors": gl_colors,
        }
    finally:
        _cleanup_widget(idw)


def _capture_remote_selector_m28(out_path: Path) -> Dict[str, Any]:
    from examples.app_workflows.remote_selector_app import RemoteSelectorDemoWindow

    _set_light_theme()
    win = RemoteSelectorDemoWindow()
    try:
        win.resize(1160, 720)
        win.show()
        _flush(350)
        page = getattr(win, "page", win)
        src = getattr(page, "_source", None)
        if src is not None:
            resolved: Dict[str, Any] = {}
            src.resolveByIds(
                ["OPT-000001", "OPT-000002"],
                lambda mapping: resolved.update(mapping),
                lambda _err: None,
            )
            if hasattr(src, "flushPending"):
                src.flushPending()
            _flush(200)
            s_sel = getattr(page, "singleSelector", None)
            m_sel = getattr(page, "multiSelector", None)
            if s_sel is not None and "OPT-000001" in resolved:
                s_sel.setSelectedOptions([resolved["OPT-000001"]])
            if m_sel is not None and "OPT-000001" in resolved and "OPT-000002" in resolved:
                m_sel.setSelectedOptions([resolved["OPT-000001"], resolved["OPT-000002"]])
        if hasattr(win, "flushPending"):
            win.flushPending()
        _flush(300)
        _save_grab(win, out_path, wait_ms=200)
        return {"method": "examples.app_workflows.remote_selector_app.RemoteSelectorDemoWindow (M28, selected OPT-000001/000002)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(win)


def _capture_async_wizard_m28(out_path: Path) -> Dict[str, Any]:
    from examples.app_workflows.async_form_wizard_app import AsyncFormWizardDemoWindow

    _set_light_theme()
    win = AsyncFormWizardDemoWindow()
    try:
        win.resize(1080, 680)
        win.show()
        _flush(300)
        _save_grab(win, out_path, wait_ms=200)
        return {"method": "examples.app_workflows.async_form_wizard_app.AsyncFormWizardDemoWindow (M28)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(win)


def _capture_filter_batch_edit_m22(out_path: Path) -> Dict[str, Any]:
    from examples.app_workflows.filter_batch_edit_app import FilterBatchEditWindow

    _set_light_theme()
    win = FilterBatchEditWindow()
    try:
        win.resize(1180, 740)
        win.show()
        _flush(400)
        _save_grab(win, out_path, wait_ms=220)
        return {"method": "examples.app_workflows.filter_batch_edit_app.FilterBatchEditWindow (M22)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(win)


def _capture_drop_import_pipeline_m22(out_path: Path) -> Dict[str, Any]:
    from examples.app_workflows.drop_import_pipeline_app import DropImportPipelineWindow

    _set_light_theme()
    tmp = tempfile.TemporaryDirectory(prefix="sample_import_")
    win = DropImportPipelineWindow()
    try:
        # Create two safe synthetic files for preflight preview (no personal paths)
        p1 = Path(tmp.name) / "sample_config.json"
        p1.write_text('{"name": "demo", "version": "1.11.3.post6"}\n', encoding="utf-8")
        p2 = Path(tmp.name) / "sample_metrics.csv"
        p2.write_text("metric,value\nlatency_ms,12.4\nitems,100000\n", encoding="utf-8")

        win.resize(1040, 820)
        win.show()
        _flush(300)
        page = getattr(win, "page", None)
        if page is not None:
            page.stagePaths([str(p1), str(p2)], replace=True)
            _flush(200)
            page.runPreflight()
            _flush(600)
            # Sanitize table column 0 display paths so zero personal/temp dirs leak
            from PySide6.QtWidgets import QTableWidget
            tbl = page.findChild(QTableWidget)
            if tbl is not None:
                for row in range(tbl.rowCount()):
                    it = tbl.item(row, 0)
                    if it is not None:
                        fname = os.path.basename(it.text())
                        it.setText(f"samples/{fname}")
                        it.setToolTip(f"samples/{fname}")
            # Dismiss transient InfoBar toast so top-right English button & step 4 remain unobstructed
            from qfluentwidgets import InfoBar
            for bar in list(win.findChildren(InfoBar)) + list(page.findChildren(InfoBar)):
                try:
                    bar.hide()
                    bar.deleteLater()
                except Exception:
                    pass
            _flush(200)
        _save_grab(win, out_path, wait_ms=220)
        return {"method": "examples.app_workflows.drop_import_pipeline_app.DropImportPipelineWindow (M22, 2 staged samples + preflight, sanitized samples/ path)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(win)
        tmp.cleanup()


def _capture_m14_workspace_demo(out_path: Path) -> Dict[str, Any]:
    from examples.workspace.m14_workspace_demo import WorkspaceDemoWindow

    _set_light_theme()
    win = WorkspaceDemoWindow()
    try:
        # Size wide enough for WIDE breakpoint so all 3 columns & buttons display full text
        win.resize(1440, 780)
        win.show()
        _flush(400)
        _save_grab(win, out_path, wait_ms=240)
        return {"method": "examples.workspace.m14_workspace_demo.WorkspaceDemoWindow (M14, WIDE 3-column layout)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(win)


def _capture_m16_conversations_demo(out_path: Path) -> Dict[str, Any]:
    from examples.widgets.m16_conversations_demo import M16ConversationsDemoWindow

    _set_light_theme()
    win = M16ConversationsDemoWindow()
    try:
        win.resize(1180, 720)
        win.show()
        _flush(350)
        if hasattr(win, "_onReplay"):
            win._onReplay()
            _flush(900)
        _save_grab(win, out_path, wait_ms=250)
        return {"method": "examples.widgets.m16_conversations_demo.M16ConversationsDemoWindow (M16, replayed sample conversation)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(win)


def _capture_command_palette_liber(out_path: Path) -> Dict[str, Any]:
    from PySide6.QtGui import QPainter
    from examples.liber_gallery.previews import create_preview_widget

    _set_light_theme()
    w = create_preview_widget("command_palette")
    try:
        w.setObjectName("Post6CmdPal")
        w.setStyleSheet("#Post6CmdPal { background-color: #f5f7fa; }")
        w.resize(860, 420)
        w.show()
        _flush(200)
        base_pm = w.grab()
        pal = getattr(w, "commandPalette", None)
        if pal is not None:
            pal.showPalette()
            _flush(220)
            pal_pm = pal.grab()
            p = QPainter(base_pm)
            x = max(16, (base_pm.width() - pal_pm.width()) // 2)
            y = 110
            p.drawPixmap(x, y, pal_pm)
            p.end()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        base_pm.save(str(out_path), "PNG")
        return {"method": "CommandManager + real CommandPalette popup composited", "backend": "Qt windows"}
    finally:
        _cleanup_widget(w)


def _capture_list_details_liber(out_path: Path) -> Dict[str, Any]:
    from qfluentwidgets import BodyLabel, CardWidget, ListDetailsView, StrongBodyLabel
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    _set_light_theme()
    outer = QWidget()
    outer.setObjectName("Post6ListDetails")
    outer.setStyleSheet("#Post6ListDetails { background-color: #f5f7fa; }")
    try:
        lay = QVBoxLayout(outer)
        lay.setContentsMargins(14, 14, 14, 14)
        view = ListDetailsView(outer)
        detail = CardWidget(view)
        dl = QVBoxLayout(detail)
        dl.setContentsMargins(24, 24, 24, 24)
        dl.setSpacing(10)
        dl.addWidget(StrongBodyLabel("warehouse_map.pcd", detail))
        info = BodyLabel("格式：二进制点云 (PCD)\n点数：100,000 点\n状态：已就绪\n\n宽屏下左右双栏展示，窄屏自动切换为单页下钻视图。", detail)
        info.setWordWrap(True)
        dl.addWidget(info)
        dl.addStretch(1)

        view.setItems([
            ("json", "config.json", {"fmt": "JSON"}),
            ("pcd", "warehouse_map.pcd", {"fmt": "PCD"}),
            ("pdf", "calibration_report.pdf", {"fmt": "PDF"}),
            ("glb", "scene.glb", {"fmt": "GLB"}),
        ])
        view.setDetailWidget(detail)
        view.selectItem("pcd")
        lay.addWidget(view, 1)
        outer.resize(900, 340)
        outer.show()
        _save_grab(outer, out_path, wait_ms=220)
        return {"method": "ListDetailsView (with active detail panel)", "backend": "Qt windows"}
    finally:
        _cleanup_widget(outer)


def _capture_extra_icons(out_path: Path) -> Dict[str, Any]:
    from examples.liber_gallery.extra_previews import _preview_extra_icons

    _set_light_theme()
    w = _preview_extra_icons()
    try:
        w.setObjectName("Post6ExtraIcons")
        w.setStyleSheet("#Post6ExtraIcons { background-color: #f5f7fa; }")
        w.resize(1040, 620)
        w.show()
        _save_grab(w, out_path, wait_ms=240)
        return {"method": "examples.liber_gallery.extra_previews:_preview_extra_icons", "backend": "Qt windows"}
    finally:
        _cleanup_widget(w)


def _list_details_hook(w):
    from qfluentwidgets import ListWidget

    lst = w.findChild(ListWidget)
    if lst is not None and lst.count() > 0:
        lst.setCurrentRow(1)
        _flush(120)


# ---------------------------------------------------------------------------
# Job registry
# ---------------------------------------------------------------------------

JOBS: Dict[str, Callable[[Path], Dict[str, Any]]] = {
    # --- docs/site/assets/liber/ (all 25 existing + 3 new) ---
    "liber/number-box.png": _make_liber_factory_job("liber/number-box.png", "number_box", (820, 190)),
    "liber/unit-spin-box.png": _make_liber_factory_job("liber/unit-spin-box.png", "unit_spin_box", (820, 190)),
    "liber/path-picker.png": _make_liber_factory_job("liber/path-picker.png", "path_picker", (820, 190)),
    "liber/chat-input.png": _make_liber_factory_job("liber/chat-input.png", "chat_input", (860, 290)),
    "liber/file-manager-page.png": _make_liber_factory_job("liber/file-manager-page.png", "file_manager_page", (1120, 620), wait_ms=220),
    "liber/sortable-table.png": _make_liber_factory_job("liber/sortable-table.png", "sortable_table", (880, 360)),
    "liber/fluent-data-grid.png": _make_liber_factory_job("liber/fluent-data-grid.png", "fluent_data_grid", (900, 320)),
    "liber/property-grid.png": _make_liber_factory_job("liber/property-grid.png", "property_grid", (880, 390)),
    "liber/fluent-form.png": _make_liber_factory_job("liber/fluent-form.png", "fluent_form", (860, 350)),
    "liber/top-navigation-bar.png": _make_liber_factory_job("liber/top-navigation-bar.png", "top_navigation_bar", (920, 280)),
    "liber/command-bar.png": _make_liber_factory_job("liber/command-bar.png", "command_bar", (860, 220)),
    "liber/command-palette.png": _capture_command_palette_liber,
    "liber/adaptive-layout.png": _make_liber_factory_job("liber/adaptive-layout.png", "adaptive_layout", (900, 270)),
    "liber/list-details-view.png": _capture_list_details_liber,
    "liber/fluent-dock-widget.png": _make_liber_factory_job("liber/fluent-dock-widget.png", "fluent_dock_widget", (960, 400)),
    "liber/state-feedback.png": _make_liber_factory_job("liber/state-feedback.png", "state_feedback", (880, 260)),
    "liber/status-indicators.png": _make_liber_factory_job("liber/status-indicators.png", "status_indicators", (860, 240)),
    "liber/assistant-panel.png": _make_liber_factory_job("liber/assistant-panel.png", "assistant_panel", (920, 460), wait_ms=260),
    "liber/ai-cards-diff.png": _make_liber_factory_job("liber/ai-cards-diff.png", "ai_cards_diff", (920, 560), wait_ms=200),
    "liber/echarts-chart.png": _capture_echarts_liber,
    "liber/scene-viewer-page.png": _capture_scene_viewer_page,
    "liber/scene-property-panel.png": _capture_scene_property_panel,
    "liber/scene-overlays-measure.png": _capture_scene_overlays_measure,
    "liber/drawing-view-workbench.png": _capture_drawing_workbench(blank=False),
    "liber/drawing-view-workbench-blank.png": _capture_drawing_workbench(blank=True),
    # 6 requested screenshots from pages-results/screenshot-needs.json + extra-icons
    "liber/remote-selector-m28.png": _capture_remote_selector_m28,
    "liber/async-form-wizard-m28.png": _capture_async_wizard_m28,
    "liber/filter-batch-edit-m22.png": _capture_filter_batch_edit_m22,
    "liber/drop-import-pipeline-m22.png": _capture_drop_import_pipeline_m22,
    "liber/m14-workspace-demo.png": _capture_m14_workspace_demo,
    "liber/m16-conversations-demo.png": _capture_m16_conversations_demo,
    "liber/extra-icons.png": _capture_extra_icons,
    # --- docs/site/assets/ root (outdated / inconsistent / clipped / titled custom & enhanced) ---
    "chat-streaming.png": _capture_chat_streaming,
    "chat-native.png": _capture_chat_native,
    "drawer-window.png": _capture_drawer_window,
    "top-navigation.png": _capture_top_navigation,
    "top-nav-bar.png": _capture_top_nav_bar,
    "menu-bar.png": _capture_menu_bar,
    "splitter.png": _capture_splitter,
    "command-bar.png": _capture_command_bar,
    "command-bar-movable.png": _capture_command_bar_movable,
    "command-bar-views.png": _capture_command_bar_views,
    "tool-panel.png": _capture_tool_panel,
    "tool-panel-views.png": _capture_tool_panel_views,
    "color-picker.png": _capture_color_picker,
    "screen-color-picker.png": _capture_screen_color_picker,
    "label-line-edit.png": _capture_label_line_edit,
    "sortable-table.png": _capture_sortable_table_root,
    "tooltip-slider.png": _capture_tooltip_slider,
    "sliders-preview.png": _capture_sliders_preview,
    "echarts-view.png": _capture_echarts_view,
    "echarts-dynamic.png": _capture_echarts_dynamic,
    "vispy-2d.png": _capture_vispy_2d,
    "vispy-3d.png": _capture_vispy_3d,
    "vispy-drawing.png": _capture_vispy_drawing,
}


def _init_app():
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication

    _ensure_windows_native()
    app = QApplication.instance() or QApplication(sys.argv)
    if os.name == "nt":
        win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        loaded: List[str] = []
        for fname in ("msyh.ttc", "msyhbd.ttc", "segoeui.ttf", "consola.ttf"):
            fpath = win_fonts / fname
            if fpath.exists():
                fid = QFontDatabase.addApplicationFont(str(fpath))
                if fid >= 0:
                    loaded.extend(QFontDatabase.applicationFontFamilies(fid))
        if loaded:
            preferred = next((f for f in loaded if "YaHei" in f), loaded[0])
            app.setFont(QFont(preferred, 10))
    _set_light_theme()
    return app


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh post6 GitHub Pages screenshots (assets only).")
    parser.add_argument("--only", type=str, default="", help="Comma-separated asset keys relative to docs/site/assets/")
    parser.add_argument("--list", action="store_true", help="List all screenshot job keys and exit")
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR, help="Directory for capture_report.json")
    args = parser.parse_args(argv)

    if args.list:
        for k in JOBS:
            print(k)
        return 0

    selected = list(JOBS.keys())
    if args.only.strip():
        wanted = [x.strip().replace("\\", "/") for x in args.only.split(",") if x.strip()]
        unknown = [x for x in wanted if x not in JOBS]
        if unknown:
            print(f"ERROR: Unknown job keys: {unknown}", file=sys.stderr)
            return 2
        selected = wanted

    _init_app()
    results: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []

    for idx, key in enumerate(selected, 1):
        out_path = ASSETS_DIR / key
        t0 = time.monotonic()
        print(f"[{idx}/{len(selected)}] Capturing {key} ...", flush=True)
        try:
            meta = JOBS[key](out_path)
            stats = _image_stats(out_path)
            # Basic content gate: avoid blank/placeholder images
            if stats["stdDev"] < 2.0 or stats["bytes"] < 2000:
                raise RuntimeError(f"Suspiciously blank/small image: {stats}")
            rec = {
                "asset": f"assets/{key}",
                "status": "ok",
                "elapsedSec": round(time.monotonic() - t0, 2),
                **meta,
                **stats,
            }
            results.append(rec)
            print(f"    OK {stats['width']}x{stats['height']} {stats['bytes']}B std={stats['stdDev']} uniq={stats['uniqueColorsSampled']}", flush=True)
        except Exception as exc:
            err = {"asset": f"assets/{key}", "status": "error", "error": f"{type(exc).__name__}: {exc}"}
            errors.append(err)
            results.append(err)
            print(f"    FAIL: {err['error']}", flush=True)

    args.report_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.report_dir / "capture_report.json"
    report = {
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "platform": os.environ.get("QT_QPA_PLATFORM"),
        "python": sys.version,
        "totalJobs": len(selected),
        "succeeded": len(selected) - len(errors),
        "failed": len(errors),
        "results": results,
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nReport written to {report_path}: {report['succeeded']}/{report['totalJobs']} succeeded")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
