# coding:utf-8
from collections import OrderedDict
from contextlib import contextmanager
from enum import Enum
from pathlib import Path
from string import Template
import sys
from typing import Dict, List, Optional, Tuple, Union
import weakref

from PySide6.QtCore import QFile, QObject, QEvent, QDynamicPropertyChangeEvent, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget, QApplication, QStyleFactory

from .config import qconfig, Theme, isDarkTheme, QT_VERSION


# Keep native Windows title bars in sync with the active qfluentwidgets theme.
_native_frame_sync_installed = False


def _ensure_native_window_frame_sync():
    global _native_frame_sync_installed
    if _native_frame_sync_installed:
        return
    if QApplication.instance() is None:
        return
    _native_frame_sync_installed = True
    try:
        from .theme_a11y import install_native_frame_theme_sync
        install_native_frame_theme_sync()
    except Exception:
        pass


def _sync_native_window_frame_theme(*_args):
    try:
        from .theme_a11y import sync_native_window_frames
        sync_native_window_frames()
    except Exception:
        pass


try:
    qconfig.themeChanged.connect(_sync_native_window_frame_theme)
except Exception:
    pass


# ----------------------------------------------------------------------
# Toggleable, bounded QSS caches (M11.3)
# ----------------------------------------------------------------------
_qss_cache_enabled: bool = True
_qss_dev_mode: bool = False
_qss_resource_version: int = 0
_local_tokens_version: int = 0
_tokens_signal_connected_id: Optional[int] = None
_raw_qss_max_entries: int = 128
_rendered_qss_max_entries: int = 256
_raw_qss_cache: "OrderedDict[Tuple, str]" = OrderedDict()
_rendered_qss_cache: "OrderedDict[Tuple, str]" = OrderedDict()
_qss_cache_stats: Dict[str, int] = {
    "raw_hits": 0,
    "raw_misses": 0,
    "rendered_hits": 0,
    "rendered_misses": 0,
    "bypasses": 0,
}
_qss_refresh_stats: Dict[str, int] = {
    "reads": 0,
    "renders": 0,
    "applies": 0,
    "skipped_same": 0,
    "deferred_dirty": 0,
    "flushed_dirty": 0,
}
_batch_depth: int = 0
_batch_pending_refresh: bool = False
_batch_lazy: bool = False


def _lru_get(cache: OrderedDict, key):
    value = cache.get(key)
    if value is not None:
        cache.move_to_end(key)
        return True, value
    return False, None


def _lru_set(cache: OrderedDict, key, value, max_entries: int):
    if max_entries <= 0:
        return
    cache[key] = value
    cache.move_to_end(key)
    while len(cache) > max_entries:
        cache.popitem(last=False)


def _is_qrc_path(path: str) -> bool:
    return bool(path) and (path.startswith(":/") or path.startswith("qrc:/"))


def _bump_local_tokens_version(*_args):
    global _local_tokens_version
    _local_tokens_version += 1


def _tokens_cache_tag() -> Tuple:
    """Read density and token override version without creating circular imports.

    Uses ``designTokens.version()`` when available (M13+), and otherwise falls back
    to subscribing once to ``designTokens.tokensChanged`` to bump a local counter.
    """
    global _tokens_signal_connected_id
    mod_name = f"{__package__}.design_tokens" if __package__ else ""
    dt_mod = sys.modules.get(mod_name) if mod_name else None
    if dt_mod is None:
        return ("standard", _local_tokens_version)
    mgr = getattr(dt_mod, "designTokens", None)
    if mgr is None:
        return ("standard", _local_tokens_version)
    try:
        mode = mgr.density().value
    except Exception:
        mode = "standard"
    ver_fn = getattr(mgr, "version", None)
    if callable(ver_fn):
        try:
            ver = int(ver_fn())
        except Exception:
            ver = _local_tokens_version
    else:
        mgr_id = id(mgr)
        if _tokens_signal_connected_id != mgr_id:
            sig = getattr(mgr, "tokensChanged", None)
            if sig is not None and hasattr(sig, "connect"):
                try:
                    sig.connect(_bump_local_tokens_version)
                    _tokens_signal_connected_id = mgr_id
                    _bump_local_tokens_version()
                except Exception:
                    pass
        ver = _local_tokens_version
    return (mode, ver)


def _resolved_theme(theme=Theme.AUTO) -> Theme:
    return qconfig.theme if theme == Theme.AUTO else theme


def _rendered_cache_key(source_key, theme=Theme.AUTO) -> Tuple:
    eff_theme = _resolved_theme(theme)
    accent = qconfig.get(qconfig._cfg.themeColor).name(QColor.HexArgb)
    fonts = tuple(qconfig.get(qconfig.fontFamilies))
    density_val, tokens_ver = _tokens_cache_tag()
    return (
        source_key,
        _qss_resource_version,
        eff_theme.value,
        accent,
        fonts,
        density_val,
        tokens_ver,
    )


def isStyleSheetCacheEnabled() -> bool:
    return _qss_cache_enabled


def setStyleSheetCacheEnabled(enabled: bool, *, clear_on_disable: bool = True):
    global _qss_cache_enabled
    _qss_cache_enabled = bool(enabled)
    if not _qss_cache_enabled and clear_on_disable:
        _raw_qss_cache.clear()
        _rendered_qss_cache.clear()


def clearStyleSheetCache(*, bump_version: bool = True):
    """Clear raw and rendered QSS caches (e.g. after resource re-registration or reload)."""
    global _qss_resource_version
    _raw_qss_cache.clear()
    _rendered_qss_cache.clear()
    if bump_version:
        _qss_resource_version += 1


def invalidateStyleSheetCache():
    """Alias for clearStyleSheetCache()."""
    clearStyleSheetCache(bump_version=True)


def configureStyleSheetCache(
    *,
    max_raw_entries: Optional[int] = None,
    max_rendered_entries: Optional[int] = None,
):
    global _raw_qss_max_entries, _rendered_qss_max_entries
    if max_raw_entries is not None:
        _raw_qss_max_entries = max(0, int(max_raw_entries))
        while len(_raw_qss_cache) > _raw_qss_max_entries:
            _raw_qss_cache.popitem(last=False)
    if max_rendered_entries is not None:
        _rendered_qss_max_entries = max(0, int(max_rendered_entries))
        while len(_rendered_qss_cache) > _rendered_qss_max_entries:
            _rendered_qss_cache.popitem(last=False)


def styleSheetCacheStats() -> Dict[str, Union[int, bool]]:
    return {
        "enabled": _qss_cache_enabled,
        "dev_mode": _qss_dev_mode,
        "resource_version": _qss_resource_version,
        "raw_size": len(_raw_qss_cache),
        "raw_max_entries": _raw_qss_max_entries,
        "rendered_size": len(_rendered_qss_cache),
        "rendered_max_entries": _rendered_qss_max_entries,
        **_qss_cache_stats,
    }


def resetStyleSheetCacheStats():
    for k in _qss_cache_stats:
        _qss_cache_stats[k] = 0


def styleSheetRefreshStats() -> Dict[str, int]:
    return dict(_qss_refresh_stats)


def resetStyleSheetRefreshStats():
    for k in _qss_refresh_stats:
        _qss_refresh_stats[k] = 0


def setStyleSheetDevMode(enabled: bool):
    """Toggle dev mode; when enabled, QSS caches are invalidated and FluentStyleSheet prefers disk reads."""
    global _qss_dev_mode
    new_val = bool(enabled)
    if new_val != _qss_dev_mode:
        _qss_dev_mode = new_val
        clearStyleSheetCache(bump_version=True)


def isStyleSheetDevMode() -> bool:
    return _qss_dev_mode


def checkCompiledQssDrift(theme: Theme = Theme.AUTO) -> List[Dict[str, str]]:
    """Read-only report comparing compiled QRC QSS files with source _rc/qss files."""
    themes = [Theme.LIGHT, Theme.DARK] if theme == Theme.AUTO else [theme]
    rc_qss_root = Path(__file__).resolve().parent.parent / "_rc" / "qss"
    drift: List[Dict[str, str]] = []
    for t in themes:
        t_name = t.value.lower()
        for sheet in FluentStyleSheet:
            qrc_path = sheet.path(t)
            fs_path = rc_qss_root / t_name / f"{sheet.value}.qss"
            qrc_exists = QFile(qrc_path).exists()
            fs_exists = fs_path.exists()
            if not qrc_exists and not fs_exists:
                continue
            if qrc_exists != fs_exists:
                drift.append({
                    "sheet": sheet.value,
                    "theme": t_name,
                    "status": "missing_qrc" if not qrc_exists else "missing_source",
                    "qrc_path": qrc_path,
                    "source_path": str(fs_path),
                })
                continue
            qrc_text = _read_qss_file_uncached(qrc_path).replace("\r\n", "\n")
            fs_text = fs_path.read_text(encoding="utf-8").replace("\r\n", "\n")
            if qrc_text != fs_text:
                drift.append({
                    "sheet": sheet.value,
                    "theme": t_name,
                    "status": "modified",
                    "qrc_path": qrc_path,
                    "source_path": str(fs_path),
                })
    return drift


@contextmanager
def batchStyleSheetUpdates(lazy: bool = False):
    """Coalesce multiple theme/style changes inside the block into a single updateStyleSheet pass."""
    global _batch_depth, _batch_pending_refresh, _batch_lazy
    _batch_depth += 1
    if lazy:
        _batch_lazy = True
    try:
        yield
    finally:
        _batch_depth -= 1
        if _batch_depth == 0 and _batch_pending_refresh:
            run_lazy = _batch_lazy
            _batch_pending_refresh = False
            _batch_lazy = False
            updateStyleSheet(lazy=run_lazy)
        elif _batch_depth == 0:
            _batch_lazy = False


class StyleSheetManager(QObject):
    """ Style sheet manager """

    def __init__(self):
        self.widgets = weakref.WeakKeyDictionary()

    def register(self, source, widget: QWidget, reset=True):
        """ register widget to manager

        Parameters
        ----------
        source: str | StyleSheetBase
            qss source, it could be:
            * `str`: qss file path
            * `StyleSheetBase`: style sheet instance

        widget: QWidget
            the widget to set style sheet

        reset: bool
            whether to reset the qss source
        """
        if isinstance(source, str):
            source = StyleSheetFile(source)

        if widget not in self.widgets:
            wref = weakref.ref(widget)

            # Even an optional positional argument makes PySide wrap the
            # QObject during destruction. Only use the original weak reference.
            def _on_widget_destroyed():
                w = wref()
                if w is not None:
                    self.deregister(w)

            widget.destroyed[()].connect(_on_widget_destroyed)
            widget.installEventFilter(CustomStyleSheetWatcher(widget))
            widget.installEventFilter(DirtyStyleSheetWatcher(widget))
            self.widgets[widget] = StyleSheetCompose([source, CustomStyleSheet(widget)])

        if not reset:
            self.source(widget).add(source)
        else:
            self.widgets[widget] = StyleSheetCompose([source, CustomStyleSheet(widget)])

    def deregister(self, widget: QWidget):
        """ deregister widget from manager """
        if widget not in self.widgets:
            return

        self.widgets.pop(widget)

    def items(self):
        return self.widgets.items()

    def source(self, widget: QWidget):
        """ get the qss source of widget """
        return self.widgets.get(widget, StyleSheetCompose([]))


styleSheetManager = StyleSheetManager()


class QssTemplate(Template):
    """ style sheet template """

    delimiter = '--'


def applyThemeColor(qss: str) -> str:
    """ apply theme color to style sheet

    Parameters
    ----------
    qss: str
        the style sheet string to apply theme color, the substituted variable
        should be equal to the value of `ThemeColor` and starts width `--`, i.e `--ThemeColorPrimary`
    """
    template = QssTemplate(qss)
    mappings = {c.value: c.name() for c in ThemeColor._member_map_.values()}
    return template.safe_substitute(mappings)


def renderQss(qss: str) -> str:
    """ render font and theme color to style sheet

    Parameters
    ----------
    qss: str
        the style sheet string to apply theme color, the substituted variable
        should be equal to the value of `ThemeColor` and starts width `--`, i.e `--ThemeColorPrimary`
    """
    _qss_refresh_stats["renders"] += 1
    template = QssTemplate(qss)
    mappings = {c.value: c.name() for c in ThemeColor._member_map_.values()}
    mappings["FontFamilies"] = ",".join([f"'{i}'" for i in qconfig.get(qconfig.fontFamilies)])
    return template.safe_substitute(mappings)


class StyleSheetBase:
    """ Style sheet base class """

    def path(self, theme=Theme.AUTO):
        """ get the path of style sheet """
        raise NotImplementedError

    def content(self, theme=Theme.AUTO):
        """ get the content of style sheet """
        return getStyleSheetFromFile(self.path(theme))

    def apply(self, widget: QWidget, theme=Theme.AUTO):
        """ apply style sheet to widget """
        setStyleSheet(widget, self, theme)


class FluentStyleSheet(StyleSheetBase, Enum):
    """ Fluent style sheet """

    MENU = "menu"
    MENU_BAR = "menu_bar"
    LABEL = "label"
    PIVOT = "pivot"
    BUTTON = "button"
    DIALOG = "dialog"
    SLIDER = "slider"
    SPLITTER = "splitter"
    INFO_BAR = "info_bar"
    SPIN_BOX = "spin_box"
    TAB_VIEW = "tab_view"
    TOOL_TIP = "tool_tip"
    TOOL_PANEL = "tool_panel"
    CHECK_BOX = "check_box"
    COMBO_BOX = "combo_box"
    FLIP_VIEW = "flip_view"
    LINE_EDIT = "line_edit"
    LABEL_LINE_EDIT = "label_line_edit"
    LIST_VIEW = "list_view"
    TREE_VIEW = "tree_view"
    INFO_BADGE = "info_badge"
    PIPS_PAGER = "pips_pager"
    TABLE_VIEW = "table_view"
    CARD_WIDGET = "card_widget"
    TIME_PICKER = "time_picker"
    COLOR_DIALOG = "color_dialog"
    MEDIA_PLAYER = "media_player"
    SETTING_CARD = "setting_card"
    TEACHING_TIP = "teaching_tip"
    FLUENT_WINDOW = "fluent_window"
    SWITCH_BUTTON = "switch_button"
    MESSAGE_DIALOG = "message_dialog"
    STATE_TOOL_TIP = "state_tool_tip"
    CALENDAR_PICKER = "calendar_picker"
    FOLDER_LIST_DIALOG = "folder_list_dialog"
    SETTING_CARD_GROUP = "setting_card_group"
    EXPAND_SETTING_CARD = "expand_setting_card"
    NAVIGATION_INTERFACE = "navigation_interface"
    COLOR_PALETTE = "color_palette"
    CIRCLE_COLOR_PICKER = "circle_color_picker"
    SCREEN_COLOR_PICKER = "screen_color_picker"
    CHAT = "chat"

    def path(self, theme=Theme.AUTO):
        theme = _resolved_theme(theme)
        return f":/qss/qss/{theme.value.lower()}/{self.value}.qss"

    def content(self, theme=Theme.AUTO):
        """优先从 qrc 读取；未编译进 resource 或开发模式时回退到包内文件系统路径"""
        theme = _resolved_theme(theme)
        fsPath = (Path(__file__).resolve().parent.parent / "_rc" / "qss" /
                  theme.value.lower() / f"{self.value}.qss")
        if _qss_dev_mode and fsPath.exists():
            return getStyleSheetFromFile(str(fsPath))

        qrcPath = self.path(theme)
        qrcFile = QFile(qrcPath)
        if qrcFile.exists():
            return getStyleSheetFromFile(qrcPath)

        if fsPath.exists():
            return getStyleSheetFromFile(str(fsPath))
        return ""


class StyleSheetFile(StyleSheetBase):
    """ Style sheet file """

    def __init__(self, path: str):
        super().__init__()
        self.filePath = path

    def path(self, theme=Theme.AUTO):
        return self.filePath


class CustomStyleSheet(StyleSheetBase):
    """ Custom style sheet """

    DARK_QSS_KEY = 'darkCustomQss'
    LIGHT_QSS_KEY = 'lightCustomQss'

    def __init__(self, widget: QWidget) -> None:
        super().__init__()
        self._widget = weakref.ref(widget)

    def path(self, theme=Theme.AUTO):
        return ''

    @property
    def widget(self):
        return self._widget()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CustomStyleSheet):
            return False

        return other.widget is self.widget

    def setCustomStyleSheet(self, lightQss: str, darkQss: str):
        """ set custom style sheet in light and dark theme mode """
        self.setLightStyleSheet(lightQss)
        self.setDarkStyleSheet(darkQss)
        return self

    def setLightStyleSheet(self, qss: str):
        """ set the style sheet in light mode """
        if self.widget:
            self.widget.setProperty(self.LIGHT_QSS_KEY, qss)

        return self

    def setDarkStyleSheet(self, qss: str):
        """ set the style sheet in dark mode """
        if self.widget:
            self.widget.setProperty(self.DARK_QSS_KEY, qss)

        return self

    def lightStyleSheet(self) -> str:
        if not self.widget:
            return ''

        return self.widget.property(self.LIGHT_QSS_KEY) or ''

    def darkStyleSheet(self) -> str:
        if not self.widget:
            return ''

        return self.widget.property(self.DARK_QSS_KEY) or ''

    def content(self, theme=Theme.AUTO) -> str:
        theme = _resolved_theme(theme)

        if theme == Theme.LIGHT:
            return self.lightStyleSheet()

        return self.darkStyleSheet()


class CustomStyleSheetWatcher(QObject):
    """ Custom style sheet watcher """

    def eventFilter(self, obj: QWidget, e: QEvent):
        if e.type() != QEvent.DynamicPropertyChange:
            return super().eventFilter(obj, e)

        name = QDynamicPropertyChangeEvent(e).propertyName().data().decode()
        if name in [CustomStyleSheet.LIGHT_QSS_KEY, CustomStyleSheet.DARK_QSS_KEY]:
            addStyleSheet(obj, CustomStyleSheet(obj))

        return super().eventFilter(obj, e)


class DirtyStyleSheetWatcher(QObject):
    """ Dirty style sheet watcher (refreshes hidden widgets before first show/paint). """

    def eventFilter(self, obj: QWidget, e: QEvent):
        if e.type() not in (QEvent.Type.Show, QEvent.Type.Paint) or not obj.property('dirty-qss'):
            return super().eventFilter(obj, e)

        obj.setProperty('dirty-qss', False)
        _qss_refresh_stats["flushed_dirty"] += 1
        if obj in styleSheetManager.widgets:
            qss = getStyleSheet(styleSheetManager.source(obj))
            if qss != obj.styleSheet():
                _qss_refresh_stats["applies"] += 1
                obj.setStyleSheet(qss)
            else:
                _qss_refresh_stats["skipped_same"] += 1

        return super().eventFilter(obj, e)


class StyleSheetCompose(StyleSheetBase):
    """ Style sheet compose """

    def __init__(self, sources: List[StyleSheetBase]):
        super().__init__()
        self.sources = sources

    def content(self, theme=Theme.AUTO):
        return '\n'.join([i.content(theme) for i in self.sources])

    def add(self, source: StyleSheetBase):
        """ add style sheet source """
        if source is self or source in self.sources:
            return

        self.sources.append(source)

    def remove(self, source: StyleSheetBase):
        """ remove style sheet source """
        if source not in self.sources:
            return

        self.sources.remove(source)


def _read_qss_file_uncached(file: Union[str, QFile]) -> str:
    _qss_refresh_stats["reads"] += 1
    f = QFile(file) if not isinstance(file, QFile) else file
    if not f.open(QFile.ReadOnly):
        return ""

    qss = str(f.readAll(), encoding='utf-8')
    f.close()
    return qss


def getStyleSheetFromFile(file: Union[str, QFile]):
    """ get style sheet from qss file (caches immutable QRC URIs only). """
    if _qss_cache_enabled and not _qss_dev_mode and isinstance(file, str) and _is_qrc_path(file):
        key = (file, _qss_resource_version)
        hit, cached = _lru_get(_raw_qss_cache, key)
        if hit:
            _qss_cache_stats["raw_hits"] += 1
            return cached
        _qss_cache_stats["raw_misses"] += 1
        qss = _read_qss_file_uncached(file)
        if qss:
            _lru_set(_raw_qss_cache, key, qss, _raw_qss_max_entries)
        return qss

    if _qss_cache_enabled and isinstance(file, str) and not _is_qrc_path(file):
        _qss_cache_stats["bypasses"] += 1

    return _read_qss_file_uncached(file)


def _cacheable_source_key(source: StyleSheetBase, theme: Theme):
    """Return a hashable cache key for a deterministic QRC-backed source, else None."""
    if _qss_dev_mode:
        return None
    if type(source) is FluentStyleSheet:
        return ("fluent", source.value)
    if type(source) is StyleSheetFile:
        p = source.path(theme)
        if _is_qrc_path(p):
            return ("qrc_file", p)
        return None
    return None


def _get_rendered_single(source: StyleSheetBase, theme=Theme.AUTO) -> str:
    eff_theme = _resolved_theme(theme)
    if _qss_cache_enabled and not _qss_dev_mode:
        skey = _cacheable_source_key(source, eff_theme)
        if skey is not None:
            ckey = _rendered_cache_key(skey, eff_theme)
            hit, cached = _lru_get(_rendered_qss_cache, ckey)
            if hit:
                _qss_cache_stats["rendered_hits"] += 1
                return cached
            _qss_cache_stats["rendered_misses"] += 1
            rendered = renderQss(source.content(eff_theme))
            _lru_set(_rendered_qss_cache, ckey, rendered, _rendered_qss_max_entries)
            return rendered
        _qss_cache_stats["bypasses"] += 1
    return renderQss(source.content(eff_theme))


def getStyleSheet(source: Union[str, StyleSheetBase], theme: Theme = Theme.AUTO) -> str:
    """ get style sheet

    Parameters
    ----------
    source: str | StyleSheetBase
        qss source, it could be:
          * `str`: qss file path
          * `StyleSheetBase`: style sheet instance

    theme: Theme
        the theme of style sheet
    """
    if isinstance(source, str):
        source = StyleSheetFile(source)

    eff_theme = _resolved_theme(theme)

    if isinstance(source, StyleSheetCompose) and _qss_cache_enabled and not _qss_dev_mode:
        parts: List[str] = []
        static_keys = []
        all_static = True
        for sub in source.sources:
            if type(sub) is CustomStyleSheet:
                custom = sub.content(eff_theme)
                if custom:
                    all_static = False
                    parts.append(renderQss(custom))
                else:
                    parts.append("")
                continue
            skey = _cacheable_source_key(sub, eff_theme)
            if skey is None:
                all_static = False
                _qss_cache_stats["bypasses"] += 1
                parts.append(renderQss(sub.content(eff_theme)))
            else:
                static_keys.append(skey)
                parts.append(_get_rendered_single(sub, eff_theme))
        # Return exact same join structure as StyleSheetCompose.content()
        if all_static and len(static_keys) == 1 and len(parts) >= 1:
            return '\n'.join(parts)
        return '\n'.join(parts)

    return _get_rendered_single(source, eff_theme)


def setStyleSheet(widget: QWidget, source: Union[str, StyleSheetBase], theme: Theme = Theme.AUTO, register: bool = True) -> None:
    """ set the style sheet of widget

    Parameters
    ----------
    widget: QWidget
        the widget to set style sheet

    source: str | StyleSheetBase
        qss source, it could be:
          * `str`: qss file path
          * `StyleSheetBase`: style sheet instance

    theme: Theme
        the theme of style sheet

    register: bool
        whether to register the widget to the style manager. If `register=True`, the style of
        the widget will be updated automatically when the theme changes
    """
    _ensure_native_window_frame_sync()
    if register:
        styleSheetManager.register(source, widget)

    qss = getStyleSheet(source, theme)
    _qss_refresh_stats["applies"] += 1
    widget.setStyleSheet(qss)


def setCustomStyleSheet(widget: QWidget, lightQss: str, darkQss: str) -> None:
    """ set custom style sheet

    Parameters
    ----------
    widget: QWidget
        the widget to add style sheet

    lightQss: str
        style sheet used in light theme mode

    darkQss: str
        style sheet used in light theme mode
    """
    CustomStyleSheet(widget).setCustomStyleSheet(lightQss, darkQss)


def addStyleSheet(widget: QWidget, source: Union[str, StyleSheetBase], theme=Theme.AUTO, register=True):
    """ add style sheet to widget

    Parameters
    ----------
    widget: QWidget
        the widget to set style sheet

    source: str | StyleSheetBase
        qss source, it could be:
          * `str`: qss file path
          * `StyleSheetBase`: style sheet instance

    theme: Theme
        the theme of style sheet

    register: bool
        whether to register the widget to the style manager. If `register=True`, the style of
        the widget will be updated automatically when the theme changes
    """
    if register:
        styleSheetManager.register(source, widget, reset=False)
        qss = getStyleSheet(styleSheetManager.source(widget), theme)
    else:
        qss = widget.styleSheet() + '\n' + getStyleSheet(source, theme)

    if qss.rstrip() != widget.styleSheet().rstrip():
        _qss_refresh_stats["applies"] += 1
        widget.setStyleSheet(qss)
    else:
        _qss_refresh_stats["skipped_same"] += 1


def updateStyleSheet(lazy=False):
    """ update the style sheet of all fluent widgets

    Parameters
    ----------
    lazy: bool
        whether to update the style sheet lazily, set to `True` will accelerate theme switching
    """
    global _batch_pending_refresh, _batch_lazy
    if _batch_depth > 0:
        _batch_pending_refresh = True
        if lazy:
            _batch_lazy = True
        return

    removes = []
    for widget, file in list(styleSheetManager.items()):
        try:
            if not (lazy and widget.visibleRegion().isNull()):
                qss = getStyleSheet(file, qconfig.theme)
                if qss != widget.styleSheet():
                    _qss_refresh_stats["applies"] += 1
                    widget.setStyleSheet(qss)
                else:
                    _qss_refresh_stats["skipped_same"] += 1
            else:
                _qss_refresh_stats["deferred_dirty"] += 1
                widget.setProperty('dirty-qss', True)
        except RuntimeError:
            removes.append(widget)

    for widget in removes:
        styleSheetManager.deregister(widget)


def setTheme(theme: Theme, save: bool = False, lazy: bool = False) -> None:
    """ set the theme of application

    Parameters
    ----------
    theme: Theme
        theme mode

    save: bool
        whether to save the change to config file

    lazy: bool
        whether to update the style sheet lazily, set to `True` will accelerate theme switching
    """
    qconfig.set(qconfig.themeMode, theme, save)
    updateStyleSheet(lazy)
    _ensure_native_window_frame_sync()
    _sync_native_window_frame_theme()
    qconfig.themeChangedFinished.emit()


def toggleTheme(save: bool = False, lazy: bool = False) -> None:
    """ toggle the theme of application

    Parameters
    ----------
    save: bool
        whether to save the change to config file

    lazy: bool
        whether to update the style sheet lazily, set to `True` will accelerate theme switching
    """
    theme = Theme.LIGHT if isDarkTheme() else Theme.DARK
    setTheme(theme, save, lazy)


class ThemeColor(Enum):
    """ Theme color type """

    PRIMARY = "ThemeColorPrimary"
    DARK_1 = "ThemeColorDark1"
    DARK_2 = "ThemeColorDark2"
    DARK_3 = "ThemeColorDark3"
    LIGHT_1 = "ThemeColorLight1"
    LIGHT_2 = "ThemeColorLight2"
    LIGHT_3 = "ThemeColorLight3"

    def name(self):
        return self.color().name()

    def color(self):
        color = qconfig.get(qconfig._cfg.themeColor)  # type:QColor

        # transform color into hsv space
        h, s, v, _ = color.getHsvF()

        if isDarkTheme():
            s *= 0.84
            v = 1
            if self == self.DARK_1:
                v *= 0.9
            elif self == self.DARK_2:
                s *= 0.977
                v *= 0.82
            elif self == self.DARK_3:
                s *= 0.95
                v *= 0.7
            elif self == self.LIGHT_1:
                s *= 0.92
            elif self == self.LIGHT_2:
                s *= 0.78
            elif self == self.LIGHT_3:
                s *= 0.65
        else:
            if self == self.DARK_1:
                v *= 0.75
            elif self == self.DARK_2:
                s *= 1.05
                v *= 0.5
            elif self == self.DARK_3:
                s *= 1.1
                v *= 0.4
            elif self == self.LIGHT_1:
                v *= 1.05
            elif self == self.LIGHT_2:
                s *= 0.75
                v *= 1.05
            elif self == self.LIGHT_3:
                s *= 0.65
                v *= 1.05

        return QColor.fromHsvF(h, min(s, 1), min(v, 1))


def themeColor() -> QColor:
    """ get theme color """
    return ThemeColor.PRIMARY.color()


def setThemeColor(color: Union[QColor, Qt.GlobalColor, str], save: bool = False, lazy: bool = False) -> None:
    """ set theme color

    Parameters
    ----------
    color: QColor | Qt.GlobalColor | str
        theme color

    save: bool
        whether to save to change to config file

    lazy: bool
        whether to update the style sheet lazily
    """
    color = QColor(color)
    qconfig.set(qconfig.themeColor, color, save=save)
    updateStyleSheet(lazy)


def updateDynamicStyle(widget: QWidget):
    """ update the dynamic style of widget """
    if sys.platform != "win32" or QT_VERSION < (6, 8, 0):
        widget.setStyle(QApplication.style())
    else:
        widget.setStyle(QStyleFactory.create("windowsvista"))
