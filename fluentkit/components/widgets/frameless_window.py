# coding:utf-8
import sys

from ...window.platform.frameless import (
    FramelessWindowBase,
    TitleBarButtonState,
    is_offscreen_platform,
    qt_version,
)

if sys.platform != "win32" or sys.getwindowsversion().build < 22000:
    FramelessWindow = FramelessWindowBase
else:
    from ctypes.wintypes import MSG

    import win32con
    import win32gui
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QCloseEvent, QCursor, QMouseEvent
    from PySide6.QtWidgets import QApplication

    _USE_NO_TITLEBAR_BACKGROUND_HINT = (
        hasattr(Qt, "NoTitleBarBackgroundHint") and qt_version() >= (6, 10, 0)
    )

    class FramelessWindow(FramelessWindowBase):
        """Effect-free Windows 11 frameless window preserving snap-layout hit-test,
        Alt+F4 handling, and mouse forwarding.

        Native backdrop materials (Mica/Mica Alt/Acrylic/Solid) are NOT applied
        during construction; they are owned exclusively by WindowMaterialController.
        """

        def __init__(self, parent=None):
            self.__closedByKey = False
            self._nativeFramelessDepth = 0
            self._nativeAnimatedHwnd = 0
            self._nativeShadowHwnd = 0
            super().__init__(parent)

        def _clearSystemMenuStyle(self, hwnd):
            """Remove WS_SYSMENU from the effective HWND so DWM draws no caption buttons.

            Only flips the single style bit and asks DWM to refresh the frame; all other
            styles (animation, thick frame, clip bits) are preserved. Idempotent.
            """
            if not hwnd:
                return False
            try:
                style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
                new_style = style & ~win32con.WS_SYSMENU
                if new_style == style:
                    return False
                win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, new_style)
                win32gui.SetWindowPos(
                    hwnd,
                    0,
                    0,
                    0,
                    0,
                    0,
                    win32con.SWP_NOMOVE
                    | win32con.SWP_NOSIZE
                    | win32con.SWP_NOZORDER
                    | win32con.SWP_NOACTIVATE
                    | win32con.SWP_FRAMECHANGED,
                )
            except (win32gui.error, RuntimeError, OSError):
                return False
            return True

        def _applyNativeFramelessStyle(self, hwnd=None):
            """Apply window animation, DWM shadow, and WS_SYSMENU removal to the live HWND.

            Never calls winId(); when hwnd is omitted it reads the already-created internal
            handle so WinIdChange/Show handling cannot recurse or force handle creation.
            Animation and shadow are applied once per HWND generation.
            """
            if self._nativeFramelessDepth > 0 or is_offscreen_platform():
                return
            window_effect = getattr(self, "windowEffect", None)
            if window_effect is None:
                return
            if hwnd is None:
                try:
                    if not self.testAttribute(Qt.WA_WState_Created):
                        return
                    hwnd = int(self.internalWinId())
                except RuntimeError:
                    return
            hwnd = int(hwnd or 0)
            if hwnd <= 0:
                return
            self._nativeFramelessDepth += 1
            try:
                if hwnd != self._nativeAnimatedHwnd:
                    window_effect.addWindowAnimation(hwnd)
                    self._nativeAnimatedHwnd = hwnd
                if hwnd != self._nativeShadowHwnd:
                    window_effect.addShadowEffect(hwnd)
                    self._nativeShadowHwnd = hwnd
                self._clearSystemMenuStyle(hwnd)
            except (win32gui.error, RuntimeError, OSError):
                pass
            finally:
                self._nativeFramelessDepth -= 1

        def updateFrameless(self):
            """Configure frameless flags, DWM shadow, and window animation without backdrop writes."""
            stay_on_top = (
                Qt.WindowStaysOnTopHint
                if self.windowFlags() & Qt.WindowStaysOnTopHint
                else Qt.WindowType(0)
            )
            # Strip caption/system-menu Qt hints where possible. Qt 6.10+ may re-populate
            # some hints for Window|NoTitleBarBackgroundHint, so WS_SYSMENU is also cleared
            # on the effective HWND; this keeps addWindowAnimation's WS_CAPTION/MIN/MAX
            # styles from making DWM draw native caption buttons over sheet-of-glass.
            clear_mask = (
                Qt.WindowSystemMenuHint
                | Qt.WindowTitleHint
                | Qt.WindowMinMaxButtonsHint
                | Qt.WindowCloseButtonHint
            )
            if _USE_NO_TITLEBAR_BACKGROUND_HINT:
                # Qt 6.10+ Windows: use the baseline flag set
                # (Qt.Window | Qt.NoTitleBarBackgroundHint | stay_on_top). Never add
                # FramelessWindowHint here: combining it with NoTitleBarBackgroundHint
                # selects an opaque surface path and disables Mica/Acrylic compositing.
                # Caption-button ghosting is prevented at the Win32 style layer instead.
                clear_mask |= Qt.FramelessWindowHint
                fixed_flags = Qt.Window | Qt.NoTitleBarBackgroundHint | stay_on_top
            else:
                if hasattr(Qt, "NoTitleBarBackgroundHint"):
                    clear_mask |= Qt.NoTitleBarBackgroundHint
                fixed_flags = Qt.Window | Qt.FramelessWindowHint | stay_on_top

            self._nativeFramelessDepth += 1
            try:
                self.setWindowFlags((self.windowFlags() & ~clear_mask) | fixed_flags)

                # Ensure Qt creates the underlying QWindow before _initFrameless()
                # connects self.windowHandle().screenChanged (including offscreen tests).
                hwnd = self.winId()
            finally:
                self._nativeFramelessDepth -= 1

            if not is_offscreen_platform():
                self._applyNativeFramelessStyle(int(hwnd))

        def event(self, e):
            result = super().event(e)
            etype = e.type()
            if (
                etype in (QEvent.Type.WinIdChange, QEvent.Type.Show)
                and self._nativeFramelessDepth <= 0
                and not is_offscreen_platform()
            ):
                self._applyNativeFramelessStyle()
            return result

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
