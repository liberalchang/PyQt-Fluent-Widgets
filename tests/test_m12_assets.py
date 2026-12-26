# coding:utf-8
"""
M12.2 三维资产读取器拆分与注册表回归测试（离屏，stdlib unittest）

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m12_assets.py -v
"""

import ast
from concurrent.futures import ThreadPoolExecutor
import importlib
import inspect
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import types
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from qfluentwidgets.components.vispy import assets as assets_pkg
from qfluentwidgets.components.vispy import scene_assets as scene_assets_mod
from qfluentwidgets.components.vispy.assets import (
    AssetChunk,
    AssetFormat,
    AssetRegistry,
    AxisUp,
    ImagePlaneData,
    MeshData,
    PointCloudData,
    ReadOptions,
    SceneAsset,
    SceneError,
    SubMeshData,
    create_default_registry,
    default_registry,
    detect_asset_format,
    read_asset,
    register_reader,
    supports_chunked_read,
    unregister_reader,
)
from qfluentwidgets.components.vispy.assets.image_decode import _decode_image_bytes


def _get_app():
    return QApplication.instance() or QApplication([])


def _make_striped_image_bytes(fmt: str = "PNG", width: int = 16, height: int = 8, alpha: bool = True) -> bytes:
    """上半部纯红，下半部纯蓝，便于验证纹理垂直翻转方向"""
    img = QImage(width, height, QImage.Format_RGBA8888 if alpha else QImage.Format_RGB32)
    img.fill(Qt.transparent if alpha else Qt.black)
    painter = QPainter(img)
    painter.setCompositionMode(QPainter.CompositionMode_Source)
    painter.fillRect(0, 0, width, height // 2, QColor(255, 0, 0, 128 if alpha else 255))
    painter.fillRect(0, height // 2, width, height - height // 2, QColor(0, 0, 255, 255))
    painter.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    assert img.save(buf, fmt)
    return bytes(buf.data())


def _write_ascii_pcd(path: Path, points, *, rgb=False, intensity=False):
    lines = [
        "VERSION 0.7",
        "FIELDS x y z" + (" rgb" if rgb else "") + (" intensity" if intensity else ""),
        "SIZE 4 4 4" + (" 4" if rgb else "") + (" 4" if intensity else ""),
        "TYPE F F F" + (" F" if rgb else "") + (" F" if intensity else ""),
        "COUNT 1 1 1" + (" 1" if rgb else "") + (" 1" if intensity else ""),
        f"WIDTH {len(points)}",
        "HEIGHT 1",
        f"POINTS {len(points)}",
        "DATA ascii",
    ]
    for i, (x, y, z) in enumerate(points):
        row = f"{x} {y} {z}"
        if rgb:
            packed = (200 << 16) | (100 << 8) | 50
            fval = struct.unpack("<f", struct.pack("<I", packed))[0]
            row += f" {fval:.8e}"
        if intensity:
            row += f" {float(i)}"
        lines.append(row)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_binary_pcd(path: Path, points):
    header = (
        "VERSION 0.7\nFIELDS x y z r g b intensity\nSIZE 4 4 4 1 1 1 4\n"
        "TYPE F F F U U U F\nCOUNT 1 1 1 1 1 1 1\n"
        f"WIDTH {len(points)}\nHEIGHT 1\nPOINTS {len(points)}\nDATA binary\n"
    ).encode("ascii")
    body = bytearray()
    for i, (x, y, z) in enumerate(points):
        body.extend(struct.pack("<fffBBBf", x, y, z, 10, 120, 240, float(i)))
    path.write_bytes(header + bytes(body))


def _write_binary_stl(path: Path, header_text: bytes = b"BinSTL"):
    hdr = bytearray(80)
    hdr[: len(header_text)] = header_text
    buf = hdr + struct.pack("<I", 1)
    buf += struct.pack("<12fH", 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0)
    path.write_bytes(bytes(buf))


def _write_ascii_stl(path: Path):
    path.write_text(
        "solid box\n"
        "  facet normal 0 0 1\n"
        "    outer loop\n"
        "      vertex 0 0 0\n"
        "      vertex 3 0 0\n"
        "      vertex 0 4 0\n"
        "    endloop\n"
        "  endfacet\n"
        "endsolid box\n",
        encoding="utf-8",
    )


def _write_ply(path: Path, fmt: str = "ascii", *, with_face: bool = True, nan_vertex: bool = False):
    z0 = float("nan") if nan_vertex else 0.0
    verts = [(0.0, 0.0, z0, 255, 0, 0), (1.0, 0.0, 0.0, 0, 255, 0), (0.0, 1.0, 0.0, 0, 0, 255)]
    hdr = [
        "ply",
        f"format {fmt} 1.0",
        f"element vertex {len(verts)}",
        "property float x",
        "property float y",
        "property float z",
        "property uchar red",
        "property uchar green",
        "property uchar blue",
    ]
    if with_face:
        hdr += ["element face 1", "property list uchar int vertex_indices"]
    hdr.append("end_header")
    raw_hdr = ("\n".join(hdr) + "\n").encode("ascii")

    if fmt == "ascii":
        body = [f"{x} {y} {z} {r} {g} {b}" for x, y, z, r, g, b in verts]
        if with_face:
            body.append("3 0 1 2")
        path.write_bytes(raw_hdr + ("\n".join(body) + "\n").encode("ascii"))
    else:
        endian = "<" if fmt == "binary_little_endian" else ">"
        buf = bytearray()
        for x, y, z, r, g, b in verts:
            buf.extend(struct.pack(f"{endian}fffBBB", x, y, z, r, g, b))
        if with_face:
            buf.extend(struct.pack(f"{endian}B3i", 3, 0, 1, 2))
        path.write_bytes(raw_hdr + bytes(buf))


def _build_glb_bytes(*, with_texture: bool = True, nan_vertex: bool = False) -> bytes:
    y2 = float("nan") if nan_vertex else 2.0
    pos = np.array([[0, 0, 0], [1, 0, 0], [0, y2, 0]], dtype=np.float32)
    uv = np.array([[0, 0], [1, 0], [0, 1]], dtype=np.float32)
    idx = np.array([0, 1, 2], dtype=np.uint16)
    tex = _make_striped_image_bytes("PNG", 8, 8, alpha=True)

    blob = bytearray()

    def push(data: bytes):
        while len(blob) % 4 != 0:
            blob.append(0)
        off = len(blob)
        blob.extend(data)
        return off, len(data)

    p_off, p_len = push(pos.tobytes())
    u_off, u_len = push(uv.tobytes())
    i_off, i_len = push(idx.tobytes())
    t_off, t_len = push(tex)

    mat = {
        "name": "TexturedMat",
        "alphaMode": "BLEND",
        "pbrMetallicRoughness": {"baseColorFactor": [1.0, 1.0, 1.0, 0.75]},
    }
    textures = []
    images = []
    if with_texture:
        mat["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}
        textures.append({"source": 0})
        images.append({"bufferView": 3, "mimeType": "image/png"})

    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "MeshNode", "mesh": 0, "translation": [2.0, 0.0, 0.0]}],
        "meshes": [
            {
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "TEXCOORD_0": 1},
                        "indices": 2,
                        "material": 0,
                    }
                ]
            }
        ],
        "materials": [mat],
        "textures": textures,
        "images": images,
        "bufferViews": [
            {"buffer": 0, "byteOffset": p_off, "byteLength": p_len},
            {"buffer": 0, "byteOffset": u_off, "byteLength": u_len},
            {"buffer": 0, "byteOffset": i_off, "byteLength": i_len},
            {"buffer": 0, "byteOffset": t_off, "byteLength": t_len},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"},
            {"bufferView": 2, "componentType": 5123, "count": 3, "type": "SCALAR"},
        ],
        "buffers": [{"byteLength": len(blob)}],
    }
    jb = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(jb) % 4 != 0:
        jb += b" "
    while len(blob) % 4 != 0:
        blob.append(0)
    total = 12 + 8 + len(jb) + 8 + len(blob)
    return (
        struct.pack("<4sII", b"glTF", 2, total)
        + struct.pack("<II", len(jb), 0x4E4F534A)
        + jb
        + struct.pack("<II", len(blob), 0x004E4942)
        + bytes(blob)
    )


class TestM12Assets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="qfw_m12_assets_")
        self.tmp_dir = Path(self._tmp.name) / "中文目录"
        self.tmp_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self._tmp.cleanup()

    def test_01_dependency_direction_ast(self):
        """验证读取器只依赖共享类型与工具，不反向导入视图、注册表或旧入口"""
        assets_dir = REPO_ROOT / "qfluentwidgets" / "components" / "vispy" / "assets"
        forbidden = (
            "scene_view",
            "layer_panel",
            "scene_property_panel",
            "scene_overlays",
            "measure_tool",
            "scene_assets",
            "registry",
            "vispy",
        )
        for py_file in sorted(assets_dir.rglob("*.py")):
            rel = py_file.relative_to(assets_dir).as_posix()
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            is_reader = rel.startswith("readers/") and rel != "readers/__init__.py"
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if is_reader:
                        for bad in forbidden:
                            self.assertFalse(
                                mod == bad or f".{bad}" in mod,
                                f"{rel} 禁止导入 {mod}",
                            )
                        self.assertFalse(
                            mod.startswith("PySide6.QtWidgets"),
                            f"{rel} 禁止导入 QtWidgets",
                        )
                    else:
                        self.assertNotIn("scene_assets", mod, f"{rel} 禁止反向导入 scene_assets")
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        if is_reader:
                            self.assertNotEqual(alias.name, "vispy")
                            self.assertFalse(alias.name.startswith("vispy."))
                        self.assertNotIn("scene_assets", alias.name)

    def test_02_all_five_formats_chinese_path_and_texture_orientation(self):
        # 1. STL (binary & ascii)
        stl_bin = self.tmp_dir / "二进制模型.stl"
        _write_binary_stl(stl_bin, header_text=b"solid fake_ascii")
        a_stl_bin = read_asset(stl_bin)
        self.assertEqual(a_stl_bin.asset_format, AssetFormat.STL)
        self.assertEqual(a_stl_bin.metadata["encoding"], "binary")
        self.assertEqual(a_stl_bin.payload.face_count, 1)

        stl_asc = self.tmp_dir / "文本模型.stl"
        _write_ascii_stl(stl_asc)
        a_stl_asc = read_asset(stl_asc, ReadOptions(scale=2.0))
        self.assertEqual(a_stl_asc.metadata["encoding"], "ascii")
        np.testing.assert_allclose(a_stl_asc.local_bounds, [[0, 0, 0], [6, 8, 0]], atol=1e-5)

        # 2. IMAGE (纹理垂直翻转方向与宽高比)
        img_path = self.tmp_dir / "色带贴图.png"
        img_bytes = _make_striped_image_bytes("PNG", 16, 8, alpha=True)
        img_path.write_bytes(img_bytes)

        a_img_flip = read_asset(img_path, ReadOptions(flip_image_v=True))
        a_img_raw = read_asset(img_path, ReadOptions(flip_image_v=False))
        self.assertEqual(a_img_flip.asset_format, AssetFormat.IMAGE)
        self.assertTrue(a_img_flip.payload.has_alpha)
        # 未翻转：顶行红、底行蓝；翻转后：顶行蓝、底行红
        self.assertEqual(int(a_img_raw.payload.rgba[0, 0, 0]), 255)
        self.assertEqual(int(a_img_raw.payload.rgba[0, 0, 3]), 128)
        self.assertEqual(int(a_img_raw.payload.rgba[-1, 0, 2]), 255)
        self.assertEqual(int(a_img_flip.payload.rgba[0, 0, 2]), 255)
        self.assertEqual(int(a_img_flip.payload.rgba[-1, 0, 0]), 255)
        self.assertEqual(int(a_img_flip.payload.rgba[-1, 0, 3]), 128)

        # 3. PLY (ASCII / Binary LE / Binary BE)
        for fmt in ("ascii", "binary_little_endian", "binary_big_endian"):
            ply_path = self.tmp_dir / f"网格_{fmt}.ply"
            _write_ply(ply_path, fmt=fmt, with_face=True)
            a_ply = read_asset(ply_path)
            self.assertEqual(a_ply.asset_format, AssetFormat.PLY)
            self.assertEqual(a_ply.payload.face_count, 1)
            self.assertTrue(a_ply.payload.has_vertex_colors)

        # 4. PCD (ASCII / Binary + sample_step)
        pcd_asc = self.tmp_dir / "扫描点云.pcd"
        _write_ascii_pcd(pcd_asc, [(0, 0, 0), (1, 0, 0), (float("nan"), 0, 0), (3, 0, 0)], rgb=True, intensity=True)
        a_pcd_asc = read_asset(pcd_asc, ReadOptions(sample_step=2))
        self.assertEqual(a_pcd_asc.asset_format, AssetFormat.PCD)
        self.assertEqual(a_pcd_asc.payload.raw_point_count, 4)
        self.assertEqual(a_pcd_asc.payload.point_count, 2)
        self.assertIsNotNone(a_pcd_asc.payload.rgb)
        self.assertIsNotNone(a_pcd_asc.payload.intensity)

        pcd_bin = self.tmp_dir / "二进制点云.pcd"
        _write_binary_pcd(pcd_bin, [(i, 0, 0) for i in range(6)])
        a_pcd_bin = read_asset(pcd_bin, ReadOptions(max_points=3))
        self.assertEqual(a_pcd_bin.payload.raw_point_count, 6)
        self.assertLessEqual(a_pcd_bin.payload.point_count, 3)

        # 5. GLB (保留 y_up 默认 & 显式转 z_up)
        glb_path = self.tmp_dir / "纹理装配体.glb"
        glb_path.write_bytes(_build_glb_bytes(with_texture=True))
        a_glb_y = read_asset(glb_path)
        self.assertEqual(a_glb_y.asset_format, AssetFormat.GLB)
        self.assertEqual(a_glb_y.current_up, AxisUp.Y_UP.value)
        self.assertFalse(a_glb_y.axis_converted)
        self.assertTrue(a_glb_y.payload.has_textures)
        # GLB 内嵌纹理默认 flip_v=False：顶行保持红色
        tex = a_glb_y.payload.submeshes[0].texture
        self.assertEqual(int(tex[0, 0, 0]), 255)
        self.assertEqual(int(tex[0, 0, 3]), 128)

        a_glb_z = read_asset(glb_path, ReadOptions(target_up="z_up"))
        self.assertEqual(a_glb_z.current_up, AxisUp.Z_UP.value)
        self.assertTrue(a_glb_z.axis_converted)
        np.testing.assert_allclose(a_glb_z.payload.submeshes[0].vertices[2], [2.0, 0.0, 2.0], atol=1e-4)

    def test_03_format_hint_overrides_mismatched_extension(self):
        # PCD 内容保存为 .stl 扩展名，显式 hint 必须优先于扩展名
        pcd_as_stl = self.tmp_dir / "实际是点云.stl"
        _write_ascii_pcd(pcd_as_stl, [(0, 0, 0), (1, 1, 1)])
        asset = read_asset(pcd_as_stl, ReadOptions(format_hint=AssetFormat.PCD))
        self.assertEqual(asset.asset_format, AssetFormat.PCD)
        self.assertIsInstance(asset.payload, PointCloudData)

        # PNG 内容保存为 .bin 扩展名
        img_as_bin = self.tmp_dir / "实际是图片.bin"
        img_as_bin.write_bytes(_make_striped_image_bytes("PNG", 8, 4))
        img_asset = read_asset(img_as_bin, ReadOptions(format_hint=AssetFormat.IMAGE))
        self.assertEqual(img_asset.asset_format, AssetFormat.IMAGE)
        self.assertIsInstance(img_asset.payload, ImagePlaneData)

        # 签名保持不变：detect_asset_format(path, hint=None)
        sig = inspect.signature(detect_asset_format)
        self.assertEqual(list(sig.parameters.keys()), ["path", "hint"])
        self.assertIs(detect_asset_format("foo.STL"), AssetFormat.STL)
        self.assertIs(detect_asset_format("foo.bin", hint=AssetFormat.PLY), AssetFormat.PLY)

    def test_04_error_matrix_empty_truncated_and_non_finite(self):
        # 不存在、目录、无扩展名
        with self.assertRaises(SceneError) as ctx:
            read_asset(self.tmp_dir / "不存在.pcd")
        self.assertEqual(ctx.exception.code, "FILE_NOT_FOUND")

        with self.assertRaises(SceneError) as ctx:
            read_asset(self.tmp_dir)
        self.assertEqual(ctx.exception.code, "NOT_A_FILE")

        no_ext = self.tmp_dir / "noext"
        no_ext.write_bytes(b"hello")
        with self.assertRaises(SceneError) as ctx:
            read_asset(no_ext)
        self.assertEqual(ctx.exception.code, "UNSUPPORTED_FORMAT")

        # 空文件
        for ext in (".pcd", ".stl", ".ply", ".glb", ".png"):
            p = self.tmp_dir / f"empty{ext}"
            p.write_bytes(b"")
            with self.assertRaises(SceneError) as ctx:
                read_asset(p)
            self.assertEqual(ctx.exception.code, "EMPTY_FILE")

        # 截断与异常坐标
        nan_pcd = self.tmp_dir / "all_nan.pcd"
        _write_ascii_pcd(nan_pcd, [(float("nan"), 0, 0), (float("inf"), 1, 0)])
        with self.assertRaises(SceneError) as ctx:
            read_asset(nan_pcd)
        self.assertEqual(ctx.exception.code, "NON_FINITE_COORDS")

        nan_ply = self.tmp_dir / "nan.ply"
        _write_ply(nan_ply, nan_vertex=True)
        with self.assertRaises(SceneError) as ctx:
            read_asset(nan_ply)
        self.assertEqual(ctx.exception.code, "NON_FINITE_COORDS")

        pure_ply = self.tmp_dir / "pure.ply"
        _write_ply(pure_ply, with_face=False)
        with self.assertRaises(SceneError) as ctx:
            read_asset(pure_ply)
        self.assertEqual(ctx.exception.code, "UNSUPPORTED_PLY_POINTCLOUD")

        nan_glb = self.tmp_dir / "nan.glb"
        nan_glb.write_bytes(_build_glb_bytes(nan_vertex=True))
        with self.assertRaises(SceneError) as ctx:
            read_asset(nan_glb)
        self.assertEqual(ctx.exception.code, "NON_FINITE_COORDS")

        trunc_stl = self.tmp_dir / "trunc.stl"
        trunc_stl.write_bytes(b"\x00" * 80 + struct.pack("<I", 2) + b"\x00" * 10)
        with self.assertRaises(SceneError) as ctx:
            read_asset(trunc_stl)
        self.assertEqual(ctx.exception.code, "TRUNCATED_FILE")

    def test_05_optional_dependencies_open3d_and_pillow_fallback(self):
        comp_pcd = self.tmp_dir / "压缩中文.pcd"
        comp_pcd.write_bytes(
            b"VERSION 0.7\nFIELDS x y z intensity\nSIZE 4 4 4 4\nTYPE F F F F\nCOUNT 1 1 1 1\n"
            b"WIDTH 2\nHEIGHT 1\nPOINTS 2\nDATA binary_compressed\n\x01\x02\x03\x04"
        )

        # 显式禁用 Open3D
        with self.assertRaises(SceneError) as ctx:
            read_asset(comp_pcd, ReadOptions(allow_open3d=False))
        self.assertEqual(ctx.exception.code, "MISSING_DEPENDENCY")

        # 模拟未安装 Open3D（通过旧路径 scene_assets.importlib.import_module patch）
        real_import = importlib.import_module

        def no_open3d(name, *args, **kwargs):
            if name == "open3d":
                raise ImportError("no open3d")
            return real_import(name, *args, **kwargs)

        with mock.patch(
            "qfluentwidgets.components.vispy.scene_assets.importlib.import_module",
            side_effect=no_open3d,
        ):
            with self.assertRaises(SceneError) as ctx:
                read_asset(comp_pcd)
            self.assertEqual(ctx.exception.code, "MISSING_DEPENDENCY")
            self.assertIn("open3d", ctx.exception.hint.lower())

        # 模拟 Open3D 存在且验证 ASCII 临时路径清理 + intensity 警告
        seen_paths = []

        class FakePcd:
            points = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], dtype=np.float32)
            colors = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)

            def has_colors(self):
                return True

        def fake_read_pc(load_path):
            seen_paths.append(load_path)
            # 非 ASCII 路径必须转为纯 ASCII 临时路径
            assert all(ord(c) < 128 for c in load_path)
            assert os.path.exists(load_path)
            return FakePcd()

        fake_o3d = types.SimpleNamespace(io=types.SimpleNamespace(read_point_cloud=fake_read_pc))

        def with_fake_o3d(name, *args, **kwargs):
            if name == "open3d":
                return fake_o3d
            return real_import(name, *args, **kwargs)

        with mock.patch(
            "qfluentwidgets.components.vispy.scene_assets.importlib.import_module",
            side_effect=with_fake_o3d,
        ):
            asset = read_asset(comp_pcd)
        self.assertEqual(asset.payload.point_count, 2)
        self.assertTrue(any("intensity" in w for w in asset.warnings))
        self.assertEqual(len(seen_paths), 1)
        self.assertFalse(os.path.exists(seen_paths[0]))

        # 共用图片解码器在 Pillow 缺失时回退 QImage，且保持 flip_v 语义
        png_bytes = _make_striped_image_bytes("PNG", 8, 4, alpha=True)

        def no_pillow(name, *args, **kwargs):
            if name.startswith("PIL"):
                raise ImportError("no pillow")
            return real_import(name, *args, **kwargs)

        with mock.patch(
            "qfluentwidgets.components.vispy.scene_assets.importlib.import_module",
            side_effect=no_pillow,
        ):
            rgba_raw, has_alpha = _decode_image_bytes(png_bytes, flip_v=False)
            rgba_flip, _ = _decode_image_bytes(png_bytes, flip_v=True)
        self.assertTrue(has_alpha)
        self.assertEqual(int(rgba_raw[0, 0, 0]), 255)
        self.assertEqual(int(rgba_raw[0, 0, 3]), 128)
        self.assertEqual(int(rgba_flip[0, 0, 2]), 255)
        self.assertEqual(int(rgba_flip[-1, 0, 0]), 255)
        self.assertEqual(int(rgba_flip[-1, 0, 3]), 128)

    def test_06_custom_reader_registration_and_duplicate_errors(self):
        # 独立注册表：测试重复键、重复扩展名、replace、异常翻译
        reg = create_default_registry()
        xyz_path = self.tmp_dir / "自定义.xyz"
        xyz_path.write_text("0 0 0\n1 2 3\n", encoding="utf-8")

        def read_xyz(path: Path, opts: ReadOptions) -> SceneAsset:
            pts = np.loadtxt(path, dtype=np.float32) * opts.normalized_scale()
            payload = PointCloudData(xyz=pts)
            return SceneAsset(
                asset_format="xyz",
                source=str(path),
                name=path.name,
                payload=payload,
                scale_applied=opts.normalized_scale(),
            )

        reg.register("xyz", [".xyz", ".pts"], read_xyz, description="测试 XYZ 读取器")
        self.assertTrue(reg.has_format("xyz"))
        asset = reg.read(xyz_path, ReadOptions(scale=2.0))
        self.assertEqual(asset.asset_format, "xyz")
        np.testing.assert_allclose(asset.payload.xyz[1], [2.0, 4.0, 6.0], atol=1e-5)

        # 重复格式键 / 重复扩展名必须显式报错
        with self.assertRaises(ValueError):
            reg.register("xyz", [".xyz2"], read_xyz)
        with self.assertRaises(ValueError):
            reg.register("other", [".xyz"], read_xyz)
        with self.assertRaises(ValueError):
            reg.register(AssetFormat.STL, [".stl2"], read_xyz)
        with self.assertRaises(TypeError):
            reg.register("bad", [".bad"], "not_callable")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            reg.register("empty_sfx", [], read_xyz)

        # OSError 错误翻译为 SceneError(IO_ERROR)
        def os_fail_reader(path: Path, opts: ReadOptions) -> SceneAsset:
            raise OSError("disk read failed")

        reg.register("failfmt", [".fail"], os_fail_reader)
        fail_file = self.tmp_dir / "x.fail"
        fail_file.write_bytes(b"x")
        with self.assertRaises(SceneError) as ctx:
            reg.read(fail_file)
        self.assertEqual(ctx.exception.code, "IO_ERROR")

        # format_hint 支持自定义格式字符串
        mismatch = self.tmp_dir / "xyz_as_txt.txt"
        mismatch.write_text("0 0 0\n4 5 6\n", encoding="utf-8")
        a_hint = reg.read(mismatch, ReadOptions(format_hint="xyz"))
        self.assertEqual(a_hint.asset_format, "xyz")
        self.assertEqual(a_hint.payload.point_count, 2)

        # 在全局注册表临时注册并直接配合 VispySceneView（不改 scene_view.py）
        from qfluentwidgets.components.vispy.scene_view import VispySceneView

        register_reader("xyz_test", [".xyzt"], read_xyz)
        try:
            xyzt = self.tmp_dir / "集成.xyzt"
            xyzt.write_text("0 0 0\n1 1 1\n", encoding="utf-8")
            loaded = read_asset(xyzt)
            self.assertEqual(loaded.payload.point_count, 2)
            with mock.patch("qfluentwidgets.components.vispy.scene_view.VISPY_AVAILABLE", False):
                view = VispySceneView()
                try:
                    lid = view.add_asset(loaded)
                    self.assertIsNotNone(view.get_layer(lid))
                finally:
                    view.shutdown()
        finally:
            self.assertTrue(unregister_reader("xyz_test"))

        with self.assertRaises(SceneError) as ctx:
            read_asset(self.tmp_dir / "gone.xyzt")
        self.assertIn(ctx.exception.code, ("FILE_NOT_FOUND", "UNSUPPORTED_FORMAT"))
        self.assertFalse(default_registry.has_format("xyz_test"))

    def test_07_legacy_scene_assets_patch_points(self):
        stl_path = self.tmp_dir / "patch.stl"
        _write_ascii_stl(stl_path)

        sentinel = SceneAsset(
            asset_format=AssetFormat.STL,
            source=str(stl_path),
            name="patched",
            payload=MeshData(
                submeshes=[
                    SubMeshData(
                        name="p",
                        vertices=np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float32),
                        faces=np.array([[0, 1, 2]], dtype=np.int32),
                    )
                ]
            ),
        )
        with mock.patch.object(scene_assets_mod, "_read_stl", return_value=sentinel) as m_stl:
            res = scene_assets_mod.read_asset(stl_path)
            self.assertIs(res, sentinel)
            m_stl.assert_called_once()

        # 退出 patch 后立即恢复默认实现
        restored = scene_assets_mod.read_asset(stl_path)
        self.assertNotEqual(restored.name, "patched")

        # patch detect_asset_format 也能生效
        with mock.patch.object(
            scene_assets_mod, "detect_asset_format", return_value=AssetFormat.STL
        ) as m_det:
            res2 = scene_assets_mod.read_asset(stl_path)
            self.assertEqual(res2.asset_format, AssetFormat.STL)
            m_det.assert_called_once()

        # 常用私有函数保留
        for priv in (
            "_read_gltf_accessor",
            "_parse_pcd_header",
            "_parse_ply_header",
            "_is_binary_stl",
            "_decode_image_bytes",
            "_qimage_to_rgba_array",
            "_open3d_temp_path",
            "_FORMAT_BY_SUFFIX",
        ):
            self.assertTrue(hasattr(scene_assets_mod, priv), f"缺少兼容私有符号 {priv}")

    def test_08_m15_chunking_extension_reserved(self):
        # M15 已接入未压缩二进制 PCD 分块读取器；其余四类内置读取器默认仍为完整读取（chunk_reader=None）
        self.assertTrue(supports_chunked_read(AssetFormat.PCD))
        for fmt in (
            AssetFormat.STL,
            AssetFormat.IMAGE,
            AssetFormat.PLY,
            AssetFormat.GLB,
        ):
            self.assertFalse(supports_chunked_read(fmt))

        # 通过 M12 默认注册表的 chunk_reader 读取二进制 PCD，输出应与 read_asset() 一致且不改变默认完整读取语义
        pcd_bin = self.tmp_dir / "分块验证.pcd"
        pts = [(float(i), float(i) * 0.5, float(i) * 0.25) for i in range(12)]
        _write_binary_pcd(pcd_bin, pts)
        full_asset = read_asset(pcd_bin, ReadOptions(sample_step=2))
        chunk_reader = default_registry.get_chunk_reader(AssetFormat.PCD)
        self.assertIsNotNone(chunk_reader)
        asset_chunks = list(chunk_reader(pcd_bin, ReadOptions(sample_step=2), chunk_points=5, job_id="j_m12", generation=3, layer_id="l_m12"))
        self.assertGreaterEqual(len(asset_chunks), 2)
        self.assertTrue(all(isinstance(c, AssetChunk) for c in asset_chunks))
        self.assertEqual(asset_chunks[0].task_id, "j_m12")
        self.assertEqual(asset_chunks[0].generation, 3)
        self.assertEqual(asset_chunks[0].layer_id, "l_m12")
        cat_xyz = np.vstack([c.payload.xyz for c in asset_chunks])
        np.testing.assert_array_equal(cat_xyz, full_asset.payload.xyz)
        self.assertIsInstance(full_asset, SceneAsset)
        self.assertEqual(full_asset.payload.point_count, 6)

        chunk = AssetChunk(
            task_id="job_1",
            generation=2,
            layer_id="layer_1",
            chunk_index=0,
            raw_index_range=(0, 100),
            payload=np.zeros((100, 3), dtype=np.float32),
            nbytes=1200,
            ownership="exclusive",
        )
        self.assertEqual(chunk.raw_index_range, (0, 100))
        self.assertEqual(chunk.ownership, "exclusive")

        # 可选注册 chunk_reader 不影响普通 read()
        reg = AssetRegistry()
        called = []

        def dummy_reader(path: Path, opts: ReadOptions) -> SceneAsset:
            return SceneAsset(
                asset_format="chunked_demo",
                source=str(path),
                name=path.name,
                payload=PointCloudData(xyz=np.zeros((1, 3), dtype=np.float32)),
            )

        def dummy_chunk_reader(path: Path, opts: ReadOptions):
            called.append(path)
            return [chunk]

        reg.register("chunked_demo", [".cdemo"], dummy_reader, chunk_reader=dummy_chunk_reader)
        self.assertTrue(reg.supports_chunked("chunked_demo"))
        self.assertIs(reg.get_chunk_reader("chunked_demo"), dummy_chunk_reader)
        demo_file = self.tmp_dir / "a.cdemo"
        demo_file.write_bytes(b"demo")
        self.assertEqual(reg.read(demo_file).asset_format, "chunked_demo")
        self.assertEqual(called, [])

    def test_09_registry_concurrent_read_smoke(self):
        stl_path = self.tmp_dir / "concurrent.stl"
        _write_ascii_stl(stl_path)
        pcd_path = self.tmp_dir / "concurrent.pcd"
        _write_ascii_pcd(pcd_path, [(0, 0, 0), (1, 1, 1)])

        def load_one(p: Path):
            return read_asset(p).payload

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(load_one, [stl_path, pcd_path] * 6))
        self.assertEqual(len(results), 12)


if __name__ == "__main__":
    unittest.main()
