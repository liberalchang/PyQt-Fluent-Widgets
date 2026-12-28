# coding:utf-8
"""Pure window-material policy, environment probing, and precedence resolution.

This module MUST stay pure and lightweight:
- Never creates native window handles (never calls QWidget.winId()).
- Never imports qfluentwidgets.window.* (avoids circular imports).
- Supports full environment/constraint injection for deterministic unit tests.
"""

from dataclasses import dataclass, field
import os
import sys
from typing import Optional, Tuple, Union

from PySide6.QtWidgets import QApplication

from .config import WindowEffect, qconfig, _windowEffectToMaterialName
from .design_tokens import MaterialMode, designTokens


# Supported logical window roles for MaterialMode.AUTO resolution.
WINDOW_ROLE_DEFAULT_MATERIAL = {
    "main": MaterialMode.MICA,
    "window": MaterialMode.MICA,
    "normal": MaterialMode.MICA,
    "tabbed": MaterialMode.MICA_ALT,
    "transient": MaterialMode.ACRYLIC,
    "popup": MaterialMode.ACRYLIC,
    "flyout": MaterialMode.ACRYLIC,
    "dialog": MaterialMode.MICA,
    "canvas": MaterialMode.SOLID,
    "opaque": MaterialMode.SOLID,
}

# Canonical status codes and human-readable Chinese labels.
MATERIAL_STATUS_LABELS = {
    "waiting_handle": "等待句柄",
    "requested": "已请求",
    "verified": "属性已核对",
    "unverified": "未能核验",
    "solid_fallback": "实色回退",
    "solid": "实色",
    "high_contrast": "高对比度实色",
}

WIN11_PUBLIC_BACKDROP_BUILD = 22621
WIN11_BASE_BUILD = 22000
WIN10_ACRYLIC_BUILD = 17134


@dataclass(frozen=True)
class SystemConstraints:
    """System-level accessibility, transparency, and power constraints."""

    highContrast: bool = False
    transparencyEnabled: bool = True
    transparencyVerified: bool = True
    powerSaver: bool = False
    powerSaverVerified: bool = True


@dataclass(frozen=True)
class MaterialEnvironment:
    """Injectable runtime capability snapshot (never touches HWND)."""

    platform: str = "win32"
    qpaPlatform: str = "windows"
    isOffscreen: bool = False
    windowsBuild: int = 0
    supportsDwmSystemBackdrop: bool = False
    supportsLegacyMica: bool = False
    supportsLegacyAcrylic: bool = False
    allowLegacyCompat: bool = False
    constraints: SystemConstraints = field(default_factory=SystemConstraints)

    @property
    def supportsMica(self) -> bool:
        return (
            self.platform == "win32"
            and not self.isOffscreen
            and (self.supportsDwmSystemBackdrop or (self.allowLegacyCompat and self.supportsLegacyMica))
        )

    @property
    def supportsMicaAlt(self) -> bool:
        return self.platform == "win32" and not self.isOffscreen and self.supportsDwmSystemBackdrop

    @property
    def supportsAcrylic(self) -> bool:
        return (
            self.platform == "win32"
            and not self.isOffscreen
            and (self.supportsDwmSystemBackdrop or (self.allowLegacyCompat and self.supportsLegacyAcrylic))
        )


@dataclass(frozen=True)
class MaterialDecision:
    """Outcome of MaterialPolicy.resolve before native platform execution."""

    requested: MaterialMode
    resolvedRequest: MaterialMode
    effective: MaterialMode
    nativeMode: str  # "solid" | "mica" | "mica_alt" | "acrylic"
    source: str
    backendHint: str
    fallbackReason: str
    note: str
    highContrast: bool = False
    transparencyVerified: bool = True
    powerSaverVerified: bool = True


def normalize_material_mode(
    value: Optional[Union[MaterialMode, WindowEffect, str]],
) -> Optional[MaterialMode]:
    """Normalize MaterialMode, legacy WindowEffect, or string to MaterialMode (or None)."""
    if value is None:
        return None
    if isinstance(value, MaterialMode):
        return value
    if isinstance(value, WindowEffect):
        return MaterialMode(_windowEffectToMaterialName(value))
    if isinstance(value, str):
        low = value.strip().lower().replace("-", "_")
        if not low:
            return None
        aliases = {
            "auto": MaterialMode.AUTO,
            "solid": MaterialMode.SOLID,
            "disable": MaterialMode.SOLID,
            "disabled": MaterialMode.SOLID,
            "none": MaterialMode.SOLID,
            "mica": MaterialMode.MICA,
            "mica_alt": MaterialMode.MICA_ALT,
            "micaalt": MaterialMode.MICA_ALT,
            "tabbed": MaterialMode.MICA_ALT,
            "acrylic": MaterialMode.ACRYLIC,
            "high_contrast": MaterialMode.HIGH_CONTRAST,
            "highcontrast": MaterialMode.HIGH_CONTRAST,
        }
        if low in aliases:
            return aliases[low]
        raise ValueError(f"Unsupported material mode: {value!r}")
    raise TypeError(f"Expected MaterialMode, WindowEffect, str or None, got {type(value).__name__}")


def _probe_windows_high_contrast() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import Structure, byref, c_uint, c_void_p, sizeof

        class _HIGHCONTRASTW(Structure):
            _fields_ = [
                ("cbSize", c_uint),
                ("dwFlags", c_uint),
                ("lpszDefaultScheme", c_void_p),
            ]

        SPI_GETHIGHCONTRAST = 0x0042
        HCF_HIGHCONTRASTON = 0x00000001
        hc = _HIGHCONTRASTW()
        hc.cbSize = sizeof(hc)
        ok = ctypes.windll.user32.SystemParametersInfoW(SPI_GETHIGHCONTRAST, hc.cbSize, byref(hc), 0)
        return bool(ok and (hc.dwFlags & HCF_HIGHCONTRASTON))
    except Exception:
        return False


def _probe_windows_transparency() -> Tuple[bool, bool]:
    """Return (enabled, verified) for Windows transparency setting."""
    if sys.platform != "win32":
        return True, False
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            val, _reg_type = winreg.QueryValueEx(key, "EnableTransparency")
            return bool(int(val) != 0), True
    except Exception:
        return True, False


def _probe_windows_power_saver() -> Tuple[bool, bool]:
    """Return (active, verified) for Windows Energy/Battery Saver status."""
    if sys.platform != "win32":
        return False, False
    try:
        import ctypes
        from ctypes import Structure, byref, c_ubyte, c_ulong

        class _SYSTEM_POWER_STATUS(Structure):
            _fields_ = [
                ("ACLineStatus", c_ubyte),
                ("BatteryFlag", c_ubyte),
                ("BatteryLifePercent", c_ubyte),
                ("SystemStatusFlag", c_ubyte),
                ("BatteryLifeTime", c_ulong),
                ("BatteryFullLifeTime", c_ulong),
            ]

        status = _SYSTEM_POWER_STATUS()
        ok = ctypes.windll.kernel32.GetSystemPowerStatus(byref(status))
        if not ok:
            return False, False
        return bool(status.SystemStatusFlag == 1), True
    except Exception:
        return False, False


def probe_system_constraints() -> SystemConstraints:
    """Read OS-level accessibility, transparency, and power constraints without creating handles."""
    if sys.platform != "win32":
        return SystemConstraints(
            highContrast=False,
            transparencyEnabled=True,
            transparencyVerified=False,
            powerSaver=False,
            powerSaverVerified=False,
        )
    hc = _probe_windows_high_contrast()
    trans_enabled, trans_verified = _probe_windows_transparency()
    saver_active, saver_verified = _probe_windows_power_saver()
    return SystemConstraints(
        highContrast=hc,
        transparencyEnabled=trans_enabled,
        transparencyVerified=trans_verified,
        powerSaver=saver_active,
        powerSaverVerified=saver_verified,
    )


def probe_environment(*, allow_legacy_compat: bool = False) -> MaterialEnvironment:
    """Probe the current platform, QPA backend, Windows build, and system constraints."""
    app = QApplication.instance()
    qpa = app.platformName().lower() if app is not None else os.environ.get("QT_QPA_PLATFORM", "").lower()
    is_offscreen = qpa in ("offscreen", "minimal", "vnc")
    build = 0
    if sys.platform == "win32":
        try:
            build = int(sys.getwindowsversion().build)
        except Exception:
            build = 0

    supports_dwm = sys.platform == "win32" and not is_offscreen and build >= WIN11_PUBLIC_BACKDROP_BUILD
    supports_legacy_mica = sys.platform == "win32" and not is_offscreen and build >= WIN11_BASE_BUILD
    supports_legacy_acrylic = sys.platform == "win32" and not is_offscreen and build >= WIN10_ACRYLIC_BUILD
    constraints = SystemConstraints() if is_offscreen else probe_system_constraints()

    return MaterialEnvironment(
        platform=sys.platform,
        qpaPlatform=qpa or sys.platform,
        isOffscreen=is_offscreen,
        windowsBuild=build,
        supportsDwmSystemBackdrop=supports_dwm,
        supportsLegacyMica=supports_legacy_mica,
        supportsLegacyAcrylic=supports_legacy_acrylic,
        allowLegacyCompat=bool(allow_legacy_compat),
        constraints=constraints,
    )


def _resolve_role_default(window_role: str) -> MaterialMode:
    key = str(window_role or "main").strip().lower()
    return WINDOW_ROLE_DEFAULT_MATERIAL.get(key, MaterialMode.MICA)


class MaterialPolicy:
    """Pure resolver uniting preview, window override, global tokens, config, and constraints."""

    @staticmethod
    def resolve_preference(
        *,
        preview_request: Optional[Union[MaterialMode, WindowEffect, str]] = None,
        window_request: Optional[Union[MaterialMode, WindowEffect, str]] = None,
        global_token_mode: Optional[MaterialMode] = None,
        global_token_explicit: Optional[bool] = None,
        config_material: Optional[Union[MaterialMode, str]] = None,
        config_material_explicit: Optional[bool] = None,
        legacy_window_effect: Optional[WindowEffect] = None,
        window_role: str = "main",
    ) -> Tuple[MaterialMode, str]:
        """Resolve preference strictly by priority order (without applying OS constraints yet).

        Priority:
        1. Designer temporary preview (host window only)
        2. Explicit per-window request
        3. Explicitly applied global designTokens materialMode
        4. Explicitly set/loaded qconfig.windowMaterial
        5. Legacy qconfig.windowEffect (Mica/Acrylic/Disable)
        6. Window role default (AUTO)
        """
        preview = normalize_material_mode(preview_request)
        if preview is not None:
            return preview, "preview"

        win_req = normalize_material_mode(window_request)
        if win_req is not None:
            return win_req, "window"

        # Explicit global designTokens materialMode (distinguishes explicit SOLID from default)
        if global_token_explicit is None:
            tok_explicit = designTokens.hasExplicitMaterialMode()
            tok_mode = designTokens.explicitMaterialMode()
        else:
            tok_explicit = bool(global_token_explicit)
            tok_mode = normalize_material_mode(global_token_mode) if tok_explicit else None
        if tok_explicit and tok_mode is not None:
            return tok_mode, "global_tokens"

        # Explicit new config field WindowMaterial
        if config_material_explicit is None:
            cfg_explicit = qconfig.hasExplicitWindowMaterial()
            cfg_mat = normalize_material_mode(qconfig.get(qconfig._cfg.windowMaterial)) if cfg_explicit else None
        else:
            cfg_explicit = bool(config_material_explicit)
            cfg_mat = normalize_material_mode(config_material) if cfg_explicit else None
        if cfg_explicit and cfg_mat is not None:
            return cfg_mat, "global_config"

        # Legacy qconfig.windowEffect fallback
        leg_effect = legacy_window_effect if legacy_window_effect is not None else qconfig.get(qconfig._cfg.windowEffect)
        leg_mode = normalize_material_mode(leg_effect)
        if leg_mode is not None:
            return leg_mode, "legacy_config"

        return MaterialMode.AUTO, "role_default"

    @classmethod
    def resolve(
        cls,
        *,
        preview_request: Optional[Union[MaterialMode, WindowEffect, str]] = None,
        window_request: Optional[Union[MaterialMode, WindowEffect, str]] = None,
        global_token_mode: Optional[MaterialMode] = None,
        global_token_explicit: Optional[bool] = None,
        config_material: Optional[Union[MaterialMode, str]] = None,
        config_material_explicit: Optional[bool] = None,
        legacy_window_effect: Optional[WindowEffect] = None,
        window_role: str = "main",
        env: Optional[MaterialEnvironment] = None,
        app_high_contrast: Optional[bool] = None,
    ) -> MaterialDecision:
        """Resolve effective material mode, native backend target, and honest fallback reason."""
        environment = env if env is not None else probe_environment()
        constraints = environment.constraints

        requested, source = cls.resolve_preference(
            preview_request=preview_request,
            window_request=window_request,
            global_token_mode=global_token_mode,
            global_token_explicit=global_token_explicit,
            config_material=config_material,
            config_material_explicit=config_material_explicit,
            legacy_window_effect=legacy_window_effect,
            window_role=window_role,
        )

        # Resolve AUTO by window purpose
        resolved_req = _resolve_role_default(window_role) if requested == MaterialMode.AUTO else requested

        # Check application-level high contrast
        if app_high_contrast is None:
            app_hc = (
                designTokens.hasExplicitMaterialMode()
                and designTokens.materialMode() == MaterialMode.HIGH_CONTRAST
            )
        else:
            app_hc = bool(app_high_contrast)

        # Highest-precedence constraints: system HC, app HC, explicit HC request
        if constraints.highContrast:
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=MaterialMode.HIGH_CONTRAST,
                nativeMode="solid",
                source=source,
                backendHint="high_contrast",
                fallbackReason="system_high_contrast",
                note="系统已开启高对比度模式，强制使用高对比度实色表面",
                highContrast=True,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        if app_hc or resolved_req == MaterialMode.HIGH_CONTRAST:
            reason = "" if resolved_req == MaterialMode.HIGH_CONTRAST else "app_high_contrast"
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=MaterialMode.HIGH_CONTRAST,
                nativeMode="solid",
                source=source,
                backendHint="high_contrast",
                fallbackReason=reason,
                note="高对比度实色模式已启用（保留清晰边框与焦点环）",
                highContrast=True,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        # Explicit solid request disables all translucency/blur everywhere
        if resolved_req == MaterialMode.SOLID:
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=MaterialMode.SOLID,
                nativeMode="solid",
                source=source,
                backendHint="solid",
                fallbackReason="",
                note="使用标准实色分层背景",
                highContrast=False,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        # System transparency disabled
        if not constraints.transparencyEnabled:
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=MaterialMode.SOLID,
                nativeMode="solid",
                source=source,
                backendHint="fallback",
                fallbackReason="transparency_disabled",
                note="系统已关闭透明效果，已安全降级为实色表面",
                highContrast=False,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        # System power / energy saver active
        if constraints.powerSaver:
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=MaterialMode.SOLID,
                nativeMode="solid",
                source=source,
                backendHint="fallback",
                fallbackReason="power_saver_active",
                note="系统处于省电模式，已安全降级为实色表面",
                highContrast=False,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        # Platform & offscreen checks
        if environment.isOffscreen:
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=MaterialMode.SOLID,
                nativeMode="solid",
                source=source,
                backendHint="fallback",
                fallbackReason="offscreen_platform",
                note="当前为离屏平台，原生材质已安全降级为实色表面",
                highContrast=False,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        if environment.platform != "win32":
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=MaterialMode.SOLID,
                nativeMode="solid",
                source=source,
                backendHint="fallback",
                fallbackReason="unsupported_platform",
                note="当前非 Windows 平台，原生材质已安全降级为实色表面",
                highContrast=False,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        # Windows 11 Build >= 22621 public DWM_SYSTEMBACKDROP_TYPE
        if environment.supportsDwmSystemBackdrop:
            labels = {
                MaterialMode.MICA: "使用原生 Mica 云母背景材质",
                MaterialMode.MICA_ALT: "使用原生 Mica Alt 云母背景材质",
                MaterialMode.ACRYLIC: "使用原生 Acrylic 亚克力模糊材质",
            }
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=resolved_req,
                nativeMode=resolved_req.value,
                source=source,
                backendHint="dwm-systembackdrop",
                fallbackReason="",
                note=labels.get(resolved_req, "使用原生系统材质"),
                highContrast=False,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        # Legacy Windows 11 (22000-22620) or Windows 10 (17134+) opt-in compatibility
        if resolved_req == MaterialMode.MICA and environment.supportsMica:
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=MaterialMode.MICA,
                nativeMode="mica",
                source=source,
                backendHint="legacy-mica",
                fallbackReason="",
                note="使用兼容路径 Mica 云母背景材质",
                highContrast=False,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        if resolved_req == MaterialMode.ACRYLIC and environment.supportsAcrylic:
            # Windows 10 defaults to solid for AUTO unless explicitly requested with legacy compat
            if environment.windowsBuild < WIN11_BASE_BUILD and requested == MaterialMode.AUTO:
                return MaterialDecision(
                    requested=requested,
                    resolvedRequest=resolved_req,
                    effective=MaterialMode.SOLID,
                    nativeMode="solid",
                    source=source,
                    backendHint="fallback",
                    fallbackReason="win10_default_solid",
                    note="Windows 10 自动模式默认使用实色分层表面",
                    highContrast=False,
                    transparencyVerified=constraints.transparencyVerified,
                    powerSaverVerified=constraints.powerSaverVerified,
                )
            return MaterialDecision(
                requested=requested,
                resolvedRequest=resolved_req,
                effective=MaterialMode.ACRYLIC,
                nativeMode="acrylic",
                source=source,
                backendHint="legacy-wca",
                fallbackReason="",
                note="使用兼容路径 Acrylic 亚克力材质",
                highContrast=False,
                transparencyVerified=constraints.transparencyVerified,
                powerSaverVerified=constraints.powerSaverVerified,
            )

        # Build does not support requested mode
        reason = "win10_default_solid" if environment.windowsBuild < WIN11_BASE_BUILD else "unsupported_windows_build"
        return MaterialDecision(
            requested=requested,
            resolvedRequest=resolved_req,
            effective=MaterialMode.SOLID,
            nativeMode="solid",
            source=source,
            backendHint="fallback",
            fallbackReason=reason,
            note=f"当前 Windows Build {environment.windowsBuild} 不支持 {resolved_req.value}，已安全降级为实色表面",
            highContrast=False,
            transparencyVerified=constraints.transparencyVerified,
            powerSaverVerified=constraints.powerSaverVerified,
        )
