# coding:utf-8
"""M14.3 & M14.4 B WorkspaceManager coordinating FluentDockHost, DocumentTabView,
versioned snapshots, multi-screen clamping, strict restore order, rollback,
and CommandManager integration.
"""
from copy import deepcopy
from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDockWidget, QMenu, QWidget

from ...common.icon import FluentIcon
from ..layout.fluent_dock_widget import FluentDockHost
from ..widgets.command_manager import CommandManager
from ._utils import (
    clampRectToScreens,
    currentScreenDicts,
    dictToQRect,
    isQtValid,
    qrectToDict,
)
from .document_tab_view import DocumentTabView
from .snapshot import (
    DataViewSnapshot,
    DocumentSnapshot,
    PresetStore,
    ScreenReference,
    SnapshotValidationError,
    UnsupportedSchemaError,
    WORKSPACE_SCHEMA_VERSION,
    WorkspaceSnapshot,
)
from .undo_redo import UndoRedoManager


@dataclass
class RestoreReport:
    """Observable outcome and step trace from WorkspaceManager.restoreSnapshot()."""

    ok: bool
    presetId: str
    rolledBack: bool = False
    usedDefaultLayout: bool = False
    error: str = ""
    errorType: str = ""
    adjustedWindows: List[str] = field(default_factory=list)
    missingDocuments: List[str] = field(default_factory=list)
    preservedDraftDocuments: List[str] = field(default_factory=list)
    restoredDocuments: List[str] = field(default_factory=list)
    deferredDataViews: List[str] = field(default_factory=list)
    restoredFocus: Optional[str] = None
    steps: List[str] = field(default_factory=list)


def resolveDataViewAnchor(
    recordIds: Sequence[str],
    targetId: Optional[str] = None,
    anchorId: Optional[str] = None,
    previousIndex: int = 0,
) -> Tuple[Optional[str], int]:
    """Resolve record selection/anchor after async data arrives.

    If targetId exists, returns (targetId, index).
    Else if anchorId exists, returns (anchorId, index).
    Else if previous items were deleted, falls back to the nearest visible item.
    Returns (None, -1) if recordIds is empty.
    """
    ids = [str(r) for r in recordIds]
    if not ids:
        return None, -1
    if targetId is not None:
        tid = str(targetId)
        try:
            idx = ids.index(tid)
            return tid, idx
        except ValueError:
            pass
    if anchorId is not None:
        aid = str(anchorId)
        try:
            idx = ids.index(aid)
            return aid, idx
        except ValueError:
            pass
    fallback_idx = min(max(0, int(previousIndex)), len(ids) - 1)
    return ids[fallback_idx], fallback_idx


class WorkspaceManager(QObject):
    """Coordinates FluentDockHost, DocumentTabView, UndoRedoManager, and CommandManager.

    Strict M14.3 restoration sequence:
      1. validate_schema       (reject unknown version without touching live state)
      2. capture_rollback      (snapshot current state for safe rollback)
      3. ensure_docks          (create/register known docks with unique objectName)
      4. restore_layout        (restore QMainWindow dock state + cross-screen clamping)
      5. load_documents        (preserve dirty drafts; skip missing docs with manifest)
      6. schedule_data_views   (apply or defer until notifyDataReady())
      7. restore_focus         (last interactive focus restoration)
      8. refresh_commands      (single coalesced CommandManager refresh)
    """

    snapshotSaved = Signal(str)
    workspaceRestored = Signal(object)  # RestoreReport
    restoreFailed = Signal(object)  # RestoreReport
    commandsRefreshed = Signal()
    unsupportedSchemaDetected = Signal(object, int)  # (foundVersion, supportedVersion)

    CMD_DOC_SAVE = "workspace.doc.save"
    CMD_DOC_CLOSE = "workspace.doc.close"
    CMD_DOC_CLOSE_ALL = "workspace.doc.closeAll"
    CMD_EDIT_UNDO = "workspace.edit.undo"
    CMD_EDIT_REDO = "workspace.edit.redo"
    CMD_LAYOUT_RESET = "workspace.layout.reset"
    CMD_LAYOUT_SAVE_PRESET = "workspace.layout.savePreset"

    def __init__(
        self,
        dockHost: FluentDockHost,
        *,
        documentTabs: Optional[DocumentTabView] = None,
        commandManager: Optional[CommandManager] = None,
        undoManager: Optional[UndoRedoManager] = None,
        autoHideManager: Optional[Any] = None,
        responsiveWorkspace: Optional[Any] = None,
        presetStore: Optional[PresetStore] = None,
        window: Optional[QWidget] = None,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent if parent is not None else dockHost)
        self.dockHost = dockHost
        self.documentTabs = documentTabs
        self.commandManager = commandManager
        self.undoManager = undoManager
        self.autoHideManager = autoHideManager
        self.responsiveWorkspace = responsiveWorkspace
        self.presetStore = presetStore if presetStore is not None else PresetStore()
        self._window = window

        self._dockFactory: Optional[Callable[[str], Optional[QDockWidget]]] = None
        self._documentResolver: Optional[Callable[[DocumentSnapshot], Optional[QWidget]]] = None
        self._dataViewRestorer: Optional[Callable[[str, DataViewSnapshot], bool]] = None
        self._screenProvider: Optional[Callable[[], Sequence[Union[ScreenReference, Dict[str, Any]]]]] = None
        self._focusResolver: Optional[Callable[[str], Optional[QWidget]]] = None

        self._pendingDataViews: Dict[str, DataViewSnapshot] = {}
        self._registeredCommandIds: List[str] = []
        self._activePresetId: str = "default"
        self._inBatchRestore = False
        self._commandRefreshCount = 0

        self._connectInternalSignals()

    def _connectInternalSignals(self):
        if self.documentTabs is not None:
            self.documentTabs.documentActivated.connect(self._onDocumentActivated)
            self.documentTabs.documentDirtyChanged.connect(lambda _d, _b: self._maybeRefreshCommands())
            self.documentTabs.documentOpened.connect(lambda _d: self._maybeRefreshCommands())
            self.documentTabs.documentClosed.connect(self._onDocumentClosed)
        if self.undoManager is not None:
            self.undoManager.canUndoChanged.connect(lambda _v: self._maybeRefreshCommands())
            self.undoManager.canRedoChanged.connect(lambda _v: self._maybeRefreshCommands())
            self.undoManager.stackChanged.connect(lambda _d: self._maybeRefreshCommands())
        if self.dockHost is not None:
            self.dockHost.dockRegistered.connect(lambda _n, _d: self._maybeRefreshCommands())
            self.dockHost.dockUnregistered.connect(lambda _n: self._maybeRefreshCommands())
            self.dockHost.defaultLayoutRestored.connect(lambda _ok: self._maybeRefreshCommands())
            self.dockHost.layoutRestored.connect(lambda _ok: self._maybeRefreshCommands())

    def _onDocumentActivated(self, docId: str):
        if self.undoManager is not None:
            self.undoManager.setActiveDocument(docId or None)
        self._maybeRefreshCommands()

    def _onDocumentClosed(self, docId: str):
        self._pendingDataViews.pop(docId, None)
        if self.undoManager is not None:
            self.undoManager.removeDocument(docId)
        self._maybeRefreshCommands()

    def _maybeRefreshCommands(self):
        if not self._inBatchRestore:
            self.refreshCommands()

    # ------------------------------------------------------------------
    # Resolvers & hooks
    # ------------------------------------------------------------------
    def setDockFactory(self, factory: Optional[Callable[[str], Optional[QDockWidget]]]):
        self._dockFactory = factory

    def setDocumentResolver(
        self, resolver: Optional[Callable[[DocumentSnapshot], Optional[QWidget]]]
    ):
        self._documentResolver = resolver

    def setDataViewRestorer(
        self, restorer: Optional[Callable[[str, DataViewSnapshot], bool]]
    ):
        """Register callback(docId, dataViewSnap) -> True if applied immediately,
        False if deferred until notifyDataReady(docId, recordIds).
        """
        self._dataViewRestorer = restorer

    def setScreenProvider(
        self,
        provider: Optional[Callable[[], Sequence[Union[ScreenReference, Dict[str, Any]]]]],
    ):
        self._screenProvider = provider

    def setFocusResolver(self, resolver: Optional[Callable[[str], Optional[QWidget]]]):
        self._focusResolver = resolver

    def setAutoHideManager(self, manager: Optional[Any]):
        self.autoHideManager = manager

    def setResponsiveWorkspace(self, workspace: Optional[Any]):
        self.responsiveWorkspace = workspace

    def commandRefreshCount(self) -> int:
        return self._commandRefreshCount

    def activePresetId(self) -> str:
        return self._activePresetId

    def pendingDataViews(self) -> Dict[str, DataViewSnapshot]:
        return deepcopy(self._pendingDataViews)

    def _targetWindow(self) -> QWidget:
        if self._window is not None and isQtValid(self._window):
            return self._window
        return self.dockHost

    def _activeScreenDicts(self) -> List[Dict[str, Any]]:
        if self._screenProvider is not None:
            out: List[Dict[str, Any]] = []
            for s in self._screenProvider():
                if isinstance(s, ScreenReference):
                    out.append(s.toDict())
                elif isinstance(s, dict):
                    out.append(deepcopy(s))
            return out
        return currentScreenDicts()

    # ------------------------------------------------------------------
    # Snapshot capture & presets
    # ------------------------------------------------------------------
    def captureDefaultLayout(self):
        state = self.dockHost.captureDefaultLayout()
        self.refreshCommands()
        return state

    def restoreDefaultLayout(self) -> bool:
        ok = self.dockHost.restoreDefaultLayout()
        self.refreshCommands()
        return ok

    def captureSnapshot(
        self,
        presetId: str = "default",
        presetName: Optional[str] = None,
        *,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> WorkspaceSnapshot:
        """Capture a complete versioned snapshot of layout, screens, docs, and focus."""
        pid = str(presetId).strip() or "default"
        pname = str(presetName).strip() if presetName else pid

        dock_names = self.dockHost.dockNames()
        layout_state = self.dockHost.saveLayoutState()

        win = self._targetWindow()
        win_geom = win.saveGeometry() if isQtValid(win) and win.isWindow() else None
        win_rect = qrectToDict(win.geometry()) if isQtValid(win) and win.isWindow() else None

        floating_rects: Dict[str, Dict[str, int]] = {}
        for dock in self.dockHost.dockWidgets():
            if dock.isFloating():
                floating_rects[dock.objectName()] = qrectToDict(dock.geometry())

        screens = [ScreenReference.fromDict(s) for s in self._activeScreenDicts()]

        docs: List[DocumentSnapshot] = []
        active_doc_id: Optional[str] = None
        if self.documentTabs is not None:
            docs = self.documentTabs.exportDocumentSnapshots()
            active_doc_id = self.documentTabs.activeDocumentId()

        focus_name: Optional[str] = None
        if isQtValid(win):
            fw = win.focusWidget()
            if fw is not None and isQtValid(fw) and fw.objectName():
                focus_name = fw.objectName()

        auto_hide_states: Dict[str, Any] = {}
        if self.autoHideManager is not None and hasattr(self.autoHideManager, "exportState"):
            auto_hide_states = deepcopy(self.autoHideManager.exportState())

        meta = deepcopy(metadata) if metadata else {}
        if (
            self.responsiveWorkspace is not None
            and hasattr(self.responsiveWorkspace, "exportExpandedPreset")
            and "responsivePreset" not in meta
        ):
            meta["responsivePreset"] = self.responsiveWorkspace.exportExpandedPreset()

        snap = WorkspaceSnapshot(
            presetId=pid,
            presetName=pname,
            schemaVersion=WORKSPACE_SCHEMA_VERSION,
            hostVersion=self.dockHost._stateVersion,
            dockNames=dock_names,
            windowRect=win_rect,
            floatingDockRects=floating_rects,
            screens=screens,
            documents=docs,
            activeDocumentId=active_doc_id,
            focusedDockOrWidget=focus_name,
            autoHideStates=auto_hide_states,
            metadata=meta,
        )
        snap.setLayoutStateBytes(layout_state)
        if win_geom is not None:
            snap.setWindowGeometryBytes(win_geom)
        snap.validate()
        return snap

    def savePreset(
        self,
        presetId: str,
        presetName: Optional[str] = None,
        *,
        filePath: Optional[Union[str, os.PathLike]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        preserveWidePreset: bool = True,
    ) -> WorkspaceSnapshot:
        snap = self.captureSnapshot(presetId, presetName, metadata=metadata)
        if (
            preserveWidePreset
            and self.responsiveWorkspace is not None
            and hasattr(self.responsiveWorkspace, "isNarrowMode")
            and self.responsiveWorkspace.isNarrowMode()
        ):
            existing = self.presetStore.getPreset(snap.presetId)
            if existing is not None:
                # Preserve wide-screen geometry/dock layout & responsivePreset when saving while narrowed
                snap.layoutStateB64 = existing.layoutStateB64
                snap.windowGeometryB64 = existing.windowGeometryB64
                snap.windowRect = deepcopy(existing.windowRect)
                snap.floatingDockRects = deepcopy(existing.floatingDockRects)
                if "responsivePreset" in existing.metadata:
                    snap.metadata["responsivePreset"] = deepcopy(
                        existing.metadata["responsivePreset"]
                    )
        self.presetStore.savePreset(snap)
        self._activePresetId = snap.presetId
        if filePath is not None:
            self.presetStore.saveToFile(filePath)
        self.snapshotSaved.emit(snap.presetId)
        return snap

    def loadPreset(self, presetId: str, **kwargs) -> RestoreReport:
        snap = self.presetStore.getPreset(presetId)
        if snap is None:
            report = RestoreReport(
                ok=False,
                presetId=str(presetId),
                error=f"未找到预设 {presetId!r}。",
                errorType="not_found",
            )
            self.restoreFailed.emit(report)
            return report
        return self.restoreSnapshot(snap, **kwargs)

    def listPresets(self) -> List[WorkspaceSnapshot]:
        return self.presetStore.listPresets()

    def renamePreset(self, presetId: str, newName: str) -> bool:
        return self.presetStore.renamePreset(presetId, newName)

    def deletePreset(self, presetId: str) -> bool:
        return self.presetStore.deletePreset(presetId)

    def savePresetsToFile(self, path: Union[str, os.PathLike]) -> Path:
        return self.presetStore.saveToFile(path)

    def loadPresetsFromFile(self, path: Union[str, os.PathLike]) -> bool:
        return self.presetStore.loadFromFile(path)

    # ------------------------------------------------------------------
    # Strict M14.3 restore sequence
    # ------------------------------------------------------------------
    def _ensureDocks(self, dockNames: Sequence[str]):
        seen = set()
        for raw in dockNames:
            name = str(raw).strip()
            if not name:
                raise SnapshotValidationError("dockNames 包含空名称。")
            if name in seen:
                raise SnapshotValidationError(f"dockNames 存在重复名称：{name!r}。")
            seen.add(name)
            existing = self.dockHost.dockWidget(name)
            if existing is None and self._dockFactory is not None:
                created = self._dockFactory(name)
                if created is not None:
                    self.dockHost.addDock(created, objectName=name)

    def _clampWindowsToScreens(
        self,
        snap: WorkspaceSnapshot,
        screens: List[Dict[str, Any]],
    ) -> List[str]:
        adjusted: List[str] = []
        win = self._targetWindow()

        if isQtValid(win) and win.isWindow() and snap.windowRect is not None:
            new_rect, changed = clampRectToScreens(snap.windowRect, screens)
            win.setGeometry(dictToQRect(new_rect))
            if changed:
                adjusted.append(win.objectName() or "main_window")
        elif isQtValid(win) and win.isWindow() and snap.windowGeometryB64:
            win.restoreGeometry(snap.windowGeometryBytes())
            cur_rect = qrectToDict(win.geometry())
            new_rect, changed = clampRectToScreens(cur_rect, screens)
            if changed:
                win.setGeometry(dictToQRect(new_rect))
                adjusted.append(win.objectName() or "main_window")

        for dock in self.dockHost.dockWidgets():
            name = dock.objectName()
            if not dock.isFloating():
                continue
            target_rect = snap.floatingDockRects.get(name) or qrectToDict(dock.geometry())
            new_rect, changed = clampRectToScreens(target_rect, screens)
            dock.setGeometry(dictToQRect(new_rect))
            if changed:
                adjusted.append(name)

        return adjusted

    def _reconcileDocuments(
        self,
        snap: WorkspaceSnapshot,
        *,
        preserveDirtyDrafts: bool,
    ) -> Tuple[List[str], List[str], List[str]]:
        """Returns (restored_ids, missing_ids, preserved_dirty_ids)."""
        restored: List[str] = []
        missing: List[str] = []
        preserved: List[str] = []
        tabs = self.documentTabs
        if tabs is None:
            return restored, missing, preserved

        tabs.captureAllStates()
        target_docs = sorted(snap.documents, key=lambda d: d.order)
        target_ids = [d.documentId for d in target_docs]
        target_id_set = set(target_ids)

        # Protect dirty drafts: never silently close/discard dirty documents
        for existing in list(tabs.documents()):
            if existing.documentId not in target_id_set:
                if existing.dirty and preserveDirtyDrafts:
                    preserved.append(existing.documentId)
                else:
                    tabs.closeDocument(existing.documentId, force=True)

        for dsnap in target_docs:
            existing = tabs.document(dsnap.documentId)
            if existing is not None:
                if existing.dirty and preserveDirtyDrafts:
                    # Keep user's live unsaved draft intact!
                    preserved.append(existing.documentId)
                else:
                    if dsnap.draft is not None:
                        tabs.setDocumentDraft(existing.documentId, dsnap.draft)
                    if dsnap.dirty:
                        tabs.setDocumentDirty(existing.documentId, True)
                    tabs.setDocumentViewState(existing.documentId, dsnap.viewState)
                    if dsnap.dataView is not None:
                        tabs.setDocumentDataView(existing.documentId, dsnap.dataView)
                    tabs.applyDocumentState(existing.documentId)
                restored.append(existing.documentId)
                continue

            if self._documentResolver is None:
                missing.append(dsnap.documentId)
                continue
            widget = self._documentResolver(dsnap)
            if widget is None:
                missing.append(dsnap.documentId)
                continue
            tabs.openDocument(
                dsnap.documentId,
                widget,
                dsnap.title or dsnap.documentId,
                docType=dsnap.docType,
                activate=False,
                viewState=dsnap.viewState,
                draft=dsnap.draft,
                dirty=dsnap.dirty,
                dataView=dsnap.dataView,
            )
            tabs.applyDocumentState(dsnap.documentId)
            restored.append(dsnap.documentId)

        tabs.reorderDocuments(target_ids)
        if snap.activeDocumentId and tabs.hasDocument(snap.activeDocumentId):
            tabs.activateDocument(snap.activeDocumentId)
        elif tabs.count() > 0 and tabs.activeDocumentId() is None:
            tabs.activateDocument(tabs.documentIds()[0])

        return restored, missing, preserved

    def _scheduleDataViews(self, snap: WorkspaceSnapshot) -> List[str]:
        deferred: List[str] = []
        self._pendingDataViews.clear()
        for dsnap in sorted(snap.documents, key=lambda d: d.order):
            if dsnap.dataView is None:
                continue
            if self.documentTabs is not None and not self.documentTabs.hasDocument(dsnap.documentId):
                continue
            if self._dataViewRestorer is not None:
                applied = bool(self._dataViewRestorer(dsnap.documentId, deepcopy(dsnap.dataView)))
                if not applied:
                    self._pendingDataViews[dsnap.documentId] = deepcopy(dsnap.dataView)
                    deferred.append(dsnap.documentId)
            else:
                self._pendingDataViews[dsnap.documentId] = deepcopy(dsnap.dataView)
                deferred.append(dsnap.documentId)
        return deferred

    def notifyDataReady(
        self,
        documentId: str,
        availableRecordIds: Sequence[str],
        *,
        previousIndex: int = 0,
    ) -> Optional[Dict[str, Any]]:
        """Complete deferred data-view anchor/selection restoration once data loads."""
        dv = self._pendingDataViews.pop(str(documentId), None)
        if dv is None:
            return None
        resolved_id, resolved_idx = resolveDataViewAnchor(
            availableRecordIds,
            targetId=dv.currentRecordId,
            anchorId=dv.anchorRecordId,
            previousIndex=previousIndex,
        )
        valid_set = {str(r) for r in availableRecordIds}
        valid_selected = [rid for rid in dv.selectedRecordIds if rid in valid_set]
        return {
            "documentId": str(documentId),
            "resolvedRecordId": resolved_id,
            "resolvedIndex": resolved_idx,
            "selectedRecordIds": valid_selected,
            "anchorOffset": dv.anchorOffset,
            "scrollPosition": dv.scrollPosition,
            "query": deepcopy(dv.query),
            "columnOrder": list(dv.columnOrder),
            "columnWidths": dict(dv.columnWidths),
        }

    def _restoreFocus(self, focusName: Optional[str]) -> Optional[str]:
        if not focusName:
            return None
        target: Optional[QWidget] = None
        if self._focusResolver is not None:
            target = self._focusResolver(focusName)
        if target is None:
            target = self.dockHost.dockWidget(focusName)
        if target is None and isQtValid(self._targetWindow()):
            target = self._targetWindow().findChild(QWidget, focusName)
        if target is not None and isQtValid(target):
            target.setFocus()
            return focusName
        return None

    def restoreSnapshot(
        self,
        snapshotOrData: Union[WorkspaceSnapshot, Dict[str, Any]],
        *,
        preserveDirtyDrafts: bool = True,
        allowRollback: bool = True,
        refreshCommands: bool = True,
    ) -> RestoreReport:
        """Restore a workspace snapshot following the strict M14.3 sequence."""
        steps: List[str] = []

        # Step 1: Validate schemaVersion BEFORE touching live state
        steps.append("validate_schema")
        try:
            if isinstance(snapshotOrData, WorkspaceSnapshot):
                snap = snapshotOrData.clone()
                snap.validate(checkSchemaVersion=True)
            elif isinstance(snapshotOrData, dict):
                snap = WorkspaceSnapshot.fromDict(snapshotOrData)
            else:
                raise SnapshotValidationError(
                    f"不支持的快照类型：{type(snapshotOrData).__name__}"
                )
        except UnsupportedSchemaError as exc:
            self.unsupportedSchemaDetected.emit(exc.foundVersion, exc.supportedVersion)
            report = RestoreReport(
                ok=False,
                presetId=str(
                    snapshotOrData.get("presetId", "")
                    if isinstance(snapshotOrData, dict)
                    else getattr(snapshotOrData, "presetId", "")
                ),
                error=str(exc),
                errorType="unsupported_schema",
                steps=steps,
            )
            self.restoreFailed.emit(report)
            return report
        except SnapshotValidationError as exc:
            report = RestoreReport(
                ok=False,
                presetId=str(
                    snapshotOrData.get("presetId", "")
                    if isinstance(snapshotOrData, dict)
                    else getattr(snapshotOrData, "presetId", "")
                ),
                error=str(exc),
                errorType="validation",
                steps=steps,
            )
            self.restoreFailed.emit(report)
            return report

        # Step 2: Capture rollback snapshot before any mutation
        rollback_snap: Optional[WorkspaceSnapshot] = None
        if allowRollback:
            steps.append("capture_rollback")
            try:
                rollback_snap = self.captureSnapshot(presetId="__rollback__", presetName="Rollback")
            except Exception:
                rollback_snap = None

        self._inBatchRestore = True
        try:
            # Step 3: Validate & ensure docks exist
            steps.append("ensure_docks")
            self._ensureDocks(snap.dockNames)

            # Step 4: Restore layout state & clamp cross-screen rects
            steps.append("restore_layout")
            layout_bytes = snap.layoutStateBytes()
            if not layout_bytes.isEmpty():
                ok_layout = self.dockHost.restoreLayoutState(layout_bytes, snap.hostVersion)
                if not ok_layout:
                    raise RuntimeError("dockHost.restoreLayoutState() 返回 False，布局数据可能已损坏。")
            adjusted = self._clampWindowsToScreens(snap, self._activeScreenDicts())
            if (
                snap.autoHideStates
                and self.autoHideManager is not None
                and hasattr(self.autoHideManager, "restoreState")
            ):
                self.autoHideManager.restoreState(deepcopy(snap.autoHideStates))
            if (
                "responsivePreset" in snap.metadata
                and self.responsiveWorkspace is not None
                and hasattr(self.responsiveWorkspace, "restoreExpandedPreset")
            ):
                self.responsiveWorkspace.restoreExpandedPreset(
                    deepcopy(snap.metadata["responsivePreset"])
                )

            # Step 5: Load documents (never auto-discard dirty drafts)
            steps.append("load_documents")
            restored_docs, missing_docs, preserved_docs = self._reconcileDocuments(
                snap,
                preserveDirtyDrafts=preserveDirtyDrafts,
            )

            # Step 6: Schedule/restore data views (wait for data if deferred)
            steps.append("schedule_data_views")
            deferred = self._scheduleDataViews(snap)

            # Step 7: Restore focus last
            steps.append("restore_focus")
            restored_focus = self._restoreFocus(snap.focusedDockOrWidget)

            self._activePresetId = snap.presetId
            report = RestoreReport(
                ok=True,
                presetId=snap.presetId,
                adjustedWindows=adjusted,
                missingDocuments=missing_docs,
                preservedDraftDocuments=preserved_docs,
                restoredDocuments=restored_docs,
                deferredDataViews=deferred,
                restoredFocus=restored_focus,
                steps=steps,
            )
        except Exception as exc:
            rolled_back = False
            used_default = False
            if allowRollback:
                steps.append("rollback")
                if rollback_snap is not None:
                    try:
                        rb_bytes = rollback_snap.layoutStateBytes()
                        if not rb_bytes.isEmpty():
                            rolled_back = self.dockHost.restoreLayoutState(
                                rb_bytes, rollback_snap.hostVersion
                            )
                        self._clampWindowsToScreens(rollback_snap, self._activeScreenDicts())
                        if self.documentTabs is not None:
                            self._reconcileDocuments(rollback_snap, preserveDirtyDrafts=True)
                    except Exception:
                        rolled_back = False
                if not rolled_back and self.dockHost.hasDefaultLayout():
                    steps.append("fallback_default_layout")
                    used_default = self.dockHost.restoreDefaultLayout()

            report = RestoreReport(
                ok=False,
                presetId=snap.presetId,
                rolledBack=rolled_back,
                usedDefaultLayout=used_default,
                error=str(exc),
                errorType="layout_restore",
                steps=steps,
            )
        finally:
            self._inBatchRestore = False
            # Step 8: Single coalesced command refresh
            if refreshCommands:
                steps.append("refresh_commands")
                self.refreshCommands()

        if report.ok:
            self.workspaceRestored.emit(report)
        else:
            self.restoreFailed.emit(report)
        return report

    # ------------------------------------------------------------------
    # CommandManager integration
    # ------------------------------------------------------------------
    def registerStandardCommands(
        self,
        *,
        includeDockToggles: bool = True,
        savePresetCallback: Optional[Callable[[], None]] = None,
    ) -> List[str]:
        """Register shared workspace QAction commands into CommandManager."""
        cm = self.commandManager
        if cm is None:
            return []

        ids: List[str] = []

        def _reg(cid: str, **kwargs):
            cm.register(cid, replace=True, **kwargs)
            ids.append(cid)

        _reg(
            self.CMD_DOC_SAVE,
            text="保存文档",
            icon=FluentIcon.SAVE,
            shortcut="Ctrl+S",
            group="文档",
            priority=100,
            pinned=True,
            keywords=["save", "保存", "文档"],
            handler=lambda: self._cmdSaveDocument(),
        )
        _reg(
            self.CMD_DOC_CLOSE,
            text="关闭文档",
            icon=FluentIcon.CLOSE,
            shortcut="Ctrl+W",
            group="文档",
            priority=90,
            pinned=False,
            keywords=["close", "关闭", "文档"],
            handler=lambda: self._cmdCloseDocument(),
        )
        _reg(
            self.CMD_DOC_CLOSE_ALL,
            text="关闭全部文档",
            icon=FluentIcon.CANCEL,
            group="文档",
            priority=40,
            keywords=["close all", "全部关闭"],
            handler=lambda: self._cmdCloseAllDocuments(),
        )
        _reg(
            self.CMD_EDIT_UNDO,
            text="撤销",
            icon=FluentIcon.RETURN,
            shortcut="Ctrl+Z",
            group="编辑",
            priority=95,
            pinned=True,
            keywords=["undo", "撤销"],
            handler=lambda: self._cmdUndo(),
        )
        _reg(
            self.CMD_EDIT_REDO,
            text="重做",
            icon=FluentIcon.SYNC,
            shortcut="Ctrl+Y",
            group="编辑",
            priority=94,
            pinned=True,
            keywords=["redo", "重做"],
            handler=lambda: self._cmdRedo(),
        )
        _reg(
            self.CMD_LAYOUT_RESET,
            text="恢复默认布局",
            icon=FluentIcon.LAYOUT,
            group="布局",
            priority=60,
            keywords=["reset", "layout", "默认布局"],
            handler=lambda: self.restoreDefaultLayout(),
        )
        _reg(
            self.CMD_LAYOUT_SAVE_PRESET,
            text="保存当前预设",
            icon=FluentIcon.PIN,
            group="布局",
            priority=55,
            keywords=["preset", "save", "预设"],
            handler=(
                savePresetCallback
                if savePresetCallback is not None
                else lambda: self.savePreset(self._activePresetId)
            ),
        )

        if includeDockToggles:
            for dock in self.dockHost.dockWidgets():
                name = dock.objectName()
                cid = f"workspace.dock.toggle.{name}"
                act = dock.toggleViewAction()
                cm.register(
                    cid,
                    act,
                    group="面板",
                    priority=20,
                    keywords=["dock", "panel", "面板", name, dock.windowTitle()],
                    replace=True,
                )
                ids.append(cid)

        self._registeredCommandIds = ids
        self.refreshCommands()
        return list(ids)

    def bindCommandSurfaces(
        self,
        *,
        menu: Optional[QMenu] = None,
        commandBar: Optional[Any] = None,
        hostWidget: Optional[QWidget] = None,
        commandIds: Optional[Sequence[str]] = None,
    ) -> List[str]:
        """Bind shared workspace command QActions to menu, commandBar, and hostWidget."""
        cm = self.commandManager
        if cm is None:
            return []
        ids = list(commandIds) if commandIds is not None else list(self._registeredCommandIds)
        if menu is not None:
            cm.bindMenu(menu, ids)
        if commandBar is not None:
            cm.bindCommandBar(commandBar, ids)
        if hostWidget is not None:
            cm.bindWidget(hostWidget, ids)
        return ids

    def _cmdSaveDocument(self):
        if self.documentTabs is not None:
            self.documentTabs.saveDocument()
            self.refreshCommands()

    def _cmdCloseDocument(self):
        if self.documentTabs is not None:
            did = self.documentTabs.activeDocumentId()
            if did:
                self.documentTabs.closeDocument(did)
                self.refreshCommands()

    def _cmdCloseAllDocuments(self):
        if self.documentTabs is not None:
            self.documentTabs.closeAllDocuments()
            self.refreshCommands()

    def _cmdUndo(self):
        if self.undoManager is not None:
            self.undoManager.undo()
            self.refreshCommands()

    def _cmdRedo(self):
        if self.undoManager is not None:
            self.undoManager.redo()
            self.refreshCommands()

    def refreshCommands(self):
        """Synchronize all registered workspace QAction states with active document & undo stack."""
        cm = self.commandManager
        if cm is None:
            return
        self._commandRefreshCount += 1

        active_doc = self.documentTabs.activeDocument() if self.documentTabs is not None else None
        has_doc = active_doc is not None
        has_any_doc = self.documentTabs is not None and self.documentTabs.count() > 0

        save_act = cm.action(self.CMD_DOC_SAVE)
        if save_act is not None:
            save_act.setEnabled(bool(has_doc and active_doc.dirty))

        close_act = cm.action(self.CMD_DOC_CLOSE)
        if close_act is not None:
            close_act.setEnabled(bool(has_doc and active_doc.closable))

        close_all_act = cm.action(self.CMD_DOC_CLOSE_ALL)
        if close_all_act is not None:
            close_all_act.setEnabled(bool(has_any_doc))

        undo_act = cm.action(self.CMD_EDIT_UNDO)
        if undo_act is not None:
            can_u = self.undoManager.canUndo() if self.undoManager is not None else False
            u_text = self.undoManager.undoText() if self.undoManager is not None else ""
            undo_act.setEnabled(bool(can_u))
            undo_act.setText(f"撤销 {u_text}" if (can_u and u_text) else "撤销")

        redo_act = cm.action(self.CMD_EDIT_REDO)
        if redo_act is not None:
            can_r = self.undoManager.canRedo() if self.undoManager is not None else False
            r_text = self.undoManager.redoText() if self.undoManager is not None else ""
            redo_act.setEnabled(bool(can_r))
            redo_act.setText(f"重做 {r_text}" if (can_r and r_text) else "重做")

        reset_act = cm.action(self.CMD_LAYOUT_RESET)
        if reset_act is not None:
            reset_act.setEnabled(bool(self.dockHost.hasDefaultLayout()))

        self.commandsRefreshed.emit()
