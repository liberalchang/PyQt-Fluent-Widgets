from typing import TYPE_CHECKING as _TYPE_CHECKING

from ... import _lazy_exports as _lazy

if _TYPE_CHECKING:
    # isort: off
    from ._m5_utils import Breakpoint as Breakpoint, ResponsiveBreakpoints as ResponsiveBreakpoints
    from .adaptive_layout import (
        AdaptiveGridLayout as AdaptiveGridLayout, AdaptiveLayout as AdaptiveLayout,
        AdaptiveLayoutMode as AdaptiveLayoutMode, AdaptivePanel as AdaptivePanel,
        AdaptivePanelCompactMode as AdaptivePanelCompactMode,
        AdaptivePanelMediumMode as AdaptivePanelMediumMode, AdaptivePanelMode as AdaptivePanelMode,
    )
    from .expand_layout import ExpandLayout as ExpandLayout
    from .flow_layout import AdaptiveFlowLayout as AdaptiveFlowLayout, FlowLayout as FlowLayout
    from .fluent_dock_widget import (
        FluentDockHost as FluentDockHost, FluentDockWidget as FluentDockWidget,
        isSupportedDockHost as isSupportedDockHost,
    )
    from .list_details_view import (
        ListDetailItem as ListDetailItem, ListDetailsMode as ListDetailsMode,
        ListDetailsView as ListDetailsView,
    )
    from .splitter import (
        CollapseButton as CollapseButton, DragOnlySplitter as DragOnlySplitter,
        DragOnlySplitterHandle as DragOnlySplitterHandle, FluentSplitter as FluentSplitter,
        FluentSplitterHandle as FluentSplitterHandle,
    )
    from .v_box_layout import VBoxLayout as VBoxLayout
    # isort: on

_EXPORTS = {
    ".expand_layout": ("ExpandLayout",),
    ".flow_layout": ("FlowLayout", "AdaptiveFlowLayout"),
    ".v_box_layout": ("VBoxLayout",),
    ".splitter": ("FluentSplitter", "FluentSplitterHandle", "CollapseButton", "DragOnlySplitter", "DragOnlySplitterHandle"),
    "._m5_utils": ("Breakpoint", "ResponsiveBreakpoints"),
    ".adaptive_layout": (
        "AdaptiveLayout",
        "AdaptiveLayoutMode",
        "AdaptiveGridLayout",
        "AdaptivePanel",
        "AdaptivePanelMode",
        "AdaptivePanelCompactMode",
        "AdaptivePanelMediumMode",
    ),
    ".list_details_view": (
        "ListDetailsView",
        "ListDetailsMode",
        "ListDetailItem",
    ),
    ".fluent_dock_widget": (
        "FluentDockWidget",
        "FluentDockHost",
        "isSupportedDockHost",
    ),
}

_MODULE_EXPORTS = (
    "expand_layout",
    "flow_layout",
    "v_box_layout",
    "splitter",
    "adaptive_layout",
    "list_details_view",
    "fluent_dock_widget",
)
_LAZY_EXPORTS = _lazy.build_lazy_map(_EXPORTS, modules=_MODULE_EXPORTS)
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
