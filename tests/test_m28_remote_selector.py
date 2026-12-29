# coding:utf-8
"""M28.1 regression tests for RemoteSearchSelector and standalone 100k workflow app."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, Qt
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

            # 3. Search "lidar" and select first match
            sel.setSearchText("lidar")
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

            # Query 2 ("lidar") executes and completes immediately (latest query wins)
            sel.setSearchText("lidar")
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


if __name__ == "__main__":
    unittest.main()
