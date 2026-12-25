# coding:utf-8
"""三维场景纯数据模型定义（无画布/Vispy 依赖）"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from .geometry import (
    _combine_bounds,
    _compute_bounds,
    _euler_xyz_deg_to_mat4,
    _normalize_vec3,
)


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

    asset_format: Union[AssetFormat, str]
    source: str
    name: str
    payload: Union[PointCloudData, MeshData, ImagePlaneData, Any]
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
            self.local_bounds = getattr(self.payload, "bounds", None)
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


@dataclass
class AssetChunk:
    """预留给 M15 流式分块读取的轻量数据块描述（M12 不实现分块调度）"""

    task_id: str
    generation: int
    layer_id: str
    chunk_index: int
    raw_index_range: Tuple[int, int]
    payload: Any
    bounds: Optional[np.ndarray] = None
    attributes: Dict[str, Any] = field(default_factory=dict)
    nbytes: int = 0
    ownership: str = "exclusive"
