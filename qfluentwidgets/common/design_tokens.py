# coding:utf-8
from enum import Enum
import inspect
from typing import Any, Callable, Dict, Optional, Tuple, Union
import weakref

from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget

from .color import FluentSystemColor
from .config import Theme, isDarkThemeMode, qconfig
from .style_sheet import ThemeColor


class MaterialMode(Enum):
    """Surface material preference with safe solid fallback when unavailable."""

    AUTO = "auto"
    SOLID = "solid"
    MICA = "mica"
    MICA_ALT = "mica_alt"
    ACRYLIC = "acrylic"
    HIGH_CONTRAST = "high_contrast"


class DensityMode(Enum):
    """UI density presets."""

    COMPACT = "compact"
    STANDARD = "standard"
    COMFORTABLE = "comfortable"


class MotionToken(Enum):
    """Unified motion duration roles (milliseconds)."""

    PRESS = "press"
    HOVER = "hover"
    INDICATOR = "indicator"
    MENU = "menu"
    PAGE = "page"
    DRAWER = "drawer"
    SKELETON = "skeleton"


MOTION_DURATIONS: Dict[MotionToken, int] = {
    MotionToken.PRESS: 80,
    MotionToken.HOVER: 100,
    MotionToken.INDICATOR: 180,
    MotionToken.MENU: 160,
    MotionToken.PAGE: 250,
    MotionToken.DRAWER: 260,
    MotionToken.SKELETON: 1200,
}


class SemanticColor(Enum):
    """Semantic color tokens covering text, surfaces, borders, focus, accent, and status."""

    # Text
    TEXT_PRIMARY = "TextPrimary"
    TEXT_SECONDARY = "TextSecondary"
    TEXT_DISABLED = "TextDisabled"
    TEXT_ON_ACCENT = "TextOnAccent"

    # Background / Surface
    BG_BASE = "BgBase"
    BG_ALT = "BgAlt"
    BG_SURFACE = "BgSurface"
    BG_ELEVATED = "BgElevated"
    BG_DISABLED = "BgDisabled"
    BG_HOVER = "BgHover"
    BG_PRESSED = "BgPressed"
    BG_SELECTED = "BgSelected"
    BG_MASK = "BgMask"

    # Border
    BORDER_DEFAULT = "BorderDefault"
    BORDER_SUBTLE = "BorderSubtle"
    BORDER_STRONG = "BorderStrong"
    BORDER_DISABLED = "BorderDisabled"

    # Focus & Accent (dynamically derived from ThemeColor unless overridden)
    FOCUS_RING = "FocusRing"
    ACCENT = "Accent"
    ACCENT_HOVER = "AccentHover"
    ACCENT_PRESSED = "AccentPressed"

    # Status
    SUCCESS = "Success"
    SUCCESS_BG = "SuccessBg"
    WARNING = "Warning"
    WARNING_BG = "WarningBg"
    ERROR = "Error"
    ERROR_BG = "ErrorBg"
    INFO = "Info"
    INFO_BG = "InfoBg"

    def color(self, theme=Theme.AUTO) -> QColor:
        """Return the default semantic color for the given theme (ignoring overrides)."""
        return _defaultSemanticColor(self, theme)


_STATIC_SEMANTIC_COLORS: Dict[SemanticColor, Tuple[Union[str, tuple], Union[str, tuple]]] = {
    # Text
    SemanticColor.TEXT_PRIMARY: ("#000000", "#ffffff"),
    SemanticColor.TEXT_SECONDARY: ((0, 0, 0, 155), (255, 255, 255, 199)),
    SemanticColor.TEXT_DISABLED: ((0, 0, 0, 92), (255, 255, 255, 92)),
    SemanticColor.TEXT_ON_ACCENT: ("#ffffff", "#000000"),

    # Background / Surface
    SemanticColor.BG_BASE: ("#f3f3f3", "#202020"),
    SemanticColor.BG_ALT: ("#ebebeb", "#272727"),
    SemanticColor.BG_SURFACE: ("#ffffff", "#2c2c2c"),
    SemanticColor.BG_ELEVATED: ("#f9f9f9", "#2c2c2c"),
    SemanticColor.BG_DISABLED: ("#f5f5f5", "#232323"),
    SemanticColor.BG_HOVER: ((0, 0, 0, 10), (255, 255, 255, 15)),
    SemanticColor.BG_PRESSED: ((0, 0, 0, 16), (255, 255, 255, 10)),
    SemanticColor.BG_SELECTED: ("#ffffff", (255, 255, 255, 42)),
    SemanticColor.BG_MASK: ((0, 0, 0, 77), (0, 0, 0, 115)),

    # Border
    SemanticColor.BORDER_DEFAULT: ("#e5e5e5", "#3d3d3d"),
    SemanticColor.BORDER_SUBTLE: ((0, 0, 0, 15), (255, 255, 255, 21)),
    SemanticColor.BORDER_STRONG: ((0, 0, 0, 115), (255, 255, 255, 138)),
    SemanticColor.BORDER_DISABLED: ("#e0e0e0", "#333333"),

    # Status (Info; others reuse FluentSystemColor)
    SemanticColor.INFO: ("#0067c0", "#60cdff"),
    SemanticColor.INFO_BG: ("#e5f1fa", "#1e3a4c"),
}

_STATUS_SYSTEM_COLORS: Dict[SemanticColor, FluentSystemColor] = {
    SemanticColor.SUCCESS: FluentSystemColor.SUCCESS_FOREGROUND,
    SemanticColor.SUCCESS_BG: FluentSystemColor.SUCCESS_BACKGROUND,
    SemanticColor.WARNING: FluentSystemColor.CAUTION_FOREGROUND,
    SemanticColor.WARNING_BG: FluentSystemColor.CAUTION_BACKGROUND,
    SemanticColor.ERROR: FluentSystemColor.CRITICAL_FOREGROUND,
    SemanticColor.ERROR_BG: FluentSystemColor.CRITICAL_BACKGROUND,
}


def _toQColor(value: Union[QColor, Qt.GlobalColor, str, tuple, list]) -> QColor:
    if isinstance(value, QColor):
        color = QColor(value)
    elif isinstance(value, (tuple, list)):
        color = QColor(*value)
    else:
        color = QColor(value)

    if not color.isValid():
        raise ValueError(f"Invalid color value: {value!r}")
    return color


def computeAccentDerivedColor(base: QColor, token: ThemeColor, dark: bool) -> QColor:
    """Compute ThemeColor variant for an explicit light/dark mode from any base accent QColor."""
    base_c = QColor(base)
    h, s, v, _ = base_c.getHsvF()
    if dark:
        s *= 0.84
        v = 1.0
        if token == ThemeColor.DARK_1:
            v *= 0.9
        elif token == ThemeColor.DARK_2:
            s *= 0.977
            v *= 0.82
        elif token == ThemeColor.DARK_3:
            s *= 0.95
            v *= 0.7
        elif token == ThemeColor.LIGHT_1:
            s *= 0.92
        elif token == ThemeColor.LIGHT_2:
            s *= 0.78
        elif token == ThemeColor.LIGHT_3:
            s *= 0.65
    else:
        if token == ThemeColor.DARK_1:
            v *= 0.75
        elif token == ThemeColor.DARK_2:
            s *= 1.05
            v *= 0.5
        elif token == ThemeColor.DARK_3:
            s *= 1.1
            v *= 0.4
        elif token == ThemeColor.LIGHT_1:
            v *= 1.05
        elif token == ThemeColor.LIGHT_2:
            s *= 0.75
            v *= 1.05
        elif token == ThemeColor.LIGHT_3:
            s *= 0.65
            v *= 1.05
    return QColor.fromHsvF(h, min(s, 1.0), min(v, 1.0))


def _themeColorFor(token: ThemeColor, dark: bool, baseColor: Optional[QColor] = None) -> QColor:
    """Compute ThemeColor variant for an explicit light/dark mode."""
    base = QColor(baseColor) if baseColor is not None else QColor(qconfig.get(qconfig._cfg.themeColor))
    return computeAccentDerivedColor(base, token, dark)


# High-contrast semantic overrides ensuring WCAG AA/AAA readability
_HIGH_CONTRAST_COLORS: Dict[SemanticColor, Tuple[Union[str, tuple], Union[str, tuple]]] = {
    SemanticColor.TEXT_PRIMARY: ("#000000", "#ffffff"),
    SemanticColor.TEXT_SECONDARY: ("#1a1a1a", "#f2f2f2"),
    SemanticColor.TEXT_DISABLED: ("#595959", "#a6a6a6"),
    SemanticColor.TEXT_ON_ACCENT: ("#ffffff", "#000000"),
    SemanticColor.BG_BASE: ("#ffffff", "#000000"),
    SemanticColor.BG_ALT: ("#f5f5f5", "#0d0d0d"),
    SemanticColor.BG_SURFACE: ("#ffffff", "#000000"),
    SemanticColor.BG_ELEVATED: ("#ffffff", "#121212"),
    SemanticColor.BG_DISABLED: ("#f2f2f2", "#141414"),
    SemanticColor.BG_HOVER: ("#e6f0ff", "#1a3352"),
    SemanticColor.BG_PRESSED: ("#cce0ff", "#264d7a"),
    SemanticColor.BG_SELECTED: ("#cce5ff", "#1f4b7a"),
    SemanticColor.BG_MASK: ((0, 0, 0, 150), (0, 0, 0, 180)),
    SemanticColor.BORDER_DEFAULT: ("#000000", "#ffffff"),
    SemanticColor.BORDER_SUBTLE: ("#333333", "#d9d9d9"),
    SemanticColor.BORDER_STRONG: ("#000000", "#ffffff"),
    SemanticColor.BORDER_DISABLED: ("#666666", "#999999"),
    SemanticColor.FOCUS_RING: ("#0039a6", "#ffff00"),
    SemanticColor.ACCENT: ("#0039a6", "#1aebff"),
    SemanticColor.ACCENT_HOVER: ("#002673", "#70f5ff"),
    SemanticColor.ACCENT_PRESSED: ("#001a4d", "#00b8cc"),
    SemanticColor.SUCCESS: ("#006600", "#3ff23f"),
    SemanticColor.SUCCESS_BG: ("#e6ffe6", "#002600"),
    SemanticColor.WARNING: ("#7a4b00", "#ffff00"),
    SemanticColor.WARNING_BG: ("#fff8cc", "#2b2400"),
    SemanticColor.ERROR: ("#a40000", "#ff6666"),
    SemanticColor.ERROR_BG: ("#ffe6e6", "#330000"),
    SemanticColor.INFO: ("#0039a6", "#76c9ff"),
    SemanticColor.INFO_BG: ("#e6f0ff", "#001f4d"),
}


def _defaultSemanticColor(
    token: SemanticColor,
    theme=Theme.AUTO,
    *,
    highContrast: bool = False,
    accentBase: Optional[QColor] = None,
) -> QColor:
    dark = isDarkThemeMode(theme)
    if highContrast and token in _HIGH_CONTRAST_COLORS:
        light_val, dark_val = _HIGH_CONTRAST_COLORS[token]
        return _toQColor(dark_val if dark else light_val)
    if token in _STATUS_SYSTEM_COLORS:
        return _STATUS_SYSTEM_COLORS[token].color(Theme.DARK if dark else Theme.LIGHT)

    if token in (SemanticColor.FOCUS_RING, SemanticColor.ACCENT):
        return _themeColorFor(ThemeColor.PRIMARY, dark, baseColor=accentBase)
    if token == SemanticColor.ACCENT_HOVER:
        return _themeColorFor(ThemeColor.LIGHT_1 if dark else ThemeColor.DARK_1, dark, baseColor=accentBase)
    if token == SemanticColor.ACCENT_PRESSED:
        return _themeColorFor(ThemeColor.DARK_1 if dark else ThemeColor.DARK_2, dark, baseColor=accentBase)

    light_val, dark_val = _STATIC_SEMANTIC_COLORS[token]
    return _toQColor(dark_val if dark else light_val)


def colorToQss(color: QColor) -> str:
    """Format a QColor for QSS, preserving hex format for opaque colors."""
    if color.alpha() == 255:
        return color.name()
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha() / 255.0:.3f})"


try:
    from shiboken6 import isValid as _shiboken_is_valid
except Exception:
    _shiboken_is_valid = None


def _isQtObjectValid(obj) -> bool:
    if obj is None:
        return False
    if _shiboken_is_valid is None:
        return True
    try:
        return bool(_shiboken_is_valid(obj))
    except Exception:
        return True


def _resolveWidgetRef(ref):
    return ref() if isinstance(ref, weakref.ref) else ref


DENSITY_METRICS: Dict[DensityMode, Dict[str, int]] = {
    DensityMode.COMPACT: {
        "controlHeight": 28,
        "tableRowHeight": 28,
        "iconSize": 14,
        "spacing": 4,
        "pageMargin": 12,
        "controlRadius": 4,
        "overlayRadius": 8,
        "containerRadius": 8,
        "focusRingWidth": 2,
        # TopNavigationBar
        "navBarHeight": 44,
        "navItemHeight": 36,
        "navIconSize": 16,
        "navIconOnlyWidth": 48,
        "navItemMinWidth": 68,
        "navItemMaxWidth": 220,
        "navItemRadius": 4,
        "navIconPaddingLeft": 12,
        "navIconTextGap": 6,
        "navTextPaddingRight": 12,
        "navFontSize": 12,
        "navItemGap": 4,
        "navIndicatorHeight": 2,
        "navReturnButtonWidth": 36,
        # CommandBar
        "commandBarHeight": 28,
        "commandButtonHeight": 28,
        "commandIconSize": 14,
        "commandIconOnlyWidth": 40,
        "commandTightWidth": 30,
        "commandSpacing": 2,
        "commandItemHeight": 28,
        "commandFontSize": 11,
        "commandSeparatorSize": 7,
        "commandDragHandleSize": 16,
        "commandTextPaddingX": 10,
        "commandIconPaddingLeft": 8,
        "commandIconTextGap": 4,
        "commandTextPaddingRight": 10,
        "commandTextUnderIconHeight": 42,
        # Drawer
        "drawerTitleFontSize": 14,
        "drawerCloseButtonSize": 28,
        "drawerTitleMarginX": 12,
        "drawerTitleMarginY": 4,
        "drawerBorderRadius": 0,
        # M3 Status & Feedback
        "badgeHeight": 20,
        "badgeFontSize": 11,
        "badgePaddingX": 6,
        "badgeGap": 4,
        "badgeDotSize": 6,
        "badgeIconSize": 12,
        "tagHeight": 22,
        "tagFontSize": 11,
        "tagPaddingX": 8,
        "tagGap": 4,
        "tagCloseButtonSize": 14,
        "tagIconSize": 12,
        "statusBarHeight": 24,
        "statusBarFontSize": 11,
        "statusBarPaddingX": 8,
        "statusBarSpacing": 6,
        "skeletonLineHeight": 12,
        "skeletonAvatarSize": 32,
        "skeletonGap": 6,
        "stateIconSize": 36,
        "stateTitleFontSize": 14,
        "stateDescFontSize": 12,
        "stateMaxWidth": 360,
        "statePadding": 16,
        # M3 Inputs
        "inputFontSize": 12,
        "inputPaddingX": 8,
        "spinStepButtonWidth": 24,
        "unitMinWidth": 28,
        "errorFontSize": 11,
        # M4 Data & Forms
        "gridHeaderHeight": 30,
        "gridFontSize": 12,
        "gridCheckColumnWidth": 36,
        "propertyGroupHeight": 28,
        "propertyLabelMinWidth": 100,
        "propertyResetButtonSize": 22,
        "formFieldSpacing": 10,
        "formLabelFontSize": 12,
        "formHelpFontSize": 11,
        # M5 Professional Layout
        "adaptiveGutter": 8,
        "adaptiveCompactMargin": 12,
        "adaptiveExpandedMargin": 16,
        "adaptivePanelCollapsedWidth": 44,
        "adaptivePanelHeaderHeight": 32,
        "listDetailsListMinWidth": 200,
        "listDetailsListWidth": 240,
        "listDetailsHeaderHeight": 36,
        "dockTitleHeight": 28,
        "dockTitleFontSize": 12,
        # M6 CommandPalette
        "paletteWidth": 460,
        "paletteMaxHeight": 340,
        "paletteItemHeight": 34,
        "paletteSearchHeight": 36,
        "paletteFontSize": 12,
        "paletteMetaFontSize": 11,
        "palettePadding": 6,
        "paletteIconSize": 14,
    },
    DensityMode.STANDARD: {
        "controlHeight": 32,
        "tableRowHeight": 36,
        "iconSize": 16,
        "spacing": 8,
        "pageMargin": 24,
        "controlRadius": 4,
        "overlayRadius": 8,
        "containerRadius": 10,
        "focusRingWidth": 2,
        # TopNavigationBar (matches existing Standard appearance)
        "navBarHeight": 56,
        "navItemHeight": 48,
        "navIconSize": 20,
        "navIconOnlyWidth": 60,
        "navItemMinWidth": 80,
        "navItemMaxWidth": 240,
        "navItemRadius": 5,
        "navIconPaddingLeft": 16,
        "navIconTextGap": 8,
        "navTextPaddingRight": 16,
        "navFontSize": 12,
        "navItemGap": 4,
        "navIndicatorHeight": 3,
        "navReturnButtonWidth": 40,
        # CommandBar (matches existing Standard appearance)
        "commandBarHeight": 34,
        "commandButtonHeight": 34,
        "commandIconSize": 16,
        "commandIconOnlyWidth": 48,
        "commandTightWidth": 36,
        "commandSpacing": 4,
        "commandItemHeight": 32,
        "commandFontSize": 12,
        "commandSeparatorSize": 9,
        "commandDragHandleSize": 20,
        "commandTextPaddingX": 16,
        "commandIconPaddingLeft": 11,
        "commandIconTextGap": 6,
        "commandTextPaddingRight": 14,
        "commandTextUnderIconHeight": 50,
        # Drawer (matches existing Standard appearance)
        "drawerTitleFontSize": 16,
        "drawerCloseButtonSize": 32,
        "drawerTitleMarginX": 16,
        "drawerTitleMarginY": 8,
        "drawerBorderRadius": 0,
        # M3 Status & Feedback
        "badgeHeight": 24,
        "badgeFontSize": 12,
        "badgePaddingX": 8,
        "badgeGap": 5,
        "badgeDotSize": 6,
        "badgeIconSize": 14,
        "tagHeight": 26,
        "tagFontSize": 12,
        "tagPaddingX": 10,
        "tagGap": 6,
        "tagCloseButtonSize": 16,
        "tagIconSize": 14,
        "statusBarHeight": 30,
        "statusBarFontSize": 12,
        "statusBarPaddingX": 12,
        "statusBarSpacing": 8,
        "skeletonLineHeight": 14,
        "skeletonAvatarSize": 40,
        "skeletonGap": 8,
        "stateIconSize": 48,
        "stateTitleFontSize": 16,
        "stateDescFontSize": 13,
        "stateMaxWidth": 420,
        "statePadding": 24,
        # M3 Inputs
        "inputFontSize": 13,
        "inputPaddingX": 10,
        "spinStepButtonWidth": 28,
        "unitMinWidth": 32,
        "errorFontSize": 12,
        # M4 Data & Forms
        "gridHeaderHeight": 36,
        "gridFontSize": 13,
        "gridCheckColumnWidth": 42,
        "propertyGroupHeight": 34,
        "propertyLabelMinWidth": 120,
        "propertyResetButtonSize": 24,
        "formFieldSpacing": 14,
        "formLabelFontSize": 13,
        "formHelpFontSize": 12,
        # M5 Professional Layout
        "adaptiveGutter": 12,
        "adaptiveCompactMargin": 12,
        "adaptiveExpandedMargin": 24,
        "adaptivePanelCollapsedWidth": 48,
        "adaptivePanelHeaderHeight": 36,
        "listDetailsListMinWidth": 240,
        "listDetailsListWidth": 300,
        "listDetailsHeaderHeight": 42,
        "dockTitleHeight": 32,
        "dockTitleFontSize": 13,
        # M6 CommandPalette
        "paletteWidth": 540,
        "paletteMaxHeight": 420,
        "paletteItemHeight": 42,
        "paletteSearchHeight": 42,
        "paletteFontSize": 13,
        "paletteMetaFontSize": 11,
        "palettePadding": 8,
        "paletteIconSize": 16,
    },
    DensityMode.COMFORTABLE: {
        "controlHeight": 40,
        "tableRowHeight": 44,
        "iconSize": 20,
        "spacing": 12,
        "pageMargin": 32,
        "controlRadius": 4,
        "overlayRadius": 8,
        "containerRadius": 12,
        "focusRingWidth": 2,
        # TopNavigationBar
        "navBarHeight": 64,
        "navItemHeight": 56,
        "navIconSize": 24,
        "navIconOnlyWidth": 68,
        "navItemMinWidth": 96,
        "navItemMaxWidth": 280,
        "navItemRadius": 6,
        "navIconPaddingLeft": 18,
        "navIconTextGap": 10,
        "navTextPaddingRight": 20,
        "navFontSize": 13,
        "navItemGap": 8,
        "navIndicatorHeight": 3,
        "navReturnButtonWidth": 46,
        # CommandBar
        "commandBarHeight": 42,
        "commandButtonHeight": 42,
        "commandIconSize": 20,
        "commandIconOnlyWidth": 56,
        "commandTightWidth": 44,
        "commandSpacing": 8,
        "commandItemHeight": 40,
        "commandFontSize": 14,
        "commandSeparatorSize": 11,
        "commandDragHandleSize": 24,
        "commandTextPaddingX": 20,
        "commandIconPaddingLeft": 12,
        "commandIconTextGap": 8,
        "commandTextPaddingRight": 18,
        "commandTextUnderIconHeight": 60,
        # Drawer
        "drawerTitleFontSize": 18,
        "drawerCloseButtonSize": 40,
        "drawerTitleMarginX": 24,
        "drawerTitleMarginY": 12,
        "drawerBorderRadius": 0,
        # M3 Status & Feedback
        "badgeHeight": 28,
        "badgeFontSize": 13,
        "badgePaddingX": 10,
        "badgeGap": 6,
        "badgeDotSize": 8,
        "badgeIconSize": 16,
        "tagHeight": 32,
        "tagFontSize": 13,
        "tagPaddingX": 12,
        "tagGap": 8,
        "tagCloseButtonSize": 20,
        "tagIconSize": 16,
        "statusBarHeight": 36,
        "statusBarFontSize": 13,
        "statusBarPaddingX": 16,
        "statusBarSpacing": 12,
        "skeletonLineHeight": 18,
        "skeletonAvatarSize": 48,
        "skeletonGap": 10,
        "stateIconSize": 56,
        "stateTitleFontSize": 18,
        "stateDescFontSize": 14,
        "stateMaxWidth": 480,
        "statePadding": 32,
        # M3 Inputs
        "inputFontSize": 14,
        "inputPaddingX": 12,
        "spinStepButtonWidth": 34,
        "unitMinWidth": 38,
        "errorFontSize": 12,
        # M4 Data & Forms
        "gridHeaderHeight": 42,
        "gridFontSize": 14,
        "gridCheckColumnWidth": 48,
        "propertyGroupHeight": 40,
        "propertyLabelMinWidth": 140,
        "propertyResetButtonSize": 28,
        "formFieldSpacing": 18,
        "formLabelFontSize": 14,
        "formHelpFontSize": 12,
        # M5 Professional Layout
        "adaptiveGutter": 16,
        "adaptiveCompactMargin": 16,
        "adaptiveExpandedMargin": 32,
        "adaptivePanelCollapsedWidth": 56,
        "adaptivePanelHeaderHeight": 44,
        "listDetailsListMinWidth": 280,
        "listDetailsListWidth": 360,
        "listDetailsHeaderHeight": 48,
        "dockTitleHeight": 38,
        "dockTitleFontSize": 14,
        # M6 CommandPalette
        "paletteWidth": 620,
        "paletteMaxHeight": 500,
        "paletteItemHeight": 48,
        "paletteSearchHeight": 48,
        "paletteFontSize": 14,
        "paletteMetaFontSize": 12,
        "palettePadding": 12,
        "paletteIconSize": 18,
    },
}


class _WidgetOverride:
    """Stores sparse local overrides attached to a widget subtree."""

    def __init__(self):
        self.density: Optional[DensityMode] = None
        self.reducedMotion: Optional[bool] = None
        self.materialMode: Optional[MaterialMode] = None
        self.accentColor: Optional[QColor] = None
        self.fontFamilies: Optional[list] = None
        self.colors: Dict[SemanticColor, Tuple[Optional[QColor], Optional[QColor]]] = {}
        self.metrics: Dict[str, int] = {}
        self.durations: Dict[MotionToken, int] = {}
        # Explicit masks so previewing a removed global override shows true default
        # without mutating global state.
        self.maskedColors: Dict[SemanticColor, Tuple[bool, bool]] = {}
        self.maskedMetrics: set = set()
        self.maskedDurations: set = set()

    def isEmpty(self) -> bool:
        return (
            self.density is None
            and self.reducedMotion is None
            and self.materialMode is None
            and self.accentColor is None
            and self.fontFamilies is None
            and not self.colors
            and not self.metrics
            and not self.durations
            and not self.maskedColors
            and not self.maskedMetrics
            and not self.maskedDurations
        )


def _ancestorChain(widget: Optional[QWidget]):
    """Yield widget and its live QWidget ancestors from nearest to root."""
    cur = widget
    seen = set()
    while cur is not None and _isQtObjectValid(cur):
        cid = id(cur)
        if cid in seen:
            break
        seen.add(cid)
        yield cur
        if not isinstance(cur, QWidget):
            break
        try:
            cur = cur.parentWidget()
        except RuntimeError:
            break


def _isSameOrDescendant(scope: QWidget, target: QWidget) -> bool:
    if scope is target:
        return True
    if not (_isQtObjectValid(scope) and _isQtObjectValid(target)):
        return False
    if not isinstance(scope, QWidget) or not isinstance(target, QWidget):
        return False
    try:
        return scope.isAncestorOf(target)
    except RuntimeError:
        return False


class _BatchUpdateContext:
    """Context manager that coalesces token updates into one effective refresh."""

    def __init__(self, manager: "DesignTokensManager"):
        self._manager = manager

    def __enter__(self):
        self._manager._batchDepth += 1
        return self._manager

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._manager._exitBatch()
        return False


class DesignTokensManager(QObject):
    """Central manager for semantic colors, density, metrics, material, and motion policy.

    Supports global settings plus weak-referenced per-widget subtree overrides
    that can be individually cleared or fully reset to follow parent/global values.
    """

    densityChanged = Signal(object)
    reducedMotionChanged = Signal(bool)
    materialModeChanged = Signal(object)
    tokensChanged = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._density = DensityMode.STANDARD
        self._reducedMotion = False
        self._materialMode = MaterialMode.SOLID
        self._materialModeExplicit = False
        self._colorOverrides: Dict[SemanticColor, Tuple[Optional[QColor], Optional[QColor]]] = {}
        self._metricOverrides: Dict[str, int] = {}
        self._durationOverrides: Dict[MotionToken, int] = {}
        self._localOverrides = weakref.WeakKeyDictionary()
        self._subscribers = weakref.WeakKeyDictionary()
        self._destroyedConnected = weakref.WeakSet()
        self._cacheInvalidators = []
        self._connectedCfgRefs = weakref.WeakSet()
        self._version = 0
        self._batchDepth = 0
        self._pendingGlobalNotify = False
        self._pendingScopes = []
        self._pendingReasons = set()

        qconfig.themeChanged.connect(self._onGlobalThemeChanged)
        qconfig.themeColorChanged.connect(self._onGlobalThemeColorChanged)
        self._ensureCfgSignalsConnected()

    def _ensureCfgSignalsConnected(self):
        """Fallback for qconfig._cfg.themeColorChanged when _cfg is swapped without qconfig.load()."""
        cfg = getattr(qconfig, "_cfg", None)
        if cfg is None or cfg is qconfig:
            return
        if getattr(qconfig, "_forwardedThemeColorCfg", None) is cfg:
            return
        try:
            if cfg in self._connectedCfgRefs:
                return
            self._connectedCfgRefs.add(cfg)
            sig = getattr(cfg, "themeColorChanged", None)
            if sig is not None:
                sig.connect(self._onGlobalThemeColorChanged)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Batching & cache invalidation hooks (M11 interop)
    # ------------------------------------------------------------------
    def batchUpdate(self) -> _BatchUpdateContext:
        """Coalesce multiple token changes into a single refresh dispatch."""
        return _BatchUpdateContext(self)

    def _exitBatch(self):
        if self._batchDepth <= 0:
            return
        self._batchDepth -= 1
        if self._batchDepth == 0:
            need_global = self._pendingGlobalNotify
            scopes = list(self._pendingScopes)
            reasons = frozenset(self._pendingReasons)
            self._pendingGlobalNotify = False
            self._pendingScopes.clear()
            self._pendingReasons.clear()
            if need_global:
                self._emitCacheInvalidation(reasons, scope=None)
                self.tokensChanged.emit()
                self._dispatch(scope=None)
            elif scopes:
                deduped = []
                for ref in scopes:
                    w = _resolveWidgetRef(ref)
                    if w is not None and _isQtObjectValid(w) and w not in deduped:
                        deduped.append(w)
                if deduped:
                    self._emitCacheInvalidation(reasons, scope=deduped[0] if len(deduped) == 1 else None)
                    for w in deduped:
                        self._dispatch(scope=w)

    def registerCacheInvalidator(self, callback: Callable):
        """Register a callback invoked as callback(reasons: frozenset[str], scope: Optional[QWidget]).

        Allows M11 or external render caches to clear only affected entries on coalesced refreshes.
        """
        self._ensureCfgSignalsConnected()
        cb_ref = weakref.WeakMethod(callback) if inspect.ismethod(callback) else callback
        for existing in self._cacheInvalidators:
            if _resolveWidgetRef(existing) == callback:
                return
        self._cacheInvalidators.append(cb_ref)

    def unregisterCacheInvalidator(self, callback: Callable):
        self._cacheInvalidators = [
            ref for ref in self._cacheInvalidators
            if _resolveWidgetRef(ref) not in (None, callback)
        ]

    def version(self) -> int:
        """Monotonic revision counter incremented once per effective token invalidation."""
        return self._version

    def _emitCacheInvalidation(self, reasons: frozenset, scope: Optional[QWidget] = None):
        self._version += 1
        alive = []
        for cb_ref in list(self._cacheInvalidators):
            cb = _resolveWidgetRef(cb_ref)
            if cb is None:
                continue
            try:
                cb(reasons, scope)
                alive.append(cb_ref)
            except RuntimeError:
                continue
        self._cacheInvalidators = alive

    # ------------------------------------------------------------------
    # Global configuration
    # ------------------------------------------------------------------
    def density(self) -> DensityMode:
        return self._density

    def setDensity(self, mode: DensityMode):
        if not isinstance(mode, DensityMode):
            raise TypeError(f"Expected DensityMode, got {type(mode).__name__}")
        if mode == self._density:
            return
        self._density = mode
        self.densityChanged.emit(mode)
        self._notifyAll("density")

    def isReducedMotion(self) -> bool:
        return self._reducedMotion

    def setReducedMotion(self, enabled: bool):
        enabled = bool(enabled)
        if enabled == self._reducedMotion:
            return
        self._reducedMotion = enabled
        self.reducedMotionChanged.emit(enabled)
        self._notifyAll("motion")

    def materialMode(self) -> MaterialMode:
        return self._materialMode

    def hasExplicitMaterialMode(self) -> bool:
        """Return True if global materialMode was explicitly set rather than left at default."""
        return self._materialModeExplicit

    def explicitMaterialMode(self) -> Optional[MaterialMode]:
        """Return the explicitly set global MaterialMode, or None when unspecified."""
        return self._materialMode if self._materialModeExplicit else None

    def clearExplicitMaterialMode(self):
        """Reset global materialMode to unspecified (inherits legacy config / window role default)."""
        if not self._materialModeExplicit and self._materialMode == MaterialMode.SOLID:
            return
        self._materialModeExplicit = False
        self._materialMode = MaterialMode.SOLID
        self.materialModeChanged.emit(self._materialMode)
        self._notifyAll("material")

    def setMaterialMode(self, mode: MaterialMode):
        if not isinstance(mode, MaterialMode):
            raise TypeError(f"Expected MaterialMode, got {type(mode).__name__}")
        if mode == self._materialMode and self._materialModeExplicit:
            return
        self._materialMode = mode
        self._materialModeExplicit = True
        self.materialModeChanged.emit(mode)
        self._notifyAll("material")

    def setSemanticColorOverride(self, token: SemanticColor, light=None, dark=None):
        if not isinstance(token, SemanticColor):
            raise TypeError(f"Expected SemanticColor, got {type(token).__name__}")
        if light is None and dark is None:
            self.clearSemanticColorOverride(token)
            return
        light_c = _toQColor(light) if light is not None else None
        dark_c = _toQColor(dark) if dark is not None else None
        self._colorOverrides[token] = (light_c, dark_c)
        self._notifyAll("colors")

    def clearSemanticColorOverride(self, token: Optional[SemanticColor] = None):
        if token is None:
            if not self._colorOverrides:
                return
            self._colorOverrides.clear()
        elif token in self._colorOverrides:
            del self._colorOverrides[token]
        else:
            return
        self._notifyAll("colors")

    def clearSemanticColorSlot(self, token: SemanticColor, slot: str):
        """Remove only the 'light' or 'dark' override slot for token, keeping the other slot intact."""
        if not isinstance(token, SemanticColor):
            raise TypeError(f"Expected SemanticColor, got {type(token).__name__}")
        if slot not in ("light", "dark"):
            raise ValueError(f"Invalid theme slot: {slot!r}")
        if token not in self._colorOverrides:
            return
        lc, dc = self._colorOverrides[token]
        if slot == "light":
            if lc is None:
                return
            lc = None
        else:
            if dc is None:
                return
            dc = None
        if lc is None and dc is None:
            del self._colorOverrides[token]
        else:
            self._colorOverrides[token] = (lc, dc)
        self._notifyAll("colors")

    def setMetricOverride(self, name: str, value: int):
        if value is None:
            self.clearMetricOverride(name)
            return
        val = int(value)
        if self._metricOverrides.get(name) == val:
            return
        self._metricOverrides[name] = val
        self._notifyAll("metrics")

    def clearMetricOverride(self, name: Optional[str] = None):
        if name is None:
            if not self._metricOverrides:
                return
            self._metricOverrides.clear()
        elif name in self._metricOverrides:
            del self._metricOverrides[name]
        else:
            return
        self._notifyAll("metrics")

    def setMotionDurationOverride(self, token: MotionToken, durationMs: int):
        if not isinstance(token, MotionToken):
            raise TypeError(f"Expected MotionToken, got {type(token).__name__}")
        if durationMs is None:
            self.clearMotionDurationOverride(token)
            return
        val = max(0, int(durationMs))
        if self._durationOverrides.get(token) == val:
            return
        self._durationOverrides[token] = val
        self._notifyAll("motion")

    def clearMotionDurationOverride(self, token: Optional[MotionToken] = None):
        if token is None:
            if not self._durationOverrides:
                return
            self._durationOverrides.clear()
        elif token in self._durationOverrides:
            del self._durationOverrides[token]
        else:
            return
        self._notifyAll("motion")

    def reset(self):
        """Reset all global design tokens to defaults (Standard, motion on, solid, no overrides)."""
        changed = (
            self._density != DensityMode.STANDARD
            or self._reducedMotion
            or self._materialMode != MaterialMode.SOLID
            or self._materialModeExplicit
            or bool(self._colorOverrides)
            or bool(self._metricOverrides)
            or bool(self._durationOverrides)
        )
        old_density = self._density
        old_reduced = self._reducedMotion
        old_material = self._materialMode
        old_explicit = self._materialModeExplicit
        self._density = DensityMode.STANDARD
        self._reducedMotion = False
        self._materialMode = MaterialMode.SOLID
        self._materialModeExplicit = False
        self._colorOverrides.clear()
        self._metricOverrides.clear()
        self._durationOverrides.clear()
        if old_density != self._density:
            self.densityChanged.emit(self._density)
        if old_reduced != self._reducedMotion:
            self.reducedMotionChanged.emit(self._reducedMotion)
        if old_material != self._materialMode or old_explicit:
            self.materialModeChanged.emit(self._materialMode)
        if changed:
            self._notifyAll("reset")

    # ------------------------------------------------------------------
    # Snapshot / restore & inspection helpers (Theme Designer)
    # ------------------------------------------------------------------
    def globalOverrides(self) -> dict:
        """Return a shallow copy of current global token overrides."""
        return {
            "density": self._density,
            "reducedMotion": self._reducedMotion,
            "materialMode": self._materialMode,
            "colors": {
                k: (QColor(v[0]) if v[0] is not None else None, QColor(v[1]) if v[1] is not None else None)
                for k, v in self._colorOverrides.items()
            },
            "metrics": dict(self._metricOverrides),
            "durations": dict(self._durationOverrides),
        }

    def snapshotGlobal(self) -> dict:
        """Capture global token state (including qconfig theme/accent/fonts) for safe rollback."""
        return {
            **self.globalOverrides(),
            "materialModeExplicit": self._materialModeExplicit,
            "theme": qconfig.get(qconfig.themeMode),
            "accentColor": qconfig.get(qconfig.themeColor).name(),
            "fontFamilies": list(qconfig.get(qconfig.fontFamilies)),
        }

    def restoreGlobal(self, snapshot: dict, *, restoreTheme: bool = True):
        """Restore global design token state captured by snapshotGlobal() in one batch."""
        from .style_sheet import setTheme, setThemeColor
        from .font import setFontFamilies

        with self.batchUpdate():
            old_d = self._density
            old_r = self._reducedMotion
            old_m = self._materialMode
            old_exp = self._materialModeExplicit
            self._density = snapshot["density"]
            self._reducedMotion = bool(snapshot["reducedMotion"])
            self._materialMode = snapshot.get("materialMode", MaterialMode.SOLID)
            self._materialModeExplicit = bool(
                snapshot.get("materialModeExplicit", self._materialMode != MaterialMode.SOLID)
            )
            self._colorOverrides = {
                k: (QColor(v[0]) if v[0] is not None else None, QColor(v[1]) if v[1] is not None else None)
                for k, v in snapshot.get("colors", {}).items()
            }
            self._metricOverrides = dict(snapshot.get("metrics", {}))
            self._durationOverrides = dict(snapshot.get("durations", {}))
            if old_d != self._density:
                self.densityChanged.emit(self._density)
            if old_r != self._reducedMotion:
                self.reducedMotionChanged.emit(self._reducedMotion)
            if old_m != self._materialMode or old_exp != self._materialModeExplicit:
                self.materialModeChanged.emit(self._materialMode)
            if restoreTheme:
                if "theme" in snapshot:
                    setTheme(snapshot["theme"], save=False)
                if "accentColor" in snapshot:
                    setThemeColor(snapshot["accentColor"], save=False)
                if "fontFamilies" in snapshot:
                    setFontFamilies(list(snapshot["fontFamilies"]), save=False)
            self._notifyAll("restore")

    def snapshotWidget(self, widget: QWidget) -> Optional[dict]:
        """Capture sparse local overrides directly attached to widget (None if empty)."""
        ov = self._localOverrides.get(widget)
        if ov is None or ov.isEmpty():
            return None
        return {
            "density": ov.density,
            "reducedMotion": ov.reducedMotion,
            "materialMode": ov.materialMode,
            "colors": {
                k: (QColor(v[0]) if v[0] is not None else None, QColor(v[1]) if v[1] is not None else None)
                for k, v in ov.colors.items()
            },
            "metrics": dict(ov.metrics),
            "durations": dict(ov.durations),
        }

    def restoreWidget(self, widget: QWidget, snapshot: Optional[dict]):
        """Restore sparse local overrides directly attached to widget in one batch."""
        if snapshot is None:
            self.clearWidgetOverrides(widget)
            return
        with self.batchUpdate():
            ov = self._ensureOverride(widget)
            ov.density = snapshot.get("density")
            ov.reducedMotion = snapshot.get("reducedMotion")
            ov.materialMode = snapshot.get("materialMode")
            ov.colors = {
                k: (QColor(v[0]) if v[0] is not None else None, QColor(v[1]) if v[1] is not None else None)
                for k, v in snapshot.get("colors", {}).items()
            }
            ov.metrics = dict(snapshot.get("metrics", {}))
            ov.durations = dict(snapshot.get("durations", {}))
            self._pruneOverrideIfEmpty(widget)
            self._notifySubtree(widget, "restore")

    # ------------------------------------------------------------------
    # Local widget subtree overrides
    # ------------------------------------------------------------------
    def _ensureOverride(self, widget: QWidget) -> _WidgetOverride:
        ov = self._localOverrides.get(widget)
        if ov is None:
            ov = _WidgetOverride()
            self._localOverrides[widget] = ov
            self._watchDestroyed(widget)
        return ov

    def _pruneOverrideIfEmpty(self, widget: QWidget):
        ov = self._localOverrides.get(widget)
        if ov is not None and ov.isEmpty():
            self._localOverrides.pop(widget, None)

    def hasLocalOverrides(self, widget: QWidget) -> bool:
        """Return True if widget or any ancestor defines local overrides."""
        for cur in _ancestorChain(widget):
            if cur in self._localOverrides:
                return True
        return False

    def setWidgetDensity(self, widget: QWidget, mode: Optional[DensityMode]):
        if mode is not None and not isinstance(mode, DensityMode):
            raise TypeError(f"Expected DensityMode or None, got {type(mode).__name__}")
        if mode is None:
            ov = self._localOverrides.get(widget)
            if ov is None or ov.density is None:
                return
            ov.density = None
            self._pruneOverrideIfEmpty(widget)
        else:
            ov = self._ensureOverride(widget)
            if ov.density == mode:
                return
            ov.density = mode
        self._notifySubtree(widget, "density")

    def setWidgetReducedMotion(self, widget: QWidget, enabled: Optional[bool]):
        if enabled is None:
            ov = self._localOverrides.get(widget)
            if ov is None or ov.reducedMotion is None:
                return
            ov.reducedMotion = None
            self._pruneOverrideIfEmpty(widget)
        else:
            enabled = bool(enabled)
            ov = self._ensureOverride(widget)
            if ov.reducedMotion == enabled:
                return
            ov.reducedMotion = enabled
        self._notifySubtree(widget, "motion")

    def setWidgetMaterialMode(self, widget: QWidget, mode: Optional[MaterialMode]):
        if mode is not None and not isinstance(mode, MaterialMode):
            raise TypeError(f"Expected MaterialMode or None, got {type(mode).__name__}")
        if mode is None:
            ov = self._localOverrides.get(widget)
            if ov is None or ov.materialMode is None:
                return
            ov.materialMode = None
            self._pruneOverrideIfEmpty(widget)
        else:
            ov = self._ensureOverride(widget)
            if ov.materialMode == mode:
                return
            ov.materialMode = mode
        self._notifySubtree(widget, "material")

    def setWidgetSemanticColor(self, widget: QWidget, token: SemanticColor, light=None, dark=None):
        if not isinstance(token, SemanticColor):
            raise TypeError(f"Expected SemanticColor, got {type(token).__name__}")
        if light is None and dark is None:
            ov = self._localOverrides.get(widget)
            if ov is None or token not in ov.colors:
                return
            del ov.colors[token]
            self._pruneOverrideIfEmpty(widget)
        else:
            ov = self._ensureOverride(widget)
            light_c = _toQColor(light) if light is not None else None
            dark_c = _toQColor(dark) if dark is not None else None
            ov.colors[token] = (light_c, dark_c)
        self._notifySubtree(widget, "colors")

    def setWidgetMetric(self, widget: QWidget, name: str, value: Optional[int]):
        if value is None:
            ov = self._localOverrides.get(widget)
            if ov is None or name not in ov.metrics:
                return
            del ov.metrics[name]
            self._pruneOverrideIfEmpty(widget)
        else:
            ov = self._ensureOverride(widget)
            val = int(value)
            if ov.metrics.get(name) == val:
                return
            ov.metrics[name] = val
        self._notifySubtree(widget, "metrics")

    def setWidgetMotionDuration(self, widget: QWidget, token: MotionToken, durationMs: Optional[int]):
        if not isinstance(token, MotionToken):
            raise TypeError(f"Expected MotionToken, got {type(token).__name__}")
        if durationMs is None:
            ov = self._localOverrides.get(widget)
            if ov is None or token not in ov.durations:
                return
            del ov.durations[token]
            self._pruneOverrideIfEmpty(widget)
        else:
            ov = self._ensureOverride(widget)
            val = max(0, int(durationMs))
            if ov.durations.get(token) == val:
                return
            ov.durations[token] = val
        self._notifySubtree(widget, "motion")

    def setWidgetAccentColor(self, widget: QWidget, color):
        """Attach a local preview accent color override without altering global qconfig."""
        if color is None:
            ov = self._localOverrides.get(widget)
            if ov is None or ov.accentColor is None:
                return
            ov.accentColor = None
            self._pruneOverrideIfEmpty(widget)
        else:
            c = _toQColor(color)
            ov = self._ensureOverride(widget)
            if ov.accentColor == c:
                return
            ov.accentColor = c
        self._notifySubtree(widget, "colors")

    def setWidgetFontFamilies(self, widget: QWidget, families):
        """Attach a local preview font family stack without altering global qconfig."""
        if families is None:
            ov = self._localOverrides.get(widget)
            if ov is None or ov.fontFamilies is None:
                return
            ov.fontFamilies = None
            self._pruneOverrideIfEmpty(widget)
        else:
            fams = [str(f).strip() for f in families if str(f).strip()]
            ov = self._ensureOverride(widget)
            if ov.fontFamilies == fams:
                return
            ov.fontFamilies = fams
        self._notifySubtree(widget, "fonts")

    def maskWidgetSemanticColor(self, widget: QWidget, token: SemanticColor, slot: str, masked: bool = True):
        """Mask a global semantic color slot inside widget's subtree so default is simulated locally."""
        if slot not in ("light", "dark"):
            raise ValueError(f"Invalid theme slot: {slot!r}")
        idx = 1 if slot == "dark" else 0
        if not masked:
            ov = self._localOverrides.get(widget)
            if ov is None or token not in ov.maskedColors:
                return
            cur = list(ov.maskedColors[token])
            cur[idx] = False
            if not any(cur):
                del ov.maskedColors[token]
            else:
                ov.maskedColors[token] = (cur[0], cur[1])
            self._pruneOverrideIfEmpty(widget)
        else:
            ov = self._ensureOverride(widget)
            cur = list(ov.maskedColors.get(token, (False, False)))
            if cur[idx]:
                return
            cur[idx] = True
            ov.maskedColors[token] = (cur[0], cur[1])
        self._notifySubtree(widget, "colors")

    def maskWidgetMetric(self, widget: QWidget, name: str, masked: bool = True):
        """Mask a global metric override inside widget's subtree so density default is simulated locally."""
        if not masked:
            ov = self._localOverrides.get(widget)
            if ov is None or name not in ov.maskedMetrics:
                return
            ov.maskedMetrics.discard(name)
            self._pruneOverrideIfEmpty(widget)
        else:
            ov = self._ensureOverride(widget)
            if name in ov.maskedMetrics:
                return
            ov.maskedMetrics.add(name)
        self._notifySubtree(widget, "metrics")

    def maskWidgetMotionDuration(self, widget: QWidget, token: MotionToken, masked: bool = True):
        """Mask a global motion override inside widget's subtree so default is simulated locally."""
        if not masked:
            ov = self._localOverrides.get(widget)
            if ov is None or token not in ov.maskedDurations:
                return
            ov.maskedDurations.discard(token)
            self._pruneOverrideIfEmpty(widget)
        else:
            ov = self._ensureOverride(widget)
            if token in ov.maskedDurations:
                return
            ov.maskedDurations.add(token)
        self._notifySubtree(widget, "motion")

    def clearWidgetOverrides(self, widget: QWidget):
        """Clear all local overrides on widget and notify its subtree to re-follow."""
        if widget in self._localOverrides:
            del self._localOverrides[widget]
            self._notifySubtree(widget, "reset")

    # ------------------------------------------------------------------
    # Resolution helpers
    # ------------------------------------------------------------------
    def resolveDensity(self, widget: Optional[QWidget] = None) -> DensityMode:
        if self._localOverrides and widget is not None:
            for cur in _ancestorChain(widget):
                ov = self._localOverrides.get(cur)
                if ov is not None and ov.density is not None:
                    return ov.density
        return self._density

    def resolveReducedMotion(self, widget: Optional[QWidget] = None) -> bool:
        if self._localOverrides and widget is not None:
            for cur in _ancestorChain(widget):
                ov = self._localOverrides.get(cur)
                if ov is not None and ov.reducedMotion is not None:
                    return ov.reducedMotion
        return self._reducedMotion

    def localMaterialMode(self, widget: Optional[QWidget]) -> Optional[MaterialMode]:
        """Return the local subtree override material mode for widget/ancestors, or None."""
        if self._localOverrides and widget is not None:
            for cur in _ancestorChain(widget):
                ov = self._localOverrides.get(cur)
                if ov is not None and ov.materialMode is not None:
                    return ov.materialMode
        return None

    def resolveMaterialMode(self, widget: Optional[QWidget] = None) -> MaterialMode:
        local = self.localMaterialMode(widget)
        if local is not None:
            return local
        return self._materialMode

    def resolveAccentColor(self, widget: Optional[QWidget] = None) -> QColor:
        if self._localOverrides and widget is not None:
            for cur in _ancestorChain(widget):
                ov = self._localOverrides.get(cur)
                if ov is not None and ov.accentColor is not None:
                    return QColor(ov.accentColor)
        return QColor(qconfig.get(qconfig._cfg.themeColor))

    def resolveFontFamilies(self, widget: Optional[QWidget] = None) -> list:
        if self._localOverrides and widget is not None:
            for cur in _ancestorChain(widget):
                ov = self._localOverrides.get(cur)
                if ov is not None and ov.fontFamilies:
                    return list(ov.fontFamilies)
        return list(qconfig.get(qconfig.fontFamilies))

    def resolveColor(self, token: SemanticColor, theme=Theme.AUTO, widget: Optional[QWidget] = None) -> QColor:
        dark = isDarkThemeMode(theme)
        idx = 1 if dark else 0
        masked = False
        if self._localOverrides and widget is not None:
            for cur in _ancestorChain(widget):
                ov = self._localOverrides.get(cur)
                if ov is not None:
                    if token in ov.colors:
                        candidate = ov.colors[token][idx]
                        if candidate is not None:
                            return QColor(candidate)
                    if token in ov.maskedColors and ov.maskedColors[token][idx]:
                        masked = True
        if not masked and token in self._colorOverrides:
            candidate = self._colorOverrides[token][idx]
            if candidate is not None:
                return QColor(candidate)
        hc = self.resolveMaterialMode(widget) == MaterialMode.HIGH_CONTRAST
        accent_base = self.resolveAccentColor(widget)
        return _defaultSemanticColor(token, Theme.DARK if dark else Theme.LIGHT, highContrast=hc, accentBase=accent_base)

    def colorSource(self, token: SemanticColor, theme=Theme.AUTO, widget: Optional[QWidget] = None) -> str:
        """Return resolution source: 'widget', 'ancestor', 'global', or 'default'."""
        dark = isDarkThemeMode(theme)
        idx = 1 if dark else 0
        masked = False
        if self._localOverrides and widget is not None:
            for i, cur in enumerate(_ancestorChain(widget)):
                ov = self._localOverrides.get(cur)
                if ov is not None:
                    if token in ov.colors and ov.colors[token][idx] is not None:
                        return "widget" if i == 0 else "ancestor"
                    if token in ov.maskedColors and ov.maskedColors[token][idx]:
                        masked = True
        if not masked and token in self._colorOverrides and self._colorOverrides[token][idx] is not None:
            return "global"
        return "default"

    def metricSource(self, name: str, widget: Optional[QWidget] = None) -> str:
        masked = False
        if self._localOverrides and widget is not None:
            for i, cur in enumerate(_ancestorChain(widget)):
                ov = self._localOverrides.get(cur)
                if ov is not None:
                    if name in ov.metrics:
                        return "widget" if i == 0 else "ancestor"
                    if name in ov.maskedMetrics:
                        masked = True
        if not masked and name in self._metricOverrides:
            return "global"
        return "default"

    def motionSource(self, token: MotionToken, widget: Optional[QWidget] = None) -> str:
        masked = False
        if self._localOverrides and widget is not None:
            for i, cur in enumerate(_ancestorChain(widget)):
                ov = self._localOverrides.get(cur)
                if ov is not None:
                    if token in ov.durations:
                        return "widget" if i == 0 else "ancestor"
                    if token in ov.maskedDurations:
                        masked = True
        if not masked and token in self._durationOverrides:
            return "global"
        return "default"

    def resolveMetric(self, name: str, widget: Optional[QWidget] = None, default=None):
        masked = False
        if self._localOverrides and widget is not None:
            for cur in _ancestorChain(widget):
                ov = self._localOverrides.get(cur)
                if ov is not None:
                    if name in ov.metrics:
                        return ov.metrics[name]
                    if name in ov.maskedMetrics:
                        masked = True
        if not masked and name in self._metricOverrides:
            return self._metricOverrides[name]
        mode = self.resolveDensity(widget)
        return DENSITY_METRICS[mode].get(name, default)

    def resolveMetrics(self, mode: Optional[DensityMode] = None, widget: Optional[QWidget] = None) -> Dict[str, int]:
        eff_mode = mode if mode is not None else self.resolveDensity(widget)
        merged = dict(DENSITY_METRICS[eff_mode])
        masked = set()
        if self._localOverrides and widget is not None:
            for cur in _ancestorChain(widget):
                ov = self._localOverrides.get(cur)
                if ov is not None and ov.maskedMetrics:
                    masked.update(ov.maskedMetrics)
        for k, v in self._metricOverrides.items():
            if k not in masked:
                merged[k] = v
        if self._localOverrides and widget is not None:
            for cur in reversed(list(_ancestorChain(widget))):
                ov = self._localOverrides.get(cur)
                if ov is not None and ov.metrics:
                    merged.update(ov.metrics)
        return merged

    def resolveDuration(self, token: MotionToken, widget: Optional[QWidget] = None) -> int:
        if self.resolveReducedMotion(widget):
            return 0
        masked = False
        if self._localOverrides and widget is not None:
            for cur in _ancestorChain(widget):
                ov = self._localOverrides.get(cur)
                if ov is not None:
                    if token in ov.durations:
                        return ov.durations[token]
                    if token in ov.maskedDurations:
                        masked = True
        if not masked and token in self._durationOverrides:
            return self._durationOverrides[token]
        return MOTION_DURATIONS[token]

    # ------------------------------------------------------------------
    # Subscriptions & lifecycle safety
    # ------------------------------------------------------------------
    def subscribe(self, widget: QWidget, callback: Callable[[], None]):
        """Subscribe widget to global and ancestor design-token changes."""
        if not _isQtObjectValid(widget):
            return
        cb_ref = weakref.WeakMethod(callback) if inspect.ismethod(callback) else callback
        callbacks = self._subscribers.get(widget)
        if callbacks is None:
            callbacks = []
            self._subscribers[widget] = callbacks
            self._watchDestroyed(widget)
        for existing in callbacks:
            if _resolveWidgetRef(existing) == callback:
                return
        callbacks.append(cb_ref)

    def unsubscribe(self, widget: QWidget, callback: Optional[Callable[[], None]] = None):
        if widget not in self._subscribers:
            return
        if callback is None:
            self._subscribers.pop(widget, None)
            return
        callbacks = [c for c in self._subscribers[widget] if _resolveWidgetRef(c) not in (None, callback)]
        if callbacks:
            self._subscribers[widget] = callbacks
        else:
            self._subscribers.pop(widget, None)

    def _watchDestroyed(self, widget: QWidget):
        if widget in self._destroyedConnected:
            return
        self._destroyedConnected.add(widget)
        wref = weakref.ref(widget)
        mref = weakref.ref(self)

        def _cleanup():
            mgr = mref()
            if mgr is None:
                return
            w = wref()
            if w is None:
                return
            mgr._subscribers.pop(w, None)
            mgr._localOverrides.pop(w, None)

        try:
            widget.destroyed[()].connect(_cleanup)
        except (RuntimeError, TypeError, AttributeError):
            pass

    def _onGlobalThemeChanged(self, _theme):
        self._ensureCfgSignalsConnected()
        self._notifyAll("theme")

    def _onGlobalThemeColorChanged(self, _color):
        self._ensureCfgSignalsConnected()
        self._notifyAll("themeColor")

    def _notifyAll(self, reason: str = "tokens"):
        if self._batchDepth > 0:
            self._pendingGlobalNotify = True
            self._pendingReasons.add(reason)
            return
        self._emitCacheInvalidation(frozenset((reason,)), scope=None)
        self.tokensChanged.emit()
        self._dispatch(scope=None)

    def _notifySubtree(self, scope: QWidget, reason: str = "tokens"):
        if self._batchDepth > 0:
            self._pendingReasons.add(reason)
            if not self._pendingGlobalNotify and _isQtObjectValid(scope):
                self._pendingScopes.append(weakref.ref(scope))
            return
        self._emitCacheInvalidation(frozenset((reason,)), scope=scope)
        self._dispatch(scope=scope)

    def _dispatch(self, scope: Optional[QWidget]):
        dead_widgets = []
        items = list(self._subscribers.items())
        for widget, callbacks in items:
            if not _isQtObjectValid(widget):
                dead_widgets.append(widget)
                continue
            if scope is not None and not _isSameOrDescendant(scope, widget):
                continue
            alive = []
            for cb_ref in list(callbacks):
                cb = _resolveWidgetRef(cb_ref)
                if cb is None:
                    continue
                try:
                    cb()
                    alive.append(cb_ref)
                except RuntimeError:
                    continue
            if alive:
                self._subscribers[widget] = alive
            else:
                dead_widgets.append(widget)
        for widget in dead_widgets:
            self._subscribers.pop(widget, None)


designTokens = DesignTokensManager()


# Convenience functional API
def density() -> DensityMode:
    return designTokens.density()


def setDensity(mode: DensityMode) -> None:
    designTokens.setDensity(mode)


def isReducedMotion() -> bool:
    return designTokens.isReducedMotion()


def setReducedMotion(enabled: bool) -> None:
    designTokens.setReducedMotion(enabled)


def materialMode() -> MaterialMode:
    return designTokens.materialMode()


def setMaterialMode(mode: MaterialMode):
    designTokens.setMaterialMode(mode)


def setWidgetMaterialMode(widget: QWidget, mode: Optional[MaterialMode]):
    designTokens.setWidgetMaterialMode(widget, mode)


def widgetMaterialMode(widget: Optional[QWidget] = None) -> MaterialMode:
    return designTokens.resolveMaterialMode(widget)


def batchTokenUpdates():
    return designTokens.batchUpdate()


def setSemanticColorOverride(
    token: SemanticColor,
    light: Optional[Union[QColor, Qt.GlobalColor, str, tuple, list]] = None,
    dark: Optional[Union[QColor, Qt.GlobalColor, str, tuple, list]] = None,
) -> None:
    designTokens.setSemanticColorOverride(token, light, dark)


def clearSemanticColorOverride(token: Optional[SemanticColor] = None) -> None:
    designTokens.clearSemanticColorOverride(token)


def clearSemanticColorSlot(token: SemanticColor, slot: str):
    designTokens.clearSemanticColorSlot(token, slot)


def setWidgetAccentColor(widget: QWidget, color):
    designTokens.setWidgetAccentColor(widget, color)


def setWidgetFontFamilies(widget: QWidget, families):
    designTokens.setWidgetFontFamilies(widget, families)


def setMetricOverride(name: str, value: int) -> None:
    designTokens.setMetricOverride(name, value)


def clearMetricOverride(name: Optional[str] = None) -> None:
    designTokens.clearMetricOverride(name)


def setMotionDurationOverride(token: MotionToken, durationMs: int) -> None:
    designTokens.setMotionDurationOverride(token, durationMs)


def clearMotionDurationOverride(token: Optional[MotionToken] = None) -> None:
    designTokens.clearMotionDurationOverride(token)


def resetDesignTokens() -> None:
    designTokens.reset()


def setWidgetDensity(widget: QWidget, mode: Optional[DensityMode]) -> None:
    designTokens.setWidgetDensity(widget, mode)


def setWidgetReducedMotion(widget: QWidget, enabled: Optional[bool]) -> None:
    designTokens.setWidgetReducedMotion(widget, enabled)


def setWidgetSemanticColor(
    widget: QWidget,
    token: SemanticColor,
    light: Optional[Union[QColor, Qt.GlobalColor, str, tuple, list]] = None,
    dark: Optional[Union[QColor, Qt.GlobalColor, str, tuple, list]] = None,
) -> None:
    designTokens.setWidgetSemanticColor(widget, token, light, dark)


def setWidgetMetric(widget: QWidget, name: str, value: Optional[int]) -> None:
    designTokens.setWidgetMetric(widget, name, value)


def setWidgetMotionDuration(widget: QWidget, token: MotionToken, durationMs: Optional[int]) -> None:
    designTokens.setWidgetMotionDuration(widget, token, durationMs)


def clearWidgetDesignOverrides(widget: QWidget) -> None:
    designTokens.clearWidgetOverrides(widget)


def widgetDensity(widget: Optional[QWidget] = None) -> DensityMode:
    return designTokens.resolveDensity(widget)


def widgetReducedMotion(widget: Optional[QWidget] = None) -> bool:
    return designTokens.resolveReducedMotion(widget)


def semanticColor(token: SemanticColor, theme: Theme = Theme.AUTO, widget: Optional[QWidget] = None) -> QColor:
    return designTokens.resolveColor(token, theme, widget)


def designMetrics(mode: Optional[DensityMode] = None, widget: Optional[QWidget] = None) -> Dict[str, int]:
    return designTokens.resolveMetrics(mode, widget)


def designMetric(name: str, widget: Optional[QWidget] = None, default: Any = None) -> Any:
    return designTokens.resolveMetric(name, widget, default)


def motionDuration(token: MotionToken, widget: Optional[QWidget] = None) -> int:
    return designTokens.resolveDuration(token, widget)
