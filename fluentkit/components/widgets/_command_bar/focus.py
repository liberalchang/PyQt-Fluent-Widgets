# coding:utf-8
"""Pure roving-focus calculation helpers for CommandBar (M12.3)."""
from typing import Optional

from PySide6.QtCore import Qt


def resolveArrowTargetIndex(
    orderedCount: int,
    currentIndex: int,
    key: int,
    isHorizontal: bool,
) -> Optional[int]:
    """Return the target focus index for an arrow/Home/End key, or None if unhandled."""
    if orderedCount <= 0 or not (0 <= currentIndex < orderedCount):
        return None

    prev_key = Qt.Key_Left if isHorizontal else Qt.Key_Up
    next_key = Qt.Key_Right if isHorizontal else Qt.Key_Down

    if key == prev_key:
        return (currentIndex - 1) % orderedCount
    if key == next_key:
        return (currentIndex + 1) % orderedCount
    if key == Qt.Key_Home:
        return 0
    if key == Qt.Key_End:
        return orderedCount - 1
    return None
