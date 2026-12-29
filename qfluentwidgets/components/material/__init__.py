from typing import TYPE_CHECKING as _TYPE_CHECKING

from ... import _lazy_exports as _lazy

if _TYPE_CHECKING:
    # isort: off
    from .acrylic_combo_box import (
        AcrylicComboBox as AcrylicComboBox, AcrylicComboBoxSettingCard as AcrylicComboBoxSettingCard,
        AcrylicEditableComboBox as AcrylicEditableComboBox,
    )
    from .acrylic_flyout import (
        AcrylicFlyout as AcrylicFlyout, AcrylicFlyoutView as AcrylicFlyoutView,
        AcrylicFlyoutViewBase as AcrylicFlyoutViewBase,
    )
    from .acrylic_line_edit import (
        AcrylicLineEdit as AcrylicLineEdit, AcrylicLineEditBase as AcrylicLineEditBase,
        AcrylicSearchLineEdit as AcrylicSearchLineEdit,
    )
    from .acrylic_menu import (
        AcrylicCheckableMenu as AcrylicCheckableMenu,
        AcrylicCheckableSystemTrayMenu as AcrylicCheckableSystemTrayMenu,
        AcrylicLineEditMenu as AcrylicLineEditMenu, AcrylicMenu as AcrylicMenu,
        AcrylicSystemTrayMenu as AcrylicSystemTrayMenu,
    )
    from .acrylic_tool_tip import (
        AcrylicToolTip as AcrylicToolTip, AcrylicToolTipFilter as AcrylicToolTipFilter,
    )
    from .acrylic_widget import AcrylicBrush as AcrylicBrush, AcrylicWidget as AcrylicWidget
    # isort: on

_EXPORTS = {
    ".acrylic_menu": ("AcrylicMenu", "AcrylicLineEditMenu", "AcrylicCheckableMenu", "AcrylicCheckableSystemTrayMenu", "AcrylicSystemTrayMenu"),
    ".acrylic_line_edit": ("AcrylicLineEditBase", "AcrylicLineEdit", "AcrylicSearchLineEdit"),
    ".acrylic_combo_box": ("AcrylicComboBox", "AcrylicComboBoxSettingCard", "AcrylicEditableComboBox"),
    ".acrylic_widget": ("AcrylicWidget", "AcrylicBrush"),
    ".acrylic_flyout": ("AcrylicFlyoutView", "AcrylicFlyoutViewBase", "AcrylicFlyout"),
    ".acrylic_tool_tip": ("AcrylicToolTip", "AcrylicToolTipFilter"),
}

_MODULE_EXPORTS = tuple(m[1:] for m in _EXPORTS)
_LAZY_EXPORTS = _lazy.build_lazy_map(_EXPORTS, modules=_MODULE_EXPORTS)
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
