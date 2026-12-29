# coding:utf-8
"""Reusable async form step wizard with epoch-gated validation, cancellation,
draft snapshot recovery, and idempotent submission.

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
from ..widgets._m4_utils import findFocusableWidget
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


AsyncValidatorFn = Callable[
    [
        Dict[str, Any],
        RequestToken,
        Callable[[WizardValidationResult], None],
        Callable[[str], None],
    ],
    Optional[Callable[[], None]],
]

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

        self._state = "editing"
        self._activeOperation: Optional[str] = None
        self._activeCancelHook: Optional[Callable[[], None]] = None
        self._activeIdempotencyKey: Optional[str] = None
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

    def _onFormFieldChanged(self, key: str, value: Any) -> None:
        if self._restoring or self._disposed:
            return
        self._draftValues[key] = copy.deepcopy(value)

    def _collectCurrentStepDraft(self) -> None:
        if 0 <= self._currentStep < len(self._stepForms):
            form = self._stepForms[self._currentStep]
            if form is not None:
                for k, v in form.values().items():
                    self._draftValues[k] = copy.deepcopy(v)

    def _collectAllDrafts(self) -> None:
        for form in self._stepForms:
            if form is not None:
                for k, v in form.values().items():
                    self._draftValues[k] = copy.deepcopy(v)

    def draftData(self) -> Dict[str, Any]:
        """Return a deep-copied merged dictionary of all draft values across all steps."""
        self._collectAllDrafts()
        return copy.deepcopy(self._draftValues)

    def setStepFieldValues(self, values: Mapping[str, Any]) -> None:
        """Programmatically populate draft values across any matching step forms."""
        self._restoring = True
        try:
            for k, v in values.items():
                self._draftValues[k] = copy.deepcopy(v)
            for form in self._stepForms:
                if form is not None:
                    keys = set(form.fieldKeys())
                    subset = {k: v for k, v in values.items() if k in keys}
                    if subset:
                        form.setValues(subset, emitSignal=False)
        finally:
            self._restoring = False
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

    def goNext(self) -> bool:
        """Validate the current step (sync then async) and advance on success."""
        if self._disposed or self._activeOperation is not None or not self._steps:
            return False
        if self.isLastStep():
            return self.submit()

        step_idx = self._currentStep
        spec = self._steps[step_idx]
        form = self._stepForms[step_idx]
        self._collectCurrentStepDraft()

        # 1. Synchronous FluentForm validation
        if form is not None:
            if not form.validate(focusFirstError=True):
                errs = form.errors()
                summary = self._tr("val_failed")
                res = WizardValidationResult(ok=False, fieldErrors=dict(errs), summary=summary)
                self._lastError = summary
                self._setState("error")
                self._showBanner("error", summary)
                self._updateStepStatuses()
                self.stepValidationFailed.emit(step_idx, res)
                return False
            form.clearErrors()

        self._hideBanner()
        self._lastError = ""

        # 2. Optional epoch-gated asynchronous validation
        if spec.asyncValidator is not None:
            token = self._guard.begin(self._validateScope)
            self._activeOperation = "validation"
            self._activeCancelHook = None
            self._setState("validating")
            self._showBanner("info", self._tr("validating_hint"))
            self._updateTextsAndActions()

            def _finish_validation_ok(result: WizardValidationResult) -> None:
                if self._disposed or not self._guard.accept(token):
                    self._ignoredStaleCount += 1
                    return
                self._guard.release(token)
                self._activeOperation = None
                self._activeCancelHook = None

                if not isinstance(result, WizardValidationResult):
                    result = WizardValidationResult(ok=bool(result))

                if result.ok:
                    self._hideBanner()
                    self._lastError = ""
                    self._completedSteps.add(step_idx)
                    self._setState("editing")
                    self._navigateToStep(step_idx + 1)
                else:
                    if form is not None:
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

            def _finish_validation_error(error_message: str) -> None:
                if self._disposed or not self._guard.accept(token):
                    self._ignoredStaleCount += 1
                    return
                self._guard.release(token)
                self._activeOperation = None
                self._activeCancelHook = None
                msg = str(error_message or self._tr("val_failed"))
                res = WizardValidationResult(ok=False, summary=msg)
                self._lastError = msg
                self._setState("error")
                self._showBanner("error", msg)
                self._updateStepStatuses()
                self._updateTextsAndActions()
                self.stepValidationFailed.emit(step_idx, res)

            try:
                cancel_hook = spec.asyncValidator(
                    self.draftData(),
                    token,
                    _finish_validation_ok,
                    _finish_validation_error,
                )
                if self._guard.isCurrent(token) and self._activeOperation == "validation":
                    self._activeCancelHook = cancel_hook if callable(cancel_hook) else None
            except Exception as exc:
                _finish_validation_error(str(exc))
            return True

        # No async validator: advance immediately
        self._completedSteps.add(step_idx)
        self._setState("editing")
        self._navigateToStep(step_idx + 1)
        return True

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
        self._activeOperation = None
        self._activeCancelHook = None
        self._activeIdempotencyKey = None

        scope = self._validateScope if op == "validation" else self._submitScope
        self._guard.cancel(scope)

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
    def submit(self) -> bool:
        """Execute final async submission guarded by epoch token and SubmissionLock."""
        if self._disposed or not self._steps:
            return False
        if self._activeOperation == "validation":
            return False

        self._collectAllDrafts()
        key = self._idempotencyKey

        if not self._submissionLock.acquire(key):
            self._blockedDuplicateCount += 1
            msg = (
                self._tr("dup_inflight")
                if self._submissionLock.isInFlight(key)
                else self._tr("dup_committed")
            )
            self._showBanner("warning", msg)
            self._emitInfoBar("warning", self._tr("submit"), msg)
            return False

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

        def _finish_submit_ok(payload: Any = None) -> None:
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

        def _finish_submit_error(error_message: str) -> None:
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

        handler = self._submitHandler
        if handler is None:
            _finish_submit_ok(self.draftData())
            return True

        try:
            cancel_hook = handler(
                self.draftData(),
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
