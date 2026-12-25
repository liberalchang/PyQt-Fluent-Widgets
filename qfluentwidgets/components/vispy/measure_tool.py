# coding:utf-8
"""
三维场景测量工具 MeasureTool

支持在三维场景中选点测距（坐标、各轴偏移、分段距离与累计总距离），
管理测量标记与数值标签，与 VispySceneView 图层隔离（不影响 fit_visible），
并在无 Vispy 环境下完整支持离屏几何计算与状态验证。

屏幕拾取约定（首版）：
- pick_from_screen(screen_x, screen_y) 接收 Qt 控件左上原点逻辑像素坐标，
  按 DPR 与 Y 轴翻转映射到视口坐标，再反投影射线与世界 Z=0 平面求交。
- 若需无 GPU 环境单测，可直接调用纯函数 qt_to_viewport_coords / unproject_screen_point_to_plane。
"""

from dataclasses import dataclass, field
import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union
import weakref

import numpy as np
from PySide6.QtCore import QObject, Signal

from .scene_view import VispySceneView, is_scene_alive
from .surface_picker import (
    ClipPlane,
    PickMode,
    PickOptions,
    PickPrecision,
    PickResult,
    SurfacePicker,
    normalize_pick_mode,
)


def qt_to_viewport_coords(
    screen_x: float,
    screen_y: float,
    viewport_width: float,
    viewport_height: float,
    device_pixel_ratio: float = 1.0,
) -> Tuple[float, float]:
    """将 Qt 左上原点逻辑像素坐标转换为视口左下原点物理像素坐标（含 Y 翻转与 DPR 缩放）"""
    dpr = max(1e-6, float(device_pixel_ratio))
    vp_h = max(1.0, float(viewport_height)) * dpr
    px = float(screen_x) * dpr
    py_top = float(screen_y) * dpr
    py_bottom = vp_h - py_top
    return (px, py_bottom)


def unproject_screen_point_to_plane(
    screen_x: float,
    screen_y: float,
    viewport_width: float,
    viewport_height: float,
    unproject_fn: Callable[[Tuple[float, float, float, float]], Sequence[float]],
    *,
    plane_z: float = 0.0,
    device_pixel_ratio: float = 1.0,
) -> Optional[Tuple[float, float, float]]:
    """纯函数：将 Qt 屏幕坐标经视口映射与反投影射线与指定水平面 Z=plane_z 求交"""
    if viewport_width <= 0 or viewport_height <= 0:
        return None
    vx, vy = qt_to_viewport_coords(
        screen_x,
        screen_y,
        viewport_width,
        viewport_height,
        device_pixel_ratio=device_pixel_ratio,
    )
    near = unproject_fn((vx, vy, 0.0, 1.0))
    far = unproject_fn((vx, vy, 1.0, 1.0))
    nw = float(near[3]) if len(near) >= 4 else 1.0
    fw = float(far[3]) if len(far) >= 4 else 1.0
    if abs(nw) < 1e-12 or abs(fw) < 1e-12:
        return None
    n = np.asarray(near[:3], dtype=np.float64) / nw
    f = np.asarray(far[:3], dtype=np.float64) / fw
    direction = f - n
    if abs(direction[2]) < 1e-8:
        return None
    t = (float(plane_z) - n[2]) / direction[2]
    hit = n + t * direction
    if not np.isfinite(hit).all():
        return None
    return (float(hit[0]), float(hit[1]), float(hit[2]))


@dataclass
class MeasurementPoint:
    """测量采样点（向后兼容 M7，可选携带真实表面拾取元数据）"""

    index: int
    position: Tuple[float, float, float]
    layer_id: str = ""
    primitive_index: int = -1
    raw_point_index: Optional[int] = None
    normal: Optional[Tuple[float, float, float]] = None
    precision: str = ""
    approximate: bool = False


@dataclass
class MeasurementSegment:
    """相邻两点测量段"""

    start: Tuple[float, float, float]
    end: Tuple[float, float, float]
    distance: float
    delta: Tuple[float, float, float]
    cumulative_distance: float


@dataclass
class AngleMeasurement:
    """三点夹角测量结果（顶点为 point_b，∠ABC）"""

    point_a: Tuple[float, float, float]
    point_b: Tuple[float, float, float]
    point_c: Tuple[float, float, float]
    angle_deg: float
    angle_rad: float
    cos_angle: float
    valid: bool = True
    warning: str = ""


@dataclass
class AreaMeasurement:
    """多边形面积测量结果（含共面性与自交检查）"""

    points: List[Tuple[float, float, float]]
    area: float
    perimeter: float
    centroid: Tuple[float, float, float]
    normal: Tuple[float, float, float]
    is_coplanar: bool
    max_plane_deviation: float
    has_self_intersection: bool
    warnings: List[str] = field(default_factory=list)


def compute_angle_measurement(
    point_a: Sequence[float],
    point_b: Sequence[float],
    point_c: Sequence[float],
) -> AngleMeasurement:
    """纯函数：计算三点夹角 ∠ABC（顶点 B）"""
    a = np.asarray(point_a, dtype=np.float64)
    b = np.asarray(point_b, dtype=np.float64)
    c = np.asarray(point_c, dtype=np.float64)
    ba = a - b
    bc = c - b
    na = float(np.linalg.norm(ba))
    nc = float(np.linalg.norm(bc))
    ta = (float(a[0]), float(a[1]), float(a[2]))
    tb = (float(b[0]), float(b[1]), float(b[2]))
    tc = (float(c[0]), float(c[1]), float(c[2]))
    if na < 1e-12 or nc < 1e-12:
        return AngleMeasurement(
            point_a=ta,
            point_b=tb,
            point_c=tc,
            angle_deg=0.0,
            angle_rad=0.0,
            cos_angle=0.0,
            valid=False,
            warning="存在重合点，无法计算有效夹角",
        )
    cos_val = float(np.clip(np.dot(ba, bc) / (na * nc), -1.0, 1.0))
    rad = math.acos(cos_val)
    return AngleMeasurement(
        point_a=ta,
        point_b=tb,
        point_c=tc,
        angle_deg=math.degrees(rad),
        angle_rad=rad,
        cos_angle=cos_val,
        valid=True,
        warning="",
    )


def _segments_properly_intersect_2d(
    p1: np.ndarray,
    p2: np.ndarray,
    q1: np.ndarray,
    q2: np.ndarray,
    eps: float = 1e-9,
) -> bool:
    def _orient(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
        return float((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))

    def _on_segment(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> bool:
        return (
            min(a[0], b[0]) - eps <= c[0] <= max(a[0], b[0]) + eps
            and min(a[1], b[1]) - eps <= c[1] <= max(a[1], b[1]) + eps
        )

    o1 = _orient(p1, p2, q1)
    o2 = _orient(p1, p2, q2)
    o3 = _orient(q1, q2, p1)
    o4 = _orient(q1, q2, p2)

    if ((o1 > eps and o2 < -eps) or (o1 < -eps and o2 > eps)) and (
        (o3 > eps and o4 < -eps) or (o3 < -eps and o4 > eps)
    ):
        return True
    if abs(o1) <= eps and _on_segment(p1, p2, q1):
        return True
    if abs(o2) <= eps and _on_segment(p1, p2, q2):
        return True
    if abs(o3) <= eps and _on_segment(q1, q2, p1):
        return True
    if abs(o4) <= eps and _on_segment(q1, q2, p2):
        return True
    return False


def compute_polygon_area_measurement(
    points: Sequence[Sequence[float]],
    *,
    coplanarity_tol: float = 1e-3,
) -> AreaMeasurement:
    """纯函数：计算三维多边形面积（Newell 法向量投影），并校验共面性与自交"""
    pts_list = [(float(p[0]), float(p[1]), float(p[2])) for p in points]
    n_pts = len(pts_list)
    if n_pts == 0:
        return AreaMeasurement(
            points=[],
            area=0.0,
            perimeter=0.0,
            centroid=(0.0, 0.0, 0.0),
            normal=(0.0, 0.0, 1.0),
            is_coplanar=True,
            max_plane_deviation=0.0,
            has_self_intersection=False,
            warnings=["至少需要 3 个顶点才能计算面积"],
        )

    arr = np.asarray(pts_list, dtype=np.float64)
    centroid_arr = arr.mean(axis=0)
    centroid = (float(centroid_arr[0]), float(centroid_arr[1]), float(centroid_arr[2]))

    if n_pts < 3:
        perim = float(np.linalg.norm(arr[1] - arr[0])) if n_pts == 2 else 0.0
        return AreaMeasurement(
            points=pts_list,
            area=0.0,
            perimeter=perim,
            centroid=centroid,
            normal=(0.0, 0.0, 1.0),
            is_coplanar=True,
            max_plane_deviation=0.0,
            has_self_intersection=False,
            warnings=["至少需要 3 个顶点才能计算面积"],
        )

    # 周长（闭合轮廓）
    nxt = np.roll(arr, -1, axis=0)
    perimeter = float(np.sum(np.linalg.norm(nxt - arr, axis=1)))

    # Newell 法向量
    newell = np.array(
        [
            np.sum((arr[:, 1] - nxt[:, 1]) * (arr[:, 2] + nxt[:, 2])),
            np.sum((arr[:, 2] - nxt[:, 2]) * (arr[:, 0] + nxt[:, 0])),
            np.sum((arr[:, 0] - nxt[:, 0]) * (arr[:, 1] + nxt[:, 1])),
        ],
        dtype=np.float64,
    )
    newell_norm = float(np.linalg.norm(newell))
    warnings: List[str] = []
    if newell_norm < 1e-12:
        # 对称自交轮廓（如蝴蝶结）的 Newell 向量会相互抵消，需用 SVD 拟合平面继续做共面与自交校验
        rel_all = arr - centroid_arr[None, :]
        try:
            _, svals, vh = np.linalg.svd(rel_all, full_matrices=False)
            if len(svals) >= 2 and svals[1] > 1e-12:
                unit_n = vh[-1] / np.linalg.norm(vh[-1])
            else:
                return AreaMeasurement(
                    points=pts_list,
                    area=0.0,
                    perimeter=perimeter,
                    centroid=centroid,
                    normal=(0.0, 0.0, 1.0),
                    is_coplanar=True,
                    max_plane_deviation=0.0,
                    has_self_intersection=False,
                    warnings=["顶点共线或面积退化为 0"],
                )
        except np.linalg.LinAlgError:
            return AreaMeasurement(
                points=pts_list,
                area=0.0,
                perimeter=perimeter,
                centroid=centroid,
                normal=(0.0, 0.0, 1.0),
                is_coplanar=True,
                max_plane_deviation=0.0,
                has_self_intersection=False,
                warnings=["顶点共线或面积退化为 0"],
            )
    else:
        unit_n = newell / newell_norm
    normal_tuple = (float(unit_n[0]), float(unit_n[1]), float(unit_n[2]))

    # 共面性检查：各点到最佳平均平面的最大垂直距离
    deviations = np.abs((arr - centroid_arr[None, :]) @ unit_n)
    max_dev = float(np.max(deviations))
    scale_ref = max(1.0, float(np.max(np.linalg.norm(arr - centroid_arr[None, :], axis=1))))
    tol = max(1e-9, float(coplanarity_tol) * scale_ref if coplanarity_tol < 0.01 else float(coplanarity_tol))
    is_coplanar = max_dev <= tol
    if not is_coplanar:
        warnings.append(f"轮廓非共面（最大偏离 {max_dev:.4g}，容差 {tol:.4g}），面积结果为投影近似值")

    # 构建平面局部正交基 (u, v) 检查二维自交并计算精确有符号投影面积
    ref = np.array([1.0, 0.0, 0.0]) if abs(unit_n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u_axis = np.cross(unit_n, ref)
    u_axis /= np.linalg.norm(u_axis)
    v_axis = np.cross(unit_n, u_axis)

    rel = arr - centroid_arr[None, :]
    pts2d = np.column_stack((rel @ u_axis, rel @ v_axis))

    has_self_inter = False
    if n_pts >= 4:
        for i in range(n_pts):
            i2 = (i + 1) % n_pts
            for j in range(i + 2, n_pts):
                j2 = (j + 1) % n_pts
                if i == 0 and j2 == 0:
                    continue
                if _segments_properly_intersect_2d(pts2d[i], pts2d[i2], pts2d[j], pts2d[j2]):
                    has_self_inter = True
                    break
            if has_self_inter:
                break
    if has_self_inter:
        warnings.append("检测到多边形轮廓自交，面积结果可能与预期不符")

    # Shoelace 有符号面积（与 Newell 法向量长度之半一致）
    nxt2d = np.roll(pts2d, -1, axis=0)
    signed_area = 0.5 * float(np.sum(pts2d[:, 0] * nxt2d[:, 1] - nxt2d[:, 0] * pts2d[:, 1]))
    area = abs(signed_area)

    return AreaMeasurement(
        points=pts_list,
        area=area,
        perimeter=perimeter,
        centroid=centroid,
        normal=normal_tuple,
        is_coplanar=is_coplanar,
        max_plane_deviation=max_dev,
        has_self_intersection=has_self_inter,
        warnings=warnings,
    )


class MeasureTool(QObject):
    """三维测距/角度/面积交互与编程控制器（保留 M7 水平面拾取并扩展 M15 真实表面拾取）"""

    activeChanged = Signal(bool)
    pointAdded = Signal(object)  # MeasurementPoint
    measurementChanged = Signal(object)  # summary dict
    picked = Signal(object)  # PickResult
    cleared = Signal()

    def __init__(
        self,
        scene_view: Optional[VispySceneView] = None,
        *,
        unit: str = "",
        unit_scale: float = 1.0,
        unit_source: str = "",
        pick_mode: Union[PickMode, str] = PickMode.PLANE,
        measurement_mode: str = "distance",
        coplanarity_tol: float = 1e-3,
        parent=None,
    ):
        super().__init__(parent)
        self._scene_view: Optional[VispySceneView] = None
        self._scene_destroyed_slot = None
        self._active = False
        self._unit = str(unit or "")
        self._unit_scale = self._validate_scale(unit_scale)
        self._unit_source = str(unit_source or ("explicit" if self._unit else "scene"))
        self._pick_mode = normalize_pick_mode(pick_mode)
        self._measurement_mode = self._validate_measurement_mode(measurement_mode)
        self._coplanarity_tol = max(1e-9, float(coplanarity_tol))
        self._points: List[MeasurementPoint] = []
        self._segments: List[MeasurementSegment] = []
        self._overlay_visual_ids: List[str] = []
        self._last_pick_result: Optional[PickResult] = None
        self._picker = SurfacePicker()
        self._destroyed = False

        if scene_view is not None:
            self.bind_scene(scene_view)

    @staticmethod
    def _validate_scale(scale: float) -> float:
        s = float(scale)
        if not math.isfinite(s) or s <= 0.0:
            raise ValueError(f"unit_scale 必须为正有限数，当前为 {scale!r}")
        return s

    @staticmethod
    def _validate_measurement_mode(mode: str) -> str:
        m = str(mode or "distance").lower()
        if m not in ("distance", "angle", "area"):
            raise ValueError(f"不支持的测量模式: {mode!r}，可选: distance / angle / area")
        return m

    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def unit(self) -> str:
        return self._unit

    @property
    def unit_scale(self) -> float:
        return self._unit_scale

    @property
    def unit_source(self) -> str:
        return self._unit_source

    @property
    def unit_display(self) -> str:
        return self._unit if self._unit else "场景单位"

    @property
    def pick_mode(self) -> PickMode:
        return self._pick_mode

    @property
    def measurement_mode(self) -> str:
        return self._measurement_mode

    @property
    def picker(self) -> SurfacePicker:
        return self._picker

    @property
    def last_pick_result(self) -> Optional[PickResult]:
        return self._last_pick_result

    @property
    def points(self) -> List[MeasurementPoint]:
        return list(self._points)

    @property
    def segments(self) -> List[MeasurementSegment]:
        return list(self._segments)

    @property
    def total_distance(self) -> float:
        return self._segments[-1].cumulative_distance if self._segments else 0.0

    @property
    def overlay_visual_ids(self) -> List[str]:
        return list(self._overlay_visual_ids)

    def _active_scene(self) -> Optional[VispySceneView]:
        sv = self._scene_view
        if sv is None:
            return None
        if not is_scene_alive(sv):
            self._scene_view = None
            self._scene_destroyed_slot = None
            self._overlay_visual_ids.clear()
            return None
        return sv

    def set_active(self, active: bool) -> None:
        val = bool(active)
        if self._active != val:
            self._active = val
            self.activeChanged.emit(val)

    def set_unit(
        self,
        unit: str,
        *,
        scale: Optional[float] = None,
        source: Optional[str] = None,
    ) -> None:
        self._unit = str(unit or "")
        if scale is not None:
            self._unit_scale = self._validate_scale(scale)
        if source is not None:
            self._unit_source = str(source)
        elif not self._unit:
            self._unit_source = "scene"
        self._sync_overlays()
        self._emit_change()

    def set_pick_mode(self, mode: Union[PickMode, str]) -> None:
        self._pick_mode = normalize_pick_mode(mode)
        self._emit_change()

    def set_measurement_mode(self, mode: str) -> None:
        self._measurement_mode = self._validate_measurement_mode(mode)
        self._sync_overlays()
        self._emit_change()

    def set_clip_planes(self, planes: Sequence[ClipPlane]) -> None:
        self._picker.set_clip_planes(planes)

    def bind_scene(self, scene_view: VispySceneView) -> None:
        if not is_scene_alive(scene_view):
            self.unbind_scene()
            return
        if self._scene_view is scene_view:
            return
        self.unbind_scene()
        self._scene_view = scene_view
        self._picker.bind_scene(scene_view)
        self_ref = weakref.ref(self)

        def _on_dead(*_args):
            tool = self_ref()
            if tool is not None:
                tool._scene_view = None
                tool._scene_destroyed_slot = None
                tool._overlay_visual_ids.clear()

        self._scene_destroyed_slot = _on_dead
        scene_view.destroyed.connect(_on_dead)
        self._sync_overlays()

    def unbind_scene(self) -> None:
        sv = self._scene_view
        slot_dead = self._scene_destroyed_slot
        self._clear_overlays()
        self._picker.unbind_scene()
        self._scene_view = None
        self._scene_destroyed_slot = None
        if sv is not None and is_scene_alive(sv) and slot_dead is not None:
            try:
                sv.destroyed.disconnect(slot_dead)
            except (RuntimeError, TypeError):
                pass

    def _validate_point(self, xyz: Sequence[float]) -> Tuple[float, float, float]:
        if len(xyz) != 3:
            raise ValueError(f"测量点必须包含 3 个坐标值 (x, y, z)，当前为 {xyz!r}")
        x, y, z = float(xyz[0]), float(xyz[1]), float(xyz[2])
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            raise ValueError(f"测量点坐标必须为有限值，当前为 {(x, y, z)}")
        return (x, y, z)

    def add_point(
        self,
        xyz: Sequence[float],
        *,
        pick_result: Optional[PickResult] = None,
    ) -> MeasurementPoint:
        """添加一个三维测量点并计算与上一点的距离、偏移及累计长度"""
        pos = self._validate_point(xyz)
        pt = MeasurementPoint(
            index=len(self._points),
            position=pos,
            layer_id=pick_result.layer_id if pick_result is not None else "",
            primitive_index=pick_result.primitive_index if pick_result is not None else -1,
            raw_point_index=pick_result.raw_point_index if pick_result is not None else None,
            normal=pick_result.normal if pick_result is not None else None,
            precision=pick_result.precision.value if pick_result is not None else "",
            approximate=bool(pick_result.approximate) if pick_result is not None else False,
        )
        self._points.append(pt)

        if len(self._points) >= 2:
            prev = self._points[-2].position
            dx = pos[0] - prev[0]
            dy = pos[1] - prev[1]
            dz = pos[2] - prev[2]
            dist = math.sqrt(dx * dx + dy * dy + dz * dz)
            cum = self.total_distance + dist
            seg = MeasurementSegment(
                start=prev,
                end=pos,
                distance=dist,
                delta=(dx, dy, dz),
                cumulative_distance=cum,
            )
            self._segments.append(seg)

        self._sync_overlays()
        self.pointAdded.emit(pt)
        self._emit_change()
        return pt

    def add_pick_result(self, result: PickResult) -> Optional[MeasurementPoint]:
        """仅在真实命中时追加测量点；未命中绝不生成伪点"""
        self._last_pick_result = result
        if result is None or not result.hit or result.position is None:
            return None
        return self.add_point(result.position, pick_result=result)

    def add_picked_point_from_screen(
        self,
        screen_x: float,
        screen_y: float,
        *,
        options: Optional[PickOptions] = None,
    ) -> PickResult:
        """按当前或显式 pick_mode 执行屏幕拾取，命中时自动加入测量点"""
        res = self.pick_with_mode(screen_x, screen_y, options=options)
        if res.hit and res.position is not None:
            self.add_point(res.position, pick_result=res)
        return res

    def undo_last_point(self) -> bool:
        """撤销最后一个测量点"""
        if not self._points:
            return False
        self._points.pop()
        if self._segments:
            self._segments.pop()
        self._sync_overlays()
        self._emit_change()
        return True

    def clear(self) -> None:
        """清空所有测量点、分段、标记与标签（可安全重复调用）"""
        self._points.clear()
        self._segments.clear()
        self._last_pick_result = None
        self._clear_overlays()
        self.cleared.emit()
        self._emit_change()

    def pick_surface_from_screen(
        self,
        screen_x: float,
        screen_y: float,
        *,
        mode: Union[PickMode, str] = PickMode.AUTO,
        options: Optional[PickOptions] = None,
    ) -> PickResult:
        """显式真实表面拾取（网格 / 图片平面 / 点云）；未命中返回 PickResult.miss，绝不回退 Z=0"""
        target_mode = normalize_pick_mode(mode)
        if options is not None:
            opts = PickOptions(
                mode=target_mode if mode != PickMode.AUTO else options.mode,
                point_radius_px=options.point_radius_px,
                point_depth_bias_px=options.point_depth_bias_px,
                include_translucent=options.include_translucent,
                include_image_planes=options.include_image_planes,
                include_hidden=options.include_hidden,
                excluded_layer_ids=options.excluded_layer_ids,
                selectable_layer_ids=options.selectable_layer_ids,
                clip_planes=options.clip_planes,
                plane_z=options.plane_z,
                backface_culling=options.backface_culling,
                max_distance=options.max_distance,
                require_camera_version=options.require_camera_version,
                approximate_if_sampled=options.approximate_if_sampled,
            )
        else:
            opts = PickOptions(mode=target_mode)
        res = self._picker.pick_from_screen(screen_x, screen_y, opts, emit=True)
        self._last_pick_result = res
        self.picked.emit(res)
        return res

    def pick_with_mode(
        self,
        screen_x: float,
        screen_y: float,
        *,
        options: Optional[PickOptions] = None,
        plane_z: float = 0.0,
    ) -> PickResult:
        """按当前 self.pick_mode 或显式 options 执行统一拾取并返回 PickResult"""
        mode = normalize_pick_mode(options.mode) if options is not None else self._pick_mode
        if mode == PickMode.PLANE:
            target_z = options.plane_z if options is not None else plane_z
            hit = self.pick_from_screen(screen_x, screen_y, plane_z=target_z)
            if hit is None:
                res = PickResult.miss(PickMode.PLANE, reason="miss", camera_version=self._picker.camera_version)
            else:
                res = PickResult(
                    hit=True,
                    mode=PickMode.PLANE,
                    position=hit,
                    local_position=hit,
                    normal=(0.0, 0.0, 1.0),
                    precision=PickPrecision.PLANE,
                    camera_version=self._picker.camera_version,
                    reason="hit",
                    meta={"plane_z": float(target_z)},
                )
            self._last_pick_result = res
            self.picked.emit(res)
            return res
        return self.pick_surface_from_screen(screen_x, screen_y, mode=mode, options=options)

    def pick_from_screen(
        self,
        screen_x: float,
        screen_y: float,
        *,
        plane_z: float = 0.0,
    ) -> Optional[Tuple[float, float, float]]:
        """将 Qt 左上原点屏幕坐标反投影到世界水平面 Z=plane_z；无 Vispy 画布时返回 None（保持 M7 默认行为）"""
        sv = self._active_scene()
        if sv is None or sv.is_degraded or sv.canvas is None or sv.canvas.view is None:
            return None
        try:
            view = sv.canvas.view
            canvas_obj = sv.canvas.canvas
            tr = view.scene.transform
            if tr is None or canvas_obj is None:
                return None
            vp_w, vp_h = canvas_obj.size
            dpr = float(sv.devicePixelRatioF()) if hasattr(sv, "devicePixelRatioF") else 1.0
            return unproject_screen_point_to_plane(
                screen_x,
                screen_y,
                vp_w,
                vp_h,
                lambda pt4: tr.imap(pt4),
                plane_z=plane_z,
                device_pixel_ratio=dpr,
            )
        except Exception:
            return None

    def angle_measurement(self) -> Optional[AngleMeasurement]:
        """当点数 >= 3 时，计算最近三点夹角 ∠ABC（顶点为倒数第二点）"""
        if len(self._points) < 3:
            return None
        a, b, c = self._points[-3], self._points[-2], self._points[-1]
        return compute_angle_measurement(a.position, b.position, c.position)

    def area_measurement(self, *, coplanarity_tol: Optional[float] = None) -> Optional[AreaMeasurement]:
        """当点数 >= 3 时，计算当前闭合轮廓面积并检查共面性与自交"""
        if len(self._points) < 3:
            return None
        tol = self._coplanarity_tol if coplanarity_tol is None else float(coplanarity_tol)
        return compute_polygon_area_measurement([pt.position for pt in self._points], coplanarity_tol=tol)

    def scaled_distance(self, value: float) -> float:
        return float(value) * self._unit_scale

    def scaled_area(self, value: float) -> float:
        return float(value) * (self._unit_scale * self._unit_scale)

    def format_distance(self, value: float) -> str:
        val = self.scaled_distance(value)
        return f"{val:.3f} {self._unit}".strip() if self._unit else f"{val:.3f}"

    def format_area(self, value: float) -> str:
        val = self.scaled_area(value)
        suffix = f"{self._unit}²" if self._unit else "场景单位²"
        return f"{val:.3f} {suffix}"

    def summary(self) -> Dict[str, Any]:
        last_delta = self._segments[-1].delta if self._segments else (0.0, 0.0, 0.0)
        angle = self.angle_measurement() if self._measurement_mode == "angle" else None
        area = self.area_measurement() if self._measurement_mode == "area" else None
        warnings: List[str] = []
        if angle is not None and angle.warning:
            warnings.append(angle.warning)
        if area is not None:
            warnings.extend(area.warnings)
        return {
            "active": self._active,
            "measurement_mode": self._measurement_mode,
            "pick_mode": self._pick_mode.value,
            "point_count": len(self._points),
            "segment_count": len(self._segments),
            "total_distance": self.total_distance,
            "scaled_total_distance": self.scaled_distance(self.total_distance),
            "formatted_total": self.format_distance(self.total_distance),
            "last_delta": last_delta,
            "unit": self._unit,
            "unit_display": self.unit_display,
            "unit_scale": self._unit_scale,
            "unit_source": self._unit_source,
            "angle": angle,
            "area": area,
            "formatted_area": self.format_area(area.area) if area is not None else "",
            "warnings": warnings,
            "last_pick": self._last_pick_result,
            "points": list(self._points),
            "segments": list(self._segments),
        }

    def _emit_change(self) -> None:
        snap = self.summary()
        self.measurementChanged.emit(snap)
        sv = self._active_scene()
        if sv is not None and not self._destroyed:
            try:
                sv.measurementChanged.emit(snap)
            except RuntimeError:
                self._scene_view = None
                self._scene_destroyed_slot = None

    def _clear_overlays(self) -> None:
        sv = self._active_scene()
        if sv is not None and not sv.is_degraded and sv.canvas is not None:
            for vid in self._overlay_visual_ids:
                try:
                    sv.canvas.remove_visual(vid)
                except Exception:
                    pass
        self._overlay_visual_ids.clear()

    def _sync_overlays(self) -> None:
        self._clear_overlays()
        sv = self._active_scene()
        if sv is None or sv.is_degraded or sv.canvas is None or not self._points:
            return

        # 覆盖对象直接挂载于 canvas，不进入 _layers，因此不会影响 fit_visible
        coords = np.array([pt.position for pt in self._points], dtype=np.float32)
        pt_vid = sv.add_points(coords, colors=(1.0, 0.35, 0.2, 1.0), sizes=8.0, symbol="disc")
        if pt_vid:
            self._overlay_visual_ids.append(pt_vid)

        if len(coords) >= 2:
            line_coords = coords
            if self._measurement_mode == "area" and len(coords) >= 3:
                line_coords = np.vstack([coords, coords[0:1]])
            line_vid = sv.add_line3d(line_coords, color=(1.0, 0.6, 0.1, 1.0), width=2.0)
            if line_vid:
                self._overlay_visual_ids.append(line_vid)

        for idx, pt in enumerate(self._points):
            approx_tag = " [近似]" if pt.approximate else ""
            t_vid = sv.add_text3d(
                f"P{idx + 1} ({pt.position[0]:.2f}, {pt.position[1]:.2f}, {pt.position[2]:.2f}){approx_tag}",
                pt.position,
                font_size=10,
                color=(1.0, 0.45, 0.2, 1.0),
            )
            if t_vid:
                self._overlay_visual_ids.append(t_vid)

        if self._measurement_mode == "distance":
            for seg in self._segments:
                mid = (
                    (seg.start[0] + seg.end[0]) * 0.5,
                    (seg.start[1] + seg.end[1]) * 0.5,
                    (seg.start[2] + seg.end[2]) * 0.5,
                )
                s_vid = sv.add_text3d(
                    self.format_distance(seg.distance),
                    mid,
                    font_size=11,
                    color=(1.0, 0.85, 0.2, 1.0),
                )
                if s_vid:
                    self._overlay_visual_ids.append(s_vid)
        elif self._measurement_mode == "angle":
            ang = self.angle_measurement()
            if ang is not None and ang.valid:
                a_vid = sv.add_text3d(
                    f"{ang.angle_deg:.2f}°",
                    ang.point_b,
                    font_size=12,
                    color=(0.3, 0.9, 1.0, 1.0),
                )
                if a_vid:
                    self._overlay_visual_ids.append(a_vid)
        elif self._measurement_mode == "area":
            ar = self.area_measurement()
            if ar is not None:
                warn_tag = " ⚠" if ar.warnings else ""
                a_vid = sv.add_text3d(
                    f"{self.format_area(ar.area)}{warn_tag}",
                    ar.centroid,
                    font_size=12,
                    color=(0.4, 1.0, 0.5, 1.0),
                )
                if a_vid:
                    self._overlay_visual_ids.append(a_vid)

    def destroy(self) -> None:
        """安全释放覆盖对象与场景引用（可重复调用）"""
        if self._destroyed:
            return
        self._destroyed = True
        self.unbind_scene()
        self._picker.destroy()
        self._points.clear()
        self._segments.clear()
        self._last_pick_result = None
