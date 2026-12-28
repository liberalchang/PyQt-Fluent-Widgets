# coding:utf-8
"""Unit tests for RoundTabBar, RoundTabWidget, and LiteFilter controls."""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.icon import FluentIcon
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.widgets.views_filters import (
    ExclusiveLiteFilter,
    MultiSelectionLiteFilter,
    OutlinedExclusiveLiteFilter,
    OutlinedMultiSelectionLiteFilter,
)
from qfluentwidgets.components.widgets.views_tabs import RoundTabBar, RoundTabWidget

app = QApplication.instance() or QApplication(sys.argv)


class TestRoundTabs(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)

    def test_round_tab_bar_crud_and_sync(self):
        bar = RoundTabBar()
        bar.resize(480, 48)
        changed = []
        closed = []
        bar.currentChanged.connect(changed.append)
        bar.tabCloseRequested.connect(closed.append)

        bar.addTab("t1", "Tab 1", FluentIcon.HOME)
        bar.addTab("t2", "Tab 2")
        bar.insertTab(1, "t1b", "Tab 1B")
        self.assertEqual(bar.count(), 3)
        self.assertEqual(bar.currentIndex(), 0)
        self.assertEqual(bar.tabText(1), "Tab 1B")
        self.assertTrue(bar.isTabVisible(0))

        with self.assertRaises(ValueError):
            bar.addTab("t1", "Duplicate")

        bar.setCurrentIndex(2)
        self.assertEqual(bar.currentIndex(), 2)
        bar.setTabBorderRadius(12)
        self.assertEqual(bar.tabBorderRadius(), 12)
        bar.setTabSpacing(10)
        self.assertEqual(bar.tabSpacing(), 10)

        # Trigger close button on tab 1
        bar.tabItem(1).closeButton.click()
        self.assertEqual(closed, [1])

        # Removing tab before current shifts current down
        bar.removeTab(0)
        self.assertEqual(bar.count(), 2)
        self.assertEqual(bar.currentIndex(), 1)

        # Removing current tab selects nearest valid
        bar.removeTab(1)
        self.assertEqual(bar.count(), 1)
        self.assertEqual(bar.currentIndex(), 0)

        # Removing last tab sets current to -1 and emits -1
        bar.removeTab(0)
        self.assertEqual(bar.count(), 0)
        self.assertEqual(bar.currentIndex(), -1)
        self.assertEqual(changed[-1], -1)

        bar.deleteLater()

    def test_round_tab_bar_visibility_keyboard_and_render(self):
        bar = RoundTabBar()
        bar.resize(500, 48)
        bar.addTab("a", "Alpha")
        bar.addTab("b", "Beta")
        bar.addTab("c", "Gamma")
        bar.show()
        QApplication.processEvents()

        # Keyboard navigation skipping disabled tab
        bar.setTabEnabled(1, False)
        bar.tabItem(0).setFocus()
        QTest.keyClick(bar.tabItem(0), Qt.Key_Right)
        self.assertEqual(bar.currentIndex(), 2)
        QTest.keyClick(bar.tabItem(2), Qt.Key_Home)
        self.assertEqual(bar.currentIndex(), 0)
        QTest.keyClick(bar.tabItem(0), Qt.Key_End)
        self.assertEqual(bar.currentIndex(), 2)

        # Ctrl+W emits tabCloseRequested
        closed = []
        bar.tabCloseRequested.connect(closed.append)
        QTest.keyClick(bar.tabItem(2), Qt.Key_W, Qt.ControlModifier)
        self.assertEqual(closed, [2])

        # Hiding active tab moves current
        bar.setTabEnabled(1, True)
        bar.setTabVisible(2, False)
        self.assertFalse(bar.isTabVisible(2))
        self.assertNotEqual(bar.currentIndex(), 2)

        # Render light and dark
        img_light = bar.grab().toImage()
        self.assertFalse(img_light.isNull())
        setTheme(Theme.DARK)
        QApplication.processEvents()
        img_dark = bar.grab().toImage()
        self.assertFalse(img_dark.isNull())
        self.assertNotEqual(img_light, img_dark)

        bar.clear()
        self.assertEqual(bar.count(), 0)
        self.assertEqual(bar.currentIndex(), -1)
        bar.deleteLater()

    def test_round_tab_widget_switch_and_close_sync(self):
        tw = RoundTabWidget(autoClose=True)
        tw.resize(520, 260)
        p1, p2, p3 = QLabel("P1"), QLabel("P2"), QLabel("P3")
        tw.addTab(p1, "One", FluentIcon.HOME, routeKey="r1")
        tw.addPage(p2, "Two", routeKey="r2")
        tw.insertTab(1, p3, "Mid", routeKey="r3")
        tw.show()
        QApplication.processEvents()

        self.assertEqual(tw.count(), 3)
        self.assertEqual(tw.tabBar.count(), 3)
        self.assertIs(tw.currentWidget(), p1)
        self.assertEqual(tw.insertTab(-1, p1, "Dup"), -1)

        tw.setCurrentWidget(p2)
        self.assertEqual(tw.currentIndex(), 2)
        self.assertEqual(tw.tabBar.currentIndex(), 2)
        self.assertIs(tw.currentWidget(), p2)

        # Close active tab via closeButton (autoClose=True)
        closed = []
        tw.tabCloseRequested.connect(closed.append)
        tw.tabBar.tabItem(2).closeButton.click()
        self.assertEqual(closed, [2])
        self.assertEqual(tw.count(), 2)
        self.assertEqual(tw.tabBar.count(), 2)
        self.assertEqual(tw.currentIndex(), tw.tabBar.currentIndex())
        self.assertIs(tw.currentWidget(), p3)

        # Clear sync
        tw.clear()
        self.assertEqual(tw.count(), 0)
        self.assertEqual(tw.tabBar.count(), 0)
        self.assertEqual(tw.currentIndex(), -1)

        tw.deleteLater()


class TestLiteFilters(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)

    def test_exclusive_lite_filter(self):
        f = ExclusiveLiteFilter(["All", ("Docs", "doc"), ("Code", FluentIcon.CODE, "code")], deselectable=True)
        f.resize(400, 60)
        f.show()
        QApplication.processEvents()

        changed = []
        sel_changed = []
        f.currentChanged.connect(changed.append)
        f.selectionChanged.connect(sel_changed.append)

        self.assertEqual(f.count(), 3)
        self.assertEqual(f.currentIndex(), -1)

        f.setCurrentIndex(1)
        self.assertEqual(f.currentText(), "Docs")
        self.assertEqual(f.currentData(), "doc")
        self.assertEqual(changed, [1])
        self.assertEqual(sel_changed[-1], ["Docs"])

        # Keyboard arrows + Space skipping disabled item
        f.setItemEnabled(0, False)
        f.buttonAt(1).setFocus()
        QTest.keyClick(f.buttonAt(1), Qt.Key_Right)
        self.assertIs(QApplication.focusWidget(), f.buttonAt(2))
        QTest.keyClick(f.buttonAt(2), Qt.Key_Space)
        self.assertEqual(f.currentIndex(), 2)
        self.assertEqual(f.currentData(), "code")

        # Clicking active item deselects when deselectable=True
        QTest.keyClick(f.buttonAt(2), Qt.Key_Return)
        self.assertEqual(f.currentIndex(), -1)
        self.assertEqual(f.selectedTexts(), [])

        # Non-deselectable keeps selection
        f.setDeselectable(False)
        f.setCurrentText("Docs")
        f.buttonAt(1).click()
        self.assertEqual(f.currentIndex(), 1)

        f.removeItem(1)
        self.assertEqual(f.currentIndex(), -1)
        f.deleteLater()

    def test_multi_selection_lite_filter(self):
        f = MultiSelectionLiteFilter(["Python", "Qt", "C++", "Rust"])
        f.resize(420, 60)
        f.show()
        QApplication.processEvents()

        toggled = []
        sel_changed = []
        f.itemToggled.connect(lambda idx, state: toggled.append((idx, state)))
        f.selectionChanged.connect(sel_changed.append)

        f.setSelectedTexts(["Python", "Rust"])
        self.assertEqual(f.selectedIndexes(), [0, 3])
        self.assertTrue(f.isItemSelected(0))
        self.assertFalse(f.isItemSelected(1))

        # Toggle via keyboard
        f.buttonAt(1).setFocus()
        QTest.keyClick(f.buttonAt(1), Qt.Key_Space)
        self.assertEqual(f.selectedIndexes(), [0, 1, 3])
        self.assertIn((1, True), toggled)

        # Home/End + selectAll/clear
        f.setItemEnabled(2, False)
        f.selectAll()
        self.assertEqual(f.selectedIndexes(), [0, 1, 3])
        f.clearSelection()
        self.assertEqual(f.selectedIndexes(), [])

        f.deleteLater()

    def test_outlined_variants_distinct_visuals_and_theme(self):
        filled_ex = ExclusiveLiteFilter(["A", "B", "C"])
        outlined_ex = OutlinedExclusiveLiteFilter(["A", "B", "C"])
        filled_mu = MultiSelectionLiteFilter(["X", "Y", "Z"])
        outlined_mu = OutlinedMultiSelectionLiteFilter(["X", "Y", "Z"])

        for w in (filled_ex, outlined_ex, filled_mu, outlined_mu):
            w.resize(260, 48)
            w.show()
        filled_ex.setCurrentIndex(1)
        outlined_ex.setCurrentIndex(1)
        filled_mu.setSelectedIndexes([0, 2])
        outlined_mu.setSelectedIndexes([0, 2])
        QApplication.processEvents()

        self.assertFalse(filled_ex.isOutlined())
        self.assertTrue(outlined_ex.isOutlined())
        self.assertFalse(filled_mu.isOutlined())
        self.assertTrue(outlined_mu.isOutlined())

        self.assertNotEqual(filled_ex.grab().toImage(), outlined_ex.grab().toImage())
        self.assertNotEqual(filled_mu.grab().toImage(), outlined_mu.grab().toImage())

        setTheme(Theme.DARK)
        QApplication.processEvents()
        self.assertFalse(outlined_ex.grab().toImage().isNull())
        self.assertFalse(outlined_mu.grab().toImage().isNull())

        for w in (filled_ex, outlined_ex, filled_mu, outlined_mu):
            w.deleteLater()


if __name__ == "__main__":
    unittest.main()
