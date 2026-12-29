from typing import TYPE_CHECKING as _TYPE_CHECKING

from .. import _lazy_exports as _lazy

if _TYPE_CHECKING:
    # isort: off
    from .drawer_window import Drawer as Drawer, DrawerWindow as DrawerWindow
    from .fluent_window import (
        FluentBackgroundTheme as FluentBackgroundTheme, FluentTitleBar as FluentTitleBar,
        FluentTitleBarButton as FluentTitleBarButton, FluentWidget as FluentWidget,
        FluentWidgetTitleBar as FluentWidgetTitleBar, FluentWindow as FluentWindow,
        MSFluentTitleBar as MSFluentTitleBar, MSFluentWindow as MSFluentWindow,
        SplitFluentWindow as SplitFluentWindow, SplitTitleBar as SplitTitleBar,
        TopNavigationFluentWindow as TopNavigationFluentWindow,
    )
    from .splash_screen import SplashScreen as SplashScreen
    # isort: on

_EXPORTS = {
    ".fluent_window": (
        "FluentWindow", "MSFluentWindow", "SplitFluentWindow", "TopNavigationFluentWindow",
        "FluentTitleBar", "MSFluentTitleBar", "SplitTitleBar", "FluentBackgroundTheme",
        "FluentWidget", "FluentWidgetTitleBar", "FluentTitleBarButton",
    ),
    ".splash_screen": ("SplashScreen",),
    ".drawer_window": ("DrawerWindow", "Drawer"),
}

_MODULE_EXPORTS = (
    "fluent_window",
    "splash_screen",
    "drawer_window",
    "material_controller",
    "platform",
    "stacked_widget",
)
_LAZY_EXPORTS = _lazy.build_lazy_map(_EXPORTS, modules=_MODULE_EXPORTS)
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
