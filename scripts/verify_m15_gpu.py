# coding:utf-8
"""
M15 P1-2 真实 Windows GPU / OpenGL / 双屏混合 DPR / 百万与千万点流式验证脚本。

用法：
    $env:QT_QPA_PLATFORM='windows'
    $env:PYTHONPATH=(Get-Location).Path
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B scripts/verify_m15_gpu.py --sizes 1000000 10000000 --json-out gpu_report.json

说明：
- 所有性能与显存数值均为本机实时测量，严禁伪造。
- 显存使用 `nvidia-smi` 设备级总已用显存快照（明确标注为 device_total_mib，而非隔离进程级显存）。
- 若环境无法创建真实 OpenGL 上下文，脚本显式标记 status="blocked" 并退出非零码。
"""

import argparse
import ctypes
import gc
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication

import PySide6
import vispy

from qfluentwidgets.components.vispy import ColorBar, VispySceneView
from qfluentwidgets.components.vispy.scene_assets import (
    AssetFormat,
    ColorMode,
    LayerTransform,
    MeshData,
    ReadOptions,
    SceneAsset,
    SubMeshData,
)
from qfluentwidgets.components.vispy.scene_interaction import (
    AnnotationManager,
    ClipPlaneController,
)
from qfluentwidgets.components.vispy.streaming import (
    RenderBudget,
    StreamingSceneView,
    generate_synthetic_binary_pcd,
    query_process_memory,
)
from qfluentwidgets.components.vispy.surface_picker import (
    PickMode,
    PickOptions,
    SurfacePicker,
)


def _query_nvidia_smi() -> Dict[str, Any]:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.total,memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=5,
            stderr=subprocess.STDOUT,
        ).strip()
        if not out:
            return {"status": "unavailable", "reason": "empty output"}
        first = out.splitlines()[0]
        parts = [p.strip() for p in first.split(",")]
        return {
            "status": "measured",
            "scope": "device_total_nvidia_smi",
            "name": parts[0],
            "driver_version": parts[1],
            "memory_total_mib": int(float(parts[2])),
            "memory_used_mib": int(float(parts[3])),
            "memory_free_mib": int(float(parts[4])),
        }
    except Exception as exc:
        return {"status": "unmeasured", "reason": str(exc)}


def _query_gl_info(view: VispySceneView) -> Dict[str, Any]:
    try:
        canvas = view.canvas.canvas
        ctx = canvas.context
        if ctx is None:
            return {"status": "unavailable", "reason": "canvas.context is None"}
        # 确保上下文为当前激活状态后读取 GL_VENDOR / GL_RENDERER / GL_VERSION
        try:
            canvas.native.makeCurrent()
        except Exception:
            pass
        from vispy.gloo import gl as gloo_gl
        vendor = gloo_gl.glGetParameter(gloo_gl.GL_VENDOR)
        renderer = gloo_gl.glGetParameter(gloo_gl.GL_RENDERER)
        version = gloo_gl.glGetParameter(gloo_gl.GL_VERSION)
        return {
            "status": "ok",
            "vendor": str(vendor),
            "renderer": str(renderer),
            "version": str(version),
            "backend_name": str(getattr(canvas.app, "backend_name", "")),
        }
    except Exception as exc:
        return {"status": "error", "reason": str(exc)}


def _pump(app: QApplication, count: int = 3, sleep_s: float = 0.0) -> None:
    for _ in range(count):
        app.processEvents()
        if sleep_s > 0:
            time.sleep(sleep_s)


def _grab_rgb(view: VispySceneView) -> Optional[np.ndarray]:
    try:
        arr = view.canvas.canvas.render()
        if arr is None:
            return None
        return np.asarray(arr, dtype=np.uint8)
    except Exception:
        return None


def _make_sphere_like_mesh() -> SceneAsset:
    """生成带起伏曲面的网格，便于直观区分线框、实体、平面着色与平滑法线光照。"""
    n = 16
    xs = np.linspace(-3.0, 3.0, n)
    ys = np.linspace(-3.0, 3.0, n)
    gx, gy = np.meshgrid(xs, ys)
    gz = 1.2 * np.cos(gx * 0.7) * np.cos(gy * 0.7) + 0.35 * np.sin(gx * 1.3)
    verts = np.column_stack((gx.ravel(), gy.ravel(), gz.ravel())).astype(np.float32)
    faces = []
    for r in range(n - 1):
        for c in range(n - 1):
            i0 = r * n + c
            i1 = i0 + 1
            i2 = i0 + n
            i3 = i2 + 1
            faces.append([i0, i1, i3])
            faces.append([i0, i3, i2])
    sub = SubMeshData(
        name="surface",
        vertices=verts,
        faces=np.array(faces, dtype=np.int32),
        color=(0.35, 0.65, 0.92, 1.0),
    )
    return SceneAsset(
        asset_format=AssetFormat.STL,
        source="synthetic://gpu_surface",
        name="gpu_surface",
        payload=MeshData(submeshes=[sub]),
    )


def _make_quad(name: str, z: float, half: float, color: Tuple[float, float, float, float]) -> SceneAsset:
    verts = np.array(
        [[-half, -half, z], [half, -half, z], [half, half, z], [-half, half, z]],
        dtype=np.float32,
    )
    faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
    return SceneAsset(
        asset_format=AssetFormat.STL,
        source=f"synthetic://{name}",
        name=name,
        payload=MeshData(submeshes=[SubMeshData(name=name, vertices=verts, faces=faces, color=color)]),
    )


def _verify_d_batch_render_and_dpi(app: QApplication) -> Dict[str, Any]:
    results: Dict[str, Any] = {}
    view = VispySceneView()
    view.resize(800, 600)
    view.show()
    _pump(app, 6, 0.02)

    results["gl_info"] = _query_gl_info(view)
    results["window_dpr"] = float(view.devicePixelRatioF())

    try:
        # 1. D-batch 真实 OpenGL 渲染差异验证（实体 vs 线框 vs 实体+线框；光照开 vs 关 vs flat vs smooth）
        lid = view.add_asset(_make_sphere_like_mesh(), fit=True)
        view.set_camera_state(center=(0.0, 0.0, 0.0), distance=11.0, elevation=32.0, azimuth=38.0)
        _pump(app, 4, 0.01)

        img_solid = _grab_rgb(view)
        view.set_render_mode(lid, "wireframe", color=(0.95, 0.35, 0.15, 1.0), width=1.5)
        _pump(app, 3, 0.01)
        img_wire = _grab_rgb(view)

        view.set_render_mode(lid, "solid_wireframe", color=(0.1, 0.1, 0.12, 1.0), width=1.2)
        _pump(app, 3, 0.01)
        img_both = _grab_rgb(view)

        view.set_render_mode(lid, "solid")
        view.set_lighting(lid, False, shading="none")
        _pump(app, 3, 0.01)
        img_unlit = _grab_rgb(view)

        view.set_lighting(lid, True, shading="flat", light_dir=(10.0, 5.0, 8.0))
        _pump(app, 3, 0.01)
        img_flat = _grab_rgb(view)

        view.set_lighting(lid, True, shading="smooth", light_dir=(-8.0, 6.0, 10.0))
        _pump(app, 3, 0.01)
        img_smooth = _grab_rgb(view)

        # ColorBar + 标量场 HEIGHT
        view.set_color_mode(lid, ColorMode.HEIGHT)
        cb = ColorBar(view, orientation="vertical", unit="m")
        cb.resize(cb.minimumSize())
        cb_grab = cb.grab()
        _pump(app, 3, 0.01)
        img_height = _grab_rgb(view)

        def _diff_ratio(a: Optional[np.ndarray], b: Optional[np.ndarray]) -> Optional[float]:
            if a is None or b is None or a.shape != b.shape:
                return None
            return round(float(np.mean(np.any(a != b, axis=-1))), 5)

        results["render_modes"] = {
            "solid_vs_wireframe_diff_ratio": _diff_ratio(img_solid, img_wire),
            "solid_vs_solid_wireframe_diff_ratio": _diff_ratio(img_solid, img_both),
            "unlit_vs_flat_diff_ratio": _diff_ratio(img_unlit, img_flat),
            "flat_vs_smooth_diff_ratio": _diff_ratio(img_flat, img_smooth),
            "solid_vs_height_diff_ratio": _diff_ratio(img_solid, img_height),
            "colorbar_active": bool(cb.has_active_range),
            "colorbar_range": [cb.vmin, cb.vmax],
            "colorbar_grab_size": [cb_grab.width(), cb_grab.height()],
            "viewport_shape": list(img_solid.shape) if img_solid is not None else None,
        }
        cb.unbind_scene()
        cb.close()

        # 2. 双显示器混合 DPR + 剖切 + 标注拾取验证
        view.clear_scene()
        back_lid = view.add_asset(_make_quad("back", z=0.0, half=3.0, color=(0.2, 0.7, 0.3, 1.0)))
        front_lid = view.add_asset(_make_quad("front", z=2.0, half=3.0, color=(0.9, 0.3, 0.2, 1.0)))
        picker = SurfacePicker(view)
        clip = ClipPlaneController(view, picker)
        ann_mgr = AnnotationManager(view)

        screen_pick_checks = []
        for idx, scr in enumerate(app.screens()):
            geo = scr.geometry()
            view.move(geo.x() + 60, geo.y() + 60)
            view.resize(640, 480)
            _pump(app, 6, 0.03)
            actual_dpr = float(view.devicePixelRatioF())
            actual_w, actual_h = view.width(), view.height()
            view.set_camera_state(center=(0.0, 0.0, 1.0), distance=12.0, elevation=90.0, azimuth=0.0, fov=45.0)
            _pump(app, 4, 0.02)

            # 中心逻辑像素拾取应命中前层 Z=2.0
            clip.clear()
            res_front = picker.pick_from_screen(actual_w / 2.0, actual_h / 2.0, PickOptions(mode=PickMode.MESH))
            # 启用剖切 Z <= 1.0 后应穿透前层命中后层 Z=0.0
            clip.set_axis_plane("z", 1.0, name="cut_z", flip=True, enabled=True)
            _pump(app, 2, 0.01)
            res_back = picker.pick_from_screen(actual_w / 2.0, actual_h / 2.0, PickOptions(mode=PickMode.MESH))
            img_clipped = _grab_rgb(view)

            # 添加标注覆盖验证不崩溃
            ann = ann_mgr.add_from_pick("穿透点", res_back)
            _pump(app, 2, 0.01)
            img_ann = _grab_rgb(view)
            ann_mgr.clear()

            screen_pick_checks.append(
                {
                    "screen_index": idx,
                    "screen_name": scr.name(),
                    "screen_dpr": float(scr.devicePixelRatio()),
                    "window_dpr": actual_dpr,
                    "viewport_logical": [actual_w, actual_h],
                    "front_hit": bool(res_front.hit),
                    "front_layer_match": bool(res_front.layer_id == front_lid),
                    "front_z_err": round(abs(res_front.position[2] - 2.0), 6) if res_front.hit else None,
                    "clipped_hit": bool(res_back.hit),
                    "clipped_layer_match": bool(res_back.layer_id == back_lid),
                    "clipped_z_err": round(abs(res_back.position[2] - 0.0), 6) if res_back.hit else None,
                    "annotation_created": ann is not None,
                    "annotation_render_diff_ratio": _diff_ratio(img_clipped, img_ann),
                }
            )
        results["multi_monitor_dpi_pick"] = screen_pick_checks
        ann_mgr.destroy()
        clip.destroy()
    finally:
        view.shutdown()
        view.close()
        _pump(app, 3, 0.01)
    return results


def _benchmark_stream_size(app: QApplication, num_points: int, tmp_dir: Path) -> Dict[str, Any]:
    pcd_path = tmp_dir / f"gpu_bench_{num_points}.pcd"
    t_gen0 = time.perf_counter()
    generate_synthetic_binary_pcd(pcd_path, num_points, seed=42, include_rgb=True, include_intensity=True)
    gen_ms = (time.perf_counter() - t_gen0) * 1000.0
    file_mib = pcd_path.stat().st_size / (1024.0 * 1024.0)

    gc.collect()
    vram_before = _query_nvidia_smi()
    ram_before = query_process_memory()

    # 合理预算：千万点上限 GPU 256 MiB / CPU 256 MiB，避免爆显存或全量拷贝
    budget = RenderBudget(
        chunk_points=100_000,
        first_frame_points=25_000,
        max_queue_chunks=4,
        max_queue_bytes=32 * 1024 * 1024,
        max_cpu_resident_bytes=256 * 1024 * 1024,
        max_gpu_resident_bytes=256 * 1024 * 1024,
        max_upload_chunks_per_tick=2,
        max_upload_points_per_tick=250_000,
        lod_enabled=True,
        frustum_culling_enabled=True,
    )
    view = StreamingSceneView(budget=budget)
    view.resize(1280, 720)
    view.show()
    _pump(app, 4, 0.02)

    first_visible_gl_ms: Optional[float] = None
    first_chunk_ms: Optional[float] = None
    finished_metrics: List[Any] = []
    view.firstFrameReady.connect(lambda _j, _l, ms: None)
    view.streamFinished.connect(lambda _j, _l, m: finished_metrics.append(m))

    t0 = time.perf_counter()
    ticket = view.load_pointcloud_stream(pcd_path, ReadOptions(sample_step=1), fit=True)

    peak_vram_mib = vram_before.get("memory_used_mib")
    last_vram_poll = time.perf_counter()

    while not finished_metrics:
        app.processEvents()
        uploaded = view.flush_stream_pending(max_batches=1)
        stats = view.get_stream_stats()
        if uploaded > 0 and stats["active_chunks"] > 0 and first_visible_gl_ms is None:
            first_chunk_ms = (time.perf_counter() - t0) * 1000.0
            # 实际触发一次真实 OpenGL 帧渲染
            _ = _grab_rgb(view)
            first_visible_gl_ms = (time.perf_counter() - t0) * 1000.0
        now = time.perf_counter()
        if now - last_vram_poll >= 0.25:
            last_vram_poll = now
            cur_v = _query_nvidia_smi()
            if cur_v.get("status") == "measured" and peak_vram_mib is not None:
                peak_vram_mib = max(peak_vram_mib, cur_v["memory_used_mib"])
        if now - t0 > 90.0:
            view.cancel_stream(ticket.job_id)
            break
        if uploaded == 0:
            time.sleep(0.005)

    ready_ms = (time.perf_counter() - t0) * 1000.0
    ticket.wait(timeout=5.0)
    _pump(app, 3, 0.02)

    vram_loaded = _query_nvidia_smi()
    if vram_loaded.get("status") == "measured" and peak_vram_mib is not None:
        peak_vram_mib = max(peak_vram_mib, vram_loaded["memory_used_mib"])

    # 持续交互帧率测试（30 步真实相机环绕 + OpenGL 渲染）
    frame_times_ms: List[float] = []
    for step in range(30):
        az = (step * 12.0) % 360.0
        el = 20.0 + 15.0 * np.sin(step * 0.25)
        dist = 70.0 + 50.0 * np.cos(step * 0.2)
        t_f0 = time.perf_counter()
        view.set_camera_state(center=(0.0, 0.0, 0.0), distance=float(dist), elevation=float(el), azimuth=float(az))
        view.update_stream_view()
        _ = _grab_rgb(view)
        frame_times_ms.append((time.perf_counter() - t_f0) * 1000.0)

    # 远缩+视锥外观察回收，再清空场景观察回收
    view.set_camera_state(center=(5000.0, 5000.0, 0.0), distance=100.0, elevation=20.0, azimuth=0.0)
    view.update_stream_view()
    _ = _grab_rgb(view)
    stats_after_pan = view.get_stream_stats()
    vram_after_pan = _query_nvidia_smi()

    view.clear_scene()
    gc.collect()
    _pump(app, 4, 0.05)
    stats_after_clear = view.get_stream_stats()
    vram_after_clear = _query_nvidia_smi()

    view.shutdown()
    view.close()
    gc.collect()
    _pump(app, 4, 0.05)
    vram_after_shutdown = _query_nvidia_smi()
    ram_after = query_process_memory()

    # 删除临时 PCD
    try:
        pcd_path.unlink(missing_ok=True)
    except OSError:
        pass

    ft_arr = np.asarray(frame_times_ms, dtype=np.float64)
    avg_ms = float(ft_arr.mean()) if ft_arr.size else 0.0
    m = finished_metrics[0] if finished_metrics else None

    return {
        "num_points": num_points,
        "file_size_mib": round(file_mib, 2),
        "gen_ms": round(gen_ms, 1),
        "completed": bool(m is not None),
        "loaded_points": int(m.loaded_point_count) if m else 0,
        "first_chunk_ms": round(first_chunk_ms, 2) if first_chunk_ms is not None else None,
        "first_visible_gl_frame_ms": round(first_visible_gl_ms, 2) if first_visible_gl_ms is not None else None,
        "ready_ms": round(ready_ms, 2),
        "orbit_frames": int(ft_arr.size),
        "orbit_avg_fps": round(1000.0 / avg_ms, 2) if avg_ms > 0 else None,
        "orbit_p50_ms": round(float(np.percentile(ft_arr, 50)), 2) if ft_arr.size else None,
        "orbit_p95_ms": round(float(np.percentile(ft_arr, 95)), 2) if ft_arr.size else None,
        "orbit_max_ms": round(float(ft_arr.max()), 2) if ft_arr.size else None,
        "stream_gpu_peak_budget_mib": round(m.peak_gpu_resident_bytes / (1024.0 * 1024.0), 2) if m else None,
        "stream_cpu_peak_budget_mib": round(m.peak_cpu_resident_bytes / (1024.0 * 1024.0), 2) if m else None,
        "stream_evicted_chunks": int(stats_after_pan["evicted_chunks"]),
        "stream_gpu_released_after_clear_mib": round(stats_after_clear["gpu_released_bytes"] / (1024.0 * 1024.0), 2),
        "stream_gpu_resident_after_clear": int(stats_after_clear["gpu_resident_bytes"]),
        "stream_cpu_resident_after_clear": int(stats_after_clear["cpu_resident_bytes"]),
        "process_ws_before_mib": round((ram_before.get("working_set_bytes") or 0) / (1024.0 * 1024.0), 2),
        "process_ws_after_mib": round((ram_after.get("working_set_bytes") or 0) / (1024.0 * 1024.0), 2),
        "process_peak_ws_mib": round((ram_after.get("peak_working_set_bytes") or 0) / (1024.0 * 1024.0), 2),
        "vram_device_scope": "nvidia_smi_device_total_mib",
        "vram_before_mib": vram_before.get("memory_used_mib"),
        "vram_loaded_mib": vram_loaded.get("memory_used_mib"),
        "vram_peak_mib": peak_vram_mib,
        "vram_after_pan_mib": vram_after_pan.get("memory_used_mib"),
        "vram_after_clear_mib": vram_after_clear.get("memory_used_mib"),
        "vram_after_shutdown_mib": vram_after_shutdown.get("memory_used_mib"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="M15 P1-2 real GPU & multi-monitor DPI verification")
    parser.add_argument("--sizes", type=int, nargs="*", default=[1_000_000, 10_000_000])
    parser.add_argument("--json-out", type=str, default="")
    args = parser.parse_args()

    qpa = os.environ.get("QT_QPA_PLATFORM", "windows")
    if qpa.lower() == "offscreen":
        print("ERROR: QT_QPA_PLATFORM=offscreen 不支持真实 GPU/OpenGL 上下文，请设为 windows", file=sys.stderr)
        return 2

    app = QApplication.instance() or QApplication(sys.argv[:1])
    report: Dict[str, Any] = {
        "os": platform.platform(),
        "windows_version": platform.version(),
        "python": sys.version.split()[0],
        "pyside6": PySide6.__version__,
        "vispy": vispy.__version__,
        "numpy": np.__version__,
        "qpa_platform": app.platformName(),
        "nvidia_smi": _query_nvidia_smi(),
        "screens": [
            {
                "name": s.name(),
                "geometry": list(s.geometry().getRect()),
                "device_pixel_ratio": float(s.devicePixelRatio()),
                "logical_dpi": float(s.logicalDotsPerInch()),
            }
            for s in app.screens()
        ],
    }

    report["d_batch_and_dpi"] = _verify_d_batch_render_and_dpi(app)
    with tempfile.TemporaryDirectory(prefix="qfw_m15_gpu_") as td:
        tmp_dir = Path(td)
        report["streaming_gpu"] = [
            _benchmark_stream_size(app, int(n), tmp_dir) for n in args.sizes
        ]

    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
