# coding:utf-8
"""Platform adapters encapsulating qframelesswindow_liber window and backdrop APIs."""

from .backdrop import (
    BackdropResult,
    VALID_BACKDROP_MODES,
    apply_native_backdrop,
    forget_native_hwnd,
    get_backdrop_applier,
    has_native_backdrop_api,
    override_backdrop_applier,
    set_backdrop_applier,
)
from .frameless import (
    AcrylicWindow,
    FramelessDialog,
    FramelessMainWindow,
    FramelessWindowBase,
    TitleBar,
    TitleBarBase,
    TitleBarButton,
    TitleBarButtonState,
    WindowEffect,
    get_frameless_webengine_view,
    is_offscreen_platform,
    is_windows,
    qt_version,
    windows_build,
)

__all__ = [
    "BackdropResult",
    "VALID_BACKDROP_MODES",
    "apply_native_backdrop",
    "forget_native_hwnd",
    "get_backdrop_applier",
    "has_native_backdrop_api",
    "override_backdrop_applier",
    "set_backdrop_applier",
    "AcrylicWindow",
    "FramelessDialog",
    "FramelessMainWindow",
    "FramelessWindowBase",
    "TitleBar",
    "TitleBarBase",
    "TitleBarButton",
    "TitleBarButtonState",
    "WindowEffect",
    "get_frameless_webengine_view",
    "is_offscreen_platform",
    "is_windows",
    "qt_version",
    "windows_build",
]
