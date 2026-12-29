"""M19 regression tests for LiberGalleryWindow LRU reserve-before-evict caching."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _flush() -> None:
    app = _app()
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


class TestM19GalleryLruCache(unittest.TestCase):
    def setUp(self) -> None:
        _app()
        from examples.liber_gallery.gallery_window import LiberGalleryWindow
        from qfluentwidgets.common import config as cfg
        from qfluentwidgets.common import design_tokens as dt
        from qfluentwidgets.common import style_sheet as ss

        self.LiberGalleryWindow = LiberGalleryWindow
        self.cfg = cfg
        self.dt = dt
        self.ss = ss
        self._orig_theme = cfg.qconfig.theme
        self._orig_color = QColor(cfg.qconfig.themeColor.value)
        self._orig_density = dt.density()
        self._orig_reduced_motion = dt.isReducedMotion()

    def tearDown(self) -> None:
        self.ss.setTheme(self._orig_theme, save=False)
        self.ss.setThemeColor(self._orig_color, save=False)
        self.dt.setDensity(self._orig_density)
        self.dt.setReducedMotion(self._orig_reduced_motion)
        _flush()

    def _make_window(self, **kwargs):
        win = self.LiberGalleryWindow(**kwargs)
        win.show()
        _flush()
        return win

    def _dispose_window(self, win) -> None:
        win.cleanup()
        win.close()
        win.deleteLater()
        _flush()

    def test_capacity_2_three_page_cycle_4_rounds_exact_counts(self) -> None:
        win = self._make_window(maxCachedPages=2)
        try:
            seen = {"file-manager-page": win.currentPreview()}
            cycle = ("number-box", "fluent-data-grid", "file-manager-page")
            for _ in range(4):
                for key in cycle:
                    self.assertTrue(win.selectEntry(key), f"Failed selecting {key}")
                    _flush()
                    preview = win.currentPreview()
                    if key in seen:
                        self.assertIs(preview, seen[key], f"Expected reused widget for {key}")
                    else:
                        seen[key] = preview
                    stats_step = win.lifecycleStats()
                    self.assertLessEqual(len(stats_step["cached_entry_ids"]), 2)
                    self.assertNotIn(key, stats_step["cached_entry_ids"])

            stats = win.lifecycleStats()
            self.assertEqual(stats["max_cached_pages"], 2)
            self.assertEqual(stats["created"], 3)
            self.assertEqual(stats["reused"], 10)
            self.assertEqual(stats["destroyed"], 0)
            self.assertEqual(stats["evicted"], 0)
            self.assertEqual(stats["heavy_destroyed"], 0)
            self.assertEqual(stats["state_restored"], 0)
            self.assertEqual(stats["entry_generation"], 13)
            self.assertEqual(stats["cached_entry_ids"], ["number-box", "fluent-data-grid"])
        finally:
            self._dispose_window(win)

    def test_capacity_1_two_page_cycle_reuses_and_third_page_evicts_lru(self) -> None:
        win = self._make_window(initialEntryId="number-box", cacheMode="lru", maxCachedPages=1)
        try:
            nb = win.currentPreview()
            self.assertTrue(win.selectEntry("unit-spin-box"))
            _flush()
            usb = win.currentPreview()
            self.assertEqual(win.lifecycleStats()["cached_entry_ids"], ["number-box"])

            # Switching back reserves number-box before parking unit-spin-box.
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertIs(win.currentPreview(), nb)
            self.assertEqual(win.lifecycleStats()["cached_entry_ids"], ["unit-spin-box"])

            self.assertTrue(win.selectEntry("unit-spin-box"))
            _flush()
            self.assertIs(win.currentPreview(), usb)
            stats = win.lifecycleStats()
            self.assertEqual(stats["created"], 2)
            self.assertEqual(stats["reused"], 2)
            self.assertEqual(stats["destroyed"], 0)
            self.assertEqual(stats["evicted"], 0)
            self.assertEqual(stats["cached_entry_ids"], ["number-box"])

            # A third distinct page must evict the sole cached page (number-box).
            self.assertTrue(win.selectEntry("path-picker"))
            _flush()
            stats = win.lifecycleStats()
            self.assertEqual(stats["created"], 3)
            self.assertEqual(stats["reused"], 2)
            self.assertEqual(stats["destroyed"], 1)
            self.assertEqual(stats["evicted"], 1)
            self.assertEqual(stats["cached_entry_ids"], ["unit-spin-box"])
        finally:
            self._dispose_window(win)

    def test_capacity_0_capacity_3_and_mode_transitions(self) -> None:
        # maxCachedPages=0 never caches instances.
        win0 = self._make_window(initialEntryId="number-box", cacheMode="lru", maxCachedPages=0)
        try:
            nb0 = win0.currentPreview()
            self.assertTrue(win0.selectEntry("unit-spin-box"))
            _flush()
            self.assertEqual(win0.lifecycleStats()["cached_entry_ids"], [])
            self.assertTrue(win0.selectEntry("number-box"))
            _flush()
            self.assertIsNot(win0.currentPreview(), nb0)
            self.assertEqual(win0.lifecycleStats()["reused"], 0)
            self.assertEqual(win0.lifecycleStats()["destroyed"], 2)
        finally:
            self._dispose_window(win0)

        # maxCachedPages=3 holds all 3 inactive pages of a 4-page cycle with zero eviction.
        win3 = self._make_window(initialEntryId="number-box", cacheMode="lru", maxCachedPages=3)
        try:
            cycle = ("unit-spin-box", "path-picker", "fluent-data-grid", "number-box")
            for _ in range(2):
                for key in cycle:
                    self.assertTrue(win3.selectEntry(key))
                    _flush()
                    self.assertLessEqual(len(win3.lifecycleStats()["cached_entry_ids"]), 3)
            stats = win3.lifecycleStats()
            self.assertEqual(stats["created"], 4)
            self.assertEqual(stats["reused"], 5)
            self.assertEqual(stats["destroyed"], 0)
            self.assertEqual(stats["evicted"], 0)

            # A 5th distinct page evicts the oldest LRU entry.
            self.assertTrue(win3.selectEntry("file-manager-page"))
            _flush()
            stats = win3.lifecycleStats()
            self.assertEqual(stats["evicted"], 1)
            self.assertEqual(stats["destroyed"], 1)
            self.assertEqual(len(stats["cached_entry_ids"]), 3)

            # Leaving file-manager-page records its lightweight state.
            self.assertTrue(win3.selectEntry("number-box"))
            _flush()
            self.assertIn("file-manager-page", win3.lifecycleStats()["saved_state_ids"])

            # Shrinking capacity via setCacheMode trims immediately.
            win3.setCacheMode("lru", maxCachedPages=1)
            _flush()
            self.assertEqual(len(win3.lifecycleStats()["cached_entry_ids"]), 1)

            # Switching to state mode drops cached instances while retaining saved states.
            win3.setCacheMode("state")
            _flush()
            self.assertEqual(win3.lifecycleStats()["cached_entry_ids"], [])
            self.assertIn("file-manager-page", win3.lifecycleStats()["saved_state_ids"])

            # Switching to none mode clears saved states too.
            win3.setCacheMode("none")
            _flush()
            self.assertEqual(win3.lifecycleStats()["cached_entry_ids"], [])
            self.assertEqual(win3.lifecycleStats()["saved_state_ids"], [])

            with self.assertRaises(ValueError):
                win3.setCacheMode("unsupported")
        finally:
            self._dispose_window(win3)

    def test_style_invalidation_resyncs_reserved_cached_preview(self) -> None:
        win = self._make_window(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
        try:
            nb = win.currentPreview()
            sync_calls = []
            orig_sync = getattr(nb, "syncTheme", None)
            if callable(orig_sync):
                def _wrap_sync():
                    sync_calls.append("syncTheme")
                    return orig_sync()
                nb.syncTheme = _wrap_sync
            else:
                nb.syncTheme = lambda: sync_calls.append("syncTheme")

            # Park number-box, return with identical style -> no resync needed.
            self.assertTrue(win.selectEntry("unit-spin-box"))
            _flush()
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertIs(win.currentPreview(), nb)
            self.assertEqual(sync_calls, [])

            # Each style dimension change while parked must trigger resync on reuse.
            changes = (
                lambda: self.ss.setTheme(self.cfg.Theme.DARK, save=False),
                lambda: self.ss.setThemeColor("#d83b01", save=False),
                lambda: self.dt.setDensity(self.dt.DensityMode.COMPACT),
                lambda: self.dt.setReducedMotion(not self.dt.isReducedMotion()),
            )
            for idx, mutate in enumerate(changes, start=1):
                self.assertTrue(win.selectEntry("unit-spin-box"))
                _flush()
                mutate()
                _flush()
                self.assertTrue(win.selectEntry("number-box"))
                _flush()
                self.assertIs(win.currentPreview(), nb)
                self.assertEqual(len(sync_calls), idx)

            # Style change occurring during outgoing teardown must also resync reserved target.
            usb = win.currentPreview()
            self.assertTrue(win.selectEntry("unit-spin-box"))
            _flush()
            usb = win.currentPreview()

            def _mutate_during_export():
                self.ss.setTheme(self.cfg.Theme.LIGHT, save=False)
                return {"changed": True}

            usb.exportState = _mutate_during_export
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertIs(win.currentPreview(), nb)
            self.assertEqual(len(sync_calls), len(changes) + 1)

            # Fallback to _apply_style when syncTheme is absent.
            self.assertTrue(win.selectEntry("path-picker"))
            _flush()
            pp = win.currentPreview()
            apply_calls = []
            if hasattr(pp, "syncTheme"):
                delattr(pp, "syncTheme")
            pp._apply_style = lambda: apply_calls.append("apply")
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.ss.setThemeColor("#107c10", save=False)
            _flush()
            self.assertTrue(win.selectEntry("path-picker"))
            _flush()
            self.assertIs(win.currentPreview(), pp)
            self.assertEqual(apply_calls, ["apply"])
        finally:
            self._dispose_window(win)

    def test_generation_and_reentrant_teardown_dispose_reserved_target(self) -> None:
        # 1) Same-item selection does not bump entryGeneration; effective switch does.
        win = self._make_window(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
        try:
            gen0 = win.entryGeneration()
            self.assertTrue(win.selectEntry("number-box"))
            self.assertEqual(win.entryGeneration(), gen0)

            self.assertTrue(win.selectEntry("unit-spin-box"))
            _flush()
            self.assertEqual(win.entryGeneration(), gen0 + 1)
            usb = win.currentPreview()

            # Park number-box, then switch back to number-box while outgoing exportState
            # re-entrantly switches to path-picker.
            nb = None
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            nb = win.currentPreview()
            self.assertTrue(win.selectEntry("unit-spin-box"))
            _flush()
            usb = win.currentPreview()

            reentered = []
            def _reenter_other():
                if not reentered:
                    reentered.append(True)
                    win.selectEntry("path-picker")
                return {}

            usb.exportState = _reenter_other
            win.selectEntry("number-box")
            _flush()
            self.assertEqual(win.activeEntryId(), "path-picker")
            self.assertFalse(isValid(nb), "Reserved stale target leaked after re-entrant switch")
            self.assertNotIn("number-box", win.lifecycleStats()["cached_entry_ids"])
        finally:
            self._dispose_window(win)

        # 2) Re-entrant switch to the SAME reserved target replaces it without leaking.
        win_same = self._make_window(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
        try:
            nb_old = win_same.currentPreview()
            self.assertTrue(win_same.selectEntry("unit-spin-box"))
            _flush()
            usb = win_same.currentPreview()
            fired = []

            def _reenter_same():
                if not fired:
                    fired.append(True)
                    win_same.selectEntry("number-box")
                return {}

            usb.exportState = _reenter_same
            win_same.selectEntry("number-box")
            _flush()
            nb_new = win_same.currentPreview()
            self.assertEqual(win_same.activeEntryId(), "number-box")
            self.assertIsNot(nb_new, nb_old)
            self.assertFalse(isValid(nb_old), "Old reserved target leaked after same-target re-entry")
        finally:
            self._dispose_window(win_same)

        # 3) Re-entrant cleanup during teardown disposes the reserved target safely.
        win_clean = self._make_window(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
        try:
            nb = win_clean.currentPreview()
            self.assertTrue(win_clean.selectEntry("unit-spin-box"))
            _flush()
            usb = win_clean.currentPreview()
            usb.exportState = lambda: (win_clean.cleanup(), {})[1]
            win_clean.selectEntry("number-box")
            _flush()
            self.assertFalse(isValid(nb), "Reserved target leaked after re-entrant cleanup")
            self.assertEqual(win_clean.lifecycleStats()["cached_entry_ids"], [])
        finally:
            self._dispose_window(win_clean)

        # 4) Re-entrant clearPreviewCache / setCacheMode invalidates reserved target.
        for label, invalidator in (
            ("clearPreviewCache", lambda w: w.clearPreviewCache(clearStates=False)),
            ("setCacheMode_none", lambda w: w.setCacheMode("none")),
            ("setCacheMode_zero", lambda w: w.setCacheMode("lru", maxCachedPages=0)),
        ):
            with self.subTest(invalidator=label):
                w = self._make_window(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
                try:
                    nb = w.currentPreview()
                    self.assertTrue(w.selectEntry("unit-spin-box"))
                    _flush()
                    usb = w.currentPreview()
                    fired = []

                    def _invalidate(_inv=invalidator, _w=w, _fired=fired):
                        if not _fired:
                            _fired.append(True)
                            _inv(_w)
                        return {}

                    usb.exportState = _invalidate
                    reused_before = w.lifecycleStats()["reused"]
                    self.assertTrue(w.selectEntry("number-box"))
                    _flush()
                    self.assertIsNot(w.currentPreview(), nb)
                    self.assertFalse(isValid(nb))
                    self.assertEqual(w.lifecycleStats()["reused"], reused_before)
                finally:
                    self._dispose_window(w)

    def test_heavy_pages_never_cached_and_preserve_reserved_lightweight_target(self) -> None:
        win = self._make_window(initialEntryId="number-box", cacheMode="lru", maxCachedPages=2)
        try:
            nb = win.currentPreview()
            self.assertTrue(win.selectEntry("fluent-data-grid"))
            _flush()
            fdg = win.currentPreview()
            self.assertEqual(win.lifecycleStats()["cached_entry_ids"], ["number-box"])

            # Opening a heavy page parks fluent-data-grid; cache now holds [number-box, fluent-data-grid].
            self.assertTrue(win.selectEntry("echarts-chart"))
            _flush()
            heavy = win.currentPreview()
            cleanup_calls = []
            orig_cleanup = getattr(heavy, "cleanup", None)
            if callable(orig_cleanup):
                def _wrap_cleanup(orig=orig_cleanup):
                    cleanup_calls.append(1)
                    return orig()
                heavy.cleanup = _wrap_cleanup
            else:
                heavy.cleanup = lambda: cleanup_calls.append(1)

            # Switching back to LRU-oldest number-box must reuse number-box and dispose heavy once.
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertIs(win.currentPreview(), nb)
            self.assertEqual(cleanup_calls, [1])
            stats = win.lifecycleStats()
            self.assertEqual(stats["heavy_destroyed"], 1)
            self.assertEqual(stats["evicted"], 0)
            self.assertEqual(stats["cached_entry_ids"], ["fluent-data-grid"])

            # A widget marked _disable_gallery_cache must also bypass caching.
            fdg._disable_gallery_cache = True
            self.assertTrue(win.selectEntry("fluent-data-grid"))
            _flush()
            self.assertIs(win.currentPreview(), fdg)
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertIs(win.currentPreview(), nb)
            self.assertNotIn("fluent-data-grid", win.lifecycleStats()["cached_entry_ids"])
            self.assertEqual(win.lifecycleStats()["heavy_destroyed"], 2)
        finally:
            self._dispose_window(win)

    def test_file_manager_state_persists_on_reuse_and_restores_after_eviction(self) -> None:
        win = self._make_window(initialEntryId="file-manager-page", cacheMode="lru", maxCachedPages=2)
        try:
            fm1 = win.currentPreview()
            fm1.setSearchText("asset_0")
            fm1._current_page = 2
            fm1._checked_ids = {1000, 1001}
            fm1.refresh()
            _flush()

            # LRU hit reuses the live instance without calling state restore.
            self.assertTrue(win.selectEntry("number-box"))
            _flush()
            self.assertTrue(win.selectEntry("fluent-data-grid"))
            _flush()
            self.assertTrue(win.selectEntry("file-manager-page"))
            _flush()
            self.assertIs(win.currentPreview(), fm1)
            self.assertEqual(fm1._search_text, "asset_0")
            self.assertEqual(fm1._current_page, 2)
            self.assertEqual(fm1._checked_ids, {1000, 1001})
            self.assertEqual(win.lifecycleStats()["state_restored"], 0)

            # Evict file-manager-page via 3 other pages and verify state restores on recreate.
            for other in ("number-box", "fluent-data-grid", "unit-spin-box", "path-picker"):
                self.assertTrue(win.selectEntry(other))
                _flush()
            self.assertNotIn("file-manager-page", win.lifecycleStats()["cached_entry_ids"])
            self.assertTrue(win.selectEntry("file-manager-page"))
            _flush()
            fm2 = win.currentPreview()
            self.assertIsNot(fm2, fm1)
            self.assertEqual(fm2._search_text, "asset_0")
            self.assertEqual(fm2._current_page, 2)
            self.assertEqual(fm2._checked_ids, {1000, 1001})
            self.assertEqual(win.lifecycleStats()["state_restored"], 1)
        finally:
            self._dispose_window(win)

    def test_repeated_switches_and_idempotent_cleanup(self) -> None:
        win = self._make_window(maxCachedPages=2)
        destroyed_events = []
        win.destroyed.connect(lambda _obj=None: destroyed_events.append(True))
        try:
            cycle = ("number-box", "fluent-data-grid", "file-manager-page")
            for _ in range(12):
                for key in cycle:
                    self.assertTrue(win.selectEntry(key))
                _flush()
                self.assertLessEqual(len(win.lifecycleStats()["cached_entry_ids"]), 2)
            stats = win.lifecycleStats()
            self.assertEqual(stats["created"], 3)
            self.assertEqual(stats["reused"], 34)
            self.assertEqual(stats["destroyed"], 0)
            self.assertEqual(stats["evicted"], 0)
        finally:
            win.cleanup()
            stats_after = win.lifecycleStats()
            self.assertEqual(stats_after["cached_entry_ids"], [])
            self.assertEqual(stats_after["saved_state_ids"], [])
            destroyed_before = stats_after["destroyed"]
            win.cleanup()
            self.assertEqual(win.lifecycleStats()["destroyed"], destroyed_before)
            win.close()
            win.deleteLater()
            _flush()
        self.assertTrue(destroyed_events)
        self.assertFalse(isValid(win))


if __name__ == "__main__":
    unittest.main()
