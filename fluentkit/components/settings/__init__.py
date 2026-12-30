from typing import TYPE_CHECKING as _TYPE_CHECKING

from ... import _lazy_exports as _lazy

if _TYPE_CHECKING:
    # isort: off
    from .custom_color_setting_card import CustomColorSettingCard as CustomColorSettingCard
    from .expand_setting_card import (
        ExpandGroupSettingCard as ExpandGroupSettingCard, ExpandSettingCard as ExpandSettingCard,
        SimpleExpandGroupSettingCard as SimpleExpandGroupSettingCard,
    )
    from .folder_list_setting_card import FolderListSettingCard as FolderListSettingCard
    from .options_setting_card import OptionsSettingCard as OptionsSettingCard
    from .setting_card import (
        ColorPickerButton as ColorPickerButton, ColorSettingCard as ColorSettingCard,
        ComboBoxSettingCard as ComboBoxSettingCard, HyperlinkCard as HyperlinkCard,
        PrimaryPushSettingCard as PrimaryPushSettingCard, PushSettingCard as PushSettingCard,
        RangeSettingCard as RangeSettingCard, SettingCard as SettingCard,
        SwitchSettingCard as SwitchSettingCard,
    )
    from .setting_card_group import SettingCardGroup as SettingCardGroup
    # isort: on

_EXPORTS = {
    ".setting_card": (
        "SettingCard", "SwitchSettingCard", "RangeSettingCard",
        "PushSettingCard", "ColorSettingCard", "HyperlinkCard",
        "PrimaryPushSettingCard", "ColorPickerButton", "ComboBoxSettingCard",
    ),
    ".expand_setting_card": ("ExpandSettingCard", "ExpandGroupSettingCard", "SimpleExpandGroupSettingCard"),
    ".folder_list_setting_card": ("FolderListSettingCard",),
    ".options_setting_card": ("OptionsSettingCard",),
    ".custom_color_setting_card": ("CustomColorSettingCard",),
    ".setting_card_group": ("SettingCardGroup",),
}

_MODULE_EXPORTS = tuple(m[1:] for m in _EXPORTS)
_LAZY_EXPORTS = _lazy.build_lazy_map(_EXPORTS, modules=_MODULE_EXPORTS)
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
