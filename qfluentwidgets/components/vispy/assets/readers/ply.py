# coding:utf-8
"""PLY 读取器（ASCII / Binary LE/BE，纯 Python + NumPy）"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..errors import SceneError
from ..geometry import _apply_scale_to_array, _compute_vertex_normals
from ..models import AssetFormat, AxisUp, MeshData, SceneAsset, SubMeshData
from ..options import ReadOptions

_PLY_TYPE_MAP = {
    "char": "i1",
    "int8": "i1",
    "uchar": "u1",
    "uint8": "u1",
    "short": "i2",
    "int16": "i2",
    "ushort": "u2",
    "uint16": "u2",
    "int": "i4",
    "int32": "i4",
    "uint": "u4",
    "uint32": "u4",
    "float": "f4",
    "float32": "f4",
    "double": "f8",
    "float64": "f8",
}


def _parse_ply_header(raw: bytes, path: Path) -> Dict[str, Any]:
    marker = b"end_header"
    idx = raw.find(marker)
    if idx < 0:
        raise SceneError(
            "PLY 文件缺少 end_header 标记",
            code="INVALID_PLY_HEADER",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )
    line_end = raw.find(b"\n", idx)
    if line_end < 0:
        header_end = len(raw)
        header_bytes = raw
    else:
        header_end = line_end + 1
        header_bytes = raw[:header_end]

    lines = header_bytes.decode("ascii", errors="replace").splitlines()
    if not lines or lines[0].strip().lower() != "ply":
        raise SceneError(
            "PLY 文件头必须以 'ply' 开头",
            code="INVALID_PLY_HEADER",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    fmt: Optional[str] = None
    elements: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    for raw_line in lines[1:]:
        line = raw_line.strip()
        if not line or line.startswith("comment ") or line.startswith("obj_info "):
            continue
        if line == "end_header":
            break
        parts = line.split()
        kw = parts[0]
        if kw == "format" and len(parts) >= 2:
            fmt = parts[1].lower()
        elif kw == "element" and len(parts) >= 3:
            try:
                el_count = int(parts[2])
            except ValueError as exc:
                raise SceneError(
                    f"PLY element 数量非法: {line}",
                    code="INVALID_PLY_HEADER",
                    source=str(path),
                    asset_format=AssetFormat.PLY,
                ) from exc
            if el_count < 0:
                raise SceneError(
                    f"PLY element 数量不能为负数: {line}",
                    code="INVALID_PLY_HEADER",
                    source=str(path),
                    asset_format=AssetFormat.PLY,
                )
            current = {"name": parts[1], "count": el_count, "properties": [], "_seen_props": set()}
            elements.append(current)
        elif kw == "property" and current is not None:
            if len(parts) >= 5 and parts[1] == "list":
                prop_name = parts[4]
                if prop_name in current["_seen_props"]:
                    raise SceneError(
                        f"PLY 元素 {current['name']} 存在重复属性名: {prop_name}",
                        code="INVALID_PLY_HEADER",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                current["_seen_props"].add(prop_name)
                current["properties"].append(
                    {
                        "kind": "list",
                        "count_type": parts[2].lower(),
                        "item_type": parts[3].lower(),
                        "name": prop_name,
                    }
                )
            elif len(parts) >= 3:
                prop_name = parts[2]
                if prop_name in current["_seen_props"]:
                    raise SceneError(
                        f"PLY 元素 {current['name']} 存在重复属性名: {prop_name}",
                        code="INVALID_PLY_HEADER",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                current["_seen_props"].add(prop_name)
                current["properties"].append(
                    {
                        "kind": "scalar",
                        "type": parts[1].lower(),
                        "name": prop_name,
                    }
                )

    for el in elements:
        el.pop("_seen_props", None)

    if fmt not in ("ascii", "binary_little_endian", "binary_big_endian"):
        raise SceneError(
            f"不支持的 PLY 格式: {fmt}",
            code="UNSUPPORTED_PLY_FORMAT",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    return {"format": fmt, "elements": elements, "data_offset": header_end}


def _ply_normalize_color(arr: np.ndarray, is_float: bool) -> np.ndarray:
    c = arr.astype(np.float32)
    if not is_float:
        kind = arr.dtype.kind
        itemsize = arr.dtype.itemsize
        if kind == "u" and itemsize == 2:
            max_possible = 65535.0
        elif kind == "u" and itemsize == 4:
            max_possible = 4294967295.0
        elif kind == "i" and itemsize == 2:
            max_possible = 32767.0
        elif kind == "i" and itemsize == 1:
            max_possible = 127.0
        else:
            max_possible = 255.0
        c = c / max_possible
    return np.clip(c, 0.0, 1.0)


def _read_ply(path: Path, options: ReadOptions) -> SceneAsset:
    raw = path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "PLY 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    header = _parse_ply_header(raw, path)
    fmt = header["format"]
    elements = header["elements"]
    data_offset = header["data_offset"]
    warnings: List[str] = []

    vertex_el = next((e for e in elements if e["name"] == "vertex"), None)
    face_el = next((e for e in elements if e["name"] == "face"), None)

    if vertex_el is None or vertex_el["count"] <= 0:
        raise SceneError(
            "PLY 文件不含有效顶点数据",
            code="EMPTY_MESH",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    # 明确识别无面纯点云 PLY，绝不加载成功却空白
    if face_el is None or face_el["count"] <= 0:
        raise SceneError(
            "PLY 文件不含三角面（纯点云 PLY）",
            code="UNSUPPORTED_PLY_POINTCLOUD",
            source=str(path),
            asset_format=AssetFormat.PLY,
            hint="首版 PLY 读取器仅支持含三角面的网格；纯点云请转换为 PCD 后加载",
        )

    v_props = [p for p in vertex_el["properties"] if p["kind"] == "scalar"]
    v_names = [p["name"] for p in v_props]
    if not all(axis in v_names for axis in ("x", "y", "z")):
        raise SceneError(
            f"PLY vertex 元素缺少 x/y/z 属性，当前属性: {v_names}",
            code="MISSING_XYZ",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    face_list_prop = next(
        (p for p in face_el["properties"] if p["kind"] == "list" and p["name"] in ("vertex_indices", "vertex_index")),
        None,
    )
    if face_list_prop is None:
        face_list_prop = next(
            (p for p in face_el["properties"] if p["kind"] == "list"),
            None,
        )
    if face_list_prop is None:
        raise SceneError(
            "PLY face 元素缺少顶点索引列表属性",
            code="INVALID_PLY_DATA",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )
    face_index_prop_name = face_list_prop["name"]

    vertex_count = int(vertex_el["count"])
    face_count = int(face_el["count"])
    vertex_data: Dict[str, np.ndarray] = {}
    triangles: List[Tuple[int, int, int]] = []

    if fmt == "ascii":
        body_lines = raw[data_offset:].decode("utf-8", errors="replace").splitlines()
        non_empty = [ln.strip() for ln in body_lines if ln.strip()]
        cursor = 0
        for el in elements:
            count = int(el["count"])
            props = el["properties"]
            if el["name"] == "vertex":
                if cursor + count > len(non_empty):
                    raise SceneError(
                        f"ASCII PLY 顶点数据截断：期望 {count} 行，实际 {max(0, len(non_empty) - cursor)} 行",
                        code="TRUNCATED_FILE",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                v_rows = []
                n_cols = len(v_props)
                for i in range(count):
                    parts = non_empty[cursor + i].split()
                    if len(parts) < n_cols:
                        raise SceneError(
                            f"ASCII PLY 第 {i + 1} 个顶点属性不足：期望 {n_cols}，实际 {len(parts)}",
                            code="TRUNCATED_FILE",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        )
                    v_rows.append(parts[:n_cols])
                for col_idx, prop in enumerate(v_props):
                    np_code = _PLY_TYPE_MAP.get(prop["type"])
                    if np_code is None:
                        raise SceneError(
                            f"不支持的 PLY 属性类型: {prop['type']}",
                            code="INVALID_PLY_HEADER",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        )
                    try:
                        vertex_data[prop["name"]] = np.array([r[col_idx] for r in v_rows], dtype=np.dtype(np_code))
                    except ValueError as exc:
                        raise SceneError(
                            f"ASCII PLY 顶点属性 {prop['name']} 解析失败: {exc}",
                            code="INVALID_PLY_DATA",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        ) from exc
                cursor += count
            elif el["name"] == "face":
                if cursor + count > len(non_empty):
                    raise SceneError(
                        f"ASCII PLY 面数据截断：期望 {count} 行，实际 {max(0, len(non_empty) - cursor)} 行",
                        code="TRUNCATED_FILE",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                for i in range(count):
                    parts = non_empty[cursor + i].split()
                    tok_idx = 0
                    found_indices: Optional[List[int]] = None
                    for p in props:
                        if p["kind"] == "scalar":
                            if tok_idx >= len(parts):
                                raise SceneError(
                                    f"ASCII PLY 第 {i + 1} 个面标量属性 {p['name']} 截断",
                                    code="TRUNCATED_FILE",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            tok_idx += 1
                        else:
                            if tok_idx >= len(parts):
                                raise SceneError(
                                    f"ASCII PLY 第 {i + 1} 个面列表属性 {p['name']} 缺少长度",
                                    code="INVALID_PLY_DATA",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            try:
                                n_items = int(parts[tok_idx])
                            except ValueError as exc:
                                raise SceneError(
                                    f"ASCII PLY 第 {i + 1} 个面列表长度非法",
                                    code="INVALID_PLY_DATA",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                ) from exc
                            tok_idx += 1
                            if n_items < 0 or tok_idx + n_items > len(parts):
                                raise SceneError(
                                    f"ASCII PLY 第 {i + 1} 个面顶点数量异常（期望 {n_items}，实际 {max(0, len(parts) - tok_idx)}）",
                                    code="INVALID_FACE_INDEX",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            if p["name"] == face_index_prop_name:
                                if n_items < 3:
                                    raise SceneError(
                                        f"ASCII PLY 第 {i + 1} 个面顶点数小于 3（{n_items}）",
                                        code="INVALID_FACE_INDEX",
                                        source=str(path),
                                        asset_format=AssetFormat.PLY,
                                    )
                                try:
                                    found_indices = [int(tok) for tok in parts[tok_idx : tok_idx + n_items]]
                                except ValueError as exc:
                                    raise SceneError(
                                        f"ASCII PLY 第 {i + 1} 个面索引非法",
                                        code="INVALID_PLY_DATA",
                                        source=str(path),
                                        asset_format=AssetFormat.PLY,
                                    ) from exc
                            tok_idx += n_items
                    if found_indices is None:
                        raise SceneError(
                            f"ASCII PLY 第 {i + 1} 个面缺少顶点索引列表",
                            code="INVALID_PLY_DATA",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        )
                    for k in range(1, len(found_indices) - 1):
                        triangles.append((found_indices[0], found_indices[k], found_indices[k + 1]))
                cursor += count
            else:
                cursor += count
    else:
        endian = "<" if fmt == "binary_little_endian" else ">"
        pos = data_offset
        for el in elements:
            count = int(el["count"])
            props = el["properties"]
            if all(p["kind"] == "scalar" for p in props):
                dtype_fields = []
                for p in props:
                    code = _PLY_TYPE_MAP.get(p["type"])
                    if code is None:
                        raise SceneError(
                            f"不支持的 PLY 属性类型: {p['type']}",
                            code="INVALID_PLY_HEADER",
                            source=str(path),
                            asset_format=AssetFormat.PLY,
                        )
                    dtype_fields.append((p["name"], np.dtype(endian + code)))
                dt = np.dtype(dtype_fields)
                need = count * dt.itemsize
                if pos + need > len(raw):
                    raise SceneError(
                        f"Binary PLY 元素 {el['name']} 数据截断：期望 {need} 字节，实际 {max(0, len(raw) - pos)} 字节",
                        code="TRUNCATED_FILE",
                        source=str(path),
                        asset_format=AssetFormat.PLY,
                    )
                if el["name"] == "vertex":
                    recs = np.frombuffer(raw, dtype=dt, count=count, offset=pos)
                    for p in props:
                        vertex_data[p["name"]] = recs[p["name"]].copy()
                pos += need
            else:
                # 按属性声明顺序逐个消费标量/列表，兼容任意顺序与额外 list 属性
                is_face = el["name"] == "face"
                if not is_face:
                    warnings.append(f"已跳过未解析的二进制 PLY 元素: {el['name']}")
                compiled_props = []
                for p in props:
                    if p["kind"] == "scalar":
                        code = _PLY_TYPE_MAP.get(p["type"])
                        if code is None:
                            raise SceneError(
                                f"不支持的 PLY 属性类型: {p['type']}",
                                code="INVALID_PLY_HEADER",
                                source=str(path),
                                asset_format=AssetFormat.PLY,
                            )
                        compiled_props.append(("scalar", p["name"], np.dtype(endian + code), None))
                    else:
                        c_code = _PLY_TYPE_MAP.get(p["count_type"])
                        i_code = _PLY_TYPE_MAP.get(p["item_type"])
                        if c_code is None or i_code is None:
                            raise SceneError(
                                f"不支持的 PLY 列表类型: {p['name']}",
                                code="INVALID_PLY_HEADER",
                                source=str(path),
                                asset_format=AssetFormat.PLY,
                            )
                        compiled_props.append(("list", p["name"], np.dtype(endian + c_code), np.dtype(endian + i_code)))

                for ei in range(count):
                    for kind, p_name, dt1, dt2 in compiled_props:
                        if kind == "scalar":
                            if pos + dt1.itemsize > len(raw):
                                raise SceneError(
                                    f"Binary PLY 元素 {el['name']}[{ei}] 属性 {p_name} 截断",
                                    code="TRUNCATED_FILE",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            pos += dt1.itemsize
                        else:
                            if pos + dt1.itemsize > len(raw):
                                raise SceneError(
                                    f"Binary PLY 元素 {el['name']}[{ei}] 列表 {p_name} 计数截断",
                                    code="TRUNCATED_FILE",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            n_items = int(np.frombuffer(raw, dtype=dt1, count=1, offset=pos)[0])
                            pos += dt1.itemsize
                            if n_items < 0:
                                raise SceneError(
                                    f"Binary PLY 元素 {el['name']}[{ei}] 列表 {p_name} 长度为负（{n_items}）",
                                    code="INVALID_FACE_INDEX" if is_face else "INVALID_PLY_DATA",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            need_items = n_items * dt2.itemsize
                            if pos + need_items > len(raw):
                                raise SceneError(
                                    f"Binary PLY 元素 {el['name']}[{ei}] 列表 {p_name} 数据截断",
                                    code="TRUNCATED_FILE",
                                    source=str(path),
                                    asset_format=AssetFormat.PLY,
                                )
                            if is_face and p_name == face_index_prop_name:
                                if n_items < 3:
                                    raise SceneError(
                                        f"Binary PLY 面 {ei} 顶点数小于 3（{n_items}）",
                                        code="INVALID_FACE_INDEX",
                                        source=str(path),
                                        asset_format=AssetFormat.PLY,
                                    )
                                idxs = np.frombuffer(raw, dtype=dt2, count=n_items, offset=pos).astype(np.int64)
                                for k in range(1, n_items - 1):
                                    triangles.append((int(idxs[0]), int(idxs[k]), int(idxs[k + 1])))
                            pos += need_items

    if not triangles:
        raise SceneError(
            "PLY 文件未解析出有效三角面（纯点云）",
            code="UNSUPPORTED_PLY_POINTCLOUD",
            source=str(path),
            asset_format=AssetFormat.PLY,
            hint="首版 PLY 读取器仅支持含三角面的网格；纯点云请转换为 PCD 后加载",
        )

    vertices = np.column_stack(
        (
            vertex_data["x"].astype(np.float32),
            vertex_data["y"].astype(np.float32),
            vertex_data["z"].astype(np.float32),
        )
    )
    if not np.isfinite(vertices).all():
        raise SceneError(
            "PLY 包含非有限顶点坐标（NaN/Inf）",
            code="NON_FINITE_COORDS",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )

    faces = np.asarray(triangles, dtype=np.int64)
    if (faces < 0).any() or (faces >= vertex_count).any():
        raise SceneError(
            f"PLY 存在越界三角面索引（有效范围 0..{vertex_count - 1}）",
            code="INVALID_FACE_INDEX",
            source=str(path),
            asset_format=AssetFormat.PLY,
        )
    faces_i32 = faces.astype(np.int32)

    # 顶点颜色
    vertex_colors: Optional[np.ndarray] = None
    color_keys = None
    if all(k in vertex_data for k in ("red", "green", "blue")):
        color_keys = ("red", "green", "blue", "alpha" if "alpha" in vertex_data else None)
    elif all(k in vertex_data for k in ("r", "g", "b")):
        color_keys = ("r", "g", "b", "a" if "a" in vertex_data else None)

    if color_keys is not None:
        rk, gk, bk, ak = color_keys
        r_arr = vertex_data[rk]
        is_float = r_arr.dtype.kind == "f"
        r = _ply_normalize_color(r_arr, is_float)
        g = _ply_normalize_color(vertex_data[gk], is_float)
        b = _ply_normalize_color(vertex_data[bk], is_float)
        if ak is not None:
            a_arr = vertex_data[ak]
            a = _ply_normalize_color(a_arr, a_arr.dtype.kind == "f")
        else:
            a = np.ones((vertex_count,), dtype=np.float32)
        vertex_colors = np.column_stack((r, g, b, a)).astype(np.float32)

    normals: Optional[np.ndarray] = None
    if all(k in vertex_data for k in ("nx", "ny", "nz")):
        n_arr = np.column_stack(
            (
                vertex_data["nx"].astype(np.float32),
                vertex_data["ny"].astype(np.float32),
                vertex_data["nz"].astype(np.float32),
            )
        )
        if np.isfinite(n_arr).all():
            normals = n_arr
    if normals is None:
        normals = _compute_vertex_normals(vertices, faces_i32)

    scale = options.normalized_scale()
    vertices = _apply_scale_to_array(vertices, scale)

    translucent = bool(vertex_colors is not None and (vertex_colors[:, 3] < 0.99).any())
    submesh = SubMeshData(
        name=path.stem,
        vertices=vertices,
        faces=faces_i32,
        color=(0.78, 0.78, 0.78, 1.0),
        vertex_colors=vertex_colors,
        normals=normals,
        translucent=translucent,
        render_order=10 if translucent else 0,
    )
    payload = MeshData(submeshes=[submesh])
    metadata = {
        "encoding": fmt,
        "vertex_count": int(len(vertices)),
        "face_count": int(len(faces_i32)),
        "raw_face_count": face_count,
        "has_vertex_colors": vertex_colors is not None,
    }
    return SceneAsset(
        asset_format=AssetFormat.PLY,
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
