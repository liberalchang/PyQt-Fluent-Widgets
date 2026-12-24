# coding:utf-8
"""
M6 command system regression tests (offscreen, reproducible with stdlib unittest).

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m6_command_system.py -v
"""

import os
import subprocess
import sys
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt, SIGNAL
from PySide6.QtGui import QAction, QActionGroup, QKeyEvent, QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QMenu,
    QVBoxLayout,
    QWidget,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import qfluentwidgets as q
from qfluentwidgets import (
    Action,
    CommandBar,
    CommandBarView,
    CommandManager,
    CommandPalette,
    CommandRegistration,
    DensityMode,
    FluentIcon,
    MovableCommandBar,
    ResponsiveCommandBar,
    RoundMenu,
    Theme,
    VerticalCommandBar,
    resetDesignTokens,
    setDensity,
    setTheme,
)
from qfluentwidgets.components.widgets.command_bar import CommandMenu


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush_events(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


class TestM6CommandSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush_events()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush_events()

    # ------------------------------------------------------------------
    # 1. Top-level exports & no-NumPy import safety
    # ------------------------------------------------------------------
    def test_exports_and_import_without_numpy(self):
        for name in (
            "CommandManager",
            "CommandRegistration",
            "CommandPalette",
            "CommandBar",
            "CommandBarView",
            "ResponsiveCommandBar",
            "VerticalCommandBar",
            "MovableCommandBar",
        ):
            self.assertTrue(hasattr(q, name), f"Missing top-level export: {name}")

        script = (
            "import sys; sys.modules['numpy'] = None; "
            f"sys.path.insert(0, {REPO_ROOT!r}); "
            "from qfluentwidgets import CommandManager, CommandRegistration, CommandPalette, "
            "CommandBar, ResponsiveCommandBar, VerticalCommandBar; "
            "print('OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("OK", proc.stdout)

    # ------------------------------------------------------------------
    # 2. CommandManager shared QAction, single execution, replace atomicity
    # ------------------------------------------------------------------
    def test_manager_shared_action_single_execution_and_state_sync(self):
        win = QWidget()
        layout = QVBoxLayout(win)
        bar = CommandBar(win)
        layout.addWidget(bar)
        menu = RoundMenu(parent=win)
        mgr = CommandManager(win)
        palette = CommandPalette(mgr, win, language="zh")

        calls = []
        act = Action(FluentIcon.SAVE, "保存工程", win)
        act.setShortcut("Ctrl+S")
        act.setShortcutContext(Qt.WindowShortcut)
        act.triggered.connect(lambda checked=False: calls.append(("direct", checked)))

        registered = mgr.register(
            "file.save",
            act,
            keywords=["save", "保存"],
            group="文件",
            priority=10,
            pinned=True,
            handler=lambda checked=False: calls.append(("handler", checked)),
        )
        self.assertIs(registered, act)

        mgr.bindMenu(menu, ["file.save"])
        mgr.bindCommandBar(bar, ["file.save"])
        mgr.bindWidget(win, ["file.save"])
        # Repeat binds must be idempotent
        mgr.bindMenu(menu, ["file.save"])
        mgr.bindCommandBar(bar, ["file.save"])
        mgr.bindWidget(win, ["file.save"])
        self.assertEqual(len(menu.menuActions()), 1)
        self.assertEqual(len(bar.commandButtons), 1)
        self.assertEqual(len([a for a in win.actions() if a is act]), 1)

        win.show()
        _flush_events()

        # 1) Manager execute
        self.assertTrue(mgr.execute("file.save"))
        self.assertEqual(len(calls), 2)  # 1 direct + 1 handler for 1 action trigger

        # 2) CommandBar button click
        QTest.mouseClick(bar.commandButtons[0], Qt.LeftButton)
        _flush_events()
        self.assertEqual(len(calls), 4)

        # 3) RoundMenu click
        menu_item = menu.view.item(0)
        menu._onItemClicked(menu_item)
        _flush_events()
        self.assertEqual(len(calls), 6)

        # 4) CommandPalette Enter execute
        palette.openPalette(win)
        _flush_events()
        QTest.keyClick(palette.searchEdit, Qt.Key_Return)
        _flush_events()
        self.assertEqual(len(calls), 8)

        # 5) Real native shortcut QKeySequence
        QTest.keyClick(win, Qt.Key_S, Qt.ControlModifier)
        _flush_events()
        self.assertEqual(len(calls), 10)

        # Disabled/hidden action cannot be executed via manager or palette
        act.setEnabled(False)
        self.assertFalse(mgr.execute("file.save"))
        self.assertEqual(len(calls), 10)
        act.setEnabled(True)
        act.setVisible(False)
        self.assertFalse(mgr.execute("file.save"))
        self.assertEqual(len(calls), 10)

        palette.deleteLater()
        win.close()
        win.deleteLater()

    def test_manager_duplicate_id_atomic_replace_and_strict_conflicts(self):
        mgr = CommandManager(strictShortcutConflicts=True)
        host = QWidget()
        save_act = QAction("保存", host)
        save_act.setShortcut("Ctrl+S")
        open_act = QAction("打开", host)
        open_act.setShortcut("Ctrl+O")
        extra_act = QAction("另存为", host)
        extra_act.setShortcut("Ctrl+O")  # conflicts with open

        mgr.register("save", save_act)
        mgr.register("open", open_act)
        mgr.bindWidget(host, ["save", "open"])

        # Duplicate id without replace fails
        with self.assertRaises(ValueError):
            mgr.register("save", QAction("重复", host))

        # Replacing 'save' with already-registered 'open' action must fail atomically
        with self.assertRaises(ValueError):
            mgr.register("save", open_act, replace=True)
        self.assertIs(mgr.action("save"), save_act)
        self.assertIn(save_act, host.actions())

        # Replacing 'save' with conflicting shortcut must fail without mutating old or new action
        child_count_before = len(mgr.findChildren(QAction))
        with self.assertRaises(ValueError):
            mgr.register("save", extra_act, replace=True, text="已篡改?")
        self.assertIs(mgr.action("save"), save_act)
        self.assertEqual(extra_act.text(), "另存为")
        self.assertEqual(len(mgr.findChildren(QAction)), child_count_before)

        # Creating new owned action that conflicts must leave zero orphan QAction children
        with self.assertRaises(ValueError):
            mgr.register("save", None, text="冲突新动作", shortcut="Ctrl+O", replace=True)
        self.assertIs(mgr.action("save"), save_act)
        self.assertEqual(len(mgr.findChildren(QAction)), child_count_before)

        mgr.deleteLater()
        host.deleteLater()

    def test_manager_unbind_only_removes_manager_added_actions_and_generator_hidden(self):
        mgr = CommandManager()
        host = QWidget()
        menu = RoundMenu(parent=host)
        bar = CommandBar(host)

        external_act = QAction("外部动作", host)
        host.addAction(external_act)
        menu.addAction(external_act)
        bar.addAction(external_act)

        mgr.register("ext", external_act)
        mgr.register("a", text="命令A")
        mgr.register("b", text="命令B")

        # Never bound via manager -> unbind must NOT remove external_act
        mgr.unbindWidget(host, ["ext"])
        self.assertIn(external_act, host.actions())

        # Bind already-present external_act -> manager does not claim ownership on unbind
        mgr.bindWidget(host, ["ext", "a"])
        mgr.bindMenu(menu, ["ext", "a"])
        mgr.bindCommandBar(bar, ["ext", "a"], hiddenCommandIds=(x for x in ["b"]))
        self.assertIn(mgr.action("b"), bar._hiddenActions)

        mgr.unbindWidget(host)
        mgr.unbindMenu(menu)
        mgr.unbindCommandBar(bar)
        self.assertIn(external_act, host.actions())
        self.assertIn(external_act, menu.menuActions())
        self.assertIn(external_act, bar.actions())
        self.assertNotIn(mgr.action("a"), host.actions())
        self.assertNotIn(mgr.action("a"), menu.menuActions())
        self.assertNotIn(mgr.action("a"), bar.actions())
        self.assertNotIn(mgr.action("b"), bar.actions())

        # Destroying manager detaches manager-added actions from hosts without deleting external QAction
        mgr.register("c", text="命令C")
        ext2 = QAction("外部2", host)
        ext2.setShortcut("Ctrl+Alt+X")
        mgr.register("ext2", ext2)
        mgr.bindWidget(host, ["ext2"])
        mgr.bindMenu(menu, ["ext2"])
        mgr.bindCommandBar(bar, ["ext2"])
        mgr.deleteLater()
        _flush_events()
        self.assertEqual(external_act.text(), "外部动作")
        self.assertEqual(ext2.text(), "外部2")
        self.assertNotIn(ext2, host.actions())
        self.assertNotIn(ext2, menu.menuActions())
        self.assertNotIn(ext2, bar.actions())
        # Pre-existing external_act remains on host/menu/bar
        self.assertIn(external_act, host.actions())
        self.assertIn(external_act, menu.menuActions())
        self.assertIn(external_act, bar.actions())

        # Self-replace with owned action must preserve ownership and not deleteLater
        mgr2 = CommandManager()
        owned = mgr2.register("a", text="one")
        mgr2.register("a", owned, text="two", replace=True)
        _flush_events()
        self.assertTrue(mgr2.hasCommand("a"))
        self.assertIs(mgr2.action("a"), owned)
        self.assertEqual(owned.text(), "two")
        mgr2.deleteLater()
        _flush_events()

        host.deleteLater()

    def test_replace_sole_binding_preserves_widget_menu_and_command_bar(self):
        # 1) Sole binding on QWidget: self-replace and new QAction replace
        w = QWidget()
        m = CommandManager(w)
        hits = []
        a = m.register("a", text="one", shortcut="Ctrl+Alt+A", handler=lambda: hits.append("a1"))
        m.bindWidget(w)
        self.assertIn(a, w.actions())

        m.register("a", a, replace=True, text="two", handler=lambda: hits.append("a2"))
        _flush_events()
        self.assertIs(m.action("a"), a)
        self.assertEqual(a.text(), "two")
        self.assertIn(a, w.actions())
        w.show()
        _flush_events()
        QTest.keyClick(w, Qt.Key_A, Qt.ControlModifier | Qt.AltModifier)
        _flush_events()
        self.assertEqual(hits, ["a2"])

        m.unregister("a")
        self.assertNotIn(a, w.actions())
        w.close()
        w.deleteLater()

        w2 = QWidget()
        m2 = CommandManager(w2)
        hits2 = []
        a2 = m2.register("b", text="one", shortcut="Ctrl+Alt+B", handler=lambda: hits2.append("old"))
        m2.bindWidget(w2)
        new_act = QAction("new", w2)
        new_act.setShortcut("Ctrl+Alt+B")
        m2.register("b", new_act, replace=True, handler=lambda: hits2.append("new"))
        _flush_events()
        self.assertIs(m2.action("b"), new_act)
        self.assertIn(new_act, w2.actions())
        self.assertNotIn(a2, w2.actions())
        w2.show()
        _flush_events()
        QTest.keyClick(w2, Qt.Key_B, Qt.ControlModifier | Qt.AltModifier)
        _flush_events()
        self.assertEqual(hits2, ["new"])
        m2.clear()
        self.assertNotIn(new_act, w2.actions())
        w2.close()
        w2.deleteLater()

        # 2) Sole binding on QMenu and RoundMenu: self-replace and new QAction replace
        for menu_factory in (QMenu, RoundMenu):
            menu = menu_factory()
            mm = CommandManager()
            mhits = []
            ma = mm.register("m", text="m1", handler=lambda: mhits.append("m1"))
            mm.bindMenu(menu)
            self.assertIn(ma, menu.actions())

            mm.register("m", ma, replace=True, text="m2", handler=lambda: mhits.append("m2"))
            _flush_events()
            self.assertIn(ma, menu.actions())
            ma.trigger()
            self.assertEqual(mhits, ["m2"])

            ma_new = QAction("m3")
            mm.register("m", ma_new, replace=True, handler=lambda: mhits.append("m3"))
            _flush_events()
            self.assertIn(ma_new, menu.actions())
            self.assertNotIn(ma, menu.actions())
            ma_new.trigger()
            self.assertEqual(mhits, ["m2", "m3"])

            mm.unregister("m")
            self.assertNotIn(ma_new, menu.actions())
            mm.deleteLater()
            menu.deleteLater()

        # 3) Sole binding on CommandBar (normal and hidden): self-replace and new QAction replace
        for hidden_mode in (False, True):
            bar = CommandBar()
            bm = CommandManager()
            bhits = []
            ba = bm.register("cb", text="cb1", handler=lambda: bhits.append("cb1"))
            if hidden_mode:
                bm.bindCommandBar(bar, hiddenCommandIds=["cb"])
            else:
                bm.bindCommandBar(bar, ["cb"])
            self.assertIn(ba, bar.actions())

            bm.register("cb", ba, replace=True, text="cb2", handler=lambda: bhits.append("cb2"))
            _flush_events()
            self.assertIn(ba, bar.actions())
            if hidden_mode:
                self.assertIn(ba, bar._hiddenActions)
            else:
                self.assertEqual(len(bar.commandButtons), 1)
                QTest.mouseClick(bar.commandButtons[0], Qt.LeftButton)
                _flush_events()
                self.assertEqual(bhits, ["cb2"])

            ba_new = QAction("cb3")
            bm.register("cb", ba_new, replace=True, handler=lambda: bhits.append("cb3"))
            _flush_events()
            self.assertIn(ba_new, bar.actions())
            self.assertNotIn(ba, bar.actions())
            if hidden_mode:
                self.assertIn(ba_new, bar._hiddenActions)
                self.assertNotIn(ba, bar._hiddenActions)
                ba_new.trigger()
            else:
                self.assertEqual(len(bar.commandButtons), 1)
                QTest.mouseClick(bar.commandButtons[0], Qt.LeftButton)
                _flush_events()
            self.assertIn("cb3", bhits)
            self.assertEqual(bhits.count("cb3"), 1)

            bm.clear()
            self.assertNotIn(ba_new, bar.actions())
            self.assertEqual(len(bar.commandButtons), 0)
            self.assertEqual(len(bar._hiddenActions), 0)
            bm.deleteLater()
            bar.close()
            bar.deleteLater()

    def test_manager_shortcut_conflict_respects_scopes_and_handler_self_unregister(self):
        mgr = CommandManager()
        conflicts = []
        mgr.shortcutConflict.connect(lambda a, b, s: conflicts.append((a, b, s)))

        win1 = QWidget()
        win2 = QWidget()
        a1 = QAction("A1", win1)
        a1.setShortcut("Ctrl+J")
        a1.setShortcutContext(Qt.WindowShortcut)
        a2 = QAction("A2", win2)
        a2.setShortcut("Ctrl+J")
        a2.setShortcutContext(Qt.WindowShortcut)

        mgr.register("a1", a1)
        mgr.bindWidget(win1, ["a1"])
        mgr.register("a2", a2)
        mgr.bindWidget(win2, ["a2"])
        # Different windows with WindowShortcut -> no conflict once bound
        self.assertEqual(mgr.shortcutConflicts(), [])

        # Same window -> conflict detected
        mgr.bindWidget(win1, ["a2"])
        self.assertTrue(mgr.shortcutConflicts())

        # ApplicationShortcut conflicts across windows
        a3 = QAction("A3", win2)
        a3.setShortcut("Ctrl+K")
        a3.setShortcutContext(Qt.ApplicationShortcut)
        a4 = QAction("A4", win1)
        a4.setShortcut("Ctrl+K")
        a4.setShortcutContext(Qt.WindowShortcut)
        mgr.register("a3", a3)
        mgr.bindWidget(win2, ["a3"])
        mgr.register("a4", a4)
        mgr.bindWidget(win1, ["a4"])
        self.assertTrue(any(c[2] == QKeySequence("Ctrl+K").toString(QKeySequence.NativeText) for c in mgr.shortcutConflicts()))

        # Handler unregistering itself must not crash
        mgr.register("self.remove", text="自注销", handler=lambda: mgr.unregister("self.remove"))
        self.assertTrue(mgr.execute("self.remove"))
        self.assertFalse(mgr.hasCommand("self.remove"))

        mgr.deleteLater()
        win1.deleteLater()
        win2.deleteLater()

    # ------------------------------------------------------------------
    # 3. RoundMenu shared QAction, visibility, clear separators, tooltip, perf
    # ------------------------------------------------------------------
    def test_round_menu_shared_actions_visibility_clear_tooltip_and_perf(self):
        act = QAction(FluentIcon.SAVE.icon(), "保存", None)
        act.setToolTip("初始提示")
        act.setShortcut("Ctrl+S")

        m1 = RoundMenu()
        m2 = RoundMenu()
        m1.addAction(act)
        m2.addAction(act)
        m2.clear()

        # Clearing m2 must NOT break m1 updates (no NoneType.setIcon crash)
        act.setText("已重命名")
        act.setEnabled(False)
        act.setToolTip("")
        _flush_events()
        item1 = m1._itemForAction(act)
        self.assertIsNotNone(item1)
        self.assertIn("已重命名", item1.text())
        self.assertEqual(item1.flags(), Qt.NoItemFlags)
        self.assertEqual(item1.toolTip(), "")

        # Shared between RoundMenu and CommandBar's CommandMenu
        bar = CommandBar()
        bar.addAction(act)
        bar.resize(40, 34)
        bar.show()
        act.setEnabled(True)
        cm = CommandMenu(bar)
        cm.addAction(act)
        cm._onItemClicked(cm.view.item(0))
        cm.deleteLater()
        act.setText("再次重命名")
        act.setEnabled(False)
        self.assertIn("再次重命名", m1._itemForAction(act).text())
        self.assertEqual(m1._itemForAction(act).flags(), Qt.NoItemFlags)

        # Initially invisible action must be hidden after addItem
        hidden_act = QAction("初始隐藏")
        hidden_act.setVisible(False)
        m3 = RoundMenu()
        m3.addAction(hidden_act)
        self.assertTrue(m3._itemForAction(hidden_act).isHidden())
        hidden_act.setVisible(True)
        self.assertFalse(m3._itemForAction(hidden_act).isHidden())

        # clear() must remove separators too
        m3.addSeparator()
        m3.addAction(QAction("后置"))
        m3.addSeparator()
        m3.clear()
        self.assertEqual(m3.view.count(), 0)
        self.assertEqual(len(m3.menuActions()), 0)

        # Batch addActions(100) and single toggle enabled must stay fast
        m_perf = RoundMenu()
        acts = [QAction(f"命令 {i}") for i in range(100)]
        t0 = time.perf_counter()
        m_perf.addActions(acts)
        add_ms = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        acts[50].setEnabled(False)
        toggle_ms = (time.perf_counter() - t1) * 1000.0
        self.assertLess(add_ms, 500.0, f"RoundMenu.addActions(100) too slow: {add_ms:.1f}ms")
        self.assertLess(toggle_ms, 100.0, f"Single enabled change too slow: {toggle_ms:.1f}ms")

        m1.deleteLater()
        m2.deleteLater()
        m3.deleteLater()
        m_perf.deleteLater()
        bar.close()
        bar.deleteLater()

    # ------------------------------------------------------------------
    # 4. CommandPalette search, live state, empty, Esc/Enter focus restore, lifecycle
    # ------------------------------------------------------------------
    def test_command_palette_search_state_keyboard_focus_and_theme_density(self):
        win = QWidget()
        layout = QVBoxLayout(win)
        edit = QLineEdit(win)
        layout.addWidget(edit)
        win.resize(800, 600)
        win.show()
        win.activateWindow()
        edit.setFocus()
        _flush_events()

        mgr = CommandManager(win, maxRecent=3)
        hits = []
        mgr.register("open", text="打开工程", shortcut="Ctrl+O", keywords=["load", "file"], group="文件", handler=lambda: hits.append("open"))
        mgr.register("save", text="保存工程", shortcut="Ctrl+S", keywords=["write"], group="文件", handler=lambda: hits.append("save"))
        grid_act = mgr.register("grid", text="显示网格", checkable=True, checked=False, handler=lambda c=False: hits.append(("grid", c)))
        dis_act = mgr.register("export", text="导出报告", enabled=False, handler=lambda: hits.append("export"))
        hid_act = mgr.register("secret", text="隐藏命令", visible=False, handler=lambda: hits.append("secret"))

        # Record recent usage: save executed first, then open
        self.assertTrue(mgr.execute("save"))
        self.assertTrue(mgr.execute("open"))
        hits.clear()

        palette = CommandPalette(mgr, win, language="zh")
        self.assertTrue(palette.searchEdit.accessibleName())
        self.assertTrue(palette.resultList.accessibleName())

        # Open palette -> hidden excluded, recent ordered first (open, save)
        palette.openPalette(win)
        _flush_events()
        ids = palette.visibleCommandIds()
        self.assertNotIn("secret", ids)
        self.assertEqual(ids[:2], ["open", "save"])

        # Live hide/show/checkable updates while palette is open
        hid_act.setVisible(True)
        _flush_events()
        self.assertIn("secret", palette.visibleCommandIds())
        hid_act.setVisible(False)
        _flush_events()
        self.assertNotIn("secret", palette.visibleCommandIds())

        grid_act.setChecked(True)
        _flush_events()
        grid_row = palette.visibleCommandIds().index("grid")
        self.assertTrue(palette.resultList.item(grid_row).data(Qt.UserRole)["checked"])

        # Search keyword & empty result
        QTest.keyClicks(palette.searchEdit, "write")
        _flush_events()
        self.assertEqual(palette.visibleCommandIds(), ["save"])

        palette.searchEdit.setText("zzzz_not_found")
        _flush_events()
        self.assertEqual(palette.visibleCommandIds(), [])
        self.assertFalse(palette.emptyLabel.isHidden())
        QTest.keyClick(palette.searchEdit, Qt.Key_Return)
        _flush_events()
        self.assertEqual(hits, [])

        # Esc closes and restores activeWindow + edit focus
        QTest.keyClick(palette.searchEdit, Qt.Key_Escape)
        _flush_events()
        self.assertFalse(palette.isVisible())
        self.assertIs(self.app.focusWidget(), edit)
        self.assertIs(self.app.activeWindow(), win)

        # Disabled item cannot execute via Enter or click
        palette.openPalette(win)
        _flush_events()
        palette.searchEdit.setText("导出")
        _flush_events()
        self.assertEqual(palette.visibleCommandIds(), ["export"])
        QTest.keyClick(palette.searchEdit, Qt.Key_Return)
        _flush_events()
        self.assertEqual(hits, [])
        self.assertTrue(palette.isVisible())

        # Enter executes enabled command once and restores focus to edit
        palette.searchEdit.setText("保存")
        _flush_events()
        QTest.keyClick(palette.searchEdit, Qt.Key_Return)
        _flush_events()
        self.assertEqual(hits, ["save"])
        self.assertFalse(palette.isVisible())
        self.assertIs(self.app.focusWidget(), edit)
        self.assertIs(self.app.activeWindow(), win)

        # Mouse click executes once
        palette.openPalette(win)
        _flush_events()
        palette.searchEdit.setText("打开")
        _flush_events()
        item = palette.resultList.item(0)
        rect = palette.resultList.visualItemRect(item)
        QTest.mouseClick(palette.resultList.viewport(), Qt.LeftButton, pos=rect.center())
        _flush_events()
        self.assertEqual(hits, ["save", "open"])

        # Theme, density, and English language adaptation
        palette.setLanguage("en")
        self.assertEqual(palette.emptyLabel.text(), "No matching commands")
        setTheme(Theme.DARK)
        for mode, expected_w in (
            (DensityMode.COMPACT, 460 + 24),
            (DensityMode.STANDARD, 540 + 24),
            (DensityMode.COMFORTABLE, 620 + 24),
        ):
            setDensity(mode)
            _flush_events()
            self.assertEqual(palette.width(), expected_w)

        palette.deleteLater()
        win.close()
        win.deleteLater()

    def test_command_palette_manager_lifecycle_no_receiver_leak(self):
        mgr = CommandManager()
        mgr.register("a", text="命令A")

        for _ in range(8):
            pal = CommandPalette(mgr)
            pal.deleteLater()
            _flush_events()

        self.assertEqual(mgr.receivers(SIGNAL("commandsChanged()")), 0)
        self.assertEqual(mgr.receivers(SIGNAL("commandUpdated(QString)")), 0)
        self.assertEqual(mgr.receivers(SIGNAL("recentChanged(QVariantList)")), 0)

        # Deleting manager while palette is open must clear stale items safely
        pal = CommandPalette(mgr)
        pal.openPalette()
        _flush_events()
        self.assertEqual(pal.visibleCommandIds(), ["a"])
        mgr.deleteLater()
        _flush_events()
        self.assertIsNone(pal.commandManager())
        self.assertEqual(pal.visibleCommandIds(), [])
        pal.deleteLater()
        _flush_events()

    # ------------------------------------------------------------------
    # 5. CommandBar priority/pinned overflow, separators, adaptive mode,
    #    exclusive QActionGroup, tooltip shortcut, deleteLater crash safety
    # ------------------------------------------------------------------
    def test_command_bar_priority_pinned_separators_adaptive_and_more_menu(self):
        bar = ResponsiveCommandBar()
        bar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        bar.setAdaptiveDisplayMode(True)
        bar.setAdaptiveBreakpoints(compactWidth=320)

        acts = {}
        for key, label, prio, pinned in (
            ("low1", "低频一", -10, False),
            ("pin1", "固定核心", 0, True),
            ("mid1", "中频操作", 5, False),
            ("high1", "高频重要", 50, False),
            ("low2", "低频二", -5, False),
        ):
            a = QAction(FluentIcon.SAVE.icon(), label, bar)
            a.setShortcut("Ctrl+Shift+S" if key == "pin1" else "")
            acts[key] = a
            bar.addAction(a, priority=prio, pinned=pinned)
            if key in ("low1", "mid1"):
                bar.addSeparator()

        # Check leading/consecutive/trailing separators cleanup
        bar.insertSeparator(0)
        bar.addSeparator()
        bar.addSeparator()

        bar.show()

        # Wide screen: text beside icon, all buttons visible, no orphan separators
        bar.resize(900, 34)
        _flush_events()
        self.assertEqual(bar.effectiveToolButtonStyle(), Qt.ToolButtonTextBesideIcon)
        self.assertTrue(bar.moreButton.isHidden())
        vis_seps = [w for w in bar._widgets if type(w).__name__ == "CommandSeparator" and not w.isHidden()]
        self.assertLessEqual(len(vis_seps), 2)

        # Tooltip includes live shortcut
        pin_btn = next(b for b in bar.commandButtons if b.action() is acts["pin1"])
        self.assertIn(QKeySequence("Ctrl+Shift+S").toString(QKeySequence.NativeText), pin_btn.toolTip())

        # Medium width: low priority overflows first, pinned + high retained in stable declaration order
        bar.resize(400, 34)
        _flush_events()
        self.assertFalse(bar.moreButton.isHidden())
        visible_btns = [b for b in bar.commandButtons if not b.isHidden()]
        visible_acts = [b.action() for b in visible_btns]
        self.assertIn(acts["pin1"], visible_acts)
        self.assertIn(acts["high1"], visible_acts)
        self.assertNotIn(acts["low1"], visible_acts)
        # Declaration order preserved: pin1 appears before high1
        self.assertLess(visible_acts.index(acts["pin1"]), visible_acts.index(acts["high1"]))

        # No orphan separator in visible bar layout
        vis_seq = [w for w in bar._widgets if not w.isHidden()]
        if vis_seq:
            self.assertNotEqual(type(vis_seq[0]).__name__, "CommandSeparator")
            self.assertNotEqual(type(vis_seq[-1]).__name__, "CommandSeparator")

        # More menu actions are deduplicated
        more_acts = bar.moreActions()
        self.assertEqual(len(more_acts), len(set(id(a) for a in more_acts)))
        self.assertIn(acts["low1"], more_acts)

        # Narrow screen: switches to icon-only while preserving user preferred toolButtonStyle
        bar.resize(260, 34)
        _flush_events()
        self.assertEqual(bar.effectiveToolButtonStyle(), Qt.ToolButtonIconOnly)
        self.assertEqual(bar.toolButtonStyle(), Qt.ToolButtonTextBesideIcon)

        # Checkable overflow menu item paints cleanly (no TypeError on StateFlag & int)
        chk = QAction(FluentIcon.ACCEPT.icon(), "网格开关", bar)
        chk.setCheckable(True)
        chk.setChecked(True)
        bar.addHiddenAction(chk)
        cm = CommandMenu(bar)
        self.assertTrue(bar._populateOverflowMenu(cm))
        cm.show()
        _flush_events()
        self.assertFalse(cm.grab().isNull())
        cm.close()
        cm.deleteLater()

        bar.close()
        bar.deleteLater()

    def test_command_bar_exclusive_action_group_and_delete_later_resize(self):
        bar = CommandBar()
        group = QActionGroup(bar)
        group.setExclusive(True)
        a1 = QAction("左", bar)
        a1.setCheckable(True)
        a1.setChecked(True)
        a2 = QAction("右", bar)
        a2.setCheckable(True)
        group.addAction(a1)
        group.addAction(a2)

        triggers = []
        a1.triggered.connect(lambda: triggers.append("a1"))
        a2.triggered.connect(lambda: triggers.append("a2"))

        b1 = bar.addAction(a1)
        b2 = bar.addAction(a2)
        bar.resize(400, 34)
        bar.show()
        _flush_events()

        # Re-clicking already-checked exclusive action keeps button synced & triggers once
        QTest.mouseClick(b1, Qt.LeftButton)
        _flush_events()
        self.assertTrue(a1.isChecked())
        self.assertTrue(b1.isChecked())
        self.assertEqual(triggers, ["a1"])

        QTest.mouseClick(b2, Qt.LeftButton)
        _flush_events()
        self.assertFalse(a1.isChecked())
        self.assertFalse(b1.isChecked())
        self.assertTrue(a2.isChecked())
        self.assertTrue(b2.isChecked())
        self.assertEqual(triggers, ["a1", "a2"])

        # deleteLater normal + hidden action then resize must not crash
        norm = QAction("普通待删", bar)
        hid = QAction("隐藏待删", bar)
        bar.addAction(norm)
        bar.addHiddenAction(hid)
        norm.deleteLater()
        hid.deleteLater()
        _flush_events()
        bar.resize(120, 34)
        _flush_events()
        bar.resize(500, 34)
        _flush_events()

        bar.close()
        bar.deleteLater()

    def test_open_more_menu_unregister_and_narrow_text_only_fallback(self):
        mgr = CommandManager()
        bar = ResponsiveCommandBar()
        bar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        bar.setAdaptiveDisplayMode(True)
        bar.setAdaptiveBreakpoints(compactWidth=320)

        hits = []
        save_act = mgr.register("save", text="保存", icon=FluentIcon.SAVE, handler=lambda: hits.append("save"))
        text_only_act = mgr.register("plain", text="无图命令", handler=lambda: hits.append("plain"))
        keep_act = mgr.register("keep", text="保留项", icon=FluentIcon.INFO, handler=lambda: hits.append("keep"))
        mgr.bindCommandBar(bar, ["plain"], hiddenCommandIds=["save", "keep"])

        # Open more menu, then unregister 'save' -> removed from open menu immediately
        bar.resize(600, 34)
        bar.show()
        _flush_events()
        bar._showMoreActionsMenu()
        _flush_events()
        menu = bar._openMoreMenuRef()
        self.assertIsNotNone(menu)
        self.assertIn(save_act, menu.menuActions())

        mgr.unregister("save")
        _flush_events()
        self.assertNotIn(save_act, menu.menuActions())
        self.assertIn(keep_act, menu.menuActions())

        # Unregister last remaining overflow action -> open menu closes (and may deleteLater) automatically
        from qfluentwidgets.components.widgets._m3_utils import isQtValid
        mgr.unregister("keep")
        _flush_events()
        self.assertTrue(not isQtValid(menu) or not menu.isVisible())

        # Narrow adaptive mode: text-only action keeps TextOnly, never blank; adding icon switches to IconOnly
        bar.resize(260, 34)
        _flush_events()
        plain_btn = next(b for b in bar.commandButtons if b.action() is text_only_act)
        self.assertEqual(plain_btn.toolButtonStyle(), Qt.ToolButtonTextOnly)
        self.assertFalse(plain_btn.isIconOnly())

        text_only_act.setIcon(FluentIcon.EDIT.icon())
        _flush_events()
        self.assertEqual(plain_btn.toolButtonStyle(), Qt.ToolButtonIconOnly)

        text_only_act.setIcon(Action().icon())
        _flush_events()
        self.assertEqual(plain_btn.toolButtonStyle(), Qt.ToolButtonTextOnly)

        mgr.deleteLater()
        bar.close()
        bar.deleteLater()

    # ------------------------------------------------------------------
    # 6. Demo smoke test (Ctrl+K, Ctrl+S, button click, counts, dark theme)
    # ------------------------------------------------------------------
    def test_command_system_demo_smoke(self):
        from examples.widgets.command_system_demo import CommandSystemDemo

        demo = CommandSystemDemo()
        demo.show()
        demo.activateWindow()
        demo.inputEdit.setFocus()
        _flush_events()

        # Ctrl+S triggers save once
        QTest.keyClick(demo.inputEdit, Qt.Key_S, Qt.ControlModifier)
        _flush_events()
        self.assertEqual(demo._execCounts.get("file.save", 0), 1)

        # Ctrl+K opens palette, Esc restores focus to inputEdit
        QTest.keyClick(demo.inputEdit, Qt.Key_K, Qt.ControlModifier)
        _flush_events()
        self.assertTrue(demo.palette.isVisible())
        QTest.keyClick(demo.palette.searchEdit, Qt.Key_Escape)
        _flush_events()
        self.assertFalse(demo.palette.isVisible())
        self.assertIs(self.app.focusWidget(), demo.inputEdit)

        # Clicking CommandBar save button increments count to 2
        save_act = demo._manager.action("file.save")
        save_btn = next(b for b in demo.commandBar.commandButtons if b.action() is save_act)
        QTest.mouseClick(save_btn, Qt.LeftButton)
        _flush_events()
        self.assertEqual(demo._execCounts.get("file.save", 0), 2)

        # Toggle dark theme and resize narrow/wide cleanly
        demo._toggleTheme()
        demo.resize(760, 640)
        _flush_events()
        self.assertLessEqual(demo.commandBar.width(), demo.barCard.width())
        self.assertFalse(demo.grab().isNull())

        demo.close()
        demo.deleteLater()


if __name__ == "__main__":
    unittest.main()
