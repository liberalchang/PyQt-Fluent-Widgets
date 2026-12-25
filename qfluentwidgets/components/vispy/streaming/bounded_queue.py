# coding:utf-8
"""
有界点云分块队列（同时约束块数与字节预算，支持取消唤醒）。

生产者满额时阻塞；取消或关闭时立即唤醒所有等待线程并释放队列内缓存引用。
"""

from collections import deque
import threading
from typing import Callable, Deque, Dict, List, Optional

from .models import PointCloudChunk


class BoundedChunkQueue:
    """线程安全的有界分块队列。"""

    def __init__(self, max_chunks: int = 8, max_bytes: int = 64 * 1024 * 1024):
        if max_chunks < 1:
            raise ValueError("max_chunks 必须 >= 1")
        if max_bytes < 1024:
            raise ValueError("max_bytes 必须 >= 1024")
        self._max_chunks = int(max_chunks)
        self._max_bytes = int(max_bytes)
        self._items: Deque[PointCloudChunk] = deque()
        self._current_bytes = 0
        self._peak_chunks = 0
        self._peak_bytes = 0
        self._dropped_chunks = 0
        self._dropped_bytes = 0
        self._closed = False
        self._lock = threading.Lock()
        self._not_full = threading.Condition(self._lock)
        self._not_empty = threading.Condition(self._lock)

    def update_limits(self, max_chunks: int, max_bytes: int) -> None:
        with self._lock:
            self._max_chunks = max(1, int(max_chunks))
            self._max_bytes = max(1024, int(max_bytes))
            self._not_full.notify_all()

    def _has_capacity_locked(self, chunk_bytes: int) -> bool:
        if len(self._items) >= self._max_chunks:
            return False
        # 空队列时允许单块超过字节预算，避免单个大块永久死锁
        if not self._items:
            return True
        return (self._current_bytes + chunk_bytes) <= self._max_bytes

    def put(
        self,
        chunk: PointCloudChunk,
        *,
        cancel_event: Optional[threading.Event] = None,
        timeout: Optional[float] = None,
    ) -> bool:
        """
        将分块入队。满额时阻塞直到有空间、被取消或关闭。

        Returns:
            True 表示成功入队；False 表示因取消/关闭/超时被丢弃（且已释放）。
        """
        chunk_bytes = chunk.actual_nbytes
        with self._not_full:
            while not self._closed:
                if cancel_event is not None and cancel_event.is_set():
                    self._dropped_chunks += 1
                    self._dropped_bytes += chunk.release()
                    return False
                if self._has_capacity_locked(chunk_bytes):
                    self._items.append(chunk)
                    self._current_bytes += chunk_bytes
                    if len(self._items) > self._peak_chunks:
                        self._peak_chunks = len(self._items)
                    if self._current_bytes > self._peak_bytes:
                        self._peak_bytes = self._current_bytes
                    self._not_empty.notify()
                    return True
                wait_slice = 0.05 if timeout is None else min(0.05, max(0.0, timeout))
                if wait_slice == 0.0 and timeout is not None:
                    self._dropped_chunks += 1
                    self._dropped_bytes += chunk.release()
                    return False
                self._not_full.wait(timeout=wait_slice)
                if timeout is not None:
                    timeout -= wait_slice
                    if timeout <= 0.0:
                        self._dropped_chunks += 1
                        self._dropped_bytes += chunk.release()
                        return False

            self._dropped_chunks += 1
            self._dropped_bytes += chunk.release()
            return False

    def pop_batch(
        self,
        max_chunks: int = 2,
        max_points: int = 250_000,
        *,
        priority_key: Optional[Callable[[PointCloudChunk], tuple]] = None,
    ) -> List[PointCloudChunk]:
        """非阻塞地弹出最多 max_chunks 块 / max_points 点（首帧与高优先级优先）。"""
        if max_chunks < 1:
            return []
        result: List[PointCloudChunk] = []
        points = 0
        with self._lock:
            if not self._items:
                return []
            if priority_key is not None and len(self._items) > 1:
                ordered = sorted(self._items, key=priority_key)
                self._items = deque(ordered)

            while self._items and len(result) < max_chunks:
                head = self._items[0]
                head_pts = head.point_count
                if result and (points + head_pts) > max_points:
                    break
                chunk = self._items.popleft()
                cbytes = chunk.actual_nbytes
                self._current_bytes = max(0, self._current_bytes - cbytes)
                result.append(chunk)
                points += head_pts

            if result:
                self._not_full.notify_all()
        return result

    def clear(self, *, predicate: Optional[Callable[[PointCloudChunk], bool]] = None) -> int:
        """清空队列（或仅移除匹配 predicate 的块），立即唤醒等待生产者并返回释放块数。"""
        removed = 0
        with self._lock:
            if predicate is None:
                while self._items:
                    chunk = self._items.popleft()
                    freed = chunk.release()
                    self._current_bytes = max(0, self._current_bytes - freed)
                    self._dropped_chunks += 1
                    self._dropped_bytes += freed
                    removed += 1
                self._current_bytes = 0
            else:
                kept: Deque[PointCloudChunk] = deque()
                for chunk in self._items:
                    if predicate(chunk):
                        freed = chunk.release()
                        self._current_bytes = max(0, self._current_bytes - freed)
                        self._dropped_chunks += 1
                        self._dropped_bytes += freed
                        removed += 1
                    else:
                        kept.append(chunk)
                self._items = kept
            if removed > 0:
                self._not_full.notify_all()
        return removed

    def close(self) -> int:
        """关闭队列，丢弃所有缓存并唤醒所有阻塞线程。"""
        with self._lock:
            self._closed = True
            removed = 0
            while self._items:
                chunk = self._items.popleft()
                freed = chunk.release()
                self._dropped_chunks += 1
                self._dropped_bytes += freed
                removed += 1
            self._current_bytes = 0
            self._not_full.notify_all()
            self._not_empty.notify_all()
            return removed

    def reopen(self) -> None:
        with self._lock:
            self._closed = False

    def wake_all(self) -> None:
        """立即唤醒所有因预算阻塞的生产者与消费者。"""
        with self._lock:
            self._not_full.notify_all()
            self._not_empty.notify_all()

    def stats(self) -> Dict[str, int]:
        with self._lock:
            return {
                "current_chunks": len(self._items),
                "current_bytes": self._current_bytes,
                "peak_chunks": self._peak_chunks,
                "peak_bytes": self._peak_bytes,
                "dropped_chunks": self._dropped_chunks,
                "dropped_bytes": self._dropped_bytes,
                "max_chunks": self._max_chunks,
                "max_bytes": self._max_bytes,
            }

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)
