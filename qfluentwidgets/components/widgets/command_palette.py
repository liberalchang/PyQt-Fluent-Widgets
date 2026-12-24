# coding:utf-8
"""Fluent CommandPalette backed by CommandManager and real QAction state."""
from typing import Dict, List, Optional, Tuple
import weakref

from PySide6.QtCore import QEvent, QLocale, QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QGuiApplication, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QGraphicsDropShadowEffect,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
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
from .command_manager import CommandManager, CommandRegistration
from .line_edit import SearchLineEdit


_PALETTE_TEXTS: Dict[str, Dict[str, str]] = {
    "zh": {
        "accessibleName": "命令面板",
        "searchPlaceholder": "搜索命令、关键词或快捷键…",
        "searchAccessibleName": "命令搜索框",
        "listAccessibleName": "命令列表",
        "emptyTitle": "未找到匹配的命令",
        "recentTag": "最近使用",
        "disabledTag": "不可用",
        "checkedTag": "已勾选",
        "uncheckedTag": "未勾选",
    },
    "en": {
        "accessibleName": "Command Palette",
        "searchPlaceholder": "Search commands, keywords, or shortcuts...",
        "searchAccessibleName": "Command search input",
        "listAccessibleName": "Command results list",
        "emptyTitle": "No matching commands",
        "recentTag": "Recent",
        "disabledTag": "Disabled",
        "checkedTag": "Checked",
        "uncheckedTag": "Unchecked",
    },
}


def _resolveLanguage(language: str) -> str:
    lang = (language or "auto").strip().lower()
    if lang.startswith("zh"):
        return "zh"
    if lang.startswith("en"):
        return "en"
    try:
        sys_name = QLocale.system().name().lower()
        return "zh" if sys_name.startswith("zh") else "en"
    except Exception:
        return "en"


def _fuzzySubsequenceScore(query: str, target: str) -> int:
    """Return positive score if query chars appear in order in target, else 0."""
    if not query or not target:
        return 0
    qi = 0
    consecutive = 0
    score = 0
    qlen = len(query)
    for ch in target:
        if qi < qlen and ch == query[qi]:
            qi += 1
            consecutive += 1
            score += 2 + consecutive
        else:
            consecutive = 0
    return score if qi == qlen else 0


def _scoreRegistration(
    reg: CommandRegistration,
    query: str,
    recentRank: Optional[int],
) -> Optional[Tuple[int, int, int, int, int]]:
    """Score a command registration against normalized query tokens.

    Higher tuple sorts first. Returns None when no match.
    """
    is_recent = 1 if recentRank is not None else 0
    recent_score = -(recentRank if recentRank is not None else 10**6)
    pinned_score = 1 if reg.pinned else 0
    order_score = -reg.order

    if not query:
        return (is_recent, recent_score, pinned_score, reg.priority, order_score)

    name = reg.text().lower()
    cid = reg.id.lower()
    keywords = " ".join(reg.keywords).lower()
    desc = reg.description.lower()
    group = reg.group.lower()
    shortcut = reg.shortcutText().lower()
    act = reg.action()
    tooltip = (act.toolTip() if act is not None else "").lower()

    haystack = " ".join(filter(None, (name, cid, keywords, desc, group, shortcut, tooltip)))
    tokens = [t for t in query.split() if t]
    if not tokens:
        return (is_recent, recent_score, pinned_score, reg.priority, order_score)

    total_match = 0
    for tok in tokens:
        tok_score = 0
        if tok == name:
            tok_score = 100
        elif name.startswith(tok):
            tok_score = 80
        elif tok in name:
            tok_score = 60
        elif tok == cid:
            tok_score = 55
        elif tok in keywords:
            tok_score = 50
        elif tok in shortcut:
            tok_score = 45
        elif tok in group or tok in desc or tok in cid or tok in tooltip:
            tok_score = 35
        else:
            fz = _fuzzySubsequenceScore(tok, name) or _fuzzySubsequenceScore(tok, haystack)
            if fz > 0:
                tok_score = min(25, 10 + fz)
            else:
                return None
        total_match += tok_score

    return (total_match, is_recent, recent_score, pinned_score + reg.priority, order_score)


class _CommandPaletteItemDelegate(QStyledItemDelegate):
    """Paints command icon, check marker, title, group/recent tag, and shortcut."""

    def __init__(self, palette: "CommandPalette"):
        super().__init__(palette)
        self._paletteRef = weakref.ref(palette)

    def _palette(self) -> Optional["CommandPalette"]:
        return self._paletteRef()

    def sizeHint(self, option: QStyleOptionViewItem, index):
        palette = self._palette()
        h = designMetric("paletteItemHeight", widget=palette, default=42)
        return QSize(option.rect.width(), h)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        palette = self._palette()
        if palette is None:
            return
        data = index.data(Qt.UserRole)
        if not isinstance(data, dict):
            super().paint(painter, option, index)
            return

        painter.save()
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)

        rect = QRectF(option.rect).adjusted(4, 2, -4, -2)
        radius = designMetric("controlRadius", widget=palette, default=4)
        enabled = bool(data.get("enabled", True))
        is_selected = bool(option.state & QStyle.State_Selected)
        is_hover = bool(option.state & QStyle.State_MouseOver)

        if is_selected:
            painter.setPen(Qt.NoPen)
            painter.setBrush(semanticColor(SemanticColor.BG_SELECTED, widget=palette))
            painter.drawRoundedRect(rect, radius, radius)
            accent = semanticColor(SemanticColor.ACCENT, widget=palette)
            painter.setBrush(accent)
            bar_h = min(rect.height() - 10, 18.0)
            painter.drawRoundedRect(
                QRectF(rect.left() + 2, rect.center().y() - bar_h / 2.0, 3.0, bar_h),
                1.5,
                1.5,
            )
        elif is_hover and enabled:
            painter.setPen(Qt.NoPen)
            painter.setBrush(semanticColor(SemanticColor.BG_HOVER, widget=palette))
            painter.drawRoundedRect(rect, radius, radius)

        if not enabled:
            painter.setOpacity(0.45)

        icon_sz = designMetric("paletteIconSize", widget=palette, default=16)
        x = rect.left() + 12.0
        right = rect.right() - 10.0

        # Checkable indicator on left when action is checkable
        if data.get("checkable"):
            ind_sz = min(14.0, float(icon_sz))
            ind_rect = QRectF(x, rect.center().y() - ind_sz / 2.0, ind_sz, ind_sz)
            if data.get("checked"):
                painter.save()
                accent = semanticColor(SemanticColor.ACCENT, widget=palette)
                FluentIcon.ACCEPT.render(painter, ind_rect, fill=accent.name())
                painter.restore()
            else:
                painter.save()
                painter.setPen(QPen(semanticColor(SemanticColor.BORDER_STRONG, widget=palette), 1))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(ind_rect.adjusted(1, 1, -1, -1), 2.5, 2.5)
                painter.restore()
            x += ind_sz + 8.0

        # Action icon
        icon = data.get("icon")
        if isinstance(icon, QIcon) and not icon.isNull():
            icon_rect = QRectF(x, rect.center().y() - icon_sz / 2.0, icon_sz, icon_sz).toRect()
            mode = QIcon.Normal if enabled else QIcon.Disabled
            icon.paint(painter, icon_rect, Qt.AlignCenter, mode)
            x += icon_sz + 8.0

        meta_font = getFont(designMetric("paletteMetaFontSize", widget=palette, default=11))
        meta_fm = QFontMetrics(meta_font)
        title_font = getFont(designMetric("paletteFontSize", widget=palette, default=13))
        title_fm = QFontMetrics(title_font)

        # Shortcut badge on the right
        shortcut = data.get("shortcut") or ""
        if shortcut:
            sw = meta_fm.horizontalAdvance(shortcut)
            pill_w = sw + 12.0
            pill_h = min(rect.height() - 10.0, float(meta_fm.height() + 6))
            pill_rect = QRectF(right - pill_w, rect.center().y() - pill_h / 2.0, pill_w, pill_h)
            painter.save()
            painter.setFont(meta_font)
            painter.setPen(QPen(semanticColor(SemanticColor.BORDER_DEFAULT, widget=palette), 1))
            painter.setBrush(semanticColor(SemanticColor.BG_ALT, widget=palette))
            painter.drawRoundedRect(pill_rect, 4.0, 4.0)
            painter.setPen(semanticColor(SemanticColor.TEXT_SECONDARY, widget=palette))
            painter.drawText(pill_rect, Qt.AlignCenter, shortcut)
            painter.restore()
            right = pill_rect.left() - 8.0

        # Optional tag on the right (Recent / Disabled)
        tag = data.get("tag") or ""
        if tag:
            tw = meta_fm.horizontalAdvance(tag)
            tag_rect = QRectF(right - tw - 4.0, rect.top(), tw + 4.0, rect.height())
            painter.save()
            painter.setFont(meta_font)
            painter.setPen(semanticColor(SemanticColor.TEXT_SECONDARY, widget=palette))
            painter.drawText(tag_rect, Qt.AlignRight | Qt.AlignVCenter, tag)
            painter.restore()
            right = tag_rect.left() - 8.0

        # Title + optional group/description
        title = data.get("title") or ""
        subtitle = data.get("subtitle") or ""
        avail_w = max(20.0, right - x)

        painter.setFont(title_font)
        primary_color = semanticColor(SemanticColor.TEXT_PRIMARY, widget=palette)
        secondary_color = semanticColor(SemanticColor.TEXT_SECONDARY, widget=palette)

        if subtitle and rect.height() >= 38:
            title_h = title_fm.height()
            sub_h = meta_fm.height()
            total_h = title_h + sub_h
            top_y = rect.center().y() - total_h / 2.0
            painter.setPen(primary_color)
            painter.drawText(
                QRectF(x, top_y, avail_w, title_h),
                Qt.AlignLeft | Qt.AlignVCenter,
                title_fm.elidedText(title, Qt.ElideRight, int(avail_w)),
            )
            painter.setFont(meta_font)
            painter.setPen(secondary_color)
            painter.drawText(
                QRectF(x, top_y + title_h, avail_w, sub_h),
                Qt.AlignLeft | Qt.AlignVCenter,
                meta_fm.elidedText(subtitle, Qt.ElideRight, int(avail_w)),
            )
        else:
            painter.setPen(primary_color)
            painter.drawText(
                QRectF(x, rect.top(), avail_w, rect.height()),
                Qt.AlignLeft | Qt.AlignVCenter,
                title_fm.elidedText(title, Qt.ElideRight, int(avail_w)),
            )

        painter.restore()


class _CommandPaletteListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.setSelectionMode(QListWidget.SingleSelection)
        self.setFocusPolicy(Qt.NoFocus)


class CommandPalette(QDialog):
    """Searchable command palette synchronized live with CommandManager.

    Features:
    - Searches command name, id, keywords, description, group, tooltip, and shortcut.
    - Displays shortcut hints, recent usage ordering, and live visible/enabled/checked states.
    - Supports keyboard navigation (Up/Down/Home/End/PageUp/PageDown/Enter/Esc),
      mouse clicks, empty result state, focus restoration, Chinese/English copy,
      theme/density adaptation, and accessibility labels.
    """

    commandTriggered = Signal(str)
    closed = Signal()

    def __init__(
        self,
        commandManager: Optional[CommandManager] = None,
        parent: Optional[QWidget] = None,
        *,
        language: str = "auto",
        placeholderText: Optional[str] = None,
        closeOnDeactivate: bool = True,
    ):
        super().__init__(parent)
        self._manager: Optional[CommandManager] = None
        self._managerConnections: List[Tuple[weakref.ref, str, object]] = []
        self._language = language
        self._customPlaceholder = placeholderText
        self._closeOnDeactivate = bool(closeOnDeactivate)
        self._previousFocusRef: Optional[weakref.ref] = None
        self._previousWindowRef: Optional[weakref.ref] = None
        self._isClosing = False
        self._executing = False
        self._resultIds: List[str] = []

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(False)

        self._buildUi()
        self._applyLanguage()
        self._applyDesignTokens()
        designTokens.subscribe(self, self._applyDesignTokens)

        conns = self._managerConnections
        self.destroyed.connect(lambda _obj=None, c=conns: _disconnectPaletteManagerConnections(c))

        if commandManager is not None:
            self.setCommandManager(commandManager)

    def _buildUi(self):
        self._outerLayout = QVBoxLayout(self)
        self._outerLayout.setContentsMargins(12, 12, 12, 12)

        self._container = QWidget(self)
        self._container.setObjectName("commandPaletteContainer")
        self._outerLayout.addWidget(self._container)

        shadow = QGraphicsDropShadowEffect(self._container)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 60))
        self._container.setGraphicsEffect(shadow)

        self._layout = QVBoxLayout(self._container)
        self._layout.setSpacing(6)

        self.searchEdit = SearchLineEdit(self._container)
        self.searchEdit.setClearButtonEnabled(True)
        self.searchEdit.textChanged.connect(self._refreshResults)
        self.searchEdit.installEventFilter(self)
        self._layout.addWidget(self.searchEdit)

        self.resultList = _CommandPaletteListWidget(self._container)
        self.resultList.setItemDelegate(_CommandPaletteItemDelegate(self))
        self.resultList.itemClicked.connect(self._onItemClicked)
        self.resultList.itemActivated.connect(self._onItemClicked)
        self._layout.addWidget(self.resultList, 1)

        self.emptyLabel = QLabel(self._container)
        self.emptyLabel.setAlignment(Qt.AlignCenter)
        self.emptyLabel.hide()
        self._layout.addWidget(self.emptyLabel)

        self.installEventFilter(self)

    # ------------------------------------------------------------------
    # Localization, theme & density
    # ------------------------------------------------------------------
    def _trText(self, key: str) -> str:
        lang = _resolveLanguage(self._language)
        return _PALETTE_TEXTS[lang][key]

    def language(self) -> str:
        return self._language

    def setLanguage(self, language: str):
        self._language = language or "auto"
        self._applyLanguage()
        self._refreshResults()

    def setPlaceholderText(self, text: str):
        self._customPlaceholder = text
        self._applyLanguage()

    def _applyLanguage(self):
        self.setAccessibleName(self._trText("accessibleName"))
        self.searchEdit.setPlaceholderText(
            self._customPlaceholder if self._customPlaceholder is not None else self._trText("searchPlaceholder")
        )
        self.searchEdit.setAccessibleName(self._trText("searchAccessibleName"))
        self.resultList.setAccessibleName(self._trText("listAccessibleName"))
        self.emptyLabel.setText(self._trText("emptyTitle"))
        self.emptyLabel.setAccessibleName(self._trText("emptyTitle"))

    def _applyDesignTokens(self):
        if not isQtValid(self):
            return
        pad = designMetric("palettePadding", widget=self, default=8)
        radius = designMetric("overlayRadius", widget=self, default=8)
        search_h = designMetric("paletteSearchHeight", widget=self, default=42)
        font_sz = designMetric("paletteFontSize", widget=self, default=13)
        width = designMetric("paletteWidth", widget=self, default=540)
        max_h = designMetric("paletteMaxHeight", widget=self, default=420)

        bg = colorToQss(semanticColor(SemanticColor.BG_ELEVATED, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        text_secondary = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))

        self._layout.setContentsMargins(pad, pad, pad, pad)
        self._container.setStyleSheet(
            f"#commandPaletteContainer {{"
            f" background-color: {bg};"
            f" border: 1px solid {border};"
            f" border-radius: {radius}px;"
            f"}}"
        )
        self.searchEdit.setFixedHeight(search_h)
        self.searchEdit.setFont(getFont(font_sz))
        self.resultList.setFont(getFont(font_sz))
        self.resultList.setStyleSheet(
            "QListWidget { background: transparent; border: none; outline: none; }"
            "QListWidget::item { background: transparent; border: none; }"
        )
        self.emptyLabel.setFont(getFont(font_sz))
        self.emptyLabel.setStyleSheet(f"color: {text_secondary}; padding: 18px;")
        self.emptyLabel.setMinimumHeight(max(56, search_h + 16))

        self.setFixedWidth(width + 24)
        self._maxHeight = max_h + 24
        self._adjustPaletteHeight()
        self.resultList.viewport().update()

    def _adjustPaletteHeight(self):
        pad = designMetric("palettePadding", widget=self, default=8)
        search_h = designMetric("paletteSearchHeight", widget=self, default=42)
        item_h = designMetric("paletteItemHeight", widget=self, default=42)
        max_h = getattr(self, "_maxHeight", 444)
        count = self.resultList.count()
        if count == 0:
            body_h = self.emptyLabel.minimumHeight()
        else:
            body_h = min(count * item_h + 4, max_h - search_h - pad * 2 - 34)
            body_h = max(body_h, item_h + 4)
        total = min(max_h, body_h + search_h + pad * 2 + 30)
        self.setFixedHeight(max(total, search_h + pad * 2 + 80))

    # ------------------------------------------------------------------
    # CommandManager binding
    # ------------------------------------------------------------------
    def commandManager(self) -> Optional[CommandManager]:
        if self._manager is not None and not isQtValid(self._manager):
            self._disconnectManager()
            self._refreshResults()
            return None
        return self._manager

    def setCommandManager(self, manager: Optional[CommandManager]):
        if manager is not None and not isQtValid(manager):
            manager = None
        if self._manager is manager:
            return
        self._disconnectManager()
        self._manager = manager
        if manager is not None and isQtValid(manager):
            pal_ref = weakref.ref(self)
            mgr_ref = weakref.ref(manager)

            def _refresh(*_args):
                pal = pal_ref()
                if pal is not None and isQtValid(pal):
                    pal._refreshResults(preserveSelection=True)

            def _on_mgr_destroyed(_obj=None):
                pal = pal_ref()
                if pal is not None and isQtValid(pal):
                    pal._onManagerDestroyed()

            for sig_name in ("commandsChanged", "commandUpdated", "recentChanged"):
                sig = getattr(manager, sig_name)
                sig.connect(_refresh)
                self._managerConnections.append((mgr_ref, sig_name, _refresh))
            manager.destroyed.connect(_on_mgr_destroyed)
            self._managerConnections.append((mgr_ref, "destroyed", _on_mgr_destroyed))

        self._refreshResults()

    def _onManagerDestroyed(self):
        self._managerConnections.clear()
        self._manager = None
        self._refreshResults()

    def _disconnectManager(self):
        _disconnectPaletteManagerConnections(self._managerConnections)
        self._manager = None

    def closeEvent(self, event):
        super().closeEvent(event)
        if not self._isClosing:
            self._finishClose(restoreFocus=True)

    # ------------------------------------------------------------------
    # Open / close / focus management
    # ------------------------------------------------------------------
    def openPalette(self, anchor: Optional[QWidget] = None, *, clearQuery: bool = True):
        """Show the palette, capture previous focus/window, and focus the search input."""
        prev = QApplication.focusWidget()
        if prev is not None and prev is not self and not self.isAncestorOf(prev):
            self._previousFocusRef = weakref.ref(prev)
            prev_win = prev.window()
            self._previousWindowRef = weakref.ref(prev_win) if prev_win is not None else None
        else:
            parent = self.parentWidget()
            self._previousFocusRef = weakref.ref(parent) if parent is not None else None
            parent_win = parent.window() if parent is not None else None
            self._previousWindowRef = weakref.ref(parent_win) if parent_win is not None else None

        self._isClosing = False
        if clearQuery:
            self.searchEdit.blockSignals(True)
            self.searchEdit.clear()
            self.searchEdit.blockSignals(False)
        self._refreshResults()
        self._positionRelativeTo(anchor or self.parentWidget())
        self.show()
        self.raise_()
        self.activateWindow()
        self.searchEdit.setFocus(Qt.PopupFocusReason)

    def showPalette(self, anchor: Optional[QWidget] = None, *, clearQuery: bool = True):
        self.openPalette(anchor=anchor, clearQuery=clearQuery)

    def popup(self, anchor: Optional[QWidget] = None, *, clearQuery: bool = True):
        self.openPalette(anchor=anchor, clearQuery=clearQuery)

    def closePalette(self, *, restoreFocus: bool = True):
        """Hide/close the palette and restore focus/active window to the previous widget."""
        if not self.isVisible() and self._isClosing:
            return
        self._finishClose(restoreFocus=restoreFocus)

    def _finishClose(self, *, restoreFocus: bool):
        if self._isClosing:
            return
        self._isClosing = True
        prev = self._previousFocusRef() if self._previousFocusRef is not None else None
        prev_win = self._previousWindowRef() if self._previousWindowRef is not None else None
        self._previousFocusRef = None
        self._previousWindowRef = None

        # Hide palette FIRST so Qt does not bounce focus back onto a closing dialog.
        if self.isVisible():
            self.hide()

        if restoreFocus:
            target = None
            if prev is not None and isQtValid(prev) and prev.isVisible():
                target = prev
            else:
                parent = self.parentWidget()
                if parent is not None and isQtValid(parent) and parent.isVisible():
                    target = parent

            target_win = None
            if target is not None:
                try:
                    target_win = target.window()
                except RuntimeError:
                    target_win = None
            if target_win is None and prev_win is not None and isQtValid(prev_win) and prev_win.isVisible():
                target_win = prev_win

            if target_win is not None and isQtValid(target_win) and target_win.isVisible():
                try:
                    target_win.activateWindow()
                except RuntimeError:
                    pass
            if target is not None and isQtValid(target) and target.isVisible():
                try:
                    target.setFocus(Qt.OtherFocusReason)
                except RuntimeError:
                    pass

        self.closed.emit()

    def _positionRelativeTo(self, anchor: Optional[QWidget]):
        screen = QGuiApplication.primaryScreen()
        if anchor is not None and isQtValid(anchor) and anchor.isVisible():
            global_top_left = anchor.mapToGlobal(QPoint(0, 0))
            cx = global_top_left.x() + (anchor.width() - self.width()) // 2
            cy = global_top_left.y() + max(24, min(96, anchor.height() // 6))
            anchor_screen = QGuiApplication.screenAt(global_top_left)
            if anchor_screen is not None:
                screen = anchor_screen
            pos = QPoint(cx, cy)
        elif screen is not None:
            geo = screen.availableGeometry()
            pos = QPoint(
                geo.x() + (geo.width() - self.width()) // 2,
                geo.y() + max(40, geo.height() // 6),
            )
        else:
            pos = QPoint(100, 100)

        if screen is not None:
            geo = screen.availableGeometry()
            pos.setX(max(geo.left(), min(pos.x(), geo.right() - self.width() + 1)))
            pos.setY(max(geo.top(), min(pos.y(), geo.bottom() - self.height() + 1)))
        self.move(pos)

    # ------------------------------------------------------------------
    # Filtering, selection & execution
    # ------------------------------------------------------------------
    def visibleCommandIds(self) -> List[str]:
        return list(self._resultIds)

    def currentCommandId(self) -> Optional[str]:
        row = self.resultList.currentRow()
        if 0 <= row < len(self._resultIds):
            return self._resultIds[row]
        return None

    def _refreshResults(self, _text: str = "", *, preserveSelection: bool = False):
        prev_id = self.currentCommandId() if preserveSelection else None
        self.resultList.clear()
        self._resultIds.clear()

        mgr = self._manager
        if mgr is None or not isQtValid(mgr):
            self.resultList.hide()
            self.emptyLabel.show()
            self._adjustPaletteHeight()
            return

        query = self.searchEdit.text().strip().lower()
        recent_ids = mgr.recentCommandIds()
        recent_rank = {cid: idx for idx, cid in enumerate(recent_ids)}

        scored: List[Tuple[tuple, CommandRegistration]] = []
        for reg in mgr.commands(includeHidden=False, includeDisabled=True):
            score = _scoreRegistration(reg, query, recent_rank.get(reg.id))
            if score is not None:
                scored.append((score, reg))

        scored.sort(key=lambda pair: pair[0], reverse=True)

        recent_tag = self._trText("recentTag")
        disabled_tag = self._trText("disabledTag")
        checked_tag = self._trText("checkedTag")
        unchecked_tag = self._trText("uncheckedTag")

        first_enabled_row = -1
        restore_row = -1

        for idx, (_score, reg) in enumerate(scored):
            act = reg.action()
            if act is None or not act.isVisible():
                continue
            enabled = act.isEnabled()
            checkable = act.isCheckable()
            checked = act.isChecked()
            shortcut = reg.shortcutText()
            title = reg.text() or reg.id

            tag = ""
            if not enabled:
                tag = disabled_tag
            elif reg.id in recent_rank and not query:
                tag = recent_tag

            subtitle = reg.group or reg.description
            if reg.group and reg.description:
                subtitle = f"{reg.group} · {reg.description}"

            a11y_parts = [title]
            if reg.group:
                a11y_parts.append(reg.group)
            if checkable:
                a11y_parts.append(checked_tag if checked else unchecked_tag)
            if not enabled:
                a11y_parts.append(disabled_tag)
            if shortcut:
                a11y_parts.append(shortcut)
            if tag == recent_tag:
                a11y_parts.append(recent_tag)

            item = QListWidgetItem(title)
            item.setToolTip(act.toolTip() or reg.description or title)
            item.setData(
                Qt.UserRole,
                {
                    "id": reg.id,
                    "title": title,
                    "subtitle": subtitle,
                    "icon": act.icon(),
                    "shortcut": shortcut,
                    "tag": tag,
                    "enabled": enabled,
                    "checkable": checkable,
                    "checked": checked,
                },
            )
            item.setData(Qt.AccessibleTextRole, ", ".join(a11y_parts))
            item.setFlags(
                (Qt.ItemIsEnabled | Qt.ItemIsSelectable) if enabled else Qt.ItemIsSelectable
            )
            self.resultList.addItem(item)
            self._resultIds.append(reg.id)

            if enabled and first_enabled_row < 0:
                first_enabled_row = idx
            if prev_id is not None and reg.id == prev_id:
                restore_row = idx

        has_items = self.resultList.count() > 0
        self.resultList.setVisible(has_items)
        self.emptyLabel.setVisible(not has_items)

        if has_items:
            if restore_row >= 0:
                self.resultList.setCurrentRow(restore_row)
            elif first_enabled_row >= 0:
                self.resultList.setCurrentRow(first_enabled_row)
            else:
                self.resultList.setCurrentRow(0)

        self._adjustPaletteHeight()

    def _moveSelection(self, delta: int):
        count = self.resultList.count()
        if count <= 0:
            return
        cur = self.resultList.currentRow()
        if cur < 0:
            cur = 0
        nxt = (cur + delta) % count
        self.resultList.setCurrentRow(nxt)
        item = self.resultList.item(nxt)
        if item is not None:
            self.resultList.scrollToItem(item)

    def _onItemClicked(self, item: QListWidgetItem):
        data = item.data(Qt.UserRole)
        if not isinstance(data, dict):
            return
        cid = data.get("id")
        if cid:
            self.executeCommand(cid)

    def executeCurrent(self) -> bool:
        """Execute the currently selected command if enabled."""
        cid = self.currentCommandId()
        if cid is None:
            return False
        return self.executeCommand(cid)

    def executeCommand(self, commandId: str) -> bool:
        """Close palette, restore focus, then execute the real QAction exactly once."""
        if self._executing:
            return False
        mgr = self._manager
        if mgr is None or not isQtValid(mgr):
            return False
        act = mgr.action(commandId)
        if act is None or not act.isVisible() or not act.isEnabled():
            return False

        self._executing = True
        try:
            self.closePalette(restoreFocus=True)
            triggered = mgr.execute(commandId)
            if triggered:
                self.commandTriggered.emit(commandId)
            return triggered
        finally:
            self._executing = False

    def reject(self):
        self.closePalette(restoreFocus=True)
        super().reject()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            event.accept()
            self.closePalette(restoreFocus=True)
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched, event):
        if watched is self.searchEdit and event.type() == QEvent.KeyPress:
            key = event.key()
            if key == Qt.Key_Down:
                self._moveSelection(1)
                return True
            if key == Qt.Key_Up:
                self._moveSelection(-1)
                return True
            if key == Qt.Key_PageDown:
                self._moveSelection(5)
                return True
            if key == Qt.Key_PageUp:
                self._moveSelection(-5)
                return True
            if key == Qt.Key_Home and self.resultList.count() > 0:
                if not self.searchEdit.text() or (event.modifiers() & Qt.ControlModifier):
                    self.resultList.setCurrentRow(0)
                    return True
            if key == Qt.Key_End and self.resultList.count() > 0:
                if not self.searchEdit.text() or (event.modifiers() & Qt.ControlModifier):
                    self.resultList.setCurrentRow(self.resultList.count() - 1)
                    return True
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self.executeCurrent()
                return True
            if key == Qt.Key_Escape:
                self.closePalette(restoreFocus=True)
                return True

        if (
            watched is self
            and self._closeOnDeactivate
            and event.type() == QEvent.WindowDeactivate
            and self.isVisible()
            and not self._isClosing
        ):
            self.closePalette(restoreFocus=False)
            return False

        return super().eventFilter(watched, event)


def _disconnectPaletteManagerConnections(connections: List[Tuple[weakref.ref, str, object]]):
    for mgr_ref, sig_name, slot in list(connections):
        mgr = mgr_ref()
        if mgr is None or not isQtValid(mgr):
            continue
        sig = getattr(mgr, sig_name, None)
        if sig is None:
            continue
        try:
            sig.disconnect(slot)
        except (RuntimeError, TypeError):
            pass
    connections.clear()
