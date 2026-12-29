# coding:utf-8
"""M27.1 tests: data_workspace lazy exports & unified workflow_guard contract
across FilterBatchEditPage and DropImportPipelinePage.
"""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Callable, Tuple
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QLocale
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from examples.app_workflows.drop_import_pipeline_app import (
    DropImportPipelinePage,
    ItemImportStatus,
    PipelinePhase,
)
from examples.app_workflows.filter_batch_edit_app import (
    Deterministic100kPagedDataSource,
    FilterBatchEditPage,
)
from qfluentwidgets.components.data_workspace.workflow_guard import (
    RequestEpochGuard,
    SubmissionLock,
)


def _flush(rounds: int = 2) -> None:
    app = QApplication.instance()
    if app is None:
        return
    for _ in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()


def _run_python(code: str) -> dict:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["QT_QPA_PLATFORM"] = "offscreen"
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(REPO_ROOT) if not existing_pp else f"{REPO_ROOT}{os.pathsep}{existing_pp}"
    proc = subprocess.run(
        [sys.executable, "-B", "-c", code],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"Subprocess failed (rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return json.loads(proc.stdout.strip().splitlines()[-1])


class TestDataWorkspaceLazyExports(unittest.TestCase):
    """Verify PEP 562 lazy export invariants in isolated -B subprocesses."""

    _FORBIDDEN_HEAVY = ("numpy", "vispy", "open3d", "PIL")

    def test_direct_workflow_guard_import_stays_lightweight(self):
        data = _run_python(
            "import json, sys; "
            "from qfluentwidgets.components.data_workspace.workflow_guard import "
            "RequestToken, RequestEpochGuard, SubmissionLock, AsyncPagedWindowCache; "
            "qfw = sorted(m for m in sys.modules if m.startswith('qfluentwidgets')); "
            "print(json.dumps({"
            "'qfw_count': len(qfw), "
            "'qt_widgets': 'PySide6.QtWidgets' in sys.modules, "
            "'qt_gui': 'PySide6.QtGui' in sys.modules, "
            "'heavy': [m for m in ('numpy', 'vispy', 'open3d', 'PIL') if m in sys.modules]"
            "}))"
        )
        self.assertFalse(data["qt_widgets"], f"QtWidgets unexpectedly imported: {data}")
        self.assertFalse(data["qt_gui"], f"QtGui unexpectedly imported: {data}")
        self.assertEqual(data["heavy"], [], f"Heavy optional deps imported: {data}")
        self.assertLessEqual(data["qfw_count"], 20, f"Too many qfluentwidgets modules: {data}")

    def test_package_import_of_workflow_guard_symbols_stays_lightweight(self):
        data = _run_python(
            "import json, sys; "
            "from qfluentwidgets.components.data_workspace import "
            "RequestToken, RequestEpochGuard, SubmissionLock, AsyncPagedWindowCache; "
            "qfw = sorted(m for m in sys.modules if m.startswith('qfluentwidgets')); "
            "print(json.dumps({"
            "'qfw_count': len(qfw), "
            "'qt_widgets': 'PySide6.QtWidgets' in sys.modules, "
            "'qt_gui': 'PySide6.QtGui' in sys.modules, "
            "'heavy': [m for m in ('numpy', 'vispy', 'open3d', 'PIL') if m in sys.modules]"
            "}))"
        )
        self.assertFalse(data["qt_widgets"], f"QtWidgets unexpectedly imported: {data}")
        self.assertFalse(data["qt_gui"], f"QtGui unexpectedly imported: {data}")
        self.assertEqual(data["heavy"], [], f"Heavy optional deps imported: {data}")
        self.assertLessEqual(data["qfw_count"], 20, f"Too many qfluentwidgets modules: {data}")

    def test_lazy_ui_symbol_identity_and_wildcard_exports(self):
        script = "\n".join(
            [
                "import importlib, json",
                "import qfluentwidgets.components.data_workspace as dw",
                "ui_names = [",
                "    'FilterBuilder', 'PagedDataSourceController', 'FluentTreeGrid',",
                "    'DataFormBinder', 'PropertyInspector', 'VirtualListView',",
                "    'FrozenColumnTableView', 'MIXED_PLACEHOLDER',",
                "]",
                "mismatches = []",
                "for name, (mod_path, attr_name) in dw._LAZY_EXPORTS.items():",
                "    sub = importlib.import_module(mod_path, dw.__name__)",
                "    expected = getattr(sub, attr_name)",
                "    actual = getattr(dw, name)",
                "    if actual is not expected:",
                "        mismatches.append(name)",
                "ns = {}",
                "exec('from qfluentwidgets.components.data_workspace import *', ns)",
                "missing_star = [n for n in dw.__all__ if n not in ns]",
                "missing_dir = [n for n in dw.__all__ if n not in dir(dw)]",
                "missing_ui = [n for n in ui_names if n not in ns]",
                "bad_attr = False",
                "try:",
                "    getattr(dw, '__definitely_missing_m27_symbol__')",
                "except AttributeError:",
                "    bad_attr = True",
                "print(json.dumps({",
                "    'all_count': len(dw.__all__),",
                "    'mismatches': mismatches,",
                "    'missing_star': missing_star,",
                "    'missing_dir': missing_dir,",
                "    'missing_ui': missing_ui,",
                "    'bad_attr_raises': bad_attr,",
                "}))",
            ]
        )
        data = _run_python(script)
        self.assertGreaterEqual(data["all_count"], 42)
        self.assertEqual(data["mismatches"], [])
        self.assertEqual(data["missing_star"], [])
        self.assertEqual(data["missing_dir"], [])
        self.assertEqual(data["missing_ui"], [])
        self.assertTrue(data["bad_attr_raises"])


@dataclass
class _ContractOutcome:
    stale_dropped_guard: int
    stale_dropped_app: int
    state_preserved: bool
    duplicate_inflight_blocked: bool
    duplicate_committed_blocked: bool
    rejected_inflight_count: int
    rejected_duplicate_count: int
    backend_writes: int
    expected_writes: int
    cancel_invalidated_token: bool
    cancel_exited_active: bool
    reenter_succeeded: bool
    retry_after_failure_succeeded: bool


class TestUnifiedWorkflowGuardContract(unittest.TestCase):
    """Run the identical 4-scenario guard contract against BOTH app workflows."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _run_filter_batch_stale_scenario(self) -> Tuple[int, int, bool]:
        source = Deterministic100kPagedDataSource(totalRows=120)
        page = FilterBatchEditPage(source=source, totalRows=120, pageSize=20, maxCachedPages=3)
        try:
            _flush()
            self.assertIsInstance(page.epochGuard(), RequestEpochGuard)
            self.assertIsInstance(page.submissionLock(), SubmissionLock)
            self.assertIs(page.controller.epochGuard(), page.epochGuard())

            source.holdNextFetch(True)
            page.searchEdit.setText("folder_")
            page.applyFilters()
            stale_req_id = source.pendingRequestIds()[0]

            page.searchEdit.setText("asset_000")
            page.applyFilters()
            _flush()
            expected_total = page.controller.totalCount()
            expected_first = page.controller.model().rowIdAt(0)

            source.dispatchFetch(stale_req_id)
            _flush()
            preserved = (
                page.controller.totalCount() == expected_total
                and page.controller.model().rowIdAt(0) == expected_first
            )
            return (
                page.epochGuard().staleDroppedCount,
                page.controller.ignoredResponseCount,
                preserved,
            )
        finally:
            page.dispose()
            page.close()
            page.deleteLater()
            _flush()

    def _run_drop_import_stale_scenario(self) -> Tuple[int, int, bool]:
        with tempfile.TemporaryDirectory() as tmp:
            old_f = os.path.join(tmp, "old.csv")
            new_f = os.path.join(tmp, "new.csv")
            for p, content in ((old_f, b"old"), (new_f, b"new")):
                with open(p, "wb") as f:
                    f.write(content)
            page = DropImportPipelinePage(locale=QLocale(QLocale.English, QLocale.UnitedStates))
            page.setPreflightDelayMs(0)
            page.setImportStepDelayMs(0)
            try:
                self.assertIsInstance(page.epochGuard(), RequestEpochGuard)
                self.assertIsInstance(page.submissionLock(), SubmissionLock)

                page.stagePaths([old_f])
                page.setHoldPreflightResponse(True)
                self.assertTrue(page.runPreflight())
                old_handle = page.deferredCallbacks()[0]

                page.setHoldPreflightResponse(False)
                page.stagePaths([new_f], replace=True)
                self.assertTrue(page.runPreflight())
                _flush()

                applied = page.deliverDeferredCallback(old_handle)
                preserved = (
                    not applied
                    and [os.path.basename(it.path) for it in page.items()] == ["new.csv"]
                    and page.phase() == PipelinePhase.PREFLIGHT_READY
                )
                return (
                    page.epochGuard().staleDroppedCount,
                    page.ignoredStaleCallbacks(),
                    preserved,
                )
            finally:
                page.shutdown()
                page.close()
                page.deleteLater()
                _flush()

    def _run_filter_batch_duplicate_scenario(self) -> Tuple[bool, bool, int, int, int, int]:
        source = Deterministic100kPagedDataSource(totalRows=60)
        page = FilterBatchEditPage(source=source, totalRows=60, pageSize=20, maxCachedPages=3)
        try:
            _flush()
            r1 = page.controller.model().rowIdAt(0)
            r2 = page.controller.model().rowIdAt(1)
            page.controller.model().setRowChecked(r1, True)
            page.controller.model().setRowChecked(r2, True)
            page.batchForm.setValue("owner", "m27-idem")

            source.holdNextBatchSubmit(True)
            page.submitBatchEdit(idempotencyKey="m27-shared-key")
            in_flight_blocked = page.submitBatchEdit(idempotencyKey="m27-shared-key").inFlightBlocked
            source.dispatchPendingBatch()
            _flush()

            dup_res = page.submitBatchEdit(idempotencyKey="m27-shared-key")
            _flush()
            stats = page.submissionLock().stats()
            return (
                in_flight_blocked,
                dup_res.deduplicated,
                stats["rejectedInFlight"],
                stats["rejectedDuplicate"],
                source.backendWriteCount,
                2,
            )
        finally:
            page.dispose()
            page.close()
            page.deleteLater()
            _flush()

    def _run_drop_import_duplicate_scenario(self) -> Tuple[bool, bool, int, int, int, int]:
        with tempfile.TemporaryDirectory() as tmp:
            f1 = os.path.join(tmp, "a.csv")
            f2 = os.path.join(tmp, "b.csv")
            for p in (f1, f2):
                with open(p, "wb") as f:
                    f.write(b"1")
            page = DropImportPipelinePage(locale=QLocale(QLocale.English, QLocale.UnitedStates))
            page.setPreflightDelayMs(0)
            page.setImportStepDelayMs(0)
            try:
                page.stagePaths([f1, f2])
                page.setIdempotencyKey("m27-shared-key")
                self.assertTrue(page.runPreflight())

                page.setHoldImportResponse(True)
                self.assertTrue(page.startImport())
                in_flight_blocked = not page.startImport()

                page.setHoldImportResponse(False)
                while page.deferredCallbacks():
                    page.deliverNextDeferredCallback()
                _flush()

                page.stagePaths([f1, f2], replace=True)
                page.setIdempotencyKey("m27-shared-key")
                self.assertTrue(page.runPreflight())
                committed_blocked = not page.startImport()

                stats = page.submissionLock().stats()
                return (
                    in_flight_blocked,
                    committed_blocked,
                    stats["rejectedInFlight"],
                    stats["rejectedDuplicate"],
                    len(page.writeLog()),
                    2,
                )
            finally:
                page.shutdown()
                page.close()
                page.deleteLater()
                _flush()

    def _run_filter_batch_cancel_and_reenter_scenario(self) -> Tuple[bool, bool, bool]:
        source = Deterministic100kPagedDataSource(totalRows=60)
        page = FilterBatchEditPage(source=source, totalRows=60, pageSize=20, maxCachedPages=3)
        try:
            _flush()
            r1 = page.controller.model().rowIdAt(0)
            page.controller.model().setRowChecked(r1, True)
            page.batchForm.setValue("owner", "cancelled-draft")

            source.holdNextBatchSubmit(True)
            page.submitBatchEdit(idempotencyKey="m27-cancel-key")
            prior_token = page.epochGuard().activeToken("batch")
            self.assertIsNotNone(prior_token)

            self.assertTrue(page.cancelActiveBatch())
            token_invalidated = not page.epochGuard().isCurrent(prior_token)
            exited_active = not page.isBatchInFlight()

            # Late callback from cancelled batch must be dropped cleanly without overwriting UI state
            stale_before = page.epochGuard().staleDroppedCount
            source.dispatchPendingBatch()
            _flush()
            self.assertGreater(page.epochGuard().staleDroppedCount, stale_before)
            self.assertNotEqual(page.controller.model().recordById(r1)["owner"], "cancelled-draft")
            self.assertFalse(page.submissionLock().isInFlight("m27-cancel-key"))
            self.assertFalse(page.submissionLock().isCommitted("m27-cancel-key"))

            # Re-enter with a fresh submission and key; backend rev bumped when held batch flushed,
            # so use a clean row to verify fresh token/lock acquisition succeeds end-to-end.
            r2 = page.controller.model().rowIdAt(1)
            page.controller.model().setRowChecked(r1, False)
            page.controller.model().setRowChecked(r2, True)
            page.batchForm.setValue("owner", "reentered-owner")
            res = page.submitBatchEdit(idempotencyKey="m27-reenter-key")
            _flush()
            reenter_ok = (
                res.ok
                and len(res.committed) == 1
                and source.getRecordById(r2)["owner"] == "reentered-owner"
            )
            return token_invalidated, exited_active, reenter_ok
        finally:
            page.dispose()
            page.close()
            page.deleteLater()
            _flush()

    def _run_drop_import_cancel_and_reenter_scenario(self) -> Tuple[bool, bool, bool]:
        with tempfile.TemporaryDirectory() as tmp:
            f1 = os.path.join(tmp, "c1.txt")
            f2 = os.path.join(tmp, "c2.txt")
            for p in (f1, f2):
                with open(p, "wb") as f:
                    f.write(b"ok")
            page = DropImportPipelinePage(locale=QLocale(QLocale.English, QLocale.UnitedStates))
            page.setPreflightDelayMs(0)
            page.setImportStepDelayMs(0)
            try:
                page.stagePaths([f1, f2])
                page.setIdempotencyKey("m27-cancel-key")
                self.assertTrue(page.runPreflight())

                page.setHoldImportResponse(True)
                self.assertTrue(page.startImport())
                prior_token = page.epochGuard().activeToken("import")
                self.assertIsNotNone(prior_token)
                late_handle = page.deferredCallbacks()[0]

                self.assertTrue(page.cancelActiveRun())
                token_invalidated = not page.epochGuard().isCurrent(prior_token)
                exited_active = not page.isRunActive()

                # Late callback from cancelled run must be ignored
                self.assertFalse(page.deliverDeferredCallback(late_handle))

                # Re-enter via retryFailedOnly -> completes both files cleanly
                page.setHoldImportResponse(False)
                self.assertTrue(page.retryFailedOnly())
                _flush()
                reenter_ok = (
                    page.phase() == PipelinePhase.COMPLETED
                    and all(it.write_count == 1 for it in page.items())
                )
                return token_invalidated, exited_active, reenter_ok
            finally:
                page.shutdown()
                page.close()
                page.deleteLater()
                _flush()

    def _run_filter_batch_retry_after_failure_scenario(self) -> bool:
        source = Deterministic100kPagedDataSource(totalRows=60)
        page = FilterBatchEditPage(source=source, totalRows=60, pageSize=20, maxCachedPages=3)
        try:
            _flush()
            r1 = page.controller.model().rowIdAt(0)
            page.controller.model().setRowChecked(r1, True)
            page.batchForm.setValue("owner", "retried-owner")

            source.failNextBatchSubmit("Simulated transient 500")
            fail_res = page.submitBatchEdit(idempotencyKey="m27-retry-key")
            _flush()
            if not fail_res.error or page.submissionLock().isInFlight("m27-retry-key"):
                return False
            if page.submissionLock().isCommitted("m27-retry-key"):
                return False

            page.retryLastFailed()
            _flush()
            return (
                source.backendWriteCount == 1
                and source.getRecordById(r1)["owner"] == "retried-owner"
                and page.submissionLock().isCommitted("m27-retry-key")
                and page.epochGuard().stats()["started"] >= 2
            )
        finally:
            page.dispose()
            page.close()
            page.deleteLater()
            _flush()

    def _run_drop_import_retry_after_failure_scenario(self) -> bool:
        with tempfile.TemporaryDirectory() as tmp:
            f1 = os.path.join(tmp, "ok.csv")
            f2 = os.path.join(tmp, "flaky.csv")
            for p in (f1, f2):
                with open(p, "wb") as f:
                    f.write(b"data")
            page = DropImportPipelinePage(locale=QLocale(QLocale.English, QLocale.UnitedStates))
            page.setPreflightDelayMs(0)
            page.setImportStepDelayMs(0)
            try:
                page.stagePaths([f1, f2])
                page.setIdempotencyKey("m27-retry-key")
                page.setTransientFailFiles([f2])
                self.assertTrue(page.runPreflight())

                self.assertTrue(page.startImport())
                _flush()
                if page.phase() != PipelinePhase.PARTIAL_FAILURE:
                    return False
                if page.submissionLock().isInFlight("m27-retry-key"):
                    return False
                if page.submissionLock().isCommitted("m27-retry-key"):
                    return False

                self.assertTrue(page.retryFailedOnly())
                _flush()
                return (
                    page.phase() == PipelinePhase.COMPLETED
                    and all(it.import_status == ItemImportStatus.SUCCEEDED and it.write_count == 1 for it in page.items())
                    and page.submissionLock().isCommitted("m27-retry-key")
                    and page.epochGuard().stats()["started"] >= 2
                )
            finally:
                page.shutdown()
                page.close()
                page.deleteLater()
                _flush()

    def test_cross_workflow_contract_table(self):
        runners: Tuple[Tuple[str, Callable[[], _ContractOutcome]], ...] = (
            (
                "FilterBatchEditPage",
                lambda: _ContractOutcome(
                    *self._run_filter_batch_stale_scenario(),
                    *self._run_filter_batch_duplicate_scenario(),
                    *self._run_filter_batch_cancel_and_reenter_scenario(),
                    self._run_filter_batch_retry_after_failure_scenario(),
                ),
            ),
            (
                "DropImportPipelinePage",
                lambda: _ContractOutcome(
                    *self._run_drop_import_stale_scenario(),
                    *self._run_drop_import_duplicate_scenario(),
                    *self._run_drop_import_cancel_and_reenter_scenario(),
                    self._run_drop_import_retry_after_failure_scenario(),
                ),
            ),
        )

        for name, runner in runners:
            with self.subTest(workflow=name):
                res = runner()
                # 1. Out-of-order / stale callback
                self.assertGreaterEqual(res.stale_dropped_guard, 1, f"{name}: RequestEpochGuard did not drop stale")
                self.assertGreaterEqual(res.stale_dropped_app, 1, f"{name}: app stale counter did not increment")
                self.assertTrue(res.state_preserved, f"{name}: stale callback overwrote current state")
                # 2. Duplicate submit / idempotency
                self.assertTrue(res.duplicate_inflight_blocked, f"{name}: in-flight duplicate was not blocked")
                self.assertTrue(res.duplicate_committed_blocked, f"{name}: committed duplicate was not blocked")
                self.assertGreaterEqual(res.rejected_inflight_count, 1, f"{name}: SubmissionLock rejectedInFlight == 0")
                self.assertGreaterEqual(res.rejected_duplicate_count, 1, f"{name}: SubmissionLock rejectedDuplicate == 0")
                self.assertEqual(res.backend_writes, res.expected_writes, f"{name}: unexpected write count")
                # 3. Cancel and re-enter
                self.assertTrue(res.cancel_invalidated_token, f"{name}: cancel did not invalidate RequestToken")
                self.assertTrue(res.cancel_exited_active, f"{name}: cancel did not exit active state")
                self.assertTrue(res.reenter_succeeded, f"{name}: re-enter after cancel failed")
                # 4. Retry after failure
                self.assertTrue(res.retry_after_failure_succeeded, f"{name}: retry after failure failed")

    def test_filter_batch_keeps_single_cache_without_stacking(self):
        source = Deterministic100kPagedDataSource(totalRows=100)
        page = FilterBatchEditPage(source=source, totalRows=100, pageSize=20, maxCachedPages=3)
        try:
            _flush()
            self.assertIsInstance(page.epochGuard(), RequestEpochGuard)
            self.assertIsInstance(page.submissionLock(), SubmissionLock)
            self.assertFalse(hasattr(page, "_windowCache"))
            self.assertFalse(hasattr(page.controller, "_windowCache"))
            self.assertEqual(page.controller.model().pageCacheStats()["maxCachedPages"], 3)
        finally:
            page.dispose()
            page.close()
            page.deleteLater()
            _flush()


if __name__ == "__main__":
    unittest.main()
