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

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
import math
import threading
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
        )


@dataclass
class _LoadJob:
    job_id: str
    source: str
    generation: int
    options: ReadOptions
    transform: Optional[LayerTransform]
    name: Optional[str]
    fit: bool
    cancelled: bool = False
    cancel_emitted: bool = False
    future: Optional[Future] = None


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


def _scalar_to_colormap(values: np.ndarray) -> np.ndarray:
    """简洁的蓝-青-绿-黄-红伪彩色映射（无 matplotlib 依赖）"""
    arr = np.asarray(values, dtype=np.float32)
    if arr.size == 0:
        return np.empty((0, 4), dtype=np.float32)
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
    return np.column_stack((r, g, b, a)).astype(np.float32)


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


class VispySceneView(VispyWidget3D):
    """多格式三维场景视图组件（复用单一 VispyWidget3D 画布）"""

    # 异步任务信号
    loadStarted = Signal(str, str)  # job_id, source
    loadFinished = Signal(str, str)  # job_id, layer_id
    loadFailed = Signal(str, str, str, str)  # job_id, source, reason, hint
    loadCancelled = Signal(str, str)  # job_id, source
    loadDegraded = Signal(str, str, str)  # job_id, source, reason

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

        # 异步解码线程池与桥
        self._executor: Optional[ThreadPoolExecutor] = ThreadPoolExecutor(
            max_workers=max(1, int(max_workers)),
            thread_name_prefix="vispy-scene-loader",
        )
        self._bridge = _AsyncResultBridge()
        self._bridge.resultReady.connect(self._on_async_result, Qt.QueuedConnection)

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

        # 订阅设计令牌以在浅深主题切换时不重建控件同步背景
        designTokens.subscribe(self, self._on_tokens_changed)
        self.set_theme(isDarkThemeMode())
        self.destroyed.connect(self._make_destroy_hook(self))

    @staticmethod
    def _make_destroy_hook(instance: "VispySceneView"):
        executor = instance._executor

        def _cleanup(*_args):
            if executor is not None:
                try:
                    executor.shutdown(wait=False, cancel_futures=True)
                except Exception:
                    pass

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

    def load_file(
        self,
        path: Union[str, Path],
        options: Optional[ReadOptions] = None,
        *,
        transform: Optional[LayerTransform] = None,
        name: Optional[str] = None,
        fit: bool = False,
    ) -> str:
        """异步加载单个文件，立即返回 job_id"""
        if self._destroyed_flag:
            raise RuntimeError("VispySceneView 已销毁，无法提交加载任务")

        src = str(path)
        opts = options or ReadOptions()
        job_id = self._next_job_id()
        job = _LoadJob(
            job_id=job_id,
            source=src,
            generation=self._scene_generation,
            options=opts,
            transform=transform.copy() if transform is not None else None,
            name=name,
            fit=bool(fit),
        )
        with self._jobs_lock:
            self._active_jobs[job_id] = job

        self.loadStarted.emit(job_id, src)

        def _worker():
            if job.cancelled or self._destroyed_flag:
                self._bridge.resultReady.emit(job.job_id, job.generation, None, None)
                return
            try:
                asset = read_asset(src, opts)
                self._bridge.resultReady.emit(job.job_id, job.generation, asset, None)
            except Exception as exc:
                self._bridge.resultReady.emit(job.job_id, job.generation, None, exc)

        if self._executor is not None:
            job.future = self._executor.submit(_worker)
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
        """取消指定加载任务；迟到结果将被丢弃"""
        with self._jobs_lock:
            job = self._active_jobs.get(job_id)
            if job is None:
                return False
            job.cancelled = True
            should_emit = not job.cancel_emitted
            job.cancel_emitted = True
            self._active_jobs.pop(job_id, None)
            future = job.future
            source = job.source

        if future is not None:
            future.cancel()
        if should_emit and not self._destroyed_flag:
            self.loadCancelled.emit(job_id, source)
        return True

    def _on_async_result(self, job_id: str, generation: int, asset: Any, error: Any) -> None:
        if self._destroyed_flag:
            return

        with self._jobs_lock:
            job = self._active_jobs.pop(job_id, None)

        if job is None or job.cancelled:
            if job is not None and not job.cancel_emitted:
                job.cancel_emitted = True
                self.loadCancelled.emit(job_id, job.source)
            return

        if generation != self._scene_generation:
            if not job.cancel_emitted:
                job.cancel_emitted = True
                self.loadCancelled.emit(job_id, job.source)
            return

        if error is not None:
            if isinstance(error, SceneError):
                err_dict = error.to_dict()
                err_dict["job_id"] = job_id
            else:
                err_dict = {
                    "code": "LOAD_ERROR",
                    "source": job.source,
                    "format": "",
                    "reason": str(error),
                    "hint": "",
                    "job_id": job_id,
                }
            self._last_error = err_dict
            self._error_history.append(err_dict)
            self.loadFailed.emit(
                job_id,
                err_dict["source"],
                err_dict["reason"],
                err_dict["hint"],
            )
            return

        if asset is None:
            if not job.cancel_emitted:
                job.cancel_emitted = True
                self.loadCancelled.emit(job_id, job.source)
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
            colors = self._initial_pointcloud_colors(payload)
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

    def _initial_pointcloud_colors(self, payload: PointCloudData) -> Any:
        if payload.rgb is not None:
            alpha = np.ones((len(payload.rgb), 1), dtype=np.float32)
            return np.hstack((payload.rgb, alpha)).astype(np.float32)
        if payload.intensity is not None:
            return _scalar_to_colormap(payload.intensity)
        return _scalar_to_colormap(payload.xyz[:, 2])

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
            if cm == ColorMode.ORIGINAL:
                disp = self._initial_pointcloud_colors(payload)
            elif cm == ColorMode.SOLID:
                disp = np.tile(np.array(rec.solid_color, dtype=np.float32), (len(payload.xyz), 1))
            elif cm == ColorMode.HEIGHT:
                disp = _scalar_to_colormap(payload.xyz[:, 2])
            elif cm == ColorMode.RGB and rec.material_snapshot.get("rgb") is not None:
                rgb = rec.material_snapshot["rgb"]
                alpha = np.ones((len(rgb), 1), dtype=np.float32)
                disp = np.hstack((rgb, alpha)).astype(np.float32)
            elif cm == ColorMode.INTENSITY and rec.material_snapshot.get("intensity") is not None:
                disp = _scalar_to_colormap(rec.material_snapshot["intensity"])
            else:
                disp = self._initial_pointcloud_colors(payload)

            rec.active_display_colors = disp
            if not self._is_degraded and self.canvas is not None and rec.visual_ids:
                entry = self.canvas.entries.get(rec.visual_ids[0])
                if entry is not None:
                    entry.update_data(colors=disp, sizes=rec.point_size)
        elif isinstance(payload, MeshData):
            orig_subs = rec.material_snapshot["submeshes"]
            display_list = []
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
            bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
            fg = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
            border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
            self.setStyleSheet(
                f"VispySceneView {{ background-color: {bg}; border: 1px solid {border}; border-radius: 8px; }}"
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
            job.cancelled = True
            if job.future is not None:
                job.future.cancel()
            if not job.cancel_emitted and not self._destroyed_flag:
                job.cancel_emitted = True
                self.loadCancelled.emit(job.job_id, job.source)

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
        """显式释放后台线程池与全部图层资源（可安全重复调用）"""
        if self._destroyed_flag:
            return
        if self.canvas is not None and hasattr(self.canvas, "set_camera_changed_callback"):
            self.canvas.set_camera_changed_callback(None)
        if is_scene_alive(self):
            self.clear_scene()
        self._destroyed_flag = True
        executor = self._executor
        self._executor = None
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)
