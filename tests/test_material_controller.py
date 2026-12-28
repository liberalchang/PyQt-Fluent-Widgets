# coding:utf-8
"""Comprehensive regression tests for Phase 2 unified window material policy & controller."""

from dataclasses import dataclass
import gc
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import weakref

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from qfluentwidgets.common.config import QConfig, Theme, WindowEffect, qconfig
from qfluentwidgets.common.design_tokens import MaterialMode, designTokens, resetDesignTokens
from qfluentwidgets.common.material_policy import (
    MaterialEnvironment,
    MaterialPolicy,
    SystemConstraints,
    normalize_material_mode,
)
from qfluentwidgets.common.style_sheet import setTheme, setThemeColor
from qfluentwidgets.common.theme_a11y import (
    WindowMaterialApplyResult,
    apply_window_material_effect,
    restore_window_material_effect,
)
from qfluentwidgets.common.theme_draft import (
    ThemeDraft,
    apply_draft_global,
    apply_draft_to_widget,
    parse_draft_json,
)
from qfluentwidgets.window.fluent_window import FluentWidget
from qfluentwidgets.window.material_controller import (
    WindowMaterialController,
    active_controllers,
    controller_for,
)
from qfluentwidgets.window.platform.backdrop import (
    BackdropResult,
    EXPECTED_DWM_BACKDROP_READBACK,
    apply_native_backdrop,
    override_backdrop_applier,
)


def _flush(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()


def _win11_env(
    *,
    build: int = 26300,
    high_contrast: bool = False,
    transparency: bool = True,
    transparency_verified: bool = True,
    power_saver: bool = False,
    power_saver_verified: bool = True,
    is_offscreen: bool = False,
    platform: str = "win32",
    allow_legacy_compat: bool = False,
) -> MaterialEnvironment:
    return MaterialEnvironment(
        platform=platform,
        qpaPlatform="offscreen" if is_offscreen else "windows",
        isOffscreen=is_offscreen,
        windowsBuild=build,
        supportsDwmSystemBackdrop=(platform == "win32" and not is_offscreen and build >= 22621),
        supportsLegacyMica=(platform == "win32" and not is_offscreen and build >= 22000),
        supportsLegacyAcrylic=(platform == "win32" and not is_offscreen and build >= 17134),
        allowLegacyCompat=allow_legacy_compat,
        constraints=SystemConstraints(
            highContrast=high_contrast,
            transparencyEnabled=transparency,
            transparencyVerified=transparency_verified,
            powerSaver=power_saver,
            powerSaverVerified=power_saver_verified,
        ),
    )


@dataclass(frozen=True)
class _FakeNativeResult:
    accepted: bool
    backend: str
    readback: object
    reason: str
    code: int


class _FakeBackdropDriver:
    """In-memory stand-in matching qframelesswindow_liber.windows.backdrop contract."""

    def __init__(self, *, fail_modes=None):
        self.calls = []
        self.forgotten = []
        self.state_by_hwnd = {}
        self.fail_modes = set(fail_modes or ())

    def apply(self, hwnd: int, mode: str, *, dark: bool = False) -> _FakeNativeResult:
        self.calls.append((int(hwnd), mode, bool(dark)))
        if mode in self.fail_modes:
            cur = self.state_by_hwnd.get(int(hwnd), 1)
            return _FakeNativeResult(
                accepted=False,
                backend="dwm",
                readback=cur,
                reason=f"injected_fail:{mode}",
                code=-2147467259,
            )
        rb = EXPECTED_DWM_BACKDROP_READBACK[mode]
        self.state_by_hwnd[int(hwnd)] = rb
        return _FakeNativeResult(
            accepted=True,
            backend="dwm",
            readback=rb,
            reason="ok",
            code=0,
        )

    def forget(self, hwnd: int) -> None:
        self.forgotten.append(int(hwnd))
        self.state_by_hwnd.pop(int(hwnd), None)


class TestMaterialPolicyAndController(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT, save=False)
        setThemeColor("#009faa", save=False)
        qconfig._cfg.windowEffect.value = WindowEffect.MICA
        qconfig._cfg.windowMaterial.value = "auto"
        qconfig._cfg._windowMaterialExplicit = False
        _flush()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT, save=False)
        setThemeColor("#009faa", save=False)
        qconfig._cfg.windowEffect.value = WindowEffect.MICA
        qconfig._cfg.windowMaterial.value = "auto"
        qconfig._cfg._windowMaterialExplicit = False
        _flush()

    # ------------------------------------------------------------------
    # 1. Enum & pure policy precedence + system constraints
    # ------------------------------------------------------------------
    def test_enum_extensions_and_policy_precedence_and_constraints(self):
        self.assertEqual(MaterialMode.AUTO.value, "auto")
        self.assertEqual(MaterialMode.MICA_ALT.value, "mica_alt")
        self.assertEqual(normalize_material_mode("mica_alt"), MaterialMode.MICA_ALT)
        self.assertEqual(normalize_material_mode("auto"), MaterialMode.AUTO)
        self.assertEqual(normalize_material_mode(WindowEffect.DISABLE), MaterialMode.SOLID)

        env = _win11_env()

        # Default designTokens (SOLID, not explicit) MUST NOT override legacy qconfig.windowEffect=MICA
        dec_default = MaterialPolicy.resolve(env=env)
        self.assertEqual(dec_default.effective, MaterialMode.MICA)
        self.assertEqual(dec_default.source, "legacy_config")

        # Explicit global SOLID overrides legacy qconfig.windowEffect=MICA
        designTokens.setMaterialMode(MaterialMode.SOLID)
        self.assertTrue(designTokens.hasExplicitMaterialMode())
        dec_explicit_solid = MaterialPolicy.resolve(env=env)
        self.assertEqual(dec_explicit_solid.effective, MaterialMode.SOLID)
        self.assertEqual(dec_explicit_solid.source, "global_tokens")

        # Window explicit request overrides explicit global SOLID
        dec_win = MaterialPolicy.resolve(window_request=MaterialMode.MICA_ALT, env=env)
        self.assertEqual(dec_win.effective, MaterialMode.MICA_ALT)
        self.assertEqual(dec_win.nativeMode, "mica_alt")
        self.assertEqual(dec_win.source, "window")

        # Designer preview overrides window request
        dec_prev = MaterialPolicy.resolve(
            preview_request=MaterialMode.ACRYLIC,
            window_request=MaterialMode.MICA_ALT,
            env=env,
        )
        self.assertEqual(dec_prev.effective, MaterialMode.ACRYLIC)
        self.assertEqual(dec_prev.source, "preview")

        # AUTO resolves by window role
        designTokens.setMaterialMode(MaterialMode.AUTO)
        self.assertEqual(MaterialPolicy.resolve(window_role="main", env=env).effective, MaterialMode.MICA)
        self.assertEqual(MaterialPolicy.resolve(window_role="tabbed", env=env).effective, MaterialMode.MICA_ALT)
        self.assertEqual(MaterialPolicy.resolve(window_role="transient", env=env).effective, MaterialMode.ACRYLIC)
        self.assertEqual(MaterialPolicy.resolve(window_role="canvas", env=env).effective, MaterialMode.SOLID)

        # System constraints take highest precedence
        dec_hc = MaterialPolicy.resolve(
            preview_request=MaterialMode.ACRYLIC,
            env=_win11_env(high_contrast=True),
        )
        self.assertEqual(dec_hc.effective, MaterialMode.HIGH_CONTRAST)
        self.assertEqual(dec_hc.nativeMode, "solid")
        self.assertEqual(dec_hc.fallbackReason, "system_high_contrast")

        dec_trans = MaterialPolicy.resolve(
            window_request=MaterialMode.MICA,
            env=_win11_env(transparency=False),
        )
        self.assertEqual(dec_trans.effective, MaterialMode.SOLID)
        self.assertEqual(dec_trans.fallbackReason, "transparency_disabled")

        dec_saver = MaterialPolicy.resolve(
            window_request=MaterialMode.MICA,
            env=_win11_env(power_saver=True),
        )
        self.assertEqual(dec_saver.effective, MaterialMode.SOLID)
        self.assertEqual(dec_saver.fallbackReason, "power_saver_active")

        dec_off = MaterialPolicy.resolve(
            window_request=MaterialMode.MICA,
            env=_win11_env(is_offscreen=True),
        )
        self.assertEqual(dec_off.effective, MaterialMode.SOLID)
        self.assertEqual(dec_off.fallbackReason, "offscreen_platform")

        dec_linux = MaterialPolicy.resolve(
            window_request=MaterialMode.MICA,
            env=_win11_env(platform="linux", build=0),
        )
        self.assertEqual(dec_linux.effective, MaterialMode.SOLID)
        self.assertEqual(dec_linux.fallbackReason, "unsupported_platform")

        # Win11 22000-22620 without compat opt-in -> safe solid fallback (22523 is not a formal threshold)
        dec_22523 = MaterialPolicy.resolve(
            window_request=MaterialMode.MICA,
            env=_win11_env(build=22523, allow_legacy_compat=False),
        )
        self.assertEqual(dec_22523.effective, MaterialMode.SOLID)
        self.assertEqual(dec_22523.fallbackReason, "unsupported_windows_build")

        # Win10 defaults to solid
        dec_win10 = MaterialPolicy.resolve(
            window_request=MaterialMode.ACRYLIC,
            env=_win11_env(build=19045, allow_legacy_compat=False),
        )
        self.assertEqual(dec_win10.effective, MaterialMode.SOLID)
        self.assertEqual(dec_win10.fallbackReason, "win10_default_solid")

    # ------------------------------------------------------------------
    # 2. Config migration & ThemeDraft saveConfig=False vs True boundary
    # ------------------------------------------------------------------
    def test_config_migration_mirroring_and_draft_save_boundary(self):
        orig_file = qconfig._cfg.file
        try:
            with tempfile.TemporaryDirectory(prefix="fl_ctrl_cfg_") as tmp:
                # (a) Old config with only WindowEffect migrates without writing disk
                old_path = Path(tmp) / "legacy.json"
                old_raw = json.dumps({"QFluentWidgets": {"WindowEffect": "Acrylic"}}, indent=2)
                old_path.write_text(old_raw, encoding="utf-8")
                qconfig.load(old_path)
                self.assertFalse(qconfig.hasExplicitWindowMaterial())
                self.assertEqual(qconfig.get(qconfig.windowEffect), WindowEffect.ACRYLIC)
                self.assertEqual(qconfig.get(qconfig.windowMaterial), "acrylic")
                self.assertEqual(old_path.read_text(encoding="utf-8"), old_raw)

                # (b) saveConfig=False commits session runtime ONLY; saving another setting must NOT persist material
                cfg_path = Path(tmp) / "session_only.json"
                qconfig._cfg.file = cfg_path
                qconfig.set(qconfig.windowMaterial, "mica", save=True)
                saved_before = json.loads(cfg_path.read_text(encoding="utf-8"))
                self.assertEqual(saved_before["QFluentWidgets"]["WindowMaterial"], "mica")
                self.assertEqual(saved_before["QFluentWidgets"]["WindowEffect"], "Mica")

                apply_draft_global(ThemeDraft(materialMode="acrylic"), saveConfig=False)
                self.assertEqual(designTokens.materialMode(), MaterialMode.ACRYLIC)
                # Mutate & save an unrelated setting
                qconfig.set(qconfig.themeColor, QColor("#0078D4"), save=True)
                saved_after_other = json.loads(cfg_path.read_text(encoding="utf-8"))
                self.assertEqual(saved_after_other["QFluentWidgets"]["WindowMaterial"], "mica")
                self.assertEqual(saved_after_other["QFluentWidgets"]["WindowEffect"], "Mica")

                # (c) saveConfig=True writes BOTH WindowMaterial and mirrored legacy WindowEffect (mica_alt -> Mica)
                apply_draft_global(ThemeDraft(materialMode="mica_alt"), saveConfig=True)
                saved_alt = json.loads(cfg_path.read_text(encoding="utf-8"))
                self.assertEqual(saved_alt["QFluentWidgets"]["WindowMaterial"], "mica_alt")
                self.assertEqual(saved_alt["QFluentWidgets"]["WindowEffect"], "Mica")

                # (d) Reloading new config preserves mica_alt over mirrored Mica
                qconfig.load(cfg_path)
                self.assertTrue(qconfig.hasExplicitWindowMaterial())
                self.assertEqual(qconfig.get(qconfig.windowMaterial), "mica_alt")
                dec = MaterialPolicy.resolve(
                    global_token_explicit=False,
                    env=_win11_env(),
                )
                self.assertEqual(dec.effective, MaterialMode.MICA_ALT)
                self.assertEqual(dec.source, "global_config")

                # (e) Explicit save of solid mirrors WindowEffect.Disable
                apply_draft_global(ThemeDraft(materialMode="solid"), saveConfig=True)
                saved_solid = json.loads(cfg_path.read_text(encoding="utf-8"))
                self.assertEqual(saved_solid["QFluentWidgets"]["WindowMaterial"], "solid")
                self.assertEqual(saved_solid["QFluentWidgets"]["WindowEffect"], "Disable")

                # (f) Old draft missing materialMode keeps inheriting current material
                old_draft, issues = parse_draft_json(json.dumps({"schemaVersion": 1, "density": "compact"}))
                self.assertIsNotNone(old_draft)
                self.assertEqual([i for i in issues if i.severity == "error"], [])
                self.assertIsNone(old_draft.materialMode)
                resetDesignTokens()
                apply_draft_global(old_draft, saveConfig=False)
                self.assertFalse(designTokens.hasExplicitMaterialMode())
        finally:
            qconfig._cfg.file = orig_file

    # ------------------------------------------------------------------
    # 3. Local preview subtree isolation (does not affect top-level host)
    # ------------------------------------------------------------------
    def test_local_draft_preview_does_not_mutate_top_level_host(self):
        driver = _FakeBackdropDriver()
        host = QWidget()
        child_preview = QWidget(host)
        ctrl = controller_for(host, env_provider=_win11_env, backdrop_applier=driver.apply)
        ctrl.set_request(MaterialMode.SOLID)
        self.assertEqual(host.property("fluentMaterial"), "solid")

        apply_draft_to_widget(child_preview, ThemeDraft(materialMode="acrylic"))
        _flush()
        # Subtree sees acrylic, but top-level window remains solid
        self.assertEqual(designTokens.resolveMaterialMode(child_preview), MaterialMode.ACRYLIC)
        self.assertEqual(host.property("fluentMaterial"), "solid")
        self.assertEqual(ctrl.result.effective, MaterialMode.SOLID)
        host.deleteLater()
        _flush()

    # ------------------------------------------------------------------
    # 4. Simulated native failure, honest reporting & old getters
    # ------------------------------------------------------------------
    def test_simulated_native_failure_and_legacy_getters_and_partial_revoke(self):
        driver = _FakeBackdropDriver(fail_modes={"mica"})
        with override_backdrop_applier(driver.apply, forgetter=driver.forget):
            w = FluentWidget()
            ctrl = controller_for(w)
            ctrl.set_environment_provider(_win11_env)
            w.show()
            _flush()

            # Requesting Mica when native fails MUST fall back honestly to SOLID
            w.setMicaEffectEnabled(True)
            _flush()
            res = ctrl.result
            self.assertEqual(res.requested, MaterialMode.MICA)
            self.assertEqual(res.effective, MaterialMode.SOLID)
            self.assertFalse(res.appliedToWindow)
            self.assertFalse(res.apiAccepted)
            self.assertEqual(res.status, "solid_fallback")
            self.assertEqual(res.fallbackReason, "injected_fail:mica")
            self.assertEqual(w.property("fluentMaterial"), "solid")
            self.assertFalse(w.isMicaEffectEnabled())
            self.assertFalse(w.isAcrylicEffectEnabled())

            # Acrylic succeeds -> honest getter + readback + verified status
            w.setAcrylicEffectEnabled(True)
            _flush()
            self.assertTrue(w.isAcrylicEffectEnabled())
            self.assertFalse(w.isMicaEffectEnabled())
            self.assertTrue(ctrl.result.apiAccepted)
            self.assertEqual(ctrl.result.readback, 3)
            self.assertEqual(ctrl.result.status, "verified")
            self.assertEqual(w.property("fluentMaterial"), "acrylic")

            # Revoking Mica while Acrylic is active MUST NOT disable Acrylic
            w.setMicaEffectEnabled(False)
            _flush()
            self.assertTrue(w.isAcrylicEffectEnabled())
            self.assertEqual(w.property("fluentMaterial"), "acrylic")

            # Allow Mica again -> Mica Alt sets mica_alt & readback 4
            driver.fail_modes.clear()
            w.setMicaEffectEnabled(True, isAlt=True)
            _flush()
            self.assertTrue(w.isMicaEffectEnabled())
            self.assertFalse(w.isAcrylicEffectEnabled())
            self.assertEqual(ctrl.result.effective, MaterialMode.MICA_ALT)
            self.assertEqual(ctrl.result.readback, 4)
            self.assertEqual(w.property("fluentMaterial"), "mica_alt")

            # Revoking Acrylic while Mica Alt is active MUST NOT disable Mica Alt
            w.setAcrylicEffectEnabled(False)
            _flush()
            self.assertTrue(w.isMicaEffectEnabled())
            self.assertEqual(w.property("fluentMaterial"), "mica_alt")

            # Disable clears everything cleanly in one step
            w.setWindowEffect(WindowEffect.DISABLE)
            _flush()
            self.assertFalse(w.isMicaEffectEnabled())
            self.assertFalse(w.isAcrylicEffectEnabled())
            self.assertEqual(ctrl.result.effective, MaterialMode.SOLID)
            self.assertEqual(ctrl.result.readback, 1)
            self.assertEqual(w.property("fluentMaterial"), "solid")

            w.close()
            w.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 5. Startup immediate disable + 1 second wait (no bounce / OpenGL / resize)
    # ------------------------------------------------------------------
    def test_startup_immediate_disable_stays_solid_for_one_second_no_opengl_or_resize(self):
        driver = _FakeBackdropDriver()
        with override_backdrop_applier(driver.apply, forgetter=driver.forget):
            w = FluentWidget()
            ctrl = controller_for(w)
            ctrl.set_environment_provider(_win11_env)
            w.resize(640, 420)
            w.show()
            _flush()

            # No implicit hidden OpenGL widget created
            self.assertIsNone(w._windowEffectFixWidget)
            opengl_children = [
                c for c in w.findChildren(QWidget)
                if "OpenGL" in c.metaObject().className()
            ]
            self.assertEqual(opengl_children, [])

            # Immediately disable right after startup
            w.setWindowEffect(WindowEffect.DISABLE)
            _flush()
            width_after_disable = w.width()
            self.assertFalse(w.isMicaEffectEnabled())
            self.assertFalse(w.isAcrylicEffectEnabled())
            self.assertEqual(w.property("fluentMaterial"), "solid")

            # Wait over 1 second: must NOT bounce back to Mica or mutate width by 1px
            QTest.qWait(1050)
            _flush()
            self.assertFalse(w.isMicaEffectEnabled())
            self.assertFalse(w.isAcrylicEffectEnabled())
            self.assertEqual(w.property("fluentMaterial"), "solid")
            self.assertEqual(w.width(), width_after_disable)
            self.assertEqual(ctrl.result.effective, MaterialMode.SOLID)
            self.assertEqual(driver.state_by_hwnd.get(int(w.winId())), 1)

            w.close()
            w.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 6. Cross-window isolation, plain QWidget solid/HC, M13 delegation
    # ------------------------------------------------------------------
    def test_cross_window_isolation_plain_qwidget_and_m13_delegation(self):
        driver = _FakeBackdropDriver()
        with override_backdrop_applier(driver.apply, forgetter=driver.forget):
            w1 = FluentWidget()
            w2 = QWidget()
            c1 = controller_for(w1)
            c2 = controller_for(w2)
            c1.set_environment_provider(_win11_env)
            c2.set_environment_provider(_win11_env)
            w1.show()
            w2.show()
            _flush()

            # Both inherit default legacy MICA initially
            self.assertEqual(w1.property("fluentMaterial"), "mica")
            self.assertEqual(w2.property("fluentMaterial"), "mica")

            # Window-specific request on w1 does not alter w2
            c1.set_request(MaterialMode.ACRYLIC)
            _flush()
            self.assertEqual(w1.property("fluentMaterial"), "acrylic")
            self.assertEqual(w2.property("fluentMaterial"), "mica")

            # Preview on w2 overrides w2 only, and clearing preview restores global
            c2.set_preview_request(MaterialMode.MICA_ALT)
            _flush()
            self.assertEqual(w2.property("fluentMaterial"), "mica_alt")
            self.assertEqual(w1.property("fluentMaterial"), "acrylic")

            designTokens.setMaterialMode(MaterialMode.SOLID)
            _flush()
            # w1 keeps explicit window request; w2 still holds preview until cleared
            self.assertEqual(w1.property("fluentMaterial"), "acrylic")
            self.assertEqual(w2.property("fluentMaterial"), "mica_alt")

            c2.set_preview_request(None)
            _flush()
            # w2 immediately restores current global SOLID and clears translucent attr
            self.assertEqual(w2.property("fluentMaterial"), "solid")
            self.assertFalse(w2.testAttribute(Qt.WA_TranslucentBackground))

            # Plain QWidget M13 delegation -> MICA -> HIGH_CONTRAST -> SOLID
            r_mica = apply_window_material_effect(w2, MaterialMode.MICA, is_dark=True)
            self.assertTrue(r_mica.appliedToWindow)
            self.assertTrue(r_mica.apiAccepted)
            self.assertEqual(r_mica.readback, 2)
            self.assertEqual(r_mica.status, "verified")
            self.assertTrue(w2.testAttribute(Qt.WA_TranslucentBackground))

            r_hc = apply_window_material_effect(w2, MaterialMode.HIGH_CONTRAST, is_dark=False)
            self.assertFalse(r_hc.appliedToWindow)
            self.assertEqual(r_hc.effective, MaterialMode.HIGH_CONTRAST)
            self.assertEqual(r_hc.status, "high_contrast")
            self.assertEqual(w2.property("fluentMaterial"), "high_contrast")
            self.assertFalse(w2.testAttribute(Qt.WA_TranslucentBackground))
            self.assertEqual(driver.state_by_hwnd.get(int(w2.winId())), 1)

            r_rest = restore_window_material_effect(w2, MaterialMode.SOLID, is_dark=False)
            self.assertEqual(r_rest.effective, MaterialMode.SOLID)
            self.assertEqual(w2.property("fluentMaterial"), "solid")

            # Returning w1 to inherit (None) follows global SOLID
            c1.set_request(None)
            _flush()
            self.assertEqual(w1.property("fluentMaterial"), "solid")

            w1.close()
            w2.close()
            w1.deleteLater()
            w2.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 7. Show, WinIdChange (no recursion + forget_hwnd), ThemeChange, Destroy/weakref
    # ------------------------------------------------------------------
    def test_lifecycle_waiting_handle_winid_change_no_recursion_theme_and_gc(self):
        driver = _FakeBackdropDriver()
        events = []

        with override_backdrop_applier(driver.apply, forgetter=driver.forget):
            w = QWidget()
            ctrl = controller_for(w, env_provider=_win11_env, backdrop_applier=driver.apply)
            ctrl.set_backdrop_applier(driver.apply, forgetter=driver.forget)
            ctrl.resultChanged.connect(lambda r: events.append((r.effective.value, r.status, r.generation)))

            # Before show(), setting MICA must NOT force native handle creation
            ctrl.set_request(MaterialMode.MICA)
            self.assertFalse(w.testAttribute(Qt.WA_WState_Created))
            self.assertEqual(ctrl.result.status, "waiting_handle")
            self.assertEqual(w.property("fluentMaterial"), "solid")

            # Show creates handle and automatically applies MICA
            w.show()
            _flush()
            hwnd1 = int(w.winId())
            self.assertTrue(ctrl.result.appliedToWindow)
            self.assertEqual(ctrl.result.effective, MaterialMode.MICA)
            self.assertEqual(w.property("fluentMaterial"), "mica")
            gen1 = ctrl.handle_generation

            # Theme switch re-applies with dark=True
            driver.calls.clear()
            setTheme(Theme.DARK, save=False)
            _flush()
            self.assertTrue(any(c == (hwnd1, "mica", True) for c in driver.calls), driver.calls)

            # Simulate WinIdChange to a new HWND without recursion, forgetting old hwnd
            fake_hwnd2 = hwnd1 + 12345
            with mock.patch.object(w, "internalWinId", return_value=fake_hwnd2):
                QCoreApplication.sendEvent(w, QEvent(QEvent.Type.WinIdChange))
                _flush()
            self.assertGreater(ctrl.handle_generation, gen1)
            self.assertIn(hwnd1, driver.forgotten)
            self.assertTrue(any(c[0] == fake_hwnd2 and c[1] == "mica" for c in driver.calls))

            # Verify no strong reference retained by controller registry and forget_hwnd on destroy
            w_ref = weakref.ref(w)
            ctrl_ref = weakref.ref(ctrl)
            w.close()
            w.deleteLater()
            del ctrl
            del w
            _flush()
            gc.collect()
            self.assertIn(fake_hwnd2, driver.forgotten)
            self.assertIsNone(w_ref())
            self.assertIsNone(ctrl_ref())

            # Global theme/material changes after destroy must not touch destroyed hwnd
            calls_after = len(driver.calls)
            setTheme(Theme.LIGHT, save=False)
            designTokens.setMaterialMode(MaterialMode.ACRYLIC)
            _flush()
            self.assertEqual(len(driver.calls), calls_after)

    # ------------------------------------------------------------------
    # 8. FramelessWindow no-effect base class check
    # ------------------------------------------------------------------
    @unittest.skipUnless(sys.platform == "win32", "Windows frameless base check")
    def test_frameless_window_uses_effect_free_base_class(self):
        from qframelesswindow_liber import AcrylicWindow
        from qfluentwidgets.components.widgets.frameless_window import FramelessWindow

        self.assertFalse(issubclass(FramelessWindow, AcrylicWindow))
        self.assertTrue(hasattr(FramelessWindow, "nativeEvent"))
        self.assertTrue(hasattr(FramelessWindow, "updateFrameless"))

    # ------------------------------------------------------------------
    # 9. Real Win11 DWM backdrop integration (subprocess with windows QPA)
    # ------------------------------------------------------------------
    @unittest.skipUnless(
        sys.platform == "win32" and sys.getwindowsversion().build >= 22621,
        "Requires Windows 11 Build >= 22621 for real DWM_SYSTEMBACKDROP_TYPE readback",
    )
    def test_real_windows_native_backdrop_readback_and_one_second_stability(self):
        script = r"""
import ctypes, os, sys
import qfluentwidgets, qframelesswindow_liber
from qframelesswindow_liber.windows import backdrop as native_backdrop
from qframelesswindow_liber.windows.window_effect import WindowsWindowEffect

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication([])
assert app.platformName().lower() == "windows", app.platformName()

from qfluentwidgets.common.config import WindowEffect, Theme
from qfluentwidgets.common.design_tokens import MaterialMode
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.common.theme_a11y import apply_window_material_effect
from qfluentwidgets.window.fluent_window import FluentWidget
from qfluentwidgets.window.material_controller import controller_for

fn_get = ctypes.windll.dwmapi.DwmGetWindowAttribute
def read_dwm38(w):
    v = ctypes.c_int(-1)
    hr = fn_get(ctypes.c_void_p(int(w.winId())), 38, ctypes.byref(v), 4)
    return (int(hr), int(v.value))

# Verify constructor does NOT invoke setAcrylicEffect
acrylic_ctor_calls = []
orig_acrylic = WindowsWindowEffect.setAcrylicEffect
def spy_acrylic(self, *a, **kw):
    acrylic_ctor_calls.append(a)
    return orig_acrylic(self, *a, **kw)
WindowsWindowEffect.setAcrylicEffect = spy_acrylic

w = FluentWidget()
assert acrylic_ctor_calls == [], f"Unexpected constructor acrylic calls: {acrylic_ctor_calls}"
assert w._windowEffectFixWidget is None
w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(600, 400)
w.show()
app.processEvents()

ctrl = controller_for(w)
# Skip strict readback assertion if host transparency/HC disabled; check policy honesty instead
if ctrl.result.fallbackReason in ("system_high_contrast", "transparency_disabled", "power_saver_active"):
    assert ctrl.result.effective in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST)
    print("REAL_WIN_CONSTRAINED_OK", ctrl.result.fallbackReason)
else:
    w.setWindowEffect(WindowEffect.MICA)
    app.processEvents()
    assert w.isMicaEffectEnabled(), ctrl.result
    assert read_dwm38(w) == (0, 2), read_dwm38(w)
    assert w.property("fluentMaterial") == "mica"

    ctrl.set_request(MaterialMode.MICA_ALT)
    app.processEvents()
    assert w.isMicaEffectEnabled(), ctrl.result
    assert read_dwm38(w) == (0, 4), read_dwm38(w)
    assert w.property("fluentMaterial") == "mica_alt"

    w.setWindowEffect(WindowEffect.ACRYLIC)
    app.processEvents()
    assert w.isAcrylicEffectEnabled(), ctrl.result
    assert not w.isMicaEffectEnabled()
    assert read_dwm38(w) == (0, 3), read_dwm38(w)
    assert w.property("fluentMaterial") == "acrylic"

    w.setWindowEffect(WindowEffect.DISABLE)
    app.processEvents()
    assert not w.isMicaEffectEnabled()
    assert not w.isAcrylicEffectEnabled()
    assert read_dwm38(w) == (0, 1), read_dwm38(w)
    assert w.property("fluentMaterial") == "solid"

    # Wait 1 full second and verify no delayed rebound or 1px resize
    width0 = w.width()
    QTest.qWait(1050)
    app.processEvents()
    assert not w.isMicaEffectEnabled()
    assert not w.isAcrylicEffectEnabled()
    assert read_dwm38(w) == (0, 1), read_dwm38(w)
    assert w.width() == width0

    # Plain QWidget M13 delegation 2 -> 4 -> 3 -> 1 -> high_contrast(1)
    t = QWidget()
    t.setAttribute(Qt.WA_DontShowOnScreen, True)
    r1 = apply_window_material_effect(t, MaterialMode.MICA, is_dark=False)
    assert r1.appliedToWindow and r1.apiAccepted and read_dwm38(t) == (0, 2), (r1, read_dwm38(t))
    r2 = apply_window_material_effect(t, MaterialMode.MICA_ALT, is_dark=True)
    assert r2.appliedToWindow and r2.apiAccepted and read_dwm38(t) == (0, 4), (r2, read_dwm38(t))
    r3 = apply_window_material_effect(t, MaterialMode.ACRYLIC, is_dark=True)
    assert r3.appliedToWindow and r3.apiAccepted and read_dwm38(t) == (0, 3), (r3, read_dwm38(t))
    r4 = apply_window_material_effect(t, MaterialMode.SOLID, is_dark=False)
    assert not r4.appliedToWindow and r4.apiAccepted and read_dwm38(t) == (0, 1), (r4, read_dwm38(t))
    r5 = apply_window_material_effect(t, MaterialMode.HIGH_CONTRAST, is_dark=False)
    assert not r5.appliedToWindow and r5.effective == MaterialMode.HIGH_CONTRAST and read_dwm38(t) == (0, 1)
    assert t.property("fluentMaterial") == "high_contrast"
    t.close()
    t.deleteLater()
    print("REAL_WIN_BACKDROP_OK")

w.close()
w.deleteLater()
app.processEvents()
"""
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "windows"
        env["PYTHONPATH"] = os.pathsep.join(
            [REPO_ROOT, r"C:\Users\Administrator\orca\workspaces\PyQt-Frameless-Window\fl-native"]
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script],
            env=env,
            capture_output=True,
            text=True,
            timeout=45,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertTrue(
            "REAL_WIN_BACKDROP_OK" in proc.stdout or "REAL_WIN_CONSTRAINED_OK" in proc.stdout,
            proc.stdout + proc.stderr,
        )


if __name__ == "__main__":
    unittest.main()
