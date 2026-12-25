# coding:utf-8
"""PCD 读取器（ASCII / Binary；binary_compressed 走可选 Open3D）"""

import importlib
import math
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..errors import SceneError
from ..geometry import _apply_scale_to_array
from ..models import AssetFormat, AxisUp, PointCloudData, SceneAsset
from ..options import ReadOptions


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


def _read_pcd_compressed(
    path: Path,
    header: Dict[str, Any],
    options: ReadOptions,
) -> Tuple[np.ndarray, Optional[np.ndarray], Optional[np.ndarray], List[str]]:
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
