# coding:utf-8
"""M20 accessibility, localization, density, high-contrast, and narrow-reflow regressions for media widgets."""
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import (
    QCalendar,
    QDate,
    QDateTime,
    QLocale,
    QMimeData,
    QPoint,
    QPointF,
    QRect,
    Qt,
    QTime,
    QUrl,
)
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QFontMetrics
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSizePolicy, QWidget
from shiboken6 import isValid

from qfluentwidgets.common.config import Theme, qconfig
from qfluentwidgets.common.design_tokens import (
    DensityMode,
    MaterialMode,
    SemanticColor,
    designMetric,
    designTokens,
    semanticColor,
)
from qfluentwidgets.common.theme_a11y import audit_widget_accessibility, contrast_ratio
from qfluentwidgets.components.widgets._m3_utils import blendColors
from qfluentwidgets.components.widgets.media_calendar_pickers import (
    CalendarTimePicker,
    ProCalendarPicker,
    RangeCalendarPicker,
)
from qfluentwidgets.components.widgets.media_drop_widgets import (
    DropMultiFilesWidget,
    DropMultiFoldersWidget,
    DropSingleFileWidget,
    DropSingleFolderWidget,
)
from qfluentwidgets.components.widgets.media_waterfall_layout import WaterfallLayout


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush(app):
    app.sendPostedEvents()
    app.processEvents()


def _expected_weekdays(locale: QLocale):
    dow = locale.firstDayOfWeek()
    first = int(dow.value) if hasattr(dow, "value") else int(dow)
    ordered = [((first - 1 + i) % 7) + 1 for i in range(7)]
    return first, [locale.standaloneDayName(d, QLocale.ShortFormat) for d in ordered]


def _simulate_drop(widget, paths, action=Qt.CopyAction):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(p) for p in paths])
    pos = QPoint(widget.width() // 2, widget.height() // 2)
    enter = QDragEnterEvent(pos, action, mime, Qt.LeftButton, Qt.NoModifier)
    widget.dragEnterEvent(enter)
    drop = QDropEvent(QPointF(pos), action, mime, Qt.LeftButton, Qt.NoModifier)
    widget.dropEvent(drop)
    return enter, drop


def _images_differ(img_a, img_b) -> bool:
    if img_a.size() != img_b.size():
        return True
    return bytes(img_a.constBits()) != bytes(img_b.constBits())


class _WrappingCard(QWidget):
    """Simple height-for-width widget whose height grows as width narrows."""

    def __init__(self, area: int = 18000, parent=None):
        super().__init__(parent)
        self._area = area
        sp = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return max(30, int(round(self._area / max(40, width))))


class _TokenStateMixin:
    def _save_state(self):
        self._orig_theme = qconfig.get(qconfig.themeMode)
        self._orig_density = designTokens.density()
        self._orig_material = designTokens.materialMode()

    def _restore_state(self):
        qconfig.set(qconfig.themeMode, self._orig_theme)
        designTokens.setDensity(self._orig_density)
        designTokens.setMaterialMode(self._orig_material)
        _flush(self.app)


class TestM20CalendarPickers(unittest.TestCase, _TokenStateMixin):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()
        cls.en = QLocale(QLocale.English, QLocale.UnitedStates)
        cls.zh = QLocale(QLocale.Chinese, QLocale.China)

    def setUp(self):
        self._save_state()

    def tearDown(self):
        self._restore_state()

    def _open_popup(self, picker):
        picker.show()
        picker.click()
        _flush(self.app)
        self.assertIsNotNone(picker._popup)
        return picker._popup

    def _make_picker(self, cls, **kwargs):
        picker = cls(**kwargs)

        def _cleanup():
            popup = getattr(picker, "_popup", None)
            if popup is not None:
                from shiboken6 import isValid
                if isValid(popup):
                    popup.close()
            picker.close()
            _flush(self.app)

        self.addCleanup(_cleanup)
        return picker

    def test_locale_weekday_headings_and_aligned_grid_first_day(self):
        test_months = (
            (2026, 2),   # Feb 1 is Sunday
            (2026, 6),   # Jun 1 is Monday
            (2026, 4),   # Apr 1 is Wednesday
            (2026, 8),   # Aug 1 is Saturday
            (2024, 2),   # Leap Feb
        )
        for cls in (ProCalendarPicker, RangeCalendarPicker, CalendarTimePicker):
            for locale in (self.en, self.zh):
                expected_first, expected_days = _expected_weekdays(locale)
                picker = self._make_picker(cls)
                picker.setLocale(locale)
                popup = self._open_popup(picker)
                try:
                    self.assertEqual(popup.grid._weekDays, expected_days)
                    self.assertEqual(popup.grid._firstDow, expected_first)
                    for year, month in test_months:
                        with self.subTest(cls=cls.__name__, locale=locale.name(), ym=(year, month)):
                            popup.setDisplayMonth(year, month)
                            first_cell = popup.grid._firstGridDate()
                            self.assertEqual(first_cell.dayOfWeek(), expected_first)
                            first_of_month = QDate(year, month, 1)
                            expected_col = (first_of_month.dayOfWeek() - expected_first) % 7
                            self.assertEqual(first_cell.addDays(expected_col), first_of_month)
                            # Verify rendered hit-test matches grid cell center
                            center = popup.grid.cellRect(0, expected_col).center().toPoint()
                            self.assertEqual(popup.grid.dateAtPos(center), first_of_month)
                            # Month title matches locale
                            expected_title = f"{QCalendar().monthName(locale, month, year)} {year}"
                            self.assertEqual(popup.titleLabel.text(), expected_title)
                            # Weekday headers never exceed cell width
                            fm = QFontMetrics(popup.grid.font())
                            for h in popup.grid._weekDays:
                                self.assertLessEqual(fm.horizontalAdvance(h), popup.grid._cellW + 2)
                finally:
                    popup.close()
                    _flush(self.app)

    def test_dynamic_locale_switch_updates_grid_actions_and_a11y(self):
        picker = self._make_picker(CalendarTimePicker, show_seconds=True)
        picker.setLocale(self.en)
        picker.setDateTime(QDateTime(QDate(2026, 12, 31), QTime(9, 15, 30)))

        popup = self._open_popup(picker)
        try:
            en_first, en_days = _expected_weekdays(self.en)
            zh_first, zh_days = _expected_weekdays(self.zh)
            self.assertEqual(popup.grid._weekDays, en_days)
            self.assertEqual(popup.grid._firstGridDate().dayOfWeek(), en_first)
            self.assertEqual(popup.prevButton.accessibleName(), "Previous month")
            self.assertEqual(popup.nextButton.accessibleName(), "Next month")
            self.assertEqual(popup.resetButton.accessibleName(), "Reset")
            self.assertEqual(popup.confirmButton.text(), "OK")
            self.assertEqual(popup.cancelButton.text(), "Cancel")
            self.assertEqual(popup.hourSpin.accessibleName(), "Hour")
            self.assertEqual(popup.minuteSpin.accessibleName(), "Minute")
            self.assertEqual(popup.secondSpin.accessibleName(), "Second")
            self.assertIn("December", popup.grid.accessibleName())

            # No accessibility warnings inside popup
            issues = audit_widget_accessibility(popup)
            self.assertEqual([i for i in issues if i.severity == "warning"], [])

            # Switch to zh_CN dynamically
            popup.setLocale(self.zh)
            _flush(self.app)
            self.assertEqual(popup.grid._weekDays, zh_days)
            self.assertEqual(popup.grid._firstGridDate().dayOfWeek(), zh_first)
            self.assertEqual(popup.prevButton.accessibleName(), "上个月")
            self.assertEqual(popup.nextButton.accessibleName(), "下个月")
            self.assertEqual(popup.resetButton.accessibleName(), "重置")
            self.assertEqual(popup.confirmButton.text(), "确定")
            self.assertEqual(popup.cancelButton.text(), "取消")
            self.assertEqual(popup.hourSpin.accessibleName(), "小时")
            self.assertEqual(popup.minuteSpin.accessibleName(), "分钟")
            self.assertEqual(popup.secondSpin.accessibleName(), "秒")
            self.assertIn("十二月", popup.titleLabel.text())
            self.assertIn("十二月", popup.grid.accessibleName())
            self.assertEqual([i for i in audit_widget_accessibility(popup) if i.severity == "warning"], [])

            # Keyboard move updates grid accessible name
            QTest.keyClick(popup.grid, Qt.Key_Right)
            _flush(self.app)
            self.assertIn("2027", popup.grid.accessibleName())
        finally:
            popup.close()
            _flush(self.app)

    def test_explicit_user_date_formats_and_locale_placeholders(self):
        # ProCalendarPicker: explicit ISO, custom string, QLocale.ShortFormat
        pro = self._make_picker(ProCalendarPicker)
        pro.setLocale(self.en)
        self.assertEqual(pro.text(), "Pick a date")
        self.assertEqual(pro.accessibleName(), "Date picker")

        pro.setLocale(self.zh)
        self.assertEqual(pro.text(), "选择日期")
        self.assertEqual(pro.accessibleName(), "日期选择器")

        d = QDate(2026, 12, 31)
        pro.setDate(d)
        self.assertEqual(pro.text(), "2026-12-31")  # Default ISODate preserved
        self.assertIn("2026-12-31", pro.accessibleName())

        pro.setDateFormat("dd/MM/yyyy")
        self.assertEqual(pro.text(), "31/12/2026")
        pro.setLocale(self.en)
        self.assertEqual(pro.text(), "31/12/2026")  # Explicit pattern respected

        pro.setDateFormat("ddd, MMM d, yyyy")
        self.assertEqual(pro.text(), self.en.toString(d, "ddd, MMM d, yyyy"))
        pro.setLocale(self.zh)
        self.assertEqual(pro.text(), self.zh.toString(d, "ddd, MMM d, yyyy"))

        pro.setDateFormat(QLocale.ShortFormat)
        self.assertEqual(pro.text(), self.zh.toString(d, QLocale.ShortFormat))
        pro.setLocale(self.en)
        self.assertEqual(pro.text(), self.en.toString(d, QLocale.ShortFormat))

        # Explicit accessibleName preserved across locale change
        pro.setAccessibleName("Launch Date")
        pro.setLocale(self.zh)
        self.assertEqual(pro.accessibleName(), "Launch Date")

        # RangeCalendarPicker respects explicit format
        rng = self._make_picker(RangeCalendarPicker)
        rng.setLocale(self.zh)
        self.assertEqual(rng.text(), "选择日期范围")
        rng.setDateFormat("yyyy/MM/dd")
        rng.setDateRangeValues(QDate(2026, 3, 1), QDate(2026, 3, 5))
        self.assertEqual(rng.text(), "2026/03/01 ~ 2026/03/05")
        rng.setLocale(self.en)
        self.assertEqual(rng.text(), "2026/03/01 ~ 2026/03/05")

        # CalendarTimePicker respects explicit format
        dtp = self._make_picker(CalendarTimePicker, show_seconds=True)
        dtp.setLocale(self.zh)
        self.assertEqual(dtp.text(), "选择日期时间")
        dtp.setDisplayFormat("yyyy/MM/dd HH:mm:ss")
        dtp.setDateTime(QDateTime(QDate(2026, 5, 8), QTime(14, 35, 22)))
        self.assertEqual(dtp.text(), "2026/05/08 14:35:22")
        dtp.setLocale(self.en)
        self.assertEqual(dtp.text(), "2026/05/08 14:35:22")

    def test_m18_constraints_keyboard_and_popup_matrix(self):
        # Verify theme x density x high-contrast matrix and M18 constraint behavior
        heights = {}
        grid_heights = {}
        for density in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            designTokens.setDensity(density)
            for theme in (Theme.LIGHT, Theme.DARK):
                qconfig.set(qconfig.themeMode, theme)
                for mode in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                    designTokens.setMaterialMode(mode)
                    picker = self._make_picker(ProCalendarPicker)
                    picker.setLocale(self.zh if theme == Theme.DARK else self.en)
                    picker.setDate(QDate(2026, 12, 24))
                    picker.addDisabledDate(QDate(2026, 12, 25))
                    picker.setMarkedDates([QDate(2026, 12, 26)])
                    picker.show()
                    _flush(self.app)
                    heights[density] = picker.minimumHeight()
                    self.assertFalse(picker.grab().isNull())

                    popup = self._open_popup(picker)
                    try:
                        grid_heights[density] = popup.grid.height()
                        self.assertFalse(popup.grab().isNull())
                        # Disabled date cannot be navigated onto via Right arrow
                        QTest.keyClick(popup.grid, Qt.Key_Right)
                        self.assertEqual(popup.grid.focusedDate(), QDate(2026, 12, 24))
                        # Escape keeps selection unchanged
                        QTest.keyClick(popup.grid, Qt.Key_Escape)
                        _flush(self.app)
                        self.assertEqual(picker.date(), QDate(2026, 12, 24))
                    finally:
                        if isValid(popup):
                            popup.close()
                        if isValid(picker):
                            picker.close()
                        _flush(self.app)

                    # Contrast audit on calendar semantic tokens
                    surf = semanticColor(SemanticColor.BG_SURFACE, theme)
                    elev = semanticColor(SemanticColor.BG_ELEVATED, theme)
                    fg_p = semanticColor(SemanticColor.TEXT_PRIMARY, theme)
                    fg_s = semanticColor(SemanticColor.TEXT_SECONDARY, theme)
                    accent = semanticColor(SemanticColor.ACCENT, theme)
                    on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, theme)
                    focus_ring = semanticColor(SemanticColor.FOCUS_RING, theme)
                    band_bg = blendColors(surf, accent, 0.20)
                    self.assertGreaterEqual(contrast_ratio(fg_p, surf), 4.5)
                    self.assertGreaterEqual(contrast_ratio(fg_p, elev), 4.5)
                    self.assertGreaterEqual(contrast_ratio(fg_s, surf), 4.5)
                    self.assertGreaterEqual(contrast_ratio(fg_p, band_bg), 4.5)
                    self.assertGreaterEqual(contrast_ratio(on_accent, accent), 3.0)
                    self.assertGreaterEqual(contrast_ratio(focus_ring, surf), 3.0)

        self.assertLess(heights[DensityMode.COMPACT], heights[DensityMode.STANDARD])
        self.assertLess(heights[DensityMode.STANDARD], heights[DensityMode.COMFORTABLE])
        self.assertLess(grid_heights[DensityMode.COMPACT], grid_heights[DensityMode.STANDARD])
        self.assertLess(grid_heights[DensityMode.STANDARD], grid_heights[DensityMode.COMFORTABLE])


class TestM20DropWidgets(unittest.TestCase, _TokenStateMixin):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()
        cls.en = QLocale(QLocale.English, QLocale.UnitedStates)
        cls.zh = QLocale(QLocale.Chinese, QLocale.China)

    def setUp(self):
        self._save_state()
        self.tmp = tempfile.TemporaryDirectory()
        self.file_a = os.path.join(self.tmp.name, "report_with_a_very_long_filename_for_narrow_fit.txt")
        self.file_b = os.path.join(self.tmp.name, "notes.txt")
        for p in (self.file_a, self.file_b):
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("ok")
        self.dir_a = os.path.join(self.tmp.name, "project_folder_with_a_very_long_name")
        self.dir_b = os.path.join(self.tmp.name, "assets")
        os.makedirs(self.dir_a)
        os.makedirs(self.dir_b)

    def tearDown(self):
        self.tmp.cleanup()
        self._restore_state()

    def test_localizable_action_names_and_explicit_overrides(self):
        cases = (
            (DropSingleFileWidget, "Browse", "浏览", "Clear selection", "清除选择", "Drag & drop a file here", "拖放文件到此处"),
            (DropMultiFilesWidget, "Browse", "浏览", "Clear selection", "清除选择", "Drag & drop files here", "拖放多个文件到此处"),
            (DropSingleFolderWidget, "Browse", "浏览", "Clear selection", "清除选择", "Drag & drop a folder here", "拖放文件夹到此处"),
            (DropMultiFoldersWidget, "Browse", "浏览", "Clear selection", "清除选择", "Drag & drop folders here", "拖放多个文件夹到此处"),
        )
        for cls, btn_en, btn_zh, clr_en, clr_zh, title_en, title_zh in cases:
            with self.subTest(cls=cls.__name__):
                w = cls()
                self.addCleanup(w.close)
                w.setLocale(self.en)
                self.assertEqual(w.browseButton.text(), btn_en)
                self.assertEqual(w.browseButton.accessibleName(), btn_en)
                self.assertEqual(w.clearButton.toolTip(), clr_en)
                self.assertEqual(w.clearButton.accessibleName(), clr_en)
                self.assertEqual(w.title(), title_en)
                self.assertEqual(w.accessibleName(), title_en)

                w.setLocale(self.zh)
                _flush(self.app)
                self.assertEqual(w.browseButton.text(), btn_zh)
                self.assertEqual(w.browseButton.accessibleName(), btn_zh)
                self.assertEqual(w.clearButton.toolTip(), clr_zh)
                self.assertEqual(w.clearButton.accessibleName(), clr_zh)
                self.assertEqual(w.title(), title_zh)
                self.assertEqual(w.accessibleName(), title_zh)

                # Invalid drop hint updates across locale switch
                bad = self.dir_a if cls in (DropSingleFileWidget, DropMultiFilesWidget) else self.file_a
                _simulate_drop(w, [bad])
                self.assertIn("已忽略", w._hintLabel.text())
                w.setLocale(self.en)
                _flush(self.app)
                self.assertIn("Ignored invalid", w._hintLabel.text())

                # Audit accessibility with clearButton visible
                good = self.file_a if cls in (DropSingleFileWidget, DropMultiFilesWidget) else self.dir_a
                _simulate_drop(w, [good])
                w.show()
                _flush(self.app)
                self.assertEqual([i for i in audit_widget_accessibility(w) if i.severity == "warning"], [])

                # MoveAction stays rejected
                enter, drop = _simulate_drop(w, [good], action=Qt.MoveAction)
                self.assertFalse(enter.isAccepted())
                self.assertFalse(drop.isAccepted())

                # Explicit overrides survive locale changes
                w.setTitle("Custom Title")
                w.setButtonText("Choose...")
                w.setAccessibleName("Custom Zone")
                w.setLocale(self.zh)
                _flush(self.app)
                self.assertEqual(w.title(), "Custom Title")
                self.assertEqual(w.browseButton.text(), "Choose...")
                self.assertEqual(w.accessibleName(), "Custom Zone")

    def test_focus_density_high_contrast_and_narrow_fit_matrix(self):
        clear_sizes = {}
        classes = (DropSingleFileWidget, DropMultiFilesWidget, DropSingleFolderWidget, DropMultiFoldersWidget)

        for density in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            designTokens.setDensity(density)
            for theme in (Theme.LIGHT, Theme.DARK):
                qconfig.set(qconfig.themeMode, theme)
                for mode in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                    designTokens.setMaterialMode(mode)

                    # Contrast checks for drop zone painted states
                    surf = semanticColor(SemanticColor.BG_SURFACE, theme)
                    fg_p = semanticColor(SemanticColor.TEXT_PRIMARY, theme)
                    fg_s = semanticColor(SemanticColor.TEXT_SECONDARY, theme)
                    accent = semanticColor(SemanticColor.ACCENT, theme)
                    accent_text = semanticColor(SemanticColor.ACCENT_PRESSED, theme)
                    err = semanticColor(SemanticColor.ERROR, theme)
                    focus_ring = semanticColor(SemanticColor.FOCUS_RING, theme)
                    drag_ok = blendColors(surf, accent, 0.10)
                    drag_bad = blendColors(surf, err, 0.08)

                    self.assertGreaterEqual(contrast_ratio(fg_p, surf), 4.5)
                    self.assertGreaterEqual(contrast_ratio(fg_s, surf), 4.5)
                    self.assertGreaterEqual(contrast_ratio(accent_text, surf), 4.5)
                    self.assertGreaterEqual(contrast_ratio(accent_text, drag_ok), 4.5)
                    self.assertGreaterEqual(contrast_ratio(err, drag_bad), 4.5)
                    self.assertGreaterEqual(contrast_ratio(focus_ring, surf), 3.0)

                    for cls in classes:
                        w = cls(
                            title="Very long headline that must elide cleanly in narrow containers",
                            description="Secondary helper copy that must also elide cleanly",
                        )
                        self.addCleanup(w.close)
                        w.setLocale(self.en if theme == Theme.LIGHT else self.zh)
                        good = self.file_a if cls in (DropSingleFileWidget, DropMultiFilesWidget) else self.dir_a
                        _simulate_drop(w, [good])
                        w.resize(190, w.minimumHeight())
                        w.show()
                        _flush(self.app)
                        clear_sizes[density] = w.clearButton.height()

                        # Buttons fit cleanly inside narrow width
                        self.assertLessEqual(
                            w.browseButton.geometry().right(),
                            w.width(),
                            f"{cls.__name__} browseButton overflows at {density.name}",
                        )
                        self.assertLessEqual(
                            w.clearButton.geometry().right(),
                            w.width(),
                            f"{cls.__name__} clearButton overflows at {density.name}",
                        )
                        self.assertGreaterEqual(w.browseButton.geometry().left(), 0)
                        self.assertGreaterEqual(w.clearButton.geometry().left(), 0)
                        self.assertLess(
                            w.browseButton.geometry().right(),
                            w.clearButton.geometry().left(),
                        )

                        unfocused = w.grab().toImage()
                        self.assertFalse(unfocused.isNull())

                        if cls is DropSingleFileWidget:
                            w.activateWindow()
                            w.setFocus(Qt.TabFocusReason)
                            _flush(self.app)
                            focused = w.grab().toImage()
                            self.assertTrue(
                                _images_differ(unfocused, focused),
                                f"Focus ring not visibly painted for {theme.name}/{mode.name}/{density.name}",
                            )
                        w.close()

        self.assertLess(clear_sizes[DensityMode.COMPACT], clear_sizes[DensityMode.STANDARD])
        self.assertLess(clear_sizes[DensityMode.STANDARD], clear_sizes[DensityMode.COMFORTABLE])
        self.assertEqual(clear_sizes[DensityMode.COMPACT], designTokens.resolveMetrics(DensityMode.COMPACT)["controlHeight"])
        self.assertEqual(clear_sizes[DensityMode.STANDARD], designTokens.resolveMetrics(DensityMode.STANDARD)["controlHeight"])
        self.assertEqual(clear_sizes[DensityMode.COMFORTABLE], designTokens.resolveMetrics(DensityMode.COMFORTABLE)["controlHeight"])


class TestM20WaterfallLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def _make_container(self, **kwargs):
        container = QWidget()
        self.addCleanup(container.close)
        layout = WaterfallLayout(container, **kwargs)
        return container, layout

    def test_auto_column_narrow_reflow_and_margins(self):
        container, layout = self._make_container(
            column_width=150,
            horizontal_spacing=12,
            vertical_spacing=10,
        )
        layout.setContentsMargins(16, 12, 16, 14)

        widgets = []
        for h in (80, 120, 50, 90, 40):
            w = QWidget(container)
            w.setFixedHeight(h)
            layout.addWidget(w)
            widgets.append(w)

        container.show()
        for total_w, expected_cols in ((600, 3), (400, 2), (344, 2), (343, 1), (200, 1), (480, 2)):
            with self.subTest(total_w=total_w):
                container.resize(total_w, 600)
                layout.activate()
                _flush(self.app)
                inner_w = max(0, total_w - 32)
                self.assertEqual(layout.effectiveColumnCount(inner_w), expected_cols)
                if expected_cols == 1:
                    prev_bottom = 12
                    for w in widgets:
                        self.assertEqual(w.x(), 16)
                        self.assertEqual(w.y(), prev_bottom)
                        self.assertEqual(w.width(), max(1, inner_w))
                        prev_bottom = w.y() + w.height() + 10
                else:
                    for w in widgets:
                        self.assertGreaterEqual(w.x(), 16)
                        self.assertLessEqual(w.geometry().right() + 1, total_w - 16)
                expected_h = max(layout.columnHeights()) + 12 + 14
                self.assertEqual(layout.heightForWidth(total_w), expected_h)

        # Managed container clamps resize below minimumSize (column_width + margins = 182),
        # while direct setGeometry still reflows cleanly to narrower widths (120px -> 88px inner).
        container.resize(120, 600)
        layout.activate()
        _flush(self.app)
        self.assertEqual(container.width(), layout.minimumSize().width())
        layout.setGeometry(QRect(0, 0, 120, 600))
        self.assertEqual(layout.effectiveColumnCount(88), 1)
        for w in widgets:
            self.assertEqual(w.x(), 16)
            self.assertEqual(w.width(), 88)

    def test_fixed_columns_extreme_narrow_never_negative(self):
        container, layout = self._make_container(
            column_width=120,
            column_count=3,
            horizontal_spacing=12,
            vertical_spacing=8,
        )
        layout.setContentsMargins(0, 0, 0, 0)
        widgets = []
        for h in (40, 60, 50, 30):
            w = QWidget(container)
            w.setFixedHeight(h)
            layout.addWidget(w)
            widgets.append(w)

        for width in (300, 50, 20, 1, 0):
            with self.subTest(width=width):
                layout.setGeometry(container.rect().adjusted(0, 0, width - container.width(), 400 - container.height()))
                for w in widgets:
                    self.assertGreaterEqual(w.width(), 1)
                    self.assertGreaterEqual(w.height(), 0)

    def test_height_for_width_and_tight_hidden_items_on_narrow_reflow(self):
        container, layout = self._make_container(
            column_width=160,
            horizontal_spacing=10,
            vertical_spacing=10,
            is_tight=True,
        )
        layout.setContentsMargins(0, 0, 0, 0)
        cards = [_WrappingCard(area=18000, parent=container) for _ in range(4)]
        for c in cards:
            layout.addWidget(c)

        container.show()
        container.resize(400, 800)
        layout.activate()
        _flush(self.app)
        wide_h = layout.heightForWidth(400)

        # Narrowing increases wrapped card heights and collapses to 1 column without overlap
        container.resize(150, 1200)
        layout.activate()
        _flush(self.app)
        narrow_h = layout.heightForWidth(150)
        self.assertGreater(narrow_h, wide_h)
        for i in range(len(cards) - 1):
            self.assertLessEqual(cards[i].geometry().bottom() + 1, cards[i + 1].y())

        # Hiding an item with is_tight=True closes the gap cleanly
        cards[1].hide()
        layout.invalidate()
        layout.activate()
        _flush(self.app)
        self.assertEqual(cards[2].y(), cards[0].y() + cards[0].height() + 10)
        self.assertLess(layout.heightForWidth(150), narrow_h)

        # Switching is_tight=False reserves slot height for hidden card
        layout.setTight(False)
        layout.activate()
        _flush(self.app)
        self.assertEqual(layout.heightForWidth(150), narrow_h)


if __name__ == "__main__":
    unittest.main()
