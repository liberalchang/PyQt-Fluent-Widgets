# coding:utf-8
"""Shared internal helpers and breakpoint types for M5 professional layout components."""
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Sequence, Tuple, Union

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget


class Breakpoint(Enum):
    """Responsive layout breakpoints aligned with Fluent Design (0-640 / 641-1007 / >=1008)."""

    COMPACT = "compact"
    MEDIUM = "medium"
    EXPANDED = "expanded"


@dataclass(frozen=True)
class ResponsiveBreakpoints:
    """Configurable inclusive upper bounds for Compact and Medium widths (logical px).

    Ranges:
      - COMPACT:  width <= compactMax        (default: 0 - 640)
      - MEDIUM:   compactMax < width <= mediumMax (default: 641 - 1007)
      - EXPANDED: width > mediumMax          (default: >= 1008)
    """

    compactMax: int = 640
    mediumMax: int = 1007

    def __post_init__(self):
        c = int(self.compactMax)
        m = int(self.mediumMax)
        if c < 0:
            raise ValueError(f"compactMax must be >= 0, got {self.compactMax!r}")
        if m <= c:
            raise ValueError(f"mediumMax ({self.mediumMax!r}) must be greater than compactMax ({self.compactMax!r})")
        object.__setattr__(self, "compactMax", c)
        object.__setattr__(self, "mediumMax", m)

    def classify(self, width: int) -> Breakpoint:
        """Classify an available logical width into a Breakpoint."""
        w = max(0, int(width))
        if w <= self.compactMax:
            return Breakpoint.COMPACT
        if w <= self.mediumMax:
            return Breakpoint.MEDIUM
        return Breakpoint.EXPANDED


BreakpointInput = Union[ResponsiveBreakpoints, Tuple[int, int], Sequence[int]]


def normalizeBreakpoints(value: Optional[BreakpointInput] = None) -> ResponsiveBreakpoints:
    """Normalize breakpoint configuration into a validated ResponsiveBreakpoints instance."""
    if value is None:
        return ResponsiveBreakpoints()
    if isinstance(value, ResponsiveBreakpoints):
        return value
    if isinstance(value, (tuple, list)) and len(value) == 2:
        return ResponsiveBreakpoints(int(value[0]), int(value[1]))
    raise TypeError(
        "breakpoints must be ResponsiveBreakpoints, (compactMax, mediumMax), or None; "
        f"got {type(value).__name__}"
    )


def isQtValid(obj) -> bool:
    """Return True if a Qt wrapper still references a live C++ object."""
    if obj is None:
        return False
    try:
        from shiboken6 import isValid
        return bool(isValid(obj))
    except Exception:
        return True


def safeDisconnect(signal, slot=None):
    """Disconnect a Qt signal without raising if already disconnected or destroyed."""
    try:
        if slot is None:
            signal.disconnect()
        else:
            signal.disconnect(slot)
    except (RuntimeError, TypeError, AttributeError):
        pass


def findFirstFocusable(root: Optional[QWidget]) -> Optional[QWidget]:
    """Return the first enabled, visible, tab-focusable widget inside root."""
    if root is None or not isQtValid(root):
        return None
    if root.isEnabled() and (int(root.focusPolicy()) & int(Qt.TabFocus)) and root.isVisible():
        # Prefer inner input widgets over container frames if root has focusable children
        pass
    for child in root.findChildren(QWidget):
        if not isQtValid(child):
            continue
        try:
            if not child.isEnabled() or not child.isVisibleTo(root):
                continue
            if int(child.focusPolicy()) & int(Qt.TabFocus):
                return child
        except RuntimeError:
            continue
    if root.isEnabled() and (int(root.focusPolicy()) & int(Qt.TabFocus)):
        return root
    return None
