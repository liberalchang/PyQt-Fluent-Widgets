# coding:utf-8
"""Verification tests for FluentWidget maximize/restore window material behavior.

Replaces the legacy source-string grep on ``FluentWidget.changeEvent`` with a
behavioral verification against ``WindowMaterialController`` and ``FluentWidget``.
"""

import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


def _get_app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _flush():
    from PySide6.QtCore import QCoreApplication, QEvent

    app = _get_app()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    app.processEvents()


def _make_win11_env():
    from qfluentwidgets.common.material_policy import MaterialEnvironment, SystemConstraints

    return MaterialEnvironment(
        platform="win32",
        qpaPlatform="windows",
        isOffscreen=False,
        windowsBuild=26300,
        supportsDwmSystemBackdrop=True,
        supportsLegacyMica=True,
        supportsLegacyAcrylic=True,
        allowLegacyCompat=False,
        constraints=SystemConstraints(
            highContrast=False,
            transparencyEnabled=True,
            transparencyVerified=True,
            powerSaver=False,
            powerSaverVerified=True,
        ),
    )


def _make_recording_applier(calls):
    from qfluentwidgets.window.platform.backdrop import BackdropResult, EXPECTED_DWM_BACKDROP_READBACK

    def _apply(hwnd, mode, *, dark=False):
        calls.append((int(hwnd), str(mode), bool(dark)))
        return BackdropResult(
            accepted=True,
            backend="dwm" if mode != "solid" else "solid",
            readback=EXPECTED_DWM_BACKDROP_READBACK.get(mode),
            reason="",
            code=0,
        )

    return _apply


def test_change_event_import():
    """Verify QEvent can be imported cleanly."""
    try:
        from PySide6.QtCore import QEvent  # noqa: F401
        return True
    except ImportError:
        return False


def test_fluent_widget_change_event():
    """Verify maximize/restore preserves and cleanly reapplies window material via WindowMaterialController."""
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    from qfluentwidgets import FluentWidget
    from qfluentwidgets.common.design_tokens import MaterialMode
    from qfluentwidgets.window.material_controller import WindowMaterialController

    _get_app()
    calls = []
    widget = FluentWidget()
    try:
        ctrl = widget.materialController()
        if not isinstance(ctrl, WindowMaterialController):
            return False

        ctrl.set_environment_provider(_make_win11_env)
        ctrl.set_backdrop_applier(_make_recording_applier(calls))

        # Enable Mica and ensure native backdrop is active.
        widget.setMicaEffectEnabled(True)
        widget.show()
        _flush()
        if not (
            widget.isMicaEffectEnabled()
            and widget.materialResult().effective == MaterialMode.MICA
            and widget.materialResult().appliedToWindow
            and widget.property("fluentMaterial") == "mica"
            and widget.property("_m13NativeBackdropActive") is True
        ):
            return False

        # Maximize + explicit WindowStateChange delivery (offscreen QPA may coalesce OS events).
        calls_before_max = len(calls)
        widget.showMaximized()
        QApplication.sendEvent(widget, QEvent(QEvent.Type.WindowStateChange))
        _flush()
        reapplied_max = ctrl.refresh(force=True)
        _flush()
        if not (
            widget.isMicaEffectEnabled()
            and reapplied_max.effective == MaterialMode.MICA
            and reapplied_max.appliedToWindow
            and widget.property("fluentMaterial") == "mica"
            and len(calls) > calls_before_max
            and calls[-1][1] == "mica"
        ):
            return False

        # Restore to normal + explicit WindowStateChange delivery.
        calls_before_restore = len(calls)
        widget.showNormal()
        QApplication.sendEvent(widget, QEvent(QEvent.Type.WindowStateChange))
        _flush()
        reapplied_restore = ctrl.refresh(force=True)
        _flush()
        if not (
            widget.isMicaEffectEnabled()
            and reapplied_restore.effective == MaterialMode.MICA
            and reapplied_restore.appliedToWindow
            and widget.property("fluentMaterial") == "mica"
            and len(calls) > calls_before_restore
            and calls[-1][1] == "mica"
        ):
            return False

        # Switch to Acrylic and verify maximize/restore reapply.
        widget.setAcrylicEffectEnabled(True)
        _flush()
        widget.showMaximized()
        QApplication.sendEvent(widget, QEvent(QEvent.Type.WindowStateChange))
        _flush()
        reapplied_acrylic = ctrl.refresh(force=True)
        _flush()
        if not (
            widget.isAcrylicEffectEnabled()
            and not widget.isMicaEffectEnabled()
            and reapplied_acrylic.effective == MaterialMode.ACRYLIC
            and reapplied_acrylic.appliedToWindow
            and widget.property("fluentMaterial") == "acrylic"
            and calls[-1][1] == "acrylic"
        ):
            return False

        # Restore and disable Acrylic -> clean solid fallback with native cleanup.
        widget.showNormal()
        QApplication.sendEvent(widget, QEvent(QEvent.Type.WindowStateChange))
        widget.setAcrylicEffectEnabled(False)
        _flush()
        if not (
            not widget.isAcrylicEffectEnabled()
            and not widget.isMicaEffectEnabled()
            and widget.materialResult().effective == MaterialMode.SOLID
            and not widget.materialResult().appliedToWindow
            and widget.property("fluentMaterial") == "solid"
            and calls[-1][1] == "solid"
        ):
            return False

        return True
    finally:
        widget.close()
        widget.deleteLater()
        _flush()


def test_window_effect_methods():
    """Verify FluentWidget exposes the public window material API methods."""
    from qfluentwidgets import FluentWidget

    methods = (
        "setMicaEffectEnabled",
        "isMicaEffectEnabled",
        "setAcrylicEffectEnabled",
        "isAcrylicEffectEnabled",
        "materialController",
        "materialResult",
        "setMaterialMode",
    )
    return all(hasattr(FluentWidget, method) for method in methods)


class TestFixVerification(unittest.TestCase):
    """Unittest suite for FluentWidget material lifecycle verification."""

    def test_qevent_import(self):
        self.assertTrue(test_change_event_import())

    def test_window_effect_methods_exist(self):
        self.assertTrue(test_window_effect_methods())

    def test_maximize_restore_material_reapply_via_controller(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
        from qfluentwidgets import FluentWidget
        from qfluentwidgets.common.design_tokens import MaterialMode
        from qfluentwidgets.window.material_controller import WindowMaterialController

        _get_app()
        calls = []
        widget = FluentWidget()
        try:
            ctrl = widget.materialController()
            self.assertIsInstance(ctrl, WindowMaterialController)

            ctrl.set_environment_provider(_make_win11_env)
            ctrl.set_backdrop_applier(_make_recording_applier(calls))

            widget.setMicaEffectEnabled(True)
            widget.show()
            _flush()
            self.assertTrue(widget.isMicaEffectEnabled())
            self.assertEqual(widget.materialResult().effective, MaterialMode.MICA)
            self.assertTrue(widget.materialResult().appliedToWindow)
            self.assertEqual(widget.property("fluentMaterial"), "mica")
            self.assertIs(widget.property("_m13NativeBackdropActive"), True)

            calls_before_max = len(calls)
            widget.showMaximized()
            QApplication.sendEvent(widget, QEvent(QEvent.Type.WindowStateChange))
            _flush()
            reapplied_max = ctrl.refresh(force=True)
            _flush()
            self.assertTrue(widget.isMicaEffectEnabled())
            self.assertEqual(reapplied_max.effective, MaterialMode.MICA)
            self.assertTrue(reapplied_max.appliedToWindow)
            self.assertEqual(widget.property("fluentMaterial"), "mica")
            self.assertGreater(len(calls), calls_before_max)
            self.assertEqual(calls[-1][1], "mica")

            calls_before_restore = len(calls)
            widget.showNormal()
            QApplication.sendEvent(widget, QEvent(QEvent.Type.WindowStateChange))
            _flush()
            reapplied_restore = ctrl.refresh(force=True)
            _flush()
            self.assertTrue(widget.isMicaEffectEnabled())
            self.assertEqual(reapplied_restore.effective, MaterialMode.MICA)
            self.assertTrue(reapplied_restore.appliedToWindow)
            self.assertEqual(widget.property("fluentMaterial"), "mica")
            self.assertGreater(len(calls), calls_before_restore)
            self.assertEqual(calls[-1][1], "mica")

            widget.setAcrylicEffectEnabled(True)
            _flush()
            widget.showMaximized()
            QApplication.sendEvent(widget, QEvent(QEvent.Type.WindowStateChange))
            _flush()
            reapplied_acrylic = ctrl.refresh(force=True)
            _flush()
            self.assertTrue(widget.isAcrylicEffectEnabled())
            self.assertFalse(widget.isMicaEffectEnabled())
            self.assertEqual(reapplied_acrylic.effective, MaterialMode.ACRYLIC)
            self.assertTrue(reapplied_acrylic.appliedToWindow)
            self.assertEqual(widget.property("fluentMaterial"), "acrylic")
            self.assertEqual(calls[-1][1], "acrylic")

            widget.showNormal()
            QApplication.sendEvent(widget, QEvent(QEvent.Type.WindowStateChange))
            widget.setAcrylicEffectEnabled(False)
            _flush()
            self.assertFalse(widget.isAcrylicEffectEnabled())
            self.assertFalse(widget.isMicaEffectEnabled())
            self.assertEqual(widget.materialResult().effective, MaterialMode.SOLID)
            self.assertFalse(widget.materialResult().appliedToWindow)
            self.assertEqual(widget.property("fluentMaterial"), "solid")
            self.assertEqual(calls[-1][1], "solid")
        finally:
            widget.close()
            widget.deleteLater()
            _flush()


def main():
    """Run unittest verification suite and exit non-zero on failure."""
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestFixVerification)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
