# coding:utf-8
"""Offline regression tests for M14.3 and M14.4 B & D workspace components."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QByteArray, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

import qfluentwidgets as qfw
from qfluentwidgets import (
    CommandManager,
    CommandPalette,
    FluentDockHost,
    FluentDockWidget,
    ResponsiveCommandBar,
)
from qfluentwidgets.components.workspace import (
    AutoHideDockManager,
    AutoHideSide,
    CloseDecision,
    CompactPane,
    DataViewSnapshot,
    DocumentSnapshot,
    DocumentTabView,
    LogConsole,
    LogLevel,
    NotificationCenter,
    NotificationLevel,
    PresetStore,
    ResponsiveWorkspace,
    ScreenReference,
    SnapshotValidationError,
    TaskCancelToken,
    TaskCenter,
    TaskStatus,
    UndoCommand,
    UndoRedoManager,
    UnsupportedSchemaError,
    WORKSPACE_SCHEMA_VERSION,
    WorkspaceManager,
    WorkspaceSnapshot,
    atomicWriteJson,
    clampRectToScreens,
    resolveDataViewAnchor,
)

_APP = None


def _get_app():
    global _APP
    inst = QApplication.instance()
    if inst is None:
        inst = QApplication([])
    _APP = inst
    return inst


def _pump(ms: int = 10):
    app = _get_app()
    app.processEvents()
    if ms > 0:
        QTest.qWait(ms)
    app.processEvents()


def _make_dock(host: FluentDockHost, name: str, title: str) -> FluentDockWidget:
    body = QWidget(host)
    lay = QVBoxLayout(body)
    edit = QLineEdit(body)
    edit.setObjectName(f"edit_{name}")
    lay.addWidget(edit)
    return FluentDockWidget(title, host, objectName=name, widget=body)


class _DocPage(QWidget):
    def __init__(self, doc_id: str, text: str = "", filter_text: str = "", parent=None):
        super().__init__(parent)
        self.doc_id = doc_id
        lay = QVBoxLayout(self)
        self.filter_edit = QLineEdit(filter_text, self)
        self.filter_edit.setObjectName(f"filter_{doc_id}")
        self.text_edit = QPlainTextEdit(text, self)
        self.text_edit.setObjectName(f"text_{doc_id}")
        lay.addWidget(self.filter_edit)
        lay.addWidget(self.text_edit)

    def capture(self) -> dict:
        return {"text": self.text_edit.toPlainText(), "filter": self.filter_edit.text()}

    def apply(self, draft: dict):
        if "text" in draft:
            self.text_edit.setPlainText(str(draft["text"]))
        if "filter" in draft:
            self.filter_edit.setText(str(draft["filter"]))


class TestM14IsolationAndImports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_explicit_subpackage_no_global_pollution_no_numpy(self):
        # Verify global top-level package does NOT re-export workspace classes
        for name in (
            "WorkspaceManager",
            "DocumentTabView",
            "AutoHideDockManager",
            "TaskCenter",
            "LogConsole",
            "NotificationCenter",
            "UndoRedoManager",
        ):
            self.assertFalse(hasattr(qfw, name), f"Unexpected global export: {name}")

        repo_root = str(Path(__file__).resolve().parents[1])
        env = dict(os.environ)
        env["PYTHONPATH"] = repo_root
        env["QT_QPA_PLATFORM"] = "offscreen"
        code = (
            "import sys; sys.modules['numpy'] = None; "
            "from qfluentwidgets.components.workspace import ("
            "WorkspaceManager, DocumentTabView, WorkspaceSnapshot, PresetStore, "
            "AutoHideDockManager, UndoRedoManager, TaskCenter, LogConsole, NotificationCenter"
            "); print('OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("OK", proc.stdout)


class TestM14SnapshotAndPresetStore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_snapshot_roundtrip_and_validation(self):
        snap = WorkspaceSnapshot(
            presetId="eng",
            presetName="工程布局",
            hostVersion=2,
            dockNames=["dock_left", "dock_right"],
            windowRect={"x": 100, "y": 80, "w": 1200, "h": 700},
            floatingDockRects={"dock_right": {"x": 2000, "y": 100, "w": 360, "h": 500}},
            screens=[
                ScreenReference(name="Primary", x=0, y=0, w=1920, h=1080, primary=True),
                ScreenReference(name="Second", x=1920, y=0, w=1920, h=1080, primary=False),
            ],
            documents=[
                DocumentSnapshot(
                    documentId="doc-1",
                    docType="grid",
                    title="文档 1",
                    order=0,
                    viewState={"zoom": 1.25},
                    draft={"text": "unsaved"},
                    dirty=True,
                    dataView=DataViewSnapshot(
                        documentId="doc-1",
                        query={"filter": "level:err"},
                        columnOrder=["id", "name"],
                        columnWidths={"id": 80, "name": 240},
                        selectedRecordIds=["r1", "r2"],
                        currentRecordId="r1",
                        anchorRecordId="r1",
                        anchorOffset=12,
                        scrollPosition=40,
                    ),
                )
            ],
            activeDocumentId="doc-1",
            focusedDockOrWidget="text_doc-1",
        )
        snap.setLayoutStateBytes(QByteArray(b"\x01\x02\x03layout"))
        snap.setWindowGeometryBytes(QByteArray(b"\x04\x05geom"))

        raw_json = snap.toJson()
        restored = WorkspaceSnapshot.fromJson(raw_json)
        self.assertEqual(restored.schemaVersion, WORKSPACE_SCHEMA_VERSION)
        self.assertEqual(restored.presetId, "eng")
        self.assertEqual(bytes(restored.layoutStateBytes().data()), b"\x01\x02\x03layout")
        self.assertEqual(bytes(restored.windowGeometryBytes().data()), b"\x04\x05geom")
        self.assertEqual(restored.documents[0].draft, {"text": "unsaved"})
        self.assertEqual(restored.documents[0].dataView.columnWidths["name"], 240)

        # Duplicate dockNames rejected
        bad = snap.clone()
        bad.dockNames = ["dock_a", "dock_a"]
        with self.assertRaises(SnapshotValidationError):
            bad.validate()

        # Unknown schemaVersion raises UnsupportedSchemaError and preserves raw data
        raw_dict = snap.toDict()
        raw_dict["schemaVersion"] = 999
        raw_dict["futureField"] = "keep-me"
        with self.assertRaises(UnsupportedSchemaError) as ctx:
            WorkspaceSnapshot.fromDict(raw_dict)
        self.assertEqual(ctx.exception.foundVersion, 999)
        self.assertEqual(ctx.exception.rawData["futureField"], "keep-me")

    def test_preset_store_atomic_write_corrupt_and_unknown_version_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "presets.json"
            store = PresetStore()
            store.savePreset(WorkspaceSnapshot(presetId="std", presetName="标准", dockNames=["d1"]))
            store.saveToFile(path)
            self.assertTrue(path.exists())
            # No leftover temp files
            self.assertEqual(list(Path(tmp).glob(".ws_tmp_*")), [])

            # Inject unknown-version preset alongside valid preset
            data = json.loads(path.read_text(encoding="utf-8"))
            data["presets"]["future"] = {
                "schemaVersion": 42,
                "presetId": "future",
                "presetName": "未来版本",
                "custom": True,
            }
            atomicWriteJson(path, data)

            store2 = PresetStore()
            self.assertTrue(store2.loadFromFile(path))
            self.assertTrue(store2.hasPreset("std"))
            self.assertIn("future", store2.preservedRawPresets())
            self.assertTrue(any("42" in w for w in store2.warnings()))

            # Saving preserves unknown-version preset untouched
            store2.saveToFile(path)
            reloaded = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(reloaded["presets"]["future"]["schemaVersion"], 42)
            self.assertTrue(reloaded["presets"]["future"]["custom"])

            # Corrupt file does NOT wipe existing presets
            corrupt = Path(tmp) / "corrupt.json"
            corrupt.write_text("{not-valid-json", encoding="utf-8")
            self.assertFalse(store2.loadFromFile(corrupt))
            self.assertTrue(store2.hasPreset("std"))
            self.assertTrue(store2.lastError())

            # Unsupported root schemaVersion does NOT wipe existing presets
            future_root = Path(tmp) / "future_root.json"
            atomicWriteJson(future_root, {"schemaVersion": 99, "presets": {}})
            self.assertFalse(store2.loadFromFile(future_root))
            self.assertTrue(store2.hasPreset("std"))

            # Rename / delete
            self.assertTrue(store2.renamePreset("std", "新名称"))
            self.assertEqual(store2.getPreset("std").presetName, "新名称")
            self.assertTrue(store2.deletePreset("std"))
            self.assertFalse(store2.hasPreset("std"))


class TestM14CrossScreenAndRestoreOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_clamp_rect_to_screens(self):
        primary = {"name": "P1", "x": 0, "y": 0, "w": 1920, "h": 1080, "primary": True}
        secondary = {"name": "P2", "x": 1920, "y": 0, "w": 1920, "h": 1080, "primary": False}

        # On secondary monitor while connected -> untouched
        rect = {"x": 2100, "y": 120, "w": 800, "h": 600}
        res, changed = clampRectToScreens(rect, [primary, secondary])
        self.assertFalse(changed)
        self.assertEqual(res, rect)

        # Secondary monitor disconnected -> pulled back into primary visible bounds
        res2, changed2 = clampRectToScreens(rect, [primary])
        self.assertTrue(changed2)
        self.assertGreaterEqual(res2["x"], 0)
        self.assertLessEqual(res2["x"] + res2["w"], 1920)
        self.assertGreaterEqual(res2["y"], 0)
        self.assertLessEqual(res2["y"] + res2["h"], 1080)

        # Oversized window clamped to screen size
        huge = {"x": -500, "y": -200, "w": 3000, "h": 2000}
        res3, changed3 = clampRectToScreens(huge, [primary])
        self.assertTrue(changed3)
        self.assertEqual(res3, {"x": 0, "y": 0, "w": 1920, "h": 1080})

    def test_resolve_data_view_anchor_fallbacks(self):
        ids = ["a", "b", "c", "d"]
        self.assertEqual(resolveDataViewAnchor(ids, targetId="c", anchorId="b", previousIndex=1), ("c", 2))
        self.assertEqual(resolveDataViewAnchor(ids, targetId="gone", anchorId="b", previousIndex=0), ("b", 1))
        self.assertEqual(resolveDataViewAnchor(ids, targetId="gone", anchorId="gone2", previousIndex=2), ("c", 2))
        self.assertEqual(resolveDataViewAnchor(ids, targetId="gone", anchorId=None, previousIndex=99), ("d", 3))
        self.assertEqual(resolveDataViewAnchor([], targetId="a"), (None, -1))

    def test_strict_restore_order_cross_screen_and_rollback(self):
        win = QMainWindow()
        win.setObjectName("mainWin")
        win.resize(900, 600)
        host = FluentDockHost(win)
        win.setCentralWidget(host)

        d1 = _make_dock(host, "dock_a", "面板 A")
        host.addDock(d1, Qt.DockWidgetArea.LeftDockWidgetArea)

        tabs = DocumentTabView(host)
        tabs.setDraftHandlers(
            capture=lambda rec: rec.widget.capture() if isinstance(rec.widget, _DocPage) else None,
            apply=lambda rec, d: rec.widget.apply(d) if isinstance(rec.widget, _DocPage) else None,
        )
        host.setCentralWidget(tabs)
        cm = CommandManager(host)
        undo = UndoRedoManager(host)
        ws = WorkspaceManager(
            host,
            documentTabs=tabs,
            commandManager=cm,
            undoManager=undo,
            window=win,
        )
        ws.registerStandardCommands()

        created_docks = []

        def _dock_factory(name: str):
            created_docks.append(name)
            return _make_dock(host, name, f"动态 {name}")

        ws.setDockFactory(_dock_factory)
        ws.setDocumentResolver(
            lambda ds: None if ds.documentId == "doc-missing" else _DocPage(ds.documentId, "loaded")
        )

        primary = ScreenReference(name="P1", x=0, y=0, w=1280, h=720, primary=True)
        ws.setScreenProvider(lambda: [primary])

        # Capture baseline & default layout
        page_a = _DocPage("doc-a", "hello", "f:1")
        tabs.openDocument("doc-a", page_a, "文档 A", dataView=DataViewSnapshot(
            documentId="doc-a",
            query={"q": "x"},
            selectedRecordIds=["r1", "r2"],
            currentRecordId="r2",
            anchorRecordId="r1",
            anchorOffset=8,
            scrollPosition=30,
        ))
        host.captureDefaultLayout()
        snap = ws.captureSnapshot("p1", "预设一")
        # Simulate second monitor coordinates & an extra dock + missing doc + focus target
        snap.dockNames.append("dock_dynamic")
        snap.windowRect = {"x": 2100, "y": 50, "w": 900, "h": 600}
        snap.documents.append(DocumentSnapshot(documentId="doc-missing", title="缺失文档", order=1))
        snap.focusedDockOrWidget = "filter_doc-a"

        # Add a floating dock parked on disconnected monitor
        d_float = _make_dock(host, "dock_float", "浮动面板")
        host.addDock(d_float, Qt.DockWidgetArea.RightDockWidgetArea)
        d_float.setFloating(True)
        d_float.setGeometry(QRect(2400, 100, 300, 240))
        snap.dockNames.append("dock_float")
        snap.floatingDockRects["dock_float"] = {"x": 2400, "y": 100, "w": 300, "h": 240}
        snap.setLayoutStateBytes(host.saveLayoutState())

        before_refreshes = ws.commandRefreshCount()
        report = ws.restoreSnapshot(snap)
        self.assertTrue(report.ok)
        self.assertEqual(
            report.steps,
            [
                "validate_schema",
                "capture_rollback",
                "ensure_docks",
                "restore_layout",
                "load_documents",
                "schedule_data_views",
                "restore_focus",
                "refresh_commands",
            ],
        )
        # Exactly one coalesced command refresh at end
        self.assertEqual(ws.commandRefreshCount(), before_refreshes + 1)
        # Dynamic dock created BEFORE restoreLayoutState
        self.assertIn("dock_dynamic", created_docks)
        self.assertIsNotNone(host.dockWidget("dock_dynamic"))
        # Missing document reported
        self.assertEqual(report.missingDocuments, ["doc-missing"])
        # Both main window & floating dock clamped back to primary monitor
        self.assertIn("mainWin", report.adjustedWindows)
        self.assertIn("dock_float", report.adjustedWindows)
        self.assertLessEqual(win.geometry().right(), 1280)
        self.assertLessEqual(d_float.geometry().right(), 1280)
        # Deferred data view ready notification
        self.assertIn("doc-a", report.deferredDataViews)
        ready = ws.notifyDataReady("doc-a", ["r1", "r3"], previousIndex=1)
        self.assertEqual(ready["resolvedRecordId"], "r1")
        self.assertEqual(ready["selectedRecordIds"], ["r1"])
        # Unknown schema rejected without changing active preset or docs
        events = []
        ws.unsupportedSchemaDetected.connect(lambda found, sup: events.append((found, sup)))
        bad_dict = snap.toDict()
        bad_dict["schemaVersion"] = 77
        bad_report = ws.restoreSnapshot(bad_dict)
        self.assertFalse(bad_report.ok)
        self.assertEqual(bad_report.errorType, "unsupported_schema")
        self.assertEqual(events, [(77, WORKSPACE_SCHEMA_VERSION)])
        self.assertEqual(ws.activePresetId(), "p1")

        # Corrupt layout state triggers rollback
        corrupt_snap = snap.clone()
        corrupt_snap.setLayoutStateBytes(QByteArray(b"not-a-valid-qt-state"))
        rb_report = ws.restoreSnapshot(corrupt_snap)
        self.assertFalse(rb_report.ok)
        self.assertTrue(rb_report.rolledBack or rb_report.usedDefaultLayout)
        self.assertIn("rollback", rb_report.steps)

        win.close()


class TestM14DocumentTabsAndCommandSync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_dual_doc_draft_isolation_dirty_close_and_save_failure(self):
        tabs = DocumentTabView()
        tabs.setDraftHandlers(
            capture=lambda rec: rec.widget.capture(),
            apply=lambda rec, d: rec.widget.apply(d),
        )
        pa = _DocPage("a", "alpha", "cat:A")
        pb = _DocPage("b", "beta", "cat:B")
        tabs.openDocument("a", pa, "文档 A")
        tabs.openDocument("b", pb, "文档 B")

        # Edit doc B while active, switch to A, edit A -> isolated drafts & filters
        pb.text_edit.setPlainText("beta-draft")
        tabs.setDocumentDirty("b", True)
        tabs.activateDocument("a")
        pa.text_edit.setPlainText("alpha-draft")
        tabs.setDocumentDirty("a", True)
        tabs.activateDocument("b")

        self.assertEqual(tabs.documentDraft("a"), {"text": "alpha-draft", "filter": "cat:A"})
        self.assertEqual(tabs.documentDraft("b"), {"text": "beta-draft", "filter": "cat:B"})
        self.assertEqual(pa.filter_edit.text(), "cat:A")
        self.assertEqual(pb.filter_edit.text(), "cat:B")

        # Dirty tab label has indicator
        self.assertTrue(tabs.tabBar.tabText(0).startswith("● "))

        # CANCEL keeps dirty doc open
        tabs.setCloseConfirmHandler(lambda _r: CloseDecision.CANCEL)
        self.assertFalse(tabs.closeDocument("b"))
        self.assertTrue(tabs.hasDocument("b"))

        # SAVE where handler fails keeps doc open & dirty
        tabs.setCloseConfirmHandler(lambda _r: CloseDecision.SAVE)
        tabs.setSaveHandler(lambda _r: False)
        self.assertFalse(tabs.closeDocument("b"))
        self.assertTrue(tabs.hasDocument("b"))
        self.assertTrue(tabs.isDocumentDirty("b"))

        # SAVE succeeds -> clears dirty and closes
        tabs.setSaveHandler(lambda _r: True)
        self.assertTrue(tabs.closeDocument("b"))
        self.assertFalse(tabs.hasDocument("b"))

        # DISCARD closes dirty doc A
        tabs.setCloseConfirmHandler(lambda _r: CloseDecision.DISCARD)
        self.assertTrue(tabs.closeDocument("a"))
        self.assertEqual(tabs.count(), 0)

    def test_document_reorder_and_snapshot_order(self):
        tabs = DocumentTabView()
        tabs.openDocument("doc-1", _DocPage("1"), "一")
        tabs.openDocument("doc-2", _DocPage("2"), "二")
        tabs.openDocument("doc-3", _DocPage("3"), "三")
        tabs.activateDocument("doc-2")

        self.assertTrue(tabs.moveDocument(0, 2))
        self.assertEqual(tabs.documentIds(), ["doc-2", "doc-3", "doc-1"])
        self.assertEqual(tabs.activeDocumentId(), "doc-2")

        tabs.reorderDocuments(["doc-3", "doc-1", "doc-2"])
        self.assertEqual(tabs.documentIds(), ["doc-3", "doc-1", "doc-2"])
        snaps = tabs.exportDocumentSnapshots()
        self.assertEqual([s.documentId for s in snaps], ["doc-3", "doc-1", "doc-2"])
        self.assertEqual([s.order for s in snaps], [0, 1, 2])

    def test_restore_never_discards_dirty_draft(self):
        host = FluentDockHost()
        tabs = DocumentTabView(host)
        tabs.setDraftHandlers(
            capture=lambda rec: rec.widget.capture(),
            apply=lambda rec, d: rec.widget.apply(d),
        )
        host.setCentralWidget(tabs)
        ws = WorkspaceManager(host, documentTabs=tabs)
        ws.setDocumentResolver(lambda ds: _DocPage(ds.documentId, "from-snap"))

        p_dirty = _DocPage("dirty-doc", "user unsaved text", "f")
        tabs.openDocument("dirty-doc", p_dirty, "脏文档", dirty=True)
        snap = WorkspaceSnapshot(
            presetId="clean",
            documents=[DocumentSnapshot(documentId="other", title="其他文档", order=0)],
            activeDocumentId="other",
        )
        report = ws.restoreSnapshot(snap, preserveDirtyDrafts=True)
        self.assertTrue(report.ok)
        self.assertTrue(tabs.hasDocument("dirty-doc"))
        self.assertIn("dirty-doc", report.preservedDraftDocuments)
        self.assertEqual(tabs.documentDraft("dirty-doc")["text"], "user unsaved text")

    def test_three_command_surfaces_share_action_and_execute_once(self):
        win = QWidget()
        host = FluentDockHost(win)
        tabs = DocumentTabView(host)
        host.setCentralWidget(tabs)
        cm = CommandManager(win)
        undo = UndoRedoManager(win)
        ws = WorkspaceManager(host, documentTabs=tabs, commandManager=cm, undoManager=undo, window=win)

        save_calls = []
        tabs.setSaveHandler(lambda rec: (save_calls.append(rec.documentId), True)[1])
        tabs.openDocument("d1", _DocPage("d1", "v1"), "D1", dirty=True)

        ws.registerStandardCommands()
        menu = QMenu(win)
        bar = ResponsiveCommandBar(win)
        palette = CommandPalette(cm, win)
        ws.bindCommandSurfaces(menu=menu, commandBar=bar, hostWidget=win)

        save_act = cm.action(WorkspaceManager.CMD_DOC_SAVE)
        self.assertIsNotNone(save_act)
        self.assertTrue(save_act.isEnabled())
        self.assertIn(save_act, menu.actions())
        self.assertIn(save_act, bar.actions())

        # Entry 1: Menu action
        menu_act = [a for a in menu.actions() if a is save_act][0]
        menu_act.trigger()
        self.assertEqual(len(save_calls), 1)
        self.assertFalse(tabs.isDocumentDirty("d1"))
        self.assertFalse(save_act.isEnabled())

        # Entry 2: CommandBar action
        tabs.setDocumentDirty("d1", True)
        self.assertTrue(save_act.isEnabled())
        bar_act = [a for a in bar.actions() if a is save_act][0]
        bar_act.trigger()
        self.assertEqual(len(save_calls), 2)

        # Entry 3: CommandPalette execution
        tabs.setDocumentDirty("d1", True)
        self.assertTrue(palette.executeCommand(WorkspaceManager.CMD_DOC_SAVE))
        self.assertEqual(len(save_calls), 3)

        # Undo/redo command state synced per active document
        state = {"v": 0}
        undo.record("加一", lambda: state.__setitem__("v", 0), lambda: state.__setitem__("v", 1), documentId="d1")
        undo_act = cm.action(WorkspaceManager.CMD_EDIT_UNDO)
        redo_act = cm.action(WorkspaceManager.CMD_EDIT_REDO)
        self.assertTrue(undo_act.isEnabled())
        self.assertFalse(redo_act.isEnabled())
        self.assertIn("加一", undo_act.text())
        undo_act.trigger()
        self.assertEqual(state["v"], 0)
        self.assertFalse(undo_act.isEnabled())
        self.assertTrue(redo_act.isEnabled())
        redo_act.trigger()
        self.assertEqual(state["v"], 1)


class TestM14ExtensionsD(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_auto_hide_dock_keyboard_recovery_and_pin_unpin(self):
        host = FluentDockHost()
        central = QLineEdit(host)
        central.setObjectName("centralEdit")
        mgr = AutoHideDockManager(centralWidget=central, parent=host, dockHost=host)
        host.setCentralWidget(mgr)

        panel = QWidget(host)
        panel_lay = QVBoxLayout(panel)
        panel_input = QLineEdit(panel)
        panel_input.setObjectName("panelInput")
        panel_lay.addWidget(panel_input)

        dock = FluentDockWidget("工具箱", host, objectName="dock_tools", widget=panel)
        host.addDock(dock, Qt.DockWidgetArea.LeftDockWidgetArea)
        mgr.attachFluentDock(dock, side=AutoHideSide.LEFT, shortcut="Alt+1", autoHide=True)

        host.resize(800, 500)
        host.show()
        _pump(20)

        self.assertFalse(mgr.isPinned("dock_tools"))
        strip_btn = mgr.stripButton("dock_tools")
        self.assertIsNotNone(strip_btn)
        self.assertTrue(strip_btn.isVisible())

        # Expand via keyboard Enter on strip button
        strip_btn.setFocus()
        _pump(10)
        QTest.keyClick(strip_btn, Qt.Key.Key_Return)
        _pump(15)
        self.assertEqual(mgr.activeDockId(), "dock_tools")
        self.assertTrue(mgr._popup.isVisible())

        # Press Esc inside popup -> collapses & restores focus to strip button
        QTest.keyClick(panel_input, Qt.Key.Key_Escape)
        _pump(15)
        self.assertIsNone(mgr.activeDockId())
        self.assertFalse(mgr._popup.isVisible())
        self.assertIs(host.focusWidget(), strip_btn)

        # Expand again via Space key and collapse via toggle
        QTest.keyClick(strip_btn, Qt.Key.Key_Space)
        _pump(15)
        self.assertEqual(mgr.activeDockId(), "dock_tools")
        self.assertTrue(mgr.collapseActive(restoreFocus=True))
        self.assertIs(host.focusWidget(), strip_btn)

        # Pin -> re-attaches widget back into native FluentDockWidget
        self.assertTrue(mgr.setPinned("dock_tools", True))
        self.assertIs(dock.widget(), panel)
        self.assertFalse(strip_btn.isVisible())
        state = mgr.exportState()
        self.assertTrue(state["dock_tools"]["pinned"])

        # Restore state back to unpinned
        mgr.restoreState({"dock_tools": {"pinned": False, "popupSize": 260}})
        self.assertFalse(mgr.isPinned("dock_tools"))
        self.assertTrue(strip_btn.isVisible())
        host.close()

    def test_undo_redo_isolation_merge_and_macro(self):
        mgr = UndoRedoManager()
        a_val = {"n": 0}
        b_val = {"n": 100}
        mgr.setActiveDocument("a")
        mgr.record("a1", lambda: a_val.__setitem__("n", 0), lambda: a_val.__setitem__("n", 1), mergeId="m")
        mgr.record("a2", lambda: a_val.__setitem__("n", 1), lambda: a_val.__setitem__("n", 2), mergeId="m")
        a_val["n"] = 2
        self.assertEqual(mgr.stack("a").undoCount(), 1)

        mgr.setActiveDocument("b")
        self.assertFalse(mgr.canUndo())
        with mgr.macro("batch"):
            mgr.record("b1", lambda: b_val.__setitem__("n", 100), lambda: b_val.__setitem__("n", 101))
            mgr.record("b2", lambda: b_val.__setitem__("n", 101), lambda: b_val.__setitem__("n", 102))
        b_val["n"] = 102
        self.assertEqual(mgr.stack("b").undoCount(), 1)
        self.assertTrue(mgr.undo())
        self.assertEqual(b_val["n"], 100)
        # Doc A unaffected
        self.assertEqual(a_val["n"], 2)
        mgr.setActiveDocument("a")
        self.assertTrue(mgr.undo())
        self.assertEqual(a_val["n"], 0)
        self.assertTrue(mgr.removeDocument("b"))
        self.assertNotIn("b", mgr.documentIds())

    def test_task_center_cancel_and_retry(self):
        tc = TaskCenter()
        cancelled = []
        retried = []
        entry = tc.startTask(
            "导出点云",
            taskId="t1",
            progress=20,
            cancelHandler=lambda: cancelled.append(True),
            retryHandler=lambda e: retried.append(e.attempt),
        )
        token_hit = []
        entry.token.onCancel(lambda: token_hit.append(True))
        self.assertEqual(tc.runningCount(), 1)
        self.assertTrue(tc.cancelTask("t1"))
        self.assertTrue(entry.token.isCancelled())
        self.assertEqual(cancelled, [True])
        self.assertEqual(token_hit, [True])
        self.assertEqual(entry.status, TaskStatus.CANCELLED)
        self.assertEqual(tc.runningCount(), 0)

        self.assertTrue(tc.retryTask("t1"))
        self.assertEqual(retried, [2])
        self.assertFalse(entry.token.isCancelled())
        self.assertEqual(entry.status, TaskStatus.RUNNING)

        tc.completeTask("t1", "导出完成")
        self.assertEqual(tc.clearFinished(), 1)
        self.assertEqual(len(tc.tasks()), 0)

    def test_log_console_truncation_marker_and_filter(self):
        lc = LogConsole(maxEntries=5)
        truncated_events = []
        lc.logsTruncated.connect(truncated_events.append)

        for i in range(8):
            lvl = LogLevel.ERROR if i == 6 else LogLevel.INFO
            lc.append(f"msg-{i}", lvl, source="core")

        self.assertTrue(lc.isTruncated())
        self.assertEqual(lc.truncatedCount(), 3)
        self.assertIn("已截断 3 条历史日志", lc.truncationBannerText())
        self.assertIn("已截断 3 条历史日志", lc.exportText())
        self.assertTrue(truncated_events)
        self.assertEqual([e.message for e in lc.entries()], [f"msg-{i}" for i in range(3, 8)])

        lc.setMinLevel(LogLevel.ERROR)
        self.assertEqual([e.message for e in lc.entries(filtered=True)], ["msg-6"])

        lc.clear()
        self.assertFalse(lc.isTruncated())
        self.assertEqual(lc.truncatedCount(), 0)
        self.assertEqual(lc.truncationBannerText(), "")

    def test_notification_center_dedup_and_unread(self):
        nc = NotificationCenter(maxItems=3)
        dedup_events = []
        nc.notificationDeduplicated.connect(lambda nid, cnt: dedup_events.append((nid, cnt)))

        n1 = nc.notify("连接超时", "重试中", NotificationLevel.WARNING, dedupKey="net.timeout")
        n2 = nc.notify("连接超时", "重试中 (2)", NotificationLevel.WARNING, dedupKey="net.timeout")
        self.assertIs(n1, n2)
        self.assertEqual(n1.count, 2)
        self.assertEqual(nc.count(), 1)
        self.assertEqual(nc.unreadCount(), 1)
        self.assertEqual(dedup_events, [(n1.notificationId, 2)])

        self.assertTrue(nc.markRead(n1.notificationId))
        self.assertEqual(nc.unreadCount(), 0)
        # Re-notifying duplicate marks unread again and moves to top
        nc.notify("另一条", "hello", NotificationLevel.INFO)
        nc.notify("连接超时", "重试中 (3)", NotificationLevel.WARNING, dedupKey="net.timeout")
        self.assertEqual(nc.notifications()[0].notificationId, n1.notificationId)
        self.assertEqual(nc.unreadCount(), 2)

        action_called = []
        nc.notify("操作", "点击执行", actionText="查看", actionCallback=lambda: action_called.append(True))
        latest = nc.notifications()[0]
        nc._invokeAction(latest.notificationId)
        self.assertEqual(action_called, [True])
        self.assertTrue(latest.read)

        # Cap enforcement
        nc.notify("溢出1", "x", dedupKey="o1")
        nc.notify("溢出2", "x", dedupKey="o2")
        self.assertLessEqual(nc.count(), 3)

        nc.markAllRead()
        self.assertEqual(nc.unreadCount(), 0)
        nc.clear()
        self.assertEqual(nc.count(), 0)


class TestM14ResponsiveWorkspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_breakpoints_state_preservation_and_preset_isolation(self):
        from PySide6.QtWidgets import QListWidget
        from qfluentwidgets.components.layout._m5_utils import Breakpoint

        nav = QWidget()
        nav_lay = QVBoxLayout(nav)
        nav_filter = QLineEdit("type:scan", nav)
        nav_filter.setObjectName("navFilter")
        nav_list = QListWidget(nav)
        nav_list.addItems(["item-0", "item-1", "item-2"])
        nav_list.setCurrentRow(1)
        nav_lay.addWidget(nav_filter)
        nav_lay.addWidget(nav_list)

        tabs = DocumentTabView()
        tabs.setDraftHandlers(
            capture=lambda rec: rec.widget.capture(),
            apply=lambda rec, d: rec.widget.apply(d),
        )
        doc_a = _DocPage("a", "draft-alpha", "status:open")
        doc_b = _DocPage("b", "draft-beta", "status:done")
        tabs.openDocument("a", doc_a, "文档 A")
        tabs.openDocument("b", doc_b, "文档 B")
        tabs.activateDocument("a")
        tabs.setDocumentDirty("a", True)

        inspector = QWidget()
        ins_lay = QVBoxLayout(inspector)
        ins_note = QLineEdit("initial-note", inspector)
        ins_note.setObjectName("insNote")
        ins_lay.addWidget(ins_note)

        ws_view = ResponsiveWorkspace(
            navigationWidget=nav,
            documentWidget=tabs,
            inspectorWidget=inspector,
            documentTabs=tabs,
        )
        selection_state = {"id": "rec-2"}
        ws_view.setContextHandlers(
            capture=lambda: {"selectedId": selection_state["id"]},
            restore=lambda ctx: selection_state.__setitem__("id", ctx["selectedId"]),
        )

        # EXPANDED (>=1008): nav, doc, inspector side-by-side
        ws_view.resize(1200, 700)
        ws_view.show()
        _pump(20)
        self.assertEqual(ws_view.breakpoint(), Breakpoint.EXPANDED)
        self.assertTrue(ws_view.isNavigationVisible())
        self.assertTrue(ws_view.isInspectorVisible())
        self.assertEqual(ws_view.expandedPreset()["inspectorVisible"], True)
        self.assertEqual(ws_view.expandedPreset()["navigationVisible"], True)

        # Edit document draft & inspector note before breakpoint changes
        doc_a.filter_edit.setText("status:pending")
        doc_a.text_edit.setPlainText("edited-alpha")
        ins_note.setText("kept-across-breakpoints")

        # MEDIUM (641-1007): inspector auto-collapses, wide preset untouched
        ws_view.resize(840, 700)
        _pump(20)
        self.assertEqual(ws_view.breakpoint(), Breakpoint.MEDIUM)
        self.assertTrue(ws_view.isNavigationVisible())
        self.assertFalse(ws_view.isInspectorVisible())
        self.assertTrue(ws_view.expandedPreset()["inspectorVisible"])

        # Temporarily expand inspector in MEDIUM, does not overwrite wide preset
        ws_view.openDetails()
        _pump(15)
        self.assertTrue(ws_view.isInspectorVisible())
        self.assertTrue(ws_view.expandedPreset()["inspectorVisible"])

        # COMPACT (<=640): single-page view; focus on doc filter, open detail, then return
        ws_view.resize(520, 700)
        _pump(20)
        self.assertEqual(ws_view.breakpoint(), Breakpoint.COMPACT)
        self.assertEqual(ws_view.compactPane(), CompactPane.DOCUMENT)
        self.assertFalse(ws_view.isNavigationVisible())
        self.assertFalse(ws_view.isInspectorVisible())
        # Wide preset still says both visible!
        self.assertTrue(ws_view.expandedPreset()["navigationVisible"])
        self.assertTrue(ws_view.expandedPreset()["inspectorVisible"])

        doc_a.filter_edit.setFocus()
        _pump(10)
        self.assertIs(ws_view.focusWidget(), doc_a.filter_edit)

        ws_view.openDetails()
        _pump(20)
        self.assertEqual(ws_view.compactPane(), CompactPane.INSPECTOR)
        self.assertTrue(ws_view.isInspectorVisible())
        # Mutate selection while in detail view, confirm return restores pre-detail selection & focus
        selection_state["id"] = "rec-99"
        ws_view.closeDetails()
        _pump(20)
        self.assertEqual(ws_view.compactPane(), CompactPane.DOCUMENT)
        self.assertEqual(selection_state["id"], "rec-2")
        self.assertIs(ws_view.focusWidget(), doc_a.filter_edit)

        # Open compact navigation page & return via Esc
        ws_view.openNavigation()
        _pump(15)
        self.assertEqual(ws_view.compactPane(), CompactPane.NAVIGATION)
        QTest.keyClick(nav_filter, Qt.Key.Key_Escape)
        _pump(15)
        self.assertEqual(ws_view.compactPane(), CompactPane.DOCUMENT)
        self.assertIs(ws_view.focusWidget(), doc_a.filter_edit)

        # Resize back to EXPANDED: both panels restored & exact same state preserved
        ws_view.resize(1200, 700)
        _pump(20)
        self.assertEqual(ws_view.breakpoint(), Breakpoint.EXPANDED)
        self.assertTrue(ws_view.isNavigationVisible())
        self.assertTrue(ws_view.isInspectorVisible())
        self.assertEqual(tabs.activeDocumentId(), "a")
        self.assertEqual(doc_a.filter_edit.text(), "status:pending")
        self.assertEqual(doc_a.text_edit.toPlainText(), "edited-alpha")
        self.assertEqual(ins_note.text(), "kept-across-breakpoints")
        self.assertEqual(nav_filter.text(), "type:scan")
        self.assertEqual(nav_list.currentRow(), 1)

        # Manual collapse in EXPANDED persists across narrow roundtrip
        ws_view.setInspectorVisible(False)
        self.assertFalse(ws_view.expandedPreset()["inspectorVisible"])
        ws_view.resize(520, 700)
        _pump(15)
        ws_view.resize(1200, 700)
        _pump(15)
        self.assertFalse(ws_view.isInspectorVisible())

        # WorkspaceManager saves wide preset untouched even while window is COMPACT
        host = FluentDockHost()
        ws_view.setParent(None)
        host.setCentralWidget(ws_view)
        mgr = WorkspaceManager(host, documentTabs=tabs, responsiveWorkspace=ws_view)
        ws_view.resize(1200, 700)
        _pump(10)
        ws_view.setInspectorVisible(True)
        wide_snap = mgr.savePreset("main")
        self.assertTrue(wide_snap.metadata["responsivePreset"]["inspectorVisible"])

        ws_view.resize(520, 700)
        _pump(10)
        narrow_saved = mgr.savePreset("main")
        self.assertTrue(narrow_saved.metadata["responsivePreset"]["inspectorVisible"])
        self.assertTrue(narrow_saved.metadata["responsivePreset"]["navigationVisible"])

        # Cleanup dispose runs cleanly and is idempotent
        ws_view.dispose()
        ws_view.dispose()
        host.close()


class TestM14DemoSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _get_app()

    def test_workspace_demo_window_smoke(self):
        from examples.workspace.m14_workspace_demo import WorkspaceDemoWindow
        from qfluentwidgets.components.layout._m5_utils import Breakpoint

        win = WorkspaceDemoWindow()
        win.show()
        _pump(20)
        self.assertEqual(win.documentTabs.count(), 2)
        self.assertTrue(win.logConsole.isTruncated())
        self.assertEqual(win.notificationCenter.count(), 2)
        # Verify responsive workspace breakpoints inside demo
        win.resize(1280, 760)
        _pump(15)
        self.assertEqual(win.responsiveWorkspace.breakpoint(), Breakpoint.EXPANDED)
        win.resize(860, 760)
        _pump(15)
        self.assertEqual(win.responsiveWorkspace.breakpoint(), Breakpoint.MEDIUM)
        win.resize(540, 760)
        _pump(15)
        self.assertEqual(win.responsiveWorkspace.breakpoint(), Breakpoint.COMPACT)
        win.resize(1280, 760)
        _pump(15)
        self.assertEqual(win.responsiveWorkspace.breakpoint(), Breakpoint.EXPANDED)
        # Toggle auto-hide panel
        self.assertTrue(win.autoHideManager.toggleDock("outline"))
        self.assertEqual(win.autoHideManager.activeDockId(), "outline")
        self.assertTrue(win.autoHideManager.collapseActive(restoreFocus=True))
        # Load preset
        report = win.workspaceManager.loadPreset("standard")
        self.assertTrue(report.ok)
        # Dark-theme navigation list must be token-styled (not default white QListWidget)
        style = win.styleSheet()
        self.assertIn("QListWidget#m14NavList", style)
        self.assertIn("item:selected", style)
        win.close()


if __name__ == "__main__":
    unittest.main()
