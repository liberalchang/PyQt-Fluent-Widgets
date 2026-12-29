# coding:utf-8
"""M28.1 regression tests for RemoteSearchSelector and standalone 100k workflow app."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
from time import perf_counter
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QThread, Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from examples.app_workflows.remote_selector_app import (
    RemoteSelectorDemoPage,
    RemoteSelectorDemoWindow,
)
from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.design_tokens import MaterialMode, designTokens
from qfluentwidgets.common.material_surface import clear_surface_cache
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.data_workspace.remote_selector import (
    Deterministic100kRemoteOptionSource,
    RemoteMultiSelector,
    RemoteOption,
    RemoteOptionPage,
    RemoteOptionSource,
    RemoteSearchSelector,
    RemoteSingleSelector,
)
from qfluentwidgets.components.data_workspace.workflow_guard import (
    AsyncPagedWindowCache,
    RequestEpochGuard,
)
from scripts.verify_m26_a11y_layout import (
    _collect_interactive_widgets,
    check_accessible_names,
    check_hit_targets,
    check_tab_and_esc,
    check_text_clipping,
    check_wcag_contrasts,
    find_sibling_overlaps,
)


def _flush(rounds: int = 3) -> None:
    app = QApplication.instance()
    if app is None:
        return
    for _ in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def _wait_until(predicate, timeout: float = 5.0) -> bool:
    deadline = perf_counter() + timeout
    while perf_counter() < deadline:
        _flush()
        if predicate():
            return True
        QTest.qWait(5)
    _flush()
    return bool(predicate())


class _DeferredResolveSource(Deterministic100kRemoteOptionSource):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.resolveRequests: list[tuple[list[str], object]] = []
        self.resolveCancelCount = 0

    def resolveByIds(self, ids, onSuccess, onError):
        self.resolveRequests.append((list(ids), onSuccess))
        self.pendingError = onError

        def _cancel():
            self.resolveCancelCount += 1

        return _cancel


class _ManualFetchSource(RemoteOptionSource):
    """Deferred source recording every fetch/cancel call for pairing assertions."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.resolveCalls: list[tuple[list[str], object]] = []

    def fetchPage(self, query, page, pageSize, onSuccess, onError):
        call = {
            "query": query,
            "page": page,
            "pageSize": pageSize,
            "onSuccess": onSuccess,
            "onError": onError,
            "cancelled": False,
        }
        self.calls.append(call)

        def _cancel():
            call["cancelled"] = True

        call["cancel"] = _cancel
        return _cancel

    def resolveByIds(self, ids, onSuccess, onError):
        self.resolveCalls.append((list(ids), onSuccess))
        return lambda: None


def _page_for(page: int, total: int, page_size: int = 50, tag: str = "P") -> RemoteOptionPage:
    start = (page - 1) * page_size
    end = min(total, start + page_size)
    items = [
        RemoteOption(f"ID-{idx + 1:04d}", f"{tag} {idx + 1}")
        for idx in range(start, end)
    ]
    return RemoteOptionPage(items=items, totalCount=total, page=page, pageSize=page_size)


class _FlakyScanSource(Deterministic100kRemoteOptionSource):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.failScans = False

    def _compute_matching_indices(self, query_lower, deleted_ids, total):
        if self.failScans:
            raise ValueError("scan failed")
        return super()._compute_matching_indices(query_lower, deleted_ids, total)


class _GatedScanSource(Deterministic100kRemoteOptionSource):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.scanCalls: list[tuple] = []
        self._scanLock = threading.Lock()
        self.guiSyncScanCalls = 0

    def _compute_matching_indices(self, query_lower, deleted_ids, total):
        gate = threading.Event()
        with self._scanLock:
            self.scanCalls.append(
                (query_lower, QThread.currentThread(), gate, tuple(deleted_ids))
            )
        gate.wait(5.0)
        return super()._compute_matching_indices(query_lower, deleted_ids, total)

    def _matching_indices(self, query_lower):
        if QThread.currentThread() == QCoreApplication.instance().thread():
            self.guiSyncScanCalls += 1
        return super()._matching_indices(query_lower)

    def releaseScan(self, index: int) -> None:
        with self._scanLock:
            gate = self.scanCalls[index][2]
        gate.set()


class _ThreadedCallbackSource(RemoteOptionSource):
    """Custom source whose callbacks can be fired from arbitrary threads."""

    def __init__(self) -> None:
        self.fetchCalls: list[dict] = []
        self.resolveCalls: list[dict] = []

    def fetchPage(self, query, page, pageSize, onSuccess, onError):
        call = {
            "query": query,
            "page": page,
            "pageSize": pageSize,
            "onSuccess": onSuccess,
            "onError": onError,
            "cancelled": False,
        }
        self.fetchCalls.append(call)

        def _cancel():
            call["cancelled"] = True

        call["cancel"] = _cancel
        return _cancel

    def resolveByIds(self, ids, onSuccess, onError):
        call = {
            "ids": list(ids),
            "onSuccess": onSuccess,
            "onError": onError,
            "cancelled": False,
        }
        self.resolveCalls.append(call)

        def _cancel():
            call["cancelled"] = True

        call["cancel"] = _cancel
        return _cancel


class _RecordingFetchSource(Deterministic100kRemoteOptionSource):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fetchedPages: list[int] = []

    def fetchPage(self, query, page, pageSize, onSuccess, onError):
        self.fetchedPages.append(page)
        return super().fetchPage(query, page, pageSize, onSuccess, onError)


def _call_in_thread(fn, *args) -> None:
    worker = threading.Thread(target=lambda: fn(*args))
    worker.start()
    worker.join(5.0)


def _run_python(code: str) -> dict:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["QT_QPA_PLATFORM"] = "offscreen"
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        str(REPO_ROOT) if not existing_pp else f"{REPO_ROOT}{os.pathsep}{existing_pp}"
    )
    proc = subprocess.run(
        [sys.executable, "-B", "-c", code],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"Subprocess failed (rc={proc.returncode}):\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return json.loads(proc.stdout.strip().splitlines()[-1])


class TestRemoteSelectorCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def _make_selector(
        self,
        *,
        mode: str = "multi",
        source: Deterministic100kRemoteOptionSource | None = None,
        language: str = "zh_CN",
        pageSize: int = 50,
        maxCachedPages: int = 3,
    ) -> tuple[RemoteSearchSelector, Deterministic100kRemoteOptionSource]:
        src = source if source is not None else Deterministic100kRemoteOptionSource(100_000)
        if mode == "single":
            sel = RemoteSingleSelector(
                source=src,
                pageSize=pageSize,
                maxCachedPages=maxCachedPages,
                language=language,
            )
        else:
            sel = RemoteMultiSelector(
                source=src,
                pageSize=pageSize,
                maxCachedPages=maxCachedPages,
                language=language,
            )
        _flush()
        return sel, src

    def _dispose(self, widget) -> None:
        widget.dispose()
        widget.close()
        widget.deleteLater()
        _flush()

    def test_01_100k_paging_and_bounded_cache(self) -> None:
        sel, src = self._make_selector(mode="multi", pageSize=50, maxCachedPages=3)
        try:
            self.assertIsInstance(src, RemoteOptionSource)
            self.assertIsInstance(sel.epochGuard(), RequestEpochGuard)
            self.assertIsInstance(sel.cache(), AsyncPagedWindowCache)

            # Page 1
            self.assertEqual(sel.queryState(), "ready")
            self.assertEqual(sel.totalCount(), 100_000)
            self.assertEqual(sel.totalPages(), 2_000)
            self.assertEqual(sel.currentPage(), 1)
            self.assertEqual(sel.optionsList.item(0).data(Qt.ItemDataRole.UserRole), "OPT-000001")
            self.assertLessEqual(sel.cacheStats()["residentPages"], 3)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Jump to page 500
            sel.goToPage(500)
            _flush()
            self.assertEqual(sel.currentPage(), 500)
            self.assertEqual(
                sel.optionsList.item(0).data(Qt.ItemDataRole.UserRole),
                f"OPT-{(500 - 1) * 50 + 1:06d}",
            )
            self.assertLessEqual(sel.cacheStats()["residentPages"], 3)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Jump to last page 2000
            sel.goToPage(2000)
            _flush()
            self.assertEqual(sel.currentPage(), 2000)
            self.assertEqual(
                sel.optionsList.item(sel.optionsList.count() - 1).data(Qt.ItemDataRole.UserRole),
                "OPT-100000",
            )
            self.assertLessEqual(sel.cacheStats()["residentPages"], 3)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Visit 4th and 5th distinct pages -> LRU bound remains <= 3
            sel.goToPage(10)
            sel.goToPage(20)
            _flush()
            stats = sel.cacheStats()
            self.assertLessEqual(stats["residentPages"], 3)
            self.assertGreaterEqual(stats["evictions"], 1)
            self.assertEqual(stats["activeScopes"], 0)

            # Cache hit on already-resident page does not trigger a new fetch
            fetches_before = src.fetchCallCount
            sel.goToPage(10)
            _flush()
            self.assertEqual(src.fetchCallCount, fetches_before)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Explicit cache clear keeps activeScopes == 0
            sel.cache().clear()
            self.assertEqual(sel.cacheStats()["residentPages"], 0)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
        finally:
            self._dispose(sel)

    def test_02_duplicate_label_distinct_id_selection_single_and_multi(self) -> None:
        # Single mode: clicking 2nd "Standard Sensor" selects OPT-000002, never OPT-000001
        single, _ = self._make_selector(mode="single")
        try:
            item0 = single.optionsList.item(0)
            item1 = single.optionsList.item(1)
            self.assertIn("Standard Sensor", item0.text())
            self.assertIn("Standard Sensor", item1.text())
            self.assertEqual(item0.data(Qt.ItemDataRole.UserRole), "OPT-000001")
            self.assertEqual(item1.data(Qt.ItemDataRole.UserRole), "OPT-000002")

            single.optionsList.itemClicked.emit(item1)
            _flush()
            self.assertEqual(single.selectedIds(), ["OPT-000002"])
            self.assertNotIn("OPT-000001", single.selectedIds())

            # Switching to 3rd duplicate label replaces cleanly with OPT-000003
            item2 = single.optionsList.item(2)
            single.optionsList.itemClicked.emit(item2)
            _flush()
            self.assertEqual(single.selectedIds(), ["OPT-000003"])
        finally:
            self._dispose(single)

        # Multi mode: toggling 2nd "Standard Sensor" selects only OPT-000002; adding 1st keeps both
        multi, _ = self._make_selector(mode="multi")
        try:
            item0 = multi.optionsList.item(0)
            item1 = multi.optionsList.item(1)
            multi.optionsList.itemClicked.emit(item1)
            _flush()
            self.assertEqual(multi.selectedIds(), ["OPT-000002"])

            multi.optionsList.itemClicked.emit(item0)
            _flush()
            self.assertEqual(multi.selectedIds(), ["OPT-000002", "OPT-000001"])

            # Clicking 2nd again removes only OPT-000002
            item1_again = multi.optionsList.item(1)
            multi.optionsList.itemClicked.emit(item1_again)
            _flush()
            self.assertEqual(multi.selectedIds(), ["OPT-000001"])
        finally:
            self._dispose(multi)

    def test_03_cross_page_and_cross_search_persistence(self) -> None:
        sel, _ = self._make_selector(mode="multi")
        try:
            # 1. Select on page 1
            sel.optionsList.itemClicked.emit(sel.optionsList.item(1))  # OPT-000002
            _flush()
            self.assertEqual(sel.selectedIds(), ["OPT-000002"])

            # 2. Jump to page 500 and select
            sel.goToPage(500)
            _flush()
            p500_id = sel.optionsList.item(0).data(Qt.ItemDataRole.UserRole)
            sel.optionsList.itemClicked.emit(sel.optionsList.item(0))
            _flush()
            self.assertEqual(sel.selectedIds(), ["OPT-000002", p500_id])

            # 3. Search "lidar" and select first match (scan runs off the GUI thread)
            sel.setSearchText("lidar")
            self.assertTrue(_wait_until(lambda: sel.queryState() == "ready"))
            _flush()
            self.assertEqual(sel.queryState(), "ready")
            self.assertEqual(sel.currentPage(), 1)
            lidar_id = sel.optionsList.item(0).data(Qt.ItemDataRole.UserRole)
            sel.optionsList.itemClicked.emit(sel.optionsList.item(0))
            _flush()
            self.assertEqual(sel.selectedIds(), ["OPT-000002", p500_id, lidar_id])

            # 4. Clear search -> all 3 IDs preserved
            sel.setSearchText("")
            _flush()
            self.assertEqual(sel.totalCount(), 100_000)
            self.assertEqual(sel.selectedIds(), ["OPT-000002", p500_id, lidar_id])
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
        finally:
            self._dispose(sel)

    def test_04_invalidated_and_deleted_option_detection_and_removal(self) -> None:
        sel, src = self._make_selector(mode="multi", language="en_US")
        try:
            invalid_events: list[list[RemoteOption]] = []
            sel.invalidSelectionChanged.connect(lambda items: invalid_events.append(list(items)))

            sel.optionsList.itemClicked.emit(sel.optionsList.item(0))  # OPT-000001
            sel.optionsList.itemClicked.emit(sel.optionsList.item(1))  # OPT-000002
            sel.optionsList.itemClicked.emit(sel.optionsList.item(2))  # OPT-000003
            _flush()
            self.assertEqual(len(sel.selectedIds()), 3)
            self.assertTrue(sel.invalidBanner.isHidden())

            # Invalidate OPT-000002 and delete OPT-000003 on server
            src.invalidateOption("OPT-000002", "Sensor calibration expired")
            src.deleteOption("OPT-000003", "Removed from inventory")
            sel.revalidateSelection()
            _flush()

            self.assertEqual(sel.validSelectedIds(), ["OPT-000001"])
            self.assertEqual(sel.invalidSelectedIds(), ["OPT-000002", "OPT-000003"])
            self.assertFalse(sel.invalidBanner.isHidden())
            self.assertIn("OPT-000002", sel.invalidLabel.text())
            self.assertIn("Sensor calibration expired", sel.invalidLabel.text())
            self.assertIn("Removed from inventory", sel.invalidLabel.text())
            self.assertGreaterEqual(len(invalid_events), 1)

            # Verify chip tooltip & accessibleName expose invalid reason
            bad_chip = next(c for c in sel._chips if c.property("businessId") == "OPT-000002")
            self.assertTrue(bool(bad_chip.property("remoteInvalid")))
            self.assertIn("Sensor calibration expired", bad_chip.toolTip())
            self.assertIn("Sensor calibration expired", bad_chip.accessibleName())

            # One-click Remove Invalid button removes invalid IDs only
            sel.removeInvalidBtn.click()
            _flush()
            self.assertEqual(sel.selectedIds(), ["OPT-000001"])
            self.assertEqual(sel.invalidSelectedIds(), [])
            self.assertTrue(sel.invalidBanner.isHidden())
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
        finally:
            self._dispose(sel)

    def test_05_out_of_order_slow_query_rejected_by_epoch_guard(self) -> None:
        sel, src = self._make_selector(mode="multi")
        try:
            src.setSlowOutOfOrder(True)

            # Query 1 ("vision") is held pending
            sel.setSearchText("vision")
            _flush()
            self.assertEqual(sel.queryState(), "loading")
            self.assertEqual(src.pendingCount(), 1)

            # Query 2 ("lidar") executes off-thread and completes (latest query wins)
            sel.setSearchText("lidar")
            self.assertTrue(_wait_until(lambda: sel.queryState() == "ready"))
            _flush()
            self.assertEqual(sel.queryState(), "ready")
            self.assertEqual(sel.searchText(), "lidar")
            lidar_first_id = sel.optionsList.item(0).data(Qt.ItemDataRole.UserRole)
            self.assertIn("LiDAR", sel.optionsList.item(0).text())
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            stale_before = sel.ignoredStaleCount
            guard_stale_before = sel.epochGuard().staleDroppedCount

            # Now stale Query 1 response arrives late -> must be discarded!
            delivered = src.flushPending()
            _flush()
            self.assertEqual(delivered, 1)
            self.assertEqual(sel.ignoredStaleCount, stale_before + 1)
            self.assertGreater(sel.epochGuard().staleDroppedCount, guard_stale_before)
            # Current UI results remain "lidar" untouched
            self.assertEqual(sel.optionsList.item(0).data(Qt.ItemDataRole.UserRole), lidar_first_id)
            self.assertIn("LiDAR", sel.optionsList.item(0).text())
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
        finally:
            self._dispose(sel)

    def test_06_error_retry_empty_keyboard_bilingual_and_dispose(self) -> None:
        sel, src = self._make_selector(mode="multi", language="zh_CN")
        try:
            sel.show()
            _flush()

            # Error -> Retry recovery
            src.setInjectQueryError(True, "HTTP 503 Service Unavailable")
            sel.refresh()
            _flush()
            self.assertEqual(sel.queryState(), "error")
            self.assertIn("503", sel.errorDetailLabel.text())
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            src.setInjectQueryError(False)
            sel.retryBtn.click()
            _flush()
            self.assertEqual(sel.queryState(), "ready")
            self.assertEqual(sel.totalCount(), 100_000)

            # Empty state
            src.setSimulateEmpty(True)
            sel.refresh()
            _flush()
            self.assertEqual(sel.queryState(), "empty")
            src.setSimulateEmpty(False)
            sel.refresh()
            _flush()
            self.assertEqual(sel.queryState(), "ready")

            # Keyboard flow: Down -> Enter selects 2nd row (OPT-000002), PageDown -> page 2, Backspace removes
            sel.optionsList.setCurrentRow(0)
            sel.searchEdit.setFocus()
            _flush()
            QTest.keyClick(sel.searchEdit, Qt.Key.Key_Down)
            _flush()
            self.assertEqual(sel.optionsList.currentRow(), 1)
            QTest.keyClick(sel.searchEdit, Qt.Key.Key_Return)
            _flush()
            self.assertEqual(sel.selectedIds(), ["OPT-000002"])

            QTest.keyClick(sel.searchEdit, Qt.Key.Key_PageDown)
            _flush()
            self.assertEqual(sel.currentPage(), 2)

            QTest.keyClick(sel.searchEdit, Qt.Key.Key_PageUp)
            _flush()
            self.assertEqual(sel.currentPage(), 1)

            # Backspace on empty search input removes last selected chip in multi-mode
            self.assertEqual(sel.searchEdit.text(), "")
            QTest.keyClick(sel.searchEdit, Qt.Key.Key_Backspace)
            _flush()
            self.assertEqual(sel.selectedIds(), [])

            # Esc from optionsList returns focus cleanly to searchEdit
            sel.optionsList.setFocus()
            _flush()
            QTest.keyClick(sel.optionsList, Qt.Key.Key_Escape)
            _flush()
            self.assertIs(QApplication.focusWidget(), sel.searchEdit)

            # Bilingual switch updates accessible names & button labels
            self.assertEqual(sel.retryBtn.text(), "重试")
            self.assertTrue(bool(sel.searchEdit.accessibleName()))
            sel.setLanguage("en_US")
            _flush()
            self.assertEqual(sel.retryBtn.text(), "Retry")
            self.assertEqual(sel.removeInvalidBtn.text(), "Remove Invalid")
            self.assertIn("search", sel.searchEdit.accessibleName().lower())

            # Dispose cancels pending requests and leaves zero active scopes
            src.setHoldNextQuery(True)
            sel.setSearchText("gateway")
            sel.dispose()
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
            # Idempotent second dispose
            sel.dispose()
        finally:
            self._dispose(sel)

    def test_07_demo_app_layout_a11y_contrast_at_900x640(self) -> None:
        prev_mat = designTokens.materialMode()
        try:
            for theme_name, theme_val, mat_mode in (
                ("light", Theme.LIGHT, MaterialMode.SOLID),
                ("dark", Theme.DARK, MaterialMode.SOLID),
                ("high_contrast", Theme.LIGHT, MaterialMode.HIGH_CONTRAST),
            ):
                with self.subTest(theme=theme_name):
                    setTheme(theme_val, save=False)
                    designTokens.setMaterialMode(mat_mode)
                    clear_surface_cache()

                    win = RemoteSelectorDemoWindow(language="zh_CN")
                    try:
                        win.resize(900, 640)
                        win.show()
                        _flush()

                        page = win.page
                        self.assertIsInstance(page, RemoteSelectorDemoPage)
                        interactive = _collect_interactive_widgets(page)
                        overlaps = find_sibling_overlaps(page, widgets=interactive)
                        hit_failures = check_hit_targets(page, interactive)
                        clipped = check_text_clipping(interactive)
                        missing_a11y = check_accessible_names(interactive)
                        contrast = check_wcag_contrasts(page)
                        tab_esc = check_tab_and_esc(
                            page,
                            page.singleSelector.searchEdit,
                        )

                        self.assertEqual(overlaps, [], f"{theme_name} overlaps: {overlaps}")
                        self.assertEqual(hit_failures, [], f"{theme_name} hit failures: {hit_failures}")
                        self.assertEqual(clipped, [], f"{theme_name} clipped buttons: {clipped}")
                        self.assertEqual(missing_a11y, [], f"{theme_name} missing a11y: {missing_a11y}")
                        self.assertTrue(contrast["ok"], f"{theme_name} contrast failures: {contrast['failures']}")
                        self.assertTrue(tab_esc["ok"], f"{theme_name} tab/esc failed: {tab_esc}")
                    finally:
                        win.shutdown()
                        win.close()
                        win.deleteLater()
                        _flush()
        finally:
            setTheme(Theme.LIGHT, save=False)
            designTokens.setMaterialMode(prev_mat)
            clear_surface_cache()

    def test_08_fresh_subprocess_zero_heavy_optional_deps(self) -> None:
        data = _run_python(
            "import json, sys; "
            "from qfluentwidgets.components.data_workspace.remote_selector import ("
            "RemoteOption, RemoteOptionPage, RemoteOptionSource, "
            "Deterministic100kRemoteOptionSource, RemoteSearchSelector, "
            "RemoteSingleSelector, RemoteMultiSelector"
            "); "
            "print(json.dumps({"
            "'heavy': [m for m in ('numpy', 'vispy', 'open3d', 'PIL') if m in sys.modules]"
            "}))"
        )
        self.assertEqual(data["heavy"], [], f"Heavy optional deps unexpectedly loaded: {data}")

    def test_09_revalidate_merges_by_item_version_and_detects_real_deletion(self) -> None:
        # Adding B while A is resolving must never invalidate B or delete it.
        src = _DeferredResolveSource(100_000)
        sel = RemoteMultiSelector(source=src, autoFetch=False)
        sel.resize(720, 520)
        sel.show()
        _flush()
        try:
            alpha = RemoteOption("A", "Alpha")
            sel.selectOption(alpha)
            sel.revalidateSelection()
            self.assertEqual(len(src.resolveRequests), 1)
            self.assertEqual(src.resolveRequests[0][0], ["A"])
            beta = RemoteOption("B", "Beta")
            sel.selectOption(beta)
            src.resolveRequests[0][1]({"A": alpha})
            _flush()
            self.assertEqual(sel.selectedIds(), ["A", "B"])
            self.assertEqual(sel.validSelectedIds(), ["A", "B"])
            self.assertEqual(sel.invalidSelectedIds(), [])
            self.assertEqual(sel.removeInvalidSelections(), 0)
            self.assertEqual(sel.selectedIds(), ["A", "B"])
        finally:
            self._dispose(sel)

        # Clearing and re-selecting the same ID with a new label must not be
        # overwritten by the stale response for the previous selection.
        src = _DeferredResolveSource(100_000)
        sel = RemoteMultiSelector(source=src, autoFetch=False)
        try:
            old_alpha = RemoteOption("A", "Alpha")
            sel.selectOption(old_alpha)
            sel.revalidateSelection()
            sel.clearSelection()
            sel.selectOption(RemoteOption("A", "New Alpha"))
            src.resolveRequests[0][1]({"A": old_alpha})
            _flush()
            self.assertEqual(sel.selectedIds(), ["A"])
            self.assertEqual([o.label for o in sel.selectedOptions()], ["New Alpha"])
            self.assertEqual(sel.invalidSelectedIds(), [])
        finally:
            self._dispose(sel)

        # Clearing while a resolve is pending must not resurrect or invalidate.
        src = _DeferredResolveSource(100_000)
        sel = RemoteMultiSelector(source=src, autoFetch=False)
        try:
            gamma = RemoteOption("G", "Gamma")
            sel.selectOption(gamma)
            sel.revalidateSelection()
            sel.clearSelection()
            src.resolveRequests[0][1]({"G": gamma})
            _flush()
            self.assertEqual(sel.selectedIds(), [])
            self.assertEqual(sel.invalidSelectedIds(), [])
        finally:
            self._dispose(sel)

        # Real remote deletion and fresh label updates are still detected.
        src = _DeferredResolveSource(100_000)
        sel = RemoteMultiSelector(source=src, autoFetch=False, language="en_US")
        try:
            first = RemoteOption("X", "Old X")
            second = RemoteOption("Y", "Yankee")
            sel.selectOption(first)
            sel.selectOption(second)
            sel.revalidateSelection()
            self.assertEqual(src.resolveRequests[-1][0], ["X", "Y"])
            fresh_x = RemoteOption("X", "Fresh X")
            src.resolveRequests[-1][1]({"X": fresh_x})
            _flush()
            self.assertEqual(sel.selectedIds(), ["X", "Y"])
            self.assertEqual(sel.validSelectedIds(), ["X"])
            self.assertEqual(sel.invalidSelectedIds(), ["Y"])
            self.assertEqual(sel.selectedOptions()[0].label, "Fresh X")
            self.assertEqual(sel.selectedOptions()[1].invalidReason, "Option no longer exists")
            self.assertFalse(sel.invalidBanner.isHidden())
        finally:
            self._dispose(sel)

        # Re-selecting the same ID while a deletion-bearing response is pending
        # must keep the new selection valid.
        src = _DeferredResolveSource(100_000)
        sel = RemoteMultiSelector(source=src, autoFetch=False)
        try:
            old_z = RemoteOption("Z", "Old Z")
            sel.selectOption(old_z)
            sel.revalidateSelection()
            sel.clearSelection()
            sel.selectOption(RemoteOption("Z", "New Z"))
            src.resolveRequests[-1][1]({})
            _flush()
            self.assertEqual(sel.selectedIds(), ["Z"])
            self.assertEqual(sel.invalidSelectedIds(), [])
            self.assertEqual([o.label for o in sel.selectedOptions()], ["New Z"])
        finally:
            self._dispose(sel)

    def test_10_cancelled_pages_cleanup_and_request_pairing(self) -> None:
        # Review repro: pages 2..21 held+superseded, page 22 immediate, then flush.
        src = Deterministic100kRemoteOptionSource()
        sel = RemoteMultiSelector(source=src)
        sel.resize(720, 520)
        sel.show()
        _flush()
        try:
            for page in range(2, 22):
                src.setHoldNextQuery()
                sel.goToPage(page)
            sel.goToPage(22)
            src.flushPending()
            _flush()
            stats = sel.cacheStats()
            self.assertEqual(sel.currentPage(), 22)
            self.assertEqual(sel.queryState(), "ready")
            self.assertEqual(src.pendingCount(), 0)
            self.assertEqual(stats["inFlightPages"], 0)
            self.assertEqual(stats["activeScopes"], 0)
            self.assertLessEqual(stats["residentPages"], 3)
            self.assertEqual(sel.cache().stats()["inFlightPages"], 0)
        finally:
            self._dispose(sel)

        # Pairing: stale/duplicate/error/dispose belong to one specific request.
        manual = _ManualFetchSource()
        sel = RemoteMultiSelector(source=manual, autoFetch=False, pageSize=50)
        sel.resize(720, 520)
        sel.show()
        _flush()
        try:
            sel.refresh()
            _flush()
            c0 = manual.calls[-1]
            self.assertEqual(c0["page"], 1)
            c0["onSuccess"](_page_for(1, 200, 50, "P1"))
            _flush()
            self.assertEqual(sel.queryState(), "ready")
            self.assertEqual(sel.totalCount(), 200)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Same-page retry while loading: old request cancelled, new pending.
            sel.goToPage(2)
            _flush()
            c1 = manual.calls[-1]
            self.assertEqual(c1["page"], 2)
            self.assertTrue(sel.cache().isPageInFlight(1))
            sel.goToPage(2)
            _flush()
            c2 = manual.calls[-1]
            self.assertEqual(c2["page"], 2)
            self.assertIsNot(c1, c2)
            self.assertTrue(c1["cancelled"])
            self.assertFalse(c2["cancelled"])
            self.assertTrue(sel.cache().isPageInFlight(1))

            # Late duplicate success/error from the old request must not cancel
            # the newer cache token nor change state.
            stale_before = sel.ignoredStaleCount
            c1["onSuccess"](_page_for(2, 200, 50, "OLD"))
            c1["onError"]("stale failure")
            _flush()
            self.assertEqual(sel.ignoredStaleCount, stale_before + 2)
            self.assertEqual(sel.queryState(), "loading")
            self.assertTrue(sel.cache().isPageInFlight(1))
            self.assertFalse(c2["cancelled"])

            c2["onSuccess"](_page_for(2, 200, 50, "NEW"))
            _flush()
            self.assertEqual(sel.queryState(), "ready")
            self.assertEqual(sel.currentPage(), 2)
            self.assertTrue(sel.optionsList.item(0).text().startswith("NEW 51"))
            self.assertEqual(sel.cacheStats()["inFlightPages"], 0)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Duplicate completion of the accepted request is ignored cleanly.
            stale_before = sel.ignoredStaleCount
            c2["onSuccess"](_page_for(2, 200, 50, "DUP"))
            _flush()
            self.assertEqual(sel.ignoredStaleCount, stale_before + 1)
            self.assertEqual(sel.queryState(), "ready")
            self.assertEqual(sel.cacheStats()["inFlightPages"], 0)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Error path releases the cache token and allows a clean retry.
            sel.goToPage(3)
            _flush()
            c3 = manual.calls[-1]
            self.assertEqual(c3["page"], 3)
            c3["onError"]("HTTP 500")
            _flush()
            self.assertEqual(sel.queryState(), "error")
            self.assertIn("500", sel.lastError())
            self.assertEqual(sel.cacheStats()["inFlightPages"], 0)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            sel.refresh()
            _flush()
            c3b = manual.calls[-1]
            self.assertEqual(c3b["page"], 3)
            c3b["onSuccess"](_page_for(3, 200, 50, "N3"))
            _flush()
            self.assertEqual(sel.queryState(), "ready")
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Late response from the failed request cannot cancel/overwrite retry.
            stale_before = sel.ignoredStaleCount
            c3["onSuccess"](_page_for(3, 200, 50, "OLD3"))
            _flush()
            self.assertEqual(sel.ignoredStaleCount, stale_before + 1)
            self.assertTrue(sel.optionsList.item(0).text().startswith("N3 101"))
            self.assertEqual(sel.cacheStats()["inFlightPages"], 0)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Dispose pairs with the active request and late completion is inert.
            sel.goToPage(4)
            _flush()
            c4 = manual.calls[-1]
            self.assertEqual(c4["page"], 4)
            self.assertTrue(sel.cache().isPageInFlight(3))
            sel.dispose()
            self.assertTrue(c4["cancelled"])
            stats = sel.cacheStats()
            self.assertEqual(stats["inFlightPages"], 0)
            self.assertEqual(stats["activeScopes"], 0)
            c4["onSuccess"](_page_for(4, 200, 50, "LATE"))
            _flush()
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
        finally:
            self._dispose(sel)

    def test_11_index_cache_bounded_and_search_off_gui_thread(self) -> None:
        app = QApplication.instance()
        self.assertIsNotNone(app)
        main_thread = app.thread()

        # 100k exact-ID branch must obey the strict cache bound too.
        src = Deterministic100kRemoteOptionSource(100_000)
        got: list[RemoteOptionPage] = []
        errors: list[str] = []
        for n in range(1, 101):
            src.fetchPage(f"OPT-{n:06d}", 1, 50, got.append, errors.append)
        self.assertEqual(errors, [])
        self.assertEqual(len(got), 100)
        self.assertEqual(got[-1].totalCount, 1)
        self.assertLessEqual(len(src._queryIndexCache), 16)

        # Error/empty fast contracts remain synchronous.
        src.setInjectQueryError(True, "E")
        src.fetchPage("x", 1, 50, got.append, errors.append)
        self.assertEqual(errors, ["E"])
        errors.clear()
        src.setInjectQueryError(False)
        src.setSimulateEmpty(True)
        before = len(got)
        src.fetchPage("x", 1, 50, got.append, errors.append)
        self.assertEqual(len(got), before + 1)
        self.assertEqual(got[-1].totalCount, 0)
        src.setSimulateEmpty(False)

        # General scan branch also keeps the cache strictly <= 16 keys.
        src_small = Deterministic100kRemoteOptionSource(3_000)
        queries = [
            "sensor", "zone a", "notfound", "lidar", "vision", "gateway",
            "storage", "actuator", "opt-000", "0001", "standard", "bay 03",
            "zone b", "zone c", "zone d", "zone e", "zone f", "zone g",
            "zone h", "123", "opt-00",
        ]
        for q in queries:
            src_small._matching_indices(q)
            self.assertLessEqual(len(src_small._queryIndexCache), 16)
        for n in range(1, 20):
            src_small._matching_indices(f"opt-{n:06d}")
            self.assertLessEqual(len(src_small._queryIndexCache), 16)

        # Heavy scan starts off the GUI thread, does not block the caller and
        # delivers its callback back on the GUI thread.
        src_async = Deterministic100kRemoteOptionSource(100_000)
        result: dict = {}

        def on_scan(page: RemoteOptionPage) -> None:
            result["thread"] = QThread.currentThread()
            result["page"] = page

        started = perf_counter()
        src_async.fetchPage("sensor", 1, 50, on_scan, errors.append)
        elapsed_ms = (perf_counter() - started) * 1000.0
        self.assertNotIn("page", result)
        self.assertLess(elapsed_ms, 45.0)
        self.assertTrue(_wait_until(lambda: "page" in result))
        self.assertEqual(errors, [])
        self.assertEqual(result["thread"], main_thread)
        self.assertEqual(result["page"].totalCount, 16669)
        self.assertLessEqual(len(src_async._queryIndexCache), 16)

        # Callback from a background caller thread is also marshalled to GUI.
        src_bg = Deterministic100kRemoteOptionSource(100_000)
        bg_result: dict = {}

        def on_bg_scan(page: RemoteOptionPage) -> None:
            bg_result["thread"] = QThread.currentThread()
            bg_result["page"] = page

        def _bg_call() -> None:
            src_bg.fetchPage("zone a", 1, 50, on_bg_scan, errors.append)

        worker = threading.Thread(target=_bg_call)
        worker.start()
        worker.join(5.0)
        self.assertTrue(_wait_until(lambda: "page" in bg_result))
        self.assertEqual(bg_result["thread"], main_thread)
        self.assertEqual(bg_result["page"].totalCount, 12500)

        # Selector search initiation stays non-blocking and state transitions
        # occur on the GUI thread.
        sel = RemoteMultiSelector(source=Deterministic100kRemoteOptionSource(100_000))
        sel.resize(720, 520)
        sel.show()
        _flush()
        try:
            state_threads: list = []
            sel.queryStateChanged.connect(lambda _s: state_threads.append(QThread.currentThread()))
            started = perf_counter()
            sel.setSearchText("sensor")
            init_ms = (perf_counter() - started) * 1000.0
            self.assertEqual(sel.queryState(), "loading")
            self.assertLess(init_ms, 45.0)
            self.assertTrue(_wait_until(lambda: sel.queryState() == "ready"))
            self.assertEqual(sel.totalCount(), 16669)
            self.assertTrue(state_threads)
            self.assertTrue(all(t == main_thread for t in state_threads))
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
        finally:
            self._dispose(sel)

    def test_12_dense_chips_overflow_and_full_list_keyboard(self) -> None:
        sel = RemoteMultiSelector(source=Deterministic100kRemoteOptionSource(), autoFetch=False)
        sel.resize(720, 520)
        sel.show()
        _flush()
        try:
            options = [RemoteOption(str(i), f"Standard Sensor {i}") for i in range(60)]
            sel.setSelectedOptions(options[:3])
            _flush()
            self.assertEqual(len(sel._chips), 3)
            self.assertTrue(sel.chipsOverflowBtn.isHidden())
            first_chip = sel._chipById["0"]
            first_item = sel._chips[0]
            for chip in sel._chips:
                self.assertTrue(sel.chipsContainer.rect().contains(chip.geometry()))

            # Incremental add: existing chip objects are reused, never rebuilt.
            sel.selectOption(options[3])
            _flush()
            self.assertIs(sel._chipById["0"], first_chip)
            self.assertIs(sel._chips[0], first_item)

            for idx in range(4, 30):
                sel.selectOption(options[idx])
            _flush()
            self.assertEqual(len(sel.selectedIds()), 30)
            visible = len(sel._chips)
            self.assertGreater(visible, 0)
            self.assertLess(visible, 30)
            self.assertIs(sel._chipById["0"], first_chip)
            self.assertFalse(sel.chipsOverflowBtn.isHidden())
            remaining = 30 - visible
            overflow_text = sel.chipsOverflowBtn.text()
            self.assertIn("另外", overflow_text)
            self.assertIn(str(remaining), overflow_text)
            self.assertTrue(bool(sel.chipsOverflowBtn.accessibleName()))
            for chip in sel._chips:
                self.assertTrue(sel.chipsContainer.rect().contains(chip.geometry()))
            chip_h = max(c.sizeHint().height() for c in sel._chips)
            margins = sel.chipsLayout.contentsMargins()
            max_two_rows = (
                chip_h * 2
                + sel.chipsLayout.verticalSpacing()
                + margins.top()
                + margins.bottom()
                + 8
            )
            self.assertLessEqual(sel.chipsContainer.height(), max_two_rows)
            self.assertGreaterEqual(sel.optionsList.height(), 140)

            # 60 selected: still bounded first screen, no clipped chips.
            sel.setSelectedOptions(options[:60])
            _flush()
            self.assertEqual(len(sel.selectedIds()), 60)
            visible60 = len(sel._chips)
            self.assertGreater(visible60, 0)
            self.assertLess(visible60, 60)
            for chip in sel._chips:
                self.assertTrue(sel.chipsContainer.rect().contains(chip.geometry()))
            self.assertLessEqual(sel.chipsContainer.height(), max_two_rows)
            self.assertIn(str(60 - visible60), sel.chipsOverflowBtn.text())

            # Full list popup is keyboard operable and can remove the last item.
            sel.chipsOverflowBtn.click()
            _flush()
            popup = sel.selectedListPopup
            self.assertIsNotNone(popup)
            self.assertTrue(popup.isVisible())
            lw = popup.listWidget
            self.assertEqual(lw.count(), 60)
            lw.setFocus()
            lw.setCurrentRow(lw.count() - 1)
            _flush()
            last_id = sel.selectedIds()[-1]
            self.assertEqual(lw.currentItem().data(Qt.ItemDataRole.UserRole), last_id)
            QTest.keyClick(lw, Qt.Key.Key_Delete)
            _flush()
            self.assertEqual(len(sel.selectedIds()), 59)
            self.assertNotIn(last_id, sel.selectedIds())
            self.assertEqual(lw.count(), 59)
            self.assertEqual(lw.currentRow(), 58)
            self.assertTrue(popup.isVisible())

            # Return/Enter also removes the newly last item; selection/popup stay consistent.
            new_last = sel.selectedIds()[-1]
            QTest.keyClick(lw, Qt.Key.Key_Return)
            _flush()
            self.assertEqual(len(sel.selectedIds()), 58)
            self.assertNotIn(new_last, sel.selectedIds())
            self.assertEqual(lw.count(), 58)

            QTest.keyClick(lw, Qt.Key.Key_Escape)
            _flush()
            self.assertIsNone(sel.selectedListPopup)

            # Bilingual overflow copy and accessible name update without rebuild.
            sel.setLanguage("en_US")
            _flush()
            rem = len(sel.selectedIds()) - len(sel._chips)
            self.assertIn("more", sel.chipsOverflowBtn.text().lower())
            self.assertIn(str(rem), sel.chipsOverflowBtn.text())
            self.assertIn("more", sel.chipsOverflowBtn.accessibleName().lower())
            self.assertIs(sel._chipById[sel._chips[0].property("businessId")], sel._chips[0])
            sel.setLanguage("zh_CN")
            _flush()
            self.assertIn("另外", sel.chipsOverflowBtn.text())

            # Last visible chip is keyboard removable as well.
            sel.setSelectedOptions(options[:3])
            _flush()
            self.assertEqual(len(sel._chips), 3)
            last_chip = sel._chips[-1]
            last_visible_id = str(last_chip.property("businessId"))
            last_chip.setFocus()
            _flush()
            QTest.keyClick(last_chip, Qt.Key.Key_Delete)
            _flush()
            self.assertNotIn(last_visible_id, sel.selectedIds())
            self.assertEqual(len(sel.selectedIds()), 2)
        finally:
            self._dispose(sel)

    def test_13_real_indicator_accessibility_states_and_bilingual(self) -> None:
        for mode_cls, mode_name in (
            (RemoteMultiSelector, "multi"),
            (RemoteSingleSelector, "single"),
        ):
            with self.subTest(mode=mode_name):
                sel = mode_cls(
                    source=Deterministic100kRemoteOptionSource(),
                    autoFetch=False,
                    language="zh_CN",
                )
                sel.resize(720, 520)
                sel.show()
                _flush()
                try:
                    options = [
                        RemoteOption("1", "Alpha", description="first"),
                        RemoteOption("2", "Beta", enabled=False),
                        RemoteOption(
                            "3",
                            "Gamma",
                            invalid=True,
                            invalidReason="服务端失效",
                        ),
                        RemoteOption("4", "Delta", group="G"),
                    ]
                    sel.setSelectedOptions([options[0], options[2]])
                    sel._currentItems = list(options)
                    sel._render_option_items()
                    _flush()
                    selected_ids = sel.selectedIds()
                    expected_selected = ["3"] if mode_name == "single" else ["1", "3"]
                    self.assertEqual(selected_ids, expected_selected)

                    for idx, opt in enumerate(options):
                        item = sel.optionsList.item(idx)
                        text = item.text()
                        self.assertIsNotNone(item)
                        self.assertNotRegex(text, r"\[[ xX]?\]|\(\*\)")
                        self.assertIn(opt.label, text)
                        self.assertIn(opt.id, text)
                        expected_state = (
                            Qt.CheckState.Checked
                            if opt.id in selected_ids
                            else Qt.CheckState.Unchecked
                        )
                        self.assertEqual(
                            item.data(Qt.ItemDataRole.CheckStateRole),
                            expected_state,
                        )
                        self.assertTrue(
                            bool(item.flags() & Qt.ItemFlag.ItemIsUserCheckable)
                        )

                    # Current/focus row is distinct from checked selection.
                    sel.searchEdit.setFocus()
                    sel.optionsList.setCurrentRow(1)
                    _flush()
                    self.assertEqual(sel.optionsList.currentRow(), 1)
                    current_item = sel.optionsList.item(1)
                    self.assertEqual(
                        current_item.data(Qt.ItemDataRole.CheckStateRole),
                        Qt.CheckState.Unchecked,
                    )
                    checked_item = sel.optionsList.item(2)
                    self.assertEqual(
                        checked_item.data(Qt.ItemDataRole.CheckStateRole),
                        Qt.CheckState.Checked,
                    )

                    iface = QAccessible.queryAccessibleInterface(sel.optionsList)
                    self.assertIsNotNone(iface)
                    self.assertEqual(iface.childCount(), 4)
                    for idx, opt in enumerate(options):
                        child = iface.child(idx)
                        state = child.state()
                        self.assertTrue(state.checkable)
                        self.assertEqual(
                            bool(state.checked),
                            opt.id in selected_ids,
                        )
                        name = child.text(QAccessible.Text.Name)
                        desc = child.text(QAccessible.Text.Description)
                        self.assertIn(opt.label, name)
                        self.assertIn(opt.id, name)
                        if opt.invalid:
                            self.assertIn("已失效", name)
                            self.assertIn("服务端失效", desc)
                        elif not opt.enabled:
                            self.assertIn("已禁用", name)
                            self.assertIn("已禁用", desc)

                    # English copy updates item text, accessible states and descriptions.
                    sel.setLanguage("en_US")
                    _flush()
                    texts = [sel.optionsList.item(i).text() for i in range(4)]
                    for text in texts:
                        self.assertNotRegex(text, r"\[[ xX]?\]|\(\*\)")
                    self.assertIn("Disabled", texts[1])
                    self.assertIn("Invalid", texts[2])
                    iface = QAccessible.queryAccessibleInterface(sel.optionsList)
                    self.assertIsNotNone(iface)
                    self.assertIn(
                        "Disabled",
                        iface.child(1).text(QAccessible.Text.Name),
                    )
                    self.assertIn(
                        "Invalid",
                        iface.child(2).text(QAccessible.Text.Name),
                    )
                    self.assertIn(
                        "Invalid reason",
                        iface.child(2).text(QAccessible.Text.Description),
                    )
                    self.assertEqual(
                        bool(iface.child(0).state().checked),
                        "1" in selected_ids,
                    )

                    pixmap = sel.grab()
                    self.assertFalse(pixmap.isNull())
                finally:
                    self._dispose(sel)

    def test_14_worker_scan_error_recovers_and_retries(self) -> None:
        app = QApplication.instance()
        main_thread = app.thread()
        hook_errors: list[str] = []
        original_hook = sys.excepthook

        def _hook(_typ, exc, _tb) -> None:
            hook_errors.append(str(exc))

        sys.excepthook = _hook
        src = _FlakyScanSource(100_000)
        sel = RemoteMultiSelector(source=src)
        sel.resize(720, 520)
        sel.show()
        _flush()
        try:
            state_threads: list = []
            sel.queryStateChanged.connect(
                lambda _s: state_threads.append(QThread.currentThread())
            )
            src.failScans = True
            sel.setSearchText("sensor")
            self.assertTrue(_wait_until(lambda: sel.queryState() == "error"))
            _flush()
            self.assertEqual(hook_errors, [])
            self.assertIn("scan failed", sel.lastError())
            stats = sel.cacheStats()
            self.assertEqual(stats["inFlightPages"], 0)
            self.assertEqual(stats["activeScopes"], 0)
            self.assertTrue(state_threads)
            self.assertTrue(all(t == main_thread for t in state_threads))

            # Error state must release the request so retry can succeed.
            src.failScans = False
            sel.refresh()
            self.assertEqual(sel.queryState(), "loading")
            self.assertTrue(_wait_until(lambda: sel.queryState() == "ready"))
            self.assertEqual(sel.totalCount(), 16669)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
            self.assertEqual(sel.cacheStats()["inFlightPages"], 0)

            # Direct source contract: background scan error reaches onError on GUI.
            direct_errors: list[str] = []
            error_threads: list = []

            def on_direct_error(message: str) -> None:
                direct_errors.append(message)
                error_threads.append(QThread.currentThread())

            src2 = _FlakyScanSource(100_000)
            src2.failScans = True
            src2.fetchPage("lidar", 1, 50, lambda _p: None, on_direct_error)
            self.assertTrue(_wait_until(lambda: bool(direct_errors)))
            self.assertEqual(direct_errors, ["scan failed"])
            self.assertEqual(error_threads, [main_thread])
            self.assertEqual(hook_errors, [])
        finally:
            sys.excepthook = original_hook
            self._dispose(sel)

    def test_15_background_bridge_affinity_and_threaded_source_callbacks(self) -> None:
        app = QApplication.instance()
        main_thread = app.thread()

        # Source constructed in a worker thread whose event loop exits immediately.
        created = []
        maker = threading.Thread(target=lambda: created.append(Deterministic100kRemoteOptionSource()))
        maker.start()
        maker.join(5.0)
        background_source = created[0]
        got = []

        def ask() -> None:
            background_source.fetchPage(
                "sensor",
                1,
                50,
                lambda page: got.append((QThread.currentThread(), page.totalCount)),
                lambda msg: got.append(("error", msg)),
            )

        caller = threading.Thread(target=ask)
        caller.start()
        caller.join(5.0)
        self.assertTrue(_wait_until(lambda: bool(got)))
        self.assertEqual(got, [(main_thread, 16669)])

        # Custom source async callbacks (fetch + resolve) are marshalled to GUI.
        src = _ThreadedCallbackSource()
        sel = RemoteMultiSelector(source=src, autoFetch=False)
        sel.resize(720, 520)
        sel.show()
        _flush()
        try:
            state_threads: list = []
            sel.queryStateChanged.connect(
                lambda _s: state_threads.append(QThread.currentThread())
            )
            sel.refresh()
            _flush()
            c0 = src.fetchCalls[-1]
            self.assertEqual(sel.queryState(), "loading")
            _call_in_thread(c0["onSuccess"], _page_for(1, 200, 50, "T"))
            self.assertTrue(_wait_until(lambda: sel.queryState() == "ready"))
            self.assertEqual(sel.totalCount(), 200)
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
            self.assertTrue(all(t == main_thread for t in state_threads))

            # Duplicate callbacks from a worker thread: first applies, second is stale.
            sel.goToPage(2)
            _flush()
            c1 = src.fetchCalls[-1]
            self.assertEqual(c1["page"], 2)
            stale_before = sel.ignoredStaleCount

            def _twice() -> None:
                c1["onSuccess"](_page_for(2, 200, 50, "T2"))
                c1["onSuccess"](_page_for(2, 200, 50, "DUP"))

            _call_in_thread(_twice)
            self.assertTrue(
                _wait_until(lambda: sel.queryState() == "ready" and sel.currentPage() == 2)
            )
            _flush()
            self.assertEqual(sel.ignoredStaleCount, stale_before + 1)
            self.assertTrue(sel.optionsList.item(0).text().startswith("T2 51"))
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Background error callback -> error state; background retry succeeds.
            sel.goToPage(3)
            _flush()
            c2 = src.fetchCalls[-1]
            _call_in_thread(c2["onError"], "boom async")
            self.assertTrue(_wait_until(lambda: sel.queryState() == "error"))
            self.assertIn("boom async", sel.lastError())
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
            sel.refresh()
            _flush()
            c3 = src.fetchCalls[-1]
            _call_in_thread(c3["onSuccess"], _page_for(3, 200, 50, "T3"))
            self.assertTrue(
                _wait_until(lambda: sel.queryState() == "ready" and sel.currentPage() == 3)
            )
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Async resolve callback from a worker thread updates selection on GUI.
            selection_threads: list = []
            sel.invalidSelectionChanged.connect(
                lambda _items: selection_threads.append(QThread.currentThread())
            )
            sel.setSelectedOptions(
                [RemoteOption("A", "Alpha"), RemoteOption("B", "Beta")]
            )
            sel.revalidateSelection()
            r0 = src.resolveCalls[-1]
            self.assertEqual(r0["ids"], ["A", "B"])
            _call_in_thread(
                r0["onSuccess"],
                {
                    "A": RemoteOption("A", "Alpha"),
                    "B": RemoteOption("B", "Beta", invalid=True, invalidReason="gone"),
                },
            )
            self.assertTrue(_wait_until(lambda: sel.invalidSelectedIds() == ["B"]))
            self.assertTrue(selection_threads)
            self.assertTrue(all(t == main_thread for t in selection_threads))
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)

            # Duplicate resolve callback is ignored as stale.
            stale_before = sel.ignoredStaleCount
            _call_in_thread(
                r0["onSuccess"],
                {"A": RemoteOption("A", "HACK")},
            )
            _flush()
            self.assertEqual(sel.ignoredStaleCount, stale_before + 1)
            self.assertEqual(sel.invalidSelectedIds(), ["B"])
            self.assertEqual(sel.selectedOptions()[0].label, "Alpha")

            # Dispose before late background callbacks: inert, no leak/crash.
            sel.goToPage(4)
            _flush()
            c4 = src.fetchCalls[-1]
            sel.setSelectedOptions([RemoteOption("C", "Gamma")])
            sel.revalidateSelection()
            r1 = src.resolveCalls[-1]
            sel.dispose()
            self.assertTrue(c4["cancelled"])
            self.assertTrue(r1["cancelled"])
            _call_in_thread(c4["onSuccess"], _page_for(4, 200, 50, "LATE"))
            _call_in_thread(c4["onError"], "late error")
            _call_in_thread(r1["onSuccess"], {"C": RemoteOption("C", "Gamma")})
            _flush()
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
            self.assertEqual(sel.cacheStats()["inFlightPages"], 0)
        finally:
            self._dispose(sel)

        # Synchronous custom source callbacks remain synchronous on the GUI thread.
        class _SyncSource(RemoteOptionSource):
            def fetchPage(self, query, page, pageSize, onSuccess, onError):
                onSuccess(_page_for(page, 10, pageSize, "SYNC"))
                return lambda: None

            def resolveByIds(self, ids, onSuccess, onError):
                onSuccess(
                    {
                        opt_id: RemoteOption(
                            opt_id, opt_id, invalid=True, invalidReason="sync invalid"
                        )
                        for opt_id in ids
                    }
                )
                return lambda: None

        sel_sync = RemoteMultiSelector(source=_SyncSource(), autoFetch=False)
        try:
            sel_sync.refresh()
            self.assertEqual(sel_sync.queryState(), "ready")
            self.assertEqual(sel_sync.totalCount(), 10)
            sel_sync.selectOption(RemoteOption("S1", "Sync"))
            sel_sync.revalidateSelection()
            self.assertEqual(sel_sync.invalidSelectedIds(), ["S1"])
            self.assertEqual(sel_sync.cacheStats()["activeScopes"], 0)
        finally:
            self._dispose(sel_sync)

    def test_16_reentrant_loading_signal_does_not_leak_old_page_fetch(self) -> None:
        src = _RecordingFetchSource(100_000)
        sel = RemoteMultiSelector(source=src)
        sel.resize(720, 520)
        sel.show()
        _flush()
        try:
            self.assertEqual(sel.currentPage(), 1)
            self.assertEqual(sel.queryState(), "ready")
            src.fetchedPages.clear()

            def _switch(state: str) -> None:
                if state == "loading":
                    sel.goToPage(3)

            sel.queryStateChanged.connect(_switch)
            sel.goToPage(2)
            self.assertTrue(
                _wait_until(lambda: sel.queryState() == "ready" and sel.currentPage() == 3)
            )
            self.assertEqual(sel.currentPage(), 3)
            self.assertEqual(src.fetchedPages, [3])
            stats = sel.cacheStats()
            self.assertEqual(stats["inFlightPages"], 0)
            self.assertEqual(stats["activeScopes"], 0)
        finally:
            self._dispose(sel)

        # Reentrant dispose during loading signal must not start a page fetch.
        src2 = _RecordingFetchSource(100_000)
        sel2 = RemoteMultiSelector(source=src2)
        sel2.resize(720, 520)
        sel2.show()
        _flush()
        try:
            src2.fetchedPages.clear()

            def _dispose_on_loading(state: str) -> None:
                if state == "loading":
                    sel2.dispose()

            sel2.queryStateChanged.connect(_dispose_on_loading)
            sel2.goToPage(2)
            _flush()
            self.assertTrue(sel2.disposed())
            self.assertEqual(src2.fetchedPages, [])
            self.assertEqual(sel2.cacheStats()["inFlightPages"], 0)
            self.assertEqual(sel2.cacheStats()["activeScopes"], 0)
        finally:
            self._dispose(sel2)

    def test_17_version_change_rescans_asynchronously_and_is_cancellable(self) -> None:
        app = QApplication.instance()
        main_thread = app.thread()
        src = _GatedScanSource(100_000)
        sel = RemoteMultiSelector(source=src)
        sel.resize(720, 520)
        sel.show()
        _flush()
        try:
            sel.setSearchText("sensor")
            self.assertTrue(_wait_until(lambda: len(src.scanCalls) == 1))
            self.assertNotEqual(src.scanCalls[0][1], main_thread)

            # Mutate dataset while the first scan is in flight.
            src.deleteOption("OPT-000001", "removed during scan")
            src.releaseScan(0)
            self.assertTrue(_wait_until(lambda: len(src.scanCalls) >= 2))
            rescan = src.scanCalls[1]
            self.assertNotEqual(rescan[1], main_thread)
            self.assertEqual(rescan[0], "sensor")
            self.assertIn("OPT-000001", rescan[3])
            self.assertEqual(src.guiSyncScanCalls, 0)

            # Start a new query while the rescan is still blocked: old rescan is
            # cancelled and its result cannot overwrite the new query.
            sel.setSearchText("lidar")
            self.assertTrue(_wait_until(lambda: len(src.scanCalls) >= 3))
            self.assertNotEqual(src.scanCalls[2][1], main_thread)
            src.releaseScan(1)
            src.releaseScan(2)
            self.assertTrue(
                _wait_until(
                    lambda: sel.queryState() == "ready" and sel.searchText() == "lidar"
                )
            )
            _flush()
            self.assertEqual(sel.searchText(), "lidar")
            self.assertEqual(sel.totalCount(), 16666)
            self.assertIn("LiDAR", sel.optionsList.item(0).text())
            self.assertEqual(sel.cacheStats()["activeScopes"], 0)
            self.assertEqual(sel.cacheStats()["inFlightPages"], 0)
            self.assertEqual(src.guiSyncScanCalls, 0)
        finally:
            self._dispose(sel)

        # Completing the asynchronous rescan reflects the deletion without a
        # synchronous GUI rescan.
        src2 = _GatedScanSource(100_000)
        sel2 = RemoteMultiSelector(source=src2)
        sel2.resize(720, 520)
        sel2.show()
        _flush()
        try:
            sel2.setSearchText("sensor")
            self.assertTrue(_wait_until(lambda: len(src2.scanCalls) == 1))
            src2.deleteOption("OPT-000001", "removed during scan")
            src2.releaseScan(0)
            self.assertTrue(_wait_until(lambda: len(src2.scanCalls) >= 2))
            src2.releaseScan(1)
            self.assertTrue(_wait_until(lambda: sel2.queryState() == "ready"))
            self.assertEqual(sel2.totalCount(), 16668)
            self.assertEqual(src2.guiSyncScanCalls, 0)
            self.assertEqual(sel2.cacheStats()["activeScopes"], 0)
            self.assertEqual(sel2.cacheStats()["inFlightPages"], 0)
        finally:
            self._dispose(sel2)


if __name__ == "__main__":
    unittest.main()
