"""
PySide6-Fluent-Widgets-Liber
======================
A fluent design widgets library based on PySide6.

Documentation is available in the docstrings and
online at https://https://qfluentwidgets.com.

Examples are available at https://github.com/zhiyiYo/PyQt-Fluent-Widgets/tree/PySide6/examples.

:copyright: (c) 2021 by zhiyiYo.
:license: GPLv3 for non-commercial project, see README for more details.
"""

from ._version import __version__
__author__ = "zhiyiYo"

import importlib as _importlib

from . import components as _components
for _name in _components._BASE_EXPORTS:
    globals()[_name] = getattr(_components, _name)
del _name

from .common import *
from .window import *
from ._rc import resource

_VISPY_EXPORTS = _components._VISPY_EXPORTS

_BASE_EXPORTS = tuple(
    name for name in list(globals().keys())
    if not name.startswith('_')
)

__all__ = list(_BASE_EXPORTS) + (
    ['vispy'] + list(_VISPY_EXPORTS) if _components._has_optional_numpy() else []
)

_IMAGE_UTILS_DEPS = ('numpy', 'colorthief', 'PIL', 'scipy')


def _has_optional_image_utils() -> bool:
    import importlib.util as _importlib_util
    import sys as _sys

    for _mod in _IMAGE_UTILS_DEPS:
        if _mod in _sys.modules:
            if _sys.modules[_mod] is None:
                return False
            continue
        try:
            if _importlib_util.find_spec(_mod) is None:
                return False
        except (ImportError, ValueError, ModuleNotFoundError):
            return False
    return True


if 'image_utils' not in __all__ and _has_optional_image_utils():
    __all__.append('image_utils')


def __getattr__(name: str):
    if name == 'vispy':
        return _importlib.import_module('.components.vispy', __name__)
    if name == 'image_utils':
        _mod = _importlib.import_module('.common.image_utils', __name__)
        globals()['image_utils'] = _mod
        return _mod
    if name in _VISPY_EXPORTS:
        return getattr(_components, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    _names = set(globals()) | {'vispy'} | set(_VISPY_EXPORTS)
    if _has_optional_image_utils():
        _names.add('image_utils')
    return sorted(_names)