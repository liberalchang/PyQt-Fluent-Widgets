# coding:utf-8
"""
M15.3 场景工程文件 & M15.4 C/E 扩展格式、注册表与导出回归测试

运行命令：
    $env:QT_QPA_PLATFORM='offscreen'
    $env:PYTHONPATH=(Get-Location).Path
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m15_project.py -v
"""

import contextlib
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import types
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from qfluentwidgets.components.vispy.io_ext import (
    ExtAssetFormat,
    export_asset,
    export_layer,
    export_m12_registry_specs,
    format_capabilities,
    optional_dependency_status,
    read_any_asset,
    read_las,
    read_obj,
    read_xyz,
    register_extended_readers,
    register_reader,
    supported_extensions,
    unregister_reader,
)
from qfluentwidgets.components.vispy.measure_tool import MeasureTool
from qfluentwidgets.components.vispy.scene_assets import (
    AssetFormat,
    ColorMode,
    LayerTransform,
    MeshData,
    PointCloudData,
    ReadOptions,
    SceneAsset,
    SceneError,
    SubMeshData,
)
from qfluentwidgets.components.vispy.scene_project import (
    AnnotationAnchor,
    AnnotationRecord,
    LayerGroup,
    SceneProject,
    SceneProjectError,
    apply_scene_project,
    capture_scene_project,
    load_and_apply_scene_project,
    load_scene_project,
    relink_resource,
    save_scene_project,
    set_group_visible,
)
from qfluentwidgets.components.vispy.scene_view import VispySceneView


def _get_app():
    return QApplication.instance() or QApplication([])


@contextlib.contextmanager
def _force_no_vispy():
    with contextlib.ExitStack() as stack:
        for mod_name in (
            "qfluentwidgets.components.vispy.vispy_canvas",
            "qfluentwidgets.components.vispy.vispy_visuals",
            "qfluentwidgets.components.vispy.vispy_widget",
            "qfluentwidgets.components.vispy.scene_view",
        ):
            stack.enter_context(mock.patch(f"{mod_name}.VISPY_AVAILABLE", False))
        yield


def _write_ascii_pcd(path: Path, points):
    lines = [
        "VERSION 0.7",
        "FIELDS x y z rgb intensity",
        "SIZE 4 4 4 4 4",
        "TYPE F F F F F",
        "COUNT 1 1 1 1 1",
        f"WIDTH {len(points)}",
        "HEIGHT 1",
        f"POINTS {len(points)}",
        "DATA ascii",
    ]
    for i, (x, y, z) in enumerate(points):
        packed = (255 << 16) | ((i * 25) % 256 << 8) | 80
        fval = struct.unpack("<f", struct.pack("<I", packed))[0]
        lines.append(f"{x} {y} {z} {fval:.8e} {float(i) * 1.5}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_binary_stl(path: Path):
    header = bytearray(80)
    header[:10] = b"M15TestSTL"
    tris = [
        ((0, 0, 1), (0, 0, 0), (1, 0, 0), (0, 1, 0)),
        ((0, 0, 1), (1, 0, 0), (1, 1, 0), (0, 1, 0)),
    ]
    buf = bytearray(header)
    buf.extend(struct.pack("<I", len(tris)))
    for n, a, b, c in tris:
        buf.extend(struct.pack("<12fH", *n, *a, *b, *c, 0))
    path.write_bytes(bytes(buf))


def _write_ascii_ply_mesh(path: Path):
    content = "\n".join(
        [
            "ply",
            "format ascii 1.0",
            "element vertex 3",
            "property float x",
            "property float y",
            "property float z",
            "property uchar red",
            "property uchar green",
            "property uchar blue",
            "element face 1",
            "property list uchar int vertex_indices",
            "end_header",
            "0 0 0 255 0 0",
            "2 0 0 0 255 0",
            "0 2 0 0 0 255",
            "3 0 1 2",
        ]
    )
    path.write_text(content + "\n", encoding="utf-8")


def _write_minimal_glb(path: Path):
    verts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype="<f4")
    indices = np.array([0, 1, 2], dtype="<u2")
    v_bytes = verts.tobytes()
    i_bytes = indices.tobytes()
    while len(i_bytes) % 4 != 0:
        i_bytes += b"\x00"
    bin_blob = v_bytes + i_bytes
    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "Tri"}],
        "meshes": [
            {
                "primitives": [
                    {
                        "attributes": {"POSITION": 0},
                        "indices": 1,
                        "material": 0,
                    }
                ]
            }
        ],
        "materials": [
            {
                "name": "BlueMat",
                "pbrMetallicRoughness": {"baseColorFactor": [0.1, 0.5, 0.9, 1.0]},
            }
        ],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(v_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(v_bytes), "byteLength": 6, "target": 34963},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": 3,
                "type": "VEC3",
                "min": [0, 0, 0],
                "max": [1, 1, 0],
            },
            {
                "bufferView": 1,
                "componentType": 5123,
                "count": 3,
                "type": "SCALAR",
            },
        ],
    }
    json_bytes = json.dumps(gltf).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    c0 = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
    c1 = struct.pack("<II", len(bin_blob), 0x004E4942) + bin_blob
    path.write_bytes(header + c0 + c1)


def _write_png(path: Path, width: int = 16, height: int = 12, alpha: bool = True):
    img = QImage(width, height, QImage.Format_RGBA8888 if alpha else QImage.Format_RGB32)
    img.fill(QColor(30, 140, 220, 180 if alpha else 255))
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    assert img.save(buf, "PNG")
    path.write_bytes(bytes(buf.data()))


def _write_las_file(
    path: Path,
    points_xyz,
    *,
    version_minor: int = 2,
    point_format: int = 2,
    scales=(0.01, 0.01, 0.01),
    offsets=(10.0, 20.0, 5.0),
    rgb_values=None,
    intensities=None,
    compressed_flag: bool = False,
):
    n = len(points_xyz)
    rec_len_map = {0: 20, 1: 28, 2: 26, 3: 34, 6: 30, 7: 36}
    rgb_off_map = {2: 20, 3: 28, 7: 30}
    rec_len = rec_len_map[point_format]
    header_size = 375 if version_minor >= 4 else 227
    hdr = bytearray(header_size)
    hdr[0:4] = b"LASF"
    hdr[24] = 1
    hdr[25] = version_minor
    struct.pack_into("<H", hdr, 94, header_size)
    struct.pack_into("<I", hdr, 96, header_size)  # offset to points
    raw_fmt = point_format | (0x80 if compressed_flag else 0)
    hdr[104] = raw_fmt
    struct.pack_into("<H", hdr, 105, rec_len)
    legacy_cnt = n if version_minor < 4 else 0
    struct.pack_into("<I", hdr, 107, legacy_cnt)
    struct.pack_into("<ddd", hdr, 131, *scales)
    struct.pack_into("<ddd", hdr, 155, *offsets)
    pts = np.asarray(points_xyz, dtype=np.float64)
    if n > 0:
        min_x, min_y, min_z = pts.min(axis=0)
        max_x, max_y, max_z = pts.max(axis=0)
    else:
        min_x = min_y = min_z = max_x = max_y = max_z = 0.0
    struct.pack_into("<dddddd", hdr, 179, max_x, min_x, max_y, min_y, max_z, min_z)
    if version_minor >= 4:
        struct.pack_into("<Q", hdr, 247, n)

    body = bytearray()
    rgb_off = rgb_off_map.get(point_format)
    for i, (x, y, z) in enumerate(points_xyz):
        rec = bytearray(rec_len)
        xi = int(round((x - offsets[0]) / scales[0]))
        yi = int(round((y - offsets[1]) / scales[1]))
        zi = int(round((z - offsets[2]) / scales[2]))
        inten = int(intensities[i]) if intensities is not None else (i * 10 + 1)
        struct.pack_into("<iiiH", rec, 0, xi, yi, zi, inten)
        if rgb_off is not None:
            r, g, b = rgb_values[i] if rgb_values is not None else (65535, 32768, 0)
            struct.pack_into("<HHH", rec, rgb_off, r, g, b)
        body.extend(rec)

    path.write_bytes(bytes(hdr) + bytes(body))


class TestExtendedReadersAndRegistry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_obj_reader_mtl_texture_quad_and_errors(self):
        with tempfile.TemporaryDirectory(prefix="m15_obj_") as tmp:
            d = Path(tmp)
            tex_path = d / "纹理.png"
            _write_png(tex_path, 8, 8, alpha=True)

            mtl_path = d / "材质.mtl"
            mtl_path.write_text(
                "\n".join(
                    [
                        "newmtl MatA",
                        "Kd 0.2 0.6 0.8",
                        "d 0.7",
                        "map_Kd 纹理.png",
                        "newmtl MatB",
                        "Kd 0.9 0.2 0.1",
                    ]
                ),
                encoding="utf-8",
            )
            obj_path = d / "网格模型.obj"
            obj_path.write_text(
                "\n".join(
                    [
                        "mtllib 材质.mtl",
                        "o TestBox",
                        "v 0 0 0 255 0 0",
                        "v 2 0 0 0 255 0",
                        "v 2 2 0 0 0 255",
                        "v 0 2 0 255 255 0",
                        "v 0 0 2",
                        "vt 0 0",
                        "vt 1 0",
                        "vt 1 1",
                        "vt 0 1",
                        "vn 0 0 1",
                        "usemtl MatA",
                        "f 1/1/1 2/2/1 3/3/1 4/4/1",
                        "usemtl MatB",
                        "f -5//-1 -4//-1 -1//-1",
                    ]
                ),
                encoding="utf-8",
            )
            asset = read_obj(obj_path, ReadOptions(scale=2.0, convert_yup_to_zup=True))
            self.assertEqual(asset.asset_format, ExtAssetFormat.OBJ)
            self.assertEqual(asset.asset_format.value, "obj")
            self.assertTrue(asset.axis_converted)
            self.assertEqual(asset.source_up, "y_up")
            self.assertEqual(asset.current_up, "z_up")
            self.assertIsInstance(asset.payload, MeshData)
            self.assertEqual(len(asset.payload.submeshes), 2)
            self.assertEqual(asset.payload.face_count, 3)  # quad -> 2 + tri 1
            self.assertTrue(asset.metadata["has_texcoords"])
            self.assertTrue(asset.metadata["has_textures"])
            self.assertTrue(asset.metadata["has_vertex_colors"])
            self.assertEqual(asset.metadata["triangulated_polygons"], 1)
            mat_a = next(sm for sm in asset.payload.submeshes if sm.name == "MatA")
            self.assertTrue(mat_a.translucent)
            self.assertIsNotNone(mat_a.texture)
            self.assertAlmostEqual(float(asset.local_bounds[1, 0]), 4.0, places=4)

            # 纯顶点 OBJ 必须显式报错
            pc_obj = d / "only_pts.obj"
            pc_obj.write_text("v 0 0 0\nv 1 2 3\n", encoding="utf-8")
            with self.assertRaises(SceneError) as ctx:
                read_obj(pc_obj)
            self.assertEqual(ctx.exception.code, "UNSUPPORTED_OBJ_POINTCLOUD")
            self.assertIsInstance(ctx.exception.to_dict()["format"], str)

            # 空文件
            empty_obj = d / "empty.obj"
            empty_obj.write_bytes(b"")
            with self.assertRaises(SceneError) as ctx:
                read_obj(empty_obj)
            self.assertEqual(ctx.exception.code, "EMPTY_FILE")

            # 越界索引
            bad_idx = d / "bad_idx.obj"
            bad_idx.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 9\n", encoding="utf-8")
            with self.assertRaises(SceneError) as ctx:
                read_obj(bad_idx)
            self.assertEqual(ctx.exception.code, "INDEX_OUT_OF_RANGE")

    def test_xyz_reader_header_sampling_and_errors(self):
        with tempfile.TemporaryDirectory(prefix="m15_xyz_") as tmp:
            d = Path(tmp)
            p = d / "点云.xyz"
            lines = [
                "# 注释行",
                "x,y,z,red,green,blue,intensity",
            ]
            for i in range(10):
                lines.append(f"{i},{i*2},{i*0.5},255,{i*20},0,{i*1.5}")
            lines.append("nan,0,0,0,0,0,0")
            lines.append("bad_row,1")
            p.write_text("\n".join(lines), encoding="utf-8")

            full = read_xyz(p)
            self.assertEqual(full.asset_format, ExtAssetFormat.XYZ)
            self.assertEqual(full.payload.point_count, 10)
            self.assertEqual(full.payload.raw_point_count, 12)
            self.assertIsNotNone(full.payload.rgb)
            self.assertIsNotNone(full.payload.intensity)
            self.assertEqual(full.metadata["rgb_scale"], "0..255")
            self.assertTrue(full.warnings)

            sampled = read_xyz(p, ReadOptions(sample_step=2, max_points=3, scale=2.0))
            self.assertEqual(sampled.payload.point_count, 3)
            self.assertEqual(sampled.payload.sample_step, 2)
            self.assertTrue(sampled.metadata["is_sampled"])
            # 全局索引 0, 2, 4 -> x * 2 = 0, 4, 8
            np.testing.assert_allclose(sampled.payload.xyz[:, 0], [0.0, 4.0, 8.0], atol=1e-4)

            # format_hint 支持自定义扩展名 .txt
            txt = d / "custom.txt"
            txt.write_text("0 0 0\n1 2 3\n", encoding="utf-8")
            via_reg = read_any_asset(txt, ReadOptions(format_hint=ExtAssetFormat.XYZ))
            self.assertEqual(via_reg.payload.point_count, 2)

            # 空文件
            empty = d / "empty.xyz"
            empty.write_bytes(b"")
            with self.assertRaises(SceneError) as ctx:
                read_xyz(empty)
            self.assertEqual(ctx.exception.code, "EMPTY_FILE")

    def test_las_builtin_v12_v14_and_optional_laspy(self):
        with tempfile.TemporaryDirectory(prefix="m15_las_") as tmp:
            d = Path(tmp)
            pts = [(10.0 + i * 0.5, 20.0 + i, 5.0 + i * 0.2) for i in range(6)]
            rgbs = [(65535, i * 10000, 0) for i in range(6)]

            las12 = d / "扫描12.las"
            _write_las_file(las12, pts, version_minor=2, point_format=2, rgb_values=rgbs)
            asset12 = read_las(las12)
            self.assertEqual(asset12.asset_format, ExtAssetFormat.LAS)
            self.assertEqual(asset12.metadata["backend"], "builtin")
            self.assertEqual(asset12.metadata["las_version"], "1.2")
            self.assertEqual(asset12.payload.point_count, 6)
            np.testing.assert_allclose(asset12.payload.xyz[2], pts[2], atol=0.02)
            self.assertIsNotNone(asset12.payload.rgb)
            self.assertIsNotNone(asset12.payload.intensity)
            self.assertAlmostEqual(float(asset12.payload.rgb[0, 0]), 1.0, places=3)

            # 全局采样
            las14 = d / "扫描14.las"
            _write_las_file(las14, pts, version_minor=4, point_format=7, rgb_values=rgbs)
            asset14 = read_las(las14, ReadOptions(sample_step=2))
            self.assertEqual(asset14.metadata["las_version"], "1.4")
            self.assertEqual(asset14.payload.raw_point_count, 6)
            self.assertEqual(asset14.payload.point_count, 3)
            self.assertTrue(asset14.metadata["is_sampled"])
            np.testing.assert_allclose(asset14.payload.xyz[1], pts[2], atol=0.02)

            # 错误头/截断
            bad_las = d / "bad.las"
            bad_las.write_bytes(b"NOPE" + b"\x00" * 300)
            with self.assertRaises(SceneError) as ctx:
                read_las(bad_las)
            self.assertEqual(ctx.exception.code, "INVALID_HEADER")

            # .laz 在缺少 laspy 时抛出 MISSING_DEPENDENCY
            laz_path = d / "compressed.laz"
            laz_path.write_bytes(b"fake laz")
            real_import = __import__

            def _block_laspy(name, *args, **kwargs):
                if name == "laspy":
                    raise ImportError("No module named 'laspy'")
                return real_import(name, *args, **kwargs)

            with mock.patch("importlib.import_module", side_effect=ImportError("no laspy")):
                with self.assertRaises(SceneError) as ctx:
                    read_las(laz_path)
                self.assertEqual(ctx.exception.code, "MISSING_DEPENDENCY")
                self.assertIn("laspy", ctx.exception.hint)

            # 模拟 laspy 可用分支
            fake_las = types.SimpleNamespace(
                x=np.array([1.0, 2.0, 3.0, 4.0]),
                y=np.array([5.0, 6.0, 7.0, 8.0]),
                z=np.array([9.0, 10.0, 11.0, 12.0]),
                red=np.array([65535, 0, 32768, 0], dtype=np.uint16),
                green=np.array([0, 65535, 0, 0], dtype=np.uint16),
                blue=np.array([0, 0, 65535, 0], dtype=np.uint16),
                intensity=np.array([10, 20, 30, 40], dtype=np.uint16),
                point_format=types.SimpleNamespace(dimension_names=["red", "green", "blue", "intensity"]),
                header=types.SimpleNamespace(
                    version=types.SimpleNamespace(major=1, minor=4),
                    point_format=types.SimpleNamespace(id=7),
                    scales=(0.001, 0.001, 0.001),
                    offsets=(0.0, 0.0, 0.0),
                ),
            )
            fake_laspy = types.SimpleNamespace(read=lambda _p: fake_las)
            with mock.patch("importlib.import_module", return_value=fake_laspy):
                asset_laz = read_las(laz_path, ReadOptions(sample_step=2))
            self.assertEqual(asset_laz.metadata["backend"], "laspy")
            self.assertTrue(asset_laz.metadata["compressed"])
            self.assertEqual(asset_laz.payload.point_count, 2)
            self.assertEqual(asset_laz.payload.raw_point_count, 4)

    def test_registry_preserves_builtin_and_m12_hook(self):
        exts = supported_extensions()
        for ext in (".pcd", ".stl", ".ply", ".glb", ".png", ".jpg", ".jpeg", ".bmp", ".obj", ".xyz", ".las", ".laz"):
            self.assertIn(ext, exts)

        deps = optional_dependency_status()
        self.assertIn("laspy", deps)
        self.assertIn("open3d", deps)
        caps = {c.format_key: c for c in format_capabilities()}
        self.assertEqual(len(caps), 8)

        # 重复键或重复扩展名必须显式报错
        with self.assertRaises(ValueError):
            register_reader("obj", extensions=(".obj2",), reader=lambda p, o: None)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            register_reader("dup_pcd", extensions=(".pcd",), reader=lambda p, o: None)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            unregister_reader("pcd")

        # 自定义测试格式注册与卸载
        def _fake_reader(p: Path, opts: ReadOptions) -> SceneAsset:
            return SceneAsset(
                asset_format="fake",  # type: ignore[arg-type]
                source=str(p),
                name=p.name,
                payload=PointCloudData(xyz=np.array([[1.0, 2.0, 3.0]], dtype=np.float32)),
            )

        register_reader("fake_m15", extensions=(".fk15",), reader=_fake_reader)
        try:
            with tempfile.TemporaryDirectory(prefix="m15_reg_") as tmp:
                fp = Path(tmp) / "test.fk15"
                fp.write_text("ok", encoding="utf-8")
                asset = read_any_asset(fp)
                self.assertEqual(asset.payload.point_count, 1)
        finally:
            self.assertTrue(unregister_reader("fake_m15"))

        # 对接未来 M12 AssetRegistry.register(asset_format, suffixes, reader, ...) 三个位置参数契约
        calls = []
        unregistered = []

        class _FakeM12Registry:
            def register(self, asset_format, suffixes, reader, /):
                if asset_format == "las":
                    raise RuntimeError("boom on las")
                calls.append((asset_format, tuple(suffixes), callable(reader)))

            def unregister(self, asset_format):
                unregistered.append(asset_format)
                return True

        # 中途失败时必须原子回滚已注册的 obj / xyz
        with self.assertRaises(RuntimeError):
            register_extended_readers(_FakeM12Registry())
        self.assertEqual([c[0] for c in calls], ["obj", "xyz"])
        self.assertEqual(unregistered, ["xyz", "obj"])

        # formats 中包含重复键必须在触碰 registry 前直接报错
        calls.clear()
        with self.assertRaises(ValueError):
            register_extended_readers(_FakeM12Registry(), formats=["obj", "obj"])
        self.assertEqual(calls, [])

        # 正常严格位置参数注册 & export_m12_registry_specs 字段核对
        ok_calls = []

        class _OkM12Registry:
            def register(self, asset_format, suffixes, reader, /):
                ok_calls.append((asset_format, tuple(suffixes), callable(reader)))

        registered = register_extended_readers(_OkM12Registry())
        self.assertEqual(registered, ["obj", "xyz", "las"])
        self.assertEqual(
            ok_calls,
            [
                ("obj", (".obj",), True),
                ("xyz", (".xyz",), True),
                ("las", (".las", ".laz"), True),
            ],
        )
        specs = export_m12_registry_specs()
        self.assertEqual(len(specs), 3)
        for spec in specs:
            self.assertIn("asset_format", spec)
            self.assertIn("format_key", spec)
            self.assertEqual(spec["asset_format"], spec["format_key"])
            self.assertIn("suffixes", spec)
            self.assertIn("extensions", spec)
            self.assertEqual(spec["suffixes"], spec["extensions"])
            self.assertTrue(callable(spec["reader"]))
            self.assertIn("description", spec)

    def test_real_m12_asset_registry_integration(self):
        import io
        import subprocess
        import tarfile

        check = subprocess.run(
            ["git", "rev-parse", "--verify", "task/liber-next"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        if check.returncode != 0:
            self.skipTest("本地不存在 task/liber-next 分支，跳过真实 M12 联测")

        archive = subprocess.run(
            ["git", "archive", "task/liber-next", "qfluentwidgets/components/vispy/assets"],
            cwd=REPO_ROOT,
            capture_output=True,
        )
        if archive.returncode != 0 or not archive.stdout:
            self.skipTest("无法通过 git archive 导出 M12 assets 源码")

        with tempfile.TemporaryDirectory(prefix="m15_m12_real_") as tmp:
            root = Path(tmp)
            with tarfile.open(fileobj=io.BytesIO(archive.stdout), mode="r:") as tf:
                tf.extractall(root)

            vispy_dir = str(root / "qfluentwidgets" / "components" / "vispy")
            sys.path.insert(0, vispy_dir)
            try:
                # 清理可能残留的同名模块名
                for mod_name in list(sys.modules.keys()):
                    if mod_name == "assets" or mod_name.startswith("assets."):
                        sys.modules.pop(mod_name, None)

                import importlib

                m12_registry_mod = importlib.import_module("assets.registry")
                m12_options_mod = importlib.import_module("assets.options")

                reg = m12_registry_mod.create_default_registry()
                base_formats = set(reg.formats())
                self.assertEqual(len(base_formats), 5)

                # 真实调用 register_extended_readers（不改 M12）
                added = register_extended_readers(reg)
                self.assertEqual(added, ["obj", "xyz", "las"])
                self.assertTrue(base_formats.issubset(set(reg.formats())))
                self.assertEqual(len(reg.formats()), 8)

                # 重复注册必须原子报错，且不破坏已有注册表
                snapshot_before = reg.suffix_map()
                with self.assertRaises(ValueError):
                    register_extended_readers(reg)
                self.assertEqual(reg.suffix_map(), snapshot_before)

                # 预占用其中一项（xyz）后再批量注册全部，必须保持原子性（obj/las 均不得残留）
                reg2 = m12_registry_mod.create_default_registry()
                reg2.register("xyz", (".xyz",), read_xyz)
                before_reg2 = reg2.suffix_map()
                with self.assertRaises(ValueError):
                    register_extended_readers(reg2)
                self.assertEqual(reg2.suffix_map(), before_reg2)
                self.assertFalse(reg2.has_format("obj"))
                self.assertFalse(reg2.has_format("las"))

                # export_m12_registry_specs() 直接按三位置参数对接真实 M12
                reg3 = m12_registry_mod.create_default_registry()
                for spec in export_m12_registry_specs():
                    reg3.register(spec["asset_format"], spec["suffixes"], spec["reader"])
                self.assertEqual(len(reg3.formats()), 8)

                # 使用真实 M12 ReadOptions 读取 OBJ / XYZ / LAS
                data_dir = root / "samples"
                data_dir.mkdir(parents=True, exist_ok=True)
                obj_p = data_dir / "m12.obj"
                obj_p.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
                xyz_p = data_dir / "m12.xyz"
                xyz_p.write_text("0 0 0\n1 1 1\n2 2 2\n", encoding="utf-8")
                las_p = data_dir / "m12.las"
                _write_las_file(las_p, [(10.0, 20.0, 5.0), (11.0, 21.0, 6.0)], version_minor=2, point_format=2)

                m12_opts = m12_options_mod.ReadOptions(sample_step=1, scale=2.0)
                a_obj = reg.read(obj_p, m12_opts)
                self.assertIsInstance(a_obj.payload, MeshData)
                self.assertAlmostEqual(float(a_obj.local_bounds[1, 0]), 2.0, places=4)

                a_xyz = reg.read(xyz_p, m12_opts)
                self.assertEqual(a_xyz.payload.point_count, 3)

                a_las = reg.read(las_p, m12_opts)
                self.assertEqual(a_las.payload.point_count, 2)

                # 字符串 format_hint 读取非标准扩展名
                custom_xyz = data_dir / "points.dat"
                custom_xyz.write_text("0 0 0\n1 0 0\n", encoding="utf-8")
                a_hint = reg.read(custom_xyz, m12_options_mod.ReadOptions(format_hint="xyz"))
                self.assertEqual(a_hint.payload.point_count, 2)
            finally:
                if vispy_dir in sys.path:
                    sys.path.remove(vispy_dir)
                for mod_name in list(sys.modules.keys()):
                    if mod_name == "assets" or mod_name.startswith("assets."):
                        sys.modules.pop(mod_name, None)

    def test_exporters_distinguish_sampled_and_missing_attributes(self):
        with tempfile.TemporaryDirectory(prefix="m15_exp_") as tmp:
            d = Path(tmp)
            # 采样点云且缺 RGB / intensity
            pc_asset = SceneAsset(
                asset_format=AssetFormat.PCD,
                source="scan.pcd",
                name="scan.pcd",
                payload=PointCloudData(
                    xyz=np.array([[0, 0, 0], [1, 2, 3], [4, 5, 6]], dtype=np.float32),
                    raw_point_count=30,
                    sample_step=10,
                ),
            )
            rep_xyz = export_asset(pc_asset, d / "out.xyz", include_header=True)
            self.assertTrue(rep_xyz.source_is_sampled)
            self.assertEqual(rep_xyz.raw_count, 30)
            self.assertEqual(rep_xyz.exported_count, 3)
            self.assertIn("rgb", rep_xyz.missing_attributes)
            self.assertIn("intensity", rep_xyz.missing_attributes)
            self.assertTrue(any("采样" in w for w in rep_xyz.warnings))
            reloaded = read_xyz(d / "out.xyz")
            self.assertEqual(reloaded.payload.point_count, 3)

            rep_pcd = export_asset(pc_asset, d / "out.pcd", binary=True)
            self.assertTrue(rep_pcd.source_is_sampled)
            self.assertGreater(rep_pcd.byte_size, 0)
            rep_csv = export_asset(pc_asset, d / "out.csv")
            self.assertIn("x,y,z", (d / "out.csv").read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(rep_csv.exported_count, 3)

            # 网格导出 OBJ & STL，验证属性缺失提示与 VispySceneView 无侵入导出
            mesh_asset = SceneAsset(
                asset_format=ExtAssetFormat.OBJ,  # type: ignore[arg-type]
                source="mesh.obj",
                name="mesh.obj",
                payload=MeshData(
                    submeshes=[
                        SubMeshData(
                            name="s0",
                            vertices=np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float32),
                            faces=np.array([[0, 1, 2]], dtype=np.int32),
                            vertex_colors=np.array([[1, 0, 0, 1], [0, 1, 0, 1], [0, 0, 1, 1]], dtype=np.float32),
                        )
                    ]
                ),
            )
            rep_obj = export_asset(mesh_asset, d / "out.obj")
            self.assertIn("normals", rep_obj.missing_attributes)
            self.assertIn("texcoords", rep_obj.missing_attributes)
            rep_stl = export_asset(mesh_asset, d / "out.stl")
            self.assertTrue(any("vertex_colors" in m for m in rep_stl.missing_attributes))

            # PNG 导出
            png_src = d / "src.png"
            _write_png(png_src, 10, 6, alpha=True)
            img_asset = read_any_asset(png_src)
            rep_png = export_asset(img_asset, d / "out.png")
            self.assertEqual(rep_png.data_kind, "image")
            self.assertTrue((d / "out.png").exists())

            # 通过 VispySceneView 无侵入 export_layer（带实例平移）
            with _force_no_vispy():
                sv = VispySceneView()
                try:
                    lid = sv.add_asset(pc_asset, transform=LayerTransform(position=(10.0, 0.0, 0.0)))
                    rep_lyr = export_layer(sv, lid, d / "layer_xf.xyz", apply_transform=True)
                    self.assertEqual(rep_lyr.layer_id, lid)
                    reloaded_xf = read_xyz(d / "layer_xf.xyz")
                    np.testing.assert_allclose(reloaded_xf.payload.xyz[0], [10.0, 0.0, 0.0], atol=1e-4)
                finally:
                    sv.shutdown()


class TestSceneProjectRoundTripAndSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def _build_mixed_assets_dir(self, base: Path):
        assets = base / "资源"
        assets.mkdir(parents=True, exist_ok=True)
        files = {
            "pcd": assets / "点云.pcd",
            "stl": assets / "壳体.stl",
            "ply": assets / "彩色网格.ply",
            "glb": assets / "装配体.glb",
            "png": assets / "底图.png",
            "obj": assets / "模型.obj",
            "xyz": assets / "采样.xyz",
            "las": assets / "测绘.las",
        }
        _write_ascii_pcd(files["pcd"], [(i, i * 0.5, i * 0.25) for i in range(8)])
        _write_binary_stl(files["stl"])
        _write_ascii_ply_mesh(files["ply"])
        _write_minimal_glb(files["glb"])
        _write_png(files["png"], 12, 8, alpha=True)
        files["obj"].write_text("v 0 0 0\nv 2 0 0\nv 0 2 0\nf 1 2 3\n", encoding="utf-8")
        files["xyz"].write_text("0 0 0\n1 1 1\n2 2 2\n3 3 3\n", encoding="utf-8")
        _write_las_file(files["las"], [(10.0, 20.0, 5.0), (11.0, 21.0, 6.0)], version_minor=2, point_format=2)
        return files

    def test_mixed_8_formats_round_trip_move_shared_resource_and_groups(self):
        with tempfile.TemporaryDirectory(prefix="m15_proj_") as tmp:
            root = Path(tmp)
            proj_dir = root / "工程A"
            files = self._build_mixed_assets_dir(proj_dir)
            proj_file = proj_dir / "scene.fluent3d.json"

            with _force_no_vispy():
                sv = VispySceneView()
                mt = MeasureTool(sv, unit="m")
                try:
                    # 构建项目：5 内置 + 3 扩展，且点云资源被两个图层实例共享
                    project = SceneProject(name="M15 混合场景", unit="m", target_up="z_up")
                    g_root = project.add_group("主场景", group_id="g_root", expanded=True)
                    g_sub = project.add_group("参考数据", group_id="g_sub", parent_id="g_root", visible=False)

                    res_map = {}
                    for k, fp in files.items():
                        res_map[k] = project.add_resource(fp, base_dir=proj_dir, compute_sha256=True)

                    project.add_layer_instance(
                        res_map["pcd"].resource_id,
                        layer_id="lyr_pcd_a",
                        name="点云实例A",
                        group_id=g_root.group_id,
                        order=0,
                        transform=LayerTransform(position=(1.0, 2.0, 3.0)),
                        color_mode=ColorMode.HEIGHT,
                    )
                    project.add_layer_instance(
                        res_map["pcd"].resource_id,
                        layer_id="lyr_pcd_b",
                        name="点云实例B（共享源）",
                        group_id=g_root.group_id,
                        order=1,
                        transform=LayerTransform(position=(10.0, 0.0, 0.0)),
                        color_mode=ColorMode.SOLID,
                        solid_color=(0.9, 0.2, 0.1, 1.0),
                        point_size=5.0,
                    )
                    order = 2
                    for k in ("stl", "ply", "glb", "png", "obj", "xyz", "las"):
                        project.add_layer_instance(
                            res_map[k].resource_id,
                            layer_id=f"lyr_{k}",
                            name=f"图层_{k.upper()}",
                            group_id=g_sub.group_id if k == "png" else g_root.group_id,
                            order=order,
                            visible=(k != "stl"),
                        )
                        order += 1

                    project.camera.center = (3.5, 4.5, 1.5)
                    project.camera.distance = 42.0
                    project.camera.elevation = 25.0
                    project.camera.azimuth = 60.0
                    project.camera.fov = 50.0
                    project.annotations.append(
                        AnnotationRecord(
                            annotation_id="ann_1",
                            kind="distance",
                            label="测试测距",
                            unit="m",
                            anchors=[
                                AnnotationAnchor(position=(0, 0, 0), layer_id="lyr_pcd_a", geometry_kind="point", geometry_index=0),
                                AnnotationAnchor(position=(3, 4, 0), layer_id="lyr_pcd_a", geometry_kind="point", geometry_index=5),
                            ],
                        )
                    )
                    save_scene_project(project, proj_file)

                    # 验证清单包含相对 POSIX 路径，无绝对盘符残留，且资源只有 8 份而图层有 9 个
                    raw_json = json.loads(proj_file.read_text(encoding="utf-8"))
                    self.assertEqual(raw_json["schemaVersion"], "1.0.0")
                    self.assertEqual(len(raw_json["resources"]), 8)
                    self.assertEqual(len(raw_json["layers"]), 9)
                    self.assertTrue(all(r["pathMode"] == "relative" for r in raw_json["resources"]))

                    # 整体移动工程目录至 工程B
                    moved_dir = root / "工程B"
                    shutil.copytree(proj_dir, moved_dir)
                    shutil.rmtree(proj_dir)

                    loaded, report = load_and_apply_scene_project(moved_dir / "scene.fluent3d.json", sv, mt)
                    self.assertEqual(len(report.loaded_layers), 9)
                    self.assertEqual(len(report.missing_resources), 0)
                    # 共享源只读一次！
                    self.assertEqual(report.read_count_by_resource[res_map["pcd"].resource_id], 1)
                    # 图层顺序、变换、着色与分组级联显隐全部恢复
                    runtime_layers = sv.layers()
                    self.assertEqual([l.name for l in runtime_layers[:2]], ["点云实例A", "点云实例B（共享源）"])
                    self.assertEqual(runtime_layers[0].color_mode, ColorMode.HEIGHT)
                    self.assertEqual(runtime_layers[1].color_mode, ColorMode.SOLID)
                    self.assertEqual(runtime_layers[1].point_size, 5.0)
                    self.assertEqual(runtime_layers[1].transform.position, (10.0, 0.0, 0.0))
                    # g_sub 为隐藏，故 png 图层实际可见性应为 False
                    png_rt = report.loaded_layers["lyr_png"]
                    self.assertFalse(sv.get_layer(png_rt).visible)
                    stl_rt = report.loaded_layers["lyr_stl"]
                    self.assertFalse(sv.get_layer(stl_rt).visible)
                    # 相机恢复
                    cam = sv.camera_state
                    self.assertAlmostEqual(cam.distance, 42.0, places=3)
                    self.assertAlmostEqual(cam.elevation, 25.0, places=3)
                    self.assertAlmostEqual(cam.azimuth, 60.0, places=3)
                    self.assertAlmostEqual(cam.center[0], 3.5, places=3)
                    # 标注恢复至 MeasureTool
                    self.assertAlmostEqual(mt.total_distance, 5.0, places=3)

                    # 分组显隐级联切换
                    set_group_visible(loaded, "g_sub", True, sv, report.loaded_layers)
                    self.assertTrue(sv.get_layer(png_rt).visible)
                    set_group_visible(loaded, "g_root", False, sv, report.loaded_layers)
                    self.assertFalse(sv.get_layer(png_rt).visible)
                finally:
                    mt.destroy()
                    sv.shutdown()

    def test_missing_source_placeholder_relink_and_invalid_annotation_hint(self):
        with tempfile.TemporaryDirectory(prefix="m15_relink_") as tmp:
            d = Path(tmp)
            pcd_path = d / "点云.pcd"
            stl_path = d / "壳体.stl"
            _write_ascii_pcd(pcd_path, [(i, 0, 0) for i in range(10)])
            _write_binary_stl(stl_path)

            proj = SceneProject(name="缺失重连测试")
            r_pcd = proj.add_resource(pcd_path, base_dir=d)
            r_stl = proj.add_resource(stl_path, base_dir=d)
            proj.add_layer_instance(r_pcd.resource_id, layer_id="l_pcd", order=0)
            proj.add_layer_instance(r_stl.resource_id, layer_id="l_stl", order=1)
            proj.annotations.append(
                AnnotationRecord(
                    annotation_id="ann_idx",
                    kind="point",
                    anchors=[
                        AnnotationAnchor(position=(8, 0, 0), layer_id="l_pcd", geometry_kind="point", geometry_index=8)
                    ],
                )
            )
            proj_file = d / "p.json"
            save_scene_project(proj, proj_file)

            # 删除 PCD 源，保留 STL
            pcd_path.unlink()

            with _force_no_vispy():
                sv = VispySceneView()
                try:
                    loaded, report = load_and_apply_scene_project(proj_file, sv)
                    self.assertEqual(len(report.missing_resources), 1)
                    self.assertIn("l_stl", report.loaded_layers)
                    self.assertNotIn("l_pcd", report.loaded_layers)
                    ph_pcd = next(p for p in report.placeholders if p.layer_id == "l_pcd")
                    self.assertEqual(ph_pcd.status, "missing")
                    self.assertFalse(loaded.annotations[0].valid)
                    self.assertTrue(report.invalid_annotations)

                    # 先重连到一个只有 3 个点的新 PCD -> 索引 #8 必须失效提示！
                    short_pcd = d / "short.pcd"
                    _write_ascii_pcd(short_pcd, [(0, 0, 0), (1, 0, 0), (2, 0, 0)])
                    rel1 = relink_resource(
                        loaded,
                        r_pcd.resource_id,
                        short_pcd,
                        scene_view=sv,
                        runtime_layer_map=report.loaded_layers,
                        base_dir=d,
                    )
                    self.assertEqual(rel1.relinked_layers, ["l_pcd"])
                    self.assertEqual(len(rel1.invalidated_annotations), 1)
                    self.assertFalse(loaded.annotations[0].valid)
                    self.assertIn("越界", loaded.annotations[0].invalid_reason)

                    # 再重连到一个 10 点的新 PCD -> 标注自动恢复有效！
                    full_pcd = d / "full.pcd"
                    _write_ascii_pcd(full_pcd, [(i, 0, 0) for i in range(10)])
                    rel2 = relink_resource(
                        loaded,
                        r_pcd.resource_id,
                        full_pcd,
                        scene_view=sv,
                        runtime_layer_map=report.loaded_layers,
                        base_dir=d,
                    )
                    self.assertEqual(rel2.restored_annotations, ["ann_idx"])
                    self.assertTrue(loaded.annotations[0].valid)
                    self.assertEqual(len(sv.layers()), 2)
                finally:
                    sv.shutdown()

    def test_security_escape_external_corrupt_and_atomic_save(self):
        with tempfile.TemporaryDirectory(prefix="m15_sec_") as tmp:
            root = Path(tmp)
            proj_dir = root / "project"
            outside_dir = root / "outside"
            proj_dir.mkdir()
            outside_dir.mkdir()
            secret_pcd = outside_dir / "secret.pcd"
            _write_ascii_pcd(secret_pcd, [(0, 0, 0), (1, 1, 1)])
            inside_pcd = proj_dir / "inside.pcd"
            _write_ascii_pcd(inside_pcd, [(0, 0, 0), (2, 2, 2)])

            with _force_no_vispy():
                sv = VispySceneView()
                try:
                    # 先挂载一个现有图层，确保后续损坏/逃逸工程不破坏用户现有场景
                    existing_asset = read_any_asset(inside_pcd)
                    existing_lid = sv.add_asset(existing_asset, name="已有图层")
                    self.assertEqual(len(sv.layers()), 1)

                    # 1. 损坏 JSON / 不支持版本不得破坏现有图层
                    corrupt_file = proj_dir / "corrupt.json"
                    corrupt_file.write_text("{bad json", encoding="utf-8")
                    with self.assertRaises(SceneProjectError):
                        load_and_apply_scene_project(corrupt_file, sv)
                    self.assertEqual(len(sv.layers()), 1)
                    self.assertEqual(sv.layers()[0].layer_id, existing_lid)

                    bad_ver = proj_dir / "bad_ver.json"
                    bad_ver.write_text(json.dumps({"schemaVersion": "9.0.0"}), encoding="utf-8")
                    with self.assertRaises(SceneProjectError) as ctx:
                        load_and_apply_scene_project(bad_ver, sv)
                    self.assertEqual(ctx.exception.code, "UNSUPPORTED_SCHEMA_VERSION")
                    self.assertEqual(len(sv.layers()), 1)

                    # 2. 相对路径逃逸（../outside/secret.pcd）和外部绝对路径默认被拦截
                    esc_proj = SceneProject(name="逃逸检测")
                    r_esc = esc_proj.add_resource("../outside/secret.pcd", resource_id="r_esc", format="pcd")
                    r_abs = esc_proj.add_resource(str(secret_pcd.resolve()), resource_id="r_abs", format="pcd")
                    esc_proj.add_layer_instance(r_esc.resource_id, layer_id="l_esc")
                    esc_proj.add_layer_instance(r_abs.resource_id, layer_id="l_abs")

                    rep_blocked = apply_scene_project(esc_proj, sv, base_dir=proj_dir)
                    self.assertEqual(len(rep_blocked.loaded_layers), 0)
                    self.assertEqual(len(rep_blocked.missing_resources), 2)
                    # 因全部失败，现有图层完好无损！
                    self.assertEqual(len(sv.layers()), 1)
                    self.assertEqual(sv.layers()[0].layer_id, existing_lid)

                    # 3. 宿主显式提供 external_path_resolver 后放行
                    rep_allowed = apply_scene_project(
                        esc_proj,
                        sv,
                        base_dir=proj_dir,
                        external_path_resolver=lambda r: secret_pcd if r.resource_id in ("r_esc", "r_abs") else None,
                    )
                    self.assertEqual(len(rep_allowed.loaded_layers), 2)

                    # 4. 禁止序列化 Python 活对象 / 循环分组
                    bad_proj = SceneProject(name="坏对象")
                    bad_proj.metadata["gpu_handle"] = object()
                    with self.assertRaises(SceneProjectError) as ctx:
                        bad_proj.to_dict()
                    self.assertEqual(ctx.exception.code, "UNSERIALIZABLE_OBJECT")

                    # 5. 原子保存失败不损坏旧文件
                    good_proj = SceneProject(name="原始完好工程")
                    target = proj_dir / "atomic.json"
                    save_scene_project(good_proj, target)
                    original_bytes = target.read_bytes()

                    with mock.patch("qfluentwidgets.components.vispy.scene_project.os.replace", side_effect=OSError("disk full")):
                        with self.assertRaises(OSError):
                            save_scene_project(SceneProject(name="新内容"), target)
                    self.assertEqual(target.read_bytes(), original_bytes)
                    # 临时文件已被清理
                    self.assertEqual(list(proj_dir.glob("*.tmp")), [])
                finally:
                    sv.shutdown()

    def test_capture_and_real_vispy_scene_view(self):
        with tempfile.TemporaryDirectory(prefix="m15_live_") as tmp:
            d = Path(tmp)
            pcd_p = d / "live.pcd"
            obj_p = d / "live.obj"
            _write_ascii_pcd(pcd_p, [(0, 0, 0), (1, 2, 3), (4, 5, 6)])
            obj_p.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")

            sv = VispySceneView()
            mt = MeasureTool(sv, unit="m")
            try:
                sv.add_asset(read_any_asset(pcd_p), name="PCD图层")
                sv.add_asset(read_any_asset(obj_p), name="OBJ图层")
                mt.add_point((0, 0, 0))
                mt.add_point((0, 3, 4))
                proj_file = d / "live.json"
                proj = capture_scene_project(sv, mt, name="实时场景", project_path=proj_file)
                save_scene_project(proj, proj_file)

                sv.clear_scene()
                mt.clear()
                _, report = load_and_apply_scene_project(proj_file, sv, mt)
                self.assertEqual(len(report.loaded_layers), 2)
                self.assertAlmostEqual(mt.total_distance, 5.0, places=3)
            finally:
                mt.destroy()
                sv.shutdown()


if __name__ == "__main__":
    unittest.main(verbosity=2)
