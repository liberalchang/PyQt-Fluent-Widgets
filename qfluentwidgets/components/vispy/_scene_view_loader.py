# coding:utf-8
"""Internal async loader primitives and Qt bridge for VispySceneView."""

from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import QObject, Signal

try:
    import shiboken6
except ImportError:  # pragma: no cover
    shiboken6 = None

from .scene_assets import LayerTransform, ReadOptions, SceneAsset, SceneError


def is_scene_alive(obj: Any) -> bool:
    """判断 Qt 场景/控件对象底层 C++ 实例是否仍然有效"""
    if obj is None:
        return False
    if shiboken6 is not None and isinstance(obj, QObject):
        try:
            return bool(shiboken6.isValid(obj))
        except Exception:
            return False
    return not bool(getattr(obj, "_destroyed_flag", False))


class LoadJobState(Enum):
    """后台文件读取任务生命周期状态（独立于场景展示结果）"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


_MAX_RETAINED_HANDLES = 512


def _normalize_source_key(source: Union[str, Path]) -> str:
    """规范化路径键，用于同一文件的并发重入匹配（保留原始 source 字符串）"""
    try:
        raw = os.fspath(source)
        return os.path.normcase(os.path.abspath(raw))
    except (OSError, TypeError, ValueError):
        return str(source)


@dataclass
class _LoadJob:
    job_id: str
    source: str
    source_key: str
    generation: int
    options: ReadOptions
    transform: Optional[LayerTransform]
    name: Optional[str]
    fit: bool
    lock: threading.Lock = field(default_factory=threading.Lock)
    done_event: threading.Event = field(default_factory=threading.Event)
    state: LoadJobState = LoadJobState.PENDING
    cancelled: bool = False
    cancel_emitted: bool = False
    released: bool = False
    released_at: Optional[float] = None
    error_reason: Optional[str] = None
    future: Optional[Future] = None
    outcome: Optional[Tuple[LoadJobState, Any, Any]] = None


class LoadTaskHandle:
    """任务级完成凭据：独立于控件生命周期存活，关闭或销毁后仍可安全查询与等待"""

    def __init__(self, job: _LoadJob):
        self._job = job

    @property
    def job_id(self) -> str:
        return self._job.job_id

    @property
    def source(self) -> str:
        return self._job.source

    @property
    def generation(self) -> int:
        return self._job.generation

    @property
    def state(self) -> LoadJobState:
        with self._job.lock:
            return self._job.state

    @property
    def cancel_requested(self) -> bool:
        with self._job.lock:
            return self._job.cancelled

    @property
    def is_done(self) -> bool:
        return self._job.done_event.is_set()

    @property
    def is_released(self) -> bool:
        with self._job.lock:
            return self._job.released

    @property
    def released_at(self) -> Optional[float]:
        with self._job.lock:
            return self._job.released_at

    @property
    def error_reason(self) -> Optional[str]:
        with self._job.lock:
            return self._job.error_reason

    def wait(self, timeout: Optional[float] = None) -> bool:
        """等待后台读取器退出并标记资源已释放；不泵送 Qt 事件，可跨线程及销毁后调用"""
        return self._job.done_event.wait(timeout=timeout)

    def snapshot(self) -> Dict[str, Any]:
        """返回用于日志与故障诊断的任务状态快照"""
        with self._job.lock:
            return {
                "job_id": self._job.job_id,
                "source": self._job.source,
                "generation": self._job.generation,
                "state": self._job.state.value,
                "cancel_requested": self._job.cancelled,
                "released": self._job.released,
                "released_at": self._job.released_at,
                "error_reason": self._job.error_reason,
            }

    def __repr__(self) -> str:
        snap = self.snapshot()
        return (
            f"LoadTaskHandle(job_id={snap['job_id']!r}, state={snap['state']!r}, "
            f"generation={snap['generation']}, released={snap['released']})"
        )


class _LoadTracker:
    """线程安全的在途任务跟踪器：不持有控件强引用，可独立存活至最后一个任务退出"""

    def __init__(self, executor: ThreadPoolExecutor, max_recent_handles: int = _MAX_RETAINED_HANDLES):
        self._lock = threading.Lock()
        self._accepting = True
        self._executor: Optional[ThreadPoolExecutor] = executor
        self._max_recent_handles = max(0, int(max_recent_handles))
        self._inflight: Dict[str, _LoadJob] = {}
        self._inflight_handles: Dict[str, LoadTaskHandle] = {}
        self._external_handles: Dict[str, Any] = {}
        self._external_source_keys: Dict[str, str] = {}
        self._recent_handles: "OrderedDict[str, LoadTaskHandle]" = OrderedDict()
        self._drain_epoch = 0
        self._last_emitted_drain_epoch = -1

    def is_accepting(self) -> bool:
        with self._lock:
            return self._accepting

    def stop_accepting(self) -> None:
        with self._lock:
            self._accepting = False

    def register(self, job: _LoadJob) -> LoadTaskHandle:
        handle = LoadTaskHandle(job)
        with self._lock:
            self._drain_epoch += 1
            self._inflight[job.job_id] = job
            self._inflight_handles[job.job_id] = handle
        return handle

    def register_external(self, handle: Any) -> None:
        """登记外部在途读取任务（如 M15 分块流式加载）以统一跟踪在途计数与排空状态"""
        jid = str(handle.job_id)
        skey = _normalize_source_key(handle.source)
        with self._lock:
            self._drain_epoch += 1
            self._external_handles[jid] = handle
            self._external_source_keys[jid] = skey

    def finalize_external(self, job_id: str) -> Optional[int]:
        """标记外部读取任务已退出并释放资源；所有在途任务归零时返回 drain_epoch"""
        jid = str(job_id)
        drained_epoch: Optional[int] = None
        with self._lock:
            handle = self._external_handles.pop(jid, None)
            self._external_source_keys.pop(jid, None)
            if handle is not None:
                if self._max_recent_handles > 0:
                    self._recent_handles[jid] = handle
                    self._recent_handles.move_to_end(jid)
                    while len(self._recent_handles) > self._max_recent_handles:
                        self._recent_handles.popitem(last=False)
                if not self._inflight and not self._external_handles:
                    drained_epoch = self._drain_epoch
        return drained_epoch

    def pending_count(self) -> int:
        with self._lock:
            return len(self._inflight) + len(self._external_handles)

    def get_handle(self, job_id: str) -> Optional[LoadTaskHandle]:
        with self._lock:
            handle = self._inflight_handles.get(job_id)
            if handle is not None:
                return handle
            ext = self._external_handles.get(job_id)
            if ext is not None:
                return ext
            return self._recent_handles.get(job_id)

    def get_path_handles(self, path: Union[str, Path]) -> List[LoadTaskHandle]:
        key = _normalize_source_key(path)
        with self._lock:
            res: List[Any] = [
                self._inflight_handles.get(jid) or LoadTaskHandle(job)
                for jid, job in self._inflight.items()
                if job.source_key == key
            ]
            for jid, handle in self._external_handles.items():
                if self._external_source_keys.get(jid) == key:
                    res.append(handle)
            return res

    def get_inflight_handles(self) -> List[LoadTaskHandle]:
        with self._lock:
            res: List[Any] = [
                self._inflight_handles.get(jid) or LoadTaskHandle(job)
                for jid, job in self._inflight.items()
            ]
            res.extend(self._external_handles.values())
            return res

    def finalize_job(
        self,
        job: _LoadJob,
        final_state: LoadJobState,
        error_reason: Optional[str] = None,
    ) -> Optional[int]:
        """幂等地标记任务资源已释放、断开大对象/Future 引用并移入有界历史表；归零时返回 drain_epoch"""
        with job.lock:
            if not job.released:
                job.state = final_state
                job.error_reason = error_reason
                job.released = True
                job.released_at = time.monotonic()
            # 始终断开大载荷/异常回溯与 Future 回调闭包引用，避免句柄或历史表泄漏内存
            job.outcome = None
            job.future = None

        drained_epoch: Optional[int] = None
        with self._lock:
            removed = self._inflight.pop(job.job_id, None)
            handle = self._inflight_handles.pop(job.job_id, None)
            if removed is not None:
                if self._max_recent_handles > 0:
                    self._recent_handles[job.job_id] = handle or LoadTaskHandle(job)
                    self._recent_handles.move_to_end(job.job_id)
                    while len(self._recent_handles) > self._max_recent_handles:
                        self._recent_handles.popitem(last=False)
                if not self._inflight and not self._external_handles:
                    drained_epoch = self._drain_epoch

        job.done_event.set()
        return drained_epoch

    def claim_drained_emission(self, epoch: int) -> bool:
        """GUI 线程发出 loadsDrained 前复核代次、在途计数与去重状态"""
        with self._lock:
            if (
                epoch != self._drain_epoch
                or self._inflight
                or self._external_handles
                or epoch <= self._last_emitted_drain_epoch
            ):
                return False
            self._last_emitted_drain_epoch = epoch
            return True

    def cancel_all_inflight(self) -> None:
        """销毁兜底路径：先收集并标记取消，再在锁外取消 Future"""
        with self._lock:
            jobs = list(self._inflight.values())
        futures: List[Future] = []
        for job in jobs:
            with job.lock:
                job.cancelled = True
                fut = job.future
            if fut is not None:
                futures.append(fut)
        for fut in futures:
            fut.cancel()

    def shutdown_executor(self) -> None:
        """非阻塞关闭线程池（可安全重复调用）"""
        with self._lock:
            self._accepting = False
            executor = self._executor
            self._executor = None
        if executor is not None:
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass


def _run_load_worker(
    job: _LoadJob,
    tracker: _LoadTracker,
    read_asset_fn: Callable[..., SceneAsset],
) -> None:
    """后台读取执行函数：不持有控件引用，确保异常/取消均记录最终结果"""
    asset: Any = None
    error: Any = None
    final_state = LoadJobState.CANCELLED
    try:
        with job.lock:
            if job.cancelled or not tracker.is_accepting():
                final_state = LoadJobState.CANCELLED
                return
            job.state = LoadJobState.RUNNING

        try:
            asset = read_asset_fn(job.source, job.options)
            final_state = LoadJobState.COMPLETED
        except Exception as exc:
            exc.__traceback__ = None
            error = exc
            final_state = LoadJobState.FAILED
    finally:
        with job.lock:
            if job.cancelled:
                final_state = LoadJobState.CANCELLED
                asset = None
                error = None
            job.outcome = (final_state, asset, error)


def _make_done_callback(
    job: _LoadJob,
    tracker: _LoadTracker,
    bridge: "_AsyncResultBridge",
) -> Callable[[Future], None]:
    """统一 Future 完成回调：覆盖正常、异常、排队取消与运行中取消"""

    def _on_done(fut: Future) -> None:
        asset: Any = None
        error: Any = None
        final_state = LoadJobState.CANCELLED
        # 转移 outcome 并立即清空，避免异常/完成路径继续持有大资产或 traceback
        with job.lock:
            outcome = job.outcome
            job.outcome = None

        if fut.cancelled():
            final_state = LoadJobState.CANCELLED
        else:
            exc = fut.exception()
            if exc is not None:
                exc.__traceback__ = None
                error = exc
                final_state = LoadJobState.FAILED
            elif outcome is not None:
                final_state, asset, error = outcome
            else:
                final_state = LoadJobState.CANCELLED
        outcome = None

        with job.lock:
            if job.cancelled:
                final_state = LoadJobState.CANCELLED
                asset = None
                error = None
            skip_result_emit = job.cancel_emitted

        error_payload = (
            _load_error_to_dict(job.job_id, job.source, error)
            if error is not None
            else None
        )
        error_reason = error_payload["reason"] if error_payload is not None else None
        # 立即释放原始异常对象引用，避免经 Qt 队列信号继续滞留异常或回溯栈
        error = None
        drained_epoch = tracker.finalize_job(job, final_state, error_reason=error_reason)

        try:
            if not skip_result_emit:
                bridge.emit_result(job.job_id, job.generation, asset, error_payload)
        finally:
            asset = None
            error_payload = None
        if drained_epoch is not None:
            bridge.emit_drained(drained_epoch)

    return _on_done


def _load_error_to_dict(job_id: str, source: str, error: Any) -> Dict[str, str]:
    """将异常或已归一化错误字典转换为纯字符串字典，避免跨线程传递异常回溯"""
    if isinstance(error, dict):
        err_dict = dict(error)
        err_dict.setdefault("job_id", job_id)
        err_dict.setdefault("source", source)
        err_dict.setdefault("reason", "")
        err_dict.setdefault("hint", "")
        return err_dict
    if isinstance(error, SceneError):
        err_dict = error.to_dict()
        err_dict["job_id"] = job_id
        return err_dict
    return {
        "code": "LOAD_ERROR",
        "source": source,
        "format": "",
        "reason": str(error),
        "hint": "",
        "job_id": job_id,
    }


def _wait_for_handles(handles: Sequence[LoadTaskHandle], timeout: Optional[float]) -> bool:
    """按统一截止时间等待一组任务完成凭据，不阻塞 Qt 事件队列"""
    if not handles:
        return True
    deadline = None if timeout is None else (time.monotonic() + max(0.0, float(timeout)))
    for handle in handles:
        if deadline is None:
            if not handle.wait(None):
                return False
        else:
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                if not handle.is_done:
                    return False
                continue
            if not handle.wait(remaining):
                return False
    return True


class _AsyncResultBridge(QObject):
    """线程安全结果回传桥，确保所有场景变更与信号在 GUI 线程执行"""

    resultReady = Signal(str, int, object, object)  # job_id, generation, asset, error
    loadsDrained = Signal(int)  # drain_epoch

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._closed = False

    def detach(self) -> None:
        with self._lock:
            self._closed = True

    def emit_result(self, job_id: str, generation: int, asset: Any, error: Any) -> None:
        with self._lock:
            if self._closed or not is_scene_alive(self):
                return
        try:
            self.resultReady.emit(job_id, generation, asset, error)
        except RuntimeError:
            pass

    def emit_drained(self, drain_epoch: int) -> None:
        with self._lock:
            if self._closed or not is_scene_alive(self):
                return
        try:
            self.loadsDrained.emit(int(drain_epoch))
        except RuntimeError:
            pass
