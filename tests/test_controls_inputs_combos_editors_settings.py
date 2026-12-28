# coding:utf-8
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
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
