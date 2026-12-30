# coding:utf-8
"""M14.4 D LogConsole: structured log viewer with level/keyword filtering and truncation marker."""
from dataclasses import dataclass
from enum import IntEnum
from typing import List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import designTokens
from ...common.theme_qss_adapter import build_scrollbar_qss
from ._utils import isQtValid, themeTokensDict, utcIsoNow


class LogLevel(IntEnum):
    """Log severity levels ordered numerically for threshold filtering."""

    DEBUG = 10
    INFO = 20
    WARNING = 30
    ERROR = 40
    CRITICAL = 50


@dataclass(frozen=True)
class LogEntry:
    """Immutable log entry stored inside LogConsole."""

    seq: int
    timestamp: str
    level: LogLevel
    source: str
    message: str

    def formatLine(self) -> str:
        src = f"[{self.source}] " if self.source else ""
        return f"{self.timestamp} [{self.level.name}] {src}{self.message}"


class LogConsole(QWidget):
    """Read-only diagnostic log console with explicit truncation indicator."""

    logAppended = Signal(object)  # LogEntry
    logsTruncated = Signal(int)  # cumulative truncated count
    logsCleared = Signal()

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        maxEntries: int = 500,
    ):
        super().__init__(parent)
        self.setObjectName("logConsole")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self._maxEntries = max(1, int(maxEntries))
        self._entries: List[LogEntry] = []
        self._seqCounter = 0
        self._truncatedCount = 0
        self._minLevel: LogLevel = LogLevel.DEBUG
        self._searchText: str = ""
        self._autoScroll: bool = True

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)

        self._levelCombo = QComboBox(self)
        for lvl in LogLevel:
            self._levelCombo.addItem(lvl.name, lvl)
        self._levelCombo.setCurrentIndex(0)
        self._levelCombo.currentIndexChanged.connect(self._onLevelChanged)

        self._searchEdit = QLineEdit(self)
        self._searchEdit.setPlaceholderText("筛选日志关键词...")
        self._searchEdit.setClearButtonEnabled(True)
        self._searchEdit.textChanged.connect(self.setSearchText)

        self._autoScrollCheck = QCheckBox("自动滚动", self)
        self._autoScrollCheck.setChecked(True)
        self._autoScrollCheck.toggled.connect(self.setAutoScroll)

        self._copyBtn = QPushButton("复制", self)
        self._copyBtn.clicked.connect(self._copyToClipboard)

        self._clearBtn = QPushButton("清空", self)
        self._clearBtn.clicked.connect(self.clear)

        toolbar.addWidget(self._levelCombo)
        toolbar.addWidget(self._searchEdit, 1)
        toolbar.addWidget(self._autoScrollCheck)
        toolbar.addWidget(self._copyBtn)
        toolbar.addWidget(self._clearBtn)
        root.addLayout(toolbar)

        self._truncationBanner = QLabel("", self)
        self._truncationBanner.setObjectName("logTruncationBanner")
        self._truncationBanner.setVisible(False)
        root.addWidget(self._truncationBanner)

        self._view = QPlainTextEdit(self)
        self._view.setObjectName("logConsoleView")
        self._view.setReadOnly(True)
        mono = QFont("Consolas")
        mono.setStyleHint(QFont.StyleHint.Monospace)
        mono.setPointSize(9)
        self._view.setFont(mono)
        root.addWidget(self._view, 1)

        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def _onLevelChanged(self, _index: int):
        lvl = self._levelCombo.currentData()
        if isinstance(lvl, LogLevel):
            self._minLevel = lvl
            self._rebuildView()

    def _matches(self, entry: LogEntry) -> bool:
        if entry.level < self._minLevel:
            return False
        if self._searchText:
            needle = self._searchText.lower()
            hay = f"{entry.source} {entry.message} {entry.level.name}".lower()
            if needle not in hay:
                return False
        return True

    def _updateTruncationBanner(self):
        if self._truncatedCount > 0:
            self._truncationBanner.setText(
                f"已截断 {self._truncatedCount} 条历史日志（保留最近 {self._maxEntries} 条）"
            )
            self._truncationBanner.setVisible(True)
        else:
            self._truncationBanner.setText("")
            self._truncationBanner.setVisible(False)

    def _rebuildView(self):
        lines = [e.formatLine() for e in self._entries if self._matches(e)]
        self._view.setPlainText("\n".join(lines))
        if self._autoScroll:
            bar = self._view.verticalScrollBar()
            bar.setValue(bar.maximum())

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def append(
        self,
        message: str,
        level: LogLevel = LogLevel.INFO,
        *,
        source: str = "",
        timestamp: Optional[str] = None,
    ) -> LogEntry:
        self._seqCounter += 1
        entry = LogEntry(
            seq=self._seqCounter,
            timestamp=timestamp if timestamp is not None else utcIsoNow(),
            level=level,
            source=str(source),
            message=str(message),
        )
        self._entries.append(entry)

        truncated_now = False
        if len(self._entries) > self._maxEntries:
            drop = len(self._entries) - self._maxEntries
            self._entries = self._entries[drop:]
            self._truncatedCount += drop
            truncated_now = True
            self._updateTruncationBanner()
            self._rebuildView()
        elif self._matches(entry):
            self._view.appendPlainText(entry.formatLine())
            if self._autoScroll:
                bar = self._view.verticalScrollBar()
                bar.setValue(bar.maximum())

        if truncated_now:
            self.logsTruncated.emit(self._truncatedCount)
        self.logAppended.emit(entry)
        return entry

    def debug(self, message: str, *, source: str = "") -> LogEntry:
        return self.append(message, LogLevel.DEBUG, source=source)

    def info(self, message: str, *, source: str = "") -> LogEntry:
        return self.append(message, LogLevel.INFO, source=source)

    def warning(self, message: str, *, source: str = "") -> LogEntry:
        return self.append(message, LogLevel.WARNING, source=source)

    def error(self, message: str, *, source: str = "") -> LogEntry:
        return self.append(message, LogLevel.ERROR, source=source)

    def critical(self, message: str, *, source: str = "") -> LogEntry:
        return self.append(message, LogLevel.CRITICAL, source=source)

    def maxEntries(self) -> int:
        return self._maxEntries

    def setMaxEntries(self, maxEntries: int):
        self._maxEntries = max(1, int(maxEntries))
        if len(self._entries) > self._maxEntries:
            drop = len(self._entries) - self._maxEntries
            self._entries = self._entries[drop:]
            self._truncatedCount += drop
            self._updateTruncationBanner()
            self._rebuildView()
            self.logsTruncated.emit(self._truncatedCount)
        elif self._truncatedCount > 0:
            self._updateTruncationBanner()

    def minLevel(self) -> LogLevel:
        return self._minLevel

    def setMinLevel(self, level: LogLevel):
        self._minLevel = level
        for idx in range(self._levelCombo.count()):
            if self._levelCombo.itemData(idx) == level:
                self._levelCombo.blockSignals(True)
                self._levelCombo.setCurrentIndex(idx)
                self._levelCombo.blockSignals(False)
                break
        self._rebuildView()

    def searchText(self) -> str:
        return self._searchText

    def setSearchText(self, text: str):
        self._searchText = str(text or "")
        if self._searchEdit.text() != self._searchText:
            self._searchEdit.blockSignals(True)
            self._searchEdit.setText(self._searchText)
            self._searchEdit.blockSignals(False)
        self._rebuildView()

    def autoScroll(self) -> bool:
        return self._autoScroll

    def setAutoScroll(self, enabled: bool):
        self._autoScroll = bool(enabled)
        if self._autoScrollCheck.isChecked() != self._autoScroll:
            self._autoScrollCheck.blockSignals(True)
            self._autoScrollCheck.setChecked(self._autoScroll)
            self._autoScrollCheck.blockSignals(False)

    def entries(self, *, filtered: bool = False) -> List[LogEntry]:
        if not filtered:
            return list(self._entries)
        return [e for e in self._entries if self._matches(e)]

    def truncatedCount(self) -> int:
        return self._truncatedCount

    def isTruncated(self) -> bool:
        return self._truncatedCount > 0

    def truncationBannerText(self) -> str:
        return self._truncationBanner.text()

    def exportText(self, *, filtered: bool = False) -> str:
        parts: List[str] = []
        if self._truncatedCount > 0:
            parts.append(f"# {self.truncationBannerText()}")
        parts.extend(e.formatLine() for e in self.entries(filtered=filtered))
        return "\n".join(parts)

    def _copyToClipboard(self):
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(self.exportText(filtered=True))

    def clear(self):
        self._entries.clear()
        self._truncatedCount = 0
        self._updateTruncationBanner()
        self._view.clear()
        self.logsCleared.emit()

    def _applyDesignTokens(self):
        if not isQtValid(self):
            return
        t = themeTokensDict(self)
        self.setStyleSheet(
            f"""
            QWidget#logConsole {{
                background: {t['bgBase']};
                color: {t['text']};
            }}
            QLabel#logTruncationBanner {{
                background: {t['warningBg']};
                color: {t['warning']};
                border: 1px solid {t['warning']};
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 12px;
                font-weight: 600;
            }}
            QComboBox, QLineEdit {{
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
            QCheckBox {{
                color: {t['text']};
                background: transparent;
            }}
            QPushButton {{
                background: {t['bgAlt']};
                color: {t['text']};
                border: 1px solid {t['border']};
                border-radius: 4px;
                padding: 2px 8px;
            }}
            QPushButton:hover {{
                background: {t['bgHover']};
            }}
            QPlainTextEdit#logConsoleView {{
                background: {t['bgSurface']};
                color: {t['text']};
                border: 1px solid {t['border']};
                border-radius: 4px;
            }}
            {build_scrollbar_qss(self, scope='QPlainTextEdit#logConsoleView')}
            """
        )
