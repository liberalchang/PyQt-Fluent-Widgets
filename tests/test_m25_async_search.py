# coding:utf-8
"""Deterministic offscreen regressions and benchmarks for M25.2:
Async cancellable 100k filtered/sorted search & event-loop non-blocking governance.
"""

from datetime import datetime, timedelta
import os
from pathlib import Path
import sys
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PySide6.QtWidgets import QApplication

from qfluentwidgets import Theme, ViewState, resetDesignTokens, setTheme
from qfluentwidgets.components.data_workspace import (
    DataSourceQuery,
    FilterCondition,
    FilterGroup,
    FilterOperator,
    MutationRequest,
    evaluate_filter,
)
from examples.app_workflows.filter_batch_edit_app import (
    Deterministic100kPagedDataSource,
    FilterBatchEditPage,
    _CATEGORIES,
    _EXTS,
    _OWNERS,
    _STATUSES,
    _BASE_TIME,
    _sort_key_value,
    measure_100k_filtered_search,
)


def _flush(rounds: int = 2):
    for _ in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()


def _naive_reference_query(
    source: Deterministic100kPagedDataSource,
    query: DataSourceQuery,
    *,
    overrides_copy: dict,
):
    """Independent unoptimized reference scan matching the original M22 logic."""
    needle = query.searchText.strip().lower()
    has_filter = query.filters is not None and not (
        isinstance(query.filters, FilterGroup) and query.filters.isEmpty()
    )
    has_sort = bool(query.sort)
    search_fields = source._searchFields
    id_field = source.idField

    matched = []
    for idx in range(source.totalRows):
        rid = idx + 1
        if rid in overrides_copy:
            rec = dict(overrides_copy[rid])
        else:
            cat = _CATEGORIES[idx % len(_CATEGORIES)]
            is_folder = cat == "文件夹"
            ext = _EXTS[cat]
            rec = {
                id_field: rid,
                "name": f"folder_{idx:05d}" if is_folder else f"asset_{idx:05d}{ext}",
                "type_label": cat,
                "status": _STATUSES[idx % len(_STATUSES)],
                "size_kb": 0.0 if is_folder else round(8.0 + ((idx * 37.3) % 4500.0), 1),
                "owner": _OWNERS[idx % len(_OWNERS)],
                "priority": (idx % 5) + 1,
                "readonly": (idx % 9 == 0),
                "mtime": _BASE_TIME - timedelta(minutes=idx * 5),
                "notes": "",
            }
        if needle:
            hay = " ".join(str(rec.get(f, "")) for f in search_fields).lower()
            if needle not in hay:
                continue
        if has_filter and not evaluate_filter(query.filters, rec):
            continue
        matched.append(rec)

    if has_sort:
        matched.sort(key=lambda r: _sort_key_value(r.get(id_field)))
        for key, direction in reversed(query.sort):
            matched.sort(key=lambda r, k=key: _sort_key_value(r.get(k)), reverse=(direction == "desc"))

    offset = 0
    if query.cursor and ":" in query.cursor:
        _, off_part = query.cursor.split(":", 1)
        offset = int(off_part[1:])
    end = min(len(matched), offset + query.pageSize)
    return len(matched), tuple(matched[offset:end])


class TestM25AsyncFilteredSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush()

    def _make_page(
        self,
        *,
        total_rows: int = 100_000,
        page_size: int = 100,
        max_cached_pages: int = 3,
        async_filtered: bool = True,
        async_threshold: int = 2000,
    ):
        source = Deterministic100kPagedDataSource(
            totalRows=total_rows,
            asyncFilteredQueries=async_filtered,
            asyncScanThreshold=async_threshold,
        )
        page = FilterBatchEditPage(
            source=source,
            totalRows=total_rows,
            pageSize=page_size,
            maxCachedPages=max_cached_pages,
            language="en_US",
        )
        page.resize(1280, 820)
        page.show()
        _flush()
        return page, source

    def _dispose_page(self, page: FilterBatchEditPage):
        page.dispose()
        page.close()
        page.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 1. 100k filtered search non-blocking main thread + heartbeat + counts
    # ------------------------------------------------------------------
    def test_100k_filtered_search_non_blocking_and_heartbeat(self):
        queries = ("asset", "asset_01234", "no_match_999999", "folder", "asset_999")
        metrics = measure_100k_filtered_search(
            queries=queries,
            page_size=100,
            max_cached_pages=3,
        )
        print("M25_100K_FILTERED_METRICS:", metrics)

        self.assertEqual(metrics["total_rows"], 100_000)
        self.assertLessEqual(metrics["main_thread_init_median_ms"], 30.0)
        for q, init_ms in metrics["main_thread_init_ms"].items():
            self.assertLessEqual(init_ms, 100.0, f"Main-thread init stalled on {q!r}: {init_ms}ms")

        self.assertGreater(metrics["heartbeat_ticks"], 0)
        self.assertGreaterEqual(metrics["async_fetch_count"], len(queries))
        self.assertLessEqual(metrics["max_resident_pages"], 3)
        self.assertLessEqual(metrics["max_resident_rows"], 300)

        # Exact expected counts across deterministic 100k dataset
        # idx % 6 == 0 is folder -> ceil(100000 / 6) = 16667 folders, 83333 assets
        counts = metrics["total_counts"]
        self.assertEqual(counts["folder"], 16_667)
        self.assertEqual(counts["asset"], 83_333)
        self.assertEqual(counts["asset_01234"], 1)
        self.assertEqual(counts["no_match_999999"], 0)
        # asset_99900..99999 excluding folders (idx % 6 == 0): 100 - 17 = 83
        # plus asset_999xx -> idx in 99900..99999 (17 folders -> 83 assets) + idx=999 (folder! 999%6=3 -> NOT folder, asset!)
        expected_asset_999 = sum(
            1
            for i in range(100_000)
            if (i % 6 != 0) and f"asset_{i:05d}".find("asset_999") >= 0
        )
        self.assertEqual(counts["asset_999"], expected_asset_999)

        # Also verify UI transitions to ViewState.EMPTY for no_match_999999
        page, source = self._make_page(total_rows=100_000, page_size=100, max_cached_pages=3)
        try:
            page.searchEdit.setText("no_match_999999")
            t0 = time.perf_counter()
            page.applyFilters()
            init_ms = (time.perf_counter() - t0) * 1000.0
            self.assertLessEqual(init_ms, 100.0)
            self.assertTrue(source.hasPendingAsyncFetches() or page.controller.totalCount() == 0)
            self.assertTrue(page.waitForPendingFetches(5000))
            _flush()
            self.assertEqual(page.controller.totalCount(), 0)
            self.assertEqual(page.grid.recordCount(), 0)
            self.assertEqual(page.grid.viewState(), ViewState.EMPTY)
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 2. Exact result parity: async 100k filtered + sorted + overrides vs sync & naive ref
    # ------------------------------------------------------------------
    def test_exact_parity_filtered_sorted_and_overridden_rows(self):
        source = Deterministic100kPagedDataSource(totalRows=100_000)
        try:
            # Mutate several rows via both commitUpdate and bumpRevision
            source.bumpRevision(1, {"name": "asset_custom_top", "owner": "parity-team", "notes": "needle_tok"})
            source.bumpRevision(50000, {"status": "error", "size_kb": 4599.9, "notes": "needle_tok"})
            committed = []
            source.commitUpdate(
                MutationRequest(
                    requestId=1,
                    rowId=99999,
                    expectedRevision=1,
                    changes={"owner": "parity-team", "status": "warning", "priority": 5, "notes": "needle_tok"},
                ),
                lambda r: committed.append(r),
            )
            self.assertTrue(committed and committed[0].ok)
            overrides_copy = {k: dict(v) for k, v in source._overrides.items()}

            cases = [
                # Text search (unsorted)
                DataSourceQuery(requestId=101, queryRevision=1, searchText="needle_tok", pageSize=50),
                # Space-spanning cross-field search
                DataSourceQuery(requestId=102, queryRevision=1, searchText="ready", pageSize=50, cursor="r1:o100"),
                # Filter only (unsorted, page 2)
                DataSourceQuery(
                    requestId=103,
                    queryRevision=1,
                    filters=FilterGroup(
                        "AND",
                        (
                            FilterCondition("status", FilterOperator.EQ, "warning"),
                            FilterCondition("size_kb", FilterOperator.GTE, 2000.0),
                        ),
                    ),
                    pageSize=40,
                    cursor="r1:o40",
                ),
                # Search + Filter + multi-key Sort (desc + asc)
                DataSourceQuery(
                    requestId=104,
                    queryRevision=1,
                    searchText="asset",
                    filters=FilterGroup("AND", (FilterCondition("owner", FilterOperator.EQ, "lidar-team"),)),
                    sort=(("priority", "desc"), ("size_kb", "desc")),
                    pageSize=30,
                    cursor="r1:o30",
                ),
                # Sort by mtime desc with search
                DataSourceQuery(
                    requestId=105,
                    queryRevision=1,
                    searchText="parity-team",
                    sort=(("mtime", "desc"),),
                    pageSize=20,
                ),
            ]

            for q in cases:
                # 1) Async execution through fetch()
                async_results = []
                source.fetch(q, lambda r, acc=async_results: acc.append(r))
                self.assertTrue(source.waitForPendingFetches(5000))
                self.assertEqual(len(async_results), 1)
                async_resp = async_results[0]
                self.assertTrue(async_resp.ok)

                # 2) Sync _build_response()
                sync_resp = source._build_response(q)
                self.assertEqual(async_resp.totalCount, sync_resp.totalCount)
                self.assertEqual(async_resp.records, sync_resp.records)
                self.assertEqual(async_resp.revisions, sync_resp.revisions)
                self.assertEqual(async_resp.nextCursor, sync_resp.nextCursor)
                self.assertEqual(async_resp.prevCursor, sync_resp.prevCursor)

                # 3) Independent naive unoptimized reference
                ref_total, ref_rows = _naive_reference_query(source, q, overrides_copy=overrides_copy)
                self.assertEqual(async_resp.totalCount, ref_total, f"Total mismatch for {q}")
                self.assertEqual(async_resp.records, ref_rows, f"Rows mismatch for {q}")

            # Verify custom searchFields fallback parity too
            custom_src = Deterministic100kPagedDataSource(totalRows=10_000, searchFields=("id", "owner"))
            try:
                q_custom = DataSourceQuery(requestId=201, queryRevision=1, searchText="9999", pageSize=20)
                got = []
                custom_src.fetch(q_custom, lambda r: got.append(r))
                self.assertTrue(custom_src.waitForPendingFetches(5000))
                ref_total, ref_rows = _naive_reference_query(custom_src, q_custom, overrides_copy={})
                self.assertEqual(got[0].totalCount, ref_total)
                self.assertEqual(got[0].records, ref_rows)
            finally:
                custom_src.dispose()
        finally:
            source.dispose()

    # ------------------------------------------------------------------
    # 3. Superseding query cancels older 100k scan early
    # ------------------------------------------------------------------
    def test_superseding_query_cancels_older_100k_scan_early(self):
        page, source = self._make_page(total_rows=100_000, page_size=100, max_cached_pages=3)
        try:
            seen_totals = []
            page.controller.pageLoaded.connect(lambda resp: seen_totals.append((resp.totalCount, resp.requestId)))

            # Fire rapid sequence without waiting between queries
            for q in ("asset", "folder", "asset_01234"):
                page.searchEdit.setText(q)
                page.applyFilters()

            self.assertGreaterEqual(source.cancelledCount, 1)
            self.assertTrue(page.waitForPendingFetches(5000))
            _flush()

            # Final displayed results MUST strictly belong to "asset_01234"
            self.assertEqual(page.controller.totalCount(), 1)
            self.assertEqual(page.grid.recordCount(), 1)
            first_row = page.controller.model().recordById(page.controller.model().rowIdAt(0))
            self.assertIsNotNone(first_row)
            self.assertIn("asset_01234", first_row["name"])
            self.assertGreaterEqual(source.abortedScanCount, 1)
            self.assertFalse(source.hasPendingAsyncFetches())

            # Wait briefly to verify zero late stale overwrite arrives
            QTimer.singleShot(50, lambda: None)
            _flush(5)
            time.sleep(0.05)
            _flush(3)
            self.assertEqual(page.controller.totalCount(), 1)
            self.assertEqual(page.grid.recordCount(), 1)
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 4. Dispose while 100k async scan is in flight
    # ------------------------------------------------------------------
    def test_dispose_while_100k_async_scan_in_flight(self):
        page, source = self._make_page(total_rows=100_000, page_size=100, max_cached_pages=3)
        # Start a heavy sorted async scan and immediately dispose
        page.searchEdit.setText("asset")
        page.controller.setSort("size_kb", Qt.DescendingOrder, fetch=False)
        page.applyFilters()
        self.assertTrue(source.hasPendingAsyncFetches())

        page.dispose()
        page.close()
        page.deleteLater()
        _flush(4)
        time.sleep(0.08)
        _flush(4)

        self.assertIsNone(source._asyncBridge)
        self.assertIsNone(source._executor)
        self.assertEqual(source._timers, [])
        self.assertEqual(source._cancelEvents, {})
        self.assertEqual(source._asyncFutures, {})
        self.assertEqual(source._asyncCallbacks, {})
        self.assertFalse(source.hasPendingAsyncFetches())

    # ------------------------------------------------------------------
    # 5. Multi-round (30-cycle) filtered query stability & bounded cache
    # ------------------------------------------------------------------
    def test_30_cycle_filtered_query_stability_and_bounded_cache(self):
        page, source = self._make_page(total_rows=100_000, page_size=100, max_cached_pages=3)
        try:
            cycle_queries = (
                "asset",
                "folder",
                "asset_01234",
                "no_match_999999",
                "lidar-team",
                "",
            )
            for i in range(30):
                q = cycle_queries[i % len(cycle_queries)]
                page.searchEdit.setText(q)
                page.applyFilters()
                if q:
                    self.assertTrue(page.waitForPendingFetches(5000), f"Timed out at cycle {i}, q={q!r}")
                _flush(1)
                stats = page.controller.model().pageCacheStats()
                self.assertLessEqual(stats["residentPages"], 3)

            peaks = page.controller.peakMetrics()
            self.assertLessEqual(peaks["max_resident_pages"], 3)
            self.assertLessEqual(peaks["max_resident_rows"], 300)
            self.assertFalse(source.hasPendingAsyncFetches())
            self.assertEqual(source._cancelEvents, {})
            self.assertEqual(source._asyncFutures, {})
            self.assertEqual(source._asyncCallbacks, {})
            self.assertEqual(source._timers, [])
        finally:
            self._dispose_page(page)

    # ------------------------------------------------------------------
    # 6. Small datasets & opt-out stay synchronous (M22/M24 compatibility)
    # ------------------------------------------------------------------
    def test_small_dataset_and_sync_opt_out_remain_synchronous(self):
        page, source = self._make_page(total_rows=500, page_size=20, max_cached_pages=3)
        try:
            page.searchEdit.setText("folder")
            page.applyFilters()
            self.assertEqual(source.asyncFetchCount, 0)
            self.assertFalse(source.hasPendingAsyncFetches())
            self.assertEqual(page.controller.totalCount(), 84)
        finally:
            self._dispose_page(page)

        page2, source2 = self._make_page(
            total_rows=10_000,
            page_size=50,
            max_cached_pages=3,
            async_filtered=False,
        )
        try:
            page2.searchEdit.setText("asset_01234")
            page2.applyFilters()
            self.assertEqual(source2.asyncFetchCount, 0)
            self.assertFalse(source2.hasPendingAsyncFetches())
            self.assertEqual(page2.controller.totalCount(), 1)
        finally:
            self._dispose_page(page2)

    # ------------------------------------------------------------------
    # 7. Concurrent mutation during in-flight async scan is thread-safe
    # ------------------------------------------------------------------
    def test_concurrent_mutation_during_inflight_scan_and_explicit_cancel(self):
        source = Deterministic100kPagedDataSource(totalRows=100_000)
        try:
            got = []
            q1 = DataSourceQuery(requestId=1, queryRevision=1, searchText="asset", sort=(("size_kb", "desc"),), pageSize=50)
            source.fetch(q1, lambda r: got.append(r))
            self.assertTrue(source.hasPendingAsyncFetches())

            # Mutate rows concurrently while worker thread scans snapshot
            for rid in (2, 100, 50000):
                source.bumpRevision(rid, {"owner": "concurrent-writer"})
            self.assertTrue(source.waitForPendingFetches(5000))
            self.assertEqual(len(got), 1)
            self.assertTrue(got[0].ok)
            self.assertEqual(got[0].totalCount, 83_333)

            # Explicit cancel skips callback delivery
            got_cancelled = []
            q2 = DataSourceQuery(requestId=2, queryRevision=2, searchText="asset", sort=(("size_kb", "desc"),), pageSize=50)
            source.fetch(q2, lambda r: got_cancelled.append(r))
            self.assertTrue(source.cancel(2))
            self.assertTrue(source.waitForPendingFetches(5000))
            self.assertEqual(got_cancelled, [])
            self.assertGreaterEqual(source.abortedScanCount, 1)
        finally:
            source.dispose()


if __name__ == "__main__":
    unittest.main()
