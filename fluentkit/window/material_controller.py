# coding:utf-8
"""Unified per-top-level-window material controller.

Enforces single ownership per top-level HWND:
- QObject parented to its top-level QWidget; registry holds only weak references.
- Coalesces repeated requests within an event loop turn and cancels stale generations.
- Guards against WinIdChange / handle-creation recursion.
- Publishes actual effective lowercase mode on top-level dynamic property `fluentMaterial`.
"""

from typing import Any, Callable, List, Optional, Union
import weakref

from PySide6.QtCore import QEvent, QObject, QTimer, Qt, Signal
from PySide6.QtWidgets import QWidget

from ..common.config import WindowEffect, isDarkTheme, qconfig
from ..common.design_tokens import MaterialMode, _isQtObjectValid, designTokens
from ..common.material_policy import (
    MaterialDecision,
    MaterialEnvironment,
    MaterialPolicy,
    SystemConstraints,
    normalize_material_mode,
    probe_environment,
)
from ..common.theme_a11y import MaterialCapabilities, WindowMaterialApplyResult
from .platform.backdrop import (
    EXPECTED_DWM_BACKDROP_READBACK,
    apply_native_backdrop,
    forget_native_hwnd,
    has_native_backdrop_api,
)


_CONTROLLERS: "weakref.WeakKeyDictionary[QWidget, WindowMaterialController]" = weakref.WeakKeyDictionary()


def _read_created_hwnd(window: QWidget) -> int:
    """Read an already-created native handle without triggering winId() side effects.

    Using internalWinId() avoids PySide6/Qt DeferredDelete access violations observed
    when Dock/floating windows are re-parented or torn down while WinIdChange/Show fires.
    """
    try:
        return int(window.internalWinId())
    except Exception:
        return 0


def _capabilities_to_environment(caps: MaterialCapabilities) -> MaterialEnvironment:
    """Adapt legacy MaterialCapabilities into a MaterialEnvironment for unified policy."""
    platform_str = "win32" if (not caps.isOffscreen and caps.windowsBuild > 0) else str(caps.platform).lower()
    if platform_str in ("windows", "win", "win32"):
        platform_str = "win32"
    supports_dwm = (
        platform_str == "win32"
        and not caps.isOffscreen
        and caps.windowsBuild >= 22621
        and (caps.supportsMica or caps.supportsAcrylic)
    )
    supports_legacy_mica = platform_str == "win32" and not caps.isOffscreen and bool(caps.supportsMica)
    supports_legacy_acrylic = platform_str == "win32" and not caps.isOffscreen and bool(caps.supportsAcrylic)
    allow_legacy = (
        not supports_dwm and (supports_legacy_mica or supports_legacy_acrylic)
    )
    constraints = SystemConstraints(
        highContrast=bool(getattr(caps, "highContrastActive", False)),
        transparencyEnabled=bool(getattr(caps, "transparencyEnabled", True)),
        transparencyVerified=True,
        powerSaver=bool(getattr(caps, "powerSaverActive", False)),
        powerSaverVerified=True,
    )
    return MaterialEnvironment(
        platform=platform_str,
        qpaPlatform=str(caps.platform).lower(),
        isOffscreen=bool(caps.isOffscreen),
        windowsBuild=int(caps.windowsBuild),
        supportsDwmSystemBackdrop=supports_dwm,
        supportsLegacyMica=supports_legacy_mica,
        supportsLegacyAcrylic=supports_legacy_acrylic,
        allowLegacyCompat=allow_legacy,
        constraints=constraints,
    )


class WindowMaterialController(QObject):
    """Single source of truth for a top-level window's backdrop material lifecycle."""

    resultChanged = Signal(object)

    def __init__(
        self,
        window: QWidget,
        *,
        window_role: str = "main",
        env_provider: Optional[Callable[[], MaterialEnvironment]] = None,
        backdrop_applier: Optional[Callable[..., Any]] = None,
    ):
        if window is None or not isinstance(window, QWidget):
            raise TypeError("WindowMaterialController requires a QWidget top-level window")
        super().__init__(parent=window)

        self._windowRef = weakref.ref(window)
        self._windowRole = str(window_role or "main")
        self._request: Optional[MaterialMode] = None
        self._previewRequest: Optional[MaterialMode] = None
        self._previewDarkOverride: Optional[bool] = None
        self._acrylicOpacity: float = 0.5
        self._envProvider = env_provider
        self._applier = backdrop_applier
        self._forgetter: Optional[Callable[[int], Any]] = None

        self._destroyed = False
        self._applying = False
        self._reapplyNeeded = False
        self._weSetTranslucent = False
        self._noSystemBackgroundBeforeTranslucent = False
        self._nativeBackdropDirty = False
        self._lastHwnd: int = 0
        self._handleGeneration: int = 0
        self._requestSeq: int = 0
        self._pendingSeq: int = 0
        self._pendingGen: int = 0

        self._result: WindowMaterialApplyResult = WindowMaterialApplyResult(
            requested=MaterialMode.SOLID,
            effective=MaterialMode.SOLID,
            appliedToWindow=False,
            backend="solid",
            note="尚未初始化",
            apiAccepted=True,
            readback=None,
            fallbackReason="",
            status="solid",
            code=0,
            generation=0,
            source="init",
        )

        self._coalesceTimer = QTimer(self)
        self._coalesceTimer.setSingleShot(True)
        self._coalesceTimer.setInterval(0)
        self._coalesceTimer.timeout.connect(self._on_coalesced_timeout)

        # Record initial HWND only if already created (never force winId() on attach!)
        if window.testAttribute(Qt.WA_WState_Created):
            self._lastHwnd = _read_created_hwnd(window)
            if self._lastHwnd:
                self._handleGeneration = 1

        window.installEventFilter(self)
        try:
            window.destroyed.connect(self._on_window_destroyed)
        except Exception:
            pass

        self._connect_global_signals()
        # Perform an initial non-handle-creating resolution so .result and fluentMaterial are valid.
        self._sync_initial_state()

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------
    @property
    def result(self) -> WindowMaterialApplyResult:
        return self._result

    @property
    def window(self) -> Optional[QWidget]:
        if self._destroyed:
            return None
        w = self._windowRef()
        if w is None or not _isQtObjectValid(w):
            return None
        return w

    @property
    def request(self) -> Optional[MaterialMode]:
        return self._request

    @property
    def preview_request(self) -> Optional[MaterialMode]:
        return self._previewRequest

    @property
    def window_role(self) -> str:
        return self._windowRole

    @property
    def acrylic_opacity(self) -> float:
        return self._acrylicOpacity

    @property
    def handle_generation(self) -> int:
        return self._handleGeneration

    @property
    def request_seq(self) -> int:
        return self._requestSeq

    # ------------------------------------------------------------------
    # Configuration & injection API
    # ------------------------------------------------------------------
    def set_request(
        self,
        mode: Optional[Union[MaterialMode, WindowEffect, str]],
    ) -> WindowMaterialApplyResult:
        """Set explicit per-window material request, or None to inherit global/legacy config."""
        normalized = normalize_material_mode(mode)
        self._request = normalized
        self._requestSeq += 1
        return self.refresh(force=True)

    def set_preview_request(
        self,
        mode: Optional[Union[MaterialMode, WindowEffect, str]],
        *,
        dark: Optional[bool] = None,
    ) -> WindowMaterialApplyResult:
        """Set or clear a temporary designer preview request scoped only to this host window."""
        normalized = normalize_material_mode(mode)
        self._previewRequest = normalized
        self._previewDarkOverride = dark if normalized is not None else None
        self._requestSeq += 1
        return self.refresh(force=True)

    def set_window_role(self, role: str) -> WindowMaterialApplyResult:
        self._windowRole = str(role or "main")
        self._requestSeq += 1
        return self.refresh(force=True)

    def set_acrylic_opacity(self, opacity: float) -> None:
        val = float(opacity)
        if 0.0 <= val <= 1.0:
            self._acrylicOpacity = val

    def set_environment_provider(
        self,
        provider: Optional[Callable[[], MaterialEnvironment]],
    ) -> None:
        self._envProvider = provider

    def set_backdrop_applier(
        self,
        applier: Optional[Callable[..., Any]],
        *,
        forgetter: Optional[Callable[[int], Any]] = None,
    ) -> None:
        self._applier = applier
        self._forgetter = forgetter

    # ------------------------------------------------------------------
    # Global signal wiring & lifecycle cleanup
    # ------------------------------------------------------------------
    def _connect_global_signals(self) -> None:
        for sig, slot in (
            (qconfig.themeChanged, self._on_theme_changed),
            (qconfig.themeChangedFinished, self._on_theme_changed_finished),
            (qconfig.windowMaterialChanged, self._on_global_material_changed),
            (qconfig.windowEffectChanged, self._on_global_material_changed),
            (designTokens.materialModeChanged, self._on_global_material_changed),
        ):
            try:
                sig.connect(slot)
            except Exception:
                pass

    def _disconnect_global_signals(self) -> None:
        for sig, slot in (
            (qconfig.themeChanged, self._on_theme_changed),
            (qconfig.themeChangedFinished, self._on_theme_changed_finished),
            (qconfig.windowMaterialChanged, self._on_global_material_changed),
            (qconfig.windowEffectChanged, self._on_global_material_changed),
            (designTokens.materialModeChanged, self._on_global_material_changed),
        ):
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def detach(self) -> None:
        """Detach controller from its window and stop observing signals."""
        self._destroyed = True
        try:
            self._coalesceTimer.stop()
        except Exception:
            pass
        self._disconnect_global_signals()
        w = self._windowRef()
        if w is not None and _isQtObjectValid(w):
            try:
                self._set_translucent_attribute(w, False)
            except RuntimeError:
                pass
            try:
                w.removeEventFilter(self)
            except Exception:
                pass
            _CONTROLLERS.pop(w, None)

    def _forget_hwnd(self, hwnd: int) -> None:
        if hwnd and hwnd > 0:
            forget_native_hwnd(hwnd, forgetter=self._forgetter)

    def _on_window_destroyed(self, _obj=None) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        old_hwnd = self._lastHwnd
        self._lastHwnd = 0
        self._nativeBackdropDirty = False
        try:
            self._coalesceTimer.stop()
        except Exception:
            pass
        self._disconnect_global_signals()
        self._forget_hwnd(old_hwnd)

    def _on_theme_changed(self, _theme=None) -> None:
        if self._destroyed:
            return
        self._schedule_refresh()

    def _on_theme_changed_finished(self) -> None:
        if self._destroyed:
            return
        if self._applying:
            self._reapplyNeeded = True
            return
        self._coalesceTimer.stop()
        self.refresh()

    def _on_global_material_changed(self, _mode=None) -> None:
        if self._destroyed:
            return
        self._schedule_refresh()

    # ------------------------------------------------------------------
    # Event filter: Show, WinIdChange, ThemeChange, Destroy
    # ------------------------------------------------------------------
    def eventFilter(self, obj, event) -> bool:
        if self._destroyed:
            return False
        w = self._windowRef()
        if w is None or obj is not w:
            return False

        etype = event.type()
        if etype == QEvent.Type.Destroy:
            self._on_window_destroyed()
            return False

        if etype == QEvent.Type.WinIdChange:
            if w.testAttribute(Qt.WA_WState_Created):
                new_hwnd = _read_created_hwnd(w)
                if new_hwnd != self._lastHwnd:
                    old_hwnd = self._lastHwnd
                    self._lastHwnd = new_hwnd
                    self._handleGeneration += 1
                    self._nativeBackdropDirty = False
                    self._forget_hwnd(old_hwnd)
                    if self._applying:
                        self._reapplyNeeded = True
                    else:
                        self._schedule_refresh()
            elif self._lastHwnd:
                old_hwnd = self._lastHwnd
                self._lastHwnd = 0
                self._handleGeneration += 1
                self._nativeBackdropDirty = False
                self._forget_hwnd(old_hwnd)
            return False

        if etype == QEvent.Type.Show:
            if w.testAttribute(Qt.WA_WState_Created):
                cur_hwnd = _read_created_hwnd(w)
                if cur_hwnd and cur_hwnd != self._lastHwnd:
                    old_hwnd = self._lastHwnd
                    self._lastHwnd = cur_hwnd
                    self._handleGeneration += 1
                    self._nativeBackdropDirty = False
                    self._forget_hwnd(old_hwnd)
            if self._applying:
                self._reapplyNeeded = True
            else:
                # Apply synchronously on Show so immediately visible windows and
                # waiting_handle transitions settle before the next paint.
                self.refresh()
            return False

        if hasattr(QEvent.Type, "ThemeChange") and etype == QEvent.Type.ThemeChange:
            if self._applying:
                self._reapplyNeeded = True
            else:
                self._schedule_refresh()
            return False

        return False

    def _schedule_refresh(self) -> None:
        if self._destroyed:
            return
        self._pendingSeq = self._requestSeq
        self._pendingGen = self._handleGeneration
        if not self._coalesceTimer.isActive():
            self._coalesceTimer.start()

    def _on_coalesced_timeout(self) -> None:
        if self._destroyed:
            return
        # Drop stale timer callbacks if a newer request or HWND generation superseded them.
        if self._pendingSeq != self._requestSeq or self._pendingGen != self._handleGeneration:
            return
        self.refresh()

    # ------------------------------------------------------------------
    # Core resolution & native application
    # ------------------------------------------------------------------
    def _sync_initial_state(self) -> None:
        """Compute initial state on attach without forcing native HWND creation."""
        w = self.window
        if w is None:
            return
        self.refresh(allow_create_handle=False)

    def _current_environment(
        self,
        env_override: Optional[MaterialEnvironment] = None,
    ) -> MaterialEnvironment:
        if env_override is not None:
            return env_override
        if self._envProvider is not None:
            return self._envProvider()
        return probe_environment()

    def _resolve_dark(self, dark_override: Optional[bool] = None) -> bool:
        if dark_override is not None:
            return bool(dark_override)
        if self._previewDarkOverride is not None:
            return bool(self._previewDarkOverride)
        return bool(isDarkTheme())

    def _set_translucent_attribute(self, window: QWidget, enabled: bool) -> None:
        if enabled:
            if not window.testAttribute(Qt.WA_TranslucentBackground):
                # Qt implicitly enables WA_NoSystemBackground alongside
                # WA_TranslucentBackground; remember the caller's original state so
                # leaving translucent mode does not leave QSS backgrounds unpainted.
                self._noSystemBackgroundBeforeTranslucent = window.testAttribute(
                    Qt.WA_NoSystemBackground
                )
                window.setAttribute(Qt.WA_TranslucentBackground, True)
                self._weSetTranslucent = True
        else:
            if self._weSetTranslucent and window.testAttribute(Qt.WA_TranslucentBackground):
                window.setAttribute(Qt.WA_TranslucentBackground, False)
                if (
                    not self._noSystemBackgroundBeforeTranslucent
                    and window.testAttribute(Qt.WA_NoSystemBackground)
                ):
                    window.setAttribute(Qt.WA_NoSystemBackground, False)
            self._weSetTranslucent = False
            self._noSystemBackgroundBeforeTranslucent = False

    def _publish_result(self, window: QWidget, result: WindowMaterialApplyResult) -> WindowMaterialApplyResult:
        prev = self._result
        self._result = result
        effective_str = result.effective.value

        if _isQtObjectValid(window):
            try:
                if window.property("fluentMaterial") != effective_str:
                    window.setProperty("fluentMaterial", effective_str)
                if window.property("_m13AppliedMaterial") != effective_str:
                    window.setProperty("_m13AppliedMaterial", effective_str)
                native_active = bool(result.appliedToWindow)
                if window.property("_m13NativeBackdropActive") != native_active:
                    window.setProperty("_m13NativeBackdropActive", native_active)
                window.update()
            except RuntimeError:
                pass

        if result != prev:
            self.resultChanged.emit(result)
        return result

    def refresh(
        self,
        *,
        force: bool = False,
        allow_create_handle: bool = False,
        dark_override: Optional[bool] = None,
        env_override: Optional[MaterialEnvironment] = None,
    ) -> WindowMaterialApplyResult:
        """Re-resolve policy and apply (or clear) native backdrop on the owned top-level window."""
        if self._destroyed:
            return self._result
        window = self.window
        if window is None:
            return self._result

        if self._applying:
            self._reapplyNeeded = True
            return self._result

        self._coalesceTimer.stop()
        self._applying = True
        self._reapplyNeeded = False
        try:
            env = self._current_environment(env_override)
            is_dark = self._resolve_dark(dark_override)
            decision = MaterialPolicy.resolve(
                preview_request=self._previewRequest,
                window_request=self._request,
                window_role=self._windowRole,
                env=env,
            )
            result = self._execute_decision(
                window,
                decision,
                env=env,
                is_dark=is_dark,
                allow_create_handle=allow_create_handle,
            )
            return self._publish_result(window, result)
        finally:
            self._applying = False
            if self._reapplyNeeded and not self._destroyed:
                self._reapplyNeeded = False
                self._schedule_refresh()

    def apply_legacy_request(
        self,
        mode: Optional[Union[MaterialMode, WindowEffect, str]],
        *,
        is_dark: Optional[bool] = None,
        acrylic_opacity: Optional[float] = None,
        caps: Optional[MaterialCapabilities] = None,
    ) -> WindowMaterialApplyResult:
        """Entry point delegated to by common.theme_a11y.apply_window_material_effect."""
        if acrylic_opacity is not None:
            self.set_acrylic_opacity(acrylic_opacity)
        normalized = normalize_material_mode(mode)
        self._request = normalized
        self._requestSeq += 1

        env_override = _capabilities_to_environment(caps) if caps is not None else None
        window = self.window
        # Allow creating a handle ONLY for parentless top-level widgets when requesting
        # a native backdrop mode; never force winId() on hidden child dialogs or solid modes.
        wants_native = normalized in (MaterialMode.MICA, MaterialMode.MICA_ALT, MaterialMode.ACRYLIC, MaterialMode.AUTO)
        can_create_handle = bool(
            wants_native
            and window is not None
            and window.parentWidget() is None
        )
        return self.refresh(
            force=True,
            allow_create_handle=can_create_handle,
            dark_override=is_dark,
            env_override=env_override,
        )

    def _execute_decision(
        self,
        window: QWidget,
        decision: MaterialDecision,
        *,
        env: MaterialEnvironment,
        is_dark: bool,
        allow_create_handle: bool,
    ) -> WindowMaterialApplyResult:
        # 1. Non-native target: SOLID or HIGH_CONTRAST (explicit, constrained, or policy fallback)
        if decision.effective in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
            cleanup_ran = False
            cleanup_accepted = True
            cleanup_readback: Optional[int] = None
            cleanup_code = 0
            cleanup_reason = ""

            if (
                window.testAttribute(Qt.WA_WState_Created)
                and env.platform == "win32"
                and not env.isOffscreen
                and (self._nativeBackdropDirty or has_native_backdrop_api(self._applier))
            ):
                hwnd = _read_created_hwnd(window)
                if hwnd > 0:
                    cleanup_ran = True
                    cleanup_res = apply_native_backdrop(hwnd, "solid", dark=is_dark, applier=self._applier)
                    cleanup_accepted = cleanup_res.accepted
                    cleanup_readback = cleanup_res.readback
                    cleanup_code = cleanup_res.code
                    cleanup_reason = cleanup_res.reason
                    if cleanup_res.accepted:
                        self._nativeBackdropDirty = False

            self._set_translucent_attribute(window, False)

            if decision.effective == MaterialMode.HIGH_CONTRAST:
                status = "high_contrast"
                backend = "high_contrast"
                fallback_reason = decision.fallbackReason
                api_accepted = cleanup_accepted if cleanup_ran else True
            elif decision.fallbackReason:
                status = "solid_fallback"
                backend = "fallback"
                fallback_reason = decision.fallbackReason
                api_accepted = False
            else:
                status = "solid" if cleanup_accepted else "solid_fallback"
                backend = "solid" if cleanup_accepted else "fallback"
                fallback_reason = "" if cleanup_accepted else (cleanup_reason or f"cleanup_failed_{cleanup_code}")
                api_accepted = cleanup_accepted

            if cleanup_ran and not cleanup_accepted and fallback_reason == decision.fallbackReason and cleanup_reason:
                fallback_reason = f"{fallback_reason};{cleanup_reason}" if fallback_reason else cleanup_reason

            return WindowMaterialApplyResult(
                requested=decision.requested,
                effective=decision.effective,
                appliedToWindow=False,
                backend=backend,
                note=decision.note,
                apiAccepted=api_accepted,
                readback=cleanup_readback,
                fallbackReason=fallback_reason,
                status=status,
                code=cleanup_code,
                generation=self._handleGeneration,
                source=decision.source,
            )

        # 2. Native backdrop target: MICA / MICA_ALT / ACRYLIC
        # Prepare translucent surface before HWND creation when possible.
        if not window.testAttribute(Qt.WA_WState_Created):
            self._set_translucent_attribute(window, True)
            if not allow_create_handle:
                return WindowMaterialApplyResult(
                    requested=decision.requested,
                    effective=MaterialMode.SOLID,
                    appliedToWindow=False,
                    backend="pending",
                    note="等待窗口创建原生句柄后应用材质",
                    apiAccepted=False,
                    readback=None,
                    fallbackReason="waiting_handle",
                    status="waiting_handle",
                    code=0,
                    generation=self._handleGeneration,
                    source=decision.source,
                )

        self._set_translucent_attribute(window, True)
        if window.testAttribute(Qt.WA_WState_Created):
            hwnd = _read_created_hwnd(window)
        elif allow_create_handle:
            try:
                hwnd = int(window.winId())
            except Exception as exc:
                self._set_translucent_attribute(window, False)
                return WindowMaterialApplyResult(
                    requested=decision.requested,
                    effective=MaterialMode.SOLID,
                    appliedToWindow=False,
                    backend="fallback",
                    note=f"获取窗口句柄失败，已回退实色（{exc}）",
                    apiAccepted=False,
                    readback=None,
                    fallbackReason="winid_error",
                    status="solid_fallback",
                    code=-1,
                    generation=self._handleGeneration,
                    source=decision.source,
                )
        else:
            hwnd = 0

        if hwnd <= 0:
            self._set_translucent_attribute(window, False)
            return WindowMaterialApplyResult(
                requested=decision.requested,
                effective=MaterialMode.SOLID,
                appliedToWindow=False,
                backend="fallback",
                note="窗口句柄无效，已回退实色",
                apiAccepted=False,
                readback=None,
                fallbackReason="winid_error",
                status="solid_fallback",
                code=-1,
                generation=self._handleGeneration,
                source=decision.source,
            )

        if hwnd != self._lastHwnd:
            old_hwnd = self._lastHwnd
            self._lastHwnd = hwnd
            self._handleGeneration += 1
            self._nativeBackdropDirty = False
            self._forget_hwnd(old_hwnd)

        native_res = apply_native_backdrop(hwnd, decision.nativeMode, dark=is_dark, applier=self._applier)
        if native_res.accepted:
            self._nativeBackdropDirty = True
            expected_rb = EXPECTED_DWM_BACKDROP_READBACK.get(decision.nativeMode)
            constraints_ok = decision.transparencyVerified and decision.powerSaverVerified
            if native_res.readback is not None and expected_rb is not None and native_res.readback == expected_rb:
                status = "verified" if constraints_ok else "unverified"
            elif native_res.readback is None:
                status = "requested" if constraints_ok else "unverified"
            else:
                status = "unverified"

            return WindowMaterialApplyResult(
                requested=decision.requested,
                effective=decision.effective,
                appliedToWindow=True,
                backend=native_res.backend or decision.backendHint,
                note=decision.note,
                apiAccepted=True,
                readback=native_res.readback,
                fallbackReason="",
                status=status,
                code=native_res.code,
                generation=self._handleGeneration,
                source=decision.source,
            )

        # Native call rejected: clean up any partial write and fall back to honest opaque solid!
        if self._nativeBackdropDirty and native_res.reason != "backdrop_api_unavailable":
            cleanup_res = apply_native_backdrop(hwnd, "solid", dark=is_dark, applier=self._applier)
            if cleanup_res.accepted:
                self._nativeBackdropDirty = False
        else:
            self._nativeBackdropDirty = False

        self._set_translucent_attribute(window, False)
        reason = native_res.reason or f"native_error_{native_res.code}"
        return WindowMaterialApplyResult(
            requested=decision.requested,
            effective=MaterialMode.SOLID,
            appliedToWindow=False,
            backend="fallback",
            note=f"原生材质应用失败，已回退实色（{reason}）",
            apiAccepted=False,
            readback=native_res.readback,
            fallbackReason=reason,
            status="solid_fallback",
            code=native_res.code,
            generation=self._handleGeneration,
            source=decision.source,
        )


def controller_for(
    window: QWidget,
    *,
    create: bool = True,
    window_role: str = "main",
    env_provider: Optional[Callable[[], MaterialEnvironment]] = None,
    backdrop_applier: Optional[Callable[..., Any]] = None,
) -> Optional[WindowMaterialController]:
    """Return the unique WindowMaterialController for `window`'s top-level window.

    Never keeps strong references and never forces native HWND creation.
    """
    if window is None or not isinstance(window, QWidget) or not _isQtObjectValid(window):
        return None
    target = window.window() if hasattr(window, "window") else window
    if target is None or not _isQtObjectValid(target):
        return None

    existing = _CONTROLLERS.get(target)
    if existing is not None and not existing._destroyed and _isQtObjectValid(existing):
        return existing

    if not create:
        return None

    ctrl = WindowMaterialController(
        target,
        window_role=window_role,
        env_provider=env_provider,
        backdrop_applier=backdrop_applier,
    )
    _CONTROLLERS[target] = ctrl
    return ctrl


def active_controllers() -> List[WindowMaterialController]:
    """Return all currently alive controllers (weakly tracked)."""
    alive: List[WindowMaterialController] = []
    for ctrl in list(_CONTROLLERS.values()):
        if not ctrl._destroyed and _isQtObjectValid(ctrl) and ctrl.window is not None:
            alive.append(ctrl)
    return alive
