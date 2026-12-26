# coding:utf-8
"""
M15 分块二进制 PCD 流式加载、有界队列/预算、取消/所有权、LOD/视锥裁剪及基准测试回归。

运行方式：
    $env:QT_QPA_PLATFORM = 'offscreen'
    $env:PYTHONPATH = (Get-Location).Path
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m15_stream.py -v
"""

import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import numpy as np
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

# 确认导入路径来自当前工作树
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from qfluentwidgets.components.vispy.scene_assets import (
    AssetFormat,
    ColorMode,
    LayerTransform,
    ReadOptions,
    SceneError,
    read_asset,
)
from qfluentwidgets.components.vispy.scene_view import CameraState, VispySceneView
from qfluentwidgets.components.vispy.streaming import (
    BoundedChunkQueue,
    ChunkMetadata,
    LodPolicy,
    OwnershipMode,
    PointCloudChunk,
    PointCloudStreamController,
    RenderBudget,
    StreamJobState,
    StreamingSceneView,
    benchmark_camera_trajectory,
    benchmark_full_vs_stream_pcd,
    downsample_arrays,
    estimate_pointcloud_bytes,
    extract_frustum_planes,
    generate_synthetic_binary_pcd,
    inspect_pcd_header,
    iter_pcd_chunks,
    plan_cpu_evictions,
    plan_gpu_evictions,
    query_gpu_memory_info,
    query_process_memory,
)
import qfluentwidgets.components.vispy.streaming.controller as stream_controller_mod


def _ensure_qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv[:1])
    return app


def _pump_events_until(predicate, timeout: float = 5.0, flush_fn=None) -> bool:
    app = _ensure_qapp()
    deadline = time.perf_counter() + timeout
    while time.perf_counter() < deadline:
        app.processEvents()
        if flush_fn is not None:
            flush_fn()
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    if flush_fn is not None:
        flush_fn()
    return bool(predicate())


def _write_ascii_pcd(path: Path, count: int = 10) -> Path:
    lines = [
        "# .PCD v0.7",
        "VERSION 0.7",
        "FIELDS x y z",
        "SIZE 4 4 4",
        "TYPE F F F",
        "COUNT 1 1 1",
        f"WIDTH {count}",
        "HEIGHT 1",
        f"POINTS {count}",
        "DATA ascii",
    ]
    for i in range(count):
        lines.append(f"{float(i)} {float(i) * 0.5} {float(i) * 0.25}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _write_fake_compressed_pcd(path: Path) -> Path:
    header = (
        "# .PCD v0.7\n"
        "VERSION 0.7\n"
        "FIELDS x y z\n"
        "SIZE 4 4 4\n"
        "TYPE F F F\n"
        "COUNT 1 1 1\n"
        "WIDTH 4\n"
        "HEIGHT 1\n"
        "POINTS 4\n"
        "DATA binary_compressed\n"
    ).encode("ascii")
    path.write_bytes(header + b"\x00" * 32)
    return path


def _make_dummy_chunk(idx: int, n: int = 100, *, job_id: str = "j1", gen: int = 0, first: bool = False) -> PointCloudChunk:
    xyz = np.arange(n * 3, dtype=np.float32).reshape(n, 3) + float(idx * 1000)
    rgb = np.full((n, 3), 0.5, dtype=np.float32)
    bounds = np.vstack([xyz.min(axis=0), xyz.max(axis=0)]).astype(np.float64)
    meta = ChunkMetadata(
        job_id=job_id,
        generation=gen,
        layer_id="l1",
        chunk_index=idx,
        raw_start=idx * n,
        raw_end=(idx + 1) * n,
        raw_count=n,
        sampled_count=n,
        sample_step=1,
        bounds=bounds,
        attributes=("xyz", "rgb"),
        nbytes=0,
        is_first_frame=first,
    )
    return PointCloudChunk(meta=meta, xyz=xyz, rgb=rgb).freeze()


class TestM15Stream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = _ensure_qapp()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="qfw_m15_test_")
        self.tmp_dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_01_import_origin_and_memory_helpers(self):
        import qfluentwidgets.components.vispy.streaming as s

        self.assertIn(str(REPO_ROOT), str(Path(s.__file__).resolve()))
        est = estimate_pointcloud_bytes(10_000_000, has_rgb=True, has_intensity=False)
        self.assertAlmostEqual(est["single_copy_mib"], 228.88, places=2)
        self.assertAlmostEqual(est["double_copy_mib"], 457.76, places=2)

        mem = query_process_memory()
        if sys.platform == "win32":
            self.assertEqual(mem["method"], "win32_psapi")
            self.assertGreater(mem["working_set_bytes"], 0)
            self.assertGreaterEqual(mem["peak_working_set_bytes"], mem["working_set_bytes"])

        gpu = query_gpu_memory_info()
        self.assertEqual(gpu["status"], "unmeasured")

    def test_02_chunked_pcd_exact_parity_and_global_sampling(self):
        # 使用中文目录名与非整除块大小验证全局相位对齐
        zh_dir = self.tmp_dir / "中文点云目录"
        pcd_path = zh_dir / "样本点云.pcd"
        generate_synthetic_binary_pcd(pcd_path, 10_003, seed=123, include_rgb=True, include_intensity=True)

        info = inspect_pcd_header(pcd_path)
        self.assertTrue(info.supports_streaming)
        self.assertEqual(info.points, 10_003)

        for opts in (
            ReadOptions(sample_step=1),
            ReadOptions(sample_step=3),
            ReadOptions(sample_step=7, scale=0.5),
            ReadOptions(max_points=1_200),
        ):
            full_asset = read_asset(pcd_path, opts)
            full_pc = full_asset.payload

            chunks = list(
                iter_pcd_chunks(
                    pcd_path,
                    opts,
                    chunk_points=1_111,  # 故意与 step 不整除，验证跨块相位不重置
                    first_frame_points=250,
                    include_raw_indices=True,
                )
            )
            self.assertGreater(len(chunks), 2)
            self.assertTrue(chunks[0].meta.is_first_frame)
            self.assertFalse(chunks[1].meta.is_first_frame)

            # 全局原始索引必须严格满足 raw_idx % step == 0 且严格递增
            all_raw = np.concatenate([c.raw_indices for c in chunks])
            eff_step = chunks[0].meta.sample_step
            self.assertTrue(np.all(all_raw % eff_step == 0))
            self.assertTrue(np.all(np.diff(all_raw) > 0))
            self.assertEqual(int(all_raw[0]), 0)

            cat_xyz = np.vstack([c.xyz for c in chunks])
            cat_rgb = np.vstack([c.rgb for c in chunks])
            cat_int = np.concatenate([c.intensity for c in chunks])
            np.testing.assert_array_equal(cat_xyz, full_pc.xyz)
            np.testing.assert_array_equal(cat_rgb, full_pc.rgb)
            np.testing.assert_array_equal(cat_int, full_pc.intensity)

    def test_03_non_finite_filter_and_ownership_immutability(self):
        pcd_path = self.tmp_dir / "with_nan.pcd"
        generate_synthetic_binary_pcd(pcd_path, 500, seed=7, include_non_finite=25)

        chunks = list(iter_pcd_chunks(pcd_path, chunk_points=120))
        total_pts = sum(c.point_count for c in chunks)
        total_bad = sum(c.meta.filtered_non_finite for c in chunks)
        self.assertEqual(total_pts + total_bad, 500)
        self.assertEqual(total_bad, 25)

        c0 = chunks[0]
        self.assertEqual(c0.meta.ownership, OwnershipMode.EXCLUSIVE_READONLY)
        self.assertFalse(c0.xyz.flags.writeable)
        with self.assertRaises(ValueError):
            c0.xyz[0, 0] = 999.0

        iso = c0.copy_isolated()
        self.assertEqual(iso.meta.ownership, OwnershipMode.ISOLATED_COPY)
        self.assertTrue(iso.xyz.flags.writeable)
        iso.xyz[0, 0] = 123.0
        self.assertNotEqual(float(c0.xyz[0, 0]), 123.0)

        before_bytes = c0.actual_nbytes
        self.assertGreater(before_bytes, 0)
        freed = c0.release()
        self.assertEqual(freed, before_bytes)
        self.assertEqual(c0.actual_nbytes, 0)
        self.assertTrue(c0.released)

    def test_04_unsupported_encodings_and_error_cases(self):
        ascii_path = _write_ascii_pcd(self.tmp_dir / "ascii.pcd")
        with self.assertRaises(SceneError) as ctx1:
            list(iter_pcd_chunks(ascii_path))
        self.assertEqual(ctx1.exception.code, "UNSUPPORTED_STREAM_ENCODING")

        comp_path = _write_fake_compressed_pcd(self.tmp_dir / "comp.pcd")
        with self.assertRaises(SceneError) as ctx2:
            list(iter_pcd_chunks(comp_path))
        self.assertEqual(ctx2.exception.code, "STREAMING_NOT_SUPPORTED")

        empty_path = self.tmp_dir / "empty.pcd"
        empty_path.write_bytes(b"")
        with self.assertRaises(SceneError) as ctx3:
            list(iter_pcd_chunks(empty_path))
        self.assertEqual(ctx3.exception.code, "EMPTY_FILE")

        # 截断文件
        good = generate_synthetic_binary_pcd(self.tmp_dir / "trunc.pcd", 200)
        raw = good.read_bytes()
        good.write_bytes(raw[:-40])
        with self.assertRaises(SceneError) as ctx4:
            list(iter_pcd_chunks(good))
        self.assertEqual(ctx4.exception.code, "TRUNCATED_FILE")

    def test_05_bounded_queue_backpressure_and_wake_on_cancel(self):
        q = BoundedChunkQueue(max_chunks=2, max_bytes=16 * 1024)
        c0 = _make_dummy_chunk(0, 100)
        c1 = _make_dummy_chunk(1, 100)
        c2 = _make_dummy_chunk(2, 100, first=True)
        cancel_ev = threading.Event()
        entered = threading.Event()
        finished = threading.Event()
        put_result = []

        self.assertTrue(q.put(c0))
        self.assertTrue(q.put(c1))
        self.assertEqual(len(q), 2)

        def _blocked_producer():
            entered.set()
            res = q.put(c2, cancel_event=cancel_ev)
            put_result.append(res)
            finished.set()

        t = threading.Thread(target=_blocked_producer, daemon=True)
        t.start()
        self.assertTrue(entered.wait(timeout=1.0))
        self.assertFalse(finished.wait(timeout=0.05))  # 确认确实被阻塞

        # 取消并唤醒生产者
        cancel_ev.set()
        q.wake_all()
        self.assertTrue(finished.wait(timeout=1.0))
        self.assertEqual(put_result, [False])
        self.assertTrue(c2.released)

        stats = q.stats()
        self.assertLessEqual(stats["peak_chunks"], 2)
        self.assertEqual(stats["dropped_chunks"], 1)

        # 优先级弹出测试
        batch = q.pop_batch(max_chunks=1, max_points=1000)
        self.assertEqual(len(batch), 1)
        q.close()
        self.assertEqual(len(q), 0)

    def test_06_frustum_culling_lod_hysteresis_and_eviction_plan(self):
        cam = CameraState(center=(0.0, 0.0, 0.0), distance=100.0, elevation=0.0, azimuth=0.0, fov=45.0)
        frustum = extract_frustum_planes(cam, aspect=16.0 / 9.0)

        # 相机在 (0, -100, 0) 看向 +Y
        in_view = np.array([[-5.0, -5.0, -5.0], [5.0, 5.0, 5.0]])
        behind = np.array([[-5.0, -150.0, -5.0], [5.0, -120.0, 5.0]])
        far_right = np.array([[500.0, -5.0, -5.0], [520.0, 5.0, 5.0]])
        self.assertTrue(frustum.is_aabb_visible(in_view))
        self.assertFalse(frustum.is_aabb_visible(behind))
        self.assertFalse(frustum.is_aabb_visible(far_right))
        self.assertTrue(frustum.is_aabb_visible(None))  # 保守可见

        policy = LodPolicy(near_ratio=2.0, mid_ratio=5.0, far_ratio=10.0, max_lod_level=3, hysteresis_ratio=0.12)
        box = np.array([[-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]])
        near_cam = np.array([0.0, -2.0, 0.0])
        mid_cam = np.array([0.0, -8.0, 0.0])
        far_cam = np.array([0.0, -40.0, 0.0])
        self.assertEqual(policy.select_level(box, near_cam), 0)
        self.assertGreater(policy.select_level(box, mid_cam), 0)
        self.assertEqual(policy.select_level(box, far_cam), 3)

        # 迟滞：临界处保持当前等级避免闪烁
        lv_edge = policy.select_level(box, np.array([0.0, -2.0 * np.sqrt(3) * 1.05, 0.0]), current_level=0)
        self.assertEqual(lv_edge, 0)

        # 下采样数组只读
        xyz = np.arange(300, dtype=np.float32).reshape(100, 3)
        rgb = np.full((100, 3), 0.25, dtype=np.float32)
        s_xyz, s_rgb, _ = downsample_arrays(xyz, rgb, None, 4)
        self.assertEqual(len(s_xyz), 25)
        self.assertFalse(s_xyz.flags.writeable)
        self.assertFalse(s_rgb.flags.writeable)

        # 回收规划优先淘汰不可见块与 LRU
        class _E:
            def __init__(self, key, in_frustum, layer_visible, seq, dist, gb, cb):
                self.key = key
                self.in_frustum = in_frustum
                self.layer_visible = layer_visible
                self.last_used_seq = seq
                self.distance_to_camera = dist
                self.gpu_bytes = gb
                self.cpu_bytes = cb
                self.pinned = False

        entries = [
            _E("vis_new", True, True, 10, 5.0, 600, 600),
            _E("vis_old", True, True, 1, 50.0, 600, 600),
            _E("off_lru", False, True, 2, 100.0, 600, 600),
        ]
        bdg = RenderBudget(max_gpu_resident_bytes=1200, max_cpu_resident_bytes=1200)
        g_plan = plan_gpu_evictions(entries, 1800, bdg)
        self.assertEqual(g_plan[0].key, "off_lru")
        self.assertEqual(g_plan[0].reason, "offscreen_lru")
        c_plan = plan_cpu_evictions(entries, 1800, bdg)
        self.assertEqual(c_plan[0].key, "off_lru")

    def test_07_streaming_scene_view_end_to_end_and_m7_coexistence(self):
        pcd_path = generate_synthetic_binary_pcd(self.tmp_dir / "stream.pcd", 20_000, seed=99)
        ascii_path = _write_ascii_pcd(self.tmp_dir / "m7_ascii.pcd", count=20)

        budget = RenderBudget(
            chunk_points=5_000,
            first_frame_points=2_000,
            max_queue_chunks=4,
            max_queue_bytes=8 * 1024 * 1024,
            max_cpu_resident_bytes=64 * 1024 * 1024,
            max_gpu_resident_bytes=64 * 1024 * 1024,
            max_upload_chunks_per_tick=2,
        )
        view = StreamingSceneView(budget=budget)
        try:
            # 1. 先加载普通 M7 图层，确认原有行为不变
            m7_asset = read_asset(ascii_path)
            m7_lid = view.add_asset(m7_asset, name="M7普通图层")
            self.assertEqual(len(view.layers()), 1)

            # 2. 流式加载二进制 PCD
            events = {"first": None, "progress": [], "finished": None, "drained": False}
            view.firstFrameReady.connect(lambda jid, lid, ms: events.update(first=(jid, lid, ms)))
            view.progressChanged.connect(lambda jid, cur, tot, f: events["progress"].append((cur, tot, f)))
            view.streamFinished.connect(lambda jid, lid, m: events.update(finished=(jid, lid, m)))
            view.loadsDrained.connect(lambda: events.update(drained=True))

            ticket = view.load_pointcloud_stream(pcd_path, ReadOptions(sample_step=2), fit=True)
            ok = _pump_events_until(
                lambda: events["finished"] is not None and events["drained"],
                timeout=5.0,
                flush_fn=lambda: view.flush_stream_pending(max_batches=1),
            )
            self.assertTrue(ok)
            self.assertTrue(ticket.wait(timeout=1.0))
            self.assertTrue(ticket.file_released)
            self.assertEqual(ticket.state, StreamJobState.COMPLETED)

            self.assertIsNotNone(events["first"])
            stream_lid = events["finished"][1]
            metrics = events["finished"][2]
            self.assertEqual(metrics.loaded_point_count, 10_000)
            self.assertIsNotNone(metrics.first_frame_ms)
            self.assertIsNotNone(metrics.ready_ms)
            self.assertLessEqual(metrics.peak_queue_chunks, budget.max_queue_chunks)
            self.assertGreater(len(events["progress"]), 0)

            # 3. 验证与 M7 图层共存：查询、改色（不破坏只读数组）、显隐、变换、移除
            self.assertEqual(len(view.layers()), 2)
            self.assertTrue(view.set_color_mode(stream_lid, ColorMode.SOLID, color=(1.0, 0.2, 0.2, 1.0)))
            self.assertTrue(view.set_color_mode(stream_lid, ColorMode.HEIGHT))
            self.assertTrue(view.reset_material(stream_lid))
            self.assertTrue(view.set_layer_visible(stream_lid, False))
            self.assertFalse(view.get_layer(stream_lid).visible)
            self.assertTrue(view.set_layer_visible(stream_lid, True))
            self.assertTrue(view.set_layer_transform(stream_lid, LayerTransform(position=(5.0, 0.0, 0.0))))
            bounds = view.get_layer_bounds(stream_lid)
            self.assertIsNotNone(bounds)

            stats = view.get_resource_stats()
            self.assertEqual(stats["active_layers"], 1)  # 普通 M7 图层
            self.assertEqual(stats["stream_layers"], 1)
            self.assertGreater(stats["stream_chunks"], 0)
            self.assertEqual(stats["stream_pending_workers"], 0)

            # 移除流式图层，GPU 计数应归零并记入 released
            self.assertTrue(view.remove_layer(stream_lid))
            sstats = view.get_stream_stats()
            self.assertEqual(sstats["active_chunks"], 0)
            self.assertEqual(sstats["gpu_resident_bytes"], 0)
            self.assertGreater(sstats["gpu_released_bytes"], 0)

            # 普通 M7 图层仍完好无损
            self.assertIsNotNone(view.get_layer(m7_lid))
        finally:
            view.shutdown()

    def test_08_budget_eviction_and_generation_isolation(self):
        pcd_path = generate_synthetic_binary_pcd(self.tmp_dir / "budget.pcd", 12_000, seed=5)
        # 严格限制 GPU 预算只容得下约 1.5 块（每块 3000 点 * 28 字节 ≈ 84 KiB）
        tight_gpu_budget = 140_000
        budget = RenderBudget(
            chunk_points=3_000,
            first_frame_points=0,
            max_queue_chunks=2,
            max_queue_bytes=512 * 1024,
            max_cpu_resident_bytes=8 * 1024 * 1024,
            max_gpu_resident_bytes=tight_gpu_budget,
            max_upload_chunks_per_tick=1,
            lod_enabled=False,
            frustum_culling_enabled=False,
        )
        view = StreamingSceneView(budget=budget)
        try:
            done = []
            view.streamFinished.connect(lambda jid, lid, m: done.append(m))
            ticket = view.load_pointcloud_stream(pcd_path)
            ok = _pump_events_until(
                lambda: len(done) == 1,
                timeout=5.0,
                flush_fn=lambda: view.flush_stream_pending(max_batches=1),
            )
            self.assertTrue(ok)
            self.assertTrue(ticket.wait(timeout=1.0))
            stats = view.get_stream_stats()
            self.assertLessEqual(stats["gpu_resident_bytes"], tight_gpu_budget)
            self.assertGreater(stats["evicted_chunks"], 0)
            self.assertGreater(stats["gpu_released_bytes"], 0)

            # 清空代次递增并回收全部驻留
            old_gen = view.streamController.generation
            view.clear_scene()
            self.assertGreater(view.streamController.generation, old_gen)
            after = view.get_stream_stats()
            self.assertEqual(after["active_chunks"], 0)
            self.assertEqual(after["gpu_resident_bytes"], 0)
            self.assertEqual(after["cpu_resident_bytes"], 0)
        finally:
            view.shutdown()

    def test_09_deterministic_cancel_file_release_and_shutdown_race(self):
        """使用事件栅栏阻塞读取器，确定性验证取消后立即可重命名/删除文件且无重复终态信号。"""
        pcd_path = generate_synthetic_binary_pcd(self.tmp_dir / "lock_target.pcd", 8_000, seed=11)
        real_iter = stream_controller_mod.iter_pcd_chunks

        for attempt in range(5):
            target = self.tmp_dir / f"lock_case_{attempt}.pcd"
            target.write_bytes(pcd_path.read_bytes())

            entered = threading.Event()
            release_gate = threading.Event()

            def _gated_iter(*args, **kwargs):
                gen = real_iter(*args, **kwargs)
                for idx, chunk in enumerate(gen):
                    yield chunk
                    if idx == 0:
                        entered.set()
                        release_gate.wait(timeout=3.0)

            view = StreamingSceneView(budget=RenderBudget(chunk_points=2_000, max_queue_chunks=2))
            cancelled_events = []
            finished_events = []
            view.streamCancelled.connect(lambda jid, src: cancelled_events.append((jid, src)))
            view.streamFinished.connect(lambda jid, lid, m: finished_events.append((jid, lid)))

            with mock.patch.object(stream_controller_mod, "iter_pcd_chunks", side_effect=_gated_iter):
                ticket = view.load_pointcloud_stream(target)
                self.assertTrue(entered.wait(timeout=2.0))
                # 阻塞期间执行取消（重复取消必须幂等且不重复发信号）
                self.assertTrue(view.cancel_stream(ticket.job_id))
                self.assertFalse(view.cancel_stream(ticket.job_id))
                # 先关闭视图再放行后台线程
                view.shutdown()
                release_gate.set()
                # 视图关闭后仍可通过 LoadTicket 独立等待文件句柄释放
                self.assertTrue(ticket.wait(timeout=3.0))
                self.assertTrue(ticket.file_released)
                self.assertEqual(ticket.state, StreamJobState.CANCELLED)

            # 文件必须能立即重命名并删除（Windows 无占用错误）
            renamed = self.tmp_dir / f"renamed_{attempt}.pcd"
            target.rename(renamed)
            renamed.unlink()

            QCoreApplication.processEvents()
            self.assertEqual(len(cancelled_events), 1)
            self.assertEqual(len(finished_events), 0)

    def test_10_non_binary_pcd_explicit_fallback_and_strict_reject(self):
        ascii_path = _write_ascii_pcd(self.tmp_dir / "fb_ascii.pcd", count=16)
        view = StreamingSceneView()
        try:
            degraded = []
            finished = []
            failed = []
            view.streamDegraded.connect(lambda jid, src, r: degraded.append(r))
            view.streamFinished.connect(lambda jid, lid, m: finished.append(m))
            view.streamFailed.connect(lambda jid, src, r: failed.append(r))

            # allow_fallback=True -> 明确降级为完整读取
            t1 = view.load_pointcloud_stream(ascii_path, allow_fallback=True)
            self.assertTrue(_pump_events_until(lambda: len(finished) == 1, timeout=3.0))
            self.assertTrue(t1.wait(timeout=1.0))
            self.assertEqual(len(degraded), 1)
            self.assertEqual(finished[0].mode, "fallback")
            self.assertEqual(finished[0].loaded_point_count, 16)

            # allow_fallback=False -> 明确失败，绝不静默伪装流式
            t2 = view.load_pointcloud_stream(ascii_path, allow_fallback=False)
            self.assertTrue(_pump_events_until(lambda: len(failed) == 1, timeout=3.0))
            self.assertTrue(t2.wait(timeout=1.0))
            self.assertEqual(t2.state, StreamJobState.FAILED)
        finally:
            view.shutdown()

    def test_11_gallery_scene_viewer_page_default_preserved_and_stream_button(self):
        from examples.liber_gallery.pages.scene_viewer_page import SceneViewerPage

        page = SceneViewerPage(autoLoadSamples=True)
        try:
            # 默认行为保持不变：加载 M7 五类样例
            self.assertEqual(len(page.sceneView.layers()), 5)
            ticket = page.loadStreamSample(num_points=10_000)
            self.assertTrue(
                _pump_events_until(
                    lambda: ticket.is_done and page.streamController.get_stats()["active_chunks"] > 0,
                    timeout=5.0,
                    flush_fn=lambda: page.streamController.flush_pending(),
                )
            )
            self.assertGreater(page.streamController.get_stats()["active_chunks"], 0)
            page.clearScene()
            self.assertEqual(len(page.sceneView.layers()), 0)
            self.assertEqual(page.streamController.get_stats()["active_chunks"], 0)
        finally:
            page.cleanup()

    def test_12_benchmark_helpers_100k_and_trajectory(self):
        pcd_path = generate_synthetic_binary_pcd(self.tmp_dir / "bench_100k.pcd", 100_000, seed=42)
        budget = RenderBudget(
            chunk_points=25_000,
            first_frame_points=10_000,
            max_queue_chunks=4,
            max_queue_bytes=8 * 1024 * 1024,
            max_cpu_resident_bytes=16 * 1024 * 1024,
            max_gpu_resident_bytes=16 * 1024 * 1024,
        )
        res = benchmark_full_vs_stream_pcd(pcd_path, budget=budget, isolate_processes=True)
        self.assertTrue(res["points_match"])
        self.assertEqual(res["process_peak_scope"], "isolated_process")
        self.assertEqual(res["first_chunk_semantics"], "data_arrived_not_rendered_frame")
        self.assertEqual(res["full"]["points"], 100_000)
        self.assertLessEqual(res["stream"]["peak_queue_chunks"], budget.max_queue_chunks)
        self.assertEqual(res["gpu_memory"]["status"], "unmeasured")
        self.assertIsNotNone(res["stream"]["first_chunk_ms"])
        self.assertNotIn("first_frame_ms", res["stream"])

        # D 方向相机轨迹裁剪与 LOD 统计
        boxes = [
            np.array([[x - 5.0, y - 5.0, -5.0], [x + 5.0, y + 5.0, 5.0]])
            for x in range(-60, 80, 40)
            for y in range(-60, 80, 40)
        ]
        traj = benchmark_camera_trajectory(boxes, steps=24, near_distance=20.0, far_distance=300.0)
        self.assertEqual(traj["steps"], 24)
        self.assertGreaterEqual(traj["lod_switches"], 0)
        self.assertIsNotNone(traj["p50_ms"])

    def test_13_evicted_chunk_gpu_and_cpu_recovery_on_camera_move(self):
        """验证超越 GPU/CPU 预算淘汰后，摄像机移回目标块可从 CPU 或磁盘精确恢复显示。"""
        pcd_path = self.tmp_dir / "spatial_chunks.pcd"
        # 构造 2 个空间分离块：块 0 在原点附近，块 1 在 X=+500 远处
        n_per_chunk = 1_000
        total = n_per_chunk * 2
        rec_dtype = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("rgb", "<f4")])
        header = (
            "# .PCD v0.7\n"
            "VERSION 0.7\n"
            "FIELDS x y z rgb\n"
            "SIZE 4 4 4 4\n"
            "TYPE F F F F\n"
            "COUNT 1 1 1 1\n"
            f"WIDTH {total}\n"
            "HEIGHT 1\n"
            f"POINTS {total}\n"
            "DATA binary\n"
        ).encode("ascii")
        buf = np.empty(total, dtype=rec_dtype)
        rng = np.random.default_rng(7)
        buf["x"][:n_per_chunk] = rng.uniform(-5.0, 5.0, n_per_chunk).astype(np.float32)
        buf["x"][n_per_chunk:] = rng.uniform(495.0, 505.0, n_per_chunk).astype(np.float32)
        buf["y"] = rng.uniform(-5.0, 5.0, total).astype(np.float32)
        buf["z"] = rng.uniform(-5.0, 5.0, total).astype(np.float32)
        buf["rgb"] = np.full(total, 0x00FF0000, dtype=np.uint32).view(np.float32)
        pcd_path.write_bytes(header + buf.tobytes())

        # 每块 CPU 约 24,000 B，GPU 约 28,000 B；预算只容得下 1 块
        budget = RenderBudget(
            chunk_points=n_per_chunk,
            first_frame_points=0,
            max_queue_chunks=2,
            max_queue_bytes=256 * 1024,
            max_cpu_resident_bytes=30_000,
            max_gpu_resident_bytes=35_000,
            max_upload_chunks_per_tick=1,
            lod_enabled=False,
            frustum_culling_enabled=True,
        )
        view = StreamingSceneView(budget=budget)
        try:
            # 先把相机对准块 0
            view.set_camera_state(center=(0.0, 0.0, 0.0), distance=25.0, elevation=0.0, azimuth=0.0)
            done = []
            view.streamFinished.connect(lambda jid, lid, m: done.append(m))
            ticket = view.load_pointcloud_stream(pcd_path, ReadOptions(sample_step=1))
            self.assertTrue(
                _pump_events_until(
                    lambda: len(done) == 1,
                    timeout=5.0,
                    flush_fn=lambda: view.flush_stream_pending(max_batches=1),
                )
            )
            self.assertTrue(ticket.wait(timeout=1.0))

            # 强制先将相机移到块 1 并更新视图：块 1 在视锥内恢复/驻留，块 0 淘汰释放
            view.set_camera_state(center=(500.0, 0.0, 0.0), distance=25.0, elevation=0.0, azimuth=0.0)
            r1 = view.update_stream_view()
            s1 = view.get_stream_stats()
            self.assertLessEqual(s1["gpu_resident_bytes"], budget.max_gpu_resident_bytes)
            self.assertLessEqual(s1["cpu_resident_bytes"], budget.max_cpu_resident_bytes)
            self.assertEqual(r1["visible"], 1)

            # 确认块 0 已被淘汰（GPU 与 CPU 至少一项归零）
            c0_key = [k for k in view.streamController._chunks if k.endswith(":c0")][0]
            c1_key = [k for k in view.streamController._chunks if k.endswith(":c1")][0]
            c0 = view.streamController._chunks[c0_key]
            c1 = view.streamController._chunks[c1_key]
            self.assertEqual(c0.gpu_bytes, 0)
            self.assertEqual(c0.cpu_bytes, 0)
            self.assertGreater(c1.gpu_bytes, 0)

            # 摄像机移回块 0：set_camera_state 触发 cameraChanged 自动从磁盘重载 CPU 并重新挂载 GPU！
            prev_gpu_restored = view.get_stream_stats()["gpu_restored_chunks"]
            prev_cpu_restored = view.get_stream_stats()["cpu_restored_chunks"]
            view.set_camera_state(center=(0.0, 0.0, 0.0), distance=25.0, elevation=0.0, azimuth=0.0)
            s2 = view.get_stream_stats()
            self.assertEqual(s2["gpu_restored_chunks"] - prev_gpu_restored, 1)
            self.assertEqual(s2["cpu_restored_chunks"] - prev_cpu_restored, 1)
            self.assertGreater(c0.gpu_bytes, 0)
            self.assertGreater(c0.cpu_bytes, 0)
            self.assertEqual(c0.point_count, n_per_chunk)
            self.assertEqual(c1.gpu_bytes, 0)
            self.assertEqual(c1.cpu_bytes, 0)
            self.assertLessEqual(s2["gpu_resident_bytes"], budget.max_gpu_resident_bytes)
            self.assertLessEqual(s2["cpu_resident_bytes"], budget.max_cpu_resident_bytes)
            # 再次调用 update_stream_view 不应产生抖动或重复恢复
            r_noop = view.update_stream_view()
            self.assertEqual(r_noop["gpu_restored"], 0)
            self.assertEqual(r_noop["cpu_restored"], 0)
        finally:
            view.shutdown()

    def test_14_lod_cache_budget_accounting_and_eviction(self):
        """验证 LOD 缓存字节数严格计入 CPU 常驻预算并在淘汰/清空后归零。"""
        pcd_path = generate_synthetic_binary_pcd(self.tmp_dir / "lod_budget.pcd", 4_000, seed=19)
        budget = RenderBudget(
            chunk_points=4_000,
            first_frame_points=0,
            max_queue_chunks=2,
            max_queue_bytes=1024 * 1024,
            max_cpu_resident_bytes=1024 * 1024,
            max_gpu_resident_bytes=1024 * 1024,
            lod_enabled=True,
            frustum_culling_enabled=False,
        )
        view = StreamingSceneView(budget=budget)
        try:
            view.set_camera_state(center=(0.0, 0.0, 0.0), distance=500.0, elevation=0.0, azimuth=0.0)
            done = []
            view.streamFinished.connect(lambda jid, lid, m: done.append(m))
            ticket = view.load_pointcloud_stream(pcd_path)
            self.assertTrue(
                _pump_events_until(
                    lambda: len(done) == 1,
                    timeout=5.0,
                    flush_fn=lambda: view.flush_stream_pending(),
                )
            )
            self.assertTrue(ticket.wait(timeout=1.0))
            view.update_stream_view()

            stats = view.get_stream_stats()
            ctrl = view.streamController
            expected_total = sum(c.cpu_bytes + c.lod_cache_bytes for c in ctrl._chunks.values())
            expected_lod = sum(c.lod_cache_bytes for c in ctrl._chunks.values())
            self.assertGreater(stats["lod_cache_bytes"], 0)
            self.assertEqual(stats["lod_cache_bytes"], expected_lod)
            self.assertEqual(stats["cpu_resident_bytes"], expected_total)

            # 清空场景后 LOD 缓存与 CPU/GPU 常驻全部归零
            view.clear_scene()
            after = view.get_stream_stats()
            self.assertEqual(after["lod_cache_bytes"], 0)
            self.assertEqual(after["cpu_resident_bytes"], 0)
            self.assertEqual(after["gpu_resident_bytes"], 0)
        finally:
            view.shutdown()

    def test_15_queue_oversize_termination_and_concurrent_no_leak(self):
        """验证单块超限在严格/宽容模式下均确定性终止且并发无字节泄漏。"""
        # 1. 严格模式：单块超过 max_bytes 立即拒绝释放，不阻塞
        strict_q = BoundedChunkQueue(max_chunks=2, max_bytes=1024, allow_oversize_single=False)
        big = _make_dummy_chunk(0, 200)  # > 1024 bytes
        t0 = time.monotonic()
        self.assertFalse(strict_q.put(big, timeout=5.0))
        self.assertLess(time.monotonic() - t0, 0.5)
        self.assertTrue(big.released)
        qs = strict_q.stats()
        self.assertEqual(qs["oversize_rejected_chunks"], 1)
        self.assertEqual(qs["current_chunks"], 0)
        self.assertEqual(qs["current_bytes"], 0)
        strict_q.close()

        # 2. 宽容模式：空队列允许单块超限并记录；非空队列超时精确终止
        flex_q = BoundedChunkQueue(max_chunks=2, max_bytes=1024, allow_oversize_single=True)
        big1 = _make_dummy_chunk(1, 200)
        big2 = _make_dummy_chunk(2, 200)
        self.assertTrue(flex_q.put(big1, timeout=0.5))
        self.assertEqual(flex_q.stats()["oversize_chunks"], 1)
        t1 = time.monotonic()
        self.assertFalse(flex_q.put(big2, timeout=0.12))
        self.assertLess(time.monotonic() - t1, 0.6)
        self.assertTrue(big2.released)
        flex_q.close()
        self.assertEqual(flex_q.stats()["current_bytes"], 0)

        # 3. 多生产者并发压力测试：中途取消关闭，所有线程必须退出且无泄漏
        stress_q = BoundedChunkQueue(max_chunks=4, max_bytes=8192, allow_oversize_single=False)
        cancel_ev = threading.Event()
        errors = []

        def _producer(pid: int):
            try:
                for i in range(40):
                    if cancel_ev.is_set():
                        break
                    ch = _make_dummy_chunk(pid * 100 + i, 50)
                    stress_q.put(ch, cancel_event=cancel_ev, timeout=0.1)
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        def _consumer():
            try:
                while not cancel_ev.is_set():
                    for ch in stress_q.pop_batch(max_chunks=2, max_points=500):
                        ch.release()
                    time.sleep(0.002)
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=_producer, args=(k,), daemon=True) for k in range(4)]
        c_thread = threading.Thread(target=_consumer, daemon=True)
        c_thread.start()
        for t in threads:
            t.start()
        time.sleep(0.08)
        cancel_ev.set()
        stress_q.close()
        for t in threads:
            t.join(timeout=2.0)
            self.assertFalse(t.is_alive())
        c_thread.join(timeout=2.0)
        self.assertFalse(c_thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(stress_q.stats()["current_chunks"], 0)
        self.assertEqual(stress_q.stats()["current_bytes"], 0)

    def test_16_unified_m10_tracker_pending_count_and_single_drained(self):
        """验证 M15 流式任务接入 M10 _LoadTracker：并发 load_file + stream 统一计数且仅排空触发一次。"""
        stream_pcd = generate_synthetic_binary_pcd(self.tmp_dir / "unified_stream.pcd", 4_000, seed=31)
        ascii_pcd = _write_ascii_pcd(self.tmp_dir / "unified_m10.pcd", count=12)

        view = StreamingSceneView(budget=RenderBudget(chunk_points=2_000, max_queue_chunks=2))
        drained = []
        stream_done = []
        m10_done = []
        view.loadsDrained.connect(lambda: drained.append(time.monotonic()))
        view.streamFinished.connect(lambda jid, lid, m: stream_done.append(jid))
        view.loadFinished.connect(lambda jid, lid: m10_done.append(jid))

        m10_entered = threading.Event()
        m10_gate = threading.Event()
        real_read = read_asset

        def _gated_read(path, opts=None):
            m10_entered.set()
            m10_gate.wait(timeout=4.0)
            return real_read(path, opts)

        try:
            with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=_gated_read):
                m10_job = view.load_file(ascii_pcd)
                self.assertTrue(m10_entered.wait(timeout=2.0))
                ticket = view.load_pointcloud_stream(stream_pcd)

                # M10 与 M15 在途任务统一计入 pending_load_count 与 get_load_handle / wait_for_path
                self.assertEqual(view.pending_load_count(), 2)
                h_stream = view.get_load_handle(ticket.job_id)
                self.assertIsNotNone(h_stream)
                self.assertEqual(h_stream.job_id, ticket.job_id)
                self.assertEqual(len(view.get_path_load_handles(stream_pcd)), 1)

                # 等待流式任务先完成：M10 任务仍在途，loadsDrained 不得提前触发
                self.assertTrue(
                    _pump_events_until(
                        lambda: len(stream_done) == 1,
                        timeout=5.0,
                        flush_fn=lambda: view.flush_stream_pending(),
                    )
                )
                self.assertTrue(view.wait_for_path(stream_pcd, timeout=2.0))
                self.assertTrue(h_stream.is_released)
                self.assertEqual(view.pending_load_count(), 1)
                self.assertEqual(len(drained), 0)

                # 放行 M10 任务后，loadsDrained 恰好触发一次
                m10_gate.set()
                self.assertTrue(view.wait_for_loads(timeout=5.0))
                self.assertTrue(
                    _pump_events_until(lambda: len(m10_done) == 1 and len(drained) >= 1, timeout=5.0)
                )
                self.assertEqual(view.pending_load_count(), 0)
                self.assertEqual(len(drained), 1)
        finally:
            m10_gate.set()
            view.shutdown()


    def test_17_stream_demo_theme_tokens(self):
        from qfluentwidgets import SemanticColor, colorToQss, isDarkThemeMode, semanticColor, setTheme, Theme
        from qfluentwidgets.components.vispy.streaming import StreamingSceneView
        from examples.vispy.m15_stream_demo import M15StreamDemoWindow

        app = _ensure_qapp()
        previous_theme = Theme.DARK if isDarkThemeMode() else Theme.LIGHT
        try:
            setTheme(Theme.DARK)
            win = M15StreamDemoWindow(sample_points=1_000)
            try:
                win.show()
                app.processEvents()
                expected_bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=win))
                self.assertIn(f"background-color: {expected_bg}", win.styleSheet())
                self.assertIsInstance(win.sceneView, StreamingSceneView)
                inner = getattr(getattr(win.sceneView, "canvas", None), "canvas", None)
                if inner is not None:
                    rgba = tuple(float(c) for c in inner.bgcolor.rgba)
                    for channel in rgba[:3]:
                        self.assertAlmostEqual(channel, 0x20 / 255.0, places=3)
                self.assertEqual(type(win.btnLoad).__name__, "PushButton")
                self.assertEqual(type(win.statusLabel).__name__, "CaptionLabel")
            finally:
                win.close()
                app.processEvents()
        finally:
            setTheme(previous_theme)


if __name__ == "__main__":
    unittest.main()
