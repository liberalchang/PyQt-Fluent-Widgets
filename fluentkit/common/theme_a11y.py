# coding:utf-8
"""Accessibility, WCAG contrast, material fallback, DPI font metrics, and token audit helpers."""

from dataclasses import dataclass
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QFontMetricsF
from PySide6.QtWidgets import QApplication, QWidget

from .config import Theme, isDarkThemeMode
from .design_tokens import (
    DENSITY_METRICS,
    MOTION_DURATIONS,
    MaterialMode,
    SemanticColor,
    designTokens,
    semanticColor,
)
from .font import getFont
from .material_policy import (
    MaterialEnvironment,
    MaterialPolicy,
    SystemConstraints,
    normalize_material_mode,
    probe_environment,
)


# ------------------------------------------------------------------
# WCAG 2.1 contrast helpers
# ------------------------------------------------------------------
def _channel_luminance(channel_0_255: int) -> float:
    srgb = channel_0_255 / 255.0
    if srgb <= 0.03928:
        return srgb / 12.92
    return ((srgb + 0.055) / 1.055) ** 2.4


def relative_luminance(color: QColor) -> float:
    """Compute WCAG 2.1 relative luminance for an opaque QColor."""
    r = _channel_luminance(color.red())
    g = _channel_luminance(color.green())
    b = _channel_luminance(color.blue())
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def composite_color(foreground: QColor, background: QColor) -> QColor:
    """Alpha-composite foreground over background (opaque fallback)."""
    a = foreground.alphaF()
    if a >= 0.999:
        return QColor(foreground.red(), foreground.green(), foreground.blue(), 255)
    br, bg, bb = background.red(), background.green(), background.blue()
    r = int(round(foreground.red() * a + br * (1.0 - a)))
    g = int(round(foreground.green() * a + bg * (1.0 - a)))
    b = int(round(foreground.blue() * a + bb * (1.0 - a)))
    return QColor(max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)), 255)


def contrast_ratio(foreground: QColor, background: QColor) -> float:
    """Compute WCAG 2.1 contrast ratio in [1.0, 21.0], alpha-compositing foreground."""
    bg = background if background.alpha() == 255 else composite_color(background, QColor("#ffffff"))
    fg = composite_color(foreground, bg)
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def wcag_grade(ratio: float, *, largeText: bool = False) -> str:
    """Return 'AAA', 'AA', or 'FAIL' for a contrast ratio."""
    if largeText:
        if ratio >= 4.5:
            return "AAA"
        if ratio >= 3.0:
            return "AA"
        return "FAIL"
    if ratio >= 7.0:
        return "AAA"
    if ratio >= 4.5:
        return "AA"
    return "FAIL"


@dataclass(frozen=True)
class ContrastCheckResult:
    pairId: str
    label: str
    theme: str
    ratio: float
    minRequired: float
    grade: str
    passed: bool
    fgHex: str
    bgHex: str


CORE_CONTRAST_PAIRS: Tuple[Tuple[str, str, SemanticColor, SemanticColor, float], ...] = (
    ("text_primary_on_base", "主文本 / 页面背景", SemanticColor.TEXT_PRIMARY, SemanticColor.BG_BASE, 4.5),
    ("text_primary_on_surface", "主文本 / 卡片表面", SemanticColor.TEXT_PRIMARY, SemanticColor.BG_SURFACE, 4.5),
    ("text_primary_on_elevated", "主文本 / 浮层表面", SemanticColor.TEXT_PRIMARY, SemanticColor.BG_ELEVATED, 4.5),
    ("text_secondary_on_surface", "次文本 / 卡片表面", SemanticColor.TEXT_SECONDARY, SemanticColor.BG_SURFACE, 4.5),
    ("text_on_accent", "强调色文本 / 强调背景", SemanticColor.TEXT_ON_ACCENT, SemanticColor.ACCENT, 3.0),
    ("focus_on_surface", "焦点环 / 卡片表面", SemanticColor.FOCUS_RING, SemanticColor.BG_SURFACE, 3.0),
    ("error_on_bg", "错误文本 / 错误底色", SemanticColor.ERROR, SemanticColor.ERROR_BG, 4.5),
    ("warning_on_bg", "警告文本 / 警告底色", SemanticColor.WARNING, SemanticColor.WARNING_BG, 4.5),
    ("success_on_bg", "成功文本 / 成功底色", SemanticColor.SUCCESS, SemanticColor.SUCCESS_BG, 4.5),
    ("info_on_bg", "信息文本 / 信息底色", SemanticColor.INFO, SemanticColor.INFO_BG, 4.5),
)


def contrast_pair_tokens(pair_id: str) -> Optional[Tuple[SemanticColor, SemanticColor]]:
    """Return (foreground_token, background_token) for a CORE_CONTRAST_PAIRS entry."""
    for pid, _label, fg_tok, bg_tok, _min_r in CORE_CONTRAST_PAIRS:
        if pid == pair_id:
            return (fg_tok, bg_tok)
    return None


def audit_theme_contrast(
    theme: Theme = Theme.LIGHT,
    widget: Optional[QWidget] = None,
) -> List[ContrastCheckResult]:
    """Audit core semantic foreground/background contrast pairs for the given theme."""
    results: List[ContrastCheckResult] = []
    theme_name = "dark" if theme == Theme.DARK else "light"
    for pair_id, label, fg_tok, bg_tok, min_ratio in CORE_CONTRAST_PAIRS:
        fg = semanticColor(fg_tok, theme, widget)
        bg = semanticColor(bg_tok, theme, widget)
        # Resolve translucent BG over BG_BASE for honest contrast estimation
        base = semanticColor(SemanticColor.BG_BASE, theme, widget)
        if bg.alpha() < 255:
            bg = composite_color(bg, base)
        ratio = contrast_ratio(fg, bg)
        grade = wcag_grade(ratio, largeText=(min_ratio <= 3.0))
        results.append(
            ContrastCheckResult(
                pairId=pair_id,
                label=label,
                theme=theme_name,
                ratio=round(ratio, 2),
                minRequired=min_ratio,
                grade=grade,
                passed=ratio >= min_ratio,
                fgHex=fg.name().upper(),
                bgHex=bg.name().upper(),
            )
        )
    return results


# ------------------------------------------------------------------
# Material capability probing & safe fallback
# ------------------------------------------------------------------
@dataclass(frozen=True)
class MaterialCapabilities:
    platform: str
    isOffscreen: bool
    windowsBuild: int
    supportsMica: bool
    supportsAcrylic: bool
    highContrastActive: bool
    note: str
    supportsMicaAlt: bool = False
    transparencyEnabled: bool = True
    powerSaverActive: bool = False


def detect_material_support() -> MaterialCapabilities:
    """Honest runtime probe for Mica/Mica Alt/Acrylic/high-contrast support without crashing."""
    env = probe_environment()
    hc_active = env.constraints.highContrast or (
        designTokens.materialMode() == MaterialMode.HIGH_CONTRAST
    )
    supports_mica = env.supportsMica
    supports_mica_alt = env.supportsMicaAlt
    supports_acrylic = env.supportsAcrylic
    if not (supports_mica or supports_acrylic):
        note = "当前为离屏、非 Windows 或系统版本不支持环境，Mica/Acrylic 自动降级为实色表面"
    elif hc_active:
        note = "高对比度模式已启用，原生材质将保持实色分层"
    elif not env.constraints.transparencyEnabled:
        note = f"Windows Build {env.windowsBuild}：系统透明效果已关闭，将自动降级为实色表面"
    elif env.constraints.powerSaver:
        note = f"Windows Build {env.windowsBuild}：省电模式已开启，将自动降级为实色表面"
    else:
        note = (
            f"Windows Build {env.windowsBuild}："
            f"Mica={'支持' if supports_mica else '不支持'}，"
            f"Mica Alt={'支持' if supports_mica_alt else '不支持'}，"
            f"Acrylic={'支持' if supports_acrylic else '不支持'}"
        )
    return MaterialCapabilities(
        platform=env.qpaPlatform or env.platform,
        isOffscreen=env.isOffscreen,
        windowsBuild=env.windowsBuild,
        supportsMica=supports_mica,
        supportsAcrylic=supports_acrylic,
        highContrastActive=hc_active,
        note=note,
        supportsMicaAlt=supports_mica_alt,
        transparencyEnabled=env.constraints.transparencyEnabled,
        powerSaverActive=env.constraints.powerSaver,
    )


def _caps_to_policy_env(caps: MaterialCapabilities) -> MaterialEnvironment:
    platform_str = "win32" if (not caps.isOffscreen and caps.windowsBuild > 0) else str(caps.platform).lower()
    if platform_str in ("windows", "win", "win32"):
        platform_str = "win32"
    supports_dwm = (
        platform_str == "win32"
        and not caps.isOffscreen
        and caps.windowsBuild >= 22621
        and (caps.supportsMica or caps.supportsAcrylic or caps.supportsMicaAlt)
    )
    supports_legacy_mica = platform_str == "win32" and not caps.isOffscreen and bool(caps.supportsMica)
    supports_legacy_acrylic = platform_str == "win32" and not caps.isOffscreen and bool(caps.supportsAcrylic)
    return MaterialEnvironment(
        platform=platform_str,
        qpaPlatform=str(caps.platform).lower(),
        isOffscreen=bool(caps.isOffscreen),
        windowsBuild=int(caps.windowsBuild),
        supportsDwmSystemBackdrop=supports_dwm,
        supportsLegacyMica=supports_legacy_mica,
        supportsLegacyAcrylic=supports_legacy_acrylic,
        allowLegacyCompat=(not supports_dwm and (supports_legacy_mica or supports_legacy_acrylic)),
        constraints=SystemConstraints(
            highContrast=bool(caps.highContrastActive),
            transparencyEnabled=bool(getattr(caps, "transparencyEnabled", True)),
            transparencyVerified=True,
            powerSaver=bool(getattr(caps, "powerSaverActive", False)),
            powerSaverVerified=True,
        ),
    )


def resolve_effective_material(
    requested: Optional[MaterialMode] = None,
    widget: Optional[QWidget] = None,
    caps: Optional[MaterialCapabilities] = None,
) -> Tuple[MaterialMode, str]:
    """Resolve effective material mode with safe solid fallback and explanation."""
    mode = normalize_material_mode(requested) if requested is not None else designTokens.resolveMaterialMode(widget)
    env = _caps_to_policy_env(caps) if caps is not None else probe_environment()
    app_hc = (mode == MaterialMode.HIGH_CONTRAST) or (
        requested is None and designTokens.resolveMaterialMode(widget) == MaterialMode.HIGH_CONTRAST
    )
    decision = MaterialPolicy.resolve(
        window_request=mode,
        env=env,
        app_high_contrast=app_hc,
    )
    return decision.effective, decision.note


@dataclass(frozen=True)
class WindowMaterialApplyResult:
    """Result of attempting to apply a window-level DWM backdrop material."""

    requested: MaterialMode
    effective: MaterialMode
    appliedToWindow: bool
    backend: str
    note: str
    apiAccepted: Optional[bool] = None
    readback: Optional[int] = None
    fallbackReason: str = ""
    status: str = ""
    code: int = 0
    generation: int = 0
    source: str = ""


_DWMWA_USE_IMMERSIVE_DARK_MODE = 20


def apply_window_material_effect(
    widget: Optional[QWidget],
    mode: MaterialMode,
    *,
    is_dark: Optional[bool] = None,
    acrylic_opacity: float = 0.72,
    caps: Optional[MaterialCapabilities] = None,
) -> WindowMaterialApplyResult:
    """Apply (or clear) native Windows Mica/Mica Alt/Acrylic backdrop via WindowMaterialController.

    Returns an honest WindowMaterialApplyResult including apiAccepted, readback,
    fallbackReason, and status. Lazily binds the window controller to avoid
    common -> window circular imports.
    """
    req_mode = normalize_material_mode(mode) or MaterialMode.SOLID
    target = widget.window() if widget is not None else None

    if target is None:
        effective, base_note = resolve_effective_material(req_mode, widget=None, caps=caps)
        is_native = req_mode in (MaterialMode.MICA, MaterialMode.MICA_ALT, MaterialMode.ACRYLIC, MaterialMode.AUTO)
        return WindowMaterialApplyResult(
            requested=req_mode,
            effective=MaterialMode.SOLID if is_native else effective,
            appliedToWindow=False,
            backend="none",
            note="无顶层窗口，已降级为实色表面" if is_native else base_note,
            apiAccepted=False if is_native else True,
            readback=None,
            fallbackReason="no_window" if is_native else "",
            status="solid_fallback" if is_native else ("high_contrast" if effective == MaterialMode.HIGH_CONTRAST else "solid"),
            code=0,
            generation=0,
            source="legacy_api",
        )

    from ..window.material_controller import controller_for

    ctrl = controller_for(target)
    if ctrl is None:
        return WindowMaterialApplyResult(
            requested=req_mode,
            effective=MaterialMode.SOLID,
            appliedToWindow=False,
            backend="none",
            note="窗口对象已失效，无法应用材质",
            apiAccepted=False,
            readback=None,
            fallbackReason="invalid_window",
            status="solid_fallback",
            code=-1,
            generation=0,
            source="legacy_api",
        )

    return ctrl.apply_legacy_request(
        req_mode,
        is_dark=is_dark,
        acrylic_opacity=acrylic_opacity,
        caps=caps,
    )


def restore_window_material_effect(
    widget: Optional[QWidget],
    previous_mode: Optional[MaterialMode],
    *,
    is_dark: Optional[bool] = None,
) -> WindowMaterialApplyResult:
    """Restore a widget's top-level window to its previous material mode (or inherit if None)."""
    if previous_mode is None and widget is not None:
        target = widget.window()
        if target is not None:
            from ..window.material_controller import controller_for

            ctrl = controller_for(target)
            if ctrl is not None:
                return ctrl.set_request(None)
    return apply_window_material_effect(widget, previous_mode or MaterialMode.SOLID, is_dark=is_dark)


# ------------------------------------------------------------------
# Native Windows title-bar (non-client frame) dark-mode sync
# ------------------------------------------------------------------
_DWMWA_USE_IMMERSIVE_DARK_MODE_LEGACY = 19
_NATIVE_FRAME_WINDOW_TYPES = (
    int(Qt.Window),
    int(Qt.Dialog),
    int(Qt.Sheet),
    int(Qt.Drawer),
    int(Qt.SplashScreen),
)


def _is_offscreen_platform(app: Optional[QApplication] = None) -> bool:
    app = app or QApplication.instance()
    if app is None:
        return False
    try:
        return str(app.platformName()).lower() in ("offscreen", "minimal")
    except Exception:
        return False


def _call_dwm_set_window_attribute(hwnd: int, attr: int, is_dark: bool) -> int:
    """Invoke DwmSetWindowAttribute(hwnd, attr, 0/1, 4); returns the HRESULT int."""
    import ctypes
    from ctypes import wintypes

    fn = ctypes.windll.dwmapi.DwmSetWindowAttribute
    fn.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    fn.restype = ctypes.c_long
    value = ctypes.c_int(1 if is_dark else 0)
    ptr = ctypes.cast(ctypes.byref(value), ctypes.c_void_p)
    hr = fn(
        wintypes.HWND(int(hwnd)),
        wintypes.DWORD(int(attr)),
        ptr,
        wintypes.DWORD(4),
    )
    return int(hr)


def _request_dwm_dark_titlebar(hwnd: int, is_dark: bool) -> bool:
    """Call DwmSetWindowAttribute for the dark-frame attribute (20, fallback 19)."""
    if sys.platform != "win32" or not hwnd:
        return False
    for attr in (_DWMWA_USE_IMMERSIVE_DARK_MODE, _DWMWA_USE_IMMERSIVE_DARK_MODE_LEGACY):
        try:
            if _call_dwm_set_window_attribute(int(hwnd), int(attr), bool(is_dark)) == 0:
                return True
        except Exception:
            continue
    return False


def _resolve_native_frame_hwnd(window: QWidget, *, allow_create: bool) -> int:
    """Return a live HWND without re-creating one during WinIdChange/closing.

    ``internalWinId()`` reads the existing native handle. During close/destruction
    Qt can still expose ``windowHandle()`` while ``internalWinId()`` is already 0;
    calling ``winId()`` in that state forces a new native window and re-enters
    WinIdChange, promoting sibling widgets to native QWidgetWindows (ghost HWNDs).
    Hidden child dialogs (e.g. CommandPalette) and popups must not force creation
    either. Only explicit calls on an uncreated parentless top-level window may
    create the handle for backward compatibility.
    """
    try:
        hwnd = int(window.internalWinId())
    except Exception:
        return 0
    if hwnd > 0:
        return hwnd
    try:
        if window.windowHandle() is not None:
            return 0
        if window.parentWidget() is not None:
            return 0
    except Exception:
        return 0
    if not allow_create:
        return 0
    try:
        return int(window.winId())
    except Exception:
        return 0


def apply_native_window_frame_theme(target, is_dark: Optional[bool] = None) -> bool:
    """Request a dark/light native Windows title bar for a top-level widget or HWND.

    Uses ``DWMWA_USE_IMMERSIVE_DARK_MODE`` (20, Windows 10 2004+/11) with a
    fallback to the legacy attribute 19. Returns True when DWM accepted the request.
    No-op (False) on non-Windows or offscreen/minimal platforms.
    """
    if sys.platform != "win32":
        return False
    if isinstance(target, int):
        app = QApplication.instance()
        if app is not None and _is_offscreen_platform(app):
            return False
        hwnd = int(target)
    elif isinstance(target, QWidget):
        if _is_offscreen_platform():
            return False
        try:
            window = target.window()
            if window is None or not _has_native_frame(window):
                return False
            hwnd = _resolve_native_frame_hwnd(window, allow_create=True)
            if hwnd <= 0:
                return False
        except Exception:
            return False
    else:
        if target is None or not hasattr(target, "winId"):
            return False
        try:
            hwnd = int(target.winId())
        except Exception:
            return False
    if is_dark is None:
        is_dark = isDarkThemeMode()
    return _request_dwm_dark_titlebar(hwnd, bool(is_dark))


def _has_native_frame(widget: QWidget) -> bool:
    try:
        if not widget.isWindow():
            return False
        # Popup/Tool/ToolTip window types share the Window flag bit, so inspect
        # the masked window type instead of testing flag intersections.
        return int(widget.windowType()) in _NATIVE_FRAME_WINDOW_TYPES
    except Exception:
        return False


class _NativeWindowFrameThemeFilter(QObject):
    """Keep native-framed top-level windows in sync when they are shown/created."""

    def eventFilter(self, obj, event) -> bool:
        try:
            if event.type() in (QEvent.Show, QEvent.WinIdChange):
                if isinstance(obj, QWidget) and _has_native_frame(obj):
                    if _resolve_native_frame_hwnd(obj, allow_create=False) > 0:
                        apply_native_window_frame_theme(obj)
        except Exception:
            pass
        return False


_native_frame_filter: Optional[_NativeWindowFrameThemeFilter] = None


def install_native_frame_theme_sync(app: Optional[QApplication] = None) -> bool:
    """Install an application-wide filter that syncs native title bars with the theme."""
    global _native_frame_filter
    if sys.platform != "win32" or _is_offscreen_platform(app):
        return False
    app = app or QApplication.instance()
    if app is None:
        return False
    if _native_frame_filter is None or _native_frame_filter.parent() is not app:
        if _native_frame_filter is not None:
            try:
                _native_frame_filter.deleteLater()
            except Exception:
                pass
        _native_frame_filter = _NativeWindowFrameThemeFilter(app)
        app.installEventFilter(_native_frame_filter)
    sync_native_window_frames(app)
    return True


def sync_native_window_frames(
    app: Optional[QApplication] = None,
    *,
    is_dark: Optional[bool] = None,
) -> int:
    """Apply the current (or explicit) frame theme to all native-framed top-level windows."""
    if sys.platform != "win32":
        return 0
    app = app or QApplication.instance()
    if app is None or _is_offscreen_platform(app):
        return 0
    count = 0
    for widget in app.topLevelWidgets():
        try:
            if (
                _has_native_frame(widget)
                and _resolve_native_frame_hwnd(widget, allow_create=False) > 0
                and apply_native_window_frame_theme(widget, is_dark)
            ):
                count += 1
        except Exception:
            continue
    return count


# CamelCase public aliases for direct import from fluentkit
def applyNativeWindowFrameTheme(target, isDark: Optional[bool] = None) -> bool:
    return apply_native_window_frame_theme(target, is_dark=isDark)


def syncNativeWindowFrames(app: Optional[QApplication] = None, *, isDark: Optional[bool] = None) -> int:
    return sync_native_window_frames(app, is_dark=isDark)


def installNativeWindowFrameSync(app: Optional[QApplication] = None) -> bool:
    return install_native_frame_theme_sync(app)


# ------------------------------------------------------------------
# DPI & logical font metrics (avoid double-scaling QSS px sizes)
# ------------------------------------------------------------------
@dataclass(frozen=True)
class DpiMetricsSnapshot:
    dpr: float
    logicalDpiX: float
    logicalDpiY: float
    sampleFontPx: int
    lineHeightPx: float
    elidedSample: str


def dpi_scale_snapshot(widget: Optional[QWidget] = None, fontSizePx: int = 13) -> DpiMetricsSnapshot:
    """Capture logical DPI/font metrics for cross-monitor verification."""
    dpr = 1.0
    ldx = 96.0
    ldy = 96.0
    if widget is not None:
        try:
            dpr = float(widget.devicePixelRatioF()) or 1.0
            ldx = float(widget.logicalDpiX()) or 96.0
            ldy = float(widget.logicalDpiY()) or 96.0
        except Exception:
            pass
    font = getFont(fontSizePx)
    fm = QFontMetricsF(font)
    sample = "中文English混排 -123.45 mm"
    return DpiMetricsSnapshot(
        dpr=round(dpr, 2),
        logicalDpiX=round(ldx, 1),
        logicalDpiY=round(ldy, 1),
        sampleFontPx=int(fontSizePx),
        lineHeightPx=round(float(fm.height()), 2),
        elidedSample=fm.elidedText(sample, Qt.ElideRight, 140.0),
    )


# ------------------------------------------------------------------
# Lightweight keyboard & ARIA audit
# ------------------------------------------------------------------
@dataclass(frozen=True)
class A11yIssue:
    widgetName: str
    widgetClass: str
    severity: str
    message: str


def audit_widget_accessibility(root: QWidget) -> List[A11yIssue]:
    """Scan interactive descendants for missing accessible names or bad focus policy."""
    issues: List[A11yIssue] = []
    if root is None:
        return issues
    interactive_classes = (
        "QPushButton",
        "QToolButton",
        "QLineEdit",
        "QComboBox",
        "QCheckBox",
        "QRadioButton",
        "QSlider",
        "QSpinBox",
        "QDoubleSpinBox",
        "QAbstractButton",
    )
    for w in root.findChildren(QWidget):
        cls = w.metaObject().className()
        is_interactive = any(w.inherits(c) for c in interactive_classes)
        if not is_interactive or not w.isVisibleTo(root):
            continue
        name = w.objectName() or cls
        acc_name = w.accessibleName().strip()
        has_text = bool(getattr(w, "text", lambda: "")()) if hasattr(w, "text") else False
        tooltip = w.toolTip().strip()
        if not (acc_name or has_text or tooltip):
            issues.append(A11yIssue(name, cls, "warning", "交互控件缺少 accessibleName / 文本 / toolTip"))
        if w.isEnabled() and w.focusPolicy() == Qt.NoFocus:
            # Skip internal sub-buttons inside combo boxes/line edits
            parent_cls = w.parentWidget().metaObject().className() if w.parentWidget() else ""
            if "SpinBox" not in parent_cls and "LineEdit" not in parent_cls and "ComboBox" not in parent_cls:
                issues.append(A11yIssue(name, cls, "info", "已启用控件的 focusPolicy 为 NoFocus，键盘无法 Tab 到达"))
    return issues


# ------------------------------------------------------------------
# Structured M13.1 token & hardcoded baseline audit table
# ------------------------------------------------------------------
@dataclass(frozen=True)
class TokenAuditRow:
    control: str
    state: str
    token: str
    hardcodedBaseline: str
    sourceFile: str
    status: str


def build_token_audit_rows() -> List[TokenAuditRow]:
    """Return the M13.1 control/state/token audit snapshot verified against this repo."""
    return [
        TokenAuditRow("TopNavigationBar / PageTab", "普通 / 悬停 / 选中 / 焦点", "BG_HOVER / BG_SELECTED / FOCUS_RING / navItemHeight", "lightSelectedColor / darkSelectedColor 初始为空 QColor()", "fluentkit/components/navigation/top_navigation_bar.py", "已接入令牌，支持 FOCUS_RING 与局部覆盖"),
        TokenAuditRow("CommandBar / CommandButton", "普通 / 按下 / 禁用 / 溢出", "commandBarHeight / commandSpacing / BG_HOVER / BG_PRESSED", "0 处颜色字面量（禁用阴影已改用 QColor(Qt.transparent)）", "fluentkit/components/widgets/command_bar.py", "已订阅 designTokens，无硬编码颜色"),
        TokenAuditRow("RoundMenu / CheckableMenu", "边框 / 文字 / 阴影 / 单选点", "BORDER_SUBTLE / TEXT_PRIMARY / TEXT_SECONDARY / BG_MASK", "Python 侧已迁移（0 处 QColor 字面量）；menu.qss 见豁免清单", "fluentkit/components/widgets/menu.py", "Python 侧已迁移；QSS 容器底色/边框列入显式豁免"),
        TokenAuditRow("PushButton / PrimaryPushButton", "普通 / 悬停 / 按下 / 禁用", "TEXT_PRIMARY / BG_SURFACE / ACCENT / BG_DISABLED", "button.qss 浅/深各 43 处色值字面量（62 文件共 663 处）", "fluentkit/_rc/qss/light/button.qss", "已提供 legacy compat 桥接，QSS 列入显式豁免与回归检查"),
        TokenAuditRow("LineEdit / SpinBox / ComboBox", "普通 / 焦点 / 错误 / 禁用", "BORDER_DEFAULT / FOCUS_RING / ERROR / ERROR_BG", "line_edit.qss(13) / spin_box.qss(13) / combo_box.qss(12)", "fluentkit/_rc/qss/light/*.qss", "已提供 input_form 适配器，QSS 列入显式豁免"),
        TokenAuditRow("FluentDataGrid", "表头 / 交替行 / 选中 / 状态列 / 高对比度", "gridHeaderHeight / tableRowHeight / BG_SELECTED / FOCUS_RING", "已接入 designTokens（0 处 hex 硬编码）", "fluentkit/components/widgets/data_grid.py", "已订阅 designTokens，高对比度下加粗表头边框并采用 FOCUS_RING 指示"),
        TokenAuditRow("FluentForm", "标签 / 帮助 / 报错 / 聚焦", "formFieldSpacing / formLabelFontSize / ERROR / ERROR_BG", "已接入 designTokens（0 处 hex 硬编码）", "fluentkit/components/widgets/fluent_form.py", "已订阅 designTokens，错误态已联结控件 accessibleDescription"),
        TokenAuditRow("AdaptiveLayout", "断点边距 / 折叠栏", "adaptiveGutter / adaptiveCompactMargin / adaptivePanelCollapsedWidth", "0 处硬编码色值", "fluentkit/components/layout/adaptive_layout.py", "解耦，保持原 API"),
        TokenAuditRow("LiberGalleryWindow", "顶栏 / 侧栏 / 标签页", "BG_BASE / BG_ALT / BG_SURFACE / BORDER_SUBTLE / ACCENT", "ACCENT_PRESETS 5 组预设 hex（#009faa 等）", "examples/liber_gallery/gallery_window.py", "顶栏新增主题设计器入口按钮"),
    ]


def token_catalog_summary() -> Dict[str, Any]:
    """Return counts of currently defined semantic color, metric, motion, and material tokens."""
    metric_keys = sorted({k for d in DENSITY_METRICS.values() for k in d.keys()})
    return {
        "semanticColors": len(SemanticColor),
        "metrics": len(metric_keys),
        "metricNames": metric_keys,
        "motionTokens": len(MOTION_DURATIONS),
        "materialModes": len(MaterialMode),
    }
