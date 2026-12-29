# coding:utf-8
"""Deterministic offscreen regressions for M24.3 (P0-3):
Optimistic-concurrency undo/redo in DataEditHistory, PagedDataSourceController,
and FilterBatchEditPage.
"""

import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from qfluentwidgets import (
    DataColumn,
    DataColumnType,
    FluentDataGrid,
    Theme,
    resetDesignTokens,
    setTheme,
)
from qfluentwidgets.components.data_workspace import (
    DataEditEntry,
    DataEditHistory,
    MockPagedDataSource,
    MutationResult,
    PagedDataSourceController,
)
from examples.app_workflows.filter_batch_edit_app import (
    ConflictRecord,
    Deterministic100kPagedDataSource,
    FilterBatchEditPage,
)


def _flush(rounds: int = 2):
    for _ in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()


def _columns():
    return [
        DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER, width=70),
        DataColumn(key="name", title="Name", columnType=DataColumnType.TEXT, editable=True, stretch=True),
        DataColumn(key="owner", title="Owner", columnType=DataColumnType.TEXT, width=100),
        DataColumn(key="status", title="Status", columnType=DataColumnType.TEXT, width=90),
    ]


def _make_records(count: int = 10):
    return [
        {
            "id": i + 1,
            "name": f"doc_{i + 1:02d}",
            "owner": f"orig_{i + 1}",
            "status": "ready",
        }
        for i in range(count)
    ]


class _ControllableMutationSource(MockPagedDataSource):
    """MockPagedDataSource subclass holding commitUpdate callbacks for async tests."""

    def __init__(self, *args, holdMutations: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.holdMutations = bool(holdMutations)
        self.pendingMutations = []
        self.recordedRequests = []

    def commitUpdate(self, request, callback):
        self.recordedRequests.append(request)
        if self.holdMutations:
            self.pendingMutations.append((request, callback))
            return
        super().commitUpdate(request, callback)

    def resolveMutation(self, index: int = 0, *, fail: str = None, keep: bool = False):
        req, cb = self.pendingMutations[index]
        if not keep:
            self.pendingMutations.pop(index)
        if fail is not None:
            cb(MutationResult(req.requestId, req.rowId, ok=False, error=fail))
            return
        super().commitUpdate(req, cb)


class TestM24UndoConcurrency(unittest.TestCase):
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

    def _make_controller(self, *, count: int = 10, page_size: int = 5, hold_mutations: bool = False):
        source = _ControllableMutationSource(records=_make_records(count), holdMutations=hold_mutations)
        grid = FluentDataGrid(columns=_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(
            grid,
            source,
            columns=_columns(),
            pageSize=page_size,
            maxCachedPages=3,
        )
        ctrl.fetchCurrentPage()
        return source, grid, ctrl

    def _dispose_controller(self, grid: FluentDataGrid, ctrl: PagedDataSourceController):
        ctrl.dispose()
        grid.deleteLater()
        _flush()

    def _make_batch_page(self, *, total_rows: int = 40, page_size: int = 20):
        source = Deterministic100kPagedDataSource(totalRows=total_rows)
        page = FilterBatchEditPage(
            source=source,
            totalRows=total_rows,
            pageSize=page_size,
            maxCachedPages=3,
            language="en_US",
        )
        page.resize(1200, 760)
        page.show()
        _flush()
        return page, source

    def _dispose_batch_page(self, page: FilterBatchEditPage):
        page.dispose()
        page.close()
        page.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 0. DataEditHistory unit checks (peek / commit / expectedEntry guard)
    # ------------------------------------------------------------------
    def test_data_edit_history_peek_commit_and_mismatch_guard(self):
        hist = DataEditHistory()
        e1 = DataEditEntry(rowId=1, before={"owner": "a"}, after={"owner": "b"}, beforeRevision=1, afterRevision=2)
        e2 = DataEditEntry(rowId=1, before={"owner": "b"}, after={"owner": "c"}, beforeRevision=2, afterRevision=3)
        hist.push(e1)
        hist.push(e2)

        self.assertEqual(hist.peekUndo(), e2)
        self.assertIsNone(hist.peekRedo())
        # Wrong expectedEntry must NOT pop the top entry
        self.assertIsNone(hist.commitUndo(4, expectedEntry=e1))
        self.assertEqual(hist.undoDepth(), 2)
        self.assertEqual(hist.redoDepth(), 0)

        # Remote gap check: e_gap starts at rev 5 (remote bumped 2 -> 5 between e1 and e_gap)
        hist_gap = DataEditHistory()
        hist_gap.push(e1)
        e_gap = DataEditEntry(rowId=1, before={"owner": "r"}, after={"owner": "z"}, beforeRevision=5, afterRevision=6)
        hist_gap.push(e_gap)
        moved = hist_gap.commitUndo(7, expectedEntry=e_gap)
        self.assertEqual(moved.beforeRevision, 7)
        # e1.afterRevision MUST stay 2 (NOT jumped to 7 across remote gap)
        self.assertEqual(hist_gap.peekUndo().afterRevision, 2)

    # ------------------------------------------------------------------
    # 1. Controller direct undo after remote edit
    # ------------------------------------------------------------------
    def test_controller_direct_undo_after_remote_edit_conflicts_and_preserves_stack(self):
        source, grid, ctrl = self._make_controller()
        conflicts = []
        history_events = []
        ctrl.editConflict.connect(lambda rid, draft, srv, rev: conflicts.append((rid, draft, srv, rev)))
        ctrl.historyChanged.connect(lambda u, r: history_events.append((u, r)))
        try:
            ctrl.submitEdit(1, {"owner": "lidar-team"})
            self.assertEqual(ctrl.model().recordById(1)["owner"], "lidar-team")
            self.assertEqual(ctrl.model().rowRevision(1), 2)
            self.assertEqual(ctrl.history().undoDepth(), 1)
            self.assertEqual(ctrl.history().redoDepth(), 0)

            source.bumpRevision(1, {"owner": "remote"})
            history_events.clear()

            accepted = ctrl.undo()
            self.assertTrue(accepted)
            self.assertEqual(len(conflicts), 1)
            self.assertEqual(conflicts[0][0], 1)
            self.assertEqual(conflicts[0][3], 3)
            # Request sent entry.afterRevision (2), NOT stale/bumped model revision
            self.assertEqual(source.recordedRequests[-1].expectedRevision, 2)
            # Remote record preserved, zero silent overwrite
            self.assertEqual(ctrl.model().recordById(1)["owner"], "remote")
            self.assertEqual(ctrl.model().rowRevision(1), 3)
            # Undo/redo stacks MUST remain untouched on conflict
            self.assertEqual(ctrl.history().undoDepth(), 1)
            self.assertEqual(ctrl.history().redoDepth(), 0)
            self.assertEqual(history_events, [])
        finally:
            self._dispose_controller(grid, ctrl)

    # ------------------------------------------------------------------
    # 2. Controller refresh() then undo after remote edit
    # ------------------------------------------------------------------
    def test_controller_refresh_then_undo_after_remote_edit_conflicts_without_overwrite(self):
        source, grid, ctrl = self._make_controller()
        conflicts = []
        ctrl.editConflict.connect(lambda rid, draft, srv, rev: conflicts.append((rid, draft, srv, rev)))
        try:
            ctrl.submitEdit(1, {"owner": "lidar-team"})
            self.assertEqual(ctrl.model().rowRevision(1), 2)

            source.bumpRevision(1, {"owner": "remote"})
            ctrl.refresh()
            _flush()
            self.assertEqual(ctrl.model().recordById(1)["owner"], "remote")
            self.assertEqual(ctrl.model().rowRevision(1), 3)

            ctrl.undo()
            self.assertEqual(len(conflicts), 1)
            self.assertEqual(source.recordedRequests[-1].expectedRevision, 2)
            # Verify server itself was NOT overwritten
            ctrl.refresh()
            _flush()
            self.assertEqual(ctrl.model().recordById(1)["owner"], "remote")
            self.assertEqual(ctrl.model().rowRevision(1), 3)
            self.assertEqual(ctrl.history().undoDepth(), 1)
            self.assertEqual(ctrl.history().redoDepth(), 0)
        finally:
            self._dispose_controller(grid, ctrl)

    # ------------------------------------------------------------------
    # 3. Controller consecutive 2 edits -> undo2 -> undo1 -> redo1 -> redo2 -> remote bump -> undo conflict
    # ------------------------------------------------------------------
    def test_controller_consecutive_undo_redo_chain_then_remote_conflict(self):
        source, grid, ctrl = self._make_controller()
        conflicts = []
        ctrl.editConflict.connect(lambda rid, draft, srv, rev: conflicts.append((rid, draft, srv, rev)))
        try:
            orig_owner = ctrl.model().recordById(1)["owner"]

            # Edit 1: rev 1 -> 2 (orig -> b)
            ctrl.submitEdit(1, {"owner": "b"})
            self.assertEqual(ctrl.model().rowRevision(1), 2)
            # Edit 2: rev 2 -> 3 (b -> c)
            ctrl.submitEdit(1, {"owner": "c"})
            self.assertEqual(ctrl.model().rowRevision(1), 3)
            self.assertEqual(ctrl.history().undoDepth(), 2)
            self.assertEqual(ctrl.history().redoDepth(), 0)

            # Undo 2: expects 3 -> returns 4 (c -> b)
            self.assertTrue(ctrl.undo())
            self.assertEqual(source.recordedRequests[-1].expectedRevision, 3)
            self.assertEqual(ctrl.model().recordById(1)["owner"], "b")
            self.assertEqual(ctrl.model().rowRevision(1), 4)
            self.assertEqual(ctrl.history().undoDepth(), 1)
            self.assertEqual(ctrl.history().redoDepth(), 1)

            # Undo 1: expects 4 -> returns 5 (b -> orig)
            self.assertTrue(ctrl.undo())
            self.assertEqual(source.recordedRequests[-1].expectedRevision, 4)
            self.assertEqual(ctrl.model().recordById(1)["owner"], orig_owner)
            self.assertEqual(ctrl.model().rowRevision(1), 5)
            self.assertEqual(ctrl.history().undoDepth(), 0)
            self.assertEqual(ctrl.history().redoDepth(), 2)

            # Redo 1: expects 5 -> returns 6 (orig -> b)
            self.assertTrue(ctrl.redo())
            self.assertEqual(source.recordedRequests[-1].expectedRevision, 5)
            self.assertEqual(ctrl.model().recordById(1)["owner"], "b")
            self.assertEqual(ctrl.model().rowRevision(1), 6)
            self.assertEqual(ctrl.history().undoDepth(), 1)
            self.assertEqual(ctrl.history().redoDepth(), 1)

            # Redo 2: expects 6 -> returns 7 (b -> c)
            self.assertTrue(ctrl.redo())
            self.assertEqual(source.recordedRequests[-1].expectedRevision, 6)
            self.assertEqual(ctrl.model().recordById(1)["owner"], "c")
            self.assertEqual(ctrl.model().rowRevision(1), 7)
            self.assertEqual(ctrl.history().undoDepth(), 2)
            self.assertEqual(ctrl.history().redoDepth(), 0)

            # Remote bumps 7 -> 8 -> undo 2 must conflict with stack untouched
            source.bumpRevision(1, {"owner": "remote-v8"})
            self.assertTrue(ctrl.undo())
            self.assertEqual(source.recordedRequests[-1].expectedRevision, 7)
            self.assertEqual(len(conflicts), 1)
            self.assertEqual(ctrl.model().recordById(1)["owner"], "remote-v8")
            self.assertEqual(ctrl.model().rowRevision(1), 8)
            self.assertEqual(ctrl.history().undoDepth(), 2)
            self.assertEqual(ctrl.history().redoDepth(), 0)
        finally:
            self._dispose_controller(grid, ctrl)

    # ------------------------------------------------------------------
    # 4. Controller async delayed / failed undo callback
    # ------------------------------------------------------------------
    def test_controller_async_undo_inflight_guard_and_failure_preserves_stack(self):
        source, grid, ctrl = self._make_controller(hold_mutations=True)
        failures = []
        history_events = []
        ctrl.editFailed.connect(lambda rid, err: failures.append((rid, err)))
        ctrl.historyChanged.connect(lambda u, r: history_events.append((u, r)))
        try:
            orig_owner = ctrl.model().recordById(1)["owner"]
            ctrl.submitEdit(1, {"owner": "edited"})
            source.resolveMutation(0)
            self.assertEqual(ctrl.history().undoDepth(), 1)
            self.assertEqual(ctrl.history().redoDepth(), 0)
            history_events.clear()

            # Start async undo -> in-flight, stack NOT mutated yet
            self.assertTrue(ctrl.undo())
            self.assertEqual(ctrl.history().undoDepth(), 1)
            self.assertEqual(ctrl.history().redoDepth(), 0)
            self.assertEqual(history_events, [])

            # Overlapping undo() MUST return False
            self.assertFalse(ctrl.undo())
            self.assertFalse(ctrl.redo())

            # Fail the in-flight undo -> stack stays untouched & flag resets
            source.resolveMutation(0, fail="network timeout")
            self.assertEqual(len(failures), 1)
            self.assertEqual(ctrl.history().undoDepth(), 1)
            self.assertEqual(ctrl.history().redoDepth(), 0)
            self.assertEqual(history_events, [])

            # Retry undo now succeeds and moves stack on commit
            self.assertTrue(ctrl.undo())
            self.assertEqual(ctrl.history().undoDepth(), 1)
            source.resolveMutation(0)
            self.assertEqual(ctrl.history().undoDepth(), 0)
            self.assertEqual(ctrl.history().redoDepth(), 1)
            self.assertEqual(ctrl.model().recordById(1)["owner"], orig_owner)
            self.assertEqual(history_events, [(False, True)])
        finally:
            self._dispose_controller(grid, ctrl)

    # ------------------------------------------------------------------
    # 5. Controller cross-page undo & dispose safety
    # ------------------------------------------------------------------
    def test_controller_cross_page_undo_and_dispose_ignores_late_callback(self):
        source, grid, ctrl = self._make_controller(count=10, page_size=5, hold_mutations=True)
        try:
            orig_owner = ctrl.model().recordById(1)["owner"]
            ctrl.submitEdit(1, {"owner": "p1-edited"})
            source.resolveMutation(0)
            self.assertEqual(ctrl.model().rowRevision(1), 2)

            # Flip to page 2 (row 1 is no longer visible, only cached in page 1)
            self.assertTrue(ctrl.nextPage())
            self.assertEqual(ctrl.model().rowIdAt(0), 6)

            # Start async undo of row 1 from page 2
            self.assertTrue(ctrl.undo())
            source.resolveMutation(0)
            self.assertEqual(ctrl.history().undoDepth(), 0)
            self.assertEqual(ctrl.history().redoDepth(), 1)

            # Flip back to page 1 (cache hit) -> patched with undone value & rev 3
            self.assertTrue(ctrl.prevPage())
            self.assertEqual(ctrl.model().recordById(1)["owner"], orig_owner)
            self.assertEqual(ctrl.model().rowRevision(1), 3)

            # Start async redo, then dispose BEFORE callback returns -> late callback ignored
            self.assertTrue(ctrl.redo())
            self.assertEqual(ctrl.history().undoDepth(), 0)
            self.assertEqual(ctrl.history().redoDepth(), 1)
            ctrl.dispose()
            self.assertIsNone(ctrl._historyActionInFlight)
            source.resolveMutation(0)
            self.assertEqual(ctrl.ignoredMutationCount, 1)
            self.assertEqual(ctrl.history().undoDepth(), 0)
            self.assertEqual(ctrl.history().redoDepth(), 1)
            self.assertEqual(ctrl.model().recordById(1)["owner"], orig_owner)
        finally:
            self._dispose_controller(grid, ctrl)

    # ------------------------------------------------------------------
    # 6. Batch edit undo after remote edit
    # ------------------------------------------------------------------
    def test_batch_undo_after_remote_edit_preserves_remote_and_stack(self):
        page, source = self._make_batch_page()
        try:
            row1 = page.controller.model().rowIdAt(0)
            row2 = page.controller.model().rowIdAt(1)
            page.controller.model().setRowChecked(row1, True)
            page.controller.model().setRowChecked(row2, True)

            page.batchForm.setValue("owner", "lidar-team")
            res = page.submitBatchEdit()
            _flush()
            self.assertEqual(len(res.committed), 2)
            self.assertEqual(len(page._batchUndoStack), 1)

            # Remote edits row2 after batch commit
            source.bumpRevision(row2, {"owner": "remote"})
            page.controller.refresh()
            _flush()

            # Undo: row1 restores, row2 MUST conflict and stay "remote"
            orig_row1 = source.getRecordById(row1)["owner"]
            restored = page.undoLastBatch()
            _flush()
            self.assertEqual(source.getRecordById(row2)["owner"], "remote")
            self.assertEqual(page.controller.model().recordById(row2)["owner"], "remote")
            self.assertEqual(restored, 1)
            self.assertEqual([c.rowId for c in page.activeConflicts()], [row2])
            self.assertEqual(len(page._batchUndoStack), 1)
            self.assertEqual([it.rowId for it in page._batchUndoStack[-1]], [row2])
            self.assertNotEqual(source.getRecordById(row1)["owner"], orig_row1)

            # Remote edits row1 too in a single-row batch scenario -> restored == 0
            page2, source2 = self._make_batch_page()
            try:
                r_only = page2.controller.model().rowIdAt(0)
                page2.controller.model().setRowChecked(r_only, True)
                page2.batchForm.setValue("owner", "lidar-team")
                page2.submitBatchEdit()
                _flush()
                source2.bumpRevision(r_only, {"owner": "remote"})

                restored2 = page2.undoLastBatch()
                _flush()
                self.assertEqual(restored2, 0)
                self.assertEqual(source2.getRecordById(r_only)["owner"], "remote")
                self.assertEqual([c.rowId for c in page2.activeConflicts()], [r_only])
                self.assertEqual(len(page2._batchUndoStack), 1)
                self.assertEqual(len(page2._batchUndoStack[-1]), 1)
            finally:
                self._dispose_batch_page(page2)
        finally:
            self._dispose_batch_page(page)

    # ------------------------------------------------------------------
    # 7. Batch edit partial success preserves unrelated existing conflicts
    # ------------------------------------------------------------------
    def test_batch_undo_partial_success_keeps_conflicted_item_and_unrelated_conflicts(self):
        page, source = self._make_batch_page()
        try:
            row_a = page.controller.model().rowIdAt(0)
            row_b = page.controller.model().rowIdAt(1)
            row_x = page.controller.model().rowIdAt(2)
            orig_a = source.getRecordById(row_a)["owner"]

            page.controller.model().setRowChecked(row_a, True)
            page.controller.model().setRowChecked(row_b, True)
            page.batchForm.setValue("owner", "batch-owner")
            page.submitBatchEdit()
            _flush()

            # Seed an unrelated active conflict on row_x
            unrelated = ConflictRecord(
                rowId=row_x,
                name="unrelated_row",
                localChanges={"owner": "local-x"},
                remoteRecord=dict(source.getRecordById(row_x)),
                expectedRevision=1,
                serverRevision=2,
                beforeSnapshot=dict(source.getRecordById(row_x)),
            )
            page._showConflicts([unrelated])

            # Remote edits row_b ONLY
            source.bumpRevision(row_b, {"owner": "remote-b"})

            restored = page.undoLastBatch()
            _flush()
            self.assertEqual(restored, 1)
            self.assertEqual(source.getRecordById(row_a)["owner"], orig_a)
            self.assertEqual(source.getRecordById(row_b)["owner"], "remote-b")
            # Remaining undo stack has ONLY row_b (row_a is NOT re-undone)
            self.assertEqual(len(page._batchUndoStack), 1)
            self.assertEqual([it.rowId for it in page._batchUndoStack[-1]], [row_b])
            # Active conflicts keep unrelated row_x AND include new conflict row_b
            conflict_ids = {c.rowId for c in page.activeConflicts()}
            self.assertEqual(conflict_ids, {row_x, row_b})
        finally:
            self._dispose_batch_page(page)

    # ------------------------------------------------------------------
    # 8. Batch edit force overwrite explicit recovery updates revisions
    # ------------------------------------------------------------------
    def test_batch_force_overwrite_explicit_recovery_updates_revisions(self):
        page, source = self._make_batch_page()
        try:
            row_id = page.controller.model().rowIdAt(0)
            page.controller.model().setRowChecked(row_id, True)
            page.batchForm.setValue("owner", "local-v1")
            page.submitBatchEdit()
            _flush()
            self.assertEqual(source.getRevision(row_id), 2)

            # Remote bumps 2 -> 3
            source.bumpRevision(row_id, {"owner": "remote-v3"})
            page.batchForm.setValue("owner", "local-v2")
            res = page.submitBatchEdit()
            _flush()
            self.assertEqual(len(res.conflicts), 1)
            self.assertEqual(source.getRecordById(row_id)["owner"], "remote-v3")

            # Explicit force overwrite commits at rev 3 -> 4
            forced = page.resolveConflictsForceOverwrite()
            _flush()
            self.assertEqual(len(forced.committed), 1)
            self.assertEqual(source.getRecordById(row_id)["owner"], "local-v2")
            self.assertEqual(source.getRevision(row_id), 4)
            self.assertEqual(page.controller.model().rowRevision(row_id), 4)
            self.assertEqual(page.activeConflicts(), [])
            # Latest batch undo item records exact afterRevision=4
            self.assertEqual(page._batchUndoStack[-1][0].afterRevision, 4)

            # Undo restores remote-v3 cleanly (expects 4 -> returns 5)
            restored = page.undoLastBatch()
            _flush()
            self.assertEqual(restored, 1)
            self.assertEqual(source.getRecordById(row_id)["owner"], "remote-v3")
            self.assertEqual(source.getRevision(row_id), 5)
        finally:
            self._dispose_batch_page(page)

    # ------------------------------------------------------------------
    # 9. Batch edit async delayed undo callback
    # ------------------------------------------------------------------
    def test_batch_async_undo_no_premature_report_and_blocks_overlap(self):
        page, source = self._make_batch_page()
        try:
            row_id = page.controller.model().rowIdAt(0)
            orig_owner = source.getRecordById(row_id)["owner"]
            page.controller.model().setRowChecked(row_id, True)
            page.batchForm.setValue("owner", "async-owner")
            page.submitBatchEdit()
            _flush()
            self.assertEqual(len(page._batchUndoStack), 1)

            # Hold undo batch commit in-flight
            page._notify("pre-undo", "info")
            source.holdNextBatchSubmit(True)
            returned = page.undoLastBatch()
            self.assertEqual(returned, 0)
            self.assertTrue(page.isBatchInFlight())
            # Stack NOT popped before callback fires
            self.assertEqual(len(page._batchUndoStack), 1)
            # Must NOT emit premature "Undid last batch edit"
            self.assertNotIn("Undid last batch edit", page.lastStatusMessage())

            # Overlapping undo while in-flight is blocked
            self.assertEqual(page.undoLastBatch(), 0)
            self.assertEqual(source.pendingBatchCount(), 1)

            # Now deliver async batch undo callback
            source.dispatchPendingBatch()
            _flush()
            self.assertFalse(page.isBatchInFlight())
            self.assertEqual(len(page._batchUndoStack), 0)
            self.assertEqual(source.getRecordById(row_id)["owner"], orig_owner)
            self.assertEqual(page.controller.model().recordById(row_id)["owner"], orig_owner)
            self.assertIn("Undid last batch edit", page.lastStatusMessage())
        finally:
            self._dispose_batch_page(page)


if __name__ == "__main__":
    unittest.main()
