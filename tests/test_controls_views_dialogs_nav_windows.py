# coding:utf-8
"""Unit tests for dialogs, filled navigation bars, and Fluent window variants."""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QWidget

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.icon import FluentIcon
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.navigation.navigation_bar import NavigationBar
from qfluentwidgets.components.navigation.navigation_panel import NavigationItemPosition
from qfluentwidgets.components.widgets.views_dialogs import (
    FlyoutDialog,
    TopNavigationDialog,
)
from qfluentwidgets.components.widgets.views_navigation import (
    FilledMSNavigationBar,
    FilledNavigationBar,
)
from qfluentwidgets.components.widgets.views_windows import (
    FilledFluentWindow,
    FilledMSFluentWindow,
    FilledSplitFluentWindow,
    FluentMainWindow,
    GuideWindow,
)

app = QApplication.instance() or QApplication(sys.argv)


class TestDialogs(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)

    def test_flyout_dialog_api_and_keys(self):
        parent = QWidget()
        parent.resize(800, 600)
        parent.show()

        dlg = FlyoutDialog("Title", "Body content", FluentIcon.INFO, isClosable=True, parent=parent)
        extra = QLabel("Extra widget")
        dlg.addWidget(extra)
        dlg.show()
        QApplication.processEvents()

        self.assertEqual(dlg.title(), "Title")
        self.assertEqual(dlg.content(), "Body content")
        self.assertTrue(dlg.isClosable())
        self.assertFalse(dlg.grab().toImage().isNull())

        closed = []
        dlg.closed.connect(lambda: closed.append(True))

        # Non-closable ignores Escape
        dlg.setClosable(False)
        self.assertFalse(dlg.isClosable())
        QTest.keyClick(dlg, Qt.Key_Escape)
        self.assertTrue(dlg.isVisible())

        # Re-enable close and reject with Escape
        dlg.setClosable(True)
        dlg.setButtonsVisible(False)
        self.assertFalse(dlg.buttonGroup.isVisible())
        dlg.setButtonsVisible(True)
        dlg.reject()
        QTest.qWait(220)
        QApplication.processEvents()
        self.assertTrue(len(closed) >= 1)

        # Anchored factory create
        anchor = QPushButton("Open", parent)
        anchor.move(100, 100)
        anchor.show()
        pop = FlyoutDialog.create("Anchored", "Near button", target=anchor, parent=parent)
        QApplication.processEvents()
        self.assertFalse(pop.grab().toImage().isNull())

        pop.deleteLater()
        dlg.deleteLater()
        parent.deleteLater()

    def test_top_navigation_dialog_switching(self):
        parent = QWidget()
        parent.resize(900, 700)
        parent.show()

        dlg = TopNavigationDialog("Settings", parent=parent)
        p1 = QLabel("General Page")
        p1.setObjectName("general")
        p2 = QLabel("Privacy Page")
        p2.setObjectName("privacy")
        dlg.addSubInterface(p1, FluentIcon.SETTING, "General")
        dlg.addSubInterface(p2, FluentIcon.SYNC, "Privacy")
        dlg.show()
        QApplication.processEvents()

        changes = []
        dlg.currentChanged.connect(changes.append)

        self.assertEqual(dlg.count(), 2)
        self.assertIs(dlg.currentWidget(), p1)

        with self.assertRaises(ValueError):
            bad = QLabel("Bad")
            dlg.addSubInterface(bad, FluentIcon.HOME, "Bad")

        dlg.switchTo(p2)
        self.assertIs(dlg.currentWidget(), p2)
        self.assertEqual(dlg.currentIndex(), 1)
        self.assertEqual(changes[-1], 1)

        # Remove active page
        dlg.removeInterface(p2)
        self.assertEqual(dlg.count(), 1)
        self.assertIs(dlg.currentWidget(), p1)

        self.assertFalse(dlg.grab().toImage().isNull())
        dlg.deleteLater()
        parent.deleteLater()


class TestFilledNavigationBars(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)

    def test_filled_bars_distinct_and_keyboard(self):
        plain = NavigationBar()
        filled = FilledNavigationBar()
        filled_ms = FilledMSNavigationBar()

        for bar in (plain, filled, filled_ms):
            bar.setIndicatorAnimationEnabled(False)
            bar.resize(76, 260)
            bar.addItem("home", FluentIcon.HOME, "Home")
            bar.addItem("lib", FluentIcon.LIBRARY, "Library")
            bar.addItem("set", FluentIcon.SETTING, "Settings", position=NavigationItemPosition.BOTTOM)
            bar.setCurrentItem("home")
            bar.show()
        QApplication.processEvents()

        self.assertNotEqual(plain.grab().toImage(), filled.grab().toImage())
        self.assertNotEqual(filled.grab().toImage(), filled_ms.grab().toImage())

        # Keyboard arrow navigation on FilledNavigationBar
        filled.activateWindow()
        filled.widget("home").setFocus()
        QApplication.processEvents()
        QTest.keyClick(filled.widget("home"), Qt.Key_Down)
        self.assertIs(QApplication.focusWidget(), filled.widget("lib"))
        QTest.keyClick(filled.widget("lib"), Qt.Key_Space)
        self.assertEqual(filled.currentItem().property("routeKey"), "lib")

        QTest.keyClick(filled.widget("lib"), Qt.Key_End)
        self.assertIs(QApplication.focusWidget(), filled.widget("set"))
        QTest.keyClick(filled.widget("set"), Qt.Key_Home)
        self.assertIs(QApplication.focusWidget(), filled.widget("home"))

        setTheme(Theme.DARK)
        QApplication.processEvents()
        self.assertFalse(filled.grab().toImage().isNull())
        self.assertFalse(filled_ms.grab().toImage().isNull())

        for bar in (plain, filled, filled_ms):
            bar.deleteLater()


class TestFluentWindows(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)

    def test_guide_window_steps(self):
        win = GuideWindow()
        win.resize(900, 620)
        s1 = QLabel("Step 1")
        s1.setObjectName("gw_s1")
        s2 = QLabel("Step 2")
        s2.setObjectName("gw_s2")
        s3 = QLabel("Step 3")
        s3.setObjectName("gw_s3")

        win.addStep(s1, FluentIcon.HOME, "Welcome")
        win.addStep(s2, FluentIcon.EDIT, "Configure")
        win.addStep(s3, FluentIcon.ACCEPT, "Done")
        win.show()
        QApplication.processEvents()

        steps = []
        done = []
        win.stepChanged.connect(steps.append)
        win.finished.connect(lambda: done.append(True))

        self.assertEqual(win.stepCount(), 3)
        self.assertEqual(win.currentIndex(), 0)
        self.assertFalse(win.prevButton.isEnabled())
        self.assertEqual(win.nextButton.text(), "下一步")

        win.nextStep()
        self.assertEqual(win.currentIndex(), 1)
        self.assertIs(win.stackedWidget.currentWidget(), s2)
        self.assertTrue(win.prevButton.isEnabled())

        win.nextButton.click()
        self.assertEqual(win.currentIndex(), 2)
        self.assertEqual(win.nextButton.text(), "完成")

        win.nextButton.click()
        self.assertEqual(done, [True])

        win.previousStep()
        self.assertEqual(win.currentIndex(), 1)
        self.assertIn(1, steps)

        self.assertFalse(win.grab().toImage().isNull())
        win.deleteLater()

    def test_filled_fluent_windows_content_switching(self):
        for idx, cls in enumerate((FilledFluentWindow, FilledMSFluentWindow, FilledSplitFluentWindow)):
            win = cls()
            win.resize(960, 640)
            p1 = QLabel(f"Home {idx}")
            p1.setObjectName(f"fw_{idx}_home")
            p2 = QLabel(f"About {idx}")
            p2.setObjectName(f"fw_{idx}_about")
            win.addSubInterface(p1, FluentIcon.HOME, "Home")
            win.addSubInterface(p2, FluentIcon.INFO, "About")
            win.show()
            QApplication.processEvents()

            self.assertIs(win.stackedWidget.currentWidget(), p1)
            win.switchTo(p2)
            QApplication.processEvents()
            self.assertIs(win.stackedWidget.currentWidget(), p2)

            if cls is FilledMSFluentWindow:
                self.assertIsInstance(win.navigationInterface, FilledMSNavigationBar)

            img = win.grab().toImage()
            self.assertFalse(img.isNull())

            win.removeInterface(p2)
            self.assertEqual(win.stackedWidget.count(), 1)
            win.deleteLater()

    def test_fluent_main_window_menus_toolbar_statusbar(self):
        win = FluentMainWindow()
        win.resize(960, 640)
        win.show()
        QApplication.processEvents()

        # Menus
        file_menu = win.addMenu("File", FluentIcon.DOCUMENT)
        file_menu.addAction(QAction("New", file_menu))
        self.assertEqual(win.menuBar().count(), 1)
        self.assertTrue(win._menuBarContainer.isVisible())

        # Toolbars
        tb = win.addToolBar("MainToolbar")
        triggered = []
        act = QAction(FluentIcon.SAVE.icon(), "Save", tb)
        act.triggered.connect(lambda: triggered.append(True))
        tb.addAction(act)
        self.assertEqual(len(win.toolBars()), 1)
        self.assertIs(win.toolBar(0), tb)
        self.assertTrue(win._toolBarContainer.isVisible())
        act.trigger()
        self.assertEqual(triggered, [True])

        # Central widget
        center = QLabel("Main Workspace")
        win.setCentralWidget(center)
        self.assertIs(win.centralWidget(), center)

        # Status bar
        msgs = []
        win.statusMessageChanged.connect(msgs.append)
        win.showStatusMessage("Ready")
        self.assertEqual(win.statusBar().currentMessage(), "Ready")
        self.assertEqual(msgs[-1], "Ready")

        img_light = win.grab().toImage()
        self.assertFalse(img_light.isNull())
        setTheme(Theme.DARK)
        QApplication.processEvents()
        img_dark = win.grab().toImage()
        self.assertNotEqual(img_light, img_dark)

        detached = win.takeCentralWidget()
        self.assertIs(detached, center)
        self.assertIsNone(win.centralWidget())
        win.removeToolBar(tb)
        self.assertEqual(len(win.toolBars()), 0)
        self.assertFalse(win._toolBarContainer.isVisible())

        center.deleteLater()
        tb.deleteLater()
        win.deleteLater()


if __name__ == "__main__":
    unittest.main()
