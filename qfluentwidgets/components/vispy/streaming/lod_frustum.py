# coding:utf-8
"""
LOD 分级、视锥裁剪与预算回收规划器（纯 NumPy，无 Qt/Vispy 依赖）。
"""

from dataclasses import dataclass
import math
from typing import Any, List, Optional, Sequence, Tuple

import numpy as np

from .models import RenderBudget


@dataclass
class FrustumPlanes:
    """世界空间六平面视锥（法向量指向视锥内部，满足 n·p + d >= 0 为内侧）。"""

    planes: np.ndarray  # (6, 4) float64
    camera_pos: np.ndarray  # (3,) float64
    forward: np.ndarray  # (3,) float64

    def is_aabb_visible(self, bounds: Optional[np.ndarray]) -> bool:
        """保守 P-顶点 AABB 视锥测试；无包围盒时保守返回 True。"""
        if bounds is None:
            return True
        b = np.asarray(bounds, dtype=np.float64)
        if b.shape != (2, 3) or not np.isfinite(b).all():
            return True
        bmin, bmax = b[0], b[1]
        for plane in self.planes:
            nx, ny, nz, d = plane
            px = bmax[0] if nx >= 0.0 else bmin[0]
            py = bmax[1] if ny >= 0.0 else bmin[1]
            pz = bmax[2] if nz >= 0.0 else bmin[2]
            if nx * px + ny * py + nz * pz + d < -1e-6:
                return False
        return True


def _normalize(vec: np.ndarray, fallback: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(vec))
    if not math.isfinite(n) or n < 1e-12:
        return fallback.copy()
    return vec / n


def _make_plane(point: np.ndarray, inward_normal: np.ndarray) -> np.ndarray:
    n = _normalize(inward_normal, np.array([0.0, 0.0, 1.0], dtype=np.float64))
    d = -float(np.dot(n, point))
    return np.array([n[0], n[1], n[2], d], dtype=np.float64)


def camera_basis_from_state(camera_state: Any) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    从 CameraState（或同名字段对象/字典）计算 Vispy Turntable 约定的相机位置与正交基。

    Returns:
        (camera_pos, forward, right, up)
    """
    if isinstance(camera_state, dict):
        center = np.asarray(camera_state.get("center", (0.0, 0.0, 0.0)), dtype=np.float64)
        distance = float(camera_state.get("distance", 100.0))
        elevation = float(camera_state.get("elevation", 30.0))
        azimuth = float(camera_state.get("azimuth", 45.0))
    else:
        center = np.asarray(getattr(camera_state, "center", (0.0, 0.0, 0.0)), dtype=np.float64)
        distance = float(getattr(camera_state, "distance", 100.0))
        elevation = float(getattr(camera_state, "elevation", 30.0))
        azimuth = float(getattr(camera_state, "azimuth", 45.0))

    distance = max(1e-3, distance)
    el = math.radians(elevation)
    az = math.radians(azimuth)

    # 与 TurntableCamera（Z-up）一致：elev=90 在 +Z 上方，elev=0/azim=0 在 -Y 看向原点
    cos_el = math.cos(el)
    offset = np.array(
        [
            distance * cos_el * math.sin(az),
            -distance * cos_el * math.cos(az),
            distance * math.sin(el),
        ],
        dtype=np.float64,
    )
    camera_pos = center + offset
    forward = _normalize(center - camera_pos, np.array([0.0, 1.0, 0.0], dtype=np.float64))

    world_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    if abs(float(np.dot(forward, world_up))) > 0.999:
        world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)

    right = _normalize(np.cross(forward, world_up), np.array([1.0, 0.0, 0.0], dtype=np.float64))
    up = _normalize(np.cross(right, forward), np.array([0.0, 0.0, 1.0], dtype=np.float64))
    return camera_pos, forward, right, up


def extract_frustum_planes(
    camera_state: Any,
    *,
    aspect: float = 16.0 / 9.0,
    near: Optional[float] = None,
    far: Optional[float] = None,
) -> FrustumPlanes:
    """从 CameraState 构造保守世界空间六平面视锥。"""
    if isinstance(camera_state, dict):
        fov_deg = float(camera_state.get("fov", 45.0))
        distance = float(camera_state.get("distance", 100.0))
    else:
        fov_deg = float(getattr(camera_state, "fov", 45.0))
        distance = float(getattr(camera_state, "distance", 100.0))

    distance = max(1e-3, distance)
    aspect = max(0.05, float(aspect))
    fov_deg = max(1.0, min(160.0, fov_deg))
    half_v = math.radians(fov_deg * 0.5)
    tan_v = math.tan(half_v)
    tan_h = tan_v * aspect

    near_dist = float(near) if near is not None else max(1e-4, distance * 1e-3)
    far_dist = float(far) if far is not None else max(near_dist + 1.0, distance * 100.0)

    cam_pos, forward, right, up = camera_basis_from_state(camera_state)

    p_near = cam_pos + forward * near_dist
    p_far = cam_pos + forward * far_dist

    planes = np.vstack(
        [
            _make_plane(p_near, forward),
            _make_plane(p_far, -forward),
            _make_plane(cam_pos, right + forward * tan_h),
            _make_plane(cam_pos, -right + forward * tan_h),
            _make_plane(cam_pos, up + forward * tan_v),
            _make_plane(cam_pos, -up + forward * tan_v),
        ]
    )
    return FrustumPlanes(planes=planes, camera_pos=cam_pos, forward=forward)


@dataclass
class LodPolicy:
    """基于包围球投影距离比率的 LOD 切换策略（含迟滞防止闪烁）。"""

    near_ratio: float = 2.0
    mid_ratio: float = 5.0
    far_ratio: float = 10.0
    max_lod_level: int = 3
    hysteresis_ratio: float = 0.12

    def stride_for_level(self, level: int) -> int:
        lv = max(0, min(int(self.max_lod_level), int(level)))
        return 1 << lv

    def select_level(
        self,
        bounds: Optional[np.ndarray],
        camera_pos: np.ndarray,
        *,
        current_level: Optional[int] = None,
    ) -> int:
        if bounds is None:
            return 0
        b = np.asarray(bounds, dtype=np.float64)
        if b.shape != (2, 3) or not np.isfinite(b).all():
            return 0
        center = (b[0] + b[1]) * 0.5
        radius = float(np.linalg.norm(b[1] - b[0])) * 0.5
        radius = max(radius, 1e-6)
        dist = float(np.linalg.norm(center - camera_pos))
        ratio = dist / radius

        thresholds = (self.near_ratio, self.mid_ratio, self.far_ratio)
        h = max(0.0, float(self.hysteresis_ratio))

        if current_level is not None:
            cur = max(0, min(self.max_lod_level, int(current_level)))
            # 向更精细切换需要比阈值更近 (1 - h)
            while cur > 0 and cur - 1 < len(thresholds) and ratio < thresholds[cur - 1] * (1.0 - h):
                cur -= 1
            # 向更粗糙切换需要比阈值更远 (1 + h)
            while cur < self.max_lod_level and cur < len(thresholds) and ratio > thresholds[cur] * (1.0 + h):
                cur += 1
            return cur

        level = 0
        for th in thresholds:
            if ratio > th:
                level += 1
            else:
                break
        return min(self.max_lod_level, level)


def downsample_arrays(
    xyz: np.ndarray,
    rgb: Optional[np.ndarray],
    intensity: Optional[np.ndarray],
    stride: int,
) -> Tuple[np.ndarray, Optional[np.ndarray], Optional[np.ndarray]]:
    """按固定步长下采样并冻结为只读数组，保证零副作用。"""
    step = max(1, int(stride))
    if step == 1 or len(xyz) <= 1:
        return xyz, rgb, intensity
    s_xyz = np.ascontiguousarray(xyz[::step], dtype=np.float32)
    s_xyz.setflags(write=False)
    s_rgb = None
    if rgb is not None:
        s_rgb = np.ascontiguousarray(rgb[::step], dtype=np.float32)
        s_rgb.setflags(write=False)
    s_int = None
    if intensity is not None:
        s_int = np.ascontiguousarray(intensity[::step], dtype=np.float32)
        s_int.setflags(write=False)
    return s_xyz, s_rgb, s_int


@dataclass
class EvictionCandidate:
    """预算回收计划项。"""

    key: Any
    action: str  # "downgrade_lod" | "evict_gpu" | "evict_cpu"
    estimated_freed_bytes: int
    reason: str


def plan_gpu_evictions(
    entries: Sequence[Any],
    gpu_resident_bytes: int,
    budget: RenderBudget,
    *,
    exclude_keys: Optional[Sequence[Any]] = None,
) -> List[EvictionCandidate]:
    """
    当 GPU 常驻超出预算时，按优先级规划回收：
    1. 不可见（视锥外或隐藏图层）块，按最久未使用（last_used_seq）优先
    2. 仍超出时，对可见块按距离/最久未使用优先释放
    """
    if gpu_resident_bytes <= budget.max_gpu_resident_bytes:
        return []
    excluded = set(exclude_keys) if exclude_keys else set()
    excess = gpu_resident_bytes - budget.max_gpu_resident_bytes
    candidates: List[Any] = [
        e for e in entries
        if getattr(e, "gpu_bytes", 0) > 0
        and not getattr(e, "pinned", False)
        and getattr(e, "key", None) not in excluded
    ]
    candidates.sort(
        key=lambda e: (
            1 if getattr(e, "in_frustum", True) and getattr(e, "layer_visible", True) else 0,
            getattr(e, "last_used_seq", 0),
            -getattr(e, "distance_to_camera", 0.0),
        )
    )
    plan: List[EvictionCandidate] = []
    freed = 0
    for e in candidates:
        if freed >= excess:
            break
        gb = int(getattr(e, "gpu_bytes", 0))
        reason = "offscreen_lru" if not (getattr(e, "in_frustum", True) and getattr(e, "layer_visible", True)) else "budget_lru"
        plan.append(
            EvictionCandidate(
                key=e.key,
                action="evict_gpu",
                estimated_freed_bytes=gb,
                reason=reason,
            )
        )
        freed += gb
    return plan


def plan_cpu_evictions(
    entries: Sequence[Any],
    cpu_resident_bytes: int,
    budget: RenderBudget,
    *,
    exclude_keys: Optional[Sequence[Any]] = None,
) -> List[EvictionCandidate]:
    """当 CPU 常驻（含原始分块与 LOD 缓存）超出预算时，优先释放不可见/LRU 块。"""
    if cpu_resident_bytes <= budget.max_cpu_resident_bytes:
        return []
    excluded = set(exclude_keys) if exclude_keys else set()
    excess = cpu_resident_bytes - budget.max_cpu_resident_bytes
    candidates: List[Any] = [
        e for e in entries
        if int(getattr(e, "total_cpu_bytes", getattr(e, "cpu_bytes", 0))) > 0
        and not getattr(e, "pinned", False)
        and getattr(e, "key", None) not in excluded
    ]
    candidates.sort(
        key=lambda e: (
            1 if getattr(e, "in_frustum", True) and getattr(e, "layer_visible", True) else 0,
            getattr(e, "last_used_seq", 0),
            -getattr(e, "distance_to_camera", 0.0),
        )
    )
    plan: List[EvictionCandidate] = []
    freed = 0
    for e in candidates:
        if freed >= excess:
            break
        cb = int(getattr(e, "total_cpu_bytes", getattr(e, "cpu_bytes", 0)))
        reason = "cpu_offscreen_lru" if not (getattr(e, "in_frustum", True) and getattr(e, "layer_visible", True)) else "cpu_budget_lru"
        plan.append(
            EvictionCandidate(
                key=e.key,
                action="evict_cpu",
                estimated_freed_bytes=cb,
                reason=reason,
            )
        )
        freed += cb
    return plan
