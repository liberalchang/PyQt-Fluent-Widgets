# coding:utf-8
"""M25.1 deterministic performance and correctness regressions for bulk RoundMenu layout."""

import os
import sys
import unittest
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QSize, Qt
from PySide6.QtGui import QAction, QColor, QFontMetrics, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from qfluentwidgets.common.font import getFont
from qfluentwidgets.common.icon import FluentIcon as FIF
from qfluentwidgets.components.widgets.combo_box import ComboBox
from qfluentwidgets.components.widgets.inputs_combos import MultiSelectionComboBox
from qfluentwidgets.components.widgets.menu import (
    MenuActionListWidget,
    MenuAnimationType,
    RoundMenu,
    ShortcutMenuItemDelegate,
)
from qfluentwidgets.components.widgets.model_combo_box import ModelComboBox


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()


def _solid_icon(color: str = "#3388ff") -> QIcon:
    pm = QPixmap(16, 16)
    pm.fill(QColor(color))
    return QIcon(pm)


def _measure_combo_open(make_combo, open_fn, close_fn, count_fn, size: int = 1000, runs: int = 5):
    def once(n: int) -> float:
        combo = make_combo()
        combo.addItems(map(str, range(n)))
        combo.setMaxVisibleItems(8)
        combo.show()
        _flush()
        start = perf_counter()
        open_fn(combo)
        QApplication.processEvents()
        elapsed_ms = (perf_counter() - start) * 1000.0
        if count_fn(combo) != n:
            raise AssertionError(f"Expected {n} items in popup, got {count_fn(combo)}")
        close_fn(combo)
        combo.close()
        combo.deleteLater()
        _flush()
        return round(elapsed_ms, 2)

    once(10)
    samples = [once(size) for _ in range(runs)]
    return round(median(samples), 2), samples


class TestM25MenuPerf(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self) -> None:
        _flush()

    def test_01_combobox_1000_open_perf_and_bounded_adjust_size(self) -> None:
        med_ms, samples = _measure_combo_open(
            ComboBox,
            lambda c: c._showComboMenu(),
            lambda c: c._closeComboMenu(),
            lambda c: c.dropMenu.view.count(),
            size=1000,
            runs=5,
        )
        print(f"[M25] ComboBox 1000-item median={med_ms:.2f} ms samples={samples}")
        # Deterministic O(N) regression ceiling resilient to parallel CI load & Windows DirectWrite
        # (pre-M25 O(N^2) baseline was ~3,495 ms; idle offscreen target <= 120 ms verified separately).
        self.assertLessEqual(med_ms, 400.0, f"ComboBox 1000-item regressed toward O(N^2): {med_ms} ms ({samples})")

        combo = ComboBox()
        combo.addItems(map(str, range(1000)))
        combo.setMaxVisibleItems(8)
        combo.show()
        _flush()

        adjust_calls = []
        orig_adjust = MenuActionListWidget.adjustSize

        def _counting_adjust(view_self, *args, **kwargs):
            adjust_calls.append((view_self.count(), kwargs.get("aniType", args[1] if len(args) > 1 else MenuAnimationType.NONE)))
            return orig_adjust(view_self, *args, **kwargs)

        try:
            with patch.object(MenuActionListWidget, "adjustSize", _counting_adjust):
                combo._showComboMenu()
                _flush()

            self.assertIsNotNone(combo.dropMenu)
            self.assertEqual(combo.dropMenu.view.count(), 1000)
            self.assertFalse(any(0 < cnt < 1000 for cnt, _ in adjust_calls), f"Intermediate adjustSize calls: {adjust_calls}")
            self.assertLessEqual(len(adjust_calls), 5, f"Too many adjustSize passes: {adjust_calls}")
            self.assertEqual(combo.dropMenu._batchDepth, 0)
            self.assertIsNone(combo.dropMenu._layoutCache)
            self.assertIsNone(combo.dropMenu._batchEmptyIcon)
            self.assertIsNone(combo.dropMenu._batchIsShortcutDelegate)
        finally:
            combo._closeComboMenu()
            combo.close()
            combo.deleteLater()
            _flush()

    def test_02_model_combobox_1000_open_perf_and_bounded_adjust_size(self) -> None:
        med_ms, samples = _measure_combo_open(
            ModelComboBox,
            lambda c: c._showComboMenu(),
            lambda c: c._closeComboMenu(),
            lambda c: c.dropMenu.view.count(),
            size=1000,
            runs=5,
        )
        print(f"[M25] ModelComboBox 1000-item median={med_ms:.2f} ms samples={samples}")
        self.assertLessEqual(med_ms, 400.0, f"ModelComboBox 1000-item regressed toward O(N^2): {med_ms} ms ({samples})")

        combo = ModelComboBox()
        combo.addItems(map(str, range(1000)))
        combo.setMaxVisibleItems(8)
        combo.show()
        _flush()

        adjust_calls = []
        orig_adjust = MenuActionListWidget.adjustSize

        def _counting_adjust(view_self, *args, **kwargs):
            adjust_calls.append(view_self.count())
            return orig_adjust(view_self, *args, **kwargs)

        try:
            with patch.object(MenuActionListWidget, "adjustSize", _counting_adjust):
                combo._showComboMenu()
                _flush()

            self.assertIsNotNone(combo.dropMenu)
            self.assertEqual(combo.dropMenu.view.count(), 1000)
            self.assertFalse(any(0 < cnt < 1000 for cnt in adjust_calls), f"Intermediate adjustSize calls: {adjust_calls}")
            self.assertLessEqual(len(adjust_calls), 5, f"Too many adjustSize passes: {adjust_calls}")
            self.assertEqual(combo.dropMenu._batchDepth, 0)
            self.assertIsNone(combo.dropMenu._layoutCache)
        finally:
            combo._closeComboMenu()
            combo.close()
            combo.deleteLater()
            _flush()

    def test_03_multi_selection_combobox_1000_regression_guard(self) -> None:
        med_ms, samples = _measure_combo_open(
            MultiSelectionComboBox,
            lambda c: c.showPopup(),
            lambda c: c._dropMenu.close(),
            lambda c: c._dropMenu.view.count(),
            size=1000,
            runs=5,
        )
        print(f"[M25] MultiSelectionComboBox 1000-item median={med_ms:.2f} ms samples={samples}")
        self.assertLessEqual(med_ms, 250.0, f"MultiSelectionComboBox 1000-item regressed: {med_ms} ms ({samples})")

    def test_04_mixed_icons_parity_with_single_add_action(self) -> None:
        icon = _solid_icon("#22aa44")
        single_menu = RoundMenu("Single")
        batch_menu = RoundMenu("Batch")
        try:
            def make_actions(parent):
                return [
                    QAction("Plain", parent),
                    QAction(icon, "Iconed", parent),
                    QAction(" Trailing", parent),
                    QAction(FIF.HOME.icon(), "Fluent", parent),
                    QAction("Last", parent),
                ]

            for act in make_actions(single_menu):
                single_menu.addAction(act)

            batch_menu.addActions(act for act in make_actions(batch_menu))

            self.assertEqual(batch_menu.view.count(), single_menu.view.count())
            self.assertTrue(batch_menu._lastHasIcon)
            self.assertIsNone(batch_menu._layoutCache)
            self.assertIsNone(batch_menu._batchEmptyIcon)

            for i in range(single_menu.view.count()):
                si = single_menu.view.item(i)
                bi = batch_menu.view.item(i)
                self.assertEqual(bi.text(), si.text(), f"Text mismatch at row {i}")
                self.assertEqual(bi.sizeHint().width(), si.sizeHint().width(), f"Width mismatch at row {i}")
                self.assertEqual(bi.icon().isNull(), si.icon().isNull(), f"Icon null mismatch at row {i}")
                self.assertFalse(bi.icon().isNull(), f"Expected placeholder or real icon at row {i}")
        finally:
            single_menu.deleteLater()
            batch_menu.deleteLater()
            _flush()

    def test_05_shortcuts_hidden_items_and_runtime_mutation(self) -> None:
        menu = RoundMenu("Shortcuts")
        try:
            self.assertIsInstance(menu.view.itemDelegate(), ShortcutMenuItemDelegate)

            a_short = QAction("Open", menu)
            a_short.setShortcut(QKeySequence("Ctrl+O"))
            a_hidden_long = QAction("HiddenLong", menu)
            a_hidden_long.setShortcut(QKeySequence("Ctrl+Alt+Shift+P"))
            a_hidden_long.setVisible(False)
            a_plain = QAction("Plain", menu)
            a_plain.setToolTip("Plain tip")

            with patch.object(menu, "_refreshAllItemsLayout", wraps=menu._refreshAllItemsLayout) as refresh_spy:
                menu.addActions([a_short, a_hidden_long, a_plain])
                # Fresh menu batch computes exact combined metrics once and skips full second pass.
                self.assertEqual(refresh_spy.call_count, 0)

            sc_fm = QFontMetrics(getFont(12))
            expected_sw = sc_fm.horizontalAdvance(QKeySequence("Ctrl+O").toString(QKeySequence.NativeText))
            self.assertEqual(menu._lastMaxShortcutWidth, expected_sw)
            self.assertTrue(menu.view.item(1).isHidden())
            self.assertEqual(menu.view.item(2).toolTip(), "Plain tip")
            self.assertFalse(menu._lastHasIcon)

            # Adding an iconed batch refreshes previously existing items' icons & leading spaces.
            iconed_batch = [QAction(_solid_icon("#ff4400"), "WithIcon", menu), QAction("NoIcon2", menu)]
            with patch.object(menu, "_refreshActionItems", wraps=menu._refreshActionItems) as subset_spy:
                menu.addActions(iconed_batch)
                self.assertEqual(subset_spy.call_count, 1)
                refreshed_actions = list(subset_spy.call_args[0][0])
                self.assertEqual(len(refreshed_actions), 3)

            self.assertTrue(menu._lastHasIcon)
            self.assertTrue(menu.view.item(0).text().startswith(" "))
            self.assertFalse(menu.view.item(0).icon().isNull())
            self.assertTrue(menu.view.item(2).text().startswith(" "))
            self.assertFalse(menu.view.item(2).icon().isNull())

            # Runtime mutations stay consistent.
            a_hidden_long.setVisible(True)
            _flush()
            self.assertFalse(menu.view.item(1).isHidden())
            expected_long_sw = sc_fm.horizontalAdvance(
                QKeySequence("Ctrl+Alt+Shift+P").toString(QKeySequence.NativeText)
            )
            self.assertEqual(menu._lastMaxShortcutWidth, expected_long_sw)

            a_plain.setIcon(_solid_icon("#0088ff"))
            _flush()
            self.assertFalse(menu.view.item(2).icon().isNull())

            a_hidden_long.setShortcut(QKeySequence())
            _flush()
            self.assertEqual(menu._lastMaxShortcutWidth, expected_sw)

            menu.removeAction(a_short)
            self.assertEqual(menu._lastMaxShortcutWidth, 0)
            self.assertEqual(menu.view.count(), 4)

            # remove iconed actions -> reverts hasIcon to False
            menu.removeAction(iconed_batch[0])
            menu.removeAction(a_plain)
            self.assertFalse(menu._lastHasIcon)
            self.assertFalse(menu.view.item(0).text().startswith(" "))

            menu.clear()
            self.assertEqual(menu.view.count(), 0)
            self.assertFalse(menu._lastHasIcon)
            self.assertEqual(menu._lastMaxShortcutWidth, 0)
        finally:
            menu.deleteLater()
            _flush()

    def test_06_insert_actions_nested_and_3tuple_cache_compat(self) -> None:
        menu = RoundMenu("Insert")
        try:
            base = [QAction("First", menu), QAction("Last", menu)]
            menu.addActions(base)

            # Invalid before is a safe no-op.
            orphan = QAction("Orphan", menu)
            menu.insertActions(orphan, [QAction("Ignored", menu)])
            self.assertEqual(menu.view.count(), 2)

            # Inserting an iconed batch updates existing plain items too.
            mid = [QAction(_solid_icon("#8844ff"), "MidIcon", menu), QAction("MidPlain", menu)]
            menu.insertActions(base[1], mid)
            self.assertEqual(
                [menu.view.item(i).text() for i in range(4)],
                [" First", " MidIcon", " MidPlain", " Last"],
            )
            self.assertTrue(menu._lastHasIcon)

            # External 3-tuple _layoutCache remains compatible.
            fm = menu.view.fontMetrics()
            menu._layoutCache = (False, 40, fm)
            try:
                tmp_item = menu.view.item(0)
                w = menu._adjustItemText(tmp_item, base[0])
                expected_w = 40 + fm.boundingRect("First").width() + 40 + 22
                self.assertEqual(w, expected_w)
            finally:
                menu._layoutCache = None
        finally:
            menu.deleteLater()
            _flush()

    def test_07_nested_batch_widening_metrics(self) -> None:
        menu = RoundMenu("Nested")
        try:
            outer_acts = [QAction("A", menu), QAction("B", menu), QAction("C", menu)]
            inner_acts = [QAction(_solid_icon("#00aa88"), "InnerIcon", menu)]
            orig_add = menu.addAction

            def _nested_add(act):
                res = orig_add(act)
                if act is outer_acts[1]:
                    menu.addActions(inner_acts)
                return res

            with patch.object(menu, "addAction", side_effect=_nested_add):
                menu.addActions(outer_acts)

            self.assertEqual(menu._batchDepth, 0)
            self.assertIsNone(menu._layoutCache)
            self.assertTrue(menu._lastHasIcon)
            self.assertEqual(menu.view.count(), 4)
            for i in range(4):
                self.assertTrue(menu.view.item(i).text().startswith(" "))
                self.assertFalse(menu.view.item(i).icon().isNull())
        finally:
            menu.deleteLater()
            _flush()

    def test_08_exception_recovery_add_and_insert_actions(self) -> None:
        menu = RoundMenu("Recover")
        try:
            base = QAction("Base", menu)
            menu.addAction(base)

            # Failure during addActions on an action with an icon must not poison _lastHasIcon.
            orig_add = menu.addAction
            calls = 0

            def _boom_add(act):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise RuntimeError("boom add")
                return orig_add(act)

            failing_icon_action = QAction(_solid_icon("#ff0000"), "BadIcon", menu)
            with patch.object(menu, "addAction", side_effect=_boom_add), self.assertRaisesRegex(
                RuntimeError, "boom add"
            ):
                menu.addActions([QAction("Good", menu), failing_icon_action])

            self.assertEqual(menu._batchDepth, 0)
            self.assertEqual(menu.view._batchDepth, 0)
            self.assertIsNone(menu._layoutCache)
            self.assertIsNone(menu._batchEmptyIcon)
            self.assertIsNone(menu._batchIsShortcutDelegate)
            self.assertFalse(menu._lastHasIcon)
            self.assertEqual(menu.view.count(), 2)
            self.assertFalse(menu.view.item(1).text().startswith(" "))

            # Failure during insertActions also resets cleanly.
            orig_insert = menu.insertAction
            icalls = 0

            def _boom_insert(before, act):
                nonlocal icalls
                icalls += 1
                if icalls == 2:
                    raise RuntimeError("boom insert")
                return orig_insert(before, act)

            with patch.object(menu, "insertAction", side_effect=_boom_insert), self.assertRaisesRegex(
                RuntimeError, "boom insert"
            ):
                menu.insertActions(base, [QAction("InsGood", menu), QAction("InsBad", menu)])

            self.assertEqual(menu._batchDepth, 0)
            self.assertEqual(menu.view._batchDepth, 0)
            self.assertIsNone(menu._layoutCache)

            # Subsequent addAction works normally.
            after = QAction("After", menu)
            menu.addAction(after)
            self.assertEqual(menu.view.count(), 4)
            self.assertEqual(menu.view.item(3).text(), "After")
        finally:
            menu.deleteLater()
            _flush()

    def test_09_repeated_open_close_1000_items_teardown(self) -> None:
        for cls, open_fn, close_fn in (
            (ComboBox, lambda c: c._showComboMenu(), lambda c: c._closeComboMenu()),
            (ModelComboBox, lambda c: c._showComboMenu(), lambda c: c._closeComboMenu()),
        ):
            combo = cls()
            combo.addItems(map(str, range(1000)))
            combo.setMaxVisibleItems(8)
            combo.show()
            _flush()
            try:
                for cycle in range(3):
                    open_fn(combo)
                    _flush()
                    menu = combo.dropMenu
                    self.assertIsNotNone(menu, f"{cls.__name__} cycle {cycle}")
                    self.assertEqual(menu.view.count(), 1000)
                    close_fn(combo)
                    _flush()
                    self.assertIsNone(combo.dropMenu, f"{cls.__name__} cycle {cycle}")
                    self.assertFalse(isValid(menu), f"{cls.__name__} leaked menu on cycle {cycle}")
            finally:
                close_fn(combo)
                combo.close()
                combo.deleteLater()
                _flush()


if __name__ == "__main__":
    unittest.main()
