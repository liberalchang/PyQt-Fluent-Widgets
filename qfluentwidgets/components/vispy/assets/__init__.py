# coding:utf-8
"""
多格式三维场景资产纯数据模型与可注册读取器包。

依赖方向：
    scene_assets.py (兼容入口)
      └─ assets/registry.py (格式识别、注册表、调度、错误翻译)
           ├─ assets/readers/{stl,image,ply,pcd,glb}.py
           └─ assets/{models,options,errors,geometry,image_decode}.py
"""

from .errors import SceneError
from .geometry import (
    YUP_TO_ZUP_MATRIX,
    ZUP_TO_YUP_MATRIX,
    transform_aabb,
    transform_points,
)
from .image_decode import decode_image_qimage
from .models import (
    AssetChunk,
    AssetFormat,
    AxisUp,
    ColorMode,
    ImagePlaneData,
    LayerTransform,
    MeshData,
    PointCloudData,
    SceneAsset,
    SubMeshData,
    build_image_plane_corners,
)
from .options import ReadOptions
from .registry import (
    AssetFormatRegistration,
    AssetRegistry,
    create_default_registry,
    default_registry,
    detect_asset_format,
    get_reader_registry,
    read_asset,
    register_reader,
    supports_chunked_read,
    unregister_reader,
)

__all__ = [
    # 异常与选项
    "SceneError",
    "ReadOptions",
    # 枚举与数据模型
    "AssetFormat",
    "AxisUp",
    "ColorMode",
    "LayerTransform",
    "PointCloudData",
    "SubMeshData",
    "MeshData",
    "ImagePlaneData",
    "SceneAsset",
    "AssetChunk",
    "build_image_plane_corners",
    # 几何工具
    "YUP_TO_ZUP_MATRIX",
    "ZUP_TO_YUP_MATRIX",
    "transform_points",
    "transform_aabb",
    # 图片解码
    "decode_image_qimage",
    # 注册表与统一入口
    "AssetFormatRegistration",
    "AssetRegistry",
    "create_default_registry",
    "default_registry",
    "get_reader_registry",
    "register_reader",
    "unregister_reader",
    "supports_chunked_read",
    "detect_asset_format",
    "read_asset",
]
