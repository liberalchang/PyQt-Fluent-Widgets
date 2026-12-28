# coding:utf-8
"""Adapter encapsulating qframelesswindow_liber window, title bar, and WebEngine types.

Ordinary QWidgets may skip this module; WebEngine is imported lazily on demand.
"""

import os
import sys
from typing import Optional, Tuple

from PySide6.QtCore import qVersion
from PySide6.QtWidgets import QApplication

from qframelesswindow_liber import (
    AcrylicWindow,
    FramelessDialog,
    FramelessMainWindow,
    FramelessWindow as FramelessWindowBase,
    TitleBar,
    TitleBarBase,
    TitleBarButton,
    WindowEffect,
)
from qframelesswindow_liber.titlebar.title_bar_buttons import TitleBarButtonState


def is_windows() -> bool:
    return sys.platform == "win32"


def windows_build() -> int:
    if sys.platform != "win32":
        return 0
    try:
        return int(sys.getwindowsversion().build)
    except Exception:
        return 0


def qt_version() -> Tuple[int, ...]:
    parts = []
    for seg in str(qVersion()).split("."):
        try:
            parts.append(int(seg))
        except ValueError:
            break
    return tuple(parts)


def is_offscreen_platform(app: Optional[QApplication] = None) -> bool:
    app = app or QApplication.instance()
    if app is not None:
        try:
            return str(app.platformName()).lower() in ("offscreen", "minimal", "vnc")
        except Exception:
            pass
    return os.environ.get("QT_QPA_PLATFORM", "").lower() in ("offscreen", "minimal", "vnc")


def get_frameless_webengine_view():
    """Lazily import FramelessWebEngineView without forcing WebEngine on startup."""
    from qframelesswindow_liber.webengine import FramelessWebEngineView

    return FramelessWebEngineView
