# coding:utf-8
"""Thin contract bridge & surface diagnostics for Gallery and Theme Designer.

Uses only public/contract interfaces without duplicating controller policy or
touching Win32 APIs directly:
- ``qfluentwidgets.window.material_controller.controller_for`` (lazy import / injected)
- ``qfluentwidgets.common.material_surface.surface_color`` & ``effects_allowed`` (lazy import / injected)
- ``qfluentwidgets.common.theme_a11y.detect_material_support`` & ``resolve_effective_material``
"""

from __future__ import annotations

from dataclasses import dataclass
import importlib
import importlib.util
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractScrollArea, QFrame, QLabel, QWidget

from ...common.config import Theme, isDarkThemeMode
from ...common.design_tokens import MaterialMode, SemanticColor, designTokens, semanticColor
from ...common.theme_a11y import MaterialCapabilities, detect_material_support, resolve_effective_material


ALL_MATERIAL_MODE_VALUES: Tuple[str, ...] = (
    "auto",
    "solid",
    "mica",
    "mica_alt",
    "acrylic",
    "high_contrast",
)

DWM_BACKDROP_READBACK_NAMES: Dict[int, str] = {
    0: "DWMSBT_AUTO (0)",
    1: "DWMSBT_NONE (1)",
    2: "DWMSBT_MAINWINDOW / Mica (2)",
    3: "DWMSBT_TRANSIENTWINDOW / Acrylic (3)",
    4: "DWMSBT_TABBEDWINDOW / Mica Alt (4)",
}

STATUS_LABELS: Dict[str, str] = {
    "pending_handle": "等待句柄",
    "waiting_handle": "等待句柄",
    "requested": "已请求",
    "verified": "属性已核对",
    "readback_verified": "属性已核对",
    "unverified": "未能核验",
    "solid_fallback": "实色回退",
    "fallback": "实色回退",
    "solid": "实色",
    "high_contrast": "高对比度实色",
}

_LEGACY_MODE_ALIASES: Dict[str, str] = {
    "disable": "solid",
    "disabled": "solid",
    "none": "solid",
    "solid": "solid",
    "auto": "auto",
    "mica": "mica",
    "micaalt": "mica_alt",
    "mica_alt": "mica_alt",
    "mica-alt": "mica_alt",
    "tabbed": "mica_alt",
    "acrylic": "acrylic",
    "high_contrast": "high_contrast",
    "high-contrast": "high_contrast",
    "highcontrast": "high_contrast",
}

_SURFACE_ROLE_FALLBACK_TOKEN: Dict[str, SemanticColor] = {
    "base": SemanticColor.BG_BASE,
    "nav": SemanticColor.BG_ALT,
    "content": SemanticColor.BG_SURFACE,
    "card": SemanticColor.BG_SURFACE,
    "input": SemanticColor.BG_SURFACE,
    "popup": SemanticColor.BG_ELEVATED,
    "data": SemanticColor.BG_BASE,
}

_BG_QSS_RE = re.compile(r"background(?:-color)?\s*:\s*([^;\}]+)", re.IGNORECASE)
_RGBA_ZERO_RE = re.compile(
    r"rgba\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*(?:0(?:\.0+)?)\s*\)",
    re.IGNORECASE,
)
_STANDARD_PAINTER_BASES = (QWidget, QFrame, QLabel, QAbstractScrollArea)


# ------------------------------------------------------------------
# Mode normalization & enum safety
# ------------------------------------------------------------------
def normalize_material_value(value: Any) -> Optional[str]:
    """Normalize MaterialMode, legacy string, or None to canonical lowercase str or None."""
    if value is None:
        return None
    if isinstance(value, MaterialMode):
        return value.value.lower()
    raw = str(value).strip()
    if not raw:
        return None
    low = raw.lower()
    if low in ("inherit", "default", "global"):
        return None
    return _LEGACY_MODE_ALIASES.get(low, low)


def to_material_mode_or_str(value: Any) -> Any:
    """Return MaterialMode member when defined in current enum, else lowercase str/None."""
    norm = normalize_material_value(value)
    if norm is None:
        return None
    for member in MaterialMode:
        if member.value == norm:
            return member
    return norm


def to_baseline_material_mode(value: Any, *, fallback: MaterialMode = MaterialMode.SOLID) -> MaterialMode:
    """Map mode string/enum to a MaterialMode member present in the current baseline."""
    norm = normalize_material_value(value)
    if norm is None:
        return fallback
    for member in MaterialMode:
        if member.value == norm:
            return member
    if norm == "mica_alt":
        return MaterialMode.MICA
    if norm == "auto":
        return MaterialMode.MICA if detect_material_support().supportsMica else fallback
    return fallback


def enum_supports_extended_modes() -> bool:
    vals = {m.value for m in MaterialMode}
    return "auto" in vals and "mica_alt" in vals


def format_readback(readback: Optional[int]) -> str:
    if readback is None:
        return "未回读"
    try:
        iv = int(readback)
    except (TypeError, ValueError):
        return str(readback)
    return DWM_BACKDROP_READBACK_NAMES.get(iv, f"属性值 {iv}")


def format_status_label(status: Optional[str]) -> str:
    if not status:
        return "未能核验"
    return STATUS_LABELS.get(str(status).strip().lower(), str(status))


# ------------------------------------------------------------------
# Lazy contract accessors (never swallow real runtime errors)
# ------------------------------------------------------------------
def get_controller_for(
    window: Optional[QWidget],
    *,
    factory: Optional[Callable[[QWidget], Any]] = None,
) -> Optional[Any]:
    """Return unified material controller for top-level window, or None if module absent."""
    if window is None:
        return None
    top = window.window() if hasattr(window, "window") else window
    if top is None:
        return None
    if factory is not None:
        return factory(top)
    try:
        mod = importlib.import_module("qfluentwidgets.window.material_controller")
    except ModuleNotFoundError as exc:
        if exc.name in ("qfluentwidgets.window.material_controller", "material_controller"):
            return None
        raise
    fn = getattr(mod, "controller_for", None)
    return fn(top) if callable(fn) else None


def get_effects_allowed(
    widget: Optional[QWidget],
    *,
    checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
) -> Tuple[bool, str]:
    """Return (allowed, source) via common.material_surface or honest baseline fallback."""
    if checker is not None:
        return bool(checker(widget)), "material_surface.effects_allowed"
    try:
        mod = importlib.import_module("qfluentwidgets.common.material_surface")
    except ModuleNotFoundError as exc:
        if exc.name not in ("qfluentwidgets.common.material_surface", "material_surface"):
            raise
        mod = None
    if mod is not None:
        fn = getattr(mod, "effects_allowed", None)
        if callable(fn):
            return bool(fn(widget)), "common.material_surface.effects_allowed"

    top = widget.window() if widget is not None else None
    prop = top.property("fluentMaterial") if top is not None else None
    if isinstance(prop, str) and prop.strip():
        low = prop.strip().lower()
        return low in ("mica", "mica_alt", "acrylic"), f"window.fluentMaterial={low}"

    caps = detect_material_support()
    if caps.isOffscreen or not (caps.supportsMica or caps.supportsAcrylic):
        return False, "detect_material_support"
    eff, _ = resolve_effective_material(widget=widget, caps=caps)
    if eff in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
        return False, f"materialMode={eff.value}"
    native_active = bool(top.property("_m13NativeBackdropActive")) if top is not None else False
    return native_active, "window._m13NativeBackdropActive"


def get_surface_color(
    widget: Optional[QWidget],
    role: str,
    state: str = "normal",
    *,
    theme: Optional[Theme] = None,
    resolver: Optional[Callable[..., QColor]] = None,
    effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
) -> Tuple[QColor, str]:
    """Resolve surface QColor for role (base/nav/content/card/input/popup/data) + provenance."""
    role_key = str(role or "content").strip().lower()
    if role_key not in _SURFACE_ROLE_FALLBACK_TOKEN:
        role_key = "content"
    state_key = str(state or "normal").strip().lower()

    if resolver is not None:
        c = QColor(resolver(widget, role_key, state_key))
        if c.isValid():
            return c, f"material_surface.surface_color({role_key}, {state_key})"

    if theme is None:
        try:
            mod = importlib.import_module("qfluentwidgets.common.material_surface")
        except ModuleNotFoundError as exc:
            if exc.name not in ("qfluentwidgets.common.material_surface", "material_surface"):
                raise
            mod = None
        if mod is not None:
            fn = getattr(mod, "surface_color", None)
            if callable(fn):
                c = QColor(fn(widget, role_key, state_key))
                if c.isValid():
                    return c, f"common.material_surface.surface_color({role_key}, {state_key})"

    eff_theme = theme if theme is not None else (Theme.DARK if isDarkThemeMode() else Theme.LIGHT)
    tok = _SURFACE_ROLE_FALLBACK_TOKEN[role_key]
    if state_key == "hover":
        tok = SemanticColor.BG_HOVER
    elif state_key == "pressed":
        tok = SemanticColor.BG_PRESSED
    elif state_key == "selected":
        tok = SemanticColor.BG_SELECTED
    elif state_key == "disabled":
        tok = SemanticColor.BG_DISABLED

    color = QColor(semanticColor(tok, eff_theme, widget))
    allowed, _ = get_effects_allowed(widget, checker=effects_checker)
    if allowed and state_key == "normal":
        alpha_map = {
            "base": 0,
            "nav": 175,
            "content": 140,
            "card": 185,
            "input": 215,
            "popup": 230,
            "data": 210,
        }
        color.setAlpha(alpha_map.get(role_key, color.alpha()))
        return color, f"semanticColor({tok.name}, alpha={color.alpha()})"
    return color, f"semanticColor({tok.name})"


# ------------------------------------------------------------------
# Honest material snapshot & environment probes
# ------------------------------------------------------------------
@dataclass(frozen=True)
class MaterialDiagnosticSnapshot:
    windowTitle: str
    windowClass: str
    requested: str
    effective: str
    backend: str
    apiAccepted: Optional[bool]
    readback: Optional[int]
    status: str
    statusLabel: str
    fallbackReason: str
    fluentMaterialProperty: Optional[str]
    controllerConnected: bool
    effectsAllowed: bool
    effectsSource: str

    def isTranslucentBackdropActive(self) -> bool:
        """True ONLY when native backdrop is honestly accepted and active."""
        if not self.effectsAllowed:
            return False
        if self.effective not in ("mica", "mica_alt", "acrylic"):
            return False
        if self.apiAccepted is not True:
            return False
        if self.backend.lower() in ("fallback", "none", "solid", "high_contrast"):
            return False
        return True


def extract_material_snapshot(
    window: Optional[QWidget],
    *,
    result: Any = None,
    controller: Any = None,
    requested_override: Optional[str] = None,
    caps: Optional[MaterialCapabilities] = None,
    effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
) -> MaterialDiagnosticSnapshot:
    """Build an honest diagnostic snapshot from controller.result / result / detect_material_support."""
    top = window.window() if window is not None else None
    title = ""
    cls_name = "None"
    prop_val: Optional[str] = None
    if top is not None:
        try:
            title = top.windowTitle() or top.objectName() or type(top).__name__
            cls_name = type(top).__name__
            raw_prop = top.property("fluentMaterial")
            if isinstance(raw_prop, str) and raw_prop.strip():
                prop_val = raw_prop.strip().lower()
        except RuntimeError:
            pass

    res = result if result is not None else (getattr(controller, "result", None) if controller is not None else None)
    allowed, allowed_src = get_effects_allowed(top, checker=effects_checker)
    info = caps or detect_material_support()

    if res is not None:
        req = normalize_material_value(getattr(res, "requested", requested_override)) or "inherit"
        eff = normalize_material_value(getattr(res, "effective", None)) or prop_val or "solid"
        backend = str(getattr(res, "backend", "") or "unknown")
        api_accepted = getattr(res, "apiAccepted", None)
        if api_accepted is None:
            api_accepted = getattr(res, "appliedToWindow", None)
        if api_accepted is not None:
            api_accepted = bool(api_accepted)
        readback = getattr(res, "readback", None)
        fallback_reason = str(
            getattr(res, "fallbackReason", None)
            or getattr(res, "reason", None)
            or getattr(res, "note", "")
            or ""
        )
        raw_status = getattr(res, "status", None)
        if raw_status:
            status = str(raw_status)
        elif top is not None and not top.testAttribute(Qt.WA_WState_Created):
            status = "pending_handle"
        elif api_accepted is False or (eff in ("solid", "high_contrast") and req in ("mica", "mica_alt", "acrylic")):
            status = "solid_fallback"
        elif readback is not None and api_accepted:
            status = "verified"
        elif api_accepted:
            status = "requested"
        else:
            status = eff if eff in ("solid", "high_contrast") else "unverified"
    else:
        req = normalize_material_value(requested_override) or designTokens.materialMode().value
        eff_enum, base_note = resolve_effective_material(to_baseline_material_mode(req), widget=top, caps=info)
        eff = prop_val or eff_enum.value
        readback = None
        if top is not None and not top.testAttribute(Qt.WA_WState_Created):
            status = "pending_handle"
            backend = "none"
            api_accepted = None
            fallback_reason = "窗口尚未创建原生句柄"
        elif eff != req and req in ("mica", "mica_alt", "acrylic"):
            status = "solid_fallback"
            backend = "fallback"
            api_accepted = False
            fallback_reason = base_note
        elif eff in ("solid", "high_contrast"):
            status = eff
            backend = eff
            api_accepted = False if req in ("mica", "mica_alt", "acrylic") else None
            fallback_reason = base_note
        else:
            status = "unverified"
            backend = "unverified"
            api_accepted = None
            fallback_reason = base_note

    return MaterialDiagnosticSnapshot(
        windowTitle=title,
        windowClass=cls_name,
        requested=req,
        effective=eff,
        backend=backend,
        apiAccepted=api_accepted,
        readback=readback,
        status=status,
        statusLabel=format_status_label(status),
        fallbackReason=fallback_reason,
        fluentMaterialProperty=prop_val,
        controllerConnected=controller is not None,
        effectsAllowed=allowed,
        effectsSource=allowed_src,
    )


def is_acrylic_opacity_adjustable(snapshot: MaterialDiagnosticSnapshot) -> Tuple[bool, str]:
    """Return (adjustable, reason) per Section 4.2 item 4."""
    backend_low = snapshot.backend.lower()
    if snapshot.effective != "acrylic":
        return False, f"当前实际材质为 {snapshot.effective}（非亚克力），不透明度滑块已禁用"
    if not snapshot.apiAccepted:
        return False, "亚克力材质未获后端接受（实色回退），不透明度参数不生效"
    if "dwm" in backend_low or "systembackdrop" in backend_low:
        return False, "系统原生 DWM 材质由系统控制不透明度，不可调节"
    if any(k in backend_low for k in ("wca", "window-effect-acrylic", "local", "tint")):
        return True, f"当前后端 ({snapshot.backend}) 支持调节亚克力着色不透明度"
    return False, f"后端 {snapshot.backend} 不支持着色不透明度调节，滑块已禁用"


def probe_local_blur_dependencies() -> Dict[str, Any]:
    """Probe optional Pillow / NumPy / SciPy packages for local in-app AcrylicBrush blur."""
    packages = (("PIL", "Pillow"), ("numpy", "NumPy"), ("scipy", "SciPy"))
    status = {label: (importlib.util.find_spec(mod) is not None) for mod, label in packages}
    missing = [label for label, ok in status.items() if not ok]
    ready = not missing
    note = (
        "Pillow / NumPy / SciPy 均已安装，局部模糊可用（受宿主限制与实色偏好约束）"
        if ready
        else f"缺少局部模糊依赖：{', '.join(missing)}，局部亚克力回退实色"
    )
    return {"ready": ready, "packages": status, "missing": missing, "note": note}


def probe_system_restrictions(
    widget: Optional[QWidget] = None,
    *,
    caps: Optional[MaterialCapabilities] = None,
    snapshot: Optional[MaterialDiagnosticSnapshot] = None,
    effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
) -> List[str]:
    """Summarize system/platform restrictions from detect_material_support() and controller snapshot."""
    info = caps or detect_material_support()
    restrictions: List[str] = []

    if info.isOffscreen:
        restrictions.append(f"离屏渲染平台 ({info.platform})：禁用原生材质，强制实色回退")
    elif not info.supportsMica and not info.supportsAcrylic:
        restrictions.append(info.note)
    elif info.windowsBuild and info.windowsBuild < 22621:
        restrictions.append(f"Windows Build {info.windowsBuild} < 22621：缺公开 DWM 属性 38 保证")

    if info.highContrastActive or designTokens.materialMode() == MaterialMode.HIGH_CONTRAST:
        restrictions.append("高对比度模式已启用（关闭所有模糊与透明）")
    if designTokens.materialMode() == MaterialMode.SOLID:
        restrictions.append("全局偏好为实色 (solid)：关闭窗口与弹层模糊")

    if snapshot is not None and snapshot.fallbackReason and snapshot.status in ("solid_fallback", "fallback", "unverified"):
        restrictions.append(f"控制器报告：{snapshot.fallbackReason}")

    allowed, src = get_effects_allowed(widget, checker=effects_checker)
    if not allowed:
        restrictions.append(f"effects_allowed = False（来源：{src}）")

    if not restrictions:
        restrictions.append(f"{info.note}（最终可见性仍取决于系统合成与窗口激活态）")
    return restrictions


# ------------------------------------------------------------------
# Diagnostic tree inspection (Section 5.2)
# ------------------------------------------------------------------
@dataclass(frozen=True)
class DiagnosticNode:
    widget: QWidget
    label: str
    isViewport: bool
    hasOpaqueFill: bool
    fillReason: str
    isCustomPaint: bool


@dataclass(frozen=True)
class WidgetSurfaceDiagnosis:
    targetWidget: QWidget
    targetLabel: str
    surfaceRole: str
    surfaceColor: QColor
    surfaceSource: str
    effectsAllowed: bool
    effectsSource: str
    firstOpaqueAncestor: Optional[DiagnosticNode]
    viewports: Tuple[DiagnosticNode, ...] = ()
    duplicateFills: Tuple[DiagnosticNode, ...] = ()
    customPaintWidgets: Tuple[DiagnosticNode, ...] = ()
    chain: Tuple[DiagnosticNode, ...] = ()


def _widget_display_label(w: QWidget) -> str:
    cls = type(w).__name__
    obj = w.objectName()
    return f"{cls}#{obj}" if obj else cls


def _is_scroll_viewport(w: QWidget) -> bool:
    parent = w.parentWidget()
    if isinstance(parent, QAbstractScrollArea):
        try:
            return parent.viewport() is w
        except Exception:
            return False
    return False


def _detect_fill(w: QWidget) -> Tuple[bool, bool, str]:
    """Return (is_opaque, has_any_fill, reason)."""
    reasons: List[str] = []
    is_opaque = False
    if w.testAttribute(Qt.WA_OpaquePaintEvent):
        reasons.append("WA_OpaquePaintEvent")
        is_opaque = True
    if w.autoFillBackground():
        pal_bg = w.palette().color(w.backgroundRole())
        if pal_bg.alpha() >= 250:
            reasons.append(f"autoFillBackground({pal_bg.name()})")
            is_opaque = True
        elif pal_bg.alpha() > 0:
            reasons.append(f"autoFillBackground(alpha={pal_bg.alpha()})")

    qss = w.styleSheet() or ""
    if qss:
        for m in _BG_QSS_RE.finditer(qss):
            val = m.group(1).strip()
            low = val.lower()
            if low in ("transparent", "none") or _RGBA_ZERO_RE.search(low):
                continue
            rgba_m = re.match(
                r"rgba\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*(\d+(?:\.\d+)?)\s*\)",
                low,
            )
            if rgba_m:
                av = float(rgba_m.group(1))
                alpha_255 = av * 255.0 if av <= 1.0 else av
                if alpha_255 >= 250:
                    reasons.append(f"QSS({val})")
                    is_opaque = True
                elif alpha_255 > 0:
                    reasons.append(f"QSS半透明填充({val})")
            else:
                reasons.append(f"QSS({val})")
                is_opaque = True
            break

    return is_opaque, bool(reasons), ", ".join(reasons)


def _is_custom_paint_widget(w: QWidget) -> bool:
    cls = type(w)
    if cls in _STANDARD_PAINTER_BASES:
        return False
    pe = getattr(cls, "paintEvent", None)
    if pe is None:
        return False
    return all(pe is not getattr(base, "paintEvent", None) for base in _STANDARD_PAINTER_BASES)


def infer_surface_role(widget: Optional[QWidget]) -> str:
    if widget is None:
        return "base"
    for prop in ("fluentSurfaceRole", "surfaceRole", "m13Role"):
        val = widget.property(prop)
        if isinstance(val, str) and val.strip():
            low = val.strip().lower()
            if low in _SURFACE_ROLE_FALLBACK_TOKEN:
                return low
            mapping = {"surface": "card", "alt": "nav", "elevated": "popup", "overlay": "popup", "commandbar": "content"}
            if low in mapping:
                return mapping[low]
    cls_low = type(widget).__name__.lower()
    if "nav" in cls_low:
        return "nav"
    if any(k in cls_low for k in ("menu", "flyout", "tooltip", "popup", "dialog", "overlay")):
        return "popup"
    if any(k in cls_low for k in ("table", "tree", "list", "grid", "chart", "canvas")):
        return "data"
    if any(k in cls_low for k in ("edit", "combo", "spin", "slider", "check", "switch", "button")):
        return "input"
    if "card" in cls_low:
        return "card"
    if widget.isWindow():
        return "base"
    return "content"


def diagnose_widget_surface(
    widget: QWidget,
    *,
    root: Optional[QWidget] = None,
    theme: Optional[Theme] = None,
    surface_resolver: Optional[Callable[..., QColor]] = None,
    effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
) -> WidgetSurfaceDiagnosis:
    """Inspect widget ancestor chain for surface source, opaque ancestors, viewports & overdraw."""
    stop_root = root if root is not None else widget.window()
    chain: List[DiagnosticNode] = []
    fill_nodes: List[DiagnosticNode] = []

    cur: Optional[QWidget] = widget
    visited = set()
    while cur is not None and id(cur) not in visited:
        visited.add(id(cur))
        is_vp = _is_scroll_viewport(cur)
        is_opaque, has_fill, fill_reason = _detect_fill(cur)
        node = DiagnosticNode(
            widget=cur,
            label=_widget_display_label(cur),
            isViewport=is_vp,
            hasOpaqueFill=is_opaque,
            fillReason=fill_reason,
            isCustomPaint=_is_custom_paint_widget(cur),
        )
        chain.append(node)
        if has_fill:
            fill_nodes.append(node)
        if cur is stop_root:
            break
        cur = cur.parentWidget()

    role = infer_surface_role(widget)
    scolor, ssource = get_surface_color(
        widget, role, "normal", theme=theme,
        resolver=surface_resolver, effects_checker=effects_checker,
    )
    allowed, asource = get_effects_allowed(widget, checker=effects_checker)
    return WidgetSurfaceDiagnosis(
        targetWidget=widget,
        targetLabel=_widget_display_label(widget),
        surfaceRole=role,
        surfaceColor=scolor,
        surfaceSource=ssource,
        effectsAllowed=allowed,
        effectsSource=asource,
        firstOpaqueAncestor=next((n for n in chain if n.hasOpaqueFill), None),
        viewports=tuple(n for n in chain if n.isViewport),
        duplicateFills=tuple(fill_nodes) if len(fill_nodes) >= 2 else (),
        customPaintWidgets=tuple(n for n in chain if n.isCustomPaint),
        chain=tuple(chain),
    )


# ------------------------------------------------------------------
# Legacy draft compatibility helpers (Section 4.2 item 5)
# ------------------------------------------------------------------
def normalize_legacy_draft_dict(raw: Any) -> Tuple[Any, List[str]]:
    """Normalize legacy draft JSON fields without mutating caller input."""
    if not isinstance(raw, dict):
        return raw, []
    out = dict(raw)
    notes: List[str] = []

    if "materialMode" not in out and "windowEffect" in out:
        legacy_eff = out.pop("windowEffect")
        norm = normalize_material_value(legacy_eff)
        if norm is not None:
            out["materialMode"] = norm
            notes.append(f"已将旧字段 windowEffect={legacy_eff!r} 迁移为 materialMode={norm!r}")
    elif "materialMode" in out and isinstance(out["materialMode"], str):
        raw_m = out["materialMode"]
        norm = normalize_material_value(raw_m)
        if norm is None:
            out.pop("materialMode", None)
            notes.append(f"已将 materialMode={raw_m!r} 解析为继承全局")
        elif norm != raw_m:
            out["materialMode"] = norm
            notes.append(f"已将旧材质值 {raw_m!r} 归一为 {norm!r}")

    return out, notes
