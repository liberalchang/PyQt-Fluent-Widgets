"""
PySide6-Fluent-Kit
==================
A modern Fluent Design widgets library based on PySide6.

Documentation is available in the docstrings and
online at https://liberalchang.github.io/PySide6-Fluent-Kit/.

Examples are available at https://github.com/liberalchang/PySide6-Fluent-Kit/tree/PySide6/examples.

:license: GPLv3 for non-commercial project, see README for more details.
Originally derived from zhiyiYo/PyQt-Fluent-Widgets (GPLv3).
"""

from ._version import __version__ as __version__

__author__ = "zhiyiYo"

import importlib as _importlib
from typing import TYPE_CHECKING as _TYPE_CHECKING

from . import _lazy_exports as _lazy
from . import common as _common
from . import components as _components
from . import window as _window
from ._rc import resource as resource

# Keep top-level package aliases present just as before.
components = _components
common = _common
window = _window

if _TYPE_CHECKING:
    # isort: off
    from .components import *
    from .components import vispy as vispy
    from .common import *
    from .common import image_utils as image_utils
    from .window import *
    # isort: on

# Internal submodules bound on child packages during imports must not become
# part of the public top-level API surface.
_INTERNAL_SUBMODULES = (
    'acrylic_label',
    'deprecation',
    'material_controller',
    'material_policy',
    'material_surface',
    'platform',
    'theme_qss_adapter',
)

# Order matches the legacy eager imports so `window.stacked_widget` shadows
# `components.widgets.stacked_widget`.
_LAZY_EXPORTS = {}
_lazy.extend_lazy_map(_LAZY_EXPORTS, _components.__name__, _components._LAZY_EXPORTS, exclude=_INTERNAL_SUBMODULES)
_lazy.extend_lazy_map(_LAZY_EXPORTS, _common.__name__, _common._LAZY_EXPORTS, exclude=_INTERNAL_SUBMODULES)
_lazy.extend_lazy_map(_LAZY_EXPORTS, _window.__name__, _window._LAZY_EXPORTS, exclude=_INTERNAL_SUBMODULES)

_VISPY_EXPORTS = _components._VISPY_EXPORTS

_BASE_EXPORTS = tuple(
    dict.fromkeys(
        [name for name in list(globals().keys()) if not name.startswith('_')]
        + list(_LAZY_EXPORTS)
    )
)

__all__ = list(_BASE_EXPORTS)
if _components._has_optional_numpy():
    __all__.append('vispy')
    __all__.extend(_VISPY_EXPORTS)

_IMAGE_UTILS_DEPS = ('numpy', 'colorthief', 'PIL', 'scipy')


def _missing_image_utils_dep():
    import importlib.util as _importlib_util
    import sys as _sys

    for _mod in _IMAGE_UTILS_DEPS:
        if _mod in _sys.modules:
            if _sys.modules[_mod] is None:
                return _mod
            continue
        try:
            if _importlib_util.find_spec(_mod) is None:
                return _mod
        except (ImportError, ValueError, ModuleNotFoundError):
            return _mod
    return None


def _has_optional_image_utils() -> bool:
    return _missing_image_utils_dep() is None


if 'image_utils' not in __all__ and _has_optional_image_utils():
    __all__.append('image_utils')


def __getattr__(name: str):
    if name == 'vispy':
        return _importlib.import_module('.components.vispy', __name__)
    if name == 'image_utils':
        _missing = _missing_image_utils_dep()
        if _missing is not None:
            raise ModuleNotFoundError(
                f"No module named {_missing!r} (required by fluentkit.image_utils)",
                name=_missing,
            )
        _mod = _importlib.import_module('.common.image_utils', __name__)
        globals()['image_utils'] = _mod
        return _mod
    if name in _VISPY_EXPORTS:
        return getattr(_components, name)
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    _extra = ('vispy',) + tuple(_VISPY_EXPORTS)
    if _has_optional_image_utils():
        _extra = _extra + ('image_utils',)
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS, extra=_extra)
