# coding:utf-8
"""Unified Fluent material surface resolver and single state table.

Contract:
- ``surface_color(widget, role, state='normal') -> QColor``
  roles: ``base``, ``nav``, ``content``, ``card``, ``input``, ``popup``, ``data``
- ``effects_allowed(widget) -> bool``
- Top-level ``fluentMaterial`` dynamic property is the authoritative effective mode
  (``solid`` / ``mica`` / ``mica_alt`` / ``acrylic`` / ``high_contrast``); when absent,
  falls back conservatively to ``solid`` (or ``high_contrast`` if requested, or legacy
  active ``FluentWidget`` backdrop flags).
- Subtree overrides apply locally without mutating ``widget.window()``.
"""

from collections import OrderedDict
from dataclasses import dataclass
from enum import Enum
import inspect
import types
from typing import Callable, Dict, Optional, Tuple, Union
import weakref

from PySide6.QtCore import QDynamicPropertyChangeEvent, QEvent, QObject, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .config import Theme, isDarkThemeMode, qconfig
from .design_tokens import (
    MaterialMode,
    SemanticColor,
    designMetric,
    designTokens,
    semanticColor,
)

try:
    from shiboken6 import isValid as _shiboken_is_valid
except Exception:  # pragma: no cover
    _shiboken_is_valid = None


def _is_qt_valid(obj) -> bool:
    if obj is None:
        return False
    if _shiboken_is_valid is None:
        return True
    try:
        return bool(_shiboken_is_valid(obj))
    except Exception:
        return True


class SurfaceRole(str, Enum):
    BASE = "base"
    NAV = "nav"
    CONTENT = "content"
    CARD = "card"
    INPUT = "input"
    POPUP = "popup"
    DATA = "data"


class SurfaceState(str, Enum):
    NORMAL = "normal"
    HOVER = "hover"
    PRESSED = "pressed"
    FOCUS = "focus"
    SELECTED = "selected"
    DISABLED = "disabled"
    ERROR = "error"


VALID_MATERIALS = frozenset(("solid", "mica", "mica_alt", "acrylic", "high_contrast"))
TRANSLUCENT_MATERIALS = frozenset(("mica", "mica_alt", "acrylic"))

_STATE_ALIASES = {
    "default": "normal",
    "normal": "normal",
    "hover": "hover",
    "hovered": "hover",
    "pressed": "pressed",
    "active": "pressed",
    "down": "pressed",
    "focus": "focus",
    "focused": "focus",
    "selected": "selected",
    "checked": "selected",
    "disabled": "disabled",
    "error": "error",
    "invalid": "error",
}

_WATCHED_PROPS = frozenset(
    (
        "fluentMaterial",
        "fluentEffectsAllowed",
        "fluentReducedTransparency",
        "fluentTransparencyDisabled",
        "fluentSurfaceMaterial",
        "fluentCardPage",
        "isTransparent",
    )
)


@dataclass(frozen=True)
class SurfaceSpec:
    role: str
    state: str
    material: str
    dark: bool
    background: QColor
    border: QColor
    borderBottom: QColor
    foreground: QColor
    secondaryForeground: QColor
    accent: QColor
    focusRing: QColor
    borderWidth: int
    radius: int
    effectsAllowed: bool
    highContrast: bool

    def copy(self) -> "SurfaceSpec":
        return SurfaceSpec(
            role=self.role,
            state=self.state,
            material=self.material,
            dark=self.dark,
            background=QColor(self.background),
            border=QColor(self.border),
            borderBottom=QColor(self.borderBottom),
            foreground=QColor(self.foreground),
            secondaryForeground=QColor(self.secondaryForeground),
            accent=QColor(self.accent),
            focusRing=QColor(self.focusRing),
            borderWidth=self.borderWidth,
            radius=self.radius,
            effectsAllowed=self.effectsAllowed,
            highContrast=self.highContrast,
        )


# Bounded LRU cache (role, state, mat, dark, accent, tok_ver, local_sig, dpr, fx)
_SURFACE_CACHE_MAX = 512
_surface_cache: "OrderedDict[Tuple, SurfaceSpec]" = OrderedDict()
_surface_cache_stats: Dict[str, int] = {"hits": 0, "misses": 0, "invalidations": 0}


def clear_surface_cache() -> None:
    _surface_cache.clear()
    _surface_cache_stats["invalidations"] += 1


def surface_cache_stats() -> Dict[str, int]:
    return {"size": len(_surface_cache), "max_entries": _SURFACE_CACHE_MAX, **_surface_cache_stats}


designTokens.registerCacheInvalidator(lambda _reasons, _scope: clear_surface_cache())


def _normalize_role(role: Union[SurfaceRole, str]) -> str:
    if isinstance(role, SurfaceRole):
        return role.value
    if isinstance(role, str):
        key = role.strip().lower()
        try:
            return SurfaceRole(key).value
        except ValueError:
            pass
    raise ValueError(f"Unsupported surface role: {role!r}")


def _normalize_state(state: Union[SurfaceState, str]) -> str:
    if isinstance(state, SurfaceState):
        return state.value
    if isinstance(state, str):
        key = state.strip().lower()
        if key in _STATE_ALIASES:
            return _STATE_ALIASES[key]
    raise ValueError(f"Unsupported surface state: {state!r}")


def _norm_mat(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, Enum):
        value = value.value
    if not isinstance(value, str):
        return None
    key = value.strip().lower()
    if key in VALID_MATERIALS:
        return key
    if key == "disable":
        return "solid"
    return None


def _scan_context(widget: Optional[QWidget]) -> Tuple[str, bool, Tuple]:
    """Single ancestor pass resolving (effective_material, effects_allowed, local_sig)."""
    subtree_mat: Optional[str] = None
    fx_blocked = False
    sig_parts = []
    local_map = getattr(designTokens, "_localOverrides", None)
    win: Optional[QWidget] = None

    cur = widget
    seen = set()
    while cur is not None and _is_qt_valid(cur):
        cid = id(cur)
        if cid in seen:
            break
        seen.add(cid)
        win = cur

        try:
            if not fx_blocked and (
                cur.property("fluentEffectsAllowed") is False
                or cur.property("fluentReducedTransparency") is True
                or cur.property("fluentTransparencyDisabled") is True
            ):
                fx_blocked = True

            sm = _norm_mat(cur.property("fluentSurfaceMaterial"))
            if sm is not None:
                if subtree_mat is None:
                    subtree_mat = sm
                sig_parts.append(("sm", cid, sm))
        except RuntimeError:
            break

        if local_map is not None:
            ov = local_map.get(cur)
            if ov is not None:
                sig_parts.append(("ov", cid))
                if subtree_mat is None and ov.materialMode is not None:
                    ov_mat = _norm_mat(ov.materialMode)
                    if ov_mat is not None:
                        subtree_mat = ov_mat

        if not isinstance(cur, QWidget):
            break
        try:
            if cur.isWindow():
                break
            cur = cur.parentWidget()
        except RuntimeError:
            break

    # Resolve top-level window material conservatively (fluentMaterial is authoritative)
    win_mat: Optional[str] = None
    if win is not None and _is_qt_valid(win):
        try:
            win_mat = _norm_mat(win.property("fluentMaterial"))
            if win_mat is None:
                if callable(getattr(win, "isAcrylicEffectEnabled", None)) and win.isAcrylicEffectEnabled():
                    win_mat = "acrylic"
                elif callable(getattr(win, "isMicaEffectEnabled", None)) and win.isMicaEffectEnabled():
                    win_mat = "mica"
        except RuntimeError:
            win_mat = None

    global_mat = _norm_mat(designTokens.materialMode())

    if subtree_mat is not None:
        mat = subtree_mat
    elif global_mat == "high_contrast":
        mat = "high_contrast"
    elif win_mat is not None:
        mat = win_mat
    else:
        # Conservative fallback when no controller set fluentMaterial
        mat = "solid"

    allow_fx = (not fx_blocked) and (mat in TRANSLUCENT_MATERIALS)
    # Subtree translucent preview cannot invent host effects if window is explicitly solid/HC
    if subtree_mat in TRANSLUCENT_MATERIALS and win_mat in ("solid", "high_contrast"):
        allow_fx = False

    return mat, allow_fx, tuple(sig_parts)


def effective_material(widget: Optional[QWidget] = None) -> str:
    """Return active lowercase material mode: solid/mica/mica_alt/acrylic/high_contrast."""
    return _scan_context(widget)[0]


def is_high_contrast(widget: Optional[QWidget] = None) -> bool:
    return effective_material(widget) == "high_contrast"


def is_translucent_material(widget: Optional[QWidget] = None) -> bool:
    return effective_material(widget) in TRANSLUCENT_MATERIALS


def effects_allowed(widget: Optional[QWidget] = None) -> bool:
    """Return whether blur/translucent effects are allowed by host restrictions and material mode."""
    return _scan_context(widget)[1]


def set_surface_material_override(
    widget: QWidget,
    mode: Optional[Union[str, MaterialMode]],
) -> None:
    """Set or clear a subtree-only surface material override without mutating ``widget.window()``."""
    if not _is_qt_valid(widget):
        return
    if mode is None:
        widget.setProperty("fluentSurfaceMaterial", None)
    else:
        norm = _norm_mat(mode)
        if norm is None:
            raise ValueError(f"Unsupported surface material mode: {mode!r}")
        widget.setProperty("fluentSurfaceMaterial", norm)
    clear_surface_cache()
    _dispatch_subtree_subscribers(widget)


def _token_color(token: SemanticColor, theme: Theme, widget: Optional[QWidget], hc: bool) -> QColor:
    if designTokens.colorSource(token, theme, widget) != "default":
        return semanticColor(token, theme, widget)
    if hc and designTokens.resolveMaterialMode(widget) != MaterialMode.HIGH_CONTRAST:
        from .design_tokens import _defaultSemanticColor

        return _defaultSemanticColor(
            token, theme, highContrast=True, accentBase=designTokens.resolveAccentColor(widget)
        )
    return semanticColor(token, theme, widget)


# Compact declarative color tables: (light, dark)
_SOLID_TABLE: Dict[str, Dict[str, Tuple]] = {
    "content": {"normal": ("#f9f9f9", "#272727")},
    "card": {
        "hover": ("#fbfbfb", "#323232"),
        "pressed": ("#f5f5f5", "#282828"),
        "selected": ("#ffffff", "#353535"),
    },
    "input": {
        "normal": ("#ffffff", "#2d2d2d"),
        "hover": ("#f9f9f9", "#343434"),
        "pressed": ("#f3f3f3", "#272727"),
        "focus": ("#ffffff", "#1f1f1f"),
    },
    "popup": {
        "hover": ("#f0f0f0", "#353535"),
        "pressed": ("#e8e8e8", "#262626"),
    },
}

_TRANSLUCENT_TABLE: Dict[str, Dict[str, Tuple]] = {
    "base": {
        "normal": ((0, 0, 0, 0), (0, 0, 0, 0)),
        "hover": ((0, 0, 0, 10), (255, 255, 255, 15)),
        "pressed": ((0, 0, 0, 16), (255, 255, 255, 10)),
    },
    "nav": {
        "normal": ((0, 0, 0, 0), (0, 0, 0, 0)),
        "hover": ((0, 0, 0, 10), (255, 255, 255, 15)),
        "pressed": ((0, 0, 0, 16), (255, 255, 255, 10)),
        "selected": ((0, 0, 0, 10), (255, 255, 255, 16)),
        "disabled": ((0, 0, 0, 0), (0, 0, 0, 0)),
    },
    "card": {
        "normal": ((255, 255, 255, 170), (255, 255, 255, 13)),
        "hover": ((249, 249, 249, 140), (255, 255, 255, 21)),
        "pressed": ((249, 249, 249, 102), (255, 255, 255, 8)),
        "selected": ((255, 255, 255, 215), (255, 255, 255, 24)),
        "disabled": ((249, 249, 249, 77), (255, 255, 255, 10)),
    },
    "input": {
        "normal": ((255, 255, 255, 179), (255, 255, 255, 16)),
        "hover": ((249, 249, 249, 140), (255, 255, 255, 22)),
        "pressed": ((249, 249, 249, 92), (255, 255, 255, 10)),
        "focus": ((255, 255, 255, 255), (30, 30, 30, 224)),
        "disabled": ((249, 249, 249, 77), (255, 255, 255, 11)),
    },
    "popup": {
        "normal": ((252, 252, 252, 217), (44, 44, 44, 217)),
        "hover": ((245, 245, 245, 224), (54, 54, 54, 224)),
        "pressed": ((238, 238, 238, 224), (38, 38, 38, 224)),
    },
    "data": {
        "normal": ((255, 255, 255, 230), (36, 36, 36, 224)),
    },
}

_ROLE_DEFAULT_BG_TOKEN = {
    "base": SemanticColor.BG_BASE,
    "nav": SemanticColor.BG_BASE,
    "content": SemanticColor.BG_ALT,
    "card": SemanticColor.BG_SURFACE,
    "input": SemanticColor.BG_SURFACE,
    "popup": SemanticColor.BG_ELEVATED,
    "data": SemanticColor.BG_SURFACE,
}


def _mk_color(val) -> QColor:
    return QColor(*val) if isinstance(val, tuple) else QColor(val)


def _compute_surface_spec(
    widget: Optional[QWidget],
    role: str,
    state: str,
    theme: Theme,
    mat: str,
    allow_fx: bool,
) -> SurfaceSpec:
    dark = isDarkThemeMode(theme)
    eff_theme = Theme.DARK if dark else Theme.LIGHT
    hc = mat == "high_contrast"
    translucent = (mat in TRANSLUCENT_MATERIALS) and allow_fx
    idx = 1 if dark else 0

    fg = _token_color(
        SemanticColor.TEXT_DISABLED if state == "disabled" else SemanticColor.TEXT_PRIMARY,
        eff_theme,
        widget,
        hc,
    )
    sec_fg = _token_color(SemanticColor.TEXT_SECONDARY, eff_theme, widget, hc)
    accent = _token_color(SemanticColor.ACCENT, eff_theme, widget, hc)
    focus_ring = _token_color(SemanticColor.FOCUS_RING, eff_theme, widget, hc)
    err_fg = _token_color(SemanticColor.ERROR, eff_theme, widget, hc)
    err_bg = _token_color(SemanticColor.ERROR_BG, eff_theme, widget, hc)

    if role in ("card", "content"):
        radius = int(designMetric("containerRadius", widget, 8))
    elif role == "popup":
        radius = int(designMetric("overlayRadius", widget, 8))
    elif role == "nav":
        radius = int(designMetric("navItemRadius", widget, 5))
    else:
        radius = int(designMetric("controlRadius", widget, 4))

    border_w = 2 if hc else 1

    # 1. High Contrast: strictly opaque, 2px borders, semantic HC palette
    if hc:
        hc_state_tok = {
            "normal": _ROLE_DEFAULT_BG_TOKEN[role],
            "hover": SemanticColor.BG_HOVER,
            "pressed": SemanticColor.BG_PRESSED,
            "focus": _ROLE_DEFAULT_BG_TOKEN[role],
            "selected": SemanticColor.BG_SELECTED,
            "disabled": SemanticColor.BG_DISABLED,
            "error": SemanticColor.ERROR_BG,
        }[state]
        bg = _token_color(hc_state_tok, eff_theme, widget, True)
        if state == "error":
            bd = err_fg
        elif state == "focus":
            bd = focus_ring
        elif state == "disabled":
            bd = _token_color(SemanticColor.BORDER_DISABLED, eff_theme, widget, True)
        else:
            bd = _token_color(SemanticColor.BORDER_DEFAULT, eff_theme, widget, True)
        return SurfaceSpec(
            role, state, mat, dark, bg, bd, bd, fg, sec_fg, accent, focus_ring, border_w, radius, False, True
        )

    # 2. Translucent Material (mica / mica_alt / acrylic) when effects are allowed
    if translucent:
        if state == "error":
            bg = err_bg
        elif role == "input" and state == "selected":
            bg = accent
        elif role == "content":
            if dark:
                a = 18 if mat == "acrylic" else (15 if mat == "mica_alt" else 13)
            else:
                a = 153 if mat == "acrylic" else (140 if mat == "mica_alt" else 128)
            bg = QColor(255, 255, 255, a)
        else:
            role_tbl = _TRANSLUCENT_TABLE.get(role, {})
            entry = role_tbl.get(state)
            if entry is not None:
                bg = _mk_color(entry[idx])
            elif state == "disabled":
                bg = _token_color(SemanticColor.BG_DISABLED, eff_theme, widget, False)
            elif state == "hover":
                bg = _token_color(SemanticColor.BG_HOVER, eff_theme, widget, False)
            elif state == "pressed":
                bg = _token_color(SemanticColor.BG_PRESSED, eff_theme, widget, False)
            elif state == "selected":
                bg = _token_color(SemanticColor.BG_SELECTED, eff_theme, widget, False)
            else:
                bg = _mk_color(role_tbl["normal"][idx])

        # Borders for translucent surfaces
        if state == "error":
            bd = bd_bot = err_fg
        elif role == "input":
            if state == "focus":
                bd = QColor(255, 255, 255, 20) if dark else QColor(0, 0, 0, 15)
                bd_bot = focus_ring
            elif state == "disabled":
                bd = bd_bot = QColor(255, 255, 255, 18) if dark else QColor(0, 0, 0, 15)
            else:
                bd = QColor(255, 255, 255, 20) if dark else QColor(0, 0, 0, 19)
                bd_bot = QColor(255, 255, 255, 138) if dark else QColor(0, 0, 0, 100)
        elif role == "card":
            if dark:
                bd = bd_bot = QColor(255, 255, 255, 18 if state == "pressed" else (16 if state == "hover" else 0))
                if bd.alpha() == 0:
                    bd = bd_bot = QColor(0, 0, 0, 48)
            else:
                bd = QColor(0, 0, 0, 15)
                bd_bot = QColor(0, 0, 0, 27 if state == "hover" else 19)
        elif role == "content":
            bd = bd_bot = QColor(0, 0, 0, 46) if dark else QColor(0, 0, 0, 17)
        else:
            bd = bd_bot = QColor(255, 255, 255, 24) if dark else QColor(0, 0, 0, 20)

        return SurfaceSpec(
            role, state, mat, dark, bg, bd, bd_bot, fg, sec_fg, accent, focus_ring, border_w, radius, True, False
        )

    # 3. Solid (or opaque fallback when effects are disallowed)
    bd_def = _token_color(SemanticColor.BORDER_DEFAULT, eff_theme, widget, False)
    bd_sub = _token_color(SemanticColor.BORDER_SUBTLE, eff_theme, widget, False)
    bd_str = _token_color(SemanticColor.BORDER_STRONG, eff_theme, widget, False)
    bd_dis = _token_color(SemanticColor.BORDER_DISABLED, eff_theme, widget, False)

    if state == "error":
        bg = err_bg
    elif role == "input" and state == "selected":
        bg = accent
    elif role == "nav" and state == "disabled":
        bg = QColor(0, 0, 0, 0)
    elif role == "nav" and state == "selected" and designTokens.colorSource(SemanticColor.BG_SELECTED, eff_theme, widget) == "default":
        bg = QColor(255, 255, 255, 20) if dark else QColor(0, 0, 0, 12)
    else:
        base_tok = _ROLE_DEFAULT_BG_TOKEN[role]
        tbl_entry = _SOLID_TABLE.get(role, {}).get(state)
        if state == "normal":
            if tbl_entry is not None and designTokens.colorSource(base_tok, eff_theme, widget) == "default":
                bg = _mk_color(tbl_entry[idx])
            else:
                bg = _token_color(base_tok, eff_theme, widget, False)
        elif state == "disabled":
            bg = _token_color(SemanticColor.BG_DISABLED, eff_theme, widget, False)
        elif tbl_entry is not None and (
            state not in ("hover", "pressed")
            or designTokens.colorSource(
                SemanticColor.BG_HOVER if state == "hover" else SemanticColor.BG_PRESSED,
                eff_theme,
                widget,
            )
            == "default"
        ):
            bg = _mk_color(tbl_entry[idx])
        elif state == "hover":
            bg = _token_color(SemanticColor.BG_HOVER, eff_theme, widget, False)
        elif state == "pressed":
            bg = _token_color(SemanticColor.BG_PRESSED, eff_theme, widget, False)
        elif state == "selected":
            bg = _token_color(SemanticColor.BG_SELECTED, eff_theme, widget, False)
        else:
            bg = _token_color(base_tok, eff_theme, widget, False)

    if state == "error":
        bd = bd_bot = err_fg
    elif role == "input":
        if state == "focus":
            bd, bd_bot = bd_def, focus_ring
        elif state == "disabled":
            bd = bd_bot = bd_dis
        else:
            bd, bd_bot = bd_def, bd_str
    elif role in ("base", "nav"):
        bd = bd_bot = bd_sub
    elif role == "card":
        bd = bd_def
        bd_bot = bd_str if (not dark and state == "hover") else bd_def
    else:
        bd = bd_bot = bd_def

    return SurfaceSpec(
        role, state, mat, dark, bg, bd, bd_bot, fg, sec_fg, accent, focus_ring, border_w, radius, False, False
    )


def surface_spec(
    widget: Optional[QWidget],
    role: Union[SurfaceRole, str],
    state: Union[SurfaceState, str] = "normal",
    *,
    theme: Theme = Theme.AUTO,
) -> SurfaceSpec:
    norm_role = _normalize_role(role)
    norm_state = _normalize_state(state)
    mat, allow_fx, local_sig = _scan_context(widget)
    dark = isDarkThemeMode(theme)
    accent_hex = designTokens.resolveAccentColor(widget).name(QColor.HexArgb)
    tok_ver = designTokens.version()
    dpr = 100
    if widget is not None and _is_qt_valid(widget):
        try:
            dpr = int(round(float(widget.devicePixelRatioF()) * 100))
        except Exception:
            dpr = 100

    key = (norm_role, norm_state, mat, dark, accent_hex, tok_ver, local_sig, dpr, allow_fx)
    cached = _surface_cache.get(key)
    if cached is not None:
        _surface_cache.move_to_end(key)
        _surface_cache_stats["hits"] += 1
        return cached.copy()

    _surface_cache_stats["misses"] += 1
    spec = _compute_surface_spec(widget, norm_role, norm_state, theme, mat, allow_fx)
    _surface_cache[key] = spec
    _surface_cache.move_to_end(key)
    while len(_surface_cache) > _SURFACE_CACHE_MAX:
        _surface_cache.popitem(last=False)
    return spec.copy()


def surface_color(
    widget: Optional[QWidget],
    role: Union[SurfaceRole, str],
    state: Union[SurfaceState, str] = "normal",
    *,
    theme: Theme = Theme.AUTO,
) -> QColor:
    """Return resolved background QColor for widget/role/state."""
    return QColor(surface_spec(widget, role, state, theme=theme).background)


def surface_border_color(
    widget: Optional[QWidget],
    role: Union[SurfaceRole, str],
    state: Union[SurfaceState, str] = "normal",
    *,
    theme: Theme = Theme.AUTO,
) -> QColor:
    return QColor(surface_spec(widget, role, state, theme=theme).border)


def control_state_spec(
    widget: Optional[QWidget],
    role: Union[SurfaceRole, str] = "input",
    *,
    hovered: bool = False,
    pressed: bool = False,
    focused: bool = False,
    selected: bool = False,
    disabled: bool = False,
    error: bool = False,
    theme: Theme = Theme.AUTO,
) -> SurfaceSpec:
    """Single state table resolver (disabled > error > pressed > selected > focus > hover > normal)."""
    if disabled:
        st = "disabled"
    elif error:
        st = "error"
    elif pressed:
        st = "pressed"
    elif selected:
        st = "selected"
    elif focused:
        st = "focus"
    elif hovered:
        st = "hover"
    else:
        st = "normal"
    return surface_spec(widget, role, st, theme=theme)


def paint_focus_ring(
    painter: QPainter,
    widget: QWidget,
    radius: float = 4.0,
    rect: Optional[QRectF] = None,
    *,
    color: Optional[QColor] = None,
) -> None:
    """Paint a focus ring on top of control background so focus is never occluded."""
    if not _is_qt_valid(widget):
        return
    ring_color = QColor(color) if color is not None else surface_spec(widget, SurfaceRole.INPUT, SurfaceState.FOCUS).focusRing
    ring_w = max(2, int(designMetric("focusRingWidth", widget, 2)))
    target_rect = QRectF(rect) if rect is not None else QRectF(widget.rect())
    inset = max(1.0, ring_w / 2.0 + 0.5)
    adjusted = target_rect.adjusted(inset, inset, -inset, -inset)
    if adjusted.width() <= 0 or adjusted.height() <= 0:
        return
    painter.save()
    painter.setRenderHints(QPainter.Antialiasing)
    pen = QPen(ring_color, ring_w)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(adjusted, radius, radius)
    painter.restore()


def has_user_custom_qss(widget: Optional[QWidget]) -> bool:
    """Return True if the caller explicitly set custom QSS on ``widget``."""
    if widget is None or not _is_qt_valid(widget):
        return False
    try:
        if widget.property("lightCustomQss") or widget.property("darkCustomQss"):
            return True
        current_qss = widget.styleSheet()
        if not current_qss:
            return False
        from .style_sheet import styleSheetManager, getStyleSheet

        if widget in styleSheetManager.widgets:
            return current_qss.strip() != getStyleSheet(styleSheetManager.source(widget)).strip()
        return True
    except RuntimeError:
        return False


# ----------------------------------------------------------------------
# Weak callable wrapper (handles both Python & PySide6 builtin bound methods)
# ----------------------------------------------------------------------
class _WeakCallable:
    """Weakly references a bound method (including C++/builtin methods like QWidget.update)."""

    __slots__ = ("_owner_ref", "_name")

    def __init__(self, owner, name: str):
        self._owner_ref = weakref.ref(owner)
        self._name = name

    def is_alive(self) -> bool:
        owner = self._owner_ref()
        return owner is not None and _is_qt_valid(owner)

    def __call__(self, *args, **kwargs):
        owner = self._owner_ref()
        if owner is None or not _is_qt_valid(owner):
            return None
        fn = getattr(owner, self._name, None)
        if fn is None:
            return None
        return fn(*args, **kwargs)

    def __eq__(self, other) -> bool:
        if isinstance(other, _WeakCallable):
            o1 = self._owner_ref()
            o2 = other._owner_ref()
            return o1 is not None and o1 is o2 and self._name == other._name
        if inspect.ismethod(other) or (
            getattr(other, "__self__", None) is not None
            and isinstance(getattr(other, "__name__", None), str)
        ):
            o1 = self._owner_ref()
            return o1 is not None and o1 is other.__self__ and self._name == other.__name__
        return False

    def __repr__(self) -> str:
        owner = self._owner_ref()
        return f"<_WeakCallable {owner!r}.{self._name}>"


def _wrap_callback(callback: Callable[[], None]):
    """Wrap bound methods (Python or builtin) with _WeakCallable to break strong ref cycles."""
    if isinstance(callback, _WeakCallable):
        return callback
    owner = getattr(callback, "__self__", None)
    name = getattr(callback, "__name__", None)
    if (
        owner is not None
        and isinstance(name, str)
        and not isinstance(owner, types.ModuleType)
    ):
        try:
            return _WeakCallable(owner, name)
        except TypeError:
            pass
    return callback


def _is_entry_alive(entry) -> bool:
    if isinstance(entry, _WeakCallable):
        return entry.is_alive()
    if isinstance(entry, weakref.ref):
        return entry() is not None
    return entry is not None


def _resolve_entry(entry):
    if isinstance(entry, _WeakCallable):
        return entry if entry.is_alive() else None
    if isinstance(entry, weakref.ref):
        return entry()
    return entry


# ----------------------------------------------------------------------
# Single shared per-window watcher (avoids N event filters on one window)
# ----------------------------------------------------------------------
class _WindowMaterialHub(QObject):
    """One event filter per top-level window broadcasting material & theme-finished changes."""

    def __init__(self, window: QWidget):
        super().__init__(window)
        self._window_ref = weakref.ref(window)
        self._subscribers: "weakref.WeakKeyDictionary[QWidget, list]" = weakref.WeakKeyDictionary()
        self._retired = False
        window.installEventFilter(self)

        hub_ref = weakref.ref(self)

        def _on_theme_finished():
            h = hub_ref()
            if h is not None and not h._retired and _is_qt_valid(h):
                h._on_theme_finished()

        def _on_destroyed(_obj=None):
            h = hub_ref()
            if h is not None:
                h._disconnect_theme_signal()

        self._theme_finished_slot = _on_theme_finished
        self._theme_connected = True
        try:
            qconfig.themeChangedFinished.connect(self._theme_finished_slot)
        except Exception:
            self._theme_connected = False
        try:
            self.destroyed.connect(_on_destroyed)
        except Exception:
            pass

    def _disconnect_theme_signal(self) -> None:
        if not self._theme_connected:
            return
        self._theme_connected = False
        try:
            qconfig.themeChangedFinished.disconnect(self._theme_finished_slot)
        except (RuntimeError, TypeError):
            pass

    def _on_theme_finished(self) -> None:
        if self._retired:
            return
        clear_surface_cache()
        self.dispatch_all()

    def add_entry(self, widget: QWidget, entry) -> None:
        cbs = self._subscribers.get(widget)
        if cbs is None:
            cbs = []
            self._subscribers[widget] = cbs
        for existing in cbs:
            if existing == entry:
                return
        cbs.append(entry)

    def add(self, widget: QWidget, callback: Callable[[], None]) -> None:
        self.add_entry(widget, _wrap_callback(callback))

    def remove(self, widget: QWidget, callback: Optional[Callable[[], None]] = None) -> None:
        if widget not in self._subscribers:
            return
        if callback is None:
            self._subscribers.pop(widget, None)
            return
        target = _wrap_callback(callback)
        cbs = [
            entry for entry in self._subscribers[widget]
            if _is_entry_alive(entry) and entry != target
        ]
        if cbs:
            self._subscribers[widget] = cbs
        else:
            self._subscribers.pop(widget, None)

    def dispatch_all(self, scope: Optional[QWidget] = None) -> None:
        if self._retired:
            return
        for w, cbs in list(self._subscribers.items()):
            if not _is_qt_valid(w):
                self._subscribers.pop(w, None)
                continue
            if scope is not None and w is not scope:
                try:
                    if not scope.isAncestorOf(w):
                        continue
                except RuntimeError:
                    continue
            alive = []
            for entry in list(cbs):
                cb = _resolve_entry(entry)
                if cb is None:
                    continue
                alive.append(entry)
                try:
                    cb()
                except RuntimeError:
                    pass
            if alive:
                self._subscribers[w] = alive
            else:
                self._subscribers.pop(w, None)

    def _retire(self) -> None:
        if self._retired:
            return
        self._retired = True
        self._disconnect_theme_signal()
        win = self._window_ref()
        if win is not None and _is_qt_valid(win):
            if _window_hubs.get(win) is self:
                _window_hubs.pop(win, None)
            try:
                win.removeEventFilter(self)
            except RuntimeError:
                pass
        self._subscribers.clear()
        try:
            self.deleteLater()
        except RuntimeError:
            pass

    def _migrate_to(self, new_win: QWidget) -> None:
        if self._retired:
            return
        old_win = self._window_ref()
        new_hub = _hub_for(new_win)
        if new_hub is self:
            return
        moved_items = list(self._subscribers.items())
        self._retire()
        for w, cbs in moved_items:
            if not _is_qt_valid(w):
                continue
            for entry in cbs:
                if _is_entry_alive(entry):
                    new_hub.add_entry(w, entry)
            _widget_hub_map[w] = weakref.ref(new_hub)
        clear_surface_cache()
        if old_win is not None and _is_qt_valid(old_win):
            new_hub.dispatch_all(scope=old_win)

    def eventFilter(self, obj, event: QEvent) -> bool:
        if self._retired:
            return False
        et = event.type()
        if et == QEvent.ParentChange:
            win = self._window_ref()
            if obj is win and win is not None and _is_qt_valid(win):
                try:
                    new_win = win.window()
                except RuntimeError:
                    return False
                if new_win is not None and _is_qt_valid(new_win) and new_win is not win:
                    self._migrate_to(new_win)
        elif et == QEvent.DynamicPropertyChange:
            try:
                name = QDynamicPropertyChangeEvent(event).propertyName().data().decode("utf-8", "ignore")
                if name in _WATCHED_PROPS:
                    clear_surface_cache()
                    self.dispatch_all()
                    win = self._window_ref()
                    if win is not None and _is_qt_valid(win):
                        win.update()
            except Exception:
                pass
        return False


_window_hubs: "weakref.WeakKeyDictionary[QWidget, _WindowMaterialHub]" = weakref.WeakKeyDictionary()
_widget_hub_map: "weakref.WeakKeyDictionary[QWidget, weakref.ref]" = weakref.WeakKeyDictionary()
_destroyed_watched: "weakref.WeakSet[QWidget]" = weakref.WeakSet()


def _hub_for(window: QWidget) -> _WindowMaterialHub:
    hub = _window_hubs.get(window)
    if hub is None or hub._retired or not _is_qt_valid(hub):
        hub = _WindowMaterialHub(window)
        _window_hubs[window] = hub
    return hub


def _watch_widget_destroyed(widget: QWidget) -> None:
    if widget in _destroyed_watched:
        return
    _destroyed_watched.add(widget)
    wref = weakref.ref(widget)

    def _on_widget_destroyed(_obj=None):
        w = wref()
        if w is None:
            return
        hub_ref = _widget_hub_map.pop(w, None)
        hub = hub_ref() if hub_ref is not None else None
        if hub is not None and _is_qt_valid(hub):
            hub.remove(w, None)
        if w in _window_hubs:
            own_hub = _window_hubs.pop(w, None)
            if own_hub is not None and _is_qt_valid(own_hub):
                own_hub._retire()

    try:
        widget.destroyed.connect(_on_widget_destroyed)
    except (RuntimeError, TypeError):
        pass


def _dispatch_subtree_subscribers(root: QWidget) -> None:
    if not _is_qt_valid(root):
        return
    try:
        win = root.window()
    except RuntimeError:
        return
    hub = _window_hubs.get(win)
    if hub is not None and not hub._retired and _is_qt_valid(hub):
        hub.dispatch_all(scope=root)
    else:
        try:
            root.update()
        except RuntimeError:
            pass


def subscribe_material_surface(widget: QWidget, callback: Callable[[], None]) -> None:
    """Subscribe widget once to designTokens + its top-level window's fluentMaterial changes."""
    if not _is_qt_valid(widget):
        return
    entry = _wrap_callback(callback)
    designTokens.subscribe(widget, entry)
    _watch_widget_destroyed(widget)
    try:
        win = widget.window()
    except RuntimeError:
        return
    if win is not None and _is_qt_valid(win):
        hub = _hub_for(win)
        old_hub_ref = _widget_hub_map.get(widget)
        old_hub = old_hub_ref() if old_hub_ref is not None else None
        if old_hub is not None and old_hub is not hub and _is_qt_valid(old_hub):
            old_hub.remove(widget, entry)
        hub.add_entry(widget, entry)
        _widget_hub_map[widget] = weakref.ref(hub)


def unsubscribe_material_surface(
    widget: QWidget,
    callback: Optional[Callable[[], None]] = None,
) -> None:
    if not _is_qt_valid(widget):
        return
    entry = None if callback is None else _wrap_callback(callback)
    designTokens.unsubscribe(widget, entry)
    hub_ref = _widget_hub_map.get(widget)
    hub = hub_ref() if hub_ref is not None else None
    if hub is not None and _is_qt_valid(hub):
        hub.remove(widget, entry)
    if entry is None:
        _widget_hub_map.pop(widget, None)


__all__ = [
    "SurfaceRole",
    "SurfaceState",
    "SurfaceSpec",
    "VALID_MATERIALS",
    "TRANSLUCENT_MATERIALS",
    "effective_material",
    "is_high_contrast",
    "is_translucent_material",
    "effects_allowed",
    "set_surface_material_override",
    "surface_spec",
    "surface_color",
    "surface_border_color",
    "control_state_spec",
    "paint_focus_ring",
    "has_user_custom_qss",
    "subscribe_material_surface",
    "unsubscribe_material_surface",
    "clear_surface_cache",
    "surface_cache_stats",
]
