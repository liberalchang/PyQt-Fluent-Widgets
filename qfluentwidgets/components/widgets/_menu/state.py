# coding:utf-8
"""Enums, lifetime helpers, and pure interaction/state helpers for menus (M12.3)."""
from enum import Enum
from typing import Dict, List, Optional, Tuple
import weakref

from PySide6.QtCore import QPoint, QRect, QSize


class MenuAnimationType(Enum):
    """ Menu animation type """

    NONE = 0
    DROP_DOWN = 1
    PULL_UP = 2
    FADE_IN_DROP_DOWN = 3
    FADE_IN_PULL_UP = 4


class MenuIndicatorType(Enum):
    """ Menu indicator type """

    CHECK = 0
    RADIO = 1


def _isQtObjectValid(obj) -> bool:
    if obj is None:
        return False
    try:
        from shiboken6 import isValid
        return bool(isValid(obj))
    except Exception:
        return True


def _disconnectAllMenuActionConnections(connections: Dict[int, Tuple[weakref.ref, object, object]]):
    for _action_id, (act_ref, changed_slot, destroyed_slot) in list(connections.items()):
        act = act_ref()
        if act is None or not _isQtObjectValid(act):
            continue
        for sig, slot in ((act.changed, changed_slot), (act.destroyed, destroyed_slot)):
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
    connections.clear()


def resolveEffectiveAnimationType(
    aniType: MenuAnimationType,
    *,
    ani: bool,
    reducedMotion: bool,
    durationMs: int,
) -> MenuAnimationType:
    """Gate menu animation when disabled, reduced motion is active, or duration <= 0."""
    if not ani or reducedMotion or durationMs <= 0:
        return MenuAnimationType.NONE
    return aniType


def resolveSubMenuPosition(itemRect: QRect, subMenuSize: QSize, screenRect: QRect) -> QPoint:
    """Compute submenu top-left global coordinate clamped within screenRect."""
    x = itemRect.right() + 5
    y = itemRect.y() - 5

    if (x + subMenuSize.width()) > screenRect.right():
        x = max(itemRect.left() - subMenuSize.width() - 5, screenRect.left())

    if (y + subMenuSize.height()) > screenRect.bottom():
        y = screenRect.bottom() - subMenuSize.height()

    y = max(y, screenRect.top())
    return QPoint(x, y)


def computeMenuEndPosition(
    pos: QPoint,
    *,
    leftMargin: int,
    menuWidth: int,
    menuHeight: int,
    screenRect: QRect,
    pullUpOffset: Optional[int] = None,
) -> QPoint:
    """Compute clamped menu end position for drop-down or pull-up animations."""
    w = menuWidth + 5
    x = min(pos.x() - leftMargin, screenRect.right() - w)
    if pullUpOffset is not None:
        y = max(pos.y() - menuHeight + pullUpOffset, screenRect.top() + 4)
    else:
        y = min(pos.y() - 4, screenRect.bottom() - menuHeight + 10)
    return QPoint(x, y)


def resolveEditMenuActionKeys(
    *,
    hasClipboardText: bool,
    hasText: bool,
    hasSelection: bool,
    isReadOnly: bool,
) -> List[str]:
    """Return ordered EditMenu action keys ('cut','copy','paste','cancel','selectAll')."""
    if hasClipboardText:
        if hasText:
            if hasSelection:
                if isReadOnly:
                    return ["copy", "selectAll"]
                return ["cut", "copy", "paste", "cancel", "selectAll"]
            if isReadOnly:
                return ["selectAll"]
            return ["paste", "cancel", "selectAll"]
        if not isReadOnly:
            return ["paste"]
        return []

    if not hasText:
        return []
    if hasSelection:
        if isReadOnly:
            return ["copy", "selectAll"]
        return ["cut", "copy", "cancel", "selectAll"]
    if isReadOnly:
        return ["selectAll"]
    return ["cancel", "selectAll"]
