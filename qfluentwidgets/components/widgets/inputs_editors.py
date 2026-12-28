# coding:utf-8
"""Specialized text and code input editors.

Provides:
- ``CodeEdit``: monospace code editor with line-number gutter, current-line highlight,
  Tab/Shift+Tab indent/unindent, and auto-indent on newline.
- ``PinBox``: multi-cell OTP/PIN verification input with paste, validation, and keyboard navigation.
- ``TokenLineEdit``: flow-wrapped tag/token editor with removable ``Chip`` items.
- ``OutlinedPlainTextEdit``: rounded all-around outlined ``PlainTextEdit``.
- ``OutlinedTextEdit``: rounded all-around outlined ``TextEdit``.
- ``OutlinedTextBrowser``: rounded all-around outlined ``TextBrowser``.
"""
import re
from typing import Iterable, List, Optional, Tuple, Union

from PySide6.QtCore import (
    QEvent,
    QPoint,
    QRect,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QKeyEvent,
    QKeySequence,
    QPainter,
    QPen,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLayout,
    QLineEdit,
    QSizePolicy,
    QTextEdit,
    QWidget,
)

from ...common.color import FluentSystemColor, autoFallbackThemeColor
from ...common.font import setFont
from ...common.material_surface import (
    subscribe_material_surface,
)
from ...common.style_sheet import (
    CustomStyleSheet,
    isDarkTheme,
    setStyleSheet,
    themeColor,
)
from .inputs_selection import Chip
from .line_edit import PlainTextEdit, TextBrowser, TextEdit

# ======================================================================
# CodeEdit
# ======================================================================

class _LineNumberArea(QWidget):
    """Left gutter widget displaying 1-based line numbers for ``CodeEdit``."""

    def __init__(self, editor: "CodeEdit"):
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        return QSize(self._editor.lineNumberAreaWidth(), 0)

    def paintEvent(self, event):
        self._editor._paintLineNumberArea(event)


class CodeEdit(PlainTextEdit):
    """Plain-text code editor with line numbers, auto-indent, and block indent/unindent."""

    lineCountChanged = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._showLineNumbers = True
        self._highlightCurrentLine = True
        self._tabSize = 4
        self._useSpaces = True
        self._autoIndent = True
        self._lastLineCount = 1

        # Hide default bottom-only EditLayer indicator and draw crisp border instead
        if hasattr(self, "layer") and self.layer is not None:
            self.layer.hide()

        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        mono.setPointSizeF(10.0)
        self.setFont(mono)
        self._updateTabStopDistance()
        self.setLineWrapMode(PlainTextEdit.LineWrapMode.NoWrap)

        self._lineNumberArea = _LineNumberArea(self)

        self.blockCountChanged.connect(self._onBlockCountChanged)
        self.updateRequest.connect(self._onUpdateRequest)
        self.cursorPositionChanged.connect(self._onCursorPositionChanged)

        self._updateLineNumberAreaWidth()
        self._refreshCurrentLineSelection()
        subscribe_material_surface(self, self._onSurfaceChanged)

    def _onSurfaceChanged(self):
        self._refreshCurrentLineSelection()
        self._lineNumberArea.update()
        self.viewport().update()
        self.update()

    def _updateTabStopDistance(self):
        space_w = self.fontMetrics().horizontalAdvance(" ")
        self.setTabStopDistance(max(8.0, float(space_w * self._tabSize)))

    def lineCount(self) -> int:
        """Return the number of text blocks (lines) in the document."""
        return max(1, self.document().blockCount())

    def isLineNumbersVisible(self) -> bool:
        """Return whether the line number gutter is shown."""
        return self._showLineNumbers

    def setLineNumbersVisible(self, visible: bool):
        """Show or hide the line number gutter."""
        self._showLineNumbers = bool(visible)
        self._lineNumberArea.setVisible(self._showLineNumbers)
        self._updateLineNumberAreaWidth()
        self._lineNumberArea.update()

    def isCurrentLineHighlighted(self) -> bool:
        """Return whether the active caret line is highlighted."""
        return self._highlightCurrentLine

    def setCurrentLineHighlighted(self, enabled: bool):
        """Enable or disable highlighting of the active caret line."""
        self._highlightCurrentLine = bool(enabled)
        self._refreshCurrentLineSelection()

    def tabSize(self) -> int:
        """Return the number of spaces per indentation level."""
        return self._tabSize

    def setTabSize(self, size: int):
        """Set the indentation width in spaces."""
        self._tabSize = max(1, min(16, int(size)))
        self._updateTabStopDistance()

    def useSpaces(self) -> bool:
        """Return whether Tab inserts spaces instead of a literal ``\\t``."""
        return self._useSpaces

    def setUseSpaces(self, use_spaces: bool):
        """Control whether Tab inserts spaces or literal tab characters."""
        self._useSpaces = bool(use_spaces)

    def autoIndent(self) -> bool:
        """Return whether Enter copies and extends the previous line's indentation."""
        return self._autoIndent

    def setAutoIndent(self, enabled: bool):
        """Enable or disable automatic indentation on Enter/Return."""
        self._autoIndent = bool(enabled)

    def setWordWrap(self, enabled: bool):
        """Toggle soft word wrapping."""
        mode = PlainTextEdit.LineWrapMode.WidgetWidth if enabled else PlainTextEdit.LineWrapMode.NoWrap
        self.setLineWrapMode(mode)

    def lineNumberAreaWidth(self) -> int:
        """Return the logical pixel width of the line number gutter."""
        if not self._showLineNumbers:
            return 0
        digits = max(2, len(str(self.lineCount())))
        return 16 + self.fontMetrics().horizontalAdvance("9") * digits

    def _indentString(self) -> str:
        return (" " * self._tabSize) if self._useSpaces else "\t"

    def _onBlockCountChanged(self, count: int):
        self._updateLineNumberAreaWidth()
        if count != self._lastLineCount:
            self._lastLineCount = count
            self.lineCountChanged.emit(count)

    def _updateLineNumberAreaWidth(self):
        self.setViewportMargins(self.lineNumberAreaWidth(), 0, 0, 0)

    def _onUpdateRequest(self, rect: QRect, dy: int):
        if not self._showLineNumbers:
            return
        if dy:
            self._lineNumberArea.scroll(0, dy)
        else:
            self._lineNumberArea.update(0, rect.y(), self._lineNumberArea.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._updateLineNumberAreaWidth()

    def _onCursorPositionChanged(self):
        self._refreshCurrentLineSelection()
        if self._showLineNumbers:
            self._lineNumberArea.update()

    def _refreshCurrentLineSelection(self):
        selections = []
        if self._highlightCurrentLine and not self.isReadOnly():
            sel = QTextEdit.ExtraSelection()
            is_dark = isDarkTheme()
            line_color = QColor(255, 255, 255, 14) if is_dark else QColor(0, 0, 0, 10)
            sel.format.setBackground(line_color)
            sel.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            sel.cursor = self.textCursor()
            sel.cursor.clearSelection()
            selections.append(sel)
        self.setExtraSelections(selections)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._lineNumberArea.setGeometry(QRect(cr.left(), cr.top(), self.lineNumberAreaWidth(), cr.height()))

    def _paintLineNumberArea(self, event):
        if not self._showLineNumbers:
            return
        painter = QPainter(self._lineNumberArea)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        is_dark = isDarkTheme()

        gutter_bg = QColor(255, 255, 255, 8) if is_dark else QColor(0, 0, 0, 6)
        divider = QColor(255, 255, 255, 22) if is_dark else QColor(0, 0, 0, 18)
        fg_normal = QColor(255, 255, 255, 110) if is_dark else QColor(0, 0, 0, 110)
        fg_active = QColor(255, 255, 255, 220) if is_dark else QColor(0, 0, 0, 210)

        painter.fillRect(event.rect(), gutter_bg)
        painter.setPen(QPen(divider, 1.0))
        painter.drawLine(
            self._lineNumberArea.width() - 1,
            event.rect().top(),
            self._lineNumberArea.width() - 1,
            event.rect().bottom(),
        )

        painter.setFont(self.font())
        active_block = self.textCursor().blockNumber()
        block = self.firstVisibleBlock()
        block_num = block.blockNumber()
        top = int(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.setPen(fg_active if block_num == active_block else fg_normal)
                painter.drawText(
                    0,
                    top,
                    self._lineNumberArea.width() - 8,
                    self.fontMetrics().height(),
                    int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                    str(block_num + 1),
                )
            block = block.next()
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            block_num += 1

    def _selectedBlockRange(self, cursor: QTextCursor) -> Tuple[int, int]:
        doc = self.document()
        start_block = doc.findBlock(cursor.selectionStart()).blockNumber()
        end_pos = cursor.selectionEnd()
        end_block_obj = doc.findBlock(end_pos)
        end_block = end_block_obj.blockNumber()
        if end_block > start_block and end_pos == end_block_obj.position():
            end_block -= 1
        return start_block, end_block

    def indentSelection(self):
        """Indent the current line or all selected lines by one level."""
        cursor = self.textCursor()
        indent = self._indentString()
        if not cursor.hasSelection():
            cursor.insertText(indent)
            return

        doc = self.document()
        start_b, end_b = self._selectedBlockRange(cursor)
        cursor.beginEditBlock()
        for bnum in range(start_b, end_b + 1):
            block = doc.findBlockByNumber(bnum)
            if not block.isValid():
                continue
            bc = QTextCursor(block)
            bc.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            bc.insertText(indent)
        cursor.endEditBlock()

    def unindentSelection(self):
        """Remove one indentation level from the current line or all selected lines."""
        cursor = self.textCursor()
        doc = self.document()
        start_b, end_b = self._selectedBlockRange(cursor)
        cursor.beginEditBlock()
        for bnum in range(start_b, end_b + 1):
            block = doc.findBlockByNumber(bnum)
            if not block.isValid():
                continue
            text = block.text()
            remove = 0
            if text.startswith("\t"):
                remove = 1
            else:
                while remove < self._tabSize and remove < len(text) and text[remove] == " ":
                    remove += 1
            if remove > 0:
                bc = QTextCursor(block)
                bc.movePosition(QTextCursor.MoveOperation.StartOfBlock)
                bc.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, remove)
                bc.removeSelectedText()
        cursor.endEditBlock()

    def keyPressEvent(self, event: QKeyEvent):
        if self.isReadOnly():
            super().keyPressEvent(event)
            return

        key = event.key()
        if key == Qt.Key.Key_Tab:
            self.indentSelection()
            event.accept()
            return
        if key == Qt.Key.Key_Backtab:
            self.unindentSelection()
            event.accept()
            return
        if self._autoIndent and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            cursor = self.textCursor()
            line_text = cursor.block().text()
            col = cursor.positionInBlock()
            before_cursor = line_text[:col]
            leading = re.match(r"^[ \t]*", before_cursor).group(0)
            stripped = before_cursor.rstrip()
            if stripped and stripped[-1] in (":", "{", "[", "("):
                leading += self._indentString()
            cursor.beginEditBlock()
            cursor.insertBlock()
            cursor.insertText(leading)
            cursor.endEditBlock()
            self.setTextCursor(cursor)
            event.accept()
            return

        super().keyPressEvent(event)


# ======================================================================
# PinBox
# ======================================================================

def _styleInlineInput(edit):
    base = "background: transparent; border: none;"
    style = CustomStyleSheet(edit).setCustomStyleSheet(base + "color: #202020;", base + "color: #ffffff;")
    setStyleSheet(edit, style)


class _PinCell(QLineEdit):
    """Single-character input cell used inside ``PinBox``."""

    charEntered = Signal(int, str)
    backspaceEmpty = Signal(int)
    navigateRequested = Signal(int, int)
    pasteRequested = Signal(int, str)

    def __init__(self, index: int, pin_box: "PinBox"):
        super().__init__(pin_box)
        self._index = index
        self._pinBox = pin_box
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMaxLength(1)
        self.setFrame(False)
        self.setAttribute(Qt.WidgetAttribute.WA_MacShowFocusRect, False)
        self.setFixedSize(40, 44)
        font = QFont(self.font())
        font.setPointSizeF(14.0)
        font.setWeight(QFont.Weight.DemiBold)
        self.setFont(font)
        _styleInlineInput(self)

    def index(self) -> int:
        return self._index

    def keyPressEvent(self, event: QKeyEvent):
        if event.matches(QKeySequence.StandardKey.Paste) or (
            event.key() == Qt.Key.Key_V and (event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        ):
            clip = QApplication.clipboard().text()
            if clip:
                self.pasteRequested.emit(self._index, clip)
            event.accept()
            return

        key = event.key()
        if key == Qt.Key.Key_Backspace:
            if not self.text():
                self.backspaceEmpty.emit(self._index)
                event.accept()
                return
            super().keyPressEvent(event)
            return

        if key == Qt.Key.Key_Left:
            self.navigateRequested.emit(self._index, -1)
            event.accept()
            return
        if key == Qt.Key.Key_Right:
            self.navigateRequested.emit(self._index, 1)
            event.accept()
            return
        if key == Qt.Key.Key_Home:
            self.navigateRequested.emit(0, 0)
            event.accept()
            return
        if key == Qt.Key.Key_End:
            self.navigateRequested.emit(self._pinBox.length() - 1, 0)
            event.accept()
            return

        text = event.text()
        if text and len(text) == 1 and ord(text) >= 32 and not (
            event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
        ):
            if self._pinBox._isCharAllowed(text):
                self.setText(text)
                self.charEntered.emit(self._index, text)
            event.accept()
            return

        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)

        is_err = self._pinBox.isError()
        focused = self.hasFocus() and self.isEnabled()

        if not self.isEnabled():
            bg = QColor(255, 255, 255, 8) if is_dark else QColor(0, 0, 0, 8)
            border = QColor(255, 255, 255, 22) if is_dark else QColor(0, 0, 0, 22)
            bw = 1.0
        elif is_err:
            bg = QColor(255, 255, 255, 12) if is_dark else QColor(255, 255, 255, 210)
            border = FluentSystemColor.CRITICAL_FOREGROUND.color()
            bw = 1.8 if focused else 1.5
        elif focused:
            bg = QColor(255, 255, 255, 18) if is_dark else QColor(255, 255, 255, 240)
            border = themeColor()
            bw = 1.8
        else:
            bg = QColor(255, 255, 255, 12) if is_dark else QColor(255, 255, 255, 195)
            border = QColor(255, 255, 255, 36) if is_dark else QColor(0, 0, 0, 34)
            bw = 1.0

        painter.setBrush(bg)
        painter.setPen(QPen(border, bw))
        painter.drawRoundedRect(rect, 6.0, 6.0)
        painter.end()

        super().paintEvent(event)


class PinBox(QWidget):
    """Multi-cell PIN / OTP verification code input.

    Supports numeric, alphanumeric, or custom regex character validation,
    automatic focus advance, backspace-to-previous, arrow navigation,
    multi-character paste distribution, masked mode, and error state.

    Signals
    -------
    textChanged(str)
        Emitted whenever the combined PIN text changes.
    pinCompleted(str)
        Emitted when every cell holds a valid character.
    completed(str)
        Alias of ``pinCompleted`` emitted simultaneously.
    """

    textChanged = Signal(str)
    pinCompleted = Signal(str)
    completed = Signal(str)

    def __init__(
        self,
        length: int = 6,
        parent: Optional[QWidget] = None,
        *,
        numericOnly: bool = True,
        masked: bool = False,
        spacing: int = 8,
    ):
        super().__init__(parent=parent)
        self._length = max(1, int(length))
        self._numericOnly = bool(numericOnly)
        self._pattern: Optional[re.Pattern] = None
        self._masked = bool(masked)
        self._error = False
        self._lastText = ""
        self._cells: List[_PinCell] = []

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(int(spacing))

        self._rebuildCells()
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        subscribe_material_surface(self, self.update)

    def _rebuildCells(self):
        for cell in self._cells:
            self._layout.removeWidget(cell)
            cell.deleteLater()
        self._cells.clear()

        for i in range(self._length):
            cell = _PinCell(i, self)
            cell.setEchoMode(QLineEdit.EchoMode.Password if self._masked else QLineEdit.EchoMode.Normal)
            cell.setEnabled(self.isEnabled())
            cell.textChanged.connect(self._onAnyCellChanged)
            cell.charEntered.connect(self._onCharEntered)
            cell.backspaceEmpty.connect(self._onBackspaceEmpty)
            cell.navigateRequested.connect(self._onNavigate)
            cell.pasteRequested.connect(self.pasteText)
            self._cells.append(cell)
            self._layout.addWidget(cell)

    def cells(self) -> List[QLineEdit]:
        """Return the ordered list of individual cell input widgets."""
        return list(self._cells)

    def length(self) -> int:
        """Return the number of PIN cells."""
        return self._length

    def setLength(self, length: int):
        """Change the number of PIN cells, preserving existing characters up to the new length."""
        new_len = max(1, int(length))
        if new_len == self._length:
            return
        prev = self.text()
        self._length = new_len
        self._rebuildCells()
        self.setText(prev)

    def isNumericOnly(self) -> bool:
        """Return whether only decimal digits are accepted."""
        return self._numericOnly and self._pattern is None

    def setNumericOnly(self, numeric_only: bool):
        """Restrict input to ASCII digits when True (clears custom regex pattern)."""
        self._numericOnly = bool(numeric_only)
        if self._numericOnly:
            self._pattern = None
        self.setText(self.text())

    def setAllowedPattern(self, pattern: Optional[Union[str, re.Pattern]]):
        """Set a custom single-character regex pattern for validation."""
        if pattern is None:
            self._pattern = None
        else:
            self._pattern = re.compile(pattern) if isinstance(pattern, str) else pattern
            self._numericOnly = False
        self.setText(self.text())

    def isMasked(self) -> bool:
        """Return whether characters are obscured in password echo mode."""
        return self._masked

    def setMasked(self, masked: bool):
        """Toggle password masking across all cells."""
        self._masked = bool(masked)
        mode = QLineEdit.EchoMode.Password if self._masked else QLineEdit.EchoMode.Normal
        for cell in self._cells:
            cell.setEchoMode(mode)

    def isError(self) -> bool:
        """Return whether the PIN box is in the visual error state."""
        return self._error

    def setError(self, error: bool):
        """Set or clear the visual error border state."""
        error = bool(error)
        if error == self._error:
            return
        self._error = error
        for cell in self._cells:
            cell.update()

    def _isCharAllowed(self, ch: str) -> bool:
        if len(ch) != 1:
            return False
        if self._pattern is not None:
            return self._pattern.fullmatch(ch) is not None
        if self._numericOnly:
            return "0" <= ch <= "9"
        return ch.isprintable() and not ch.isspace()

    def text(self) -> str:
        """Return the concatenated PIN string across all cells."""
        return "".join(cell.text() for cell in self._cells)

    def isComplete(self) -> bool:
        """Return True when every cell contains one valid character."""
        return all(self._isCharAllowed(c.text()) for c in self._cells)

    def setText(self, text: str):
        """Populate cells sequentially using valid characters from ``text``."""
        filtered = [ch for ch in str(text or "") if self._isCharAllowed(ch)][: self._length]
        for i, cell in enumerate(self._cells):
            cell.blockSignals(True)
            cell.setText(filtered[i] if i < len(filtered) else "")
            cell.blockSignals(False)
        self._emitIfChanged()

    def pasteText(self, start_index: int = 0, raw_text: Optional[str] = None):
        """Distribute clipboard (or provided) text across cells starting at ``start_index``."""
        if raw_text is None:
            raw_text = QApplication.clipboard().text()
        if not raw_text:
            return
        filtered = [ch for ch in raw_text if self._isCharAllowed(ch)]
        if not filtered:
            return
        idx = max(0, min(int(start_index), self._length - 1))
        pos = idx
        for ch in filtered:
            if pos >= self._length:
                break
            self._cells[pos].blockSignals(True)
            self._cells[pos].setText(ch)
            self._cells[pos].blockSignals(False)
            pos += 1
        focus_idx = min(pos, self._length - 1)
        self._cells[focus_idx].setFocus()
        self._emitIfChanged()

    def clear(self):
        """Clear all PIN cells and focus the first cell."""
        for cell in self._cells:
            cell.blockSignals(True)
            cell.clear()
            cell.blockSignals(False)
        self._emitIfChanged()
        if self._cells:
            self._cells[0].setFocus()

    def _onAnyCellChanged(self, _text: str):
        self._emitIfChanged()

    def _emitIfChanged(self):
        cur = self.text()
        if cur != self._lastText:
            self._lastText = cur
            self.textChanged.emit(cur)
            if self.isComplete():
                self.pinCompleted.emit(cur)
                self.completed.emit(cur)

    def _onCharEntered(self, index: int, _ch: str):
        self._emitIfChanged()
        if index + 1 < self._length:
            self._cells[index + 1].setFocus()

    def _onBackspaceEmpty(self, index: int):
        if index > 0:
            prev = self._cells[index - 1]
            prev.setFocus()
            prev.clear()

    def _onNavigate(self, index: int, delta: int):
        target = max(0, min(self._length - 1, index + delta))
        self._cells[target].setFocus()
        self._cells[target].selectAll()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            for cell in self._cells:
                cell.setEnabled(self.isEnabled())
                cell.update()


# ======================================================================
# TokenLineEdit
# ======================================================================

class _TokenFlowLayout(QLayout):
    """Lightweight wrapping flow layout for tokens + inline input widget."""

    def __init__(self, parent: Optional[QWidget] = None, h_spacing: int = 6, v_spacing: int = 4):
        super().__init__(parent)
        self._items = []
        self._hSpacing = h_spacing
        self._vSpacing = v_spacing

    def addItem(self, item):
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._doLayout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect):
        super().setGeometry(rect)
        self._doLayout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize(120, 34)
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _doLayout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x = eff.x()
        y = eff.y()
        line_h = 0

        for idx, item in enumerate(self._items):
            wid = item.widget()
            hint = item.sizeHint()
            is_last = idx == len(self._items) - 1
            if is_last and wid is not None and isinstance(wid, QLineEdit):
                rem = eff.right() - x + 1
                if rem < 80 and x > eff.x():
                    x = eff.x()
                    y += line_h + self._vSpacing
                    line_h = 0
                w = max(80, eff.right() - x + 1)
                h = max(26, hint.height())
                if not test_only:
                    item.setGeometry(QRect(QPoint(x, y), QSize(w, h)))
                line_h = max(line_h, h)
                continue

            next_x = x + hint.width() + self._hSpacing
            if next_x - self._hSpacing > eff.right() + 1 and line_h > 0:
                x = eff.x()
                y += line_h + self._vSpacing
                next_x = x + hint.width() + self._hSpacing
                line_h = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_h = max(line_h, hint.height())

        return y + line_h - rect.y() + m.bottom()


class _TokenInnerLineEdit(QLineEdit):
    """Inline input box inside ``TokenLineEdit`` handling backspace removal & delimiters."""

    backspaceOnEmpty = Signal()
    commitRequested = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFrame(False)
        _styleInlineInput(self)
        self.setMinimumWidth(80)
        self.setFixedHeight(26)
        setFont(self, 13)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Backspace and not self.text():
            self.backspaceOnEmpty.emit()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.commitRequested.emit(self.text())
            event.accept()
            return
        super().keyPressEvent(event)


class TokenLineEdit(QFrame):
    """Input widget combining removable ``Chip`` tokens with an inline text entry.

    Signals
    -------
    tokensChanged(list)
        Emitted with the full list of tokens whenever tokens are added or removed.
    tokenAdded(str)
        Emitted when a token is added.
    tokenRemoved(str)
        Emitted when a token is removed.
    """

    tokensChanged = Signal(list)
    tokenAdded = Signal(str)
    tokenRemoved = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        allowDuplicates: bool = False,
        maxTokens: int = -1,
        delimiters: Tuple[str, ...] = (",", ";"),
    ):
        super().__init__(parent=parent)
        self._tokens: List[str] = []
        self._chips: List[Chip] = []
        self._allowDuplicates = bool(allowDuplicates)
        self._maxTokens = int(maxTokens)
        self._delimiters = tuple(delimiters)
        self._isError = False
        self._isHover = False

        self._flow = _TokenFlowLayout(self, h_spacing=6, v_spacing=4)
        self._flow.setContentsMargins(6, 5, 6, 5)

        self.lineEdit = _TokenInnerLineEdit(self)
        self.lineEdit.textChanged.connect(self._onTextChanged)
        self.lineEdit.backspaceOnEmpty.connect(self._removeLastToken)
        self.lineEdit.commitRequested.connect(self._commitFromInput)
        self.lineEdit.installEventFilter(self)
        self._flow.addWidget(self.lineEdit)

        self.setMinimumHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        subscribe_material_surface(self, self.update)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def tokens(self) -> List[str]:
        """Return a copy of the current token list."""
        return list(self._tokens)

    def setTokens(self, tokens: Iterable[str]):
        """Replace all tokens with values from ``tokens``."""
        cleaned: List[str] = []
        for raw in tokens:
            t = str(raw).strip()
            if not t:
                continue
            if not self._allowDuplicates and t in cleaned:
                continue
            if self._maxTokens >= 0 and len(cleaned) >= self._maxTokens:
                break
            cleaned.append(t)

        if cleaned == self._tokens:
            return

        self._clearChipWidgets()
        self._tokens.clear()
        for t in cleaned:
            self._tokens.append(t)
            self._appendChipWidget(t)
        self._updateLayoutHeight()
        self.tokensChanged.emit(self.tokens())

    def addToken(self, token: str) -> bool:
        """Add a single token. Returns True if the token was added."""
        t = str(token or "").strip()
        if not t:
            return False
        if not self._allowDuplicates and t in self._tokens:
            return False
        if self._maxTokens >= 0 and len(self._tokens) >= self._maxTokens:
            return False
        self._tokens.append(t)
        self._appendChipWidget(t)
        self._updateLayoutHeight()
        self.tokenAdded.emit(t)
        self.tokensChanged.emit(self.tokens())
        return True

    def removeToken(self, token_or_index: Union[str, int]) -> bool:
        """Remove a token by index or string value. Returns True if removed."""
        if isinstance(token_or_index, int):
            idx = token_or_index
            if not 0 <= idx < len(self._tokens):
                return False
        else:
            try:
                idx = self._tokens.index(str(token_or_index))
            except ValueError:
                return False

        removed = self._tokens.pop(idx)
        chip = self._chips.pop(idx)
        self._flow.removeWidget(chip)
        chip.deleteLater()
        self._updateLayoutHeight()
        self.tokenRemoved.emit(removed)
        self.tokensChanged.emit(self.tokens())
        return True

    def clearTokens(self):
        """Remove all tokens without changing inline input text."""
        if not self._tokens:
            return
        self._clearChipWidgets()
        self._tokens.clear()
        self._updateLayoutHeight()
        self.tokensChanged.emit([])

    def placeholderText(self) -> str:
        """Return inline input placeholder text."""
        return self.lineEdit.placeholderText()

    def setPlaceholderText(self, text: str):
        """Set inline input placeholder text."""
        self.lineEdit.setPlaceholderText(str(text or ""))

    def allowDuplicates(self) -> bool:
        """Return whether duplicate token strings are permitted."""
        return self._allowDuplicates

    def setAllowDuplicates(self, allow: bool):
        """Enable or disable duplicate tokens."""
        self._allowDuplicates = bool(allow)

    def maxTokens(self) -> int:
        """Return maximum allowed token count (-1 for unlimited)."""
        return self._maxTokens

    def setMaxTokens(self, count: int):
        """Set maximum allowed token count (-1 for unlimited)."""
        self._maxTokens = int(count)

    def isError(self) -> bool:
        """Return whether error border styling is active."""
        return self._isError

    def setError(self, error: bool):
        """Toggle error border styling."""
        error = bool(error)
        if error != self._isError:
            self._isError = error
            self.update()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _clearChipWidgets(self):
        for chip in self._chips:
            self._flow.removeWidget(chip)
            chip.deleteLater()
        self._chips.clear()

    def _appendChipWidget(self, text: str):
        chip = Chip(text, self, closable=True, checkable=False)
        chip.setFixedHeight(26)
        chip.setEnabled(self.isEnabled())
        chip.closed.connect(lambda c=chip: self._onChipClosed(c))
        # Append chip and keep the trailing inline line edit last
        self._chips.append(chip)
        self._flow.removeWidget(self.lineEdit)
        self._flow.addWidget(chip)
        self._flow.addWidget(self.lineEdit)

    def _onChipClosed(self, chip: Chip):
        if chip in self._chips:
            idx = self._chips.index(chip)
            self.removeToken(idx)
            self.lineEdit.setFocus()

    def _removeLastToken(self):
        if self._tokens:
            self.removeToken(len(self._tokens) - 1)

    def _commitFromInput(self, text: str):
        if self.addToken(text):
            self.lineEdit.clear()

    def _onTextChanged(self, text: str):
        if not text or not self._delimiters:
            return
        if any(d in text for d in self._delimiters):
            pattern = "[" + "".join(re.escape(d) for d in self._delimiters) + "]"
            parts = re.split(pattern, text)
            remainder = parts.pop() if parts else ""
            for p in parts:
                self.addToken(p)
            self.lineEdit.blockSignals(True)
            self.lineEdit.setText(remainder)
            self.lineEdit.blockSignals(False)

    def _updateLayoutHeight(self):
        self._flow.invalidate()
        self.updateGeometry()
        if self.width() > 0:
            h = self._flow.heightForWidth(self.width())
            self.setMinimumHeight(max(36, h))

    def eventFilter(self, obj, event):
        if obj is self.lineEdit and event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self.update()
        return super().eventFilter(obj, event)

    def enterEvent(self, event):
        self._isHover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._isHover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self.lineEdit.setFocus()
        super().mousePressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._updateLayoutHeight()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.lineEdit.setEnabled(self.isEnabled())
            for chip in self._chips:
                chip.setEnabled(self.isEnabled())
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        focused = self.lineEdit.hasFocus() and self.isEnabled()

        if not self.isEnabled():
            bg = QColor(255, 255, 255, 8) if is_dark else QColor(0, 0, 0, 8)
            border = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 20)
            bw = 1.0
        elif self._isError:
            bg = QColor(255, 255, 255, 14) if is_dark else QColor(255, 255, 255, 215)
            border = FluentSystemColor.CRITICAL_FOREGROUND.color()
            bw = 1.6
        elif focused:
            bg = QColor(255, 255, 255, 18) if is_dark else QColor(255, 255, 255, 240)
            border = themeColor()
            bw = 1.6
        elif self._isHover:
            bg = QColor(255, 255, 255, 16) if is_dark else QColor(255, 255, 255, 215)
            border = QColor(255, 255, 255, 48) if is_dark else QColor(0, 0, 0, 44)
            bw = 1.0
        else:
            bg = QColor(255, 255, 255, 12) if is_dark else QColor(255, 255, 255, 195)
            border = QColor(255, 255, 255, 32) if is_dark else QColor(0, 0, 0, 30)
            bw = 1.0

        painter.setBrush(bg)
        painter.setPen(QPen(border, bw))
        painter.drawRoundedRect(rect, 6.0, 6.0)


# ======================================================================
# Outlined multi-line text editors
# ======================================================================

class _OutlinedEditorOverlay(QWidget):
    """Transparent overlay painting a crisp all-around outline around text editors."""

    def __init__(self, editor: QWidget):
        super().__init__(editor)
        self._editor = editor
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event):
        editor = getattr(self, "_editor", None)
        if editor is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        radius = editor.borderRadius()
        focused = editor.hasFocus() and editor.isEnabled()
        is_err = editor.isError()
        is_hover = getattr(editor, "_isHover", False)

        if not editor.isEnabled():
            color = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 28)
            width = 1.0
        elif is_err:
            color = FluentSystemColor.CRITICAL_FOREGROUND.color()
            width = 1.8 if focused else 1.4
        elif focused:
            color = editor.focusedBorderColor()
            width = 1.8
        elif is_hover:
            color = QColor(255, 255, 255, 72) if is_dark else QColor(0, 0, 0, 64)
            width = 1.2
        else:
            color = QColor(255, 255, 255, 48) if is_dark else QColor(0, 0, 0, 44)
            width = 1.1

        inset = width / 2.0 + 0.25
        rect = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, width))
        painter.drawRoundedRect(rect, radius, radius)


class _OutlinedEditorMixin:
    """Shared outlined border state and configuration API for multi-line editors."""

    def _initOutlined(self):
        self._borderRadius = 6.0
        self._isError = False
        self._isHover = False
        self._lightFocusedBorderColor = QColor()
        self._darkFocusedBorderColor = QColor()

        if hasattr(self, "layer") and self.layer is not None:
            self.layer.hide()

        self.setFrameShape(QFrame.Shape.NoFrame)
        self._outlineOverlay = _OutlinedEditorOverlay(self)
        self._outlineOverlay.setGeometry(self.rect())
        self._outlineOverlay.raise_()
        subscribe_material_surface(self, self._outlineOverlay.update)

    def borderRadius(self) -> float:
        """Return corner radius of the outline in logical pixels."""
        return self._borderRadius

    def setBorderRadius(self, radius: float):
        """Set corner radius of the outline in logical pixels."""
        self._borderRadius = max(0.0, float(radius))
        self._outlineOverlay.update()

    def isError(self) -> bool:
        """Return whether error border styling is enabled."""
        return self._isError

    def setError(self, error: bool):
        """Enable or disable error border styling."""
        error = bool(error)
        if error != self._isError:
            self._isError = error
            self._outlineOverlay.update()

    def setCustomFocusedBorderColor(self, light, dark):
        """Set custom outline color when focused in light/dark themes."""
        self._lightFocusedBorderColor = QColor(light)
        self._darkFocusedBorderColor = QColor(dark)
        self._outlineOverlay.update()

    def focusedBorderColor(self) -> QColor:
        """Return the effective outline color when focused."""
        if self._lightFocusedBorderColor.isValid() or self._darkFocusedBorderColor.isValid():
            return autoFallbackThemeColor(self._lightFocusedBorderColor, self._darkFocusedBorderColor)
        return themeColor()


class OutlinedPlainTextEdit(PlainTextEdit, _OutlinedEditorMixin):
    """``PlainTextEdit`` styled with a full rounded outline in all states."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._initOutlined()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_outlineOverlay") and self._outlineOverlay is not None:
            self._outlineOverlay.setGeometry(self.rect())

    def enterEvent(self, event):
        self._isHover = True
        self._outlineOverlay.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._isHover = False
        self._outlineOverlay.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self._outlineOverlay.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._outlineOverlay.update()


class OutlinedTextEdit(TextEdit, _OutlinedEditorMixin):
    """Rich-text ``TextEdit`` styled with a full rounded outline in all states."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._initOutlined()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_outlineOverlay") and self._outlineOverlay is not None:
            self._outlineOverlay.setGeometry(self.rect())

    def enterEvent(self, event):
        self._isHover = True
        self._outlineOverlay.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._isHover = False
        self._outlineOverlay.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self._outlineOverlay.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._outlineOverlay.update()


class OutlinedTextBrowser(TextBrowser, _OutlinedEditorMixin):
    """Rich-text ``TextBrowser`` styled with a full rounded outline in all states."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._initOutlined()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_outlineOverlay") and self._outlineOverlay is not None:
            self._outlineOverlay.setGeometry(self.rect())

    def enterEvent(self, event):
        self._isHover = True
        self._outlineOverlay.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._isHover = False
        self._outlineOverlay.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self._outlineOverlay.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._outlineOverlay.update()
