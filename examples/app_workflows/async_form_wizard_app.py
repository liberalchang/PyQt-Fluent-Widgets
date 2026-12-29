# coding:utf-8
"""M28.2 Standalone Workflow Demo: Async Form Step Wizard.

Demonstrates a 3-step deployment / onboarding wizard built on AsyncFormWizard:
- Step 1 (Basic Info): required project name, async service-code uniqueness check,
  and owner email.
- Step 2 (Resources & Policy): environment selector, numeric max concurrency, and
  async quota check (values > 500 fail quota validation).
- Step 3 (Review & Submit): read-only dynamic summary reflecting Steps 1-2 drafts
  plus idempotent async final submission.

Includes a fault-injection & recovery toolbar (slow/out-of-order async validation,
injected validation error, injected submit error, duplicate submit trigger, save /
clear / restore draft snapshot, and bilingual zh_CN/en_US toggle), live telemetry,
and deterministic ``flushPending()`` for tests.

Run standalone:
    python examples/app_workflows/async_form_wizard_app.py
"""

from __future__ import annotations

import copy
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QLocale, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets.common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from qfluentwidgets.common.material_surface import (
    control_state_spec,
    is_high_contrast,
    subscribe_material_surface,
)
from qfluentwidgets.components.data_workspace.async_wizard import (
    AsyncFormWizard,
    WizardDraftSnapshot,
    WizardStepSpec,
    WizardValidationResult,
)
from qfluentwidgets.components.data_workspace.workflow_guard import RequestToken
from qfluentwidgets.components.layout.flow_layout import FlowLayout
from qfluentwidgets.components.widgets._m3_utils import isQtValid
from qfluentwidgets.components.widgets.button import PushButton
from qfluentwidgets.components.widgets.check_box import CheckBox
from qfluentwidgets.components.widgets.fluent_form import FormFieldSpec, FormFieldType
from qfluentwidgets.components.widgets.label import BodyLabel, CaptionLabel, StrongBodyLabel


__all__ = [
    "AsyncFormWizardDemoPage",
    "AsyncFormWizardDemoWindow",
]

_RESERVED_SERVICE_CODES = {"taken-svc", "reserved-svc", "admin-api"}
_MAX_QUOTA_CONCURRENCY = 500

_DEMO_STRINGS: Dict[str, Dict[str, str]] = {
    "zh_CN": {
        "win_title": "异步分步表单向导演示",
        "page_title": "服务部署向导",
        "page_subtitle": "演示异步校验、取消重入、草稿快照恢复与幂等提交",
        "step1_title": "基础信息",
        "step1_desc": "填写项目与服务标识；服务编码将执行异步唯一性校验（taken-svc 会失败）。",
        "step2_title": "资源与策略",
        "step2_desc": "选择环境并配置最大并发数；超过 500 将触发异步配额校验失败。",
        "step3_title": "确认与提交",
        "step3_desc": "核对前两步的草稿信息后执行幂等提交。",
        "field_project": "项目名称",
        "field_project_ph": "例如：订单中心",
        "field_service": "服务编码",
        "field_service_ph": "例如：order-api（taken-svc 将失败）",
        "field_email": "负责人邮箱",
        "field_email_ph": "例如：owner@example.com",
        "field_email_err": "请输入有效的邮箱地址",
        "field_env": "目标环境",
        "field_concurrency": "最大并发数",
        "err_service_taken": "服务编码“{code}”已被占用，请更换。",
        "err_service_summary": "异步唯一性校验未通过。",
        "err_quota_exceeded": "最大并发数 {val} 超出配额上限 {limit}。",
        "err_quota_summary": "异步配额校验未通过。",
        "err_injected_val": "已注入异步校验故障，请关闭故障注入后重试。",
        "err_injected_submit": "已注入后端提交故障（HTTP 503），可重试提交。",
        "review_title": "部署摘要（只读）",
        "review_project": "项目名称",
        "review_service": "服务编码",
        "review_email": "负责人邮箱",
        "review_env": "目标环境",
        "review_concurrency": "最大并发数",
        "review_empty": "（未填写）",
        "review_hint": "如需修改，请点击“上一步”返回编辑，草稿将自动保留。",
        "chk_slow": "慢速/乱序校验",
        "chk_val_err": "注入校验故障",
        "chk_sub_err": "注入提交故障",
        "btn_dup": "重复提交测试",
        "btn_save": "保存快照",
        "btn_clear": "清空表单",
        "btn_restore": "恢复快照",
        "btn_lang": "English",
        "snap_none": "未保存",
        "snap_saved": "已保存（步骤 {step}）",
        "snap_restored": "已恢复（步骤 {step}）",
        "snap_cleared": "已清空",
        "snap_missing": "暂无可用快照",
        "telemetry": (
            "状态: {state}  |  提交次数: {submits}  |  "
            "忽略过期回调: {stale}  |  拦截重复提交: {dups}  |  快照: {snap}"
        ),
        "a11y_slow": "切换慢速或乱序异步校验模式",
        "a11y_val_err": "注入异步校验错误",
        "a11y_sub_err": "注入异步提交错误",
        "a11y_dup": "测试重复提交拦截",
        "a11y_save": "保存草稿快照",
        "a11y_clear": "清空表单草稿",
        "a11y_restore": "恢复草稿快照",
        "a11y_lang": "切换界面语言为英文",
    },
    "en_US": {
        "win_title": "Async Form Step Wizard Demo",
        "page_title": "Service Deployment Wizard",
        "page_subtitle": "Async validation, cancellation re-entry, draft recovery, and idempotent submit",
        "step1_title": "Basic Info",
        "step1_desc": "Enter project and service details. Service code runs async uniqueness check ('taken-svc' fails).",
        "step2_title": "Resources & Policy",
        "step2_desc": "Choose target environment and max concurrency. Values above 500 fail async quota check.",
        "step3_title": "Review & Submit",
        "step3_desc": "Verify the draft summary from Steps 1-2 before idempotent submission.",
        "field_project": "Project Name",
        "field_project_ph": "e.g. Order Center",
        "field_service": "Service Code",
        "field_service_ph": "e.g. order-api ('taken-svc' fails)",
        "field_email": "Owner Email",
        "field_email_ph": "e.g. owner@example.com",
        "field_email_err": "Please enter a valid email address",
        "field_env": "Environment",
        "field_concurrency": "Max Concurrency",
        "err_service_taken": "Service code '{code}' is already taken.",
        "err_service_summary": "Async uniqueness validation failed.",
        "err_quota_exceeded": "Max concurrency {val} exceeds quota limit {limit}.",
        "err_quota_summary": "Async quota validation failed.",
        "err_injected_val": "Injected async validation failure. Disable fault toggle to retry.",
        "err_injected_submit": "Injected backend submit failure (HTTP 503). Retry is available.",
        "review_title": "Deployment Summary (Read-Only)",
        "review_project": "Project Name",
        "review_service": "Service Code",
        "review_email": "Owner Email",
        "review_env": "Environment",
        "review_concurrency": "Max Concurrency",
        "review_empty": "(empty)",
        "review_hint": "Use Previous to edit earlier steps; all drafts are preserved.",
        "chk_slow": "Slow / Out-of-Order",
        "chk_val_err": "Inject Val Error",
        "chk_sub_err": "Inject Submit Error",
        "btn_dup": "Duplicate Submit",
        "btn_save": "Save Draft",
        "btn_clear": "Clear Form",
        "btn_restore": "Restore Draft",
        "btn_lang": "中文",
        "snap_none": "None",
        "snap_saved": "Saved (Step {step})",
        "snap_restored": "Restored (Step {step})",
        "snap_cleared": "Cleared",
        "snap_missing": "No snapshot saved",
        "telemetry": (
            "State: {state}  |  Submits: {submits}  |  "
            "Ignored Stale: {stale}  |  Blocked Dup: {dups}  |  Snapshot: {snap}"
        ),
        "a11y_slow": "Toggle slow or out-of-order async validation",
        "a11y_val_err": "Inject async validation error",
        "a11y_sub_err": "Inject async submit error",
        "a11y_dup": "Trigger duplicate submit check",
        "a11y_save": "Save draft snapshot",
        "a11y_clear": "Clear form draft",
        "a11y_restore": "Restore draft snapshot",
        "a11y_lang": "Switch interface language to Chinese",
    },
}


def _resolve_lang(language: Optional[str], locale: Optional[QLocale] = None) -> str:
    if language:
        return "zh_CN" if str(language).lower().startswith("zh") else "en_US"
    loc = locale if locale is not None else QLocale.system()
    return "zh_CN" if loc.language() == QLocale.Language.Chinese else "en_US"


class AsyncFormWizardDemoPage(QWidget):
    """Interactive 3-step deployment wizard page with fault-injection controls and telemetry."""

    languageChanged = Signal(str)

    def __init__(
        self,
        *,
        language: Optional[str] = None,
        locale: Optional[QLocale] = None,
        showInfoBars: bool = False,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("asyncFormWizardDemoPage")
        self._lang = _resolve_lang(language, locale)
        self._savedSnapshot: Optional[WizardDraftSnapshot] = None
        self._lastSnapshotStatus = self._tr("snap_none")
        self._submitCount = 0
        self._submittedPayloads: List[Dict[str, Any]] = []
        self._pendingCallbacks: List[Tuple[str, Callable[[], None]]] = []
        self._disposed = False

        self._buildUi(showInfoBars=showInfoBars)
        self._rebuildSteps(preserve_snapshot=False)
        self._applyStyles()
        self._refreshTelemetry()

        designTokens.subscribe(self, self._onTokensChanged)
        subscribe_material_surface(self, self._onTokensChanged)

    # ------------------------------------------------------------------
    # i18n & Styling
    # ------------------------------------------------------------------
    def _tr(self, key: str, **kwargs: Any) -> str:
        table = _DEMO_STRINGS.get(self._lang, _DEMO_STRINGS["en_US"])
        tpl = table.get(key, key)
        return tpl.format(**kwargs) if kwargs else tpl

    def _buildUi(self, *, showInfoBars: bool) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # Header
        self._titleLabel = StrongBodyLabel(self._tr("page_title"), self)
        self._titleLabel.setObjectName("wizardDemoTitle")
        self._subtitleLabel = CaptionLabel(self._tr("page_subtitle"), self)
        self._subtitleLabel.setObjectName("wizardDemoSubtitle")
        self._subtitleLabel.setWordWrap(True)
        root.addWidget(self._titleLabel)
        root.addWidget(self._subtitleLabel)

        # Fault-injection & recovery toolbar (adaptive FlowLayout)
        self._toolbarFrame = QFrame(self)
        self._toolbarFrame.setObjectName("wizardDemoToolbar")
        self._toolbarFlow = FlowLayout(self._toolbarFrame, needAni=False)
        self._toolbarFlow.setContentsMargins(10, 8, 10, 8)
        self._toolbarFlow.setHorizontalSpacing(8)
        self._toolbarFlow.setVerticalSpacing(6)

        self.slowValidationCheck = CheckBox(self._tr("chk_slow"), self._toolbarFrame)
        self.slowValidationCheck.setObjectName("demoSlowValidationCheck")
        self.injectValErrorCheck = CheckBox(self._tr("chk_val_err"), self._toolbarFrame)
        self.injectValErrorCheck.setObjectName("demoInjectValErrorCheck")
        self.injectSubmitErrorCheck = CheckBox(self._tr("chk_sub_err"), self._toolbarFrame)
        self.injectSubmitErrorCheck.setObjectName("demoInjectSubmitErrorCheck")

        self.dupSubmitBtn = PushButton(self._tr("btn_dup"), self._toolbarFrame)
        self.dupSubmitBtn.setObjectName("demoDupSubmitBtn")
        self.saveDraftBtn = PushButton(self._tr("btn_save"), self._toolbarFrame)
        self.saveDraftBtn.setObjectName("demoSaveDraftBtn")
        self.clearFormBtn = PushButton(self._tr("btn_clear"), self._toolbarFrame)
        self.clearFormBtn.setObjectName("demoClearFormBtn")
        self.restoreDraftBtn = PushButton(self._tr("btn_restore"), self._toolbarFrame)
        self.restoreDraftBtn.setObjectName("demoRestoreDraftBtn")
        self.langToggleBtn = PushButton(self._tr("btn_lang"), self._toolbarFrame)
        self.langToggleBtn.setObjectName("demoLangToggleBtn")

        self.dupSubmitBtn.clicked.connect(self._onDuplicateSubmitClicked)
        self.saveDraftBtn.clicked.connect(self.saveDraftSnapshot)
        self.clearFormBtn.clicked.connect(self.clearForm)
        self.restoreDraftBtn.clicked.connect(self.restoreDraftSnapshot)
        self.langToggleBtn.clicked.connect(self.toggleLanguage)

        for w in (
            self.slowValidationCheck,
            self.injectValErrorCheck,
            self.injectSubmitErrorCheck,
            self.dupSubmitBtn,
            self.saveDraftBtn,
            self.clearFormBtn,
            self.restoreDraftBtn,
            self.langToggleBtn,
        ):
            w.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self._toolbarFlow.addWidget(w)

        root.addWidget(self._toolbarFrame)

        # Wizard core
        self.wizard = AsyncFormWizard(
            language=self._lang,
            showInfoBars=showInfoBars,
            parent=self,
        )
        self.wizard.setSubmitHandler(self._handleSubmit)
        self.wizard.stateChanged.connect(lambda _s: self._refreshTelemetry())
        self.wizard.currentStepChanged.connect(lambda _i: self._refreshTelemetry())
        self.wizard.stepValidationFailed.connect(lambda _i, _r: self._refreshTelemetry())
        self.wizard.operationCancelled.connect(lambda _op: self._refreshTelemetry())
        self.wizard.submissionSucceeded.connect(lambda _p: self._refreshTelemetry())
        self.wizard.submissionFailed.connect(lambda _m: self._refreshTelemetry())
        self.wizard.draftRestored.connect(lambda _s: self._refreshTelemetry())
        root.addWidget(self.wizard, 1)

        # Telemetry bar
        self._telemetryFrame = QFrame(self)
        self._telemetryFrame.setObjectName("wizardDemoTelemetry")
        tel_lay = QHBoxLayout(self._telemetryFrame)
        tel_lay.setContentsMargins(10, 6, 10, 6)
        self._telemetryLabel = CaptionLabel("", self._telemetryFrame)
        self._telemetryLabel.setObjectName("wizardDemoTelemetryLabel")
        self._telemetryLabel.setWordWrap(True)
        tel_lay.addWidget(self._telemetryLabel, 1)
        root.addWidget(self._telemetryFrame)

        self._updateToolbarTexts()

    def _onTokensChanged(self) -> None:
        if self._disposed or not isQtValid(self):
            return
        self._applyStyles()

    def _applyStyles(self) -> None:
        if not isQtValid(self):
            return
        hc = is_high_contrast(self)
        card = control_state_spec(self, "card")
        base_qss = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        card_qss = colorToQss(card.background)
        border_qss = colorToQss(card.border)
        fg_qss = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec_qss = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        bw = 2 if hc else 1
        rad = designMetric("radiusMedium", self, 8)

        self.setStyleSheet(f"QWidget#asyncFormWizardDemoPage {{ background-color: {base_qss}; }}")
        self._titleLabel.setStyleSheet(f"color: {fg_qss}; background: transparent;")
        self._subtitleLabel.setStyleSheet(f"color: {sec_qss}; background: transparent;")
        self._telemetryLabel.setStyleSheet(f"color: {fg_qss}; background: transparent;")

        for frame_name, frame in (
            ("wizardDemoToolbar", self._toolbarFrame),
            ("wizardDemoTelemetry", self._telemetryFrame),
        ):
            frame.setStyleSheet(
                f"QFrame#{frame_name} {{"
                f" background-color: {card_qss};"
                f" border: {bw}px solid {border_qss};"
                f" border-radius: {rad}px;"
                f"}}"
            )

    def _updateToolbarTexts(self) -> None:
        self._titleLabel.setText(self._tr("page_title"))
        self._subtitleLabel.setText(self._tr("page_subtitle"))

        self.slowValidationCheck.setText(self._tr("chk_slow"))
        self.slowValidationCheck.setAccessibleName(self._tr("a11y_slow"))

        self.injectValErrorCheck.setText(self._tr("chk_val_err"))
        self.injectValErrorCheck.setAccessibleName(self._tr("a11y_val_err"))

        self.injectSubmitErrorCheck.setText(self._tr("chk_sub_err"))
        self.injectSubmitErrorCheck.setAccessibleName(self._tr("a11y_sub_err"))

        self.dupSubmitBtn.setText(self._tr("btn_dup"))
        self.dupSubmitBtn.setAccessibleName(self._tr("a11y_dup"))

        self.saveDraftBtn.setText(self._tr("btn_save"))
        self.saveDraftBtn.setAccessibleName(self._tr("a11y_save"))

        self.clearFormBtn.setText(self._tr("btn_clear"))
        self.clearFormBtn.setAccessibleName(self._tr("a11y_clear"))

        self.restoreDraftBtn.setText(self._tr("btn_restore"))
        self.restoreDraftBtn.setAccessibleName(self._tr("a11y_restore"))

        self.langToggleBtn.setText(self._tr("btn_lang"))
        self.langToggleBtn.setAccessibleName(self._tr("a11y_lang"))

        self._toolbarFlow.update()
        self._toolbarFrame.updateGeometry()

    # ------------------------------------------------------------------
    # Wizard Step Definitions & Handlers
    # ------------------------------------------------------------------
    def _validateEmail(self, value: Any) -> Tuple[bool, str]:
        text = str(value or "").strip()
        if not text:
            return True, ""
        if "@" not in text or "." not in text.split("@")[-1]:
            return False, self._tr("field_email_err")
        return True, ""

    def _buildSteps(self) -> List[WizardStepSpec]:
        step1 = WizardStepSpec(
            key="basic",
            title=self._tr("step1_title"),
            description=self._tr("step1_desc"),
            fields=(
                FormFieldSpec(
                    key="projectName",
                    label=self._tr("field_project"),
                    fieldType=FormFieldType.TEXT,
                    required=True,
                    placeholder=self._tr("field_project_ph"),
                ),
                FormFieldSpec(
                    key="serviceCode",
                    label=self._tr("field_service"),
                    fieldType=FormFieldType.TEXT,
                    required=True,
                    placeholder=self._tr("field_service_ph"),
                ),
                FormFieldSpec(
                    key="ownerEmail",
                    label=self._tr("field_email"),
                    fieldType=FormFieldType.TEXT,
                    placeholder=self._tr("field_email_ph"),
                    validator=self._validateEmail,
                ),
            ),
            asyncValidator=self._validateStep1Async,
        )

        step2 = WizardStepSpec(
            key="resources",
            title=self._tr("step2_title"),
            description=self._tr("step2_desc"),
            fields=(
                FormFieldSpec(
                    key="environment",
                    label=self._tr("field_env"),
                    fieldType=FormFieldType.ENUM,
                    options=[("prod", "prod"), ("staging", "staging"), ("dev", "dev")],
                    default="staging",
                ),
                FormFieldSpec(
                    key="maxConcurrency",
                    label=self._tr("field_concurrency"),
                    fieldType=FormFieldType.INT,
                    minimum=1,
                    maximum=2000,
                    default=100,
                ),
            ),
            asyncValidator=self._validateStep2Async,
        )

        step3 = WizardStepSpec(
            key="review",
            title=self._tr("step3_title"),
            description=self._tr("step3_desc"),
            widgetFactory=self._buildReviewWidget,
        )

        return [step1, step2, step3]

    def _rebuildSteps(self, *, preserve_snapshot: bool) -> None:
        snap = self.wizard.exportDraftSnapshot() if preserve_snapshot else None
        self.wizard.setLanguage(self._lang)
        self.wizard.setSteps(self._buildSteps())
        if snap is not None:
            self.wizard.restoreDraftSnapshot(snap)

    def _buildReviewWidget(self, values: Dict[str, Any]) -> QWidget:
        card = QFrame()
        card.setObjectName("wizardReviewCard")
        hc = is_high_contrast(self)
        spec = control_state_spec(self, "card")
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        card.setStyleSheet(
            f"QFrame#wizardReviewCard {{"
            f" background-color: {colorToQss(spec.background)};"
            f" border: {2 if hc else 1}px solid {colorToQss(spec.border)};"
            f" border-radius: {designMetric('radiusMedium', self, 8)}px;"
            f"}}"
        )

        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)

        heading = StrongBodyLabel(self._tr("review_title"), card)
        heading.setStyleSheet(f"color: {fg}; background: transparent;")
        lay.addWidget(heading)

        empty = self._tr("review_empty")
        rows = (
            ("review_project", values.get("projectName") or empty),
            ("review_service", values.get("serviceCode") or empty),
            ("review_email", values.get("ownerEmail") or empty),
            ("review_env", values.get("environment") or empty),
            ("review_concurrency", values.get("maxConcurrency", empty)),
        )
        for key, val in rows:
            line = BodyLabel(f"{self._tr(key)}: {val}", card)
            line.setObjectName(f"reviewValue_{key}")
            line.setWordWrap(True)
            line.setStyleSheet(f"color: {fg}; background: transparent;")
            lay.addWidget(line)

        hint = CaptionLabel(self._tr("review_hint"), card)
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {sec}; background: transparent;")
        lay.addWidget(hint)
        return card

    def _dispatchOrHold(self, kind: str, fn: Callable[[], None], hold: bool) -> Optional[Callable[[], None]]:
        if not hold:
            fn()
            return None
        entry = (kind, fn)
        self._pendingCallbacks.append(entry)

        def _cancel() -> None:
            if entry in self._pendingCallbacks:
                self._pendingCallbacks.remove(entry)

        return _cancel

    def _validateStep1Async(
        self,
        values: Dict[str, Any],
        _token: RequestToken,
        on_done: Callable[[WizardValidationResult], None],
        on_error: Callable[[str], None],
    ) -> Optional[Callable[[], None]]:
        code = str(values.get("serviceCode") or "").strip().lower()
        inject_err = self.injectValErrorCheck.isChecked()
        hold = self.slowValidationCheck.isChecked()

        def _run() -> None:
            if inject_err:
                on_error(self._tr("err_injected_val"))
                return
            if code in _RESERVED_SERVICE_CODES:
                on_done(
                    WizardValidationResult(
                        ok=False,
                        fieldErrors={"serviceCode": self._tr("err_service_taken", code=code)},
                        summary=self._tr("err_service_summary"),
                    )
                )
                return
            on_done(WizardValidationResult(ok=True))

        return self._dispatchOrHold("validation-step1", _run, hold)

    def _validateStep2Async(
        self,
        values: Dict[str, Any],
        _token: RequestToken,
        on_done: Callable[[WizardValidationResult], None],
        on_error: Callable[[str], None],
    ) -> Optional[Callable[[], None]]:
        concurrency = int(values.get("maxConcurrency") or 0)
        inject_err = self.injectValErrorCheck.isChecked()
        hold = self.slowValidationCheck.isChecked()

        def _run() -> None:
            if inject_err:
                on_error(self._tr("err_injected_val"))
                return
            if concurrency > _MAX_QUOTA_CONCURRENCY:
                on_done(
                    WizardValidationResult(
                        ok=False,
                        fieldErrors={
                            "maxConcurrency": self._tr(
                                "err_quota_exceeded",
                                val=concurrency,
                                limit=_MAX_QUOTA_CONCURRENCY,
                            )
                        },
                        summary=self._tr("err_quota_summary"),
                    )
                )
                return
            on_done(WizardValidationResult(ok=True))

        return self._dispatchOrHold("validation-step2", _run, hold)

    def _handleSubmit(
        self,
        values: Dict[str, Any],
        idempotency_key: str,
        _token: RequestToken,
        on_success: Callable[[Any], None],
        on_error: Callable[[str], None],
    ) -> Optional[Callable[[], None]]:
        inject_err = self.injectSubmitErrorCheck.isChecked()
        hold = self.slowValidationCheck.isChecked()

        def _run() -> None:
            if inject_err:
                on_error(self._tr("err_injected_submit"))
                return
            self._submitCount += 1
            payload = copy.deepcopy(values)
            payload["idempotencyKey"] = idempotency_key
            self._submittedPayloads.append(payload)
            on_success(payload)

        return self._dispatchOrHold("submit", _run, hold)

    # ------------------------------------------------------------------
    # Toolbar & Public Test Helpers
    # ------------------------------------------------------------------
    def _onDuplicateSubmitClicked(self) -> None:
        self.wizard.submit()
        self._refreshTelemetry()

    def saveDraftSnapshot(self) -> WizardDraftSnapshot:
        """Capture and store the current wizard draft snapshot."""
        snap = self.wizard.exportDraftSnapshot()
        self._savedSnapshot = snap
        self._lastSnapshotStatus = self._tr("snap_saved", step=snap.stepIndex + 1)
        self._refreshTelemetry()
        return snap

    def clearForm(self) -> None:
        """Clear all draft values and return to step 0 without deleting saved snapshot."""
        self.wizard.clearDraft()
        self._lastSnapshotStatus = self._tr("snap_cleared")
        self._refreshTelemetry()

    def restoreDraftSnapshot(self) -> bool:
        """Restore the previously saved draft snapshot if present."""
        if self._savedSnapshot is None:
            self._lastSnapshotStatus = self._tr("snap_missing")
            self._refreshTelemetry()
            return False
        self.wizard.restoreDraftSnapshot(self._savedSnapshot)
        self._lastSnapshotStatus = self._tr("snap_restored", step=self._savedSnapshot.stepIndex + 1)
        self._refreshTelemetry()
        return True

    def savedSnapshot(self) -> Optional[WizardDraftSnapshot]:
        return self._savedSnapshot

    def submitCount(self) -> int:
        return self._submitCount

    def submittedPayloads(self) -> List[Dict[str, Any]]:
        return copy.deepcopy(self._submittedPayloads)

    def pendingCount(self) -> int:
        return len(self._pendingCallbacks)

    def flushPending(self) -> int:
        """Deterministically execute all held async callbacks in FIFO order."""
        items = list(self._pendingCallbacks)
        self._pendingCallbacks.clear()
        for _kind, fn in items:
            if self._disposed:
                break
            fn()
        self._refreshTelemetry()
        return len(items)

    def language(self) -> str:
        return self._lang

    def setLanguage(self, language: str) -> None:
        new_lang = _resolve_lang(language)
        if new_lang == self._lang:
            return
        self._lang = new_lang
        if self._lang == "zh_CN":
            self.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
        else:
            self.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        self._updateToolbarTexts()
        self._rebuildSteps(preserve_snapshot=True)
        self._refreshTelemetry()
        self.languageChanged.emit(self._lang)

    def toggleLanguage(self) -> None:
        self.setLanguage("en_US" if self._lang == "zh_CN" else "zh_CN")

    def _refreshTelemetry(self) -> None:
        text = self._tr(
            "telemetry",
            state=self.wizard.state(),
            submits=self._submitCount,
            stale=self.wizard.ignoredStaleCount(),
            dups=self.wizard.blockedDuplicateCount(),
            snap=self._lastSnapshotStatus,
        )
        self._telemetryLabel.setText(text)
        self._telemetryLabel.setAccessibleName(text)

    def dispose(self) -> None:
        """Cleanly cancel pending callbacks and dispose the embedded wizard."""
        if self._disposed:
            return
        self._disposed = True
        self._pendingCallbacks.clear()
        self.wizard.dispose()

    def shutdown(self) -> None:
        """Alias for ``dispose()`` matching sibling workflow demo conventions."""
        self.dispose()


class AsyncFormWizardDemoWindow(QWidget):
    """Standalone host window for ``AsyncFormWizardDemoPage``."""

    def __init__(
        self,
        *,
        language: Optional[str] = None,
        locale: Optional[QLocale] = None,
        showInfoBars: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("asyncFormWizardDemoWindow")
        self.page = AsyncFormWizardDemoPage(
            language=language,
            locale=locale,
            showInfoBars=showInfoBars,
            parent=self,
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.page, 1)
        self._updateWindowTitle()
        self.page.languageChanged.connect(lambda _lang: self._updateWindowTitle())
        self.resize(920, 660)

    def _updateWindowTitle(self) -> None:
        lang = self.page.language()
        self.setWindowTitle(_DEMO_STRINGS[lang]["win_title"])

    def dispose(self) -> None:
        self.page.dispose()

    def shutdown(self) -> None:
        self.page.shutdown()

    def closeEvent(self, event) -> None:
        self.dispose()
        super().closeEvent(event)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = AsyncFormWizardDemoWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
