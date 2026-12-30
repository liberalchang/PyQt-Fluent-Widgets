# coding:utf-8
"""Styled list and table view/widget variants reusing Fluent item delegates."""
from typing import Optional, Union

from PySide6.QtCore import QModelIndex, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QFrame,
    QListView,
    QListWidgetItem,
    QStyleOptionViewItem,
    QTableView,
    QWidget,
)

from ...common.color import autoFallbackThemeColor
from ...common.design_tokens import SemanticColor, semanticColor
from ...common.font import getFont
from ...common.icon import FluentIconBase
from ...common.material_surface import (
    SurfaceRole,
    subscribe_material_surface,
    surface_spec,
)
from ...common.style_sheet import setCustomStyleSheet
from ._m3_utils import blendColors, paintIcon
from .list_view import ListItemDelegate, ListView, ListWidget
from .table_view import (
    TableItemDelegate,
    TableView,
    TableWidget,
)

# Custom roles for CategoryCardListView / CategoryCardListWidget
SUBTITLE_ROLE = Qt.ItemDataRole.UserRole + 101
CATEGORY_ROLE = Qt.ItemDataRole.UserRole + 102
BADGE_ROLE = Qt.ItemDataRole.UserRole + 103


def _connect_selection_sync(view) -> None:
    """Keep delegate selectedRows synced with programmatic/keyboard selection."""
    sm = view.selectionModel()
    prev = getattr(view, "_connectedSelectionModel", None)
    if prev is sm:
        return
    if prev is not None:
        try:
            prev.selectionChanged.disconnect(view._syncSelectionRows)
        except (RuntimeError, TypeError, AttributeError):
            pass
    view._connectedSelectionModel = sm
    if sm is not None:
        sm.selectionChanged.connect(view._syncSelectionRows)


class _SelectionSyncMixin:
    """Mixin ensuring delegate row highlights stay synced with QItemSelectionModel."""

    def _initSelectionSync(self):
        _connect_selection_sync(self)
        self.updateSelectedRows()

    def _syncSelectionRows(self, *_args):
        self.updateSelectedRows()

    def setModel(self, model):
        super().setModel(model)
        _connect_selection_sync(self)
        self.updateSelectedRows()


# ============================================================================
# List Delegates & Variants
# ============================================================================

class _RoundListItemDelegate(ListItemDelegate):
    """List delegate with pronounced rounded-pill item geometry and readable selection."""

    def __init__(self, parent: QListView, radius: int = 10, transparent: bool = False):
        super().__init__(parent)
        self.margin = 3
        self._radius = int(radius)
        self._transparent = bool(transparent)

    def setRadius(self, radius: int):
        self._radius = max(0, int(radius))
        self.parent().viewport().update()

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        return QSize(size.width(), max(38, size.height() + 4))

    def _drawBackground(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        rect = QRectF(option.rect).adjusted(6, 1, -6, -1)
        painter.drawRoundedRect(rect, self._radius, self._radius)

    def _drawIndicator(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        y, h = option.rect.y(), option.rect.height()
        ph = round(0.32 * h if self.pressedRow == index.row() else 0.24 * h)
        color = (
            autoFallbackThemeColor(self.lightCheckedColor, self.darkCheckedColor)
            if (self.lightCheckedColor.isValid() or self.darkCheckedColor.isValid())
            else semanticColor(SemanticColor.ACCENT, widget=self.parent())
        )
        painter.setBrush(color)
        painter.drawRoundedRect(9, ph + y, 3, max(8, h - 2 * ph), 1.5, 1.5)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        is_selected = index.row() in self.selectedRows
        super().paint(painter, option, index)
        # Subtle focus outline on selected item when view has focus
        if is_selected and self.parent().hasFocus():
            rect = QRectF(option.rect).adjusted(6, self.margin + 1, -6, -self.margin - 1)
            pen = QPen(semanticColor(SemanticColor.FOCUS_RING, widget=self.parent()), 1.5)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(rect, self._radius, self._radius)
        painter.restore()


class _CategoryCardListDelegate(ListItemDelegate):
    """Card-styled list item delegate supporting title, subtitle, category label, badge, and icon."""

    def __init__(self, parent: QListView, radius: int = 10):
        super().__init__(parent)
        self.margin = 5
        self._radius = int(radius)

    def sizeHint(self, option, index):
        category = index.data(CATEGORY_ROLE)
        subtitle = index.data(SUBTITLE_ROLE)
        h = 62 if subtitle else 48
        if category:
            h += 22
        return QSize(max(180, option.rect.width()), h + self.margin * 2)

    def _cardRect(self, option: QStyleOptionViewItem, index: QModelIndex) -> QRectF:
        rect = QRectF(option.rect).adjusted(8, self.margin, -8, -self.margin)
        if index.data(CATEGORY_ROLE):
            rect.setTop(rect.top() + 22)
        return rect

    def updateEditorGeometry(self, editor: QWidget, option: QStyleOptionViewItem, index: QModelIndex):
        card = self._cardRect(option, index)
        has_icon = index.data(Qt.ItemDataRole.DecorationRole) is not None
        left = int(card.left() + (46 if has_icon else 16))
        width = max(60, int(card.right() - 16 - left))
        h = min(32, max(24, int(card.height() - 12)))
        y = int(card.center().y() - h / 2)
        editor.setGeometry(left, y, width, h)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        painter.save()
        painter.setRenderHints(
            QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
        )
        view = self.parent()
        enabled = view.isEnabled() and bool(index.flags() & Qt.ItemFlag.ItemIsEnabled)
        is_hover = self.hoverRow == index.row()
        is_pressed = self.pressedRow == index.row()
        is_selected = index.row() in self.selectedRows

        spec = surface_spec(
            view,
            SurfaceRole.CARD,
            "disabled" if not enabled else ("selected" if is_selected else ("pressed" if is_pressed else ("hover" if is_hover else "normal"))),
        )
        accent = (
            autoFallbackThemeColor(self.lightCheckedColor, self.darkCheckedColor)
            if (self.lightCheckedColor.isValid() or self.darkCheckedColor.isValid())
            else spec.accent
        )

        # Optional category header above card
        category = index.data(CATEGORY_ROLE)
        if category:
            cat_rect = QRectF(option.rect.left() + 12, option.rect.top() + 4, option.rect.width() - 24, 18)
            painter.setFont(getFont(11))
            painter.setPen(semanticColor(SemanticColor.TEXT_SECONDARY, widget=view))
            painter.drawText(cat_rect, Qt.AlignLeft | Qt.AlignVCenter, str(category))

        card = self._cardRect(option, index)

        # Card surface fill & border
        bg_role = index.data(Qt.ItemDataRole.BackgroundRole)
        bg = QBrush(bg_role).color() if bg_role is not None else spec.background
        if is_selected and enabled:
            tint = QColor(accent)
            tint.setAlpha(30 if spec.dark else 20)
            bg = blendColors(spec.background, tint, 0.85) if spec.background.alpha() > 0 else tint
            border = accent
            bw = 1.6
        else:
            border = accent if (view.hasFocus() and is_selected) else spec.border
            bw = spec.borderWidth

        painter.setBrush(bg)
        painter.setPen(QPen(border, bw))
        painter.drawRoundedRect(card, self._radius, self._radius)

        # Left accent pill on selection
        if is_selected and enabled:
            painter.setPen(Qt.NoPen)
            painter.setBrush(accent)
            painter.drawRoundedRect(
                QRectF(card.left() + 3, card.top() + 10, 3, max(10, card.height() - 20)),
                1.5,
                1.5,
            )

        # Leading icon
        x = card.left() + 16
        deco = index.data(Qt.ItemDataRole.DecorationRole)
        if deco is not None:
            icon_rect = QRectF(x, card.center().y() - 10, 20, 20)
            if isinstance(deco, (QIcon, FluentIconBase, str)):
                paintIcon(deco, painter, icon_rect, enabled=enabled)
            x += 30

        # Trailing badge
        right_edge = card.right() - 14
        badge = index.data(BADGE_ROLE)
        if badge:
            badge_text = str(badge)
            painter.setFont(getFont(11))
            bw_px = max(24, painter.fontMetrics().horizontalAdvance(badge_text) + 14)
            badge_rect = QRectF(right_edge - bw_px, card.center().y() - 10, bw_px, 20)
            b_fill = QColor(accent)
            b_fill.setAlpha(36)
            painter.setPen(Qt.NoPen)
            painter.setBrush(b_fill)
            painter.drawRoundedRect(badge_rect, 10, 10)
            painter.setPen(accent if enabled else semanticColor(SemanticColor.TEXT_DISABLED, widget=view))
            painter.drawText(badge_rect, Qt.AlignCenter, badge_text)
            right_edge = badge_rect.left() - 8

        # Text (title + optional subtitle)
        title = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        subtitle = index.data(SUBTITLE_ROLE)
        fg_primary = index.data(Qt.ItemDataRole.ForegroundRole)
        title_color = (
            QBrush(fg_primary).color()
            if fg_primary is not None
            else semanticColor(
                SemanticColor.TEXT_PRIMARY if enabled else SemanticColor.TEXT_DISABLED,
                widget=view,
            )
        )
        text_w = max(0.0, right_edge - x)
        if subtitle:
            painter.setFont(getFont(13))
            painter.setPen(title_color)
            painter.drawText(
                QRectF(x, card.top() + 8, text_w, card.height() * 0.45),
                Qt.AlignLeft | Qt.AlignVCenter,
                title,
            )
            painter.setFont(getFont(11))
            painter.setPen(semanticColor(SemanticColor.TEXT_SECONDARY, widget=view))
            painter.drawText(
                QRectF(x, card.top() + card.height() * 0.48, text_w, card.height() * 0.40),
                Qt.AlignLeft | Qt.AlignVCenter,
                str(subtitle),
            )
        else:
            painter.setFont(getFont(13))
            painter.setPen(title_color)
            painter.drawText(
                QRectF(x, card.top(), text_w, card.height()),
                Qt.AlignLeft | Qt.AlignVCenter,
                title,
            )

        painter.restore()


class _RoundListMixin(_SelectionSyncMixin):
    """Shared styling and behavior for rounded list views/widgets."""

    _TRANSPARENT = False

    def _initRoundList(self, radius: int = 10):
        self._borderRadius = int(radius)
        self.setItemDelegate(_RoundListItemDelegate(self, radius=max(6, radius - 2), transparent=self._TRANSPARENT))
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setViewportMargins(2, 4, 2, 4)
        self._initSelectionSync()
        subscribe_material_surface(self, self._applyRoundListStyle)
        self._applyRoundListStyle()

    def borderRadius(self) -> int:
        """Return corner radius in logical pixels."""
        return self._borderRadius

    def setBorderRadius(self, radius: int):
        """Set corner radius in logical pixels."""
        self._borderRadius = max(0, int(radius))
        if isinstance(self.delegate, _RoundListItemDelegate):
            self.delegate.setRadius(max(4, self._borderRadius - 2))
        self._applyRoundListStyle()

    def _applyRoundListStyle(self):
        spec = surface_spec(self, SurfaceRole.CARD, "disabled" if not self.isEnabled() else "normal")
        border_rgba = (
            f"rgba({spec.border.red()}, {spec.border.green()}, "
            f"{spec.border.blue()}, {spec.border.alpha()})"
        )
        if self._TRANSPARENT:
            bg_css = "transparent"
            pal = self.palette()
            pal.setColor(QPalette.Base, QColor(0, 0, 0, 0))
            pal.setColor(QPalette.Window, QColor(0, 0, 0, 0))
            self.setPalette(pal)
            vp = self.viewport()
            if vp is not None:
                vp.setAutoFillBackground(False)
                vp.setPalette(pal)
        else:
            bg = spec.background
            bg_css = f"rgba({bg.red()}, {bg.green()}, {bg.blue()}, {bg.alpha()})"
        qss = (
            f"QListView, QListWidget {{"
            f" background-color: {bg_css};"
            f" border: 1px solid {border_rgba};"
            f" border-radius: {self._borderRadius}px;"
            f" outline: none;"
            f"}}"
        )
        setCustomStyleSheet(self, qss, qss)

    def _applySurfaceTokens(self):
        super()._applySurfaceTokens()
        if hasattr(self, "_borderRadius"):
            self._applyRoundListStyle()


class RoundListView(_RoundListMixin, ListView):
    """Rounded Fluent ListView with opaque surface, rounded outline, and pill selection."""

    _TRANSPARENT = False

    def __init__(self, parent: Optional[QWidget] = None, radius: int = 10):
        """Initialize RoundListView."""
        super().__init__(parent)
        self._initRoundList(radius=radius)
        self.setAccessibleName("圆角列表视图")


class RoundListWidget(_RoundListMixin, ListWidget):
    """Rounded Fluent ListWidget with opaque surface, rounded outline, and pill selection."""

    _TRANSPARENT = False

    def __init__(self, parent: Optional[QWidget] = None, radius: int = 10):
        """Initialize RoundListWidget."""
        super().__init__(parent)
        self._initRoundList(radius=radius)
        self.setAccessibleName("圆角列表组件")


class TransparentRoundListView(RoundListView):
    """Transparent outlined rounded ListView letting parent surface show through."""

    _TRANSPARENT = True

    def __init__(self, parent: Optional[QWidget] = None, radius: int = 10):
        """Initialize TransparentRoundListView."""
        super().__init__(parent=parent, radius=radius)
        self.setAccessibleName("透明圆角列表视图")


class TransparentRoundListWidget(RoundListWidget):
    """Transparent outlined rounded ListWidget letting parent surface show through."""

    _TRANSPARENT = True

    def __init__(self, parent: Optional[QWidget] = None, radius: int = 10):
        """Initialize TransparentRoundListWidget."""
        super().__init__(parent=parent, radius=radius)
        self.setAccessibleName("透明圆角列表组件")


class _CategoryCardListMixin(_SelectionSyncMixin):
    """Shared mixin for category card list views/widgets."""

    def _initCategoryCardList(self):
        self.setItemDelegate(_CategoryCardListDelegate(self, radius=10))
        self.setSpacing(2)
        self.setUniformItemSizes(False)
        self.setViewportMargins(2, 4, 2, 4)
        self._initSelectionSync()
        subscribe_material_surface(self, self._applyCardListStyle)
        self._applyCardListStyle()

    def _applyCardListStyle(self):
        qss = "QListView, QListWidget { background: transparent; border: none; outline: none; }"
        setCustomStyleSheet(self, qss, qss)
        vp = self.viewport()
        if vp is not None:
            vp.setAutoFillBackground(False)
            vp.update()

    def _applySurfaceTokens(self):
        super()._applySurfaceTokens()
        self._applyCardListStyle()


class CategoryCardListView(_CategoryCardListMixin, ListView):
    """ListView rendering each row as a themed card with optional category, subtitle, and badge."""

    SUBTITLE_ROLE = SUBTITLE_ROLE
    CATEGORY_ROLE = CATEGORY_ROLE
    BADGE_ROLE = BADGE_ROLE

    def __init__(self, parent: Optional[QWidget] = None):
        """Initialize CategoryCardListView."""
        super().__init__(parent)
        self._initCategoryCardList()
        self.setAccessibleName("分类卡片列表视图")


class CategoryCardListWidget(_CategoryCardListMixin, ListWidget):
    """ListWidget rendering each row as a themed card with helper ``addCardItem`` API."""

    SUBTITLE_ROLE = SUBTITLE_ROLE
    CATEGORY_ROLE = CATEGORY_ROLE
    BADGE_ROLE = BADGE_ROLE

    def __init__(self, parent: Optional[QWidget] = None):
        """Initialize CategoryCardListWidget."""
        super().__init__(parent)
        self._initCategoryCardList()
        self.setAccessibleName("分类卡片列表组件")

    def addCardItem(
        self,
        title: str,
        subtitle: str = "",
        *,
        category: str = "",
        badge: str = "",
        icon: Optional[Union[QIcon, FluentIconBase, str]] = None,
        editable: bool = False,
    ) -> QListWidgetItem:
        """Append a styled card item with optional subtitle, category header, badge, and icon."""
        item = QListWidgetItem(title)
        if subtitle:
            item.setData(SUBTITLE_ROLE, subtitle)
        if category:
            item.setData(CATEGORY_ROLE, category)
        if badge:
            item.setData(BADGE_ROLE, badge)
        if icon is not None:
            item.setData(Qt.ItemDataRole.DecorationRole, icon)
        if editable:
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
        self.addItem(item)
        return item


# ============================================================================
# Table Delegates & Variants
# ============================================================================

class _RoundTableItemDelegate(TableItemDelegate):
    """Table item delegate with larger rounded row selection corners."""

    def __init__(self, parent: QTableView, radius: int = 8):
        super().__init__(parent)
        self._radius = int(radius)

    def _drawBackground(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        r = self._radius
        col_count = index.model().columnCount(index.parent())
        if col_count == 1:
            painter.drawRoundedRect(option.rect.adjusted(6, 0, -6, 0), r, r)
        elif index.column() == 0:
            painter.drawRoundedRect(option.rect.adjusted(6, 0, r + 1, 0), r, r)
        elif index.column() == col_count - 1:
            painter.drawRoundedRect(option.rect.adjusted(-r - 1, 0, -6, 0), r, r)
        else:
            painter.drawRect(option.rect.adjusted(-1, 0, 1, 0))


class _LineTableItemDelegate(TableItemDelegate):
    """Table item delegate drawing clean horizontal bottom-border row dividers."""

    def __init__(self, parent: QTableView):
        super().__init__(parent)
        self.margin = 0

    def _drawBackground(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        painter.drawRect(option.rect)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        super().paint(painter, option, index)
        painter.save()
        border = surface_spec(self.parent(), SurfaceRole.DATA, "normal").border
        line_color = QColor(border)
        line_color.setAlpha(max(line_color.alpha(), 36))
        painter.setPen(QPen(line_color, 1))
        y = option.rect.bottom()
        painter.drawLine(option.rect.left(), y, option.rect.right(), y)
        painter.restore()


class _GridTableItemDelegate(TableItemDelegate):
    """Table item delegate drawing crisp 2D grid cell borders and readable selection."""

    def __init__(self, parent: QTableView):
        super().__init__(parent)
        self.margin = 0

    def _drawBackground(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        painter.drawRect(option.rect)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        super().paint(painter, option, index)
        painter.save()
        view = self.parent()
        border = surface_spec(view, SurfaceRole.DATA, "normal").border
        grid_color = QColor(border)
        grid_color.setAlpha(max(grid_color.alpha(), 52))
        painter.setPen(QPen(grid_color, 1))
        r = option.rect
        # Draw bottom and right cell borders; left border for col 0; top for row 0
        painter.drawLine(r.left(), r.bottom(), r.right(), r.bottom())
        painter.drawLine(r.right(), r.top(), r.right(), r.bottom())
        if index.column() == 0:
            painter.drawLine(r.left(), r.top(), r.left(), r.bottom())
        if index.row() == 0:
            painter.drawLine(r.left(), r.top(), r.right(), r.top())

        # Crisp cell focus indicator when selected & focused
        if index == view.currentIndex() and view.hasFocus():
            accent = semanticColor(SemanticColor.FOCUS_RING, widget=view)
            painter.setPen(QPen(accent, 1.5))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(r.adjusted(1, 1, -1, -1))
        painter.restore()


class _RoundTableMixin(_SelectionSyncMixin):
    """Shared styling for rounded table views/widgets."""

    def _initRoundTable(self, radius: int = 10):
        self._borderRadius = int(radius)
        self.setItemDelegate(_RoundTableItemDelegate(self, radius=max(6, radius - 2)))
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setBorderVisible(True)
        self._initSelectionSync()
        subscribe_material_surface(self, self._applyRoundTableStyle)
        self._applyRoundTableStyle()

    def borderRadius(self) -> int:
        """Return corner radius in logical pixels."""
        return self._borderRadius

    def setBorderRadius(self, radius: int):
        """Set corner radius in logical pixels."""
        self._borderRadius = max(0, int(radius))
        self._applyRoundTableStyle()

    def _applyRoundTableStyle(self):
        spec = surface_spec(self, SurfaceRole.DATA, "normal")
        border_rgba = (
            f"rgba({spec.border.red()}, {spec.border.green()}, "
            f"{spec.border.blue()}, {spec.border.alpha()})"
        )
        r = self._borderRadius
        qss = (
            f"QTableView, QTableWidget {{"
            f" border: 1px solid {border_rgba};"
            f" border-radius: {r}px;"
            f" outline: none;"
            f"}}"
            f"QHeaderView::section:first {{"
            f" border-top-left-radius: {max(0, r - 2)}px;"
            f"}}"
            f"QHeaderView::section:last {{"
            f" border-top-right-radius: {max(0, r - 2)}px;"
            f"}}"
        )
        setCustomStyleSheet(self, qss, qss)

    def _applySurfaceTokens(self):
        super()._applySurfaceTokens()
        if hasattr(self, "_borderRadius"):
            self._applyRoundTableStyle()


class _LineTableMixin(_SelectionSyncMixin):
    """Shared styling for bottom-bordered line tables."""

    def _initLineTable(self):
        self.setItemDelegate(_LineTableItemDelegate(self))
        self.setShowGrid(False)
        self.setAlternatingRowColors(False)
        self.setBorderVisible(False)
        self._initSelectionSync()
        subscribe_material_surface(self, self._applyLineTableStyle)
        self._applyLineTableStyle()

    def _applyLineTableStyle(self):
        spec = surface_spec(self, SurfaceRole.DATA, "normal")
        border_rgba = (
            f"rgba({spec.border.red()}, {spec.border.green()}, "
            f"{spec.border.blue()}, {max(spec.border.alpha(), 56)})"
        )
        qss = (
            f"QTableView, QTableWidget {{"
            f" border: none;"
            f" border-top: 1px solid {border_rgba};"
            f" outline: none;"
            f"}}"
            f"QHeaderView::section {{"
            f" border: none;"
            f" border-bottom: 1px solid {border_rgba};"
            f" background: transparent;"
            f"}}"
        )
        setCustomStyleSheet(self, qss, qss)

    def _applySurfaceTokens(self):
        super()._applySurfaceTokens()
        self._applyLineTableStyle()


class _GridTableMixin(_SelectionSyncMixin):
    """Shared styling for 2D bordered grid tables."""

    def _initGridTable(self):
        self.setItemDelegate(_GridTableItemDelegate(self))
        self.setShowGrid(False)  # drawn cleanly by delegate for consistent theme color & DPI
        self.setAlternatingRowColors(True)
        self.setBorderVisible(True)
        self._initSelectionSync()
        subscribe_material_surface(self, self._applyGridTableStyle)
        self._applyGridTableStyle()

    def _applyGridTableStyle(self):
        spec = surface_spec(self, SurfaceRole.DATA, "normal")
        border_rgba = (
            f"rgba({spec.border.red()}, {spec.border.green()}, "
            f"{spec.border.blue()}, {max(spec.border.alpha(), 60)})"
        )
        qss = (
            f"QTableView, QTableWidget {{"
            f" border: 1px solid {border_rgba};"
            f" border-radius: 4px;"
            f" outline: none;"
            f"}}"
            f"QHeaderView::section {{"
            f" border: none;"
            f" border-right: 1px solid {border_rgba};"
            f" border-bottom: 1px solid {border_rgba};"
            f"}}"
        )
        setCustomStyleSheet(self, qss, qss)

    def _applySurfaceTokens(self):
        super()._applySurfaceTokens()
        self._applyGridTableStyle()


class RoundTableView(_RoundTableMixin, TableView):
    """Rounded Fluent TableView with rounded outer border and pill row highlights."""

    def __init__(self, parent: Optional[QWidget] = None, radius: int = 10):
        """Initialize RoundTableView."""
        super().__init__(parent)
        self._initRoundTable(radius=radius)
        self.setAccessibleName("圆角表格视图")


class RoundTableWidget(_RoundTableMixin, TableWidget):
    """Rounded Fluent TableWidget with rounded outer border and pill row highlights."""

    def __init__(self, parent: Optional[QWidget] = None, radius: int = 10):
        """Initialize RoundTableWidget."""
        super().__init__(parent)
        self._initRoundTable(radius=radius)
        self.setAccessibleName("圆角表格组件")


class LineTableView(_LineTableMixin, TableView):
    """Minimal bottom-bordered Fluent TableView without vertical grid lines or zebra fill."""

    def __init__(self, parent: Optional[QWidget] = None):
        """Initialize LineTableView."""
        super().__init__(parent)
        self._initLineTable()
        self.setAccessibleName("下边框表格视图")


class LineTableWidget(_LineTableMixin, TableWidget):
    """Minimal bottom-bordered Fluent TableWidget without vertical grid lines or zebra fill."""

    def __init__(self, parent: Optional[QWidget] = None):
        """Initialize LineTableWidget."""
        super().__init__(parent)
        self._initLineTable()
        self.setAccessibleName("下边框表格组件")


class GridTableView(_GridTableMixin, TableView):
    """Full 2D bordered Fluent TableView reusing TableItemDelegate."""

    def __init__(self, parent: Optional[QWidget] = None):
        """Initialize GridTableView."""
        super().__init__(parent)
        self._initGridTable()
        self.setAccessibleName("网状表格视图")


class GridTableWidget(_GridTableMixin, TableWidget):
    """Full 2D bordered Fluent TableWidget reusing TableItemDelegate."""

    def __init__(self, parent: Optional[QWidget] = None):
        """Initialize GridTableWidget."""
        super().__init__(parent)
        self._initGridTable()
        self.setAccessibleName("网状表格组件")
