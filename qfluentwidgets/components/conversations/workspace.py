# coding:utf-8
"""Responsive wide/narrow ConversationWorkspace combining sidebar, virtual stream, input, and drawers."""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTabWidget,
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
from ..widgets.button import PrimaryPushButton, PushButton, TransparentToolButton
from ..widgets.chat_input import ChatInput, SendShortcutMode
from ..widgets.label import CaptionLabel, StrongBodyLabel
from ..widgets.status_badge import StatusBadge, StatusLevel
from .adapters import NativeConversationAdapter
from .cards import (
    AttachmentStrip,
    EditableApprovalCard,
    SceneCitationList,
    ExtendedToolCallCard,
)
from .coordinator import ConversationCoordinator, CoordinatorNotification
from .events import CitationLocateResult
from .models import (
    ApprovalRecord,
    AttachmentRef,
    ConversationRecord,
    ConversationState,
    SceneCitationRef,
    ToolCallRecord,
)
from .virtual_list import VirtualMessageList

_STATE_META = {
    ConversationState.IDLE: ("空闲", StatusLevel.NEUTRAL),
    ConversationState.STREAMING: ("生成中", StatusLevel.INFO),
    ConversationState.STOPPING: ("正在停止", StatusLevel.WARNING),
    ConversationState.ERROR: ("出错", StatusLevel.ERROR),
}


class ConversationWorkspace(QFrame):
    """Multi-session Fluent AI workspace with wide split layout and narrow overlay drawers.

    Esc priority (M16.3):
    1. Close topmost open overlay drawer (narrow sidebar or details drawer).
    2. Close/unfocus inline search filter if active.
    3. Request stop on the active streaming conversation.
    """

    conversationSwitched = Signal(str)
    citationLocated = Signal(object)  # CitationLocateResult
    approvalSubmitted = Signal(str, int, str, str, str)
    codeCopied = Signal(str)

    def __init__(
        self,
        coordinator: Optional[ConversationCoordinator] = None,
        parent: Optional[QWidget] = None,
        *,
        narrowBreakpoint: int = 780,
        shortcutMode: SendShortcutMode = SendShortcutMode.ENTER,
        virtualizationEnabled: bool = True,
        stopTimeoutPollMs: int = 500,
    ):
        super().__init__(parent)
        self.setObjectName("ConversationWorkspace")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAccessibleName("多会话 AI 工作区")

        self.coordinator = coordinator or ConversationCoordinator()
        self._narrowBreakpoint = max(480, int(narrowBreakpoint))
        self._isNarrow = False
        self._drawerStack: List[str] = []  # "sidebar" | "details"
        self._detailsOpenWide = True

        self._toolCards: Dict[str, ExtendedToolCallCard] = {}
        self._approvalCards: Dict[str, EditableApprovalCard] = {}
        self._sidebarUpdating = False
        self._draftSavingSuppressed = False

        self.rootLayout = QHBoxLayout(self)
        self.rootLayout.setContentsMargins(0, 0, 0, 0)
        self.rootLayout.setSpacing(0)
        self.rootLayout.setSizeConstraint(QLayout.SetNoConstraint)
        self.setMinimumWidth(360)

        # Wide splitter holds sidebar | center | details
        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.setChildrenCollapsible(True)
        self.splitter.setMinimumWidth(0)
        self.rootLayout.addWidget(self.splitter, 1)

        # 1. Sidebar (conversation list)
        self.sidebarPanel = self._buildSidebar()
        # 2. Center pane (header + stop-timeout bar + virtual list + draft attachments + input)
        self.centerPanel = self._buildCenter(shortcutMode, virtualizationEnabled)
        # 3. Details pane (tools / approvals / citations / attachments)
        self.detailsPanel = self._buildDetails()

        self.splitter.addWidget(self.sidebarPanel)
        self.splitter.addWidget(self.centerPanel)
        self.splitter.addWidget(self.detailsPanel)
        self.splitter.setSizes([220, 560, 300])

        # Wire native view adapter
        self.adapter = NativeConversationAdapter(self.coordinator, self.messageList)
        self.adapter.attach()
        self.coordinator.subscribeAll(self._onGlobalNotification)

        self._timeoutTimer = QTimer(self)
        self._timeoutTimer.setInterval(max(100, int(stopTimeoutPollMs)))
        self._timeoutTimer.timeout.connect(self._pollStopTimeouts)
        self._timeoutTimer.start()

        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()
        self._refreshSidebar()
        self._syncActiveConversationUI()
        self._updateLayoutMode()

    # ------------------------------------------------------------------
    # Builders
    # ------------------------------------------------------------------
    def _buildSidebar(self) -> QFrame:
        panel = QFrame(self)
        panel.setObjectName("cwSidebar")
        panel.setMinimumWidth(180)
        panel.setMaximumWidth(320)
        panel.setAccessibleName("会话列表侧栏")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        hdr = QHBoxLayout()
        title = StrongBodyLabel("会话", panel)
        self.newConvBtn = PrimaryPushButton("新建", panel)
        self.newConvBtn.setObjectName("cwNewConvBtn")
        self.newConvBtn.setAccessibleName("新建会话")
        self.newConvBtn.clicked.connect(lambda: self.createConversation())
        hdr.addWidget(title, 1)
        hdr.addWidget(self.newConvBtn)
        layout.addLayout(hdr)

        self.searchEdit = QLineEdit(panel)
        self.searchEdit.setObjectName("cwSearchEdit")
        self.searchEdit.setPlaceholderText("筛选会话…")
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.setAccessibleName("筛选会话")
        self.searchEdit.textChanged.connect(self._refreshSidebar)
        layout.addWidget(self.searchEdit)

        self.convListWidget = QListWidget(panel)
        self.convListWidget.setObjectName("cwConvList")
        self.convListWidget.setAccessibleName("会话列表")
        self.convListWidget.currentItemChanged.connect(self._onSidebarSelectionChanged)
        layout.addWidget(self.convListWidget, 1)

        actions = QHBoxLayout()
        actions.setSpacing(4)
        self.renameConvBtn = PushButton("重命名", panel)
        self.renameConvBtn.setAccessibleName("重命名当前会话")
        self.renameConvBtn.clicked.connect(self._onRenameClicked)
        self.deleteConvBtn = PushButton("删除", panel)
        self.deleteConvBtn.setAccessibleName("删除当前会话")
        self.deleteConvBtn.clicked.connect(self._onDeleteClicked)
        actions.addWidget(self.renameConvBtn, 1)
        actions.addWidget(self.deleteConvBtn, 1)
        layout.addLayout(actions)
        return panel

    def _buildCenter(self, shortcutMode: SendShortcutMode, virtualizationEnabled: bool) -> QFrame:
        panel = QFrame(self)
        panel.setObjectName("cwCenter")
        panel.setMinimumWidth(0)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header
        self.header = QWidget(panel)
        self.header.setObjectName("cwHeader")
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(10, 8, 10, 8)
        hl.setSpacing(8)

        self.sidebarToggleBtn = TransparentToolButton(FluentIcon.MENU, self.header)
        self.sidebarToggleBtn.setObjectName("cwSidebarToggleBtn")
        self.sidebarToggleBtn.setToolTip("展开/收起会话列表")
        self.sidebarToggleBtn.setAccessibleName("切换会话列表")
        self.sidebarToggleBtn.clicked.connect(self.toggleSidebar)

        self.titleLabel = StrongBodyLabel("未选择会话", self.header)
        self.titleLabel.setObjectName("cwTitleLabel")
        self.stateBadge = StatusBadge("空闲", StatusLevel.NEUTRAL, parent=self.header)
        self.stateBadge.setObjectName("cwStateBadge")

        self.detailsToggleBtn = PushButton("详情", self.header)
        self.detailsToggleBtn.setObjectName("cwDetailsToggleBtn")
        self.detailsToggleBtn.setAccessibleName("切换工具与引用详情")
        self.detailsToggleBtn.clicked.connect(self.toggleDetails)

        hl.addWidget(self.sidebarToggleBtn)
        hl.addWidget(self.titleLabel, 1)
        hl.addWidget(self.stateBadge)
        hl.addWidget(self.detailsToggleBtn)
        layout.addWidget(self.header)

        # Stop-timeout warning bar
        self.timeoutBar = QFrame(panel)
        self.timeoutBar.setObjectName("cwTimeoutBar")
        tl = QHBoxLayout(self.timeoutBar)
        tl.setContentsMargins(12, 6, 12, 6)
        tl.setSpacing(8)
        self.timeoutLabel = CaptionLabel("停止响应超时，可解除绑定并恢复输入。", self.timeoutBar)
        self.detachStopBtn = PushButton("解除绑定", self.timeoutBar)
        self.detachStopBtn.setObjectName("cwDetachStopBtn")
        self.detachStopBtn.setAccessibleName("解除卡住的停止状态")
        self.detachStopBtn.clicked.connect(self._onDetachStopClicked)
        tl.addWidget(self.timeoutLabel, 1)
        tl.addWidget(self.detachStopBtn)
        self.timeoutBar.setVisible(False)
        layout.addWidget(self.timeoutBar)

        # Virtualized message list
        self.messageList = VirtualMessageList(
            panel,
            virtualizationEnabled=virtualizationEnabled,
        )
        self.messageList.retryRequested.connect(self._onRetryRequested)
        self.messageList.copyRequested.connect(self.codeCopied.emit)
        self.messageList.citationClicked.connect(self._onCitationLocateRequested)
        self.messageList.messageSelected.connect(self._onMessageSelected)
        layout.addWidget(self.messageList, 1)

        # Footer (draft attachments + M8 ChatInput)
        self.footer = QWidget(panel)
        self.footer.setObjectName("cwFooter")
        fl = QVBoxLayout(self.footer)
        fl.setContentsMargins(10, 6, 10, 10)
        fl.setSpacing(6)

        self.draftAttachmentStrip = AttachmentStrip(
            removable=True,
            resolver=self.coordinator.host.resolveAttachment,
            parent=self.footer,
        )
        self.draftAttachmentStrip.attachmentRemoved.connect(self._onRemoveDraftAttachment)

        self.chatInput = ChatInput(
            parent=self.footer,
            shortcutMode=shortcutMode,
        )
        self.chatInput.sendRequested.connect(self._onSendRequested)
        self.chatInput.stopRequested.connect(self._onStopRequested)
        self.chatInput.textChanged.connect(self._onDraftTextChanged)

        fl.addWidget(self.draftAttachmentStrip)
        fl.addWidget(self.chatInput)
        layout.addWidget(self.footer)
        return panel

    def _buildDetails(self) -> QFrame:
        panel = QFrame(self)
        panel.setObjectName("cwDetails")
        panel.setMinimumWidth(240)
        panel.setMaximumWidth(400)
        panel.setAccessibleName("任务工具与引用详情面板")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        hdr = QHBoxLayout()
        hdr.addWidget(StrongBodyLabel("详情与审批", panel), 1)
        self.closeDetailsBtn = TransparentToolButton(FluentIcon.CLOSE, panel)
        self.closeDetailsBtn.setFixedSize(24, 24)
        self.closeDetailsBtn.setAccessibleName("关闭详情面板")
        self.closeDetailsBtn.clicked.connect(self.closeDetails)
        hdr.addWidget(self.closeDetailsBtn)
        layout.addLayout(hdr)

        self.detailsTabs = QTabWidget(panel)
        self.detailsTabs.setObjectName("cwDetailsTabs")

        # Tools tab
        self.toolsContainer = QWidget()
        self.toolsLayout = QVBoxLayout(self.toolsContainer)
        self.toolsLayout.setContentsMargins(4, 4, 4, 4)
        self.toolsLayout.setSpacing(6)
        self.toolsLayout.addStretch(1)
        self.detailsTabs.addTab(self._wrapScroll(self.toolsContainer), "工具/任务")

        # Approvals tab
        self.approvalsContainer = QWidget()
        self.approvalsLayout = QVBoxLayout(self.approvalsContainer)
        self.approvalsLayout.setContentsMargins(4, 4, 4, 4)
        self.approvalsLayout.setSpacing(6)
        self.approvalsLayout.addStretch(1)
        self.detailsTabs.addTab(self._wrapScroll(self.approvalsContainer), "审批")

        # Citations tab
        self.citationList = SceneCitationList(panel)
        self.citationList.locateRequested.connect(self._onCitationLocateRequested)
        self.citationList.copied.connect(self.codeCopied.emit)
        self.detailsTabs.addTab(self._wrapScroll(self.citationList), "引用")

        # Attachments tab
        self.msgAttachmentStrip = AttachmentStrip(
            removable=False,
            resolver=self.coordinator.host.resolveAttachment,
            parent=panel,
        )
        self.detailsTabs.addTab(self._wrapScroll(self.msgAttachmentStrip), "附件")

        layout.addWidget(self.detailsTabs, 1)
        return panel

    @staticmethod
    def _wrapScroll(widget: QWidget) -> QScrollArea:
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(widget)
        return sa

    # ------------------------------------------------------------------
    # Layout Mode & Overlay Drawers (Wide vs Narrow)
    # ------------------------------------------------------------------
    def isNarrowMode(self) -> bool:
        return self._isNarrow

    def openDrawers(self) -> List[str]:
        return list(self._drawerStack)

    def _updateLayoutMode(self, width: Optional[int] = None) -> None:
        w = self.width() if width is None else int(width)
        narrow = w > 0 and w < self._narrowBreakpoint
        if narrow == self._isNarrow:
            if narrow:
                self._positionOverlayDrawers()
            return
        self._isNarrow = narrow
        if narrow:
            self._drawerStack.clear()
            self.sidebarPanel.setParent(self)
            self.detailsPanel.setParent(self)
            self.sidebarPanel.hide()
            self.detailsPanel.hide()
            self.chatInput.hintLabel.setVisible(False)
            self._positionOverlayDrawers()
        else:
            self._drawerStack.clear()
            self.sidebarPanel.setParent(self.splitter)
            self.detailsPanel.setParent(self.splitter)
            self.splitter.insertWidget(0, self.sidebarPanel)
            self.splitter.addWidget(self.detailsPanel)
            self.sidebarPanel.show()
            self.detailsPanel.setVisible(self._detailsOpenWide)
            self.chatInput.hintLabel.setVisible(True)
            self.splitter.setSizes([220, max(300, w - 520), 300])

    def _positionOverlayDrawers(self) -> None:
        h = self.height()
        if self.sidebarPanel.parentWidget() is self:
            w = min(260, max(190, self.width() - 40))
            self.sidebarPanel.setGeometry(0, 0, w, h)
        if self.detailsPanel.parentWidget() is self:
            w = min(320, max(240, self.width() - 40))
            self.detailsPanel.setGeometry(self.width() - w, 0, w, h)

    def toggleSidebar(self) -> None:
        if self._isNarrow:
            if "sidebar" in self._drawerStack:
                self._closeDrawer("sidebar")
            else:
                self._openDrawer("sidebar")
        else:
            self.sidebarPanel.setVisible(not self.sidebarPanel.isVisible())

    def toggleDetails(self) -> None:
        if self._isNarrow:
            if "details" in self._drawerStack:
                self._closeDrawer("details")
            else:
                self._openDrawer("details")
        else:
            self._detailsOpenWide = not self._detailsOpenWide
            self.detailsPanel.setVisible(self._detailsOpenWide)

    def closeDetails(self) -> None:
        if self._isNarrow:
            self._closeDrawer("details")
        else:
            self._detailsOpenWide = False
            self.detailsPanel.setVisible(False)

    def _openDrawer(self, name: str) -> None:
        self._positionOverlayDrawers()
        if name in self._drawerStack:
            self._drawerStack.remove(name)
        self._drawerStack.append(name)
        target = self.sidebarPanel if name == "sidebar" else self.detailsPanel
        target.show()
        target.raise_()

    def _closeDrawer(self, name: str) -> bool:
        if name not in self._drawerStack:
            return False
        self._drawerStack.remove(name)
        target = self.sidebarPanel if name == "sidebar" else self.detailsPanel
        target.hide()
        return True

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key_Escape:
            # 1. Close topmost overlay drawer first
            if self._drawerStack:
                self._closeDrawer(self._drawerStack[-1])
                event.accept()
                return
            # 2. Clear/unfocus search filter next
            if self.searchEdit.hasFocus() and self.searchEdit.text():
                self.searchEdit.clear()
                self.searchEdit.clearFocus()
                event.accept()
                return
            # 3. Otherwise request stop on active streaming conversation
            cid = self.coordinator.activeConversationId()
            if cid and self.coordinator.requestStop(cid):
                event.accept()
                return
        super().keyPressEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._updateLayoutMode(event.size().width())

    # ------------------------------------------------------------------
    # Public Helpers
    # ------------------------------------------------------------------
    def createConversation(self, title: str = "", *, conversationId: Optional[str] = None) -> ConversationRecord:
        prev_id = self.coordinator.activeConversationId()
        if prev_id:
            self.coordinator.repository.setDraft(prev_id, self.chatInput.text())
            self.coordinator.repository.setScrollAnchor(prev_id, self.messageList.captureAnchor())
            self.coordinator.repository.setSelectedMessageId(prev_id, self.messageList.selectedMessageId())
        count = len(self.coordinator.repository.listConversations()) + 1
        rec = self.coordinator.createConversation(title or f"会话 {count}", conversationId=conversationId)
        self._refreshSidebar()
        return rec

    def switchConversation(self, conversationId: str) -> bool:
        prev_id = self.coordinator.activeConversationId()
        anchor = self.messageList.captureAnchor() if prev_id else None
        draft = self.chatInput.text() if prev_id else None
        selected = self.messageList.selectedMessageId() if prev_id else None
        ok = self.coordinator.switchConversation(
            conversationId,
            saveDraft=draft,
            saveAnchor=anchor,
            saveSelectedMessageId=selected,
        )
        if ok and self._isNarrow:
            self._closeDrawer("sidebar")
        return ok

    def addDraftAttachment(self, attachment: AttachmentRef) -> None:
        cid = self.coordinator.activeConversationId()
        if not cid:
            return
        atts = self.coordinator.repository.getDraftAttachments(cid)
        atts.append(attachment)
        self.coordinator.repository.setDraftAttachments(cid, atts)
        self.draftAttachmentStrip.setAttachments(atts)

    def locateCitation(self, citation: SceneCitationRef) -> CitationLocateResult:
        res = self.coordinator.host.locateCitation(citation)
        self.citationList.applyLocateResult(res)
        self.citationLocated.emit(res)
        return res

    # ------------------------------------------------------------------
    # Coordinator Event Handling
    # ------------------------------------------------------------------
    def _onGlobalNotification(self, note: CoordinatorNotification) -> None:
        if not isQtValid(self):
            return
        if note.kind in ("switched", "deleted", "state", "message_added"):
            self._refreshSidebar()
        if note.kind == "switched":
            self._syncActiveConversationUI()
            self.conversationSwitched.emit(note.conversationId)
            return
        if note.conversationId != self.coordinator.activeConversationId():
            # Background updates update sidebar badge only
            if note.kind == "message_updated":
                self._refreshSidebar()
            return
        if note.kind == "state":
            self._updateStateControls()
        elif note.kind == "stop_timeout":
            self.timeoutBar.setVisible(True)
        elif note.kind in ("tool", "approval", "citation", "attachment"):
            self._refreshDetailsPanel()
        elif note.kind == "deleted":
            self._syncActiveConversationUI()

    def _pollStopTimeouts(self) -> None:
        if isQtValid(self):
            self.coordinator.checkStopTimeouts()

    # ------------------------------------------------------------------
    # UI Synchronization
    # ------------------------------------------------------------------
    def _refreshSidebar(self) -> None:
        if not isQtValid(self):
            return
        query = self.searchEdit.text().strip().lower()
        active_id = self.coordinator.activeConversationId()
        self._sidebarUpdating = True
        try:
            self.convListWidget.clear()
            for rec in self.coordinator.repository.listConversations():
                if query and query not in rec.title.lower():
                    continue
                suffix = ""
                if rec.state == ConversationState.STREAMING:
                    suffix = " [● 生成中]"
                elif rec.state == ConversationState.STOPPING:
                    suffix = " [停止中]"
                elif rec.state == ConversationState.ERROR:
                    suffix = " [失败]"
                elif rec.unreadCount > 0 and rec.conversationId != active_id:
                    suffix = f" ({rec.unreadCount})"
                item = QListWidgetItem(f"{rec.title}{suffix}")
                item.setData(Qt.UserRole, rec.conversationId)
                self.convListWidget.addItem(item)
                if rec.conversationId == active_id:
                    self.convListWidget.setCurrentItem(item)
        finally:
            self._sidebarUpdating = False

    def _syncActiveConversationUI(self) -> None:
        rec = self.coordinator.activeConversation()
        self._draftSavingSuppressed = True
        try:
            if rec is None:
                self.titleLabel.setText("未选择会话")
                self.chatInput.clear()
                self.draftAttachmentStrip.setAttachments(())
                self.timeoutBar.setVisible(False)
                self._updateStateControls()
                self._refreshDetailsPanel()
                return
            self.titleLabel.setText(rec.title)
            self.chatInput.setText(rec.draft)
            self.draftAttachmentStrip.setAttachments(rec.draftAttachments)
            self.timeoutBar.setVisible(
                rec.state == ConversationState.STOPPING
                and self._isActiveStopTimedOut(rec)
            )
            self._updateStateControls()
            self._refreshDetailsPanel()
        finally:
            self._draftSavingSuppressed = False

    @staticmethod
    def _isActiveStopTimedOut(rec: ConversationRecord) -> bool:
        if not rec.activeMessageId or not rec.activeAttemptId:
            return False
        msg = rec.findMessage(rec.activeMessageId)
        if msg is None:
            return False
        att = msg.attempts.get(rec.activeAttemptId)
        return bool(att and att.stopTimedOut)

    def _updateStateControls(self) -> None:
        rec = self.coordinator.activeConversation()
        state = rec.state if rec is not None else ConversationState.IDLE
        label, level = _STATE_META[state]
        self.stateBadge.setText(label)
        self.stateBadge.setLevel(level)
        if state == ConversationState.STREAMING:
            self.chatInput.setBusy(True)
            self.chatInput.setStopping(False)
            self.timeoutBar.setVisible(False)
        elif state == ConversationState.STOPPING:
            self.chatInput.setBusy(True)
            self.chatInput.setStopping(True)
        else:
            self.chatInput.setBusy(False)
            self.chatInput.setStopping(False)
            self.timeoutBar.setVisible(False)

    def _refreshDetailsPanel(self) -> None:
        cid = self.coordinator.activeConversationId()
        if not cid:
            self._clearToolCards()
            self._clearApprovalCards()
            self.citationList.setCitations(())
            self.msgAttachmentStrip.setAttachments(())
            return

        # Tool calls
        tools = self.coordinator.repository.listToolCalls(cid)
        seen_tools = set()
        for tc in tools:
            seen_tools.add(tc.callId)
            card = self._toolCards.get(tc.callId)
            if card is None:
                card = ExtendedToolCallCard(tc, parent=self.toolsContainer)
                card.copied.connect(self.codeCopied.emit)
                self._toolCards[tc.callId] = card
                self.toolsLayout.insertWidget(self.toolsLayout.count() - 1, card)
            else:
                card.updateRecord(tc)
        for stale_id in [k for k in self._toolCards if k not in seen_tools]:
            w = self._toolCards.pop(stale_id)
            self.toolsLayout.removeWidget(w)
            w.deleteLater()

        # Approvals
        approvals = self.coordinator.repository.listApprovals(cid)
        seen_aps = set()
        for ap in approvals:
            key = f"{ap.approvalId}@r{ap.revision}"
            seen_aps.add(key)
            card = self._approvalCards.get(key)
            if card is None:
                card = EditableApprovalCard(ap, parent=self.approvalsContainer)
                card.decisionSubmitted.connect(self._onApprovalSubmitted)
                card.copied.connect(self.codeCopied.emit)
                self._approvalCards[key] = card
                self.approvalsLayout.insertWidget(self.approvalsLayout.count() - 1, card)
            else:
                card.updateRecord(ap)
        for stale_key in [k for k in self._approvalCards if k not in seen_aps]:
            w = self._approvalCards.pop(stale_key)
            self.approvalsLayout.removeWidget(w)
            w.deleteLater()

        # Citations & attachments
        self.citationList.setCitations(self.coordinator.repository.listCitations(cid))
        self.msgAttachmentStrip.setAttachments(self.coordinator.repository.listAttachments(cid))

    def _clearToolCards(self) -> None:
        for w in self._toolCards.values():
            self.toolsLayout.removeWidget(w)
            w.deleteLater()
        self._toolCards.clear()

    def _clearApprovalCards(self) -> None:
        for w in self._approvalCards.values():
            self.approvalsLayout.removeWidget(w)
            w.deleteLater()
        self._approvalCards.clear()

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    def _onSidebarSelectionChanged(self, current: Optional[QListWidgetItem], _prev) -> None:
        if self._sidebarUpdating or current is None:
            return
        cid = current.data(Qt.UserRole)
        if cid and cid != self.coordinator.activeConversationId():
            self.switchConversation(cid)

    def _onRenameClicked(self) -> None:
        rec = self.coordinator.activeConversation()
        if rec is None:
            return
        name, ok = QInputDialog.getText(self, "重命名会话", "会话名称：", text=rec.title)
        if ok and name.strip():
            self.coordinator.repository.renameConversation(rec.conversationId, name.strip())
            self.titleLabel.setText(name.strip())
            self._refreshSidebar()

    def _onDeleteClicked(self) -> None:
        cid = self.coordinator.activeConversationId()
        if cid:
            self.coordinator.deleteConversation(cid)

    def _onSendRequested(self, text: str) -> None:
        cid = self.coordinator.activeConversationId()
        if not cid:
            rec = self.createConversation()
            cid = rec.conversationId
        atts = self.coordinator.repository.getDraftAttachments(cid)
        req = self.coordinator.sendMessage(cid, text, attachments=atts)
        if req is not None:
            self._draftSavingSuppressed = True
            self.chatInput.clear()
            self.draftAttachmentStrip.setAttachments(())
            self._draftSavingSuppressed = False

    def _onStopRequested(self) -> None:
        cid = self.coordinator.activeConversationId()
        if cid:
            self.coordinator.requestStop(cid)

    def _onDetachStopClicked(self) -> None:
        cid = self.coordinator.activeConversationId()
        if cid and self.coordinator.forceDetachStop(cid):
            self.timeoutBar.setVisible(False)
            self._updateStateControls()

    def _onRetryRequested(self, messageId: str) -> None:
        cid = self.coordinator.activeConversationId()
        if cid:
            self.coordinator.retryMessage(cid, messageId)

    def _onMessageSelected(self, messageId: str) -> None:
        cid = self.coordinator.activeConversationId()
        if cid:
            self.coordinator.repository.setSelectedMessageId(cid, messageId)

    def _onDraftTextChanged(self) -> None:
        if self._draftSavingSuppressed:
            return
        cid = self.coordinator.activeConversationId()
        if cid:
            self.coordinator.repository.setDraft(cid, self.chatInput.text())

    def _onRemoveDraftAttachment(self, attachmentId: str) -> None:
        cid = self.coordinator.activeConversationId()
        if not cid:
            return
        atts = [a for a in self.coordinator.repository.getDraftAttachments(cid) if a.attachmentId != attachmentId]
        self.coordinator.repository.setDraftAttachments(cid, atts)
        self.draftAttachmentStrip.setAttachments(atts)

    def _onApprovalSubmitted(
        self,
        approvalId: str,
        revision: int,
        status: str,
        reason: str,
        draftDiff: str,
    ) -> None:
        cid = self.coordinator.activeConversationId()
        if not cid:
            return
        ok = self.coordinator.submitApprovalDecision(
            cid, approvalId, revision, status, reason=reason, draftDiff=draftDiff
        )
        if ok:
            self.approvalSubmitted.emit(approvalId, revision, status, reason, draftDiff)

    def _onCitationLocateRequested(self, citation: SceneCitationRef) -> None:
        self.locateCitation(citation)

    def _applyTokens(self) -> None:
        if not isQtValid(self):
            return
        base = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        warn_bg = colorToQss(semanticColor(SemanticColor.WARNING_BG, widget=self))
        text = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        secondary = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, widget=self))
        selected = colorToQss(semanticColor(SemanticColor.BG_SELECTED, widget=self))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        self.setStyleSheet(
            f"ConversationWorkspace {{ background-color: {base}; color: {text}; }}"
            f"QFrame#cwSidebar, QFrame#cwDetails {{ background-color: {surface}; border: 1px solid {border}; }}"
            f"QWidget#cwHeader {{ background-color: {surface}; border-bottom: 1px solid {border}; }}"
            f"QWidget#cwFooter {{ background-color: {surface}; border-top: 1px solid {border}; }}"
            f"QFrame#cwTimeoutBar {{ background-color: {warn_bg}; border-bottom: 1px solid {border}; }}"
            f"QLineEdit#cwSearchEdit {{ background-color: {base}; color: {text}; border: 1px solid {border}; "
            f" border-radius: 4px; padding: 4px 8px; selection-background-color: {accent}; }}"
            f"QListWidget#cwConvList {{ background-color: {base}; color: {text}; border: 1px solid {border}; "
            f" border-radius: 4px; outline: none; padding: 4px; }}"
            f"QListWidget#cwConvList::item {{ padding: 5px 8px; border-radius: 4px; }}"
            f"QListWidget#cwConvList::item:hover {{ background-color: {hover}; color: {text}; }}"
            f"QListWidget#cwConvList::item:selected {{ background-color: {selected}; color: {text}; }}"
            f"QTabWidget#cwDetailsTabs::pane {{ background-color: {base}; border: 1px solid {border}; top: -1px; }}"
            f"QTabWidget#cwDetailsTabs QTabBar::tab {{ background-color: transparent; color: {secondary}; "
            f" border: none; border-bottom: 2px solid transparent; padding: 5px 10px; margin-right: 2px; }}"
            f"QTabWidget#cwDetailsTabs QTabBar::tab:hover {{ background-color: {hover}; color: {text}; }}"
            f"QTabWidget#cwDetailsTabs QTabBar::tab:selected {{ background-color: {surface}; color: {text}; "
            f" border-bottom: 2px solid {accent}; }}"
            f"QTabWidget#cwDetailsTabs QScrollArea {{ background-color: transparent; border: none; }}"
            f"QTabWidget#cwDetailsTabs QScrollArea > QWidget > QWidget {{ background-color: transparent; }}"
            f"QTabWidget#cwDetailsTabs QWidget#qt_scrollarea_viewport {{ background-color: transparent; }}\n"
            + build_scrollbar_qss(self, scope="ConversationWorkspace")
        )

    def dispose(self) -> None:
        """Stop timers, unsubscribe adapters, and close coordinator cleanly."""
        if isQtValid(self._timeoutTimer):
            self._timeoutTimer.stop()
        self.adapter.detach()
        self.coordinator.unsubscribeAll(self._onGlobalNotification)
        self.coordinator.close()

    def closeEvent(self, event) -> None:
        self.dispose()
        super().closeEvent(event)
