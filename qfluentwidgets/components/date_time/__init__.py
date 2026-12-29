from typing import TYPE_CHECKING as _TYPE_CHECKING

from ... import _lazy_exports as _lazy

if _TYPE_CHECKING:
    # isort: off
    from .calendar_picker import (
        CalendarPicker as CalendarPicker, FastCalendarPicker as FastCalendarPicker,
    )
    from .date_picker import (
        DatePicker as DatePicker, DatePickerBase as DatePickerBase, ZhDatePicker as ZhDatePicker,
    )
    from .picker_base import (
        PickerBase as PickerBase, PickerColumnFormatter as PickerColumnFormatter,
        PickerPanel as PickerPanel,
    )
    from .time_picker import AMTimePicker as AMTimePicker, TimePicker as TimePicker
    # isort: on

_EXPORTS = {
    ".calendar_picker": ("CalendarPicker", "FastCalendarPicker"),
    ".date_picker": ("DatePickerBase", "DatePicker", "ZhDatePicker"),
    ".picker_base": ("PickerBase", "PickerPanel", "PickerColumnFormatter"),
    ".time_picker": ("TimePicker", "AMTimePicker"),
}

_MODULE_EXPORTS = (
    "calendar_view",
    "fast_calendar_view",
    "calendar_picker",
    "picker_base",
    "date_picker",
    "time_picker",
)
_LAZY_EXPORTS = _lazy.build_lazy_map(_EXPORTS, modules=_MODULE_EXPORTS)
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
