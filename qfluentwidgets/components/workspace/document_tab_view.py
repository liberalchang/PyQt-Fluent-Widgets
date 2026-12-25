# coding:utf-8
"""M14.4 B DocumentTabView with per-document state, drafts, and dirty close protection."""
from copy import deepcopy
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QLabel,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import designTokens
from ...common.icon import FluentIconBase
from ..widgets.tab_view import TabBar, TabCloseButtonDisplayMode
from ._utils import isQtValid, themeTokensDict
from .snapshot import DataViewSnapshot, DocumentSnapshot


class CloseDecision(Enum):
    """Decision returned when attempting to close a dirty document."""

    SAVE = "save"
    DISCARD = "discard"
    CANCEL = "cancel"


@dataclass
class DocumentRecord:
    """In-memory metadata and state container for an open document tab."""

    documentId: str
    docType: str
    title: str
    widget: QWidget
    icon: Optional[Union[QIcon, FluentIconBase, str]] = None
    dirty: bool = False
    closable: bool = True
    viewState: Dict[str, Any] = field(default_factory=dict)
    draft: Optional[Dict[str, Any]] = None
    dataView: Optional[DataViewSnapshot] = None
    meta: Dict[str, Any] = field(default_factory=dict)


def promptDirtyDocumentClose(parent: Optional[QWidget], doc: DocumentRecord) -> CloseDecision:
    """Default interactive Save / Discard / Cancel dialog for dirty documents."""
    box = QMessageBox(parent)
    box.setWindowTitle("未保存的更改")
    box.setText(f"文档“{doc.title}”存在未保存的更改。")
    box.setInformativeText("关闭前是否保存？")
    box.setIcon(QMessageBox.Icon.Warning)
    save_btn = box.addButton("保存", QMessageBox.ButtonRole.AcceptRole)
    discard_btn = box.addButton("放弃", QMessageBox.ButtonRole.DestructiveRole)
    box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(save_btn)
    box.exec()
    clicked = box.clickedButton()
    if clicked is save_btn:
        return CloseDecision.SAVE
    if clicked is discard_btn:
        return CloseDecision.DISCARD
    return CloseDecision.CANCEL


class DocumentTabView(QWidget):
    """Multi-document tab container reusing Fluent TabBar + QStackedWidget.

    Features:
      - Stable documentId identity decoupled from tab order
      - Dirty flag indicator and Save / Discard / Cancel close protection
      - Automatic draft & viewState capture on tab switch (documents stay isolated)
      - Save failure keeps the document open and dirty
      - Structured DocumentSnapshot export for WorkspaceManager
    """

    documentOpened = Signal(str)
    documentClosed = Signal(str)
    documentActivated = Signal(str)  # documentId or "" when empty
    documentDirtyChanged = Signal(str, bool)
    documentTitleChanged = Signal(str, str)
    documentOrderChanged = Signal(list)  # ordered list of documentIds
    documentCloseRejected = Signal(str, str)  # (documentId, reason)
    documentAddRequested = Signal()
    draftSaved = Signal(str, object)  # (documentId, draft dict)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        emptyText: str = "暂无打开的文档",
        movable: bool = True,
        scrollable: bool = True,
        showAddButton: bool = True,
        interactiveClosePrompt: bool = False,
    ):
        super().__init__(parent)
        self.setObjectName("documentTabView")

        self._records: List[DocumentRecord] = []
        self._activeId: Optional[str] = None
        self._switching = False
        self._interactiveClosePrompt = bool(interactiveClosePrompt)

        self._closeConfirmHandler: Optional[Callable[[DocumentRecord], CloseDecision]] = None
        self._saveHandler: Optional[Callable[[DocumentRecord], bool]] = None
        self._draftCaptureHandler: Optional[Callable[[DocumentRecord], Optional[Dict[str, Any]]]] = None
        self._draftApplyHandler: Optional[Callable[[DocumentRecord, Dict[str, Any]], None]] = None
        self._viewStateCaptureHandler: Optional[Callable[[DocumentRecord], Dict[str, Any]]] = None
        self._viewStateApplyHandler: Optional[Callable[[DocumentRecord, Dict[str, Any]], None]] = None
        self._dataViewCaptureHandler: Optional[
            Callable[[DocumentRecord], Optional[DataViewSnapshot]]
        ] = None
        self._dataViewApplyHandler: Optional[
            Callable[[DocumentRecord, DataViewSnapshot], None]
        ] = None

        self.tabBar = TabBar(self)
        self.tabBar.setMovable(movable)
        self.tabBar.setScrollable(scrollable)
        self.tabBar.setCloseButtonDisplayMode(TabCloseButtonDisplayMode.ALWAYS)
        self.tabBar.setAddButtonVisible(showAddButton)
        self.tabBar.setTabShadowEnabled(False)

        self._contentSwitcher = QStackedWidget(self)
        self._emptyLabel = QLabel(emptyText, self)
        self._emptyLabel.setObjectName("documentTabEmptyLabel")
        self._emptyLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._docStack = QStackedWidget(self)
        self._contentSwitcher.addWidget(self._emptyLabel)
        self._contentSwitcher.addWidget(self._docStack)
        self._contentSwitcher.setCurrentIndex(0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tabBar, 0)
        layout.addWidget(self._contentSwitcher, 1)

        self.tabBar.currentChanged.connect(self._onTabCurrentChanged)
        self.tabBar.tabCloseRequested.connect(self._onTabCloseRequested)
        self.tabBar.tabMoved.connect(self._onTabMoved)
        self.tabBar.tabAddRequested.connect(self.documentAddRequested)

        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()

    # ------------------------------------------------------------------
    # Handlers & configuration
    # ------------------------------------------------------------------
    def setEmptyText(self, text: str):
        self._emptyLabel.setText(str(text))

    def setInteractiveClosePrompt(self, enabled: bool):
        self._interactiveClosePrompt = bool(enabled)

    def setCloseConfirmHandler(
        self, handler: Optional[Callable[[DocumentRecord], CloseDecision]]
    ):
        self._closeConfirmHandler = handler

    def setSaveHandler(self, handler: Optional[Callable[[DocumentRecord], bool]]):
        self._saveHandler = handler

    def setDraftHandlers(
        self,
        capture: Optional[Callable[[DocumentRecord], Optional[Dict[str, Any]]]] = None,
        apply: Optional[Callable[[DocumentRecord, Dict[str, Any]], None]] = None,
    ):
        self._draftCaptureHandler = capture
        self._draftApplyHandler = apply

    def setViewStateHandlers(
        self,
        capture: Optional[Callable[[DocumentRecord], Dict[str, Any]]] = None,
        apply: Optional[Callable[[DocumentRecord, Dict[str, Any]], None]] = None,
    ):
        self._viewStateCaptureHandler = capture
        self._viewStateApplyHandler = apply

    def setDataViewHandlers(
        self,
        capture: Optional[Callable[[DocumentRecord], Optional[DataViewSnapshot]]] = None,
        apply: Optional[Callable[[DocumentRecord, DataViewSnapshot], None]] = None,
    ):
        self._dataViewCaptureHandler = capture
        self._dataViewApplyHandler = apply

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _routeKey(documentId: str) -> str:
        return f"ws_doc:{documentId}"

    @staticmethod
    def _formatTabText(title: str, dirty: bool) -> str:
        return f"● {title}" if dirty else title

    def _indexOf(self, documentId: str) -> int:
        did = str(documentId)
        for idx, rec in enumerate(self._records):
            if rec.documentId == did:
                return idx
        return -1

    def _captureRecordState(self, rec: DocumentRecord):
        if self._draftCaptureHandler is not None:
            try:
                captured = self._draftCaptureHandler(rec)
                if captured is not None:
                    rec.draft = deepcopy(captured)
                    self.draftSaved.emit(rec.documentId, deepcopy(captured))
            except Exception:
                pass
        if self._viewStateCaptureHandler is not None:
            try:
                state = self._viewStateCaptureHandler(rec)
                if isinstance(state, dict):
                    rec.viewState = deepcopy(state)
            except Exception:
                pass
        if self._dataViewCaptureHandler is not None:
            try:
                dv = self._dataViewCaptureHandler(rec)
                if isinstance(dv, DataViewSnapshot):
                    dv.documentId = rec.documentId
                    rec.dataView = deepcopy(dv)
            except Exception:
                pass

    def _applyRecordState(self, rec: DocumentRecord):
        if rec.draft is not None and self._draftApplyHandler is not None:
            self._draftApplyHandler(rec, deepcopy(rec.draft))
        if rec.viewState and self._viewStateApplyHandler is not None:
            self._viewStateApplyHandler(rec, deepcopy(rec.viewState))
        if rec.dataView is not None and self._dataViewApplyHandler is not None:
            self._dataViewApplyHandler(rec, deepcopy(rec.dataView))

    def _updateEmptySwitcher(self):
        self._contentSwitcher.setCurrentIndex(1 if self._records else 0)

    def _updateTabCloseVisibility(self, index: int, closable: bool):
        item = self.tabBar.tabItem(index)
        if item is not None and isQtValid(item):
            mode = (
                TabCloseButtonDisplayMode.ALWAYS
                if closable
                else TabCloseButtonDisplayMode.NEVER
            )
            item.setCloseButtonDisplayMode(mode)

    # ------------------------------------------------------------------
    # Document lifecycle
    # ------------------------------------------------------------------
    def openDocument(
        self,
        documentId: str,
        widget: QWidget,
        title: str,
        *,
        docType: str = "document",
        icon: Optional[Union[QIcon, FluentIconBase, str]] = None,
        closable: bool = True,
        activate: bool = True,
        index: int = -1,
        meta: Optional[Dict[str, Any]] = None,
        viewState: Optional[Dict[str, Any]] = None,
        draft: Optional[Dict[str, Any]] = None,
        dirty: bool = False,
        dataView: Optional[DataViewSnapshot] = None,
    ) -> DocumentRecord:
        did = str(documentId).strip()
        if not did:
            raise ValueError("documentId 不能为空。")

        existing_idx = self._indexOf(did)
        if existing_idx >= 0:
            rec = self._records[existing_idx]
            if activate:
                self.activateDocument(did)
            return rec

        rec = DocumentRecord(
            documentId=did,
            docType=str(docType),
            title=str(title),
            widget=widget,
            icon=icon,
            dirty=bool(dirty),
            closable=bool(closable),
            viewState=deepcopy(viewState) if viewState else {},
            draft=deepcopy(draft) if draft is not None else None,
            dataView=deepcopy(dataView) if dataView is not None else None,
            meta=deepcopy(meta) if meta else {},
        )

        # Save outgoing active doc state before adding/switching
        if activate and self._activeId is not None:
            cur_rec = self.document(self._activeId)
            if cur_rec is not None:
                self._captureRecordState(cur_rec)

        insert_at = len(self._records) if index < 0 or index > len(self._records) else int(index)
        label = self._formatTabText(rec.title, rec.dirty)

        self._switching = True
        was_blocked = self.tabBar.blockSignals(True)
        try:
            self.tabBar.insertTab(insert_at, self._routeKey(did), label, icon)
            self._updateTabCloseVisibility(insert_at, rec.closable)
            self._docStack.insertWidget(insert_at, widget)
            self._records.insert(insert_at, rec)
            self._updateEmptySwitcher()

            if activate or len(self._records) == 1:
                self.tabBar.setCurrentIndex(insert_at)
                self._docStack.setCurrentIndex(insert_at)
                self._activeId = did
        finally:
            self.tabBar.blockSignals(was_blocked)
            self._switching = False

        self.documentOpened.emit(did)
        if self._activeId == did:
            self.documentActivated.emit(did)
        self.documentOrderChanged.emit(self.documentIds())
        return rec

    def activateDocument(self, documentId: str) -> bool:
        idx = self._indexOf(documentId)
        if idx < 0:
            return False
        target = self._records[idx]
        if self._activeId == target.documentId and self._docStack.currentIndex() == idx:
            return True

        # Preserve draft & viewState of the document we are leaving
        if self._activeId is not None and self._activeId != target.documentId:
            outgoing = self.document(self._activeId)
            if outgoing is not None:
                self._captureRecordState(outgoing)

        self._switching = True
        was_blocked = self.tabBar.blockSignals(True)
        try:
            self.tabBar.setCurrentIndex(idx)
            self._docStack.setCurrentIndex(idx)
            self._activeId = target.documentId
        finally:
            self.tabBar.blockSignals(was_blocked)
            self._switching = False

        self.documentActivated.emit(target.documentId)
        return True

    def saveDocument(self, documentId: Optional[str] = None) -> bool:
        """Capture draft and invoke saveHandler for the given (or active) document."""
        did = self._activeId if documentId is None else str(documentId)
        if not did:
            return False
        rec = self.document(did)
        if rec is None:
            return False
        self._captureRecordState(rec)
        if self._saveHandler is None:
            return False
        try:
            ok = bool(self._saveHandler(rec))
        except Exception:
            return False
        if ok:
            self.setDocumentDirty(did, False)
        return ok

    def closeDocument(
        self,
        documentId: str,
        *,
        force: bool = False,
        deleteWidget: bool = False,
    ) -> bool:
        idx = self._indexOf(documentId)
        if idx < 0:
            return False
        rec = self._records[idx]

        if not force and not rec.closable:
            self.documentCloseRejected.emit(rec.documentId, "not_closable")
            return False

        # Capture latest draft before deciding
        self._captureRecordState(rec)

        if not force and rec.dirty:
            if self._closeConfirmHandler is not None:
                decision = self._closeConfirmHandler(rec)
            elif self._interactiveClosePrompt:
                decision = promptDirtyDocumentClose(self, rec)
            else:
                decision = CloseDecision.CANCEL

            if decision == CloseDecision.CANCEL:
                self.documentCloseRejected.emit(rec.documentId, "cancelled")
                return False
            if decision == CloseDecision.SAVE:
                if not self.saveDocument(rec.documentId):
                    self.documentCloseRejected.emit(rec.documentId, "save_failed")
                    return False

        was_active = (self._activeId == rec.documentId)
        next_idx = -1
        if len(self._records) > 1:
            if was_active:
                next_idx = idx - 1 if idx > 0 else 0
            else:
                cur_idx = self._indexOf(self._activeId) if self._activeId else 0
                next_idx = cur_idx - 1 if idx < cur_idx else cur_idx

        self._switching = True
        was_blocked = self.tabBar.blockSignals(True)
        try:
            self._docStack.removeWidget(rec.widget)
            self._records.pop(idx)
            self.tabBar.removeTab(idx)

            if self._records and next_idx >= 0:
                next_idx = min(next_idx, len(self._records) - 1)
                # Ensure TabBar internal _currentIndex & selection match next_idx cleanly
                for i in range(self.tabBar.count()):
                    it = self.tabBar.tabItem(i)
                    if it is not None and isQtValid(it):
                        it.setSelected(i == next_idx)
                self.tabBar._currentIndex = next_idx
                self._docStack.setCurrentIndex(next_idx)
                self._activeId = self._records[next_idx].documentId
            else:
                self.tabBar._currentIndex = -1
                self._activeId = None
            self._updateEmptySwitcher()
        finally:
            self.tabBar.blockSignals(was_blocked)
            self._switching = False

        if deleteWidget and isQtValid(rec.widget):
            rec.widget.deleteLater()

        self.documentClosed.emit(rec.documentId)
        if was_active:
            self.documentActivated.emit(self._activeId or "")
        self.documentOrderChanged.emit(self.documentIds())
        return True

    def closeAllDocuments(
        self,
        *,
        force: bool = False,
        deleteWidget: bool = False,
    ) -> Tuple[List[str], List[str]]:
        closed: List[str] = []
        kept: List[str] = []
        for did in list(self.documentIds()):
            if self.closeDocument(did, force=force, deleteWidget=deleteWidget):
                closed.append(did)
            else:
                kept.append(did)
        return closed, kept

    def moveDocument(self, fromIndex: int, toIndex: int) -> bool:
        n = len(self._records)
        if not (0 <= fromIndex < n and 0 <= toIndex < n) or fromIndex == toIndex:
            return False
        self._switching = True
        was_blocked = self.tabBar.blockSignals(True)
        try:
            rec = self._records.pop(fromIndex)
            self._records.insert(toIndex, rec)

            w = self._docStack.widget(fromIndex)
            self._docStack.removeWidget(w)
            self._docStack.insertWidget(toIndex, w)

            # Reorder TabBar items directly to keep routeKeys & icons intact
            item = self.tabBar.items.pop(fromIndex)
            self.tabBar.items.insert(toIndex, item)
            for it in self.tabBar.items:
                self.tabBar.itemLayout.removeWidget(it)
            for it in self.tabBar.items:
                self.tabBar.itemLayout.addWidget(it, 1)

            if self._activeId is not None:
                active_idx = self._indexOf(self._activeId)
                if active_idx >= 0:
                    self._docStack.setCurrentIndex(active_idx)
                    self.tabBar._currentIndex = active_idx
                    for i, it in enumerate(self.tabBar.items):
                        it.setSelected(i == active_idx)
        finally:
            self.tabBar.blockSignals(was_blocked)
            self._switching = False
        self.documentOrderChanged.emit(self.documentIds())
        return True

    def reorderDocuments(self, orderedIds: Sequence[str]):
        """Reorder open tabs to follow `orderedIds`; unspecified tabs keep relative order."""
        desired = [str(d) for d in orderedIds]
        target_order: List[str] = []
        seen = set()
        for did in desired:
            if self._indexOf(did) >= 0 and did not in seen:
                target_order.append(did)
                seen.add(did)
        for rec in self._records:
            if rec.documentId not in seen:
                target_order.append(rec.documentId)
                seen.add(rec.documentId)
        for target_idx, did in enumerate(target_order):
            cur_idx = self._indexOf(did)
            if cur_idx != target_idx and cur_idx >= 0:
                self.moveDocument(cur_idx, target_idx)

    # ------------------------------------------------------------------
    # Properties & queries
    # ------------------------------------------------------------------
    def count(self) -> int:
        return len(self._records)

    def hasDocument(self, documentId: str) -> bool:
        return self._indexOf(documentId) >= 0

    def document(self, documentId: str) -> Optional[DocumentRecord]:
        idx = self._indexOf(documentId)
        return self._records[idx] if idx >= 0 else None

    def documents(self) -> List[DocumentRecord]:
        return list(self._records)

    def documentIds(self) -> List[str]:
        return [r.documentId for r in self._records]

    def activeDocumentId(self) -> Optional[str]:
        return self._activeId

    def activeDocument(self) -> Optional[DocumentRecord]:
        return self.document(self._activeId) if self._activeId else None

    def setDocumentDirty(self, documentId: str, dirty: bool) -> bool:
        idx = self._indexOf(documentId)
        if idx < 0:
            return False
        rec = self._records[idx]
        new_dirty = bool(dirty)
        if rec.dirty == new_dirty:
            return True
        rec.dirty = new_dirty
        self.tabBar.setTabText(idx, self._formatTabText(rec.title, rec.dirty))
        self.documentDirtyChanged.emit(rec.documentId, rec.dirty)
        return True

    def isDocumentDirty(self, documentId: str) -> bool:
        rec = self.document(documentId)
        return bool(rec.dirty) if rec is not None else False

    def hasDirtyDocuments(self) -> bool:
        return any(r.dirty for r in self._records)

    def dirtyDocumentIds(self) -> List[str]:
        return [r.documentId for r in self._records if r.dirty]

    def setDocumentTitle(self, documentId: str, title: str) -> bool:
        idx = self._indexOf(documentId)
        if idx < 0:
            return False
        rec = self._records[idx]
        new_title = str(title)
        if rec.title == new_title:
            return True
        rec.title = new_title
        self.tabBar.setTabText(idx, self._formatTabText(rec.title, rec.dirty))
        self.documentTitleChanged.emit(rec.documentId, rec.title)
        return True

    def setDocumentDraft(self, documentId: str, draft: Optional[Dict[str, Any]]) -> bool:
        rec = self.document(documentId)
        if rec is None:
            return False
        rec.draft = deepcopy(draft) if draft is not None else None
        if draft is not None:
            self.draftSaved.emit(rec.documentId, deepcopy(draft))
        return True

    def documentDraft(self, documentId: str) -> Optional[Dict[str, Any]]:
        rec = self.document(documentId)
        return deepcopy(rec.draft) if rec is not None and rec.draft is not None else None

    def setDocumentViewState(self, documentId: str, state: Dict[str, Any]) -> bool:
        rec = self.document(documentId)
        if rec is None:
            return False
        rec.viewState = deepcopy(state) if isinstance(state, dict) else {}
        return True

    def documentViewState(self, documentId: str) -> Dict[str, Any]:
        rec = self.document(documentId)
        return deepcopy(rec.viewState) if rec is not None else {}

    def setDocumentDataView(
        self, documentId: str, dataView: Optional[DataViewSnapshot]
    ) -> bool:
        rec = self.document(documentId)
        if rec is None:
            return False
        if dataView is not None:
            dv = deepcopy(dataView)
            dv.documentId = rec.documentId
            rec.dataView = dv
        else:
            rec.dataView = None
        return True

    def documentDataView(self, documentId: str) -> Optional[DataViewSnapshot]:
        rec = self.document(documentId)
        return deepcopy(rec.dataView) if rec is not None and rec.dataView is not None else None

    def captureAllStates(self):
        """Capture live drafts, viewStates and dataViews for all open documents."""
        for rec in self._records:
            self._captureRecordState(rec)

    def applyDocumentState(self, documentId: str) -> bool:
        rec = self.document(documentId)
        if rec is None:
            return False
        self._applyRecordState(rec)
        return True

    def exportDocumentSnapshots(self) -> List[DocumentSnapshot]:
        """Export ordered DocumentSnapshot list after capturing live states."""
        self.captureAllStates()
        out: List[DocumentSnapshot] = []
        for idx, rec in enumerate(self._records):
            out.append(
                DocumentSnapshot(
                    documentId=rec.documentId,
                    docType=rec.docType,
                    title=rec.title,
                    order=idx,
                    viewState=deepcopy(rec.viewState),
                    draft=deepcopy(rec.draft) if rec.draft is not None else None,
                    dirty=rec.dirty,
                    dataView=deepcopy(rec.dataView) if rec.dataView is not None else None,
                )
            )
        return out

    # ------------------------------------------------------------------
    # TabBar slots
    # ------------------------------------------------------------------
    def _onTabCurrentChanged(self, index: int):
        if self._switching:
            return
        if not (0 <= index < len(self._records)):
            return
        self.activateDocument(self._records[index].documentId)

    def _onTabCloseRequested(self, index: int):
        if not (0 <= index < len(self._records)):
            return
        self.closeDocument(self._records[index].documentId)

    def _onTabMoved(self, fromIndex: int, toIndex: int):
        if self._switching:
            return
        if not (0 <= fromIndex < len(self._records) and 0 <= toIndex < len(self._records)):
            return
        rec = self._records.pop(fromIndex)
        self._records.insert(toIndex, rec)
        w = self._docStack.widget(fromIndex)
        self._docStack.removeWidget(w)
        self._docStack.insertWidget(toIndex, w)
        if self._activeId is not None:
            active_idx = self._indexOf(self._activeId)
            if active_idx >= 0:
                self._docStack.setCurrentIndex(active_idx)
        self.documentOrderChanged.emit(self.documentIds())

    # ------------------------------------------------------------------
    # Styling
    # ------------------------------------------------------------------
    def _applyDesignTokens(self):
        if not isQtValid(self):
            return
        t = themeTokensDict(self)
        self.setStyleSheet(
            f"""
            QWidget#documentTabView {{
                background: {t['bgBase']};
                color: {t['text']};
            }}
            QLabel#documentTabEmptyLabel {{
                background: {t['bgBase']};
                color: {t['textSec']};
                font-size: 13px;
            }}
            """
        )
