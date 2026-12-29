# coding:utf-8
"""M22 Application-Level Workflow 2: Drag-Drop, Preflight, Progress, Cancel & Retry Failed Only.

Runnable PySide6 Fluent application and importable page widget demonstrating:
    Drag-Drop / Keyboard File Selection
      -> Preflight Validation (missing / bad extension / oversized / duplicate)
      -> Progress (StepProgressBar + ProgressPushButton + ProgressInfoBar + ProgressToast)
      -> Cancel mid-flight (Escape / Cancel button) with strict run-epoch token discarding
      -> Partial Failure & Retry Failed Only (Ctrl+R / Retry button) with exact write_count == 1
      -> Traceable Result Table (path, preflight, status, attempts, writes, error/trace ID, timestamp)

Run interactively:
    python examples/app_workflows/drop_import_pipeline_app.py
"""

from __future__ import annotations

import hashlib
import os
import sys
import uuid
import weakref
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

from PySide6.QtCore import (
    QEvent,
    QLocale,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QMainWindow,
    QSizePolicy,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from qfluentwidgets.common.design_tokens import SemanticColor, designTokens, semanticColor
from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.common.material_surface import (
    SurfaceRole,
    SurfaceState,
    is_high_contrast,
    subscribe_material_surface,
    surface_spec,
)
from qfluentwidgets.components.data_workspace import (
    RequestEpochGuard,
    RequestToken,
    SubmissionLock,
)
from qfluentwidgets.components.layout.flow_layout import FlowLayout
from qfluentwidgets.components.widgets.button import PrimaryPushButton, PushButton
from qfluentwidgets.components.widgets.check_box import CheckBox
from qfluentwidgets.components.widgets.feedback_notification import ProgressInfoBar, ProgressToast, Toast
from qfluentwidgets.components.widgets.feedback_progress import (
    IndeterminateProgressPushButton,
    ProgressPushButton,
    StepProgressBar,
    StepStatus,
)
from qfluentwidgets.components.widgets.info_bar import InfoBarIcon, InfoBarPosition
from qfluentwidgets.components.widgets.label import BodyLabel, CaptionLabel, SubtitleLabel
from qfluentwidgets.components.widgets.line_edit import LineEdit
from qfluentwidgets.components.widgets.media_drop_widgets import DropMultiFilesWidget
from qfluentwidgets.components.widgets.scroll_area import ScrollArea
from qfluentwidgets.components.widgets.state_view import StateView, ViewState
from qfluentwidgets.components.widgets.table_view import TableWidget


ALLOWED_EXTENSIONS: Tuple[str, ...] = (".csv", ".json", ".txt", ".md", ".png", ".jpg", ".pdf")
DEFAULT_MAX_FILE_BYTES: int = 10 * 1024 * 1024  # 10 MiB
_PIPELINE_ACTIVE_RUN_KEY = "__drop_import_active_run__"


class PipelinePhase(str, Enum):
    """High-level workflow state."""

    IDLE = "idle"
    PREFLIGHT_RUNNING = "preflight_running"
    PREFLIGHT_READY = "preflight_ready"
    PREFLIGHT_EMPTY = "preflight_empty"
    PREFLIGHT_ALL_INVALID = "preflight_all_invalid"
    IMPORT_RUNNING = "import_running"
    CANCELLED = "cancelled"
    PARTIAL_FAILURE = "partial_failure"
    COMPLETED = "completed"


class ItemPreflightStatus(str, Enum):
    """Per-file preflight outcome."""

    PENDING = "pending"
    VALID = "valid"
    REJECTED = "rejected"


class RejectReason(str, Enum):
    """Canonical rejection reasons detected by preflight."""

    NONE = ""
    MISSING = "missing"
    BAD_EXTENSION = "bad_extension"
    OVERSIZED = "oversized"
    DUPLICATE = "duplicate"


class ItemImportStatus(str, Enum):
    """Per-file import outcome."""

    PENDING = "pending"
    SKIPPED_INVALID = "skipped_invalid"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class AttemptRecord:
    """Immutable trace record for a single import attempt of a file."""

    attempt: int
    run_epoch: int
    trace_id: str
    status: str
    error: str = ""
    timestamp: str = ""
    wrote: bool = False


@dataclass
class PipelineFileItem:
    """State and audit history for a single staged file row."""

    item_id: str
    path: str
    norm_key: str
    size_bytes: int = 0
    preflight_status: ItemPreflightStatus = ItemPreflightStatus.PENDING
    reject_reason: RejectReason = RejectReason.NONE
    preflight_message: str = ""
    import_status: ItemImportStatus = ItemImportStatus.PENDING
    attempt_count: int = 0
    write_count: int = 0
    trace_id: str = ""
    last_error: str = ""
    completed_at: str = ""
    attempt_history: List[AttemptRecord] = field(default_factory=list)
    committed_key: str = ""
    notify_warnings: List[str] = field(default_factory=list)


@dataclass
class _CancellationToken:
    """Run-scoped cancellation token paired with run and selection epochs."""

    epoch: int
    selection_epoch: int
    kind: str  # "preflight" | "import"
    cancelled: bool = False
    guard_token: Optional[RequestToken] = None


@dataclass
class DeferredCallback:
    """Handle for a captured async callback that can be delivered out-of-order."""

    handle_id: str
    kind: str  # "preflight" | "import"
    run_epoch: int
    selection_epoch: int
    description: str
    _invoke: Callable[[], bool] = field(repr=False)
    delivered: bool = False


@dataclass
class FaultConfig:
    """Controllable fault injection knobs used by both UI controls and automated tests."""

    preflight_delay_ms: int = 0
    import_step_delay_ms: int = 25
    hold_preflight_response: bool = False
    hold_import_response: bool = False
    always_fail_paths: Set[str] = field(default_factory=set)
    fail_on_first_attempt_paths: Set[str] = field(default_factory=set)
    transient_fail_count: int = 0


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def _norm_key(path: str) -> str:
    return os.path.normcase(os.path.normpath(str(path)))


def _is_zh_widget(widget: Optional[QWidget]) -> bool:
    if widget is None:
        return False
    return widget.locale().language() == QLocale.Chinese


def _t(widget: Optional[QWidget], zh: str, en: str) -> str:
    return zh if _is_zh_widget(widget) else en


class DropImportPipelinePage(QWidget):
    """Complete drag-drop import pipeline workflow page widget.

    Signals
    -------
    phaseChanged(str)
        Emitted whenever ``PipelinePhase`` changes.
    preflightCompleted(int, int)
        Emitted with ``(valid_count, rejected_count)`` when a preflight run finishes.
    importCompleted(int, int, int)
        Emitted with ``(succeeded, failed, cancelled)`` when an import run terminates.
    staleCallbackIgnored(str)
        Emitted whenever a late callback from a cancelled, cleared, or superseded run is discarded.
    duplicateSubmitBlocked(str)
        Emitted when a duplicate trigger is blocked (active run or committed idempotency key).
    itemWritten(str, str, int)
        Emitted with ``(path, trace_id, write_count)`` whenever a file write commits.
    """

    phaseChanged = Signal(str)
    preflightCompleted = Signal(int, int)
    importCompleted = Signal(int, int, int)
    staleCallbackIgnored = Signal(str)
    duplicateSubmitBlocked = Signal(str)
    itemWritten = Signal(str, str, int)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        allowed_extensions: Sequence[str] = ALLOWED_EXTENSIONS,
        max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
        locale: Optional[QLocale] = None,
    ):
        super().__init__(parent)
        if locale is not None:
            self.setLocale(locale)

        self._allowedExtensions: Tuple[str, ...] = tuple(
            ext.lower() if str(ext).startswith(".") else f".{str(ext).lower()}"
            for ext in allowed_extensions
        )
        self._maxFileBytes = max(1, int(max_file_bytes))
        self._phase: PipelinePhase = PipelinePhase.IDLE

        # Workflow state
        self._stagedRawPaths: List[str] = []
        self._items: List[PipelineFileItem] = []
        self._itemById: Dict[str, PipelineFileItem] = {}
        self._itemSeq: int = 0

        # Concurrency, cancellation & idempotency state (backed by workflow_guard)
        self._epochGuard = RequestEpochGuard()
        self._submissionLock = SubmissionLock()
        self._selectionEpoch: int = 0
        self._runEpoch: int = 0
        self._activeToken: Optional[_CancellationToken] = None
        self._activeRunKind: Optional[str] = None  # "preflight" | "import" | None
        self._activeQueue: List[str] = []
        self._activeRunTotal: int = 0
        self._activeRunProcessed: int = 0
        self._activeRunSucceeded: int = 0
        self._activeRunFailed: int = 0
        self._activeRunIsRetry: bool = False
        self._transientAssignedInRun: Set[str] = set()

        self._customIdempotencyKey: str = ""
        self._activeIdempotencyKey: str = ""
        self._committedIdempotencyKeys: Set[str] = set()

        # Observability & diagnostics
        self._ignoredStaleCallbacks: int = 0
        self._ignoredDuplicateSubmits: int = 0
        self._writeLog: List[Tuple[str, str, int, int]] = []  # (path, trace_id, run_epoch, attempt)
        self._notifyWarnings: List[Tuple[str, str, int, str]] = []  # (path, trace_id, run_epoch, warning)
        self._deferredCallbacks: List[DeferredCallback] = []
        self._faultConfig = FaultConfig()

        # External hooks
        self._externalDialogHandler: Optional[Callable[[QWidget, str, str, str], List[str]]] = None
        self._writerHook: Optional[Callable[[PipelineFileItem, int, str], None]] = None
        self._postWriteNotifyHook: Optional[Callable[[PipelineFileItem, int, str], None]] = None

        # Lifecycle & timers
        self._isAlive = True
        self._timers: List[QTimer] = []
        self._toasts: List[Toast] = []
        self._activeProgressToast: Optional[ProgressToast] = None
        self._syncingFromDrop = False
        self._diagnosticsExpanded = True
        self._diagnosticsUserToggled = False
        self._syncingFlowHeights = False

        self._buildUI()
        self._wireSignals()
        self._configureTabOrder()
        self._applyLocaleText()
        self._applySurfaceStyle()
        self._updateActionStates()
        self._updateStepBar()
        self._updateSummaryLabel()
        self._syncFlowContainerHeights()

        subscribe_material_surface(self, self._onTokensChanged)
        self._registerDestroyCleanup()

    # ------------------------------------------------------------------
    # Construction & lifecycle
    # ------------------------------------------------------------------
    def _registerDestroyCleanup(self):
        self_ref = weakref.ref(self)

        def _cleanup_on_destroy():
            page = self_ref()
            if page is not None:
                page._cleanupResources()

        self.destroyed[()].connect(_cleanup_on_destroy)

    def _buildUI(self):
        outerLayout = QVBoxLayout(self)
        outerLayout.setContentsMargins(0, 0, 0, 0)
        outerLayout.setSpacing(0)

        self.scrollArea = ScrollArea(self)
        self.scrollArea.setWidgetResizable(True)
        self.scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scrollArea.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scrollArea.setFocusPolicy(Qt.NoFocus)
        for sb in (self.scrollArea.scrollDelagate.vScrollBar, self.scrollArea.scrollDelagate.hScrollBar):
            sb.setFocusPolicy(Qt.NoFocus)
            for child in sb.findChildren(QWidget):
                child.setFocusPolicy(Qt.NoFocus)
        self.scrollArea.enableTransparentBackground()
        outerLayout.addWidget(self.scrollArea)

        self.contentWidget = QWidget(self.scrollArea)
        self.contentWidget.setObjectName("dropImportContentWidget")
        root = QVBoxLayout(self.contentWidget)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)
        self._contentLayout = root

        # Header row
        headerRow = QHBoxLayout()
        headerRow.setSpacing(10)
        titleCol = QVBoxLayout()
        titleCol.setSpacing(2)
        self.titleLabel = SubtitleLabel("", self.contentWidget)
        self.titleLabel.setWordWrap(True)
        self.subtitleLabel = CaptionLabel("", self.contentWidget)
        self.subtitleLabel.setWordWrap(True)
        titleCol.addWidget(self.titleLabel)
        titleCol.addWidget(self.subtitleLabel)
        headerRow.addLayout(titleCol, 1)

        self.localeButton = PushButton("", self.contentWidget)
        self.localeButton.setIcon(FIF.GLOBE)
        headerRow.addWidget(self.localeButton, 0, Qt.AlignTop)
        root.addLayout(headerRow)

        # Step Progress Bar
        self.stepProgressBar = StepProgressBar(parent=self.contentWidget, orientation=Qt.Horizontal)
        self.stepProgressBar.setClickable(False)
        root.addWidget(self.stepProgressBar)

        # Drop Zone (accepts real files; preflight validates extensions/size/duplicates)
        self.dropWidget = DropMultiFilesWidget(self.contentWidget)
        self.dropWidget.setAllowedExtensions(None)
        self.dropWidget.setClearButtonVisible(True)
        self.dropWidget.setMinimumHeight(168)
        self.dropWidget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.dropWidget.setDialogHandler(self._wrappedDialogHandler)
        root.addWidget(self.dropWidget)

        # Responsive Action Toolbar (FlowLayout prevents overlap & text clipping at 640px)
        self.actionsContainer = QWidget(self.contentWidget)
        self.actionsContainer.setObjectName("actionsContainer")
        self.actionsContainer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.actionsLayout = FlowLayout(self.actionsContainer, needAni=False, isTight=False)
        self.actionsLayout.setContentsMargins(0, 0, 0, 0)
        self.actionsLayout.setHorizontalSpacing(8)
        self.actionsLayout.setVerticalSpacing(8)

        self.preflightButton = IndeterminateProgressPushButton(
            "", self.actionsContainer, icon=FIF.CHECKBOX, loadingText="", disableWhileLoading=True
        )
        self.startButton = ProgressPushButton(
            "", self.actionsContainer, icon=FIF.PLAY, minimum=0, maximum=100, useAni=False
        )
        # Progress percentage is appended cleanly to label text only while active/non-idle
        # so PushButton never collides "Start Import" with right-aligned "0%".
        self.startButton.setProgressTextVisible(False)
        self.startButton.setFormat("%p%")
        self.cancelButton = PushButton("", self.actionsContainer, icon=FIF.CANCEL)
        self.retryButton = PrimaryPushButton("", self.actionsContainer, icon=FIF.SYNC)
        self.clearButton = PushButton("", self.actionsContainer, icon=FIF.DELETE)

        self.actionsLayout.addWidget(self.preflightButton)
        self.actionsLayout.addWidget(self.startButton)
        self.actionsLayout.addWidget(self.cancelButton)
        self.actionsLayout.addWidget(self.retryButton)
        self.actionsLayout.addWidget(self.clearButton)
        root.addWidget(self.actionsContainer)

        # Collapsible Fault Injection & Idempotency Diagnostics section
        diagToggleRow = QHBoxLayout()
        diagToggleRow.setContentsMargins(0, 0, 0, 0)
        diagToggleRow.setSpacing(8)
        self.faultToggleButton = PushButton("", self.contentWidget, icon=FIF.CHEVRON_DOWN_MED)
        self.faultToggleButton.setCheckable(True)
        self.faultToggleButton.setChecked(self._diagnosticsExpanded)
        diagToggleRow.addWidget(self.faultToggleButton, 0, Qt.AlignLeft)
        diagToggleRow.addStretch(1)
        root.addLayout(diagToggleRow)

        self.faultFrame = QFrame(self.contentWidget)
        self.faultFrame.setObjectName("faultControlsFrame")
        self.faultFrame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.faultLayout = FlowLayout(self.faultFrame, needAni=False, isTight=False)
        self.faultLayout.setContentsMargins(10, 8, 10, 8)
        self.faultLayout.setHorizontalSpacing(12)
        self.faultLayout.setVerticalSpacing(8)

        self.faultTitleLabel = CaptionLabel("", self.faultFrame)
        self.faultTitleLabel.setMinimumHeight(24)
        self.faultTitleLabel.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.faultPartialCheck = CheckBox("", self.faultFrame)
        self.faultSlowCheck = CheckBox("", self.faultFrame)
        self.deliverStaleButton = PushButton("", self.faultFrame, icon=FIF.HISTORY)
        self.deliverStaleButton.setEnabled(False)

        self._idempotencyGroup = QWidget(self.faultFrame)
        idemLayout = QHBoxLayout(self._idempotencyGroup)
        idemLayout.setContentsMargins(0, 0, 0, 0)
        idemLayout.setSpacing(6)
        self.idempotencyLabel = CaptionLabel("", self._idempotencyGroup)
        self.idempotencyLabel.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.idempotencyEdit = LineEdit(self._idempotencyGroup)
        self.idempotencyEdit.setMinimumWidth(168)
        self.idempotencyEdit.setMaximumWidth(220)
        idemLayout.addWidget(self.idempotencyLabel)
        idemLayout.addWidget(self.idempotencyEdit)

        self.faultLayout.addWidget(self.faultTitleLabel)
        self.faultLayout.addWidget(self.faultPartialCheck)
        self.faultLayout.addWidget(self.faultSlowCheck)
        self.faultLayout.addWidget(self.deliverStaleButton)
        self.faultLayout.addWidget(self._idempotencyGroup)
        root.addWidget(self.faultFrame)

        # Embedded ProgressInfoBar (persistent, never auto-destroyed unexpectedly)
        self.progressInfoBar = ProgressInfoBar(
            InfoBarIcon.INFORMATION,
            "",
            "",
            orient=Qt.Horizontal,
            isClosable=False,
            duration=-1,
            position=InfoBarPosition.NONE,
            parent=self.contentWidget,
            minimum=0,
            maximum=100,
            autoCloseOnFinish=False,
        )
        self.progressInfoBar.setProgressTextVisible(True)
        self.progressInfoBar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.progressInfoBar.setVisible(False)
        root.addWidget(self.progressInfoBar)

        # Summary & diagnostics line
        self.summaryLabel = BodyLabel("", self.contentWidget)
        self.summaryLabel.setWordWrap(True)
        self.diagnosticsLabel = CaptionLabel("", self.contentWidget)
        self.diagnosticsLabel.setWordWrap(True)
        root.addWidget(self.summaryLabel)
        root.addWidget(self.diagnosticsLabel)

        # Traceable Result Table wrapped in StateView
        self.resultTable = TableWidget(self.contentWidget)
        self.resultTable.setColumnCount(7)
        self.resultTable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.resultTable.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.resultTable.setSelectionMode(QAbstractItemView.SingleSelection)
        self.resultTable.setAlternatingRowColors(True)
        self.resultTable.setTextElideMode(Qt.ElideMiddle)
        self.resultTable.verticalHeader().setVisible(False)
        header = self.resultTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in (1, 2, 3, 4, 5, 6):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.resultTable.setMinimumHeight(180)

        self.stateView = StateView(self.resultTable, state=ViewState.EMPTY, parent=self.contentWidget)
        self.stateView.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.stateView.setMinimumHeight(196)
        root.addWidget(self.stateView, 1)

        self.scrollArea.setWidget(self.contentWidget)

    def _wireSignals(self):
        self.dropWidget.pathsChanged.connect(self._onDropPathsChanged)
        self.dropWidget.rejected.connect(self._onDropRejected)
        self.dropWidget.cleared.connect(self._onDropCleared)

        self.preflightButton.clicked.connect(self.runPreflight)
        self.startButton.clicked.connect(self.startImport)
        self.cancelButton.clicked.connect(self.cancelActiveRun)
        self.retryButton.clicked.connect(self.retryFailedOnly)
        self.clearButton.clicked.connect(self.clearAll)
        self.localeButton.clicked.connect(self.toggleLocale)

        self.faultToggleButton.clicked.connect(self._onFaultToggleClicked)
        self.faultPartialCheck.toggled.connect(self._onFaultPartialToggled)
        self.faultSlowCheck.toggled.connect(self._onFaultSlowToggled)
        self.deliverStaleButton.clicked.connect(lambda: self.deliverNextDeferredCallback())
        self.idempotencyEdit.textChanged.connect(self._onIdempotencyTextChanged)

    def _configureTabOrder(self):
        chain = [
            self.dropWidget,
            self.dropWidget.browseButton,
            self.preflightButton,
            self.startButton,
            self.cancelButton,
            self.retryButton,
            self.clearButton,
            self.faultToggleButton,
            self.faultPartialCheck,
            self.faultSlowCheck,
            self.deliverStaleButton,
            self.idempotencyEdit,
            self.resultTable,
            self.localeButton,
        ]
        for a, b in zip(chain, chain[1:]):
            self.contentWidget.setTabOrder(a, b)

    def isDiagnosticsExpanded(self) -> bool:
        """Return whether the fault injection and diagnostics panel is expanded."""
        return bool(self._diagnosticsExpanded)

    def setDiagnosticsExpanded(self, expanded: bool, *, user_action: bool = True):
        """Expand or collapse the fault injection and diagnostics controls."""
        expanded = bool(expanded)
        if user_action:
            self._diagnosticsUserToggled = True
        if not expanded and isValid(self.faultFrame):
            focus_w = QApplication.focusWidget()
            if focus_w is not None and self.faultFrame.isAncestorOf(focus_w):
                self.faultToggleButton.setFocus(Qt.OtherFocusReason)
        self._diagnosticsExpanded = expanded
        if isValid(self.faultToggleButton):
            self.faultToggleButton.blockSignals(True)
            self.faultToggleButton.setChecked(expanded)
            self.faultToggleButton.blockSignals(False)
        if isValid(self.faultFrame):
            self.faultFrame.setVisible(expanded)
        self._updateFaultToggleVisual()
        self._syncFlowContainerHeights()

    def _onFaultToggleClicked(self, checked: bool):
        self.setDiagnosticsExpanded(checked, user_action=True)

    def _updateFaultToggleVisual(self):
        if not isValid(self.faultToggleButton):
            return
        zh = _is_zh_widget(self)
        self.faultToggleButton.setIcon(FIF.CHEVRON_DOWN_MED if self._diagnosticsExpanded else FIF.CHEVRON_RIGHT_MED)
        self.faultToggleButton.setText("故障注入与诊断" if zh else "Diagnostics && Faults")
        self.faultToggleButton.setAccessibleName("切换故障注入与诊断面板" if zh else "Toggle diagnostics and fault injection panel")
        self.faultToggleButton.setAccessibleDescription(
            ("已展开" if zh else "Expanded") if self._diagnosticsExpanded else ("已收起" if zh else "Collapsed")
        )

    def _syncFlowContainerHeights(self):
        if self._syncingFlowHeights or not isValid(self) or not hasattr(self, "actionsContainer"):
            return
        self._syncingFlowHeights = True
        try:
            vp = self.scrollArea.viewport() if isValid(self.scrollArea) else None
            vp_w = vp.width() if vp is not None and vp.width() > 0 else self.width()
            m = self._contentLayout.contentsMargins()
            avail = max(160, vp_w - m.left() - m.right())

            self.actionsLayout.invalidate()
            ah = self.actionsLayout.heightForWidth(avail)
            if ah > 0 and (
                self.actionsContainer.minimumHeight() != ah
                or self.actionsContainer.maximumHeight() != ah
            ):
                self.actionsContainer.setFixedHeight(ah)

            if isValid(self.faultFrame):
                self.faultLayout.invalidate()
                fh = self.faultLayout.heightForWidth(avail)
                if fh > 0 and (
                    self.faultFrame.minimumHeight() != fh
                    or self.faultFrame.maximumHeight() != fh
                ):
                    self.faultFrame.setFixedHeight(fh)

            self._contentLayout.activate()
            if isValid(self.contentWidget):
                self.contentWidget.updateGeometry()
        finally:
            self._syncingFlowHeights = False

    def _updateStartButtonText(self):
        if not isValid(self.startButton):
            return
        base = "开始导入" if _is_zh_widget(self) else "Start Import"
        show_pct = self._phase in (
            PipelinePhase.IMPORT_RUNNING,
            PipelinePhase.PARTIAL_FAILURE,
            PipelinePhase.COMPLETED,
        ) or (self._phase == PipelinePhase.CANCELLED and self._activeRunTotal > 0)
        self.startButton.setProgressTextVisible(False)
        if show_pct and self.startButton.maximum() > self.startButton.minimum():
            pct = int(round(self.startButton.progress() * 100))
            new_text = f"{base} {pct}%"
        else:
            new_text = base
        if self.startButton.text() != new_text:
            self.startButton.setText(new_text)
            self.startButton.updateGeometry()
            self._syncFlowContainerHeights()

    def _applySurfaceStyle(self):
        if not isValid(self) or not isValid(self.faultFrame):
            return
        hc = is_high_contrast(self)
        content_spec = surface_spec(self, SurfaceRole.CONTENT, SurfaceState.NORMAL)
        card_spec = surface_spec(self, SurfaceRole.CARD, SurfaceState.NORMAL)

        page_bg = content_spec.background
        bg = card_spec.background if hc else semanticColor(SemanticColor.BG_SURFACE, widget=self)
        border = card_spec.border if hc else semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)
        border_w = max(2, card_spec.borderWidth) if hc else 1
        fg_primary = content_spec.foreground
        fg_secondary = content_spec.foreground if hc else semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)

        self.setAutoFillBackground(True)
        pal = self.palette()
        pal.setColor(self.backgroundRole(), page_bg)
        self.setPalette(pal)

        self.faultFrame.setStyleSheet(
            f"#faultControlsFrame {{ background-color: {bg.name()}; "
            f"border: {border_w}px solid {border.name()}; border-radius: 6px; }}"
        )

        # Ensure crisp WCAG-compliant label colors across Light, Dark, and High Contrast modes.
        for lbl in (self.titleLabel, self.summaryLabel):
            if isValid(lbl):
                lbl.setStyleSheet(f"color: {fg_primary.name()};")
        for lbl in (self.subtitleLabel, self.diagnosticsLabel, self.faultTitleLabel, self.idempotencyLabel):
            if isValid(lbl):
                lbl.setStyleSheet(f"color: {fg_secondary.name()};")

    def _onTokensChanged(self):
        if not self._isAlive or not isValid(self):
            return
        self._applySurfaceStyle()
        self._renderTable()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._diagnosticsUserToggled:
            self.setDiagnosticsExpanded(self.width() > 720, user_action=False)
        self._syncFlowContainerHeights()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._diagnosticsUserToggled:
            should_expand = self.width() > 720
            if should_expand != self._diagnosticsExpanded:
                self.setDiagnosticsExpanded(should_expand, user_action=False)
                return
        self._syncFlowContainerHeights()

    def _cleanupResources(self):
        if not self._isAlive:
            return
        self._isAlive = False
        designTokens.unsubscribe(self)
        self._cancelToken()
        self._activeRunKind = None
        self._activeQueue.clear()
        self._deferredCallbacks.clear()
        self._stopAllTimers()
        self._dismissAllToasts()
        if isValid(self.preflightButton):
            self.preflightButton.stop()
        if isValid(self.progressInfoBar):
            self.progressInfoBar._stopTimers()

    def shutdown(self):
        """Explicitly cancel pending work, stop timers, and dismiss active toasts."""
        self._cleanupResources()

    def closeEvent(self, event):
        self._cleanupResources()
        super().closeEvent(event)

    def _stopAllTimers(self):
        for timer in list(self._timers):
            if isValid(timer):
                timer.stop()
                timer.deleteLater()
        self._timers.clear()

    def _scheduleTimer(self, delay_ms: int, callback: Callable[[], None]) -> QTimer:
        timer = QTimer(self)
        timer.setSingleShot(True)
        self._timers.append(timer)
        self_ref = weakref.ref(self)
        timer_ref = weakref.ref(timer)

        def _on_timeout():
            page = self_ref()
            t = timer_ref()
            if page is not None and t is not None and t in page._timers:
                page._timers.remove(t)
            if t is not None and isValid(t):
                t.deleteLater()
            if page is not None and page._isAlive:
                callback()

        timer.timeout.connect(_on_timeout)
        timer.start(max(0, int(delay_ms)))
        return timer

    def _dismissAllToasts(self):
        for toast in list(self._toasts):
            if isValid(toast):
                try:
                    toast._stopTimers()
                    toast.close()
                    toast.deleteLater()
                except RuntimeError:
                    pass
        self._toasts.clear()
        self._activeProgressToast = None

    def _showToast(self, title: str, content: str, kind: str = "info", duration: int = 2400) -> Optional[Toast]:
        if not self._isAlive or not isValid(self):
            return None
        # Replace any prior toast at the same corner so notifications never overlap.
        while len(self._toasts) >= 1:
            old = self._toasts.pop(0)
            if isValid(old):
                try:
                    old._stopTimers()
                    old.close()
                    old.deleteLater()
                except RuntimeError:
                    pass
        factory = {
            "info": Toast.info,
            "success": Toast.success,
            "warning": Toast.warning,
            "error": Toast.error,
        }.get(kind, Toast.info)
        toast = factory(title, content, duration=duration, position=InfoBarPosition.TOP_RIGHT, parent=self)
        self._toasts.append(toast)
        return toast

    def _ensureProgressToast(self, title: str, content: str, maximum: int) -> Optional[ProgressToast]:
        if not self._isAlive or not isValid(self):
            return None
        if self._activeProgressToast is not None and isValid(self._activeProgressToast):
            toast = self._activeProgressToast
            toast.setRange(0, max(1, maximum))
            toast.setTitle(title)
            toast.setContent(content)
            toast.resume()
            if self.isVisible():
                toast.show()
            return toast
        toast = ProgressToast(
            title,
            content,
            icon=InfoBarIcon.INFORMATION,
            minimum=0,
            maximum=max(1, maximum),
            duration=-1,
            isClosable=True,
            autoCloseOnFinish=False,
            position=InfoBarPosition.BOTTOM_RIGHT,
            parent=self,
        )
        self._activeProgressToast = toast
        self._toasts.append(toast)
        if self.isVisible():
            toast.show()
        return toast

    # ------------------------------------------------------------------
    # Localization & accessible names
    # ------------------------------------------------------------------
    def setLanguage(self, lang_code: str):
        """Switch UI language between ``zh_CN`` and ``en_US``."""
        code = str(lang_code or "en_US").lower()
        if code.startswith("zh"):
            self.setLocale(QLocale(QLocale.Chinese, QLocale.China))
        else:
            self.setLocale(QLocale(QLocale.English, QLocale.UnitedStates))
        self._applyLocaleText()

    def toggleLocale(self):
        """Toggle between ``zh_CN`` and ``en_US``."""
        if _is_zh_widget(self):
            self.setLanguage("en_US")
        else:
            self.setLanguage("zh_CN")

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LocaleChange and hasattr(self, "titleLabel"):
            self._applyLocaleText()

    def _applyLocaleText(self):
        zh = _is_zh_widget(self)
        ext_text = ", ".join(self._allowedExtensions)

        self.setAccessibleName(
            "拖放导入流水线" if zh else "Drag-Drop Import Pipeline"
        )
        self.titleLabel.setText(
            "文件拖放导入流水线" if zh else "Drag-Drop Import Pipeline"
        )
        self.subtitleLabel.setText(
            (
                f"支持拖放或键盘浏览选择文件（允许扩展名：{ext_text}，单文件上限 {self._maxFileBytes // (1024 * 1024)} MB）。"
                "快捷键：Esc 取消，Ctrl+R 仅重试失败项。"
            )
            if zh
            else (
                f"Drag & drop or browse by keyboard (allowed: {ext_text}, max {self._maxFileBytes // (1024 * 1024)} MiB). "
                "Shortcuts: Escape to cancel, Ctrl+R to retry failed only."
            )
        )
        self.localeButton.setText("English" if zh else "中文")
        self.localeButton.setAccessibleName("切换语言为英文" if zh else "Switch language to Chinese")

        self.dropWidget.setLocale(self.locale())
        self.dropWidget.setTitle("拖放待导入文件到此处" if zh else "Drop files to import here")
        self.dropWidget.setDescription(
            f"或按 Enter/Space 浏览选择文件（允许：{ext_text}）"
            if zh
            else f"Or press Enter/Space to browse ({ext_text})"
        )
        self.dropWidget.setAccessibleName(
            "文件拖放与选择区域" if zh else "File drop and selection zone"
        )

        self.preflightButton.setText("预检校验" if zh else "Run Preflight")
        self.preflightButton.setLoadingText("预检中..." if zh else "Preflighting...")
        self.preflightButton.setAccessibleName("预检校验" if zh else "Run preflight validation")

        self.startButton.setAccessibleName("开始导入" if zh else "Start import")
        self._updateStartButtonText()

        self.cancelButton.setText("取消 (Esc)" if zh else "Cancel (Esc)")
        self.cancelButton.setAccessibleName("取消当前任务" if zh else "Cancel active run")

        self.retryButton.setText("仅重试失败项 (Ctrl+R)" if zh else "Retry Failed Only (Ctrl+R)")
        self.retryButton.setAccessibleName("仅重试失败或已取消的文件" if zh else "Retry failed or cancelled files only")

        self.clearButton.setText("清空" if zh else "Clear")
        self.clearButton.setAccessibleName("清空文件与结果" if zh else "Clear files and results")

        self._updateFaultToggleVisual()
        self.faultTitleLabel.setText("故障注入：" if zh else "Fault Injection:")
        self.faultPartialCheck.setText("首轮模拟 2 项失败" if zh else "Transient fail 2 items on attempt 1")
        self.faultPartialCheck.setAccessibleName("首轮模拟部分失败开关" if zh else "Toggle transient partial failure")
        self.faultSlowCheck.setText("挂起慢响应（乱序）" if zh else "Hold slow response (out-of-order)")
        self.faultSlowCheck.setAccessibleName("挂起慢响应以测试乱序丢弃" if zh else "Toggle held slow response")
        self.deliverStaleButton.setText("回放挂起响应" if zh else "Deliver Held Response")
        self.deliverStaleButton.setAccessibleName("回放挂起的延迟响应" if zh else "Deliver next held deferred callback")
        self.idempotencyLabel.setText("幂等键：" if zh else "Idempotency Key:")
        self.idempotencyEdit.setPlaceholderText("自动生成或自定义" if zh else "Auto or custom key")
        self.idempotencyEdit.setAccessibleName("批次幂等键输入框" if zh else "Batch idempotency key input")

        self.stepProgressBar.setLocale(self.locale())
        self.stepProgressBar.setSteps([
            ("选择文件" if zh else "Select", "拖放或浏览" if zh else "Drop or browse"),
            ("预检校验" if zh else "Preflight", "校验规则" if zh else "Validate rules"),
            ("执行导入" if zh else "Import", "可取消/可恢复" if zh else "Cancel / resume"),
            ("结果追溯" if zh else "Result", "追踪号与重试" if zh else "Trace & audit"),
        ])

        headers = (
            ["文件路径", "预检结果", "导入状态", "尝试次数", "写入次数", "错误 / 追踪号", "完成时间"]
            if zh
            else ["File Path", "Preflight", "Status", "Attempts", "Writes", "Error / Trace ID", "Completed At"]
        )
        self.resultTable.setHorizontalHeaderLabels(headers)
        self.resultTable.setAccessibleName("文件预检与导入结果表" if zh else "File preflight and import result table")

        self.stateView.configureState(
            ViewState.EMPTY,
            icon=FIF.DOCUMENT,
            title="尚未选择文件" if zh else "No files selected",
            description=(
                "请拖放文件或点击“浏览”添加文件，然后运行预检校验。"
                if zh
                else "Drop files or press Browse to stage files, then run preflight validation."
            ),
            primaryText="浏览文件" if zh else "Browse Files",
            primaryCallback=self.dropWidget.browse,
        )
        self.stateView.configureState(
            ViewState.ERROR,
            icon=FIF.CLOSE,
            tone=SemanticColor.ERROR,
            title="没有可导入的有效文件" if zh else "No valid files to import",
            description=(
                "当前选择的文件全部未通过预检校验。请查看明细或补充有效文件。"
                if zh
                else "All selected files failed preflight validation. Inspect details or add valid files."
            ),
            primaryText="查看明细" if zh else "Inspect Details",
            primaryCallback=lambda: self.stateView.setState(ViewState.CONTENT, animate=False),
            secondaryText="添加有效文件" if zh else "Add Valid Files",
            secondaryCallback=self.dropWidget.browse,
        )

        self._updateStepBar()
        self._renderTable()
        self._updateSummaryLabel()
        self._updateDiagnosticsLabel()
        self._updateActionStates()
        self._syncFlowContainerHeights()

    # ------------------------------------------------------------------
    # Keyboard handling
    # ------------------------------------------------------------------
    def _returnFocusAfterEscape(self, *, prefer_start: bool):
        candidates = (
            [self.startButton, self.dropWidget.browseButton, self.dropWidget]
            if prefer_start
            else [self.dropWidget.browseButton, self.startButton, self.dropWidget]
        )
        for target in candidates:
            if isValid(target) and target.isVisible() and target.isEnabled():
                target.setFocus(Qt.ShortcutFocusReason)
                return

    def keyPressEvent(self, event: QKeyEvent):
        key = event.key()
        mods = event.modifiers()
        if key == Qt.Key_Escape:
            if self.isRunActive():
                self.cancelActiveRun()
                self._returnFocusAfterEscape(prefer_start=True)
                event.accept()
                return
            focused = QApplication.focusWidget()
            secondary_controls = (
                self.resultTable,
                self.faultToggleButton,
                self.faultPartialCheck,
                self.faultSlowCheck,
                self.deliverStaleButton,
                self.idempotencyEdit,
                self.retryButton,
                self.clearButton,
                self.preflightButton,
                self.cancelButton,
                self.localeButton,
            )
            if focused is not None and (
                focused in secondary_controls
                or any(isValid(c) and c.isAncestorOf(focused) for c in (self.faultFrame, self.resultTable))
            ):
                self._returnFocusAfterEscape(prefer_start=False)
                event.accept()
                return
        if key == Qt.Key_R and (mods & Qt.ControlModifier) and not (mods & (Qt.AltModifier | Qt.ShiftModifier)):
            if self.retryFailedOnly():
                event.accept()
                return
        if key in (Qt.Key_Return, Qt.Key_Enter) and (mods & Qt.ControlModifier):
            self.startImport()
            event.accept()
            return
        if key == Qt.Key_P and (mods & Qt.AltModifier):
            self.runPreflight()
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------
    # Public configuration & fault injection API
    # ------------------------------------------------------------------
    def setDialogHandler(self, handler: Optional[Callable[[QWidget, str, str, str], List[str]]]):
        """Attach a deterministic dialog handler while preserving raw invalid/duplicate paths."""
        self._externalDialogHandler = handler
        self.dropWidget.setDialogHandler(self._wrappedDialogHandler)

    def _wrappedDialogHandler(self, parent: QWidget, title: str, start_dir: str, file_filter: str) -> List[str]:
        if self._externalDialogHandler is None:
            return []
        result = self._externalDialogHandler(parent, title, start_dir, file_filter)
        raw_paths = [result] if isinstance(result, str) else list(result or [])
        if raw_paths:
            self.stagePaths(raw_paths, replace=not self.dropWidget.isAppendMode())
        # stagePaths already synchronized dropWidget, so return [] to prevent
        # DropMultiFilesWidget from re-emitting duplicate rejected/pathsChanged signals.
        return []

    def setWriterHook(self, hook: Optional[Callable[[PipelineFileItem, int, str], None]]):
        """Optional commit hook executed before write bookkeeping; raising aborts commit for retry."""
        self._writerHook = hook

    def setPostWriteNotifyHook(self, hook: Optional[Callable[[PipelineFileItem, int, str], None]]):
        """Optional hook called after commit bookkeeping completes; raising is isolated as a warning."""
        self._postWriteNotifyHook = hook

    def setAllowedExtensions(self, extensions: Sequence[str]):
        self._allowedExtensions = tuple(
            ext.lower() if str(ext).startswith(".") else f".{str(ext).lower()}"
            for ext in extensions
        )
        self._applyLocaleText()

    def setMaxFileSizeBytes(self, max_bytes: int):
        self._maxFileBytes = max(1, int(max_bytes))
        self._applyLocaleText()

    def setFaultConfig(self, config: FaultConfig):
        self._faultConfig = config
        self.faultPartialCheck.blockSignals(True)
        self.faultSlowCheck.blockSignals(True)
        self.faultPartialCheck.setChecked(config.transient_fail_count > 0 or bool(config.fail_on_first_attempt_paths))
        self.faultSlowCheck.setChecked(config.hold_preflight_response or config.hold_import_response)
        self.faultPartialCheck.blockSignals(False)
        self.faultSlowCheck.blockSignals(False)

    def faultConfig(self) -> FaultConfig:
        return self._faultConfig

    def setPreflightDelayMs(self, delay_ms: int):
        self._faultConfig.preflight_delay_ms = max(0, int(delay_ms))

    def setImportStepDelayMs(self, delay_ms: int):
        self._faultConfig.import_step_delay_ms = max(0, int(delay_ms))

    def setHoldPreflightResponse(self, hold: bool):
        self._faultConfig.hold_preflight_response = bool(hold)

    def setHoldImportResponse(self, hold: bool):
        self._faultConfig.hold_import_response = bool(hold)

    def setTransientFailFiles(self, paths: Sequence[str]):
        """Fail these files on attempt 1 and succeed on attempt 2."""
        self._faultConfig.fail_on_first_attempt_paths = {_norm_key(p) for p in paths if p}

    def setAlwaysFailFiles(self, paths: Sequence[str]):
        """Always fail these files on every attempt."""
        self._faultConfig.always_fail_paths = {_norm_key(p) for p in paths if p}

    def setTransientFailCount(self, count: int):
        """Fail the first ``count`` valid files on attempt 1 of an import run."""
        self._faultConfig.transient_fail_count = max(0, int(count))

    def setIdempotencyKey(self, key: str):
        self._customIdempotencyKey = str(key or "").strip()
        if self.idempotencyEdit.text() != self._customIdempotencyKey:
            self.idempotencyEdit.blockSignals(True)
            self.idempotencyEdit.setText(self._customIdempotencyKey)
            self.idempotencyEdit.blockSignals(False)

    def _onFaultPartialToggled(self, checked: bool):
        self._faultConfig.transient_fail_count = 2 if checked else 0

    def _onFaultSlowToggled(self, checked: bool):
        self._faultConfig.hold_preflight_response = bool(checked)
        self._faultConfig.hold_import_response = bool(checked)

    def _onIdempotencyTextChanged(self, text: str):
        self._customIdempotencyKey = str(text or "").strip()

    # ------------------------------------------------------------------
    # Public inspection API
    # ------------------------------------------------------------------
    def epochGuard(self) -> RequestEpochGuard:
        return self._epochGuard

    def submissionLock(self) -> SubmissionLock:
        return self._submissionLock

    def phase(self) -> PipelinePhase:
        return self._phase

    def isRunActive(self) -> bool:
        return self._activeRunKind is not None

    def currentRunEpoch(self) -> int:
        return self._runEpoch

    def currentSelectionEpoch(self) -> int:
        return self._selectionEpoch

    def items(self) -> List[PipelineFileItem]:
        return list(self._items)

    def stagedPaths(self) -> List[str]:
        return list(self._stagedRawPaths)

    def ignoredStaleCallbacks(self) -> int:
        return self._ignoredStaleCallbacks

    def ignoredDuplicateSubmits(self) -> int:
        return self._ignoredDuplicateSubmits

    def writeCountByPath(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for item in self._items:
            counts[item.path] = counts.get(item.path, 0) + item.write_count
        return counts

    def writeLog(self) -> List[Tuple[str, str, int, int]]:
        return list(self._writeLog)

    def notifyWarnings(self) -> List[Tuple[str, str, int, str]]:
        """Return isolated post-write notification warnings as ``(path, trace_id, run_epoch, warning)``."""
        return list(self._notifyWarnings)

    def committedIdempotencyKeys(self) -> Set[str]:
        return set(self._committedIdempotencyKeys)

    def deferredCallbacks(self) -> List[DeferredCallback]:
        return [cb for cb in self._deferredCallbacks if not cb.delivered]

    def deliverNextDeferredCallback(self) -> bool:
        """Deliver the oldest pending deferred callback. Returns True if applied, False if ignored/none."""
        pending = self.deferredCallbacks()
        if not pending:
            return False
        return self.deliverDeferredCallback(pending[0])

    def deliverDeferredCallback(self, handle: DeferredCallback) -> bool:
        """Deliver a specific deferred callback handle. Stale handles are discarded."""
        if handle.delivered:
            return False
        handle.delivered = True
        self._updateDeliverStaleButton()
        return bool(handle._invoke())

    def injectLatePreflightCallback(
        self,
        run_epoch: int,
        selection_epoch: int,
        results: Sequence[PipelineFileItem],
    ) -> bool:
        """Programmatic hook to simulate a late out-of-order preflight response."""
        token = _CancellationToken(
            epoch=run_epoch,
            selection_epoch=selection_epoch,
            kind="preflight",
            guard_token=RequestToken(scope="preflight", epoch=run_epoch),
        )
        if not self._isTokenCurrent(token):
            self._recordStaleIgnored("late_preflight_response", token=token)
            return False
        self._applyPreflightResults(token, list(results))
        return True

    def injectLateImportCallback(
        self,
        run_epoch: int,
        selection_epoch: int,
        item_id: str,
        status: ItemImportStatus,
        trace_id: str = "",
        error: str = "",
    ) -> bool:
        """Programmatic hook to simulate a late out-of-order import callback."""
        token = _CancellationToken(
            epoch=run_epoch,
            selection_epoch=selection_epoch,
            kind="import",
            guard_token=RequestToken(scope="import", epoch=run_epoch),
        )
        if not self._isTokenCurrent(token):
            self._recordStaleIgnored("late_import_callback", token=token)
            return False
        item = self._itemById.get(item_id)
        if item is None:
            self._recordStaleIgnored("unknown_item", token=token)
            return False
        self._finalizeItemOutcome(item, token, status, trace_id or self._newTraceId(token.epoch, item), error)
        return True

    # ------------------------------------------------------------------
    # Staging & DropZone synchronization
    # ------------------------------------------------------------------
    def stagePaths(self, raw_paths: Sequence[str], *, replace: bool = False) -> List[str]:
        """Stage raw paths (preserving missing, bad extension, oversized, and duplicates)."""
        cleaned = [os.path.normpath(str(p)) for p in raw_paths if p]
        if not cleaned and not replace:
            return list(self._stagedRawPaths)

        # Changing selection invalidates any active run epoch so late responses cannot overwrite it.
        if self.isRunActive():
            self._cancelToken(reason="selection_changed")

        self._selectionEpoch += 1
        if replace:
            self._stagedRawPaths = list(cleaned)
        else:
            self._stagedRawPaths.extend(cleaned)

        self._rebuildPendingItems()
        self._syncingFromDrop = True
        try:
            valid_for_zone = [p for p in self._stagedRawPaths if os.path.isfile(p)]
            if valid_for_zone:
                self.dropWidget.setFilePaths(valid_for_zone)
            elif replace:
                self.dropWidget.clear()
        finally:
            self._syncingFromDrop = False

        self._setPhase(PipelinePhase.IDLE)
        self.stateView.setState(ViewState.CONTENT if self._items else ViewState.EMPTY, animate=False)
        self.progressInfoBar.setVisible(False)
        self.startButton.reset()
        self._updateStepBar()
        self._renderTable()
        self._updateSummaryLabel()
        self._updateDiagnosticsLabel()
        self._updateActionStates()
        return list(self._stagedRawPaths)

    def _onDropPathsChanged(self, paths: List[str]):
        if self._syncingFromDrop:
            return
        existing_keys = {_norm_key(p) for p in self._stagedRawPaths}
        added = [p for p in paths if _norm_key(p) not in existing_keys]
        if added:
            self._selectionEpoch += 1
            if self.isRunActive():
                self._cancelToken(reason="selection_changed")
            self._stagedRawPaths.extend(added)
            self._rebuildPendingItems()
            self._setPhase(PipelinePhase.IDLE)
            self.stateView.setState(ViewState.CONTENT, animate=False)
            self._renderTable()
            self._updateStepBar()
            self._updateSummaryLabel()
            self._updateActionStates()

    def _onDropRejected(self, rejected_paths: List[str]):
        if self._syncingFromDrop or not rejected_paths:
            return
        if self.isRunActive():
            self._cancelToken(reason="selection_changed")
        self._selectionEpoch += 1
        self._stagedRawPaths.extend([os.path.normpath(str(p)) for p in rejected_paths if p])
        self._rebuildPendingItems()
        self._setPhase(PipelinePhase.IDLE)
        self.stateView.setState(ViewState.CONTENT if self._items else ViewState.EMPTY, animate=False)
        self._renderTable()
        self._updateStepBar()
        self._updateSummaryLabel()
        self._updateActionStates()

    def _onDropCleared(self):
        if self._syncingFromDrop:
            return
        self.clearAll(clear_drop_widget=False)

    def clearAll(self, *, clear_drop_widget: bool = True):
        """Clear selection, cancel any active run, and reset state to empty."""
        self._cancelToken(reason="cleared")
        self._selectionEpoch += 1
        self._stagedRawPaths.clear()
        self._items.clear()
        self._itemById.clear()
        self._activeQueue.clear()
        self._activeRunTotal = 0
        self._activeRunProcessed = 0
        self._activeRunSucceeded = 0
        self._activeRunFailed = 0
        self._activeIdempotencyKey = ""

        if clear_drop_widget:
            self._syncingFromDrop = True
            try:
                self.dropWidget.clear()
            finally:
                self._syncingFromDrop = False

        self.preflightButton.stop()
        self.startButton.reset()
        self.progressInfoBar.setVisible(False)
        self._setPhase(PipelinePhase.IDLE)
        self.stateView.setState(ViewState.EMPTY, animate=False)
        self._updateStepBar()
        self._renderTable()
        self._updateSummaryLabel()
        self._updateDiagnosticsLabel()
        self._updateActionStates()
        self._updateDeliverStaleButton()

    def _rebuildPendingItems(self):
        self._items.clear()
        self._itemById.clear()
        for raw in self._stagedRawPaths:
            self._itemSeq += 1
            item = PipelineFileItem(
                item_id=f"item-{self._itemSeq}",
                path=raw,
                norm_key=_norm_key(raw),
            )
            self._items.append(item)
            self._itemById[item.item_id] = item

    # ------------------------------------------------------------------
    # Preflight validation
    # ------------------------------------------------------------------
    def _validateItemsSnapshot(self, snapshot: Sequence[PipelineFileItem]) -> List[PipelineFileItem]:
        seen: Set[str] = set()
        results: List[PipelineFileItem] = []
        for src in snapshot:
            clone = PipelineFileItem(
                item_id=src.item_id,
                path=src.path,
                norm_key=src.norm_key,
            )
            if not os.path.exists(src.path) or not os.path.isfile(src.path):
                clone.preflight_status = ItemPreflightStatus.REJECTED
                clone.reject_reason = RejectReason.MISSING
                clone.preflight_message = _t(self, "文件不存在", "File missing")
                clone.import_status = ItemImportStatus.SKIPPED_INVALID
            elif src.norm_key in seen:
                clone.preflight_status = ItemPreflightStatus.REJECTED
                clone.reject_reason = RejectReason.DUPLICATE
                clone.preflight_message = _t(self, "重复文件", "Duplicate file")
                clone.import_status = ItemImportStatus.SKIPPED_INVALID
            else:
                ext = os.path.splitext(src.path)[1].lower()
                size = os.path.getsize(src.path)
                clone.size_bytes = size
                if self._allowedExtensions and ext not in self._allowedExtensions:
                    clone.preflight_status = ItemPreflightStatus.REJECTED
                    clone.reject_reason = RejectReason.BAD_EXTENSION
                    clone.preflight_message = _t(
                        self,
                        f"不支持的扩展名 ({ext or '无'})",
                        f"Unsupported extension ({ext or 'none'})",
                    )
                    clone.import_status = ItemImportStatus.SKIPPED_INVALID
                elif size > self._maxFileBytes:
                    clone.preflight_status = ItemPreflightStatus.REJECTED
                    clone.reject_reason = RejectReason.OVERSIZED
                    clone.preflight_message = _t(
                        self,
                        f"文件过大 ({size} > {self._maxFileBytes})",
                        f"File oversized ({size} > {self._maxFileBytes})",
                    )
                    clone.import_status = ItemImportStatus.SKIPPED_INVALID
                else:
                    seen.add(src.norm_key)
                    clone.preflight_status = ItemPreflightStatus.VALID
                    clone.reject_reason = RejectReason.NONE
                    clone.preflight_message = _t(self, "校验通过", "Valid")
                    clone.import_status = ItemImportStatus.QUEUED
            results.append(clone)
        return results

    def runPreflight(self) -> bool:
        """Start preflight validation on staged files. Returns True if accepted."""
        if not self._isAlive:
            return False
        if self.isRunActive():
            self._rejectActiveLock()
            self._recordDuplicateBlocked("preflight_while_active")
            return False

        if not self._items:
            self._setPhase(PipelinePhase.PREFLIGHT_EMPTY)
            self.stateView.setState(ViewState.EMPTY, animate=False)
            self._updateStepBar()
            self._updateSummaryLabel()
            self._updateActionStates()
            self._showToast(
                _t(self, "未选择文件", "No files selected"),
                _t(self, "请先拖放或浏览添加文件后再执行预检。", "Add files via drop or browse before preflight."),
                kind="warning",
            )
            return False

        if self._tryAcquireRunLock(None) is not None:
            self._recordDuplicateBlocked("preflight_while_active")
            return False

        token = self._beginRun("preflight")
        self.preflightButton.start()
        self.stateView.setState(ViewState.CONTENT, animate=False)
        self._setPhase(PipelinePhase.PREFLIGHT_RUNNING)
        self._updateStepBar()
        self._updateSummaryLabel()
        self._updateActionStates()

        snapshot = list(self._items)
        computed = self._validateItemsSnapshot(snapshot)

        if self._faultConfig.hold_preflight_response:
            self._captureDeferred(
                kind="preflight",
                token=token,
                description=f"preflight epoch={token.epoch}",
                fn=lambda: self._deliverPreflight(token, computed),
            )
            return True

        delay = self._faultConfig.preflight_delay_ms
        if delay > 0:
            self._scheduleTimer(delay, lambda: self._deliverPreflight(token, computed))
        else:
            self._deliverPreflight(token, computed)
        return True

    def _deliverPreflight(self, token: _CancellationToken, results: List[PipelineFileItem]) -> bool:
        if not self._isTokenCurrent(token):
            self._recordStaleIgnored(f"preflight_epoch_{token.epoch}", token=token)
            return False
        self._applyPreflightResults(token, results)
        return True

    def _applyPreflightResults(self, token: _CancellationToken, results: List[PipelineFileItem]):
        if not self._isTokenCurrent(token):
            self._recordStaleIgnored(f"preflight_epoch_{token.epoch}", token=token)
            return
        if token.guard_token is not None:
            self._epochGuard.accept(token.guard_token)
            self._epochGuard.release(token.guard_token)
        self._releaseRunLock(None, succeeded=False)
        self._activeRunKind = None
        self._activeToken = None
        self.preflightButton.stop()

        valid_count = 0
        rejected_count = 0
        for res in results:
            target = self._itemById.get(res.item_id)
            if target is None:
                continue
            target.size_bytes = res.size_bytes
            target.preflight_status = res.preflight_status
            target.reject_reason = res.reject_reason
            target.preflight_message = res.preflight_message
            if res.preflight_status == ItemPreflightStatus.VALID:
                valid_count += 1
                if target.import_status != ItemImportStatus.SUCCEEDED:
                    target.import_status = ItemImportStatus.QUEUED
            else:
                rejected_count += 1
                target.import_status = ItemImportStatus.SKIPPED_INVALID

        if valid_count == 0:
            self._setPhase(PipelinePhase.PREFLIGHT_ALL_INVALID)
            self.stateView.setState(ViewState.ERROR, animate=False)
            self._showToast(
                _t(self, "预检未通过", "Preflight failed"),
                _t(self, "所有文件均无效，无法开始导入。", "All staged files are invalid; import blocked."),
                kind="error",
            )
        else:
            self._setPhase(PipelinePhase.PREFLIGHT_READY)
            self.stateView.setState(ViewState.CONTENT, animate=False)
            self._showToast(
                _t(self, "预检完成", "Preflight complete"),
                _t(
                    self,
                    f"有效 {valid_count} 项，拒绝 {rejected_count} 项。",
                    f"{valid_count} valid, {rejected_count} rejected.",
                ),
                kind="success" if rejected_count == 0 else "warning",
            )

        self._renderTable()
        self._updateStepBar()
        self._updateSummaryLabel()
        self._updateDiagnosticsLabel()
        self._updateActionStates()
        self.preflightCompleted.emit(valid_count, rejected_count)

    # ------------------------------------------------------------------
    # Import & Retry Failed Only
    # ------------------------------------------------------------------
    def _computeBatchIdempotencyKey(self, valid_items: Sequence[PipelineFileItem]) -> str:
        if self._customIdempotencyKey:
            return self._customIdempotencyKey
        digest = hashlib.sha256()
        for p in sorted(it.norm_key for it in valid_items):
            digest.update(p.encode("utf-8", errors="replace"))
            digest.update(b"\n")
        return f"batch-{digest.hexdigest()[:12]}"

    def _validItems(self) -> List[PipelineFileItem]:
        return [it for it in self._items if it.preflight_status == ItemPreflightStatus.VALID]

    def _retryableItems(self) -> List[PipelineFileItem]:
        return [
            it
            for it in self._items
            if it.preflight_status == ItemPreflightStatus.VALID
            and it.import_status in (ItemImportStatus.FAILED, ItemImportStatus.CANCELLED)
            and it.write_count == 0
        ]

    def startImport(self) -> bool:
        """Start importing valid preflighted items. Blocks duplicates and invalid-only batches."""
        if not self._isAlive:
            return False
        if self.isRunActive():
            self._rejectActiveLock()
            self._recordDuplicateBlocked("import_while_active")
            return False

        if not self._items:
            self._setPhase(PipelinePhase.PREFLIGHT_EMPTY)
            self.stateView.setState(ViewState.EMPTY, animate=False)
            self._updateStepBar()
            self._updateSummaryLabel()
            self._updateActionStates()
            self._showToast(
                _t(self, "未选择文件", "No files selected"),
                _t(self, "请先添加文件并运行预检。", "Add files and run preflight first."),
                kind="warning",
            )
            return False

        if all(it.preflight_status == ItemPreflightStatus.PENDING for it in self._items):
            # Auto-run preflight synchronously when caller starts directly after staging.
            if self._faultConfig.hold_preflight_response or self._faultConfig.preflight_delay_ms > 0:
                return self.runPreflight()
            if self._tryAcquireRunLock(None) is not None:
                self._recordDuplicateBlocked("import_while_active")
                return False
            computed = self._validateItemsSnapshot(self._items)
            fake_token = self._beginRun("preflight")
            self._applyPreflightResults(fake_token, computed)

        valid = self._validItems()
        if not valid:
            self._setPhase(PipelinePhase.PREFLIGHT_ALL_INVALID)
            self.stateView.setState(ViewState.ERROR, animate=False)
            self._updateStepBar()
            self._updateSummaryLabel()
            self._updateActionStates()
            self._showToast(
                _t(self, "没有有效文件", "No valid files"),
                _t(self, "无法对全部无效的文件启动导入。", "Cannot import when all files are invalid."),
                kind="error",
            )
            return False

        batch_key = self._computeBatchIdempotencyKey(valid)
        lock_err = self._tryAcquireRunLock(batch_key)
        if lock_err == "duplicate" or batch_key in self._committedIdempotencyKeys:
            if lock_err is None:
                self._releaseRunLock(batch_key, succeeded=True)
            self._recordDuplicateBlocked(f"idempotency_key:{batch_key}")
            self._showToast(
                _t(self, "已忽略重复提交", "Duplicate submit ignored"),
                _t(
                    self,
                    f"幂等键 {batch_key} 已提交完成，未重复写入。",
                    f"Idempotency key {batch_key} already committed; skipped duplicate write.",
                ),
                kind="info",
            )
            return False
        if lock_err is not None:
            self._recordDuplicateBlocked("import_while_active")
            return False

        pending_targets = [it for it in valid if it.import_status != ItemImportStatus.SUCCEEDED and it.write_count == 0]
        if not pending_targets:
            self._releaseRunLock(batch_key, succeeded=True)
            self._committedIdempotencyKeys.add(batch_key)
            self._recordDuplicateBlocked("batch_already_succeeded")
            return False

        return self._launchImportQueue(pending_targets, batch_key=batch_key, is_retry=False, lock_acquired=True)

    def retryFailedOnly(self) -> bool:
        """Re-run ONLY failed or cancelled items, strictly skipping succeeded items."""
        if not self._isAlive:
            return False
        if self.isRunActive():
            self._rejectActiveLock()
            self._recordDuplicateBlocked("retry_while_active")
            return False

        retry_targets = self._retryableItems()
        if not retry_targets:
            self._recordDuplicateBlocked("no_failed_items_to_retry")
            return False

        batch_key = self._computeBatchIdempotencyKey(self._validItems())
        lock_err = self._tryAcquireRunLock(batch_key)
        if lock_err == "duplicate":
            self._recordDuplicateBlocked(f"idempotency_key:{batch_key}")
            return False
        if lock_err is not None:
            self._recordDuplicateBlocked("retry_while_active")
            return False
        return self._launchImportQueue(retry_targets, batch_key=batch_key, is_retry=True, lock_acquired=True)

    def _launchImportQueue(
        self,
        targets: List[PipelineFileItem],
        *,
        batch_key: str,
        is_retry: bool,
        lock_acquired: bool = False,
    ) -> bool:
        if not lock_acquired:
            lock_err = self._tryAcquireRunLock(batch_key)
            if lock_err is not None:
                self._recordDuplicateBlocked(
                    f"idempotency_key:{batch_key}" if lock_err == "duplicate" else "import_while_active"
                )
                return False
        token = self._beginRun("import")
        self._activeIdempotencyKey = batch_key
        self._activeQueue = [it.item_id for it in targets]
        self._activeRunTotal = len(targets)
        self._activeRunProcessed = 0
        self._activeRunSucceeded = 0
        self._activeRunFailed = 0
        self._activeRunIsRetry = is_retry
        self._transientAssignedInRun.clear()

        if not is_retry and self._faultConfig.transient_fail_count > 0:
            for item in targets[: self._faultConfig.transient_fail_count]:
                self._transientAssignedInRun.add(item.norm_key)

        for it in targets:
            it.import_status = ItemImportStatus.QUEUED
            it.last_error = ""

        self.stateView.setState(ViewState.CONTENT, animate=False)
        self._setPhase(PipelinePhase.IMPORT_RUNNING)

        self.startButton.setRange(0, max(1, self._activeRunTotal))
        self.startButton.resume()
        self.startButton.setValue(0)
        self._updateStartButtonText()

        self.progressInfoBar.setRange(0, max(1, self._activeRunTotal))
        self.progressInfoBar.setValue(0)
        self.progressInfoBar.resume()
        self.progressInfoBar.setTitle(
            _t(self, "正在重试失败项", "Retrying failed items")
            if is_retry
            else _t(self, "正在导入文件", "Importing files")
        )
        self.progressInfoBar.setContent(f"0 / {self._activeRunTotal}")
        self.progressInfoBar.setVisible(True)

        self._ensureProgressToast(
            self.progressInfoBar.title,
            f"0 / {self._activeRunTotal}",
            self._activeRunTotal,
        )

        self._renderTable()
        self._updateStepBar()
        self._updateSummaryLabel()
        self._updateDiagnosticsLabel()
        self._updateActionStates()

        self._processNextQueuedItem(token)
        return True

    def _newTraceId(self, run_epoch: int, item: PipelineFileItem) -> str:
        short = uuid.uuid4().hex[:6].upper()
        return f"TR-E{run_epoch}-A{item.attempt_count}-{short}"

    def _shouldFailAttempt(self, item: PipelineFileItem) -> Tuple[bool, str]:
        if item.norm_key in self._faultConfig.always_fail_paths:
            return True, _t(self, "注入的永久错误", "Injected permanent error")
        if item.attempt_count == 1 and (
            item.norm_key in self._faultConfig.fail_on_first_attempt_paths
            or item.norm_key in self._transientAssignedInRun
        ):
            return True, _t(self, "注入的首轮瞬时错误", "Injected transient error (attempt 1)")
        return False, ""

    def _processNextQueuedItem(self, token: _CancellationToken):
        if not self._isTokenCurrent(token):
            return
        if not self._activeQueue:
            self._finishImportRun(token)
            return

        item_id = self._activeQueue.pop(0)
        item = self._itemById.get(item_id)
        if item is None:
            self._processNextQueuedItem(token)
            return

        # Never re-write an already succeeded item under any circumstances.
        if item.import_status == ItemImportStatus.SUCCEEDED or item.write_count > 0:
            self._processNextQueuedItem(token)
            return

        item.import_status = ItemImportStatus.RUNNING
        item.attempt_count += 1
        trace_id = self._newTraceId(token.epoch, item)
        item.trace_id = trace_id
        self._renderTable()

        should_fail, err_msg = self._shouldFailAttempt(item)
        outcome_status = ItemImportStatus.FAILED if should_fail else ItemImportStatus.SUCCEEDED

        def _commit_step() -> bool:
            if not self._isTokenCurrent(token):
                self._recordStaleIgnored(f"import_epoch_{token.epoch}_{item.item_id}", token=token)
                return False
            if item.import_status != ItemImportStatus.RUNNING:
                self._processNextQueuedItem(token)
                return False
            try:
                self._finalizeItemOutcome(item, token, outcome_status, trace_id, err_msg)
            except Exception as exc:
                # Defensive guard so no exception escapes timer callbacks or leaves item RUNNING.
                if item.import_status == ItemImportStatus.RUNNING:
                    item.import_status = ItemImportStatus.FAILED
                    item.last_error = _t(
                        self,
                        f"提交异常: {type(exc).__name__}: {exc} [{trace_id}]",
                        f"Commit error: {type(exc).__name__}: {exc} [{trace_id}]",
                    )
                    self._activeRunFailed += 1
                    item.attempt_history.append(
                        AttemptRecord(
                            attempt=item.attempt_count,
                            run_epoch=token.epoch,
                            trace_id=trace_id,
                            status=ItemImportStatus.FAILED.value,
                            error=item.last_error,
                            timestamp=_now_iso(),
                            wrote=False,
                        )
                    )
                    self._activeRunProcessed += 1
                    self._renderTable()
                    self._updateSummaryLabel()
            if self._isTokenCurrent(token):
                self._processNextQueuedItem(token)
            return True

        if self._faultConfig.hold_import_response:
            self._captureDeferred(
                kind="import",
                token=token,
                description=f"import epoch={token.epoch} item={os.path.basename(item.path)}",
                fn=_commit_step,
            )
            return

        delay = self._faultConfig.import_step_delay_ms
        if delay > 0:
            self._scheduleTimer(delay, _commit_step)
        else:
            _commit_step()

    def _finalizeItemOutcome(
        self,
        item: PipelineFileItem,
        token: _CancellationToken,
        status: ItemImportStatus,
        trace_id: str,
        error: str = "",
    ):
        ts = _now_iso()
        item.trace_id = trace_id
        item.completed_at = ts

        wrote = False
        if status == ItemImportStatus.SUCCEEDED:
            if item.write_count == 0:
                commit_error = ""
                if self._writerHook is not None:
                    try:
                        self._writerHook(item, token.epoch, trace_id)
                    except Exception as exc:
                        commit_error = f"{type(exc).__name__}: {exc} [{trace_id}]"
                if commit_error:
                    item.import_status = ItemImportStatus.FAILED
                    item.last_error = _t(
                        self,
                        f"写入提交失败: {commit_error}",
                        f"Writer commit failed: {commit_error}",
                    )
                    self._activeRunFailed += 1
                else:
                    item.write_count += 1
                    item.committed_key = self._activeIdempotencyKey
                    wrote = True
                    self._writeLog.append((item.path, trace_id, token.epoch, item.attempt_count))
                    item.import_status = ItemImportStatus.SUCCEEDED
                    item.last_error = ""
                    self._activeRunSucceeded += 1
            else:
                item.import_status = ItemImportStatus.SUCCEEDED
                item.last_error = ""
                self._activeRunSucceeded += 1
        elif status == ItemImportStatus.FAILED:
            item.import_status = ItemImportStatus.FAILED
            item.last_error = error or _t(self, "导入失败", "Import failed")
            self._activeRunFailed += 1
        else:
            item.import_status = ItemImportStatus.CANCELLED
            item.last_error = error or _t(self, "已取消", "Cancelled")

        item.attempt_history.append(
            AttemptRecord(
                attempt=item.attempt_count,
                run_epoch=token.epoch,
                trace_id=trace_id,
                status=item.import_status.value,
                error=item.last_error,
                timestamp=ts,
                wrote=wrote,
            )
        )

        self._activeRunProcessed += 1
        self.startButton.setValue(self._activeRunProcessed)
        self._updateStartButtonText()
        self.progressInfoBar.setValue(self._activeRunProcessed)
        self.progressInfoBar.setContent(f"{self._activeRunProcessed} / {self._activeRunTotal}")
        if self._activeProgressToast is not None and isValid(self._activeProgressToast):
            self._activeProgressToast.setValue(self._activeRunProcessed)
            self._activeProgressToast.setContent(f"{self._activeRunProcessed} / {self._activeRunTotal}")

        self._renderTable()
        self._updateSummaryLabel()

        if wrote:
            self.itemWritten.emit(item.path, trace_id, item.write_count)
            if self._postWriteNotifyHook is not None:
                try:
                    self._postWriteNotifyHook(item, token.epoch, trace_id)
                except Exception as exc:
                    warning_msg = f"Post-write notification failed ({type(exc).__name__}): {exc} [{trace_id}]"
                    self._notifyWarnings.append((item.path, trace_id, token.epoch, warning_msg))
                    item.notify_warnings.append(warning_msg)
                    self._updateDiagnosticsLabel()

    def _finishImportRun(self, token: _CancellationToken):
        if not self._isTokenCurrent(token):
            return
        if token.guard_token is not None:
            self._epochGuard.accept(token.guard_token)
            self._epochGuard.release(token.guard_token)
        self._activeRunKind = None
        self._activeToken = None
        self._activeQueue.clear()

        valid = self._validItems()
        succeeded_total = sum(1 for it in valid if it.import_status == ItemImportStatus.SUCCEEDED)
        failed_total = sum(1 for it in valid if it.import_status == ItemImportStatus.FAILED)
        cancelled_total = sum(1 for it in valid if it.import_status == ItemImportStatus.CANCELLED)

        if failed_total > 0 or cancelled_total > 0:
            self._releaseRunLock(self._activeIdempotencyKey, succeeded=False)
            self._setPhase(PipelinePhase.PARTIAL_FAILURE if failed_total > 0 else PipelinePhase.CANCELLED)
            self.startButton.error()
            self.progressInfoBar.error()
            self.progressInfoBar.setTitle(_t(self, "导入部分失败", "Import finished with errors"))
            self.progressInfoBar.setContent(
                _t(
                    self,
                    f"成功 {succeeded_total}，失败 {failed_total}，取消 {cancelled_total}。可点击“仅重试失败项”。",
                    f"{succeeded_total} succeeded, {failed_total} failed, {cancelled_total} cancelled. Retry failed only.",
                )
            )
            if self._activeProgressToast is not None and isValid(self._activeProgressToast):
                self._activeProgressToast.error()
            self._showToast(
                _t(self, "部分文件失败", "Partial failure"),
                _t(
                    self,
                    f"已完成 {succeeded_total} 项，失败 {failed_total} 项；按 Ctrl+R 仅重试失败项。",
                    f"{succeeded_total} succeeded, {failed_total} failed; press Ctrl+R to retry failed only.",
                ),
                kind="error",
            )
        else:
            self._releaseRunLock(self._activeIdempotencyKey, succeeded=True)
            if self._activeIdempotencyKey:
                self._committedIdempotencyKeys.add(self._activeIdempotencyKey)
            self._setPhase(PipelinePhase.COMPLETED)
            self.startButton.resume()
            self.startButton.setValue(self.startButton.maximum())
            self.progressInfoBar.resume()
            self.progressInfoBar.setTitle(_t(self, "导入全部完成", "Import complete"))
            self.progressInfoBar.setContent(
                _t(
                    self,
                    f"{succeeded_total}/{len(valid)} 项已成功写入（幂等键：{self._activeIdempotencyKey}）。",
                    f"{succeeded_total}/{len(valid)} committed (key: {self._activeIdempotencyKey}).",
                )
            )
            if self._activeProgressToast is not None and isValid(self._activeProgressToast):
                self._activeProgressToast.resume()
                self._activeProgressToast.setValue(self._activeProgressToast.maximum())
            self._showToast(
                _t(self, "导入完成", "Import succeeded"),
                _t(
                    self,
                    f"{succeeded_total}/{len(valid)} 项成功写入，每项写入计数均为 1。",
                    f"{succeeded_total}/{len(valid)} succeeded with exact write_count == 1.",
                ),
                kind="success",
            )

        self._renderTable()
        self._updateStepBar()
        self._updateSummaryLabel()
        self._updateDiagnosticsLabel()
        self._updateActionStates()
        self.importCompleted.emit(succeeded_total, failed_total, cancelled_total)

    def cancelActiveRun(self) -> bool:
        """Cancel any active preflight or import run cleanly."""
        if not self.isRunActive():
            return False
        kind = self._activeRunKind
        old_epoch = self._runEpoch
        self._cancelToken(reason="user_cancel")

        if kind == "preflight":
            self.preflightButton.stop()
            self._setPhase(PipelinePhase.CANCELLED)
            self._showToast(
                _t(self, "预检已取消", "Preflight cancelled"),
                _t(self, f"已取消预检任务（轮次 {old_epoch}）。", f"Cancelled preflight run (epoch {old_epoch})."),
                kind="warning",
            )
        elif kind == "import":
            ts = _now_iso()
            for it in self._items:
                if it.preflight_status == ItemPreflightStatus.VALID and it.import_status in (
                    ItemImportStatus.RUNNING,
                    ItemImportStatus.QUEUED,
                ):
                    it.import_status = ItemImportStatus.CANCELLED
                    it.last_error = _t(self, "用户取消", "Cancelled by user")
                    it.completed_at = ts
                    if it.attempt_count > 0:
                        it.attempt_history.append(
                            AttemptRecord(
                                attempt=it.attempt_count,
                                run_epoch=old_epoch,
                                trace_id=it.trace_id or f"CANCEL-E{old_epoch}",
                                status=ItemImportStatus.CANCELLED.value,
                                error=it.last_error,
                                timestamp=ts,
                                wrote=False,
                            )
                        )
            self._activeQueue.clear()
            self.startButton.pause()
            self.progressInfoBar.pause()
            self.progressInfoBar.setTitle(_t(self, "导入已取消", "Import cancelled"))
            self.progressInfoBar.setContent(
                _t(
                    self,
                    "已完成文件不会被重复写入；按 Ctrl+R 仅重试未完成项。",
                    "Completed files will not be re-written; press Ctrl+R to retry remaining items.",
                )
            )
            if self._activeProgressToast is not None and isValid(self._activeProgressToast):
                self._activeProgressToast.pause()
            self._setPhase(PipelinePhase.CANCELLED)
            self._showToast(
                _t(self, "导入已取消", "Import cancelled"),
                _t(self, f"已取消导入轮次 {old_epoch}，迟到回调将被丢弃。", f"Cancelled epoch {old_epoch}; late callbacks will be ignored."),
                kind="warning",
            )

        self._renderTable()
        self._updateStepBar()
        self._updateSummaryLabel()
        self._updateDiagnosticsLabel()
        self._updateActionStates()
        return True

    # ------------------------------------------------------------------
    # Epoch, token & submission-lock helpers (backed by workflow_guard)
    # ------------------------------------------------------------------
    def _tryAcquireRunLock(self, batch_key: Optional[str]) -> Optional[str]:
        if not self._submissionLock.acquire(_PIPELINE_ACTIVE_RUN_KEY):
            return "in_flight"
        if batch_key:
            if not self._submissionLock.acquire(batch_key):
                self._submissionLock.complete(_PIPELINE_ACTIVE_RUN_KEY, succeeded=False)
                if self._submissionLock.isCommitted(batch_key):
                    return "duplicate"
                return "in_flight"
        return None

    def _releaseRunLock(self, batch_key: Optional[str], *, succeeded: bool) -> None:
        if batch_key:
            self._submissionLock.complete(batch_key, succeeded=succeeded)
        self._submissionLock.complete(_PIPELINE_ACTIVE_RUN_KEY, succeeded=False)

    def _rejectActiveLock(self) -> None:
        if self._activeIdempotencyKey and self._submissionLock.isInFlight(self._activeIdempotencyKey):
            self._submissionLock.acquire(self._activeIdempotencyKey)
        else:
            self._submissionLock.acquire(_PIPELINE_ACTIVE_RUN_KEY)

    def _beginRun(self, kind: str) -> _CancellationToken:
        if self._activeRunKind is not None and self._activeRunKind != kind:
            self._epochGuard.cancel(self._activeRunKind)
        guard_token = self._epochGuard.begin(kind)
        self._runEpoch = guard_token.epoch
        token = _CancellationToken(
            epoch=guard_token.epoch,
            selection_epoch=self._selectionEpoch,
            kind=kind,
            guard_token=guard_token,
        )
        self._activeToken = token
        self._activeRunKind = kind
        return token

    def _cancelToken(self, reason: str = "cancel"):
        had_active = self._activeRunKind is not None or self._activeToken is not None
        if self._activeToken is not None:
            self._activeToken.cancelled = True
            self._activeToken = None
        self._epochGuard.cancel(None)
        self._releaseRunLock(self._activeIdempotencyKey or None, succeeded=False)
        if had_active:
            # Keep _runEpoch strictly increasing past cancelled epochs.
            self._runEpoch += 1
            self._activeRunKind = None
        if isValid(self.preflightButton):
            self.preflightButton.stop()

    def _isTokenCurrent(self, token: _CancellationToken) -> bool:
        guard_tok = token.guard_token if token.guard_token is not None else RequestToken(scope=token.kind, epoch=token.epoch)
        return (
            self._isAlive
            and not token.cancelled
            and self._epochGuard.isCurrent(guard_tok)
            and token.epoch == self._runEpoch
            and token.selection_epoch == self._selectionEpoch
            and self._activeToken is token
        )

    def _recordStaleIgnored(self, detail: str, *, token: Optional[_CancellationToken] = None):
        guard_tok = token.guard_token if token is not None else None
        if guard_tok is not None and not self._epochGuard.isCurrent(guard_tok):
            self._epochGuard.accept(guard_tok)
        else:
            self._epochGuard.accept(None)
        self._ignoredStaleCallbacks += 1
        self._updateDiagnosticsLabel()
        self.staleCallbackIgnored.emit(detail)

    def _recordDuplicateBlocked(self, detail: str):
        self._ignoredDuplicateSubmits += 1
        self._updateDiagnosticsLabel()
        self.duplicateSubmitBlocked.emit(detail)

    def _captureDeferred(self, *, kind: str, token: _CancellationToken, description: str, fn: Callable[[], bool]):
        handle = DeferredCallback(
            handle_id=f"def-{len(self._deferredCallbacks) + 1}",
            kind=kind,
            run_epoch=token.epoch,
            selection_epoch=token.selection_epoch,
            description=description,
            _invoke=fn,
        )
        self._deferredCallbacks.append(handle)
        self._updateDeliverStaleButton()
        self._updateDiagnosticsLabel()
        return handle

    def _updateDeliverStaleButton(self):
        if isValid(self.deliverStaleButton):
            self.deliverStaleButton.setEnabled(bool(self.deferredCallbacks()))

    # ------------------------------------------------------------------
    # Rendering & UI state synchronization
    # ------------------------------------------------------------------
    def _setPhase(self, phase: PipelinePhase):
        if phase != self._phase:
            self._phase = phase
            self.phaseChanged.emit(phase.value)

    def _updateStepBar(self):
        bar = self.stepProgressBar
        for i in range(bar.count()):
            bar.setStepStatus(i, None)
        p = self._phase
        if p == PipelinePhase.IDLE:
            if self._items:
                bar.setStepStatus(0, StepStatus.COMPLETED)
                bar.setCurrentStep(1)
            else:
                bar.setCurrentStep(0)
        elif p == PipelinePhase.PREFLIGHT_EMPTY:
            bar.setCurrentStep(0)
            bar.setStepStatus(0, StepStatus.ERROR)
        elif p == PipelinePhase.PREFLIGHT_RUNNING:
            bar.setStepStatus(0, StepStatus.COMPLETED)
            bar.setCurrentStep(1)
            bar.setStepStatus(1, StepStatus.ACTIVE)
        elif p == PipelinePhase.PREFLIGHT_ALL_INVALID:
            bar.setStepStatus(0, StepStatus.COMPLETED)
            bar.setCurrentStep(1)
            bar.setStepStatus(1, StepStatus.ERROR)
        elif p == PipelinePhase.PREFLIGHT_READY:
            bar.setStepStatus(0, StepStatus.COMPLETED)
            bar.setStepStatus(1, StepStatus.COMPLETED)
            bar.setCurrentStep(2)
        elif p == PipelinePhase.IMPORT_RUNNING:
            bar.setStepStatus(0, StepStatus.COMPLETED)
            bar.setStepStatus(1, StepStatus.COMPLETED)
            bar.setCurrentStep(2)
            bar.setStepStatus(2, StepStatus.ACTIVE)
        elif p in (PipelinePhase.PARTIAL_FAILURE, PipelinePhase.CANCELLED):
            bar.setStepStatus(0, StepStatus.COMPLETED)
            bar.setStepStatus(1, StepStatus.COMPLETED)
            bar.setCurrentStep(2)
            bar.setStepStatus(2, StepStatus.ERROR)
        elif p == PipelinePhase.COMPLETED:
            for i in range(4):
                bar.setStepStatus(i, StepStatus.COMPLETED)
            bar.setCurrentStep(3)

    def _updateActionStates(self):
        active = self.isRunActive()
        has_items = bool(self._items)
        has_valid = bool(self._validItems())
        has_retryable = bool(self._retryableItems())

        self.preflightButton.setEnabled(not active)
        self.startButton.setEnabled(not active and (not has_items or has_valid or all(
            it.preflight_status == ItemPreflightStatus.PENDING for it in self._items
        )))
        self.cancelButton.setEnabled(active)
        self.retryButton.setEnabled(not active and has_retryable)
        self.clearButton.setEnabled(has_items or active)
        self._updateStartButtonText()

    def _updateSummaryLabel(self):
        zh = _is_zh_widget(self)
        total = len(self._items)
        valid = sum(1 for it in self._items if it.preflight_status == ItemPreflightStatus.VALID)
        rejected = sum(1 for it in self._items if it.preflight_status == ItemPreflightStatus.REJECTED)
        succeeded = sum(1 for it in self._items if it.import_status == ItemImportStatus.SUCCEEDED)
        failed = sum(1 for it in self._items if it.import_status == ItemImportStatus.FAILED)
        cancelled = sum(1 for it in self._items if it.import_status == ItemImportStatus.CANCELLED)

        if zh:
            self.summaryLabel.setText(
                f"状态：{self._phase.value} | 总计 {total} | 有效 {valid} | 拒绝 {rejected} | "
                f"成功 {succeeded} | 失败 {failed} | 已取消 {cancelled}"
            )
        else:
            self.summaryLabel.setText(
                f"Phase: {self._phase.value} | Total {total} | Valid {valid} | Rejected {rejected} | "
                f"Succeeded {succeeded} | Failed {failed} | Cancelled {cancelled}"
            )

    def _updateDiagnosticsLabel(self):
        zh = _is_zh_widget(self)
        pending_def = len(self.deferredCallbacks())
        if zh:
            self.diagnosticsLabel.setText(
                f"轮次 Epoch: {self._runEpoch} | 选择 Epoch: {self._selectionEpoch} | "
                f"丢弃过期回调: {self._ignoredStaleCallbacks} | 拦截重复提交: {self._ignoredDuplicateSubmits} | "
                f"挂起响应: {pending_def} | 已提交键: {len(self._committedIdempotencyKeys)} | "
                f"通知警告: {len(self._notifyWarnings)}"
            )
        else:
            self.diagnosticsLabel.setText(
                f"Run Epoch: {self._runEpoch} | Selection Epoch: {self._selectionEpoch} | "
                f"Ignored Stale Callbacks: {self._ignoredStaleCallbacks} | Blocked Duplicates: {self._ignoredDuplicateSubmits} | "
                f"Held Responses: {pending_def} | Committed Keys: {len(self._committedIdempotencyKeys)} | "
                f"Notify Warnings: {len(self._notifyWarnings)}"
            )

    def _formatPreflightCell(self, item: PipelineFileItem) -> str:
        if item.preflight_status == ItemPreflightStatus.PENDING:
            return _t(self, "待预检", "Pending")
        if item.preflight_status == ItemPreflightStatus.VALID:
            return _t(self, "有效", "Valid")
        return f"{_t(self, '拒绝', 'Rejected')}: {item.reject_reason.value}"

    def _formatStatusCell(self, item: PipelineFileItem) -> str:
        labels = {
            ItemImportStatus.PENDING: ("待处理", "Pending"),
            ItemImportStatus.SKIPPED_INVALID: ("已跳过", "Skipped"),
            ItemImportStatus.QUEUED: ("排队中", "Queued"),
            ItemImportStatus.RUNNING: ("导入中", "Running"),
            ItemImportStatus.SUCCEEDED: ("成功", "Succeeded"),
            ItemImportStatus.FAILED: ("失败", "Failed"),
            ItemImportStatus.CANCELLED: ("已取消", "Cancelled"),
        }
        zh_text, en_text = labels[item.import_status]
        return zh_text if _is_zh_widget(self) else en_text

    def _renderTable(self):
        if not isValid(self.resultTable):
            return
        self.resultTable.setRowCount(len(self._items))
        err_color = semanticColor(SemanticColor.ERROR, widget=self)
        ok_color = semanticColor(SemanticColor.SUCCESS, widget=self)
        warn_color = semanticColor(SemanticColor.WARNING, widget=self)

        for row, item in enumerate(self._items):
            if item.last_error:
                err_or_trace = (
                    item.last_error
                    if item.trace_id and item.trace_id in item.last_error
                    else f"{item.last_error} [{item.trace_id}]".strip()
                )
            else:
                err_or_trace = item.trace_id or item.preflight_message
            values = [
                item.path,
                self._formatPreflightCell(item),
                self._formatStatusCell(item),
                str(item.attempt_count),
                str(item.write_count),
                err_or_trace,
                item.completed_at,
            ]
            for col, text in enumerate(values):
                cell = QTableWidgetItem(text)
                if col == 1 and item.preflight_status == ItemPreflightStatus.REJECTED:
                    cell.setForeground(err_color)
                elif col == 1 and item.preflight_status == ItemPreflightStatus.VALID:
                    cell.setForeground(ok_color)
                elif col == 2:
                    if item.import_status == ItemImportStatus.SUCCEEDED:
                        cell.setForeground(ok_color)
                    elif item.import_status == ItemImportStatus.FAILED:
                        cell.setForeground(err_color)
                    elif item.import_status in (ItemImportStatus.CANCELLED, ItemImportStatus.SKIPPED_INVALID):
                        cell.setForeground(warn_color)
                self.resultTable.setItem(row, col, cell)


class DropImportPipelineWindow(QMainWindow):
    """Standalone runnable window hosting ``DropImportPipelinePage``."""

    def __init__(self, parent: Optional[QWidget] = None, *, locale: Optional[QLocale] = None):
        super().__init__(parent)
        self.page = DropImportPipelinePage(self, locale=locale)
        self.setCentralWidget(self.page)
        self.resize(980, 720)
        self.setMinimumSize(640, 520)
        self._updateTitle()

    def _updateTitle(self):
        self.setWindowTitle(
            "拖放导入流水线 — M22 Workflow"
            if _is_zh_widget(self.page)
            else "Drag-Drop Import Pipeline — M22 Workflow"
        )

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LocaleChange and hasattr(self, "page"):
            self._updateTitle()

    def closeEvent(self, event):
        if hasattr(self, "page") and isValid(self.page):
            self.page.shutdown()
        super().closeEvent(event)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Launch the standalone Drop Import Pipeline application."""
    app = QApplication.instance() or QApplication(list(argv) if argv is not None else sys.argv)
    window = DropImportPipelineWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
