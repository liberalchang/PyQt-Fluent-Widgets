# coding:utf-8
"""
M10.2 VispySceneView async load lifecycle, cancellation, and file release tests.

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    $env:PYTHONPATH='.'
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m10_scene.py -v
"""

import contextlib
import gc
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import weakref

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from qfluentwidgets.components.vispy.scene_assets import read_asset
from qfluentwidgets.components.vispy.scene_view import (
    LoadJobState,
    LoadTaskHandle,
    VispySceneView,
    _MAX_RETAINED_HANDLES,
    _wait_for_handles,
    is_scene_alive,
)


def _get_app():
    return QApplication.instance() or QApplication([])


@contextlib.contextmanager
def _force_no_vispy():
    """Force fallback mode so lifecycle tests run deterministically offscreen."""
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
        _flush_events(5)
        if predicate():
            return True
    return predicate()


def _write_pcd(path: Path, count: int = 4) -> None:
    lines = [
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


def _format_diag(handle: LoadTaskHandle, stage: str, closed_at=None) -> str:
    snap = handle.snapshot()
    return (
        f"stage={stage} job_id={snap['job_id']} state={snap['state']} "
        f"generation={snap['generation']} cancel_requested={snap['cancel_requested']} "
        f"released={snap['released']} released_at={snap['released_at']} "
        f"handle_closed_at={closed_at} error={snap['error_reason']}"
    )


def _replace_and_delete(path: Path, tag: str) -> None:
    target = path.with_name(f"{path.stem}_{tag}{path.suffix}")
    os.replace(path, target)
    os.remove(target)


class TestM10SceneLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="qfw_m10_scene_")
        self.tmp_dir = Path(self._tmp.name)
        _flush_events()

    def tearDown(self):
        _flush_events()
        self._tmp.cleanup()

    def _new_view(self, max_workers: int = 2) -> VispySceneView:
        return VispySceneView(max_workers=max_workers)

    def _assert_released_and_deletable(
        self,
        handle: LoadTaskHandle,
        path: Path,
        stage: str,
        closed_at_box=None,
        timeout: float = 5.0,
    ) -> None:
        closed_at = closed_at_box[0] if closed_at_box else None
        self.assertTrue(handle.wait(timeout=timeout), msg=_format_diag(handle, stage, closed_at))
        self.assertTrue(handle.is_released, msg=_format_diag(handle, stage, closed_at))
        self.assertIsNotNone(handle.released_at, msg=_format_diag(handle, stage, closed_at))
        _replace_and_delete(path, f"{stage}_{handle.job_id}")

    # ------------------------------------------------------------------
    # 1. Queued cancel, duplicate cancel, and cancel after finish
    # ------------------------------------------------------------------
    def test_01_queued_cancel_never_runs_worker_and_drains_once(self):
        with _force_no_vispy():
            view = self._new_view(max_workers=1)
            finished, failed, cancelled, drained = [], [], [], []
            view.loadFinished.connect(lambda j, l: finished.append((j, l)))
            view.loadFailed.connect(lambda j, s, r, h: failed.append((j, s, r, h)))
            view.loadCancelled.connect(lambda j, s: cancelled.append((j, s)))
            view.loadsDrained.connect(lambda: drained.append(time.monotonic()))
            try:
                p1 = self.tmp_dir / "first.pcd"
                p2 = self.tmp_dir / "queued.pcd"
                _write_pcd(p1)
                _write_pcd(p2)

                started1 = threading.Event()
                gate1 = threading.Event()
                worker2_ran = threading.Event()
                real_read = read_asset

                def fake_read(path, opts=None):
                    if Path(path) == p1:
                        started1.set()
                        gate1.wait(timeout=5.0)
                    else:
                        worker2_ran.set()
                    return real_read(path, opts)

                with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=fake_read):
                    j1 = view.load_file(p1)
                    self.assertTrue(started1.wait(timeout=2.0))
                    j2 = view.load_file(p2)
                    h1 = view.get_load_handle(j1)
                    h2 = view.get_load_handle(j2)
                    self.assertEqual(view.pending_load_count(), 2)

                    # Cancel queued job twice -> only first succeeds & notifies once
                    self.assertTrue(view.cancel_load(j2))
                    self.assertFalse(view.cancel_load(j2))
                    self.assertTrue(h2.wait(timeout=2.0), msg=_format_diag(h2, "queued_cancel"))
                    self.assertEqual(h2.state, LoadJobState.CANCELLED)
                    self.assertTrue(h2.is_released)
                    self.assertFalse(worker2_ran.is_set())
                    self.assertEqual(view.pending_load_count(), 1)
                    _replace_and_delete(p2, "queued_done")

                    # Drain must NOT fire while j1 is still running
                    _flush_events(20)
                    self.assertEqual(len(drained), 0)

                    gate1.set()
                    self.assertTrue(h1.wait(timeout=5.0), msg=_format_diag(h1, "first_complete"))
                    self.assertEqual(h1.state, LoadJobState.COMPLETED)
                    self.assertTrue(_wait_until(lambda: len(finished) == 1 and len(drained) == 1))
                    self.assertEqual(view.pending_load_count(), 0)
                    self.assertEqual(failed, [])
                    self.assertEqual([j for j, _ in cancelled], [j2])
                    # Cancelling an already completed or unknown job returns False
                    self.assertFalse(view.cancel_load(j1))
                    self.assertFalse(view.cancel_load("job_missing"))
                    _replace_and_delete(p1, "first_done")
            finally:
                view.shutdown()
                view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 2. Running cancel while OS file handle is held open
    # ------------------------------------------------------------------
    def test_02_running_cancel_tracks_real_handle_until_exit(self):
        with _force_no_vispy():
            view = self._new_view()
            finished, failed, cancelled, drained = [], [], [], []
            view.loadFinished.connect(lambda j, l: finished.append((j, l)))
            view.loadFailed.connect(lambda j, s, r, h: failed.append((j, s, r, h)))
            view.loadCancelled.connect(lambda j, s: cancelled.append((j, s)))
            view.loadsDrained.connect(lambda: drained.append(time.monotonic()))
            try:
                pcd = self.tmp_dir / "held_cancel.pcd"
                _write_pcd(pcd)
                opened = threading.Event()
                gate = threading.Event()
                closed_at = [None]
                real_read = read_asset

                def holding_read(path, opts=None):
                    try:
                        with open(path, "rb") as f:
                            opened.set()
                            gate.wait(timeout=5.0)
                            _ = f.read()
                    finally:
                        closed_at[0] = time.monotonic()
                    return real_read(path, opts)

                with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=holding_read):
                    jid = view.load_file(pcd)
                    handle = view.get_load_handle(jid)
                    self.assertTrue(opened.wait(timeout=2.0))

                    self.assertTrue(view.cancel_load(jid))
                    self.assertFalse(view.cancel_load(jid))
                    # UI active job removed, background handle still tracked!
                    self.assertEqual(view.get_resource_stats()["active_jobs"], 0)
                    self.assertEqual(view.pending_load_count(), 1)
                    self.assertFalse(handle.is_released)
                    self.assertTrue(handle.cancel_requested)
                    # Main thread stays responsive to Qt events while worker holds file
                    _flush_events(15)
                    self.assertEqual(len(drained), 0)

                    # On Windows, open file handle blocks deletion until worker exits
                    if os.name == "nt":
                        with self.assertRaises(PermissionError):
                            os.remove(pcd)

                    gate.set()
                    self._assert_released_and_deletable(handle, pcd, "running_cancel", closed_at)
                    self.assertEqual(handle.state, LoadJobState.CANCELLED)
                    self.assertGreaterEqual(handle.released_at, closed_at[0])
                    self.assertTrue(_wait_until(lambda: len(drained) == 1))
                    self.assertEqual(view.pending_load_count(), 0)
                    self.assertEqual(len(view.layers()), 0)
                    self.assertEqual(finished, [])
                    self.assertEqual(failed, [])
                    self.assertEqual([j for j, _ in cancelled], [jid])
            finally:
                view.shutdown()
                view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 3. Read failure, cancel-then-error, and executor.submit rollback
    # ------------------------------------------------------------------
    def test_03_read_error_cancel_error_and_submit_failure_rollback(self):
        with _force_no_vispy():
            view = self._new_view()
            finished, failed, cancelled, drained = [], [], [], []
            view.loadFinished.connect(lambda j, l: finished.append((j, l)))
            view.loadFailed.connect(lambda j, s, r, h: failed.append((j, s, r, h)))
            view.loadCancelled.connect(lambda j, s: cancelled.append((j, s)))
            view.loadsDrained.connect(lambda: drained.append(time.monotonic()))
            try:
                # 3a. Worker raises exception while holding file
                p_err = self.tmp_dir / "err.pcd"
                _write_pcd(p_err)
                closed_at = [None]

                def failing_read(path, opts=None):
                    try:
                        with open(path, "rb") as f:
                            _ = f.read()
                            raise ValueError("模拟读取异常")
                    finally:
                        closed_at[0] = time.monotonic()

                with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=failing_read):
                    j_err = view.load_file(p_err)
                    h_err = view.get_load_handle(j_err)
                    self._assert_released_and_deletable(h_err, p_err, "read_error", closed_at)
                    self.assertEqual(h_err.state, LoadJobState.FAILED)
                    self.assertIn("模拟读取异常", h_err.error_reason or "")
                    self.assertTrue(_wait_until(lambda: len(failed) == 1 and len(drained) == 1))
                    self.assertEqual(failed[0][0], j_err)

                # 3b. Cancelled job whose reader raises must stay CANCELLED (no loadFailed)
                p_ce = self.tmp_dir / "cancel_err.pcd"
                _write_pcd(p_ce)
                started_ce = threading.Event()
                gate_ce = threading.Event()

                def cancel_then_fail(path, opts=None):
                    with open(path, "rb") as f:
                        started_ce.set()
                        gate_ce.wait(timeout=5.0)
                        _ = f.read()
                    raise RuntimeError("取消后抛错不应上报失败")

                with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=cancel_then_fail):
                    j_ce = view.load_file(p_ce)
                    h_ce = view.get_load_handle(j_ce)
                    self.assertTrue(started_ce.wait(timeout=2.0))
                    self.assertTrue(view.cancel_load(j_ce))
                    gate_ce.set()
                    self._assert_released_and_deletable(h_ce, p_ce, "cancel_then_error")
                    self.assertEqual(h_ce.state, LoadJobState.CANCELLED)
                    self.assertTrue(_wait_until(lambda: len(drained) == 2))
                    self.assertEqual(len(failed), 1)
                    self.assertEqual([j for j, _ in cancelled], [j_ce])

                # 3c. executor.submit failure rolls back tracking and reports loadFailed
                p_sub = self.tmp_dir / "submit_fail.pcd"
                _write_pcd(p_sub)
                with mock.patch.object(view._executor, "submit", side_effect=RuntimeError("线程池已拒绝")):
                    with self.assertRaises(RuntimeError):
                        view.load_file(p_sub)
                self.assertEqual(view.pending_load_count(), 0)
                self.assertEqual(view.get_resource_stats()["active_jobs"], 0)
                self.assertEqual(len(failed), 2)
                self.assertIn("线程池已拒绝", failed[1][2])
                j_sub = failed[1][0]
                h_sub = view.get_load_handle(j_sub)
                self.assertIsNotNone(h_sub)
                self.assertEqual(h_sub.state, LoadJobState.FAILED)
                self.assertTrue(h_sub.is_released)
                self.assertTrue(_wait_until(lambda: len(drained) == 3))
                self.assertEqual(finished, [])
                _replace_and_delete(p_sub, "submit_fail_done")
            finally:
                view.shutdown()
                view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 4. Synchronous cancel / clear_scene / shutdown inside loadStarted
    # ------------------------------------------------------------------
    def test_04_reentrant_cancel_clear_and_shutdown_in_load_started(self):
        with _force_no_vispy():
            for action in ("cancel", "clear", "shutdown"):
                with self.subTest(action=action):
                    view = self._new_view()
                    cancelled, failed, finished, drained = [], [], [], []
                    worker_ran = threading.Event()
                    view.loadCancelled.connect(lambda j, s: cancelled.append((j, s)))
                    view.loadFailed.connect(lambda j, s, r, h: failed.append((j, s, r, h)))
                    view.loadFinished.connect(lambda j, l: finished.append((j, l)))
                    view.loadsDrained.connect(lambda: drained.append(time.monotonic()))

                    def on_started(jid, _src):
                        if action == "cancel":
                            view.cancel_load(jid)
                        elif action == "clear":
                            view.clear_scene()
                        else:
                            view.shutdown()

                    view.loadStarted.connect(on_started)
                    try:
                        pcd = self.tmp_dir / f"reentrant_{action}.pcd"
                        _write_pcd(pcd)
                        with mock.patch(
                            "qfluentwidgets.components.vispy.scene_view.read_asset",
                            side_effect=lambda *a, **kw: worker_ran.set(),
                        ):
                            jid = view.load_file(pcd)
                        handle = view.get_load_handle(jid)
                        self.assertIsNotNone(handle)
                        self.assertTrue(handle.is_released, msg=_format_diag(handle, f"reentrant_{action}"))
                        self.assertEqual(handle.state, LoadJobState.CANCELLED)
                        self.assertFalse(worker_ran.is_set())
                        self.assertEqual(view.pending_load_count(), 0)
                        self.assertEqual(view.get_resource_stats()["active_jobs"], 0)
                        self.assertEqual([j for j, _ in cancelled], [jid])
                        self.assertEqual(failed, [])
                        self.assertEqual(finished, [])
                        self.assertTrue(_wait_until(lambda: len(drained) == 1))
                        _replace_and_delete(pcd, f"reentrant_{action}")
                    finally:
                        view.shutdown()
                        view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 5. Shutdown before completion (non-blocking) & idempotent calls
    # ------------------------------------------------------------------
    def test_05_shutdown_before_completion_is_non_blocking(self):
        with _force_no_vispy():
            view = self._new_view()
            drained = []
            cancelled = []
            view.loadsDrained.connect(lambda: drained.append(time.monotonic()))
            view.loadCancelled.connect(lambda j, s: cancelled.append((j, s)))

            pcd = self.tmp_dir / "shutdown_hold.pcd"
            _write_pcd(pcd)
            opened = threading.Event()
            gate = threading.Event()
            closed_at = [None]
            real_read = read_asset

            def holding_read(path, opts=None):
                try:
                    with open(path, "rb") as f:
                        opened.set()
                        gate.wait(timeout=5.0)
                        _ = f.read()
                finally:
                    closed_at[0] = time.monotonic()
                return real_read(path, opts)

            with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=holding_read):
                jid = view.load_file(pcd)
                handle = view.get_load_handle(jid)
                self.assertTrue(opened.wait(timeout=2.0))

                t0 = time.monotonic()
                view.shutdown()
                view.shutdown()  # idempotent
                elapsed = time.monotonic() - t0
                self.assertLess(elapsed, 0.5, msg=f"shutdown() blocked for {elapsed:.3f}s")
                self.assertEqual(view.pending_load_count(), 1)
                self.assertFalse(handle.is_released)
                with self.assertRaises(RuntimeError):
                    view.load_file(pcd)

                gate.set()
                self._assert_released_and_deletable(handle, pcd, "shutdown_before_done", closed_at)
                self.assertEqual(handle.state, LoadJobState.CANCELLED)
                self.assertTrue(_wait_until(lambda: len(drained) == 1))
                self.assertEqual(view.pending_load_count(), 0)
                self.assertEqual([j for j, _ in cancelled], [jid])

    # ------------------------------------------------------------------
    # 6. Widget destroyed BEFORE background reader exits
    # ------------------------------------------------------------------
    def test_06_widget_destroyed_before_worker_finishes(self):
        with _force_no_vispy():
            view = self._new_view()
            pcd = self.tmp_dir / "destroyed_hold.pcd"
            _write_pcd(pcd)
            opened = threading.Event()
            gate = threading.Event()
            closed_at = [None]
            real_read = read_asset

            def holding_read(path, opts=None):
                try:
                    with open(path, "rb") as f:
                        opened.set()
                        gate.wait(timeout=5.0)
                        _ = f.read()
                finally:
                    closed_at[0] = time.monotonic()
                return real_read(path, opts)

            with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=holding_read):
                jid = view.load_file(pcd)
                handle = view.get_load_handle(jid)
                self.assertTrue(opened.wait(timeout=2.0))

                # Destroy widget directly without calling shutdown()
                view.deleteLater()
                self.assertTrue(_wait_until(lambda: not is_scene_alive(view)))
                self.assertFalse(handle.is_released)

                gate.set()
                self._assert_released_and_deletable(handle, pcd, "destroyed_before_done", closed_at)
                self.assertEqual(handle.state, LoadJobState.CANCELLED)
                _flush_events(20)

    # ------------------------------------------------------------------
    # 7. Same-path concurrent double load (single-file reentry)
    # ------------------------------------------------------------------
    def test_07_same_path_double_load_waits_for_all_handles(self):
        with _force_no_vispy():
            view = self._new_view(max_workers=2)
            drained = []
            view.loadsDrained.connect(lambda: drained.append(time.monotonic()))
            try:
                pcd = self.tmp_dir / "SharedFile.pcd"
                _write_pcd(pcd)
                alt_path = str(pcd).replace("\\", "/")
                if os.name == "nt":
                    alt_path = alt_path.lower()

                lock = threading.Lock()
                started_events = []
                gate_events = []
                real_read = read_asset

                def holding_read(path, opts=None):
                    opened = threading.Event()
                    gate = threading.Event()
                    with lock:
                        started_events.append(opened)
                        gate_events.append(gate)
                    with open(path, "rb") as f:
                        opened.set()
                        gate.wait(timeout=5.0)
                        _ = f.read()
                    return real_read(path, opts)

                with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=holding_read):
                    j1 = view.load_file(pcd)
                    j2 = view.load_file(alt_path)
                    self.assertTrue(_wait_until(lambda: len(started_events) == 2))
                    for ev in started_events:
                        self.assertTrue(ev.wait(timeout=2.0))

                    handles = view.get_path_load_handles(pcd)
                    self.assertEqual({h.job_id for h in handles}, {j1, j2})
                    self.assertEqual(view.pending_load_count(), 2)

                    # Release only the first task; second still holds the file!
                    self.assertTrue(view.cancel_load(j1))
                    gate_events[0].set()
                    h1 = view.get_load_handle(j1)
                    h2 = view.get_load_handle(j2)
                    self.assertTrue(h1.wait(timeout=5.0), msg=_format_diag(h1, "same_path_h1"))
                    self.assertFalse(view.wait_for_path(pcd, timeout=0.05))
                    self.assertEqual(view.pending_load_count(), 1)
                    _flush_events(15)
                    self.assertEqual(len(drained), 0)

                    # Release the second task; now file is deletable and drain fires once
                    gate_events[1].set()
                    self.assertTrue(view.wait_for_path(pcd, timeout=5.0), msg=_format_diag(h2, "same_path_h2"))
                    self.assertEqual(view.pending_load_count(), 0)
                    self.assertTrue(_wait_until(lambda: len(drained) == 1))
                    _replace_and_delete(pcd, "same_path_done")
            finally:
                view.shutdown()
                view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 8. Clear scene followed by immediate reload (generation isolation)
    # ------------------------------------------------------------------
    def test_08_clear_scene_and_immediate_reload_isolation(self):
        with _force_no_vispy():
            view = self._new_view(max_workers=2)
            finished, cancelled, drained = [], [], []
            view.loadFinished.connect(lambda j, l: finished.append((j, l)))
            view.loadCancelled.connect(lambda j, s: cancelled.append((j, s)))
            view.loadsDrained.connect(lambda: drained.append(time.monotonic()))
            try:
                old_pcd = self.tmp_dir / "old_gen.pcd"
                new_pcd = self.tmp_dir / "new_gen.pcd"
                _write_pcd(old_pcd, count=3)
                _write_pcd(new_pcd, count=5)

                old_started = threading.Event()
                old_gate = threading.Event()
                new_started = threading.Event()
                new_gate = threading.Event()
                real_read = read_asset

                def staged_read(path, opts=None):
                    if Path(path) == old_pcd:
                        with open(path, "rb") as f:
                            old_started.set()
                            old_gate.wait(timeout=5.0)
                            _ = f.read()
                    else:
                        with open(path, "rb") as f:
                            new_started.set()
                            new_gate.wait(timeout=5.0)
                            _ = f.read()
                    return real_read(path, opts)

                with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=staged_read):
                    old_jid = view.load_file(old_pcd, name="stale")
                    h_old = view.get_load_handle(old_jid)
                    self.assertTrue(old_started.wait(timeout=2.0))

                    view.clear_scene()
                    new_jid = view.load_file(new_pcd, name="fresh")
                    h_new = view.get_load_handle(new_jid)
                    self.assertGreater(h_new.generation, h_old.generation)
                    self.assertTrue(new_started.wait(timeout=2.0))

                    # Old job finishes while new job is still running -> no premature drain, no stale layer
                    old_gate.set()
                    self._assert_released_and_deletable(h_old, old_pcd, "old_gen_after_reload")
                    self.assertEqual(h_old.state, LoadJobState.CANCELLED)
                    self.assertEqual(view.pending_load_count(), 1)
                    _flush_events(15)
                    self.assertEqual(len(drained), 0)
                    self.assertEqual(len(view.layers()), 0)

                    # New job completes cleanly
                    new_gate.set()
                    self._assert_released_and_deletable(h_new, new_pcd, "new_gen_after_reload")
                    self.assertEqual(h_new.state, LoadJobState.COMPLETED)
                    self.assertTrue(_wait_until(lambda: len(finished) == 1 and len(drained) == 1))
                    self.assertEqual(finished[0][0], new_jid)
                    self.assertEqual([l.name for l in view.layers()], ["fresh"])
                    self.assertEqual([j for j, _ in cancelled], [old_jid])
            finally:
                view.shutdown()
                view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 9. Stale drain epoch suppression
    # ------------------------------------------------------------------
    def test_09_stale_drain_epoch_does_not_emit(self):
        with _force_no_vispy():
            view = self._new_view()
            drained = []
            view.loadsDrained.connect(lambda: drained.append(time.monotonic()))
            try:
                pcd = self.tmp_dir / "epoch.pcd"
                _write_pcd(pcd)
                started = threading.Event()
                gate = threading.Event()
                real_read = read_asset

                def holding_read(path, opts=None):
                    started.set()
                    gate.wait(timeout=5.0)
                    return real_read(path, opts)

                # Simulate queued stale drain epoch 1 while a new job (epoch 2) is in flight
                view._tracker._drain_epoch = 1
                with mock.patch("qfluentwidgets.components.vispy.scene_view.read_asset", side_effect=holding_read):
                    jid = view.load_file(pcd)
                    self.assertTrue(started.wait(timeout=2.0))
                    # Stale epoch 1 arrives on GUI thread before job completes
                    view._on_loads_drained(1)
                    self.assertEqual(len(drained), 0)

                    gate.set()
                    self.assertTrue(view.wait_for_path(pcd, timeout=5.0))
                    self.assertTrue(_wait_until(lambda: len(drained) == 1))
                    # Duplicate delivery of current epoch is also suppressed
                    view._on_loads_drained(view._tracker._drain_epoch)
                    self.assertEqual(len(drained), 1)
                    _replace_and_delete(pcd, "epoch_done")
            finally:
                view.shutdown()
                view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 10. Stress: 30 iterations per path on real files + real PCD load
    # ------------------------------------------------------------------
    def test_10_stress_30_cycles_cancel_clear_shutdown_and_real_pcd(self):
        loops = 30
        with _force_no_vispy():
            # 10a. cancel_load & clear_scene on a shared view (30 cycles each)
            for mode in ("cancel", "clear"):
                with self.subTest(mode=mode):
                    view = self._new_view(max_workers=2)
                    cancelled, finished, failed = [], [], []
                    view.loadCancelled.connect(lambda j, s: cancelled.append(j))
                    view.loadFinished.connect(lambda j, l: finished.append(j))
                    view.loadFailed.connect(lambda j, s, r, h: failed.append(j))
                    real_read = read_asset
                    try:
                        for i in range(loops):
                            pcd = self.tmp_dir / f"stress_{mode}_{i}.pcd"
                            _write_pcd(pcd, count=8)
                            opened = threading.Event()
                            gate = threading.Event()
                            closed_at = [None]

                            def holding_read(path, opts=None, _o=opened, _g=gate, _c=closed_at):
                                try:
                                    with open(path, "rb") as f:
                                        _o.set()
                                        _g.wait(timeout=5.0)
                                        _ = f.read()
                                finally:
                                    _c[0] = time.monotonic()
                                return real_read(path, opts)

                            with mock.patch(
                                "qfluentwidgets.components.vispy.scene_view.read_asset",
                                side_effect=holding_read,
                            ):
                                jid = view.load_file(pcd)
                                handle = view.get_load_handle(jid)
                                self.assertTrue(opened.wait(timeout=2.0))
                                if mode == "cancel":
                                    self.assertTrue(view.cancel_load(jid))
                                else:
                                    view.clear_scene()
                                gate.set()
                                self._assert_released_and_deletable(
                                    handle, pcd, f"stress_{mode}_{i}", closed_at
                                )
                            _flush_events()
                        self.assertEqual(view.pending_load_count(), 0)
                        self.assertEqual(len(view.layers()), 0)
                        self.assertEqual(len(cancelled), loops)
                        self.assertEqual(len(set(cancelled)), loops)
                        self.assertEqual(finished, [])
                        self.assertEqual(failed, [])
                    finally:
                        view.shutdown()
                        view.wait_for_loads(timeout=5.0)

            # 10b. shutdown() while file handle is open (30 fresh views)
            for i in range(loops):
                view = self._new_view(max_workers=2)
                pcd = self.tmp_dir / f"stress_shutdown_{i}.pcd"
                _write_pcd(pcd, count=8)
                opened = threading.Event()
                gate = threading.Event()
                closed_at = [None]
                real_read = read_asset

                def holding_read(path, opts=None, _o=opened, _g=gate, _c=closed_at):
                    try:
                        with open(path, "rb") as f:
                            _o.set()
                            _g.wait(timeout=5.0)
                            _ = f.read()
                    finally:
                        _c[0] = time.monotonic()
                    return real_read(path, opts)

                with mock.patch(
                    "qfluentwidgets.components.vispy.scene_view.read_asset",
                    side_effect=holding_read,
                ):
                    jid = view.load_file(pcd)
                    handle = view.get_load_handle(jid)
                    self.assertTrue(opened.wait(timeout=2.0))
                    view.shutdown()
                    gate.set()
                    self._assert_released_and_deletable(
                        handle, pcd, f"stress_shutdown_{i}", closed_at
                    )
                    self.assertEqual(view.pending_load_count(), 0)
                _flush_events()

            # 10c. Real PCD load/replace/delete without mocking read_asset
            view = self._new_view(max_workers=2)
            finished, drained = [], []
            view.loadFinished.connect(lambda j, l: finished.append((j, l)))
            view.loadsDrained.connect(lambda: drained.append(time.monotonic()))
            try:
                pcd = self.tmp_dir / "real_roundtrip.pcd"
                for i in range(loops):
                    _write_pcd(pcd, count=16)
                    jid = view.load_file(pcd, name=f"real_{i}")
                    handle = view.get_load_handle(jid)
                    self.assertTrue(handle.wait(timeout=5.0), msg=_format_diag(handle, f"real_pcd_{i}"))
                    self.assertEqual(handle.state, LoadJobState.COMPLETED)
                    self.assertTrue(_wait_until(lambda _n=i + 1: len(finished) == _n))
                    _replace_and_delete(pcd, f"real_{i}")
                self.assertEqual(view.pending_load_count(), 0)
                self.assertEqual(len(view.layers()), loops)
            finally:
                view.shutdown()
                view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 11. Completed handle memory release (weakref + gc)
    # ------------------------------------------------------------------
    def test_11_completed_handle_releases_asset_error_and_future(self):
        with _force_no_vispy():
            view = self._new_view()
            try:
                pcd = self.tmp_dir / "mem_release.pcd"
                _write_pcd(pcd, count=8)
                real_asset = read_asset(pcd)

                class _TrackedAsset:
                    pass

                marker = _TrackedAsset()
                real_asset.metadata["marker"] = marker
                asset_ref = weakref.ref(real_asset)
                marker_ref = weakref.ref(marker)

                with mock.patch(
                    "qfluentwidgets.components.vispy.scene_view.read_asset",
                    return_value=real_asset,
                ):
                    jid = view.load_file(pcd, name="big")
                    handle = view.get_load_handle(jid)
                    del real_asset, marker
                    self.assertTrue(handle.wait(timeout=5.0), msg=_format_diag(handle, "mem_asset"))
                    self.assertTrue(_wait_until(lambda: len(view.layers()) == 1))

                # Completed job must drop outcome & future immediately while handle remains alive
                self.assertIsNone(handle._job.outcome)
                self.assertIsNone(handle._job.future)

                view.clear_scene()
                _flush_events()
                gc.collect()
                self.assertIsNone(asset_ref(), "Completed handle or tracker still holds SceneAsset")
                self.assertIsNone(marker_ref(), "Completed handle or tracker still holds SceneAsset metadata")

                # Error path must also release exception / traceback references
                class _TrackedError(RuntimeError):
                    pass

                err_holder = []

                def raise_tracked(path, opts=None):
                    err = _TrackedError("tracked failure")
                    err_holder.append(weakref.ref(err))
                    raise err

                with mock.patch(
                    "qfluentwidgets.components.vispy.scene_view.read_asset",
                    side_effect=raise_tracked,
                ):
                    ejid = view.load_file(pcd, name="err_big")
                    ehandle = view.get_load_handle(ejid)
                    self.assertTrue(ehandle.wait(timeout=5.0), msg=_format_diag(ehandle, "mem_err"))
                    self.assertEqual(ehandle.state, LoadJobState.FAILED)
                    self.assertTrue(_wait_until(lambda: len(view.error_history) == 1))

                self.assertIsNone(ehandle._job.outcome)
                self.assertIsNone(ehandle._job.future)
                gc.collect()
                self.assertIsNone(err_holder[0](), "Completed handle or tracker still holds exception object")
                _replace_and_delete(pcd, "mem_done")
            finally:
                view.shutdown()
                view.wait_for_loads(timeout=5.0)

    # ------------------------------------------------------------------
    # 12. Bounded recent handles while oldest job stays in-flight
    # ------------------------------------------------------------------
    def test_12_recent_handles_bounded_with_stuck_oldest_inflight(self):
        with _force_no_vispy():
            view = self._new_view(max_workers=2)
            try:
                # Use a small cap to test eviction deterministically
                view._tracker._max_recent_handles = 4
                stuck_pcd = self.tmp_dir / "stuck.pcd"
                _write_pcd(stuck_pcd)
                started = threading.Event()
                gate = threading.Event()
                real_read = read_asset

                def maybe_block(path, opts=None):
                    if Path(path) == stuck_pcd:
                        started.set()
                        gate.wait(timeout=5.0)
                    return real_read(path, opts)

                with mock.patch(
                    "qfluentwidgets.components.vispy.scene_view.read_asset",
                    side_effect=maybe_block,
                ):
                    stuck_jid = view.load_file(stuck_pcd)
                    stuck_handle = view.get_load_handle(stuck_jid)
                    self.assertTrue(started.wait(timeout=2.0))

                    done_jids = []
                    for i in range(10):
                        p = self.tmp_dir / f"done_{i}.pcd"
                        _write_pcd(p)
                        jid = view.load_file(p)
                        done_jids.append(jid)
                        h = view.get_load_handle(jid)
                        self.assertTrue(h.wait(timeout=5.0), msg=_format_diag(h, f"evict_{i}"))
                        _replace_and_delete(p, f"evict_{i}")

                    # Stuck oldest job MUST stay in-flight and retrievable; recent history capped at 4
                    self.assertEqual(view.pending_load_count(), 1)
                    self.assertIs(view.get_load_handle(stuck_jid), stuck_handle)
                    self.assertEqual(len(view._tracker._recent_handles), 4)
                    self.assertIsNone(view.get_load_handle(done_jids[0]))
                    self.assertIsNotNone(view.get_load_handle(done_jids[-1]))

                    gate.set()
                    self.assertTrue(stuck_handle.wait(timeout=5.0), msg=_format_diag(stuck_handle, "stuck_done"))
                    self.assertEqual(view.pending_load_count(), 0)
                    self.assertEqual(len(view._tracker._recent_handles), 4)
                    self.assertIs(view.get_load_handle(stuck_jid), stuck_handle)
                    _replace_and_delete(stuck_pcd, "stuck_done")
            finally:
                view.shutdown()
                view.wait_for_loads(timeout=5.0)
        self.assertGreater(_MAX_RETAINED_HANDLES, 0)

    # ------------------------------------------------------------------
    # 13. _wait_for_handles checks all handles even when timeout expires
    # ------------------------------------------------------------------
    def test_13_wait_for_handles_verifies_remaining_handles_on_timeout(self):
        class _FakeHandle:
            def __init__(self, done: bool):
                self.is_done = done

            def wait(self, timeout=None):
                return self.is_done

        h_done = _FakeHandle(True)
        h_pending = _FakeHandle(False)

        self.assertFalse(_wait_for_handles([h_done, h_pending], timeout=0.0))
        self.assertFalse(_wait_for_handles([h_done, h_pending], timeout=0.02))
        self.assertTrue(_wait_for_handles([h_done, _FakeHandle(True)], timeout=0.0))
        self.assertTrue(_wait_for_handles([], timeout=0.0))

    # ------------------------------------------------------------------
    # 14. 30 create/destroy cycles with failed async load, destroyed & weakref
    # ------------------------------------------------------------------
    def test_14_stress_30_create_destroy_error_weakref_gc(self):
        loops = 30
        with _force_no_vispy():
            pcd = self.tmp_dir / "destroy_err_cycle.pcd"
            _write_pcd(pcd, count=8)

            class _TrackedCycleError(RuntimeError):
                pass

            err_refs = []
            view_refs = []
            destroyed_flags = []

            for i in range(loops):
                destroyed = []

                def raise_err(path, opts=None, _idx=i):
                    err = _TrackedCycleError(f"cycle failure {_idx}")
                    err_refs.append(weakref.ref(err))
                    raise err

                view = self._new_view(max_workers=1)
                view_refs.append(weakref.ref(view))
                view.destroyed.connect(lambda *_a, _d=destroyed: _d.append(True))
                destroyed_flags.append(destroyed)

                with mock.patch(
                    "qfluentwidgets.components.vispy.scene_view.read_asset",
                    side_effect=raise_err,
                ):
                    jid = view.load_file(pcd, name=f"err_{i}")
                    handle = view.get_load_handle(jid)
                    self.assertTrue(handle.wait(timeout=5.0), msg=_format_diag(handle, f"cycle_{i}"))
                    self.assertEqual(handle.state, LoadJobState.FAILED)
                    self.assertTrue(_wait_until(lambda _v=view: len(_v.error_history) == 1))
                    self.assertIsNone(handle._job.outcome)
                    self.assertIsNone(handle._job.future)

                view.deleteLater()
                _flush_events()
                self.assertTrue(_wait_until(lambda _v=view: not is_scene_alive(_v)))
                del view, handle

            _flush_events(10)
            gc.collect()

            for idx, destroyed in enumerate(destroyed_flags):
                self.assertTrue(destroyed, f"cycle {idx}: destroyed signal did not fire")
            alive_views = [r() for r in view_refs if r() is not None]
            alive_errs = [r() for r in err_refs if r() is not None]
            self.assertEqual(alive_views, [], f"Leaked VispySceneView instances: {len(alive_views)}")
            self.assertEqual(alive_errs, [], f"Leaked exception instances: {len(alive_errs)}")
            _replace_and_delete(pcd, "destroy_err_done")


if __name__ == "__main__":
    unittest.main()
