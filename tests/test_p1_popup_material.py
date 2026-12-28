# coding:utf-8
"""Stage 4 P1 Popup & AcrylicBrush regression tests.

Covers:
- Safe host-scope sampling (forbidding desktop / other-window grabWindow(0))
- Sensitive area, GPU/WebEngine surface, nested acrylic, and self exclusion
- DPR physical capture, blur margin cropping, uniform background glare suppression
- Async blur on bounded daemon workers, bounded LRU QImage cache, host-token eviction
- Scroll cache reuse, destruction safety, missing-dependency fallback
- Real fl-surface common.material_surface integration (allow + disable paths)
- Regular popups (RoundMenu, ComboBox, CompleterMenu, Flyout, ToolTip, MessageBox, Dialog)
- 100-round open/close stress test + temporary screenshot export
"""

import ctypes
import gc
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QEvent, Qt, QPoint, QRect, QSize, QStringListModel
from PySide6.QtGui import QAction, QColor, QImage, QPainter, QPixmap, QScreen
from PySide6.QtWidgets import (
    QApplication,
    QCompleter,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

import qfluentwidgets
from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.dialog_box.dialog import Dialog, MessageBox
from qfluentwidgets.components.material import (
    AcrylicComboBox,
    AcrylicFlyout,
    AcrylicFlyoutView,
    AcrylicLineEdit,
    AcrylicMenu,
    AcrylicToolTip,
    AcrylicWidget,
)
from qfluentwidgets.components.material.acrylic_menu import (
    AcrylicCompleterMenu,
    AcrylicSystemTrayMenu,
)
from qfluentwidgets.components.widgets import acrylic_label as al
from qfluentwidgets.components.widgets.acrylic_label import AcrylicBrush, AcrylicLabel
from qfluentwidgets.components.widgets.combo_box import ComboBox
from qfluentwidgets.components.widgets.flyout import Flyout, FlyoutAnimationType, FlyoutView
from qfluentwidgets.components.widgets.line_edit import LineEdit, PasswordLineEdit
from qfluentwidgets.components.widgets.menu import MenuAnimationType, RoundMenu
from qfluentwidgets.components.widgets.tool_tip import ToolTip

FL_SURFACE_COMMON = (
    REPO_ROOT.parent / "fl-surface" / "qfluentwidgets" / "common"
)


def _app() -> QApplication:
    inst = QApplication.instance()
    if inst is None:
        inst = QApplication([])
    return inst


def _flush(rounds: int = 3):
    app = _app()
    for _ in range(rounds):
        app.processEvents()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def _gdi_object_count() -> int:
    if sys.platform != "win32":
        return 0
    try:
        hproc = ctypes.windll.kernel32.GetCurrentProcess()
        return int(ctypes.windll.user32.GetGuiResources(hproc, 0))
    except Exception:
        return 0


class _StripedHostWindow(QWidget):
    """Host window painted with high-contrast color bands for sampling verification."""

    def __init__(self, width=420, height=300, uniform_color: QColor = None):
        super().__init__()
        self._uniform_color = uniform_color
        self.resize(width, height)
        self.move(60, 60)

    def paintEvent(self, e):
        p = QPainter(self)
        if self._uniform_color is not None:
            p.fillRect(self.rect(), self._uniform_color)
        else:
            w, h = self.width(), self.height()
            p.fillRect(0, 0, w // 2, h // 2, QColor(220, 40, 40))
            p.fillRect(w // 2, 0, w - w // 2, h // 2, QColor(30, 180, 70))
            p.fillRect(0, h // 2, w // 2, h - h // 2, QColor(40, 100, 230))
            p.fillRect(w // 2, h // 2, w - w // 2, h - h // 2, QColor(235, 195, 30))
        p.end()


class _DemoAcrylicPanel(AcrylicWidget, QWidget):
    """Concrete in-window AcrylicWidget panel."""

    def __init__(self, parent=None):
        self.hide_count = 0
        self.show_count = 0
        super().__init__(parent=parent)

    def hideEvent(self, e):
        self.hide_count += 1
        super().hideEvent(e)

    def showEvent(self, e):
        self.show_count += 1
        super().showEvent(e)


class _FakeWebEngineView(QWidget):
    """Simulates a GPU/WebEngine viewport without importing QtWebEngineWidgets."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.render_called = False

    def paintEvent(self, e):
        self.render_called = True
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(255, 0, 255))
        p.end()


class _MaterialSurfaceLoader:
    """Context manager to load real fl-surface common/material_surface.py via __path__."""

    def __init__(self):
        self._added = False
        self._prev_mod = None
        self.loaded_real = False
        self.module = None

    def __enter__(self):
        import qfluentwidgets.common as common_pkg

        self._prev_mod = sys.modules.get("qfluentwidgets.common.material_surface")
        try:
            self.module = importlib.import_module("qfluentwidgets.common.material_surface")
            self.loaded_real = True
            return self
        except (ImportError, ModuleNotFoundError):
            pass

        ms_file = FL_SURFACE_COMMON / "material_surface.py"
        if ms_file.is_file():
            path_str = str(FL_SURFACE_COMMON)
            if path_str not in common_pkg.__path__:
                common_pkg.__path__.append(path_str)
                self._added = True
            sys.modules.pop("qfluentwidgets.common.material_surface", None)
            importlib.invalidate_caches()
            self.module = importlib.import_module("qfluentwidgets.common.material_surface")
            self.loaded_real = True
        else:
            # Fallback contract stub if sibling worktree file is absent
            stub = _make_contract_material_surface_stub()
            sys.modules["qfluentwidgets.common.material_surface"] = stub
            self.module = stub
            self.loaded_real = False
        return self

    def __exit__(self, exc_type, exc, tb):
        import qfluentwidgets.common as common_pkg

        if self._added:
            path_str = str(FL_SURFACE_COMMON)
            if path_str in common_pkg.__path__:
                common_pkg.__path__.remove(path_str)
        if self._prev_mod is None:
            sys.modules.pop("qfluentwidgets.common.material_surface", None)
        else:
            sys.modules["qfluentwidgets.common.material_surface"] = self._prev_mod
        importlib.invalidate_caches()


def _make_contract_material_surface_stub():
    import types

    mod = types.ModuleType("qfluentwidgets.common.material_surface")

    def _eff(widget):
        cur = widget
        while cur is not None:
            val = cur.property("fluentMaterial")
            if isinstance(val, str) and val.strip():
                return val.strip().lower()
            if cur.isWindow():
                break
            cur = cur.parentWidget()
        return "solid"

    def effects_allowed(widget=None):
        if widget is not None and widget.property("fluentEffectsAllowed") is False:
            return False
        return _eff(widget) in ("mica", "mica_alt", "acrylic")

    def surface_color(widget=None, role="popup", state="normal"):
        mat = _eff(widget)
        if mat == "high_contrast":
            return QColor(0, 0, 0, 255)
        if mat == "solid":
            return QColor(44, 44, 44, 255)
        if role == "base":
            return QColor(0, 0, 0, 0)
        return QColor(44, 44, 44, 217)

    mod.effects_allowed = effects_allowed
    mod.surface_color = surface_color
    return mod


class TestP1AcrylicBrushSafety(unittest.TestCase):
    """Verify Doc 5.1 safety, DPR, async blur, cache bounds, and degradation."""

    @classmethod
    def setUpClass(cls):
        _app()
        setTheme(Theme.DARK, save=False)

    def setUp(self):
        AcrylicBrush.clearCache()
        AcrylicBrush.configureCache(maxEntries=32, maxBytes=16 * 1024 * 1024)

    def tearDown(self):
        AcrylicBrush.clearCache()
        _flush()

    def test_01_forbids_desktop_grab_window_in_source_and_runtime(self):
        # Static guard: no grabWindow calls remain in acrylic_label.py or components/material
        al_src = (REPO_ROOT / "qfluentwidgets" / "components" / "widgets" / "acrylic_label.py").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("grabWindow(", al_src)
        for p in (REPO_ROOT / "qfluentwidgets" / "components" / "material").glob("*.py"):
            self.assertNotIn("grabWindow(", p.read_text(encoding="utf-8"), msg=str(p))

        # Runtime guard: QScreen.grabWindow must never be called
        host = _StripedHostWindow()
        host.setProperty("fluentMaterial", "acrylic")
        host.show()
        _flush()

        menu = AcrylicMenu(parent=host)
        menu.addAction(QAction("Open", menu))
        tray = AcrylicSystemTrayMenu()  # unparented -> no host -> must NOT grab desktop
        tray.addAction(QAction("Quit", tray))

        with mock.patch.object(QScreen, "grabWindow", side_effect=AssertionError("Desktop grab forbidden!")):
            pos = host.mapToGlobal(QPoint(80, 60))
            menu.exec(pos, ani=False)
            self.assertTrue(menu.view.acrylicBrush.waitForBlur(3000))
            _flush()

            tray.show()
            _flush()
            self.assertTrue(tray.view.acrylicBrush.isFallback)
            self.assertEqual(tray.view.acrylicBrush.fallbackReason, "no_host")

        menu.close()
        tray.close()
        host.close()

    def test_02_safe_host_sampling_blur_dpr_and_out_of_host_fallback(self):
        host = _StripedHostWindow(400, 300)
        host.setProperty("fluentMaterial", "acrylic")
        host.show()
        _flush()

        popup = QWidget(host, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        popup.resize(160, 120)
        brush = AcrylicBrush(popup, blurRadius=12)
        brush.setHostWidget(host)

        # Sample center of 4-quadrant striped host (async blur)
        center_global = QRect(host.mapToGlobal(QPoint(120, 90)), QSize(160, 120))
        brush.grabImage(center_global, host=host, asyncBlur=True)
        self.assertTrue(brush.waitForBlur(3000))
        self.assertFalse(brush.isFallback)
        self.assertIsNone(brush.fallbackReason)
        self.assertFalse(brush.image.isNull())
        self.assertTrue(brush._hasVisibleTexture)

        # Verify painting into offscreen QImage succeeds without error
        out = QImage(160, 120, QImage.Format.Format_ARGB32_Premultiplied)
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        brush.paint(p)
        p.end()
        self.assertGreater(out.pixelColor(80, 60).alpha(), 150)

        # DPR=2.0 physical capture path
        with mock.patch.object(host, "devicePixelRatioF", return_value=2.0):
            brush.invalidateCache()
            brush.grabImage(center_global, host=host, asyncBlur=False)
            self.assertFalse(brush.isFallback)
            self.assertFalse(brush.image.isNull())
            self.assertAlmostEqual(brush.image.devicePixelRatio(), 2.0, places=1)

        # Completely outside host -> forbidden from grabbing desktop -> high-opacity fallback
        outside_rect = QRect(host.mapToGlobal(QPoint(900, 900)), QSize(120, 80))
        brush.grabImage(outside_rect, host=host, asyncBlur=False)
        self.assertTrue(brush.isFallback)
        self.assertEqual(brush.fallbackReason, "out_of_host")

        popup.close()
        host.close()

    def test_03_uniform_background_suppresses_glare_and_noise(self):
        host = _StripedHostWindow(320, 220, uniform_color=QColor(52, 60, 72))
        host.setProperty("fluentMaterial", "acrylic")
        host.show()
        _flush()

        popup = QWidget(host, Qt.WindowType.Popup)
        popup.resize(120, 80)
        brush = AcrylicBrush(popup, blurRadius=14)
        brush.grabImage(QRect(host.mapToGlobal(QPoint(40, 40)), QSize(120, 80)), host=host)
        self.assertFalse(brush.isFallback)
        self.assertFalse(brush._hasVisibleTexture)
        self.assertFalse(brush.image.isNull())

        popup.close()
        host.close()

    def test_04_protects_sensitive_password_gpu_nested_and_self(self):
        host = _StripedHostWindow(500, 360)
        host.setProperty("fluentMaterial", "acrylic")

        pwd = PasswordLineEdit(host)
        pwd.setGeometry(20, 20, 180, 36)
        pwd.setText("SuperSecret123!")

        gpu = _FakeWebEngineView(host)
        gpu.setGeometry(260, 20, 180, 120)

        sibling_acrylic = _DemoAcrylicPanel(host)
        sibling_acrylic.setGeometry(260, 180, 180, 120)

        # In-window overlay panel positioned over clean lower-left quadrant (no sensitive/gpu/nested)
        panel = _DemoAcrylicPanel(host)
        panel.setGeometry(20, 180, 180, 120)
        panel.setStyleSheet("background-color: rgb(255, 0, 255);")

        host.show()
        _flush()

        popup = QWidget(host, Qt.WindowType.Popup)
        popup.resize(140, 90)
        brush = AcrylicBrush(popup, blurRadius=10)

        # 1) Overlapping password input -> sensitive_area fallback, opaque fill
        pwd_rect = QRect(host.mapToGlobal(QPoint(30, 15)), QSize(140, 60))
        brush.grabImage(pwd_rect, host=host, asyncBlur=False)
        self.assertTrue(brush.isFallback)
        self.assertEqual(brush.fallbackReason, "sensitive_area")
        self.assertEqual(brush._fallbackFillColor().alpha(), 255)

        # 2) Overlapping GPU / WebEngine surface -> gpu_surface fallback, GPU widget NOT rendered
        gpu.render_called = False
        gpu_rect = QRect(host.mapToGlobal(QPoint(270, 30)), QSize(140, 90))
        brush.grabImage(gpu_rect, host=host, asyncBlur=False)
        self.assertTrue(brush.isFallback)
        self.assertEqual(brush.fallbackReason, "gpu_surface")
        self.assertFalse(gpu.render_called)

        # 3) Overlapping sibling acrylic surface -> nested_acrylic fallback
        nested_rect = QRect(host.mapToGlobal(QPoint(270, 190)), QSize(140, 90))
        brush.grabImage(nested_rect, host=host, asyncBlur=False)
        self.assertTrue(brush.isFallback)
        self.assertEqual(brush.fallbackReason, "nested_acrylic")

        # 4) Nested child AcrylicWidget inside another AcrylicWidget -> nested_acrylic fallback
        child_nested = _DemoAcrylicPanel(sibling_acrylic)
        child_nested.setGeometry(10, 10, 60, 60)
        child_nested.show()
        child_nested.acrylicBrush.grabImage(
            QRect(host.mapToGlobal(QPoint(280, 200)), QSize(60, 60)),
            host=host,
            asyncBlur=False,
        )
        self.assertTrue(child_nested.acrylicBrush.isFallback)
        self.assertEqual(child_nested.acrylicBrush.fallbackReason, "nested_acrylic")

        # 5) Self exclusion: panel samples host underneath without hiding/showing itself or capturing magenta
        hides_before = panel.hide_count
        shows_before = panel.show_count
        panel_rect = QRect(panel.mapToGlobal(QPoint(0, 0)), panel.size())
        panel.acrylicBrush.grabImage(panel_rect, host=host, asyncBlur=False)
        self.assertFalse(panel.acrylicBrush.isFallback)
        self.assertEqual(panel.hide_count, hides_before)
        self.assertEqual(panel.show_count, shows_before)
        # Underlying lower-left quadrant is blue (40,100,230), NOT magenta (255,0,255)
        sampled = panel.acrylicBrush.image.toImage().pixelColor(
            panel.acrylicBrush.image.width() // 2,
            panel.acrylicBrush.image.height() // 2,
        )
        self.assertLess(sampled.red(), 120)
        self.assertGreater(sampled.blue(), 150)

        # 6) Targeting self as host -> self_target fallback
        panel.acrylicBrush.grabImage(panel_rect, host=panel, asyncBlur=False)
        self.assertTrue(panel.acrylicBrush.isFallback)
        self.assertEqual(panel.acrylicBrush.fallbackReason, "self_target")

        popup.close()
        host.close()

    def test_05_bounded_cache_host_token_eviction_and_scroll_reuse(self):
        AcrylicBrush.configureCache(maxEntries=4, maxBytes=1024 * 1024)
        host = _StripedHostWindow(400, 300)
        host.setProperty("fluentMaterial", "acrylic")
        host.show()
        _flush()

        popup = QWidget(host, Qt.WindowType.Popup)
        popup.resize(80, 80)
        brush = AcrylicBrush(popup, blurRadius=8)

        # Populate 8 distinct rects -> cache must stay <= 4 entries
        for i in range(8):
            r = QRect(host.mapToGlobal(QPoint(100 + i * 8, 80 + i * 6)), QSize(80, 80))
            brush.grabImage(r, host=host, asyncBlur=False)
            self.assertFalse(brush.isFallback)

        stats = AcrylicBrush.cacheStats()
        self.assertLessEqual(stats["entries"], 4)
        self.assertLessEqual(stats["bytes"], 1024 * 1024)

        # Re-sampling the exact last rect hits cache synchronously
        hits_before = AcrylicBrush.cacheStats()["hits"]
        last_rect = QRect(host.mapToGlobal(QPoint(100 + 7 * 8, 80 + 7 * 6)), QSize(80, 80))
        brush.grabImage(last_rect, host=host, asyncBlur=True)
        self.assertGreater(AcrylicBrush.cacheStats()["hits"], hits_before)

        # Scroll cache reuse: while scrolling, grabImage keeps current image without re-sampling
        saved_img = brush.image
        brush.beginScroll()
        with mock.patch.object(al, "_render_host_region_excluding", side_effect=AssertionError("Should reuse cache during scroll")):
            brush.grabImage(QRect(host.mapToGlobal(QPoint(120, 90)), QSize(80, 80)), host=host)
        self.assertIs(brush.image, saved_img)
        brush.endScroll()
        self.assertTrue(brush.waitForBlur(3000))

        # Host token eviction: destroying host evicts all its cache entries and next host gets fresh token
        tok1 = al._host_cache_token(host)
        popup.close()
        popup.deleteLater()
        host.close()
        host.deleteLater()
        _flush(5)
        gc.collect()
        self.assertEqual(AcrylicBrush.cacheStats()["entries"], 0)

        host2 = _StripedHostWindow(400, 300)
        tok2 = al._host_cache_token(host2)
        self.assertGreater(tok2, tok1)
        host2.close()

    def test_06_async_blur_destruction_safety_and_missing_deps_fallback(self):
        host = _StripedHostWindow(360, 260)
        host.setProperty("fluentMaterial", "acrylic")
        host.show()
        _flush()

        # 1) Destroy widget while async blur is in-flight -> no crash or RuntimeError
        entered = threading.Event()
        release = threading.Event()
        orig_blur = al._gaussianBlurImage

        def _slow_blur(img, radius, bright=1.0, size=None):
            entered.set()
            release.wait(timeout=5)
            return orig_blur(img, radius, bright, size)

        temp_popup = QWidget(host, Qt.WindowType.Popup)
        temp_popup.resize(120, 100)
        temp_brush = AcrylicBrush(temp_popup, blurRadius=10)

        with mock.patch.object(al, "_gaussianBlurImage", side_effect=_slow_blur):
            r = QRect(host.mapToGlobal(QPoint(120, 80)), QSize(120, 100))
            temp_brush.grabImage(r, host=host, asyncBlur=True)
            self.assertTrue(entered.wait(timeout=5))
            temp_popup.close()
            temp_popup.deleteLater()
            _flush()
            release.set()
            temp_brush.waitForBlur(3000)
            _flush()
        self.assertTrue(temp_brush._disposed)

        # 2) Missing dependencies in isolated subprocess -> blur_unavailable high-opacity fallback
        code = (
            "import json, os, sys\n"
            "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
            "sys.modules['numpy'] = None\n"
            "sys.modules['PIL'] = None\n"
            "sys.modules['scipy'] = None\n"
            "from PySide6.QtCore import Qt, QPoint, QRect, QSize\n"
            "from PySide6.QtGui import QImage, QPainter\n"
            "from PySide6.QtWidgets import QApplication, QWidget\n"
            "from qfluentwidgets.components.widgets.acrylic_label import AcrylicBrush\n"
            "app = QApplication([])\n"
            "host = QWidget(); host.resize(300, 200); host.setProperty('fluentMaterial', 'acrylic'); host.show()\n"
            "app.processEvents()\n"
            "popup = QWidget(host, Qt.WindowType.Popup); popup.resize(100, 80)\n"
            "b = AcrylicBrush(popup, 12)\n"
            "b.grabImage(QRect(host.mapToGlobal(QPoint(50, 50)), QSize(100, 80)), host=host)\n"
            "img = QImage(100, 80, QImage.Format.Format_ARGB32_Premultiplied)\n"
            "p = QPainter(img); b.paint(p); p.end()\n"
            "print(json.dumps({'fallback': b.isFallback, 'reason': b.fallbackReason, 'alpha': img.pixelColor(50, 40).alpha()}))\n"
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO_ROOT)
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        info = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertTrue(info["fallback"])
        self.assertEqual(info["reason"], "blur_unavailable")
        self.assertEqual(info["alpha"], 255)

        host.close()


class TestP1RealMaterialSurfaceIntegration(unittest.TestCase):
    """Verify allow + disable paths against real fl-surface material_surface.py (or contract stub)."""

    @classmethod
    def setUpClass(cls):
        _app()
        setTheme(Theme.DARK, save=False)

    def tearDown(self):
        AcrylicBrush.clearCache()
        _flush()

    def test_01_real_material_surface_allow_and_disable_paths_for_independent_popups(self):
        with _MaterialSurfaceLoader() as loader:
            ms = loader.module
            host = _StripedHostWindow(460, 340)
            host.show()
            _flush()

            # A) Host fluentMaterial = "acrylic" -> independent popups WITHOUT own fluentMaterial MUST allow blur!
            host.setProperty("fluentMaterial", "acrylic")
            self.assertTrue(ms.effects_allowed(host))

            # Independent AcrylicMenu
            amenu = AcrylicMenu(parent=host)
            amenu.addAction(QAction("Item A", amenu))
            amenu.addAction(QAction("Item B", amenu))
            amenu.exec(host.mapToGlobal(QPoint(140, 100)), ani=False)
            self.assertTrue(amenu.view.acrylicBrush.waitForBlur(3000))
            self.assertTrue(amenu.view.acrylicBrush.isBlurEnabled())
            self.assertFalse(amenu.view.acrylicBrush.isFallback)
            self.assertFalse(amenu.view.acrylicBrush.image.isNull())
            amenu.close()

            # Independent AcrylicFlyout (via target without explicit parent!)
            btn = QWidget(host)
            btn.setGeometry(160, 120, 60, 32)
            btn.show()
            afly = AcrylicFlyout.create(
                title="Acrylic Flyout",
                content="Blurs host stripes safely",
                target=btn,
                aniType=FlyoutAnimationType.NONE,
                isDeleteOnClose=False,
            )
            self.assertTrue(afly.view.acrylicBrush.waitForBlur(3000))
            self.assertTrue(afly.view.acrylicBrush.isBlurEnabled())
            self.assertFalse(afly.view.acrylicBrush.isFallback)
            afly.close()

            # Independent AcrylicToolTip
            atip = AcrylicToolTip("Fluent tip", host)
            atip.move(host.mapToGlobal(QPoint(140, 100)))
            atip.show()
            self.assertTrue(atip.container.acrylicBrush.waitForBlur(3000))
            self.assertTrue(atip.container.acrylicBrush.isBlurEnabled())
            self.assertFalse(atip.container.acrylicBrush.isFallback)
            atip.hide()

            # Independent AcrylicCompleterMenu (CompleterMenu has parent=None, anchored via lineEdit!)
            ale = AcrylicLineEdit(host)
            ale.setGeometry(120, 100, 180, 32)
            ale.show()
            completer = QCompleter(["alpha", "beta", "gamma"], ale)
            ale.setCompleter(completer)
            cmenu = ale._completerMenu
            cmenu.setItems(["alpha", "beta"])
            cmenu.exec(host.mapToGlobal(QPoint(120, 136)), ani=False)
            self.assertTrue(cmenu.view.acrylicBrush.waitForBlur(3000))
            self.assertTrue(cmenu.view.acrylicBrush.isBlurEnabled())
            self.assertFalse(cmenu.view.acrylicBrush.isFallback)
            cmenu.close()

            # B) Host fluentMaterial = "solid" -> independent popups MUST disable blur!
            host.setProperty("fluentMaterial", "solid")
            self.assertFalse(ms.effects_allowed(host))

            amenu_solid = AcrylicMenu(parent=host)
            amenu_solid.addAction(QAction("Solid Item", amenu_solid))
            amenu_solid.exec(host.mapToGlobal(QPoint(140, 100)), ani=False)
            self.assertFalse(amenu_solid.view.acrylicBrush.isBlurEnabled())
            self.assertTrue(amenu_solid.view.acrylicBrush.isFallback)
            self.assertEqual(amenu_solid.view.acrylicBrush.fallbackReason, "effects_disabled")
            self.assertTrue(amenu_solid.view.acrylicBrush.image.isNull())
            amenu_solid.close()

            # Reused AcrylicToolTip must dynamically see host switched to solid!
            atip.show()
            self.assertFalse(atip.container.acrylicBrush.isBlurEnabled())
            self.assertTrue(atip.container.acrylicBrush.isFallback)
            self.assertEqual(atip.container.acrylicBrush.fallbackReason, "effects_disabled")
            atip.hide()

            # C) Host fluentMaterial = "high_contrast" -> disable blur & crisp opaque surface
            host.setProperty("fluentMaterial", "high_contrast")
            self.assertFalse(ms.effects_allowed(host))

            atip.show()
            self.assertFalse(atip.container.acrylicBrush.isBlurEnabled())
            self.assertTrue(atip.container.acrylicBrush.isFallback)
            self.assertEqual(atip.container.acrylicBrush.fallbackReason, "high_contrast")
            atip.hide()

            # D) Host fluentEffectsAllowed = False under acrylic -> still disables blur!
            host.setProperty("fluentMaterial", "acrylic")
            host.setProperty("fluentEffectsAllowed", False)
            self.assertFalse(ms.effects_allowed(host))
            atip.show()
            self.assertFalse(atip.container.acrylicBrush.isBlurEnabled())
            self.assertTrue(atip.container.acrylicBrush.isFallback)
            atip.hide()

            # E) Host fluentMaterial unset (None) -> real material_surface defaults conservatively to solid
            host.setProperty("fluentEffectsAllowed", None)
            host.setProperty("fluentMaterial", None)
            self.assertFalse(ms.effects_allowed(host))
            atip.show()
            self.assertFalse(atip.container.acrylicBrush.isBlurEnabled())
            self.assertTrue(atip.container.acrylicBrush.isFallback)
            atip.hide()

            # Clean up
            afly.deleteLater()
            atip.deleteLater()
            host.close()

    def test_02_regular_popups_reuse_material_surface_across_modes(self):
        with _MaterialSurfaceLoader() as loader:
            ms = loader.module
            host = _StripedHostWindow(480, 360)
            host.show()
            _flush()

            for mode in ("acrylic", "solid", "high_contrast"):
                host.setProperty("fluentMaterial", mode)
                expected_bg = QColor(ms.surface_color(host, "popup"))
                expected_bg.setAlpha(255)
                expected_fx = bool(ms.effects_allowed(host))

                # 1) RoundMenu
                rmenu = RoundMenu(parent=host)
                rmenu.addAction(QAction("Copy", rmenu))
                rmenu.exec(host.mapToGlobal(QPoint(100, 100)), ani=False)
                self.assertEqual(rmenu._popupSurfaceColor.rgb(), expected_bg.rgb())
                self.assertEqual(rmenu._popupEffectsAllowed, expected_fx)
                self.assertEqual(rmenu.shadowEffect.isEnabled(), mode != "high_contrast")
                rmenu.close()

                # 2) ComboBox + ComboBoxMenu
                combo = ComboBox(host)
                combo.addItems(["Alpha", "Beta", "Gamma"])
                combo.move(40, 40)
                combo.show()
                combo._showComboMenu()
                self.assertIsNotNone(combo.dropMenu)
                self.assertEqual(combo.dropMenu._popupSurfaceColor.rgb(), expected_bg.rgb())
                self.assertEqual(combo.dropMenu._popupEffectsAllowed, expected_fx)
                combo._closeComboMenu()
                combo.deleteLater()

                # 3) Flyout + FlyoutView
                fview = FlyoutView("Title", "Body content")
                fly = Flyout.make(
                    fview,
                    target=host.mapToGlobal(QPoint(120, 120)),
                    parent=host,
                    aniType=FlyoutAnimationType.NONE,
                    isDeleteOnClose=False,
                )
                self.assertEqual(fly._popupSurfaceColor.rgb(), expected_bg.rgb())
                self.assertEqual(fly._popupEffectsAllowed, expected_fx)
                self.assertEqual(fview.backgroundColor().rgb(), expected_bg.rgb())
                self.assertEqual(fly.shadowEffect.isEnabled(), mode != "high_contrast")
                fly.close()
                fly.deleteLater()

                # 4) ToolTip
                tip = ToolTip("Regular tip", host)
                tip.show()
                self.assertEqual(tip._popupSurfaceColor.rgb(), expected_bg.rgb())
                self.assertEqual(tip._popupEffectsAllowed, expected_fx)
                self.assertEqual(tip.shadowEffect.isEnabled(), mode != "high_contrast")
                tip.hide()
                tip.deleteLater()

                # 5) MessageBox (MaskDialogBase)
                mbox = MessageBox("Confirm", "Proceed with action?", host)
                mbox.show()
                self.assertEqual(mbox._popupSurfaceColor.rgb(), expected_bg.rgb())
                self.assertEqual(mbox._popupEffectsAllowed, expected_fx)
                mbox.hide()
                mbox.done(0)
                mbox.deleteLater()

                # 6) Dialog (FramelessDialog)
                dlg = Dialog("Info", "Dialog body", host)
                dlg.show()
                self.assertEqual(dlg._popupSurfaceColor.rgb(), expected_bg.rgb())
                self.assertEqual(dlg._popupEffectsAllowed, expected_fx)
                dlg.hide()
                dlg.close()
                dlg.deleteLater()

                _flush()

            host.close()


class TestP1StressAndScreenshots(unittest.TestCase):
    """100-round open/close stability test + representative temporary screenshots."""

    @classmethod
    def setUpClass(cls):
        _app()

    def test_01_100_round_open_close_stress_bounded_cache_threads_and_widgets(self):
        AcrylicBrush.clearCache()
        AcrylicBrush.configureCache(maxEntries=16, maxBytes=4 * 1024 * 1024)

        with _MaterialSurfaceLoader():
            host = _StripedHostWindow(460, 320)
            host.setProperty("fluentMaterial", "acrylic")
            combo = ComboBox(host)
            combo.addItems(["One", "Two", "Three"])
            combo.setGeometry(40, 40, 140, 32)
            host.show()
            _flush()

            gdi_before = _gdi_object_count()
            top_before = len(QApplication.topLevelWidgets())

            for i in range(100):
                # Rotate across representative popup types every round
                offset = QPoint(60 + (i % 15) * 10, 60 + (i % 10) * 10)
                gpos = host.mapToGlobal(offset)

                amenu = AcrylicMenu(parent=host)
                amenu.addAction(QAction(f"Action {i}", amenu))
                amenu.exec(gpos, ani=False)
                if i % 10 == 0:
                    amenu.view.acrylicBrush.waitForBlur(2000)
                amenu.close()
                amenu.deleteLater()

                if i % 4 == 0:
                    combo._toggleComboMenu()
                    combo._closeComboMenu()
                elif i % 4 == 1:
                    fview = FlyoutView(f"Fly {i}", "Detail")
                    fly = Flyout.make(
                        fview,
                        target=gpos,
                        parent=host,
                        aniType=FlyoutAnimationType.NONE,
                        isDeleteOnClose=True,
                    )
                    fly.close()
                elif i % 4 == 2:
                    tip = ToolTip(f"Tip {i}", host)
                    tip.move(gpos)
                    tip.show()
                    tip.hide()
                    tip.deleteLater()
                else:
                    mbox = MessageBox(f"Title {i}", "Body", host)
                    mbox.show()
                    mbox.hide()
                    mbox.done(0)
                    mbox.deleteLater()

                if i % 10 == 9:
                    _flush(2)

            _flush(6)
            gc.collect()
            _flush(3)

            stats = AcrylicBrush.cacheStats()
            self.assertLessEqual(stats["entries"], 16)
            self.assertLessEqual(stats["bytes"], 4 * 1024 * 1024)
            self.assertLessEqual(AcrylicBrush.workerThreadCount(), 2)

            top_after = len(QApplication.topLevelWidgets())
            self.assertLessEqual(top_after, top_before + 6, f"Top-level widget leak: {top_before} -> {top_after}")

            gdi_after = _gdi_object_count()
            if gdi_before > 0 and gdi_after > 0:
                self.assertLess(gdi_after - gdi_before, 200, f"GDI growth too high: {gdi_before} -> {gdi_after}")

            host.close()
            host.deleteLater()
            _flush(4)

    def test_02_capture_representative_popup_screenshots_in_temp_dir(self):
        out_dir = Path(tempfile.gettempdir()) / "qfw_p1_popup_screenshots"
        out_dir.mkdir(parents=True, exist_ok=True)
        saved = []

        with _MaterialSurfaceLoader():
            for theme_name, theme_enum in (("light", Theme.LIGHT), ("dark", Theme.DARK)):
                setTheme(theme_enum, save=False)
                for mode in ("acrylic", "solid", "high_contrast"):
                    host = _StripedHostWindow(440, 300)
                    host.setProperty("fluentMaterial", mode)
                    host.show()
                    _flush()

                    # AcrylicMenu screenshot
                    amenu = AcrylicMenu(parent=host)
                    amenu.addActions([
                        QAction("New File", amenu),
                        QAction("Save As", amenu),
                        QAction("Preferences", amenu),
                    ])
                    amenu.exec(host.mapToGlobal(QPoint(100, 70)), ani=False)
                    amenu.view.acrylicBrush.waitForBlur(3000)
                    _flush()
                    p_menu = out_dir / f"acrylic_menu_{theme_name}_{mode}.png"
                    self.assertTrue(amenu.grab().save(str(p_menu)))
                    saved.append(p_menu)
                    amenu.close()
                    amenu.deleteLater()

                    # AcrylicFlyout screenshot
                    afly = AcrylicFlyout.create(
                        title=f"Flyout ({mode})",
                        content="Popup surface sample",
                        target=host.mapToGlobal(QPoint(110, 90)),
                        parent=host,
                        aniType=FlyoutAnimationType.NONE,
                        isDeleteOnClose=False,
                    )
                    afly.view.acrylicBrush.waitForBlur(3000)
                    _flush()
                    p_fly = out_dir / f"acrylic_flyout_{theme_name}_{mode}.png"
                    self.assertTrue(afly.grab().save(str(p_fly)))
                    saved.append(p_fly)
                    afly.close()
                    afly.deleteLater()

                    # Regular RoundMenu + MessageBox in dark/light solid & high_contrast
                    if mode in ("solid", "high_contrast"):
                        mbox = MessageBox(f"Dialog ({mode})", "Readable modal panel", host)
                        mbox.show()
                        _flush()
                        p_dlg = out_dir / f"message_box_{theme_name}_{mode}.png"
                        self.assertTrue(mbox.grab().save(str(p_dlg)))
                        saved.append(p_dlg)
                        mbox.hide()
                        mbox.done(0)
                        mbox.deleteLater()

                    host.close()
                    host.deleteLater()
                    _flush()

        setTheme(Theme.DARK, save=False)
        self.assertGreaterEqual(len(saved), 16)
        for fp in saved:
            self.assertTrue(fp.is_file() and fp.stat().st_size > 0, msg=str(fp))


if __name__ == "__main__":
    print(f"qfluentwidgets.__file__ = {qfluentwidgets.__file__}")
    unittest.main(verbosity=2)
