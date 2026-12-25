# coding: utf-8
"""
M1 stability regression tests (offscreen, reproducible with stdlib unittest).

Run:
    QT_QPA_PLATFORM=offscreen D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m1_stability.py -v
"""

import importlib.util
import os
import statistics
import subprocess
import sys
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QObject,
    QPersistentModelIndex,
    QSortFilterProxyModel,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QAccessible,
    QAction,
    QColor,
    QFont,
    QIcon,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import qfluentwidgets as q
from qfluentwidgets.components.charts.chart_manager import ChartManager
from qfluentwidgets.window.drawer_window import Drawer, DrawerWindow


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush_events():
    app = _get_app()
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def _click_header(table, times=1, column=0):
    for _ in range(times):
        table.horizontalHeader().sectionClicked.emit(column)


def _table_rows(table):
    return [
        [
            table.item(r, c).text() if table.item(r, c) is not None else None
            for c in range(table.columnCount())
        ]
        for r in range(table.rowCount())
    ]


def _make_sample_table():
    t = q.SortableTableWidget()
    t.setColumnCount(2)
    t.setRowCount(4)
    pm = QPixmap(8, 8)
    pm.fill(QColor("red"))
    icon = QIcon(pm)
    for r, (a, b) in enumerate([("z", "a"), ("b", "b"), ("m", "c"), (None, "d")]):
        if a is not None:
            ia = QTableWidgetItem(a)
            ia.setIcon(icon)
            t.setItem(r, 0, ia)
        ib = QTableWidgetItem(b)
        ib.setData(Qt.UserRole, r + 104)
        ib.setCheckState(Qt.Checked)
        ib.setForeground(QColor("blue"))
        ib.setBackground(QColor("yellow"))
        f = QFont()
        f.setBold(True)
        ib.setFont(f)
        ib.setToolTip(f"tip-{b}")
        t.setItem(r, 1, ib)
        vh = QTableWidgetItem(f"R{r}")
        t.setVerticalHeaderItem(r, vh)
    return t


class TestM1Stability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        self._orig_theme_color = q.qconfig.get(q.qconfig.themeColor)

    def tearDown(self):
        q.setTheme(q.Theme.LIGHT)
        q.setThemeColor(self._orig_theme_color)
        _flush_events()

    # ------------------------------------------------------------------
    # P0-01: SortableTableWidget data integrity, sparse rows, editing
    # ------------------------------------------------------------------
    def test_p0_01_sparse_rows_roles_formats_selection_preserved(self):
        t = _make_sample_table()
        t.setRowHeight(2, 52)
        t.setRowHidden(0, True)
        orig_ids = [t.rowId(r) for r in range(4)]
        item_b = t.item(1, 1)
        t.setCurrentCell(1, 1)
        t.item(1, 0).setText("zz")
        before = _table_rows(t)

        # desc -> asc -> restore
        for step in range(3):
            _click_header(t)
            self.assertEqual(t.rowCount(), 4)
            self.assertEqual(sorted(_table_rows(t), key=lambda x: x[1]), before)
            self.assertIs(t.currentItem(), item_b)
            self.assertTrue(item_b.isSelected())
            self.assertEqual(item_b.data(Qt.UserRole), 105)
            self.assertEqual(item_b.checkState(), Qt.Checked)
            self.assertEqual(item_b.foreground().color(), QColor("blue"))
            self.assertEqual(item_b.background().color(), QColor("yellow"))
            self.assertTrue(item_b.font().bold())
            self.assertEqual(item_b.toolTip(), "tip-b")
            self.assertFalse(t.item(t.currentRow(), 0).icon().isNull())
            self.assertEqual(
                t.verticalHeaderItem(t.currentRow()).text(), "R1"
            )
            r_c = next(r for r in range(4) if t.item(r, 1).text() == "c")
            self.assertEqual(t.rowHeight(r_c), 52)
            r_a = next(r for r in range(4) if t.item(r, 1).text() == "a")
            self.assertTrue(t.isRowHidden(r_a))

        self.assertEqual(_table_rows(t), before)
        self.assertEqual([t.rowId(r) for r in range(4)], orig_ids)
        t.close()
        t.deleteLater()

    def test_p0_01_edits_after_sort_and_row_mutations(self):
        t = _make_sample_table()
        _click_header(t)  # desc
        r_b = next(r for r in range(4) if t.item(r, 1).text() == "b")
        t.item(r_b, 0).setText("aa")
        _click_header(t, times=2)  # asc -> restore
        self.assertEqual(_table_rows(t)[1], ["aa", "b"])

        # Remove & insert rows while sorting
        _click_header(t)
        t.removeRow(1)
        t.insertRow(0)
        t.setItem(0, 0, QTableWidgetItem("new"))
        t.setItem(0, 1, QTableWidgetItem("new"))
        pre = _table_rows(t)
        _click_header(t, times=2)
        self.assertEqual(
            sorted(_table_rows(t), key=str),
            sorted(pre, key=str),
        )
        # setItem(r, c, None) must not crash
        t.setItem(0, 0, None)
        _click_header(t)
        self.assertEqual(t.rowCount(), 4)
        t.close()
        t.deleteLater()

    def test_p0_01_active_editor_committed_before_sort(self):
        t = _make_sample_table()
        t.removeRow(3)
        t.show()
        t.setCurrentCell(0, 0)
        t.editItem(t.item(0, 0))
        self.app.processEvents()
        editor = self.app.focusWidget()
        self.assertIsInstance(editor, QLineEdit)
        editor.setText("a")
        _click_header(t)  # desc: m, b, a
        self.app.processEvents()
        self.assertEqual(_table_rows(t), [["m", "c"], ["b", "b"], ["a", "a"]])
        t.close()
        t.deleteLater()

    def test_p0_01_cell_widget_and_persistent_index_follow_row(self):
        t = _make_sample_table()
        button = QPushButton("b")
        t.setCellWidget(1, 1, button)
        pidx = QPersistentModelIndex(t.model().index(1, 1))
        _click_header(t)  # desc
        _flush_events()
        r_b = next(r for r in range(4) if t.item(r, 1).text() == "b")
        self.assertIs(t.cellWidget(r_b, 1), button)
        self.assertEqual(pidx.row(), r_b)
        self.assertEqual(pidx.data(), "b")

        # restore
        _click_header(t, times=2)
        _flush_events()
        self.assertIs(t.cellWidget(1, 1), button)
        self.assertEqual(pidx.row(), 1)
        self.assertEqual(pidx.data(), "b")
        t.close()
        t.deleteLater()

    def test_p0_01_equal_keys_stable_descending(self):
        t = _make_sample_table()
        t.setSortKeyFunction(0, lambda r: 1)
        _click_header(t)  # desc with equal keys must preserve relative order
        self.assertEqual(
            _table_rows(t),
            [["z", "a"], ["b", "b"], ["m", "c"], [None, "d"]],
        )
        t.close()
        t.deleteLater()

    # ------------------------------------------------------------------
    # P0-02: SortableTableView tri-state proxy & two-state plain model
    # ------------------------------------------------------------------
    def test_p0_02_proxy_tristate_and_column_switch(self):
        v = q.SortableTableView()
        src = QStandardItemModel()
        for row in [("b", "2"), ("c", "1"), ("a", "3")]:
            src.appendRow([QStandardItem(row[0]), QStandardItem(row[1])])
        proxy = QSortFilterProxyModel()
        proxy.setSourceModel(src)
        v.setModel(proxy)
        self.assertTrue(v.canRestoreOriginalOrder())

        for expect in ["cba", "abc", "bca"]:
            _click_header(v, column=0)
            vals = "".join(v.model().index(r, 0).data() for r in range(3))
            self.assertEqual(vals, expect)
        self.assertEqual(v.getSortColumn(), -1)
        self.assertEqual(v.horizontalHeader().sortIndicatorSection(), -1)

        # Switch column starts descending
        _click_header(v, column=0)
        _click_header(v, column=1)
        self.assertEqual(v.getSortColumn(), 1)
        self.assertEqual(v.getSortOrder(), Qt.DescendingOrder)
        self.assertEqual(
            "".join(v.model().index(r, 1).data() for r in range(3)),
            "321",
        )
        v.close()
        v.deleteLater()

    def test_p0_02_plain_model_two_state_no_attribute_error(self):
        v = q.SortableTableView()
        src = QStandardItemModel()
        for c in "bca":
            src.appendRow(QStandardItem(c))
        v.setModel(src)
        self.assertFalse(v.canRestoreOriginalOrder())
        _click_header(v, times=3, column=0)  # desc -> asc -> desc
        self.assertEqual(v.getSortColumn(), 0)
        self.assertEqual(v.getSortOrder(), Qt.DescendingOrder)
        self.assertFalse(v._restore_original_order())
        self.assertEqual(v.getSortColumn(), 0)
        v.close()
        v.deleteLater()

    # ------------------------------------------------------------------
    # P1-01: Batch update, cache invalidation & performance
    # ------------------------------------------------------------------
    def test_p1_01_custom_sort_key_invalidates_cache(self):
        t = _make_sample_table()
        t.removeRow(3)
        t.setSortKeyFunction(0, lambda r: r[0])
        _click_header(t)
        self.assertEqual([r[0] for r in _table_rows(t)], ["z", "m", "b"])
        t.setSortKeyFunction(0, lambda r: r[1])
        _click_header(t)  # asc by col 1 text
        self.assertEqual([r[1] for r in _table_rows(t)], ["a", "b", "c"])
        t.close()
        t.deleteLater()

    def test_p1_01_batch_update_nesting_and_exception_safety(self):
        t = q.SortableTableWidget()
        t.setColumnCount(2)
        t.setRowCount(5)
        with self.assertRaises(RuntimeError):
            with t.batchUpdate():
                t.beginBatchUpdate()
                t.setItem(0, 0, QTableWidgetItem("x"))
                t.endBatchUpdate()
                raise RuntimeError("boom")
        self.assertTrue(t.updatesEnabled())
        self.assertEqual(t._batch_depth, 0)
        t.close()
        t.deleteLater()

    def test_p1_01_perf_400x4_and_8000_restore(self):
        results = {}
        for label, cls, use_batch in [
            ("TableWidget", q.TableWidget, False),
            ("SortableTableWidget(single)", q.SortableTableWidget, False),
            ("SortableTableWidget(batch)", q.SortableTableWidget, True),
        ]:
            writes, shows, sorts = [], [], []
            for _ in range(6):  # 1 warmup + 5 measured
                t = cls()
                t.setRowCount(400)
                t.setColumnCount(4)
                t0 = time.perf_counter()
                if use_batch:
                    with t.batchUpdate():
                        for r in range(400):
                            for c in range(4):
                                t.setItem(r, c, QTableWidgetItem(str(r + c)))
                else:
                    for r in range(400):
                        for c in range(4):
                            t.setItem(r, c, QTableWidgetItem(str(r + c)))
                t1 = time.perf_counter()
                t.show()
                self.app.processEvents()
                t2 = time.perf_counter()
                if cls is q.SortableTableWidget:
                    _click_header(t)
                t3 = time.perf_counter()
                writes.append(1000 * (t1 - t0))
                shows.append(1000 * (t2 - t1))
                sorts.append(1000 * (t3 - t2))
                t.close()
                t.deleteLater()
                _flush_events()
            results[label] = [round(statistics.median(x[1:]), 2) for x in (writes, shows, sorts)]

        print("\n[P1-01 Perf 400x4 median ms (write/show/sort)]", results)
        self.assertLess(results["SortableTableWidget(batch)"][0], 50.0)

        # 8000-row restore regression check (must not be quadratic)
        t = q.SortableTableWidget()
        t.setColumnCount(1)
        t.setRowCount(8000)
        with t.batchUpdate():
            for r in range(8000):
                t.setItem(r, 0, QTableWidgetItem(str(r)))
        timings = []
        for _ in range(3):
            s = time.perf_counter()
            _click_header(t)
            timings.append(round((time.perf_counter() - s) * 1000, 1))
        print("[P1-01 Perf 8000 rows desc/asc/restore ms]", timings)
        self.assertLess(timings[2], 250.0)
        t.close()
        t.deleteLater()

    # ------------------------------------------------------------------
    # P1-02: CommandBar & CommandBarView
    # ------------------------------------------------------------------
    def test_p1_02_command_bar_actions_overflow_and_spacing(self):
        for orient in (Qt.Horizontal, Qt.Vertical):
            bar = q.CommandBar()
            bar.setOrientation(orient)
            a = QAction("A", bar)
            bar.setSpacing(7)
            self.assertEqual(bar.spacing(), 7)
            bar.setSpaing(8)
            self.assertEqual(bar.spacing(), 8)
            for _ in range(3):
                self.assertIsNotNone(bar.addAction(a))
                bar.removeAction(a)
                self.assertNotIn(a, bar.actions())
                bar.addHiddenAction(a)
                bar.removeHiddenAction(a)
                self.assertNotIn(a, bar.actions())
                self.assertTrue(bar.moreButton.isHidden())
            bar.deleteLater()

        # Empty bar with hidden action must not crash _visibleWidgets
        empty_bar = q.CommandBar()
        empty_bar.resize(0, 36)
        ha = QAction("H", empty_bar)
        empty_bar.addHiddenAction(ha)
        empty_bar.updateGeometry()
        empty_bar.removeHiddenAction(ha)
        self.assertTrue(empty_bar.moreButton.isHidden())
        empty_bar.deleteLater()

        # Narrow <-> wide resize and repeated remove/re-add trigger count
        for cls in (q.CommandBar, q.ResponsiveCommandBar, q.MovableCommandBar):
            bar = cls()
            acts = [QAction(str(i), bar) for i in range(8)]
            bar.addActions(acts)
            bar.resize(90, 36)
            bar.show()
            self.app.processEvents()
            target = acts[6]
            calls = []
            target.triggered.connect(lambda checked=False: calls.append(checked))
            for _ in range(3):
                bar.removeAction(target)
                btn = bar.addAction(target)
                self.app.processEvents()
                self.assertIn(target, bar.actions())
                self.assertEqual(len(bar.commandButtons), 8)
                btn.click()
            self.assertEqual(len(calls), 3)
            bar.resize(800, 36)
            self.app.processEvents()
            self.assertTrue(bar.moreButton.isHidden())
            bar.close()
            bar.deleteLater()

        # CommandBarView setSpacing / setSpaing / removeHiddenAction
        view = q.CommandBarView()
        view.setSpacing(6)
        self.assertEqual(view.spacing(), 6)
        view.setSpaing(10)
        self.assertEqual(view.spacing(), 10)
        va = QAction("VH", view)
        view.addHiddenAction(va)
        view.removeHiddenAction(va)
        self.assertNotIn(va, view.actions())
        self.assertTrue(view.bar.moreButton.isHidden())
        view.deleteLater()

    # ------------------------------------------------------------------
    # P1-03 & P1-04: Drawer resizing & theme switching (+ DrawingView)
    # ------------------------------------------------------------------
    def test_p1_03_04_drawer_resize_and_theme(self):
        q.setTheme(q.Theme.LIGHT)
        expected = {
            "left": ((0, 0, 210, 640), (0, 0, 210, 450)),
            "top": ((0, 0, 910, 210), (0, 0, 750, 210)),
            "right": ((700, 0, 210, 640), (540, 0, 210, 450)),
            "bottom": ((0, 430, 910, 210), (0, 240, 750, 210)),
        }
        for direction, (g1, g2) in expected.items():
            dw = DrawerWindow()
            dw.resize(800, 500)
            dw.show()
            dw.show_drawer(direction, 210)
            # Resize mid-animation
            QTest.qWait(70)
            dw.resize(910, 640)
            QTest.qWait(310)
            drawer = dw.active_drawer
            self.assertEqual(drawer.geometry().getRect(), g1)
            dw.resize(750, 450)
            QTest.qWait(30)
            self.assertEqual(drawer.geometry().getRect(), g2)

            # Theme switch light -> dark -> light & accent color
            light_ss = drawer.styleSheet()
            q.setTheme(q.Theme.DARK)
            self.app.processEvents()
            dark_ss = drawer.styleSheet()
            self.assertNotEqual(light_ss, dark_ss)
            self.assertIn("#2c2c2c", dark_ss.lower())
            self.assertIn(":disabled", dark_ss.lower())
            q.setThemeColor("#ff5500")
            self.app.processEvents()
            self.assertIn(q.ThemeColor.PRIMARY.name().lower(), drawer.styleSheet().lower())
            q.setTheme(q.Theme.LIGHT)
            self.app.processEvents()
            self.assertIn("#ffffff", drawer.styleSheet().lower())
            dw.close()
            dw.deleteLater()
            _flush_events()

        # Standalone Drawer inside plain QWidget
        host = QWidget()
        host.resize(500, 400)
        d = Drawer(host, "right")
        host.show()
        d.show_drawer(180)
        QTest.qWait(300)
        host.resize(700, 600)
        self.app.processEvents()
        self.assertEqual(d.geometry().getRect(), (520, 0, 180, 600))
        host.close()
        host.deleteLater()

    @unittest.skipUnless(importlib.util.find_spec("numpy") is not None, "需要 numpy 可选依赖")
    def test_p1_04_drawing_view_config_panel_theme(self):
        from qfluentwidgets.components.vispy.drawing_view import ConfigPanel, PropertyGroup

        q.setTheme(q.Theme.LIGHT)
        panel = ConfigPanel()
        self.assertTrue(panel.testAttribute(Qt.WA_StyledBackground))
        light_ss = panel.styleSheet()
        q.setTheme(q.Theme.DARK)
        self.app.processEvents()
        dark_ss = panel.styleSheet()
        self.assertNotEqual(light_ss, dark_ss)
        self.assertIn("39, 39, 39", dark_ss)
        self.assertIn(":disabled", dark_ss.lower())
        q.setThemeColor("#11aa88")
        self.app.processEvents()
        self.assertIn(q.ThemeColor.PRIMARY.name().lower(), panel.styleSheet().lower())

        pg = PropertyGroup("Props")
        pg.addSeparator()
        sep = pg.findChild(QWidget, "drawingSeparator")
        self.assertIsNotNone(sep)
        sep_dark = sep.styleSheet()
        q.setTheme(q.Theme.LIGHT)
        self.app.processEvents()
        self.assertNotEqual(sep_dark, sep.styleSheet())
        panel.deleteLater()
        pg.deleteLater()

    # ------------------------------------------------------------------
    # P1-05: FluentWidget title label styling order independence
    # ------------------------------------------------------------------
    def test_p1_05_title_colors_order_independent(self):
        w = q.FluentWindow()
        styles = []
        for rev in (False, True):
            calls = [
                (w.setWindowTitleBarColor, "#555555"),
                (w.setWindowTitleColor, "#eeeeee"),
            ]
            if rev:
                calls.reverse()
            for fn, color in calls:
                fn(color)
            ss = w.titleBar.titleLabel.styleSheet().lower()
            self.assertIn("555555", ss)
            self.assertIn("eeeeee", ss)
            styles.append(ss)
        self.assertEqual(styles[0], styles[1])
        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # P1-06: Optional dependency isolation & wildcard compatibility
    # ------------------------------------------------------------------
    def test_p1_06_import_without_numpy_and_wildcard_compat(self):
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"

        # 1. Blocked optional deps: base & wildcard imports succeed, PushButton works
        code_blocked = (
            "import sys; sys.path.insert(0, %r)\n"
            "class Block:\n"
            "    def find_spec(self, name, path, target=None):\n"
            "        if name.split('.')[0] in ('numpy','vispy','scipy','PIL','colorthief','OpenGL'):\n"
            "            raise ModuleNotFoundError(name)\n"
            "        return None\n"
            "sys.meta_path.insert(0, Block())\n"
            "from PySide6.QtWidgets import QApplication\n"
            "app = QApplication([])\n"
            "ns = {}\n"
            "exec('from qfluentwidgets import *', ns)\n"
            "assert 'PushButton' in ns and 'VispyWidget3D' not in ns and 'vispy' not in ns\n"
            "assert ns['PushButton']('OK').text() == 'OK'\n"
            "ns2 = {}\n"
            "exec('from qfluentwidgets.components import *', ns2)\n"
            "assert 'TableWidget' in ns2 and 'VispyWidget3D' not in ns2 and 'vispy' not in ns2\n"
            "try:\n"
            "    import qfluentwidgets.components.vispy\n"
            "    raise AssertionError('expected ModuleNotFoundError')\n"
            "except ModuleNotFoundError:\n"
            "    pass\n"
            "print('OK')\n"
        ) % REPO_ROOT
        r1 = subprocess.run(
            [sys.executable, "-B", "-c", code_blocked],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r1.returncode, 0, r1.stderr + r1.stdout)

        # 2. With NumPy available: base import does not eagerly import vispy,
        #    while wildcard and explicit imports still expose Vispy symbols and vispy module alias,
        #    and __version__ / __author__ remain explicit only (not in wildcard).
        if importlib.util.find_spec("numpy") is None:
            return
        code_with_numpy = (
            "import sys; sys.path.insert(0, %r)\n"
            "import qfluentwidgets as q\n"
            "assert 'qfluentwidgets.components.vispy' not in sys.modules\n"
            "assert q.__version__ and q.__author__\n"
            "assert '__version__' not in q.__all__ and '__author__' not in q.__all__\n"
            "from qfluentwidgets import vispy as top_vispy\n"
            "from qfluentwidgets.components import vispy as comp_vispy\n"
            "assert top_vispy is comp_vispy\n"
            "ns = {}\n"
            "exec('from qfluentwidgets import *', ns)\n"
            "assert 'vispy' in ns and ns['vispy'] is top_vispy\n"
            "assert 'VispyWidget3D' in ns and 'DrawingView' in ns\n"
            "assert '__version__' not in ns and '__author__' not in ns\n"
            "assert 'sys' not in ns and 'importlib' not in ns\n"
            "ns2 = {}\n"
            "exec('from qfluentwidgets.components import *', ns2)\n"
            "assert 'vispy' in ns2 and ns2['vispy'] is comp_vispy\n"
            "assert 'VispyCanvas2D' in ns2 and 'DrawingView' in ns2\n"
            "assert 'sys' not in ns2 and 'importlib' not in ns2\n"
            "print('OK')\n"
        ) % REPO_ROOT
        r2 = subprocess.run(
            [sys.executable, "-B", "-c", code_with_numpy],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)

    # ------------------------------------------------------------------
    # P1-07: TopNavigationBar keyboard & accessibility
    # ------------------------------------------------------------------
    def test_p1_07_top_nav_keyboard_roving_focus_and_accessibility(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        start = QLineEdit()
        n = q.TopNavigationBar()
        end = QLineEdit()
        calls = []
        layout.addWidget(start)
        layout.addWidget(n)
        for k in "abc":
            n.addItem(
                k,
                q.FluentIcon.HOME,
                k,
                onClick=lambda checked=False, k=k: calls.append(k),
            )
        layout.addWidget(end)
        w.resize(950, 300)
        w.show()
        start.setFocus()
        self.app.processEvents()

        n.widget("b").setEnabled(False)
        n.setTextVisible(False)

        # Icon mode keeps accessibleName, toolTip, non-NoFocus, PageTab role
        for k in "abc":
            btn = n.widget(k)
            self.assertNotEqual(btn.focusPolicy(), Qt.NoFocus)
            self.assertEqual(btn.accessibleName(), k)
            self.assertEqual(btn.toolTip(), k)
            ac = QAccessible.queryAccessibleInterface(btn)
            self.assertIsNotNone(ac)
            self.assertEqual(ac.role(), QAccessible.Role.PageTab)
            self.assertEqual(ac.text(QAccessible.Text.Name), k)

        # Tab enters nav group -> Right skips disabled b -> Return activates c
        QTest.keyClick(start, Qt.Key_Tab)
        self.app.processEvents()
        self.assertIs(self.app.focusWidget(), n.widget("a"))

        QTest.keyClick(n.widget("a"), Qt.Key_Right)
        self.app.processEvents()
        self.assertIs(self.app.focusWidget(), n.widget("c"))

        # Focused button renders without error in icon mode
        pm = n.widget("c").grab()
        self.assertFalse(pm.isNull())

        QTest.keyClick(n.widget("c"), Qt.Key_Return)
        self.app.processEvents()
        self.assertEqual(calls, ["c"])
        self.assertIs(n.currentItem(), n.widget("c"))

        # Tab exits nav group to end
        QTest.keyClick(n.widget("c"), Qt.Key_Tab)
        self.app.processEvents()
        self.assertIs(self.app.focusWidget(), end)

        # Disabling active stop keeps another stop reachable
        n.widget("c").setEnabled(False)
        start.setFocus()
        self.app.processEvents()
        QTest.keyClick(start, Qt.Key_Tab)
        self.app.processEvents()
        self.assertIs(self.app.focusWidget(), n.widget("a"))

        # Hiding active stop keeps re-enabled c reachable
        n.widget("c").setEnabled(True)
        n.widget("a").hide()
        start.setFocus()
        self.app.processEvents()
        QTest.keyClick(start, Qt.Key_Tab)
        self.app.processEvents()
        self.assertIs(self.app.focusWidget(), n.widget("c"))

        # Removing active stop keeps re-shown a reachable
        n.widget("a").show()
        n.removeWidget("c")
        start.setFocus()
        self.app.processEvents()
        QTest.keyClick(start, Qt.Key_Tab)
        self.app.processEvents()
        self.assertIs(self.app.focusWidget(), n.widget("a"))

        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # P2-01: ChartManager signal disconnect & sender validation
    # ------------------------------------------------------------------
    def test_p2_01_chart_manager_lifecycle(self):
        class FakeChart(QObject):
            pageReloaded = Signal()

            def __init__(self):
                super().__init__()
                self.count = 0

            def setOption(self, config):
                self.count += 1

        mgr = ChartManager()
        a = FakeChart()
        b = FakeChart()
        c = FakeChart()

        # Unregister A then register B with same ID
        mgr.register_chart("id", a, {})
        mgr.unregister_chart("id")
        mgr.register_chart("id", b, {})
        a.pageReloaded.emit()
        self.assertEqual(b.count, 0)

        # Re-register B does not double connect
        mgr.register_chart("id", b, {})
        b.pageReloaded.emit()
        self.assertEqual(b.count, 1)

        # Direct replacement disconnects old instance
        mgr.register_chart("id", c, {})
        b.pageReloaded.emit()
        self.assertEqual(c.count, 0)
        c.pageReloaded.emit()
        self.assertEqual(c.count, 1)

        # clear_all disconnects all
        mgr.clear_all()
        c.pageReloaded.emit()
        self.assertEqual(c.count, 1)

        # Destroyed old widget does not remove new widget; destroyed new widget auto-unregisters
        mgr.register_chart("id", b, {})
        a.deleteLater()
        _flush_events()
        self.assertIs(mgr.get_chart_widget("id"), b)
        b.deleteLater()
        _flush_events()
        self.assertEqual(mgr.get_registered_charts(), [])

        # Destroyed manager disconnects live widget
        live = FakeChart()
        mgr.register_chart("live", live, {})
        mgr.deleteLater()
        _flush_events()
        live.pageReloaded.emit()
        self.assertEqual(live.count, 0)
        live.deleteLater()


if __name__ == "__main__":
    unittest.main(verbosity=2)
