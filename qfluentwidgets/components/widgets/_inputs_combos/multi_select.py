# coding:utf-8
"""Pure-Python item, selection, and popup management mixin for ``MultiSelectionComboBox``."""

from typing import Iterable, List, Set, Union

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QListWidgetItem

from ....common.icon import FluentIconBase
from ..acrylic_label import _is_qt_valid
from ..combo_box import ComboBoxMenu, ComboItem
from ..menu import MenuAnimationType
from .common import (
    connect_menu_cleanup,
    is_zh_locale,
    set_auto_accessible_name,
)
from .popups import _MultiSelectMenu


class _MultiSelectBehaviorMixin:
    """Item list management, selection API, and popup lifecycle for ``MultiSelectionComboBox``."""

    def addItem(self, text: str, icon: Union[str, QIcon, FluentIconBase] = None, userData=None, checked: bool = False):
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
        if not 0 <= index < len(self.items):
            return
        self.items.pop(index)
        was_selected = index in self._selectedIndices
        self._selectedIndices = {(i - 1 if i > index else i) for i in self._selectedIndices if i != index}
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
        had_selection = bool(self._selectedIndices)
        self.items.clear()
        self._selectedIndices.clear()
        self._closePopupMenu()
        self._updateDisplayText()
        if had_selection:
            self._emitSelectionChanged()

    def count(self) -> int:
        return len(self.items)

    def itemText(self, index: int) -> str:
        return self.items[index].text if 0 <= index < len(self.items) else ""

    def itemData(self, index: int):
        return self.items[index].userData if 0 <= index < len(self.items) else None

    def setItemEnabled(self, index: int, enabled: bool):
        if 0 <= index < len(self.items):
            self.items[index].isEnabled = bool(enabled)
            self._syncMenuItemEnabled(index)

    def findText(self, text: str) -> int:
        for i, item in enumerate(self.items):
            if item.text == text:
                return i
        return -1

    def findData(self, data) -> int:
        for i, item in enumerate(self.items):
            if item.userData == data:
                return i
        return -1

    def setPlaceholderText(self, text: str):
        self._placeholderText = "" if text is None else str(text)
        self._updateDisplayText()

    def placeholderText(self) -> str:
        return self._placeholderText

    def setSeparator(self, separator: str):
        self._separator = separator
        self._updateDisplayText()

    def separator(self) -> str:
        return self._separator

    def setMaxSelection(self, count: int):
        self._maxSelection = int(count)
        if self._maxSelection >= 0 and len(self._selectedIndices) > self._maxSelection:
            self._selectedIndices = set(sorted(self._selectedIndices)[: self._maxSelection])
            self._syncAllMenuCheckStates()
            self._updateDisplayText()
            self._emitSelectionChanged()

    def maxSelection(self) -> int:
        return self._maxSelection

    def setMaxVisibleItems(self, num: int):
        self._maxVisibleItems = int(num)
        self._refreshPopupMenuGeometry()

    def maxVisibleItems(self) -> int:
        return self._maxVisibleItems

    def isIndexSelected(self, index: int) -> bool:
        return index in self._selectedIndices

    def setIndexSelected(self, index: int, selected: bool):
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
        return sorted(self._selectedIndices)

    def selectedTexts(self) -> List[str]:
        return [self.items[i].text for i in sorted(self._selectedIndices)]

    def selectedItems(self) -> List[str]:
        return self.selectedTexts()

    def selectedData(self) -> List:
        return [self.items[i].userData for i in sorted(self._selectedIndices)]

    def _applySelectedIndices(self, new_indices: Set[int]):
        if new_indices == self._selectedIndices:
            return
        self._selectedIndices = new_indices
        self._syncAllMenuCheckStates()
        self._updateDisplayText()
        self._emitSelectionChanged()

    def setSelectedTexts(self, texts: Iterable[str]):
        target = set(texts)
        new_indices: Set[int] = set()
        for i, item in enumerate(self.items):
            if item.text in target and item.isEnabled:
                if self._maxSelection >= 0 and len(new_indices) >= self._maxSelection:
                    break
                new_indices.add(i)
        self._applySelectedIndices(new_indices)

    def setSelectedData(self, values: Iterable):
        target = list(values)
        new_indices: Set[int] = set()
        for i, item in enumerate(self.items):
            if item.userData in target and item.isEnabled:
                if self._maxSelection >= 0 and len(new_indices) >= self._maxSelection:
                    break
                new_indices.add(i)
        self._applySelectedIndices(new_indices)

    def selectAll(self):
        new_indices: Set[int] = set()
        for i, item in enumerate(self.items):
            if not item.isEnabled:
                continue
            if self._maxSelection >= 0 and len(new_indices) >= self._maxSelection:
                break
            new_indices.add(i)
        self._applySelectedIndices(new_indices)

    def clearSelection(self):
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
        set_auto_accessible_name(
            view, "多选选项列表" if is_zh_locale(self) else "Multi-selection options"
        )
        connect_menu_cleanup(self, menu)
        self._dropMenu = menu

        view.adjustSize()
        menu.adjustSize()
        x = -menu.width() // 2 + menu.layout().contentsMargins().left() + self.width() // 2
        pd = self.mapToGlobal(QPoint(x, self.height()))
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
        if self.isEnabled() and e.key() in (
            Qt.Key.Key_Space,
            Qt.Key.Key_Down,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
        ):
            self.showPopup()
            e.accept()
            return
        super().keyPressEvent(e)
