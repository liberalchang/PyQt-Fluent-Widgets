# coding:utf-8
"""Regression tests for window frameless flags, filled sidebar MENU overlay,
navigation auto expand width (F1), and navigation auto resize (F2)."""
import os
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QSize, Qt, qVersion
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QRegion, QResizeEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from fluentkit.common.config import Theme
from fluentkit.common.design_tokens import MaterialMode
from fluentkit.common.icon import FluentIcon as FIF
from fluentkit.common.material_surface import has_user_custom_qss
from fluentkit.common.style_sheet import setTheme
from fluentkit.components.navigation import (
    NavigationDisplayMode,
    NavigationInterface,
    NavigationItemPosition,
    NavigationPanel,
    NavigationWidget,
)
from fluentkit.components.widgets.card_widget import CardWidget
from fluentkit.components.widgets.label import CaptionLabel
from fluentkit.components.widgets.views_navigation import FilledMSNavigationBar
from fluentkit.components.widgets.views_windows import (
    FilledFluentWindow,
    FilledMSFluentWindow,
    FilledSplitFluentWindow,
    FluentMainWindow,
    GuideWindow,
)
from fluentkit.window.fluent_window import (
    FluentTitleBar,
    FluentWindow,
    MSFluentWindow,
    SplitFluentWindow,
    SplitTitleBar,
    TopNavigationFluentWindow,
)
from fluentkit.window.platform.backdrop import override_backdrop_applier

app = QApplication.instance() or QApplication(sys.argv)


def _qt_uses_no_titlebar_background_hint() -> bool:
    if not hasattr(Qt, "NoTitleBarBackgroundHint"):
        return False
    try:
        parts = tuple(int(x) for x in qVersion().split(".")[:2])
    except ValueError:
        return False
    return parts >= (6, 10)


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
    img = QImage(
        max(1, int(round(widget.width() * dpr))),
        max(1, int(round(widget.height() * dpr))),
        QImage.Format_ARGB32,
    )
    img.setDevicePixelRatio(dpr)
    img.fill(bg)
    painter = QPainter(img)
    widget.render(painter, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
    painter.end()
    return img


def _logical_to_physical(img: QImage, x: float, y: float):
    dpr = img.devicePixelRatio() or 1.0
    px = max(0, min(img.width() - 1, int(round(x * dpr))))
    py = max(0, min(img.height() - 1, int(round(y * dpr))))
    return px, py


def _sample_logical(img: QImage, x: float, y: float) -> QColor:
    px, py = _logical_to_physical(img, x, y)
    return img.pixelColor(px, py)


def _make_pages(win, items, prefix="pg"):
    widgets = []
    for i, text in enumerate(items):
        page = QLabel(text)
        page.setObjectName(f"{prefix}_{id(win)}_{i}")
        win.addSubInterface(page, FIF.HOME if i % 2 == 0 else FIF.SETTING, text)
        widgets.append(page)
    return widgets


class _SolidColorPage(QWidget):
    """Self-painted opaque page used to verify title bar clipping over child content."""

    def __init__(self, color):
        super().__init__()
        self.color = QColor(color)

    def paintEvent(self, e):
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.color)
        painter.end()


class TestBug1FramelessFlags(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows-only frameless flag regression")
    def test_all_fluent_windows_keep_no_titlebar_bg_hint_without_frameless_hint(self):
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
        is_win11 = sys.getwindowsversion().build >= 22000
        use_no_titlebar_hint = is_win11 and _qt_uses_no_titlebar_background_hint()
        for cls in classes:
            with self.subTest(window=cls.__name__):
                win = cls()
                flags = win.windowFlags()
                self.assertTrue(win.isWindow(), f"{cls.__name__} is not a top-level window")
                self.assertTrue(
                    bool(flags & Qt.Window),
                    f"{cls.__name__} missing Qt.Window: {flags!r}",
                )
                if use_no_titlebar_hint:
                    self.assertFalse(
                        bool(flags & Qt.FramelessWindowHint),
                        f"{cls.__name__} must not combine NoTitleBarBackgroundHint with FramelessWindowHint: {flags!r}",
                    )
                    self.assertTrue(
                        bool(flags & Qt.NoTitleBarBackgroundHint),
                        f"{cls.__name__} missing Qt.NoTitleBarBackgroundHint: {flags!r}",
                    )
                else:
                    self.assertTrue(
                        bool(flags & Qt.FramelessWindowHint),
                        f"{cls.__name__} missing Qt.FramelessWindowHint: {flags!r}",
                    )
                    if hasattr(Qt, "NoTitleBarBackgroundHint"):
                        self.assertFalse(
                            bool(flags & Qt.NoTitleBarBackgroundHint),
                            f"{cls.__name__} unexpectedly has Qt.NoTitleBarBackgroundHint: {flags!r}",
                        )
                win.deleteLater()
        _flush()

    @unittest.skipUnless(sys.platform == "win32", "Windows-only frameless flag regression")
    def test_stay_on_top_preserved_and_material_switch_keeps_flags(self):
        is_win11 = sys.getwindowsversion().build >= 22000
        use_no_titlebar_hint = is_win11 and _qt_uses_no_titlebar_background_hint()

        def _assert_flags(flags):
            self.assertTrue(bool(flags & Qt.Window))
            if use_no_titlebar_hint:
                self.assertFalse(bool(flags & Qt.FramelessWindowHint))
                self.assertTrue(bool(flags & Qt.NoTitleBarBackgroundHint))
            else:
                self.assertTrue(bool(flags & Qt.FramelessWindowHint))

        win = FilledFluentWindow()
        win.setWindowFlags(win.windowFlags() | Qt.WindowStaysOnTopHint)
        win.updateFrameless()
        flags = win.windowFlags()
        _assert_flags(flags)
        self.assertTrue(bool(flags & Qt.WindowStaysOnTopHint))

        for mode in (MaterialMode.MICA, MaterialMode.SOLID):
            win.setMaterialMode(mode)
            _flush()
            _assert_flags(win.windowFlags())
            self.assertTrue(bool(win.windowFlags() & Qt.WindowStaysOnTopHint))

        if is_win11:
            owned = FluentWindow(parent=win)
            self.assertTrue(owned.isWindow())
            self.assertIs(owned.parent(), win)
            _assert_flags(owned.windowFlags())
            owned.setWindowFlags(owned.windowFlags() | Qt.WindowStaysOnTopHint)
            owned.updateFrameless()
            self.assertTrue(owned.isWindow())
            self.assertIs(owned.parent(), win)
            self.assertTrue(bool(owned.windowFlags() & Qt.WindowStaysOnTopHint))
            _assert_flags(owned.windowFlags())
            owned.deleteLater()

        win.deleteLater()
        _flush()

    @unittest.skipUnless(sys.platform == "win32", "Windows-only real HWND regression")
    def test_real_windows_qpa_hwnd_styles_and_owned_parent(self):
        script = r"""
import ctypes
import sys
from PySide6.QtCore import Qt, qVersion
from PySide6.QtWidgets import QApplication

app = QApplication([])
assert app.platformName().lower() == "windows", app.platformName()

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

user32 = ctypes.windll.user32
GWL_STYLE = -16
GWL_EXSTYLE = -20
GW_OWNER = 4
WS_CHILD = 0x40000000
WS_SYSMENU = 0x00080000
WS_EX_TOPMOST = 0x00000008
is_win11 = sys.getwindowsversion().build >= 22000
use_no_titlebar_hint = is_win11 and hasattr(Qt, "NoTitleBarBackgroundHint") and tuple(
    int(x) for x in qVersion().split(".")[:2]
) >= (6, 10)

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

for cls in classes:
    w = cls()
    w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.show()
    app.processEvents()
    hwnd = int(w.winId())
    assert hwnd != 0, (cls.__name__, hwnd)
    assert bool(user32.IsWindow(ctypes.c_void_p(hwnd))), (cls.__name__, hwnd)
    style = user32.GetWindowLongW(ctypes.c_void_p(hwnd), GWL_STYLE) & 0xFFFFFFFF
    assert style != 0, (cls.__name__, hex(style))
    assert (style & WS_CHILD) == 0, (cls.__name__, hex(style))
    if is_win11:
        assert (style & WS_SYSMENU) == 0, (cls.__name__, hex(style))
    flags = w.windowFlags()
    assert bool(flags & Qt.Window), cls.__name__
    if use_no_titlebar_hint:
        assert not bool(flags & Qt.FramelessWindowHint), cls.__name__
        assert bool(flags & Qt.NoTitleBarBackgroundHint), cls.__name__
    else:
        assert bool(flags & Qt.FramelessWindowHint), cls.__name__

    # Repeated hide/show must keep the effective HWND free of WS_SYSMENU.
    w.hide()
    app.processEvents()
    w.show()
    app.processEvents()
    hwnd2 = int(w.winId())
    style2 = user32.GetWindowLongW(ctypes.c_void_p(hwnd2), GWL_STYLE) & 0xFFFFFFFF
    assert style2 != 0, (cls.__name__, hex(style2))
    if is_win11:
        assert (style2 & WS_SYSMENU) == 0, (cls.__name__, hex(style2))
    w.close()
    w.deleteLater()
    app.processEvents()

if is_win11:
    owner = FluentWindow()
    owner.setAttribute(Qt.WA_DontShowOnScreen, True)
    owner.show()
    app.processEvents()
    owner_hwnd = int(owner.winId())
    assert owner_hwnd != 0 and bool(user32.IsWindow(ctypes.c_void_p(owner_hwnd)))

    for cls in (FluentWindow, FilledFluentWindow):
        child = cls(parent=owner)
        child.setAttribute(Qt.WA_DontShowOnScreen, True)
        child.show()
        app.processEvents()
        assert child.isWindow(), cls.__name__
        assert child.parent() is owner, cls.__name__
        assert bool(child.windowFlags() & Qt.Window), cls.__name__
        if use_no_titlebar_hint:
            assert not bool(child.windowFlags() & Qt.FramelessWindowHint), cls.__name__
            assert bool(child.windowFlags() & Qt.NoTitleBarBackgroundHint), cls.__name__
        else:
            assert bool(child.windowFlags() & Qt.FramelessWindowHint), cls.__name__

        child_hwnd = int(child.winId())
        assert child_hwnd != 0 and child_hwnd != owner_hwnd
        assert bool(user32.IsWindow(ctypes.c_void_p(child_hwnd)))
        style = user32.GetWindowLongW(ctypes.c_void_p(child_hwnd), GWL_STYLE) & 0xFFFFFFFF
        assert style != 0, (cls.__name__, hex(style))
        assert (style & WS_CHILD) == 0, (cls.__name__, hex(style))
        assert (style & WS_SYSMENU) == 0, (cls.__name__, hex(style))
        gw_owner = int(user32.GetWindow(ctypes.c_void_p(child_hwnd), GW_OWNER))
        assert gw_owner == owner_hwnd, (cls.__name__, gw_owner, owner_hwnd)

        # Preserve owner, Qt.Window, stay-on-top, and no WS_SYSMENU across updateFrameless
        child.setWindowFlags(child.windowFlags() | Qt.WindowStaysOnTopHint)
        child.updateFrameless()
        child.show()
        app.processEvents()
        child_hwnd2 = int(child.winId())
        assert child.isWindow() and child.parent() is owner
        assert bool(child.windowFlags() & Qt.WindowStaysOnTopHint)
        assert bool(user32.IsWindow(ctypes.c_void_p(child_hwnd2)))
        style2 = user32.GetWindowLongW(ctypes.c_void_p(child_hwnd2), GWL_STYLE) & 0xFFFFFFFF
        ex_style2 = user32.GetWindowLongW(ctypes.c_void_p(child_hwnd2), GWL_EXSTYLE) & 0xFFFFFFFF
        assert style2 != 0
        assert (style2 & WS_CHILD) == 0, (cls.__name__, hex(style2))
        assert (style2 & WS_SYSMENU) == 0, (cls.__name__, hex(style2))
        assert (ex_style2 & WS_EX_TOPMOST) != 0, (cls.__name__, hex(ex_style2))
        gw_owner2 = int(user32.GetWindow(ctypes.c_void_p(child_hwnd2), GW_OWNER))
        assert gw_owner2 == owner_hwnd, (cls.__name__, gw_owner2, owner_hwnd)

        child.close()
        child.deleteLater()
        app.processEvents()

    owner.close()
    owner.deleteLater()
    app.processEvents()

print("REAL_WIN_HWND_OK", "win11=" + str(is_win11))
"""
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "windows"
        existing_py_path = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{REPO_ROOT}{os.pathsep}{existing_py_path}" if existing_py_path else str(REPO_ROOT)
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("REAL_WIN_HWND_OK", proc.stdout, proc.stdout + proc.stderr)

    @unittest.skipUnless(
        sys.platform == "win32" and sys.getwindowsversion().build >= 22000,
        "Windows 11-only Hybrid HWND style regression",
    )
    def test_real_windows_qpa_hybrid_final_hwnd_and_hwnd_rebuild(self):
        script = r"""
import ctypes
from PySide6.QtCore import Qt, qVersion
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

app = QApplication([])
assert app.platformName().lower() == "windows", app.platformName()

from fluentkit import FluentIcon
from fluentkit.hybrid import FluentHybridWindow

user32 = ctypes.windll.user32
GWL_STYLE = -16
WS_CHILD = 0x40000000
WS_SYSMENU = 0x00080000
WS_CAPTION = 0x00C00000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
ANIMATION_BITS = WS_CAPTION | WS_MINIMIZEBOX | WS_MAXIMIZEBOX
use_no_titlebar_hint = hasattr(Qt, "NoTitleBarBackgroundHint") and tuple(
    int(x) for x in qVersion().split(".")[:2]
) >= (6, 10)


def effective_hwnd(win):
    hwnd = int(win.winId())
    assert hwnd != 0, hwnd
    assert bool(user32.IsWindow(ctypes.c_void_p(hwnd))), ("invalid hwnd", hwnd)
    style = user32.GetWindowLongW(ctypes.c_void_p(hwnd), GWL_STYLE) & 0xFFFFFFFF
    assert style != 0, hex(style)
    assert (style & WS_CHILD) == 0, hex(style)
    assert (style & WS_SYSMENU) == 0, hex(style)
    assert (style & ANIMATION_BITS) == ANIMATION_BITS, hex(style)
    return hwnd, style


hw = FluentHybridWindow()
hw.setAttribute(Qt.WA_DontShowOnScreen, True)
page = QWidget()
QVBoxLayout(page).addWidget(QWidget(page))
hw.addSubInterface(page, FluentIcon.HOME, "Home")
hw.resize(900, 580)
hw.show()
app.processEvents()
h1, s1 = effective_hwnd(hw)
flags = hw.windowFlags()
assert bool(flags & Qt.Window), flags
if use_no_titlebar_hint:
    assert not bool(flags & Qt.FramelessWindowHint), flags
    assert bool(flags & Qt.NoTitleBarBackgroundHint), flags
else:
    assert bool(flags & Qt.FramelessWindowHint), flags

# Force an HWND rebuild after construction (QQuickWidget path equivalent) and verify
# the new effective HWND is re-styled.
hw.destroy()
app.processEvents()
hw.show()
app.processEvents()
h2, s2 = effective_hwnd(hw)
assert h2 != h1, ("expected rebuilt hwnd", h1, h2)

# Simulate a post-hide style reset restoring WS_SYSMENU; Show must clear it again.
hw.hide()
app.processEvents()
cur = user32.GetWindowLongW(ctypes.c_void_p(h2), GWL_STYLE) & 0xFFFFFFFF
user32.SetWindowLongW(ctypes.c_void_p(h2), GWL_STYLE, cur | WS_SYSMENU)
assert (user32.GetWindowLongW(ctypes.c_void_p(h2), GWL_STYLE) & WS_SYSMENU) != 0
hw.show()
app.processEvents()
h3, s3 = effective_hwnd(hw)

# Repeated updateFrameless/show cycles stay idempotent and retain flags/animation.
for _ in range(2):
    hw.updateFrameless()
    hw.show()
    app.processEvents()
    effective_hwnd(hw)
assert hw.isWindow()
assert bool(hw.windowFlags() & Qt.Window)
if use_no_titlebar_hint:
    assert bool(hw.windowFlags() & Qt.NoTitleBarBackgroundHint)
    assert not bool(hw.windowFlags() & Qt.FramelessWindowHint)

hw.close()
app.processEvents()
print("REAL_WIN_HYBRID_HWND_OK")
"""
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "windows"
        existing_py_path = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{REPO_ROOT}{os.pathsep}{existing_py_path}" if existing_py_path else str(REPO_ROOT)
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("REAL_WIN_HYBRID_HWND_OK", proc.stdout, proc.stdout + proc.stderr)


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

    def test_filled_menu_overlay_fallback_opaque_rounded_and_matches_standard(self):
        for theme in (Theme.LIGHT, Theme.DARK):
            for material in (MaterialMode.SOLID, MaterialMode.MICA):
                with self.subTest(theme=theme.value, material=material.value):
                    setTheme(theme)
                    std = FluentWindow()
                    filled = FilledFluentWindow()
                    try:
                        for w in (std, filled):
                            w.setMaterialMode(material)
                            if material == MaterialMode.MICA:
                                # Exercise the opaque fallback on every QPA platform.
                                w.setProperty("fluentEffectsAllowed", False)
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

                        # Interior and x=48 seam area must be strictly opaque and uniform (DPR-aware)
                        c_seam = _sample_logical(filled_img, 48, 200)
                        c_inner = _sample_logical(filled_img, 180, 200)
                        c_std = _sample_logical(std_img, 180, 200)
                        c_top_border = _sample_logical(filled_img, 180, 0)
                        c_right_edge = _sample_logical(filled_img, filled_panel.width() - 1, 20)
                        self.assertEqual(c_seam.alpha(), 255)
                        self.assertEqual(c_inner.alpha(), 255)
                        self.assertEqual(c_seam, c_inner)
                        self.assertEqual(c_inner, c_std)
                        self.assertGreater(c_top_border.alpha(), 0)
                        self.assertGreater(c_right_edge.alpha(), 0)

                        # Top-right outer corner must be a genuine transparent rounded cutout, not border
                        corner_phys = filled_img.pixelColor(filled_img.width() - 1, 0)
                        corner_cutout = _sample_logical(filled_img, filled_panel.width() - 1, 1)
                        self.assertEqual(corner_phys.alpha(), 0)
                        self.assertEqual(corner_cutout.alpha(), 0)
                        self.assertNotEqual(corner_phys, c_top_border)
                        self.assertNotEqual(corner_phys, c_inner)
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
        _flush()  # Let Windows QPA settle initial native geometry before resizing while hidden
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
        _flush()  # Let Windows QPA settle initial native geometry before resizing while hidden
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

    def test_standalone_navigation_panel_in_card_widget_layout_and_menu_restore(self):
        """Regression #2: NavigationPanel in CardWidget+QHBoxLayout+sibling must not fix parent size."""
        win = QWidget()
        win.resize(1300, 600)
        outer = QHBoxLayout(win)
        box = CardWidget(win)
        box.setMinimumHeight(240)
        bl = QHBoxLayout(box)
        bl.setContentsMargins(8, 8, 8, 8)
        panel = NavigationPanel(box)
        panel.setExpandWidth(200)
        panel.setMenuButtonVisible(True)
        status = CaptionLabel("当前面板项：面板项 A", box)
        panel.addItem("np_home", FIF.HOME, "面板项 A")
        panel.addItem("np_data", FIF.VIEW, "面板项 B")
        panel.setCurrentItem("np_home")
        bl.addWidget(panel)
        bl.addWidget(status, 1, Qt.AlignCenter)
        outer.addWidget(box)
        win.show()
        _flush()

        orig_min_w = box.minimumWidth()
        orig_max_w = box.maximumWidth()
        self.assertGreater(box.width(), 600)

        # Expand in wide window -> side-by-side EXPAND without locking box width or invading status
        panel.expand(useAni=False)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(panel.width(), 200)
        self.assertEqual(box.minimumWidth(), orig_min_w)
        self.assertEqual(box.maximumWidth(), orig_max_w)
        self.assertGreater(box.width(), 600)
        self.assertGreaterEqual(status.geometry().left(), panel.geometry().right())

        # Manual setExpandWidth while expanded updates panel only, never box
        panel.setExpandWidth(260)
        _flush()
        self.assertEqual(panel.width(), 260)
        self.assertEqual(box.minimumWidth(), orig_min_w)
        self.assertEqual(box.maximumWidth(), orig_max_w)
        self.assertGreater(box.width(), 600)
        self.assertGreaterEqual(status.geometry().left(), panel.geometry().right())

        # Auto expand width + adding a wider item never locks box width or overlaps sibling
        panel.setAutoExpandWidthEnabled(True)
        panel.addItem("np_wide", FIF.SETTING, "Standalone Panel Long Navigation Entry")
        _flush()
        self.assertEqual(panel.width(), panel.effectiveExpandWidth())
        self.assertEqual(box.minimumWidth(), orig_min_w)
        self.assertEqual(box.maximumWidth(), orig_max_w)
        self.assertGreaterEqual(status.geometry().left(), panel.geometry().right())

        # Collapse -> panel returns to 48, box remains unconstrained
        panel.collapse()
        _wait_ani(panel)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(panel.width(), 48)
        self.assertEqual(box.minimumWidth(), orig_min_w)
        self.assertEqual(box.maximumWidth(), orig_max_w)
        self.assertGreater(box.width(), 600)
        self.assertGreaterEqual(status.geometry().left(), panel.geometry().right())

        # Narrow window -> MENU overlay -> collapse restores panel into original layout slot
        panel.setExpandWidth(200)
        win.resize(700, 500)
        _flush()
        panel.expand(useAni=False)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertIs(panel.parent(), win)

        panel.collapse()
        _wait_ani(panel)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertIs(panel.parent(), box)
        self.assertEqual(bl.indexOf(panel), 0)
        self.assertEqual(bl.indexOf(status), 1)
        self.assertEqual(box.minimumWidth(), orig_min_w)
        self.assertEqual(box.maximumWidth(), orig_max_w)
        self.assertGreaterEqual(status.geometry().left(), panel.geometry().right())

        # Narrow window -> MENU overlay -> widen -> EXPAND restores panel into original layout slot
        panel.expand(useAni=False)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertIs(panel.parent(), win)

        win.resize(1300, 600)
        _flush()
        panel.expand(useAni=False)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertIs(panel.parent(), box)
        self.assertEqual(bl.indexOf(panel), 0)
        self.assertEqual(bl.indexOf(status), 1)
        self.assertEqual(panel.width(), 200)
        self.assertEqual(box.minimumWidth(), orig_min_w)
        self.assertEqual(box.maximumWidth(), orig_max_w)
        self.assertGreaterEqual(status.geometry().left(), panel.geometry().right())

        win.deleteLater()
        _flush()

    def test_standalone_navigation_panel_nested_layout_menu_restore(self):
        """Regression #2 (nested layout): QVBoxLayout(box) -> QHBoxLayout row restores panel to row index 0 after MENU."""
        win = QWidget()
        win.resize(700, 500)
        outer = QVBoxLayout(win)
        box = CardWidget(win)
        box.setMinimumHeight(240)
        vbox = QVBoxLayout(box)
        row = QHBoxLayout()
        vbox.addLayout(row)

        panel = NavigationPanel(box)
        panel.setExpandWidth(200)
        panel.addItem("np_n_home", FIF.HOME, "首页")
        panel.addItem("np_n_set", FIF.SETTING, "设置")
        label = CaptionLabel("兄弟内容区", box)
        row.addWidget(panel)
        row.addWidget(label, 1)
        outer.addWidget(box)
        win.show()
        _flush()

        orig_min_w = box.minimumWidth()
        orig_max_w = box.maximumWidth()
        self.assertEqual(row.indexOf(panel), 0)
        self.assertEqual(row.indexOf(label), 1)

        # Narrow window -> MENU overlay -> collapse must restore panel into nested row at index 0
        panel.expand(useAni=False)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertIs(panel.parent(), win)

        panel.collapse()
        _wait_ani(panel)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertIs(panel.parent(), box)
        self.assertEqual(row.indexOf(panel), 0)
        self.assertEqual(row.indexOf(label), 1)
        self.assertEqual(panel.width(), 48)
        self.assertEqual(box.minimumWidth(), orig_min_w)
        self.assertEqual(box.maximumWidth(), orig_max_w)
        self.assertGreaterEqual(label.geometry().left(), panel.geometry().right())

        # Narrow window -> MENU overlay -> widen -> EXPAND must also restore panel into nested row at index 0
        panel.expand(useAni=False)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertIs(panel.parent(), win)

        win.resize(1300, 600)
        _flush()
        panel.expand(useAni=False)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertIs(panel.parent(), box)
        self.assertEqual(row.indexOf(panel), 0)
        self.assertEqual(row.indexOf(label), 1)
        self.assertEqual(panel.width(), 200)
        self.assertEqual(box.minimumWidth(), orig_min_w)
        self.assertEqual(box.maximumWidth(), orig_max_w)
        self.assertGreaterEqual(label.geometry().left(), panel.geometry().right())

        win.deleteLater()
        _flush()

    def test_auto_resize_respects_non_collapsible_and_minimal_mode(self):
        """Regression #3: _checkAutoResize must respect setCollapsible(False) and never auto-open MENU in minimal mode."""
        win = FluentWindow(autoResizeNavigation=True)
        _make_pages(win, ["概览", "设置"])
        win.navigationInterface.setCollapsible(False)
        win.resize(1300, 700)
        win.show()
        _wait_ani(win.navigationInterface.panel)
        self.assertEqual(win.navigationInterface.panel.displayMode, NavigationDisplayMode.EXPAND)

        # 1300 -> 700 with autoResizeNavigation=True and collapsible=False must stay EXPAND
        win.resize(700, 700)
        _wait_ani(win.navigationInterface.panel)
        _flush(30)
        self.assertEqual(win.navigationInterface.panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.navigationInterface.width(), win.navigationInterface.effectiveExpandWidth())
        win.deleteLater()

        # Minimal mode with autoResizeEnabled must NOT auto-open MENU overlay on widening
        host = QWidget()
        host.resize(700, 600)
        minimal_panel = NavigationPanel(host, isMinimalEnabled=True)
        minimal_panel.addItem("m_home", FIF.HOME, "首页")
        minimal_panel.setAutoResizeEnabled(True)
        host.show()
        _flush(30)
        self.assertEqual(minimal_panel.displayMode, NavigationDisplayMode.MINIMAL)

        host.resize(1300, 700)
        _wait_ani(minimal_panel)
        _flush(30)
        self.assertEqual(minimal_panel.displayMode, NavigationDisplayMode.MINIMAL)
        self.assertIsNot(minimal_panel.displayMode, NavigationDisplayMode.MENU)

        host.resize(1500, 700)
        _wait_ani(minimal_panel)
        _flush(30)
        self.assertEqual(minimal_panel.displayMode, NavigationDisplayMode.MINIMAL)

        host.deleteLater()
        _flush()

    def test_mid_animation_width_change_syncs_expand_menu_and_reverse_interrupt(self):
        """Regression #4: width changes during 150ms expand animation stay synced across EXPAND, MENU, and reverse interrupts."""
        win = FluentWindow(autoExpandWidth=True)
        _make_pages(win, ["概览", "设置"])
        win.resize(1300, 700)
        win.show()
        _flush()
        panel = win.navigationInterface.panel
        short_w = win.navigationInterface.effectiveExpandWidth()

        # 4a: Add a long item mid-expand animation in EXPAND mode
        panel.expand(useAni=True)
        QTest.qWait(30)
        self.assertEqual(panel.expandAni.state(), panel.expandAni.State.Running)
        long_pg = QLabel("LongMidAni")
        long_pg.setObjectName("long_mid_ani")
        win.addSubInterface(long_pg, FIF.SETTING, "Extraordinarily Wide Mid-Animation Item")
        target_w = win.navigationInterface.effectiveExpandWidth()
        self.assertGreater(target_w, short_w)
        _wait_ani(panel)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(panel.width(), target_w)
        self.assertEqual(win.navigationInterface.width(), target_w)
        for item_obj in panel.items.values():
            self.assertEqual(item_obj.widget.width(), target_w - 10)

        # 4b: Manual setExpandWidth mid-expand animation in EXPAND mode
        panel.collapse()
        _wait_ani(panel)
        panel.expand(useAni=True)
        QTest.qWait(30)
        self.assertEqual(panel.expandAni.state(), panel.expandAni.State.Running)
        win.navigationInterface.setExpandWidth(290)
        _wait_ani(panel)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.navigationInterface.effectiveExpandWidth(), 290)
        self.assertEqual(panel.width(), 290)
        self.assertEqual(win.navigationInterface.width(), 290)
        for item_obj in panel.items.values():
            self.assertEqual(item_obj.widget.width(), 280)

        # 4c: Mid-expand animation width update in MENU mode
        panel.collapse()
        _wait_ani(panel)
        win.navigationInterface.setAutoExpandWidthEnabled(True)
        win.resize(840, 530)
        _flush()
        panel.expand(useAni=True)
        QTest.qWait(30)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertEqual(panel.expandAni.state(), panel.expandAni.State.Running)
        win.navigationInterface.setExpandWidth(280)
        _wait_ani(panel)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertEqual(win.navigationInterface.effectiveExpandWidth(), 280)
        self.assertEqual(panel.width(), 280)
        self.assertEqual(win.navigationInterface.width(), 48)
        for item_obj in panel.items.values():
            self.assertEqual(item_obj.widget.width(), 270)

        # 4d: Reverse interrupt after mid-animation width update
        panel.collapse()
        _wait_ani(panel)
        win.resize(1300, 700)
        _flush()
        panel.expand(useAni=True)
        QTest.qWait(25)
        win.navigationInterface.setExpandWidth(310)
        QTest.qWait(25)
        panel.collapse()
        _wait_ani(panel)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(panel.width(), 48)
        self.assertEqual(win.navigationInterface.width(), 48)
        for item_obj in panel.items.values():
            self.assertEqual(item_obj.widget.width(), 40)

        win.deleteLater()
        _flush()

    def test_remove_two_longest_items_consistent_before_and_after_delete_later(self):
        """Regression #5: deleting two longest items consecutively must exclude both before deleteLater runs."""
        win = FluentWindow(autoExpandWidth=True)
        _make_pages(win, ["概览", "Medium Label"], prefix="rem")
        base_w = win.navigationInterface.effectiveExpandWidth()

        long1 = QLabel("L1")
        long1.setObjectName("rem_long_1")
        win.addSubInterface(long1, FIF.SETTING, "Extraordinarily Long Navigation Entry One")
        w_with_l1 = win.navigationInterface.effectiveExpandWidth()
        self.assertGreater(w_with_l1, base_w)

        long2 = QLabel("L2")
        long2.setObjectName("rem_long_2")
        win.addSubInterface(long2, FIF.INFO, "Extraordinarily Long Navigation Entry Two Longer")
        w_with_l2 = win.navigationInterface.effectiveExpandWidth()
        self.assertGreaterEqual(w_with_l2, w_with_l1)

        # Consecutively delete the two longest items WITHOUT flushing DeferredDelete
        win.navigationInterface.removeWidget("rem_long_2")
        w_after_first = win.navigationInterface.effectiveExpandWidth()
        self.assertEqual(w_after_first, w_with_l1)

        win.navigationInterface.removeWidget("rem_long_1")
        w_before_delete_later = win.navigationInterface.effectiveExpandWidth()
        self.assertEqual(w_before_delete_later, base_w)

        # Flush DeferredDelete and confirm identical result
        _flush()
        w_after_delete_later = win.navigationInterface.effectiveExpandWidth()
        self.assertEqual(w_before_delete_later, w_after_delete_later)

        # Verify header and user card remain supported across removals
        win.navigationInterface.addItemHeader("Very Long Navigation Section Group Header Label For Width Verification")
        header_w = win.navigationInterface.effectiveExpandWidth()
        self.assertGreater(header_w, base_w)

        win.navigationInterface.addUserCard(
            "rem_card",
            avatar=FIF.PEOPLE,
            title="VeryLongUserCardDisplayNameExceedingHeader",
            subtitle="verylongusercardemailaddress@example.com",
        )
        card_w = win.navigationInterface.effectiveExpandWidth()
        self.assertGreaterEqual(card_w, header_w)

        win.navigationInterface.removeWidget("rem_card")
        w_card_removed_before = win.navigationInterface.effectiveExpandWidth()
        self.assertEqual(w_card_removed_before, header_w)
        _flush()
        self.assertEqual(win.navigationInterface.effectiveExpandWidth(), w_card_removed_before)

        win.deleteLater()
        _flush()

    def test_auto_expand_width_only_height_resize_keeps_side_by_side_expand(self):
        """Regression #6: autoExpandWidth=True only -> manual EXPAND at 840x530 must not collapse at 840x560."""
        win = FluentWindow(autoExpandWidth=True)
        self.assertFalse(win.navigationInterface.isAutoResizeEnabled())
        _make_pages(win, ["概览", "设置"])
        panel = win.navigationInterface.panel
        threshold = panel._expandModeThreshold()
        self.assertLess(threshold, 840)

        win.resize(840, 530)
        win.show()
        _flush(30)

        win.navigationInterface.expand(useAni=False)
        _flush()
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.navigationInterface.width(), panel.effectiveExpandWidth())

        # Height-only resize 840x530 -> 840x560 must stay EXPAND
        win.resize(840, 560)
        _wait_ani(panel)
        _flush(30)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.navigationInterface.width(), panel.effectiveExpandWidth())

        # Shrinking width below actual threshold collapses cleanly
        win.resize(threshold - 20, 560)
        _wait_ani(panel)
        _flush(30)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        # Default and custom hysteresis preserved when autoResizeNavigation is enabled
        c_def, e_def = win.navigationInterface.getAutoResizeRange()
        self.assertEqual(e_def, threshold)
        self.assertEqual(e_def - c_def, NavigationPanel.AUTO_RESIZE_DEFAULT_HYSTERESIS)

        win.navigationInterface.setAutoResizeRange(500, 950)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (500, 950))

        win.deleteLater()
        _flush()

    def test_dynamic_set_text_font_updates_cached_width_and_drag_reuses_cache(self):
        """Cached auto expand width updates on setText/font changes (both FluentWindow and FilledFluentWindow) and avoids re-measuring during resize drag."""
        for cls in (FluentWindow, FilledFluentWindow):
            with self.subTest(window=cls.__name__):
                win = cls(autoExpandWidth=True, autoResizeNavigation=True)
                # ASCII labels keep font-metric growth measurable on CI hosts without CJK fonts.
                pages = _make_pages(win, ["Home", "Settings"], prefix=f"dyn_{cls.__name__}")
                win.resize(1300, 700)
                win.show()
                _wait_ani(win.navigationInterface.panel)
                panel = win.navigationInterface.panel

                key = pages[0].objectName()
                first_item = panel.widget(key)
                short_w = win.navigationInterface.effectiveExpandWidth()

                # Dynamic setText updates effectiveExpandWidth immediately and syncs expanded panel after coalesced tick
                first_item.setText("M" * 30)
                grown_w = win.navigationInterface.effectiveExpandWidth()
                self.assertGreater(grown_w, short_w)
                _flush(20)
                self.assertEqual(panel.width(), grown_w)
                self.assertEqual(win.navigationInterface.width(), grown_w)

                # Shrinking text back updates cache and panel width
                first_item.setText("Home")
                shrunk_w = win.navigationInterface.effectiveExpandWidth()
                self.assertEqual(shrunk_w, short_w)
                _flush(20)
                self.assertEqual(panel.width(), short_w)
                self.assertEqual(win.navigationInterface.width(), short_w)

                # Font change on inner itemWidget invalidates cache and updates width
                big_font = QFont(first_item.itemWidget.font())
                big_font.setPointSize(max(24, big_font.pointSize() + 12))
                first_item.itemWidget.setFont(big_font)
                font_w = win.navigationInterface.effectiveExpandWidth()
                self.assertGreater(font_w, short_w)
                _flush(20)
                self.assertEqual(panel.width(), font_w)

                # Steady dragging must reuse cached width without measuring widgets
                measure_calls = 0
                orig_measure = panel._measureWidgetWidth

                def _spy_measure(w):
                    nonlocal measure_calls
                    measure_calls += 1
                    return orig_measure(w)

                panel._measureWidgetWidth = _spy_measure
                try:
                    for k in range(50):
                        w = 1200 + (k % 60)
                        ev = QResizeEvent(QSize(w, 700), QSize(w - 1, 700))
                        panel.eventFilter(win, ev)
                    self.assertEqual(measure_calls, 0, "Steady resize drag unexpectedly re-measured widgets")
                finally:
                    panel._measureWidgetWidth = orig_measure

                win.deleteLater()
                _flush()


class TestF3AutoDetectContentMinimumWidth(unittest.TestCase):
    def tearDown(self):
        setTheme(Theme.LIGHT)
        _flush()

    def test_default_disabled_and_constructor_flags_on_four_variants(self):
        """Default is off (zero content-detection calls); constructor flag works on all 4 sidebar variants."""
        for cls in (FluentWindow, SplitFluentWindow, FilledFluentWindow, FilledSplitFluentWindow):
            with self.subTest(window=cls.__name__):
                default_win = cls(autoResizeNavigation=True, autoExpandWidth=True)
                _make_pages(default_win, ["概览", "设置"], prefix=f"f3_def_{cls.__name__}")
                default_win.stackedWidget.setMinimumWidth(750)
                self.assertFalse(default_win.navigationInterface.isAutoDetectContentMinimumWidthEnabled())
                self.assertEqual(default_win.navigationInterface.effectiveExpandWidth(), 120)
                self.assertEqual(default_win.navigationInterface.getAutoResizeRange(), (606, 806))

                # With default disabled, steady drag never calls _contentMinimumWidth
                default_win.resize(1250, 700)
                default_win.show()
                _wait_ani(default_win.navigationInterface.panel)
                panel_def = default_win.navigationInterface.panel
                detect_calls = 0
                orig_detect = panel_def._contentMinimumWidth

                def _spy_detect():
                    nonlocal detect_calls
                    detect_calls += 1
                    return orig_detect()

                panel_def._contentMinimumWidth = _spy_detect
                try:
                    for k in range(20):
                        w = 1150 + k
                        panel_def.eventFilter(default_win, QResizeEvent(QSize(w, 700), QSize(w - 1, 700)))
                    self.assertEqual(detect_calls, 0)
                finally:
                    panel_def._contentMinimumWidth = orig_detect
                default_win.deleteLater()

                # Enabled via constructor on all 4 variants
                win = cls(
                    autoResizeNavigation=True,
                    autoExpandWidth=True,
                    autoDetectContentMinimumWidth=True,
                )
                _make_pages(win, ["概览", "设置"], prefix=f"f3_on_{cls.__name__}")
                win.stackedWidget.setMinimumWidth(750)
                self.assertTrue(win.navigationInterface.isAutoDetectContentMinimumWidthEnabled())
                self.assertTrue(win.navigationInterface.isAutoResizeEnabled())
                self.assertTrue(win.navigationInterface.isAutoExpandWidthEnabled())
                self.assertEqual(win.navigationInterface.effectiveExpandWidth(), 120)
                self.assertEqual(win.navigationInterface.getAutoResizeRange(), (871, 1071))

                # Auto-detect alone does NOT enable auto-resize
                detect_only = cls(autoExpandWidth=True, autoDetectContentMinimumWidth=True)
                _make_pages(detect_only, ["概览", "设置"], prefix=f"f3_only_{cls.__name__}")
                detect_only.stackedWidget.setMinimumWidth(750)
                self.assertTrue(detect_only.navigationInterface.isAutoDetectContentMinimumWidthEnabled())
                self.assertFalse(detect_only.navigationInterface.isAutoResizeEnabled())
                detect_only.resize(1300, 700)
                detect_only.show()
                _flush(40)
                self.assertEqual(detect_only.navigationInterface.panel.displayMode, NavigationDisplayMode.COMPACT)

                win.deleteLater()
                detect_only.deleteLater()
                _flush()

    def test_baseline_short_nav_120_content_750_drag_boundaries(self):
        """W=120, C=750 -> default range (871, 1071); 1250->870 collapses & shrinks to 798; 1070 stays, 1071 expands."""
        for cls in (FluentWindow, SplitFluentWindow, FilledFluentWindow, FilledSplitFluentWindow):
            with self.subTest(window=cls.__name__):
                win = cls(
                    autoResizeNavigation=True,
                    autoExpandWidth=True,
                    autoDetectContentMinimumWidth=True,
                )
                _make_pages(win, ["概览", "设置"], prefix=f"f3_base_{cls.__name__}")
                win.stackedWidget.setMinimumWidth(750)
                panel = win.navigationInterface.panel

                self.assertEqual(win.navigationInterface.effectiveExpandWidth(), 120)
                self.assertEqual(win.navigationInterface.getAutoResizeRange(), (871, 1071))

                win.resize(1250, 700)
                win.show()
                _wait_ani(panel)
                _flush(20)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
                self.assertEqual(win.navigationInterface.width(), 120)

                # 871 stays EXPAND (strict < 871 to collapse)
                win.resize(871, 700)
                _wait_ani(panel)
                _flush(20)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

                # 870 collapses -> COMPACT, allowing window to continue shrinking to 798 (48 + 750)
                win.resize(870, 700)
                _wait_ani(panel)
                _flush(20)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
                self.assertEqual(win.navigationInterface.width(), 48)

                win.resize(798, 700)
                _flush(20)
                self.assertEqual(win.width(), 798)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

                # 1070 stays COMPACT
                win.resize(1070, 700)
                _wait_ani(panel)
                _flush(20)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

                # 1071 expands back to EXPAND
                win.resize(1071, 700)
                _wait_ani(panel)
                _flush(20)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
                self.assertEqual(win.navigationInterface.width(), 120)

                win.deleteLater()
                _flush()

    def test_layout_overhead_hidden_page_child_layout_and_fallbacks(self):
        """Covers outer/inner margins, spacing, extra sibling (C=889), hidden page minWidth (801),
        child layout minimumSizeHint, window setMinimumWidth non-accumulation, and no-layout/vertical fallbacks."""
        # 1. Extra layout overhead: outer margins 13+17, spacing 7*2, inner margins 6+9, sibling 80, stacked 750 -> C=889
        win = FluentWindow(
            autoResizeNavigation=True,
            autoExpandWidth=True,
            autoDetectContentMinimumWidth=True,
        )
        _make_pages(win, ["概览", "设置"], prefix="f3_ovh")
        win.stackedWidget.setMinimumWidth(750)
        win.hBoxLayout.setContentsMargins(13, 0, 17, 0)
        win.hBoxLayout.setSpacing(7)
        win.widgetLayout.setContentsMargins(6, 48, 9, 0)
        sibling = QWidget(win)
        sibling.setFixedWidth(80)
        win.hBoxLayout.addWidget(sibling)

        panel = win.navigationInterface.panel
        self.assertEqual(panel._contentMinimumWidth(), 889)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1010, 1210))

        # Top-level window.setMinimumWidth must NOT corrupt C
        win.setMinimumWidth(1150)
        self.assertEqual(panel._contentMinimumWidth(), 889)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1010, 1210))
        win.setMinimumWidth(0)

        win.resize(1300, 700)
        win.show()
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(panel._contentMinimumWidth(), 889)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1010, 1210))

        # During collapse animation C stays constant (889)
        win.resize(1009, 700)
        QTest.qWait(25)
        self.assertEqual(panel._contentMinimumWidth(), 889)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(panel._contentMinimumWidth(), 889)
        win.deleteLater()
        _flush()

        # 2. Hidden page minWidth (800 -> stackedWidget 801) & child layout minimumSizeHint
        win2 = FluentWindow(
            autoResizeNavigation=True,
            autoExpandWidth=True,
            autoDetectContentMinimumWidth=True,
        )
        p1 = QLabel("Short")
        p1.setObjectName("f3_hid_p1")
        win2.addSubInterface(p1, FIF.HOME, "概览")

        p_hidden = QWidget()
        p_hidden.setObjectName("f3_hid_p2")
        p_hidden.setMinimumWidth(800)
        win2.addSubInterface(p_hidden, FIF.SETTING, "设置")
        self.assertIs(win2.stackedWidget.currentWidget(), p1)
        self.assertEqual(win2.navigationInterface.panel._contentMinimumWidth(), 801)
        self.assertEqual(win2.navigationInterface.getAutoResizeRange(), (922, 1122))

        # Page driven by inner layout minimumSizeHint (760 + 10 + 10 = 780, plus stackedWidget 1px border = 781)
        win2.removeInterface(p_hidden, isDelete=True)
        p_lay = QWidget()
        p_lay.setObjectName("f3_hid_p3")
        lay = QHBoxLayout(p_lay)
        lay.setContentsMargins(10, 0, 10, 0)
        inner = QWidget(p_lay)
        inner.setMinimumWidth(760)
        lay.addWidget(inner)
        win2.addSubInterface(p_lay, FIF.INFO, "布局")
        self.assertEqual(win2.navigationInterface.panel._contentMinimumWidth(), 781)
        self.assertEqual(win2.navigationInterface.getAutoResizeRange(), (902, 1102))
        win2.deleteLater()
        _flush()

        # 3. Safe fallbacks: no layout on host, vertical-only layout, and standalone panel in CardWidget (incl. MENU)
        no_lay_host = QWidget()
        no_lay_host.resize(900, 500)
        p_nolay = NavigationPanel(no_lay_host)
        p_nolay.setAutoExpandWidthEnabled(True)
        p_nolay.addItem("nl_a", FIF.HOME, "概览")
        p_nolay.setAutoDetectContentMinimumWidthEnabled(True)
        self.assertIsNone(p_nolay._contentMinimumWidth())
        self.assertEqual(p_nolay.getAutoResizeRange(), (606, 806))
        no_lay_host.deleteLater()

        v_host = QWidget()
        v_lay = QVBoxLayout(v_host)
        p_vert = NavigationPanel(v_host)
        p_vert.setAutoExpandWidthEnabled(True)
        p_vert.addItem("vt_a", FIF.HOME, "概览")
        wide_below = QWidget(v_host)
        wide_below.setMinimumWidth(800)
        v_lay.addWidget(p_vert)
        v_lay.addWidget(wide_below)
        p_vert.setAutoDetectContentMinimumWidthEnabled(True)
        self.assertIsNone(p_vert._contentMinimumWidth())
        self.assertEqual(p_vert.getAutoResizeRange(), (606, 806))
        v_host.deleteLater()

        # Standalone panel in CardWidget horizontal layout (normal and MENU)
        card_host = QWidget()
        outer = QHBoxLayout(card_host)
        outer.setContentsMargins(10, 0, 12, 0)
        card = CardWidget(card_host)
        cl = QHBoxLayout(card)
        cl.setContentsMargins(5, 5, 7, 5)
        cl.setSpacing(9)
        pnl = NavigationPanel(card)
        pnl.setAutoExpandWidthEnabled(True)
        pnl.addItem("st_a", FIF.HOME, "概览")
        pnl.setAutoDetectContentMinimumWidthEnabled(True)
        sib = QWidget(card)
        sib.setMinimumWidth(600)
        cl.addWidget(pnl)
        cl.addWidget(sib)
        outer.addWidget(card)
        card_host.resize(750, 500)
        card_host.show()
        _flush(30)
        # C = 600 + 5 + 7 + 9 + 10 + 12 = 643
        self.assertEqual(pnl._contentMinimumWidth(), 643)
        self.assertEqual(pnl.getAutoResizeRange(), (764, 964))
        # At 750 < 120 + 643 = 763, manual expand opens MENU and preserves C=643 while detached
        pnl.expand(useAni=False)
        _flush(20)
        self.assertEqual(pnl.displayMode, NavigationDisplayMode.MENU)
        self.assertEqual(card_host.width(), 750)
        self.assertEqual(pnl._contentMinimumWidth(), 643)
        card_host.deleteLater()
        _flush()

    def test_dynamic_page_and_min_width_changes_refresh_without_drag(self):
        """Adding/removing/switching pages and mutating min widths refresh auto-resize without another drag."""
        win = FluentWindow(
            autoResizeNavigation=True,
            autoExpandWidth=True,
            autoDetectContentMinimumWidth=True,
        )
        p1 = QLabel("Base")
        p1.setObjectName("f3_dyn_p1")
        win.addSubInterface(p1, FIF.HOME, "概览")
        panel = win.navigationInterface.panel

        win.resize(900, 600)
        win.show()
        _wait_ani(panel)
        _flush(30)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (606, 806))

        # 1. Add a hidden page with minWidth=800 -> C=801, range=(922, 1122) -> collapses without drag
        p_wide = QWidget()
        p_wide.setObjectName("f3_dyn_wide")
        p_wide.setMinimumWidth(800)
        win.addSubInterface(p_wide, FIF.SETTING, "宽页")
        _flush(40)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (922, 1122))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        # 2. Remove the wide page -> C drops back, range=(606, 806) -> expands without drag
        win.removeInterface(p_wide, isDelete=True)
        _flush(40)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (606, 806))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        # 3. Dynamic stackedWidget.setMinimumWidth increase & decrease without drag
        win.resize(950, 600)
        _wait_ani(panel)
        _flush(20)
        win.stackedWidget.setMinimumWidth(900)
        _flush(40)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1021, 1221))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        win.stackedWidget.setMinimumWidth(400)
        _flush(40)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (606, 806))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        # 4. Hidden page increases minWidth while hidden, then switchTo(page) refreshes without drag
        win.stackedWidget.setMinimumWidth(0)
        _flush(30)
        p_switch = QWidget()
        p_switch.setObjectName("f3_dyn_switch")
        win.addSubInterface(p_switch, FIF.INFO, "切换")
        _flush(30)
        win.resize(1000, 600)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        p_switch.setMinimumWidth(950)
        win.switchTo(p_switch)
        _flush(40)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1072, 1272))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        win.deleteLater()
        _flush()

    def test_nav_rename_auto_and_manual_width_and_runtime_toggle(self):
        """Nav rename/auto-width, manual setExpandWidth, and runtime toggle refresh without next drag."""
        win = FluentWindow(
            autoResizeNavigation=True,
            autoExpandWidth=True,
            autoDetectContentMinimumWidth=True,
        )
        pages = _make_pages(win, ["概览", "设置"], prefix="f3_navw")
        win.stackedWidget.setMinimumWidth(750)
        panel = win.navigationInterface.panel
        item0 = panel.widget(pages[0].objectName())

        # Start at 1200 -> EXPAND, then resize to 950 (still EXPAND within 871..1071)
        win.resize(1200, 600)
        win.show()
        _wait_ani(panel)
        win.resize(950, 600)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.width(), 950)

        # 1. Auto-width rename grows W so W + 750 + 1 > 950 -> collapses immediately without stretching window
        item0.setText("Extraordinarily Long Navigation Label Name")
        _flush(40)
        _wait_ani(panel)
        _flush(20)
        wide_w = win.navigationInterface.effectiveExpandWidth()
        self.assertGreater(wide_w, 200)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (wide_w + 751, wide_w + 951))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(win.width(), 950)

        # 2. At width 1100 (< wide_w + 951), shrinking name back to short expands immediately without drag
        win.resize(1100, 600)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        item0.setText("概览")
        _flush(40)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.effectiveExpandWidth(), 120)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (871, 1071))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        # 3. Manual setExpandWidth(260) at width 950 -> collapses without stretching; setExpandWidth(120) at 1100 -> expands
        win.resize(950, 600)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        win.navigationInterface.setExpandWidth(260)
        _wait_ani(panel)
        _flush(20)
        self.assertFalse(win.navigationInterface.isAutoExpandWidthEnabled())
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1011, 1211))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(win.width(), 950)

        win.resize(1100, 600)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        win.navigationInterface.setExpandWidth(120)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (871, 1071))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        # 4. Runtime toggle on/off at width 870 (auto-detect off -> range (606, 806) EXPAND; on -> (871, 1071) COMPACT)
        win.navigationInterface.setAutoDetectContentMinimumWidthEnabled(False)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (606, 806))
        win.resize(870, 600)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        win.navigationInterface.setAutoDetectContentMinimumWidthEnabled(True)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (871, 1071))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        win.navigationInterface.setAutoDetectContentMinimumWidthEnabled(False)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (606, 806))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        win.deleteLater()
        _flush()

    def test_custom_range_combination_and_restore_on_disable(self):
        """Custom setAutoResizeRange preserves user hysteresis when safe or shifted, and restores when disabled."""
        win = FluentWindow(
            autoResizeNavigation=True,
            autoExpandWidth=True,
            autoDetectContentMinimumWidth=True,
        )
        _make_pages(win, ["概览", "设置"], prefix="f3_cust")
        win.stackedWidget.setMinimumWidth(750)  # W=120, C=750 -> floor=871, side-by-side=870

        # Case 1: user range already above floor -> keep exact user range & gap (100)
        win.navigationInterface.setAutoResizeRange(900, 1000)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (900, 1000))

        # Case 2: user collapse below floor -> lift collapse to 871, keep user gap (150)
        win.navigationInterface.setAutoResizeRange(600, 750)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (871, 1021))

        # Disabling content detection restores original custom range (constrained only by base threshold 806)
        win.navigationInterface.setAutoDetectContentMinimumWidthEnabled(False)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (600, 806))

        # Re-enabling reapplies floor cleanly
        win.navigationInterface.setAutoDetectContentMinimumWidthEnabled(True)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (871, 1021))

        # Case 3: user range with wide gap (600, 1400 -> gap 800) preserves 800 gap on lift, restores on disable
        win.navigationInterface.setAutoResizeRange(600, 1400)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (871, 1671))
        win.navigationInterface.setAutoDetectContentMinimumWidthEnabled(False)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (600, 1400))

        win.deleteLater()
        _flush()

    def test_manual_expand_menu_preserves_state_modes_and_drag_cache_performance(self):
        """Narrow manual expand enters MENU without stretching; LayoutRequest/manual state/non-collapsible/minimal/
        height-only/rapid reversal/cache reuse are all preserved."""
        win = FluentWindow(
            autoResizeNavigation=True,
            autoExpandWidth=True,
            autoDetectContentMinimumWidth=True,
        )
        pages = _make_pages(win, ["概览", "设置"], prefix="f3_pres")
        win.stackedWidget.setMinimumWidth(750)  # W=120, C=750 -> W+C=870, range=(871, 1071)
        panel = win.navigationInterface.panel

        # 1. Width < W + C (869 < 870) -> manual expand enters MENU and does NOT stretch window
        win.resize(869, 600)
        win.show()
        _flush(30)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        panel.expand(useAni=True)
        _wait_ani(panel)
        _flush(30)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertEqual(win.width(), 869)

        # Ordinary LayoutRequest and even growing C while MENU is open must NOT collapse MENU
        QCoreApplication.sendEvent(win, QEvent(QEvent.LayoutRequest))
        _flush(30)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        win.stackedWidget.setMinimumWidth(780)
        _flush(40)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        win.stackedWidget.setMinimumWidth(750)
        _flush(40)
        panel.collapse()
        _wait_ani(panel)

        # 2. Manual collapse in wide window (1250) survives LayoutRequest, height-only resize, and C shrink
        win.resize(1250, 600)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        panel.collapse()
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        # Ordinary LayoutRequest / label update must not undo manual collapse
        pages[0].setText("Updated Label Text")
        QCoreApplication.sendEvent(win, QEvent(QEvent.LayoutRequest))
        _flush(30)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        # Height-only resize must not undo manual collapse
        win.resize(1250, 680)
        _flush(30)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        # Shrinking C while already in wide zone (1250 >= old_expand 1071) must not undo manual collapse
        win.stackedWidget.setMinimumWidth(400)
        _flush(40)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        win.stackedWidget.setMinimumWidth(750)
        _flush(40)

        # 3. Rapid resize reversal settles cleanly at final width (use a real width change from 1250)
        win.resize(1280, 680)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        win.resize(840, 680)
        QTest.qWait(25)
        win.resize(1280, 680)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        win.resize(840, 680)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        win.resize(1280, 680)
        QTest.qWait(25)
        win.resize(840, 680)
        _wait_ani(panel)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        # 4. Steady drag with content detection enabled reuses cached width and avoids hidden box scan
        win.resize(1200, 680)
        _wait_ani(panel)
        _flush(20)
        measure_calls = 0
        hidden_scan_calls = 0
        orig_measure = panel._measureWidgetWidth
        orig_hidden_scan = panel._hiddenBoxNonNavWidth

        def _spy_measure(w):
            nonlocal measure_calls
            measure_calls += 1
            return orig_measure(w)

        def _spy_hidden_scan(layout, skip_idx=-1, count_skipped_slot=True):
            nonlocal hidden_scan_calls
            hidden_scan_calls += 1
            return orig_hidden_scan(layout, skip_idx=skip_idx, count_skipped_slot=count_skipped_slot)

        panel._measureWidgetWidth = _spy_measure
        panel._hiddenBoxNonNavWidth = _spy_hidden_scan
        try:
            for k in range(50):
                w = 1150 + (k % 50)
                panel.eventFilter(win, QResizeEvent(QSize(w, 680), QSize(w - 1, 680)))
            self.assertEqual(measure_calls, 0, "Steady drag unexpectedly re-measured navigation widgets")
            self.assertEqual(hidden_scan_calls, 0, "Steady drag on visible window unexpectedly ran hidden layout scan")
        finally:
            panel._measureWidgetWidth = orig_measure
            panel._hiddenBoxNonNavWidth = orig_hidden_scan

        # 5. Non-collapsible stays EXPAND even below W+C+1
        win.navigationInterface.setCollapsible(False)
        win.resize(870, 680)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        win.deleteLater()

        # 6. Minimal mode never auto-opens MENU even with content detection enabled
        m_host = QWidget()
        m_lay = QHBoxLayout(m_host)
        m_panel = NavigationPanel(m_host, isMinimalEnabled=True)
        m_panel.addItem("min_a", FIF.HOME, "概览")
        m_content = QWidget(m_host)
        m_content.setMinimumWidth(600)
        m_lay.addWidget(m_panel)
        m_lay.addWidget(m_content)
        m_panel.setAutoDetectContentMinimumWidthEnabled(True)
        m_panel.setAutoResizeEnabled(True)
        m_host.resize(1300, 600)
        m_host.show()
        _wait_ani(m_panel)
        _flush(30)
        self.assertEqual(m_panel.displayMode, NavigationDisplayMode.MINIMAL)
        m_content.setMinimumWidth(200)
        _flush(40)
        self.assertEqual(m_panel.displayMode, NavigationDisplayMode.MINIMAL)
        m_host.deleteLater()
        _flush()

    def test_exact_w_plus_c_manual_expand_uses_menu_and_never_traps_shrink(self):
        """Review #1: W=120, C=750 -> 1250->870 collapses; manual expand(False) at exact W+C (870)
        with autoResize+detect enters MENU so window can still shrink to 798; at 871 enters EXPAND and still shrinks."""
        win = FluentWindow(
            autoResizeNavigation=True,
            autoExpandWidth=True,
            autoDetectContentMinimumWidth=True,
        )
        _make_pages(win, ["概览", "设置"], prefix="f3_trap")
        win.stackedWidget.setMinimumWidth(750)
        panel = win.navigationInterface.panel

        win.resize(1250, 700)
        win.show()
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        # Collapse at 870 (== W + C)
        win.resize(870, 700)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(win.navigationInterface.width(), 48)

        # Manual expand(False) at exact W + C (870) must open MENU (not EXPAND) so window is NOT trapped at 870
        panel.expand(useAni=False)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
        self.assertEqual(win.navigationInterface.width(), 48)
        self.assertEqual(win.width(), 870)

        # Shrinking below 870 down to 798 must succeed cleanly
        win.resize(798, 700)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.width(), 798)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        # At 871 (W + C + 1), manual expand(False) enters side-by-side EXPAND, and dragging to 870 still collapses to 798
        win.resize(871, 700)
        _flush(20)
        panel.expand(useAni=False)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
        self.assertEqual(win.navigationInterface.width(), 120)

        win.resize(870, 700)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        win.resize(798, 700)
        _flush(20)
        self.assertEqual(win.width(), 798)

        win.deleteLater()
        _flush()

    def test_same_custom_range_set_expand_width_keeps_panel_and_items_synced(self):
        """Review #2 & #3: 960px window, C=450, W=120, custom range (1000, 1250), manual expand(False) then
        setExpandWidth(200) must sync panel width=200, nav width=200, and item width=190 (both detect off and on)."""
        for detect in (False, True):
            with self.subTest(autoDetect=detect):
                win = FluentWindow(
                    autoResizeNavigation=True,
                    autoExpandWidth=True,
                    autoDetectContentMinimumWidth=detect,
                )
                _make_pages(win, ["概览", "设置"], prefix=f"f3_sync_{detect}")
                win.stackedWidget.setMinimumWidth(450)
                win.navigationInterface.setAutoResizeRange(1000, 1250)
                panel = win.navigationInterface.panel

                win.resize(960, 600)
                win.show()
                _wait_ani(panel)
                _flush(20)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

                panel.expand(useAni=False)
                _flush(20)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
                self.assertEqual(panel.width(), 120)

                win.navigationInterface.setExpandWidth(200)
                _flush(20)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
                self.assertEqual(panel.width(), 200)
                self.assertEqual(win.navigationInterface.width(), 200)
                for item_obj in panel.items.values():
                    self.assertEqual(item_obj.widget.width(), 190)

                win.deleteLater()
                _flush()

    def test_default_off_preserves_legacy_hidden_auto_resize_and_dynamic_c_shrink_after_collapse(self):
        """Review #3 & #4: Default-off preserves legacy hidden setAutoResizeEnabled; dynamic C=350->910 at 1000px
        collapses cleanly so the window can immediately shrink to 958 (48 + 910)."""
        # Review #3: Default-off hidden setAutoResizeEnabled on wide unshown window preserves legacy behavior
        legacy = FluentWindow(autoExpandWidth=True)
        _make_pages(legacy, ["概览", "设置"], prefix="f3_legacy_hid")
        legacy.resize(1300, 700)
        self.assertFalse(legacy.isVisible())
        legacy.navigationInterface.setAutoResizeEnabled(True)
        _wait_ani(legacy.navigationInterface.panel)
        self.assertEqual(legacy.navigationInterface.panel.displayMode, NavigationDisplayMode.EXPAND)
        legacy.deleteLater()
        _flush()

        # Review #4: Dynamic C=350->910 at 1000px collapses cleanly and allows shrinking down to 958
        win = FluentWindow(
            autoResizeNavigation=True,
            autoExpandWidth=True,
            autoDetectContentMinimumWidth=True,
        )
        _make_pages(win, ["概览", "设置"], prefix="f3_c910")
        win.stackedWidget.setMinimumWidth(350)
        panel = win.navigationInterface.panel
        win.resize(1000, 600)
        win.show()
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)

        win.stackedWidget.setMinimumWidth(910)
        _flush(40)
        _wait_ani(panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1031, 1231))
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
        self.assertEqual(win.navigationInterface.width(), 48)

        win.resize(958, 600)
        _flush(20)
        self.assertEqual(win.width(), 958)
        self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

        win.deleteLater()
        _flush()

    def test_hidden_window_spacer_and_retain_size_when_hidden(self):
        """Hidden/unshown window accounts for addSpacing(125) without extra spacing and honors retainSizeWhenHidden."""
        win = FluentWindow(
            autoResizeNavigation=True,
            autoExpandWidth=True,
            autoDetectContentMinimumWidth=True,
        )
        _make_pages(win, ["概览", "设置"], prefix="f3_sp")
        win.stackedWidget.setMinimumWidth(750)
        win.hBoxLayout.setSpacing(7)
        win.hBoxLayout.addSpacing(125)
        # C = 750 + 7 (nav<->widgetLayout) + 125 (spacer, no extra spacing) = 882; W=120 -> (1003, 1203)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1003, 1203))

        # Check plain addSpacing(125) with default spacing=0 -> C = 875, range = (996, 1196)
        win.hBoxLayout.setSpacing(0)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (996, 1196))

        # Show and verify identical to Qt visible layout, then hide and verify still identical
        win.resize(1250, 600)
        win.show()
        _wait_ani(win.navigationInterface.panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (996, 1196))

        win.hide()
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (996, 1196))

        # Hidden sibling with retainSizeWhenHidden=True keeps its minimum width; plain hidden sibling does not
        retained = QWidget(win)
        retained.setFixedWidth(40)
        sp_ret = retained.sizePolicy()
        sp_ret.setRetainSizeWhenHidden(True)
        retained.setSizePolicy(sp_ret)
        retained.hide()
        win.hBoxLayout.addWidget(retained)

        plain_hidden = QWidget(win)
        plain_hidden.setFixedWidth(60)
        plain_hidden.hide()
        win.hBoxLayout.addWidget(plain_hidden)

        # C = 750 + 125 + 40 = 915 -> range = (1036, 1236) both hidden and shown
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1036, 1236))
        win.show()
        _wait_ani(win.navigationInterface.panel)
        _flush(20)
        self.assertEqual(win.navigationInterface.getAutoResizeRange(), (1036, 1236))

        win.deleteLater()
        _flush()


class TestSidebarTitleBarClearance(unittest.TestCase):
    """Title bar stays continuous; sidebar background, divider and hot zones stay below it."""

    SPLIT_TITLEBAR_HEIGHT = 48 if sys.platform == "darwin" else 32
    VARIANTS = (
        (FluentWindow, False, 48),
        (SplitFluentWindow, True, SPLIT_TITLEBAR_HEIGHT),
        (FilledFluentWindow, False, 48),
        (FilledSplitFluentWindow, True, SPLIT_TITLEBAR_HEIGHT),
    )

    def tearDown(self):
        setTheme(Theme.LIGHT)
        _flush()

    def _add_red_page(self, win):
        page = _SolidColorPage(QColor(255, 0, 0))
        page.setObjectName(f"clearance_red_{id(win)}")
        win.addSubInterface(page, FIF.HOME, "内容")
        return page

    def _titlebar_sample_xs(self, win):
        w = win.width()
        nav_w = win.navigationInterface.width()
        panel_w = win.navigationInterface.panel.width()
        stacked_x = win.stackedWidget.mapTo(win, QPoint(0, 0)).x()
        xs = {
            47, 48, 49,
            max(1, nav_w // 2),
            max(1, nav_w - 2),
            max(1, nav_w - 1),
            nav_w,
            nav_w + 1,
            max(1, panel_w - 1),
            panel_w,
            panel_w + 1,
            stacked_x - 1,
            stacked_x,
            stacked_x + 1,
            min(w - 2, max(nav_w + 24, stacked_x + 24)),
            min(w - 2, w // 2),
            max(1, w - 2),
        }
        return sorted(x for x in xs if 0 <= x < w)

    def _assert_titlebar_continuous(self, win, *, transparent=False, label=""):
        img = _render_widget(win)
        tb_h = win.titleBar.height()
        expected = QColor(win.backgroundColor)
        rows = sorted({2, min(6, max(1, tb_h // 4))})
        for y in rows:
            for x in self._titlebar_sample_xs(win):
                hit = win.titleBar.childAt(QPoint(x, y))
                if isinstance(hit, QAbstractButton):
                    continue
                c = _sample_logical(img, x, y)
                if transparent:
                    self.assertEqual(
                        c.alpha(),
                        0,
                        f"{label or type(win).__name__} title bar not transparent at ({x},{y}): {c.getRgb()}",
                    )
                else:
                    self.assertEqual(
                        c.getRgb(),
                        QColor(expected.red(), expected.green(), expected.blue(), 255).getRgb(),
                        f"{label or type(win).__name__} title bar discontinuity at ({x},{y})",
                    )

    def _assert_titlebar_layout(self, win, split: bool, *, check_mask=True):
        tb_h = win.titleBar.height()
        nav = win.navigationInterface
        panel = nav.panel
        stacked = win.stackedWidget
        self.assertEqual(win.titleBar.geometry().top(), 0)
        self.assertEqual(nav.mapTo(win, QPoint(0, 0)).y(), tb_h)
        origin = panel.mapTo(win, QPoint(0, 0))
        self.assertEqual(origin, QPoint(0, tb_h))
        self.assertEqual(origin.y() + panel.height(), win.height())
        self.assertGreaterEqual(panel.width(), 48)
        if split:
            self.assertEqual(stacked.mapTo(win, QPoint(0, 0)).y(), 0)
            self.assertEqual(stacked.height(), win.height())
        else:
            self.assertEqual(stacked.mapTo(win, QPoint(0, 0)).y(), tb_h)
            self.assertEqual(stacked.height(), win.height() - tb_h)
        if check_mask:
            clip = max(0, tb_h - win.widgetLayout.contentsMargins().top())
            if clip > 0:
                self.assertEqual(
                    stacked.mask().boundingRect().getRect(),
                    (0, clip, stacked.width(), stacked.height() - clip),
                )
            else:
                self.assertTrue(stacked.mask().isEmpty())

    def _assert_titlebar_hot_zones(self, win):
        tb_h = win.titleBar.height()
        btn = win.navigationInterface.panel.menuButton
        btn_origin = btn.mapTo(win, QPoint(0, 0))
        self.assertGreaterEqual(btn_origin.y(), tb_h)
        hit = win.childAt(QPoint(btn_origin.x() + btn.width() // 2, btn_origin.y() + 1))
        self.assertTrue(
            hit is btn or btn.isAncestorOf(hit),
            f"menu button top hot zone intercepted by {type(hit).__name__ if hit else None}",
        )
        title = win.titleBar.titleLabel
        title_pt = title.mapTo(win, title.rect().center())
        hit = win.childAt(title_pt)
        self.assertTrue(hit is title or title.isAncestorOf(hit))
        center_hit = win.childAt(QPoint(win.width() // 2, tb_h // 2))
        self.assertTrue(center_hit is win.titleBar or win.titleBar.isAncestorOf(center_hit))

    def test_titlebar_geometry_hotzones_modes_and_animation_all_variants(self):
        for cls, split, expected_h in self.VARIANTS:
            with self.subTest(window=cls.__name__):
                win = cls()
                win.setWindowTitle("Title Clearance")
                self._add_red_page(win)
                win.resize(840, 530)
                win.show()
                _flush()
                win.setMaterialMode(MaterialMode.SOLID)
                _flush()
                panel = win.navigationInterface.panel
                btn = panel.menuButton
                self.assertEqual(win.titleBar.height(), expected_h)
                self.assertEqual(panel.vBoxLayout.contentsMargins().top(), 0)
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_hot_zones(win)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:compact")

                # Clicking the top pixel row of the menu button must hit the button (not title bar).
                QTest.mouseClick(btn, Qt.LeftButton, Qt.NoModifier, QPoint(btn.width() // 2, 1))
                QTest.qWait(30)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:menu-mid")
                _wait_ani(panel)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_hot_zones(win)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:menu")

                QTest.mouseClick(btn, Qt.LeftButton, Qt.NoModifier, QPoint(btn.width() // 2, 1))
                QTest.qWait(30)
                _flush()
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:menu-collapse-mid")
                _wait_ani(panel)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
                self.assertIs(panel.parent(), win.navigationInterface)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_hot_zones(win)

                # Side-by-side EXPAND and collapse animations.
                win.resize(1300, 700)
                _flush()
                panel.expand(useAni=True)
                QTest.qWait(30)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:expand-mid")
                _wait_ani(panel)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
                self.assertEqual(panel.width(), win.navigationInterface.effectiveExpandWidth())
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_hot_zones(win)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:expand")

                panel.collapse()
                QTest.qWait(30)
                _flush()
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:expand-collapse-mid")
                _wait_ani(panel)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
                self._assert_titlebar_layout(win, split)

                # Narrow MENU overlay restores into the layout after collapsing.
                win.resize(840, 530)
                _flush()
                panel.expand(useAni=False)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                self.assertIs(panel.parent(), win)
                self._assert_titlebar_layout(win, split)
                panel.collapse()
                _wait_ani(panel)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
                self.assertIs(panel.parent(), win.navigationInterface)
                self._assert_titlebar_layout(win, split)

                win.close()
                win.deleteLater()
                _flush()

    def test_runtime_titlebar_changes_detached_menu_and_explicit_margins(self):
        for cls, split, orig_h in self.VARIANTS:
            with self.subTest(window=cls.__name__):
                win = cls()
                self._add_red_page(win)
                win.resize(840, 530)
                win.show()
                _flush()
                win.setMaterialMode(MaterialMode.SOLID)
                _flush()
                nav = win.navigationInterface
                panel = nav.panel
                stacked = win.stackedWidget

                win.titleBar.setFixedHeight(66)
                _flush()
                self.assertEqual(nav.mapTo(win, QPoint(0, 0)).y(), 66)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_hot_zones(win)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:h66")
                if split:
                    self.assertEqual(stacked.y(), 0)
                else:
                    self.assertEqual(stacked.y(), 66)
                self.assertEqual(
                    stacked.mask().boundingRect().getRect() if split else (),
                    (0, 66, stacked.width(), stacked.height() - 66) if split else (),
                )

                # Detached MENU overlay follows runtime title bar height changes.
                panel.expand(useAni=False)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                self.assertEqual(panel.mapTo(win, QPoint(0, 0)).y(), 66)
                self.assertEqual(panel.height(), win.height() - 66)
                win.titleBar.setFixedHeight(80)
                _flush()
                self.assertEqual(panel.mapTo(win, QPoint(0, 0)).y(), 80)
                self.assertEqual(panel.height(), win.height() - 80)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:h80-menu")
                win.titleBar.setFixedHeight(orig_h)
                _flush()
                self.assertEqual(panel.mapTo(win, QPoint(0, 0)).y(), orig_h)
                self.assertEqual(panel.height(), win.height() - orig_h)
                panel.collapse()
                _wait_ani(panel)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)

                # Explicit layout margin and panel margin survive later syncs/resizes.
                win.widgetLayout.setContentsMargins(0, 60, 0, 0)
                _flush()
                win.titleBar.setFixedHeight(66)
                _flush()
                self.assertEqual(win.widgetLayout.contentsMargins().top(), 60)
                self.assertEqual(stacked.mapTo(win, QPoint(0, 0)).y(), 60)
                self.assertEqual(
                    stacked.mask().boundingRect().getRect(),
                    (0, 6, stacked.width(), stacked.height() - 6),
                )
                win.titleBar.setFixedHeight(orig_h)
                _flush()
                self.assertEqual(win.widgetLayout.contentsMargins().top(), 60)

                panel.vBoxLayout.setContentsMargins(0, 7, 0, 5)
                win.resize(900, 600)
                _flush()
                self.assertEqual(panel.vBoxLayout.contentsMargins().top(), 7)

                # Runtime title bar replacement re-syncs nav offset, content and mask.
                if split:
                    replacement = FluentTitleBar(win)
                else:
                    replacement = SplitTitleBar(win)
                win.setTitleBar(replacement)
                _flush()
                self.assertEqual(win.titleBar.height(), replacement.height())
                self.assertEqual(nav.mapTo(win, QPoint(0, 0)).y(), replacement.height())
                self.assertEqual(panel.mapTo(win, QPoint(0, 0)).y(), win.titleBar.height())
                if split:
                    self.assertEqual(stacked.y(), 60)
                else:
                    self.assertEqual(stacked.y(), 60)
                win.close()
                win.deleteLater()
                _flush()

    def test_split_custom_paint_mask_preserves_user_mask_and_standalone_defaults(self):
        class _CustomSplitWindow(FilledSplitFluentWindow):
            pass

        win = _CustomSplitWindow()
        page = self._add_red_page(win)
        win.resize(840, 530)
        win.show()
        _flush()
        win.setMaterialMode(MaterialMode.SOLID)
        _flush()
        stacked = win.stackedWidget
        self.assertEqual(stacked.y(), 0)
        self.assertEqual(stacked.height(), win.height())
        self.assertEqual(
            stacked.mask().boundingRect().getRect(),
            (0, win.titleBar.height(), stacked.width(), stacked.height() - win.titleBar.height()),
        )
        self._assert_titlebar_continuous(win, label="_CustomSplitWindow")
        img = _render_widget(win)
        nav_w = win.navigationInterface.width()
        self.assertEqual(_sample_logical(img, nav_w + 4, win.titleBar.height()).getRgb(), (255, 0, 0, 255))
        self.assertEqual(_sample_logical(img, nav_w + 4, win.titleBar.height() - 1).getRgb()[:3],
                         QColor(win.backgroundColor).getRgb()[:3])

        # Respect a caller-supplied mask across resizes, then resume our mask when cleared.
        user_mask = QRegion(10, 50, 200, 200)
        stacked.setMask(user_mask)
        win.resize(900, 600)
        _flush()
        self.assertEqual(stacked.mask(), user_mask)
        self.assertEqual(page.geometry().width(), stacked.width() - 1)
        stacked.clearMask()
        win.resize(920, 620)
        _flush()
        self.assertEqual(
            stacked.mask().boundingRect().getRect(),
            (0, win.titleBar.height(), stacked.width(), stacked.height() - win.titleBar.height()),
        )
        win.close()
        win.deleteLater()
        _flush()

        # Standalone NavigationPanel/NavigationInterface keep their original 32px margin.
        panel = NavigationPanel()
        self.assertEqual(panel.vBoxLayout.contentsMargins().top(), 32)
        th = panel.topLayout.minimumSize().height()
        bh = panel.bottomLayout.minimumSize().height()
        spacing = panel.topLayout.count() * panel.topLayout.spacing()
        spacing += panel.bottomLayout.count() * panel.bottomLayout.spacing()
        self.assertEqual(panel.layoutMinHeight(), 32 + 4 + th + bh + spacing)
        self.assertEqual(NavigationInterface().panel.vBoxLayout.contentsMargins().top(), 32)

    def test_bottom_navigation_and_layout_min_height_all_variants(self):
        for cls, split, _tb in self.VARIANTS:
            with self.subTest(window=cls.__name__):
                win = cls()
                self._add_red_page(win)
                bottom_page = QLabel("bottom")
                bottom_page.setObjectName(f"bottom_{id(win)}")
                win.addSubInterface(bottom_page, FIF.SETTING, "底部", position=NavigationItemPosition.BOTTOM)
                win.resize(840, 530)
                win.show()
                _flush()
                win.setMaterialMode(MaterialMode.SOLID)
                _flush()
                panel = win.navigationInterface.panel
                nav = win.navigationInterface
                bottom_item = panel.widget(bottom_page.objectName())
                origin = bottom_item.mapTo(win, QPoint(0, 0))
                self.assertGreaterEqual(origin.y(), win.height() - 80)
                self.assertLessEqual(origin.y() + bottom_item.height(), win.height())
                self.assertEqual(panel.mapTo(win, QPoint(0, panel.height())).y(), win.height())
                th = panel.topLayout.minimumSize().height()
                bh = panel.bottomLayout.minimumSize().height()
                spacing = panel.topLayout.count() * panel.topLayout.spacing()
                spacing += panel.bottomLayout.count() * panel.bottomLayout.spacing()
                self.assertEqual(panel.layoutMinHeight(), 4 + th + bh + spacing)
                self.assertEqual(nav.minimumHeight(), panel.layoutMinHeight())
                self.assertEqual(win.minimumHeight(), win.titleBar.height() + panel.layoutMinHeight())
                win.close()
                win.deleteLater()
                _flush()

    def test_auto_resize_modes_keep_titlebar_clearance(self):
        for cls, split, _tb in self.VARIANTS:
            with self.subTest(window=cls.__name__):
                win = cls(
                    autoResizeNavigation=True,
                    autoExpandWidth=True,
                    autoDetectContentMinimumWidth=True,
                )
                self._add_red_page(win)
                win.resize(1300, 700)
                win.show()
                _wait_ani(win.navigationInterface.panel)
                _flush()
                win.setMaterialMode(MaterialMode.SOLID)
                _flush()
                panel = win.navigationInterface.panel
                self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:auto-expand")

                narrow_w = max(360, min(560, panel._expandModeThreshold() - 20))
                win.resize(narrow_w, 620)
                _wait_ani(panel)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_hot_zones(win)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:auto-compact")

                btn = panel.menuButton
                QTest.mouseClick(btn, Qt.LeftButton, Qt.NoModifier, QPoint(btn.width() // 2, 1))
                _wait_ani(panel)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:auto-menu")

                win.resize(1300, 700)
                _wait_ani(panel)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.EXPAND)
                self.assertIs(panel.parent(), win.navigationInterface)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:auto-menu-to-expand")
                win.close()
                win.deleteLater()
                _flush()

    def test_high_contrast_and_native_material_titlebar_continuity(self):
        from tests.test_material_navigation_expand import _FakeBackdropDriver, _win11_env

        # High contrast for all four variants.
        for cls, split, _tb in self.VARIANTS:
            with self.subTest(window=cls.__name__, material="high_contrast"):
                win = cls()
                self._add_red_page(win)
                win.resize(840, 530)
                win.show()
                _flush()
                win.setMaterialMode(MaterialMode.HIGH_CONTRAST)
                _flush()
                panel = win.navigationInterface.panel
                self.assertEqual(win.materialResult().effective, MaterialMode.HIGH_CONTRAST)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:hc-compact")
                panel.expand(useAni=False)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                self._assert_titlebar_layout(win, split)
                self._assert_titlebar_continuous(win, label=f"{cls.__name__}:hc-menu")
                win.close()
                win.deleteLater()
                _flush()

        # Native Mica/Acrylic keep the title bar transparent (no sidebar/stacked painting).
        for cls, split, _tb in self.VARIANTS:
            for material in (MaterialMode.MICA, MaterialMode.ACRYLIC):
                with self.subTest(window=cls.__name__, material=material.value):
                    driver = _FakeBackdropDriver()
                    with override_backdrop_applier(driver.apply, forgetter=driver.forget):
                        win = cls()
                        self._add_red_page(win)
                        win.resize(840, 530)
                        win.show()
                        _flush()
                        ctrl = win.materialController()
                        ctrl.set_environment_provider(_win11_env)
                        win.setMaterialMode(material)
                        _flush()
                        self.assertEqual(ctrl.result.effective, material)
                        self.assertTrue(ctrl.result.appliedToWindow and ctrl.result.apiAccepted)
                        self.assertTrue(win.testAttribute(Qt.WA_TranslucentBackground))
                        panel = win.navigationInterface.panel
                        self._assert_titlebar_layout(win, split)
                        self._assert_titlebar_continuous(win, transparent=True, label=f"{cls.__name__}:{material.value}:compact")
                        panel.expand(useAni=False)
                        _flush()
                        self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                        self._assert_titlebar_layout(win, split)
                        self._assert_titlebar_continuous(win, transparent=True, label=f"{cls.__name__}:{material.value}:menu")
                        win.close()
                        win.deleteLater()
                        _flush()

    def test_local_acrylic_keeps_titlebar_clearance(self):
        from tests.test_material_navigation_expand import _FakeBackdropDriver, _win11_env

        split_h = self.SPLIT_TITLEBAR_HEIGHT
        for cls, split, _tb in ((FilledFluentWindow, False, 48), (FilledSplitFluentWindow, True, split_h)):
            with self.subTest(window=cls.__name__):
                driver = _FakeBackdropDriver()
                with override_backdrop_applier(driver.apply, forgetter=driver.forget):
                    win = cls()
                    self._add_red_page(win)
                    win.navigationInterface.setAcrylicEnabled(True)
                    win.resize(840, 530)
                    win.show()
                    _flush()
                    ctrl = win.materialController()
                    ctrl.set_environment_provider(_win11_env)
                    win.setMaterialMode(MaterialMode.MICA)
                    _flush()
                    panel = win.navigationInterface.panel
                    self.assertTrue(panel.isAcrylicEnabled())
                    self._assert_titlebar_continuous(win, transparent=True, label=f"{cls.__name__}:local-acrylic-compact")
                    grab_calls = []
                    controlled_bg = QImage(360, 560, QImage.Format_ARGB32_Premultiplied)
                    controlled_bg.fill(QColor(120, 160, 200, 255))
                    orig_grab = panel.acrylicBrush.grabImage

                    def _controlled_grab(rect, host=None, asyncBlur=True):
                        grab_calls.append(rect)
                        panel.acrylicBrush.setImage(controlled_bg)

                    panel.acrylicBrush.grabImage = _controlled_grab
                    try:
                        panel.expand(useAni=False)
                        _flush()
                    finally:
                        panel.acrylicBrush.grabImage = orig_grab
                    self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                    self._assert_titlebar_layout(win, split)
                    self._assert_titlebar_continuous(win, transparent=True, label=f"{cls.__name__}:local-acrylic-menu")
                    if panel._canDrawAcrylic():
                        self.assertGreaterEqual(len(grab_calls), 1)
                        img = _render_widget(panel)
                        self.assertEqual(_sample_logical(img, 180, 200).alpha(), 255)
                    win.close()
                    win.deleteLater()
                    _flush()


if __name__ == "__main__":
    unittest.main()
