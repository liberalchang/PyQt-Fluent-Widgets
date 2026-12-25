# coding:utf-8
"""M5 responsive layout components: AdaptiveLayout, AdaptiveGridLayout, AdaptivePanel.

Implementation modules live under ``_adaptive_layout/`` (M12.3):
- ``_adaptive_layout.types``: mode enums
- ``_adaptive_layout.geometry``: pure breakpoint and geometry calculation helpers
- ``_adaptive_layout.base``: ``_ResponsiveLayoutBase`` QLayout adapter
- ``_adaptive_layout.panel``: ``_EmbeddedPanelDrawer`` and ``AdaptivePanel``
"""
from enum import Enum
from typing import Dict, List, Optional, Tuple, Union
import weakref

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLayout,
    QLayoutItem,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QWidgetItem,
    QLabel,
)

from ...common.config import Theme, qconfig
from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ._m5_utils import (
    Breakpoint,
    BreakpointInput,
    ResponsiveBreakpoints,
    findFirstFocusable,
    isQtValid,
    normalizeBreakpoints,
    safeDisconnect,
)
from ._adaptive_layout.base import _ResponsiveLayoutBase, _itemIsVisible, _itemWidget
from ._adaptive_layout.geometry import (
    computeContractedColumns as _computeContractedColumns,
    computeEffectiveGridCellWidth as _computeEffectiveGridCellWidth,
    computeGridColumnCount as _computeGridColumnCount,
    distributeRowWidths as _distributeRowWidths,
    packGridRows as _packGridRows,
    resolveAdaptiveMode as _resolveAdaptiveMode,
    wrapRowItems as _wrapRowItems,
)
from ._adaptive_layout.panel import AdaptivePanel, _EmbeddedPanelDrawer
from ._adaptive_layout.types import (
    AdaptiveLayoutMode,
    AdaptivePanelCompactMode,
    AdaptivePanelMediumMode,
    AdaptivePanelMode,
)


class AdaptiveLayout(_ResponsiveLayoutBase):
    """Responsive layout switching between side-by-side row, contracted grid, and vertical stack.

    Default breakpoints (available logical width):
      - COMPACT (0-640):     single-column vertical stack
      - MEDIUM (641-1007):   2-column contracted layout
      - EXPANDED (>=1008):   side-by-side row honoring stretch factors
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        breakpoints: Optional[BreakpointInput] = None,
        isTight: bool = True,
    ):
        super().__init__(parent=parent, breakpoints=breakpoints, isTight=isTight)
        self._modeByBreakpoint: Dict[Breakpoint, AdaptiveLayoutMode] = {
            Breakpoint.COMPACT: AdaptiveLayoutMode.STACK,
            Breakpoint.MEDIUM: AdaptiveLayoutMode.GRID,
            Breakpoint.EXPANDED: AdaptiveLayoutMode.ROW,
        }
        self._mediumColumns = 2
        self._stretches: Dict[int, int] = {}

    def setBreakpointMode(self, breakpoint: Breakpoint, mode: AdaptiveLayoutMode):
        if not isinstance(breakpoint, Breakpoint):
            raise TypeError(f"Expected Breakpoint, got {type(breakpoint).__name__}")
        if not isinstance(mode, AdaptiveLayoutMode):
            raise TypeError(f"Expected AdaptiveLayoutMode, got {type(mode).__name__}")
        if self._modeByBreakpoint.get(breakpoint) == mode:
            return
        self._modeByBreakpoint[breakpoint] = mode
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def breakpointMode(self, breakpoint: Breakpoint) -> AdaptiveLayoutMode:
        return self._modeByBreakpoint[breakpoint]

    def setMediumColumns(self, columns: int):
        cols = max(1, int(columns))
        if cols == self._mediumColumns:
            return
        self._mediumColumns = cols
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def mediumColumns(self) -> int:
        return self._mediumColumns

    def setItemStretch(self, target: Union[QWidget, int], stretch: int):
        s = max(0, int(stretch))
        if isinstance(target, int):
            item = self.itemAt(target)
            w = _itemWidget(item)
            if w is None:
                return
            key = id(w)
        else:
            key = id(target)
        if self._stretches.get(key) == s:
            return
        self._stretches[key] = s
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def itemStretch(self, target: Union[QWidget, int]) -> int:
        if isinstance(target, int):
            item = self.itemAt(target)
            w = _itemWidget(item)
            return self._stretches.get(id(w), 1) if w is not None else 1
        return self._stretches.get(id(target), 1)

    def _onWidgetRemoved(self, widget: QWidget):
        self._stretches.pop(id(widget), None)

    def _onDestroyedItemId(self, widgetId: int):
        self._stretches.pop(widgetId, None)

    def _extraSignature(self):
        return (
            tuple(sorted((bp.value, m.value) for bp, m in self._modeByBreakpoint.items())),
            self._mediumColumns,
            tuple(sorted(self._stretches.items())),
        )

    def _resolveMode(self, bp: Breakpoint) -> AdaptiveLayoutMode:
        return _resolveAdaptiveMode(bp, self._modeByBreakpoint)

    def _itemHeightForWidth(self, item: QLayoutItem, width: int) -> int:
        w = max(0, width)
        h = item.heightForWidth(w) if item.hasHeightForWidth() else item.sizeHint().height()
        minH = item.minimumSize().height()
        maxH = item.maximumSize().height()
        h = max(minH, h)
        if maxH > 0:
            h = min(maxH, h)
        return max(0, h)

    def _distributeRowWidths(self, items: List[QLayoutItem], availWidth: int, spaceX: int) -> List[int]:
        mins = [max(0, it.minimumSize().width()) for it in items]
        maxs = [it.maximumSize().width() for it in items]
        stretches = []
        for it in items:
            w = _itemWidget(it)
            stretches.append(self._stretches.get(id(w), 1) if w is not None else 1)
        return _distributeRowWidths(availWidth, spaceX, mins, maxs, stretches)

    def _computeGeometry(self, rect: QRect, move: bool) -> int:
        m = self.contentsMargins()
        spaceX = self.horizontalSpacing()
        spaceY = self.verticalSpacing()
        avail = max(0, rect.width() - m.left() - m.right())
        left = rect.x() + m.left()
        top = rect.y() + m.top()

        visible = self._visibleItems()
        if not visible:
            return m.top() + m.bottom()

        bp = self._breakpoints.classify(avail)
        mode = self._resolveMode(bp)
        y = top

        if mode == AdaptiveLayoutMode.STACK:
            for idx, item in enumerate(visible):
                h = self._itemHeightForWidth(item, avail)
                if move:
                    item.setGeometry(QRect(left, y, avail, h))
                y += h
                if idx < len(visible) - 1:
                    y += spaceY
            return y + m.bottom() - rect.y()

        if mode == AdaptiveLayoutMode.ROW:
            min_widths = [max(0, it.minimumSize().width()) for it in visible]
            row_groups = _wrapRowItems(min_widths, avail, spaceX)
            rows = [[visible[i] for i in group] for group in row_groups]

            single_row = len(rows) == 1
            availH = max(0, rect.height() - m.top() - m.bottom())
            for rIdx, rowItems in enumerate(rows):
                widths = self._distributeRowWidths(rowItems, avail, spaceX)
                rowH = max(self._itemHeightForWidth(it, w) for it, w in zip(rowItems, widths))
                if single_row and move and availH > rowH and rect.height() > 0:
                    rowH = availH
                x = left
                for it, w in zip(rowItems, widths):
                    if move:
                        maxH = it.maximumSize().height()
                        h = min(rowH, maxH) if 0 < maxH < 16777215 else rowH
                        it.setGeometry(QRect(x, y, w, h))
                    x += w + spaceX
                y += rowH
                if rIdx < len(rows) - 1:
                    y += spaceY
            return y + m.bottom() - rect.y()

        desired_cols = min(len(visible), max(1, self._mediumColumns))
        min_widths = [max(0, it.minimumSize().width()) for it in visible]
        cols = _computeContractedColumns(desired_cols, min_widths, avail, spaceX)

        colW = max(0, (avail - max(0, cols - 1) * spaceX) // cols)
        rem = max(0, (avail - max(0, cols - 1) * spaceX) - colW * cols)
        for rowStart in range(0, len(visible), cols):
            rowItems = visible[rowStart:rowStart + cols]
            rowWidths = [colW + (1 if c < rem else 0) for c in range(len(rowItems))]
            rowH = max(self._itemHeightForWidth(it, w) for it, w in zip(rowItems, rowWidths))
            x = left
            for it, w in zip(rowItems, rowWidths):
                if move:
                    maxH = it.maximumSize().height()
                    h = min(rowH, maxH) if 0 < maxH < 16777215 else rowH
                    it.setGeometry(QRect(x, y, w, h))
                x += w + spaceX
            y += rowH
            if rowStart + cols < len(visible):
                y += spaceY
        return y + m.bottom() - rect.y()


class AdaptiveGridLayout(_ResponsiveLayoutBase):
    """Responsive grid layout that automatically reflows columns from available logical width."""

    columnCountChanged = Signal(int)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        minItemWidth: int = 200,
        maxItemWidth: Optional[int] = None,
        breakpoints: Optional[BreakpointInput] = None,
        isTight: bool = True,
        equalRowHeight: bool = True,
    ):
        super().__init__(parent=parent, breakpoints=breakpoints, isTight=isTight)
        self._minItemWidth = max(1, int(minItemWidth))
        self._maxItemWidth = int(maxItemWidth) if maxItemWidth is not None else None
        self._minColumns = 1
        self._maxColumns: Optional[int] = None
        self._equalRowHeight = bool(equalRowHeight)
        self._breakpointColumns: Dict[Breakpoint, Optional[int]] = {
            Breakpoint.COMPACT: None,
            Breakpoint.MEDIUM: None,
            Breakpoint.EXPANDED: None,
        }
        self._spans: Dict[int, int] = {}
        self._currentColumns = 1

    # ------------------------------------------------------------------
    # Configuration API
    # ------------------------------------------------------------------
    def minItemWidth(self) -> int:
        return self._minItemWidth

    def setMinItemWidth(self, width: int):
        w = max(1, int(width))
        if w == self._minItemWidth:
            return
        self._minItemWidth = w
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def maxItemWidth(self) -> Optional[int]:
        return self._maxItemWidth

    def setMaxItemWidth(self, width: Optional[int]):
        w = int(width) if width is not None else None
        if w is not None and w < 1:
            raise ValueError(f"maxItemWidth must be >= 1 or None, got {width!r}")
        if w == self._maxItemWidth:
            return
        self._maxItemWidth = w
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def setColumnRange(self, minColumns: int = 1, maxColumns: Optional[int] = None):
        mn = max(1, int(minColumns))
        mx = int(maxColumns) if maxColumns is not None else None
        if mx is not None and mx < mn:
            raise ValueError(f"maxColumns ({mx}) must be >= minColumns ({mn})")
        if mn == self._minColumns and mx == self._maxColumns:
            return
        self._minColumns = mn
        self._maxColumns = mx
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def setBreakpointColumns(
        self,
        compact: Optional[int] = None,
        medium: Optional[int] = None,
        expanded: Optional[int] = None,
    ):
        """Override column counts per breakpoint; None falls back to minItemWidth auto-fit."""
        new_map = {
            Breakpoint.COMPACT: max(1, int(compact)) if compact is not None else None,
            Breakpoint.MEDIUM: max(1, int(medium)) if medium is not None else None,
            Breakpoint.EXPANDED: max(1, int(expanded)) if expanded is not None else None,
        }
        if new_map == self._breakpointColumns:
            return
        self._breakpointColumns = new_map
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def equalRowHeight(self) -> bool:
        return self._equalRowHeight

    def setEqualRowHeight(self, enabled: bool):
        enabled = bool(enabled)
        if enabled == self._equalRowHeight:
            return
        self._equalRowHeight = enabled
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def setItemSpan(self, target: Union[QWidget, int], span: int):
        sp = max(1, int(span))
        if isinstance(target, int):
            item = self.itemAt(target)
            w = _itemWidget(item)
            if w is None:
                return
            key = id(w)
        else:
            key = id(target)
        if self._spans.get(key) == sp:
            return
        self._spans[key] = sp
        self._resetSignature()
        self.invalidate()
        self._relayoutNow()

    def itemSpan(self, target: Union[QWidget, int]) -> int:
        if isinstance(target, int):
            item = self.itemAt(target)
            w = _itemWidget(item)
            return self._spans.get(id(w), 1) if w is not None else 1
        return self._spans.get(id(target), 1)

    def currentColumnCount(self) -> int:
        return self._currentColumns

    def _itemSpecs(self, visible: List[QLayoutItem]) -> List[Tuple[int, int]]:
        specs: List[Tuple[int, int]] = []
        for it in visible:
            w = _itemWidget(it)
            span = self._spans.get(id(w), 1) if w is not None else 1
            minW = max(0, it.minimumSize().width())
            specs.append((span, minW))
        return specs

    def columnCountForWidth(self, availableWidth: int) -> int:
        avail = max(0, int(availableWidth))
        bp = self._breakpoints.classify(avail)
        spaceX = self.horizontalSpacing()
        override = self._breakpointColumns.get(bp)
        visible = self._visibleItems()
        return _computeGridColumnCount(
            availableWidth=avail,
            spaceX=spaceX,
            minItemWidth=self._minItemWidth,
            override=override,
            minColumns=self._minColumns,
            maxColumns=self._maxColumns,
            itemSpecs=self._itemSpecs(visible),
        )

    def _onWidgetRemoved(self, widget: QWidget):
        self._spans.pop(id(widget), None)

    def _onDestroyedItemId(self, widgetId: int):
        self._spans.pop(widgetId, None)

    def _extraSignature(self):
        return (
            self._minItemWidth,
            self._maxItemWidth,
            self._minColumns,
            self._maxColumns,
            self._equalRowHeight,
            tuple(sorted((bp.value, c) for bp, c in self._breakpointColumns.items())),
            tuple(sorted(self._spans.items())),
        )

    def _computeGeometry(self, rect: QRect, move: bool) -> int:
        m = self.contentsMargins()
        spaceX = self.horizontalSpacing()
        spaceY = self.verticalSpacing()
        avail = max(0, rect.width() - m.left() - m.right())
        left = rect.x() + m.left()
        top = rect.y() + m.top()

        cols = self.columnCountForWidth(avail)
        if move and cols != self._currentColumns:
            self._currentColumns = cols
            self.columnCountChanged.emit(cols)

        visible = self._visibleItems()
        if not visible:
            return m.top() + m.bottom()

        specs = self._itemSpecs(visible)
        rawCellW = max(0, (avail - max(0, cols - 1) * spaceX) // cols)
        cellW = _computeEffectiveGridCellWidth(rawCellW, self._maxItemWidth, cols, spaceX, specs)

        packed = _packGridRows(cols, [s[0] for s in specs])
        y = top
        for rIdx, row in enumerate(packed):
            heights = []
            widths = []
            row_items = []
            for item_idx, colStart, span in row:
                it = visible[item_idx]
                row_items.append((it, colStart, span))
                itemW = span * cellW + max(0, span - 1) * spaceX
                widths.append(itemW)
                if it.hasHeightForWidth():
                    h = it.heightForWidth(itemW)
                else:
                    h = it.sizeHint().height()
                h = max(it.minimumSize().height(), h)
                maxH = it.maximumSize().height()
                if 0 < maxH < 16777215:
                    h = min(maxH, h)
                heights.append(max(0, h))
            rowH = max(heights) if heights else 0

            if move:
                for (it, colStart, span), itemW, itemH in zip(row_items, widths, heights):
                    x = left + colStart * (cellW + spaceX)
                    targetH = rowH if self._equalRowHeight else itemH
                    maxH = it.maximumSize().height()
                    if 0 < maxH < 16777215:
                        targetH = min(maxH, targetH)
                    it.setGeometry(QRect(x, y, itemW, targetH))

            y += rowH
            if rIdx < len(packed) - 1:
                y += spaceY

        return y + m.bottom() - rect.y()


__all__ = [
    # Historical public classes/enums
    "AdaptiveLayoutMode",
    "AdaptivePanelMode",
    "AdaptivePanelCompactMode",
    "AdaptivePanelMediumMode",
    "AdaptiveLayout",
    "AdaptiveGridLayout",
    "AdaptivePanel",
    # Historical baseline re-exports (32106e2 wildcard compatibility)
    "Breakpoint",
    "BreakpointInput",
    "Dict",
    "Enum",
    "List",
    "Optional",
    "QApplication",
    "QEvent",
    "QFrame",
    "QHBoxLayout",
    "QLabel",
    "QLayout",
    "QLayoutItem",
    "QObject",
    "QPoint",
    "QPushButton",
    "QRect",
    "QSize",
    "QSizePolicy",
    "QStackedWidget",
    "QTimer",
    "QVBoxLayout",
    "QWidget",
    "QWidgetItem",
    "Qt",
    "ResponsiveBreakpoints",
    "SemanticColor",
    "Signal",
    "Theme",
    "Tuple",
    "Union",
    "colorToQss",
    "designMetric",
    "designTokens",
    "findFirstFocusable",
    "isQtValid",
    "normalizeBreakpoints",
    "qconfig",
    "safeDisconnect",
    "semanticColor",
    "weakref",
]
