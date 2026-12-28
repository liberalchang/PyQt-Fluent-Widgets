# coding:utf-8
"""
多格式三维场景视图控件 VispySceneView

在现有 VispyWidget3D（单一画布）之上提供：
- 独立 layer_id 与多子网格（GLB）visual_id 成组管理
- 异步文件加载（job_id）、取消、清空代际隔离、批量部分失败保留
- 源坐标/目标轴/实例位姿解耦，避免重复旋转
- 逐层缓存世界包围盒（图片按变换后四角）
- 临时着色模式覆盖与原始材质/贴图无损恢复
- 相机状态同步、资源计数与销毁清理
- Vispy 不可用时优雅降级，API 与状态模型保持一致
"""

from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
import math
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QLabel

try:
    import shiboken6
except ImportError:  # pragma: no cover
    shiboken6 = None

from ...common.config import isDarkThemeMode
from ...common.design_tokens import SemanticColor, colorToQss, designTokens, semanticColor
from ..widgets.table_view import _resolve_effective_material, _subscribe_surface
from .scene_assets import (
    AssetFormat,
    AxisUp,
    ColorMode,
    ImagePlaneData,
    LayerTransform,
    MeshData,
    PointCloudData,
    ReadOptions,
    SceneAsset,
    SceneError,
    SubMeshData,
    YUP_TO_ZUP_MATRIX,
    ZUP_TO_YUP_MATRIX,
    _combine_bounds,
    read_asset,
    transform_aabb,
    transform_points,
)
from .vispy_visuals import ImagePlane3DEntry, MarkersEntry, MeshEntry
from .vispy_widget import VISPY_AVAILABLE, VispyWidget3D


def is_scene_alive(obj: Any) -> bool:
    """判断 Qt 场景/控件对象底层 C++ 实例是否仍然有效"""
    if obj is None:
        return False
    if shiboken6 is not None and isinstance(obj, QObject):
        try:
            return bool(shiboken6.isValid(obj))
        except Exception:
            return False
    return not bool(getattr(obj, "_destroyed_flag", False))


class LayerStatus(Enum):
    """图层运行状态"""

    LOADING = "loading"
    READY = "ready"
    WARNING = "warning"
    ERROR = "error"
    DEGRADED = "degraded"


@dataclass
class CameraState:
    """统一相机状态快照（与 Vispy 画布解耦，可在离屏/降级模式同步）"""

    center: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    distance: float = 100.0
    elevation: float = 30.0
    azimuth: float = 45.0
    fov: float = 45.0
    view_mode: str = "free"
    scale_factor: float = 1.0

    def copy(self) -> "CameraState":
        return CameraState(
            center=(float(self.center[0]), float(self.center[1]), float(self.center[2])),
            distance=float(self.distance),
            elevation=float(self.elevation),
            azimuth=float(self.azimuth),
            fov=float(self.fov),
            view_mode=str(self.view_mode),
            scale_factor=float(self.scale_factor),
        )


_VIEW_PRESETS: Dict[str, Tuple[float, float]] = {
    "top": (90.0, 0.0),
    "bottom": (-90.0, 0.0),
    "front": (0.0, 0.0),
    "back": (0.0, 180.0),
    "side": (0.0, 90.0),
    "right": (0.0, 90.0),
    "left": (0.0, -90.0),
    "free": (30.0, 45.0),
}


@dataclass
class SceneLayerInfo:
    """对外只读图层信息快照"""

    layer_id: str
    name: str
    source: str
    asset_format: Optional[AssetFormat]
    visual_ids: List[str]
    visible: bool
    status: LayerStatus
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = None
    source_up: str = AxisUp.UNKNOWN.value
    target_up: str = AxisUp.Z_UP.value
    axis_converted: bool = False
    transform: LayerTransform = field(default_factory=LayerTransform)
    color_mode: ColorMode = ColorMode.ORIGINAL
    solid_color: Tuple[float, float, float, float] = (0.2, 0.6, 0.95, 1.0)
    point_size: float = 3.0
    local_bounds: Optional[np.ndarray] = None
    world_bounds: Optional[np.ndarray] = None
    available_color_modes: List[ColorMode] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    is_degraded: bool = False
    render_backend: str = "fallback"
    render_mode: str = "solid"
    lighting_enabled: bool = False
    shading_mode: str = "smooth"


@dataclass
class _SceneLayerRecord:
    layer_id: str
    name: str
    source: str
    asset: SceneAsset
    visual_ids: List[str]
    texture_count: int
    visible: bool
    status: LayerStatus
    warnings: List[str]
    error: Optional[str]
    source_up: str
    target_up: str
    axis_converted: bool
    axis_matrix: np.ndarray
    transform: LayerTransform
    color_mode: ColorMode
    solid_color: Tuple[float, float, float, float]
    point_size: float
    local_bounds: Optional[np.ndarray]
    world_bounds: Optional[np.ndarray]
    material_snapshot: Dict[str, Any]
    is_degraded: bool
    render_backend: str
    active_display_colors: Optional[Any] = None
    render_mode: str = "solid"
    lighting_enabled: bool = False
    shading_mode: str = "smooth"
    light_dir: Tuple[float, float, float] = (10.0, 5.0, -5.0)
    wireframe_color: Tuple[float, float, float, float] = (0.12, 0.14, 0.18, 1.0)
    wireframe_width: float = 1.0

    def to_info(self) -> SceneLayerInfo:
        return SceneLayerInfo(
            layer_id=self.layer_id,
            name=self.name,
            source=self.source,
            asset_format=self.asset.asset_format,
            visual_ids=list(self.visual_ids),
            visible=self.visible,
            status=self.status,
            warnings=list(self.warnings),
            error=self.error,
            source_up=self.source_up,
            target_up=self.target_up,
            axis_converted=self.axis_converted,
            transform=self.transform.copy(),
            color_mode=self.color_mode,
            solid_color=self.solid_color,
            point_size=self.point_size,
            local_bounds=self.local_bounds.copy() if self.local_bounds is not None else None,
            world_bounds=self.world_bounds.copy() if self.world_bounds is not None else None,
            available_color_modes=self.asset.available_color_modes(),
            metadata=dict(self.asset.metadata),
            is_degraded=self.is_degraded,
            render_backend=self.render_backend,
            render_mode=self.render_mode,
            lighting_enabled=self.lighting_enabled,
            shading_mode=self.shading_mode,
        )


class LoadJobState(Enum):
    """后台文件读取任务生命周期状态（独立于场景展示结果）"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


_MAX_RETAINED_HANDLES = 512


def _normalize_source_key(source: Union[str, Path]) -> str:
    """规范化路径键，用于同一文件的并发重入匹配（保留原始 source 字符串）"""
    try:
        raw = os.fspath(source)
        return os.path.normcase(os.path.abspath(raw))
    except (OSError, TypeError, ValueError):
        return str(source)


@dataclass
class _LoadJob:
    job_id: str
    source: str
    source_key: str
    generation: int
    options: ReadOptions
    transform: Optional[LayerTransform]
    name: Optional[str]
    fit: bool
    lock: threading.Lock = field(default_factory=threading.Lock)
    done_event: threading.Event = field(default_factory=threading.Event)
    state: LoadJobState = LoadJobState.PENDING
    cancelled: bool = False
    cancel_emitted: bool = False
    released: bool = False
    released_at: Optional[float] = None
    error_reason: Optional[str] = None
    future: Optional[Future] = None
    outcome: Optional[Tuple[LoadJobState, Any, Any]] = None


class LoadTaskHandle:
    """任务级完成凭据：独立于控件生命周期存活，关闭或销毁后仍可安全查询与等待"""

    def __init__(self, job: _LoadJob):
        self._job = job

    @property
    def job_id(self) -> str:
        return self._job.job_id

    @property
    def source(self) -> str:
        return self._job.source

    @property
    def generation(self) -> int:
        return self._job.generation

    @property
    def state(self) -> LoadJobState:
        with self._job.lock:
            return self._job.state

    @property
    def cancel_requested(self) -> bool:
        with self._job.lock:
            return self._job.cancelled

    @property
    def is_done(self) -> bool:
        return self._job.done_event.is_set()

    @property
    def is_released(self) -> bool:
        with self._job.lock:
            return self._job.released

    @property
    def released_at(self) -> Optional[float]:
        with self._job.lock:
            return self._job.released_at

    @property
    def error_reason(self) -> Optional[str]:
        with self._job.lock:
            return self._job.error_reason

    def wait(self, timeout: Optional[float] = None) -> bool:
        """等待后台读取器退出并标记资源已释放；不泵送 Qt 事件，可跨线程及销毁后调用"""
        return self._job.done_event.wait(timeout=timeout)

    def snapshot(self) -> Dict[str, Any]:
        """返回用于日志与故障诊断的任务状态快照"""
        with self._job.lock:
            return {
                "job_id": self._job.job_id,
                "source": self._job.source,
                "generation": self._job.generation,
                "state": self._job.state.value,
                "cancel_requested": self._job.cancelled,
                "released": self._job.released,
                "released_at": self._job.released_at,
                "error_reason": self._job.error_reason,
            }

    def __repr__(self) -> str:
        snap = self.snapshot()
        return (
            f"LoadTaskHandle(job_id={snap['job_id']!r}, state={snap['state']!r}, "
            f"generation={snap['generation']}, released={snap['released']})"
        )


class _LoadTracker:
    """线程安全的在途任务跟踪器：不持有控件强引用，可独立存活至最后一个任务退出"""

    def __init__(self, executor: ThreadPoolExecutor, max_recent_handles: int = _MAX_RETAINED_HANDLES):
        self._lock = threading.Lock()
        self._accepting = True
        self._executor: Optional[ThreadPoolExecutor] = executor
        self._max_recent_handles = max(0, int(max_recent_handles))
        self._inflight: Dict[str, _LoadJob] = {}
        self._inflight_handles: Dict[str, LoadTaskHandle] = {}
        self._external_handles: Dict[str, Any] = {}
        self._external_source_keys: Dict[str, str] = {}
        self._recent_handles: "OrderedDict[str, LoadTaskHandle]" = OrderedDict()
        self._drain_epoch = 0
        self._last_emitted_drain_epoch = -1

    def is_accepting(self) -> bool:
        with self._lock:
            return self._accepting

    def stop_accepting(self) -> None:
        with self._lock:
            self._accepting = False

    def register(self, job: _LoadJob) -> LoadTaskHandle:
        handle = LoadTaskHandle(job)
        with self._lock:
            self._drain_epoch += 1
            self._inflight[job.job_id] = job
            self._inflight_handles[job.job_id] = handle
        return handle

    def register_external(self, handle: Any) -> None:
        """登记外部在途读取任务（如 M15 分块流式加载）以统一跟踪在途计数与排空状态"""
        jid = str(handle.job_id)
        skey = _normalize_source_key(handle.source)
        with self._lock:
            self._drain_epoch += 1
            self._external_handles[jid] = handle
            self._external_source_keys[jid] = skey

    def finalize_external(self, job_id: str) -> Optional[int]:
        """标记外部读取任务已退出并释放资源；所有在途任务归零时返回 drain_epoch"""
        jid = str(job_id)
        drained_epoch: Optional[int] = None
        with self._lock:
            handle = self._external_handles.pop(jid, None)
            self._external_source_keys.pop(jid, None)
            if handle is not None:
                if self._max_recent_handles > 0:
                    self._recent_handles[jid] = handle
                    self._recent_handles.move_to_end(jid)
                    while len(self._recent_handles) > self._max_recent_handles:
                        self._recent_handles.popitem(last=False)
                if not self._inflight and not self._external_handles:
                    drained_epoch = self._drain_epoch
        return drained_epoch

    def pending_count(self) -> int:
        with self._lock:
            return len(self._inflight) + len(self._external_handles)

    def get_handle(self, job_id: str) -> Optional[LoadTaskHandle]:
        with self._lock:
            handle = self._inflight_handles.get(job_id)
            if handle is not None:
                return handle
            ext = self._external_handles.get(job_id)
            if ext is not None:
                return ext
            return self._recent_handles.get(job_id)

    def get_path_handles(self, path: Union[str, Path]) -> List[LoadTaskHandle]:
        key = _normalize_source_key(path)
        with self._lock:
            res: List[Any] = [
                self._inflight_handles.get(jid) or LoadTaskHandle(job)
                for jid, job in self._inflight.items()
                if job.source_key == key
            ]
            for jid, handle in self._external_handles.items():
                if self._external_source_keys.get(jid) == key:
                    res.append(handle)
            return res

    def get_inflight_handles(self) -> List[LoadTaskHandle]:
        with self._lock:
            res: List[Any] = [
                self._inflight_handles.get(jid) or LoadTaskHandle(job)
                for jid, job in self._inflight.items()
            ]
            res.extend(self._external_handles.values())
            return res

    def finalize_job(
        self,
        job: _LoadJob,
        final_state: LoadJobState,
        error_reason: Optional[str] = None,
    ) -> Optional[int]:
        """幂等地标记任务资源已释放、断开大对象/Future 引用并移入有界历史表；归零时返回 drain_epoch"""
        with job.lock:
            if not job.released:
                job.state = final_state
                job.error_reason = error_reason
                job.released = True
                job.released_at = time.monotonic()
            # 始终断开大载荷/异常回溯与 Future 回调闭包引用，避免句柄或历史表泄漏内存
            job.outcome = None
            job.future = None

        drained_epoch: Optional[int] = None
        with self._lock:
            removed = self._inflight.pop(job.job_id, None)
            handle = self._inflight_handles.pop(job.job_id, None)
            if removed is not None:
                if self._max_recent_handles > 0:
                    self._recent_handles[job.job_id] = handle or LoadTaskHandle(job)
                    self._recent_handles.move_to_end(job.job_id)
                    while len(self._recent_handles) > self._max_recent_handles:
                        self._recent_handles.popitem(last=False)
                if not self._inflight and not self._external_handles:
                    drained_epoch = self._drain_epoch

        job.done_event.set()
        return drained_epoch

    def claim_drained_emission(self, epoch: int) -> bool:
        """GUI 线程发出 loadsDrained 前复核代次、在途计数与去重状态"""
        with self._lock:
            if (
                epoch != self._drain_epoch
                or self._inflight
                or self._external_handles
                or epoch <= self._last_emitted_drain_epoch
            ):
                return False
            self._last_emitted_drain_epoch = epoch
            return True

    def cancel_all_inflight(self) -> None:
        """销毁兜底路径：先收集并标记取消，再在锁外取消 Future"""
        with self._lock:
            jobs = list(self._inflight.values())
        futures: List[Future] = []
        for job in jobs:
            with job.lock:
                job.cancelled = True
                fut = job.future
            if fut is not None:
                futures.append(fut)
        for fut in futures:
            fut.cancel()

    def shutdown_executor(self) -> None:
        """非阻塞关闭线程池（可安全重复调用）"""
        with self._lock:
            self._accepting = False
            executor = self._executor
            self._executor = None
        if executor is not None:
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass


def _run_load_worker(
    job: _LoadJob,
    tracker: _LoadTracker,
    read_asset_fn: Callable[..., SceneAsset],
) -> None:
    """后台读取执行函数：不持有控件引用，确保异常/取消均记录最终结果"""
    asset: Any = None
    error: Any = None
    final_state = LoadJobState.CANCELLED
    try:
        with job.lock:
            if job.cancelled or not tracker.is_accepting():
                final_state = LoadJobState.CANCELLED
                return
            job.state = LoadJobState.RUNNING

        try:
            asset = read_asset_fn(job.source, job.options)
            final_state = LoadJobState.COMPLETED
        except Exception as exc:
            exc.__traceback__ = None
            error = exc
            final_state = LoadJobState.FAILED
    finally:
        with job.lock:
            if job.cancelled:
                final_state = LoadJobState.CANCELLED
                asset = None
                error = None
            job.outcome = (final_state, asset, error)


def _make_done_callback(
    job: _LoadJob,
    tracker: _LoadTracker,
    bridge: "_AsyncResultBridge",
) -> Callable[[Future], None]:
    """统一 Future 完成回调：覆盖正常、异常、排队取消与运行中取消"""

    def _on_done(fut: Future) -> None:
        asset: Any = None
        error: Any = None
        final_state = LoadJobState.CANCELLED
        # 转移 outcome 并立即清空，避免异常/完成路径继续持有大资产或 traceback
        with job.lock:
            outcome = job.outcome
            job.outcome = None

        if fut.cancelled():
            final_state = LoadJobState.CANCELLED
        else:
            exc = fut.exception()
            if exc is not None:
                exc.__traceback__ = None
                error = exc
                final_state = LoadJobState.FAILED
            elif outcome is not None:
                final_state, asset, error = outcome
            else:
                final_state = LoadJobState.CANCELLED
        outcome = None

        with job.lock:
            if job.cancelled:
                final_state = LoadJobState.CANCELLED
                asset = None
                error = None
            skip_result_emit = job.cancel_emitted

        error_payload = (
            _load_error_to_dict(job.job_id, job.source, error)
            if error is not None
            else None
        )
        error_reason = error_payload["reason"] if error_payload is not None else None
        # 立即释放原始异常对象引用，避免经 Qt 队列信号继续滞留异常或回溯栈
        error = None
        drained_epoch = tracker.finalize_job(job, final_state, error_reason=error_reason)

        try:
            if not skip_result_emit:
                bridge.emit_result(job.job_id, job.generation, asset, error_payload)
        finally:
            asset = None
            error_payload = None
        if drained_epoch is not None:
            bridge.emit_drained(drained_epoch)

    return _on_done


def _load_error_to_dict(job_id: str, source: str, error: Any) -> Dict[str, str]:
    """将异常或已归一化错误字典转换为纯字符串字典，避免跨线程传递异常回溯"""
    if isinstance(error, dict):
        err_dict = dict(error)
        err_dict.setdefault("job_id", job_id)
        err_dict.setdefault("source", source)
        err_dict.setdefault("reason", "")
        err_dict.setdefault("hint", "")
        return err_dict
    if isinstance(error, SceneError):
        err_dict = error.to_dict()
        err_dict["job_id"] = job_id
        return err_dict
    return {
        "code": "LOAD_ERROR",
        "source": source,
        "format": "",
        "reason": str(error),
        "hint": "",
        "job_id": job_id,
    }


def _wait_for_handles(handles: Sequence[LoadTaskHandle], timeout: Optional[float]) -> bool:
    """按统一截止时间等待一组任务完成凭据，不阻塞 Qt 事件队列"""
    if not handles:
        return True
    deadline = None if timeout is None else (time.monotonic() + max(0.0, float(timeout)))
    for handle in handles:
        if deadline is None:
            if not handle.wait(None):
                return False
        else:
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                if not handle.is_done:
                    return False
                continue
            if not handle.wait(remaining):
                return False
    return True


def _normalize_rgba(color: Union[str, Sequence[float]]) -> Tuple[float, float, float, float]:
    if isinstance(color, str):
        from PySide6.QtGui import QColor

        qc = QColor(color)
        if not qc.isValid():
            return (0.2, 0.6, 0.95, 1.0)
        return (qc.redF(), qc.greenF(), qc.blueF(), qc.alphaF())
    vals = [float(v) for v in color]
    if len(vals) == 3:
        vals.append(1.0)
    if len(vals) != 4:
        raise ValueError(f"颜色值长度必须为 3 或 4，当前为 {color!r}")
    if any(v > 1.0 for v in vals):
        vals = [v / 255.0 for v in vals]
    return tuple(max(0.0, min(1.0, v)) for v in vals)  # type: ignore[return-value]


def sample_scalar_colormap(t: float) -> Tuple[float, float, float]:
    """按归一化标量 t in [0, 1] 采样伪彩 RGB（与 _scalar_to_colormap 严格一致）"""
    u = max(0.0, min(1.0, float(t)))
    r = max(0.0, min(1.0, 1.5 - abs(4.0 * u - 3.0)))
    g = max(0.0, min(1.0, 1.5 - abs(4.0 * u - 2.0)))
    b = max(0.0, min(1.0, 1.5 - abs(4.0 * u - 1.0)))
    return (r, g, b)


def scalar_to_colormap_with_range(
    values: np.ndarray,
) -> Tuple[np.ndarray, Optional[float], Optional[float]]:
    """简洁的蓝-青-绿-黄-红伪彩色映射，同时返回 (vmin, vmax) 供色阶条同步。"""
    arr = np.asarray(values, dtype=np.float32)
    if arr.size == 0:
        return np.empty((0, 4), dtype=np.float32), None, None
    finite = np.isfinite(arr)
    if not finite.any():
        rgba = np.full((arr.size, 4), 0.5, dtype=np.float32)
        rgba[:, 3] = 1.0
        return rgba, None, None
    v_min = float(np.nanmin(arr))
    v_max = float(np.nanmax(arr))
    span = v_max - v_min
    if not math.isfinite(span) or span < 1e-12:
        t = np.full(arr.shape, 0.5, dtype=np.float32)
    else:
        t = np.clip((arr - v_min) / span, 0.0, 1.0)

    r = np.clip(1.5 - np.abs(4.0 * t - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * t - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * t - 1.0), 0.0, 1.0)
    a = np.ones_like(t, dtype=np.float32)
    return np.column_stack((r, g, b, a)).astype(np.float32), v_min, v_max


def _scalar_to_colormap(values: np.ndarray) -> np.ndarray:
    """简洁的蓝-青-绿-黄-红伪彩色映射（无 matplotlib 依赖）"""
    rgba, _, _ = scalar_to_colormap_with_range(values)
    return rgba


def compute_lambertian_colors(
    base_rgba: np.ndarray,
    normals: np.ndarray,
    light_dir: Sequence[float] = (1.0, 1.0, 1.0),
    ambient: float = 0.28,
) -> np.ndarray:
    """基于法线与方向光的纯 NumPy Lambertian 着色（不修改输入数组）"""
    base = np.asarray(base_rgba, dtype=np.float32)
    norms = np.asarray(normals, dtype=np.float32)
    if base.ndim == 1:
        base = np.tile(base.reshape(1, -1), (len(norms), 1))
    if base.shape[0] != norms.shape[0] or norms.ndim != 2 or norms.shape[1] != 3:
        raise ValueError(f"法线数组形状 {norms.shape} 与颜色数量 {base.shape[0]} 不匹配")
    ld = np.asarray(light_dir, dtype=np.float32)
    ld_len = float(np.linalg.norm(ld))
    if not math.isfinite(ld_len) or ld_len < 1e-8:
        ld = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    else:
        ld = ld / ld_len
    lengths = np.linalg.norm(norms, axis=1, keepdims=True)
    unit_n = np.where(lengths > 1e-8, norms / np.maximum(lengths, 1e-8), 0.0)
    ndotl = np.abs(unit_n @ ld)
    amb = max(0.0, min(1.0, float(ambient)))
    factor = np.clip(amb + (1.0 - amb) * ndotl, 0.0, 1.0).reshape(-1, 1)
    out = base.copy()
    out[:, :3] = np.clip(out[:, :3] * factor, 0.0, 1.0)
    return out.astype(np.float32)


def _snapshot_asset(asset: SceneAsset) -> SceneAsset:
    """浅层隔离并复制可变数组引用，确保外部或临时改色不会污染原始数据"""
    payload = asset.payload
    if isinstance(payload, PointCloudData):
        new_payload = PointCloudData(
            xyz=payload.xyz.copy(),
            rgb=payload.rgb.copy() if payload.rgb is not None else None,
            intensity=payload.intensity.copy() if payload.intensity is not None else None,
            raw_point_count=payload.raw_point_count,
            point_count=payload.point_count,
            sample_step=payload.sample_step,
            bounds=payload.bounds.copy() if payload.bounds is not None else None,
        )
    elif isinstance(payload, MeshData):
        new_subs = []
        for sm in payload.submeshes:
            new_subs.append(
                SubMeshData(
                    name=sm.name,
                    vertices=sm.vertices.copy(),
                    faces=sm.faces.copy(),
                    color=tuple(sm.color),
                    vertex_colors=sm.vertex_colors.copy() if sm.vertex_colors is not None else None,
                    normals=sm.normals.copy() if sm.normals is not None else None,
                    translucent=sm.translucent,
                    render_order=sm.render_order,
                    texture=sm.texture.copy() if sm.texture is not None else None,
                    texcoords=sm.texcoords.copy() if sm.texcoords is not None else None,
                    bounds=sm.bounds.copy() if sm.bounds is not None else None,
                )
            )
        new_payload = MeshData(
            submeshes=new_subs,
            bounds=payload.bounds.copy() if payload.bounds is not None else None,
        )
    elif isinstance(payload, ImagePlaneData):
        new_payload = ImagePlaneData(
            rgba=payload.rgba.copy(),
            width=payload.width,
            height=payload.height,
            has_alpha=payload.has_alpha,
            pixel_scale=payload.pixel_scale,
            plane=payload.plane,
            corners=payload.corners.copy() if payload.corners is not None else None,
            bounds=payload.bounds.copy() if payload.bounds is not None else None,
        )
    else:
        raise TypeError(f"不支持的 SceneAsset payload 类型: {type(payload)!r}")

    return SceneAsset(
        asset_format=asset.asset_format,
        source=asset.source,
        name=asset.name,
        payload=new_payload,
        source_up=asset.source_up,
        current_up=asset.current_up,
        axis_converted=asset.axis_converted,
        unit_hint=asset.unit_hint,
        scale_applied=asset.scale_applied,
        local_bounds=asset.local_bounds.copy() if asset.local_bounds is not None else None,
        warnings=list(asset.warnings),
        metadata=dict(asset.metadata),
    )


def _snapshot_materials(asset: SceneAsset) -> Dict[str, Any]:
    """保存原始材质快照用于 reset_material 无损恢复"""
    payload = asset.payload
    if isinstance(payload, PointCloudData):
        return {
            "kind": "pointcloud",
            "rgb": payload.rgb.copy() if payload.rgb is not None else None,
            "intensity": payload.intensity.copy() if payload.intensity is not None else None,
        }
    if isinstance(payload, MeshData):
        return {
            "kind": "mesh",
            "submeshes": [
                {
                    "color": tuple(sm.color),
                    "vertex_colors": sm.vertex_colors.copy() if sm.vertex_colors is not None else None,
                    "texture": sm.texture.copy() if sm.texture is not None else None,
                    "texcoords": sm.texcoords.copy() if sm.texcoords is not None else None,
                    "translucent": sm.translucent,
                }
                for sm in payload.submeshes
            ],
        }
    if isinstance(payload, ImagePlaneData):
        return {
            "kind": "image",
            "rgba": payload.rgba.copy(),
            "has_alpha": payload.has_alpha,
        }
    return {"kind": "unknown"}


class _AsyncResultBridge(QObject):
    """线程安全结果回传桥，确保所有场景变更与信号在 GUI 线程执行"""

    resultReady = Signal(str, int, object, object)  # job_id, generation, asset, error
    loadsDrained = Signal(int)  # drain_epoch

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._closed = False

    def detach(self) -> None:
        with self._lock:
            self._closed = True

    def emit_result(self, job_id: str, generation: int, asset: Any, error: Any) -> None:
        with self._lock:
            if self._closed or not is_scene_alive(self):
                return
        try:
            self.resultReady.emit(job_id, generation, asset, error)
        except RuntimeError:
            pass

    def emit_drained(self, drain_epoch: int) -> None:
        with self._lock:
            if self._closed or not is_scene_alive(self):
                return
        try:
            self.loadsDrained.emit(int(drain_epoch))
        except RuntimeError:
            pass


class VispySceneView(VispyWidget3D):
    """多格式三维场景视图组件（复用单一 VispyWidget3D 画布）"""

    # 异步任务信号
    loadStarted = Signal(str, str)  # job_id, source
    loadFinished = Signal(str, str)  # job_id, layer_id
    loadFailed = Signal(str, str, str, str)  # job_id, source, reason, hint
    loadCancelled = Signal(str, str)  # job_id, source
    loadDegraded = Signal(str, str, str)  # job_id, source, reason
    loadsDrained = Signal()  # 所有在途读取任务退出并释放资源后触发

    # 图层与状态信号
    layersChanged = Signal()
    layerAdded = Signal(str)
    layerRemoved = Signal(str)
    layerSelectionChanged = Signal(str)
    layerVisibilityChanged = Signal(str, bool)
    cameraChanged = Signal(object)  # CameraState
    measurementChanged = Signal(object)

    def __init__(
        self,
        parent=None,
        camera_mode: str = "turntable",
        target_up: str = AxisUp.Z_UP.value,
        max_workers: int = 2,
    ):
        self._target_up = str(target_up or AxisUp.Z_UP.value)
        self._layers: Dict[str, _SceneLayerRecord] = {}
        self._layer_order: List[str] = []
        self._layer_counter = 0
        self._fallback_visual_counter = 0
        self._selected_layer_id: str = ""
        self._scene_generation = 0
        self._job_counter = 0
        self._active_jobs: Dict[str, _LoadJob] = {}
        self._jobs_lock = threading.Lock()
        self._accepting_loads = True
        self._destroyed_flag = False

        # 资源统计（用于验证连续移除/销毁后无泄漏）
        self._active_visuals = 0
        self._released_visuals = 0
        self._peak_visuals = 0
        self._active_textures = 0
        self._released_textures = 0

        # 错误记录
        self._last_error: Optional[Dict[str, str]] = None
        self._error_history: List[Dict[str, str]] = []

        # 相机状态模型（无 vispy 时也保持一致）
        self._camera_state = CameraState()
        self._suppress_camera_notify = False
        self._fallback_label: Optional[QLabel] = None

        # 异步解码线程池、独立在途跟踪器与线程安全桥
        self._executor: Optional[ThreadPoolExecutor] = ThreadPoolExecutor(
            max_workers=max(1, int(max_workers)),
            thread_name_prefix="vispy-scene-loader",
        )
        self._tracker = _LoadTracker(self._executor)
        self._bridge = _AsyncResultBridge()
        self._bridge.resultReady.connect(self._on_async_result, Qt.QueuedConnection)
        self._bridge.loadsDrained.connect(self._on_loads_drained, Qt.QueuedConnection)

        # 调用父类初始化（仅创建一套画布；无 vispy 时自动降级）
        super().__init__(parent=parent, camera_mode=camera_mode)

        self._render_backend = "vispy" if (VISPY_AVAILABLE and self.canvas is not None) else "fallback"
        self._is_degraded = self._render_backend != "vispy"
        if self._is_degraded:
            self.setAccessibleName("三维场景视图（降级模式，未安装 Vispy）")
            self.setAttribute(Qt.WA_StyledBackground, True)
            labels = self.findChildren(QLabel)
            if labels:
                self._fallback_label = labels[0]
        else:
            self.setAccessibleName("三维场景视图")
            if hasattr(self.canvas, "set_camera_changed_callback"):
                self.canvas.set_camera_changed_callback(self._on_canvas_camera_changed)

        # 订阅设计令牌与顶层材质表面以在浅深/材质切换时不重建控件同步背景
        _subscribe_surface(self, self._on_tokens_changed)
        self.set_theme(isDarkThemeMode())
        self.destroyed.connect(self._make_destroy_hook(self._tracker, self._bridge))

    @staticmethod
    def _make_destroy_hook(tracker: _LoadTracker, bridge: _AsyncResultBridge):
        """销毁钩子不捕获控件强引用，确保窗口先销毁后后台任务仍安全收敛"""

        def _cleanup(*_args):
            bridge.detach()
            tracker.stop_accepting()
            tracker.cancel_all_inflight()
            tracker.shutdown_executor()

        return _cleanup

    # ==================== 属性与查询 ====================

    @property
    def target_up(self) -> str:
        return self._target_up

    @property
    def render_backend(self) -> str:
        return self._render_backend

    @property
    def is_degraded(self) -> bool:
        return self._is_degraded

    @property
    def selected_layer_id(self) -> str:
        return self._selected_layer_id

    @property
    def last_error(self) -> Optional[Dict[str, str]]:
        return dict(self._last_error) if self._last_error else None

    @property
    def error_history(self) -> List[Dict[str, str]]:
        return [dict(e) for e in self._error_history]

    @property
    def camera_state(self) -> CameraState:
        if not self._is_degraded and self.canvas is not None:
            raw = self.canvas.get_camera_state()
            self._camera_state.center = raw["center"]
            self._camera_state.distance = raw["distance"]
            self._camera_state.elevation = raw["elevation"]
            self._camera_state.azimuth = raw["azimuth"]
            self._camera_state.fov = raw["fov"]
            self._camera_state.scale_factor = raw["scale_factor"]
        return self._camera_state.copy()

    def layers(self) -> List[SceneLayerInfo]:
        """按当前顺序返回所有图层信息快照"""
        return [self._layers[lid].to_info() for lid in self._layer_order if lid in self._layers]

    def get_layer(self, layer_id: str) -> Optional[SceneLayerInfo]:
        rec = self._layers.get(layer_id)
        return rec.to_info() if rec is not None else None

    def get_layer_bounds(self, layer_id: str) -> Optional[np.ndarray]:
        rec = self._layers.get(layer_id)
        if rec is None or rec.world_bounds is None:
            return None
        return rec.world_bounds.copy()

    def get_scene_bounds(self, *, visible_only: bool = True) -> Optional[np.ndarray]:
        bounds_list = []
        for lid in self._layer_order:
            rec = self._layers.get(lid)
            if rec is None:
                continue
            if visible_only and not rec.visible:
                continue
            if rec.world_bounds is not None:
                bounds_list.append(rec.world_bounds)
        return _combine_bounds(bounds_list)

    def pending_load_count(self) -> int:
        """返回尚未完全退出并释放资源的后台读取任务数（含已取消但仍在运行的任务）"""
        return self._tracker.pending_count()

    def get_load_handle(self, job_id: str) -> Optional[LoadTaskHandle]:
        """获取指定任务的完成凭据（关闭后仍可安全查询与等待）"""
        return self._tracker.get_handle(job_id)

    def get_path_load_handles(self, path: Union[str, Path]) -> List[LoadTaskHandle]:
        """获取指定路径当前所有在途任务的完成凭据（支持同一文件并发重入）"""
        return self._tracker.get_path_handles(path)

    def wait_for_path(self, path: Union[str, Path], timeout: Optional[float] = None) -> bool:
        """等待指定路径的所有在途读取任务退出并释放句柄（仅等待后台 Event，不泵送 Qt 事件）"""
        deadline = None if timeout is None else (time.monotonic() + max(0.0, float(timeout)))
        while True:
            handles = self._tracker.get_path_handles(path)
            if not handles:
                return True
            if deadline is None:
                if not _wait_for_handles(handles, None):
                    return False
            else:
                remaining = deadline - time.monotonic()
                if remaining <= 0.0:
                    return False
                if not _wait_for_handles(handles, remaining):
                    return False

    def wait_for_loads(self, timeout: Optional[float] = None) -> bool:
        """等待全部在途读取任务退出并释放句柄（仅等待后台 Event，不泵送 Qt 事件）"""
        deadline = None if timeout is None else (time.monotonic() + max(0.0, float(timeout)))
        while True:
            handles = self._tracker.get_inflight_handles()
            if not handles:
                return True
            if deadline is None:
                if not _wait_for_handles(handles, None):
                    return False
            else:
                remaining = deadline - time.monotonic()
                if remaining <= 0.0:
                    return False
                if not _wait_for_handles(handles, remaining):
                    return False

    def get_resource_stats(self) -> Dict[str, int]:
        with self._jobs_lock:
            active_jobs = len(self._active_jobs)
        return {
            "active_layers": len(self._layers),
            "active_visuals": self._active_visuals,
            "released_visuals": self._released_visuals,
            "peak_visuals": self._peak_visuals,
            "active_textures": self._active_textures,
            "released_textures": self._released_textures,
            "active_jobs": active_jobs,
            "pending_loads": self._tracker.pending_count(),
            "canvas_entries": len(self.canvas.entries) if self.canvas is not None else 0,
        }

    # ==================== 异步与同步加载 ====================

    def _next_job_id(self) -> str:
        with self._jobs_lock:
            self._job_counter += 1
            return f"job_{self._job_counter}"

    def _next_layer_id(self) -> str:
        self._layer_counter += 1
        return f"layer_{self._layer_counter}"

    def _alloc_fallback_visual_id(self) -> str:
        self._fallback_visual_counter += 1
        return f"fallback_visual_{self._fallback_visual_counter}"

    def _record_load_error(self, job_id: str, source: str, error: Any) -> Dict[str, str]:
        err_dict = _load_error_to_dict(job_id, source, error)
        self._last_error = err_dict
        self._error_history.append(err_dict)
        return err_dict

    def load_file(
        self,
        path: Union[str, Path],
        options: Optional[ReadOptions] = None,
        *,
        transform: Optional[LayerTransform] = None,
        name: Optional[str] = None,
        fit: bool = False,
    ) -> str:
        """异步加载单个文件，立即返回 job_id（先登记后提交，保证同步取消/关闭安全）"""
        if self._destroyed_flag or not self._accepting_loads or not self._tracker.is_accepting():
            raise RuntimeError("VispySceneView 已销毁，无法提交加载任务")

        src = str(path)
        source_key = _normalize_source_key(src)
        opts = options or ReadOptions()
        job_id = self._next_job_id()
        job = _LoadJob(
            job_id=job_id,
            source=src,
            source_key=source_key,
            generation=self._scene_generation,
            options=opts,
            transform=transform.copy() if transform is not None else None,
            name=name,
            fit=bool(fit),
        )

        # 先登记到界面活跃表和独立在途跟踪器，再发出 loadStarted 与提交线程池
        self._tracker.register(job)
        with self._jobs_lock:
            self._active_jobs[job_id] = job

        self.loadStarted.emit(job_id, src)

        # 处理 loadStarted 回调中同步调用 cancel_load / clear_scene / shutdown 的情况
        with job.lock:
            aborted = job.cancelled or not self._accepting_loads or not self._tracker.is_accepting()
            if aborted:
                job.cancelled = True
                should_emit_cancel = not job.cancel_emitted
                job.cancel_emitted = True
            else:
                should_emit_cancel = False

        if aborted:
            with self._jobs_lock:
                self._active_jobs.pop(job_id, None)
            drained_epoch = self._tracker.finalize_job(job, LoadJobState.CANCELLED)
            if should_emit_cancel and not self._destroyed_flag and is_scene_alive(self):
                self.loadCancelled.emit(job_id, src)
            if drained_epoch is not None:
                self._bridge.emit_drained(drained_epoch)
            return job_id

        executor = self._executor
        if executor is None:
            with self._jobs_lock:
                self._active_jobs.pop(job_id, None)
            with job.lock:
                already_cancelled = job.cancelled
                should_emit_cancel = already_cancelled and not job.cancel_emitted
                if should_emit_cancel:
                    job.cancel_emitted = True
            final_state = LoadJobState.CANCELLED if already_cancelled else LoadJobState.FAILED
            err_msg = None if already_cancelled else "异步加载线程池不可用"
            drained_epoch = self._tracker.finalize_job(job, final_state, error_reason=err_msg)
            if should_emit_cancel and not self._destroyed_flag and is_scene_alive(self):
                self.loadCancelled.emit(job_id, src)
            elif not already_cancelled and not self._destroyed_flag and is_scene_alive(self):
                err_dict = self._record_load_error(job_id, src, RuntimeError(err_msg))
                self.loadFailed.emit(job_id, err_dict["source"], err_dict["reason"], err_dict["hint"])
            if drained_epoch is not None:
                self._bridge.emit_drained(drained_epoch)
            return job_id

        # 保留模块级 read_asset patch 点，在提交瞬间绑定函数引用
        read_asset_fn = read_asset
        try:
            future = executor.submit(_run_load_worker, job, self._tracker, read_asset_fn)
        except Exception as exc:
            with self._jobs_lock:
                self._active_jobs.pop(job_id, None)
            with job.lock:
                already_cancelled = job.cancelled
                should_emit_cancel = already_cancelled and not job.cancel_emitted
                if should_emit_cancel:
                    job.cancel_emitted = True
            final_state = LoadJobState.CANCELLED if already_cancelled else LoadJobState.FAILED
            drained_epoch = self._tracker.finalize_job(
                job,
                final_state,
                error_reason=None if already_cancelled else str(exc),
            )
            if should_emit_cancel and not self._destroyed_flag and is_scene_alive(self):
                self.loadCancelled.emit(job_id, src)
            elif not already_cancelled and is_scene_alive(self):
                err_dict = self._record_load_error(job_id, src, exc)
                self.loadFailed.emit(job_id, err_dict["source"], err_dict["reason"], err_dict["hint"])
            if drained_epoch is not None:
                self._bridge.emit_drained(drained_epoch)
            raise

        with job.lock:
            job.future = future
            cancel_now = job.cancelled
        if cancel_now:
            future.cancel()
        future.add_done_callback(_make_done_callback(job, self._tracker, self._bridge))
        return job_id

    def load_files(
        self,
        paths: Sequence[Union[str, Path]],
        options: Optional[ReadOptions] = None,
        *,
        fit: bool = False,
    ) -> List[str]:
        """批量异步加载文件；单文件失败不影响已成功图层"""
        job_ids: List[str] = []
        for idx, p in enumerate(paths):
            jid = self.load_file(p, options=options, fit=(fit and idx == len(paths) - 1))
            job_ids.append(jid)
        return job_ids

    def cancel_load(self, job_id: str) -> bool:
        """取消指定加载任务；立即拒绝后续场景更新，但后台句柄释放由完成凭据与在途计数为准"""
        with self._jobs_lock:
            job = self._active_jobs.pop(job_id, None)
        if job is None:
            return False

        with job.lock:
            job.cancelled = True
            should_emit = not job.cancel_emitted
            job.cancel_emitted = True
            future = job.future
            source = job.source

        if future is not None:
            future.cancel()
        if should_emit and not self._destroyed_flag and is_scene_alive(self):
            self.loadCancelled.emit(job_id, source)
        return True

    def _on_loads_drained(self, drain_epoch: int) -> None:
        if not is_scene_alive(self):
            return
        if self._tracker.claim_drained_emission(drain_epoch):
            self.loadsDrained.emit()

    def _on_async_result(self, job_id: str, generation: int, asset: Any, error: Any) -> None:
        if self._destroyed_flag or not is_scene_alive(self):
            return

        with self._jobs_lock:
            job = self._active_jobs.pop(job_id, None)

        if job is None:
            return

        with job.lock:
            is_cancelled = job.cancelled
            should_emit_cancel = not job.cancel_emitted
            if is_cancelled or generation != self._scene_generation or (error is None and asset is None):
                job.cancel_emitted = True

        if is_cancelled or generation != self._scene_generation or (error is None and asset is None):
            if should_emit_cancel:
                self.loadCancelled.emit(job_id, job.source)
            return

        if error is not None:
            err_dict = self._record_load_error(job_id, job.source, error)
            self.loadFailed.emit(
                job_id,
                err_dict["source"],
                err_dict["reason"],
                err_dict["hint"],
            )
            return

        layer_id = self.add_asset(
            asset,
            transform=job.transform,
            name=job.name,
            fit=job.fit,
        )
        self.loadFinished.emit(job_id, layer_id)
        if self._is_degraded:
            self.loadDegraded.emit(
                job_id,
                job.source,
                "当前环境未安装 Vispy，已以状态模型降级模式挂载图层",
            )

    # ==================== 坐标轴与包围盒计算 ====================

    def _compute_axis_matrix(self, asset: SceneAsset) -> Tuple[np.ndarray, bool]:
        """避免重复旋转：仅当当前朝向与 target_up 不同且尚未转换时施加一次轴向矩阵"""
        current = asset.current_up or asset.source_up or AxisUp.UNKNOWN.value
        target = self._target_up
        if current == AxisUp.Y_UP.value and target == AxisUp.Z_UP.value:
            return YUP_TO_ZUP_MATRIX.copy(), True
        if current == AxisUp.Z_UP.value and target == AxisUp.Y_UP.value:
            return ZUP_TO_YUP_MATRIX.copy(), True
        return np.eye(4, dtype=np.float64), bool(asset.axis_converted)

    def _compute_world_bounds(
        self,
        asset: SceneAsset,
        world_matrix: np.ndarray,
    ) -> Optional[np.ndarray]:
        payload = asset.payload
        if isinstance(payload, ImagePlaneData) and payload.corners is not None:
            world_corners = transform_points(payload.corners, world_matrix)
            finite = np.isfinite(world_corners).all(axis=1)
            if not finite.any():
                return None
            valid = world_corners[finite]
            return np.vstack([valid.min(axis=0), valid.max(axis=0)])
        return transform_aabb(asset.local_bounds, world_matrix)

    # ==================== 图层挂载与管理 ====================

    def add_asset(
        self,
        asset: SceneAsset,
        transform: Optional[LayerTransform] = None,
        *,
        name: Optional[str] = None,
        visible: bool = True,
        fit: bool = False,
    ) -> str:
        """将内存中的 SceneAsset 挂载为独立图层，返回 layer_id"""
        if self._destroyed_flag:
            raise RuntimeError("VispySceneView 已销毁，无法添加图层")

        snap = _snapshot_asset(asset)
        mat_snapshot = _snapshot_materials(snap)
        layer_id = self._next_layer_id()
        layer_name = name or snap.name or layer_id
        xform = transform.copy() if transform is not None else LayerTransform()
        axis_mat, converted = self._compute_axis_matrix(snap)
        world_mat = xform.to_matrix() @ axis_mat
        world_bounds = self._compute_world_bounds(snap, world_mat)

        visual_ids: List[str] = []
        texture_count = 0
        payload = snap.payload

        if isinstance(payload, PointCloudData):
            colors, s_field, s_range = self._initial_pointcloud_colors_with_meta(payload)
            if s_field is not None and s_range is not None:
                snap.metadata["scalar_field"] = s_field
                snap.metadata["scalar_range"] = s_range
                snap.metadata["colormap"] = "jet_simple"
            if not self._is_degraded and self.canvas is not None:
                vid = self.canvas._generate_visual_id()
                entry = MarkersEntry(
                    self.canvas.view,
                    vid,
                    payload.xyz,
                    colors=colors,
                    sizes=3.0,
                    symbol="disc",
                    transform=world_mat,
                )
                entry.set_visible(visible)
                self.canvas.add_visual(entry)
            else:
                vid = self._alloc_fallback_visual_id()
            visual_ids.append(vid)
        elif isinstance(payload, MeshData):
            for sm in payload.submeshes:
                has_tex = sm.texture is not None and sm.texcoords is not None
                if has_tex:
                    texture_count += 1
                if not self._is_degraded and self.canvas is not None:
                    vid = self.canvas._generate_visual_id()
                    entry = MeshEntry(
                        self.canvas.view,
                        vid,
                        sm.vertices,
                        sm.faces,
                        color=sm.color,
                        shading="smooth",
                        vertex_colors=sm.vertex_colors,
                        texture=sm.texture if has_tex else None,
                        texcoords=sm.texcoords if has_tex else None,
                        translucent=sm.translucent,
                        render_order=sm.render_order,
                        transform=world_mat,
                    )
                    entry.set_visible(visible)
                    self.canvas.add_visual(entry)
                else:
                    vid = self._alloc_fallback_visual_id()
                visual_ids.append(vid)
        elif isinstance(payload, ImagePlaneData):
            texture_count = 1
            if not self._is_degraded and self.canvas is not None:
                vid = self.canvas._generate_visual_id()
                entry = ImagePlane3DEntry(
                    self.canvas.view,
                    vid,
                    payload.rgba,
                    payload.corners,
                    has_alpha=payload.has_alpha,
                    transform=world_mat,
                )
                entry.set_visible(visible)
                self.canvas.add_visual(entry)
            else:
                vid = self._alloc_fallback_visual_id()
            visual_ids.append(vid)

        self._active_visuals += len(visual_ids)
        self._peak_visuals = max(self._peak_visuals, self._active_visuals)
        self._active_textures += texture_count

        warnings = list(snap.warnings)
        if self._is_degraded:
            status = LayerStatus.DEGRADED
        elif warnings:
            status = LayerStatus.WARNING
        else:
            status = LayerStatus.READY

        rec = _SceneLayerRecord(
            layer_id=layer_id,
            name=layer_name,
            source=snap.source,
            asset=snap,
            visual_ids=visual_ids,
            texture_count=texture_count,
            visible=bool(visible),
            status=status,
            warnings=warnings,
            error=None,
            source_up=snap.source_up,
            target_up=self._target_up,
            axis_converted=converted,
            axis_matrix=axis_mat,
            transform=xform,
            color_mode=ColorMode.ORIGINAL,
            solid_color=(0.2, 0.6, 0.95, 1.0),
            point_size=3.0,
            local_bounds=snap.local_bounds.copy() if snap.local_bounds is not None else None,
            world_bounds=world_bounds,
            material_snapshot=mat_snapshot,
            is_degraded=self._is_degraded,
            render_backend=self._render_backend,
        )
        self._layers[layer_id] = rec
        self._layer_order.append(layer_id)

        if not self._selected_layer_id:
            self._selected_layer_id = layer_id
            self.layerSelectionChanged.emit(layer_id)

        if fit:
            self.fit_visible()
        elif not self._is_degraded and self.canvas is not None and self.canvas.canvas:
            self.canvas.canvas.update()

        self.layerAdded.emit(layer_id)
        self.layersChanged.emit()
        return layer_id

    def _initial_pointcloud_colors_with_meta(
        self, payload: PointCloudData
    ) -> Tuple[Any, Optional[str], Optional[Tuple[float, float]]]:
        if payload.rgb is not None:
            alpha = np.ones((len(payload.rgb), 1), dtype=np.float32)
            return np.hstack((payload.rgb, alpha)).astype(np.float32), None, None
        if payload.intensity is not None:
            colors, vmin, vmax = scalar_to_colormap_with_range(payload.intensity)
            srange = (vmin, vmax) if (vmin is not None and vmax is not None) else None
            return colors, "intensity", srange
        colors, vmin, vmax = scalar_to_colormap_with_range(payload.xyz[:, 2])
        srange = (vmin, vmax) if (vmin is not None and vmax is not None) else None
        return colors, "height", srange

    def _initial_pointcloud_colors(self, payload: PointCloudData) -> Any:
        colors, _, _ = self._initial_pointcloud_colors_with_meta(payload)
        return colors

    def set_layer_visible(self, layer_id: str, visible: bool) -> bool:
        if self._destroyed_flag or not is_scene_alive(self):
            return False
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        vis = bool(visible)
        rec.visible = vis
        if not self._is_degraded and self.canvas is not None:
            for vid in rec.visual_ids:
                self.canvas.set_visible(vid, vis)
        self.layerVisibilityChanged.emit(layer_id, vis)
        self.layersChanged.emit()
        return True

    def set_layer_transform(self, layer_id: str, transform: LayerTransform) -> bool:
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        rec.transform = transform.copy()
        world_mat = rec.transform.to_matrix() @ rec.axis_matrix
        rec.world_bounds = self._compute_world_bounds(rec.asset, world_mat)

        if not self._is_degraded and self.canvas is not None:
            for vid in rec.visual_ids:
                entry = self.canvas.entries.get(vid)
                if entry is not None and hasattr(entry, "set_transform"):
                    entry.set_transform(world_mat)
            if self.canvas.canvas:
                self.canvas.canvas.update()

        self.layersChanged.emit()
        return True

    def select_layer(self, layer_id: str) -> bool:
        if layer_id == "":
            if self._selected_layer_id != "":
                self._selected_layer_id = ""
                self.layerSelectionChanged.emit("")
            return True
        if layer_id not in self._layers:
            return False
        if self._selected_layer_id != layer_id:
            self._selected_layer_id = layer_id
            self.layerSelectionChanged.emit(layer_id)
        return True

    def move_layer(self, layer_id: str, delta: int) -> bool:
        """上移（delta < 0）或下移（delta > 0）图层顺序"""
        if layer_id not in self._layer_order:
            return False
        idx = self._layer_order.index(layer_id)
        new_idx = max(0, min(len(self._layer_order) - 1, idx + int(delta)))
        if new_idx == idx:
            return False
        self._layer_order.pop(idx)
        self._layer_order.insert(new_idx, layer_id)
        self.layersChanged.emit()
        return True

    def reorder_layers(self, ordered_layer_ids: Sequence[str]) -> bool:
        """按给定顺序重排图层（自动去重保序，忽略未知 ID，未列出的现有图层保留在末尾）"""
        seen = set()
        valid: List[str] = []
        for lid in ordered_layer_ids:
            if lid in self._layers and lid not in seen:
                seen.add(lid)
                valid.append(lid)
        remaining = [lid for lid in self._layer_order if lid not in seen]
        new_order = valid + remaining
        if new_order == self._layer_order:
            return False
        self._layer_order = new_order
        self.layersChanged.emit()
        return True

    # ==================== 着色覆盖与材质恢复 ====================

    def set_color_mode(
        self,
        layer_id: str,
        mode: Union[ColorMode, str],
        color: Optional[Union[str, Sequence[float]]] = None,
        point_size: Optional[float] = None,
    ) -> bool:
        """临时覆盖图层着色模式或点大小，不破坏原始颜色/贴图"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False

        cm = mode if isinstance(mode, ColorMode) else ColorMode(str(mode).lower())
        supported = rec.asset.available_color_modes()
        if cm not in supported:
            raise ValueError(
                f"图层 {rec.name} 不支持着色模式 {cm.value}，可用模式: {[m.value for m in supported]}"
            )

        if color is not None:
            rec.solid_color = _normalize_rgba(color)
        if point_size is not None:
            rec.point_size = max(0.5, float(point_size))

        rec.color_mode = cm
        payload = rec.asset.payload

        if isinstance(payload, PointCloudData):
            s_field: Optional[str] = None
            s_range: Optional[Tuple[float, float]] = None
            if cm == ColorMode.ORIGINAL:
                disp, s_field, s_range = self._initial_pointcloud_colors_with_meta(payload)
            elif cm == ColorMode.SOLID:
                disp = np.tile(np.array(rec.solid_color, dtype=np.float32), (len(payload.xyz), 1))
            elif cm == ColorMode.HEIGHT:
                disp, vmin, vmax = scalar_to_colormap_with_range(payload.xyz[:, 2])
                s_field = "height"
                s_range = (vmin, vmax) if (vmin is not None and vmax is not None) else None
            elif cm == ColorMode.RGB and rec.material_snapshot.get("rgb") is not None:
                rgb = rec.material_snapshot["rgb"]
                alpha = np.ones((len(rgb), 1), dtype=np.float32)
                disp = np.hstack((rgb, alpha)).astype(np.float32)
            elif cm == ColorMode.INTENSITY and rec.material_snapshot.get("intensity") is not None:
                disp, vmin, vmax = scalar_to_colormap_with_range(rec.material_snapshot["intensity"])
                s_field = "intensity"
                s_range = (vmin, vmax) if (vmin is not None and vmax is not None) else None
            else:
                disp, s_field, s_range = self._initial_pointcloud_colors_with_meta(payload)

            if s_field is not None and s_range is not None:
                rec.asset.metadata["scalar_field"] = s_field
                rec.asset.metadata["scalar_range"] = s_range
                rec.asset.metadata["colormap"] = "jet_simple"
            else:
                rec.asset.metadata.pop("scalar_field", None)
                rec.asset.metadata.pop("scalar_range", None)

            if rec.lighting_enabled and rec.asset.metadata.get("normals") is not None:
                disp = compute_lambertian_colors(disp, rec.asset.metadata["normals"], rec.light_dir)

            rec.active_display_colors = disp
            if not self._is_degraded and self.canvas is not None and rec.visual_ids:
                entry = self.canvas.entries.get(rec.visual_ids[0])
                if entry is not None:
                    entry.update_data(colors=disp, sizes=rec.point_size)
        elif isinstance(payload, MeshData):
            orig_subs = rec.material_snapshot["submeshes"]
            display_list = []
            mesh_vmin: Optional[float] = None
            mesh_vmax: Optional[float] = None
            if cm == ColorMode.HEIGHT and payload.submeshes:
                all_z = np.concatenate([sm.vertices[:, 2] for sm in payload.submeshes if len(sm.vertices) > 0])
                if all_z.size > 0 and np.isfinite(all_z).any():
                    mesh_vmin = float(np.nanmin(all_z))
                    mesh_vmax = float(np.nanmax(all_z))
            if cm == ColorMode.HEIGHT and mesh_vmin is not None and mesh_vmax is not None:
                rec.asset.metadata["scalar_field"] = "height"
                rec.asset.metadata["scalar_range"] = (mesh_vmin, mesh_vmax)
                rec.asset.metadata["colormap"] = "jet_simple"
            else:
                rec.asset.metadata.pop("scalar_field", None)
                rec.asset.metadata.pop("scalar_range", None)
            for idx, (sm, orig) in enumerate(zip(payload.submeshes, orig_subs)):
                if cm == ColorMode.ORIGINAL:
                    display_list.append(
                        {
                            "color": orig["color"],
                            "vertex_colors": orig["vertex_colors"],
                            "texture": orig["texture"],
                            "texcoords": orig["texcoords"],
                            "translucent": orig["translucent"],
                        }
                    )
                elif cm == ColorMode.SOLID:
                    display_list.append(
                        {
                            "color": rec.solid_color,
                            "vertex_colors": None,
                            "texture": None,
                            "texcoords": None,
                            "translucent": rec.solid_color[3] < 0.99,
                        }
                    )
                elif cm == ColorMode.HEIGHT:
                    vc = _scalar_to_colormap(sm.vertices[:, 2])
                    display_list.append(
                        {
                            "color": (1.0, 1.0, 1.0, 1.0),
                            "vertex_colors": vc,
                            "texture": None,
                            "texcoords": None,
                            "translucent": False,
                        }
                    )
                elif cm == ColorMode.VERTEX and orig["vertex_colors"] is not None:
                    display_list.append(
                        {
                            "color": (1.0, 1.0, 1.0, 1.0),
                            "vertex_colors": orig["vertex_colors"],
                            "texture": None,
                            "texcoords": None,
                            "translucent": orig["translucent"],
                        }
                    )
                else:
                    display_list.append(
                        {
                            "color": orig["color"],
                            "vertex_colors": orig["vertex_colors"],
                            "texture": orig["texture"],
                            "texcoords": orig["texcoords"],
                            "translucent": orig["translucent"],
                        }
                    )

                if not self._is_degraded and self.canvas is not None and idx < len(rec.visual_ids):
                    entry = self.canvas.entries.get(rec.visual_ids[idx])
                    if entry is not None and hasattr(entry, "set_material"):
                        d = display_list[-1]
                        entry.set_material(
                            color=d["color"],
                            vertex_colors=d["vertex_colors"],
                            texture=d["texture"],
                            texcoords=d["texcoords"],
                            translucent=d["translucent"],
                        )
            rec.active_display_colors = display_list
        elif isinstance(payload, ImagePlaneData):
            orig_rgba = rec.material_snapshot["rgba"]
            if cm == ColorMode.ORIGINAL:
                disp_rgba = orig_rgba.copy()
                rec.active_display_colors = None
            else:
                tint = np.array(rec.solid_color, dtype=np.float32).reshape((1, 1, 4))
                disp_rgba = np.clip(orig_rgba.astype(np.float32) * tint, 0.0, 255.0).astype(np.uint8)
                rec.active_display_colors = disp_rgba
            if not self._is_degraded and self.canvas is not None and rec.visual_ids:
                entry = self.canvas.entries.get(rec.visual_ids[0])
                if entry is not None:
                    entry.update_data(rgba=disp_rgba)

        if not self._is_degraded and self.canvas is not None and self.canvas.canvas:
            self.canvas.canvas.update()
        self.layersChanged.emit()
        return True

    def reset_material(self, layer_id: str) -> bool:
        """恢复图层原始颜色、顶点色、透明度和贴图"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        rec.solid_color = (0.2, 0.6, 0.95, 1.0)
        rec.point_size = 3.0
        result = self.set_color_mode(layer_id, ColorMode.ORIGINAL)
        rec.active_display_colors = None
        return result

    def set_render_mode(
        self,
        layer_id: str,
        mode: str,
        *,
        color: Optional[Union[str, Sequence[float]]] = None,
        width: Optional[float] = None,
    ) -> bool:
        """切换网格图层线框/实体渲染模式：'solid' | 'wireframe' | 'solid_wireframe'"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        mode_norm = str(mode or "solid").lower()
        if mode_norm not in ("solid", "wireframe", "solid_wireframe"):
            raise ValueError(f"不支持的渲染模式: {mode!r}，可选: ('solid', 'wireframe', 'solid_wireframe')")
        if not isinstance(rec.asset.payload, MeshData):
            raise ValueError(f"图层 {rec.name} 不是网格类型，不支持渲染模式 {mode_norm}")

        if color is not None:
            rec.wireframe_color = _normalize_rgba(color)
        if width is not None:
            rec.wireframe_width = max(0.5, float(width))
        rec.render_mode = mode_norm
        rec.asset.metadata["render_mode"] = mode_norm

        if not self._is_degraded and self.canvas is not None:
            for vid in rec.visual_ids:
                entry = self.canvas.entries.get(vid)
                if entry is not None and hasattr(entry, "set_render_mode"):
                    entry.set_render_mode(
                        mode_norm,
                        color=rec.wireframe_color,
                        width=rec.wireframe_width,
                    )
            if self.canvas.canvas:
                self.canvas.canvas.update()
        self.layersChanged.emit()
        return True

    def set_lighting(
        self,
        layer_id: str,
        enabled: bool,
        *,
        shading: Optional[str] = None,
        light_dir: Optional[Sequence[float]] = None,
        ambient: float = 0.28,
    ) -> bool:
        """开关并配置图层法线方向光照（网格支持 smooth/flat/none；点云需 metadata['normals']）"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        en = bool(enabled)
        if shading is not None:
            sh = str(shading).lower()
            if sh not in ("smooth", "flat", "none"):
                raise ValueError(f"不支持的着色模式: {shading!r}，可选: ('smooth', 'flat', 'none')")
            rec.shading_mode = sh
        if light_dir is not None:
            if len(light_dir) != 3:
                raise ValueError("light_dir 必须包含 3 个分量 (x, y, z)")
            rec.light_dir = (float(light_dir[0]), float(light_dir[1]), float(light_dir[2]))

        payload = rec.asset.payload
        if isinstance(payload, MeshData):
            rec.lighting_enabled = en
            rec.asset.metadata["lighting_enabled"] = en
            rec.asset.metadata["shading_mode"] = rec.shading_mode
            rec.asset.metadata["light_dir"] = list(rec.light_dir)
            if not self._is_degraded and self.canvas is not None:
                for vid in rec.visual_ids:
                    entry = self.canvas.entries.get(vid)
                    if entry is not None and hasattr(entry, "set_lighting"):
                        entry.set_lighting(en, shading=rec.shading_mode, light_dir=rec.light_dir)
                if self.canvas.canvas:
                    self.canvas.canvas.update()
            self.layersChanged.emit()
            return True

        if isinstance(payload, PointCloudData):
            normals = rec.asset.metadata.get("normals")
            if en and normals is None:
                raise ValueError(f"点云图层 {rec.name} 不含法线数据（metadata['normals']），无法启用法线光照")
            rec.lighting_enabled = en
            rec.asset.metadata["lighting_enabled"] = en
            rec.asset.metadata["light_dir"] = list(rec.light_dir)
            # 基于当前着色模式重新计算，不修改原始 RGB
            if rec.color_mode == ColorMode.ORIGINAL:
                base, _, _ = self._initial_pointcloud_colors_with_meta(payload)
            elif rec.color_mode == ColorMode.SOLID:
                base = np.tile(np.array(rec.solid_color, dtype=np.float32), (len(payload.xyz), 1))
            elif rec.color_mode == ColorMode.HEIGHT:
                base = _scalar_to_colormap(payload.xyz[:, 2])
            elif rec.color_mode == ColorMode.RGB and rec.material_snapshot.get("rgb") is not None:
                rgb = rec.material_snapshot["rgb"]
                base = np.hstack((rgb, np.ones((len(rgb), 1), dtype=np.float32))).astype(np.float32)
            elif rec.color_mode == ColorMode.INTENSITY and rec.material_snapshot.get("intensity") is not None:
                base = _scalar_to_colormap(rec.material_snapshot["intensity"])
            else:
                base, _, _ = self._initial_pointcloud_colors_with_meta(payload)

            disp = compute_lambertian_colors(base, normals, rec.light_dir, ambient=ambient) if en else base
            rec.active_display_colors = disp
            if not self._is_degraded and self.canvas is not None and rec.visual_ids:
                entry = self.canvas.entries.get(rec.visual_ids[0])
                if entry is not None:
                    entry.update_data(colors=disp, sizes=rec.point_size)
                if self.canvas.canvas:
                    self.canvas.canvas.update()
            self.layersChanged.emit()
            return True

        raise ValueError(f"图层 {rec.name} 类型不支持法线光照")

    # ==================== 相机适配与视角 ====================

    def _on_canvas_camera_changed(self, raw_state: Optional[Dict[str, Any]] = None) -> None:
        """响应 Vispy 画布鼠标拖动/滚轮缩放，同步 _camera_state 并通知辅助控件"""
        if self._destroyed_flag or self._suppress_camera_notify or not is_scene_alive(self):
            return
        raw = raw_state if isinstance(raw_state, dict) else (
            self.canvas.get_camera_state() if self.canvas is not None else None
        )
        if not raw:
            return
        prev_el, prev_az = self._camera_state.elevation, self._camera_state.azimuth
        new_el = float(raw.get("elevation", prev_el))
        new_az = float(raw.get("azimuth", prev_az))
        self._camera_state.center = tuple(float(v) for v in raw.get("center", self._camera_state.center))
        self._camera_state.distance = float(raw.get("distance", self._camera_state.distance))
        self._camera_state.elevation = new_el
        self._camera_state.azimuth = new_az
        self._camera_state.fov = float(raw.get("fov", self._camera_state.fov))
        self._camera_state.scale_factor = float(raw.get("scale_factor", self._camera_state.scale_factor))
        if abs(new_el - prev_el) > 1e-4 or abs(new_az - prev_az) > 1e-4:
            self._camera_state.view_mode = "free"
        self.cameraChanged.emit(self._camera_state.copy())

    def set_theme(self, is_dark: bool) -> None:
        super().set_theme(is_dark)
        if getattr(self, "_is_degraded", False) and is_scene_alive(self):
            hc = _resolve_effective_material(self) == "high_contrast"
            if getattr(self, "_custom_bgcolor", None):
                bg = self._custom_bgcolor
            else:
                bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
            fg = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
            border_tok = SemanticColor.BORDER_DEFAULT if hc else SemanticColor.BORDER_SUBTLE
            border = colorToQss(semanticColor(border_tok, widget=self))
            bw = 2 if hc else 1
            self.setStyleSheet(
                f"VispySceneView {{ background-color: {bg}; border: {bw}px solid {border}; border-radius: 8px; }}"
            )
            if self._fallback_label is not None and is_scene_alive(self._fallback_label):
                self._fallback_label.setStyleSheet(f"color: {fg}; font-size: 14px; background: transparent;")

    def _fit_bounds(self, bounds: Optional[np.ndarray]) -> bool:
        if bounds is None:
            # 空场景保持稳定默认视角
            self._camera_state.center = (0.0, 0.0, 0.0)
            self._camera_state.distance = 100.0
            self._camera_state.scale_factor = 1.0
            self.cameraChanged.emit(self._camera_state.copy())
            return False

        b = np.asarray(bounds, dtype=np.float64)
        if b.shape != (2, 3) or not np.isfinite(b).all():
            return False

        center = (b[0] + b[1]) / 2.0
        extent = float(np.linalg.norm(b[1] - b[0]))
        if not math.isfinite(extent) or extent < 1e-6:
            extent = 1.0
            distance = 10.0
        else:
            distance = extent * 1.5

        self._camera_state.center = (float(center[0]), float(center[1]), float(center[2]))
        self._camera_state.distance = float(distance)
        self._camera_state.scale_factor = float(extent)

        if not self._is_degraded and self.canvas is not None:
            self._suppress_camera_notify = True
            try:
                self.canvas.set_camera_state(
                    center=self._camera_state.center,
                    distance=self._camera_state.distance,
                    scale_factor=self._camera_state.scale_factor,
                )
            finally:
                self._suppress_camera_notify = False

        self.cameraChanged.emit(self._camera_state.copy())
        return True

    def fit_visible(self) -> bool:
        """适配所有可见数据图层（排除隐藏图层、参考网格、坐标轴及测量覆盖）"""
        bounds = self.get_scene_bounds(visible_only=True)
        return self._fit_bounds(bounds)

    def fit_layer(self, layer_id: str) -> bool:
        """定位并适配指定图层"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        self.select_layer(layer_id)
        return self._fit_bounds(rec.world_bounds)

    def set_view(self, mode: str) -> None:
        """切换预设视角并同步状态模型与画布"""
        key = str(mode or "free").lower()
        normalized = key if key in _VIEW_PRESETS else "free"
        elev, azim = _VIEW_PRESETS[normalized]
        self._camera_state.view_mode = normalized
        self._camera_state.elevation = elev
        self._camera_state.azimuth = azim
        self._suppress_camera_notify = True
        try:
            super().set_view(normalized)
        finally:
            self._suppress_camera_notify = False
        self.cameraChanged.emit(self._camera_state.copy())

    def set_camera_state(
        self,
        *,
        center: Optional[Tuple[float, float, float]] = None,
        distance: Optional[float] = None,
        elevation: Optional[float] = None,
        azimuth: Optional[float] = None,
        fov: Optional[float] = None,
    ) -> None:
        if center is not None:
            self._camera_state.center = (float(center[0]), float(center[1]), float(center[2]))
        if distance is not None:
            self._camera_state.distance = max(0.1, float(distance))
        if elevation is not None:
            self._camera_state.elevation = max(-90.0, min(90.0, float(elevation)))
        if azimuth is not None:
            self._camera_state.azimuth = float(azimuth)
        if fov is not None:
            self._camera_state.fov = max(1.0, min(170.0, float(fov)))

        if not self._is_degraded and self.canvas is not None:
            self._suppress_camera_notify = True
            try:
                self.canvas.set_camera_state(
                    center=center,
                    distance=distance,
                    elevation=elevation,
                    azimuth=azimuth,
                    fov=fov,
                )
            finally:
                self._suppress_camera_notify = False
        self.cameraChanged.emit(self._camera_state.copy())

    def auto_range(self) -> None:
        """兼容 VispyWidget3D.auto_range；优先使用图层包围盒，无图层时回退父类"""
        if self._layers:
            self.fit_visible()
        else:
            super().auto_range()

    # ==================== 移除、清空与销毁 ====================

    def _release_layer_resources(self, rec: _SceneLayerRecord) -> None:
        if not self._is_degraded and self.canvas is not None:
            for vid in rec.visual_ids:
                self.canvas.remove_visual(vid)
        count = len(rec.visual_ids)
        self._active_visuals = max(0, self._active_visuals - count)
        self._released_visuals += count
        self._active_textures = max(0, self._active_textures - rec.texture_count)
        self._released_textures += rec.texture_count
        rec.visual_ids.clear()
        rec.material_snapshot.clear()
        rec.active_display_colors = None

    def remove_layer(self, layer_id: str) -> bool:
        """整组移除图层及其全部子网格/纹理资源"""
        if self._destroyed_flag or not is_scene_alive(self):
            return False
        rec = self._layers.pop(layer_id, None)
        if rec is None:
            return False
        if layer_id in self._layer_order:
            self._layer_order.remove(layer_id)
        self._release_layer_resources(rec)

        if self._selected_layer_id == layer_id:
            self._selected_layer_id = self._layer_order[0] if self._layer_order else ""
            self.layerSelectionChanged.emit(self._selected_layer_id)

        self.layerRemoved.emit(layer_id)
        self.layersChanged.emit()
        return True

    def clear_scene(self) -> None:
        """清空全部图层并取消进行中的加载任务（迟到结果绝不复现）"""
        if not is_scene_alive(self):
            return
        self._scene_generation += 1
        with self._jobs_lock:
            pending = list(self._active_jobs.values())
            self._active_jobs.clear()

        for job in pending:
            with job.lock:
                job.cancelled = True
                should_emit = not job.cancel_emitted
                job.cancel_emitted = True
                future = job.future
                source = job.source
            if future is not None:
                future.cancel()
            if should_emit and not self._destroyed_flag and is_scene_alive(self):
                self.loadCancelled.emit(job.job_id, source)

        for lid in list(self._layer_order):
            rec = self._layers.pop(lid, None)
            if rec is not None:
                self._release_layer_resources(rec)
        self._layer_order.clear()

        if self._selected_layer_id:
            self._selected_layer_id = ""
            self.layerSelectionChanged.emit("")

        if not self._is_degraded and self.canvas is not None and self.canvas.canvas:
            self.canvas.canvas.update()
        self.layersChanged.emit()

    # ==================== 主题与生命周期 ====================

    def _on_tokens_changed(self, *args) -> None:
        if self._destroyed_flag:
            return
        self.set_theme(isDarkThemeMode())

    def shutdown(self) -> None:
        """显式非阻塞停止接收任务、取消待执行任务并释放图层资源（可安全重复调用）"""
        if self._destroyed_flag:
            return
        self._accepting_loads = False
        self._tracker.stop_accepting()
        if self.canvas is not None and hasattr(self.canvas, "set_camera_changed_callback"):
            self.canvas.set_camera_changed_callback(None)
        if is_scene_alive(self):
            self.clear_scene()
        self._destroyed_flag = True
        self._executor = None
        self._tracker.shutdown_executor()

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)
