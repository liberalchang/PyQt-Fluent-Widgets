# coding:utf-8
"""Comprehensive offscreen tests for M14 data workspace (M14.1, M14.2, M14.4 A & C)."""

import json
import os
from pathlib import Path
import sys
import threading
import time
import unittest
from datetime import datetime

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QThread, Qt
from PySide6.QtWidgets import QApplication, QPushButton, QTreeView

import qfluentwidgets as q
from qfluentwidgets import (
    DataColumn,
    DataColumnType,
    FluentDataGrid,
    FluentDataGridModel,
    FluentForm,
    FormFieldSpec,
    FormFieldType,
    PropertySpec,
    PropertyType,
    Theme,
    ViewState,
    resetDesignTokens,
    setTheme,
)
from qfluentwidgets.components.data_workspace import (
    AsyncValidationResult,
    DataEditHistory,
    DataFormBinder,
    DataSourceQuery,
    DataSourceResponse,
    DirtyCloseChoice,
    FilterBuilder,
    FilterCondition,
    FilterFieldSpec,
    FilterFieldType,
    FilterGroup,
    FilterOperator,
    FluentTreeGrid,
    FrozenColumnTableView,
    GroupedDataModel,
    HiddenFieldPolicy,
    MIXED_PLACEHOLDER,
    MockPagedDataSource,
    MutationResult,
    PagedDataGridModel,
    PagedDataSourceController,
    PropertyInspector,
    TreeGridNode,
    VirtualListView,
    default_file_filter_schema,
    evaluate_filter,
    filter_from_dict,
    filter_from_json,
    filter_to_json,
    validate_filter,
)
from examples.liber_gallery.pages.file_manager_page import FileManagerPage
from examples.data_workspace.m14_data_workspace_demo import build_demo_window


def _flush():
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


def _file_columns():
    return [
        DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER, width=70),
        DataColumn(key="name", title="名称", columnType=DataColumnType.TEXT, editable=True, stretch=True),
        DataColumn(key="size_kb", title="大小", columnType=DataColumnType.NUMBER, width=100),
        DataColumn(key="type_label", title="类型", columnType=DataColumnType.TEXT, width=90),
        DataColumn(key="owner", title="负责人", columnType=DataColumnType.TEXT, width=90),
        DataColumn(key="status", title="状态", columnType=DataColumnType.TEXT, width=90),
    ]


class TestM14DataWorkspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        _flush()

    # ------------------------------------------------------------------
    # 0. Non-pollution check
    # ------------------------------------------------------------------
    def test_no_global_export_pollution(self):
        for name in (
            "FilterBuilder",
            "PagedDataSourceController",
            "PropertyInspector",
            "FluentTreeGrid",
            "VirtualListView",
            "FrozenColumnTableView",
        ):
            self.assertFalse(hasattr(q, name), f"Unexpected global export: {name}")

    # ------------------------------------------------------------------
    # 1. Contracts & FilterBuilder
    # ------------------------------------------------------------------
    def test_query_immutability_and_validation(self):
        qobj = DataSourceQuery(requestId=1, queryRevision=2, sort=(("name", "ASC"),), pageSize=50)
        self.assertEqual(qobj.sort, (("name", "asc"),))
        with self.assertRaises(Exception):
            qobj.pageSize = 20  # type: ignore[misc]
        with self.assertRaises(ValueError):
            DataSourceQuery(requestId=1, queryRevision=1, pageSize=0)
        with self.assertRaises(ValueError):
            DataSourceQuery(requestId=1, queryRevision=1, sort=(("name", "sideways"),))

    def test_filter_builder_schema_security_and_roundtrip(self):
        schema = default_file_filter_schema()
        group = FilterGroup(
            "AND",
            (
                FilterCondition("name", FilterOperator.CONTAINS, "asset"),
                FilterGroup(
                    "OR",
                    (
                        FilterCondition("size_kb", FilterOperator.GTE, 500),
                        FilterCondition("readonly", FilterOperator.EQ, True),
                    ),
                ),
            ),
        )
        validate_filter(group, schema)
        raw = filter_to_json(group)
        restored = filter_from_json(raw, schema=schema)
        self.assertEqual(restored, group)

        self.assertTrue(evaluate_filter(restored, {"name": "asset_001.pcd", "size_kb": 600, "readonly": False}))
        self.assertTrue(evaluate_filter(restored, {"name": "asset_002.log", "size_kb": 10, "readonly": True}))
        self.assertFalse(evaluate_filter(restored, {"name": "asset_003.log", "size_kb": 10, "readonly": False}))
        self.assertFalse(evaluate_filter(restored, {"name": "other.txt", "size_kb": 999, "readonly": True}))

        # Reject unknown key
        with self.assertRaises(ValueError):
            validate_filter(FilterCondition("evil_field", FilterOperator.EQ, "x"), schema)
        # Reject disallowed operator for TEXT
        with self.assertRaises(ValueError):
            validate_filter(FilterCondition("name", FilterOperator.GT, "abc"), schema)
        # Reject type mismatch (bool is NOT a valid NUMBER)
        with self.assertRaises(TypeError):
            validate_filter(FilterCondition("size_kb", FilterOperator.GT, True), schema)
        # Reject invalid enum option
        with self.assertRaises(ValueError):
            validate_filter(FilterCondition("type_label", FilterOperator.EQ, "未知类型"), schema)
        # Reject invalid ISO date string
        with self.assertRaises(ValueError):
            validate_filter(FilterCondition("mtime", FilterOperator.GT, "not-a-date"), schema)
        # Reject unexpected payload keys (no arbitrary expression/code injection)
        with self.assertRaises(ValueError):
            filter_from_dict({"type": "condition", "field": "name", "op": "eq", "value": "a", "expr": "1+1"})

        # Widget UI roundtrip
        fb = FilterBuilder(schema)
        try:
            emitted = []
            fb.filterChanged.connect(lambda g: emitted.append(g))
            fb.setFilterGroup(FilterGroup("OR", (FilterCondition("owner", FilterOperator.EQ, "vision"),)))
            self.assertEqual(fb.filterGroup().logic, "OR")
            self.assertEqual(len(fb.filterGroup().conditions), 1)
            j = fb.toJson()
            fb.clearConditions()
            self.assertTrue(fb.filterGroup().isEmpty())
            fb.loadJson(j)
            self.assertEqual(fb.filterGroup().logic, "OR")
            self.assertEqual(fb.filterGroup().conditions[0].value, "vision")
            self.assertTrue(emitted)
        finally:
            fb.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 2. 100k async paging, LRU cache, out-of-order, error retry, sort
    # ------------------------------------------------------------------
    def test_100k_paged_grid_telemetry_and_cache(self):
        source = MockPagedDataSource(totalSynthetic=100_000)
        grid = FluentDataGrid(columns=_file_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(
            grid,
            source,
            columns=_file_columns(),
            pageSize=100,
            maxCachedPages=3,
        )
        try:
            ctrl.fetchCurrentPage()
            self.assertEqual(ctrl.totalCount(), 100_000)
            self.assertEqual(ctrl.totalPages(), 1000)
            self.assertEqual(grid.recordCount(), 100)
            self.assertEqual(ctrl.model().rowIdAt(0), 1)

            # Turn pages 1 -> 2 -> 3 -> 4 (LRU bounded to maxCachedPages=3)
            self.assertTrue(ctrl.nextPage())
            self.assertEqual(ctrl.model().rowIdAt(0), 101)
            self.assertTrue(ctrl.nextPage())
            self.assertEqual(ctrl.model().rowIdAt(0), 201)
            self.assertTrue(ctrl.nextPage())
            self.assertEqual(ctrl.model().rowIdAt(0), 301)

            metrics = ctrl.metrics()
            self.assertEqual(metrics["residentPages"], 3)
            self.assertLessEqual(metrics["residentPages"], 3)
            self.assertEqual(metrics["requestCount"], 4)
            self.assertIsNotNone(metrics["firstLoadMs"])
            self.assertIsNotNone(metrics["lastPageTurnMs"])

            # Stepping back to cached page 3 hits cache without issuing a new request
            self.assertTrue(ctrl.prevPage())
            self.assertEqual(ctrl.model().rowIdAt(0), 201)
            self.assertEqual(ctrl.requestCount, 4)

            # Server-side sort resets proxy sort so current page is never re-sorted locally
            ctrl.setSort("name", Qt.DescendingOrder)
            self.assertEqual(grid.proxyModel().sortColumn(), -1)
            self.assertEqual(ctrl.pageIndex(), 0)
            first_desc = ctrl.model().recordAt(0)["name"]
            second_desc = ctrl.model().recordAt(1)["name"]
            self.assertGreaterEqual(first_desc.lower(), second_desc.lower())

            # Filter resets query revision & cursor
            rev_before = ctrl.queryRevision()
            ctrl.setFilters(FilterGroup("AND", (FilterCondition("type_label", FilterOperator.EQ, "文件夹"),)))
            self.assertGreater(ctrl.queryRevision(), rev_before)
            self.assertEqual(ctrl.pageIndex(), 0)
            self.assertGreater(ctrl.totalCount(), 0)
            self.assertLess(ctrl.totalCount(), 100_000)
        finally:
            ctrl.dispose()
            grid.deleteLater()
            _flush()

    def test_out_of_order_duplicate_late_responses_and_retry(self):
        records = [{"id": i + 1, "name": f"item_{i:03d}", "type_label": "文档", "size_kb": float(i), "owner": "qa", "status": "ready"} for i in range(60)]
        source = MockPagedDataSource(records=records, manualDispatch=True)
        grid = FluentDataGrid(columns=_file_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(grid, source, columns=_file_columns(), pageSize=20, maxCachedPages=2)
        failures = []
        ctrl.loadFailed.connect(lambda err, qobj: failures.append((err, qobj)))
        try:
            # Request 1 (revision 1)
            ctrl.fetchCurrentPage()
            req1 = source.pendingRequestIds()[-1]

            # Change query -> revision 2, cancels req1, issues req2
            ctrl.setSearchText("item_0")
            req2 = source.pendingRequestIds()[-1]
            self.assertNotEqual(req1, req2)
            self.assertGreaterEqual(source.cancelledCount, 1)

            # Deliver stale req1 AFTER req2 was issued -> MUST be ignored!
            source.dispatch(req1)
            self.assertEqual(grid.recordCount(), 0)
            self.assertEqual(ctrl.ignoredResponseCount, 1)

            # Deliver valid req2 (keepPending=True to test duplicate delivery)
            source.dispatch(req2, keepPending=True)
            self.assertEqual(grid.recordCount(), 20)
            self.assertEqual(ctrl.acceptedResponseCount, 1)

            # Duplicate delivery of req2 -> MUST be ignored!
            source.dispatch(req2)
            self.assertEqual(ctrl.acceptedResponseCount, 1)
            self.assertEqual(ctrl.ignoredResponseCount, 2)

            # Fail next page fetch -> preserves existing 20 rows and allows retry!
            ctrl.nextPage()
            req3 = source.pendingRequestIds()[-1]
            source.dispatch(req3, error="模拟 503 服务不可用")
            self.assertEqual(len(failures), 1)
            self.assertEqual(grid.recordCount(), 20)  # Usable data preserved!
            self.assertIsNotNone(ctrl.lastError())

            # Retry same query succeeds
            ctrl.retryLastQuery()
            req4 = source.pendingRequestIds()[-1]
            source.dispatch(req4)
            self.assertIsNone(ctrl.lastError())
            self.assertEqual(ctrl.model().rowIdAt(0), 21)

            # Late callback after dispose is ignored
            ctrl.nextPage()
            req5 = source.pendingRequestIds()[-1]
            ctrl.dispose()
            source.dispatch(req5)
            self.assertEqual(ctrl.model().rowIdAt(0), 21)
        finally:
            ctrl.dispose()
            grid.deleteLater()
            _flush()

    def test_cross_page_selection_conflict_undo_and_offline_fallback(self):
        records = [{"id": i + 1, "name": f"doc_{i:02d}", "type_label": "文档", "size_kb": 10.0, "owner": "liber", "status": "ready"} for i in range(10)]
        source = MockPagedDataSource(records=records)
        grid = FluentDataGrid(columns=_file_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(grid, source, columns=_file_columns(), pageSize=5, maxCachedPages=2)
        cleared_events = []
        conflicts = []
        ctrl.selectionCleared.connect(lambda ids, reason: cleared_events.append((ids, reason)))
        ctrl.editConflict.connect(lambda rid, draft, srv, rev: conflicts.append((rid, draft, srv, rev)))
        try:
            ctrl.fetchCurrentPage()
            # Check row 1 on page 1
            ctrl.model().setRowChecked(1, True)
            # Go to page 2 and selectAllVisible -> checks 6..10 while keeping 1 checked!
            ctrl.nextPage()
            grid.selectAllVisible()
            snap = ctrl.selectionSnapshot()
            self.assertEqual(set(snap.pageCheckedRowIds), {6, 7, 8, 9, 10})
            self.assertEqual(set(snap.checkedRowIds), {1, 6, 7, 8, 9, 10})

            # Changing query clears cross-page checks and notifies
            ctrl.setSearchText("doc_")
            self.assertEqual(ctrl.selectionSnapshot().checkedRowIds, ())
            self.assertTrue(cleared_events)

            # Normal commit + undo / redo
            ctrl.submitEdit(1, {"name": "renamed_01"})
            self.assertEqual(ctrl.model().recordById(1)["name"], "renamed_01")
            self.assertEqual(ctrl.model().rowRevision(1), 2)
            self.assertTrue(ctrl.history().canUndo())
            ctrl.undo()
            self.assertEqual(ctrl.model().recordById(1)["name"], "doc_00")
            self.assertEqual(ctrl.model().rowRevision(1), 3)
            ctrl.redo()
            self.assertEqual(ctrl.model().recordById(1)["name"], "renamed_01")

            # Optimistic concurrency conflict retains draft and restores server snapshot
            source.bumpRevision(1, {"name": "server_edited"})
            ctrl.submitEdit(1, {"name": "my_local_draft"})
            self.assertEqual(len(conflicts), 1)
            self.assertEqual(ctrl.retainedDraft(1), {"name": "my_local_draft"})
            self.assertEqual(ctrl.model().recordById(1)["name"], "server_edited")

            # Offline disconnect + fallback to local FluentDataGridModel
            ctrl.disconnectSource()
            self.assertTrue(ctrl.isOffline())
            snapshot = ctrl.fallbackToLocalRecords()
            self.assertEqual(len(snapshot), 5)
            self.assertIs(type(grid.sourceModel()), FluentDataGridModel)
        finally:
            ctrl.dispose()
            grid.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 3. FileManagerPage remote integration + detach back to M9 local
    # ------------------------------------------------------------------
    def test_file_manager_page_remote_mode_integration(self):
        source = MockPagedDataSource(totalSynthetic=100_000)
        page = FileManagerPage(pageSize=100)
        page.show()
        _flush()
        try:
            ctrl = page.attachDataSource(source, pageSize=100, showFilterBuilder=True, maxCachedPages=3)
            _flush()
            self.assertTrue(page.isRemoteMode())
            self.assertIsNotNone(page.filterBuilder())
            self.assertEqual(page.totalRecordCount(), 100_000)
            self.assertEqual(page.pageInfoLabel.text(), "1–100 / 100000")

            # Cross-page check preserved across page turn
            page.grid.setRowChecked(1, True)
            page.nextPage()
            _flush()
            self.assertEqual(page.currentPage(), 2)
            self.assertEqual(page.checkedIds(), [1])
            self.assertEqual(page.selectedLabel.text(), "已选 1 项")

            # FilterBuilder integration narrows remote dataset
            page.filterBuilder().setFilterGroup(
                FilterGroup("AND", (FilterCondition("type_label", FilterOperator.EQ, "文件夹"),))
            )
            _flush()
            self.assertLess(page.totalRecordCount(), 100_000)
            self.assertEqual(page.checkedIds(), [])

            # Error & retry flow
            source.failNextFetch("模拟远端超时")
            page.refresh()
            _flush()
            self.assertIn("模拟远端超时", page.pageInfoLabel.text())
            ctrl.retryLastQuery()
            _flush()
            self.assertIsNone(ctrl.lastError())

            # Detach back to local M9 mode
            page.detachDataSource()
            _flush()
            self.assertFalse(page.isRemoteMode())
            self.assertEqual(page.totalRecordCount(), 128)
        finally:
            page.close()
            page.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 4. DataFormBinder (FluentForm linkage)
    # ------------------------------------------------------------------
    def test_form_binder_drafts_hidden_policy_async_validation_and_close_guard(self):
        form = FluentForm(
            [
                FormFieldSpec("name", "名称", FormFieldType.TEXT, required=True, default="default_name"),
                FormFieldSpec("owner", "负责人", FormFieldType.TEXT, default="liber"),
                FormFieldSpec("notes", "备注", FormFieldType.TEXT, default="orig_note"),
            ]
        )
        binder = DataFormBinder(form, hiddenFieldPolicy=HiddenFieldPolicy.INCLUDE)
        ignored = []
        binder.asyncValidationIgnored.connect(lambda d, k, v: ignored.append((d, k, v)))
        try:
            binder.openDocument("d1", {"name": "alpha", "owner": "vision", "notes": "n1"}, revision=1)
            binder.openDocument("d2", {"name": "beta", "owner": "qa", "notes": "n2"}, revision=1, activate=False)

            # Edit d1, switch to d2, edit d2, switch back -> drafts isolated!
            form.setValue("name", "alpha-draft")
            self.assertTrue(binder.isDirty("d1"))
            binder.switchDocument("d2")
            self.assertEqual(form.value("name"), "beta")
            form.setValue("owner", "qa-lead")
            binder.switchDocument("d1")
            self.assertEqual(form.value("name"), "alpha-draft")
            self.assertEqual(form.value("owner"), "vision")

            # Hidden field value retained on INCLUDE, dropped on OMIT, defaulted on USE_DEFAULT
            form.setValue("notes", "secret-note")
            form.setFieldVisible("notes", False)
            self.assertEqual(binder.buildSubmitPayload("d1")["notes"], "secret-note")
            binder.setHiddenFieldPolicy(HiddenFieldPolicy.OMIT)
            self.assertNotIn("notes", binder.buildSubmitPayload("d1"))
            binder.setHiddenFieldPolicy(HiddenFieldPolicy.USE_DEFAULT)
            self.assertEqual(binder.buildSubmitPayload("d1")["notes"], "orig_note")
            binder.setHiddenFieldPolicy(HiddenFieldPolicy.INCLUDE)

            # Versioned async validation ignores stale & wrong-doc results
            pending = []
            binder.registerAsyncValidator("name", lambda req, cb: pending.append((req, cb)))
            req_old = binder.triggerAsyncValidation("name", "bad")
            req_new = binder.triggerAsyncValidation("name", "good")
            binder.applyAsyncValidationResult(
                AsyncValidationResult(req_new.requestId, "d1", "name", req_new.valueVersion, True, "")
            )
            applied = binder.applyAsyncValidationResult(
                AsyncValidationResult(req_old.requestId, "d1", "name", req_old.valueVersion, False, "过期错误")
            )
            self.assertFalse(applied)
            self.assertEqual(form.fieldError("name"), "")
            self.assertTrue(ignored)

            # Dirty close guard: CANCEL keeps open; SAVE failure keeps open; SAVE success closes
            self.assertFalse(binder.requestClose("d1", lambda _id: DirtyCloseChoice.CANCEL))
            fail_save = lambda _id, _rev, _ch: MutationResult(1, _id, ok=False, error="保存失败")
            self.assertFalse(binder.requestClose("d1", lambda _id: DirtyCloseChoice.SAVE, saveFn=fail_save))
            self.assertTrue(binder.isDirty("d1"))

            # Conflict keeps draft & diffWithServer / reloadLatest work
            conflict_save = lambda _id, _rev, _ch: MutationResult(
                2, _id, ok=False, conflict=True, serverRecord={"name": "server-alpha", "owner": "vision", "notes": "n1"}, serverRevision=2
            )
            ok, _err = binder.commitActive(conflict_save)
            self.assertFalse(ok)
            self.assertEqual(form.value("name"), "alpha-draft")
            self.assertIn("name", binder.diffWithServer("d1"))
            self.assertTrue(binder.reloadLatest("d1"))
            self.assertEqual(form.value("name"), "server-alpha")
            self.assertFalse(binder.isDirty("d1"))

            # Clean close succeeds
            self.assertTrue(binder.requestClose("d1", lambda _id: DirtyCloseChoice.CANCEL))
        finally:
            binder.dispose()
            form.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 5. PropertyInspector (multi-object mixed-value safety)
    # ------------------------------------------------------------------
    def test_property_inspector_mixed_values_never_overwritten(self):
        specs = [
            PropertySpec("name", "名称", group="基础", valueType=PropertyType.TEXT),
            PropertySpec("owner", "负责人", group="基础", valueType=PropertyType.TEXT),
            PropertySpec("size", "大小", group="基础", valueType=PropertyType.INT, minimum=0, maximum=10000),
            PropertySpec("readonly", "只读", group="权限", valueType=PropertyType.BOOL),
        ]
        inspector = PropertyInspector(specs, idField="id")
        committed = []
        inspector.propertiesCommitted.connect(lambda ids, ch: committed.append((ids, ch)))
        try:
            objs = [
                {"id": 1, "name": "A.pcd", "owner": "vision", "size": 100, "readonly": True},
                {"id": 2, "name": "B.pcd", "owner": "vision", "size": 200, "readonly": False},
            ]
            inspector.inspectObjects(objs)
            self.assertEqual(inspector.mixedKeys(), {"name", "size", "readonly"})
            self.assertFalse(inspector.isMixed("owner"))
            self.assertEqual(inspector.propertyGrid().propertyEditor("name").placeholderText(), MIXED_PLACEHOLDER)

            # Edit ONLY common property 'owner' -> untouched mixed fields MUST NOT be overwritten!
            inspector.setPropertyValue("owner", "lidar-team")
            self.assertEqual(inspector.pendingChanges(), {"owner": "lidar-team"})
            self.assertEqual(committed, [([1, 2], {"owner": "lidar-team"})])
            snap = inspector.snapshotObjects()
            self.assertEqual(snap[0]["name"], "A.pcd")
            self.assertEqual(snap[1]["name"], "B.pcd")
            self.assertEqual(snap[0]["size"], 100)
            self.assertEqual(snap[1]["size"], 200)
            self.assertEqual(snap[0]["readonly"], True)
            self.assertEqual(snap[1]["readonly"], False)
            self.assertEqual(snap[0]["owner"], "lidar-team")
            self.assertEqual(snap[1]["owner"], "lidar-team")
        finally:
            inspector.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 6. FluentTreeGrid (lazy on-demand loading)
    # ------------------------------------------------------------------
    def test_tree_grid_lazy_expansion_and_dispose_safety(self):
        pending = []
        roots = [
            TreeGridNode(nodeId="r1", data={"name": "根节点1", "kind": "目录"}, hasChildren=True),
            TreeGridNode(nodeId="r2", data={"name": "根节点2", "kind": "目录"}, hasChildren=True),
        ]
        tree = FluentTreeGrid(
            columns=[("name", "名称"), ("kind", "类型")],
            roots=roots,
            loader=lambda nid, cb: pending.append((nid, cb)),
        )
        try:
            self.assertEqual(tree.model().loadCount, 0)
            r1_idx = tree.model().indexForNodeId("r1")
            self.assertTrue(tree.model().canFetchMore(r1_idx))
            tree.expandNodeById("r1")
            self.assertEqual(tree.model().loadCount, 1)
            self.assertEqual(len(pending), 1)

            nid, cb = pending.pop(0)
            self.assertEqual(nid, "r1")
            cb([TreeGridNode(nodeId="r1-c1", data={"name": "子节点1", "kind": "文件"})])
            self.assertEqual(tree.model().rowCount(r1_idx), 1)
            self.assertTrue(tree.selectNodeById("r1-c1"))
            self.assertEqual(tree.currentNodeId(), "r1-c1")

            # Dispose rejects late loader callback
            tree.expandNodeById("r2")
            _nid2, cb2 = pending.pop(0)
            tree.dispose()
            cb2([TreeGridNode(nodeId="r2-c1", data={"name": "迟到节点", "kind": "文件"})])
            self.assertIsNone(tree.model().nodeById("r2-c1"))
        finally:
            tree.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 7. VirtualListView (100k records, bounded LRU window)
    # ------------------------------------------------------------------
    def test_virtual_list_view_100k_bounded_cache(self):
        def _provider(offset: int, limit: int):
            return [{"id": offset + i + 1, "name": f"row_{offset + i + 1:06d}"} for i in range(limit)]

        vlv = VirtualListView(totalCount=100_000, provider=_provider, pageSize=200, maxCachedPages=3)
        try:
            self.assertEqual(vlv.model().rowCount(), 100_000)
            for row in (0, 500, 10_000, 50_000, 99_999):
                self.assertTrue(vlv.selectRow(row))
                self.assertEqual(vlv.currentItemId(), row + 1)
            self.assertLessEqual(vlv.model().residentPages(), 3)
            self.assertLessEqual(vlv.model().residentItemCount(), 600)
        finally:
            vlv.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 8. FrozenColumnTableView & GroupedDataModel
    # ------------------------------------------------------------------
    def test_frozen_columns_and_grouped_model(self):
        cols = [
            DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER, width=60),
            DataColumn(key="name", title="名称", columnType=DataColumnType.TEXT, width=120),
            DataColumn(key="type_label", title="类型", columnType=DataColumnType.TEXT, width=100),
        ]
        recs = [
            {"id": i + 1, "name": f"f_{i:02d}", "type_label": ("点云" if i % 2 == 0 else "文档")}
            for i in range(50)
        ]
        model = FluentDataGridModel(columns=cols, records=recs, checkable=False, idField="id")
        frozen = FrozenColumnTableView(model, frozenColumnCount=1)
        frozen.resize(400, 200)
        frozen.show()
        _flush()
        try:
            # Shared selection model
            self.assertIs(frozen.frozenView().selectionModel(), frozen.mainView().selectionModel())
            frozen.frozenView().selectRow(5)
            _flush()
            self.assertEqual([i.row() for i in frozen.mainView().selectionModel().selectedRows()], [5])

            # Bidirectional vertical scroll sync
            frozen.mainView().verticalScrollBar().setValue(12)
            _flush()
            self.assertEqual(frozen.frozenView().verticalScrollBar().value(), frozen.mainView().verticalScrollBar().value())
            frozen.frozenView().verticalScrollBar().setValue(4)
            _flush()
            self.assertEqual(frozen.mainView().verticalScrollBar().value(), frozen.frozenView().verticalScrollBar().value())

            # GroupedDataModel
            gm = GroupedDataModel(
                columns=[("name", "名称"), ("id", "ID")],
                records=recs,
                groupBy="type_label",
                idField="id",
            )
            self.assertEqual(gm.groupCount(), 2)
            self.assertEqual(gm.groupSize("点云"), 25)
            self.assertEqual(gm.groupSize("文档"), 25)
            g0 = gm.index(0, 0)
            c0 = gm.index(0, 0, g0)
            self.assertEqual(gm.parent(c0), g0)
            self.assertEqual(gm.data(c0, Qt.UserRole), 1)
        finally:
            frozen.close()
            frozen.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 10. Integration review regressions
    # ------------------------------------------------------------------
    def test_review_cache_hit_prev_page_cancels_inflight_next_page(self):
        records = [
            {"id": i + 1, "name": f"r_{i:02d}", "type_label": "文档", "size_kb": 1.0, "owner": "qa", "status": "ready"}
            for i in range(40)
        ]
        source = MockPagedDataSource(records=records, manualDispatch=True)
        grid = FluentDataGrid(columns=_file_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(grid, source, columns=_file_columns(), pageSize=20, maxCachedPages=3)
        try:
            # Load page 1 (now cached)
            ctrl.fetchCurrentPage()
            source.dispatch(source.pendingRequestIds()[-1])
            self.assertEqual(ctrl.model().rowIdAt(0), 1)
            self.assertEqual(ctrl.pageIndex(), 0)

            # Start async nextPage() to page 2 (in-flight)
            self.assertTrue(ctrl.nextPage())
            self.assertTrue(ctrl.isLoading())
            req_page2 = source.pendingRequestIds()[-1]

            # Immediately prevPage() back to page 1 (CACHE HIT) -> MUST cancel page 2!
            self.assertTrue(ctrl.prevPage())
            self.assertFalse(ctrl.isLoading())
            self.assertEqual(ctrl.pageIndex(), 0)
            self.assertEqual(ctrl.model().rowIdAt(0), 1)
            self.assertGreaterEqual(source.cancelledCount, 1)

            # Late page 2 response arrives -> MUST be ignored; page 1 stays intact!
            source.dispatch(req_page2)
            self.assertEqual(ctrl.pageIndex(), 0)
            self.assertEqual(ctrl.model().rowIdAt(0), 1)
            self.assertEqual(ctrl.ignoredResponseCount, 1)
            # _nextCursor restored from page 1 cache so nextPage() works again
            self.assertTrue(ctrl.hasNextPage())
        finally:
            ctrl.dispose()
            grid.deleteLater()
            _flush()

    def test_review_reentrant_cancel_callback_rejected_and_bounded_state(self):
        class _ReentrantCancelSource(MockPagedDataSource):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.reentrant_fired = 0

            def cancel(self, requestId: int) -> bool:
                entry = self._pending.get(requestId)
                if entry is not None:
                    qobj, cb = entry
                    self.reentrant_fired += 1
                    cb(self._build_response(qobj))
                return super().cancel(requestId)

        records = [
            {"id": i + 1, "name": f"c_{i:02d}", "type_label": "文档", "size_kb": 1.0, "owner": "qa", "status": "ready"}
            for i in range(40)
        ]
        source = _ReentrantCancelSource(records=records, manualDispatch=True)
        grid = FluentDataGrid(columns=_file_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(grid, source, columns=_file_columns(), pageSize=20, maxCachedPages=2)
        try:
            self.assertFalse(hasattr(ctrl, "_acceptedRequestIds"))
            ctrl.fetchCurrentPage()
            source.dispatch(source.pendingRequestIds()[-1])
            self.assertEqual(ctrl.model().rowIdAt(0), 1)

            # Start nextPage() then cancel via setSearchText(..., fetch=False)
            ctrl.nextPage()
            self.assertTrue(ctrl.isLoading())
            ctrl.setSearchText("c_0", fetch=False)
            self.assertEqual(source.reentrant_fired, 1)
            self.assertFalse(ctrl.isLoading())
            # Re-entrant callback during cancel MUST have been rejected
            self.assertEqual(ctrl.model().rowIdAt(0), 1)
            self.assertGreaterEqual(ctrl.ignoredResponseCount, 1)
        finally:
            ctrl.dispose()
            grid.deleteLater()
            _flush()

    def test_review_fast_double_click_next_page_no_cursor_corruption(self):
        records = [
            {"id": i + 1, "name": f"d_{i:02d}", "type_label": "文档", "size_kb": 1.0, "owner": "qa", "status": "ready"}
            for i in range(60)
        ]
        source = MockPagedDataSource(records=records, manualDispatch=True)
        grid = FluentDataGrid(columns=_file_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(grid, source, columns=_file_columns(), pageSize=20, maxCachedPages=3)
        try:
            ctrl.fetchCurrentPage()
            source.dispatch(source.pendingRequestIds()[-1])
            self.assertEqual(ctrl.requestCount, 1)

            # First nextPage() initiates fetch for page 2
            self.assertTrue(ctrl.nextPage())
            self.assertEqual(ctrl.pageIndex(), 1)
            self.assertEqual(ctrl.requestCount, 2)

            # Rapid second click while page 2 is still in-flight MUST be blocked
            self.assertFalse(ctrl.nextPage())
            self.assertEqual(ctrl.pageIndex(), 1)
            self.assertEqual(ctrl.requestCount, 2)

            source.dispatch(source.pendingRequestIds()[-1])
            self.assertEqual(ctrl.model().rowIdAt(0), 21)
            self.assertTrue(ctrl.nextPage())
            source.dispatch(source.pendingRequestIds()[-1])
            self.assertEqual(ctrl.model().rowIdAt(0), 41)
            self.assertEqual(ctrl.pageIndex(), 2)
        finally:
            ctrl.dispose()
            grid.deleteLater()
            _flush()

    def test_review_sync_fetch_exception_duplicate_callback_and_fetch_false_loading(self):
        class _EdgeCaseSource(MockPagedDataSource):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.mode = "normal"

            def fetch(self, query, callback):
                if self.mode == "raise":
                    raise RuntimeError("同步 fetch 异常")
                if self.mode == "double":
                    resp = self._build_response(query)
                    callback(resp)
                    callback(resp)  # Duplicate synchronous callback
                    return
                super().fetch(query, callback)

        records = [
            {"id": i + 1, "name": f"e_{i:02d}", "type_label": "文档", "size_kb": 1.0, "owner": "qa", "status": "ready"}
            for i in range(40)
        ]
        source = _EdgeCaseSource(records=records)
        grid = FluentDataGrid(columns=_file_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(grid, source, columns=_file_columns(), pageSize=20, maxCachedPages=2)
        failures = []
        ctrl.loadFailed.connect(lambda err, _q: failures.append(err))
        try:
            # Duplicate synchronous callback: 1st accepted, 2nd ignored
            source.mode = "double"
            ctrl.fetchCurrentPage()
            self.assertEqual(ctrl.acceptedResponseCount, 1)
            self.assertEqual(ctrl.ignoredResponseCount, 1)
            self.assertFalse(ctrl.isLoading())
            self.assertEqual(grid.recordCount(), 20)

            # Synchronous fetch exception clears loading and preserves usable rows
            source.mode = "raise"
            ctrl.refresh()
            self.assertFalse(ctrl.isLoading())
            self.assertEqual(len(failures), 1)
            self.assertIn("同步 fetch 异常", ctrl.lastError())
            self.assertEqual(grid.recordCount(), 20)

            # fetch=False clears loading when cancelling an active manual fetch
            source.mode = "normal"
            source._manualDispatch = True
            ctrl.refresh()
            self.assertTrue(ctrl.isLoading())
            ctrl.setFilters(None, fetch=False)
            self.assertFalse(ctrl.isLoading())
        finally:
            ctrl.dispose()
            grid.deleteLater()
            _flush()

    def test_review_thread_callback_marshaled_to_gui_thread(self):
        class _ThreadedSource(MockPagedDataSource):
            def fetch(self, query, callback):
                resp = self._build_response(query)
                t = threading.Thread(target=lambda: (time.sleep(0.01), callback(resp)), daemon=True)
                t.start()

            def commitUpdate(self, request, callback):
                results = []
                super().commitUpdate(request, lambda r: results.append(r))
                t = threading.Thread(target=lambda: (time.sleep(0.01), callback(results[0])), daemon=True)
                t.start()

        records = [
            {"id": i + 1, "name": f"t_{i:02d}", "type_label": "文档", "size_kb": 1.0, "owner": "qa", "status": "ready"}
            for i in range(10)
        ]
        source = _ThreadedSource(records=records)
        grid = FluentDataGrid(columns=_file_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(grid, source, columns=_file_columns(), pageSize=5, maxCachedPages=2)
        gui_thread = QApplication.instance().thread()
        loaded_threads = []
        edited_threads = []
        ctrl.pageLoaded.connect(lambda _r: loaded_threads.append(QThread.currentThread()))
        ctrl.editCommitted.connect(lambda _id, _ch, _rev: edited_threads.append(QThread.currentThread()))
        try:
            ctrl.fetchCurrentPage()
            deadline = time.monotonic() + 2.0
            while not loaded_threads and time.monotonic() < deadline:
                _flush()
                time.sleep(0.005)
            self.assertEqual(loaded_threads, [gui_thread])
            self.assertEqual(grid.recordCount(), 5)

            ctrl.submitEdit(1, {"name": "threaded_edit"})
            deadline = time.monotonic() + 2.0
            while not edited_threads and time.monotonic() < deadline:
                _flush()
                time.sleep(0.005)
            self.assertEqual(edited_threads, [gui_thread])
            self.assertEqual(ctrl.model().recordById(1)["name"], "threaded_edit")
        finally:
            ctrl.dispose()
            grid.deleteLater()
            _flush()

    def test_review_cross_page_edit_failure_draft_cache_coherence_and_retry(self):
        class _ControllableMutationSource(MockPagedDataSource):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.pending_mutations = []
                self.raise_on_commit = False

            def commitUpdate(self, request, callback):
                if self.raise_on_commit:
                    raise RuntimeError("同步保存异常")
                self.pending_mutations.append((request, callback))

            def resolve_mutation(self, index: int, *, fail: str = None, conflict_rec=None, conflict_rev=None, keep=False):
                req, cb = self.pending_mutations[index]
                if not keep:
                    self.pending_mutations.pop(index)
                if fail is not None:
                    cb(MutationResult(req.requestId, req.rowId, ok=False, error=fail))
                elif conflict_rec is not None:
                    cb(MutationResult(req.requestId, req.rowId, ok=False, conflict=True, serverRecord=conflict_rec, serverRevision=conflict_rev, error="conflict"))
                else:
                    super().commitUpdate(req, cb)

        records = [
            {"id": i + 1, "name": f"m_{i:02d}", "type_label": "文档", "size_kb": 1.0, "owner": "qa", "status": "ready"}
            for i in range(10)
        ]
        source = _ControllableMutationSource(records=records)
        grid = FluentDataGrid(columns=_file_columns(), records=[], idField="id")
        ctrl = PagedDataSourceController(grid, source, columns=_file_columns(), pageSize=5, maxCachedPages=3)
        edit_failures = []
        ctrl.editFailed.connect(lambda rid, err: edit_failures.append((rid, err)))
        try:
            ctrl.fetchCurrentPage()
            self.assertEqual(ctrl.model().rowIdAt(0), 1)

            # Submit async edit for row 1 on page 1, then immediately flip to page 2
            ctrl.submitEdit(1, {"name": "page1_draft"})
            self.assertTrue(ctrl.nextPage())
            self.assertEqual(ctrl.model().rowIdAt(0), 6)

            # Mutation fails while user is on page 2 -> draft retained, page 2 undisturbed
            source.resolve_mutation(0, fail="网络中断")
            self.assertEqual(len(edit_failures), 1)
            self.assertEqual(ctrl.retainedDraft(1), {"name": "page1_draft"})
            self.assertEqual(ctrl.retainedDrafts(), {1: {"name": "page1_draft"}})
            self.assertEqual(ctrl.model().rowIdAt(0), 6)

            # Retry draft from page 2 -> succeeds & patches cached page 1!
            self.assertTrue(ctrl.retryDraft(1))
            source.resolve_mutation(0, keep=True)
            # Duplicate mutation callback ignored
            source.resolve_mutation(0)
            self.assertEqual(ctrl.ignoredMutationCount, 1)
            self.assertIsNone(ctrl.retainedDraft(1))

            # Flip back to page 1 (cache hit!) -> MUST show patched value & revision 2
            self.assertTrue(ctrl.prevPage())
            self.assertEqual(ctrl.model().recordById(1)["name"], "page1_draft")
            self.assertEqual(ctrl.model().rowRevision(1), 2)

            # Conflict + retryDraft(useServerRevision=True)
            ctrl.submitEdit(1, {"name": "local_override"})
            source.bumpRevision(1, {"name": "srv_v3"})
            source.resolve_mutation(0, conflict_rec={"id": 1, "name": "srv_v3", "type_label": "文档", "size_kb": 1.0, "owner": "qa", "status": "ready"}, conflict_rev=3)
            self.assertEqual(ctrl.retainedDraft(1), {"name": "local_override"})
            self.assertEqual(ctrl.retainedDraftRevision(1), 3)
            self.assertTrue(ctrl.retryDraft(1, useServerRevision=True))
            source.resolve_mutation(0)
            self.assertEqual(ctrl.model().recordById(1)["name"], "local_override")
            self.assertEqual(ctrl.model().rowRevision(1), 4)

            # Synchronous commitUpdate exception retains draft cleanly
            source.raise_on_commit = True
            ctrl.submitEdit(1, {"name": "raise_draft"})
            self.assertEqual(ctrl.retainedDraft(1), {"name": "raise_draft"})
            self.assertTrue(ctrl.discardDraft(1))
            self.assertIsNone(ctrl.retainedDraft(1))
        finally:
            ctrl.dispose()
            grid.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 9. Runnable demo smoke test
    # ------------------------------------------------------------------
    def test_demo_window_smoke(self):
        win = build_demo_window()
        try:
            self.assertIsNotNone(win)
        finally:
            for fm in win.findChildren(FileManagerPage):
                if fm.dataController() is not None:
                    fm.dataController().dispose()
            win.close()
            win.deleteLater()
            _flush()


if __name__ == "__main__":
    unittest.main()
