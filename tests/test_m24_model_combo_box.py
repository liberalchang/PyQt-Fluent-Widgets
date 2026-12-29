# coding:utf-8
"""M24.2 regression tests for ModelComboBoxBase, ModelComboBox, and EditableModelComboBox."""

from __future__ import annotations

import ast
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import (
    QAbstractListModel,
    QCoreApplication,
    QEvent,
    QModelIndex,
    Qt,
)
from PySide6.QtGui import QColor, QIcon, QPixmap, QStandardItem, QStandardItemModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from qfluentwidgets import EditableModelComboBox, ModelComboBox
from qfluentwidgets.common.icon import FluentIcon as FIF


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()


def _make_color_icon(color: str) -> QIcon:
    pix = QPixmap(16, 16)
    pix.fill(QColor(color))
    return QIcon(pix)


class _SpyDisplayRoleModel(QAbstractListModel):
    """Minimal list model tracking setData calls to detect re-entrant writes."""

    def __init__(self, items: list[tuple[str, object]], parent=None):
        super().__init__(parent)
        self._items = list(items)
        self.set_data_calls: list[tuple[int, object, int]] = []

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None
        text, user_data = self._items[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return text
        if role == Qt.ItemDataRole.UserRole:
            return user_data
        return None

    def setData(self, index: QModelIndex, value, role: int = Qt.ItemDataRole.EditRole) -> bool:
        self.set_data_calls.append((index.row(), value, int(role)))
        return False

    def set_text_external(self, row: int, text: str, roles=None) -> None:
        _, user_data = self._items[row]
        self._items[row] = (text, user_data)
        mi = self.index(row, 0)
        if roles is None:
            self.dataChanged.emit(mi, mi, [])
        else:
            self.dataChanged.emit(mi, mi, roles)


class _SpyStandardItemModel(QStandardItemModel):
    """StandardItemModel recording setData / setItemData calls."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.write_calls: list[tuple[str, int, object]] = []

    def setData(self, index: QModelIndex, value, role: int = Qt.ItemDataRole.EditRole) -> bool:
        self.write_calls.append(("setData", index.row(), int(role)))
        return super().setData(index, value, role)

    def setItemData(self, index: QModelIndex, roles: dict) -> bool:
        self.write_calls.append(("setItemData", index.row(), dict(roles)))
        return super().setItemData(index, roles)


class TestM24ModelComboBox(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def tearDown(self) -> None:
        _flush()

    # 1. addItem argument order & DecorationRole cleanliness
    def test_add_item_user_data_not_swapped_with_icon(self) -> None:
        combo = ModelComboBox()
        combo.addItem("device", userData=42)
        self.assertEqual(combo.count(), 1)
        self.assertEqual(combo.currentIndex(), 0)
        self.assertEqual(combo.currentText(), "device")
        self.assertEqual(combo.itemData(0), 42)
        self.assertEqual(combo.currentData(), 42)
        mi = combo.model().index(0, 0)
        self.assertIsNone(combo.model().data(mi, Qt.ItemDataRole.DecorationRole))
        self.assertTrue(combo.icon().isNull())

        # FluentIconBase and QIcon both work safely without AttributeError
        combo.addItem("settings", userData=99, icon=FIF.SETTING)
        self.assertEqual(combo.itemData(1), 99)
        self.assertFalse(combo.itemIcon(1).isNull())
        combo.setCurrentIndex(1)
        self.assertFalse(combo.icon().isNull())

        # Raw non-icon value placed externally in DecorationRole does not crash _updateIcon
        combo.model().setData(combo.model().index(0, 0), 12345, Qt.ItemDataRole.DecorationRole)
        combo.setCurrentIndex(0)
        self.assertTrue(combo.icon().isNull())

        # setItemIcon supports FluentIconBase, QIcon, and None
        combo.setItemIcon(0, FIF.HOME)
        self.assertFalse(combo.icon().isNull())
        combo.setItemIcon(0, None)
        self.assertTrue(combo.icon().isNull())

        # Null QIcon is not written to DecorationRole
        combo.addItem("no-icon", userData=7, icon=QIcon())
        self.assertIsNone(
            combo.model().data(combo.model().index(2, 0), Qt.ItemDataRole.DecorationRole)
        )
        combo.deleteLater()

    # 2. Falsy userData round-trip
    def test_insert_item_preserves_falsy_user_data(self) -> None:
        combo = ModelComboBox()
        combo.insertItem(0, "zero", userData=0)
        combo.insertItem(1, "false", userData=False)
        combo.insertItem(2, "empty", userData="")
        combo.insertItem(3, "empty_list", userData=[])
        combo.insertItem(4, "none", userData=None)

        self.assertEqual(combo.itemData(0), 0)
        self.assertIsNotNone(combo.itemData(0))
        self.assertIs(combo.itemData(1), False)
        self.assertEqual(combo.itemData(2), "")
        self.assertIsNotNone(combo.itemData(2))
        self.assertEqual(combo.itemData(3), [])
        self.assertIsNotNone(combo.itemData(3))
        self.assertIsNone(combo.itemData(4))

        # addItem also preserves falsy values
        combo.addItem("added_zero", userData=0)
        self.assertEqual(combo.itemData(5), 0)
        combo.setCurrentIndex(0)
        self.assertEqual(combo.currentData(), 0)
        combo.deleteLater()

    # 3. insertItems order & blockSignals preservation
    def test_insert_items_order_and_preserves_block_signals(self) -> None:
        combo = ModelComboBox()
        combo.addItem("item0", userData=100)
        combo.insertItems(1, ["a", "b", "c"])
        self.assertEqual(
            [combo.itemText(i) for i in range(combo.count())],
            ["item0", "a", "b", "c"],
        )
        self.assertEqual(combo.currentIndex(), 0)
        self.assertEqual(combo.currentText(), "item0")
        self.assertFalse(combo.signalsBlocked())

        # Caller already blocked signals: must remain blocked and still shift currentIndex
        idx_events = []
        combo.currentIndexChanged.connect(idx_events.append)
        combo.blockSignals(True)
        try:
            combo.insertItems(0, ["x", "y"])
            self.assertTrue(combo.signalsBlocked())
        finally:
            combo.blockSignals(False)

        self.assertEqual(
            [combo.itemText(i) for i in range(combo.count())],
            ["x", "y", "item0", "a", "b", "c"],
        )
        self.assertEqual(combo.currentIndex(), 2)
        self.assertEqual(combo.currentText(), "item0")
        self.assertEqual(combo.currentData(), 100)
        self.assertEqual(idx_events, [])
        combo.deleteLater()

    # 4. External model.removeRow cases (middle, first, last, all, before selected)
    def test_external_remove_rows_sync_and_signals(self) -> None:
        def _build():
            c = ModelComboBox()
            c.setPlaceholderText("Select...")
            m = QStandardItemModel(c)
            for label, val in (("A", 101), ("B", 102), ("C", 103)):
                it = QStandardItem(label)
                it.setData(val, Qt.ItemDataRole.UserRole)
                m.appendRow(it)
            c.setModel(m)
            return c, m

        # Remove selected middle row (index 1: "B") -> selects "C" at index 1
        combo, model = _build()
        combo.setCurrentIndex(1)
        idx_sig, txt_sig = [], []
        combo.currentIndexChanged.connect(idx_sig.append)
        combo.currentTextChanged.connect(txt_sig.append)
        model.removeRow(1)
        self.assertEqual(combo.currentIndex(), 1)
        self.assertEqual(combo.text(), "C")
        self.assertEqual(combo.currentText(), "C")
        self.assertEqual(combo.currentData(), 103)
        self.assertEqual(txt_sig, ["C"])
        self.assertEqual(idx_sig, [1])
        combo.deleteLater()

        # Remove selected first row (index 0: "A") -> selects "B" at index 0
        combo, model = _build()
        combo.setCurrentIndex(0)
        idx_sig, txt_sig = [], []
        combo.currentIndexChanged.connect(idx_sig.append)
        combo.currentTextChanged.connect(txt_sig.append)
        model.removeRow(0)
        self.assertEqual(combo.currentIndex(), 0)
        self.assertEqual(combo.text(), "B")
        self.assertEqual(combo.currentText(), "B")
        self.assertEqual(combo.currentData(), 102)
        self.assertEqual(txt_sig, ["B"])
        self.assertEqual(idx_sig, [0])
        combo.deleteLater()

        # Remove selected last row (index 2: "C") -> selects "B" at index 1
        combo, model = _build()
        combo.setCurrentIndex(2)
        idx_sig, txt_sig = [], []
        combo.currentIndexChanged.connect(idx_sig.append)
        combo.currentTextChanged.connect(txt_sig.append)
        model.removeRow(2)
        self.assertEqual(combo.currentIndex(), 1)
        self.assertEqual(combo.text(), "B")
        self.assertEqual(combo.currentText(), "B")
        self.assertEqual(combo.currentData(), 102)
        self.assertEqual(txt_sig, ["B"])
        self.assertEqual(idx_sig, [1])
        combo.deleteLater()

        # Remove row BEFORE selected row -> shifts index down, keeps logical item
        combo, model = _build()
        combo.setCurrentIndex(2)
        idx_sig, txt_sig = [], []
        combo.currentIndexChanged.connect(idx_sig.append)
        combo.currentTextChanged.connect(txt_sig.append)
        model.removeRow(0)
        self.assertEqual(combo.currentIndex(), 1)
        self.assertEqual(combo.text(), "C")
        self.assertEqual(combo.currentText(), "C")
        self.assertEqual(combo.currentData(), 103)
        self.assertEqual(txt_sig, [])
        self.assertEqual(idx_sig, [1])
        combo.deleteLater()

        # Remove all rows -> index -1, placeholder shown, signals emitted
        combo, model = _build()
        combo.setCurrentIndex(1)
        idx_sig, txt_sig = [], []
        combo.currentIndexChanged.connect(idx_sig.append)
        combo.currentTextChanged.connect(txt_sig.append)
        model.removeRows(0, 3)
        self.assertEqual(combo.count(), 0)
        self.assertEqual(combo.currentIndex(), -1)
        self.assertEqual(combo.text(), "Select...")
        self.assertEqual(combo.currentText(), "")
        self.assertIsNone(combo.currentData())
        self.assertEqual(txt_sig, [""])
        self.assertEqual(idx_sig, [-1])
        combo.deleteLater()

        # removeItem uses unified logic
        combo, _ = _build()
        combo.setCurrentIndex(1)
        idx_sig, txt_sig = [], []
        combo.currentIndexChanged.connect(idx_sig.append)
        combo.currentTextChanged.connect(txt_sig.append)
        combo.removeItem(1)
        self.assertEqual(combo.currentIndex(), 1)
        self.assertEqual(combo.text(), "C")
        self.assertEqual(combo.currentData(), 103)
        self.assertEqual(txt_sig, ["C"])
        self.assertEqual(idx_sig, [1])
        combo.deleteLater()

    # 5. modelReset, layoutChanged (sort), and setModel swap
    def test_model_reset_layout_changed_and_set_model_swap(self) -> None:
        combo = ModelComboBox()
        combo.setPlaceholderText("None")
        m1 = QStandardItemModel()
        for label, val in (("Cherry", 3), ("Apple", 1), ("Banana", 2)):
            it = QStandardItem(label)
            it.setData(val, Qt.ItemDataRole.UserRole)
            m1.appendRow(it)
        combo.setModel(m1)
        combo.setCurrentIndex(0)
        self.assertEqual(combo.currentText(), "Cherry")
        self.assertEqual(combo.currentData(), 3)

        # layoutChanged via sort keeps selected logical item ("Cherry", data=3)
        idx_sig, txt_sig = [], []
        combo.currentIndexChanged.connect(idx_sig.append)
        combo.currentTextChanged.connect(txt_sig.append)
        m1.sort(0)
        self.assertEqual(combo.currentIndex(), 2)
        self.assertEqual(combo.currentText(), "Cherry")
        self.assertEqual(combo.text(), "Cherry")
        self.assertEqual(combo.currentData(), 3)
        self.assertEqual(txt_sig, [])
        self.assertEqual(idx_sig, [2])

        # modelReset to non-empty resets to row 0 and syncs text/signals
        idx_sig.clear()
        txt_sig.clear()
        m1.clear()
        # QStandardItemModel.clear emits modelReset -> empty
        self.assertEqual(combo.currentIndex(), -1)
        self.assertEqual(combo.text(), "None")
        self.assertEqual(idx_sig, [-1])
        self.assertEqual(txt_sig, [""])

        # Custom reset with data populated
        class _ResettableListModel(QAbstractListModel):
            def __init__(self):
                super().__init__()
                self._rows = [("Old0", 1), ("Old1", 2)]

            def rowCount(self, parent=QModelIndex()):
                return 0 if parent.isValid() else len(self._rows)

            def data(self, index, role=Qt.ItemDataRole.DisplayRole):
                if not index.isValid():
                    return None
                t, d = self._rows[index.row()]
                if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
                    return t
                if role == Qt.ItemDataRole.UserRole:
                    return d
                return None

            def replace(self, rows):
                self.beginResetModel()
                self._rows = list(rows)
                self.endResetModel()

        rm = _ResettableListModel()
        combo.setModel(rm)
        combo.setCurrentIndex(1)
        self.assertEqual(combo.currentText(), "Old1")

        idx_sig.clear()
        txt_sig.clear()
        rm.replace([("New0", 10), ("New1", 20)])
        self.assertEqual(combo.currentIndex(), 0)
        self.assertEqual(combo.text(), "New0")
        self.assertEqual(combo.currentData(), 10)
        self.assertEqual(txt_sig, ["New0"])
        self.assertEqual(idx_sig, [0])

        # setModel swap clears stale text and disconnects old model
        m2 = QStandardItemModel()
        m2.appendRow(QStandardItem("Fresh"))
        idx_sig.clear()
        txt_sig.clear()
        combo.setModel(m2)
        self.assertEqual(combo.currentIndex(), -1)
        self.assertEqual(combo.text(), "None")
        self.assertEqual(txt_sig, [""])
        self.assertEqual(idx_sig, [-1])

        # Mutating old model emits nothing on combo
        idx_sig.clear()
        txt_sig.clear()
        rm.replace([("Ghost", 99)])
        self.assertEqual(idx_sig, [])
        self.assertEqual(txt_sig, [])
        self.assertEqual(combo.currentIndex(), -1)

        # Destroyed old model before setModel swap does not raise
        m3 = QStandardItemModel()
        m3.appendRow(QStandardItem("Temp"))
        combo.setModel(m3)
        combo.setCurrentIndex(0)
        m3.deleteLater()
        _flush()
        m4 = QStandardItemModel()
        m4.appendRow(QStandardItem("AfterDestroy"))
        combo.setModel(m4)
        self.assertEqual(combo.currentIndex(), -1)
        self.assertEqual(combo.text(), "None")
        combo.deleteLater()

    # 6. dataChanged with EditRole, DisplayRole, DecorationRole, and roles=[]
    def test_data_changed_roles_without_reentrant_writes(self) -> None:
        combo = ModelComboBox()
        model = _SpyStandardItemModel(combo)
        item = QStandardItem("Alpha")
        item.setData(1, Qt.ItemDataRole.UserRole)
        model.appendRow(item)
        combo.setModel(model)
        combo.setCurrentIndex(0)

        txt_sig = []
        combo.currentTextChanged.connect(txt_sig.append)
        model.write_calls.clear()

        # Direct EditRole emission
        item.setData("Beta", Qt.ItemDataRole.EditRole)
        model.write_calls.clear()
        combo._onModelDataChanged(model.index(0, 0), model.index(0, 0), [Qt.ItemDataRole.EditRole])
        self.assertEqual(model.write_calls, [])

        # Simulate external edit via model.setData(EditRole)
        txt_sig.clear()
        model.write_calls.clear()
        model.setData(model.index(0, 0), "Gamma", Qt.ItemDataRole.EditRole)
        self.assertEqual(combo.text(), "Gamma")
        self.assertEqual(txt_sig, ["Gamma"])
        # Exactly one setData call (ours above), zero re-entrant calls from slot
        self.assertEqual(len(model.write_calls), 1)

        # DecorationRole updates icon without writing back
        red_icon = _make_color_icon("#ff0000")
        txt_sig.clear()
        model.write_calls.clear()
        model.setData(model.index(0, 0), red_icon, Qt.ItemDataRole.DecorationRole)
        self.assertFalse(combo.icon().isNull())
        self.assertEqual(txt_sig, [])
        self.assertEqual(len(model.write_calls), 1)

        # roles=[] (all roles changed) with DisplayRole-only custom model
        dm = _SpyDisplayRoleModel([("One", 11), ("Two", 22)])
        combo.setModel(dm)
        combo.setCurrentIndex(0)
        self.assertEqual(combo.text(), "One")
        txt_sig.clear()
        dm.set_data_calls.clear()
        dm.set_text_external(0, "One-Updated", roles=[])
        self.assertEqual(combo.text(), "One-Updated")
        self.assertEqual(txt_sig, ["One-Updated"])
        self.assertEqual(dm.set_data_calls, [])

        # Explicit DisplayRole
        dm.set_text_external(0, "One-Display", roles=[Qt.ItemDataRole.DisplayRole])
        self.assertEqual(combo.text(), "One-Display")
        self.assertEqual(txt_sig[-1], "One-Display")
        self.assertEqual(dm.set_data_calls, [])
        combo.deleteLater()

    # 7. Menu click with duplicate labels, deleting row while open, bounds guard
    def test_menu_duplicate_labels_delete_while_open_and_bounds_guard(self) -> None:
        combo = ModelComboBox()
        combo.resize(180, 34)
        combo.move(100, 100)
        combo.addItem("Dup", userData="first")
        combo.addItem("Dup", userData="second")
        combo.addItem("Dup", userData="third")
        combo.show()
        _flush()

        activated_sig = []
        text_act_sig = []
        combo.activated.connect(activated_sig.append)
        combo.textActivated.connect(text_act_sig.append)

        try:
            # Open menu and trigger 2nd duplicate action directly
            combo._showComboMenu()
            _flush()
            menu = combo.dropMenu
            self.assertIsNotNone(menu)
            self.assertEqual(len(menu.actions()), 3)
            menu.actions()[1].trigger()
            _flush()
            self.assertEqual(combo.currentIndex(), 1)
            self.assertEqual(combo.currentData(), "second")
            self.assertEqual(activated_sig, [1])
            self.assertEqual(text_act_sig, ["Dup"])

            # Delete row while menu is open -> menu closed & stale action ignored
            combo._showComboMenu()
            _flush()
            stale_menu = combo.dropMenu
            self.assertIsNotNone(stale_menu)
            stale_action = stale_menu.actions()[2]

            activated_sig.clear()
            text_act_sig.clear()
            combo.model().removeRow(1)
            self.assertIsNone(combo.dropMenu)
            self.assertEqual(combo.count(), 2)
            self.assertEqual(combo.currentData(), "third")

            # Immediately firing stale action (before DeferredDelete) emits nothing and does not corrupt state
            if isValid(stale_action):
                stale_action.trigger()
            _flush()
            self.assertFalse(isValid(stale_menu))
            self.assertEqual(activated_sig, [])
            self.assertEqual(text_act_sig, [])
            self.assertEqual(combo.currentData(), "third")

            # Bounds guard on _onItemClicked
            combo._onItemClicked(-1)
            combo._onItemClicked(99)
            self.assertEqual(activated_sig, [])
            self.assertEqual(text_act_sig, [])
            self.assertEqual(combo.currentIndex(), 1)
        finally:
            combo._closeComboMenu()
            combo.hide()
            combo.deleteLater()
            _flush()

    # 8. EditableModelComboBox compatibility
    def test_editable_model_combo_box_compatibility(self) -> None:
        combo = EditableModelComboBox()
        combo.setPlaceholderText("Type or pick")
        combo.addItem("dev", userData=42)
        combo.addItem("zero", userData=0)
        combo.addItem("flag", userData=False)
        combo.addItem("empty", userData="")

        self.assertEqual(combo.itemData(0), 42)
        self.assertEqual(combo.itemData(1), 0)
        self.assertIs(combo.itemData(2), False)
        self.assertEqual(combo.itemData(3), "")
        self.assertIsNone(
            combo.model().data(combo.model().index(0, 0), Qt.ItemDataRole.DecorationRole)
        )

        # insertItems order + blockSignals preservation
        combo.insertItems(1, ["a", "b", "c"])
        self.assertEqual(
            [combo.itemText(i) for i in range(combo.count())],
            ["dev", "a", "b", "c", "zero", "flag", "empty"],
        )
        combo.blockSignals(True)
        try:
            combo.insertItems(0, ["lead"])
            self.assertTrue(combo.signalsBlocked())
        finally:
            combo.blockSignals(False)
        self.assertEqual(combo.currentIndex(), 1)
        self.assertEqual(combo.currentText(), "dev")

        # Duplicate labels remain distinct when selected programmatically
        combo.addItem("dup", userData="d1")
        combo.addItem("dup", userData="d2")
        last_idx = combo.count() - 1
        combo.setCurrentIndex(last_idx)
        self.assertEqual(combo.currentIndex(), last_idx)
        self.assertEqual(combo.currentData(), "d2")

        # External row removal of selected item
        combo.setCurrentIndex(1)  # "dev"
        idx_sig, txt_sig = [], []
        combo.currentIndexChanged.connect(idx_sig.append)
        combo.currentTextChanged.connect(txt_sig.append)
        combo.model().removeRow(1)
        self.assertEqual(combo.currentIndex(), 1)
        self.assertEqual(combo.text(), "a")
        self.assertEqual(combo.currentText(), "a")
        self.assertEqual(txt_sig, ["a"])
        self.assertEqual(idx_sig, [1])
        combo.deleteLater()

    # 9. Zero-arg destroyed[()] closure AST check
    def test_destroyed_callbacks_use_zero_arg_subscript(self) -> None:
        rel = "qfluentwidgets/components/widgets/model_combo_box.py"
        path = REPO_ROOT / rel
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
        funcs = {
            node.name: node
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        found = 0
        violations = []
        for node in ast.walk(tree):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "connect"
            ):
                continue
            target = node.func.value
            is_zero_arg_subscript = (
                isinstance(target, ast.Subscript)
                and isinstance(target.value, ast.Attribute)
                and target.value.attr == "destroyed"
                and isinstance(target.slice, ast.Tuple)
                and len(target.slice.elts) == 0
            )
            is_plain_destroyed = (
                isinstance(target, ast.Attribute) and target.attr == "destroyed"
            )
            if not (is_zero_arg_subscript or is_plain_destroyed):
                continue
            found += 1
            if not is_zero_arg_subscript:
                violations.append(f"{rel}:{node.lineno}: use destroyed[()].connect(...)")
                continue
            arg = node.args[0] if node.args else None
            if isinstance(arg, ast.Lambda):
                n_pos = len(arg.args.posonlyargs) + len(arg.args.args)
                if n_pos != 0 or arg.args.vararg is not None:
                    violations.append(f"{rel}:{node.lineno}: lambda accepts positional args")
            elif isinstance(arg, ast.Name) and arg.id in funcs:
                fn = funcs[arg.id]
                n_pos = len(fn.args.posonlyargs) + len(fn.args.args)
                if n_pos != 0 or fn.args.vararg is not None:
                    violations.append(f"{rel}:{node.lineno}: {arg.id} accepts positional args")
            else:
                violations.append(
                    f"{rel}:{node.lineno}: unexpected destroyed callback {ast.unparse(arg)!r}"
                )

        self.assertGreaterEqual(found, 1)
        self.assertEqual(violations, [], "\n".join(violations))


if __name__ == "__main__":
    unittest.main()
