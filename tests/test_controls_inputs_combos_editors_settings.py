# coding:utf-8
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import patch

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from qfluentwidgets.common.config import ConfigItem, ConfigValidator, Theme, qconfig
from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.widgets.inputs_combos import (
    FontComboBox,
    MultiSelectionComboBox,
    MultiSelectionTreeComboBox,
    TransparentComboBox,
    TreeComboBox,
)
from qfluentwidgets.components.widgets.inputs_editors import (
    CodeEdit,
    OutlinedPlainTextEdit,
    OutlinedTextBrowser,
    OutlinedTextEdit,
    PinBox,
    TokenLineEdit,
)
from qfluentwidgets.components.widgets.inputs_settings import (
    MultiSelectionComboBoxSettingCard,
    ShortcutSettingCard,
)
from qfluentwidgets.components.widgets.inputs_shortcuts import (
    ShortcutDialog,
    ShortcutPicker,
)


class _CombosEditorsShortcutsSettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        setTheme(Theme.LIGHT)

    def _render_states(self, widget: QWidget):
        widget.show()
        self.app.processEvents()
        self.assertFalse(widget.grab().isNull())

        widget.setEnabled(False)
        widget.repaint()
        self.assertFalse(widget.grab().isNull())

        widget.setEnabled(True)
        setTheme(Theme.DARK)
        widget.repaint()
        self.assertFalse(widget.grab().isNull())
        setTheme(Theme.LIGHT)
        widget.hide()

    # ------------------------------------------------------------------
    # Combo boxes
    # ------------------------------------------------------------------
    def test_transparent_and_font_combo_boxes(self):
        tc = TransparentComboBox()
        tc.addItems(["Alpha", "Beta", "Gamma"])
        tc.setCurrentIndex(1)
        self.assertEqual(tc.currentText(), "Beta")
        tc.resize(180, 34)
        self._render_states(tc)

        fc = FontComboBox(populate=False)
        fc.reloadFonts(["Arial", "Courier New", "Segoe UI"])
        fonts_seen = []
        fc.currentFontChanged.connect(lambda f: fonts_seen.append(f.family()))
        fc.setCurrentFont("Courier New")
        self.assertEqual(fc.currentText(), "Courier New")
        self.assertEqual(fc.currentFont().family(), "Courier New")
        self.assertIn("Courier New", fonts_seen)
        self.assertTrue(fc.isPreviewInButton())
        fc.setPreviewInButton(False)
        self.assertFalse(fc.isPreviewInButton())
        fc.setPreviewInButton(True)
        self._render_states(fc)

    def test_multi_selection_combo_box(self):
        ms = MultiSelectionComboBox()
        ms.setPlaceholderText("Pick tags")
        ms.addItem("One", userData=1)
        ms.addItem("Two", userData=2, checked=True)
        ms.addItem("Three", userData=3)
        ms.setItemEnabled(2, False)

        changed = []
        ms.selectedItemsChanged.connect(changed.append)

        self.assertEqual(ms.selectedTexts(), ["Two"])
        self.assertEqual(ms.selectedData(), [2])

        # Disabled item cannot be selected
        ms.setIndexSelected(2, True)
        self.assertEqual(ms.selectedIndices(), [1])

        # Enable and select with maxSelection cap
        ms.setItemEnabled(2, True)
        ms.setMaxSelection(2)
        ms.setIndexSelected(0, True)
        ms.setIndexSelected(2, True)
        self.assertEqual(ms.selectedTexts(), ["One", "Two"])

        # Remove item updates selected indices properly
        ms.removeItem(0)
        self.assertEqual(ms.selectedTexts(), ["Two"])
        self.assertEqual(ms.count(), 2)

        ms.clearSelection()
        self.assertEqual(ms.selectedTexts(), [])
        self.assertEqual(ms.text(), "Pick tags")

        ms.setMaxSelection(-1)
        ms.selectAll()
        self.assertEqual(len(ms.selectedTexts()), 2)
        self.assertTrue(len(changed) > 0)

        ms.resize(200, 34)
        self._render_states(ms)

    def test_tree_combo_boxes_hierarchy_and_cascade(self):
        tc = TreeComboBox()
        tc.setPlaceholderText("Select node")
        root = tc.addTopLevelItem("Workspace", userData="ws")
        sub = tc.addChildItem(root, "Frontend", userData="fe")
        leaf = tc.addChildItem(sub, "App.tsx", userData="app")

        paths = []
        tc.currentPathChanged.connect(paths.append)

        tc.setLeafOnly(True)
        tc.setCurrentItem(sub)  # ignored because not leaf
        self.assertIsNone(tc.currentItem())

        tc.setCurrentItem(leaf)
        self.assertEqual(tc.currentText(), "App.tsx")
        self.assertEqual(tc.currentPath(), "Workspace / Frontend / App.tsx")
        self.assertEqual(tc.currentData(), "app")
        self.assertEqual(paths[-1], "Workspace / Frontend / App.tsx")

        tc.setShowFullPath(False)
        self.assertEqual(tc.text(), "App.tsx")
        tc.setCurrentPath("Workspace / Frontend / App.tsx")
        self.assertIs(tc.currentItem(), leaf)
        tc.resize(240, 34)
        self._render_states(tc)

        mtc = MultiSelectionTreeComboBox()
        mtc.setPlaceholderText("Select items")
        r = mtc.addTopLevelItem("Colors", userData="colors")
        red = mtc.addChildItem(r, "Red", userData="r")
        blue = mtc.addChildItem(r, "Blue", userData="b")

        selections = []
        mtc.checkedItemsChanged.connect(lambda items: selections.append([i.text(0) for i in items]))

        # Checking parent cascades to children
        mtc.setItemChecked(r, True)
        self.assertEqual(red.checkState(0), Qt.CheckState.Checked)
        self.assertEqual(blue.checkState(0), Qt.CheckState.Checked)
        self.assertEqual(mtc.checkedTexts(), ["Red", "Blue"])
        self.assertEqual(mtc.checkedData(), ["r", "b"])

        # Unchecking one child sets parent to PartiallyChecked
        mtc.setItemChecked(blue, False)
        self.assertEqual(r.checkState(0), Qt.CheckState.PartiallyChecked)
        self.assertEqual(mtc.checkedPaths(), ["Colors / Red"])

        mtc.clearSelection()
        self.assertEqual(mtc.checkedItems(), [])
        self.assertEqual(r.checkState(0), Qt.CheckState.Unchecked)
        self.assertTrue(len(selections) > 0)
        mtc.resize(240, 34)
        self._render_states(mtc)

    def _click_menu_row(self, menu, row: int):
        view = menu.view
        item = view.item(row)
        self.assertIsNotNone(item)
        view.scrollToItem(item)
        self.app.processEvents()
        rect = view.visualItemRect(item)
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        self.app.processEvents()

    def test_multi_selection_combo_dynamic_mutation_while_open(self):
        ms = MultiSelectionComboBox()
        ms.setPlaceholderText("Pick")
        ms.resize(200, 34)
        ms.move(100, 100)
        ms.show()
        self.app.processEvents()

        ms.addItem("A", userData="id_a")
        ms.addItem("B", userData="id_b")
        ms.addItem("C", userData="id_c")

        list_events = []
        plain_events = []
        texts_in_slot = []
        ms.selectedItemsChanged.connect(lambda items: (list_events.append(list(items)), texts_in_slot.append(ms.text())))
        ms.selectionChanged.connect(lambda: plain_events.append(ms.selectedData()))

        try:
            # Exact M18 regression: A B C -> open -> removeItem(0) -> must show B, clicking row 0 selects B
            ms.showPopup()
            self.app.processEvents()
            menu = ms._dropMenu
            self.assertIsNotNone(menu)
            self.assertEqual(menu.view.count(), 3)
            self.assertEqual(menu.view.item(0).text(), "A")

            stale_item_a = menu.view.item(0)
            ms.removeItem(0)
            self.app.processEvents()

            self.assertEqual(ms.count(), 2)
            self.assertEqual(menu.view.count(), 2)
            self.assertEqual(menu.view.item(0).text(), "B")
            self.assertEqual(menu.view.item(1).text(), "C")

            # Stale item click emitted after removal must be ignored
            menu.view.itemClicked.emit(stale_item_a)
            self.assertEqual(ms.selectedData(), [])
            self.assertEqual(len(list_events), 0)

            # Real QTest click on row 0 selects B (id_b)
            self._click_menu_row(menu, 0)
            self.assertEqual(ms.selectedTexts(), ["B"])
            self.assertEqual(ms.selectedData(), ["id_b"])
            self.assertEqual(len(list_events), 1)
            self.assertEqual(len(plain_events), 1)

            # Insert at index 0 shifts existing selection cleanly in both model and open menu
            ms.insertItem(0, "Z", userData="id_z")
            self.app.processEvents()
            self.assertEqual(menu.view.count(), 3)
            self.assertEqual(menu.view.item(0).text(), "Z")
            self.assertEqual(menu.view.item(0).checkState(), Qt.CheckState.Unchecked)
            self.assertEqual(menu.view.item(1).text(), "B")
            self.assertEqual(menu.view.item(1).checkState(), Qt.CheckState.Checked)
            self.assertEqual(ms.selectedIndices(), [1])

            self._click_menu_row(menu, 0)
            self.assertEqual(ms.selectedData(), ["id_z", "id_b"])

            # addItem(checked=True) updates display text BEFORE emitting signals
            ms.addItem("D", userData="id_d", checked=True)
            self.app.processEvents()
            self.assertEqual(menu.view.count(), 4)
            self.assertEqual(menu.view.item(3).text(), "D")
            self.assertEqual(menu.view.item(3).checkState(), Qt.CheckState.Checked)
            self.assertEqual(texts_in_slot[-1], "Z, B, D")

            # addItems while open keeps menu row count synced
            ms.addItems(["E", "F"])
            self.app.processEvents()
            self.assertEqual(menu.view.count(), ms.count())

            # Disable item while open prevents click toggle
            before_disable = len(list_events)
            ms.setItemEnabled(4, False)
            self.assertFalse(bool(menu.view.item(4).flags() & Qt.ItemFlag.ItemIsEnabled))
            self._click_menu_row(menu, 4)
            self.assertEqual(len(list_events), before_disable)
            self.assertNotIn(4, ms.selectedIndices())

            # Re-enable allows click toggle again
            ms.setItemEnabled(4, True)
            self.assertTrue(bool(menu.view.item(4).flags() & Qt.ItemFlag.ItemIsEnabled))
            self._click_menu_row(menu, 4)
            self.assertIn(4, ms.selectedIndices())

            # setMaxSelection truncates both model and open popup check states
            before_cap = len(list_events)
            ms.setMaxSelection(2)
            self.app.processEvents()
            self.assertEqual(ms.selectedIndices(), [0, 1])
            self.assertEqual(menu.view.item(3).checkState(), Qt.CheckState.Unchecked)
            self.assertEqual(menu.view.item(4).checkState(), Qt.CheckState.Unchecked)
            self.assertEqual(len(list_events), before_cap + 1)
            self.assertEqual(texts_in_slot[-1], "Z, B")

            # Clicking a 3rd item while at limit reverts visual check and emits no signal
            self._click_menu_row(menu, 2)
            self.assertEqual(ms.selectedIndices(), [0, 1])
            self.assertEqual(menu.view.item(2).checkState(), Qt.CheckState.Unchecked)
            self.assertEqual(len(list_events), before_cap + 1)

            # Removing a selected item emits once with updated text
            before_rm = len(list_events)
            ms.removeItem(0)
            self.app.processEvents()
            self.assertEqual(ms.selectedData(), ["id_b"])
            self.assertEqual(len(list_events), before_rm + 1)
            self.assertEqual(texts_in_slot[-1], "B")

            # Clearing while open closes popup and emits once
            before_clear = len(list_events)
            ms.clear()
            self.app.processEvents()
            self.assertIsNone(ms._dropMenu)
            self.assertEqual(ms.selectedData(), [])
            self.assertEqual(ms.text(), "Pick")
            self.assertEqual(len(list_events), before_clear + 1)
            self.assertEqual(len(list_events), len(plain_events))
        finally:
            ms._closePopupMenu()
            ms.hide()
            ms.deleteLater()
            self.app.processEvents()

    def test_multi_selection_combo_repeated_labels_and_async_refresh(self):
        ms = MultiSelectionComboBox()
        ms.resize(200, 34)
        ms.move(120, 120)
        ms.show()
        self.app.processEvents()

        ms.addItem("Dup", userData="id1")
        ms.addItem("Dup", userData="id2")
        ms.addItem("Dup", userData="id3")

        list_events = []
        plain_events = []
        ms.selectedItemsChanged.connect(lambda items: list_events.append(list(items)))
        ms.selectionChanged.connect(lambda: plain_events.append(ms.selectedData()))

        try:
            ms.showPopup()
            self.app.processEvents()
            menu = ms._dropMenu
            self.assertIsNotNone(menu)

            # Click middle repeated label -> selects id2 only
            self._click_menu_row(menu, 1)
            self.assertEqual(ms.selectedIndices(), [1])
            self.assertEqual(ms.selectedData(), ["id2"])

            # Async refresh removes row 0, inserts at 0, disables row 2, appends row 3
            def _async_refresh():
                ms.removeItem(0)
                ms.insertItem(0, "Dup", userData="id0")
                ms.setItemEnabled(2, False)
                ms.addItem("Tail", userData="id_tail")

            QTimer.singleShot(0, _async_refresh)
            self.app.processEvents()

            self.assertEqual(ms.selectedData(), ["id2"])
            self.assertEqual(ms.selectedIndices(), [1])
            self.assertEqual(menu.view.count(), 4)
            self.assertEqual(menu.view.item(0).checkState(), Qt.CheckState.Unchecked)
            self.assertEqual(menu.view.item(1).checkState(), Qt.CheckState.Checked)
            self.assertEqual(menu.view.item(2).checkState(), Qt.CheckState.Unchecked)
            self.assertFalse(bool(menu.view.item(2).flags() & Qt.ItemFlag.ItemIsEnabled))

            # Click row 0 (new id0) and row 3 (id_tail); row 2 (disabled id3) stays blocked
            self._click_menu_row(menu, 0)
            self._click_menu_row(menu, 2)
            self._click_menu_row(menu, 3)
            self.assertEqual(ms.selectedData(), ["id0", "id2", "id_tail"])

            # setSelectedData differentiates repeated labels accurately
            ms.setSelectedData(["id2"])
            self.assertEqual(ms.selectedIndices(), [1])
            self.assertEqual(menu.view.item(0).checkState(), Qt.CheckState.Unchecked)
            self.assertEqual(menu.view.item(1).checkState(), Qt.CheckState.Checked)
            self.assertEqual(menu.view.item(3).checkState(), Qt.CheckState.Unchecked)

            self.assertEqual(len(list_events), len(plain_events))
        finally:
            ms._closePopupMenu()
            ms.hide()
            ms.deleteLater()
            self.app.processEvents()

    def test_tree_combo_keyboard_leaf_rules_and_escape(self):
        tc = TreeComboBox()
        tc.setPlaceholderText("Select node")
        tc.resize(240, 34)
        root = tc.addTopLevelItem("Workspace", userData="ws")
        fe = tc.addChildItem(root, "Frontend", userData="fe")
        app_leaf = tc.addChildItem(fe, "App.tsx", userData="app")
        be = tc.addChildItem(root, "Backend", userData="be")
        api_leaf = tc.addChildItem(be, "api.py", userData="api")
        disabled_leaf = tc.addChildItem(be, "locked.py", userData="locked")
        disabled_leaf.setFlags(disabled_leaf.flags() & ~Qt.ItemFlag.ItemIsEnabled)

        item_events = []
        text_events = []
        path_events = []
        tc.currentItemChanged.connect(item_events.append)
        tc.currentTextChanged.connect(text_events.append)
        tc.currentPathChanged.connect(path_events.append)

        tc.setLeafOnly(True)
        tc.show()
        tc.setFocus()
        self.app.processEvents()

        try:
            # Open with keyboard Space
            QTest.keyClick(tc, Qt.Key.Key_Space)
            self.app.processEvents()
            self.assertTrue(tc.isPopupVisible())

            # Return/Enter on non-leaf under leafOnly toggles expand without commit or closing
            root.setExpanded(True)
            fe.setExpanded(False)
            tc.treeWidget.setCurrentItem(fe)
            QTest.keyClick(tc.treeWidget, Qt.Key.Key_Return)
            self.app.processEvents()
            self.assertTrue(tc.isPopupVisible())
            self.assertTrue(fe.isExpanded())
            self.assertIsNone(tc.currentItem())
            self.assertEqual(len(item_events), 0)

            QTest.keyClick(tc.treeWidget, Qt.Key.Key_Enter)
            self.app.processEvents()
            self.assertTrue(tc.isPopupVisible())
            self.assertFalse(fe.isExpanded())
            self.assertIsNone(tc.currentItem())
            self.assertEqual(len(item_events), 0)

            # Disabled leaf cannot be committed with Return
            be.setExpanded(True)
            tc.treeWidget.setCurrentItem(disabled_leaf)
            QTest.keyClick(tc.treeWidget, Qt.Key.Key_Return)
            self.app.processEvents()
            self.assertTrue(tc.isPopupVisible())
            self.assertIsNone(tc.currentItem())
            self.assertEqual(len(item_events), 0)

            # Return on leaf commits, closes popup, returns focus to button
            fe.setExpanded(True)
            tc.treeWidget.setCurrentItem(app_leaf)
            QTest.keyClick(tc.treeWidget, Qt.Key.Key_Return)
            self.app.processEvents()
            self.assertFalse(tc.isPopupVisible())
            self.assertIs(tc.currentItem(), app_leaf)
            self.assertIs(QApplication.focusWidget(), tc)
            self.assertEqual(len(item_events), 1)
            self.assertEqual(len(text_events), 1)
            self.assertEqual(len(path_events), 1)

            # Escape closes popup, returns focus, does NOT commit highlighted item
            tc.showPopup()
            self.app.processEvents()
            tc.treeWidget.setCurrentItem(api_leaf)
            QTest.keyClick(tc.treeWidget, Qt.Key.Key_Escape)
            self.app.processEvents()
            self.assertFalse(tc.isPopupVisible())
            self.assertIs(tc.currentItem(), app_leaf)
            self.assertIs(QApplication.focusWidget(), tc)
            self.assertEqual(len(item_events), 1)

            # Non-leaf allowed when leafOnly=False, Enter commits and returns focus
            tc.setLeafOnly(False)
            tc.showPopup()
            self.app.processEvents()
            tc.treeWidget.setCurrentItem(be)
            QTest.keyClick(tc.treeWidget, Qt.Key.Key_Enter)
            self.app.processEvents()
            self.assertFalse(tc.isPopupVisible())
            self.assertIs(tc.currentItem(), be)
            self.assertIs(QApplication.focusWidget(), tc)
            self.assertEqual(len(item_events), 2)

            # Switching back to leafOnly=True clears non-leaf selection
            tc.setLeafOnly(True)
            self.assertIsNone(tc.currentItem())
            self.assertEqual(len(item_events), 3)

            # Adding child to selected leaf under leafOnly=True clears now-invalid selection
            new_leaf = tc.addChildItem(be, "worker.py", userData="worker")
            tc.setCurrentItem(new_leaf)
            self.assertIs(tc.currentItem(), new_leaf)
            tc.addChildItem(new_leaf, "sub.py", userData="sub")
            self.assertIsNone(tc.currentItem())
            self.assertEqual(len(item_events), len(text_events))
            self.assertEqual(len(text_events), len(path_events))
        finally:
            tc.hidePopup()
            tc.hide()
            tc.deleteLater()
            self.app.processEvents()

    def test_multi_selection_tree_combo_keyboard_and_escape(self):
        mtc = MultiSelectionTreeComboBox()
        mtc.setPlaceholderText("Select items")
        mtc.resize(240, 34)
        root = mtc.addTopLevelItem("Colors", userData="colors")
        red = mtc.addChildItem(root, "Red", userData="r")
        blue = mtc.addChildItem(root, "Blue", userData="b")
        root.setExpanded(True)

        events = []
        texts_in_slot = []
        mtc.checkedItemsChanged.connect(lambda items: (events.append([i.text(0) for i in items]), texts_in_slot.append(mtc.text())))

        mtc.show()
        mtc.setFocus()
        self.app.processEvents()

        try:
            # Open with Down key
            QTest.keyClick(mtc, Qt.Key.Key_Down)
            self.app.processEvents()
            self.assertTrue(mtc.isPopupVisible())

            # Space toggles Red check state
            mtc.treeWidget.setCurrentItem(red)
            QTest.keyClick(mtc.treeWidget, Qt.Key.Key_Space)
            self.app.processEvents()
            self.assertEqual(mtc.checkedTexts(), ["Red"])
            self.assertEqual(texts_in_slot[-1], "Red")

            # Highlight Blue and press Escape -> closes, returns focus, Blue NOT checked
            before_esc = len(events)
            mtc.treeWidget.setCurrentItem(blue)
            QTest.keyClick(mtc.treeWidget, Qt.Key.Key_Escape)
            self.app.processEvents()
            self.assertFalse(mtc.isPopupVisible())
            self.assertIs(QApplication.focusWidget(), mtc)
            self.assertEqual(mtc.checkedTexts(), ["Red"])
            self.assertEqual(len(events), before_esc)

            # Return / Enter closes popup and returns focus without unintended toggle
            for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                mtc.showPopup()
                self.app.processEvents()
                mtc.treeWidget.setCurrentItem(blue)
                QTest.keyClick(mtc.treeWidget, key)
                self.app.processEvents()
                self.assertFalse(mtc.isPopupVisible())
                self.assertIs(QApplication.focusWidget(), mtc)
                self.assertEqual(mtc.checkedTexts(), ["Red"])
                self.assertEqual(len(events), before_esc)

            # Adding a checked child updates display text BEFORE emitting signals
            mtc.addChildItem(root, "Green", userData="g", checked=True)
            self.assertEqual(mtc.checkedTexts(), ["Red", "Green"])
            self.assertEqual(texts_in_slot[-1], "Red, Green")

            # Leaf-only result vs including parents
            mtc.setItemChecked(blue, True)
            self.assertEqual(root.checkState(0), Qt.CheckState.Checked)
            self.assertEqual(mtc.checkedTexts(), ["Red", "Blue", "Green"])
            mtc.setLeafOnlyResult(False)
            self.assertIn("Colors", mtc.checkedTexts())
        finally:
            mtc.hidePopup()
            mtc.hide()
            mtc.deleteLater()
            self.app.processEvents()

    def test_tree_combos_popup_bounds_four_corners_small_and_negative(self):
        class _FakeScreen:
            def __init__(self, rect: QRect):
                self._rect = rect

            def availableGeometry(self) -> QRect:
                return self._rect

        scenarios = [
            ("normal", QRect(0, 0, 800, 600)),
            ("negative", QRect(-1280, -720, 800, 600)),
            ("small", QRect(0, 0, 150, 70)),
            ("small_negative", QRect(-140, -65, 140, 65)),
        ]

        for cls in (TreeComboBox, MultiSelectionTreeComboBox):
            combo = cls()
            root = combo.addTopLevelItem("Root")
            for i in range(6):
                combo.addChildItem(root, f"Child {i}")
            root.setExpanded(True)
            combo.resize(160, 33)

            try:
                for name, avail in scenarios:
                    fake_screen = _FakeScreen(avail)
                    bw = min(combo.width(), avail.width())
                    bh = min(combo.height(), avail.height())
                    corners = [
                        ("top_left", QPoint(avail.left(), avail.top())),
                        ("top_right", QPoint(avail.left() + avail.width() - bw, avail.top())),
                        ("bottom_left", QPoint(avail.left(), avail.top() + avail.height() - bh)),
                        ("bottom_right", QPoint(avail.left() + avail.width() - bw, avail.top() + avail.height() - bh)),
                    ]
                    with patch.object(QGuiApplication, "screenAt", return_value=fake_screen):
                        for corner_name, anchor in corners:
                            with patch.object(combo, "mapToGlobal", side_effect=lambda pt, a=anchor: a + pt):
                                geo = combo._computePopupGeometry(max(combo.width(), 220), combo._estimatePopupHeight())
                                self.assertTrue(
                                    avail.contains(geo),
                                    f"{cls.__name__} {name} {corner_name}: popup {geo} outside {avail}",
                                )
                                if name in ("normal", "negative") and corner_name.startswith("bottom"):
                                    self.assertLess(
                                        geo.bottom(),
                                        anchor.y(),
                                        f"{cls.__name__} {name} {corner_name}: expected popup above anchor",
                                    )
                                combo.showPopup()
                                self.app.processEvents()
                                self.assertTrue(combo.isPopupVisible())
                                self.assertTrue(
                                    avail.contains(combo._popup.geometry()),
                                    f"{cls.__name__} {name} {corner_name}: actual popup {combo._popup.geometry()} outside {avail}",
                                )
                                combo.hidePopup()
                                self.app.processEvents()
            finally:
                combo.hidePopup()
                combo.hide()
                combo.deleteLater()
                self.app.processEvents()

    # ------------------------------------------------------------------
    # Editors
    # ------------------------------------------------------------------
    def test_code_edit_line_numbers_and_indentation(self):
        ed = CodeEdit()
        ed.resize(400, 220)
        counts = []
        ed.lineCountChanged.connect(counts.append)

        ed.setTabSize(4)
        ed.setUseSpaces(True)
        ed.setAutoIndent(True)
        self.assertTrue(ed.isLineNumbersVisible())
        self.assertGreater(ed.lineNumberAreaWidth(), 0)

        # Auto-indent after colon
        ed.setPlainText("def greet():")
        cursor = ed.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        ed.setTextCursor(cursor)
        ed.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(ed.toPlainText(), "def greet():\n    ")
        self.assertEqual(ed.lineCount(), 2)
        self.assertIn(2, counts)

        # Multi-line indent and unindent
        ed.setPlainText("a = 1\nb = 2")
        ed.selectAll()
        ed.indentSelection()
        self.assertEqual(ed.toPlainText(), "    a = 1\n    b = 2")
        ed.selectAll()
        ed.unindentSelection()
        self.assertEqual(ed.toPlainText(), "a = 1\nb = 2")

        ed.setLineNumbersVisible(False)
        self.assertEqual(ed.lineNumberAreaWidth(), 0)
        ed.setLineNumbersVisible(True)
        self._render_states(ed)

    def test_pin_box_validation_paste_and_signals(self):
        pin = PinBox(length=6, numericOnly=True)
        changed = []
        completed = []
        pin.textChanged.connect(changed.append)
        pin.pinCompleted.connect(completed.append)

        # Filters non-digits when pasting
        pin.pasteText(0, "12a-34b 5678")
        self.assertEqual(pin.text(), "123456")
        self.assertTrue(pin.isComplete())
        self.assertEqual(completed, ["123456"])

        pin.clear()
        self.assertEqual(pin.text(), "")
        self.assertFalse(pin.isComplete())

        # Custom alpha-only regex
        pin.setAllowedPattern(r"[A-Za-z]")
        pin.setText("1a2B3c")
        self.assertEqual(pin.text(), "aBc")
        self.assertFalse(pin.isComplete())

        # Masked & error state
        pin.setMasked(True)
        self.assertTrue(pin.isMasked())
        pin.setError(True)
        self.assertTrue(pin.isError())
        self._render_states(pin)

    def test_token_line_edit_add_remove_and_limits(self):
        tle = TokenLineEdit(allowDuplicates=False, maxTokens=3)
        tle.setPlaceholderText("Add tag...")
        changes = []
        added = []
        removed = []
        tle.tokensChanged.connect(changes.append)
        tle.tokenAdded.connect(added.append)
        tle.tokenRemoved.connect(removed.append)

        self.assertTrue(tle.addToken("alpha"))
        self.assertFalse(tle.addToken("alpha"))  # duplicate rejected
        self.assertTrue(tle.addToken("beta"))

        # Delimiter auto-commits token
        tle.lineEdit.setText("gamma,delta")
        self.assertEqual(tle.tokens(), ["alpha", "beta", "gamma"])  # capped at maxTokens=3

        # Remove by value
        self.assertTrue(tle.removeToken("beta"))
        self.assertEqual(tle.tokens(), ["alpha", "gamma"])
        self.assertEqual(removed, ["beta"])

        # Backspace on empty input removes last token
        tle.lineEdit.setText("")
        tle.lineEdit.keyPressEvent(
            QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Backspace, Qt.KeyboardModifier.NoModifier)
        )
        self.assertEqual(tle.tokens(), ["alpha"])

        tle.clearTokens()
        self.assertEqual(tle.tokens(), [])
        self.assertTrue(len(changes) >= 4)
        self.assertIn("alpha", added)

        tle.setTokens(["one", "two"])
        tle.resize(300, 44)
        self._render_states(tle)

    def test_outlined_text_editors(self):
        for cls in (OutlinedPlainTextEdit, OutlinedTextEdit, OutlinedTextBrowser):
            w = cls()
            w.resize(260, 120)
            w.setBorderRadius(8.0)
            self.assertEqual(w.borderRadius(), 8.0)
            w.setCustomFocusedBorderColor("#0078d4", "#60cdff")
            w.setError(True)
            self.assertTrue(w.isError())
            w.setError(False)
            self.assertFalse(w.isError())
            self._render_states(w)

    # ------------------------------------------------------------------
    # Shortcuts & Settings
    # ------------------------------------------------------------------
    def test_shortcut_picker_record_cancel_validate_clear(self):
        picker = ShortcutPicker()
        recorded = []
        rec_states = []
        picker.shortcutChanged.connect(recorded.append)
        picker.recordingChanged.connect(rec_states.append)

        picker.startRecording()
        self.assertTrue(picker.isRecording())
        # Bare modifier ignored
        picker._handleDisplayKeyPress(
            QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Control, Qt.KeyboardModifier.ControlModifier)
        )
        self.assertTrue(picker.isRecording())

        # Escape cancels recording
        picker._handleDisplayKeyPress(
            QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
        )
        self.assertFalse(picker.isRecording())
        self.assertEqual(picker.shortcut(), "")

        # Capture Ctrl+K
        picker.startRecording()
        picker._handleDisplayKeyPress(
            QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
        )
        self.assertFalse(picker.isRecording())
        self.assertEqual(picker.shortcut(), "Ctrl+K")
        self.assertIn("Ctrl+K", recorded)

        # Validator rejects conflict
        picker.setValidator(lambda seq: "Already in use" if seq.toString() == "Ctrl+S" else None)
        picker.startRecording()
        picker._handleDisplayKeyPress(
            QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
        )
        self.assertEqual(picker.errorText(), "Already in use")
        self.assertEqual(picker.shortcut(), "Ctrl+K")

        # Clear shortcut
        picker.clear()
        self.assertEqual(picker.shortcut(), "")
        self.assertEqual(picker.errorText(), "")
        self.assertTrue(len(rec_states) >= 4)
        self._render_states(picker)

    def test_shortcut_dialog(self):
        dlg = ShortcutDialog("Open Command Palette", "Press a key combo", "Ctrl+Shift+P")
        self.assertEqual(dlg.shortcut(), "Ctrl+Shift+P")
        self.assertTrue(dlg.validate())
        dlg.shortcutPicker.setErrorText("Conflict")
        self.assertFalse(dlg.validate())
        self.assertTrue(dlg.errorLabel.isVisibleTo(dlg.widget))
        dlg.setShortcut("Ctrl+P")
        self.assertEqual(dlg.shortcut(), "Ctrl+P")
        self.assertTrue(dlg.validate())
        dlg.clear()
        self.assertEqual(dlg.shortcut(), "")
        dlg.deleteLater()

    def test_setting_cards_bidirectional_binding(self):
        list_item = ConfigItem("Tests", "Languages", ["py"], ConfigValidator())
        ms_card = MultiSelectionComboBoxSettingCard(
            list_item,
            FIF.LANGUAGE,
            "Languages",
            "Select active languages",
            texts=["Python", "TypeScript", "Rust"],
            options=["py", "ts", "rs"],
        )
        self.assertEqual(ms_card.value(), ["py"])
        card_events = []
        ms_card.selectionChanged.connect(card_events.append)

        # UI -> Config
        ms_card.comboBox.setSelectedData(["py", "rs"])
        self.assertEqual(qconfig.get(list_item), ["py", "rs"])
        self.assertEqual(card_events[-1], ["py", "rs"])

        # Config -> UI
        qconfig.set(list_item, ["ts"])
        self.assertEqual(ms_card.value(), ["ts"])
        self.assertEqual(ms_card.comboBox.selectedTexts(), ["TypeScript"])
        self._render_states(ms_card)

        sc_item = ConfigItem("Tests", "QuickOpen", "Ctrl+P", ConfigValidator())
        sc_card = ShortcutSettingCard(
            sc_item,
            FIF.COMMAND_PROMPT,
            "Quick Open",
            "Keyboard shortcut",
            defaultShortcut="Ctrl+P",
        )
        self.assertEqual(sc_card.value(), "Ctrl+P")

        # UI -> Config
        sc_card.shortcutPicker.setShortcut("Ctrl+O")
        self.assertEqual(qconfig.get(sc_item), "Ctrl+O")

        # Config -> UI
        qconfig.set(sc_item, "Alt+O")
        self.assertEqual(sc_card.value(), "Alt+O")

        # Reset to default
        sc_card.resetToDefault()
        self.assertEqual(sc_card.value(), "Ctrl+P")
        self.assertEqual(qconfig.get(sc_item), "Ctrl+P")
        self._render_states(sc_card)


if __name__ == "__main__":
    unittest.main()
