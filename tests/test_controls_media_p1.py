# coding:utf-8
"""Unit tests for P1 media controls: Drop widgets, Calendar pickers, and WaterfallLayout."""
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate, QDateTime, QMimeData, QPoint, QPointF, Qt, QTime, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QApplication, QWidget

from qfluentwidgets.common.config import Theme, qconfig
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
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _make_mime(paths):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(p) for p in paths])
    return mime


def _simulate_drop(widget, paths):
    mime = _make_mime(paths)
    pos = QPoint(widget.width() // 2, widget.height() // 2)
    enter = QDragEnterEvent(pos, Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
    widget.dragEnterEvent(enter)
    drop = QDropEvent(QPointF(pos), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
    widget.dropEvent(drop)
    return enter, drop


class TestDropWidgets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file_txt = os.path.join(self.tmp.name, "a.txt")
        self.file_png = os.path.join(self.tmp.name, "b.png")
        self.file_jpg = os.path.join(self.tmp.name, "c.jpg")
        for p in (self.file_txt, self.file_png, self.file_jpg):
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("data")
        self.dir_a = os.path.join(self.tmp.name, "folder_a")
        self.dir_b = os.path.join(self.tmp.name, "folder_b")
        os.makedirs(self.dir_a)
        os.makedirs(self.dir_b)

    def tearDown(self):
        self.tmp.cleanup()

    def test_drop_single_file_strict_and_filter(self):
        w = DropSingleFileWidget(allowed_extensions=[".png", "jpg"])
        w.resize(320, 160)
        selected = []
        rejected = []
        w.fileSelected.connect(selected.append)
        w.rejected.connect(rejected.append)

        # Reject folder dropped onto file widget
        enter, drop = _simulate_drop(w, [self.dir_a])
        self.assertFalse(enter.isAccepted())
        self.assertFalse(drop.isAccepted())
        self.assertEqual(w.filePath(), "")
        self.assertEqual(len(rejected), 1)

        # Reject disallowed extension
        enter2, drop2 = _simulate_drop(w, [self.file_txt])
        self.assertFalse(enter2.isAccepted())
        self.assertFalse(drop2.isAccepted())
        self.assertEqual(w.filePath(), "")

        # Accept matching file
        enter3, drop3 = _simulate_drop(w, [self.file_png, self.file_jpg])
        self.assertTrue(enter3.isAccepted())
        self.assertTrue(drop3.isAccepted())
        self.assertEqual(w.filePath(), os.path.normpath(self.file_png))
        self.assertEqual(selected, [os.path.normpath(self.file_png)])

        # Browse handler injection
        w.setDialogHandler(lambda *args: [self.file_jpg])
        w.browse()
        self.assertEqual(w.filePath(), os.path.normpath(self.file_jpg))

        # Render offscreen
        pix = w.grab()
        self.assertFalse(pix.isNull())

        # Clear
        cleared = []
        w.cleared.connect(lambda: cleared.append(True))
        w.clear()
        self.assertEqual(w.filePath(), "")
        self.assertEqual(cleared, [True])

    def test_drop_multi_files(self):
        w = DropMultiFilesWidget(allowed_extensions=[".png", ".jpg", ".txt"], max_files=2)
        w.resize(360, 180)
        emitted = []
        w.filesSelected.connect(emitted.append)
        rejected = []
        w.rejected.connect(rejected.append)

        # Mixed drop: folder ignored, files accepted up to max_files
        enter, drop = _simulate_drop(w, [self.dir_a, self.file_png, self.file_txt, self.file_jpg])
        self.assertTrue(enter.isAccepted())
        self.assertTrue(drop.isAccepted())
        self.assertEqual(len(rejected), 1)
        self.assertEqual(len(w.filePaths()), 2)
        self.assertEqual(w.filePaths(), [os.path.normpath(self.file_png), os.path.normpath(self.file_txt)])
        self.assertTrue(emitted)

        # Remove single item
        self.assertTrue(w.removeFilePath(self.file_png))
        self.assertEqual(w.filePaths(), [os.path.normpath(self.file_txt)])

        # Disabled blocks drops and browse
        w.setEnabled(False)
        enter_d, drop_d = _simulate_drop(w, [self.file_jpg])
        self.assertFalse(enter_d.isAccepted())
        self.assertFalse(drop_d.isAccepted())
        self.assertEqual(w.browse(), [])
        self.assertFalse(w.grab().isNull())

    def test_drop_single_folder_strict(self):
        w = DropSingleFolderWidget()
        w.resize(320, 160)
        selected = []
        w.folderSelected.connect(selected.append)

        # Reject file on folder widget
        enter, drop = _simulate_drop(w, [self.file_txt])
        self.assertFalse(enter.isAccepted())
        self.assertFalse(drop.isAccepted())
        self.assertEqual(w.folderPath(), "")

        # Accept folder
        enter2, drop2 = _simulate_drop(w, [self.dir_a])
        self.assertTrue(enter2.isAccepted())
        self.assertTrue(drop2.isAccepted())
        self.assertEqual(w.folderPath(), os.path.normpath(self.dir_a))
        self.assertEqual(selected, [os.path.normpath(self.dir_a)])

        # Browse handler
        w.setDialogHandler(lambda *args: [self.dir_b])
        w.browse()
        self.assertEqual(w.folderPath(), os.path.normpath(self.dir_b))
        self.assertFalse(w.grab().isNull())

    def test_drop_multi_folders(self):
        w = DropMultiFoldersWidget(append_mode=True)
        w.resize(360, 180)
        rejected = []
        w.rejected.connect(rejected.append)

        enter, drop = _simulate_drop(w, [self.file_png, self.dir_a])
        self.assertTrue(enter.isAccepted())
        self.assertTrue(drop.isAccepted())
        self.assertEqual(len(rejected), 1)
        self.assertEqual(w.folderPaths(), [os.path.normpath(self.dir_a)])

        # Append second folder + deduplicate first
        _simulate_drop(w, [self.dir_a, self.dir_b])
        self.assertEqual(w.folderPaths(), [os.path.normpath(self.dir_a), os.path.normpath(self.dir_b)])

        # Replace mode
        w.setAppendMode(False)
        w.setDialogHandler(lambda *args: [self.dir_b])
        w.browse()
        self.assertEqual(w.folderPaths(), [os.path.normpath(self.dir_b)])

        w.clear()
        self.assertEqual(w.folderPaths(), [])
        self.assertFalse(w.grab().isNull())


class TestCalendarPickers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_pro_calendar_picker_disabled_dates(self):
        picker = ProCalendarPicker()
        picker.setDateRange(QDate(2026, 1, 5), QDate(2026, 1, 25))
        picker.addDisabledDate(QDate(2026, 1, 10))
        picker.addDisabledDateRange(QDate(2026, 1, 15), QDate(2026, 1, 17))
        picker.setDisabledWeekdays([6, 7])  # Sat, Sun
        picker.setMarkedDates([QDate(2026, 1, 12)])

        self.assertTrue(picker.isDateDisabled(QDate(2026, 1, 4)))   # before min
        self.assertTrue(picker.isDateDisabled(QDate(2026, 1, 26)))  # after max
        self.assertTrue(picker.isDateDisabled(QDate(2026, 1, 10)))  # explicit
        self.assertTrue(picker.isDateDisabled(QDate(2026, 1, 16)))  # disabled range
        self.assertTrue(picker.isDateDisabled(QDate(2026, 1, 11)))  # Sunday
        self.assertFalse(picker.isDateDisabled(QDate(2026, 1, 12))) # Monday

        events = []
        picker.dateChanged.connect(events.append)
        self.assertFalse(picker.setDate(QDate(2026, 1, 10)))
        self.assertFalse(picker.date().isValid())

        self.assertTrue(picker.setDate(QDate(2026, 1, 12)))
        self.assertEqual(picker.date(), QDate(2026, 1, 12))
        self.assertEqual(len(events), 1)

        # Popup grid blocks disabled date click and renders cleanly
        popup = picker.createPopup()
        popup.setDisplayMonth(2026, 1)
        self.assertFalse(popup.grab().isNull())
        # Clicking disabled Jan 10 should emit nothing
        popup.grid.dateClicked.connect(lambda d: None)
        popup.grid.setSelectedDate(QDate(2026, 1, 12))
        self.assertTrue(popup.grid.isDateDisabled(QDate(2026, 1, 10)))
        popup.close()

        # Adding disabled date matching current resets selection
        picker.addDisabledDate(QDate(2026, 1, 12))
        self.assertFalse(picker.date().isValid())
        self.assertFalse(picker.grab().isNull())

    def test_range_calendar_picker(self):
        picker = RangeCalendarPicker()
        ranges = []
        picker.rangeChanged.connect(lambda s, e: ranges.append((s, e)))

        # Auto-swap end < start
        self.assertTrue(picker.setDateRangeValues(QDate(2026, 3, 20), QDate(2026, 3, 10)))
        self.assertEqual(picker.startDate(), QDate(2026, 3, 10))
        self.assertEqual(picker.endDate(), QDate(2026, 3, 20))
        self.assertEqual(len(ranges), 1)
        self.assertIn("2026-03-10", picker.text())
        self.assertIn("2026-03-20", picker.text())

        # Disabled date rejected
        picker.addDisabledDate(QDate(2026, 3, 25))
        self.assertFalse(picker.setDateRangeValues(QDate(2026, 3, 10), QDate(2026, 3, 25)))

        # Popup two-click range selection
        popup = picker.createPopup()
        popup.setDisplayMonth(2026, 4)
        popup._onGridDateClicked(QDate(2026, 4, 15))
        popup._onGridDateClicked(QDate(2026, 4, 5))
        self.assertEqual(picker.startDate(), QDate(2026, 4, 5))
        self.assertEqual(picker.endDate(), QDate(2026, 4, 15))
        self.assertFalse(popup.grab().isNull())
        popup.close()

        picker.reset()
        self.assertFalse(picker.startDate().isValid())
        self.assertFalse(picker.endDate().isValid())
        self.assertFalse(picker.grab().isNull())

    def test_calendar_time_picker(self):
        picker = CalendarTimePicker(show_seconds=True)
        dts = []
        picker.dateTimeChanged.connect(dts.append)

        dt = QDateTime(QDate(2026, 5, 8), QTime(14, 35, 22))
        self.assertTrue(picker.setDateTime(dt))
        self.assertEqual(picker.date(), QDate(2026, 5, 8))
        self.assertEqual(picker.time(), QTime(14, 35, 22))
        self.assertEqual(len(dts), 1)
        self.assertIn("14:35:22", picker.text())

        # Hiding seconds zeroes seconds component in display
        picker.setSecondVisible(False)
        self.assertNotIn(":22", picker.text())

        # Popup commit updates value
        popup = picker.createPopup()
        popup.grid.setSelectedDate(QDate(2026, 5, 9))
        popup.setTime(QTime(9, 15, 0))
        self.assertFalse(popup.grab().isNull())
        popup.confirmButton.click()
        self.assertEqual(picker.date(), QDate(2026, 5, 9))
        self.assertEqual(picker.time(), QTime(9, 15, 0))

        # Disabled date rejected on both setDate and popup OK click
        picker.addDisabledDate(QDate(2026, 5, 10))
        self.assertFalse(picker.setDate(QDate(2026, 5, 10)))
        popup2 = picker.createPopup()
        popup2.grid.setSelectedDate(QDate(2026, 5, 10))
        popup2.confirmButton.click()
        self.assertEqual(picker.date(), QDate(2026, 5, 9))
        popup2.close()

        # Theme check offscreen
        qconfig.set(qconfig.themeMode, Theme.DARK)
        self.assertFalse(picker.grab().isNull())
        qconfig.set(qconfig.themeMode, Theme.LIGHT)


class TestWaterfallLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def test_shortest_column_placement_and_reflow(self):
        container = QWidget()
        layout = WaterfallLayout(
            container,
            column_width=150,
            horizontal_spacing=10,
            vertical_spacing=10,
        )
        layout.setContentsMargins(0, 0, 0, 0)

        heights = [120, 40, 50, 60, 30]
        widgets = []
        for h in heights:
            w = QWidget(container)
            w.setFixedHeight(h)
            layout.addWidget(w)
            widgets.append(w)

        # Width 310 => 2 columns (150 + 10 + 150)
        container.resize(310, 400)
        layout.activate()
        self.assertEqual(layout.effectiveColumnCount(310), 2)

        # Placement order:
        # w0(120) -> col0 (y=0, h=120 -> next=130)
        # w1(40)  -> col1 (y=0, h=40  -> next=50)
        # w2(50)  -> col1 (y=50, h=50 -> next=110)
        # w3(60)  -> col1 (y=110, h=60-> next=180)
        # w4(30)  -> col0 (y=130, h=30-> next=170)
        self.assertEqual(widgets[0].x(), 0)
        self.assertEqual(widgets[0].y(), 0)
        self.assertGreater(widgets[1].x(), 0)
        self.assertEqual(widgets[1].y(), 0)
        self.assertEqual(widgets[2].x(), widgets[1].x())
        self.assertEqual(widgets[2].y(), 50)
        self.assertEqual(widgets[3].x(), widgets[1].x())
        self.assertEqual(widgets[3].y(), 110)
        self.assertEqual(widgets[4].x(), 0)
        self.assertEqual(widgets[4].y(), 130)

        # Reflow to 3 columns at width 470 (shown widget triggers real resize reflow)
        container.show()
        container.resize(470, 400)
        self.app.processEvents()
        self.assertEqual(layout.effectiveColumnCount(470), 3)
        xs = {widgets[i].x() for i in range(3)}
        self.assertEqual(len(xs), 3)
        container.close()

        # Height-for-width matches max column height
        hfw = layout.heightForWidth(310)
        self.assertEqual(hfw, 170)

        # Remove & clear
        layout.removeWidget(widgets[0])
        self.assertEqual(layout.count(), 4)
        layout.removeAllWidgets()
        self.assertEqual(layout.count(), 0)


if __name__ == "__main__":
    unittest.main()
