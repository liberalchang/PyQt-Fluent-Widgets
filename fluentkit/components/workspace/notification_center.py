# coding:utf-8
"""M14.4 D NotificationCenter: deduplicated notifications with unread tracking and actions."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional
import uuid

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import designTokens
from ...common.theme_qss_adapter import build_scrollbar_qss
from ._utils import isQtValid, themeTokensDict, utcIsoNow


class NotificationLevel(Enum):
    """Severity level for NotificationCenter entries."""

    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


_LEVEL_LABELS: Dict[NotificationLevel, str] = {
    NotificationLevel.INFO: "信息",
    NotificationLevel.SUCCESS: "成功",
    NotificationLevel.WARNING: "警告",
    NotificationLevel.ERROR: "错误",
}


@dataclass
class NotificationItem:
    """Single notification entry (with duplicate count aggregation)."""

    notificationId: str
    title: str
    message: str
    level: NotificationLevel = NotificationLevel.INFO
    dedupKey: str = ""
    count: int = 1
    read: bool = False
    source: str = ""
    actionText: str = ""
    actionCallback: Optional[Callable[[], None]] = None
    createdAt: str = field(default_factory=utcIsoNow)
    updatedAt: str = field(default_factory=utcIsoNow)


class _NotificationRow(QFrame):
    """Row widget rendering a NotificationItem."""

    def __init__(self, item: NotificationItem, center: "NotificationCenter"):
        super().__init__(center)
        self.setObjectName("notificationRow")
        self.notificationId = item.notificationId

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(6)
        self._levelLabel = QLabel("", self)
        self._levelLabel.setObjectName("notificationLevel")
        self._titleLabel = QLabel("", self)
        self._titleLabel.setObjectName("notificationTitle")
        self._countLabel = QLabel("", self)
        self._countLabel.setObjectName("notificationCount")

        self._readBtn = QPushButton("已读", self)
        self._readBtn.setObjectName("notificationReadBtn")
        self._readBtn.clicked.connect(lambda: center.markRead(self.notificationId))

        self._dismissBtn = QPushButton("×", self)
        self._dismissBtn.setObjectName("notificationDismissBtn")
        self._dismissBtn.setFixedWidth(24)
        self._dismissBtn.clicked.connect(lambda: center.dismiss(self.notificationId))

        top.addWidget(self._levelLabel, 0)
        top.addWidget(self._titleLabel, 1)
        top.addWidget(self._countLabel, 0)
        top.addWidget(self._readBtn, 0)
        top.addWidget(self._dismissBtn, 0)

        self._msgLabel = QLabel("", self)
        self._msgLabel.setObjectName("notificationMessage")
        self._msgLabel.setWordWrap(True)

        bottom = QHBoxLayout()
        self._timeLabel = QLabel("", self)
        self._timeLabel.setObjectName("notificationTime")
        self._actionBtn = QPushButton("", self)
        self._actionBtn.setObjectName("notificationActionBtn")
        self._actionBtn.clicked.connect(lambda: center._invokeAction(self.notificationId))
        bottom.addWidget(self._timeLabel, 1)
        bottom.addWidget(self._actionBtn, 0)

        layout.addLayout(top)
        layout.addWidget(self._msgLabel)
        layout.addLayout(bottom)

        self.sync(item)

    def sync(self, item: NotificationItem):
        self._levelLabel.setText(_LEVEL_LABELS.get(item.level, item.level.value))
        self._levelLabel.setProperty("notifLevel", item.level.value)
        prefix = "" if item.read else "● "
        self._titleLabel.setText(f"{prefix}{item.title}")
        self._countLabel.setText(f"×{item.count}")
        self._countLabel.setVisible(item.count > 1)
        self._msgLabel.setText(item.message)
        self._msgLabel.setVisible(bool(item.message))
        src = f"{item.source} · " if item.source else ""
        self._timeLabel.setText(f"{src}{item.updatedAt}")
        self._readBtn.setVisible(not item.read)
        has_action = bool(item.actionText and item.actionCallback is not None)
        self._actionBtn.setText(item.actionText)
        self._actionBtn.setVisible(has_action)


class NotificationCenter(QWidget):
    """Notification center supporting dedup aggregation, unread counts, and filtering."""

    notificationAdded = Signal(str)
    notificationDeduplicated = Signal(str, int)  # (notificationId, count)
    unreadCountChanged = Signal(int)
    notificationRead = Signal(str)
    notificationsCleared = Signal()

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        title: str = "通知中心",
        maxItems: int = 200,
    ):
        super().__init__(parent)
        self.setObjectName("notificationCenter")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._maxItems = max(1, int(maxItems))
        self._items: List[NotificationItem] = []  # newest first
        self._byId: Dict[str, NotificationItem] = {}
        self._byDedup: Dict[str, NotificationItem] = {}
        self._rows: Dict[str, _NotificationRow] = {}
        self._filterLevel: Optional[NotificationLevel] = None
        self._lastUnread = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(6)
        self._headerTitle = QLabel(title, self)
        self._headerTitle.setObjectName("notificationCenterTitle")
        self._unreadLabel = QLabel("未读 0", self)
        self._unreadLabel.setObjectName("notificationUnreadLabel")

        self._filterCombo = QComboBox(self)
        self._filterCombo.addItem("全部", None)
        for lvl in NotificationLevel:
            self._filterCombo.addItem(_LEVEL_LABELS[lvl], lvl)
        self._filterCombo.currentIndexChanged.connect(self._onFilterChanged)

        self._markAllBtn = QPushButton("全部已读", self)
        self._markAllBtn.clicked.connect(self.markAllRead)
        self._clearBtn = QPushButton("清空", self)
        self._clearBtn.clicked.connect(self.clear)

        header.addWidget(self._headerTitle)
        header.addWidget(self._unreadLabel, 1)
        header.addWidget(self._filterCombo)
        header.addWidget(self._markAllBtn)
        header.addWidget(self._clearBtn)
        root.addLayout(header)

        self._scroll = QScrollArea(self)
        self._scroll.setObjectName("notificationCenterScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.viewport().setObjectName("notificationCenterViewport")
        self._listContainer = QWidget(self._scroll)
        self._listContainer.setObjectName("notificationCenterList")
        self._listContainer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._listLayout = QVBoxLayout(self._listContainer)
        self._listLayout.setContentsMargins(0, 0, 0, 0)
        self._listLayout.setSpacing(6)
        self._emptyLabel = QLabel("暂无通知", self._listContainer)
        self._emptyLabel.setObjectName("notificationEmpty")
        self._emptyLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._listLayout.addWidget(self._emptyLabel)
        self._listLayout.addStretch(1)
        self._scroll.setWidget(self._listContainer)
        root.addWidget(self._scroll, 1)

        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def _onFilterChanged(self, _index: int):
        self._filterLevel = self._filterCombo.currentData()
        self._refreshUi()

    def _refreshUi(self):
        visible_count = 0
        for item in self._items:
            row = self._rows.get(item.notificationId)
            if row is None or not isQtValid(row):
                continue
            show = self._filterLevel is None or item.level == self._filterLevel
            row.setVisible(show)
            if show:
                visible_count += 1
        self._emptyLabel.setVisible(visible_count == 0)

        unread = self.unreadCount()
        self._unreadLabel.setText(f"未读 {unread}")
        if unread != self._lastUnread:
            self._lastUnread = unread
            self.unreadCountChanged.emit(unread)

    def _invokeAction(self, notificationId: str):
        item = self._byId.get(notificationId)
        if item is not None and item.actionCallback is not None:
            item.actionCallback()
            self.markRead(notificationId)

    def notify(
        self,
        title: str,
        message: str = "",
        level: NotificationLevel = NotificationLevel.INFO,
        *,
        dedupKey: Optional[str] = None,
        source: str = "",
        actionText: str = "",
        actionCallback: Optional[Callable[[], None]] = None,
    ) -> NotificationItem:
        key = (
            str(dedupKey)
            if dedupKey is not None
            else f"{level.value}:{title}:{message}"
        )
        now = utcIsoNow()

        existing = self._byDedup.get(key)
        if existing is not None:
            existing.count += 1
            existing.updatedAt = now
            existing.message = str(message)
            existing.read = False
            if actionText and actionCallback is not None:
                existing.actionText = str(actionText)
                existing.actionCallback = actionCallback
            # Move to top of list
            if existing in self._items:
                self._items.remove(existing)
            self._items.insert(0, existing)
            row = self._rows.get(existing.notificationId)
            if row is not None and isQtValid(row):
                row.sync(existing)
                self._listLayout.removeWidget(row)
                self._listLayout.insertWidget(0, row)
            self._refreshUi()
            self.notificationDeduplicated.emit(existing.notificationId, existing.count)
            return existing

        nid = f"notif-{uuid.uuid4().hex[:8]}"
        item = NotificationItem(
            notificationId=nid,
            title=str(title),
            message=str(message),
            level=level,
            dedupKey=key,
            count=1,
            read=False,
            source=str(source),
            actionText=str(actionText),
            actionCallback=actionCallback,
            createdAt=now,
            updatedAt=now,
        )
        self._items.insert(0, item)
        self._byId[nid] = item
        self._byDedup[key] = item

        row = _NotificationRow(item, self)
        self._rows[nid] = row
        self._listLayout.insertWidget(0, row)

        # Enforce cap by dropping oldest entries
        while len(self._items) > self._maxItems:
            dropped = self._items.pop()
            self._byId.pop(dropped.notificationId, None)
            self._byDedup.pop(dropped.dedupKey, None)
            old_row = self._rows.pop(dropped.notificationId, None)
            if old_row is not None and isQtValid(old_row):
                self._listLayout.removeWidget(old_row)
                old_row.hide()
                old_row.setParent(None)
                old_row.deleteLater()

        self._refreshUi()
        self.notificationAdded.emit(nid)
        return item

    def markRead(self, notificationId: str) -> bool:
        item = self._byId.get(str(notificationId))
        if item is None or item.read:
            return False
        item.read = True
        row = self._rows.get(item.notificationId)
        if row is not None and isQtValid(row):
            row.sync(item)
        self._refreshUi()
        self.notificationRead.emit(item.notificationId)
        return True

    def markAllRead(self) -> int:
        changed = 0
        for item in self._items:
            if not item.read:
                item.read = True
                row = self._rows.get(item.notificationId)
                if row is not None and isQtValid(row):
                    row.sync(item)
                changed += 1
        if changed:
            self._refreshUi()
        return changed

    def dismiss(self, notificationId: str) -> bool:
        nid = str(notificationId)
        item = self._byId.pop(nid, None)
        if item is None:
            return False
        self._byDedup.pop(item.dedupKey, None)
        if item in self._items:
            self._items.remove(item)
        row = self._rows.pop(nid, None)
        if row is not None and isQtValid(row):
            self._listLayout.removeWidget(row)
            row.hide()
            row.setParent(None)
            row.deleteLater()
        self._refreshUi()
        return True

    def clear(self):
        for row in self._rows.values():
            if isQtValid(row):
                self._listLayout.removeWidget(row)
                row.hide()
                row.setParent(None)
                row.deleteLater()
        self._rows.clear()
        self._items.clear()
        self._byId.clear()
        self._byDedup.clear()
        self._refreshUi()
        self.notificationsCleared.emit()

    def notifications(
        self,
        *,
        level: Optional[NotificationLevel] = None,
        unreadOnly: bool = False,
    ) -> List[NotificationItem]:
        out: List[NotificationItem] = []
        for item in self._items:
            if level is not None and item.level != level:
                continue
            if unreadOnly and item.read:
                continue
            out.append(item)
        return out

    def unreadCount(self) -> int:
        return sum(1 for item in self._items if not item.read)

    def count(self) -> int:
        return len(self._items)

    def _applyDesignTokens(self):
        if not isQtValid(self):
            return
        t = themeTokensDict(self)
        self.setStyleSheet(
            f"""
            QWidget#notificationCenter,
            QScrollArea#notificationCenterScroll,
            QWidget#notificationCenterViewport,
            QWidget#notificationCenterList {{
                background: {t['bgBase']};
                color: {t['text']};
                border: none;
            }}
            QLabel#notificationCenterTitle {{
                color: {t['text']};
                font-weight: 600;
                font-size: 13px;
                background: transparent;
            }}
            QLabel#notificationUnreadLabel, QLabel#notificationEmpty,
            QLabel#notificationMessage, QLabel#notificationTime {{
                color: {t['textSec']};
                font-size: 12px;
                background: transparent;
            }}
            QFrame#notificationRow {{
                background: {t['bgSurface']};
                border: 1px solid {t['border']};
                border-radius: 6px;
            }}
            QLabel#notificationTitle {{
                color: {t['text']};
                font-weight: 600;
                font-size: 12px;
                background: transparent;
            }}
            QLabel#notificationCount {{
                background: {t['accent']};
                color: {t['textOnAccent']};
                border-radius: 8px;
                padding: 1px 6px;
                font-size: 11px;
                font-weight: 600;
            }}
            QLabel#notificationLevel {{
                background: {t['bgAlt']};
                color: {t['accent']};
                border-radius: 4px;
                padding: 1px 6px;
                font-size: 11px;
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
            QPushButton {{
                background: {t['bgAlt']};
                color: {t['text']};
                border: 1px solid {t['border']};
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background: {t['bgHover']};
            }}
            {build_scrollbar_qss(self, scope='QScrollArea#notificationCenterScroll')}
            """
        )
