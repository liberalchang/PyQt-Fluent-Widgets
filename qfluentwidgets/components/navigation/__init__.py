from typing import TYPE_CHECKING as _TYPE_CHECKING

from ... import _lazy_exports as _lazy

if _TYPE_CHECKING:
    # isort: off
    from .breadcrumb import BreadcrumbBar as BreadcrumbBar, BreadcrumbItem as BreadcrumbItem
    from .navigation_bar import (
        NavigationBar as NavigationBar, NavigationBarPushButton as NavigationBarPushButton,
    )
    from .navigation_interface import NavigationInterface as NavigationInterface
    from .navigation_panel import (
        NavigationDisplayMode as NavigationDisplayMode, NavigationItemPosition as NavigationItemPosition,
        NavigationPanel as NavigationPanel,
    )
    from .navigation_widget import (
        NavigationAvatarWidget as NavigationAvatarWidget, NavigationItemHeader as NavigationItemHeader,
        NavigationPushButton as NavigationPushButton, NavigationSeparator as NavigationSeparator,
        NavigationToolButton as NavigationToolButton, NavigationTreeWidget as NavigationTreeWidget,
        NavigationTreeWidgetBase as NavigationTreeWidgetBase, NavigationUserCard as NavigationUserCard,
        NavigationWidget as NavigationWidget,
    )
    from .pivot import Pivot as Pivot, PivotItem as PivotItem
    from .segmented_widget import (
        SegmentedItem as SegmentedItem, SegmentedToggleToolItem as SegmentedToggleToolItem,
        SegmentedToggleToolWidget as SegmentedToggleToolWidget, SegmentedToolItem as SegmentedToolItem,
        SegmentedToolWidget as SegmentedToolWidget, SegmentedWidget as SegmentedWidget,
    )
    from .top_navigation_bar import (
        TopNavigationBar as TopNavigationBar, TopNavigationBarPushButton as TopNavigationBarPushButton,
    )
    # isort: on

_EXPORTS = {
    ".navigation_widget": (
        "NavigationWidget", "NavigationPushButton", "NavigationSeparator", "NavigationToolButton",
        "NavigationTreeWidget", "NavigationTreeWidgetBase", "NavigationAvatarWidget", "NavigationItemHeader",
        "NavigationUserCard",
    ),
    ".navigation_panel": ("NavigationPanel", "NavigationItemPosition", "NavigationDisplayMode"),
    ".navigation_interface": ("NavigationInterface",),
    ".navigation_bar": ("NavigationBarPushButton", "NavigationBar"),
    ".top_navigation_bar": ("TopNavigationBarPushButton", "TopNavigationBar"),
    ".pivot": ("Pivot", "PivotItem"),
    ".segmented_widget": (
        "SegmentedItem", "SegmentedWidget", "SegmentedToolItem", "SegmentedToolWidget",
        "SegmentedToggleToolItem", "SegmentedToggleToolWidget",
    ),
    ".breadcrumb": ("BreadcrumbBar", "BreadcrumbItem"),
}

_MODULE_EXPORTS = tuple(m[1:] for m in _EXPORTS)
_LAZY_EXPORTS = _lazy.build_lazy_map(_EXPORTS, modules=_MODULE_EXPORTS)
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
