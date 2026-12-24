# coding:utf-8
"""PathPicker input supporting file/folder/save modes, validation, eliding, and injectable dialogs."""
from enum import Enum
import os
from typing import Callable, Optional, Tuple, Union

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.icon import FluentIcon as FIF
from ._m3_utils import drawFocusRing, elideText, isQtValid, paintIcon


class PathMode(Enum):
    """Supported PathPicker dialog and validation modes."""

    FILE = "file"
    FOLDER = "folder"
    SAVE = "save"


_MODE_ALIASES = {
    "file": PathMode.FILE,
    "open": PathMode.FILE,
    "folder": PathMode.FOLDER,
    "dir": PathMode.FOLDER,
    "directory": PathMode.FOLDER,
    "save": PathMode.SAVE,
}

_MODE_BROWSE_ACCESSIBLE = {
    PathMode.FILE: "浏览文件",
    PathMode.FOLDER: "浏览文件夹",
    PathMode.SAVE: "选择保存位置",
}

DialogHandler = Callable[[QWidget, PathMode, str, str, str], str]


def _normalizeMode(mode: Union[PathMode, str]) -> PathMode:
    if isinstance(mode, PathMode):
        return mode
    if isinstance(mode, str):
        key = mode.strip().lower()
        if key in _MODE_ALIASES:
            return _MODE_ALIASES[key]
    raise ValueError(f"Unsupported PathMode: {mode!r}")


class _PathInputFrame(QWidget):
    """Themed rounded container for PathPicker input + optional clear button."""

    def __init__(self, owner: "PathPicker", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._owner = owner
        self._focused = False
        self._error = False

    def setFocused(self, focused: bool):
        focused = bool(focused)
        if focused != self._focused:
            self._focused = focused
            self.update()

    def setError(self, error: bool):
        error = bool(error)
        if error != self._error:
            self._error = error
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        enabled = self.isEnabled() and self._owner.isEnabled()
        radius = float(designMetric("controlRadius", self._owner, 4))
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        bg = semanticColor(
            SemanticColor.BG_SURFACE if enabled else SemanticColor.BG_DISABLED,
            widget=self._owner,
        )
        if not enabled:
            border = semanticColor(SemanticColor.BORDER_DISABLED, widget=self._owner)
        elif self._error:
            border = semanticColor(SemanticColor.ERROR, widget=self._owner)
        elif self._focused:
            border = semanticColor(SemanticColor.FOCUS_RING, widget=self._owner)
        else:
            border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self._owner)

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        if self._focused and enabled:
            ring_color = semanticColor(
                SemanticColor.ERROR if self._error else SemanticColor.FOCUS_RING,
                widget=self._owner,
            )
            drawFocusRing(painter, QRectF(self.rect()), radius, self._owner, color=ring_color)


class _PathLineEdit(QLineEdit):
    """LineEdit that preserves the full path in text() while painting middle-elided text when unfocused."""

    def __init__(self, picker: "PathPicker", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._picker = picker
        self._isElided = False
        self.setFrame(False)
        self.setStyleSheet("QLineEdit { background: transparent; border: none; padding: 0px; }")
        self.setFocusPolicy(Qt.StrongFocus)

    def isElided(self) -> bool:
        return self._isElided

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self._picker._onEditFocusChanged(True)
        self.update()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._picker._onEditFocusChanged(False)
        if self.isModified():
            self._picker._onEditSubmitted()
        self.update()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._picker._onEditSubmitted()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        text = self.text()
        if not self.hasFocus() and text:
            avail = max(0, self.width() - 4)
            display, elided = elideText(self, text, avail, Qt.ElideMiddle)
            self._isElided = elided
            if elided:
                painter = QPainter(self)
                painter.setFont(self.font())
                fg = semanticColor(
                    SemanticColor.TEXT_PRIMARY if self.isEnabled() else SemanticColor.TEXT_DISABLED,
                    widget=self._picker,
                )
                painter.setPen(fg)
                painter.drawText(QRectF(0, 0, self.width(), self.height()), Qt.AlignVCenter | Qt.AlignLeft, display)
                return
        else:
            avail = max(0, self.width() - 4)
            _d, self._isElided = elideText(self, text, avail, Qt.ElideMiddle)
        super().paintEvent(event)


class _IconActionButton(QAbstractButton):
    """Themed focusable icon/text button used for clear and browse actions."""

    def __init__(self, owner: "PathPicker", icon, text: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._owner = owner
        self._icon = icon
        self._text = text
        self._hovered = False
        self._drawBorder = bool(text)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.update()
        super().focusOutEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            event.accept()
            self.click()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        enabled = self.isEnabled() and self._owner.isEnabled()
        radius = float(designMetric("controlRadius", self._owner, 4))
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        if self._drawBorder:
            if not enabled:
                bg = semanticColor(SemanticColor.BG_DISABLED, widget=self._owner)
                border = semanticColor(SemanticColor.BORDER_DISABLED, widget=self._owner)
            elif self.isDown():
                bg = semanticColor(SemanticColor.BG_PRESSED, widget=self._owner)
                border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self._owner)
            elif self._hovered:
                bg = semanticColor(SemanticColor.BG_HOVER, widget=self._owner)
                border = semanticColor(SemanticColor.BORDER_STRONG, widget=self._owner)
            else:
                bg = semanticColor(SemanticColor.BG_SURFACE, widget=self._owner)
                border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self._owner)
            painter.setPen(QPen(border, 1.0))
            painter.setBrush(bg)
            painter.drawRoundedRect(rect, radius, radius)
        elif enabled and (self.isDown() or self._hovered):
            bg = semanticColor(
                SemanticColor.BG_PRESSED if self.isDown() else SemanticColor.BG_HOVER,
                widget=self._owner,
            )
            painter.setPen(Qt.NoPen)
            painter.setBrush(bg)
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 3, 3)

        fg = semanticColor(
            SemanticColor.TEXT_PRIMARY if enabled else SemanticColor.TEXT_DISABLED,
            widget=self._owner,
        )
        icon_size = float(designMetric("iconSize", self._owner, 16))
        cy = self.height() / 2.0

        if self._text:
            pad_x = float(designMetric("inputPaddingX", self._owner, 10))
            gap = float(designMetric("spacing", self._owner, 8)) * 0.6
            if self._icon is not None:
                icon_rect = QRectF(pad_x, cy - icon_size / 2.0, icon_size, icon_size)
                paintIcon(self._icon, painter, icon_rect, color=fg, enabled=enabled)
                tx = pad_x + icon_size + gap
            else:
                tx = pad_x
            painter.setFont(self.font())
            painter.setPen(fg)
            painter.drawText(
                QRectF(tx, 0, max(0.0, self.width() - tx - pad_x), self.height()),
                Qt.AlignVCenter | Qt.AlignLeft,
                self._text,
            )
        elif self._icon is not None:
            s = min(icon_size, min(self.width(), self.height()) * 0.65)
            icon_rect = QRectF((self.width() - s) / 2.0, (self.height() - s) / 2.0, s, s)
            paintIcon(self._icon, painter, icon_rect, color=fg, enabled=enabled)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self._owner)

    def sizeHint(self) -> QSize:
        h = int(designMetric("controlHeight", self._owner, 32))
        if not self._text:
            return QSize(max(20, h - 8), max(20, h - 8))
        pad_x = int(designMetric("inputPaddingX", self._owner, 10))
        icon_size = int(designMetric("iconSize", self._owner, 16))
        gap = int(designMetric("spacing", self._owner, 8) * 0.6)
        tw = self.fontMetrics().horizontalAdvance(self._text)
        return QSize(pad_x * 2 + (icon_size + gap if self._icon is not None else 0) + tw, h)


class PathPicker(QWidget):
    """Fluent path input supporting file, folder, and save modes with inline validation."""

    pathChanged = Signal(str)
    pathSubmitted = Signal(str)
    validationErrorChanged = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        mode: Union[PathMode, str] = PathMode.FILE,
        path: str = "",
        filter: str = "",
        placeholder: str = "",
        caption: str = "",
        directory: str = "",
        readOnly: bool = False,
        clearable: bool = True,
        browseButtonVisible: bool = True,
        validateOnChange: bool = False,
        mustExist: Optional[bool] = None,
        required: bool = False,
        dialogHandler: Optional[DialogHandler] = None,
    ):
        super().__init__(parent=parent)
        self._mode = _normalizeMode(mode)
        self._filter = filter or ""
        self._caption = caption or ""
        self._directory = directory or ""
        self._clearable = bool(clearable)
        self._browseVisible = bool(browseButtonVisible)
        self._browseEnabled = True
        self._validateOnChange = bool(validateOnChange)
        self._mustExist = mustExist
        self._required = bool(required)
        self._dialogHandler = dialogHandler
        self._errorMessage = ""
        self._explicitAccessibleName: Optional[str] = None
        self._lastEmittedPath = ""

        self._outerLayout = QVBoxLayout(self)
        self._outerLayout.setContentsMargins(0, 0, 0, 0)
        self._outerLayout.setSpacing(2)

        self._rowLayout = QHBoxLayout()
        self._rowLayout.setContentsMargins(0, 0, 0, 0)

        self._frame = _PathInputFrame(self, self)
        self._frameLayout = QHBoxLayout(self._frame)
        self._frameLayout.setContentsMargins(10, 0, 4, 0)
        self._frameLayout.setSpacing(4)

        self._lineEdit = _PathLineEdit(self, self._frame)
        self._lineEdit.setPlaceholderText(placeholder)
        self._lineEdit.textChanged.connect(self._onLineEditChanged)

        self._clearButton = _IconActionButton(self, FIF.CLOSE, "", self._frame)
        self._clearButton.setAccessibleName("清除路径")
        self._clearButton.setToolTip("清除路径")
        self._clearButton.clicked.connect(self.clear)
        self._clearButton.hide()

        self._frameLayout.addWidget(self._lineEdit, 1)
        self._frameLayout.addWidget(self._clearButton, 0)

        self.browseButton = _IconActionButton(self, FIF.FOLDER, "浏览", self)
        self.browseButton.clicked.connect(self.openDialog)

        self._rowLayout.addWidget(self._frame, 1)
        self._rowLayout.addWidget(self.browseButton, 0)

        self._errorLabel = QLabel(self)
        self._errorLabel.setWordWrap(True)
        self._errorLabel.hide()

        self._outerLayout.addLayout(self._rowLayout)
        self._outerLayout.addWidget(self._errorLabel)

        self.setFocusProxy(self._lineEdit)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        designTokens.subscribe(self, self._onTokensChanged)
        self.setReadOnly(readOnly)
        self._applyMetrics()
        self._applyColors()
        self._syncAccessibleNames()
        self._syncControls()

        if path:
            self.setPath(path, validate=validateOnChange)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def lineEdit(self) -> QLineEdit:
        return self._lineEdit

    def clearButton(self) -> QAbstractButton:
        return self._clearButton

    def mode(self) -> PathMode:
        return self._mode

    def setMode(self, mode: Union[PathMode, str]):
        m = _normalizeMode(mode)
        if m == self._mode:
            return
        self._mode = m
        self._syncAccessibleNames()
        self._syncControls()
        if self._validateOnChange or self._errorMessage:
            self.validate()

    def path(self) -> str:
        return self._lineEdit.text()

    def setPath(self, path: str, validate: Optional[bool] = None):
        value = "" if path is None else str(path)
        prev = self._lastEmittedPath
        self._lineEdit.blockSignals(True)
        self._lineEdit.setText(value)
        self._lineEdit.setModified(False)
        self._lineEdit.blockSignals(False)
        self._lastEmittedPath = value
        self._updateToolTip()
        self._syncControls()
        if value != prev:
            self.pathChanged.emit(value)
        if validate is True:
            self.validate()
        elif validate is False:
            self.clearError()
        elif self._validateOnChange or self._errorMessage:
            self.validate()

    def filter(self) -> str:
        return self._filter

    def setFilter(self, nameFilter: str):
        self._filter = "" if nameFilter is None else str(nameFilter)

    def caption(self) -> str:
        return self._caption

    def setCaption(self, caption: str):
        self._caption = "" if caption is None else str(caption)

    def directory(self) -> str:
        return self._directory

    def setDirectory(self, directory: str):
        self._directory = "" if directory is None else str(directory)

    def placeholderText(self) -> str:
        return self._lineEdit.placeholderText()

    def setPlaceholderText(self, text: str):
        self._lineEdit.setPlaceholderText("" if text is None else str(text))

    def isReadOnly(self) -> bool:
        return self._lineEdit.isReadOnly()

    def setReadOnly(self, readOnly: bool):
        self._lineEdit.setReadOnly(bool(readOnly))
        self._syncControls()
        self._frame.update()

    def isClearable(self) -> bool:
        return self._clearable

    def setClearable(self, clearable: bool):
        self._clearable = bool(clearable)
        self._syncControls()

    def isBrowseButtonVisible(self) -> bool:
        return self._browseVisible

    def setBrowseButtonVisible(self, visible: bool):
        self._browseVisible = bool(visible)
        self._syncControls()

    def isBrowseButtonEnabled(self) -> bool:
        return self._browseEnabled

    def setBrowseButtonEnabled(self, enabled: bool):
        self._browseEnabled = bool(enabled)
        self._syncControls()

    def setValidateOnChange(self, enabled: bool):
        self._validateOnChange = bool(enabled)

    def setMustExist(self, mustExist: Optional[bool]):
        self._mustExist = mustExist
        if self._validateOnChange or self._errorMessage:
            self.validate()

    def setRequired(self, required: bool):
        self._required = bool(required)
        if self._validateOnChange or self._errorMessage:
            self.validate()

    def setDialogHandler(self, handler: Optional[DialogHandler]):
        """Inject a custom dialog callback `(parent, mode, directory, caption, nameFilter) -> str`."""
        self._dialogHandler = handler

    def clear(self):
        if not self.isEnabled() or self.isReadOnly():
            return
        self.setPath("", validate=self._required)

    def openDialog(self) -> str:
        """Open file/folder/save dialog via injected handler or QFileDialog."""
        if not self.isEnabled() or self.isReadOnly() or not self._browseEnabled:
            return ""
        start_dir = self._directory
        cur = self.path().strip()
        if cur:
            if os.path.isdir(cur):
                start_dir = cur
            else:
                parent = os.path.dirname(cur)
                if parent and os.path.isdir(parent):
                    start_dir = parent
                elif not start_dir:
                    start_dir = cur

        caption = self._caption or _MODE_BROWSE_ACCESSIBLE[self._mode]
        if self._dialogHandler is not None:
            selected = self._dialogHandler(self, self._mode, start_dir, caption, self._filter)
        else:
            if self._mode == PathMode.FILE:
                selected, _ = QFileDialog.getOpenFileName(self, caption, start_dir, self._filter)
            elif self._mode == PathMode.FOLDER:
                selected = QFileDialog.getExistingDirectory(self, caption, start_dir)
            else:
                selected, _ = QFileDialog.getSaveFileName(self, caption, start_dir, self._filter)

        selected = "" if not selected else str(selected)
        if selected:
            self.setPath(selected, validate=True)
            if not self.isError():
                self.pathSubmitted.emit(selected)
        return selected

    def validate(self) -> Tuple[bool, str]:
        """Validate current path against mode, existence, and required rules."""
        p = self.path().strip()
        if not p:
            if self._required:
                msg = "请选择路径"
                self._setError(msg)
                return False, msg
            self._setError("")
            return True, ""

        must_exist = self._mustExist if self._mustExist is not None else (self._mode != PathMode.SAVE)
        if self._mode == PathMode.FILE:
            if must_exist and not os.path.exists(p):
                msg = "文件不存在"
                self._setError(msg)
                return False, msg
            if os.path.exists(p) and not os.path.isfile(p):
                msg = "路径不是文件"
                self._setError(msg)
                return False, msg
        elif self._mode == PathMode.FOLDER:
            if must_exist and not os.path.exists(p):
                msg = "文件夹不存在"
                self._setError(msg)
                return False, msg
            if os.path.exists(p) and not os.path.isdir(p):
                msg = "路径不是文件夹"
                self._setError(msg)
                return False, msg
        else:  # SAVE
            if os.path.exists(p) and os.path.isdir(p):
                msg = "不能选择已有文件夹作为保存路径"
                self._setError(msg)
                return False, msg
            if must_exist and not os.path.exists(p):
                msg = "目标路径不存在"
                self._setError(msg)
                return False, msg
            parent = os.path.dirname(p)
            if parent and not os.path.isdir(parent):
                msg = "目标文件夹不存在"
                self._setError(msg)
                return False, msg

        self._setError("")
        return True, ""

    def isError(self) -> bool:
        return bool(self._errorMessage)

    def errorMessage(self) -> str:
        return self._errorMessage

    def clearError(self):
        self._setError("")

    def setAccessibleName(self, name: str):
        self._explicitAccessibleName = name if name else None
        self._syncAccessibleNames()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _onLineEditChanged(self, text: str):
        self._lastEmittedPath = text
        self._updateToolTip()
        self._syncControls()
        self.pathChanged.emit(text)
        if self._validateOnChange:
            self.validate()

    def _onEditSubmitted(self):
        if not self.isEnabled() or self.isReadOnly():
            return
        self._lineEdit.setModified(False)
        self.validate()
        self.pathSubmitted.emit(self.path())

    def _onEditFocusChanged(self, focused: bool):
        self._frame.setFocused(focused)

    def _setError(self, message: str):
        message = "" if message is None else str(message)
        changed = message != self._errorMessage
        self._errorMessage = message
        self._frame.setError(bool(message))
        self._errorLabel.setText(message)
        self._errorLabel.setVisible(bool(message))
        self.updateGeometry()
        if changed:
            self.validationErrorChanged.emit(message)

    def _updateToolTip(self):
        text = self.path()
        self._lineEdit.setToolTip(text)
        self.setToolTip(text if text else "")

    def _syncControls(self):
        enabled = self.isEnabled()
        ro = self.isReadOnly()
        self._clearButton.setVisible(self._clearable and bool(self.path()) and enabled and not ro)
        self._clearButton.setEnabled(enabled and not ro)
        self.browseButton.setVisible(self._browseVisible)
        self.browseButton.setEnabled(enabled and not ro and self._browseEnabled)

    def _syncAccessibleNames(self):
        base = self._explicitAccessibleName or "路径选择"
        super().setAccessibleName(base)
        self._lineEdit.setAccessibleName(base)
        self.browseButton.setAccessibleName(_MODE_BROWSE_ACCESSIBLE[self._mode])

    # ------------------------------------------------------------------
    # Design tokens sync
    # ------------------------------------------------------------------
    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applyMetrics()
        self._applyColors()
        self._frame.update()
        self.browseButton.update()

    def _applyMetrics(self):
        h = int(designMetric("controlHeight", self, 32))
        font_size = int(designMetric("inputFontSize", self, 13))
        pad_x = int(designMetric("inputPaddingX", self, 10))
        spacing = int(designMetric("spacing", self, 8))
        err_size = int(designMetric("errorFontSize", self, 12))

        self._rowLayout.setSpacing(spacing)
        self._frame.setFixedHeight(h)
        self._frameLayout.setContentsMargins(pad_x, 0, 4, 0)
        self._lineEdit.setFont(getFont(font_size))
        self._errorLabel.setFont(getFont(err_size))
        btn_side = max(18, h - 8)
        self._clearButton.setFixedSize(btn_side, btn_side)
        self.browseButton.setFont(getFont(font_size))
        self.browseButton.setFixedHeight(h)
        self.browseButton.updateGeometry()
        self.updateGeometry()

    def _applyColors(self):
        enabled = self.isEnabled()
        fg = semanticColor(
            SemanticColor.TEXT_PRIMARY if enabled else SemanticColor.TEXT_DISABLED,
            widget=self,
        )
        pal = self._lineEdit.palette()
        pal.setColor(self._lineEdit.foregroundRole(), fg)
        pal.setColor(pal.ColorRole.PlaceholderText, semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self._lineEdit.setPalette(pal)

        e_pal = self._errorLabel.palette()
        e_pal.setColor(self._errorLabel.foregroundRole(), semanticColor(SemanticColor.ERROR, widget=self))
        self._errorLabel.setPalette(e_pal)
        self._frame.update()
        self.browseButton.update()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange and hasattr(self, "_frame"):
            self._syncControls()
            self._applyColors()
        elif event.type() == QEvent.ParentChange and hasattr(self, "_frame"):
            self._onTokensChanged()

    def sizeHint(self) -> QSize:
        h = int(designMetric("controlHeight", self, 32))
        extra_h = self._errorLabel.sizeHint().height() + 2 if self._errorLabel.isVisible() else 0
        return QSize(320, h + extra_h)
