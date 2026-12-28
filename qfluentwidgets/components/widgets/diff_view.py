# coding:utf-8
"""Fluent DiffView supporting unified and split modes, hunk folding, and stats."""
from dataclasses import dataclass, field
from enum import Enum
import html
import re
from typing import Dict, List, Optional, Sequence, Tuple

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.icon import FluentIcon
from ...common.style_sheet import isDarkTheme
from ...common.theme_qss_adapter import build_scrollbar_qss
from ._m3_utils import isQtValid
from .button import TransparentToolButton
from .label import CaptionLabel, StrongBodyLabel
from .tool_tip import ToolTipFilter, ToolTipPosition


_HUNK_HEADER_RE = re.compile(
    r"^@@\s+-(\d+)(?:,(\d+))?\s+\+(\d+)(?:,(\d+))?\s+@@(.*)$"
)


class DiffLineType(Enum):
    """Line kind inside a diff hunk."""

    CONTEXT = "context"
    ADD = "add"
    DELETE = "delete"


class DiffViewMode(Enum):
    """Display mode for DiffView."""

    UNIFIED = "unified"
    SPLIT = "split"


@dataclass
class DiffLine:
    """Single line inside a diff hunk."""

    kind: DiffLineType
    content: str
    old_line: Optional[int] = None
    new_line: Optional[int] = None


@dataclass
class DiffHunk:
    """A single hunk parsed from a unified diff."""

    old_start: int
    old_count: int
    new_start: int
    new_count: int
    header: str = ""
    lines: List[DiffLine] = field(default_factory=list)

    @property
    def added_count(self) -> int:
        return sum(1 for ln in self.lines if ln.kind == DiffLineType.ADD)

    @property
    def deleted_count(self) -> int:
        return sum(1 for ln in self.lines if ln.kind == DiffLineType.DELETE)

    def displayHeader(self) -> str:
        suffix = f" {self.header.strip()}" if self.header.strip() else ""
        return f"@@ -{self.old_start},{self.old_count} +{self.new_start},{self.new_count} @@{suffix}"


@dataclass
class DiffFile:
    """A file diff containing metadata and hunks."""

    old_path: str = ""
    new_path: str = ""
    hunks: List[DiffHunk] = field(default_factory=list)
    is_binary: bool = False

    @property
    def display_path(self) -> str:
        new_p = self.new_path.strip()
        old_p = self.old_path.strip()
        if new_p and new_p != "/dev/null":
            return new_p[2:] if new_p.startswith("b/") else new_p
        if old_p and old_p != "/dev/null":
            return old_p[2:] if old_p.startswith("a/") else old_p
        return "untitled"

    @property
    def added_count(self) -> int:
        return sum(h.added_count for h in self.hunks)

    @property
    def deleted_count(self) -> int:
        return sum(h.deleted_count for h in self.hunks)


def parseUnifiedDiff(diff_text: str) -> List[DiffFile]:
    """Parse unified diff text into structured DiffFile objects."""
    if not diff_text:
        return []

    raw_lines = diff_text.splitlines()
    files: List[DiffFile] = []
    cur_file: Optional[DiffFile] = None
    cur_hunk: Optional[DiffHunk] = None
    old_ln = 0
    new_ln = 0
    old_remaining = 0
    new_remaining = 0

    def _ensure_file() -> DiffFile:
        nonlocal cur_file
        if cur_file is None:
            cur_file = DiffFile()
            files.append(cur_file)
        return cur_file

    i = 0
    n = len(raw_lines)
    while i < n:
        line = raw_lines[i]
        i += 1
        if line.startswith("diff --git "):
            parts = line.split()
            cur_file = DiffFile(
                old_path=parts[2] if len(parts) >= 3 else "",
                new_path=parts[3] if len(parts) >= 4 else "",
            )
            files.append(cur_file)
            cur_hunk = None
            old_remaining = 0
            new_remaining = 0
            continue

        hunk_done = cur_hunk is None or (old_remaining <= 0 and new_remaining <= 0)

        if line.startswith("Binary files ") and hunk_done:
            f = _ensure_file()
            f.is_binary = True
            cur_hunk = None
            continue

        if line.startswith("--- ") and hunk_done:
            has_plus_header = i < n and raw_lines[i].startswith("+++ ")
            if cur_hunk is None or has_plus_header:
                if cur_file is None or cur_file.hunks or cur_file.is_binary:
                    cur_file = DiffFile()
                    files.append(cur_file)
                cur_file.old_path = line[4:].split("\t", 1)[0].strip()
                cur_hunk = None
                old_remaining = 0
                new_remaining = 0
                continue

        if line.startswith("+++ ") and cur_hunk is None:
            f = _ensure_file()
            f.new_path = line[4:].split("\t", 1)[0].strip()
            continue

        m = _HUNK_HEADER_RE.match(line)
        if m:
            f = _ensure_file()
            old_start = int(m.group(1))
            old_count = int(m.group(2)) if m.group(2) is not None else 1
            new_start = int(m.group(3))
            new_count = int(m.group(4)) if m.group(4) is not None else 1
            cur_hunk = DiffHunk(
                old_start=old_start,
                old_count=old_count,
                new_start=new_start,
                new_count=new_count,
                header=m.group(5) or "",
            )
            f.hunks.append(cur_hunk)
            old_ln = old_start
            new_ln = new_start
            old_remaining = old_count
            new_remaining = new_count
            continue

        if cur_hunk is None:
            # Skip index / mode / rename header lines outside hunks
            continue

        if line.startswith("\\ No newline at end of file"):
            continue

        if line.startswith("+"):
            cur_hunk.lines.append(
                DiffLine(DiffLineType.ADD, line[1:], old_line=None, new_line=new_ln)
            )
            new_ln += 1
            new_remaining = max(0, new_remaining - 1)
        elif line.startswith("-"):
            cur_hunk.lines.append(
                DiffLine(DiffLineType.DELETE, line[1:], old_line=old_ln, new_line=None)
            )
            old_ln += 1
            old_remaining = max(0, old_remaining - 1)
        elif line.startswith(" "):
            cur_hunk.lines.append(
                DiffLine(DiffLineType.CONTEXT, line[1:], old_line=old_ln, new_line=new_ln)
            )
            old_ln += 1
            new_ln += 1
            old_remaining = max(0, old_remaining - 1)
            new_remaining = max(0, new_remaining - 1)
        elif line == "":
            # Tolerate trailing blank line inside unprefixed diff text
            continue
        else:
            cur_hunk.lines.append(
                DiffLine(DiffLineType.CONTEXT, line, old_line=old_ln, new_line=new_ln)
            )
            old_ln += 1
            new_ln += 1
            old_remaining = max(0, old_remaining - 1)
            new_remaining = max(0, new_remaining - 1)

    return files


def _buildSplitRows(lines: Sequence[DiffLine]) -> List[Tuple[Optional[DiffLine], Optional[DiffLine]]]:
    """Pair adjacent deletions and additions for side-by-side display."""
    rows: List[Tuple[Optional[DiffLine], Optional[DiffLine]]] = []
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i]
        if ln.kind == DiffLineType.CONTEXT:
            rows.append((ln, ln))
            i += 1
            continue
        dels: List[DiffLine] = []
        adds: List[DiffLine] = []
        while i < n and lines[i].kind == DiffLineType.DELETE:
            dels.append(lines[i])
            i += 1
        while i < n and lines[i].kind == DiffLineType.ADD:
            adds.append(lines[i])
            i += 1
        if not dels and not adds:
            i += 1
            continue
        span = max(len(dels), len(adds))
        for j in range(span):
            left = dels[j] if j < len(dels) else None
            right = adds[j] if j < len(adds) else None
            rows.append((left, right))
    return rows


def _diffPalette(widget: QWidget) -> Dict[str, str]:
    dark = isDarkTheme()
    if dark:
        return {
            "add_bg": "#1d3525",
            "add_num_bg": "#172b1e",
            "add_fg": "#b7e4c7",
            "del_bg": "#3f1e22",
            "del_num_bg": "#33171b",
            "del_fg": "#f5b7be",
            "ctx_bg": "transparent",
            "num_fg": "#9aa0a6",
            "fg": colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=widget)),
            "border": colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=widget)),
            "empty_bg": "#252525",
            "hunk_bg": "#2d333b",
            "hunk_fg": "#8ab4f8",
        }
    return {
        "add_bg": "#e6ffec",
        "add_num_bg": "#ccffd8",
        "add_fg": "#116329",
        "del_bg": "#ffebe9",
        "del_num_bg": "#ffd7d5",
        "del_fg": "#a40e26",
        "ctx_bg": "transparent",
        "num_fg": "#6e7781",
        "fg": colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=widget)),
        "border": colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=widget)),
        "empty_bg": "#f6f8fa",
        "hunk_bg": "#eef4fc",
        "hunk_fg": "#0550ae",
    }


def _renderHunkHtml(hunk: DiffHunk, mode: DiffViewMode, palette: Dict[str, str]) -> str:
    rows_html: List[str] = []
    if mode == DiffViewMode.UNIFIED:
        for ln in hunk.lines:
            old_s = str(ln.old_line) if ln.old_line is not None else ""
            new_s = str(ln.new_line) if ln.new_line is not None else ""
            esc = html.escape(ln.content) if ln.content else "&nbsp;"
            if ln.kind == DiffLineType.ADD:
                bg, nbg, fg, sign = palette["add_bg"], palette["add_num_bg"], palette["add_fg"], "+"
            elif ln.kind == DiffLineType.DELETE:
                bg, nbg, fg, sign = palette["del_bg"], palette["del_num_bg"], palette["del_fg"], "-"
            else:
                bg, nbg, fg, sign = palette["ctx_bg"], palette["ctx_bg"], palette["fg"], " "
            rows_html.append(
                f"<tr>"
                f"<td style='background:{nbg};color:{palette['num_fg']};padding:1px 6px;text-align:right;width:36px;'>{old_s}</td>"
                f"<td style='background:{nbg};color:{palette['num_fg']};padding:1px 6px;text-align:right;width:36px;'>{new_s}</td>"
                f"<td style='background:{bg};color:{fg};padding:1px 4px;width:14px;'>{sign}</td>"
                f"<td style='background:{bg};color:{fg};padding:1px 8px;white-space:pre;'>{esc}</td>"
                f"</tr>"
            )
    else:
        for left, right in _buildSplitRows(hunk.lines):
            def _cell(ln: Optional[DiffLine], is_right: bool) -> str:
                if ln is None:
                    return (
                        f"<td style='background:{palette['empty_bg']};color:{palette['num_fg']};padding:1px 6px;width:32px;'></td>"
                        f"<td style='background:{palette['empty_bg']};color:{palette['fg']};padding:1px 8px;width:46%;'>&nbsp;</td>"
                    )
                num = ln.new_line if is_right else ln.old_line
                num_s = str(num) if num is not None else ""
                esc = html.escape(ln.content) if ln.content else "&nbsp;"
                if ln.kind == DiffLineType.ADD:
                    bg, nbg, fg, prefix = palette["add_bg"], palette["add_num_bg"], palette["add_fg"], "+ "
                elif ln.kind == DiffLineType.DELETE:
                    bg, nbg, fg, prefix = palette["del_bg"], palette["del_num_bg"], palette["del_fg"], "- "
                else:
                    bg, nbg, fg, prefix = palette["ctx_bg"], palette["ctx_bg"], palette["fg"], "  "
                return (
                    f"<td style='background:{nbg};color:{palette['num_fg']};padding:1px 6px;text-align:right;width:32px;'>{num_s}</td>"
                    f"<td style='background:{bg};color:{fg};padding:1px 8px;white-space:pre;width:46%;'>{prefix}{esc}</td>"
                )

            rows_html.append(f"<tr>{_cell(left, False)}{_cell(right, True)}</tr>")

    return (
        "<table cellspacing='0' cellpadding='0' width='100%' "
        "style='border-collapse:collapse;font-family:Cascadia Code,Consolas,Courier New,monospace;'>"
        + "".join(rows_html)
        + "</table>"
    )


class _HunkWidget(QFrame):
    """Collapsible hunk block inside DiffView."""

    toggled = Signal(bool)

    def __init__(self, hunk: DiffHunk, mode: DiffViewMode, owner: "DiffView", parent=None):
        super().__init__(parent)
        self._hunk = hunk
        self._mode = mode
        self._owner = owner
        self._expanded = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.headerButton = QPushButton(self)
        self.headerButton.setObjectName("diffHunkHeader")
        self.headerButton.setCursor(Qt.PointingHandCursor)
        self.headerButton.setFocusPolicy(Qt.StrongFocus)
        self.headerButton.setFlat(True)
        self.headerButton.setAccessibleName(f"差异块 {hunk.displayHeader()}")
        self.headerButton.clicked.connect(self.toggle)

        self.bodyView = QTextBrowser(self)
        self.bodyView.setObjectName("diffHunkBody")
        self.bodyView.setFrameShape(QFrame.NoFrame)
        self.bodyView.setOpenLinks(False)
        self.bodyView.setLineWrapMode(QTextBrowser.NoWrap)
        self.bodyView.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.bodyView.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.bodyView.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
        )

        layout.addWidget(self.headerButton)
        layout.addWidget(self.bodyView)
        self.refresh(mode)

    def isExpanded(self) -> bool:
        return self._expanded

    def setExpanded(self, expanded: bool):
        expanded = bool(expanded)
        if expanded == self._expanded:
            return
        self._expanded = expanded
        self.bodyView.setVisible(expanded)
        self._updateHeaderText()
        self.toggled.emit(expanded)

    def toggle(self):
        self.setExpanded(not self._expanded)

    def _updateHeaderText(self):
        arrow = "▾" if self._expanded else "▸"
        self.headerButton.setText(
            f"{arrow}  {self._hunk.displayHeader()}   (+{self._hunk.added_count} -{self._hunk.deleted_count})"
        )

    def refresh(self, mode: DiffViewMode):
        self._mode = mode
        palette = _diffPalette(self._owner)
        self._updateHeaderText()
        font_size = max(9, int(designMetric("inputFontSize", self._owner, 13)) - 3)
        mono = QFont()
        mono.setFamilies(["Cascadia Code", "Consolas", "Courier New"])
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSize(font_size)
        self.headerButton.setFont(mono)
        self.bodyView.setFont(mono)
        self.headerButton.setStyleSheet(
            f"QPushButton#diffHunkHeader {{"
            f" text-align: left; padding: 4px 10px;"
            f" background-color: {palette['hunk_bg']}; color: {palette['hunk_fg']};"
            f" border: none; border-top: 1px solid {palette['border']};"
            f" border-bottom: 1px solid {palette['border']};"
            f"}}"
            f"QPushButton#diffHunkHeader:focus {{"
            f" border: 1px solid {colorToQss(semanticColor(SemanticColor.FOCUS_RING, widget=self._owner))};"
            f"}}"
        )
        self.bodyView.setStyleSheet(
            "QTextBrowser#diffHunkBody { background: transparent; border: none; }\n"
            + build_scrollbar_qss(self._owner, scope="QTextBrowser#diffHunkBody")
        )
        self.bodyView.setHtml(_renderHunkHtml(self._hunk, mode, palette))
        row_count = (
            len(self._hunk.lines)
            if mode == DiffViewMode.UNIFIED
            else len(_buildSplitRows(self._hunk.lines))
        )
        line_h = max(18, self.bodyView.fontMetrics().lineSpacing() + 3)
        self.bodyView.setFixedHeight(max(28, row_count * line_h + 12))
        self.bodyView.setVisible(self._expanded)


class DiffView(QFrame):
    """Unified / split diff viewer with line numbers, hunk folding, stats, and copy."""

    copied = Signal(str)
    viewModeChanged = Signal(object)  # DiffViewMode

    def __init__(
        self,
        diff_text: str = "",
        parent: Optional[QWidget] = None,
        *,
        mode: DiffViewMode = DiffViewMode.UNIFIED,
        maxHeight: int = 380,
    ):
        super().__init__(parent)
        self.setObjectName("DiffView")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.setAccessibleName("差异视图")

        self._rawDiff = ""
        self._files: List[DiffFile] = []
        self._mode = mode
        self._maxHeight = max(100, int(maxHeight))
        self._hunkWidgets: List[_HunkWidget] = []
        self._fileHeaderLabels: List[QLabel] = []
        self._binaryLabels: List[QLabel] = []
        self._emptyLabel: Optional[QLabel] = None
        self._copyFeedbackActive = False

        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.vBoxLayout.setSpacing(0)

        # Header bar
        self.header = QWidget(self)
        self.header.setObjectName("diffHeader")
        self.headerLayout = QHBoxLayout(self.header)
        self.headerLayout.setContentsMargins(12, 6, 8, 6)
        self.headerLayout.setSpacing(8)

        self.titleLabel = StrongBodyLabel("差异对比", self.header)
        self.titleLabel.setObjectName("diffTitleLabel")
        self.titleLabel.setTextFormat(Qt.PlainText)

        self.statsLabel = QLabel("+0 -0", self.header)
        self.statsLabel.setObjectName("diffStatsLabel")
        self.statsLabel.setAccessibleName("差异统计")

        self.modeButton = QPushButton(self.header)
        self.modeButton.setObjectName("diffModeButton")
        self.modeButton.setCursor(Qt.PointingHandCursor)
        self.modeButton.setFocusPolicy(Qt.StrongFocus)
        self.modeButton.setAccessibleName("切换差异视图模式")
        self.modeButton.clicked.connect(self.toggleViewMode)

        self.copyStatusLabel = CaptionLabel("", self.header)
        self.copyStatusLabel.setObjectName("diffCopyStatusLabel")
        self.copyStatusLabel.setVisible(False)

        self.copyButton = TransparentToolButton(FluentIcon.COPY, self.header)
        self.copyButton.setObjectName("diffCopyButton")
        self.copyButton.setToolTip("复制差异")
        self.copyButton.setAccessibleName("复制差异")
        self.copyButton.installEventFilter(
            ToolTipFilter(self.copyButton, showDelay=300, position=ToolTipPosition.TOP)
        )
        self.copyButton.clicked.connect(self.copyDiff)

        self.headerLayout.addWidget(self.titleLabel)
        self.headerLayout.addWidget(self.statsLabel)
        self.headerLayout.addStretch(1)
        self.headerLayout.addWidget(self.modeButton)
        self.headerLayout.addWidget(self.copyStatusLabel)
        self.headerLayout.addWidget(self.copyButton)

        # Scrollable content area
        self.scrollArea = QScrollArea(self)
        self.scrollArea.setObjectName("diffScrollArea")
        self.scrollArea.setWidgetResizable(True)
        self.scrollArea.setFrameShape(QFrame.NoFrame)
        self.scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scrollArea.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scrollArea.setMaximumHeight(self._maxHeight)

        self.contentWidget = QWidget(self.scrollArea)
        self.contentWidget.setObjectName("diffContent")
        self.contentLayout = QVBoxLayout(self.contentWidget)
        self.contentLayout.setContentsMargins(0, 0, 0, 0)
        self.contentLayout.setSpacing(6)
        self.scrollArea.setWidget(self.contentWidget)

        self.vBoxLayout.addWidget(self.header)
        self.vBoxLayout.addWidget(self.scrollArea)

        self._copyResetTimer = QTimer(self)
        self._copyResetTimer.setSingleShot(True)
        self._copyResetTimer.timeout.connect(self._resetCopyFeedback)

        designTokens.subscribe(self, self._applyTokens)
        self._applyTokens()
        if diff_text:
            self.setDiff(diff_text)
        else:
            self._rebuildContent()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def diffText(self) -> str:
        return self._rawDiff

    def files(self) -> List[DiffFile]:
        return list(self._files)

    def stats(self) -> Tuple[int, int]:
        added = sum(f.added_count for f in self._files)
        deleted = sum(f.deleted_count for f in self._files)
        return added, deleted

    def viewMode(self) -> DiffViewMode:
        return self._mode

    def setViewMode(self, mode: DiffViewMode):
        if not isinstance(mode, DiffViewMode):
            raise TypeError(f"Expected DiffViewMode, got {type(mode).__name__}")
        if mode == self._mode:
            return
        self._mode = mode
        self._updateModeButton()
        for hw in self._hunkWidgets:
            if isQtValid(hw):
                hw.refresh(mode)
        self._updateScrollHeight()
        self.viewModeChanged.emit(mode)

    def toggleViewMode(self):
        next_mode = (
            DiffViewMode.SPLIT if self._mode == DiffViewMode.UNIFIED else DiffViewMode.UNIFIED
        )
        self.setViewMode(next_mode)

    def setDiff(self, diff_text: str):
        self._rawDiff = diff_text or ""
        self._files = parseUnifiedDiff(self._rawDiff)
        self._rebuildContent()

    def setFiles(self, files: Sequence[DiffFile]):
        self._files = list(files)
        self._rawDiff = self._formatFilesAsUnified(self._files)
        self._rebuildContent()

    def setMaxHeight(self, maxHeight: int):
        self._maxHeight = max(100, int(maxHeight))
        self.scrollArea.setMaximumHeight(self._maxHeight)
        self._updateScrollHeight()

    def hunkCount(self) -> int:
        return len(self._hunkWidgets)

    def setHunkExpanded(self, index: int, expanded: bool):
        if 0 <= index < len(self._hunkWidgets):
            self._hunkWidgets[index].setExpanded(expanded)
            self._updateScrollHeight()

    def isHunkExpanded(self, index: int) -> bool:
        if 0 <= index < len(self._hunkWidgets):
            return self._hunkWidgets[index].isExpanded()
        return False

    def isCopyFeedbackActive(self) -> bool:
        return self._copyFeedbackActive

    def copyDiff(self):
        text = self._rawDiff
        QApplication.clipboard().setText(text)
        self._copyFeedbackActive = True
        self.copyButton.setIcon(FluentIcon.ACCEPT)
        self.copyButton.setToolTip("已复制")
        self.copyStatusLabel.setText("已复制")
        self.copyStatusLabel.setVisible(True)
        self._copyResetTimer.start(1500)
        self.copied.emit(text)

    def _resetCopyFeedback(self):
        if not isQtValid(self):
            return
        self._copyFeedbackActive = False
        self.copyButton.setIcon(FluentIcon.COPY)
        self.copyButton.setToolTip("复制差异")
        self.copyStatusLabel.setVisible(False)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _formatFilesAsUnified(self, files: Sequence[DiffFile]) -> str:
        out: List[str] = []
        for f in files:
            old_p = f.old_path or f"a/{f.display_path}"
            new_p = f.new_path or f"b/{f.display_path}"
            out.append(f"--- {old_p}")
            out.append(f"+++ {new_p}")
            for h in f.hunks:
                out.append(h.displayHeader())
                for ln in h.lines:
                    prefix = "+" if ln.kind == DiffLineType.ADD else ("-" if ln.kind == DiffLineType.DELETE else " ")
                    out.append(f"{prefix}{ln.content}")
        return "\n".join(out)

    def _clearContent(self):
        self._hunkWidgets.clear()
        self._fileHeaderLabels.clear()
        self._binaryLabels.clear()
        self._emptyLabel = None
        while self.contentLayout.count():
            item = self.contentLayout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _updateStatsStyle(self):
        if not isQtValid(self):
            return
        added, deleted = self.stats()
        self.statsLabel.setText(f"+{added}  -{deleted}")
        ok = colorToQss(semanticColor(SemanticColor.SUCCESS, widget=self))
        err = colorToQss(semanticColor(SemanticColor.ERROR, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        if deleted > 0 and added == 0:
            color = err
        elif added == 0 and deleted == 0:
            color = sec
        else:
            color = ok
        self.statsLabel.setStyleSheet(f"color: {color}; background: transparent;")

    def _applyDynamicLabelStyles(self):
        if not isQtValid(self):
            return
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        alt = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        hdr_qss = (
            f"QLabel#diffFileHeader {{"
            f" background-color: {alt}; color: {fg}; font-weight: 600;"
            f" border-top: 1px solid {border}; border-bottom: 1px solid {border};"
            f"}}"
        )
        sec_qss = f"color: {sec}; background: transparent;"
        for lbl in self._fileHeaderLabels:
            if isQtValid(lbl):
                lbl.setStyleSheet(hdr_qss)
        for lbl in self._binaryLabels:
            if isQtValid(lbl):
                lbl.setStyleSheet(sec_qss)
        if self._emptyLabel is not None and isQtValid(self._emptyLabel):
            self._emptyLabel.setStyleSheet(sec_qss)

    def _rebuildContent(self):
        self._clearContent()
        file_count = len(self._files)
        if file_count == 1:
            self.titleLabel.setText(self._files[0].display_path)
        elif file_count > 1:
            self.titleLabel.setText(f"{file_count} 个文件变更")
        else:
            self.titleLabel.setText("差异对比")
        self._updateStatsStyle()

        if not self._files:
            empty = QLabel("暂无差异内容", self.contentWidget)
            empty.setTextFormat(Qt.PlainText)
            empty.setAlignment(Qt.AlignCenter)
            empty.setContentsMargins(16, 20, 16, 20)
            self._emptyLabel = empty
            self.contentLayout.addWidget(empty)
            self._applyDynamicLabelStyles()
            self._updateScrollHeight()
            return

        for f in self._files:
            file_header = QLabel(
                f"📄 {f.display_path}   (+{f.added_count} -{f.deleted_count})",
                self.contentWidget,
            )
            file_header.setObjectName("diffFileHeader")
            file_header.setTextFormat(Qt.PlainText)
            file_header.setContentsMargins(10, 6, 10, 6)
            self._fileHeaderLabels.append(file_header)
            self.contentLayout.addWidget(file_header)

            if f.is_binary:
                bin_lbl = QLabel("二进制文件已变更（不展示文本差异）", self.contentWidget)
                bin_lbl.setTextFormat(Qt.PlainText)
                bin_lbl.setContentsMargins(12, 8, 12, 8)
                self._binaryLabels.append(bin_lbl)
                self.contentLayout.addWidget(bin_lbl)
                continue

            for h in f.hunks:
                hw = _HunkWidget(h, self._mode, self, self.contentWidget)
                hw.toggled.connect(lambda _exp: self._updateScrollHeight())
                self._hunkWidgets.append(hw)
                self.contentLayout.addWidget(hw)

        self.contentLayout.addStretch(1)
        self._applyDynamicLabelStyles()
        self._updateScrollHeight()

    def _updateScrollHeight(self):
        self.contentWidget.adjustSize()
        hint_h = self.contentLayout.sizeHint().height()
        target = min(self._maxHeight, max(64, hint_h + 4))
        self.scrollArea.setMinimumHeight(min(64, target))
        self.scrollArea.setMaximumHeight(self._maxHeight)
        self.scrollArea.resize(self.scrollArea.width(), target)
        self.updateGeometry()

    def _updateModeButton(self):
        self.modeButton.setText("并排视图" if self._mode == DiffViewMode.UNIFIED else "统一视图")

    def _applyTokens(self):
        if not isQtValid(self):
            return
        spacing = int(designMetric("spacing", self, 8))
        radius = int(designMetric("overlayRadius", self, 8))
        font_size = int(designMetric("inputFontSize", self, 13))
        btn_size = max(24, int(designMetric("controlHeight", self, 32)) - 4)
        icon_size = max(12, int(designMetric("iconSize", self, 16)) - 2)

        self.headerLayout.setContentsMargins(max(8, spacing + 2), max(4, spacing // 2 + 2), spacing, max(4, spacing // 2 + 2))
        self.headerLayout.setSpacing(spacing)
        self.titleLabel.setFont(getFont(font_size))
        self.statsLabel.setFont(getFont(max(10, font_size - 2)))
        self.modeButton.setFont(getFont(max(10, font_size - 2)))
        self.copyButton.setFixedSize(btn_size, btn_size)
        self.copyButton.setIconSize(QSize(icon_size, icon_size))

        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        header_bg = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        subtle = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        ok = colorToQss(semanticColor(SemanticColor.SUCCESS, widget=self))
        err = colorToQss(semanticColor(SemanticColor.ERROR, widget=self))
        hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, widget=self))
        focus = colorToQss(semanticColor(SemanticColor.FOCUS_RING, widget=self))

        if self.scrollArea.viewport() is not None:
            self.scrollArea.viewport().setStyleSheet("background: transparent;")
        self.setStyleSheet(
            f"DiffView {{"
            f" background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px;"
            f"}}"
            f"DiffView QWidget#diffHeader {{"
            f" background-color: {header_bg};"
            f" border-top-left-radius: {radius}px; border-top-right-radius: {radius}px;"
            f" border-bottom: 1px solid {subtle};"
            f"}}"
            f"DiffView QScrollArea#diffScrollArea, DiffView QWidget#diffContent {{"
            f" background: transparent; border: none;"
            f"}}\n"
            + build_scrollbar_qss(self, scope="DiffView")
            + "\n"
            f"DiffView QLabel#diffTitleLabel {{ color: {fg}; background: transparent; }}"
            f"DiffView QLabel#diffCopyStatusLabel {{ color: {ok}; background: transparent; }}"
            f"DiffView QPushButton#diffModeButton {{"
            f" color: {fg}; background: transparent; border: 1px solid {border};"
            f" border-radius: 4px; padding: 2px 8px;"
            f"}}"
            f"DiffView QPushButton#diffModeButton:hover {{ background-color: {hover}; }}"
            f"DiffView QPushButton#diffModeButton:focus {{ border: 1px solid {focus}; }}"
        )
        self._updateStatsStyle()
        self._applyDynamicLabelStyles()

        self._updateModeButton()
        for hw in self._hunkWidgets:
            if isQtValid(hw):
                hw.refresh(self._mode)
        self._updateScrollHeight()
