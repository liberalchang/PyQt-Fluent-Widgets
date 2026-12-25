# coding:utf-8
"""
独立分块二进制 PCD 读取器与确定性样本生成器。

特性：
- 仅依赖标准库、NumPy 与 scene_assets 的公开数据类型/头解析（不依赖 Qt 或 Vispy）
- 仅对未压缩 `binary` PCD 执行真正流式按块磁盘读取，绝不一次性读入整文件
- 严格全局采样：步长在读取前基于文件头总点数确定，跨块保持 `raw_idx % step == 0`
- 独占创建分块数组并调用 `.freeze()` 设为只读（EXCLUSIVE_READONLY）
- 支持 `stop_event` 协作取消，退出 `with` 块关闭文件句柄后触发 `on_file_closed`
- `binary_compressed` 与 `ascii` 显式报错（绝不把全量读取伪装成流式）
"""

from dataclasses import dataclass, field
import math
from pathlib import Path
import threading
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple, Union

import numpy as np

from ..scene_assets import (
    AssetFormat,
    ReadOptions,
    SceneError,
    _apply_scale_to_array,
    _extract_pcd_rgb,
    _parse_pcd_header,
    _pcd_scalar_dtype,
)
from .models import ChunkMetadata, OwnershipMode, PointCloudChunk


@dataclass
class PcdHeaderInfo:
    """PCD 文件头元数据与流式支持检查结果。"""

    path: str
    fields: List[str]
    sizes: List[int]
    types: List[str]
    counts: List[int]
    width: int
    height: int
    points: int
    data_type: str
    header_len: int
    file_size: int
    record_size: int = 0
    supports_streaming: bool = False
    unsupported_reason: str = ""
    warnings: List[str] = field(default_factory=list)


def _build_record_dtype(
    path: Path,
    header: Dict[str, Any],
    warnings: List[str],
) -> Tuple[List[Tuple[str, np.dtype, int]], np.dtype]:
    expanded: List[Tuple[str, np.dtype, int]] = []
    used_names = set()
    for f_name, f_size, f_type, f_count in zip(
        header["fields"], header["sizes"], header["types"], header["counts"]
    ):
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
    record_dtype = np.dtype([(name, dt) for name, dt, _ in expanded])
    return expanded, record_dtype


def inspect_pcd_header(path: Union[str, Path]) -> PcdHeaderInfo:
    """检查 PCD 头信息并判断是否支持真正的分块二进制流式读取。"""
    p = Path(path)
    if not p.exists():
        raise SceneError(
            f"PCD 文件不存在: {p}",
            code="FILE_NOT_FOUND",
            source=str(p),
            asset_format=AssetFormat.PCD,
        )
    file_size = p.stat().st_size
    if file_size == 0:
        raise SceneError(
            "PCD 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(p),
            asset_format=AssetFormat.PCD,
        )

    header = _parse_pcd_header(p)
    warnings: List[str] = []
    data_type = header["data_type"]
    fields = header["fields"]

    if not all(axis in fields for axis in ("x", "y", "z")):
        raise SceneError(
            f"PCD 缺少必要的 x/y/z 字段，当前字段: {fields}",
            code="MISSING_XYZ",
            source=str(p),
            asset_format=AssetFormat.PCD,
        )

    if data_type == "binary":
        _, record_dtype = _build_record_dtype(p, header, warnings)
        record_size = int(record_dtype.itemsize)
        supports = True
        reason = ""
    elif data_type == "binary_compressed":
        record_size = 0
        supports = False
        reason = "binary_compressed PCD 暂不支持流式分块读取，需回退至完整读取（依赖可选 Open3D）"
    else:
        record_size = 0
        supports = False
        reason = f"{data_type} 编码 PCD 暂不支持字节偏移流式分块读取，需回退至完整读取"

    return PcdHeaderInfo(
        path=str(p),
        fields=list(fields),
        sizes=list(header["sizes"]),
        types=list(header["types"]),
        counts=list(header["counts"]),
        width=int(header["width"]),
        height=int(header["height"]),
        points=int(header["points"]),
        data_type=data_type,
        header_len=int(header["header_len"]),
        file_size=int(file_size),
        record_size=record_size,
        supports_streaming=supports,
        unsupported_reason=reason,
        warnings=warnings,
    )


def compute_effective_step(
    total_points: int,
    options: Optional[ReadOptions] = None,
) -> Tuple[int, List[str]]:
    """
    在读取前根据总点数与 ReadOptions 计算全局统一采样步长。

    保证所有分块共用同一步长与全局索引相位，禁止每块重置。
    """
    opts = options or ReadOptions()
    step = opts.normalized_step()
    warnings: List[str] = []
    if opts.max_points is not None and opts.max_points > 0 and total_points > 0:
        budget_step = int(math.ceil(total_points / float(opts.max_points)))
        if budget_step > step:
            step = budget_step
            warnings.append(f"根据点数预算 {opts.max_points} 自动采样，全局步长={step}")
    return step, warnings


def _compute_chunk_bounds(xyz: np.ndarray) -> Optional[np.ndarray]:
    if len(xyz) == 0:
        return None
    arr = np.asarray(xyz, dtype=np.float64)
    return np.vstack([arr.min(axis=0), arr.max(axis=0)])


def iter_pcd_chunks(
    path: Union[str, Path],
    options: Optional[ReadOptions] = None,
    *,
    chunk_points: int = 100_000,
    first_frame_points: int = 0,
    job_id: str = "",
    generation: int = 0,
    layer_id: str = "",
    stop_event: Optional[threading.Event] = None,
    include_raw_indices: bool = False,
    on_header: Optional[Callable[[PcdHeaderInfo, int, List[str]], None]] = None,
    on_file_closed: Optional[Callable[[], None]] = None,
) -> Iterator[PointCloudChunk]:
    """
    流式逐块读取未压缩二进制 PCD 文件。

    Args:
        path: PCD 文件路径（支持中文路径）
        options: 沿用 ReadOptions（sample_step / max_points / scale）
        chunk_points: 每块原始点数上限（必须 >= 1）
        first_frame_points: 首块目标采样点数（>0 时加速首帧呈现，不重复读取）
        job_id / generation / layer_id: 写入每块元数据的任务/代次/图层标识
        stop_event: 协作取消事件；每块读取前检查，取消后立即关闭句柄退出
        include_raw_indices: 是否附加原始全局点索引数组（用于精确拾取/回溯）
        on_header: 读取头信息后的可选回调 `(header_info, effective_step, warnings)`
        on_file_closed: 文件句柄确认关闭后的回调（在 `finally` 中保证触发）

    Yields:
        只读冻结（EXCLUSIVE_READONLY）的 PointCloudChunk。
    """
    if chunk_points < 1:
        raise ValueError(f"chunk_points 必须 >= 1，当前为 {chunk_points}")
    if first_frame_points < 0:
        raise ValueError(f"first_frame_points 必须 >= 0，当前为 {first_frame_points}")

    p = Path(path)
    opts = options or ReadOptions()
    scale = opts.normalized_scale()

    file_closed_notified = False

    def _notify_closed() -> None:
        nonlocal file_closed_notified
        if not file_closed_notified:
            file_closed_notified = True
            if on_file_closed is not None:
                on_file_closed()

    try:
        info = inspect_pcd_header(p)
        if not info.supports_streaming:
            code = "STREAMING_NOT_SUPPORTED" if info.data_type == "binary_compressed" else "UNSUPPORTED_STREAM_ENCODING"
            raise SceneError(
                info.unsupported_reason,
                code=code,
                source=str(p),
                asset_format=AssetFormat.PCD,
                hint="请转为未压缩 binary PCD，或使用 read_asset() 执行完整读取",
            )
        if info.points == 0:
            raise SceneError(
                "PCD 文件不包含任何点（POINTS=0）",
                code="EMPTY_POINTCLOUD",
                source=str(p),
                asset_format=AssetFormat.PCD,
            )

        header = _parse_pcd_header(p)
        warnings: List[str] = list(info.warnings)
        expanded, record_dtype = _build_record_dtype(p, header, warnings)
        itemsize = int(record_dtype.itemsize)
        expected_points = info.points
        required_bytes = expected_points * itemsize
        available_bytes = info.file_size - info.header_len
        if available_bytes < required_bytes:
            raise SceneError(
                f"Binary PCD 数据截断：期望至少 {required_bytes} 字节，实际 {available_bytes} 字节",
                code="TRUNCATED_FILE",
                source=str(p),
                asset_format=AssetFormat.PCD,
            )

        step, step_warnings = compute_effective_step(expected_points, opts)
        warnings.extend(step_warnings)
        if on_header is not None:
            on_header(info, step, warnings)

        raw_pos = 0
        chunk_index = 0
        yielded_any = False
        total_non_finite = 0
        has_rgb_fields = (
            ("rgb" in header["fields"])
            or ("rgba" in header["fields"])
            or all(k in header["fields"] for k in ("r", "g", "b"))
        )
        has_intensity_field = "intensity" in header["fields"]

        with p.open("rb") as f:
            f.seek(info.header_len)
            while raw_pos < expected_points:
                if stop_event is not None and stop_event.is_set():
                    break

                if chunk_index == 0 and first_frame_points > 0:
                    target_raw = max(1, min(chunk_points, first_frame_points * step))
                else:
                    target_raw = chunk_points
                batch_raw = min(target_raw, expected_points - raw_pos)
                byte_count = batch_raw * itemsize
                raw_bytes = f.read(byte_count)
                if len(raw_bytes) < byte_count:
                    raise SceneError(
                        f"Binary PCD 读取中断/截断：偏移点 {raw_pos} 处期望 {byte_count} 字节，实际 {len(raw_bytes)} 字节",
                        code="TRUNCATED_FILE",
                        source=str(p),
                        asset_format=AssetFormat.PCD,
                    )

                raw_end = raw_pos + batch_raw
                # 全局相位对齐采样：绝不每块从 0 重置步长
                if step == 1:
                    records = np.frombuffer(raw_bytes, dtype=record_dtype, count=batch_raw)
                    local_idx = None
                else:
                    first_offset = (step - (raw_pos % step)) % step
                    if first_offset >= batch_raw:
                        raw_pos = raw_end
                        continue
                    local_idx = np.arange(first_offset, batch_raw, step, dtype=np.int64)
                    records = np.frombuffer(raw_bytes, dtype=record_dtype, count=batch_raw)[local_idx]

                field_arrays = {name: records[name].copy() for name, _, _ in expanded}
                # 尽早释放 raw_bytes 引用以控制瞬时峰值
                del records
                del raw_bytes

                x = field_arrays["x"].astype(np.float32)
                y = field_arrays["y"].astype(np.float32)
                z = field_arrays["z"].astype(np.float32)
                xyz = np.column_stack((x, y, z)).astype(np.float32)
                rgb = _extract_pcd_rgb(field_arrays, warnings) if has_rgb_fields else None
                intensity = field_arrays["intensity"].astype(np.float32) if has_intensity_field else None
                raw_indices = None
                if include_raw_indices:
                    if local_idx is None:
                        raw_indices = np.arange(raw_pos, raw_end, dtype=np.int64)
                    else:
                        raw_indices = raw_pos + local_idx

                pre_count = len(xyz)
                finite_mask = np.isfinite(xyz).all(axis=1)
                bad_count = int(pre_count - int(finite_mask.sum()))
                if bad_count > 0:
                    total_non_finite += bad_count
                    xyz = xyz[finite_mask]
                    if rgb is not None:
                        rgb = rgb[finite_mask]
                    if intensity is not None:
                        intensity = intensity[finite_mask]
                    if raw_indices is not None:
                        raw_indices = raw_indices[finite_mask]

                if len(xyz) == 0:
                    raw_pos = raw_end
                    continue

                if rgb is not None:
                    if not np.isfinite(rgb).all():
                        rgb = np.nan_to_num(rgb, nan=0.0, posinf=1.0, neginf=0.0)
                    rgb = np.clip(rgb, 0.0, 1.0).astype(np.float32)

                if intensity is not None and not np.isfinite(intensity).all():
                    intensity = np.nan_to_num(intensity, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)

                if scale != 1.0:
                    xyz = _apply_scale_to_array(xyz, scale)

                xyz = np.ascontiguousarray(xyz, dtype=np.float32)
                if rgb is not None:
                    rgb = np.ascontiguousarray(rgb, dtype=np.float32)
                if intensity is not None:
                    intensity = np.ascontiguousarray(intensity, dtype=np.float32)
                if raw_indices is not None:
                    raw_indices = np.ascontiguousarray(raw_indices, dtype=np.int64)

                attrs: List[str] = ["xyz"]
                if rgb is not None:
                    attrs.append("rgb")
                if intensity is not None:
                    attrs.append("intensity")

                meta = ChunkMetadata(
                    job_id=job_id,
                    generation=generation,
                    layer_id=layer_id,
                    chunk_index=chunk_index,
                    raw_start=raw_pos,
                    raw_end=raw_end,
                    raw_count=batch_raw,
                    sampled_count=int(len(xyz)),
                    sample_step=step,
                    bounds=_compute_chunk_bounds(xyz),
                    attributes=tuple(attrs),
                    nbytes=0,
                    ownership=OwnershipMode.EXCLUSIVE_READONLY,
                    lod_level=0,
                    is_first_frame=(chunk_index == 0),
                    filtered_non_finite=bad_count,
                )
                chunk = PointCloudChunk(
                    meta=meta,
                    xyz=xyz,
                    rgb=rgb,
                    intensity=intensity,
                    raw_indices=raw_indices,
                ).freeze(OwnershipMode.EXCLUSIVE_READONLY)

                yielded_any = True
                chunk_index += 1
                raw_pos = raw_end
                yield chunk

        # 文件已在 with 退出时关闭
        _notify_closed()

        if not yielded_any and (stop_event is None or not stop_event.is_set()):
            if total_non_finite > 0:
                raise SceneError(
                    "PCD 全部采样点坐标均为非有限值（NaN/Inf）",
                    code="NON_FINITE_COORDS",
                    source=str(p),
                    asset_format=AssetFormat.PCD,
                )
    finally:
        _notify_closed()


def read_pcd_chunk_range(
    path: Union[str, Path],
    raw_start: int,
    raw_end: int,
    *,
    sample_step: int = 1,
    scale: float = 1.0,
    job_id: str = "",
    generation: int = 0,
    layer_id: str = "",
    chunk_index: int = 0,
    include_raw_indices: bool = False,
    header_info: Optional[PcdHeaderInfo] = None,
) -> Optional[PointCloudChunk]:
    """
    按原始点索引范围 [raw_start, raw_end) 从未压缩二进制 PCD 随机定位重载单块。

    用于 CPU 预算淘汰后摄像机重新移回该块时的按需恢复；严格沿用全局采样相位。
    """
    rs = max(0, int(raw_start))
    re_ = max(rs, int(raw_end))
    batch_raw = re_ - rs
    if batch_raw <= 0:
        return None
    step = max(1, int(sample_step))
    scale_val = float(scale)

    p = Path(path)
    info = header_info if header_info is not None else inspect_pcd_header(p)
    if not info.supports_streaming:
        raise SceneError(
            info.unsupported_reason,
            code="STREAMING_NOT_SUPPORTED",
            source=str(p),
            asset_format=AssetFormat.PCD,
        )
    if rs >= info.points:
        return None
    re_ = min(re_, info.points)
    batch_raw = re_ - rs

    header = _parse_pcd_header(p)
    warnings: List[str] = []
    expanded, record_dtype = _build_record_dtype(p, header, warnings)
    itemsize = int(record_dtype.itemsize)
    has_rgb_fields = (
        ("rgb" in header["fields"])
        or ("rgba" in header["fields"])
        or all(k in header["fields"] for k in ("r", "g", "b"))
    )
    has_intensity_field = "intensity" in header["fields"]

    # 全局相位对齐采样
    if step > 1:
        first_offset = (step - (rs % step)) % step
        if first_offset >= batch_raw:
            return None
        local_idx = np.arange(first_offset, batch_raw, step, dtype=np.int64)
    else:
        local_idx = None

    byte_offset = info.header_len + rs * itemsize
    byte_count = batch_raw * itemsize
    with p.open("rb") as f:
        f.seek(byte_offset)
        raw_bytes = f.read(byte_count)
    if len(raw_bytes) < byte_count:
        raise SceneError(
            f"Binary PCD 重载截断：偏移点 {rs} 处期望 {byte_count} 字节，实际 {len(raw_bytes)} 字节",
            code="TRUNCATED_FILE",
            source=str(p),
            asset_format=AssetFormat.PCD,
        )

    if local_idx is None:
        records = np.frombuffer(raw_bytes, dtype=record_dtype, count=batch_raw)
    else:
        records = np.frombuffer(raw_bytes, dtype=record_dtype, count=batch_raw)[local_idx]
    field_arrays = {name: records[name].copy() for name, _, _ in expanded}
    del records
    del raw_bytes

    xyz = np.column_stack(
        (
            field_arrays["x"].astype(np.float32),
            field_arrays["y"].astype(np.float32),
            field_arrays["z"].astype(np.float32),
        )
    ).astype(np.float32)
    rgb = _extract_pcd_rgb(field_arrays, warnings) if has_rgb_fields else None
    intensity = field_arrays["intensity"].astype(np.float32) if has_intensity_field else None
    raw_indices = None
    if include_raw_indices:
        raw_indices = np.arange(rs, re_, dtype=np.int64) if local_idx is None else (rs + local_idx)

    pre_count = len(xyz)
    finite_mask = np.isfinite(xyz).all(axis=1)
    bad_count = int(pre_count - int(finite_mask.sum()))
    if bad_count > 0:
        xyz = xyz[finite_mask]
        if rgb is not None:
            rgb = rgb[finite_mask]
        if intensity is not None:
            intensity = intensity[finite_mask]
        if raw_indices is not None:
            raw_indices = raw_indices[finite_mask]
    if len(xyz) == 0:
        return None

    if rgb is not None:
        if not np.isfinite(rgb).all():
            rgb = np.nan_to_num(rgb, nan=0.0, posinf=1.0, neginf=0.0)
        rgb = np.clip(rgb, 0.0, 1.0).astype(np.float32)
    if intensity is not None and not np.isfinite(intensity).all():
        intensity = np.nan_to_num(intensity, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    if scale_val != 1.0:
        xyz = _apply_scale_to_array(xyz, scale_val)

    xyz = np.ascontiguousarray(xyz, dtype=np.float32)
    if rgb is not None:
        rgb = np.ascontiguousarray(rgb, dtype=np.float32)
    if intensity is not None:
        intensity = np.ascontiguousarray(intensity, dtype=np.float32)
    if raw_indices is not None:
        raw_indices = np.ascontiguousarray(raw_indices, dtype=np.int64)

    attrs: List[str] = ["xyz"]
    if rgb is not None:
        attrs.append("rgb")
    if intensity is not None:
        attrs.append("intensity")

    meta = ChunkMetadata(
        job_id=job_id,
        generation=generation,
        layer_id=layer_id,
        chunk_index=chunk_index,
        raw_start=rs,
        raw_end=re_,
        raw_count=batch_raw,
        sampled_count=int(len(xyz)),
        sample_step=step,
        bounds=_compute_chunk_bounds(xyz),
        attributes=tuple(attrs),
        nbytes=0,
        ownership=OwnershipMode.EXCLUSIVE_READONLY,
        lod_level=0,
        is_first_frame=False,
        filtered_non_finite=bad_count,
    )
    return PointCloudChunk(
        meta=meta,
        xyz=xyz,
        rgb=rgb,
        intensity=intensity,
        raw_indices=raw_indices,
    ).freeze(OwnershipMode.EXCLUSIVE_READONLY)


def generate_synthetic_binary_pcd(
    path: Union[str, Path],
    num_points: int,
    *,
    seed: int = 42,
    include_rgb: bool = True,
    include_intensity: bool = True,
    include_non_finite: int = 0,
    batch_size: int = 250_000,
    spread: float = 50.0,
) -> Path:
    """
    固定种子流式生成未压缩二进制 PCD 测试样本（不会在内存中一次分配整份点云）。

    Args:
        path: 输出路径
        num_points: 总点数
        seed: 随机种子
        include_rgb: 是否写入打包 float32 RGB 字段
        include_intensity: 是否写入 float32 intensity 字段
        include_non_finite: 注入 NaN/Inf 的异常点数量（用于验证过滤）
        batch_size: 每批写入点数
        spread: 坐标分布范围（[-spread, spread]）
    """
    n = int(num_points)
    if n < 0:
        raise ValueError("num_points 必须 >= 0")
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fields = ["x", "y", "z"]
    sizes = ["4", "4", "4"]
    types = ["F", "F", "F"]
    counts = ["1", "1", "1"]
    dtype_spec: List[Tuple[str, str]] = [("x", "<f4"), ("y", "<f4"), ("z", "<f4")]
    if include_rgb:
        fields.append("rgb")
        sizes.append("4")
        types.append("F")
        counts.append("1")
        dtype_spec.append(("rgb", "<f4"))
    if include_intensity:
        fields.append("intensity")
        sizes.append("4")
        types.append("F")
        counts.append("1")
        dtype_spec.append(("intensity", "<f4"))

    rec_dtype = np.dtype(dtype_spec)
    header = (
        "# .PCD v0.7 - Point Cloud Data file format\n"
        "VERSION 0.7\n"
        f"FIELDS {' '.join(fields)}\n"
        f"SIZE {' '.join(sizes)}\n"
        f"TYPE {' '.join(types)}\n"
        f"COUNT {' '.join(counts)}\n"
        f"WIDTH {n}\n"
        "HEIGHT 1\n"
        "VIEWPOINT 0 0 0 1 0 0 0\n"
        f"POINTS {n}\n"
        "DATA binary\n"
    ).encode("ascii")

    rng = np.random.default_rng(seed)
    bad_left = max(0, min(int(include_non_finite), n))
    bsize = max(1, int(batch_size))

    with out_path.open("wb") as f:
        f.write(header)
        written = 0
        while written < n:
            cur = min(bsize, n - written)
            buf = np.empty(cur, dtype=rec_dtype)
            angles = rng.uniform(0.0, 2.0 * math.pi, size=cur).astype(np.float32)
            radii = rng.uniform(0.1, spread, size=cur).astype(np.float32)
            buf["x"] = radii * np.cos(angles)
            buf["y"] = radii * np.sin(angles)
            buf["z"] = (np.sin(radii * 0.25) * (spread * 0.15) + rng.normal(0.0, 0.3, size=cur)).astype(np.float32)

            if include_rgb:
                r = np.clip((buf["x"] / max(1e-3, spread) * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint32)
                g = np.clip((buf["y"] / max(1e-3, spread) * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint32)
                b = np.clip((buf["z"] / max(1e-3, spread * 0.3) * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint32)
                packed = (r << 16) | (g << 8) | b
                buf["rgb"] = packed.view(np.float32)

            if include_intensity:
                buf["intensity"] = np.clip(radii / max(1e-3, spread), 0.0, 1.0).astype(np.float32)

            if bad_left > 0:
                inject = min(bad_left, max(1, cur // 4))
                buf["x"][:inject] = np.nan if (written % 2 == 0) else np.inf
                bad_left -= inject

            f.write(buf.tobytes())
            written += cur

    return out_path
