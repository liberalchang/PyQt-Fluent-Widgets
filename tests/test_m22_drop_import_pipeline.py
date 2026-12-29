# coding:utf-8
"""M22 deterministic regression tests for DropImportPipelinePage / DropImportPipelineWindow."""

import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QLocale, QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from examples.app_workflows.drop_import_pipeline_app import (
    DropImportPipelinePage,
    DropImportPipelineWindow,
    ItemImportStatus,
    ItemPreflightStatus,
    PipelinePhase,
    RejectReason,
)
from qfluentwidgets.components.widgets.feedback_progress import StepStatus
from qfluentwidgets.components.widgets.state_view import ViewState


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush():
    app = _get_app()
    app.sendPostedEvents()
    app.processEvents()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


def _simulate_drop(widget, paths, action=Qt.CopyAction):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(p) for p in paths])
    pos = QPoint(max(10, widget.width() // 2), max(10, widget.height() // 2))
    enter = QDragEnterEvent(pos, action, mime, Qt.LeftButton, Qt.NoModifier)
    widget.dragEnterEvent(enter)
    drop = QDropEvent(QPointF(pos), action, mime, Qt.LeftButton, Qt.NoModifier)
    widget.dropEvent(drop)
    return enter, drop


class TestM22DropImportPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp = self._tmpdir.name
        self.page = DropImportPipelinePage(locale=QLocale(QLocale.English, QLocale.UnitedStates))
        self.page.setImportStepDelayMs(0)
        self.page.setPreflightDelayMs(0)
        self.page.setMaxFileSizeBytes(1024)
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

    def _make_file(self, name: str, content: bytes = b"hello") -> str:
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(content)
        return os.path.normpath(path)

    # ------------------------------------------------------------------
    # 1. Pure-keyboard end-to-end flow + traceable result table
    # ------------------------------------------------------------------
    def test_pure_keyboard_end_to_end_preflight_reasons_and_traceable_table(self):
        valid_a = self._make_file("alpha.csv", b"a,b\n1,2\n")
        valid_b = self._make_file("beta.json", b'{"ok": true}')
        bad_ext = self._make_file("script.exe", b"MZ")
        oversized = self._make_file("huge.txt", b"x" * 2048)
        missing = os.path.normpath(os.path.join(self.tmp, "does_not_exist.csv"))

        # Feed valid, duplicate, missing, bad extension, and oversized via keyboard browse.
        batch = [valid_a, valid_a, valid_b, missing, bad_ext, oversized]
        self.page.setDialogHandler(lambda *_args: list(batch))

        # Trigger browse purely by keyboard (Enter on focused drop zone).
        self.page.dropWidget.setFocus()
        _flush()
        QTest.keyClick(self.page.dropWidget, Qt.Key_Return)
        _flush()

        self.assertEqual(len(self.page.items()), 6)
        self.assertEqual(self.page.stateView.state(), ViewState.CONTENT)

        # Trigger preflight purely by keyboard (Space on preflightButton).
        self.page.preflightButton.setFocus()
        _flush()
        QTest.keyClick(self.page.preflightButton, Qt.Key_Space)
        _flush()

        self.assertEqual(self.page.phase(), PipelinePhase.PREFLIGHT_READY)
        by_items = self.page.items()
        reasons = [(os.path.basename(it.path), it.preflight_status, it.reject_reason) for it in by_items]
        self.assertEqual(
            reasons,
            [
                ("alpha.csv", ItemPreflightStatus.VALID, RejectReason.NONE),
                ("alpha.csv", ItemPreflightStatus.REJECTED, RejectReason.DUPLICATE),
                ("beta.json", ItemPreflightStatus.VALID, RejectReason.NONE),
                ("does_not_exist.csv", ItemPreflightStatus.REJECTED, RejectReason.MISSING),
                ("script.exe", ItemPreflightStatus.REJECTED, RejectReason.BAD_EXTENSION),
                ("huge.txt", ItemPreflightStatus.REJECTED, RejectReason.OVERSIZED),
            ],
        )

        # Trigger import purely by keyboard (Space on startButton).
        self.page.startButton.setFocus()
        _flush()
        QTest.keyClick(self.page.startButton, Qt.Key_Space)
        _flush()

        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        for i in range(4):
            self.assertEqual(self.page.stepProgressBar.stepStatus(i), StepStatus.COMPLETED)
        self.assertEqual(self.page.stepProgressBar.currentStep(), 3)

        # Verify exact write counts and traceable result table columns.
        counts = self.page.writeCountByPath()
        self.assertEqual(counts[valid_a], 1)
        self.assertEqual(counts[valid_b], 1)
        self.assertEqual(counts[missing], 0)
        self.assertEqual(counts[bad_ext], 0)
        self.assertEqual(counts[oversized], 0)

        self.assertEqual(self.page.resultTable.rowCount(), 6)
        # Valid rows have non-empty trace ID, attempt_count=1, write_count=1, timestamp.
        self.assertEqual(self.page.resultTable.item(0, 3).text(), "1")
        self.assertEqual(self.page.resultTable.item(0, 4).text(), "1")
        self.assertTrue(self.page.resultTable.item(0, 5).text().startswith("TR-"))
        self.assertTrue(bool(self.page.resultTable.item(0, 6).text()))
        # Duplicate row explicitly reports duplicate and skipped.
        self.assertIn("duplicate", self.page.resultTable.item(1, 1).text())
        self.assertEqual(self.page.resultTable.item(1, 4).text(), "0")

    def test_real_drag_drop_event_captures_valid_and_missing(self):
        valid = self._make_file("dropped.csv", b"1,2,3")
        missing = os.path.normpath(os.path.join(self.tmp, "missing_drop.csv"))

        _simulate_drop(self.page.dropWidget, [valid, missing])
        _flush()

        self.assertEqual(len(self.page.items()), 2)
        self.assertTrue(self.page.runPreflight())
        _flush()
        status_map = {os.path.basename(it.path): (it.preflight_status, it.reject_reason) for it in self.page.items()}
        self.assertEqual(status_map["dropped.csv"], (ItemPreflightStatus.VALID, RejectReason.NONE))
        self.assertEqual(status_map["missing_drop.csv"], (ItemPreflightStatus.REJECTED, RejectReason.MISSING))

    # ------------------------------------------------------------------
    # 2. Cancel mid-flight + discard late callback + retry remaining
    # ------------------------------------------------------------------
    def test_cancel_mid_flight_discards_late_callback_and_retries_remaining_only(self):
        files = [self._make_file(f"f{i}.txt", f"data-{i}".encode()) for i in range(5)]
        self.page.stagePaths(files)
        self.assertTrue(self.page.runPreflight())

        self.page.setHoldImportResponse(True)
        stale_events = []
        self.page.staleCallbackIgnored.connect(stale_events.append)

        self.assertTrue(self.page.startImport())
        self.assertTrue(self.page.isRunActive())

        # Complete first 2 files cleanly.
        self.assertTrue(self.page.deliverNextDeferredCallback())
        self.assertTrue(self.page.deliverNextDeferredCallback())
        # 3rd file is now running with a held callback handle.
        held_from_cancelled_run = self.page.deferredCallbacks()
        self.assertEqual(len(held_from_cancelled_run), 1)
        late_handle = held_from_cancelled_run[0]

        # Cancel mid-flight using Escape key!
        QTest.keyClick(self.page, Qt.Key_Escape)
        _flush()

        self.assertFalse(self.page.isRunActive())
        self.assertEqual(self.page.phase(), PipelinePhase.CANCELLED)
        self.assertEqual(self.page.stepProgressBar.stepStatus(2), StepStatus.ERROR)

        # Deliver the late callback from the cancelled run -> MUST be ignored!
        self.assertFalse(self.page.deliverDeferredCallback(late_handle))
        self.assertEqual(self.page.ignoredStaleCallbacks(), 1)
        self.assertEqual(len(stale_events), 1)

        items = self.page.items()
        self.assertEqual(items[0].import_status, ItemImportStatus.SUCCEEDED)
        self.assertEqual(items[1].import_status, ItemImportStatus.SUCCEEDED)
        for it in items[2:]:
            self.assertEqual(it.import_status, ItemImportStatus.CANCELLED)
            self.assertEqual(it.write_count, 0)

        # Resume remaining items via Retry Failed Only (Ctrl+R).
        self.page.setHoldImportResponse(False)
        written_paths = []
        self.page.setWriterHook(lambda item, _epoch, _trace: written_paths.append(os.path.basename(item.path)))

        QTest.keyClick(self.page, Qt.Key_R, Qt.ControlModifier)
        _flush()

        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        # ONLY the 3 cancelled files should have been written during retry.
        self.assertEqual(written_paths, ["f2.txt", "f3.txt", "f4.txt"])
        for it in self.page.items():
            self.assertEqual(it.import_status, ItemImportStatus.SUCCEEDED)
            self.assertEqual(it.write_count, 1)

    # ------------------------------------------------------------------
    # 3. Partial failure + Retry Failed Only (exact write_count == 1)
    # ------------------------------------------------------------------
    def test_partial_failure_retry_failed_only_never_rewrites_succeeded(self):
        files = [self._make_file(f"doc_{i}.md", f"content {i}".encode()) for i in range(5)]
        self.page.stagePaths(files)
        self.page.setTransientFailFiles([files[1], files[3]])

        self.assertTrue(self.page.runPreflight())
        written_attempt_1 = []
        self.page.setWriterHook(lambda item, _epoch, _trace: written_attempt_1.append(os.path.basename(item.path)))

        self.assertTrue(self.page.startImport())
        _flush()

        self.assertEqual(self.page.phase(), PipelinePhase.PARTIAL_FAILURE)
        self.assertTrue(self.page.startButton.isError())
        self.assertEqual(self.page.stepProgressBar.stepStatus(2), StepStatus.ERROR)
        self.assertTrue(self.page.retryButton.isEnabled())
        self.assertEqual(written_attempt_1, ["doc_0.md", "doc_2.md", "doc_4.md"])

        items = self.page.items()
        for idx in (0, 2, 4):
            self.assertEqual(items[idx].import_status, ItemImportStatus.SUCCEEDED)
            self.assertEqual(items[idx].write_count, 1)
            self.assertEqual(items[idx].attempt_count, 1)
        for idx in (1, 3):
            self.assertEqual(items[idx].import_status, ItemImportStatus.FAILED)
            self.assertEqual(items[idx].write_count, 0)
            self.assertEqual(items[idx].attempt_count, 1)

        # Retry Failed Only via Ctrl+R.
        written_retry = []
        self.page.setWriterHook(lambda item, _epoch, _trace: written_retry.append(os.path.basename(item.path)))

        QTest.keyClick(self.page, Qt.Key_R, Qt.ControlModifier)
        _flush()

        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        self.assertEqual(written_retry, ["doc_1.md", "doc_3.md"])

        for idx, it in enumerate(self.page.items()):
            self.assertEqual(it.import_status, ItemImportStatus.SUCCEEDED)
            self.assertEqual(it.write_count, 1, f"item {idx} write_count must be exactly 1")
            if idx in (0, 2, 4):
                self.assertEqual(it.attempt_count, 1)
                self.assertEqual(len(it.attempt_history), 1)
            else:
                self.assertEqual(it.attempt_count, 2)
                self.assertEqual(len(it.attempt_history), 2)
                self.assertEqual(it.attempt_history[0].status, "failed")
                self.assertFalse(it.attempt_history[0].wrote)
                self.assertEqual(it.attempt_history[1].status, "succeeded")
                self.assertTrue(it.attempt_history[1].wrote)

        # Retrying again when nothing failed is a no-op and never re-writes.
        written_extra = []
        self.page.setWriterHook(lambda item, _epoch, _trace: written_extra.append(item.path))
        self.assertFalse(self.page.retryFailedOnly())
        self.assertEqual(written_extra, [])

    def test_permanent_failure_never_writes(self):
        good = self._make_file("good.csv", b"ok")
        bad = self._make_file("bad.csv", b"fail")
        self.page.stagePaths([good, bad])
        self.page.setAlwaysFailFiles([bad])
        self.assertTrue(self.page.runPreflight())
        self.assertTrue(self.page.startImport())
        self.assertEqual(self.page.phase(), PipelinePhase.PARTIAL_FAILURE)
        self.assertTrue(self.page.retryFailedOnly())
        self.assertEqual(self.page.phase(), PipelinePhase.PARTIAL_FAILURE)
        counts = self.page.writeCountByPath()
        self.assertEqual(counts[good], 1)
        self.assertEqual(counts[bad], 0)
        self.assertEqual(self.page.items()[1].attempt_count, 2)

    # ------------------------------------------------------------------
    # 4. Slow / out-of-order response never overwrites newer selection
    # ------------------------------------------------------------------
    def test_slow_out_of_order_preflight_response_never_overwrites_newer_selection(self):
        old_file = self._make_file("old_batch.csv", b"old")
        new_file = self._make_file("new_batch.csv", b"new")

        self.page.stagePaths([old_file])
        self.page.setHoldPreflightResponse(True)
        self.assertTrue(self.page.runPreflight())
        self.assertEqual(self.page.phase(), PipelinePhase.PREFLIGHT_RUNNING)
        old_handles = self.page.deferredCallbacks()
        self.assertEqual(len(old_handles), 1)
        old_run_epoch = self.page.currentRunEpoch()
        old_sel_epoch = self.page.currentSelectionEpoch()

        # User replaces selection while old preflight is still in flight.
        self.page.setHoldPreflightResponse(False)
        self.page.stagePaths([new_file], replace=True)
        self.assertTrue(self.page.runPreflight())
        self.assertEqual(self.page.phase(), PipelinePhase.PREFLIGHT_READY)
        self.assertEqual([os.path.basename(it.path) for it in self.page.items()], ["new_batch.csv"])

        # Now deliver the slow response from the old run -> MUST be ignored!
        self.assertFalse(self.page.deliverDeferredCallback(old_handles[0]))
        self.assertGreaterEqual(self.page.ignoredStaleCallbacks(), 1)
        self.assertEqual([os.path.basename(it.path) for it in self.page.items()], ["new_batch.csv"])
        self.assertEqual(self.page.phase(), PipelinePhase.PREFLIGHT_READY)

        # Also test direct programmatic stale injection hooks.
        self.assertFalse(self.page.injectLatePreflightCallback(old_run_epoch, old_sel_epoch, []))
        self.assertFalse(
            self.page.injectLateImportCallback(
                old_run_epoch,
                old_sel_epoch,
                self.page.items()[0].item_id,
                ItemImportStatus.FAILED,
                trace_id="STALE-TRACE",
                error="stale error",
            )
        )
        self.assertEqual(self.page.items()[0].import_status, ItemImportStatus.QUEUED)
        self.assertNotEqual(self.page.items()[0].trace_id, "STALE-TRACE")

    def test_timer_delayed_preflight_cancelled_cleanly(self):
        path = self._make_file("delayed.txt", b"delay")
        self.page.stagePaths([path])
        self.page.setPreflightDelayMs(40)
        self.assertTrue(self.page.runPreflight())
        self.assertTrue(self.page.isRunActive())
        self.assertTrue(self.page.cancelActiveRun())
        self.assertEqual(self.page.phase(), PipelinePhase.CANCELLED)

        # Let the cancelled timer fire -> must be ignored without changing phase.
        QTest.qWait(80)
        _flush()
        self.assertEqual(self.page.phase(), PipelinePhase.CANCELLED)
        self.assertEqual(self.page.ignoredStaleCallbacks(), 1)

    # ------------------------------------------------------------------
    # 5. Empty / all-invalid selection & recovery
    # ------------------------------------------------------------------
    def test_empty_and_all_invalid_selection_recover_cleanly(self):
        # Empty selection
        self.assertFalse(self.page.runPreflight())
        self.assertEqual(self.page.phase(), PipelinePhase.PREFLIGHT_EMPTY)
        self.assertEqual(self.page.stateView.state(), ViewState.EMPTY)
        self.assertFalse(self.page.startImport())
        self.assertEqual(self.page.writeLog(), [])

        # All-invalid selection
        bad_ext = self._make_file("bad.bin", b"01")
        oversized = self._make_file("big.csv", b"z" * 2048)
        missing = os.path.normpath(os.path.join(self.tmp, "ghost.json"))
        self.page.stagePaths([bad_ext, oversized, missing])
        self.assertTrue(self.page.runPreflight())
        self.assertEqual(self.page.phase(), PipelinePhase.PREFLIGHT_ALL_INVALID)
        self.assertEqual(self.page.stateView.state(), ViewState.ERROR)
        self.assertEqual(self.page.stepProgressBar.stepStatus(1), StepStatus.ERROR)
        self.assertFalse(self.page.startImport())
        self.assertEqual(self.page.writeLog(), [])

        # Recover by adding a valid file.
        good = self._make_file("recover.csv", b"ok,1")
        self.page.stagePaths([good], replace=True)
        self.assertEqual(self.page.stateView.state(), ViewState.CONTENT)
        self.assertTrue(self.page.runPreflight())
        self.assertEqual(self.page.phase(), PipelinePhase.PREFLIGHT_READY)
        self.assertTrue(self.page.startImport())
        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        self.assertEqual(self.page.writeCountByPath()[good], 1)

    # ------------------------------------------------------------------
    # 6. Duplicate submit & idempotency key guards
    # ------------------------------------------------------------------
    def test_duplicate_submit_while_active_and_idempotency_key_never_double_write(self):
        f1 = self._make_file("one.csv", b"1")
        f2 = self._make_file("two.csv", b"2")
        self.page.stagePaths([f1, f2])
        self.page.setIdempotencyKey("idem-m22-batch-001")
        self.assertTrue(self.page.runPreflight())

        blocked = []
        self.page.duplicateSubmitBlocked.connect(blocked.append)

        # Hold import in flight and fire duplicate triggers.
        self.page.setHoldImportResponse(True)
        self.assertTrue(self.page.startImport())
        self.assertFalse(self.page.startImport())
        self.assertFalse(self.page.runPreflight())
        self.assertFalse(self.page.retryFailedOnly())
        self.assertEqual(len(blocked), 3)

        # Finish all items cleanly.
        self.page.setHoldImportResponse(False)
        while self.page.deferredCallbacks():
            self.assertTrue(self.page.deliverNextDeferredCallback())

        self.assertEqual(self.page.phase(), PipelinePhase.COMPLETED)
        self.assertIn("idem-m22-batch-001", self.page.committedIdempotencyKeys())
        self.assertEqual(len(self.page.writeLog()), 2)

        # Re-submitting with same idempotency key (even after re-staging same files) must not double-write.
        self.page.stagePaths([f1, f2], replace=True)
        self.page.setIdempotencyKey("idem-m22-batch-001")
        self.assertTrue(self.page.runPreflight())
        self.assertFalse(self.page.startImport())
        self.assertIn("idempotency_key:idem-m22-batch-001", blocked)
        self.assertEqual(len(self.page.writeLog()), 2)
        for it in self.page.items():
            self.assertEqual(it.write_count, 0)

    # ------------------------------------------------------------------
    # 7. Bilingual accessibility & safe window close lifecycle
    # ------------------------------------------------------------------
    def test_bilingual_labels_and_safe_window_shutdown(self):
        self.page.setLanguage("zh_CN")
        self.assertIn("预检", self.page.preflightButton.text())
        self.assertIn("仅重试失败项", self.page.retryButton.text())
        self.assertTrue(bool(self.page.dropWidget.accessibleName()))
        self.assertIn("文件路径", self.page.resultTable.horizontalHeaderItem(0).text())

        self.page.setLanguage("en_US")
        self.assertIn("Preflight", self.page.preflightButton.text())
        self.assertIn("Retry Failed Only", self.page.retryButton.text())
        self.assertIn("File Path", self.page.resultTable.horizontalHeaderItem(0).text())

        # Standalone window with active timer shuts down cleanly.
        win = DropImportPipelineWindow(locale=QLocale(QLocale.Chinese, QLocale.China))
        win.show()
        _flush()
        p = self._make_file("win_test.txt", b"window")
        win.page.stagePaths([p])
        win.page.setPreflightDelayMs(200)
        self.assertTrue(win.page.runPreflight())
        win.close()
        win.deleteLater()
        _flush()


if __name__ == "__main__":
    unittest.main()
