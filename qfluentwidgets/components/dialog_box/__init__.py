from typing import TYPE_CHECKING as _TYPE_CHECKING

from ... import _lazy_exports as _lazy

if _TYPE_CHECKING:
    # isort: off
    from .circle_color_picker import (
        CircleColorItem as CircleColorItem, CircleColorPicker as CircleColorPicker,
    )
    from .color_dialog import ColorDialog as ColorDialog
    from .color_palette import ColorPalette as ColorPalette, DropDownColorPalette as DropDownColorPalette
    from .color_picker_button import (
        CircleColorButton as CircleColorButton, ColorButton as ColorButton,
        ColorDialogButton as ColorDialogButton, ScreenColorButton as ScreenColorButton,
    )
    from .dialog import Dialog as Dialog, MessageBox as MessageBox
    from .folder_list_dialog import FolderListDialog as FolderListDialog
    from .mask_dialog_base import MaskDialogBase as MaskDialogBase
    from .message_box_base import MessageBoxBase as MessageBoxBase
    from .message_dialog import MessageDialog as MessageDialog
    from .screen_color_picker import ScreenColorPicker as ScreenColorPicker
    # isort: on

_EXPORTS = {
    ".color_dialog": ("ColorDialog",),
    ".dialog": ("Dialog", "MessageBox"),
    ".folder_list_dialog": ("FolderListDialog",),
    ".message_dialog": ("MessageDialog",),
    ".message_box_base": ("MessageBoxBase",),
    ".mask_dialog_base": ("MaskDialogBase",),
    ".color_palette": ("DropDownColorPalette", "ColorPalette"),
    ".color_picker_button": ("ColorButton", "ColorDialogButton", "CircleColorButton", "ScreenColorButton"),
    ".circle_color_picker": ("CircleColorPicker", "CircleColorItem"),
    ".screen_color_picker": ("ScreenColorPicker",),
}

_MODULE_EXPORTS = tuple(m[1:] for m in _EXPORTS)
_LAZY_EXPORTS = _lazy.build_lazy_map(_EXPORTS, modules=_MODULE_EXPORTS)
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
