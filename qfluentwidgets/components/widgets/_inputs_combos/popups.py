# coding:utf-8
"""Private popup menu, delegate, key filter, and tree combo base classes."""

import weakref
from typing import List, Optional, Union

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QFont, QIcon, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QListWidgetItem,
    QPushButton,
    QStyleOptionViewItem,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ....common.animation import TranslateYAnimation
from ....common.font import setFont
from ....common.icon import FluentIconBase
from ....common.material_surface import subscribe_material_surface
from ..acrylic_label import _is_qt_valid
from ..combo_box import ComboBox, ComboBoxMenu
from ..menu import IndicatorMenuItemDelegate
from ..tree_view import TreeWidget
from .common import compute_popup_geometry
from .painting import paint_combo_event, paint_tree_popup_frame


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
        if row < 0 or not (item.flags() & Qt.ItemFlag.ItemIsEnabled):
            return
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
        paint_tree_popup_frame(self)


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
        return self.treeWidget

    def setPlaceholderText(self, text: str):
        self._placeholderText = "" if text is None else str(text)
        self._refreshDisplayText()

    def placeholderText(self) -> str:
        return self._placeholderText

    def setPathSeparator(self, separator: str):
        self._pathSeparator = str(separator)
        self._refreshDisplayText()

    def pathSeparator(self) -> str:
        return self._pathSeparator

    def setPopupMaxHeight(self, height: int):
        self._popupMaxHeight = max(80, int(height))

    def popupMaxHeight(self) -> int:
        return self._popupMaxHeight

    def addTopLevelItem(self, text: str, userData=None, icon: Union[str, QIcon, FluentIconBase] = None) -> QTreeWidgetItem:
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
        item = QTreeWidgetItem(parent, [str(text)])
        item.setData(0, Qt.ItemDataRole.UserRole, userData)
        if icon is not None:
            item.setIcon(0, icon.icon() if isinstance(icon, FluentIconBase) else QIcon(icon))
        return item

    def iterItems(self) -> List[QTreeWidgetItem]:
        result: List[QTreeWidgetItem] = []

        def _walk(node: QTreeWidgetItem):
            result.append(node)
            for i in range(node.childCount()):
                _walk(node.child(i))

        for i in range(self.treeWidget.topLevelItemCount()):
            _walk(self.treeWidget.topLevelItem(i))
        return result

    def clear(self):
        self.treeWidget.clear()
        self._refreshDisplayText()

    def _refreshDisplayText(self):
        pass

    def _estimatePopupHeight(self) -> int:
        return max(96, min(self._popupMaxHeight, len(self.iterItems()) * 30 + 16))

    def _computePopupGeometry(self, preferred_width: int, preferred_height: int):
        return compute_popup_geometry(self, preferred_width, preferred_height)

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
        self._popup.hide()

    def isPopupVisible(self) -> bool:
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

    def paintEvent(self, e):
        paint_combo_event(self, e, transparent=False)
