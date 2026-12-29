# coding:utf-8
"""Fluent drag-and-drop file and folder picker widgets."""
import os
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

from PySide6.QtCore import QEvent, QLocale, QMimeData, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFontMetrics,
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

from ...common.design_tokens import MaterialMode, SemanticColor, designMetric, designTokens, semanticColor
from ...common.font import getFont
from ...common.icon import FluentIcon as FIF
from ...common.material_surface import subscribe_material_surface
from ._m3_utils import blendColors, drawFocusRing, paintIcon
from .button import PushButton, TransparentToolButton
from .label import CaptionLabel

DialogHandler = Callable[[QWidget, str, str, str], List[str]]


def _l10n(widget: Optional[QWidget], source: str, zh_text: str) -> str:
    """Translate via Qt first, falling back to zh_CN when the widget locale is Chinese."""
    if widget is not None:
        translated = widget.tr(source)
        if translated != source:
            return translated
        if widget.locale().language() == QLocale.Chinese:
            return zh_text
    return source


def _is_high_contrast(widget: QWidget) -> bool:
    return designTokens.resolveMaterialMode(widget) == MaterialMode.HIGH_CONTRAST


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


def _build_file_dialog_filter(
    extensions: Tuple[str, ...],
    explicit_filter: str,
    widget: Optional[QWidget] = None,
) -> str:
    if explicit_filter:
        return explicit_filter
    all_files = _l10n(widget, "All Files (*)", "所有文件 (*)")
    if not extensions:
        return all_files
    patterns = " ".join(f"*{ext}" for ext in extensions)
    supported = _l10n(
        widget,
        "Supported Files ({0})",
        "支持的文件 ({0})",
    ).format(patterns)
    return f"{supported};;{all_files}"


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
        title: Optional[str] = None,
        description: Optional[str] = None,
        button_text: str = "",
        default_title: str = "",
        default_title_zh: str = "",
        default_description: str = "",
        default_description_zh: str = "",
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
        self._invalidCount = 0

        self._defaultTitleSource = default_title
        self._defaultTitleZh = default_title_zh or default_title
        self._defaultDescSource = default_description
        self._defaultDescZh = default_description_zh or default_description
        self._customTitle = title is not None
        self._customDescription = description is not None
        self._customButtonText = bool(button_text)
        self._explicitAccessibleName = False

        self._titleText = str(title) if self._customTitle else _l10n(self, self._defaultTitleSource, self._defaultTitleZh)
        self._descriptionText = (
            str(description)
            if self._customDescription
            else _l10n(self, self._defaultDescSource, self._defaultDescZh)
        )
        self._buttonText = button_text or _l10n(self, "Browse", "浏览")

        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setMinimumSize(180, 132)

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
        self.browseButton.setAccessibleName(self._buttonText)
        self.browseButton.clicked.connect(self.browse)
        self._actionsLayout.addWidget(self.browseButton)

        self.clearButton = TransparentToolButton(FIF.DELETE, self)
        self.clearButton.setFixedSize(32, 32)
        self.clearButton.clicked.connect(self.clear)
        self.clearButton.setVisible(False)
        self._actionsLayout.addWidget(self.clearButton)

        self._actionsLayout.addStretch(1)
        self._rootLayout.addLayout(self._actionsLayout)

        self._hintLabel = CaptionLabel("", self)
        self._hintLabel.setAlignment(Qt.AlignCenter)
        self._hintLabel.setWordWrap(True)
        self._hintLabel.setVisible(False)
        self._rootLayout.addWidget(self._hintLabel)

        self._applyMetrics()
        self._refreshLocale()
        subscribe_material_surface(self, self._onThemeChanged)
        self._updateActionState()

    def setAccessibleName(self, name: str):
        self._explicitAccessibleName = True
        super().setAccessibleName(name)

    def _applyMetrics(self):
        spacing = int(designMetric("spacing", self, 8))
        control_h = int(designMetric("controlHeight", self, 32))
        pad_x = max(8, spacing * 2)
        pad_top = max(8, spacing * 2)
        pad_bottom = max(8, spacing + 4)
        self._rootLayout.setContentsMargins(pad_x, pad_top, pad_x, pad_bottom)
        self._rootLayout.setSpacing(max(4, spacing - 2))
        self._actionsLayout.setSpacing(spacing)
        self.clearButton.setFixedSize(control_h, control_h)
        min_h = max(124, 96 + control_h)
        self.setMinimumSize(180, min_h)
        self.updateGeometry()

    def _updateAccessibleName(self):
        if self._explicitAccessibleName:
            return
        parts = [self._titleText] if self._titleText else []
        if self._paths:
            parts.append(self._summaryText())
        sep = "，" if self.locale().language() == QLocale.Chinese else ", "
        super().setAccessibleName(sep.join(parts))

    def _refreshLocale(self):
        if not self._customTitle:
            self._titleText = _l10n(self, self._defaultTitleSource, self._defaultTitleZh)
        if not self._customDescription:
            self._descriptionText = _l10n(self, self._defaultDescSource, self._defaultDescZh)
        if not self._customButtonText:
            self._buttonText = _l10n(self, "Browse", "浏览")
        self.browseButton.setText(self._buttonText)
        self.browseButton.setAccessibleName(self._buttonText)
        clear_text = _l10n(self, "Clear selection", "清除选择")
        self.clearButton.setToolTip(clear_text)
        self.clearButton.setAccessibleName(clear_text)
        if self._invalidCount > 0:
            self._setHint(
                _l10n(self, "Ignored invalid items ({0})", "已忽略无效项（{0}）").format(self._invalidCount)
            )
        self._updateAccessibleName()
        self.update()

    def _onThemeChanged(self):
        self._applyMetrics()
        self.update()

    # --- Public configuration API ---

    def title(self) -> str:
        """Return the primary headline displayed in the drop zone."""
        return self._titleText

    def setTitle(self, title: str):
        """Set the primary headline displayed in the drop zone."""
        self._customTitle = True
        self._titleText = str(title)
        self._updateAccessibleName()
        self.update()

    def description(self) -> str:
        """Return the secondary description text."""
        return self._descriptionText

    def setDescription(self, description: str):
        """Set the secondary description text."""
        self._customDescription = True
        self._descriptionText = str(description)
        self.update()

    def buttonText(self) -> str:
        """Return the browse button text."""
        return self._buttonText

    def setButtonText(self, text: str):
        """Set the browse button text."""
        self._customButtonText = True
        self._buttonText = str(text)
        self.browseButton.setText(self._buttonText)
        self.browseButton.setAccessibleName(self._buttonText)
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
            self._invalidCount = len(invalid)
            self.rejected.emit(invalid)
            self._setHint(
                _l10n(self, "Ignored invalid items ({0})", "已忽略无效项（{0}）").format(self._invalidCount)
            )
        else:
            self._invalidCount = 0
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
        self._updateAccessibleName()
        self.update()
        if changed:
            self._emitSelectionChanged()
        return list(self._paths)

    def _emitSelectionChanged(self):
        raise NotImplementedError

    def clear(self):
        """Clear all currently selected paths."""
        self._invalidCount = 0
        if not self._paths:
            self._setHint("")
            self.update()
            return
        self._paths = []
        self._setHint("")
        self._updateActionState()
        self._updateAccessibleName()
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
        elif event.type() == QEvent.LocaleChange and hasattr(self, "browseButton"):
            self._refreshLocale()

    # --- Browse ---

    def _defaultDialogTitle(self) -> str:
        if self._dialogTitle:
            return self._dialogTitle
        if self._isFolder:
            return (
                _l10n(self, "Select folders", "选择文件夹")
                if self._isMulti
                else _l10n(self, "Select a folder", "选择文件夹")
            )
        return (
            _l10n(self, "Select files", "选择文件")
            if self._isMulti
            else _l10n(self, "Select a file", "选择文件")
        )

    def _invokeDialog(self) -> List[str]:
        title = self._defaultDialogTitle()
        start_dir = self._startDirectory or (os.path.dirname(self._paths[0]) if self._paths else "")
        flt = _build_file_dialog_filter(self._allowedExtensions, self._fileFilter, self)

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
        control_h = int(designMetric("controlHeight", self, 32))
        spacing = int(designMetric("spacing", self, 8))
        base_h = (152 if not self._isMulti else 168) + (control_h - 32) + (spacing - 8)
        if self._paths:
            extra = min(4, len(self._paths)) * 18
            base_h = max(base_h, 144 + extra)
        return QSize(340, max(132, base_h))

    def _summaryText(self) -> str:
        if not self._paths:
            return ""
        if len(self._paths) == 1:
            return self._paths[0]
        return _l10n(self, "{0} items selected", "已选择 {0} 项").format(len(self._paths))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)

        enabled = self.isEnabled()
        hc = _is_high_contrast(self)
        radius = float(designMetric("overlayRadius", self, 8))
        border_w = 2.0 if hc else 1.5
        inset = border_w / 2.0 + 0.5
        rect = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)

        accent = semanticColor(SemanticColor.ACCENT, widget=self)
        accent_text = semanticColor(SemanticColor.ACCENT_PRESSED, widget=self)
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

        pen = QPen(border, border_w, Qt.DashLine if self._dragState != "valid" else Qt.SolidLine)
        if self._dragState != "valid":
            pen.setDashPattern([5, 4])
        painter.setPen(pen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)

        # Paint centered icon, title, description, and selected summary above the button row
        spacing = int(designMetric("spacing", self, 8))
        btn_top = self._actionsLayout.geometry().top()
        content_bottom = float(btn_top - max(4, spacing // 2)) if btn_top > 0 else max(72.0, float(self.height()) - 56.0)
        pad_x = min(max(10.0, float(spacing) * 2.0), max(8.0, self.width() * 0.08))
        avail_w = max(40.0, self.width() - pad_x * 2)

        icon = FIF.FOLDER_ADD if self._isFolder else FIF.CLOUD_DOWNLOAD
        base_icon_sz = float(max(20, min(32, int(designMetric("iconSize", self, 16)) + 12)))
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

        # Compute vertical stack height using actual font metrics so text never overlaps buttons
        title_px = max(13, min(16, int(designMetric("inputFontSize", self, 13)) + 1))
        desc_px = max(11, min(13, int(designMetric("errorFontSize", self, 12))))
        title_font = getFont(title_px)
        title_font.setBold(True)
        desc_font = getFont(desc_px)
        title_fm = QFontMetrics(title_font)
        desc_fm = QFontMetrics(desc_font)
        title_h = float(title_fm.height())
        desc_h = float(desc_fm.height())
        gap_icon = 6.0 if spacing <= 4 else 8.0
        gap_text = 2.0

        icon_size = min(base_icon_sz, max(16.0, content_bottom - (title_h + desc_h + gap_icon + gap_text + 12.0)))
        stack_h = icon_size + gap_icon + title_h + gap_text + desc_h
        y = max(8.0, (content_bottom - stack_h) / 2.0)

        icon_rect = QRectF((self.width() - icon_size) / 2.0, y, icon_size, icon_size)
        paintIcon(icon, painter, icon_rect, color=icon_color, enabled=enabled)
        y += icon_size + gap_icon

        painter.setFont(title_font)
        painter.setPen(fg_primary)
        title_text = title_fm.elidedText(self._titleText, Qt.ElideRight, int(avail_w))
        painter.drawText(QRectF(pad_x, y, avail_w, title_h), Qt.AlignHCenter | Qt.AlignVCenter, title_text)
        y += title_h + gap_text

        painter.setFont(desc_font)
        if self._paths:
            painter.setPen(accent_text if enabled else fg_secondary)
            if self._isMulti and len(self._paths) > 1:
                summary = self._summaryText()
                preview = ", ".join(os.path.basename(p) or p for p in self._paths[:3])
                if len(self._paths) > 3:
                    preview += f" (+{len(self._paths) - 3})"
                line = f"{summary}: {preview}"
            else:
                line = self._paths[0]
            line_elided = desc_fm.elidedText(line, Qt.ElideMiddle, int(avail_w))
            painter.drawText(QRectF(pad_x, y, avail_w, desc_h), Qt.AlignHCenter | Qt.AlignVCenter, line_elided)
        else:
            painter.setPen(fg_secondary)
            desc_elided = desc_fm.elidedText(self._descriptionText, Qt.ElideRight, int(avail_w))
            painter.drawText(QRectF(pad_x, y, avail_w, desc_h), Qt.AlignHCenter | Qt.AlignVCenter, desc_elided)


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
            title=title,
            description=description,
            default_title="Drag & drop a file here",
            default_title_zh="拖放文件到此处",
            default_description="Or click Browse to choose a file",
            default_description_zh="或点击浏览选择一个文件",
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
            title=title,
            description=description,
            default_title="Drag & drop files here",
            default_title_zh="拖放多个文件到此处",
            default_description="Or click Browse to choose multiple files",
            default_description_zh="或点击浏览选择多个文件",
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
            title=title,
            description=description,
            default_title="Drag & drop a folder here",
            default_title_zh="拖放文件夹到此处",
            default_description="Or click Browse to choose a folder",
            default_description_zh="或点击浏览选择一个文件夹",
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
            title=title,
            description=description,
            default_title="Drag & drop folders here",
            default_title_zh="拖放多个文件夹到此处",
            default_description="Or click Browse to choose multiple folders",
            default_description_zh="或点击浏览选择多个文件夹",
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
