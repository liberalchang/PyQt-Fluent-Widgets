# coding:utf-8
"""Regression tests: material of the expanded navigation drawer under narrow windows.

Covers Mica and Acrylic top-level materials on FluentWindow / FilledFluentWindow:
the narrow window (< EXPAND threshold) expands into the MENU overlay; the applied
material must stay effective and the expanded drawer must render as an opaque,
rounded popup surface without a content seam at x=48.

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    python -B -m unittest tests/test_material_navigation_expand.py -v

A real Windows QPA subprocess additionally verifies DWM attribute-38 readback on
Windows 11 Build >= 22621.
"""
import os
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QRegion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from fluentkit.common.config import Theme
from fluentkit.common.design_tokens import MaterialMode, resetDesignTokens
from fluentkit.common.icon import FluentIcon as FIF
from fluentkit.common.material_policy import MaterialEnvironment, SystemConstraints
from fluentkit.common.material_surface import (
    SurfaceRole,
    SurfaceState,
    effective_material,
    surface_spec,
)
from fluentkit.common.style_sheet import setTheme
from fluentkit.components.navigation import NavigationDisplayMode
from fluentkit.components.widgets.views_windows import FilledFluentWindow
from fluentkit.window.fluent_window import FluentWindow
from fluentkit.window.platform.backdrop import (
    EXPECTED_DWM_BACKDROP_READBACK,
    override_backdrop_applier,
)

app = QApplication.instance() or QApplication(sys.argv)

MATERIALS = (MaterialMode.MICA, MaterialMode.ACRYLIC)
WINDOW_CLASSES = (FilledFluentWindow, FluentWindow)
NARROW_WIDTH = 840
NARROW_HEIGHT = 530


def _flush(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


def _wait_ani(panel, timeout_ms: int = 800):
    elapsed = 0
    while panel.expandAni.state() == panel.expandAni.State.Running and elapsed < timeout_ms:
        QTest.qWait(20)
        elapsed += 20
    app.processEvents()


def _win11_env() -> MaterialEnvironment:
    return MaterialEnvironment(
        platform="win32",
        qpaPlatform="windows",
        isOffscreen=False,
        windowsBuild=26300,
        supportsDwmSystemBackdrop=True,
        supportsLegacyMica=True,
        supportsLegacyAcrylic=True,
        allowLegacyCompat=False,
        constraints=SystemConstraints(
            highContrast=False,
            transparencyEnabled=True,
            transparencyVerified=True,
            powerSaver=False,
            powerSaverVerified=True,
        ),
    )


class _FakeNativeResult:
    def __init__(self, readback: int):
        self.accepted = True
        self.backend = "dwm"
        self.readback = readback
        self.reason = "ok"
        self.code = 0


class _FakeBackdropDriver:
    """In-memory stand-in matching framelesskit.windows.backdrop contract."""

    def __init__(self):
        self.calls = []
        self.forgotten = []

    def apply(self, hwnd: int, mode: str, *, dark: bool = False) -> _FakeNativeResult:
        self.calls.append((int(hwnd), str(mode), bool(dark)))
        return _FakeNativeResult(EXPECTED_DWM_BACKDROP_READBACK[mode])

    def forget(self, hwnd: int) -> None:
        self.forgotten.append(int(hwnd))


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


def _make_pages(win, labels, prefix="mat_pg"):
    for i, text in enumerate(labels):
        page = QLabel(text)
        page.setObjectName(f"{prefix}_{id(win)}_{i}")
        win.addSubInterface(page, FIF.HOME if i % 2 == 0 else FIF.SETTING, text)


def _apply_material(win, material):
    ctrl = win.materialController()
    ctrl.set_environment_provider(_win11_env)
    win.setMaterialMode(material)
    _flush()
    return ctrl


class TestNarrowExpandMaterialOverlay(unittest.TestCase):
    """Mica/Acrylic + narrow window MENU overlay material and drawer rendering."""

    @classmethod
    def setUpClass(cls):
        cls.app = app

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT, save=False)

    def tearDown(self):
        setTheme(Theme.LIGHT, save=False)
        resetDesignTokens()
        _flush()

    def test_mica_and_acrylic_narrow_expand_keeps_material_and_opaque_drawer(self):
        for cls in WINDOW_CLASSES:
            for material in MATERIALS:
                with self.subTest(window=cls.__name__, material=material.value):
                    driver = _FakeBackdropDriver()
                    with override_backdrop_applier(driver.apply, forgetter=driver.forget):
                        win = cls()
                        _make_pages(win, ["概览", "设置"])
                        win.resize(NARROW_WIDTH, NARROW_HEIGHT)
                        win.show()
                        _flush()
                        ctrl = _apply_material(win, material)
                        panel = win.navigationInterface.panel
                        try:
                            res = ctrl.result
                            self.assertEqual(ctrl.request, material)
                            self.assertEqual(res.effective, material)
                            self.assertTrue(res.appliedToWindow)
                            self.assertTrue(res.apiAccepted)
                            self.assertEqual(res.readback, EXPECTED_DWM_BACKDROP_READBACK[material.value])
                            self.assertEqual(win.property("fluentMaterial"), material.value)
                            self.assertTrue(win.testAttribute(Qt.WA_TranslucentBackground))
                            calls_after_material = len(driver.calls)

                            # 840 < minimumExpandWidth + expandWidth - 322 -> MENU overlay
                            panel.expand(useAni=False)
                            _flush()
                            self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                            self.assertIs(panel.property("menu"), True)
                            self.assertIs(panel.parent(), win)
                            self.assertEqual(panel.width(), win.navigationInterface.effectiveExpandWidth())
                            self.assertEqual(effective_material(panel), material.value)
                            # Top-level Acrylic/Mica overlay must not start a nested acrylic blur
                            self.assertFalse(panel._canDrawAcrylic())

                            # Material stays applied across reparent/expand: no revoke/reapply
                            self.assertEqual(ctrl.result.effective, material)
                            self.assertEqual(win.property("fluentMaterial"), material.value)
                            self.assertTrue(win.testAttribute(Qt.WA_TranslucentBackground))
                            self.assertEqual(len(driver.calls), calls_after_material)

                            # Expanded drawer: opaque, uniform popup surface, rounded top-right corner
                            img = _render_widget(panel)
                            seam = _sample_logical(img, 48, 200)
                            inner = _sample_logical(img, 180, 200)
                            top_border = _sample_logical(img, 180, 0)
                            right_edge = _sample_logical(img, panel.width() - 1, 20)
                            spec = surface_spec(panel, SurfaceRole.POPUP, SurfaceState.NORMAL)
                            expected = QColor(spec.background)
                            expected.setAlpha(255)
                            self.assertEqual(seam.alpha(), 255)
                            self.assertEqual(inner.alpha(), 255)
                            self.assertEqual(inner.getRgb(), expected.getRgb())
                            self.assertEqual(seam.getRgb(), inner.getRgb())
                            self.assertGreater(top_border.alpha(), 0)
                            self.assertGreater(right_edge.alpha(), 0)
                            corner_phys = img.pixelColor(img.width() - 1, 0)
                            corner_cutout = _sample_logical(img, panel.width() - 1, 1)
                            self.assertEqual(corner_phys.alpha(), 0)
                            self.assertEqual(corner_cutout.alpha(), 0)
                            self.assertNotEqual(corner_phys.getRgb(), top_border.getRgb())
                            self.assertNotEqual(corner_phys.getRgb(), inner.getRgb())

                            # Resize while the overlay is open must keep the material intact
                            win.resize(700, 560)
                            _flush()
                            self.assertEqual(ctrl.result.effective, material)
                            self.assertEqual(win.property("fluentMaterial"), material.value)
                            self.assertEqual(len(driver.calls), calls_after_material)

                            # Collapse back to compact: material still intact
                            panel.collapse()
                            _wait_ani(panel)
                            self.assertEqual(panel.displayMode, NavigationDisplayMode.COMPACT)
                            self.assertEqual(ctrl.result.effective, material)
                            self.assertEqual(win.property("fluentMaterial"), material.value)
                            self.assertEqual(len(driver.calls), calls_after_material)
                        finally:
                            win.close()
                            win.deleteLater()
                            _flush()

    def test_mica_and_acrylic_overlay_matches_standard_window(self):
        for material in MATERIALS:
            with self.subTest(material=material.value):
                driver = _FakeBackdropDriver()
                with override_backdrop_applier(driver.apply, forgetter=driver.forget):
                    filled = FilledFluentWindow()
                    std = FluentWindow()
                    try:
                        for w in (filled, std):
                            _make_pages(w, ["概览", "设置"])
                            w.resize(NARROW_WIDTH, NARROW_HEIGHT)
                            w.show()
                        _flush()
                        _apply_material(filled, material)
                        _apply_material(std, material)
                        filled.navigationInterface.panel.expand(useAni=False)
                        std.navigationInterface.panel.expand(useAni=False)
                        _flush()

                        filled_img = _render_widget(filled.navigationInterface.panel)
                        std_img = _render_widget(std.navigationInterface.panel)
                        for x in (48, 180, 300):
                            self.assertEqual(
                                _sample_logical(filled_img, x, 200).getRgb(),
                                _sample_logical(std_img, x, 200).getRgb(),
                                f"overlay mismatch at x={x} for {material.value}",
                            )
                        self.assertEqual(
                            filled.property("fluentMaterial"), material.value
                        )
                        self.assertEqual(std.property("fluentMaterial"), material.value)
                    finally:
                        filled.close()
                        std.close()
                        filled.deleteLater()
                        std.deleteLater()
                        _flush()

    def test_mica_parent_with_navigation_acrylic_enabled_overlay_renders(self):
        driver = _FakeBackdropDriver()
        with override_backdrop_applier(driver.apply, forgetter=driver.forget):
            win = FilledFluentWindow()
            _make_pages(win, ["概览", "设置"])
            win.navigationInterface.setAcrylicEnabled(True)
            win.resize(NARROW_WIDTH, NARROW_HEIGHT)
            win.show()
            _flush()
            ctrl = _apply_material(win, MaterialMode.MICA)
            panel = win.navigationInterface.panel
            try:
                self.assertTrue(panel.isAcrylicEnabled())
                calls_before = len(driver.calls)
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
                self.assertEqual(ctrl.result.effective, MaterialMode.MICA)
                self.assertEqual(win.property("fluentMaterial"), "mica")
                self.assertEqual(len(driver.calls), calls_before)

                img = _render_widget(panel)
                inner = _sample_logical(img, 180, 200)
                seam = _sample_logical(img, 48, 200)
                corner_phys = img.pixelColor(img.width() - 1, 0)
                corner_cutout = _sample_logical(img, panel.width() - 1, 1)
                self.assertEqual(corner_phys.alpha(), 0)
                self.assertEqual(corner_cutout.alpha(), 0)

                if panel.acrylicBrush.isAvailable():
                    self.assertTrue(panel._canDrawAcrylic())
                    self.assertGreaterEqual(len(grab_calls), 1)
                    self.assertFalse(panel.acrylicBrush._fallbackActive)
                    self.assertFalse(panel.acrylicBrush.image.isNull())
                    self.assertEqual(inner.alpha(), 255)
                    self.assertEqual(seam.alpha(), 255)
                    # Acrylic tint composited on top of controlled uniform bg, with noise tolerance and no x=48 seam
                    self.assertNotEqual(inner.getRgb()[:3], (120, 160, 200))
                    max_delta = max(
                        abs(seam.red() - inner.red()),
                        abs(seam.green() - inner.green()),
                        abs(seam.blue() - inner.blue()),
                    )
                    self.assertLessEqual(max_delta, 16, f"unexpected seam delta: {seam.getRgb()} vs {inner.getRgb()}")
                else:
                    self.assertEqual(inner.alpha(), 255)
                    self.assertEqual(seam.getRgb(), inner.getRgb())
            finally:
                win.close()
                win.deleteLater()
                _flush()

    def test_acrylic_parent_disables_nested_navigation_acrylic(self):
        driver = _FakeBackdropDriver()
        with override_backdrop_applier(driver.apply, forgetter=driver.forget):
            win = FilledFluentWindow()
            _make_pages(win, ["概览", "设置"])
            win.navigationInterface.setAcrylicEnabled(True)
            win.resize(NARROW_WIDTH, NARROW_HEIGHT)
            win.show()
            _flush()
            ctrl = _apply_material(win, MaterialMode.ACRYLIC)
            panel = win.navigationInterface.panel
            try:
                self.assertTrue(panel.isAcrylicEnabled())
                self.assertFalse(panel._canDrawAcrylic())
                panel.expand(useAni=False)
                _flush()
                self.assertEqual(panel.displayMode, NavigationDisplayMode.MENU)
                self.assertEqual(ctrl.result.effective, MaterialMode.ACRYLIC)
                self.assertEqual(win.property("fluentMaterial"), "acrylic")
                img = _render_widget(panel)
                inner = _sample_logical(img, 180, 200)
                self.assertEqual(inner.alpha(), 255)
                self.assertEqual(_sample_logical(img, 48, 200).getRgb(), inner.getRgb())
                self.assertEqual(img.pixelColor(img.width() - 1, 0).alpha(), 0)
            finally:
                win.close()
                win.deleteLater()
                _flush()

    @unittest.skipUnless(
        sys.platform == "win32" and sys.getwindowsversion().build >= 22621,
        "Requires Windows 11 Build >= 22621 for real DWM backdrop readback",
    )
    def test_real_windows_mica_and_acrylic_narrow_expand_material(self):
        script = r"""
import ctypes
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QRegion
from PySide6.QtWidgets import QApplication, QLabel, QWidget

app = QApplication([])
assert app.platformName().lower() == "windows", app.platformName()

from fluentkit.common.config import Theme
from fluentkit.common.design_tokens import MaterialMode, resetDesignTokens
from fluentkit.common.material_surface import (
    SurfaceRole, SurfaceState, effective_material, surface_spec,
)
from fluentkit.common.style_sheet import setTheme
from fluentkit.components.navigation import NavigationDisplayMode
from fluentkit.components.widgets.views_windows import FilledFluentWindow
from fluentkit.window.fluent_window import FluentWindow
from fluentkit.window.material_controller import controller_for

resetDesignTokens()
setTheme(Theme.LIGHT, save=False)

fn_get = ctypes.windll.dwmapi.DwmGetWindowAttribute


def read_dwm38(w):
    v = ctypes.c_int(-1)
    hr = fn_get(ctypes.c_void_p(int(w.winId())), 38, ctypes.byref(v), 4)
    return (int(hr), int(v.value))


def render_widget(widget):
    dpr = widget.devicePixelRatioF() or 1.0
    img = QImage(
        max(1, int(round(widget.width() * dpr))),
        max(1, int(round(widget.height() * dpr))),
        QImage.Format_ARGB32,
    )
    img.setDevicePixelRatio(dpr)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    widget.render(p, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
    p.end()
    return img


def sample_logical(img, x, y):
    dpr = img.devicePixelRatio() or 1.0
    px = max(0, min(img.width() - 1, int(round(x * dpr))))
    py = max(0, min(img.height() - 1, int(round(y * dpr))))
    return img.pixelColor(px, py)


constrained = False
verified = []

for cls in (FilledFluentWindow, FluentWindow):
    for material, expected_rb in ((MaterialMode.MICA, 2), (MaterialMode.ACRYLIC, 3)):
        w = cls()
        w.setAttribute(Qt.WA_DontShowOnScreen, True)
        for i, text in enumerate(("概览", "设置")):
            page = QLabel(text)
            page.setObjectName(f"real_mat_{id(w)}_{i}")
            w.addSubInterface(page, __import__("fluentkit").FluentIcon.HOME, text)
        w.resize(840, 530)
        w.show()
        app.processEvents()

        ctrl = controller_for(w)
        if ctrl.result.fallbackReason in (
            "system_high_contrast",
            "transparency_disabled",
            "power_saver_active",
        ):
            constrained = True
            assert ctrl.result.effective in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST)
            w.close()
            w.deleteLater()
            app.processEvents()
            continue

        w.setMaterialMode(material)
        app.processEvents()
        assert ctrl.result.effective == material, (cls.__name__, material, ctrl.result)
        assert ctrl.result.appliedToWindow and ctrl.result.apiAccepted, ctrl.result
        assert read_dwm38(w) == (0, expected_rb), read_dwm38(w)
        assert w.property("fluentMaterial") == material.value, w.property("fluentMaterial")
        assert w.testAttribute(Qt.WA_TranslucentBackground)

        panel = w.navigationInterface.panel
        panel.expand(useAni=False)
        app.processEvents()
        assert panel.displayMode == NavigationDisplayMode.MENU, panel.displayMode
        assert panel.parent() is w
        assert effective_material(panel) == material.value
        assert read_dwm38(w) == (0, expected_rb), read_dwm38(w)
        assert ctrl.result.effective == material, ctrl.result
        assert w.property("fluentMaterial") == material.value
        assert w.testAttribute(Qt.WA_TranslucentBackground)
        assert not panel._canDrawAcrylic(), "top-level material must not nest panel acrylic"

        img = render_widget(panel)
        seam = sample_logical(img, 48, 200)
        inner = sample_logical(img, 180, 200)
        top_border = sample_logical(img, 180, 0)
        right_edge = sample_logical(img, panel.width() - 1, 20)
        spec = surface_spec(panel, SurfaceRole.POPUP, SurfaceState.NORMAL)
        expected = QColor(spec.background)
        expected.setAlpha(255)
        assert seam.alpha() == 255 and inner.alpha() == 255, (seam.getRgb(), inner.getRgb())
        assert inner.getRgb() == expected.getRgb(), (inner.getRgb(), expected.getRgb())
        assert seam.getRgb() == inner.getRgb(), (seam.getRgb(), inner.getRgb())
        assert top_border.alpha() > 0 and right_edge.alpha() > 0, (top_border.getRgb(), right_edge.getRgb())
        corner_phys = img.pixelColor(img.width() - 1, 0)
        corner_cutout = sample_logical(img, panel.width() - 1, 1)
        assert corner_phys.alpha() == 0, ("top-right corner not rounded:", corner_phys.getRgb())
        assert corner_cutout.alpha() == 0, ("top-right cutout not rounded:", corner_cutout.getRgb())
        assert corner_phys.getRgb() != top_border.getRgb() and corner_phys.getRgb() != inner.getRgb()

        w.resize(700, 560)
        app.processEvents()
        assert read_dwm38(w) == (0, expected_rb), read_dwm38(w)
        assert ctrl.result.effective == material, ctrl.result
        verified.append(f"{cls.__name__}:{material.value}:rb={expected_rb}")

        w.close()
        w.deleteLater()
        app.processEvents()

assert verified, "no native material case verified"
print("REAL_WIN_NARROW_MATERIAL_OK" + (" CONSTRAINED" if constrained else ""))
print("VERIFIED=" + ",".join(verified))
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
        self.assertIn("REAL_WIN_NARROW_MATERIAL_OK", proc.stdout, proc.stdout + proc.stderr)
        self.assertIn("FilledFluentWindow:mica", proc.stdout, proc.stdout + proc.stderr)
        self.assertIn("FilledFluentWindow:acrylic", proc.stdout, proc.stdout + proc.stderr)
        self.assertIn("FluentWindow:mica", proc.stdout, proc.stdout + proc.stderr)
        self.assertIn("FluentWindow:acrylic", proc.stdout, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
