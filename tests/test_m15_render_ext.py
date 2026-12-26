# coding:utf-8
"""
M15 D 批渲染扩展测试：线框/实体模式、法线光照、标量场色阶条 ColorBar（离屏，stdlib unittest）

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    $env:PYTHONPATH=(Get-Location).Path
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m15_render_ext.py -v
"""

import os
from pathlib import Path
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from qfluentwidgets.components.vispy import ColorBar
from qfluentwidgets.components.vispy.scene_assets import (
    AssetFormat,
    ColorMode,
    ImagePlaneData,
    MeshData,
    PointCloudData,
    SceneAsset,
    SubMeshData,
)
from qfluentwidgets.components.vispy.scene_view import (
    VispySceneView,
    compute_lambertian_colors,
    sample_scalar_colormap,
    scalar_to_colormap_with_range,
)
from qfluentwidgets.components.vispy.vispy_visuals import MeshEntry


def _get_app():
    return QApplication.instance() or QApplication([])


def _make_mesh_asset(name: str = "box") -> SceneAsset:
    verts = np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [1.0, 1.0, 0.0],
            [0.0, 1.0, 2.0],
        ],
        dtype=np.float32,
    )
    faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
    return SceneAsset(
        asset_format=AssetFormat.STL,
        source=f"synthetic://{name}",
        name=name,
        payload=MeshData(submeshes=[SubMeshData(name=name, vertices=verts, faces=faces)]),
    )


def _make_pointcloud_asset(*, with_rgb: bool = True, with_intensity: bool = True, with_normals: bool = True) -> SceneAsset:
    xyz = np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 2.0],
            [0.0, 1.0, 4.0],
            [1.0, 1.0, 10.0],
        ],
        dtype=np.float32,
    )
    rgb = np.array(
        [
            [0.8, 0.2, 0.2],
            [0.2, 0.8, 0.2],
            [0.2, 0.2, 0.8],
            [0.8, 0.8, 0.2],
        ],
        dtype=np.float32,
    ) if with_rgb else None
    intensity = np.array([10.0, 25.0, 50.0, 100.0], dtype=np.float32) if with_intensity else None
    meta = {}
    if with_normals:
        meta["normals"] = np.array(
            [
                [0.0, 0.0, 1.0],
                [1.0, 0.0, 0.0],
                [0.0, 1.0, 0.0],
                [0.0, 0.0, -1.0],
            ],
            dtype=np.float32,
        )
    return SceneAsset(
        asset_format=AssetFormat.PCD,
        source="synthetic://pc",
        name="pc",
        payload=PointCloudData(xyz=xyz, rgb=rgb, intensity=intensity),
        metadata=meta,
    )


def _make_image_asset() -> SceneAsset:
    rgba = np.full((4, 4, 4), 200, dtype=np.uint8)
    return SceneAsset(
        asset_format=AssetFormat.IMAGE,
        source="synthetic://img",
        name="img",
        payload=ImagePlaneData(rgba=rgba, width=4, height=4, has_alpha=False),
    )


class TestM15RenderExt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_01_mesh_entry_render_mode_and_lighting_fallback(self):
        mesh = _make_mesh_asset()
        sm = mesh.payload.submeshes[0]
        with mock.patch("qfluentwidgets.components.vispy.vispy_visuals.VISPY_AVAILABLE", False):
            entry = MeshEntry(None, "v1", sm.vertices, sm.faces, render_mode="solid")
            self.assertEqual(entry.render_mode, "solid")
            self.assertFalse(entry.lighting_enabled)
            entry.set_render_mode("wireframe", color=(1, 0, 0, 1), width=2.0)
            self.assertEqual(entry.render_mode, "wireframe")
            self.assertEqual(entry.wireframe_width, 2.0)
            entry.set_render_mode("solid_wireframe")
            self.assertEqual(entry.render_mode, "solid_wireframe")
            entry.set_lighting(True, shading="flat", light_dir=(0, 1, 1))
            self.assertTrue(entry.lighting_enabled)
            self.assertEqual(entry.shading, "flat")
            self.assertEqual(entry.light_dir, (0.0, 1.0, 1.0))
            entry.set_lighting(False, shading="smooth")
            self.assertFalse(entry.lighting_enabled)
            self.assertEqual(entry.shading, "smooth")
            with self.assertRaises(ValueError):
                entry.set_render_mode("points_only")
            with self.assertRaises(ValueError):
                entry.set_lighting(True, shading="phong_invalid")

    def test_02_scene_view_wireframe_and_lighting_mesh(self):
        with mock.patch("qfluentwidgets.components.vispy.scene_view.VISPY_AVAILABLE", False):
            view = VispySceneView()
            try:
                mesh_lid = view.add_asset(_make_mesh_asset())
                pc_lid = view.add_asset(_make_pointcloud_asset(with_normals=False))
                info = view.get_layer(mesh_lid)
                self.assertEqual(info.render_mode, "solid")
                self.assertFalse(info.lighting_enabled)
                self.assertEqual(info.shading_mode, "smooth")

                self.assertTrue(view.set_render_mode(mesh_lid, "wireframe", color="#ff5500", width=1.8))
                self.assertEqual(view.get_layer(mesh_lid).render_mode, "wireframe")
                self.assertEqual(view.get_layer(mesh_lid).metadata["render_mode"], "wireframe")
                self.assertTrue(view.set_render_mode(mesh_lid, "solid_wireframe"))
                self.assertEqual(view.get_layer(mesh_lid).render_mode, "solid_wireframe")
                self.assertTrue(view.set_render_mode(mesh_lid, "solid"))
                self.assertEqual(view.get_layer(mesh_lid).render_mode, "solid")

                with self.assertRaises(ValueError):
                    view.set_render_mode(mesh_lid, "bad_mode")
                with self.assertRaises(ValueError):
                    view.set_render_mode(pc_lid, "wireframe")

                self.assertTrue(view.set_lighting(mesh_lid, True, shading="flat", light_dir=(1.0, 2.0, 3.0)))
                info_lit = view.get_layer(mesh_lid)
                self.assertTrue(info_lit.lighting_enabled)
                self.assertEqual(info_lit.shading_mode, "flat")
                self.assertEqual(info_lit.metadata["light_dir"], [1.0, 2.0, 3.0])

                self.assertTrue(view.set_lighting(mesh_lid, False, shading="none"))
                info_unlit = view.get_layer(mesh_lid)
                self.assertFalse(info_unlit.lighting_enabled)
                self.assertEqual(info_unlit.shading_mode, "none")

                # 无效图层返回 False
                self.assertFalse(view.set_render_mode("missing", "wireframe"))
                self.assertFalse(view.set_lighting("missing", True))
            finally:
                view.shutdown()

    def test_03_pointcloud_lambertian_lighting_no_mutation(self):
        base = np.ones((2, 4), dtype=np.float32)
        normals = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0]], dtype=np.float32)
        lit = compute_lambertian_colors(base, normals, light_dir=(0.0, 0.0, 1.0), ambient=0.25)
        np.testing.assert_allclose(base, np.ones((2, 4), dtype=np.float32))
        np.testing.assert_allclose(lit[0, :3], [1.0, 1.0, 1.0], atol=1e-5)
        np.testing.assert_allclose(lit[1, :3], [0.25, 0.25, 0.25], atol=1e-5)
        np.testing.assert_allclose(lit[:, 3], [1.0, 1.0], atol=1e-5)

        with mock.patch("qfluentwidgets.components.vispy.scene_view.VISPY_AVAILABLE", False):
            view = VispySceneView()
            try:
                pc_n = view.add_asset(_make_pointcloud_asset(with_normals=True))
                pc_no = view.add_asset(_make_pointcloud_asset(with_normals=False))
                img_lid = view.add_asset(_make_image_asset())

                orig_rgb = view._layers[pc_n].asset.payload.rgb.copy()
                self.assertTrue(view.set_lighting(pc_n, True, light_dir=(0.0, 0.0, 1.0), ambient=0.2))
                self.assertTrue(view.get_layer(pc_n).lighting_enabled)
                # 原始 RGB 未被修改
                np.testing.assert_array_equal(view._layers[pc_n].asset.payload.rgb, orig_rgb)
                # 垂直于光线的点比平行于光线的点更暗
                disp = view._layers[pc_n].active_display_colors
                self.assertLess(float(disp[1, 1]), float(orig_rgb[1, 1]))
                self.assertAlmostEqual(float(disp[0, 0]), float(orig_rgb[0, 0]), places=5)

                # 关闭光照恢复原始亮度
                self.assertTrue(view.set_lighting(pc_n, False))
                self.assertFalse(view.get_layer(pc_n).lighting_enabled)
                np.testing.assert_allclose(view._layers[pc_n].active_display_colors[:, :3], orig_rgb, atol=1e-5)

                with self.assertRaises(ValueError):
                    view.set_lighting(pc_no, True)
                with self.assertRaises(ValueError):
                    view.set_lighting(img_lid, True)
            finally:
                view.shutdown()

    def test_04_scalar_colormap_parity_and_colorbar_sync(self):
        vals = np.array([0.0, 2.5, 5.0, 7.5, 10.0], dtype=np.float32)
        rgba, vmin, vmax = scalar_to_colormap_with_range(vals)
        self.assertAlmostEqual(vmin, 0.0, places=5)
        self.assertAlmostEqual(vmax, 10.0, places=5)
        for i, t in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
            r, g, b = sample_scalar_colormap(t)
            np.testing.assert_allclose(rgba[i, :3], [r, g, b], atol=1e-5)

        with mock.patch("qfluentwidgets.components.vispy.scene_view.VISPY_AVAILABLE", False):
            view = VispySceneView()
            cb = ColorBar(view, orientation="vertical", unit="m")
            try:
                # 空场景无标量范围
                self.assertFalse(cb.has_active_range)

                # 有 RGB 的点云默认 ORIGINAL -> 无标量范围
                pc_lid = view.add_asset(_make_pointcloud_asset(with_rgb=True, with_intensity=True))
                self.assertFalse(cb.has_active_range)

                # 切换 HEIGHT -> 自动同步 [0.0, 10.0]
                view.set_color_mode(pc_lid, ColorMode.HEIGHT)
                self.assertTrue(cb.has_active_range)
                self.assertAlmostEqual(cb.vmin, 0.0, places=5)
                self.assertAlmostEqual(cb.vmax, 10.0, places=5)
                self.assertIn("高程", cb.label)

                # 切换 INTENSITY -> 自动同步 [10.0, 100.0]
                view.set_color_mode(pc_lid, ColorMode.INTENSITY)
                self.assertAlmostEqual(cb.vmin, 10.0, places=5)
                self.assertAlmostEqual(cb.vmax, 100.0, places=5)
                self.assertIn("强度", cb.label)

                # 渲染垂直与水平模式不崩溃
                for orient in ("vertical", "horizontal"):
                    cb.set_orientation(orient)
                    cb.resize(cb.minimumSize())
                    img = QImage(cb.size(), QImage.Format_ARGB32)
                    img.fill(0)
                    cb.render(img)

                # 切换 SOLID -> 清空标量范围
                view.set_color_mode(pc_lid, ColorMode.SOLID, color=(1.0, 0.0, 0.0, 1.0))
                self.assertFalse(cb.has_active_range)

                # 网格切换 HEIGHT -> 同步 [0.0, 2.0]
                mesh_lid = view.add_asset(_make_mesh_asset())
                view.select_layer(mesh_lid)
                self.assertFalse(cb.has_active_range)
                view.set_color_mode(mesh_lid, ColorMode.HEIGHT)
                self.assertTrue(cb.has_active_range)
                self.assertAlmostEqual(cb.vmin, 0.0, places=5)
                self.assertAlmostEqual(cb.vmax, 2.0, places=5)

                # 解绑安全
                cb.unbind_scene()
                cb.set_range(-5.0, 5.0, label="温度", unit="°C")
                self.assertEqual(cb.vmin, -5.0)
                self.assertEqual(cb.vmax, 5.0)
                cb.clear_range()
                self.assertFalse(cb.has_active_range)
            finally:
                cb.unbind_scene()
                cb.close()
                view.shutdown()


if __name__ == "__main__":
    unittest.main()
