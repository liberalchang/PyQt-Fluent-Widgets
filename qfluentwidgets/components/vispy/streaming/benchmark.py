# coding:utf-8
"""
M15 分块点云与渲染预算基准测试工具（M15.4 A & D）。

说明：
- 默认在独立子进程中分别执行完整读取（read_asset）与流式读取（iter_pcd_chunks），
  避免 Windows `PeakWorkingSetSize` 进程高水位相互污染。
- 纯数据基准中不存在画布/GPU 呈现，因此首块延迟准确命名为 `first_chunk_ms`
  （并标注 `first_chunk_semantics="data_arrived_not_rendered_frame"`）。
- 显存指标在无法真实查询时明确记录为 `unmeasured`。
"""

import gc
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Union

import numpy as np

from ..scene_assets import ReadOptions, read_asset
from .bounded_queue import BoundedChunkQueue
from .lod_frustum import LodPolicy, extract_frustum_planes
from .memory import estimate_pointcloud_bytes, query_gpu_memory_info, query_process_memory
from .models import RenderBudget
from .pcd_stream import generate_synthetic_binary_pcd, iter_pcd_chunks


def _run_full_measure(path: Path, options: ReadOptions) -> Dict[str, Any]:
    gc.collect()
    mem_start = query_process_memory()
    t0 = time.perf_counter()
    asset = read_asset(path, options)
    read_ms = (time.perf_counter() - t0) * 1000.0
    mem_end = query_process_memory()
    payload = asset.payload
    points = int(payload.point_count)
    arr_bytes = int(payload.xyz.nbytes)
    if payload.rgb is not None:
        arr_bytes += int(payload.rgb.nbytes)
    if payload.intensity is not None:
        arr_bytes += int(payload.intensity.nbytes)
    del asset, payload
    gc.collect()
    return {
        "read_ms": round(read_ms, 2),
        "points": points,
        "array_bytes": arr_bytes,
        "working_set_start_bytes": mem_start.get("working_set_bytes"),
        "working_set_end_bytes": mem_end.get("working_set_bytes"),
        "peak_working_set_bytes": mem_end.get("peak_working_set_bytes"),
        "memory_method": mem_end.get("method"),
    }


def _run_stream_measure(path: Path, options: ReadOptions, budget: RenderBudget) -> Dict[str, Any]:
    gc.collect()
    mem_start = query_process_memory()
    queue = BoundedChunkQueue(max_chunks=budget.max_queue_chunks, max_bytes=budget.max_queue_bytes)
    first_chunk_ms: Optional[float] = None
    stream_chunks = 0
    stream_points = 0
    stream_bytes_total = 0
    resident_bytes = 0
    peak_resident_bytes = 0

    t0 = time.perf_counter()
    for chunk in iter_pcd_chunks(
        path,
        options,
        chunk_points=budget.chunk_points,
        first_frame_points=budget.first_frame_points,
    ):
        queue.put(chunk)
        batch = queue.pop_batch(
            max_chunks=budget.max_upload_chunks_per_tick,
            max_points=budget.max_upload_points_per_tick,
        )
        for item in batch:
            if first_chunk_ms is None:
                first_chunk_ms = (time.perf_counter() - t0) * 1000.0
            stream_chunks += 1
            stream_points += item.point_count
            cbytes = item.actual_nbytes
            stream_bytes_total += cbytes
            resident_bytes += cbytes
            peak_resident_bytes = max(peak_resident_bytes, resident_bytes)
            if resident_bytes > budget.max_cpu_resident_bytes:
                resident_bytes = budget.max_cpu_resident_bytes
            item.release()
    while len(queue) > 0:
        for item in queue.pop_batch(
            max_chunks=budget.max_upload_chunks_per_tick,
            max_points=budget.max_upload_points_per_tick,
        ):
            if first_chunk_ms is None:
                first_chunk_ms = (time.perf_counter() - t0) * 1000.0
            stream_chunks += 1
            stream_points += item.point_count
            stream_bytes_total += item.actual_nbytes
            item.release()
    stream_total_ms = (time.perf_counter() - t0) * 1000.0
    qstats = queue.stats()
    mem_end = query_process_memory()
    queue.close()
    return {
        "first_chunk_ms": round(first_chunk_ms, 2) if first_chunk_ms is not None else None,
        "first_chunk_semantics": "data_arrived_not_rendered_frame",
        "total_ms": round(stream_total_ms, 2),
        "chunks": stream_chunks,
        "points": stream_points,
        "total_chunk_bytes": stream_bytes_total,
        "peak_queue_chunks": qstats["peak_chunks"],
        "peak_queue_bytes": qstats["peak_bytes"],
        "oversize_chunks": qstats["oversize_chunks"],
        "peak_simulated_resident_bytes": peak_resident_bytes,
        "queue_budget_chunks": budget.max_queue_chunks,
        "queue_budget_bytes": budget.max_queue_bytes,
        "working_set_start_bytes": mem_start.get("working_set_bytes"),
        "working_set_end_bytes": mem_end.get("working_set_bytes"),
        "peak_working_set_bytes": mem_end.get("peak_working_set_bytes"),
        "memory_method": mem_end.get("method"),
    }


def _repo_root_for_subprocess() -> str:
    # .../qfluentwidgets/components/vispy/streaming/benchmark.py -> repo root
    return str(Path(__file__).resolve().parents[4])


def _run_in_subprocess(
    mode: str,
    path: Path,
    options: ReadOptions,
    budget: RenderBudget,
    *,
    timeout: float = 120.0,
) -> Dict[str, Any]:
    payload = {
        "mode": mode,
        "path": str(path),
        "options": {
            "sample_step": options.sample_step,
            "max_points": options.max_points,
            "scale": options.scale,
        },
        "budget": {
            "max_queue_chunks": budget.max_queue_chunks,
            "max_queue_bytes": budget.max_queue_bytes,
            "max_cpu_resident_bytes": budget.max_cpu_resident_bytes,
            "max_gpu_resident_bytes": budget.max_gpu_resident_bytes,
            "max_upload_chunks_per_tick": budget.max_upload_chunks_per_tick,
            "max_upload_points_per_tick": budget.max_upload_points_per_tick,
            "chunk_points": budget.chunk_points,
            "first_frame_points": budget.first_frame_points,
        },
    }
    snippet = (
        "import json, sys; from pathlib import Path; "
        "from qfluentwidgets.components.vispy.scene_assets import ReadOptions; "
        "from qfluentwidgets.components.vispy.streaming.models import RenderBudget; "
        "from qfluentwidgets.components.vispy.streaming.benchmark import _run_full_measure, _run_stream_measure; "
        "cfg = json.loads(sys.argv[1]); "
        "opts = ReadOptions(**cfg['options']); "
        "bdg = RenderBudget(**cfg['budget']); "
        "res = _run_full_measure(Path(cfg['path']), opts) if cfg['mode']=='full' else _run_stream_measure(Path(cfg['path']), opts, bdg); "
        "print(json.dumps(res, ensure_ascii=False))"
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = _repo_root_for_subprocess()
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    proc = subprocess.run(
        [sys.executable, "-B", "-c", snippet, json.dumps(payload)],
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    if not lines:
        raise RuntimeError(f"子进程基准 {mode} 未返回 JSON 输出: stderr={proc.stderr}")
    return json.loads(lines[-1])


def benchmark_full_vs_stream_pcd(
    path: Union[str, Path],
    *,
    options: Optional[ReadOptions] = None,
    budget: Optional[RenderBudget] = None,
    isolate_processes: bool = True,
) -> Dict[str, Any]:
    """
    在同一个未压缩二进制 PCD 文件上对比完整读取与有界分块读取。

    Args:
        isolate_processes: True（默认）时在两个独立新进程内分别测量完整与流式，
            保证 `peak_working_set_bytes` 不相互污染；False 仅供快速调试并会显式标注污染风险。
    """
    p = Path(path)
    opts = options or ReadOptions()
    bdg = (budget or RenderBudget()).copy()
    bdg.validate()
    file_size = p.stat().st_size

    if isolate_processes:
        full_res = _run_in_subprocess("full", p, opts, bdg)
        stream_res = _run_in_subprocess("stream", p, opts, bdg)
        peak_scope = "isolated_process"
    else:
        full_res = _run_full_measure(p, opts)
        stream_res = _run_stream_measure(p, opts, bdg)
        peak_scope = "shared_process_contaminated"

    stream_points = int(stream_res["points"])
    full_points = int(full_res["points"])
    return {
        "file": str(p),
        "file_size_bytes": file_size,
        "process_peak_scope": peak_scope,
        "first_chunk_semantics": "data_arrived_not_rendered_frame",
        "estimate_raw": estimate_pointcloud_bytes(stream_points, has_rgb=True, has_intensity=True),
        "full": full_res,
        "stream": stream_res,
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
    isolate_processes: bool = True,
) -> Dict[str, Any]:
    """生成固定种子样本并执行完整/分块与预算基准（默认独立子进程隔离峰值内存）。"""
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
        entry = benchmark_full_vs_stream_pcd(
            pcd_path,
            budget=budget,
            isolate_processes=isolate_processes,
        )
        entry["num_points"] = int(n)
        entry["generate_ms"] = round(gen_ms, 2)
        results.append(entry)
        if cleanup_samples:
            try:
                pcd_path.unlink(missing_ok=True)
            except OSError:
                pass
    return {
        "seed": seed,
        "process_peak_scope": "isolated_process" if isolate_processes else "shared_process_contaminated",
        "results": results,
    }
