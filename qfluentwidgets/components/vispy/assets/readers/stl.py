# coding:utf-8
"""STL 读取器（ASCII / Binary，纯 Python + NumPy）"""

from pathlib import Path
import struct
from typing import List

import numpy as np

from ..errors import SceneError
from ..geometry import _apply_scale_to_array, _compute_vertex_normals
from ..models import AssetFormat, AxisUp, MeshData, SceneAsset, SubMeshData
from ..options import ReadOptions


def _is_binary_stl(raw: bytes) -> bool:
    if len(raw) < 84:
        return False
    tri_count = struct.unpack_from("<I", raw, 80)[0]
    if 84 + tri_count * 50 == len(raw):
        return True
    # 若不以 solid 开头，按二进制处理（后续会严格校验截断）
    head = raw[:80].lstrip()
    if not head.lower().startswith(b"solid"):
        return True
    # 以 solid 开头但同时含 NUL 字节，通常是二进制 STL
    return b"\x00" in raw[:84]


def _read_stl(path: Path, options: ReadOptions) -> SceneAsset:
    raw = path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "STL 文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(path),
            asset_format=AssetFormat.STL,
        )

    warnings: List[str] = []
    if _is_binary_stl(raw):
        encoding = "binary"
        if len(raw) < 84:
            raise SceneError(
                f"Binary STL 文件头截断（期望 >= 84 字节，实际 {len(raw)} 字节）",
                code="TRUNCATED_FILE",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        tri_count = struct.unpack_from("<I", raw, 80)[0]
        if tri_count == 0:
            raise SceneError(
                "Binary STL 不包含三角面（0 个三角形）",
                code="EMPTY_MESH",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        expected_len = 84 + tri_count * 50
        if len(raw) < expected_len:
            raise SceneError(
                f"Binary STL 数据截断：期望 {expected_len} 字节，实际 {len(raw)} 字节",
                code="TRUNCATED_FILE",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        tri_dtype = np.dtype(
            [
                ("normal", "<f4", (3,)),
                ("v0", "<f4", (3,)),
                ("v1", "<f4", (3,)),
                ("v2", "<f4", (3,)),
                ("attr", "<u2"),
            ]
        )
        tris = np.frombuffer(raw, dtype=tri_dtype, count=tri_count, offset=84)
        vertices = np.empty((tri_count * 3, 3), dtype=np.float32)
        vertices[0::3] = tris["v0"]
        vertices[1::3] = tris["v1"]
        vertices[2::3] = tris["v2"]
        faces = np.arange(tri_count * 3, dtype=np.int32).reshape((tri_count, 3))
    else:
        encoding = "ascii"
        try:
            text = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            text = raw.decode("latin-1", errors="replace")
            warnings.append("ASCII STL 使用 latin-1 回退解码")

        verts_list: List[List[float]] = []
        for line_no, raw_line in enumerate(text.splitlines(), start=1):
            stripped = raw_line.strip()
            if stripped.lower().startswith("vertex "):
                parts = stripped.split()
                if len(parts) < 4:
                    raise SceneError(
                        f"ASCII STL 第 {line_no} 行 vertex 坐标不足: {stripped}",
                        code="INVALID_STL_DATA",
                        source=str(path),
                        asset_format=AssetFormat.STL,
                    )
                try:
                    verts_list.append([float(parts[1]), float(parts[2]), float(parts[3])])
                except ValueError as exc:
                    raise SceneError(
                        f"ASCII STL 第 {line_no} 行 vertex 数值非法: {stripped}",
                        code="INVALID_STL_DATA",
                        source=str(path),
                        asset_format=AssetFormat.STL,
                    ) from exc

        if len(verts_list) == 0:
            raise SceneError(
                "ASCII STL 不包含任何顶点或三角面",
                code="EMPTY_MESH",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        if len(verts_list) % 3 != 0:
            raise SceneError(
                f"ASCII STL 顶点数不是 3 的倍数（{len(verts_list)}），文件可能截断",
                code="TRUNCATED_FILE",
                source=str(path),
                asset_format=AssetFormat.STL,
            )
        vertices = np.asarray(verts_list, dtype=np.float32)
        tri_count = len(vertices) // 3
        faces = np.arange(tri_count * 3, dtype=np.int32).reshape((tri_count, 3))

    if not np.isfinite(vertices).all():
        raise SceneError(
            "STL 包含非有限顶点坐标（NaN/Inf）",
            code="NON_FINITE_COORDS",
            source=str(path),
            asset_format=AssetFormat.STL,
        )

    scale = options.normalized_scale()
    vertices = _apply_scale_to_array(vertices, scale)
    normals = _compute_vertex_normals(vertices, faces)

    submesh = SubMeshData(
        name=path.stem,
        vertices=vertices,
        faces=faces,
        color=(0.76, 0.79, 0.84, 1.0),
        normals=normals,
        translucent=False,
        render_order=0,
    )
    payload = MeshData(submeshes=[submesh])
    metadata = {
        "encoding": encoding,
        "vertex_count": int(len(vertices)),
        "face_count": int(len(faces)),
    }
    return SceneAsset(
        asset_format=AssetFormat.STL,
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
