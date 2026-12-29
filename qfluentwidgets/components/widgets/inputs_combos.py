# coding:utf-8
"""ComboBox variant controls.

Provides:
- ``TransparentComboBox``: transparent background combo box following Fluent theme.
- ``FontComboBox``: system font selector with live font-family preview in button & menu.
- ``MultiSelectionComboBox``: multi-select combo box with checkboxes and add/remove API.
- ``TreeComboBox``: single-select dropdown backed by a real hierarchical ``TreeWidget``.
- ``MultiSelectionTreeComboBox``: multi-select hierarchical ``TreeWidget`` dropdown.
"""
import weakref
from typing import Iterable, List, Optional, Sequence, Set, Union

from PySide6.QtCore import (
    QEvent,
    QLocale,
    QObject,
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
    QGuiApplication,
    QIcon,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QListWidgetItem,
    QPushButton,
    QStyleOptionViewItem,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...common.animation import TranslateYAnimation
from ...common.design_tokens import designMetric
from ...common.font import getFont, setFont
from ...common.icon import FluentIcon as FIF
from ...common.icon import FluentIconBase, isDarkTheme
from ...common.material_surface import (
    SurfaceRole,
    control_state_spec,
    has_user_custom_qss,
    paint_focus_ring,
    subscribe_material_surface,
)
from ...common.style_sheet import styleSheetManager
from .acrylic_label import _is_qt_valid
from .combo_box import ComboBox, ComboBoxMenu, ComboItem
from .menu import IndicatorMenuItemDelegate, MenuAnimationType
from .tree_view import TreeWidget


def _is_zh_locale(widget: Optional[QWidget] = None) -> bool:
    cur = widget
    while cur is not None and _is_qt_valid(cur):
        try:
            if cur.testAttribute(Qt.WidgetAttribute.WA_SetLocale):
                return cur.locale().name().lower().startswith("zh")
            if cur.isWindow():
                break
            cur = cur.parentWidget()
        except Exception:
            break
    try:
        return QLocale().name().lower().startswith("zh")
    except Exception:
        return False


def _set_auto_accessible_name(widget: Optional[QWidget], name: str) -> None:
    if widget is None or not _is_qt_valid(widget):
        return
    last_auto = widget.property("_m20AutoAccessibleName")
    current = widget.accessibleName()
    if current and current != last_auto:
        return
    if current != name:
        widget.setAccessibleName(name)
    widget.setProperty("_m20AutoAccessibleName", name)


def _set_auto_accessible_description(widget: Optional[QWidget], desc: str) -> None:
    if widget is None or not _is_qt_valid(widget):
        return
    last_auto = widget.property("_m20AutoAccessibleDesc")
    current = widget.accessibleDescription()
    if current and current != last_auto:
        return
    if current != desc:
        widget.setAccessibleDescription(desc)
    widget.setProperty("_m20AutoAccessibleDesc", desc)


def _apply_auto_fixed_height(widget: QWidget, height: int) -> None:
    if not _is_qt_valid(widget):
        return
    h = int(height)
    last_auto = widget.property("_m20AutoHeight")
    if last_auto is not None and (widget.minimumHeight() != last_auto or widget.maximumHeight() != last_auto):
        return
    if widget.minimumHeight() != h or widget.maximumHeight() != h:
        widget.setFixedHeight(h)
    widget.setProperty("_m20AutoHeight", h)


def _set_auto_font(widget: QWidget, font: QFont) -> None:
    if not _is_qt_valid(widget):
        return
    widget._settingAutoFont = True
    try:
        widget.setFont(font)
    finally:
        widget._settingAutoFont = False


def _combo_density_metrics(widget: Optional[QWidget]):
    ctrl_h = int(designMetric("controlHeight", widget=widget, default=32))
    font_px = int(designMetric("inputFontSize", widget=widget, default=13))
    pad_x = int(designMetric("inputPaddingX", widget=widget, default=10))
    radius = float(designMetric("controlRadius", widget=widget, default=4))
    return ctrl_h, font_px, pad_x, radius


def _paint_combo_button(
    widget: QPushButton,
    painter: QPainter,
    *,
    transparent: bool,
    hovered: bool,
    pressed: bool,
    focused: bool,
    enabled: bool,
    is_placeholder: bool,
    arrow_y: float,
    text: str,
    pad_x: int,
    radius: float,
) -> None:
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    spec = control_state_spec(
        widget,
        SurfaceRole.INPUT,
        hovered=hovered,
        pressed=pressed,
        focused=focused,
        disabled=not enabled,
    )
    inset = max(0.75, spec.borderWidth / 2.0)
    rect = QRectF(widget.rect()).adjusted(inset, inset, -inset, -inset)

    if transparent:
        if spec.highContrast:
            painter.setBrush(spec.background if (hovered or pressed) else Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(spec.border, spec.borderWidth))
            painter.drawRoundedRect(rect, radius, radius)
        elif enabled and (hovered or pressed):
            nav_spec = control_state_spec(
                widget,
                SurfaceRole.NAV,
                hovered=hovered,
                pressed=pressed,
                disabled=False,
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(nav_spec.background)
            painter.drawRoundedRect(rect, radius, radius)
    else:
        painter.setBrush(spec.background)
        painter.setPen(QPen(spec.border, spec.borderWidth))
        painter.drawRoundedRect(rect, radius, radius)
        # Subtle Fluent bottom bevel accent when not in high-contrast mode
        if not spec.highContrast and spec.borderBottom != spec.border and rect.width() > 2 * radius:
            bevel_pen = QPen(spec.borderBottom, 1.0)
            painter.setPen(bevel_pen)
            painter.drawLine(
                QPoint(int(round(rect.left() + radius)), int(round(rect.bottom()))),
                QPoint(int(round(rect.right() - radius)), int(round(rect.bottom()))),
            )

    # Text color from unified state spec (handles light/dark, disabled, and HC overrides)
    if not enabled:
        fg = spec.foreground
    elif is_placeholder:
        fg = spec.secondaryForeground
    else:
        fg = spec.foreground

    painter.setFont(widget.font())
    painter.setPen(fg)
    right_reserve = 26.0
    text_rect = QRectF(
        float(pad_x),
        0.0,
        max(0.0, widget.width() - float(pad_x) - right_reserve),
        float(widget.height()),
    )
    elided = widget.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(text_rect.width()))
    painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), elided)

    # Dropdown chevron
    if not enabled:
        chevron = spec.foreground
    elif spec.highContrast:
        chevron = spec.foreground
    else:
        chevron = spec.secondaryForeground
    arrow_rect = QRectF(widget.width() - 22.0, widget.height() / 2.0 - 5.0 + arrow_y, 10.0, 10.0)
    painter.save()
    painter.setOpacity(chevron.alphaF())
    FIF.ARROW_DOWN.render(painter, arrow_rect, fill=chevron.name())
    painter.restore()

    if focused and enabled:
        painter.setOpacity(1.0)
        paint_focus_ring(painter, widget, radius)


class _SingleSelectMenuKeyFilter(QObject):
    """Keyboard navigation and selection support for single-select combo menus."""

    def __init__(self, combo: ComboBox, menu: ComboBoxMenu):
        super().__init__(menu)
        self._combo_ref = weakref.ref(combo)
        self._menu_ref = weakref.ref(menu)

    def eventFilter(self, obj, e: QEvent):
        if e.type() == QEvent.Type.KeyPress:
            menu = self._menu_ref()
            combo = self._combo_ref()
            if menu is None or not _is_qt_valid(menu):
                return False
            key = e.key()
            if key == Qt.Key.Key_Escape:
                menu.close()
                if combo is not None and _is_qt_valid(combo):
                    combo.setFocus(Qt.FocusReason.PopupFocusReason)
                e.accept()
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
                row = menu.view.currentRow()
                if combo is not None and _is_qt_valid(combo) and 0 <= row < combo.count():
                    if combo.items[row].isEnabled:
                        combo._onItemClicked(row)
                        menu.close()
                        combo.setFocus(Qt.FocusReason.PopupFocusReason)
                e.accept()
                return True
        return super().eventFilter(obj, e)


class TransparentComboBox(ComboBox):
    """Combo box with a transparent resting surface and subtle hover/pressed tint."""

    def __init__(self, parent: Optional[QWidget] = None):
        self._settingAutoFont = False
        self._hasExplicitFont = False
        super().__init__(parent=parent)
        self._hasExplicitFont = False
        # Deregister from COMBO_BOX QSS so theme switches do not reapply an opaque box
        # and has_user_custom_qss() stays False until the caller sets custom QSS.
        styleSheetManager.deregister(self)
        self.setStyleSheet("")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setObjectName("transparentComboBox")
        self.setMinimumWidth(88)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._applyDensityMetrics()
        self._refreshAccessibleTexts()
        subscribe_material_surface(self, self._onMaterialOrTokenChanged)

    def _onMaterialOrTokenChanged(self):
        self._applyDensityMetrics()
        self.update()

    def _applyDensityMetrics(self):
        ctrl_h, font_px, _pad_x, _radius = _combo_density_metrics(self)
        _apply_auto_fixed_height(self, ctrl_h)
        if not self._hasExplicitFont:
            _set_auto_font(self, getFont(font_px))

    def _refreshAccessibleTexts(self):
        if _is_zh_locale(self):
            _set_auto_accessible_name(self, "透明下拉框")
            _set_auto_accessible_description(
                self, "按空格或下方向键展开选项，使用上下方向键切换，回车确认"
            )
        else:
            _set_auto_accessible_name(self, "Transparent combo box")
            _set_auto_accessible_description(
                self, "Press Space or Down Arrow to open options, Up/Down to navigate, Enter to select"
            )

    def setFont(self, font: QFont):
        if not getattr(self, "_settingAutoFont", False):
            self._hasExplicitFont = True
        super().setFont(font)

    def minimumSizeHint(self) -> QSize:
        return QSize(max(self.minimumWidth(), 88), self.height())

    def changeEvent(self, e: QEvent):
        if e.type() in (QEvent.Type.LanguageChange, QEvent.Type.LocaleChange):
            self._refreshAccessibleTexts()
        super().changeEvent(e)

    def _createComboMenu(self):
        menu = ComboBoxMenu(self)
        menu.view.installEventFilter(_SingleSelectMenuKeyFilter(self, menu))
        _set_auto_accessible_name(
            menu.view, "下拉选项列表" if _is_zh_locale(self) else "Dropdown options"
        )
        return menu

    def _openPopupWithFocus(self):
        if not self.isEnabled() or not self.items:
            return
        self._showComboMenu()
        menu = self.dropMenu
        if menu is not None and _is_qt_valid(menu) and _is_qt_valid(menu.view):
            target_row = self.currentIndex() if self.currentIndex() >= 0 else 0
            if menu.view.count() > 0:
                menu.view.setCurrentRow(min(target_row, menu.view.count() - 1))
            menu.view.setFocus(Qt.FocusReason.PopupFocusReason)

    def keyPressEvent(self, e):
        if self.isEnabled() and e.key() in (
            Qt.Key.Key_Space,
            Qt.Key.Key_Down,
            Qt.Key.Key_Up,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
        ):
            self._openPopupWithFocus()
            e.accept()
            return
        super().keyPressEvent(e)

    def paintEvent(self, e):
        _ctrl_h, _font_px, pad_x, radius = _combo_density_metrics(self)
        if has_user_custom_qss(self):
            QPushButton.paintEvent(self, e)
            painter = QPainter(self)
            painter.setRenderHints(QPainter.RenderHint.Antialiasing)
            spec = control_state_spec(
                self,
                SurfaceRole.INPUT,
                hovered=self.isHover,
                pressed=self.isPressed,
                focused=self.hasFocus(),
                disabled=not self.isEnabled(),
            )
            chevron = spec.foreground if not self.isEnabled() else spec.secondaryForeground
            arrow_rect = QRectF(self.width() - 22.0, self.height() / 2.0 - 5.0 + self.arrowAni.y, 10.0, 10.0)
            painter.setOpacity(chevron.alphaF())
            FIF.ARROW_DOWN.render(painter, arrow_rect, fill=chevron.name())
            if self.hasFocus() and self.isEnabled():
                painter.setOpacity(1.0)
                paint_focus_ring(painter, self, radius)
            return

        painter = QPainter(self)
        _paint_combo_button(
            self,
            painter,
            transparent=True,
            hovered=self.isHover,
            pressed=self.isPressed,
            focused=self.hasFocus(),
            enabled=self.isEnabled(),
            is_placeholder=bool(self.property("isPlaceholderText")),
            arrow_y=self.arrowAni.y,
            text=self.text(),
            pad_x=pad_x,
            radius=radius,
        )


class _FontMenuItemDelegate(IndicatorMenuItemDelegate):
    """Menu item delegate that renders each font family name using its own typeface."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        family = str(index.data(Qt.ItemDataRole.DisplayRole) or "").strip()
        opt = QStyleOptionViewItem(option)
        if family:
            preview_font = QFont(opt.font)
            preview_font.setFamily(family)
            opt.font = preview_font
        super().paint(painter, opt, index)


class FontComboBox(ComboBox):
    """Combo box listing installed font families with live font-family preview.

    Signals
    -------
    currentFontChanged(QFont)
        Emitted whenever the selected font family changes.
    """

    currentFontChanged = Signal(QFont)

    def __init__(self, parent: Optional[QWidget] = None, *, populate: bool = True):
        self._settingAutoFont = False
        self._hasExplicitFont = False
        self._fontFilters = 0
        self._previewInButton = True
        super().__init__(parent=parent)
        self._hasExplicitFont = False
        styleSheetManager.deregister(self)
        self.setStyleSheet("")
        self._basePointSizeF = max(1.0, self.font().pointSizeF())
        self.setMaxVisibleItems(12)
        self.setMinimumWidth(88)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.currentTextChanged.connect(self._onFamilyChanged)
        self._applyDensityMetrics()
        self._refreshAccessibleTexts()
        subscribe_material_surface(self, self._onMaterialOrTokenChanged)
        if populate:
            self.reloadFonts()

    def _onMaterialOrTokenChanged(self):
        self._applyDensityMetrics()
        self.update()

    def _applyDensityMetrics(self):
        ctrl_h, _font_px, _pad_x, _radius = _combo_density_metrics(self)
        _apply_auto_fixed_height(self, ctrl_h)
        if not self._hasExplicitFont:
            self._applyButtonFont()

    def _refreshAccessibleTexts(self):
        if _is_zh_locale(self):
            _set_auto_accessible_name(self, "字体下拉框")
            _set_auto_accessible_description(
                self, "选择字体系列，按空格或下方向键展开列表"
            )
        else:
            _set_auto_accessible_name(self, "Font combo box")
            _set_auto_accessible_description(
                self, "Select a font family. Press Space or Down Arrow to open list"
            )

    def setFont(self, font: QFont):
        if not getattr(self, "_settingAutoFont", False):
            self._hasExplicitFont = True
        super().setFont(font)

    def minimumSizeHint(self) -> QSize:
        return QSize(max(self.minimumWidth(), 88), self.height())

    def changeEvent(self, e: QEvent):
        if e.type() in (QEvent.Type.LanguageChange, QEvent.Type.LocaleChange):
            self._refreshAccessibleTexts()
        super().changeEvent(e)

    def reloadFonts(self, families: Optional[Iterable[str]] = None):
        """Reload the font family list from ``QFontDatabase`` or a custom iterable."""
        prev = self.currentText()
        self.clear()
        if families is None:
            names = sorted(set(QFontDatabase.families()), key=lambda s: s.lower())
        else:
            names = list(families)
        for name in names:
            self.addItem(name, userData=name)
        if prev and self.findText(prev) >= 0:
            self.setCurrentText(prev)
        elif self.count() > 0:
            self.setCurrentIndex(0)

    def isPreviewInButton(self) -> bool:
        """Return whether the button text renders using the selected font family."""
        return self._previewInButton

    def setPreviewInButton(self, enabled: bool):
        """Enable or disable live font-family preview on the combo box button itself."""
        self._previewInButton = bool(enabled)
        self._applyButtonFont()
        self.update()

    def currentFont(self) -> QFont:
        """Return a ``QFont`` configured with the currently selected font family."""
        _ctrl_h, font_px, _pad_x, _radius = _combo_density_metrics(self)
        font = getFont(font_px)
        family = self.currentText()
        if family:
            font.setFamily(family)
        return font

    def setCurrentFont(self, font: Union[QFont, str]):
        """Select the font family matching ``font`` (``QFont`` or family name string)."""
        family = font.family() if isinstance(font, QFont) else str(font)
        idx = self.findText(family)
        if idx >= 0:
            self.setCurrentIndex(idx)
            self._applyButtonFont()

    def _applyButtonFont(self):
        if self._hasExplicitFont:
            return
        family = self.currentText()
        _ctrl_h, font_px, _pad_x, _radius = _combo_density_metrics(self)
        font = getFont(font_px)
        if self._previewInButton and family:
            font.setFamily(family)
        _set_auto_font(self, font)

    def _onFamilyChanged(self, family: str):
        self._applyButtonFont()
        if family:
            self.currentFontChanged.emit(self.currentFont())

    def _createComboMenu(self):
        menu = ComboBoxMenu(self)
        menu.view.setItemDelegate(_FontMenuItemDelegate())
        menu.view.installEventFilter(_SingleSelectMenuKeyFilter(self, menu))
        _set_auto_accessible_name(
            menu.view, "字体列表" if _is_zh_locale(self) else "Font list"
        )
        return menu

    def _openPopupWithFocus(self):
        if not self.isEnabled() or not self.items:
            return
        self._showComboMenu()
        menu = self.dropMenu
        if menu is not None and _is_qt_valid(menu) and _is_qt_valid(menu.view):
            target_row = self.currentIndex() if self.currentIndex() >= 0 else 0
            if menu.view.count() > 0:
                menu.view.setCurrentRow(min(target_row, menu.view.count() - 1))
            menu.view.setFocus(Qt.FocusReason.PopupFocusReason)

    def keyPressEvent(self, e):
        if self.isEnabled() and e.key() in (
            Qt.Key.Key_Space,
            Qt.Key.Key_Down,
            Qt.Key.Key_Up,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
        ):
            self._openPopupWithFocus()
            e.accept()
            return
        super().keyPressEvent(e)

    def paintEvent(self, e):
        _ctrl_h, _font_px, pad_x, radius = _combo_density_metrics(self)
        if has_user_custom_qss(self):
            QPushButton.paintEvent(self, e)
            painter = QPainter(self)
            painter.setRenderHints(QPainter.RenderHint.Antialiasing)
            spec = control_state_spec(
                self,
                SurfaceRole.INPUT,
                hovered=self.isHover,
                pressed=self.isPressed,
                focused=self.hasFocus(),
                disabled=not self.isEnabled(),
            )
            chevron = spec.foreground if not self.isEnabled() else spec.secondaryForeground
            arrow_rect = QRectF(self.width() - 22.0, self.height() / 2.0 - 5.0 + self.arrowAni.y, 10.0, 10.0)
            painter.setOpacity(chevron.alphaF())
            FIF.ARROW_DOWN.render(painter, arrow_rect, fill=chevron.name())
            if self.hasFocus() and self.isEnabled():
                painter.setOpacity(1.0)
                paint_focus_ring(painter, self, radius)
            return
        painter = QPainter(self)
        _paint_combo_button(
            self,
            painter,
            transparent=False,
            hovered=self.isHover,
            pressed=self.isPressed,
            focused=self.hasFocus(),
            enabled=self.isEnabled(),
            is_placeholder=bool(self.property("isPlaceholderText")),
            arrow_y=self.arrowAni.y,
            text=self.text(),
            pad_x=pad_x,
            radius=radius,
        )


class _MultiSelectMenu(ComboBoxMenu):
    """Popup menu hosting checkable items for MultiSelectionComboBox."""

    _ITEM_REF_ROLE = int(Qt.ItemDataRole.UserRole) + 100
    itemToggled = Signal(int, object, bool)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.view.itemClicked.connect(self._onRowClicked)
        self.view.installEventFilter(self)

    def _onRowClicked(self, item: QListWidgetItem):
        if item is None or not _is_qt_valid(item):
            return
        row = self.view.row(item)
        if row < 0:
            return
        if not (item.flags() & Qt.ItemFlag.ItemIsEnabled):
            return
        # Carry the identity as well as the index so a stale row cannot
        # select a replacement with identical display text.
        self.itemToggled.emit(row, item.data(self._ITEM_REF_ROLE), item.checkState() != Qt.Checked)

    def eventFilter(self, obj, e: QEvent):
        if obj is self.view and e.type() == QEvent.Type.KeyPress:
            key = e.key()
            if key == Qt.Key.Key_Space:
                item = self.view.currentItem()
                if item is not None:
                    self._onRowClicked(item)
                    e.accept()
                    return True
            elif key in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.close()
                parent = self.parentWidget()
                if parent is not None and _is_qt_valid(parent):
                    parent.setFocus(Qt.FocusReason.PopupFocusReason)
                e.accept()
                return True
        return super().eventFilter(obj, e)


class MultiSelectionComboBox(QPushButton):
    """Combo box allowing selection of multiple items with checkboxes.

    Signals
    -------
    selectedItemsChanged(list)
        Emitted with the list of currently selected item texts whenever selection changes.
    selectionChanged()
        Emitted whenever the selection changes.
    itemSelectionChanged(int, bool)
        Emitted with ``(index, isSelected)`` when an individual item changes.
    """

    selectedItemsChanged = Signal(list)
    selectionChanged = Signal()
    itemSelectionChanged = Signal(int, bool)

    _ITEM_FLAGS_ENABLED = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
    _ITEM_FLAGS_DISABLED = Qt.ItemFlag.ItemIsSelectable
    _ITEM_CHECKED = Qt.CheckState.Checked
    _ITEM_UNCHECKED = Qt.CheckState.Unchecked
    _ITEM_SIZE_HINT = QSize(0, 33)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._settingAutoFont = False
        self._hasExplicitFont = False
        self.isHover = False
        self.isPressed = False
        self.arrowAni = TranslateYAnimation(self)
        self.items: List[ComboItem] = []
        self._selectedIndices: Set[int] = set()
        self._placeholderText = ""
        self._separator = ", "
        self._maxVisibleItems = 10
        self._maxSelection = -1
        self._dropMenu: Optional[_MultiSelectMenu] = None

        self.setMinimumWidth(88)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.installEventFilter(self)
        self._applyDensityMetrics()
        self._updateDisplayText()
        subscribe_material_surface(self, self._onMaterialOrTokenChanged)

    def _onMaterialOrTokenChanged(self):
        self._applyDensityMetrics()
        self.update()

    def _applyDensityMetrics(self):
        ctrl_h, font_px, _pad_x, _radius = _combo_density_metrics(self)
        _apply_auto_fixed_height(self, ctrl_h)
        if not self._hasExplicitFont:
            _set_auto_font(self, getFont(font_px))

    def _refreshAccessibleTexts(self):
        count = len(self._selectedIndices)
        if _is_zh_locale(self):
            _set_auto_accessible_name(self, "多选下拉框")
            prefix = f"{self._placeholderText}，" if count == 0 and self._placeholderText else ""
            _set_auto_accessible_description(
                self,
                f"{prefix}已选 {count} 项，按空格或下方向键展开，方向键和空格切换选择",
            )
        else:
            _set_auto_accessible_name(self, "Multi-selection combo box")
            prefix = f"{self._placeholderText}. " if count == 0 and self._placeholderText else ""
            _set_auto_accessible_description(
                self,
                f"{prefix}{count} selected. Press Space or Down Arrow to open, arrow keys and Space to toggle selection",
            )

    def setFont(self, font: QFont):
        if not getattr(self, "_settingAutoFont", False):
            self._hasExplicitFont = True
        super().setFont(font)

    def minimumSizeHint(self) -> QSize:
        return QSize(max(self.minimumWidth(), 88), self.height())

    def changeEvent(self, e: QEvent):
        if e.type() in (QEvent.Type.LanguageChange, QEvent.Type.LocaleChange):
            self._refreshAccessibleTexts()
        super().changeEvent(e)

    # ------------------------------------------------------------------
    # Item management API
    # ------------------------------------------------------------------
    def addItem(self, text: str, icon: Union[str, QIcon, FluentIconBase] = None, userData=None, checked: bool = False):
        """Append an item to the combo box."""
        combo_item = ComboItem(text, icon, userData)
        self.items.append(combo_item)
        idx = len(self.items) - 1
        newly_selected = False
        if checked and (self._maxSelection < 0 or len(self._selectedIndices) < self._maxSelection):
            self._selectedIndices.add(idx)
            newly_selected = True
        if self._dropMenu is not None and _is_qt_valid(self._dropMenu):
            self._dropMenu.view.addItem(self._createMenuListItem(combo_item, newly_selected))
            self._refreshPopupMenuGeometry()
        self._updateDisplayText()
        if newly_selected:
            self.itemSelectionChanged.emit(idx, True)
            self._emitSelectionChanged()

    def addItems(self, texts: Iterable[str]):
        """Append multiple items to the combo box."""
        added = [ComboItem(text) for text in texts]
        self.items.extend(added)
        if added and self._dropMenu is not None and _is_qt_valid(self._dropMenu):
            view = self._dropMenu.view
            with view._batchUpdates(adjustOnExit=False):
                for combo_item in added:
                    view.addItem(self._createMenuListItem(combo_item, False))
            self._refreshPopupMenuGeometry()
        self._updateDisplayText()

    def insertItem(self, index: int, text: str, icon: Union[str, QIcon, FluentIconBase] = None, userData=None):
        """Insert an item at ``index`` while keeping existing selections aligned."""
        index = max(0, min(int(index), len(self.items)))
        combo_item = ComboItem(text, icon, userData)
        self.items.insert(index, combo_item)
        self._selectedIndices = {i + 1 if i >= index else i for i in self._selectedIndices}
        if self._dropMenu is not None and _is_qt_valid(self._dropMenu):
            self._dropMenu.view.insertItem(index, self._createMenuListItem(combo_item, False))
            self._syncAllMenuCheckStates()
            self._refreshPopupMenuGeometry()
        self._updateDisplayText()

    def removeItem(self, index: int):
        """Remove the item at ``index`` and update selected indices."""
        if not 0 <= index < len(self.items):
            return
        self.items.pop(index)
        was_selected = index in self._selectedIndices
        self._selectedIndices = {
            (i - 1 if i > index else i)
            for i in self._selectedIndices
            if i != index
        }
        if self._dropMenu is not None and _is_qt_valid(self._dropMenu):
            if not self.items:
                self._closePopupMenu()
            else:
                self._dropMenu.view.takeItem(index)
                self._syncAllMenuCheckStates()
                self._refreshPopupMenuGeometry()
        self._updateDisplayText()
        if was_selected:
            self._emitSelectionChanged()

    def clear(self):
        """Remove all items and clear selections."""
        had_selection = bool(self._selectedIndices)
        self.items.clear()
        self._selectedIndices.clear()
        self._closePopupMenu()
        self._updateDisplayText()
        if had_selection:
            self._emitSelectionChanged()

    def count(self) -> int:
        """Return total number of items."""
        return len(self.items)

    def itemText(self, index: int) -> str:
        """Return text of the item at ``index``."""
        return self.items[index].text if 0 <= index < len(self.items) else ""

    def itemData(self, index: int):
        """Return user data of the item at ``index``."""
        return self.items[index].userData if 0 <= index < len(self.items) else None

    def setItemEnabled(self, index: int, enabled: bool):
        """Enable or disable selection of the item at ``index``."""
        if 0 <= index < len(self.items):
            self.items[index].isEnabled = bool(enabled)
            self._syncMenuItemEnabled(index)

    def findText(self, text: str) -> int:
        """Return first item index matching ``text``, or -1."""
        for i, item in enumerate(self.items):
            if item.text == text:
                return i
        return -1

    def findData(self, data) -> int:
        """Return first item index matching ``data``, or -1."""
        for i, item in enumerate(self.items):
            if item.userData == data:
                return i
        return -1

    # ------------------------------------------------------------------
    # Selection API
    # ------------------------------------------------------------------
    def setPlaceholderText(self, text: str):
        """Set text displayed when no item is selected."""
        self._placeholderText = "" if text is None else str(text)
        self._updateDisplayText()

    def placeholderText(self) -> str:
        """Return placeholder text."""
        return self._placeholderText

    def setSeparator(self, separator: str):
        """Set separator string used to join selected item texts."""
        self._separator = separator
        self._updateDisplayText()

    def separator(self) -> str:
        """Return separator string."""
        return self._separator

    def setMaxSelection(self, count: int):
        """Limit the maximum number of selectable items (-1 for unlimited)."""
        self._maxSelection = int(count)
        if self._maxSelection >= 0 and len(self._selectedIndices) > self._maxSelection:
            keep = sorted(self._selectedIndices)[: self._maxSelection]
            self._selectedIndices = set(keep)
            self._syncAllMenuCheckStates()
            self._updateDisplayText()
            self._emitSelectionChanged()

    def maxSelection(self) -> int:
        """Return maximum number of selectable items (-1 for unlimited)."""
        return self._maxSelection

    def setMaxVisibleItems(self, num: int):
        """Set maximum visible rows in the popup menu."""
        self._maxVisibleItems = int(num)
        self._refreshPopupMenuGeometry()

    def maxVisibleItems(self) -> int:
        """Return maximum visible rows in the popup menu."""
        return self._maxVisibleItems

    def isIndexSelected(self, index: int) -> bool:
        """Return whether ``index`` is currently selected."""
        return index in self._selectedIndices

    def setIndexSelected(self, index: int, selected: bool):
        """Select or deselect the item at ``index``."""
        if not 0 <= index < len(self.items):
            return
        if selected and not self.items[index].isEnabled:
            return
        if selected:
            if index in self._selectedIndices:
                return
            if self._maxSelection >= 0 and len(self._selectedIndices) >= self._maxSelection:
                return
            self._selectedIndices.add(index)
        else:
            if index not in self._selectedIndices:
                return
            self._selectedIndices.remove(index)

        self._syncMenuCheckState(index, selected)
        self._updateDisplayText()
        self.itemSelectionChanged.emit(index, bool(selected))
        self._emitSelectionChanged()

    def selectedIndices(self) -> List[int]:
        """Return sorted list of selected item indices."""
        return sorted(self._selectedIndices)

    def selectedTexts(self) -> List[str]:
        """Return texts of all selected items in item order."""
        return [self.items[i].text for i in sorted(self._selectedIndices)]

    def selectedItems(self) -> List[str]:
        """Alias for ``selectedTexts()``."""
        return self.selectedTexts()

    def selectedData(self) -> List:
        """Return user data values of all selected items in item order."""
        return [self.items[i].userData for i in sorted(self._selectedIndices)]

    def setSelectedTexts(self, texts: Iterable[str]):
        """Replace current selection with items whose text appears in ``texts``."""
        target = set(texts)
        new_indices: Set[int] = set()
        for i, item in enumerate(self.items):
            if item.text in target and item.isEnabled:
                if self._maxSelection >= 0 and len(new_indices) >= self._maxSelection:
                    break
                new_indices.add(i)
        if new_indices == self._selectedIndices:
            return
        self._selectedIndices = new_indices
        self._syncAllMenuCheckStates()
        self._updateDisplayText()
        self._emitSelectionChanged()

    def setSelectedData(self, values: Iterable):
        """Replace current selection with items whose userData appears in ``values``."""
        target = list(values)
        new_indices: Set[int] = set()
        for i, item in enumerate(self.items):
            if item.userData in target and item.isEnabled:
                if self._maxSelection >= 0 and len(new_indices) >= self._maxSelection:
                    break
                new_indices.add(i)
        if new_indices == self._selectedIndices:
            return
        self._selectedIndices = new_indices
        self._syncAllMenuCheckStates()
        self._updateDisplayText()
        self._emitSelectionChanged()

    def selectAll(self):
        """Select all enabled items up to ``maxSelection``."""
        new_indices: Set[int] = set()
        for i, item in enumerate(self.items):
            if not item.isEnabled:
                continue
            if self._maxSelection >= 0 and len(new_indices) >= self._maxSelection:
                break
            new_indices.add(i)
        if new_indices == self._selectedIndices:
            return
        self._selectedIndices = new_indices
        self._syncAllMenuCheckStates()
        self._updateDisplayText()
        self._emitSelectionChanged()

    def clearSelection(self):
        """Deselect all items."""
        if not self._selectedIndices:
            return
        self._selectedIndices.clear()
        self._syncAllMenuCheckStates()
        self._updateDisplayText()
        self._emitSelectionChanged()

    def _emitSelectionChanged(self):
        self.selectedItemsChanged.emit(self.selectedTexts())
        self.selectionChanged.emit()

    def _updateDisplayText(self):
        texts = self.selectedTexts()
        if texts:
            self.setProperty("isPlaceholderText", False)
            self.setText(self._separator.join(texts))
        else:
            self.setProperty("isPlaceholderText", True)
            self.setText(self._placeholderText)
        self._refreshAccessibleTexts()
        self.update()

    def _menuItemFlags(self, item: ComboItem):
        return self._ITEM_FLAGS_ENABLED if item.isEnabled else self._ITEM_FLAGS_DISABLED

    def _createMenuListItem(self, item: ComboItem, checked: bool) -> QListWidgetItem:
        icon = item.icon
        list_item = QListWidgetItem(item.text) if icon.isNull() else QListWidgetItem(icon, item.text)
        list_item.setFlags(self._menuItemFlags(item))
        list_item.setData(_MultiSelectMenu._ITEM_REF_ROLE, item)
        list_item.setCheckState(self._ITEM_CHECKED if checked else self._ITEM_UNCHECKED)
        list_item.setSizeHint(self._ITEM_SIZE_HINT)
        return list_item

    def _syncMenuItemEnabled(self, index: int):
        if self._dropMenu is not None and _is_qt_valid(self._dropMenu) and 0 <= index < len(self.items):
            row_item = self._dropMenu.view.item(index)
            if row_item is not None:
                row_item.setFlags(self._menuItemFlags(self.items[index]))

    def _syncMenuCheckState(self, index: int, checked: bool):
        if self._dropMenu is not None and _is_qt_valid(self._dropMenu):
            row_item = self._dropMenu.view.item(index)
            if row_item is not None:
                row_item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)

    def _syncAllMenuCheckStates(self):
        if self._dropMenu is not None and _is_qt_valid(self._dropMenu):
            for i in range(self._dropMenu.view.count()):
                row_item = self._dropMenu.view.item(i)
                if row_item is not None:
                    row_item.setCheckState(
                        Qt.CheckState.Checked if i in self._selectedIndices else Qt.CheckState.Unchecked
                    )

    def _closePopupMenu(self):
        menu = self._dropMenu
        self._dropMenu = None
        if menu is not None and _is_qt_valid(menu):
            menu.view.clear()
            menu.close()

    def _refreshPopupMenuGeometry(self):
        menu = self._dropMenu
        if menu is None or not _is_qt_valid(menu):
            return
        if not self.items:
            self._closePopupMenu()
            return
        menu.setMaxVisibleItems(self._maxVisibleItems)
        if menu.view.width() < self.width():
            menu.view.setMinimumWidth(self.width())
        x = -menu.width() // 2 + menu.layout().contentsMargins().left() + self.width() // 2
        pd = self.mapToGlobal(QPoint(x, self.height()))
        menu.view.adjustSize(pd, MenuAnimationType.DROP_DOWN)
        menu.adjustSize()
        ani = getattr(getattr(menu, "aniManager", None), "ani", None)
        if ani is None or ani.state() != ani.State.Running:
            menu.clearMask()

    # ------------------------------------------------------------------
    # Popup menu lifecycle
    # ------------------------------------------------------------------
    def showPopup(self):
        """Show the multi-selection popup menu."""
        if not self.items or not self.isEnabled():
            return
        self._closePopupMenu()

        menu = _MultiSelectMenu(self)
        view = menu.view
        selected = self._selectedIndices
        try:
            with view._batchUpdates(adjustOnExit=False):
                for i, item in enumerate(self.items):
                    view.addItem(self._createMenuListItem(item, i in selected))
                view.setMaxVisibleItems(self._maxVisibleItems)
                if view.minimumWidth() < self.width():
                    view.setMinimumWidth(self.width())
        except Exception:
            if _is_qt_valid(menu):
                menu.close()
                menu.deleteLater()
            raise

        menu.itemToggled.connect(self._onMenuItemToggled)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        _set_auto_accessible_name(
            view, "多选选项列表" if _is_zh_locale(self) else "Multi-selection options"
        )

        self_ref = weakref.ref(self)
        menu_ref = weakref.ref(menu)

        def _cleanup():
            w = self_ref()
            if w is not None and w._dropMenu is menu_ref():
                w._dropMenu = None

        menu.destroyed[()].connect(_cleanup)
        menu.closedSignal.connect(_cleanup)
        self._dropMenu = menu

        view.adjustSize()
        menu.adjustSize()
        x = -menu.width() // 2 + menu.layout().contentsMargins().left() + self.width() // 2
        pd = self.mapToGlobal(QPoint(x, self.height()))
        # PySide can bind a subclass instance's exec to QMenu.exec instead.
        ComboBoxMenu.exec(menu, pd, aniType=MenuAnimationType.DROP_DOWN)
        if _is_qt_valid(menu) and _is_qt_valid(view):
            if view.currentRow() < 0 and view.count() > 0:
                view.setCurrentRow(0)
            view.setFocus(Qt.FocusReason.PopupFocusReason)

    def _onMenuItemToggled(self, index: int, item: ComboItem, checked: bool):
        if self.sender() is not self._dropMenu:
            return
        if not 0 <= index < len(self.items) or self.items[index] is not item or not item.isEnabled:
            return
        # setIndexSelected applies the selection limit and updates the row
        # only after accepting the new value.
        self.setIndexSelected(index, checked)

    def eventFilter(self, obj, e: QEvent):
        if obj is self:
            if e.type() == QEvent.Type.MouseButtonPress:
                self.isPressed = True
                self.update()
            elif e.type() == QEvent.Type.MouseButtonRelease:
                self.isPressed = False
                self.update()
            elif e.type() == QEvent.Type.Enter:
                self.isHover = True
                self.update()
            elif e.type() == QEvent.Type.Leave:
                self.isHover = False
                self.update()
        return super().eventFilter(obj, e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if self.isEnabled() and e.button() == Qt.LeftButton and self.rect().contains(e.pos()):
            self.showPopup()

    def keyPressEvent(self, e):
        if self.isEnabled() and e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Down, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.showPopup()
            e.accept()
            return
        super().keyPressEvent(e)

    def paintEvent(self, e):
        _ctrl_h, _font_px, pad_x, radius = _combo_density_metrics(self)
        if has_user_custom_qss(self):
            QPushButton.paintEvent(self, e)
            painter = QPainter(self)
            painter.setRenderHints(QPainter.RenderHint.Antialiasing)
            spec = control_state_spec(
                self,
                SurfaceRole.INPUT,
                hovered=self.isHover,
                pressed=self.isPressed,
                focused=self.hasFocus(),
                disabled=not self.isEnabled(),
            )
            chevron = spec.foreground if not self.isEnabled() else spec.secondaryForeground
            arrow_rect = QRectF(self.width() - 22.0, self.height() / 2.0 - 5.0 + self.arrowAni.y, 10.0, 10.0)
            painter.setOpacity(chevron.alphaF())
            FIF.ARROW_DOWN.render(painter, arrow_rect, fill=chevron.name())
            if self.hasFocus() and self.isEnabled():
                painter.setOpacity(1.0)
                paint_focus_ring(painter, self, radius)
            return

        painter = QPainter(self)
        _paint_combo_button(
            self,
            painter,
            transparent=False,
            hovered=self.isHover,
            pressed=self.isPressed,
            focused=self.hasFocus(),
            enabled=self.isEnabled(),
            is_placeholder=bool(self.property("isPlaceholderText")),
            arrow_y=self.arrowAni.y,
            text=self.text(),
            pad_x=pad_x,
            radius=radius,
        )


def _tree_item_path(item: QTreeWidgetItem, separator: str = " / ") -> str:
    parts: List[str] = []
    cur: Optional[QTreeWidgetItem] = item
    while cur is not None:
        parts.append(cur.text(0))
        cur = cur.parent()
    parts.reverse()
    return separator.join(parts)


class _TreePopupFrame(QFrame):
    """Frameless popup container hosting a TreeWidget for tree combo boxes."""

    def __init__(self, tree: TreeWidget, parent: Optional[QWidget] = None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.tree = tree
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(0)
        layout.addWidget(tree)
        self.setObjectName("treeComboPopup")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        is_dark = isDarkTheme()
        bg = QColor(44, 44, 44) if is_dark else QColor(249, 249, 249)
        border = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 26)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 7.0, 7.0)


class _TreeComboBase(QPushButton):
    """Shared button presentation and popup positioning for tree combo boxes."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.isHover = False
        self.isPressed = False
        self.arrowAni = TranslateYAnimation(self)
        self._placeholderText = ""
        self._pathSeparator = " / "
        self._popupMaxHeight = 280

        self.treeWidget = TreeWidget()
        self.treeWidget.setHeaderHidden(True)
        self.treeWidget.setBorderVisible(False)
        self.treeWidget.setRootIsDecorated(True)
        self.treeWidget.setUniformRowHeights(True)

        self._popup = _TreePopupFrame(self.treeWidget, self)
        self._popup.hide()

        setFont(self)
        self.setFixedHeight(33)
        self.setMinimumWidth(160)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.installEventFilter(self)
        self.treeWidget.installEventFilter(self)
        self._popup.installEventFilter(self)
        subscribe_material_surface(self, self.update)

    def tree(self) -> TreeWidget:
        """Return the internal ``TreeWidget`` backing the dropdown."""
        return self.treeWidget

    def setPlaceholderText(self, text: str):
        """Set text displayed when nothing is selected."""
        self._placeholderText = "" if text is None else str(text)
        self._refreshDisplayText()

    def placeholderText(self) -> str:
        """Return placeholder text."""
        return self._placeholderText

    def setPathSeparator(self, separator: str):
        """Set separator used when formatting hierarchical paths."""
        self._pathSeparator = str(separator)
        self._refreshDisplayText()

    def pathSeparator(self) -> str:
        """Return separator used when formatting hierarchical paths."""
        return self._pathSeparator

    def setPopupMaxHeight(self, height: int):
        """Set maximum logical height of the dropdown popup."""
        self._popupMaxHeight = max(80, int(height))

    def popupMaxHeight(self) -> int:
        """Return maximum logical height of the dropdown popup."""
        return self._popupMaxHeight

    def addTopLevelItem(self, text: str, userData=None, icon: Union[str, QIcon, FluentIconBase] = None) -> QTreeWidgetItem:
        """Create and append a root tree node."""
        item = QTreeWidgetItem([str(text)])
        item.setData(0, Qt.ItemDataRole.UserRole, userData)
        if icon is not None:
            item.setIcon(0, icon.icon() if isinstance(icon, FluentIconBase) else QIcon(icon))
        self.treeWidget.addTopLevelItem(item)
        return item

    def addChildItem(
        self,
        parent: QTreeWidgetItem,
        text: str,
        userData=None,
        icon: Union[str, QIcon, FluentIconBase] = None,
    ) -> QTreeWidgetItem:
        """Create and append a child node under ``parent``."""
        item = QTreeWidgetItem(parent, [str(text)])
        item.setData(0, Qt.ItemDataRole.UserRole, userData)
        if icon is not None:
            item.setIcon(0, icon.icon() if isinstance(icon, FluentIconBase) else QIcon(icon))
        return item

    def iterItems(self) -> List[QTreeWidgetItem]:
        """Return all tree items in depth-first pre-order."""
        result: List[QTreeWidgetItem] = []

        def _walk(node: QTreeWidgetItem):
            result.append(node)
            for i in range(node.childCount()):
                _walk(node.child(i))

        for i in range(self.treeWidget.topLevelItemCount()):
            _walk(self.treeWidget.topLevelItem(i))
        return result

    def clear(self):
        """Remove all nodes from the tree."""
        self.treeWidget.clear()
        self._refreshDisplayText()

    def _refreshDisplayText(self):
        pass

    def _estimatePopupHeight(self) -> int:
        rows = len(self.iterItems())
        row_h = 30
        return max(96, min(self._popupMaxHeight, rows * row_h + 16))

    def _popupScreenGeometry(self) -> QRect:
        anchor_tl = self.mapToGlobal(QPoint(0, 0))
        anchor_center = self.mapToGlobal(QPoint(self.width() // 2, self.height() // 2))
        screen = (
            QGuiApplication.screenAt(anchor_center)
            or QGuiApplication.screenAt(anchor_tl)
            or self.screen()
            or QGuiApplication.primaryScreen()
        )
        avail = screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)
        if not avail.isValid() or avail.width() <= 0 or avail.height() <= 0:
            avail = QRect(0, 0, 1920, 1080)
        return avail

    def _computePopupGeometry(self, preferred_width: int, preferred_height: int) -> QRect:
        avail = self._popupScreenGeometry()
        w = max(1, min(int(preferred_width), avail.width()))
        h = max(1, min(int(preferred_height), avail.height()))
        gap = 2

        anchor_tl = self.mapToGlobal(QPoint(0, 0))
        x = anchor_tl.x()
        below_y = anchor_tl.y() + self.height() + gap
        above_y = anchor_tl.y() - h - gap
        space_below = (avail.top() + avail.height()) - below_y
        space_above = (anchor_tl.y() - gap) - avail.top()

        if space_below >= h:
            y = below_y
        elif space_above >= h:
            y = above_y
        elif space_above > space_below:
            y = above_y
        else:
            y = below_y

        max_x = avail.left() + max(0, avail.width() - w)
        max_y = avail.top() + max(0, avail.height() - h)
        x = max(avail.left(), min(x, max_x))
        y = max(avail.top(), min(y, max_y))
        return QRect(x, y, w, h)

    def _preparePopupFocus(self):
        if self.treeWidget.currentItem() is None and self.treeWidget.topLevelItemCount() > 0:
            self.treeWidget.setCurrentItem(self.treeWidget.topLevelItem(0))

    def _closePopupAndReturnFocus(self):
        self._popup.hide()
        self.setFocus(Qt.FocusReason.PopupFocusReason)

    def _handlePopupKeyPress(self, e) -> bool:
        if e.key() == Qt.Key.Key_Escape:
            self._closePopupAndReturnFocus()
            e.accept()
            return True
        return False

    def showPopup(self):
        """Show the hierarchical tree popup."""
        if not self.isEnabled():
            return
        geo = self._computePopupGeometry(max(self.width(), 220), self._estimatePopupHeight())
        self.treeWidget.setMinimumSize(0, 0)
        self._popup.setMinimumSize(0, 0)
        self._popup.setFixedSize(geo.size())
        self._popup.move(geo.topLeft())
        self._preparePopupFocus()
        self._popup.show()
        self.treeWidget.setFocus(Qt.FocusReason.PopupFocusReason)

    def hidePopup(self):
        """Hide the dropdown popup."""
        self._popup.hide()

    def isPopupVisible(self) -> bool:
        """Return whether the dropdown popup is currently visible."""
        return self._popup.isVisible()

    def eventFilter(self, obj, e: QEvent):
        if obj is self:
            if e.type() == QEvent.Type.MouseButtonPress:
                self.isPressed = True
                self.update()
            elif e.type() == QEvent.Type.MouseButtonRelease:
                self.isPressed = False
                self.update()
            elif e.type() == QEvent.Type.Enter:
                self.isHover = True
                self.update()
            elif e.type() == QEvent.Type.Leave:
                self.isHover = False
                self.update()
        elif (obj is self.treeWidget or obj is self._popup) and e.type() == QEvent.Type.KeyPress:
            if self._handlePopupKeyPress(e):
                return True
        return super().eventFilter(obj, e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if not self.isEnabled():
            return
        if e.button() != Qt.MouseButton.LeftButton or not self.rect().contains(e.pos()):
            return
        if self._popup.isVisible():
            self.hidePopup()
        else:
            self.showPopup()

    def keyPressEvent(self, e):
        if self.isEnabled() and e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Down, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.showPopup()
            e.accept()
            return
        super().keyPressEvent(e)

    def paintEvent(self, e):
        _ctrl_h, _font_px, pad_x, radius = _combo_density_metrics(self)
        if has_user_custom_qss(self):
            QPushButton.paintEvent(self, e)
            painter = QPainter(self)
            painter.setRenderHints(QPainter.RenderHint.Antialiasing)
            spec = control_state_spec(
                self,
                SurfaceRole.INPUT,
                hovered=self.isHover,
                pressed=self.isPressed,
                focused=self.hasFocus(),
                disabled=not self.isEnabled(),
            )
            chevron = spec.foreground if not self.isEnabled() else spec.secondaryForeground
            arrow_rect = QRectF(self.width() - 22.0, self.height() / 2.0 - 5.0 + self.arrowAni.y, 10.0, 10.0)
            painter.setOpacity(chevron.alphaF())
            FIF.ARROW_DOWN.render(painter, arrow_rect, fill=chevron.name())
            if self.hasFocus() and self.isEnabled():
                painter.setOpacity(1.0)
                paint_focus_ring(painter, self, radius)
            return

        painter = QPainter(self)
        _paint_combo_button(
            self,
            painter,
            transparent=False,
            hovered=self.isHover,
            pressed=self.isPressed,
            focused=self.hasFocus(),
            enabled=self.isEnabled(),
            is_placeholder=bool(self.property("isPlaceholderText")),
            arrow_y=self.arrowAni.y,
            text=self.text(),
            pad_x=pad_x,
            radius=radius,
        )


class TreeComboBox(_TreeComboBase):
    """Single-selection combo box backed by a real hierarchical ``TreeWidget``.

    Signals
    -------
    currentItemChanged(QTreeWidgetItem)
        Emitted when the selected tree item changes.
    currentTextChanged(str)
        Emitted with the selected item's display text.
    currentPathChanged(str)
        Emitted with the full hierarchical path of the selected item.
    """

    currentItemChanged = Signal(object)
    currentTextChanged = Signal(str)
    currentPathChanged = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._currentItem: Optional[QTreeWidgetItem] = None
        self._showFullPath = True
        self._leafOnly = False
        self.treeWidget.itemClicked.connect(self._onItemClicked)
        self._refreshDisplayText()

    def setShowFullPath(self, show: bool):
        """Show the full parent-to-child path in the button text if True."""
        self._showFullPath = bool(show)
        self._refreshDisplayText()

    def showFullPath(self) -> bool:
        """Return whether the button shows the full hierarchical path."""
        return self._showFullPath

    def _validCurrentItem(self) -> Optional[QTreeWidgetItem]:
        item = self._currentItem
        if item is None:
            return None
        if not _is_qt_valid(item) or item.treeWidget() is not self.treeWidget:
            return None
        return item

    def _preparePopupFocus(self):
        cur = self._validCurrentItem()
        if cur is not None:
            p = cur.parent()
            while p is not None:
                p.setExpanded(True)
                p = p.parent()
            self.treeWidget.setCurrentItem(cur)
        else:
            super()._preparePopupFocus()

    def addChildItem(
        self,
        parent: QTreeWidgetItem,
        text: str,
        userData=None,
        icon: Union[str, QIcon, FluentIconBase] = None,
    ) -> QTreeWidgetItem:
        """Create and append a child node under ``parent``."""
        item = super().addChildItem(parent, text, userData=userData, icon=icon)
        if self._leafOnly and parent is self._validCurrentItem():
            self.setCurrentItem(None)
        return item

    def setLeafOnly(self, leaf_only: bool):
        """If True, only leaf items without children may be selected."""
        self._leafOnly = bool(leaf_only)
        if self._leafOnly:
            cur = self._validCurrentItem()
            if cur is not None and cur.childCount() > 0:
                self.setCurrentItem(None)

    def isLeafOnly(self) -> bool:
        """Return whether selection is restricted to leaf nodes."""
        return self._leafOnly

    def currentItem(self) -> Optional[QTreeWidgetItem]:
        """Return the currently selected ``QTreeWidgetItem``, or None."""
        return self._validCurrentItem()

    def currentText(self) -> str:
        """Return the label of the currently selected item."""
        cur = self._validCurrentItem()
        return cur.text(0) if cur is not None else ""

    def currentPath(self) -> str:
        """Return the full hierarchical path string of the selected item."""
        cur = self._validCurrentItem()
        if cur is None:
            return ""
        return _tree_item_path(cur, self._pathSeparator)

    def currentData(self):
        """Return ``Qt.UserRole`` data of the selected item."""
        cur = self._validCurrentItem()
        if cur is None:
            return None
        return cur.data(0, Qt.ItemDataRole.UserRole)

    def setCurrentItem(self, item: Optional[QTreeWidgetItem]):
        """Select ``item`` (or clear selection when None)."""
        if item is not None:
            if not _is_qt_valid(item) or item.treeWidget() is not self.treeWidget:
                return
            if not (item.flags() & Qt.ItemFlag.ItemIsEnabled):
                return
            if self._leafOnly and item.childCount() > 0:
                return
        if item is self._validCurrentItem():
            return
        self._currentItem = item
        if item is not None:
            self.treeWidget.setCurrentItem(item)
            # Ensure ancestors are expanded
            p = item.parent()
            while p is not None:
                p.setExpanded(True)
                p = p.parent()
        else:
            self.treeWidget.setCurrentItem(None)
        self._refreshDisplayText()
        self.currentItemChanged.emit(item)
        self.currentTextChanged.emit(self.currentText())
        self.currentPathChanged.emit(self.currentPath())

    def setCurrentPath(self, path: Union[str, Sequence[str]]):
        """Select the item matching ``path`` (string separated by ``pathSeparator`` or sequence of names)."""
        if isinstance(path, str):
            raw = path.split(self._pathSeparator) if self._pathSeparator else [path]
            parts = [p.strip() for p in raw]
        else:
            parts = list(path)
        parts = [p for p in parts if p]
        if not parts:
            self.setCurrentItem(None)
            return

        current: Optional[QTreeWidgetItem] = None
        for i in range(self.treeWidget.topLevelItemCount()):
            cand = self.treeWidget.topLevelItem(i)
            if cand.text(0) == parts[0]:
                current = cand
                break
        if current is None:
            return

        for segment in parts[1:]:
            found = None
            for i in range(current.childCount()):
                ch = current.child(i)
                if ch.text(0) == segment:
                    found = ch
                    break
            if found is None:
                return
            current = found

        self.setCurrentItem(current)

    def clear(self):
        """Remove all nodes and reset current selection."""
        had_item = self._currentItem is not None
        self._currentItem = None
        super().clear()
        if had_item:
            self.currentItemChanged.emit(None)
            self.currentTextChanged.emit("")
            self.currentPathChanged.emit("")

    def _handlePopupKeyPress(self, e) -> bool:
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._onItemClicked(self.treeWidget.currentItem(), 0)
            e.accept()
            return True
        return super()._handlePopupKeyPress(e)

    def _onItemClicked(self, item: QTreeWidgetItem, column: int):
        if item is None or not _is_qt_valid(item) or item.treeWidget() is not self.treeWidget:
            return
        if not (item.flags() & Qt.ItemFlag.ItemIsEnabled):
            return
        if self._leafOnly and item.childCount() > 0:
            item.setExpanded(not item.isExpanded())
            return
        self.setCurrentItem(item)
        self._closePopupAndReturnFocus()

    def _refreshDisplayText(self):
        if self._validCurrentItem() is None:
            self.setProperty("isPlaceholderText", True)
            self.setText(self._placeholderText)
        else:
            self.setProperty("isPlaceholderText", False)
            self.setText(self.currentPath() if self._showFullPath else self.currentText())
        self.update()


class MultiSelectionTreeComboBox(_TreeComboBase):
    """Multi-selection combo box backed by a checkable hierarchical ``TreeWidget``.

    Supports optional parent-child check cascading and tri-state parent indicators.

    Signals
    -------
    checkedItemsChanged(list)
        Emitted with the list of checked ``QTreeWidgetItem`` instances.
    selectionChanged()
        Emitted whenever checked states change.
    """

    checkedItemsChanged = Signal(list)
    selectionChanged = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self._cascadeCheck = True
        self._leafOnlyResult = True
        self._syncing = False
        self.treeWidget.itemChanged.connect(self._onItemChanged)
        self._refreshDisplayText()

    def setCascadeCheck(self, enabled: bool):
        """Enable or disable cascading check states between parent and child nodes."""
        self._cascadeCheck = bool(enabled)

    def isCascadeCheck(self) -> bool:
        """Return whether parent-child cascading is enabled."""
        return self._cascadeCheck

    def setLeafOnlyResult(self, leaf_only: bool):
        """If True, ``checkedItems()``/``checkedPaths()`` report checked leaf items only."""
        self._leafOnlyResult = bool(leaf_only)
        self._refreshDisplayText()

    def isLeafOnlyResult(self) -> bool:
        """Return whether summary and getters filter to leaf nodes."""
        return self._leafOnlyResult

    def addTopLevelItem(
        self,
        text: str,
        userData=None,
        icon: Union[str, QIcon, FluentIconBase] = None,
        checked: bool = False,
    ) -> QTreeWidgetItem:
        """Append a checkable root tree item."""
        before = self.checkedItems()
        self._syncing = True
        try:
            item = super().addTopLevelItem(text, userData=userData, icon=icon)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        finally:
            self._syncing = False
        self._refreshDisplayText()
        if self.checkedItems() != before:
            self._emitSelectionChanged()
        return item

    def addChildItem(
        self,
        parent: QTreeWidgetItem,
        text: str,
        userData=None,
        icon: Union[str, QIcon, FluentIconBase] = None,
        checked: bool = False,
    ) -> QTreeWidgetItem:
        """Append a checkable child tree item under ``parent``."""
        before = self.checkedItems()
        self._syncing = True
        try:
            item = super().addChildItem(parent, text, userData=userData, icon=icon)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            if self._cascadeCheck:
                self._updateAncestors(parent)
        finally:
            self._syncing = False
        self._refreshDisplayText()
        if self.checkedItems() != before:
            self._emitSelectionChanged()
        return item

    def checkedItems(self) -> List[QTreeWidgetItem]:
        """Return all checked items (leaf-only when ``isLeafOnlyResult()`` is True)."""
        result: List[QTreeWidgetItem] = []
        for item in self.iterItems():
            if item.checkState(0) == Qt.CheckState.Checked:
                if self._leafOnlyResult and item.childCount() > 0:
                    continue
                result.append(item)
        return result

    def checkedTexts(self) -> List[str]:
        """Return display texts of checked items."""
        return [item.text(0) for item in self.checkedItems()]

    def checkedPaths(self) -> List[str]:
        """Return hierarchical paths of checked items."""
        return [_tree_item_path(item, self._pathSeparator) for item in self.checkedItems()]

    def checkedData(self) -> List:
        """Return ``Qt.UserRole`` values of checked items."""
        return [item.data(0, Qt.ItemDataRole.UserRole) for item in self.checkedItems()]

    def setItemChecked(self, item: QTreeWidgetItem, checked: bool):
        """Programmatically check or uncheck ``item``."""
        if item is None or not _is_qt_valid(item) or item.treeWidget() is not self.treeWidget:
            return
        if checked and not (item.flags() & Qt.ItemFlag.ItemIsEnabled):
            return
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        if item.checkState(0) == state:
            return
        item.setCheckState(0, state)

    def clearSelection(self):
        """Uncheck all items in the tree."""
        changed = False
        self._syncing = True
        try:
            for item in self.iterItems():
                if item.checkState(0) != Qt.CheckState.Unchecked:
                    item.setCheckState(0, Qt.CheckState.Unchecked)
                    changed = True
        finally:
            self._syncing = False
        self._refreshDisplayText()
        if changed:
            self._emitSelectionChanged()

    def clear(self):
        """Remove all nodes from the tree."""
        had_checked = bool(self.checkedItems())
        super().clear()
        if had_checked:
            self._emitSelectionChanged()

    def _setDescendantsState(self, parent: QTreeWidgetItem, state: Qt.CheckState):
        for i in range(parent.childCount()):
            child = parent.child(i)
            child.setCheckState(0, state)
            self._setDescendantsState(child, state)

    def _updateAncestors(self, item: Optional[QTreeWidgetItem]):
        cur = item
        while cur is not None:
            checked_count = 0
            partial_count = 0
            total = cur.childCount()
            for i in range(total):
                st = cur.child(i).checkState(0)
                if st == Qt.CheckState.Checked:
                    checked_count += 1
                elif st == Qt.CheckState.PartiallyChecked:
                    partial_count += 1
            if checked_count == total and total > 0:
                cur.setCheckState(0, Qt.CheckState.Checked)
            elif checked_count == 0 and partial_count == 0:
                cur.setCheckState(0, Qt.CheckState.Unchecked)
            else:
                cur.setCheckState(0, Qt.CheckState.PartiallyChecked)
            cur = cur.parent()

    def _handlePopupKeyPress(self, e) -> bool:
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._closePopupAndReturnFocus()
            e.accept()
            return True
        return super()._handlePopupKeyPress(e)

    def _onItemChanged(self, item: QTreeWidgetItem, column: int):
        if self._syncing or column != 0:
            return
        if item is None or not _is_qt_valid(item) or item.treeWidget() is not self.treeWidget:
            return
        self._syncing = True
        try:
            if self._cascadeCheck:
                state = item.checkState(0)
                if state != Qt.CheckState.PartiallyChecked:
                    self._setDescendantsState(item, state)
                self._updateAncestors(item.parent())
        finally:
            self._syncing = False
        self._refreshDisplayText()
        self._emitSelectionChanged()

    def _emitSelectionChanged(self):
        self.checkedItemsChanged.emit(self.checkedItems())
        self.selectionChanged.emit()

    def _refreshDisplayText(self):
        texts = self.checkedTexts()
        if texts:
            self.setProperty("isPlaceholderText", False)
            self.setText(", ".join(texts))
        else:
            self.setProperty("isPlaceholderText", True)
            self.setText(self._placeholderText)
        self.update()
