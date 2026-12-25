# coding:utf-8
"""M12 integration regression and widget lifecycle stability tests (offscreen).

Covers:
1. Emergency regression for the 5f0eca0 crash (missing QRectF in CommandBarView.paintEvent
   causing active-QPainter exception state corruption and 0xc0000005 in subsequent
   CommandBar construction / DesignSystemDemoWindow).
2. 30x create/show/grab/destroy lifecycle checks for CommandBar variants with zero
   subscriber/stylesheet/weakref leaks.
3. CommandButton / shared QAction / CommandMenu destruction-order safety (no strong
   self-ref in destroyed slot, no closedSignal ref cycle).
4. CommandBarView.paintEvent painter.end() cleanup under injected error.
5. SVG / QSS cache invalidation interleaved with CommandBar lifecycle.
6. DataGrid enum coercion NameError regression (raw_val -> raw_value).
7. Static symtable guard preventing undefined global names in M12.3 modules.

Run:
    $env:PYTHONFAULTHANDLER='1'
    $env:QT_QPA_PLATFORM='offscreen'
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -X faulthandler -B -m unittest discover -s tests -p test_m12_stability.py -v
"""

import ast
import builtins
from enum import Enum
import gc
import os
import pathlib
import subprocess
import sys
import unittest
from unittest import mock
import weakref

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QAction, QPaintEvent
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from qfluentwidgets import (
    CommandBar,
    CommandBarView,
    DensityMode,
    FluentIcon,
    MovableCommandBar,
    ResponsiveCommandBar,
    Theme,
    VerticalCommandBar,
    designTokens,
    resetDesignTokens,
    setDensity,
    setTheme,
    setThemeColor,
)
from qfluentwidgets.common.icon import clearSvgCache
from qfluentwidgets.common.style_sheet import clearStyleSheetCache, styleSheetManager
from qfluentwidgets.components.widgets.data_grid import (
    DataColumn,
    DataColumnType,
    FluentDataGridModel,
)


def _ensure_app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _flush_events() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


def _flush_and_gc() -> None:
    _flush_events()
    gc.collect()
    _flush_events()
    gc.collect()


class _SampleStatus(Enum):
    IDLE = "idle"
    RUNNING = "running"
    DONE = "done"


class TestM12StabilityRegression(unittest.TestCase):
    """Regression suite for integration crash and widget lifecycle contracts."""

    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        _flush_and_gc()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        _flush_and_gc()

    def test_command_bar_view_grab_then_demo_window_no_crash(self):
        """Replays the exact 5f0eca0 crash sequence (CommandBarView.grab -> DemoWindow)."""
        from examples.layout.design_system_demo import DesignSystemDemoWindow

        for _ in range(5):
            view = CommandBarView()
            view.addAction(QAction(FluentIcon.COPY.icon(), "复制", view))
            view.resizeToSuitableWidth()
            view.show()
            pm = view.grab()
            self.assertFalse(pm.isNull())
            view.close()
            view.deleteLater()

            resetDesignTokens()
            setTheme(Theme.LIGHT)
            setThemeColor("#009faa")
            _flush_events()

            win = DesignSystemDemoWindow()
            win.show()
            _flush_events()
            self.assertIsNotNone(win.main_cmd_bar)
            win.close()
            win.deleteLater()
            _flush_and_gc()

    def test_command_bar_view_grab_and_demo_in_isolated_faulthandler_process(self):
        """Runs the CommandBarView.grab -> CommandBar sequence in a clean subprocess."""
        env = os.environ.copy()
        env["PYTHONFAULTHANDLER"] = "1"
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONPATH"] = str(REPO_ROOT)
        code = (
            "from PySide6.QtCore import QCoreApplication, QEvent\n"
            "from PySide6.QtGui import QAction\n"
            "from PySide6.QtWidgets import QApplication\n"
            "from qfluentwidgets import CommandBar, CommandBarView, FluentIcon\n"
            "from examples.layout.design_system_demo import DesignSystemDemoWindow\n"
            "app = QApplication([])\n"
            "view = CommandBarView()\n"
            "view.addAction(QAction(FluentIcon.COPY.icon(), '复制', view))\n"
            "view.resizeToSuitableWidth()\n"
            "view.show()\n"
            "assert not view.grab().isNull()\n"
            "view.close(); view.deleteLater()\n"
            "QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)\n"
            "app.processEvents()\n"
            "win = DesignSystemDemoWindow()\n"
            "win.show()\n"
            "app.processEvents()\n"
            "win.close(); win.deleteLater()\n"
            "QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)\n"
            "app.processEvents()\n"
            "print('OK')\n"
        )
        proc = subprocess.run(
            [sys.executable, "-X", "faulthandler", "-B", "-c", code],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(
            proc.returncode,
            0,
            msg=f"exit={proc.returncode}\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )
        self.assertIn("OK", proc.stdout)
        self.assertNotIn("NameError", proc.stderr)
        self.assertNotIn("access violation", proc.stderr.lower())

    def test_command_bar_variants_lifecycle_30x_no_leaks(self):
        """M12.4: 30x create/show/grab/destroy across all CommandBar variants."""
        base_dt_subs = len(designTokens._subscribers)
        base_ss_widgets = len(styleSheetManager.widgets)

        def _make_and_destroy(cls, idx: int):
            bar = cls()
            a1 = QAction(FluentIcon.ADD.icon(), f"新建{idx}", bar)
            a2 = QAction(FluentIcon.SAVE.icon(), f"保存{idx}", bar)
            bar.addAction(a1)
            bar.addAction(a2)
            bar.addSeparator()
            bar.show()
            if isinstance(bar, CommandBarView):
                bar.resizeToSuitableWidth()
                btns = list(bar.bar.commandButtons)
                more = bar.bar.moreButton
            else:
                bar.resize(180, 40)
                btns = list(bar.commandButtons)
                more = bar.moreButton
            self.assertFalse(bar.grab().isNull())
            refs = (
                weakref.ref(bar),
                [weakref.ref(b) for b in btns],
                weakref.ref(more),
                weakref.ref(a1),
                weakref.ref(a2),
            )
            bar.close()
            bar.deleteLater()
            return refs

        all_refs = []
        for cls in (
            CommandBar,
            VerticalCommandBar,
            ResponsiveCommandBar,
            MovableCommandBar,
            CommandBarView,
        ):
            for i in range(30):
                all_refs.append(_make_and_destroy(cls, i))
                if i % 10 == 0:
                    setDensity(DensityMode.COMPACT if i == 0 else DensityMode.STANDARD)
                    setTheme(Theme.DARK if i == 10 else Theme.LIGHT)
                _flush_events()
            _flush_and_gc()

        alive_bars = sum(1 for r, _, _, _, _ in all_refs if r() is not None)
        alive_btns = sum(1 for _, bs, _, _, _ in all_refs for b in bs if b() is not None)
        alive_more = sum(1 for _, _, m, _, _ in all_refs if m() is not None)
        alive_acts = sum(1 for _, _, _, a1, a2 in all_refs for a in (a1, a2) if a() is not None)

        self.assertEqual(alive_bars, 0, f"Surviving bars: {alive_bars}")
        self.assertEqual(alive_btns, 0, f"Surviving CommandButtons: {alive_btns}")
        self.assertEqual(alive_more, 0, f"Surviving MoreActionsButtons: {alive_more}")
        self.assertEqual(alive_acts, 0, f"Surviving owned QActions: {alive_acts}")
        self.assertLessEqual(len(designTokens._subscribers), base_dt_subs)
        self.assertLessEqual(len(styleSheetManager.widgets), base_ss_widgets)

    def test_command_button_destruction_orders_and_shared_action(self):
        """Verifies all button/bar/action destruction orders without dangling refs."""
        # (a) Action destroyed before CommandBar
        for i in range(30):
            def _case_a():
                bar = CommandBar()
                act = QAction(FluentIcon.SAVE.icon(), f"tmp{i}")
                bar.addAction(act)
                btn_ref = weakref.ref(bar.commandButtons[0])
                act.deleteLater()
                _flush_events()
                self.assertEqual(len(bar.commandButtons), 0)
                bar.deleteLater()
                _flush_and_gc()
                return btn_ref

            self.assertIsNone(_case_a()())

        # (b) removeAction then destroy both
        hits_b = []
        for i in range(30):
            bar = CommandBar()
            act = QAction(FluentIcon.SAVE.icon(), f"rm{i}")
            act.triggered.connect(lambda: hits_b.append(1))
            bar.addAction(act)
            btn = bar.commandButtons[0]
            bar.removeAction(act)
            btn.click()
            self.assertEqual(hits_b, [])
            act.trigger()
            self.assertEqual(len(hits_b), 1)
            hits_b.clear()
            bar.deleteLater()
            act.deleteLater()
            _flush_events()
        _flush_and_gc()

        # (c) CommandButton deleted directly while shared QAction stays alive
        hits_c = []
        shared = QAction(FluentIcon.ADD.icon(), "shared")
        shared.triggered.connect(lambda: hits_c.append(1))
        for i in range(30):
            bar = CommandBar()
            bar.addAction(shared)
            btn = bar.commandButtons[0]
            conns_list = btn._actionConnections
            btn.deleteLater()
            _flush_events()
            # Destroyed cleanup must have cleared the tracked connections in place
            self.assertFalse(isValid(btn))
            self.assertEqual(conns_list, [])
            shared.setText(f"shared-{i}")
            shared.setEnabled(i % 2 == 0)
            bar.deleteLater()
            _flush_events()
        shared.setEnabled(True)
        shared.trigger()
        self.assertEqual(hits_c, [1])

        # (d) CommandBar destroyed while shared QAction stays alive
        bar = CommandBar()
        bar.addAction(shared)
        btn = bar.commandButtons[0]
        conns_list = btn._actionConnections
        bar.deleteLater()
        _flush_events()
        self.assertFalse(isValid(bar))
        self.assertFalse(isValid(btn))
        self.assertEqual(conns_list, [])
        shared.setText("after-bar-destroyed")
        shared.setChecked(True)
        shared.setEnabled(False)
        shared.setEnabled(True)
        shared.trigger()
        self.assertEqual(hits_c, [1, 1])

    def test_command_bar_and_view_overflow_menu_no_ref_cycle(self):
        """Opening/closing overflow menu must not retain menu/view/bar reference cycles."""
        base_dt_subs = len(designTokens._subscribers)
        base_ss_widgets = len(styleSheetManager.widgets)
        menu_refs = []
        view_refs = []

        def _cycle_view():
            view = CommandBarView()
            view.addActions([
                QAction(FluentIcon.COPY.icon(), "复制", view),
                QAction(FluentIcon.PASTE.icon(), "粘贴", view),
            ])
            hidden = QAction(FluentIcon.INFO.icon(), "属性", view)
            view.addHiddenAction(hidden)
            view.resizeToSuitableWidth()
            view.show()
            view.bar._showMoreActionsMenu()
            _flush_events()
            mref = view.bar._openMoreMenuRef
            if mref is not None and mref() is not None:
                menu = mref()
                menu_refs.append(weakref.ref(menu))
                view.removeHiddenAction(hidden)
                menu.close()
            view_refs.append(weakref.ref(view))
            view.close()
            view.deleteLater()

        for _ in range(15):
            _cycle_view()
            _flush_and_gc()

        self.assertEqual(sum(1 for r in view_refs if r() is not None), 0)
        self.assertEqual(sum(1 for r in menu_refs if r() is not None), 0)
        self.assertLessEqual(len(designTokens._subscribers), base_dt_subs)
        self.assertLessEqual(len(styleSheetManager.widgets), base_ss_widgets)

    def test_command_bar_view_paint_exception_ends_painter(self):
        """If CommandBarView.paintEvent raises, QPainter must still be ended cleanly."""
        view = CommandBarView()
        view.addAction(QAction(FluentIcon.COPY.icon(), "复制", view))
        view.resizeToSuitableWidth()
        view.show()

        with mock.patch(
            "qfluentwidgets.components.widgets.command_bar.designMetric",
            side_effect=RuntimeError("injected paint failure"),
        ):
            with self.assertRaisesRegex(RuntimeError, "injected paint failure"):
                view.paintEvent(QPaintEvent(view.rect()))

        # Subsequent paint & CommandBar creation must remain completely healthy.
        self.assertFalse(view.grab().isNull())
        bar = CommandBar()
        bar.addAction(QAction(FluentIcon.ADD.icon(), "健康", bar))
        bar.show()
        self.assertFalse(bar.grab().isNull())
        bar.close()
        bar.deleteLater()
        view.close()
        view.deleteLater()
        _flush_and_gc()

    def test_cache_invalidation_during_command_bar_lifecycle(self):
        """SVG/QSS cache clears interleaved with live/destroyed bars must not crash."""
        bar = CommandBar()
        bar.addAction(QAction(FluentIcon.SAVE.icon(), "保存", bar))
        view = CommandBarView()
        view.addAction(QAction(FluentIcon.COPY.icon(), "复制", view))
        view.resizeToSuitableWidth()
        bar.show()
        view.show()
        _flush_events()

        for theme in (Theme.DARK, Theme.LIGHT, Theme.DARK, Theme.LIGHT):
            clearSvgCache()
            clearStyleSheetCache()
            setTheme(theme)
            _flush_events()
            self.assertFalse(bar.grab().isNull())
            self.assertFalse(view.grab().isNull())

        bar.close()
        bar.deleteLater()
        view.close()
        view.deleteLater()
        _flush_and_gc()
        clearSvgCache()
        clearStyleSheetCache()
        setTheme(Theme.LIGHT)
        _flush_events()

    def test_data_grid_enum_coercion_no_name_error(self):
        """Regression for raw_val -> raw_value NameError in _data_grid/model.py."""
        model = FluentDataGridModel(
            columns=[DataColumn("status", "状态", DataColumnType.TEXT)],
            records=[{"status": _SampleStatus.IDLE}],
        )
        col = model.columns()[0]
        ok, coerced, err = model._coerceAndValidate(
            col, "running", {"status": _SampleStatus.IDLE}
        )
        self.assertTrue(ok, err)
        self.assertIs(coerced, _SampleStatus.RUNNING)

        ok_enum, coerced_enum, err_enum = model._coerceAndValidate(
            col, _SampleStatus.DONE, {"status": _SampleStatus.IDLE}
        )
        self.assertTrue(ok_enum, err_enum)
        self.assertIs(coerced_enum, _SampleStatus.DONE)

        ok_bad, _val, err_bad = model._coerceAndValidate(
            col, "unknown", {"status": _SampleStatus.IDLE}
        )
        self.assertFalse(ok_bad)
        self.assertIn("unknown", err_bad)

    def test_m12_modules_no_undefined_globals(self):
        """Static symtable check catches missing imports (e.g. QRectF) or typos (raw_val)."""
        import symtable

        targets = [
            REPO_ROOT / "qfluentwidgets/components/widgets/command_bar.py",
            REPO_ROOT / "qfluentwidgets/components/widgets/data_grid.py",
            REPO_ROOT / "qfluentwidgets/components/widgets/menu.py",
            REPO_ROOT / "qfluentwidgets/components/layout/adaptive_layout.py",
        ]
        for subpkg in (
            "qfluentwidgets/components/widgets/_command_bar",
            "qfluentwidgets/components/widgets/_data_grid",
            "qfluentwidgets/components/widgets/_menu",
            "qfluentwidgets/components/layout/_adaptive_layout",
        ):
            targets.extend(sorted((REPO_ROOT / subpkg).glob("*.py")))

        builtin_names = set(dir(builtins)) | {
            "__file__",
            "__name__",
            "__package__",
            "__doc__",
            "__spec__",
            "__loader__",
            "__all__",
        }
        undefined = []
        for path in targets:
            src = path.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(path))
            self.assertFalse(
                any(
                    isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names)
                    for n in ast.walk(tree)
                ),
                f"Star import not allowed in {path}",
            )
            mod = symtable.symtable(src, str(path), "exec")
            global_defs = {
                s.get_name()
                for s in mod.get_symbols()
                if s.is_assigned() or s.is_imported() or s.is_namespace() or s.is_parameter()
            }

            def _walk(tbl):
                for s in tbl.get_symbols():
                    name = s.get_name()
                    if s.is_referenced() and s.is_global() and not s.is_declared_global():
                        if name not in global_defs and name not in builtin_names:
                            undefined.append((str(path.relative_to(REPO_ROOT)), tbl.get_name(), tbl.get_lineno(), name))
                    elif (
                        s.is_referenced()
                        and tbl.get_type() == "module"
                        and not (s.is_assigned() or s.is_imported() or s.is_namespace())
                    ):
                        if name not in builtin_names:
                            undefined.append((str(path.relative_to(REPO_ROOT)), tbl.get_name(), tbl.get_lineno(), name))
                for child in tbl.get_children():
                    _walk(child)

            _walk(mod)

        self.assertEqual(undefined, [], f"Undefined global references found: {undefined}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
