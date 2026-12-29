# coding:utf-8
"""M25.3 regression and stress tests for AsyncPagedWindowCache governance."""

from __future__ import annotations

import ast
import gc
import os
from pathlib import Path
import random
import subprocess
import sys
import unittest
from typing import Any, Callable, Dict, List, Mapping, Sequence, Tuple

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

from qfluentwidgets.components.data_workspace import (
    AsyncPagedWindowCache,
    RequestEpochGuard,
    RequestToken,
)


def _rows(offset: int, count: int, tag: str = "r") -> List[Dict[str, Any]]:
    return [{"id": offset + i, "name": f"{tag}-{offset + i}"} for i in range(count)]


def _flush_deferred() -> None:
    app = QCoreApplication.instance()
    if app is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


class TestM25RequestEpochRelease(unittest.TestCase):
    def test_release_is_non_destructive_and_epoch_safe(self):
        guard = RequestEpochGuard()
        t1 = guard.begin("job")
        t2 = guard.begin("job")  # supersedes t1
        other = guard.begin("other")

        # Stale/invalid tokens are rejected without touching active scopes.
        self.assertFalse(guard.release(None))
        self.assertFalse(guard.release(t1))
        self.assertFalse(guard.release(RequestToken(scope="missing", epoch=99)))
        self.assertTrue(guard.isCurrent(t2))
        self.assertTrue(guard.isCurrent(other))
        self.assertEqual(guard.stats()["activeScopes"], 2)
        self.assertEqual(guard.stats()["cancelled"], 0)

        # Current token releases cleanly without incrementing cancelled.
        self.assertTrue(guard.release(t2))
        self.assertFalse(guard.isCurrent(t2))
        self.assertFalse(guard.release(t2))  # idempotent
        self.assertTrue(guard.isCurrent(other))
        self.assertEqual(guard.stats()["activeScopes"], 1)
        self.assertEqual(guard.stats()["cancelled"], 0)

        # Accept alone keeps existing activeScopes contract intact.
        self.assertTrue(guard.accept(other))
        self.assertEqual(guard.stats()["activeScopes"], 1)
        self.assertTrue(guard.release(other))
        self.assertEqual(guard.stats()["activeScopes"], 0)


class TestM25CacheGovernance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_m23_probe_repro_zero_scope_leak_and_shrink_eviction(self):
        cache = AsyncPagedWindowCache(
            totalCount=100_000,
            pageSize=100,
            maxCachedPages=3,
        )
        guard = cache.guard()

        for page_idx in range(1_000):
            tok = cache.beginPageFetch(page_idx)
            self.assertIsNotNone(tok)
            self.assertTrue(
                cache.completePageFetch(page_idx, tok, _rows(page_idx * 100, 100))
            )

        self.assertEqual(cache.residentPages(), 3)
        self.assertEqual(cache.residentItems(), 300)
        # Active scopes are reclaimed immediately on completion, even before clear().
        self.assertEqual(guard.stats()["activeScopes"], 0)
        self.assertEqual(guard.stats()["cancelled"], 0)

        # Page 999 was the last fetched page and is resident before shrink.
        self.assertIsNotNone(cache.peekPage(999))

        # Shrinking without clearCache must immediately evict out-of-range page 999.
        cache.setTotalCount(50, clearCache=False)
        self.assertIsNone(cache.peekPage(999))
        self.assertEqual(cache.residentPages(), 0)
        self.assertEqual(cache.residentItems(), 0)
        self.assertEqual(cache.stats()["residentPages"], 0)
        self.assertEqual(cache.stats()["residentItems"], 0)

        cache.clear()
        self.assertEqual(guard.stats()["activeScopes"], 0)

    def test_shrink_clipping_partial_last_page_and_shrink_to_zero(self):
        cache = AsyncPagedWindowCache(
            totalCount=300,
            pageSize=100,
            maxCachedPages=4,
        )
        for p in (0, 1, 2):
            tok = cache.beginPageFetch(p)
            self.assertTrue(cache.completePageFetch(p, tok, _rows(p * 100, 100)))

        self.assertEqual(cache.residentPages(), 3)
        self.assertEqual(cache.residentItems(), 300)

        # Shrink to 135: page 2 evicted, page 1 trimmed to 35 rows, page 0 intact.
        cache.setTotalCount(135, clearCache=False)
        self.assertIsNone(cache.peekPage(2))
        page1 = cache.peekPage(1)
        page0 = cache.peekPage(0)
        self.assertIsNotNone(page1)
        self.assertIsNotNone(page0)
        self.assertEqual(len(page1), 35)
        self.assertEqual(len(page0), 100)
        self.assertEqual(cache.residentPages(), 2)
        self.assertEqual(cache.residentItems(), 135)
        self.assertEqual(cache.stats()["residentItems"], 135)
        self.assertEqual(cache.peekItem(134)["id"], 134)
        self.assertIsNone(cache.peekItem(135))

        # Verify shrink to 0 clears cached pages and cancels any in-flight fetch.
        tok_in_flight = cache.beginPageFetch(0)
        self.assertIsNotNone(tok_in_flight)
        self.assertTrue(cache.isPageInFlight(0))
        cache.setTotalCount(0, clearCache=False)
        self.assertEqual(cache.residentPages(), 0)
        self.assertEqual(cache.residentItems(), 0)
        self.assertEqual(cache.stats()["inFlightPages"], 0)
        self.assertEqual(cache.guard().stats()["activeScopes"], 0)
        self.assertFalse(cache.completePageFetch(0, tok_in_flight, _rows(0, 10)))
        self.assertEqual(cache.guard().stats()["activeScopes"], 0)

    def test_in_flight_out_of_range_page_cancelled_on_shrink(self):
        cache = AsyncPagedWindowCache(
            totalCount=1_000,
            pageSize=100,
            maxCachedPages=4,
        )
        dropped: List[int] = []
        ready: List[Tuple[int, int]] = []
        cache.pageDropped.connect(dropped.append)
        cache.pageReady.connect(lambda p, c: ready.append((p, c)))

        tok_in_range = cache.beginPageFetch(1)
        tok_out_of_range = cache.beginPageFetch(5)
        self.assertEqual(cache.stats()["inFlightPages"], 2)
        self.assertEqual(cache.guard().stats()["activeScopes"], 2)

        cache.setTotalCount(200, clearCache=False)
        self.assertFalse(cache.isPageInFlight(5))
        self.assertTrue(cache.isPageInFlight(1))
        self.assertEqual(cache.guard().stats()["activeScopes"], 1)

        # Delayed completion of cancelled out-of-range page 5 must be dropped.
        self.assertFalse(cache.completePageFetch(5, tok_out_of_range, _rows(500, 100)))
        self.assertEqual(dropped, [5])
        self.assertIsNone(cache.peekPage(5))

        # In-range page 1 still completes normally and releases its scope.
        self.assertTrue(cache.completePageFetch(1, tok_in_range, _rows(100, 100)))
        self.assertEqual(ready, [(1, 100)])
        self.assertEqual(cache.guard().stats()["activeScopes"], 0)

    def test_shared_guard_isolation_and_dispose_idempotency(self):
        shared_guard = RequestEpochGuard()
        tok_search = shared_guard.begin("search")
        tok_import = shared_guard.begin("import")

        cache = AsyncPagedWindowCache(
            totalCount=100_000,
            pageSize=100,
            maxCachedPages=4,
            guard=shared_guard,
        )
        cleared = 0

        def _on_cleared():
            nonlocal cleared
            cleared += 1

        cache.cacheCleared.connect(_on_cleared)

        # Complete 500 pages
        for p in range(500):
            tok = cache.beginPageFetch(p)
            self.assertTrue(cache.completePageFetch(p, tok, _rows(p * 100, 100)))

        # Fail 20 pages
        for p in range(20):
            tok = cache.beginPageFetch(p)
            self.assertTrue(cache.failPageFetch(p, tok, f"err-{p}"))

        # Cancel 10 pages
        for p in range(10):
            tok = cache.beginPageFetch(p)
            self.assertIsNotNone(tok)
            self.assertTrue(cache.cancelPage(p))

        # Leave 2 pages in-flight to verify clear() cancels only cache-owned scopes.
        tok_pending_a = cache.beginPageFetch(400)
        tok_pending_b = cache.beginPageFetch(401)
        self.assertIsNotNone(tok_pending_a)
        self.assertIsNotNone(tok_pending_b)
        self.assertEqual(shared_guard.stats()["activeScopes"], 4)

        cache.clear()
        self.assertEqual(cleared, 1)
        self.assertEqual(shared_guard.stats()["activeScopes"], 2)
        self.assertTrue(shared_guard.isCurrent(tok_search))
        self.assertTrue(shared_guard.isCurrent(tok_import))

        # Leave one more in-flight page and dispose twice without crashing.
        self.assertIsNotNone(cache.beginPageFetch(402))
        self.assertEqual(shared_guard.stats()["activeScopes"], 3)
        cache.dispose()
        cache.dispose()
        self.assertEqual(shared_guard.stats()["activeScopes"], 2)
        self.assertTrue(shared_guard.isCurrent(tok_search))
        self.assertTrue(shared_guard.isCurrent(tok_import))
        self.assertIsNone(cache.beginPageFetch(1))
        self.assertEqual(shared_guard.stats()["activeScopes"], 2)

        # Verify Qt destroyed[()] cleans up owned scopes even without dispose().
        cache2 = AsyncPagedWindowCache(
            totalCount=1_000,
            pageSize=100,
            maxCachedPages=2,
            guard=shared_guard,
        )
        self.assertIsNotNone(cache2.beginPageFetch(0))
        self.assertIsNotNone(cache2.beginPageFetch(1))
        self.assertEqual(shared_guard.stats()["activeScopes"], 4)
        cache2.deleteLater()
        _flush_deferred()
        self.assertFalse(isValid(cache2))
        del cache2
        gc.collect()
        self.assertEqual(shared_guard.stats()["activeScopes"], 2)
        self.assertTrue(shared_guard.isCurrent(tok_search))
        self.assertTrue(shared_guard.isCurrent(tok_import))

    def test_fail_and_cancel_reclaim_scopes_and_drop_stale(self):
        cache = AsyncPagedWindowCache(totalCount=1_000, pageSize=100, maxCachedPages=3)
        guard = cache.guard()

        # failPageFetch via explicit token
        tok_fail = cache.beginPageFetch(2)
        self.assertEqual(guard.stats()["activeScopes"], 1)
        self.assertTrue(cache.failPageFetch(2, tok_fail, "boom"))
        self.assertEqual(guard.stats()["activeScopes"], 0)
        # Delayed duplicate fail is dropped without leaking.
        self.assertFalse(cache.failPageFetch(2, tok_fail, "boom-again"))
        self.assertEqual(guard.stats()["activeScopes"], 0)

        # failPageFetch via provider exception
        def _boom(offset: int, limit: int, done: Callable[[Sequence[Mapping[str, Any]]], None]):
            raise RuntimeError("timeout")

        cache.requestPage(3, _boom)
        self.assertEqual(guard.stats()["activeScopes"], 0)
        self.assertEqual(cache.stats()["failed"], 2)

        # cancelPage reclaims scope and does not interfere with newer fetch
        tok_cancel = cache.beginPageFetch(4)
        self.assertEqual(guard.stats()["activeScopes"], 1)
        self.assertTrue(cache.cancelPage(4))
        self.assertEqual(guard.stats()["activeScopes"], 0)
        self.assertFalse(cache.completePageFetch(4, tok_cancel, _rows(400, 100)))
        self.assertEqual(guard.stats()["activeScopes"], 0)

    def test_long_session_stress_3200_fetches_bounded_and_clean(self):
        rng = random.Random(20261229)
        max_pages = 4
        page_size = 100
        cache = AsyncPagedWindowCache(
            totalCount=20_000,
            pageSize=page_size,
            maxCachedPages=max_pages,
        )
        guard = cache.guard()
        rounds = 32
        pages_per_round = 100
        total_fetches = 0

        for r in range(rounds):
            pending: List[Tuple[int, RequestToken]] = []
            # Mix shrinks and expansions across rounds
            if r % 4 == 2:
                new_total = rng.choice([0, 55, 235, 1_500])
                cache.setTotalCount(new_total, clearCache=False)
            else:
                cache.setTotalCount(rng.randint(500, 20_000), clearCache=(r % 8 == 0))

            max_valid_page = max(1, cache.pageCount())
            for _ in range(pages_per_round):
                total_fetches += 1
                p = rng.randrange(max_valid_page)
                # Mix cache peeks (hits/misses)
                if rng.random() < 0.35:
                    cache.peekPage(p)

                tok = cache.beginPageFetch(p)
                if tok is None:
                    continue

                action = rng.random()
                if action < 0.65:
                    cache.completePageFetch(p, tok, _rows(p * page_size, page_size + 10))
                elif action < 0.78:
                    cache.failPageFetch(p, tok, "transient")
                elif action < 0.90:
                    cache.cancelPage(p)
                else:
                    pending.append((p, tok))

                # Drain some deferred tokens out of order
                if pending and rng.random() < 0.4:
                    p_old, tok_old = pending.pop(0)
                    cache.completePageFetch(p_old, tok_old, _rows(p_old * page_size, page_size))

                self.assertLessEqual(cache.residentPages(), max_pages)
                self.assertLessEqual(cache.residentItems(), max_pages * page_size)
                if cache.totalCount() < max_pages * page_size:
                    self.assertLessEqual(cache.residentItems(), cache.totalCount())

            for p_old, tok_old in pending:
                cache.completePageFetch(p_old, tok_old, _rows(p_old * page_size, page_size))

            self.assertEqual(guard.stats()["activeScopes"], 0)
            self.assertEqual(cache.stats()["inFlightPages"], 0)
            self.assertLessEqual(cache.residentPages(), max_pages)
            self.assertLessEqual(cache.residentItems(), max_pages * page_size)

        self.assertGreaterEqual(total_fetches, 3_000)
        cache.clear()
        self.assertEqual(guard.stats()["activeScopes"], 0)
        self.assertEqual(cache.residentPages(), 0)
        self.assertEqual(cache.residentItems(), 0)

    def test_workflow_guard_no_heavy_imports_and_zero_arg_destroyed(self):
        wg_path = (
            REPO_ROOT
            / "qfluentwidgets"
            / "components"
            / "data_workspace"
            / "workflow_guard.py"
        )
        # Runtime import isolation check
        script = (
            "import importlib.util, sys; "
            f"sys.path.insert(0, {str(REPO_ROOT)!r}); "
            "spec = importlib.util.spec_from_file_location('_wg_m25', "
            f"{str(wg_path)!r}); "
            "mod = importlib.util.module_from_spec(spec); "
            "sys.modules['_wg_m25'] = mod; "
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

        # Static zero-arg destroyed[()] check matching M18 contract
        tree = ast.parse(wg_path.read_text(encoding="utf-8"), filename=str(wg_path))
        funcs = {
            n.name: n
            for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        found = 0
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "connect"
            ):
                target = node.func.value
                is_zero_arg = (
                    isinstance(target, ast.Subscript)
                    and isinstance(target.value, ast.Attribute)
                    and target.value.attr == "destroyed"
                    and isinstance(target.slice, ast.Tuple)
                    and len(target.slice.elts) == 0
                )
                is_plain = isinstance(target, ast.Attribute) and target.attr == "destroyed"
                self.assertFalse(is_plain, "destroyed must use destroyed[()]")
                if is_zero_arg:
                    found += 1
                    arg = node.args[0]
                    self.assertIsInstance(arg, ast.Name)
                    fn = funcs[arg.id]
                    self.assertEqual(len(fn.args.posonlyargs) + len(fn.args.args), 0)
                    self.assertIsNone(fn.args.vararg)
        self.assertEqual(found, 1)


if __name__ == "__main__":
    unittest.main()
