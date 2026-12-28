# coding:utf-8
"""Decoupled QSS/token adapter layer for M13.

Generates scoped QSS stylesheets driven by DesignTokensManager without modifying
data_grid.py, command_bar.py, menu.py, adaptive_layout.py, style_sheet.py, or icon.py.
Also provides a compatibility renderer for legacy `--ThemeColor*` QSS templates.
"""

from string import Template
from typing import Callable, Optional
import weakref

from PySide6.QtWidgets import QWidget

from .config import Theme, isDarkThemeMode, qconfig
from .design_tokens import (
    MaterialMode,
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from .material_surface import (
    SurfaceRole,
    SurfaceState,
    effective_material,
    is_high_contrast,
    subscribe_material_surface,
    surface_spec,
    unsubscribe_material_surface,
)
from .theme_a11y import resolve_effective_material


class _LegacyQssTemplate(Template):
    delimiter = "--"


def _token_hex_or_rgba(token: SemanticColor, theme: Theme, widget: Optional[QWidget]) -> str:
    return colorToQss(semanticColor(token, theme, widget))


def _scope_prefix(selector: str) -> str:
    return f"{selector} " if selector else ""


def build_surface_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Scoped QSS for base/surface/elevated hierarchy with safe material fallback."""
    p = _scope_prefix(scope)
    eff_material, _ = resolve_effective_material(widget=widget)
    hc = eff_material == MaterialMode.HIGH_CONTRAST or is_high_contrast(widget)
    base = _token_hex_or_rgba(SemanticColor.BG_BASE, theme, widget)
    alt = _token_hex_or_rgba(SemanticColor.BG_ALT, theme, widget)
    surface = _token_hex_or_rgba(SemanticColor.BG_SURFACE, theme, widget)
    elevated = _token_hex_or_rgba(SemanticColor.BG_ELEVATED, theme, widget)
    border = _token_hex_or_rgba(SemanticColor.BORDER_DEFAULT, theme, widget)
    subtle = _token_hex_or_rgba(SemanticColor.BORDER_SUBTLE, theme, widget)
    fg = _token_hex_or_rgba(SemanticColor.TEXT_PRIMARY, theme, widget)
    sec = _token_hex_or_rgba(SemanticColor.TEXT_SECONDARY, theme, widget)
    radius = int(designMetric("containerRadius", widget, 10))
    border_w = 2 if hc else 1

    return "\n".join(
        [
            f"{scope or 'QWidget'}[m13Role=\"base\"] {{ background-color: {base}; color: {fg}; }}",
            f"{p}[m13Role=\"alt\"] {{ background-color: {alt}; color: {fg}; border: {border_w}px solid {subtle}; }}",
            f"{p}[m13Role=\"surface\"] {{ background-color: {surface}; color: {fg}; border: {border_w}px solid {border}; border-radius: {radius}px; }}",
            f"{p}[m13Role=\"elevated\"] {{ background-color: {elevated}; color: {fg}; border: {border_w}px solid {border}; border-radius: {radius}px; }}",
            f"{p}QLabel[m13Role=\"secondary\"] {{ color: {sec}; background: transparent; }}",
        ]
    )


def build_navigation_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Scoped QSS distinguishing hover, pressed, selected, disabled, and focus ring on nav items."""
    p = _scope_prefix(scope)
    fg = _token_hex_or_rgba(SemanticColor.TEXT_PRIMARY, theme, widget)
    dis_fg = _token_hex_or_rgba(SemanticColor.TEXT_DISABLED, theme, widget)
    hover = _token_hex_or_rgba(SemanticColor.BG_HOVER, theme, widget)
    pressed = _token_hex_or_rgba(SemanticColor.BG_PRESSED, theme, widget)
    selected = _token_hex_or_rgba(SemanticColor.BG_SELECTED, theme, widget)
    accent = _token_hex_or_rgba(SemanticColor.ACCENT, theme, widget)
    focus = _token_hex_or_rgba(SemanticColor.FOCUS_RING, theme, widget)
    radius = int(designMetric("navItemRadius", widget, 5))
    item_h = int(designMetric("navItemHeight", widget, 40))
    ring_w = int(designMetric("focusRingWidth", widget, 2))
    ind_h = int(designMetric("navIndicatorHeight", widget, 3))

    return "\n".join(
        [
            f"{p}QPushButton[m13NavItem=\"true\"] {{ color: {fg}; background: transparent; border: {ring_w}px solid transparent; border-radius: {radius}px; min-height: {max(24, item_h - 8)}px; padding: 0 12px; text-align: left; }}",
            f"{p}QPushButton[m13NavItem=\"true\"]:hover {{ background-color: {hover}; }}",
            f"{p}QPushButton[m13NavItem=\"true\"]:pressed {{ background-color: {pressed}; }}",
            f"{p}QPushButton[m13NavItem=\"true\"]:checked {{ background-color: {selected}; border-bottom: {ind_h}px solid {accent}; font-weight: 600; }}",
            f"{p}QPushButton[m13NavItem=\"true\"]:focus {{ border: {ring_w}px solid {focus}; outline: none; }}",
            f"{p}QPushButton[m13NavItem=\"true\"]:disabled {{ color: {dis_fg}; background: transparent; }}",
        ]
    )


def build_command_bar_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Scoped QSS for command bar actions decoupled from command_bar.py."""
    p = _scope_prefix(scope)
    bg = _token_hex_or_rgba(SemanticColor.BG_SURFACE, theme, widget)
    border = _token_hex_or_rgba(SemanticColor.BORDER_DEFAULT, theme, widget)
    fg = _token_hex_or_rgba(SemanticColor.TEXT_PRIMARY, theme, widget)
    dis_fg = _token_hex_or_rgba(SemanticColor.TEXT_DISABLED, theme, widget)
    hover = _token_hex_or_rgba(SemanticColor.BG_HOVER, theme, widget)
    pressed = _token_hex_or_rgba(SemanticColor.BG_PRESSED, theme, widget)
    selected = _token_hex_or_rgba(SemanticColor.BG_SELECTED, theme, widget)
    focus = _token_hex_or_rgba(SemanticColor.FOCUS_RING, theme, widget)
    h = int(designMetric("commandBarHeight", widget, 34))
    radius = int(designMetric("controlRadius", widget, 4))
    ring_w = int(designMetric("focusRingWidth", widget, 2))

    return "\n".join(
        [
            f"{p}QFrame[m13Role=\"commandBar\"] {{ background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px; min-height: {h}px; }}",
            f"{p}QToolButton[m13CmdBtn=\"true\"], {p}QPushButton[m13CmdBtn=\"true\"] {{ color: {fg}; background: transparent; border: {ring_w}px solid transparent; border-radius: {radius}px; padding: 2px 8px; }}",
            f"{p}QToolButton[m13CmdBtn=\"true\"]:hover, {p}QPushButton[m13CmdBtn=\"true\"]:hover {{ background-color: {hover}; }}",
            f"{p}QToolButton[m13CmdBtn=\"true\"]:pressed, {p}QPushButton[m13CmdBtn=\"true\"]:pressed {{ background-color: {pressed}; }}",
            f"{p}QToolButton[m13CmdBtn=\"true\"]:checked, {p}QPushButton[m13CmdBtn=\"true\"]:checked {{ background-color: {selected}; }}",
            f"{p}QToolButton[m13CmdBtn=\"true\"]:focus, {p}QPushButton[m13CmdBtn=\"true\"]:focus {{ border: {ring_w}px solid {focus}; }}",
            f"{p}QToolButton[m13CmdBtn=\"true\"]:disabled, {p}QPushButton[m13CmdBtn=\"true\"]:disabled {{ color: {dis_fg}; }}",
        ]
    )


def build_input_form_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Scoped QSS for inputs, focus ring, disabled state, and inline field errors."""
    p = _scope_prefix(scope)
    surface = _token_hex_or_rgba(SemanticColor.BG_SURFACE, theme, widget)
    dis_bg = _token_hex_or_rgba(SemanticColor.BG_DISABLED, theme, widget)
    fg = _token_hex_or_rgba(SemanticColor.TEXT_PRIMARY, theme, widget)
    dis_fg = _token_hex_or_rgba(SemanticColor.TEXT_DISABLED, theme, widget)
    border = _token_hex_or_rgba(SemanticColor.BORDER_DEFAULT, theme, widget)
    strong = _token_hex_or_rgba(SemanticColor.BORDER_STRONG, theme, widget)
    focus = _token_hex_or_rgba(SemanticColor.FOCUS_RING, theme, widget)
    err = _token_hex_or_rgba(SemanticColor.ERROR, theme, widget)
    err_bg = _token_hex_or_rgba(SemanticColor.ERROR_BG, theme, widget)
    h = int(designMetric("controlHeight", widget, 32))
    px = int(designMetric("inputPaddingX", widget, 10))
    radius = int(designMetric("controlRadius", widget, 4))
    ring_w = int(designMetric("focusRingWidth", widget, 2))
    err_fs = int(designMetric("errorFontSize", widget, 12))

    return "\n".join(
        [
            f"{p}QLineEdit[m13Field=\"true\"] {{ background-color: {surface}; color: {fg}; border: 1px solid {border}; border-bottom: 1px solid {strong}; border-radius: {radius}px; min-height: {max(22, h - 4)}px; padding: 0 {px}px; }}",
            f"{p}QLineEdit[m13Field=\"true\"]:focus {{ border: {ring_w}px solid {focus}; }}",
            f"{p}QLineEdit[m13Field=\"true\"][m13Error=\"true\"] {{ border: {ring_w}px solid {err}; background-color: {err_bg}; }}",
            f"{p}QLineEdit[m13Field=\"true\"]:disabled {{ background-color: {dis_bg}; color: {dis_fg}; border: 1px solid {border}; }}",
            f"{p}QLabel[m13Role=\"errorText\"] {{ color: {err}; background: transparent; font-size: {err_fs}px; }}",
        ]
    )


def build_data_grid_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Scoped QSS adapter for QTableWidget / FluentDataGrid decoupled from data_grid.py."""
    p = _scope_prefix(scope)
    surface = _token_hex_or_rgba(SemanticColor.BG_SURFACE, theme, widget)
    alt = _token_hex_or_rgba(SemanticColor.BG_ALT, theme, widget)
    fg = _token_hex_or_rgba(SemanticColor.TEXT_PRIMARY, theme, widget)
    sec = _token_hex_or_rgba(SemanticColor.TEXT_SECONDARY, theme, widget)
    border = _token_hex_or_rgba(SemanticColor.BORDER_SUBTLE, theme, widget)
    sel = _token_hex_or_rgba(SemanticColor.BG_SELECTED, theme, widget)
    hover = _token_hex_or_rgba(SemanticColor.BG_HOVER, theme, widget)
    focus = _token_hex_or_rgba(SemanticColor.FOCUS_RING, theme, widget)
    hdr_h = int(designMetric("gridHeaderHeight", widget, 36))
    row_h = int(designMetric("tableRowHeight", widget, 36))
    ring_w = int(designMetric("focusRingWidth", widget, 2))
    radius = int(designMetric("controlRadius", widget, 4))

    return "\n".join(
        [
            f"{p}QTableWidget[m13Grid=\"true\"], {p}QTableView[m13Grid=\"true\"] {{ background-color: {surface}; alternate-background-color: {alt}; color: {fg}; gridline-color: {border}; border: {2 if is_high_contrast(widget) else 1}px solid {border}; border-radius: {radius}px; selection-background-color: {sel}; selection-color: {fg}; }}",
            f"{p}QTableWidget[m13Grid=\"true\"]::item, {p}QTableView[m13Grid=\"true\"]::item {{ min-height: {row_h}px; padding: 0 8px; border-bottom: 1px solid {border}; }}",
            f"{p}QTableWidget[m13Grid=\"true\"]::item:hover, {p}QTableView[m13Grid=\"true\"]::item:hover {{ background-color: {hover}; }}",
            f"{p}QTableWidget[m13Grid=\"true\"]::item:selected, {p}QTableView[m13Grid=\"true\"]::item:selected {{ background-color: {sel}; color: {fg}; border-left: {ring_w}px solid {focus}; }}",
            f"{p}QHeaderView::section {{ background-color: {alt}; color: {sec}; border: none; border-bottom: 1px solid {border}; border-right: 1px solid {border}; padding: 0 8px; min-height: {hdr_h}px; font-weight: 600; }}",
            f"{p}QTableCornerButton::section {{ background-color: {alt}; border: none; border-bottom: 1px solid {border}; border-right: 1px solid {border}; }}",
            build_scrollbar_qss(widget, theme=theme, scope=scope),
        ]
    )


def build_scrollbar_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Scoped Fluent-styled QSS for native QScrollBar tracks, handles, and corners.

    Prevents native Qt light-mode scrollbars from remaining bright white in dark
    or high-contrast themes when widgets use raw QScrollArea/QTextEdit/QPlainTextEdit/QListWidget.
    """
    p = _scope_prefix(scope)
    hc = is_high_contrast(widget)
    dark = isDarkThemeMode(theme)
    track_bg = _token_hex_or_rgba(SemanticColor.BG_ALT, theme, widget) if hc else "transparent"
    track_border = f"1px solid {_token_hex_or_rgba(SemanticColor.BORDER_DEFAULT, theme, widget)}" if hc else "none"
    handle = _token_hex_or_rgba(SemanticColor.TEXT_PRIMARY if hc else SemanticColor.BORDER_STRONG, theme, widget)
    handle_hover = _token_hex_or_rgba(SemanticColor.ACCENT if hc else SemanticColor.TEXT_SECONDARY, theme, widget)
    handle_pressed = _token_hex_or_rgba(SemanticColor.TEXT_PRIMARY, theme, widget)
    corner_bg = _token_hex_or_rgba(SemanticColor.BG_SURFACE, theme, widget) if hc else "transparent"
    bar_w = 10 if hc else 8
    rad = 0 if hc else 3
    if not hc and not dark:
        # Subtle translucent thumb on light surfaces while keeping handle readable
        handle_c = semanticColor(SemanticColor.TEXT_SECONDARY, theme, widget)
        handle_c.setAlpha(110)
        handle = colorToQss(handle_c)
    elif not hc and dark:
        handle_c = semanticColor(SemanticColor.TEXT_SECONDARY, theme, widget)
        handle_c.setAlpha(140)
        handle = colorToQss(handle_c)

    return "\n".join(
        [
            f"{p}QScrollBar:vertical {{ background: {track_bg}; border: {track_border}; width: {bar_w}px; margin: 2px 1px 2px 1px; }}",
            f"{p}QScrollBar::handle:vertical {{ background: {handle}; border-radius: {rad}px; min-height: 24px; }}",
            f"{p}QScrollBar::handle:vertical:hover {{ background: {handle_hover}; }}",
            f"{p}QScrollBar::handle:vertical:pressed {{ background: {handle_pressed}; }}",
            f"{p}QScrollBar::add-line:vertical, {p}QScrollBar::sub-line:vertical {{ height: 0px; width: 0px; background: transparent; border: none; }}",
            f"{p}QScrollBar::add-page:vertical, {p}QScrollBar::sub-page:vertical {{ background: transparent; }}",
            f"{p}QScrollBar:horizontal {{ background: {track_bg}; border: {track_border}; height: {bar_w}px; margin: 1px 2px 1px 2px; }}",
            f"{p}QScrollBar::handle:horizontal {{ background: {handle}; border-radius: {rad}px; min-width: 24px; }}",
            f"{p}QScrollBar::handle:horizontal:hover {{ background: {handle_hover}; }}",
            f"{p}QScrollBar::handle:horizontal:pressed {{ background: {handle_pressed}; }}",
            f"{p}QScrollBar::add-line:horizontal, {p}QScrollBar::sub-line:horizontal {{ width: 0px; height: 0px; background: transparent; border: none; }}",
            f"{p}QScrollBar::add-page:horizontal, {p}QScrollBar::sub-page:horizontal {{ background: transparent; }}",
            f"{p}QAbstractScrollArea::corner {{ background: {corner_bg}; border: none; }}",
        ]
    )


def build_state_feedback_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Scoped QSS for semantic status chips (success, warning, error, info)."""
    p = _scope_prefix(scope)
    radius = int(designMetric("controlRadius", widget, 4))
    lines = []
    for role, fg_tok, bg_tok in (
        ("success", SemanticColor.SUCCESS, SemanticColor.SUCCESS_BG),
        ("warning", SemanticColor.WARNING, SemanticColor.WARNING_BG),
        ("error", SemanticColor.ERROR, SemanticColor.ERROR_BG),
        ("info", SemanticColor.INFO, SemanticColor.INFO_BG),
    ):
        fg = _token_hex_or_rgba(fg_tok, theme, widget)
        bg = _token_hex_or_rgba(bg_tok, theme, widget)
        lines.append(
            f"{p}QLabel[m13Status=\"{role}\"] {{ color: {fg}; background-color: {bg}; border: 1px solid {fg}; border-radius: {radius}px; padding: 2px 8px; }}"
        )
    return "\n".join(lines)


def build_material_surface_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Build material-aware scoped QSS for Fluent surface roles (base/nav/content/card/input/popup/data)."""
    p = _scope_prefix(scope)
    lines = []
    for role in SurfaceRole:
        normal = surface_spec(widget, role, SurfaceState.NORMAL, theme=theme)
        hover = surface_spec(widget, role, SurfaceState.HOVER, theme=theme)
        pressed = surface_spec(widget, role, SurfaceState.PRESSED, theme=theme)
        focus = surface_spec(widget, role, SurfaceState.FOCUS, theme=theme)
        disabled = surface_spec(widget, role, SurfaceState.DISABLED, theme=theme)
        error = surface_spec(widget, role, SurfaceState.ERROR, theme=theme)

        bg = colorToQss(normal.background)
        fg = colorToQss(normal.foreground)
        bd = colorToQss(normal.border)
        bw = normal.borderWidth
        rad = normal.radius
        sel = f'{p}[fluentSurfaceRole="{role.value}"]'
        if role in (SurfaceRole.BASE, SurfaceRole.NAV):
            lines.append(f"{sel} {{ background-color: {bg}; color: {fg}; border: none; }}")
        else:
            lines.append(
                f"{sel} {{ background-color: {bg}; color: {fg}; border: {bw}px solid {bd}; border-radius: {rad}px; }}"
            )
        if role in (SurfaceRole.CARD, SurfaceRole.INPUT, SurfaceRole.NAV, SurfaceRole.POPUP):
            lines.append(f"{sel}:hover {{ background-color: {colorToQss(hover.background)}; }}")
            lines.append(f"{sel}:pressed {{ background-color: {colorToQss(pressed.background)}; }}")
        if role == SurfaceRole.INPUT:
            ring_w = max(2, int(designMetric("focusRingWidth", widget, 2)))
            lines.append(
                f"{sel}:focus {{ background-color: {colorToQss(focus.background)}; border: {ring_w}px solid {colorToQss(focus.focusRing)}; }}"
            )
            lines.append(
                f'{sel}[fluentError="true"] {{ background-color: {colorToQss(error.background)}; border: {ring_w}px solid {colorToQss(error.border)}; }}'
            )
        lines.append(
            f"{sel}:disabled {{ background-color: {colorToQss(disabled.background)}; color: {colorToQss(disabled.foreground)}; }}"
        )

    lines.append(f'{p}[fluentCardPage="true"] {{ background-color: transparent; border: none; }}')
    return "\n".join(lines)


def build_control_material_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Build scoped QSS for P1 basic controls adapting to solid/material/high-contrast surfaces."""
    p = _scope_prefix(scope)
    inp_n = surface_spec(widget, SurfaceRole.INPUT, SurfaceState.NORMAL, theme=theme)
    inp_h = surface_spec(widget, SurfaceRole.INPUT, SurfaceState.HOVER, theme=theme)
    inp_p = surface_spec(widget, SurfaceRole.INPUT, SurfaceState.PRESSED, theme=theme)
    inp_f = surface_spec(widget, SurfaceRole.INPUT, SurfaceState.FOCUS, theme=theme)
    inp_d = surface_spec(widget, SurfaceRole.INPUT, SurfaceState.DISABLED, theme=theme)
    inp_e = surface_spec(widget, SurfaceRole.INPUT, SurfaceState.ERROR, theme=theme)
    pop_n = surface_spec(widget, SurfaceRole.POPUP, SurfaceState.NORMAL, theme=theme)
    bw = inp_n.borderWidth
    rad = inp_n.radius
    ring_w = max(2, int(designMetric("focusRingWidth", widget, 2)))
    accent = colorToQss(inp_n.accent)
    on_accent = _token_hex_or_rgba(SemanticColor.TEXT_ON_ACCENT, theme, widget)

    return "\n".join(
        [
            f"{p}PushButton, {p}ToolButton, {p}ToggleButton, {p}ToggleToolButton, {p}ComboBox {{ "
            f"background-color: {colorToQss(inp_n.background)}; color: {colorToQss(inp_n.foreground)}; "
            f"border: {bw}px solid {colorToQss(inp_n.border)}; border-bottom: {bw}px solid {colorToQss(inp_n.borderBottom)}; "
            f"border-radius: {rad}px; }}",
            f"{p}PushButton:hover, {p}ToolButton:hover, {p}ComboBox:hover {{ background-color: {colorToQss(inp_h.background)}; }}",
            f"{p}PushButton:pressed, {p}ToolButton:pressed, {p}ComboBox:pressed {{ background-color: {colorToQss(inp_p.background)}; }}",
            f"{p}PushButton:disabled, {p}ToolButton:disabled, {p}ComboBox:disabled {{ "
            f"background-color: {colorToQss(inp_d.background)}; color: {colorToQss(inp_d.foreground)}; border: {bw}px solid {colorToQss(inp_d.border)}; }}",
            f"{p}PrimaryPushButton, {p}PrimaryToolButton, {p}ToggleButton:checked, {p}ToggleToolButton:checked {{ "
            f"background-color: {accent}; color: {on_accent}; border: {bw}px solid {colorToQss(inp_f.focusRing if inp_n.highContrast else inp_n.accent)}; }}",
            f"{p}LineEdit, {p}SearchLineEdit, {p}PasswordLineEdit, {p}EditableComboBox {{ "
            f"background-color: {colorToQss(inp_n.background)}; color: {colorToQss(inp_n.foreground)}; "
            f"border: {bw}px solid {colorToQss(inp_n.border)}; border-bottom: {bw}px solid {colorToQss(inp_n.borderBottom)}; "
            f"border-radius: {rad}px; }}",
            f"{p}LineEdit:hover, {p}SearchLineEdit:hover {{ background-color: {colorToQss(inp_h.background)}; }}",
            f"{p}LineEdit:focus, {p}SearchLineEdit:focus {{ background-color: {colorToQss(inp_f.background)}; border: {ring_w}px solid {colorToQss(inp_f.focusRing)}; }}",
            f"{p}LineEdit[fluentError=\"true\"], {p}SearchLineEdit[fluentError=\"true\"] {{ "
            f"background-color: {colorToQss(inp_e.background)}; border: {ring_w}px solid {colorToQss(inp_e.border)}; }}",
            f"{p}LineEdit:disabled, {p}SearchLineEdit:disabled {{ background-color: {colorToQss(inp_d.background)}; color: {colorToQss(inp_d.foreground)}; }}",
            f"{p}InfoBar {{ background-color: {colorToQss(pop_n.background)}; color: {colorToQss(pop_n.foreground)}; "
            f"border: {pop_n.borderWidth}px solid {colorToQss(pop_n.border)}; border-radius: {pop_n.radius}px; }}",
        ]
    )


def build_design_system_qss(
    widget: Optional[QWidget] = None,
    *,
    theme: Theme = Theme.AUTO,
    scope: str = "",
) -> str:
    """Compose complete scoped M13 stylesheet covering surface, nav, command, form, grid, and status."""
    sections = [
        build_surface_qss(widget, theme=theme, scope=scope),
        build_navigation_qss(widget, theme=theme, scope=scope),
        build_command_bar_qss(widget, theme=theme, scope=scope),
        build_input_form_qss(widget, theme=theme, scope=scope),
        build_data_grid_qss(widget, theme=theme, scope=scope),
        build_state_feedback_qss(widget, theme=theme, scope=scope),
    ]
    return "\n".join(sections)


def render_legacy_compat_qss(
    qss: str,
    *,
    theme: Theme = Theme.AUTO,
    widget: Optional[QWidget] = None,
) -> str:
    """Render legacy `--ThemeColor*` and `--FontFamilies` QSS templates via semantic tokens.

    Keeps old QSS templates working without modifying `style_sheet.py`.
    """
    dark = isDarkThemeMode(theme)
    accent = semanticColor(SemanticColor.ACCENT, theme, widget)
    hover = semanticColor(SemanticColor.ACCENT_HOVER, theme, widget)
    pressed = semanticColor(SemanticColor.ACCENT_PRESSED, theme, widget)
    # Derive light/dark ramp cleanly around active semantic accent
    light1 = accent.lighter(115 if dark else 112)
    light2 = accent.lighter(130 if dark else 125)
    light3 = accent.lighter(145 if dark else 138)
    dark1 = accent.darker(115)
    dark2 = accent.darker(130)
    dark3 = accent.darker(145)
    families = ",".join(f"'{f}'" for f in designTokens.resolveFontFamilies(widget))
    mappings = {
        "ThemeColorPrimary": colorToQss(accent),
        "ThemeColorLight1": colorToQss(hover if dark else light1),
        "ThemeColorLight2": colorToQss(light2),
        "ThemeColorLight3": colorToQss(light3),
        "ThemeColorDark1": colorToQss(pressed if dark else hover),
        "ThemeColorDark2": colorToQss(dark2 if dark else pressed),
        "ThemeColorDark3": colorToQss(dark3),
        "FontFamilies": families,
    }
    return _LegacyQssTemplate(qss).safe_substitute(mappings)


class ThemeQssAdapter:
    """Attaches a scoped M13 stylesheet to a widget and refreshes cleanly on token changes."""

    def __init__(
        self,
        target: QWidget,
        *,
        scope: str = "",
        builder: Optional[Callable[[QWidget], str]] = None,
        theme: Theme = Theme.AUTO,
    ):
        self._target_ref = weakref.ref(target)
        self._scope = scope
        self._theme = theme
        self._builder = builder
        self._attached = True
        self.refreshCount = 0
        self._lastMaterial = None
        subscribe_material_surface(target, self.refresh)
        self.refresh()

    def refresh(self) -> None:
        if not self._attached:
            return
        w = self._target_ref()
        if w is None:
            self._attached = False
            return
        if self._builder is not None:
            qss = self._builder(w)
        else:
            qss = build_design_system_qss(w, theme=self._theme, scope=self._scope)
        try:
            self._lastMaterial = effective_material(w)
            w.setStyleSheet(qss)
            self.refreshCount += 1
        except RuntimeError:
            self._attached = False

    def detach(self) -> None:
        if not self._attached:
            return
        self._attached = False
        w = self._target_ref()
        if w is not None:
            unsubscribe_material_surface(w, self.refresh)
