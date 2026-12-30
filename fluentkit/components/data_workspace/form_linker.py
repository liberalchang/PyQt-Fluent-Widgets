# coding:utf-8
"""DataFormBinder: links FluentForm with per-document draft preservation,
hidden-field submit policies, dirty-close protection, versioned async field
validation, optimistic-concurrency conflict handling, and undo history.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from PySide6.QtCore import QObject, Signal

from ..widgets.fluent_form import FluentForm
from .contracts import (
    AsyncValidationRequest,
    AsyncValidationResult,
    DataEditEntry,
    DataEditHistory,
    DirtyCloseChoice,
    HiddenFieldPolicy,
    MutationResult,
)


@dataclass
class _DocumentDraft:
    docId: str
    baseValues: Dict[str, Any] = field(default_factory=dict)
    baseRevision: int = 1
    draftValues: Dict[str, Any] = field(default_factory=dict)
    dirty: bool = False
    conflictServerRecord: Optional[Dict[str, Any]] = None
    conflictServerRevision: Optional[int] = None


class DataFormBinder(QObject):
    """Coordinates a FluentForm across multiple documents with draft & async-validation safety."""

    activeDocumentChanged = Signal(str)
    dirtyChanged = Signal(str, bool)
    asyncValidationApplied = Signal(str, str, bool, str)  # docId, fieldKey, valid, message
    asyncValidationIgnored = Signal(str, str, int)  # docId, fieldKey, staleValueVersion
    commitSucceeded = Signal(str, dict, int)  # docId, submittedChanges, newRevision
    commitConflict = Signal(str, dict, dict, int)  # docId, draftValues, serverRecord, serverRevision
    commitFailed = Signal(str, str)  # docId, error

    def __init__(
        self,
        form: FluentForm,
        *,
        hiddenFieldPolicy: HiddenFieldPolicy = HiddenFieldPolicy.INCLUDE,
        history: Optional[DataEditHistory] = None,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent or form)
        self._form = form
        self._hiddenFieldPolicy = hiddenFieldPolicy
        self._history = history if history is not None else DataEditHistory()
        self._documents: Dict[str, _DocumentDraft] = {}
        self._activeDocId: Optional[str] = None
        self._syncing = False
        self._disposed = False

        # Async validation version tracking keyed by (docId, fieldKey)
        self._fieldVersions: Dict[Tuple[str, str], int] = {}
        self._nextValidationReqId = 1
        self._asyncValidators: Dict[str, Callable[[AsyncValidationRequest, Callable[[AsyncValidationResult], None]], None]] = {}

        self._form.fieldChanged.connect(self._onFieldChanged)

    def form(self) -> FluentForm:
        return self._form

    def history(self) -> DataEditHistory:
        return self._history

    def hiddenFieldPolicy(self) -> HiddenFieldPolicy:
        return self._hiddenFieldPolicy

    def setHiddenFieldPolicy(self, policy: HiddenFieldPolicy):
        self._hiddenFieldPolicy = policy

    def activeDocumentId(self) -> Optional[str]:
        return self._activeDocId

    def isDirty(self, docId: Optional[str] = None) -> bool:
        target = self._activeDocId if docId is None else docId
        if target is None or target not in self._documents:
            return False
        return self._documents[target].dirty

    def draftValues(self, docId: Optional[str] = None) -> Dict[str, Any]:
        target = self._activeDocId if docId is None else docId
        if target is None or target not in self._documents:
            return {}
        return dict(self._documents[target].draftValues)

    def openDocument(
        self,
        docId: str,
        values: Mapping[str, Any],
        *,
        revision: int = 1,
        activate: bool = True,
    ):
        """Register or switch to a document. Existing unsaved drafts are preserved on switch."""
        docId = str(docId)
        if docId not in self._documents:
            base = dict(values)
            self._documents[docId] = _DocumentDraft(
                docId=docId,
                baseValues=base,
                baseRevision=int(revision),
                draftValues=dict(base),
                dirty=False,
            )
        if activate:
            self.switchDocument(docId)

    def switchDocument(self, docId: str) -> bool:
        """Save current document draft and restore target document draft into FluentForm."""
        docId = str(docId)
        if docId not in self._documents:
            return False
        if self._activeDocId is not None and self._activeDocId in self._documents:
            self._captureActiveDraft()
        self._activeDocId = docId
        doc = self._documents[docId]
        self._syncing = True
        try:
            self._form.clearErrors()
            self._form.setValues(doc.draftValues, emitSignal=False)
        finally:
            self._syncing = False
        self.activeDocumentChanged.emit(docId)
        return True

    def _captureActiveDraft(self):
        if self._activeDocId is None or self._activeDocId not in self._documents:
            return
        doc = self._documents[self._activeDocId]
        # Always retain hidden field values in draft so viewport shrinking never wipes them!
        current = self._form.values(includeHidden=True, includeDisabled=True)
        doc.draftValues.update(current)

    def _onFieldChanged(self, key: str, value: Any):
        if self._syncing or self._disposed or self._activeDocId is None:
            return
        doc = self._documents.get(self._activeDocId)
        if doc is None:
            return
        doc.draftValues[key] = value
        new_dirty = any(
            doc.draftValues.get(k) != doc.baseValues.get(k)
            for k in set(doc.draftValues.keys()) | set(doc.baseValues.keys())
        )
        if new_dirty != doc.dirty:
            doc.dirty = new_dirty
            self.dirtyChanged.emit(doc.docId, doc.dirty)

        # Trigger registered async validator with bumped version
        validator = self._asyncValidators.get(key)
        if validator is not None:
            self.triggerAsyncValidation(key, value)

    # ------------------------------------------------------------------
    # Versioned async validation
    # ------------------------------------------------------------------
    def registerAsyncValidator(
        self,
        fieldKey: str,
        validator: Callable[[AsyncValidationRequest, Callable[[AsyncValidationResult], None]], None],
    ):
        self._asyncValidators[str(fieldKey)] = validator

    def triggerAsyncValidation(self, fieldKey: str, value: Any) -> Optional[AsyncValidationRequest]:
        if self._disposed or self._activeDocId is None:
            return None
        validator = self._asyncValidators.get(fieldKey)
        if validator is None:
            return None
        vk = (self._activeDocId, fieldKey)
        version = self._fieldVersions.get(vk, 0) + 1
        self._fieldVersions[vk] = version
        req_id = self._nextValidationReqId
        self._nextValidationReqId += 1
        req = AsyncValidationRequest(
            requestId=req_id,
            documentId=self._activeDocId,
            fieldKey=fieldKey,
            valueVersion=version,
            value=value,
        )
        validator(req, self.applyAsyncValidationResult)
        return req

    def applyAsyncValidationResult(self, result: AsyncValidationResult) -> bool:
        """Apply async validation ONLY if document, field, and valueVersion are still current."""
        if self._disposed:
            return False
        vk = (result.documentId, result.fieldKey)
        latest_ver = self._fieldVersions.get(vk, 0)
        if result.valueVersion != latest_ver or result.documentId != self._activeDocId:
            self.asyncValidationIgnored.emit(result.documentId, result.fieldKey, result.valueVersion)
            return False
        if result.valid:
            self._form.clearFieldError(result.fieldKey)
        else:
            self._form.setFieldError(result.fieldKey, result.message or "校验未通过")
        self.asyncValidationApplied.emit(
            result.documentId,
            result.fieldKey,
            result.valid,
            result.message,
        )
        return True

    # ------------------------------------------------------------------
    # Hidden-field submission policy & commit
    # ------------------------------------------------------------------
    def buildSubmitPayload(self, docId: Optional[str] = None) -> Dict[str, Any]:
        target = self._activeDocId if docId is None else docId
        if target == self._activeDocId and self._activeDocId is not None:
            self._captureActiveDraft()
        if target is None or target not in self._documents:
            return {}
        doc = self._documents[target]
        if self._hiddenFieldPolicy == HiddenFieldPolicy.INCLUDE:
            return dict(doc.draftValues)
        payload: Dict[str, Any] = {}
        for key in self._form.fieldKeys():
            if self._form.isFieldVisible(key):
                payload[key] = doc.draftValues.get(key)
            elif self._hiddenFieldPolicy == HiddenFieldPolicy.USE_DEFAULT:
                entry = self._form._entries.get(key)
                if entry is not None:
                    payload[key] = entry.default
            # OMIT drops hidden keys completely
        return payload

    def changedFields(self, docId: Optional[str] = None) -> Dict[str, Any]:
        target = self._activeDocId if docId is None else docId
        if target is None or target not in self._documents:
            return {}
        doc = self._documents[target]
        payload = self.buildSubmitPayload(target)
        return {k: v for k, v in payload.items() if v != doc.baseValues.get(k)}

    def commitActive(
        self,
        saveFn: Callable[[str, int, Dict[str, Any]], MutationResult],
        *,
        focusFirstError: bool = True,
    ) -> Tuple[bool, str]:
        """Validate form and submit changed fields with optimistic-concurrency handling."""
        if self._activeDocId is None or self._activeDocId not in self._documents:
            return False, "无活跃文档"
        self._captureActiveDraft()
        if not self._form.validate(focusFirstError=focusFirstError):
            return False, "表单校验未通过"
        doc = self._documents[self._activeDocId]
        changes = self.changedFields(doc.docId)
        if not changes:
            return True, ""

        before = {k: doc.baseValues.get(k) for k in changes.keys()}
        result = saveFn(doc.docId, doc.baseRevision, changes)
        if result.ok:
            new_rev = int(result.newRevision if result.newRevision is not None else doc.baseRevision + 1)
            prev_rev = doc.baseRevision
            doc.baseValues.update(changes)
            doc.baseRevision = new_rev
            doc.dirty = False
            doc.conflictServerRecord = None
            doc.conflictServerRevision = None
            self._history.push(
                DataEditEntry(
                    rowId=doc.docId,
                    before=before,
                    after=dict(changes),
                    beforeRevision=prev_rev,
                    afterRevision=new_rev,
                    description=f"表单提交 {doc.docId}",
                )
            )
            self.dirtyChanged.emit(doc.docId, False)
            self.commitSucceeded.emit(doc.docId, dict(changes), new_rev)
            return True, ""

        if result.conflict:
            doc.conflictServerRecord = dict(result.serverRecord or {})
            doc.conflictServerRevision = int(
                result.serverRevision if result.serverRevision is not None else doc.baseRevision
            )
            # Keep user's draft intact!
            self.commitConflict.emit(
                doc.docId,
                dict(doc.draftValues),
                dict(doc.conflictServerRecord),
                doc.conflictServerRevision,
            )
            return False, result.error or "修订冲突"

        self.commitFailed.emit(doc.docId, result.error or "保存失败")
        return False, result.error or "保存失败"

    def diffWithServer(self, docId: Optional[str] = None) -> Dict[str, Tuple[Any, Any]]:
        """Return {field: (local_draft_value, server_value)} for conflicted document."""
        target = self._activeDocId if docId is None else docId
        doc = self._documents.get(target or "")
        if doc is None or doc.conflictServerRecord is None:
            return {}
        diffs: Dict[str, Tuple[Any, Any]] = {}
        for k in set(doc.draftValues.keys()) | set(doc.conflictServerRecord.keys()):
            lv = doc.draftValues.get(k)
            sv = doc.conflictServerRecord.get(k)
            if lv != sv:
                diffs[k] = (lv, sv)
        return diffs

    def reloadLatest(self, docId: Optional[str] = None) -> bool:
        """Reload conflicted document from last received server record, discarding local draft."""
        target = self._activeDocId if docId is None else docId
        doc = self._documents.get(target or "")
        if doc is None or doc.conflictServerRecord is None:
            return False
        doc.baseValues = dict(doc.conflictServerRecord)
        doc.draftValues = dict(doc.conflictServerRecord)
        doc.baseRevision = int(doc.conflictServerRevision or doc.baseRevision)
        doc.dirty = False
        doc.conflictServerRecord = None
        doc.conflictServerRevision = None
        if doc.docId == self._activeDocId:
            self._syncing = True
            try:
                self._form.setValues(doc.draftValues, emitSignal=False)
                self._form.clearErrors()
            finally:
                self._syncing = False
        self.dirtyChanged.emit(doc.docId, False)
        return True

    # ------------------------------------------------------------------
    # Dirty close guard
    # ------------------------------------------------------------------
    def requestClose(
        self,
        docId: str,
        resolver: Callable[[str], DirtyCloseChoice],
        *,
        saveFn: Optional[Callable[[str, int, Dict[str, Any]], MutationResult]] = None,
    ) -> bool:
        """Attempt to close a document. Returns True only if safely closed.

        If dirty: asks resolver for SAVE/DISCARD/CANCEL. Save failure keeps document open!
        """
        docId = str(docId)
        doc = self._documents.get(docId)
        if doc is None:
            return True
        if docId == self._activeDocId:
            self._captureActiveDraft()
        if not doc.dirty:
            self._removeDocument(docId)
            return True

        choice = resolver(docId)
        if choice == DirtyCloseChoice.CANCEL:
            return False
        if choice == DirtyCloseChoice.DISCARD:
            self._removeDocument(docId)
            return True
        if choice == DirtyCloseChoice.SAVE:
            if saveFn is None:
                return False
            prev_active = self._activeDocId
            if docId != self._activeDocId:
                self.switchDocument(docId)
            ok, _err = self.commitActive(saveFn)
            if not ok:
                # Keep document open on save failure!
                return False
            self._removeDocument(docId)
            if prev_active and prev_active != docId and prev_active in self._documents:
                self.switchDocument(prev_active)
            return True
        return False

    def _removeDocument(self, docId: str):
        self._documents.pop(docId, None)
        if self._activeDocId == docId:
            self._activeDocId = None

    def dispose(self):
        if self._disposed:
            return
        self._disposed = True
        try:
            self._form.fieldChanged.disconnect(self._onFieldChanged)
        except (RuntimeError, TypeError):
            pass
