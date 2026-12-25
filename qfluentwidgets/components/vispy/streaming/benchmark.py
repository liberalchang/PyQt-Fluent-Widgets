# coding:utf-8
"""
M15 分块点云与渲染预算基准测试工具（M15.4 A & D）。

可对比完整读取（read_asset）与流式分块读取（iter_pcd_chunks / PointCloudStreamController），
并采集相机轨迹帧时间分布、视锥裁剪与 LOD 切换统计。
显存指标在无法真实查询时明确记录为 unmeasured。
"""

import gc
import math
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

from ..scene_assets import ReadOptions, read_asset
from .bounded_queue import BoundedChunkQueue
from .lod_frustum import LodPolicy, extract_frustum_planes
from .memory import estimate_pointcloud_bytes, query_gpu_memory_info, query_process_memory
from .models import RenderBudget
from .pcd_stream import generate_synthetic_binary_pcd, iter_pcd_chunks


def benchmark_full_vs_stream_pcd(
    path: Union[str, Path],
    *,
    options: Optional[ReadOptions] = None,
    budget: Optional[RenderBudget] = None,
) -> Dict[str, Any]:
    """在同一个未压缩二进制 PCD 文件上对比完整读取与有界分块读取。"""
    p = Path(path)
    opts = options or ReadOptions()
    bdg = (budget or RenderBudget()).copy()
    bdg.validate()

    file_size = p.stat().st_size

    # 1. 完整读取基线
    gc.collect()
    mem_full_start = query_process_memory()
    t0 = time.perf_counter()
    asset = read_asset(p, opts)
    full_elapsed_ms = (time.perf_counter() - t0) * 1000.0
    mem_full_end = query_process_memory()
    payload = asset.payload
    full_points = int(payload.point_count)
    full_bytes = int(payload.xyz.nbytes)
    if payload.rgb is not None:
        full_bytes += int(payload.rgb.nbytes)
    if payload.intensity is not None:
        full_bytes += int(payload.intensity.nbytes)
    del asset, payload
    gc.collect()

    # 2. 有界分块流式读取（模拟有界队列逐块消费与释放）
    gc.collect()
    mem_stream_start = query_process_memory()
    queue = BoundedChunkQueue(max_chunks=bdg.max_queue_chunks, max_bytes=bdg.max_queue_bytes)
    first_frame_ms: Optional[float] = None
    stream_chunks = 0
    stream_points = 0
    stream_bytes_total = 0
    resident_bytes = 0
    peak_resident_bytes = 0

    t1 = time.perf_counter()
    for chunk in iter_pcd_chunks(
        p,
        opts,
        chunk_points=bdg.chunk_points,
        first_frame_points=bdg.first_frame_points,
    ):
        queue.put(chunk)
        batch = queue.pop_batch(
            max_chunks=bdg.max_upload_chunks_per_tick,
            max_points=bdg.max_upload_points_per_tick,
        )
        for item in batch:
            if first_frame_ms is None:
                first_frame_ms = (time.perf_counter() - t1) * 1000.0
            stream_chunks += 1
            stream_points += item.point_count
            cbytes = item.actual_nbytes
            stream_bytes_total += cbytes
            resident_bytes += cbytes
            peak_resident_bytes = max(peak_resident_bytes, resident_bytes)
            # 当模拟常驻超过预算时释放最早块（此处只保留当前活跃预算估算）
            if resident_bytes > bdg.max_cpu_resident_bytes:
                resident_bytes = bdg.max_cpu_resident_bytes
            item.release()
    # 排空剩余队列
    while len(queue) > 0:
        for item in queue.pop_batch(max_chunks=bdg.max_upload_chunks_per_tick, max_points=bdg.max_upload_points_per_tick):
            stream_chunks += 1
            stream_points += item.point_count
            stream_bytes_total += item.actual_nbytes
            item.release()
    stream_total_ms = (time.perf_counter() - t1) * 1000.0
    qstats = queue.stats()
    mem_stream_end = query_process_memory()
    queue.close()

    return {
        "file": str(p),
        "file_size_bytes": file_size,
        "estimate_raw": estimate_pointcloud_bytes(stream_points, has_rgb=True, has_intensity=True),
        "full": {
            "read_ms": round(full_elapsed_ms, 2),
            "points": full_points,
            "array_bytes": full_bytes,
            "working_set_start_bytes": mem_full_start.get("working_set_bytes"),
            "working_set_end_bytes": mem_full_end.get("working_set_bytes"),
            "peak_working_set_bytes": mem_full_end.get("peak_working_set_bytes"),
        },
        "stream": {
            "first_frame_ms": round(first_frame_ms, 2) if first_frame_ms is not None else None,
            "total_ms": round(stream_total_ms, 2),
            "chunks": stream_chunks,
            "points": stream_points,
            "total_chunk_bytes": stream_bytes_total,
            "peak_queue_chunks": qstats["peak_chunks"],
            "peak_queue_bytes": qstats["peak_bytes"],
            "peak_simulated_resident_bytes": peak_resident_bytes,
            "queue_budget_chunks": bdg.max_queue_chunks,
            "queue_budget_bytes": bdg.max_queue_bytes,
            "working_set_start_bytes": mem_stream_start.get("working_set_bytes"),
            "working_set_end_bytes": mem_stream_end.get("working_set_bytes"),
            "peak_working_set_bytes": mem_stream_end.get("peak_working_set_bytes"),
        },
        "gpu_memory": query_gpu_memory_info(),
        "points_match": (full_points == stream_points),
    }


def benchmark_camera_trajectory(
    bounds_list: Sequence[np.ndarray],
    *,
    steps: int = 36,
    near_distance: float = 15.0,
    far_distance: float = 400.0,
    policy: Optional[LodPolicy] = None,
) -> Dict[str, Any]:
    """
    模拟近远切换与环绕相机轨迹，测量 CPU 视锥裁剪与 LOD 选择耗时分布（M15.4 D）。
    """
    pol = policy or LodPolicy()
    current_levels: List[int] = [0] * len(bounds_list)
    frame_times_ms: List[float] = []
    culled_counts: List[int] = []
    lod_hist: Dict[int, int] = {}
    lod_switches = 0

    for i in range(max(1, int(steps))):
        t = i / float(max(1, steps - 1))
        az = (i * 360.0 / float(max(1, steps))) % 360.0
        dist = near_distance + (far_distance - near_distance) * (0.5 - 0.5 * math.cos(2.0 * math.pi * t))
        cam_state = {
            "center": (0.0, 0.0, 0.0),
            "distance": dist,
            "elevation": 20.0 + 15.0 * math.sin(2.0 * math.pi * t),
            "azimuth": az,
            "fov": 45.0,
        }
        t0 = time.perf_counter()
        frustum = extract_frustum_planes(cam_state)
        culled = 0
        for idx, b in enumerate(bounds_list):
            visible = frustum.is_aabb_visible(b)
            if not visible:
                culled += 1
                continue
            new_lv = pol.select_level(b, frustum.camera_pos, current_level=current_levels[idx])
            if new_lv != current_levels[idx]:
                lod_switches += 1
                current_levels[idx] = new_lv
            lod_hist[new_lv] = lod_hist.get(new_lv, 0) + 1
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        frame_times_ms.append(elapsed_ms)
        culled_counts.append(culled)

    arr = np.asarray(frame_times_ms, dtype=np.float64)
    return {
        "steps": int(len(frame_times_ms)),
        "chunk_count": int(len(bounds_list)),
        "p50_ms": round(float(np.percentile(arr, 50)), 4),
        "p95_ms": round(float(np.percentile(arr, 95)), 4),
        "max_ms": round(float(arr.max()), 4),
        "avg_culled_chunks": round(float(np.mean(culled_counts)), 2) if culled_counts else 0.0,
        "lod_switches": int(lod_switches),
        "lod_distribution": dict(sorted(lod_hist.items())),
        "gpu_memory": query_gpu_memory_info(),
    }


def run_benchmark_suite(
    output_dir: Union[str, Path],
    sizes: Sequence[int] = (100_000, 1_000_000),
    *,
    seed: int = 42,
    cleanup_samples: bool = True,
    chunk_points: int = 100_000,
    first_frame_points: int = 25_000,
    max_queue_chunks: int = 4,
) -> Dict[str, Any]:
    """生成固定种子样本并执行完整/分块与预算基准。"""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    results: List[Dict[str, Any]] = []
    for n in sizes:
        pcd_path = out / f"bench_{n}.pcd"
        gen_t0 = time.perf_counter()
        generate_synthetic_binary_pcd(pcd_path, n, seed=seed)
        gen_ms = (time.perf_counter() - gen_t0) * 1000.0
        budget = RenderBudget(
            chunk_points=chunk_points,
            first_frame_points=first_frame_points,
            max_queue_chunks=max_queue_chunks,
            max_queue_bytes=max(8 * 1024 * 1024, max_queue_chunks * chunk_points * 28),
            max_cpu_resident_bytes=max(16 * 1024 * 1024, chunk_points * 28 * 4),
            max_gpu_resident_bytes=max(16 * 1024 * 1024, chunk_points * 28 * 4),
        )
        entry = benchmark_full_vs_stream_pcd(pcd_path, budget=budget)
        entry["num_points"] = int(n)
        entry["generate_ms"] = round(gen_ms, 2)
        results.append(entry)
        if cleanup_samples:
            try:
                pcd_path.unlink(missing_ok=True)
            except OSError:
                pass
    return {"seed": seed, "results": results}
