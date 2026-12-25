# coding:utf-8
"""
M15.4 E Wavefront OBJ 读取器（纯 Python + NumPy，无额外硬依赖）

支持：
- v x y z [r g b]（含可选顶点 RGB，自动识别 0..1 或 0..255）
- vt u v [w]（保留 2D UV）
- vn nx ny nz（法向量）
- f 面片（v、v/vt、v//vn、v/vt/vn、负索引、多边形三角扇剖分）
- o / g 对象与分组名称
- usemtl 按材质拆分 SubMeshData
- 本地 mtllib 的 Kd（漫反射色）、d / Tr（不透明度）、map_Kd（可选贴图，优先 Pillow 回退 QImage）
- 中文路径、scale 缩放、显式 target_up / convert_yup_to_zup 轴向转换
- 严格校验：空文件、无有效顶点、纯顶点无面（明确报错）、越界索引、非有限坐标
"""

import io
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

from ..scene_assets import (
    AxisUp,
    MeshData,
    ReadOptions,
    SceneAsset,
    SceneError,
    SubMeshData,
    YUP_TO_ZUP_MATRIX,
    _compute_vertex_normals,
    transform_points,
)
from .formats import ExtAssetFormat


def _decode_texture_bytes(raw_bytes: bytes) -> Optional[np.ndarray]:
    """尝试用 Pillow 解码贴图，缺失时回退 PySide6 QImage"""
    if not raw_bytes:
        return None
    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw_bytes)) as img:
            rgba = np.asarray(img.convert("RGBA"), dtype=np.uint8)
            return rgba[::-1].copy()
    except ImportError:
        pass
    except Exception:
        return None

    try:
        from PySide6.QtGui import QImage

        qimg = QImage()
        if qimg.loadFromData(raw_bytes) and not qimg.isNull():
            conv = qimg.convertToFormat(QImage.Format_RGBA8888)
            w, h = conv.width(), conv.height()
            ptr = conv.constBits()
            arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, conv.bytesPerLine()))
            rgba = arr[:, : w * 4].reshape((h, w, 4)).copy()
            return rgba[::-1].copy()
    except Exception:
        return None
    return None


def _parse_mtl(mtl_path: Path, warnings: List[str]) -> Dict[str, Dict[str, Any]]:
    materials: Dict[str, Dict[str, Any]] = {}
    if not mtl_path.exists() or not mtl_path.is_file():
        warnings.append(f"未找到引用的 MTL 材质文件: {mtl_path.name}")
        return materials

    try:
        text = mtl_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = mtl_path.read_text(encoding="gbk", errors="replace")
            warnings.append(f"MTL 文件 {mtl_path.name} 非 UTF-8 编码，已使用 GBK 容错读取")
        except Exception as exc:
            warnings.append(f"无法读取 MTL 文件 {mtl_path.name}: {exc}")
            return materials

    current_name: Optional[str] = None
    current: Optional[Dict[str, Any]] = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        key = parts[0].lower()
        if key == "newmtl" and len(parts) >= 2:
            current_name = " ".join(parts[1:])
            current = {
                "color": (0.78, 0.78, 0.78, 1.0),
                "translucent": False,
                "texture": None,
            }
            materials[current_name] = current
            continue
        if current is None:
            continue
        if key == "kd" and len(parts) >= 4:
            try:
                r, g, b = float(parts[1]), float(parts[2]), float(parts[3])
                a = current["color"][3]
                current["color"] = (
                    max(0.0, min(1.0, r)),
                    max(0.0, min(1.0, g)),
                    max(0.0, min(1.0, b)),
                    a,
                )
            except ValueError:
                pass
        elif key == "d" and len(parts) >= 2:
            try:
                alpha = max(0.0, min(1.0, float(parts[1])))
                r, g, b, _ = current["color"]
                current["color"] = (r, g, b, alpha)
                current["translucent"] = alpha < 0.99
            except ValueError:
                pass
        elif key == "tr" and len(parts) >= 2:
            try:
                alpha = max(0.0, min(1.0, 1.0 - float(parts[1])))
                r, g, b, _ = current["color"]
                current["color"] = (r, g, b, alpha)
                current["translucent"] = alpha < 0.99
            except ValueError:
                pass
        elif key == "map_kd" and len(parts) >= 2:
            tex_ref = " ".join(parts[1:])
            if tex_ref.startswith(("http://", "https://")):
                warnings.append(f"材质 {current_name} 引用了外部网络贴图（已跳过）: {tex_ref}")
                continue
            tex_path = (mtl_path.parent / tex_ref).resolve()
            if not tex_path.exists() or not tex_path.is_file():
                warnings.append(f"材质 {current_name} 的贴图文件不存在: {tex_ref}")
                continue
            try:
                rgba = _decode_texture_bytes(tex_path.read_bytes())
                if rgba is not None:
                    current["texture"] = rgba
                    if rgba.shape[2] == 4 and int(rgba[:, :, 3].min()) < 250:
                        current["translucent"] = True
                else:
                    warnings.append(f"无法解码材质 {current_name} 的贴图: {tex_ref}")
            except Exception as exc:
                warnings.append(f"读取材质 {current_name} 贴图失败: {tex_ref}（{exc}）")

    return materials


def _resolve_obj_index(raw: str, count: int, kind: str, source: Path) -> int:
    try:
        idx = int(raw)
    except ValueError as exc:
        raise SceneError(
            f"OBJ 面索引无效: {raw!r}（{kind}）",
            code="INVALID_INDEX",
            source=str(source),
            asset_format=ExtAssetFormat.OBJ.value,
        ) from exc
    if idx == 0:
        raise SceneError(
            f"OBJ {kind} 索引不允许为 0",
            code="INVALID_INDEX",
            source=str(source),
            asset_format=ExtAssetFormat.OBJ.value,
        )
    resolved = idx - 1 if idx > 0 else count + idx
    if resolved < 0 or resolved >= count:
        raise SceneError(
            f"OBJ {kind} 索引越界: {idx}（有效总数 {count}）",
            code="INDEX_OUT_OF_RANGE",
            source=str(source),
            asset_format=ExtAssetFormat.OBJ.value,
        )
    return resolved


def read_obj(path: Union[str, Path], options: Optional[ReadOptions] = None) -> SceneAsset:
    """读取 Wavefront OBJ 三角/多边形网格文件，返回标准 SceneAsset（MeshData）"""
    opts = options or ReadOptions()
    src_path = Path(path)
    if not src_path.exists():
        raise SceneError(
            f"文件不存在: {src_path}",
            code="FILE_NOT_FOUND",
            source=str(src_path),
            asset_format=ExtAssetFormat.OBJ.value,
        )
    if not src_path.is_file():
        raise SceneError(
            f"路径不是文件: {src_path}",
            code="NOT_A_FILE",
            source=str(src_path),
            asset_format=ExtAssetFormat.OBJ.value,
        )

    raw = src_path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "OBJ 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(src_path),
            asset_format=ExtAssetFormat.OBJ.value,
        )

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise SceneError(
            f"OBJ 文件编码无效（期望 UTF-8）: {exc}",
            code="ENCODING_ERROR",
            source=str(src_path),
            asset_format=ExtAssetFormat.OBJ.value,
        ) from exc

    scale = opts.normalized_scale()
    warnings: List[str] = []

    positions: List[Tuple[float, float, float]] = []
    vertex_colors: List[Optional[Tuple[float, float, float]]] = []
    has_any_vcolor = False
    texcoords: List[Tuple[float, float]] = []
    normals: List[Tuple[float, float, float]] = []
    materials: Dict[str, Dict[str, Any]] = {}
    mtllibs: List[str] = []
    groups: List[str] = []

    current_material = "default"
    current_group = ""
    # material_name -> list of triangle tuples ((vi, vti, vni), (vi, vti, vni), (vi, vti, vni))
    buckets: Dict[str, List[Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]]] = {}
    triangulated_polygons = 0
    skipped_lines = 0
    degenerate_faces = 0
    non_finite_vertices = 0

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        tag = parts[0]

        if tag == "v":
            if len(parts) < 4:
                raise SceneError(
                    f"OBJ 顶点行字段不足: {line}",
                    code="PARSE_ERROR",
                    source=str(src_path),
                    asset_format=ExtAssetFormat.OBJ.value,
                )
            try:
                x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
            except ValueError as exc:
                raise SceneError(
                    f"OBJ 顶点坐标解析失败: {line}",
                    code="PARSE_ERROR",
                    source=str(src_path),
                    asset_format=ExtAssetFormat.OBJ.value,
                ) from exc
            if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                non_finite_vertices += 1
                raise SceneError(
                    f"OBJ 包含非有限顶点坐标: ({x}, {y}, {z})",
                    code="NON_FINITE_DATA",
                    source=str(src_path),
                    asset_format=ExtAssetFormat.OBJ.value,
                )
            positions.append((x, y, z))
            if len(parts) >= 7:
                try:
                    cr, cg, cb = float(parts[4]), float(parts[5]), float(parts[6])
                    if math.isfinite(cr) and math.isfinite(cg) and math.isfinite(cb):
                        vertex_colors.append((cr, cg, cb))
                        has_any_vcolor = True
                    else:
                        vertex_colors.append(None)
                except ValueError:
                    vertex_colors.append(None)
            else:
                vertex_colors.append(None)

        elif tag == "vt":
            if len(parts) >= 3:
                try:
                    u, v = float(parts[1]), float(parts[2])
                    if not (math.isfinite(u) and math.isfinite(v)):
                        u, v = 0.0, 0.0
                    texcoords.append((u, v))
                except ValueError:
                    skipped_lines += 1

        elif tag == "vn":
            if len(parts) >= 4:
                try:
                    nx, ny, nz = float(parts[1]), float(parts[2]), float(parts[3])
                    if not (math.isfinite(nx) and math.isfinite(ny) and math.isfinite(nz)):
                        nx, ny, nz = 0.0, 0.0, 1.0
                    normals.append((nx, ny, nz))
                except ValueError:
                    skipped_lines += 1

        elif tag == "f":
            tokens = parts[1:]
            if len(tokens) < 3:
                degenerate_faces += 1
                continue
            corners: List[Tuple[int, int, int]] = []
            for tok in tokens:
                segs = tok.split("/")
                vi = _resolve_obj_index(segs[0], len(positions), "顶点", src_path)
                vti = -1
                vni = -1
                if len(segs) >= 2 and segs[1] != "":
                    vti = _resolve_obj_index(segs[1], len(texcoords), "纹理坐标", src_path)
                if len(segs) >= 3 and segs[2] != "":
                    vni = _resolve_obj_index(segs[2], len(normals), "法向量", src_path)
                corners.append((vi, vti, vni))

            if len(corners) > 3:
                triangulated_polygons += 1
            bucket = buckets.setdefault(current_material, [])
            c0 = corners[0]
            for i in range(1, len(corners) - 1):
                c1, c2 = corners[i], corners[i + 1]
                if c0[0] == c1[0] or c1[0] == c2[0] or c0[0] == c2[0]:
                    degenerate_faces += 1
                    continue
                bucket.append((c0, c1, c2))

        elif tag == "mtllib":
            mtl_name = " ".join(parts[1:])
            if mtl_name:
                mtllibs.append(mtl_name)
                if mtl_name.startswith(("http://", "https://")):
                    warnings.append(f"跳过外部网络 MTL 引用: {mtl_name}")
                else:
                    mtl_loaded = _parse_mtl((src_path.parent / mtl_name).resolve(), warnings)
                    materials.update(mtl_loaded)

        elif tag == "usemtl":
            current_material = " ".join(parts[1:]) or "default"

        elif tag in ("o", "g"):
            current_group = " ".join(parts[1:])
            if current_group and current_group not in groups:
                groups.append(current_group)

        else:
            # s, l, p, vp 等暂不支持的指令，仅统计不中断
            skipped_lines += 1

    if not positions:
        raise SceneError(
            "OBJ 文件不包含有效顶点（v）",
            code="EMPTY_MESH",
            source=str(src_path),
            asset_format=ExtAssetFormat.OBJ.value,
        )

    total_tris = sum(len(tris) for tris in buckets.values())
    if total_tris == 0:
        raise SceneError(
            "OBJ 文件包含顶点但没有有效三角面（f），当前按网格读取器拒绝纯点云 OBJ",
            code="UNSUPPORTED_OBJ_POINTCLOUD",
            source=str(src_path),
            asset_format=ExtAssetFormat.OBJ.value,
            hint="纯点云数据请导出为 PCD 或 XYZ 格式",
        )

    if degenerate_faces:
        warnings.append(f"已忽略 {degenerate_faces} 个退化面")
    if triangulated_polygons:
        warnings.append(f"已将 {triangulated_polygons} 个多边形按三角扇剖分")
    if skipped_lines:
        warnings.append(f"已跳过 {skipped_lines} 行暂不支持的 OBJ 指令")

    # 归一化顶点色（若任意通道 > 1.0 则视为 0..255）
    vcol_scale = 1.0
    if has_any_vcolor:
        max_c = max(max(c) for c in vertex_colors if c is not None)
        if max_c > 1.0:
            vcol_scale = 1.0 / 255.0

    convert_yup = bool(opts.convert_yup_to_zup)
    if opts.target_up == AxisUp.Z_UP.value and opts.convert_yup_to_zup is None:
        convert_yup = False

    submeshes: List[SubMeshData] = []
    any_normals = False
    any_uv = False
    any_tex = False

    for mat_name, tris in buckets.items():
        if not tris:
            continue
        key_to_local: Dict[Tuple[int, int, int], int] = {}
        local_verts: List[Tuple[float, float, float]] = []
        local_uvs: List[Tuple[float, float]] = []
        local_norms: List[Tuple[float, float, float]] = []
        local_vcols: List[Tuple[float, float, float, float]] = []
        local_faces: List[Tuple[int, int, int]] = []

        use_uv = any(c[1] >= 0 for t in tris for c in t)
        use_norm = any(c[2] >= 0 for t in tris for c in t)

        for tri in tris:
            f_idx = []
            for corner in tri:
                lidx = key_to_local.get(corner)
                if lidx is None:
                    lidx = len(local_verts)
                    key_to_local[corner] = lidx
                    vi, vti, vni = corner
                    vx, vy, vz = positions[vi]
                    local_verts.append((vx * scale, vy * scale, vz * scale))
                    if use_uv:
                        local_uvs.append(texcoords[vti] if vti >= 0 else (0.0, 0.0))
                    if use_norm:
                        local_norms.append(normals[vni] if vni >= 0 else (0.0, 0.0, 1.0))
                    if has_any_vcolor:
                        vc = vertex_colors[vi]
                        if vc is not None:
                            local_vcols.append(
                                (
                                    max(0.0, min(1.0, vc[0] * vcol_scale)),
                                    max(0.0, min(1.0, vc[1] * vcol_scale)),
                                    max(0.0, min(1.0, vc[2] * vcol_scale)),
                                    1.0,
                                )
                            )
                        else:
                            local_vcols.append((0.78, 0.78, 0.78, 1.0))
                f_idx.append(lidx)
            local_faces.append((f_idx[0], f_idx[1], f_idx[2]))

        verts_arr = np.asarray(local_verts, dtype=np.float32)
        faces_arr = np.asarray(local_faces, dtype=np.int32)
        norms_arr = np.asarray(local_norms, dtype=np.float32) if use_norm else _compute_vertex_normals(verts_arr, faces_arr)
        uv_arr = np.asarray(local_uvs, dtype=np.float32) if use_uv else None
        vcol_arr = np.asarray(local_vcols, dtype=np.float32) if has_any_vcolor else None

        if convert_yup:
            verts_arr = transform_points(verts_arr, YUP_TO_ZUP_MATRIX).astype(np.float32)
            norms_arr = (norms_arr.astype(np.float64) @ YUP_TO_ZUP_MATRIX[:3, :3].T).astype(np.float32)

        mat_info = materials.get(mat_name, {})
        color = mat_info.get("color", (0.78, 0.78, 0.78, 1.0))
        translucent = bool(mat_info.get("translucent", False))
        texture = mat_info.get("texture")
        if texture is not None and uv_arr is None:
            warnings.append(f"材质 {mat_name} 含贴图但对应面缺少 UV（vt），已忽略贴图")
            texture = None

        any_normals = any_normals or use_norm
        any_uv = any_uv or (uv_arr is not None)
        any_tex = any_tex or (texture is not None)

        submeshes.append(
            SubMeshData(
                name=mat_name,
                vertices=verts_arr,
                faces=faces_arr,
                color=color,
                vertex_colors=vcol_arr,
                normals=norms_arr,
                translucent=translucent,
                render_order=1 if translucent else 0,
                texture=texture,
                texcoords=uv_arr if texture is not None else uv_arr,
            )
        )

    submeshes.sort(key=lambda sm: (sm.render_order, sm.name))
    payload = MeshData(submeshes=submeshes)
    source_up = AxisUp.Y_UP.value if convert_yup else AxisUp.UNKNOWN.value
    current_up = AxisUp.Z_UP.value if convert_yup else AxisUp.UNKNOWN.value

    metadata: Dict[str, Any] = {
        "submesh_count": len(submeshes),
        "vertex_count": payload.vertex_count,
        "face_count": payload.face_count,
        "has_normals": any_normals,
        "has_texcoords": any_uv,
        "has_vertex_colors": has_any_vcolor,
        "has_textures": any_tex,
        "mtllib": mtllibs,
        "groups": groups,
        "triangulated_polygons": triangulated_polygons,
        "skipped_lines": skipped_lines,
        "degenerate_faces": degenerate_faces,
        "non_finite_vertices": non_finite_vertices,
    }
    return SceneAsset(
        asset_format=ExtAssetFormat.OBJ,  # type: ignore[arg-type]
        source=str(src_path),
        name=src_path.name,
        payload=payload,
        source_up=source_up,
        current_up=current_up,
        axis_converted=convert_yup,
        unit_hint=None,
        scale_applied=scale,
        local_bounds=payload.bounds,
        warnings=warnings,
        metadata=metadata,
    )
