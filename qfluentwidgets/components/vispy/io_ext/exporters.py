# coding:utf-8
"""
M15.4 E 图层数据导出模块

导出契约：
- 明确区分原始数据与采样数据（is_sampled / raw_count / exported_count / warning）。
- 缺失属性（如无 RGB、无 intensity、无法线、无 UV、无顶点色）写入 ExportReport.missing_attributes 并给出提示。
- 支持格式：
  - 点云：.xyz（ASCII）、.pcd（ASCII / Binary）、.csv
  - 网格：.obj（Wavefront OBJ）、.stl（Binary STL）
  - 图片平面：.png（优先 Pillow 回退 PySide6 QImage）
- 可直接导出 SceneAsset，也可通过 export_layer(scene_view, layer_id, ...) 无侵入导出场景图层。
"""

from dataclasses import dataclass, field
from pathlib import Path
import struct
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

from ..scene_assets import (
    ImagePlaneData,
    LayerTransform,
    MeshData,
    PointCloudData,
    SceneAsset,
    SceneError,
    transform_points,
)


@dataclass
class ExportReport:
    """导出结果与数据完整性报告"""

    output_path: str
    format: str
    data_kind: str
    layer_id: str = ""
    source_is_sampled: bool = False
    raw_count: int = 0
    exported_count: int = 0
    exported_fields: List[str] = field(default_factory=list)
    missing_attributes: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    byte_size: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "output_path": self.output_path,
            "format": self.format,
            "data_kind": self.data_kind,
            "layer_id": self.layer_id,
            "source_is_sampled": self.source_is_sampled,
            "raw_count": self.raw_count,
            "exported_count": self.exported_count,
            "exported_fields": list(self.exported_fields),
            "missing_attributes": list(self.missing_attributes),
            "warnings": list(self.warnings),
            "byte_size": self.byte_size,
        }


def _export_pointcloud_xyz(
    payload: PointCloudData,
    xyz: np.ndarray,
    dest: Path,
    *,
    include_header: bool = False,
) -> Tuple[List[str], List[str]]:
    fields = ["x", "y", "z"]
    missing: List[str] = []
    cols = [xyz]

    if payload.rgb is not None:
        rgb = np.clip(payload.rgb, 0.0, 1.0)
        cols.append(rgb)
        fields.extend(["r", "g", "b"])
    else:
        missing.append("rgb")

    if payload.intensity is not None:
        cols.append(payload.intensity.reshape((-1, 1)))
        fields.append("intensity")
    else:
        missing.append("intensity")

    mat = np.hstack(cols)
    lines: List[str] = []
    if include_header:
        lines.append(" ".join(fields))
    for row in mat:
        lines.append(" ".join(f"{float(v):.6f}" for v in row))
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return fields, missing


def _export_pointcloud_csv(
    payload: PointCloudData,
    xyz: np.ndarray,
    dest: Path,
) -> Tuple[List[str], List[str]]:
    fields = ["x", "y", "z"]
    missing: List[str] = []
    cols = [xyz]
    if payload.rgb is not None:
        cols.append(np.clip(payload.rgb, 0.0, 1.0))
        fields.extend(["r", "g", "b"])
    else:
        missing.append("rgb")
    if payload.intensity is not None:
        cols.append(payload.intensity.reshape((-1, 1)))
        fields.append("intensity")
    else:
        missing.append("intensity")

    mat = np.hstack(cols)
    lines = [",".join(fields)]
    for row in mat:
        lines.append(",".join(f"{float(v):.6f}" for v in row))
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return fields, missing


def _export_pointcloud_pcd(
    payload: PointCloudData,
    xyz: np.ndarray,
    dest: Path,
    *,
    binary: bool = True,
) -> Tuple[List[str], List[str]]:
    fields = ["x", "y", "z"]
    sizes = ["4", "4", "4"]
    types = ["F", "F", "F"]
    missing: List[str] = []
    count = len(xyz)

    packed_rgb: Optional[np.ndarray] = None
    if payload.rgb is not None:
        rgb_u8 = np.clip(np.round(payload.rgb * 255.0), 0, 255).astype(np.uint32)
        packed_u32 = (rgb_u8[:, 0] << 16) | (rgb_u8[:, 1] << 8) | rgb_u8[:, 2]
        packed_rgb = packed_u32.view(np.float32)
        fields.append("rgb")
        sizes.append("4")
        types.append("F")
    else:
        missing.append("rgb")

    if payload.intensity is not None:
        fields.append("intensity")
        sizes.append("4")
        types.append("F")
    else:
        missing.append("intensity")

    counts = ["1"] * len(fields)
    header = (
        "VERSION 0.7\n"
        f"FIELDS {' '.join(fields)}\n"
        f"SIZE {' '.join(sizes)}\n"
        f"TYPE {' '.join(types)}\n"
        f"COUNT {' '.join(counts)}\n"
        f"WIDTH {count}\n"
        "HEIGHT 1\n"
        f"POINTS {count}\n"
        f"DATA {'binary' if binary else 'ascii'}\n"
    )
    if binary:
        arr = np.empty((count, len(fields)), dtype="<f4")
        arr[:, 0:3] = xyz.astype("<f4")
        col_i = 3
        if packed_rgb is not None:
            arr[:, col_i] = packed_rgb
            col_i += 1
        if payload.intensity is not None:
            arr[:, col_i] = payload.intensity.astype("<f4")
        dest.write_bytes(header.encode("ascii") + arr.tobytes())
    else:
        lines = [header.rstrip("\n")]
        for i in range(count):
            row = [f"{float(xyz[i, 0]):.6f}", f"{float(xyz[i, 1]):.6f}", f"{float(xyz[i, 2]):.6f}"]
            if packed_rgb is not None:
                row.append(f"{float(packed_rgb[i]):.8e}")
            if payload.intensity is not None:
                row.append(f"{float(payload.intensity[i]):.6f}")
            lines.append(" ".join(row))
        dest.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return fields, missing


def _export_mesh_obj(
    payload: MeshData,
    dest: Path,
    *,
    matrix: Optional[np.ndarray] = None,
) -> Tuple[List[str], List[str]]:
    fields = ["vertices", "faces"]
    missing: List[str] = []
    has_normals = all(sm.normals is not None for sm in payload.submeshes)
    has_uv = any(sm.texcoords is not None for sm in payload.submeshes)
    has_vcol = any(sm.vertex_colors is not None for sm in payload.submeshes)
    if has_normals:
        fields.append("normals")
    else:
        missing.append("normals")
    if has_uv:
        fields.append("texcoords")
    else:
        missing.append("texcoords")
    if has_vcol:
        fields.append("vertex_colors")
    else:
        missing.append("vertex_colors")

    lines = ["# Exported by qfluentwidgets.components.vispy.io_ext"]
    v_offset = 1
    vt_offset = 1
    vn_offset = 1

    for idx, sm in enumerate(payload.submeshes):
        lines.append(f"o {sm.name or f'submesh_{idx}'}")
        verts = sm.vertices
        norms = sm.normals
        if matrix is not None:
            verts = transform_points(verts, matrix).astype(np.float32)
            if norms is not None:
                norms = (norms.astype(np.float64) @ matrix[:3, :3].T).astype(np.float32)
        for vi in range(len(verts)):
            vx, vy, vz = verts[vi]
            if sm.vertex_colors is not None and vi < len(sm.vertex_colors):
                cr, cg, cb = sm.vertex_colors[vi][:3]
                lines.append(f"v {vx:.6f} {vy:.6f} {vz:.6f} {cr:.6f} {cg:.6f} {cb:.6f}")
            else:
                lines.append(f"v {vx:.6f} {vy:.6f} {vz:.6f}")
        if sm.texcoords is not None:
            for u, v in sm.texcoords:
                lines.append(f"vt {float(u):.6f} {float(v):.6f}")
        if norms is not None:
            for nx, ny, nz in norms:
                lines.append(f"vn {float(nx):.6f} {float(ny):.6f} {float(nz):.6f}")

        for f0, f1, f2 in sm.faces:
            parts = []
            for lv in (int(f0), int(f1), int(f2)):
                vi = lv + v_offset
                if sm.texcoords is not None and norms is not None:
                    parts.append(f"{vi}/{lv + vt_offset}/{lv + vn_offset}")
                elif sm.texcoords is not None:
                    parts.append(f"{vi}/{lv + vt_offset}")
                elif norms is not None:
                    parts.append(f"{vi}//{lv + vn_offset}")
                else:
                    parts.append(str(vi))
            lines.append(f"f {' '.join(parts)}")

        v_offset += len(verts)
        if sm.texcoords is not None:
            vt_offset += len(sm.texcoords)
        if norms is not None:
            vn_offset += len(norms)

    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return fields, missing


def _export_mesh_stl(
    payload: MeshData,
    dest: Path,
    *,
    matrix: Optional[np.ndarray] = None,
) -> Tuple[List[str], List[str]]:
    missing: List[str] = []
    if payload.has_vertex_colors:
        missing.append("vertex_colors（STL 不支持顶点色）")
    if payload.has_textures:
        missing.append("textures（STL 不支持贴图/UV）")
    if len(payload.submeshes) > 1:
        missing.append("submeshes（STL 会合并为单一网格）")

    verts = payload.vertices
    faces = payload.faces
    if matrix is not None:
        verts = transform_points(verts, matrix).astype(np.float32)

    tri_count = len(faces)
    header = bytearray(80)
    tag = b"Binary STL exported by qfluentwidgets io_ext"
    header[: len(tag)] = tag

    p0 = verts[faces[:, 0]].astype(np.float64)
    p1 = verts[faces[:, 1]].astype(np.float64)
    p2 = verts[faces[:, 2]].astype(np.float64)
    fn = np.cross(p1 - p0, p2 - p0)
    lengths = np.linalg.norm(fn, axis=1, keepdims=True)
    safe = lengths[:, 0] > 1e-12
    fn[safe] /= lengths[safe]
    fn[~safe] = 0.0

    dtype = np.dtype(
        [
            ("normal", "<f4", (3,)),
            ("v0", "<f4", (3,)),
            ("v1", "<f4", (3,)),
            ("v2", "<f4", (3,)),
            ("attr", "<u2"),
        ]
    )
    recs = np.zeros(tri_count, dtype=dtype)
    recs["normal"] = fn.astype(np.float32)
    recs["v0"] = p0.astype(np.float32)
    recs["v1"] = p1.astype(np.float32)
    recs["v2"] = p2.astype(np.float32)

    dest.write_bytes(bytes(header) + struct.pack("<I", tri_count) + recs.tobytes())
    return ["vertices", "faces", "face_normals"], missing


def _export_image_png(
    payload: ImagePlaneData,
    dest: Path,
    *,
    flip_v: bool = True,
) -> Tuple[List[str], List[str]]:
    rgba = payload.rgba[::-1].copy() if flip_v else payload.rgba
    try:
        from PIL import Image

        img = Image.fromarray(rgba, mode="RGBA")
        img.save(str(dest), format="PNG")
    except ImportError:
        from PySide6.QtGui import QImage

        h, w, _ = rgba.shape
        qimg = QImage(rgba.data, w, h, w * 4, QImage.Format_RGBA8888).copy()
        if not qimg.save(str(dest), "PNG"):
            raise SceneError(
                f"无法保存 PNG 图片: {dest}",
                code="EXPORT_ERROR",
                source=str(dest),
                asset_format="png",
            )
    fields = ["rgb", "alpha"] if payload.has_alpha else ["rgb"]
    missing = [] if payload.has_alpha else ["alpha（源图无透明通道）"]
    return fields, missing


def export_asset(
    asset: SceneAsset,
    output_path: Union[str, Path],
    *,
    export_format: Optional[str] = None,
    layer_id: str = "",
    transform: Optional[LayerTransform] = None,
    include_header: bool = False,
    binary: bool = True,
) -> ExportReport:
    """将 SceneAsset 导出为指定文件格式，返回包含采样标记与缺失属性说明的 ExportReport"""
    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fmt = (export_format or dest.suffix.lstrip(".")).strip().lower()
    if not fmt:
        raise SceneError("无法推断导出格式，请指定扩展名或 export_format", code="UNSUPPORTED_FORMAT", source=str(dest))

    payload = asset.payload
    matrix = transform.to_matrix() if transform is not None else None
    warnings: List[str] = []

    if isinstance(payload, PointCloudData):
        xyz = transform_points(payload.xyz, matrix).astype(np.float32) if matrix is not None else payload.xyz
        is_sampled = payload.point_count < payload.raw_point_count or payload.sample_step > 1
        if is_sampled:
            warnings.append(
                f"导出内容为采样后数据（原始 {payload.raw_point_count} 点 -> 导出 {payload.point_count} 点，sample_step={payload.sample_step}），并非全量原始点云"
            )
        if fmt == "xyz":
            fields, missing = _export_pointcloud_xyz(payload, xyz, dest, include_header=include_header)
        elif fmt == "csv":
            fields, missing = _export_pointcloud_csv(payload, xyz, dest)
        elif fmt == "pcd":
            fields, missing = _export_pointcloud_pcd(payload, xyz, dest, binary=binary)
        else:
            raise SceneError(
                f"点云不支持导出为 {fmt!r}（支持 xyz / pcd / csv）",
                code="UNSUPPORTED_FORMAT",
                source=str(dest),
                asset_format=fmt,
            )
        if missing:
            warnings.append(f"源数据缺少属性: {', '.join(missing)}")
        return ExportReport(
            output_path=str(dest),
            format=fmt,
            data_kind="pointcloud",
            layer_id=layer_id,
            source_is_sampled=is_sampled,
            raw_count=payload.raw_point_count,
            exported_count=payload.point_count,
            exported_fields=fields,
            missing_attributes=missing,
            warnings=warnings,
            byte_size=dest.stat().st_size,
        )

    if isinstance(payload, MeshData):
        if fmt == "obj":
            fields, missing = _export_mesh_obj(payload, dest, matrix=matrix)
        elif fmt == "stl":
            fields, missing = _export_mesh_stl(payload, dest, matrix=matrix)
        else:
            raise SceneError(
                f"网格不支持导出为 {fmt!r}（支持 obj / stl）",
                code="UNSUPPORTED_FORMAT",
                source=str(dest),
                asset_format=fmt,
            )
        if missing:
            warnings.append(f"属性提示: {', '.join(missing)}")
        return ExportReport(
            output_path=str(dest),
            format=fmt,
            data_kind="mesh",
            layer_id=layer_id,
            source_is_sampled=False,
            raw_count=payload.face_count,
            exported_count=payload.face_count,
            exported_fields=fields,
            missing_attributes=missing,
            warnings=warnings,
            byte_size=dest.stat().st_size,
        )

    if isinstance(payload, ImagePlaneData):
        if fmt != "png":
            raise SceneError(
                f"图片平面当前仅支持导出为 png，收到 {fmt!r}",
                code="UNSUPPORTED_FORMAT",
                source=str(dest),
                asset_format=fmt,
            )
        fields, missing = _export_image_png(payload, dest)
        if missing:
            warnings.append(f"属性提示: {', '.join(missing)}")
        return ExportReport(
            output_path=str(dest),
            format=fmt,
            data_kind="image",
            layer_id=layer_id,
            source_is_sampled=False,
            raw_count=payload.width * payload.height,
            exported_count=payload.width * payload.height,
            exported_fields=fields,
            missing_attributes=missing,
            warnings=warnings,
            byte_size=dest.stat().st_size,
        )

    raise SceneError(f"不支持导出的 payload 类型: {type(payload).__name__}", code="UNSUPPORTED_FORMAT", source=str(dest))


def export_layer(
    scene_view: Any,
    layer_id: str,
    output_path: Union[str, Path],
    *,
    source_asset: Optional[SceneAsset] = None,
    apply_transform: bool = False,
    export_format: Optional[str] = None,
    include_header: bool = False,
    binary: bool = True,
) -> ExportReport:
    """无侵入导出 VispySceneView 指定图层数据（不修改 scene_view.py）"""
    info = scene_view.get_layer(layer_id)
    if info is None:
        raise SceneError(f"图层不存在: {layer_id}", code="LAYER_NOT_FOUND", source=str(output_path))

    asset = source_asset
    if asset is None:
        rec = getattr(scene_view, "_layers", {}).get(layer_id)
        if rec is None or not hasattr(rec, "asset"):
            raise SceneError(
                f"无法从场景视图读取图层 {layer_id} 的底层数据，请显式传入 source_asset",
                code="DATA_UNAVAILABLE",
                source=str(output_path),
            )
        asset = rec.asset

    xf = info.transform if apply_transform else None
    return export_asset(
        asset,
        output_path,
        export_format=export_format,
        layer_id=layer_id,
        transform=xf,
        include_header=include_header,
        binary=binary,
    )
