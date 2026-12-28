# coding:utf-8
"""Reusable Fluent sidebar widgets for Liber Gallery (G3)."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QGridLayout,
    QListWidgetItem,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from qfluentwidgets import (
    DensityMode,
    ListWidget,
    ScrollArea,
    SemanticColor,
    colorToQss,
    density,
    designMetric,
    semanticColor,
)
from qfluentwidgets.common.font import getFont
from qfluentwidgets.common.material_surface import surface_spec
from qfluentwidgets.components.widgets._m3_utils import blendColors, drawFocusRing


# Custom item data roles for entryList rows
ROLE_ITEM_ID = Qt.UserRole
ROLE_ENTRY_ID = Qt.UserRole + 1
ROLE_DISPLAY_NAME = Qt.UserRole + 2
ROLE_ORIGIN = Qt.UserRole + 3
ROLE_KIND = Qt.UserRole + 4
ROLE_IS_COMPOSITE = Qt.UserRole + 5
ROLE_EXTRA_DEP = Qt.UserRole + 6
ROLE_SUMMARY = Qt.UserRole + 7

ORIGIN_LABELS: Dict[str, str] = {
    "official": "官方",
    "enhanced": "增强",
    "custom": "二开",
}

KIND_LABELS: Dict[str, str] = {
    "control": "",
    "family": "控件族",
    "composite": "组合页",
}


def density_sidebar_metrics() -> Dict[str, int]:
    """Return consistent spacing and sizing metrics for the current density mode."""
    mode = density()
    if mode == DensityMode.COMPACT:
        return {
            "tileHeight": 28,
            "tileGap": 3,
            "tilePadX": 8,
            "rowHeight": 32,
            "rowPadX": 10,
            "fontPx": 13,
            "badgeFontPx": 11,
            "sectionGap": 6,
            "panelMargin": 8,
        }
    if mode == DensityMode.COMFORTABLE:
        return {
            "tileHeight": 38,
            "tileGap": 6,
            "tilePadX": 12,
            "rowHeight": 42,
            "rowPadX": 12,
            "fontPx": 14,
            "badgeFontPx": 12,
            "sectionGap": 10,
            "panelMargin": 12,
        }
    # STANDARD
    return {
        "tileHeight": 32,
        "tileGap": 4,
        "tilePadX": 10,
        "rowHeight": 36,
        "rowPadX": 11,
        "fontPx": 14,
        "badgeFontPx": 11,
        "sectionGap": 8,
        "panelMargin": 10,
    }


def _alpha_color(color: QColor, alpha: int) -> QColor:
    c = QColor(color)
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def origin_badge_colors(origin: str, widget: Optional[QWidget] = None) -> Tuple[QColor, QColor, QColor]:
    """Return (bg, fg, border) QColors for a source badge using semantic/material tokens."""
    nav_spec = surface_spec(widget, "nav", "normal")
    if nav_spec.highContrast:
        bg = nav_spec.background
        if origin == "enhanced":
            fg = semanticColor(SemanticColor.SUCCESS, widget=widget)
            return bg, fg, fg
        if origin == "custom":
            return bg, nav_spec.accent, nav_spec.accent
        return bg, nav_spec.foreground, nav_spec.border

    if nav_spec.effectsAllowed:
        dark = nav_spec.dark
        if origin == "enhanced":
            fg = semanticColor(SemanticColor.SUCCESS, widget=widget)
            return _alpha_color(fg, 46 if dark else 34), fg, _alpha_color(fg, 118 if dark else 96)
        if origin == "custom":
            accent = nav_spec.accent
            return _alpha_color(accent, 46 if dark else 36), accent, _alpha_color(accent, 124 if dark else 102)
        fg = nav_spec.secondaryForeground
        return _alpha_color(fg, 28 if dark else 18), fg, nav_spec.border

    surface = semanticColor(SemanticColor.BG_SURFACE, widget=widget)
    if origin == "enhanced":
        bg = semanticColor(SemanticColor.SUCCESS_BG, widget=widget)
        fg = semanticColor(SemanticColor.SUCCESS, widget=widget)
        border = blendColors(bg, fg, 0.25)
        return bg, fg, border
    if origin == "custom":
        accent = semanticColor(SemanticColor.ACCENT, widget=widget)
        bg = blendColors(surface, accent, 0.14)
        border = blendColors(surface, accent, 0.34)
        return bg, accent, border
    # official (neutral, calm and clearly readable in both themes)
    fg = semanticColor(SemanticColor.TEXT_SECONDARY, widget=widget)
    border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=widget)
    bg = blendColors(surface, fg, 0.08)
    return bg, fg, border


class CategoryTileButton(QAbstractButton):
    """Compact checkable tile for a functional category in the left navigation grid."""

    confirmRequested = Signal(str)

    def __init__(self, type_id: str, label: str, description: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._type_id = str(type_id)
        self._label = str(label)
        self._count = 0
        self._hovered = False
        self._pressed = False

        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setToolTip(f"{label}：{description}" if description else label)
        self._sync_metrics()
        self._sync_accessible_name()

    def typeId(self) -> str:
        return self._type_id

    def label(self) -> str:
        return self._label

    def count(self) -> int:
        return self._count

    def setCount(self, count: int) -> None:
        val = max(0, int(count))
        if self._count != val:
            self._count = val
            self._sync_accessible_name()
            self.update()

    def setChecked(self, checked: bool) -> None:
        if self.isChecked() != bool(checked):
            super().setChecked(bool(checked))
            self._sync_accessible_name()
            self.update()

    def _sync_accessible_name(self) -> None:
        state = "已选中" if self.isChecked() else "未选中"
        self.setAccessibleName(f"{self._label}，{self._count} 项，{state}")

    def _sync_metrics(self) -> None:
        m = density_sidebar_metrics()
        f = getFont(m["fontPx"])
        self.setFont(f)
        self.setFixedHeight(max(m["tileHeight"], QFontMetrics(f).height() + 10))

    def requiredWidth(self) -> int:
        m = density_sidebar_metrics()
        f = getFont(m["fontPx"])
        f.setBold(True)
        fm = QFontMetrics(f)
        cf = getFont(m["badgeFontPx"])
        cfm = QFontMetrics(cf)
        dot_space = 12
        gap = 6
        count_w = cfm.horizontalAdvance("999")
        return m["tilePadX"] * 2 + dot_space + fm.horizontalAdvance(self._label) + gap + count_w

    def sizeHint(self) -> QSize:
        m = density_sidebar_metrics()
        return QSize(max(112, self.requiredWidth()), max(m["tileHeight"], self.fontMetrics().height() + 10))

    def minimumSizeHint(self) -> QSize:
        return QSize(92, self.height())

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._pressed = False
        super().mouseReleaseEvent(event)
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            event.accept()
            self.confirmRequested.emit(self._type_id)
            return
        super().keyPressEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        m = density_sidebar_metrics()
        radius = max(5, int(designMetric("controlRadius", self, 4)) + 2)
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)

        checked = self.isChecked()
        nav_spec = surface_spec(self, "nav", "normal")
        accent = nav_spec.accent
        fg_primary = nav_spec.foreground
        fg_secondary = nav_spec.secondaryForeground
        fg_disabled = semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
        border_subtle = nav_spec.border
        border_w = float(nav_spec.borderWidth)

        # Background fill + subtle border
        if checked:
            if nav_spec.highContrast:
                sel_spec = surface_spec(self, "nav", "selected")
                fill = sel_spec.background
                border = sel_spec.accent
            elif nav_spec.effectsAllowed:
                fill = _alpha_color(accent, 44 if nav_spec.dark else 38)
                border = _alpha_color(accent, 122 if nav_spec.dark else 108)
            else:
                surface = semanticColor(SemanticColor.BG_SURFACE, widget=self)
                fill = blendColors(surface, accent, 0.16)
                border = blendColors(surface, accent, 0.42)
            painter.setBrush(fill)
            painter.setPen(QPen(border, border_w))
            painter.drawRoundedRect(rect, radius, radius)
        elif self._pressed:
            press_spec = surface_spec(self, "nav", "pressed")
            painter.setBrush(press_spec.background)
            painter.setPen(QPen(press_spec.border if nav_spec.highContrast else border_subtle, border_w))
            painter.drawRoundedRect(rect, radius, radius)
        elif self._hovered:
            hover_spec = surface_spec(self, "nav", "hover")
            painter.setBrush(hover_spec.background)
            painter.setPen(QPen(hover_spec.border if nav_spec.highContrast else border_subtle, border_w))
            painter.drawRoundedRect(rect, radius, radius)

        pad_x = m["tilePadX"]
        text_left = rect.left() + pad_x

        # Selection marker dot (distinct from list row left bar & focus ring)
        if checked:
            dot_r = 3.0
            dot_center = QPointF(text_left + dot_r, rect.center().y())
            painter.setPen(Qt.NoPen)
            painter.setBrush(accent)
            painter.drawEllipse(dot_center, dot_r, dot_r)
            text_left += dot_r * 2 + 6
        elif self._type_id == "ALL":
            # Subtle hollow ring for unselected "全部类别" so hierarchy is clear
            dot_r = 2.6
            dot_center = QPointF(text_left + dot_r, rect.center().y())
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(fg_secondary, 1.2))
            painter.drawEllipse(dot_center, dot_r, dot_r)
            text_left += dot_r * 2 + 6

        # Count label on right
        count_font = getFont(m["badgeFontPx"])
        if checked:
            count_font.setBold(True)
        cfm = QFontMetrics(count_font)
        count_str = str(self._count)
        count_w = max(cfm.horizontalAdvance(count_str), cfm.horizontalAdvance("0")) + 2
        count_rect = QRectF(rect.right() - pad_x - count_w, rect.top(), count_w, rect.height())

        if checked:
            painter.setPen(accent)
        elif self._count == 0:
            painter.setPen(fg_disabled)
        else:
            painter.setPen(fg_secondary)
        painter.setFont(count_font)
        painter.drawText(count_rect, int(Qt.AlignRight | Qt.AlignVCenter), count_str)

        # Category label (elided cleanly)
        label_font = getFont(m["fontPx"])
        label_font.setBold(checked)
        painter.setFont(label_font)
        if checked:
            painter.setPen(fg_primary)
        elif self._count == 0:
            painter.setPen(fg_disabled)
        else:
            painter.setPen(fg_primary)

        label_w = max(12.0, count_rect.left() - text_left - 6.0)
        elided = QFontMetrics(label_font).elidedText(self._label, Qt.ElideRight, int(label_w))
        label_rect = QRectF(text_left, rect.top(), label_w, rect.height())
        painter.drawText(label_rect, int(Qt.AlignLeft | Qt.AlignVCenter), elided)

        # Focus ring drawn independently of selection
        if self.hasFocus():
            drawFocusRing(painter, QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0), radius, self, nav_spec.focusRing, 2.0)

        painter.end()


class CategoryGridWidget(ScrollArea):
    """Adaptive 2-column / 1-column functional category grid with arrow-key navigation."""

    categorySelected = Signal(str)

    def __init__(self, types: List[Dict[str, str]], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("GalleryCategoryGrid")
        self.setWidgetResizable(True)
        self.setFrameShape(ScrollArea.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAccessibleName("功能类别")

        self._types = list(types)
        self._active_type_id = "ALL"
        self._columns = 2
        self._tiles: List[CategoryTileButton] = []
        self._tile_map: Dict[str, CategoryTileButton] = {}

        self._inner = QWidget(self)
        self._inner.setObjectName("GalleryCategoryGridInner")
        self._inner.setAttribute(Qt.WA_StyledBackground, True)
        self._grid = QGridLayout(self._inner)
        self._grid.setContentsMargins(0, 2, 2, 2)
        m = density_sidebar_metrics()
        self._grid.setHorizontalSpacing(m["tileGap"])
        self._grid.setVerticalSpacing(m["tileGap"])

        # Virtual "ALL" entry first
        all_tile = CategoryTileButton("ALL", "全部类别", "清除类别限制，查看全部功能类别", self._inner)
        all_tile.setChecked(True)
        self._register_tile(all_tile)

        for t in self._types:
            tid = str(t["id"])
            label = str(t.get("label", tid))
            desc = str(t.get("description", ""))
            tile = CategoryTileButton(tid, label, desc, self._inner)
            self._register_tile(tile)

        self.setWidget(self._inner)
        self._relayout(force=True)
        self.refreshTheme()

    def _register_tile(self, tile: CategoryTileButton) -> None:
        tile.clicked.connect(lambda _checked=False, tid=tile.typeId(): self._emit_selected(tid))
        tile.confirmRequested.connect(self._emit_selected)
        tile.installEventFilter(self)
        self._tiles.append(tile)
        self._tile_map[tile.typeId()] = tile

    def _emit_selected(self, type_id: str) -> None:
        self.categorySelected.emit(type_id)

    def columnCount(self) -> int:
        return self._columns

    def tiles(self) -> List[CategoryTileButton]:
        return list(self._tiles)

    def tileFor(self, type_id: str) -> Optional[CategoryTileButton]:
        return self._tile_map.get(type_id)

    def activeType(self) -> str:
        return self._active_type_id

    def setActiveType(self, type_id: str) -> None:
        tid = type_id or "ALL"
        self._active_type_id = tid
        for k, tile in self._tile_map.items():
            tile.setChecked(k == tid)
        self.ensureActiveVisible()

    def setCounts(self, counts: Dict[str, int]) -> None:
        for tid, tile in self._tile_map.items():
            tile.setCount(int(counts.get(tid, 0)))

    def ensureActiveVisible(self) -> None:
        tile = self._tile_map.get(self._active_type_id)
        if tile is not None:
            self.ensureWidgetVisible(tile, 4, 8)

    def _min_two_col_width(self) -> int:
        m = density_sidebar_metrics()
        # Measure based on longest label so 2-column mode never squeezes text into unreadability
        max_req = max((t.requiredWidth() for t in self._tiles), default=110)
        # Allow modest elision before collapsing to 1 column
        comfortable = max(108, min(max_req, 132))
        return comfortable * 2 + m["tileGap"] + 6

    def _relayout(self, *, force: bool = False) -> None:
        vp_w = self.viewport().width() if self.viewport() is not None else self.width()
        target_cols = 2 if (vp_w <= 0 or vp_w >= self._min_two_col_width()) else 1
        if not force and target_cols == self._columns:
            return
        self._columns = target_cols
        m = density_sidebar_metrics()
        self._grid.setHorizontalSpacing(m["tileGap"])
        self._grid.setVerticalSpacing(m["tileGap"])

        while self._grid.count():
            self._grid.takeAt(0)

        for idx, tile in enumerate(self._tiles):
            r = idx // self._columns
            c = idx % self._columns
            self._grid.addWidget(tile, r, c)

        for c in range(2):
            self._grid.setColumnStretch(c, 1 if c < self._columns else 0)
        row_count = (len(self._tiles) + self._columns - 1) // self._columns
        self._grid.setRowStretch(row_count, 1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout(force=False)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._relayout(force=False)

    def eventFilter(self, obj, event) -> bool:
        if isinstance(obj, CategoryTileButton) and event.type() == QEvent.KeyPress:
            key = event.key()
            if key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End):
                try:
                    idx = self._tiles.index(obj)
                except ValueError:
                    return super().eventFilter(obj, event)
                cols = self._columns
                total = len(self._tiles)
                if key == Qt.Key_Right:
                    nxt = min(total - 1, idx + 1)
                elif key == Qt.Key_Left:
                    nxt = max(0, idx - 1)
                elif key == Qt.Key_Down:
                    nxt = idx + cols if idx + cols < total else idx
                elif key == Qt.Key_Up:
                    nxt = idx - cols if idx - cols >= 0 else idx
                elif key == Qt.Key_Home:
                    nxt = 0
                else:
                    nxt = total - 1
                if nxt != idx:
                    target = self._tiles[nxt]
                    target.setFocus(Qt.TabFocusReason)
                    self.ensureWidgetVisible(target, 4, 8)
                return True
        return super().eventFilter(obj, event)

    def refreshTheme(self) -> None:
        for tile in self._tiles:
            tile._sync_metrics()
            tile.update()
        self._relayout(force=True)
        static_qss = "#GalleryCategoryGrid, #GalleryCategoryGridInner { background: transparent; border: none; }"
        if self.styleSheet() != static_qss:
            self.setStyleSheet(static_qss)
        self._inner.update()


class EntryItemDelegate(QStyledItemDelegate):
    """Crisp Fluent control list row renderer with left accent bar and right source tag."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.hoverRow = -1
        self.pressedRow = -1
        self.selectedRows = set()

    def setHoverRow(self, row: int) -> None:
        self.hoverRow = row

    def setPressedRow(self, row: int) -> None:
        self.pressedRow = row

    def setSelectedRows(self, indexes) -> None:
        self.selectedRows = {idx.row() for idx in indexes}

    def setCheckedColor(self, light, dark) -> None:
        pass

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        m = density_sidebar_metrics()
        f = getFont(m["fontPx"])
        h = max(m["rowHeight"], QFontMetrics(f).height() + 12)
        return QSize(option.rect.width(), h)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)

        widget = option.widget
        m = density_sidebar_metrics()
        radius = max(5, int(designMetric("controlRadius", widget, 4)) + 2)
        outer = QRectF(option.rect)
        row_rect = outer.adjusted(2.0, 1.5, -2.0, -1.5)

        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        focused = bool(option.state & QStyle.State_HasFocus)

        nav_spec = surface_spec(widget, "nav", "normal")
        accent = nav_spec.accent
        fg_primary = nav_spec.foreground
        fg_secondary = nav_spec.secondaryForeground
        border_w = float(nav_spec.borderWidth)

        # Row background
        if selected:
            if nav_spec.highContrast:
                sel_spec = surface_spec(widget, "nav", "selected")
                fill = sel_spec.background
                painter.setBrush(fill)
                painter.setPen(QPen(sel_spec.accent, border_w))
            elif nav_spec.effectsAllowed:
                fill = _alpha_color(accent, 40 if nav_spec.dark else 34)
                painter.setBrush(fill)
                painter.setPen(Qt.NoPen)
            else:
                surface = semanticColor(SemanticColor.BG_SURFACE, widget=widget)
                fill = blendColors(surface, accent, 0.13)
                painter.setBrush(fill)
                painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(row_rect, radius, radius)
            # Signature Fluent 3px left selection indicator bar
            bar_h = min(row_rect.height() - 12.0, 18.0)
            bar_y = row_rect.center().y() - bar_h / 2.0
            bar_rect = QRectF(row_rect.left() + 2.0, bar_y, 3.0, max(10.0, bar_h))
            painter.setBrush(accent)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(bar_rect, 1.5, 1.5)
        elif hovered:
            hover_spec = surface_spec(widget, "nav", "hover")
            painter.setBrush(hover_spec.background)
            painter.setPen(QPen(hover_spec.border, border_w) if nav_spec.highContrast else Qt.NoPen)
            painter.drawRoundedRect(row_rect, radius, radius)

        # Source badge (right-aligned)
        origin = str(index.data(ROLE_ORIGIN) or "custom")
        badge_text = ORIGIN_LABELS.get(origin, "二开")
        badge_bg, badge_fg, badge_border = origin_badge_colors(origin, widget)

        badge_font = getFont(m["badgeFontPx"])
        bfm = QFontMetrics(badge_font)
        badge_pad_x = 6
        badge_w = bfm.horizontalAdvance(badge_text) + badge_pad_x * 2
        badge_h = min(row_rect.height() - 10.0, max(18.0, float(bfm.height() + 4)))
        badge_rect = QRectF(
            row_rect.right() - m["rowPadX"] + 2.0 - badge_w,
            row_rect.center().y() - badge_h / 2.0,
            badge_w,
            badge_h,
        )
        painter.setBrush(badge_bg)
        painter.setPen(QPen(badge_border, border_w if nav_spec.highContrast else 1.0))
        painter.drawRoundedRect(badge_rect, 4.0, 4.0)
        painter.setFont(badge_font)
        painter.setPen(badge_fg)
        painter.drawText(badge_rect, int(Qt.AlignCenter), badge_text)

        right_edge = badge_rect.left() - 6.0

        # Optional "组合页" text label per design doc 2.2
        kind = str(index.data(ROLE_KIND) or "")
        is_composite = bool(index.data(ROLE_IS_COMPOSITE)) or kind == "composite"
        if is_composite and right_edge - row_rect.left() > 140:
            comp_font = getFont(m["badgeFontPx"])
            cfm = QFontMetrics(comp_font)
            comp_text = "组合页"
            comp_w = cfm.horizontalAdvance(comp_text) + 2
            comp_rect = QRectF(right_edge - comp_w, row_rect.top(), comp_w, row_rect.height())
            painter.setFont(comp_font)
            painter.setPen(fg_secondary)
            painter.drawText(comp_rect, int(Qt.AlignRight | Qt.AlignVCenter), comp_text)
            right_edge = comp_rect.left() - 6.0

        # Display name (elided cleanly)
        display_name = str(index.data(ROLE_DISPLAY_NAME) or index.data(Qt.DisplayRole) or "")
        text_left = row_rect.left() + m["rowPadX"] + 2.0
        name_w = max(24.0, right_edge - text_left)
        name_font = getFont(m["fontPx"])
        if selected:
            name_font.setBold(True)
        painter.setFont(name_font)
        painter.setPen(fg_primary)
        elided_name = QFontMetrics(name_font).elidedText(display_name, Qt.ElideRight, int(name_w))
        name_rect = QRectF(text_left, row_rect.top(), name_w, row_rect.height())
        painter.drawText(name_rect, int(Qt.AlignLeft | Qt.AlignVCenter), elided_name)

        # Keyboard focus outline distinct from selection fill
        if focused:
            drawFocusRing(painter, row_rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, widget, nav_spec.focusRing, 1.8)

        painter.restore()


class EntryListWidget(ListWidget):
    """Fluent control list widget with clean Enter-to-preview handling."""

    returnPressed = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("GalleryEntryList")
        self.setUniformItemSizes(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerItem)
        self.setMouseTracking(True)
        self.setFrameShape(ListWidget.NoFrame)
        self.setSpacing(1)
        self.setItemDelegate(EntryItemDelegate(self))
        self.setAccessibleName("同类控件列表")

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            cur = self.currentItem()
            if cur is not None:
                self.returnPressed.emit(str(cur.data(ROLE_ITEM_ID) or ""))
                event.accept()
                return
        super().keyPressEvent(event)

    def refreshTheme(self) -> None:
        self.doItemsLayout()
        self.viewport().update()
