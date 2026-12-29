"""M19 deterministic behavior and sizing-work tests for batched menu sizing."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QSize, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QListWidgetItem
from shiboken6 import isValid

from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.components.widgets import inputs_combos as inputs_combos_mod
from qfluentwidgets.components.widgets import menu as menu_mod
from qfluentwidgets.components.widgets.inputs_combos import MultiSelectionComboBox
from qfluentwidgets.components.widgets.menu import (
    MenuActionListWidget,
    MenuAnimationType,
    RoundMenu,
)


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


def _make_item(text: str, h: int = 33, w: int = 80) -> QListWidgetItem:
    item = QListWidgetItem(text)
    item.setSizeHint(QSize(w, h))
    return item


def _solid_icon(color: str = "#ff5500") -> QIcon:
    pm = QPixmap(16, 16)
    pm.fill(QColor(color))
    return QIcon(pm)


class TestM19MenuBatchSizing(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def tearDown(self) -> None:
        _flush()

    def test_batch_updates_defers_single_and_nested_calls(self) -> None:
        view = MenuActionListWidget()
        try:
            with patch.object(view, "adjustSize", wraps=view.adjustSize) as spy:
                # Empty batch does not trigger adjustSize.
                with view._batchUpdates():
                    pass
                self.assertEqual(spy.call_count, 0)
                self.assertEqual(view._batchDepth, 0)
                self.assertFalse(view._pendingAdjust)

                # Nested batches defer until outermost exit and adjust once.
                with view._batchUpdates():
                    view.addItem(_make_item("a", 30, 90))
                    with view._batchUpdates():
                        view.insertItem(0, _make_item("b", 30, 120))
                        with view._batchUpdates(adjustOnExit=False):
                            view.addItem(_make_item("c", 30, 100))
                            view.setMaxVisibleItems(2)
                            view.setItemHeight(32)
                        self.assertEqual(spy.call_count, 0)
                    taken = view.takeItem(0)
                    self.assertEqual(taken.text(), "b")
                    self.assertEqual(spy.call_count, 0)

                self.assertEqual(spy.call_count, 1)
                self.assertEqual(view._batchDepth, 0)
                self.assertFalse(view._pendingAdjust)
                m = view.viewportMargins()
                # 2 visible items of height 32: min(-1 + 2*32, 2*32) + mt + mb + 3 = 78
                expected_h = (-1 + 2 * 32) + m.top() + m.bottom() + 3
                self.assertEqual(view.height(), expected_h)
        finally:
            view.deleteLater()
            _flush()

    def test_batch_updates_exception_safety(self) -> None:
        view = MenuActionListWidget()
        try:
            with patch.object(view, "adjustSize", wraps=view.adjustSize) as spy:
                # Inner exception caught inside outer keeps deferring.
                with view._batchUpdates():
                    view.addItem(_make_item("a", 30, 100))
                    with self.assertRaisesRegex(RuntimeError, "inner"), view._batchUpdates():
                        view.addItem(_make_item("b", 30, 110))
                        raise RuntimeError("inner")
                    self.assertEqual(spy.call_count, 0)
                    self.assertEqual(view._batchDepth, 1)
                    self.assertTrue(view._pendingAdjust)

                self.assertEqual(spy.call_count, 1)
                self.assertEqual(view._batchDepth, 0)
                self.assertFalse(view._pendingAdjust)
                self.assertEqual(view.count(), 2)

                # Uncaught exception with adjustOnExit=False still resets & resizes.
                spy.reset_mock()
                with self.assertRaisesRegex(RuntimeError, "outer"), view._batchUpdates(adjustOnExit=False):
                    view.addItem(_make_item("c", 30, 150))
                    raise RuntimeError("outer")

                self.assertEqual(spy.call_count, 1)
                self.assertEqual(view._batchDepth, 0)
                self.assertFalse(view._pendingAdjust)
                self.assertEqual(view.count(), 3)
                m = view.viewportMargins()
                self.assertEqual(view.width(), 150 + m.left() + m.right() + 2)
        finally:
            view.deleteLater()
            _flush()

    def test_batch_updates_respects_adjust_on_exit_false_suppress_and_explicit_adjust(self) -> None:
        view = MenuActionListWidget()
        try:
            with patch.object(view, "adjustSize", wraps=view.adjustSize) as spy:
                with view._batchUpdates(adjustOnExit=False):
                    view.addItem(_make_item("a"))
                self.assertEqual(spy.call_count, 0)
                self.assertFalse(view._pendingAdjust)

                # External _suppressAdjust flag is still respected on exit.
                view._suppressAdjust = True
                with view._batchUpdates(adjustOnExit=True):
                    view.addItem(_make_item("b"))
                self.assertEqual(spy.call_count, 0)
                view._suppressAdjust = False

                # Explicit adjustSize inside a batch clears pending so exit skips duplicate work.
                with view._batchUpdates(adjustOnExit=True):
                    view.addItem(_make_item("c"))
                    view.adjustSize()
                    self.assertEqual(spy.call_count, 1)
                self.assertEqual(spy.call_count, 1)
                self.assertFalse(view._pendingAdjust)
        finally:
            view.deleteLater()
            _flush()

    def test_adjust_size_geometry_parity_empty_hidden_and_capped(self) -> None:
        view = MenuActionListWidget()
        try:
            m = view.viewportMargins()
            # Empty list matches historical QSize(-1, -1) arithmetic.
            view.adjustSize()
            self.assertEqual(view.width(), max(m.left() + m.right() + 1, view.minimumWidth()))
            self.assertEqual(view.height(), m.top() + m.bottom() + 2)

            # All-hidden items behave like empty.
            hidden = _make_item("hidden", 33, 200)
            view.addItem(hidden)
            hidden.setHidden(True)
            view.adjustSize()
            self.assertEqual(view.width(), max(m.left() + m.right() + 1, view.minimumWidth()))
            self.assertEqual(view.height(), m.top() + m.bottom() + 2)

            # Mix of visible and hidden items + maxVisibleItems cap.
            view.setMinimumWidth(140)
            with view._batchUpdates():
                view.setItemHeight(33)
                for i in range(10):
                    it = _make_item(f"item-{i}", 33, 90)
                    view.addItem(it)
                    if i % 2 == 0:
                        it.setHidden(True)
                view.setMaxVisibleItems(3)

            self.assertEqual(view.width(), 140)
            self.assertEqual(view.height(), 3 * 33 + m.top() + m.bottom() + 3)

            # Fewer visible items than cap sizes to visible items only.
            view.setMaxVisibleItems(20)
            # 5 visible items of height 33: (-1 + 5*33) + mt + mb + 3
            self.assertEqual(view.height(), (-1 + 5 * 33) + m.top() + m.bottom() + 3)
        finally:
            view.deleteLater()
            _flush()

    def test_round_menu_batch_actions_insert_clear_and_exception(self) -> None:
        menu = RoundMenu("Batch")
        try:
            actions = [QAction(f"Action {i}", menu) for i in range(40)]
            with patch.object(menu.view, "adjustSize", wraps=menu.view.adjustSize) as spy:
                menu.addActions(actions)
                self.assertEqual(spy.call_count, 1)
                self.assertEqual(menu.view.count(), 40)

                spy.reset_mock()
                extra = [QAction(f"Extra {i}", menu) for i in range(10)]
                menu.insertActions(actions[0], extra)
                self.assertEqual(spy.call_count, 1)
                self.assertEqual(menu.view.count(), 50)
                self.assertEqual(menu.view.item(0).text(), "Extra 0")

                # Nested inside view._batchUpdates defers clear & addActions until outer exit.
                spy.reset_mock()
                with menu.view._batchUpdates():
                    menu.clear()
                    menu.addActions([QAction(f"New {i}", menu) for i in range(15)])
                    self.assertEqual(spy.call_count, 0)
                self.assertEqual(spy.call_count, 1)
                self.assertEqual(menu.view.count(), 15)
                margins = menu.layout().contentsMargins()
                self.assertEqual(menu.height(), menu.view.height() + margins.top() + margins.bottom())

                # Exception during addActions resets both batch depths.
                spy.reset_mock()
                orig_add = menu.addAction
                calls = 0

                def _boom(act):
                    nonlocal calls
                    calls += 1
                    if calls == 4:
                        raise RuntimeError("boom")
                    return orig_add(act)

                with patch.object(menu, "addAction", side_effect=_boom), self.assertRaisesRegex(RuntimeError, "boom"):
                    menu.addActions([QAction(f"Fail {i}", menu) for i in range(6)])

                self.assertEqual(menu._batchDepth, 0)
                self.assertEqual(menu.view._batchDepth, 0)
                self.assertFalse(menu.view._pendingAdjust)
                self.assertEqual(spy.call_count, 1)
                self.assertEqual(menu.view.count(), 18)
        finally:
            menu.close()
            menu.deleteLater()
            _flush()

    def test_multi_selection_combo_1000_items_behavior_and_sizing_work(self) -> None:
        combo = MultiSelectionComboBox()
        combo.setPlaceholderText("Select items")
        combo.setMaxVisibleItems(8)
        combo.resize(180, 33)
        combo.move(100, 100)

        custom_icon = _solid_icon("#3388ff")
        for i in range(1000):
            if i == 0:
                combo.addItem(f"Item {i}", icon=custom_icon, userData=i, checked=True)
            elif i == 1:
                combo.addItem(f"Item {i}", icon=FIF.ADD, userData=i)
            elif i in (500, 999):
                combo.addItem(f"Item {i}", userData=i, checked=True)
            else:
                combo.addItem(f"Item {i}", userData=i)
        combo.setItemEnabled(2, False)
        combo.setItemEnabled(501, False)

        combo.show()
        _flush()

        adjust_calls = []
        orig_adjust = MenuActionListWidget.adjustSize

        def _counting_adjust(self_view, *args, **kwargs):
            adjust_calls.append((self_view.count(), kwargs.get("aniType", args[1] if len(args) > 1 else MenuAnimationType.NONE)))
            return orig_adjust(self_view, *args, **kwargs)

        try:
            with patch.object(MenuActionListWidget, "adjustSize", _counting_adjust):
                combo.showPopup()
                _flush()

            menu = combo._dropMenu
            self.assertIsNotNone(menu)
            view = menu.view
            self.assertEqual(view.count(), 1000)

            # Only 2 sizing passes with 1000 items (width before anchor + exec with pos/aniType),
            # not O(N) per-item passes.
            self.assertFalse(any(0 < count < 1000 for count, _ in adjust_calls))
            full_passes = [c for c in adjust_calls if c[0] == 1000]
            self.assertLessEqual(len(full_passes), 2, f"Too many adjustSize passes: {adjust_calls}")

            # Layout and maxVisibleItems height cap.
            vm = view.viewportMargins()
            mm = menu.layout().contentsMargins()
            expected_view_h = 8 * 33 + vm.top() + vm.bottom() + 3
            self.assertEqual(view.height(), expected_view_h)
            self.assertGreaterEqual(view.width(), combo.width())
            self.assertEqual(menu.width(), view.width() + mm.left() + mm.right())
            self.assertEqual(menu.height(), view.height() + mm.top() + mm.bottom())

            # Scrollbar range covers all 1000 rows and can scroll to the end.
            vbar = view.verticalScrollBar()
            self.assertGreater(vbar.maximum(), 0)
            view.scrollToItem(view.item(999))
            _flush()
            self.assertGreater(vbar.value(), 0)

            # Icons preserved where supplied, null where omitted.
            self.assertFalse(view.item(0).icon().isNull())
            self.assertFalse(view.item(1).icon().isNull())
            self.assertTrue(view.item(2).icon().isNull())
            self.assertTrue(view.item(999).icon().isNull())

            # Check states and enabled flags.
            self.assertEqual(view.item(0).checkState(), Qt.CheckState.Checked)
            self.assertEqual(view.item(500).checkState(), Qt.CheckState.Checked)
            self.assertEqual(view.item(999).checkState(), Qt.CheckState.Checked)
            self.assertEqual(view.item(1).checkState(), Qt.CheckState.Unchecked)
            self.assertFalse(bool(view.item(2).flags() & Qt.ItemFlag.ItemIsEnabled))
            self.assertFalse(bool(view.item(501).flags() & Qt.ItemFlag.ItemIsEnabled))

            # Click row 1 to toggle selection on; click disabled row 2 (ignored).
            view.scrollToItem(view.item(1))
            _flush()
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=view.visualItemRect(view.item(1)).center())
            _flush()
            self.assertEqual(combo.selectedIndices(), [0, 1, 500, 999])
            self.assertEqual(view.item(1).checkState(), Qt.CheckState.Checked)

            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=view.visualItemRect(view.item(2)).center())
            _flush()
            self.assertEqual(combo.selectedIndices(), [0, 1, 500, 999])

            # addItems while popup is open batches adjustSize instead of O(N^2).
            adjust_calls.clear()
            combo.addItems([f"Added {i}" for i in range(200)])
            _flush()
            self.assertEqual(view.count(), 1200)
            self.assertLessEqual(len(adjust_calls), 2, f"Unbatched addItems adjustSize calls: {adjust_calls}")

            # Repeated open/close cycles clean up cleanly and preserve selection.
            for _ in range(4):
                old_menu = combo._dropMenu
                old_menu.close()
                _flush()
                self.assertIsNone(combo._dropMenu)
                self.assertFalse(isValid(old_menu))

                combo.showPopup()
                _flush()
                self.assertIsNotNone(combo._dropMenu)
                self.assertEqual(combo._dropMenu.view.count(), 1200)
                self.assertEqual(combo._dropMenu.view.item(1).checkState(), Qt.CheckState.Checked)
                self.assertEqual(combo._dropMenu.view.item(999).checkState(), Qt.CheckState.Checked)
                self.assertFalse(combo._dropMenu.view.item(0).icon().isNull())
                self.assertFalse(combo._dropMenu.view.item(1).icon().isNull())

            combo._closePopupMenu()
            _flush()
            self.assertIsNone(combo._dropMenu)
        finally:
            combo._closePopupMenu()
            combo.close()
            combo.deleteLater()
            _flush()

    def test_multi_selection_combo_show_popup_exception_cleans_up(self) -> None:
        combo = MultiSelectionComboBox()
        combo.addItems([f"Row {i}" for i in range(20)])
        combo.show()
        _flush()
        orig_create = combo._createMenuListItem
        calls = 0

        def _failing_create(item, checked):
            nonlocal calls
            calls += 1
            if calls == 5:
                raise RuntimeError("create failed")
            return orig_create(item, checked)

        try:
            with patch.object(combo, "_createMenuListItem", side_effect=_failing_create), self.assertRaisesRegex(
                RuntimeError, "create failed"
            ):
                combo.showPopup()
            _flush()
            self.assertIsNone(combo._dropMenu)

            # Subsequent popup opens cleanly.
            combo.showPopup()
            _flush()
            self.assertIsNotNone(combo._dropMenu)
            self.assertEqual(combo._dropMenu.view.count(), 20)
            self.assertEqual(combo._dropMenu.view._batchDepth, 0)
        finally:
            combo._closePopupMenu()
            combo.close()
            combo.deleteLater()
            _flush()

    def test_no_new_public_exports(self) -> None:
        for name in ("_batchUpdates", "_isAdjustSuppressed", "_requestAdjustSize"):
            self.assertNotIn(name, menu_mod.__all__)
        self.assertFalse(hasattr(inputs_combos_mod, "__all__") and any(n.startswith("_") for n in inputs_combos_mod.__all__))


if __name__ == "__main__":
    unittest.main()
