# coding:utf-8
"""Lazy loader for upstream official Gallery demo pages (examples/gallery).

Allows the unified Liber Gallery to embed all 12 official component demo pages
alongside the 23 enhanced/custom Liber demos, sharing QRC resources,
translations, and live theme reactivity without polluting the working directory.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
import sys
import tempfile
from typing import Dict, Optional, Tuple
import weakref

from PySide6.QtCore import QLocale, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QWidget

from fluentkit import FluentTranslator, qconfig


# factory_key -> (module_path, class_name)
OFFICIAL_INTERFACE_SPECS: Dict[str, Tuple[str, str]] = {
    "official_basic_input": ("examples.gallery.app.view.basic_input_interface", "BasicInputInterface"),
    "official_date_time": ("examples.gallery.app.view.date_time_interface", "DateTimeInterface"),
    "official_dialogs": ("examples.gallery.app.view.dialog_interface", "DialogInterface"),
    "official_icons": ("examples.gallery.app.view.icon_interface", "IconInterface"),
    "official_layout": ("examples.gallery.app.view.layout_interface", "LayoutInterface"),
    "official_material": ("examples.gallery.app.view.material_interface", "MaterialInterface"),
    "official_menus": ("examples.gallery.app.view.menu_interface", "MenuInterface"),
    "official_navigation": ("examples.gallery.app.view.navigation_view_interface", "NavigationViewInterface"),
    "official_scroll": ("examples.gallery.app.view.scroll_interface", "ScrollInterface"),
    "official_status_info": ("examples.gallery.app.view.status_info_interface", "StatusInfoInterface"),
    "official_text": ("examples.gallery.app.view.text_interface", "TextInterface"),
    "official_view": ("examples.gallery.app.view.view_interface", "ViewInterface"),
}

_RESOURCE_LOADED = False
_TRANSLATORS_BY_APP: "weakref.WeakKeyDictionary[QApplication, Tuple[FluentTranslator, QTranslator]]" = (
    weakref.WeakKeyDictionary()
)


def _ensure_repo_on_path() -> None:
    """Ensure the parent directory containing `examples` is importable."""
    # Works for both source tree (<repo>/examples/liber_gallery/official_loader.py)
    # and frozen Nuitka layout (<dist>/examples/liber_gallery/official_loader.py).
    repo_root = Path(__file__).resolve().parents[2]
    root_str = str(repo_root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)


def _safe_base_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    return Path(base) / "PySide6-Fluent-Kit-Gallery"


def _safe_config_file() -> Path:
    return _safe_base_dir() / "official_demo_config.json"


def ensure_official_resources() -> bool:
    """Idempotently load official Gallery QRC resources and guard config path."""
    global _RESOURCE_LOADED
    _ensure_repo_on_path()

    if not _RESOURCE_LOADED:
        importlib.import_module("examples.gallery.app.common.resource")
        _RESOURCE_LOADED = True

    try:
        safe_dir = _safe_base_dir()
        safe_dir.mkdir(parents=True, exist_ok=True)
        need_chdir = "examples.gallery.app.common.config" not in sys.modules
        old_cwd: Optional[str] = None
        saved_theme_mode = qconfig.themeMode.value if need_chdir else None
        saved_theme_color = qconfig.themeColor.value.name() if need_chdir else None
        if need_chdir:
            try:
                old_cwd = os.getcwd()
                os.chdir(safe_dir)
            except Exception:
                old_cwd = None
        try:
            cfg_mod = importlib.import_module("examples.gallery.app.common.config")
        finally:
            if old_cwd is not None:
                try:
                    os.chdir(old_cwd)
                except Exception:
                    pass
        if need_chdir and saved_theme_mode is not None:
            from fluentkit import Theme, setTheme, setThemeColor
            if saved_theme_mode != Theme.AUTO and qconfig.themeMode.value != saved_theme_mode:
                setTheme(saved_theme_mode, save=False)
            if saved_theme_color and qconfig.themeColor.value.name().lower() != saved_theme_color.lower():
                setThemeColor(saved_theme_color, save=False)
        cfg = getattr(cfg_mod, "cfg", None)
        if cfg is not None:
            current_file = str(getattr(cfg, "file", ""))
            if current_file.replace("\\", "/").endswith("app/config/config.json"):
                cfg.file = _safe_config_file()
            download_item = getattr(cfg, "downloadFolder", None)
            if download_item is not None:
                download_item.value = str(safe_dir / "download")
    except Exception:
        pass

    return _RESOURCE_LOADED


def ensure_official_translators(app: Optional[QApplication] = None) -> bool:
    """Install FluentTranslator and gallery QTranslator once per QApplication."""
    ensure_official_resources()
    target_app = app or QApplication.instance()
    if not isinstance(target_app, QApplication):
        return False
    if target_app in _TRANSLATORS_BY_APP:
        return True

    try:
        cfg_mod = importlib.import_module("examples.gallery.app.common.config")
        locale = cfg_mod.cfg.get(cfg_mod.cfg.language).value
    except Exception:
        locale = QLocale()

    fluent_tr = FluentTranslator(locale)
    gallery_tr = QTranslator()
    gallery_tr.load(locale, "gallery", ".", ":/gallery/i18n")

    target_app.installTranslator(fluent_tr)
    target_app.installTranslator(gallery_tr)
    _TRANSLATORS_BY_APP[target_app] = (fluent_tr, gallery_tr)
    return True


def liber_gallery_icon() -> QIcon:
    """Return the Liber Gallery app/window icon without eagerly loading QRC resources."""
    assets_dir = Path(__file__).resolve().parent / "assets"
    # Prefer multi-size ICO on Windows for crisp titlebar, taskbar, and Alt+Tab rendering.
    candidates = (
        ("gallery_icon.ico", "gallery_icon.png")
        if sys.platform == "win32"
        else ("gallery_icon.png", "gallery_icon.ico")
    )
    for name in candidates:
        path = assets_dir / name
        if path.is_file():
            icon = QIcon(str(path))
            if not icon.isNull():
                return icon
    return official_logo_icon()


def official_logo_icon() -> QIcon:
    """Return the official Gallery logo icon without eagerly importing full resources."""
    if _RESOURCE_LOADED:
        return QIcon(":/gallery/images/logo.png")
    disk_logo = Path(__file__).resolve().parents[1] / "gallery" / "app" / "resource" / "images" / "logo.png"
    if disk_logo.is_file():
        icon = QIcon(str(disk_logo))
        if not icon.isNull():
            return icon
    try:
        ensure_official_resources()
        return QIcon(":/gallery/images/logo.png")
    except Exception:
        return QIcon()


def is_official_factory(factory_key: str) -> bool:
    return factory_key in OFFICIAL_INTERFACE_SPECS


def create_official_preview(factory_key: str, parent: Optional[QWidget] = None) -> QWidget:
    """Instantiate an official GalleryInterface demo widget safely."""
    spec = OFFICIAL_INTERFACE_SPECS.get(factory_key)
    if spec is None:
        raise KeyError(f"Unknown official interface factory: {factory_key}")

    ensure_official_translators()
    mod_name, cls_name = spec
    mod = importlib.import_module(mod_name)
    cls = getattr(mod, cls_name)
    widget = cls(parent)
    if not hasattr(widget, "cleanup"):
        def _cleanup():
            # Wait for background QThreads (e.g. AcrylicLabel.blurThread) before widget deletion
            try:
                from PySide6.QtCore import QThread

                for th in widget.findChildren(QThread):
                    try:
                        if th.isRunning():
                            th.blockSignals(True)
                            th.requestInterruption()
                            if not th.wait(3000):
                                th.terminate()
                                th.wait(1000)
                    except Exception:
                        pass
            except Exception:
                pass
            try:
                widget.close()
            except Exception:
                pass
        widget.cleanup = _cleanup
    return widget
