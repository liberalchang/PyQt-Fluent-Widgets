# coding:utf-8
"""Enum definitions for AdaptiveLayout and AdaptivePanel (M12.3)."""
from enum import Enum


class AdaptiveLayoutMode(Enum):
    """Layout strategy for AdaptiveLayout at each breakpoint."""

    AUTO = "auto"
    ROW = "row"
    GRID = "grid"
    STACK = "stack"


class AdaptivePanelMode(Enum):
    """Effective presentation mode for AdaptivePanel."""

    SIDE_BY_SIDE = "side_by_side"
    CONTRACTED = "contracted"
    COLLAPSED = "collapsed"
    DRAWER = "drawer"
    SINGLE_PAGE = "single_page"


class AdaptivePanelCompactMode(Enum):
    """Presentation mode used by AdaptivePanel at COMPACT breakpoint."""

    DRAWER = "drawer"
    SINGLE_PAGE = "single_page"


class AdaptivePanelMediumMode(Enum):
    """Presentation mode used by AdaptivePanel at MEDIUM breakpoint."""

    CONTRACT = "contract"
    COLLAPSE = "collapse"
    DRAWER = "drawer"
