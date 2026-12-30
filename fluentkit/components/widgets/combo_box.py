# coding:utf-8
import sys
from typing import Union, Iterable, Optional
import weakref

from PySide6.QtCore import Qt, Signal, QRectF, QPoint, QEvent, QObject
from PySide6.QtGui import QPainter, QAction, QCursor, QIcon, QPen
from PySide6.QtWidgets import QPushButton, QApplication, QWidget

from .acrylic_label import _is_qt_valid
from .menu import RoundMenu, MenuAnimationType, IndicatorMenuItemDelegate
from .line_edit import LineEdit, LineEditButton
from ...common.animation import TranslateYAnimation
from ...common.icon import FluentIconBase, isDarkTheme
from ...common.icon import FluentIcon as FIF
from ...common.font import setFont
from ...common.material_surface import (
    SurfaceRole,
    control_state_spec,
    has_user_custom_qss,
    is_high_contrast,
    paint_focus_ring,
    subscribe_material_surface,
)
from ...common.style_sheet import FluentStyleSheet


class ComboItem:
    """ Combo box item """

    def __init__(self, text: str, icon: Union[str, QIcon, FluentIconBase] = None, userData=None, isEnabled=True):
        """ add item

        Parameters
        ----------
        text: str
            the text of item

        icon: str | QIcon | FluentIconBase
            the icon of item

        userData: Any
            user data

        isEnabled: bool
            whether to enable the item
        """
        self.text = text
        self.userData = userData
        self.icon = icon
        self.isEnabled = isEnabled

    @property
    def icon(self):
        if isinstance(self._icon, QIcon):
            return self._icon

        return self._icon.icon()

    @icon.setter
    def icon(self, ico: Union[str, QIcon, FluentIconBase]):
        if ico:
            self._icon = QIcon(ico) if isinstance(ico, str) else ico
        else:
            self._icon = QIcon()


class _ComboBoxMenuKeyFilter(QObject):
    """ Keyboard activation and escape filter for ComboBoxBase popup menus """

    def __init__(self, combo, menu, activate_list_item):
        super().__init__(menu)
        self._combo_ref = weakref.ref(combo)
        self._menu_ref = weakref.ref(menu)
        self._activate_list_item = activate_list_item

    def eventFilter(self, obj, e: QEvent):
        if e.type() == QEvent.Type.KeyPress:
            menu = self._menu_ref()
            combo = self._combo_ref()
            if menu is None or not _is_qt_valid(menu):
                return False
            key = e.key()
            if key == Qt.Key.Key_Escape:
                menu._hideMenu(False)
                if combo is not None and _is_qt_valid(combo):
                    combo.setFocus(Qt.FocusReason.PopupFocusReason)
                e.accept()
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
                current_item = menu.view.currentItem() if _is_qt_valid(menu.view) else None
                self._activate_list_item(current_item, restore_focus=True)
                e.accept()
                return True
        return super().eventFilter(obj, e)


class ComboBoxBase:
    """ Combo box base """
    activated = Signal(int)
    textActivated = Signal(str)

    def __init__(self, parent=None, **kwargs):
        pass

    def _setUpUi(self):
        self.isHover = False
        self.isPressed = False
        self.items = []     # type: List[ComboItem]
        self._currentIndex = -1
        self._maxVisibleItems = -1
        self.dropMenu = None
        self._dropMenuState = None
        self._placeholderText = ""

        FluentStyleSheet.COMBO_BOX.apply(self)
        self.installEventFilter(self)

    def addItem(self, text, icon: Union[str, QIcon, FluentIconBase] = None, userData=None):
        """ add item

        Parameters
        ----------
        text: str
            the text of item

        icon: str | QIcon | FluentIconBase
        """
        item = ComboItem(text, icon, userData)
        self.items.append(item)
        if len(self.items) == 1:
            self.setCurrentIndex(0)

    def addItems(self, texts: Iterable[str]):
        """ add items

        Parameters
        ----------
        text: Iterable[str]
            the text of item
        """
        for text in texts:
            self.addItem(text)

    def removeItem(self, index: int):
        """ Removes the item at the given index from the combobox.
        This will update the current index if the index is removed.
        """
        if not 0 <= index < len(self.items):
            return

        old_index = self.currentIndex()
        old_text = self.currentText()
        self._closeComboMenu()
        self.items.pop(index)

        if self.count() == 0:
            self.clear()
            if old_index >= 0:
                if old_text != self.currentText():
                    self.currentTextChanged.emit(self.currentText())
                self.currentIndexChanged.emit(-1)
            return

        if index < self.currentIndex():
            self.setCurrentIndex(self._currentIndex - 1)
        elif index == self.currentIndex():
            if index > 0:
                self.setCurrentIndex(self._currentIndex - 1)
            else:
                self.setText(self.itemText(0))
                self.currentTextChanged.emit(self.currentText())
                self.currentIndexChanged.emit(0)

    def currentIndex(self):
        return self._currentIndex

    def setCurrentIndex(self, index: int):
        """ set current index

        Parameters
        ----------
        index: int
            current index
        """
        if not 0 <= index < len(self.items) or index == self.currentIndex():
            return

        oldText = self.currentText()

        self._currentIndex = index
        self.setText(self.items[index].text)

        if oldText != self.currentText():
            self.currentTextChanged.emit(self.currentText())

        self.currentIndexChanged.emit(index)

    def setText(self, text: str):
        super().setText(text)
        self.adjustSize()

    def currentText(self):
        if not 0 <= self.currentIndex() < len(self.items):
            return ''

        return self.items[self.currentIndex()].text

    def currentData(self):
        if not 0 <= self.currentIndex() < len(self.items):
            return None

        return self.items[self.currentIndex()].userData

    def setCurrentText(self, text):
        """ set the current text displayed in combo box,
        text should be in the item list

        Parameters
        ----------
        text: str
            text displayed in combo box
        """
        if text == self.currentText():
            return

        index = self.findText(text)
        if index >= 0:
            self.setCurrentIndex(index)

    def setItemText(self, index: int, text: str):
        """ set the text of item

        Parameters
        ----------
        index: int
            the index of item

        text: str
            new text of item
        """
        if not 0 <= index < len(self.items):
            return

        self.items[index].text = text
        if self.currentIndex() == index:
            self.setText(text)
        self._syncOpenMenuAction(self.items[index], text=text)

    def itemData(self, index: int):
        """ Returns the data in the given index """
        if not 0 <= index < len(self.items):
            return None

        return self.items[index].userData

    def itemText(self, index: int):
        """ Returns the text in the given index """
        if not 0 <= index < len(self.items):
            return ''

        return self.items[index].text

    def itemIcon(self, index: int):
        """ Returns the icon in the given index """
        if not 0 <= index < len(self.items):
            return QIcon()

        return self.items[index].icon

    def setItemData(self, index: int, value):
        """ Sets the data role for the item on the given index """
        if 0 <= index < len(self.items):
            self.items[index].userData = value

    def setItemIcon(self, index: int, icon: Union[str, QIcon, FluentIconBase]):
        """ Sets the data role for the item on the given index """
        if 0 <= index < len(self.items):
            self.items[index].icon = icon

    def setItemEnabled(self, index: int, isEnabled: bool):
        """ Sets the enabled status of the item on the given index """
        if 0 <= index < len(self.items):
            self.items[index].isEnabled = isEnabled
            self._syncOpenMenuAction(self.items[index], isEnabled=isEnabled)

    def findData(self, data):
        """ Returns the index of the item containing the given data, otherwise returns -1 """
        for i, item in enumerate(self.items):
            if item.userData == data:
                return i

        return -1

    def findText(self, text: str):
        """ Returns the index of the item containing the given text; otherwise returns -1. """
        for i, item in enumerate(self.items):
            if item.text == text:
                return i

        return -1

    def clear(self):
        """ Clears the combobox, removing all items. """
        self._closeComboMenu()
        if self.currentIndex() >= 0:
            self.setText('')

        self.items.clear()
        self._currentIndex = -1

    def count(self):
        """ Returns the number of items in the combobox """
        return len(self.items)

    def insertItem(self, index: int, text: str, icon: Union[str, QIcon, FluentIconBase] = None, userData=None):
        """ Inserts item into the combobox at the given index. """
        self._closeComboMenu()
        item = ComboItem(text, icon, userData)
        self.items.insert(index, item)

        if index <= self.currentIndex():
            self.setCurrentIndex(self.currentIndex() + 1)

    def insertItems(self, index: int, texts: Iterable[str]):
        """ Inserts items into the combobox, starting at the index specified. """
        self._closeComboMenu()
        pos = index
        for text in texts:
            item = ComboItem(text)
            self.items.insert(pos, item)
            pos += 1

        if index <= self.currentIndex():
            self.setCurrentIndex(self.currentIndex() + pos - index)

    def setMaxVisibleItems(self, num: int):
        self._maxVisibleItems = num

    def maxVisibleItems(self):
        return self._maxVisibleItems

    def _syncOpenMenuAction(self, item: ComboItem, *, text: Optional[str] = None, isEnabled: Optional[bool] = None):
        state = getattr(self, "_dropMenuState", None)
        menu = self.dropMenu
        if not state or not state.get("active") or not menu or not _is_qt_valid(menu):
            return

        for act_ref, item_ref in state["action_bindings"].values():
            if item_ref() is item:
                action = act_ref()
                if action is not None and _is_qt_valid(action):
                    if text is not None:
                        action.setText(text)
                    if isEnabled is not None:
                        action.setEnabled(isEnabled)
                break

    def _closeComboMenu(self):
        state = getattr(self, "_dropMenuState", None)
        if state is not None:
            state["active"] = False
            self._dropMenuState = None

        if not self.dropMenu:
            return

        # drop menu could be deleted before this method
        if _is_qt_valid(self.dropMenu):
            try:
                self.dropMenu.close()
            except Exception:
                pass

        self.dropMenu = None

    def _onDropMenuClosed(self):
        if sys.platform != "win32":
            self.dropMenu = None
        else:
            pos = self.mapFromGlobal(QCursor.pos())
            if not self.rect().contains(pos):
                self.dropMenu = None

    def _createComboMenu(self):
        return ComboBoxMenu(self)

    def _showComboMenu(self):
        self._closeComboMenu()
        if not self.items:
            return

        menu = self._createComboMenu()
        action_bindings = {}
        state = {
            "active": True,
            "action_bindings": action_bindings,
        }
        self_ref = weakref.ref(self)
        menu_ref = weakref.ref(menu)

        def _activate_action(action, restore_focus: bool = False):
            combo = self_ref()
            menu_obj = menu_ref()
            if (
                combo is None
                or not _is_qt_valid(combo)
                or menu_obj is None
                or not _is_qt_valid(menu_obj)
            ):
                return False
            if not state["active"] or combo.dropMenu is not menu_obj:
                return False
            if (
                not isinstance(action, QAction)
                or not _is_qt_valid(action)
                or not action.isEnabled()
                or not action.isVisible()
            ):
                return False
            binding = action_bindings.get(id(action))
            if binding is None:
                return False
            act_ref, item_ref = binding
            if act_ref() is not action:
                return False
            item = item_ref()
            if item is None:
                return False
            index = next((idx for idx, it in enumerate(combo.items) if it is item), -1)
            if not 0 <= index < len(combo.items) or not combo.items[index].isEnabled:
                return False

            state["active"] = False
            if getattr(combo, "_dropMenuState", None) is state:
                combo._dropMenuState = None
            menu_obj._hideMenu(False)
            if restore_focus and _is_qt_valid(combo):
                combo.setFocus(Qt.FocusReason.PopupFocusReason)
            if _is_qt_valid(combo):
                combo._onItemClicked(index)
            return True

        def _activate_list_item(list_item, restore_focus: bool = False):
            if list_item is None:
                return False
            return _activate_action(list_item.data(Qt.UserRole), restore_focus=restore_focus)

        def _on_view_item_clicked(list_item):
            _activate_list_item(list_item, restore_focus=False)

        actions = []
        for item in self.items:
            action = QAction(item.icon, item.text)
            action.setEnabled(item.isEnabled)
            act_ref = weakref.ref(action)
            action_bindings[id(action)] = (act_ref, weakref.ref(item))

            def _make_triggered_slot(ref):
                def _on_triggered():
                    _activate_action(ref(), restore_focus=False)
                return _on_triggered

            action.triggered[()].connect(_make_triggered_slot(act_ref))
            actions.append(action)

        menu.addActions(actions)

        try:
            menu.view.itemClicked.disconnect(menu._onItemClicked)
        except (TypeError, RuntimeError):
            pass
        menu.view.itemClicked.connect(_on_view_item_clicked)
        menu.view.installEventFilter(_ComboBoxMenuKeyFilter(self, menu, _activate_list_item))

        if menu.view.width() < self.width():
            menu.view.setMinimumWidth(self.width())
            menu.adjustSize()

        menu.setMaxVisibleItems(self.maxVisibleItems())
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        def _on_menu_closed():
            state["active"] = False
            combo = self_ref()
            if combo is not None and _is_qt_valid(combo):
                if getattr(combo, "_dropMenuState", None) is state:
                    combo._dropMenuState = None
                combo._onDropMenuClosed()

        menu.closedSignal.connect(_on_menu_closed)

        def _on_menu_destroyed():
            state["active"] = False
            combo = self_ref()
            if combo is not None and _is_qt_valid(combo):
                if getattr(combo, "_dropMenuState", None) is state:
                    combo._dropMenuState = None
                    combo.dropMenu = None
                elif combo.dropMenu is not None and not _is_qt_valid(combo.dropMenu):
                    combo.dropMenu = None

        menu.destroyed[()].connect(_on_menu_destroyed)
        self._dropMenuState = state
        self.dropMenu = menu

        # set the selected item
        if self.currentIndex() >= 0 and self.items:
            menu.setDefaultAction(menu.actions()[self.currentIndex()])

        # determine the animation type by choosing the maximum height of view
        x = -menu.width()//2 + menu.layout().contentsMargins().left() + self.width()//2
        pd = self.mapToGlobal(QPoint(x, self.height()))
        hd = menu.view.heightForAnimation(pd, MenuAnimationType.DROP_DOWN)

        pu = self.mapToGlobal(QPoint(x, 0))
        hu = menu.view.heightForAnimation(pu, MenuAnimationType.PULL_UP)

        if hd >= hu:
            menu.view.adjustSize(pd, MenuAnimationType.DROP_DOWN)
            menu.exec(pd, aniType=MenuAnimationType.DROP_DOWN)
        else:
            menu.view.adjustSize(pu, MenuAnimationType.PULL_UP)
            menu.exec(pu, aniType=MenuAnimationType.PULL_UP)

    def _toggleComboMenu(self):
        if self.dropMenu is not None and not _is_qt_valid(self.dropMenu):
            self.dropMenu = None
            self._dropMenuState = None
        if self.dropMenu:
            self._closeComboMenu()
        else:
            self._showComboMenu()

    def _onItemClicked(self, index):
        if not isinstance(index, int) or isinstance(index, bool):
            return
        if not 0 <= index < len(self.items):
            return
        if not self.items[index].isEnabled:
            return

        if index != self.currentIndex():
            self.setCurrentIndex(index)

        self.activated.emit(index)
        self.textActivated.emit(self.currentText())


class ComboBox(QPushButton, ComboBoxBase):
    """ Combo box """

    currentIndexChanged = Signal(int)
    currentTextChanged = Signal(str)
    activated = Signal(int)
    textActivated = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self.arrowAni = TranslateYAnimation(self)
        self._setUpUi()
        setFont(self)
        subscribe_material_surface(self, self.update)

    def eventFilter(self, obj, e: QEvent):
        if obj is self:
            if e.type() == QEvent.MouseButtonPress:
                self.isPressed = True
            elif e.type() == QEvent.MouseButtonRelease:
                self.isPressed = False
            elif e.type() == QEvent.Enter:
                self.isHover = True
            elif e.type() == QEvent.Leave:
                self.isHover = False

        return super().eventFilter(obj, e)

    def setPlaceholderText(self, text: str):
        self._placeholderText = text

        if self.currentIndex() <= 0:
            self._updateTextState(True)
            self.setText(text)

    def setCurrentIndex(self, index: int):
        if index < 0:
            self._currentIndex = -1
            self.setPlaceholderText(self._placeholderText)
        elif 0 <= index < len(self.items):
            self._updateTextState(False)
            super().setCurrentIndex(index)

    def _updateTextState(self, isPlaceholder):
        if self.property("isPlaceholderText") == isPlaceholder:
            return

        self.setProperty("isPlaceholderText", isPlaceholder)
        self.setStyle(QApplication.style())

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        self._toggleComboMenu()

    def paintEvent(self, e):
        QPushButton.paintEvent(self, e)
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing)
        if self.isHover:
            painter.setOpacity(0.8)
        elif self.isPressed:
            painter.setOpacity(0.7)

        rect = QRectF(self.width()-22, self.height()/2-5+self.arrowAni.y, 10, 10)
        if isDarkTheme():
            FIF.ARROW_DOWN.render(painter, rect)
        else:
            FIF.ARROW_DOWN.render(painter, rect, fill="#646464")

        if is_high_contrast(self) and not has_user_custom_qss(self):
            spec = control_state_spec(
                self,
                SurfaceRole.INPUT,
                hovered=self.isHover,
                pressed=self.isPressed,
                focused=self.hasFocus(),
                disabled=not self.isEnabled(),
            )
            painter.setOpacity(1.0)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(spec.border, spec.borderWidth))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0), 5.0, 5.0)

        if self.hasFocus():
            painter.setOpacity(1.0)
            paint_focus_ring(painter, self, 5.0)


class EditableComboBox(LineEdit, ComboBoxBase):
    """ Editable combo box """

    currentIndexChanged = Signal(int)
    currentTextChanged = Signal(str)
    activated = Signal(int)
    textActivated = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self._setUpUi()

        self.dropButton = LineEditButton(FIF.ARROW_DOWN, self)

        self.setTextMargins(0, 0, 29, 0)
        self.dropButton.setFixedSize(30, 25)
        self.hBoxLayout.addWidget(self.dropButton, 0, Qt.AlignRight)

        self.dropButton.clicked.connect(self._toggleComboMenu)
        self.textChanged.connect(self._onComboTextChanged)
        self.returnPressed.connect(self._onReturnPressed)

        FluentStyleSheet.LINE_EDIT.apply(self)

        self.clearButton.clicked.disconnect()
        self.clearButton.clicked.connect(self._onClearButtonClicked)

    def setCompleterMenu(self, menu):
        super().setCompleterMenu(menu)
        menu.activated.connect(self.__onActivated)

    def __onActivated(self, text):
        index = self.findText(text)
        if index >= 0:
            self.setCurrentIndex(index)

    def currentText(self):
        return self.text()

    def setCurrentIndex(self, index: int):
        if index >= self.count() or index == self.currentIndex():
            return

        if index < 0:
            self._currentIndex = -1
            self.setText("")
            self.setPlaceholderText(self._placeholderText)
        else:
            self._currentIndex = index
            self.setText(self.items[index].text)

    def clear(self):
        ComboBoxBase.clear(self)

    def setPlaceholderText(self, text: str):
        self._placeholderText = text
        super().setPlaceholderText(text)

    def _onReturnPressed(self):
        if not self.text():
            return

        index = self.findText(self.text())
        if index >= 0 and index != self.currentIndex():
            self._currentIndex = index
            self.currentIndexChanged.emit(index)
        elif index == -1:
            self.addItem(self.text())
            self.setCurrentIndex(self.count() - 1)

    def eventFilter(self, obj, e: QEvent):
        if obj is self:
            if e.type() == QEvent.MouseButtonPress:
                self.isPressed = True
            elif e.type() == QEvent.MouseButtonRelease:
                self.isPressed = False
            elif e.type() == QEvent.Enter:
                self.isHover = True
            elif e.type() == QEvent.Leave:
                self.isHover = False

        return super().eventFilter(obj, e)

    def _onComboTextChanged(self, text: str):
        self._currentIndex = -1
        self.currentTextChanged.emit(text)

        for i, item in enumerate(self.items):
            if item.text == text:
                self._currentIndex = i
                self.currentIndexChanged.emit(i)
                return

    def _onDropMenuClosed(self):
        self.dropMenu = None

    def _onClearButtonClicked(self):
        LineEdit.clear(self)
        self._currentIndex = -1


class ComboBoxMenu(RoundMenu):
    """ Combo box menu """

    def __init__(self, parent=None):
        super().__init__(title="", parent=parent)

        self.view.setViewportMargins(0, 2, 0, 6)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.view.setItemDelegate(IndicatorMenuItemDelegate())
        self.view.setObjectName('comboListWidget')

        self.setItemHeight(33)

    def exec(self, pos, ani=True, aniType=MenuAnimationType.DROP_DOWN):
        self.view.adjustSize(pos, aniType)
        self.adjustSize()
        return super().exec(pos, ani, aniType)