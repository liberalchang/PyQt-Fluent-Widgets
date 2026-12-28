# coding:utf-8
"""Fluent AI assistant cards: SuggestionCard, ToolCallCard, ApprovalCard, CitationView."""
from dataclasses import dataclass, field
from enum import Enum
import json
from typing import Any, List, Optional, Sequence, Union

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QKeyEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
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
from ...common.icon import FluentIcon, FluentIconBase
from ...common.theme_qss_adapter import build_scrollbar_qss
from ._m3_utils import drawFocusRing, isQtValid, paintIcon
from .button import PrimaryPushButton, PushButton, TransparentToolButton
from .diff_view import DiffView
from .label import BodyLabel, CaptionLabel, StrongBodyLabel
from .status_badge import StatusBadge, StatusLevel
from .tag import Tag, TagVariant
from .tool_tip import ToolTipFilter, ToolTipPosition


# ======================================================================
# 1. SuggestionCard & SuggestionCardGroup
# ======================================================================

class SuggestionLayout(Enum):
    """Arrangement mode for SuggestionCardGroup."""

    LIST = "list"
    GRID = "grid"


@dataclass
class SuggestionItem:
    """Data payload for a SuggestionCard."""

    title: str
    description: str = ""
    prompt: str = ""
    icon: Optional[Union[str, QIcon, FluentIconBase]] = None
    tags: Sequence[str] = field(default_factory=tuple)
    id: str = ""
    enabled: bool = True
    data: Any = None

    @property
    def effective_prompt(self) -> str:
        return self.prompt if self.prompt else self.title


class SuggestionCard(QFrame):
    """Clickable, keyboard-operable suggestion prompt card."""

    clicked = Signal(object)  # SuggestionItem
    promptSelected = Signal(str)

    def __init__(
        self,
        item_or_title: Union[SuggestionItem, str],
        description: str = "",
        parent: Optional[QWidget] = None,
        *,
        icon: Optional[Union[str, QIcon, FluentIconBase]] = None,
        tags: Sequence[str] = (),
        prompt: str = "",
        enabled: bool = True,
    ):
        super().__init__(parent)
        self.setObjectName("SuggestionCard")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)

        if isinstance(item_or_title, SuggestionItem):
            self._item = item_or_title
        else:
            self._item = SuggestionItem(
                title=str(item_or_title),
                description=description,
                prompt=prompt,
                icon=icon,
                tags=tuple(tags),
                enabled=enabled,
            )

        self._hovered = False
        self._pressed = False
        self._focused = False
        self._tagWidgets: List[Tag] = []

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(12, 10, 12, 10)
        self.hBoxLayout.setSpacing(10)

        self.iconHolder = QWidget(self)
        self.iconHolder.setFixedSize(22, 22)
        self.iconHolder.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.iconHolder.setVisible(self._item.icon is not None)

        self.bodyLayout = QVBoxLayout()
        self.bodyLayout.setContentsMargins(0, 0, 0, 0)
        self.bodyLayout.setSpacing(3)

        self.titleLabel = StrongBodyLabel(self._item.title, self)
        self.titleLabel.setObjectName("suggestionTitle")
        self.titleLabel.setWordWrap(True)

        self.descLabel = CaptionLabel(self._item.description, self)
        self.descLabel.setObjectName("suggestionDescription")
        self.descLabel.setWordWrap(True)
        self.descLabel.setVisible(bool(self._item.description))

        self.tagsLayout = QHBoxLayout()
        self.tagsLayout.setContentsMargins(0, 2, 0, 0)
        self.tagsLayout.setSpacing(4)
        self._tagsRow = QWidget(self)
        self._tagsRow.setLayout(self.tagsLayout)
        self._tagsRow.setVisible(False)

        self.bodyLayout.addWidget(self.titleLabel)
        self.bodyLayout.addWidget(self.descLabel)
        self.bodyLayout.addWidget(self._tagsRow)

        self.hBoxLayout.addWidget(self.iconHolder, 0, Qt.AlignTop)
        self.hBoxLayout.addLayout(self.bodyLayout, 1)

        self._rebuildTags()
        self._updateAccessibleInfo()
        self.setEnabled(bool(self._item.enabled))

        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()

    def item(self) -> SuggestionItem:
        return self._item

    def title(self) -> str:
        return self._item.title

    def description(self) -> str:
        return self._item.description

    def setItem(self, item: SuggestionItem):
        self._item = item
        self.titleLabel.setText(item.title)
        self.descLabel.setText(item.description)
        self.descLabel.setVisible(bool(item.description))
        self.iconHolder.setVisible(item.icon is not None)
        self._rebuildTags()
        self._updateAccessibleInfo()
        self.setEnabled(bool(item.enabled))
        self.update()

    def trigger(self):
        if not self.isEnabled():
            return
        self.clicked.emit(self._item)
        self.promptSelected.emit(self._item.effective_prompt)

    def _rebuildTags(self):
        for w in self._tagWidgets:
            self.tagsLayout.removeWidget(w)
            w.deleteLater()
        self._tagWidgets.clear()
        while self.tagsLayout.count():
            self.tagsLayout.takeAt(0)
        tags = list(self._item.tags or ())
        for t in tags:
            tag = Tag(str(t), variant=TagVariant.NEUTRAL, parent=self._tagsRow)
            tag.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            self._tagWidgets.append(tag)
            self.tagsLayout.addWidget(tag)
        if tags:
            self.tagsLayout.addStretch(1)
        self._tagsRow.setVisible(bool(tags))

    def _updateAccessibleInfo(self):
        self.setAccessibleName(f"建议：{self._item.title}")
        self.setAccessibleDescription(self._item.description or self._item.effective_prompt)
        tip = self._item.description or self._item.effective_prompt
        self.setToolTip(tip)

    def setEnabled(self, enabled: bool):
        super().setEnabled(enabled)
        self.setCursor(Qt.PointingHandCursor if enabled else Qt.ArrowCursor)
        self.setFocusPolicy(Qt.StrongFocus if enabled else Qt.NoFocus)
        if hasattr(self, "titleLabel"):
            self._applyTokens()
        self.update()

    def _applyTokens(self):
        if not isQtValid(self):
            return
        spacing = int(designMetric("spacing", self, 8))
        font_size = int(designMetric("inputFontSize", self, 13))
        icon_size = int(designMetric("iconSize", self, 16))
        pad_x = max(10, spacing + 4)
        pad_y = max(8, spacing)

        self.hBoxLayout.setContentsMargins(pad_x, pad_y, pad_x, pad_y)
        self.hBoxLayout.setSpacing(spacing)
        self.iconHolder.setFixedSize(icon_size + 4, icon_size + 4)
        self.titleLabel.setFont(getFont(font_size, QFont.DemiBold))
        self.descLabel.setFont(getFont(max(10, font_size - 2)))

        fg = colorToQss(
            semanticColor(
                SemanticColor.TEXT_PRIMARY if self.isEnabled() else SemanticColor.TEXT_DISABLED,
                widget=self,
            )
        )
        sec = colorToQss(
            semanticColor(
                SemanticColor.TEXT_SECONDARY if self.isEnabled() else SemanticColor.TEXT_DISABLED,
                widget=self,
            )
        )
        self.titleLabel.setStyleSheet(f"color: {fg}; background: transparent;")
        self.descLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self.update()

    def enterEvent(self, event):
        if self.isEnabled():
            self._hovered = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if self.isEnabled() and event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self.isEnabled() and self._pressed and event.button() == Qt.LeftButton:
            self._pressed = False
            inside = self.rect().contains(event.position().toPoint())
            self.update()
            if inside:
                self.trigger()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if self.isEnabled() and event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            event.accept()
            self.trigger()
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event):
        self._focused = True
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self._focused = False
        self.update()
        super().focusOutEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        radius = float(designMetric("overlayRadius", self, 8))
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)

        if not self.isEnabled():
            bg = semanticColor(SemanticColor.BG_DISABLED, widget=self)
            border = semanticColor(SemanticColor.BORDER_DISABLED, widget=self)
        elif self._pressed:
            bg = semanticColor(SemanticColor.BG_PRESSED, widget=self)
            border = semanticColor(SemanticColor.BORDER_STRONG, widget=self)
        elif self._hovered:
            bg = semanticColor(SemanticColor.BG_HOVER, widget=self)
            border = semanticColor(SemanticColor.ACCENT, widget=self)
        else:
            bg = semanticColor(SemanticColor.BG_SURFACE, widget=self)
            border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)

        if self._item.icon is not None:
            icon_rect = QRectF(self.iconHolder.geometry()).adjusted(2, 2, -2, -2)
            icon_color = semanticColor(
                SemanticColor.ACCENT if self.isEnabled() else SemanticColor.TEXT_DISABLED,
                widget=self,
            )
            paintIcon(self._item.icon, painter, icon_rect, color=icon_color, enabled=self.isEnabled())

        if self._focused and self.isEnabled():
            drawFocusRing(painter, rect, radius, self)


class SuggestionCardGroup(QWidget):
    """Container arranging SuggestionCard widgets in list or grid mode."""

    suggestionSelected = Signal(object)  # SuggestionItem

    def __init__(
        self,
        items: Sequence[SuggestionItem] = (),
        parent: Optional[QWidget] = None,
        *,
        layoutMode: SuggestionLayout = SuggestionLayout.GRID,
        columns: int = 2,
    ):
        super().__init__(parent)
        self.setObjectName("SuggestionCardGroup")
        self.setAccessibleName("建议卡片组")
        self._layoutMode = layoutMode
        self._columns = max(1, int(columns))
        self._cards: List[SuggestionCard] = []

        self.gridLayout = QGridLayout(self)
        self.gridLayout.setContentsMargins(0, 0, 0, 0)
        self.gridLayout.setSpacing(8)

        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()
        if items:
            self.setItems(items)

    def layoutMode(self) -> SuggestionLayout:
        return self._layoutMode

    def setLayoutMode(self, mode: SuggestionLayout):
        if not isinstance(mode, SuggestionLayout):
            raise TypeError(f"Expected SuggestionLayout, got {type(mode).__name__}")
        if mode == self._layoutMode:
            return
        self._layoutMode = mode
        self._relayout()

    def columns(self) -> int:
        return self._columns

    def setColumns(self, columns: int):
        cols = max(1, int(columns))
        if cols == self._columns:
            return
        self._columns = cols
        self._relayout()

    def cards(self) -> List[SuggestionCard]:
        return list(self._cards)

    def setItems(self, items: Sequence[SuggestionItem]):
        for c in self._cards:
            self.gridLayout.removeWidget(c)
            c.deleteLater()
        self._cards.clear()
        for it in items:
            card = SuggestionCard(it, parent=self)
            card.clicked.connect(self.suggestionSelected.emit)
            self._cards.append(card)
        self._relayout()

    def addSuggestion(self, item: SuggestionItem) -> SuggestionCard:
        card = SuggestionCard(item, parent=self)
        card.clicked.connect(self.suggestionSelected.emit)
        self._cards.append(card)
        self._relayout()
        return card

    def _relayout(self):
        while self.gridLayout.count():
            self.gridLayout.takeAt(0)
        cols = 1 if self._layoutMode == SuggestionLayout.LIST else self._columns
        for idx, card in enumerate(self._cards):
            row = idx // cols
            col = idx % cols
            self.gridLayout.addWidget(card, row, col)
        total_cols = max(self.gridLayout.columnCount(), self._columns, cols)
        for c in range(total_cols):
            self.gridLayout.setColumnStretch(c, 1 if c < cols else 0)

    def _applyTokens(self):
        if not isQtValid(self):
            return
        spacing = int(designMetric("spacing", self, 8))
        self.gridLayout.setSpacing(spacing)


# ======================================================================
# 2. ToolCallCard
# ======================================================================

class ToolCallStatus(Enum):
    """Lifecycle status of a tool invocation."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


_TOOL_STATUS_META = {
    ToolCallStatus.PENDING: ("等待中", StatusLevel.NEUTRAL),
    ToolCallStatus.RUNNING: ("运行中", StatusLevel.INFO),
    ToolCallStatus.SUCCEEDED: ("成功", StatusLevel.SUCCESS),
    ToolCallStatus.FAILED: ("失败", StatusLevel.ERROR),
    ToolCallStatus.CANCELLED: ("已取消", StatusLevel.WARNING),
}


def _formatPayload(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False, indent=2)
    except (TypeError, ValueError):
        return str(value)


def _formatDuration(durationMs: Optional[int]) -> str:
    if durationMs is None:
        return ""
    ms = max(0, int(durationMs))
    if ms < 1000:
        return f"{ms} ms"
    return f"{ms / 1000.0:.2f} s"


class ToolCallCard(QFrame):
    """Collapsible tool call card showing status, arguments, output, duration, and errors."""

    expandedChanged = Signal(bool)
    copied = Signal(str)

    def __init__(
        self,
        toolName: str,
        parent: Optional[QWidget] = None,
        *,
        status: ToolCallStatus = ToolCallStatus.PENDING,
        arguments: Any = None,
        result: Any = None,
        error: str = "",
        durationMs: Optional[int] = None,
        expanded: bool = False,
        callId: str = "",
    ):
        super().__init__(parent)
        self.setObjectName("ToolCallCard")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)

        self._callId = callId
        self._toolName = str(toolName)
        self._status = status
        self._argumentsText = _formatPayload(arguments)
        self._resultText = _formatPayload(result)
        self._errorText = str(error or "")
        self._durationMs = durationMs
        self._expanded = bool(expanded)

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.vBoxLayout.setSpacing(0)

        # Header
        self.header = QWidget(self)
        self.header.setObjectName("toolCallHeader")
        self.headerLayout = QHBoxLayout(self.header)
        self.headerLayout.setContentsMargins(10, 8, 8, 8)
        self.headerLayout.setSpacing(8)

        self.toggleButton = QPushButton(self.header)
        self.toggleButton.setObjectName("toolCallToggle")
        self.toggleButton.setFlat(True)
        self.toggleButton.setCursor(Qt.PointingHandCursor)
        self.toggleButton.setFocusPolicy(Qt.StrongFocus)
        self.toggleButton.clicked.connect(self.toggleExpanded)

        self.statusBadge = StatusBadge("", StatusLevel.NEUTRAL, parent=self.header)
        self.statusBadge.setObjectName("toolCallStatusBadge")

        self.durationLabel = CaptionLabel("", self.header)
        self.durationLabel.setObjectName("toolCallDuration")

        self.copyStatusLabel = CaptionLabel("", self.header)
        self.copyStatusLabel.setObjectName("toolCallCopyStatus")
        self.copyStatusLabel.setVisible(False)

        self.copyButton = TransparentToolButton(FluentIcon.COPY, self.header)
        self.copyButton.setObjectName("toolCallCopyButton")
        self.copyButton.setToolTip("复制调用详情")
        self.copyButton.setAccessibleName("复制工具调用详情")
        self.copyButton.installEventFilter(
            ToolTipFilter(self.copyButton, showDelay=300, position=ToolTipPosition.TOP)
        )
        self.copyButton.clicked.connect(self.copyAll)

        self.headerLayout.addWidget(self.toggleButton, 1)
        self.headerLayout.addWidget(self.statusBadge)
        self.headerLayout.addWidget(self.durationLabel)
        self.headerLayout.addWidget(self.copyStatusLabel)
        self.headerLayout.addWidget(self.copyButton)

        # Body
        self.bodyWidget = QWidget(self)
        self.bodyWidget.setObjectName("toolCallBody")
        self.bodyLayout = QVBoxLayout(self.bodyWidget)
        self.bodyLayout.setContentsMargins(12, 8, 12, 10)
        self.bodyLayout.setSpacing(6)

        self.argsCaption = CaptionLabel("参数", self.bodyWidget)
        self.argsEdit = self._makeMonoViewer("toolCallArgs", 120)
        self.resultCaption = CaptionLabel("输出", self.bodyWidget)
        self.resultEdit = self._makeMonoViewer("toolCallResult", 160)
        self.errorLabel = BodyLabel("", self.bodyWidget)
        self.errorLabel.setObjectName("toolCallError")
        self.errorLabel.setWordWrap(True)
        self.errorLabel.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)

        self.bodyLayout.addWidget(self.argsCaption)
        self.bodyLayout.addWidget(self.argsEdit)
        self.bodyLayout.addWidget(self.resultCaption)
        self.bodyLayout.addWidget(self.resultEdit)
        self.bodyLayout.addWidget(self.errorLabel)

        self.vBoxLayout.addWidget(self.header)
        self.vBoxLayout.addWidget(self.bodyWidget)

        self._copyResetTimer = QTimer(self)
        self._copyResetTimer.setSingleShot(True)
        self._copyResetTimer.timeout.connect(self._resetCopyFeedback)

        designTokens.subscribe(self, self._applyTokens)
        self._refreshView()
        self._applyTokens()

    def _makeMonoViewer(self, objName: str, maxHeight: int) -> QPlainTextEdit:
        edit = QPlainTextEdit(self.bodyWidget)
        edit.setObjectName(objName)
        edit.setReadOnly(True)
        edit.setFrameShape(QFrame.NoFrame)
        edit.setLineWrapMode(QPlainTextEdit.NoWrap)
        edit.setMaximumHeight(maxHeight)
        edit.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        edit.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        mono = QFont()
        mono.setFamilies(["Cascadia Code", "Consolas", "Courier New"])
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSize(9)
        edit.setFont(mono)
        return edit

    # Public API
    def callId(self) -> str:
        return self._callId

    def toolName(self) -> str:
        return self._toolName

    def status(self) -> ToolCallStatus:
        return self._status

    def setStatus(self, status: ToolCallStatus):
        if not isinstance(status, ToolCallStatus):
            raise TypeError(f"Expected ToolCallStatus, got {type(status).__name__}")
        self._status = status
        self._refreshView()

    def arguments(self) -> str:
        return self._argumentsText

    def setArguments(self, arguments: Any):
        self._argumentsText = _formatPayload(arguments)
        self._refreshView()

    def result(self) -> str:
        return self._resultText

    def setResult(self, result: Any):
        self._resultText = _formatPayload(result)
        self._refreshView()

    def appendOutput(self, chunk: str):
        self._resultText += "" if chunk is None else str(chunk)
        self.resultEdit.setPlainText(self._resultText)
        self.resultCaption.setVisible(bool(self._resultText))
        self.resultEdit.setVisible(bool(self._resultText))
        bar = self.resultEdit.verticalScrollBar()
        bar.setValue(bar.maximum())

    def error(self) -> str:
        return self._errorText

    def setError(self, error: str):
        self._errorText = str(error or "")
        self._refreshView()

    def durationMs(self) -> Optional[int]:
        return self._durationMs

    def setDurationMs(self, durationMs: Optional[int]):
        self._durationMs = None if durationMs is None else max(0, int(durationMs))
        self._refreshView()

    def updateState(
        self,
        *,
        status: Optional[ToolCallStatus] = None,
        arguments: Any = None,
        result: Any = None,
        error: Optional[str] = None,
        durationMs: Optional[int] = None,
    ):
        if status is not None and not isinstance(status, ToolCallStatus):
            raise TypeError(f"Expected ToolCallStatus, got {type(status).__name__}")
        if status is not None:
            self._status = status
        if arguments is not None:
            self._argumentsText = _formatPayload(arguments)
        if result is not None:
            self._resultText = _formatPayload(result)
        if error is not None:
            self._errorText = str(error)
        if durationMs is not None:
            self._durationMs = max(0, int(durationMs))
        self._refreshView()

    def isExpanded(self) -> bool:
        return self._expanded

    def setExpanded(self, expanded: bool):
        expanded = bool(expanded)
        if expanded == self._expanded:
            return
        self._expanded = expanded
        self._refreshView()
        self.expandedChanged.emit(expanded)

    def toggleExpanded(self):
        self.setExpanded(not self._expanded)

    def copyArguments(self):
        self._emitCopy(self._argumentsText)

    def copyResult(self):
        self._emitCopy(self._resultText)

    def copyAll(self):
        label, _ = _TOOL_STATUS_META[self._status]
        parts = [f"工具: {self._toolName}", f"状态: {label}"]
        if self._durationMs is not None:
            parts.append(f"耗时: {_formatDuration(self._durationMs)}")
        if self._argumentsText:
            parts.append(f"参数:\n{self._argumentsText}")
        if self._resultText:
            parts.append(f"输出:\n{self._resultText}")
        if self._errorText:
            parts.append(f"错误: {self._errorText}")
        self._emitCopy("\n".join(parts))

    def _emitCopy(self, text: str):
        QApplication.clipboard().setText(text)
        self.copyButton.setIcon(FluentIcon.ACCEPT)
        self.copyButton.setToolTip("已复制")
        self.copyStatusLabel.setText("已复制")
        self.copyStatusLabel.setVisible(True)
        self._copyResetTimer.start(1500)
        self.copied.emit(text)

    def _resetCopyFeedback(self):
        if not isQtValid(self):
            return
        self.copyButton.setIcon(FluentIcon.COPY)
        self.copyButton.setToolTip("复制调用详情")
        self.copyStatusLabel.setVisible(False)

    def _fitViewerHeight(self, edit: QPlainTextEdit, maxH: int):
        lines = max(1, edit.document().blockCount())
        lh = max(14, edit.fontMetrics().lineSpacing())
        edit.setFixedHeight(min(maxH, max(36, lines * lh + 12)))

    def _refreshView(self):
        label, level = _TOOL_STATUS_META[self._status]
        arrow = "▾" if self._expanded else "▸"
        self.toggleButton.setText(f"{arrow}  {self._toolName}")
        self.toggleButton.setAccessibleName(
            f"工具调用 {self._toolName}，状态 {label}，{'已展开' if self._expanded else '已折叠'}"
        )
        self.setAccessibleName(f"工具调用卡片：{self._toolName}")
        self.setAccessibleDescription(f"状态：{label}")

        self.statusBadge.setText(label)
        self.statusBadge.setLevel(level)

        dur = _formatDuration(self._durationMs)
        self.durationLabel.setText(dur)
        self.durationLabel.setVisible(bool(dur))

        has_args = bool(self._argumentsText)
        self.argsCaption.setVisible(has_args)
        self.argsEdit.setVisible(has_args)
        if has_args:
            self.argsEdit.setPlainText(self._argumentsText)
            self._fitViewerHeight(self.argsEdit, 120)

        has_res = bool(self._resultText)
        self.resultCaption.setVisible(has_res)
        self.resultEdit.setVisible(has_res)
        if has_res:
            self.resultEdit.setPlainText(self._resultText)
            self._fitViewerHeight(self.resultEdit, 160)

        has_err = bool(self._errorText)
        self.errorLabel.setText(f"错误：{self._errorText}" if has_err else "")
        self.errorLabel.setVisible(has_err)

        self.bodyWidget.setVisible(self._expanded)
        self.updateGeometry()

    def _applyTokens(self):
        if not isQtValid(self):
            return
        spacing = int(designMetric("spacing", self, 8))
        radius = int(designMetric("overlayRadius", self, 8))
        font_size = int(designMetric("inputFontSize", self, 13))
        btn_size = max(24, int(designMetric("controlHeight", self, 32)) - 4)
        icon_size = max(12, int(designMetric("iconSize", self, 16)) - 2)

        self.headerLayout.setContentsMargins(max(8, spacing + 2), max(4, spacing // 2 + 2), spacing, max(4, spacing // 2 + 2))
        self.headerLayout.setSpacing(spacing)
        self.toggleButton.setFont(getFont(font_size, QFont.DemiBold))
        self.copyButton.setFixedSize(btn_size, btn_size)
        self.copyButton.setIconSize(QSize(icon_size, icon_size))

        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        alt = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        subtle = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        ok = colorToQss(semanticColor(SemanticColor.SUCCESS, widget=self))
        err = colorToQss(semanticColor(SemanticColor.ERROR, widget=self))
        focus = colorToQss(semanticColor(SemanticColor.FOCUS_RING, widget=self))

        self.setStyleSheet(
            f"ToolCallCard {{"
            f" background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px;"
            f"}}"
            f"ToolCallCard QWidget#toolCallHeader {{"
            f" background-color: {alt}; border-radius: {radius}px;"
            f"}}"
            f"ToolCallCard QPushButton#toolCallToggle {{"
            f" text-align: left; border: none; background: transparent; color: {fg}; padding: 2px 4px;"
            f"}}"
            f"ToolCallCard QPushButton#toolCallToggle:focus {{"
            f" border: 1px solid {focus}; border-radius: 4px;"
            f"}}"
            f"ToolCallCard QLabel#toolCallDuration {{ color: {sec}; background: transparent; }}"
            f"ToolCallCard QLabel#toolCallCopyStatus {{ color: {ok}; background: transparent; }}"
            f"ToolCallCard QLabel#toolCallError {{ color: {err}; background: transparent; }}"
            f"ToolCallCard QPlainTextEdit {{"
            f" background-color: {alt}; color: {fg};"
            f" border: 1px solid {subtle}; border-radius: 4px; padding: 4px 6px;"
            f"}}\n"
            + build_scrollbar_qss(self, scope="ToolCallCard QPlainTextEdit")
        )


# ======================================================================
# 3. ApprovalCard
# ======================================================================

class ApprovalStatus(Enum):
    """Decision state of an ApprovalCard."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


_APPROVAL_STATUS_META = {
    ApprovalStatus.PENDING: ("待处理", StatusLevel.WARNING),
    ApprovalStatus.APPROVED: ("已批准", StatusLevel.SUCCESS),
    ApprovalStatus.REJECTED: ("已拒绝", StatusLevel.ERROR),
    ApprovalStatus.EXPIRED: ("已过期", StatusLevel.NEUTRAL),
    ApprovalStatus.CANCELLED: ("已取消", StatusLevel.NEUTRAL),
}


class ApprovalCard(QFrame):
    """Approval confirmation card that locks after a decision or timeout."""

    decided = Signal(object, str)  # (ApprovalStatus, reason)
    approved = Signal()
    rejected = Signal()
    expired = Signal()

    def __init__(
        self,
        title: str,
        description: str = "",
        parent: Optional[QWidget] = None,
        *,
        riskLevel: str = "",
        details: str = "",
        diff: str = "",
        approveText: str = "批准执行",
        rejectText: str = "拒绝",
        timeoutMs: Optional[int] = None,
        approvalId: str = "",
    ):
        super().__init__(parent)
        self.setObjectName("ApprovalCard")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.setAccessibleName(f"审批卡片：{title}")

        self._approvalId = approvalId
        self._title = str(title)
        self._description = str(description or "")
        self._riskLevel = str(riskLevel or "")
        self._details = str(details or "")
        self._status = ApprovalStatus.PENDING
        self._decisionReason = ""
        self._locked = False

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(14, 12, 14, 12)
        self.vBoxLayout.setSpacing(8)

        # Header row
        self.headerLayout = QHBoxLayout()
        self.headerLayout.setSpacing(8)

        self.titleLabel = StrongBodyLabel(self._title, self)
        self.titleLabel.setObjectName("approvalTitle")
        self.titleLabel.setWordWrap(True)

        self.riskBadge = StatusBadge("", StatusLevel.WARNING, parent=self)
        self.riskBadge.setObjectName("approvalRiskBadge")
        self.riskBadge.setVisible(False)

        self.statusBadge = StatusBadge("待处理", StatusLevel.WARNING, parent=self)
        self.statusBadge.setObjectName("approvalStatusBadge")

        self.headerLayout.addWidget(self.titleLabel, 1)
        self.headerLayout.addWidget(self.riskBadge)
        self.headerLayout.addWidget(self.statusBadge)

        self.descLabel = BodyLabel(self._description, self)
        self.descLabel.setObjectName("approvalDescription")
        self.descLabel.setWordWrap(True)
        self.descLabel.setVisible(bool(self._description))

        self.detailsEdit = QPlainTextEdit(self)
        self.detailsEdit.setObjectName("approvalDetails")
        self.detailsEdit.setReadOnly(True)
        self.detailsEdit.setFrameShape(QFrame.NoFrame)
        self.detailsEdit.setMaximumHeight(120)
        self.detailsEdit.setVisible(False)

        self.diffView = DiffView(parent=self, maxHeight=220)
        self.diffView.setVisible(False)

        self.reasonLabel = CaptionLabel("", self)
        self.reasonLabel.setObjectName("approvalReason")
        self.reasonLabel.setWordWrap(True)
        self.reasonLabel.setVisible(False)

        # Actions row
        self.actionsLayout = QHBoxLayout()
        self.actionsLayout.setSpacing(8)

        self.approveButton = PrimaryPushButton(approveText, self)
        self.approveButton.setObjectName("approvalApproveButton")
        self.approveButton.setAccessibleName(approveText)
        self.approveButton.clicked.connect(lambda: self.approve("用户批准"))

        self.rejectButton = PushButton(rejectText, self)
        self.rejectButton.setObjectName("approvalRejectButton")
        self.rejectButton.setAccessibleName(rejectText)
        self.rejectButton.clicked.connect(lambda: self.reject("用户拒绝"))

        self.actionsLayout.addStretch(1)
        self.actionsLayout.addWidget(self.rejectButton)
        self.actionsLayout.addWidget(self.approveButton)

        self.vBoxLayout.addLayout(self.headerLayout)
        self.vBoxLayout.addWidget(self.descLabel)
        self.vBoxLayout.addWidget(self.detailsEdit)
        self.vBoxLayout.addWidget(self.diffView)
        self.vBoxLayout.addWidget(self.reasonLabel)
        self.vBoxLayout.addLayout(self.actionsLayout)

        self._timeoutTimer = QTimer(self)
        self._timeoutTimer.setSingleShot(True)
        self._timeoutTimer.timeout.connect(self.expire)

        designTokens.subscribe(self, self._applyTokens)
        self.setRiskLevel(riskLevel)
        if details:
            self.setDetails(details)
        if diff:
            self.setDiff(diff)
        if timeoutMs is not None:
            self.setTimeoutMs(timeoutMs)
        self._applyTokens()
        self._refreshStatus()

    def approvalId(self) -> str:
        return self._approvalId

    def status(self) -> ApprovalStatus:
        return self._status

    def isLocked(self) -> bool:
        return self._locked

    def decisionReason(self) -> str:
        return self._decisionReason

    def setRiskLevel(self, level: str):
        self._riskLevel = str(level or "").strip().lower()
        if not self._riskLevel:
            self.riskBadge.setVisible(False)
            return
        mapping = {
            "low": ("低风险", StatusLevel.SUCCESS),
            "medium": ("中风险", StatusLevel.WARNING),
            "high": ("高风险", StatusLevel.ERROR),
        }
        text, badge_level = mapping.get(self._riskLevel, (level, StatusLevel.INFO))
        self.riskBadge.setText(text)
        self.riskBadge.setLevel(badge_level)
        self.riskBadge.setVisible(True)

    def setDetails(self, details: str):
        self._details = str(details or "")
        self.detailsEdit.setPlainText(self._details)
        self.detailsEdit.setVisible(bool(self._details))

    def setDiff(self, diff_text: str):
        if diff_text:
            self.diffView.setDiff(diff_text)
            self.diffView.setVisible(True)
        else:
            self.diffView.setDiff("")
            self.diffView.setVisible(False)

    def setTimeoutMs(self, timeoutMs: Optional[int]):
        self._timeoutTimer.stop()
        if timeoutMs is None or self._locked:
            return
        self._timeoutTimer.start(max(0, int(timeoutMs)))

    def approve(self, reason: str = "") -> bool:
        return self._decide(ApprovalStatus.APPROVED, reason)

    def reject(self, reason: str = "") -> bool:
        return self._decide(ApprovalStatus.REJECTED, reason)

    def expire(self, reason: str = "审批已超时") -> bool:
        return self._decide(ApprovalStatus.EXPIRED, reason)

    def cancel(self, reason: str = "已取消") -> bool:
        return self._decide(ApprovalStatus.CANCELLED, reason)

    def _decide(self, status: ApprovalStatus, reason: str) -> bool:
        if self._locked or self._status != ApprovalStatus.PENDING:
            return False
        self._timeoutTimer.stop()
        self._status = status
        self._decisionReason = str(reason or "")
        self._locked = True
        self._refreshStatus()
        self.decided.emit(status, self._decisionReason)
        if status == ApprovalStatus.APPROVED:
            self.approved.emit()
        elif status == ApprovalStatus.REJECTED:
            self.rejected.emit()
        elif status == ApprovalStatus.EXPIRED:
            self.expired.emit()
        return True

    def _refreshStatus(self):
        label, level = _APPROVAL_STATUS_META[self._status]
        self.statusBadge.setText(label)
        self.statusBadge.setLevel(level)
        self.setAccessibleDescription(f"{self._description}，当前状态：{label}")

        pending = not self._locked and self._status == ApprovalStatus.PENDING
        self.approveButton.setEnabled(pending)
        self.rejectButton.setEnabled(pending)
        if self._decisionReason and not pending:
            self.reasonLabel.setText(f"{label}：{self._decisionReason}")
            self.reasonLabel.setVisible(True)
        else:
            self.reasonLabel.setVisible(False)

    def _applyTokens(self):
        if not isQtValid(self):
            return
        spacing = int(designMetric("spacing", self, 8))
        radius = int(designMetric("overlayRadius", self, 8))
        font_size = int(designMetric("inputFontSize", self, 13))
        pad = max(10, spacing + 4)

        self.vBoxLayout.setContentsMargins(pad, max(8, pad - 2), pad, max(8, pad - 2))
        self.vBoxLayout.setSpacing(spacing)
        self.titleLabel.setFont(getFont(font_size, QFont.DemiBold))
        self.descLabel.setFont(getFont(max(11, font_size - 1)))

        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        alt = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        subtle = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))

        self.setStyleSheet(
            f"ApprovalCard {{"
            f" background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px;"
            f"}}"
            f"ApprovalCard QLabel#approvalTitle {{ color: {fg}; background: transparent; }}"
            f"ApprovalCard QLabel#approvalDescription {{ color: {sec}; background: transparent; }}"
            f"ApprovalCard QLabel#approvalReason {{ color: {sec}; background: transparent; }}"
            f"ApprovalCard QPlainTextEdit#approvalDetails {{"
            f" background-color: {alt}; color: {fg};"
            f" border: 1px solid {subtle}; border-radius: 4px; padding: 6px;"
            f"}}\n"
            + build_scrollbar_qss(self, scope="ApprovalCard QPlainTextEdit#approvalDetails")
        )


# ======================================================================
# 4. CitationView
# ======================================================================

@dataclass
class CitationItem:
    """Single source citation referenced from an assistant response."""

    index: int
    title: str
    source: str = ""
    snippet: str = ""
    url: str = ""
    id: str = ""
    data: Any = None


class _CitationItemWidget(QFrame):
    """Clickable, keyboard-accessible single citation row."""

    clicked = Signal(object)  # CitationItem

    def __init__(self, item: CitationItem, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("CitationItemWidget")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self._item = item
        self._hovered = False
        self._focused = False
        self._highlighted = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(8)

        self.indexLabel = QLabel(f"[{item.index}]", self)
        self.indexLabel.setObjectName("citationIndex")
        self.indexLabel.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.indexLabel.setFixedWidth(28)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)

        self.titleLabel = StrongBodyLabel(item.title, self)
        self.titleLabel.setObjectName("citationTitle")
        self.titleLabel.setWordWrap(True)

        meta_parts = [p for p in (item.source, item.url) if p]
        self.sourceLabel = CaptionLabel(" · ".join(meta_parts), self)
        self.sourceLabel.setObjectName("citationSource")
        self.sourceLabel.setVisible(bool(meta_parts))

        self.snippetLabel = CaptionLabel(item.snippet, self)
        self.snippetLabel.setObjectName("citationSnippet")
        self.snippetLabel.setWordWrap(True)
        self.snippetLabel.setVisible(bool(item.snippet))

        text_layout.addWidget(self.titleLabel)
        text_layout.addWidget(self.sourceLabel)
        text_layout.addWidget(self.snippetLabel)

        layout.addWidget(self.indexLabel, 0, Qt.AlignTop)
        layout.addLayout(text_layout, 1)

        desc = " | ".join(p for p in (item.source, item.snippet, item.url) if p)
        self.setAccessibleName(f"引用 {item.index}：{item.title}")
        self.setAccessibleDescription(desc)
        self.setToolTip(f"[{item.index}] {item.title}" + (f"\n{desc}" if desc else ""))

        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()

    def item(self) -> CitationItem:
        return self._item

    def isHighlighted(self) -> bool:
        return self._highlighted

    def setHighlighted(self, highlighted: bool):
        highlighted = bool(highlighted)
        if highlighted == self._highlighted:
            return
        self._highlighted = highlighted
        self.update()

    def _applyTokens(self):
        if not isQtValid(self):
            return
        font_size = int(designMetric("inputFontSize", self, 13))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self.indexLabel.setFont(getFont(max(11, font_size - 1), QFont.DemiBold))
        self.titleLabel.setFont(getFont(max(11, font_size - 1), QFont.DemiBold))
        self.sourceLabel.setFont(getFont(max(10, font_size - 2)))
        self.snippetLabel.setFont(getFont(max(10, font_size - 2)))
        self.indexLabel.setStyleSheet(f"color: {accent}; background: transparent;")
        self.titleLabel.setStyleSheet(f"color: {fg}; background: transparent;")
        self.sourceLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self.snippetLabel.setStyleSheet(f"color: {sec}; background: transparent;")
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit(self._item)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            event.accept()
            self.clicked.emit(self._item)
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event):
        self._focused = True
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self._focused = False
        self.update()
        super().focusOutEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        radius = float(designMetric("controlRadius", self, 4))
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        if self._highlighted:
            bg = semanticColor(SemanticColor.INFO_BG, widget=self)
            border = semanticColor(SemanticColor.ACCENT, widget=self)
        elif self._hovered:
            bg = semanticColor(SemanticColor.BG_HOVER, widget=self)
            border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)
        else:
            bg = semanticColor(SemanticColor.BG_ALT, widget=self)
            border = semanticColor(SemanticColor.BORDER_SUBTLE, widget=self)

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)

        if self._focused:
            drawFocusRing(painter, rect, radius, self)


class CitationView(QFrame):
    """List of numbered source citations linked with message body markers."""

    citationClicked = Signal(object)  # CitationItem
    citationActivated = Signal(int)   # citation index

    def __init__(
        self,
        citations: Sequence[CitationItem] = (),
        parent: Optional[QWidget] = None,
        *,
        title: str = "引用来源",
    ):
        super().__init__(parent)
        self.setObjectName("CitationView")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.setAccessibleName("引用视图")

        self._citations: List[CitationItem] = []
        self._itemWidgets: List[_CitationItemWidget] = []
        self._highlightedIndex: Optional[int] = None

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(10, 8, 10, 8)
        self.vBoxLayout.setSpacing(6)

        self.headerLabel = CaptionLabel(title, self)
        self.headerLabel.setObjectName("citationHeader")
        self.vBoxLayout.addWidget(self.headerLabel)

        self.itemsLayout = QVBoxLayout()
        self.itemsLayout.setContentsMargins(0, 0, 0, 0)
        self.itemsLayout.setSpacing(4)
        self.vBoxLayout.addLayout(self.itemsLayout)

        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()
        self.setCitations(citations)

    def citations(self) -> List[CitationItem]:
        return list(self._citations)

    def citationByIndex(self, index: int) -> Optional[CitationItem]:
        for c in self._citations:
            if c.index == index:
                return c
        return None

    def setCitations(self, citations: Sequence[CitationItem]):
        self._citations = list(citations or ())
        for w in self._itemWidgets:
            self.itemsLayout.removeWidget(w)
            w.deleteLater()
        self._itemWidgets.clear()
        self._highlightedIndex = None

        for item in self._citations:
            row = _CitationItemWidget(item, self)
            row.clicked.connect(self._onItemClicked)
            self._itemWidgets.append(row)
            self.itemsLayout.addWidget(row)

        self.headerLabel.setText(f"引用来源 ({len(self._citations)})" if self._citations else "引用来源")
        self.setVisible(bool(self._citations))
        self.updateGeometry()

    def addCitation(self, item: CitationItem):
        self._citations.append(item)
        row = _CitationItemWidget(item, self)
        row.clicked.connect(self._onItemClicked)
        self._itemWidgets.append(row)
        self.itemsLayout.addWidget(row)
        self.headerLabel.setText(f"引用来源 ({len(self._citations)})")
        self.setVisible(True)
        self.updateGeometry()

    def highlightCitation(self, index: Optional[int], *, focus: bool = False):
        self._highlightedIndex = index
        for row in self._itemWidgets:
            match = index is not None and row.item().index == index
            row.setHighlighted(match)
            if match and focus:
                row.setFocus(Qt.OtherFocusReason)

    def highlightedIndex(self) -> Optional[int]:
        return self._highlightedIndex

    def _onItemClicked(self, item: CitationItem):
        self.highlightCitation(item.index)
        self.citationClicked.emit(item)
        self.citationActivated.emit(item.index)

    def _applyTokens(self):
        if not isQtValid(self):
            return
        spacing = int(designMetric("spacing", self, 8))
        radius = int(designMetric("overlayRadius", self, 8))
        self.vBoxLayout.setContentsMargins(max(8, spacing), max(6, spacing - 2), max(8, spacing), max(6, spacing - 2))
        self.vBoxLayout.setSpacing(max(4, spacing - 2))
        self.itemsLayout.setSpacing(max(4, spacing // 2))

        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self.setStyleSheet(
            f"CitationView {{"
            f" background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px;"
            f"}}"
            f"CitationView QLabel#citationHeader {{ color: {sec}; background: transparent; }}"
        )
