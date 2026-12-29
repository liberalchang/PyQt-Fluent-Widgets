# coding:utf-8
"""ComboBox variant controls.

Provides:
- ``TransparentComboBox``: transparent background combo box following Fluent theme.
- ``FontComboBox``: system font selector with live font-family preview in button & menu.
- ``MultiSelectionComboBox``: multi-select combo box with checkboxes and add/remove API.
- ``TreeComboBox``: single-select dropdown backed by a real hierarchical ``TreeWidget``.
- ``MultiSelectionTreeComboBox``: multi-select hierarchical ``TreeWidget`` dropdown.
"""
from typing import Iterable, List, Optional, Sequence, Set, Union

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QPushButton, QTreeWidgetItem, QWidget

from ...common.animation import TranslateYAnimation
from ...common.font import getFont
from ...common.icon import FluentIconBase
from ...common.material_surface import subscribe_material_surface
from ...common.style_sheet import styleSheetManager
from .acrylic_label import _is_qt_valid
from .combo_box import ComboBox, ComboBoxMenu, ComboItem
from ._inputs_combos.common import (
    apply_combo_density,
    combo_density_metrics,
    find_tree_item_by_path,
    is_zh_locale,
    open_combo_popup_with_focus,
    refresh_combo_a11y,
    refresh_multi_combo_a11y,
    set_auto_accessible_name,
    set_auto_font,
    set_tree_descendants_state,
    tree_item_path,
    update_tree_ancestors,
)
from ._inputs_combos.multi_select import _MultiSelectBehaviorMixin
from ._inputs_combos.painting import paint_combo_event
from ._inputs_combos.popups import (
    _FontMenuItemDelegate,
    _MultiSelectMenu,
    _SingleSelectMenuKeyFilter,
    _TreeComboBase,
)


class TransparentComboBox(ComboBox):
    """Combo box with a transparent resting surface and subtle hover/pressed tint."""

    def __init__(self, parent: Optional[QWidget] = None):
        self._settingAutoFont = False
        self._hasExplicitFont = False
        super().__init__(parent=parent)
        self._hasExplicitFont = False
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
        apply_combo_density(self)

    def _refreshAccessibleTexts(self):
        refresh_combo_a11y(
            self,
            "透明下拉框",
            "按空格或下方向键展开选项，使用上下方向键切换，回车确认",
            "Transparent combo box",
            "Press Space or Down Arrow to open options, Up/Down to navigate, Enter to select",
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
        set_auto_accessible_name(
            menu.view, "下拉选项列表" if is_zh_locale(self) else "Dropdown options"
        )
        return menu

    def _openPopupWithFocus(self):
        open_combo_popup_with_focus(self)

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
        paint_combo_event(self, e, transparent=True)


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
        apply_combo_density(self, apply_font_callback=self._applyButtonFont)

    def _refreshAccessibleTexts(self):
        refresh_combo_a11y(
            self,
            "字体下拉框",
            "选择字体系列，按空格或下方向键展开列表",
            "Font combo box",
            "Select a font family. Press Space or Down Arrow to open list",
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
        names = sorted(set(QFontDatabase.families()), key=lambda s: s.lower()) if families is None else list(families)
        for name in names:
            self.addItem(name, userData=name)
        if prev and self.findText(prev) >= 0:
            self.setCurrentText(prev)
        elif self.count() > 0:
            self.setCurrentIndex(0)

    def isPreviewInButton(self) -> bool:
        return self._previewInButton

    def setPreviewInButton(self, enabled: bool):
        self._previewInButton = bool(enabled)
        self._applyButtonFont()
        self.update()

    def currentFont(self) -> QFont:
        _ctrl_h, font_px, _pad_x, _radius = combo_density_metrics(self)
        font = getFont(font_px)
        family = self.currentText()
        if family:
            font.setFamily(family)
        return font

    def setCurrentFont(self, font: Union[QFont, str]):
        family = font.family() if isinstance(font, QFont) else str(font)
        idx = self.findText(family)
        if idx >= 0:
            self.setCurrentIndex(idx)
            self._applyButtonFont()

    def _applyButtonFont(self):
        if self._hasExplicitFont:
            return
        family = self.currentText()
        _ctrl_h, font_px, _pad_x, _radius = combo_density_metrics(self)
        font = getFont(font_px)
        if self._previewInButton and family:
            font.setFamily(family)
        set_auto_font(self, font)

    def _onFamilyChanged(self, family: str):
        self._applyButtonFont()
        if family:
            self.currentFontChanged.emit(self.currentFont())

    def _createComboMenu(self):
        menu = ComboBoxMenu(self)
        menu.view.setItemDelegate(_FontMenuItemDelegate())
        menu.view.installEventFilter(_SingleSelectMenuKeyFilter(self, menu))
        set_auto_accessible_name(
            menu.view, "字体列表" if is_zh_locale(self) else "Font list"
        )
        return menu

    def _openPopupWithFocus(self):
        open_combo_popup_with_focus(self)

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
        paint_combo_event(self, e, transparent=False)


class MultiSelectionComboBox(_MultiSelectBehaviorMixin, QPushButton):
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
        apply_combo_density(self)

    def _refreshAccessibleTexts(self):
        refresh_multi_combo_a11y(self, len(self._selectedIndices), self._placeholderText)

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

    def paintEvent(self, e):
        paint_combo_event(self, e, transparent=False)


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
        self._showFullPath = bool(show)
        self._refreshDisplayText()

    def showFullPath(self) -> bool:
        return self._showFullPath

    def _validCurrentItem(self) -> Optional[QTreeWidgetItem]:
        item = self._currentItem
        if item is None or not _is_qt_valid(item) or item.treeWidget() is not self.treeWidget:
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
        item = super().addChildItem(parent, text, userData=userData, icon=icon)
        if self._leafOnly and parent is self._validCurrentItem():
            self.setCurrentItem(None)
        return item

    def setLeafOnly(self, leaf_only: bool):
        self._leafOnly = bool(leaf_only)
        if self._leafOnly:
            cur = self._validCurrentItem()
            if cur is not None and cur.childCount() > 0:
                self.setCurrentItem(None)

    def isLeafOnly(self) -> bool:
        return self._leafOnly

    def currentItem(self) -> Optional[QTreeWidgetItem]:
        return self._validCurrentItem()

    def currentText(self) -> str:
        cur = self._validCurrentItem()
        return cur.text(0) if cur is not None else ""

    def currentPath(self) -> str:
        cur = self._validCurrentItem()
        return tree_item_path(cur, self._pathSeparator) if cur is not None else ""

    def currentData(self):
        cur = self._validCurrentItem()
        return cur.data(0, Qt.ItemDataRole.UserRole) if cur is not None else None

    def setCurrentItem(self, item: Optional[QTreeWidgetItem]):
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
        if not path or (isinstance(path, str) and not path.strip()):
            self.setCurrentItem(None)
            return
        target = find_tree_item_by_path(self.treeWidget, path, self._pathSeparator)
        if target is not None:
            self.setCurrentItem(target)

    def clear(self):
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
        self._cascadeCheck = bool(enabled)

    def isCascadeCheck(self) -> bool:
        return self._cascadeCheck

    def setLeafOnlyResult(self, leaf_only: bool):
        self._leafOnlyResult = bool(leaf_only)
        self._refreshDisplayText()

    def isLeafOnlyResult(self) -> bool:
        return self._leafOnlyResult

    def addTopLevelItem(
        self,
        text: str,
        userData=None,
        icon: Union[str, QIcon, FluentIconBase] = None,
        checked: bool = False,
    ) -> QTreeWidgetItem:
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
        before = self.checkedItems()
        self._syncing = True
        try:
            item = super().addChildItem(parent, text, userData=userData, icon=icon)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            if self._cascadeCheck:
                update_tree_ancestors(parent)
        finally:
            self._syncing = False
        self._refreshDisplayText()
        if self.checkedItems() != before:
            self._emitSelectionChanged()
        return item

    def checkedItems(self) -> List[QTreeWidgetItem]:
        result: List[QTreeWidgetItem] = []
        for item in self.iterItems():
            if item.checkState(0) == Qt.CheckState.Checked:
                if self._leafOnlyResult and item.childCount() > 0:
                    continue
                result.append(item)
        return result

    def checkedTexts(self) -> List[str]:
        return [item.text(0) for item in self.checkedItems()]

    def checkedPaths(self) -> List[str]:
        return [tree_item_path(item, self._pathSeparator) for item in self.checkedItems()]

    def checkedData(self) -> List:
        return [item.data(0, Qt.ItemDataRole.UserRole) for item in self.checkedItems()]

    def setItemChecked(self, item: QTreeWidgetItem, checked: bool):
        if item is None or not _is_qt_valid(item) or item.treeWidget() is not self.treeWidget:
            return
        if checked and not (item.flags() & Qt.ItemFlag.ItemIsEnabled):
            return
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        if item.checkState(0) != state:
            item.setCheckState(0, state)

    def clearSelection(self):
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
        had_checked = bool(self.checkedItems())
        super().clear()
        if had_checked:
            self._emitSelectionChanged()

    def _setDescendantsState(self, parent: QTreeWidgetItem, state: Qt.CheckState):
        set_tree_descendants_state(parent, state)

    def _updateAncestors(self, item: Optional[QTreeWidgetItem]):
        update_tree_ancestors(item)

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
                    set_tree_descendants_state(item, state)
                update_tree_ancestors(item.parent())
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
