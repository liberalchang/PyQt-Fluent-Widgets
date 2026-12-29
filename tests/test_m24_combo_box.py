# coding:utf-8
"""M24.1 regression tests for ComboBoxBase item identity, stale menus & signal safety.

Covers:
1. Control click on ["A", "B"] row 1 -> activated == [1], currentData() == 102.
2. Duplicate labels ["A", "A"] click row 1 -> activated == [1], currentData() == 102.
3. Leading-space label ["A", " B"] (with and without icons) click row 1 ->
   activated == [1], currentText() == " B", currentData() == 102.
4. Structural mutation removeItem(1) while open -> stale menu closes, stale click ignored.
   Also removing the last item emits clean empty state without bogus currentIndexChanged(0).
5. Insert/insertItems/clear/direct reorder while open -> stale menu closes or resolves live identity.
6. Disabled row click (before and while open) -> ignored, zero activated, selection unchanged.
7. Keyboard navigation & Enter/Return/Space/Esc on open dropMenu (including duplicate labels & disabled rows).
8. Direct _onItemClicked(-1), _onItemClicked(999), _onItemClicked(True) safely ignored.
9. EditableComboBox, AcrylicComboBox, AcrylicEditableComboBox, TransparentComboBox, FontComboBox
   compatibility with duplicate and leading-space items.
10. Zero-arg destroyed[()] closure AST check on combo_box.py (M18 style).
"""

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

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from shiboken6 import isValid

from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.components.material.acrylic_combo_box import (
    AcrylicComboBox,
    AcrylicEditableComboBox,
)
from qfluentwidgets.components.widgets.combo_box import ComboBox, EditableComboBox
from qfluentwidgets.components.widgets.inputs_combos import (
    FontComboBox,
    TransparentComboBox,
)


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()


class TestM24ComboBox(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def _make_combo(self, cls=ComboBox, items=None):
        combo = cls()
        combo.resize(200, 34)
        combo.move(100, 100)
        combo.show()
        if items:
            for entry in items:
                if len(entry) == 2:
                    text, data = entry
                    combo.addItem(text, userData=data)
                else:
                    text, icon, data = entry
                    combo.addItem(text, icon=icon, userData=data)
        _flush()
        return combo

    def _cleanup(self, combo) -> None:
        combo._closeComboMenu()
        combo.close()
        combo.deleteLater()
        _flush()

    def _click_menu_row(self, menu, action_index: int) -> None:
        view = menu.view
        action = menu.actions()[action_index]
        item = menu._itemForAction(action)
        self.assertIsNotNone(item)
        view.scrollToItem(item)
        _flush()
        rect = view.visualItemRect(item)
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        _flush()

    def test_01_distinct_labels_control(self) -> None:
        combo = self._make_combo(items=[("A", 101), ("B", 102)])
        activated = []
        text_activated = []
        combo.activated.connect(activated.append)
        combo.textActivated.connect(text_activated.append)
        try:
            combo._showComboMenu()
            _flush()
            self.assertIsNotNone(combo.dropMenu)
            self._click_menu_row(combo.dropMenu, 1)
            self.assertEqual(activated, [1])
            self.assertEqual(text_activated, ["B"])
            self.assertEqual(combo.currentIndex(), 1)
            self.assertEqual(combo.currentData(), 102)
        finally:
            self._cleanup(combo)

    def test_02_duplicate_labels_selects_exact_row(self) -> None:
        combo = self._make_combo(items=[("A", 101), ("A", 102), ("A", 103)])
        activated = []
        text_activated = []
        combo.activated.connect(activated.append)
        combo.textActivated.connect(text_activated.append)
        try:
            combo._showComboMenu()
            _flush()
            self._click_menu_row(combo.dropMenu, 1)
            self.assertEqual(activated, [1])
            self.assertEqual(text_activated, ["A"])
            self.assertEqual(combo.currentIndex(), 1)
            self.assertEqual(combo.currentData(), 102)

            # Third duplicate row
            combo._showComboMenu()
            _flush()
            self._click_menu_row(combo.dropMenu, 2)
            self.assertEqual(activated, [1, 2])
            self.assertEqual(combo.currentIndex(), 2)
            self.assertEqual(combo.currentData(), 103)
        finally:
            self._cleanup(combo)

    def test_03_leading_space_label_with_and_without_icons(self) -> None:
        for with_icons in (False, True):
            items = (
                [("A", FIF.HOME, 101), (" B", None, 102)]
                if with_icons
                else [("A", 101), (" B", 102)]
            )
            combo = self._make_combo(items=items)
            activated = []
            text_activated = []
            combo.activated.connect(activated.append)
            combo.textActivated.connect(text_activated.append)
            try:
                combo._showComboMenu()
                _flush()
                if with_icons:
                    # RoundMenu prepends a single space for icon alignment; identity must ignore text
                    self.assertTrue(combo.dropMenu.view.item(1).text().startswith("  "))
                self._click_menu_row(combo.dropMenu, 1)
                self.assertEqual(activated, [1], f"with_icons={with_icons}")
                self.assertEqual(text_activated, [" B"], f"with_icons={with_icons}")
                self.assertEqual(combo.currentIndex(), 1, f"with_icons={with_icons}")
                self.assertEqual(combo.currentText(), " B", f"with_icons={with_icons}")
                self.assertEqual(combo.currentData(), 102, f"with_icons={with_icons}")
            finally:
                self._cleanup(combo)

    def test_04_remove_item_while_menu_open_and_last_item_signals(self) -> None:
        combo = self._make_combo(items=[("A", 101), ("B", 102), ("C", 103)])
        activated = []
        combo.activated.connect(activated.append)
        try:
            combo._showComboMenu()
            _flush()
            stale_menu = combo.dropMenu
            stale_item = stale_menu.view.item(1)
            stale_action = stale_menu.actions()[1]

            combo.removeItem(1)
            self.assertIsNone(combo.dropMenu)
            self.assertEqual(combo.count(), 2)
            self.assertEqual([combo.itemData(i) for i in range(2)], [101, 103])

            # Emitting on stale menu/action BEFORE DeferredDelete runs must do nothing
            if isValid(stale_menu) and isValid(stale_menu.view):
                stale_menu.view.itemClicked.emit(stale_item)
            if isValid(stale_action):
                stale_action.trigger()
            _flush()
            self.assertFalse(isValid(stale_menu))
            self.assertEqual(activated, [])
            self.assertEqual(combo.currentIndex(), 0)
            self.assertEqual(combo.currentData(), 101)
        finally:
            self._cleanup(combo)

        # Removing the last remaining item must not emit bogus currentIndexChanged(0)
        single = self._make_combo(items=[("Only", 999)])
        idx_events = []
        txt_events = []
        single.currentIndexChanged.connect(idx_events.append)
        single.currentTextChanged.connect(txt_events.append)
        try:
            single.removeItem(0)
            _flush()
            self.assertEqual(single.count(), 0)
            self.assertEqual(single.currentIndex(), -1)
            self.assertEqual(single.currentText(), "")
            self.assertNotIn(0, idx_events)
            self.assertEqual(idx_events, [-1])
            self.assertEqual(txt_events, [""])
        finally:
            self._cleanup(single)

    def test_05_insert_clear_and_reorder_while_menu_open(self) -> None:
        combo = self._make_combo(items=[("A", 101), ("B", 102), ("C", 103)])
        activated = []
        combo.activated.connect(activated.append)
        try:
            # insertItem closes stale menu
            combo._showComboMenu()
            _flush()
            stale_menu = combo.dropMenu
            stale_item = stale_menu.view.item(0)
            combo.insertItem(0, "Z", userData=100)
            self.assertIsNone(combo.dropMenu)
            if isValid(stale_menu) and isValid(stale_menu.view):
                stale_menu.view.itemClicked.emit(stale_item)
            _flush()
            self.assertFalse(isValid(stale_menu))
            self.assertEqual(activated, [])
            self.assertEqual(combo.currentData(), 101)

            # insertItems closes stale menu
            combo._showComboMenu()
            _flush()
            combo.insertItems(1, ["X", "Y"])
            _flush()
            self.assertIsNone(combo.dropMenu)
            self.assertEqual(combo.currentData(), 101)

            # Direct list reorder while open resolves live identity index
            combo._showComboMenu()
            _flush()
            target_item = combo.items[0]  # "Z", 100
            combo.items.reverse()
            new_idx = combo.items.index(target_item)
            self._click_menu_row(combo.dropMenu, 0)
            self.assertEqual(activated, [new_idx])
            self.assertEqual(combo.currentIndex(), new_idx)
            self.assertEqual(combo.currentData(), 100)

            # clear closes stale menu
            combo._showComboMenu()
            _flush()
            stale_menu2 = combo.dropMenu
            stale_item2 = stale_menu2.view.item(0)
            combo.clear()
            self.assertIsNone(combo.dropMenu)
            if isValid(stale_menu2) and isValid(stale_menu2.view):
                stale_menu2.view.itemClicked.emit(stale_item2)
            _flush()
            self.assertFalse(isValid(stale_menu2))
            self.assertEqual(activated, [new_idx])
            self.assertEqual(combo.currentIndex(), -1)
        finally:
            self._cleanup(combo)

    def test_06_disabled_row_click_ignored(self) -> None:
        combo = self._make_combo(items=[("A", 101), ("B", 102), ("C", 103)])
        combo.setItemEnabled(1, False)
        activated = []
        combo.activated.connect(activated.append)
        try:
            combo._showComboMenu()
            _flush()
            self._click_menu_row(combo.dropMenu, 1)
            self.assertEqual(activated, [])
            self.assertEqual(combo.currentIndex(), 0)
            self.assertEqual(combo.currentData(), 101)

            # Disable row 2 dynamically while menu is open -> synced action & ignored click
            combo.setItemEnabled(2, False)
            _flush()
            self.assertFalse(combo.dropMenu.actions()[2].isEnabled())
            self._click_menu_row(combo.dropMenu, 2)
            self.assertEqual(activated, [])
            self.assertEqual(combo.currentIndex(), 0)
            self.assertEqual(combo.currentData(), 101)

            # Re-enable row 2 while open -> clickable again
            combo.setItemEnabled(2, True)
            combo.setItemText(2, "C-enabled")
            _flush()
            self.assertTrue(combo.dropMenu.actions()[2].isEnabled())
            self._click_menu_row(combo.dropMenu, 2)
            self.assertEqual(activated, [2])
            self.assertEqual(combo.currentText(), "C-enabled")
            self.assertEqual(combo.currentData(), 103)
        finally:
            self._cleanup(combo)

    def test_07_keyboard_navigation_duplicate_disabled_and_escape(self) -> None:
        combo = self._make_combo(items=[("Dup", 101), ("Dup", 102), ("Off", 103), (" Dup", 104)])
        combo.setItemEnabled(2, False)
        activated = []
        combo.activated.connect(activated.append)
        try:
            # Enter on duplicate row 1
            combo._showComboMenu()
            _flush()
            menu = combo.dropMenu
            menu.view.setCurrentRow(1)
            QTest.keyClick(menu.view, Qt.Key.Key_Return)
            _flush()
            self.assertEqual(activated, [1])
            self.assertEqual(combo.currentIndex(), 1)
            self.assertEqual(combo.currentData(), 102)
            self.assertIs(QApplication.focusWidget(), combo)

            # Escape closes without modifying selection
            combo._showComboMenu()
            _flush()
            menu = combo.dropMenu
            menu.view.setCurrentRow(3)
            QTest.keyClick(menu.view, Qt.Key.Key_Escape)
            _flush()
            self.assertEqual(activated, [1])
            self.assertEqual(combo.currentIndex(), 1)
            self.assertEqual(combo.currentData(), 102)
            self.assertIs(QApplication.focusWidget(), combo)

            # Space on disabled row 2 is ignored and leaves menu open
            combo._showComboMenu()
            _flush()
            menu = combo.dropMenu
            menu.view.setCurrentRow(2)
            QTest.keyClick(menu.view, Qt.Key.Key_Space)
            _flush()
            self.assertIs(combo.dropMenu, menu)
            self.assertEqual(activated, [1])
            self.assertEqual(combo.currentData(), 102)

            # Space on leading-space row 3 commits by identity
            menu.view.setCurrentRow(3)
            QTest.keyClick(menu.view, Qt.Key.Key_Space)
            _flush()
            self.assertEqual(activated, [1, 3])
            self.assertEqual(combo.currentIndex(), 3)
            self.assertEqual(combo.currentText(), " Dup")
            self.assertEqual(combo.currentData(), 104)
            self.assertIs(QApplication.focusWidget(), combo)

            # Key_Enter via navigation from row 0 to row 1
            combo.setCurrentIndex(0)
            combo._showComboMenu()
            _flush()
            menu = combo.dropMenu
            QTest.keyClick(menu.view, Qt.Key.Key_Down)
            QTest.keyClick(menu.view, Qt.Key.Key_Enter)
            _flush()
            self.assertEqual(activated, [1, 3, 1])
            self.assertEqual(combo.currentIndex(), 1)
            self.assertEqual(combo.currentData(), 102)
        finally:
            self._cleanup(combo)

    def test_08_direct_on_item_clicked_bounds_guard(self) -> None:
        combo = self._make_combo(items=[("A", 101), ("B", 102)])
        activated = []
        text_activated = []
        combo.activated.connect(activated.append)
        combo.textActivated.connect(text_activated.append)
        try:
            combo._onItemClicked(-1)
            combo._onItemClicked(-100)
            combo._onItemClicked(2)
            combo._onItemClicked(999)
            combo._onItemClicked(True)
            combo._onItemClicked(False)
            combo._onItemClicked(None)
            self.assertEqual(activated, [])
            self.assertEqual(text_activated, [])
            self.assertEqual(combo.currentIndex(), 0)
            self.assertEqual(combo.currentData(), 101)
        finally:
            self._cleanup(combo)

    def test_09_subclasses_duplicate_and_leading_space_compat(self) -> None:
        cases = [
            EditableComboBox,
            AcrylicComboBox,
            AcrylicEditableComboBox,
            TransparentComboBox,
        ]
        for cls in cases:
            combo = self._make_combo(
                cls=cls,
                items=[("A", 101), ("A", 102), (" B", 103)],
            )
            activated = []
            combo.activated.connect(activated.append)
            try:
                combo._showComboMenu()
                _flush()
                self._click_menu_row(combo.dropMenu, 1)
                self.assertEqual(activated, [1], cls.__name__)
                self.assertEqual(combo.currentIndex(), 1, cls.__name__)
                self.assertEqual(combo.currentData(), 102, cls.__name__)

                combo._showComboMenu()
                _flush()
                self._click_menu_row(combo.dropMenu, 2)
                self.assertEqual(activated, [1, 2], cls.__name__)
                self.assertEqual(combo.currentIndex(), 2, cls.__name__)
                self.assertEqual(combo.currentText(), " B", cls.__name__)
                self.assertEqual(combo.currentData(), 103, cls.__name__)
            finally:
                self._cleanup(combo)

        # FontComboBox smoke compatibility with duplicate & leading-space labels
        fc = FontComboBox(populate=False)
        fc.resize(200, 34)
        fc.move(100, 100)
        fc.show()
        fc.reloadFonts(["Arial", "Arial", " Courier New"])
        fc.setItemData(0, 201)
        fc.setItemData(1, 202)
        fc.setItemData(2, 203)
        activated = []
        fc.activated.connect(activated.append)
        try:
            fc._showComboMenu()
            _flush()
            self._click_menu_row(fc.dropMenu, 1)
            self.assertEqual(activated, [1])
            self.assertEqual(fc.currentIndex(), 1)
            self.assertEqual(fc.currentData(), 202)

            fc._showComboMenu()
            _flush()
            self._click_menu_row(fc.dropMenu, 2)
            self.assertEqual(activated, [1, 2])
            self.assertEqual(fc.currentIndex(), 2)
            self.assertEqual(fc.currentText(), " Courier New")
            self.assertEqual(fc.currentData(), 203)
        finally:
            self._cleanup(fc)

    def test_10_combo_box_destroyed_callbacks_take_zero_positional_args(self) -> None:
        rel = "qfluentwidgets/components/widgets/combo_box.py"
        path = REPO_ROOT / rel
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
        funcs = {
            node.name: node
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        violations = []
        found = 0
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
