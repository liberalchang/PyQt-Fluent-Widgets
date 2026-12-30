# coding:utf-8
"""Regression tests for window frameless flags, filled sidebar MENU overlay,
navigation auto expand width (F1), and navigation auto resize (F2)."""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from fluentkit.common.config import Theme
from fluentkit.common.design_tokens import MaterialMode
from fluentkit.common.icon import FluentIcon as FIF
from fluentkit.common.material_surface import has_user_custom_qss
from fluentkit.common.style_sheet import setTheme
from fluentkit.components.navigation import (
    NavigationDisplayMode,
    NavigationItemPosition,
    NavigationPanel,
    NavigationWidget,
)
from fluentkit.components.widgets.views_navigation import FilledMSNavigationBar
from fluentkit.components.widgets.views_windows import (
    FilledFluentWindow,
    FilledMSFluentWindow,
    FilledSplitFluentWindow,
    FluentMainWindow,
    GuideWindow,
)
from fluentkit.window.fluent_window import (
    FluentWindow,
    MSFluentWindow,
    SplitFluentWindow,
    TopNavigationFluentWindow,
)

app = QApplication.instance() or QApplication(sys.argv)


def _flush(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


def _wait_ani(panel: NavigationPanel, timeout_ms: int = 800):
    elapsed = 0
    while panel.expandAni.state() == panel.expandAni.State.Running and elapsed < timeout_ms:
        QTest.qWait(20)
        elapsed += 20
    app.processEvents()


def _render_widget(widget, bg=QColor(0, 0, 0, 0)) -> QImage:
    dpr = widget.devicePixelRatioF() or 1.0
    img = QImage(int(round(widget.width() * dpr)), int(round(widget.height() * dpr)), QImage.Format_ARGB32)
    img.setDevicePixelRatio(dpr)
    img.fill(bg)
    painter = QPainter(img)
    widget.render(painter, QPoint())
    painter.end()
    return img


def _make_pages(win, items, prefix="pg"):
    widgets = []
    for i, text in enumerate(items):
        page = QLabel(text)
        page.setObjectName(f"{prefix}_{id(win)}_{i}")
        win.addSubInterface(page, FIF.HOME if i % 2 == 0 else FIF.SETTING, text)
        widgets.append(page)
    return widgets


class TestBug1FramelessFlags(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows-only frameless flag regression")
    def test_all_fluent_windows_use_frameless_hint_without_no_titlebar_bg_hint(self):
        classes = (
            FluentWindow,
            FilledFluentWindow,
            FilledMSFluentWindow,
            FilledSplitFluentWindow,
            SplitFluentWindow,
            MSFluentWindow,
            TopNavigationFluentWindow,
            GuideWindow,
            FluentMainWindow,
        )
        has_hint_attr = hasattr(Qt, "NoTitleBarBackgroundHint")
        for cls in classes:
            with self.subTest(window=cls.__name__):
                win = cls()
                flags = win.windowFlags()
                self.assertTrue(
                    bool(flags & Qt.FramelessWindowHint),
                    f"{cls.__name__} missing Qt.FramelessWindowHint: {flags!r}",
                )
                if has_hint_attr:
                    self.assertFalse(
                        bool(flags & Qt.NoTitleBarBackgroundHint),
                        f"{cls.__name__} unexpectedly has Qt.NoTitleBarBackgroundHint: {flags!r}",
                    )
                self.assertFalse(
                    bool(flags & Qt.WindowSystemMenuHint),
                    f"{cls.__name__} unexpectedly has Qt.WindowSystemMenuHint: {flags!r}",
                )
                import ctypes
                gwl_style = ctypes.windll.user32.GetWindowLongW(int(win.winId()), -16) & 0xFFFFFFFF
                self.assertEqual(
                    gwl_style & 0x00080000,  # WS_SYSMENU
                    0,
                    f"{cls.__name__} HWND unexpectedly has WS_SYSMENU (GWL_STYLE=0x{gwl_style:08x})",
                )
                win.deleteLater()
        _flush()

    @unittest.skipUnless(sys.platform == "win32", "Windows-only frameless flag regression")
    def test_stay_on_top_preserved_and_material_switch_keeps_flags(self):
        win = FilledFluentWindow()
        win.setWindowFlags(win.windowFlags() | Qt.WindowStaysOnTopHint)
        win.updateFrameless()
        flags = win.windowFlags()
        self.assertTrue(bool(flags & Qt.FramelessWindowHint))
        self.assertTrue(bool(flags & Qt.WindowStaysOnTopHint))
        if hasattr(Qt, "NoTitleBarBackgroundHint"):
            self.assertFalse(bool(flags & Qt.NoTitleBarBackgroundHint))

        for mode in (MaterialMode.MICA, MaterialMode.SOLID):
            win.setMaterialMode(mode)
            _flush()
            self.assertTrue(bool(win.windowFlags() & Qt.FramelessWindowHint))
            if hasattr(Qt, "NoTitleBarBackgroundHint"):
                self.assertFalse(bool(win.windowFlags() & Qt.NoTitleBarBackgroundHint))

        win.deleteLater()
        _flush()


class TestBug2FilledSidebarOverlay(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)
        _flush()

    def test_filled_sidebar_preserves_navigation_qss(self):
        for cls in (FilledFluentWindow, FilledSplitFluentWindow):
            with self.subTest(window=cls.__name__):
                win = cls()
                panel = win.navigationInterface.panel
                qss = panel.styleSheet()
                self.assertIn("NavigationPanel[menu=true]", qss)
                self.assertIn("NavigationPanel[menu=false]", qss)
                self.assertIn("#scrollWidget", qss)
                self.assertFalse(has_user_custom_qss(panel))
                self.assertTrue(bool(panel.property("filledSidebar")))
                win.deleteLater()
        _flush()

    def test_filled_menu_overlay_opaque_rounded_and_matches_standard(self):
        for theme in (Theme.LIGHT, Theme.DARK):
            for material in (MaterialMode.SOLID, MaterialMode.MICA):
                with self.subTest(theme=theme.value, material=material.value):
                    setTheme(theme)
                    std = FluentWindow()
                    filled = FilledFluentWindow()
                    try:
                        for w in (std, filled):
                            w.setMaterialMode(material)
                            _make_pages(w, ["概览", "设置"])
                            w.resize(840, 530)
                            w.show()
                        _flush()

                        std.navigationInterface.expand(useAni=False)
                        filled.navigationInterface.expand(useAni=False)
                        _flush()

                        std_panel = std.navigationInterface.panel
                        filled_panel = filled.navigationInterface.panel

                        self.assertEqual(filled_panel.displayMode, NavigationDisplayMode.MENU)
                        self.assertIs(filled_panel.property("menu"), True)
                        self.assertIs(std_panel.property("menu"), True)

                        std_img = _render_widget(std_panel, QColor(0, 0, 0, 0))
                        filled_img = _render_widget(filled_panel, QColor(0, 0, 0, 0))

                        # Interior and x=48 seam area must be strictly opaque and uniform
                        c_seam = filled_img.pixelColor(48, 200)
                        c_inner = filled_img.pixelColor(180, 200)
                        c_std = std_img.pixelColor(180, 200)
                        self.assertEqual(c_seam.alpha(), 255)
                        self.assertEqual(c_inner.alpha(), 255)
                        self.assertEqual(c_seam, c_inner)
                        self.assertEqual(c_inner, c_std)

                        # Top-right outer corner must be rounded (not filled with opaque panel bg)
                        corner_px = filled_img.pixelColor(filled_panel.width() - 1, 0)
                        self.assertNotEqual(corner_px, c_inner)
                    finally:
                        std.deleteLater()
                        filled.deleteLater()
                        _flush()

    def test_filled_sidebar_mode_transitions_and_ms_variant(self):
        win = FilledFluentWindow()
        _make_pages(win, ["概览", "设置"])
        win.resize(840, 530)
        win.show()
        _flush()

        panel = win.navigationInterface.panel
        panel.expand(useAni=False)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertIs(panel.property("menu"), True)

        win.resize(1300, 700)
        panel.expand(useAni=False)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertIs(panel.property("menu"), False)
        self.assertIs(panel.parent(), win.navigationInterface)
        self.assertFalse(has_user_custom_qss(panel))

        setTheme(Theme.DARK)
        _flush()
        self.assertFalse(_render_widget(panel).isNull())

        win.setMaterialMode(MaterialMode.HIGH_CONTRAST)
        _flush()
        self.assertFalse(_render_widget(panel).isNull())
        win.deleteLater()

        ms_win = FilledMSFluentWindow()
        self.assertIsInstance(ms_win.navigationInterface, FilledMSNavigationBar)
        pages = _make_pages(ms_win, ["主页", "库"])
        ms_win.resize(840, 530)
        ms_win.show()
        _flush()
        ms_win.switchTo(pages[1])
        self.assertIs(ms_win.stackedWidget.currentWidget(), pages[1])
        self.assertFalse(_render_widget(ms_win.navigationInterface).isNull())
        ms_win.deleteLater()
        _flush()


class TestF1AutoExpandWidth(unittest.TestCase):
    def tearDown(self):
        self.assertEqual(NavigationWidget.EXPAND_WIDTH, 312)
        _flush()

    def test_default_disabled_and_empty_fallback(self):
        win = FluentWindow()
        self.assertFalse(win.navigationInterface.isAutoExpandWidthEnabled())
        self.assertEqual(win.navigationInterface.effectiveExpandWidth(), 322)
        self.assertEqual(win.navigationInterface.panel.expandWidth, 322)

        win.navigationInterface.setAutoExpandWidthEnabled(True)
        self.assertTrue(win.navigationInterface.isAutoExpandWidthEnabled())
        self.assertEqual(win.navigationInterface.effectiveExpandWidth(), 322)
        win.deleteLater()
        _flush()

    def test_auto_width_adapts_short_cjk_english_long_and_no_truncation(self):
        short_win = FluentWindow(autoExpandWidth=True)
        _make_pages(short_win, ["概览", "设置"])
        short_w = short_win.navigationInterface.effectiveExpandWidth()
        self.assertGreaterEqual(short_w, NavigationPanel.MIN_AUTO_EXPAND_WIDTH)
        self.assertLess(short_w, 322)

        long_win = FluentWindow(autoExpandWidth=True)
        # Keep labels within MAX_AUTO_EXPAND_WIDTH even with offscreen fallback fonts
        long_labels = [
            "首页 Home",
            "实时监控中心",
            "Folder Library",
        ]
        _make_pages(long_win, long_labels)
        long_w = long_win.navigationInterface.effectiveExpandWidth()
        self.assertGreater(long_w, short_w)
        self.assertLessEqual(long_w, NavigationPanel.MAX_AUTO_EXPAND_WIDTH)

        long_win.resize(1300, 700)
        long_win.navigationInterface.expand(useAni=False)
        _flush()
        for item_obj in long_win.navigationInterface.panel.items.values():
            w = item_obj.widget
            item_widget = w.itemWidget if hasattr(w, "itemWidget") else w
            m = item_widget._margins()
            left = (44 + m.left()) if not item_widget.icon().isNull() else (16 + m.left())
            available = item_widget.width() - 13 - left - m.right()
            text_w = QFontMetrics(item_widget.font()).horizontalAdvance(item_widget.text())
            self.assertGreaterEqual(
                available,
                text_w,
                f"Text truncated for {item_widget.text()!r}: available={available} < text={text_w}",
            )

        # Ultra-long label clamped to MAX_AUTO_EXPAND_WIDTH
        ultra = QLabel("Ultra")
        ultra.setObjectName("ultra_item")
        long_win.addSubInterface(ultra, FIF.INFO, "X" * 120)
        self.assertEqual(long_win.navigationInterface.effectiveExpandWidth(), NavigationPanel.MAX_AUTO_EXPAND_WIDTH)

        short_win.deleteLater()
        long_win.deleteLater()
        _flush()

    def test_tree_child_header_user_card_and_dynamic_update(self):
        win = FluentWindow(autoExpandWidth=True)
        parent_page = QLabel("Parent")
        parent_page.setObjectName("parent_pg")
        child_page = QLabel("Child")
        child_page.setObjectName("child_pg")

        win.addSubInterface(parent_page, FIF.FOLDER, "父级目录")
        short_w = win.navigationInterface.effectiveExpandWidth()
        win.addSubInterface(child_page, FIF.DOCUMENT, "较长的子级菜单名称", parent=parent_page)
        child_w = win.navigationInterface.effectiveExpandWidth()
        self.assertGreater(child_w, short_w)

        win.navigationInterface.addItemHeader("这是一个比较长的分组标题头信息")
        header_w = win.navigationInterface.effectiveExpandWidth()
        self.assertGreaterEqual(header_w, child_w)

        # Adding a longer item while expanded immediately updates panel width
        win.resize(1300, 700)
        win.navigationInterface.expand(useAni=False)
        _flush()
        before_panel_w = win.navigationInterface.panel.width()
        wide_page = QLabel("Wide")
        wide_page.setObjectName("wide_pg")
        win.addSubInterface(wide_page, FIF.SETTING, "Extraordinarily Wide Label For Expansion")
        _flush()
        self.assertGreater(win.navigationInterface.panel.width(), before_panel_w)
        self.assertEqual(win.navigationInterface.panel.width(), win.navigationInterface.effectiveExpandWidth())
        self.assertEqual(win.navigationInterface.width(), win.navigationInterface.effectiveExpandWidth())

        win.deleteLater()
        _flush()

    def test_manual_set_expand_width_overrides_and_no_global_pollution(self):
        w1 = FluentWindow(autoExpandWidth=True)
        w2 = FluentWindow(autoExpandWidth=True)
        _make_pages(w1, ["A", "B"])
        _make_pages(w2, ["Medium English Navigation Item", "Second Item"])

        w1_auto = w1.navigationInterface.effectiveExpandWidth()
        w2_auto = w2.navigationInterface.effectiveExpandWidth()
        self.assertNotEqual(w1_auto, w2_auto)

        # Expand both and verify per-instance widths do not pollute each other
        w1.resize(1300, 700)
        w2.resize(1300, 700)
        w1.navigationInterface.expand(useAni=False)
        w2.navigationInterface.expand(useAni=False)
        _flush()

        w1_item = next(iter(w1.navigationInterface.panel.items.values())).widget
        w2_item = next(iter(w2.navigationInterface.panel.items.values())).widget
        self.assertEqual(w1_item.width(), w1_auto - 10)
        self.assertEqual(w2_item.width(), w2_auto - 10)
        self.assertEqual(NavigationWidget.EXPAND_WIDTH, 312)

        # Explicit setExpandWidth switches to manual mode on w1 only
        w1.navigationInterface.setExpandWidth(240)
        self.assertFalse(w1.navigationInterface.isAutoExpandWidthEnabled())
        self.assertEqual(w1.navigationInterface.effectiveExpandWidth(), 240)
        self.assertEqual(w1.navigationInterface.panel.width(), 240)
        self.assertEqual(w1_item.width(), 230)
        # w2 remains unaffected in auto mode
        self.assertTrue(w2.navigationInterface.isAutoExpandWidthEnabled())
        self.assertEqual(w2.navigationInterface.effectiveExpandWidth(), w2_auto)
        self.assertEqual(w2_item.width(), w2_auto - 10)

        # Re-enable auto mode
        w1.navigationInterface.setAutoExpandWidthEnabled(True)
        self.assertTrue(w1.navigationInterface.isAutoExpandWidthEnabled())
        self.assertEqual(w1.navigationInterface.effectiveExpandWidth(), w1_auto)

        w1.deleteLater()
        w2.deleteLater()
        _flush()

    def test_constructor_flags_on_variants(self):
        for cls in (FluentWindow, FilledFluentWindow, SplitFluentWindow, FilledSplitFluentWindow):
            with self.subTest(window=cls.__name__):
                w = cls(autoExpandWidth=True, autoResizeNavigation=True)
                self.assertTrue(w.navigationInterface.isAutoExpandWidthEnabled())
                self.assertTrue(w.navigationInterface.isAutoResizeEnabled())
                w.deleteLater()
        _flush()


class TestF2AutoResizeNavigation(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)
        _flush()

    def test_default_stays_compact_at_1300(self):
        win = FluentWindow()
        _make_pages(win, ["概览", "设置"])
        win.resize(1300, 700)
        win.show()
        _flush(50)
        self.assertFalse(win.navigationInterface.isAutoResizeEnabled())
        self.assertEqual(win.navigationInterface.panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(win.navigationInterface.width(), 48)
        win.deleteLater()
        _flush()

    def test_auto_resize_expand_collapse_reexpand_and_height_no_jitter(self):
        win = FluentWindow(autoResizeNavigation=True)
        _make_pages(win, ["概览", "设置"])
        win.resize(1300, 700)
        win.show()
        _wait_ani(win.navigationInterface.panel)
        panel = win.navigationInterface.panel
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.navigationInterface.width(), panel.effectiveExpandWidth())

        # Manual collapse followed by height-only resize must not bounce back open
        panel.collapse()
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        win.resize(1300, 780)
        _flush(50)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        # Widen then shrink below collapse threshold -> COMPACT
        win.resize(1320, 780)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        win.resize(700, 780)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(win.navigationInterface.width(), 48)

        # Re-expand
        win.resize(1280, 780)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.navigationInterface.width(), panel.effectiveExpandWidth())

        win.deleteLater()
        _flush()

    def test_manual_menu_then_widen_transitions_to_side_by_side_expand(self):
        win = FilledFluentWindow(autoResizeNavigation=True)
        _make_pages(win, ["概览", "设置"])
        win.resize(840, 530)
        win.show()
        _flush(50)
        panel = win.navigationInterface.panel
        panel.expand(useAni=False)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertIs(panel.parent(), win)
        self.assertIs(panel.property("menu"), True)

        win.resize(1300, 700)
        _wait_ani(panel)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertIs(panel.parent(), win.navigationInterface)
        self.assertIs(panel.property("menu"), False)
        self.assertEqual(win.navigationInterface.width(), panel.effectiveExpandWidth())
        self.assertGreaterEqual(win.stackedWidget.x(), panel.effectiveExpandWidth())

        win.deleteLater()
        _flush()

    def test_rapid_resize_reversal_matches_final_width(self):
        win = FluentWindow(autoResizeNavigation=True)
        _make_pages(win, ["概览", "设置"])
        win.resize(750, 600)
        win.show()
        _flush(30)
        panel = win.navigationInterface.panel
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        # Trigger expand animation, then immediately shrink below collapse threshold
        win.resize(1300, 600)
        QTest.qWait(30)
        win.resize(700, 600)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(win.navigationInterface.width(), 48)

        # Expand, then start collapse animation, then immediately widen above expand threshold
        win.resize(1300, 600)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        win.resize(700, 600)
        QTest.qWait(30)
        win.resize(1300, 600)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.navigationInterface.width(), panel.effectiveExpandWidth())

        win.deleteLater()
        _flush()

    def test_custom_auto_resize_range_never_auto_opens_menu(self):
        win = FluentWindow(autoResizeNavigation=True)
        _make_pages(win, ["概览", "设置"])
        with self.assertRaises(ValueError):
            win.navigationInterface.setAutoResizeRange(1000, 900)

        # User sets expand threshold below minimumExpandWidth (1008)
        win.navigationInterface.setAutoResizeRange(500, 600)
        collapse_w, expand_w = win.navigationInterface.getAutoResizeRange()
        self.assertEqual(collapse_w, 500)
        self.assertEqual(expand_w, win.navigationInterface.panel.minimumExpandWidth)

        win.resize(840, 600)
        win.show()
        _flush(50)
        # Must NOT have auto-opened MENU overlay at 840
        self.assertEqual(win.navigationInterface.panel.displayMode, NavigationDisplayMode.COMPACT)

        win.resize(1050, 600)
        _wait_ani(win.navigationInterface.panel)
        self.assertEqual(win.navigationInterface.panel.displayMode, NavigationDisplayMode.EXPAND)

        # Combined autoExpandWidth + autoResizeNavigation shrinks threshold cleanly
        short_auto = FluentWindow(autoResizeNavigation=True, autoExpandWidth=True)
        _make_pages(short_auto, ["概览", "设置"])
        c2, e2 = short_auto.navigationInterface.getAutoResizeRange()
        self.assertLess(e2, 1008)
        self.assertLess(c2, e2)
        short_auto.resize(e2 + 10, 600)
        short_auto.show()
        _wait_ani(short_auto.navigationInterface.panel)
        self.assertEqual(short_auto.navigationInterface.panel.displayMode, NavigationDisplayMode.EXPAND)

        win.deleteLater()
        short_auto.deleteLater()
        _flush()

    def test_non_collapsible_legacy_behavior(self):
        win = FluentWindow()
        _make_pages(win, ["概览", "设置"])
        win.navigationInterface.setCollapsible(False)
        win.resize(1300, 700)
        win.show()
        _flush(50)
        self.assertEqual(win.navigationInterface.panel.displayMode, NavigationDisplayMode.EXPAND)

        # With autoResize disabled and collapsible=False, shrinking must NOT collapse
        win.resize(700, 700)
        _wait_ani(win.navigationInterface.panel)
        self.assertEqual(win.navigationInterface.panel.displayMode, NavigationDisplayMode.EXPAND)
        win.deleteLater()
        _flush()


if __name__ == "__main__":
    unittest.main()
