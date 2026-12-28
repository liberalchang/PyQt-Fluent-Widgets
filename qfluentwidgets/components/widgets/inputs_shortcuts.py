# coding:utf-8
"""Keyboard shortcut picker and dialog controls.

Provides:
- ``ShortcutPicker``: interactive shortcut recorder with clear and cancel support.
- ``ShortcutDialog``: modal ``MessageBoxBase`` dialog wrapping ``ShortcutPicker``.
"""
from typing import Callable, Optional, Union

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QWidget,
)

from ...common.color import FluentSystemColor
from ...common.font import setFont
from ...common.icon import FluentIcon as FIF
from ...common.icon import isDarkTheme
from ...common.material_surface import paint_focus_ring, subscribe_material_surface
from ...common.style_sheet import themeColor
from ..dialog_box.message_box_base import MessageBoxBase
from .button import TransparentToolButton

_BARE_MODIFIER_KEYS = frozenset(
    (
        Qt.Key.Key_Control,
        Qt.Key.Key_Shift,
        Qt.Key.Key_Alt,
        Qt.Key.Key_Meta,
        Qt.Key.Key_AltGr,
        Qt.Key.Key_unknown,
    )
)


class _ShortcutDisplayButton(QWidget):
    """Focusable key-capture pill displayed inside ``ShortcutPicker``."""

    clicked = Signal()

    def __init__(self, picker: "ShortcutPicker"):
        super().__init__(picker)
        self._picker = picker
        self._isHover = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(140)
        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        setFont(self, 13)

    def enterEvent(self, event):
        self._isHover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._isHover = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        is_dark = isDarkTheme()
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        recording = self._picker.isRecording()
        has_error = bool(self._picker.errorText())

        if not self.isEnabled():
            bg = QColor(255, 255, 255, 8) if is_dark else QColor(0, 0, 0, 8)
            border = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 20)
            bw = 1.0
        elif has_error:
            bg = QColor(255, 255, 255, 14) if is_dark else QColor(255, 255, 255, 220)
            border = FluentSystemColor.CRITICAL_FOREGROUND.color()
            bw = 1.6
        elif recording:
            bg = QColor(themeColor().red(), themeColor().green(), themeColor().blue(), 26)
            border = themeColor()
            bw = 1.8
        elif self._isHover:
            bg = QColor(255, 255, 255, 20) if is_dark else QColor(255, 255, 255, 230)
            border = QColor(255, 255, 255, 48) if is_dark else QColor(0, 0, 0, 40)
            bw = 1.0
        else:
            bg = QColor(255, 255, 255, 14) if is_dark else QColor(255, 255, 255, 190)
            border = QColor(255, 255, 255, 32) if is_dark else QColor(0, 0, 0, 28)
            bw = 1.0

        painter.setBrush(bg)
        painter.setPen(QPen(border, bw))
        painter.drawRoundedRect(rect, 5.0, 5.0)

        if recording:
            text = self._picker.recordingText()
            fg = themeColor()
        else:
            sc = self._picker.shortcut()
            if sc:
                text = sc
                fg = QColor(255, 255, 255) if is_dark else QColor(0, 0, 0)
            else:
                text = self._picker.placeholderText()
                fg = QColor(255, 255, 255, 132) if is_dark else QColor(0, 0, 0, 122)

        if not self.isEnabled():
            fg = QColor(255, 255, 255, 92) if is_dark else QColor(0, 0, 0, 92)

        painter.setFont(self.font())
        painter.setPen(fg)
        painter.drawText(rect.adjusted(10, 0, -10, 0), int(Qt.AlignmentFlag.AlignCenter), text)

        if self.hasFocus() and self.isEnabled() and not recording:
            paint_focus_ring(painter, self, 5.0)


class ShortcutPicker(QWidget):
    """Interactive keyboard shortcut recorder with clear and cancel support.

    Click the shortcut display (or call ``startRecording()``) to capture the next
    key combination. Bare modifier presses are ignored. Pressing Escape cancels
    recording. Pressing Backspace/Delete while not recording (or clicking the clear
    button) clears the assigned shortcut.

    Signals
    -------
    shortcutChanged(str)
        Emitted with the portable shortcut string (empty string when cleared).
    keySequenceChanged(QKeySequence)
        Emitted whenever the captured ``QKeySequence`` changes.
    recordingChanged(bool)
        Emitted when recording mode starts or stops.
    """

    shortcutChanged = Signal(str)
    keySequenceChanged = Signal(QKeySequence)
    recordingChanged = Signal(bool)

    def __init__(
        self,
        shortcut: Union[str, QKeySequence] = "",
        parent: Optional[QWidget] = None,
        *,
        clearButtonVisible: bool = True,
        requireModifier: bool = False,
        validator: Optional[Callable[[QKeySequence], Optional[str]]] = None,
    ):
        super().__init__(parent=parent)
        self._sequence = QKeySequence(shortcut) if shortcut else QKeySequence()
        self._recording = False
        self._requireModifier = bool(requireModifier)
        self._validator = validator
        self._placeholderText = self.tr("Click to record shortcut")
        self._recordingText = self.tr("Press shortcut keys...")
        self._errorText = ""

        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.hBoxLayout.setSpacing(6)

        self.displayWidget = _ShortcutDisplayButton(self)
        self.clearButton = TransparentToolButton(FIF.CLOSE, self)
        self.clearButton.setFixedSize(30, 30)
        self.clearButton.setIconSize(QSize(11, 11))
        self.clearButton.setToolTip(self.tr("Clear shortcut"))
        self.clearButton.setVisible(clearButtonVisible)

        self.hBoxLayout.addWidget(self.displayWidget, 1)
        self.hBoxLayout.addWidget(self.clearButton, 0)

        self.displayWidget.clicked.connect(self.startRecording)
        self.clearButton.clicked.connect(self.clear)
        self.displayWidget.installEventFilter(self)

        self._updateClearButtonState()
        subscribe_material_surface(self, self.displayWidget.update)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def shortcut(self) -> str:
        """Return the shortcut string in portable format (empty if unset)."""
        return self._sequence.toString(QKeySequence.SequenceFormat.PortableText)

    def setShortcut(self, shortcut: Union[str, QKeySequence]):
        """Programmatically assign a shortcut string or ``QKeySequence``."""
        seq = shortcut if isinstance(shortcut, QKeySequence) else QKeySequence(str(shortcut or ""))
        self.setKeySequence(seq)

    def keySequence(self) -> QKeySequence:
        """Return the current ``QKeySequence``."""
        return QKeySequence(self._sequence)

    def setKeySequence(self, sequence: QKeySequence):
        """Programmatically assign a ``QKeySequence``."""
        seq = QKeySequence(sequence) if sequence is not None else QKeySequence()
        if seq == self._sequence:
            return
        self._sequence = seq
        self._errorText = ""
        self._updateClearButtonState()
        self.displayWidget.update()
        self.shortcutChanged.emit(self.shortcut())
        self.keySequenceChanged.emit(QKeySequence(self._sequence))

    def clear(self):
        """Clear the currently assigned shortcut and stop recording if active."""
        if self._recording:
            self.stopRecording()
        self._errorText = ""
        self.setKeySequence(QKeySequence())

    def isRecording(self) -> bool:
        """Return True while waiting for the user to press a key combination."""
        return self._recording

    def startRecording(self):
        """Enter shortcut recording mode."""
        if not self.isEnabled() or self._recording:
            return
        self._recording = True
        self._errorText = ""
        self.displayWidget.setFocus()
        self.displayWidget.update()
        self.recordingChanged.emit(True)

    def stopRecording(self):
        """Exit shortcut recording mode without modifying the current shortcut."""
        if not self._recording:
            return
        self._recording = False
        self.displayWidget.update()
        self.recordingChanged.emit(False)

    def placeholderText(self) -> str:
        """Return text shown when no shortcut is configured."""
        return self._placeholderText

    def setPlaceholderText(self, text: str):
        """Set text shown when no shortcut is configured."""
        self._placeholderText = str(text or "")
        self.displayWidget.update()

    def recordingText(self) -> str:
        """Return text shown while recording."""
        return self._recordingText

    def setRecordingText(self, text: str):
        """Set text shown while recording."""
        self._recordingText = str(text or "")
        self.displayWidget.update()

    def errorText(self) -> str:
        """Return the last validation error message, if any."""
        return self._errorText

    def setErrorText(self, text: str):
        """Set an error message displayed via error border styling."""
        self._errorText = str(text or "")
        self.displayWidget.update()

    def setValidator(self, validator: Optional[Callable[[QKeySequence], Optional[str]]]):
        """Set a callback returning an error message string to reject a shortcut, or None to accept."""
        self._validator = validator

    def setRequireModifier(self, required: bool):
        """Require at least one modifier key (Ctrl/Alt/Shift/Meta) when recording."""
        self._requireModifier = bool(required)

    def requireModifier(self) -> bool:
        """Return whether a modifier key is required when recording."""
        return self._requireModifier

    def setClearButtonVisible(self, visible: bool):
        """Show or hide the trailing clear button."""
        self.clearButton.setVisible(bool(visible))

    def _updateClearButtonState(self):
        self.clearButton.setEnabled(self.isEnabled() and not self._sequence.isEmpty())

    def _formatRecordedEvent(self, event: QKeyEvent) -> Optional[QKeySequence]:
        key = event.key()
        if key in _BARE_MODIFIER_KEYS:
            return None
        mods = event.modifiers() & (
            Qt.KeyboardModifier.ControlModifier
            | Qt.KeyboardModifier.ShiftModifier
            | Qt.KeyboardModifier.AltModifier
            | Qt.KeyboardModifier.MetaModifier
        )
        if self._requireModifier and mods == Qt.KeyboardModifier.NoModifier:
            return None
        combined = mods.value | int(key)
        seq = QKeySequence(combined)
        return None if seq.isEmpty() else seq

    def eventFilter(self, obj, event):
        if obj is self.displayWidget:
            if event.type() == QEvent.Type.KeyPress:
                return self._handleDisplayKeyPress(event)
            if event.type() == QEvent.Type.FocusOut and self._recording:
                self.stopRecording()
        return super().eventFilter(obj, event)

    def _handleDisplayKeyPress(self, event: QKeyEvent) -> bool:
        if not self.isEnabled():
            return False

        key = event.key()
        if self._recording:
            if key == Qt.Key.Key_Escape and event.modifiers() == Qt.KeyboardModifier.NoModifier:
                self.stopRecording()
                return True

            seq = self._formatRecordedEvent(event)
            if seq is None:
                return True

            if self._validator is not None:
                err = self._validator(seq)
                if err:
                    self._errorText = str(err)
                    self.stopRecording()
                    self.displayWidget.update()
                    return True

            self._errorText = ""
            self.stopRecording()
            self.setKeySequence(seq)
            return True

        # Not recording
        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            self.clear()
            return True
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.startRecording()
            return True
        return False

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.displayWidget.setEnabled(self.isEnabled())
            if not self.isEnabled() and self._recording:
                self.stopRecording()
            self._updateClearButtonState()
            self.displayWidget.update()


class ShortcutDialog(MessageBoxBase):
    """Modal Fluent dialog hosting a ``ShortcutPicker`` for assigning a shortcut."""

    shortcutChanged = Signal(str)

    def __init__(
        self,
        title: str = "Set Shortcut",
        content: str = "Press the key combination you want to assign.",
        shortcut: Union[str, QKeySequence] = "",
        parent: Optional[QWidget] = None,
        *,
        requireModifier: bool = False,
        validator: Optional[Callable[[QKeySequence], Optional[str]]] = None,
    ):
        super().__init__(parent=parent)
        self.titleLabel = QLabel(title, self.widget)
        self.contentLabel = QLabel(content, self.widget)
        self.contentLabel.setWordWrap(True)

        self.shortcutPicker = ShortcutPicker(
            shortcut,
            self.widget,
            requireModifier=requireModifier,
            validator=validator,
        )
        self.errorLabel = QLabel("", self.widget)
        self.errorLabel.setStyleSheet(
            f"color: {FluentSystemColor.CRITICAL_FOREGROUND.color().name()};"
        )
        self.errorLabel.hide()

        setFont(self.titleLabel, 18)
        setFont(self.contentLabel, 13)
        setFont(self.errorLabel, 12)

        self.viewLayout.addWidget(self.titleLabel)
        self.viewLayout.addWidget(self.contentLabel)
        self.viewLayout.addWidget(self.shortcutPicker)
        self.viewLayout.addWidget(self.errorLabel)
        self.widget.setMinimumWidth(360)

        self.shortcutPicker.shortcutChanged.connect(self._onShortcutChanged)

    def _onShortcutChanged(self, text: str):
        self.errorLabel.clear()
        self.errorLabel.hide()
        self.shortcutChanged.emit(text)

    def shortcut(self) -> str:
        """Return the shortcut string currently held in the picker."""
        return self.shortcutPicker.shortcut()

    def setShortcut(self, shortcut: Union[str, QKeySequence]):
        """Set the shortcut displayed inside the dialog picker."""
        self.shortcutPicker.setShortcut(shortcut)

    def keySequence(self) -> QKeySequence:
        """Return the ``QKeySequence`` currently held in the picker."""
        return self.shortcutPicker.keySequence()

    def setKeySequence(self, sequence: QKeySequence):
        """Set the ``QKeySequence`` displayed inside the dialog picker."""
        self.shortcutPicker.setKeySequence(sequence)

    def clear(self):
        """Clear the shortcut inside the dialog."""
        self.shortcutPicker.clear()

    def validate(self) -> bool:
        """Validate the current shortcut before accepting the dialog."""
        err = self.shortcutPicker.errorText()
        if err:
            self.errorLabel.setText(err)
            self.errorLabel.show()
            return False
        self.errorLabel.hide()
        return True
