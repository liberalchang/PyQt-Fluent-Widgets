# coding:utf-8
"""Offline regression tests for M4 data and form widgets."""
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
import math
import os
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QAbstractTableModel, QDate, QDateTime, QModelIndex, Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea, QStyledItemDelegate, QWidget

import qfluentwidgets as qfw
from qfluentwidgets import (
    DataColumn,
    DataColumnType,
    DataGridDateDelegate,
    DataGridNumberDelegate,
    DataGridStatusDelegate,
    DataGridTextDelegate,
    DensityMode,
    FluentDataGrid,
    FluentDataGridModel,
    FluentDataGridProxyModel,
    FluentForm,
    FormFieldSpec,
    FormFieldType,
    NumberBox,
    PathMode,
    PathPicker,
    PropertyGrid,
    PropertySpec,
    PropertyType,
    StatusLevel,
    Theme,
    UnitSpinBox,
    ViewState,
    resetDesignTokens,
    setDensity,
    setTheme,
)
from qfluentwidgets.components.widgets._m4_utils import coerceNumericValue, isEmptyValue, valuesEqual


_APP = None


def _get_app():
    global _APP
    inst = QApplication.instance()
    if inst is None:
        inst = QApplication([])
    _APP = inst
    return inst


def _pump(ms: int = 10):
    _get_app().processEvents()
    if ms > 0:
        QTest.qWait(ms)


class SampleMode(Enum):
    AUTO = 1
    MANUAL = 2


class _CustomBadgeDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.painted_values = []

    def paint(self, painter, option, index):
        self.painted_values.append(index.data(Qt.DisplayRole))
        super().paint(painter, option, index)


class TestM4ExportsAndUtils(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_top_level_exports_and_no_numpy(self):
        expected = [
            "FluentDataGrid",
            "FluentDataGridModel",
            "FluentDataGridProxyModel",
            "DataColumn",
            "DataColumnType",
            "DataGridDelegateBase",
            "DataGridTextDelegate",
            "DataGridNumberDelegate",
            "DataGridDateDelegate",
            "DataGridStatusDelegate",
            "PropertyGrid",
            "PropertySpec",
            "PropertyType",
            "FluentForm",
            "FormFieldSpec",
            "FormFieldType",
        ]
        for name in expected:
            self.assertTrue(hasattr(qfw, name), f"Missing top-level export: {name}")

        # Verify base import works when numpy is blocked
        code = (
            "import sys; sys.modules['numpy'] = None; "
            "from qfluentwidgets import FluentDataGrid, PropertyGrid, FluentForm; "
            "print('OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("OK", proc.stdout)

    def test_values_equal_and_is_empty_and_numeric_finiteness(self):
        self.assertFalse(valuesEqual(0, False))
        self.assertFalse(valuesEqual(1, True))
        self.assertFalse(valuesEqual(0, 0.0))
        self.assertTrue(valuesEqual(0, 0))
        self.assertTrue(valuesEqual(False, False))
        self.assertTrue(valuesEqual(float("nan"), float("nan")))
        self.assertFalse(valuesEqual(SampleMode.AUTO, 1))
        self.assertTrue(valuesEqual(SampleMode.AUTO, SampleMode.AUTO))

        # Required empty checks: 0, 0.0, Decimal(0), False MUST be valid (not empty)
        self.assertFalse(isEmptyValue(0))
        self.assertFalse(isEmptyValue(0.0))
        self.assertFalse(isEmptyValue(Decimal("0")))
        self.assertFalse(isEmptyValue(False))
        self.assertTrue(isEmptyValue(None))
        self.assertTrue(isEmptyValue(""))
        self.assertTrue(isEmptyValue("   "))
        self.assertTrue(isEmptyValue([]))
        self.assertTrue(isEmptyValue(float("nan")))

        # Overflow / non-finite float rejection
        ok, val, err = coerceNumericValue("1e309", float)
        self.assertFalse(ok)
        self.assertTrue(bool(err))
        ok, val, err = coerceNumericValue("-1e309", float)
        self.assertFalse(ok)
        ok, val, err = coerceNumericValue("nan", float)
        self.assertFalse(ok)
        ok, val, err = coerceNumericValue("inf", float)
        self.assertFalse(ok)
        ok, val, err = coerceNumericValue("42", int)
        self.assertTrue(ok)
        self.assertIs(type(val), int)
        self.assertEqual(val, 42)
        ok, val, err = coerceNumericValue(False, int)
        self.assertFalse(ok)


class TestFluentDataGrid(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def tearDown(self):
        resetDesignTokens()

    def _make_grid(self, records=None):
        cols = [
            DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER, editable=True),
            DataColumn(key="name", title="名称", columnType=DataColumnType.TEXT, editable=True),
            DataColumn(key="n", title="数值", columnType=DataColumnType.NUMBER, decimals=2, editable=True),
            DataColumn(key="d", title="日期", columnType=DataColumnType.DATE, dateFormat="%Y-%m-%d %H:%M", editable=True),
            DataColumn(
                key="status",
                title="状态",
                columnType=DataColumnType.STATUS,
                statusMap={0: "就绪", 1: "异常"},
                statusLevelMap={0: StatusLevel.SUCCESS, 1: StatusLevel.ERROR},
                editable=True,
            ),
        ]
        if records is None:
            records = [
                {"id": 10, "name": "alpha", "n": 20.0, "d": datetime(2026, 1, 2, 10, 0), "status": 0},
                {"id": 2, "name": "beta", "n": 3.5, "d": datetime(2025, 12, 1, 8, 30), "status": 1},
                {"id": 30, "name": "gamma", "n": None, "d": None, "status": 0},
                {"id": 4, "name": "Delta", "n": 100.0, "d": datetime(2026, 6, 15, 14, 20), "status": 1},
            ]
        return FluentDataGrid(columns=cols, records=records, idField="id")

    def test_typed_sorting_none_last_and_restore(self):
        grid = self._make_grid()
        original_ids = grid.visibleRowIds()
        self.assertEqual(original_ids, [10, 2, 30, 4])

        # Numeric ascending: 3.5, 20.0, 100.0, None
        grid.sortBy("n", Qt.AscendingOrder)
        self.assertEqual(grid.visibleRowIds(), [2, 10, 4, 30])

        # Numeric descending: 100.0, 20.0, 3.5, None (None stays last!)
        grid.sortBy("n", Qt.DescendingOrder)
        self.assertEqual(grid.visibleRowIds(), [4, 10, 2, 30])

        # Date ascending (None last)
        grid.sortBy("d", Qt.AscendingOrder)
        self.assertEqual(grid.visibleRowIds(), [2, 10, 4, 30])

        # Case-insensitive text sort
        grid.sortBy("name", Qt.AscendingOrder)
        self.assertEqual(grid.visibleRowIds(), [10, 2, 4, 30])

        # Clear sort restores exact source order
        grid.clearSort()
        self.assertEqual(grid.visibleRowIds(), original_ids)
        self.assertEqual(grid.proxyModel().sortColumn(), -1)

    def test_filter_no_results_empty_loading_states(self):
        grid = self._make_grid()
        self.assertEqual(grid.viewState(), ViewState.CONTENT)
        self.assertFalse(grid.isNoResults())

        grid.setFilterText("beta")
        self.assertEqual(grid.visibleRowIds(), [2])
        self.assertEqual(grid.viewState(), ViewState.CONTENT)
        self.assertFalse(grid.isNoResults())

        # Records exist but filter matches none -> no-results state
        grid.setFilterText("nonexistent_keyword")
        self.assertEqual(grid.filteredRecordCount(), 0)
        self.assertTrue(grid.isNoResults())
        grid.clearFilter()
        self.assertFalse(grid.isNoResults())
        self.assertEqual(grid.filteredRecordCount(), 4)

        # Loading state
        grid.setLoading(True)
        self.assertEqual(grid.viewState(), ViewState.LOADING)
        grid.setLoading(False)
        self.assertEqual(grid.viewState(), ViewState.CONTENT)

        # Empty source model
        grid.clearRecords()
        self.assertEqual(grid.viewState(), ViewState.EMPTY)

    def test_batch_selection_and_source_identity_across_sort_filter_delete(self):
        grid = self._make_grid()
        grid.setRowChecked(2, True)
        grid.setRowChecked(10, True)

        # Sort & filter: checked IDs stay bound to exact records
        grid.sortBy("n", Qt.DescendingOrder)
        grid.setFilterText("a")  # alpha(10), beta(2), gamma(30), Delta(4) -> all match 'a'
        self.assertEqual(set(grid.checkedRowIds()), {2, 10})

        # Delete unselected row 4 (sorts before 2 and 10 in desc)
        grid.removeRecordById(4)
        self.assertEqual(set(grid.checkedRowIds()), {2, 10})
        self.assertEqual({r["name"] for r in grid.checkedRecords()}, {"alpha", "beta"})

        # Select via proxy row -> maps to accurate source record
        grid.sortBy("n", Qt.AscendingOrder)  # [2(3.5), 10(20.0), 30(None)]
        self.assertEqual(grid.rowIdFromProxyRow(0), 2)
        self.assertEqual(grid.recordAtSourceRow(grid.sourceRowFromProxyRow(0))["id"], 2)

        # Filter hides row 2, selectAllVisible checks only visible rows
        grid.setFilterText("gamma")
        self.assertEqual(grid.visibleRowIds(), [30])
        grid.selectAllVisible()
        self.assertEqual(set(grid.checkedRowIds()), {2, 10, 30})

        # Header checkbox toggle unchecks only currently visible rows
        grid._onHeaderSelectAllToggled()
        self.assertEqual(set(grid.checkedRowIds()), {2, 10})

    def test_mouse_checkbox_click_all_densities_and_after_sort_filter(self):
        grid = self._make_grid()
        grid.resize(800, 400)
        grid.show()
        _pump(20)
        vp = grid.view().viewport()
        model = grid.proxyModel()

        for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            setDensity(mode)
            _pump(15)
            grid.clearFilter()
            grid.clearSort()
            grid.clearChecked()

            # Check row 0 via real mouse click on check column center
            rect0 = grid.view().visualRect(model.index(0, 0))
            rid0 = grid.rowIdFromProxyRow(0)
            QTest.mouseClick(vp, Qt.LeftButton, Qt.NoModifier, rect0.center())
            _pump(10)
            self.assertEqual(grid.checkedRowIds(), [rid0], f"Failed check in {mode}")

            # Click again to uncheck
            QTest.mouseClick(vp, Qt.LeftButton, Qt.NoModifier, rect0.center())
            _pump(10)
            self.assertEqual(grid.checkedRowIds(), [], f"Failed uncheck in {mode}")

            # Sort descending, filter, then click visible row 0 -> checks exact source record
            grid.sortBy("n", Qt.DescendingOrder)
            grid.setFilterText("beta")
            _pump(10)
            rect_f = grid.view().visualRect(model.index(0, 0))
            QTest.mouseClick(vp, Qt.LeftButton, Qt.NoModifier, rect_f.center())
            _pump(10)
            self.assertEqual(grid.checkedRowIds(), [2], f"Wrong identity after sort+filter in {mode}")

            # Header select-all-visible checks all rows after clearing filter
            grid.clearFilter()
            _pump(10)
            hdr = grid.view().horizontalHeader()
            h_pos = hdr.sectionViewportPosition(0) + hdr.sectionSize(0) // 2
            QTest.mouseClick(hdr.viewport(), Qt.LeftButton, Qt.NoModifier, hdr.viewport().rect().center().__class__(h_pos, hdr.height() // 2))
            _pump(10)
            self.assertEqual(set(grid.checkedRowIds()), {10, 2, 30, 4})

        grid.close()

    def test_id_field_immutable_and_atomic_set_records_and_overflow_rejection(self):
        grid = self._make_grid()
        model = grid.sourceModel()
        rejected = []
        grid.editRejected.connect(lambda rid, col, msg: rejected.append((rid, col, msg)))

        # idField column must not be editable via flags
        id_mcol = model.modelColumnForKey("id")
        self.assertFalse(bool(model.flags(model.index(0, id_mcol)) & Qt.ItemIsEditable))

        # setData rejects id mutation
        self.assertFalse(model.setData(model.index(0, id_mcol), 999, Qt.EditRole))
        self.assertEqual(grid.recordById(10)["id"], 10)

        # updateRecord rejects id mutation even with validate=False, with zero partial writes
        ok, err = grid.updateRecord(10, {"name": "hacked", "id": 999}, validate=False)
        self.assertFalse(ok)
        self.assertTrue(bool(err))
        self.assertEqual(grid.recordById(10)["name"], "alpha")
        self.assertEqual(grid.recordById(10)["id"], 10)

        # Overflow numeric '1e309' rejected atomically without mutating sibling field
        ok, err = grid.updateRecord(10, {"name": "should_not_apply", "n": "1e309"})
        self.assertFalse(ok)
        self.assertEqual(grid.recordById(10)["name"], "alpha")
        self.assertEqual(grid.recordById(10)["n"], 20.0)

        # Duplicate ID in setRecords raises ValueError and preserves old records AND old _idField
        with self.assertRaises(ValueError):
            grid.setRecords([{"code": 1, "name": "x"}, {"code": 1, "name": "y"}], idField="code")
        self.assertEqual(model.idField(), "id")
        self.assertEqual(grid.recordCount(), 4)
        self.assertIsNotNone(grid.recordById(10))

    def test_column_config_delegates_and_swap_source_model_or_columns(self):
        grid = self._make_grid()
        custom = _CustomBadgeDelegate(grid.view())
        grid.setColumnDelegate("status", custom)
        self.assertIs(grid.columnDelegate("status"), custom)

        # Column visibility + protect last visible
        self.assertTrue(grid.setColumnVisible("d", False))
        self.assertFalse(grid.isColumnVisible("d"))
        for k in ("id", "name", "n"):
            grid.setColumnVisible(k, False)
        self.assertFalse(grid.setColumnVisible("status", False))
        self.assertEqual(grid.visibleColumnKeys(), ["status"])
        grid.resetColumns()
        self.assertTrue(grid.isColumnVisible("d"))

        # setSourceModel must clear proxy sort so new model is NOT silently sorted
        grid.sortBy("n", Qt.DescendingOrder)
        self.assertGreaterEqual(grid.proxyModel().sortColumn(), 0)
        new_model = QStandardItemModel(2, 2)
        new_model.setHorizontalHeaderLabels(["k", "v"])
        new_model.setItem(0, 0, QStandardItem("b"))
        new_model.setItem(0, 1, QStandardItem("2"))
        new_model.setItem(1, 0, QStandardItem("a"))
        new_model.setItem(1, 1, QStandardItem("1"))
        grid.setSourceModel(new_model)
        self.assertEqual(grid.proxyModel().sortColumn(), -1)
        self.assertEqual(grid.proxyModel().data(grid.proxyModel().index(0, 0)), "b")

        # setColumns relocating vs removing sorted column
        grid2 = self._make_grid()
        grid2.sortBy("n", Qt.AscendingOrder)
        self.assertEqual(grid2.visibleRowIds(), [2, 10, 4, 30])
        # Move 'n' earlier -> should relocate sort to new column index
        reordered = [
            DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER),
            DataColumn(key="n", title="数值", columnType=DataColumnType.NUMBER),
            DataColumn(key="name", title="名称", columnType=DataColumnType.TEXT),
        ]
        grid2.setColumns(reordered)
        self.assertEqual(grid2.sortColumnKey(), "n")
        self.assertEqual(grid2.visibleRowIds(), [2, 10, 4, 30])
        # Remove sorted column 'n' -> must clear proxy sort & restore source order
        without_n = [
            DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER),
            DataColumn(key="name", title="名称", columnType=DataColumnType.TEXT),
        ]
        grid2.setColumns(without_n)
        self.assertEqual(grid2.sortColumnKey(), "")
        self.assertEqual(grid2.proxyModel().sortColumn(), -1)
        self.assertEqual(grid2.visibleRowIds(), [10, 2, 30, 4])

    def test_real_editor_untouched_preserves_precision_and_enter_commits(self):
        records = [
            {
                "id": 1,
                "name": "precise",
                "n": 1.23456,
                "d": datetime(2026, 1, 2, 1, 2, 53),
                "status": 0,
            },
            {
                "id": 2,
                "name": "bigint",
                "n": 12345678901,
                "d": datetime(2026, 1, 3, 1, 2, 0),
                "status": 1,
            },
        ]
        grid = self._make_grid(records=records)
        grid.resize(800, 400)
        grid.show()
        _pump(20)

        view = grid.view()
        n_col = grid.sourceModel().modelColumnForKey("n")
        d_col = grid.sourceModel().modelColumnForKey("d")

        # 1) Enter float cell and commit untouched -> MUST preserve 1.23456
        idx_float = grid.proxyModel().index(0, n_col)
        view.setCurrentIndex(idx_float)
        view.edit(idx_float)
        _pump(10)
        editor = view.focusWidget()
        self.assertIsNotNone(editor)
        QTest.keyClick(editor, Qt.Key_Return)
        _pump(10)
        self.assertEqual(grid.recordById(1)["n"], 1.23456)

        # 2) Enter large int cell and leave untouched -> MUST preserve 12345678901
        idx_big = grid.proxyModel().index(1, n_col)
        view.setCurrentIndex(idx_big)
        view.edit(idx_big)
        _pump(10)
        editor = view.focusWidget()
        QTest.keyClick(editor, Qt.Key_Tab)
        _pump(10)
        self.assertEqual(grid.recordById(2)["n"], 12345678901)

        # 3) Enter datetime with seconds and leave untouched -> MUST preserve :53
        idx_dt = grid.proxyModel().index(0, d_col)
        view.setCurrentIndex(idx_dt)
        view.edit(idx_dt)
        _pump(10)
        editor = view.focusWidget()
        QTest.keyClick(editor, Qt.Key_Return)
        _pump(10)
        self.assertEqual(grid.recordById(1)["d"], datetime(2026, 1, 2, 1, 2, 53))

        # 4) Type 27 in NumberBox editor and press Enter -> commits, closes editor, updates sort!
        grid.sortBy("n", Qt.AscendingOrder)
        pidx = grid.proxyModel().index(0, n_col)  # id=1 (1.23456)
        view.setCurrentIndex(pidx)
        view.edit(pidx)
        _pump(10)
        editor = view.focusWidget()
        QTest.keyClick(editor, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(editor, "27")
        QTest.keyClick(editor, Qt.Key_Return)
        _pump(10)
        self.assertEqual(grid.recordById(1)["n"], 27.0)
        self.assertEqual(view.state(), view.State.NoState)

        # 5) Escape cancels edit without mutating model
        pidx = grid.proxyModel().index(0, n_col)
        view.setCurrentIndex(pidx)
        view.edit(pidx)
        _pump(10)
        editor = view.focusWidget()
        QTest.keyClick(editor, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(editor, "999")
        QTest.keyClick(editor, Qt.Key_Escape)
        _pump(10)
        self.assertEqual(grid.recordById(1)["n"], 27.0)
        grid.close()

    def test_theme_and_density_reactivity(self):
        grid = self._make_grid()
        setDensity(DensityMode.COMPACT)
        _pump(5)
        h_compact = grid.view().verticalHeader().defaultSectionSize()
        setDensity(DensityMode.COMFORTABLE)
        _pump(5)
        h_comfort = grid.view().verticalHeader().defaultSectionSize()
        self.assertLess(h_compact, h_comfort)
        setTheme(Theme.DARK)
        _pump(5)
        setTheme(Theme.LIGHT)


class TestPropertyGrid(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def tearDown(self):
        resetDesignTokens()

    def _make_props(self):
        return PropertyGrid(
            properties=[
                PropertySpec(key="count", name="数量", group="基础", valueType=PropertyType.INT, default=4, minimum=0, maximum=10),
                PropertySpec(key="flag", name="启用", group="基础", valueType=PropertyType.BOOL, default=False),
                PropertySpec(key="mode", name="模式", group="高级", valueType=PropertyType.ENUM, default=1, options=[(1, "自动"), (2, "手动")]),
                PropertySpec(key="enum_mode", name="枚举模式", group="高级", valueType=PropertyType.ENUM, default=SampleMode.AUTO, options=SampleMode),
                PropertySpec(
                    key="len",
                    name="长度",
                    group="几何",
                    valueType=PropertyType.FLOAT,
                    default=2.0,
                    minimum=0.0,
                    maximum=100.0,
                    decimals=2,
                    units=[("m", 1.0), ("cm", 0.01)],
                    convertOnUnitChange=True,
                ),
            ]
        )

    def test_type_preservation_bounds_and_invalid_enum(self):
        p = self._make_props()
        self.assertIs(type(p.value("count")), int)
        self.assertIs(type(p.value("flag")), bool)
        self.assertIs(type(p.value("mode")), int)
        self.assertIs(p.value("enum_mode"), SampleMode.AUTO)

        # Out-of-range setValue keeps stored value strictly synced with editor
        self.assertTrue(p.setValue("count", 42))
        self.assertEqual(p.value("count"), 10)
        self.assertEqual(p.propertyEditor("count").value(), 10.0)
        self.assertIs(type(p.value("count")), int)

        # Invalid enum value MUST be rejected
        self.assertFalse(p.setValue("mode", 99))
        self.assertEqual(p.value("mode"), 1)
        self.assertFalse(p.setValue("mode", True))  # bool True != int 1
        self.assertEqual(p.value("mode"), 1)

    def test_unit_conversion_modified_and_reset_restores_unit_and_value(self):
        p = self._make_props()
        self.assertEqual(p.unit("len"), "m")
        self.assertEqual(p.baseValue("len"), 2.0)
        self.assertFalse(p.isModified("len"))

        p.setUnit("len", "cm")
        self.assertEqual(p.unit("len"), "cm")
        self.assertAlmostEqual(p.value("len"), 200.0, places=3)
        self.assertAlmostEqual(p.baseValue("len"), 2.0, places=3)
        self.assertTrue(p.isModified("len"))

        # resetAll MUST restore unit to 'm' AND value to 2.0 (never 2.0 cm!)
        p.resetAll()
        self.assertEqual(p.unit("len"), "m")
        self.assertAlmostEqual(p.value("len"), 2.0, places=3)
        self.assertAlmostEqual(p.baseValue("len"), 2.0, places=3)
        self.assertEqual(p.modifiedKeys(), [])

    def test_search_auto_expands_and_restores_group_collapse_state(self):
        p = self._make_props()
        p.setGroupCollapsed("基础", True)
        p.setGroupCollapsed("高级", False)
        p.setGroupCollapsed("几何", True)

        # Search matching '长度' (in collapsed '几何')
        p.setSearchText("长度")
        self.assertFalse(p.isGroupCollapsed("几何"))
        self.assertFalse(p._groups["几何"].body.isHidden())
        self.assertTrue(p._groups["基础"].header.isHidden())

        # Clear search -> exact prior collapsed states restored!
        p.clearSearch()
        self.assertTrue(p.isGroupCollapsed("基础"))
        self.assertFalse(p.isGroupCollapsed("高级"))
        self.assertTrue(p.isGroupCollapsed("几何"))

        # No-results state shown for unmatched query
        p.setSearchText("完全不存在的属性XYZ")
        self.assertFalse(p._noResultsState.isHidden())
        p.clearSearch()
        self.assertTrue(p._noResultsState.isHidden())

    def test_omitted_default_syncs_with_clamped_bounds_and_enum_selection(self):
        p = PropertyGrid(
            properties=[
                PropertySpec(key="n", name="范围", valueType=PropertyType.INT, minimum=2, maximum=5),
                PropertySpec(key="mode", name="模式", valueType=PropertyType.ENUM, options=[(7, "A"), (8, "B")]),
            ]
        )
        self.assertEqual(p.value("n"), 2)
        self.assertEqual(p.propertyEditor("n").value(), 2.0)
        self.assertFalse(p.isModified("n"))

        cb = p.propertyEditor("mode")
        self.assertEqual(p.value("mode"), cb.itemData(cb.currentIndex()))
        self.assertFalse(p.isModified("mode"))

        p.setValue("n", 4)
        self.assertTrue(p.isModified("n"))
        p.resetProperty("n")
        self.assertEqual(p.value("n"), 2)
        self.assertFalse(p.isModified("n"))


class TestFluentForm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def tearDown(self):
        resetDesignTokens()

    def test_required_zero_false_and_validation_correction(self):
        form = FluentForm(
            fields=[
                FormFieldSpec(key="name", label="名称", fieldType=FormFieldType.TEXT, required=True, helpText="必填"),
                FormFieldSpec(key="n", label="数量", fieldType=FormFieldType.INT, default=0, required=True, minimum=0, maximum=10),
                FormFieldSpec(key="flag", label="开关", fieldType=FormFieldType.BOOL, default=False, required=True),
                FormFieldSpec(
                    key="mode",
                    label="模式",
                    fieldType=FormFieldType.ENUM,
                    default=1,
                    options=[(1, "自动"), (2, "手动")],
                ),
                FormFieldSpec(
                    key="len",
                    label="长度",
                    fieldType=FormFieldType.UNIT_NUMBER,
                    default=2.0,
                    minimum=0.0,
                    maximum=100.0,
                    units=[("m", 1.0), ("cm", 0.01)],
                ),
            ]
        )
        form.show()
        _pump(10)

        # Empty required text fails, 0 and False PASS!
        self.assertFalse(form.validate(focusFirstError=True))
        self.assertIn("name", form.errors())
        self.assertNotIn("n", form.errors())
        self.assertNotIn("flag", form.errors())

        # Fix name -> error auto-clears and form validates True
        form.setValue("name", "robot-01")
        self.assertEqual(form.fieldError("name"), "")
        self.assertTrue(form.validate())

        # Out-of-range setValue keeps stored value synced with editor
        self.assertTrue(form.setValue("n", 42))
        self.assertEqual(form.value("n"), 10)
        self.assertEqual(form.fieldWidget("n").value(), 10.0)

        # Invalid enum rejected
        self.assertFalse(form.setValue("mode", 99))
        self.assertEqual(form.value("mode"), 1)

        # Pending valid text in NumberBox committed by validate()
        num_box = form.fieldWidget("n")
        num_box.lineEdit().setText("9")
        self.assertTrue(form.validate())
        self.assertEqual(form.value("n"), 9)

        # Pending invalid text in NumberBox fails validate()
        num_box.lineEdit().setText("abc")
        self.assertFalse(form.validate())
        self.assertIn("n", form.errors())

        # Reset restores defaults AND default unit for UnitSpinBox
        len_box = form.fieldWidget("len")
        len_box.setUnit("cm", convert=True)
        self.assertAlmostEqual(len_box.value(), 200.0, places=3)
        form.reset()
        self.assertEqual(len_box.unit(), "m")
        self.assertAlmostEqual(len_box.value(), 2.0, places=3)
        self.assertAlmostEqual(len_box.baseValue(), 2.0, places=3)
        self.assertEqual(form.errors(), {})
        form.close()

    def test_linked_fields_disabled_hidden_skip_and_first_error_focus(self):
        scroll = QScrollArea()
        form = FluentForm(
            fields=[
                FormFieldSpec(key="enable_detail", label="启用详情", fieldType=FormFieldType.BOOL, default=False),
                FormFieldSpec(
                    key="detail",
                    label="详情",
                    fieldType=FormFieldType.TEXT,
                    required=True,
                    visibleWhen=lambda v: bool(v.get("enable_detail")),
                ),
                FormFieldSpec(
                    key="disabled_req",
                    label="禁用项",
                    fieldType=FormFieldType.TEXT,
                    required=True,
                    enabled=False,
                ),
                FormFieldSpec(
                    key="code",
                    label="编码",
                    fieldType=FormFieldType.TEXT,
                    required=True,
                    validator=lambda val: "必须以 X- 开头" if not str(val).startswith("X-") else None,
                ),
            ]
        )
        scroll.setWidget(form)
        scroll.setWidgetResizable(True)
        scroll.resize(400, 300)
        scroll.show()
        _pump(10)

        # Hidden 'detail' and disabled 'disabled_req' must be skipped; focus jumps to 'code'
        self.assertFalse(form.validate(focusFirstError=True))
        self.assertEqual(list(form.errors().keys()), ["code"])
        self.assertIs(form.focusFirstError(), "code")

        # Turn on linking -> 'detail' becomes visible & required; invalid 'code' fails custom validator
        form.setValue("enable_detail", True)
        self.assertTrue(form.isFieldVisible("detail"))
        form.setValue("code", "BAD")
        self.assertFalse(form.validate(focusFirstError=True))
        self.assertIn("detail", form.errors())
        self.assertIn("必须以 X- 开头", form.fieldError("code"))

        # Hide linked field again -> stale error cleared automatically
        form.setValue("enable_detail", False)
        self.assertEqual(form.fieldError("detail"), "")
        form.setValue("code", "X-123")
        self.assertTrue(form.validate())
        scroll.close()

    def test_omitted_default_syncs_with_clamped_bounds_and_enum_selection(self):
        form = FluentForm(
            fields=[
                FormFieldSpec(key="n", label="范围", fieldType=FormFieldType.INT, minimum=2, maximum=5),
                FormFieldSpec(key="mode", label="模式", fieldType=FormFieldType.ENUM, options=[(7, "A"), (8, "B")]),
            ]
        )
        self.assertEqual(form.value("n"), 2)
        self.assertEqual(form.fieldWidget("n").value(), 2.0)
        cb = form.fieldWidget("mode")
        self.assertTrue(cb.currentIndex() == -1 or form.value("mode") == cb.itemData(cb.currentIndex()))
        form.setValue("n", 5)
        form.reset()
        self.assertEqual(form.value("n"), 2)
        self.assertEqual(form.fieldWidget("n").value(), 2.0)


class TestM4FileManagerIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_demo_window_end_to_end(self):
        from examples.widgets.data_form_demo import FileManagerM4Demo

        win = FileManagerM4Demo()
        win.show()
        _pump(20)

        self.assertEqual(win.grid.recordCount(), 6)
        self.assertEqual(win.grid.currentRecord()["id"], 101)

        # Unit switch in PropertyGrid must NOT overwrite stored KB value
        win.grid.selectRecordById(102)  # 4280.0 KB
        _pump(10)
        win.prop_grid.setUnit("size_kb", "MB")
        self.assertAlmostEqual(win.grid.recordById(102)["size_kb"], 4280.0, places=3)

        # Switching to another record resets unit display to KB without scaling
        win.grid.selectRecordById(106)
        _pump(10)
        self.assertEqual(win.prop_grid.unit("size_kb"), "KB")
        self.assertAlmostEqual(win.prop_grid.value("size_kb"), 6.4, places=3)

        # Form validation fails when name empty, succeeds when valid
        win._submit_new_file()
        self.assertIn("name", win.create_form.errors())
        self.assertEqual(win.grid.recordCount(), 6)

        win.create_form.setValue("name", "test_scan.pcd")
        win.create_form.setValue("size_kb", 2.0)
        win.create_form.fieldWidget("size_kb").setUnit("MB", convert=False)
        win._submit_new_file()
        self.assertEqual(win.grid.recordCount(), 7)
        self.assertAlmostEqual(win.grid.currentRecord()["size_kb"], 2048.0, places=1)

        # Unit switch + edit + resetAll must reflect back into source record!
        win.grid.selectRecordById(101)  # 12.5 KB
        _pump(10)
        win.prop_grid.setUnit("size_kb", "MB")
        self.assertAlmostEqual(win.grid.recordById(101)["size_kb"], 12.5, places=3)
        win.prop_grid.setValue("size_kb", 2.0)  # 2 MB -> 2048 KB
        self.assertAlmostEqual(win.grid.recordById(101)["size_kb"], 2048.0, places=2)
        win._reset_active_properties()
        self.assertEqual(win.prop_grid.unit("size_kb"), "KB")
        self.assertAlmostEqual(win.prop_grid.value("size_kb"), 12.5, places=2)
        self.assertAlmostEqual(win.grid.recordById(101)["size_kb"], 12.5, places=2)

        # Dark theme root background & grid contrast follow theme
        setTheme(Theme.DARK)
        _pump(15)
        self.assertIn("#202020", win.styleSheet().lower())
        setTheme(Theme.LIGHT)
        _pump(10)

        # Batch delete checked record only
        win.grid.setRowChecked(101, True)
        win._batch_delete_checked()
        self.assertIsNone(win.grid.recordById(101))
        self.assertEqual(win.grid.recordCount(), 6)

        # Restore restores original 6 records
        win._restore_all_data()
        self.assertEqual(win.grid.recordCount(), 6)
        self.assertIsNotNone(win.grid.recordById(101))
        win.close()


if __name__ == "__main__":
    unittest.main()
