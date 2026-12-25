# coding:utf-8
"""M14.3 versioned workspace snapshot model and preset store."""
import base64
from copy import deepcopy
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

from PySide6.QtCore import QByteArray

from ._utils import atomicWriteJson, readJsonFile, utcIsoNow

WORKSPACE_SCHEMA_VERSION = 1


class SnapshotValidationError(ValueError):
    """Raised when a workspace snapshot fails structural or uniqueness checks."""


class UnsupportedSchemaError(SnapshotValidationError):
    """Raised when a serialized snapshot uses an unsupported schemaVersion."""

    def __init__(
        self,
        found_version: Any,
        supported_version: int = WORKSPACE_SCHEMA_VERSION,
        raw_data: Optional[Dict[str, Any]] = None,
    ):
        self.foundVersion = found_version
        self.supportedVersion = supported_version
        self.rawData = deepcopy(raw_data) if raw_data is not None else None
        super().__init__(
            f"不支持的工作区快照版本 schemaVersion={found_version!r}（当前支持 {supported_version}）。"
            "已保留原有数据，未做覆盖。"
        )


def _b64Encode(data: Optional[QByteArray]) -> str:
    if data is None or data.isEmpty():
        return ""
    return base64.b64encode(bytes(data.data())).decode("ascii")


def _b64Decode(text: str) -> QByteArray:
    if not text:
        return QByteArray()
    raw = base64.b64decode(text.encode("ascii"), validate=True)
    return QByteArray(raw)


def _copyRectDict(value: Optional[Dict[str, Any]]) -> Optional[Dict[str, int]]:
    if not isinstance(value, dict):
        return None
    return {
        "x": int(value.get("x", 0)),
        "y": int(value.get("y", 0)),
        "w": max(0, int(value.get("w", 0))),
        "h": max(0, int(value.get("h", 0))),
    }


@dataclass
class ScreenReference:
    """Reference information for a display captured with a workspace snapshot."""

    name: str = ""
    x: int = 0
    y: int = 0
    w: int = 0
    h: int = 0
    primary: bool = False
    devicePixelRatio: float = 1.0
    availableRect: Optional[Dict[str, int]] = None

    def toDict(self) -> Dict[str, Any]:
        return {
            "name": str(self.name),
            "x": int(self.x),
            "y": int(self.y),
            "w": max(0, int(self.w)),
            "h": max(0, int(self.h)),
            "primary": bool(self.primary),
            "devicePixelRatio": float(self.devicePixelRatio),
            "availableRect": _copyRectDict(self.availableRect),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "ScreenReference":
        if not isinstance(data, dict):
            raise SnapshotValidationError("屏幕参考信息必须为对象。")
        return cls(
            name=str(data.get("name", "")),
            x=int(data.get("x", 0)),
            y=int(data.get("y", 0)),
            w=max(0, int(data.get("w", 0))),
            h=max(0, int(data.get("h", 0))),
            primary=bool(data.get("primary", False)),
            devicePixelRatio=float(data.get("devicePixelRatio", 1.0)),
            availableRect=_copyRectDict(data.get("availableRect")),
        )


@dataclass
class DataViewSnapshot:
    """Serializable data view state attached to a document snapshot."""

    documentId: str = ""
    query: Dict[str, Any] = field(default_factory=dict)
    columnOrder: List[str] = field(default_factory=list)
    columnWidths: Dict[str, int] = field(default_factory=dict)
    selectedRecordIds: List[str] = field(default_factory=list)
    currentRecordId: Optional[str] = None
    anchorRecordId: Optional[str] = None
    anchorOffset: int = 0
    scrollPosition: int = 0
    extra: Dict[str, Any] = field(default_factory=dict)

    def toDict(self) -> Dict[str, Any]:
        return {
            "documentId": str(self.documentId),
            "query": deepcopy(self.query),
            "columnOrder": [str(c) for c in self.columnOrder],
            "columnWidths": {str(k): int(v) for k, v in self.columnWidths.items()},
            "selectedRecordIds": [str(r) for r in self.selectedRecordIds],
            "currentRecordId": None if self.currentRecordId is None else str(self.currentRecordId),
            "anchorRecordId": None if self.anchorRecordId is None else str(self.anchorRecordId),
            "anchorOffset": int(self.anchorOffset),
            "scrollPosition": int(self.scrollPosition),
            "extra": deepcopy(self.extra),
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "DataViewSnapshot":
        if not isinstance(data, dict):
            raise SnapshotValidationError("数据视图快照必须为对象。")
        raw_widths = data.get("columnWidths") or {}
        if not isinstance(raw_widths, dict):
            raise SnapshotValidationError("columnWidths 必须为对象。")
        return cls(
            documentId=str(data.get("documentId", "")),
            query=deepcopy(data.get("query") or {}),
            columnOrder=[str(c) for c in (data.get("columnOrder") or [])],
            columnWidths={str(k): int(v) for k, v in raw_widths.items()},
            selectedRecordIds=[str(r) for r in (data.get("selectedRecordIds") or [])],
            currentRecordId=(
                None if data.get("currentRecordId") is None else str(data.get("currentRecordId"))
            ),
            anchorRecordId=(
                None if data.get("anchorRecordId") is None else str(data.get("anchorRecordId"))
            ),
            anchorOffset=int(data.get("anchorOffset", 0)),
            scrollPosition=int(data.get("scrollPosition", 0)),
            extra=deepcopy(data.get("extra") or {}),
        )


@dataclass
class DocumentSnapshot:
    """Serializable state for an open document tab."""

    documentId: str
    docType: str = "document"
    title: str = ""
    order: int = 0
    viewState: Dict[str, Any] = field(default_factory=dict)
    draft: Optional[Dict[str, Any]] = None
    dirty: bool = False
    dataView: Optional[DataViewSnapshot] = None

    def toDict(self) -> Dict[str, Any]:
        return {
            "documentId": str(self.documentId),
            "docType": str(self.docType),
            "title": str(self.title),
            "order": int(self.order),
            "viewState": deepcopy(self.viewState),
            "draft": deepcopy(self.draft) if self.draft is not None else None,
            "dirty": bool(self.dirty),
            "dataView": self.dataView.toDict() if self.dataView is not None else None,
        }

    @classmethod
    def fromDict(cls, data: Dict[str, Any]) -> "DocumentSnapshot":
        if not isinstance(data, dict):
            raise SnapshotValidationError("文档快照必须为对象。")
        doc_id = str(data.get("documentId", "")).strip()
        if not doc_id:
            raise SnapshotValidationError("文档快照缺少有效的 documentId。")
        raw_dv = data.get("dataView")
        dv = DataViewSnapshot.fromDict(raw_dv) if isinstance(raw_dv, dict) else None
        raw_draft = data.get("draft")
        if raw_draft is not None and not isinstance(raw_draft, dict):
            raise SnapshotValidationError(f"文档 {doc_id!r} 的 draft 必须为对象或 null。")
        return cls(
            documentId=doc_id,
            docType=str(data.get("docType", "document")),
            title=str(data.get("title", doc_id)),
            order=int(data.get("order", 0)),
            viewState=deepcopy(data.get("viewState") or {}),
            draft=deepcopy(raw_draft) if raw_draft is not None else None,
            dirty=bool(data.get("dirty", False)),
            dataView=dv,
        )


@dataclass
class WorkspaceSnapshot:
    """Versioned M14.3 workspace snapshot containing layout, screens, docs and data views."""

    presetId: str = "default"
    presetName: str = "默认工作区"
    schemaVersion: int = WORKSPACE_SCHEMA_VERSION
    hostVersion: int = 1
    dockNames: List[str] = field(default_factory=list)
    layoutStateB64: str = ""
    windowGeometryB64: str = ""
    windowRect: Optional[Dict[str, int]] = None
    floatingDockRects: Dict[str, Dict[str, int]] = field(default_factory=dict)
    screens: List[ScreenReference] = field(default_factory=list)
    documents: List[DocumentSnapshot] = field(default_factory=list)
    activeDocumentId: Optional[str] = None
    focusedDockOrWidget: Optional[str] = None
    autoHideStates: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    createdAt: str = field(default_factory=utcIsoNow)

    def layoutStateBytes(self) -> QByteArray:
        return _b64Decode(self.layoutStateB64)

    def setLayoutStateBytes(self, state: Optional[QByteArray]):
        self.layoutStateB64 = _b64Encode(state)

    def windowGeometryBytes(self) -> QByteArray:
        return _b64Decode(self.windowGeometryB64)

    def setWindowGeometryBytes(self, geom: Optional[QByteArray]):
        self.windowGeometryB64 = _b64Encode(geom)

    def validate(self, *, checkSchemaVersion: bool = True):
        if checkSchemaVersion and self.schemaVersion != WORKSPACE_SCHEMA_VERSION:
            raise UnsupportedSchemaError(self.schemaVersion, WORKSPACE_SCHEMA_VERSION)
        if not str(self.presetId or "").strip():
            raise SnapshotValidationError("presetId 不能为空。")
        seen_docks = set()
        for name in self.dockNames:
            s = str(name).strip()
            if not s:
                raise SnapshotValidationError("dockNames 包含空名称。")
            if s in seen_docks:
                raise SnapshotValidationError(f"dockNames 存在重复名称：{s!r}。")
            seen_docks.add(s)
        seen_docs = set()
        for doc in self.documents:
            did = str(doc.documentId).strip()
            if not did:
                raise SnapshotValidationError("documents 包含空 documentId。")
            if did in seen_docs:
                raise SnapshotValidationError(f"documents 存在重复 documentId：{did!r}。")
            seen_docs.add(did)
        if self.layoutStateB64:
            try:
                _b64Decode(self.layoutStateB64)
            except Exception as exc:
                raise SnapshotValidationError(f"layoutStateB64 不是合法的 Base64 数据：{exc}") from exc
        if self.windowGeometryB64:
            try:
                _b64Decode(self.windowGeometryB64)
            except Exception as exc:
                raise SnapshotValidationError(
                    f"windowGeometryB64 不是合法的 Base64 数据：{exc}"
                ) from exc

    def clone(self) -> "WorkspaceSnapshot":
        return deepcopy(self)

    def toDict(self) -> Dict[str, Any]:
        return {
            "schemaVersion": int(self.schemaVersion),
            "presetId": str(self.presetId),
            "presetName": str(self.presetName),
            "hostVersion": int(self.hostVersion),
            "dockNames": [str(n) for n in self.dockNames],
            "layoutStateB64": str(self.layoutStateB64),
            "windowGeometryB64": str(self.windowGeometryB64),
            "windowRect": _copyRectDict(self.windowRect),
            "floatingDockRects": {
                str(k): _copyRectDict(v)
                for k, v in self.floatingDockRects.items()
                if _copyRectDict(v) is not None
            },
            "screens": [s.toDict() for s in self.screens],
            "documents": [d.toDict() for d in self.documents],
            "activeDocumentId": (
                None if self.activeDocumentId is None else str(self.activeDocumentId)
            ),
            "focusedDockOrWidget": (
                None if self.focusedDockOrWidget is None else str(self.focusedDockOrWidget)
            ),
            "autoHideStates": deepcopy(self.autoHideStates),
            "metadata": deepcopy(self.metadata),
            "createdAt": str(self.createdAt),
        }

    @classmethod
    def fromDict(
        cls,
        data: Dict[str, Any],
        *,
        allowUnknownVersion: bool = False,
    ) -> "WorkspaceSnapshot":
        if not isinstance(data, dict):
            raise SnapshotValidationError("工作区快照根对象必须为 dict。")
        ver = data.get("schemaVersion")
        if ver != WORKSPACE_SCHEMA_VERSION and not allowUnknownVersion:
            raise UnsupportedSchemaError(ver, WORKSPACE_SCHEMA_VERSION, raw_data=data)
        if not isinstance(ver, int):
            if allowUnknownVersion:
                ver = -1
            else:
                raise UnsupportedSchemaError(ver, WORKSPACE_SCHEMA_VERSION, raw_data=data)

        raw_docks = data.get("dockNames") or []
        if not isinstance(raw_docks, list):
            raise SnapshotValidationError("dockNames 必须为列表。")
        raw_screens = data.get("screens") or []
        if not isinstance(raw_screens, list):
            raise SnapshotValidationError("screens 必须为列表。")
        raw_docs = data.get("documents") or []
        if not isinstance(raw_docs, list):
            raise SnapshotValidationError("documents 必须为列表。")
        raw_floating = data.get("floatingDockRects") or {}
        if not isinstance(raw_floating, dict):
            raise SnapshotValidationError("floatingDockRects 必须为对象。")

        snap = cls(
            presetId=str(data.get("presetId", "default")),
            presetName=str(data.get("presetName", data.get("presetId", "default"))),
            schemaVersion=ver,
            hostVersion=int(data.get("hostVersion", 1)),
            dockNames=[str(n) for n in raw_docks],
            layoutStateB64=str(data.get("layoutStateB64", "")),
            windowGeometryB64=str(data.get("windowGeometryB64", "")),
            windowRect=_copyRectDict(data.get("windowRect")),
            floatingDockRects={
                str(k): _copyRectDict(v)
                for k, v in raw_floating.items()
                if _copyRectDict(v) is not None
            },
            screens=[ScreenReference.fromDict(s) for s in raw_screens],
            documents=[DocumentSnapshot.fromDict(d) for d in raw_docs],
            activeDocumentId=(
                None if data.get("activeDocumentId") is None else str(data.get("activeDocumentId"))
            ),
            focusedDockOrWidget=(
                None
                if data.get("focusedDockOrWidget") is None
                else str(data.get("focusedDockOrWidget"))
            ),
            autoHideStates=deepcopy(data.get("autoHideStates") or {}),
            metadata=deepcopy(data.get("metadata") or {}),
            createdAt=str(data.get("createdAt") or utcIsoNow()),
        )
        snap.validate(checkSchemaVersion=not allowUnknownVersion)
        return snap

    def toJson(self, *, indent: int = 2) -> str:
        return json.dumps(self.toDict(), ensure_ascii=False, indent=indent)

    @classmethod
    def fromJson(cls, text: str, *, allowUnknownVersion: bool = False) -> "WorkspaceSnapshot":
        try:
            data = json.loads(text)
        except Exception as exc:
            raise SnapshotValidationError(f"快照 JSON 解析失败：{exc}") from exc
        return cls.fromDict(data, allowUnknownVersion=allowUnknownVersion)


class PresetStore:
    """In-memory and optional explicit-file store for versioned workspace presets.

    Preserves existing valid presets and unknown-version raw payloads instead of
    overwriting them when loading corrupted or unsupported files.
    """

    def __init__(self, schemaVersion: int = WORKSPACE_SCHEMA_VERSION):
        self._schemaVersion = int(schemaVersion)
        self._presets: Dict[str, WorkspaceSnapshot] = {}
        self._preservedRawPresets: Dict[str, Dict[str, Any]] = {}
        self._lastError: str = ""
        self._warnings: List[str] = []

    def lastError(self) -> str:
        return self._lastError

    def warnings(self) -> List[str]:
        return list(self._warnings)

    def preservedRawPresets(self) -> Dict[str, Dict[str, Any]]:
        """Return raw preset dicts kept untouched due to unsupported schemaVersion."""
        return deepcopy(self._preservedRawPresets)

    def savePreset(self, snapshot: WorkspaceSnapshot, *, overwrite: bool = True) -> WorkspaceSnapshot:
        snapshot.validate(checkSchemaVersion=True)
        pid = snapshot.presetId.strip()
        if pid in self._presets and not overwrite:
            raise ValueError(f"预设 {pid!r} 已存在。")
        stored = snapshot.clone()
        self._presets[pid] = stored
        self._preservedRawPresets.pop(pid, None)
        return stored.clone()

    def getPreset(self, presetId: str) -> Optional[WorkspaceSnapshot]:
        snap = self._presets.get(str(presetId).strip())
        return snap.clone() if snap is not None else None

    def hasPreset(self, presetId: str) -> bool:
        return str(presetId).strip() in self._presets

    def listPresets(self) -> List[WorkspaceSnapshot]:
        return [s.clone() for s in self._presets.values()]

    def presetIds(self) -> List[str]:
        return list(self._presets.keys())

    def renamePreset(self, presetId: str, newName: str) -> bool:
        pid = str(presetId).strip()
        snap = self._presets.get(pid)
        if snap is None:
            return False
        name = str(newName).strip()
        if not name:
            raise ValueError("预设名称不能为空。")
        snap.presetName = name
        return True

    def deletePreset(self, presetId: str) -> bool:
        pid = str(presetId).strip()
        removed = self._presets.pop(pid, None) is not None
        raw_removed = self._preservedRawPresets.pop(pid, None) is not None
        return removed or raw_removed

    def clear(self):
        self._presets.clear()
        self._preservedRawPresets.clear()
        self._lastError = ""
        self._warnings.clear()

    def toDict(self) -> Dict[str, Any]:
        presets_dict: Dict[str, Any] = {}
        # Keep untouched unknown-version entries alongside current presets
        for pid, raw in self._preservedRawPresets.items():
            presets_dict[pid] = deepcopy(raw)
        for pid, snap in self._presets.items():
            presets_dict[pid] = snap.toDict()
        return {
            "schemaVersion": self._schemaVersion,
            "presets": presets_dict,
        }

    def saveToFile(self, path: Union[str, os.PathLike]) -> Path:
        """Atomically persist all presets (including preserved unknown entries) to `path`."""
        return atomicWriteJson(path, self.toDict())

    def loadFromFile(self, path: Union[str, os.PathLike]) -> bool:
        """Load presets safely. On corrupt file or unsupported root schemaVersion,
        existing in-memory presets are left intact and False is returned.
        """
        self._lastError = ""
        self._warnings.clear()
        try:
            data = readJsonFile(path)
        except Exception as exc:
            self._lastError = f"读取预设文件失败：{exc}"
            return False

        root_ver = data.get("schemaVersion")
        if root_ver != self._schemaVersion:
            self._lastError = (
                f"不支持的预设文件版本 schemaVersion={root_ver!r}（当前支持 {self._schemaVersion}），"
                "已保留原有数据。"
            )
            return False

        raw_presets = data.get("presets")
        if not isinstance(raw_presets, dict):
            self._lastError = "预设文件格式无效：presets 必须为对象。"
            return False

        new_presets: Dict[str, WorkspaceSnapshot] = {}
        new_preserved: Dict[str, Dict[str, Any]] = {}
        new_warnings: List[str] = []

        for pid, raw in raw_presets.items():
            if not isinstance(raw, dict):
                new_warnings.append(f"跳过无效预设条目 {pid!r}（非对象）。")
                continue
            try:
                snap = WorkspaceSnapshot.fromDict(raw)
                new_presets[snap.presetId] = snap
            except UnsupportedSchemaError as exc:
                new_preserved[str(pid)] = deepcopy(raw)
                new_warnings.append(f"保留未知版本预设 {pid!r}（schemaVersion={exc.foundVersion!r}）。")
            except SnapshotValidationError as exc:
                new_warnings.append(f"跳过损坏预设 {pid!r}：{exc}")

        if not new_presets and raw_presets and not new_preserved:
            self._lastError = "预设文件中没有任何有效预设，已保留现有预设。"
            self._warnings = new_warnings
            return False

        self._presets = new_presets
        self._preservedRawPresets = new_preserved
        self._warnings = new_warnings
        return True
