# coding:utf-8
"""Comprehensive offscreen regressions for M22 Workflow 1:
Filter -> Pagination -> Cross-page Selection -> Batch Edit -> Conflict Recovery
+ 4 fault-injection modes + 100,000-row bounded-cache performance measurement.
"""

import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qfluentwidgets import Theme, ViewState, resetDesignTokens, setTheme
from examples.app_workflows.filter_batch_edit_app import (
    Deterministic100kPagedDataSource,
    FilterBatchEditPage,
    FilterBatchEditWindow,
    measure_100k_performance,
)


def _flush(rounds: int = 2):
    for _ in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()


class TestM22FilterBatchEditWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush()

    def _make_page(self, *, total_rows: int = 1000, page_size: int = 20, max_cached_pages: int = 3, language: str = "zh_CN"):
        source = Deterministic100kPagedDataSource(totalRows=total_rows)
        page = FilterBatchEditPage(
            source=source,
            totalRows=total_rows,
            pageSize=page_size,
            maxCachedPages=max_cached_pages,
            language=language,
        )
        page.resize(1280, 820)
        page.show()
        _flush()
        return page, source

    def _dispose_page(self, page: FilterBatchEditPage):
        page.dispose()
        page.close()
        page.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 1. Pure-keyboard end-to-end flow
    # ------------------------------------------------------------------
    def test_pure_keyboard_end_to_end_filter_paginate_batch_edit_undo(self):
        page, source = self._make_page(total_rows=120, page_size=20, max_cached_pages=3)
        try:
            # Verify initial accessible names in zh_CN and toggle to en_US via Alt+L
            self.assertTrue(page.searchEdit.accessibleName())
            self.assertTrue(page.grid.view().accessibleName())
            self.assertTrue(page.pager.accessibleName())
            QTest.keyClick(page, Qt.Key_L, Qt.AltModifier)
            _flush()
            self.assertEqual(page.language(), "en_US")
            self.assertIn("Search", page.searchEdit.accessibleName())
            QTest.keyClick(page, Qt.Key_L, Qt.AltModifier)
            _flush()
            self.assertEqual(page.language(), "zh_CN")

            # Step 1: Focus search with Ctrl+F, type keyword, press Enter
            QTest.keyClick(page, Qt.Key_F, Qt.ControlModifier)
            _flush()
            self.assertTrue(page.searchEdit.hasFocus())
            QTest.keyClicks(page.searchEdit, "asset_")
            QTest.keyClick(page.searchEdit, Qt.Key_Return)
            _flush()
            total_filtered = page.controller.totalCount()
            self.assertIsNotNone(total_filtered)
            self.assertGreater(total_filtered, 40)
            self.assertLess(total_filtered, 120)
            self.assertEqual(len(page._filterChips), 1)

            # Step 2: Check first row on page 1 using Space key on grid view
            view = page.grid.view()
            view.setFocus()
            view.selectRow(0)
            _flush()
            row_p1 = page.grid.rowIdFromProxyRow(0)
            orig_owner_p1 = source.getRecordById(row_p1)["owner"]
            QTest.keyClick(view, Qt.Key_Space)
            _flush()
            self.assertEqual(page.controller.model().crossPageCheckedIds(), [row_p1])

            # Step 3: Paginate to page 2 via Alt+Right (or Pager keyboard Right)
            QTest.keyClick(page, Qt.Key_Right, Qt.AltModifier)
            _flush()
            self.assertEqual(page.controller.currentPage(), 2)
            # Check row 0 on page 2 while keeping page 1 check intact
            view.setFocus()
            view.selectRow(0)
            _flush()
            row_p2 = page.grid.rowIdFromProxyRow(0)
            self.assertNotEqual(row_p1, row_p2)
            orig_owner_p2 = source.getRecordById(row_p2)["owner"]
            QTest.keyClick(view, Qt.Key_Space)
            _flush()
            self.assertEqual(set(page.controller.model().crossPageCheckedIds()), {row_p1, row_p2})

            # Step 4: Navigate back to page 1 via Pager keyboard Left arrow
            page.pager.setFocus()
            QTest.keyClick(page.pager, Qt.Key_Left)
            _flush()
            self.assertEqual(page.controller.currentPage(), 1)
            self.assertEqual(set(page.controller.model().crossPageCheckedIds()), {row_p1, row_p2})

            # Step 5: Open/focus batch edit form via Ctrl+E, type owner, submit with Ctrl+Return
            QTest.keyClick(page, Qt.Key_E, Qt.ControlModifier)
            _flush()
            owner_edit = page.batchForm.fieldWidget("owner")
            self.assertTrue(owner_edit.hasFocus())
            QTest.keyClicks(owner_edit, "kb-batch-team")
            QTest.keyClick(owner_edit, Qt.Key_Return, Qt.ControlModifier)
            _flush()

            # Verify persisted backend changes across BOTH pages
            self.assertEqual(source.getRecordById(row_p1)["owner"], "kb-batch-team")
            self.assertEqual(source.getRecordById(row_p2)["owner"], "kb-batch-team")
            self.assertEqual(source.backendWriteCount, 2)
            self.assertEqual(page.controller.model().recordById(row_p1)["owner"], "kb-batch-team")

            # Step 6: Undo via Ctrl+Z restores original values on both rows
            QTest.keyClick(page, Qt.Key_Z, Qt.ControlModifier)
            _flush()
            self.assertEqual(source.getRecordById(row_p1)["owner"], orig_owner_p1)
            self.assertEqual(source.getRecordById(row_p2)["owner"], orig_owner_p2)
            self.assertEqual(page.controller.model().recordById(row_p1)["owner"], orig_owner_p1)
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 2. Fault mode (a): slow / out-of-order response discarded
    # ------------------------------------------------------------------
    def test_fault_slow_out_of_order_never_overwrites_newer_query_or_selection(self):
        page, source = self._make_page(total_rows=100, page_size=20, max_cached_pages=3)
        try:
            # Hold slow query #1 ("folder_")
            source.holdNextFetch(True)
            page.searchEdit.setText("folder_")
            page.applyFilters()
            pending = source.pendingRequestIds()
            self.assertEqual(len(pending), 1)
            stale_req_id = pending[0]

            # User issues newer query #2 ("asset_000") which returns immediately
            page.searchEdit.setText("asset_000")
            page.applyFilters()
            _flush()
            newer_count = page.controller.totalCount()
            self.assertGreater(newer_count, 0)
            newer_first_id = page.controller.model().rowIdAt(0)

            # User checks a row on the newer query result
            page.controller.model().setRowChecked(newer_first_id, True)
            self.assertEqual(page.controller.model().crossPageCheckedIds(), [newer_first_id])

            # Stale slow response #1 finally arrives -> MUST be strictly discarded!
            source.dispatchFetch(stale_req_id)
            _flush()
            self.assertEqual(page.controller.totalCount(), newer_count)
            self.assertEqual(page.controller.model().rowIdAt(0), newer_first_id)
            self.assertEqual(page.controller.model().crossPageCheckedIds(), [newer_first_id])
            self.assertGreaterEqual(page.controller.ignoredResponseCount, 1)
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 3. Fault mode (b): error preserves filter & draft, retry succeeds
    # ------------------------------------------------------------------
    def test_fault_error_preserves_draft_and_recovers_on_retry(self):
        page, source = self._make_page(total_rows=100, page_size=20, max_cached_pages=3)
        try:
            # Prepare filter & draft & checked row
            page.searchEdit.setText("asset_")
            page.applyFilters()
            _flush()
            row_id = page.controller.model().rowIdAt(0)
            page.controller.model().setRowChecked(row_id, True)
            page.batchForm.setValue("owner", "draft-preserved-team")
            rows_before = page.grid.recordCount()

            # (b1) Query error preserves existing rows, filter text, and batch draft
            source.failNextFetch("Simulated 503 query error")
            page.controller.fetchCurrentPage(bypassCache=True)
            _flush()
            self.assertTrue(page.errorBanner.isVisible())
            self.assertIn("503", page.errorBannerLabel.text())
            self.assertEqual(page.grid.recordCount(), rows_before)
            self.assertEqual(page.searchEdit.text(), "asset_")
            self.assertEqual(page.batchForm.value("owner"), "draft-preserved-team")

            # Retry query clears error banner
            page.retryLastFailed()
            _flush()
            self.assertFalse(page.errorBanner.isVisible())

            # (b2) Batch save error preserves draft & selection, retry commits cleanly
            source.failNextBatchSubmit("Simulated batch save 500")
            res_fail = page.submitBatchEdit()
            _flush()
            self.assertTrue(res_fail.error)
            self.assertTrue(page.errorBanner.isVisible())
            self.assertEqual(page.batchForm.value("owner"), "draft-preserved-team")
            self.assertEqual(page.controller.model().crossPageCheckedIds(), [row_id])
            self.assertEqual(source.backendWriteCount, 0)

            page.retryLastFailed()
            _flush()
            self.assertFalse(page.errorBanner.isVisible())
            self.assertEqual(source.backendWriteCount, 1)
            self.assertEqual(source.getRecordById(row_id)["owner"], "draft-preserved-team")
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 4. Fault mode (c): empty result transitions to empty state & resets
    # ------------------------------------------------------------------
    def test_fault_empty_result_and_keyboard_reset_filters(self):
        page, _source = self._make_page(total_rows=100, page_size=20, max_cached_pages=3)
        try:
            page.searchEdit.setText("__DEFINITELY_NO_MATCH__")
            page.applyFilters()
            _flush()
            self.assertEqual(page.controller.totalCount(), 0)
            self.assertEqual(page.grid.recordCount(), 0)
            self.assertEqual(page.grid.viewState(), ViewState.EMPTY)

            # Empty state reset button is present and keyboard-activatable
            reset_btn = page.grid.stateView().statusPanel().primaryButton()
            self.assertIsNotNone(reset_btn)
            reset_btn.setFocus()
            QTest.keyClick(reset_btn, Qt.Key_Space)
            _flush()
            self.assertEqual(page.controller.totalCount(), 100)
            self.assertEqual(page.grid.recordCount(), 20)
            self.assertEqual(page.grid.viewState(), ViewState.CONTENT)
            self.assertEqual(page.searchEdit.text(), "")
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 5. Fault mode (d): duplicate submit (in-flight + same idempotency key)
    # ------------------------------------------------------------------
    def test_fault_duplicate_submit_inflight_and_idempotency_key_single_write(self):
        page, source = self._make_page(total_rows=60, page_size=20, max_cached_pages=3)
        try:
            row1 = page.controller.model().rowIdAt(0)
            row2 = page.controller.model().rowIdAt(1)
            page.controller.model().setRowChecked(row1, True)
            page.controller.model().setRowChecked(row2, True)
            page.batchForm.setValue("owner", "idempotent-team")

            # Hold batch submit in-flight, rapidly submit twice more
            source.holdNextBatchSubmit(True)
            page.submitBatchEdit(idempotencyKey="idem-key-001")
            self.assertTrue(page.isBatchInFlight())
            dup_in_flight = page.submitBatchEdit(idempotencyKey="idem-key-001")
            self.assertTrue(dup_in_flight.inFlightBlocked)
            dup_in_flight_2 = page.submitBatchEdit(idempotencyKey="idem-key-002")
            self.assertTrue(dup_in_flight_2.inFlightBlocked)
            self.assertEqual(source.pendingBatchCount(), 1)
            self.assertEqual(source.backendWriteCount, 0)

            # Complete the held batch -> writes exactly 2 rows
            source.dispatchPendingBatch()
            _flush()
            self.assertFalse(page.isBatchInFlight())
            self.assertEqual(source.backendWriteCount, 2)

            # Re-submit with the exact same idempotency key AFTER completion -> deduplicated!
            dup_after = page.submitBatchEdit(idempotencyKey="idem-key-001")
            _flush()
            self.assertTrue(dup_after.deduplicated)
            self.assertEqual(source.backendWriteCount, 2)
            self.assertGreaterEqual(source.duplicateRejectedCount, 3)
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 6. Conflict detection & all recovery paths (Keep Remote / Force Overwrite / Undo)
    # ------------------------------------------------------------------
    def test_conflict_recovery_keep_remote_force_overwrite_and_undo(self):
        page, source = self._make_page(total_rows=60, page_size=20, max_cached_pages=3)
        try:
            row_ok = page.controller.model().rowIdAt(0)
            row_cf = page.controller.model().rowIdAt(1)
            orig_ok_owner = source.getRecordById(row_ok)["owner"]
            page.controller.model().setRowChecked(row_ok, True)
            page.controller.model().setRowChecked(row_cf, True)

            # Simulate remote concurrent edit on row_cf ONLY
            source.bumpRevision(row_cf, {"owner": "remote-editor", "notes": "remote-note"})

            # Submit batch edit -> row_ok succeeds, row_cf conflicts
            page.batchForm.setValue("owner", "local-batch-owner")
            res = page.submitBatchEdit()
            _flush()
            self.assertEqual(len(res.committed), 1)
            self.assertEqual(res.committed[0].rowId, row_ok)
            self.assertEqual(len(res.conflicts), 1)
            self.assertEqual(res.conflicts[0].rowId, row_cf)
            self.assertTrue(page.conflictFrame.isVisible())
            self.assertEqual(page.conflictTable.rowCount(), 1)
            self.assertEqual(source.getRecordById(row_ok)["owner"], "local-batch-owner")
            self.assertEqual(source.getRecordById(row_cf)["owner"], "remote-editor")

            # Path A: Keep Remote (preserves non-conflicting row_ok!)
            kept = page.resolveConflictsKeepRemote()
            _flush()
            self.assertEqual(kept, 1)
            self.assertFalse(page.conflictFrame.isVisible())
            self.assertEqual(source.getRecordById(row_cf)["owner"], "remote-editor")
            self.assertEqual(page.controller.model().recordById(row_cf)["owner"], "remote-editor")
            self.assertEqual(source.getRecordById(row_ok)["owner"], "local-batch-owner")

            # Trigger another conflict on row_cf to test Path B: Force Overwrite + Path C: Undo
            source.bumpRevision(row_cf, {"owner": "remote-editor-v2"})
            page.batchForm.setValue("owner", "forced-local-owner")
            res2 = page.submitBatchEdit()
            _flush()
            self.assertEqual(len(res2.conflicts), 1)
            self.assertTrue(page.conflictFrame.isVisible())

            force_res = page.resolveConflictsForceOverwrite()
            _flush()
            self.assertFalse(page.conflictFrame.isVisible())
            self.assertEqual(len(force_res.committed), 1)
            self.assertEqual(source.getRecordById(row_cf)["owner"], "forced-local-owner")
            self.assertEqual(page.controller.model().recordById(row_cf)["owner"], "forced-local-owner")

            # Undo restores row_cf back to remote-editor-v2
            restored_cf = page.undoLastBatch()
            _flush()
            self.assertEqual(restored_cf, 1)
            self.assertEqual(source.getRecordById(row_cf)["owner"], "remote-editor-v2")

            # Second undo restores row_ok from batch2 ("forced-local-owner" -> "local-batch-owner")
            restored_ok_2 = page.undoLastBatch()
            _flush()
            self.assertEqual(restored_ok_2, 1)
            self.assertEqual(source.getRecordById(row_ok)["owner"], "local-batch-owner")

            # Third undo restores non-conflicting row_ok from batch1 back to orig_ok_owner
            restored_ok = page.undoLastBatch()
            _flush()
            self.assertEqual(restored_ok, 1)
            self.assertEqual(source.getRecordById(row_ok)["owner"], orig_ok_owner)
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 7. Cross-page selection snapshot survives LRU cache eviction
    # ------------------------------------------------------------------
    def test_cross_page_batch_edit_survives_lru_eviction(self):
        page, source = self._make_page(total_rows=1000, page_size=20, max_cached_pages=2)
        try:
            # Check row 1 on page 1
            r1 = page.controller.model().rowIdAt(0)
            page.controller.model().setRowChecked(r1, True)
            # Visit pages 2, 3, 4 so page 1 is evicted from 2-page LRU cache
            page.goToPage(2)
            page.goToPage(3)
            page.goToPage(4)
            _flush()
            self.assertLessEqual(page.controller.model().pageCacheStats()["residentPages"], 2)
            r4 = page.controller.model().rowIdAt(0)
            page.controller.model().setRowChecked(r4, True)

            page.batchForm.setValue("notes", "eviction-safe")
            res = page.submitBatchEdit()
            _flush()
            self.assertEqual(len(res.committed), 2)
            self.assertEqual(source.getRecordById(r1)["notes"], "eviction-safe")
            self.assertEqual(source.getRecordById(r4)["notes"], "eviction-safe")
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 8. 100,000-row benchmark & bounded cache + clean window teardown
    # ------------------------------------------------------------------
    def test_100k_performance_benchmark_and_window_teardown(self):
        metrics = measure_100k_performance(page_size=100, max_cached_pages=3)
        print("M22_100K_METRICS:", metrics)
        self.assertEqual(metrics["total_rows"], 100_000)
        self.assertLessEqual(metrics["max_resident_pages"], 3)
        self.assertLessEqual(metrics["max_resident_rows"], 300)
        self.assertGreaterEqual(metrics["fetch_count"], 3)
        self.assertLess(metrics["first_screen_ms"], 5000.0)
        self.assertLess(metrics["scroll_and_jump_ms"], 5000.0)

        # Standalone window open/close lifecycle leaves zero active source timers
        win = FilterBatchEditWindow(totalRows=100_000, pageSize=100, maxCachedPages=3)
        win.show()
        _flush()
        win.page.dataSource().injectSlowNextFetch(500)
        win.page.controller.fetchCurrentPage(bypassCache=True)
        self.assertTrue(win.page.dataSource()._timers)
        win.close()
        win.deleteLater()
        _flush()
        self.assertEqual(win.page.dataSource()._timers, [])


if __name__ == "__main__":
    unittest.main()
