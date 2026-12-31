# coding:utf-8
"""Render native Windows zh/en per-widget screenshots for the 36 Liber catalog entries.

Outputs (relative to docs/site):
- assets/widgets/<pageId>/<widgetId>.png        (Chinese UI, default)
- assets/en/widgets/<pageId>/<widgetId>.png     (English UI)

Native rendering is enforced: QT_QPA_PLATFORM must be ``windows`` (never
``offscreen``); Vispy/OpenGL and QtWebEngine previews are verified non-blank
and never use degraded fallbacks. Light theme, #009faa accent, Standard
density, and unified fonts/margins are applied for every capture.

Usage:
    python scripts/shots_liber.py [--only id1,id2] [--lang both|zh|en] [--report path.json]
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

DOCS_SITE_DIR = REPO_ROOT / "docs" / "site"

SIZES: Dict[str, Tuple[int, int]] = {
    "file_manager_page": (1360, 800),
    "scene_viewer_page": (1360, 800),
    "scene_property_panel": (1200, 720),
    "scene_overlays_measure": (1280, 760),
    "vispy_2d_3d_drawing": (1280, 860),
    "echarts_chart": (1080, 760),
    "chat_streaming_web": (1080, 680),
    "assistant_panel": (1080, 720),
    "ai_cards_diff": (1080, 760),
    "command_bar_variants": (1280, 720),
    "tool_panel": (1280, 680),
    "extra_icons": (1080, 700),
    "color_pickers": (1080, 760),
    "fluent_splitter": (1080, 700),
    "top_navigation_window": (1120, 680),
    "hybrid_window": (1120, 700),
    "drawer_window": (1080, 660),
    "top_navigation_bar": (1080, 640),
    "command_palette": (1080, 640),
    "property_grid": (1080, 700),
    "fluent_form": (1080, 640),
    "list_details_view": (1080, 640),
    "state_feedback": (1080, 640),
}
DEFAULT_SIZE = (1080, 640)

_VIEWCUBE_EN = {
    "顶": "Top",
    "底": "Bottom",
    "前": "Front",
    "后": "Back",
    "右": "Right",
    "左": "Left",
}


def _ensure_windows_native() -> None:
    plat = os.environ.get("QT_QPA_PLATFORM", "").strip().lower()
    if plat == "offscreen":
        raise RuntimeError("QT_QPA_PLATFORM=offscreen is forbidden; native windows rendering is required.")
    os.environ["QT_QPA_PLATFORM"] = "windows"


def _set_light_theme() -> None:
    from fluentkit import DensityMode, Theme, resetDesignTokens, setDensity, setReducedMotion, setTheme, setThemeColor

    resetDesignTokens()
    setTheme(Theme.LIGHT)
    setThemeColor("#009faa")
    setDensity(DensityMode.STANDARD)
    setReducedMotion(False)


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


def _wait_until(predicate: Callable[[], bool], timeout_ms: int = 15000, step_ms: int = 100) -> bool:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    elapsed = 0
    while elapsed < timeout_ms:
        if app is not None:
            app.processEvents()
        try:
            if predicate():
                return True
        except Exception:
            pass
        QTest.qWait(step_ms)
        elapsed += step_ms
    try:
        return bool(predicate())
    except Exception:
        return False


def _wait_js(view, js: str, timeout_ms: int = 8000) -> Any:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    result: Dict[str, Any] = {"done": False, "value": None}

    def _cb(val):
        result["value"] = val
        result["done"] = True

    try:
        view.page().runJavaScript(js, _cb)
    except Exception:
        return None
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


def _sanitize_scene_sources(scene_view, panel=None, layer_panel=None) -> None:
    for info in list(getattr(scene_view, "layers", lambda: [])() or []):
        src = str(getattr(info, "source", "") or "")
        if src:
            try:
                info.source = f"samples/{os.path.basename(src)}"
            except Exception:
                pass
    internal_layers = getattr(scene_view, "_layers", None)
    if isinstance(internal_layers, dict):
        for rec in internal_layers.values():
            info_obj = getattr(rec, "info", rec)
            src = str(getattr(info_obj, "source", "") or "")
            if src:
                try:
                    info_obj.source = f"samples/{os.path.basename(src)}"
                except Exception:
                    pass
    if layer_panel is not None:
        try:
            layer_panel.refresh()
        except Exception:
            pass
    if panel is not None:
        try:
            panel.refresh()
        except Exception:
            pass
        try:
            pg = getattr(panel, "propertyGrid", None) or getattr(panel, "_grid", None)
            if pg is not None and hasattr(pg, "propertyEditor"):
                ed = pg.propertyEditor("source")
                if ed is not None and hasattr(ed, "text"):
                    cur = str(ed.text() or "")
                    if cur and not cur.startswith("samples/"):
                        ed.setText(f"samples/{os.path.basename(cur)}")
        except Exception:
            pass


def _get_gl_canvas(holder):
    canvas = getattr(holder, "canvas", None)
    if canvas is not None:
        inner = getattr(canvas, "canvas", None)
        return inner if inner is not None else canvas
    return getattr(holder, "_canvas", None)


def _gl_canvas_nonblank(gl_canvas, label: str, min_colors: int = 10) -> int:
    import numpy as np

    img = gl_canvas.render()
    rgb = img[..., :3].reshape(-1, 3)
    uniq = int(len(np.unique(rgb, axis=0)))
    if uniq < min_colors:
        raise RuntimeError(f"[{label}] GL canvas looks blank/flat: only {uniq} unique RGB colors")
    return uniq


def _image_stats(path: Path) -> Dict[str, Any]:
    import numpy as np
    from PIL import Image

    arr = np.asarray(Image.open(path).convert("RGB"))
    h, w, _ = arr.shape
    flat = arr.reshape(-1, 3)
    step = max(1, len(flat) // 25000)
    sampled = flat[::step]
    uniq = int(len(np.unique(sampled, axis=0)))
    std = float(arr.std())
    bg = arr[2, 2].astype(int)
    dist = np.abs(arr.astype(int) - bg).sum(axis=2)
    non_bg_ratio = float((dist > 18).mean())
    return {
        "width": int(w),
        "height": int(h),
        "bytes": int(path.stat().st_size),
        "uniqueColorsSampled": uniq,
        "stdDev": round(std, 2),
        "nonBgRatio": round(non_bg_ratio, 4),
    }


def _save_and_crop(widget, out_path: Path, *, crop: bool = True, pad_logical: int = 18) -> Dict[str, Any]:
    import numpy as np
    from PIL import Image

    out_path.parent.mkdir(parents=True, exist_ok=True)
    _flush(160)
    pm = widget.grab()
    if pm.isNull():
        raise RuntimeError(f"Grab returned null pixmap for {out_path}")
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False, dir=str(out_path.parent)) as tf:
        tmp_path = Path(tf.name)
    try:
        if not pm.save(str(tmp_path), "PNG"):
            raise RuntimeError(f"Failed saving temporary PNG for {out_path}")
        raw = Image.open(tmp_path)
        if raw.mode in ("RGBA", "LA") or "transparency" in raw.info:
            rgba = raw.convert("RGBA")
            im = Image.new("RGB", rgba.size, (255, 255, 255))
            im.paste(rgba, mask=rgba.split()[3])
        else:
            im = raw.convert("RGB")
        if crop:
            arr = np.asarray(im)
            h, w, _ = arr.shape
            bg = arr[2, 2].astype(int)
            mask = np.abs(arr.astype(int) - bg).sum(axis=2) > 12
            ys, xs = np.where(mask)
            if len(xs) == 0 or len(ys) == 0:
                raise RuntimeError(f"Blank image captured for {out_path}")
            dpr = float(pm.width()) / max(1.0, float(widget.width()))
            pad = int(round(pad_logical * max(1.0, dpr)))
            left = max(0, int(xs.min()) - pad)
            top = max(0, int(ys.min()) - pad)
            right = min(w, int(xs.max()) + 1 + pad)
            bottom = min(h, int(ys.max()) + 1 + pad)
            min_w = min(w, int(round(760 * max(1.0, dpr))))
            min_h = min(h, int(round(220 * max(1.0, dpr))))
            if right - left < min_w:
                cx = (left + right) // 2
                left = max(0, cx - min_w // 2)
                right = min(w, left + min_w)
                left = max(0, right - min_w)
            if bottom - top < min_h:
                cy = (top + bottom) // 2
                top = max(0, cy - min_h // 2)
                bottom = min(h, top + min_h)
                top = max(0, bottom - min_h)
            if right - left < 80 or bottom - top < 60:
                raise RuntimeError(f"Captured content too small for {out_path}: {(left, top, right, bottom)}")
            im = im.crop((left, top, right, bottom))
        im.save(out_path, "PNG", optimize=True)
    finally:
        try:
            tmp_path.unlink()
        except OSError:
            pass
    stats = _image_stats(out_path)
    if stats["bytes"] < 2000 or stats["stdDev"] < 1.5:
        raise RuntimeError(f"Suspiciously blank/small image for {out_path}: {stats}")
    return stats


def _viewcube_patch_cm():
    from contextlib import contextmanager

    @contextmanager
    def _cm(enabled: bool):
        if not enabled:
            yield
            return
        try:
            from fluentkit.components.vispy import scene_overlays as so
        except Exception:
            yield
            return
        orig = list(getattr(so, "_CUBE_FACES", []))
        if not orig:
            yield
            return
        so._CUBE_FACES = [(mode, _VIEWCUBE_EN.get(label, label), idxs, normal) for mode, label, idxs, normal in orig]
        try:
            yield
        finally:
            so._CUBE_FACES = orig

    return _cm


def _build_top_navigation_window(lang: str):
    from PySide6.QtWidgets import QGridLayout, QVBoxLayout, QWidget
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        FluentIcon,
        StrongBodyLabel,
        SubtitleLabel,
        TopNavigationFluentWindow,
    )
    from examples.liber_gallery.preview_i18n import t

    w = TopNavigationFluentWindow()
    w.setWindowTitle(t("TopNavigationFluentWindow 示例", "TopNavigationFluentWindow Demo"))
    w.resize(1120, 680)

    p1 = QWidget()
    p1.setObjectName("topNavOverview")
    l1 = QVBoxLayout(p1)
    l1.setContentsMargins(24, 22, 24, 22)
    l1.setSpacing(14)
    l1.addWidget(SubtitleLabel(t("概览", "Overview"), p1))
    l1.addWidget(BodyLabel(t("顶部水平导航主窗口：集成 TopNavigationBar 并在页面间切换。", "Top horizontal navigation window with an integrated TopNavigationBar."), p1))
    grid = QGridLayout()
    grid.setSpacing(12)
    stats = [
        (t("活动图层", "Active Layers"), "5", t("点云 / 网格 / 栅格 / 贴图", "Point cloud / mesh / grid / image")),
        (t("实时帧率", "Live FPS"), "60", t("原生 OpenGL 渲染稳定", "Stable native OpenGL rendering")),
        (t("当前工作区", "Workspace"), t("激光雷达质检", "LiDAR QA"), t("工程场景与测量工具就绪", "Scene and measurement tools ready")),
    ]
    for col, (title, value, desc) in enumerate(stats):
        card = CardWidget(p1)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(6)
        cl.addWidget(CaptionLabel(title, card))
        val = StrongBodyLabel(value, card)
        val.setStyleSheet("font-size: 24px; font-weight: 600; background: transparent;")
        cl.addWidget(val)
        cl.addWidget(CaptionLabel(desc, card))
        grid.addWidget(card, 0, col)
    l1.addLayout(grid)
    l1.addStretch(1)

    p2 = QWidget()
    p2.setObjectName("topNavData")
    l2 = QVBoxLayout(p2)
    l2.setContentsMargins(24, 22, 24, 22)
    l2.setSpacing(12)
    l2.addWidget(SubtitleLabel(t("数据", "Data"), p2))
    data_card = CardWidget(p2)
    dl = QVBoxLayout(data_card)
    dl.setContentsMargins(18, 16, 18, 16)
    dl.setSpacing(8)
    for line in (
        t("warehouse_map.pcd · 4,280 KB · 已就绪", "warehouse_map.pcd · 4,280 KB · Ready"),
        t("calibration_report.pdf · 318 KB · 已锁定", "calibration_report.pdf · 318 KB · Locked"),
        t("nav_runtime.log · 88 KB · 异常", "nav_runtime.log · 88 KB · Error"),
    ):
        dl.addWidget(BodyLabel(line, data_card))
    l2.addWidget(data_card)
    l2.addStretch(1)

    p3 = QWidget()
    p3.setObjectName("topNavSettings")
    l3 = QVBoxLayout(p3)
    l3.setContentsMargins(24, 22, 24, 22)
    l3.setSpacing(12)
    l3.addWidget(SubtitleLabel(t("设置", "Settings"), p3))
    set_card = CardWidget(p3)
    sl = QVBoxLayout(set_card)
    sl.setContentsMargins(18, 16, 18, 16)
    sl.setSpacing(8)
    sl.addWidget(StrongBodyLabel(t("导航栏配置", "Navigation bar options"), set_card))
    sl.addWidget(BodyLabel(t("itemStyle = 'card'，当前页以卡片高亮展示；切换页面时自动同步选中状态。", "itemStyle = 'card'; the active page is highlighted and selection stays in sync."), set_card))
    l3.addWidget(set_card)
    l3.addStretch(1)

    w.addSubInterface(p1, FluentIcon.HOME, t("概览", "Overview"))
    w.addSubInterface(p2, FluentIcon.VIEW, t("数据", "Data"))
    w.addSubInterface(p3, FluentIcon.SETTING, t("设置", "Settings"))
    return w


def _build_hybrid_window(lang: str):
    try:
        from PySide6.QtQuickControls2 import QQuickStyle

        QQuickStyle.setStyle("Basic")
    except Exception:
        pass
    from PySide6.QtWidgets import QGridLayout, QVBoxLayout, QWidget
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, FluentIcon, StrongBodyLabel, SubtitleLabel
    from fluentkit.hybrid import FluentHybridWindow
    from examples.liber_gallery.preview_i18n import t

    w = FluentHybridWindow()
    w.setWindowTitle(t("FluentHybridWindow 示例", "FluentHybridWindow Demo"))
    w.resize(1120, 700)

    p1 = QWidget()
    p1.setObjectName("hybridHome")
    l1 = QVBoxLayout(p1)
    l1.setContentsMargins(26, 24, 26, 24)
    l1.setSpacing(14)
    l1.addWidget(SubtitleLabel(t("Hybrid 首页内容", "Hybrid Home Content"), p1))
    l1.addWidget(BodyLabel(t("QML 标题栏与侧栏 + QWidget 内容页混合构成的桌面窗口框架。", "Hybrid desktop window combining QML chrome with QWidget content pages."), p1))
    grid = QGridLayout()
    grid.setSpacing(12)
    for col, (title, desc) in enumerate(
        (
            (t("QML 标题栏", "QML Title Bar"), t("窗口按钮、拖拽区域与主题按钮由 Qt Quick 渲染。", "Window buttons, drag area, and theme action render in Qt Quick.")),
            (t("QML 侧栏", "QML Sidebar"), t("页面切换与选中指示与 QWidget 内容同步。", "Navigation selection stays synced with QWidget pages.")),
            (t("主题同步", "Theme Sync"), t("浅色 / 深色主题在 QML 与 Qt Widgets 间同步。", "Light and dark themes stay synced across QML and QWidgets.")),
        )
    ):
        card = CardWidget(p1)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(6)
        cl.addWidget(StrongBodyLabel(title, card))
        body = CaptionLabel(desc, card)
        body.setWordWrap(True)
        cl.addWidget(body)
        grid.addWidget(card, 0, col)
    l1.addLayout(grid)
    l1.addStretch(1)

    p2 = QWidget()
    p2.setObjectName("hybridSettings")
    l2 = QVBoxLayout(p2)
    l2.setContentsMargins(26, 24, 26, 24)
    l2.setSpacing(12)
    l2.addWidget(SubtitleLabel(t("Hybrid 设置内容", "Hybrid Settings Content"), p2))
    card = CardWidget(p2)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(16, 14, 16, 14)
    cl.setSpacing(6)
    cl.addWidget(StrongBodyLabel(t("窗口材质与密度", "Window material & density"), card))
    cl.addWidget(BodyLabel(t("支持 Solid / Mica / Acrylic 与三档信息密度。", "Supports Solid / Mica / Acrylic materials and three density modes."), card))
    l2.addWidget(card)
    l2.addStretch(1)

    w.addSubInterface(p1, FluentIcon.HOME, t("首页", "Home"))
    w.addSubInterface(p2, FluentIcon.SETTING, t("设置", "Settings"))
    return w


def _prepare_and_verify(fkey: str, widget, lang: str) -> Dict[str, Any]:
    evidence: Dict[str, Any] = {}
    en = lang == "en"

    if fkey == "drawer_window":
        drawer = getattr(widget, "drawerLeft", None)
        if drawer is not None:
            drawer.show_drawer()
            _flush(420)
            evidence["drawerOpen"] = True
        return evidence

    if fkey == "echarts_chart":
        mount = getattr(widget, "_mount_real", None)
        if not callable(mount):
            raise RuntimeError("echarts_chart preview has no _mount_real")
        mount()
        state = getattr(widget, "_mounted_state", {}) or {}
        chart = state.get("chart")
        if chart is None:
            raise RuntimeError("EChartsWidget failed to mount: chart is None")
        ok = _wait_until(lambda: bool(getattr(chart, "isLoaded", False)), timeout_ms=15000)
        if not ok:
            raise RuntimeError("EChartsWidget did not finish loading within 15s")
        _flush(900)
        has_canvas = _wait_js(chart, "!!(document.querySelector('canvas') && document.querySelector('canvas').width > 100)")
        if not has_canvas:
            try:
                from fluentkit import isDarkThemeMode
                from examples.liber_gallery.previews import _build_demo_echarts_option

                cfg = _build_demo_echarts_option(isDarkThemeMode())
                chart.setOption(cfg)
                _flush(900)
                has_canvas = _wait_js(chart, "!!(document.querySelector('canvas') && document.querySelector('canvas').width > 100)")
            except Exception:
                pass
        if not has_canvas:
            raise RuntimeError("EChartsWidget canvas did not initialize")
        cfg = None
        try:
            cfg = widget._chart_manager.get_chart_config("gallery_demo")
        except Exception:
            pass
        if isinstance(cfg, dict):
            blob = json.dumps(cfg, ensure_ascii=False)
            if en and re.search(r"[\u4e00-\u9fff]", blob):
                raise RuntimeError(f"ECharts option still contains Chinese: {blob[:200]}")
            evidence["chartTitle"] = str((cfg.get("title") or {}).get("text", ""))
        evidence["backend"] = "windows QtWebEngine Chromium"
        evidence["webCanvasReady"] = bool(has_canvas)
        _flush(400)
        return evidence

    if fkey == "chat_streaming_web":
        mount = getattr(widget, "_mount_real", None)
        if not callable(mount):
            raise RuntimeError("chat_streaming_web preview has no _mount_real")
        mount()
        state = getattr(widget, "_mounted_state", {}) or {}
        view = state.get("view")
        if view is None:
            info = getattr(widget, "_info_label", None)
            raise RuntimeError(f"StreamingChatView failed to mount: {info.text() if info is not None else 'no view'}")
        ready = _wait_until(lambda: bool(state.get("ready")), timeout_ms=15000)
        if not ready:
            ready = bool(_wait_js(view, "document.body && document.body.innerText.length > 0", timeout_ms=5000))
        if not ready:
            raise RuntimeError("StreamingChatView pageReady/DOM did not become ready within 15s")
        _flush(1000)
        dom_text = _wait_js(view, "document.body ? document.body.innerText : ''")
        if not dom_text:
            raise RuntimeError("StreamingChatView DOM appears empty after appendMessage")
        if en and re.search(r"[\u4e00-\u9fff]", str(dom_text)):
            raise RuntimeError(f"StreamingChatView DOM still contains Chinese: {str(dom_text)[:200]}")
        evidence["backend"] = "windows QtWebEngine Chromium"
        evidence["domReady"] = True
        evidence["domTextLen"] = len(str(dom_text))
        evidence["domPreview"] = str(dom_text)[:80].replace("\n", " ")
        return evidence

    if fkey == "scene_viewer_page":
        scene = getattr(widget, "sceneView", None)
        panel = getattr(widget, "propertyPanel", None)
        layer_panel = getattr(widget, "layerPanel", None)
        if scene is None:
            raise RuntimeError("SceneViewerPage missing sceneView")
        _flush(250)
        layers = scene.layers() if hasattr(scene, "layers") else []
        if len(layers) < 5:
            raise RuntimeError(f"SceneViewerPage expected >=5 layers, got {len(layers)}")
        _sanitize_scene_sources(scene, panel, layer_panel)
        scene.set_camera_state(center=(0.6, 0.2, 0.3), distance=9.2, elevation=26.0, azimuth=42.0)
        _flush(320)
        canvas = _get_gl_canvas(scene)
        gl_colors = _gl_canvas_nonblank(canvas, "scene-viewer-page", min_colors=25) if canvas is not None else -1
        evidence.update(
            backend=f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            layers=len(layers),
            glUniqueColors=gl_colors,
            renderBackend=str(getattr(scene, "render_backend", "")),
        )
        return evidence

    if fkey == "scene_property_panel":
        scene = getattr(widget, "sceneView", None)
        panel = getattr(widget, "propertyPanel", None)
        if scene is None or panel is None:
            raise RuntimeError("scene_property_panel preview missing sceneView/propertyPanel")
        _flush(250)
        _sanitize_scene_sources(scene, panel)
        scene.set_camera_state(center=(0.0, 0.0, 0.2), distance=7.8, elevation=28.0, azimuth=45.0)
        _flush(300)
        canvas = _get_gl_canvas(scene)
        gl_colors = _gl_canvas_nonblank(canvas, "scene-property-panel", min_colors=20) if canvas is not None else -1
        evidence.update(
            backend=f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            layers=len(scene.layers()),
            glUniqueColors=gl_colors,
            renderBackend=str(getattr(scene, "render_backend", "")),
        )
        return evidence

    if fkey == "scene_overlays_measure":
        scene = getattr(widget, "sceneView", None)
        layer_panel = getattr(widget, "layerPanel", None)
        if scene is None:
            raise RuntimeError("scene_overlays_measure preview missing sceneView")
        _flush(300)
        _sanitize_scene_sources(scene, None, layer_panel)
        scene.set_camera_state(center=(0.2, -0.8, 0.2), distance=13.5, elevation=32.0, azimuth=18.0)
        _flush(320)
        canvas = _get_gl_canvas(scene)
        gl_colors = _gl_canvas_nonblank(canvas, "scene-overlays-measure", min_colors=25) if canvas is not None else -1
        evidence.update(
            backend=f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            layers=len(scene.layers()),
            glUniqueColors=gl_colors,
            renderBackend=str(getattr(scene, "render_backend", "")),
        )
        return evidence

    if fkey == "vispy_2d_3d_drawing":
        w2d = getattr(widget, "w2d", None)
        w3d = getattr(widget, "w3d", None)
        if w2d is None or w3d is None:
            raise RuntimeError("vispy_2d_3d_drawing preview missing w2d/w3d")
        for w in (w2d, w3d):
            try:
                w.set_theme("light")
            except Exception:
                pass
        _flush(300)
        try:
            w2d.canvas.view.camera.set_range(x=(-0.6, 10.6), y=(-1.6, 1.6))
            if hasattr(w2d.canvas, "update_grid"):
                w2d.canvas.update_grid()
        except Exception:
            pass
        _flush(300)
        c2 = _get_gl_canvas(w2d)
        c3 = _get_gl_canvas(w3d)
        colors2 = _gl_canvas_nonblank(c2, "vispy-2d", min_colors=4) if hasattr(c2, "render") else -1
        colors3 = _gl_canvas_nonblank(c3, "vispy-3d", min_colors=20) if hasattr(c3, "render") else -1
        if colors3 < 20:
            raise RuntimeError(f"VispyWidget3D canvas blank: {colors3}")
        evidence.update(
            backend=f"windows native OpenGL (vispy {__import__('vispy').__version__})",
            gl2dUniqueColors=colors2,
            gl3dUniqueColors=colors3,
        )
        return evidence

    return evidence


def _is_window_entry(fkey: str) -> bool:
    return fkey in ("top_navigation_window", "hybrid_window")


def _capture_one(item: Dict[str, Any], lang: str, site_dir: Path) -> Dict[str, Any]:
    from examples.liber_gallery.catalog import CATEGORY_MAP
    from examples.liber_gallery.preview_i18n import (
        collect_cjk_texts,
        localize_widget_tree_en,
        preview_language_context,
    )
    from examples.liber_gallery.previews import create_preview_widget

    eid = str(item["id"])
    page_id = CATEGORY_MAP[str(item["categoryId"])]["pageId"]
    fkey = str(item["previewFactory"])
    en = lang == "en"
    if en:
        out_path = site_dir / "assets" / "en" / "widgets" / page_id / f"{eid}.png"
    else:
        out_path = site_dir / "assets" / "widgets" / page_id / f"{eid}.png"

    size = SIZES.get(fkey, DEFAULT_SIZE)
    t0 = time.monotonic()
    evidence: Dict[str, Any] = {}
    widget = None
    audit_remaining: List[str] = []
    with preview_language_context(lang), _viewcube_patch_cm()(en):
        _set_light_theme()
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            from PySide6.QtGui import QFont, QFontDatabase

            families = list(QFontDatabase.families())
            if en:
                pref = "Segoe UI" if "Segoe UI" in families else "Microsoft YaHei"
            else:
                pref = "Microsoft YaHei" if "Microsoft YaHei" in families else ("Microsoft YaHei UI" if "Microsoft YaHei UI" in families else "Segoe UI")
            app.setFont(QFont(pref, 10))
        try:
            if fkey == "top_navigation_window":
                widget = _build_top_navigation_window(lang)
            elif fkey == "hybrid_window":
                widget = _build_hybrid_window(lang)
            else:
                widget = create_preview_widget(fkey)
                widget.resize(size[0], size[1])
            widget.show()
            _flush(320 if not fkey.startswith("scene_") else 380)
            evidence = _prepare_and_verify(fkey, widget, lang)
            if en:
                localize_widget_tree_en(widget)
                _flush(220)
                if fkey in ("scene_viewer_page", "scene_property_panel", "scene_overlays_measure"):
                    localize_widget_tree_en(widget)
                    _flush(160)
                audit_remaining = collect_cjk_texts(widget, visible_only=True)
                if audit_remaining:
                    evidence["cjkRemaining"] = audit_remaining
            if _is_window_entry(fkey):
                _flush(500 if fkey == "hybrid_window" else 200)
            stats = _save_and_crop(widget, out_path, crop=not _is_window_entry(fkey))
            evidence.update(stats)
        finally:
            if widget is not None:
                _cleanup_widget(widget)
            _flush(80)

    rec = {
        "entryId": eid,
        "pageId": page_id,
        "widgetId": eid,
        "language": lang,
        "factory": fkey,
        "path": out_path.relative_to(site_dir).as_posix(),
        "logicalSize": [int(size[0]), int(size[1])] if not _is_window_entry(fkey) else None,
        "elapsedSec": round(time.monotonic() - t0, 2),
        **evidence,
    }
    return rec


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render native Windows zh/en per-widget Liber Gallery screenshots.")
    parser.add_argument("--only", type=str, default="", help="Comma-separated entry ids to render")
    parser.add_argument("--lang", choices=("both", "zh", "en"), default="both")
    parser.add_argument("--site-dir", type=Path, default=DOCS_SITE_DIR)
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args(argv)

    _ensure_windows_native()

    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from examples.liber_gallery.catalog import CATALOG

    app = QApplication.instance() or QApplication(sys.argv)
    if os.name == "nt":
        win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        loaded: List[str] = []
        for fname in ("msyh.ttc", "msyhbd.ttc", "segoeui.ttf", "segoeuib.ttf", "consola.ttf"):
            fpath = win_fonts / fname
            if fpath.exists():
                fid = QFontDatabase.addApplicationFont(str(fpath))
                if fid >= 0:
                    loaded.extend(QFontDatabase.applicationFontFamilies(fid))
        if loaded:
            pref = next((f for f in loaded if "YaHei" in f), loaded[0])
            app.setFont(QFont(pref, 10))

    entries = list(CATALOG)
    if args.only.strip():
        wanted = [x.strip() for x in args.only.split(",") if x.strip()]
        known = {str(e["id"]) for e in entries}
        unknown = [w for w in wanted if w not in known]
        if unknown:
            print(f"ERROR: unknown entry ids: {unknown}", file=sys.stderr)
            return 2
        entries = [e for e in entries if str(e["id"]) in wanted]

    langs = ["zh", "en"] if args.lang == "both" else [args.lang]
    site_dir: Path = args.site_dir
    results: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    total_jobs = len(entries) * len(langs)
    idx = 0
    for item in entries:
        for lang in langs:
            idx += 1
            eid = str(item["id"])
            print(f"[{idx}/{total_jobs}] {lang} {eid} ...", flush=True)
            try:
                rec = _capture_one(item, lang, site_dir)
                results.append(rec)
                rem = rec.get("cjkRemaining")
                if rem:
                    msg = f"Chinese text remains in English preview {eid}: {rem}"
                    errors.append({"entryId": eid, "language": lang, "error": msg})
                    print(f"    AUDIT FAIL: {rem}", flush=True)
                else:
                    extra = ""
                    if rec.get("glUniqueColors") is not None:
                        extra = f" glColors={rec.get('glUniqueColors')}"
                    if rec.get("gl3dUniqueColors") is not None:
                        extra = f" gl2d={rec.get('gl2dUniqueColors')} gl3d={rec.get('gl3dUniqueColors')}"
                    if rec.get("webCanvasReady") is not None:
                        extra = " webCanvas=ok"
                    if rec.get("domTextLen") is not None:
                        extra = f" domLen={rec.get('domTextLen')}"
                    print(
                        f"    OK {rec.get('path')} {rec.get('width')}x{rec.get('height')} "
                        f"{rec.get('bytes')}B std={rec.get('stdDev')} uniq={rec.get('uniqueColorsSampled')}{extra}",
                        flush=True,
                    )
            except Exception as exc:
                err = {"entryId": eid, "language": lang, "error": f"{type(exc).__name__}: {exc}"}
                errors.append(err)
                print(f"    FAIL: {err['error']}", flush=True)

    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        report = {
            "generatedAt": datetime.now().isoformat(timespec="seconds"),
            "platform": os.environ.get("QT_QPA_PLATFORM"),
            "python": sys.version,
            "totalJobs": total_jobs,
            "succeeded": len(results),
            "failed": len(errors),
            "results": results,
            "errors": errors,
        }
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Report written to {args.report}")

    print(f"\nDone: {len(results)} captured, {len(errors)} failed/audit errors.")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
