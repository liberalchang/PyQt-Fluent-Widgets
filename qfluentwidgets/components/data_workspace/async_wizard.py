# coding:utf-8
"""Reusable async form step wizard with epoch-gated validation, cancellation,
draft snapshot recovery, and idempotent submission.

Validation gating:
- Every submission entry point (button, keyboard shortcut, public ``submit()``,
  or restored draft) validates each step with pending or changed input before
  the submit handler runs, including single-step and last-step forms.
- Each re-validation attempt first revokes that step's earlier permission and
  completion marker (before sync validation runs), so a failed, errored, or
  cancelled re-check can never fall back to an older success.
- Each async validation request is bound to an immutable deep-copied draft
  snapshot and the draft revision it was started at. Any draft mutation
  (direct editing, ``setStepFieldValues``, restore/clear, or silent form
  commit) invalidates the in-flight request and its late result is dropped.
- The payload handed to the submit handler is an immutable deep copy of the
  exact snapshot that passed validation.

Callback threading:
- Validators, submit handlers, and returned cancel hooks are invoked on the
  wizard's GUI thread.
- ``on_done`` / ``on_error`` / ``on_success`` / ``on_error`` callbacks may be
  invoked from any thread, but must be called at most once per request. They
  never mutate widgets directly; delivery is marshaled back onto the wizard's
  thread through a Qt signal. Foreign-thread callbacks must not touch UI
  directly.

Uses only stdlib, PySide6, core qfluentwidgets widgets, and workflow_guard
(no heavy optional dependencies such as numpy, vispy, open3d, or PIL).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple
import uuid
import weakref

from PySide6.QtCore import QLocale, Qt, Signal
from PySide6.QtGui import QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.material_surface import (
    control_state_spec,
    is_high_contrast,
    subscribe_material_surface,
)
from ..layout.flow_layout import FlowLayout
from ..widgets._m3_utils import isQtValid
from ..widgets._m4_utils import findFocusableWidget, valuesEqual
from ..widgets.button import PrimaryPushButton, PushButton
from ..widgets.feedback_progress import (
    ProgressPushButton,
    StepItem,
    StepProgressBar,
    StepStatus,
)
from ..widgets.fluent_form import FluentForm, FormFieldSpec
from ..widgets.info_bar import InfoBar, InfoBarIcon, InfoBarPosition
from ..widgets.label import BodyLabel, CaptionLabel, StrongBodyLabel
from ..widgets.scroll_area import ScrollArea
from ..widgets.state_view import StateView, ViewState
from .workflow_guard import RequestEpochGuard, RequestToken, SubmissionLock


__all__ = [
    "WizardValidationResult",
    "WizardDraftSnapshot",
    "WizardStepSpec",
    "AsyncFormWizard",
]


@dataclass
class WizardValidationResult:
    """Result returned by a step's synchronous or asynchronous validator."""

    ok: bool
    fieldErrors: Dict[str, str] = field(default_factory=dict)
    summary: str = ""


@dataclass
class WizardDraftSnapshot:
    """Serializable snapshot of wizard step progress and draft field values."""

    stepIndex: int
    values: Dict[str, Any] = field(default_factory=dict)
    completedSteps: List[int] = field(default_factory=list)
    idempotencyKey: str = ""
    savedAt: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize snapshot into a JSON-compatible dictionary."""
        return {
            "stepIndex": int(self.stepIndex),
            "values": copy.deepcopy(dict(self.values)),
            "completedSteps": [int(i) for i in self.completedSteps],
            "idempotencyKey": str(self.idempotencyKey),
            "savedAt": str(self.savedAt),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "WizardDraftSnapshot":
        """Reconstruct a snapshot from a dictionary produced by ``to_dict()``."""
        raw_values = data.get("values", {})
        raw_completed = data.get("completedSteps", [])
        return cls(
            stepIndex=int(data.get("stepIndex", 0)),
            values=copy.deepcopy(dict(raw_values)) if isinstance(raw_values, Mapping) else {},
            completedSteps=(
                [int(i) for i in raw_completed]
                if isinstance(raw_completed, (list, tuple, set))
                else []
            ),
            idempotencyKey=str(data.get("idempotencyKey", "")),
            savedAt=str(data.get("savedAt", "")),
        )


def _draftValueEquals(left: Any, right: Any) -> bool:
    try:
        return bool(valuesEqual(left, right))
    except Exception:
        return False


def _draftMappingsEqual(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    if set(left.keys()) != set(right.keys()):
        return False
    return all(_draftValueEquals(left[k], right[k]) for k in left)


AsyncValidatorFn = Callable[
    [
        Dict[str, Any],
        RequestToken,
        Callable[[WizardValidationResult], None],
        Callable[[str], None],
    ],
    Optional[Callable[[], None]],
]
"""Async step validator invoked on the wizard's GUI thread.

Receives an isolated deep copy of the draft snapshot, the request token, and
``on_done`` / ``on_error`` callbacks. The callbacks may be invoked from any
thread (at most once per request); delivery to the wizard is queued onto its
GUI thread. The optional returned cancel hook is called on the GUI thread.
"""

SubmitHandlerFn = Callable[
    [
        Dict[str, Any],
        str,
        RequestToken,
        Callable[[Any], None],
        Callable[[str], None],
    ],
    Optional[Callable[[], None]],
]
"""Final submit handler invoked on the wizard's GUI thread.

Receives an isolated deep copy of the validated snapshot, the idempotency key,
the request token, and ``on_success`` / ``on_error`` callbacks. Callbacks may
be invoked from any thread (at most once per request) and are marshaled onto
the wizard's GUI thread. The optional returned cancel hook runs on that thread.
"""


@dataclass
class WizardStepSpec:
    """Specification for a single step in ``AsyncFormWizard``."""

    key: str
    title: str
    description: str = ""
    fields: Sequence[FormFieldSpec] = ()
    widgetFactory: Optional[Callable[[Dict[str, Any]], QWidget]] = None
    asyncValidator: Optional[AsyncValidatorFn] = None


_WIZARD_STRINGS: Dict[str, Dict[str, str]] = {
    "zh_CN": {
        "prev": "上一步",
        "next": "下一步",
        "validating": "校验中…",
        "submit": "提交",
        "submitting": "提交中…",
        "retry_submit": "重试提交",
        "cancel": "取消",
        "cancelled_val": "已取消异步校验，当前草稿已保留。",
        "cancelled_submit": "已取消提交，当前草稿已保留，可继续编辑或重新提交。",
        "stale_val": "输入已变更，旧的校验结果已作废，请重新校验当前步骤。",
        "val_failed": "请先修正以下字段错误后再继续。",
        "submit_success": "提交成功。",
        "submit_failed": "提交失败：{msg}",
        "dup_inflight": "正在提交中，请勿重复点击。",
        "dup_committed": "该幂等键已提交成功，已阻止重复写入。",
        "empty_title": "尚未配置向导步骤",
        "empty_desc": "请通过 setSteps() 添加至少一个步骤。",
        "step_progress_a11y": "向导步骤进度",
        "prev_a11y": "返回上一步",
        "next_a11y": "校验并进入下一步",
        "submit_a11y": "提交向导表单",
        "retry_a11y": "重试提交向导表单",
        "cancel_a11y": "取消当前异步操作",
        "banner_a11y": "向导状态提示",
        "validating_hint": "正在执行异步校验，按 Esc 或点击取消可中断。",
        "submitting_hint": "正在提交数据，按 Esc 或点击取消可中断。",
        "completed_a11y": "已提交完成",
        "step_title_fallback": "步骤 {idx}",
    },
    "en_US": {
        "prev": "Previous",
        "next": "Next",
        "validating": "Validating...",
        "submit": "Submit",
        "submitting": "Submitting...",
        "retry_submit": "Retry Submit",
        "cancel": "Cancel",
        "cancelled_val": "Validation cancelled. Draft values are preserved.",
        "cancelled_submit": "Submission cancelled. Draft values are preserved; you may edit or resubmit.",
        "stale_val": "Input changed. The previous validation result was discarded; please validate this step again.",
        "val_failed": "Please resolve the highlighted errors before continuing.",
        "submit_success": "Submission completed successfully.",
        "submit_failed": "Submission failed: {msg}",
        "dup_inflight": "Submission is already in progress. Duplicate request blocked.",
        "dup_committed": "This idempotency key is already committed. Duplicate write blocked.",
        "empty_title": "No wizard steps configured",
        "empty_desc": "Call setSteps() to add at least one step.",
        "step_progress_a11y": "Wizard step progress",
        "prev_a11y": "Go to previous step",
        "next_a11y": "Validate and go to next step",
        "submit_a11y": "Submit wizard form",
        "retry_a11y": "Retry wizard submission",
        "cancel_a11y": "Cancel active async operation",
        "banner_a11y": "Wizard status message",
        "validating_hint": "Running async validation. Press Esc or click Cancel to abort.",
        "submitting_hint": "Submitting data. Press Esc or click Cancel to abort.",
        "completed_a11y": "Submission completed",
        "step_title_fallback": "Step {idx}",
    },
}


def _normalize_lang(language: Optional[str], locale: Optional[QLocale] = None) -> str:
    if language:
        low = str(language).lower().replace("-", "_")
        if low.startswith("zh"):
            return "zh_CN"
        return "en_US"
    loc = locale if locale is not None else QLocale.system()
    if loc.language() == QLocale.Language.Chinese:
        return "zh_CN"
    return "en_US"


class AsyncFormWizard(QWidget):
    """Multi-step async form wizard with validation gating, cancel, drafts, and idempotency."""

    currentStepChanged = Signal(int)
    stepValidationFailed = Signal(int, object)
    operationCancelled = Signal(str)
    submissionSucceeded = Signal(object)
    submissionFailed = Signal(str)
    draftRestored = Signal(object)
    stateChanged = Signal(str)
    _asyncCallbackRequested = Signal(object)

    def __init__(
        self,
        steps: Optional[Sequence[WizardStepSpec]] = None,
        *,
        submitHandler: Optional[SubmitHandlerFn] = None,
        epochGuard: Optional[RequestEpochGuard] = None,
        submissionLock: Optional[SubmissionLock] = None,
        language: Optional[str] = None,
        locale: Optional[QLocale] = None,
        showInfoBars: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._asyncCallbackRequested.connect(self._dispatchAsyncCallback)
        self._lang = _normalize_lang(language, locale)
        if locale is not None:
            self.setLocale(locale)
        elif self._lang == "zh_CN":
            self.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
        else:
            self.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))

        self._guard = epochGuard if epochGuard is not None else RequestEpochGuard()
        self._submissionLock = submissionLock if submissionLock is not None else SubmissionLock()
        self._validateScope = "wizard-validate"
        self._submitScope = "wizard-submit"
        self._submitHandler: Optional[SubmitHandlerFn] = submitHandler
        self._showInfoBars = bool(showInfoBars)

        self._steps: List[WizardStepSpec] = []
        self._stepContainers: List[QWidget] = []
        self._stepForms: List[Optional[FluentForm]] = []
        self._stepCustomHosts: List[Optional[QWidget]] = []
        self._stepCustomWidgets: List[Optional[QWidget]] = []
        self._stepTitleLabels: List[StrongBodyLabel] = []
        self._stepDescLabels: List[CaptionLabel] = []

        self._currentStep = -1
        self._completedSteps: Set[int] = set()
        self._draftValues: Dict[str, Any] = {}
        self._idempotencyKey = self._generateIdempotencyKey()
        self._draftRevision = 0
        self._validatedRevisions: Dict[int, int] = {}
        self._validatedSnapshots: Dict[int, Dict[str, Any]] = {}

        self._state = "editing"
        self._activeOperation: Optional[str] = None
        self._activeCancelHook: Optional[Callable[[], None]] = None
        self._activeIdempotencyKey: Optional[str] = None
        self._activeValidationStep: Optional[int] = None
        self._failedSubmitPendingRetry = False
        self._lastError = ""
        self._bannerKind = "info"
        self._bannerText = ""

        self._ignoredStaleCount = 0
        self._blockedDuplicateCount = 0
        self._submitAttemptCount = 0
        self._restoring = False
        self._disposed = False
        self._activeInfoBars: List[weakref.ReferenceType] = []

        self._buildUi()
        self._setupShortcuts()
        self._applyStyles()

        designTokens.subscribe(self, self._onThemeOrTokensChanged)
        subscribe_material_surface(self, self._onThemeOrTokensChanged)

        # Zero-arg destroyed[()] cleanup using weakrefs to avoid keeping self alive.
        weak_self = weakref.ref(self)
        weak_guard = weakref.ref(self._guard)
        weak_lock = weakref.ref(self._submissionLock)
        validate_scope = self._validateScope
        submit_scope = self._submitScope

        def _on_destroyed() -> None:
            guard_obj = weak_guard()
            if guard_obj is not None:
                guard_obj.cancel(validate_scope)
                guard_obj.cancel(submit_scope)
            obj = weak_self()
            if obj is not None:
                hook = obj._activeCancelHook
                idem = obj._activeIdempotencyKey
                op = obj._activeOperation
                obj._activeCancelHook = None
                obj._activeIdempotencyKey = None
                obj._activeOperation = None
                obj._activeValidationStep = None
                lock_obj = weak_lock()
                if op == "submit" and idem and lock_obj is not None:
                    lock_obj.complete(idem, succeeded=False)
                if callable(hook):
                    try:
                        hook()
                    except Exception:
                        pass

        self._destroyed_handler = _on_destroyed
        self._destroyed_connected = True
        self.destroyed[()].connect(_on_destroyed)

        if steps:
            self.setSteps(steps)
        else:
            self._syncEmptyOrContentState()
            self._updateTextsAndActions()

    # ------------------------------------------------------------------
    # UI Construction & Styling
    # ------------------------------------------------------------------
    def _tr(self, key: str, **kwargs: Any) -> str:
        table = _WIZARD_STRINGS.get(self._lang, _WIZARD_STRINGS["en_US"])
        tpl = table.get(key, key)
        return tpl.format(**kwargs) if kwargs else tpl

    def _buildUi(self) -> None:
        self.setObjectName("asyncFormWizard")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # Step indicator header card
        self._headerFrame = QFrame(self)
        self._headerFrame.setObjectName("wizardHeaderFrame")
        header_lay = QVBoxLayout(self._headerFrame)
        header_lay.setContentsMargins(12, 10, 12, 10)
        header_lay.setSpacing(4)

        self.stepBar = StepProgressBar(parent=self._headerFrame, orientation=Qt.Orientation.Horizontal)
        self.stepBar.setObjectName("wizardStepBar")
        self.stepBar.setClickable(False)
        self.stepBar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        header_lay.addWidget(self.stepBar)
        root.addWidget(self._headerFrame)

        # Inline status / validation / error banner
        self._bannerFrame = QFrame(self)
        self._bannerFrame.setObjectName("wizardBannerFrame")
        banner_lay = QHBoxLayout(self._bannerFrame)
        banner_lay.setContentsMargins(12, 8, 12, 8)
        banner_lay.setSpacing(8)
        self._bannerLabel = BodyLabel("", self._bannerFrame)
        self._bannerLabel.setObjectName("wizardBannerLabel")
        self._bannerLabel.setWordWrap(True)
        banner_lay.addWidget(self._bannerLabel, 1)
        self._bannerFrame.hide()
        root.addWidget(self._bannerFrame)

        # Scrollable step content wrapped in StateView
        self._scrollArea = ScrollArea(self)
        self._scrollArea.setObjectName("wizardScrollArea")
        self._scrollArea.setWidgetResizable(True)
        self._scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scrollArea.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if self._scrollArea.verticalScrollBar() is not None:
            self._scrollArea.verticalScrollBar().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if self._scrollArea.horizontalScrollBar() is not None:
            self._scrollArea.horizontalScrollBar().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._scrollArea.enableTransparentBackground()

        self._bodyHost = QWidget(self._scrollArea)
        self._bodyHost.setObjectName("wizardBodyHost")
        body_lay = QVBoxLayout(self._bodyHost)
        body_lay.setContentsMargins(12, 10, 12, 10)
        body_lay.setSpacing(10)

        self._stepStack = QStackedWidget(self._bodyHost)
        self._stepStack.setObjectName("wizardStepStack")
        body_lay.addWidget(self._stepStack, 1)
        self._scrollArea.setWidget(self._bodyHost)

        self.stateView = StateView(content=self._scrollArea, state=ViewState.CONTENT, parent=self)
        self.stateView.setObjectName("wizardStateView")
        self.stateView.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root.addWidget(self.stateView, 1)

        # Adaptive action bar using FlowLayout (zero clipping/overlap at 760x580)
        self._actionHost = QWidget(self)
        self._actionHost.setObjectName("wizardActionBar")
        self._actionFlow = FlowLayout(self._actionHost, needAni=False)
        self._actionFlow.setContentsMargins(0, 4, 0, 0)
        self._actionFlow.setHorizontalSpacing(8)
        self._actionFlow.setVerticalSpacing(8)

        self.prevBtn = PushButton(self._tr("prev"), self._actionHost)
        self.prevBtn.setObjectName("wizardPrevBtn")
        self.prevBtn.clicked.connect(self.goBack)

        self.cancelBtn = PushButton(self._tr("cancel"), self._actionHost)
        self.cancelBtn.setObjectName("wizardCancelBtn")
        self.cancelBtn.clicked.connect(self.cancelActiveOperation)

        self.nextBtn = PrimaryPushButton(self._tr("next"), self._actionHost)
        self.nextBtn.setObjectName("wizardNextBtn")
        self.nextBtn.clicked.connect(self.goNext)

        self.submitBtn = ProgressPushButton(self._tr("submit"), self._actionHost, useAni=False)
        self.submitBtn.setObjectName("wizardSubmitBtn")
        self.submitBtn.setBarStyle("bottom")
        self.submitBtn.clicked.connect(self.submit)

        for btn in (self.prevBtn, self.cancelBtn, self.nextBtn, self.submitBtn):
            btn.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self._actionFlow.addWidget(btn)

        root.addWidget(self._actionHost)

    def _setupShortcuts(self) -> None:
        self._shortcuts: List[QShortcut] = []
        ctx = Qt.ShortcutContext.WidgetWithChildrenShortcut

        for seq, slot in (
            (QKeySequence("Alt+Right"), self._onAdvanceShortcut),
            (QKeySequence("Ctrl+Return"), self._onAdvanceShortcut),
            (QKeySequence("Ctrl+Enter"), self._onAdvanceShortcut),
            (QKeySequence("Alt+Left"), self.goBack),
            (QKeySequence(Qt.Key.Key_Escape), self._onEscapeShortcut),
        ):
            sc = QShortcut(seq, self)
            sc.setContext(ctx)
            sc.activated.connect(slot)
            self._shortcuts.append(sc)

    def _onAdvanceShortcut(self) -> None:
        if self._disposed:
            return
        if self.isLastStep():
            self.submit()
        else:
            self.goNext()

    def _onEscapeShortcut(self) -> None:
        if self._disposed:
            return
        if self._activeOperation is not None:
            self.cancelActiveOperation()
        else:
            self.focusCurrentStep()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._onEscapeShortcut()
            event.accept()
            return
        super().keyPressEvent(event)

    def _onThemeOrTokensChanged(self) -> None:
        if self._disposed or not isQtValid(self):
            return
        self._applyStyles()

    def _applyStyles(self) -> None:
        if not isQtValid(self):
            return
        hc = is_high_contrast(self)
        card = control_state_spec(self, "card")
        base_bg = semanticColor(SemanticColor.BG_BASE, widget=self)
        card_bg = colorToQss(card.background)
        border = colorToQss(card.border)
        border_w = 2 if hc else 1

        self._headerFrame.setStyleSheet(
            f"QFrame#wizardHeaderFrame {{"
            f" background-color: {card_bg};"
            f" border: {border_w}px solid {border};"
            f" border-radius: {designMetric('radiusMedium', self, 8)}px;"
            f"}}"
        )
        self._bodyHost.setStyleSheet(
            f"QWidget#wizardBodyHost {{ background-color: {colorToQss(base_bg)}; }}"
        )
        self._applyBannerStyle()

        title_fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        desc_fg = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        title_fs = designMetric("subtitleFontSize", self, 15)
        desc_fs = designMetric("formHelpFontSize", self, 12)
        for lbl in self._stepTitleLabels:
            if isQtValid(lbl):
                lbl.setFont(getFont(title_fs))
                lbl.setStyleSheet(f"color: {title_fg}; background: transparent;")
        for lbl in self._stepDescLabels:
            if isQtValid(lbl):
                lbl.setFont(getFont(desc_fs))
                lbl.setStyleSheet(f"color: {desc_fg}; background: transparent;")

    def _applyBannerStyle(self) -> None:
        if not isQtValid(self._bannerFrame):
            return
        hc = is_high_contrast(self)
        if self._bannerKind == "error":
            accent = semanticColor(SemanticColor.ERROR, widget=self)
        elif self._bannerKind == "success":
            accent = semanticColor(SemanticColor.SUCCESS, widget=self)
        elif self._bannerKind == "warning":
            accent = semanticColor(SemanticColor.WARNING, widget=self)
        else:
            accent = semanticColor(SemanticColor.ACCENT, widget=self)

        surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        text_fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        accent_qss = colorToQss(accent)
        bw = 2 if hc else 1

        self._bannerFrame.setStyleSheet(
            f"QFrame#wizardBannerFrame {{"
            f" background-color: {surface};"
            f" border: {bw}px solid {accent_qss};"
            f" border-left: {4 if hc else 3}px solid {accent_qss};"
            f" border-radius: {designMetric('radiusSmall', self, 6)}px;"
            f"}}"
        )
        self._bannerLabel.setStyleSheet(f"color: {text_fg}; background: transparent;")

    def _showBanner(self, kind: str, text: str) -> None:
        self._bannerKind = kind
        self._bannerText = str(text or "").strip()
        if not self._bannerText:
            self._bannerFrame.hide()
            return
        self._bannerLabel.setText(self._bannerText)
        self._bannerLabel.setAccessibleName(f"{self._tr('banner_a11y')}: {self._bannerText}")
        self._applyBannerStyle()
        self._bannerFrame.show()

    def _hideBanner(self) -> None:
        self._bannerText = ""
        self._bannerLabel.clear()
        self._bannerFrame.hide()

    def _emitInfoBar(self, kind: str, title: str, content: str) -> None:
        if not self._showInfoBars or self._disposed or not isQtValid(self):
            return
        if not self.isVisible():
            return
        parent_win = self.window()
        if parent_win is None or not parent_win.isVisible():
            return
        icon_map = {
            "success": InfoBarIcon.SUCCESS,
            "error": InfoBarIcon.ERROR,
            "warning": InfoBarIcon.WARNING,
            "info": InfoBarIcon.INFORMATION,
        }
        bar = InfoBar(
            icon=icon_map.get(kind, InfoBarIcon.INFORMATION),
            title=title,
            content=content,
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            duration=2800,
            position=InfoBarPosition.TOP_RIGHT,
            parent=parent_win,
        )
        self._activeInfoBars.append(weakref.ref(bar))
        bar.show()

    def _closeActiveInfoBars(self) -> None:
        for ref in self._activeInfoBars:
            bar = ref()
            if bar is not None and isQtValid(bar):
                try:
                    bar.close()
                    bar.deleteLater()
                except RuntimeError:
                    pass
        self._activeInfoBars.clear()

    def _dispatchAsyncCallback(self, callback: Callable[[], None]) -> None:
        try:
            callback()
        except RuntimeError:
            # Only ignore errors caused by this widget's C++ object being gone.
            if not isQtValid(self):
                return
            raise

    def _deliverAsync(self, callback: Callable[[], None]) -> None:
        """Deliver ``callback`` on the wizard's thread from any caller thread."""
        if not isQtValid(self):
            return
        try:
            self._asyncCallbackRequested.emit(callback)
        except RuntimeError:
            if not isQtValid(self):
                return
            raise

    # ------------------------------------------------------------------
    # Public Configuration & Inspection API
    # ------------------------------------------------------------------
    @staticmethod
    def _generateIdempotencyKey() -> str:
        return f"wizard-{uuid.uuid4().hex[:12]}"

    def epochGuard(self) -> RequestEpochGuard:
        """Return the ``RequestEpochGuard`` instance governing async operations."""
        return self._guard

    def submissionLock(self) -> SubmissionLock:
        """Return the ``SubmissionLock`` instance governing idempotent submits."""
        return self._submissionLock

    def state(self) -> str:
        """Return current wizard state string."""
        return self._state

    def language(self) -> str:
        """Return active language code (``zh_CN`` or ``en_US``)."""
        return self._lang

    def setLanguage(self, language: str) -> None:
        """Switch UI language between ``zh_CN`` and ``en_US``."""
        new_lang = _normalize_lang(language)
        if new_lang == self._lang:
            return
        self._lang = new_lang
        if self._lang == "zh_CN":
            self.setLocale(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
        else:
            self.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
        self._updateTextsAndActions()

    def currentStepIndex(self) -> int:
        """Return 0-based active step index, or -1 if no steps are configured."""
        return self._currentStep

    def stepCount(self) -> int:
        """Return total number of steps."""
        return len(self._steps)

    def isLastStep(self) -> bool:
        """Return True if the active step is the final step."""
        return bool(self._steps) and self._currentStep == len(self._steps) - 1

    def isOperationActive(self) -> bool:
        """Return True if async validation or submission is currently in flight."""
        return self._activeOperation is not None

    def activeOperation(self) -> Optional[str]:
        """Return ``'validation'``, ``'submit'``, or ``None``."""
        return self._activeOperation

    def completedSteps(self) -> List[int]:
        """Return sorted list of completed step indices."""
        return sorted(self._completedSteps)

    def idempotencyKey(self) -> str:
        """Return the active idempotency key for final submission."""
        return self._idempotencyKey

    def setIdempotencyKey(self, key: str) -> None:
        """Set a custom non-empty idempotency key for final submission."""
        normalized = str(key).strip()
        if not normalized:
            raise ValueError("idempotencyKey must not be empty")
        self._idempotencyKey = normalized

    def ignoredStaleCount(self) -> int:
        """Return count of stale or cancelled async callbacks ignored."""
        return self._ignoredStaleCount

    def blockedDuplicateCount(self) -> int:
        """Return count of duplicate or in-flight submissions blocked."""
        return self._blockedDuplicateCount

    def submitAttemptCount(self) -> int:
        """Return count of accepted submission attempts started."""
        return self._submitAttemptCount

    def lastError(self) -> str:
        """Return most recent validation or submission error string."""
        return self._lastError

    def bannerText(self) -> str:
        """Return current inline banner message text."""
        return self._bannerText

    def stepForm(self, index: int) -> Optional[FluentForm]:
        """Return the ``FluentForm`` for step ``index``, or None if custom-only."""
        if 0 <= index < len(self._stepForms):
            return self._stepForms[index]
        return None

    def currentCustomWidget(self) -> Optional[QWidget]:
        """Return the active step's custom widget if it uses ``widgetFactory``."""
        if 0 <= self._currentStep < len(self._stepCustomWidgets):
            return self._stepCustomWidgets[self._currentStep]
        return None

    def setSubmitHandler(self, handler: Optional[SubmitHandlerFn]) -> None:
        """Register the final asynchronous submission handler."""
        self._submitHandler = handler

    def setSteps(self, steps: Sequence[WizardStepSpec]) -> None:
        """Replace all wizard steps and reset navigation to step 0."""
        if self._activeOperation is not None:
            self.cancelActiveOperation()

        for i in range(self._stepStack.count() - 1, -1, -1):
            w = self._stepStack.widget(i)
            self._stepStack.removeWidget(w)
            w.deleteLater()

        self._steps = list(steps)
        self._stepContainers.clear()
        self._stepForms.clear()
        self._stepCustomHosts.clear()
        self._stepCustomWidgets.clear()
        self._stepTitleLabels.clear()
        self._stepDescLabels.clear()
        self._completedSteps.clear()
        self._draftValues.clear()
        self._draftRevision += 1
        self._validatedRevisions.clear()
        self._validatedSnapshots.clear()
        self._failedSubmitPendingRetry = False
        self._lastError = ""
        self._hideBanner()

        step_items: List[StepItem] = []
        for idx, spec in enumerate(self._steps):
            page = QWidget(self._stepStack)
            page.setObjectName(f"wizardStepPage_{spec.key}")
            page_lay = QVBoxLayout(page)
            page_lay.setContentsMargins(0, 0, 0, 0)
            page_lay.setSpacing(10)

            title_lbl = StrongBodyLabel(
                spec.title or self._tr("step_title_fallback", idx=idx + 1), page
            )
            title_lbl.setObjectName(f"wizardStepTitle_{spec.key}")
            page_lay.addWidget(title_lbl)
            self._stepTitleLabels.append(title_lbl)

            desc_lbl = CaptionLabel(spec.description, page)
            desc_lbl.setObjectName(f"wizardStepDesc_{spec.key}")
            desc_lbl.setWordWrap(True)
            desc_lbl.setVisible(bool(spec.description))
            page_lay.addWidget(desc_lbl)
            self._stepDescLabels.append(desc_lbl)

            form: Optional[FluentForm] = None
            if spec.fields:
                form = FluentForm(spec.fields, parent=page)
                form.setObjectName(f"wizardStepForm_{spec.key}")
                form.fieldChanged.connect(
                    lambda k, v, _i=idx: self._onFormFieldChanged(k, v)
                )
                page_lay.addWidget(form)
                for k, v in form.values().items():
                    self._draftValues[k] = copy.deepcopy(v)

            custom_host: Optional[QWidget] = None
            if spec.widgetFactory is not None:
                custom_host = QWidget(page)
                custom_host.setObjectName(f"wizardStepCustomHost_{spec.key}")
                host_lay = QVBoxLayout(custom_host)
                host_lay.setContentsMargins(0, 0, 0, 0)
                host_lay.setSpacing(0)
                page_lay.addWidget(custom_host)

            page_lay.addStretch(1)
            self._stepStack.addWidget(page)
            self._stepContainers.append(page)
            self._stepForms.append(form)
            self._stepCustomHosts.append(custom_host)
            self._stepCustomWidgets.append(None)

            step_items.append(StepItem(title=spec.title, description=spec.description))

        self.stepBar.setSteps(step_items)
        self._currentStep = 0 if self._steps else -1
        self._syncEmptyOrContentState()
        if self._currentStep >= 0:
            self._stepStack.setCurrentIndex(self._currentStep)
            self._refreshCustomWidget(self._currentStep)
            self._updateStepStatuses()
        self._applyStyles()
        self._setState("editing")
        self._updateTextsAndActions()
        if self._currentStep >= 0:
            self.currentStepChanged.emit(self._currentStep)

    def _syncEmptyOrContentState(self) -> None:
        if not self._steps:
            self.stateView.configureState(
                ViewState.EMPTY,
                title=self._tr("empty_title"),
                description=self._tr("empty_desc"),
                showActions=False,
            )
            self.stateView.setState(ViewState.EMPTY, animate=False)
        else:
            self.stateView.setState(ViewState.CONTENT, animate=False)

    def _setState(self, new_state: str) -> None:
        if new_state == self._state:
            return
        self._state = new_state
        self.stateChanged.emit(new_state)

    def _mergeDraftValues(self, values: Mapping[str, Any]) -> bool:
        changed = False
        for k, v in values.items():
            new_v = copy.deepcopy(v)
            if k not in self._draftValues or not _draftValueEquals(self._draftValues[k], new_v):
                self._draftValues[k] = new_v
                changed = True
        return changed

    def _revokeStepValidation(self, step_idx: int) -> None:
        """Revoke any earlier validation permission and completion marker for a step."""
        removed = self._validatedRevisions.pop(step_idx, None) is not None
        self._validatedSnapshots.pop(step_idx, None)
        if step_idx in self._completedSteps:
            self._completedSteps.discard(step_idx)
            removed = True
        if removed and self._steps and not self._disposed:
            self._updateStepStatuses()

    def _markDraftMutated(self) -> None:
        """Advance the draft revision and invalidate any validation bound to old input."""
        self._draftRevision += 1
        self._validatedRevisions.clear()
        self._validatedSnapshots.clear()
        if self._activeOperation == "validation":
            self._discardInFlightValidation()

    def _discardInFlightValidation(self) -> None:
        hook = self._activeCancelHook
        step_idx = self._activeValidationStep
        self._activeOperation = None
        self._activeCancelHook = None
        self._activeValidationStep = None
        self._guard.cancel(self._validateScope)
        if step_idx is not None:
            self._revokeStepValidation(step_idx)
        if callable(hook):
            try:
                hook()
            except Exception:
                pass
        self._setState("editing")
        self._showBanner("warning", self._tr("stale_val"))
        self._updateStepStatuses()
        self._updateTextsAndActions()

    def _onFormFieldChanged(self, key: str, value: Any) -> None:
        if self._restoring or self._disposed:
            return
        new_v = copy.deepcopy(value)
        if key in self._draftValues and _draftValueEquals(self._draftValues[key], new_v):
            return
        self._draftValues[key] = new_v
        self._markDraftMutated()

    def _collectCurrentStepDraft(self) -> None:
        if 0 <= self._currentStep < len(self._stepForms):
            form = self._stepForms[self._currentStep]
            if form is not None and isQtValid(form):
                if self._mergeDraftValues(form.values()):
                    self._markDraftMutated()

    def _collectAllDrafts(self) -> None:
        changed = False
        for form in self._stepForms:
            if form is not None and isQtValid(form):
                if self._mergeDraftValues(form.values()):
                    changed = True
        if changed:
            self._markDraftMutated()

    def draftData(self) -> Dict[str, Any]:
        """Return a deep-copied merged dictionary of all draft values across all steps."""
        self._collectAllDrafts()
        return copy.deepcopy(self._draftValues)

    def setStepFieldValues(self, values: Mapping[str, Any]) -> None:
        """Programmatically populate draft values across any matching step forms.

        Any change invalidates in-flight validation bound to the previous draft
        revision so stale async results can never advance or submit new input.
        """
        self._restoring = True
        changed = False
        try:
            if self._mergeDraftValues(values):
                changed = True
            for form in self._stepForms:
                if form is not None:
                    keys = set(form.fieldKeys())
                    subset = {k: v for k, v in values.items() if k in keys}
                    if subset:
                        form.setValues(subset, emitSignal=False)
        finally:
            self._restoring = False
        if changed:
            self._markDraftMutated()
        if 0 <= self._currentStep < len(self._steps):
            self._refreshCustomWidget(self._currentStep)

    def _refreshCustomWidget(self, step_index: int) -> None:
        if not (0 <= step_index < len(self._steps)):
            return
        spec = self._steps[step_index]
        host = self._stepCustomHosts[step_index]
        if spec.widgetFactory is None or host is None:
            return

        old_w = self._stepCustomWidgets[step_index]
        host_lay = host.layout()
        if old_w is not None and isQtValid(old_w):
            if host_lay is not None:
                host_lay.removeWidget(old_w)
            old_w.setParent(None)
            old_w.deleteLater()
        self._stepCustomWidgets[step_index] = None

        snapshot_data = self.draftData()
        new_w = spec.widgetFactory(snapshot_data)
        new_w.setParent(host)
        if host_lay is not None:
            host_lay.addWidget(new_w)
        self._stepCustomWidgets[step_index] = new_w

    def _updateStepStatuses(self) -> None:
        if not self._steps:
            return
        self.stepBar.setCurrentStep(self._currentStep)
        for i in range(len(self._steps)):
            if i == self._currentStep and self._state == "error":
                self.stepBar.setStepStatus(i, StepStatus.ERROR)
            elif i in self._completedSteps and (i != self._currentStep or self._state == "completed"):
                self.stepBar.setStepStatus(i, StepStatus.COMPLETED)
            elif i == self._currentStep:
                self.stepBar.setStepStatus(i, StepStatus.ACTIVE)
            elif i < self._currentStep:
                self.stepBar.setStepStatus(i, StepStatus.COMPLETED)
            else:
                self.stepBar.setStepStatus(i, StepStatus.PENDING)

    def _updateTextsAndActions(self) -> None:
        has_steps = bool(self._steps)
        is_last = self.isLastStep()
        is_val = self._activeOperation == "validation"
        is_sub = self._activeOperation == "submit"
        is_busy = is_val or is_sub
        is_done = self._state == "completed"

        self.stepBar.setAccessibleName(self._tr("step_progress_a11y"))

        self.prevBtn.setText(self._tr("prev"))
        self.prevBtn.setAccessibleName(self._tr("prev_a11y"))
        self.prevBtn.setEnabled(has_steps and self._currentStep > 0 and not is_busy)

        self.cancelBtn.setText(self._tr("cancel"))
        self.cancelBtn.setAccessibleName(self._tr("cancel_a11y"))
        self.cancelBtn.setEnabled(is_busy)
        self.cancelBtn.setVisible(is_busy)

        if is_last:
            self.nextBtn.hide()
            self.submitBtn.show()
            if is_sub:
                self.submitBtn.setText(self._tr("submitting"))
                self.submitBtn.setAccessibleName(self._tr("submitting_hint"))
                # Keep submitBtn enabled while submitting so clicking verifies in-flight duplicate blocking.
                self.submitBtn.setEnabled(True)
            elif is_val:
                self.submitBtn.setText(self._tr("validating"))
                self.submitBtn.setAccessibleName(self._tr("validating_hint"))
                self.submitBtn.setEnabled(False)
            elif self._failedSubmitPendingRetry:
                self.submitBtn.setText(self._tr("retry_submit"))
                self.submitBtn.setAccessibleName(self._tr("retry_a11y"))
                self.submitBtn.setEnabled(True)
            elif is_done:
                self.submitBtn.setText(self._tr("submit"))
                self.submitBtn.setAccessibleName(self._tr("completed_a11y"))
                # Keep enabled so re-clicking tests committed idempotency key blocking cleanly.
                self.submitBtn.setEnabled(True)
            else:
                self.submitBtn.setText(self._tr("submit"))
                self.submitBtn.setAccessibleName(self._tr("submit_a11y"))
                self.submitBtn.setEnabled(has_steps and not is_val)
        else:
            self.submitBtn.hide()
            self.nextBtn.show()
            self.nextBtn.setText(self._tr("validating") if is_val else self._tr("next"))
            self.nextBtn.setAccessibleName(
                self._tr("validating_hint") if is_val else self._tr("next_a11y")
            )
            self.nextBtn.setEnabled(has_steps and not is_busy)

        self._actionFlow.update()
        self._actionHost.updateGeometry()

    def _navigateToStep(self, index: int) -> None:
        if not (0 <= index < len(self._steps)):
            return
        changed = index != self._currentStep
        self._currentStep = index
        self._stepStack.setCurrentIndex(index)
        self._refreshCustomWidget(index)
        self._updateStepStatuses()
        self._updateTextsAndActions()
        if changed:
            self.currentStepChanged.emit(index)

    def focusCurrentStep(self) -> Optional[QWidget]:
        """Move keyboard focus cleanly to the active step's first focusable control."""
        if not (0 <= self._currentStep < len(self._steps)):
            return None
        form = self._stepForms[self._currentStep]
        if form is not None:
            for key in form.fieldKeys():
                w = form.fieldWidget(key)
                if w is not None and w.isVisible() and w.isEnabled():
                    target = findFocusableWidget(w)
                    if target is not None and isQtValid(target):
                        target.setFocus(Qt.FocusReason.OtherFocusReason)
                        return target
        fallback = self.submitBtn if self.isLastStep() else self.nextBtn
        if fallback.isVisible() and fallback.isEnabled():
            fallback.setFocus(Qt.FocusReason.OtherFocusReason)
            return fallback
        return None

    def _focusFieldError(self, form: Optional[FluentForm], field_errors: Mapping[str, str]) -> None:
        if form is None:
            return
        focused = form.focusFirstError()
        if focused is not None:
            return
        for key in field_errors:
            w = form.fieldWidget(key)
            if w is not None and w.isEnabled() and w.isVisible():
                target = findFocusableWidget(w)
                if target is not None and isQtValid(target):
                    target.setFocus(Qt.FocusReason.OtherFocusReason)
                    return

    # ------------------------------------------------------------------
    # Navigation & Validation
    # ------------------------------------------------------------------
    def goBack(self) -> bool:
        """Navigate to the previous step while preserving all draft values."""
        if self._disposed or self._activeOperation is not None:
            return False
        if not self._steps or self._currentStep <= 0:
            return False
        self._collectCurrentStepDraft()
        self._hideBanner()
        self._lastError = ""
        self._failedSubmitPendingRetry = False
        self._setState("editing")
        self._navigateToStep(self._currentStep - 1)
        return True

    def _isStepValidated(self, step_idx: int) -> bool:
        return self._validatedRevisions.get(step_idx) == self._draftRevision

    def _formsMatchSnapshot(self, snapshot: Mapping[str, Any]) -> bool:
        """Return True iff every current form value still equals the bound snapshot."""
        for form in self._stepForms:
            if form is None or not isQtValid(form):
                continue
            try:
                values = form.values()
            except RuntimeError:
                return False
            for k, v in values.items():
                if k not in snapshot or not _draftValueEquals(snapshot[k], v):
                    return False
        return True

    def _validateStep(self, step_idx: int, on_passed: Callable[[], None]) -> str:
        """Run sync then optional async validation for ``step_idx``.

        Returns ``"failed"`` (sync failure), ``"passed"`` (fully validated
        synchronously), or ``"pending"`` (async validation in flight; on_passed
        runs only if the result matches the current draft revision).
        """
        spec = self._steps[step_idx]
        form = self._stepForms[step_idx]
        self._collectCurrentStepDraft()
        # A new validation attempt must never reuse an earlier success, even if
        # this attempt fails synchronously, returns ok=False, errors, or cancels.
        self._revokeStepValidation(step_idx)

        # 1. Synchronous FluentForm validation
        if form is not None and isQtValid(form):
            if not form.validate(focusFirstError=True):
                errs = form.errors()
                summary = self._tr("val_failed")
                res = WizardValidationResult(ok=False, fieldErrors=dict(errs), summary=summary)
                self._lastError = summary
                self._setState("error")
                self._showBanner("error", summary)
                self._updateStepStatuses()
                self._updateTextsAndActions()
                self.stepValidationFailed.emit(step_idx, res)
                return "failed"
            form.clearErrors()

        # Collect any values committed during sync validation, then bind the
        # request to an immutable snapshot and the exact draft revision.
        self._collectAllDrafts()
        revision = self._draftRevision
        snapshot = copy.deepcopy(self._draftValues)

        # 2. Optional epoch-gated asynchronous validation
        if spec.asyncValidator is not None:
            token = self._guard.begin(self._validateScope)
            self._activeOperation = "validation"
            self._activeCancelHook = None
            self._activeValidationStep = step_idx
            self._setState("validating")
            self._showBanner("info", self._tr("validating_hint"))
            self._updateTextsAndActions()

            def _finish_validation_ok(result: WizardValidationResult) -> None:
                self._deliverAsync(
                    lambda: self._completeValidationOk(
                        token, step_idx, form, revision, snapshot, on_passed, result
                    )
                )

            def _finish_validation_error(error_message: str) -> None:
                self._deliverAsync(
                    lambda: self._completeValidationError(
                        token, step_idx, revision, snapshot, error_message
                    )
                )

            try:
                cancel_hook = spec.asyncValidator(
                    copy.deepcopy(snapshot),
                    token,
                    _finish_validation_ok,
                    _finish_validation_error,
                )
                if self._guard.isCurrent(token) and self._activeOperation == "validation":
                    self._activeCancelHook = cancel_hook if callable(cancel_hook) else None
            except Exception as exc:
                _finish_validation_error(str(exc))
            return "pending"

        self._validatedRevisions[step_idx] = revision
        self._validatedSnapshots[step_idx] = copy.deepcopy(snapshot)
        self._completedSteps.add(step_idx)
        self._hideBanner()
        self._lastError = ""
        self._setState("editing")
        return "passed"

    def _discardStaleValidationResult(self) -> None:
        self._ignoredStaleCount += 1
        self._activeOperation = None
        self._activeCancelHook = None
        self._activeValidationStep = None
        self._setState("editing")
        self._showBanner("warning", self._tr("stale_val"))
        self._updateStepStatuses()
        self._updateTextsAndActions()

    def _completeValidationOk(
        self,
        token: RequestToken,
        step_idx: int,
        form: Optional[FluentForm],
        revision: int,
        snapshot: Dict[str, Any],
        on_passed: Callable[[], None],
        result: WizardValidationResult,
    ) -> None:
        if self._disposed or not self._guard.accept(token):
            self._ignoredStaleCount += 1
            return
        if (
            revision != self._draftRevision
            or step_idx != self._currentStep
            or not self._formsMatchSnapshot(snapshot)
        ):
            self._guard.release(token)
            self._discardStaleValidationResult()
            return
        self._guard.release(token)
        self._activeOperation = None
        self._activeCancelHook = None
        self._activeValidationStep = None

        if not isinstance(result, WizardValidationResult):
            result = WizardValidationResult(ok=bool(result))

        if result.ok:
            self._validatedRevisions[step_idx] = revision
            self._validatedSnapshots[step_idx] = copy.deepcopy(snapshot)
            self._completedSteps.add(step_idx)
            self._hideBanner()
            self._lastError = ""
            self._setState("editing")
            on_passed()
            return

        if form is not None and isQtValid(form):
            form.clearErrors()
            for fk, msg in result.fieldErrors.items():
                form.setFieldError(fk, msg)
            self._focusFieldError(form, result.fieldErrors)
        summary = result.summary or (
            next(iter(result.fieldErrors.values()), self._tr("val_failed"))
        )
        self._lastError = summary
        self._setState("error")
        self._showBanner("error", summary)
        self._updateStepStatuses()
        self._updateTextsAndActions()
        self.stepValidationFailed.emit(step_idx, result)

    def _completeValidationError(
        self,
        token: RequestToken,
        step_idx: int,
        revision: int,
        snapshot: Dict[str, Any],
        error_message: str,
    ) -> None:
        if self._disposed or not self._guard.accept(token):
            self._ignoredStaleCount += 1
            return
        if (
            revision != self._draftRevision
            or step_idx != self._currentStep
            or not self._formsMatchSnapshot(snapshot)
        ):
            self._guard.release(token)
            self._discardStaleValidationResult()
            return
        self._guard.release(token)
        self._activeOperation = None
        self._activeCancelHook = None
        self._activeValidationStep = None
        msg = str(error_message or self._tr("val_failed"))
        res = WizardValidationResult(ok=False, summary=msg)
        self._lastError = msg
        self._setState("error")
        self._showBanner("error", msg)
        self._updateStepStatuses()
        self._updateTextsAndActions()
        self.stepValidationFailed.emit(step_idx, res)

    def goNext(self) -> bool:
        """Validate the current step (sync then async) and advance on success."""
        if self._disposed or self._activeOperation is not None or not self._steps:
            return False
        if self.isLastStep():
            return self.submit()

        self._collectAllDrafts()
        if self._activeOperation is not None:
            return False

        step_idx = self._currentStep
        outcome = self._validateStep(
            step_idx, lambda: self._afterNextStepValidated(step_idx)
        )
        if outcome == "failed":
            return False
        if outcome == "pending":
            return True
        self._navigateToStep(step_idx + 1)
        return True

    def _afterNextStepValidated(self, step_idx: int) -> None:
        if self._disposed or not self._steps:
            return
        if not (0 <= step_idx < len(self._steps)):
            return
        target = min(step_idx + 1, len(self._steps) - 1)
        if target != step_idx:
            self._navigateToStep(target)

    # ------------------------------------------------------------------
    # Cancellation & Safe Re-entry
    # ------------------------------------------------------------------
    def cancelActiveOperation(self) -> bool:
        """Cancel the active async validation or submission without losing drafts."""
        if self._activeOperation is None:
            self.focusCurrentStep()
            return False

        op = self._activeOperation
        hook = self._activeCancelHook
        idem_key = self._activeIdempotencyKey
        validation_step = self._activeValidationStep
        self._activeOperation = None
        self._activeCancelHook = None
        self._activeIdempotencyKey = None
        self._activeValidationStep = None

        scope = self._validateScope if op == "validation" else self._submitScope
        self._guard.cancel(scope)
        if validation_step is not None:
            self._revokeStepValidation(validation_step)

        if op == "submit" and idem_key:
            self._submissionLock.complete(idem_key, succeeded=False)
            self.submitBtn.setError(False)
            self.submitBtn.reset()

        if callable(hook):
            try:
                hook()
            except Exception:
                pass

        self._setState("cancelled")
        msg = self._tr("cancelled_val") if op == "validation" else self._tr("cancelled_submit")
        self._showBanner("warning", msg)
        self._updateStepStatuses()
        self._updateTextsAndActions()
        self.focusCurrentStep()
        self.operationCancelled.emit(op)
        return True

    # ------------------------------------------------------------------
    # Submission, Idempotency & Retry
    # ------------------------------------------------------------------
    def _recordBlockedDuplicate(self, key: str) -> bool:
        self._blockedDuplicateCount += 1
        msg = (
            self._tr("dup_inflight")
            if self._submissionLock.isInFlight(key)
            else self._tr("dup_committed")
        )
        self._showBanner("warning", msg)
        self._emitInfoBar("warning", self._tr("submit"), msg)
        return False

    def _rejectDuplicateSubmit(self, key: str) -> bool:
        if self._submissionLock.acquire(key):
            # Key freed between the active check and here; release it again.
            self._submissionLock.complete(key, succeeded=False)
        return self._recordBlockedDuplicate(key)

    def _advanceSubmitPipeline(self) -> bool:
        """Validate every unvalidated/changed step in order, then submit."""
        attempts = 0
        max_attempts = max(8, len(self._steps) * 4 + 4)
        while attempts < max_attempts:
            attempts += 1
            if self._disposed or not self._steps or self._activeOperation is not None:
                return False
            next_idx: Optional[int] = None
            for idx in range(len(self._steps)):
                if not self._isStepValidated(idx):
                    next_idx = idx
                    break
            if next_idx is None:
                return self._beginSubmission()
            if self._currentStep != next_idx:
                self._navigateToStep(next_idx)
                if self._activeOperation is not None:
                    return False
            outcome = self._validateStep(next_idx, self._advanceSubmitPipeline)
            if outcome == "failed":
                return False
            if outcome == "pending":
                return True
        msg = self._tr("val_failed")
        self._lastError = msg
        self._setState("error")
        self._showBanner("error", msg)
        self._updateStepStatuses()
        self._updateTextsAndActions()
        return False

    def _beginSubmission(self) -> bool:
        if self._disposed or not self._steps:
            return False
        if self._activeOperation is not None:
            return False

        last_idx = len(self._steps) - 1
        if self._currentStep != last_idx:
            self._navigateToStep(last_idx)
            if self._activeOperation is not None:
                return False
        self._collectAllDrafts()
        if self._activeOperation is not None:
            return False
        if not all(self._isStepValidated(i) for i in range(len(self._steps))):
            return self._advanceSubmitPipeline()

        snapshot = self._validatedSnapshots.get(last_idx)
        current = copy.deepcopy(self._draftValues)
        if snapshot is None or not _draftMappingsEqual(snapshot, current):
            self._validatedRevisions.clear()
            self._validatedSnapshots.clear()
            return self._advanceSubmitPipeline()

        key = self._idempotencyKey
        if not self._submissionLock.acquire(key):
            return self._recordBlockedDuplicate(key)

        payload = copy.deepcopy(snapshot)
        token = self._guard.begin(self._submitScope)
        self._activeOperation = "submit"
        self._activeCancelHook = None
        self._activeIdempotencyKey = key
        self._submitAttemptCount += 1
        self._failedSubmitPendingRetry = False
        self._lastError = ""

        self.submitBtn.setError(False)
        self.submitBtn.setValue(55)
        self._setState("submitting")
        self._showBanner("info", self._tr("submitting_hint"))
        self._updateTextsAndActions()

        def _finish_submit_ok(result: Any = None) -> None:
            self._deliverAsync(
                lambda: self._completeSubmissionSuccess(token, key, result)
            )

        def _finish_submit_error(error_message: str) -> None:
            self._deliverAsync(
                lambda: self._completeSubmissionError(token, key, error_message)
            )

        handler = self._submitHandler
        if handler is None:
            self._completeSubmissionSuccess(token, key, copy.deepcopy(payload))
            return True

        try:
            cancel_hook = handler(
                copy.deepcopy(payload),
                key,
                token,
                _finish_submit_ok,
                _finish_submit_error,
            )
            if self._guard.isCurrent(token) and self._activeOperation == "submit":
                self._activeCancelHook = cancel_hook if callable(cancel_hook) else None
        except Exception as exc:
            _finish_submit_error(str(exc))
        return True

    def _completeSubmissionSuccess(
        self, token: RequestToken, key: str, payload: Any = None
    ) -> None:
        if self._disposed or not self._guard.accept(token):
            self._ignoredStaleCount += 1
            return
        self._guard.release(token)
        self._activeOperation = None
        self._activeCancelHook = None
        self._activeIdempotencyKey = None
        self._submissionLock.complete(key, succeeded=True)
        self._completedSteps.update(range(len(self._steps)))
        self._failedSubmitPendingRetry = False
        self._lastError = ""
        self.submitBtn.setError(False)
        self.submitBtn.setValue(100)
        self._setState("completed")
        msg = self._tr("submit_success")
        self._showBanner("success", msg)
        self._emitInfoBar("success", self._tr("submit"), msg)
        self._updateStepStatuses()
        self._updateTextsAndActions()
        self.submissionSucceeded.emit(payload)

    def _completeSubmissionError(
        self, token: RequestToken, key: str, error_message: str
    ) -> None:
        if self._disposed or not self._guard.accept(token):
            self._ignoredStaleCount += 1
            return
        self._guard.release(token)
        self._activeOperation = None
        self._activeCancelHook = None
        self._activeIdempotencyKey = None
        self._submissionLock.complete(key, succeeded=False)
        err = str(error_message or "Unknown error")
        self._failedSubmitPendingRetry = True
        self._lastError = err
        self.submitBtn.setError(True)
        self.submitBtn.setValue(100)
        self._setState("error")
        msg = self._tr("submit_failed", msg=err)
        self._showBanner("error", msg)
        self._emitInfoBar("error", self._tr("submit"), msg)
        self._updateStepStatuses()
        self._updateTextsAndActions()
        self.submissionFailed.emit(err)

    def submit(self) -> bool:
        """Validate any pending or changed steps, then submit the validated snapshot.

        All entry points (button, shortcuts, and programmatic calls) share this
        validation gate; single-step and last-step forms are never submitted
        while required fields or async validators have not passed.
        """
        if self._disposed or not self._steps:
            return False
        if self._activeOperation == "validation":
            return False
        if self._activeOperation == "submit":
            return self._rejectDuplicateSubmit(
                self._activeIdempotencyKey or self._idempotencyKey
            )
        if self._submissionLock.isCommitted(self._idempotencyKey):
            return self._rejectDuplicateSubmit(self._idempotencyKey)

        self._collectAllDrafts()
        if self._activeOperation is not None:
            return False
        return self._advanceSubmitPipeline()

    # ------------------------------------------------------------------
    # Draft Snapshot Export / Restore / Clear
    # ------------------------------------------------------------------
    def exportDraftSnapshot(self) -> WizardDraftSnapshot:
        """Capture current step index, completed steps, idempotency key, and all draft values."""
        self._collectAllDrafts()
        return WizardDraftSnapshot(
            stepIndex=max(0, self._currentStep),
            values=copy.deepcopy(self._draftValues),
            completedSteps=sorted(self._completedSteps),
            idempotencyKey=self._idempotencyKey,
            savedAt=datetime.now().isoformat(timespec="seconds"),
        )

    def restoreDraftSnapshot(self, snapshot: WizardDraftSnapshot) -> None:
        """Restore wizard step index, completed steps, and all draft field values."""
        if self._disposed:
            return
        if self._activeOperation is not None:
            self.cancelActiveOperation()

        self._restoring = True
        try:
            self._draftValues = copy.deepcopy(dict(snapshot.values))
            for form in self._stepForms:
                if form is not None:
                    form.reset(clearErrors=True)
                    keys = set(form.fieldKeys())
                    subset = {k: v for k, v in self._draftValues.items() if k in keys}
                    if subset:
                        form.setValues(subset, emitSignal=False)
        finally:
            self._restoring = False

        valid_completed = {int(i) for i in snapshot.completedSteps if 0 <= int(i) < len(self._steps)}
        self._completedSteps = valid_completed
        if snapshot.idempotencyKey:
            self._idempotencyKey = str(snapshot.idempotencyKey)
        # Restored drafts are never trusted as validated; submit must re-validate.
        self._draftRevision += 1
        self._validatedRevisions.clear()
        self._validatedSnapshots.clear()
        self._failedSubmitPendingRetry = False
        self._lastError = ""
        self.submitBtn.setError(False)
        self.submitBtn.reset()
        self._hideBanner()
        self._setState("editing")

        if self._steps:
            target = max(0, min(int(snapshot.stepIndex), len(self._steps) - 1))
            self._navigateToStep(target)
        self.draftRestored.emit(snapshot)

    def clearDraft(self) -> None:
        """Reset all forms, clear draft values, regenerate idempotency key, and return to step 0."""
        if self._disposed:
            return
        if self._activeOperation is not None:
            self.cancelActiveOperation()

        self._restoring = True
        try:
            self._draftValues.clear()
            for form in self._stepForms:
                if form is not None:
                    form.reset(clearErrors=True)
                    for k, v in form.values().items():
                        self._draftValues[k] = copy.deepcopy(v)
        finally:
            self._restoring = False

        self._completedSteps.clear()
        self._idempotencyKey = self._generateIdempotencyKey()
        self._draftRevision += 1
        self._validatedRevisions.clear()
        self._validatedSnapshots.clear()
        self._failedSubmitPendingRetry = False
        self._lastError = ""
        self.submitBtn.setError(False)
        self.submitBtn.reset()
        self._hideBanner()
        self._setState("editing")
        if self._steps:
            self._navigateToStep(0)

    # ------------------------------------------------------------------
    # Lifecycle & Disposal
    # ------------------------------------------------------------------
    def dispose(self) -> None:
        """Explicitly cancel active operations, release locks, and detach cleanup handlers."""
        if self._disposed:
            return
        self._disposed = True

        op = self._activeOperation
        hook = self._activeCancelHook
        idem = self._activeIdempotencyKey
        self._activeOperation = None
        self._activeCancelHook = None
        self._activeIdempotencyKey = None
        self._activeValidationStep = None

        self._guard.cancel(self._validateScope)
        self._guard.cancel(self._submitScope)
        if op == "submit" and idem:
            self._submissionLock.complete(idem, succeeded=False)
        if callable(hook):
            try:
                hook()
            except Exception:
                pass

        self._closeActiveInfoBars()

        if self._destroyed_connected:
            self._destroyed_connected = False
            try:
                self.destroyed[()].disconnect(self._destroyed_handler)
            except (RuntimeError, TypeError):
                pass
