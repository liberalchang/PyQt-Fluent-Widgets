# coding:utf-8
"""
M15 分块点云流式加载与渲染预算核心数据模型。

本模块不依赖 Qt 或 Vispy，可在纯数据 / 离屏测试环境中独立导入。
"""

from dataclasses import dataclass, field
from enum import Enum
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


class OwnershipMode(Enum):
    """分块数组所有权语义。"""

    EXCLUSIVE_READONLY = "exclusive_readonly"
    SHARED_READONLY = "shared_readonly"
    ISOLATED_COPY = "isolated_copy"


class StreamJobState(Enum):
    """流式加载作业生命周期状态。"""

    PENDING = "pending"
    RUNNING = "running"
    CANCELLING = "cancelling"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    FAILED = "failed"
    DRAINED = "drained"


@dataclass
class RenderBudget:
    """CPU 队列、CPU 常驻、GPU 常驻与每帧上传预算。"""

    max_queue_chunks: int = 8
    max_queue_bytes: int = 64 * 1024 * 1024
    max_cpu_resident_bytes: int = 256 * 1024 * 1024
    max_gpu_resident_bytes: int = 256 * 1024 * 1024
    max_upload_chunks_per_tick: int = 2
    max_upload_points_per_tick: int = 250_000
    chunk_points: int = 100_000
    first_frame_points: int = 50_000
    lod_enabled: bool = True
    frustum_culling_enabled: bool = True
    max_lod_level: int = 3

    def validate(self) -> None:
        if self.max_queue_chunks < 1:
            raise ValueError("max_queue_chunks 必须 >= 1")
        if self.max_queue_bytes < 1024:
            raise ValueError("max_queue_bytes 必须 >= 1024")
        if self.max_cpu_resident_bytes < 1024:
            raise ValueError("max_cpu_resident_bytes 必须 >= 1024")
        if self.max_gpu_resident_bytes < 1024:
            raise ValueError("max_gpu_resident_bytes 必须 >= 1024")
        if self.max_upload_chunks_per_tick < 1:
            raise ValueError("max_upload_chunks_per_tick 必须 >= 1")
        if self.max_upload_points_per_tick < 1:
            raise ValueError("max_upload_points_per_tick 必须 >= 1")
        if self.chunk_points < 1:
            raise ValueError("chunk_points 必须 >= 1")
        if self.first_frame_points < 0:
            raise ValueError("first_frame_points 必须 >= 0")
        if self.max_lod_level < 0:
            raise ValueError("max_lod_level 必须 >= 0")

    def copy(self) -> "RenderBudget":
        return RenderBudget(
            max_queue_chunks=int(self.max_queue_chunks),
            max_queue_bytes=int(self.max_queue_bytes),
            max_cpu_resident_bytes=int(self.max_cpu_resident_bytes),
            max_gpu_resident_bytes=int(self.max_gpu_resident_bytes),
            max_upload_chunks_per_tick=int(self.max_upload_chunks_per_tick),
            max_upload_points_per_tick=int(self.max_upload_points_per_tick),
            chunk_points=int(self.chunk_points),
            first_frame_points=int(self.first_frame_points),
            lod_enabled=bool(self.lod_enabled),
            frustum_culling_enabled=bool(self.frustum_culling_enabled),
            max_lod_level=int(self.max_lod_level),
        )


@dataclass
class ChunkMetadata:
    """单个点云分块的完整描述元信息。"""

    job_id: str
    generation: int
    layer_id: str
    chunk_index: int
    raw_start: int
    raw_end: int
    raw_count: int
    sampled_count: int
    sample_step: int
    bounds: Optional[np.ndarray]
    attributes: Tuple[str, ...]
    nbytes: int
    ownership: OwnershipMode = OwnershipMode.EXCLUSIVE_READONLY
    lod_level: int = 0
    is_first_frame: bool = False
    filtered_non_finite: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "generation": self.generation,
            "layer_id": self.layer_id,
            "chunk_index": self.chunk_index,
            "raw_start": self.raw_start,
            "raw_end": self.raw_end,
            "raw_count": self.raw_count,
            "sampled_count": self.sampled_count,
            "sample_step": self.sample_step,
            "bounds": self.bounds.tolist() if self.bounds is not None else None,
            "attributes": list(self.attributes),
            "nbytes": self.nbytes,
            "ownership": self.ownership.value,
            "lod_level": self.lod_level,
            "is_first_frame": self.is_first_frame,
            "filtered_non_finite": self.filtered_non_finite,
        }


def _arrays_nbytes(
    xyz: Optional[np.ndarray],
    rgb: Optional[np.ndarray],
    intensity: Optional[np.ndarray],
    raw_indices: Optional[np.ndarray] = None,
) -> int:
    total = 0
    for arr in (xyz, rgb, intensity, raw_indices):
        if arr is not None:
            total += int(arr.nbytes)
    return total


@dataclass
class PointCloudChunk:
    """单块点云数据对象，支持只读冻结、局部复制隔离与显式释放。"""

    meta: ChunkMetadata
    xyz: Optional[np.ndarray]
    rgb: Optional[np.ndarray] = None
    intensity: Optional[np.ndarray] = None
    raw_indices: Optional[np.ndarray] = None
    released: bool = False

    def __post_init__(self):
        if self.xyz is not None:
            arr = np.asarray(self.xyz, dtype=np.float32)
            if arr.ndim != 2 or arr.shape[1] != 3:
                raise ValueError(f"PointCloudChunk.xyz 形状必须为 (N, 3)，当前为 {arr.shape}")
            self.xyz = arr
        if self.rgb is not None:
            self.rgb = np.asarray(self.rgb, dtype=np.float32)
        if self.intensity is not None:
            self.intensity = np.asarray(self.intensity, dtype=np.float32)
        if self.raw_indices is not None:
            self.raw_indices = np.asarray(self.raw_indices, dtype=np.int64)
        self.meta.nbytes = self.actual_nbytes

    @property
    def actual_nbytes(self) -> int:
        if self.released:
            return 0
        return _arrays_nbytes(self.xyz, self.rgb, self.intensity, self.raw_indices)

    @property
    def point_count(self) -> int:
        if self.released or self.xyz is None:
            return 0
        return int(len(self.xyz))

    def freeze(self, ownership: OwnershipMode = OwnershipMode.EXCLUSIVE_READONLY) -> "PointCloudChunk":
        """将内部数组设为只读，避免下游误改共享数据。"""
        for arr in (self.xyz, self.rgb, self.intensity, self.raw_indices):
            if arr is not None and arr.flags.writeable:
                arr.setflags(write=False)
        self.meta.ownership = ownership
        return self

    def copy_isolated(self) -> "PointCloudChunk":
        """创建可写的独立副本（用于局部编辑或对外隔离）。"""
        if self.released or self.xyz is None:
            raise RuntimeError("无法复制已释放的 PointCloudChunk")
        new_meta = ChunkMetadata(
            job_id=self.meta.job_id,
            generation=self.meta.generation,
            layer_id=self.meta.layer_id,
            chunk_index=self.meta.chunk_index,
            raw_start=self.meta.raw_start,
            raw_end=self.meta.raw_end,
            raw_count=self.meta.raw_count,
            sampled_count=self.meta.sampled_count,
            sample_step=self.meta.sample_step,
            bounds=self.meta.bounds.copy() if self.meta.bounds is not None else None,
            attributes=self.meta.attributes,
            nbytes=self.meta.nbytes,
            ownership=OwnershipMode.ISOLATED_COPY,
            lod_level=self.meta.lod_level,
            is_first_frame=self.meta.is_first_frame,
            filtered_non_finite=self.meta.filtered_non_finite,
        )
        return PointCloudChunk(
            meta=new_meta,
            xyz=self.xyz.copy(),
            rgb=self.rgb.copy() if self.rgb is not None else None,
            intensity=self.intensity.copy() if self.intensity is not None else None,
            raw_indices=self.raw_indices.copy() if self.raw_indices is not None else None,
        )

    def release(self) -> int:
        """显式释放数组引用并返回释放的字节数。"""
        if self.released:
            return 0
        freed = self.actual_nbytes
        self.xyz = None
        self.rgb = None
        self.intensity = None
        self.raw_indices = None
        self.released = True
        return freed


class LoadTicket:
    """
    线程安全的加载任务凭据。

    不持有 Qt 控件强引用，即使宿主窗口已销毁仍可安全查询与等待文件句柄释放。
    """

    def __init__(self, job_id: str, source: str, generation: int, layer_id: str = ""):
        self.job_id = str(job_id)
        self.source = str(source)
        self.generation = int(generation)
        self.layer_id = str(layer_id)
        self._lock = threading.Lock()
        self._state = StreamJobState.PENDING
        self._cancelled = False
        self._file_released = False
        self._file_released_at: Optional[float] = None
        self._error: Optional[BaseException] = None
        self._worker_done = threading.Event()
        self._file_event = threading.Event()
        self._cancel_event = threading.Event()
        self._created_at = time.perf_counter()

    @property
    def cancel_event(self) -> threading.Event:
        return self._cancel_event

    @property
    def state(self) -> StreamJobState:
        with self._lock:
            return self._state

    @property
    def cancelled(self) -> bool:
        with self._lock:
            return self._cancelled

    @property
    def file_released(self) -> bool:
        with self._lock:
            return self._file_released

    @property
    def file_released_at(self) -> Optional[float]:
        with self._lock:
            return self._file_released_at

    @property
    def error(self) -> Optional[BaseException]:
        with self._lock:
            return self._error

    @property
    def is_done(self) -> bool:
        return self._worker_done.is_set()

    def request_cancel(self) -> bool:
        """请求取消（幂等），返回是否为首次取消。"""
        with self._lock:
            if self._cancelled:
                return False
            self._cancelled = True
            if self._state in (StreamJobState.PENDING, StreamJobState.RUNNING):
                self._state = StreamJobState.CANCELLING
            self._cancel_event.set()
            return True

    def set_state(self, state: StreamJobState, error: Optional[BaseException] = None) -> None:
        with self._lock:
            self._state = state
            if error is not None:
                self._error = error

    def mark_file_released(self) -> None:
        with self._lock:
            if not self._file_released:
                self._file_released = True
                self._file_released_at = time.perf_counter()
                self._file_event.set()

    def mark_worker_done(self, state: Optional[StreamJobState] = None, error: Optional[BaseException] = None) -> None:
        with self._lock:
            if error is not None:
                self._error = error
            if state is not None:
                self._state = state
            elif self._cancelled:
                self._state = StreamJobState.CANCELLED
            elif self._error is not None:
                self._state = StreamJobState.FAILED
            elif self._state not in (StreamJobState.COMPLETED, StreamJobState.DRAINED):
                self._state = StreamJobState.COMPLETED
            if not self._file_released:
                self._file_released = True
                self._file_released_at = time.perf_counter()
                self._file_event.set()
            self._worker_done.set()

    def wait(self, timeout: Optional[float] = None) -> bool:
        """等待后台工作线程退出并确认文件句柄已释放。"""
        return self._worker_done.wait(timeout=timeout)

    def wait_file_released(self, timeout: Optional[float] = None) -> bool:
        """仅等待文件句柄关闭释放。"""
        return self._file_event.wait(timeout=timeout)

    def summary(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "job_id": self.job_id,
                "source": self.source,
                "generation": self.generation,
                "layer_id": self.layer_id,
                "state": self._state.value,
                "cancelled": self._cancelled,
                "file_released": self._file_released,
                "error": str(self._error) if self._error is not None else None,
            }


@dataclass
class StreamMetrics:
    """单次流式或完整加载作业的性能与预算度量快照。"""

    job_id: str
    source: str
    mode: str  # "stream" | "full" | "fallback"
    generation: int = 0
    raw_point_count: int = 0
    loaded_point_count: int = 0
    filtered_non_finite: int = 0
    sample_step: int = 1
    total_chunks: int = 0
    uploaded_chunks: int = 0
    evicted_chunks: int = 0
    culled_chunks: int = 0
    dropped_stale_chunks: int = 0
    gpu_restored_chunks: int = 0
    cpu_restored_chunks: int = 0
    first_chunk_ms: Optional[float] = None
    first_frame_ms: Optional[float] = None  # 兼容字段：等同于首个分块到达/上传时间（非离屏已呈现帧）
    first_frame_scope: str = "unmeasured"
    read_done_ms: Optional[float] = None
    ready_ms: Optional[float] = None
    peak_queue_chunks: int = 0
    peak_queue_bytes: int = 0
    cpu_resident_bytes: int = 0
    lod_cache_bytes: int = 0
    peak_cpu_resident_bytes: int = 0
    gpu_resident_bytes: int = 0
    peak_gpu_resident_bytes: int = 0
    gpu_released_bytes: int = 0
    working_set_start_bytes: Optional[int] = None
    working_set_end_bytes: Optional[int] = None
    peak_working_set_bytes: Optional[int] = None
    gpu_memory_info: Dict[str, Any] = field(default_factory=lambda: {"status": "unmeasured"})
    degraded_reason: Optional[str] = None
    warnings: List[str] = field(default_factory=list)
    frame_times_ms: List[float] = field(default_factory=list)

    def frame_time_summary(self) -> Dict[str, Optional[float]]:
        if not self.frame_times_ms:
            return {"count": 0, "p50_ms": None, "p95_ms": None, "max_ms": None}
        arr = np.asarray(self.frame_times_ms, dtype=np.float64)
        return {
            "count": int(arr.size),
            "p50_ms": float(np.percentile(arr, 50)),
            "p95_ms": float(np.percentile(arr, 95)),
            "max_ms": float(arr.max()),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "source": self.source,
            "mode": self.mode,
            "generation": self.generation,
            "raw_point_count": self.raw_point_count,
            "loaded_point_count": self.loaded_point_count,
            "filtered_non_finite": self.filtered_non_finite,
            "sample_step": self.sample_step,
            "total_chunks": self.total_chunks,
            "uploaded_chunks": self.uploaded_chunks,
            "evicted_chunks": self.evicted_chunks,
            "culled_chunks": self.culled_chunks,
            "dropped_stale_chunks": self.dropped_stale_chunks,
            "gpu_restored_chunks": self.gpu_restored_chunks,
            "cpu_restored_chunks": self.cpu_restored_chunks,
            "first_chunk_ms": self.first_chunk_ms,
            "first_frame_ms": self.first_frame_ms,
            "first_frame_scope": self.first_frame_scope,
            "read_done_ms": self.read_done_ms,
            "ready_ms": self.ready_ms,
            "peak_queue_chunks": self.peak_queue_chunks,
            "peak_queue_bytes": self.peak_queue_bytes,
            "cpu_resident_bytes": self.cpu_resident_bytes,
            "lod_cache_bytes": self.lod_cache_bytes,
            "peak_cpu_resident_bytes": self.peak_cpu_resident_bytes,
            "gpu_resident_bytes": self.gpu_resident_bytes,
            "peak_gpu_resident_bytes": self.peak_gpu_resident_bytes,
            "gpu_released_bytes": self.gpu_released_bytes,
            "working_set_start_bytes": self.working_set_start_bytes,
            "working_set_end_bytes": self.working_set_end_bytes,
            "peak_working_set_bytes": self.peak_working_set_bytes,
            "gpu_memory_info": dict(self.gpu_memory_info),
            "degraded_reason": self.degraded_reason,
            "warnings": list(self.warnings),
            "frame_time_summary": self.frame_time_summary(),
        }
