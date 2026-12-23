# coding:utf-8
import os
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import QAbstractAnimation, QCoreApplication, QEvent, QPoint, QSize, Qt
from PySide6.QtGui import QAction, QColor, QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton, QVBoxLayout, QWidget

import qfluentwidgets as q
from qfluentwidgets import (
    CommandBar,
    CommandBarView,
    DensityMode,
    DrawerWindow,
    FluentIcon,
    MotionToken,
    MovableCommandBar,
    ResponsiveCommandBar,
    SemanticColor,
    Theme,
    TopNavigationBar,
    TopNavigationFluentWindow,
    VerticalCommandBar,
    clearMetricOverride,
    clearMotionDurationOverride,
    clearSemanticColorOverride,
    clearWidgetDesignOverrides,
    colorToQss,
    density,
    designMetric,
    designTokens,
    isReducedMotion,
    motionDuration,
    resetDesignTokens,
    semanticColor,
    setDensity,
    setMetricOverride,
    setMotionDurationOverride,
    setReducedMotion,
    setSemanticColorOverride,
    setTheme,
    setThemeColor,
    setWidgetDensity,
    setWidgetMetric,
    setWidgetMotionDuration,
    setWidgetReducedMotion,
    setWidgetSemanticColor,
    widgetDensity,
    widgetReducedMotion,
)
from qfluentwidgets.components.widgets.command_bar import CommandMenu
from qfluentwidgets.components.widgets.menu import MenuAnimationType
from qfluentwidgets.window.stacked_widget import StackedWidget


def _flush_events(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


class TestM2DesignTokens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        _flush_events()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        _flush_events()

    # ------------------------------------------------------------------
    # 1. Semantic colors, global/local overrides & restore
    # ------------------------------------------------------------------
    def test_semantic_colors_and_overrides(self):
        # All core categories resolve valid colors in both themes
        for token in SemanticColor:
            self.assertTrue(semanticColor(token, Theme.LIGHT).isValid())
            self.assertTrue(semanticColor(token, Theme.DARK).isValid())

        # Opaque hex formatting preserves M1 compatibility; translucent uses rgba
        self.assertEqual(colorToQss(QColor("#2c2c2c")), "#2c2c2c")
        self.assertTrue(colorToQss(QColor(0, 0, 0, 92)).startswith("rgba("))

        # Accent & focus ring track setThemeColor
        setThemeColor("#d83b01")
        self.assertEqual(
            semanticColor(SemanticColor.FOCUS_RING, Theme.LIGHT).name().lower(),
            q.ThemeColor.PRIMARY.color().name().lower(),
        )

        # Global override + clear
        setSemanticColorOverride(SemanticColor.BG_SURFACE, light="#f0f8ff", dark="#112233")
        self.assertEqual(semanticColor(SemanticColor.BG_SURFACE, Theme.LIGHT).name(), "#f0f8ff")
        self.assertEqual(semanticColor(SemanticColor.BG_SURFACE, Theme.DARK).name(), "#112233")
        clearSemanticColorOverride(SemanticColor.BG_SURFACE)
        self.assertEqual(semanticColor(SemanticColor.BG_SURFACE, Theme.LIGHT).name(), "#ffffff")
        self.assertEqual(semanticColor(SemanticColor.BG_SURFACE, Theme.DARK).name(), "#2c2c2c")

        # Invalid color rejected
        with self.assertRaises(ValueError):
            setSemanticColorOverride(SemanticColor.INFO, light="not-a-color")

        # Subtree local override isolated from sibling and restores cleanly
        root_a = QWidget()
        child_a = QWidget(root_a)
        root_b = QWidget()
        setWidgetSemanticColor(root_a, SemanticColor.ACCENT, light="#112244", dark="#88aaff")
        self.assertEqual(semanticColor(SemanticColor.ACCENT, Theme.LIGHT, child_a).name(), "#112244")
        self.assertEqual(semanticColor(SemanticColor.ACCENT, Theme.DARK, child_a).name(), "#88aaff")
        self.assertNotEqual(semanticColor(SemanticColor.ACCENT, Theme.LIGHT, root_b).name(), "#112244")

        clearWidgetDesignOverrides(root_a)
        self.assertEqual(
            semanticColor(SemanticColor.ACCENT, Theme.LIGHT, child_a).name(),
            semanticColor(SemanticColor.ACCENT, Theme.LIGHT, root_b).name(),
        )
        root_a.deleteLater()
        root_b.deleteLater()

    # ------------------------------------------------------------------
    # 2. Three densities, reparent inheritance & explicit customizations
    # ------------------------------------------------------------------
    def test_density_modes_and_explicit_customizations(self):
        host = QWidget()
        layout = QVBoxLayout(host)
        nav = TopNavigationBar(host)
        nav_btn = nav.addItem("home", FluentIcon.HOME, "工作台与系统总览")
        bar = CommandBar(host)
        bar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        bar.addAction(QAction(FluentIcon.SAVE.icon(), "保存当前工程", bar))
        dw = DrawerWindow(host)
        layout.addWidget(nav)
        layout.addWidget(bar)
        layout.addWidget(dw)
        host.resize(900, 600)
        host.show()
        _flush_events()

        # Standard matches legacy dimensions
        self.assertEqual(density(), DensityMode.STANDARD)
        self.assertEqual(nav.height(), 56)
        self.assertEqual(nav_btn.height(), 48)
        self.assertEqual(bar.height(), 34)
        self.assertEqual(bar.spacing(), 4)
        self.assertEqual(bar.iconSize(), QSize(16, 16))
        self.assertEqual(dw.right_drawer.close_btn.size(), QSize(32, 32))

        # Live switching without rebuild
        setDensity(DensityMode.COMPACT)
        _flush_events()
        self.assertEqual(nav.height(), 44)
        self.assertEqual(nav_btn.height(), 36)
        self.assertEqual(bar.height(), 28)
        self.assertEqual(bar.spacing(), 2)
        self.assertEqual(bar.iconSize(), QSize(14, 14))
        self.assertEqual(dw.right_drawer.close_btn.size(), QSize(28, 28))

        setDensity(DensityMode.COMFORTABLE)
        _flush_events()
        self.assertEqual(nav.height(), 64)
        self.assertEqual(nav_btn.height(), 56)
        self.assertEqual(bar.height(), 42)
        self.assertEqual(bar.spacing(), 8)
        self.assertEqual(bar.iconSize(), QSize(20, 20))
        self.assertEqual(dw.right_drawer.close_btn.size(), QSize(40, 40))

        # Explicit metric override + clear
        setMetricOverride("commandSpacing", 11)
        _flush_events()
        self.assertEqual(bar.spacing(), 11)
        clearMetricOverride("commandSpacing")
        _flush_events()
        self.assertEqual(bar.spacing(), 8)

        # Explicit widget customizations survive density & theme switches
        bar.setSpacing(13)
        bar.setIconSize(QSize(22, 22))
        custom_font = bar.font()
        custom_font.setPointSize(13)
        bar.setFont(custom_font)
        nav.setSelectedColor("#aa2233", "#ff8899")
        nav_font = nav_btn.font()
        nav_font.setPointSize(14)
        nav_btn.setFont(nav_font)

        setDensity(DensityMode.COMPACT)
        setTheme(Theme.DARK)
        _flush_events()
        self.assertEqual(bar.spacing(), 13)
        self.assertEqual(bar.iconSize(), QSize(22, 22))
        self.assertEqual(bar.font().pointSize(), 13)
        self.assertEqual(nav_btn.lightSelectedColor.name(), "#aa2233")
        self.assertEqual(nav_btn.darkSelectedColor.name(), "#ff8899")
        self.assertEqual(nav_btn.font().pointSize(), 14)

        # Button-level explicit setFont / setIconSize survive global density, theme,
        # semantic color, and local metric changes without bar-level overrides
        b_btn = CommandBar()
        for label in ("保存工程文件", "导入设备配置", "常规命令"):
            b_btn.addAction(QAction(FluentIcon.SAVE.icon(), label, b_btn))
        b_btn.show()
        _flush_events(20)
        btn0, btn1, btn2 = b_btn.commandButtons
        f0 = btn0.font()
        f0.setPointSize(18)
        f0.setBold(True)
        btn0.setFont(f0)
        btn1.setIconSize(QSize(26, 26))

        setDensity(DensityMode.COMPACT)
        setTheme(Theme.DARK)
        setSemanticColorOverride(SemanticColor.TEXT_PRIMARY, light="#111111", dark="#eeeeee")
        setWidgetMetric(b_btn, "commandSpacing", 6)
        _flush_events(20)
        self.assertEqual(btn0.font().pointSize(), 18)
        self.assertTrue(btn0.font().bold())
        self.assertEqual(btn1.iconSize(), QSize(26, 26))
        # Non-overridden sibling still follows density
        self.assertEqual(btn2.iconSize(), QSize(14, 14))
        self.assertEqual(b_btn.spacing(), 6)

        # Bar-level explicit setFont / setIconSize / setSpacing coexist with button overrides
        bar_font = b_btn.font()
        bar_font.setPointSize(13)
        b_btn.setFont(bar_font)
        b_btn.setIconSize(QSize(22, 22))
        b_btn.setSpacing(10)
        # Re-apply button-level customization on top of bar-level customization
        btn0.setFont(f0)
        btn1.setIconSize(QSize(26, 26))

        setDensity(DensityMode.COMFORTABLE)
        setTheme(Theme.LIGHT)
        _flush_events(20)
        self.assertEqual(b_btn.spacing(), 10)
        self.assertEqual(b_btn.iconSize(), QSize(22, 22))
        self.assertEqual(b_btn.font().pointSize(), 13)
        self.assertEqual(btn0.font().pointSize(), 18)
        self.assertTrue(btn0.font().bold())
        self.assertEqual(btn1.iconSize(), QSize(26, 26))
        self.assertEqual(btn2.font().pointSize(), 13)
        self.assertEqual(btn2.iconSize(), QSize(22, 22))

        clearSemanticColorOverride(SemanticColor.TEXT_PRIMARY)
        b_btn.close()
        b_btn.deleteLater()

        # Reparenting picks up ancestor local overrides immediately
        p = QWidget()
        setWidgetDensity(p, DensityMode.COMPACT)
        setWidgetMetric(p, "commandSpacing", 3)
        n2 = TopNavigationBar()
        n2.addItem("a", FluentIcon.HOME, "首页")
        b2 = CommandBar()
        b2.addAction(QAction(FluentIcon.ADD.icon(), "新增", b2))
        n2.setParent(p)
        b2.setParent(p)
        p.show()
        n2.show()
        b2.show()
        _flush_events()
        self.assertEqual(widgetDensity(n2), DensityMode.COMPACT)
        self.assertEqual(n2.height(), 44)
        self.assertEqual(b2.height(), 28)
        self.assertEqual(b2.spacing(), 3)

        # Clearing local override restores global density
        setDensity(DensityMode.COMFORTABLE)
        clearWidgetDesignOverrides(p)
        _flush_events()
        self.assertEqual(n2.height(), 64)
        self.assertEqual(b2.height(), 42)

        host.close()
        host.deleteLater()
        p.close()
        p.deleteLater()

    # ------------------------------------------------------------------
    # 3. Long Chinese labels & elision across 3 densities
    # ------------------------------------------------------------------
    def test_long_chinese_labels_and_elision(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        nav = TopNavigationBar(w)
        nav_btn = nav.addItem("long", FluentIcon.SETTING, "三维点云与场景参数配置管理中心")
        bar = CommandBar(w)
        bar.addAction(QAction(FluentIcon.SAVE.icon(), "导出综合验收与诊断报告文件", bar))
        layout.addWidget(nav)
        layout.addWidget(bar)
        w.resize(900, 300)
        w.show()

        for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            setDensity(mode)
            for style in (
                Qt.ToolButtonTextBesideIcon,
                Qt.ToolButtonTextOnly,
                Qt.ToolButtonTextUnderIcon,
            ):
                bar.setToolButtonStyle(style)
                bar.resizeToSuitableWidth()
                _flush_events()
                self.assertFalse(bar.grab().isNull())
            self.assertFalse(nav.grab().isNull())
            self.assertEqual(nav_btn.accessibleName(), "三维点云与场景参数配置管理中心")
            self.assertEqual(nav_btn.toolTip(), "三维点云与场景参数配置管理中心")

        # Forcibly narrow text button triggers elision and keeps tooltip eligible
        setWidgetMetric(nav, "navItemMaxWidth", 120)
        _flush_events()
        self.assertFalse(nav_btn.grab().isNull())
        self.assertTrue(nav_btn._isTextElided)

        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # 4. TopNavigationFluentWindow host integration
    # ------------------------------------------------------------------
    def test_top_nav_host_light_mode_and_return_button(self):
        win = TopNavigationFluentWindow(showReturnButton=True)
        self.assertTrue(win.navigationBar.isReturnButtonVisible())

        pages = []
        for i in range(3):
            page = QWidget()
            page.setObjectName(f"sub{i}")
            win.addSubInterface(page, FluentIcon.HOME, f"设备与系统配置{i}")
            pages.append(page)

        win.resize(1100, 680)
        win.show()
        _flush_events()

        # Switch pages via navigation item and check host layout
        win.switchTo(pages[1])
        _flush_events(320)
        self.assertIs(win.stackedWidget.currentWidget(), pages[1])
        self.assertEqual(pages[1].pos(), QPoint(0, 0))

        # Light style mode toggle & invalid value guard
        win.navigationBar.setItemStyle("light")
        self.assertEqual(win.navigationBar.itemStyle(), "light")
        for btn in win.navigationBar.buttons():
            self.assertFalse(btn.grab().isNull())
        with self.assertRaises(ValueError):
            win.navigationBar.setItemStyle("invalid")

        # Density changes resize navigationBar live without breaking stackedWidget
        for mode, expected_h in (
            (DensityMode.COMPACT, 44),
            (DensityMode.STANDARD, 56),
            (DensityMode.COMFORTABLE, 64),
        ):
            setDensity(mode)
            _flush_events()
            self.assertEqual(win.navigationBar.height(), expected_h)
            self.assertEqual(win.stackedWidget.y(), win.navigationBar.geometry().bottom() + 1)

        win.close()
        win.deleteLater()

    # ------------------------------------------------------------------
    # 5. Unified motion durations & reduced motion mid-flight final state
    # ------------------------------------------------------------------
    def test_motion_tokens_and_mid_flight_reduced_motion(self):
        self.assertEqual(motionDuration(MotionToken.PRESS), 80)
        self.assertEqual(motionDuration(MotionToken.HOVER), 100)
        self.assertEqual(motionDuration(MotionToken.INDICATOR), 180)
        self.assertEqual(motionDuration(MotionToken.MENU), 160)
        self.assertEqual(motionDuration(MotionToken.PAGE), 250)
        self.assertEqual(motionDuration(MotionToken.DRAWER), 260)

        setMotionDurationOverride(MotionToken.DRAWER, 190)
        self.assertEqual(motionDuration(MotionToken.DRAWER), 190)
        clearMotionDurationOverride(MotionToken.DRAWER)
        self.assertEqual(motionDuration(MotionToken.DRAWER), 260)

        # Mid-flight reduced motion across TopNavigationBar, Drawer, and StackedWidget
        host = QWidget()
        layout = QVBoxLayout(host)
        nav = TopNavigationBar(host)
        for k in ("0", "1", "2"):
            nav.addItem(k, FluentIcon.HOME, f"页面{k}")
        stack = StackedWidget(host)
        p0, p1, p2 = QWidget(), QWidget(), QWidget()
        stack.addWidget(p0)
        stack.addWidget(p1)
        stack.addWidget(p2)
        dw = DrawerWindow()
        dw.set_central_widget(QWidget())
        layout.addWidget(nav)
        layout.addWidget(stack)
        host.resize(820, 420)
        host.show()
        dw.resize(820, 420)
        dw.show()
        _flush_events()
        nav.setCurrentItem("0")
        _flush_events()

        nav.setCurrentItem("1")
        stack.setCurrentWidget(p1, popOut=False)
        dw.show_drawer("right", 260, "显示设置")
        _flush_events(35)

        setReducedMotion(True)
        _flush_events()
        self.assertTrue(isReducedMotion())
        self.assertEqual(motionDuration(MotionToken.DRAWER), 0)
        self.assertTrue(nav.widget("1").isSelected)
        self.assertFalse(nav.widget("0").isSelected)
        self.assertFalse(nav.widget("1").isAboutSelected)
        self.assertTrue(nav.indicator.isHidden())
        self.assertIs(stack.currentWidget(), p1)
        self.assertEqual(p1.pos(), QPoint(0, 0))
        self.assertIsNone(stack.view._ani)
        self.assertEqual(dw.right_drawer.geometry().getRect(), (560, 0, 260, 420))

        # Close and reopen under reduced motion reaches exact final states
        dw.hide_all_drawers()
        _flush_events()
        self.assertTrue(dw.right_drawer.isHidden())
        self.assertTrue(dw.mask.isHidden())
        dw.show_drawer("bottom", 140)
        _flush_events()
        self.assertEqual(dw.bottom_drawer.geometry().getRect(), (0, 280, 820, 140))

        # Mid-hide switch to reduced motion completes hide cleanly
        setReducedMotion(False)
        dw.show_drawer("left", 220)
        _flush_events(320)
        dw.hide_all_drawers()
        _flush_events(25)
        setReducedMotion(True)
        _flush_events()
        self.assertTrue(dw.left_drawer.isHidden())

        # Disabling indicator animation mid-flight finalizes selected item
        setReducedMotion(False)
        nav.setCurrentItem("2")
        _flush_events(20)
        nav.setIndicatorAnimationEnabled(False)
        _flush_events()
        self.assertTrue(nav.widget("2").isSelected)
        self.assertFalse(nav.widget("2").isAboutSelected)
        self.assertTrue(nav.indicator.isHidden())

        # Local reduced motion only affects scoped widget
        setWidgetReducedMotion(dw, True)
        self.assertTrue(widgetReducedMotion(dw.left_drawer))
        self.assertFalse(widgetReducedMotion(nav))
        setWidgetReducedMotion(dw, None)
        self.assertFalse(widgetReducedMotion(dw.left_drawer))

        # CommandMenu honors reduced motion (NONE animation manager)
        setReducedMotion(True)
        menu = CommandMenu(host)
        menu.addAction(QAction("测试菜单项", menu))
        menu.exec(QPoint(100, 100), ani=True, aniType=MenuAnimationType.DROP_DOWN)
        _flush_events()
        self.assertEqual(menu.aniManager.ani.state(), QAbstractAnimation.Stopped)
        menu.close()
        menu.deleteLater()

        host.close()
        host.deleteLater()
        dw.close()
        dw.deleteLater()

    # ------------------------------------------------------------------
    # 6. Drawer Escape, focus trap, focus restoration & theme isolation
    # ------------------------------------------------------------------
    def test_drawer_escape_focus_trap_and_restore(self):
        dw = DrawerWindow()
        central = QWidget()
        cl = QVBoxLayout(central)
        trigger = QPushButton("打开抽屉")
        other = QLineEdit()
        cl.addWidget(trigger)
        cl.addWidget(other)
        dw.set_central_widget(central)

        d_edit = QLineEdit()
        d_disabled = QPushButton("禁用按钮")
        d_disabled.setEnabled(False)
        d_hidden = QPushButton("隐藏按钮")
        d_hidden.hide()
        dw.right_drawer.content_layout.addWidget(d_disabled)
        dw.right_drawer.content_layout.addWidget(d_hidden)
        dw.right_drawer.content_layout.addWidget(d_edit)

        dw.resize(800, 500)
        dw.show()
        setReducedMotion(True)
        trigger.setFocus()
        _flush_events()

        dw.show_drawer("right", 300, title="属性面板")
        _flush_events()
        self.assertEqual(dw.right_drawer.accessibleName(), "属性面板")
        self.assertEqual(dw.right_drawer.close_btn.accessibleName(), "Close")
        # Skips disabled/hidden and focuses d_edit
        self.assertIs(self.app.focusWidget(), d_edit)

        # Tab cycles inside drawer between d_edit and close_btn (never escapes to `other`)
        dw.right_drawer.focusNextPrevChild(True)
        _flush_events()
        self.assertIs(self.app.focusWidget(), dw.right_drawer.close_btn)
        dw.right_drawer.focusNextPrevChild(True)
        _flush_events()
        self.assertIs(self.app.focusWidget(), d_edit)

        # Switching drawer directly preserves original trigger focus
        dw.show_drawer("left", 240, title="导航面板")
        _flush_events()
        self.assertIs(dw.active_drawer, dw.left_drawer)
        self.assertTrue(dw.right_drawer.isHidden())
        self.assertFalse(dw.mask.isHidden())
        QTest.keyClick(dw.left_drawer.close_btn, Qt.Key_Escape)
        _flush_events()
        self.assertTrue(dw.left_drawer.isHidden())
        self.assertTrue(dw.mask.isHidden())
        self.assertIs(self.app.focusWidget(), trigger)

        # Escape on mask closes drawer and restores focus
        dw.show_drawer("right", 300)
        _flush_events()
        dw.mask.setFocus()
        QTest.keyClick(dw.mask, Qt.Key_Escape)
        _flush_events()
        self.assertTrue(dw.right_drawer.isHidden())
        self.assertIs(self.app.focusWidget(), trigger)

        # Disabled drawer ignores Escape
        dw.show_drawer("right", 300)
        dw.right_drawer.setEnabled(False)
        QTest.keyClick(dw.right_drawer, Qt.Key_Escape)
        _flush_events()
        self.assertTrue(dw.right_drawer.is_visible)
        dw.right_drawer.setEnabled(True)
        dw.hide_all_drawers()
        _flush_events()

        # Local color override affects only dw, not sibling dw2
        dw2 = DrawerWindow()
        setWidgetSemanticColor(dw, SemanticColor.BG_SURFACE, light="#e6f2ff", dark="#112233")
        _flush_events()
        self.assertIn("#e6f2ff", dw.right_drawer.styleSheet().lower())
        self.assertIn("#ffffff", dw2.right_drawer.styleSheet().lower())
        clearWidgetDesignOverrides(dw)
        _flush_events()
        self.assertIn("#ffffff", dw.right_drawer.styleSheet().lower())

        dw.close()
        dw.deleteLater()
        dw2.close()
        dw2.deleteLater()

    # ------------------------------------------------------------------
    # 7. CommandBar keyboard, hidden/disabled, overflow & subclasses
    # ------------------------------------------------------------------
    def test_command_bar_keyboard_hidden_disabled_and_overflow(self):
        # Keyboard roving focus on horizontal bar
        host = QWidget()
        layout = QVBoxLayout(host)
        start = QLineEdit()
        bar = CommandBar()
        end = QLineEdit()
        calls = []

        a1 = QAction(FluentIcon.ADD.icon(), "新建", bar)
        a2 = QAction(FluentIcon.DELETE.icon(), "禁用", bar)
        a2.setEnabled(False)
        a3 = QAction(FluentIcon.HIDE.icon(), "隐藏", bar)
        a3.setVisible(False)
        a4 = QAction(FluentIcon.SAVE.icon(), "保存", bar)
        for act in (a1, a2, a3, a4):
            act.triggered.connect(lambda _c=False, t=act.text(): calls.append(t))
            bar.addAction(act)

        layout.addWidget(start)
        layout.addWidget(bar)
        layout.addWidget(end)
        host.resize(600, 200)
        host.show()
        start.setFocus()
        _flush_events()

        # Hidden action is excluded from visible buttons & bar layout
        btns = bar.commandButtons
        self.assertTrue(btns[2].isHidden())

        QTest.keyClick(start, Qt.Key_Tab)
        _flush_events()
        self.assertIs(self.app.focusWidget(), btns[0])
        self.assertFalse(btns[0].grab().isNull())

        # Right skips disabled (btns[1]) and hidden (btns[2]) -> lands on btns[3]
        QTest.keyClick(btns[0], Qt.Key_Right)
        _flush_events()
        self.assertIs(self.app.focusWidget(), btns[3])

        QTest.keyClick(btns[3], Qt.Key_Return)
        _flush_events()
        self.assertEqual(calls, ["保存"])

        # Disabled button ignores Return/Space
        btns[1].keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier))
        self.assertEqual(calls, ["保存"])

        # Tab exits CommandBar to end
        QTest.keyClick(btns[3], Qt.Key_Tab)
        _flush_events()
        self.assertIs(self.app.focusWidget(), end)

        # Hidden action in _hiddenActions does not show moreButton
        h_act = QAction("仅隐藏", bar)
        h_act.setVisible(False)
        bar.addHiddenAction(h_act)
        _flush_events()
        self.assertTrue(bar.moreButton.isHidden())
        bar.removeHiddenAction(h_act)

        # Vertical keyboard uses Up/Down
        vbar = VerticalCommandBar()
        va1 = QAction(FluentIcon.ADD.icon(), "上", vbar)
        va2 = QAction(FluentIcon.SAVE.icon(), "下", vbar)
        vbar.addActions([va1, va2])
        vbar.resizeToSuitableHeight()
        vbar.show()
        vbtns = vbar.commandButtons
        vbtns[0].setFocus()
        _flush_events()
        QTest.keyClick(vbtns[0], Qt.Key_Down)
        _flush_events()
        self.assertIs(self.app.focusWidget(), vbtns[1])
        vbar.close()
        vbar.deleteLater()

        # Overflow containment across all CommandBar variants & densities
        for cls in (CommandBar, MovableCommandBar, ResponsiveCommandBar, VerticalCommandBar):
            b = cls()
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            for label in ("保存工程文件", "同步设备参数", "导出最新任务", "日志"):
                b.addAction(QAction(FluentIcon.SAVE.icon(), label, b))
            b.show()
            for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(mode)
                _flush_events()
                vert = b.orientation() == Qt.Vertical
                for size in (120, 180, 235, 350, 680):
                    b.resize(b.width() if vert else size, size if vert else b.height())
                    _flush_events()
                    visible = [x for x in list(b.commandButtons) + [b.moreButton] if not x.isHidden()]
                    self.assertTrue(visible)
                    for x in visible:
                        self.assertTrue(
                            b.rect().contains(x.geometry()),
                            f"{cls.__name__} {mode} size={size} rect={b.rect()} child={x.geometry()}",
                        )
                    self.assertEqual(
                        b.moreButton.isHidden(),
                        all(not x.isHidden() for x in b.commandButtons),
                    )
            b.close()
            b.deleteLater()

        # MovableCommandBar drag handle scales with density
        mb = MovableCommandBar()
        mb.addAction(QAction(FluentIcon.MOVE.icon(), "移动", mb))
        mb.show()
        for mode, expected_handle in (
            (DensityMode.COMPACT, 16),
            (DensityMode.STANDARD, 20),
            (DensityMode.COMFORTABLE, 24),
        ):
            setDensity(mode)
            _flush_events()
            self.assertEqual(mb._dragHandleSize(), expected_handle)
            self.assertFalse(mb.grab().isNull())
        mb.close()
        mb.deleteLater()

        # CommandBarView renders cleanly
        view = CommandBarView()
        view.addAction(QAction(FluentIcon.COPY.icon(), "复制", view))
        view.resizeToSuitableWidth()
        view.show()
        self.assertFalse(view.grab().isNull())
        view.close()
        view.deleteLater()

        host.close()
        host.deleteLater()

    # ------------------------------------------------------------------
    # 8. Signal destruction & cross-instance isolation
    # ------------------------------------------------------------------
    def test_lifecycle_destroy_and_no_cross_instance_interference(self):
        nav = TopNavigationBar()
        btn = nav.addItem("temp", FluentIcon.HOME, "临时")
        hits = []
        btn.clicked.connect(lambda: hits.append(1))
        nav.removeWidget("temp")
        btn.click()
        self.assertEqual(nav.items, {})
        self.assertIsNone(btn._navBar())
        _flush_events()

        bar = CommandBar()
        act = QAction("移除项", bar)
        bar.addAction(act)
        cbtn = bar.commandButtons[0]
        bar.removeAction(act)
        self.assertIsNone(cbtn._commandBar())
        _flush_events()

        dw = DrawerWindow()
        setWidgetDensity(dw, DensityMode.COMPACT)
        nav.deleteLater()
        bar.deleteLater()
        dw.deleteLater()
        _flush_events()

        # Global changes after destruction must not raise RuntimeError
        setDensity(DensityMode.COMFORTABLE)
        setTheme(Theme.DARK)
        setThemeColor("#336699")
        setReducedMotion(True)
        _flush_events()

    # ------------------------------------------------------------------
    # 9. Runnable demo smoke & import without NumPy
    # ------------------------------------------------------------------
    def test_demo_smoke_and_import_without_numpy(self):
        from examples.layout.design_system_demo import DesignSystemDemoWindow

        win = DesignSystemDemoWindow()
        win.show()
        _flush_events()
        for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            setDensity(mode)
            _flush_events()
        setTheme(Theme.DARK)
        _flush_events()
        win.navigationBar.setItemStyle("light")
        setReducedMotion(True)
        _flush_events()
        win.drawer_window.show_drawer("right", 280, "示例抽屉")
        _flush_events()
        win.drawer_window.hide_all_drawers()
        _flush_events()
        win.close()
        win.deleteLater()

        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        code = (
            "import sys; sys.path.insert(0, %r)\n"
            "class Block:\n"
            "    def find_spec(self, name, path, target=None):\n"
            "        if name.split('.')[0] in ('numpy','vispy','scipy','PIL','colorthief','OpenGL'):\n"
            "            raise ModuleNotFoundError(name)\n"
            "        return None\n"
            "sys.meta_path.insert(0, Block())\n"
            "from PySide6.QtWidgets import QApplication\n"
            "app = QApplication([])\n"
            "from qfluentwidgets import (\n"
            "    DensityMode, MotionToken, SemanticColor, designTokens,\n"
            "    setDensity, setReducedMotion, semanticColor,\n"
            "    TopNavigationBar, DrawerWindow, CommandBar,\n"
            ")\n"
            "assert designTokens.density() == DensityMode.STANDARD\n"
            "assert semanticColor(SemanticColor.ACCENT).isValid()\n"
            "print('OK')\n"
        ) % REPO_ROOT
        r = subprocess.run(
            [sys.executable, "-B", "-c", code],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
