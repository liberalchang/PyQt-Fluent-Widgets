# coding:utf-8
"""Tests for native Windows title-bar theme sync exposed by qfluentwidgets."""

import os
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtWidgets import QApplication, QDialog, QWidget

from qfluentwidgets import (
    Theme,
    applyNativeWindowFrameTheme,
    installNativeWindowFrameSync,
    setTheme,
    syncNativeWindowFrames,
)
from qfluentwidgets.common import theme_a11y


def _flush():
    app = QApplication.instance()
    if app is not None:
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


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
        with mock.patch("qfluentwidgets.common.theme_a11y.sync_native_window_frames") as sync_mock:
            setTheme(Theme.DARK, save=False)
            self.assertTrue(sync_mock.called)
        setTheme(Theme.LIGHT, save=False)


if __name__ == "__main__":
    unittest.main()
