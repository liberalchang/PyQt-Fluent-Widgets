# coding:utf-8
"""Tests for native Windows title-bar theme sync exposed by fluentkit."""

import os
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtWidgets import QApplication, QDialog, QWidget

from fluentkit import (
    Theme,
    applyNativeWindowFrameTheme,
    installNativeWindowFrameSync,
    setTheme,
    syncNativeWindowFrames,
)
from fluentkit.common import theme_a11y


def _flush():
    app = QApplication.instance()
    if app is not None:
        for _ in range(3):
            app.processEvents()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()


class _FakeHandleWidget(QWidget):
    """Deterministic stand-in for Qt's transient WinIdChange/close handle states."""

    def __init__(self, *, internal_hwnd=0, window_handle=None, fake_winid=999):
        super().__init__()
        self._internal_hwnd = int(internal_hwnd)
        self._fake_window_handle = window_handle
        self._fake_winid = int(fake_winid)
        self.winid_calls = 0

    def internalWinId(self):
        return self._internal_hwnd

    def windowHandle(self):
        return self._fake_window_handle

    def winId(self):
        self.winid_calls += 1
        return self._fake_winid


def _native_descendants(root):
    found = []
    for widget in root.findChildren(QWidget):
        try:
            hwnd = int(widget.internalWinId())
        except Exception:
            hwnd = 0
        if hwnd:
            found.append((widget.metaObject().className(), hwnd))
    return found


class TestNativeWindowFrameTheme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._old_filter = theme_a11y._native_frame_filter

    def tearDown(self):
        # Restore global filter state so tests do not leak into other suites.
        if theme_a11y._native_frame_filter is not None and theme_a11y._native_frame_filter is not self._old_filter:
            try:
                self.app.removeEventFilter(theme_a11y._native_frame_filter)
            except Exception:
                pass
            try:
                theme_a11y._native_frame_filter.deleteLater()
            except Exception:
                pass
        theme_a11y._native_frame_filter = self._old_filter
        setTheme(Theme.LIGHT, save=False)
        _flush()

    def test_public_exports_available(self):
        self.assertTrue(callable(applyNativeWindowFrameTheme))
        self.assertTrue(callable(syncNativeWindowFrames))
        self.assertTrue(callable(installNativeWindowFrameSync))

    def test_offscreen_platform_is_safe_noop(self):
        w = QWidget()
        w.show()
        _flush()
        try:
            self.assertFalse(theme_a11y.apply_native_window_frame_theme(w, True))
            self.assertEqual(theme_a11y.sync_native_window_frames(is_dark=True), 0)
            self.assertFalse(theme_a11y.install_native_frame_theme_sync(self.app))
        finally:
            w.close()
            w.deleteLater()
            _flush()

    def test_non_windows_platform_is_safe_noop(self):
        w = QWidget()
        w.show()
        _flush()
        try:
            with mock.patch.object(theme_a11y.sys, "platform", "linux"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "_call_dwm_set_window_attribute", return_value=0
            ) as dwm:
                with mock.patch.object(theme_a11y, "_request_dwm_dark_titlebar", return_value=True) as req:
                    self.assertFalse(theme_a11y.apply_native_window_frame_theme(w, True))
                    self.assertFalse(theme_a11y.apply_native_window_frame_theme(1234, True))
                    self.assertEqual(theme_a11y.sync_native_window_frames(is_dark=True), 0)
                    self.assertFalse(theme_a11y.install_native_frame_theme_sync(self.app))
                    req.assert_not_called()
                self.assertFalse(theme_a11y._request_dwm_dark_titlebar(4321, True))
                dwm.assert_not_called()
        finally:
            w.close()
            w.deleteLater()
            _flush()

    def test_dwm_attribute_falls_back_to_legacy_attribute(self):
        calls = []

        def fake_dwm(hwnd, attr, is_dark):
            calls.append((hwnd, attr, is_dark))
            return 1 if attr == 20 else 0

        with mock.patch.object(theme_a11y.sys, "platform", "win32"):
            with mock.patch.object(theme_a11y, "_call_dwm_set_window_attribute", side_effect=fake_dwm):
                self.assertTrue(theme_a11y._request_dwm_dark_titlebar(4321, True))
            self.assertEqual(calls[0], (4321, 20, True))
            self.assertEqual(calls[-1], (4321, 19, True))

            calls.clear()
            with mock.patch.object(theme_a11y, "_call_dwm_set_window_attribute", return_value=0) as m:
                self.assertTrue(theme_a11y._request_dwm_dark_titlebar(77, False))
            m.assert_called_once_with(77, 20, False)

    def test_apply_uses_top_level_hwnd_and_theme_default(self):
        win = QWidget()
        win.show()
        _flush()
        try:
            with mock.patch.object(theme_a11y.sys, "platform", "win32"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "_request_dwm_dark_titlebar", return_value=True
            ) as req:
                self.assertTrue(theme_a11y.apply_native_window_frame_theme(win, True))
                req.assert_called_with(int(win.winId()), True)

                self.assertTrue(theme_a11y.apply_native_window_frame_theme(win, False))
                req.assert_called_with(int(win.winId()), False)

                setTheme(Theme.DARK, save=False)
                req.reset_mock()
                self.assertTrue(theme_a11y.apply_native_window_frame_theme(win))
                req.assert_called_with(int(win.winId()), True)
        finally:
            win.close()
            win.deleteLater()
            _flush()

    def test_sync_skips_popup_and_tooltip_windows(self):
        win = QWidget()
        dlg = QDialog()
        tooltip = QWidget(None, Qt.ToolTip)
        popup = QWidget(None, Qt.Popup)
        try:
            with mock.patch.object(theme_a11y.sys, "platform", "win32"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "_request_dwm_dark_titlebar", return_value=True
            ) as req:
                theme_a11y.apply_native_window_frame_theme(win)
                theme_a11y.apply_native_window_frame_theme(dlg)
                theme_a11y.apply_native_window_frame_theme(tooltip)
                theme_a11y.apply_native_window_frame_theme(popup)
            called_hwnds = [c.args[0] for c in req.call_args_list]
            self.assertIn(int(win.winId()), called_hwnds)
            self.assertIn(int(dlg.winId()), called_hwnds)
            self.assertNotIn(int(tooltip.winId()), called_hwnds)
            self.assertNotIn(int(popup.winId()), called_hwnds)
        finally:
            for w in (win, dlg, tooltip, popup):
                w.deleteLater()
            _flush()

    def test_hidden_child_dialog_is_not_forced_native(self):
        win = QWidget()
        sibling = QWidget(win)
        child_dlg = QDialog(win)
        win.show()
        _flush()
        try:
            with mock.patch.object(theme_a11y.sys, "platform", "win32"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "_call_dwm_set_window_attribute", return_value=0
            ) as dwm:
                self.assertFalse(theme_a11y.apply_native_window_frame_theme(child_dlg, True))
                dwm.assert_not_called()
            self.assertIsNone(child_dlg.windowHandle())
            self.assertIsNone(sibling.windowHandle())
        finally:
            win.close()
            for w in (child_dlg, sibling, win):
                w.deleteLater()
            _flush()

    def test_event_filter_and_sync_call_apply(self):
        win = QWidget()
        win.show()
        _flush()
        try:
            captured = []
            with mock.patch.object(
                theme_a11y,
                "apply_native_window_frame_theme",
                side_effect=lambda w, *a, **k: captured.append(w) or True,
            ):
                filt = theme_a11y._NativeWindowFrameThemeFilter()
                filt.eventFilter(win, QEvent(QEvent.Type.Show))
                self.assertIn(win, captured)

            with mock.patch.object(theme_a11y.sys, "platform", "win32"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "sync_native_window_frames"
            ) as sync_mock, mock.patch.object(
                theme_a11y, "install_native_frame_theme_sync", return_value=True
            ) as inst_mock:
                ok = installNativeWindowFrameSync(self.app)
                self.assertTrue(ok)
                inst_mock.assert_called_once_with(self.app)
        finally:
            win.close()
            win.deleteLater()
            _flush()

    def test_set_theme_triggers_native_frame_sync(self):
        with mock.patch("fluentkit.common.theme_a11y.sync_native_window_frames") as sync_mock:
            setTheme(Theme.DARK, save=False)
            self.assertTrue(sync_mock.called)
        setTheme(Theme.LIGHT, save=False)

    def test_apply_does_not_force_winid_while_handle_is_destroying(self):
        stale = _FakeHandleWidget(window_handle=object())
        try:
            with mock.patch.object(theme_a11y.sys, "platform", "win32"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "_request_dwm_dark_titlebar", return_value=True
            ) as req:
                self.assertFalse(theme_a11y.apply_native_window_frame_theme(stale, True))
            self.assertEqual(stale.winid_calls, 0)
            req.assert_not_called()
        finally:
            stale.deleteLater()
            _flush()

    def test_apply_uses_created_internal_handle_without_winid(self):
        live = _FakeHandleWidget(internal_hwnd=4321, window_handle=object())
        try:
            with mock.patch.object(theme_a11y.sys, "platform", "win32"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "_request_dwm_dark_titlebar", return_value=True
            ) as req:
                self.assertTrue(theme_a11y.apply_native_window_frame_theme(live, False))
            self.assertEqual(live.winid_calls, 0)
            req.assert_called_once_with(4321, False)
        finally:
            live.deleteLater()
            _flush()

    def test_explicit_apply_still_creates_parentless_unshown_handle(self):
        top = _FakeHandleWidget(window_handle=None, fake_winid=777)
        try:
            with mock.patch.object(theme_a11y.sys, "platform", "win32"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "_request_dwm_dark_titlebar", return_value=True
            ) as req:
                self.assertTrue(theme_a11y.apply_native_window_frame_theme(top, True))
            self.assertEqual(top.winid_calls, 1)
            req.assert_called_once_with(777, True)
        finally:
            top.deleteLater()
            _flush()

    def test_event_filter_ignores_winid_change_and_show_without_live_handle(self):
        stale = _FakeHandleWidget(window_handle=object())
        try:
            with mock.patch.object(theme_a11y, "apply_native_window_frame_theme") as apply_mock:
                filt = theme_a11y._NativeWindowFrameThemeFilter()
                filt.eventFilter(stale, QEvent(QEvent.Type.WinIdChange))
                filt.eventFilter(stale, QEvent(QEvent.Type.Show))
            apply_mock.assert_not_called()
            self.assertEqual(stale.winid_calls, 0)
        finally:
            stale.deleteLater()
            _flush()

    def test_event_filter_handles_live_winid_change(self):
        win = QWidget()
        win.show()
        _flush()
        try:
            captured = []
            with mock.patch.object(
                theme_a11y,
                "apply_native_window_frame_theme",
                side_effect=lambda w, *a, **k: captured.append(w) or True,
            ):
                filt = theme_a11y._NativeWindowFrameThemeFilter()
                filt.eventFilter(win, QEvent(QEvent.Type.WinIdChange))
            self.assertEqual(captured, [win])
        finally:
            win.close()
            win.deleteLater()
            _flush()

    def test_sync_skips_uncreated_windows_without_forcing_winid(self):
        hidden = _FakeHandleWidget(window_handle=None, fake_winid=888)
        fake_app = mock.Mock()
        fake_app.platformName.return_value = "windows"
        fake_app.topLevelWidgets.return_value = [hidden]
        try:
            with mock.patch.object(theme_a11y.sys, "platform", "win32"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "_request_dwm_dark_titlebar", return_value=True
            ) as req:
                self.assertEqual(theme_a11y.sync_native_window_frames(fake_app, is_dark=True), 0)
            self.assertEqual(hidden.winid_calls, 0)
            req.assert_not_called()
        finally:
            hidden.deleteLater()
            _flush()

    def test_sync_applies_to_live_handles_only(self):
        live = _FakeHandleWidget(internal_hwnd=2468, window_handle=object())
        fake_app = mock.Mock()
        fake_app.platformName.return_value = "windows"
        fake_app.topLevelWidgets.return_value = [live]
        try:
            with mock.patch.object(theme_a11y.sys, "platform", "win32"), mock.patch.object(
                theme_a11y, "_is_offscreen_platform", return_value=False
            ), mock.patch.object(
                theme_a11y, "_request_dwm_dark_titlebar", return_value=True
            ) as req:
                self.assertEqual(theme_a11y.sync_native_window_frames(fake_app, is_dark=False), 1)
            self.assertEqual(live.winid_calls, 0)
            req.assert_called_once_with(2468, False)
        finally:
            live.deleteLater()
            _flush()

    def test_dwm_menu_does_not_force_winid_when_handle_destroying(self):
        from fluentkit.components.widgets.menu import DWMMenu

        menu = DWMMenu("lifecycle-menu")
        try:
            with mock.patch.object(menu.windowEffect, "addMenuShadowEffect") as add_shadow:
                menu.event(QEvent(QEvent.Type.WinIdChange))
            add_shadow.assert_not_called()
            self.assertEqual(int(menu.internalWinId()), 0)
        finally:
            menu.deleteLater()
            _flush()

    def test_dwm_menu_applies_shadow_to_live_handle(self):
        from fluentkit.components.widgets.menu import DWMMenu

        menu = DWMMenu("lifecycle-menu")
        try:
            hwnd = int(menu.winId())
            self.assertGreater(hwnd, 0)
            with mock.patch.object(menu.windowEffect, "addMenuShadowEffect") as add_shadow:
                menu.event(QEvent(QEvent.Type.WinIdChange))
            add_shadow.assert_called_once_with(hwnd)
        finally:
            menu.close()
            menu.deleteLater()
            _flush()

    def test_real_windows_dialog_close_does_not_promote_sibling_hwnds(self):
        if sys.platform != "win32" or str(self.app.platformName()).lower() != "windows":
            self.skipTest("requires real windows QPA platform")
        from fluentkit.common.icon import FluentIcon
        from fluentkit.window.fluent_window import FluentWindow

        win = FluentWindow()
        try:
            win.resize(720, 480)
            win.setMicaEffectEnabled(True)
            page = QWidget()
            page.setObjectName("dialog_hwnd_lifecycle_page")
            win.addSubInterface(page, FluentIcon.HOME, "Page")
            win.show()
            _flush()
            main_hwnd = int(win.internalWinId())
            self.assertGreater(main_hwnd, 0)
            before = _native_descendants(win)

            for parent in (win, page, None):
                for _ in range(2):
                    dlg = QDialog(parent)
                    dlg.setWindowTitle("dialog-hwnd-lifecycle")
                    dlg.show()
                    _flush()
                    dlg.close()
                    _flush()
                    dlg.show()
                    _flush()
                    dlg.close()
                    _flush()
                    dlg.deleteLater()
                    _flush()

            self.assertEqual(_native_descendants(win), before)
            self.assertEqual(int(win.internalWinId()), main_hwnd)
            self.assertTrue(theme_a11y.apply_native_window_frame_theme(win, True))
            self.assertTrue(theme_a11y.apply_native_window_frame_theme(win, False))
        finally:
            win.close()
            win.deleteLater()
            _flush()


if __name__ == "__main__":
    unittest.main()
