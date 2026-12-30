# coding:utf-8
"""Shared workflow concurrency guards and async paged window cache.

Pure Python + lightweight PySide6.QtCore only (no QtWidgets/numpy/PIL/vispy).
Provides reusable contracts for multi-step desktop workflows:
- RequestToken / RequestEpochGuard: monotonic epoch gating for async requests.
- SubmissionLock: idempotent write guard against duplicate/in-flight submissions.
- AsyncPagedWindowCache: bounded LRU page cache with epoch-gated async fetches.
"""

from collections import OrderedDict
from dataclasses import dataclass
import threading
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple
import weakref

from PySide6.QtCore import QObject, Signal


AsyncPageProviderFn = Callable[
    [int, int, Callable[[Sequence[Mapping[str, Any]]], None]],
    None,
]


@dataclass(frozen=True)
class RequestToken:
    """Immutable monotonic epoch token issued by RequestEpochGuard."""

    scope: str
    epoch: int


class RequestEpochGuard:
    """Monotonic epoch/token manager for async queries, preflights, and imports.

    Each scope maintains its own active epoch drawn from a globally monotonic
    counter so tokens are never reused after superseding or cancellation.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._epochCounter = 0
        self._activeEpochs: Dict[str, int] = {}
        self._started = 0
        self._accepted = 0
        self._cancelled = 0
        self._staleDropped = 0

    @property
    def staleDroppedCount(self) -> int:
        with self._lock:
            return self._staleDropped

    def begin(self, scope: str = "default") -> RequestToken:
        """Issue a new current token for ``scope``, superseding any earlier token."""
        scope_key = str(scope)
        with self._lock:
            self._epochCounter += 1
            epoch = self._epochCounter
            self._activeEpochs[scope_key] = epoch
            self._started += 1
            return RequestToken(scope=scope_key, epoch=epoch)

    def cancel(self, scope: Optional[str] = None) -> int:
        """Invalidate the active token for ``scope``, or all scopes when ``None``.

        Returns the number of active scopes invalidated.
        """
        with self._lock:
            if scope is None:
                count = len(self._activeEpochs)
                self._activeEpochs.clear()
                self._cancelled += count
                return count
            scope_key = str(scope)
            if scope_key in self._activeEpochs:
                del self._activeEpochs[scope_key]
                self._cancelled += 1
                return 1
            return 0

    def release(self, token: Optional[RequestToken]) -> bool:
        """Non-destructively release ``token``'s scope iff it is still current.

        Unlike ``cancel()``, this represents normal completion or ownership
        reclamation and does not increment the ``cancelled`` counter. Returns
        False without mutating state if ``token`` is invalid, stale, or has
        already been superseded or released.
        """
        with self._lock:
            if isinstance(token, RequestToken) and self._activeEpochs.get(token.scope) == token.epoch:
                del self._activeEpochs[token.scope]
                return True
            return False

    def _cancel_if_current(self, token: Optional[RequestToken]) -> bool:
        """Atomically cancel ``token``'s scope iff ``token`` is still current."""
        with self._lock:
            if isinstance(token, RequestToken) and self._activeEpochs.get(token.scope) == token.epoch:
                del self._activeEpochs[token.scope]
                self._cancelled += 1
                return True
            return False

    def isCurrent(self, token: Optional[RequestToken]) -> bool:
        """Return True iff ``token`` matches the active epoch for its scope."""
        if not isinstance(token, RequestToken):
            return False
        with self._lock:
            return self._activeEpochs.get(token.scope) == token.epoch

    def accept(self, token: Optional[RequestToken]) -> bool:
        """Gate an async response by epoch.

        Returns True if ``token`` is still current. Returns False and increments
        ``staleDroppedCount`` if ``token`` is stale, cancelled, or invalid.
        """
        with self._lock:
            if isinstance(token, RequestToken) and self._activeEpochs.get(token.scope) == token.epoch:
                self._accepted += 1
                return True
            self._staleDropped += 1
            return False

    def currentEpoch(self, scope: str = "default") -> int:
        """Return the active epoch for ``scope``, or 0 if none is active."""
        with self._lock:
            return self._activeEpochs.get(str(scope), 0)

    def activeToken(self, scope: str = "default") -> Optional[RequestToken]:
        """Return the active RequestToken for ``scope``, or None if none is active."""
        scope_key = str(scope)
        with self._lock:
            epoch = self._activeEpochs.get(scope_key)
            if epoch is None:
                return None
            return RequestToken(scope=scope_key, epoch=epoch)

    def stats(self) -> Dict[str, int]:
        """Return a snapshot dictionary of guard counters."""
        with self._lock:
            return {
                "started": self._started,
                "accepted": self._accepted,
                "cancelled": self._cancelled,
                "staleDroppedCount": self._staleDropped,
                "activeScopes": len(self._activeEpochs),
            }


class SubmissionLock:
    """Idempotent submission guard preventing duplicate or concurrent writes.

    A key progresses through: idle -> in-flight -> committed (on success) or
    back to idle (on failure, allowing retry). Committed keys reject further
    acquisitions until explicitly cleared via ``reset()``.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._inFlight: Set[str] = set()
        self._committed: Set[str] = set()
        self._accepted = 0
        self._rejectedInFlight = 0
        self._rejectedDuplicate = 0

    @staticmethod
    def _normalize_key(key: str) -> str:
        k = str(key)
        if not k:
            raise ValueError("SubmissionLock key must not be empty")
        return k

    def acquire(self, key: str) -> bool:
        """Attempt to claim ``key`` for an in-flight write.

        Returns False if ``key`` is already in-flight or already committed.
        """
        k = self._normalize_key(key)
        with self._lock:
            if k in self._inFlight:
                self._rejectedInFlight += 1
                return False
            if k in self._committed:
                self._rejectedDuplicate += 1
                return False
            self._inFlight.add(k)
            self._accepted += 1
            return True

    def complete(self, key: str, *, succeeded: bool) -> bool:
        """Finish an in-flight submission.

        Marks ``key`` committed when ``succeeded`` is True, or releases it for
        retry when ``succeeded`` is False. Returns False if ``key`` was not
        in-flight.
        """
        k = self._normalize_key(key)
        with self._lock:
            if k not in self._inFlight:
                return False
            self._inFlight.remove(k)
            if succeeded:
                self._committed.add(k)
            return True

    def isInFlight(self, key: str) -> bool:
        k = self._normalize_key(key)
        with self._lock:
            return k in self._inFlight

    def isCommitted(self, key: str) -> bool:
        k = self._normalize_key(key)
        with self._lock:
            return k in self._committed

    def reset(self, key: Optional[str] = None) -> None:
        """Clear in-flight and committed state for ``key``, or all keys if None."""
        with self._lock:
            if key is None:
                self._inFlight.clear()
                self._committed.clear()
            else:
                k = self._normalize_key(key)
                self._inFlight.discard(k)
                self._committed.discard(k)

    def stats(self) -> Dict[str, int]:
        """Return a snapshot dictionary of lock counters and state sizes."""
        with self._lock:
            return {
                "accepted": self._accepted,
                "rejectedInFlight": self._rejectedInFlight,
                "rejectedDuplicate": self._rejectedDuplicate,
                "inFlightCount": len(self._inFlight),
                "committedCount": len(self._committed),
            }


class AsyncPagedWindowCache(QObject):
    """Bounded LRU page cache with epoch-gated async/deferred fetch support.

    Never blocks synchronously on remote/simulated page fetches. Strictly
    enforces ``residentPages() <= maxCachedPages`` and
    ``residentItems() <= maxCachedPages * pageSize``.
    """

    pageReady = Signal(int, int)   # pageIndex, itemCount
    pageDropped = Signal(int)      # pageIndex (stale/cancelled/duplicate dropped)
    pageFailed = Signal(int, str)  # pageIndex, errorMessage
    cacheCleared = Signal()

    def __init__(
        self,
        totalCount: int = 0,
        *,
        pageSize: int = 200,
        maxCachedPages: int = 4,
        guard: Optional[RequestEpochGuard] = None,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self._lock = threading.RLock()
        self._totalCount = max(0, int(totalCount))
        self._pageSize = max(1, int(pageSize))
        self._maxCachedPages = max(1, int(maxCachedPages))
        self._guard = guard if guard is not None else RequestEpochGuard()
        self._scopePrefix = f"paged_cache:{id(self)}"
        self._pages: "OrderedDict[int, List[Mapping[str, Any]]]" = OrderedDict()
        self._inFlight: Dict[int, RequestToken] = {}
        self._ownedScopes: Dict[str, RequestToken] = {}
        self._disposed = False

        self._hits = 0
        self._misses = 0
        self._fetched = 0
        self._evictions = 0
        self._staleDropped = 0
        self._failed = 0

        weak_guard = weakref.ref(self._guard)
        lock = self._lock
        in_flight = self._inFlight
        owned_scopes = self._ownedScopes
        pages = self._pages

        def _on_destroyed() -> None:
            guard_obj = weak_guard()
            with lock:
                if guard_obj is not None:
                    for tok in in_flight.values():
                        guard_obj._cancel_if_current(tok)
                    for tok in owned_scopes.values():
                        guard_obj.release(tok)
                in_flight.clear()
                owned_scopes.clear()
                pages.clear()

        self._destroyed_handler = _on_destroyed
        self._destroyed_connected = True
        self.destroyed[()].connect(_on_destroyed)

    def _scope_for_page(self, pageIndex: int) -> str:
        return f"{self._scopePrefix}:page:{pageIndex}"

    def _page_bounds(self, pageIndex: int) -> Tuple[int, int]:
        offset = pageIndex * self._pageSize
        limit = min(self._pageSize, max(0, self._totalCount - offset))
        return offset, limit

    def _is_valid_page(self, pageIndex: int) -> bool:
        if pageIndex < 0:
            return False
        return (pageIndex * self._pageSize) < self._totalCount

    def guard(self) -> RequestEpochGuard:
        return self._guard

    def totalCount(self) -> int:
        with self._lock:
            return self._totalCount

    def pageSize(self) -> int:
        return self._pageSize

    def maxCachedPages(self) -> int:
        return self._maxCachedPages

    def pageCount(self) -> int:
        with self._lock:
            if self._totalCount <= 0:
                return 0
            return (self._totalCount + self._pageSize - 1) // self._pageSize

    def pageRange(self, pageIndex: int) -> Tuple[int, int]:
        """Return ``(offset, limit)`` for ``pageIndex`` within ``totalCount``."""
        idx = int(pageIndex)
        with self._lock:
            if not self._is_valid_page(idx):
                return (0, 0)
            return self._page_bounds(idx)

    def residentPages(self) -> int:
        with self._lock:
            return len(self._pages)

    def residentItems(self) -> int:
        with self._lock:
            return sum(len(items) for items in self._pages.values())

    def residentItemCount(self) -> int:
        """Alias matching VirtualListModel.residentItemCount()."""
        return self.residentItems()

    def isPageCached(self, pageIndex: int) -> bool:
        with self._lock:
            return int(pageIndex) in self._pages

    def isPageInFlight(self, pageIndex: int) -> bool:
        with self._lock:
            return int(pageIndex) in self._inFlight

    def _track_token_locked(self, pageIndex: int, token: RequestToken) -> None:
        self._inFlight[pageIndex] = token
        self._ownedScopes[token.scope] = token

    def _release_owned_locked(self, token: RequestToken) -> None:
        self._guard.release(token)
        if self._ownedScopes.get(token.scope) == token:
            del self._ownedScopes[token.scope]

    def _cancel_owned_locked(self, token: RequestToken) -> int:
        cancelled = 1 if self._guard._cancel_if_current(token) else 0
        if self._ownedScopes.get(token.scope) == token:
            del self._ownedScopes[token.scope]
        return cancelled

    def setTotalCount(self, totalCount: int, *, clearCache: bool = True) -> None:
        """Update dataset size; cancels in-flight fetches and clears cache by default.

        When ``clearCache=False``, out-of-range in-flight fetches are cancelled
        and released, out-of-range resident pages are evicted, and a resident
        new last page is clipped to the updated boundary.
        """
        new_total = max(0, int(totalCount))
        with self._lock:
            self._totalCount = new_total
            if clearCache:
                self._cancel_all_locked()
                self._pages.clear()
            else:
                invalid_in_flight = [
                    idx for idx in self._inFlight if not self._is_valid_page(idx)
                ]
                for idx in invalid_in_flight:
                    token = self._inFlight.pop(idx)
                    self._cancel_owned_locked(token)

                invalid_pages = [
                    idx for idx in self._pages if not self._is_valid_page(idx)
                ]
                for idx in invalid_pages:
                    del self._pages[idx]

                if new_total > 0:
                    last_page = (new_total - 1) // self._pageSize
                    _, last_limit = self._page_bounds(last_page)
                    if last_page in self._pages and len(self._pages[last_page]) > last_limit:
                        self._pages[last_page] = self._pages[last_page][:last_limit]
        if clearCache:
            self.cacheCleared.emit()

    def _cancel_all_locked(self) -> int:
        count = 0
        for token in self._inFlight.values():
            count += self._cancel_owned_locked(token)
        self._inFlight.clear()
        for token in list(self._ownedScopes.values()):
            self._guard.release(token)
        self._ownedScopes.clear()
        return count

    def cancelPage(self, pageIndex: int) -> bool:
        """Cancel an in-flight fetch for ``pageIndex`` if present."""
        idx = int(pageIndex)
        with self._lock:
            token = self._inFlight.pop(idx, None)
            if token is None:
                return False
            self._cancel_owned_locked(token)
            return True

    def cancelAll(self) -> int:
        """Cancel all in-flight page fetches managed by this cache."""
        with self._lock:
            return self._cancel_all_locked()

    def clear(self) -> None:
        """Cancel all in-flight fetches and evict all resident pages."""
        with self._lock:
            self._cancel_all_locked()
            self._pages.clear()
        self.cacheCleared.emit()

    def dispose(self) -> None:
        """Cancel and release all scopes owned by this cache and evict resident pages.

        Safe to call repeatedly or after Qt signal disconnection / teardown.
        """
        with self._lock:
            self._disposed = True
            self._cancel_all_locked()
            self._pages.clear()
            should_disconnect = self._destroyed_connected
            self._destroyed_connected = False
        if should_disconnect:
            try:
                self.destroyed[()].disconnect(self._destroyed_handler)
            except (RuntimeError, TypeError):
                pass

    def peekPage(self, pageIndex: int) -> Optional[List[Mapping[str, Any]]]:
        """Non-blocking cache lookup for a page; promotes LRU position on hit."""
        idx = int(pageIndex)
        with self._lock:
            page = self._pages.get(idx)
            if page is None:
                self._misses += 1
                return None
            self._pages.move_to_end(idx)
            self._hits += 1
            return list(page)

    def peekItem(self, row: int) -> Optional[Mapping[str, Any]]:
        """Non-blocking cache lookup for a row; returns None on cache miss."""
        row_idx = int(row)
        with self._lock:
            if not (0 <= row_idx < self._totalCount):
                return None
            page_idx, sub_idx = divmod(row_idx, self._pageSize)
            page = self._pages.get(page_idx)
            if page is None:
                self._misses += 1
                return None
            self._pages.move_to_end(page_idx)
            self._hits += 1
            if 0 <= sub_idx < len(page):
                return page[sub_idx]
            return None

    def beginPageFetch(self, pageIndex: int) -> Optional[RequestToken]:
        """Start (or supersede) an async fetch for ``pageIndex``.

        Returns a RequestToken that must be supplied to ``completePageFetch`` or
        ``failPageFetch``, or None if ``pageIndex`` is outside ``totalCount``.
        """
        idx = int(pageIndex)
        with self._lock:
            if self._disposed or not self._is_valid_page(idx):
                return None
            token = self._guard.begin(self._scope_for_page(idx))
            self._track_token_locked(idx, token)
            return token

    def completePageFetch(
        self,
        pageIndex: int,
        token: RequestToken,
        items: Sequence[Mapping[str, Any]],
    ) -> bool:
        """Commit an async page response iff ``token`` is still current.

        Drops stale, cancelled, or duplicate completions without mutating cache
        state and strictly enforces page/item LRU bounds.
        """
        idx = int(pageIndex)
        dropped = False
        stored_count = 0
        with self._lock:
            is_expected = self._inFlight.get(idx) == token
            if not is_expected:
                if not self._guard.isCurrent(token):
                    self._guard.accept(token)
                self._staleDropped += 1
                dropped = True
            elif not self._guard.accept(token):
                self._inFlight.pop(idx, None)
                self._release_owned_locked(token)
                self._staleDropped += 1
                dropped = True
            elif not self._is_valid_page(idx):
                self._inFlight.pop(idx, None)
                self._release_owned_locked(token)
                self._staleDropped += 1
                dropped = True
            else:
                self._inFlight.pop(idx, None)
                self._release_owned_locked(token)
                _offset, limit = self._page_bounds(idx)
                bounded = list(items)[:limit]
                self._pages[idx] = bounded
                self._pages.move_to_end(idx)
                self._fetched += 1
                stored_count = len(bounded)
                while len(self._pages) > self._maxCachedPages:
                    self._pages.popitem(last=False)
                    self._evictions += 1

        if dropped:
            self.pageDropped.emit(idx)
            return False
        self.pageReady.emit(idx, stored_count)
        return True

    def failPageFetch(self, pageIndex: int, token: RequestToken, error: str) -> bool:
        """Record a failed async page fetch iff ``token`` is still current."""
        idx = int(pageIndex)
        msg = str(error)
        dropped = False
        with self._lock:
            is_expected = self._inFlight.get(idx) == token
            if not is_expected:
                if not self._guard.isCurrent(token):
                    self._guard.accept(token)
                self._staleDropped += 1
                dropped = True
            elif not self._guard.accept(token):
                self._inFlight.pop(idx, None)
                self._release_owned_locked(token)
                self._staleDropped += 1
                dropped = True
            else:
                self._inFlight.pop(idx, None)
                self._release_owned_locked(token)
                self._failed += 1

        if dropped:
            self.pageDropped.emit(idx)
            return False
        self.pageFailed.emit(idx, msg)
        return True

    def requestPage(
        self,
        pageIndex: int,
        provider: AsyncPageProviderFn,
        *,
        force: bool = False,
    ) -> Optional[RequestToken]:
        """Request ``pageIndex`` via an async callback provider without blocking.

        ``provider`` is invoked as ``provider(offset, limit, done)``, where
        ``done(items)`` delivers the fetched page asynchronously or synchronously.
        Returns the issued RequestToken when a new fetch is started, or None if
        satisfied from cache, already in-flight (when ``force`` is False), or
        out of range.
        """
        idx = int(pageIndex)
        with self._lock:
            if self._disposed or not self._is_valid_page(idx):
                return None
            if not force and idx in self._pages:
                self._pages.move_to_end(idx)
                self._hits += 1
                return None
            if not force and idx in self._inFlight:
                return self._inFlight[idx]
            offset, limit = self._page_bounds(idx)
            token = self._guard.begin(self._scope_for_page(idx))
            self._track_token_locked(idx, token)
            self._misses += 1

        def _on_done(items: Sequence[Mapping[str, Any]]) -> None:
            self.completePageFetch(idx, token, items)

        try:
            provider(offset, limit, _on_done)
        except Exception as exc:
            self.failPageFetch(idx, token, str(exc))
        return token

    def requestItem(
        self,
        row: int,
        provider: AsyncPageProviderFn,
    ) -> Optional[Mapping[str, Any]]:
        """Non-blocking row lookup that triggers an async page fetch on cache miss."""
        row_idx = int(row)
        with self._lock:
            if not (0 <= row_idx < self._totalCount):
                return None
            page_idx, sub_idx = divmod(row_idx, self._pageSize)
            page = self._pages.get(page_idx)
            if page is not None:
                self._pages.move_to_end(page_idx)
                self._hits += 1
                return page[sub_idx] if 0 <= sub_idx < len(page) else None
        self.requestPage(page_idx, provider)
        return None

    def stats(self) -> Dict[str, int]:
        """Return a snapshot dictionary of cache bounds, occupancy, and counters."""
        with self._lock:
            resident_items = sum(len(items) for items in self._pages.values())
            return {
                "totalCount": self._totalCount,
                "pageSize": self._pageSize,
                "maxCachedPages": self._maxCachedPages,
                "maxResidentItems": self._maxCachedPages * self._pageSize,
                "residentPages": len(self._pages),
                "residentItems": resident_items,
                "inFlightPages": len(self._inFlight),
                "hits": self._hits,
                "misses": self._misses,
                "fetched": self._fetched,
                "evictions": self._evictions,
                "staleDroppedCount": self._staleDropped,
                "failed": self._failed,
            }
