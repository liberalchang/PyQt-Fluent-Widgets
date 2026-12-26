# coding:utf-8
"""
M15 分块点云流式加载控制器（PointCloudStreamController）与视图子类（StreamingSceneView）。

设计约束：
- 不修改 scene_view.py（M10）与 scene_assets.py（M12），通过现有公开接口接入
- 所有 Qt 控件与 Vispy GPU 操作仅在 GUI 线程执行
- 后台线程仅执行文件读取、解析、包围盒计算与有界队列生产
- 支持代际隔离、协作取消、满额阻塞唤醒、文件句柄释放凭据、LOD、视锥裁剪及 CPU/GPU 预算回收
- 任务完成、图层可见性与 GPU 释放分别独立记账
"""

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
import math
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PySide6.QtCore import QObject, Qt, QTimer, Signal

from ..scene_assets import (
    AssetFormat,
    AxisUp,
    ColorMode,
    LayerTransform,
    PointCloudData,
    ReadOptions,
    SceneError,
    _combine_bounds,
    read_asset,
    transform_aabb,
)
from ..scene_view import (
    CameraState,
    LayerStatus,
    LoadJobState,
    SceneLayerInfo,
    VispySceneView,
    _normalize_rgba,
    _scalar_to_colormap,
    is_scene_alive,
)
from ..vispy_visuals import MarkersEntry
from .bounded_queue import BoundedChunkQueue
from .lod_frustum import (
    LodPolicy,
    downsample_arrays,
    extract_frustum_planes,
    plan_cpu_evictions,
    plan_gpu_evictions,
)
from .memory import query_gpu_memory_info, query_process_memory
from .models import (
    LoadTicket,
    PointCloudChunk,
    RenderBudget,
    StreamJobState,
    StreamMetrics,
)
from .pcd_stream import PcdHeaderInfo, inspect_pcd_header, iter_pcd_chunks, read_pcd_chunk_range


@dataclass
class _ResidentChunkRecord:
    """单块驻留状态（独立追踪 CPU 缓冲与 GPU Visual 字节数）。"""

    key: str  # f"{layer_id}:c{chunk_index}"
    layer_id: str
    job_id: str
    generation: int
    chunk_index: int
    chunk: Optional[PointCloudChunk]
    local_bounds: Optional[np.ndarray]
    world_bounds: Optional[np.ndarray]
    visual_id: str = ""
    cpu_bytes: int = 0
    lod_cache_bytes: int = 0
    gpu_bytes: int = 0
    lod_level: int = 0
    in_frustum: bool = True
    layer_visible: bool = True
    last_used_seq: int = 0
    distance_to_camera: float = 0.0
    pinned: bool = False
    has_rgb: bool = False
    has_intensity: bool = False
    point_count: int = 0
    raw_start: int = 0
    raw_end: int = 0
    _lod_cache: Dict[int, Tuple[np.ndarray, Optional[np.ndarray], Optional[np.ndarray]]] = field(
        default_factory=dict
    )

    @property
    def total_cpu_bytes(self) -> int:
        return int(self.cpu_bytes) + int(self.lod_cache_bytes)


@dataclass
class _StreamLayerRecord:
    """流式点云图层记录。"""

    layer_id: str
    job_id: str
    generation: int
    name: str
    source: str
    visible: bool = True
    status: LayerStatus = LayerStatus.LOADING
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = None
    transform: LayerTransform = field(default_factory=LayerTransform)
    color_mode: ColorMode = ColorMode.ORIGINAL
    solid_color: Tuple[float, float, float, float] = (0.2, 0.6, 0.95, 1.0)
    point_size: float = 2.0
    local_bounds: Optional[np.ndarray] = None
    world_bounds: Optional[np.ndarray] = None
    chunk_keys: List[str] = field(default_factory=list)
    raw_point_count: int = 0
    expected_sampled_points: int = 0
    loaded_points: int = 0
    filtered_non_finite: int = 0
    sample_step: int = 1
    scale_applied: float = 1.0
    include_raw_indices: bool = False
    streaming_source: bool = False
    header_info: Optional[PcdHeaderInfo] = None
    has_rgb: bool = False
    has_intensity: bool = False
    is_degraded: bool = False
    render_backend: str = "fallback"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def available_color_modes(self) -> List[ColorMode]:
        modes = [ColorMode.ORIGINAL, ColorMode.SOLID, ColorMode.HEIGHT]
        if self.has_rgb:
            modes.append(ColorMode.RGB)
        if self.has_intensity:
            modes.append(ColorMode.INTENSITY)
        return modes

    def to_info(self) -> SceneLayerInfo:
        return SceneLayerInfo(
            layer_id=self.layer_id,
            name=self.name,
            source=self.source,
            asset_format=AssetFormat.PCD,
            visual_ids=[],
            visible=self.visible,
            status=self.status,
            warnings=list(self.warnings),
            error=self.error,
            source_up=AxisUp.UNKNOWN.value,
            target_up=AxisUp.Z_UP.value,
            axis_converted=False,
            transform=self.transform.copy(),
            color_mode=self.color_mode,
            solid_color=self.solid_color,
            point_size=self.point_size,
            local_bounds=self.local_bounds.copy() if self.local_bounds is not None else None,
            world_bounds=self.world_bounds.copy() if self.world_bounds is not None else None,
            available_color_modes=self.available_color_modes(),
            metadata={
                **self.metadata,
                "streaming": True,
                "chunk_count": len(self.chunk_keys),
                "raw_point_count": self.raw_point_count,
                "loaded_points": self.loaded_points,
                "sample_step": self.sample_step,
            },
            is_degraded=self.is_degraded,
            render_backend=self.render_backend,
        )


@dataclass
class _ActiveStreamJob:
    ticket: LoadTicket
    layer_id: str
    options: ReadOptions
    budget: RenderBudget
    transform: LayerTransform
    name: str
    fit: bool
    allow_fallback: bool
    include_raw_indices: bool
    metrics: StreamMetrics
    start_time: float
    total_expected_sampled: int = 0
    worker_done: bool = False
    producer_error: Optional[BaseException] = None
    fallback_asset: Any = None
    is_fallback: bool = False
    first_frame_emitted: bool = False
    finished_emitted: bool = False
    cancel_emitted: bool = False
    future: Optional[Future] = None


class _StreamLoadHandleAdapter:
    """将 M15 LoadTicket 适配为兼容 M10 LoadTaskHandle 接口的轻量凭据（不持有 Qt 控件引用）。"""

    _STATE_MAP = {
        StreamJobState.PENDING: LoadJobState.PENDING,
        StreamJobState.RUNNING: LoadJobState.RUNNING,
        StreamJobState.CANCELLING: LoadJobState.RUNNING,
        StreamJobState.CANCELLED: LoadJobState.CANCELLED,
        StreamJobState.COMPLETED: LoadJobState.COMPLETED,
        StreamJobState.DRAINED: LoadJobState.COMPLETED,
        StreamJobState.FAILED: LoadJobState.FAILED,
    }

    def __init__(self, ticket: LoadTicket):
        self._ticket = ticket

    @property
    def job_id(self) -> str:
        return self._ticket.job_id

    @property
    def source(self) -> str:
        return self._ticket.source

    @property
    def generation(self) -> int:
        return self._ticket.generation

    @property
    def state(self) -> LoadJobState:
        return self._STATE_MAP.get(self._ticket.state, LoadJobState.PENDING)

    @property
    def cancel_requested(self) -> bool:
        return self._ticket.cancelled

    @property
    def is_done(self) -> bool:
        return self._ticket.is_done

    @property
    def is_released(self) -> bool:
        return self._ticket.file_released

    @property
    def released_at(self) -> Optional[float]:
        return self._ticket.file_released_at

    @property
    def error_reason(self) -> Optional[str]:
        err = self._ticket.error
        return str(err) if err is not None else None

    def wait(self, timeout: Optional[float] = None) -> bool:
        return self._ticket.wait(timeout=timeout)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "source": self.source,
            "generation": self.generation,
            "state": self.state.value,
            "cancel_requested": self.cancel_requested,
            "released": self.is_released,
            "released_at": self.released_at,
            "error_reason": self.error_reason,
        }

    def __repr__(self) -> str:
        snap = self.snapshot()
        return (
            f"_StreamLoadHandleAdapter(job_id={snap['job_id']!r}, state={snap['state']!r}, "
            f"generation={snap['generation']}, released={snap['released']})"
        )


class _StreamSignalBridge(QObject):
    """线程安全桥：将后台线程的事件安全投递至 GUI 线程。"""

    headerReady = Signal(str, int, object, int, object)  # job_id, gen, PcdHeaderInfo, step, warnings
    workerFinished = Signal(str, int, object, object)  # job_id, gen, error, fallback_asset
    drained = Signal()


def _compute_colors_for_chunk(
    xyz: np.ndarray,
    rgb: Optional[np.ndarray],
    intensity: Optional[np.ndarray],
    mode: ColorMode,
    solid_color: Tuple[float, float, float, float],
) -> Any:
    """使用独立参数/新数组计算着色，绝不修改只读分块原始数组。"""
    n = len(xyz)
    if n == 0:
        return np.empty((0, 4), dtype=np.float32)
    if mode == ColorMode.SOLID:
        return solid_color
    if mode == ColorMode.HEIGHT:
        return _scalar_to_colormap(xyz[:, 2])
    if mode == ColorMode.RGB and rgb is not None:
        alpha = np.ones((n, 1), dtype=np.float32)
        return np.hstack((rgb, alpha)).astype(np.float32)
    if mode == ColorMode.INTENSITY and intensity is not None:
        return _scalar_to_colormap(intensity)
    # ORIGINAL
    if rgb is not None:
        alpha = np.ones((n, 1), dtype=np.float32)
        return np.hstack((rgb, alpha)).astype(np.float32)
    if intensity is not None:
        return _scalar_to_colormap(intensity)
    return _scalar_to_colormap(xyz[:, 2])


class PointCloudStreamController(QObject):
    """
    独立分块点云流式加载与渲染预算控制器。

    可直接挂载到任意现有 `VispySceneView`（无需修改 `scene_view.py`），
    也可由 `StreamingSceneView` 子类内部托管。
    """

    streamStarted = Signal(str, str)  # job_id, source
    firstFrameReady = Signal(str, str, float)  # job_id, layer_id, elapsed_ms
    progressChanged = Signal(str, int, int, float)  # job_id, loaded_points, expected_points, fraction
    chunkUploaded = Signal(str, int, int)  # job_id, chunk_index, point_count
    streamFinished = Signal(str, str, object)  # job_id, layer_id, StreamMetrics
    streamCancelled = Signal(str, str)  # job_id, source
    streamFailed = Signal(str, str, str)  # job_id, source, reason
    streamDegraded = Signal(str, str, str)  # job_id, source, reason
    loadsDrained = Signal()
    budgetUpdated = Signal(object)  # stats dict
    streamLayersChanged = Signal()

    def __init__(
        self,
        scene_view: VispySceneView,
        parent: Optional[QObject] = None,
        *,
        budget: Optional[RenderBudget] = None,
        lod_policy: Optional[LodPolicy] = None,
        max_workers: int = 1,
        upload_interval_ms: int = 16,
    ):
        super().__init__(parent or scene_view)
        self._scene_view = scene_view
        self._budget = (budget or RenderBudget()).copy()
        self._budget.validate()
        self._lod_policy = lod_policy or LodPolicy(max_lod_level=self._budget.max_lod_level)

        self._lock = threading.Lock()
        self._generation = 0
        self._job_counter = 0
        self._layer_counter = 0
        self._use_seq = 0
        self._inflight_workers = 0
        self._destroyed = False

        self._jobs: Dict[str, _ActiveStreamJob] = {}
        self._tickets: Dict[str, LoadTicket] = {}
        self._metrics_history: Dict[str, StreamMetrics] = {}

        self._layers: Dict[str, _StreamLayerRecord] = {}
        self._layer_order: List[str] = []
        self._chunks: Dict[str, _ResidentChunkRecord] = {}

        # 独立记账：CPU 常驻（含 LOD 缓存）/ GPU 常驻 / GPU 已释放 / 恢复 / 过期丢弃 / 淘汰 / 裁剪
        self._cpu_resident_bytes = 0
        self._lod_cache_bytes = 0
        self._peak_cpu_resident_bytes = 0
        self._gpu_resident_bytes = 0
        self._peak_gpu_resident_bytes = 0
        self._gpu_released_bytes = 0
        self._gpu_restored_chunks = 0
        self._cpu_restored_chunks = 0
        self._dropped_stale_chunks = 0
        self._evicted_chunks = 0
        self._culled_chunks = 0
        self._visible_chunks = 0
        self._fallback_vid_counter = 0

        self._queue = BoundedChunkQueue(
            max_chunks=self._budget.max_queue_chunks,
            max_bytes=self._budget.max_queue_bytes,
        )
        self._executor: Optional[ThreadPoolExecutor] = ThreadPoolExecutor(
            max_workers=max(1, int(max_workers)),
            thread_name_prefix="m15-pcd-stream",
        )

        self._bridge = _StreamSignalBridge(self)
        self._bridge.headerReady.connect(self._on_header_ready, Qt.QueuedConnection)
        self._bridge.workerFinished.connect(self._on_worker_finished, Qt.QueuedConnection)
        self._bridge.drained.connect(self._on_drained, Qt.QueuedConnection)

        self._upload_timer = QTimer(self)
        self._upload_timer.setInterval(max(1, int(upload_interval_ms)))
        self._upload_timer.timeout.connect(self._on_upload_tick)

        self._camera_connected = False
        if scene_view is not None and is_scene_alive(scene_view):
            try:
                scene_view.cameraChanged.connect(self._on_camera_changed)
                self._camera_connected = True
            except Exception:
                self._camera_connected = False

    # ==================== 属性与预算配置 ====================

    @property
    def budget(self) -> RenderBudget:
        return self._budget.copy()

    @property
    def lod_policy(self) -> LodPolicy:
        return self._lod_policy

    @property
    def generation(self) -> int:
        with self._lock:
            return self._generation

    def set_budget(self, budget: RenderBudget) -> None:
        new_b = budget.copy()
        new_b.validate()
        self._budget = new_b
        self._lod_policy.max_lod_level = new_b.max_lod_level
        self._queue.update_limits(new_b.max_queue_chunks, new_b.max_queue_bytes)
        self._enforce_budgets()
        self.budgetUpdated.emit(self.get_stats())

    def set_lod_enabled(self, enabled: bool) -> None:
        self._budget.lod_enabled = bool(enabled)
        self.update_view()

    def set_frustum_culling_enabled(self, enabled: bool) -> None:
        self._budget.frustum_culling_enabled = bool(enabled)
        self.update_view()

    def pending_load_count(self) -> int:
        with self._lock:
            return self._inflight_workers

    def get_ticket(self, job_id: str) -> Optional[LoadTicket]:
        with self._lock:
            return self._tickets.get(job_id)

    def get_metrics(self, job_id: Optional[str] = None) -> Optional[StreamMetrics]:
        if job_id is None:
            if not self._metrics_history:
                return None
            last_key = list(self._metrics_history.keys())[-1]
            return self._metrics_history[last_key]
        return self._metrics_history.get(job_id)

    def get_stats(self) -> Dict[str, Any]:
        qstats = self._queue.stats()
        with self._lock:
            inflight = self._inflight_workers
            gen = self._generation
        return {
            "generation": gen,
            "pending_workers": inflight,
            "active_jobs": len(self._jobs),
            "active_layers": len(self._layers),
            "active_chunks": len(self._chunks),
            "visible_chunks": self._visible_chunks,
            "culled_chunks": self._culled_chunks,
            "cpu_resident_bytes": self._cpu_resident_bytes,
            "lod_cache_bytes": self._lod_cache_bytes,
            "peak_cpu_resident_bytes": self._peak_cpu_resident_bytes,
            "gpu_resident_bytes": self._gpu_resident_bytes,
            "peak_gpu_resident_bytes": self._peak_gpu_resident_bytes,
            "gpu_released_bytes": self._gpu_released_bytes,
            "gpu_restored_chunks": self._gpu_restored_chunks,
            "cpu_restored_chunks": self._cpu_restored_chunks,
            "evicted_chunks": self._evicted_chunks,
            "dropped_stale_chunks": self._dropped_stale_chunks,
            "queue": qstats,
            "gpu_memory": query_gpu_memory_info(),
        }

    # ==================== 流式图层查询与管理 ====================

    def layers(self) -> List[SceneLayerInfo]:
        return [self._layers[lid].to_info() for lid in self._layer_order if lid in self._layers]

    def get_layer(self, layer_id: str) -> Optional[SceneLayerInfo]:
        rec = self._layers.get(layer_id)
        return rec.to_info() if rec is not None else None

    def get_layer_bounds(self, layer_id: str) -> Optional[np.ndarray]:
        rec = self._layers.get(layer_id)
        if rec is None or rec.world_bounds is None:
            return None
        return rec.world_bounds.copy()

    def get_combined_bounds(self, *, visible_only: bool = True) -> Optional[np.ndarray]:
        bounds = []
        for lid in self._layer_order:
            rec = self._layers.get(lid)
            if rec is None:
                continue
            if visible_only and not rec.visible:
                continue
            if rec.world_bounds is not None:
                bounds.append(rec.world_bounds)
        return _combine_bounds(bounds)

    def has_layer(self, layer_id: str) -> bool:
        return layer_id in self._layers

    def set_layer_visible(self, layer_id: str, visible: bool) -> bool:
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        vis = bool(visible)
        rec.visible = vis
        for ckey in rec.chunk_keys:
            crec = self._chunks.get(ckey)
            if crec is None:
                continue
            crec.layer_visible = vis
            self._apply_entry_visibility(crec)
        if vis:
            # 图层重新可见时按需恢复此前被预算淘汰的分块
            self.update_view()
        else:
            self._recount_visibility()
            self._request_canvas_update()
        self.streamLayersChanged.emit()
        return True

    def set_layer_transform(self, layer_id: str, transform: LayerTransform) -> bool:
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        rec.transform = transform.copy()
        mat = rec.transform.to_matrix()
        rec.world_bounds = transform_aabb(rec.local_bounds, mat)
        canvas = self._get_live_canvas()
        for ckey in rec.chunk_keys:
            crec = self._chunks.get(ckey)
            if crec is None:
                continue
            crec.world_bounds = transform_aabb(crec.local_bounds, mat)
            if canvas is not None and crec.visual_id:
                entry = canvas.entries.get(crec.visual_id)
                if entry is not None and hasattr(entry, "set_transform"):
                    entry.set_transform(mat)
        self.update_view()
        self.streamLayersChanged.emit()
        return True

    def set_color_mode(
        self,
        layer_id: str,
        mode: Union[ColorMode, str],
        color: Optional[Union[str, Sequence[float]]] = None,
        point_size: Optional[float] = None,
    ) -> bool:
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        cm = mode if isinstance(mode, ColorMode) else ColorMode(str(mode).lower())
        supported = rec.available_color_modes()
        if cm not in supported:
            raise ValueError(
                f"流式图层 {rec.name} 不支持着色模式 {cm.value}，可用: {[m.value for m in supported]}"
            )
        if color is not None:
            rec.solid_color = _normalize_rgba(color)
        if point_size is not None:
            rec.point_size = max(0.5, float(point_size))
        rec.color_mode = cm

        # 记录当前标量场范围（供 ColorBar 自动同步）
        s_field: Optional[str] = None
        s_min: Optional[float] = None
        s_max: Optional[float] = None
        if cm == ColorMode.HEIGHT or (cm == ColorMode.ORIGINAL and not rec.has_rgb and not rec.has_intensity):
            s_field = "height"
            if rec.local_bounds is not None and np.isfinite(rec.local_bounds[:, 2]).all():
                s_min = float(rec.local_bounds[0, 2])
                s_max = float(rec.local_bounds[1, 2])
        elif cm == ColorMode.INTENSITY or (cm == ColorMode.ORIGINAL and not rec.has_rgb and rec.has_intensity):
            s_field = "intensity"
            vals = [
                crec.chunk.intensity
                for crec in (self._chunks.get(k) for k in rec.chunk_keys)
                if crec is not None and crec.chunk is not None and not crec.chunk.released and crec.chunk.intensity is not None and crec.chunk.intensity.size > 0
            ]
            if vals:
                s_min = float(min(np.nanmin(v) for v in vals))
                s_max = float(max(np.nanmax(v) for v in vals))
        if s_field is not None and s_min is not None and s_max is not None and math.isfinite(s_min) and math.isfinite(s_max):
            rec.metadata["scalar_field"] = s_field
            rec.metadata["scalar_range"] = (s_min, s_max)
            rec.metadata["colormap"] = "jet_simple"
        else:
            rec.metadata.pop("scalar_field", None)
            rec.metadata.pop("scalar_range", None)

        canvas = self._get_live_canvas()
        for ckey in rec.chunk_keys:
            crec = self._chunks.get(ckey)
            if crec is None or crec.chunk is None or crec.chunk.released:
                continue
            xyz, rgb, intensity = self._get_lod_arrays(crec, crec.lod_level)
            colors = _compute_colors_for_chunk(xyz, rgb, intensity, rec.color_mode, rec.solid_color)
            if canvas is not None and crec.visual_id:
                entry = canvas.entries.get(crec.visual_id)
                if entry is not None:
                    entry.update_data(colors=colors, sizes=rec.point_size)
        self._request_canvas_update()
        self.streamLayersChanged.emit()
        return True

    def reset_material(self, layer_id: str) -> bool:
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        rec.solid_color = (0.2, 0.6, 0.95, 1.0)
        rec.point_size = 2.0
        return self.set_color_mode(layer_id, ColorMode.ORIGINAL)

    def remove_layer(self, layer_id: str) -> bool:
        rec = self._layers.pop(layer_id, None)
        if rec is None:
            return False
        if layer_id in self._layer_order:
            self._layer_order.remove(layer_id)
        # 取消对应在途任务并丢弃队列中属于该图层的块
        job = self._jobs.get(rec.job_id)
        if job is not None:
            self.cancel_stream(rec.job_id)
        self._queue.clear(predicate=lambda ch: ch.meta.layer_id == layer_id)
        for ckey in list(rec.chunk_keys):
            self._release_chunk_record(ckey)
        rec.chunk_keys.clear()
        self._recount_visibility()
        self._request_canvas_update()
        self.budgetUpdated.emit(self.get_stats())
        self.streamLayersChanged.emit()
        return True

    # ==================== 启动 / 取消 / 排空 ====================

    def _next_job_id(self) -> str:
        with self._lock:
            self._job_counter += 1
            return f"stream_job_{self._job_counter}"

    def _next_layer_id(self) -> str:
        with self._lock:
            self._layer_counter += 1
            return f"stream_layer_{self._layer_counter}"

    def _next_use_seq(self) -> int:
        self._use_seq += 1
        return self._use_seq

    def start_stream(
        self,
        path: Union[str, Path],
        options: Optional[ReadOptions] = None,
        *,
        budget: Optional[RenderBudget] = None,
        transform: Optional[LayerTransform] = None,
        name: Optional[str] = None,
        fit: bool = False,
        allow_fallback: bool = True,
        include_raw_indices: bool = False,
    ) -> LoadTicket:
        """
        异步启动分块二进制 PCD 流式加载，立即返回线程安全的 LoadTicket。

        对于不支持流式的格式（如 binary_compressed / ascii PCD 或其他格式），
        当 allow_fallback=True 时显式降级到 read_asset() 并发出 streamDegraded。
        """
        if self._destroyed:
            raise RuntimeError("PointCloudStreamController 已销毁，无法提交加载任务")

        src = str(path)
        opts = options or ReadOptions()
        job_budget = (budget or self._budget).copy()
        job_budget.validate()
        if budget is not None:
            self._budget = job_budget.copy()
            self._lod_policy.max_lod_level = job_budget.max_lod_level
            self._queue.update_limits(job_budget.max_queue_chunks, job_budget.max_queue_bytes)

        self._queue.reopen()
        job_id = self._next_job_id()
        layer_id = self._next_layer_id()
        with self._lock:
            gen = self._generation
        layer_name = name or Path(src).name or layer_id
        xform = transform.copy() if transform is not None else LayerTransform()

        ticket = LoadTicket(job_id=job_id, source=src, generation=gen, layer_id=layer_id)
        # 接入 M10 VispySceneView 的统一在途跟踪器（不持有 Qt 控件强引用）
        host_tracker = getattr(self._scene_view, "_tracker", None)
        host_bridge = getattr(self._scene_view, "_bridge", None)
        if host_tracker is not None and hasattr(host_tracker, "register_external"):
            host_tracker.register_external(_StreamLoadHandleAdapter(ticket))
        mem_start = query_process_memory()
        metrics = StreamMetrics(
            job_id=job_id,
            source=src,
            mode="stream",
            generation=gen,
            working_set_start_bytes=mem_start.get("working_set_bytes"),
            peak_working_set_bytes=mem_start.get("peak_working_set_bytes"),
            gpu_memory_info=query_gpu_memory_info(),
        )
        self._metrics_history[job_id] = metrics

        job = _ActiveStreamJob(
            ticket=ticket,
            layer_id=layer_id,
            options=opts,
            budget=job_budget,
            transform=xform,
            name=layer_name,
            fit=bool(fit),
            allow_fallback=bool(allow_fallback),
            include_raw_indices=bool(include_raw_indices),
            metrics=metrics,
            start_time=time.perf_counter(),
        )

        # 预先建立占位图层，保证进度与可见性可查询
        is_degraded_view = self._is_view_degraded()
        layer_rec = _StreamLayerRecord(
            layer_id=layer_id,
            job_id=job_id,
            generation=gen,
            name=layer_name,
            source=src,
            visible=True,
            status=LayerStatus.LOADING,
            transform=xform,
            scale_applied=opts.normalized_scale(),
            include_raw_indices=bool(include_raw_indices),
            is_degraded=is_degraded_view,
            render_backend="fallback" if is_degraded_view else "vispy",
        )
        self._layers[layer_id] = layer_rec
        self._layer_order.append(layer_id)

        with self._lock:
            self._tickets[job_id] = ticket
            self._jobs[job_id] = job
            self._inflight_workers += 1

        self.streamStarted.emit(job_id, src)
        self.streamLayersChanged.emit()

        # 若在 streamStarted 回调中已取消或销毁，直接结算
        if ticket.cancelled or self._destroyed:
            self._finalize_skipped_worker(job, host_tracker=host_tracker, host_bridge=host_bridge)
            return ticket

        executor = self._executor
        if executor is None:
            self._finalize_skipped_worker(job, host_tracker=host_tracker, host_bridge=host_bridge)
            return ticket

        ticket.set_state(StreamJobState.RUNNING)
        bridge = self._bridge
        queue = self._queue

        def _worker():
            worker_err: Optional[BaseException] = None
            fallback_asset: Any = None
            try:
                p = Path(src)
                if ticket.cancel_event.is_set():
                    return
                if p.suffix.lower() != ".pcd":
                    if not job.allow_fallback:
                        raise SceneError(
                            f"分块流式读取仅支持未压缩二进制 PCD，当前为 {p.suffix or '(无扩展名)'}",
                            code="STREAMING_NOT_SUPPORTED",
                            source=src,
                        )
                    fallback_asset = read_asset(p, opts)
                    job.is_fallback = True
                    return

                info = inspect_pcd_header(p)
                if not info.supports_streaming:
                    if not job.allow_fallback:
                        raise SceneError(
                            info.unsupported_reason,
                            code="STREAMING_NOT_SUPPORTED",
                            source=src,
                            asset_format=AssetFormat.PCD,
                        )
                    fallback_asset = read_asset(p, opts)
                    job.is_fallback = True
                    job.metrics.mode = "fallback"
                    job.metrics.degraded_reason = info.unsupported_reason
                    return

                def _on_header(hinfo: PcdHeaderInfo, eff_step: int, warns: List[str]) -> None:
                    expected = int(math.ceil(hinfo.points / float(eff_step))) if hinfo.points > 0 else 0
                    job.total_expected_sampled = expected
                    job.metrics.raw_point_count = hinfo.points
                    job.metrics.sample_step = eff_step
                    job.metrics.warnings.extend(warns)
                    bridge.headerReady.emit(job_id, gen, hinfo, eff_step, list(warns))

                for chunk in iter_pcd_chunks(
                    p,
                    opts,
                    chunk_points=job_budget.chunk_points,
                    first_frame_points=job_budget.first_frame_points,
                    job_id=job_id,
                    generation=gen,
                    layer_id=layer_id,
                    stop_event=ticket.cancel_event,
                    include_raw_indices=job.include_raw_indices,
                    on_header=_on_header,
                    on_file_closed=ticket.mark_file_released,
                ):
                    if ticket.cancel_event.is_set() or self._generation != gen:
                        chunk.release()
                        break
                    ok = queue.put(chunk, cancel_event=ticket.cancel_event)
                    if not ok:
                        break
            except BaseException as exc:  # noqa: BLE001
                worker_err = exc
            finally:
                job.metrics.read_done_ms = (time.perf_counter() - job.start_time) * 1000.0
                if ticket.cancel_event.is_set():
                    ticket.mark_worker_done(StreamJobState.CANCELLED)
                elif worker_err is not None:
                    ticket.mark_worker_done(StreamJobState.FAILED, worker_err)
                else:
                    ticket.mark_worker_done(StreamJobState.COMPLETED)

                with self._lock:
                    self._inflight_workers = max(0, self._inflight_workers - 1)
                    now_drained = self._inflight_workers == 0

                if host_tracker is not None and hasattr(host_tracker, "finalize_external"):
                    drained_epoch = host_tracker.finalize_external(job_id)
                    if drained_epoch is not None and host_bridge is not None and hasattr(host_bridge, "emit_drained"):
                        host_bridge.emit_drained(drained_epoch)

                if not self._destroyed:
                    bridge.workerFinished.emit(job_id, gen, worker_err, fallback_asset)
                    if now_drained:
                        bridge.drained.emit()

        job.future = executor.submit(_worker)
        if not self._upload_timer.isActive() and not self._destroyed:
            self._upload_timer.start()
        return ticket

    def _finalize_skipped_worker(
        self,
        job: _ActiveStreamJob,
        *,
        host_tracker: Any = None,
        host_bridge: Any = None,
    ) -> None:
        job.ticket.mark_worker_done(StreamJobState.CANCELLED)
        with self._lock:
            self._jobs.pop(job.ticket.job_id, None)
            self._inflight_workers = max(0, self._inflight_workers - 1)
            now_drained = self._inflight_workers == 0
        if host_tracker is not None and hasattr(host_tracker, "finalize_external"):
            drained_epoch = host_tracker.finalize_external(job.ticket.job_id)
            if drained_epoch is not None and host_bridge is not None and hasattr(host_bridge, "emit_drained"):
                host_bridge.emit_drained(drained_epoch)
        self._layers.pop(job.layer_id, None)
        if job.layer_id in self._layer_order:
            self._layer_order.remove(job.layer_id)
        if not job.cancel_emitted and not self._destroyed:
            job.cancel_emitted = True
            self.streamCancelled.emit(job.ticket.job_id, job.ticket.source)
        if now_drained and not self._destroyed:
            self.loadsDrained.emit()

    def cancel_stream(self, job_id: str) -> bool:
        """取消指定流式加载任务，立即唤醒阻塞生产者并丢弃未上传分块。"""
        with self._lock:
            ticket = self._tickets.get(job_id)
            job = self._jobs.get(job_id)
        if ticket is None:
            return False
        first_cancel = ticket.request_cancel()
        self._queue.clear(predicate=lambda ch: ch.meta.job_id == job_id)
        self._queue.wake_all()

        if job is not None and job.future is not None:
            job.future.cancel()
        if job is not None and first_cancel and not job.cancel_emitted:
            job.cancel_emitted = True
            # 清理尚未完成图层的 GPU/CPU 资源
            self._remove_layer_internal(job.layer_id)
            with self._lock:
                self._jobs.pop(job_id, None)
            if not self._destroyed:
                self.streamCancelled.emit(job_id, ticket.source)
                self.budgetUpdated.emit(self.get_stats())
                self.streamLayersChanged.emit()
        return first_cancel

    def clear_all(self) -> None:
        """递增代次、取消全部在途任务、清空队列并回收所有 CPU/GPU 资源。"""
        with self._lock:
            self._generation += 1
            active_jobs = list(self._jobs.values())
            self._jobs.clear()

        for job in active_jobs:
            job.ticket.request_cancel()
            if job.future is not None:
                job.future.cancel()
            if not job.cancel_emitted and not self._destroyed:
                job.cancel_emitted = True
                self.streamCancelled.emit(job.ticket.job_id, job.ticket.source)

        dropped = self._queue.clear()
        self._dropped_stale_chunks += dropped
        self._queue.wake_all()

        for ckey in list(self._chunks.keys()):
            self._release_chunk_record(ckey)
        self._layers.clear()
        self._layer_order.clear()
        self._recount_visibility()
        self._request_canvas_update()
        if not self._destroyed:
            self.budgetUpdated.emit(self.get_stats())
            self.streamLayersChanged.emit()

    # ==================== GUI 线程槽函数与批量上传 ====================

    def _on_header_ready(
        self,
        job_id: str,
        generation: int,
        header_info: Any,
        effective_step: int,
        warnings: List[str],
    ) -> None:
        if self._destroyed or generation != self.generation:
            return
        job = self._jobs.get(job_id)
        if job is None or job.ticket.cancelled:
            return
        rec = self._layers.get(job.layer_id)
        if rec is None:
            return
        rec.raw_point_count = header_info.points
        rec.sample_step = effective_step
        rec.expected_sampled_points = job.total_expected_sampled
        rec.streaming_source = bool(getattr(header_info, "supports_streaming", False))
        rec.header_info = header_info
        rec.has_rgb = (
            ("rgb" in header_info.fields)
            or ("rgba" in header_info.fields)
            or all(k in header_info.fields for k in ("r", "g", "b"))
        )
        rec.has_intensity = "intensity" in header_info.fields
        for w in warnings:
            if w not in rec.warnings:
                rec.warnings.append(w)

    def _on_worker_finished(
        self,
        job_id: str,
        generation: int,
        error: Any,
        fallback_asset: Any,
    ) -> None:
        if self._destroyed:
            return
        job = self._jobs.get(job_id)
        if job is None:
            return
        if generation != self.generation or job.ticket.cancelled:
            self._queue.clear(predicate=lambda ch: ch.meta.job_id == job_id)
            self._jobs.pop(job_id, None)
            if not job.cancel_emitted:
                job.cancel_emitted = True
                self.streamCancelled.emit(job_id, job.ticket.source)
            return

        job.worker_done = True
        job.producer_error = error
        job.fallback_asset = fallback_asset

        if error is not None:
            reason = str(error)
            rec = self._layers.get(job.layer_id)
            if rec is not None:
                rec.status = LayerStatus.ERROR
                rec.error = reason
            self._queue.clear(predicate=lambda ch: ch.meta.job_id == job_id)
            self._jobs.pop(job_id, None)
            self.streamFailed.emit(job_id, job.ticket.source, reason)
            self.streamLayersChanged.emit()
            return

        if job.is_fallback and fallback_asset is not None:
            # 显式降级为现有 VispySceneView.add_asset()，绝不冒充流式读取
            reason = job.metrics.degraded_reason or "该文件格式不支持流式分块读取，已降级为完整读取"
            self._remove_layer_internal(job.layer_id)
            layer_id = self._scene_view.add_asset(
                fallback_asset,
                transform=job.transform,
                name=job.name,
                fit=job.fit,
            )
            elapsed = (time.perf_counter() - job.start_time) * 1000.0
            job.metrics.mode = "fallback"
            job.metrics.degraded_reason = reason
            job.metrics.first_chunk_ms = elapsed
            job.metrics.first_frame_ms = elapsed
            job.metrics.first_frame_scope = "fallback_asset_added"
            job.metrics.ready_ms = elapsed
            if isinstance(fallback_asset.payload, PointCloudData):
                job.metrics.raw_point_count = fallback_asset.payload.raw_point_count
                job.metrics.loaded_point_count = fallback_asset.payload.point_count
            mem_end = query_process_memory()
            job.metrics.working_set_end_bytes = mem_end.get("working_set_bytes")
            job.metrics.peak_working_set_bytes = max(
                job.metrics.peak_working_set_bytes or 0,
                mem_end.get("peak_working_set_bytes") or 0,
            ) or None
            self._jobs.pop(job_id, None)
            self.streamDegraded.emit(job_id, job.ticket.source, reason)
            self.firstFrameReady.emit(job_id, layer_id, elapsed)
            self.streamFinished.emit(job_id, layer_id, job.metrics)
            return

        # 尝试立即完成排空
        self._try_complete_finished_jobs()

    def _on_drained(self) -> None:
        if not self._destroyed:
            self.loadsDrained.emit()

    def _on_upload_tick(self) -> None:
        if self._destroyed:
            self._upload_timer.stop()
            return
        self.flush_pending(max_batches=1)

    def flush_pending(self, *, max_batches: Optional[int] = None) -> int:
        """
        在 GUI 线程消费有界队列并上传到场景（单批受 max_upload_chunks/points 约束）。

        Args:
            max_batches: 最多执行的批次数；None 表示排空当前队列中全部可用块。

        Returns:
            本次上传的分块数量。
        """
        if self._destroyed:
            return 0
        uploaded_total = 0
        batches = 0
        while max_batches is None or batches < max_batches:
            batch = self._queue.pop_batch(
                max_chunks=self._budget.max_upload_chunks_per_tick,
                max_points=self._budget.max_upload_points_per_tick,
                priority_key=lambda ch: (
                    0 if ch.meta.is_first_frame else 1,
                    ch.meta.chunk_index,
                ),
            )
            if not batch:
                break
            batches += 1
            for chunk in batch:
                if self._upload_single_chunk(chunk):
                    uploaded_total += 1
            self._enforce_budgets()
            if uploaded_total > 0:
                self._request_canvas_update()
                self.budgetUpdated.emit(self.get_stats())

        self._try_complete_finished_jobs()
        if not self._jobs and len(self._queue) == 0 and self._upload_timer.isActive():
            self._upload_timer.stop()
        return uploaded_total

    def _upload_single_chunk(self, chunk: PointCloudChunk) -> bool:
        meta = chunk.meta
        if meta.generation != self.generation:
            chunk.release()
            self._dropped_stale_chunks += 1
            return False
        job = self._jobs.get(meta.job_id)
        if job is None or job.ticket.cancelled:
            chunk.release()
            self._dropped_stale_chunks += 1
            if job is not None:
                job.metrics.dropped_stale_chunks += 1
            return False
        rec = self._layers.get(meta.layer_id)
        if rec is None:
            chunk.release()
            self._dropped_stale_chunks += 1
            return False

        t_tick = time.perf_counter()
        world_mat = rec.transform.to_matrix()
        local_bounds = meta.bounds.copy() if meta.bounds is not None else None
        world_bounds = transform_aabb(local_bounds, world_mat)

        # 更新图层汇总包围盒
        rec.local_bounds = _combine_bounds([rec.local_bounds, local_bounds])
        rec.world_bounds = _combine_bounds([rec.world_bounds, world_bounds])
        rec.loaded_points += meta.sampled_count
        rec.filtered_non_finite += meta.filtered_non_finite
        if chunk.rgb is not None:
            rec.has_rgb = True
        if chunk.intensity is not None:
            rec.has_intensity = True

        # 确定初始视锥可见性与 LOD
        frustum = self._current_frustum() if self._budget.frustum_culling_enabled else None
        in_frustum = frustum.is_aabb_visible(world_bounds) if frustum is not None else True
        lod_level = 0
        dist_to_cam = 0.0
        if frustum is not None and world_bounds is not None:
            center = (world_bounds[0] + world_bounds[1]) * 0.5
            dist_to_cam = float(np.linalg.norm(center - frustum.camera_pos))
        if self._budget.lod_enabled and frustum is not None:
            lod_level = self._lod_policy.select_level(world_bounds, frustum.camera_pos)

        ckey = f"{rec.layer_id}:c{meta.chunk_index}"
        cpu_bytes = chunk.actual_nbytes
        crec = _ResidentChunkRecord(
            key=ckey,
            layer_id=rec.layer_id,
            job_id=meta.job_id,
            generation=meta.generation,
            chunk_index=meta.chunk_index,
            chunk=chunk,
            local_bounds=local_bounds,
            world_bounds=world_bounds,
            cpu_bytes=cpu_bytes,
            lod_level=lod_level,
            in_frustum=in_frustum,
            layer_visible=rec.visible,
            last_used_seq=self._next_use_seq(),
            distance_to_camera=dist_to_cam,
            has_rgb=chunk.rgb is not None,
            has_intensity=chunk.intensity is not None,
            point_count=chunk.point_count,
            raw_start=meta.raw_start,
            raw_end=meta.raw_end,
        )

        # 先按预算淘汰旧块，再登记当前块并计入原始数组与 LOD 缓存字节
        cpu_bytes = chunk.actual_nbytes
        self._evict_cpu_for_incoming(cpu_bytes)
        self._chunks[ckey] = crec
        rec.chunk_keys.append(ckey)

        self._cpu_resident_bytes += cpu_bytes
        self._peak_cpu_resident_bytes = max(self._peak_cpu_resident_bytes, self._cpu_resident_bytes)

        # 上传 GPU 缓冲（先执行预算检查，满额时淘汰不可见/LRU 块，保护当前块）
        xyz, rgb, intensity = self._get_lod_arrays(crec, lod_level)
        gpu_bytes = self._estimate_gpu_bytes(xyz, rgb, intensity)
        self._evict_gpu_for_incoming(gpu_bytes, job.metrics, exclude_keys=(ckey,))

        visual_id = self._mount_chunk_visual(crec, rec, xyz, rgb, intensity, world_mat)
        crec.visual_id = visual_id
        crec.gpu_bytes = gpu_bytes

        self._gpu_resident_bytes += gpu_bytes
        self._peak_gpu_resident_bytes = max(self._peak_gpu_resident_bytes, self._gpu_resident_bytes)

        # 更新作业指标
        qstats = self._queue.stats()
        m = job.metrics
        m.total_chunks += 1
        m.uploaded_chunks += 1
        m.loaded_point_count = rec.loaded_points
        m.filtered_non_finite = rec.filtered_non_finite
        m.peak_queue_chunks = max(m.peak_queue_chunks, qstats["peak_chunks"])
        m.peak_queue_bytes = max(m.peak_queue_bytes, qstats["peak_bytes"])
        m.cpu_resident_bytes = self._cpu_resident_bytes
        m.lod_cache_bytes = self._lod_cache_bytes
        m.peak_cpu_resident_bytes = max(m.peak_cpu_resident_bytes, self._peak_cpu_resident_bytes)
        m.gpu_resident_bytes = self._gpu_resident_bytes
        m.peak_gpu_resident_bytes = max(m.peak_gpu_resident_bytes, self._peak_gpu_resident_bytes)
        m.frame_times_ms.append((time.perf_counter() - t_tick) * 1000.0)

        self._recount_visibility()
        self.chunkUploaded.emit(meta.job_id, meta.chunk_index, meta.sampled_count)

        if not job.first_frame_emitted:
            job.first_frame_emitted = True
            elapsed = (time.perf_counter() - job.start_time) * 1000.0
            m.first_chunk_ms = elapsed
            m.first_frame_ms = elapsed
            m.first_frame_scope = (
                "data_uploaded_offscreen" if self._is_view_degraded() else "data_uploaded_to_visual"
            )
            if job.fit:
                self._scene_view.fit_visible()
            self.firstFrameReady.emit(meta.job_id, rec.layer_id, elapsed)

        expected = max(rec.expected_sampled_points, rec.loaded_points, 1)
        fraction = min(1.0, rec.loaded_points / float(expected))
        self.progressChanged.emit(meta.job_id, rec.loaded_points, expected, fraction)
        return True

    def _try_complete_finished_jobs(self) -> None:
        if len(self._queue) > 0:
            return
        done_ids = [
            jid
            for jid, job in self._jobs.items()
            if job.worker_done and not job.finished_emitted and not job.ticket.cancelled
        ]
        for jid in done_ids:
            job = self._jobs.pop(jid, None)
            if job is None:
                continue
            job.finished_emitted = True
            rec = self._layers.get(job.layer_id)
            if rec is not None:
                if rec.is_degraded:
                    rec.status = LayerStatus.DEGRADED
                elif rec.warnings or rec.filtered_non_finite > 0:
                    rec.status = LayerStatus.WARNING
                else:
                    rec.status = LayerStatus.READY
                if job.fit:
                    self._scene_view.fit_visible()
            elapsed = (time.perf_counter() - job.start_time) * 1000.0
            job.metrics.ready_ms = elapsed
            mem_end = query_process_memory()
            job.metrics.working_set_end_bytes = mem_end.get("working_set_bytes")
            job.metrics.peak_working_set_bytes = max(
                job.metrics.peak_working_set_bytes or 0,
                mem_end.get("peak_working_set_bytes") or 0,
            ) or None
            job.metrics.cpu_resident_bytes = self._cpu_resident_bytes
            job.metrics.lod_cache_bytes = self._lod_cache_bytes
            job.metrics.gpu_resident_bytes = self._gpu_resident_bytes
            job.metrics.gpu_released_bytes = self._gpu_released_bytes
            job.metrics.gpu_restored_chunks = self._gpu_restored_chunks
            job.metrics.cpu_restored_chunks = self._cpu_restored_chunks
            job.metrics.culled_chunks = self._culled_chunks
            if not job.first_frame_emitted:
                job.first_frame_emitted = True
                job.metrics.first_chunk_ms = elapsed
                job.metrics.first_frame_ms = elapsed
                job.metrics.first_frame_scope = "empty_or_no_chunk_uploaded"
                self.firstFrameReady.emit(jid, job.layer_id, elapsed)
            self.streamFinished.emit(jid, job.layer_id, job.metrics)
            self.streamLayersChanged.emit()

    # ==================== 视锥裁剪、LOD 与预算回收 ====================

    def _on_camera_changed(self, _state: Any) -> None:
        if self._destroyed or not self._chunks:
            return
        self.update_view()

    def _current_frustum(self):
        state = self._scene_view.camera_state if is_scene_alive(self._scene_view) else CameraState()
        aspect = 16.0 / 9.0
        if is_scene_alive(self._scene_view):
            w = max(1, self._scene_view.width())
            h = max(1, self._scene_view.height())
            aspect = w / float(h)
        return extract_frustum_planes(state, aspect=aspect)

    @staticmethod
    def _lod_tuple_nbytes(
        arrs: Tuple[np.ndarray, Optional[np.ndarray], Optional[np.ndarray]],
    ) -> int:
        return sum(int(a.nbytes) for a in arrs if a is not None)

    def _clear_lod_cache(self, crec: _ResidentChunkRecord) -> int:
        if crec.lod_cache_bytes <= 0 and not crec._lod_cache:
            return 0
        freed = crec.lod_cache_bytes
        crec._lod_cache.clear()
        crec.lod_cache_bytes = 0
        self._lod_cache_bytes = max(0, self._lod_cache_bytes - freed)
        self._cpu_resident_bytes = max(0, self._cpu_resident_bytes - freed)
        return freed

    def _get_lod_arrays(
        self,
        crec: _ResidentChunkRecord,
        level: int,
    ) -> Tuple[np.ndarray, Optional[np.ndarray], Optional[np.ndarray]]:
        chunk = crec.chunk
        if chunk is None or chunk.released or chunk.xyz is None:
            return (
                np.empty((0, 3), dtype=np.float32),
                None,
                None,
            )
        lv = max(0, int(level))
        if lv == 0:
            return chunk.xyz, chunk.rgb, chunk.intensity
        cached = crec._lod_cache.get(lv)
        if cached is not None:
            return cached
        stride = self._lod_policy.stride_for_level(lv)
        arrs = downsample_arrays(chunk.xyz, chunk.rgb, chunk.intensity, stride)
        added_bytes = self._lod_tuple_nbytes(arrs)
        if added_bytes > 0:
            self._evict_cpu_for_incoming(added_bytes, exclude_keys=(crec.key,))
            crec._lod_cache[lv] = arrs
            crec.lod_cache_bytes += added_bytes
            self._lod_cache_bytes += added_bytes
            self._cpu_resident_bytes += added_bytes
            self._peak_cpu_resident_bytes = max(self._peak_cpu_resident_bytes, self._cpu_resident_bytes)
        else:
            crec._lod_cache[lv] = arrs
        return arrs

    def _reload_chunk_from_disk(
        self,
        crec: _ResidentChunkRecord,
        rec: _StreamLayerRecord,
        *,
        exclude_keys: Optional[Sequence[str]] = None,
    ) -> bool:
        """从原始未压缩二进制 PCD 按 [raw_start, raw_end) 恢复已淘汰的 CPU 分块。"""
        if not rec.streaming_source or not rec.source:
            return False
        try:
            chunk = read_pcd_chunk_range(
                rec.source,
                crec.raw_start,
                crec.raw_end,
                sample_step=rec.sample_step,
                scale=rec.scale_applied,
                job_id=crec.job_id,
                generation=crec.generation,
                layer_id=crec.layer_id,
                chunk_index=crec.chunk_index,
                include_raw_indices=rec.include_raw_indices,
                header_info=rec.header_info,
            )
        except Exception:
            return False
        if chunk is None:
            return False
        incoming = chunk.actual_nbytes
        ex = tuple(exclude_keys) + (crec.key,) if exclude_keys else (crec.key,)
        self._evict_cpu_for_incoming(incoming, exclude_keys=ex)
        crec.chunk = chunk
        crec.cpu_bytes = incoming
        crec.point_count = chunk.point_count
        crec.has_rgb = chunk.rgb is not None
        crec.has_intensity = chunk.intensity is not None
        self._cpu_resident_bytes += incoming
        self._peak_cpu_resident_bytes = max(self._peak_cpu_resident_bytes, self._cpu_resident_bytes)
        self._cpu_restored_chunks += 1
        return True

    @staticmethod
    def _estimate_gpu_bytes(
        xyz: np.ndarray,
        rgb: Optional[np.ndarray],
        intensity: Optional[np.ndarray],
    ) -> int:
        # 位置 float32(N,3) + RGBA float32(N,4)
        n = int(len(xyz))
        return n * (3 + 4) * 4

    def update_view(self) -> Dict[str, int]:
        """根据当前相机更新所有分块的视锥裁剪、LOD 等级、淘汰块按需恢复及预算回收。"""
        if self._destroyed or not self._chunks:
            return {
                "visible": 0,
                "culled": 0,
                "lod_switches": 0,
                "evicted": 0,
                "gpu_restored": 0,
                "cpu_restored": 0,
            }

        t0 = time.perf_counter()
        frustum = self._current_frustum()
        canvas = self._get_live_canvas()
        lod_switches = 0
        gpu_restored = 0
        cpu_restored = 0

        # 第一遍：更新所有块的视锥状态、距离与隐藏状态
        visible_need_restore: List[Tuple[float, _ResidentChunkRecord, _StreamLayerRecord]] = []
        for crec in list(self._chunks.values()):
            rec = self._layers.get(crec.layer_id)
            if rec is None:
                continue
            crec.layer_visible = rec.visible
            in_frustum = (
                frustum.is_aabb_visible(crec.world_bounds)
                if self._budget.frustum_culling_enabled
                else True
            )
            crec.in_frustum = in_frustum
            if crec.world_bounds is not None:
                center = (crec.world_bounds[0] + crec.world_bounds[1]) * 0.5
                crec.distance_to_camera = float(np.linalg.norm(center - frustum.camera_pos))
            if in_frustum and rec.visible:
                crec.last_used_seq = self._next_use_seq()
                if crec.gpu_bytes <= 0:
                    visible_need_restore.append((crec.distance_to_camera, crec, rec))
            else:
                self._apply_entry_visibility(crec)

        # 第二遍：优先按距离从近到远恢复此前被淘汰但重新进入视锥的分块
        visible_need_restore.sort(key=lambda item: item[0])
        protected_keys: List[str] = [
            c.key for c in self._chunks.values() if c.in_frustum and c.layer_visible and c.gpu_bytes > 0
        ]
        # 近处可见块优先保护，避免反复淘汰-恢复抖动
        protected_keys.sort(key=lambda k: self._chunks[k].distance_to_camera)

        for _dist, crec, rec in visible_need_restore:
            # 保护更近的可见块不被本次恢复顶掉
            exclude = tuple(k for k in protected_keys if self._chunks[k].distance_to_camera <= crec.distance_to_camera) + (crec.key,)
            if crec.cpu_bytes <= 0:
                if self._reload_chunk_from_disk(crec, rec, exclude_keys=exclude):
                    cpu_restored += 1
                else:
                    continue
            if crec.chunk is None or crec.chunk.released:
                continue
            target_lv = (
                self._lod_policy.select_level(crec.world_bounds, frustum.camera_pos)
                if self._budget.lod_enabled
                else 0
            )
            xyz, rgb, intensity = self._get_lod_arrays(crec, target_lv)
            if len(xyz) == 0:
                continue
            needed_gpu = self._estimate_gpu_bytes(xyz, rgb, intensity)
            self._evict_gpu_for_incoming(needed_gpu, exclude_keys=exclude)
            if (
                self._gpu_resident_bytes + needed_gpu > self._budget.max_gpu_resident_bytes
                and self._gpu_resident_bytes > 0
            ):
                # 仅在预算完全被更近的可见块占满时跳过，防止抖动
                continue
            world_mat = rec.transform.to_matrix()
            crec.lod_level = target_lv
            crec.visual_id = self._mount_chunk_visual(crec, rec, xyz, rgb, intensity, world_mat)
            crec.gpu_bytes = needed_gpu
            self._gpu_resident_bytes += needed_gpu
            self._peak_gpu_resident_bytes = max(self._peak_gpu_resident_bytes, self._gpu_resident_bytes)
            self._gpu_restored_chunks += 1
            gpu_restored += 1
            protected_keys.append(crec.key)

        # 第三遍：对已在 GPU 的可见块更新 LOD 与可见性
        for crec in list(self._chunks.values()):
            rec = self._layers.get(crec.layer_id)
            if rec is None or crec.gpu_bytes <= 0 or not (crec.in_frustum and rec.visible):
                continue
            if self._budget.lod_enabled and crec.chunk is not None and not crec.chunk.released:
                target_lv = self._lod_policy.select_level(
                    crec.world_bounds,
                    frustum.camera_pos,
                    current_level=crec.lod_level,
                )
                if target_lv != crec.lod_level:
                    xyz, rgb, intensity = self._get_lod_arrays(crec, target_lv)
                    old_gpu = crec.gpu_bytes
                    new_gpu = self._estimate_gpu_bytes(xyz, rgb, intensity)
                    if canvas is not None and crec.visual_id:
                        entry = canvas.entries.get(crec.visual_id)
                        if entry is not None:
                            colors = _compute_colors_for_chunk(
                                xyz, rgb, intensity, rec.color_mode, rec.solid_color
                            )
                            entry.update_data(pos=xyz, colors=colors, sizes=rec.point_size)
                    self._gpu_resident_bytes = max(0, self._gpu_resident_bytes - old_gpu + new_gpu)
                    if old_gpu > new_gpu:
                        self._gpu_released_bytes += old_gpu - new_gpu
                    crec.gpu_bytes = new_gpu
                    crec.lod_level = target_lv
                    self._peak_gpu_resident_bytes = max(self._peak_gpu_resident_bytes, self._gpu_resident_bytes)
                    lod_switches += 1
            self._apply_entry_visibility(crec)

        evicted = self._enforce_budgets()
        self._recount_visibility()
        self._request_canvas_update()

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        for job in self._jobs.values():
            job.metrics.frame_times_ms.append(elapsed_ms)

        return {
            "visible": self._visible_chunks,
            "culled": self._culled_chunks,
            "lod_switches": lod_switches,
            "evicted": evicted,
            "gpu_restored": gpu_restored,
            "cpu_restored": cpu_restored,
        }

    def _evict_gpu_for_incoming(
        self,
        incoming_bytes: int,
        metrics: Optional[StreamMetrics] = None,
        *,
        exclude_keys: Optional[Sequence[str]] = None,
    ) -> int:
        projected = self._gpu_resident_bytes + incoming_bytes
        if projected <= self._budget.max_gpu_resident_bytes:
            return 0
        plan = plan_gpu_evictions(
            list(self._chunks.values()),
            projected,
            self._budget,
            exclude_keys=exclude_keys,
        )
        evicted = 0
        for item in plan:
            if self._evict_chunk_gpu(item.key):
                evicted += 1
                if metrics is not None:
                    metrics.evicted_chunks += 1
                    metrics.gpu_released_bytes = self._gpu_released_bytes
        return evicted

    def _evict_cpu_for_incoming(
        self,
        incoming_bytes: int,
        *,
        exclude_keys: Optional[Sequence[str]] = None,
    ) -> int:
        projected = self._cpu_resident_bytes + incoming_bytes
        if projected <= self._budget.max_cpu_resident_bytes:
            return 0
        # 优先释放非排除块的 LOD 缓存，再淘汰完整 CPU 块
        excluded = set(exclude_keys) if exclude_keys else set()
        evicted = 0
        for crec in sorted(
            self._chunks.values(),
            key=lambda e: (1 if e.in_frustum and e.layer_visible else 0, e.last_used_seq),
        ):
            if self._cpu_resident_bytes + incoming_bytes <= self._budget.max_cpu_resident_bytes:
                break
            if crec.key in excluded or crec.pinned or crec.lod_cache_bytes <= 0:
                continue
            self._clear_lod_cache(crec)
        if self._cpu_resident_bytes + incoming_bytes > self._budget.max_cpu_resident_bytes:
            plan = plan_cpu_evictions(
                list(self._chunks.values()),
                self._cpu_resident_bytes + incoming_bytes,
                self._budget,
                exclude_keys=exclude_keys,
            )
            for item in plan:
                if self._evict_chunk_cpu(item.key):
                    evicted += 1
        return evicted

    def _enforce_budgets(self) -> int:
        evicted = 0
        if self._gpu_resident_bytes > self._budget.max_gpu_resident_bytes:
            for item in plan_gpu_evictions(list(self._chunks.values()), self._gpu_resident_bytes, self._budget):
                if self._evict_chunk_gpu(item.key):
                    evicted += 1
        if self._cpu_resident_bytes > self._budget.max_cpu_resident_bytes:
            for item in plan_cpu_evictions(list(self._chunks.values()), self._cpu_resident_bytes, self._budget):
                if self._evict_chunk_cpu(item.key):
                    evicted += 1
        return evicted

    def _evict_chunk_gpu(self, ckey: str) -> bool:
        crec = self._chunks.get(ckey)
        if crec is None or crec.gpu_bytes <= 0:
            return False
        canvas = self._get_live_canvas()
        if canvas is not None and crec.visual_id:
            canvas.remove_visual(crec.visual_id)
        freed = crec.gpu_bytes
        crec.visual_id = ""
        crec.gpu_bytes = 0
        self._gpu_resident_bytes = max(0, self._gpu_resident_bytes - freed)
        self._gpu_released_bytes += freed
        self._evicted_chunks += 1
        return True

    def _evict_chunk_cpu(self, ckey: str) -> bool:
        crec = self._chunks.get(ckey)
        if crec is None or (crec.cpu_bytes <= 0 and crec.lod_cache_bytes <= 0):
            return False
        self._clear_lod_cache(crec)
        if crec.cpu_bytes > 0:
            freed = crec.chunk.release() if crec.chunk is not None else crec.cpu_bytes
            crec.cpu_bytes = 0
            self._cpu_resident_bytes = max(0, self._cpu_resident_bytes - freed)
        self._evicted_chunks += 1
        return True

    def _release_chunk_record(self, ckey: str) -> None:
        crec = self._chunks.pop(ckey, None)
        if crec is None:
            return
        if crec.gpu_bytes > 0:
            canvas = self._get_live_canvas()
            if canvas is not None and crec.visual_id:
                canvas.remove_visual(crec.visual_id)
            self._gpu_resident_bytes = max(0, self._gpu_resident_bytes - crec.gpu_bytes)
            self._gpu_released_bytes += crec.gpu_bytes
        self._clear_lod_cache(crec)
        if crec.cpu_bytes > 0:
            freed = crec.chunk.release() if crec.chunk is not None else crec.cpu_bytes
            self._cpu_resident_bytes = max(0, self._cpu_resident_bytes - freed)

    def _remove_layer_internal(self, layer_id: str) -> None:
        rec = self._layers.pop(layer_id, None)
        if rec is None:
            return
        if layer_id in self._layer_order:
            self._layer_order.remove(layer_id)
        for ckey in list(rec.chunk_keys):
            self._release_chunk_record(ckey)
        rec.chunk_keys.clear()
        self._recount_visibility()

    def _mount_chunk_visual(
        self,
        crec: _ResidentChunkRecord,
        rec: _StreamLayerRecord,
        xyz: np.ndarray,
        rgb: Optional[np.ndarray],
        intensity: Optional[np.ndarray],
        world_mat: np.ndarray,
    ) -> str:
        canvas = self._get_live_canvas()
        if canvas is not None:
            vid = canvas._generate_visual_id()
            colors = _compute_colors_for_chunk(xyz, rgb, intensity, rec.color_mode, rec.solid_color)
            symbol = "square" if len(xyz) > 50_000 else "disc"
            entry = MarkersEntry(
                canvas.view,
                vid,
                xyz,
                colors=colors,
                sizes=rec.point_size,
                symbol=symbol,
                transform=world_mat,
            )
            entry.set_visible(crec.in_frustum and crec.layer_visible)
            canvas.add_visual(entry)
            return vid
        self._fallback_vid_counter += 1
        return f"stream_fallback_visual_{self._fallback_vid_counter}"

    def _apply_entry_visibility(self, crec: _ResidentChunkRecord) -> None:
        canvas = self._get_live_canvas()
        if canvas is not None and crec.visual_id:
            canvas.set_visible(crec.visual_id, crec.in_frustum and crec.layer_visible)

    def _recount_visibility(self) -> None:
        vis = 0
        culled = 0
        for crec in self._chunks.values():
            if crec.gpu_bytes <= 0:
                culled += 1
            elif crec.in_frustum and crec.layer_visible:
                vis += 1
            else:
                culled += 1
        self._visible_chunks = vis
        self._culled_chunks = culled

    def _is_view_degraded(self) -> bool:
        return self._scene_view is None or not is_scene_alive(self._scene_view) or bool(self._scene_view.is_degraded)

    def _get_live_canvas(self):
        if self._is_view_degraded():
            return None
        return getattr(self._scene_view, "canvas", None)

    def _request_canvas_update(self) -> None:
        canvas = self._get_live_canvas()
        if canvas is not None and getattr(canvas, "canvas", None) is not None:
            canvas.canvas.update()

    # ==================== 销毁与生命周期 ====================

    def shutdown(self) -> None:
        """非阻塞释放控制器资源（可安全重复调用）；LoadTicket 仍可独立等待文件句柄释放。"""
        if self._destroyed:
            return
        self._upload_timer.stop()
        if self._camera_connected and self._scene_view is not None and is_scene_alive(self._scene_view):
            try:
                self._scene_view.cameraChanged.disconnect(self._on_camera_changed)
            except Exception:
                pass
            self._camera_connected = False

        self.clear_all()
        self._destroyed = True
        self._queue.close()
        executor = self._executor
        self._executor = None
        if executor is not None:
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass


class StreamingSceneView(VispySceneView):
    """
    集成 M15 分块点云流式加载与渲染预算的 VispySceneView 子类。

    完全复用现有 VispySceneView 的全部 M7 行为，零修改 scene_view.py。
    """

    streamStarted = Signal(str, str)
    firstFrameReady = Signal(str, str, float)
    progressChanged = Signal(str, int, int, float)
    streamFinished = Signal(str, str, object)
    streamCancelled = Signal(str, str)
    streamFailed = Signal(str, str, str)
    streamDegraded = Signal(str, str, str)
    loadsDrained = Signal()

    def __init__(
        self,
        parent=None,
        camera_mode: str = "turntable",
        target_up: str = AxisUp.Z_UP.value,
        max_workers: int = 2,
        budget: Optional[RenderBudget] = None,
        stream_workers: int = 1,
        upload_interval_ms: int = 16,
    ):
        super().__init__(parent=parent, camera_mode=camera_mode, target_up=target_up, max_workers=max_workers)
        self.streamController = PointCloudStreamController(
            self,
            parent=self,
            budget=budget,
            max_workers=stream_workers,
            upload_interval_ms=upload_interval_ms,
        )
        self.streamController.streamStarted.connect(self.streamStarted)
        self.streamController.firstFrameReady.connect(self.firstFrameReady)
        self.streamController.progressChanged.connect(self.progressChanged)
        self.streamController.streamFinished.connect(self.streamFinished)
        self.streamController.streamCancelled.connect(self.streamCancelled)
        self.streamController.streamFailed.connect(self.streamFailed)
        self.streamController.streamDegraded.connect(self.streamDegraded)
        # loadsDrained 由基类 VispySceneView._tracker 统一协调（M10 + M15 全部归零后只触发一次）
        self.streamController.streamLayersChanged.connect(self.layersChanged)

    # ==================== 流式加载公开 API ====================

    def load_pointcloud_stream(
        self,
        path: Union[str, Path],
        options: Optional[ReadOptions] = None,
        *,
        budget: Optional[RenderBudget] = None,
        transform: Optional[LayerTransform] = None,
        name: Optional[str] = None,
        fit: bool = False,
        allow_fallback: bool = True,
        include_raw_indices: bool = False,
    ) -> LoadTicket:
        return self.streamController.start_stream(
            path,
            options=options,
            budget=budget,
            transform=transform,
            name=name,
            fit=fit,
            allow_fallback=allow_fallback,
            include_raw_indices=include_raw_indices,
        )

    def cancel_stream(self, job_id: str) -> bool:
        return self.streamController.cancel_stream(job_id)

    def pending_load_count(self) -> int:
        # 基类 _tracker 已统一统计 M10 load_file 与 M15 streamController 全部在途任务
        return super().pending_load_count()

    def set_stream_budget(self, budget: RenderBudget) -> None:
        self.streamController.set_budget(budget)

    def set_lod_enabled(self, enabled: bool) -> None:
        self.streamController.set_lod_enabled(enabled)

    def set_frustum_culling_enabled(self, enabled: bool) -> None:
        self.streamController.set_frustum_culling_enabled(enabled)

    def update_stream_view(self) -> Dict[str, int]:
        return self.streamController.update_view()

    def get_stream_metrics(self, job_id: Optional[str] = None) -> Optional[StreamMetrics]:
        return self.streamController.get_metrics(job_id)

    def get_stream_stats(self) -> Dict[str, Any]:
        return self.streamController.get_stats()

    def flush_stream_pending(self, *, max_batches: Optional[int] = None) -> int:
        return self.streamController.flush_pending(max_batches=max_batches)

    # ==================== 与 M7 图层 API 无缝合并 ====================

    def layers(self) -> List[SceneLayerInfo]:
        return super().layers() + self.streamController.layers()

    def get_layer(self, layer_id: str) -> Optional[SceneLayerInfo]:
        if self.streamController.has_layer(layer_id):
            return self.streamController.get_layer(layer_id)
        return super().get_layer(layer_id)

    def get_layer_bounds(self, layer_id: str) -> Optional[np.ndarray]:
        if self.streamController.has_layer(layer_id):
            return self.streamController.get_layer_bounds(layer_id)
        return super().get_layer_bounds(layer_id)

    def get_scene_bounds(self, *, visible_only: bool = True) -> Optional[np.ndarray]:
        base = super().get_scene_bounds(visible_only=visible_only)
        stream = self.streamController.get_combined_bounds(visible_only=visible_only)
        return _combine_bounds([base, stream])

    def set_layer_visible(self, layer_id: str, visible: bool) -> bool:
        if self.streamController.has_layer(layer_id):
            return self.streamController.set_layer_visible(layer_id, visible)
        return super().set_layer_visible(layer_id, visible)

    def set_layer_transform(self, layer_id: str, transform: LayerTransform) -> bool:
        if self.streamController.has_layer(layer_id):
            return self.streamController.set_layer_transform(layer_id, transform)
        return super().set_layer_transform(layer_id, transform)

    def set_color_mode(
        self,
        layer_id: str,
        mode: Union[ColorMode, str],
        color: Optional[Union[str, Sequence[float]]] = None,
        point_size: Optional[float] = None,
    ) -> bool:
        if self.streamController.has_layer(layer_id):
            return self.streamController.set_color_mode(layer_id, mode, color=color, point_size=point_size)
        return super().set_color_mode(layer_id, mode, color=color, point_size=point_size)

    def set_render_mode(
        self,
        layer_id: str,
        mode: str,
        *,
        color: Optional[Union[str, Sequence[float]]] = None,
        width: Optional[float] = None,
    ) -> bool:
        if self.streamController.has_layer(layer_id):
            raise ValueError("流式点云图层不支持网格线框/实体模式切换")
        return super().set_render_mode(layer_id, mode, color=color, width=width)

    def set_lighting(
        self,
        layer_id: str,
        enabled: bool,
        *,
        shading: Optional[str] = None,
        light_dir: Optional[Sequence[float]] = None,
        ambient: float = 0.28,
    ) -> bool:
        if self.streamController.has_layer(layer_id):
            if enabled:
                raise ValueError("流式点云图层当前不含逐点法线数据，暂不支持法线光照")
            return True
        return super().set_lighting(layer_id, enabled, shading=shading, light_dir=light_dir, ambient=ambient)

    def reset_material(self, layer_id: str) -> bool:
        if self.streamController.has_layer(layer_id):
            return self.streamController.reset_material(layer_id)
        return super().reset_material(layer_id)

    def remove_layer(self, layer_id: str) -> bool:
        if self.streamController.has_layer(layer_id):
            return self.streamController.remove_layer(layer_id)
        return super().remove_layer(layer_id)

    def get_resource_stats(self) -> Dict[str, Any]:
        stats = super().get_resource_stats()
        sstats = self.streamController.get_stats()
        stats["stream_layers"] = sstats["active_layers"]
        stats["stream_chunks"] = sstats["active_chunks"]
        stats["stream_cpu_bytes"] = sstats["cpu_resident_bytes"]
        stats["stream_gpu_bytes"] = sstats["gpu_resident_bytes"]
        stats["stream_gpu_released_bytes"] = sstats["gpu_released_bytes"]
        stats["stream_pending_workers"] = sstats["pending_workers"]
        return stats

    def clear_scene(self) -> None:
        if hasattr(self, "streamController") and self.streamController is not None:
            self.streamController.clear_all()
        super().clear_scene()

    def shutdown(self) -> None:
        if hasattr(self, "streamController") and self.streamController is not None:
            self.streamController.shutdown()
        super().shutdown()
