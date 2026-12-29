# coding:utf-8
"""Unified M20 integration regression covering all 25 P1 controls, 320px narrow filter page,
HC custom-color preservation, and bilingual zh_CN/en_US accessibility."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate, QDateTime, QEvent, QLocale, QTime, Qt
from PySide6.QtGui import QAccessible, QColor
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from qfluentwidgets import (
    CalendarTimePicker,
    Chip,
    CodeEdit,
    DropMultiFilesWidget,
    DropMultiFoldersWidget,
    DropSingleFileWidget,
    DropSingleFolderWidget,
    FontComboBox,
    IndeterminateProgressPushButton,
    MultiSelectionComboBox,
    Pager,
    PinBox,
    ProgressInfoBar,
    ProgressPushButton,
    ProgressToast,
    RangeCalendarPicker,
    RangeSlider,
    RoundTabBar,
    RoundTabWidget,
    ShortcutPicker,
    StepProgressBar,
    Toast,
    TokenLineEdit,
    TransparentComboBox,
    WaterfallLayout,
)
from qfluentwidgets.common.config import Theme
from qfluentwidgets.common.design_tokens import (
    DensityMode,
    MaterialMode,
    designTokens,
    resetDesignTokens,
)
from qfluentwidgets.common.material_surface import clear_surface_cache
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.common.theme_a11y import audit_theme_contrast


P1_25_CONTROLS = (
    "Chip",
    "FontComboBox",
    "MultiSelectionComboBox",
    "RangeSlider",
    "TransparentComboBox",
    "CodeEdit",
    "PinBox",
    "TokenLineEdit",
    "CalendarTimePicker",
    "RangeCalendarPicker",
    "WaterfallLayout",
    "ShortcutPicker",
    "RoundTabBar",
    "RoundTabWidget",
    "IndeterminateProgressPushButton",
    "ProgressInfoBar",
    "ProgressPushButton",
    "ProgressToast",
    "StepProgressBar",
    "Toast",
    "DropMultiFilesWidget",
    "DropMultiFoldersWidget",
    "DropSingleFileWidget",
    "DropSingleFolderWidget",
    "Pager",
)


def _flush(app: QApplication) -> None:
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def _make_p1_control(name: str, parent: QWidget) -> QWidget:
    if name == "Chip":
        w = Chip("Design", parent, closable=True)
        w.setCheckable(True)
        w.setChecked(True)
        return w
    if name == "FontComboBox":
        w = FontComboBox(parent, populate=False)
        w.reloadFonts(["Segoe UI", "Consolas"])
        w.setCurrentIndex(0)
        return w
    if name == "MultiSelectionComboBox":
        w = MultiSelectionComboBox(parent)
        w.addItems(["Design", "Dev", "QA"])
        w.setSelectedTexts(["Design"])
        return w
    if name == "RangeSlider":
        w = RangeSlider(Qt.Orientation.Horizontal, parent)
        w.setRange(0, 100)
        w.setValues(20, 80)
        return w
    if name == "TransparentComboBox":
        w = TransparentComboBox(parent)
        w.addItems(["All", "Active"])
        w.setCurrentIndex(0)
        return w
    if name == "CodeEdit":
        w = CodeEdit(parent)
        w.setPlainText("x = 1\ny = 2\n")
        return w
    if name == "PinBox":
        w = PinBox(length=6, parent=parent, masked=True)
        w.setText("123456")
        return w
    if name == "TokenLineEdit":
        w = TokenLineEdit(parent)
        w.setTokens(["Fluent", "M20"])
        return w
    if name == "CalendarTimePicker":
        w = CalendarTimePicker(parent)
        w.setDateTime(QDateTime(QDate(2026, 12, 31), QTime(14, 30)))
        return w
    if name == "RangeCalendarPicker":
        w = RangeCalendarPicker(parent)
        w.setDateRangeValues(QDate(2026, 12, 20), QDate(2027, 1, 5))
        return w
    if name == "WaterfallLayout":
        host = QWidget(parent)
        lay = WaterfallLayout(host, column_width=100)
        for i in range(4):
            c = QLabel(f"Card {i}", host)
            c.setMinimumHeight(30 + i * 8)
            lay.addWidget(c)
        return host
    if name == "ShortcutPicker":
        w = ShortcutPicker(parent=parent)
        w.setShortcut("Ctrl+K")
        return w
    if name == "RoundTabBar":
        w = RoundTabBar(parent)
        w.addTab("all", "All")
        w.addTab("ok", "Passed")
        return w
    if name == "RoundTabWidget":
        w = RoundTabWidget(parent)
        w.addTab(QLabel("Page 1"), "Overview")
        w.addTab(QLabel("Page 2"), "Details")
        return w
    if name == "IndeterminateProgressPushButton":
        w = IndeterminateProgressPushButton("Syncing", parent)
        w.setLoading(True)
        return w
    if name == "ProgressInfoBar":
        w = ProgressInfoBar.info("Importing", "65%", parent=parent, duration=-1)
        w.setValue(65)
        return w
    if name == "ProgressPushButton":
        w = ProgressPushButton("Upload", parent)
        w.setValue(65)
        return w
    if name == "ProgressToast":
        w = ProgressToast("Exporting", "Working", parent=parent, duration=-1)
        w.setValue(65)
        return w
    if name == "StepProgressBar":
        w = StepProgressBar(parent=parent)
        w.setSteps(["Pick", "Check", "Done"])
        w.setCurrentStep(1)
        return w
    if name == "Toast":
        return Toast("Saved", "Done", parent=parent, duration=-1)
    if name == "DropMultiFilesWidget":
        return DropMultiFilesWidget(parent=parent)
    if name == "DropMultiFoldersWidget":
        return DropMultiFoldersWidget(parent=parent)
    if name == "DropSingleFileWidget":
        return DropSingleFileWidget(parent=parent)
    if name == "DropSingleFolderWidget":
        return DropSingleFolderWidget(parent=parent)
    if name == "Pager":
        w = Pager(100, parent)
        w.setCurrentPage(46)
        return w
    raise KeyError(name)


class TestM20P1Matrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls._origLocale = QLocale()

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        designTokens.setDensity(DensityMode.STANDARD)
        designTokens.setMaterialMode(MaterialMode.SOLID)
        clear_surface_cache()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        designTokens.setDensity(DensityMode.STANDARD)
        designTokens.setMaterialMode(MaterialMode.SOLID)
        QLocale.setDefault(self._origLocale)
        clear_surface_cache()
        _flush(self.app)

    def test_all_25_p1_controls_theme_density_hc_matrix(self):
        self.assertEqual(len(P1_25_CONTROLS), 25)
        for theme in (Theme.LIGHT, Theme.DARK):
            setTheme(theme)
            for mat in (MaterialMode.SOLID, MaterialMode.HIGH_CONTRAST):
                designTokens.setMaterialMode(mat)
                clear_surface_cache()
                audit = audit_theme_contrast(theme)
                self.assertEqual([r.pairId for r in audit if not r.passed], [])
                for density in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                    designTokens.setDensity(density)
                    host = QWidget()
                    host.resize(360, 260)
                    host.show()
                    try:
                        for name in P1_25_CONTROLS:
                            w = _make_p1_control(name, host)
                            w.resize(min(300, max(160, w.sizeHint().width())), max(28, w.sizeHint().height()))
                            w.show()
                            _flush(self.app)
                            self.assertFalse(w.grab().isNull(), f"{name} normal grab failed")
                            w.setEnabled(False)
                            _flush(self.app)
                            self.assertFalse(w.grab().isNull(), f"{name} disabled grab failed")
                            w.setEnabled(True)
                            w.close()
                            w.deleteLater()
                    finally:
                        host.close()
                        host.deleteLater()
                        _flush(self.app)

    def test_narrow_320px_filter_page_fits_without_horizontal_expansion(self):
        en = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
        zh = QLocale(QLocale.Language.Chinese, QLocale.Country.China)
        cases = (
            (zh, Theme.LIGHT, DensityMode.STANDARD, MaterialMode.SOLID),
            (zh, Theme.DARK, DensityMode.COMPACT, MaterialMode.SOLID),
            (zh, Theme.LIGHT, DensityMode.COMFORTABLE, MaterialMode.HIGH_CONTRAST),
            (en, Theme.DARK, DensityMode.STANDARD, MaterialMode.SOLID),
        )
        for loc, theme, density, mat in cases:
            with self.subTest(locale=loc.name(), theme=theme.value, density=density.value, mat=mat.value):
                setTheme(theme)
                designTokens.setDensity(density)
                designTokens.setMaterialMode(mat)
                clear_surface_cache()
                QLocale.setDefault(loc)
                is_zh = loc.language() == QLocale.Language.Chinese

                host = QWidget()
                host.setLocale(loc)
                root = QVBoxLayout(host)
                root.setContentsMargins(12, 12, 12, 12)
                root.setSpacing(8)

                r1 = QHBoxLayout()
                r1.setSpacing(8)
                ms = MultiSelectionComboBox(host)
                ms.setLocale(loc)
                ms.addItems(["设计", "开发", "测试"] if is_zh else ["Design", "Dev", "QA"])
                ms.setSelectedTexts(["设计"] if is_zh else ["Design"])
                tc = TransparentComboBox(host)
                tc.setLocale(loc)
                tc.addItems(["全部", "进行中"] if is_zh else ["All", "Active"])
                r1.addWidget(ms, 1)
                r1.addWidget(tc, 1)
                root.addLayout(r1)

                r2 = QHBoxLayout()
                r2.setSpacing(6)
                c1 = Chip("设计" if is_zh else "Design", host, closable=True)
                c1.setLocale(loc)
                c2 = Chip("开发" if is_zh else "Dev", host, closable=True)
                c2.setLocale(loc)
                r2.addWidget(c1)
                r2.addWidget(c2)
                r2.addStretch(1)
                root.addLayout(r2)

                sp = ShortcutPicker(parent=host)
                sp.setLocale(loc)
                sp.setShortcut("Ctrl+K")
                root.addWidget(sp)

                rcp = RangeCalendarPicker(host)
                rcp.setLocale(loc)
                rs = RangeSlider(Qt.Orientation.Horizontal, host)
                rs.setLocale(loc)
                rs.setRange(0, 100)
                rs.setValues(20, 80)
                pin = PinBox(length=6, parent=host, masked=True)
                pin.setLocale(loc)
                pin.setText("246810")
                tle = TokenLineEdit(host)
                tle.setLocale(loc)
                tle.setTokens(["Fluent", "M20"])
                drop = DropSingleFileWidget(parent=host)
                drop.setLocale(loc)
                step = StepProgressBar(parent=host)
                step.setLocale(loc)
                step.setSteps(["选择", "校验", "完成"] if is_zh else ["Pick", "Check", "Done"])
                step.setCurrentStep(1)
                tabs = RoundTabBar(host)
                tabs.setLocale(loc)
                tabs.addTab("all", "全部" if is_zh else "All")
                tabs.addTab("ok", "已通过" if is_zh else "Passed")
                pager = Pager(100, host)
                pager.setLocale(loc)
                pager.setCurrentPage(46)

                for w in (rcp, rs, pin, tle, drop, step, tabs, pager):
                    root.addWidget(w)

                host.resize(320, host.sizeHint().height())
                host.show()
                _flush(self.app)
                try:
                    self.assertLessEqual(host.width(), 320)
                    for w in (ms, tc, c1, c2, sp, rcp, rs, pin, tle, drop, step, tabs, pager):
                        br = w.mapTo(host, w.rect().bottomRight())
                        self.assertLessEqual(br.x(), host.width(), f"{type(w).__name__} overflowed 320px host")

                    # Verify QAccessible dual slider endpoints & PinBox privacy in both locales
                    rs_iface = QAccessible.queryAccessibleInterface(rs)
                    self.assertIsNotNone(rs_iface)
                    sliders = [
                        rs_iface.child(i)
                        for i in range(rs_iface.childCount())
                        if rs_iface.child(i) is not None and rs_iface.child(i).role() == QAccessible.Role.Slider
                    ]
                    self.assertEqual(len(sliders), 2)
                    sliders[0].valueInterface().setCurrentValue(35)
                    _flush(self.app)
                    self.assertEqual(rs.values(), (35, 80))

                    for cell in pin.cells():
                        self.assertNotEqual(cell.accessibleName(), "")
                        self.assertEqual(cell.echoMode(), cell.EchoMode.Password)
                finally:
                    host.close()
                    host.deleteLater()
                    _flush(self.app)

    def test_hc_toggle_preserves_custom_progress_bar_colors(self):
        host = QWidget()
        host.show()
        bar = ProgressInfoBar.info("Upload", "Running", parent=host, duration=-1)
        toast = ProgressToast("Export", "Running", parent=host, duration=-1)
        custom_l = QColor("#123456")
        custom_d = QColor("#654321")
        bar.progressBar.setCustomBarColor(custom_l, custom_d)
        toast.progressBar.setCustomBarColor(custom_l, custom_d)
        _flush(self.app)
        try:
            designTokens.setMaterialMode(MaterialMode.HIGH_CONTRAST)
            _flush(self.app)
            self.assertNotEqual(bar.progressBar._lightBarColor, custom_l)
            self.assertNotEqual(toast.progressBar._lightBarColor, custom_l)

            designTokens.setMaterialMode(MaterialMode.SOLID)
            _flush(self.app)
            self.assertEqual(bar.progressBar._lightBarColor, custom_l)
            self.assertEqual(bar.progressBar._darkBarColor, custom_d)
            self.assertEqual(toast.progressBar._lightBarColor, custom_l)
            self.assertEqual(toast.progressBar._darkBarColor, custom_d)
        finally:
            bar.close()
            toast.close()
            host.close()
            bar.deleteLater()
            toast.deleteLater()
            host.deleteLater()
            _flush(self.app)


if __name__ == "__main__":
    unittest.main()
