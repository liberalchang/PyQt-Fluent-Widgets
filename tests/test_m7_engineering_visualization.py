# coding:utf-8
"""
M7 engineering visualization regression tests (offscreen, stdlib unittest).

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m7_engineering_visualization.py -v
"""

import contextlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import QBuffer, QCoreApplication, QEvent, QIODevice, QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import qfluentwidgets as q
from qfluentwidgets import (
    AssetFormat,
    AxisIndicator,
    AxisUp,
    CameraState,
    ColorMode,
    DensityMode,
    ImagePlaneData,
    LayerPanel,
    LayerStatus,
    LayerTransform,
    MeasureTool,
    MeshData,
    PointCloudData,
    ReadOptions,
    ScaleBar,
    SceneAsset,
    SceneError,
    Theme,
    ViewCube,
    VispySceneView,
    VispyWidget3D,
    read_asset,
    resetDesignTokens,
    setDensity,
    setTheme,
)


def _get_app():
    return QApplication.instance() or QApplication([])


@contextlib.contextmanager
def _force_no_vispy():
    """Force degraded fallback mode regardless of whether vispy is installed in .venv."""
    with contextlib.ExitStack() as stack:
        for mod_name in (
            "qfluentwidgets.components.vispy.vispy_canvas",
            "qfluentwidgets.components.vispy.vispy_visuals",
            "qfluentwidgets.components.vispy.vispy_widget",
            "qfluentwidgets.components.vispy.scene_view",
        ):
            stack.enter_context(mock.patch(f"{mod_name}.VISPY_AVAILABLE", False))
        yield


def _flush_events(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


def _wait_until(predicate, timeout_s: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        _flush_events(10)
        if predicate():
            return True
    return predicate()


def _make_test_image_bytes(fmt: str = "PNG", width: int = 40, height: int = 20, alpha: bool = True) -> bytes:
    img = QImage(width, height, QImage.Format_RGBA8888 if alpha else QImage.Format_RGB32)
    img.fill(QColor(20, 120, 210, 128 if alpha else 255))
    painter = QPainter(img)
    painter.fillRect(0, 0, width // 2, height, QColor(240, 80, 60, 255))
    painter.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    assert img.save(buf, fmt)
    return bytes(buf.data())


def _write_ascii_pcd(path: Path, points, *, packed_rgb=True, intensity=True, extra_header=""):
    lines = [
        "VERSION 0.7",
        "FIELDS x y z" + (" rgb" if packed_rgb else "") + (" intensity" if intensity else ""),
        "SIZE 4 4 4" + (" 4" if packed_rgb else "") + (" 4" if intensity else ""),
        "TYPE F F F" + (" F" if packed_rgb else "") + (" F" if intensity else ""),
        "COUNT 1 1 1" + (" 1" if packed_rgb else "") + (" 1" if intensity else ""),
        f"WIDTH {len(points)}",
        "HEIGHT 1",
        f"POINTS {len(points)}",
    ]
    if extra_header:
        lines.append(extra_header)
    lines.append("DATA ascii")
    for idx, (x, y, z) in enumerate(points):
        row = f"{x} {y} {z}"
        if packed_rgb:
            packed = (255 << 16) | (128 << 8) | (idx * 20 % 256)
            fval = struct.unpack("<f", struct.pack("<I", packed))[0]
            row += f" {fval:.8e}"
        if intensity:
            row += f" {float(idx) * 0.5}"
        lines.append(row)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_binary_pcd(path: Path, points, *, separate_rgb=False):
    fields = "x y z r g b intensity" if separate_rgb else "x y z rgb intensity"
    sizes = "4 4 4 1 1 1 4" if separate_rgb else "4 4 4 4 4"
    types = "F F F U U U F" if separate_rgb else "F F F F F"
    counts = "1 1 1 1 1 1 1" if separate_rgb else "1 1 1 1 1"
    header = (
        f"VERSION 0.7\nFIELDS {fields}\nSIZE {sizes}\nTYPE {types}\nCOUNT {counts}\n"
        f"WIDTH {len(points)}\nHEIGHT 1\nPOINTS {len(points)}\nDATA binary\n"
    ).encode("ascii")
    payload = bytearray()
    for i, (x, y, z) in enumerate(points):
        if separate_rgb:
            payload.extend(struct.pack("<fffBBBf", x, y, z, 200, 100, 50, float(i)))
        else:
            packed = (50 << 16) | (150 << 8) | 250
            fval = struct.unpack("<f", struct.pack("<I", packed))[0]
            payload.extend(struct.pack("<fffff", x, y, z, fval, float(i)))
    path.write_bytes(header + bytes(payload))


def _write_binary_stl(path: Path, header_prefix: bytes = b"BinSTL"):
    hdr = bytearray(80)
    hdr[: len(header_prefix)] = header_prefix
    tris = [
        ((0, 0, 1), (0, 0, 0), (1, 0, 0), (0, 1, 0)),
        ((0, 0, 1), (1, 0, 0), (1, 1, 0), (0, 1, 0)),
    ]
    buf = hdr + struct.pack("<I", len(tris))
    for n, v0, v1, v2 in tris:
        buf += struct.pack("<12fH", *n, *v0, *v1, *v2, 0)
    path.write_bytes(bytes(buf))


def _write_ascii_stl(path: Path):
    text = """solid tri
  facet normal 0 0 1
    outer loop
      vertex 0 0 0
      vertex 2 0 0
      vertex 0 3 0
    endloop
  endfacet
endsolid tri
"""
    path.write_text(text, encoding="utf-8")


def _write_ply_mesh(path: Path, fmt: str = "ascii", with_colors: bool = True, faces=None):
    verts = [
        (0.0, 0.0, 0.0, 255, 0, 0),
        (1.0, 0.0, 0.0, 0, 255, 0),
        (0.0, 1.0, 0.0, 0, 0, 255),
        (0.0, 0.0, 2.0, 255, 255, 0),
    ]
    if faces is None:
        faces = [(0, 1, 2), (0, 1, 3)]
    hdr_lines = [
        "ply",
        f"format {fmt} 1.0",
        f"element vertex {len(verts)}",
        "property float x",
        "property float y",
        "property float z",
    ]
    if with_colors:
        hdr_lines += [
            "property uchar red",
            "property uchar green",
            "property uchar blue",
        ]
    if len(faces) > 0:
        hdr_lines += [
            f"element face {len(faces)}",
            "property list uchar int vertex_indices",
        ]
    hdr_lines.append("end_header")
    hdr = ("\n".join(hdr_lines) + "\n").encode("ascii")

    if fmt == "ascii":
        body = []
        for vx, vy, vz, r, g, b in verts:
            body.append(f"{vx} {vy} {vz} {r} {g} {b}" if with_colors else f"{vx} {vy} {vz}")
        for f in faces:
            body.append(f"{len(f)} " + " ".join(str(i) for i in f))
        path.write_bytes(hdr + ("\n".join(body) + "\n").encode("ascii"))
    else:
        endian = "<" if fmt == "binary_little_endian" else ">"
        buf = bytearray()
        for vx, vy, vz, r, g, b in verts:
            if with_colors:
                buf.extend(struct.pack(f"{endian}fffBBB", vx, vy, vz, r, g, b))
            else:
                buf.extend(struct.pack(f"{endian}fff", vx, vy, vz))
        for f in faces:
            buf.extend(struct.pack(f"{endian}B", len(f)))
            for idx in f:
                buf.extend(struct.pack(f"{endian}i", idx))
        path.write_bytes(hdr + bytes(buf))


def _build_glb_bytes(
    *,
    include_texture: bool = True,
    include_non_tri: bool = False,
    external_uri: bool = False,
    cyclic_nodes: bool = False,
    include_uv: bool = True,
) -> bytes:
    pos = np.array([[0, 0, 0], [1, 0, 0], [0, 2, 0]], dtype=np.float32)  # +Y is 2
    uv = np.array([[0, 0], [1, 0], [0, 1]], dtype=np.float32)
    idx = np.array([0, 1, 2], dtype=np.uint16)
    tex = _make_test_image_bytes("PNG", 16, 16, alpha=True)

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

    # Rotate child +90 deg around Z via quaternion or translate via matrix
    root_mat = [
        1, 0, 0, 0,
        0, 1, 0, 0,
        0, 0, 1, 0,
        5, 0, 0, 1,  # column-major translation (5, 0, 0)
    ]

    nodes = [
        {"name": "Parent", "matrix": root_mat, "children": [1, 2]},
        {"name": "OpaqueTri", "mesh": 0, "translation": [0, 1, 0]},
        {"name": "GlassTri", "mesh": 1, "rotation": [0, 0, 0, 1], "scale": [1, 1, 1]},
    ]
    if cyclic_nodes:
        nodes[1]["children"] = [0]

    prims0 = [{"attributes": {"POSITION": 0}, "indices": 2, "material": 0}]
    if include_non_tri:
        prims0.append({"mode": 1, "attributes": {"POSITION": 0}})  # LINES -> skipped

    attrs1 = {"POSITION": 0}
    if include_uv:
        attrs1["TEXCOORD_0"] = 1
    prims1 = [{"attributes": attrs1, "indices": 2, "material": 1}]

    materials = [
        {"name": "SolidMat", "pbrMetallicRoughness": {"baseColorFactor": [0.25, 0.5, 0.8, 1.0]}},
        {"name": "GlassTex", "alphaMode": "BLEND", "pbrMetallicRoughness": {"baseColorFactor": [1.0, 1.0, 1.0, 0.5]}},
    ]
    textures = []
    images = []
    if include_texture:
        materials[1]["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}
        textures.append({"source": 0})
        if external_uri:
            images.append({"uri": "external_missing.png"})
        else:
            images.append({"bufferView": 3, "mimeType": "image/png"})

    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": nodes,
        "meshes": [{"primitives": prims0}, {"primitives": prims1}],
        "materials": materials,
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
        "animations": [{"channels": [], "samplers": []}],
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


class TestM7EngineeringVisualization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        self._tmp = tempfile.TemporaryDirectory(prefix="qfw_m7_test_")
        self.tmp_dir = Path(self._tmp.name)
        _flush_events()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        self._tmp.cleanup()
        _flush_events()

    # ------------------------------------------------------------------
    # 1. Exports & base import isolation
    # ------------------------------------------------------------------
    def test_01_public_exports_and_import_without_numpy_or_vispy(self):
        expected = (
            "VispySceneView",
            "LayerPanel",
            "AxisIndicator",
            "ViewCube",
            "ScaleBar",
            "MeasureTool",
            "read_asset",
            "ReadOptions",
            "LayerTransform",
            "ColorMode",
            "AssetFormat",
            "SceneError",
        )
        for name in expected:
            self.assertTrue(hasattr(q, name), f"Missing top-level export: {name}")
            self.assertIn(name, q.__all__, f"Missing from __all__: {name}")

        # Without NumPy/Vispy, base package still imports cleanly and omits vispy exports
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        code = (
            "import sys, importlib.abc\n"
            "class Block(importlib.abc.MetaPathFinder):\n"
            "    def find_spec(self, name, path, target=None):\n"
            "        if name.split('.')[0] in ('numpy', 'vispy', 'open3d', 'PIL'):\n"
            "            raise ModuleNotFoundError(name)\n"
            "        return None\n"
            "sys.meta_path.insert(0, Block())\n"
            f"sys.path.insert(0, {REPO_ROOT!r})\n"
            "import qfluentwidgets as q\n"
            "assert 'VispySceneView' not in q.__all__\n"
            "assert 'LayerPanel' not in q.__all__\n"
            "from qfluentwidgets import PushButton\n"
            "assert PushButton is not None\n"
            "print('OK')\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        self.assertIn("OK", proc.stdout)

    # ------------------------------------------------------------------
    # 2. Reader tests: PCD / STL / PLY / GLB / IMAGE
    # ------------------------------------------------------------------
    def test_02_pcd_ascii_binary_sampling_and_errors(self):
        # ASCII with packed RGB, intensity, step sampling, and partial NaN filtering
        ascii_path = self.tmp_dir / "中文点云.pcd"
        pts = [(0, 0, 0), (1, 0, 0), (2, 1, 0), (float("nan"), 0, 0), (4, 2, 1), (5, 3, 2)]
        _write_ascii_pcd(ascii_path, pts, packed_rgb=True, intensity=True)

        asset = read_asset(ascii_path, ReadOptions(sample_step=2))
        self.assertEqual(asset.asset_format, AssetFormat.PCD)
        self.assertIsInstance(asset.payload, PointCloudData)
        self.assertEqual(asset.payload.raw_point_count, 6)
        self.assertEqual(asset.payload.point_count, 3)  # 5 finite points [::2] -> 3
        self.assertEqual(asset.payload.sample_step, 2)
        self.assertIsNotNone(asset.payload.rgb)
        self.assertIsNotNone(asset.payload.intensity)
        self.assertTrue(any("非有限" in w for w in asset.warnings))
        self.assertIsNone(asset.unit_hint)

        # Binary with separate R/G/B and max_points budget
        bin_path = self.tmp_dir / "bin_sep_rgb.pcd"
        bin_pts = [(float(i), 0.0, float(i) * 0.1) for i in range(10)]
        _write_binary_pcd(bin_path, bin_pts, separate_rgb=True)
        bin_asset = read_asset(bin_path, ReadOptions(max_points=4))
        self.assertEqual(bin_asset.payload.raw_point_count, 10)
        self.assertLessEqual(bin_asset.payload.point_count, 4)
        self.assertGreaterEqual(bin_asset.payload.sample_step, 3)
        np.testing.assert_allclose(bin_asset.payload.rgb[0], [200 / 255.0, 100 / 255.0, 50 / 255.0], atol=1e-3)

        # binary_compressed without Open3D -> explicit SceneError hint
        comp_path = self.tmp_dir / "comp.pcd"
        comp_path.write_bytes(
            b"VERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nCOUNT 1 1 1\n"
            b"WIDTH 2\nHEIGHT 1\nPOINTS 2\nDATA binary_compressed\n\x01\x02\x03\x04"
        )
        with mock.patch("importlib.import_module", side_effect=ImportError("no open3d")):
            with self.assertRaises(SceneError) as ctx:
                read_asset(comp_path)
            self.assertEqual(ctx.exception.code, "MISSING_DEPENDENCY")
            self.assertIn("open3d", ctx.exception.hint.lower())

        # Empty, truncated, missing xyz, all-NaN
        empty = self.tmp_dir / "empty.pcd"
        empty.write_bytes(b"")
        with self.assertRaises(SceneError):
            read_asset(empty)

        trunc = self.tmp_dir / "trunc.pcd"
        trunc.write_bytes(
            b"VERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nCOUNT 1 1 1\n"
            b"WIDTH 4\nHEIGHT 1\nPOINTS 4\nDATA binary\n\x00\x00\x00\x00"
        )
        with self.assertRaises(SceneError) as ctx:
            read_asset(trunc)
        self.assertEqual(ctx.exception.code, "TRUNCATED_FILE")

        no_xyz = self.tmp_dir / "noxyz.pcd"
        no_xyz.write_text("FIELDS a b\nSIZE 4 4\nTYPE F F\nCOUNT 1 1\nPOINTS 1\nDATA ascii\n1 2\n")
        with self.assertRaises(SceneError):
            read_asset(no_xyz)

    def test_03_stl_ascii_binary_and_errors(self):
        # Binary STL starting with "solid" must still be parsed as binary!
        bin_path = self.tmp_dir / "part_mm.stl"
        _write_binary_stl(bin_path, header_prefix=b"solid binary_tricky")
        asset = read_asset(bin_path)
        self.assertEqual(asset.asset_format, AssetFormat.STL)
        self.assertEqual(asset.metadata["encoding"], "binary")
        self.assertEqual(asset.payload.face_count, 2)
        self.assertIsNone(asset.unit_hint)  # Must NOT guess mm from filename!
        self.assertEqual(asset.scale_applied, 1.0)

        # ASCII STL with explicit scale
        ascii_path = self.tmp_dir / "模型.stl"
        _write_ascii_stl(ascii_path)
        a_asset = read_asset(ascii_path, ReadOptions(scale=0.5))
        self.assertEqual(a_asset.metadata["encoding"], "ascii")
        self.assertEqual(a_asset.payload.face_count, 1)
        np.testing.assert_allclose(a_asset.local_bounds, [[0.0, 0.0, 0.0], [1.0, 1.5, 0.0]], atol=1e-5)

        # Empty, zero-tri, truncated
        empty = self.tmp_dir / "e.stl"
        empty.write_bytes(b"")
        with self.assertRaises(SceneError):
            read_asset(empty)

        zero_tri = self.tmp_dir / "z.stl"
        zero_tri.write_bytes(b"\x00" * 80 + struct.pack("<I", 0))
        with self.assertRaises(SceneError):
            read_asset(zero_tri)

        trunc = self.tmp_dir / "t.stl"
        trunc.write_bytes(b"\x00" * 80 + struct.pack("<I", 5) + b"\x00" * 10)
        with self.assertRaises(SceneError) as ctx:
            read_asset(trunc)
        self.assertEqual(ctx.exception.code, "TRUNCATED_FILE")

    def test_04_ply_mesh_vertex_colors_and_pure_pointcloud_rejected(self):
        for fmt in ("ascii", "binary_little_endian", "binary_big_endian"):
            p = self.tmp_dir / f"colored_{fmt}.ply"
            _write_ply_mesh(p, fmt=fmt, with_colors=True)
            asset = read_asset(p)
            self.assertEqual(asset.asset_format, AssetFormat.PLY)
            self.assertEqual(asset.payload.face_count, 2)
            self.assertTrue(asset.payload.has_vertex_colors)
            vc = asset.payload.vertex_colors
            np.testing.assert_allclose(vc[0], [1.0, 0.0, 0.0, 1.0], atol=1e-4)

        # Pure point cloud PLY -> explicit error, NEVER blank success!
        pc_ply = self.tmp_dir / "pure_points.ply"
        _write_ply_mesh(pc_ply, fmt="ascii", with_colors=True, faces=[])
        with self.assertRaises(SceneError) as ctx:
            read_asset(pc_ply)
        self.assertEqual(ctx.exception.code, "UNSUPPORTED_PLY_POINTCLOUD")
        self.assertIn("点云", ctx.exception.reason)

        # Out-of-range face index
        bad_idx = self.tmp_dir / "bad_idx.ply"
        _write_ply_mesh(bad_idx, fmt="ascii", faces=[(0, 1, 99)])
        with self.assertRaises(SceneError) as ctx:
            read_asset(bad_idx)
        self.assertEqual(ctx.exception.code, "INVALID_FACE_INDEX")

    def test_05_glb_hierarchy_materials_textures_axes_and_warnings(self):
        glb_path = self.tmp_dir / "场景模型.glb"
        glb_path.write_bytes(_build_glb_bytes(include_texture=True, include_non_tri=True))

        # Keep source Y-up by default
        asset_yup = read_asset(glb_path)
        self.assertEqual(asset_yup.asset_format, AssetFormat.GLB)
        self.assertEqual(asset_yup.source_up, AxisUp.Y_UP.value)
        self.assertEqual(asset_yup.current_up, AxisUp.Y_UP.value)
        self.assertFalse(asset_yup.axis_converted)
        self.assertEqual(len(asset_yup.payload.submeshes), 2)
        self.assertTrue(asset_yup.payload.has_textures)
        self.assertTrue(any(sm.translucent for sm in asset_yup.payload.submeshes))
        self.assertTrue(any("非三角形" in w for w in asset_yup.warnings))
        self.assertTrue(any("动画" in w for w in asset_yup.warnings))
        # Parent translation (5,0,0) + OpaqueTri translation (0,1,0) + vertex (0,2,0) -> (5,3,0)
        np.testing.assert_allclose(asset_yup.payload.submeshes[0].vertices[2], [5.0, 3.0, 0.0], atol=1e-4)

        # Convert Y-up -> Z-up once in reader
        asset_zup = read_asset(glb_path, ReadOptions(target_up="z_up"))
        self.assertEqual(asset_zup.current_up, AxisUp.Z_UP.value)
        self.assertTrue(asset_zup.axis_converted)
        # (5, 3, 0) rotated +90 deg around X -> (5, 0, 3)
        np.testing.assert_allclose(asset_zup.payload.submeshes[0].vertices[2], [5.0, 0.0, 3.0], atol=1e-4)

        # Fallback to QImage when Pillow is absent
        real_import = __import__("importlib").import_module

        def fake_import(name, *args, **kwargs):
            if name.startswith("PIL"):
                raise ImportError("no pillow")
            return real_import(name, *args, **kwargs)

        with mock.patch("qfluentwidgets.components.vispy.scene_assets.importlib.import_module", side_effect=fake_import):
            asset_no_pil = read_asset(glb_path)
            self.assertTrue(asset_no_pil.payload.has_textures)

        # External URI & missing UV warnings
        ext_path = self.tmp_dir / "ext.glb"
        ext_path.write_bytes(_build_glb_bytes(include_texture=True, external_uri=True))
        ext_asset = read_asset(ext_path)
        self.assertTrue(any("外链" in w for w in ext_asset.warnings))

        no_uv_path = self.tmp_dir / "nouv.glb"
        no_uv_path.write_bytes(_build_glb_bytes(include_texture=True, include_uv=False))
        no_uv_asset = read_asset(no_uv_path)
        self.assertTrue(any("TEXCOORD_0" in w for w in no_uv_asset.warnings))

        # Cyclic node guard
        cyc_path = self.tmp_dir / "cyc.glb"
        cyc_path.write_bytes(_build_glb_bytes(cyclic_nodes=True))
        with self.assertRaises(SceneError):
            read_asset(cyc_path)

        # Invalid magic / truncated
        bad_glb = self.tmp_dir / "bad.glb"
        bad_glb.write_bytes(b"NOPE\x02\x00\x00\x00\x20\x00\x00\x00" + b"\x00" * 20)
        with self.assertRaises(SceneError):
            read_asset(bad_glb)

    def test_06_images_formats_alpha_aspect_and_chinese_path(self):
        for ext, fmt, has_alpha in (
            (".png", "PNG", True),
            (".jpg", "JPEG", False),
            (".jpeg", "JPEG", False),
            (".bmp", "BMP", False),
        ):
            p = self.tmp_dir / f"参考图片_{ext[1:]}{ext}"
            p.write_bytes(_make_test_image_bytes(fmt, 80, 40, alpha=has_alpha))
            asset = read_asset(p, ReadOptions(image_plane_scale=0.1, image_plane="xz"))
            self.assertEqual(asset.asset_format, AssetFormat.IMAGE)
            self.assertIsInstance(asset.payload, ImagePlaneData)
            self.assertEqual(asset.payload.width, 80)
            self.assertEqual(asset.payload.height, 40)
            self.assertEqual(asset.payload.has_alpha, has_alpha)
            # Aspect ratio 80:40 -> width 8.0, height 4.0 on XZ plane
            np.testing.assert_allclose(asset.local_bounds, [[0.0, 0.0, 0.0], [8.0, 0.0, 4.0]], atol=1e-4)

        corrupt = self.tmp_dir / "corrupt.png"
        corrupt.write_bytes(b"not a real png")
        with self.assertRaises(SceneError):
            read_asset(corrupt)

    # ------------------------------------------------------------------
    # 3. VispySceneView: layers, transforms, no double-rotate, color reset, async lifecycle
    # ------------------------------------------------------------------
    def test_07_scene_view_layers_transform_axis_and_material_reset(self):
        with _force_no_vispy():
            self._run_test_07_degraded()

    def _run_test_07_degraded(self):
        view = VispySceneView(target_up="z_up")
        try:
            self.assertIsInstance(view, VispyWidget3D)
            self.assertTrue(view.is_degraded)  # current .venv has no vispy
            self.assertEqual(view.render_backend, "fallback")

            # Same GLB loaded twice: once pre-converted, once unconverted -> MUST produce identical world coords!
            glb_path = self.tmp_dir / "dup.glb"
            glb_path.write_bytes(_build_glb_bytes())
            a_yup = read_asset(glb_path)
            a_zup = read_asset(glb_path, ReadOptions(target_up="z_up"))

            lid1 = view.add_asset(a_yup, transform=LayerTransform(position=(0, 0, 0)), name="glb_yup")
            lid2 = view.add_asset(a_zup, transform=LayerTransform(position=(0, 0, 0)), name="glb_zup")
            self.assertNotEqual(lid1, lid2)
            info1 = view.get_layer(lid1)
            info2 = view.get_layer(lid2)
            self.assertEqual(len(info1.visual_ids), 2)  # grouped multi-submesh!
            np.testing.assert_allclose(info1.world_bounds, info2.world_bounds, atol=1e-4)

            # Image plane rotated 90 deg around Z -> bounds from transformed 4 corners
            img_path = self.tmp_dir / "img.png"
            img_path.write_bytes(_make_test_image_bytes("PNG", 10, 4, alpha=True))
            img_asset = read_asset(img_path, ReadOptions(image_plane_scale=1.0, image_plane="xz"))
            img_lid = view.add_asset(
                img_asset,
                transform=LayerTransform(position=(2.0, 3.0, 1.0), rotation_deg=(0.0, 0.0, 90.0)),
            )
            img_bounds = view.get_layer_bounds(img_lid)
            # X=[0..10], Y=0, Z=[0..4] rotated +90Z -> X=0, Y=[0..10], Z=[0..4] + (2,3,1)
            np.testing.assert_allclose(img_bounds, [[2.0, 3.0, 1.0], [2.0, 13.0, 5.0]], atol=1e-4)

            # Hide GLB layers -> fit_visible fits ONLY visible image plane
            view.set_layer_visible(lid1, False)
            view.set_layer_visible(lid2, False)
            self.assertTrue(view.fit_visible())
            np.testing.assert_allclose(view.camera_state.center, [2.0, 8.0, 3.0], atol=1e-4)

            # Empty/single-point fit safety
            view.set_layer_visible(img_lid, False)
            self.assertFalse(view.fit_visible())
            pt_asset = SceneAsset(
                asset_format=AssetFormat.PCD,
                source="single",
                name="single",
                payload=PointCloudData(
                    xyz=np.array([[10.0, 20.0, 30.0]], dtype=np.float32),
                    rgb=np.array([[1.0, 0.0, 0.0]], dtype=np.float32),
                ),
            )
            pt_lid = view.add_asset(pt_asset)
            self.assertTrue(view.fit_layer(pt_lid))
            np.testing.assert_allclose(view.camera_state.center, [10.0, 20.0, 30.0], atol=1e-4)
            self.assertGreater(view.camera_state.distance, 0.0)

            # Color override does NOT mutate original colors/textures; reset_material restores exactly
            orig_rgb = pt_asset.payload.rgb.copy()
            view.set_color_mode(pt_lid, ColorMode.SOLID, color=(0.0, 1.0, 0.0, 1.0), point_size=7.0)
            self.assertEqual(view.get_layer(pt_lid).color_mode, ColorMode.SOLID)
            view.reset_material(pt_lid)
            self.assertEqual(view.get_layer(pt_lid).color_mode, ColorMode.ORIGINAL)
            np.testing.assert_allclose(pt_asset.payload.rgb, orig_rgb, atol=1e-6)

            # Remove GLB multi-submesh layer removes ALL associated visuals
            before_stats = view.get_resource_stats()
            self.assertTrue(view.remove_layer(lid1))
            after_stats = view.get_resource_stats()
            self.assertEqual(after_stats["active_visuals"], before_stats["active_visuals"] - 2)
            self.assertEqual(after_stats["released_visuals"], before_stats["released_visuals"] + 2)
            self.assertEqual(after_stats["active_textures"], before_stats["active_textures"] - 1)

            # Clear releases everything cleanly
            view.clear_scene()
            final_stats = view.get_resource_stats()
            self.assertEqual(final_stats["active_layers"], 0)
            self.assertEqual(final_stats["active_visuals"], 0)
            self.assertEqual(final_stats["active_textures"], 0)
            self.assertEqual(final_stats["active_jobs"], 0)
        finally:
            view.shutdown()

    def test_08_async_load_cancel_clear_and_partial_failure(self):
        with _force_no_vispy():
            self._run_test_08_degraded()

    def _run_test_08_degraded(self):
        view = VispySceneView()
        try:
            good_pcd = self.tmp_dir / "good.pcd"
            _write_ascii_pcd(good_pcd, [(0, 0, 0), (1, 1, 1), (2, 2, 2)])
            bad_ply = self.tmp_dir / "bad_pc.ply"
            _write_ply_mesh(bad_ply, faces=[])

            finished = []
            failed = []
            cancelled = []
            degraded = []
            view.loadFinished.connect(lambda j, l: finished.append((j, l)))
            view.loadFailed.connect(lambda j, s, r, h: failed.append((j, s, r, h)))
            view.loadCancelled.connect(lambda j, s: cancelled.append((j, s)))
            view.loadDegraded.connect(lambda j, s, r: degraded.append((j, s, r)))

            # Batch load with partial failure -> good layer survives!
            jids = view.load_files([good_pcd, bad_ply])
            self.assertEqual(len(jids), 2)
            self.assertTrue(_wait_until(lambda: len(finished) == 1 and len(failed) == 1))
            self.assertEqual(len(view.layers()), 1)
            self.assertEqual(len(degraded), 1)
            self.assertIn("点云", failed[0][2])

            # Deterministic cancel while worker is blocked -> late result MUST NOT appear
            gate = threading.Event()
            started = threading.Event()
            real_read = read_asset

            def slow_read(path, opts=None):
                started.set()
                gate.wait(timeout=2.0)
                return real_read(path, opts)

            with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=slow_read):
                cancel_jid = view.load_file(good_pcd, name="should_cancel")
                cancel_handle = view.get_load_handle(cancel_jid)
                self.assertIsNotNone(cancel_handle)
                self.assertTrue(started.wait(timeout=2.0))
                self.assertTrue(view.cancel_load(cancel_jid))
                self.assertFalse(view.cancel_load(cancel_jid))
                gate.set()
                self.assertTrue(
                    cancel_handle.wait(timeout=5.0),
                    msg=f"cancel handle timed out: {cancel_handle.snapshot()}",
                )
                self.assertTrue(view.wait_for_loads(timeout=5.0))
                self.assertEqual(view.pending_load_count(), 0)
                _flush_events(20)
                self.assertEqual(len(view.layers()), 1)  # still only first good layer!
                self.assertEqual(sum(1 for j, _ in cancelled if j == cancel_jid), 1)

            # Clear scene while job is in flight -> late result MUST NOT reappear
            gate2 = threading.Event()
            started2 = threading.Event()

            def slow_read2(path, opts=None):
                started2.set()
                gate2.wait(timeout=2.0)
                return real_read(path, opts)

            with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=slow_read2):
                stale_jid = view.load_file(good_pcd, name="should_be_stale")
                stale_handle = view.get_load_handle(stale_jid)
                self.assertIsNotNone(stale_handle)
                self.assertTrue(started2.wait(timeout=2.0))
                view.clear_scene()
                gate2.set()
                self.assertTrue(
                    stale_handle.wait(timeout=5.0),
                    msg=f"stale handle timed out: {stale_handle.snapshot()}",
                )
                self.assertTrue(view.wait_for_path(good_pcd, timeout=5.0))
                self.assertEqual(view.pending_load_count(), 0)
                _flush_events(20)
                self.assertEqual(len(view.layers()), 0)
                self.assertEqual(sum(1 for j, _ in cancelled if j == stale_jid), 1)
                # File handle must be released immediately after completion credential fires
                replaced_pcd = self.tmp_dir / "good_replaced.pcd"
                os.replace(good_pcd, replaced_pcd)
                replaced_pcd.unlink()
        finally:
            view.shutdown()
            view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 4. LayerPanel QTest interaction, themes, densities, accessibility
    # ------------------------------------------------------------------
    def test_09_layer_panel_qtest_theme_density_and_keyboard(self):
        view = VispySceneView()
        panel = LayerPanel(view)
        try:
            panel.resize(420, 480)
            panel.show()
            _flush_events()

            self.assertEqual(panel.accessibleName(), "图层面板")
            self.assertIs(panel.contentStack.currentWidget(), panel.emptyState)

            a1 = SceneAsset(
                asset_format=AssetFormat.STL,
                source="a.stl",
                name="外壳.stl",
                payload=MeshData(submeshes=[]),
                warnings=["测试警告"],
            )
            p1 = SceneAsset(
                asset_format=AssetFormat.PCD,
                source="b.pcd",
                name="点云.pcd",
                payload=PointCloudData(xyz=np.array([[0, 0, 0], [4, 0, 0]], dtype=np.float32)),
            )
            l1 = view.add_asset(a1)
            l2 = view.add_asset(p1)
            _flush_events()

            self.assertIs(panel.contentStack.currentWidget(), panel.layerList)
            self.assertEqual(panel.layerList.count(), 2)
            self.assertIn("2 个图层 · 2 个可见", panel.summaryLabel.text())

            # Toggle visibility checkbox via QTest click / state change
            row1 = panel.row_widget(l1)
            self.assertIsNotNone(row1)
            self.assertIn("外壳.stl", row1.checkBox.accessibleName())
            row1.checkBox.setChecked(False)
            _flush_events()
            self.assertFalse(view.get_layer(l1).visible)
            self.assertIn("2 个图层 · 1 个可见", panel.summaryLabel.text())

            # Move l2 up via button
            row2 = panel.row_widget(l2)
            QTest.mouseClick(row2.upButton, Qt.LeftButton)
            _flush_events()
            self.assertEqual([x.layer_id for x in view.layers()], [l2, l1])

            # Keyboard navigation: Space toggles visibility, Enter fits, Delete removes
            panel.layerList.setFocus()
            panel.layerList.setCurrentRow(0)
            _flush_events()
            QTest.keyClick(panel.layerList, Qt.Key_Space)
            _flush_events()
            self.assertFalse(view.get_layer(l2).visible)
            QTest.keyClick(panel.layerList, Qt.Key_Delete)
            _flush_events()
            self.assertIsNone(view.get_layer(l2))
            self.assertEqual(panel.layerList.count(), 1)

            # Theme & 3-tier density switching without rebuilding
            for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(mode)
                _flush_events()
            setTheme(Theme.DARK)
            _flush_events()
            dark_ss = panel.styleSheet()
            setTheme(Theme.LIGHT)
            _flush_events()
            self.assertNotEqual(dark_ss, panel.styleSheet())
            self.assertIs(panel.row_widget(l1), panel.row_widget(l1))

            # Loading / error job states appear in panel
            panel._on_load_started("job_x", "c:/data/demo.glb")
            _flush_events()
            self.assertEqual(panel.row_widget("job_x").statusBadge.text(), "加载中")
            panel._on_load_failed("job_x", "c:/data/demo.glb", "文件截断", "请重新导出")
            _flush_events()
            self.assertEqual(panel.row_widget("job_x").statusBadge.text(), "错误")
        finally:
            panel.unbind_scene()
            panel.close()
            view.shutdown()

    # ------------------------------------------------------------------
    # 5. AxisIndicator / ViewCube / ScaleBar
    # ------------------------------------------------------------------
    def test_10_overlays_sync_interaction_and_scalebar(self):
        view = VispySceneView()
        axis = AxisIndicator(view)
        cube = ViewCube(view)
        scale = ScaleBar(view, unit="m")
        try:
            for w in (axis, cube, scale):
                w.show()
                self.assertTrue(bool(w.accessibleName()))
            _flush_events()

            # ViewCube face click triggers view change and syncs AxisIndicator
            top_pt = cube.face_center("top")
            self.assertIsNotNone(top_pt)
            QTest.mouseClick(cube, Qt.LeftButton, pos=top_pt.toPoint())
            _flush_events()
            self.assertEqual(view.camera_state.view_mode, "top")
            self.assertAlmostEqual(axis.elevation, 90.0, places=2)

            # Keyboard preset switching
            QTest.keyClick(cube, Qt.Key_F)
            _flush_events()
            self.assertEqual(view.camera_state.view_mode, "front")
            self.assertAlmostEqual(axis.azimuth, 0.0, places=2)

            # ScaleBar updates world_length when distance changes
            view.set_camera_state(distance=10.0)
            _flush_events()
            len_near = scale.world_length
            view.set_camera_state(distance=200.0)
            _flush_events()
            len_far = scale.world_length
            self.assertGreater(len_far, len_near)
            self.assertTrue(scale.label_text.endswith("m"))

            # Density changes resize smoothly without errors
            setDensity(DensityMode.COMPACT)
            _flush_events()
            h_compact = cube.height()
            setDensity(DensityMode.COMFORTABLE)
            _flush_events()
            self.assertGreater(cube.height(), h_compact)
        finally:
            axis.unbind_scene()
            cube.unbind_scene()
            scale.unbind_scene()
            axis.close()
            cube.close()
            scale.close()
            view.shutdown()

    # ------------------------------------------------------------------
    # 6. MeasureTool
    # ------------------------------------------------------------------
    def test_11_measure_tool_geometry_isolation_and_cleanup(self):
        with _force_no_vispy():
            self._run_test_11_degraded()

    def _run_test_11_degraded(self):
        view = VispySceneView()
        tool = MeasureTool(view, unit="m")
        try:
            # Add a small layer to verify measurement points do NOT alter fit_visible bounds
            asset = SceneAsset(
                asset_format=AssetFormat.PCD,
                source="box",
                name="box",
                payload=PointCloudData(xyz=np.array([[0, 0, 0], [1, 1, 1]], dtype=np.float32)),
            )
            view.add_asset(asset)

            tool.set_active(True)
            self.assertTrue(tool.is_active)
            tool.add_point((0.0, 0.0, 0.0))
            tool.add_point((3.0, 4.0, 0.0))
            tool.add_point((3.0, 4.0, 12.0))

            s = tool.summary()
            self.assertEqual(s["point_count"], 3)
            self.assertEqual(s["segment_count"], 2)
            self.assertAlmostEqual(s["segments"][0].distance, 5.0, places=5)
            self.assertAlmostEqual(s["segments"][1].distance, 12.0, places=5)
            self.assertAlmostEqual(s["total_distance"], 17.0, places=5)
            self.assertEqual(s["last_delta"], (0.0, 0.0, 12.0))
            self.assertEqual(s["formatted_total"], "17.000 m")

            # fit_visible must ignore far measurement points!
            view.fit_visible()
            np.testing.assert_allclose(view.camera_state.center, [0.5, 0.5, 0.5], atol=1e-4)

            # Non-finite coordinates rejected
            with self.assertRaises(ValueError):
                tool.add_point((float("nan"), 0.0, 0.0))

            # Degraded pick_from_screen returns None safely
            self.assertIsNone(tool.pick_from_screen(100, 100))

            # Undo, clear, destroy are safe and repeatable
            self.assertTrue(tool.undo_last_point())
            self.assertAlmostEqual(tool.total_distance, 5.0, places=5)
            tool.clear()
            tool.clear()
            self.assertEqual(tool.total_distance, 0.0)
            tool.destroy()
            tool.destroy()
        finally:
            tool.destroy()
            view.shutdown()

    # ------------------------------------------------------------------
    # 7. Combined Chinese demo smoke test
    # ------------------------------------------------------------------
    def test_12_chinese_demo_loads_all_five_synthetic_formats(self):
        demo_path = Path(REPO_ROOT) / "examples" / "vispy" / "m7_scene_viewer_demo.py"
        self.assertTrue(demo_path.is_file())
        import importlib.util

        spec = importlib.util.spec_from_file_location("m7_demo", demo_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        win = mod.M7SceneViewerDemo(self.tmp_dir / "demo_samples")
        try:
            self.assertTrue(_wait_until(lambda: len(win.sceneView.layers()) == 5, timeout_s=8.0))
            fmts = {item.asset_format for item in win.sceneView.layers()}
            self.assertEqual(
                fmts,
                {AssetFormat.PCD, AssetFormat.STL, AssetFormat.PLY, AssetFormat.GLB, AssetFormat.IMAGE},
            )
            win._run_demo_measure()
            self.assertAlmostEqual(win.measureTool.total_distance, 7.0, places=4)
            win.sceneView.clear_scene()
            self.assertEqual(win.sceneView.get_resource_stats()["active_visuals"], 0)
        finally:
            win.close()

    # ------------------------------------------------------------------
    # 8. Review Round-1 Regressions (Findings 1-9)
    # ------------------------------------------------------------------
    def test_13_review_reader_defects_glb_and_ply(self):
        # 1.1 GLB without scenes -> only unreferenced root nodes traversed (no duplicate child mesh)
        tri = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype="<f4")
        blob = bytearray(tri.tobytes())
        while len(blob) % 4:
            blob.append(0)
        off_idx = len(blob)
        blob.extend(np.array([0, 1, 2], dtype="<u2").tobytes())
        gltf = {
            "asset": {"version": "2.0"},
            "nodes": [{"children": [1], "translation": [10, 0, 0]}, {"mesh": 0, "translation": [1, 0, 0]}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
            "bufferViews": [
                {"buffer": 0, "byteOffset": 0, "byteLength": 36},
                {"buffer": 0, "byteOffset": off_idx, "byteLength": 6},
            ],
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"},
            ],
            "buffers": [{"byteLength": len(blob)}],
        }
        jb = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        while len(jb) % 4:
            jb += b" "
        while len(blob) % 4:
            blob.append(0)
        total = 12 + 8 + len(jb) + 8 + len(blob)
        p_noscene = self.tmp_dir / "noscene.glb"
        p_noscene.write_bytes(
            struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<II", len(jb), 0x4E4F534A)
            + jb
            + struct.pack("<II", len(blob), 0x004E4942)
            + bytes(blob)
        )
        a_ns = read_asset(p_noscene)
        self.assertEqual(a_ns.payload.vertex_count, 3)
        self.assertEqual(a_ns.payload.face_count, 1)
        np.testing.assert_allclose(a_ns.local_bounds, [[11.0, 0.0, 0.0], [12.0, 1.0, 0.0]], atol=1e-4)
        # glTF default material color is 1.0 (white)
        self.assertEqual(a_ns.payload.submeshes[0].color, (1.0, 1.0, 1.0, 1.0))

        # 1.2 PLY binary_big_endian uint16 colors normalized by 65535 (not 255!)
        p_be = self.tmp_dir / "be_u16.ply"
        rows = [(0.0, 0.0, 0.0, 32768, 65535, 0), (1.0, 0.0, 0.0, 0, 32768, 65535), (0.0, 1.0, 0.0, 65535, 0, 32768)]
        v_bytes = b"".join(struct.pack(">3f3H", *r) for r in rows)
        f_bytes = struct.pack(">B3i", 3, 0, 1, 2)
        hdr = (
            "ply\nformat binary_big_endian 1.0\nelement vertex 3\n"
            "property float x\nproperty float y\nproperty float z\n"
            "property ushort red\nproperty ushort green\nproperty ushort blue\n"
            "element face 1\nproperty list uchar int vertex_indices\nend_header\n"
        ).encode("ascii")
        p_be.write_bytes(hdr + v_bytes + f_bytes)
        a_be = read_asset(p_be)
        np.testing.assert_allclose(a_be.payload.vertex_colors[0], [32768 / 65535.0, 1.0, 0.0, 1.0], atol=1e-4)

        # 1.3 PLY face scalar property before list (both ASCII and binary)
        p_fa = self.tmp_dir / "face_scalar_ascii.ply"
        p_fa.write_text(
            "ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\n"
            "element face 1\nproperty uchar flags\nproperty list uchar int vertex_indices\nend_header\n"
            "0 0 0\n1 0 0\n0 1 0\n7 3 0 1 2\n",
            encoding="ascii",
        )
        self.assertEqual(read_asset(p_fa).payload.face_count, 1)

        p_fb = self.tmp_dir / "face_scalar_bin.ply"
        fb_hdr = (
            b"ply\nformat binary_little_endian 1.0\nelement vertex 3\n"
            b"property float x\nproperty float y\nproperty float z\n"
            b"element face 1\nproperty uchar flags\nproperty list uchar int vertex_indices\nend_header\n"
        )
        fb_data = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0) + struct.pack("<BB3i", 9, 3, 0, 1, 2)
        p_fb.write_bytes(fb_hdr + fb_data)
        self.assertEqual(read_asset(p_fb).payload.face_count, 1)

        # 1.4 GLB accessor: bufferView bounds check, sparse warning, signed normalized 5120/5122
        from qfluentwidgets.components.vispy.scene_assets import _read_gltf_accessor

        s_blob = struct.pack("<4b", -127, 0, 64, 127)
        s_gltf = {
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 4}],
            "accessors": [{"bufferView": 0, "componentType": 5120, "count": 4, "type": "SCALAR", "normalized": True, "sparse": {"count": 1}}],
        }
        s_warns = []
        arr_i8 = _read_gltf_accessor(s_gltf, s_blob, 0, p_noscene, s_warns)
        np.testing.assert_allclose(arr_i8, [-1.0, 0.0, 64 / 127.0, 1.0], atol=1e-4)
        self.assertTrue(any("sparse" in w for w in s_warns))

        s16_blob = struct.pack("<3h", -32768, 0, 32767)
        s16_gltf = {
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 6}],
            "accessors": [{"bufferView": 0, "componentType": 5122, "count": 3, "type": "SCALAR", "normalized": True}],
        }
        arr_i16 = _read_gltf_accessor(s16_gltf, s16_blob, 0, p_noscene, [])
        np.testing.assert_allclose(arr_i16, [-1.0, 0.0, 1.0], atol=1e-4)

        bv_oob_gltf = {
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 2}],
            "accessors": [{"bufferView": 0, "componentType": 5120, "count": 4, "type": "SCALAR"}],
        }
        with self.assertRaises(SceneError):
            _read_gltf_accessor(bv_oob_gltf, s_blob, 0, p_noscene, [])

        # 1.5 Malformed PLY header & duplicate properties -> SceneError
        p_bad = self.tmp_dir / "bad_hdr.ply"
        p_bad.write_bytes(b"ply\nformat ascii 1.0\nelement vertex abc\nend_header\n")
        with self.assertRaises(SceneError) as ctx:
            read_asset(p_bad)
        self.assertEqual(ctx.exception.code, "INVALID_PLY_HEADER")

        p_dup_prop = self.tmp_dir / "dup_prop.ply"
        p_dup_prop.write_text(
            "ply\nformat ascii 1.0\nelement vertex 1\nproperty float x\nproperty float x\nend_header\n0 0\n",
            encoding="ascii",
        )
        with self.assertRaises(SceneError) as ctx:
            read_asset(p_dup_prop)
        self.assertEqual(ctx.exception.code, "INVALID_PLY_HEADER")

        # 1.5 GLB trailing non-multiple-of-3 indices & out-of-range material -> warnings
        blob2 = bytearray(tri.tobytes())
        while len(blob2) % 4:
            blob2.append(0)
        off2 = len(blob2)
        blob2.extend(np.array([0, 1, 2, 0], dtype="<u2").tobytes())  # 4 indices!
        gltf2 = {
            "asset": {"version": "2.0"},
            "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 9}]}],
            "bufferViews": [
                {"buffer": 0, "byteOffset": 0, "byteLength": 36},
                {"buffer": 0, "byteOffset": off2, "byteLength": 8},
            ],
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                {"bufferView": 1, "componentType": 5123, "count": 4, "type": "SCALAR"},
            ],
            "buffers": [{"byteLength": len(blob2)}],
        }
        jb2 = json.dumps(gltf2, separators=(",", ":")).encode("utf-8")
        while len(jb2) % 4:
            jb2 += b" "
        while len(blob2) % 4:
            blob2.append(0)
        p_warn_glb = self.tmp_dir / "warn_glb.glb"
        tot2 = 12 + 8 + len(jb2) + 8 + len(blob2)
        p_warn_glb.write_bytes(
            struct.pack("<4sII", b"glTF", 2, tot2)
            + struct.pack("<II", len(jb2), 0x4E4F534A)
            + jb2
            + struct.pack("<II", len(blob2), 0x004E4942)
            + bytes(blob2)
        )
        a_warn = read_asset(p_warn_glb)
        self.assertTrue(any("3 的倍数" in w for w in a_warn.warnings))
        self.assertTrue(any("材质索引越界" in w for w in a_warn.warnings))

    def test_14_review_scene_reorder_image_tint_unbind_and_viewcube(self):
        view = VispySceneView()
        panel = LayerPanel(view)
        cube = ViewCube()
        try:
            # 4. reorder_layers deduplication & unknown id filtering
            p = self.tmp_dir / "img.png"
            p.write_bytes(_make_test_image_bytes("PNG", 12, 8, alpha=True))
            a = view.add_asset(read_asset(p), name="A")
            b = view.add_asset(read_asset(p), name="B")
            self.assertTrue(view.reorder_layers([b, b, "nonexistent", a]))
            self.assertEqual([x.layer_id for x in view.layers()], [b, a])
            self.assertEqual(len(view.layers()), 2)

            # 5. ImagePlaneData SOLID tint produces real RGBA override & reset restores
            self.assertTrue(view.set_color_mode(a, ColorMode.SOLID, color=(1.0, 0.0, 0.0, 0.5)))
            rec = view._layers[a]
            self.assertIsNotNone(rec.active_display_colors)
            self.assertEqual(int(rec.active_display_colors[0, 0, 1]), 0)  # green tinted to 0
            view.reset_material(a)
            self.assertIsNone(rec.active_display_colors)

            # 6. LayerPanel.unbind_scene clears stale rows and shows EmptyState
            _flush_events()
            self.assertEqual(panel.layerList.count(), 2)
            panel.unbind_scene()
            _flush_events()
            self.assertEqual(panel.layerList.count(), 0)
            self.assertIs(panel.contentStack.currentWidget(), panel.emptyState)

            # 6. ViewCube.select_view('bogus') normalizes current_view to 'free'
            cube.select_view("bogus")
            self.assertEqual(cube.current_view, "free")
        finally:
            panel.unbind_scene()
            cube.close()
            panel.close()
            view.shutdown()

    def test_15_review_stale_scene_deletion_and_camera_sync_and_pick(self):
        with _force_no_vispy():
            self._run_test_15_degraded()

    def _run_test_15_degraded(self):
        # 3. Deleted scene auto-unbinds LayerPanel, MeasureTool, AxisIndicator, ViewCube, ScaleBar
        v = VispySceneView()
        panel = LayerPanel(v)
        axis = AxisIndicator(v)
        cube = ViewCube(v)
        scale = ScaleBar(v, unit="m")
        tool = MeasureTool(v, unit="m")
        try:
            p = self.tmp_dir / "pts.pcd"
            _write_ascii_pcd(p, [(0, 0, 0), (1, 0, 0)])
            v.add_asset(read_asset(p), name="scan")
            tool.add_point((0, 0, 0))
            tool.add_point((1, 0, 0))
            _flush_events()
            self.assertEqual(panel.layerList.count(), 1)

            v.deleteLater()
            _flush_events(20)
            # No RuntimeError, stale panel cleared!
            self.assertEqual(panel.layerList.count(), 0)
            self.assertIs(panel.contentStack.currentWidget(), panel.emptyState)
            panel.refresh()
            tool.add_point((2, 0, 0))
            tool.undo_last_point()
            tool.clear()
            cube.select_view("top")
            axis.bind_scene(v)
            scale.bind_scene(v)
            panel.bind_scene(v)
            self.assertEqual(panel.layerList.count(), 0)
        finally:
            panel.close()
            axis.close()
            cube.close()
            scale.close()
            tool.destroy()

        # 2. Canvas camera interaction callback syncs camera_state & emits cameraChanged
        v2 = VispySceneView()
        received = []
        v2.cameraChanged.connect(lambda st: received.append(st))
        try:
            v2.set_view("top")
            received.clear()
            v2._on_canvas_camera_changed(
                {"center": (1.0, 2.0, 3.0), "distance": 42.0, "elevation": 18.0, "azimuth": 72.0, "fov": 45.0, "scale_factor": 5.0}
            )
            self.assertEqual(len(received), 1)
            self.assertEqual(v2.camera_state.view_mode, "free")
            self.assertAlmostEqual(v2.camera_state.azimuth, 72.0, places=3)
            self.assertAlmostEqual(v2.camera_state.distance, 42.0, places=3)
        finally:
            v2.shutdown()

        # 7. Pure screen->viewport Y-flip, DPR scaling, and ray-plane unprojection
        from qfluentwidgets.components.vispy.measure_tool import (
            qt_to_viewport_coords,
            unproject_screen_point_to_plane,
        )

        self.assertEqual(qt_to_viewport_coords(100, 50, 800, 600, device_pixel_ratio=2.0), (200.0, 1100.0))
        hit = unproject_screen_point_to_plane(
            100,
            150,
            400,
            300,
            lambda pt4: (pt4[0] / 10.0, pt4[1] / 10.0, 5.0 - 10.0 * pt4[2], 1.0),
            plane_z=0.0,
            device_pixel_ratio=1.0,
        )
        # Qt (100, 150) on 400x300 flips to viewport (100, 150) -> world (10, 15, 0)
        np.testing.assert_allclose(hit, [10.0, 15.0, 0.0], atol=1e-5)

        # 8 & 9. Visual geometry & theme consistency checks on M7SceneViewerDemo
        import importlib.util
        spec = importlib.util.spec_from_file_location("m7_demo_v2", Path(REPO_ROOT) / "examples" / "vispy" / "m7_scene_viewer_demo.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        win = mod.M7SceneViewerDemo(self.tmp_dir / "demo_v2")
        try:
            win.show()
            self.assertTrue(_wait_until(lambda: len(win.sceneView.layers()) == 5, timeout_s=8.0))
            for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(mode)
                setTheme(Theme.DARK)
                _flush_events(20)
                for info in win.sceneView.layers():
                    row = win.layerPanel.row_widget(info.layer_id)
                    self.assertGreaterEqual(row.formatTag.width(), 36)
                    self.assertGreaterEqual(row.statusBadge.width(), 44)
                self.assertIn("background-color", win.styleSheet())
                self.assertIn("background-color", win.commandBar.styleSheet())
                self.assertIn("background-color", win.sceneView.styleSheet())
        finally:
            win.close()

    def test_16_gl_state_depth_mask_no_leak(self):
        """Ensure opaque entries explicitly write depth and translucent entries restore depth_mask=True."""
        from qfluentwidgets.components.vispy import vispy_canvas as vc
        from qfluentwidgets.components.vispy import vispy_visuals as vv

        if not vc.VISPY_AVAILABLE:
            self.skipTest("Vispy not installed")

        canvas = vc.VispyCanvas3D()
        try:
            self.assertIsInstance(canvas.canvas, vc._DepthSafeSceneCanvas)

            # 1. Opaque MarkersEntry explicitly declares depth_mask=True
            pts = np.array([[0, 0, 0], [1, 1, 1]], dtype=np.float32)
            markers = vv.MarkersEntry(canvas.view, "m_pts", pts)
            self.assertTrue(markers.visual._vshare.gl_state.get("depth_mask"))

            # 2. MeshEntry opaque vs translucent (and toggling via set_material)
            verts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float32)
            faces = np.array([[0, 1, 2]], dtype=np.int32)
            mesh_op = vv.MeshEntry(canvas.view, "m_op", verts, faces, translucent=False)
            self.assertTrue(mesh_op.visual._vshare.gl_state.get("depth_mask"))

            mesh_tr = vv.MeshEntry(canvas.view, "m_tr", verts, faces, color=(1, 0, 0, 0.5), translucent=True)
            self.assertFalse(mesh_tr.visual._vshare.gl_state.get("depth_mask"))
            self.assertIn(mesh_tr.visual, vv._DEPTH_MASK_WRAPPED_VISUALS)

            # Toggle translucent -> opaque -> translucent
            mesh_tr.set_material(translucent=False)
            self.assertTrue(mesh_tr.visual._vshare.gl_state.get("depth_mask"))
            mesh_tr.set_material(translucent=True)
            self.assertFalse(mesh_tr.visual._vshare.gl_state.get("depth_mask"))

            # 3. ImagePlane3DEntry opaque vs alpha
            rgba_op = np.full((8, 8, 4), 255, dtype=np.uint8)
            rgba_al = np.full((8, 8, 4), 180, dtype=np.uint8)
            corners = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1]], dtype=np.float32)
            img_op = vv.ImagePlane3DEntry(canvas.view, "i_op", rgba_op, corners, has_alpha=False)
            self.assertTrue(img_op.visual._vshare.gl_state.get("depth_mask"))

            img_al = vv.ImagePlane3DEntry(canvas.view, "i_al", rgba_al, corners, has_alpha=True)
            self.assertFalse(img_al.visual._vshare.gl_state.get("depth_mask"))
            self.assertIn(img_al.visual, vv._DEPTH_MASK_WRAPPED_VISUALS)

            # 4. _DepthSafeSceneCanvas._draw_scene restores depth_mask=True before clear & after draw
            calls = []
            with mock.patch.object(
                canvas.canvas.context,
                "set_depth_mask",
                side_effect=lambda flag: calls.append(("depth_mask", bool(flag))),
            ), mock.patch.object(
                canvas.canvas.context,
                "clear",
                side_effect=lambda *a, **kw: calls.append(("clear", True)),
            ), mock.patch.object(
                canvas.canvas,
                "draw_visual",
                side_effect=lambda *a, **kw: calls.append(("draw_visual", True)),
            ):
                canvas.canvas._draw_scene()
            self.assertEqual(calls[0], ("depth_mask", True))
            self.assertIn(("clear", True), calls)
            self.assertLess(calls.index(("depth_mask", True)), calls.index(("clear", True)))
            self.assertEqual(calls[-1], ("depth_mask", True))

            # 5. Wrapped translucent visual restores depth_mask=True after draw()
            with mock.patch.object(vv.gloo, "set_depth_mask") as mock_dm, mock.patch.object(
                mesh_tr.visual._program, "draw"
            ):
                mesh_tr.visual.draw()
            mock_dm.assert_called_with(True)
        finally:
            canvas.clear_all()

    def test_17_real_gl_window_maximize_resize_smoke(self):
        """Real Windows OpenGL smoke: translucent Mesh + alpha Image stay rendered across maximize/shrink."""
        from qfluentwidgets.components.vispy import vispy_canvas as vc

        if not vc.VISPY_AVAILABLE:
            self.skipTest("Vispy not installed")
        if QApplication.platformName().lower() == "offscreen":
            self.skipTest("Requires real OpenGL platform (skipping under offscreen)")

        import importlib.util
        spec = importlib.util.spec_from_file_location("m7_demo_gl", Path(REPO_ROOT) / "examples" / "vispy" / "m7_scene_viewer_demo.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        samples = mod.generate_synthetic_samples(self.tmp_dir / "gl_resize_samples")

        def _count_colors(nat):
            im = nat.grabFramebuffer()
            if im.isNull() or im.width() == 0 or im.height() == 0:
                return 0
            cs = set()
            for y in range(0, im.height(), 25):
                for x in range(0, im.width(), 25):
                    cs.add(im.pixelColor(x, y).rgb() & 0xFFFFFFFF)
            return len(cs)

        view = VispySceneView()
        try:
            for key in ("pcd", "stl", "ply", "glb", "png"):
                opts = ReadOptions(image_plane_scale=0.02, image_plane="xz") if key == "png" else ReadOptions()
                view.add_asset(read_asset(samples[key], opts), fit=(key == "png"))
            view.resize(900, 600)
            view.show()
            view.activateWindow()
            _flush_events(400)
            nat = view.canvas.native_widget
            self.assertGreater(_count_colors(nat), 1)

            view.showMaximized()
            _flush_events(500)
            self.assertGreater(_count_colors(nat), 1)

            view.showNormal()
            _flush_events(350)
            view.resize(640, 420)
            _flush_events(400)
            self.assertGreater(_count_colors(nat), 1)
        finally:
            view.shutdown()
            view.close()


if __name__ == "__main__":
    unittest.main()
