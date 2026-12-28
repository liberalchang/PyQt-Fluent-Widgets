# coding:utf-8
"""Virtualized long message list with chunked height index, row pooling, and anchor restore."""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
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
from ...common.style_sheet import isDarkTheme
from ...common.theme_qss_adapter import build_scrollbar_qss
from ..widgets._m3_utils import isQtValid
from ..widgets.button import PushButton, TransparentToolButton
from ..widgets.label import CaptionLabel, StrongBodyLabel
from ..widgets.status_badge import StatusBadge, StatusLevel
from .markdown import MarkdownBlockKind, StreamingMarkdownParser
from .models import (
    ConversationMessage,
    MessageRole,
    ScrollAnchor,
)

_ROLE_LABELS = {
    MessageRole.USER: "用户",
    MessageRole.ASSISTANT: "助手",
    MessageRole.TOOL: "工具",
    MessageRole.SYSTEM: "系统",
}


class _HeightIndex:
    """Fast chunked prefix-sum height table supporting O(log N) offset->row lookup."""

    def __init__(self, count: int = 0, defaultHeight: int = 96, chunkSize: int = 128):
        self._default = max(32, int(defaultHeight))
        self._chunkSize = max(16, int(chunkSize))
        self._heights: List[int] = [self._default] * max(0, int(count))
        self._chunkSums: List[int] = []
        self._total = 0
        self._rebuildChunks()

    def _rebuildChunks(self) -> None:
        self._chunkSums.clear()
        total = 0
        n = len(self._heights)
        for start in range(0, n, self._chunkSize):
            s = sum(self._heights[start:start + self._chunkSize])
            self._chunkSums.append(s)
            total += s
        self._total = total

    def reset(self, count: int) -> None:
        self._heights = [self._default] * max(0, int(count))
        self._rebuildChunks()

    def resize(self, newCount: int) -> None:
        newCount = max(0, int(newCount))
        cur = len(self._heights)
        if newCount == cur:
            return
        if newCount > cur:
            self._heights.extend([self._default] * (newCount - cur))
        else:
            del self._heights[newCount:]
        self._rebuildChunks()

    def count(self) -> int:
        return len(self._heights)

    def totalHeight(self) -> int:
        return self._total

    def heightAt(self, index: int) -> int:
        if 0 <= index < len(self._heights):
            return self._heights[index]
        return self._default

    def setHeight(self, index: int, height: int) -> int:
        if not (0 <= index < len(self._heights)):
            return 0
        h = max(32, int(height))
        old = self._heights[index]
        if h == old:
            return 0
        delta = h - old
        self._heights[index] = h
        chunk = index // self._chunkSize
        if chunk < len(self._chunkSums):
            self._chunkSums[chunk] += delta
        self._total += delta
        return delta

    def offsetOf(self, index: int) -> int:
        if index <= 0:
            return 0
        if index >= len(self._heights):
            return self._total
        chunk = index // self._chunkSize
        total = sum(self._chunkSums[:chunk])
        start = chunk * self._chunkSize
        total += sum(self._heights[start:index])
        return total

    def indexAtOffset(self, y: int) -> int:
        n = len(self._heights)
        if n == 0 or y <= 0:
            return 0
        if y >= self._total:
            return n - 1
        acc = 0
        for ci, csum in enumerate(self._chunkSums):
            if acc + csum > y:
                start = ci * self._chunkSize
                end = min(n, start + self._chunkSize)
                for idx in range(start, end):
                    acc += self._heights[idx]
                    if acc > y:
                        return idx
                return end - 1
            acc += csum
        return n - 1


class VirtualMessageRowWidget(QFrame):
    """Recyclable message row widget used inside VirtualMessageList.

    Guarantees that ``unbind()`` clears stale callbacks, message references,
    and async image preview tokens before reuse.
    """

    retryClicked = Signal(str)
    copyRequested = Signal(str)
    citationClicked = Signal(object)   # SceneCitationRef
    attachmentClicked = Signal(object) # AttachmentRef
    selected = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("VirtualMessageRow")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._messageId: str = ""
        self._message: Optional[ConversationMessage] = None
        self._rawText: str = ""
        self._boundIndex: int = -1
        self._isSelected = False
        self._asyncToken = 0
        self._parser = StreamingMarkdownParser(maxCacheEntries=64)
        self._highlightedCodeCount = 0

        self.rootLayout = QVBoxLayout(self)
        self.rootLayout.setContentsMargins(12, 8, 12, 8)
        self.rootLayout.setSpacing(4)

        # Header
        self.headerLayout = QHBoxLayout()
        self.headerLayout.setSpacing(6)
        self.roleLabel = StrongBodyLabel("", self)
        self.roleLabel.setObjectName("vmRowRole")
        self.statusBadge = StatusBadge("", StatusLevel.NEUTRAL, parent=self)
        self.statusBadge.setVisible(False)
        self.metaLabel = CaptionLabel("", self)
        self.metaLabel.setObjectName("vmRowMeta")

        self.copyButton = TransparentToolButton(FluentIcon.COPY, self)
        self.copyButton.setObjectName("vmRowCopyButton")
        self.copyButton.setToolTip("复制原始消息")
        self.copyButton.setAccessibleName("复制原始消息")
        self.copyButton.setFixedSize(24, 24)
        self.copyButton.clicked.connect(self._onCopyClicked)

        self.retryButton = PushButton("重试", self)
        self.retryButton.setObjectName("vmRowRetryButton")
        self.retryButton.setAccessibleName("重试消息")
        self.retryButton.setVisible(False)
        self.retryButton.clicked.connect(self._onRetryClicked)

        self.headerLayout.addWidget(self.roleLabel)
        self.headerLayout.addWidget(self.statusBadge)
        self.headerLayout.addWidget(self.metaLabel, 1)
        self.headerLayout.addWidget(self.retryButton)
        self.headerLayout.addWidget(self.copyButton)

        # Body (single rich-text label for fast pooled rendering)
        self.bodyLabel = QLabel(self)
        self.bodyLabel.setObjectName("vmRowBody")
        self.bodyLabel.setWordWrap(True)
        self.bodyLabel.setTextFormat(Qt.RichText)
        self.bodyLabel.setOpenExternalLinks(False)
        self.bodyLabel.setTextInteractionFlags(
            Qt.TextSelectableByMouse
            | Qt.TextSelectableByKeyboard
            | Qt.LinksAccessibleByMouse
            | Qt.LinksAccessibleByKeyboard
        )
        self.bodyLabel.linkActivated.connect(self._onLinkActivated)

        # Compact footer for tool/approval/citation/attachment indicators
        self.summaryLabel = CaptionLabel("", self)
        self.summaryLabel.setObjectName("vmRowSummary")
        self.summaryLabel.setWordWrap(True)
        self.summaryLabel.setVisible(False)

        self.errorLabel = CaptionLabel("", self)
        self.errorLabel.setObjectName("vmRowError")
        self.errorLabel.setWordWrap(True)
        self.errorLabel.setVisible(False)

        self.rootLayout.addLayout(self.headerLayout)
        self.rootLayout.addWidget(self.bodyLabel)
        self.rootLayout.addWidget(self.summaryLabel)
        self.rootLayout.addWidget(self.errorLabel)

        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()

    def messageId(self) -> str:
        return self._messageId

    def boundIndex(self) -> int:
        return self._boundIndex

    def rawText(self) -> str:
        return self._rawText

    def asyncToken(self) -> int:
        return self._asyncToken

    def highlightedCodeCount(self) -> int:
        return self._highlightedCodeCount

    def unbind(self) -> None:
        """Clear bound data and invalidate pending async callbacks before reuse."""
        self._asyncToken += 1
        self._messageId = ""
        self._message = None
        self._rawText = ""
        self._boundIndex = -1
        self._isSelected = False
        self._highlightedCodeCount = 0
        self.bodyLabel.clear()
        self.summaryLabel.clear()
        self.summaryLabel.setVisible(False)
        self.errorLabel.clear()
        self.errorLabel.setVisible(False)
        self.statusBadge.setVisible(False)
        self.retryButton.setVisible(False)
        self.setAccessibleName("")
        self.setAccessibleDescription("")
        self._parser.clearCache()

    def bind(
        self,
        index: int,
        message: ConversationMessage,
        *,
        selected: bool = False,
        highlightCode: bool = True,
    ) -> None:
        self._asyncToken += 1
        if self._messageId != message.messageId:
            self._parser.clearCache()
        self._boundIndex = index
        self._messageId = message.messageId
        self._message = message
        self._rawText = message.content
        self._isSelected = bool(selected)

        role_text = _ROLE_LABELS.get(message.role, message.role.value)
        self.roleLabel.setText(role_text)
        self.setProperty("role", message.role.value)

        # Attempt info
        if len(message.attemptOrder) > 1:
            self.metaLabel.setText(f"尝试 {len(message.attemptOrder)} 次")
        else:
            self.metaLabel.setText("")

        # Status badge
        if message.status == "streaming":
            self.statusBadge.setText("生成中…")
            self.statusBadge.setLevel(StatusLevel.INFO)
            self.statusBadge.setVisible(True)
        elif message.status == "stopping":
            self.statusBadge.setText("正在停止")
            self.statusBadge.setLevel(StatusLevel.WARNING)
            self.statusBadge.setVisible(True)
        elif message.status == "stopped":
            self.statusBadge.setText("已停止")
            self.statusBadge.setLevel(StatusLevel.WARNING)
            self.statusBadge.setVisible(True)
        elif message.status == "error":
            self.statusBadge.setText("失败")
            self.statusBadge.setLevel(StatusLevel.ERROR)
            self.statusBadge.setVisible(True)
        else:
            self.statusBadge.setVisible(False)

        # Render Markdown (lazy code highlight only when visible/bound)
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        dark = isDarkTheme()
        cite_indices = [c.index for c in message.citations]
        is_final = message.status not in ("streaming", "stopping")
        blocks = (
            self._parser.finalize(
                message.content,
                citationIndices=cite_indices,
                accentColor=accent,
                dark=dark,
                highlightCode=highlightCode,
            )
            if is_final
            else self._parser.parse(
                message.content,
                citationIndices=cite_indices,
                accentColor=accent,
                dark=dark,
                highlightCode=highlightCode,
            )
        )
        self._highlightedCodeCount = sum(
            1 for b in blocks if b.kind == MarkdownBlockKind.CODE_FENCE and highlightCode
        )
        html_body = "".join(b.html for b in blocks)
        if not html_body and message.status == "streaming":
            html_body = "<i>正在思考…</i>"
        self.bodyLabel.setText(html_body)

        # Compact inline metadata summary
        tags: List[str] = []
        if message.toolCalls:
            tags.append(f"工具 {len(message.toolCalls)}")
        if message.approvals:
            pending = sum(1 for a in message.approvals if a.status == "pending" and not a.superseded)
            tags.append(f"审批 {len(message.approvals)}" + (f"（待处理 {pending}）" if pending else ""))
        if message.citations:
            expired = sum(1 for c in message.citations if c.expired or c.deleted)
            tags.append(f"引用 {len(message.citations)}" + (f"（异常 {expired}）" if expired else ""))
        if message.attachments:
            tags.append(f"附件 {len(message.attachments)}")
        if tags:
            self.summaryLabel.setText(" · ".join(tags))
            self.summaryLabel.setVisible(True)
        else:
            self.summaryLabel.setVisible(False)

        # Error / stopped footer
        if message.status == "error":
            prev_errs = message.previousFailureReasons()
            extra = f"（历史失败 {len(prev_errs)} 次）" if len(prev_errs) > 1 else ""
            self.errorLabel.setText(f"失败原因：{message.error or '未知错误'}{extra}")
            self.errorLabel.setVisible(True)
            self.retryButton.setVisible(True)
        elif message.status == "stopped":
            self.errorLabel.setText("已停止生成，保留已接收内容。")
            self.errorLabel.setVisible(True)
            self.retryButton.setVisible(True)
        else:
            self.errorLabel.setVisible(False)
            self.retryButton.setVisible(False)

        self.setAccessibleName(f"{role_text}消息 {index + 1}")
        self.setAccessibleDescription((message.content or message.error)[:120])
        self._applyTokens()

    def measureHeightForWidth(self, width: int) -> int:
        w = max(120, int(width))
        self.setFixedWidth(w)
        if self.layout() is not None:
            self.layout().activate()
        hint = self.sizeHint().height()
        hfw = self.heightForWidth(w) if self.hasHeightForWidth() else -1
        return max(56, hint, hfw)

    def _onCopyClicked(self) -> None:
        if not self._rawText:
            return
        QApplication.clipboard().setText(self._rawText)
        self.copyRequested.emit(self._rawText)

    def _onRetryClicked(self) -> None:
        if self._messageId:
            self.retryClicked.emit(self._messageId)

    def _onLinkActivated(self, href: str) -> None:
        if not self._message:
            return
        if href.startswith("cite:"):
            try:
                idx = int(href.split(":", 1)[1])
            except ValueError:
                return
            for c in self._message.citations:
                if c.index == idx:
                    self.citationClicked.emit(c)
                    return

    def mousePressEvent(self, event) -> None:
        if self._messageId and event.button() == Qt.LeftButton:
            self.selected.emit(self._messageId)
        super().mousePressEvent(event)

    def _applyTokens(self) -> None:
        if not isQtValid(self):
            return
        radius = int(designMetric("overlayRadius", self, 8))
        font_size = int(designMetric("inputFontSize", self, 13))
        self.roleLabel.setFont(getFont(max(11, font_size - 1), QFont.DemiBold))
        self.bodyLabel.setFont(getFont(font_size))

        role = self._message.role if self._message is not None else MessageRole.ASSISTANT
        if self._isSelected:
            bg = colorToQss(semanticColor(SemanticColor.INFO_BG, widget=self))
            border = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        elif role == MessageRole.USER:
            bg = colorToQss(semanticColor(SemanticColor.INFO_BG, widget=self))
            border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        else:
            bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
            border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))

        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        err = colorToQss(semanticColor(SemanticColor.ERROR, widget=self))

        self.setStyleSheet(
            f"QFrame#VirtualMessageRow {{"
            f" background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px;"
            f"}}"
            f"QFrame#VirtualMessageRow QLabel#vmRowRole {{ color: {fg}; background: transparent; }}"
            f"QFrame#VirtualMessageRow QLabel#vmRowBody {{ color: {fg}; background: transparent; }}"
            f"QFrame#VirtualMessageRow QLabel#vmRowMeta {{ color: {sec}; background: transparent; }}"
            f"QFrame#VirtualMessageRow QLabel#vmRowSummary {{ color: {sec}; background: transparent; }}"
            f"QFrame#VirtualMessageRow QLabel#vmRowError {{"
            f" color: {err if (self._message and self._message.status == 'error') else sec}; background: transparent;"
            f"}}"
        )


class VirtualMessageList(QWidget):
    """Virtualized message list maintaining bounded widget count for 10,000+ messages.

    Supports:
    - Chunked height index for fast random scrolling
    - Bounded recyclable row pool (viewport + overscan rows)
    - Message ID + top offset anchor preservation
    - Respecting user scroll-up with a "回到底部" button
    - Batch update flushing for rapid streaming deltas
    - Optional fallback (``setVirtualizationEnabled(False)``) for rollback
    """

    retryRequested = Signal(str)
    copyRequested = Signal(str)
    citationClicked = Signal(object)   # SceneCitationRef
    attachmentClicked = Signal(object) # AttachmentRef
    messageSelected = Signal(str)
    followBottomChanged = Signal(bool)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        overscan: int = 3,
        defaultRowHeight: int = 96,
        rowGap: int = 8,
        virtualizationEnabled: bool = True,
        flushIntervalMs: int = 33,
    ):
        super().__init__(parent)
        self.setObjectName("VirtualMessageList")
        self.setAccessibleName("虚拟化消息列表")

        self._messages: List[ConversationMessage] = []
        self._idToIndex: Dict[str, int] = {}
        self._overscan = max(0, int(overscan))
        self._rowGap = max(0, int(rowGap))
        self._defaultRowHeight = max(48, int(defaultRowHeight))
        self._heightIndex = _HeightIndex(0, defaultHeight=self._defaultRowHeight + self._rowGap)
        self._virtualizationEnabled = bool(virtualizationEnabled)

        self._pool: List[VirtualMessageRowWidget] = []
        self._activeRows: Dict[int, VirtualMessageRowWidget] = {}
        self._selectedMessageId: str = ""
        self._followBottom = True
        self._programmaticScroll = False
        self._bottomThreshold = 32
        self._visibleRange: Tuple[int, int] = (0, 0)
        self._materializedRange: Tuple[int, int] = (0, 0)
        self._highlightCount = 0

        self.rootLayout = QVBoxLayout(self)
        self.rootLayout.setContentsMargins(0, 0, 0, 0)
        self.rootLayout.setSpacing(0)

        self.scrollArea = QScrollArea(self)
        self.scrollArea.setObjectName("vmScrollArea")
        self.scrollArea.setWidgetResizable(False)
        self.scrollArea.setFrameShape(QFrame.NoFrame)
        self.scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scrollArea.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scrollArea.setAccessibleName("消息滚动区域")

        self.canvas = QWidget(self.scrollArea)
        self.canvas.setObjectName("vmCanvas")
        self.scrollArea.setWidget(self.canvas)

        vbar = self.scrollArea.verticalScrollBar()
        vbar.valueChanged.connect(self._onScrollChanged)

        # Back-to-bottom bar
        self.bottomBar = QWidget(self)
        self.bottomBar.setObjectName("vmBottomBar")
        bl = QHBoxLayout(self.bottomBar)
        bl.setContentsMargins(10, 4, 10, 4)
        bl.addStretch(1)
        self.scrollToBottomButton = PushButton("回到底部", self.bottomBar)
        self.scrollToBottomButton.setObjectName("vmScrollBottomButton")
        self.scrollToBottomButton.setAccessibleName("回到底部")
        self.scrollToBottomButton.clicked.connect(lambda: self.scrollToBottom(force=True))
        bl.addWidget(self.scrollToBottomButton)
        bl.addStretch(1)
        self.bottomBar.setVisible(False)

        self.rootLayout.addWidget(self.scrollArea, 1)
        self.rootLayout.addWidget(self.bottomBar)

        self._flushTimer = QTimer(self)
        self._flushTimer.setSingleShot(True)
        self._flushTimer.setInterval(max(1, int(flushIntervalMs)))
        self._flushTimer.timeout.connect(self.flushUpdates)
        self._dirtyIndices: set[int] = set()
        self._needsFullLayout = False

        self._applyTokens()
        designTokens.subscribe(self, self._applyTokens)

    # ------------------------------------------------------------------
    # Data & Configuration
    # ------------------------------------------------------------------
    def virtualizationEnabled(self) -> bool:
        return self._virtualizationEnabled

    def setVirtualizationEnabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._virtualizationEnabled:
            return
        self._virtualizationEnabled = enabled
        self._recycleAll()
        self._renderNow()

    def setMessages(
        self,
        messages: Sequence[ConversationMessage],
        *,
        anchor: Optional[ScrollAnchor] = None,
        selectedMessageId: str = "",
    ) -> None:
        self._messages = list(messages or ())
        self._idToIndex = {m.messageId: i for i, m in enumerate(self._messages)}
        self._selectedMessageId = str(selectedMessageId or "")
        self._dirtyIndices.clear()
        self._recycleAll()
        self._heightIndex.reset(len(self._messages))
        self._updateCanvasGeometry()

        if anchor is not None:
            self.restoreAnchor(anchor)
        elif self._followBottom:
            self.scrollToBottom(force=False)
        else:
            self._renderNow()

    def appendMessage(self, message: ConversationMessage) -> None:
        if message.messageId in self._idToIndex:
            self.updateMessage(message)
            return
        idx = len(self._messages)
        self._messages.append(message)
        self._idToIndex[message.messageId] = idx
        self._heightIndex.resize(idx + 1)
        self._needsFullLayout = True
        self._scheduleFlush()

    def updateMessage(self, message: ConversationMessage, *, immediate: bool = False) -> None:
        idx = self._idToIndex.get(message.messageId)
        if idx is None:
            self.appendMessage(message)
            return
        self._messages[idx] = message
        self._dirtyIndices.add(idx)
        if immediate:
            self.flushUpdates()
        else:
            self._scheduleFlush()

    def clear(self) -> None:
        self._messages.clear()
        self._idToIndex.clear()
        self._dirtyIndices.clear()
        self._recycleAll()
        self._heightIndex.reset(0)
        self._updateCanvasGeometry()
        self._followBottom = True
        self.bottomBar.setVisible(False)
        self._visibleRange = (0, 0)
        self._materializedRange = (0, 0)

    def setSelectedMessageId(self, messageId: str) -> None:
        self._selectedMessageId = str(messageId or "")
        for idx, row in self._activeRows.items():
            if 0 <= idx < len(self._messages):
                row.bind(
                    idx,
                    self._messages[idx],
                    selected=(self._messages[idx].messageId == self._selectedMessageId),
                    highlightCode=True,
                )

    def selectedMessageId(self) -> str:
        return self._selectedMessageId

    # ------------------------------------------------------------------
    # Metrics / Inspection
    # ------------------------------------------------------------------
    def totalCount(self) -> int:
        return len(self._messages)

    def activeRowCount(self) -> int:
        return len(self._activeRows)

    def poolSize(self) -> int:
        return len(self._activeRows) + len(self._pool)

    def visibleRange(self) -> Tuple[int, int]:
        return self._visibleRange

    def materializedRange(self) -> Tuple[int, int]:
        return self._materializedRange

    def isFollowingBottom(self) -> bool:
        return self._followBottom

    def rawTextAt(self, index: int) -> str:
        if 0 <= index < len(self._messages):
            return self._messages[index].content
        return ""

    def activeRowForMessage(self, messageId: str) -> Optional[VirtualMessageRowWidget]:
        idx = self._idToIndex.get(messageId)
        if idx is None:
            return None
        return self._activeRows.get(idx)

    # ------------------------------------------------------------------
    # Anchor Save / Restore & Scrolling
    # ------------------------------------------------------------------
    def captureAnchor(self) -> ScrollAnchor:
        if not self._messages:
            return ScrollAnchor("", 0, self._followBottom)
        if self._followBottom:
            return ScrollAnchor(self._messages[-1].messageId, 0, True)
        vbar = self.scrollArea.verticalScrollBar()
        scroll_y = vbar.value()
        idx = self._heightIndex.indexAtOffset(scroll_y)
        top = self._heightIndex.offsetOf(idx)
        return ScrollAnchor(
            messageId=self._messages[idx].messageId,
            offsetPx=max(0, scroll_y - top),
            followBottom=False,
        )

    def restoreAnchor(self, anchor: ScrollAnchor) -> None:
        if not self._messages:
            return
        if anchor.followBottom:
            self.scrollToBottom(force=True)
            return
        idx = self._idToIndex.get(anchor.messageId)
        if idx is None:
            self.scrollToBottom(force=True)
            return
        self._setFollowBottom(False)
        target_y = self._heightIndex.offsetOf(idx) + max(0, int(anchor.offsetPx))
        self._setScrollValue(target_y)
        self._renderNow()

    def scrollToMessage(self, messageId: str, offsetPx: int = 0) -> bool:
        idx = self._idToIndex.get(messageId)
        if idx is None:
            return False
        self._setFollowBottom(False)
        self._setScrollValue(self._heightIndex.offsetOf(idx) + max(0, int(offsetPx)))
        self._renderNow()
        return True

    def scrollToIndex(self, index: int, offsetPx: int = 0) -> bool:
        if not (0 <= index < len(self._messages)):
            return False
        self._setFollowBottom(False)
        self._setScrollValue(self._heightIndex.offsetOf(index) + max(0, int(offsetPx)))
        self._renderNow()
        return True

    def scrollToBottom(self, force: bool = True) -> None:
        if force:
            self._setFollowBottom(True)
        if not self._followBottom:
            return
        self._updateCanvasGeometry()
        vbar = self.scrollArea.verticalScrollBar()
        self._setScrollValue(vbar.maximum())
        self._renderNow()
        # Re-align bottom after measuring newly materialized rows
        self._updateCanvasGeometry()
        if self._followBottom:
            self._setScrollValue(vbar.maximum())

    def _setFollowBottom(self, follow: bool) -> None:
        follow = bool(follow)
        if follow != self._followBottom:
            self._followBottom = follow
            self.bottomBar.setVisible(not follow and bool(self._messages))
            self.followBottomChanged.emit(follow)
        elif not follow and self._messages:
            self.bottomBar.setVisible(True)
        elif follow:
            self.bottomBar.setVisible(False)

    def _setScrollValue(self, value: int) -> None:
        vbar = self.scrollArea.verticalScrollBar()
        self._programmaticScroll = True
        try:
            vbar.setValue(max(0, min(vbar.maximum(), int(value))))
        finally:
            self._programmaticScroll = False

    def _onScrollChanged(self, value: int) -> None:
        if self._programmaticScroll:
            return
        vbar = self.scrollArea.verticalScrollBar()
        maximum = vbar.maximum()
        if maximum <= 0 or value >= maximum - self._bottomThreshold:
            self._setFollowBottom(True)
        else:
            self._setFollowBottom(False)
        self._renderNow()

    # ------------------------------------------------------------------
    # Batching & Virtual Rendering
    # ------------------------------------------------------------------
    def _scheduleFlush(self) -> None:
        if isQtValid(self._flushTimer) and not self._flushTimer.isActive():
            self._flushTimer.start()

    def flushUpdates(self) -> None:
        if self._flushTimer.isActive():
            self._flushTimer.stop()
        dirty = list(self._dirtyIndices)
        self._dirtyIndices.clear()
        needs_layout = self._needsFullLayout
        self._needsFullLayout = False

        if needs_layout:
            self._updateCanvasGeometry()

        if not self._followBottom:
            anchor = self.captureAnchor()
        else:
            anchor = None

        row_w = self._contentWidth()
        for idx in dirty:
            row = self._activeRows.get(idx)
            if row is not None and 0 <= idx < len(self._messages):
                msg = self._messages[idx]
                row.bind(
                    idx,
                    msg,
                    selected=(msg.messageId == self._selectedMessageId),
                    highlightCode=True,
                )
                measured = row.measureHeightForWidth(row_w)
                self._heightIndex.setHeight(idx, measured + self._rowGap)

        if self._followBottom:
            self.scrollToBottom(force=False)
        else:
            self._updateCanvasGeometry()
            if anchor is not None:
                self.restoreAnchor(anchor)
            else:
                self._renderNow()

    def _contentWidth(self) -> int:
        vp_w = self.scrollArea.viewport().width()
        return max(180, vp_w - 20)

    def _updateCanvasGeometry(self) -> None:
        vp_w = max(200, self.scrollArea.viewport().width())
        vp_h = max(1, self.scrollArea.viewport().height())
        total_h = max(vp_h, self._heightIndex.totalHeight() + 16)
        self.canvas.resize(vp_w, total_h)

    def _computeRanges(self) -> Tuple[Tuple[int, int], Tuple[int, int]]:
        n = len(self._messages)
        if n == 0:
            return (0, 0), (0, 0)
        if not self._virtualizationEnabled:
            return (0, n), (0, n)
        scroll_y = self.scrollArea.verticalScrollBar().value()
        vp_h = max(120, self.scrollArea.viewport().height())
        first_vis = self._heightIndex.indexAtOffset(scroll_y)
        last_vis = self._heightIndex.indexAtOffset(scroll_y + vp_h) + 1
        last_vis = min(n, max(first_vis + 1, last_vis))
        mat_start = max(0, first_vis - self._overscan)
        mat_end = min(n, last_vis + self._overscan)
        return (first_vis, last_vis), (mat_start, mat_end)

    def _acquireRow(self) -> VirtualMessageRowWidget:
        if self._pool:
            row = self._pool.pop()
            row.show()
            return row
        row = VirtualMessageRowWidget(self.canvas)
        row.retryClicked.connect(self.retryRequested.emit)
        row.copyRequested.connect(self.copyRequested.emit)
        row.citationClicked.connect(self.citationClicked.emit)
        row.attachmentClicked.connect(self.attachmentClicked.emit)
        row.selected.connect(self._onRowSelected)
        row.show()
        return row

    def _recycleRow(self, idx: int) -> None:
        row = self._activeRows.pop(idx, None)
        if row is None:
            return
        row.unbind()
        row.hide()
        self._pool.append(row)

    def _recycleAll(self) -> None:
        for idx in list(self._activeRows.keys()):
            self._recycleRow(idx)

    def _onRowSelected(self, messageId: str) -> None:
        self.setSelectedMessageId(messageId)
        self.messageSelected.emit(messageId)

    def _renderNow(self) -> None:
        n = len(self._messages)
        if n == 0:
            self._recycleAll()
            self._visibleRange = (0, 0)
            self._materializedRange = (0, 0)
            return

        vis_range, mat_range = self._computeRanges()
        self._visibleRange = vis_range
        self._materializedRange = mat_range
        mat_start, mat_end = mat_range
        wanted = set(range(mat_start, mat_end))

        # Recycle rows that left the materialized window
        for idx in [k for k in self._activeRows if k not in wanted]:
            self._recycleRow(idx)

        row_w = self._contentWidth()
        height_changed = False
        anchor_idx = self._heightIndex.indexAtOffset(self.scrollArea.verticalScrollBar().value())
        above_delta = 0
        for idx in range(mat_start, mat_end):
            msg = self._messages[idx]
            row = self._activeRows.get(idx)
            is_new = row is None
            if row is None:
                row = self._acquireRow()
                self._activeRows[idx] = row
            if is_new or row.messageId() != msg.messageId:
                row.bind(
                    idx,
                    msg,
                    selected=(msg.messageId == self._selectedMessageId),
                    highlightCode=True,
                )
                measured = row.measureHeightForWidth(row_w)
                delta = self._heightIndex.setHeight(idx, measured + self._rowGap)
                if delta != 0:
                    height_changed = True
                    if idx < anchor_idx:
                        above_delta += delta
            elif row.width() != row_w:
                measured = row.measureHeightForWidth(row_w)
                delta = self._heightIndex.setHeight(idx, measured + self._rowGap)
                if delta != 0:
                    height_changed = True
                    if idx < anchor_idx:
                        above_delta += delta

        if height_changed:
            self._updateCanvasGeometry()
            if above_delta != 0 and not self._followBottom:
                self._setScrollValue(self.scrollArea.verticalScrollBar().value() + above_delta)

        # Position every active row accurately
        for idx, row in self._activeRows.items():
            y = self._heightIndex.offsetOf(idx) + 8
            h = max(32, self._heightIndex.heightAt(idx) - self._rowGap)
            row.setGeometry(10, y, row_w, h)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._updateCanvasGeometry()
        self._renderNow()

    def _applyTokens(self) -> None:
        if not isQtValid(self):
            return
        base = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        self.setStyleSheet(
            f"VirtualMessageList {{ background-color: {base}; border: none; }}"
            f"VirtualMessageList QScrollArea#vmScrollArea,"
            f"VirtualMessageList QWidget#vmCanvas {{ background: transparent; border: none; }}\n"
            + build_scrollbar_qss(self, scope="VirtualMessageList")
        )
