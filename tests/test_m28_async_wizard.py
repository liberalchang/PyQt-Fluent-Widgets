# coding:utf-8
"""M28.2 regression tests for AsyncFormWizard and AsyncFormWizardDemoPage."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QLocale, QThread, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from examples.app_workflows.async_form_wizard_app import (
    AsyncFormWizardDemoPage,
    AsyncFormWizardDemoWindow,
)
from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.design_tokens import MaterialMode, designTokens
from qfluentwidgets.common.material_surface import clear_surface_cache
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.data_workspace.async_wizard import (
    AsyncFormWizard,
    WizardDraftSnapshot,
    WizardStepSpec,
    WizardValidationResult,
)
from qfluentwidgets.components.widgets.fluent_form import FormFieldSpec, FormFieldType
from scripts.verify_m26_a11y_layout import (
    _collect_interactive_widgets,
    check_accessible_names,
    check_hit_targets,
    check_tab_and_esc,
    check_text_clipping,
    check_wcag_contrasts,
    find_sibling_overlaps,
)


def _flush(rounds: int = 3) -> None:
    app = QApplication.instance()
    if app is None:
        return
    for _ in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def _review_text(page: AsyncFormWizardDemoPage) -> str:
    w = page.wizard.currentCustomWidget()
    if w is None:
        return ""
    return "\n".join(lbl.text() for lbl in w.findChildren(QLabel))


class TestAsyncFormWizard(unittest.TestCase):
    """Comprehensive deterministic tests for AsyncFormWizard & demo app."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self) -> None:
        setTheme(Theme.LIGHT, save=False)
        designTokens.setMaterialMode(MaterialMode.SOLID)
        clear_surface_cache()
        _flush()

    def _make_demo(self, language: str = "en_US") -> AsyncFormWizardDemoPage:
        page = AsyncFormWizardDemoPage(language=language, showInfoBars=False)
        page.resize(920, 660)
        page.show()
        _flush()
        return page

    def _cleanup(self, widget) -> None:
        if hasattr(widget, "dispose"):
            widget.dispose()
        widget.close()
        widget.deleteLater()
        _flush()

    def test_01_multistep_back_next_preserves_draft_and_refreshes_review(self) -> None:
        page = self._make_demo("en_US")
        try:
            wiz = page.wizard
            self.assertEqual(wiz.currentStepIndex(), 0)
            f1 = wiz.stepForm(0)
            assert f1 is not None
            f1.setValue("projectName", "Billing Platform")
            f1.setValue("serviceCode", "billing-api")
            f1.setValue("ownerEmail", "alice@example.com")

            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 1)

            f2 = wiz.stepForm(1)
            assert f2 is not None
            f2.setValue("environment", "prod")
            f2.setValue("maxConcurrency", 250)

            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 2)
            txt = _review_text(page)
            self.assertIn("Billing Platform", txt)
            self.assertIn("billing-api", txt)
            self.assertIn("alice@example.com", txt)
            self.assertIn("prod", txt)
            self.assertIn("250", txt)

            # Go back twice, edit Step 1, and verify Step 2 & Review retain/refresh everything
            self.assertTrue(wiz.goBack())
            self.assertTrue(wiz.goBack())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 0)
            self.assertEqual(f1.value("projectName"), "Billing Platform")
            f1.setValue("projectName", "Billing Core v2")

            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 1)
            self.assertEqual(f2.value("environment"), "prod")
            self.assertEqual(f2.value("maxConcurrency"), 250)

            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 2)
            updated_txt = _review_text(page)
            self.assertIn("Billing Core v2", updated_txt)
            self.assertIn("250", updated_txt)
            self.assertEqual(wiz.draftData()["projectName"], "Billing Core v2")
            self.assertEqual(wiz.draftData()["maxConcurrency"], 250)
        finally:
            self._cleanup(page)

    def test_02_sync_and_async_validation_focus_and_stale_callback_ignored(self) -> None:
        # Part A: Sync required failure blocks advance and focuses first invalid field
        page = self._make_demo("en_US")
        try:
            wiz = page.wizard
            f1 = wiz.stepForm(0)
            assert f1 is not None
            failures: List[tuple] = []
            wiz.stepValidationFailed.connect(lambda idx, res: failures.append((idx, res)))

            self.assertFalse(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 0)
            self.assertEqual(wiz.state(), "error")
            self.assertTrue(bool(f1.fieldError("projectName")))
            self.assertIs(QApplication.focusWidget(), f1.fieldWidget("projectName"))
            self.assertEqual(len(failures), 1)

            # Part B: Async uniqueness failure keeps step & focuses serviceCode
            f1.setValue("projectName", "Order Service")
            f1.setValue("serviceCode", "taken-svc")
            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 0)
            self.assertEqual(wiz.state(), "error")
            self.assertIn("taken-svc", f1.fieldError("serviceCode"))
            self.assertIs(QApplication.focusWidget(), f1.fieldWidget("serviceCode"))

            # Part C: Async quota validation on Step 2
            f1.setValue("serviceCode", "order-svc")
            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 1)
            f2 = wiz.stepForm(1)
            assert f2 is not None
            f2.setValue("maxConcurrency", 800)
            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 1)
            self.assertEqual(wiz.state(), "error")
            self.assertTrue(bool(f2.fieldError("maxConcurrency")))
            self.assertIn("800", f2.fieldError("maxConcurrency"))
        finally:
            self._cleanup(page)

        # Part D: Out-of-order / stale async validation callback is strictly dropped
        pending_callbacks: List[Callable[[WizardValidationResult], None]] = []

        def _deferred_validator(_values, _token, on_done, _on_error):
            pending_callbacks.append(on_done)
            return None

        wiz2 = AsyncFormWizard(
            steps=[
                WizardStepSpec(
                    key="s1",
                    title="Step 1",
                    fields=(FormFieldSpec(key="name", label="Name", required=True),),
                    asyncValidator=_deferred_validator,
                ),
                WizardStepSpec(key="s2", title="Step 2"),
            ],
            language="en_US",
            showInfoBars=False,
        )
        wiz2.show()
        _flush()
        try:
            f = wiz2.stepForm(0)
            assert f is not None
            f.setValue("name", "Alpha")
            self.assertTrue(wiz2.goNext())
            self.assertEqual(wiz2.state(), "validating")
            self.assertEqual(len(pending_callbacks), 1)
            stale_cb = pending_callbacks[0]
            stale_tok = wiz2.epochGuard().activeToken("wizard-validate")

            # Cancel and re-trigger with a newer epoch
            self.assertTrue(wiz2.cancelActiveOperation())
            self.assertFalse(wiz2.epochGuard().isCurrent(stale_tok))
            f.setValue("name", "Beta")
            self.assertTrue(wiz2.goNext())
            self.assertEqual(len(pending_callbacks), 2)
            fresh_cb = pending_callbacks[1]

            # Deliver stale failure first: MUST be ignored and NOT set error or advance
            stale_cb(WizardValidationResult(ok=False, fieldErrors={"name": "STALE ERROR"}, summary="STALE"))
            _flush()
            self.assertEqual(wiz2.ignoredStaleCount(), 1)
            self.assertGreaterEqual(wiz2.epochGuard().staleDroppedCount, 1)
            self.assertEqual(wiz2.state(), "validating")
            self.assertEqual(f.fieldError("name"), "")
            self.assertEqual(wiz2.currentStepIndex(), 0)

            # Deliver fresh success: advances cleanly
            fresh_cb(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz2.currentStepIndex(), 1)
            self.assertEqual(wiz2.state(), "editing")
        finally:
            self._cleanup(wiz2)

    def test_03_cancel_validation_and_submit_via_button_and_esc(self) -> None:
        page = self._make_demo("en_US")
        try:
            wiz = page.wizard
            cancelled_ops: List[str] = []
            wiz.operationCancelled.connect(cancelled_ops.append)

            f1 = wiz.stepForm(0)
            assert f1 is not None
            f1.setValue("projectName", "Search Engine")
            f1.setValue("serviceCode", "search-api")
            page.slowValidationCheck.setChecked(True)

            # Cancel async validation via Cancel button
            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.state(), "validating")
            self.assertTrue(wiz.cancelBtn.isVisible())
            self.assertTrue(wiz.cancelBtn.isEnabled())
            val_tok = wiz.epochGuard().activeToken("wizard-validate")

            QTest.mouseClick(wiz.cancelBtn, Qt.MouseButton.LeftButton)
            _flush()
            self.assertEqual(wiz.state(), "cancelled")
            self.assertFalse(wiz.isOperationActive())
            self.assertFalse(wiz.epochGuard().isCurrent(val_tok))
            self.assertEqual(f1.value("projectName"), "Search Engine")
            self.assertEqual(cancelled_ops[-1], "validation")
            self.assertEqual(page.pendingCount(), 0)

            # Re-enter immediately and advance using Esc cancel first on Step 2
            page.slowValidationCheck.setChecked(False)
            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 1)

            page.slowValidationCheck.setChecked(True)
            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.state(), "validating")
            QTest.keyClick(wiz, Qt.Key.Key_Escape)
            _flush()
            self.assertEqual(wiz.state(), "cancelled")
            self.assertFalse(wiz.isOperationActive())
            self.assertEqual(cancelled_ops[-1], "validation")

            # Advance to Step 3 and cancel async submit via Esc key
            page.slowValidationCheck.setChecked(False)
            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 2)

            page.slowValidationCheck.setChecked(True)
            idem_key = wiz.idempotencyKey()
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "submitting")
            self.assertTrue(wiz.submissionLock().isInFlight(idem_key))
            sub_tok = wiz.epochGuard().activeToken("wizard-submit")

            QTest.keyClick(wiz, Qt.Key.Key_Escape)
            _flush()
            self.assertEqual(wiz.state(), "cancelled")
            self.assertFalse(wiz.isOperationActive())
            self.assertFalse(wiz.epochGuard().isCurrent(sub_tok))
            self.assertFalse(wiz.submissionLock().isInFlight(idem_key))
            self.assertFalse(wiz.submissionLock().isCommitted(idem_key))
            self.assertEqual(cancelled_ops[-1], "submit")
            self.assertEqual(wiz.draftData()["serviceCode"], "search-api")

            # Re-enter submit cleanly after cancel
            page.slowValidationCheck.setChecked(False)
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(page.submitCount(), 1)
            self.assertTrue(wiz.submissionLock().isCommitted(idem_key))
        finally:
            self._cleanup(page)

    def test_04_draft_snapshot_export_clear_and_restore(self) -> None:
        page = self._make_demo("en_US")
        try:
            wiz = page.wizard
            f1 = wiz.stepForm(0)
            f2 = wiz.stepForm(1)
            assert f1 is not None and f2 is not None

            f1.setValue("projectName", "Analytics Hub")
            f1.setValue("serviceCode", "analytics-v1")
            f1.setValue("ownerEmail", "ops@example.com")
            self.assertTrue(wiz.goNext())
            _flush()
            f2.setValue("environment", "prod")
            f2.setValue("maxConcurrency", 320)

            snap = page.saveDraftSnapshot()
            # Verify JSON serialization round-trip
            round_tripped = WizardDraftSnapshot.from_dict(json.loads(json.dumps(snap.to_dict())))
            self.assertEqual(round_tripped.stepIndex, 1)
            self.assertEqual(round_tripped.values["projectName"], "Analytics Hub")
            self.assertEqual(round_tripped.values["maxConcurrency"], 320)

            # Clear form completely
            page.clearForm()
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 0)
            self.assertEqual(f1.value("projectName"), "")
            self.assertEqual(f2.value("maxConcurrency"), 100)

            # Restore snapshot via JSON-round-tripped object
            restored_events: List[WizardDraftSnapshot] = []
            wiz.draftRestored.connect(restored_events.append)
            wiz.restoreDraftSnapshot(round_tripped)
            _flush()

            self.assertEqual(len(restored_events), 1)
            self.assertEqual(wiz.currentStepIndex(), 1)
            self.assertEqual(f1.value("projectName"), "Analytics Hub")
            self.assertEqual(f1.value("serviceCode"), "analytics-v1")
            self.assertEqual(f1.value("ownerEmail"), "ops@example.com")
            self.assertEqual(f2.value("environment"), "prod")
            self.assertEqual(f2.value("maxConcurrency"), 320)
            self.assertEqual(wiz.completedSteps(), [0])
        finally:
            self._cleanup(page)

    def test_05_submit_failure_retry_and_idempotent_duplicate_blocking(self) -> None:
        page = self._make_demo("en_US")
        try:
            wiz = page.wizard
            f1 = wiz.stepForm(0)
            assert f1 is not None
            f1.setValue("projectName", "Payments")
            f1.setValue("serviceCode", "payments-core")
            self.assertTrue(wiz.goNext())
            self.assertTrue(wiz.goNext())
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 2)

            # First attempt fails: SubmissionLock released, Retry Submit button active, draft intact
            page.injectSubmitErrorCheck.setChecked(True)
            key = wiz.idempotencyKey()
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "error")
            self.assertEqual(page.submitCount(), 0)
            self.assertFalse(wiz.submissionLock().isInFlight(key))
            self.assertFalse(wiz.submissionLock().isCommitted(key))
            self.assertEqual(wiz.submitBtn.text(), "Retry Submit")
            self.assertEqual(wiz.draftData()["serviceCode"], "payments-core")

            # Disable injected failure and retry using slow mode to also verify in-flight duplicate block
            page.injectSubmitErrorCheck.setChecked(False)
            page.slowValidationCheck.setChecked(True)
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "submitting")

            # In-flight duplicate submit MUST be blocked
            self.assertFalse(wiz.submit())
            self.assertEqual(wiz.blockedDuplicateCount(), 1)
            self.assertEqual(wiz.submissionLock().stats()["rejectedInFlight"], 1)

            # Complete in-flight submit
            page.flushPending()
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(page.submitCount(), 1)
            self.assertTrue(wiz.submissionLock().isCommitted(key))

            # Committed duplicate submit MUST be blocked (submitCount remains 1)
            self.assertFalse(wiz.submit())
            self.assertEqual(wiz.blockedDuplicateCount(), 2)
            self.assertEqual(wiz.submissionLock().stats()["rejectedDuplicate"], 1)
            self.assertEqual(page.submitCount(), 1)
        finally:
            self._cleanup(page)

    def test_06_keyboard_shortcuts_bilingual_contrast_layout_and_dispose(self) -> None:
        win = AsyncFormWizardDemoWindow(language="zh_CN", showInfoBars=False)
        win.resize(760, 580)
        win.show()
        _flush()
        try:
            page = win.page
            wiz = page.wizard
            f1 = wiz.stepForm(0)
            assert f1 is not None
            f1.setValue("projectName", "审计测试")
            f1.setValue("serviceCode", "audit-svc")

            # Keyboard shortcuts: Alt+Right, Alt+Left, Ctrl+Enter
            f1_edit = f1.fieldWidget("projectName")
            assert f1_edit is not None
            f1_edit.setFocus(Qt.FocusReason.TabFocusReason)
            _flush()
            # Trigger registered QShortcuts directly to be deterministic under offscreen Qt
            by_seq = {sc.key().toString(): sc for sc in wiz._shortcuts}
            by_seq[QKeySequence("Alt+Right").toString()].activated.emit()
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 1)

            by_seq[QKeySequence("Alt+Left").toString()].activated.emit()
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 0)

            by_seq[QKeySequence("Ctrl+Return").toString()].activated.emit()
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 1)

            # Back to Step 1 for layout/a11y/contrast audit at 760x580 across zh_CN & en_US and 3 themes
            wiz.goBack()
            _flush()
            for lang in ("zh_CN", "en_US"):
                page.setLanguage(lang)
                for theme, mat_mode in (
                    (Theme.LIGHT, MaterialMode.SOLID),
                    (Theme.DARK, MaterialMode.SOLID),
                    (Theme.LIGHT, MaterialMode.HIGH_CONTRAST),
                ):
                    setTheme(theme, save=False)
                    designTokens.setMaterialMode(mat_mode)
                    clear_surface_cache()
                    win.resize(760, 580)
                    _flush()

                    interactive = _collect_interactive_widgets(page)
                    overlaps = find_sibling_overlaps(page, widgets=interactive)
                    hit_fails = check_hit_targets(page, interactive)
                    clipped = check_text_clipping(interactive)
                    missing_a11y = check_accessible_names(interactive)
                    self.assertEqual(overlaps, [], f"Overlaps in {lang}/{theme}/{mat_mode}: {overlaps}")
                    self.assertEqual(hit_fails, [], f"Hit failures in {lang}/{theme}/{mat_mode}: {hit_fails}")
                    self.assertEqual(clipped, [], f"Clipped buttons in {lang}/{theme}/{mat_mode}: {clipped}")
                    self.assertEqual(missing_a11y, [], f"Missing a11y in {lang}/{theme}/{mat_mode}: {missing_a11y}")

            contrast = check_wcag_contrasts(page)
            self.assertTrue(contrast["ok"], f"WCAG contrast failures: {contrast['failures']}")

            # Verify Tab traversal and Esc return-to-form focus
            f1_now = wiz.stepForm(0)
            assert f1_now is not None
            start_w = f1_now.fieldWidget("projectName")
            assert start_w is not None
            tab_res = check_tab_and_esc(page, start_w, expected_esc_target=f1_now)
            self.assertTrue(tab_res["ok"], f"Tab/Esc check failed: {tab_res}")

            # Verify clean idempotent dispose
            win.dispose()
            win.dispose()
            self.assertFalse(wiz.isOperationActive())
        finally:
            self._cleanup(win)

    def test_07_import_async_wizard_loads_zero_heavy_deps(self) -> None:
        env = dict(os.environ)
        env["PYTHONUTF8"] = "1"
        env["QT_QPA_PLATFORM"] = "offscreen"
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(REPO_ROOT) if not existing_pp else f"{REPO_ROOT}{os.pathsep}{existing_pp}"
        code = (
            "import json, sys; "
            "from qfluentwidgets.components.data_workspace.async_wizard import "
            "AsyncFormWizard, WizardDraftSnapshot, WizardStepSpec, WizardValidationResult; "
            "heavy = [m for m in ('numpy', 'vispy', 'open3d', 'PIL') if m in sys.modules]; "
            "print(json.dumps({'heavy': heavy}))"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Subprocess failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(data["heavy"], [], f"Unexpected heavy optional imports: {data}")

    # ------------------------------------------------------------------
    # M29 review fixes: validation gating, snapshot binding, threading
    # ------------------------------------------------------------------
    def test_08_single_step_submit_validates_sync_and_async_before_handler(self) -> None:
        checked: List[Dict[str, Any]] = []
        pending: List[Tuple[Dict[str, Any], Callable, Callable]] = []
        sent: List[Dict[str, Any]] = []
        succeeded: List[Any] = []

        def validator(values, _token, on_done, on_error):
            snapshot = copy.deepcopy(values)
            checked.append(snapshot)
            pending.append((snapshot, on_done, on_error))
            return None

        def handler(values, key, _token, on_success, on_error):
            sent.append(copy.deepcopy(values))
            # Mutating the handler's payload must never affect wizard state.
            values["name"] = "mutated-by-handler"
            on_success({"echo": dict(values)})

        step = WizardStepSpec(
            key="required",
            title="Required",
            fields=(FormFieldSpec(key="name", label="Name", required=True),),
            asyncValidator=validator,
        )
        wiz = AsyncFormWizard(
            steps=[step], submitHandler=handler, language="en_US", showInfoBars=False
        )
        wiz.show()
        _flush()
        try:
            wiz.submissionSucceeded.connect(succeeded.append)
            form = wiz.stepForm(0)
            assert form is not None

            # Probe "single": empty required field blocks visible submit button.
            self.assertTrue(wiz.submitBtn.isVisible())
            self.assertTrue(wiz.submitBtn.isEnabled())
            wiz.submitBtn.click()
            _flush()
            self.assertEqual(wiz.state(), "error")
            self.assertEqual(checked, [])
            self.assertEqual(pending, [])
            self.assertEqual(sent, [])
            self.assertEqual(wiz.currentStepIndex(), 0)
            self.assertEqual(wiz.completedSteps(), [])
            self.assertFalse(form.validate(focusFirstError=False))
            self.assertTrue(bool(form.fieldError("name")))

            # Public submit() must also pass the same gate.
            self.assertFalse(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "error")
            self.assertEqual(checked, [])
            self.assertEqual(sent, [])
            self.assertEqual(wiz.submitAttemptCount(), 0)

            # Valid input: button starts async validation, never submits early.
            form.setValue("name", "approved")
            self.assertTrue(wiz.submitBtn.isEnabled())
            wiz.submitBtn.click()
            _flush()
            self.assertEqual(wiz.state(), "validating")
            self.assertEqual(wiz.activeOperation(), "validation")
            self.assertFalse(wiz.submitBtn.isEnabled())
            self.assertEqual(checked, [{"name": "approved"}])
            self.assertEqual(sent, [])
            self.assertEqual(wiz.submitAttemptCount(), 0)

            # Passing async validation submits exactly once with the validated snapshot.
            _, on_done, _ = pending[-1]
            on_done(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(sent, [{"name": "approved"}])
            self.assertEqual(wiz.submitAttemptCount(), 1)
            self.assertEqual(len(checked), 1)
            self.assertEqual(sent[0], checked[-1])
            self.assertEqual(len(succeeded), 1)
            self.assertEqual(wiz.draftData()["name"], "approved")
            self.assertEqual(form.value("name"), "approved")
            self.assertTrue(wiz.submissionLock().isCommitted(wiz.idempotencyKey()))

            # Duplicate/late callbacks and duplicate submit never write twice.
            on_done(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(len(sent), 1)
            self.assertGreaterEqual(wiz.ignoredStaleCount(), 1)
            wiz.submitBtn.click()
            _flush()
            self.assertEqual(len(sent), 1)
            self.assertEqual(wiz.blockedDuplicateCount(), 1)
            self.assertEqual(wiz.submissionLock().stats()["rejectedDuplicate"], 1)
        finally:
            self._cleanup(wiz)

    def test_09_last_step_fields_validate_before_submit_via_button_and_public_submit(self) -> None:
        checked: List[Dict[str, Any]] = []
        pending: List[Tuple[Dict[str, Any], Callable, Callable]] = []
        sent: List[Dict[str, Any]] = []

        def validator(values, _token, on_done, on_error):
            snapshot = copy.deepcopy(values)
            checked.append(snapshot)
            pending.append((snapshot, on_done, on_error))
            return None

        def handler(values, key, _token, on_success, on_error):
            sent.append(copy.deepcopy(values))
            on_success("ok")

        input_step = WizardStepSpec(
            key="required",
            title="Required",
            fields=(FormFieldSpec(key="name", label="Name", required=True),),
            asyncValidator=validator,
        )
        review = WizardStepSpec(key="review", title="Review")
        wiz = AsyncFormWizard(
            steps=[review, input_step],
            submitHandler=handler,
            language="en_US",
            showInfoBars=False,
        )
        wiz.show()
        _flush()
        try:
            wiz.nextBtn.click()
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 1)
            self.assertTrue(wiz.isLastStep())
            self.assertTrue(wiz.submitBtn.isVisible())
            form = wiz.stepForm(1)
            assert form is not None

            # Probe "last": empty required field blocks visible submit button.
            wiz.submitBtn.click()
            _flush()
            self.assertEqual(wiz.state(), "error")
            self.assertEqual(checked, [])
            self.assertEqual(sent, [])
            self.assertTrue(bool(form.fieldError("name")))
            self.assertFalse(form.validate(focusFirstError=False))

            # Public submit() validates the same last-step form instead of bypassing.
            form.setValue("name", "last-approved")
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "validating")
            self.assertEqual(checked, [{"name": "last-approved"}])
            self.assertEqual(sent, [])
            self.assertEqual(wiz.submitAttemptCount(), 0)

            _, on_done, _ = pending[-1]
            on_done(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(sent, [{"name": "last-approved"}])
            self.assertEqual(sent[0], checked[-1])
            self.assertEqual(wiz.submitAttemptCount(), 1)
        finally:
            self._cleanup(wiz)

    def test_10_shortcuts_cannot_bypass_validation_or_double_submit(self) -> None:
        checked: List[Dict[str, Any]] = []
        pending: List[Callable] = []
        sent: List[Dict[str, Any]] = []

        def validator(values, _token, on_done, on_error):
            checked.append(copy.deepcopy(values))
            pending.append(on_done)
            return None

        def handler(values, key, _token, on_success, on_error):
            sent.append(copy.deepcopy(values))
            on_success("ok")

        step = WizardStepSpec(
            key="required",
            title="Required",
            fields=(FormFieldSpec(key="name", label="Name", required=True),),
            asyncValidator=validator,
        )
        wiz = AsyncFormWizard(
            steps=[step], submitHandler=handler, language="en_US", showInfoBars=False
        )
        wiz.show()
        _flush()
        try:
            by_seq = {sc.key().toString(): sc for sc in wiz._shortcuts}
            form = wiz.stepForm(0)
            assert form is not None

            # Ctrl+Return on empty required field: blocked before validator/handler.
            by_seq[QKeySequence("Ctrl+Return").toString()].activated.emit()
            _flush()
            self.assertEqual(wiz.state(), "error")
            self.assertEqual(checked, [])
            self.assertEqual(pending, [])
            self.assertEqual(sent, [])
            self.assertTrue(bool(form.fieldError("name")))

            # Alt+Right on single/last step runs the same validation gate.
            form.setValue("name", "shortcut-ok")
            by_seq[QKeySequence("Alt+Right").toString()].activated.emit()
            _flush()
            self.assertEqual(wiz.state(), "validating")
            self.assertEqual(checked, [{"name": "shortcut-ok"}])
            self.assertEqual(sent, [])
            self.assertEqual(len(pending), 1)

            # Deliver the same callback twice: second delivery is ignored.
            pending[0](WizardValidationResult(ok=True))
            pending[0](WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(sent, [{"name": "shortcut-ok"}])
            self.assertGreaterEqual(wiz.ignoredStaleCount(), 1)

            # Ctrl+Enter after completion must not resubmit.
            by_seq[QKeySequence("Ctrl+Enter").toString()].activated.emit()
            _flush()
            self.assertEqual(len(sent), 1)
            self.assertEqual(wiz.blockedDuplicateCount(), 1)
        finally:
            self._cleanup(wiz)

    def test_11_edit_during_validation_invalidates_stale_result_direct_and_setter(self) -> None:
        # Part A: direct keyboard edit while async validation is pending (probe "edited").
        checked: List[Dict[str, Any]] = []
        pending: List[Callable] = []
        sent: List[Dict[str, Any]] = []

        def validator(values, _token, on_done, on_error):
            checked.append(copy.deepcopy(values))
            pending.append(on_done)
            return None

        def handler(values, key, _token, on_success, on_error):
            sent.append(copy.deepcopy(values))
            on_success("ok")

        input_step = WizardStepSpec(
            key="required",
            title="Required",
            fields=(FormFieldSpec(key="name", label="Name", required=True),),
            asyncValidator=validator,
        )
        review = WizardStepSpec(key="review", title="Review")
        wiz = AsyncFormWizard(
            steps=[input_step, review],
            submitHandler=handler,
            language="en_US",
            showInfoBars=False,
        )
        wiz.show()
        _flush()
        try:
            form = wiz.stepForm(0)
            assert form is not None
            form.setValue("name", "approved")
            wiz.nextBtn.click()
            _flush()
            self.assertEqual(wiz.state(), "validating")
            self.assertEqual(checked, [{"name": "approved"}])
            stale_done = pending[-1]

            field = form.fieldWidget("name")
            assert field is not None
            field.selectAll()
            QTest.keyClicks(field, "changed")
            _flush()
            self.assertEqual(wiz.draftData()["name"], "changed")
            self.assertEqual(wiz.state(), "editing")
            self.assertFalse(wiz.isOperationActive())
            self.assertEqual(wiz.currentStepIndex(), 0)
            self.assertEqual(wiz.completedSteps(), [])

            # Old result for "approved" must be dropped: no advance, no submission.
            stale_done(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 0)
            self.assertEqual(wiz.state(), "editing")
            self.assertEqual(sent, [])
            self.assertEqual(wiz.completedSteps(), [])
            self.assertGreaterEqual(wiz.ignoredStaleCount(), 1)

            # Programmatic submit() from step 0 re-validates the new value before submitting.
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "validating")
            self.assertEqual(checked, [{"name": "approved"}, {"name": "changed"}])
            self.assertEqual(sent, [])
            pending[-1](WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(sent, [{"name": "changed"}])
            self.assertEqual(sent[0], checked[-1])
        finally:
            self._cleanup(wiz)

        # Part B: setStepFieldValues during validation has the same invalidation guarantee.
        checked_b: List[Dict[str, Any]] = []
        pending_b: List[Callable] = []
        sent_b: List[Dict[str, Any]] = []

        def validator_b(values, _token, on_done, on_error):
            checked_b.append(copy.deepcopy(values))
            pending_b.append(on_done)
            return None

        def handler_b(values, key, _token, on_success, on_error):
            sent_b.append(copy.deepcopy(values))
            on_success("ok")

        wiz_b = AsyncFormWizard(
            steps=[
                WizardStepSpec(
                    key="required",
                    title="Required",
                    fields=(FormFieldSpec(key="name", label="Name", required=True),),
                    asyncValidator=validator_b,
                ),
                WizardStepSpec(key="review", title="Review"),
            ],
            submitHandler=handler_b,
            language="en_US",
            showInfoBars=False,
        )
        wiz_b.show()
        _flush()
        try:
            form_b = wiz_b.stepForm(0)
            assert form_b is not None
            form_b.setValue("name", "first")
            self.assertTrue(wiz_b.goNext())
            _flush()
            self.assertEqual(checked_b, [{"name": "first"}])
            stale_b = pending_b[-1]

            wiz_b.setStepFieldValues({"name": "second"})
            _flush()
            self.assertEqual(wiz_b.draftData()["name"], "second")
            self.assertEqual(wiz_b.state(), "editing")
            self.assertFalse(wiz_b.isOperationActive())
            stale_b(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz_b.currentStepIndex(), 0)
            self.assertEqual(sent_b, [])
            self.assertEqual(wiz_b.completedSteps(), [])

            self.assertTrue(wiz_b.goNext())
            _flush()
            self.assertEqual(checked_b, [{"name": "first"}, {"name": "second"}])
            self.assertEqual(sent_b, [])
            pending_b[-1](WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz_b.currentStepIndex(), 1)

            self.assertTrue(wiz_b.submit())
            _flush()
            self.assertEqual(wiz_b.state(), "completed")
            self.assertEqual(sent_b, [{"name": "second"}])
            self.assertEqual(sent_b[0], checked_b[-1])
        finally:
            self._cleanup(wiz_b)

        # Part C: silent form mutation (emitSignal=False) during validation still invalidates.
        checked_c: List[Dict[str, Any]] = []
        pending_c: List[Callable] = []
        sent_c: List[Dict[str, Any]] = []

        def validator_c(values, _token, on_done, on_error):
            checked_c.append(copy.deepcopy(values))
            pending_c.append(on_done)
            return None

        def handler_c(values, key, _token, on_success, on_error):
            sent_c.append(copy.deepcopy(values))
            on_success("ok")

        wiz_c = AsyncFormWizard(
            steps=[
                WizardStepSpec(
                    key="required",
                    title="Required",
                    fields=(FormFieldSpec(key="name", label="Name", required=True),),
                    asyncValidator=validator_c,
                )
            ],
            submitHandler=handler_c,
            language="en_US",
            showInfoBars=False,
        )
        wiz_c.show()
        _flush()
        try:
            form_c = wiz_c.stepForm(0)
            assert form_c is not None
            form_c.setValue("name", "before-silent")
            self.assertTrue(wiz_c.submit())
            _flush()
            self.assertEqual(checked_c, [{"name": "before-silent"}])
            stale_c = pending_c[-1]

            form_c.setValue("name", "changed-silently", emitSignal=False)
            stale_c(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz_c.state(), "editing")
            self.assertEqual(sent_c, [])
            self.assertGreaterEqual(wiz_c.ignoredStaleCount(), 1)

            self.assertTrue(wiz_c.submit())
            _flush()
            self.assertEqual(checked_c[-1], {"name": "changed-silently"})
            pending_c[-1](WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz_c.state(), "completed")
            self.assertEqual(sent_c, [{"name": "changed-silently"}])
            self.assertEqual(sent_c[0], checked_c[-1])
        finally:
            self._cleanup(wiz_c)

    def test_12_restored_draft_cannot_bypass_validation_or_reuse_stale_results(self) -> None:
        checked: List[Dict[str, Any]] = []
        pending: List[Callable] = []
        sent: List[Dict[str, Any]] = []
        keys: List[str] = []

        def validator(values, _token, on_done, on_error):
            checked.append(copy.deepcopy(values))
            pending.append(on_done)
            return None

        def handler(values, key, _token, on_success, on_error):
            sent.append(copy.deepcopy(values))
            keys.append(key)
            on_success("ok")

        step = WizardStepSpec(
            key="required",
            title="Required",
            fields=(FormFieldSpec(key="name", label="Name", required=True),),
            asyncValidator=validator,
        )
        wiz = AsyncFormWizard(
            steps=[step], submitHandler=handler, language="en_US", showInfoBars=False
        )
        wiz.show()
        _flush()
        try:
            form = wiz.stepForm(0)
            assert form is not None

            # Forged snapshot with completedSteps=[0] and empty required value must still fail sync.
            wiz.restoreDraftSnapshot(
                WizardDraftSnapshot(stepIndex=0, values={"name": ""}, completedSteps=[0])
            )
            _flush()
            self.assertEqual(wiz.completedSteps(), [0])
            self.assertFalse(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "error")
            self.assertEqual(checked, [])
            self.assertEqual(sent, [])
            self.assertTrue(bool(form.fieldError("name")))

            # Restored valid snapshot must still run sync+async validation before submitting.
            wiz.restoreDraftSnapshot(
                WizardDraftSnapshot(
                    stepIndex=0,
                    values={"name": "restored"},
                    completedSteps=[0],
                    idempotencyKey="restore-key",
                )
            )
            _flush()
            self.assertEqual(form.value("name"), "restored")
            self.assertEqual(wiz.state(), "editing")
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "validating")
            self.assertEqual(checked, [{"name": "restored"}])
            self.assertEqual(sent, [])
            self.assertEqual(wiz.submitAttemptCount(), 0)

            pending[-1](WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(sent, [{"name": "restored"}])
            self.assertEqual(sent[0], checked[-1])
            self.assertEqual(keys, ["restore-key"])

            # Restoring while validation is in flight cancels it and drops its late result.
            wiz2_checked: List[Dict[str, Any]] = []
            wiz2_pending: List[Callable] = []
            wiz2_sent: List[Dict[str, Any]] = []

            def validator2(values, _token, on_done, on_error):
                wiz2_checked.append(copy.deepcopy(values))
                wiz2_pending.append(on_done)
                return None

            def handler2(values, key, _token, on_success, on_error):
                wiz2_sent.append(copy.deepcopy(values))
                on_success("ok")

            wiz2 = AsyncFormWizard(
                steps=[
                    WizardStepSpec(
                        key="required",
                        title="Required",
                        fields=(FormFieldSpec(key="name", label="Name", required=True),),
                        asyncValidator=validator2,
                    )
                ],
                submitHandler=handler2,
                language="en_US",
                showInfoBars=False,
            )
            wiz2.show()
            _flush()
            try:
                form2 = wiz2.stepForm(0)
                assert form2 is not None
                form2.setValue("name", "in-flight")
                self.assertTrue(wiz2.submit())
                _flush()
                self.assertEqual(wiz2.state(), "validating")
                old_done = wiz2_pending[-1]
                wiz2.restoreDraftSnapshot(
                    WizardDraftSnapshot(stepIndex=0, values={"name": "replaced"}, completedSteps=[])
                )
                _flush()
                self.assertEqual(wiz2.state(), "editing")
                old_done(WizardValidationResult(ok=True))
                _flush()
                self.assertEqual(wiz2.state(), "editing")
                self.assertEqual(wiz2_sent, [])
                self.assertGreaterEqual(wiz2.ignoredStaleCount(), 1)
                self.assertTrue(wiz2.submit())
                _flush()
                self.assertEqual(wiz2_checked[-1], {"name": "replaced"})
                wiz2_pending[-1](WizardValidationResult(ok=True))
                _flush()
                self.assertEqual(wiz2.state(), "completed")
                self.assertEqual(wiz2_sent, [{"name": "replaced"}])
            finally:
                self._cleanup(wiz2)
        finally:
            self._cleanup(wiz)

    def test_13_async_rejection_cancel_retry_and_late_callbacks_never_submit_invalid_values(self) -> None:
        checked: List[Dict[str, Any]] = []
        pending: List[Callable] = []
        sent: List[Dict[str, Any]] = []

        def validator(values, _token, on_done, on_error):
            checked.append(copy.deepcopy(values))
            pending.append(on_done)
            return None

        def handler(values, key, _token, on_success, on_error):
            sent.append(copy.deepcopy(values))
            on_success("ok")

        step = WizardStepSpec(
            key="required",
            title="Required",
            fields=(FormFieldSpec(key="name", label="Name", required=True),),
            asyncValidator=validator,
        )
        wiz = AsyncFormWizard(
            steps=[step], submitHandler=handler, language="en_US", showInfoBars=False
        )
        wiz.show()
        _flush()
        try:
            form = wiz.stepForm(0)
            assert form is not None
            key = wiz.idempotencyKey()

            # Async rejection blocks submission and surfaces field error.
            form.setValue("name", "taken")
            self.assertTrue(wiz.submit())
            _flush()
            rejected_done = pending[-1]
            rejected_done(
                WizardValidationResult(ok=False, fieldErrors={"name": "already taken"}, summary="taken")
            )
            _flush()
            self.assertEqual(wiz.state(), "error")
            self.assertIn("already taken", form.fieldError("name"))
            self.assertEqual(sent, [])
            self.assertEqual(wiz.submitAttemptCount(), 0)
            self.assertFalse(wiz.submissionLock().isInFlight(key))
            self.assertFalse(wiz.submissionLock().isCommitted(key))

            # Cancel an in-flight validation: no lock, no submission, draft preserved.
            form.setValue("name", "good")
            self.assertTrue(wiz.submit())
            _flush()
            cancelled_done = pending[-1]
            self.assertTrue(wiz.cancelActiveOperation())
            _flush()
            self.assertEqual(wiz.state(), "cancelled")
            self.assertFalse(wiz.isOperationActive())
            self.assertFalse(wiz.submissionLock().isInFlight(key))
            self.assertFalse(wiz.submissionLock().isCommitted(key))
            cancelled_done(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(sent, [])
            self.assertEqual(wiz.state(), "cancelled")
            self.assertGreaterEqual(wiz.ignoredStaleCount(), 1)

            # Retry: validation error path keeps lock free; retry succeeds once.
            self.assertTrue(wiz.submit())
            _flush()
            retry_done = pending[-1]
            retry_done(WizardValidationResult(ok=False, summary="temporary"))
            _flush()
            self.assertEqual(wiz.state(), "error")
            self.assertEqual(sent, [])
            self.assertFalse(wiz.submissionLock().isCommitted(key))

            self.assertTrue(wiz.submit())
            _flush()
            final_done = pending[-1]
            self.assertEqual(checked[-1], {"name": "good"})
            final_done(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(sent, [{"name": "good"}])
            self.assertEqual(sent[0], checked[-1])
            self.assertTrue(wiz.submissionLock().isCommitted(key))

            # Late callbacks from earlier attempts are dropped and never resubmit.
            rejected_done(WizardValidationResult(ok=True))
            retry_done(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(len(sent), 1)
            self.assertEqual(wiz.state(), "completed")
            self.assertGreaterEqual(wiz.ignoredStaleCount(), 3)
        finally:
            self._cleanup(wiz)

    def test_14_cross_thread_callbacks_and_handler_are_marshaled_to_gui_thread(self) -> None:
        gui_thread = self.app.thread()
        validator_threads: List[Any] = []
        handler_threads: List[Any] = []
        pending_validate: List[Callable] = []
        pending_submit: List[Callable] = []
        sent: List[Dict[str, Any]] = []
        succeeded: List[Any] = []

        def validator(values, _token, on_done, on_error):
            validator_threads.append(QThread.currentThread())
            pending_validate.append(on_done)
            return None

        def handler(values, key, _token, on_success, on_error):
            handler_threads.append(QThread.currentThread())
            sent.append(copy.deepcopy(values))
            pending_submit.append(on_success)
            return None

        step = WizardStepSpec(
            key="required",
            title="Required",
            fields=(FormFieldSpec(key="name", label="Name", required=True),),
            asyncValidator=validator,
        )
        wiz = AsyncFormWizard(
            steps=[step], submitHandler=handler, language="en_US", showInfoBars=False
        )
        wiz.show()
        _flush()
        try:
            wiz.submissionSucceeded.connect(succeeded.append)
            form = wiz.stepForm(0)
            assert form is not None
            form.setValue("name", "worker-value")
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "validating")
            self.assertIs(validator_threads[0], gui_thread)
            self.assertEqual(sent, [])
            validate_done = pending_validate[-1]

            # Deliver validation result from a background thread.
            worker = threading.Thread(
                target=lambda: validate_done(WizardValidationResult(ok=True))
            )
            worker.start()
            worker.join(timeout=10)
            self.assertFalse(worker.is_alive())
            self.assertEqual(wiz.state(), "validating")
            _flush()
            self.assertEqual(wiz.state(), "submitting")
            self.assertEqual(len(sent), 1)
            self.assertEqual(sent[0], {"name": "worker-value"})
            self.assertIs(handler_threads[0], gui_thread)
            submit_done = pending_submit[-1]

            # Deliver submit completion from a background thread.
            worker2 = threading.Thread(target=lambda: submit_done({"ok": True}))
            worker2.start()
            worker2.join(timeout=10)
            self.assertFalse(worker2.is_alive())
            self.assertEqual(wiz.state(), "submitting")
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(len(sent), 1)
            self.assertEqual(succeeded, [{"ok": True}])
        finally:
            self._cleanup(wiz)

    def test_15_dispose_safely_ignores_late_callbacks_from_any_thread(self) -> None:
        pending: List[Callable] = []
        sent: List[Dict[str, Any]] = []
        succeeded: List[Any] = []

        def validator(values, _token, on_done, on_error):
            pending.append(on_done)
            return None

        def handler(values, key, _token, on_success, on_error):
            sent.append(copy.deepcopy(values))
            pending.append(on_success)
            return None

        step = WizardStepSpec(
            key="required",
            title="Required",
            fields=(FormFieldSpec(key="name", label="Name", required=True),),
            asyncValidator=validator,
        )
        wiz = AsyncFormWizard(
            steps=[step], submitHandler=handler, language="en_US", showInfoBars=False
        )
        wiz.show()
        _flush()
        try:
            wiz.submissionSucceeded.connect(succeeded.append)
            form = wiz.stepForm(0)
            assert form is not None
            form.setValue("name", "disposable")
            self.assertTrue(wiz.submit())
            _flush()
            validate_done = pending[-1]

            wiz.dispose()
            wiz.dispose()
            self.assertFalse(wiz.isOperationActive())

            worker = threading.Thread(
                target=lambda: validate_done(WizardValidationResult(ok=True))
            )
            worker.start()
            worker.join(timeout=10)
            self.assertFalse(worker.is_alive())
            _flush()
            self.assertEqual(sent, [])
            self.assertEqual(succeeded, [])
            self.assertNotEqual(wiz.state(), "completed")
            self.assertFalse(wiz.isOperationActive())
        finally:
            self._cleanup(wiz)

        # Disposal while a submission is in flight releases the lock and ignores late success.
        pending2: List[Callable] = []
        sent2: List[Dict[str, Any]] = []
        succeeded2: List[Any] = []

        def validator2(values, _token, on_done, on_error):
            on_done(WizardValidationResult(ok=True))
            return None

        def handler2(values, key, _token, on_success, on_error):
            sent2.append(copy.deepcopy(values))
            pending2.append(on_success)
            return None

        wiz2 = AsyncFormWizard(
            steps=[
                WizardStepSpec(
                    key="required",
                    title="Required",
                    fields=(FormFieldSpec(key="name", label="Name", required=True),),
                    asyncValidator=validator2,
                )
            ],
            submitHandler=handler2,
            language="en_US",
            showInfoBars=False,
        )
        wiz2.show()
        _flush()
        try:
            wiz2.submissionSucceeded.connect(succeeded2.append)
            form2 = wiz2.stepForm(0)
            assert form2 is not None
            form2.setValue("name", "in-flight-submit")
            key2 = wiz2.idempotencyKey()
            self.assertTrue(wiz2.submit())
            _flush()
            self.assertEqual(wiz2.state(), "submitting")
            self.assertEqual(len(sent2), 1)
            self.assertTrue(wiz2.submissionLock().isInFlight(key2))
            submit_done = pending2[-1]

            wiz2.dispose()
            self.assertFalse(wiz2.submissionLock().isInFlight(key2))
            self.assertFalse(wiz2.submissionLock().isCommitted(key2))

            worker = threading.Thread(target=lambda: submit_done("late"))
            worker.start()
            worker.join(timeout=10)
            self.assertFalse(worker.is_alive())
            _flush()
            self.assertEqual(succeeded2, [])
            self.assertFalse(wiz2.submissionLock().isCommitted(key2))
            self.assertNotEqual(wiz2.state(), "completed")
        finally:
            self._cleanup(wiz2)

    def test_16_revalidation_revokes_previous_success_for_reject_error_and_cancel(self) -> None:
        for mode in ("reject", "error", "cancel"):
            with self.subTest(mode=mode):
                pending: List[Tuple[Callable, Callable]] = []
                checked: List[Dict[str, Any]] = []
                sent: List[Dict[str, Any]] = []

                def validator(values, _token, on_done, on_error):
                    checked.append(copy.deepcopy(values))
                    pending.append((on_done, on_error))
                    return None

                def handler(values, key, _token, on_success, on_error):
                    sent.append(copy.deepcopy(values))
                    on_success("done")

                step_one = WizardStepSpec(
                    key="one",
                    title="one",
                    fields=(FormFieldSpec(key="name", label="Name", required=True),),
                    asyncValidator=validator,
                )
                wiz = AsyncFormWizard(
                    steps=[step_one, WizardStepSpec(key="two", title="two")],
                    submitHandler=handler,
                    showInfoBars=False,
                )
                wiz.show()
                _flush()
                try:
                    wiz.setStepFieldValues({"name": "ok"})
                    self.assertTrue(wiz.goNext())
                    _flush()
                    self.assertEqual(wiz.state(), "validating")
                    pending.pop()[0](WizardValidationResult(ok=True))
                    _flush()
                    self.assertEqual(wiz.currentStepIndex(), 1)
                    self.assertEqual(wiz.completedSteps(), [0])
                    self.assertEqual(checked, [{"name": "ok"}])

                    # Return without changing values and validate the same step again.
                    self.assertTrue(wiz.goBack())
                    self.assertEqual(wiz.currentStepIndex(), 0)
                    self.assertTrue(wiz.goNext())
                    _flush()
                    self.assertEqual(wiz.state(), "validating")
                    # Permission and completion marker are revoked before the new attempt.
                    self.assertEqual(wiz.completedSteps(), [])
                    ok, fail = pending.pop()
                    if mode == "reject":
                        ok(WizardValidationResult(ok=False, summary="denied"))
                        _flush()
                        self.assertEqual(wiz.state(), "error")
                    elif mode == "error":
                        fail("backend error")
                        _flush()
                        self.assertEqual(wiz.state(), "error")
                    else:
                        self.assertTrue(wiz.cancelActiveOperation())
                        _flush()
                        self.assertEqual(wiz.state(), "cancelled")
                    self.assertEqual(wiz.completedSteps(), [])
                    self.assertEqual(sent, [])
                    self.assertEqual(wiz.currentStepIndex(), 0)

                    # Direct submit() must revalidate; it may not reuse the old success.
                    self.assertTrue(wiz.submit())
                    _flush()
                    self.assertEqual(wiz.state(), "validating")
                    self.assertEqual(wiz.activeOperation(), "validation")
                    self.assertEqual(len(pending), 1)
                    self.assertEqual(sent, [])
                    self.assertEqual(wiz.submitAttemptCount(), 0)
                    self.assertEqual(wiz.completedSteps(), [])

                    # Only a fresh passing validation may submit the validated snapshot once.
                    pending.pop()[0](WizardValidationResult(ok=True))
                    _flush()
                    self.assertEqual(wiz.state(), "completed")
                    self.assertEqual(sent, [{"name": "ok"}])
                    self.assertEqual(sent[0], checked[-1])
                    self.assertEqual(wiz.submitAttemptCount(), 1)
                    self.assertEqual(len(checked), 3)
                finally:
                    self._cleanup(wiz)

    def test_17_revalidation_sync_failure_revokes_previous_success(self) -> None:
        allow_sync = [True]
        pending: List[Callable] = []
        checked: List[Dict[str, Any]] = []
        sent: List[Dict[str, Any]] = []

        def sync_validator(_value):
            if allow_sync[0]:
                return True, ""
            return False, "sync blocked"

        def async_validator(values, _token, on_done, on_error):
            checked.append(copy.deepcopy(values))
            pending.append(on_done)
            return None

        def handler(values, key, _token, on_success, on_error):
            sent.append(copy.deepcopy(values))
            on_success("done")

        step_one = WizardStepSpec(
            key="one",
            title="one",
            fields=(
                FormFieldSpec(
                    key="name",
                    label="Name",
                    required=True,
                    validator=sync_validator,
                ),
            ),
            asyncValidator=async_validator,
        )
        wiz = AsyncFormWizard(
            steps=[step_one, WizardStepSpec(key="two", title="two")],
            submitHandler=handler,
            showInfoBars=False,
        )
        wiz.show()
        _flush()
        try:
            wiz.setStepFieldValues({"name": "ok"})
            self.assertTrue(wiz.goNext())
            _flush()
            pending.pop()(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz.currentStepIndex(), 1)
            self.assertEqual(wiz.completedSteps(), [0])

            self.assertTrue(wiz.goBack())
            allow_sync[0] = False
            self.assertFalse(wiz.goNext())
            _flush()
            self.assertEqual(wiz.state(), "error")
            self.assertEqual(wiz.completedSteps(), [])
            self.assertEqual(sent, [])
            self.assertEqual(pending, [])
            form = wiz.stepForm(0)
            assert form is not None
            self.assertIn("sync blocked", form.fieldError("name"))

            # Even after sync passes again, submit() must run a fresh full validation.
            allow_sync[0] = True
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "validating")
            self.assertEqual(len(pending), 1)
            self.assertEqual(sent, [])
            self.assertEqual(wiz.submitAttemptCount(), 0)
            self.assertEqual(checked, [{"name": "ok"}, {"name": "ok"}])

            pending.pop()(WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertEqual(sent, [{"name": "ok"}])
            self.assertEqual(sent[0], checked[-1])
        finally:
            self._cleanup(wiz)

    def test_18_idempotency_key_change_during_submit_blocks_overlap(self) -> None:
        pending_submit: List[Callable] = []
        sent: List[Dict[str, Any]] = []

        def handler(values, key, _token, on_success, on_error):
            sent.append(copy.deepcopy(values))
            pending_submit.append(on_success)
            return None

        wiz = AsyncFormWizard(
            steps=[WizardStepSpec(key="review", title="Review")],
            submitHandler=handler,
            showInfoBars=False,
        )
        wiz.show()
        _flush()
        try:
            wiz.setIdempotencyKey("key-A")
            self.assertTrue(wiz.submit())
            _flush()
            self.assertEqual(wiz.state(), "submitting")
            self.assertEqual(len(sent), 1)
            self.assertTrue(wiz.submissionLock().isInFlight("key-A"))

            # Changing the idempotency key mid-flight must not start a second submit.
            wiz.setIdempotencyKey("key-B")
            self.assertFalse(wiz.submit())
            _flush()
            self.assertEqual(len(sent), 1)
            self.assertTrue(wiz.submissionLock().isInFlight("key-A"))
            self.assertFalse(wiz.submissionLock().isInFlight("key-B"))
            self.assertFalse(wiz.submissionLock().isCommitted("key-B"))
            self.assertEqual(wiz.blockedDuplicateCount(), 1)
            self.assertEqual(wiz.submissionLock().stats()["rejectedInFlight"], 1)
            wiz.submitBtn.click()
            _flush()
            self.assertEqual(len(sent), 1)
            self.assertEqual(wiz.blockedDuplicateCount(), 2)

            # Completion commits the key captured when the request started.
            pending_submit[-1]("done")
            _flush()
            self.assertEqual(wiz.state(), "completed")
            self.assertTrue(wiz.submissionLock().isCommitted("key-A"))
            self.assertFalse(wiz.submissionLock().isCommitted("key-B"))
            self.assertEqual(len(sent), 1)
            self.assertEqual(len(pending_submit), 1)
        finally:
            self._cleanup(wiz)

        # Changing the key during the validation phase of submit() still submits once.
        pending_val: List[Callable] = []
        sent_b: List[Tuple[Dict[str, Any], str]] = []

        def validator(values, _token, on_done, on_error):
            pending_val.append(on_done)
            return None

        def handler_b(values, key, _token, on_success, on_error):
            sent_b.append((copy.deepcopy(values), key))
            on_success("done")

        step = WizardStepSpec(
            key="required",
            title="Required",
            fields=(FormFieldSpec(key="name", label="Name", required=True),),
            asyncValidator=validator,
        )
        wiz_b = AsyncFormWizard(
            steps=[step], submitHandler=handler_b, showInfoBars=False
        )
        wiz_b.show()
        _flush()
        try:
            wiz_b.setStepFieldValues({"name": "keyed"})
            wiz_b.setIdempotencyKey("pre-A")
            self.assertTrue(wiz_b.submit())
            _flush()
            self.assertEqual(wiz_b.state(), "validating")
            wiz_b.setIdempotencyKey("pre-B")
            self.assertFalse(wiz_b.submit())
            _flush()
            self.assertEqual(len(pending_val), 1)
            self.assertEqual(sent_b, [])

            pending_val[-1](WizardValidationResult(ok=True))
            _flush()
            self.assertEqual(wiz_b.state(), "completed")
            self.assertEqual(sent_b, [({"name": "keyed"}, "pre-B")])
            self.assertEqual(len(pending_val), 1)
        finally:
            self._cleanup(wiz_b)

    def test_19_async_callback_dispatch_only_ignores_destroyed_object_runtime_errors(self) -> None:
        wiz = AsyncFormWizard(steps=[WizardStepSpec(key="s", title="S")], showInfoBars=False)
        wiz.show()
        _flush()

        def boom() -> None:
            raise RuntimeError("callback failure")

        # A live wizard must not swallow RuntimeError raised by a callback.
        with self.assertRaises(RuntimeError):
            wiz._dispatchAsyncCallback(boom)

        wiz.dispose()
        wiz.close()
        wiz.deleteLater()
        _flush()
        # Only once the C++ object is destroyed is RuntimeError safely ignored.
        wiz._dispatchAsyncCallback(boom)


if __name__ == "__main__":
    unittest.main()
