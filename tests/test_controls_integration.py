"""End-to-end checks for public imports, previews, input events and state transitions."""

import ast
import importlib
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

import qfluentwidgets as q
from examples.liber_gallery.extended_items import extensions
from examples.liber_gallery.extended_targets import create_extension


def flush():
    QApplication.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


class TestExtendedControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.host = QWidget()
        self.host.resize(960, 640)
        self.host.show()

    def tearDown(self):
        self.host.close()
        self.host.deleteLater()
        flush()

    def test_public_api_and_examples(self):
        entries = list(extensions())
        self.assertEqual(len(entries), 112)
        self.assertEqual(len({spec["displayName"] for _, spec in entries}), 112)
        for _, spec in entries:
            name = spec["displayName"]
            with self.subTest(name=name):
                cls = getattr(q, name)
                self.assertIn(name, q.__all__)
                self.assertIs(cls, getattr(importlib.import_module(spec["module"]), name))
                self.assertNotIn(spec["module"].split(".")[-1], q.__all__)
                ast.parse("def " + spec["signature"] + ": pass")
                for key in ("methods", "signals"):
                    for attr in spec[key].split(", "):
                        self.assertTrue(hasattr(cls, attr), attr)
                namespace = {"parent": self.host}
                exec(spec["code"], namespace)
                example = namespace["widget"]
                self.assertIsInstance(example, cls)
                if isinstance(example, QWidget):
                    example.close()
                example.deleteLater()
                flush()

    def test_dark_and_light_previews(self):
        old_theme = q.qconfig.themeMode.value
        self.addCleanup(q.setTheme, old_theme)
        for theme in (q.Theme.DARK, q.Theme.LIGHT):
            q.setTheme(theme)
            for _, spec in extensions():
                name = spec["displayName"]
                with self.subTest(theme=theme, name=name):
                    preview = create_extension(name, spec["summary"], self.host)
                    preview.resize(580, 440)
                    preview.show()
                    flush()
                    self.assertFalse(preview.grab().isNull())
                    if hasattr(preview, "cleanup"):
                        preview.control.click()
                        flush()
                        preview.cleanup()
                        preview.cleanup()
                    preview.deleteLater()
                    flush()

    def test_pin_key_events_and_validation(self):
        box = q.PinBox(4, self.host)
        box.show()
        box.cells()[0].setFocus()
        flush()
        completed = []
        box.pinCompleted.connect(completed.append)
        for cell, key in zip(box.cells(), "1234"):
            QTest.keyClicks(cell, key)
        self.assertEqual(completed, ["1234"])
        box.setAllowedPattern("[a-z]")
        self.assertFalse(box.isComplete())
        self.assertEqual(box.text(), "")
        QTest.keyClicks(box.cells()[0], "6")
        self.assertEqual(box.text(), "")

    def test_select_multiple_rows_without_dismissing_popup(self):
        combo = q.MultiSelectionComboBox(self.host)
        combo.addItems(["One", "Two", "Three"])
        combo.show()
        combo.showPopup()
        flush()
        menu = combo._dropMenu
        self.assertTrue(menu.isVisible())
        for index in (0, 2):
            pos = menu.view.visualItemRect(menu.view.item(index)).center()
            QTest.mouseClick(menu.view.viewport(), Qt.LeftButton, Qt.NoModifier, pos)
            self.assertTrue(menu.isVisible())
        self.assertEqual(combo.selectedTexts(), ["One", "Three"])
        menu.close()
        flush()
        self.assertIsNone(combo._dropMenu)

    def test_duplicate_tab_and_close_handler_are_atomic(self):
        tabs = q.RoundTabWidget(self.host, autoClose=True)
        tabs.addTab(QWidget(), "One", routeKey="first")
        second = QWidget(self.host)
        with self.assertRaises(ValueError):
            tabs.addTab(second, "Two", routeKey="first")
        self.assertIs(second.parentWidget(), self.host)
        tabs.addTab(second, "Two", routeKey="second")
        tabs.tabCloseRequested.connect(tabs.removeTab)
        tabs.tabBar.tabCloseRequested.emit(0)
        self.assertEqual(tabs.tabBar.count(), 1)
        self.assertIs(tabs.currentWidget(), second)

    def test_picker_never_reports_move(self):
        with tempfile.TemporaryDirectory() as directory:
            picker = q.DropSingleFolderWidget(self.host)
            local = QUrl.fromLocalFile(directory)
            mime = QMimeData()
            for urls, actions, accepted in (
                ([local], Qt.MoveAction, False),
                ([local, QUrl("https://example.org")], Qt.CopyAction, False),
                ([local], Qt.CopyAction | Qt.MoveAction, True),
            ):
                mime.setUrls(urls)
                drop = QDropEvent(QPointF(5, 5), actions, mime, Qt.LeftButton, Qt.ShiftModifier)
                picker.dropEvent(drop)
                self.assertEqual(drop.isAccepted(), accepted)
                if accepted:
                    self.assertEqual(drop.dropAction(), Qt.CopyAction)
                    self.assertEqual(Path(picker.folderPath()), Path(directory))

    def test_picker_popup_disposal(self):
        for cls in (q.ProCalendarPicker, q.RangeCalendarPicker, q.CalendarTimePicker):
            picker = cls(self.host)
            self.assertTrue(picker.text())
            for _ in range(2):
                picker.click()
                picker._popup.close()
                flush()
                self.assertIsNone(picker._popup)

    def test_completion_signals_and_pagination(self):
        for widget in (q.ProgressToast("Test", parent=self.host),
                       q.ProgressInfoBar(q.InfoBarIcon.INFORMATION, "Test", parent=self.host),
                       q.RoundProgressInfoBar(q.InfoBarIcon.INFORMATION, "Test", parent=self.host)):
            events = []
            widget.finished.connect(lambda events=events: events.append(1))
            widget.setValue(75)
            widget.setRange(0, 60)
            self.assertEqual(widget.value(), 60)
            widget.setValue(60)
            widget.setValue(60)
            self.assertEqual(events, [1])
        pager = q.Pager(10, parent=self.host)
        pager.setCurrentPage(10)
        totals = []
        pager.currentPageChanged.connect(lambda page: totals.append(pager.totalItems()))
        pager.setTotalItems(2)
        self.assertEqual(totals, [2])
