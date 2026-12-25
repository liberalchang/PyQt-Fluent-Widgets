# coding:utf-8
"""
M15 真实表面拾取器与射线/投影计算模块

提供不依赖 OpenGL 上下文即可验证的纯几何求交核心，以及面向 VispySceneView 的
真实网格、图片平面与点云拾取控制器 SurfacePicker：
- 支持透视与正交投影（含逻辑像素、DPR 与 Y 轴翻转约定）
- 网格/图片平面：世界射线 → 图层逆变换 → 局部 AABB 剪枝 → 向量化 Möller–Trumbore
  → 剖切过滤 → 世界坐标与逆转置法向量 → 正向世界距离比较（支持非均匀缩放）
- 点云：屏幕像素半径候选搜索、可见性/剖切过滤、深度优先消歧、保留原始索引、
  粗层/采样近似标记与精细块请求标识
- 显式控制隐藏层、不可选层、透明层、背面剔除与剖切面规则
- 相机版本追踪：视角变化后丢弃过期拾取请求
- 未命中返回 PickResult.miss(...)，绝不静默退回 Z=0 平面
"""

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Tuple, Union
import weakref

import numpy as np
from PySide6.QtCore import QObject, Signal

from .scene_assets import (
    ImagePlaneData,
    MeshData,
    PointCloudData,
    SceneAsset,
    transform_points,
)
from .scene_view import VispySceneView, is_scene_alive


class PickMode(Enum):
    """拾取模式"""

    PLANE = "plane"
    MESH = "mesh"
    POINTCLOUD = "pointcloud"
    SURFACE = "surface"
    AUTO = "auto"


class PickPrecision(Enum):
    """拾取精度等级"""

    EXACT = "exact"
    APPROXIMATE = "approximate"
    PLANE = "plane"
    NONE = "none"


@dataclass(frozen=True)
class Ray:
    """世界/局部空间三维射线（direction 为单位向量）"""

    origin: Tuple[float, float, float]
    direction: Tuple[float, float, float]
    is_orthographic: bool = False

    def __post_init__(self):
        o = np.asarray(self.origin, dtype=np.float64)
        d = np.asarray(self.direction, dtype=np.float64)
        if o.shape != (3,) or d.shape != (3,):
            raise ValueError("Ray origin/direction 必须为长度为 3 的向量")
        if not (np.isfinite(o).all() and np.isfinite(d).all()):
            raise ValueError("Ray origin/direction 必须为有限值")
        norm = float(np.linalg.norm(d))
        if norm < 1e-12:
            raise ValueError("Ray direction 长度不能为 0")
        d = d / norm
        object.__setattr__(self, "origin", (float(o[0]), float(o[1]), float(o[2])))
        object.__setattr__(self, "direction", (float(d[0]), float(d[1]), float(d[2])))

    def point_at(self, t: float) -> Tuple[float, float, float]:
        return (
            self.origin[0] + self.direction[0] * t,
            self.origin[1] + self.direction[1] * t,
            self.origin[2] + self.direction[2] * t,
        )


@dataclass(frozen=True)
class ClipPlane:
    """半空间剖切面：保留 dot(p - point, normal) >= 0 的一侧"""

    point: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    normal: Tuple[float, float, float] = (0.0, 0.0, 1.0)
    name: str = ""
    enabled: bool = True

    def __post_init__(self):
        p = np.asarray(self.point, dtype=np.float64)
        n = np.asarray(self.normal, dtype=np.float64)
        if p.shape != (3,) or n.shape != (3,):
            raise ValueError("ClipPlane point/normal 必须为长度为 3 的向量")
        if not (np.isfinite(p).all() and np.isfinite(n).all()):
            raise ValueError("ClipPlane point/normal 必须为有限值")
        norm = float(np.linalg.norm(n))
        if norm < 1e-12:
            raise ValueError("ClipPlane normal 长度不能为 0")
        n = n / norm
        object.__setattr__(self, "point", (float(p[0]), float(p[1]), float(p[2])))
        object.__setattr__(self, "normal", (float(n[0]), float(n[1]), float(n[2])))

    def signed_distance(self, xyz: Sequence[float]) -> float:
        return (
            (float(xyz[0]) - self.point[0]) * self.normal[0]
            + (float(xyz[1]) - self.point[1]) * self.normal[1]
            + (float(xyz[2]) - self.point[2]) * self.normal[2]
        )

    def keeps(self, xyz: Sequence[float], eps: float = 1e-9) -> bool:
        if not self.enabled:
            return True
        return self.signed_distance(xyz) >= -eps

    def flipped(self) -> "ClipPlane":
        return ClipPlane(
            point=self.point,
            normal=(-self.normal[0], -self.normal[1], -self.normal[2]),
            name=self.name,
            enabled=self.enabled,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "point": list(self.point),
            "normal": list(self.normal),
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ClipPlane":
        return cls(
            point=tuple(float(v) for v in data.get("point", (0.0, 0.0, 0.0))),
            normal=tuple(float(v) for v in data.get("normal", (0.0, 0.0, 1.0))),
            name=str(data.get("name", "")),
            enabled=bool(data.get("enabled", True)),
        )


@dataclass(frozen=True)
class PickOptions:
    """拾取规则配置"""

    mode: PickMode = PickMode.AUTO
    point_radius_px: float = 8.0
    point_depth_bias_px: float = 2.0
    include_translucent: bool = False
    include_image_planes: bool = True
    include_hidden: bool = False
    excluded_layer_ids: FrozenSet[str] = field(default_factory=frozenset)
    selectable_layer_ids: Optional[FrozenSet[str]] = None
    clip_planes: Tuple[ClipPlane, ...] = ()
    plane_z: float = 0.0
    backface_culling: bool = False
    max_distance: float = math.inf
    require_camera_version: Optional[int] = None
    approximate_if_sampled: bool = True


@dataclass
class PickResult:
    """统一拾取结果对象"""

    hit: bool
    mode: PickMode = PickMode.AUTO
    layer_id: str = ""
    submesh_index: int = -1
    primitive_index: int = -1
    raw_point_index: Optional[int] = None
    position: Optional[Tuple[float, float, float]] = None
    local_position: Optional[Tuple[float, float, float]] = None
    normal: Optional[Tuple[float, float, float]] = None
    distance: float = math.inf
    screen_distance_px: float = math.inf
    precision: PickPrecision = PickPrecision.NONE
    approximate: bool = False
    refine_requested: bool = False
    translucent: bool = False
    barycentric: Optional[Tuple[float, float, float]] = None
    camera_version: int = 0
    reason: str = ""
    meta: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def miss(
        cls,
        mode: PickMode = PickMode.AUTO,
        *,
        reason: str = "miss",
        camera_version: int = 0,
    ) -> "PickResult":
        return cls(
            hit=False,
            mode=mode,
            precision=PickPrecision.NONE,
            reason=reason,
            camera_version=int(camera_version),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hit": self.hit,
            "mode": self.mode.value,
            "layer_id": self.layer_id,
            "submesh_index": self.submesh_index,
            "primitive_index": self.primitive_index,
            "raw_point_index": self.raw_point_index,
            "position": list(self.position) if self.position is not None else None,
            "local_position": list(self.local_position) if self.local_position is not None else None,
            "normal": list(self.normal) if self.normal is not None else None,
            "distance": self.distance if math.isfinite(self.distance) else None,
            "screen_distance_px": (
                self.screen_distance_px if math.isfinite(self.screen_distance_px) else None
            ),
            "precision": self.precision.value,
            "approximate": self.approximate,
            "refine_requested": self.refine_requested,
            "translucent": self.translucent,
            "barycentric": list(self.barycentric) if self.barycentric is not None else None,
            "camera_version": self.camera_version,
            "reason": self.reason,
            "meta": dict(self.meta),
        }


@dataclass
class BoxSelectResult:
    """框选结果"""

    layer_hits: Dict[str, List[int]] = field(default_factory=dict)
    layer_ids: List[str] = field(default_factory=list)
    rect_qt: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    total_count: int = 0
    camera_version: int = 0
    reason: str = ""


# ==================== 纯数学几何工具 ====================


def normalize_pick_mode(mode: Union[PickMode, str]) -> PickMode:
    if isinstance(mode, PickMode):
        return mode
    return PickMode(str(mode).lower())


def qt_to_viewport_xy(
    screen_x: float,
    screen_y: float,
    viewport_width: float,
    viewport_height: float,
    device_pixel_ratio: float = 1.0,
    *,
    origin_top_left: bool = False,
) -> Tuple[float, float]:
    """将 Qt 左上原点逻辑像素转为视口物理像素坐标。

    origin_top_left=False（默认）执行 Y 轴翻转，与 measure_tool.qt_to_viewport_coords 一致；
    origin_top_left=True 保留左上原点（适配 Vispy view.scene.transform 内部约定）。
    """
    dpr = max(1e-6, float(device_pixel_ratio))
    px = float(screen_x) * dpr
    py_top = float(screen_y) * dpr
    if origin_top_left:
        return (px, py_top)
    vp_h = max(1.0, float(viewport_height)) * dpr
    return (px, vp_h - py_top)


def screen_to_world_ray(
    screen_x: float,
    screen_y: float,
    viewport_width: float,
    viewport_height: float,
    unproject_fn: Callable[[Tuple[float, float, float, float]], Sequence[float]],
    *,
    device_pixel_ratio: float = 1.0,
    origin_top_left: bool = False,
    near_z: float = 0.0,
    far_z: float = 1.0,
) -> Optional[Ray]:
    """纯函数：通过反投影函数构建世界射线（同时支持透视与正交）"""
    if viewport_width <= 0 or viewport_height <= 0:
        return None
    vx, vy = qt_to_viewport_xy(
        screen_x,
        screen_y,
        viewport_width,
        viewport_height,
        device_pixel_ratio=device_pixel_ratio,
        origin_top_left=origin_top_left,
    )
    near = unproject_fn((vx, vy, float(near_z), 1.0))
    far = unproject_fn((vx, vy, float(far_z), 1.0))
    if len(near) < 3 or len(far) < 3:
        return None
    nw = float(near[3]) if len(near) >= 4 else 1.0
    fw = float(far[3]) if len(far) >= 4 else 1.0
    if abs(nw) < 1e-12 or abs(fw) < 1e-12:
        return None
    n = np.asarray(near[:3], dtype=np.float64) / nw
    f = np.asarray(far[:3], dtype=np.float64) / fw
    diff = f - n
    if not (np.isfinite(n).all() and np.isfinite(f).all()):
        return None
    norm = float(np.linalg.norm(diff))
    if norm < 1e-12:
        return None
    d = diff / norm
    # 探测相邻像素判断正交/透视（若未给出额外信息默认 False）
    return Ray(
        origin=(float(n[0]), float(n[1]), float(n[2])),
        direction=(float(d[0]), float(d[1]), float(d[2])),
        is_orthographic=False,
    )


def ray_aabb_intersect(
    origin: Sequence[float],
    direction: Sequence[float],
    bounds_min: Sequence[float],
    bounds_max: Sequence[float],
    *,
    t_min_limit: float = 0.0,
    t_max_limit: float = math.inf,
) -> Optional[Tuple[float, float]]:
    """Slab 方法射线-AABB 相交测试；无交点返回 None，否则返回 (t_enter, t_exit)"""
    o = np.asarray(origin, dtype=np.float64)
    d = np.asarray(direction, dtype=np.float64)
    bmin = np.asarray(bounds_min, dtype=np.float64)
    bmax = np.asarray(bounds_max, dtype=np.float64)
    if not (np.isfinite(bmin).all() and np.isfinite(bmax).all()):
        return None

    tmin = float(t_min_limit)
    tmax = float(t_max_limit)
    for axis in range(3):
        da = d[axis]
        if abs(da) < 1e-12:
            if o[axis] < bmin[axis] - 1e-9 or o[axis] > bmax[axis] + 1e-9:
                return None
        else:
            inv_d = 1.0 / da
            t0 = (bmin[axis] - o[axis]) * inv_d
            t1 = (bmax[axis] - o[axis]) * inv_d
            if t0 > t1:
                t0, t1 = t1, t0
            if t0 > tmin:
                tmin = t0
            if t1 < tmax:
                tmax = t1
            if tmin > tmax + 1e-12:
                return None
    if tmax < max(0.0, t_min_limit) - 1e-12:
        return None
    return (tmin, tmax)


def ray_triangles_intersect_all(
    origin: Sequence[float],
    direction: Sequence[float],
    vertices: np.ndarray,
    faces: np.ndarray,
    *,
    backface_culling: bool = False,
    t_min: float = 1e-9,
    eps: float = 1e-9,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """向量化 Möller–Trumbore 求交，返回全部正向命中的候选集合。

    Returns:
        (face_indices, t_values, barycentrics, hit_points, face_normals)
        均为局部坐标系下的 NumPy 数组。
    """
    empty_idx = np.empty((0,), dtype=np.int32)
    empty_t = np.empty((0,), dtype=np.float64)
    empty_v3 = np.empty((0, 3), dtype=np.float64)

    v = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int32)
    if v.ndim != 2 or v.shape[1] != 3 or f.ndim != 2 or f.shape[1] != 3 or len(f) == 0:
        return empty_idx, empty_t, empty_v3, empty_v3, empty_v3

    o = np.asarray(origin, dtype=np.float64)
    d = np.asarray(direction, dtype=np.float64)

    valid_f = (f >= 0).all(axis=1) & (f < len(v)).all(axis=1)
    if not valid_f.any():
        return empty_idx, empty_t, empty_v3, empty_v3, empty_v3
    cand_indices = np.nonzero(valid_f)[0].astype(np.int32)
    ff = f[cand_indices]

    v0 = v[ff[:, 0]]
    v1 = v[ff[:, 1]]
    v2 = v[ff[:, 2]]
    edge1 = v1 - v0
    edge2 = v2 - v0

    h = np.cross(d[None, :], edge2)
    det = np.einsum("ij,ij->i", edge1, h)
    if backface_culling:
        mask = det > eps
    else:
        mask = np.abs(det) > eps
    if not mask.any():
        return empty_idx, empty_t, empty_v3, empty_v3, empty_v3

    inv_det = np.zeros_like(det)
    inv_det[mask] = 1.0 / det[mask]

    s = o[None, :] - v0
    u = np.einsum("ij,ij->i", s, h) * inv_det
    mask &= (u >= -eps) & (u <= 1.0 + eps)
    if not mask.any():
        return empty_idx, empty_t, empty_v3, empty_v3, empty_v3

    q = np.cross(s, edge1)
    vv = np.einsum("ij,ij->i", d[None, :], q) * inv_det
    mask &= (vv >= -eps) & (u + vv <= 1.0 + eps)
    if not mask.any():
        return empty_idx, empty_t, empty_v3, empty_v3, empty_v3

    t = np.einsum("ij,ij->i", edge2, q) * inv_det
    mask &= np.isfinite(t) & (t >= float(t_min))
    if not mask.any():
        return empty_idx, empty_t, empty_v3, empty_v3, empty_v3

    hit_idx = cand_indices[mask]
    hit_t = t[mask]
    hit_u = np.clip(u[mask], 0.0, 1.0)
    hit_v = np.clip(vv[mask], 0.0, 1.0)
    hit_w = np.clip(1.0 - hit_u - hit_v, 0.0, 1.0)
    bary = np.column_stack((hit_w, hit_u, hit_v))
    hit_pts = o[None, :] + hit_t[:, None] * d[None, :]

    raw_normals = np.cross(edge1[mask], edge2[mask])
    norms = np.linalg.norm(raw_normals, axis=1, keepdims=True)
    safe = norms[:, 0] > 1e-12
    normals = np.zeros_like(raw_normals)
    normals[safe] = raw_normals[safe] / norms[safe]

    return hit_idx, hit_t, bary, hit_pts, normals


def ray_triangles_intersect(
    origin: Sequence[float],
    direction: Sequence[float],
    vertices: np.ndarray,
    faces: np.ndarray,
    *,
    backface_culling: bool = False,
    t_min: float = 1e-9,
    eps: float = 1e-9,
) -> Optional[Tuple[int, float, Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]]:
    """返回最近的正向三角形交点：(face_idx, t, barycentric, local_pos, local_normal)"""
    hit_idx, hit_t, bary, hit_pts, normals = ray_triangles_intersect_all(
        origin,
        direction,
        vertices,
        faces,
        backface_culling=backface_culling,
        t_min=t_min,
        eps=eps,
    )
    if len(hit_idx) == 0:
        return None
    best = int(np.argmin(hit_t))
    return (
        int(hit_idx[best]),
        float(hit_t[best]),
        (float(bary[best, 0]), float(bary[best, 1]), float(bary[best, 2])),
        (float(hit_pts[best, 0]), float(hit_pts[best, 1]), float(hit_pts[best, 2])),
        (float(normals[best, 0]), float(normals[best, 1]), float(normals[best, 2])),
    )


def transform_normal_to_world(
    local_normal: Sequence[float],
    model_matrix: np.ndarray,
) -> Optional[Tuple[float, float, float]]:
    """使用线性部分逆转置 (M_3x3^-1)^T 将局部法向量变换到世界空间（兼容非均匀缩放）"""
    n = np.asarray(local_normal, dtype=np.float64)
    if float(np.linalg.norm(n)) < 1e-12:
        return None
    linear = np.asarray(model_matrix, dtype=np.float64)[:3, :3]
    try:
        inv_t = np.linalg.inv(linear).T
    except np.linalg.LinAlgError:
        return None
    wn = inv_t @ n
    norm = float(np.linalg.norm(wn))
    if not np.isfinite(wn).all() or norm < 1e-12:
        return None
    wn /= norm
    return (float(wn[0]), float(wn[1]), float(wn[2]))


def is_point_clipped(
    world_point: Sequence[float],
    clip_planes: Sequence[ClipPlane],
    eps: float = 1e-9,
) -> bool:
    for plane in clip_planes:
        if plane.enabled and not plane.keeps(world_point, eps=eps):
            return True
    return False


def filter_points_by_clip_planes(
    world_points: np.ndarray,
    clip_planes: Sequence[ClipPlane],
    eps: float = 1e-9,
) -> np.ndarray:
    """返回保留点的布尔掩码（True 表示未被剖切）"""
    pts = np.asarray(world_points, dtype=np.float64)
    if pts.size == 0:
        return np.zeros((0,), dtype=bool)
    keep = np.isfinite(pts).all(axis=1)
    for plane in clip_planes:
        if not plane.enabled:
            continue
        p0 = np.asarray(plane.point, dtype=np.float64)
        n = np.asarray(plane.normal, dtype=np.float64)
        sd = (pts - p0[None, :]) @ n
        keep &= sd >= -eps
    return keep


def pick_mesh_ray(
    world_ray: Ray,
    vertices: np.ndarray,
    faces: np.ndarray,
    model_matrix: Optional[np.ndarray] = None,
    *,
    layer_id: str = "",
    submesh_index: int = 0,
    bounds: Optional[np.ndarray] = None,
    clip_planes: Sequence[ClipPlane] = (),
    backface_culling: bool = False,
    translucent: bool = False,
    max_distance: float = math.inf,
    camera_version: int = 0,
) -> PickResult:
    """对单个三角网格执行完整世界射线拾取（支持仿射/非均匀缩放、剖切、法向量逆转置）"""
    mat = np.eye(4, dtype=np.float64) if model_matrix is None else np.asarray(model_matrix, dtype=np.float64)
    try:
        inv_mat = np.linalg.inv(mat)
    except np.linalg.LinAlgError:
        return PickResult.miss(PickMode.MESH, reason="singular_transform", camera_version=camera_version)

    # 射线变换到局部空间（方向保持与世界单位射线一致的缩放系数，便于 AABB 剪枝后直接换回世界距离）
    o_w = np.asarray(world_ray.origin, dtype=np.float64)
    d_w = np.asarray(world_ray.direction, dtype=np.float64)
    o_l = (inv_mat[:3, :3] @ o_w) + inv_mat[:3, 3]
    d_l_raw = inv_mat[:3, :3] @ d_w
    d_l_norm = float(np.linalg.norm(d_l_raw))
    if not (np.isfinite(o_l).all() and np.isfinite(d_l_raw).all()) or d_l_norm < 1e-12:
        return PickResult.miss(PickMode.MESH, reason="singular_transform", camera_version=camera_version)
    d_l = d_l_raw / d_l_norm

    # 先用局部包围盒快速剔除
    v = np.asarray(vertices, dtype=np.float64)
    if v.ndim != 2 or v.shape[1] != 3 or len(v) == 0:
        return PickResult.miss(PickMode.MESH, reason="empty_mesh", camera_version=camera_version)
    if bounds is None:
        finite = np.isfinite(v).all(axis=1)
        if not finite.any():
            return PickResult.miss(PickMode.MESH, reason="empty_mesh", camera_version=camera_version)
        valid_v = v[finite]
        bmin, bmax = valid_v.min(axis=0), valid_v.max(axis=0)
    else:
        b = np.asarray(bounds, dtype=np.float64)
        bmin, bmax = b[0], b[1]

    if ray_aabb_intersect(o_l, d_l, bmin, bmax, t_min_limit=0.0) is None:
        return PickResult.miss(PickMode.MESH, reason="miss", camera_version=camera_version)

    # 先取全部候选，再剔除被剖切掉的交点，从而能穿透剖切面命中后层表面
    hit_idx, hit_t_local, bary, hit_pts_local, normals_local = ray_triangles_intersect_all(
        o_l,
        d_l,
        v,
        faces,
        backface_culling=backface_culling,
        t_min=1e-9,
    )
    if len(hit_idx) == 0:
        return PickResult.miss(PickMode.MESH, reason="miss", camera_version=camera_version)

    world_pts = transform_points(hit_pts_local, mat)
    world_dists = (world_pts - o_w[None, :]) @ d_w
    keep = np.isfinite(world_pts).all(axis=1) & (world_dists > 1e-9) & (world_dists <= float(max_distance))
    if clip_planes:
        keep &= filter_points_by_clip_planes(world_pts, clip_planes)
    if not keep.any():
        reason = "clipped" if clip_planes else "miss"
        return PickResult.miss(PickMode.MESH, reason=reason, camera_version=camera_version)

    kept_indices = np.nonzero(keep)[0]
    best_rel = kept_indices[int(np.argmin(world_dists[kept_indices]))]

    face_index = int(hit_idx[best_rel])
    world_pos = (
        float(world_pts[best_rel, 0]),
        float(world_pts[best_rel, 1]),
        float(world_pts[best_rel, 2]),
    )
    local_pos = (
        float(hit_pts_local[best_rel, 0]),
        float(hit_pts_local[best_rel, 1]),
        float(hit_pts_local[best_rel, 2]),
    )
    w_norm = transform_normal_to_world(normals_local[best_rel], mat)
    # 双面拾取时确保法向量面向射线来向（更符合测量/标注朝向）
    if not backface_culling and w_norm is not None:
        if (w_norm[0] * d_w[0] + w_norm[1] * d_w[1] + w_norm[2] * d_w[2]) > 0.0:
            w_norm = (-w_norm[0], -w_norm[1], -w_norm[2])

    return PickResult(
        hit=True,
        mode=PickMode.MESH,
        layer_id=layer_id,
        submesh_index=submesh_index,
        primitive_index=face_index,
        position=world_pos,
        local_position=local_pos,
        normal=w_norm,
        distance=float(world_dists[best_rel]),
        precision=PickPrecision.EXACT,
        approximate=False,
        translucent=bool(translucent),
        barycentric=(
            float(bary[best_rel, 0]),
            float(bary[best_rel, 1]),
            float(bary[best_rel, 2]),
        ),
        camera_version=int(camera_version),
        reason="hit",
    )


def pick_image_plane_ray(
    world_ray: Ray,
    corners: np.ndarray,
    model_matrix: Optional[np.ndarray] = None,
    *,
    layer_id: str = "",
    clip_planes: Sequence[ClipPlane] = (),
    backface_culling: bool = False,
    translucent: bool = False,
    max_distance: float = math.inf,
    camera_version: int = 0,
) -> PickResult:
    """对图片平面四角 (BL, BR, TR, TL) 执行精确双三角形射线求交"""
    c = np.asarray(corners, dtype=np.float64)
    if c.shape != (4, 3):
        return PickResult.miss(PickMode.MESH, reason="invalid_corners", camera_version=camera_version)
    faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
    res = pick_mesh_ray(
        world_ray,
        c,
        faces,
        model_matrix=model_matrix,
        layer_id=layer_id,
        submesh_index=0,
        clip_planes=clip_planes,
        backface_culling=backface_culling,
        translucent=translucent,
        max_distance=max_distance,
        camera_version=camera_version,
    )
    if res.hit:
        res.meta["geometry_kind"] = "image_plane"
    return res


def pick_pointcloud_screen(
    screen_x: float,
    screen_y: float,
    points_local: np.ndarray,
    project_world_to_screen_fn: Callable[[np.ndarray], Tuple[np.ndarray, np.ndarray, np.ndarray]],
    model_matrix: Optional[np.ndarray] = None,
    *,
    layer_id: str = "",
    world_ray: Optional[Ray] = None,
    radius_px: float = 8.0,
    depth_bias_px: float = 2.0,
    clip_planes: Sequence[ClipPlane] = (),
    sample_step: int = 1,
    original_indices: Optional[Sequence[int]] = None,
    is_coarse: bool = False,
    approximate_if_sampled: bool = True,
    max_distance: float = math.inf,
    camera_version: int = 0,
) -> PickResult:
    """基于屏幕像素半径的点云拾取（支持 DPR 逻辑坐标、深度消歧、原始索引与粗层标记）。

    project_world_to_screen_fn(world_pts_Nx3) -> (screen_xy_logical_Nx2, depth_N, valid_mask_N)
    其中 depth 越小越靠近相机，valid_mask 标记在视锥前向且有限的点。
    """
    pts = np.asarray(points_local, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 3 or len(pts) == 0:
        return PickResult.miss(PickMode.POINTCLOUD, reason="empty_pointcloud", camera_version=camera_version)

    mat = np.eye(4, dtype=np.float64) if model_matrix is None else np.asarray(model_matrix, dtype=np.float64)
    world_pts = transform_points(pts, mat)
    keep = np.isfinite(world_pts).all(axis=1)
    if clip_planes:
        keep &= filter_points_by_clip_planes(world_pts, clip_planes)
    if not keep.any():
        return PickResult.miss(
            PickMode.POINTCLOUD,
            reason="clipped" if clip_planes else "miss",
            camera_version=camera_version,
        )

    keep_indices = np.nonzero(keep)[0]
    world_kept = world_pts[keep_indices]
    screen_xy, depths, valid = project_world_to_screen_fn(world_kept)
    screen_xy = np.asarray(screen_xy, dtype=np.float64)
    depths = np.asarray(depths, dtype=np.float64)
    valid = np.asarray(valid, dtype=bool) & np.isfinite(depths) & np.isfinite(screen_xy).all(axis=1)
    if not valid.any():
        return PickResult.miss(PickMode.POINTCLOUD, reason="miss", camera_version=camera_version)

    dx = screen_xy[:, 0] - float(screen_x)
    dy = screen_xy[:, 1] - float(screen_y)
    px_dist = np.hypot(dx, dy)
    rad = max(0.0, float(radius_px))
    cand_mask = valid & (px_dist <= rad)

    if world_ray is not None:
        o_w = np.asarray(world_ray.origin, dtype=np.float64)
        d_w = np.asarray(world_ray.direction, dtype=np.float64)
        ray_dists = (world_kept - o_w[None, :]) @ d_w
        cand_mask &= (ray_dists >= -1e-9) & (ray_dists <= float(max_distance))
    else:
        ray_dists = depths

    if not cand_mask.any():
        return PickResult.miss(PickMode.POINTCLOUD, reason="miss", camera_version=camera_version)

    cand_rel = np.nonzero(cand_mask)[0]
    cand_px = px_dist[cand_rel]
    cand_depths = depths[cand_rel]

    # 先按屏幕距离接近最优者分组（depth_bias_px 容差内），组内取最靠近相机的点
    min_px = float(np.min(cand_px))
    front_group = cand_rel[cand_px <= min_px + max(0.0, float(depth_bias_px))]
    best_rel = front_group[int(np.argmin(depths[front_group]))]

    local_idx = int(keep_indices[best_rel])
    step = max(1, int(sample_step))
    if original_indices is not None and local_idx < len(original_indices):
        raw_idx = int(original_indices[local_idx])
    else:
        raw_idx = local_idx * step

    approx = bool(is_coarse or (approximate_if_sampled and step > 1))
    dist_val = float(ray_dists[best_rel])
    if world_ray is None or not math.isfinite(dist_val):
        dist_val = float(cand_depths[0]) if len(cand_depths) else math.inf

    return PickResult(
        hit=True,
        mode=PickMode.POINTCLOUD,
        layer_id=layer_id,
        submesh_index=0,
        primitive_index=local_idx,
        raw_point_index=raw_idx,
        position=(
            float(world_kept[best_rel, 0]),
            float(world_kept[best_rel, 1]),
            float(world_kept[best_rel, 2]),
        ),
        local_position=(
            float(pts[local_idx, 0]),
            float(pts[local_idx, 1]),
            float(pts[local_idx, 2]),
        ),
        normal=None,
        distance=dist_val,
        screen_distance_px=float(px_dist[best_rel]),
        precision=PickPrecision.APPROXIMATE if approx else PickPrecision.EXACT,
        approximate=approx,
        refine_requested=bool(is_coarse),
        camera_version=int(camera_version),
        reason="hit",
        meta={
            "sample_step": step,
            "candidate_count": int(len(cand_rel)),
        },
    )


def ray_plane_z_intersect(
    world_ray: Ray,
    plane_z: float = 0.0,
    *,
    camera_version: int = 0,
) -> PickResult:
    """世界射线与水平面 Z=plane_z 求交（平行射线返回 miss，绝不生成伪点）"""
    dz = world_ray.direction[2]
    if abs(dz) < 1e-8:
        return PickResult.miss(PickMode.PLANE, reason="parallel_ray", camera_version=camera_version)
    t = (float(plane_z) - world_ray.origin[2]) / dz
    if not math.isfinite(t) or t < -1e-9:
        return PickResult.miss(PickMode.PLANE, reason="behind_camera", camera_version=camera_version)
    pos = world_ray.point_at(t)
    if not all(math.isfinite(v) for v in pos):
        return PickResult.miss(PickMode.PLANE, reason="non_finite", camera_version=camera_version)
    normal = (0.0, 0.0, 1.0) if dz < 0.0 else (0.0, 0.0, -1.0)
    return PickResult(
        hit=True,
        mode=PickMode.PLANE,
        position=pos,
        local_position=pos,
        normal=normal,
        distance=float(max(0.0, t)),
        precision=PickPrecision.PLANE,
        approximate=False,
        camera_version=int(camera_version),
        reason="hit",
        meta={"plane_z": float(plane_z)},
    )


# ==================== VispySceneView 相机数学桥 ====================


def _camera_basis_and_frustum(scene_view: VispySceneView) -> Optional[Dict[str, Any]]:
    """从 VispySceneView 的真实 Vispy 相机提取 float64 精确射线/投影参数。

    支持透视（fov > 0）与正交（fov == 0），避免 float32 逆投影矩阵在远平面精度损失。
    """
    if scene_view is None or scene_view.is_degraded or scene_view.canvas is None:
        return None
    view = getattr(scene_view.canvas, "view", None)
    if view is None or getattr(view, "camera", None) is None:
        return None
    cam = view.camera
    ct = getattr(cam, "transform", None)
    if ct is None:
        return None

    # 逻辑视口尺寸（Qt 控件坐标）
    vp_w = float(scene_view.width()) if hasattr(scene_view, "width") else 0.0
    vp_h = float(scene_view.height()) if hasattr(scene_view, "height") else 0.0
    if vp_w <= 0.0 or vp_h <= 0.0:
        canvas_obj = getattr(scene_view.canvas, "canvas", None)
        if canvas_obj is not None:
            size = getattr(canvas_obj, "size", (0, 0))
            dpr = float(scene_view.devicePixelRatioF()) if hasattr(scene_view, "devicePixelRatioF") else 1.0
            vp_w = float(size[0]) / max(1e-6, dpr)
            vp_h = float(size[1]) / max(1e-6, dpr)
    if vp_w <= 0.0 or vp_h <= 0.0:
        return None

    fov = float(getattr(cam, "fov", 45.0) or 0.0)
    is_ortho = fov <= 1e-6
    distance = float(getattr(cam, "distance", 100.0) or 100.0)
    scale_factor = float(getattr(cam, "scale_factor", 1.0) or 1.0)
    aspect = vp_w / vp_h

    # camera.transform maps camera space -> world space (scene space)
    o0 = np.asarray(ct.map((0.0, 0.0, 0.0, 1.0)), dtype=np.float64)
    ox = np.asarray(ct.map((1.0, 0.0, 0.0, 1.0)), dtype=np.float64)
    oy = np.asarray(ct.map((0.0, 1.0, 0.0, 1.0)), dtype=np.float64)
    oz = np.asarray(ct.map((0.0, 0.0, 1.0, 1.0)), dtype=np.float64)
    if abs(o0[3]) < 1e-12:
        return None
    origin = o0[:3] / o0[3]
    right = ox[:3] / (ox[3] if abs(ox[3]) > 1e-12 else 1.0) - origin
    up = oy[:3] / (oy[3] if abs(oy[3]) > 1e-12 else 1.0) - origin
    back = oz[:3] / (oz[3] if abs(oz[3]) > 1e-12 else 1.0) - origin
    rn, un, bn = np.linalg.norm(right), np.linalg.norm(up), np.linalg.norm(back)
    if rn < 1e-12 or un < 1e-12 or bn < 1e-12:
        return None
    right /= rn
    up /= un
    back /= bn

    if is_ortho:
        half_h = max(1e-9, scale_factor * 0.5)
    else:
        half_h = math.tan(math.radians(max(0.1, min(179.0, fov))) * 0.5)
    half_w = half_h * aspect

    return {
        "vp_w": vp_w,
        "vp_h": vp_h,
        "is_ortho": is_ortho,
        "fov": fov,
        "distance": distance,
        "scale_factor": scale_factor,
        "aspect": aspect,
        "half_w": half_w,
        "half_h": half_h,
        "origin": origin,
        "right": right,
        "up": up,
        "back": back,  # +Z_cam points from center toward viewer
    }


def build_ray_from_camera_params(
    screen_x: float,
    screen_y: float,
    params: Dict[str, Any],
    *,
    ortho_front_offset: float = 0.0,
) -> Ray:
    """根据相机基参数与 Qt 逻辑像素坐标生成精确 float64 世界射线"""
    vp_w = float(params["vp_w"])
    vp_h = float(params["vp_h"])
    ndc_x = (float(screen_x) / vp_w) * 2.0 - 1.0
    ndc_y = 1.0 - (float(screen_y) / vp_h) * 2.0
    right = params["right"]
    up = params["up"]
    back = params["back"]
    origin = params["origin"]
    half_w = params["half_w"]
    half_h = params["half_h"]

    if params["is_ortho"]:
        o = origin + right * (ndc_x * half_w) + up * (ndc_y * half_h) + back * float(ortho_front_offset)
        d = -back
        return Ray(
            origin=(float(o[0]), float(o[1]), float(o[2])),
            direction=(float(d[0]), float(d[1]), float(d[2])),
            is_orthographic=True,
        )
    d = right * (ndc_x * half_w) + up * (ndc_y * half_h) - back
    return Ray(
        origin=(float(origin[0]), float(origin[1]), float(origin[2])),
        direction=(float(d[0]), float(d[1]), float(d[2])),
        is_orthographic=False,
    )


def project_points_with_camera_params(
    world_points: np.ndarray,
    params: Dict[str, Any],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """根据相机基参数将世界点投影到 Qt 左上原点逻辑像素坐标。

    返回: (screen_xy_Nx2, depth_N, valid_mask_N)，depth = -z_cam（越大越远）。
    """
    pts = np.asarray(world_points, dtype=np.float64)
    if pts.size == 0:
        return (
            np.empty((0, 2), dtype=np.float64),
            np.empty((0,), dtype=np.float64),
            np.zeros((0,), dtype=bool),
        )
    rel = pts - params["origin"][None, :]
    x_cam = rel @ params["right"]
    y_cam = rel @ params["up"]
    z_cam = rel @ params["back"]
    depth = -z_cam

    half_w = params["half_w"]
    half_h = params["half_h"]
    vp_w = params["vp_w"]
    vp_h = params["vp_h"]

    if params["is_ortho"]:
        valid = np.isfinite(pts).all(axis=1)
        ndc_x = x_cam / half_w
        ndc_y = y_cam / half_h
    else:
        valid = np.isfinite(pts).all(axis=1) & (depth > 1e-9)
        safe_depth = np.where(valid, depth, 1.0)
        ndc_x = (x_cam / safe_depth) / half_w
        ndc_y = (y_cam / safe_depth) / half_h

    sx = (ndc_x + 1.0) * 0.5 * vp_w
    sy = (1.0 - ndc_y) * 0.5 * vp_h
    return np.column_stack((sx, sy)), depth, valid


def _is_submesh_translucent(rec: Any, submesh_index: int, submesh: Any) -> bool:
    if bool(getattr(submesh, "translucent", False)):
        return True
    active = getattr(rec, "active_display_colors", None)
    if isinstance(active, list) and submesh_index < len(active):
        d = active[submesh_index]
        if isinstance(d, dict) and d.get("translucent"):
            return True
    color = getattr(submesh, "color", (1.0, 1.0, 1.0, 1.0))
    if len(color) >= 4 and float(color[3]) < 0.99:
        return True
    return False


# ==================== SurfacePicker 控制器 ====================


class SurfacePicker(QObject):
    """面向 VispySceneView 的真实表面拾取与多选控制器"""

    picked = Signal(object)  # PickResult
    selectionChanged = Signal(object)  # list of selected layer_ids
    clipPlanesChanged = Signal(object)  # tuple of ClipPlane

    def __init__(self, scene_view: Optional[VispySceneView] = None, parent=None):
        super().__init__(parent)
        self._scene_view: Optional[VispySceneView] = None
        self._scene_destroyed_slot = None
        self._camera_version = 0
        self._unpickable_layers: set[str] = set()
        self._clip_planes: List[ClipPlane] = []
        self._selected_layers: List[str] = []
        self._selected_primitives: Dict[str, List[int]] = {}
        self._custom_camera_provider: Optional[Callable[[], Optional[Dict[str, Any]]]] = None
        self._destroyed = False

        if scene_view is not None:
            self.bind_scene(scene_view)

    @property
    def camera_version(self) -> int:
        return self._camera_version

    @property
    def clip_planes(self) -> Tuple[ClipPlane, ...]:
        return tuple(self._clip_planes)

    @property
    def selected_layers(self) -> List[str]:
        return list(self._selected_layers)

    @property
    def selected_primitives(self) -> Dict[str, List[int]]:
        return {k: list(v) for k, v in self._selected_primitives.items()}

    def _active_scene(self) -> Optional[VispySceneView]:
        sv = self._scene_view
        if sv is None:
            return None
        if not is_scene_alive(sv):
            self._scene_view = None
            self._scene_destroyed_slot = None
            return None
        return sv

    def bind_scene(self, scene_view: VispySceneView) -> None:
        if not is_scene_alive(scene_view):
            self.unbind_scene()
            return
        if self._scene_view is scene_view:
            return
        self.unbind_scene()
        self._scene_view = scene_view
        scene_view.cameraChanged.connect(self._on_camera_changed)
        self_ref = weakref.ref(self)

        def _on_dead(*_args):
            obj = self_ref()
            if obj is not None:
                obj._scene_view = None
                obj._scene_destroyed_slot = None

        self._scene_destroyed_slot = _on_dead
        scene_view.destroyed.connect(_on_dead)
        self._camera_version += 1

    def unbind_scene(self) -> None:
        sv = self._scene_view
        slot_dead = self._scene_destroyed_slot
        self._scene_view = None
        self._scene_destroyed_slot = None
        if sv is not None and is_scene_alive(sv):
            try:
                sv.cameraChanged.disconnect(self._on_camera_changed)
            except (RuntimeError, TypeError):
                pass
            if slot_dead is not None:
                try:
                    sv.destroyed.disconnect(slot_dead)
                except (RuntimeError, TypeError):
                    pass

    def _on_camera_changed(self, *_args) -> None:
        self._camera_version += 1

    def set_camera_params_provider(
        self,
        provider: Optional[Callable[[], Optional[Dict[str, Any]]]],
    ) -> None:
        """注入自定义相机参数提供器（便于离屏/无 OpenGL 上下文的精确拾取测试）"""
        self._custom_camera_provider = provider
        self._camera_version += 1

    def set_layer_pickable(self, layer_id: str, pickable: bool) -> None:
        if pickable:
            self._unpickable_layers.discard(layer_id)
        else:
            self._unpickable_layers.add(layer_id)

    def is_layer_pickable(self, layer_id: str) -> bool:
        return layer_id not in self._unpickable_layers

    def set_clip_planes(self, planes: Sequence[ClipPlane]) -> None:
        self._clip_planes = list(planes)
        self.clipPlanesChanged.emit(tuple(self._clip_planes))

    def add_clip_plane(self, plane: ClipPlane) -> None:
        self._clip_planes.append(plane)
        self.clipPlanesChanged.emit(tuple(self._clip_planes))

    def clear_clip_planes(self) -> None:
        self._clip_planes.clear()
        self.clipPlanesChanged.emit(())

    def _merged_clip_planes(self, options: PickOptions) -> Tuple[ClipPlane, ...]:
        if not options.clip_planes:
            return tuple(self._clip_planes)
        if not self._clip_planes:
            return tuple(options.clip_planes)
        return tuple(self._clip_planes) + tuple(options.clip_planes)

    def _get_camera_params(self) -> Optional[Dict[str, Any]]:
        if self._custom_camera_provider is not None:
            return self._custom_camera_provider()
        sv = self._active_scene()
        if sv is None:
            return None
        return _camera_basis_and_frustum(sv)

    def _ortho_front_offset(self, sv: VispySceneView, params: Dict[str, Any]) -> float:
        if not params.get("is_ortho"):
            return 0.0
        bounds = sv.get_scene_bounds(visible_only=True)
        if bounds is None:
            return max(0.0, float(params.get("distance", 0.0)))
        xs = (bounds[0, 0], bounds[1, 0])
        ys = (bounds[0, 1], bounds[1, 1])
        zs = (bounds[0, 2], bounds[1, 2])
        corners = np.array([[x, y, z] for x in xs for y in ys for z in zs], dtype=np.float64)
        rel = corners - params["origin"][None, :]
        z_cam = rel @ params["back"]
        return max(0.0, float(np.max(z_cam)) + 1.0)

    def _iter_candidate_layers(self, sv: VispySceneView, options: PickOptions):
        layers = getattr(sv, "_layers", {})
        order = getattr(sv, "_layer_order", list(layers.keys()))
        for lid in order:
            rec = layers.get(lid)
            if rec is None:
                continue
            if not options.include_hidden and not rec.visible:
                continue
            if lid in self._unpickable_layers or lid in options.excluded_layer_ids:
                continue
            if options.selectable_layer_ids is not None and lid not in options.selectable_layer_ids:
                continue
            yield lid, rec

    def _pick_against_layers(
        self,
        sv: VispySceneView,
        world_ray: Ray,
        options: PickOptions,
        *,
        screen_xy: Optional[Tuple[float, float]] = None,
        project_fn: Optional[Callable[[np.ndarray], Tuple[np.ndarray, np.ndarray, np.ndarray]]] = None,
    ) -> PickResult:
        mode = normalize_pick_mode(options.mode)
        clips = self._merged_clip_planes(options)
        best: Optional[PickResult] = None
        saw_clipped = False

        if mode == PickMode.PLANE:
            return ray_plane_z_intersect(world_ray, plane_z=options.plane_z, camera_version=self._camera_version)

        allow_mesh = mode in (PickMode.AUTO, PickMode.SURFACE, PickMode.MESH)
        allow_pc = mode in (PickMode.AUTO, PickMode.SURFACE, PickMode.POINTCLOUD)

        for lid, rec in self._iter_candidate_layers(sv, options):
            asset: SceneAsset = rec.asset
            payload = asset.payload
            world_mat = rec.transform.to_matrix() @ rec.axis_matrix

            if allow_mesh and isinstance(payload, MeshData):
                for s_idx, sm in enumerate(payload.submeshes):
                    is_trans = _is_submesh_translucent(rec, s_idx, sm)
                    if is_trans and not options.include_translucent:
                        continue
                    res = pick_mesh_ray(
                        world_ray,
                        sm.vertices,
                        sm.faces,
                        model_matrix=world_mat,
                        layer_id=lid,
                        submesh_index=s_idx,
                        bounds=sm.bounds,
                        clip_planes=clips,
                        backface_culling=options.backface_culling,
                        translucent=is_trans,
                        max_distance=options.max_distance,
                        camera_version=self._camera_version,
                    )
                    if res.hit:
                        if best is None or res.distance < best.distance:
                            best = res
                    elif res.reason == "clipped":
                        saw_clipped = True

            elif allow_mesh and options.include_image_planes and isinstance(payload, ImagePlaneData):
                if payload.corners is None:
                    continue
                is_trans = bool(payload.has_alpha) and float(rec.solid_color[3]) < 0.99
                if is_trans and not options.include_translucent:
                    continue
                res = pick_image_plane_ray(
                    world_ray,
                    payload.corners,
                    model_matrix=world_mat,
                    layer_id=lid,
                    clip_planes=clips,
                    backface_culling=options.backface_culling,
                    translucent=is_trans,
                    max_distance=options.max_distance,
                    camera_version=self._camera_version,
                )
                if res.hit:
                    if best is None or res.distance < best.distance:
                        best = res
                elif res.reason == "clipped":
                    saw_clipped = True

            elif allow_pc and isinstance(payload, PointCloudData) and screen_xy is not None and project_fn is not None:
                is_trans = float(rec.solid_color[3]) < 0.99
                if is_trans and not options.include_translucent:
                    continue
                orig_idx = asset.metadata.get("original_indices")
                is_coarse = bool(asset.metadata.get("is_coarse_lod", False))
                res = pick_pointcloud_screen(
                    screen_xy[0],
                    screen_xy[1],
                    payload.xyz,
                    project_fn,
                    model_matrix=world_mat,
                    layer_id=lid,
                    world_ray=world_ray,
                    radius_px=options.point_radius_px,
                    depth_bias_px=options.point_depth_bias_px,
                    clip_planes=clips,
                    sample_step=payload.sample_step,
                    original_indices=orig_idx,
                    is_coarse=is_coarse,
                    approximate_if_sampled=options.approximate_if_sampled,
                    max_distance=options.max_distance,
                    camera_version=self._camera_version,
                )
                if res.hit:
                    if best is None:
                        best = res
                    elif best.mode == PickMode.POINTCLOUD and res.mode == PickMode.POINTCLOUD:
                        if res.distance < best.distance - 1e-6 or (
                            abs(res.distance - best.distance) <= 1e-6
                            and res.screen_distance_px < best.screen_distance_px
                        ):
                            best = res
                    elif res.distance < best.distance:
                        best = res
                elif res.reason == "clipped":
                    saw_clipped = True

        if best is not None:
            return best
        return PickResult.miss(
            mode,
            reason="clipped" if saw_clipped else "miss",
            camera_version=self._camera_version,
        )

    def pick_ray(
        self,
        world_ray: Ray,
        options: Optional[PickOptions] = None,
        *,
        screen_xy: Optional[Tuple[float, float]] = None,
        project_fn: Optional[Callable[[np.ndarray], Tuple[np.ndarray, np.ndarray, np.ndarray]]] = None,
        emit: bool = False,
    ) -> PickResult:
        """直接使用世界射线拾取（可用于无窗口纯逻辑验证）"""
        opts = options or PickOptions()
        mode = normalize_pick_mode(opts.mode)
        if opts.require_camera_version is not None and opts.require_camera_version != self._camera_version:
            res = PickResult.miss(mode, reason="stale_camera", camera_version=self._camera_version)
            if emit:
                self.picked.emit(res)
            return res

        if mode == PickMode.PLANE:
            res = ray_plane_z_intersect(world_ray, plane_z=opts.plane_z, camera_version=self._camera_version)
            if emit:
                self.picked.emit(res)
            return res

        sv = self._active_scene()
        if sv is None:
            res = PickResult.miss(mode, reason="no_scene", camera_version=self._camera_version)
            if emit:
                self.picked.emit(res)
            return res

        res = self._pick_against_layers(sv, world_ray, opts, screen_xy=screen_xy, project_fn=project_fn)
        if emit:
            self.picked.emit(res)
        return res

    def pick_from_screen(
        self,
        screen_x: float,
        screen_y: float,
        options: Optional[PickOptions] = None,
        *,
        emit: bool = False,
    ) -> PickResult:
        """从 Qt 左上原点逻辑像素执行表面拾取（绝不静默退回 Z=0）"""
        opts = options or PickOptions()
        mode = normalize_pick_mode(opts.mode)
        if opts.require_camera_version is not None and opts.require_camera_version != self._camera_version:
            res = PickResult.miss(mode, reason="stale_camera", camera_version=self._camera_version)
            if emit:
                self.picked.emit(res)
            return res

        sv = self._active_scene()
        if sv is None:
            res = PickResult.miss(mode, reason="no_scene", camera_version=self._camera_version)
            if emit:
                self.picked.emit(res)
            return res

        params = self._get_camera_params()
        if params is None:
            res = PickResult.miss(mode, reason="degraded_no_canvas", camera_version=self._camera_version)
            if emit:
                self.picked.emit(res)
            return res

        offset = self._ortho_front_offset(sv, params)
        ray = build_ray_from_camera_params(screen_x, screen_y, params, ortho_front_offset=offset)
        project_fn = lambda pts: project_points_with_camera_params(pts, params)
        res = self._pick_against_layers(
            sv,
            ray,
            opts,
            screen_xy=(float(screen_x), float(screen_y)),
            project_fn=project_fn,
        )
        if emit:
            self.picked.emit(res)
        return res

    # ==================== 框选与多选 ====================

    def box_select(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        options: Optional[PickOptions] = None,
        *,
        update_selection: bool = True,
        additive: bool = False,
    ) -> BoxSelectResult:
        """按 Qt 逻辑像素矩形框选点云点或网格顶点（遵守显隐、不可选、透明与剖切规则）"""
        opts = options or PickOptions()
        rx0, rx1 = (float(x0), float(x1)) if x0 <= x1 else (float(x1), float(x0))
        ry0, ry1 = (float(y0), float(y1)) if y0 <= y1 else (float(y1), float(y0))
        rect = (rx0, ry0, rx1, ry1)

        if opts.require_camera_version is not None and opts.require_camera_version != self._camera_version:
            return BoxSelectResult(rect_qt=rect, camera_version=self._camera_version, reason="stale_camera")

        sv = self._active_scene()
        if sv is None:
            return BoxSelectResult(rect_qt=rect, camera_version=self._camera_version, reason="no_scene")

        params = self._get_camera_params()
        if params is None:
            return BoxSelectResult(rect_qt=rect, camera_version=self._camera_version, reason="degraded_no_canvas")

        clips = self._merged_clip_planes(opts)
        layer_hits: Dict[str, List[int]] = {}
        total = 0

        for lid, rec in self._iter_candidate_layers(sv, opts):
            payload = rec.asset.payload
            world_mat = rec.transform.to_matrix() @ rec.axis_matrix

            if isinstance(payload, PointCloudData):
                if float(rec.solid_color[3]) < 0.99 and not opts.include_translucent:
                    continue
                world_pts = transform_points(payload.xyz, world_mat)
                keep = filter_points_by_clip_planes(world_pts, clips) if clips else np.isfinite(world_pts).all(axis=1)
                if not keep.any():
                    continue
                k_idx = np.nonzero(keep)[0]
                sxy, _, valid = project_points_with_camera_params(world_pts[k_idx], params)
                inside = valid & (sxy[:, 0] >= rx0) & (sxy[:, 0] <= rx1) & (sxy[:, 1] >= ry0) & (sxy[:, 1] <= ry1)
                if inside.any():
                    hit_list = [int(i) for i in k_idx[inside].tolist()]
                    layer_hits[lid] = hit_list
                    total += len(hit_list)

            elif isinstance(payload, MeshData):
                mesh_hits: List[int] = []
                v_offset = 0
                for s_idx, sm in enumerate(payload.submeshes):
                    if _is_submesh_translucent(rec, s_idx, sm) and not opts.include_translucent:
                        v_offset += len(sm.vertices)
                        continue
                    world_v = transform_points(sm.vertices, world_mat)
                    keep = filter_points_by_clip_planes(world_v, clips) if clips else np.isfinite(world_v).all(axis=1)
                    if keep.any():
                        k_idx = np.nonzero(keep)[0]
                        sxy, _, valid = project_points_with_camera_params(world_v[k_idx], params)
                        inside = valid & (sxy[:, 0] >= rx0) & (sxy[:, 0] <= rx1) & (sxy[:, 1] >= ry0) & (sxy[:, 1] <= ry1)
                        if inside.any():
                            mesh_hits.extend(int(i + v_offset) for i in k_idx[inside].tolist())
                    v_offset += len(sm.vertices)
                if mesh_hits:
                    layer_hits[lid] = mesh_hits
                    total += len(mesh_hits)

            elif opts.include_image_planes and isinstance(payload, ImagePlaneData) and payload.corners is not None:
                if bool(payload.has_alpha) and float(rec.solid_color[3]) < 0.99 and not opts.include_translucent:
                    continue
                world_c = transform_points(payload.corners, world_mat)
                keep = filter_points_by_clip_planes(world_c, clips) if clips else np.isfinite(world_c).all(axis=1)
                if keep.any():
                    k_idx = np.nonzero(keep)[0]
                    sxy, _, valid = project_points_with_camera_params(world_c[k_idx], params)
                    inside = valid & (sxy[:, 0] >= rx0) & (sxy[:, 0] <= rx1) & (sxy[:, 1] >= ry0) & (sxy[:, 1] <= ry1)
                    if inside.any():
                        hit_list = [int(i) for i in k_idx[inside].tolist()]
                        layer_hits[lid] = hit_list
                        total += len(hit_list)

        result = BoxSelectResult(
            layer_hits=layer_hits,
            layer_ids=list(layer_hits.keys()),
            rect_qt=rect,
            total_count=total,
            camera_version=self._camera_version,
            reason="hit" if total > 0 else "empty",
        )
        if update_selection:
            if additive:
                for lid, idxs in layer_hits.items():
                    if lid not in self._selected_layers:
                        self._selected_layers.append(lid)
                    existing = set(self._selected_primitives.get(lid, []))
                    existing.update(idxs)
                    self._selected_primitives[lid] = sorted(existing)
            else:
                self._selected_layers = list(layer_hits.keys())
                self._selected_primitives = {k: list(v) for k, v in layer_hits.items()}
            self.selectionChanged.emit(list(self._selected_layers))
        return result

    def apply_selection(
        self,
        result: PickResult,
        *,
        mode: str = "replace",
    ) -> List[str]:
        """根据拾取结果更新多选集合：mode in ('replace', 'add', 'toggle')"""
        op = str(mode or "replace").lower()
        if not result.hit or not result.layer_id:
            if op == "replace":
                self.clear_selection()
            return list(self._selected_layers)

        lid = result.layer_id
        if op == "replace":
            self._selected_layers = [lid]
            self._selected_primitives = {lid: [result.primitive_index]} if result.primitive_index >= 0 else {}
        elif op == "add":
            if lid not in self._selected_layers:
                self._selected_layers.append(lid)
            if result.primitive_index >= 0:
                cur = self._selected_primitives.setdefault(lid, [])
                if result.primitive_index not in cur:
                    cur.append(result.primitive_index)
        elif op == "toggle":
            if lid in self._selected_layers:
                self._selected_layers.remove(lid)
                self._selected_primitives.pop(lid, None)
            else:
                self._selected_layers.append(lid)
                if result.primitive_index >= 0:
                    self._selected_primitives[lid] = [result.primitive_index]
        else:
            raise ValueError(f"不支持的选择模式: {mode!r}")

        self.selectionChanged.emit(list(self._selected_layers))
        return list(self._selected_layers)

    def clear_selection(self) -> None:
        if self._selected_layers or self._selected_primitives:
            self._selected_layers.clear()
            self._selected_primitives.clear()
            self.selectionChanged.emit([])

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        self.unbind_scene()
        self._custom_camera_provider = None
        self._clip_planes.clear()
        self._selected_layers.clear()
        self._selected_primitives.clear()
