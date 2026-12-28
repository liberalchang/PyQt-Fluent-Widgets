# coding:utf-8
"""M14.4 D TaskCenter: background task progress, cooperative cancellation, and retry."""
from copy import deepcopy
from dataclasses import dataclass, field
from enum import Enum
import threading
from typing import Any, Callable, Dict, List, Optional
import uuid

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import designTokens
from ...common.theme_qss_adapter import build_scrollbar_qss
from ._utils import isQtValid, themeTokensDict, utcIsoNow


class TaskStatus(Enum):
    """Lifecycle states for a task entry in TaskCenter."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


_STATUS_LABELS: Dict[TaskStatus, str] = {
    TaskStatus.PENDING: "等待中",
    TaskStatus.RUNNING: "进行中",
    TaskStatus.SUCCEEDED: "已完成",
    TaskStatus.FAILED: "失败",
    TaskStatus.CANCELLED: "已取消",
}


class TaskCancelToken:
    """Thread-safe cooperative cancellation token for background tasks."""

    def __init__(self):
        self._lock = threading.Lock()
        self._cancelled = False
        self._callbacks: List[Callable[[], None]] = []

    def isCancelled(self) -> bool:
        with self._lock:
            return self._cancelled

    def cancel(self) -> bool:
        with self._lock:
            if self._cancelled:
                return False
            self._cancelled = True
            cbs = list(self._callbacks)
        for cb in cbs:
            try:
                cb()
            except Exception:
                pass
        return True

    def reset(self):
        with self._lock:
            self._cancelled = False

    def onCancel(self, callback: Callable[[], None]):
        invoke_now = False
        with self._lock:
            if self._cancelled:
                invoke_now = True
            else:
                self._callbacks.append(callback)
        if invoke_now:
            callback()


@dataclass
class TaskEntry:
    """Mutable state descriptor for one task shown inside TaskCenter."""

    taskId: str
    title: str
    status: TaskStatus = TaskStatus.RUNNING
    progress: int = 0  # 0..100 or -1 for indeterminate
    message: str = ""
    error: str = ""
    cancellable: bool = True
    retryable: bool = False
    attempt: int = 1
    token: TaskCancelToken = field(default_factory=TaskCancelToken)
    createdAt: str = field(default_factory=utcIsoNow)
    updatedAt: str = field(default_factory=utcIsoNow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    cancelHandler: Optional[Callable[[], None]] = None
    retryHandler: Optional[Callable[["TaskEntry"], None]] = None


class _TaskRow(QFrame):
    """Row widget rendering a single TaskEntry."""

    def __init__(self, entry: TaskEntry, center: "TaskCenter"):
        super().__init__(center)
        self.setObjectName("taskCenterRow")
        self.taskId = entry.taskId

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(8)
        self._titleLabel = QLabel(entry.title, self)
        self._titleLabel.setObjectName("taskRowTitle")
        self._statusLabel = QLabel("", self)
        self._statusLabel.setObjectName("taskRowStatus")

        self._cancelBtn = QPushButton("取消", self)
        self._cancelBtn.setObjectName("taskCancelBtn")
        self._cancelBtn.setAccessibleName(f"取消任务 {entry.title}")
        self._cancelBtn.clicked.connect(lambda: center.cancelTask(self.taskId))

        self._retryBtn = QPushButton("重试", self)
        self._retryBtn.setObjectName("taskRetryBtn")
        self._retryBtn.setAccessibleName(f"重试任务 {entry.title}")
        self._retryBtn.clicked.connect(lambda: center.retryTask(self.taskId))

        top.addWidget(self._titleLabel, 1)
        top.addWidget(self._statusLabel, 0)
        top.addWidget(self._cancelBtn, 0)
        top.addWidget(self._retryBtn, 0)

        self._progress = QProgressBar(self)
        self._progress.setObjectName("taskRowProgress")
        self._progress.setTextVisible(True)
        self._progress.setFixedHeight(12)

        self._messageLabel = QLabel("", self)
        self._messageLabel.setObjectName("taskRowMessage")
        self._messageLabel.setWordWrap(True)

        layout.addLayout(top)
        layout.addWidget(self._progress)
        layout.addWidget(self._messageLabel)

        self.sync(entry)

    def sync(self, entry: TaskEntry):
        self._titleLabel.setText(
            f"{entry.title}（第 {entry.attempt} 次）" if entry.attempt > 1 else entry.title
        )
        self._statusLabel.setText(_STATUS_LABELS.get(entry.status, entry.status.value))
        self._statusLabel.setProperty("taskStatus", entry.status.value)

        if entry.progress < 0:
            self._progress.setRange(0, 0)
        else:
            self._progress.setRange(0, 100)
            self._progress.setValue(max(0, min(100, int(entry.progress))))

        detail = entry.error if (entry.status == TaskStatus.FAILED and entry.error) else entry.message
        self._messageLabel.setText(detail)
        self._messageLabel.setVisible(bool(detail))

        is_active = entry.status in (TaskStatus.PENDING, TaskStatus.RUNNING)
        self._cancelBtn.setVisible(entry.cancellable and is_active)
        self._cancelBtn.setEnabled(entry.cancellable and is_active and not entry.token.isCancelled())

        can_retry = entry.retryable and entry.status in (TaskStatus.FAILED, TaskStatus.CANCELLED)
        self._retryBtn.setVisible(can_retry)
        self._retryBtn.setEnabled(can_retry)


class TaskCenter(QWidget):
    """Panel managing background tasks with progress, cooperative cancel, and retry."""

    taskAdded = Signal(str)
    taskUpdated = Signal(str)
    taskCancelRequested = Signal(str)
    taskRetryRequested = Signal(str)
    taskCompleted = Signal(str, str)  # (taskId, statusValue)

    def __init__(self, parent: Optional[QWidget] = None, *, title: str = "任务中心"):
        super().__init__(parent)
        self.setObjectName("taskCenter")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._tasks: Dict[str, TaskEntry] = {}
        self._rows: Dict[str, _TaskRow] = {}
        self._filterStatus: Optional[TaskStatus] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)
        self._headerTitle = QLabel(title, self)
        self._headerTitle.setObjectName("taskCenterTitle")
        self._summaryLabel = QLabel("进行中 0 / 共 0", self)
        self._summaryLabel.setObjectName("taskCenterSummary")

        self._filterCombo = QComboBox(self)
        self._filterCombo.addItem("全部", None)
        for st in TaskStatus:
            self._filterCombo.addItem(_STATUS_LABELS[st], st)
        self._filterCombo.currentIndexChanged.connect(self._onFilterChanged)

        self._clearBtn = QPushButton("清空已完成", self)
        self._clearBtn.setObjectName("taskClearBtn")
        self._clearBtn.clicked.connect(self.clearFinished)

        header.addWidget(self._headerTitle)
        header.addWidget(self._summaryLabel, 1)
        header.addWidget(self._filterCombo)
        header.addWidget(self._clearBtn)
        root.addLayout(header)

        self._scroll = QScrollArea(self)
        self._scroll.setObjectName("taskCenterScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.viewport().setObjectName("taskCenterViewport")
        self._listContainer = QWidget(self._scroll)
        self._listContainer.setObjectName("taskCenterList")
        self._listContainer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._listLayout = QVBoxLayout(self._listContainer)
        self._listLayout.setContentsMargins(0, 0, 0, 0)
        self._listLayout.setSpacing(6)
        self._emptyLabel = QLabel("暂无任务", self._listContainer)
        self._emptyLabel.setObjectName("taskCenterEmpty")
        self._emptyLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._listLayout.addWidget(self._emptyLabel)
        self._listLayout.addStretch(1)
        self._scroll.setWidget(self._listContainer)
        root.addWidget(self._scroll, 1)

        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def _onFilterChanged(self, _index: int):
        self._filterStatus = self._filterCombo.currentData()
        self._refreshVisibility()

    def _refreshVisibility(self):
        visible_count = 0
        for tid, entry in self._tasks.items():
            row = self._rows.get(tid)
            if row is None or not isQtValid(row):
                continue
            show = self._filterStatus is None or entry.status == self._filterStatus
            row.setVisible(show)
            if show:
                visible_count += 1
        self._emptyLabel.setVisible(visible_count == 0)
        self._summaryLabel.setText(f"进行中 {self.runningCount()} / 共 {len(self._tasks)}")

    def startTask(
        self,
        title: str,
        *,
        taskId: Optional[str] = None,
        status: TaskStatus = TaskStatus.RUNNING,
        progress: int = 0,
        message: str = "",
        cancellable: bool = True,
        retryable: Optional[bool] = None,
        cancelHandler: Optional[Callable[[], None]] = None,
        retryHandler: Optional[Callable[[TaskEntry], None]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TaskEntry:
        tid = str(taskId).strip() if taskId else f"task-{uuid.uuid4().hex[:8]}"
        if tid in self._tasks:
            raise ValueError(f"任务 ID {tid!r} 已存在。")

        entry = TaskEntry(
            taskId=tid,
            title=str(title),
            status=status,
            progress=int(progress),
            message=str(message),
            cancellable=bool(cancellable),
            retryable=(retryHandler is not None) if retryable is None else bool(retryable),
            metadata=deepcopy(metadata) if metadata else {},
            cancelHandler=cancelHandler,
            retryHandler=retryHandler,
        )
        self._tasks[tid] = entry
        row = _TaskRow(entry, self)
        self._rows[tid] = row
        # Insert newest on top (before stretch)
        self._listLayout.insertWidget(0, row)
        self._refreshVisibility()
        self.taskAdded.emit(tid)
        return entry

    def updateTask(
        self,
        taskId: str,
        *,
        progress: Optional[int] = None,
        message: Optional[str] = None,
        status: Optional[TaskStatus] = None,
        error: Optional[str] = None,
    ) -> bool:
        entry = self._tasks.get(str(taskId))
        if entry is None:
            return False
        if progress is not None:
            entry.progress = int(progress)
        if message is not None:
            entry.message = str(message)
        if status is not None:
            entry.status = status
        if error is not None:
            entry.error = str(error)
        entry.updatedAt = utcIsoNow()
        row = self._rows.get(entry.taskId)
        if row is not None and isQtValid(row):
            row.sync(entry)
        self._refreshVisibility()
        self.taskUpdated.emit(entry.taskId)
        if entry.status in (TaskStatus.SUCCEEDED, TaskStatus.FAILED, TaskStatus.CANCELLED):
            self.taskCompleted.emit(entry.taskId, entry.status.value)
        return True

    def completeTask(self, taskId: str, message: str = "已完成") -> bool:
        return self.updateTask(
            taskId,
            status=TaskStatus.SUCCEEDED,
            progress=100,
            message=message,
            error="",
        )

    def failTask(
        self,
        taskId: str,
        error: str = "执行失败",
        *,
        retryable: Optional[bool] = None,
    ) -> bool:
        entry = self._tasks.get(str(taskId))
        if entry is None:
            return False
        if retryable is not None:
            entry.retryable = bool(retryable)
        return self.updateTask(taskId, status=TaskStatus.FAILED, error=error)

    def cancelTask(self, taskId: str) -> bool:
        entry = self._tasks.get(str(taskId))
        if entry is None or not entry.cancellable:
            return False
        if entry.status not in (TaskStatus.PENDING, TaskStatus.RUNNING):
            return False
        entry.token.cancel()
        if entry.cancelHandler is not None:
            try:
                entry.cancelHandler()
            except Exception:
                pass
        self.updateTask(entry.taskId, status=TaskStatus.CANCELLED, message="已取消")
        self.taskCancelRequested.emit(entry.taskId)
        return True

    def retryTask(self, taskId: str) -> bool:
        entry = self._tasks.get(str(taskId))
        if entry is None or not entry.retryable:
            return False
        if entry.status not in (TaskStatus.FAILED, TaskStatus.CANCELLED):
            return False
        entry.token.reset()
        entry.attempt += 1
        entry.error = ""
        entry.progress = 0
        entry.message = "正在重试..."
        entry.status = TaskStatus.RUNNING
        entry.updatedAt = utcIsoNow()
        row = self._rows.get(entry.taskId)
        if row is not None and isQtValid(row):
            row.sync(entry)
        self._refreshVisibility()
        if entry.retryHandler is not None:
            entry.retryHandler(entry)
        self.taskRetryRequested.emit(entry.taskId)
        self.taskUpdated.emit(entry.taskId)
        return True

    def clearFinished(self) -> int:
        finished_ids = [
            tid
            for tid, e in self._tasks.items()
            if e.status in (TaskStatus.SUCCEEDED, TaskStatus.FAILED, TaskStatus.CANCELLED)
        ]
        for tid in finished_ids:
            self._tasks.pop(tid, None)
            row = self._rows.pop(tid, None)
            if row is not None and isQtValid(row):
                self._listLayout.removeWidget(row)
                row.hide()
                row.setParent(None)
                row.deleteLater()
        self._refreshVisibility()
        return len(finished_ids)

    def task(self, taskId: str) -> Optional[TaskEntry]:
        return self._tasks.get(str(taskId))

    def tasks(self, status: Optional[TaskStatus] = None) -> List[TaskEntry]:
        if status is None:
            return list(self._tasks.values())
        return [e for e in self._tasks.values() if e.status == status]

    def runningCount(self) -> int:
        return sum(
            1 for e in self._tasks.values() if e.status in (TaskStatus.PENDING, TaskStatus.RUNNING)
        )

    def _applyDesignTokens(self):
        if not isQtValid(self):
            return
        t = themeTokensDict(self)
        self.setStyleSheet(
            f"""
            QWidget#taskCenter,
            QScrollArea#taskCenterScroll,
            QWidget#taskCenterViewport,
            QWidget#taskCenterList {{
                background: {t['bgBase']};
                color: {t['text']};
                border: none;
            }}
            QLabel#taskCenterTitle {{
                color: {t['text']};
                font-weight: 600;
                font-size: 13px;
                background: transparent;
            }}
            QLabel#taskCenterSummary, QLabel#taskCenterEmpty, QLabel#taskRowMessage {{
                color: {t['textSec']};
                font-size: 12px;
                background: transparent;
            }}
            QFrame#taskCenterRow {{
                background: {t['bgSurface']};
                border: 1px solid {t['border']};
                border-radius: 6px;
            }}
            QLabel#taskRowTitle {{
                color: {t['text']};
                font-weight: 600;
                font-size: 12px;
                background: transparent;
            }}
            QLabel#taskRowStatus {{
                color: {t['accent']};
                font-size: 11px;
                padding: 1px 6px;
                border-radius: 4px;
                background: {t['bgAlt']};
            }}
            QComboBox {{
                background: {t['bgSurface']};
                color: {t['text']};
                border: 1px solid {t['border']};
                border-radius: 4px;
                padding: 2px 8px;
            }}
            QComboBox QAbstractItemView {{
                background: {t['bgSurface']};
                color: {t['text']};
                border: 1px solid {t['border']};
                selection-background-color: {t['bgHover']};
            }}
            QProgressBar#taskRowProgress {{
                background: {t['bgAlt']};
                color: {t['text']};
                border: 1px solid {t['border']};
                border-radius: 4px;
                text-align: center;
                font-size: 10px;
            }}
            QProgressBar#taskRowProgress::chunk {{
                background: {t['accent']};
                border-radius: 3px;
            }}
            QPushButton#taskCancelBtn, QPushButton#taskRetryBtn, QPushButton#taskClearBtn {{
                background: {t['bgAlt']};
                color: {t['text']};
                border: 1px solid {t['border']};
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 12px;
            }}
            QPushButton#taskCancelBtn:hover, QPushButton#taskRetryBtn:hover, QPushButton#taskClearBtn:hover {{
                background: {t['bgHover']};
            }}
            {build_scrollbar_qss(self, scope='QScrollArea#taskCenterScroll')}
            """
        )
