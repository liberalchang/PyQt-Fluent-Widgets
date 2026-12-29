# coding:utf-8
"""Fluent 风格对话气泡组件（对齐 Windows 11 Fluent 2 分层与圆角）"""
from enum import Enum
from typing import List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import Qt, Signal, QSize, QTimer, QRectF
from PySide6.QtGui import (QColor, QFont, QPainter, QPainterPath, QSyntaxHighlighter,
                           QTextCharFormat, QTextDocument)
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsDropShadowEffect,
                               QHBoxLayout, QSizePolicy, QTextEdit, QVBoxLayout,
                               QWidget)

from ...common.config import qconfig
from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.icon import FluentIcon
from ...common.style_sheet import FluentStyleSheet, isDarkTheme, themeColor
from ...common.theme_qss_adapter import build_scrollbar_qss
from ._m3_utils import isQtValid
from .button import TransparentToolButton
from .label import AvatarWidget, BodyLabel, CaptionLabel
from .scroll_area import SmoothScrollArea
from .tool_tip import ToolTipFilter, ToolTipPosition


# 内容段：纯文本 str，或 (language, code) 代码块
ChatSegment = Union[str, Tuple[str, str]]


class ChatRole(Enum):
    """消息角色"""
    USER = "user"
    ASSISTANT = "assistant"


def _mixColor(base: QColor, tint: QColor, ratio: float) -> QColor:
    """将 tint 按 ratio 混入 base"""
    r = max(0.0, min(1.0, ratio))
    return QColor(
        int(base.red() * (1 - r) + tint.red() * r),
        int(base.green() * (1 - r) + tint.green() * r),
        int(base.blue() * (1 - r) + tint.blue() * r),
        255,
    )


class _PythonHighlighter(QSyntaxHighlighter):
    """轻量 Python 语法高亮，不依赖第三方库"""

    KEYWORDS = (
        "False", "None", "True", "and", "as", "assert", "async", "await",
        "break", "class", "continue", "def", "del", "elif", "else", "except",
        "finally", "for", "from", "global", "if", "import", "in", "is",
        "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try",
        "while", "with", "yield",
    )

    def __init__(self, document: QTextDocument):
        super().__init__(document)
        self._rebuildFormats()

    def _rebuildFormats(self):
        dark = isDarkTheme()
        self.keywordFormat = QTextCharFormat()
        self.keywordFormat.setForeground(
            QColor(86, 156, 214) if dark else QColor(0, 0, 255))
        self.keywordFormat.setFontWeight(QFont.Bold)

        self.stringFormat = QTextCharFormat()
        self.stringFormat.setForeground(
            QColor(206, 145, 120) if dark else QColor(163, 21, 21))

        self.commentFormat = QTextCharFormat()
        self.commentFormat.setForeground(
            QColor(106, 153, 85) if dark else QColor(0, 128, 0))

        self.numberFormat = QTextCharFormat()
        self.numberFormat.setForeground(
            QColor(181, 206, 168) if dark else QColor(9, 134, 88))

    def rehighlightTheme(self):
        self._rebuildFormats()
        self.rehighlight()

    def highlightBlock(self, text: str):
        import re

        comment = text.find("#")
        if comment >= 0:
            self.setFormat(comment, len(text) - comment, self.commentFormat)
            textForScan = text[:comment]
        else:
            textForScan = text

        for m in re.finditer(
            r'("""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"[^"\\]*(?:\\.[^"\\]*)*"|\'[^\'\\]*(?:\\.[^\'\\]*)*\')',
            textForScan,
        ):
            self.setFormat(m.start(), m.end() - m.start(), self.stringFormat)

        for m in re.finditer(r'\b\d+(\.\d+)?\b', textForScan):
            self.setFormat(m.start(), m.end() - m.start(), self.numberFormat)

        for kw in self.KEYWORDS:
            for m in re.finditer(rf'\b{kw}\b', textForScan):
                self.setFormat(m.start(), m.end() - m.start(), self.keywordFormat)


class CodeBlockWidget(QFrame):
    """代码块：语言标签 + 复制反馈 + 等宽正文（Fluent Overlay 8px 圆角）"""

    copied = Signal(str)

    def __init__(self, language: str = "", code: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("CodeBlockWidget")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._language = language or "plaintext"
        self._code = code
        self._maxLines = 18
        self._copyFeedbackMs = 1500
        self._copyFeedbackActive = False
        self._highlighter: Optional[_PythonHighlighter] = None

        self.setAccessibleName(f"{self._language} 代码块")
        self.setAccessibleDescription("只读代码展示区域，支持选中和复制")

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.vBoxLayout.setSpacing(0)

        self.header = QWidget(self)
        self.header.setObjectName("codeHeader")
        self.header.setAttribute(Qt.WA_StyledBackground, True)
        self.headerLayout = QHBoxLayout(self.header)
        self.headerLayout.setContentsMargins(12, 6, 6, 6)
        self.headerLayout.setSpacing(8)

        self.languageLabel = CaptionLabel(self._language, self.header)
        self.languageLabel.setObjectName("languageLabel")

        self.copyStatusLabel = CaptionLabel("", self.header)
        self.copyStatusLabel.setObjectName("copyStatusLabel")
        self.copyStatusLabel.setVisible(False)

        self.copyButton = TransparentToolButton(FluentIcon.COPY, self.header)
        self.copyButton.setObjectName("copyCodeButton")
        self.copyButton.setFixedSize(28, 28)
        self.copyButton.setIconSize(QSize(14, 14))
        self.copyButton.setToolTip(self.tr("复制代码"))
        self.copyButton.setAccessibleName("复制代码")
        self.copyButton.installEventFilter(
            ToolTipFilter(self.copyButton, showDelay=300, position=ToolTipPosition.TOP))
        self.copyButton.clicked.connect(self.copyCode)

        self._copyResetTimer = QTimer(self)
        self._copyResetTimer.setSingleShot(True)
        self._copyResetTimer.timeout.connect(self._resetCopyFeedback)

        self.headerLayout.addWidget(self.languageLabel)
        self.headerLayout.addStretch(1)
        self.headerLayout.addWidget(self.copyStatusLabel)
        self.headerLayout.addWidget(self.copyButton)

        self.codeEdit = QTextEdit(self)
        self.codeEdit.setObjectName("codeEdit")
        self.codeEdit.setReadOnly(True)
        self.codeEdit.setFrameShape(QFrame.NoFrame)
        self.codeEdit.setLineWrapMode(QTextEdit.NoWrap)
        self.codeEdit.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.codeEdit.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.codeEdit.setAccessibleName(f"{self._language} 代码内容")
        self.codeEdit.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        mono = QFont()
        mono.setFamilies(["Cascadia Code", "Consolas", "Courier New"])
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSize(10)
        self.codeEdit.setFont(mono)
        self.codeEdit.setPlainText(code)

        if self._language.lower() in ("python", "py"):
            self._highlighter = _PythonHighlighter(self.codeEdit.document())

        self.vBoxLayout.addWidget(self.header)
        self.vBoxLayout.addWidget(self.codeEdit)

        designTokens.subscribe(self, self._applyTokens)
        qconfig.themeChangedFinished.connect(self._onThemeChanged)
        self.destroyed.connect(self._disconnectThemeSignal)
        self._applyTokens()

    def _disconnectThemeSignal(self, _obj=None):
        try:
            qconfig.themeChangedFinished.disconnect(self._onThemeChanged)
        except (RuntimeError, TypeError):
            pass

    def language(self) -> str:
        return self._language

    def setLanguage(self, language: str):
        self._language = language or "plaintext"
        self.languageLabel.setText(self._language)
        self.setAccessibleName(f"{self._language} 代码块")
        self.codeEdit.setAccessibleName(f"{self._language} 代码内容")
        if self._language.lower() in ("python", "py"):
            if self._highlighter is None:
                self._highlighter = _PythonHighlighter(self.codeEdit.document())
            else:
                self._highlighter.rehighlightTheme()
        elif self._highlighter is not None:
            self._highlighter.setDocument(None)
            self._highlighter = None

    def code(self) -> str:
        return self.codeEdit.toPlainText()

    def setCode(self, code: str):
        self._code = code
        self.codeEdit.setPlainText(code)
        self._adjustHeight()

    def maxLines(self) -> int:
        return self._maxLines

    def setMaxLines(self, maxLines: int):
        self._maxLines = max(1, int(maxLines))
        self._adjustHeight()

    def isCopyFeedbackActive(self) -> bool:
        return self._copyFeedbackActive

    def setCopyFeedbackDuration(self, durationMs: int):
        self._copyFeedbackMs = max(0, int(durationMs))

    def copyCode(self):
        text = self.code()
        QApplication.clipboard().setText(text)
        self._copyFeedbackActive = True
        self.copyButton.setIcon(FluentIcon.ACCEPT)
        self.copyButton.setToolTip(self.tr("已复制"))
        self.copyStatusLabel.setText(self.tr("已复制"))
        self.copyStatusLabel.setVisible(True)
        if self._copyFeedbackMs > 0:
            self._copyResetTimer.start(self._copyFeedbackMs)
        self.copied.emit(text)

    def _resetCopyFeedback(self):
        if not isQtValid(self):
            return
        self._copyFeedbackActive = False
        self.copyButton.setIcon(FluentIcon.COPY)
        self.copyButton.setToolTip(self.tr("复制代码"))
        self.copyStatusLabel.setVisible(False)

    def _applyTokens(self):
        if not isQtValid(self):
            return
        spacing = int(designMetric("spacing", self, 8))
        radius = int(designMetric("overlayRadius", self, 8))
        font_size = int(designMetric("inputFontSize", self, 13))
        btn_size = max(24, int(designMetric("controlHeight", self, 32)) - 4)
        icon_size = max(12, int(designMetric("iconSize", self, 16)) - 2)
        pad_x = max(8, int(designMetric("inputPaddingX", self, 10)))
        pad_y = max(4, spacing // 2 + 2)

        self.headerLayout.setContentsMargins(pad_x, pad_y, max(4, pad_y), pad_y)
        self.headerLayout.setSpacing(spacing)
        self.copyButton.setFixedSize(btn_size, btn_size)
        self.copyButton.setIconSize(QSize(icon_size, icon_size))

        mono = self.codeEdit.font()
        mono.setPointSize(max(9, font_size - 3))
        self.codeEdit.setFont(mono)

        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        header_bg = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        subtle = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        ok = colorToQss(semanticColor(SemanticColor.SUCCESS, widget=self))
        sel = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))

        self.setStyleSheet(
            f"CodeBlockWidget {{"
            f" background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px;"
            f"}}"
            f"CodeBlockWidget QWidget#codeHeader {{"
            f" background-color: {header_bg};"
            f" border-top-left-radius: {radius}px; border-top-right-radius: {radius}px;"
            f" border-bottom: 1px solid {subtle};"
            f"}}"
            f"CodeBlockWidget QLabel#languageLabel {{"
            f" background: transparent; color: {sec};"
            f"}}"
            f"CodeBlockWidget QLabel#copyStatusLabel {{"
            f" background: transparent; color: {ok};"
            f"}}"
            f"CodeBlockWidget QTextEdit#codeEdit {{"
            f" background-color: transparent; border: none; color: {fg};"
            f" selection-background-color: {sel}; padding: {pad_y}px {pad_x}px;"
            f"}}\n"
            + build_scrollbar_qss(self, scope="CodeBlockWidget QTextEdit#codeEdit")
        )
        if self._highlighter:
            self._highlighter.rehighlightTheme()
        self._adjustHeight()

    def _onThemeChanged(self):
        if not isQtValid(self):
            return
        self._applyTokens()

    def _adjustHeight(self):
        lineCount = max(1, self.codeEdit.document().blockCount())
        lineH = self.codeEdit.fontMetrics().lineSpacing()
        h = min(lineCount, self._maxLines) * lineH + 24
        self.codeEdit.setFixedHeight(max(h, 48))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._adjustHeight()


CodeBlock = CodeBlockWidget


class ChatTimestampLabel(CaptionLabel):
    """居中时间戳（次要文本色）

    Constructors
    ------------
    * ChatTimestampLabel(`parent`: QWidget = None)
    * ChatTimestampLabel(`text`: str, `parent`: QWidget = None)
    """

    def _init(self):
        super()._init()
        self.setObjectName("ChatTimestampLabel")
        self.setAlignment(Qt.AlignCenter)
        # Fluent Secondary text
        self.setTextColor(QColor(0, 0, 0, 120), QColor(255, 255, 255, 140))


class ChatBubble(QFrame):
    """消息气泡：自绘圆角卡片，保证主题切换后底色与描边正确"""

    def __init__(self, role: ChatRole, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("ChatBubble")
        self.setProperty("role", role.value)
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._role = role
        self._radius = 8  # Fluent Overlay Corner Radius
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(14, 12, 14, 12)
        self.vBoxLayout.setSpacing(10)

        # Fluent Elevation 2：轻阴影区分内容层
        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setOffset(0, 2)
        self._shadow.setBlurRadius(12)
        self.setGraphicsEffect(self._shadow)
        self._updateShadowColor()

        qconfig.themeChangedFinished.connect(self._onThemeChanged)
        self.destroyed.connect(self._disconnectThemeSignal)

    def _disconnectThemeSignal(self, _obj=None):
        try:
            qconfig.themeChangedFinished.disconnect(self._onThemeChanged)
        except (RuntimeError, TypeError):
            pass

    def role(self) -> ChatRole:
        return self._role

    def addText(self, text: str) -> BodyLabel:
        label = BodyLabel(text, self)
        label.setObjectName("messageText")
        label.setWordWrap(True)
        label.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        # 气泡内主文本：保证对比度
        label.setTextColor(QColor(28, 28, 28), QColor(243, 243, 243))
        self.vBoxLayout.addWidget(label)
        return label

    def addCodeBlock(self, language: str, code: str) -> CodeBlockWidget:
        block = CodeBlockWidget(language, code, self)
        self.vBoxLayout.addWidget(block)
        return block

    def _fillColor(self) -> QColor:
        if self._role == ChatRole.USER:
            # 用户气泡：主题色混入表面，避免无效的 rgba(#hex) QSS
            surface = QColor(255, 255, 255) if not isDarkTheme() else QColor(44, 44, 44)
            return _mixColor(surface, themeColor(), 0.18 if not isDarkTheme() else 0.32)
        if isDarkTheme():
            return QColor(44, 44, 44)  # 深色内容层
        return QColor(255, 255, 255)  # 浅色内容层

    def _strokeColor(self) -> QColor:
        if self._role == ChatRole.USER:
            c = QColor(themeColor())
            c.setAlpha(55 if not isDarkTheme() else 90)
            return c
        if isDarkTheme():
            return QColor(255, 255, 255, 18)
        return QColor(0, 0, 0, 14)

    def _updateShadowColor(self):
        if isDarkTheme():
            self._shadow.setColor(QColor(0, 0, 0, 80))
        else:
            self._shadow.setColor(QColor(0, 0, 0, 28))

    def _onThemeChanged(self):
        if not isQtValid(self):
            return
        self._updateShadowColor()
        self.update()

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)

        painter.setPen(self._strokeColor())
        painter.setBrush(self._fillColor())
        painter.drawPath(path)


class ChatMessageActionBar(QWidget):
    """消息操作栏：复制 / 编辑 / 删除"""

    copyClicked = Signal()
    editClicked = Signal()
    deleteClicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("ChatMessageActionBar")

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(2, 4, 2, 0)
        self.hBoxLayout.setSpacing(2)

        self.copyButton = self._createButton(FluentIcon.COPY, self.tr("复制"))
        self.editButton = self._createButton(FluentIcon.EDIT, self.tr("编辑"))
        self.deleteButton = self._createButton(
            FluentIcon.DELETE, self.tr("删除"), objectName="deleteButton")

        self.copyButton.clicked.connect(self.copyClicked)
        self.editButton.clicked.connect(self.editClicked)
        self.deleteButton.clicked.connect(self.deleteClicked)

        self.hBoxLayout.addWidget(self.copyButton)
        self.hBoxLayout.addWidget(self.editButton)
        self.hBoxLayout.addWidget(self.deleteButton)
        self.hBoxLayout.addStretch(1)

    def _createButton(self, icon, tip: str, objectName: str = None) -> TransparentToolButton:
        btn = TransparentToolButton(icon, self)
        btn.setFixedSize(28, 28)
        btn.setIconSize(QSize(14, 14))
        btn.setToolTip(tip)
        btn.installEventFilter(
            ToolTipFilter(btn, showDelay=300, position=ToolTipPosition.TOP))
        if objectName:
            btn.setObjectName(objectName)
        return btn


class ChatMessageWidget(QWidget):
    """单条对话消息"""

    copyClicked = Signal()
    editClicked = Signal()
    deleteClicked = Signal()

    def __init__(
        self,
        role: ChatRole = ChatRole.USER,
        text_or_segments: Union[str, Sequence[ChatSegment]] = "",
        avatar: Optional[str] = None,
        show_actions: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._role = role
        self._segments: List[ChatSegment] = []
        self._showActions = show_actions

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(16, 8, 16, 8)
        self.hBoxLayout.setSpacing(12)

        self.avatarWidget = AvatarWidget(self)
        self.avatarWidget.setRadius(18)
        # 提高头像底与字形对比度
        self.avatarWidget.setBackgroundColor(QColor(220, 220, 220), QColor(72, 72, 72))
        if avatar:
            self.avatarWidget.setImage(avatar)
        else:
            self.avatarWidget.setText("U" if role == ChatRole.USER else "A")

        self.contentWidget = QWidget(self)
        self.contentLayout = QVBoxLayout(self.contentWidget)
        self.contentLayout.setContentsMargins(0, 0, 0, 0)
        self.contentLayout.setSpacing(4)

        self.bubble = ChatBubble(role, self.contentWidget)
        self.contentLayout.addWidget(self.bubble)

        self.actionBar: Optional[ChatMessageActionBar] = None
        if show_actions:
            self.actionBar = ChatMessageActionBar(self.contentWidget)
            self.actionBar.copyClicked.connect(self._onCopy)
            self.actionBar.editClicked.connect(self.editClicked)
            self.actionBar.deleteClicked.connect(self.deleteClicked)
            self.contentLayout.addWidget(self.actionBar)

        if role == ChatRole.USER:
            self.hBoxLayout.addStretch(1)
            self.contentWidget.setMaximumWidth(520)
            self.hBoxLayout.addWidget(self.contentWidget, 0, Qt.AlignRight | Qt.AlignTop)
            self.hBoxLayout.addWidget(self.avatarWidget, 0, Qt.AlignTop)
        else:
            self.hBoxLayout.addWidget(self.avatarWidget, 0, Qt.AlignTop)
            self.contentWidget.setMaximumWidth(640)
            self.hBoxLayout.addWidget(self.contentWidget, 0, Qt.AlignLeft | Qt.AlignTop)
            self.hBoxLayout.addStretch(1)

        if isinstance(text_or_segments, str):
            if text_or_segments:
                self.setSegments([text_or_segments])
        else:
            self.setSegments(list(text_or_segments))

    def role(self) -> ChatRole:
        return self._role

    def segments(self) -> List[ChatSegment]:
        return list(self._segments)

    def plainText(self) -> str:
        parts = []
        for seg in self._segments:
            if isinstance(seg, str):
                parts.append(seg)
            else:
                lang, code = seg
                parts.append(f"```{lang}\n{code}\n```")
        return "\n\n".join(parts)

    def setSegments(self, segments: Sequence[ChatSegment]):
        self._segments = list(segments)
        while self.bubble.vBoxLayout.count():
            item = self.bubble.vBoxLayout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        for seg in self._segments:
            if isinstance(seg, str):
                self.bubble.addText(seg)
            else:
                language, code = seg
                self.bubble.addCodeBlock(language, code)

    def _onCopy(self):
        QApplication.clipboard().setText(self.plainText())
        self.copyClicked.emit()


class ChatConversationView(SmoothScrollArea):
    """会话滚动视图"""

    messageAdded = Signal(ChatMessageWidget)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("ChatConversationView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self.viewportWidget = QWidget(self)
        self.viewportWidget.setObjectName("chatViewport")
        self.viewportWidget.setAttribute(Qt.WA_StyledBackground, True)
        self.setWidget(self.viewportWidget)

        self.vBoxLayout = QVBoxLayout(self.viewportWidget)
        self.vBoxLayout.setContentsMargins(8, 16, 8, 24)
        self.vBoxLayout.setSpacing(2)
        self.vBoxLayout.addStretch(1)

        FluentStyleSheet.CHAT.apply(self)

        self._messages: List[ChatMessageWidget] = []

    def addTimestamp(self, text: str) -> ChatTimestampLabel:
        label = ChatTimestampLabel(text, self.viewportWidget)
        self.vBoxLayout.insertWidget(self.vBoxLayout.count() - 1, label)
        return label

    def addMessage(
        self,
        role: ChatRole,
        text_or_segments: Union[str, Sequence[ChatSegment]] = "",
        avatar: Union[str, None] = None,
        show_actions: bool = False,
    ) -> ChatMessageWidget:
        msg = ChatMessageWidget(
            role=role,
            text_or_segments=text_or_segments,
            avatar=avatar,
            show_actions=show_actions,
            parent=self.viewportWidget,
        )
        self.vBoxLayout.insertWidget(self.vBoxLayout.count() - 1, msg)
        self._messages.append(msg)
        self.messageAdded.emit(msg)
        QTimer.singleShot(0, self, self._scrollToBottom)
        return msg

    def messages(self) -> List[ChatMessageWidget]:
        return list(self._messages)

    def clear(self):
        for i in reversed(range(self.vBoxLayout.count())):
            item = self.vBoxLayout.itemAt(i)
            w = item.widget()
            if w:
                self.vBoxLayout.takeAt(i)
                w.deleteLater()
        self._messages.clear()
        self.vBoxLayout.addStretch(1)

    def _scrollToBottom(self):
        if not isQtValid(self):
            return
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum())
