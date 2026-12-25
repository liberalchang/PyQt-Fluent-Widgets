# coding:utf-8
"""Pure breakpoint classification and geometry calculation helpers (M12.3)."""
from typing import Dict, List, Optional, Sequence, Tuple

from .._m5_utils import Breakpoint
from .types import (
    AdaptiveLayoutMode,
    AdaptivePanelCompactMode,
    AdaptivePanelMediumMode,
    AdaptivePanelMode,
)


def resolveAdaptiveMode(
    bp: Breakpoint,
    modeByBreakpoint: Dict[Breakpoint, AdaptiveLayoutMode],
) -> AdaptiveLayoutMode:
    """Resolve effective AdaptiveLayoutMode for a breakpoint."""
    mode = modeByBreakpoint.get(bp, AdaptiveLayoutMode.AUTO)
    if mode == AdaptiveLayoutMode.AUTO:
        if bp == Breakpoint.COMPACT:
            return AdaptiveLayoutMode.STACK
        if bp == Breakpoint.MEDIUM:
            return AdaptiveLayoutMode.GRID
        return AdaptiveLayoutMode.ROW
    return mode


def distributeRowWidths(
    availWidth: int,
    spaceX: int,
    mins: Sequence[int],
    maxs: Sequence[int],
    stretches: Sequence[int],
) -> List[int]:
    """Distribute horizontal space among row items respecting min/max bounds and stretches."""
    n = len(mins)
    if n == 0:
        return []
    usable = max(0, availWidth - max(0, n - 1) * spaceX)
    norm_stretches = [max(1, st) if st > 0 else 1 for st in stretches]
    norm_mins = [max(0, m) for m in mins]
    norm_maxs = [mx if mx > 0 else 16777215 for mx in maxs]

    total_min = sum(norm_mins)
    if usable <= total_min:
        if total_min == 0:
            return [0] * n
        return [max(0, int(usable * m / total_min)) for m in norm_mins]

    widths = list(norm_mins)
    remaining = usable - total_min
    active = list(range(n))
    while remaining > 0 and active:
        total_st = sum(norm_stretches[i] for i in active)
        progressed = False
        next_active = []
        allocated = 0
        for idx_pos, i in enumerate(active):
            cap = max(0, norm_maxs[i] - widths[i])
            if cap == 0:
                continue
            if idx_pos == len(active) - 1:
                share = remaining - allocated
            else:
                share = (remaining * norm_stretches[i]) // total_st
            give = min(cap, max(0, share))
            if give > 0:
                widths[i] += give
                allocated += give
                progressed = True
            if widths[i] < norm_maxs[i]:
                next_active.append(i)
        remaining -= allocated
        if not progressed or allocated == 0:
            if next_active and remaining > 0:
                for i in list(next_active):
                    if remaining <= 0:
                        break
                    if widths[i] < norm_maxs[i]:
                        widths[i] += 1
                        remaining -= 1
            break
        active = next_active
    return widths


def wrapRowItems(minWidths: Sequence[int], availWidth: int, spaceX: int) -> List[List[int]]:
    """Group item indices into rows when combined minimum widths exceed availWidth."""
    rows: List[List[int]] = []
    cur_row: List[int] = []
    cur_min_sum = 0
    for idx, raw_min in enumerate(minWidths):
        it_min = max(0, raw_min)
        needed = it_min if not cur_row else cur_min_sum + spaceX + it_min
        if cur_row and needed > availWidth:
            rows.append(cur_row)
            cur_row = [idx]
            cur_min_sum = it_min
        else:
            cur_row.append(idx)
            cur_min_sum = needed
    if cur_row:
        rows.append(cur_row)
    return rows


def computeContractedColumns(
    desiredCols: int,
    minWidths: Sequence[int],
    availWidth: int,
    spaceX: int,
) -> int:
    """Reduce contracted grid columns until every item's minimum width fits."""
    cols = max(1, desiredCols)
    while cols > 1:
        colW_test = (availWidth - max(0, cols - 1) * spaceX) // cols
        if colW_test >= 0 and all(max(0, mw) <= colW_test for mw in minWidths):
            break
        cols -= 1
    return cols


def computeGridColumnCount(
    availableWidth: int,
    spaceX: int,
    minItemWidth: int,
    override: Optional[int],
    minColumns: int,
    maxColumns: Optional[int],
    itemSpecs: Sequence[Tuple[int, int]],
) -> int:
    """Compute column count for AdaptiveGridLayout from width, bounds, and (span, minWidth) specs."""
    avail = max(0, int(availableWidth))
    if override is not None:
        cols = override
    else:
        denom = max(1, minItemWidth + spaceX)
        cols = max(1, (avail + spaceX) // denom)
    cols = max(minColumns, cols)
    if maxColumns is not None:
        cols = min(maxColumns, cols)
    cols = max(1, cols)

    while cols > 1:
        cellW = (avail - max(0, cols - 1) * spaceX) // cols
        if cellW <= 0:
            cols -= 1
            continue
        fits = True
        for raw_span, minW in itemSpecs:
            span = min(cols, max(1, raw_span))
            itemW = span * cellW + max(0, span - 1) * spaceX
            if itemW < max(0, minW):
                fits = False
                break
        if fits:
            break
        cols -= 1
    return max(1, cols)


def computeEffectiveGridCellWidth(
    rawCellW: int,
    maxItemWidth: Optional[int],
    cols: int,
    spaceX: int,
    itemSpecs: Sequence[Tuple[int, int]],
) -> int:
    """Clamp cell width to maxItemWidth while expanding enough to prevent child overlap."""
    cellW = min(rawCellW, maxItemWidth) if maxItemWidth is not None else rawCellW
    if maxItemWidth is not None and cols >= 1:
        reqCellW = cellW
        for raw_span, minW in itemSpecs:
            span = min(cols, max(1, raw_span))
            needed = max(0, minW) - max(0, span - 1) * spaceX
            if needed > 0:
                per_col = (needed + span - 1) // span
                reqCellW = max(reqCellW, per_col)
        cellW = min(rawCellW, reqCellW)
    return cellW


def packGridRows(cols: int, itemSpans: Sequence[int]) -> List[List[Tuple[int, int, int]]]:
    """Pack items into rows of (item_index, col_start, clamped_span)."""
    rows: List[List[Tuple[int, int, int]]] = []
    currentRow: List[Tuple[int, int, int]] = []
    colCursor = 0
    for idx, raw_span in enumerate(itemSpans):
        span = min(cols, max(1, raw_span))
        if currentRow and colCursor + span > cols:
            rows.append(currentRow)
            currentRow = []
            colCursor = 0
        currentRow.append((idx, colCursor, span))
        colCursor += span
    if currentRow:
        rows.append(currentRow)
    return rows


def resolvePanelMode(
    bp: Breakpoint,
    compactMode: AdaptivePanelCompactMode,
    mediumMode: AdaptivePanelMediumMode,
    panelCollapsed: bool,
    panelOpen: bool,
) -> AdaptivePanelMode:
    """Determine effective AdaptivePanelMode for the given breakpoint and state flags."""
    if bp == Breakpoint.EXPANDED:
        return AdaptivePanelMode.COLLAPSED if panelCollapsed else AdaptivePanelMode.SIDE_BY_SIDE
    if bp == Breakpoint.MEDIUM:
        if mediumMode == AdaptivePanelMediumMode.DRAWER:
            return AdaptivePanelMode.DRAWER
        if mediumMode == AdaptivePanelMediumMode.COLLAPSE:
            return AdaptivePanelMode.COLLAPSED if not panelOpen else AdaptivePanelMode.CONTRACTED
        return AdaptivePanelMode.COLLAPSED if panelCollapsed else AdaptivePanelMode.CONTRACTED
    if compactMode == AdaptivePanelCompactMode.SINGLE_PAGE:
        return AdaptivePanelMode.SINGLE_PAGE
    return AdaptivePanelMode.DRAWER
