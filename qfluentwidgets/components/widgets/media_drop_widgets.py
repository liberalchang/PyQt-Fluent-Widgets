# coding:utf-8
"""Fluent drag-and-drop file and folder picker widgets."""
import os
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

from PySide6.QtCore import QEvent, QMimeData, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QKeyEvent,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import SemanticColor, designMetric, semanticColor
from ...common.font import getFont
from ...common.icon import FluentIcon as FIF
from ...common.material_surface import subscribe_material_surface
from ._m3_utils import blendColors, drawFocusRing, elideText, paintIcon
from .button import PushButton, TransparentToolButton
from .label import CaptionLabel

DialogHandler = Callable[[QWidget, str, str, str], List[str]]


def _normalize_extensions(extensions: Optional[Iterable[str]]) -> Tuple[str, ...]:
    if not extensions:
        return ()
    result: List[str] = []
    for ext in extensions:
        if not ext:
            continue
        cleaned = str(ext).strip().lower()
        if not cleaned:
            continue
        if cleaned.startswith("*."):
            cleaned = cleaned[1:]
        elif not cleaned.startswith("."):
            cleaned = "." + cleaned
        if cleaned not in result:
            result.append(cleaned)
    return tuple(result)


def _extract_local_paths(mime: Optional[QMimeData]) -> List[str]:
    if mime is None or not mime.hasUrls():
        return []
    paths: List[str] = []
    for url in mime.urls():
        if not url.isLocalFile() or not url.toLocalFile():
            return []
        paths.append(os.path.normpath(url.toLocalFile()))
    return paths


def _build_file_dialog_filter(extensions: Tuple[str, ...], explicit_filter: str) -> str:
    if explicit_filter:
        return explicit_filter
    if not extensions:
        return "All Files (*)"
    patterns = " ".join(f"*{ext}" for ext in extensions)
    return f"Supported Files ({patterns});;All Files (*)"


class _DropZoneBase(QFrame):
    """Shared Fluent drag-and-drop and browse base for file/folder pickers."""

    rejected = Signal(list)
    cleared = Signal()

    def __init__(
        self,
        *,
        is_folder: bool,
        is_multi: bool,
        parent: Optional[QWidget] = None,
        title: str = "",
        description: str = "",
        button_text: str = "",
    ):
        super().__init__(parent)
        self._isFolder = bool(is_folder)
        self._isMulti = bool(is_multi)
        self._paths: List[str] = []
        self._allowedExtensions: Tuple[str, ...] = ()
        self._fileFilter = ""
        self._startDirectory = ""
        self._dialogTitle = ""
        self._dialogHandler: Optional[DialogHandler] = None
        self._maxItems = 0  # 0 means unlimited for multi mode
        self._appendMode = True
        self._clearButtonVisible = True
        self._dragState = "none"  # "none" | "valid" | "invalid"
        self._hovered = False

        self._titleText = title
        self._descriptionText = description
        self._buttonText = button_text or self.tr("Browse")

        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setMinimumSize(220, 136)

        self._rootLayout = QVBoxLayout(self)
        self._rootLayout.setContentsMargins(16, 16, 16, 14)
        self._rootLayout.setSpacing(6)
        self._rootLayout.addStretch(1)

        # Space reserved for custom painted icon + title + description + preview
        self._itemsLayout = QVBoxLayout()
        self._itemsLayout.setContentsMargins(0, 0, 0, 0)
        self._itemsLayout.setSpacing(2)
        self._rootLayout.addLayout(self._itemsLayout)

        self._actionsLayout = QHBoxLayout()
        self._actionsLayout.setContentsMargins(0, 2, 0, 0)
        self._actionsLayout.setSpacing(8)
        self._actionsLayout.addStretch(1)

        self.browseButton = PushButton(self._buttonText, self)
        self.browseButton.setIcon(FIF.FOLDER_ADD if self._isFolder else FIF.DOCUMENT)
        self.browseButton.clicked.connect(self.browse)
        self._actionsLayout.addWidget(self.browseButton)

        self.clearButton = TransparentToolButton(FIF.DELETE, self)
        self.clearButton.setToolTip(self.tr("Clear selection"))
        self.clearButton.setFixedSize(32, 32)
        self.clearButton.clicked.connect(self.clear)
        self.clearButton.setVisible(False)
        self._actionsLayout.addWidget(self.clearButton)

        self._actionsLayout.addStretch(1)
        self._rootLayout.addLayout(self._actionsLayout)

        self._hintLabel = CaptionLabel("", self)
        self._hintLabel.setAlignment(Qt.AlignCenter)
        self._hintLabel.setVisible(False)
        self._rootLayout.addWidget(self._hintLabel)

        subscribe_material_surface(self, self._onThemeChanged)
        self._updateActionState()

    def _onThemeChanged(self):
        self.update()

    # --- Public configuration API ---

    def title(self) -> str:
        """Return the primary headline displayed in the drop zone."""
        return self._titleText

    def setTitle(self, title: str):
        """Set the primary headline displayed in the drop zone."""
        self._titleText = str(title)
        self.update()

    def description(self) -> str:
        """Return the secondary description text."""
        return self._descriptionText

    def setDescription(self, description: str):
        """Set the secondary description text."""
        self._descriptionText = str(description)
        self.update()

    def buttonText(self) -> str:
        """Return the browse button text."""
        return self._buttonText

    def setButtonText(self, text: str):
        """Set the browse button text."""
        self._buttonText = str(text)
        self.browseButton.setText(self._buttonText)
        self.update()

    def startDirectory(self) -> str:
        """Return the initial directory for the browse dialog."""
        return self._startDirectory

    def setStartDirectory(self, directory: str):
        """Set the initial directory for the browse dialog."""
        self._startDirectory = str(directory or "")

    def dialogTitle(self) -> str:
        """Return the browse dialog window title."""
        return self._dialogTitle

    def setDialogTitle(self, title: str):
        """Set the browse dialog window title."""
        self._dialogTitle = str(title or "")

    def setDialogHandler(self, handler: Optional[DialogHandler]):
        """Inject a custom dialog handler `(parent, title, start_dir, file_filter) -> List[str]`."""
        self._dialogHandler = handler

    def isClearButtonVisible(self) -> bool:
        """Return whether the clear action button is enabled when items exist."""
        return self._clearButtonVisible

    def setClearButtonVisible(self, visible: bool):
        """Show or hide the clear button when items are selected."""
        self._clearButtonVisible = bool(visible)
        self._updateActionState()

    def _setHint(self, text: str):
        self._hintLabel.setText(text)
        self._hintLabel.setVisible(bool(text))

    # --- Validation ---

    def _isPathValid(self, path: str) -> bool:
        if not path:
            return False
        norm = os.path.normpath(path)
        if self._isFolder:
            return os.path.isdir(norm)
        if not os.path.isfile(norm):
            return False
        if self._allowedExtensions:
            ext = os.path.splitext(norm)[1].lower()
            return ext in self._allowedExtensions
        return True

    def _partitionPaths(self, raw_paths: Sequence[str]) -> Tuple[List[str], List[str]]:
        valid: List[str] = []
        invalid: List[str] = []
        seen = set()
        for raw in raw_paths:
            if not raw:
                continue
            norm = os.path.normpath(str(raw))
            key = os.path.normcase(norm)
            if self._isPathValid(norm):
                if key not in seen:
                    seen.add(key)
                    valid.append(norm)
            else:
                invalid.append(norm)
        return valid, invalid

    # --- Selection mutation ---

    def _applyPaths(self, incoming: Sequence[str], *, replace: bool) -> List[str]:
        valid, invalid = self._partitionPaths(incoming)
        if invalid:
            self.rejected.emit(invalid)
            self._setHint(
                self.tr("Ignored invalid items ({0})").format(len(invalid))
            )
        else:
            self._setHint("")

        if not valid:
            self.update()
            return []

        if self._isMulti:
            if replace:
                merged: List[str] = list(valid)
            else:
                merged = list(self._paths)
                existing_keys = {os.path.normcase(p) for p in merged}
                for p in valid:
                    k = os.path.normcase(p)
                    if k not in existing_keys:
                        existing_keys.add(k)
                        merged.append(p)
            if self._maxItems > 0:
                merged = merged[: self._maxItems]
            changed = merged != self._paths
            self._paths = merged
        else:
            chosen = [valid[0]]
            changed = chosen != self._paths
            self._paths = chosen

        self._updateActionState()
        self.update()
        if changed:
            self._emitSelectionChanged()
        return list(self._paths)

    def _emitSelectionChanged(self):
        raise NotImplementedError

    def clear(self):
        """Clear all currently selected paths."""
        if not self._paths:
            self._setHint("")
            self.update()
            return
        self._paths = []
        self._setHint("")
        self._updateActionState()
        self.update()
        self.cleared.emit()
        self._emitSelectionChanged()

    def _updateActionState(self):
        has_items = bool(self._paths)
        self.clearButton.setVisible(self._clearButtonVisible and has_items)
        self.clearButton.setEnabled(self.isEnabled() and has_items)
        self.browseButton.setEnabled(self.isEnabled())

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange:
            self._updateActionState()
            if not self.isEnabled():
                self._dragState = "none"
                self._hovered = False
            self.update()

    # --- Browse ---

    def _defaultDialogTitle(self) -> str:
        if self._dialogTitle:
            return self._dialogTitle
        if self._isFolder:
            return self.tr("Select folders") if self._isMulti else self.tr("Select a folder")
        return self.tr("Select files") if self._isMulti else self.tr("Select a file")

    def _invokeDialog(self) -> List[str]:
        title = self._defaultDialogTitle()
        start_dir = self._startDirectory or (os.path.dirname(self._paths[0]) if self._paths else "")
        flt = _build_file_dialog_filter(self._allowedExtensions, self._fileFilter)

        if self._dialogHandler is not None:
            result = self._dialogHandler(self, title, start_dir, flt)
            if isinstance(result, str):
                return [result] if result else []
            return list(result or [])

        if self._isFolder:
            if self._isMulti:
                dialog = QFileDialog(self, title, start_dir)
                dialog.setFileMode(QFileDialog.Directory)
                dialog.setOption(QFileDialog.ShowDirsOnly, True)
                dialog.setOption(QFileDialog.DontUseNativeDialog, True)
                # Enable multi-selection on the inner item views if present
                from PySide6.QtWidgets import QAbstractItemView
                for view in dialog.findChildren(QAbstractItemView):
                    view.setSelectionMode(QAbstractItemView.ExtendedSelection)
                if dialog.exec():
                    return list(dialog.selectedFiles())
                return []
            chosen = QFileDialog.getExistingDirectory(self, title, start_dir)
            return [chosen] if chosen else []

        if self._isMulti:
            files, _ = QFileDialog.getOpenFileNames(self, title, start_dir, flt)
            return list(files)
        chosen, _ = QFileDialog.getOpenFileName(self, title, start_dir, flt)
        return [chosen] if chosen else []

    def browse(self) -> List[str]:
        """Open the browse dialog (or injected handler) and apply selected paths."""
        if not self.isEnabled():
            return []
        selected = self._invokeDialog()
        if not selected:
            return []
        replace = (not self._isMulti) or (not self._appendMode)
        return self._applyPaths(selected, replace=replace)

    # --- Drag & Drop ---

    def _classifyMime(self, mime: Optional[QMimeData]) -> str:
        paths = _extract_local_paths(mime)
        if not paths:
            return "invalid"
        valid, _invalid = self._partitionPaths(paths)
        return "valid" if valid else "invalid"

    def dragEnterEvent(self, event: QDragEnterEvent):
        self.dragMoveEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent):
        if not self.isEnabled() or not (event.possibleActions() & Qt.CopyAction):
            event.ignore()
            return
        state = self._classifyMime(event.mimeData())
        if state != self._dragState:
            self._dragState = state
            self.update()
        if state == "valid":
            event.setDropAction(Qt.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self._dragState = "none"
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self._dragState = "none"
        self.update()
        # A picker only reads paths. Reporting Move can make the source delete items.
        if not self.isEnabled() or not (event.possibleActions() & Qt.CopyAction):
            event.ignore()
            return
        paths = _extract_local_paths(event.mimeData())
        if not paths:
            self.update()
            event.ignore()
            return
        replace = (not self._isMulti) or (not self._appendMode)
        applied = self._applyPaths(paths, replace=replace)
        if applied:
            event.setDropAction(Qt.CopyAction)
            event.accept()
        else:
            event.ignore()

    # --- Mouse & Keyboard ---

    def enterEvent(self, event):
        if self.isEnabled():
            self._hovered = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton and self.isEnabled():
            self.browse()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if not self.isEnabled():
            event.ignore()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.browse()
            event.accept()
            return
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self._paths:
            self.clear()
            event.accept()
            return
        super().keyPressEvent(event)

    # --- Painting ---

    def sizeHint(self) -> QSize:
        base_h = 160 if not self._isMulti else 176
        if self._paths:
            extra = min(4, len(self._paths)) * 18
            base_h = max(base_h, 152 + extra)
        return QSize(340, base_h)

    def _summaryText(self) -> str:
        if not self._paths:
            return ""
        if len(self._paths) == 1:
            return self._paths[0]
        return self.tr("{0} items selected").format(len(self._paths))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)

        enabled = self.isEnabled()
        radius = float(designMetric("cardRadius", self, 8))
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)

        accent = semanticColor(SemanticColor.ACCENT, widget=self)
        error_color = semanticColor(SemanticColor.ERROR, widget=self)
        surface = semanticColor(
            SemanticColor.BG_SURFACE if enabled else SemanticColor.BG_DISABLED,
            widget=self,
        )

        if not enabled:
            bg = surface
            border = semanticColor(SemanticColor.BORDER_DISABLED, widget=self)
        elif self._dragState == "valid":
            bg = blendColors(surface, accent, 0.10)
            border = accent
        elif self._dragState == "invalid":
            bg = blendColors(surface, error_color, 0.08)
            border = error_color
        elif self._hovered:
            bg = semanticColor(SemanticColor.BG_HOVER, widget=self)
            bg = blendColors(surface, accent, 0.04) if bg.alpha() < 255 else bg
            border = accent
        else:
            bg = surface
            border = semanticColor(SemanticColor.BORDER_STRONG, widget=self)

        pen = QPen(border, 1.5, Qt.DashLine if self._dragState != "valid" else Qt.SolidLine)
        pen.setDashPattern([5, 4])
        painter.setPen(pen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)

        # Paint centered icon, title, description, and selected summary above the button row
        btn_top = self._actionsLayout.geometry().top()
        content_bottom = max(72.0, float(btn_top) - 8.0)
        pad_x = 20.0
        avail_w = max(40.0, self.width() - pad_x * 2)

        icon = FIF.FOLDER_ADD if self._isFolder else FIF.CLOUD_DOWNLOAD
        icon_size = 28.0
        fg_primary = semanticColor(
            SemanticColor.TEXT_PRIMARY if enabled else SemanticColor.TEXT_DISABLED,
            widget=self,
        )
        fg_secondary = semanticColor(
            SemanticColor.TEXT_SECONDARY if enabled else SemanticColor.TEXT_DISABLED,
            widget=self,
        )
        icon_color = (
            error_color if self._dragState == "invalid"
            else accent if (self._dragState == "valid" or (enabled and self._paths))
            else fg_secondary
        )

        # Compute vertical stack height
        title_font = getFont(14)
        title_font.setBold(True)
        desc_font = getFont(12)

        y = max(14.0, (content_bottom - (icon_size + 46.0)) / 2.0)
        icon_rect = QRectF((self.width() - icon_size) / 2.0, y, icon_size, icon_size)
        paintIcon(icon, painter, icon_rect, color=icon_color, enabled=enabled)
        y += icon_size + 8.0

        painter.setFont(title_font)
        painter.setPen(fg_primary)
        title_text, _ = elideText(self, self._titleText, int(avail_w), Qt.ElideRight)
        painter.drawText(QRectF(pad_x, y, avail_w, 20.0), Qt.AlignHCenter | Qt.AlignVCenter, title_text)
        y += 22.0

        painter.setFont(desc_font)
        if self._paths:
            painter.setPen(accent if enabled else fg_secondary)
            if self._isMulti and len(self._paths) > 1:
                summary = self._summaryText()
                preview = ", ".join(os.path.basename(p) or p for p in self._paths[:3])
                if len(self._paths) > 3:
                    preview += f" (+{len(self._paths) - 3})"
                line = f"{summary}: {preview}"
            else:
                line = self._paths[0]
            line_elided, _ = elideText(self, line, int(avail_w), Qt.ElideMiddle)
            painter.drawText(QRectF(pad_x, y, avail_w, 18.0), Qt.AlignHCenter | Qt.AlignVCenter, line_elided)
        else:
            painter.setPen(fg_secondary)
            desc_elided, _ = elideText(self, self._descriptionText, int(avail_w), Qt.ElideRight)
            painter.drawText(QRectF(pad_x, y, avail_w, 18.0), Qt.AlignHCenter | Qt.AlignVCenter, desc_elided)


class DropSingleFileWidget(_DropZoneBase):
    """Fluent drag-and-drop widget for selecting a single file."""

    fileSelected = Signal(str)
    pathChanged = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        title: Optional[str] = None,
        description: Optional[str] = None,
        allowed_extensions: Optional[Iterable[str]] = None,
        file_filter: str = "",
    ):
        super().__init__(
            is_folder=False,
            is_multi=False,
            parent=parent,
            title=title if title is not None else "Drag & drop a file here",
            description=description if description is not None else "Or click Browse to choose a file",
        )
        if allowed_extensions:
            self.setAllowedExtensions(allowed_extensions)
        if file_filter:
            self.setFileFilter(file_filter)

    def allowedExtensions(self) -> Tuple[str, ...]:
        """Return accepted file extensions (lowercased with leading dot)."""
        return self._allowedExtensions

    def setAllowedExtensions(self, extensions: Optional[Iterable[str]]):
        """Restrict accepted files to the specified extensions (e.g. ['.png', '.jpg'])."""
        self._allowedExtensions = _normalize_extensions(extensions)

    def fileFilter(self) -> str:
        """Return the explicit QFileDialog filter string."""
        return self._fileFilter

    def setFileFilter(self, file_filter: str):
        """Set the QFileDialog filter string."""
        self._fileFilter = str(file_filter or "")

    def filePath(self) -> str:
        """Return the currently selected file path, or empty string if none."""
        return self._paths[0] if self._paths else ""

    def setFilePath(self, path: str) -> bool:
        """Set the selected file path if it exists as a file and matches filters."""
        if not path:
            self.clear()
            return True
        return bool(self._applyPaths([path], replace=True))

    def _emitSelectionChanged(self):
        current = self.filePath()
        self.pathChanged.emit(current)
        if current:
            self.fileSelected.emit(current)


class DropMultiFilesWidget(_DropZoneBase):
    """Fluent drag-and-drop widget for selecting multiple files."""

    filesSelected = Signal(list)
    pathsChanged = Signal(list)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        title: Optional[str] = None,
        description: Optional[str] = None,
        allowed_extensions: Optional[Iterable[str]] = None,
        file_filter: str = "",
        max_files: int = 0,
        append_mode: bool = True,
    ):
        super().__init__(
            is_folder=False,
            is_multi=True,
            parent=parent,
            title=title if title is not None else "Drag & drop files here",
            description=description if description is not None else "Or click Browse to choose multiple files",
        )
        self._maxItems = max(0, int(max_files))
        self._appendMode = bool(append_mode)
        if allowed_extensions:
            self.setAllowedExtensions(allowed_extensions)
        if file_filter:
            self.setFileFilter(file_filter)

    def allowedExtensions(self) -> Tuple[str, ...]:
        """Return accepted file extensions (lowercased with leading dot)."""
        return self._allowedExtensions

    def setAllowedExtensions(self, extensions: Optional[Iterable[str]]):
        """Restrict accepted files to the specified extensions."""
        self._allowedExtensions = _normalize_extensions(extensions)

    def fileFilter(self) -> str:
        """Return the explicit QFileDialog filter string."""
        return self._fileFilter

    def setFileFilter(self, file_filter: str):
        """Set the QFileDialog filter string."""
        self._fileFilter = str(file_filter or "")

    def maxItems(self) -> int:
        """Return maximum allowed number of files (0 means unlimited)."""
        return self._maxItems

    def setMaxItems(self, count: int):
        """Set maximum allowed number of files (0 means unlimited)."""
        self._maxItems = max(0, int(count))
        if self._maxItems > 0 and len(self._paths) > self._maxItems:
            self._paths = self._paths[: self._maxItems]
            self._updateActionState()
            self.update()
            self._emitSelectionChanged()

    def isAppendMode(self) -> bool:
        """Return whether new drops/selections append to existing files."""
        return self._appendMode

    def setAppendMode(self, append: bool):
        """Control whether new drops/selections append or replace existing files."""
        self._appendMode = bool(append)

    def filePaths(self) -> List[str]:
        """Return a copy of currently selected file paths."""
        return list(self._paths)

    def setFilePaths(self, paths: Sequence[str]) -> List[str]:
        """Replace selected files with valid unique file paths from `paths`."""
        if not paths:
            self.clear()
            return []
        return self._applyPaths(paths, replace=True)

    def addFilePaths(self, paths: Sequence[str]) -> List[str]:
        """Append valid unique file paths to the current selection."""
        return self._applyPaths(paths, replace=False)

    def removeFilePath(self, path: str) -> bool:
        """Remove a specific file path from the selection."""
        key = os.path.normcase(os.path.normpath(path))
        new_paths = [p for p in self._paths if os.path.normcase(p) != key]
        if len(new_paths) == len(self._paths):
            return False
        self._paths = new_paths
        self._updateActionState()
        self.update()
        self._emitSelectionChanged()
        return True

    def _emitSelectionChanged(self):
        paths = self.filePaths()
        self.pathsChanged.emit(paths)
        if paths:
            self.filesSelected.emit(paths)


class DropSingleFolderWidget(_DropZoneBase):
    """Fluent drag-and-drop widget for selecting a single folder."""

    folderSelected = Signal(str)
    pathChanged = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        title: Optional[str] = None,
        description: Optional[str] = None,
    ):
        super().__init__(
            is_folder=True,
            is_multi=False,
            parent=parent,
            title=title if title is not None else "Drag & drop a folder here",
            description=description if description is not None else "Or click Browse to choose a folder",
        )

    def folderPath(self) -> str:
        """Return the currently selected folder path, or empty string if none."""
        return self._paths[0] if self._paths else ""

    def setFolderPath(self, path: str) -> bool:
        """Set the selected folder path if it exists as a directory."""
        if not path:
            self.clear()
            return True
        return bool(self._applyPaths([path], replace=True))

    def _emitSelectionChanged(self):
        current = self.folderPath()
        self.pathChanged.emit(current)
        if current:
            self.folderSelected.emit(current)


class DropMultiFoldersWidget(_DropZoneBase):
    """Fluent drag-and-drop widget for selecting multiple folders."""

    foldersSelected = Signal(list)
    pathsChanged = Signal(list)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        title: Optional[str] = None,
        description: Optional[str] = None,
        max_folders: int = 0,
        append_mode: bool = True,
    ):
        super().__init__(
            is_folder=True,
            is_multi=True,
            parent=parent,
            title=title if title is not None else "Drag & drop folders here",
            description=description if description is not None else "Or click Browse to choose multiple folders",
        )
        self._maxItems = max(0, int(max_folders))
        self._appendMode = bool(append_mode)

    def maxItems(self) -> int:
        """Return maximum allowed number of folders (0 means unlimited)."""
        return self._maxItems

    def setMaxItems(self, count: int):
        """Set maximum allowed number of folders (0 means unlimited)."""
        self._maxItems = max(0, int(count))
        if self._maxItems > 0 and len(self._paths) > self._maxItems:
            self._paths = self._paths[: self._maxItems]
            self._updateActionState()
            self.update()
            self._emitSelectionChanged()

    def isAppendMode(self) -> bool:
        """Return whether new drops/selections append to existing folders."""
        return self._appendMode

    def setAppendMode(self, append: bool):
        """Control whether new drops/selections append or replace existing folders."""
        self._appendMode = bool(append)

    def folderPaths(self) -> List[str]:
        """Return a copy of currently selected folder paths."""
        return list(self._paths)

    def setFolderPaths(self, paths: Sequence[str]) -> List[str]:
        """Replace selected folders with valid unique directory paths."""
        if not paths:
            self.clear()
            return []
        return self._applyPaths(paths, replace=True)

    def addFolderPaths(self, paths: Sequence[str]) -> List[str]:
        """Append valid unique directory paths to the current selection."""
        return self._applyPaths(paths, replace=False)

    def removeFolderPath(self, path: str) -> bool:
        """Remove a specific folder path from the selection."""
        key = os.path.normcase(os.path.normpath(path))
        new_paths = [p for p in self._paths if os.path.normcase(p) != key]
        if len(new_paths) == len(self._paths):
            return False
        self._paths = new_paths
        self._updateActionState()
        self.update()
        self._emitSelectionChanged()
        return True

    def _emitSelectionChanged(self):
        paths = self.folderPaths()
        self.pathsChanged.emit(paths)
        if paths:
            self.foldersSelected.emit(paths)
