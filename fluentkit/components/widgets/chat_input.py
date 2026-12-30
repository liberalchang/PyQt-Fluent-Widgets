# coding:utf-8
"""Fluent multiline auto-resizing chat input with IME-safe shortcuts."""
from enum import Enum
from typing import Optional

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPlainTextEdit,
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
from ._m3_utils import isQtValid
from .button import PrimaryToolButton, TransparentToolButton
from .label import CaptionLabel
from .tool_tip import ToolTipFilter, ToolTipPosition


class SendShortcutMode(Enum):
    """Keyboard shortcut mode for submitting chat input."""

    ENTER = "enter"
    CTRL_ENTER = "ctrl_enter"


class _AutoResizeTextEdit(QPlainTextEdit):
    """Internal plain text editor with IME composition tracking and send shortcut."""

    submitPressed = Signal()
    compositionChanged = Signal(bool)

    def __init__(self, owner: "ChatInput", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._owner = owner
        self._composing = False
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setTabChangesFocus(True)

    def isComposing(self) -> bool:
        return self._composing

    def inputMethodEvent(self, event):
        preedit = event.preeditString() if event is not None else ""
        composing = bool(preedit)
        if composing != self._composing:
            self._composing = composing
            self.compositionChanged.emit(composing)
        super().inputMethodEvent(event)

    def focusOutEvent(self, event):
        if self._composing:
            self._composing = False
            self.compositionChanged.emit(False)
        super().focusOutEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        key = event.key()
        mods = event.modifiers()
        if key in (Qt.Key_Return, Qt.Key_Enter):
            # Never submit while an IME composition is active.
            if self._composing:
                super().keyPressEvent(event)
                return

            mode = self._owner.shortcutMode()
            has_ctrl = bool(mods & (Qt.ControlModifier | Qt.MetaModifier))
            has_shift = bool(mods & Qt.ShiftModifier)
            has_alt = bool(mods & Qt.AltModifier)

            if mode == SendShortcutMode.ENTER:
                if not has_shift and not has_alt and not has_ctrl:
                    event.accept()
                    self.submitPressed.emit()
                    return
                if has_shift:
                    super().keyPressEvent(event)
                    return
            else:
                if has_ctrl and not has_alt:
                    event.accept()
                    self.submitPressed.emit()
                    return
        super().keyPressEvent(event)


class ChatInput(QFrame):
    """Multiline adaptive chat input box with send/stop actions and IME safety.

    Signals
    -------
    sendRequested(str)
        Emitted with trimmed/raw text when user submits a valid message.
    stopRequested()
        Emitted when user clicks the stop button while busy.
    textChanged()
        Forwarded from the internal editor.
    limitExceeded(int, int)
        Emitted with (current_length, max_length) when text exceeds max length.
    """

    sendRequested = Signal(str)
    stopRequested = Signal()
    textChanged = Signal()
    limitExceeded = Signal(int, int)

    def __init__(
        self,
        placeholder: str = "输入消息…",
        parent: Optional[QWidget] = None,
        *,
        maxLength: Optional[int] = 4000,
        shortcutMode: SendShortcutMode = SendShortcutMode.ENTER,
        minLines: int = 1,
        maxLines: int = 6,
    ):
        super().__init__(parent)
        self.setObjectName("ChatInput")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.setAccessibleName("消息输入区域")

        self._maxLength: Optional[int] = None if maxLength is None else max(1, int(maxLength))
        self._shortcutMode: SendShortcutMode = shortcutMode
        self._minLines = max(1, int(minLines))
        self._maxLines = max(self._minLines, int(maxLines))
        self._busy = False
        self._stopping = False
        self._focused = False
        self._wasOverLimit = False

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(10, 8, 10, 8)
        self.vBoxLayout.setSpacing(6)

        self.editor = _AutoResizeTextEdit(self, self)
        self.editor.setObjectName("chatInputEditor")
        self.editor.setPlaceholderText(placeholder)
        self.editor.setAccessibleName("消息输入框")
        self.editor.setAccessibleDescription("输入发送给助手的消息内容")
        self.editor.installEventFilter(self)
        self.editor.textChanged.connect(self._onTextChanged)
        self.editor.submitPressed.connect(self._onSubmit)

        self.footerLayout = QHBoxLayout()
        self.footerLayout.setContentsMargins(0, 0, 0, 0)
        self.footerLayout.setSpacing(6)

        self.hintLabel = CaptionLabel(self)
        self.hintLabel.setObjectName("chatInputHint")

        self.countLabel = CaptionLabel(self)
        self.countLabel.setObjectName("chatInputCount")
        self.countLabel.setAccessibleName("字符计数")

        self.clearButton = TransparentToolButton(FluentIcon.CLOSE, self)
        self.clearButton.setObjectName("chatInputClearButton")
        self.clearButton.setToolTip("清空输入")
        self.clearButton.setAccessibleName("清空输入")
        self.clearButton.installEventFilter(
            ToolTipFilter(self.clearButton, showDelay=300, position=ToolTipPosition.TOP)
        )
        self.clearButton.clicked.connect(self.clear)

        self.sendButton = PrimaryToolButton(FluentIcon.SEND, self)
        self.sendButton.setObjectName("chatInputSendButton")
        self.sendButton.setToolTip("发送消息")
        self.sendButton.setAccessibleName("发送消息")
        self.sendButton.installEventFilter(
            ToolTipFilter(self.sendButton, showDelay=300, position=ToolTipPosition.TOP)
        )
        self.sendButton.clicked.connect(self._onSubmit)

        self.stopButton = PrimaryToolButton(FluentIcon.CANCEL, self)
        self.stopButton.setObjectName("chatInputStopButton")
        self.stopButton.setToolTip("停止生成")
        self.stopButton.setAccessibleName("停止生成")
        self.stopButton.installEventFilter(
            ToolTipFilter(self.stopButton, showDelay=300, position=ToolTipPosition.TOP)
        )
        self.stopButton.clicked.connect(self.stopRequested.emit)
        self.stopButton.setVisible(False)

        self.footerLayout.addWidget(self.hintLabel)
        self.footerLayout.addStretch(1)
        self.footerLayout.addWidget(self.countLabel)
        self.footerLayout.addWidget(self.clearButton)
        self.footerLayout.addWidget(self.sendButton)
        self.footerLayout.addWidget(self.stopButton)

        self.vBoxLayout.addWidget(self.editor)
        self.vBoxLayout.addLayout(self.footerLayout)

        self.setFocusProxy(self.editor)

        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()
        self._updateHeight()
        self._updateControls()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def text(self) -> str:
        return self.editor.toPlainText()

    def setText(self, text: str):
        self.editor.setPlainText("" if text is None else str(text))

    def placeholderText(self) -> str:
        return self.editor.placeholderText()

    def setPlaceholderText(self, text: str):
        self.editor.setPlaceholderText(text)

    def clear(self):
        self.editor.clear()
        self._updateControls()

    def focusInput(self):
        if isQtValid(self.editor) and self.editor.isEnabled():
            self.editor.setFocus(Qt.OtherFocusReason)

    def isComposing(self) -> bool:
        return self.editor.isComposing()

    def maxLength(self) -> Optional[int]:
        return self._maxLength

    def setMaxLength(self, maxLength: Optional[int]):
        self._maxLength = None if maxLength is None else max(1, int(maxLength))
        self._updateControls()

    def isOverLimit(self) -> bool:
        if self._maxLength is None:
            return False
        return len(self.text()) > self._maxLength

    def remainingLength(self) -> Optional[int]:
        if self._maxLength is None:
            return None
        return self._maxLength - len(self.text())

    def shortcutMode(self) -> SendShortcutMode:
        return self._shortcutMode

    def setShortcutMode(self, mode: SendShortcutMode):
        if not isinstance(mode, SendShortcutMode):
            raise TypeError(f"Expected SendShortcutMode, got {type(mode).__name__}")
        self._shortcutMode = mode
        self._updateHint()

    def isBusy(self) -> bool:
        return self._busy

    def setBusy(self, busy: bool):
        busy = bool(busy)
        if busy == self._busy:
            return
        self._busy = busy
        if not busy:
            self._stopping = False
        self._updateControls()

    def isStopping(self) -> bool:
        return self._stopping

    def setStopping(self, stopping: bool):
        stopping = bool(stopping)
        if stopping == self._stopping:
            return
        self._stopping = stopping
        if stopping:
            self._busy = True
        self._updateControls()

    def canSend(self) -> bool:
        if not self.isEnabled() or self._busy or self._stopping:
            return False
        content = self.text().strip()
        if not content:
            return False
        if self.isOverLimit():
            return False
        return True

    def setEnabled(self, enabled: bool):
        super().setEnabled(enabled)
        self.editor.setEnabled(enabled)
        self._updateControls()
        self.update()

    def setMinMaxLines(self, minLines: int, maxLines: int):
        self._minLines = max(1, int(minLines))
        self._maxLines = max(self._minLines, int(maxLines))
        self._updateHeight()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _onTextChanged(self):
        self._updateHeight()
        self._updateControls()
        self.textChanged.emit()

    def _onSubmit(self):
        if self._busy or self._stopping or not self.isEnabled():
            return
        if self.editor.isComposing():
            return
        raw = self.text()
        if self._maxLength is not None and len(raw) > self._maxLength:
            self.limitExceeded.emit(len(raw), self._maxLength)
            return
        if not raw.strip():
            return
        self.sendRequested.emit(raw.strip())

    def _updateHint(self):
        if self._shortcutMode == SendShortcutMode.ENTER:
            self.hintLabel.setText("Enter 发送 · Shift+Enter 换行")
        else:
            self.hintLabel.setText("Ctrl+Enter 发送 · Enter 换行")

    def _updateControls(self):
        length = len(self.text())
        over = self._maxLength is not None and length > self._maxLength
        if self._maxLength is not None:
            self.countLabel.setText(f"{length} / {self._maxLength}")
            self.countLabel.setVisible(True)
        else:
            self.countLabel.setText(f"{length}")
            self.countLabel.setVisible(length > 0)

        err_color = semanticColor(SemanticColor.ERROR, widget=self)
        sec_color = semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)
        c = err_color if over else sec_color
        self.countLabel.setStyleSheet(f"color: {colorToQss(c)}; background: transparent;")

        if over and not self._wasOverLimit and self._maxLength is not None:
            self.limitExceeded.emit(length, self._maxLength)
        self._wasOverLimit = over

        self.clearButton.setEnabled(self.isEnabled() and not self._busy and length > 0)
        self.sendButton.setVisible(not self._busy)
        self.stopButton.setVisible(self._busy)
        self.sendButton.setEnabled(self.canSend())
        self.stopButton.setEnabled(self.isEnabled() and self._busy and not self._stopping)
        self.stopButton.setToolTip("正在停止…" if self._stopping else "停止生成")
        self.editor.setReadOnly(self._stopping)
        self._updateHint()
        self.update()

    def _updateHeight(self):
        fm = self.editor.fontMetrics()
        line_h = max(fm.lineSpacing(), 16)
        doc_blocks = max(1, self.editor.document().blockCount())
        # Account for soft-wrapped lines roughly via visual line count
        visual_lines = 0
        block = self.editor.document().begin()
        while block.isValid():
            layout = block.layout()
            cnt = layout.lineCount() if layout is not None and layout.lineCount() > 0 else 1
            visual_lines += cnt
            block = block.next()
        lines = max(self._minLines, min(self._maxLines, max(doc_blocks, visual_lines)))
        doc_margin = int(self.editor.document().documentMargin() * 2)
        target_h = int(lines * line_h + max(18, doc_margin + 10))
        self.editor.setFixedHeight(target_h)
        self.updateGeometry()

    def _applyTokens(self):
        if not isQtValid(self):
            return
        font_size = int(designMetric("inputFontSize", self, 13))
        btn_size = max(24, int(designMetric("controlHeight", self, 32)) - 4)
        icon_size = max(12, int(designMetric("iconSize", self, 16)) - 2)
        spacing = int(designMetric("spacing", self, 8))
        pad_x = int(designMetric("inputPaddingX", self, 10))
        pad_y = max(6, spacing)

        self.vBoxLayout.setContentsMargins(pad_x, pad_y, pad_x, max(6, pad_y - 2))
        self.vBoxLayout.setSpacing(max(4, spacing - 2))
        self.footerLayout.setSpacing(max(4, spacing - 2))

        self.editor.setFont(getFont(font_size))
        hint_font = getFont(max(10, font_size - 2))
        self.hintLabel.setFont(hint_font)
        self.countLabel.setFont(hint_font)

        for btn in (self.clearButton, self.sendButton, self.stopButton):
            btn.setFixedSize(btn_size, btn_size)
            btn.setIconSize(QSize(icon_size, icon_size))

        text_color = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec_color = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        sel_bg = colorToQss(semanticColor(SemanticColor.ACCENT, widget=self))
        self.editor.setStyleSheet(
            f"QPlainTextEdit#chatInputEditor {{"
            f" background: transparent; border: none; color: {text_color};"
            f" selection-background-color: {sel_bg};"
            f" padding: 2px 0px;"
            f"}}"
        )
        self.hintLabel.setStyleSheet(f"color: {sec_color}; background: transparent;")
        self._updateHeight()
        self._updateControls()

    def eventFilter(self, obj, event):
        if obj is self.editor:
            if event.type() == QEvent.FocusIn:
                self._focused = True
                self.update()
            elif event.type() == QEvent.FocusOut:
                self._focused = False
                self.update()
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._updateHeight()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        radius = float(designMetric("overlayRadius", self, 8))
        rect = self.rect().adjusted(1, 1, -1, -1)

        if not self.isEnabled():
            bg = semanticColor(SemanticColor.BG_DISABLED, widget=self)
            border = semanticColor(SemanticColor.BORDER_DISABLED, widget=self)
            pen_w = 1.0
        elif self.isOverLimit():
            bg = semanticColor(SemanticColor.BG_SURFACE, widget=self)
            border = semanticColor(SemanticColor.ERROR, widget=self)
            pen_w = 1.5
        elif self._focused:
            bg = semanticColor(SemanticColor.BG_SURFACE, widget=self)
            border = semanticColor(SemanticColor.FOCUS_RING, widget=self)
            pen_w = float(designMetric("focusRingWidth", self, 2))
        else:
            bg = semanticColor(SemanticColor.BG_SURFACE, widget=self)
            border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)
            pen_w = 1.0

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.setBrush(bg)
        painter.setPen(QPen(border, pen_w))
        painter.drawPath(path)
