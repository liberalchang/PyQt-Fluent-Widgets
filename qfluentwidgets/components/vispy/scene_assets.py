# coding:utf-8
"""
多格式三维场景数据模型与独立读取器兼容入口（M12.2）。

实际实现已拆分至 `qfluentwidgets.components.vispy.assets` 包：
- `assets/errors.py`：SceneError
- `assets/options.py`：ReadOptions
- `assets/models.py`：枚举、纯数据模型、AssetChunk（M15 预留）
- `assets/geometry.py`：矩阵与包围盒工具
- `assets/image_decode.py`：GLB 纹理与图片共用解码
- `assets/readers/`：stl / image / ply / pcd / glb 五类独立读取器
- `assets/registry.py`：格式注册表、识别、调度与错误翻译

本模块仅作为向后兼容门面保留所有原有公开与私有导入/patch 点：
- `scene_assets.importlib.import_module`（与 stdlib `importlib` 同一对象）
- `scene_assets._read_pcd` / `_read_stl` / `_read_ply` / `_read_glb` / `_read_image`
- `scene_assets._read_gltf_accessor`、`scene_assets._parse_pcd_header` 等私有符号
- `scene_assets.detect_asset_format`、`scene_assets.read_asset`
"""

from dataclasses import dataclass, field  # noqa: F401
from enum import Enum  # noqa: F401
import importlib  # noqa: F401  # 保留 legacy patch 点: scene_assets.importlib.import_module
import io  # noqa: F401
import json  # noqa: F401
import math  # noqa: F401
import os  # noqa: F401
from pathlib import Path
import shutil  # noqa: F401
import struct  # noqa: F401
import tempfile  # noqa: F401
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union  # noqa: F401

import numpy as np  # noqa: F401

from .assets.errors import SceneError
from .assets.geometry import (
    YUP_TO_ZUP_MATRIX,
    ZUP_TO_YUP_MATRIX,
    _apply_scale_to_array,
    _combine_bounds,
    _compute_bounds,
    _compute_vertex_normals,
    _euler_xyz_deg_to_mat4,
    _gltf_node_local_matrix,
    _linear_to_srgb_rgb,
    _normalize_vec3,
    _quat_xyzw_to_mat4,
    transform_aabb,
    transform_points,
)
from .assets.image_decode import _decode_image_bytes, _qimage_to_rgba_array
from .assets.models import (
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
from .assets.options import ReadOptions
from .assets.readers.glb import (
    _GLB_CHUNK_BIN,
    _GLB_CHUNK_JSON,
    _GLB_MAGIC,
    _GLTF_COMPONENT_DTYPES,
    _GLTF_TYPE_COUNTS,
    _read_glb,
    _read_gltf_accessor,
)
from .assets.readers.image import _read_image
from .assets.readers.pcd import (
    _extract_pcd_rgb,
    _open3d_temp_path,
    _parse_pcd_header,
    _pcd_scalar_dtype,
    _read_pcd,
    _read_pcd_compressed,
)
from .assets.readers.ply import (
    _PLY_TYPE_MAP,
    _parse_ply_header,
    _ply_normalize_color,
    _read_ply,
)
from .assets.readers.stl import _is_binary_stl, _read_stl
from .assets.registry import (
    _FORMAT_BY_SUFFIX,
    AssetFormatRegistration,
    AssetRegistry,
    create_default_registry,
    default_registry,
    detect_asset_format as _default_detect_asset_format,
    get_reader_registry,
    read_asset as _default_read_asset,
    register_reader,
    supports_chunked_read,
    unregister_reader,
)

# 记录默认读取器引用，便于识别对 scene_assets._read_* 的旧版 monkeypatch
_DEFAULT_READER_MAP = {
    AssetFormat.PCD: ("_read_pcd", _read_pcd),
    AssetFormat.STL: ("_read_stl", _read_stl),
    AssetFormat.PLY: ("_read_ply", _read_ply),
    AssetFormat.GLB: ("_read_glb", _read_glb),
    AssetFormat.IMAGE: ("_read_image", _read_image),
}

detect_asset_format = _default_detect_asset_format


def read_asset(path: Union[str, Path], options: Optional[ReadOptions] = None) -> SceneAsset:
    """
    同步读取三维场景资源，返回不依赖画布的 SceneAsset 纯数据对象。

    支持格式：PCD / STL / PLY / GLB / PNG / JPG / JPEG / BMP。
    """
    opts = options or ReadOptions()
    src_path = Path(path)

    # 检测是否通过旧路径 scene_assets 对 detect_asset_format 或 _read_* 进行了 monkeypatch
    detect_patched = detect_asset_format is not _default_detect_asset_format
    patched_readers = {
        fmt: globals()[attr_name]
        for fmt, (attr_name, default_fn) in _DEFAULT_READER_MAP.items()
        if globals().get(attr_name) is not default_fn
    }
    if not detect_patched and not patched_readers:
        return _default_read_asset(src_path, opts)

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
    override = patched_readers.get(fmt)
    if override is not None:
        return override(src_path, opts)
    return default_registry.read(src_path, opts)


__all__ = [
    "AssetFormat",
    "AxisUp",
    "ColorMode",
    "ReadOptions",
    "SceneError",
    "LayerTransform",
    "PointCloudData",
    "SubMeshData",
    "MeshData",
    "ImagePlaneData",
    "SceneAsset",
    "AssetChunk",
    "YUP_TO_ZUP_MATRIX",
    "ZUP_TO_YUP_MATRIX",
    "build_image_plane_corners",
    "transform_points",
    "transform_aabb",
    "detect_asset_format",
    "read_asset",
    "AssetFormatRegistration",
    "AssetRegistry",
    "create_default_registry",
    "default_registry",
    "get_reader_registry",
    "register_reader",
    "unregister_reader",
    "supports_chunked_read",
]
