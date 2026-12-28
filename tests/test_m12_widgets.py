# coding:utf-8
"""M12.3 regression tests for modularized data_grid, command_bar, adaptive_layout, and menu."""
import ast
from datetime import date, datetime
from decimal import Decimal
import gc
import os
import pathlib
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QDateTime, QEvent, QModelIndex, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QIcon, QKeyEvent, QMouseEvent, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QWidget

import qfluentwidgets.components.layout.adaptive_layout as adaptive_mod
import qfluentwidgets.components.layout._adaptive_layout as adaptive_pkg
import qfluentwidgets.components.layout._adaptive_layout.base as adaptive_base
import qfluentwidgets.components.layout._adaptive_layout.geometry as adaptive_geom
import qfluentwidgets.components.layout._adaptive_layout.panel as adaptive_panel
import qfluentwidgets.components.layout._adaptive_layout.types as adaptive_types
from qfluentwidgets.components.layout._m5_utils import Breakpoint

import qfluentwidgets.components.widgets.command_bar as cb_mod
import qfluentwidgets.components.widgets._command_bar as cb_pkg
import qfluentwidgets.components.widgets._command_bar.binding as cb_binding
import qfluentwidgets.components.widgets._command_bar.focus as cb_focus
import qfluentwidgets.components.widgets._command_bar.overflow as cb_overflow
import qfluentwidgets.components.widgets._command_bar.widgets as cb_widgets

import qfluentwidgets.components.widgets.data_grid as dg_mod
import qfluentwidgets.components.widgets._data_grid as dg_pkg
import qfluentwidgets.components.widgets._data_grid.delegates as dg_delegates
import qfluentwidgets.components.widgets._data_grid.model as dg_model
import qfluentwidgets.components.widgets._data_grid.proxy as dg_proxy
import qfluentwidgets.components.widgets._data_grid.types as dg_types

import qfluentwidgets.components.widgets.menu as menu_mod
import qfluentwidgets.components.widgets._menu as menu_pkg
import qfluentwidgets.components.widgets._menu.animation as menu_anim
import qfluentwidgets.components.widgets._menu.delegates as menu_delegates
import qfluentwidgets.components.widgets._menu.state as menu_state

from qfluentwidgets.common.design_tokens import designTokens


_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _ensureApp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _flushDeferredDeletes() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()
    gc.collect()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


def _makeSolidIcon(color: Qt.GlobalColor = Qt.blue) -> QIcon:
    pm = QPixmap(16, 16)
    pm.fill(color)
    return QIcon(pm)


class TestM12ModuleBoundaries(unittest.TestCase):
    """Ensure genuine modular splits with preserved object identity and no pseudo-splitting."""

    def test_no_exec_or_star_imports_in_target_modules(self):
        paths = [
            _REPO_ROOT / "qfluentwidgets/components/widgets/data_grid.py",
            _REPO_ROOT / "qfluentwidgets/components/widgets/command_bar.py",
            _REPO_ROOT / "qfluentwidgets/components/layout/adaptive_layout.py",
            _REPO_ROOT / "qfluentwidgets/components/widgets/menu.py",
        ]
        for subpkg in ("_data_grid", "_command_bar", "_menu"):
            paths.extend((_REPO_ROOT / "qfluentwidgets/components/widgets" / subpkg).glob("*.py"))
        paths.extend((_REPO_ROOT / "qfluentwidgets/components/layout/_adaptive_layout").glob("*.py"))

        for path in paths:
            src = path.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        self.assertNotEqual(alias.name, "*", f"Star import forbidden in {path}")
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotEqual(node.func.id, "exec", f"exec() forbidden in {path}")

    def test_exported_class_and_function_identity(self):
        # data_grid
        for name in ("DataColumn", "DataColumnType", "RawValueRole", "SortValueRole", "RowIdRole",
                     "StatusLevelRole", "ColumnTypeRole", "ColumnSpecRole"):
            self.assertIs(getattr(dg_mod, name), getattr(dg_types, name))
        self.assertIs(dg_mod.FluentDataGridModel, dg_model.FluentDataGridModel)
        self.assertIs(dg_mod.FluentDataGridProxyModel, dg_proxy.FluentDataGridProxyModel)
        for name in ("DataGridDelegateBase", "DataGridTextDelegate", "DataGridNumberDelegate",
                     "DataGridDateDelegate", "DataGridStatusDelegate", "_DataGridHeaderView",
                     "_NumberEditorEventFilter", "_DataGridDispatcherDelegate"):
            self.assertIs(getattr(dg_mod, name), getattr(dg_delegates, name))

        # command_bar
        for name in ("CommandButton", "CommandToolTipFilter", "MoreActionsButton", "CommandSeparator",
                     "CommandMenuItemDelegate", "CommandMenu", "DockPosition"):
            self.assertIs(getattr(cb_mod, name), getattr(cb_widgets, name))
        self.assertIs(cb_mod._disconnectBarActionWatchers, cb_binding.disconnectBarActionWatchers)

        # adaptive_layout
        for name in ("AdaptiveLayoutMode", "AdaptivePanelMode", "AdaptivePanelCompactMode",
                     "AdaptivePanelMediumMode"):
            self.assertIs(getattr(adaptive_mod, name), getattr(adaptive_types, name))
        self.assertIs(adaptive_mod._ResponsiveLayoutBase, adaptive_base._ResponsiveLayoutBase)
        self.assertIs(adaptive_mod._EmbeddedPanelDrawer, adaptive_panel._EmbeddedPanelDrawer)
        self.assertIs(adaptive_mod.AdaptivePanel, adaptive_panel.AdaptivePanel)

        # menu
        for name in ("MenuAnimationType", "MenuIndicatorType", "_isQtObjectValid",
                     "_disconnectAllMenuActionConnections"):
            self.assertIs(getattr(menu_mod, name), getattr(menu_state, name))
        for name in ("CustomMenuStyle", "SubMenuItemWidget", "MenuItemDelegate",
                     "ShortcutMenuItemDelegate", "IndicatorMenuItemDelegate",
                     "CheckableMenuItemDelegate", "RadioIndicatorMenuItemDelegate",
                     "CheckIndicatorMenuItemDelegate", "createCheckableMenuItemDelegate"):
            self.assertIs(getattr(menu_mod, name), getattr(menu_delegates, name))
        for name in ("MenuAnimationManager", "DummyMenuAnimationManager", "DropDownMenuAnimationManager",
                     "PullUpMenuAnimationManager", "FadeInDropDownMenuAnimationManager",
                     "FadeInPullUpMenuAnimationManager"):
            self.assertIs(getattr(menu_mod, name), getattr(menu_anim, name))

    def test_subpackage_exports_present(self):
        self.assertIn("FluentDataGridModel", dg_pkg.__all__)
        self.assertIn("computeOverflowSelection", cb_pkg.__all__)
        self.assertIn("computeGridColumnCount", adaptive_pkg.__all__)
        self.assertIn("resolveEditMenuActionKeys", menu_pkg.__all__)

    def test_public_modules_match_baseline_wildcard_exports(self):
        import subprocess

        pairs = [
            ("qfluentwidgets/components/widgets/data_grid.py", dg_mod),
            ("qfluentwidgets/components/widgets/command_bar.py", cb_mod),
            ("qfluentwidgets/components/layout/adaptive_layout.py", adaptive_mod),
            ("qfluentwidgets/components/widgets/menu.py", menu_mod),
        ]
        # Spot-check key historical project exports and identities
        from qfluentwidgets.components.widgets.number_box import NumberBox
        from qfluentwidgets.common.icon import FluentIcon
        from qfluentwidgets.common.config import isDarkTheme as cfg_is_dark
        from qfluentwidgets.common.style_sheet import isDarkTheme as ss_is_dark, themeColor

        self.assertIn("NumberBox", dg_mod.__all__)
        self.assertIs(dg_mod.NumberBox, NumberBox)
        self.assertIn("FIF", dg_mod.__all__)
        self.assertIs(dg_mod.FIF, FluentIcon)
        self.assertIn("FluentIcon", cb_mod.__all__)
        self.assertIs(cb_mod.FluentIcon, FluentIcon)
        self.assertIs(cb_mod.isDarkTheme, ss_is_dark)
        self.assertIn("ResponsiveBreakpoints", adaptive_mod.__all__)
        self.assertIn("FIF", menu_mod.__all__)
        self.assertIs(menu_mod.FIF, FluentIcon)
        self.assertIs(menu_mod.isDarkTheme, cfg_is_dark)
        self.assertIs(menu_mod.themeColor, themeColor)

        for rel_path, mod in pairs:
            all_list = mod.__all__
            all_set = set(all_list)
            self.assertEqual(len(all_list), len(all_set), f"Duplicate entries in {mod.__name__}.__all__")
            self.assertTrue(
                all(not name.startswith("_") for name in all_list),
                f"Private symbol leaked into {mod.__name__}.__all__",
            )
            public_vars = {k for k in vars(mod) if not k.startswith("_")}
            self.assertEqual(all_set, public_vars, f"__all__ diverges from public vars in {mod.__name__}")

            try:
                old_src = subprocess.check_output(
                    ["git", "show", f"32106e2:{rel_path}"],
                    cwd=str(_REPO_ROOT),
                    stderr=subprocess.DEVNULL,
                ).decode("utf-8")
            except (OSError, subprocess.CalledProcessError):
                continue

            tree = ast.parse(old_src)
            old_non_under = set()
            for node in tree.body:
                if isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        n = alias.asname or alias.name
                        if not n.startswith("_"):
                            old_non_under.add(n)
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        n = alias.asname or alias.name.split(".")[0]
                        if not n.startswith("_"):
                            old_non_under.add(n)
                elif isinstance(node, (ast.ClassDef, ast.FunctionDef)):
                    if not node.name.startswith("_"):
                        old_non_under.add(node.name)
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and not target.id.startswith("_") and target.id != "__all__":
                            old_non_under.add(target.id)
            self.assertEqual(
                all_set,
                old_non_under,
                f"Wildcard exports diverge from 32106e2 in {mod.__name__}: "
                f"missing={sorted(old_non_under - all_set)} extra={sorted(all_set - old_non_under)}",
            )

    def test_no_vispy_loaded(self):
        # Root qfluentwidgets.__init__ currently imports image_utils (numpy/scipy/PIL, tracked by M11.2);
        # M12.3 modules must never eagerly pull in vispy.
        self.assertNotIn("vispy", sys.modules)


class TestM12DataGridModular(unittest.TestCase):
    """Pure helper, model/proxy atomicity, delegate precision, and lifecycle checks."""

    @classmethod
    def setUpClass(cls):
        cls.app = _ensureApp()

    def test_pure_type_and_sort_helpers(self):
        self.assertEqual(dg_types._normalizeValidationResult(None), (True, ""))
        self.assertEqual(dg_types._normalizeValidationResult(False)[0], False)
        self.assertEqual(dg_types._normalizeValidationResult("bad"), (False, "bad"))
        self.assertEqual(dg_types._normalizeValidationResult((True, "ignored")), (True, ""))
        self.assertEqual(dg_types._normalizeValidationResult((False, "nope")), (False, "nope"))

        dt = datetime(2026, 5, 1, 12, 30, 45)
        self.assertEqual(dg_types._formatDateValue(dt, "%Y-%m-%d %H:%M"), "2026-05-01 12:30")
        ok, parsed, err = dg_types._parseDateValue("2026-05-01", date(2020, 1, 1), "%Y-%m-%d")
        self.assertTrue(ok, err)
        self.assertIs(type(parsed), date)
        self.assertEqual(parsed, date(2026, 5, 1))

        # None / NaN always sort last in both ascending and descending modes
        self.assertFalse(dg_types._compareSortable(None, 1, descending=False))
        self.assertTrue(dg_types._compareSortable(1, None, descending=False))
        self.assertTrue(dg_types._compareSortable(float("nan"), 1, descending=True))
        self.assertFalse(dg_types._compareSortable(1, float("nan"), descending=True))
        self.assertTrue(dg_types._compareSortable(Decimal("1.5"), Decimal("2.0"), descending=False))

    def test_model_atomicity_immutable_id_and_proxy_mapping(self):
        cols = [
            dg_mod.DataColumn("id", "ID", editable=True),
            dg_mod.DataColumn("name", "名称", editable=True),
            dg_mod.DataColumn("score", "分数", dg_mod.DataColumnType.NUMBER, minimum=0, maximum=100, editable=True),
            dg_mod.DataColumn("when", "时间", dg_mod.DataColumnType.DATE, dateFormat="%Y-%m-%d %H:%M", editable=True),
        ]
        records = [
            {"id": "A", "name": "Alpha", "score": 80.123456789, "when": datetime(2026, 1, 2, 10, 20, 55)},
            {"id": "B", "name": "Beta", "score": None, "when": datetime(2026, 1, 1, 8, 0, 0)},
            {"id": "C", "name": "Gamma", "score": 95, "when": datetime(2026, 1, 3, 9, 15, 0)},
        ]
        grid = dg_mod.FluentDataGrid(columns=cols, records=records, idField="id")
        try:
            # Duplicate ID rejected
            with self.assertRaises(ValueError):
                grid.appendRecord({"id": "A", "name": "Dup", "score": 10})

            # Immutable idField rejected even with validate=False
            ok, _err = grid.updateRecord("A", {"id": "Z", "name": "Changed"}, validate=False)
            self.assertFalse(ok)
            self.assertEqual(grid.recordById("A")["name"], "Alpha")

            # Atomic batch update: invalid score prevents name mutation
            rejected = []
            grid.editRejected.connect(lambda rid, col, msg: rejected.append((rid, col, msg)))
            ok, _err = grid.updateRecord("A", {"name": "ShouldNotApply", "score": 150})
            self.assertFalse(ok)
            self.assertEqual(grid.recordById("A")["name"], "Alpha")
            self.assertEqual(grid.recordById("A")["score"], 80.123456789)
            self.assertEqual(len(rejected), 1)
            self.assertEqual(rejected[0][0], "A")
            self.assertEqual(rejected[0][1], "score")

            # Sorting keeps None last and preserves checked IDs
            grid.setRowChecked("C", True)
            grid.sortBy("score", Qt.DescendingOrder)
            self.assertEqual(grid.visibleRowIds(), ["C", "A", "B"])
            self.assertEqual(grid.checkedRowIds(), ["C"])

            # Filtering updates visible rows without losing checked state
            grid.setFilterText("alpha")
            self.assertEqual(grid.visibleRowIds(), ["A"])
            self.assertEqual(grid.checkedRowIds(), ["C"])

            # Untouched number and date editors preserve exact original values (float precision & seconds)
            grid.clearFilter()
            model = grid.sourceModel()
            score_idx = model.index(0, model.modelColumnForKey("score"))
            num_del = dg_mod.DataGridNumberDelegate(grid.view())
            num_ed = num_del.createEditor(grid.view(), grid.view().viewOptions() if hasattr(grid.view(), "viewOptions") else __import__("PySide6.QtWidgets", fromlist=["QStyleOptionViewItem"]).QStyleOptionViewItem(), score_idx)
            num_del.setEditorData(num_ed, score_idx)
            num_del.setModelData(num_ed, model, score_idx)
            self.assertEqual(model.recordById("A")["score"], 80.123456789)
            num_ed.deleteLater()

            when_idx = model.index(0, model.modelColumnForKey("when"))
            date_del = dg_mod.DataGridDateDelegate(grid.view())
            from PySide6.QtWidgets import QStyleOptionViewItem
            date_ed = date_del.createEditor(grid.view(), QStyleOptionViewItem(), when_idx)
            date_del.setEditorData(date_ed, when_idx)
            self.assertIn(":55", date_ed.text())
            date_del.setModelData(date_ed, model, when_idx)
            self.assertEqual(model.recordById("A")["when"].second, 55)
            date_ed.deleteLater()

            # Check column editorEvent toggles check state on click anywhere in cell
            chk_idx = model.index(0, 0)
            opt = QStyleOptionViewItem()
            opt.rect = QRect(0, 0, 42, 36)
            ev = QMouseEvent(QEvent.MouseButtonRelease, QPointF(5, 5), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
            handled = dg_mod.DataGridDelegateBase(grid.view()).editorEvent(ev, model, opt, chk_idx)
            self.assertTrue(handled)
            self.assertTrue(grid.isRowChecked("A"))
        finally:
            grid.deleteLater()
            QApplication.processEvents()

    def test_data_grid_create_destroy_30x(self):
        _flushDeferredDeletes()
        before = len(designTokens._subscribers)
        cols = [dg_mod.DataColumn("name", "名称")]
        for i in range(30):
            g = dg_mod.FluentDataGrid(columns=cols, records=[{"name": f"row-{i}"}])
            g.deleteLater()
            del g
            _flushDeferredDeletes()
        after = len(designTokens._subscribers)
        self.assertLessEqual(after, before + 2)


class TestM12CommandBarModular(unittest.TestCase):
    """Pure overflow/focus/binding helpers and shared QAction invariants."""

    @classmethod
    def setUpClass(cls):
        cls.app = _ensureApp()

    def test_pure_overflow_and_focus_helpers(self):
        # cleanSeparators
        self.assertEqual(cb_overflow.cleanSeparators(["|", "a", "|", "|", "b", "|"], lambda x: x == "|"), ["a", "|", "b"])
        self.assertEqual(cb_overflow.cleanSeparators(["|", "|"], lambda x: x == "|"), [])
        self.assertTrue(cb_overflow.hasSeparatorBetween(["a", "|", "b"], 0, 2, lambda x: x == "|"))
        self.assertFalse(cb_overflow.hasSeparatorBetween(["a", "b"], 0, 1, lambda x: x == "|"))

        # dedupeOverflowEntries
        self.assertEqual(cb_overflow.dedupeOverflowEntries([None, "a", None, None, "b", None]), ["a", None, "b"])

        # Priority overflow keeps pinned/high priority in original declaration order
        items = [
            ("low", 40, False, 1),
            ("|", 8, False, 0),
            ("high", 40, False, 10),
            ("pin", 40, True, 0),
        ]
        chosen = cb_overflow.computeOverflowSelection(
            items,
            available=130,
            spacing=4,
            fixedOverhead=0,
            moreSpan=36,
            hasHiddenActions=False,
            usePriority=True,
            itemSpan=lambda it: it[1],
            isSeparator=lambda it: it[0] == "|",
            itemRetentionKey=lambda idx, it: (0 if it[2] else 1, -it[3], idx),
        )
        self.assertEqual([it[0] for it in chosen], ["high", "pin"])

        # Adaptive style rules
        self.assertEqual(
            cb_overflow.resolveAdaptiveButtonStyle(
                Qt.ToolButtonIconOnly, availableWidth=600, compactWidth=400, adaptiveEnabled=True, isHorizontal=True
            ),
            Qt.ToolButtonTextBesideIcon,
        )
        self.assertEqual(
            cb_overflow.resolveButtonStyleForAction(Qt.ToolButtonIconOnly, hasIcon=False, text="Save"),
            Qt.ToolButtonTextOnly,
        )

        # Roving focus arrows
        self.assertEqual(cb_focus.resolveArrowTargetIndex(3, 0, Qt.Key_Left, True), 2)
        self.assertEqual(cb_focus.resolveArrowTargetIndex(3, 2, Qt.Key_Right, True), 0)
        self.assertEqual(cb_focus.resolveArrowTargetIndex(3, 0, Qt.Key_Up, False), 2)
        self.assertEqual(cb_focus.resolveArrowTargetIndex(3, 0, Qt.Key_End, True), 2)
        self.assertEqual(cb_focus.resolveArrowTargetIndex(3, 2, Qt.Key_Home, True), 0)
        self.assertIsNone(cb_focus.resolveArrowTargetIndex(3, 1, Qt.Key_Up, True))

    def test_shared_action_single_execution_disabled_and_lifecycle_30x(self):
        bar = cb_mod.CommandBar()
        triggered = []
        act1 = QAction(_makeSolidIcon(), "A", bar)
        act1.triggered.connect(lambda _checked=False: triggered.append("A"))
        act2 = QAction(_makeSolidIcon(), "B", bar)
        act2.setEnabled(False)
        btn1 = bar.addAction(act1, priority=10)
        btn2 = bar.addAction(act2, priority=1)
        try:
            self.assertIs(btn1.action(), act1)
            self.assertFalse(btn2.isEnabled())
            btn1.click()
            self.assertEqual(triggered, ["A"])
            act2.setEnabled(True)
            self.assertTrue(btn2.isEnabled())
        finally:
            bar.deleteLater()
            QApplication.processEvents()

        _flushDeferredDeletes()
        before = len(designTokens._subscribers)
        for _ in range(30):
            b = cb_mod.CommandBar()
            a = QAction("X", b)
            b.addAction(a)
            b.deleteLater()
            del a, b
            _flushDeferredDeletes()
        self.assertLessEqual(len(designTokens._subscribers), before + 2)


class TestM12AdaptiveLayoutModular(unittest.TestCase):
    """Pure geometry calculation, QLayout docking, AdaptivePanel signals, and lifecycle."""

    @classmethod
    def setUpClass(cls):
        cls.app = _ensureApp()

    def test_pure_geometry_helpers(self):
        widths = adaptive_geom.distributeRowWidths(
            availWidth=310, spaceX=10, mins=[50, 50], maxs=[16777215, 16777215], stretches=[1, 2]
        )
        self.assertEqual(sum(widths) + 10, 310)
        self.assertGreater(widths[1], widths[0])

        rows = adaptive_geom.wrapRowItems([120, 120, 120], availWidth=260, spaceX=10)
        self.assertEqual(rows, [[0, 1], [2]])

        cols = adaptive_geom.computeContractedColumns(3, [150, 150, 150], availWidth=320, spaceX=10)
        self.assertEqual(cols, 2)

        grid_cols = adaptive_geom.computeGridColumnCount(
            availableWidth=450,
            spaceX=10,
            minItemWidth=120,
            override=None,
            minColumns=1,
            maxColumns=4,
            itemSpecs=[(1, 200), (1, 200)],
        )
        self.assertEqual(grid_cols, 2)

        packed = adaptive_geom.packGridRows(3, [2, 2, 1])
        self.assertEqual(packed, [[(0, 0, 2)], [(1, 0, 2), (2, 2, 1)]])

        self.assertEqual(
            adaptive_geom.resolvePanelMode(
                Breakpoint.COMPACT,
                adaptive_mod.AdaptivePanelCompactMode.SINGLE_PAGE,
                adaptive_mod.AdaptivePanelMediumMode.CONTRACT,
                panelCollapsed=False,
                panelOpen=True,
            ),
            adaptive_mod.AdaptivePanelMode.SINGLE_PAGE,
        )

    def test_panel_signals_and_lifecycle_30x(self):
        host = adaptive_mod.AdaptivePanel()
        events = []
        host.panelOpenChanged.connect(lambda opened: events.append(("open", opened)))
        host.panelCollapsedChanged.connect(lambda collapsed: events.append(("collapsed", collapsed)))
        host.resize(1200, 600)
        host.setContentWidget(QLabel("Main"))
        host.setPanelWidget(QLabel("Side"))
        try:
            host.setPanelCollapsed(True)
            self.assertTrue(host.isPanelCollapsed())
            host.setPanelCollapsed(True)  # dedup
            self.assertEqual(events, [("collapsed", True)])
            host.setPanelOpen(True)
            self.assertFalse(host.isPanelCollapsed())
        finally:
            host.deleteLater()
            QApplication.processEvents()

        _flushDeferredDeletes()
        before = len(designTokens._subscribers)
        for _ in range(30):
            w = QWidget()
            lay = adaptive_mod.AdaptiveLayout(w)
            lay.addWidget(QLabel("a", w))
            w.deleteLater()
            del lay, w
            _flushDeferredDeletes()
        self.assertLessEqual(len(designTokens._subscribers), before + 2)


class TestM12MenuModular(unittest.TestCase):
    """Pure state helpers, reduced-motion gating, submenu clamping, and lifecycle."""

    @classmethod
    def setUpClass(cls):
        cls.app = _ensureApp()

    def test_pure_state_helpers(self):
        self.assertEqual(
            menu_state.resolveEffectiveAnimationType(
                menu_mod.MenuAnimationType.DROP_DOWN, ani=True, reducedMotion=True, durationMs=150
            ),
            menu_mod.MenuAnimationType.NONE,
        )
        self.assertEqual(
            menu_state.resolveEffectiveAnimationType(
                menu_mod.MenuAnimationType.DROP_DOWN, ani=True, reducedMotion=False, durationMs=0
            ),
            menu_mod.MenuAnimationType.NONE,
        )
        self.assertEqual(
            menu_state.resolveEffectiveAnimationType(
                menu_mod.MenuAnimationType.PULL_UP, ani=True, reducedMotion=False, durationMs=120
            ),
            menu_mod.MenuAnimationType.PULL_UP,
        )

        # Submenu flips left and clamps vertically when near bottom-right corner
        screen = QRect(0, 0, 800, 600)
        pos = menu_state.resolveSubMenuPosition(QRect(700, 520, 90, 30), QSize(160, 120), screen)
        self.assertEqual(pos.x(), 700 - 160 - 5)
        self.assertEqual(pos.y(), screen.bottom() - 120)

        # Edit menu action matrix
        self.assertEqual(
            menu_state.resolveEditMenuActionKeys(hasClipboardText=False, hasText=False, hasSelection=False, isReadOnly=False),
            [],
        )
        self.assertEqual(
            menu_state.resolveEditMenuActionKeys(hasClipboardText=True, hasText=True, hasSelection=True, isReadOnly=False),
            ["cut", "copy", "paste", "cancel", "selectAll"],
        )
        self.assertEqual(
            menu_state.resolveEditMenuActionKeys(hasClipboardText=True, hasText=True, hasSelection=True, isReadOnly=True),
            ["copy", "selectAll"],
        )

    def test_animation_registry_radio_menu_and_lifecycle_30x(self):
        for ani_type in menu_mod.MenuAnimationType:
            self.assertIn(ani_type, menu_mod.MenuAnimationManager.managers)

        menu = menu_mod.CheckableMenu("Options", indicatorType=menu_mod.MenuIndicatorType.RADIO)
        closed = []
        menu.closedSignal.connect(lambda: closed.append(True))
        a1 = QAction("One", menu, checkable=True)
        a2 = QAction("Two", menu, checkable=True)
        menu.addAction(a1)
        menu.addAction(a2)
        try:
            a1.setChecked(True)
            a2.setChecked(True)
            self.assertFalse(a1.isChecked())
            self.assertTrue(a2.isChecked())
            menu.exec(QPoint(100, 100), ani=False)
            menu.close()
            QApplication.processEvents()
            self.assertEqual(len(closed), 1)
        finally:
            menu.deleteLater()
            QApplication.processEvents()

        for _ in range(30):
            m = menu_mod.RoundMenu("Temp")
            m.addAction(QAction("Item", m))
            m.clear()
            m.deleteLater()
            # Process Qt deferred deletes while the menu wrapper is still alive.
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        _flushDeferredDeletes()


if __name__ == "__main__":
    unittest.main()
