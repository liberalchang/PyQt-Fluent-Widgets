# coding:utf-8
"""
多格式三维场景数据模型与独立读取器模块

不依赖画布或 Vispy，可在无图形上下文环境下离线读取与校验：
- PCD（ASCII / Binary；binary_compressed 走可选 Open3D）
- STL（ASCII / Binary，纯 Python + NumPy）
- PLY（ASCII / Binary LE/BE 含三角面与顶点色；纯点云 PLY 显式报错提示）
- GLB（静态 glTF 2.0 二进制：节点层级、多子网格、基础色、半透明、内嵌纹理/UV）
- PNG / JPG / JPEG / BMP（QImage 解码为保留宽高比与透明通道的三维平面）
"""

from dataclasses import dataclass, field
from enum import Enum
import importlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import struct
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np


class AssetFormat(Enum):
    """支持的三维场景资源格式"""

    PCD = "pcd"
    STL = "stl"
    PLY = "ply"
    GLB = "glb"
    IMAGE = "image"


class AxisUp(Enum):
    """坐标轴朝向约定"""

    Z_UP = "z_up"
    Y_UP = "y_up"
    UNKNOWN = "unknown"


class ColorMode(Enum):
    """图层着色模式"""

    ORIGINAL = "original"
    SOLID = "solid"
    HEIGHT = "height"
    INTENSITY = "intensity"
    RGB = "rgb"
    VERTEX = "vertex"


_FORMAT_BY_SUFFIX: Dict[str, AssetFormat] = {
    ".pcd": AssetFormat.PCD,
    ".stl": AssetFormat.STL,
    ".ply": AssetFormat.PLY,
    ".glb": AssetFormat.GLB,
    ".png": AssetFormat.IMAGE,
    ".jpg": AssetFormat.IMAGE,
    ".jpeg": AssetFormat.IMAGE,
    ".bmp": AssetFormat.IMAGE,
}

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

_GLB_MAGIC = b"glTF"
_GLB_CHUNK_JSON = 0x4E4F534A
_GLB_CHUNK_BIN = 0x004E4942

_GLTF_COMPONENT_DTYPES = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}

_GLTF_TYPE_COUNTS = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT4": 16,
}

_PLY_TYPE_MAP = {
    "char": "i1",
    "int8": "i1",
    "uchar": "u1",
    "uint8": "u1",
    "short": "i2",
    "int16": "i2",
    "ushort": "u2",
    "uint16": "u2",
    "int": "i4",
    "int32": "i4",
    "uint": "u4",
    "uint32": "u4",
    "float": "f4",
    "float32": "f4",
    "double": "f8",
    "float64": "f8",
}


class SceneError(Exception):
    """结构化三维场景读取/处理异常"""

    def __init__(
        self,
        reason: str,
        *,
        code: str = "READ_ERROR",
        source: str = "",
        asset_format: Optional[Union[AssetFormat, str]] = None,
        hint: str = "",
        job_id: str = "",
    ):
        self.code = code
        self.source = source
        self.asset_format = (
            asset_format.value if isinstance(asset_format, AssetFormat) else (asset_format or "")
        )
        self.reason = reason
        self.hint = hint
        self.job_id = job_id
        msg = reason
        if hint:
            msg = f"{reason}（建议：{hint}）"
        super().__init__(msg)

    def to_dict(self) -> Dict[str, str]:
        return {
            "code": self.code,
            "source": self.source,
            "format": self.asset_format,
            "reason": self.reason,
            "hint": self.hint,
            "job_id": self.job_id,
        }


@dataclass
class ReadOptions:
    """资源读取选项（不按文件名猜测单位或业务坐标）"""

    sample_step: int = 1
    max_points: Optional[int] = None
    scale: float = 1.0
    target_up: Optional[str] = None
    convert_yup_to_zup: Optional[bool] = None
    image_plane_scale: float = 1.0
    image_plane: str = "xz"
    flip_image_v: bool = True
    allow_open3d: bool = True
    format_hint: Optional[AssetFormat] = None

    def normalized_step(self) -> int:
        step = int(self.sample_step)
        if step < 1:
            raise ValueError(f"sample_step 必须 >= 1，当前为 {self.sample_step}")
        return step

    def normalized_scale(self) -> float:
        s = float(self.scale)
        if not math.isfinite(s) or s <= 0.0:
            raise ValueError(f"scale 必须为正有限数，当前为 {self.scale}")
        return s

    def normalized_image_scale(self) -> float:
        s = float(self.image_plane_scale)
        if not math.isfinite(s) or s <= 0.0:
            raise ValueError(f"image_plane_scale 必须为正有限数，当前为 {self.image_plane_scale}")
        return s


def _normalize_vec3(value: Union[Sequence[float], float], default: Tuple[float, float, float]) -> Tuple[float, float, float]:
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


@dataclass
class LayerTransform:
    """图层实例位姿（位置、XYZ 欧拉角（度）、缩放或直接 4x4 矩阵）"""

    position: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    scale: Tuple[float, float, float] = (1.0, 1.0, 1.0)
    matrix: Optional[np.ndarray] = None

    def __post_init__(self):
        self.position = _normalize_vec3(self.position, (0.0, 0.0, 0.0))
        self.rotation_deg = _normalize_vec3(self.rotation_deg, (0.0, 0.0, 0.0))
        self.scale = _normalize_vec3(self.scale, (1.0, 1.0, 1.0))
        if self.matrix is not None:
            mat = np.asarray(self.matrix, dtype=np.float64)
            if mat.shape != (4, 4) or not np.isfinite(mat).all():
                raise ValueError("matrix 必须是有限的 (4, 4) 数组")
            self.matrix = mat.copy()

    def to_matrix(self) -> np.ndarray:
        if self.matrix is not None:
            return self.matrix.copy()
        mat = _euler_xyz_deg_to_mat4(self.rotation_deg)
        sx, sy, sz = self.scale
        mat[:3, 0] *= sx
        mat[:3, 1] *= sy
        mat[:3, 2] *= sz
        mat[:3, 3] = self.position
        return mat

    @classmethod
    def from_matrix(cls, matrix: np.ndarray) -> "LayerTransform":
        mat = np.asarray(matrix, dtype=np.float64)
        if mat.shape != (4, 4) or not np.isfinite(mat).all():
            raise ValueError("matrix 必须是有限的 (4, 4) 数组")
        return cls(
            position=(float(mat[0, 3]), float(mat[1, 3]), float(mat[2, 3])),
            matrix=mat.copy(),
        )

    def copy(self) -> "LayerTransform":
        return LayerTransform(
            position=self.position,
            rotation_deg=self.rotation_deg,
            scale=self.scale,
            matrix=self.matrix.copy() if self.matrix is not None else None,
        )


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


@dataclass
class PointCloudData:
    """点云纯数据对象"""

    xyz: np.ndarray
    rgb: Optional[np.ndarray] = None
    intensity: Optional[np.ndarray] = None
    raw_point_count: int = 0
    point_count: int = 0
    sample_step: int = 1
    bounds: Optional[np.ndarray] = None

    def __post_init__(self):
        self.xyz = np.asarray(self.xyz, dtype=np.float32)
        if self.xyz.ndim != 2 or self.xyz.shape[1] != 3:
            raise ValueError("PointCloudData.xyz 形状必须为 (N, 3)")
        if self.rgb is not None:
            self.rgb = np.asarray(self.rgb, dtype=np.float32)
        if self.intensity is not None:
            self.intensity = np.asarray(self.intensity, dtype=np.float32)
        self.point_count = int(len(self.xyz))
        if self.raw_point_count <= 0:
            self.raw_point_count = self.point_count
        if self.bounds is None:
            self.bounds = _compute_bounds(self.xyz)


@dataclass
class SubMeshData:
    """单材质/单纹理子网格纯数据对象"""

    name: str
    vertices: np.ndarray
    faces: np.ndarray
    color: Tuple[float, float, float, float] = (0.78, 0.78, 0.78, 1.0)
    vertex_colors: Optional[np.ndarray] = None
    normals: Optional[np.ndarray] = None
    translucent: bool = False
    render_order: int = 0
    texture: Optional[np.ndarray] = None
    texcoords: Optional[np.ndarray] = None
    bounds: Optional[np.ndarray] = None

    def __post_init__(self):
        self.vertices = np.asarray(self.vertices, dtype=np.float32)
        self.faces = np.asarray(self.faces, dtype=np.int32)
        c = tuple(float(x) for x in self.color)
        if len(c) == 3:
            c = (c[0], c[1], c[2], 1.0)
        self.color = c
        if self.vertex_colors is not None:
            self.vertex_colors = np.asarray(self.vertex_colors, dtype=np.float32)
        if self.normals is not None:
            self.normals = np.asarray(self.normals, dtype=np.float32)
        if self.texture is not None:
            self.texture = np.asarray(self.texture, dtype=np.uint8)
        if self.texcoords is not None:
            self.texcoords = np.asarray(self.texcoords, dtype=np.float32)
        if self.bounds is None:
            self.bounds = _compute_bounds(self.vertices)


@dataclass
class MeshData:
    """网格纯数据对象（可包含多个子网格）"""

    submeshes: List[SubMeshData]
    bounds: Optional[np.ndarray] = None

    def __post_init__(self):
        if self.bounds is None:
            self.bounds = _combine_bounds([sm.bounds for sm in self.submeshes])

    @property
    def vertex_count(self) -> int:
        return sum(len(sm.vertices) for sm in self.submeshes)

    @property
    def face_count(self) -> int:
        return sum(len(sm.faces) for sm in self.submeshes)

    @property
    def vertices(self) -> np.ndarray:
        if len(self.submeshes) == 1:
            return self.submeshes[0].vertices
        if not self.submeshes:
            return np.empty((0, 3), dtype=np.float32)
        return np.vstack([sm.vertices for sm in self.submeshes]).astype(np.float32)

    @property
    def faces(self) -> np.ndarray:
        if len(self.submeshes) == 1:
            return self.submeshes[0].faces
        if not self.submeshes:
            return np.empty((0, 3), dtype=np.int32)
        out = []
        offset = 0
        for sm in self.submeshes:
            out.append(sm.faces + offset)
            offset += len(sm.vertices)
        return np.vstack(out).astype(np.int32)

    @property
    def vertex_colors(self) -> Optional[np.ndarray]:
        if len(self.submeshes) == 1:
            return self.submeshes[0].vertex_colors
        return None

    @property
    def normals(self) -> Optional[np.ndarray]:
        if len(self.submeshes) == 1:
            return self.submeshes[0].normals
        return None

    @property
    def has_vertex_colors(self) -> bool:
        return any(sm.vertex_colors is not None for sm in self.submeshes)

    @property
    def has_textures(self) -> bool:
        return any(sm.texture is not None for sm in self.submeshes)


def build_image_plane_corners(
    width: int,
    height: int,
    pixel_scale: float = 1.0,
    plane: str = "xz",
) -> np.ndarray:
    """生成保留宽高比的三维图片平面局部四角 (左下, 右下, 右上, 左上)"""
    w = float(width) * float(pixel_scale)
    h = float(height) * float(pixel_scale)
    p = (plane or "xz").lower()
    if p == "xy":
        return np.array(
            [[0.0, 0.0, 0.0], [w, 0.0, 0.0], [w, h, 0.0], [0.0, h, 0.0]],
            dtype=np.float32,
        )
    if p == "yz":
        return np.array(
            [[0.0, 0.0, 0.0], [0.0, w, 0.0], [0.0, w, h], [0.0, 0.0, h]],
            dtype=np.float32,
        )
    # 默认 xz 平面（宽沿 X，高沿 Z）
    return np.array(
        [[0.0, 0.0, 0.0], [w, 0.0, 0.0], [w, 0.0, h], [0.0, 0.0, h]],
        dtype=np.float32,
    )


@dataclass
class ImagePlaneData:
    """三维图片平面纯数据对象"""

    rgba: np.ndarray
    width: int
    height: int
    has_alpha: bool = False
    pixel_scale: float = 1.0
    plane: str = "xz"
    corners: Optional[np.ndarray] = None
    bounds: Optional[np.ndarray] = None

    def __post_init__(self):
        self.rgba = np.asarray(self.rgba, dtype=np.uint8)
        if self.rgba.ndim != 3 or self.rgba.shape[2] != 4:
            raise ValueError("ImagePlaneData.rgba 形状必须为 (H, W, 4)")
        self.height = int(self.rgba.shape[0])
        self.width = int(self.rgba.shape[1])
        if self.corners is None:
            self.corners = build_image_plane_corners(self.width, self.height, self.pixel_scale, self.plane)
        else:
            self.corners = np.asarray(self.corners, dtype=np.float32)
        if self.bounds is None:
            self.bounds = _compute_bounds(self.corners)


@dataclass
class SceneAsset:
    """统一的三维场景资源纯数据容器"""

    asset_format: AssetFormat
    source: str
    name: str
    payload: Union[PointCloudData, MeshData, ImagePlaneData]
    source_up: str = AxisUp.UNKNOWN.value
    current_up: str = AxisUp.UNKNOWN.value
    axis_converted: bool = False
    unit_hint: Optional[str] = None
    scale_applied: float = 1.0
    local_bounds: Optional[np.ndarray] = None
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.local_bounds is None:
            self.local_bounds = self.payload.bounds
        elif self.local_bounds is not None:
            self.local_bounds = np.asarray(self.local_bounds, dtype=np.float64)

    def available_color_modes(self) -> List[ColorMode]:
        """返回该资源支持的着色模式"""
        modes = [ColorMode.ORIGINAL, ColorMode.SOLID]
        if isinstance(self.payload, PointCloudData):
            modes.append(ColorMode.HEIGHT)
            if self.payload.rgb is not None:
                modes.append(ColorMode.RGB)
            if self.payload.intensity is not None:
                modes.append(ColorMode.INTENSITY)
        elif isinstance(self.payload, MeshData):
            modes.append(ColorMode.HEIGHT)
            if self.payload.has_vertex_colors:
                modes.append(ColorMode.VERTEX)
        return modes


# ==================== 公共工具 ====================


def detect_asset_format(path: Union[str, Path], hint: Optional[AssetFormat] = None) -> AssetFormat:
    if hint is not None:
        return hint
    suffix = Path(path).suffix.lower()
    fmt = _FORMAT_BY_SUFFIX.get(suffix)
    if fmt is None:
        raise SceneError(
            f"不支持的文件格式: {suffix or '(无扩展名)'}",
            code="UNSUPPORTED_FORMAT",
            source=str(path),
            hint=f"支持的格式: {', '.join(sorted(_FORMAT_BY_SUFFIX.keys()))}",
        )
    return fmt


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


def _open3d_temp_path(src_path: Path):
    """为不支持非 ASCII 路径的第三方 C++ 读取器创建临时 ASCII 路径"""
    src_str = str(src_path)
    if all(ord(c) < 128 for c in src_str):
        return src_str, False
    fd, temp_path = tempfile.mkstemp(suffix=src_path.suffix or ".pcd")
    os.close(fd)
    os.remove(temp_path)
    try:
        os.link(src_str, temp_path)
    except OSError:
        shutil.copy2(src_str, temp_path)
    return temp_path, True


# ==================== PCD 读取器 ====================


def _parse_pcd_header(path: Path) -> Dict[str, Any]:
    header: Dict[str, Any] = {
        "fields": [],
        "sizes": [],
        "types": [],
        "counts": [],
        "width": 0,
        "height": 1,
        "points": None,
        "data_type": None,
        "header_len": 0,
    }
    try:
        with path.open("rb") as f:
            while True:
                line = f.readline()
                if not line:
                    break
                text = line.decode("utf-8", errors="ignore").strip()
                if not text or text.startswith("#"):
                    continue
                parts = text.split()
                key = parts[0].upper()
                try:
                    if key == "FIELDS":
                        header["fields"] = parts[1:]
                    elif key == "SIZE":
                        header["sizes"] = [int(x) for x in parts[1:]]
                    elif key == "TYPE":
                        header["types"] = [x.upper() for x in parts[1:]]
                    elif key == "COUNT":
                        header["counts"] = [int(x) for x in parts[1:]]
                    elif key == "WIDTH":
                        header["width"] = int(parts[1])
                    elif key == "HEIGHT":
                        header["height"] = int(parts[1])
                    elif key == "POINTS":
                        header["points"] = int(parts[1])
                    elif key == "DATA":
                        if len(parts) < 2:
                            raise SceneError(
                                "PCD DATA 头缺少编码类型",
                                code="INVALID_PCD_HEADER",
                                source=str(path),
                                asset_format=AssetFormat.PCD,
                            )
                        header["data_type"] = parts[1].lower()
                        header["header_len"] = f.tell()
                        break
                except (ValueError, IndexError) as exc:
                    raise SceneError(
                        f"PCD 头字段 {key} 格式错误: {text}",
                        code="INVALID_PCD_HEADER",
                        source=str(path),
                        asset_format=AssetFormat.PCD,
                    ) from exc
    except OSError as exc:
        raise SceneError(
            f"无法打开 PCD 文件: {exc}",
            code="IO_ERROR",
            source=str(path),
            asset_format=AssetFormat.PCD,
        ) from exc

    if header["data_type"] is None:
        raise SceneError(
            "PCD 文件缺少 DATA 头声明",
            code="INVALID_PCD_HEADER",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )

    fields = header["fields"]
    if not fields:
        raise SceneError(
            "PCD 文件缺少 FIELDS 头声明",
            code="INVALID_PCD_HEADER",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )
    if header["data_type"] not in ("ascii", "binary", "binary_compressed"):
        raise SceneError(
            f"不支持的 PCD 数据格式: {header['data_type']}",
            code="UNSUPPORTED_PCD_ENCODING",
            source=str(path),
            asset_format=AssetFormat.PCD,
            hint="支持 ascii、binary，以及安装 Open3D 后的 binary_compressed",
        )
    if not header["counts"]:
        header["counts"] = [1] * len(fields)
    if len(header["sizes"]) != len(fields) or len(header["types"]) != len(fields) or len(header["counts"]) != len(fields):
        raise SceneError(
            "PCD 头中 FIELDS/SIZE/TYPE/COUNT 长度不一致",
            code="INVALID_PCD_HEADER",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )
    if any(c <= 0 for c in header["counts"]):
        raise SceneError(
            "PCD COUNT 字段必须为正整数",
            code="INVALID_PCD_HEADER",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )
    if header["points"] is None:
        header["points"] = max(0, header["width"]) * max(0, header["height"])
    if header["points"] < 0:
        raise SceneError(
            f"PCD POINTS 不能为负数: {header['points']}",
            code="INVALID_PCD_HEADER",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )
    return header


def _pcd_scalar_dtype(type_char: str, size: int) -> np.dtype:
    t = type_char.upper()
    if t == "F":
        table = {4: "<f4", 8: "<f8"}
    elif t == "I":
        table = {1: "i1", 2: "<i2", 4: "<i4", 8: "<i8"}
    elif t == "U":
        table = {1: "u1", 2: "<u2", 4: "<u4", 8: "<u8"}
    else:
        raise ValueError(f"不支持的 PCD TYPE: {type_char}")
    if size not in table:
        raise ValueError(f"不支持的 PCD 字段大小: {type_char}{size}")
    return np.dtype(table[size])


def _extract_pcd_rgb(field_arrays: Dict[str, np.ndarray], warnings: List[str]) -> Optional[np.ndarray]:
    packed_key = "rgb" if "rgb" in field_arrays else ("rgba" if "rgba" in field_arrays else None)
    if packed_key is not None:
        raw = field_arrays[packed_key]
        if raw.dtype == np.float32:
            packed = raw.view(np.uint32)
        elif raw.dtype == np.float64:
            packed = raw.astype(np.float32).view(np.uint32)
        else:
            packed = raw.astype(np.uint32)
        r = ((packed >> 16) & 0xFF).astype(np.float32) / 255.0
        g = ((packed >> 8) & 0xFF).astype(np.float32) / 255.0
        b = (packed & 0xFF).astype(np.float32) / 255.0
        return np.column_stack((r, g, b)).astype(np.float32)

    if all(k in field_arrays for k in ("r", "g", "b")):
        r = field_arrays["r"].astype(np.float32)
        g = field_arrays["g"].astype(np.float32)
        b = field_arrays["b"].astype(np.float32)
        max_val = float(max(r.max(initial=0.0), g.max(initial=0.0), b.max(initial=0.0)))
        if max_val > 1.0 or field_arrays["r"].dtype.kind in ("u", "i"):
            r = np.clip(r / 255.0, 0.0, 1.0)
            g = np.clip(g / 255.0, 0.0, 1.0)
            b = np.clip(b / 255.0, 0.0, 1.0)
        return np.column_stack((r, g, b)).astype(np.float32)

    return None


def _read_pcd_compressed(path: Path, header: Dict[str, Any], options: ReadOptions) -> Tuple[np.ndarray, Optional[np.ndarray], Optional[np.ndarray], List[str]]:
    warnings: List[str] = []
    if not options.allow_open3d:
        raise SceneError(
            "binary_compressed PCD 需要可选依赖 Open3D（当前已禁用）",
            code="MISSING_DEPENDENCY",
            source=str(path),
            asset_format=AssetFormat.PCD,
            hint="安装 Open3D 并启用 allow_open3d=True",
        )
    try:
        o3d = importlib.import_module("open3d")
    except ImportError as exc:
        raise SceneError(
            "读取 binary_compressed PCD 需要可选依赖 Open3D，当前环境未安装",
            code="MISSING_DEPENDENCY",
            source=str(path),
            asset_format=AssetFormat.PCD,
            hint="请运行: pip install open3d，或将 PCD 转为 ASCII/Binary 格式",
        ) from exc

    load_path, is_temp = _open3d_temp_path(path)
    try:
        pcd = o3d.io.read_point_cloud(load_path)
    except Exception as exc:
        raise SceneError(
            f"Open3D 读取压缩 PCD 失败: {exc}",
            code="PCD_DECODE_ERROR",
            source=str(path),
            asset_format=AssetFormat.PCD,
        ) from exc
    finally:
        if is_temp and os.path.exists(load_path):
            try:
                os.remove(load_path)
            except OSError:
                pass

    xyz = np.asarray(pcd.points, dtype=np.float32)
    rgb = np.asarray(pcd.colors, dtype=np.float32) if pcd.has_colors() else None
    if "intensity" in header["fields"]:
        warnings.append("binary_compressed PCD 经 Open3D 读取时不保留 intensity 字段")
    return xyz, rgb, None, warnings


def _read_pcd(path: Path, options: ReadOptions) -> SceneAsset:
    if path.stat().st_size == 0:
        raise SceneError(
            "PCD 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )

    header = _parse_pcd_header(path)
    fields = header["fields"]
    sizes = header["sizes"]
    types = header["types"]
    counts = header["counts"]
    expected_points = header["points"]
    data_type = header["data_type"]
    warnings: List[str] = []

    if not all(axis in fields for axis in ("x", "y", "z")):
        raise SceneError(
            f"PCD 缺少必要的 x/y/z 字段，当前字段: {fields}",
            code="MISSING_XYZ",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )
    if expected_points == 0:
        raise SceneError(
            "PCD 文件不包含任何点（POINTS=0）",
            code="EMPTY_POINTCLOUD",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )

    rgb: Optional[np.ndarray] = None
    intensity: Optional[np.ndarray] = None

    if data_type == "binary_compressed":
        xyz, rgb, intensity, c_warnings = _read_pcd_compressed(path, header, options)
        warnings.extend(c_warnings)
    else:
        # 展开字段列表（处理 COUNT > 1 与重复填充字段名）
        expanded: List[Tuple[str, np.dtype, int]] = []
        used_names = set()
        for f_name, f_size, f_type, f_count in zip(fields, sizes, types, counts):
            try:
                dt = _pcd_scalar_dtype(f_type, f_size)
            except ValueError as exc:
                raise SceneError(
                    str(exc),
                    code="INVALID_PCD_HEADER",
                    source=str(path),
                    asset_format=AssetFormat.PCD,
                ) from exc
            if f_count > 1:
                warnings.append(f"PCD 字段 {f_name} 的 COUNT={f_count}，仅保留首分量用于常规属性")
            for ci in range(f_count):
                key = f_name if ci == 0 else f"{f_name}_c{ci}"
                suffix = 0
                unique = key
                while unique in used_names:
                    suffix += 1
                    unique = f"{key}_{suffix}"
                used_names.add(unique)
                expanded.append((unique, dt, ci))

        dtype_spec = [(name, dt) for name, dt, _ in expanded]
        record_dtype = np.dtype(dtype_spec)

        if data_type == "binary":
            with path.open("rb") as f:
                f.seek(header["header_len"])
                raw = f.read()
            required_bytes = expected_points * record_dtype.itemsize
            if len(raw) < required_bytes:
                raise SceneError(
                    f"Binary PCD 数据截断：期望至少 {required_bytes} 字节，实际 {len(raw)} 字节",
                    code="TRUNCATED_FILE",
                    source=str(path),
                    asset_format=AssetFormat.PCD,
                )
            if len(raw) > required_bytes:
                raw = raw[:required_bytes]
            records = np.frombuffer(raw, dtype=record_dtype, count=expected_points)
            field_arrays = {name: records[name].copy() for name, _, _ in expanded}
        else:
            # ASCII
            with path.open("rb") as f:
                f.seek(header["header_len"])
                text_lines = f.read().decode("utf-8", errors="replace").splitlines()
            rows = []
            col_count = len(expanded)
            for line_no, raw_line in enumerate(text_lines, start=1):
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                tokens = line.split()
                if len(tokens) < col_count:
                    raise SceneError(
                        f"ASCII PCD 第 {line_no} 行列数不足：期望 {col_count}，实际 {len(tokens)}",
                        code="TRUNCATED_FILE",
                        source=str(path),
                        asset_format=AssetFormat.PCD,
                    )
                rows.append(tokens[:col_count])
                if len(rows) >= expected_points:
                    break
            if len(rows) < expected_points:
                raise SceneError(
                    f"ASCII PCD 数据截断：头声明 {expected_points} 点，实际仅解析 {len(rows)} 点",
                    code="TRUNCATED_FILE",
                    source=str(path),
                    asset_format=AssetFormat.PCD,
                )
            field_arrays = {}
            for col_idx, (name, dt, _) in enumerate(expanded):
                col_tokens = [r[col_idx] for r in rows]
                try:
                    field_arrays[name] = np.array(col_tokens, dtype=dt)
                except ValueError as exc:
                    raise SceneError(
                        f"ASCII PCD 字段 {name} 无法解析为数值: {exc}",
                        code="INVALID_PCD_DATA",
                        source=str(path),
                        asset_format=AssetFormat.PCD,
                    ) from exc

        x = field_arrays["x"].astype(np.float32)
        y = field_arrays["y"].astype(np.float32)
        z = field_arrays["z"].astype(np.float32)
        xyz = np.column_stack((x, y, z)).astype(np.float32)
        rgb = _extract_pcd_rgb(field_arrays, warnings)
        if "intensity" in field_arrays:
            intensity = field_arrays["intensity"].astype(np.float32)

    raw_point_count = int(len(xyz))
    if raw_point_count == 0:
        raise SceneError(
            "PCD 文件未包含有效点数据",
            code="EMPTY_POINTCLOUD",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )

    finite_mask = np.isfinite(xyz).all(axis=1)
    non_finite_count = int(raw_point_count - int(finite_mask.sum()))
    if non_finite_count == raw_point_count:
        raise SceneError(
            "PCD 全部点坐标均为非有限值（NaN/Inf）",
            code="NON_FINITE_COORDS",
            source=str(path),
            asset_format=AssetFormat.PCD,
        )
    if non_finite_count > 0:
        warnings.append(f"已过滤 {non_finite_count} 个非有限坐标点（NaN/Inf）")
        xyz = xyz[finite_mask]
        if rgb is not None:
            rgb = rgb[finite_mask]
        if intensity is not None:
            intensity = intensity[finite_mask]

    if rgb is not None:
        rgb_finite = np.isfinite(rgb).all(axis=1)
        if not rgb_finite.all():
            warnings.append("部分 RGB 值非有限，已钳位为 0")
            rgb = np.nan_to_num(rgb, nan=0.0, posinf=1.0, neginf=0.0)
        rgb = np.clip(rgb, 0.0, 1.0).astype(np.float32)

    if intensity is not None and not np.isfinite(intensity).all():
        warnings.append("部分 intensity 值非有限，已替换为 0")
        intensity = np.nan_to_num(intensity, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)

    # 采样（支持显式步长与 max_points 预算）
    step = options.normalized_step()
    if options.max_points is not None and options.max_points > 0:
        current_count = len(xyz)
        budget_step = int(math.ceil(current_count / float(options.max_points)))
        if budget_step > step:
            step = budget_step
            warnings.append(f"根据点数预算 {options.max_points} 自动采样，实际步长={step}")

    if step > 1:
        xyz = xyz[::step].copy()
        if rgb is not None:
            rgb = rgb[::step].copy()
        if intensity is not None:
            intensity = intensity[::step].copy()

    scale = options.normalized_scale()
    xyz = _apply_scale_to_array(xyz, scale)

    payload = PointCloudData(
        xyz=xyz,
        rgb=rgb,
        intensity=intensity,
        raw_point_count=raw_point_count,
        point_count=len(xyz),
        sample_step=step,
    )
    metadata = {
        "encoding": data_type,
        "fields": list(fields),
        "raw_point_count": raw_point_count,
        "point_count": len(xyz),
        "sample_step": step,
        "non_finite_filtered": non_finite_count,
        "has_rgb": rgb is not None,
        "has_intensity": intensity is not None,
    }
    return SceneAsset(
        asset_format=AssetFormat.PCD,
        source=str(path),
        name=path.name,
        payload=payload,
        source_up=AxisUp.UNKNOWN.value,
        current_up=AxisUp.UNKNOWN.value,
        axis_converted=False,
        unit_hint=None,
        scale_applied=scale,
        local_bounds=payload.bounds,
        warnings=warnings,
        metadata=metadata,
    )


# ==================== STL 读取器（纯 Python + NumPy） ====================


def _is_binary_stl(raw: bytes) -> bool:
    if len(raw) < 84:
        return False
    tri_count = struct.unpack_from("<I", raw, 80)[0]
    if 84 + tri_count * 50 == len(raw):
        return True
    # 若不以 solid 开头，按二进制处理（后续会严格校验截断）
    head = raw[:80].lstrip()
    if not head.lower().startswith(b"solid"):
        return True
    # 以 solid 开头但同时含 NUL 字节，通常是二进制 STL
    return b"\x00" in raw[:84]


def _read_stl(path: Path, options: ReadOptions) -> SceneAsset:
    raw = path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "STL 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(path),
            asset_format=AssetFormat.STL,
        )

    warnings: List[str] = []
    if _is_binary_stl(raw):
        encoding = "binary"
        if len(raw) < 84:
            raise SceneError(
                f"Binary STL 文件头截断（期望 >= 84 字节，实际 {len(raw)} 字节）",
                code="TRUNCATED_FILE",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        tri_count = struct.unpack_from("<I", raw, 80)[0]
        if tri_count == 0:
            raise SceneError(
                "Binary STL 不包含三角面（0 个三角形）",
                code="EMPTY_MESH",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        expected_len = 84 + tri_count * 50
        if len(raw) < expected_len:
            raise SceneError(
                f"Binary STL 数据截断：期望 {expected_len} 字节，实际 {len(raw)} 字节",
                code="TRUNCATED_FILE",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        tri_dtype = np.dtype(
            [
                ("normal", "<f4", (3,)),
                ("v0", "<f4", (3,)),
                ("v1", "<f4", (3,)),
                ("v2", "<f4", (3,)),
                ("attr", "<u2"),
            ]
        )
        tris = np.frombuffer(raw, dtype=tri_dtype, count=tri_count, offset=84)
        vertices = np.empty((tri_count * 3, 3), dtype=np.float32)
        vertices[0::3] = tris["v0"]
        vertices[1::3] = tris["v1"]
        vertices[2::3] = tris["v2"]
        faces = np.arange(tri_count * 3, dtype=np.int32).reshape((tri_count, 3))
    else:
        encoding = "ascii"
        try:
            text = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            text = raw.decode("latin-1", errors="replace")
            warnings.append("ASCII STL 使用 latin-1 回退解码")

        verts_list: List[List[float]] = []
        for line_no, raw_line in enumerate(text.splitlines(), start=1):
            stripped = raw_line.strip()
            if stripped.lower().startswith("vertex "):
                parts = stripped.split()
                if len(parts) < 4:
                    raise SceneError(
                        f"ASCII STL 第 {line_no} 行 vertex 坐标不足: {stripped}",
                        code="INVALID_STL_DATA",
                        source=str(path),
                        asset_format=AssetFormat.STL,
                    )
                try:
                    verts_list.append([float(parts[1]), float(parts[2]), float(parts[3])])
                except ValueError as exc:
                    raise SceneError(
                        f"ASCII STL 第 {line_no} 行 vertex 数值非法: {stripped}",
                        code="INVALID_STL_DATA",
                        source=str(path),
                        asset_format=AssetFormat.STL,
                    ) from exc

        if len(verts_list) == 0:
            raise SceneError(
                "ASCII STL 不包含任何顶点或三角面",
                code="EMPTY_MESH",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        if len(verts_list) % 3 != 0:
            raise SceneError(
                f"ASCII STL 顶点数不是 3 的倍数（{len(verts_list)}），文件可能截断",
                code="TRUNCATED_FILE",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        vertices = np.asarray(verts_list, dtype=np.float32)
        tri_count = len(vertices) // 3
        faces = np.arange(tri_count * 3, dtype=np.int32).reshape((tri_count, 3))

    if not np.isfinite(vertices).all():
        raise SceneError(
            "STL 包含非有限顶点坐标（NaN/Inf）",
            code="NON_FINITE_COORDS",
            source=str(path),
            asset_format=AssetFormat.STL,
        )

    scale = options.normalized_scale()
    vertices = _apply_scale_to_array(vertices, scale)
    normals = _compute_vertex_normals(vertices, faces)

    submesh = SubMeshData(
        name=path.stem,
        vertices=vertices,
        faces=faces,
        color=(0.76, 0.79, 0.84, 1.0),
        normals=normals,
        translucent=False,
        render_order=0,
    )
    payload = MeshData(submeshes=[submesh])
    metadata = {
        "encoding": encoding,
        "vertex_count": int(len(vertices)),
        "face_count": int(len(faces)),
    }
    return SceneAsset(
        asset_format=AssetFormat.STL,
        source=str(path),
        name=path.name,
        payload=payload,
        source_up=AxisUp.UNKNOWN.value,
        current_up=AxisUp.UNKNOWN.value,
        axis_converted=False,
        unit_hint=None,
        scale_applied=scale,
        local_bounds=payload.bounds,
        warnings=warnings,
        metadata=metadata,
    )


# ==================== PLY 读取器（纯 Python + NumPy） ====================


def _parse_ply_header(raw: bytes, path: Path) -> Dict[str, Any]:
    marker = b"end_header"
    idx = raw.find(marker)
    if idx < 0:
        raise SceneError(
            "PLY 文件缺少 end_header 标记",
            code="INVALID_PLY_HEADER",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )
    line_end = raw.find(b"\n", idx)
    if line_end < 0:
        header_end = len(raw)
        header_bytes = raw
    else:
        header_end = line_end + 1
        header_bytes = raw[:header_end]

    lines = header_bytes.decode("ascii", errors="replace").splitlines()
    if not lines or lines[0].strip().lower() != "ply":
        raise SceneError(
            "PLY 文件头必须以 'ply' 开头",
            code="INVALID_PLY_HEADER",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    fmt: Optional[str] = None
    elements: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    for raw_line in lines[1:]:
        line = raw_line.strip()
        if not line or line.startswith("comment ") or line.startswith("obj_info "):
            continue
        if line == "end_header":
            break
        parts = line.split()
        kw = parts[0]
        if kw == "format" and len(parts) >= 2:
            fmt = parts[1].lower()
        elif kw == "element" and len(parts) >= 3:
            try:
                el_count = int(parts[2])
            except ValueError as exc:
                raise SceneError(
                    f"PLY element 数量非法: {line}",
                    code="INVALID_PLY_HEADER",
                    source=str(path),
                    asset_format=AssetFormat.PLY,
                ) from exc
            if el_count < 0:
                raise SceneError(
                    f"PLY element 数量不能为负数: {line}",
                    code="INVALID_PLY_HEADER",
                    source=str(path),
                    asset_format=AssetFormat.PLY,
                )
            current = {"name": parts[1], "count": el_count, "properties": [], "_seen_props": set()}
            elements.append(current)
        elif kw == "property" and current is not None:
            if len(parts) >= 5 and parts[1] == "list":
                prop_name = parts[4]
                if prop_name in current["_seen_props"]:
                    raise SceneError(
                        f"PLY 元素 {current['name']} 存在重复属性名: {prop_name}",
                        code="INVALID_PLY_HEADER",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                current["_seen_props"].add(prop_name)
                current["properties"].append(
                    {
                        "kind": "list",
                        "count_type": parts[2].lower(),
                        "item_type": parts[3].lower(),
                        "name": prop_name,
                    }
                )
            elif len(parts) >= 3:
                prop_name = parts[2]
                if prop_name in current["_seen_props"]:
                    raise SceneError(
                        f"PLY 元素 {current['name']} 存在重复属性名: {prop_name}",
                        code="INVALID_PLY_HEADER",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                current["_seen_props"].add(prop_name)
                current["properties"].append(
                    {
                        "kind": "scalar",
                        "type": parts[1].lower(),
                        "name": prop_name,
                    }
                )

    for el in elements:
        el.pop("_seen_props", None)

    if fmt not in ("ascii", "binary_little_endian", "binary_big_endian"):
        raise SceneError(
            f"不支持的 PLY 格式: {fmt}",
            code="UNSUPPORTED_PLY_FORMAT",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    return {"format": fmt, "elements": elements, "data_offset": header_end}


def _ply_normalize_color(arr: np.ndarray, is_float: bool) -> np.ndarray:
    c = arr.astype(np.float32)
    if not is_float:
        kind = arr.dtype.kind
        itemsize = arr.dtype.itemsize
        if kind == "u" and itemsize == 2:
            max_possible = 65535.0
        elif kind == "u" and itemsize == 4:
            max_possible = 4294967295.0
        elif kind == "i" and itemsize == 2:
            max_possible = 32767.0
        elif kind == "i" and itemsize == 1:
            max_possible = 127.0
        else:
            max_possible = 255.0
        c = c / max_possible
    return np.clip(c, 0.0, 1.0)


def _read_ply(path: Path, options: ReadOptions) -> SceneAsset:
    raw = path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "PLY 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    header = _parse_ply_header(raw, path)
    fmt = header["format"]
    elements = header["elements"]
    data_offset = header["data_offset"]
    warnings: List[str] = []

    vertex_el = next((e for e in elements if e["name"] == "vertex"), None)
    face_el = next((e for e in elements if e["name"] == "face"), None)

    if vertex_el is None or vertex_el["count"] <= 0:
        raise SceneError(
            "PLY 文件不含有效顶点数据",
            code="EMPTY_MESH",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    # 明确识别无面纯点云 PLY，绝不加载成功却空白
    if face_el is None or face_el["count"] <= 0:
        raise SceneError(
            "PLY 文件不含三角面（纯点云 PLY）",
            code="UNSUPPORTED_PLY_POINTCLOUD",
            source=str(path),
            asset_format=AssetFormat.PLY,
            hint="首版 PLY 读取器仅支持含三角面的网格；纯点云请转换为 PCD 后加载",
        )

    v_props = [p for p in vertex_el["properties"] if p["kind"] == "scalar"]
    v_names = [p["name"] for p in v_props]
    if not all(axis in v_names for axis in ("x", "y", "z")):
        raise SceneError(
            f"PLY vertex 元素缺少 x/y/z 属性，当前属性: {v_names}",
            code="MISSING_XYZ",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    face_list_prop = next(
        (p for p in face_el["properties"] if p["kind"] == "list" and p["name"] in ("vertex_indices", "vertex_index")),
        None,
    )
    if face_list_prop is None:
        face_list_prop = next(
            (p for p in face_el["properties"] if p["kind"] == "list"),
            None,
        )
    if face_list_prop is None:
        raise SceneError(
            "PLY face 元素缺少顶点索引列表属性",
            code="INVALID_PLY_DATA",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )
    face_index_prop_name = face_list_prop["name"]

    vertex_count = int(vertex_el["count"])
    face_count = int(face_el["count"])
    vertex_data: Dict[str, np.ndarray] = {}
    triangles: List[Tuple[int, int, int]] = []

    if fmt == "ascii":
        body_lines = raw[data_offset:].decode("utf-8", errors="replace").splitlines()
        non_empty = [ln.strip() for ln in body_lines if ln.strip()]
        cursor = 0
        for el in elements:
            count = int(el["count"])
            props = el["properties"]
            if el["name"] == "vertex":
                if cursor + count > len(non_empty):
                    raise SceneError(
                        f"ASCII PLY 顶点数据截断：期望 {count} 行，实际 {max(0, len(non_empty) - cursor)} 行",
                        code="TRUNCATED_FILE",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                v_rows = []
                n_cols = len(v_props)
                for i in range(count):
                    parts = non_empty[cursor + i].split()
                    if len(parts) < n_cols:
                        raise SceneError(
                            f"ASCII PLY 第 {i + 1} 个顶点属性不足：期望 {n_cols}，实际 {len(parts)}",
                            code="TRUNCATED_FILE",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        )
                    v_rows.append(parts[:n_cols])
                for col_idx, prop in enumerate(v_props):
                    np_code = _PLY_TYPE_MAP.get(prop["type"])
                    if np_code is None:
                        raise SceneError(
                            f"不支持的 PLY 属性类型: {prop['type']}",
                            code="INVALID_PLY_HEADER",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        )
                    try:
                        vertex_data[prop["name"]] = np.array([r[col_idx] for r in v_rows], dtype=np.dtype(np_code))
                    except ValueError as exc:
                        raise SceneError(
                            f"ASCII PLY 顶点属性 {prop['name']} 解析失败: {exc}",
                            code="INVALID_PLY_DATA",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        ) from exc
                cursor += count
            elif el["name"] == "face":
                if cursor + count > len(non_empty):
                    raise SceneError(
                        f"ASCII PLY 面数据截断：期望 {count} 行，实际 {max(0, len(non_empty) - cursor)} 行",
                        code="TRUNCATED_FILE",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                for i in range(count):
                    parts = non_empty[cursor + i].split()
                    tok_idx = 0
                    found_indices: Optional[List[int]] = None
                    for p in props:
                        if p["kind"] == "scalar":
                            if tok_idx >= len(parts):
                                raise SceneError(
                                    f"ASCII PLY 第 {i + 1} 个面标量属性 {p['name']} 截断",
                                    code="TRUNCATED_FILE",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            tok_idx += 1
                        else:
                            if tok_idx >= len(parts):
                                raise SceneError(
                                    f"ASCII PLY 第 {i + 1} 个面列表属性 {p['name']} 缺少长度",
                                    code="INVALID_PLY_DATA",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            try:
                                n_items = int(parts[tok_idx])
                            except ValueError as exc:
                                raise SceneError(
                                    f"ASCII PLY 第 {i + 1} 个面列表长度非法",
                                    code="INVALID_PLY_DATA",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                ) from exc
                            tok_idx += 1
                            if n_items < 0 or tok_idx + n_items > len(parts):
                                raise SceneError(
                                    f"ASCII PLY 第 {i + 1} 个面顶点数量异常（期望 {n_items}，实际 {max(0, len(parts) - tok_idx)}）",
                                    code="INVALID_FACE_INDEX",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            if p["name"] == face_index_prop_name:
                                if n_items < 3:
                                    raise SceneError(
                                        f"ASCII PLY 第 {i + 1} 个面顶点数小于 3（{n_items}）",
                                        code="INVALID_FACE_INDEX",
                                        source=str(path),
                                        asset_format=AssetFormat.PLY,
                                    )
                                try:
                                    found_indices = [int(tok) for tok in parts[tok_idx : tok_idx + n_items]]
                                except ValueError as exc:
                                    raise SceneError(
                                        f"ASCII PLY 第 {i + 1} 个面索引非法",
                                        code="INVALID_PLY_DATA",
                                        source=str(path),
                                        asset_format=AssetFormat.PLY,
                                    ) from exc
                            tok_idx += n_items
                    if found_indices is None:
                        raise SceneError(
                            f"ASCII PLY 第 {i + 1} 个面缺少顶点索引列表",
                            code="INVALID_PLY_DATA",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        )
                    for k in range(1, len(found_indices) - 1):
                        triangles.append((found_indices[0], found_indices[k], found_indices[k + 1]))
                cursor += count
            else:
                cursor += count
    else:
        endian = "<" if fmt == "binary_little_endian" else ">"
        pos = data_offset
        for el in elements:
            count = int(el["count"])
            props = el["properties"]
            if all(p["kind"] == "scalar" for p in props):
                dtype_fields = []
                for p in props:
                    code = _PLY_TYPE_MAP.get(p["type"])
                    if code is None:
                        raise SceneError(
                            f"不支持的 PLY 属性类型: {p['type']}",
                            code="INVALID_PLY_HEADER",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        )
                    dtype_fields.append((p["name"], np.dtype(endian + code)))
                dt = np.dtype(dtype_fields)
                need = count * dt.itemsize
                if pos + need > len(raw):
                    raise SceneError(
                        f"Binary PLY 元素 {el['name']} 数据截断：期望 {need} 字节，实际 {max(0, len(raw) - pos)} 字节",
                        code="TRUNCATED_FILE",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                if el["name"] == "vertex":
                    recs = np.frombuffer(raw, dtype=dt, count=count, offset=pos)
                    for p in props:
                        vertex_data[p["name"]] = recs[p["name"]].copy()
                pos += need
            else:
                # 按属性声明顺序逐个消费标量/列表，兼容任意顺序与额外 list 属性
                is_face = el["name"] == "face"
                if not is_face:
                    warnings.append(f"已跳过未解析的二进制 PLY 元素: {el['name']}")
                compiled_props = []
                for p in props:
                    if p["kind"] == "scalar":
                        code = _PLY_TYPE_MAP.get(p["type"])
                        if code is None:
                            raise SceneError(
                                f"不支持的 PLY 属性类型: {p['type']}",
                                code="INVALID_PLY_HEADER",
                                source=str(path),
                                asset_format=AssetFormat.PLY,
                            )
                        compiled_props.append(("scalar", p["name"], np.dtype(endian + code), None))
                    else:
                        c_code = _PLY_TYPE_MAP.get(p["count_type"])
                        i_code = _PLY_TYPE_MAP.get(p["item_type"])
                        if c_code is None or i_code is None:
                            raise SceneError(
                                f"不支持的 PLY 列表类型: {p['name']}",
                                code="INVALID_PLY_HEADER",
                                source=str(path),
                                asset_format=AssetFormat.PLY,
                            )
                        compiled_props.append(("list", p["name"], np.dtype(endian + c_code), np.dtype(endian + i_code)))

                for ei in range(count):
                    for kind, p_name, dt1, dt2 in compiled_props:
                        if kind == "scalar":
                            if pos + dt1.itemsize > len(raw):
                                raise SceneError(
                                    f"Binary PLY 元素 {el['name']}[{ei}] 属性 {p_name} 截断",
                                    code="TRUNCATED_FILE",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            pos += dt1.itemsize
                        else:
                            if pos + dt1.itemsize > len(raw):
                                raise SceneError(
                                    f"Binary PLY 元素 {el['name']}[{ei}] 列表 {p_name} 计数截断",
                                    code="TRUNCATED_FILE",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            n_items = int(np.frombuffer(raw, dtype=dt1, count=1, offset=pos)[0])
                            pos += dt1.itemsize
                            if n_items < 0:
                                raise SceneError(
                                    f"Binary PLY 元素 {el['name']}[{ei}] 列表 {p_name} 长度为负（{n_items}）",
                                    code="INVALID_FACE_INDEX" if is_face else "INVALID_PLY_DATA",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            need_items = n_items * dt2.itemsize
                            if pos + need_items > len(raw):
                                raise SceneError(
                                    f"Binary PLY 元素 {el['name']}[{ei}] 列表 {p_name} 数据截断",
                                    code="TRUNCATED_FILE",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            if is_face and p_name == face_index_prop_name:
                                if n_items < 3:
                                    raise SceneError(
                                        f"Binary PLY 面 {ei} 顶点数小于 3（{n_items}）",
                                        code="INVALID_FACE_INDEX",
                                        source=str(path),
                                        asset_format=AssetFormat.PLY,
                                    )
                                idxs = np.frombuffer(raw, dtype=dt2, count=n_items, offset=pos).astype(np.int64)
                                for k in range(1, n_items - 1):
                                    triangles.append((int(idxs[0]), int(idxs[k]), int(idxs[k + 1])))
                            pos += need_items

    if not triangles:
        raise SceneError(
            "PLY 文件未解析出有效三角面（纯点云）",
            code="UNSUPPORTED_PLY_POINTCLOUD",
            source=str(path),
            asset_format=AssetFormat.PLY,
            hint="首版 PLY 读取器仅支持含三角面的网格；纯点云请转换为 PCD 后加载",
        )

    vertices = np.column_stack(
        (
            vertex_data["x"].astype(np.float32),
            vertex_data["y"].astype(np.float32),
            vertex_data["z"].astype(np.float32),
        )
    )
    if not np.isfinite(vertices).all():
        raise SceneError(
            "PLY 包含非有限顶点坐标（NaN/Inf）",
            code="NON_FINITE_COORDS",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    faces = np.asarray(triangles, dtype=np.int64)
    if (faces < 0).any() or (faces >= vertex_count).any():
        raise SceneError(
            f"PLY 存在越界三角面索引（有效范围 0..{vertex_count - 1}）",
            code="INVALID_FACE_INDEX",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )
    faces_i32 = faces.astype(np.int32)

    # 顶点颜色
    vertex_colors: Optional[np.ndarray] = None
    color_keys = None
    if all(k in vertex_data for k in ("red", "green", "blue")):
        color_keys = ("red", "green", "blue", "alpha" if "alpha" in vertex_data else None)
    elif all(k in vertex_data for k in ("r", "g", "b")):
        color_keys = ("r", "g", "b", "a" if "a" in vertex_data else None)

    if color_keys is not None:
        rk, gk, bk, ak = color_keys
        r_arr = vertex_data[rk]
        is_float = r_arr.dtype.kind == "f"
        r = _ply_normalize_color(r_arr, is_float)
        g = _ply_normalize_color(vertex_data[gk], is_float)
        b = _ply_normalize_color(vertex_data[bk], is_float)
        if ak is not None:
            a_arr = vertex_data[ak]
            a = _ply_normalize_color(a_arr, a_arr.dtype.kind == "f")
        else:
            a = np.ones((vertex_count,), dtype=np.float32)
        vertex_colors = np.column_stack((r, g, b, a)).astype(np.float32)

    normals: Optional[np.ndarray] = None
    if all(k in vertex_data for k in ("nx", "ny", "nz")):
        n_arr = np.column_stack(
            (
                vertex_data["nx"].astype(np.float32),
                vertex_data["ny"].astype(np.float32),
                vertex_data["nz"].astype(np.float32),
            )
        )
        if np.isfinite(n_arr).all():
            normals = n_arr
    if normals is None:
        normals = _compute_vertex_normals(vertices, faces_i32)

    scale = options.normalized_scale()
    vertices = _apply_scale_to_array(vertices, scale)

    translucent = bool(vertex_colors is not None and (vertex_colors[:, 3] < 0.99).any())
    submesh = SubMeshData(
        name=path.stem,
        vertices=vertices,
        faces=faces_i32,
        color=(0.78, 0.78, 0.78, 1.0),
        vertex_colors=vertex_colors,
        normals=normals,
        translucent=translucent,
        render_order=10 if translucent else 0,
    )
    payload = MeshData(submeshes=[submesh])
    metadata = {
        "encoding": fmt,
        "vertex_count": int(len(vertices)),
        "face_count": int(len(faces_i32)),
        "raw_face_count": face_count,
        "has_vertex_colors": vertex_colors is not None,
    }
    return SceneAsset(
        asset_format=AssetFormat.PLY,
        source=str(path),
        name=path.name,
        payload=payload,
        source_up=AxisUp.UNKNOWN.value,
        current_up=AxisUp.UNKNOWN.value,
        axis_converted=False,
        unit_hint=None,
        scale_applied=scale,
        local_bounds=payload.bounds,
        warnings=warnings,
        metadata=metadata,
    )


# ==================== 图片解码辅助（Pillow 可选 + QImage 回退） ====================


def _qimage_to_rgba_array(image) -> Tuple[np.ndarray, bool]:
    from PySide6.QtGui import QImage

    has_alpha_format = image.hasAlphaChannel()
    rgba_img = image.convertToFormat(QImage.Format_RGBA8888)
    width = rgba_img.width()
    height = rgba_img.height()
    bytes_per_line = rgba_img.bytesPerLine()
    ptr = rgba_img.constBits()
    arr = np.frombuffer(ptr, dtype=np.uint8, count=height * bytes_per_line)
    arr = arr.reshape((height, bytes_per_line))
    if bytes_per_line > width * 4:
        arr = arr[:, : width * 4]
    rgba = arr.reshape((height, width, 4)).copy()
    has_alpha = bool(has_alpha_format or (rgba[:, :, 3] < 255).any())
    return rgba, has_alpha


def _decode_image_bytes(raw_bytes: bytes, *, flip_v: bool = False) -> Tuple[np.ndarray, bool]:
    """解码图片字节为 (H, W, 4) uint8 RGBA 数组，优先 Pillow，缺失时回退 QImage"""
    try:
        pil_mod = importlib.import_module("PIL.Image")
        with pil_mod.open(io.BytesIO(raw_bytes)) as img:
            has_alpha_mode = img.mode in ("RGBA", "LA", "PA") or (
                img.mode == "P" and "transparency" in img.info
            )
            rgba = np.asarray(img.convert("RGBA"), dtype=np.uint8).copy()
            has_alpha = bool(has_alpha_mode or (rgba[:, :, 3] < 255).any())
    except ImportError:
        from PySide6.QtGui import QImage

        qimg = QImage()
        if not qimg.loadFromData(raw_bytes) or qimg.isNull():
            raise ValueError("QImage 无法解码内嵌图片数据")
        rgba, has_alpha = _qimage_to_rgba_array(qimg)
    except Exception as exc:
        raise ValueError(f"图片解码失败: {exc}") from exc

    if flip_v:
        rgba = rgba[::-1].copy()
    return rgba, has_alpha


# ==================== GLB 读取器（静态 glTF 2.0） ====================


def _read_gltf_accessor(
    gltf: dict,
    bin_blob: bytes,
    accessor_idx: int,
    path: Path,
    warnings: Optional[List[str]] = None,
) -> np.ndarray:
    accessors = gltf.get("accessors", [])
    if accessor_idx < 0 or accessor_idx >= len(accessors):
        raise SceneError(
            f"GLB accessor 索引越界: {accessor_idx}",
            code="INVALID_GLB_DATA",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )
    acc = accessors[accessor_idx]
    if "sparse" in acc and warnings is not None:
        warnings.append(f"GLB accessor {accessor_idx} 包含 sparse 覆盖（首版未实现稀疏替换，已仅读取基数组）")
    comp_type = acc.get("componentType")
    acc_type = acc.get("type")
    if comp_type not in _GLTF_COMPONENT_DTYPES or acc_type not in _GLTF_TYPE_COUNTS:
        raise SceneError(
            f"GLB 不支持的 accessor 类型: componentType={comp_type}, type={acc_type}",
            code="INVALID_GLB_DATA",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )

    dtype = np.dtype(_GLTF_COMPONENT_DTYPES[comp_type])
    num_comps = _GLTF_TYPE_COUNTS[acc_type]
    count = int(acc.get("count", 0))
    if count < 0:
        raise SceneError(
            f"GLB accessor count 非法: {count}",
            code="INVALID_GLB_DATA",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )

    bv_idx = acc.get("bufferView")
    if bv_idx is None:
        shape = (count,) if num_comps == 1 else (count, num_comps)
        return np.zeros(shape, dtype=dtype)

    buffer_views = gltf.get("bufferViews", [])
    if bv_idx < 0 or bv_idx >= len(buffer_views):
        raise SceneError(
            f"GLB bufferView 索引越界: {bv_idx}",
            code="INVALID_GLB_DATA",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )
    bv = buffer_views[bv_idx]
    bv_offset = int(bv.get("byteOffset", 0))
    bv_length = int(bv.get("byteLength", 0))
    acc_offset = int(acc.get("byteOffset", 0))
    base_offset = bv_offset + acc_offset
    elem_bytes = dtype.itemsize * num_comps
    byte_stride = int(bv.get("byteStride") or elem_bytes)
    if byte_stride < elem_bytes:
        raise SceneError(
            f"GLB byteStride ({byte_stride}) 小于元素字节大小 ({elem_bytes})",
            code="INVALID_GLB_DATA",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )

    needed = 0 if count == 0 else (count - 1) * byte_stride + elem_bytes
    if bv_offset < 0 or bv_length < 0 or bv_offset + bv_length > len(bin_blob):
        raise SceneError(
            f"GLB bufferView[{bv_idx}] 超出 BIN 数据范围（offset={bv_offset}, length={bv_length}, size={len(bin_blob)}）",
            code="TRUNCATED_FILE",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )
    if acc_offset < 0 or acc_offset + needed > bv_length:
        raise SceneError(
            f"GLB accessor[{accessor_idx}] 超出 bufferView[{bv_idx}] 范围（acc_offset={acc_offset}, need={needed}, bv_length={bv_length}）",
            code="TRUNCATED_FILE",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )
    if base_offset < 0 or base_offset + needed > len(bin_blob):
        raise SceneError(
            f"GLB BIN 数据截断或 accessor 越界（offset={base_offset}, need={needed}, size={len(bin_blob)}）",
            code="TRUNCATED_FILE",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )

    if count == 0:
        shape = (0,) if num_comps == 1 else (0, num_comps)
        return np.zeros(shape, dtype=dtype)

    if byte_stride == elem_bytes:
        raw = np.frombuffer(bin_blob, dtype=dtype, count=count * num_comps, offset=base_offset)
        arr = raw.reshape((count,) if num_comps == 1 else (count, num_comps)).copy()
    else:
        buf = np.frombuffer(bin_blob, dtype=np.uint8, count=needed, offset=base_offset)
        strided = np.lib.stride_tricks.as_strided(
            buf, shape=(count, elem_bytes), strides=(byte_stride, 1)
        )
        arr = np.ascontiguousarray(strided).view(dtype)
        arr = arr.reshape((count,) if num_comps == 1 else (count, num_comps)).copy()

    if acc.get("normalized", False):
        if comp_type == 5120:  # BYTE
            arr = np.maximum(arr.astype(np.float32) / 127.0, -1.0)
        elif comp_type == 5121:  # UNSIGNED_BYTE
            arr = arr.astype(np.float32) / 255.0
        elif comp_type == 5122:  # SHORT
            arr = np.maximum(arr.astype(np.float32) / 32767.0, -1.0)
        elif comp_type == 5123:  # UNSIGNED_SHORT
            arr = arr.astype(np.float32) / 65535.0
    return arr


def _read_glb(path: Path, options: ReadOptions) -> SceneAsset:
    raw = path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "GLB 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )
    if len(raw) < 20:
        raise SceneError(
            f"GLB 文件头截断（期望 >= 20 字节，实际 {len(raw)} 字节）",
            code="TRUNCATED_FILE",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )

    magic, version, total_len = struct.unpack_from("<4sII", raw, 0)
    if magic != _GLB_MAGIC:
        raise SceneError(
            f"GLB magic 校验失败: {magic!r}",
            code="INVALID_GLB_HEADER",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )
    if version != 2:
        raise SceneError(
            f"仅支持 glTF 2.0 二进制文件，当前版本: {version}",
            code="UNSUPPORTED_GLB_VERSION",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )
    if total_len > len(raw):
        raise SceneError(
            f"GLB 文件数据截断：头声明 {total_len} 字节，实际 {len(raw)} 字节",
            code="TRUNCATED_FILE",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )

    gltf_json: Optional[dict] = None
    bin_blob = b""
    pos = 12
    while pos + 8 <= total_len:
        chunk_len, chunk_type = struct.unpack_from("<II", raw, pos)
        pos += 8
        if pos + chunk_len > total_len:
            raise SceneError(
                f"GLB chunk 数据截断（offset={pos}, chunk_len={chunk_len}, total={total_len}）",
                code="TRUNCATED_FILE",
                source=str(path),
                asset_format=AssetFormat.GLB,
            )
        chunk_data = raw[pos : pos + chunk_len]
        pos += chunk_len
        if chunk_type == _GLB_CHUNK_JSON:
            try:
                gltf_json = json.loads(chunk_data.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise SceneError(
                    f"GLB JSON chunk 解析失败: {exc}",
                    code="INVALID_GLB_DATA",
                    source=str(path),
                    asset_format=AssetFormat.GLB,
                ) from exc
        elif chunk_type == _GLB_CHUNK_BIN:
            bin_blob = chunk_data

    if gltf_json is None:
        raise SceneError(
            "GLB 缺少 JSON chunk",
            code="INVALID_GLB_HEADER",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )

    warnings: List[str] = []
    if gltf_json.get("animations"):
        warnings.append(f"已忽略 {len(gltf_json['animations'])} 条动画（首版仅支持静态 GLB）")
    if gltf_json.get("skins"):
        warnings.append(f"已忽略 {len(gltf_json['skins'])} 个骨骼蒙皮")
    ext_used = gltf_json.get("extensionsUsed", [])
    if ext_used:
        warnings.append(f"检测到 glTF 扩展（首版未实现）: {', '.join(str(x) for x in ext_used)}")

    # 解码材质与内嵌纹理
    materials_defs = gltf_json.get("materials", [])
    textures_defs = gltf_json.get("textures", [])
    images_defs = gltf_json.get("images", [])
    buffer_views = gltf_json.get("bufferViews", [])
    image_cache: Dict[int, Optional[np.ndarray]] = {}
    parsed_materials: List[Dict[str, Any]] = []

    def decode_glb_image(img_idx: int) -> Optional[np.ndarray]:
        if img_idx in image_cache:
            return image_cache[img_idx]
        if img_idx < 0 or img_idx >= len(images_defs):
            warnings.append(f"GLB 纹理图片索引越界: {img_idx}")
            image_cache[img_idx] = None
            return None
        img_def = images_defs[img_idx]
        if "uri" in img_def and img_def.get("bufferView") is None:
            warnings.append(f"已跳过外链纹理资源: {img_def['uri']}")
            image_cache[img_idx] = None
            return None
        bv_idx = img_def.get("bufferView")
        if bv_idx is None or bv_idx < 0 or bv_idx >= len(buffer_views):
            warnings.append(f"GLB 图片 {img_idx} 缺少有效 bufferView")
            image_cache[img_idx] = None
            return None
        bv = buffer_views[int(bv_idx)]
        offset = int(bv.get("byteOffset", 0))
        length = int(bv.get("byteLength", 0))
        if offset < 0 or offset + length > len(bin_blob):
            warnings.append(f"GLB 图片 {img_idx} 数据越界，已跳过")
            image_cache[img_idx] = None
            return None
        try:
            rgba, _ = _decode_image_bytes(bin_blob[offset : offset + length], flip_v=False)
            image_cache[img_idx] = rgba
            return rgba
        except ValueError as exc:
            warnings.append(f"GLB 内嵌纹理 {img_idx} 解码失败（已降级为纯色材质）: {exc}")
            image_cache[img_idx] = None
            return None

    for idx, mat in enumerate(materials_defs):
        pbr = mat.get("pbrMetallicRoughness", {})
        factor = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
        if len(factor) < 3:
            factor = [1.0, 1.0, 1.0, 1.0]
        srgb = _linear_to_srgb_rgb((factor[0], factor[1], factor[2]))
        alpha = float(factor[3]) if len(factor) >= 4 else 1.0
        alpha = max(0.0, min(1.0, alpha))
        alpha_mode = str(mat.get("alphaMode", "OPAQUE")).upper()
        translucent = (alpha_mode == "BLEND") or (alpha < 0.99)
        mat_name = str(mat.get("name") or f"Material_{idx}")

        tex_img = None
        base_tex = pbr.get("baseColorTexture")
        if isinstance(base_tex, dict) and "index" in base_tex:
            tex_idx = int(base_tex["index"])
            if 0 <= tex_idx < len(textures_defs):
                src_idx = textures_defs[tex_idx].get("source")
                if src_idx is not None:
                    tex_img = decode_glb_image(int(src_idx))
            else:
                warnings.append(f"GLB 材质 {mat_name} 的纹理索引越界: {tex_idx}")

        parsed_materials.append(
            {
                "name": mat_name,
                "color": (srgb[0], srgb[1], srgb[2], alpha),
                "translucent": translucent,
                "render_order": 10 if translucent else 0,
                "texture": tex_img,
            }
        )

    default_mat = {
        "name": "Default",
        "color": (1.0, 1.0, 1.0, 1.0),
        "translucent": False,
        "render_order": 0,
        "texture": None,
    }

    # 轴向转换：仅在显式请求时执行一次
    convert_yup = False
    if options.convert_yup_to_zup is not None:
        convert_yup = bool(options.convert_yup_to_zup)
    elif options.target_up == AxisUp.Z_UP.value:
        convert_yup = True

    scale = options.normalized_scale()
    root_xform = np.eye(4, dtype=np.float64)
    if convert_yup:
        root_xform = YUP_TO_ZUP_MATRIX @ root_xform
    if scale != 1.0:
        scale_mat = np.diag([scale, scale, scale, 1.0])
        root_xform = scale_mat @ root_xform

    nodes = gltf_json.get("nodes", [])
    meshes = gltf_json.get("meshes", [])
    scenes = gltf_json.get("scenes", [])
    scene_idx = int(gltf_json.get("scene", 0))
    if scenes:
        if scene_idx < 0 or scene_idx >= len(scenes):
            raise SceneError(
                f"GLB scene 索引越界: {scene_idx}",
                code="INVALID_GLB_DATA",
                source=str(path),
                asset_format=AssetFormat.GLB,
            )
        root_nodes = scenes[scene_idx].get("nodes", [])
    else:
        referenced_children = set()
        for node in nodes:
            for c_idx in node.get("children", []):
                referenced_children.add(int(c_idx))
        root_nodes = [i for i in range(len(nodes)) if i not in referenced_children]
        if not root_nodes and nodes:
            root_nodes = list(range(len(nodes)))

    grouped_non_tex: Dict[int, Dict[str, Any]] = {}
    textured_submeshes: List[SubMeshData] = []
    skipped_primitives = 0

    def visit_node(node_idx: int, parent_mat: np.ndarray, stack: set):
        nonlocal skipped_primitives
        if node_idx < 0 or node_idx >= len(nodes):
            warnings.append(f"GLB 节点索引越界: {node_idx}")
            return
        if node_idx in stack:
            raise SceneError(
                f"GLB 节点层级存在循环引用（node={node_idx}）",
                code="INVALID_GLB_DATA",
                source=str(path),
                asset_format=AssetFormat.GLB,
            )
        stack.add(node_idx)
        try:
            node = nodes[node_idx]
            try:
                local_mat = _gltf_node_local_matrix(node)
            except ValueError as exc:
                raise SceneError(
                    str(exc),
                    code="INVALID_GLB_DATA",
                    source=str(path),
                    asset_format=AssetFormat.GLB,
                ) from exc
            world_mat = parent_mat @ local_mat

            if "mesh" in node:
                mesh_idx = int(node["mesh"])
                if mesh_idx < 0 or mesh_idx >= len(meshes):
                    raise SceneError(
                        f"GLB mesh 索引越界: {mesh_idx}",
                        code="INVALID_GLB_DATA",
                        source=str(path),
                        asset_format=AssetFormat.GLB,
                    )
                mesh_def = meshes[mesh_idx]
                for prim in mesh_def.get("primitives", []):
                    mode = int(prim.get("mode", 4))
                    if mode != 4:
                        skipped_primitives += 1
                        continue
                    attrs = prim.get("attributes", {})
                    if "POSITION" not in attrs:
                        skipped_primitives += 1
                        continue
                    pos_arr = _read_gltf_accessor(gltf_json, bin_blob, int(attrs["POSITION"]), path, warnings).astype(np.float64)
                    if pos_arr.ndim != 2 or pos_arr.shape[1] != 3 or len(pos_arr) == 0:
                        skipped_primitives += 1
                        continue
                    verts = transform_points(pos_arr, world_mat).astype(np.float32)
                    if not np.isfinite(verts).all():
                        raise SceneError(
                            "GLB 包含非有限顶点坐标（NaN/Inf）",
                            code="NON_FINITE_COORDS",
                            source=str(path),
                            asset_format=AssetFormat.GLB,
                        )

                    if "indices" in prim:
                        idx_arr = _read_gltf_accessor(gltf_json, bin_blob, int(prim["indices"]), path, warnings).astype(np.int64).reshape(-1)
                    else:
                        idx_arr = np.arange(len(verts), dtype=np.int64)
                    if len(idx_arr) % 3 != 0:
                        warnings.append(
                            f"GLB 节点 {node.get('name', node_idx)} 索引数量 ({len(idx_arr)}) 不是 3 的倍数，已忽略尾部 {len(idx_arr) % 3} 个索引"
                        )
                    tri_count = len(idx_arr) // 3
                    if tri_count == 0:
                        skipped_primitives += 1
                        continue
                    faces64 = idx_arr[: tri_count * 3].reshape((tri_count, 3))
                    if (faces64 < 0).any() or (faces64 >= len(verts)).any():
                        raise SceneError(
                            f"GLB 图元存在越界三角面索引（有效范围 0..{len(verts) - 1}）",
                            code="INVALID_FACE_INDEX",
                            source=str(path),
                            asset_format=AssetFormat.GLB,
                        )
                    faces = faces64.astype(np.int32)

                    has_mat_field = "material" in prim
                    mat_idx = int(prim.get("material", -1))
                    if 0 <= mat_idx < len(parsed_materials):
                        mat_info = parsed_materials[mat_idx]
                    else:
                        if has_mat_field:
                            warnings.append(f"GLB 图元材质索引越界: {mat_idx}，已回退默认白色材质")
                        mat_info = default_mat

                    if mat_info["texture"] is not None:
                        if "TEXCOORD_0" in attrs:
                            uv = _read_gltf_accessor(gltf_json, bin_blob, int(attrs["TEXCOORD_0"]), path, warnings).astype(np.float32)
                            if len(uv) != len(verts):
                                warnings.append(f"GLB 节点 {node.get('name', node_idx)} 的 UV 数量与顶点数不一致，已降级为纯色")
                            else:
                                textured_submeshes.append(
                                    SubMeshData(
                                        name=str(node.get("name") or mat_info["name"]),
                                        vertices=verts,
                                        faces=faces,
                                        color=(1.0, 1.0, 1.0, mat_info["color"][3]),
                                        normals=_compute_vertex_normals(verts, faces),
                                        translucent=mat_info["translucent"],
                                        render_order=mat_info["render_order"],
                                        texture=mat_info["texture"],
                                        texcoords=uv,
                                    )
                                )
                                continue
                        else:
                            warnings.append(f"GLB 材质 {mat_info['name']} 含纹理但缺少 TEXCOORD_0，已降级为纯色")

                    bucket = grouped_non_tex.get(mat_idx)
                    if bucket is None:
                        bucket = {
                            "mat": mat_info,
                            "verts_list": [],
                            "faces_list": [],
                            "vert_offset": 0,
                        }
                        grouped_non_tex[mat_idx] = bucket
                    bucket["verts_list"].append(verts)
                    bucket["faces_list"].append(faces + bucket["vert_offset"])
                    bucket["vert_offset"] += len(verts)

            for child_idx in node.get("children", []):
                visit_node(int(child_idx), world_mat, stack)
        finally:
            stack.remove(node_idx)

    for rn in root_nodes:
        visit_node(int(rn), root_xform, set())

    if skipped_primitives > 0:
        warnings.append(f"已跳过 {skipped_primitives} 个非三角形或无效 GLB 图元")

    submeshes: List[SubMeshData] = []
    for bucket in grouped_non_tex.values():
        mat_info = bucket["mat"]
        verts = np.vstack(bucket["verts_list"]).astype(np.float32)
        faces = np.vstack(bucket["faces_list"]).astype(np.int32)
        submeshes.append(
            SubMeshData(
                name=mat_info["name"],
                vertices=verts,
                faces=faces,
                color=mat_info["color"],
                normals=_compute_vertex_normals(verts, faces),
                translucent=mat_info["translucent"],
                render_order=mat_info["render_order"],
            )
        )
    submeshes.extend(textured_submeshes)
    submeshes.sort(key=lambda sm: (sm.render_order, sm.name))

    if not submeshes:
        raise SceneError(
            "GLB 文件不包含有效三角网格",
            code="EMPTY_MESH",
            source=str(path),
            asset_format=AssetFormat.GLB,
        )

    payload = MeshData(submeshes=submeshes)
    current_up = AxisUp.Z_UP.value if convert_yup else AxisUp.Y_UP.value
    metadata = {
        "submesh_count": len(submeshes),
        "vertex_count": payload.vertex_count,
        "face_count": payload.face_count,
        "textured_submeshes": len(textured_submeshes),
        "translucent_submeshes": sum(1 for sm in submeshes if sm.translucent),
        "skipped_primitives": skipped_primitives,
    }
    return SceneAsset(
        asset_format=AssetFormat.GLB,
        source=str(path),
        name=path.name,
        payload=payload,
        source_up=AxisUp.Y_UP.value,
        current_up=current_up,
        axis_converted=convert_yup,
        unit_hint=None,
        scale_applied=scale,
        local_bounds=payload.bounds,
        warnings=warnings,
        metadata=metadata,
    )


# ==================== 图片读取器（QImage，支持中文路径） ====================


def _read_image(path: Path, options: ReadOptions) -> SceneAsset:
    raw = path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "图片文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(path),
            asset_format=AssetFormat.IMAGE,
        )

    from PySide6.QtGui import QImage

    qimg = QImage()
    if not qimg.loadFromData(raw) or qimg.isNull():
        raise SceneError(
            "无法解码图片文件（数据损坏或格式不支持）",
            code="INVALID_IMAGE",
            source=str(path),
            asset_format=AssetFormat.IMAGE,
            hint="支持 PNG / JPG / JPEG / BMP 格式",
        )

    rgba, has_alpha = _qimage_to_rgba_array(qimg)
    if options.flip_image_v:
        rgba = rgba[::-1].copy()

    pixel_scale = options.normalized_image_scale() * options.normalized_scale()
    plane = (options.image_plane or "xz").lower()
    if plane not in ("xz", "xy", "yz"):
        plane = "xz"

    corners = build_image_plane_corners(rgba.shape[1], rgba.shape[0], pixel_scale, plane)
    payload = ImagePlaneData(
        rgba=rgba,
        width=rgba.shape[1],
        height=rgba.shape[0],
        has_alpha=has_alpha,
        pixel_scale=pixel_scale,
        plane=plane,
        corners=corners,
    )
    metadata = {
        "width": int(rgba.shape[1]),
        "height": int(rgba.shape[0]),
        "has_alpha": has_alpha,
        "plane": plane,
        "pixel_scale": pixel_scale,
        "aspect_ratio": float(rgba.shape[1]) / float(max(1, rgba.shape[0])),
    }
    return SceneAsset(
        asset_format=AssetFormat.IMAGE,
        source=str(path),
        name=path.name,
        payload=payload,
        source_up=AxisUp.UNKNOWN.value,
        current_up=AxisUp.UNKNOWN.value,
        axis_converted=False,
        unit_hint=None,
        scale_applied=options.normalized_scale(),
        local_bounds=payload.bounds,
        warnings=[],
        metadata=metadata,
    )


# ==================== 统一公开入口 ====================


def read_asset(path: Union[str, Path], options: Optional[ReadOptions] = None) -> SceneAsset:
    """
    同步读取三维场景资源，返回不依赖画布的 SceneAsset 纯数据对象。

    支持格式：PCD / STL / PLY / GLB / PNG / JPG / JPEG / BMP。
    """
    opts = options or ReadOptions()
    src_path = Path(path)
    if not src_path.exists():
        raise SceneError(
            f"文件不存在: {src_path}",
            code="FILE_NOT_FOUND",
            source=str(src_path),
            asset_format=opts.format_hint,
        )
    if not src_path.is_file():
        raise SceneError(
            f"路径不是文件: {src_path}",
            code="NOT_A_FILE",
            source=str(src_path),
            asset_format=opts.format_hint,
        )

    fmt = detect_asset_format(src_path, opts.format_hint)
    if fmt == AssetFormat.PCD:
        return _read_pcd(src_path, opts)
    if fmt == AssetFormat.STL:
        return _read_stl(src_path, opts)
    if fmt == AssetFormat.PLY:
        return _read_ply(src_path, opts)
    if fmt == AssetFormat.GLB:
        return _read_glb(src_path, opts)
    if fmt == AssetFormat.IMAGE:
        return _read_image(src_path, opts)

    raise SceneError(
        f"不支持的资源格式: {fmt}",
        code="UNSUPPORTED_FORMAT",
        source=str(src_path),
        asset_format=fmt,
    )
