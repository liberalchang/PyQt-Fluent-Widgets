# coding:utf-8
import sys

from ...window.platform.frameless import (
    FramelessWindowBase,
    TitleBarButtonState,
    is_offscreen_platform,
)

if sys.platform != "win32" or sys.getwindowsversion().build < 22000:
    FramelessWindow = FramelessWindowBase
else:
    from ctypes.wintypes import MSG

    import win32con
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QCloseEvent, QCursor, QMouseEvent
    from PySide6.QtWidgets import QApplication

    class FramelessWindow(FramelessWindowBase):
        """Effect-free Windows 11 frameless window preserving snap-layout hit-test,
        Alt+F4 handling, and mouse forwarding.

        Native backdrop materials (Mica/Mica Alt/Acrylic/Solid) are NOT applied
        during construction; they are owned exclusively by WindowMaterialController.
        """

        def __init__(self, parent=None):
            self.__closedByKey = False
            super().__init__(parent)

        def updateFrameless(self):
            """Configure frameless flags, DWM shadow, and window animation without backdrop writes."""
            stay_on_top = (
                Qt.WindowStaysOnTopHint
                if self.windowFlags() & Qt.WindowStaysOnTopHint
                else Qt.WindowType(0)
            )
            # Strip caption/system-menu hints (especially WindowSystemMenuHint -> WS_SYSMENU)
            # so addWindowAnimation's WS_CAPTION/MIN/MAX styles do not cause DWM to draw
            # native caption buttons over sheet-of-glass backdrops (Mica/Mica Alt/Acrylic).
            clear_mask = (
                Qt.WindowSystemMenuHint
                | Qt.WindowTitleHint
                | Qt.WindowMinMaxButtonsHint
                | Qt.WindowCloseButtonHint
            )
            if hasattr(Qt, "NoTitleBarBackgroundHint"):
                clear_mask |= Qt.NoTitleBarBackgroundHint
            self.setWindowFlags(
                (self.windowFlags() & ~clear_mask)
                | Qt.Window
                | Qt.FramelessWindowHint
                | stay_on_top
            )

            # Ensure Qt creates the underlying QWindow before _initFrameless()
            # connects self.windowHandle().screenChanged (including offscreen tests).
            hwnd = self.winId()
            if not is_offscreen_platform():
                self.windowEffect.addWindowAnimation(hwnd)
                self.windowEffect.addShadowEffect(hwnd)

        def nativeEvent(self, eventType, message):
            """Handle Windows messages for snap layout, Alt+F4, and context menus."""
            msg = MSG.from_address(message.__int__())
            if not msg.hWnd:
                return super().nativeEvent(eventType, message)

            if msg.message == win32con.WM_SYSKEYDOWN:
                if msg.wParam == win32con.VK_F4:
                    self.__closedByKey = True
                    QApplication.sendEvent(self, QCloseEvent())
                    return False, 0

            elif msg.message == win32con.WM_CONTEXTMENU:
                # Pass context-menu messages to Qt so child widgets receive QEvent.ContextMenu.
                return False, 0

            title_bar = getattr(self, "titleBar", None)
            max_btn = getattr(title_bar, "maxBtn", None) if title_bar is not None else None

            if msg.message == win32con.WM_NCHITTEST and getattr(self, "_isResizeEnabled", False):
                if max_btn is not None and self._isHoverMaxBtn():
                    max_btn.setState(TitleBarButtonState.HOVER)
                    return True, win32con.HTMAXBUTTON

            elif msg.message in (0x2A2, win32con.WM_MOUSELEAVE):
                if max_btn is not None:
                    max_btn.setState(TitleBarButtonState.NORMAL)
            elif msg.message in (win32con.WM_NCLBUTTONDOWN, win32con.WM_NCLBUTTONDBLCLK) and max_btn is not None and self._isHoverMaxBtn():
                e = QMouseEvent(QEvent.MouseButtonPress, QPoint(), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
                QApplication.sendEvent(max_btn, e)
                return True, 0
            elif msg.message in (win32con.WM_NCLBUTTONUP, win32con.WM_NCRBUTTONUP) and max_btn is not None and self._isHoverMaxBtn():
                e = QMouseEvent(QEvent.MouseButtonRelease, QPoint(), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
                QApplication.sendEvent(max_btn, e)

            return super().nativeEvent(eventType, message)

        def closeEvent(self, e):
            if not self.__closedByKey or QApplication.quitOnLastWindowClosed():
                self.__closedByKey = False
                return super().closeEvent(e)

            # System tray icon compatibility on Alt+F4
            self.__closedByKey = False
            self.hide()

        def _isHoverMaxBtn(self):
            title_bar = getattr(self, "titleBar", None)
            if title_bar is None or not hasattr(title_bar, "maxBtn"):
                return False
            pos = QCursor.pos() - self.geometry().topLeft() - title_bar.pos()
            return title_bar.childAt(pos) is title_bar.maxBtn
