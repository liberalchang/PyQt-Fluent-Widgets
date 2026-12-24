# coding:utf-8
"""Offline regression tests for M5 professional layout components."""
import os
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QByteArray, QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLayoutItem,
    QLineEdit,
    QMainWindow,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import qfluentwidgets as qfw
from qfluentwidgets import (
    AdaptiveGridLayout,
    AdaptiveLayout,
    AdaptiveLayoutMode,
    AdaptivePanel,
    AdaptivePanelCompactMode,
    AdaptivePanelMediumMode,
    AdaptivePanelMode,
    Breakpoint,
    DensityMode,
    FluentDockHost,
    FluentDockWidget,
    FluentWindow,
    ListDetailItem,
    ListDetailsMode,
    ListDetailsView,
    ResponsiveBreakpoints,
    Theme,
    isSupportedDockHost,
    resetDesignTokens,
    setDensity,
    setReducedMotion,
    setTheme,
)

_APP = None


def _get_app():
    global _APP
    inst = QApplication.instance()
    if inst is None:
        inst = QApplication([])
    _APP = inst
    return inst


def _pump(ms: int = 15):
    app = _get_app()
    app.processEvents()
    if ms > 0:
        QTest.qWait(ms)
    app.processEvents()


def _make_box(min_w=80, min_h=40, hint_w=120, hint_h=60, parent=None):
    w = QWidget(parent)
    w.setMinimumSize(min_w, min_h)
    w.resize(hint_w, hint_h)
    w.sizeHint = lambda: QWidget.sizeHint(w).expandedTo(w.minimumSize()).expandedTo(
        type(w.minimumSize())(hint_w, hint_h)
    )
    return w


class TestM5ExportsAndBreakpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_top_level_exports_and_no_numpy(self):
        expected = [
            "Breakpoint",
            "ResponsiveBreakpoints",
            "AdaptiveLayout",
            "AdaptiveLayoutMode",
            "AdaptiveGridLayout",
            "AdaptivePanel",
            "AdaptivePanelMode",
            "AdaptivePanelCompactMode",
            "AdaptivePanelMediumMode",
            "ListDetailsView",
            "ListDetailsMode",
            "ListDetailItem",
            "FluentDockWidget",
            "FluentDockHost",
            "isSupportedDockHost",
        ]
        for name in expected:
            self.assertTrue(hasattr(qfw, name), f"Missing top-level export: {name}")

        code = (
            "import sys; sys.modules['numpy'] = None; "
            "from qfluentwidgets import ("
            "AdaptiveLayout, AdaptiveGridLayout, AdaptivePanel, "
            "ListDetailsView, FluentDockWidget, FluentDockHost"
            "); print('OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("OK", proc.stdout)

    def test_breakpoint_classification_and_validation(self):
        bp = ResponsiveBreakpoints()
        self.assertEqual(bp.classify(0), Breakpoint.COMPACT)
        self.assertEqual(bp.classify(640), Breakpoint.COMPACT)
        self.assertEqual(bp.classify(641), Breakpoint.MEDIUM)
        self.assertEqual(bp.classify(1007), Breakpoint.MEDIUM)
        self.assertEqual(bp.classify(1008), Breakpoint.EXPANDED)
        self.assertEqual(bp.classify(1920), Breakpoint.EXPANDED)

        custom = ResponsiveBreakpoints(500, 900)
        self.assertEqual(custom.classify(500), Breakpoint.COMPACT)
        self.assertEqual(custom.classify(501), Breakpoint.MEDIUM)
        self.assertEqual(custom.classify(900), Breakpoint.MEDIUM)
        self.assertEqual(custom.classify(901), Breakpoint.EXPANDED)

        with self.assertRaises(ValueError):
            ResponsiveBreakpoints(-1, 500)
        with self.assertRaises(ValueError):
            ResponsiveBreakpoints(600, 600)
        with self.assertRaises(ValueError):
            ResponsiveBreakpoints(700, 500)


class TestAdaptiveLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def tearDown(self):
        resetDesignTokens()

    def test_breakpoints_stretch_margins_and_signal_dedup(self):
        host = QWidget()
        layout = AdaptiveLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        a = _make_box(60, 40, 100, 50, host)
        b = _make_box(60, 40, 100, 50, host)
        c = _make_box(60, 40, 100, 50, host)
        layout.addWidget(a)
        layout.addWidget(b)
        layout.addWidget(c)
        layout.setItemStretch(a, 2)
        layout.setItemStretch(b, 1)
        layout.setItemStretch(c, 1)

        seen_bps = []
        layout.breakpointChanged.connect(seen_bps.append)

        host.resize(1200, 300)
        host.show()
        _pump()
        # EXPANDED: side-by-side row on same y
        self.assertEqual(layout.currentBreakpoint(), Breakpoint.EXPANDED)
        self.assertEqual(a.y(), b.y())
        self.assertEqual(b.y(), c.y())
        self.assertGreater(a.width(), b.width())
        self.assertAlmostEqual(a.width(), b.width() * 2, delta=80)

        # Duplicate resize to same width should not re-emit breakpointChanged
        layout.setGeometry(host.rect())
        self.assertEqual(seen_bps.count(Breakpoint.EXPANDED), 1)

        # Margins shrink available width from 1020 -> 1000 (MEDIUM)
        layout.setContentsMargins(10, 0, 10, 0)
        host.resize(1020, 300)
        _pump()
        self.assertEqual(layout.currentBreakpoint(), Breakpoint.MEDIUM)
        # MEDIUM: 2-column contracted (c wraps to row 2)
        self.assertEqual(a.y(), b.y())
        self.assertGreater(c.y(), a.y())

        # COMPACT: single-column stack
        host.resize(500, 400)
        _pump()
        self.assertEqual(layout.currentBreakpoint(), Breakpoint.COMPACT)
        self.assertLess(a.y(), b.y())
        self.assertLess(b.y(), c.y())
        self.assertEqual(a.width(), 480)  # 500 - left(10) - right(10)

        host.close()
        host.deleteLater()

    def test_dynamic_add_remove_hide_takeat_and_minsize(self):
        host = QWidget()
        layout = AdaptiveLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        w1 = _make_box(100, 40, 100, 50, host)
        w2 = _make_box(120, 40, 120, 50, host)
        w3 = _make_box(80, 40, 80, 50, host)
        layout.addWidget(w1)
        layout.addWidget(w2)
        layout.insertWidget(1, w3)
        self.assertEqual(layout.count(), 3)
        self.assertIs(layout.itemAt(1).widget(), w3)

        # minimumSize.width is max single item so window can shrink into COMPACT
        self.assertEqual(layout.minimumSize().width(), 120)

        host.resize(400, 300)
        host.show()
        _pump()
        # Hide middle item -> w2 moves up to close gap
        w3.hide()
        _pump()
        self.assertEqual(w2.y(), w1.y() + w1.height() + 8)

        # takeAt must return QLayoutItem (standard Qt ownership contract)
        taken = layout.takeAt(1)
        self.assertIsInstance(taken, QLayoutItem)
        self.assertEqual(layout.count(), 2)
        w3.setParent(None)
        w3.deleteLater()

        # removeAllWidgets detaches without deleting caller-owned widgets
        layout.removeAllWidgets()
        self.assertEqual(layout.count(), 0)
        self.assertIsNotNone(w1.objectName())

        # Token density updates spacing automatically after resetSpacingToTokens()
        layout.addWidget(w1)
        layout.addWidget(w2)
        layout.resetSpacingToTokens()
        setDensity(DensityMode.COMPACT)
        _pump()
        self.assertEqual(layout.horizontalSpacing(), 8)
        setDensity(DensityMode.COMFORTABLE)
        _pump()
        self.assertEqual(layout.horizontalSpacing(), 16)

        host.close()
        host.deleteLater()

    def test_hide_then_show_no_overlap_width_1100(self):
        host = QWidget()
        layout = AdaptiveLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        widgets = [_make_box(120, 50, 200, 60, host) for _ in range(3)]
        for w in widgets:
            layout.addWidget(w)

        host.resize(1100, 300)
        host.show()
        _pump(20)
        self.assertLess(widgets[0].geometry().right(), widgets[1].geometry().left())

        # Hide first item, let layout settle, then show again and wait 60ms
        widgets[0].hide()
        _pump(30)
        self.assertEqual(widgets[1].x(), 0)

        widgets[0].show()
        _pump(60)
        self.assertLess(widgets[0].geometry().right(), widgets[1].geometry().left())
        self.assertFalse(widgets[0].geometry().intersects(widgets[1].geometry()))
        self.assertFalse(widgets[1].geometry().intersects(widgets[2].geometry()))

        host.close()
        host.deleteLater()

    def test_min_width_constraints_wrap_row_without_overlap(self):
        host = QWidget()
        layout = AdaptiveLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        widgets = [_make_box(365, 42, 365, 42, host) for _ in range(4)]
        for w in widgets:
            layout.addWidget(w)

        # At 1008px (EXPANDED), 4 x 365 + 3 x 12 = 1496 > 1008 -> must wrap to 2 rows, zero overlap
        host.resize(1008, 400)
        host.show()
        _pump(30)
        for i in range(len(widgets)):
            g1 = widgets[i].geometry()
            self.assertLessEqual(g1.right() + 1, 1008, f"Widget {i} overflows container: {g1}")
            for j in range(i + 1, len(widgets)):
                self.assertFalse(
                    g1.intersects(widgets[j].geometry()),
                    f"Widgets {i} and {j} overlap: {g1} vs {widgets[j].geometry()}",
                )
        expected_h = layout.heightForWidth(1008)
        actual_bottom = max(w.geometry().bottom() + 1 for w in widgets)
        self.assertEqual(expected_h, actual_bottom)

        # At 700px (MEDIUM), 2 x 365 + 12 = 742 > 700 -> reduces to 1 column, zero overlap
        host.resize(700, 400)
        _pump(30)
        for i in range(len(widgets)):
            g1 = widgets[i].geometry()
            self.assertLessEqual(g1.right() + 1, 700)
            for j in range(i + 1, len(widgets)):
                self.assertFalse(g1.intersects(widgets[j].geometry()))
        self.assertEqual(layout.heightForWidth(700), max(w.geometry().bottom() + 1 for w in widgets))

        host.close()
        host.deleteLater()

    def test_reparent_and_avoid_duplicate_relayout(self):
        parent1 = QWidget()
        layout = AdaptiveLayout(parent1)
        w = _make_box(80, 40, 100, 50, parent1)
        layout.addWidget(w)
        calls = []
        orig_compute = layout._computeGeometry

        def spy(rect, move):
            if move:
                calls.append(rect.width())
            return orig_compute(rect, move)

        layout._computeGeometry = spy
        parent1.resize(900, 200)
        parent1.show()
        _pump()
        count_after_first = len(calls)
        # Re-applying identical geometry should short-circuit
        layout.setGeometry(parent1.rect())
        self.assertEqual(len(calls), count_after_first)

        # Custom breakpoints take effect immediately
        layout.setBreakpoints(400, 800)
        _pump()
        self.assertEqual(layout.currentBreakpoint(), Breakpoint.EXPANDED)

        # ParentChange event does not crash
        w.setParent(None)
        parent1.close()
        parent1.deleteLater()


class TestAdaptiveGridLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_auto_reflow_spans_limits_and_visibility(self):
        host = QWidget()
        grid = AdaptiveGridLayout(host, minItemWidth=200, equalRowHeight=True)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)

        cols_seen = []
        grid.columnCountChanged.connect(cols_seen.append)

        items = [_make_box(80, 50, 120, 50 + (i % 2) * 30, host) for i in range(6)]
        for it in items:
            grid.addWidget(it)

        # 830px -> (830+10)//(200+10) = 4 columns
        host.resize(830, 500)
        host.show()
        _pump()
        self.assertEqual(grid.currentColumnCount(), 4)
        self.assertEqual(items[0].y(), items[3].y())
        self.assertGreater(items[4].y(), items[0].y())
        # equalRowHeight aligns row items
        self.assertEqual(items[0].height(), items[1].height())

        # Column span clamped cleanly to column count
        grid.setItemSpan(items[0], 2)
        _pump()
        self.assertGreater(items[0].width(), items[1].width())

        # Shrink to 400px -> 1 column
        host.resize(400, 800)
        _pump()
        self.assertEqual(grid.currentColumnCount(), 1)
        self.assertGreater(items[1].y(), items[0].y())

        # Per-breakpoint column override
        grid.setBreakpointColumns(compact=2, medium=3, expanded=4)
        _pump()
        self.assertEqual(grid.currentColumnCount(), 2)

        # Reset span to 1 then verify hidden item is skipped cleanly
        grid.setItemSpan(items[0], 1)
        items[1].hide()
        _pump(30)
        self.assertEqual(items[2].y(), items[0].y())

        # Column range clamps
        grid.setColumnRange(minColumns=1, maxColumns=2)
        host.resize(1200, 500)
        _pump()
        self.assertEqual(grid.currentColumnCount(), 2)
        self.assertTrue(len(cols_seen) >= 2)

        # hasHeightForWidth computes positive height
        self.assertTrue(grid.hasHeightForWidth())
        self.assertGreater(grid.heightForWidth(400), 100)

        host.close()
        host.deleteLater()

    def test_grid_hide_show_and_min_width_no_overlap(self):
        # Hide then show at width 1100
        host = QWidget()
        grid = AdaptiveGridLayout(host, minItemWidth=200)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        widgets = [_make_box(120, 48, 200, 48, host) for _ in range(3)]
        for w in widgets:
            grid.addWidget(w)
        host.resize(1100, 300)
        host.show()
        _pump(20)
        widgets[0].hide()
        _pump(30)
        self.assertEqual(widgets[1].x(), 0)
        widgets[0].show()
        _pump(60)
        self.assertFalse(widgets[0].geometry().intersects(widgets[1].geometry()))
        self.assertFalse(widgets[1].geometry().intersects(widgets[2].geometry()))
        host.close()
        host.deleteLater()

        # 4 widgets with minimumSize(365, 42) at width 780 -> auto-reduces to 2 columns, no overlap/overflow
        host2 = QWidget()
        grid2 = AdaptiveGridLayout(host2, minItemWidth=200)
        grid2.setContentsMargins(0, 0, 0, 0)
        grid2.setSpacing(12)
        cards = [_make_box(365, 42, 365, 42, host2) for _ in range(4)]
        for c in cards:
            grid2.addWidget(c)
        host2.resize(780, 400)
        host2.show()
        _pump(30)
        self.assertEqual(grid2.currentColumnCount(), 2)
        for i in range(len(cards)):
            g1 = cards[i].geometry()
            self.assertLessEqual(g1.right() + 1, 780, f"Card {i} overflows: {g1}")
            for j in range(i + 1, len(cards)):
                self.assertFalse(
                    g1.intersects(cards[j].geometry()),
                    f"Cards {i} and {j} overlap: {g1} vs {cards[j].geometry()}",
                )
        self.assertEqual(grid2.heightForWidth(780), max(c.geometry().bottom() + 1 for c in cards))
        host2.close()
        host2.deleteLater()

        # maxItemWidth < actual item minimumWidth must still advance x step without overlap
        host3 = QWidget()
        grid3 = AdaptiveGridLayout(host3, minItemWidth=150, maxItemWidth=185)
        grid3.setContentsMargins(0, 0, 0, 0)
        grid3.setSpacing(10)
        wide_items = [_make_box(250, 42, 250, 42, host3) for _ in range(3)]
        for wi in wide_items:
            grid3.addWidget(wi)
        host3.resize(850, 300)
        host3.show()
        _pump(30)
        for i in range(len(wide_items)):
            g1 = wide_items[i].geometry()
            self.assertLessEqual(g1.right() + 1, 850, f"Item {i} overflows: {g1}")
            for j in range(i + 1, len(wide_items)):
                self.assertFalse(
                    g1.intersects(wide_items[j].geometry()),
                    f"Items {i} and {j} overlap: {g1} vs {wide_items[j].geometry()}",
                )
        host3.close()
        host3.deleteLater()


class TestAdaptivePanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)

    def test_wide_medium_compact_drawer_and_state_preservation(self):
        setReducedMotion(True)
        panel = AdaptivePanel(
            panelTitle="检查器",
            panelSide="right",
            compactMode=AdaptivePanelCompactMode.DRAWER,
            mediumMode=AdaptivePanelMediumMode.CONTRACT,
            expandedPanelWidth=320,
            mediumPanelWidth=220,
            drawerWidth=280,
        )
        content = QLineEdit("主内容输入")
        editor = QLineEdit("初始未保存文本")
        panel.setContentWidget(content)
        panel.setPanelWidget(editor)

        modes = []
        panel.panelModeChanged.connect(modes.append)

        panel.resize(1200, 600)
        panel.show()
        _pump()
        self.assertEqual(panel.breakpoint(), Breakpoint.EXPANDED)
        self.assertEqual(panel.panelMode(), AdaptivePanelMode.SIDE_BY_SIDE)
        self.assertTrue(editor.isVisible())

        # Manual collapse/expand in wide mode
        panel.setPanelCollapsed(True)
        _pump()
        self.assertEqual(panel.panelMode(), AdaptivePanelMode.COLLAPSED)
        self.assertFalse(editor.isVisible())
        panel.setPanelCollapsed(False)
        _pump()
        self.assertEqual(panel.panelMode(), AdaptivePanelMode.SIDE_BY_SIDE)

        # Edit text then switch across breakpoints
        editor.setText("跨断点编辑保持")

        # MEDIUM -> contracted
        panel.resize(800, 600)
        _pump()
        self.assertEqual(panel.breakpoint(), Breakpoint.MEDIUM)
        self.assertEqual(panel.panelMode(), AdaptivePanelMode.CONTRACTED)
        self.assertEqual(editor.text(), "跨断点编辑保持")

        # COMPACT -> drawer
        panel.resize(500, 600)
        _pump()
        self.assertEqual(panel.breakpoint(), Breakpoint.COMPACT)
        self.assertEqual(panel.panelMode(), AdaptivePanelMode.DRAWER)
        self.assertFalse(panel.isPanelOpen())

        # Open drawer, verify height follows container on resize
        content.setFocus()
        panel.openPanel()
        _pump()
        self.assertTrue(panel.isPanelOpen())
        self.assertEqual(editor.text(), "跨断点编辑保持")
        drawer = panel._drawerHost.drawer()
        self.assertEqual(drawer.height(), 600)

        panel.resize(500, 740)
        _pump()
        self.assertEqual(drawer.height(), 740)

        # Escape closes drawer and restores focus to trigger widget
        QTest.keyClick(panel, Qt.Key_Escape)
        _pump()
        self.assertFalse(panel.isPanelOpen())

        # Back to EXPANDED preserves same editor widget & text
        panel.resize(1200, 600)
        _pump()
        self.assertIs(panel.panelWidget(), editor)
        self.assertEqual(editor.text(), "跨断点编辑保持")
        self.assertTrue(editor.isVisible())

        # Theme switch works live on existing instance
        setTheme(Theme.DARK)
        _pump()
        self.assertIn("#2c2c2c", panel.styleSheet().lower())

        panel.close()
        panel.deleteLater()

    def test_compact_single_page_mode_and_margins(self):
        panel = AdaptivePanel(compactMode=AdaptivePanelCompactMode.SINGLE_PAGE)
        content = QLineEdit("主页面")
        editor = QLineEdit("单页面板编辑")
        panel.setContentWidget(content)
        panel.setPanelWidget(editor)
        panel.setContentsMargins(20, 0, 20, 0)

        # 670 - 40 = 630 -> COMPACT
        panel.resize(670, 500)
        panel.show()
        _pump()
        self.assertEqual(panel.breakpoint(), Breakpoint.COMPACT)
        self.assertEqual(panel.panelMode(), AdaptivePanelMode.SINGLE_PAGE)
        self.assertFalse(panel.isPanelOpen())

        panel.openPanel()
        _pump()
        self.assertTrue(panel.isPanelOpen())
        self.assertTrue(editor.isVisible())

        panel.backButton().click()
        _pump()
        self.assertFalse(panel.isPanelOpen())

        panel.close()
        panel.deleteLater()

    def test_medium_collapse_mode_open_state_and_signal_dedup(self):
        panel = AdaptivePanel(
            panelTitle="可折叠",
            mediumMode=AdaptivePanelMediumMode.COLLAPSE,
            compactMode=AdaptivePanelCompactMode.DRAWER,
        )
        content = QLineEdit("主区域")
        editor = QLineEdit("侧栏内容")
        panel.setContentWidget(content)
        panel.setPanelWidget(editor)

        events = []
        panel.panelOpenChanged.connect(events.append)

        panel.resize(800, 500)
        panel.show()
        _pump()

        self.assertEqual(panel.breakpoint(), Breakpoint.MEDIUM)
        self.assertEqual(panel.panelMode(), AdaptivePanelMode.COLLAPSED)
        self.assertFalse(panel.isPanelOpen())
        self.assertFalse(editor.isVisible())

        # Repeated close while already closed should not emit duplicate signal
        panel.closePanel()
        self.assertEqual(events, [])

        # Open expands panel and hides collapsed state
        panel.openPanel()
        _pump()
        self.assertTrue(panel.isPanelOpen())
        self.assertEqual(panel.panelMode(), AdaptivePanelMode.CONTRACTED)
        self.assertTrue(editor.isVisible())
        self.assertEqual(events, [True])

        # Repeated open while already open should not emit duplicate signal
        panel.openPanel()
        self.assertEqual(events, [True])

        # Collapse button toggles back to closed
        panel.collapseButton().click()
        _pump()
        self.assertFalse(panel.isPanelOpen())
        self.assertEqual(panel.panelMode(), AdaptivePanelMode.COLLAPSED)
        self.assertFalse(editor.isVisible())
        self.assertEqual(events, [True, False])

        panel.close()
        panel.deleteLater()


class TestListDetailsView(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)

    def _make_view_with_scroll_items(self):
        view = ListDetailsView()
        items = [ListDetailItem(f"id-{i}", f"项目 {i}", f"副标题 {i}", {"idx": i}) for i in range(40)]
        editors = {}

        def factory(item_id, _data):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            inner = QWidget()
            lay = QVBoxLayout(inner)
            edit = QLineEdit(f"text-{item_id}", inner)
            big = QTextEdit(inner)
            big.setMinimumHeight(900)
            big.setPlainText("\n".join(f"line {k}" for k in range(80)))
            lay.addWidget(edit)
            lay.addWidget(big)
            scroll.setWidget(inner)
            editors[item_id] = (edit, scroll)
            return scroll

        view.setDetailFactory(factory)
        view.setItems(items)
        return view, editors

    def test_empty_and_no_selection_states(self):
        view = ListDetailsView()
        view.resize(1100, 600)
        view.show()
        _pump()
        self.assertEqual(view.itemCount(), 0)
        self.assertTrue(view.emptyListState().isVisible())
        self.assertTrue(view.noSelectionState().isVisible())

        view.addItem(ListDetailItem("a", "第一项"))
        _pump()
        self.assertFalse(view.emptyListState().isVisible())
        self.assertTrue(view.noSelectionState().isVisible())

        view.selectItem("a")
        _pump()
        self.assertEqual(view.currentItemId(), "a")

        view.removeItem("a")
        _pump()
        self.assertIsNone(view.currentItemId())
        self.assertTrue(view.emptyListState().isVisible())

        view.close()
        view.deleteLater()

    def test_cross_breakpoint_selection_edits_and_scroll_preserved(self):
        view, editors = self._make_view_with_scroll_items()
        view.resize(1200, 420)
        view.show()
        _pump()

        view.selectItem("id-18")
        _pump()
        edit, detail_scroll = editors["id-18"]
        edit.setText("未保存的关键修改")

        # Scroll both list and detail panes
        lw = view.listWidget()
        lw.verticalScrollBar().setValue(180)
        detail_scroll.verticalScrollBar().setValue(220)
        _pump()
        expected_list_scroll = lw.verticalScrollBar().value()
        expected_detail_scroll = detail_scroll.verticalScrollBar().value()
        self.assertGreater(expected_list_scroll, 0)
        self.assertGreater(expected_detail_scroll, 0)

        # Repeatedly toggle EXPANDED -> COMPACT -> MEDIUM -> COMPACT -> EXPANDED
        for w in (500, 820, 480, 1180, 520, 1200):
            view.resize(w, 420)
            _pump(20)

        self.assertEqual(view.viewMode(), ListDetailsMode.SIDE_BY_SIDE)
        self.assertEqual(view.currentItemId(), "id-18")
        self.assertEqual(edit.text(), "未保存的关键修改")
        self.assertEqual(lw.verticalScrollBar().value(), expected_list_scroll)
        self.assertEqual(detail_scroll.verticalScrollBar().value(), expected_detail_scroll)

        view.close()
        view.deleteLater()

    def test_narrow_enter_detail_back_and_keyboard_focus(self):
        view, editors = self._make_view_with_scroll_items()
        view.resize(500, 500)
        view.show()
        _pump()

        self.assertEqual(view.viewMode(), ListDetailsMode.LIST_ONLY)
        view.selectItem("id-2")
        _pump()
        self.assertEqual(view.viewMode(), ListDetailsMode.LIST_ONLY)

        opened = []
        backed = []
        view.detailOpened.connect(opened.append)
        view.backRequested.connect(lambda: backed.append(True))

        # Enter key in list opens detail in narrow mode
        lw = view.listWidget()
        lw.setFocus()
        _pump()
        QTest.keyClick(lw, Qt.Key_Return)
        _pump()
        self.assertEqual(view.viewMode(), ListDetailsMode.DETAIL_ONLY)
        self.assertTrue(view.backButton().isVisible())
        self.assertEqual(opened, ["id-2"])

        # Mouse click on Back button returns to list AND restores focus (clicked(False) must not disable restoreFocus)
        QTest.mouseClick(view.backButton(), Qt.LeftButton)
        _pump()
        self.assertEqual(view.viewMode(), ListDetailsMode.LIST_ONLY)
        self.assertEqual(len(backed), 1)
        self.assertIs(QApplication.focusWidget(), lw)

        # Re-open and return via Escape
        view.showDetail(focusDetail=True)
        _pump()
        self.assertEqual(view.viewMode(), ListDetailsMode.DETAIL_ONLY)
        QTest.keyClick(view, Qt.Key_Escape)
        _pump()
        self.assertEqual(view.viewMode(), ListDetailsMode.LIST_ONLY)
        self.assertEqual(len(backed), 2)
        self.assertIs(QApplication.focusWidget(), lw)

        # Re-open and return via Alt+Left
        view.showDetail(focusDetail=True)
        _pump()
        self.assertEqual(view.viewMode(), ListDetailsMode.DETAIL_ONLY)
        QTest.keyClick(view, Qt.Key_Left, Qt.AltModifier)
        _pump()
        self.assertEqual(view.viewMode(), ListDetailsMode.LIST_ONLY)
        self.assertEqual(len(backed), 3)

        # Resize narrow -> wide keeps selected item visible
        view.resize(1100, 500)
        _pump()
        self.assertEqual(view.viewMode(), ListDetailsMode.SIDE_BY_SIDE)
        self.assertEqual(view.currentItemId(), "id-2")
        self.assertFalse(view.backButton().isVisible())

        view.close()
        view.deleteLater()

    def test_remove_non_current_setitems_cache_and_id_validation(self):
        view = ListDetailsView()
        factory_calls = []

        def factory(item_id, item_data):
            factory_calls.append((item_id, item_data))
            ver = item_data["ver"] if isinstance(item_data, dict) and "ver" in item_data else 0
            w = QLineEdit(f"v-{ver}")
            return w

        view.setDetailFactory(factory)
        view.setItems([
            ListDetailItem(i, f"项 {i}", data={"ver": 1})
            for i in range(100)
        ])
        view.resize(1000, 500)
        view.show()
        _pump()

        # Select 85, remove non-current 4 -> currentIndex=84 AND listWidget.currentRow()==84
        view.selectItem(85)
        _pump()
        self.assertEqual(view.listWidget().currentRow(), 85)
        self.assertTrue(view.removeItem(4))
        _pump()
        self.assertEqual(view.currentItemId(), 85)
        self.assertEqual(view.currentIndex(), 84)
        self.assertEqual(view.listWidget().currentRow(), 84)

        # setItems (non-empty) dropping selected id must emit currentItemChanged(None, None)
        changes = []
        view.currentItemChanged.connect(lambda cid, cdata: changes.append((cid, cdata)))
        view.setItems([ListDetailItem(1, "新1", data={"ver": 2}), ListDetailItem(2, "新2", data={"ver": 2})])
        _pump()
        self.assertIsNone(view.currentItemId())
        self.assertIn((None, None), changes)
        # Old factory cache entry for dropped id 85 must be pruned
        self.assertIsNone(view.itemDetailWidget(85))

        # Re-adding id 85 via setItems creates fresh detail widget (no stale ver=1 widget)
        view.setItems([ListDetailItem(85, "新85", data={"ver": 99})])
        view.selectItem(85)
        _pump()
        self.assertEqual(view.itemDetailWidget(85).text(), "v-99")

        # clearItems drops cached factory widgets
        view.clearItems()
        _pump()
        self.assertIsNone(view.itemDetailWidget(85))

        # Invalid ids rejected without corrupting existing items
        view.setItems([ListDetailItem("ok", "OK")])
        with self.assertRaises(ValueError):
            view.setItems([ListDetailItem(None, "Bad")])
        with self.assertRaises(ValueError):
            view.setItems([ListDetailItem(["unhashable"], "Bad")])
        with self.assertRaises(ValueError):
            view.setItems([ListDetailItem("dup", "A"), ListDetailItem("dup", "B")])
        with self.assertRaises(ValueError):
            view.addItem(ListDetailItem("ok", "Duplicate"))
        self.assertEqual(view.itemCount(), 1)
        self.assertEqual(view.items()[0].id, "ok")

        # Replacing built-in list disconnects old signals so stale widget cannot change selection
        from qfluentwidgets import ListWidget as _LW
        view.setItems(["a", "b"])
        view.selectItem("b")
        _pump()
        old_lw = view.listWidget()
        new_lw = _LW()
        view.setListWidget(new_lw)
        _pump()
        old_lw.setCurrentRow(0)
        _pump()
        self.assertEqual(view.currentItemId(), "b")
        # New ListWidget is properly bound and drives selection
        new_lw.setCurrentRow(0)
        _pump()
        self.assertEqual(view.currentItemId(), "a")
        old_lw.deleteLater()

        view.close()
        view.deleteLater()


class TestFluentDockWidget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)

    def test_host_support_and_object_name_validation(self):
        plain = QWidget()
        self.assertFalse(isSupportedDockHost(plain))
        dock = FluentDockWidget("测试面板", objectName="dock_test")
        with self.assertRaises(TypeError):
            dock.attachToHost(plain)

        # FluentWindow is QWidget-based, not QMainWindow
        self.assertFalse(isSupportedDockHost(FluentWindow))

        host = FluentDockHost()
        self.assertTrue(isSupportedDockHost(host))
        self.assertTrue(isSupportedDockHost(QMainWindow()))

        # Missing objectName rejected by FluentDockHost.addDock
        unnamed = FluentDockWidget("无名")
        with self.assertRaises(ValueError):
            host.addDock(unnamed, Qt.DockWidgetArea.LeftDockWidgetArea)

        host.addDock(dock, Qt.DockWidgetArea.LeftDockWidgetArea)
        dup = FluentDockWidget("重复名", objectName="dock_test")
        with self.assertRaises(ValueError):
            host.addDock(dup, Qt.DockWidgetArea.RightDockWidgetArea)

        unnamed.deleteLater()
        dup.deleteLater()
        plain.deleteLater()
        host.close()
        host.deleteLater()

    def test_four_way_docking_float_tabify_close_reopen_and_restore(self):
        host = FluentDockHost(stateVersion=2)
        host.setCentralWidget(QWidget(host))

        d_left = FluentDockWidget("左", host, objectName="d_left", widget=QWidget())
        d_right1 = FluentDockWidget("右1", host, objectName="d_right1", widget=QWidget())
        d_right2 = FluentDockWidget("右2", host, objectName="d_right2", widget=QWidget())
        d_top = FluentDockWidget("顶", host, objectName="d_top", widget=QWidget())
        d_bottom = FluentDockWidget("底", host, objectName="d_bottom", widget=QWidget())

        host.addDock(d_left, Qt.DockWidgetArea.LeftDockWidgetArea)
        host.addDock(d_right1, Qt.DockWidgetArea.RightDockWidgetArea)
        host.addDock(d_right2, Qt.DockWidgetArea.RightDockWidgetArea)
        host.tabifyDocks(d_right1, d_right2)
        host.addDock(d_top, Qt.DockWidgetArea.TopDockWidgetArea)
        host.addDock(d_bottom, Qt.DockWidgetArea.BottomDockWidgetArea)

        host.resize(1100, 700)
        host.show()
        _pump()

        self.assertEqual(host.dockWidgetArea(d_left), Qt.DockWidgetArea.LeftDockWidgetArea)
        self.assertEqual(host.dockWidgetArea(d_right1), Qt.DockWidgetArea.RightDockWidgetArea)
        self.assertEqual(host.dockWidgetArea(d_top), Qt.DockWidgetArea.TopDockWidgetArea)
        self.assertEqual(host.dockWidgetArea(d_bottom), Qt.DockWidgetArea.BottomDockWidgetArea)
        self.assertIn(d_right2, host.tabifiedDockWidgets(d_right1))

        # Capture default layout
        default_state = host.captureDefaultLayout()
        self.assertIsInstance(default_state, QByteArray)
        self.assertFalse(default_state.isEmpty())

        # Mutate layout: float left, move bottom to right, close top
        d_left.setFloating(True)
        host.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, d_bottom)
        d_top.close()
        _pump()
        self.assertTrue(d_left.isFloating())
        self.assertFalse(d_top.isVisible())

        # Save mutated state
        saved = host.saveLayoutState()
        self.assertFalse(saved.isEmpty())

        # Reopen closed dock via toggle helper
        host.showDock("d_top")
        _pump()
        self.assertTrue(d_top.isVisible())

        # Restore default layout reverts area, float, visibility
        self.assertTrue(host.restoreDefaultLayout())
        _pump()
        self.assertFalse(d_left.isFloating())
        self.assertEqual(host.dockWidgetArea(d_left), Qt.DockWidgetArea.LeftDockWidgetArea)
        self.assertEqual(host.dockWidgetArea(d_bottom), Qt.DockWidgetArea.BottomDockWidgetArea)
        self.assertTrue(d_top.isVisible())

        # Restore mutated state brings back closed top & floating left
        self.assertTrue(host.restoreLayoutState(saved))
        _pump()
        self.assertTrue(d_left.isFloating())
        self.assertFalse(d_top.isVisible())

        # Title bar reflects features and windowTitle updates
        d_left.setWindowTitle("新左标题")
        self.assertEqual(d_left.dockTitleBar()._titleLabel.text(), "新左标题")
        d_left.setFeatures(FluentDockWidget.DockWidgetFeature.DockWidgetMovable)
        _pump()
        self.assertFalse(d_left.dockTitleBar()._floatBtn.isVisible())
        self.assertFalse(d_left.dockTitleBar()._closeBtn.isVisible())

        # View menu & unregister cleanup
        menu = host.createViewMenu("视图")
        self.assertGreaterEqual(len(menu.actions()), 5)

        # Foreign dock with identical objectName must NOT unregister or delete local dock
        other_host = FluentDockHost()
        foreign = FluentDockWidget("外部同名", other_host, objectName="d_top", widget=QWidget())
        other_host.addDock(foreign, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.assertIsNone(host.unregisterDock(foreign, deleteWidget=True))
        self.assertIs(host.dockWidget("d_top"), d_top)
        self.assertIs(other_host.dockWidget("d_top"), foreign)

        # Atomic conflict check on addDock: must NOT mutate d_left.objectName() when target name exists
        with self.assertRaises(ValueError):
            host.addDock(d_left, Qt.DockWidgetArea.LeftDockWidgetArea, objectName="d_right1")
        self.assertEqual(d_left.objectName(), "d_left")
        self.assertIs(host.dockWidget("d_left"), d_left)
        self.assertFalse(host.saveLayoutState().isEmpty())

        # Whitespace-padded objectName is trimmed consistently on both widget and registry
        ws_dock = FluentDockWidget("空白名", host, widget=QWidget())
        host.addDock(ws_dock, Qt.DockWidgetArea.LeftDockWidgetArea, objectName="  ws_panel  ")
        self.assertEqual(ws_dock.objectName(), "ws_panel")
        self.assertIs(host.dockWidget("ws_panel"), ws_dock)
        self.assertIs(host.unregisterDock(ws_dock, deleteWidget=True), ws_dock)
        self.assertIsNone(host.dockWidget("ws_panel"))

        other_host.close()
        other_host.deleteLater()

        host.unregisterDock("d_top", deleteWidget=True)
        _pump()
        self.assertIsNone(host.dockWidget("d_top"))

        # Live theme switch updates host & dock stylesheets
        setTheme(Theme.DARK)
        _pump()
        self.assertIn("#202020", host.styleSheet().lower())

        host.close()
        host.deleteLater()

    def test_embedded_host_inside_qwidget(self):
        container = QWidget()
        lay = QVBoxLayout(container)
        host = FluentDockHost(container)
        self.assertEqual(host.windowType(), Qt.WindowType.Widget)
        lay.addWidget(host)
        host.setCentralWidget(QWidget(host))
        dock = FluentDockWidget("嵌入面板", host, objectName="embedded_d1", widget=QWidget())
        host.addDock(dock, Qt.DockWidgetArea.RightDockWidgetArea)
        container.resize(800, 500)
        container.show()
        _pump()
        self.assertTrue(dock.isVisible())
        container.close()
        container.deleteLater()

    def test_demo_smoke_offscreen(self):
        import importlib.util
        from pathlib import Path

        demo_path = Path(__file__).resolve().parent.parent / "examples" / "layout" / "professional_layout_demo.py"
        spec = importlib.util.spec_from_file_location("m5_demo", demo_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        win = mod.ProfessionalLayoutDemo()
        win.show()
        _pump(20)
        # Switch theme & density
        win.themeCombo.setCurrentIndex(1)
        win.densityCombo.setCurrentIndex(1)
        _pump(20)
        # Resize across breakpoints (hiding docks first so narrow breakpoint <=640 is genuinely reachable)
        win._onToggleAllDocks()
        _pump(20)
        self.assertLessEqual(win.minimumSizeHint().width(), 640, "Demo minimum width must allow reaching COMPACT <=640")
        win.resize(1120, 720)
        _pump(20)
        self.assertEqual(win.adaptiveLayout.currentBreakpoint(), Breakpoint.EXPANDED)
        win.resize(820, 720)
        _pump(20)
        self.assertEqual(win.adaptiveLayout.currentBreakpoint(), Breakpoint.MEDIUM)
        win.resize(520, 720)
        _pump(20)
        self.assertEqual(win.adaptiveLayout.currentBreakpoint(), Breakpoint.COMPACT)
        win.resize(1180, 760)
        _pump(20)
        # Verify ListDetailsView panes are properly layout-managed when tab 2 is shown wide
        win.tabs.setCurrentIndex(2)
        win.resize(1180, 760)
        _pump(20)
        self.assertGreaterEqual(win.listDetails._sideBySideLayout.indexOf(win.listDetails._listPane), 0)
        self.assertGreaterEqual(win.listDetails._sideBySideLayout.indexOf(win.listDetails._detailPane), 0)
        # Save/restore/reset layout and verify toggleDocksBtn stays synced with actual dock visibility
        win._onToggleAllDocks()  # show all
        _pump()
        self.assertEqual(win.toggleDocksBtn.text(), "隐藏停靠栏")
        win._onSaveLayout()
        win._onToggleAllDocks()  # hide all
        _pump()
        self.assertEqual(win.toggleDocksBtn.text(), "显示停靠栏")
        win._onRestoreLayout()  # restores all visible
        _pump()
        self.assertEqual(win.toggleDocksBtn.text(), "隐藏停靠栏")
        # Badge tracks active ListDetailsView tab breakpoint
        win.tabs.setCurrentIndex(2)
        win._onToggleAllDocks()  # hide all so window shrinks
        win.resize(850, 720)
        _pump(20)
        self.assertIn("中屏", win.bpBadge.text())
        win.resize(1250, 720)
        _pump(20)
        self.assertIn("宽屏", win.bpBadge.text())
        win.dockWidget("dock_output").close()
        _pump()
        win._onResetDefaultLayout()
        _pump()
        self.assertTrue(win.dockWidget("dock_output").isVisible())
        self.assertEqual(win.toggleDocksBtn.text(), "隐藏停靠栏")
        win.close()
        win.deleteLater()
        resetDesignTokens()
        setTheme(Theme.LIGHT)


if __name__ == "__main__":
    unittest.main()
