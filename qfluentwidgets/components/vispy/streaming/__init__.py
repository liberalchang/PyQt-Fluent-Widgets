# coding:utf-8
"""
M15 分块点云流式加载、有界渲染预算、LOD/视锥裁剪与基准测试子包。

不修改 scene_assets.py（M12）与 scene_view.py（M10）。
可独立按需导入纯数据模块或完整 Qt 视图控制器。
"""

from .models import (
    ChunkMetadata,
    LoadTicket,
    OwnershipMode,
    PointCloudChunk,
    RenderBudget,
    StreamJobState,
    StreamMetrics,
)
from .memory import (
    estimate_pointcloud_bytes,
    query_gpu_memory_info,
    query_process_memory,
)
from .bounded_queue import BoundedChunkQueue
from .lod_frustum import (
    EvictionCandidate,
    FrustumPlanes,
    LodPolicy,
    camera_basis_from_state,
    downsample_arrays,
    extract_frustum_planes,
    plan_cpu_evictions,
    plan_gpu_evictions,
)
from .pcd_stream import (
    PcdHeaderInfo,
    compute_effective_step,
    generate_synthetic_binary_pcd,
    inspect_pcd_header,
    iter_pcd_chunks,
    read_pcd_chunk_range,
)
from .benchmark import (
    benchmark_camera_trajectory,
    benchmark_full_vs_stream_pcd,
    run_benchmark_suite,
)
from .controller import (
    PointCloudStreamController,
    StreamingSceneView,
)

__all__ = [
    "OwnershipMode",
    "StreamJobState",
    "RenderBudget",
    "ChunkMetadata",
    "PointCloudChunk",
    "LoadTicket",
    "StreamMetrics",
    "query_process_memory",
    "query_gpu_memory_info",
    "estimate_pointcloud_bytes",
    "BoundedChunkQueue",
    "FrustumPlanes",
    "LodPolicy",
    "EvictionCandidate",
    "camera_basis_from_state",
    "extract_frustum_planes",
    "downsample_arrays",
    "plan_gpu_evictions",
    "plan_cpu_evictions",
    "PcdHeaderInfo",
    "inspect_pcd_header",
    "compute_effective_step",
    "iter_pcd_chunks",
    "read_pcd_chunk_range",
    "generate_synthetic_binary_pcd",
    "benchmark_full_vs_stream_pcd",
    "benchmark_camera_trajectory",
    "run_benchmark_suite",
    "PointCloudStreamController",
    "StreamingSceneView",
]
