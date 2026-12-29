# coding:utf-8
"""Comprehensive deterministic unit tests for M22 workflow guards and async paged cache."""

import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from typing import Any, Callable, Dict, List, Mapping, Sequence, Tuple

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import qfluentwidgets as q
from qfluentwidgets.components.data_workspace import (
    AsyncPagedWindowCache,
    RequestEpochGuard,
    RequestToken,
    SubmissionLock,
    VirtualListModel,
)


def _make_async_100k_source(total: int = 100_000, generation: str = "gen1"):
    """Simulated async remote source that queues pending requests for manual delivery."""
    pending: List[Tuple[int, int, str, Callable[[Sequence[Mapping[str, Any]]], None]]] = []

    def provider(offset: int, limit: int, done: Callable[[Sequence[Mapping[str, Any]]], None]):
        pending.append((offset, limit, generation, done))

    def materialize(offset: int, limit: int, gen: str = generation) -> List[Dict[str, Any]]:
        end = min(total, offset + limit)
        return [
            {"id": i, "name": f"{gen}-row-{i}", "gen": gen}
            for i in range(offset, end)
        ]

    def deliver(index: int = 0, *, rows: Sequence[Mapping[str, Any]] = None):
        offset, limit, gen, done = pending.pop(index)
        payload = materialize(offset, limit, gen) if rows is None else rows
        done(payload)

    return provider, pending, deliver, materialize


class TestWorkflowGuardExportsAndDeps(unittest.TestCase):
    def test_no_global_export_pollution(self):
        for name in (
            "RequestEpochGuard",
            "RequestToken",
            "SubmissionLock",
            "AsyncPagedWindowCache",
        ):
            self.assertFalse(hasattr(q, name), f"Unexpected global export: {name}")

    def test_workflow_guard_imports_zero_heavy_optional_deps(self):
        script = (
            "import importlib.util, sys; "
            f"sys.path.insert(0, {str(REPO_ROOT)!r}); "
            "spec = importlib.util.spec_from_file_location("
            "'_wg_check', "
            f"{str(REPO_ROOT / 'qfluentwidgets' / 'components' / 'data_workspace' / 'workflow_guard.py')!r}); "
            "mod = importlib.util.module_from_spec(spec); "
            "sys.modules['_wg_check'] = mod; "
            "spec.loader.exec_module(mod); "
            "forbidden = [m for m in ('numpy', 'vispy', 'PIL', 'PySide6.QtWidgets') if m in sys.modules]; "
            "assert not forbidden, f'Unexpected heavy imports: {forbidden}'; "
            "print('OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)
        self.assertIn("OK", proc.stdout)


class TestRequestEpochGuard(unittest.TestCase):
    def test_out_of_order_delivery_and_stale_drop_counting(self):
        guard = RequestEpochGuard()
        t1 = guard.begin("query")
        t2 = guard.begin("query")
        t3 = guard.begin("query")

        self.assertIsInstance(t1, RequestToken)
        self.assertLess(t1.epoch, t2.epoch)
        self.assertLess(t2.epoch, t3.epoch)

        self.assertFalse(guard.isCurrent(t1))
        self.assertFalse(guard.isCurrent(t2))
        self.assertTrue(guard.isCurrent(t3))

        # Out-of-order arrivals: t2 arrives first, then t3, then t1
        self.assertFalse(guard.accept(t2))
        self.assertTrue(guard.accept(t3))
        self.assertFalse(guard.accept(t1))

        self.assertEqual(guard.staleDroppedCount, 2)
        self.assertEqual(
            guard.stats(),
            {
                "started": 3,
                "accepted": 1,
                "cancelled": 0,
                "staleDroppedCount": 2,
                "activeScopes": 1,
            },
        )

    def test_explicit_single_scope_and_global_cancellation(self):
        guard = RequestEpochGuard()
        t_search = guard.begin("search")
        t_preflight = guard.begin("preflight")
        t_import = guard.begin("import")

        # Cancel only search
        self.assertEqual(guard.cancel("search"), 1)
        self.assertEqual(guard.cancel("search"), 0)  # already inactive
        self.assertFalse(guard.isCurrent(t_search))
        self.assertTrue(guard.isCurrent(t_preflight))
        self.assertTrue(guard.isCurrent(t_import))
        self.assertIsNone(guard.activeToken("search"))
        self.assertEqual(guard.currentEpoch("search"), 0)
        self.assertEqual(guard.activeToken("preflight"), t_preflight)

        # Cancel all remaining scopes
        self.assertEqual(guard.cancel(None), 2)
        self.assertFalse(guard.isCurrent(t_preflight))
        self.assertFalse(guard.isCurrent(t_import))
        self.assertFalse(guard.accept(t_search))
        self.assertFalse(guard.accept(t_preflight))
        self.assertFalse(guard.accept(t_import))

        # Re-begin after cancel yields strictly newer epoch
        t_search_new = guard.begin("search")
        self.assertGreater(t_search_new.epoch, t_import.epoch)
        self.assertFalse(guard.isCurrent(t_search))
        self.assertTrue(guard.isCurrent(t_search_new))

        stats = guard.stats()
        self.assertEqual(stats["started"], 4)
        self.assertEqual(stats["cancelled"], 3)
        self.assertEqual(stats["staleDroppedCount"], 3)
        self.assertEqual(stats["activeScopes"], 1)

    def test_multi_scope_isolation_and_invalid_tokens(self):
        guard = RequestEpochGuard()
        s1 = guard.begin("scope_a")
        p1 = guard.begin("scope_b")
        s2 = guard.begin("scope_a")

        self.assertFalse(guard.isCurrent(s1))
        self.assertTrue(guard.isCurrent(s2))
        self.assertTrue(guard.isCurrent(p1))

        # Invalid/foreign tokens are safely rejected
        self.assertFalse(guard.isCurrent(None))
        self.assertFalse(guard.accept(None))
        self.assertFalse(guard.accept(RequestToken(scope="unknown", epoch=999)))
        self.assertEqual(guard.staleDroppedCount, 2)


class TestSubmissionLock(unittest.TestCase):
    def test_in_flight_duplicate_commit_and_retry_lifecycle(self):
        lock = SubmissionLock()

        # First acquire accepted
        self.assertTrue(lock.acquire("order-42"))
        self.assertTrue(lock.isInFlight("order-42"))
        self.assertFalse(lock.isCommitted("order-42"))

        # Concurrent duplicate rejected while in-flight
        self.assertFalse(lock.acquire("order-42"))
        self.assertFalse(lock.acquire("order-42"))

        # Failure releases key for retry
        self.assertTrue(lock.complete("order-42", succeeded=False))
        self.assertFalse(lock.isInFlight("order-42"))
        self.assertFalse(lock.isCommitted("order-42"))

        # Completing when not in-flight is a no-op returning False
        self.assertFalse(lock.complete("order-42", succeeded=True))
        self.assertFalse(lock.isCommitted("order-42"))

        # Retry succeeds and commits
        self.assertTrue(lock.acquire("order-42"))
        self.assertTrue(lock.complete("order-42", succeeded=True))
        self.assertFalse(lock.isInFlight("order-42"))
        self.assertTrue(lock.isCommitted("order-42"))

        # Post-commit idempotency rejection
        self.assertFalse(lock.acquire("order-42"))

        self.assertEqual(
            lock.stats(),
            {
                "accepted": 2,
                "rejectedInFlight": 2,
                "rejectedDuplicate": 1,
                "inFlightCount": 0,
                "committedCount": 1,
            },
        )

    def test_reset_single_and_all(self):
        lock = SubmissionLock()
        self.assertTrue(lock.acquire("k1"))
        self.assertTrue(lock.complete("k1", succeeded=True))
        self.assertTrue(lock.acquire("k2"))

        lock.reset("k1")
        self.assertFalse(lock.isCommitted("k1"))
        self.assertTrue(lock.isInFlight("k2"))
        self.assertTrue(lock.acquire("k1"))

        lock.reset()
        self.assertFalse(lock.isInFlight("k1"))
        self.assertFalse(lock.isInFlight("k2"))
        self.assertFalse(lock.isCommitted("k1"))

    def test_empty_key_rejected(self):
        lock = SubmissionLock()
        with self.assertRaises(ValueError):
            lock.acquire("")
        with self.assertRaises(ValueError):
            lock.complete("", succeeded=True)

    def test_concurrent_acquire_only_one_wins(self):
        lock = SubmissionLock()
        barrier = threading.Barrier(8)
        results: List[bool] = []
        res_lock = threading.Lock()

        def worker():
            barrier.wait()
            won = lock.acquire("shared-key")
            with res_lock:
                results.append(won)

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(sum(results), 1)
        self.assertEqual(lock.stats()["accepted"], 1)
        self.assertEqual(lock.stats()["rejectedInFlight"], 7)


class TestAsyncPagedWindowCache(unittest.TestCase):
    def test_100k_non_blocking_out_of_order_and_strict_bounds(self):
        total = 100_000
        page_size = 100
        max_pages = 4
        cache = AsyncPagedWindowCache(
            totalCount=total,
            pageSize=page_size,
            maxCachedPages=max_pages,
        )
        ready_events: List[Tuple[int, int]] = []
        dropped_events: List[int] = []
        cache.pageReady.connect(lambda p, c: ready_events.append((p, c)))
        cache.pageDropped.connect(lambda p: dropped_events.append(p))

        provider, pending, deliver, materialize = _make_async_100k_source(total, "v1")

        # Non-blocking cache miss returns None and queues async fetch
        self.assertIsNone(cache.requestItem(0, provider))
        self.assertEqual(len(pending), 1)
        self.assertTrue(cache.isPageInFlight(0))

        # Duplicate request for in-flight page coalesces without extra provider call
        tok0_a = cache.requestPage(0, provider)
        tok0_b = cache.requestPage(0, provider)
        self.assertEqual(tok0_a, tok0_b)
        self.assertEqual(len(pending), 1)

        # Force-refresh page 5 with two overlapping requests delivered out-of-order
        tok5_old = cache.requestPage(5, provider, force=True)
        tok5_new = cache.requestPage(5, provider, force=True)
        self.assertNotEqual(tok5_old, tok5_new)
        self.assertEqual(len(pending), 3)

        # Deliver newer page 5 first, then stale page 5 with poisoned payload
        newer_rows = [{"id": 500 + i, "name": f"NEW-{i}"} for i in range(page_size)]
        stale_rows = [{"id": 500 + i, "name": f"STALE-{i}"} for i in range(page_size)]
        deliver(2, rows=newer_rows)  # index 2 is tok5_new
        deliver(1, rows=stale_rows)  # index 1 is tok5_old (stale!)
        deliver(0)                   # index 0 is page 0

        self.assertEqual(cache.peekItem(500)["name"], "NEW-0")
        self.assertEqual(cache.peekItem(0)["id"], 0)
        self.assertEqual(dropped_events, [5])
        self.assertEqual(cache.guard().staleDroppedCount, 1)
        self.assertEqual(cache.stats()["staleDroppedCount"], 1)

        # Duplicate delivery of already-completed token is dropped
        self.assertFalse(cache.completePageFetch(5, tok5_new, stale_rows))
        self.assertEqual(cache.peekItem(500)["name"], "NEW-0")
        self.assertEqual(cache.stats()["staleDroppedCount"], 2)

        # Sweep across 100,000 rows including end boundary and verify strict bounds
        sample_rows = [0, 99, 500, 12_345, 50_000, 77_777, 99_999]
        for row in sample_rows:
            page_idx = row // page_size
            tok = cache.beginPageFetch(page_idx)
            self.assertIsNotNone(tok)
            # Deliberately return more than pageSize to ensure cache clamps strictly
            oversized = materialize(page_idx * page_size, page_size + 50)
            self.assertTrue(cache.completePageFetch(page_idx, tok, oversized))
            self.assertLessEqual(cache.residentPages(), max_pages)
            self.assertLessEqual(cache.residentItems(), max_pages * page_size)

        self.assertEqual(cache.peekItem(99_999)["id"], 99_999)
        self.assertGreater(cache.stats()["evictions"], 0)
        self.assertEqual(cache.residentPages(), max_pages)
        self.assertEqual(cache.residentItems(), max_pages * page_size)
        self.assertTrue(len(ready_events) >= 2)

    def test_query_change_cancels_in_flight_without_polluting_external_guard(self):
        shared_guard = RequestEpochGuard()
        unrelated_tok = shared_guard.begin("other_workflow")

        cache = AsyncPagedWindowCache(
            totalCount=100_000,
            pageSize=200,
            maxCachedPages=3,
            guard=shared_guard,
        )
        cleared_count = 0

        def _on_cleared():
            nonlocal cleared_count
            cleared_count += 1

        cache.cacheCleared.connect(_on_cleared)

        old_provider, old_pending, old_deliver, _ = _make_async_100k_source(100_000, "old")
        cache.requestPage(0, old_provider)
        cache.requestPage(10, old_provider)
        self.assertEqual(cache.stats()["inFlightPages"], 2)

        # Simulate query change -> clears cache & cancels in-flight old-query pages
        cache.setTotalCount(50_000, clearCache=True)
        self.assertEqual(cleared_count, 1)
        self.assertEqual(cache.stats()["inFlightPages"], 0)
        self.assertEqual(cache.residentPages(), 0)
        # Unrelated scope on shared guard must stay intact!
        self.assertTrue(shared_guard.isCurrent(unrelated_tok))

        # Delayed old-query pages arrive and must be dropped
        old_deliver(0)
        old_deliver(0)
        self.assertEqual(cache.residentPages(), 0)
        self.assertEqual(cache.residentItems(), 0)
        self.assertEqual(cache.stats()["staleDroppedCount"], 2)
        self.assertEqual(shared_guard.staleDroppedCount, 2)

        # New query pages populate cleanly
        new_provider, _, new_deliver, _ = _make_async_100k_source(50_000, "new")
        cache.requestPage(0, new_provider)
        new_deliver(0)
        self.assertEqual(cache.peekItem(0)["gen"], "new")

    def test_lru_eviction_order_and_partial_final_page(self):
        cache = AsyncPagedWindowCache(totalCount=250, pageSize=100, maxCachedPages=2)
        for p in (0, 1):
            tok = cache.beginPageFetch(p)
            cache.completePageFetch(
                p, tok, [{"id": p * 100 + i} for i in range(100)]
            )

        # Touch page 0 so page 1 becomes least recently used
        self.assertEqual(cache.peekItem(5)["id"], 5)

        # Load final partial page (page 2: only 50 rows remain)
        tok2 = cache.beginPageFetch(2)
        self.assertEqual(cache.pageRange(2), (200, 50))
        cache.completePageFetch(
            2, tok2, [{"id": 200 + i} for i in range(100)]  # oversized; clamped to 50
        )

        self.assertTrue(cache.isPageCached(0))
        self.assertFalse(cache.isPageCached(1))
        self.assertTrue(cache.isPageCached(2))
        self.assertEqual(cache.residentPages(), 2)
        self.assertEqual(cache.residentItems(), 150)

    def test_provider_exception_and_bounds_safety(self):
        cache = AsyncPagedWindowCache(totalCount=1_000, pageSize=50, maxCachedPages=2)
        failed: List[Tuple[int, str]] = []
        cache.pageFailed.connect(lambda p, msg: failed.append((p, msg)))

        def boom_provider(offset, limit, done):
            raise RuntimeError("network timeout")

        cache.requestPage(0, boom_provider)
        self.assertEqual(failed, [(0, "network timeout")])
        self.assertFalse(cache.isPageInFlight(0))
        self.assertEqual(cache.stats()["failed"], 1)

        # Retry succeeds after failure
        cache.requestPage(0, lambda off, lim, done: done([{"id": off + i} for i in range(lim)]))
        self.assertEqual(cache.peekItem(0)["id"], 0)

        # Out-of-bounds access does not fetch or crash
        self.assertEqual(cache.pageRange(-1), (0, 0))
        self.assertEqual(cache.pageRange(999), (0, 0))
        self.assertIsNone(cache.peekItem(-1))
        self.assertIsNone(cache.peekItem(1_000))
        self.assertIsNone(cache.beginPageFetch(999))
        self.assertIsNone(cache.requestPage(999, boom_provider))

    def test_cancel_page_only_cancels_target_page(self):
        cache = AsyncPagedWindowCache(totalCount=1_000, pageSize=100, maxCachedPages=4)
        provider, pending, deliver, _ = _make_async_100k_source(1_000, "gen")
        cache.requestPage(0, provider)
        cache.requestPage(1, provider)

        self.assertTrue(cache.cancelPage(0))
        self.assertFalse(cache.cancelPage(0))
        self.assertFalse(cache.isPageInFlight(0))
        self.assertTrue(cache.isPageInFlight(1))

        deliver(0)  # page 0 (cancelled)
        deliver(0)  # page 1 (active)
        self.assertFalse(cache.isPageCached(0))
        self.assertTrue(cache.isPageCached(1))

    def test_virtual_list_model_backward_compatibility(self):
        model = VirtualListModel(
            totalCount=1_000,
            provider=lambda off, lim: [{"id": off + i, "name": f"item-{off + i}"} for i in range(lim)],
            pageSize=50,
            maxCachedPages=2,
        )
        self.assertEqual(model.rowCount(), 1_000)
        self.assertEqual(model.recordAt(0)["name"], "item-0")
        self.assertEqual(model.recordAt(550)["name"], "item-550")
        self.assertEqual(model.recordAt(999)["name"], "item-999")
        self.assertLessEqual(model.residentPages(), 2)
        self.assertLessEqual(model.residentItemCount(), 100)


if __name__ == "__main__":
    unittest.main()
