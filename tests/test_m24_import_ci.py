# coding:utf-8
"""M24.4 deterministic regression tests for DropImportPipeline writer-hook recovery & CI workflow."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_FILE = REPO_ROOT / ".github" / "workflows" / "tests.yml"
RUNNER_SCRIPT = REPO_ROOT / "scripts" / "run_test_suites.py"
TESTS_DIR = REPO_ROOT / "tests"

for _p in (str(REPO_ROOT), str(REPO_ROOT / "scripts"), str(REPO_ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from PySide6.QtCore import QEvent, QLocale
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from examples.app_workflows.drop_import_pipeline_app import (
    DropImportPipelinePage,
    ItemImportStatus,
    PipelinePhase,
)
import run_test_suites  # noqa: E402
from test_m21_ci_runner import _load_yaml  # noqa: E402


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush():
    app = _get_app()
    app.sendPostedEvents()
    app.processEvents()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


class TestM24DropImportRecovery(unittest.TestCase):
    """M24.4 writer-hook commit failure recovery, notify isolation, and concurrency guards."""

    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp = self._tmpdir.name
        self.page = DropImportPipelinePage(locale=QLocale(QLocale.English, QLocale.UnitedStates))
        self.page.setPreflightDelayMs(0)
        self.page.setImportStepDelayMs(0)
        self.page.resize(980, 720)
        self.page.show()
        _flush()

    def tearDown(self):
        if isValid(self.page):
            self.page.shutdown()
            self.page.close()
            self.page.deleteLater()
        _flush()
        self._tmpdir.cleanup()

    def _make_file(self, name: str, content: bytes = b"payload") -> str:
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(content)
        return os.path.normpath(path)

    def _wait_until_inactive(self, timeout_ms: int = 2000):
        elapsed = 0
        step = 10
        while self.page.isRunActive() and elapsed < timeout_ms:
            QTest.qWait(step)
            _flush()
            elapsed += step
        self.assertFalse(self.page.isRunActive(), f"Pipeline stayed active after {timeout_ms}ms")

    # ------------------------------------------------------------------
    # 1. Writer hook failure recovery (sync delay=0 and timer delay>0)
    # ------------------------------------------------------------------
    def _assert_writer_hook_failure_and_retry(self, step_delay_ms: int):
        target = self._make_file(f"fail_d{step_delay_ms}.csv", b"a,b\n1,2\n")
        self.page.stagePaths([target])
        self.page.setImportStepDelayMs(step_delay_ms)
        self.assertTrue(self.page.runPreflight())

        written_events = []
        notify_calls = []
        self.page.itemWritten.connect(lambda *args: written_events.append(args))
        self.page.setPostWriteNotifyHook(lambda item, epoch, trace: notify_calls.append((item.path, epoch, trace)))

        def _failing_writer(_item, _epoch, _trace):
            raise OSError("disk full")

        self.page.setWriterHook(_failing_writer)

        # Must NEVER raise out of startImport() or timer callbacks.
        self.assertTrue(self.page.startImport())
        self._wait_until_inactive()

        item = self.page.items()[0]
        self.assertEqual(self.page.writeLog(), [])
        self.assertEqual(item.write_count, 0)
        self.assertEqual(item.committed_key, "")
        self.assertEqual(written_events, [])
        self.assertEqual(notify_calls, [])
        self.assertEqual(item.import_status, ItemImportStatus.FAILED)
        self.assertEqual(self.page.phase(), PipelinePhase.PARTIAL_FAILURE)
        self.assertFalse(self.page.isRunActive())
        self.assertIn("OSError", item.last_error)
        self.assertIn("disk full", item.last_error)
        self.assertIn(item.trace_id, item.last_error)
        self.assertEqual(len(item.attempt_history), 1)
        self.assertEqual(item.attempt_history[0].status, "failed")
        self.assertFalse(item.attempt_history[0].wrote)
        self.assertEqual(item.attempt_history[0].trace_id, item.trace_id)
        self.assertIn("disk full", item.attempt_history[0].error)
        self.assertTrue(self.page.retryButton.isEnabled())

        # Table cell should show error and trace_id without duplicating [trace_id] twice.
        err_cell = self.page.resultTable.item(0, 5).text()
        self.assertEqual(err_cell.count(f"[{item.trace_id}]"), 1)

        # Retry with healthy writer hook -> commits cleanly once.
        committed = []
        self.page.setWriterHook(lambda it, epoch, trace: committed.append((it.path, epoch, trace, it.write_count)))
        self.assertTrue(self.page.retryFailedOnly())
        self._wait_until_inactive()

        item = self.page.items()[0]
        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        self.assertEqual(item.import_status, ItemImportStatus.SUCCEEDED)
        self.assertEqual(item.write_count, 1)
        self.assertEqual(len(self.page.writeLog()), 1)
        self.assertEqual(len(committed), 1)
        # Writer hook ran before write_count was incremented.
        self.assertEqual(committed[0][3], 0)
        self.assertEqual(len(written_events), 1)
        self.assertEqual(len(notify_calls), 1)
        self.assertEqual(len(item.attempt_history), 2)
        self.assertEqual(item.attempt_history[1].status, "succeeded")
        self.assertTrue(item.attempt_history[1].wrote)
        self.assertEqual(item.last_error, "")

    def test_writer_hook_oserror_sync_delay_zero(self):
        self._assert_writer_hook_failure_and_retry(step_delay_ms=0)

    def test_writer_hook_oserror_timer_delay_nonzero(self):
        self._assert_writer_hook_failure_and_retry(step_delay_ms=20)

    # ------------------------------------------------------------------
    # 2. Mixed batch where middle item writerHook raises OSError
    # ------------------------------------------------------------------
    def test_mixed_batch_writer_hook_failure_retries_failed_only(self):
        f1 = self._make_file("one.csv", b"1")
        f2 = self._make_file("two.csv", b"2")
        f3 = self._make_file("three.csv", b"3")
        self.page.stagePaths([f1, f2, f3])
        self.assertTrue(self.page.runPreflight())

        calls_round1 = []

        def _writer_round1(item, _epoch, _trace):
            calls_round1.append(os.path.basename(item.path))
            if item.path == f2:
                raise OSError("disk full on item 2")

        self.page.setWriterHook(_writer_round1)
        self.assertTrue(self.page.startImport())
        self._wait_until_inactive()

        self.assertEqual(calls_round1, ["one.csv", "two.csv", "three.csv"])
        self.assertEqual(self.page.phase(), PipelinePhase.PARTIAL_FAILURE)
        self.assertFalse(self.page.isRunActive())

        items = self.page.items()
        self.assertEqual(items[0].import_status, ItemImportStatus.SUCCEEDED)
        self.assertEqual(items[0].write_count, 1)
        self.assertEqual(items[1].import_status, ItemImportStatus.FAILED)
        self.assertEqual(items[1].write_count, 0)
        self.assertEqual(items[2].import_status, ItemImportStatus.SUCCEEDED)
        self.assertEqual(items[2].write_count, 1)
        self.assertEqual(len(self.page.writeLog()), 2)

        calls_round2 = []
        self.page.setWriterHook(lambda item, _epoch, _trace: calls_round2.append(os.path.basename(item.path)))
        self.assertTrue(self.page.retryFailedOnly())
        self._wait_until_inactive()

        self.assertEqual(calls_round2, ["two.csv"])
        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        self.assertEqual(len(self.page.writeLog()), 3)
        for it in self.page.items():
            self.assertEqual(it.import_status, ItemImportStatus.SUCCEEDED)
            self.assertEqual(it.write_count, 1)

    # ------------------------------------------------------------------
    # 3. Post-write notification hook failure is isolated
    # ------------------------------------------------------------------
    def test_post_write_notify_hook_failure_is_isolated(self):
        target = self._make_file("notify_fail.json", b'{"ok": true}')
        self.page.stagePaths([target])
        self.assertTrue(self.page.runPreflight())

        written_events = []
        self.page.itemWritten.connect(lambda *args: written_events.append(args))

        def _failing_notify(_item, _epoch, _trace):
            raise RuntimeError("toast failed")

        self.page.setPostWriteNotifyHook(_failing_notify)
        self.assertTrue(self.page.startImport())
        self._wait_until_inactive()

        item = self.page.items()[0]
        self.assertFalse(self.page.isRunActive())
        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        self.assertEqual(item.import_status, ItemImportStatus.SUCCEEDED)
        self.assertEqual(item.write_count, 1)
        self.assertEqual(item.last_error, "")
        self.assertEqual(len(self.page.writeLog()), 1)
        self.assertEqual(len(written_events), 1)

        warnings = self.page.notifyWarnings()
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0][0], target)
        self.assertEqual(warnings[0][1], item.trace_id)
        self.assertIn("RuntimeError", warnings[0][3])
        self.assertIn("toast failed", warnings[0][3])
        self.assertIn(item.trace_id, warnings[0][3])
        self.assertEqual(len(item.notify_warnings), 1)

        # Retry must NOT re-write an item whose commit succeeded despite notification error.
        self.assertFalse(self.page.retryFailedOnly())
        self.assertEqual(item.write_count, 1)
        self.assertEqual(len(self.page.writeLog()), 1)

    # ------------------------------------------------------------------
    # 4. Cancel while RUNNING + late callback does not stick or pollute new run
    # ------------------------------------------------------------------
    def test_cancel_while_running_and_late_callback_do_not_corrupt_new_run(self):
        target = self._make_file("cancel_race.txt", b"race")
        self.page.stagePaths([target])
        self.assertTrue(self.page.runPreflight())
        self.page.setHoldImportResponse(True)

        self.assertTrue(self.page.startImport())
        self.assertTrue(self.page.isRunActive())
        self.assertEqual(self.page.items()[0].import_status, ItemImportStatus.RUNNING)
        held = self.page.deferredCallbacks()
        self.assertEqual(len(held), 1)
        stale_cb = held[0]

        self.assertTrue(self.page.cancelActiveRun())
        self.assertFalse(self.page.isRunActive())
        self.assertEqual(self.page.items()[0].import_status, ItemImportStatus.CANCELLED)

        # Start a new retry run and leave its item RUNNING while delivering the stale callback.
        self.assertTrue(self.page.retryFailedOnly())
        self.assertTrue(self.page.isRunActive())
        self.assertEqual(self.page.items()[0].import_status, ItemImportStatus.RUNNING)

        # Deliver stale callback from cancelled run -> ignored, new run untouched!
        self.assertFalse(self.page.deliverDeferredCallback(stale_cb))
        self.assertEqual(self.page.ignoredStaleCallbacks(), 1)
        self.assertTrue(self.page.isRunActive())
        self.assertEqual(self.page.items()[0].import_status, ItemImportStatus.RUNNING)
        self.assertEqual(self.page.writeLog(), [])

        # Complete the active retry run cleanly.
        self.assertTrue(self.page.deliverNextDeferredCallback())
        self.assertFalse(self.page.isRunActive())
        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        self.assertEqual(self.page.items()[0].import_status, ItemImportStatus.SUCCEEDED)
        self.assertEqual(self.page.items()[0].write_count, 1)
        self.assertEqual(len(self.page.writeLog()), 1)

    # ------------------------------------------------------------------
    # 5. Duplicate startImport() while active is safely rejected
    # ------------------------------------------------------------------
    def test_duplicate_start_import_while_active_is_safely_rejected(self):
        f1 = self._make_file("dup1.txt", b"a")
        f2 = self._make_file("dup2.txt", b"b")
        self.page.stagePaths([f1, f2])
        self.assertTrue(self.page.runPreflight())
        self.page.setHoldImportResponse(True)

        blocked = []
        self.page.duplicateSubmitBlocked.connect(blocked.append)

        self.assertTrue(self.page.startImport())
        active_epoch = self.page.currentRunEpoch()
        self.assertFalse(self.page.startImport())
        self.assertFalse(self.page.startImport())
        self.assertEqual(blocked, ["import_while_active", "import_while_active"])
        self.assertEqual(self.page.currentRunEpoch(), active_epoch)
        self.assertTrue(self.page.isRunActive())

        # Finish active run cleanly.
        self.page.setHoldImportResponse(False)
        while self.page.deferredCallbacks():
            self.assertTrue(self.page.deliverNextDeferredCallback())

        self.assertFalse(self.page.isRunActive())
        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        self.assertEqual(len(self.page.writeLog()), 2)
        for it in self.page.items():
            self.assertEqual(it.write_count, 1)


class TestM24CIWorkflowAndDiscovery(unittest.TestCase):
    """Verify CI triggers cover app_workflows and every test file is classified."""

    def test_workflow_paths_include_app_workflows(self):
        self.assertTrue(WORKFLOW_FILE.is_file())
        data = _load_yaml(WORKFLOW_FILE)
        on_cfg = data.get("on", data.get(True))
        self.assertIsInstance(on_cfg, dict)

        for event in ("push", "pull_request"):
            paths = on_cfg[event]["paths"]
            self.assertIn("examples/app_workflows/**", paths, f"Missing examples/app_workflows/** in {event}.paths")
            self.assertIn("examples/liber_gallery/**", paths)

        raw = WORKFLOW_FILE.read_text(encoding="utf-8")
        self.assertNotIn("\t", raw)
        self.assertNotIn("cache: pip", raw.lower())
        self.assertEqual(data["permissions"]["contents"], "read")

    def test_every_test_file_on_disk_is_classified(self):
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = str(REPO_ROOT)

        proc = subprocess.run(
            [sys.executable, "-B", "-X", "faulthandler", str(RUNNER_SCRIPT), "--tier", "full", "--list"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        full_set = {line.strip() for line in proc.stdout.splitlines() if line.strip()}
        excluded_set = set(run_test_suites.EXCLUDED_LEGACY_SCRIPTS)
        disk_set = {p.name for p in TESTS_DIR.glob("test_*.py") if p.is_file()}

        unclassified = sorted(disk_set - full_set - excluded_set)
        self.assertEqual(unclassified, [], f"Silently unclassified test files: {unclassified}")
        self.assertIn("test_m24_import_ci.py", full_set)


if __name__ == "__main__":
    unittest.main()
