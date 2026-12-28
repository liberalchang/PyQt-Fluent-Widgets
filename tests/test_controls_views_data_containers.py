# coding:utf-8
"""Unit tests for list/table view variants, NoInternetStatusWidget, and ToolBox."""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QStyleOptionViewItem,
    QTableWidgetItem,
)

from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.icon import FluentIcon
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.widgets.views_containers import (
    NoInternetStatusWidget,
    ToolBox,
)
from qfluentwidgets.components.widgets.views_data import (
    BADGE_ROLE,
    CATEGORY_ROLE,
    SUBTITLE_ROLE,
    CategoryCardListView,
    CategoryCardListWidget,
    GridTableView,
    GridTableWidget,
    LineTableView,
    LineTableWidget,
    RoundListView,
    RoundListWidget,
    RoundTableView,
    RoundTableWidget,
    TransparentRoundListView,
    TransparentRoundListWidget,
)

app = QApplication.instance() or QApplication(sys.argv)


def _make_list_model():
    model = QStandardItemModel()
    for i, text in enumerate(("Alpha", "Beta", "Gamma")):
        item = QStandardItem(text)
        item.setEditable(True)
        item.setData(f"Subtitle {i}", SUBTITLE_ROLE)
        if i == 0:
            item.setData("Group A", CATEGORY_ROLE)
            item.setData("New", BADGE_ROLE)
        model.appendRow(item)
    return model


def _make_table_model():
    model = QStandardItemModel(3, 3)
    model.setHorizontalHeaderLabels(["Name", "Role", "Status"])
    rows = [
        ("Alice", "Admin", "Active"),
        ("Bob", "Editor", "Idle"),
        ("Carol", "Viewer", "Active"),
    ]
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            item = QStandardItem(val)
            item.setEditable(True)
            model.setItem(r, c, item)
    return model


class TestListVariants(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)

    def test_list_views_selection_editing_and_visual_distinction(self):
        round_v = RoundListView()
        trans_v = TransparentRoundListView()
        card_v = CategoryCardListView()

        for v in (round_v, trans_v, card_v):
            v.setModel(_make_list_model())
            v.resize(320, 240)
            v.show()
            idx = v.model().index(0, 0)
            v.setCurrentIndex(idx)
        QApplication.processEvents()

        # Selection sync
        for v in (round_v, trans_v, card_v):
            self.assertIn(0, v.delegate.selectedRows)

        # Inline model editing via delegate
        for v in (round_v, trans_v, card_v):
            idx = v.model().index(1, 0)
            opt = QStyleOptionViewItem()
            opt.rect = v.visualRect(idx)
            opt.text = idx.data()
            editor = v.itemDelegate().createEditor(v.viewport(), opt, idx)
            self.assertIsInstance(editor, QLineEdit)
            editor.setText("Edited Beta")
            v.itemDelegate().setModelData(editor, v.model(), idx)
            self.assertEqual(v.model().data(idx), "Edited Beta")
            editor.deleteLater()

        # Visual distinction across variants
        img_round = round_v.grab().toImage()
        img_trans = trans_v.grab().toImage()
        img_card = card_v.grab().toImage()
        self.assertNotEqual(img_round, img_trans)
        self.assertNotEqual(img_round, img_card)
        self.assertNotEqual(img_trans, img_card)

        # Dark theme render
        setTheme(Theme.DARK)
        QApplication.processEvents()
        self.assertNotEqual(img_round, round_v.grab().toImage())
        self.assertFalse(card_v.grab().toImage().isNull())

        for v in (round_v, trans_v, card_v):
            v.deleteLater()

    def test_list_widgets_api_and_editing(self):
        rw = RoundListWidget(radius=12)
        tw = TransparentRoundListWidget(radius=12)
        cw = CategoryCardListWidget()

        self.assertEqual(rw.borderRadius(), 12)
        rw.setBorderRadius(8)
        self.assertEqual(rw.borderRadius(), 8)

        for w in (rw, tw):
            w.resize(300, 200)
            w.addItems(["One", "Two", "Three"])
            item = w.item(0)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
            w.setCurrentRow(0)
            w.show()

        cw.resize(320, 240)
        c1 = cw.addCardItem("Inbox", "3 unread messages", category="Mail", badge="3", icon=FluentIcon.MAIL, editable=True)
        cw.addCardItem("Archive", "Stored items")
        cw.setCurrentItem(c1)
        cw.show()
        QApplication.processEvents()

        self.assertEqual(cw.count(), 2)
        self.assertEqual(c1.data(SUBTITLE_ROLE), "3 unread messages")
        self.assertEqual(c1.data(CATEGORY_ROLE), "Mail")
        self.assertEqual(c1.data(BADGE_ROLE), "3")
        self.assertIn(0, cw.delegate.selectedRows)

        # Delegate editing on CategoryCardListWidget
        idx = cw.model().index(0, 0)
        opt = QStyleOptionViewItem()
        opt.rect = cw.visualRect(idx)
        opt.text = idx.data()
        editor = cw.itemDelegate().createEditor(cw.viewport(), opt, idx)
        editor.setText("Updated Inbox")
        cw.itemDelegate().setModelData(editor, cw.model(), idx)
        self.assertEqual(c1.text(), "Updated Inbox")
        editor.deleteLater()

        self.assertNotEqual(rw.grab().toImage(), tw.grab().toImage())
        self.assertNotEqual(rw.grab().toImage(), cw.grab().toImage())

        for w in (rw, tw, cw):
            w.deleteLater()


class TestTableVariants(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)

    def test_table_views_selection_editing_and_visual_distinction(self):
        rv = RoundTableView()
        lv = LineTableView()
        gv = GridTableView()

        for v in (rv, lv, gv):
            v.setModel(_make_table_model())
            v.resize(420, 220)
            v.show()
            v.selectRow(1)
        QApplication.processEvents()

        self.assertFalse(lv.alternatingRowColors())
        self.assertTrue(gv.alternatingRowColors())
        self.assertTrue(rv.alternatingRowColors())

        for v in (rv, lv, gv):
            self.assertIn(1, v.delegate.selectedRows)
            idx = v.model().index(0, 1)
            opt = QStyleOptionViewItem()
            opt.rect = v.visualRect(idx)
            opt.text = idx.data()
            editor = v.itemDelegate().createEditor(v.viewport(), opt, idx)
            self.assertIsInstance(editor, QLineEdit)
            editor.setText("Owner")
            v.itemDelegate().setModelData(editor, v.model(), idx)
            self.assertEqual(v.model().data(idx), "Owner")
            editor.deleteLater()

        img_round = rv.grab().toImage()
        img_line = lv.grab().toImage()
        img_grid = gv.grab().toImage()
        self.assertNotEqual(img_round, img_line)
        self.assertNotEqual(img_round, img_grid)
        self.assertNotEqual(img_line, img_grid)

        setTheme(Theme.DARK)
        QApplication.processEvents()
        self.assertNotEqual(img_grid, gv.grab().toImage())

        for v in (rv, lv, gv):
            v.deleteLater()

    def test_table_widgets_api_and_editing(self):
        rw = RoundTableWidget(radius=12)
        lw = LineTableWidget()
        gw = GridTableWidget()

        self.assertEqual(rw.borderRadius(), 12)
        rw.setBorderRadius(8)
        self.assertEqual(rw.borderRadius(), 8)

        for w in (rw, lw, gw):
            w.setRowCount(2)
            w.setColumnCount(2)
            w.setHorizontalHeaderLabels(["Key", "Value"])
            w.setItem(0, 0, QTableWidgetItem("Theme"))
            w.setItem(0, 1, QTableWidgetItem("Light"))
            w.setItem(1, 0, QTableWidgetItem("Lang"))
            w.setItem(1, 1, QTableWidgetItem("ZH"))
            w.resize(360, 180)
            w.show()
            w.selectRow(0)
        QApplication.processEvents()

        self.assertNotEqual(rw.grab().toImage(), lw.grab().toImage())
        self.assertNotEqual(lw.grab().toImage(), gw.grab().toImage())

        for w in (rw, lw, gw):
            self.assertIn(0, w.delegate.selectedRows)
            idx = w.model().index(0, 1)
            opt = QStyleOptionViewItem()
            opt.rect = w.visualRect(idx)
            opt.text = idx.data()
            editor = w.itemDelegate().createEditor(w.viewport(), opt, idx)
            editor.setText("Dark")
            w.itemDelegate().setModelData(editor, w.model(), idx)
            self.assertEqual(w.item(0, 1).text(), "Dark")
            editor.deleteLater()
            w.deleteLater()


class TestContainers(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)

    def test_no_internet_status_widget(self):
        w = NoInternetStatusWidget()
        w.resize(420, 320)
        w.show()
        QApplication.processEvents()

        retries = []
        w.retryRequested.connect(lambda: retries.append(True))

        self.assertTrue(w.isRetryButtonVisible())
        w.retryButton().click()
        self.assertEqual(retries, [True])

        w.setRetryText("重新连接")
        self.assertEqual(w.retryText(), "重新连接")
        self.assertEqual(w.retryButton().text(), "重新连接")

        w.setShowRetryButton(False)
        self.assertFalse(w.isRetryButtonVisible())
        w.setShowRetryButton(True)
        self.assertTrue(w.isRetryButtonVisible())

        img_light = w.grab().toImage()
        setTheme(Theme.DARK)
        QApplication.processEvents()
        self.assertNotEqual(img_light, w.grab().toImage())
        w.deleteLater()

    def test_toolbox_exclusive_and_multi_expand(self):
        tb = ToolBox()
        tb.resize(360, 360)
        p1, p2, p3 = QLabel("Content 1"), QLabel("Content 2"), QLabel("Content 3")
        tb.addItem(p1, "Section 1", FluentIcon.HOME)
        tb.addItem(p2, "Section 2", FluentIcon.EDIT)
        tb.insertItem(1, p3, "Section Mid")
        tb.show()
        QApplication.processEvents()

        changed = []
        toggled = []
        tb.currentChanged.connect(changed.append)
        tb.itemToggled.connect(lambda i, state: toggled.append((i, state)))

        self.assertEqual(tb.count(), 3)
        self.assertEqual(tb.currentIndex(), 0)
        self.assertTrue(tb.isExpanded(0))
        self.assertFalse(tb.isExpanded(1))
        self.assertEqual(tb.itemText(1), "Section Mid")
        self.assertEqual(tb.indexOf(p2), 2)

        # Exclusive switch
        tb.setCurrentWidget(p2)
        self.assertFalse(tb.isExpanded(0))
        self.assertTrue(tb.isExpanded(2))
        self.assertEqual(changed[-1], 2)

        # Keyboard navigation & Space toggle
        tb.setItemEnabled(1, False)
        tb.headerAt(0).setFocus()
        QTest.keyClick(tb.headerAt(0), Qt.Key_Down)
        self.assertIs(QApplication.focusWidget(), tb.headerAt(2))
        QTest.keyClick(tb.headerAt(2), Qt.Key_Home)
        self.assertIs(QApplication.focusWidget(), tb.headerAt(0))
        QTest.keyClick(tb.headerAt(0), Qt.Key_Space)
        self.assertEqual(tb.currentIndex(), 0)

        # Multi-expand mode
        tb.setMultipleExpand(True)
        self.assertTrue(tb.isMultipleExpand())
        tb.setExpanded(2, True)
        self.assertTrue(tb.isExpanded(0))
        self.assertTrue(tb.isExpanded(2))

        # Switching back to exclusive collapses others
        tb.setMultipleExpand(False)
        self.assertTrue(tb.isExpanded(2))
        self.assertFalse(tb.isExpanded(0))

        # Removal & clear
        tb.removeItem(2)
        self.assertEqual(tb.count(), 2)
        self.assertEqual(tb.currentIndex(), 1)
        self.assertFalse(tb.grab().toImage().isNull())

        tb.clear()
        self.assertEqual(tb.count(), 0)
        self.assertEqual(tb.currentIndex(), -1)
        tb.deleteLater()


if __name__ == "__main__":
    unittest.main()
