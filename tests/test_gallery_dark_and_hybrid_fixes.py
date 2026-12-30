# coding:utf-8
"""Targeted regression tests for Drawer, DrawerWindow, FluentHybridWindow, M14 density/theme, and Gallery fixes."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
from fluentkit import (
    DensityMode,
    DragOnlySplitter,
    DrawerWindow,
    ListWidget,
    PlainTextEdit,
    ScrollArea,
    SemanticColor,
    Theme,
    density,
    isDarkThemeMode,
    semanticColor,
    setDensity,
    setReducedMotion,
    setTheme,
)


def _flush():
    app = QApplication.instance()
    if app is not None:
        app.processEvents()


def _bright_ratio_over_base(img: QImage, base_color: QColor) -> float:
    """Composite img over an opaque base color and return sampled bright-white ratio."""
    composited = QImage(img.size(), QImage.Format.Format_RGB32)
    composited.setDevicePixelRatio(1.0)
    composited.fill(base_color)
    painter = QPainter(composited)
    try:
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        painter.drawImage(composited.rect(), img, img.rect())
    finally:
        painter.end()

    total = 0
    bright = 0
    for y in range(0, composited.height(), max(1, composited.height() // 20)):
        for x in range(0, composited.width(), max(1, composited.width() // 20)):
            c = composited.pixelColor(x, y)
            total += 1
            if c.red() >= 225 and c.green() >= 225 and c.blue() >= 225:
                bright += 1
    return bright / max(1, total)


class TestDrawerHybridAndDarkFixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        setTheme(Theme.LIGHT, save=False)
        setDensity(DensityMode.STANDARD)
        setReducedMotion(False)
        _flush()

    def test_drawer_preview_buttons_open_with_positive_width(self):
        from examples.liber_gallery.custom_targets import _target_drawer
        from examples.liber_gallery.extra_previews import _preview_drawer_window

        setReducedMotion(True)
        for factory in (_target_drawer, _preview_drawer_window):
            w = factory()
            w.resize(800, 460)
            w.show()
            _flush()

            w.openLeftButton.click()
            _flush()
            self.assertTrue(w.drawerLeft.is_visible)
            self.assertGreater(w.drawerLeft.width(), 0)
            self.assertGreater(w.drawerLeft.geometry().width(), 0)

            w.openRightButton.click()
            _flush()
            self.assertTrue(w.drawerRight.is_visible)
            self.assertGreater(w.drawerRight.width(), 0)
            self.assertGreater(w.drawerRight.geometry().width(), 0)

            w.drawerLeft.close_btn.click()
            w.drawerRight.close_btn.click()
            _flush()
            self.assertFalse(w.drawerLeft.is_visible)
            self.assertFalse(w.drawerRight.is_visible)

            cleanup = getattr(w, "cleanup", None)
            if callable(cleanup):
                cleanup()
            w.close()
            w.deleteLater()

    def test_drawer_window_launcher_has_visible_content_and_dark_theme(self):
        from examples.liber_gallery.custom_targets import _target_drawer_window

        setReducedMotion(True)
        setTheme(Theme.DARK, save=False)
        w = _target_drawer_window()
        dw = w._launch_window()
        _flush()
        self.assertIsInstance(dw, DrawerWindow)
        self.assertGreater(dw.layout.count(), 0)
        qss = dw.styleSheet().lower()
        self.assertIn("color: #ffffff", qss)
        if dw.testAttribute(Qt.WA_TranslucentBackground):
            self.assertIn("background-color: transparent", qss)
        else:
            self.assertIn("#202020", qss)

        dw._open_left_btn.click()
        _flush()
        self.assertTrue(dw.left_drawer.is_visible)
        self.assertGreater(dw.left_drawer.width(), 0)
        dw.left_drawer.close_btn.click()
        _flush()
        self.assertFalse(dw.left_drawer.is_visible)

        w.cleanup()
        w.close()
        w.deleteLater()

    def test_workspace_demo_toggle_density_and_theme(self):
        from examples.workspace.m14_workspace_demo import WorkspaceDemoWindow

        setDensity(DensityMode.STANDARD)
        setTheme(Theme.DARK, save=False)
        wd = WorkspaceDemoWindow()
        wd.show()
        _flush()

        # Regression: _toggleDensity previously imported removed `currentDensity`
        wd._toggleDensity()
        _flush()
        self.assertEqual(density(), DensityMode.COMPACT)
        wd._toggleDensity()
        _flush()
        self.assertEqual(density(), DensityMode.STANDARD)

        self.assertIn("#202020", wd.styleSheet().lower())
        wd.close()
        wd.deleteLater()

    def test_hybrid_window_no_opengl_fix_widget_and_window_title(self):
        from PySide6.QtQuickWidgets import QQuickWidget
        from fluentkit import FluentIcon, SubtitleLabel
        from fluentkit.hybrid import FluentHybridWindow
        from PySide6.QtWidgets import QVBoxLayout, QWidget

        hw = FluentHybridWindow()
        self.assertIsNone(getattr(hw, "_windowEffectFixWidget", None))
        hw.setWindowTitle("Hybrid Regression Title")
        self.assertEqual(hw.bridge.windowTitle, "Hybrid Regression Title")

        p = QWidget()
        QVBoxLayout(p).addWidget(SubtitleLabel("Home", p))
        hw.addSubInterface(p, FluentIcon.HOME, "Home")
        _flush()

        self.assertEqual(hw.titleBarContainer.status(), QQuickWidget.Status.Ready)
        self.assertEqual(hw.sidebarContainer.status(), QQuickWidget.Status.Ready)
        self.assertEqual(hw.titleBarContainer.errors(), [])
        self.assertEqual(hw.sidebarContainer.errors(), [])

        setTheme(Theme.DARK, save=False)
        _flush()
        self.assertEqual(hw.bridge.theme, "Dark")
        hw.close()
        hw.deleteLater()

    @unittest.skipUnless(sys.platform == "win32", "Native windows QRhi check is Windows-only")
    def test_hybrid_window_windows_platform_no_qrhi_errors(self):
        script = (
            "import sys\n"
            "from PySide6.QtCore import QTimer, qInstallMessageHandler\n"
            "from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout\n"
            "errs = []\n"
            "def h(m, c, msg):\n"
            "    if any(k in msg for k in ('Failed to get a QRhi', 'expected graphics API', 'no QRhi')):\n"
            "        errs.append(msg)\n"
            "    sys.stderr.write(msg + '\\n')\n"
            "qInstallMessageHandler(h)\n"
            "app = QApplication(sys.argv)\n"
            "from fluentkit import FluentIcon, SubtitleLabel\n"
            "from fluentkit.hybrid import FluentHybridWindow\n"
            "hw = FluentHybridWindow()\n"
            "hw.setWindowTitle('QRhi Check')\n"
            "hw.resize(900, 580)\n"
            "p = QWidget()\n"
            "QVBoxLayout(p).addWidget(SubtitleLabel('Home', p))\n"
            "hw.addSubInterface(p, FluentIcon.HOME, 'Home')\n"
            "hw.show()\n"
            "def finish():\n"
            "    hw.resize(940, 620)\n"
            "    hw.close()\n"
            "    app.quit()\n"
            "    if errs:\n"
            "        sys.exit(2)\n"
            "QTimer.singleShot(300, finish)\n"
            "app.exec()\n"
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = f"{REPO_ROOT}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else str(REPO_ROOT)
        env["QT_QPA_PLATFORM"] = "windows"
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stderr:\n{proc.stderr}\nstdout:\n{proc.stdout}")
        for forbidden in ("Failed to get a QRhi", "expected graphics API", "resizeEvent() no QRhi"):
            self.assertNotIn(forbidden, proc.stderr)

    def test_gallery_fluent_widgets_and_theme_preservation(self):
        from examples.liber_gallery.gallery_window import LiberGalleryWindow

        setTheme(Theme.DARK, save=False)
        win = LiberGalleryWindow()
        self.assertTrue(isDarkThemeMode())
        self.assertIsInstance(win.paramBar, ScrollArea)
        self.assertIsInstance(win.splitter, DragOnlySplitter)
        self.assertIsInstance(win.rightSplitter, DragOnlySplitter)
        self.assertIsInstance(win.codeView, PlainTextEdit)
        self.assertIsInstance(win.metaView, PlainTextEdit)
        self.assertIsInstance(win.entryList, ListWidget)

        win.resize(1280, 820)
        win.show()
        _flush()

        dark_base = semanticColor(SemanticColor.BG_BASE, widget=win)
        self.assertEqual(dark_base.alpha(), 255)
        self.assertLess(max(dark_base.red(), dark_base.green(), dark_base.blue()), 128)

        for iid in (
            "adaptive-layout/adaptive-grid-layout",
            "extra-icons/fluent-icon",
            "list-details-view",
            "top-navigation-bar",
        ):
            self.assertTrue(win.selectItem(iid), f"Failed to select {iid}")
            _flush()
            img = win.previewHolder.grab().toImage()
            self.assertLess(
                _bright_ratio_over_base(img, dark_base),
                0.08,
                f"{iid} still has bright white area in dark mode",
            )

        win.close()
        win.deleteLater()

    def test_dark_bright_ratio_alpha_compositing_counterexamples(self):
        setTheme(Theme.DARK, save=False)
        dark_base = semanticColor(SemanticColor.BG_BASE)
        self.assertEqual(dark_base.alpha(), 255)
        self.assertLess(max(dark_base.red(), dark_base.green(), dark_base.blue()), 128)

        for fmt in (QImage.Format.Format_ARGB32_Premultiplied, QImage.Format.Format_ARGB32):
            for dpr in (1.0, 2.0, 4.0):
                translucent_white = QImage(120, 120, fmt)
                translucent_white.setDevicePixelRatio(dpr)
                translucent_white.fill(QColor(255, 255, 255, 13))
                self.assertEqual(
                    _bright_ratio_over_base(translucent_white, dark_base),
                    0.0,
                    f"Translucent Mica overlay should be 0.0 for {fmt} dpr={dpr}",
                )

                opaque_white = QImage(120, 120, fmt)
                opaque_white.setDevicePixelRatio(dpr)
                opaque_white.fill(QColor(255, 255, 255, 255))
                self.assertEqual(
                    _bright_ratio_over_base(opaque_white, dark_base),
                    1.0,
                    f"Opaque white background must be 1.0 for {fmt} dpr={dpr}",
                )


if __name__ == "__main__":
    unittest.main()
