# coding:utf-8
"""
M15.4 E LAS / LAZ 点云读取器

- 未压缩 .las（1.0–1.4，点格式 0/1/2/3/6/7/8/9/10）内置纯 Python + NumPy 读取，无额外硬依赖。
- 压缩 .laz 或点格式 ID >= 128（以及内置不支持的特殊格式）走可选依赖 laspy（需 lazrs/laszip 解压 LAZ）。
  缺少可选依赖时抛出 SceneError(code="MISSING_DEPENDENCY") 并附明确安装提示。
- 按原始点序号执行全局 sample_step 与 max_points 采样。
"""

import importlib
from pathlib import Path
import struct
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from ..scene_assets import (
    AxisUp,
    PointCloudData,
    ReadOptions,
    SceneAsset,
    SceneError,
    YUP_TO_ZUP_MATRIX,
    transform_points,
)
from .formats import ExtAssetFormat

# 点格式 -> (最小记录长度, RGB 字节偏移或 None)
_LAS_POINT_FORMATS: Dict[int, Tuple[int, Optional[int]]] = {
    0: (20, None),
    1: (28, None),
    2: (26, 20),
    3: (34, 28),
    6: (30, None),
    7: (36, 30),
    8: (38, 30),
    9: (59, None),
    10: (67, 30),
}


def _build_global_sample_indices(raw_count: int, step: int, max_points: Optional[int]) -> np.ndarray:
    idx = np.arange(0, raw_count, step, dtype=np.int64)
    if max_points is not None and len(idx) > max_points:
        idx = idx[:max_points]
    return idx


def _normalize_las_rgb(rgb_arr: np.ndarray) -> np.ndarray:
    arr = rgb_arr.astype(np.float32)
    if arr.size == 0:
        return np.empty((0, 3), dtype=np.float32)
    mx = float(np.nanmax(arr))
    if mx > 255.0:
        arr = arr / 65535.0
    elif mx > 1.0:
        arr = arr / 255.0
    return np.clip(arr, 0.0, 1.0).astype(np.float32)


def _read_with_laspy(src_path: Path, options: ReadOptions, *, is_laz: bool) -> SceneAsset:
    try:
        laspy = importlib.import_module("laspy")
    except ImportError as exc:
        pkg = 'laspy[lazrs]' if is_laz else 'laspy'
        raise SceneError(
            f"读取 {'LAZ 压缩点云' if is_laz else '该 LAS 格式'} 需要可选依赖 laspy",
            code="MISSING_DEPENDENCY",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
            hint=f'请运行 pip install "{pkg}" 后重试',
        ) from exc

    try:
        las = laspy.read(str(src_path))
    except Exception as exc:
        msg = str(exc)
        if is_laz and any(k in msg.lower() for k in ("laz", "decompress", "backend", "lazrs", "laszip")):
            raise SceneError(
                f"LAZ 解压后端不可用或读取失败: {msg}",
                code="MISSING_DEPENDENCY",
                source=str(src_path),
                asset_format=ExtAssetFormat.LAS.value,
                hint='请运行 pip install "laspy[lazrs]" 安装 LAZ 解压后端',
            ) from exc
        raise SceneError(
            f"laspy 读取失败: {msg}",
            code="READ_ERROR",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        ) from exc

    step = options.normalized_step()
    max_points = int(options.max_points) if options.max_points is not None else None
    if max_points is not None and max_points < 1:
        raise ValueError(f"max_points 必须 >= 1，当前为 {options.max_points}")
    scale = options.normalized_scale()

    raw_count = int(len(las.x))
    if raw_count == 0:
        raise SceneError(
            "LAS/LAZ 文件不包含点数据（0 点）",
            code="EMPTY_POINTCLOUD",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )

    indices = _build_global_sample_indices(raw_count, step, max_points)
    x = np.asarray(las.x[indices], dtype=np.float64) * scale
    y = np.asarray(las.y[indices], dtype=np.float64) * scale
    z = np.asarray(las.z[indices], dtype=np.float64) * scale
    xyz = np.column_stack((x, y, z)).astype(np.float32)

    warnings: List[str] = []
    finite = np.isfinite(xyz).all(axis=1)
    if not finite.any():
        raise SceneError(
            "LAS/LAZ 点坐标全部为非有限值（NaN/Inf）",
            code="NON_FINITE_DATA",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )
    if not finite.all():
        dropped = int((~finite).sum())
        warnings.append(f"已过滤 {dropped} 个非有限坐标点")
        xyz = xyz[finite]
        indices_valid = indices[finite]
    else:
        indices_valid = indices

    convert_yup = bool(options.convert_yup_to_zup)
    if convert_yup:
        xyz = transform_points(xyz, YUP_TO_ZUP_MATRIX).astype(np.float32)

    dims = set(las.point_format.dimension_names)
    rgb = None
    if {"red", "green", "blue"}.issubset(dims):
        r = np.asarray(las.red[indices_valid], dtype=np.float32)
        g = np.asarray(las.green[indices_valid], dtype=np.float32)
        b = np.asarray(las.blue[indices_valid], dtype=np.float32)
        rgb = _normalize_las_rgb(np.column_stack((r, g, b)))

    intensity = None
    if "intensity" in dims:
        intensity = np.asarray(las.intensity[indices_valid], dtype=np.float32)

    header = las.header
    payload = PointCloudData(
        xyz=xyz,
        rgb=rgb,
        intensity=intensity,
        raw_point_count=raw_count,
        sample_step=step,
    )
    metadata: Dict[str, Any] = {
        "las_version": f"{header.version.major}.{header.version.minor}",
        "point_format_id": int(header.point_format.id),
        "raw_point_count": raw_count,
        "point_count": payload.point_count,
        "sample_step": step,
        "max_points": max_points,
        "is_sampled": payload.point_count < raw_count,
        "has_rgb": rgb is not None,
        "has_intensity": intensity is not None,
        "header_scale": [float(v) for v in header.scales],
        "header_offset": [float(v) for v in header.offsets],
        "backend": "laspy",
        "compressed": bool(is_laz),
    }
    return SceneAsset(
        asset_format=ExtAssetFormat.LAS,  # type: ignore[arg-type]
        source=str(src_path),
        name=src_path.name,
        payload=payload,
        source_up=AxisUp.Y_UP.value if convert_yup else AxisUp.UNKNOWN.value,
        current_up=AxisUp.Z_UP.value if convert_yup else AxisUp.UNKNOWN.value,
        axis_converted=convert_yup,
        unit_hint=None,
        scale_applied=scale,
        local_bounds=payload.bounds,
        warnings=warnings,
        metadata=metadata,
    )


def _read_las_builtin(src_path: Path, options: ReadOptions) -> SceneAsset:
    raw = src_path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "LAS 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )
    if len(raw) < 227:
        raise SceneError(
            f"LAS 文件头被截断（仅 {len(raw)} 字节，至少需要 227 字节）",
            code="TRUNCATED_FILE",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )
    if raw[:4] != b"LASF":
        raise SceneError(
            f"无效的 LAS 文件头标识: {raw[:4]!r}（期望 b'LASF'）",
            code="INVALID_HEADER",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )

    ver_major = raw[24]
    ver_minor = raw[25]
    header_size = struct.unpack_from("<H", raw, 94)[0]
    offset_to_points = struct.unpack_from("<I", raw, 96)[0]
    raw_fmt = raw[104]
    compressed = (raw_fmt & 0x80) != 0
    fmt_id = raw_fmt & 0x3F
    record_len = struct.unpack_from("<H", raw, 105)[0]
    legacy_point_count = struct.unpack_from("<I", raw, 107)[0]

    x_scale, y_scale, z_scale = struct.unpack_from("<ddd", raw, 131)
    x_offset, y_offset, z_offset = struct.unpack_from("<ddd", raw, 155)
    max_x, min_x, max_y, min_y, max_z, min_z = struct.unpack_from("<dddddd", raw, 179)

    point_count = legacy_point_count
    if ver_major == 1 and ver_minor >= 4 and len(raw) >= 255 and header_size >= 255:
        ext_count = struct.unpack_from("<Q", raw, 247)[0]
        if ext_count > 0:
            point_count = ext_count

    if compressed:
        return _read_with_laspy(src_path, options, is_laz=True)

    if fmt_id not in _LAS_POINT_FORMATS:
        return _read_with_laspy(src_path, options, is_laz=False)

    min_rec_len, rgb_offset = _LAS_POINT_FORMATS[fmt_id]
    if record_len < min_rec_len:
        raise SceneError(
            f"LAS 点记录长度无效: {record_len}（格式 {fmt_id} 至少需要 {min_rec_len} 字节）",
            code="INVALID_HEADER",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )
    if point_count == 0:
        raise SceneError(
            "LAS 文件不包含点数据（0 点）",
            code="EMPTY_POINTCLOUD",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )

    required_bytes = offset_to_points + point_count * record_len
    if offset_to_points > len(raw) or required_bytes > len(raw):
        raise SceneError(
            f"LAS 点数据被截断（期望至少 {required_bytes} 字节，实际 {len(raw)} 字节）",
            code="TRUNCATED_FILE",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )

    step = options.normalized_step()
    max_points = int(options.max_points) if options.max_points is not None else None
    if max_points is not None and max_points < 1:
        raise ValueError(f"max_points 必须 >= 1，当前为 {options.max_points}")
    scale = options.normalized_scale()

    indices = _build_global_sample_indices(int(point_count), step, max_points)
    buf = np.frombuffer(raw, dtype=np.uint8, count=int(point_count) * record_len, offset=offset_to_points)
    records = buf.reshape((int(point_count), record_len))
    sampled = np.ascontiguousarray(records[indices])

    # X, Y, Z are int32 at offset 0, 4, 8
    raw_xyz = sampled[:, :12].view("<i4").reshape((-1, 3)).astype(np.float64)
    xyz_d = np.empty_like(raw_xyz)
    xyz_d[:, 0] = (raw_xyz[:, 0] * x_scale + x_offset) * scale
    xyz_d[:, 1] = (raw_xyz[:, 1] * y_scale + y_offset) * scale
    xyz_d[:, 2] = (raw_xyz[:, 2] * z_scale + z_offset) * scale

    warnings: List[str] = []
    finite = np.isfinite(xyz_d).all(axis=1)
    if not finite.any():
        raise SceneError(
            "LAS 点坐标全部为非有限值（NaN/Inf）",
            code="NON_FINITE_DATA",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )
    if not finite.all():
        warnings.append(f"已过滤 {int((~finite).sum())} 个非有限坐标点")
        xyz_d = xyz_d[finite]
        sampled = sampled[finite]

    xyz = xyz_d.astype(np.float32)
    convert_yup = bool(options.convert_yup_to_zup)
    if convert_yup:
        xyz = transform_points(xyz, YUP_TO_ZUP_MATRIX).astype(np.float32)

    # Intensity is uint16 at offset 12
    intensity = np.ascontiguousarray(sampled[:, 12:14]).view("<u2").reshape(-1).astype(np.float32)

    rgb: Optional[np.ndarray] = None
    if rgb_offset is not None and rgb_offset + 6 <= record_len:
        raw_rgb = np.ascontiguousarray(sampled[:, rgb_offset : rgb_offset + 6]).view("<u2").reshape((-1, 3))
        rgb = _normalize_las_rgb(raw_rgb)

    payload = PointCloudData(
        xyz=xyz,
        rgb=rgb,
        intensity=intensity,
        raw_point_count=int(point_count),
        sample_step=step,
    )
    metadata: Dict[str, Any] = {
        "las_version": f"{ver_major}.{ver_minor}",
        "point_format_id": int(fmt_id),
        "raw_point_count": int(point_count),
        "point_count": payload.point_count,
        "sample_step": step,
        "max_points": max_points,
        "is_sampled": payload.point_count < int(point_count),
        "has_rgb": rgb is not None,
        "has_intensity": True,
        "header_scale": [float(x_scale), float(y_scale), float(z_scale)],
        "header_offset": [float(x_offset), float(y_offset), float(z_offset)],
        "header_bounds": [[float(min_x), float(min_y), float(min_z)], [float(max_x), float(max_y), float(max_z)]],
        "backend": "builtin",
        "compressed": False,
        "intensity_normalized": False,
    }
    return SceneAsset(
        asset_format=ExtAssetFormat.LAS,  # type: ignore[arg-type]
        source=str(src_path),
        name=src_path.name,
        payload=payload,
        source_up=AxisUp.Y_UP.value if convert_yup else AxisUp.UNKNOWN.value,
        current_up=AxisUp.Z_UP.value if convert_yup else AxisUp.UNKNOWN.value,
        axis_converted=convert_yup,
        unit_hint=None,
        scale_applied=scale,
        local_bounds=payload.bounds,
        warnings=warnings,
        metadata=metadata,
    )


def read_las(path: Union[str, Path], options: Optional[ReadOptions] = None) -> SceneAsset:
    """读取 LAS / LAZ 点云文件，返回标准 SceneAsset（PointCloudData）"""
    opts = options or ReadOptions()
    src_path = Path(path)
    if not src_path.exists():
        raise SceneError(
            f"文件不存在: {src_path}",
            code="FILE_NOT_FOUND",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )
    if not src_path.is_file():
        raise SceneError(
            f"路径不是文件: {src_path}",
            code="NOT_A_FILE",
            source=str(src_path),
            asset_format=ExtAssetFormat.LAS.value,
        )

    if src_path.suffix.lower() == ".laz":
        return _read_with_laspy(src_path, opts, is_laz=True)
    return _read_las_builtin(src_path, opts)
