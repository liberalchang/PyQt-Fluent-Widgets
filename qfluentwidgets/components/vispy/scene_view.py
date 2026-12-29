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

from ._scene_view_camera import _SceneViewCameraMixin, _VIEW_PRESETS
from ._scene_view_loader import (
    LoadJobState,
    LoadTaskHandle,
    _AsyncResultBridge,
    _LoadJob,
    _LoadTracker,
    _MAX_RETAINED_HANDLES,
    _load_error_to_dict,
    _make_done_callback,
    _normalize_source_key,
    _run_load_worker,
    _wait_for_handles,
    is_scene_alive,
)
from ._scene_view_materials import (
    _SceneViewMaterialMixin,
    _normalize_rgba,
    _scalar_to_colormap,
    _snapshot_asset,
    _snapshot_materials,
    compute_lambertian_colors,
    sample_scalar_colormap,
    scalar_to_colormap_with_range,
)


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


class VispySceneView(VispyWidget3D, _SceneViewMaterialMixin, _SceneViewCameraMixin):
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
        if self.canvas is not None and hasattr(self.canvas, "_release_secondary_context"):
            self.canvas._release_secondary_context()
        self._destroyed_flag = True
        self._executor = None
        self._tracker.shutdown_executor()

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)
