# coding:utf-8
"""
M21 Public API Type Annotations & Runtime Dispatch Regression Tests (offscreen, stdlib unittest).

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    $env:PYTHONUTF8='1'
    D:/libercode/PySide6-Fluent-Liber/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -X faulthandler -m unittest tests/test_m21_typing_api.py -v
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QDate, QEvent, QTime, Qt
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import QApplication, QWidget

import qfluentwidgets as q
from qfluentwidgets.common.config import (
    BoolValidator,
    ColorConfigItem,
    ColorValidator,
    ConfigItem,
    EnumSerializer,
    OptionsConfigItem,
    OptionsValidator,
    QConfig,
    RangeConfigItem,
    RangeValidator,
    Theme,
    isDarkTheme,
    isDarkThemeMode,
    theme,
)
from qfluentwidgets.common.design_tokens import (
    DensityMode,
    DesignTokensManager,
    MotionToken,
    SemanticColor,
    clearMetricOverride,
    clearMotionDurationOverride,
    clearSemanticColorOverride,
    clearWidgetDesignOverrides,
    designMetric,
    resetDesignTokens,
    semanticColor,
    setDensity,
    setMetricOverride,
    setMotionDurationOverride,
    setReducedMotion,
    setSemanticColorOverride,
    setWidgetDensity,
    setWidgetMetric,
    setWidgetMotionDuration,
    setWidgetReducedMotion,
    setWidgetSemanticColor,
)
from qfluentwidgets.common.icon import Action, FluentIcon, getIconColor, writeSvg
from qfluentwidgets.common.style_sheet import (
    applyThemeColor,
    getStyleSheet,
    renderQss,
    setCustomStyleSheet,
    setStyleSheet,
    setTheme,
    setThemeColor,
    themeColor,
    toggleTheme,
)
from scripts import check_public_api

MANIFEST_PATH = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush_events():
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


class TestM21TypingAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def setUp(self):
        resetDesignTokens()
        _flush_events()

    def tearDown(self):
        resetDesignTokens()
        _flush_events()

    def test_01_manifest_and_typing_thresholds(self):
        report = check_public_api.verify_manifest(
            self.manifest,
            check_minimal=True,
            check_typing=True,
        )
        self.assertTrue(
            report["ok"],
            msg=f"verify_manifest failed: errors={report['errors']}, warnings={report['warnings']}",
        )
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["checkedTopLevel"], 731)
        self.assertEqual(report["checkedIdentity"], 27)

        typing_info = report["typing"]
        self.assertIsNotNone(typing_info)
        self.assertTrue(typing_info["ok"])

        counts = typing_info["counts"]
        exemptions = typing_info["exemptions"]
        inspectable_count = typing_info["inspectableCount"]
        classified_inspectable = (
            counts["stubbed"]
            + counts["annotated_full"]
            + counts["annotated_partial"]
            + counts["unannotated"]
        )
        exempt_total = (
            counts["exempt_non_callable"]
            + counts["exempt_no_custom_init"]
            + counts["exempt_uninspectable"]
        )
        # Stdlib/Qt callables (e.g. pathlib.Path.__init__ across Python versions)
        # may move between object_init exemption and inspectable count.
        manifest_entries = self.manifest["topLevel"].values()
        manifest_non_callable = sum(
            1 for meta in manifest_entries if meta["kind"] in ("enum", "module", "value")
        )
        manifest_callable = len(manifest_entries) - manifest_non_callable
        self.assertGreaterEqual(inspectable_count, 531)
        self.assertEqual(inspectable_count, classified_inspectable)
        self.assertEqual(exemptions["nonCallable"], counts["exempt_non_callable"])
        self.assertEqual(exemptions["noCustomInit"], counts["exempt_no_custom_init"])
        self.assertEqual(exemptions["uninspectable"], counts["exempt_uninspectable"])
        self.assertEqual(counts["exempt_non_callable"], manifest_non_callable)
        self.assertEqual(
            inspectable_count,
            manifest_callable - counts["exempt_no_custom_init"] - counts["exempt_uninspectable"],
        )
        self.assertEqual(inspectable_count + exempt_total, report["checkedTopLevel"])

        self.assertGreaterEqual(counts["annotated_full"], 320)
        self.assertLess(counts["unannotated"], 100)

        for dep in ("numpy", "vispy", "open3d", "PIL"):
            self.assertFalse(
                report["eagerLoadedOnBaseImport"].get(dep, False),
                f"Base import eagerly loaded optional dependency: {dep}",
            )

    def test_02_no_eager_heavy_optional_imports_subprocess(self):
        code = (
            "import json, os, sys\n"
            "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
            "from qfluentwidgets import (\n"
            "    Action, PushButton, DropDownPushButton, LineEdit, CardWidget,\n"
            "    HeaderCardWidget, RoundMenu, CheckableMenu, CommandBar, SpinBox,\n"
            "    ComboBox, TableWidget, FlipView, ScrollArea, PipsPager,\n"
            "    DatePicker, TimePicker, CalendarPicker, SegmentedWidget, FlowLayout,\n"
            "    FluentWindow, ConfigItem, isDarkTheme, setThemeColor\n"
            ")\n"
            "heavy = (\n"
            "    'numpy', 'PIL', 'scipy', 'colorthief',\n"
            "    'vispy', 'open3d', 'PySide6.QtWebEngineWidgets'\n"
            ")\n"
            "print(json.dumps({m: (m in sys.modules) for m in heavy}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        loaded = json.loads(proc.stdout.strip().splitlines()[-1])
        for mod, is_loaded in loaded.items():
            self.assertFalse(is_loaded, f"Heavy optional dependency eagerly imported: {mod}")

    def test_03_singledispatchmethod_and_overloaded_construction(self):
        parent = QWidget()
        try:
            # Action overloads (positional & keyword)
            a0 = Action(parent)
            a1 = Action("Open", parent)
            a2 = Action(QIcon(), "Save", parent)
            a3 = Action(FluentIcon.ADD, "Add", parent=parent)
            a4 = Action(text="KwText", parent=parent)
            self.assertEqual(a1.text(), "Open")
            self.assertEqual(a2.text(), "Save")
            self.assertEqual(a3.text(), "Add")
            self.assertEqual(a4.text(), "KwText")
            for a in (a0, a1, a2, a3, a4):
                self.assertIs(a.parent(), parent)

            # PushButton & DropDown* overloads
            b0 = q.PushButton(parent)
            b1 = q.PushButton("Click", parent)
            b2 = q.PushButton(FluentIcon.HOME, "Home", parent)
            b3 = q.PushButton(QIcon(), "Icon", parent=parent)
            b4 = q.PushButton(text="KwBtn", parent=parent)
            self.assertEqual(b1.text(), "Click")
            self.assertEqual(b2.text(), "Home")
            self.assertEqual(b3.text(), "Icon")
            self.assertEqual(b4.text(), "KwBtn")

            db0 = q.DropDownPushButton(parent)
            db1 = q.DropDownPushButton("More", parent, FluentIcon.MORE)
            db2 = q.DropDownPushButton(FluentIcon.SETTING, "Settings", parent)
            dt0 = q.DropDownToolButton(FluentIcon.MENU, parent)
            pt0 = q.PrimaryDropDownToolButton(FluentIcon.ADD, parent)
            pd0 = q.PrimaryDropDownPushButton("Run", parent)
            td0 = q.TransparentDropDownPushButton("View", parent)
            tt0 = q.TransparentDropDownToolButton(FluentIcon.VIEW, parent)
            self.assertEqual(db1.text(), "More")
            self.assertEqual(db2.text(), "Settings")
            self.assertEqual(pd0.text(), "Run")
            self.assertEqual(td0.text(), "View")

            # HeaderCardWidget & GroupHeaderCardWidget
            hc0 = q.HeaderCardWidget(parent)
            hc1 = q.HeaderCardWidget("Title", parent)
            ghc = q.GroupHeaderCardWidget("Group", parent)
            self.assertEqual(hc1.getTitle(), "Title")
            self.assertEqual(ghc.getTitle(), "Group")

            # FlipView & PipsPager singledispatchmethod orientation overloads
            fv0 = q.FlipView(parent)
            fv1 = q.FlipView(Qt.Vertical, parent)
            self.assertEqual(fv0.orientation, Qt.Horizontal)
            self.assertEqual(fv1.orientation, Qt.Vertical)

            pp0 = q.PipsPager(parent)
            pp1 = q.PipsPager(Qt.Vertical, parent)
            self.assertEqual(pp0.orientation, Qt.Horizontal)
            self.assertEqual(pp1.orientation, Qt.Vertical)

            for w in (b0, db0, dt0, pt0, tt0, hc0, q.HorizontalFlipView(parent),
                      q.VerticalFlipView(parent), q.HorizontalPipsPager(parent),
                      q.VerticalPipsPager(parent)):
                self.assertIsNotNone(w)
        finally:
            parent.deleteLater()
            _flush_events()

    def test_04_owned_widgets_and_common_api_smoke(self):
        parent = QWidget()
        try:
            # Config items & validators
            rv = RangeValidator(0, 10)
            ov = OptionsValidator(["a", "b"])
            bv = BoolValidator()
            cv = ColorValidator("#009faa")
            es = EnumSerializer(Theme)
            ci = ConfigItem("G", "K", "a", ov)
            rci = RangeConfigItem("G", "R", 5, rv)
            oci = OptionsConfigItem("G", "O", Theme.LIGHT, OptionsValidator(Theme), es)
            cci = ColorConfigItem("G", "C", "#009faa")
            cfg = QConfig()
            self.assertTrue(bv.validate(True))
            self.assertTrue(cv.validate("#ffffff"))
            self.assertEqual(ci.value, "a")
            self.assertEqual(rci.value, 5)
            self.assertEqual(oci.value, Theme.LIGHT)
            self.assertIsInstance(cci.value, QColor)
            self.assertIsInstance(cfg, QConfig)
            self.assertIsInstance(isDarkTheme(), bool)
            self.assertIsInstance(theme(), Theme)
            self.assertIsInstance(isDarkThemeMode(Theme.DARK), bool)

            # Icon & style sheet helpers
            self.assertIn(getIconColor(Theme.LIGHT), ("black", "white"))
            self.assertEqual(writeSvg("missing.txt"), "")
            self.assertIsInstance(applyThemeColor("--ThemeColorPrimary"), str)
            self.assertIsInstance(renderQss("--ThemeColorPrimary"), str)
            self.assertIsInstance(getStyleSheet("nonexistent.qss"), str)
            self.assertIsInstance(themeColor(), QColor)
            setCustomStyleSheet(parent, "", "")
            setStyleSheet(parent, "nonexistent.qss", register=False)
            prev_theme = theme()
            prev_color = themeColor()
            try:
                setTheme(Theme.LIGHT, save=False, lazy=True)
                toggleTheme(save=False, lazy=True)
                setThemeColor("#0078d4", save=False, lazy=True)
            finally:
                setThemeColor(prev_color, save=False, lazy=True)
                setTheme(prev_theme, save=False, lazy=True)

            # Design tokens helpers
            mgr = DesignTokensManager()
            self.assertIsInstance(mgr, DesignTokensManager)
            setDensity(DensityMode.COMPACT)
            setReducedMotion(True)
            setSemanticColorOverride(SemanticColor.ACCENT, "#112233", "#445566")
            clearSemanticColorOverride(SemanticColor.ACCENT)
            setMetricOverride("spacing", 6)
            clearMetricOverride("spacing")
            setMotionDurationOverride(MotionToken.HOVER, 50)
            clearMotionDurationOverride(MotionToken.HOVER)
            setWidgetDensity(parent, DensityMode.COMFORTABLE)
            setWidgetReducedMotion(parent, True)
            setWidgetSemanticColor(parent, SemanticColor.TEXT_PRIMARY, "#101010")
            setWidgetMetric(parent, "controlHeight", 36)
            setWidgetMotionDuration(parent, MotionToken.PAGE, 120)
            self.assertIsInstance(semanticColor(SemanticColor.TEXT_PRIMARY, widget=parent), QColor)
            self.assertEqual(designMetric("controlHeight", widget=parent), 36)
            clearWidgetDesignOverrides(parent)

            # Menus
            for cls in (q.RoundMenu, q.DWMMenu, q.SystemTrayMenu):
                m = cls("Menu", parent)
                m.deleteLater()
            for cls in (q.CheckableMenu, q.CheckableSystemTrayMenu):
                m = cls("Check", parent, q.MenuIndicatorType.RADIO)
                m.deleteLater()

            # SpinBoxes, LineEdits, Cards, ComboBox, CommandBar, StackedWidgets, Tables, ScrollAreas
            widgets = [
                q.SpinBox(parent), q.CompactSpinBox(parent),
                q.DoubleSpinBox(parent), q.CompactDoubleSpinBox(parent),
                q.TimeEdit(parent), q.CompactTimeEdit(parent),
                q.DateTimeEdit(parent), q.CompactDateTimeEdit(parent),
                q.DateEdit(parent), q.CompactDateEdit(parent),
                q.LineEdit(parent), q.LineEditButton(FluentIcon.SEARCH, parent),
                q.SearchLineEdit(parent), q.PasswordLineEdit(parent),
                q.TextEdit(parent), q.PlainTextEdit(parent), q.TextBrowser(parent),
                q.CardWidget(parent), q.SimpleCardWidget(parent), q.ElevatedCardWidget(parent),
                q.CardGroupWidget(FluentIcon.INFO, "T", "C", parent),
                q.CommandBar(parent), q.CommandBarView(parent),
                q.VerticalCommandBar(parent), q.ResponsiveCommandBar(parent),
                q.MovableCommandBar(parent),
                q.OpacityAniStackedWidget(parent), q.PopUpAniStackedWidget(parent),
                q.TransitionStackedWidget(parent), q.EntranceTransitionStackedWidget(parent),
                q.DrillInTransitionStackedWidget(parent),
                q.TableWidget(parent), q.TableView(parent),
                q.SortableTableWidget(parent), q.SortableTableView(parent),
                q.SortableHeaderView(Qt.Horizontal, parent),
                q.ScrollArea(parent), q.SingleDirectionScrollArea(parent, Qt.Horizontal),
                q.SmoothScrollArea(parent),
                q.ComboBox(parent), q.EditableComboBox(parent),
                q.PickerBase(parent), q.PickerPanel(parent),
                q.DatePickerBase(parent), q.DatePicker(parent, q.DatePicker.YYYY_MM_DD, False),
                q.ZhDatePicker(parent),
                q.TimePicker(parent, showSeconds=True), q.AMTimePicker(parent, showSeconds=True),
                q.CalendarPicker(parent), q.FastCalendarPicker(parent),
                q.SegmentedWidget(parent), q.SegmentedToolWidget(parent),
                q.SegmentedToggleToolWidget(parent),
                q.SplitWidgetBase(parent),
            ]
            self.assertEqual(q.get_file_sort_key({"name": "a.txt", "is_dir": False}, 0), (1, "a.txt"))
            adapter = q.create_file_sort_adapter(0)
            self.assertEqual(adapter({"name": "b.txt", "is_dir": True}), (0, "b.txt"))
            self.assertIsNotNone(q.make_table_sortable(q.TableWidget(parent)))
            self.assertIsInstance(q.PickerColumnFormatter(), q.PickerColumnFormatter)

            # Layouts
            fl = q.FlowLayout(needAni=False, isTight=True)
            afl = q.AdaptiveFlowLayout(needAni=False, isTight=False)
            self.assertIsNotNone(fl)
            self.assertIsNotNone(afl)

            # Windows
            fw_widget = q.FluentWidget()
            fw = q.FluentWindow(showReturnButton=False)
            msw = q.MSFluentWindow()
            spw = q.SplitFluentWindow()
            tnw = q.TopNavigationFluentWindow(showReturnButton=True)
            for win in (fw_widget, fw, msw, spw, tnw):
                self.assertIsNotNone(win.titleBar)
                win.deleteLater()

            # Sanity-check date/time setters
            dp = q.DatePicker(parent)
            dp.setDate(QDate(2026, 1, 2))
            tp = q.TimePicker(parent)
            tp.setTime(QTime(12, 30, 0))

            for w in widgets:
                self.assertIsNotNone(w)
        finally:
            parent.deleteLater()
            _flush_events()


if __name__ == "__main__":
    unittest.main()
