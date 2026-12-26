# coding:utf-8
"""
M15 真实表面拾取与测量交互回归测试（离屏，stdlib unittest）

覆盖 M15.2 与 M15.4 B / D 批次：
- 纯几何求交：AABB、向量化 Möller–Trumbore、双面/背面剔除、非均匀缩放法向量逆转置
- 屏幕坐标/多 DPR/Y 翻转、透视与正交投影（含真实 VispySceneView TurntableCamera 数值一致性）
- 双层遮挡、隐藏/不可选/透明层规则、空白未命中绝不静默回退 Z=0
- 剖切面穿透命中后层、点云屏幕像素半径拾取、原始索引保留、粗层近似与精细请求标记
- 相机版本过期丢弃、降级模式安全返回
- MeasureTool 向后兼容性、单位换算与来源、夹角/面积测量（共面与自交警告）
- 三维标注序列化与失效校验、TransformGizmo 变换与撤销/重做
- 框选/多选、多视口联动（含顶视保持朝向、防重入与销毁自动解绑）
- ViewportInteractionController 事件编排与独立示例冒烟测试

运行：
    $env:QT_QPA_PLATFORM='offscreen'
    $env:PYTHONPATH=(Get-Location).Path
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m15_pick.py -v
"""

import contextlib
import importlib.util
import math
import os
from pathlib import Path
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from qfluentwidgets.components.vispy.measure_tool import (
    MeasureTool,
    compute_angle_measurement,
    compute_polygon_area_measurement,
    qt_to_viewport_coords,
    unproject_screen_point_to_plane,
)
from qfluentwidgets.components.vispy.scene_assets import (
    AssetFormat,
    ColorMode,
    ImagePlaneData,
    LayerTransform,
    MeshData,
    PointCloudData,
    SceneAsset,
    SubMeshData,
)
from qfluentwidgets.components.vispy.scene_interaction import (
    Annotation3D,
    AnnotationManager,
    ClipPlaneController,
    MultiViewportSync,
    TransformGizmoController,
    ViewportInteractionController,
)
from qfluentwidgets.components.vispy.scene_view import VispySceneView
from qfluentwidgets.components.vispy.surface_picker import (
    ClipPlane,
    PickMode,
    PickOptions,
    PickPrecision,
    Ray,
    SurfacePicker,
    build_ray_from_camera_params,
    pick_image_plane_ray,
    pick_mesh_ray,
    pick_pointcloud_screen,
    project_points_with_camera_params,
    qt_to_viewport_xy,
    ray_aabb_intersect,
    ray_plane_z_intersect,
    ray_triangles_intersect,
    screen_to_world_ray,
    transform_normal_to_world,
)


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush_events(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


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


def _make_camera_params(
    *,
    vp_w: float = 800.0,
    vp_h: float = 600.0,
    origin=(0.0, 0.0, 10.0),
    right=(1.0, 0.0, 0.0),
    up=(0.0, 1.0, 0.0),
    back=(0.0, 0.0, 1.0),
    fov: float = 45.0,
    scale_factor: float = 10.0,
    distance: float = 10.0,
):
    is_ortho = fov <= 1e-6
    aspect = vp_w / vp_h
    half_h = scale_factor * 0.5 if is_ortho else math.tan(math.radians(fov) * 0.5)
    return {
        "vp_w": float(vp_w),
        "vp_h": float(vp_h),
        "is_ortho": is_ortho,
        "fov": float(fov),
        "distance": float(distance),
        "scale_factor": float(scale_factor),
        "aspect": aspect,
        "half_w": half_h * aspect,
        "half_h": half_h,
        "origin": np.asarray(origin, dtype=np.float64),
        "right": np.asarray(right, dtype=np.float64),
        "up": np.asarray(up, dtype=np.float64),
        "back": np.asarray(back, dtype=np.float64),
    }


def _make_quad_asset(name: str, z: float = 0.0, half: float = 1.0, color=(0.8, 0.8, 0.8, 1.0), translucent=False):
    verts = np.array(
        [
            [-half, -half, z],
            [half, -half, z],
            [half, half, z],
            [-half, half, z],
        ],
        dtype=np.float32,
    )
    faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
    return SceneAsset(
        asset_format=AssetFormat.STL,
        source=f"mem://{name}",
        name=name,
        payload=MeshData(submeshes=[SubMeshData(name=name, vertices=verts, faces=faces, color=color, translucent=translucent)]),
    )


def _make_pc_asset(name: str, pts, *, sample_step: int = 1, metadata=None):
    return SceneAsset(
        asset_format=AssetFormat.PCD,
        source=f"mem://{name}",
        name=name,
        payload=PointCloudData(
            xyz=np.asarray(pts, dtype=np.float32),
            sample_step=sample_step,
            raw_point_count=len(pts) * sample_step,
        ),
        metadata=dict(metadata or {}),
    )


class TestM15SurfacePicking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    # ------------------------------------------------------------------
    # 1. 纯几何求交与坐标变换
    # ------------------------------------------------------------------
    def test_01_ray_aabb_and_triangle_analytical(self):
        hit_box = ray_aabb_intersect((0, 0, 5), (0, 0, -1), (-1, -1, -1), (1, 1, 1))
        self.assertIsNotNone(hit_box)
        self.assertAlmostEqual(hit_box[0], 4.0, places=6)
        self.assertAlmostEqual(hit_box[1], 6.0, places=6)
        self.assertIsNone(ray_aabb_intersect((5, 0, 5), (0, 0, -1), (-1, -1, -1), (1, 1, 1)))
        # 射线完全背离包围盒
        self.assertIsNone(ray_aabb_intersect((0, 0, 5), (0, 0, 1), (-1, -1, -1), (1, 1, 1)))

        verts = np.array([[0, 0, 0], [2, 0, 0], [0, 2, 0]], dtype=np.float64)
        faces = np.array([[0, 1, 2]], dtype=np.int32)
        res = ray_triangles_intersect((0.5, 0.5, 3.0), (0, 0, -1), verts, faces)
        self.assertIsNotNone(res)
        fidx, t, bary, pos, norm = res
        self.assertEqual(fidx, 0)
        self.assertAlmostEqual(t, 3.0, places=6)
        np.testing.assert_allclose(pos, [0.5, 0.5, 0.0], atol=1e-6)
        np.testing.assert_allclose(norm, [0.0, 0.0, 1.0], atol=1e-6)
        np.testing.assert_allclose(bary, [0.5, 0.25, 0.25], atol=1e-6)

        # 背面剔除：从下方打入
        self.assertIsNone(ray_triangles_intersect((0.5, 0.5, -3.0), (0, 0, 1), verts, faces, backface_culling=True))
        self.assertIsNotNone(ray_triangles_intersect((0.5, 0.5, -3.0), (0, 0, 1), verts, faces, backface_culling=False))
        # 平行射线不产生伪点
        self.assertIsNone(ray_triangles_intersect((0.5, 0.5, 0.0), (1, 0, 0), verts, faces))
        plane_miss = ray_plane_z_intersect(Ray((0, 0, 1), (1, 0, 0)), plane_z=0.0)
        self.assertFalse(plane_miss.hit)
        self.assertEqual(plane_miss.reason, "parallel_ray")

    def test_02_nonuniform_scale_normal_and_distance(self):
        # 局部斜面：法向量归一化为 (1, 0, 1)/sqrt(2)
        verts = np.array([[0, -1, 1], [1, -1, 0], [1, 1, 0], [0, 1, 1]], dtype=np.float64)
        faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
        # 非均匀缩放 (2, 1, 0.5) + 平移 (1, 2, 3)
        mat = np.array(
            [
                [2.0, 0.0, 0.0, 1.0],
                [0.0, 1.0, 0.0, 2.0],
                [0.0, 0.0, 0.5, 3.0],
                [0.0, 0.0, 0.0, 1.0],
            ],
            dtype=np.float64,
        )
        # 局部点 (0.5, 0, 0.5) -> 世界点 (2.0, 2.0, 3.25)
        ray = Ray(origin=(2.0, 2.0, 10.0), direction=(0.0, 0.0, -1.0))
        res = pick_mesh_ray(ray, verts, faces, model_matrix=mat, layer_id="slope")
        self.assertTrue(res.hit)
        self.assertEqual(res.layer_id, "slope")
        np.testing.assert_allclose(res.position, [2.0, 2.0, 3.25], atol=1e-6)
        self.assertAlmostEqual(res.distance, 6.75, places=6)
        # 逆转置法向量：inv_t diag(0.5, 1, 2) @ (1, 0, 1) -> (0.5, 0, 2) 归一化
        expected_n = np.array([0.5, 0.0, 2.0])
        expected_n /= np.linalg.norm(expected_n)
        np.testing.assert_allclose(res.normal, expected_n, atol=1e-6)
        # 独立验证工具函数
        wn = transform_normal_to_world((1, 0, 1), mat)
        np.testing.assert_allclose(wn, expected_n, atol=1e-6)
        # 奇异矩阵安全返回 miss
        singular = np.diag([1.0, 0.0, 1.0, 1.0])
        self.assertFalse(pick_mesh_ray(ray, verts, faces, model_matrix=singular).hit)

    def test_03_dpr_yflip_perspective_and_ortho_real_vispy_camera(self):
        # 多 DPR 与 Y 翻转约定
        self.assertEqual(qt_to_viewport_xy(100, 50, 800, 600, 2.0, origin_top_left=False), (200.0, 1100.0))
        self.assertEqual(qt_to_viewport_xy(100, 50, 800, 600, 2.0, origin_top_left=True), (200.0, 100.0))
        self.assertEqual(qt_to_viewport_coords(100, 50, 800, 600, 1.5), (150.0, 825.0))

        # 通用 screen_to_world_ray 纯函数
        ray = screen_to_world_ray(
            100,
            150,
            400,
            300,
            lambda pt4: (pt4[0] / 10.0, pt4[1] / 10.0, 5.0 - 10.0 * pt4[2], 1.0),
            device_pixel_ratio=1.0,
        )
        self.assertIsNotNone(ray)
        np.testing.assert_allclose(ray.origin, [10.0, 15.0, 5.0], atol=1e-6)
        np.testing.assert_allclose(ray.direction, [0.0, 0.0, -1.0], atol=1e-6)

        # 真实 VispySceneView 透视与正交投影一致性
        sv = VispySceneView()
        try:
            sv.resize(640, 480)
            sv.show()
            _flush_events(20)
            if sv.is_degraded:
                self.skipTest("Vispy 未安装")

            sv.add_asset(_make_quad_asset("rear", z=0.0, half=3.0))
            sv.add_asset(_make_quad_asset("front", z=1.5, half=1.0))
            picker = SurfacePicker(sv)

            # 透视模式：中心命中 front，空白角点返回 miss 且绝不回退 Z=0
            sv.set_camera_state(center=(0, 0, 0), distance=10.0, elevation=90.0, azimuth=0.0, fov=45.0)
            _flush_events(10)
            r_persp = picker.pick_from_screen(320.0, 240.0, PickOptions(mode=PickMode.MESH))
            self.assertTrue(r_persp.hit)
            np.testing.assert_allclose(r_persp.position, [0.0, 0.0, 1.5], atol=1e-4)
            self.assertAlmostEqual(r_persp.distance, 8.5, places=3)
            r_miss_p = picker.pick_from_screen(5.0, 5.0, PickOptions(mode=PickMode.MESH))
            self.assertFalse(r_miss_p.hit)
            self.assertEqual(r_miss_p.precision, PickPrecision.NONE)
            self.assertIsNone(r_miss_p.position)

            # 正交模式（fov=0，显式设置足够大的 scale_factor 以验证外部空白 miss）
            sv.set_camera_state(center=(0, 0, 0), distance=10.0, elevation=90.0, azimuth=0.0, fov=0.0)
            sv.canvas.set_camera_state(scale_factor=10.0)
            _flush_events(10)
            r_ortho = picker.pick_from_screen(320.0, 240.0, PickOptions(mode=PickMode.MESH))
            self.assertTrue(r_ortho.hit)
            np.testing.assert_allclose(r_ortho.position, [0.0, 0.0, 1.5], atol=1e-4)
            r_miss_o = picker.pick_from_screen(5.0, 5.0, PickOptions(mode=PickMode.MESH))
            self.assertFalse(r_miss_o.hit)
            self.assertEqual(r_miss_o.precision, PickPrecision.NONE)
            self.assertIsNone(r_miss_o.position)
        finally:
            sv.shutdown()

    # ------------------------------------------------------------------
    # 2. 遮挡、可见性、透明、剖切与图片平面
    # ------------------------------------------------------------------
    def test_04_occlusion_visibility_translucent_clip_and_image(self):
        with _force_no_vispy():
            sv = VispySceneView()
            picker = SurfacePicker(sv)
            picker.set_camera_params_provider(lambda: _make_camera_params(origin=(0, 0, 10), fov=45.0))
            try:
                lid_rear = sv.add_asset(_make_quad_asset("rear", z=0.0, half=2.0))
                lid_front = sv.add_asset(_make_quad_asset("front", z=1.5, half=1.2))
                lid_glass = sv.add_asset(_make_quad_asset("glass", z=3.0, half=1.5, color=(0.5, 0.9, 1.0, 0.4), translucent=True))
                corners = np.array([[4.0, -1.0, 0.5], [6.0, -1.0, 0.5], [6.0, 1.0, 0.5], [4.0, 1.0, 0.5]], dtype=np.float32)
                lid_img = sv.add_asset(
                    SceneAsset(
                        asset_format=AssetFormat.IMAGE,
                        source="mem://img",
                        name="img",
                        payload=ImagePlaneData(rgba=np.zeros((4, 4, 4), dtype=np.uint8), width=4, height=4, corners=corners),
                    )
                )

                # 默认跳过透明层，命中 front
                r1 = picker.pick_from_screen(400.0, 300.0)
                self.assertTrue(r1.hit)
                self.assertEqual(r1.layer_id, lid_front)
                self.assertAlmostEqual(r1.position[2], 1.5, places=5)

                # 显式允许透明层，命中 glass
                r2 = picker.pick_from_screen(400.0, 300.0, PickOptions(include_translucent=True))
                self.assertTrue(r2.hit)
                self.assertEqual(r2.layer_id, lid_glass)
                self.assertTrue(r2.translucent)

                # 隐藏 front 后穿透到 rear
                sv.set_layer_visible(lid_front, False)
                r3 = picker.pick_from_screen(400.0, 300.0)
                self.assertTrue(r3.hit)
                self.assertEqual(r3.layer_id, lid_rear)

                # 恢复可见但标记不可选，同样命中 rear
                sv.set_layer_visible(lid_front, True)
                picker.set_layer_pickable(lid_front, False)
                r4 = picker.pick_from_screen(400.0, 300.0)
                self.assertEqual(r4.layer_id, lid_rear)
                picker.set_layer_pickable(lid_front, True)

                # 剖切面（保留 Z <= 1.0）：跳过 front(z=1.5)，穿透命中 rear(z=0.0)
                picker.set_clip_planes([ClipPlane(point=(0, 0, 1.0), normal=(0, 0, -1), name="top_cut")])
                r5 = picker.pick_from_screen(400.0, 300.0)
                self.assertTrue(r5.hit)
                self.assertEqual(r5.layer_id, lid_rear)
                # 若连 rear 也被剖切掉，则返回 clipped miss（绝不回退 Z=0）
                picker.set_clip_planes([ClipPlane(point=(0, 0, -1.0), normal=(0, 0, -1), name="cut_all")])
                r6 = picker.pick_from_screen(400.0, 300.0)
                self.assertFalse(r6.hit)
                self.assertEqual(r6.reason, "clipped")
                picker.clear_clip_planes()

                # 图片平面双三角形精确命中
                img_ray = Ray(origin=(5.0, 0.0, 5.0), direction=(0.0, 0.0, -1.0))
                r_img = pick_image_plane_ray(img_ray, corners, layer_id=lid_img)
                self.assertTrue(r_img.hit)
                self.assertEqual(r_img.meta.get("geometry_kind"), "image_plane")
                np.testing.assert_allclose(r_img.position, [5.0, 0.0, 0.5], atol=1e-6)

                # 运行时改为半透明 SOLID 颜色后，也自动识别透明层
                sv.set_color_mode(lid_front, ColorMode.SOLID, color=(1.0, 0.2, 0.2, 0.35))
                r7 = picker.pick_from_screen(400.0, 300.0, PickOptions(include_translucent=False))
                self.assertEqual(r7.layer_id, lid_rear)
            finally:
                picker.destroy()
                sv.shutdown()

    # ------------------------------------------------------------------
    # 3. 点云拾取（半径、深度消歧、原始索引、粗层近似）与相机版本
    # ------------------------------------------------------------------
    def test_05_pointcloud_radius_depth_raw_index_and_coarse(self):
        params = _make_camera_params(vp_w=800, vp_h=600, origin=(0, 0, 10), fov=45.0)
        proj_fn = lambda pts: project_points_with_camera_params(pts, params)

        # 前后重叠两点（屏幕均在中心 (400, 300)），应选中更靠前 z=2.0
        pts = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 2.0], [3.0, 3.0, 0.0]], dtype=np.float32)
        ray = build_ray_from_camera_params(400.0, 300.0, params)
        r = pick_pointcloud_screen(
            400.0,
            300.0,
            pts,
            proj_fn,
            layer_id="pc1",
            world_ray=ray,
            radius_px=6.0,
            sample_step=3,
            is_coarse=True,
        )
        self.assertTrue(r.hit)
        self.assertEqual(r.primitive_index, 1)
        self.assertEqual(r.raw_point_index, 3)  # index 1 * sample_step 3
        self.assertTrue(r.approximate)
        self.assertEqual(r.precision, PickPrecision.APPROXIMATE)
        self.assertTrue(r.refine_requested)

        # 显式 original_indices 优先
        r_orig = pick_pointcloud_screen(
            400.0,
            300.0,
            pts,
            proj_fn,
            layer_id="pc1",
            world_ray=ray,
            radius_px=6.0,
            original_indices=[10, 42, 99],
        )
        self.assertEqual(r_orig.raw_point_index, 42)
        self.assertFalse(r_orig.approximate)

        # 超出像素半径严格拒绝
        r_far = pick_pointcloud_screen(450.0, 300.0, pts, proj_fn, world_ray=ray, radius_px=5.0)
        self.assertFalse(r_far.hit)
        self.assertEqual(r_far.reason, "miss")

        # 相机版本过期丢弃 & 降级无画布返回
        with _force_no_vispy():
            sv = VispySceneView()
            picker = SurfacePicker(sv)
            try:
                sv.add_asset(_make_pc_asset("pc", pts))
                v0 = picker.camera_version
                r_deg = picker.pick_from_screen(400.0, 300.0)
                self.assertFalse(r_deg.hit)
                self.assertEqual(r_deg.reason, "degraded_no_canvas")

                sv.set_camera_state(distance=20.0)
                self.assertGreater(picker.camera_version, v0)
                r_stale = picker.pick_from_screen(400.0, 300.0, PickOptions(require_camera_version=v0))
                self.assertFalse(r_stale.hit)
                self.assertEqual(r_stale.reason, "stale_camera")
            finally:
                picker.destroy()
                sv.shutdown()

    # ------------------------------------------------------------------
    # 4. MeasureTool 兼容性、单位换算、角度与面积（共面/自交警告）
    # ------------------------------------------------------------------
    def test_06_measure_tool_angle_area_units_and_compat(self):
        # 角度纯函数
        ang90 = compute_angle_measurement((1, 0, 0), (0, 0, 0), (0, 1, 0))
        self.assertTrue(ang90.valid)
        self.assertAlmostEqual(ang90.angle_deg, 90.0, places=5)
        ang_bad = compute_angle_measurement((0, 0, 0), (0, 0, 0), (1, 0, 0))
        self.assertFalse(ang_bad.valid)
        self.assertTrue(ang_bad.warning)

        # 面积纯函数：共面矩形、非共面轮廓、自交蝴蝶结轮廓
        rect = compute_polygon_area_measurement([(0, 0, 0), (3, 0, 0), (3, 2, 0), (0, 2, 0)])
        self.assertAlmostEqual(rect.area, 6.0, places=5)
        self.assertAlmostEqual(rect.perimeter, 10.0, places=5)
        self.assertTrue(rect.is_coplanar)
        self.assertFalse(rect.has_self_intersection)
        self.assertEqual(rect.warnings, [])

        skew = compute_polygon_area_measurement([(0, 0, 0), (2, 0, 0), (2, 2, 1.5), (0, 2, 0)])
        self.assertFalse(skew.is_coplanar)
        self.assertTrue(any("非共面" in w for w in skew.warnings))

        bowtie = compute_polygon_area_measurement([(0, 0, 0), (2, 2, 0), (2, 0, 0), (0, 2, 0)])
        self.assertTrue(bowtie.has_self_intersection)
        self.assertTrue(any("自交" in w for w in bowtie.warnings))

        # MeasureTool 集成 + 单位换算与 M7 兼容
        with _force_no_vispy():
            sv = VispySceneView()
            tool = MeasureTool(sv, unit="mm", unit_scale=1000.0, unit_source="config", pick_mode="surface")
            try:
                sv.add_asset(_make_quad_asset("m", z=1.0, half=2.0))
                tool.picker.set_camera_params_provider(lambda: _make_camera_params(origin=(0, 0, 10), fov=45.0))
                self.assertEqual(tool.pick_mode, PickMode.SURFACE)
                self.assertEqual(tool.unit_display, "mm")

                r = tool.add_picked_point_from_screen(400.0, 300.0)
                self.assertTrue(r.hit)
                self.assertEqual(len(tool.points), 1)
                self.assertAlmostEqual(tool.points[0].position[2], 1.0, places=5)

                # 未命中绝不加点
                r_miss = tool.add_picked_point_from_screen(5.0, 5.0)
                self.assertFalse(r_miss.hit)
                self.assertEqual(len(tool.points), 1)

                tool.add_point((2.0, 0.0, 1.0))
                self.assertAlmostEqual(tool.total_distance, 2.0, places=5)
                self.assertEqual(tool.format_distance(tool.total_distance), "2000.000 mm")

                # 清空单位后显示“场景单位”
                tool.set_unit("", scale=1.0)
                self.assertEqual(tool.unit_display, "场景单位")

                # 原水平面 pick_from_screen 在降级下仍返回 None
                self.assertIsNone(tool.pick_from_screen(400, 300))

                # 面积模式 summary
                tool.clear()
                tool.set_measurement_mode("area")
                for p in ((0, 0, 0), (2, 0, 0), (2, 3, 0), (0, 3, 0)):
                    tool.add_point(p)
                s = tool.summary()
                self.assertAlmostEqual(s["area"].area, 6.0, places=5)
                self.assertIn("场景单位²", s["formatted_area"])
            finally:
                tool.destroy()
                sv.shutdown()

    # ------------------------------------------------------------------
    # 5. 三维标注、剖切控制器、变换操控器、框选与多选
    # ------------------------------------------------------------------
    def test_07_annotations_clip_gizmo_and_box_select(self):
        with _force_no_vispy():
            sv = VispySceneView()
            picker = SurfacePicker(sv)
            picker.set_camera_params_provider(lambda: _make_camera_params(origin=(0, 0, 10), fov=45.0))
            ann_mgr = AnnotationManager(sv)
            clip_ctrl = ClipPlaneController(sv, picker)
            gizmo = TransformGizmoController(sv)
            try:
                lid_mesh = sv.add_asset(_make_quad_asset("box", z=0.0, half=1.0))
                lid_pc = sv.add_asset(_make_pc_asset("pc", [[-0.5, 0.0, 0.5], [0.5, 0.0, 0.5], [5.0, 5.0, 0.5]]))

                # 框选中心区域：应选中 mesh 4 个顶点和 pc 2 个点，排除 (5, 5, 0.5)
                box = picker.box_select(200, 150, 600, 450)
                self.assertEqual(set(box.layer_ids), {lid_mesh, lid_pc})
                self.assertEqual(box.layer_hits[lid_pc], [0, 1])

                # 剖切排除 X > 0，框选 pc 仅剩索引 0
                clip_ctrl.set_axis_plane("x", 0.0, name="cut_x", flip=True, enabled=True)
                box2 = picker.box_select(200, 150, 600, 450)
                self.assertEqual(box2.layer_hits[lid_pc], [0])
                # 序列化往返
                raw_clips = clip_ctrl.to_list()
                clip_ctrl.clear()
                clip_ctrl.load_list(raw_clips)
                self.assertEqual(len(clip_ctrl.planes()), 1)
                clip_ctrl.clear()

                # 三维标注序列化与失效校验
                hit = picker.pick_from_screen(400, 300)
                a1 = ann_mgr.add_from_pick("检查点", hit)
                self.assertIsNotNone(a1)
                a2 = ann_mgr.add_annotation("越界索引", (0, 0, 0), layer_id=lid_pc, primitive_index=999)
                self.assertEqual(ann_mgr.validate_against_scene(sv), 1)
                self.assertFalse(ann_mgr.get(a1.annotation_id).stale)
                self.assertTrue(ann_mgr.get(a2.annotation_id).stale)

                serialized = ann_mgr.to_list()
                ann_mgr.clear()
                ann_mgr.load_list(serialized)
                self.assertEqual(len(ann_mgr.annotations()), 2)
                ann_mgr.remove_annotation(a2.annotation_id)
                self.assertEqual(len(ann_mgr.annotations()), 1)
                # 标注不影响 fit_visible
                sv.remove_layer(lid_pc)
                sv.fit_visible()
                np.testing.assert_allclose(sv.camera_state.center, [0.0, 0.0, 0.0], atol=1e-4)

                # 变换操控器 + 撤销/重做
                self.assertTrue(gizmo.attach_layer(lid_mesh))
                gizmo.apply_axis_delta("x", 2.0, mode="translate")
                gizmo.apply_axis_delta("z", 30.0, mode="rotate")
                gizmo.apply_axis_delta("y", 1.0, mode="scale")
                info = sv.get_layer(lid_mesh)
                self.assertAlmostEqual(info.transform.position[0], 2.0, places=5)
                self.assertAlmostEqual(info.transform.rotation_deg[2], 30.0, places=5)
                self.assertAlmostEqual(info.transform.scale[1], 2.0, places=5)
                self.assertTrue(gizmo.undo())
                self.assertAlmostEqual(sv.get_layer(lid_mesh).transform.scale[1], 1.0, places=5)
                self.assertTrue(gizmo.redo())
                self.assertAlmostEqual(sv.get_layer(lid_mesh).transform.scale[1], 2.0, places=5)
            finally:
                gizmo.destroy()
                clip_ctrl.destroy()
                ann_mgr.destroy()
                picker.destroy()
                sv.shutdown()

    # ------------------------------------------------------------------
    # 6. 多视口联动与 ViewportInteractionController
    # ------------------------------------------------------------------
    def test_08_multi_viewport_sync_and_interaction_controller(self):
        with _force_no_vispy():
            v_main = VispySceneView()
            v_top = VispySceneView()
            sync = MultiViewportSync(sync_camera=True, sync_selection=True, sync_visibility=True)
            picker = SurfacePicker(v_main)
            picker.set_camera_params_provider(lambda: _make_camera_params(origin=(0, 0, 10), fov=45.0))
            tool = MeasureTool(v_main, unit="m", pick_mode="surface")
            tool._picker = picker
            ann_mgr = AnnotationManager(v_main)
            ctrl = ViewportInteractionController(
                v_main,
                picker=picker,
                measure_tool=tool,
                annotation_manager=ann_mgr,
                hover_interval_ms=0,
            )
            try:
                l1 = v_main.add_asset(_make_quad_asset("a", z=0.0, half=1.5))
                l2 = v_main.add_asset(_make_quad_asset("b", z=1.0, half=0.8))
                v_top.add_asset(_make_quad_asset("a", z=0.0, half=1.5))
                v_top.add_asset(_make_quad_asset("b", z=1.0, half=0.8))
                v_top.set_view("top")

                sync.add_viewport(v_main, sync_orientation=True, sync_zoom=True)
                sync.add_viewport(v_top, sync_orientation=False, sync_zoom=True)

                # 主视口改动相机 -> 从视口同步 center 与 distance，但保留 top 仰角 90°
                v_main.set_camera_state(center=(3.0, 4.0, 1.0), distance=25.0, elevation=25.0, azimuth=60.0)
                np.testing.assert_allclose(v_top.camera_state.center, [3.0, 4.0, 1.0], atol=1e-4)
                self.assertAlmostEqual(v_top.camera_state.distance, 25.0, places=4)
                self.assertAlmostEqual(v_top.camera_state.elevation, 90.0, places=4)

                # 显隐联动
                v_main.set_layer_visible(l2, False)
                self.assertFalse(v_top.get_layer(l2).visible)
                v_main.set_layer_visible(l2, True)

                # 点击多选 & 过期请求计数（x=320 落在 l1[-1.5,1.5] 内但避开 l2[-0.8,0.8]）
                ctrl.set_mode("select")
                ctrl.handle_click(400, 300)
                self.assertEqual(picker.selected_layers, [l2])
                ctrl.handle_click(320, 300, modifiers=Qt.ShiftModifier)
                self.assertEqual(set(picker.selected_layers), {l1, l2})
                ctrl.handle_click(400, 300, modifiers=Qt.ControlModifier)
                self.assertEqual(picker.selected_layers, [l1])

                old_ver = picker.camera_version
                v_main.set_camera_state(distance=30.0)
                stale_res = ctrl.handle_click(400, 300, expected_camera_version=old_ver)
                self.assertEqual(stale_res.reason, "stale_camera")
                self.assertEqual(ctrl.discarded_stale_count, 1)

                # 标注模式
                ctrl.set_mode("annotate")
                ctrl.handle_click(400, 300, annotation_text="缺陷A")
                self.assertEqual(len(ann_mgr.annotations()), 1)
                self.assertEqual(ann_mgr.annotations()[0].text, "缺陷A")

                # 销毁从视口后自动解绑不崩溃
                v_top.deleteLater()
                _flush_events(20)
                v_main.set_camera_state(center=(0.0, 0.0, 0.0))
                self.assertEqual(len(sync.viewports), 1)
            finally:
                ctrl.destroy()
                sync.destroy()
                ann_mgr.destroy()
                tool.destroy()
                picker.destroy()
                v_main.shutdown()

    # ------------------------------------------------------------------
    # 7. 独立示例冒烟测试
    # ------------------------------------------------------------------
    def test_09_demo_smoke_and_clip_penetration(self):
        demo_path = Path(REPO_ROOT) / "examples" / "vispy" / "m15_surface_pick_demo.py"
        spec = importlib.util.spec_from_file_location("m15_demo", demo_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        win = mod.M15SurfacePickDemo()
        try:
            win.show()
            _flush_events(20)
            self.assertEqual(len(win.sceneView.layers()), 5)
            self.assertEqual(len(win.secondaryView.layers()), 5)
            # 启用剖切滑块联动
            win.clipSlider.setValue(5)  # Z <= 0.5m
            win.clipCheck.setChecked(True)
            self.assertTrue(win.clipController.get_plane("demo_z").enabled)
            # 变换操控与撤销
            win.btnMoveX.click()
            self.assertAlmostEqual(win.sceneView.get_layer(win.front_layer_id).transform.position[0], 0.5, places=4)
            win.btnUndoGizmo.click()
            self.assertAlmostEqual(win.sceneView.get_layer(win.front_layer_id).transform.position[0], 0.0, places=4)
            # 切换主题不报错，且页面/主从视口同步深色适配
            win.btnTheme.click()
            _flush_events(10)
            from qfluentwidgets import SemanticColor, colorToQss, isDarkThemeMode, semanticColor

            expected_bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=win))
            self.assertIn(f"background-color: {expected_bg}", win.styleSheet())
            expected_canvas_level = 0x20 / 255.0 if isDarkThemeMode() else 0xF5 / 255.0
            for view in (win.sceneView, win.secondaryView):
                inner_canvas = getattr(getattr(view, "canvas", None), "canvas", None)
                if inner_canvas is not None:
                    rgba = tuple(float(c) for c in inner_canvas.bgcolor.rgba)
                    for channel in rgba[:3]:
                        self.assertAlmostEqual(channel, expected_canvas_level, places=3)
        finally:
            win.close()
            _flush_events(10)


if __name__ == "__main__":
    unittest.main()
