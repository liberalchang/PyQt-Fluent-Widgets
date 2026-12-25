# coding:utf-8
"""
M15.4 E ASCII XYZ 点云读取器（纯 Python + NumPy，无额外硬依赖）

支持：
- 空格 / 制表符 / 逗号 / 分号分隔
- 可选注释行（#、//）与单行非数值表头（如 x y z r g b intensity）
- 列布局自动推断：
  - 3 列：x y z
  - 4 列：x y z intensity
  - 6 列：x y z r g b（自动识别 0..1 / 0..255）
  - 7+ 列：x y z r g b intensity（有表头时按表头列名精确映射）
- 按原始点序号执行全局 sample_step 与 max_points 采样
- 过滤非有限坐标行并附警告；空文件/全无效/列不足显式报错
"""

import math
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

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

_SPLIT_RE = re.compile(r"[\s,;]+")


def _try_float(token: str) -> Optional[float]:
    try:
        return float(token)
    except ValueError:
        return None


def _detect_delimiter(line: str) -> str:
    if "," in line:
        return ","
    if ";" in line:
        return ";"
    if "\t" in line:
        return "\t"
    return "whitespace"


def _map_header_columns(fields: Sequence[str]) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    aliases = {
        "x": "x",
        "y": "y",
        "z": "z",
        "r": "r",
        "red": "r",
        "g": "g",
        "green": "g",
        "b": "b",
        "blue": "b",
        "i": "intensity",
        "intensity": "intensity",
        "int": "intensity",
        "scalar": "intensity",
    }
    for idx, raw in enumerate(fields):
        key = aliases.get(raw.strip().lower())
        if key and key not in mapping:
            mapping[key] = idx
    return mapping


def read_xyz(path: Union[str, Path], options: Optional[ReadOptions] = None) -> SceneAsset:
    """读取 ASCII XYZ 点云文件，返回标准 SceneAsset（PointCloudData）"""
    opts = options or ReadOptions()
    src_path = Path(path)
    if not src_path.exists():
        raise SceneError(
            f"文件不存在: {src_path}",
            code="FILE_NOT_FOUND",
            source=str(src_path),
            asset_format=ExtAssetFormat.XYZ.value,
        )
    if not src_path.is_file():
        raise SceneError(
            f"路径不是文件: {src_path}",
            code="NOT_A_FILE",
            source=str(src_path),
            asset_format=ExtAssetFormat.XYZ.value,
        )

    raw = src_path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "XYZ 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(src_path),
            asset_format=ExtAssetFormat.XYZ.value,
        )

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise SceneError(
            f"XYZ 文件编码无效（期望 UTF-8）: {exc}",
            code="ENCODING_ERROR",
            source=str(src_path),
            asset_format=ExtAssetFormat.XYZ.value,
        ) from exc

    step = opts.normalized_step()
    max_points = int(opts.max_points) if opts.max_points is not None else None
    if max_points is not None and max_points < 1:
        raise ValueError(f"max_points 必须 >= 1，当前为 {opts.max_points}")
    scale = opts.normalized_scale()

    warnings: List[str] = []
    header_fields: List[str] = []
    col_map: Dict[str, int] = {}
    delimiter = ""

    raw_point_index = 0
    sampled_rows: List[List[float]] = []
    skipped_invalid_rows = 0
    col_count = 0

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        tokens = [t for t in _SPLIT_RE.split(line) if t]
        if not tokens:
            continue

        if not delimiter:
            delimiter = _detect_delimiter(line)

        # 首行非数值视为表头
        if raw_point_index == 0 and not header_fields and not sampled_rows:
            first_vals = [_try_float(t) for t in tokens[:3]]
            if any(v is None for v in first_vals):
                header_fields = tokens
                col_map = _map_header_columns(header_fields)
                if not all(k in col_map for k in ("x", "y", "z")):
                    raise SceneError(
                        f"XYZ 表头缺少必需的 x/y/z 列: {header_fields}",
                        code="MISSING_FIELDS",
                        source=str(src_path),
                        asset_format=ExtAssetFormat.XYZ.value,
                    )
                continue

        if len(tokens) < 3:
            skipped_invalid_rows += 1
            raw_point_index += 1
            continue

        # 按原始点序号执行全局采样（若未达 max_points）
        take = (raw_point_index % step == 0) and (max_points is None or len(sampled_rows) < max_points)
        raw_point_index += 1
        if not take:
            continue

        vals: List[float] = []
        valid = True
        for t in tokens:
            fv = _try_float(t)
            if fv is None:
                valid = False
                break
            vals.append(fv)

        if not valid:
            skipped_invalid_rows += 1
            continue

        if col_count == 0:
            col_count = len(vals)
        elif len(vals) < 3:
            skipped_invalid_rows += 1
            continue

        sampled_rows.append(vals)

    raw_point_count = raw_point_index
    if raw_point_count == 0:
        raise SceneError(
            "XYZ 文件不包含任何点数据",
            code="EMPTY_POINTCLOUD",
            source=str(src_path),
            asset_format=ExtAssetFormat.XYZ.value,
        )
    if not sampled_rows:
        raise SceneError(
            "XYZ 文件未解析出有效点坐标（数据损坏或全部格式无效）",
            code="INVALID_POINTCLOUD",
            source=str(src_path),
            asset_format=ExtAssetFormat.XYZ.value,
        )

    # 统一截齐到最小列数，避免不规整尾列导致矩阵构造失败
    min_cols = min(len(r) for r in sampled_rows)
    if min_cols != max(len(r) for r in sampled_rows):
        warnings.append(f"XYZ 存在列数不一致的行，已按前 {min_cols} 列对齐")
    arr = np.asarray([r[:min_cols] for r in sampled_rows], dtype=np.float64)

    if col_map:
        ix, iy, iz = col_map["x"], col_map["y"], col_map["z"]
        if max(ix, iy, iz) >= min_cols:
            raise SceneError(
                "XYZ 数据列数少于表头指定的 x/y/z 列索引",
                code="TRUNCATED_DATA",
                source=str(src_path),
                asset_format=ExtAssetFormat.XYZ.value,
            )
    else:
        ix, iy, iz = 0, 1, 2

    xyz_raw = arr[:, [ix, iy, iz]]
    finite_mask = np.isfinite(xyz_raw).all(axis=1)
    non_finite_count = int((~finite_mask).sum())
    if not finite_mask.any():
        raise SceneError(
            "XYZ 文件全部点坐标均为 NaN/Inf",
            code="NON_FINITE_DATA",
            source=str(src_path),
            asset_format=ExtAssetFormat.XYZ.value,
        )
    if non_finite_count > 0:
        warnings.append(f"已过滤 {non_finite_count} 个非有限坐标点（NaN/Inf）")
    if skipped_invalid_rows > 0:
        warnings.append(f"已跳过 {skipped_invalid_rows} 行格式无效数据")

    arr = arr[finite_mask]
    xyz = (arr[:, [ix, iy, iz]] * scale).astype(np.float32)

    convert_yup = bool(opts.convert_yup_to_zup)
    if convert_yup:
        xyz = transform_points(xyz, YUP_TO_ZUP_MATRIX).astype(np.float32)

    rgb: Optional[np.ndarray] = None
    rgb_scale = ""
    intensity: Optional[np.ndarray] = None

    if col_map:
        if all(k in col_map and col_map[k] < min_cols for k in ("r", "g", "b")):
            rgb_raw = arr[:, [col_map["r"], col_map["g"], col_map["b"]]]
            if np.nanmax(rgb_raw) > 1.0:
                rgb = np.clip(rgb_raw / 255.0, 0.0, 1.0).astype(np.float32)
                rgb_scale = "0..255"
            else:
                rgb = np.clip(rgb_raw, 0.0, 1.0).astype(np.float32)
                rgb_scale = "0..1"
        if "intensity" in col_map and col_map["intensity"] < min_cols:
            intensity = arr[:, col_map["intensity"]].astype(np.float32)
    else:
        if min_cols == 4:
            intensity = arr[:, 3].astype(np.float32)
        elif min_cols == 6:
            rgb_raw = arr[:, 3:6]
            if np.nanmax(rgb_raw) > 1.0:
                rgb = np.clip(rgb_raw / 255.0, 0.0, 1.0).astype(np.float32)
                rgb_scale = "0..255"
            else:
                rgb = np.clip(rgb_raw, 0.0, 1.0).astype(np.float32)
                rgb_scale = "0..1"
        elif min_cols >= 7:
            rgb_raw = arr[:, 3:6]
            if np.nanmax(rgb_raw) > 1.0:
                rgb = np.clip(rgb_raw / 255.0, 0.0, 1.0).astype(np.float32)
                rgb_scale = "0..255"
            else:
                rgb = np.clip(rgb_raw, 0.0, 1.0).astype(np.float32)
                rgb_scale = "0..1"
            intensity = arr[:, 6].astype(np.float32)

    payload = PointCloudData(
        xyz=xyz,
        rgb=rgb,
        intensity=intensity,
        raw_point_count=raw_point_count,
        sample_step=step,
    )
    metadata: Dict[str, Any] = {
        "raw_point_count": raw_point_count,
        "point_count": payload.point_count,
        "sample_step": step,
        "max_points": max_points,
        "is_sampled": payload.point_count < raw_point_count,
        "column_count": min_cols,
        "has_rgb": rgb is not None,
        "has_intensity": intensity is not None,
        "rgb_scale": rgb_scale,
        "delimiter": delimiter or "whitespace",
        "header_fields": header_fields,
        "skipped_invalid_rows": skipped_invalid_rows,
        "non_finite_filtered": non_finite_count,
    }
    return SceneAsset(
        asset_format=ExtAssetFormat.XYZ,  # type: ignore[arg-type]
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
