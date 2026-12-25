# coding:utf-8
"""Pure overflow, separator-cleaning, and adaptive style helpers for CommandBar (M12.3)."""
from typing import Callable, Dict, List, Optional, Sequence, Set, TypeVar

from PySide6.QtCore import Qt

T = TypeVar("T")


def cleanSeparators(items: Sequence[T], isSeparator: Callable[[T], bool]) -> List[T]:
    """Drop leading, trailing, and consecutive separators."""
    cleaned: List[T] = []
    for item in items:
        if isSeparator(item):
            if not cleaned or isSeparator(cleaned[-1]):
                continue
            cleaned.append(item)
        else:
            cleaned.append(item)
    while cleaned and isSeparator(cleaned[-1]):
        cleaned.pop()
    return cleaned


def hasSeparatorBetween(
    items: Sequence[T],
    prevIndex: int,
    curIndex: int,
    isSeparator: Callable[[T], bool],
) -> bool:
    """Return True if at least one separator sits between prevIndex and curIndex."""
    for i in range(prevIndex + 1, curIndex):
        if isSeparator(items[i]):
            return True
    return False


def buildStableSequence(
    layoutItems: Sequence[T],
    selectedIndices: Set[int],
    isSeparator: Callable[[T], bool],
) -> List[T]:
    """Keep selected items in original declaration order and insert only clean separators."""
    chosen_sorted = sorted(selectedIndices)
    result: List[T] = []
    prev_idx: Optional[int] = None
    for idx in chosen_sorted:
        if prev_idx is not None and hasSeparatorBetween(layoutItems, prev_idx, idx, isSeparator):
            for s_idx in range(prev_idx + 1, idx):
                if isSeparator(layoutItems[s_idx]):
                    result.append(layoutItems[s_idx])
                    break
        result.append(layoutItems[idx])
        prev_idx = idx
    return cleanSeparators(result, isSeparator)


def computeOverflowSelection(
    layoutItems: Sequence[T],
    *,
    available: int,
    spacing: int,
    fixedOverhead: int,
    moreSpan: int,
    hasHiddenActions: bool,
    usePriority: bool,
    itemSpan: Callable[[T], int],
    isSeparator: Callable[[T], bool],
    itemRetentionKey: Callable[[int, T], tuple],
) -> List[T]:
    """Select visible items fitting within available span under FIFO or priority/pinned overflow."""
    cleaned_all = cleanSeparators(layoutItems, isSeparator)

    def _measure(seq: Sequence[T], includeMore: bool) -> int:
        spans = [itemSpan(w) for w in seq]
        if includeMore:
            spans.append(moreSpan)
        return fixedOverhead + sum(spans) + spacing * max(len(spans) - 1, 0)

    if _measure(cleaned_all, hasHiddenActions) <= available:
        return cleaned_all

    if not usePriority:
        selected: List[T] = []
        used = fixedOverhead + moreSpan
        for item in cleaned_all:
            step = itemSpan(item) + spacing
            if used + step > available:
                break
            selected.append(item)
            used += step
        return cleanSeparators(selected, isSeparator)

    item_indices = [i for i, w in enumerate(layoutItems) if not isSeparator(w)]
    ordered_by_priority = sorted(item_indices, key=lambda idx: itemRetentionKey(idx, layoutItems[idx]))
    selected_indices: Set[int] = set()
    for idx in ordered_by_priority:
        trial = selected_indices | {idx}
        trial_seq = buildStableSequence(layoutItems, trial, isSeparator)
        need_more = hasHiddenActions or len(trial) < len(item_indices)
        if _measure(trial_seq, need_more) <= available:
            selected_indices = trial

    return buildStableSequence(layoutItems, selected_indices, isSeparator)


def dedupeOverflowEntries(entries: Sequence[object]) -> List[object]:
    """Strip leading, trailing, and consecutive None separator markers from overflow menu entries."""
    cleaned: List[object] = []
    for item in entries:
        if item is None:
            if not cleaned or cleaned[-1] is None:
                continue
            cleaned.append(None)
        else:
            cleaned.append(item)
    while cleaned and cleaned[-1] is None:
        cleaned.pop()
    return cleaned


def resolveAdaptiveButtonStyle(
    baseStyle: Qt.ToolButtonStyle,
    *,
    availableWidth: int,
    compactWidth: int,
    adaptiveEnabled: bool,
    isHorizontal: bool,
) -> Qt.ToolButtonStyle:
    """Determine target tool button style for adaptive display mode."""
    if not adaptiveEnabled or not isHorizontal:
        return baseStyle
    if availableWidth <= compactWidth:
        return Qt.ToolButtonIconOnly
    return (
        baseStyle
        if baseStyle not in (Qt.ToolButtonIconOnly, Qt.ToolButtonFollowStyle)
        else Qt.ToolButtonTextBesideIcon
    )


def resolveButtonStyleForAction(
    targetStyle: Qt.ToolButtonStyle,
    *,
    hasIcon: bool,
    text: str,
) -> Qt.ToolButtonStyle:
    """Fallback icon-only buttons without an icon to TextOnly so they never render blank."""
    if targetStyle == Qt.ToolButtonIconOnly and not hasIcon and text:
        return Qt.ToolButtonTextOnly
    return targetStyle
