from typing import TYPE_CHECKING as _TYPE_CHECKING

from .. import _lazy_exports as _lazy

if _TYPE_CHECKING:
    # isort: off
    from .auto_wrap import TextWrap as TextWrap
    from .color import FluentSystemColor as FluentSystemColor, FluentThemeColor as FluentThemeColor
    from .config import *
    from .design_tokens import (
        DENSITY_METRICS as DENSITY_METRICS, MOTION_DURATIONS as MOTION_DURATIONS,
        DensityMode as DensityMode, DesignTokensManager as DesignTokensManager, MotionToken as MotionToken,
        SemanticColor as SemanticColor, clearMetricOverride as clearMetricOverride,
        clearMotionDurationOverride as clearMotionDurationOverride,
        clearSemanticColorOverride as clearSemanticColorOverride,
        clearWidgetDesignOverrides as clearWidgetDesignOverrides, colorToQss as colorToQss,
        density as density, designMetric as designMetric, designMetrics as designMetrics,
        designTokens as designTokens, isReducedMotion as isReducedMotion, motionDuration as motionDuration,
        resetDesignTokens as resetDesignTokens, semanticColor as semanticColor, setDensity as setDensity,
        setMetricOverride as setMetricOverride, setMotionDurationOverride as setMotionDurationOverride,
        setReducedMotion as setReducedMotion, setSemanticColorOverride as setSemanticColorOverride,
        setWidgetDensity as setWidgetDensity, setWidgetMetric as setWidgetMetric,
        setWidgetMotionDuration as setWidgetMotionDuration,
        setWidgetReducedMotion as setWidgetReducedMotion, setWidgetSemanticColor as setWidgetSemanticColor,
        widgetDensity as widgetDensity, widgetReducedMotion as widgetReducedMotion,
    )
    from .font import (
        fontFamilies as fontFamilies, fontStyleSheet as fontStyleSheet, getFont as getFont,
        setFont as setFont, setFontFamilies as setFontFamilies,
    )
    from .icon import (
        Action as Action, AntDesignIcon as AntDesignIcon, DrawIcon as DrawIcon,
        FluentFontIconBase as FluentFontIconBase, FluentIcon as FluentIcon,
        FluentIconBase as FluentIconBase, Icon as Icon, drawIcon as drawIcon, drawSvgIcon as drawSvgIcon,
        getIconColor as getIconColor, writeSvg as writeSvg,
    )
    from .router import Router as Router, qrouter as qrouter
    from .smooth_scroll import SmoothMode as SmoothMode, SmoothScroll as SmoothScroll
    from .style_sheet import (
        CustomStyleSheet as CustomStyleSheet, FluentStyleSheet as FluentStyleSheet,
        StyleSheetBase as StyleSheetBase, StyleSheetCompose as StyleSheetCompose,
        StyleSheetFile as StyleSheetFile, ThemeColor as ThemeColor, applyThemeColor as applyThemeColor,
        getStyleSheet as getStyleSheet, renderQss as renderQss, setCustomStyleSheet as setCustomStyleSheet,
        setStyleSheet as setStyleSheet, setTheme as setTheme, setThemeColor as setThemeColor,
        themeColor as themeColor, toggleTheme as toggleTheme,
    )
    from .theme_a11y import (
        applyNativeWindowFrameTheme as applyNativeWindowFrameTheme,
        installNativeWindowFrameSync as installNativeWindowFrameSync,
        syncNativeWindowFrames as syncNativeWindowFrames,
    )
    from .theme_listener import SystemThemeListener as SystemThemeListener
    from .translator import FluentTranslator as FluentTranslator
    # isort: on

_EXPORTS = {
    ".config": (
        "ALERT",
        "BoolValidator",
        "ColorConfigItem",
        "ColorSerializer",
        "ColorValidator",
        "ConfigItem",
        "ConfigSerializer",
        "ConfigValidator",
        "Enum",
        "EnumSerializer",
        "FolderListValidator",
        "FolderValidator",
        "List",
        "OptionsConfigItem",
        "OptionsValidator",
        "Path",
        "QColor",
        "QConfig",
        "QObject",
        "QT_VERSION",
        "RangeConfigItem",
        "RangeValidator",
        "Signal",
        "Theme",
        "WindowEffect",
        "darkdetect",
        "deepcopy",
        "exceptionHandler",
        "isDarkTheme",
        "isDarkThemeMode",
        "json",
        "qVersion",
        "qconfig",
        "theme",
    ),
    ".font": ("setFont", "getFont", "setFontFamilies", "fontFamilies", "fontStyleSheet"),
    ".auto_wrap": ("TextWrap",),
    ".icon": (
        "Action", "Icon", "getIconColor", "drawSvgIcon", "FluentIcon",
        "drawIcon", "FluentIconBase", "writeSvg", "FluentFontIconBase",
        "AntDesignIcon", "DrawIcon",
    ),
    ".style_sheet": (
        "setStyleSheet", "getStyleSheet", "setTheme", "ThemeColor", "themeColor",
        "setThemeColor", "applyThemeColor", "FluentStyleSheet", "StyleSheetBase",
        "StyleSheetFile", "StyleSheetCompose", "CustomStyleSheet", "toggleTheme",
        "setCustomStyleSheet", "renderQss",
    ),
    ".smooth_scroll": ("SmoothScroll", "SmoothMode"),
    ".translator": ("FluentTranslator",),
    ".router": ("qrouter", "Router"),
    ".color": ("FluentThemeColor", "FluentSystemColor"),
    ".theme_listener": ("SystemThemeListener",),
    ".design_tokens": (
        "DensityMode",
        "MotionToken",
        "SemanticColor",
        "MOTION_DURATIONS",
        "DENSITY_METRICS",
        "DesignTokensManager",
        "designTokens",
        "colorToQss",
        "density",
        "setDensity",
        "isReducedMotion",
        "setReducedMotion",
        "setSemanticColorOverride",
        "clearSemanticColorOverride",
        "setMetricOverride",
        "clearMetricOverride",
        "setMotionDurationOverride",
        "clearMotionDurationOverride",
        "resetDesignTokens",
        "setWidgetDensity",
        "setWidgetReducedMotion",
        "setWidgetSemanticColor",
        "setWidgetMetric",
        "setWidgetMotionDuration",
        "clearWidgetDesignOverrides",
        "widgetDensity",
        "widgetReducedMotion",
        "semanticColor",
        "designMetrics",
        "designMetric",
        "motionDuration",
    ),
    # theme_a11y submodule object itself is intentionally kept out of wildcard exports.
    ".theme_a11y": (
        "applyNativeWindowFrameTheme",
        "installNativeWindowFrameSync",
        "syncNativeWindowFrames",
    ),
}

_MODULE_EXPORTS = (
    "animation",
    "auto_wrap",
    "color",
    "config",
    "deprecation",
    "design_tokens",
    "exception_handler",
    "font",
    "icon",
    "material_policy",
    "material_surface",
    "overload",
    "router",
    "screen",
    "smooth_scroll",
    "style_sheet",
    "theme_listener",
    "theme_qss_adapter",
    "translator",
)
_LAZY_EXPORTS = _lazy.build_lazy_map(_EXPORTS, modules=_MODULE_EXPORTS)
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
