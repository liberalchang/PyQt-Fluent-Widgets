# coding:utf-8
"""GLB 读取器（静态 glTF 2.0 二进制）"""

import json
from pathlib import Path
import struct
from typing import Any, Dict, List, Optional

import numpy as np

from ..errors import SceneError
from ..geometry import (
    YUP_TO_ZUP_MATRIX,
    _compute_vertex_normals,
    _gltf_node_local_matrix,
    _linear_to_srgb_rgb,
    transform_points,
)
from ..image_decode import _decode_image_bytes
from ..models import AssetFormat, AxisUp, MeshData, SceneAsset, SubMeshData
from ..options import ReadOptions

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
