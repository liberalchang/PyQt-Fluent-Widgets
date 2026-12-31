# coding:utf-8
"""Explicit real-Windows desktop pixel acceptance for window material + narrow MENU overlay.

Not part of the default test suites (it maps windows onto the desktop and briefly
activates its own windows to take ImageGrab screenshots). Run manually:

    $env:PYTHONPATH = <task-tree>
    $env:QT_QPA_PLATFORM = 'windows'
    python -B scripts/verify_material_desktop_pixels.py

Activation diagnostic (initial samples still determine acceptance):

    python -B scripts/verify_material_desktop_pixels.py --probe-activation

Fault-injection control (paint input forced opaque; checks must still fail):

    python -B scripts/verify_material_desktop_pixels.py --fault-opaque-panel

Exit codes:
    0  all pixel checks passed
    1  a pixel/material/overlay assertion failed
    2  environment unsatisfied (non-Windows, locked/unavailable desktop,
       system constraints, capture failure, or unable to activate our window)
"""
from __future__ import annotations

import argparse
import ctypes
import os
import sys
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

ENV_UNSATISFIED_EXIT = 2
WINDOW_W = 720
WINDOW_H = 520
ENV_FALLBACK_REASONS = frozenset(
    (
        "system_high_contrast",
        "transparency_disabled",
        "power_saver_active",
        "offscreen_platform",
        "unsupported_platform",
        "unsupported_windows_build",
    )
)


class EnvironmentUnsatisfied(RuntimeError):
    pass


class PixelCheckFailure(AssertionError):
    pass


def _require_windows_desktop():
    if sys.platform != "win32":
        raise EnvironmentUnsatisfied("not running on Windows")
    hdesk = ctypes.windll.user32.OpenInputDesktop(0, False, 0x0001)
    if not hdesk:
        raise EnvironmentUnsatisfied("input desktop is locked or unavailable (OpenInputDesktop=0)")
    ctypes.windll.user32.CloseDesktop(hdesk)


def _mean(samples):
    n = len(samples)
    if n == 0:
        raise PixelCheckFailure("empty sample region")
    return [sum(c[i] for c in samples) / n for i in range(3)]


def _mean_abs_delta(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / 3.0


def _fmt(v):
    return "(" + ", ".join(f"{x:.1f}" for x in v) + ")"


class _PixelSampler:
    """Maps widget-local logical coordinates to physical desktop pixels."""

    def __init__(self, win):
        import win32gui

        self.hwnd = int(win.winId())
        self.rect = tuple(int(v) for v in win32gui.GetWindowRect(self.hwnd))
        self.dpr = float(win.devicePixelRatioF() or 1.0)
        try:
            client_origin = win32gui.ClientToScreen(self.hwnd, (0, 0))
            self._offset = (
                int(client_origin[0]) - self.rect[0],
                int(client_origin[1]) - self.rect[1],
            )
        except Exception:
            self._offset = (0, 0)

    def grab(self):
        from PIL import ImageGrab

        try:
            img = ImageGrab.grab(bbox=self.rect, all_screens=True)
        except Exception as exc:
            raise EnvironmentUnsatisfied(f"ImageGrab failed: {exc}") from exc
        img = img.convert("RGB")
        exp_w = max(1, self.rect[2] - self.rect[0])
        exp_h = max(1, self.rect[3] - self.rect[1])
        if abs(img.width - exp_w) > 2 or abs(img.height - exp_h) > 2:
            raise EnvironmentUnsatisfied(
                f"screen grab size mismatch: got {img.size}, expected {(exp_w, exp_h)}"
            )
        return img

    def _xy(self, x, y):
        return int(round(self._offset[0] + x * self.dpr)), int(
            round(self._offset[1] + y * self.dpr)
        )

    def rect_mean(self, img, x0, y0, x1, y1, step=4):
        px0, py0 = self._xy(x0, y0)
        px1, py1 = self._xy(x1, y1)
        px0, py0 = max(0, min(img.width - 1, px0)), max(0, min(img.height - 1, py0))
        px1, py1 = max(px0 + 1, min(img.width, px1)), max(py0 + 1, min(img.height, py1))
        return _mean(
            [img.getpixel((px, py)) for py in range(py0, py1, step) for px in range(px0, px1, step)]
        )

    def point_mean(self, img, x, y, radius=1):
        px, py = self._xy(x, y)
        samples = []
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                samples.append(
                    img.getpixel(
                        (
                            max(0, min(img.width - 1, px + dx)),
                            max(0, min(img.height - 1, py + dy)),
                        )
                    )
                )
        return _mean(samples)


def _make_background_window():
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QLinearGradient, QPainter
    from PySide6.QtWidgets import QWidget

    class _BackdropWindow(QWidget):
        def __init__(self):
            super().__init__(None, Qt.Window | Qt.FramelessWindowHint)
            self.mode = 0

        def paintEvent(self, event):
            p = QPainter(self)
            grad = QLinearGradient(0, 0, self.width(), self.height())
            if self.mode == 0:
                grad.setColorAt(0.0, QColor(18, 64, 232))
                grad.setColorAt(0.5, QColor(24, 180, 210))
                grad.setColorAt(1.0, QColor(40, 90, 230))
            else:
                grad.setColorAt(0.0, QColor(245, 120, 20))
                grad.setColorAt(0.5, QColor(250, 205, 40))
                grad.setColorAt(1.0, QColor(235, 70, 30))
            p.fillRect(self.rect(), grad)
            p.end()

    win = _BackdropWindow()
    win.resize(WINDOW_W, WINDOW_H)
    return win


def _make_target_window(cls):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QPainter
    from PySide6.QtWidgets import QWidget
    from fluentkit import FluentIcon as FIF

    class _ColorBlock(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self._fillColor = QColor(255, 0, 0)
            self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        def setFillColor(self, color):
            if isinstance(color, (tuple, list)):
                self._fillColor = QColor(*color)
            else:
                self._fillColor = QColor(color)
            self.update()

        def paintEvent(self, event):
            p = QPainter(self)
            p.fillRect(self.rect(), self._fillColor)
            p.end()

    class _Page(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.left_block = _ColorBlock(self)  # wholly under the MENU panel
            self.right_block = _ColorBlock(self)  # uncovered page sanity block
            self.corner_block = _ColorBlock(self)  # deterministic contrast behind MENU top-right corner
            self.corner_block.setFillColor((0, 120, 255))

        def resizeEvent(self, event):
            super().resizeEvent(event)
            self.left_block.setGeometry(60, 160, 220, 180)
            self.right_block.setGeometry(560, 180, 100, 100)
            self.corner_block.setGeometry(250, 0, 120, 90)

        def set_block_color(self, color):
            for block in (self.left_block, self.right_block):
                block.setFillColor(color)

    win = cls(showReturnButton=False)
    win.setWindowTitle("")
    page = _Page()
    page.setObjectName(f"desktop_material_page_{id(win)}")
    win.addSubInterface(page, FIF.HOME, "Page")
    win.resize(WINDOW_W, WINDOW_H)
    return win, page


def _activate_foreground(hwnd):
    import win32api
    import win32con
    import win32gui
    import win32process

    target = int(hwnd)
    if win32gui.GetForegroundWindow() == target:
        return True
    for _ in range(3):
        fg_hwnd = win32gui.GetForegroundWindow()
        fg_thread = win32process.GetWindowThreadProcessId(fg_hwnd)[0] if fg_hwnd else 0
        cur_thread = win32api.GetCurrentThreadId()
        attached = False
        try:
            if fg_thread and fg_thread != cur_thread:
                try:
                    # pywin32 returns None on success and raises on failure.
                    win32process.AttachThreadInput(cur_thread, fg_thread, True)
                    attached = True
                except Exception:
                    attached = False
            win32gui.ShowWindow(target, win32con.SW_RESTORE)
            win32gui.SetWindowPos(
                target,
                win32con.HWND_TOPMOST,
                0,
                0,
                0,
                0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_SHOWWINDOW,
            )
            win32gui.BringWindowToTop(target)
            try:
                win32gui.SetForegroundWindow(target)
            except Exception:
                pass
            if win32gui.GetForegroundWindow() != target:
                try:
                    win32gui.SwitchToThisWindow(target, True)
                except Exception:
                    pass
        finally:
            if attached:
                try:
                    win32process.AttachThreadInput(cur_thread, fg_thread, False)
                except Exception as exc:
                    raise EnvironmentUnsatisfied(f"cannot detach input queues: {exc}") from exc
        time.sleep(0.12)
        if win32gui.GetForegroundWindow() == target:
            return True
    return win32gui.GetForegroundWindow() == target


def _ensure_foreground(hwnd):
    """Bring our window to foreground, then drop temporary topmost before sampling.

    Keep Z order consistent across runs. Topmost alone does not determine
    whether Windows composites the backdrop.
    """
    import win32con
    import win32gui

    target = int(hwnd)
    if not _activate_foreground(target):
        return False
    try:
        win32gui.SetWindowPos(
            target,
            win32con.HWND_NOTOPMOST,
            0,
            0,
            0,
            0,
            win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE,
        )
    except Exception:
        pass
    return win32gui.GetForegroundWindow() == target


def _pump(app, ms=180):
    from PySide6.QtTest import QTest

    QTest.qWait(ms)
    app.processEvents()


def _check(cond, msg):
    if not cond:
        raise PixelCheckFailure(msg)


def _read_dwm38(hwnd):
    v = ctypes.c_int(-1)
    hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(
        ctypes.c_void_p(int(hwnd)), 38, ctypes.byref(v), 4
    )
    return int(hr), int(v.value)


def _activation_trace(target):
    """Log native activation before and after foreground acquisition, without changing it."""
    from ctypes.wintypes import MSG

    import win32con
    import win32gui
    from PySide6.QtCore import QAbstractNativeEventFilter

    class ActivationTrace(QAbstractNativeEventFilter):
        def nativeEventFilter(self, event_type, message):
            if event_type == b"windows_generic_MSG":
                msg = MSG.from_address(int(message))
                if msg.message == win32con.WM_NCACTIVATE and msg.hWnd == target.internalWinId():
                    print(
                        f"  {type(target).__name__} WM_NCACTIVATE={int(bool(msg.wParam))} "
                        f"foreground={win32gui.GetForegroundWindow() == msg.hWnd}"
                    )
            return False

    return ActivationTrace()


def run_desktop_checks(fault_opaque_panel: bool = False, *, probe_activation: bool = False):
    import win32con
    import win32gui
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication

    from fluentkit.common.config import Theme
    from fluentkit.common.design_tokens import MaterialMode
    from fluentkit.common.style_sheet import setTheme
    from fluentkit.components.navigation import NavigationDisplayMode
    from fluentkit.components.widgets.views_windows import FilledFluentWindow
    from fluentkit.window.fluent_window import FluentWindow

    app = QApplication.instance() or QApplication(sys.argv)
    if app.platformName().lower() != "windows":
        raise EnvironmentUnsatisfied(f"QPA platform is {app.platformName()!r}, expected 'windows'")
    setTheme(Theme.LIGHT, save=False)

    results = []
    for cls in (FilledFluentWindow, FluentWindow):
        backdrop = _make_background_window()
        target, page = _make_target_window(cls)
        trace = _activation_trace(target) if probe_activation else None
        if trace is not None:
            app.installNativeEventFilter(trace)
        try:
            backdrop.move(120, 120)
            backdrop.show()
            target.move(120, 120)
            target.show()
            _pump(app, 250)
            target_hwnd = int(target.winId())
            rect = tuple(int(v) for v in win32gui.GetWindowRect(target_hwnd))
            # Extend the background window past the target edges so Windows does not
            # cull its painting as fully occluded (Acrylic samples this surface).
            margin = 40
            win32gui.SetWindowPos(
                int(backdrop.winId()),
                0,
                rect[0] - margin,
                rect[1] - margin,
                (rect[2] - rect[0]) + 2 * margin,
                (rect[3] - rect[1]) + 2 * margin,
                win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE,
            )

            panel = target.navigationInterface.panel
            panel.expand(useAni=False)
            if fault_opaque_panel:
                # Paint-input fault injection only; assertions stay identical.
                target.setProperty("fluentEffectsAllowed", False)
                panel.update()
            _pump(app, 220)
            _check(
                panel.displayMode == NavigationDisplayMode.MENU,
                f"expected MENU, got {panel.displayMode}",
            )

            if trace is not None:
                print(
                    f"  {cls.__name__} before foreground request: "
                    f"Qt_active={target.isActiveWindow()} "
                    f"foreground={win32gui.GetForegroundWindow() == target_hwnd}"
                )
            if not _ensure_foreground(target_hwnd):
                raise EnvironmentUnsatisfied(
                    "cannot activate test window to foreground "
                    f"(foreground hwnd={win32gui.GetForegroundWindow()}, target={target_hwnd})"
                )

            background_hwnd = int(backdrop.winId())

            def _place_background():
                win32gui.SetWindowPos(
                    background_hwnd, target_hwnd, 0, 0, 0, 0,
                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE,
                )

            _place_background()
            sampler = _PixelSampler(target)
            pw, ph = panel.width(), panel.height()
            panel_origin = panel.mapTo(target, QPoint(0, 0))
            # ROIs avoid text: empty title bar right of the 322px MENU, panel lower
            # blank area, and uncovered transparent content outside both blocks.
            rects = {
                "title": (350, 8, 490, 38),
                "content": (400, 350, 660, 450),
                "panel": (
                    panel_origin.x() + 100,
                    panel_origin.y() + max(120, ph - 120),
                    panel_origin.x() + min(pw - 30, 290),
                    panel_origin.y() + ph - 35,
                ),
            }
            ox, oy = panel_origin.x(), panel_origin.y()
            pts = {
                "seam": (ox + 48, oy + 220),
                "interior": (ox + 180, oy + 220),
                "left_block": (150, 250),
                "right_block": (610, 230),
                "corner": (ox + pw - 1, oy + 2),
                "outside_corner": (ox + pw + 14, oy + 2),
            }

            def _require_active(expected):
                if win32gui.GetForegroundWindow() != expected:
                    raise EnvironmentUnsatisfied("foreground changed during capture")
                if target.isActiveWindow() != (expected == target_hwnd):
                    raise EnvironmentUnsatisfied("Qt and Win32 disagree about window activation")
                if int(target.winId()) != target_hwnd:
                    raise EnvironmentUnsatisfied("target HWND changed during capture")

            def _capture_state(bg_mode, page_color, expected=target_hwnd):
                backdrop.mode = bg_mode
                backdrop.repaint()
                page.set_block_color(page_color)
                _pump(app, 200)
                # Never re-activate between the two samples of a single measurement.
                _require_active(expected)
                img = sampler.grab()
                _require_active(expected)
                state = {
                    name: sampler.rect_mean(img, *box) for name, box in rects.items()
                }
                for name, (x, y) in pts.items():
                    state[name] = sampler.point_mean(
                        img, x, y, radius=0 if name in ("corner", "outside_corner") else 1
                    )
                return state

            records = {}
            for material, expected_rb in (
                (MaterialMode.SOLID, 1),
                (MaterialMode.MICA, 2),
                (MaterialMode.ACRYLIC, 3),
            ):
                target.setMaterialMode(material)
                _pump(app, 220)
                ctrl = target.materialController()
                res = ctrl.result
                if material != MaterialMode.SOLID and not res.appliedToWindow:
                    if res.fallbackReason in ENV_FALLBACK_REASONS:
                        raise EnvironmentUnsatisfied(
                            f"native {material.value} fallback: {res.fallbackReason}"
                        )
                    raise PixelCheckFailure(
                        f"{cls.__name__}/{material.value}: appliedToWindow=False "
                        f"reason={res.fallbackReason!r} result={res}"
                    )
                _check(
                    res.effective == material,
                    f"{cls.__name__}/{material.value}: effective={res.effective}",
                )
                if material == MaterialMode.SOLID:
                    _check(not res.appliedToWindow, f"{cls.__name__}/solid: applied unexpectedly")
                else:
                    _check(
                        res.apiAccepted and res.readback == expected_rb,
                        f"{cls.__name__}/{material.value}: apiAccepted={res.apiAccepted} "
                        f"readback={res.readback}",
                    )
                    _check(
                        _read_dwm38(target_hwnd) == (0, expected_rb),
                        f"DWM attr38 mismatch: {_read_dwm38(target_hwnd)} expected {expected_rb}",
                    )

                # bg0 + red page, bg0 + green page (same background -> occlusion),
                # bg1 + green page (background change -> Acrylic vs Mica/SOLID).
                red = _capture_state(0, (255, 0, 0))
                green = _capture_state(0, (0, 255, 0))
                alt_bg = _capture_state(1, (0, 255, 0))

                _check(
                    _mean_abs_delta(red["seam"], red["interior"]) <= 3.0,
                    f"{cls.__name__}/{material.value}: x=48 seam differs from interior "
                    f"({_fmt(red['seam'])} vs {_fmt(red['interior'])})",
                )
                _check(
                    _mean_abs_delta(alt_bg["seam"], alt_bg["interior"]) <= 3.0,
                    f"{cls.__name__}/{material.value}: x=48 seam differs on alt background",
                )
                _check(
                    _mean_abs_delta(red["corner"], red["outside_corner"]) <= 12.0,
                    f"{cls.__name__}/{material.value}: rounded corner does not expose "
                    f"underlying surface ({_fmt(red['corner'])} vs {_fmt(red['outside_corner'])})",
                )
                _check(
                    _mean_abs_delta(red["interior"], red["corner"]) >= 1.5,
                    f"{cls.__name__}/{material.value}: top-right corner looks unrounded",
                )

                bleed = _mean_abs_delta(red["left_block"], green["left_block"])
                _check(
                    bleed <= 2.0,
                    f"{cls.__name__}/{material.value}: page content behind MENU bleeds through "
                    f"(delta={bleed:.2f})",
                )
                right_delta = _mean_abs_delta(red["right_block"], green["right_block"])
                _check(
                    right_delta >= 40.0
                    and _mean_abs_delta(red["right_block"], (255, 0, 0)) <= 3.0
                    and _mean_abs_delta(green["right_block"], (0, 255, 0)) <= 3.0,
                    f"{cls.__name__}/{material.value}: uncovered page update check failed "
                    f"(delta={right_delta:.2f})",
                )

                bg_delta = {
                    name: _mean_abs_delta(red[name], alt_bg[name])
                    for name in ("title", "content", "panel")
                }
                print(
                    f"  {cls.__name__}/{material.value}: "
                    + ", ".join(
                        f"{k}={_fmt(red[k])}" for k in ("title", "content", "panel")
                    )
                    + " | bg_delta "
                    + ", ".join(f"{k}={v:.2f}" for k, v in bg_delta.items())
                    + f" | bleed={bleed:.2f} right_delta={right_delta:.1f}"
                )
                if material == MaterialMode.ACRYLIC:
                    if probe_activation:
                        # Controlled observation only. Keep the original bg_delta for
                        # the pass/fail decision even if reactivation restores Acrylic.
                        for phase, hwnd in (("inactive", background_hwnd), ("reactivated", target_hwnd)):
                            win32gui.SetActiveWindow(hwnd)
                            _place_background()
                            _pump(app, 350)
                            _require_active(hwnd)
                            _check(panel.displayMode == NavigationDisplayMode.MENU, "MENU closed")
                            _check(_read_dwm38(target_hwnd) == (0, expected_rb), "DWM backdrop changed")
                            first = _capture_state(0, (0, 255, 0), hwnd)
                            second = _capture_state(1, (0, 255, 0), hwnd)
                            print(
                                f"  {cls.__name__}/{phase} Qt_active={target.isActiveWindow()} "
                                f"DWM38={expected_rb} title={_fmt(first['title'])} | bg_delta "
                                + ", ".join(
                                    f"{key}={_mean_abs_delta(first[key], second[key]):.2f}"
                                    for key in bg_delta
                                )
                            )
                    for name in ("title", "content", "panel"):
                        _check(
                            bg_delta[name] >= 2.0,
                            f"{cls.__name__}/acrylic {name} did not follow background behind "
                            f"window (delta={bg_delta[name]:.2f})",
                        )
                elif material == MaterialMode.MICA:
                    for name in ("title", "content", "panel"):
                        _check(
                            bg_delta[name] <= 2.0,
                            f"{cls.__name__}/mica {name} depended on window behind "
                            f"(delta={bg_delta[name]:.2f})",
                        )
                else:
                    for name in ("title", "content", "panel"):
                        _check(
                            bg_delta[name] <= 1.5,
                            f"{cls.__name__}/solid {name} changed with background "
                            f"(delta={bg_delta[name]:.2f})",
                        )
                records[material] = red
                results.append((cls.__name__, material.value, bg_delta, bleed, right_delta))

            solid_rec = records[MaterialMode.SOLID]
            for material in (MaterialMode.MICA, MaterialMode.ACRYLIC):
                rec = records[material]
                delta = max(
                    _mean_abs_delta(rec[name], solid_rec[name])
                    for name in ("title", "content", "panel")
                )
                _check(
                    delta >= 1.5,
                    f"{cls.__name__}/{material.value}: native material visually identical to "
                    f"SOLID (max delta={delta:.2f})",
                )
        finally:
            if trace is not None:
                app.removeNativeEventFilter(trace)
            try:
                target.close()
                target.deleteLater()
                backdrop.close()
                backdrop.deleteLater()
            except Exception:
                pass
            _pump(app, 120)

    _pump(app, 150)
    print("DESKTOP_PIXEL_ACCEPTANCE_OK")
    for row in results:
        print(
            "SUMMARY",
            row[0],
            row[1],
            {k: round(v, 2) for k, v in row[2].items()},
            f"bleed={row[3]:.2f}",
            f"content_delta={row[4]:.1f}",
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fault-opaque-panel",
        action="store_true",
        help="Inject an opaque-paint input only; all assertions remain identical and must fail.",
    )
    parser.add_argument(
        "--probe-activation", action="store_true",
        help="Measure Acrylic while inactive and reactivated without replacing the initial verdict.",
    )
    args = parser.parse_args(argv)
    try:
        _require_windows_desktop()
        run_desktop_checks(fault_opaque_panel=args.fault_opaque_panel, probe_activation=args.probe_activation)
    except EnvironmentUnsatisfied as exc:
        print(f"DESKTOP_ENV_UNSATISFIED: {exc}")
        return ENV_UNSATISFIED_EXIT
    except PixelCheckFailure as exc:
        print(f"DESKTOP_PIXEL_FAILURE: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
