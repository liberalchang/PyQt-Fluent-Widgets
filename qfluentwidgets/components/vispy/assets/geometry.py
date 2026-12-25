# coding:utf-8
"""三维资产几何与矩阵变换工具（无 Qt/Vispy 依赖）"""

import math
from typing import Optional, Sequence, Tuple, Union

import numpy as np

# glTF 2.0 (+Y Up) -> +Z Up: 绕 X 轴旋转 +90°
YUP_TO_ZUP_MATRIX = np.array(
    [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ],
    dtype=np.float64,
)

# +Z Up -> +Y Up: 绕 X 轴旋转 -90°
ZUP_TO_YUP_MATRIX = np.array(
    [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, -1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ],
    dtype=np.float64,
)


def _normalize_vec3(
    value: Union[Sequence[float], float],
    default: Tuple[float, float, float],
) -> Tuple[float, float, float]:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        v = float(value)
        return (v, v, v)
    if len(value) != 3:
        raise ValueError(f"期望长度为 3 的向量，当前为 {value!r}")
    return (float(value[0]), float(value[1]), float(value[2]))


def _euler_xyz_deg_to_mat4(rotation_deg: Tuple[float, float, float]) -> np.ndarray:
    rx, ry, rz = [math.radians(a) for a in rotation_deg]
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    mx = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]], dtype=np.float64)
    my = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float64)
    mz = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)

    mat = np.eye(4, dtype=np.float64)
    mat[:3, :3] = mz @ my @ mx
    return mat


def _compute_bounds(points: Optional[np.ndarray]) -> Optional[np.ndarray]:
    if points is None or len(points) == 0:
        return None
    arr = np.asarray(points, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 3:
        return None
    finite = np.isfinite(arr).all(axis=1)
    if not finite.any():
        return None
    valid = arr[finite]
    return np.vstack([valid.min(axis=0), valid.max(axis=0)])


def _combine_bounds(bounds_list: Sequence[Optional[np.ndarray]]) -> Optional[np.ndarray]:
    valid = [np.asarray(b, dtype=np.float64) for b in bounds_list if b is not None]
    if not valid:
        return None
    mins = np.min([b[0] for b in valid], axis=0)
    maxs = np.max([b[1] for b in valid], axis=0)
    if not (np.isfinite(mins).all() and np.isfinite(maxs).all()):
        return None
    return np.vstack([mins, maxs])


def transform_points(points: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """用 4x4 仿射矩阵变换 (N, 3) 点集"""
    pts = np.asarray(points, dtype=np.float64)
    mat = np.asarray(matrix, dtype=np.float64)
    if pts.size == 0:
        return np.empty((0, 3), dtype=np.float64)
    return (pts @ mat[:3, :3].T) + mat[:3, 3]


def transform_aabb(bounds: Optional[np.ndarray], matrix: np.ndarray) -> Optional[np.ndarray]:
    """用 4x4 矩阵变换局部包围盒的 8 个角点，得到保守世界包围盒"""
    if bounds is None:
        return None
    b = np.asarray(bounds, dtype=np.float64)
    xs = (b[0, 0], b[1, 0])
    ys = (b[0, 1], b[1, 1])
    zs = (b[0, 2], b[1, 2])
    corners = np.array([[x, y, z] for x in xs for y in ys for z in zs], dtype=np.float64)
    world_corners = transform_points(corners, matrix)
    return _compute_bounds(world_corners)


def _compute_vertex_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    v = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int32)
    normals = np.zeros_like(v, dtype=np.float64)
    if len(v) == 0 or len(f) == 0:
        return normals.astype(np.float32)

    p0 = v[f[:, 0]]
    p1 = v[f[:, 1]]
    p2 = v[f[:, 2]]
    fn = np.cross(p1 - p0, p2 - p0)
    np.add.at(normals, f[:, 0], fn)
    np.add.at(normals, f[:, 1], fn)
    np.add.at(normals, f[:, 2], fn)

    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    safe = lengths > 1e-12
    normals[safe[:, 0]] /= lengths[safe[:, 0]]
    return normals.astype(np.float32)


def _apply_scale_to_array(arr: np.ndarray, scale: float) -> np.ndarray:
    if scale == 1.0:
        return arr
    return (arr.astype(np.float64) * scale).astype(np.float32)


def _linear_to_srgb_rgb(rgb: Tuple[float, float, float]) -> Tuple[float, float, float]:
    out = []
    for c in rgb:
        c = max(0.0, min(1.0, float(c)))
        if c <= 0.0031308:
            out.append(12.92 * c)
        else:
            out.append(1.055 * (c ** (1.0 / 2.4)) - 0.055)
    return (out[0], out[1], out[2])


def _quat_xyzw_to_mat4(q: Sequence[float]) -> np.ndarray:
    x, y, z, w = [float(v) for v in q]
    norm = math.sqrt(x * x + y * y + z * z + w * w)
    if norm > 0.0 and abs(norm - 1.0) > 1e-6:
        x, y, z, w = x / norm, y / norm, z / norm, w / norm
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    return np.array(
        [
            [1.0 - 2.0 * (yy + zz), 2.0 * (xy - wz), 2.0 * (xz + wy), 0.0],
            [2.0 * (xy + wz), 1.0 - 2.0 * (xx + zz), 2.0 * (yz - wx), 0.0],
            [2.0 * (xz - wy), 2.0 * (yz + wx), 1.0 - 2.0 * (xx + yy), 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )


def _gltf_node_local_matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        raw = node["matrix"]
        if len(raw) != 16:
            raise ValueError("glTF node.matrix 长度必须为 16")
        return np.array(raw, dtype=np.float64).reshape((4, 4)).T

    mat = np.eye(4, dtype=np.float64)
    if "translation" in node:
        t = np.eye(4, dtype=np.float64)
        t[:3, 3] = [float(v) for v in node["translation"]]
        mat = mat @ t
    if "rotation" in node:
        mat = mat @ _quat_xyzw_to_mat4(node["rotation"])
    if "scale" in node:
        s = np.diag([float(v) for v in node["scale"]] + [1.0])
        mat = mat @ s
    return mat
