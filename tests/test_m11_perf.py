# coding:utf-8
"""Comprehensive regression tests for M11 (benchmark, lazy imports, QSS/SVG caches, Gallery lifecycle)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import warnings
from pathlib import Path
from unittest import mock

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QWidget
from shiboken6 import isValid


REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _flush():
    app = _app()
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _run_fresh_python(code: str, env_extra: dict | None = None) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONPATH"] = str(REPO_ROOT)
    env["PYTHONUTF8"] = "1"
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


class TestM11BenchmarkScript(unittest.TestCase):
    def test_benchmark_single_sample_json_schema(self):
        tmpdir = Path(tempfile.mkdtemp(prefix="m11_bench_test_"))
        out = tmpdir / "report.json"
        try:
            env = os.environ.copy()
            env["QT_QPA_PLATFORM"] = "offscreen"
            env["PYTHONPATH"] = str(REPO_ROOT)
            env["PYTHONUTF8"] = "1"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(REPO_ROOT / "scripts" / "benchmark_gallery.py"),
                    "--label",
                    "smoke",
                    "--samples",
                    "1",
                    "--theme-switches",
                    "1",
                    "--page-rounds",
                    "1",
                    "--skip-blur",
                    "--output",
                    str(out),
                ],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertTrue(out.exists())
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertIn("measurement_policy", data)
            policy = data["measurement_policy"]
            self.assertIn("DeferredDelete", policy["event_flush"])
            self.assertTrue(policy["symmetric_for_baseline"])
            self.assertEqual(
                policy["deferred_delete_flush_points"],
                [
                    "after_first_button_delete_later",
                    "before_page_switch_complete",
                    "after_window_close_before_gc",
                ],
            )
            self.assertIn("groups", data)
            self.assertIn("smoke", data["groups"])
            grp = data["groups"]["smoke"]
            self.assertEqual(grp["summary"]["sample_count"], 1)
            self.assertIn("measurement_policy", grp["samples"][0])
            self.assertEqual(grp["samples"][0]["measurement_policy"], policy)
            loaded = grp["summary"]["loaded_after_base_import"]
            self.assertFalse(loaded["numpy"])
            self.assertFalse(loaded["PIL"])
            self.assertFalse(loaded["scipy"])
            self.assertFalse(loaded["colorthief"])
            self.assertFalse(loaded["vispy"])
            self.assertFalse(loaded["PySide6.QtWebEngineWidgets"])
            from scripts.benchmark_gallery import _aggregate

            first = grp["samples"][0]
            later = dict(first, loaded_after_base_import={**loaded, "vispy": True})
            self.assertTrue(_aggregate([first, later])["loaded_after_base_import"]["vispy"])
            self.assertFalse(loaded["vispy"])
            if sys.platform == "win32":
                self.assertIsNotNone(grp["summary"]["ws_after_import_mib"]["median"])
                self.assertGreater(grp["summary"]["ws_after_import_mib"]["median"], 0)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


class TestM11LazyImageImports(unittest.TestCase):
    def test_base_import_skips_heavy_image_and_optional_stacks(self):
        code = (
            "import json, sys\n"
            "from qfluentwidgets import PushButton\n"
            "assert PushButton is not None\n"
            "heavy = {m: (m in sys.modules) for m in ("
            "'numpy', 'PIL', 'scipy', 'colorthief', 'vispy', 'PySide6.QtWebEngineWidgets'"
            ")}\n"
            "print(json.dumps(heavy))\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        heavy = json.loads(proc.stdout.strip().splitlines()[-1])
        for mod, is_loaded in heavy.items():
            self.assertFalse(is_loaded, f"Base import unexpectedly loaded {mod}")

    def test_acrylic_availability_probe_does_not_load_heavy_deps(self):
        code = (
            "import json, sys\n"
            "from qfluentwidgets.components.widgets.acrylic_label import (\n"
            "    isAcrylicAvailable, checkAcrylicAvailability\n"
            ")\n"
            "avail = checkAcrylicAvailability()\n"
            "print(json.dumps({'flag': isAcrylicAvailable, 'check': avail, "
            "'numpy': 'numpy' in sys.modules, 'PIL': 'PIL' in sys.modules, "
            "'scipy': 'scipy' in sys.modules, 'colorthief': 'colorthief' in sys.modules}))\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        info = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(info["flag"], info["check"])
        self.assertFalse(info["numpy"])
        self.assertFalse(info["PIL"])
        self.assertFalse(info["scipy"])
        self.assertFalse(info["colorthief"])

    def test_missing_dependency_degrades_gracefully_with_liber_install_hint(self):
        code = (
            "import json, sys, warnings\n"
            "from PySide6.QtWidgets import QApplication\n"
            "from PySide6.QtGui import QPixmap\n"
            "from PySide6.QtCore import Qt\n"
            "sys.modules['numpy'] = None\n"
            "sys.modules['PIL'] = None\n"
            "sys.modules['scipy'] = None\n"
            "app = QApplication([])\n"
            "from qfluentwidgets.components.widgets import acrylic_label as al\n"
            "with warnings.catch_warnings(record=True) as w:\n"
            "    warnings.simplefilter('always')\n"
            "    pm = QPixmap(32, 32)\n"
            "    pm.fill(Qt.red)\n"
            "    out = al.gaussianBlur(pm, blurRadius=5)\n"
            "    avail = al.checkAcrylicAvailability()\n"
            "    msgs = [str(x.message) for x in w]\n"
            "print(json.dumps({'avail': avail, 'flag': al.isAcrylicAvailable, "
            "'same_size': out.size() == pm.size(), 'msgs': msgs}))\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        info = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertFalse(info["avail"])
        self.assertFalse(info["flag"])
        self.assertTrue(info["same_size"])
        self.assertTrue(any("PySide6-Fluent-Widgets-Liber[full]" in m for m in info["msgs"]), info["msgs"])

    def test_init_error_not_misreported_as_not_installed(self):
        from qfluentwidgets.components.widgets import acrylic_label as al
        from qfluentwidgets.common import image_utils

        al._reset_acrylic_lazy_state_for_tests()
        try:
            with mock.patch.object(
                image_utils, "_import_gaussian_backend", side_effect=RuntimeError("boom-init")
            ):
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    pm = QPixmap(16, 16)
                    pm.fill(Qt.green)
                    out = al.gaussianBlur(pm, blurRadius=3)
                    avail = al.checkAcrylicAvailability()
                self.assertFalse(avail)
                self.assertFalse(out.isNull())
                self.assertIsInstance(al.getAcrylicLoadError(), RuntimeError)
                joined = " | ".join(str(x.message) for x in caught)
                self.assertIn("boom-init", joined)
                self.assertNotIn("pip install", joined)
        finally:
            al._reset_acrylic_lazy_state_for_tests()

    def test_first_blur_grayscale_rgba_and_dominant_color(self):
        _app()
        from qfluentwidgets.common.image_utils import DominantColor, gaussianBlur

        tmpdir = Path(tempfile.mkdtemp(prefix="m11_img_test_"))
        try:
            # RGB & RGBA QPixmap blur
            rgb = QPixmap(48, 36)
            rgb.fill(QColor(20, 120, 220))
            out_rgb = gaussianBlur(rgb, blurRadius=4, blurPicSize=(24, 18))
            self.assertFalse(out_rgb.isNull())
            self.assertEqual(out_rgb.width(), 24)
            self.assertEqual(out_rgb.height(), 18)

            rgba = QImage(32, 32, QImage.Format_ARGB32)
            rgba.fill(QColor(200, 60, 40, 128))
            out_rgba = gaussianBlur(rgba, blurRadius=2)
            self.assertFalse(out_rgba.isNull())

            # File-based grayscale & dominant color
            gray_path = tmpdir / "gray.png"
            gray_img = QImage(40, 40, QImage.Format_Grayscale8)
            gray_img.fill(180)
            self.assertTrue(gray_img.save(str(gray_path)))
            out_gray = gaussianBlur(str(gray_path), blurRadius=2)
            self.assertFalse(out_gray.isNull())

            color_path = tmpdir / "blue.png"
            c_img = QImage(64, 64, QImage.Format_RGB32)
            c_img.fill(QColor(10, 90, 230))
            self.assertTrue(c_img.save(str(color_path)))
            dom = DominantColor.getDominantColor(str(color_path))
            self.assertEqual(len(dom), 3)
            self.assertEqual(DominantColor.getDominantColor(":/fake/res.png"), (24, 24, 24))
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_concurrent_lazy_resolution_shares_single_init(self):
        from qfluentwidgets.components.widgets import acrylic_label as al
        from qfluentwidgets.common import image_utils

        al._reset_acrylic_lazy_state_for_tests()
        calls = 0
        lock = threading.Lock()
        orig = image_utils._import_gaussian_backend

        def _counting():
            nonlocal calls
            with lock:
                calls += 1
            return orig()

        try:
            with mock.patch.object(image_utils, "_import_gaussian_backend", side_effect=_counting):
                barrier = threading.Barrier(6)
                results = []

                def _worker():
                    barrier.wait()
                    results.append(al._resolve_blur_backend()[0])

                threads = [threading.Thread(target=_worker) for _ in range(6)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join(timeout=15)
            self.assertEqual(calls, 1)
            self.assertEqual(len(results), 6)
            self.assertTrue(all(r is results[0] and r is not None for r in results))
        finally:
            al._reset_acrylic_lazy_state_for_tests()

    def test_stale_blur_does_not_overwrite_newer_image(self):
        _app()
        import time
        from qfluentwidgets.components.widgets import acrylic_label as al

        tmpdir = Path(tempfile.mkdtemp(prefix="m11_blur_race_"))
        try:
            p1 = tmpdir / "first.png"
            p2 = tmpdir / "second.png"
            i1 = QImage(32, 32, QImage.Format_RGB32)
            i1.fill(QColor(255, 0, 0))
            i2 = QImage(32, 32, QImage.Format_RGB32)
            i2.fill(QColor(0, 0, 255))
            i1.save(str(p1))
            i2.save(str(p2))

            entered_first = threading.Event()
            release_first = threading.Event()

            def _slow_blur(path, *_a, **_kw):
                if str(path) == str(p1):
                    entered_first.set()
                    release_first.wait(timeout=5)
                    im = QImage(16, 16, QImage.Format_RGB32)
                    im.fill(QColor(255, 0, 0))
                    return im
                im = QImage(16, 16, QImage.Format_RGB32)
                im.fill(QColor(0, 0, 255))
                return im

            label = al.AcrylicLabel(4, QColor(0, 0, 0, 0))
            try:
                with mock.patch.object(al, "_gaussianBlurImage", side_effect=_slow_blur):
                    label.setImage(str(p1))
                    self.assertTrue(entered_first.wait(timeout=5))
                    label.setImage(str(p2))
                    release_first.set()
                    label.blurThread.wait(5000)
                    _flush()
                    px = label.blurPixmap.toImage().pixelColor(8, 8)
                    self.assertGreater(px.blue(), 200)
                    self.assertLess(px.red(), 50)
            finally:
                label.blurThread.wait(5000)
                label.deleteLater()
                _flush()
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


class TestM11QssAndSvgCaches(unittest.TestCase):
    def setUp(self):
        _app()
        from qfluentwidgets.common import style_sheet as ss
        from qfluentwidgets.common import icon as ic
        from qfluentwidgets.common import config as cfg
        from qfluentwidgets.common import design_tokens as dt

        self.ss = ss
        self.ic = ic
        self.cfg = cfg
        self.dt = dt
        self._orig_theme = cfg.qconfig.theme
        self._orig_color = QColor(cfg.qconfig.themeColor.value)
        self._orig_fonts = list(cfg.qconfig.get(cfg.qconfig.fontFamilies))
        self._orig_density = dt.density()
        ss.setStyleSheetCacheEnabled(True)
        ss.setStyleSheetDevMode(False)
        ss.configureStyleSheetCache(max_raw_entries=128, max_rendered_entries=256)
        ss.clearStyleSheetCache()
        ss.resetStyleSheetCacheStats()
        ss.resetStyleSheetRefreshStats()
        ic.setSvgCacheEnabled(True)
        ic.configureSvgCache(max_bytes=8 * 1024 * 1024, max_single_bytes=1 * 1024 * 1024)
        ic.clearSvgCache()
        ic.resetSvgCacheStats()

    def tearDown(self):
        self.cfg.qconfig.set(self.cfg.qconfig.fontFamilies, self._orig_fonts, save=False)
        self.ss.setTheme(self._orig_theme, save=False)
        self.ss.setThemeColor(self._orig_color, save=False)
        self.dt.setDensity(self._orig_density)
        self.dt.resetDesignTokens()
        self.ss.setStyleSheetDevMode(False)
        self.ss.setStyleSheetCacheEnabled(True)
        self.ss.configureStyleSheetCache(max_raw_entries=128, max_rendered_entries=256)
        self.ss.clearStyleSheetCache()
        self.ic.setSvgCacheEnabled(True)
        self.ic.configureSvgCache(max_bytes=8 * 1024 * 1024, max_single_bytes=1 * 1024 * 1024)
        self.ic.clearSvgCache()

    def test_qss_cache_exact_parity_all_stylesheets(self):
        self.ss.setStyleSheetCacheEnabled(False)
        baseline = [
            self.ss.getStyleSheet(s, t)
            for t in (self.cfg.Theme.LIGHT, self.cfg.Theme.DARK)
            for s in self.ss.FluentStyleSheet
        ]
        self.ss.setStyleSheetCacheEnabled(True)
        self.ss.clearStyleSheetCache()
        self.ss.resetStyleSheetCacheStats()
        first = [
            self.ss.getStyleSheet(s, t)
            for t in (self.cfg.Theme.LIGHT, self.cfg.Theme.DARK)
            for s in self.ss.FluentStyleSheet
        ]
        second = [
            self.ss.getStyleSheet(s, t)
            for t in (self.cfg.Theme.LIGHT, self.cfg.Theme.DARK)
            for s in self.ss.FluentStyleSheet
        ]
        self.assertEqual(baseline, first)
        self.assertEqual(baseline, second)
        stats = self.ss.styleSheetCacheStats()
        self.assertEqual(stats["rendered_misses"], len(baseline))
        self.assertEqual(stats["rendered_hits"], len(baseline))

    def test_qss_disk_files_always_bypass_cache(self):
        tmpdir = Path(tempfile.mkdtemp(prefix="m11_qss_disk_"))
        try:
            qss_file = tmpdir / "sample.qss"
            qss_file.write_text("QLabel { color: #111111; }", encoding="utf-8")
            t1 = self.ss.getStyleSheet(str(qss_file))
            qss_file.write_text("QLabel { color: #222222; }", encoding="utf-8")
            t2 = self.ss.getStyleSheet(str(qss_file))
            self.assertIn("#111111", t1)
            self.assertIn("#222222", t2)
            self.assertGreaterEqual(self.ss.styleSheetCacheStats()["bypasses"], 2)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_qss_cache_invalidates_on_theme_accent_font_density_and_tokens(self):
        sheet = self.ss.FluentStyleSheet.BUTTON
        self.ss.setTheme(self.cfg.Theme.LIGHT, save=False)
        light_qss = self.ss.getStyleSheet(sheet)
        self.ss.setTheme(self.cfg.Theme.DARK, save=False)
        dark_qss = self.ss.getStyleSheet(sheet)
        self.assertNotEqual(light_qss, dark_qss)

        self.ss.setThemeColor("#d83b01", save=False)
        orange_qss = self.ss.getStyleSheet(sheet)
        self.assertNotEqual(dark_qss, orange_qss)

        self.cfg.qconfig.set(self.cfg.qconfig.fontFamilies, ["Consolas"], save=False)
        font_qss = self.ss.getStyleSheet(sheet)
        self.assertIn("'Consolas'", font_qss)

        # Density & token override bump cache key cleanly
        self.ss.resetStyleSheetCacheStats()
        _ = self.ss.getStyleSheet(sheet)  # hit existing key
        self.assertEqual(self.ss.styleSheetCacheStats()["rendered_hits"], 1)
        self.dt.setDensity(self.dt.DensityMode.COMPACT)
        _ = self.ss.getStyleSheet(sheet)  # miss #1
        self.dt.setMetricOverride("controlRadius", 9)
        _ = self.ss.getStyleSheet(sheet)  # miss #2
        self.assertEqual(self.ss.styleSheetCacheStats()["rendered_misses"], 2)

        # Explicit clear bumps resource version
        ver_before = self.ss.styleSheetCacheStats()["resource_version"]
        self.ss.clearStyleSheetCache()
        self.assertGreater(self.ss.styleSheetCacheStats()["resource_version"], ver_before)
        self.assertEqual(self.ss.styleSheetCacheStats()["rendered_size"], 0)

    def test_qss_cache_is_bounded(self):
        self.ss.configureStyleSheetCache(max_raw_entries=4, max_rendered_entries=3)
        for s in list(self.ss.FluentStyleSheet)[:10]:
            _ = self.ss.getStyleSheet(s)
        stats = self.ss.styleSheetCacheStats()
        self.assertLessEqual(stats["raw_size"], 4)
        self.assertLessEqual(stats["rendered_size"], 3)

    def test_lazy_theme_switch_defers_hidden_and_flushes_on_show(self):
        w = QWidget()
        self.ss.setStyleSheet(w, self.ss.FluentStyleSheet.BUTTON, self.cfg.Theme.LIGHT)
        self.assertFalse(w.isVisible())
        self.ss.resetStyleSheetRefreshStats()
        self.ss.setTheme(self.cfg.Theme.DARK, save=False, lazy=True)
        self.assertTrue(bool(w.property("dirty-qss")))
        self.assertGreaterEqual(self.ss.styleSheetRefreshStats()["deferred_dirty"], 1)
        w.show()
        _flush()
        self.assertFalse(bool(w.property("dirty-qss")))
        self.assertGreaterEqual(self.ss.styleSheetRefreshStats()["flushed_dirty"], 1)
        w.close()
        w.deleteLater()
        _flush()

    def test_batch_style_sheet_updates_coalesces_refresh(self):
        w = QWidget()
        w.show()
        _flush()
        self.ss.setStyleSheet(w, self.ss.FluentStyleSheet.BUTTON, self.cfg.Theme.LIGHT)
        self.ss.resetStyleSheetRefreshStats()
        with self.ss.batchStyleSheetUpdates(lazy=False):
            self.ss.setTheme(self.cfg.Theme.DARK, save=False)
            self.ss.setThemeColor("#107c10", save=False)
            self.assertEqual(self.ss.styleSheetRefreshStats()["applies"], 0)
        self.assertGreaterEqual(self.ss.styleSheetRefreshStats()["applies"], 1)
        w.close()
        w.deleteLater()
        _flush()

    def test_compiled_qss_drift_report_is_clean(self):
        drift = self.ss.checkCompiledQssDrift()
        self.assertIsInstance(drift, list)
        self.assertEqual(drift, [])

    def test_svg_cache_pixel_parity_1x_and_2x_dpr(self):
        for dpr in (1.0, 2.0):
            dim = int(24 * dpr)
            im_ref = QImage(dim, dim, QImage.Format_ARGB32)
            im_ref.setDevicePixelRatio(dpr)
            im_ref.fill(Qt.transparent)
            im_cached = QImage(dim, dim, QImage.Format_ARGB32)
            im_cached.setDevicePixelRatio(dpr)
            im_cached.fill(Qt.transparent)

            self.ic.setSvgCacheEnabled(False)
            p = QPainter(im_ref)
            self.ic.FluentIcon.HOME.render(p, QRectF(0, 0, 24, 24))
            p.end()

            self.ic.setSvgCacheEnabled(True)
            self.ic.clearSvgCache()
            p = QPainter(im_cached)
            self.ic.FluentIcon.HOME.render(p, QRectF(0, 0, 24, 24))
            p.end()
            # Hit path
            im_cached.fill(Qt.transparent)
            p = QPainter(im_cached)
            self.ic.FluentIcon.HOME.render(p, QRectF(0, 0, 24, 24))
            p.end()

            diffs = sum(
                1 for y in range(dim) for x in range(dim) if im_ref.pixel(x, y) != im_cached.pixel(x, y)
            )
            self.assertEqual(diffs, 0, f"DPR {dpr} produced {diffs} pixel diffs")
            self.assertGreaterEqual(self.ic.svgCacheStats()["hits"], 1)

    def test_svg_cache_budget_eviction_and_oversized_bypass(self):
        # Max 2 icons of 24x24 ARGB32 (2304 bytes each)
        self.ic.configureSvgCache(max_bytes=2 * 2304, max_single_bytes=2304)
        im = QImage(24, 24, QImage.Format_ARGB32)
        im.fill(Qt.transparent)
        for icon in (self.ic.FluentIcon.HOME, self.ic.FluentIcon.ADD, self.ic.FluentIcon.SETTING):
            p = QPainter(im)
            icon.render(p, QRectF(0, 0, 24, 24))
            p.end()
        stats = self.ic.svgCacheStats()
        self.assertLessEqual(stats["entries"], 2)
        self.assertLessEqual(stats["bytes"], 2 * 2304)
        self.assertGreaterEqual(stats["evictions"], 1)

        # Oversized icon bypasses without clearing existing cache
        im_big = QImage(64, 64, QImage.Format_ARGB32)
        im_big.fill(Qt.transparent)
        p = QPainter(im_big)
        self.ic.FluentIcon.HOME.render(p, QRectF(0, 0, 64, 64))
        p.end()
        self.assertGreaterEqual(self.ic.svgCacheStats()["bypasses"], 1)

    def test_svg_cache_non_gui_thread_bypasses(self):
        self.ic.clearSvgCache()
        self.ic.resetSvgCacheStats()
        err = []

        def _bg():
            try:
                im = QImage(24, 24, QImage.Format_ARGB32)
                im.fill(Qt.transparent)
                p = QPainter(im)
                self.ic.FluentIcon.HOME.render(p, QRectF(0, 0, 24, 24))
                p.end()
            except Exception as exc:
                err.append(exc)

        t = threading.Thread(target=_bg)
        t.start()
        t.join(timeout=10)
        self.assertEqual(err, [])
        self.assertEqual(self.ic.svgCacheStats()["entries"], 0)

    def test_svg_cache_colored_bytes_distinguish_colors(self):
        red = QImage(24, 24, QImage.Format_ARGB32)
        red.fill(Qt.transparent)
        blue = QImage(24, 24, QImage.Format_ARGB32)
        blue.fill(Qt.transparent)
        p = QPainter(red)
        self.ic.FluentIcon.HOME.render(p, QRectF(0, 0, 24, 24), fill="#ff0000")
        p.end()
        p = QPainter(blue)
        self.ic.FluentIcon.HOME.render(p, QRectF(0, 0, 24, 24), fill="#0000ff")
        p.end()
        self.assertEqual(self.ic.svgCacheStats()["entries"], 2)
        self.assertNotEqual(red.constBits().tobytes(), blue.constBits().tobytes())


class TestM11GalleryLifecycle(unittest.TestCase):
    def setUp(self):
        _app()
        from examples.liber_gallery.catalog import ALL_ENTRIES
        from examples.liber_gallery.gallery_window import LiberGalleryWindow
        from qfluentwidgets.common import style_sheet as ss
        from qfluentwidgets.common import config as cfg
        from qfluentwidgets.common import design_tokens as dt

        self.ALL_ENTRIES = ALL_ENTRIES
        self.LiberGalleryWindow = LiberGalleryWindow
        self.ss = ss
        self.cfg = cfg
        self.dt = dt
        self._orig_theme = cfg.qconfig.theme
        self._orig_density = dt.density()

    def tearDown(self):
        self.ss.setTheme(self._orig_theme, save=False)
        self.dt.setDensity(self._orig_density)

    def test_gallery_keeps_all_53_entries_and_same_entry_rehit_skips_recreate(self):
        self.assertEqual(len(self.ALL_ENTRIES), 53)
        win = self.LiberGalleryWindow(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
        try:
            p1 = win.currentPreview()
            stats1 = win.lifecycleStats()
            self.assertEqual(stats1["created"], 1)
            win.selectEntry("number-box")
            _flush()
            self.assertIs(win.currentPreview(), p1)
            self.assertEqual(win.lifecycleStats()["created"], 1)
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()

    def test_gallery_lru_cache_reuses_and_evicts_at_limit_2(self):
        win = self.LiberGalleryWindow(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
        win.show()
        _flush()
        try:
            nb = win.currentPreview()
            self.assertTrue(win.selectEntry("fluent-data-grid"))
            _flush()
            self.assertIn("number-box", win.lifecycleStats()["cached_entry_ids"])

            # Theme change while number-box is parked
            self.ss.setTheme(self.cfg.Theme.DARK, save=False)
            _flush()
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertIs(win.currentPreview(), nb)
            self.assertEqual(win.lifecycleStats()["reused"], 1)

            # Adding 3rd and 4th lightweight entries evicts LRU beyond limit 2
            win.selectEntry("unit-spin-box")
            _flush()
            win.selectEntry("path-picker")
            _flush()
            stats = win.lifecycleStats()
            self.assertLessEqual(len(stats["cached_entry_ids"]), 2)
            self.assertGreaterEqual(stats["evicted"], 1)
        finally:
            win.cleanup()
            self.assertEqual(win.lifecycleStats()["cached_entry_ids"], [])
            win.close()
            win.deleteLater()
            _flush()

    def test_gallery_state_mode_restores_file_manager_state(self):
        win = self.LiberGalleryWindow(initialEntryId="file-manager-page", cacheMode="state")
        win.show()
        _flush()
        try:
            fm1 = win.currentPreview()
            fm1.setSearchText("asset_0")
            fm1._current_page = 2
            fm1._checked_ids = {1000, 1001}
            fm1.refresh()
            _flush()

            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertEqual(win.lifecycleStats()["cached_entry_ids"], [])
            self.assertEqual(win.lifecycleStats()["destroyed"], 1)

            self.assertTrue(win.selectEntry("file-manager-page"))
            _flush()
            fm2 = win.currentPreview()
            self.assertIsNot(fm1, fm2)
            self.assertEqual(fm2._search_text, "asset_0")
            self.assertEqual(fm2._current_page, 2)
            self.assertEqual(fm2._checked_ids, {1000, 1001})
            self.assertGreaterEqual(win.lifecycleStats()["state_restored"], 1)
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()

    def test_gallery_heavy_entries_are_never_cached_and_cleaned_once(self):
        win = self.LiberGalleryWindow(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
        win.show()
        _flush()
        try:
            for heavy_id in ("echarts-chart", "scene-viewer-page", "chat-streaming-web", "hybrid-window", "official-media"):
                self.assertTrue(win.selectEntry(heavy_id), f"Failed selecting {heavy_id}")
                _flush()
                prev = win.currentPreview()
                cleanup_calls = []
                orig_cleanup = getattr(prev, "cleanup", None)
                if callable(orig_cleanup):
                    def _wrap(orig=orig_cleanup, bucket=cleanup_calls):
                        bucket.append(1)
                        return orig()
                    prev.cleanup = _wrap
                else:
                    prev.cleanup = lambda bucket=cleanup_calls: bucket.append(1)

                win.selectEntry("number-box")
                _flush()
                self.assertNotIn(heavy_id, win.lifecycleStats()["cached_entry_ids"])
                self.assertEqual(len(cleanup_calls), 1, f"{heavy_id} cleanup count mismatch")
            self.assertGreaterEqual(win.lifecycleStats()["heavy_destroyed"], 5)
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()

    def test_gallery_none_mode_and_invalid_mode(self):
        with self.assertRaises(ValueError):
            self.LiberGalleryWindow(cacheMode="bogus")

        win = self.LiberGalleryWindow(initialEntryId="number-box", cacheMode="none")
        try:
            p1 = win.currentPreview()
            win.selectEntry("unit-spin-box")
            _flush()
            self.assertEqual(win.lifecycleStats()["cached_entry_ids"], [])
            self.assertEqual(win.lifecycleStats()["saved_state_ids"], [])
            win.selectEntry("number-box")
            _flush()
            self.assertIsNot(p1, win.currentPreview())
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()

    def test_gallery_30_round_switch_stress_and_cleanup(self):
        win = self.LiberGalleryWindow(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
        destroyed_events = []
        win.destroyed.connect(lambda _obj=None: destroyed_events.append(True))
        win.show()
        _flush()
        try:
            cycle = ("number-box", "fluent-data-grid", "unit-spin-box", "file-manager-page")
            for _ in range(30):
                for eid in cycle:
                    self.assertTrue(win.selectEntry(eid))
                _flush()
                self.assertLessEqual(len(win.lifecycleStats()["cached_entry_ids"]), 2)
        finally:
            win.cleanup()
            self.assertEqual(win.lifecycleStats()["cached_entry_ids"], [])
            self.assertEqual(win.lifecycleStats()["saved_state_ids"], [])
            # Calling cleanup twice is a safe no-op
            destroyed_before = win.lifecycleStats()["destroyed"]
            win.cleanup()
            self.assertEqual(win.lifecycleStats()["destroyed"], destroyed_before)
            win.close()
            win.deleteLater()
            _flush()
        self.assertTrue(destroyed_events, "LiberGalleryWindow destroyed signal did not fire")
        self.assertFalse(isValid(win), "LiberGalleryWindow C++ object was not destroyed")


class TestM11PrewarmAndRegressionGuards(unittest.TestCase):
    def test_prewarm_sync_and_idempotent(self):
        _app()
        from qfluentwidgets.components.widgets import acrylic_label as al
        from qfluentwidgets.common import image_utils

        al._reset_acrylic_lazy_state_for_tests()
        calls = 0
        orig = image_utils._import_gaussian_backend

        def _counting():
            nonlocal calls
            calls += 1
            return orig()

        cb_results = []
        try:
            self.assertFalse(al.isAcrylicBackendLoaded())
            with mock.patch.object(image_utils, "_import_gaussian_backend", side_effect=_counting):
                ok1 = al.prewarmAcrylicBlur(background=False, onFinished=cb_results.append)
                ok2 = al.prewarmAcrylicBlur(background=False, onFinished=cb_results.append)
            self.assertTrue(ok1)
            self.assertTrue(ok2)
            self.assertTrue(al.isAcrylicBackendLoaded())
            self.assertEqual(calls, 1)
            self.assertEqual(cb_results, [True, True])

            pm = QPixmap(24, 24)
            pm.fill(QColor(30, 140, 220))
            out = al.gaussianBlur(pm, blurRadius=3)
            self.assertFalse(out.isNull())
        finally:
            al._reset_acrylic_lazy_state_for_tests()

    def test_prewarm_background_coalesces_single_init_and_all_callbacks(self):
        from qfluentwidgets.components.widgets import acrylic_label as al
        from qfluentwidgets.common import image_utils

        al._reset_acrylic_lazy_state_for_tests()
        calls = 0
        lock = threading.Lock()
        entered = threading.Event()
        release = threading.Event()
        orig = image_utils._import_gaussian_backend

        def _slow_init():
            nonlocal calls
            with lock:
                calls += 1
            entered.set()
            release.wait(timeout=5)
            return orig()

        done1 = threading.Event()
        done2 = threading.Event()
        results = []
        try:
            with mock.patch.object(image_utils, "_import_gaussian_backend", side_effect=_slow_init):
                r1 = al.prewarmAcrylicBlur(
                    background=True,
                    onFinished=lambda ok: (results.append(ok), done1.set()),
                )
                self.assertTrue(entered.wait(timeout=5))
                r2 = al.prewarmAcrylicBlur(
                    background=True,
                    onFinished=lambda ok: (results.append(ok), done2.set()),
                )
                release.set()
                self.assertTrue(done1.wait(timeout=10))
                self.assertTrue(done2.wait(timeout=10))
            self.assertFalse(r1)
            self.assertFalse(r2)
            self.assertEqual(calls, 1)
            self.assertEqual(results, [True, True])
            self.assertTrue(al.isAcrylicBackendLoaded())
        finally:
            al._reset_acrylic_lazy_state_for_tests()

    def test_prewarm_missing_dependency_degrades_cleanly(self):
        code = (
            "import json, sys, warnings\n"
            "sys.modules['numpy'] = None\n"
            "sys.modules['PIL'] = None\n"
            "sys.modules['scipy'] = None\n"
            "from qfluentwidgets.components.widgets import acrylic_label as al\n"
            "cb = []\n"
            "ok = al.prewarmAcrylicBlur(background=False, onFinished=cb.append)\n"
            "with warnings.catch_warnings(record=True) as w:\n"
            "    warnings.simplefilter('always')\n"
            "    avail = al.checkAcrylicAvailability()\n"
            "    msgs = [str(x.message) for x in w]\n"
            "print(json.dumps({'ok': ok, 'loaded': al.isAcrylicBackendLoaded(), "
            "'avail': avail, 'cb': cb, 'msgs': msgs}))\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        info = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertFalse(info["ok"])
        self.assertFalse(info["loaded"])
        self.assertFalse(info["avail"])
        self.assertEqual(info["cb"], [False])
        self.assertTrue(any("PySide6-Fluent-Widgets-Liber[full]" in m for m in info["msgs"]), info["msgs"])

    def test_prewarm_init_error_preserves_exception(self):
        from qfluentwidgets.components.widgets import acrylic_label as al
        from qfluentwidgets.common import image_utils

        al._reset_acrylic_lazy_state_for_tests()
        try:
            with mock.patch.object(
                image_utils, "_import_gaussian_backend", side_effect=RuntimeError("prewarm-boom")
            ):
                ok = al.prewarmAcrylicBlur(background=False)
                self.assertFalse(ok)
                self.assertFalse(al.isAcrylicBackendLoaded())
                self.assertIsInstance(al.getAcrylicLoadError(), RuntimeError)
                self.assertIn("prewarm-boom", str(al.getAcrylicLoadError()))
        finally:
            al._reset_acrylic_lazy_state_for_tests()

    def test_pages_package_lazy_import_skips_vispy(self):
        code = (
            "import json, sys\n"
            "from examples.liber_gallery.pages import FileManagerPage\n"
            "assert FileManagerPage is not None\n"
            "print(json.dumps({'vispy': 'vispy' in sys.modules, "
            "'scene_mod': 'examples.liber_gallery.pages.scene_viewer_page' in sys.modules, "
            "'numpy': 'numpy' in sys.modules}))\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        info = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertFalse(info["vispy"])
        self.assertFalse(info["scene_mod"])
        self.assertFalse(info["numpy"])

    def test_official_logo_icon_avoids_eager_resource_import(self):
        code = (
            "import json, sys\n"
            "from PySide6.QtWidgets import QApplication\n"
            "app = QApplication([])\n"
            "from examples.liber_gallery.official_loader import official_logo_icon\n"
            "ico = official_logo_icon()\n"
            "print(json.dumps({'is_null': ico.isNull(), "
            "'rc_loaded': 'examples.gallery.app.common.resource' in sys.modules}))\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        info = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertFalse(info["is_null"])
        self.assertFalse(info["rc_loaded"])

    def test_design_tokens_fast_path_and_local_override_parity(self):
        _app()
        from qfluentwidgets.common import design_tokens as dt

        parent = QWidget()
        child = QWidget(parent)
        orig_density = dt.density()
        try:
            # Fast path when no local overrides exist
            self.assertEqual(dt.designTokens.resolveDensity(child), orig_density)
            self.assertEqual(dt.designTokens.colorSource(dt.SemanticColor.ACCENT, widget=child), "default")
            self.assertEqual(dt.designTokens.metricSource("controlRadius", widget=child), "default")
            self.assertEqual(dt.designTokens.motionSource(dt.MotionToken.HOVER, widget=child), "default")

            # Local override path still resolves ancestor overrides accurately
            dt.designTokens.setWidgetDensity(parent, dt.DensityMode.COMPACT)
            dt.designTokens.setWidgetMetric(parent, "controlRadius", 11)
            dt.designTokens.setWidgetSemanticColor(parent, dt.SemanticColor.ACCENT, light="#d83b01", dark="#d83b01")
            self.assertEqual(dt.designTokens.resolveDensity(child), dt.DensityMode.COMPACT)
            self.assertEqual(dt.designTokens.resolveMetric("controlRadius", widget=child), 11)
            self.assertEqual(dt.designTokens.metricSource("controlRadius", widget=child), "ancestor")
            self.assertEqual(dt.designTokens.colorSource(dt.SemanticColor.ACCENT, widget=child), "ancestor")
            self.assertEqual(
                dt.designTokens.resolveColor(dt.SemanticColor.ACCENT, widget=child).name().lower(),
                "#d83b01",
            )
            dt.designTokens.clearWidgetOverrides(parent)
            self.assertEqual(dt.designTokens.resolveDensity(child), orig_density)
        finally:
            dt.designTokens.clearWidgetOverrides(parent)
            child.deleteLater()
            parent.deleteLater()
            _flush()

    def test_performance_workflow_contains_tolerance_gates(self):
        wf_path = REPO_ROOT / ".github" / "workflows" / "performance.yml"
        text = wf_path.read_text(encoding="utf-8")
        self.assertIn("enforce_gates", text)
        self.assertIn("tolerance_factor", text)
        self.assertIn("Evaluate M11 tolerance gates", text)
        self.assertIn("if: always()", text)
        for key in (
            "base_import_ms",
            "ws_after_import_mib",
            "gallery_construct_ms",
            "theme_switch_ms",
            "page_number_box_ms",
            "page_file_manager_ms",
        ):
            self.assertIn(key, text)


if __name__ == "__main__":
    unittest.main()
