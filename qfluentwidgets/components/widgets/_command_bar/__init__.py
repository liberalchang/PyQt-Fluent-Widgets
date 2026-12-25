# coding:utf-8
"""Internal modular components for CommandBar (M12.3)."""

from .binding import (
    bindButtonToAction,
    disconnectBarActionWatchers,
    normalizeActionMeta,
    unbindActionConnections,
)
from .focus import resolveArrowTargetIndex
from .overflow import (
    buildStableSequence,
    cleanSeparators,
    computeOverflowSelection,
    dedupeOverflowEntries,
    hasSeparatorBetween,
    resolveAdaptiveButtonStyle,
    resolveButtonStyleForAction,
)
from .widgets import (
    CommandButton,
    CommandMenu,
    CommandMenuItemDelegate,
    CommandSeparator,
    CommandToolTipFilter,
    DockPosition,
    MoreActionsButton,
)

__all__ = [
    "normalizeActionMeta",
    "bindButtonToAction",
    "unbindActionConnections",
    "disconnectBarActionWatchers",
    "resolveArrowTargetIndex",
    "cleanSeparators",
    "hasSeparatorBetween",
    "buildStableSequence",
    "computeOverflowSelection",
    "dedupeOverflowEntries",
    "resolveAdaptiveButtonStyle",
    "resolveButtonStyleForAction",
    "CommandButton",
    "CommandToolTipFilter",
    "MoreActionsButton",
    "CommandSeparator",
    "CommandMenuItemDelegate",
    "CommandMenu",
    "DockPosition",
]
