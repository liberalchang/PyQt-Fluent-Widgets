# coding:utf-8
import sys
import weakref
from typing import Any, Iterable, Optional, Union

from PySide6.QtCore import (
    Qt, Signal, QRectF, QPoint, QEvent,
    QModelIndex, QPersistentModelIndex, QAbstractItemModel,
)
from PySide6.QtGui import QPainter, QCursor, QIcon, QStandardItemModel, QStandardItem, QAction
from PySide6.QtWidgets import QPushButton, QApplication, QWidget

from .acrylic_label import _is_qt_valid
from .menu import MenuAnimationType
from .line_edit import LineEdit, LineEditButton
from .combo_box import ComboBoxMenu
from ...common.animation import TranslateYAnimation
from ...common.icon import FluentIconBase, isDarkTheme
from ...common.icon import FluentIcon as FIF
from ...common.font import setFont
from ...common.style_sheet import FluentStyleSheet


def _normalize_icon(icon) -> QIcon:
    if isinstance(icon, QIcon):
        return icon
    if isinstance(icon, FluentIconBase):
        return icon.icon()
    if isinstance(icon, str) and icon:
        return QIcon(icon)
    return QIcon()


class ModelComboBoxBase:
    """ Abstract combo box build in data model """

    currentIndexChanged = Signal(int)
    currentTextChanged = Signal(str)
    activated = Signal(int)
    textActivated = Signal(str)

    def __init__(self, parent=None, **kwargs):
        pass

    def _setUpUi(self):
        self.isHover = False
        self.isPressed = False
        self._currentIndex = -1
        self._currentText = ""
        self._currentPersistentIndex = QPersistentModelIndex()
        self._maxVisibleItems = -1
        self.dropMenu = None
        self._placeholderText = ""
        self._model = None  # type: QAbstractItemModel

        self.setModel(QStandardItemModel(self))

        FluentStyleSheet.COMBO_BOX.apply(self)
        self.installEventFilter(self)

    def _disconnectModel(self, model):
        if model is None or not _is_qt_valid(model):
            return

        connections = (
            (model.rowsInserted, self._onModelRowInserted),
            (model.dataChanged, self._onModelDataChanged),
            (model.rowsRemoved, self._onRowsRemoved),
            (model.modelReset, self._onModelReset),
            (model.layoutChanged, self._onLayoutChanged),
        )
        for signal, slot in connections:
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def setModel(self, model: Optional[QAbstractItemModel]) -> None:
        if model is self._model:
            return

        old_model = self._model
        old_index = self._currentIndex
        old_text = self._currentText

        self._closeComboMenu()
        self._disconnectModel(old_model)

        self._model = model
        if model is not None and _is_qt_valid(model):
            model.rowsInserted.connect(self._onModelRowInserted)
            model.dataChanged.connect(self._onModelDataChanged)
            model.rowsRemoved.connect(self._onRowsRemoved)
            model.modelReset.connect(self._onModelReset)
            model.layoutChanged.connect(self._onLayoutChanged)

        if old_model is None:
            self._currentIndex = -1
            self._currentText = ""
            self._currentPersistentIndex = QPersistentModelIndex()
            return

        self._applySelection(-1, old_index=old_index, old_text=old_text)

    def model(self) -> QAbstractItemModel:
        return self._model

    def _updateCurrentPersistentIndex(self):
        if (
            self._model is not None
            and _is_qt_valid(self._model)
            and self._isValidIndex(self._currentIndex)
        ):
            self._currentPersistentIndex = QPersistentModelIndex(
                self._model.index(self._currentIndex, 0)
            )
        else:
            self._currentPersistentIndex = QPersistentModelIndex()

    def _applyDisplayText(self, text: str):
        self.setText(text)

    def _applyEmptyDisplay(self):
        self._applyDisplayText("")

    def _updateDisplayIcon(self):
        pass

    def _applySelection(
        self,
        index: int,
        old_index: int = None,
        old_text: str = None,
        emit_signals: bool = True,
        force_emit_index: bool = False,
    ):
        if old_index is None:
            old_index = self._currentIndex
        if old_text is None:
            old_text = self._currentText

        if not self._isValidIndex(index):
            self._currentIndex = -1
            self._currentText = ""
            self._currentPersistentIndex = QPersistentModelIndex()
            self._applyEmptyDisplay()
            if emit_signals:
                if old_text != "":
                    self.currentTextChanged.emit("")
                if old_index != -1 or force_emit_index:
                    self.currentIndexChanged.emit(-1)
            return

        new_text = self.itemText(index)
        self._currentIndex = index
        self._currentText = new_text
        self._updateCurrentPersistentIndex()
        self._applyDisplayText(new_text)
        self._updateDisplayIcon()

        if emit_signals:
            if new_text != old_text:
                self.currentTextChanged.emit(new_text)
            if index != old_index or force_emit_index or new_text != old_text:
                self.currentIndexChanged.emit(index)

    def _handleRowsRemoved(self, first: int, last: int, old_index: int, old_text: str):
        self._closeComboMenu()
        count = self.count()
        if count == 0:
            self._applySelection(-1, old_index=old_index, old_text=old_text)
            return

        if old_index < 0:
            return

        if last < old_index:
            new_index = old_index - (last - first + 1)
            self._applySelection(new_index, old_index=old_index, old_text=old_text)
        elif first <= old_index <= last:
            new_index = min(first, count - 1)
            self._applySelection(
                new_index,
                old_index=old_index,
                old_text=old_text,
                force_emit_index=True,
            )
        else:
            self._updateCurrentPersistentIndex()

    def _onModelRowInserted(self, parentIndex: QModelIndex, first: int, last: int):
        if parentIndex.isValid():
            return

        self._closeComboMenu()
        if self._currentIndex >= 0 and first <= self._currentIndex:
            new_index = self._currentIndex + (last - first + 1)
            self._currentIndex = new_index
            self._updateCurrentPersistentIndex()
            self.currentIndexChanged.emit(new_index)

    def _onRowsRemoved(self, parentIndex: QModelIndex, first: int, last: int):
        if parentIndex.isValid():
            return

        self._handleRowsRemoved(first, last, self._currentIndex, self._currentText)

    def _onModelReset(self):
        self._closeComboMenu()
        old_index = self._currentIndex
        old_text = self._currentText
        if self.count() == 0:
            self._applySelection(-1, old_index=old_index, old_text=old_text)
        else:
            self._applySelection(0, old_index=old_index, old_text=old_text)

    def _onLayoutChanged(self):
        self._closeComboMenu()
        old_index = self._currentIndex
        old_text = self._currentText
        count = self.count()
        if count == 0:
            self._applySelection(-1, old_index=old_index, old_text=old_text)
            return

        if old_index < 0:
            return

        pidx = self._currentPersistentIndex
        if (
            pidx.isValid()
            and pidx.model() is self._model
            and 0 <= pidx.row() < count
        ):
            new_index = pidx.row()
        else:
            new_index = min(max(0, old_index), count - 1)

        self._applySelection(new_index, old_index=old_index, old_text=old_text)

    def _onModelDataChanged(self, topLeft: QModelIndex, bottomRight: QModelIndex, roles=None):
        if self._model is None or not _is_qt_valid(self._model):
            return
        if topLeft.parent().isValid() or bottomRight.parent().isValid():
            return
        if not topLeft.isValid() or not bottomRight.isValid():
            return
        if topLeft.column() > 0 or bottomRight.column() < 0:
            return

        current = self._currentIndex
        if not (topLeft.row() <= current <= bottomRight.row()):
            return

        role_set = set(roles) if roles else set()
        all_roles = len(role_set) == 0

        text_changed = (
            all_roles
            or Qt.ItemDataRole.EditRole in role_set
            or Qt.ItemDataRole.DisplayRole in role_set
        )
        icon_changed = all_roles or Qt.ItemDataRole.DecorationRole in role_set

        if text_changed:
            old_text = self._currentText
            new_text = self.itemText(current)
            self._currentText = new_text
            self._applyDisplayText(new_text)
            if new_text != old_text:
                self.currentTextChanged.emit(new_text)

        if icon_changed:
            self._updateDisplayIcon()

    def eventFilter(self, obj, e: QEvent):
        if obj is self:
            if e.type() == QEvent.Type.MouseButtonPress:
                self.isPressed = True
            elif e.type() == QEvent.Type.MouseButtonRelease:
                self.isPressed = False
            elif e.type() == QEvent.Type.Enter:
                self.isHover = True
            elif e.type() == QEvent.Type.Leave:
                self.isHover = False

        return super().eventFilter(obj, e)

    def insertItem(self, index: int, text: str, userData=None, icon: Union[str, QIcon, FluentIconBase] = None):
        """ Inserts item into the combobox at the given index. """
        values = {Qt.ItemDataRole.EditRole: text}

        if icon is not None:
            qicon = _normalize_icon(icon)
            if not qicon.isNull():
                values[Qt.ItemDataRole.DecorationRole] = qicon

        if userData is not None:
            values[Qt.ItemDataRole.UserRole] = userData

        row = min(max(0, index), self.model().rowCount())
        modelIndex = self._insertItemFromValues(row, values)

        if modelIndex.isValid():
            self._closeComboMenu()
            if self._currentIndex >= 0 and row <= self._currentIndex:
                new_index = self._currentIndex + 1
                self._currentIndex = new_index
                self._updateCurrentPersistentIndex()
                self.currentIndexChanged.emit(new_index)

        return modelIndex

    def insertItems(self, index: int, texts: Iterable[str]):
        """ Inserts items into the combobox, starting at the index specified. """
        texts = list(texts)
        if not texts:
            return

        was_blocked = self.signalsBlocked()
        start_row = min(max(0, index), self.model().rowCount())
        row = start_row
        inserted = 0

        self.blockSignals(True)
        try:
            for text in texts:
                values = {Qt.ItemDataRole.EditRole: text}
                mi = self._insertItemFromValues(row, values)
                if mi.isValid():
                    row += 1
                    inserted += 1
        finally:
            self.blockSignals(was_blocked)

        if inserted > 0:
            self._closeComboMenu()
            if self._currentIndex >= 0 and start_row <= self._currentIndex:
                new_index = self._currentIndex + inserted
                self._currentIndex = new_index
                self._updateCurrentPersistentIndex()
                self.currentIndexChanged.emit(new_index)
            elif self._currentIndex >= 0:
                self._updateCurrentPersistentIndex()

    def _insertItemFromValues(self, row: int, values: dict) -> QModelIndex:
        ret = QModelIndex()
        model = self.model()
        was_model_blocked = model.signalsBlocked()
        model.blockSignals(True)
        try:
            row = min(max(0, row), model.rowCount())
            if isinstance(model, QStandardItemModel):
                item = QStandardItem()
                for role, value in values.items():
                    item.setData(value, role)

                model.insertRow(row, item)
                ret = item.index()
            elif model.insertRows(row, 1):
                ret = model.index(row, 0)
                if values:
                    model.setItemData(ret, values)
        finally:
            model.blockSignals(was_model_blocked)

        return ret

    def addItem(self, text: str, userData=None, icon: Union[str, QIcon, FluentIconBase] = None):
        """ add item

        Parameters
        ----------
        text: str
            the text of item

        userData: Any
            user data stored in UserRole

        icon: str | QIcon | FluentIconBase
        """
        self.insertItem(self.model().rowCount(), text, userData=userData, icon=icon)
        if self.count() == 1:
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
        if not self._isValidIndex(index):
            return

        old_index = self._currentIndex
        old_text = self._currentText
        self._closeComboMenu()

        model = self.model()
        was_model_blocked = model.signalsBlocked()
        model.blockSignals(True)
        try:
            removed = model.removeRow(index)
        finally:
            model.blockSignals(was_model_blocked)

        if removed:
            self._handleRowsRemoved(index, index, old_index, old_text)

    def currentIndex(self) -> int:
        return self._currentIndex

    def setCurrentIndex(self, index: int) -> None:
        """ set current index

        Parameters
        ----------
        index: int
            current index
        """
        if index < 0:
            if self._currentIndex == -1:
                return
            self._applySelection(-1)
            return

        if not self._isValidIndex(index) or index == self.currentIndex():
            return

        self._applySelection(index)

    def setText(self, text: str):
        super().setText(text)
        self.adjustSize()

    def currentText(self) -> str:
        return self.itemText(self.currentIndex())

    def currentData(self) -> Any:
        return self.itemData(self.currentIndex())

    def setCurrentText(self, text: str) -> None:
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
        if not self._isValidIndex(index):
            return

        self.setItemData(index, text, Qt.ItemDataRole.EditRole)
        if self.currentIndex() == index:
            new_text = self.itemText(index)
            if self._currentText != new_text:
                self._currentText = new_text
                self._applyDisplayText(new_text)
                self.currentTextChanged.emit(new_text)

    def itemData(self, index: int):
        """ Returns the data in the given index """
        if self._model is None or not _is_qt_valid(self._model) or not self._isValidIndex(index):
            return None
        return self.model().data(self.model().index(index, 0), Qt.ItemDataRole.UserRole)

    def itemText(self, index: int):
        """ Returns the text in the given index """
        if self._model is None or not _is_qt_valid(self._model) or not self._isValidIndex(index):
            return ""
        mi = self.model().index(index, 0)
        data = self.model().data(mi, Qt.ItemDataRole.EditRole)
        if data is None:
            data = self.model().data(mi, Qt.ItemDataRole.DisplayRole)
        return "" if data is None else str(data)

    def itemIcon(self, index: int) -> QIcon:
        """ Returns the icon in the given index """
        if self._model is None or not _is_qt_valid(self._model) or not self._isValidIndex(index):
            return QIcon()
        icon = self.model().data(self.model().index(index, 0), Qt.ItemDataRole.DecorationRole)
        return _normalize_icon(icon)

    def setItemData(self, index: int, value, role=Qt.ItemDataRole.UserRole):
        if self._isValidIndex(index):
            self.model().setData(self.model().index(index, 0), value, role)

    def setItemIcon(self, index: int, icon: Union[str, QIcon, FluentIconBase]):
        """ Sets the data role for the item on the given index """
        qicon = _normalize_icon(icon)
        self.setItemData(index, qicon, Qt.ItemDataRole.DecorationRole)

    def _isValidIndex(self, index: int):
        return 0 <= index < self.count()

    def findData(self, data: Any, role: Qt.ItemDataRole = Qt.ItemDataRole.UserRole, flags: Qt.MatchFlag = Qt.MatchFlag.MatchExactly) -> int:
        """ Returns the index of the item containing the given data for the given role; otherwise returns -1. """
        if self.count() == 0:
            return -1
        mi = self.model().index(0, 0)
        result = self.model().match(mi, role, data, -1, flags | Qt.MatchFlag.MatchRecursive)
        for i in result:
            return i.row()

        return -1

    def findText(self, text: str, flags: Qt.MatchFlag = Qt.MatchFlag.MatchExactly) -> int:
        """ Returns the index of the item containing the given text; otherwise returns -1. """
        return self.findData(text, Qt.ItemDataRole.EditRole, flags)

    def clear(self) -> None:
        """ Clears the combobox, removing all items. """
        self._closeComboMenu()
        old_index = self._currentIndex
        old_text = self._currentText

        model = self.model()
        if model is not None and _is_qt_valid(model):
            was_model_blocked = model.signalsBlocked()
            model.blockSignals(True)
            try:
                if isinstance(model, QStandardItemModel):
                    model.clear()
                elif hasattr(model, "clear") and callable(model.clear):
                    model.clear()
                elif model.rowCount() > 0:
                    model.removeRows(0, model.rowCount())
            finally:
                model.blockSignals(was_model_blocked)

        self._applySelection(-1, old_index=old_index, old_text=old_text, emit_signals=False)

    def count(self) -> int:
        """ Returns the number of items in the combobox """
        if self._model is None or not _is_qt_valid(self._model):
            return 0
        return self._model.rowCount()

    def setMaxVisibleItems(self, num: int):
        """ Set the maximum allowed size on screen of the combo box, measured in items, set to -1 indicates no restriction """
        self._maxVisibleItems = num

    def maxVisibleItems(self):
        """ Returns the maximum allowed size on screen of the combo box, measured in items """
        return self._maxVisibleItems

    def _closeComboMenu(self):
        if not self.dropMenu:
            return

        menu = self.dropMenu
        self.dropMenu = None
        # drop menu could be deleted before this method
        if _is_qt_valid(menu):
            try:
                menu.close()
            except Exception:
                pass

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
        if self.count() == 0:
            return

        self._closeComboMenu()
        menu = self._createComboMenu()
        self_ref = weakref.ref(self)
        menu_ref = weakref.ref(menu)
        model = self.model()

        actions = []
        for i in range(self.count()):
            pidx = QPersistentModelIndex(model.index(i, 0))
            action = QAction(self.itemIcon(i), self.itemText(i), menu)

            def _on_triggered(_checked=False, idx=pidx, sref=self_ref, mref=menu_ref):
                combo = sref()
                menu_obj = mref()
                if combo is None or menu_obj is None:
                    return
                if combo.dropMenu is not menu_obj:
                    return
                if not idx.isValid() or idx.model() is not combo.model():
                    return
                row = idx.row()
                if 0 <= row < combo.count():
                    combo._onItemClicked(row)

            action.triggered.connect(_on_triggered)
            actions.append(action)

        menu.addActions(actions)

        if menu.view.width() < self.width():
            menu.view.setMinimumWidth(self.width())
            menu.adjustSize()

        menu.setMaxVisibleItems(self.maxVisibleItems())
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.closedSignal.connect(self._onDropMenuClosed)

        def _on_menu_destroyed():
            combo = self_ref()
            if combo is None:
                return
            menu_obj = menu_ref()
            if combo.dropMenu is menu_obj:
                combo.dropMenu = None

        menu.destroyed[()].connect(_on_menu_destroyed)
        self.dropMenu = menu

        # set the selected item
        if 0 <= self.currentIndex() < len(menu.actions()):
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
        if self.dropMenu:
            self._closeComboMenu()
        else:
            self._showComboMenu()

    def _onItemClicked(self, index):
        if not self._isValidIndex(index):
            return

        if index != self.currentIndex():
            self.setCurrentIndex(index)

        self.activated.emit(index)
        self.textActivated.emit(self.currentText())


class ModelComboBox(QPushButton, ModelComboBoxBase):
    """ Combo box build in data model """

    currentIndexChanged = Signal(int)
    currentTextChanged = Signal(str)
    activated = Signal(int)
    textActivated = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self._isIconVisible = True
        self.arrowAni = TranslateYAnimation(self)
        self._setUpUi()
        setFont(self)

    def setIconVisible(self, isVisible: bool):
        if isVisible == self._isIconVisible or self.currentIndex() < 0:
            return

        self._isIconVisible = isVisible

        if isVisible:
            self._updateIcon()
        else:
            self.setIcon(QIcon())

    def isIconVisible(self):
        return self._isIconVisible

    def _updateIcon(self):
        if not self._isIconVisible:
            return

        icon = self.itemIcon(self.currentIndex())
        if isinstance(icon, QIcon) and not icon.isNull():
            self.setIcon(icon)
        else:
            self.setIcon(QIcon())

    def _applyDisplayText(self, text: str):
        self._updateTextState(False)
        self.setText(text)

    def _applyEmptyDisplay(self):
        self._updateTextState(True)
        self.setText(self._placeholderText)
        self._updateIcon()

    def _updateDisplayIcon(self):
        self._updateIcon()

    def setPlaceholderText(self, text: str):
        self._placeholderText = text

        if self.currentIndex() < 0:
            self._updateTextState(True)
            self.setText(text)

    def setCurrentIndex(self, index: int) -> None:
        if index < 0 and self._currentIndex == -1:
            self._applyEmptyDisplay()
            return
        super().setCurrentIndex(index)

    def clear(self) -> None:
        super().clear()
        self._applyEmptyDisplay()

    def setItemIcon(self, index, icon):
        qicon = _normalize_icon(icon)
        super().setItemIcon(index, qicon)
        if index == self.currentIndex() and self.isIconVisible():
            self.setIcon(qicon)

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


class EditableModelComboBox(LineEdit, ModelComboBoxBase):
    """ Editable combo box build in data model """

    currentIndexChanged = Signal(int)
    currentTextChanged = Signal(str)
    activated = Signal(int)
    textActivated = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self._syncingText = False
        self.dropButton = LineEditButton(FIF.ARROW_DOWN, self)
        self._setUpUi()

        self.setTextMargins(0, 0, 29, 0)
        self.dropButton.setFixedSize(30, 25)
        self.hBoxLayout.addWidget(self.dropButton, 0, Qt.AlignmentFlag.AlignRight)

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

    def currentText(self) -> str:
        return self.text()

    def _applyDisplayText(self, text: str):
        self._syncingText = True
        try:
            self.setText(text)
        finally:
            self._syncingText = False

    def _applyEmptyDisplay(self):
        self._applyDisplayText("")
        LineEdit.setPlaceholderText(self, self._placeholderText)

    def setCurrentIndex(self, index: int) -> None:
        if index < 0 and self._currentIndex == -1:
            self._applyEmptyDisplay()
            return
        ModelComboBoxBase.setCurrentIndex(self, index)

    def clear(self) -> None:
        ModelComboBoxBase.clear(self)

    def setPlaceholderText(self, text: str):
        self._placeholderText = text
        LineEdit.setPlaceholderText(self, text)

    def _onReturnPressed(self):
        if not self.text():
            return

        index = self.findText(self.text())
        if index >= 0 and index != self.currentIndex():
            self._currentIndex = index
            self._currentText = self.text()
            self._updateCurrentPersistentIndex()
            self.currentIndexChanged.emit(index)
        elif index == -1:
            self.addItem(self.text())
            self.setCurrentIndex(self.count() - 1)

    def _onComboTextChanged(self, text: str):
        if self._syncingText:
            return

        self._currentIndex = -1
        self._currentText = text
        self._currentPersistentIndex = QPersistentModelIndex()
        self.currentTextChanged.emit(text)

        index = self.findText(text)
        if index >= 0:
            self._currentIndex = index
            self._updateCurrentPersistentIndex()
            self.currentIndexChanged.emit(index)

    def _onDropMenuClosed(self):
        self.dropMenu = None

    def _onClearButtonClicked(self):
        self._syncingText = True
        try:
            LineEdit.clear(self)
        finally:
            self._syncingText = False

        old_index = self._currentIndex
        old_text = self._currentText
        self._currentIndex = -1
        self._currentText = ""
        self._currentPersistentIndex = QPersistentModelIndex()
        if old_text != "":
            self.currentTextChanged.emit("")
        if old_index != -1:
            self.currentIndexChanged.emit(-1)
