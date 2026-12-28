# coding:utf-8
"""Extended M16 cards reusing M8 widgets: tool progress, editable diff approval, attachments, 3D citations."""
from __future__ import annotations

from typing import Callable, List, Optional, Sequence

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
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
from ...common.icon import FluentIcon
from ...common.theme_qss_adapter import build_scrollbar_qss
from ..widgets._m3_utils import isQtValid
from ..widgets.ai_cards import (
    CitationView,
    ToolCallCard,
    ToolCallStatus,
)
from ..widgets.button import PrimaryPushButton, PushButton, TransparentToolButton
from ..widgets.diff_view import DiffView
from ..widgets.label import BodyLabel, CaptionLabel, StrongBodyLabel
from ..widgets.status_badge import StatusBadge, StatusLevel
from .events import AttachmentResolveResult, CitationLocateResult
from .models import (
    ApprovalRecord,
    AttachmentRef,
    SceneCitationRef,
    ToolCallRecord,
    formatByteSize,
)


def _toToolStatus(raw: str) -> ToolCallStatus:
    try:
        return ToolCallStatus(str(raw or "pending").lower())
    except ValueError:
        return ToolCallStatus.PENDING


# ======================================================================
# 1. ExtendedToolCallCard (reuses M8 ToolCallCard)
# ======================================================================

class ExtendedToolCallCard(QFrame):
    """Wraps M8 ToolCallCard with callId, live progress bar, and historical-only badge."""

    copied = Signal(str)

    def __init__(self, record: ToolCallRecord, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("ExtendedToolCallCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self._record = record

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.metaBar = QWidget(self)
        ml = QHBoxLayout(self.metaBar)
        ml.setContentsMargins(6, 2, 6, 0)
        ml.setSpacing(6)
        self.callIdLabel = CaptionLabel(f"调用ID: {record.callId}", self.metaBar)
        self.callIdLabel.setObjectName("extToolCallId")
        self.historyBadge = StatusBadge("历史记录（不重执行）", StatusLevel.NEUTRAL, parent=self.metaBar)
        self.historyBadge.setVisible(bool(record.historical))
        self.progressTextLabel = CaptionLabel(record.progressText, self.metaBar)
        self.progressTextLabel.setVisible(bool(record.progressText))

        ml.addWidget(self.callIdLabel)
        ml.addWidget(self.historyBadge)
        ml.addStretch(1)
        ml.addWidget(self.progressTextLabel)

        self.progressBar = QProgressBar(self)
        self.progressBar.setObjectName("extToolProgressBar")
        self.progressBar.setRange(0, 100)
        self.progressBar.setFixedHeight(6)
        self.progressBar.setTextVisible(False)
        self.progressBar.setVisible(record.progress is not None)
        if record.progress is not None:
            self.progressBar.setValue(max(0, min(100, int(round(record.progress * 100)))))

        self.innerCard = ToolCallCard(
            record.toolName,
            parent=self,
            status=_toToolStatus(record.status),
            arguments=record.arguments,
            result=record.result,
            error=record.error,
            durationMs=record.durationMs,
            callId=record.callId,
        )
        self.innerCard.copied.connect(self.copied.emit)

        layout.addWidget(self.metaBar)
        layout.addWidget(self.progressBar)
        layout.addWidget(self.innerCard)

        self.setAccessibleName(f"工具任务 {record.toolName}")
        self.updateRecord(record)

    def record(self) -> ToolCallRecord:
        return self._record

    def updateRecord(self, record: ToolCallRecord) -> None:
        self._record = record
        self.callIdLabel.setText(f"调用ID: {record.callId}")
        self.historyBadge.setVisible(bool(record.historical))
        self.progressTextLabel.setText(record.progressText or "")
        self.progressTextLabel.setVisible(bool(record.progressText))
        if record.progress is not None:
            self.progressBar.setVisible(True)
            self.progressBar.setValue(max(0, min(100, int(round(float(record.progress) * 100)))))
        else:
            self.progressBar.setVisible(False)
        self.innerCard.updateState(
            status=_toToolStatus(record.status),
            arguments=record.arguments,
            result=record.result,
            error=record.error,
            durationMs=record.durationMs,
        )
        self.setAccessibleDescription(
            f"状态 {record.status}" + ("，历史只读记录" if record.historical else "")
        )


# ======================================================================
# 2. EditableApprovalCard (diff preview / draft edit / raw view / dedup)
# ======================================================================

_AP_STATUS_META = {
    "pending": ("待审批", StatusLevel.WARNING),
    "approved": ("已批准", StatusLevel.SUCCESS),
    "rejected": ("已拒绝", StatusLevel.ERROR),
    "expired": ("已过期", StatusLevel.NEUTRAL),
    "cancelled": ("已失效", StatusLevel.NEUTRAL),
}


class EditableApprovalCard(QFrame):
    """Approval card with revision fencing, editable diff draft, raw view, and single-submit lock.

    Copying, previewing, switching tabs, editing draft, or scrolling never trigger execution.
    """

    decisionSubmitted = Signal(str, int, str, str, str)  # (approvalId, rev, status, reason, draftDiff)
    draftChanged = Signal(str)
    copied = Signal(str)

    def __init__(self, record: ApprovalRecord, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("EditableApprovalCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self._record = record
        self._submitted = bool(record.locked or record.status != "pending")
        self._displayStatus = record.status
        self._displayReason = record.decisionReason

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)

        # Header
        hl = QHBoxLayout()
        hl.setSpacing(6)
        self.titleLabel = StrongBodyLabel(record.title or "变更审批", self)
        self.titleLabel.setWordWrap(True)
        self.revBadge = StatusBadge(f"r{record.revision}", StatusLevel.INFO, parent=self)
        self.riskBadge = StatusBadge("", StatusLevel.WARNING, parent=self)
        self.statusBadge = StatusBadge("待审批", StatusLevel.WARNING, parent=self)
        hl.addWidget(self.titleLabel, 1)
        hl.addWidget(self.revBadge)
        hl.addWidget(self.riskBadge)
        hl.addWidget(self.statusBadge)
        root.addLayout(hl)

        self.descLabel = CaptionLabel(record.description, self)
        self.descLabel.setWordWrap(True)
        self.descLabel.setVisible(bool(record.description))
        root.addWidget(self.descLabel)

        # Mode switch toolbar (preview / edit draft / raw)
        tab_bar = QHBoxLayout()
        tab_bar.setSpacing(4)
        self.diffTabBtn = PushButton("差异预览", self)
        self.draftTabBtn = PushButton("编辑草稿", self)
        self.rawTabBtn = PushButton("查看原文", self)
        self.copyRawBtn = TransparentToolButton(FluentIcon.COPY, self)
        self.copyRawBtn.setToolTip("复制原文")
        self.copyRawBtn.setAccessibleName("复制审批原文")
        self.copyRawBtn.setFixedSize(26, 26)
        self.copyRawBtn.clicked.connect(self.copyOriginal)
        tab_bar.addWidget(self.diffTabBtn)
        tab_bar.addWidget(self.draftTabBtn)
        tab_bar.addWidget(self.rawTabBtn)
        tab_bar.addStretch(1)
        tab_bar.addWidget(self.copyRawBtn)
        root.addLayout(tab_bar)

        self.stack = QStackedWidget(self)
        self.diffView = DiffView(record.diffText or "", parent=self.stack, maxHeight=200)
        self.diffView.copied.connect(self.copied.emit)

        self.draftEdit = QPlainTextEdit(self.stack)
        self.draftEdit.setObjectName("approvalDraftEdit")
        self.draftEdit.setAccessibleName("Diff 草稿编辑器")
        self.draftEdit.setMaximumHeight(180)
        mono = QFont()
        mono.setFamilies(["Cascadia Code", "Consolas", "Courier New"])
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSize(9)
        self.draftEdit.setFont(mono)
        self.draftEdit.setPlainText(record.draftDiff or record.diffText or "")
        self.draftEdit.textChanged.connect(self._onDraftEdited)

        self.rawEdit = QPlainTextEdit(self.stack)
        self.rawEdit.setObjectName("approvalRawEdit")
        self.rawEdit.setReadOnly(True)
        self.rawEdit.setMaximumHeight(180)
        self.rawEdit.setFont(mono)
        self.rawEdit.setPlainText(record.diffText or record.details or "")

        self.stack.addWidget(self.diffView)
        self.stack.addWidget(self.draftEdit)
        self.stack.addWidget(self.rawEdit)
        root.addWidget(self.stack)

        self.diffTabBtn.clicked.connect(lambda: self.setViewIndex(0))
        self.draftTabBtn.clicked.connect(lambda: self.setViewIndex(1))
        self.rawTabBtn.clicked.connect(lambda: self.setViewIndex(2))

        self.noticeLabel = CaptionLabel("", self)
        self.noticeLabel.setWordWrap(True)
        self.noticeLabel.setVisible(False)
        root.addWidget(self.noticeLabel)

        # Action row
        al = QHBoxLayout()
        al.setSpacing(6)
        self.rejectButton = PushButton("拒绝", self)
        self.rejectButton.setObjectName("extApprovalRejectBtn")
        self.rejectButton.setAccessibleName("拒绝审批")
        self.approveButton = PrimaryPushButton("确认应用", self)
        self.approveButton.setObjectName("extApprovalApproveBtn")
        self.approveButton.setAccessibleName("确认应用审批")
        self.rejectButton.clicked.connect(lambda: self.submitDecision("rejected", "用户拒绝"))
        self.approveButton.clicked.connect(lambda: self.submitDecision("approved", "用户确认"))
        al.addStretch(1)
        al.addWidget(self.rejectButton)
        al.addWidget(self.approveButton)
        root.addLayout(al)

        self.setAccessibleName(f"审批卡片：{record.title}（修订 r{record.revision}）")
        designTokens.subscribe(self, self._applyTokens)
        self.updateRecord(record)
        self._applyTokens()

    def record(self) -> ApprovalRecord:
        return self._record

    def draftDiff(self) -> str:
        return self.draftEdit.toPlainText()

    def setViewIndex(self, index: int) -> None:
        self.stack.setCurrentIndex(max(0, min(2, int(index))))

    def copyOriginal(self) -> str:
        text = self._record.diffText or self._record.details or ""
        QApplication.clipboard().setText(text)
        self.copied.emit(text)
        return text

    def markSuperseded(self, newRevision: int) -> None:
        self._record.superseded = True
        self._record.supersededByRevision = int(newRevision)
        self._record.locked = True
        self._record.status = "cancelled"
        self._record.decisionReason = f"修订号已更新至 r{newRevision}，旧审批已失效"
        self._submitted = True
        self.updateRecord(self._record)

    def submitDecision(self, status: str, reason: str = "") -> bool:
        """Emit ``decisionSubmitted`` at most once for pending, non-superseded revisions.

        Does NOT mutate the authoritative ``ApprovalRecord`` directly; the
        coordinator applies the decision once validated and deduplicated.
        """
        if self._submitted or self._record.locked or self._record.superseded:
            return False
        if self._record.status != "pending":
            return False
        norm = str(status or "").strip().lower()
        if norm not in ("approved", "rejected"):
            return False
        self._submitted = True
        draft = self.draftEdit.toPlainText()
        self._displayStatus = norm
        self._displayReason = reason
        self._refreshControls()
        self.decisionSubmitted.emit(
            self._record.approvalId,
            int(self._record.revision),
            norm,
            reason,
            draft,
        )
        return True

    def updateRecord(self, record: ApprovalRecord) -> None:
        self._record = record
        if record.locked or record.superseded or record.status != "pending":
            self._submitted = True
            self._displayStatus = record.status
            self._displayReason = record.decisionReason
        elif not self._submitted:
            self._displayStatus = record.status
            self._displayReason = record.decisionReason
        self.titleLabel.setText(record.title or "变更审批")
        self.revBadge.setText(f"r{record.revision}")
        self.descLabel.setText(record.description)
        self.descLabel.setVisible(bool(record.description))
        target_diff = record.draftDiff or record.diffText or ""
        if self.diffView.diffText() != target_diff:
            self.diffView.setDiff(target_diff)
        if not self.draftEdit.hasFocus() and self.draftEdit.toPlainText() != target_diff:
            self.draftEdit.blockSignals(True)
            self.draftEdit.setPlainText(target_diff)
            self.draftEdit.blockSignals(False)
        self.rawEdit.setPlainText(record.diffText or record.details or "")

        risk_map = {
            "low": ("低风险", StatusLevel.SUCCESS),
            "medium": ("中风险", StatusLevel.WARNING),
            "high": ("高风险", StatusLevel.ERROR),
        }
        rtext, rlevel = risk_map.get((record.riskLevel or "").lower(), (record.riskLevel, StatusLevel.INFO))
        self.riskBadge.setText(rtext)
        self.riskBadge.setLevel(rlevel)
        self.riskBadge.setVisible(bool(rtext))

        self._refreshControls()

    def _onDraftEdited(self) -> None:
        text = self.draftEdit.toPlainText()
        self._record.draftDiff = text
        self.diffView.setDiff(text)
        self.draftChanged.emit(text)

    def _refreshControls(self) -> None:
        status = self._displayStatus if self._submitted else self._record.status
        reason = self._displayReason if self._submitted else self._record.decisionReason
        label, level = _AP_STATUS_META.get(status, (status, StatusLevel.NEUTRAL))
        if self._record.superseded:
            label = f"已失效 (r{self._record.supersededByRevision or '?'})"
            level = StatusLevel.NEUTRAL
        self.statusBadge.setText(label)
        self.statusBadge.setLevel(level)

        editable = not self._submitted and not self._record.locked and not self._record.superseded and status == "pending"
        self.approveButton.setEnabled(editable)
        self.rejectButton.setEnabled(editable)
        self.draftEdit.setReadOnly(not editable)

        if reason:
            self.noticeLabel.setText(reason)
            self.noticeLabel.setVisible(True)
        else:
            self.noticeLabel.setVisible(False)

    def _applyTokens(self) -> None:
        if not isQtValid(self):
            return
        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        alt = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        radius = int(designMetric("overlayRadius", self, 8))
        self.setStyleSheet(
            f"EditableApprovalCard {{ background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px; }}"
            f"EditableApprovalCard QPlainTextEdit {{ background-color: {alt}; color: {fg}; border: 1px solid {border}; border-radius: 4px; }}\n"
            + build_scrollbar_qss(self, scope="EditableApprovalCard QPlainTextEdit")
        )


# ======================================================================
# 3. AttachmentStrip (in-memory image & mock layer previews)
# ======================================================================

class AttachmentChip(QFrame):
    """Compact chip displaying an AttachmentRef with lazy preview."""

    clicked = Signal(object)   # AttachmentRef
    removed = Signal(str)      # attachmentId

    def __init__(
        self,
        attachment: AttachmentRef,
        *,
        removable: bool = False,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("AttachmentChip")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._attachment = attachment
        self._resolveToken = 0

        hl = QHBoxLayout(self)
        hl.setContentsMargins(8, 4, 6, 4)
        hl.setSpacing(6)

        self.thumbLabel = QLabel(self)
        self.thumbLabel.setFixedSize(22, 22)
        self.thumbLabel.setScaledContents(True)
        self.thumbLabel.setVisible(False)

        kind_prefix = {"image": "图", "layer": "层", "data": "数"}.get(attachment.kind, "档")
        self.nameLabel = CaptionLabel(
            f"[{kind_prefix}] {attachment.name} · {formatByteSize(attachment.sizeBytes)}",
            self,
        )
        self.nameLabel.setToolTip(
            f"名称: {attachment.name}\n类型: {attachment.mimeType}\n"
            f"大小: {formatByteSize(attachment.sizeBytes)}\n宿主引用: {attachment.hostRefId or '无'}"
        )

        hl.addWidget(self.thumbLabel)
        hl.addWidget(self.nameLabel)

        if removable:
            self.removeBtn = TransparentToolButton(FluentIcon.CLOSE, self)
            self.removeBtn.setFixedSize(18, 18)
            self.removeBtn.setAccessibleName(f"移除附件 {attachment.name}")
            self.removeBtn.clicked.connect(lambda: self.removed.emit(self._attachment.attachmentId))
            hl.addWidget(self.removeBtn)

        self.setAccessibleName(f"附件 {attachment.name}，{formatByteSize(attachment.sizeBytes)}")
        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()

    def attachment(self) -> AttachmentRef:
        return self._attachment

    def applyResolvedPreview(self, result: AttachmentResolveResult, token: int) -> bool:
        """Apply preview only if token matches current chip lifetime."""
        if token != self._resolveToken or not isQtValid(self):
            return False
        if result.ok and result.previewBytes:
            pix = QPixmap()
            if pix.loadFromData(result.previewBytes):
                self.thumbLabel.setPixmap(pix)
                self.thumbLabel.setVisible(True)
                return True
        if result.summary:
            self.nameLabel.setToolTip(self.nameLabel.toolTip() + f"\n预览: {result.summary}")
        return False

    def nextResolveToken(self) -> int:
        self._resolveToken += 1
        return self._resolveToken

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self._attachment)
        super().mouseReleaseEvent(event)

    def _applyTokens(self) -> None:
        if not isQtValid(self):
            return
        bg = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        self.setStyleSheet(
            f"AttachmentChip {{ background-color: {bg}; border: 1px solid {border}; border-radius: 6px; }}"
        )


class AttachmentStrip(QWidget):
    """Horizontal/wrapped strip of AttachmentChip widgets."""

    attachmentClicked = Signal(object)
    attachmentRemoved = Signal(str)

    def __init__(
        self,
        *,
        removable: bool = False,
        resolver: Optional[Callable[[AttachmentRef], AttachmentResolveResult]] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("AttachmentStrip")
        self._removable = bool(removable)
        self._resolver = resolver
        self._chips: List[AttachmentChip] = []
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)
        self._layout.addStretch(1)
        self.setVisible(False)

    def setResolver(self, resolver: Optional[Callable[[AttachmentRef], AttachmentResolveResult]]) -> None:
        self._resolver = resolver

    def setAttachments(self, attachments: Sequence[AttachmentRef]) -> None:
        for chip in self._chips:
            self._layout.removeWidget(chip)
            chip.deleteLater()
        self._chips.clear()
        for att in attachments or ():
            chip = AttachmentChip(att, removable=self._removable, parent=self)
            chip.clicked.connect(self.attachmentClicked.emit)
            chip.removed.connect(self.attachmentRemoved.emit)
            self._chips.append(chip)
            self._layout.insertWidget(self._layout.count() - 1, chip)
            if self._resolver is not None:
                tok = chip.nextResolveToken()
                try:
                    res = self._resolver(att)
                    chip.applyResolvedPreview(res, tok)
                except Exception:
                    pass
        self.setVisible(bool(self._chips))

    def chips(self) -> List[AttachmentChip]:
        return list(self._chips)


# ======================================================================
# 4. SceneCitationCard & SceneCitationList (M15 3D refs + graceful fallback)
# ======================================================================

class SceneCitationCard(QFrame):
    """Citation card supporting 3D scene/layer/camera refs and graceful degradation."""

    locateRequested = Signal(object)   # SceneCitationRef
    copied = Signal(str)

    def __init__(self, citation: SceneCitationRef, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("SceneCitationCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._citation = citation

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(4)

        hl = QHBoxLayout()
        hl.setSpacing(6)
        self.titleLabel = StrongBodyLabel(f"[{citation.index}] {citation.title}", self)
        self.titleLabel.setWordWrap(True)
        kind_text = "三维引用" if citation.isSceneRef else "文档引用"
        self.kindBadge = StatusBadge(kind_text, StatusLevel.INFO if citation.isSceneRef else StatusLevel.NEUTRAL, parent=self)
        self.stateBadge = StatusBadge("", StatusLevel.WARNING, parent=self)
        self.stateBadge.setVisible(False)
        hl.addWidget(self.titleLabel, 1)
        hl.addWidget(self.kindBadge)
        hl.addWidget(self.stateBadge)
        root.addLayout(hl)

        meta = []
        if citation.sceneId:
            meta.append(f"场景: {citation.sceneId}")
        if citation.layerId:
            meta.append(f"图层: {citation.layerId}")
        if citation.revision:
            meta.append(f"r{citation.revision}")
        if citation.cameraState:
            meta.append("含相机视角")
        if citation.source:
            meta.append(citation.source)
        self.metaLabel = CaptionLabel(" · ".join(meta), self)
        self.metaLabel.setWordWrap(True)
        self.metaLabel.setVisible(bool(meta))
        root.addWidget(self.metaLabel)

        self.snippetLabel = CaptionLabel(citation.snippet, self)
        self.snippetLabel.setWordWrap(True)
        self.snippetLabel.setVisible(bool(citation.snippet))
        root.addWidget(self.snippetLabel)

        self.statusHintLabel = CaptionLabel("", self)
        self.statusHintLabel.setWordWrap(True)
        self.statusHintLabel.setVisible(False)
        root.addWidget(self.statusHintLabel)

        bl = QHBoxLayout()
        bl.setSpacing(6)
        bl.addStretch(1)
        self.copyBtn = PushButton("复制引用", self)
        self.copyBtn.setAccessibleName(f"复制引用 {citation.index}")
        self.copyBtn.clicked.connect(self.copyCitation)
        self.locateBtn = PrimaryPushButton("定位", self)
        self.locateBtn.setAccessibleName(f"定位引用 {citation.index}")
        self.locateBtn.clicked.connect(lambda: self.locateRequested.emit(self._citation))
        bl.addWidget(self.copyBtn)
        bl.addWidget(self.locateBtn)
        root.addLayout(bl)

        self._refreshAvailability()
        self.setAccessibleName(f"引用卡片 {citation.index}：{citation.title}")
        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()

    def citation(self) -> SceneCitationRef:
        return self._citation

    def _refreshAvailability(self) -> None:
        if self._citation.deleted:
            self.stateBadge.setText("已删除")
            self.stateBadge.setLevel(StatusLevel.ERROR)
            self.stateBadge.setVisible(True)
            self.statusHintLabel.setText("目标资源已删除，仍可复制引用文本。")
            self.statusHintLabel.setVisible(True)
        elif self._citation.expired:
            self.stateBadge.setText("已过期")
            self.stateBadge.setLevel(StatusLevel.WARNING)
            self.stateBadge.setVisible(True)
            self.statusHintLabel.setText("引用修订号已过期，仍可复制引用文本。")
            self.statusHintLabel.setVisible(True)
        else:
            self.stateBadge.setVisible(False)

    def applyLocateResult(self, result: CitationLocateResult) -> None:
        if result.ok:
            self.stateBadge.setText("已定位")
            self.stateBadge.setLevel(StatusLevel.SUCCESS)
            self.stateBadge.setVisible(True)
        else:
            lvl = StatusLevel.ERROR if result.status == "deleted" else StatusLevel.WARNING
            badge_text = {
                "deleted": "已删除",
                "expired": "已过期",
                "unavailable": "宿主不可用",
            }.get(result.status, "不可用")
            self.stateBadge.setText(badge_text)
            self.stateBadge.setLevel(lvl)
            self.stateBadge.setVisible(True)
        self.statusHintLabel.setText(result.message)
        self.statusHintLabel.setVisible(bool(result.message))

    def copyCitation(self) -> str:
        text = self._citation.formatCopyText()
        QApplication.clipboard().setText(text)
        self.copied.emit(text)
        return text

    def _applyTokens(self) -> None:
        if not isQtValid(self):
            return
        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        radius = int(designMetric("overlayRadius", self, 8))
        self.setStyleSheet(
            f"SceneCitationCard {{ background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px; }}"
        )


class SceneCitationList(QWidget):
    """Displays 3D citations with locate fallback and reuses M8 CitationView for doc citations."""

    locateRequested = Signal(object)  # SceneCitationRef
    copied = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("SceneCitationList")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)
        self._cards: List[SceneCitationCard] = []
        self._docCitationView = CitationView(parent=self, title="文档引用")
        self._docCitationView.setVisible(False)
        self._docCitationView.citationClicked.connect(self._onDocCitationClicked)
        self._layout.addWidget(self._docCitationView)
        self._layout.addStretch(1)

    def _onDocCitationClicked(self, item) -> None:
        ref = item.data if isinstance(item.data, SceneCitationRef) else None
        if ref is not None:
            self.locateRequested.emit(ref)

    def setCitations(self, citations: Sequence[SceneCitationRef]) -> None:
        for card in self._cards:
            self._layout.removeWidget(card)
            card.deleteLater()
        self._cards.clear()

        doc_items = []
        for c in citations or ():
            if c.isSceneRef or c.expired or c.deleted:
                card = SceneCitationCard(c, parent=self)
                card.locateRequested.connect(self.locateRequested.emit)
                card.copied.connect(self.copied.emit)
                self._cards.append(card)
                self._layout.insertWidget(self._layout.count() - 1, card)
            else:
                doc_items.append(c.toCitationItem())

        self._docCitationView.setCitations(doc_items)
        self._docCitationView.setVisible(bool(doc_items))

    def cards(self) -> List[SceneCitationCard]:
        return list(self._cards)

    def applyLocateResult(self, result: CitationLocateResult) -> None:
        for card in self._cards:
            cid = card.citation().citationId or f"cite-{card.citation().index}"
            if cid == result.citationId:
                card.applyLocateResult(result)
                return
