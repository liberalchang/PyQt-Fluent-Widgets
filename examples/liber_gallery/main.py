# coding:utf-8
"""Direct launch entrypoint for Liber Gallery.

Usage from repo root:
    python examples/liber_gallery/main.py
    python -m examples.liber_gallery
"""

import ctypes
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication
from examples.liber_gallery.gallery_window import LiberGalleryWindow
from examples.liber_gallery.official_loader import liber_gallery_icon

_WINDOWS_APP_ID = "PySide6-Fluent-Kit.LiberGallery"


def _set_windows_app_id() -> None:
    """Register an explicit AppUserModelID so Windows taskbar uses the app icon."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(_WINDOWS_APP_ID)
    except Exception:
        pass


def center_window_on_screen(window: LiberGalleryWindow) -> None:
    """Center window on the active screen's available geometry, clamped within bounds."""
    screen = window.screen() or QGuiApplication.primaryScreen()
    if screen is None:
        return
    avail = screen.availableGeometry()
    frame = window.frameGeometry()
    frame.moveCenter(avail.center())
    x = max(avail.left(), min(frame.left(), avail.right() - frame.width() + 1))
    y = max(avail.top(), min(frame.top(), avail.bottom() - frame.height() + 1))
    window.move(x, y)


def main() -> int:
    _set_windows_app_id()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("PySide6-Fluent-Kit Gallery")
    app.setOrganizationName("PySide6-Fluent-Kit")

    icon = liber_gallery_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    win = LiberGalleryWindow()
    if not icon.isNull():
        win.setWindowIcon(icon)
    center_window_on_screen(win)
    win.show()
    center_window_on_screen(win)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
