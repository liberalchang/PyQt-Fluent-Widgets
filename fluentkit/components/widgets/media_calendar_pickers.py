# coding:utf-8
"""Fluent calendar & date-time pickers with disabled dates, range selection, and time editing."""
from typing import Callable, Iterable, List, Optional, Set, Tuple, Union
import weakref

from PySide6.QtCore import (
    QCalendar,
    QDate,
    QDateTime,
    QEvent,
    QLocale,
    QPoint,
    QRectF,
    QSize,
    Qt,
    QTime,
    Signal,
)
from PySide6.QtGui import QFontMetrics, QKeyEvent, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import MaterialMode, SemanticColor, designMetric, designTokens, semanticColor
from ...common.font import getFont
from ...common.icon import FluentIcon as FIF
from ...common.material_surface import subscribe_material_surface
from ._m3_utils import blendColors, drawFocusRing, paintIcon
from .button import PrimaryPushButton, PushButton, TransparentToolButton
from .label import BodyLabel

DatePredicate = Callable[[QDate], bool]
DateFormatType = Union[Qt.DateFormat, QLocale.FormatType, str]


def _l10n(widget: QWidget, source: str, zh_text: str) -> str:
    """Translate via Qt first, falling back to zh_CN when the widget locale is Chinese."""
    translated = widget.tr(source)
    if translated != source:
        return translated
    if widget.locale().language() == QLocale.Chinese:
        return zh_text
    return source


def _format_temporal(locale: QLocale, value, fmt: DateFormatType) -> str:
    """Format a QDate or QDateTime respecting widget locale and explicit formats."""
    if isinstance(fmt, (QLocale.FormatType, str)):
        return locale.toString(value, fmt)
    return value.toString(fmt)


def _first_day_of_week(locale: QLocale) -> int:
    """Return locale first day of week as Qt integer (1=Monday .. 7=Sunday)."""
    dow = locale.firstDayOfWeek()
    val = dow.value if hasattr(dow, "value") else dow
    try:
        ival = int(val)
    except (TypeError, ValueError):
        return 1
    return ival if 1 <= ival <= 7 else 1


def _is_high_contrast(widget: QWidget) -> bool:
    return designTokens.resolveMaterialMode(widget) == MaterialMode.HIGH_CONTRAST


def _date_key(date: QDate) -> Tuple[int, int, int]:
    return (date.year(), date.month(), date.day())


class _DateConstraintMixin:
    """Shared disabled-date, min/max, weekday, range, and predicate rules."""

    def _init_constraints(self):
        self._minDate = QDate()
        self._maxDate = QDate()
        self._disabledDates: Set[Tuple[int, int, int]] = set()
        self._disabledRanges: list = []  # List[Tuple[QDate, QDate]]
        self._disabledWeekdays: Set[int] = set()  # Qt dayOfWeek: 1=Mon..7=Sun
        self._dateValidator: Optional[DatePredicate] = None
        self._markedDates: Set[Tuple[int, int, int]] = set()

    def minimumDate(self) -> QDate:
        """Return the minimum selectable date."""
        return QDate(self._minDate)

    def setMinimumDate(self, date: QDate):
        """Set the minimum selectable date (invalid QDate clears limit)."""
        self._minDate = QDate(date) if date is not None and date.isValid() else QDate()
        self._onConstraintsChanged()

    def maximumDate(self) -> QDate:
        """Return the maximum selectable date."""
        return QDate(self._maxDate)

    def setMaximumDate(self, date: QDate):
        """Set the maximum selectable date (invalid QDate clears limit)."""
        self._maxDate = QDate(date) if date is not None and date.isValid() else QDate()
        self._onConstraintsChanged()

    def setDateRange(self, min_date: QDate, max_date: QDate):
        """Set both minimum and maximum selectable dates."""
        self._minDate = QDate(min_date) if min_date and min_date.isValid() else QDate()
        self._maxDate = QDate(max_date) if max_date and max_date.isValid() else QDate()
        self._onConstraintsChanged()

    def disabledDates(self) -> Set[QDate]:
        """Return the set of explicitly disabled dates."""
        return {QDate(y, m, d) for (y, m, d) in self._disabledDates}

    def setDisabledDates(self, dates: Iterable[QDate]):
        """Replace the set of explicitly disabled dates."""
        self._disabledDates = {_date_key(d) for d in (dates or []) if d and d.isValid()}
        self._onConstraintsChanged()

    def addDisabledDate(self, date: QDate):
        """Disable a single date."""
        if date and date.isValid():
            self._disabledDates.add(_date_key(date))
            self._onConstraintsChanged()

    def removeDisabledDate(self, date: QDate):
        """Re-enable a previously disabled date."""
        if date and date.isValid():
            self._disabledDates.discard(_date_key(date))
            self._onConstraintsChanged()

    def addDisabledDateRange(self, start: QDate, end: QDate):
        """Disable all dates between `start` and `end` (inclusive)."""
        if start and start.isValid() and end and end.isValid():
            if start > end:
                start, end = end, start
            self._disabledRanges.append((QDate(start), QDate(end)))
            self._onConstraintsChanged()

    def clearDisabledDateRanges(self):
        """Clear all disabled date ranges."""
        self._disabledRanges.clear()
        self._onConstraintsChanged()

    def disabledWeekdays(self) -> Set[int]:
        """Return disabled weekdays using Qt numbering (1=Monday .. 7=Sunday)."""
        return set(self._disabledWeekdays)

    def setDisabledWeekdays(self, weekdays: Iterable[int]):
        """Disable specified weekdays (1=Monday .. 7=Sunday)."""
        self._disabledWeekdays = {int(w) for w in (weekdays or []) if 1 <= int(w) <= 7}
        self._onConstraintsChanged()

    def setDateValidator(self, validator: Optional[DatePredicate]):
        """Set a custom callable `(QDate) -> bool` returning True if selectable."""
        self._dateValidator = validator
        self._onConstraintsChanged()

    def setMarkedDates(self, dates: Iterable[QDate]):
        """Mark dates with a subtle accent dot indicator."""
        self._markedDates = {_date_key(d) for d in (dates or []) if d and d.isValid()}
        self._onConstraintsChanged()

    def markedDates(self) -> Set[QDate]:
        """Return the set of marked dates."""
        return {QDate(y, m, d) for (y, m, d) in self._markedDates}

    def isDateDisabled(self, date: QDate) -> bool:
        """Return True if `date` is invalid or disabled by any configured rule."""
        if date is None or not date.isValid():
            return True
        if self._minDate.isValid() and date < self._minDate:
            return True
        if self._maxDate.isValid() and date > self._maxDate:
            return True
        if _date_key(date) in self._disabledDates:
            return True
        if date.dayOfWeek() in self._disabledWeekdays:
            return True
        for s, e in self._disabledRanges:
            if s <= date <= e:
                return True
        if self._dateValidator is not None and not bool(self._dateValidator(QDate(date))):
            return True
        return False

    def _refreshPopupConstraints(self):
        from shiboken6 import isValid

        popup = self._popup
        if popup is None or not isValid(popup):
            return
        # A partially chosen range can become invalid even when the last
        # committed value is still allowed. Never pair it with the next click.
        if any(d.isValid() and self.isDateDisabled(d)
               for d in (popup._pendingStart, popup._pendingEnd)):
            popup._pendingStart = QDate()
            popup._pendingEnd = QDate()
            popup.grid.setRange(QDate(), QDate())
        selected = popup.grid.selectedDate()
        if selected.isValid() and self.isDateDisabled(selected):
            popup.grid.setSelectedDate(QDate())
        popup.grid.setMarkedKeys(self._markedDates)


class _MonthCalendarGrid(QWidget):
    """Fast, theme-reactive 7x6 calendar grid supporting disabled dates and range bands."""

    dateClicked = Signal(QDate)
    dateHovered = Signal(QDate)
    displayMonthChanged = Signal(int, int)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._displayYear = QDate.currentDate().year()
        self._displayMonth = QDate.currentDate().month()
        self._selectedDate = QDate()
        self._focusedDate = QDate()
        self._rangeStart = QDate()
        self._rangeEnd = QDate()
        self._hoverDate = QDate()
        self._rangeMode = False
        self._isDisabledFn: Optional[DatePredicate] = None
        self._markedKeys: Set[Tuple[int, int, int]] = set()
        self._explicitAccessibleName = False
        self._weekDays: List[str] = []
        self._firstDow = 1
        self._cellW = 40
        self._cellH = 38
        self._headerH = 26

        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self._refreshLocale()
        self._applyMetrics()
        subscribe_material_surface(self, self._onTokensChanged)

    def setAccessibleName(self, name: str):
        self._explicitAccessibleName = True
        super().setAccessibleName(name)

    def _onTokensChanged(self):
        self._applyMetrics()
        self.update()

    def _applyMetrics(self):
        control_h = int(designMetric("controlHeight", self, 32))
        if control_h <= 28:
            cell_w, cell_h, header_h = 38, 30, 24
        elif control_h <= 34:
            cell_w, cell_h, header_h = 40, 38, 26
        else:
            cell_w, cell_h, header_h = 46, 44, 30

        fm = QFontMetrics(getFont(11))
        if self._weekDays:
            max_header = max(fm.horizontalAdvance(name) for name in self._weekDays)
            cell_w = max(cell_w, max_header + 6)

        changed = (cell_w, cell_h, header_h) != (self._cellW, self._cellH, self._headerH)
        self._cellW = cell_w
        self._cellH = cell_h
        self._headerH = header_h
        target_size = QSize(self._cellW * 7 + 8, self._headerH + self._cellH * 6 + 6)
        if self.size() != target_size or changed:
            self.setFixedSize(target_size)
            self.updateGeometry()

    def _refreshLocale(self):
        loc = self.locale()
        self._firstDow = _first_day_of_week(loc)
        ordered = [((self._firstDow - 1 + i) % 7) + 1 for i in range(7)]
        self._weekDays = [loc.standaloneDayName(d, QLocale.ShortFormat) for d in ordered]
        self._applyMetrics()
        self._updateAccessibleName()
        self.update()

    def _updateAccessibleName(self):
        if self._explicitAccessibleName:
            return
        loc = self.locale()
        d = self.displayDate()
        month_name = QCalendar().monthName(loc, d.month(), d.year())
        focus = self._currentFocusDate()
        if focus.isValid():
            detail = loc.toString(focus, QLocale.LongFormat)
            sep = "，" if loc.language() == QLocale.Chinese else ", "
            text = f"{month_name} {d.year()}{sep}{detail}"
        else:
            text = f"{month_name} {d.year()}"
        super().setAccessibleName(text)

    def changeEvent(self, event):
        if event.type() == QEvent.LocaleChange and hasattr(self, "_weekDays"):
            self._refreshLocale()
        super().changeEvent(event)

    def setDisplayMonth(self, year: int, month: int):
        if not QDate(year, month, 1).isValid():
            return
        changed = (self._displayYear, self._displayMonth) != (year, month)
        self._displayYear = year
        self._displayMonth = month
        self._syncFocusToDisplayMonth()
        self._updateAccessibleName()
        if changed:
            self.displayMonthChanged.emit(year, month)
        self.update()

    def displayDate(self) -> QDate:
        return QDate(self._displayYear, self._displayMonth, 1)

    def selectedDate(self) -> QDate:
        return QDate(self._selectedDate)

    def setSelectedDate(self, date: QDate):
        if date and date.isValid():
            self._selectedDate = QDate(date)
            self._focusedDate = QDate(date)
        else:
            self._selectedDate = QDate()
            self._focusedDate = QDate()
        self._updateAccessibleName()
        self.update()

    def focusedDate(self) -> QDate:
        return QDate(self._focusedDate)

    def setFocusedDate(self, date: QDate, sync_month: bool = False):
        self._focusedDate = QDate(date) if date and date.isValid() else QDate()
        if sync_month and self._focusedDate.isValid():
            self.setDisplayMonth(self._focusedDate.year(), self._focusedDate.month())
        else:
            self._updateAccessibleName()
            self.update()

    def _currentFocusDate(self) -> QDate:
        if self._focusedDate.isValid():
            return QDate(self._focusedDate)
        if not self._rangeMode and self._selectedDate.isValid():
            return QDate(self._selectedDate)
        if self._rangeMode and self._rangeStart.isValid():
            return QDate(self._rangeStart)
        return QDate(self._displayYear, self._displayMonth, 1)

    def _syncFocusToDisplayMonth(self):
        # Browsing months moves the keyboard cursor without committing a date.
        month = self.displayDate()
        selected = self._rangeStart if self._rangeMode else self._selectedDate
        for anchor in (self._focusedDate, selected):
            if anchor.isValid() and (anchor.year(), anchor.month()) == (month.year(), month.month()):
                self._focusedDate = QDate(anchor)
                return
        anchor = self._focusedDate if self._focusedDate.isValid() else selected
        if anchor.isValid():
            self._focusedDate = month.addDays(min(anchor.day(), month.daysInMonth()) - 1)

    def setRange(self, start: QDate, end: QDate):
        self._rangeStart = QDate(start) if start and start.isValid() else QDate()
        self._rangeEnd = QDate(end) if end and end.isValid() else QDate()
        self.update()

    def setRangeMode(self, enabled: bool):
        self._rangeMode = bool(enabled)
        self.update()

    def setDisabledChecker(self, fn: Optional[DatePredicate]):
        self._isDisabledFn = fn
        self.update()

    def setMarkedKeys(self, keys: Set[Tuple[int, int, int]]):
        self._markedKeys = set(keys)
        self.update()

    def _firstGridDate(self) -> QDate:
        first = QDate(self._displayYear, self._displayMonth, 1)
        offset = (first.dayOfWeek() - self._firstDow) % 7
        return first.addDays(-offset)

    def cellRect(self, row: int, col: int) -> QRectF:
        return QRectF(4 + col * self._cellW, self._headerH + row * self._cellH, self._cellW, self._cellH)

    def dateAtPos(self, pos: QPoint) -> QDate:
        col = int((pos.x() - 4) // self._cellW)
        row = int((pos.y() - self._headerH) // self._cellH)
        if not (0 <= col < 7 and 0 <= row < 6):
            return QDate()
        return self._firstGridDate().addDays(row * 7 + col)

    def isDateDisabled(self, date: QDate) -> bool:
        if not date.isValid():
            return True
        return bool(self._isDisabledFn(date)) if self._isDisabledFn else False

    def _effectiveRange(self) -> Tuple[QDate, QDate]:
        s = self._rangeStart
        e = self._rangeEnd
        if self._rangeMode and s.isValid() and not e.isValid() and self._hoverDate.isValid():
            e = self._hoverDate
        if s.isValid() and e.isValid() and s > e:
            s, e = e, s
        return s, e

    def mouseMoveEvent(self, event: QMouseEvent):
        d = self.dateAtPos(event.position().toPoint())
        if d != self._hoverDate:
            self._hoverDate = d
            self.update()
            if d.isValid():
                self.dateHovered.emit(d)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self._hoverDate.isValid():
            self._hoverDate = QDate()
            self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            d = self.dateAtPos(event.position().toPoint())
            if d.isValid() and not self.isDateDisabled(d):
                self.dateClicked.emit(d)
                event.accept()
                return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        current = self._currentFocusDate()
        delta = {
            Qt.Key_Left: -1,
            Qt.Key_Right: 1,
            Qt.Key_Up: -7,
            Qt.Key_Down: 7,
        }.get(event.key())
        if delta is not None:
            candidate = current.addDays(delta)
            if candidate.isValid() and not self.isDateDisabled(candidate):
                self._focusedDate = candidate
                if not self._rangeMode:
                    self._selectedDate = candidate
                self.setDisplayMonth(candidate.year(), candidate.month())
            event.accept()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            if current.isValid() and not self.isDateDisabled(current):
                self.dateClicked.emit(current)
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)

        fg_primary = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        fg_secondary = semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)
        fg_disabled = semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
        accent = semanticColor(SemanticColor.ACCENT, widget=self)
        on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self)
        focus_ring = semanticColor(SemanticColor.FOCUS_RING, widget=self)
        ring_width = float(designMetric("focusRingWidth", self, 2))
        hover_bg = semanticColor(SemanticColor.BG_HOVER, widget=self)
        surface = semanticColor(SemanticColor.BG_SURFACE, widget=self)
        band_bg = blendColors(surface, accent, 0.20)

        # Weekday headers
        painter.setFont(getFont(11))
        painter.setPen(fg_secondary)
        for col, name in enumerate(self._weekDays):
            r = QRectF(4 + col * self._cellW, 0, self._cellW, self._headerH)
            painter.drawText(r, Qt.AlignCenter, name)

        today = QDate.currentDate()
        first = self._firstGridDate()
        r_start, r_end = self._effectiveRange()
        has_band = self._rangeMode and r_start.isValid() and r_end.isValid()

        painter.setFont(getFont(12))
        for idx in range(42):
            row, col = divmod(idx, 7)
            date = first.addDays(idx)
            rect = self.cellRect(row, col)
            in_month = date.month() == self._displayMonth
            disabled = self.isDateDisabled(date)
            is_today = date == today
            is_hovered = date == self._hoverDate and not disabled
            is_single_sel = (not self._rangeMode) and self._selectedDate.isValid() and date == self._selectedDate
            is_start = self._rangeMode and r_start.isValid() and date == r_start
            is_end = self._rangeMode and r_end.isValid() and date == r_end
            in_range = has_band and (r_start < date < r_end)

            # Continuous range band
            if has_band and (in_range or is_start or is_end) and r_start != r_end:
                band = rect.adjusted(0, 4, 0, -4)
                if is_start:
                    band = band.adjusted(rect.width() / 2.0 - 4, 0, 0, 0)
                elif is_end:
                    band = band.adjusted(0, 0, -(rect.width() / 2.0 - 4), 0)
                painter.setPen(Qt.NoPen)
                painter.setBrush(band_bg)
                painter.drawRect(band)

            circle = rect.adjusted(3, 2, -3, -2)
            side = min(circle.width(), circle.height())
            circle = QRectF(
                rect.center().x() - side / 2.0,
                rect.center().y() - side / 2.0,
                side,
                side,
            )

            if is_single_sel or is_start or is_end:
                painter.setPen(Qt.NoPen)
                painter.setBrush(accent)
                painter.drawEllipse(circle)
                text_color = on_accent
            else:
                if is_hovered:
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(hover_bg)
                    painter.drawEllipse(circle)
                if is_today:
                    painter.setPen(QPen(accent, 1.2))
                    painter.setBrush(Qt.NoBrush)
                    painter.drawEllipse(circle)
                if disabled:
                    text_color = fg_disabled
                elif in_month:
                    text_color = fg_primary
                else:
                    text_color = fg_secondary

            painter.setPen(text_color)
            painter.drawText(rect, Qt.AlignCenter, str(date.day()))

            if self.hasFocus() and self._focusedDate.isValid() and date == self._focusedDate:
                selected_cell = is_single_sel or is_start or is_end
                ring_color = fg_disabled if disabled else (on_accent if selected_cell else focus_ring)
                painter.setPen(QPen(ring_color, ring_width))
                painter.setBrush(Qt.NoBrush)
                ring = circle.adjusted(1.5, 1.5, -1.5, -1.5) if selected_cell else circle
                painter.drawEllipse(ring)

            # Strike-through subtle line for explicitly disabled dates
            if disabled and in_month:
                painter.save()
                pen = QPen(fg_disabled, 1.0)
                painter.setPen(pen)
                cx, cy = rect.center().x(), rect.center().y()
                painter.drawLine(QPoint(int(cx - 7), int(cy)), QPoint(int(cx + 7), int(cy)))
                painter.restore()

            # Marked indicator dot
            if _date_key(date) in self._markedKeys:
                dot_color = on_accent if (is_single_sel or is_start or is_end) else accent
                painter.setPen(Qt.NoPen)
                painter.setBrush(dot_color)
                painter.drawEllipse(QRectF(rect.center().x() - 2, rect.bottom() - 7, 4, 4))


class _FluentCalendarPopup(QWidget):
    """Lightweight themed popup container hosting a _MonthCalendarGrid."""

    dateSelected = Signal(QDate)
    rangeSelected = Signal(QDate, QDate)
    resetted = Signal()

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        range_mode: bool = False,
        reset_enabled: bool = True,
        show_time: bool = False,
        show_seconds: bool = False,
    ):
        super().__init__(parent)
        self._rangeMode = range_mode
        self._showTime = show_time
        self._showSeconds = show_seconds
        self._pendingStart = QDate()
        self._pendingEnd = QDate()

        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        if parent is not None:
            self.setLocale(parent.locale())

        self._rootLayout = QVBoxLayout(self)
        self._rootLayout.setContentsMargins(10, 10, 10, 10)
        self._rootLayout.setSpacing(6)

        # Header row: month title + prev/next + optional reset
        self._headerLayout = QHBoxLayout()
        self._headerLayout.setSpacing(4)
        self.titleLabel = BodyLabel("", self)
        f = getFont(13)
        f.setBold(True)
        self.titleLabel.setFont(f)
        self._headerLayout.addWidget(self.titleLabel, 1)

        self.resetButton = TransparentToolButton(FIF.SYNC, self)
        self.resetButton.setFixedSize(28, 28)
        self.resetButton.setVisible(reset_enabled)
        self.resetButton.clicked.connect(self._onReset)
        self._headerLayout.addWidget(self.resetButton)

        self.prevButton = TransparentToolButton(FIF.CARE_LEFT_SOLID, self)
        self.prevButton.setFixedSize(28, 28)
        self.prevButton.clicked.connect(lambda: self._shiftMonth(-1))
        self._headerLayout.addWidget(self.prevButton)

        self.nextButton = TransparentToolButton(FIF.CARE_RIGHT_SOLID, self)
        self.nextButton.setFixedSize(28, 28)
        self.nextButton.clicked.connect(lambda: self._shiftMonth(1))
        self._headerLayout.addWidget(self.nextButton)

        self._rootLayout.addLayout(self._headerLayout)

        self.grid = _MonthCalendarGrid(self)
        self.grid.setRangeMode(range_mode)
        self.grid.dateClicked.connect(self._onGridDateClicked)
        self.grid.displayMonthChanged.connect(self._updateHeader)
        self._rootLayout.addWidget(self.grid)

        if self._showTime:
            time_row = QHBoxLayout()
            time_row.setSpacing(6)
            self._timeLabel = BodyLabel("", self)
            time_row.addWidget(self._timeLabel)

            self.hourSpin = QSpinBox(self)
            self.hourSpin.setRange(0, 23)
            self.hourSpin.setWrapping(True)
            self.hourSpin.setFixedWidth(54)
            time_row.addWidget(self.hourSpin)

            time_row.addWidget(BodyLabel(":", self))

            self.minuteSpin = QSpinBox(self)
            self.minuteSpin.setRange(0, 59)
            self.minuteSpin.setWrapping(True)
            self.minuteSpin.setFixedWidth(54)
            time_row.addWidget(self.minuteSpin)

            self._secColon = BodyLabel(":", self)
            self.secondSpin = QSpinBox(self)
            self.secondSpin.setRange(0, 59)
            self.secondSpin.setWrapping(True)
            self.secondSpin.setFixedWidth(54)
            self._secColon.setVisible(show_seconds)
            self.secondSpin.setVisible(show_seconds)
            time_row.addWidget(self._secColon)
            time_row.addWidget(self.secondSpin)
            time_row.addStretch(1)
            self._rootLayout.addLayout(time_row)

            btn_row = QHBoxLayout()
            btn_row.addStretch(1)
            self.cancelButton = PushButton("", self)
            self.cancelButton.clicked.connect(self.close)
            self.confirmButton = PrimaryPushButton("", self)
            self.confirmButton.clicked.connect(self._onConfirmDateTime)
            btn_row.addWidget(self.cancelButton)
            btn_row.addWidget(self.confirmButton)
            self._rootLayout.addLayout(btn_row)
        else:
            self._timeLabel = None
            self.hourSpin = None
            self.minuteSpin = None
            self.secondSpin = None
            self._secColon = None
            self.confirmButton = None
            self.cancelButton = None

        self._refreshLocale()
        self._applyMetrics()
        subscribe_material_surface(self, self._onTokensChanged)

    def _onTokensChanged(self):
        self._applyMetrics()
        self.update()

    def _applyMetrics(self):
        control_h = int(designMetric("controlHeight", self, 32))
        spacing = int(designMetric("spacing", self, 8))
        pad = max(6, min(14, spacing + 2))
        btn_sz = max(24, min(36, control_h - 4))
        self._rootLayout.setContentsMargins(pad, pad, pad, pad)
        self._rootLayout.setSpacing(max(4, spacing - 2))
        self._headerLayout.setSpacing(max(2, spacing // 2))
        for btn in (self.resetButton, self.prevButton, self.nextButton):
            btn.setFixedSize(btn_sz, btn_sz)
        if self._showTime:
            spin_w = max(48, min(64, 54 + (control_h - 32)))
            bg = semanticColor(SemanticColor.BG_SURFACE, widget=self).name()
            fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self).name()
            border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self).name()
            focus = semanticColor(SemanticColor.FOCUS_RING, widget=self).name()
            radius = int(designMetric("controlRadius", self, 4))
            border_w = 2 if _is_high_contrast(self) else 1
            spin_qss = (
                f"QSpinBox {{ background: {bg}; color: {fg}; border: {border_w}px solid {border};"
                f" border-radius: {radius}px; padding: 2px 4px; min-height: {max(22, control_h - 8)}px; }}"
                f" QSpinBox:focus {{ border: 2px solid {focus}; }}"
            )
            for spin in (self.hourSpin, self.minuteSpin, self.secondSpin):
                spin.setFixedWidth(spin_w)
                spin.setStyleSheet(spin_qss)
        self.updateGeometry()

    def _refreshLocale(self):
        if self._rangeMode:
            self.setAccessibleName(_l10n(self, "Calendar range", "日历范围"))
        elif self._showTime:
            self.setAccessibleName(_l10n(self, "Date and time calendar", "日期时间日历"))
        else:
            self.setAccessibleName(_l10n(self, "Calendar", "日历"))

        reset_text = _l10n(self, "Reset", "重置")
        prev_text = _l10n(self, "Previous month", "上个月")
        next_text = _l10n(self, "Next month", "下个月")
        self.resetButton.setToolTip(reset_text)
        self.resetButton.setAccessibleName(reset_text)
        self.prevButton.setToolTip(prev_text)
        self.prevButton.setAccessibleName(prev_text)
        self.nextButton.setToolTip(next_text)
        self.nextButton.setAccessibleName(next_text)

        if self._showTime:
            self._timeLabel.setText(_l10n(self, "Time:", "时间："))
            self.hourSpin.setAccessibleName(_l10n(self, "Hour", "小时"))
            self.minuteSpin.setAccessibleName(_l10n(self, "Minute", "分钟"))
            self.secondSpin.setAccessibleName(_l10n(self, "Second", "秒"))
            cancel_text = _l10n(self, "Cancel", "取消")
            ok_text = _l10n(self, "OK", "确定")
            self.cancelButton.setText(cancel_text)
            self.cancelButton.setAccessibleName(cancel_text)
            self.confirmButton.setText(ok_text)
            self.confirmButton.setAccessibleName(ok_text)

        self._updateHeader()

    def _updateHeader(self):
        d = self.grid.displayDate()
        month_name = QCalendar().monthName(self.locale(), d.month(), d.year())
        self.titleLabel.setText(f"{month_name} {d.year()}")

    def _shiftMonth(self, delta: int):
        d = self.grid.displayDate().addMonths(delta)
        if d.isValid():
            self.grid.setDisplayMonth(d.year(), d.month())

    def setDisplayMonth(self, year: int, month: int):
        self.grid.setDisplayMonth(year, month)

    def changeEvent(self, event):
        if event.type() == QEvent.LocaleChange and hasattr(self, "grid") and hasattr(self, "titleLabel"):
            self._refreshLocale()
        super().changeEvent(event)

    def setTime(self, t: QTime):
        if not self._showTime or not t or not t.isValid():
            return
        self.hourSpin.setValue(t.hour())
        self.minuteSpin.setValue(t.minute())
        self.secondSpin.setValue(t.second())

    def currentTime(self) -> QTime:
        if not self._showTime:
            return QTime(0, 0, 0)
        s = self.secondSpin.value() if self._showSeconds else 0
        return QTime(self.hourSpin.value(), self.minuteSpin.value(), s)

    def setSecondVisible(self, visible: bool):
        self._showSeconds = bool(visible)
        if self._showTime:
            self._secColon.setVisible(self._showSeconds)
            self.secondSpin.setVisible(self._showSeconds)

    def _onReset(self):
        self._pendingStart = QDate()
        self._pendingEnd = QDate()
        self.grid.setSelectedDate(QDate())
        self.grid.setRange(QDate(), QDate())
        self.resetted.emit()
        self.close()

    def _onGridDateClicked(self, date: QDate):
        if not date or not date.isValid() or self.grid.isDateDisabled(date):
            return
        if self._rangeMode:
            if not self._pendingStart.isValid() or self._pendingEnd.isValid():
                self._pendingStart = QDate(date)
                self._pendingEnd = QDate()
                self.grid.setRange(self._pendingStart, QDate())
                self.grid.setFocusedDate(date, sync_month=True)
            else:
                start = self._pendingStart
                end = QDate(date)
                if end < start:
                    start, end = end, start
                self._pendingStart = start
                self._pendingEnd = end
                self.grid.setRange(start, end)
                self.grid.setFocusedDate(date, sync_month=True)
                self.rangeSelected.emit(start, end)
                self.close()
        else:
            self.grid.setSelectedDate(date)
            self.grid.setDisplayMonth(date.year(), date.month())
            self.dateSelected.emit(date)
            if not self._showTime:
                self.close()

    def _onConfirmDateTime(self):
        d = self.grid.selectedDate()
        if not d.isValid():
            d = QDate.currentDate()
        if self.grid.isDateDisabled(d):
            return
        self.dateSelected.emit(d)
        self.close()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Escape:
            self.close()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        radius = float(designMetric("overlayRadius", self, 8))
        bg = semanticColor(SemanticColor.BG_ELEVATED, widget=self)
        border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)
        border_w = 1.5 if _is_high_contrast(self) else 1.0
        inset = border_w / 2.0
        painter.setPen(QPen(border, border_w))
        painter.setBrush(bg)
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset), radius, radius)


class _PickerButtonBase(QPushButton):
    """Base Fluent button styling for date/range/datetime picker widgets."""

    def __init__(
        self,
        placeholder: str,
        icon,
        parent: Optional[QWidget] = None,
        *,
        placeholder_zh: str = "",
        accessible_label: str = "",
        accessible_label_zh: str = "",
    ):
        super().__init__(parent)
        self._placeholderSource = placeholder
        self._placeholderZh = placeholder_zh or placeholder
        self._accLabelSource = accessible_label or placeholder
        self._accLabelZh = accessible_label_zh or self._placeholderZh
        self._explicitAccessibleName = False
        self._placeholder = _l10n(self, self._placeholderSource, self._placeholderZh)
        self.setText(self._placeholder)
        self._icon = icon
        self._hasValue = False
        self._hovered = False
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumWidth(160)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(getFont(13))
        self._applyMetrics()
        self._updateAccessibleName()
        subscribe_material_surface(self, self._onTokensChanged)

    def setAccessibleName(self, name: str):
        self._explicitAccessibleName = True
        super().setAccessibleName(name)

    def _onTokensChanged(self):
        self._applyMetrics()
        self.update()

    def _applyMetrics(self):
        control_h = int(designMetric("controlHeight", self, 32))
        self.setMinimumHeight(control_h)
        self.updateGeometry()

    def _updateAccessibleName(self):
        if self._explicitAccessibleName:
            return
        label = _l10n(self, self._accLabelSource, self._accLabelZh)
        if self._hasValue and self.text():
            sep = "：" if self.locale().language() == QLocale.Chinese else ": "
            super().setAccessibleName(f"{label}{sep}{self.text()}")
        else:
            super().setAccessibleName(label)

    def _refreshLocale(self):
        self._placeholder = _l10n(self, self._placeholderSource, self._placeholderZh)
        if not self._hasValue:
            self.setText(self._placeholder)
        self._updateAccessibleName()

    def changeEvent(self, event):
        if event.type() == QEvent.LocaleChange and hasattr(self, "_placeholderSource"):
            self._refreshLocale()
        super().changeEvent(event)

    def _showPopup(self):
        if not self.isEnabled():
            return
        if self._popup is not None:
            self._popup.close()
        popup = self.createPopup()
        self._popup = popup
        popup.setAttribute(Qt.WA_DeleteOnClose)
        self_ref = weakref.ref(self)

        def _on_destroyed():
            owner = self_ref()
            if owner is not None:
                owner._popupDestroyed()

        popup.destroyed[()].connect(_on_destroyed)
        popup.adjustSize()
        screen = self.screen().availableGeometry()
        pos = self.mapToGlobal(QPoint(0, self.height() + 4))
        if pos.y() + popup.height() > screen.bottom() + 1:
            pos.setY(self.mapToGlobal(QPoint(0, -popup.height() - 4)).y())
        pos.setX(max(screen.left(), min(pos.x(), screen.right() + 1 - popup.width())))
        pos.setY(max(screen.top(), pos.y()))
        popup.move(pos)
        popup.show()
        popup.grid.setFocus(Qt.PopupFocusReason)

    def _popupDestroyed(self):
        from shiboken6 import isValid
        if self._popup is not None and not isValid(self._popup):
            self._popup = None

    def _setDisplay(self, text: str, has_value: bool):
        self._hasValue = bool(has_value)
        self.setText(text if has_value else self._placeholder)
        self._updateAccessibleName()
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        tw = fm.horizontalAdvance(self.text() or self._placeholder)
        control_h = int(designMetric("controlHeight", self, 32))
        return QSize(max(160, tw + 46), max(28, control_h))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        enabled = self.isEnabled()
        radius = float(designMetric("controlRadius", self, 5))
        border_w = 1.5 if _is_high_contrast(self) else 1.0
        inset = border_w / 2.0
        rect = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)

        if not enabled:
            bg = semanticColor(SemanticColor.BG_DISABLED, widget=self)
            border = semanticColor(SemanticColor.BORDER_DISABLED, widget=self)
        elif self.isDown():
            bg = semanticColor(SemanticColor.BG_PRESSED, widget=self)
            border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)
        elif self._hovered:
            bg = semanticColor(SemanticColor.BG_HOVER, widget=self)
            surface = semanticColor(SemanticColor.BG_SURFACE, widget=self)
            bg = blendColors(surface, bg, 0.5) if bg.alpha() < 255 else bg
            border = semanticColor(SemanticColor.BORDER_STRONG, widget=self)
        else:
            bg = semanticColor(SemanticColor.BG_SURFACE, widget=self)
            border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)

        painter.setPen(QPen(border, border_w))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        if self.hasFocus() and enabled:
            drawFocusRing(painter, QRectF(self.rect()), radius, self)

        if not enabled:
            fg = semanticColor(SemanticColor.TEXT_DISABLED, widget=self)
        elif self._hasValue:
            fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        else:
            fg = semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)

        painter.setFont(self.font())
        painter.setPen(fg)
        text_rect = QRectF(12, 0, max(0, self.width() - 40), self.height())
        elided = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, int(text_rect.width()))
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)

        icon_rect = QRectF(self.width() - 26, (self.height() - 14) / 2.0, 14, 14)
        paintIcon(self._icon, painter, icon_rect, color=fg, enabled=enabled)


class ProCalendarPicker(_PickerButtonBase, _DateConstraintMixin):
    """Advanced Fluent calendar picker supporting disabled dates, ranges, weekdays, and markers."""

    dateChanged = Signal(QDate)

    def __init__(self, parent: Optional[QWidget] = None):
        _PickerButtonBase.__init__(
            self,
            "Pick a date",
            FIF.CALENDAR,
            parent,
            placeholder_zh="选择日期",
            accessible_label="Date picker",
            accessible_label_zh="日期选择器",
        )
        _DateConstraintMixin._init_constraints(self)
        self._date = QDate()
        self._dateFormat: DateFormatType = Qt.DateFormat.ISODate
        self._isResetEnabled = True
        self._popup: Optional[_FluentCalendarPopup] = None
        self.clicked.connect(self._showPopup)

    def _refreshLocale(self):
        self._placeholder = _l10n(self, self._placeholderSource, self._placeholderZh)
        if hasattr(self, "_date") and self._date.isValid():
            self._setDisplay(_format_temporal(self.locale(), self._date, self._dateFormat), True)
        else:
            self._setDisplay("", False)

    def getDate(self) -> QDate:
        """Return the currently selected QDate."""
        return QDate(self._date)

    def date(self) -> QDate:
        """Return the currently selected QDate."""
        return QDate(self._date)

    def setDate(self, date: QDate) -> bool:
        """Select `date` if valid and not disabled. Returns True on success."""
        if date is None or not date.isValid():
            self.reset()
            return True
        if self.isDateDisabled(date):
            return False
        changed = date != self._date
        self._date = QDate(date)
        self._setDisplay(_format_temporal(self.locale(), self._date, self._dateFormat), True)
        if changed:
            self.dateChanged.emit(QDate(self._date))
        return True

    def reset(self):
        """Clear the selected date."""
        had = self._date.isValid()
        self._date = QDate()
        self._setDisplay("", False)
        if had:
            self.dateChanged.emit(QDate())

    def dateFormat(self) -> DateFormatType:
        """Return the active display format."""
        return self._dateFormat

    def setDateFormat(self, fmt: DateFormatType):
        """Set the display format (`Qt.DateFormat`, `QLocale.FormatType`, or format string)."""
        self._dateFormat = fmt
        if self._date.isValid():
            self._setDisplay(_format_temporal(self.locale(), self._date, self._dateFormat), True)

    def isResetEnabled(self) -> bool:
        """Return whether the reset button is visible in the popup."""
        return self._isResetEnabled

    def setResetEnabled(self, enabled: bool):
        """Set visibility of the reset button in the popup."""
        self._isResetEnabled = bool(enabled)

    def _onConstraintsChanged(self):
        had_invalidated = self._date.isValid() and self.isDateDisabled(self._date)
        if had_invalidated:
            self.reset()
        self._refreshPopupConstraints()

    def createPopup(self) -> _FluentCalendarPopup:
        """Create and configure the popup calendar widget."""
        popup = _FluentCalendarPopup(self, range_mode=False, reset_enabled=self._isResetEnabled)
        popup.grid.setDisabledChecker(self.isDateDisabled)
        popup.grid.setMarkedKeys(self._markedDates)
        if self._date.isValid():
            popup.grid.setSelectedDate(self._date)
            popup.setDisplayMonth(self._date.year(), self._date.month())
        popup.dateSelected.connect(self.setDate)
        popup.resetted.connect(self.reset)
        return popup




class RangeCalendarPicker(_PickerButtonBase, _DateConstraintMixin):
    """Fluent date-range picker with start/end selection, ordering, and range highlighting."""

    rangeChanged = Signal(QDate, QDate)
    startDateChanged = Signal(QDate)
    endDateChanged = Signal(QDate)

    def __init__(self, parent: Optional[QWidget] = None):
        _PickerButtonBase.__init__(
            self,
            "Pick a date range",
            FIF.CALENDAR,
            parent,
            placeholder_zh="选择日期范围",
            accessible_label="Date range picker",
            accessible_label_zh="日期范围选择器",
        )
        _DateConstraintMixin._init_constraints(self)
        self._startDate = QDate()
        self._endDate = QDate()
        self._dateFormat: DateFormatType = "yyyy-MM-dd"
        self._separator = " ~ "
        self._isResetEnabled = True
        self._popup: Optional[_FluentCalendarPopup] = None
        self.setMinimumWidth(220)
        self.clicked.connect(self._showPopup)

    def _refreshLocale(self):
        self._placeholder = _l10n(self, self._placeholderSource, self._placeholderZh)
        if hasattr(self, "_startDate") and hasattr(self, "_endDate"):
            self._refreshText()
        else:
            self._setDisplay("", False)

    def startDate(self) -> QDate:
        """Return the selected start date."""
        return QDate(self._startDate)

    def endDate(self) -> QDate:
        """Return the selected end date."""
        return QDate(self._endDate)

    def dateRange(self) -> Tuple[QDate, QDate]:
        """Return `(startDate, endDate)`."""
        return QDate(self._startDate), QDate(self._endDate)

    def setDateRangeValues(self, start: QDate, end: QDate) -> bool:
        """Select a start and end date (auto-swaps if `end < start`). Returns True on success."""
        if (start is None or not start.isValid()) and (end is None or not end.isValid()):
            self.reset()
            return True
        if not start or not start.isValid() or not end or not end.isValid():
            return False
        if start > end:
            start, end = end, start
        if self.isDateDisabled(start) or self.isDateDisabled(end):
            return False
        start_changed = start != self._startDate
        end_changed = end != self._endDate
        self._startDate = QDate(start)
        self._endDate = QDate(end)
        self._refreshText()
        if start_changed:
            self.startDateChanged.emit(QDate(self._startDate))
        if end_changed:
            self.endDateChanged.emit(QDate(self._endDate))
        if start_changed or end_changed:
            self.rangeChanged.emit(QDate(self._startDate), QDate(self._endDate))
        return True

    def _refreshText(self):
        if self._startDate.isValid() and self._endDate.isValid():
            loc = self.locale()
            start_text = _format_temporal(loc, self._startDate, self._dateFormat)
            end_text = _format_temporal(loc, self._endDate, self._dateFormat)
            self._setDisplay(f"{start_text}{self._separator}{end_text}", True)
        else:
            self._setDisplay("", False)

    def reset(self):
        """Clear both start and end dates."""
        had = self._startDate.isValid() or self._endDate.isValid()
        self._startDate = QDate()
        self._endDate = QDate()
        self._refreshText()
        if had:
            self.startDateChanged.emit(QDate())
            self.endDateChanged.emit(QDate())
            self.rangeChanged.emit(QDate(), QDate())

    def dateFormat(self) -> DateFormatType:
        """Return display format for start/end dates."""
        return self._dateFormat

    def setDateFormat(self, fmt: DateFormatType):
        """Set display format for start/end dates."""
        self._dateFormat = fmt
        self._refreshText()

    def separator(self) -> str:
        """Return separator string shown between start and end dates."""
        return self._separator

    def setSeparator(self, sep: str):
        """Set separator string shown between start and end dates."""
        self._separator = str(sep)
        self._refreshText()

    def isResetEnabled(self) -> bool:
        """Return whether the reset button is visible in the popup."""
        return self._isResetEnabled

    def setResetEnabled(self, enabled: bool):
        """Set visibility of the reset button in the popup."""
        self._isResetEnabled = bool(enabled)

    def _onConstraintsChanged(self):
        had_invalidated = (
            (self._startDate.isValid() and self.isDateDisabled(self._startDate))
            or (self._endDate.isValid() and self.isDateDisabled(self._endDate))
        )
        if had_invalidated:
            self.reset()
        self._refreshPopupConstraints()

    def createPopup(self) -> _FluentCalendarPopup:
        """Create and configure the range calendar popup."""
        popup = _FluentCalendarPopup(self, range_mode=True, reset_enabled=self._isResetEnabled)
        popup.grid.setDisabledChecker(self.isDateDisabled)
        popup.grid.setMarkedKeys(self._markedDates)
        if self._startDate.isValid():
            popup.grid.setRange(self._startDate, self._endDate)
            popup.setDisplayMonth(self._startDate.year(), self._startDate.month())
            popup.grid.setFocusedDate(self._startDate)
            popup._pendingStart = QDate(self._startDate)
            popup._pendingEnd = QDate(self._endDate)
        popup.rangeSelected.connect(self.setDateRangeValues)
        popup.resetted.connect(self.reset)
        return popup




class CalendarTimePicker(_PickerButtonBase, _DateConstraintMixin):
    """Fluent combined date and time picker."""

    dateTimeChanged = Signal(QDateTime)
    dateChanged = Signal(QDate)
    timeChanged = Signal(QTime)

    def __init__(self, parent: Optional[QWidget] = None, *, show_seconds: bool = False):
        _PickerButtonBase.__init__(
            self,
            "Pick date & time",
            FIF.DATE_TIME,
            parent,
            placeholder_zh="选择日期时间",
            accessible_label="Date and time picker",
            accessible_label_zh="日期时间选择器",
        )
        _DateConstraintMixin._init_constraints(self)
        self._dateTime = QDateTime()
        self._showSeconds = bool(show_seconds)
        self._displayFormat: DateFormatType = "yyyy-MM-dd HH:mm:ss" if self._showSeconds else "yyyy-MM-dd HH:mm"
        self._isResetEnabled = True
        self._popup: Optional[_FluentCalendarPopup] = None
        self.setMinimumWidth(200)
        self.clicked.connect(self._showPopup)

    def _refreshLocale(self):
        self._placeholder = _l10n(self, self._placeholderSource, self._placeholderZh)
        if hasattr(self, "_dateTime") and self._dateTime.isValid():
            self._setDisplay(_format_temporal(self.locale(), self._dateTime, self._displayFormat), True)
        else:
            self._setDisplay("", False)

    def dateTime(self) -> QDateTime:
        """Return the currently selected QDateTime."""
        return QDateTime(self._dateTime)

    def getDateTime(self) -> QDateTime:
        """Return the currently selected QDateTime."""
        return QDateTime(self._dateTime)

    def date(self) -> QDate:
        """Return the date component of the selected QDateTime."""
        return self._dateTime.date() if self._dateTime.isValid() else QDate()

    def time(self) -> QTime:
        """Return the time component of the selected QDateTime."""
        return self._dateTime.time() if self._dateTime.isValid() else QTime()

    def setDateTime(self, dt: QDateTime) -> bool:
        """Set the selected QDateTime if its date is valid and not disabled."""
        if dt is None or not dt.isValid():
            self.reset()
            return True
        if self.isDateDisabled(dt.date()):
            return False
        t = dt.time()
        if not self._showSeconds:
            t = QTime(t.hour(), t.minute(), 0)
        normalized = QDateTime(dt.date(), t)
        prev = self._dateTime
        self._dateTime = normalized
        self._setDisplay(_format_temporal(self.locale(), normalized, self._displayFormat), True)

        if prev.date() != normalized.date():
            self.dateChanged.emit(normalized.date())
        if prev.time() != normalized.time():
            self.timeChanged.emit(normalized.time())
        if prev != normalized:
            self.dateTimeChanged.emit(QDateTime(normalized))
        return True

    def setDate(self, date: QDate) -> bool:
        """Update only the date component (defaults time to 00:00 if unset)."""
        if date is None or not date.isValid():
            self.reset()
            return True
        t = self._dateTime.time() if self._dateTime.isValid() else QTime(0, 0, 0)
        return self.setDateTime(QDateTime(date, t))

    def setTime(self, time: QTime) -> bool:
        """Update only the time component (defaults date to today if unset)."""
        if time is None or not time.isValid():
            return False
        d = self._dateTime.date() if self._dateTime.isValid() else QDate.currentDate()
        return self.setDateTime(QDateTime(d, time))

    def isSecondVisible(self) -> bool:
        """Return whether seconds are displayed and editable."""
        return self._showSeconds

    def setSecondVisible(self, visible: bool):
        """Show or hide the seconds component."""
        self._showSeconds = bool(visible)
        if self._displayFormat in ("yyyy-MM-dd HH:mm", "yyyy-MM-dd HH:mm:ss"):
            self._displayFormat = "yyyy-MM-dd HH:mm:ss" if self._showSeconds else "yyyy-MM-dd HH:mm"
        if self._dateTime.isValid():
            self._setDisplay(_format_temporal(self.locale(), self._dateTime, self._displayFormat), True)
        if self._popup is not None:
            self._popup.setSecondVisible(self._showSeconds)

    def displayFormat(self) -> DateFormatType:
        """Return the active display format string."""
        return self._displayFormat

    def setDisplayFormat(self, fmt: DateFormatType):
        """Set the display format (`Qt.DateFormat`, `QLocale.FormatType`, or format string)."""
        self._displayFormat = fmt if isinstance(fmt, (Qt.DateFormat, QLocale.FormatType)) else str(fmt)
        if self._dateTime.isValid():
            self._setDisplay(_format_temporal(self.locale(), self._dateTime, self._displayFormat), True)

    def isResetEnabled(self) -> bool:
        """Return whether the reset button is visible in the popup."""
        return self._isResetEnabled

    def setResetEnabled(self, enabled: bool):
        """Set visibility of the reset button in the popup."""
        self._isResetEnabled = bool(enabled)

    def reset(self):
        """Clear the selected date and time."""
        had = self._dateTime.isValid()
        self._dateTime = QDateTime()
        self._setDisplay("", False)
        if had:
            self.dateChanged.emit(QDate())
            self.timeChanged.emit(QTime())
            self.dateTimeChanged.emit(QDateTime())

    def _onConstraintsChanged(self):
        had_invalidated = self._dateTime.isValid() and self.isDateDisabled(self._dateTime.date())
        if had_invalidated:
            self.reset()
        self._refreshPopupConstraints()

    def createPopup(self) -> _FluentCalendarPopup:
        """Create and configure the combined date+time popup."""
        popup = _FluentCalendarPopup(
            self,
            range_mode=False,
            reset_enabled=self._isResetEnabled,
            show_time=True,
            show_seconds=self._showSeconds,
        )
        popup.grid.setDisabledChecker(self.isDateDisabled)
        popup.grid.setMarkedKeys(self._markedDates)
        if self._dateTime.isValid():
            popup.grid.setSelectedDate(self._dateTime.date())
            popup.setDisplayMonth(self._dateTime.date().year(), self._dateTime.date().month())
            popup.setTime(self._dateTime.time())
        else:
            now = QDateTime.currentDateTime()
            popup.grid.setSelectedDate(now.date())
            popup.setDisplayMonth(now.date().year(), now.date().month())
            popup.setTime(now.time())

        def _on_ok():
            d = popup.grid.selectedDate()
            if d.isValid() and not self.isDateDisabled(d):
                self.setDateTime(QDateTime(d, popup.currentTime()))
                popup.close()

        popup.confirmButton.clicked.disconnect()
        popup.confirmButton.clicked.connect(_on_ok)
        popup.resetted.connect(self.reset)
        return popup
