# coding:utf-8
"""Desktop Fluent AssistantPanel without WebEngine dependency."""
from dataclasses import dataclass, field
from enum import Enum
import html
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union
import uuid

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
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
from ._m3_utils import isQtValid
from .ai_cards import (
    ApprovalCard,
    ApprovalStatus,
    CitationItem,
    CitationView,
    SuggestionCardGroup,
    SuggestionItem,
    SuggestionLayout,
    ToolCallCard,
    ToolCallStatus,
)
from .button import PushButton, TransparentToolButton
from .chat import CodeBlockWidget
from .chat_input import ChatInput, SendShortcutMode
from .diff_view import DiffView, DiffViewMode
from .label import BodyLabel, CaptionLabel, StrongBodyLabel
from .state_view import EmptyState
from .status_badge import StatusBadge, StatusLevel


class AssistantState(Enum):
    """Streaming state machine for AssistantPanel."""

    IDLE = "idle"
    STREAMING = "streaming"
    STOPPING = "stopping"
    ERROR = "error"


class AssistantMessageRole(Enum):
    """Message roles supported by AssistantPanel."""

    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"
    SYSTEM = "system"


_ROLE_LABELS = {
    AssistantMessageRole.USER: "用户",
    AssistantMessageRole.ASSISTANT: "助手",
    AssistantMessageRole.TOOL: "工具",
    AssistantMessageRole.SYSTEM: "系统",
}

_CITATION_REF_RE = re.compile(r"\[(\d+)\]")


@dataclass
class AssistantMessage:
    """Data model for a single message inside AssistantPanel."""

    id: str
    role: AssistantMessageRole
    content: str = ""
    status: str = "done"  # "done", "streaming", "stopped", "error"
    error: str = ""
    prompt: str = ""
    citations: List[CitationItem] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


def _splitFencedBlocks(text: str) -> List[Tuple[str, ...]]:
    """Lightweight splitter for ```lang ... ``` fenced code blocks (not full Markdown)."""
    if not text:
        return []
    blocks: List[Tuple[str, ...]] = []
    lines = text.splitlines(keepends=True)
    buf: List[str] = []
    code_buf: List[str] = []
    in_code = False
    lang = ""

    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("```"):
            if not in_code:
                if buf:
                    blocks.append(("text", "".join(buf).rstrip("\n")))
                    buf.clear()
                in_code = True
                lang = stripped[3:].strip().split()[0] if stripped[3:].strip() else "plaintext"
                code_buf.clear()
            else:
                blocks.append(("code", lang, "".join(code_buf).rstrip("\n")))
                code_buf.clear()
                in_code = False
                lang = ""
        else:
            if in_code:
                code_buf.append(line)
            else:
                buf.append(line)

    if in_code:
        blocks.append(("code", lang, "".join(code_buf).rstrip("\n")))
    elif buf:
        content = "".join(buf)
        if content:
            blocks.append(("text", content.rstrip("\n")))
    return blocks


def _formatTextWithCitations(text: str, citationIndices: set, accentColor: str) -> str:
    """Escape text and linkify [N] markers matching attached citation indices."""
    escaped = html.escape(text).replace("\n", "<br>")
    if not citationIndices:
        return escaped

    def _repl(match: re.Match) -> str:
        idx = int(match.group(1))
        if idx in citationIndices:
            return (
                f"<a href='cite:{idx}' style='color:{accentColor};text-decoration:none;"
                f"font-weight:600;'>[{idx}]</a>"
            )
        return match.group(0)

    return _CITATION_REF_RE.sub(_repl, escaped)


class _AssistantMessageRow(QFrame):
    """Rendered row widget for a single AssistantMessage."""

    retryClicked = Signal(str)           # msg_id
    citationActivated = Signal(int)      # citation index
    citationClicked = Signal(object)     # CitationItem
    codeCopied = Signal(str)

    def __init__(self, message: AssistantMessage, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("AssistantMessageRow")
        self.setProperty("role", message.role.value)
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.message = message

        self._bodyWidgets: List[QWidget] = []
        self._textLabelSources: List[Tuple[QLabel, str]] = []
        self._lastStructureKey: Optional[Tuple[Tuple[str, ...], Tuple[int, ...]]] = None
        self._lastSingleTextLabel: Optional[QLabel] = None

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(12, 10, 12, 10)
        self.vBoxLayout.setSpacing(6)

        # Header
        self.headerLayout = QHBoxLayout()
        self.headerLayout.setSpacing(8)
        role_text = _ROLE_LABELS.get(message.role, message.role.value)
        self.roleLabel = StrongBodyLabel(role_text, self)
        self.roleLabel.setObjectName("assistantMsgRole")

        self.statusBadge = StatusBadge("", StatusLevel.NEUTRAL, parent=self)
        self.statusBadge.setObjectName("assistantMsgStatus")
        self.statusBadge.setVisible(False)

        self.headerLayout.addWidget(self.roleLabel)
        self.headerLayout.addWidget(self.statusBadge)
        self.headerLayout.addStretch(1)

        # Body container
        self.bodyContainer = QWidget(self)
        self.bodyLayout = QVBoxLayout(self.bodyContainer)
        self.bodyLayout.setContentsMargins(0, 0, 0, 0)
        self.bodyLayout.setSpacing(6)

        # Error/retry footer
        self.footerWidget = QWidget(self)
        self.footerLayout = QHBoxLayout(self.footerWidget)
        self.footerLayout.setContentsMargins(0, 2, 0, 0)
        self.footerLayout.setSpacing(8)

        self.errorLabel = CaptionLabel("", self.footerWidget)
        self.errorLabel.setObjectName("assistantMsgError")
        self.errorLabel.setWordWrap(True)

        self.retryButton = PushButton("重试", self.footerWidget)
        self.retryButton.setObjectName("assistantMsgRetryButton")
        self.retryButton.setAccessibleName("重试该消息")
        self.retryButton.clicked.connect(lambda: self.retryClicked.emit(self.message.id))

        self.footerLayout.addWidget(self.errorLabel, 1)
        self.footerLayout.addWidget(self.retryButton)
        self.footerWidget.setVisible(False)

        # Citation view
        self.citationView = CitationView(parent=self)
        self.citationView.setVisible(False)
        self.citationView.citationClicked.connect(self.citationClicked.emit)
        self.citationView.citationActivated.connect(self.citationActivated.emit)

        self.vBoxLayout.addLayout(self.headerLayout)
        self.vBoxLayout.addWidget(self.bodyContainer)
        self.vBoxLayout.addWidget(self.citationView)
        self.vBoxLayout.addWidget(self.footerWidget)

        self.setAccessibleName(f"{role_text}消息")
        designTokens.subscribe(self, self._applyTokens)
        self.refresh()
        self._applyTokens()

    def _clearBody(self):
        for w in self._bodyWidgets:
            self.bodyLayout.removeWidget(w)
            w.deleteLater()
        self._bodyWidgets.clear()
        self._textLabelSources.clear()
        self._lastSingleTextLabel = None

    def _onLinkActivated(self, href: str):
        if href.startswith("cite:"):
            try:
                idx = int(href.split(":", 1)[1])
            except ValueError:
                return
            self.citationView.highlightCitation(idx, focus=True)
            item = self.citationView.citationByIndex(idx)
            if item is not None:
                self.citationClicked.emit(item)
            self.citationActivated.emit(idx)

    def _makeTextLabel(self, text: str, citationIndices: set, accent: str) -> QLabel:
        lbl = QLabel(self.bodyContainer)
        lbl.setObjectName("assistantMsgText")
        lbl.setWordWrap(True)
        lbl.setTextFormat(Qt.RichText)
        lbl.setOpenExternalLinks(False)
        lbl.setTextInteractionFlags(
            Qt.TextSelectableByMouse
            | Qt.TextSelectableByKeyboard
            | Qt.LinksAccessibleByMouse
            | Qt.LinksAccessibleByKeyboard
        )
        lbl.setText(_formatTextWithCitations(text, citationIndices, accent))
        lbl.linkActivated.connect(self._onLinkActivated)
        return lbl

    def refresh(self):
        msg = self.message
        blocks = _splitFencedBlocks(msg.content)
        cite_indices = tuple(sorted(c.index for c in msg.citations))
        cite_set = set(cite_indices)
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))

        # Status badge
        if msg.status == "streaming":
            self.statusBadge.setText("生成中…")
            self.statusBadge.setLevel(StatusLevel.INFO)
            self.statusBadge.setVisible(True)
        elif msg.status == "stopped":
            self.statusBadge.setText("已停止")
            self.statusBadge.setLevel(StatusLevel.WARNING)
            self.statusBadge.setVisible(True)
        elif msg.status == "error":
            self.statusBadge.setText("失败")
            self.statusBadge.setLevel(StatusLevel.ERROR)
            self.statusBadge.setVisible(True)
        else:
            self.statusBadge.setVisible(False)

        # Fast-path update for single text block during streaming
        struct_key = (tuple(b[0] for b in blocks), cite_indices)
        if (
            struct_key == (("text",), cite_indices)
            and self._lastStructureKey == struct_key
            and self._lastSingleTextLabel is not None
            and isQtValid(self._lastSingleTextLabel)
        ):
            self._lastSingleTextLabel.setText(
                _formatTextWithCitations(blocks[0][1], cite_set, accent)
            )
            self._textLabelSources = [(self._lastSingleTextLabel, blocks[0][1])]
        else:
            self._clearBody()
            self._lastStructureKey = struct_key
            for blk in blocks:
                if blk[0] == "text":
                    lbl = self._makeTextLabel(blk[1], cite_set, accent)
                    self._bodyWidgets.append(lbl)
                    self._textLabelSources.append((lbl, blk[1]))
                    self.bodyLayout.addWidget(lbl)
                    if len(blocks) == 1:
                        self._lastSingleTextLabel = lbl
                else:
                    cb = CodeBlockWidget(blk[1], blk[2], parent=self.bodyContainer)
                    cb.copied.connect(self.codeCopied.emit)
                    self._bodyWidgets.append(cb)
                    self.bodyLayout.addWidget(cb)
            if not blocks and msg.status == "streaming":
                lbl = self._makeTextLabel("正在思考…", set(), accent)
                self._bodyWidgets.append(lbl)
                self._textLabelSources.append((lbl, "正在思考…"))
                self.bodyLayout.addWidget(lbl)

        # Citations
        if msg.citations:
            self.citationView.setCitations(msg.citations)
        else:
            self.citationView.setVisible(False)

        # Error / Stopped footer with Retry
        if msg.status == "error":
            self.errorLabel.setText(f"失败原因：{msg.error or '未知错误'}")
            self.footerWidget.setVisible(True)
            self.retryButton.setVisible(True)
        elif msg.status == "stopped":
            self.errorLabel.setText("已停止生成，以上为已保留的内容。")
            self.footerWidget.setVisible(True)
            self.retryButton.setVisible(True)
        else:
            self.footerWidget.setVisible(False)

        role_text = _ROLE_LABELS.get(msg.role, msg.role.value)
        preview = msg.content[:80] if msg.content else msg.error
        self.setAccessibleDescription(f"{role_text}：{preview}")
        self.updateGeometry()

    def _applyTokens(self):
        if not isQtValid(self):
            return
        spacing = int(designMetric("spacing", self, 8))
        radius = int(designMetric("overlayRadius", self, 8))
        font_size = int(designMetric("inputFontSize", self, 13))
        pad_x = max(10, spacing + 4)
        pad_y = max(8, spacing)

        self.vBoxLayout.setContentsMargins(pad_x, pad_y, pad_x, pad_y)
        self.vBoxLayout.setSpacing(max(4, spacing - 2))
        self.roleLabel.setFont(getFont(max(11, font_size - 1), QFont.DemiBold))

        role = self.message.role
        if role == AssistantMessageRole.USER:
            bg = colorToQss(semanticColor(SemanticColor.INFO_BG, widget=self))
            border = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        elif role == AssistantMessageRole.SYSTEM:
            bg = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
            border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        elif role == AssistantMessageRole.TOOL:
            bg = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
            border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        else:
            bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
            border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))

        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        err = colorToQss(semanticColor(SemanticColor.ERROR, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))

        self.setStyleSheet(
            f"QFrame#AssistantMessageRow {{"
            f" background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px;"
            f"}}"
            f"QFrame#AssistantMessageRow QLabel#assistantMsgRole {{ color: {fg}; background: transparent; }}"
            f"QFrame#AssistantMessageRow QLabel#assistantMsgText {{ color: {fg}; background: transparent; }}"
            f"QFrame#AssistantMessageRow QLabel#assistantMsgError {{"
            f" color: {err if self.message.status == 'error' else sec}; background: transparent;"
            f"}}"
        )
        # Keep font and citation link accent color synced on body labels
        body_font = getFont(font_size)
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        cite_set = {c.index for c in self.message.citations}
        for lbl, raw_text in self._textLabelSources:
            if isQtValid(lbl):
                lbl.setFont(body_font)
                lbl.setText(_formatTextWithCitations(raw_text, cite_set, accent))


class AssistantPanel(QFrame):
    """Desktop AI assistant panel combining messages, input, suggestions, tool calls, diffs, approvals, and citations.

    No WebEngine or built-in model/network calls; applications inject handlers or connect signals.
    """

    sendRequested = Signal(str)
    stopRequested = Signal(str)             # active message id
    retryRequested = Signal(str, str)       # (failed message id, prompt text)
    suggestionSelected = Signal(object)     # SuggestionItem
    approvalDecided = Signal(str, object, str)  # (approval id, ApprovalStatus, reason)
    citationClicked = Signal(object)        # CitationItem
    codeCopied = Signal(str)
    stateChanged = Signal(object)           # AssistantState
    messageAdded = Signal(str)              # message id
    messageUpdated = Signal(str)            # message id
    cleared = Signal()

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        title: str = "AI 助手",
        emptyTitle: str = "开始对话",
        emptyDescription: str = "输入问题或选择下方建议开始模拟协作。",
        suggestions: Sequence[SuggestionItem] = (),
        shortcutMode: SendShortcutMode = SendShortcutMode.ENTER,
        maxInputLength: Optional[int] = 4000,
    ):
        super().__init__(parent)
        self.setObjectName("AssistantPanel")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAccessibleName(title)
        self.setAccessibleDescription("桌面端 AI 助手面板")

        self._state = AssistantState.IDLE
        self._activeStreamId: Optional[str] = None
        self._messages: List[AssistantMessage] = []
        self._messageRows: Dict[str, _AssistantMessageRow] = {}
        self._streamWidgets: List[QWidget] = []
        self._followBottom = True
        self._programmaticScroll = False
        self._bottomThreshold = 28
        self._autoSendSuggestion = False

        self._sendHandler: Optional[Callable[[str], None]] = None
        self._stopHandler: Optional[Callable[[str], None]] = None
        self._retryHandler: Optional[Callable[[str, str], None]] = None

        self._scrollTimer = QTimer(self)
        self._scrollTimer.setSingleShot(True)
        self._scrollTimer.setInterval(0)
        self._scrollTimer.timeout.connect(lambda: self.scrollToBottom(force=False))

        self.rootLayout = QVBoxLayout(self)
        self.rootLayout.setContentsMargins(0, 0, 0, 0)
        self.rootLayout.setSpacing(0)

        # Header
        self.header = QWidget(self)
        self.header.setObjectName("assistantHeader")
        self.headerLayout = QHBoxLayout(self.header)
        self.headerLayout.setContentsMargins(14, 10, 14, 10)
        self.headerLayout.setSpacing(8)

        self.titleLabel = StrongBodyLabel(title, self.header)
        self.titleLabel.setObjectName("assistantTitle")

        self.stateBadge = StatusBadge("空闲", StatusLevel.NEUTRAL, parent=self.header)
        self.stateBadge.setObjectName("assistantStateBadge")

        self.clearButton = TransparentToolButton(FluentIcon.DELETE, self.header)
        self.clearButton.setObjectName("assistantClearButton")
        self.clearButton.setToolTip("清空会话")
        self.clearButton.setAccessibleName("清空会话")
        self.clearButton.clicked.connect(self.clear)

        self.headerLayout.addWidget(self.titleLabel)
        self.headerLayout.addWidget(self.stateBadge)
        self.headerLayout.addStretch(1)
        self.headerLayout.addWidget(self.clearButton)

        # Content stack: page 0 = empty state + suggestions, page 1 = scroll stream
        self.contentStack = QStackedWidget(self)
        self.contentStack.setObjectName("assistantContentStack")

        # Empty page
        self.emptyPage = QWidget(self.contentStack)
        self.emptyLayout = QVBoxLayout(self.emptyPage)
        self.emptyLayout.setContentsMargins(20, 20, 20, 20)
        self.emptyLayout.setSpacing(16)
        self.emptyLayout.addStretch(1)

        self.emptyState = EmptyState(
            title=emptyTitle,
            description=emptyDescription,
            icon=FluentIcon.CHAT,
            parent=self.emptyPage,
        )
        self.emptyLayout.addWidget(self.emptyState)

        self.suggestionGroup = SuggestionCardGroup(
            suggestions,
            parent=self.emptyPage,
            layoutMode=SuggestionLayout.GRID,
            columns=2,
        )
        self.suggestionGroup.suggestionSelected.connect(self._onSuggestionSelected)
        self.suggestionGroup.setVisible(bool(suggestions))
        self.emptyLayout.addWidget(self.suggestionGroup)
        self.emptyLayout.addStretch(1)

        # Stream page
        self.streamPage = QWidget(self.contentStack)
        self.streamPageLayout = QVBoxLayout(self.streamPage)
        self.streamPageLayout.setContentsMargins(0, 0, 0, 0)
        self.streamPageLayout.setSpacing(0)

        self.scrollArea = QScrollArea(self.streamPage)
        self.scrollArea.setObjectName("assistantScrollArea")
        self.scrollArea.setWidgetResizable(True)
        self.scrollArea.setFrameShape(QFrame.NoFrame)
        self.scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scrollArea.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scrollArea.setAccessibleName("消息流")

        self.streamContainer = QWidget(self.scrollArea)
        self.streamContainer.setObjectName("assistantStreamContainer")
        self.streamLayout = QVBoxLayout(self.streamContainer)
        self.streamLayout.setContentsMargins(12, 12, 12, 12)
        self.streamLayout.setSpacing(10)
        self.streamLayout.addStretch(1)
        self.scrollArea.setWidget(self.streamContainer)

        vbar = self.scrollArea.verticalScrollBar()
        vbar.valueChanged.connect(self._onScrollValueChanged)
        vbar.rangeChanged.connect(self._onScrollRangeChanged)

        # Scroll-to-bottom helper bar
        self.bottomJumpBar = QWidget(self.streamPage)
        self.bottomJumpLayout = QHBoxLayout(self.bottomJumpBar)
        self.bottomJumpLayout.setContentsMargins(12, 4, 12, 4)
        self.bottomJumpLayout.addStretch(1)
        self.scrollToBottomButton = PushButton("回到底部", self.bottomJumpBar)
        self.scrollToBottomButton.setObjectName("assistantScrollBottomButton")
        self.scrollToBottomButton.setAccessibleName("滚动到消息底部")
        self.scrollToBottomButton.clicked.connect(lambda: self.scrollToBottom(force=True))
        self.bottomJumpLayout.addWidget(self.scrollToBottomButton)
        self.bottomJumpLayout.addStretch(1)
        self.bottomJumpBar.setVisible(False)

        self.streamPageLayout.addWidget(self.scrollArea, 1)
        self.streamPageLayout.addWidget(self.bottomJumpBar)

        self.contentStack.addWidget(self.emptyPage)
        self.contentStack.addWidget(self.streamPage)

        # Footer with ChatInput
        self.footer = QWidget(self)
        self.footer.setObjectName("assistantFooter")
        self.footerLayout = QVBoxLayout(self.footer)
        self.footerLayout.setContentsMargins(12, 8, 12, 12)
        self.footerLayout.setSpacing(6)

        self.chatInput = ChatInput(
            parent=self.footer,
            maxLength=maxInputLength,
            shortcutMode=shortcutMode,
        )
        self.chatInput.sendRequested.connect(self._onInputSend)
        self.chatInput.stopRequested.connect(self.requestStop)
        self.footerLayout.addWidget(self.chatInput)

        self.rootLayout.addWidget(self.header)
        self.rootLayout.addWidget(self.contentStack, 1)
        self.rootLayout.addWidget(self.footer)

        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()
        self._updateEmptyVisibility()
        self._updateStateBadge()

    # ------------------------------------------------------------------
    # Handlers / Protocol Injection
    # ------------------------------------------------------------------
    def setSendHandler(self, handler: Optional[Callable[[str], None]]):
        self._sendHandler = handler

    def setStopHandler(self, handler: Optional[Callable[[str], None]]):
        self._stopHandler = handler

    def setRetryHandler(self, handler: Optional[Callable[[str, str], None]]):
        self._retryHandler = handler

    def setSuggestions(self, items: Sequence[SuggestionItem]):
        self.suggestionGroup.setItems(items)
        self.suggestionGroup.setVisible(bool(items))

    def setSuggestionLayoutMode(self, mode: SuggestionLayout):
        self.suggestionGroup.setLayoutMode(mode)

    def setSuggestionAutoSend(self, autoSend: bool):
        self._autoSendSuggestion = bool(autoSend)

    # ------------------------------------------------------------------
    # State Machine
    # ------------------------------------------------------------------
    def state(self) -> AssistantState:
        return self._state

    def activeStreamId(self) -> Optional[str]:
        return self._activeStreamId

    def _setState(self, state: AssistantState):
        if not isinstance(state, AssistantState):
            raise TypeError(f"Expected AssistantState, got {type(state).__name__}")
        if state == self._state:
            return
        self._state = state
        self._updateStateBadge()
        if state == AssistantState.STREAMING:
            self.chatInput.setBusy(True)
            self.chatInput.setStopping(False)
        elif state == AssistantState.STOPPING:
            self.chatInput.setBusy(True)
            self.chatInput.setStopping(True)
        else:
            self.chatInput.setBusy(False)
            self.chatInput.setStopping(False)
        self.stateChanged.emit(state)

    def _updateStateBadge(self):
        mapping = {
            AssistantState.IDLE: ("空闲", StatusLevel.NEUTRAL),
            AssistantState.STREAMING: ("流式输出中", StatusLevel.INFO),
            AssistantState.STOPPING: ("正在停止", StatusLevel.WARNING),
            AssistantState.ERROR: ("出错", StatusLevel.ERROR),
        }
        text, level = mapping[self._state]
        self.stateBadge.setText(text)
        self.stateBadge.setLevel(level)

    # ------------------------------------------------------------------
    # Messaging & Streaming API
    # ------------------------------------------------------------------
    def messages(self) -> List[AssistantMessage]:
        return list(self._messages)

    def message(self, msg_id: str) -> Optional[AssistantMessage]:
        for m in self._messages:
            if m.id == msg_id:
                return m
        return None

    def sendMessage(self, text: str) -> Optional[AssistantMessage]:
        """Submit a user message programmatically (respects streaming state)."""
        if self._state in (AssistantState.STREAMING, AssistantState.STOPPING):
            return None
        cleaned = (text or "").strip()
        if not cleaned:
            return None
        if self._state == AssistantState.ERROR:
            self._setState(AssistantState.IDLE)
        msg = self.addMessage(AssistantMessageRole.USER, cleaned)
        self.chatInput.clear()
        self.sendRequested.emit(cleaned)
        if self._sendHandler is not None:
            self._sendHandler(cleaned)
        return msg

    def _uniqueMessageId(self, requested: Optional[str]) -> str:
        if requested:
            candidate = str(requested)
            if candidate not in self._messageRows:
                return candidate
            idx = 2
            while f"{candidate}_{idx}" in self._messageRows:
                idx += 1
            return f"{candidate}_{idx}"
        candidate = uuid.uuid4().hex[:10]
        while candidate in self._messageRows:
            candidate = uuid.uuid4().hex[:10]
        return candidate

    def addMessage(
        self,
        role: AssistantMessageRole,
        content: str = "",
        *,
        status: str = "done",
        error: str = "",
        prompt: str = "",
        citations: Sequence[CitationItem] = (),
        msg_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AssistantMessage:
        mid = self._uniqueMessageId(msg_id)
        msg = AssistantMessage(
            id=mid,
            role=role,
            content=content,
            status=status,
            error=error,
            prompt=prompt,
            citations=list(citations or ()),
            metadata=dict(metadata or {}),
        )
        self._messages.append(msg)
        row = _AssistantMessageRow(msg, parent=self.streamContainer)
        row.retryClicked.connect(self.retryMessage)
        row.citationClicked.connect(self.citationClicked.emit)
        row.codeCopied.connect(self.codeCopied.emit)
        self._messageRows[mid] = row
        self._insertStreamWidget(row)
        self._updateEmptyVisibility()
        self.messageAdded.emit(mid)
        if self._followBottom:
            self._scheduleScrollToBottom()
        return msg

    def appendMessage(self, role: AssistantMessageRole, content: str = "", **kwargs) -> AssistantMessage:
        return self.addMessage(role, content, **kwargs)

    def removeMessage(self, msg_id: str) -> bool:
        target = self.message(msg_id)
        if target is None:
            return False
        self._messages = [m for m in self._messages if m.id != msg_id]
        row = self._messageRows.pop(msg_id, None)
        if row is not None:
            self.streamLayout.removeWidget(row)
            if row in self._streamWidgets:
                self._streamWidgets.remove(row)
            row.deleteLater()
        if self._activeStreamId == msg_id:
            self._activeStreamId = None
            if self._state in (AssistantState.STREAMING, AssistantState.STOPPING):
                self._setState(AssistantState.IDLE)
        self._updateEmptyVisibility()
        return True

    def beginStream(
        self,
        *,
        msg_id: Optional[str] = None,
        role: AssistantMessageRole = AssistantMessageRole.ASSISTANT,
        prompt: str = "",
        initialContent: str = "",
    ) -> str:
        """Start a new streaming assistant message.

        If another stream is still active, finalize it as 'stopped' first so no
        message is ever stranded in 'streaming'.
        """
        if self._activeStreamId is not None:
            prev_id = self._activeStreamId
            prev_msg = self.message(prev_id)
            if prev_msg is not None and prev_msg.status == "streaming":
                prev_msg.status = "stopped"
                prev_row = self._messageRows.get(prev_id)
                if prev_row is not None and isQtValid(prev_row):
                    prev_row.refresh()
                self.messageUpdated.emit(prev_id)
            self._activeStreamId = None

        if not prompt:
            for m in reversed(self._messages):
                if m.role == AssistantMessageRole.USER:
                    prompt = m.content
                    break
        msg = self.addMessage(
            role,
            initialContent,
            status="streaming",
            prompt=prompt,
            msg_id=msg_id,
        )
        self._activeStreamId = msg.id
        self._setState(AssistantState.STREAMING)
        return msg.id

    def appendStream(self, delta: str, msg_id: Optional[str] = None) -> bool:
        """Append incremental chunk to the active streaming message."""
        mid = msg_id or self._activeStreamId
        if not mid or self._state != AssistantState.STREAMING or mid != self._activeStreamId:
            return False
        msg = self.message(mid)
        if msg is None or msg.status != "streaming":
            return False
        msg.content += "" if delta is None else str(delta)
        row = self._messageRows.get(mid)
        if row is not None and isQtValid(row):
            row.refresh()
        self.messageUpdated.emit(mid)
        if self._followBottom:
            self._scheduleScrollToBottom()
        return True

    def endStream(self, msg_id: Optional[str] = None) -> bool:
        """Complete the active streaming message and return to IDLE."""
        mid = msg_id or self._activeStreamId
        if (
            not mid
            or self._activeStreamId is None
            or mid != self._activeStreamId
            or self._state not in (AssistantState.STREAMING, AssistantState.STOPPING)
        ):
            return False
        msg = self.message(mid)
        if msg is None:
            return False
        msg.status = "done"
        row = self._messageRows.get(mid)
        if row is not None and isQtValid(row):
            row.refresh()
        self._activeStreamId = None
        self._setState(AssistantState.IDLE)
        self.messageUpdated.emit(mid)
        return True

    def requestStop(self) -> bool:
        """Request stopping the active stream; preserves content received so far."""
        if self._state != AssistantState.STREAMING or not self._activeStreamId:
            return False
        mid = self._activeStreamId
        self._setState(AssistantState.STOPPING)
        self.stopRequested.emit(mid)
        if self._stopHandler is not None:
            self._stopHandler(mid)
        return True

    def finishStop(self, msg_id: Optional[str] = None) -> bool:
        """Finalize stopping, retaining all partial content and marking message stopped."""
        mid = msg_id or self._activeStreamId
        if (
            not mid
            or self._activeStreamId is None
            or mid != self._activeStreamId
            or self._state not in (AssistantState.STOPPING, AssistantState.STREAMING)
        ):
            return False
        msg = self.message(mid)
        if msg is None:
            return False
        msg.status = "stopped"
        row = self._messageRows.get(mid)
        if row is not None and isQtValid(row):
            row.refresh()
        self._activeStreamId = None
        self._setState(AssistantState.IDLE)
        self.messageUpdated.emit(mid)
        return True

    def failStream(self, reason: str, msg_id: Optional[str] = None) -> bool:
        """Mark the active streaming message failed with an error reason and Retry."""
        mid = msg_id or self._activeStreamId
        if (
            not mid
            or self._activeStreamId is None
            or mid != self._activeStreamId
            or self._state not in (AssistantState.STREAMING, AssistantState.STOPPING)
        ):
            return False
        msg = self.message(mid)
        if msg is None:
            return False
        msg.status = "error"
        msg.error = str(reason or "未知错误")
        row = self._messageRows.get(mid)
        if row is not None and isQtValid(row):
            row.refresh()
        self._activeStreamId = None
        self._setState(AssistantState.ERROR)
        self.messageUpdated.emit(mid)
        return True

    def retryMessage(self, msg_id: Optional[str] = None) -> bool:
        """Emit retryRequested for a failed or stopped message only."""
        if self._state in (AssistantState.STREAMING, AssistantState.STOPPING):
            return False
        target: Optional[AssistantMessage] = None
        if msg_id is not None:
            candidate = self.message(msg_id)
            if candidate is None or candidate.status not in ("error", "stopped"):
                return False
            target = candidate
        else:
            for m in reversed(self._messages):
                if m.status in ("error", "stopped"):
                    target = m
                    break
        if target is None:
            return False
        prompt = target.prompt
        if not prompt:
            idx = self._messages.index(target)
            for prev in reversed(self._messages[:idx]):
                if prev.role == AssistantMessageRole.USER:
                    prompt = prev.content
                    break
        self.retryRequested.emit(target.id, prompt)
        if self._retryHandler is not None:
            self._retryHandler(target.id, prompt)
        return True

    # ------------------------------------------------------------------
    # Rich Embedded Components
    # ------------------------------------------------------------------
    def addToolCall(
        self,
        toolName: str,
        *,
        status: ToolCallStatus = ToolCallStatus.PENDING,
        arguments: Any = None,
        result: Any = None,
        error: str = "",
        durationMs: Optional[int] = None,
        expanded: bool = False,
        callId: str = "",
    ) -> ToolCallCard:
        card = ToolCallCard(
            toolName,
            parent=self.streamContainer,
            status=status,
            arguments=arguments,
            result=result,
            error=error,
            durationMs=durationMs,
            expanded=expanded,
            callId=callId,
        )
        card.copied.connect(self.codeCopied.emit)
        self._insertStreamWidget(card)
        self._updateEmptyVisibility()
        if self._followBottom:
            self._scheduleScrollToBottom()
        return card

    def addApproval(
        self,
        title: str,
        description: str = "",
        *,
        riskLevel: str = "",
        details: str = "",
        diff: str = "",
        approveText: str = "批准执行",
        rejectText: str = "拒绝",
        timeoutMs: Optional[int] = None,
        approvalId: str = "",
    ) -> ApprovalCard:
        aid = approvalId or uuid.uuid4().hex[:10]
        card = ApprovalCard(
            title,
            description,
            parent=self.streamContainer,
            riskLevel=riskLevel,
            details=details,
            diff=diff,
            approveText=approveText,
            rejectText=rejectText,
            timeoutMs=timeoutMs,
            approvalId=aid,
        )
        card.decided.connect(lambda st, reason, _id=aid: self.approvalDecided.emit(_id, st, reason))
        self._insertStreamWidget(card)
        self._updateEmptyVisibility()
        if self._followBottom:
            self._scheduleScrollToBottom()
        return card

    def addDiff(
        self,
        diff_text: str,
        *,
        mode: DiffViewMode = DiffViewMode.UNIFIED,
        maxHeight: int = 320,
    ) -> DiffView:
        view = DiffView(diff_text, parent=self.streamContainer, mode=mode, maxHeight=maxHeight)
        view.copied.connect(self.codeCopied.emit)
        self._insertStreamWidget(view)
        self._updateEmptyVisibility()
        if self._followBottom:
            self._scheduleScrollToBottom()
        return view

    def setCitations(
        self,
        citations: Sequence[CitationItem],
        msg_id: Optional[str] = None,
    ) -> bool:
        mid = msg_id or (self._messages[-1].id if self._messages else None)
        if not mid:
            return False
        msg = self.message(mid)
        if msg is None:
            return False
        msg.citations = list(citations or ())
        row = self._messageRows.get(mid)
        if row is not None and isQtValid(row):
            row.refresh()
        self.messageUpdated.emit(mid)
        return True

    def clear(self):
        """Clear all messages and embedded cards and return to empty IDLE state."""
        for w in self._streamWidgets:
            self.streamLayout.removeWidget(w)
            w.deleteLater()
        self._streamWidgets.clear()
        self._messageRows.clear()
        self._messages.clear()
        self._activeStreamId = None
        self._followBottom = True
        self._scrollTimer.stop()
        self.bottomJumpBar.setVisible(False)
        self._setState(AssistantState.IDLE)
        self._updateEmptyVisibility()
        self.cleared.emit()

    # ------------------------------------------------------------------
    # Scroll Follow Logic
    # ------------------------------------------------------------------
    def _scheduleScrollToBottom(self):
        if self._followBottom and isQtValid(self._scrollTimer) and not self._scrollTimer.isActive():
            self._scrollTimer.start()

    def isFollowingBottom(self) -> bool:
        return self._followBottom

    def scrollToBottom(self, force: bool = True):
        if not isQtValid(self) or not isQtValid(self.scrollArea):
            return
        if force:
            self._followBottom = True
            if isQtValid(self.bottomJumpBar):
                self.bottomJumpBar.setVisible(False)
        if not self._followBottom:
            return
        bar = self.scrollArea.verticalScrollBar()
        self._programmaticScroll = True
        try:
            bar.setValue(bar.maximum())
        finally:
            self._programmaticScroll = False

    def _onScrollValueChanged(self, value: int):
        if self._programmaticScroll:
            return
        bar = self.scrollArea.verticalScrollBar()
        maximum = bar.maximum()
        if maximum <= 0 or value >= maximum - self._bottomThreshold:
            self._followBottom = True
            self.bottomJumpBar.setVisible(False)
        else:
            self._followBottom = False
            self.bottomJumpBar.setVisible(True)

    def _onScrollRangeChanged(self, _min: int, _max: int):
        if self._followBottom:
            self.scrollToBottom(force=False)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _insertStreamWidget(self, widget: QWidget):
        self._streamWidgets.append(widget)
        # Keep trailing stretch at end
        self.streamLayout.insertWidget(self.streamLayout.count() - 1, widget)

    def _updateEmptyVisibility(self):
        has_items = bool(self._streamWidgets)
        self.contentStack.setCurrentIndex(1 if has_items else 0)
        self.clearButton.setEnabled(has_items)

    def _onInputSend(self, text: str):
        self.sendMessage(text)

    def _onSuggestionSelected(self, item: SuggestionItem):
        self.suggestionSelected.emit(item)
        if self._autoSendSuggestion:
            self.sendMessage(item.effective_prompt)
        else:
            self.chatInput.setText(item.effective_prompt)
            self.chatInput.focusInput()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Escape and self._state == AssistantState.STREAMING:
            event.accept()
            self.requestStop()
            return
        super().keyPressEvent(event)

    def _applyTokens(self):
        if not isQtValid(self):
            return
        spacing = int(designMetric("spacing", self, 8))
        font_size = int(designMetric("inputFontSize", self, 13))
        btn_size = max(24, int(designMetric("controlHeight", self, 32)) - 4)

        self.headerLayout.setContentsMargins(max(10, spacing + 4), max(6, spacing), max(10, spacing + 4), max(6, spacing))
        self.headerLayout.setSpacing(spacing)
        self.streamLayout.setContentsMargins(max(8, spacing + 2), max(8, spacing + 2), max(8, spacing + 2), max(8, spacing + 2))
        self.streamLayout.setSpacing(max(6, spacing + 2))
        self.footerLayout.setContentsMargins(max(8, spacing + 2), max(6, spacing), max(8, spacing + 2), max(8, spacing + 2))
        self.titleLabel.setFont(getFont(font_size + 1, QFont.DemiBold))
        self.clearButton.setFixedSize(btn_size, btn_size)

        base = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        subtle = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))

        self.setStyleSheet(
            f"AssistantPanel {{ background-color: {base}; border: 1px solid {border}; }}"
            f"AssistantPanel QWidget#assistantHeader {{"
            f" background-color: {surface}; border-bottom: 1px solid {subtle};"
            f"}}"
            f"AssistantPanel QWidget#assistantFooter {{"
            f" background-color: {surface}; border-top: 1px solid {subtle};"
            f"}}"
            f"AssistantPanel QScrollArea#assistantScrollArea,"
            f"AssistantPanel QWidget#assistantStreamContainer,"
            f"AssistantPanel QStackedWidget#assistantContentStack {{"
            f" background: transparent; border: none;"
            f"}}"
            f"AssistantPanel QLabel#assistantTitle {{ color: {fg}; background: transparent; }}"
        )
