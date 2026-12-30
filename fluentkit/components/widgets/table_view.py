# coding: utf-8
import weakref
from contextlib import contextmanager
from typing import Any, List, Callable, Optional, Tuple
from datetime import datetime

from PySide6.QtCore import (
    Qt,
    QEvent,
    QMargins,
    QModelIndex,
    Property,
    QRectF,
    Signal,
    QAbstractItemModel,
    QItemSelectionModel,
    QItemSelection,
    QSortFilterProxyModel,
    QTimer,
)
from PySide6.QtGui import QHelpEvent, QPainter, QColor, QKeyEvent, QPalette, QBrush
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QStyledItemDelegate,
    QApplication,
    QStyleOptionViewItem,
    QTableView,
    QTableWidget,
    QWidget,
    QTableWidgetItem,
    QHeaderView,
)

from .check_box import CheckBoxIcon
from ...common.design_tokens import (
    MaterialMode,
    SemanticColor,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.color import autoFallbackThemeColor
from ...common.style_sheet import (
    isDarkTheme,
    FluentStyleSheet,
    updateDynamicStyle,
    setCustomStyleSheet,
)
from .line_edit import LineEdit
from .scroll_bar import SmoothScrollDelegate
from .tool_tip import ItemViewToolTipDelegate, ItemViewToolTipType
from ...common.icon import FluentIcon as FIF, AntDesignIcon as AIF  # noqa: F401


_MATERIAL_SURFACE_UNRESOLVED = object()
_MATERIAL_SURFACE_MODULE = _MATERIAL_SURFACE_UNRESOLVED


def _load_material_surface_module():
    """Resolve optional common.material_surface once without repeated dynamic imports."""
    global _MATERIAL_SURFACE_MODULE
    if _MATERIAL_SURFACE_MODULE is not _MATERIAL_SURFACE_UNRESOLVED:
        return _MATERIAL_SURFACE_MODULE
    try:
        from ...common import material_surface
        _MATERIAL_SURFACE_MODULE = material_surface
    except Exception:
        _MATERIAL_SURFACE_MODULE = None
    return _MATERIAL_SURFACE_MODULE


def _resolve_effective_material(widget: Optional[QWidget] = None) -> str:
    ms = _load_material_surface_module()
    if ms is not None and hasattr(ms, "effective_material"):
        try:
            return str(ms.effective_material(widget))
        except Exception:
            pass
    cur = widget
    seen = set()
    win = None
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        win = cur
        try:
            sm = cur.property("fluentSurfaceMaterial")
            if isinstance(sm, str) and sm.strip():
                return sm.strip().lower()
            if isinstance(cur, QWidget) and cur.isWindow():
                break
            cur = cur.parentWidget() if isinstance(cur, QWidget) else None
        except RuntimeError:
            break
    if win is not None:
        try:
            wm = win.property("fluentMaterial")
            if isinstance(wm, str) and wm.strip():
                return wm.strip().lower()
        except RuntimeError:
            pass
    try:
        mode = designTokens.resolveMaterialMode(widget)
        if mode == MaterialMode.HIGH_CONTRAST:
            return "high_contrast"
    except Exception:
        pass
    return "solid"


def _resolve_effects_allowed(widget: Optional[QWidget] = None) -> bool:
    ms = _load_material_surface_module()
    if ms is not None and hasattr(ms, "effects_allowed"):
        try:
            return bool(ms.effects_allowed(widget))
        except Exception:
            pass
    mat = _resolve_effective_material(widget)
    if mat not in ("mica", "mica_alt", "acrylic"):
        return False
    cur = widget
    seen = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        try:
            if (
                cur.property("fluentEffectsAllowed") is False
                or cur.property("fluentReducedTransparency") is True
                or cur.property("fluentTransparencyDisabled") is True
            ):
                return False
            if isinstance(cur, QWidget) and cur.isWindow():
                break
            cur = cur.parentWidget() if isinstance(cur, QWidget) else None
        except RuntimeError:
            break
    return True


def _resolve_surface_color(
    widget: Optional[QWidget],
    role: str,
    state: str = "normal",
) -> QColor:
    ms = _load_material_surface_module()
    if ms is not None and hasattr(ms, "surface_color"):
        try:
            return QColor(ms.surface_color(widget, role, state))
        except Exception:
            pass
    hc = _resolve_effective_material(widget) == "high_contrast"
    state_map = {
        "hover": SemanticColor.BG_HOVER,
        "pressed": SemanticColor.BG_PRESSED,
        "selected": SemanticColor.BG_SELECTED,
        "disabled": SemanticColor.BG_DISABLED,
        "error": SemanticColor.ERROR_BG,
    }
    if state in state_map:
        tok = state_map[state]
    elif role in ("base", "nav"):
        tok = SemanticColor.BG_BASE
    elif role == "content":
        tok = SemanticColor.BG_ALT
    elif role == "popup":
        tok = SemanticColor.BG_ELEVATED
    else:
        tok = SemanticColor.BG_SURFACE
    if hc and designTokens.resolveMaterialMode(widget) != MaterialMode.HIGH_CONTRAST:
        from ...common.design_tokens import _defaultSemanticColor
        from ...common.config import qconfig
        return QColor(
            _defaultSemanticColor(
                tok,
                qconfig.theme,
                highContrast=True,
                accentBase=designTokens.resolveAccentColor(widget),
            )
        )
    return QColor(semanticColor(tok, widget=widget))


def _subscribe_surface(widget: QWidget, callback) -> None:
    ms = _load_material_surface_module()
    if ms is not None and hasattr(ms, "subscribe_material_surface"):
        try:
            ms.subscribe_material_surface(widget, callback)
            return
        except Exception:
            pass
    designTokens.subscribe(widget, callback)


def _connect_theme_finished(widget: QWidget, callback) -> None:
    """Re-apply surface palette after updateStyleSheet() finishes during setTheme()."""
    if getattr(widget, "_fluentThemeFinishedConnected", False):
        return
    try:
        from ...common.config import qconfig
        w_ref = weakref.ref(widget)
        cb_name = getattr(callback, "__name__", None)

        def _on_theme_finished():
            w = w_ref()
            if w is None:
                try:
                    qconfig.themeChangedFinished.disconnect(_on_theme_finished)
                except Exception:
                    pass
                return
            fn = getattr(w, cb_name, None) if cb_name else callback
            if fn is None:
                return
            try:
                fn()
            except RuntimeError:
                try:
                    qconfig.themeChangedFinished.disconnect(_on_theme_finished)
                except Exception:
                    pass

        qconfig.themeChangedFinished.connect(_on_theme_finished)
        widget._fluentThemeFinishedConnected = True
        widget._fluentThemeFinishedSlot = _on_theme_finished

        def _on_destroyed(_obj=None, slot=_on_theme_finished):
            try:
                qconfig.themeChangedFinished.disconnect(slot)
            except Exception:
                pass

        widget.destroyed.connect(_on_destroyed)
    except Exception:
        pass


def _colors_visually_same(a: QColor, b: QColor) -> bool:
    return (
        abs(a.red() - b.red()) <= 3
        and abs(a.green() - b.green()) <= 3
        and abs(a.blue() - b.blue()) <= 3
        and abs(a.alpha() - b.alpha()) <= 6
    )


def _build_data_surface_cache(view: Optional[QWidget]) -> dict:
    """Precompute per-view data surface colors so item painting avoids ancestor walks."""
    mat = _resolve_effective_material(view)
    hc = mat == "high_contrast"
    is_dark = bool(isDarkTheme())
    base_bg = _resolve_surface_color(view, "data", "normal")

    c_val = 255 if is_dark else 0

    sel_cand = _resolve_surface_color(view, "data", "selected")
    if hc:
        sel = sel_cand
        sel_hover = sel_cand
        sel_pressed = sel_cand
    elif sel_cand.alpha() > 0 and not _colors_visually_same(sel_cand, base_bg):
        sel = sel_cand
        sel_hover = QColor(sel_cand)
        sel_hover.setAlpha(min(255, max(sel_hover.alpha(), 36 if is_dark else 26)))
        sel_pressed = QColor(sel_cand)
        sel_pressed.setAlpha(max(12, sel_pressed.alpha() - (6 if is_dark else 6)))
    else:
        sel = QColor(c_val, c_val, c_val, 22 if is_dark else 18)
        sel_hover = QColor(c_val, c_val, c_val, 32 if is_dark else 26)
        sel_pressed = QColor(c_val, c_val, c_val, 18 if is_dark else 12)

    pressed_cand = _resolve_surface_color(view, "data", "pressed")
    if hc or (pressed_cand.alpha() > 0 and not _colors_visually_same(pressed_cand, base_bg)):
        pressed = pressed_cand
    else:
        pressed = QColor(c_val, c_val, c_val, 10 if is_dark else 16)

    hover_cand = _resolve_surface_color(view, "data", "hover")
    if hc or (hover_cand.alpha() > 0 and not _colors_visually_same(hover_cand, base_bg)):
        hover = hover_cand
    else:
        hover = QColor(c_val, c_val, c_val, 14 if is_dark else 12)

    if hc:
        alternate = QColor(semanticColor(SemanticColor.BG_ALT, widget=view))
        text = QColor(semanticColor(SemanticColor.TEXT_PRIMARY, widget=view))
    else:
        alternate = QColor(c_val, c_val, c_val, 6 if is_dark else 5)
        text = QColor(Qt.white if is_dark else Qt.black)

    alt_base = QColor(semanticColor(SemanticColor.BG_ALT, widget=view))
    focus_ring = QColor(semanticColor(SemanticColor.FOCUS_RING, widget=view))
    accent = QColor(semanticColor(SemanticColor.ACCENT, widget=view))
    text_primary = QColor(semanticColor(SemanticColor.TEXT_PRIMARY, widget=view))

    return {
        "material": mat,
        "hc": hc,
        "dark": is_dark,
        "normal": base_bg,
        "altBase": alt_base,
        "selected": sel,
        "selectedHover": sel_hover,
        "selectedPressed": sel_pressed,
        "pressed": pressed,
        "hover": hover,
        "alternate": alternate,
        "text": text,
        "textPrimary": text_primary,
        "focusRing": focus_ring,
        "accent": accent,
    }


def _get_data_surface_cache(view: Optional[QWidget]) -> dict:
    """Return cached per-view surface colors, computing once if absent."""
    if view is None:
        return _build_data_surface_cache(None)
    cache = getattr(view, "_fluentDataSurfaceCache", None)
    if cache is None:
        cache = _build_data_surface_cache(view)
        try:
            view._fluentDataSurfaceCache = cache
        except Exception:
            pass
    return cache


def _row_color_from_cache(
    cache: dict,
    *,
    is_selected: bool,
    is_pressed: bool,
    is_hover: bool,
    is_alternate: bool,
) -> Optional[QColor]:
    if is_selected:
        if is_pressed:
            return cache["selectedPressed"]
        if is_hover:
            return cache["selectedHover"]
        return cache["selected"]
    if is_pressed:
        return cache["pressed"]
    if is_hover:
        return cache["hover"]
    if is_alternate:
        return cache["alternate"]
    return None


def _resolve_data_row_color(
    view: Optional[QWidget],
    *,
    is_selected: bool,
    is_pressed: bool,
    is_hover: bool,
    is_alternate: bool,
) -> Optional[QColor]:
    """Resolve readable row state fill without per-row blur or double-alpha stacking."""
    cache = _get_data_surface_cache(view)
    return _row_color_from_cache(
        cache,
        is_selected=is_selected,
        is_pressed=is_pressed,
        is_hover=is_hover,
        is_alternate=is_alternate,
    )


def _configure_inline_editor_surface(editor: QWidget) -> None:
    """Give inline item editors an opaque high-readability input surface."""
    if editor is None:
        return
    try:
        bg = _resolve_surface_color(editor, "input", "focus")
        bg.setAlpha(255)
        fg = QColor(semanticColor(SemanticColor.TEXT_PRIMARY, widget=editor))
        pal = editor.palette()
        pal.setColor(QPalette.Base, bg)
        pal.setColor(QPalette.Window, bg)
        pal.setColor(QPalette.Text, fg)
        pal.setColor(QPalette.WindowText, fg)
        editor.setPalette(pal)
        editor.setAutoFillBackground(True)
    except RuntimeError:
        pass


class TableItemDelegate(QStyledItemDelegate):
    def __init__(self, parent: QTableView):
        super().__init__(parent)
        self.margin = 2
        self.hoverRow = -1
        self.pressedRow = -1
        self.selectedRows = set()
        self.lightCheckedColor = QColor()
        self.darkCheckedColor = QColor()

        if isinstance(parent, QTableView):
            self.tooltipDelegate = ItemViewToolTipDelegate(
                parent, 100, ItemViewToolTipType.TABLE
            )
        else:
            self.tooltipDelegate = ItemViewToolTipDelegate(
                parent, 100, ItemViewToolTipType.LIST
            )

    def setHoverRow(self, row: int):
        self.hoverRow = row

    def setPressedRow(self, row: int):
        self.pressedRow = row

    def setSelectedRows(self, indexes: List[QModelIndex]):
        self.selectedRows.clear()
        for index in indexes:
            self.selectedRows.add(index.row())
            if index.row() == self.pressedRow:
                self.pressedRow = -1

    def sizeHint(self, option, index):
        # increase original sizeHint to accommodate space needed for border
        size = super().sizeHint(option, index)
        size = size.grownBy(QMargins(0, self.margin, 0, self.margin))
        return size

    def createEditor(
        self, parent: QWidget, option: QStyleOptionViewItem, index: QModelIndex
    ) -> QWidget:
        lineEdit = LineEdit(parent)
        lineEdit.setProperty("transparent", False)
        lineEdit.setStyle(QApplication.style())
        lineEdit.setText(option.text)
        lineEdit.setClearButtonEnabled(True)
        _configure_inline_editor_surface(lineEdit)
        return lineEdit

    def updateEditorGeometry(
        self, editor: QWidget, option: QStyleOptionViewItem, index: QModelIndex
    ):
        rect = option.rect
        y = rect.y() + (rect.height() - editor.height()) // 2
        x, w = max(8, rect.x()), rect.width()
        if index.column() == 0:
            w -= 8

        editor.setGeometry(x, y, w, rect.height())

    def setCheckedColor(self, light, dark):
        """set the color of indicator in checked status

        Parameters
        ----------
        light, dark: str | QColor | Qt.GlobalColor
            color in light/dark theme mode
        """
        self.lightCheckedColor = QColor(light)
        self.darkCheckedColor = QColor(dark)
        self.parent().viewport().update()

    def _drawBackground(
        self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex
    ):
        """draw row background"""
        r = 5
        if index.column() == 0:
            rect = option.rect.adjusted(4, 0, r + 1, 0)
            painter.drawRoundedRect(rect, r, r)
        elif index.column() == index.model().columnCount(index.parent()) - 1:
            rect = option.rect.adjusted(-r - 1, 0, -4, 0)
            painter.drawRoundedRect(rect, r, r)
        else:
            rect = option.rect.adjusted(-1, 0, 1, 0)
            painter.drawRect(rect)

    def _drawIndicator(
        self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex
    ):
        """draw indicator"""
        y, h = option.rect.y(), option.rect.height()
        ph = round(0.35 * h if self.pressedRow == index.row() else 0.257 * h)
        cache = _get_data_surface_cache(self.parent())
        if (
            not self.lightCheckedColor.isValid()
            and not self.darkCheckedColor.isValid()
            and cache["hc"]
        ):
            brush_color = cache["focusRing"]
        else:
            brush_color = autoFallbackThemeColor(
                self.lightCheckedColor, self.darkCheckedColor
            )
        painter.setBrush(brush_color)
        painter.drawRoundedRect(4, ph + y, 3, h - 2 * ph, 1.5, 1.5)

    def initStyleOption(self, option: QStyleOptionViewItem, index: QModelIndex):
        super().initStyleOption(option, index)

        # font
        option.font = index.data(Qt.FontRole) or getFont(13)

        # text color from per-view cache (preserving custom ForegroundRole)
        textColor = _get_data_surface_cache(self.parent())["text"]
        textBrush = index.data(Qt.ForegroundRole)  # type: QBrush
        if textBrush is not None:
            textColor = QBrush(textBrush).color()

        option.palette.setColor(QPalette.Text, textColor)
        option.palette.setColor(QPalette.HighlightedText, textColor)

    def paint(self, painter, option, index):
        painter.save()
        painter.setPen(Qt.NoPen)
        painter.setRenderHint(QPainter.Antialiasing)

        # set clipping rect of painter to avoid painting outside the borders
        painter.setClipping(True)
        painter.setClipRect(option.rect)

        # call original paint method where option.rect is adjusted to account for border
        option.rect.adjust(0, self.margin, 0, -self.margin)

        # draw highlight background from per-view cache (no per-row blur; preserve BackgroundRole)
        view = self.parent()
        isHover = self.hoverRow == index.row()
        isPressed = self.pressedRow == index.row()
        isSelected = index.row() in self.selectedRows
        isAlternate = index.row() % 2 == 0 and view.alternatingRowColors()

        bgRole = index.data(Qt.ItemDataRole.BackgroundRole)
        if bgRole:
            painter.setBrush(bgRole)
            self._drawBackground(painter, option, index)
        else:
            cache = _get_data_surface_cache(view)
            rowColor = _row_color_from_cache(
                cache,
                is_selected=isSelected,
                is_pressed=isPressed,
                is_hover=isHover,
                is_alternate=isAlternate,
            )
            if rowColor is not None and rowColor.alpha() > 0:
                painter.setBrush(rowColor)
                self._drawBackground(painter, option, index)

        # draw indicator
        if (
            isSelected
            and index.column() == 0
            and view.horizontalScrollBar().value() == 0
        ):
            self._drawIndicator(painter, option, index)

        if index.data(Qt.CheckStateRole) is not None:
            self._drawCheckBox(painter, option, index)

        painter.restore()
        super().paint(painter, option, index)

    def _drawCheckBox(
        self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex
    ):
        painter.save()
        checkState = Qt.CheckState(index.data(Qt.ItemDataRole.CheckStateRole))

        isDark = _get_data_surface_cache(self.parent())["dark"]

        r = 4.5
        x = option.rect.x() + 15
        y = option.rect.center().y() - 9.5
        rect = QRectF(x, y, 19, 19)

        if checkState == Qt.CheckState.Unchecked:
            painter.setBrush(QColor(0, 0, 0, 26) if isDark else QColor(0, 0, 0, 6))
            painter.setPen(
                QColor(255, 255, 255, 142) if isDark else QColor(0, 0, 0, 122)
            )
            painter.drawRoundedRect(rect, r, r)
        else:
            color = autoFallbackThemeColor(
                self.lightCheckedColor, self.darkCheckedColor
            )
            painter.setPen(color)
            painter.setBrush(color)
            painter.drawRoundedRect(rect, r, r)

            if checkState == Qt.CheckState.Checked:
                CheckBoxIcon.ACCEPT.render(painter, rect)
            else:
                CheckBoxIcon.PARTIAL_ACCEPT.render(painter, rect)

        painter.restore()

    def helpEvent(
        self,
        event: QHelpEvent,
        view: QAbstractItemView,
        option: QStyleOptionViewItem,
        index: QModelIndex,
    ) -> bool:
        return self.tooltipDelegate.helpEvent(event, view, option, index)


class TableBase:
    """Table base class"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.delegate = TableItemDelegate(self)
        self.scrollDelagate = SmoothScrollDelegate(self)
        self._isSelectRightClickedRow = False

        # set style sheet
        FluentStyleSheet.TABLE_VIEW.apply(self)

        self.setShowGrid(False)
        self.setMouseTracking(True)
        self.setAlternatingRowColors(True)
        self.setItemDelegate(self.delegate)
        self.setSelectionBehavior(TableWidget.SelectRows)
        self.horizontalHeader().setHighlightSections(False)
        self.verticalHeader().setHighlightSections(False)
        self.verticalHeader().setDefaultSectionSize(38)

        self.entered.connect(lambda i: self._setHoverRow(i.row()))
        self.pressed.connect(lambda i: self._setPressedRow(i.row()))
        self.verticalHeader().sectionClicked.connect(self.selectRow)

        _subscribe_surface(self, self._applySurfaceTokens)
        _connect_theme_finished(self, self._applySurfaceTokens)
        self._applySurfaceTokens()

    def _applySurfaceTokens(self):
        try:
            self._fluentDataSurfaceCache = None
            cache = _build_data_surface_cache(self)
            self._fluentDataSurfaceCache = cache
            bg = cache["normal"]
            fg = cache["textPrimary"]
            alt = cache["altBase"]
            sel = cache["selected"]
            pal = self.palette()
            pal.setColor(QPalette.Base, bg)
            pal.setColor(QPalette.Window, bg)
            pal.setColor(QPalette.AlternateBase, alt)
            pal.setColor(QPalette.Text, fg)
            pal.setColor(QPalette.HighlightedText, fg)
            pal.setColor(QPalette.Highlight, sel)
            self.setPalette(pal)
            vp = self.viewport()
            if vp is not None:
                vp.setPalette(pal)
                vp.setAutoFillBackground(True)
                vp.update()
            hdr = self.horizontalHeader()
            if hdr is not None and hdr.viewport() is not None:
                hdr.viewport().update()
        except RuntimeError:
            pass

    def showEvent(self, e):
        QTableView.showEvent(self, e)
        _subscribe_surface(self, self._applySurfaceTokens)
        _connect_theme_finished(self, self._applySurfaceTokens)
        self._applySurfaceTokens()

    def changeEvent(self, e):
        QTableView.changeEvent(self, e)
        if e is not None and e.type() in (
            QEvent.Type.ParentChange,
            QEvent.Type.DynamicPropertyChange,
        ):
            if e.type() == QEvent.Type.ParentChange:
                _subscribe_surface(self, self._applySurfaceTokens)
            self._applySurfaceTokens()

    def setBorderVisible(self, isVisible: bool):
        """set the visibility of border"""
        self.setProperty("isBorderVisible", isVisible)
        updateDynamicStyle(self)

    def setBorderRadius(self, radius: int):
        """set the radius of border"""
        qss = f"QTableView{{border-radius: {radius}px}}"
        setCustomStyleSheet(self, qss, qss)

    def setCheckedColor(self, light, dark):
        """set the color in checked status

        Parameters
        ----------
        light, dark: str | QColor | Qt.GlobalColor
            color in light/dark theme mode
        """
        self.delegate.setCheckedColor(light, dark)

    def _setHoverRow(self, row: int):
        """set hovered row"""
        self.delegate.setHoverRow(row)
        self.viewport().update()

    def _setPressedRow(self, row: int):
        """set pressed row"""
        if self.selectionMode() == QTableView.SelectionMode.NoSelection:
            return

        self.delegate.setPressedRow(row)
        self.viewport().update()

    def _setSelectedRows(self, indexes: List[QModelIndex]):
        if self.selectionMode() == QTableView.SelectionMode.NoSelection:
            return

        self.delegate.setSelectedRows(indexes)
        self.viewport().update()

    def leaveEvent(self, e):
        QTableView.leaveEvent(self, e)
        self._setHoverRow(-1)

    def resizeEvent(self, e):
        QTableView.resizeEvent(self, e)
        self.viewport().update()

    def keyPressEvent(self, e: QKeyEvent):
        QTableView.keyPressEvent(self, e)
        self.updateSelectedRows()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton or self._isSelectRightClickedRow:
            return QTableView.mousePressEvent(self, e)

        index = self.indexAt(e.pos())
        if index.isValid():
            self._setPressedRow(index.row())

        QWidget.mousePressEvent(self, e)

    def mouseReleaseEvent(self, e):
        QTableView.mouseReleaseEvent(self, e)
        self.updateSelectedRows()

        if self.indexAt(e.pos()).row() < 0 or e.button() == Qt.RightButton:
            self._setPressedRow(-1)

    def setItemDelegate(self, delegate: TableItemDelegate):
        self.delegate = delegate
        super().setItemDelegate(delegate)

    def selectAll(self):
        QTableView.selectAll(self)
        self.updateSelectedRows()

    def selectRow(self, row: int):
        QTableView.selectRow(self, row)
        self.updateSelectedRows()

    def clearSelection(self):
        QTableView.clearSelection(self)
        self.updateSelectedRows()

    def setCurrentIndex(self, index: QModelIndex):
        QTableView.setCurrentIndex(self, index)
        self.updateSelectedRows()

    def updateSelectedRows(self):
        self._setSelectedRows(self.selectedIndexes())


class TableWidget(TableBase, QTableWidget):
    """Table widget"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        updateDynamicStyle(self)

    def setCurrentCell(self, row: int, column: int, command=None):
        self.setCurrentItem(self.item(row, column), command)

    def setCurrentItem(self, item: QTableWidgetItem, command=None):
        if not command:
            super().setCurrentItem(item)
        else:
            super().setCurrentItem(item, command)

        self.updateSelectedRows()

    def isSelectRightClickedRow(self):
        return self._isSelectRightClickedRow

    def setSelectRightClickedRow(self, isSelect: bool):
        self._isSelectRightClickedRow = isSelect

    selectRightClickedRow = Property(
        bool, isSelectRightClickedRow, setSelectRightClickedRow
    )


class SortableHeaderView(QHeaderView):
    """支持排序的表头视图"""

    sortRequested = Signal(int, object)  # 列索引，排序顺序（可能为None）

    def __init__(self, orientation: Qt.Orientation = Qt.Horizontal, parent: Optional[QWidget] = None) -> None:
        super().__init__(orientation, parent)
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        self._tri_state_enabled = True
        self.setSectionsClickable(True)
        self.sectionClicked.connect(self._on_section_clicked)

        # 启用排序指示器 - 使用Qt内置机制
        # 延迟调用，确保在QSS加载后生效，并绑定到 self 防止销毁后触发
        self.setSortIndicatorShown(True)
        QTimer.singleShot(0, self, lambda: self.setSortIndicatorShown(True))

        # 设置初始排序指示器状态（无排序）
        super().setSortIndicator(-1, Qt.AscendingOrder)

        # 设置对象名称以便QSS样式应用
        self.setObjectName("SortableHeaderView")

    def setTriStateEnabled(self, enabled: bool):
        """设置是否启用三态排序（降序 -> 升序 -> 无排序）"""
        self._tri_state_enabled = bool(enabled)

    def isTriStateEnabled(self) -> bool:
        """获取是否启用三态排序"""
        return self._tri_state_enabled

    def _on_section_clicked(self, logical_index: int):
        """表头点击事件"""
        if logical_index == self._sort_column:
            # 同一列，循环切换排序顺序
            if self._sort_order == Qt.DescendingOrder:
                new_order = Qt.AscendingOrder
            elif self._sort_order == Qt.AscendingOrder:
                new_order = None if self._tri_state_enabled else Qt.DescendingOrder
            else:
                new_order = Qt.DescendingOrder
        else:
            # 不同列，默认降序
            new_order = Qt.DescendingOrder

        self.sortRequested.emit(logical_index, new_order)

    def paintSection(self, painter, rect, logical_index):
        """使用Qt默认的表头绘制，让内置排序指示器显示图标"""
        super().paintSection(painter, rect, logical_index)

    def setSortIndicator(self, column: int, order):
        """设置排序指示器"""
        if column < 0 or order is None:
            self._sort_column = -1
            self._sort_order = Qt.AscendingOrder
            super().setSortIndicator(-1, Qt.AscendingOrder)
        else:
            self._sort_column = column
            self._sort_order = order
            super().setSortIndicator(column, order)
        self.viewport().update()  # 重绘表头

    def getSortColumn(self) -> int:
        """获取当前排序列"""
        return self._sort_column

    def getSortOrder(self) -> Qt.SortOrder:
        """获取当前排序顺序"""
        return self._sort_order


class SortableTableMixin:
    """可排序表格混入类"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        self._sort_key_functions = {}  # 自定义排序键函数
        self._original_data = None  # 保存原始数据

        # 排序缓存系统 - 优化版本
        self._sort_cache = {}  # {column: {'unsorted': [], 'ascending': [], 'descending': []}}
        self._data_version = 0  # 数据版本号，用于检测数据变化
        self._cache_version = {}  # 缓存版本号 {column: version}

        self._setup_sortable_header()

    def _setup_sortable_header(self):
        """设置可排序表头"""
        if hasattr(self, "horizontalHeader"):
            header = SortableHeaderView(Qt.Horizontal, self)
            header.sortRequested.connect(self._handle_sort_request)
            self.setHorizontalHeader(header)

    def _handle_sort_request(self, column: int, order):
        """处理排序请求"""
        if order is None:
            # 无排序状态，恢复原始顺序
            if not self.canRestoreOriginalOrder():
                self._sort_column = column
                self._sort_order = Qt.DescendingOrder
                self._sort_data()
                return
            self._restore_original_order()
        else:
            self._sort_column = column
            self._sort_order = order
            self._sort_data()

    def canRestoreOriginalOrder(self) -> bool:
        """是否支持恢复到原始/源顺序"""
        return True

    def _restore_original_order(self):
        """恢复原始顺序 - 子类需要实现"""
        raise NotImplementedError("子类必须实现 _restore_original_order 方法")

    def setSortKeyFunction(self, column: int, key_func: Callable):
        """设置列的自定义排序键函数"""
        if key_func is None:
            self._sort_key_functions.pop(column, None)
        else:
            self._sort_key_functions[column] = key_func
        self._sort_cache.pop(column, None)
        self._cache_version.pop(column, None)
        self._data_version += 1

    def _get_sort_key(self, row_data: dict, column: int):
        """获取排序键"""
        # 如果有自定义排序函数，使用自定义函数
        if column in self._sort_key_functions:
            sort_func = self._sort_key_functions[column]
            # 检查是否是get_file_sort_key函数，如果是，需要传递column参数
            if sort_func.__name__ == "get_file_sort_key":
                return sort_func(row_data, column)
            else:
                return sort_func(row_data)

        # 默认排序逻辑
        value = row_data.get(column, "")

        # 文件类型排序
        if column == 0:  # 名称列，同时考虑文件类型
            name = str(value)
            is_dir = row_data.get("_is_dir", False)
            dir_priority = 0 if is_dir else 1
            return (dir_priority, name.lower())

        # 大小排序
        elif column == 1:  # 大小列
            if isinstance(value, (int, float)):
                return value
            # 尝试从字符串解析大小
            size_str = str(value).upper()
            if "B" in size_str:
                try:
                    if "KB" in size_str:
                        return float(size_str.replace("KB", "").strip()) * 1024
                    elif "MB" in size_str:
                        return float(size_str.replace("MB", "").strip()) * 1024 * 1024
                    elif "GB" in size_str:
                        return (
                            float(size_str.replace("GB", "").strip())
                            * 1024
                            * 1024
                            * 1024
                        )
                    else:
                        return float(size_str.replace("B", "").strip())
                except ValueError:
                    return 0
            return 0

        # 日期排序
        elif column == 2:  # 日期列
            if isinstance(value, datetime):
                return value
            # 尝试解析日期字符串
            date_str = str(value)
            try:
                # 常见日期格式
                for fmt in [
                    "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%d",
                    "%Y/%m/%d %H:%M:%S",
                    "%Y/%m/%d",
                ]:
                    try:
                        return datetime.strptime(date_str, fmt)
                    except ValueError:
                        continue
            except ValueError:
                pass
            return datetime.min

        # 其他列按字符串排序
        return str(value).lower()

    def _sort_data(self):
        """排序数据 - 子类需要实现"""
        raise NotImplementedError("子类必须实现 _sort_data 方法")

    def getSortColumn(self) -> int:
        """获取当前排序列"""
        return self._sort_column

    def getSortOrder(self) -> Qt.SortOrder:
        """获取当前排序顺序"""
        return self._sort_order


class SortableTableWidget(SortableTableMixin, TableWidget):
    """可排序的表格控件"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        self._next_row_id = 0
        self._row_ids: List[int] = []
        self._original_row_ids: List[int] = []
        self._row_data = {}  # 保留属性以兼容旧代码
        self._is_rearranging = False
        self._batch_depth = 0
        self._batch_dirty = False
        self._batch_prev_updates_enabled = True
        self._data_changed_connected = False
        super().__init__(parent)

        model = self.model()
        if model is not None:
            model.dataChanged.connect(self._on_model_data_changed)
            self._data_changed_connected = True
            model.rowsInserted.connect(self._on_model_rows_inserted)
            model.rowsRemoved.connect(self._on_model_rows_removed)
            model.columnsInserted.connect(self._on_model_columns_changed)
            model.columnsRemoved.connect(self._on_model_columns_changed)
            model.modelReset.connect(self._on_model_reset)

    def _allocate_row_ids(self, count: int) -> List[int]:
        if count <= 0:
            return []
        start = self._next_row_id
        self._next_row_id += count
        return list(range(start, self._next_row_id))

    def _sync_row_ids(self):
        """确保行标识列表与当前行数一致"""
        rc = self.rowCount()
        cur = len(self._row_ids)
        if cur < rc:
            new_ids = self._allocate_row_ids(rc - cur)
            self._row_ids.extend(new_ids)
            self._original_row_ids.extend(new_ids)
        elif cur > rc:
            removed = set(self._row_ids[rc:])
            self._row_ids = self._row_ids[:rc]
            self._original_row_ids = [rid for rid in self._original_row_ids if rid not in removed]

    def rowId(self, row: int) -> Optional[int]:
        """获取指定当前视觉行的稳定行标识"""
        self._sync_row_ids()
        if 0 <= row < len(self._row_ids):
            return self._row_ids[row]
        return None

    def _mark_data_dirty(self):
        if self._is_rearranging:
            return
        if self._batch_depth > 0:
            self._batch_dirty = True
            return
        if self._sort_cache or self._cache_version:
            self._invalidate_data_cache()
            self._data_version += 1

    def _on_model_data_changed(self, topLeft, bottomRight, roles=None):
        self._mark_data_dirty()

    def _on_model_columns_changed(self, parent, first, last):
        if parent.isValid():
            return
        self._mark_data_dirty()

    def _on_model_rows_inserted(self, parent, first: int, last: int):
        if parent.isValid() or self._is_rearranging:
            return
        count = last - first + 1
        if count <= 0:
            return
        new_ids = self._allocate_row_ids(count)
        insert_pos = max(0, min(first, len(self._row_ids)))
        self._row_ids[insert_pos:insert_pos] = new_ids
        if self._sort_column < 0:
            orig_pos = max(0, min(first, len(self._original_row_ids)))
            self._original_row_ids[orig_pos:orig_pos] = new_ids
        else:
            self._original_row_ids.extend(new_ids)
        self._mark_data_dirty()

    def _on_model_rows_removed(self, parent, first: int, last: int):
        if parent.isValid() or self._is_rearranging:
            return
        if first < 0 or first >= len(self._row_ids):
            self._sync_row_ids()
            self._mark_data_dirty()
            return
        end = min(last + 1, len(self._row_ids))
        removed_ids = set(self._row_ids[first:end])
        del self._row_ids[first:end]
        self._original_row_ids = [rid for rid in self._original_row_ids if rid not in removed_ids]
        self._mark_data_dirty()

    def _on_model_reset(self):
        if self._is_rearranging:
            return
        rc = self.rowCount()
        new_ids = self._allocate_row_ids(rc)
        self._row_ids = list(new_ids)
        self._original_row_ids = list(new_ids)
        self._mark_data_dirty()

    def beginBatchUpdate(self):
        """开始批量更新，期间延后缓存失效与重绘（不屏蔽第三方 model 信号）"""
        if self._batch_depth == 0:
            self._batch_prev_updates_enabled = self.updatesEnabled()
            # Conservative dirty mark ensures direct item.setText() inside batch still invalidates cache
            self._batch_dirty = True
            model = self.model()
            if model is not None and self._data_changed_connected:
                try:
                    model.dataChanged.disconnect(self._on_model_data_changed)
                except (RuntimeError, TypeError):
                    pass
                self._data_changed_connected = False
            self.setUpdatesEnabled(False)
        self._batch_depth += 1

    def endBatchUpdate(self):
        """结束批量更新并统一失效缓存与刷新视图"""
        if self._batch_depth <= 0:
            return
        self._batch_depth -= 1
        if self._batch_depth == 0:
            model = self.model()
            if model is not None and not self._data_changed_connected:
                model.dataChanged.connect(self._on_model_data_changed)
                self._data_changed_connected = True
            if self._batch_dirty:
                self._batch_dirty = False
                self._data_version += 1
                self._invalidate_data_cache()
            self.setUpdatesEnabled(self._batch_prev_updates_enabled)
            if self._batch_prev_updates_enabled:
                self.viewport().update()

    @contextmanager
    def batchUpdate(self):
        """批量更新上下文管理器"""
        self.beginBatchUpdate()
        try:
            yield self
        finally:
            self.endBatchUpdate()

    def setItem(self, row: int, column: int, item: QTableWidgetItem):
        """设置表格项（不再全表扫描）"""
        super().setItem(row, column, item)
        if not (self._batch_depth > 0 and self._batch_dirty):
            self._mark_data_dirty()

    def takeItem(self, row: int, column: int):
        item = super().takeItem(row, column)
        if item is not None:
            self._mark_data_dirty()
        return item

    def _invalidate_data_cache(self):
        """清除数据缓存（数据变化时）"""
        self._sort_cache.clear()
        self._cache_version.clear()

    def _invalidate_sort_cache(self):
        """清除排序缓存"""
        self._sort_cache.clear()
        self._cache_version.clear()

    def _get_cached_sort_order(self, column: int):
        """获取缓存的排序结果 - 基于稳定行标识"""
        if column not in self._sort_cache:
            return None
        if self._cache_version.get(column) != self._data_version:
            return None
        return self._sort_cache[column]

    def _cache_sort_order(
        self,
        column: int,
        unsorted_order: list,
        ascending_order: list,
        descending_order: list,
    ):
        """缓存排序结果 - 基于稳定行标识"""
        self._sort_cache[column] = {
            "unsorted": unsorted_order,  # 原始顺序行标识
            "ascending": ascending_order,  # 升序行标识
            "descending": descending_order,  # 降序行标识
        }
        self._cache_version[column] = self._data_version

    def _build_row_data(self, row: int, column: int) -> dict:
        """按需从当前活动 QTableWidgetItem 构建排序数据字典"""
        if column in self._sort_key_functions:
            row_data = {}
            for col in range(self.columnCount()):
                item = self.item(row, col)
                row_data[col] = item.text() if item is not None else ""
            item0 = self.item(row, 0)
            name0 = item0.text() if item0 is not None else ""
            row_data["_is_dir"] = bool(name0) and (name0.endswith("/") or "." not in name0)
            return row_data

        item = self.item(row, column)
        text = item.text() if item is not None else ""
        if column == 0:
            is_dir = bool(text) and (text.endswith("/") or "." not in text)
            return {0: text, "_is_dir": is_dir}
        return {column: text}

    def _compute_sort_orders(self, column: int):
        """计算并缓存所有排序顺序 - 基于稳定行标识"""
        self._sync_row_ids()
        rid_to_row = {rid: row for row, rid in enumerate(self._row_ids)}

        # 基于原始顺序遍历以保证稳定排序一致
        unsorted_order = [rid for rid in self._original_row_ids if rid in rid_to_row]

        sort_keys = []
        for rid in unsorted_order:
            row = rid_to_row[rid]
            row_data = self._build_row_data(row, column)
            sort_key = self._get_sort_key(row_data, column)
            sort_keys.append((rid, sort_key))

        sorted_ascending = sorted(sort_keys, key=lambda x: x[1])
        sorted_descending = sorted(sort_keys, key=lambda x: x[1], reverse=True)
        ascending_order = [item[0] for item in sorted_ascending]
        descending_order = [item[0] for item in sorted_descending]

        self._cache_sort_order(
            column, unsorted_order, ascending_order, descending_order
        )

        return unsorted_order, ascending_order, descending_order

    def _save_original_data(self):
        """将当前视觉行顺序记为原始顺序"""
        self._commit_active_editor()
        self._sync_row_ids()
        self._original_row_ids = list(self._row_ids)
        self._invalidate_data_cache()

    def saveOriginalData(self):
        """手动保存原始顺序"""
        self._save_original_data()

    def _commit_active_editor(self):
        """在重排前提交并关闭当前活动编辑器，避免编辑内容丢失"""
        if self.state() != QAbstractItemView.EditingState:
            return
        curr = self.currentIndex()
        editor = self.indexWidget(curr) if curr.isValid() else None
        if editor is None:
            fw = QApplication.focusWidget()
            if fw is not None and self.viewport().isAncestorOf(fw):
                editor = fw
        if editor is not None:
            self.commitData(editor)
            self.closeEditor(editor, QAbstractItemDelegate.NoHint)

    def _restore_original_order(self):
        """恢复原始顺序，完整保留所有 QTableWidgetItem、稀疏行与状态"""
        self._commit_active_editor()
        self._sync_row_ids()

        # 重置排序状态
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder

        row_id_set = set(self._row_ids)
        target_ids = [rid for rid in self._original_row_ids if rid in row_id_set]
        if target_ids != self._row_ids:
            self._rearrange_rows_by_ids(target_ids)

        # 更新表头排序指示器
        if hasattr(self, "horizontalHeader"):
            header = self.horizontalHeader()
            if isinstance(header, SortableHeaderView):
                header.setSortIndicator(-1, Qt.AscendingOrder)

    def _sort_data(self):
        """高性能排序表格数据"""
        if self._sort_column < 0:
            return

        # 在读取缓存和计算排序键前提交当前活动编辑，确保按新值排序
        self._commit_active_editor()

        # 尝试从缓存获取排序结果
        cached_order = self._get_cached_sort_order(self._sort_column)

        if cached_order:
            unsorted_order = cached_order["unsorted"]
            ascending_order = cached_order["ascending"]
            descending_order = cached_order["descending"]
        else:
            unsorted_order, ascending_order, descending_order = (
                self._compute_sort_orders(self._sort_column)
            )

        if self._sort_order == Qt.AscendingOrder:
            target_ids = ascending_order
        elif self._sort_order == Qt.DescendingOrder:
            target_ids = descending_order
        else:
            target_ids = unsorted_order

        self._rearrange_rows_by_ids(target_ids)

        if hasattr(self, "horizontalHeader"):
            header = self.horizontalHeader()
            if isinstance(header, SortableHeaderView):
                header.setSortIndicator(self._sort_column, self._sort_order)

    def _rearrange_rows_by_ids(self, target_ids: List[int]):
        """按稳定行标识原地重排完整行（保留 Item 实例、角色、图标、勾选、选中、cellWidget、持久索引与稀疏行）"""
        self._sync_row_ids()
        if not target_ids or target_ids == self._row_ids:
            return

        self._commit_active_editor()

        row_count = self.rowCount()
        col_count = self.columnCount()
        if len(target_ids) != row_count:
            # 防御性补齐缺失行，避免丢行
            target_set = set(target_ids)
            target_ids = list(target_ids) + [
                rid for rid in self._row_ids if rid not in target_set
            ]

        sel_model = self.selectionModel()
        selected_cells = []
        current_cell = None
        if sel_model is not None:
            for idx in sel_model.selectedIndexes():
                if 0 <= idx.row() < row_count:
                    selected_cells.append((self._row_ids[idx.row()], idx.column()))
            curr = sel_model.currentIndex()
            if curr.isValid() and 0 <= curr.row() < row_count:
                current_cell = (self._row_ids[curr.row()], curr.column())

        model = self.model()
        # 计算行号映射（旧视觉行 -> 新视觉行）
        rid_to_new_row = {rid: new_row for new_row, rid in enumerate(target_ids)}
        old_row_to_new_row = [rid_to_new_row[rid] for rid in self._row_ids]

        self._is_rearranging = True
        prev_updates = self.updatesEnabled()
        self.setUpdatesEnabled(False)
        prev_sel_blocked = sel_model.blockSignals(True) if sel_model is not None else False
        prev_model_blocked = False
        try:
            # 发出 layoutAboutToBeChanged，使 QPersistentModelIndex 与内部 cellWidget 映射可随行重映射
            if model is not None:
                model.layoutAboutToBeChanged.emit()
                prev_model_blocked = model.blockSignals(True)

            # 提取每行真实 QTableWidgetItem、垂直表头项、行高、隐藏状态
            taken_items = {}
            vheaders = {}
            row_heights = {}
            row_hidden = {}
            vheader_view = self.verticalHeader()
            default_height = vheader_view.defaultSectionSize() if vheader_view is not None else None

            for row, rid in enumerate(self._row_ids):
                items_for_row = []
                for col in range(col_count):
                    item = super().takeItem(row, col)
                    if item is not None:
                        items_for_row.append((col, item))
                if items_for_row:
                    taken_items[rid] = items_for_row

                vh_item = self.takeVerticalHeaderItem(row)
                if vh_item is not None:
                    vheaders[rid] = vh_item

                if default_height is not None:
                    rh = self.rowHeight(row)
                    if rh != default_height:
                        row_heights[rid] = rh
                if self.isRowHidden(row):
                    row_hidden[rid] = True

            # 按目标行标识原样放回（保持 sparse rows 中 None 单元格不变）
            for new_row, rid in enumerate(target_ids):
                for col, item in taken_items.get(rid, ()):
                    super().setItem(new_row, col, item)
                if rid in vheaders:
                    self.setVerticalHeaderItem(new_row, vheaders[rid])
                if rid in row_heights:
                    self.setRowHeight(new_row, row_heights[rid])
                elif default_height is not None:
                    self.setRowHeight(new_row, default_height)
                self.setRowHidden(new_row, row_hidden.get(rid, False))

            self._row_ids = list(target_ids)

            # 重映射所有 QPersistentModelIndex（同步移动 cellWidget 绑定与外部持久索引）
            if model is not None:
                model.blockSignals(prev_model_blocked)
                persistent_indexes = model.persistentIndexList()
                if persistent_indexes:
                    new_indexes = []
                    for pidx in persistent_indexes:
                        if pidx.isValid() and not pidx.parent().isValid() and 0 <= pidx.row() < row_count:
                            new_indexes.append(
                                model.index(old_row_to_new_row[pidx.row()], pidx.column(), pidx.parent())
                            )
                        else:
                            new_indexes.append(pidx)
                    model.changePersistentIndexList(persistent_indexes, new_indexes)

            # 恢复选中与当前单元格
            if sel_model is not None:
                sel_model.clearSelection()
                if current_cell is not None and current_cell[0] in rid_to_new_row:
                    new_curr_idx = model.index(
                        rid_to_new_row[current_cell[0]], current_cell[1]
                    )
                    sel_model.setCurrentIndex(new_curr_idx, QItemSelectionModel.NoUpdate)
                if selected_cells:
                    selection = QItemSelection()
                    for rid, col in selected_cells:
                        new_r = rid_to_new_row.get(rid)
                        if new_r is not None:
                            idx = model.index(new_r, col)
                            selection.select(idx, idx)
                    sel_model.select(selection, QItemSelectionModel.Select)
        finally:
            if model is not None:
                model.blockSignals(prev_model_blocked)
            if sel_model is not None:
                sel_model.blockSignals(prev_sel_blocked)
            self._is_rearranging = False
            self.setUpdatesEnabled(prev_updates)

        if model is not None:
            model.layoutChanged.emit()
        self.updateSelectedRows()
        if prev_updates:
            self.viewport().update()

    def _rearrange_data_fast(self, sorted_rows: list):
        """兼容旧内部方法名，按稳定行标识原地重排"""
        self._rearrange_rows_by_ids(sorted_rows)


class TableView(TableBase, QTableView):
    """Table view"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        updateDynamicStyle(self)

    def isSelectRightClickedRow(self):
        return self._isSelectRightClickedRow

    def setSelectRightClickedRow(self, isSelect: bool):
        self._isSelectRightClickedRow = isSelect

    selectRightClickedRow = Property(
        bool, isSelectRightClickedRow, setSelectRightClickedRow
    )


class SortableTableView(SortableTableMixin, TableView):
    """可排序的表格视图"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._update_header_tri_state()

    def canRestoreOriginalOrder(self) -> bool:
        """仅对支持 sort(-1) 恢复源顺序的代理模型开放三态排序"""
        return isinstance(self.model(), QSortFilterProxyModel)

    def _update_header_tri_state(self):
        if hasattr(self, "horizontalHeader"):
            header = self.horizontalHeader()
            if isinstance(header, SortableHeaderView):
                header.setTriStateEnabled(self.canRestoreOriginalOrder())

    def setModel(self, model):
        super().setModel(model)
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder
        if hasattr(self, "horizontalHeader"):
            header = self.horizontalHeader()
            if isinstance(header, SortableHeaderView):
                header.setTriStateEnabled(self.canRestoreOriginalOrder())
                header.setSortIndicator(-1, Qt.AscendingOrder)

    def _restore_original_order(self) -> bool:
        """恢复代理模型的源顺序；不可恢复的模型返回 False"""
        model = self.model()
        if model is None:
            self._sort_column = -1
            self._sort_order = Qt.AscendingOrder
            if hasattr(self, "horizontalHeader"):
                header = self.horizontalHeader()
                if isinstance(header, SortableHeaderView):
                    header.setSortIndicator(-1, Qt.AscendingOrder)
            return False

        if not self.canRestoreOriginalOrder():
            return False

        model.sort(-1, Qt.AscendingOrder)
        self._sort_column = -1
        self._sort_order = Qt.AscendingOrder

        if hasattr(self, "horizontalHeader"):
            header = self.horizontalHeader()
            if isinstance(header, SortableHeaderView):
                header.setSortIndicator(-1, Qt.AscendingOrder)
        return True

    def _sort_data(self):
        """排序模型数据"""
        if self._sort_column < 0 or not self.model():
            return

        # 让模型处理排序
        self.model().sort(self._sort_column, self._sort_order)

        # 更新表头排序指示器
        if hasattr(self, "horizontalHeader"):
            header = self.horizontalHeader()
            if isinstance(header, SortableHeaderView):
                header.setSortIndicator(self._sort_column, self._sort_order)


# 文件管理专用的排序函数
def get_file_sort_key(file_info: dict, column: int) -> Tuple[int, Any]:
    """文件管理排序键函数"""
    name = file_info.get("name", "")
    is_dir = file_info.get("is_dir", False)
    size = file_info.get("size", 0)
    mtime = file_info.get("mtime", datetime.min)

    # 目录优先
    dir_priority = 0 if is_dir else 1

    if column == 0:  # 名称列
        return (dir_priority, name.lower())
    elif column == 1:  # 大小列
        return (dir_priority, size if isinstance(size, (int, float)) else 0)
    elif column == 2:  # 日期列
        return (dir_priority, mtime if isinstance(mtime, datetime) else datetime.min)
    else:
        # 其他列
        value = file_info.get(str(column), "")
        return (dir_priority, str(value).lower())


def create_file_sort_adapter(column: int) -> Callable[[dict], Tuple[int, Any]]:
    """创建文件排序函数适配器"""

    def adapter(file_info: dict):
        return get_file_sort_key(file_info, column)

    return adapter


# 为现有类添加排序功能的便捷函数
def make_table_sortable(table: Any, sort_key_func: Optional[Callable] = None) -> Any:
    """使现有表格支持排序"""
    if isinstance(table, TableWidget):
        # 创建新的可排序表格并复制数据
        sortable_table = SortableTableWidget(table.parent())

        # 复制表头
        sortable_table.setColumnCount(table.columnCount())
        for col in range(table.columnCount()):
            header_item = table.horizontalHeaderItem(col)
            if header_item:
                sortable_table.setHorizontalHeaderItem(
                    col, QTableWidgetItem(header_item)
                )

        # 复制数据
        sortable_table.setRowCount(table.rowCount())
        for row in range(table.rowCount()):
            for col in range(table.columnCount()):
                item = table.item(row, col)
                if item:
                    sortable_table.setItem(row, col, QTableWidgetItem(item))

        # 设置自定义排序函数
        if sort_key_func:
            sortable_table.setSortKeyFunction(0, sort_key_func)

        return sortable_table

    elif isinstance(table, TableView):
        # 为TableView添加排序功能
        if hasattr(table, "model") and table.model():
            # 创建新的可排序视图
            sortable_view = SortableTableView(table.parent())
            sortable_view.setModel(table.model())

            if sort_key_func:
                sortable_view.setSortKeyFunction(0, sort_key_func)

            return sortable_view

    return table
