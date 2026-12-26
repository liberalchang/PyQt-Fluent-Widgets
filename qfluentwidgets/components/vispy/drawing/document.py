# coding:utf-8
"""Core document, transaction, session, snapshot, and view-cache models.

Decouples pure 2D vector data from Qt widgets, Vispy visuals, and GPU state:
- ``DrawingDocument`` holds layers, entities, relations, and per-layer order.
- ``EditorSession`` holds tool, gesture, selection (ordered & unique), viewport,
  and tool defaults without polluting entity data.
- ``EditOperation`` / ``ChangeSet`` provide single-commit transactional edits
  backed by ``UndoRedoManager`` (per-document isolated stack).
- ``ViewCache`` tracks viewport visuals so they can be destroyed and rebuilt.
"""
from __future__ import annotations

import copy
import math
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    import numpy as np
except ImportError:  # pragma: no cover - optional dependency
    np = None  # type: ignore[assignment]

from PySide6.QtCore import QObject, Signal

from ...workspace.undo_redo import UndoCommand, UndoRedoManager
from .data_models import (
    ArcData,
    BezierData,
    CircleData,
    ImageData,
    LineData,
    MarkersData,
    PointData,
    PolygonData,
    PrimitiveData,
    RectangleData,
    StyleData,
)

SNAPSHOT_SCHEMA_VERSION = 1


@dataclass
class LayerRecord:
    """Document-level layer metadata (no Visual references)."""

    id: str
    name: str
    zorder: int = 0
    visible: bool = True
    locked: bool = False
    readonly: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    def clone(self) -> "LayerRecord":
        return LayerRecord(
            id=self.id,
            name=self.name,
            zorder=self.zorder,
            visible=self.visible,
            locked=self.locked,
            readonly=self.readonly,
            metadata=copy.deepcopy(self.metadata),
        )


@dataclass
class RelationRecord:
    """Directed or typed relation between document entities (e.g. path->stations)."""

    id: str
    kind: str
    source_id: str
    target_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def clone(self) -> "RelationRecord":
        return RelationRecord(
            id=self.id,
            kind=self.kind,
            source_id=self.source_id,
            target_id=self.target_id,
            metadata=copy.deepcopy(self.metadata),
        )


@dataclass
class EntityRecord:
    """Document entity wrapping validated PrimitiveData plus revision/extensions."""

    id: str
    kind: str
    data: PrimitiveData
    layer_id: str
    geom_revision: int = 1
    style_revision: int = 1
    extensions: Dict[str, Any] = field(default_factory=dict)

    def clone(self) -> "EntityRecord":
        return EntityRecord(
            id=self.id,
            kind=self.kind,
            data=_clone_primitive_data(self.data),
            layer_id=self.layer_id,
            geom_revision=self.geom_revision,
            style_revision=self.style_revision,
            extensions=copy.deepcopy(self.extensions),
        )


@dataclass
class ChangeSet:
    """Incremental change summary emitted once per committed operation."""

    revision: int
    source: str = "user"
    label: str = ""
    added: List[str] = field(default_factory=list)
    updated: List[str] = field(default_factory=list)
    removed: List[str] = field(default_factory=list)
    affected_layers: List[str] = field(default_factory=list)
    affected_fields: Dict[str, List[str]] = field(default_factory=dict)
    removed_entities: Dict[str, EntityRecord] = field(default_factory=dict)
    added_relations: List[str] = field(default_factory=list)
    removed_relations: List[str] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not (
            self.added
            or self.updated
            or self.removed
            or self.added_relations
            or self.removed_relations
        )


@dataclass
class HandleRef:
    """Identifier for a temporary edit handle (never stored as a document entity)."""

    entity_id: str
    role: str
    index: int = 0
    world_pos: Tuple[float, float] = (0.0, 0.0)
    cursor: str = "cross"


@dataclass
class EditOperation:
    """Reversible document edit applied atomically once."""

    label: str
    apply_fn: Callable[["DrawingDocument"], ChangeSet]
    revert_fn: Callable[["DrawingDocument"], ChangeSet]
    op_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    merge_id: Optional[str] = None
    target_ids: Tuple[str, ...] = ()


def _clone_array(val: Any) -> Any:
    if np is not None and isinstance(val, np.ndarray):
        return np.array(val, dtype=np.float64, copy=True) if val.dtype.kind in "fiu" else val.copy()
    if isinstance(val, (list, tuple)):
        return copy.deepcopy(val)
    return val


def _clone_primitive_data(data: PrimitiveData) -> PrimitiveData:
    """Return a deep value-isolated clone of a PrimitiveData instance."""
    cloned = copy.deepcopy(data)
    if hasattr(data, "style") and data.style is not None:
        cloned.style = data.style.copy()
    for attr in ("points", "control_points", "vertices", "positions", "sizes"):
        if hasattr(cloned, attr) and getattr(cloned, attr) is not None:
            setattr(cloned, attr, _clone_array(getattr(data, attr)))
    if hasattr(cloned, "data") and getattr(cloned, "data") is not None:
        arr = getattr(data, "data")
        if np is not None and isinstance(arr, np.ndarray):
            cloned.data = arr.copy()
    return cloned


def clone_primitive_snapshot(data: PrimitiveData) -> PrimitiveData:
    """Public helper returning an isolated snapshot copy of PrimitiveData."""
    return _clone_primitive_data(data)


def _assert_finite_pair(val: Any, name: str) -> Tuple[float, float]:
    if not isinstance(val, (tuple, list)) or len(val) != 2:
        raise ValueError(f"{name} 必须是长度为 2 的坐标/尺寸")
    x, y = float(val[0]), float(val[1])
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValueError(f"{name} 包含非有限数值: {val!r}")
    return (x, y)


def _assert_finite_points(val: Any, name: str, min_rows: int = 1) -> Any:
    if np is None:
        return val
    arr = np.asarray(val, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 2 or arr.shape[0] < min_rows:
        raise ValueError(f"{name} 必须是形状 (N, 2) 且 N >= {min_rows} 的数组，实际: {arr.shape}")
    if not np.isfinite(arr).all():
        raise ValueError(f"{name} 包含 NaN 或 Inf")
    return arr.copy()


def validate_primitive_data(data: PrimitiveData) -> None:
    """Validate primitive geometry & style values before committing."""
    if not isinstance(data, PrimitiveData):
        raise TypeError(f"期望 PrimitiveData 实例，实际为 {type(data).__name__}")
    if isinstance(data, PointData):
        if not (math.isfinite(float(data.x)) and math.isfinite(float(data.y))):
            raise ValueError("PointData 坐标必须为有限数值")
        if not math.isfinite(float(data.radius)) or float(data.radius) < 0:
            raise ValueError("PointData radius 必须为非负有限数值")
    elif isinstance(data, RectangleData):
        _assert_finite_pair(data.pos, "pos")
        w, h = _assert_finite_pair(data.size, "size")
        if w <= 0 or h <= 0:
            raise ValueError(f"RectangleData 尺寸必须大于 0: {(w, h)}")
    elif isinstance(data, CircleData):
        _assert_finite_pair(data.center, "center")
        r = data.radius
        if isinstance(r, (int, float)):
            rf = float(r)
            if not math.isfinite(rf) or rf <= 0:
                raise ValueError(f"CircleData 半径必须大于 0: {r!r}")
            data.radius = (rf, rf)
        else:
            rx, ry = _assert_finite_pair(r, "radius")
            if rx <= 0 or ry <= 0:
                raise ValueError(f"CircleData 半径必须大于 0: {(rx, ry)}")
    elif isinstance(data, ArcData):
        _assert_finite_pair(data.center, "center")
        if not math.isfinite(float(data.radius)) or float(data.radius) <= 0:
            raise ValueError("ArcData radius 必须大于 0")
        if not (math.isfinite(float(data.start_angle)) and math.isfinite(float(data.end_angle))):
            raise ValueError("ArcData 角度必须为有限数值")
    elif isinstance(data, LineData):
        _assert_finite_points(data.points, "points", min_rows=2)
    elif isinstance(data, BezierData):
        _assert_finite_points(data.control_points, "control_points", min_rows=2)
    elif isinstance(data, PolygonData):
        _assert_finite_points(data.vertices, "vertices", min_rows=3)
    elif isinstance(data, MarkersData):
        _assert_finite_points(data.positions, "positions", min_rows=0)
    elif isinstance(data, ImageData):
        _assert_finite_pair(data.pos, "pos")
        if data.data is not None and np is not None:
            arr = np.asarray(data.data)
            if arr.ndim not in (2, 3):
                raise ValueError(f"ImageData.data 维度必须为 2 或 3，实际: {arr.ndim}")


class ViewCache:
    """Per-viewport visual cache that can be destroyed and rebuilt from a document."""

    def __init__(self, viewport_id: Optional[str] = None):
        self.viewport_id = viewport_id or uuid.uuid4().hex
        self._entries: Dict[str, Dict[str, Any]] = {}

    def put(self, entity_id: str, visual: Any, geom_rev: int, style_rev: int) -> None:
        self._entries[entity_id] = {
            "visual": visual,
            "geom_rev": geom_rev,
            "style_rev": style_rev,
        }

    def get(self, entity_id: str) -> Optional[Dict[str, Any]]:
        return self._entries.get(entity_id)

    def needs_update(self, entity: EntityRecord) -> bool:
        cached = self._entries.get(entity.id)
        if cached is None:
            return True
        return cached["geom_rev"] != entity.geom_revision or cached["style_rev"] != entity.style_revision

    def remove(self, entity_id: str) -> Any:
        entry = self._entries.pop(entity_id, None)
        return entry["visual"] if entry else None

    def clear(self) -> List[Any]:
        visuals = [e["visual"] for e in self._entries.values() if e.get("visual") is not None]
        self._entries.clear()
        return visuals

    def __len__(self) -> int:
        return len(self._entries)


class DrawingDocument(QObject):
    """Pure data 2D drawing document with isolated undo/redo history."""

    changeCommitted = Signal(object)  # ChangeSet

    def __init__(
        self,
        document_id: Optional[str] = None,
        unit: str = "m",
        frame_id: str = "world",
        max_undo: int = 200,
    ):
        super().__init__()
        self.document_id = document_id or uuid.uuid4().hex
        self.revision: int = 0
        self.unit: str = unit
        self.frame_id: str = frame_id
        self.layers: Dict[str, LayerRecord] = {}
        self._layer_order: List[str] = []
        self._layer_entity_order: Dict[str, List[str]] = {}
        self.entities: Dict[str, EntityRecord] = {}
        self.relations: Dict[str, RelationRecord] = {}
        self.metadata: Dict[str, Any] = {}
        self._undo_manager = UndoRedoManager(maxDepth=max_undo)
        self._undo_manager.setActiveDocument(self.document_id)

    # ---------- layer management ----------

    def ensure_layer(
        self,
        layer_id: str,
        name: str = "",
        zorder: int = 0,
        visible: bool = True,
        locked: bool = False,
        readonly: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> LayerRecord:
        if layer_id in self.layers:
            rec = self.layers[layer_id]
            return rec
        rec = LayerRecord(
            id=layer_id,
            name=name or layer_id,
            zorder=zorder,
            visible=visible,
            locked=locked,
            readonly=readonly,
            metadata=copy.deepcopy(metadata) if metadata else {},
        )
        self.layers[layer_id] = rec
        self._layer_order.append(layer_id)
        self._layer_entity_order[layer_id] = []
        self._sort_layers()
        return rec

    def _sort_layers(self) -> None:
        self._layer_order.sort(key=lambda lid: self.layers[lid].zorder if lid in self.layers else 0)

    def ordered_layers(self) -> List[LayerRecord]:
        return [self.layers[lid] for lid in self._layer_order if lid in self.layers]

    def ordered_entities_in_layer(self, layer_id: str) -> List[EntityRecord]:
        ids = self._layer_entity_order.get(layer_id, [])
        return [self.entities[eid] for eid in ids if eid in self.entities]

    def ordered_entities(self, include_hidden: bool = True) -> List[EntityRecord]:
        out: List[EntityRecord] = []
        for lid in self._layer_order:
            layer = self.layers.get(lid)
            if layer is None:
                continue
            if not include_hidden and not layer.visible:
                continue
            for eid in self._layer_entity_order.get(lid, []):
                ent = self.entities.get(eid)
                if ent is None:
                    continue
                if not include_hidden and not ent.data.visible:
                    continue
                out.append(ent)
        return out

    def entity_index_in_layer(self, entity_id: str) -> int:
        ent = self.entities.get(entity_id)
        if ent is None:
            return -1
        order = self._layer_entity_order.get(ent.layer_id, [])
        try:
            return order.index(entity_id)
        except ValueError:
            return -1

    # ---------- low-level mutation helpers (used inside EditOperation) ----------

    def _put_entity(self, entity: EntityRecord, index: Optional[int] = None) -> None:
        if entity.layer_id not in self.layers:
            self.ensure_layer(entity.layer_id)
        self.entities[entity.id] = entity
        order = self._layer_entity_order.setdefault(entity.layer_id, [])
        if entity.id in order:
            order.remove(entity.id)
        if index is None or index < 0 or index >= len(order):
            order.append(entity.id)
        else:
            order.insert(index, entity.id)

    def _pop_entity(self, entity_id: str) -> Tuple[Optional[EntityRecord], int]:
        ent = self.entities.pop(entity_id, None)
        if ent is None:
            return None, -1
        order = self._layer_entity_order.get(ent.layer_id, [])
        idx = -1
        if entity_id in order:
            idx = order.index(entity_id)
            order.pop(idx)
        return ent, idx

    # ---------- transaction commit & undo/redo ----------

    def commit(self, op: EditOperation, source: str = "user") -> ChangeSet:
        """Apply an EditOperation exactly once; push onto undo stack only if changed."""
        changeset = op.apply_fn(self)
        if changeset is None or changeset.is_empty():
            return ChangeSet(revision=self.revision, source=source, label=op.label)

        self.revision += 1
        changeset.revision = self.revision
        changeset.source = source
        changeset.label = op.label

        def _undo():
            cs = op.revert_fn(self)
            self.revision += 1
            cs.revision = self.revision
            cs.source = "undo"
            cs.label = f"撤销: {op.label}"
            self.changeCommitted.emit(cs)

        def _redo():
            cs = op.apply_fn(self)
            self.revision += 1
            cs.revision = self.revision
            cs.source = "redo"
            cs.label = f"重做: {op.label}"
            self.changeCommitted.emit(cs)

        # execute=False: already applied above!
        self._undo_manager.push(
            UndoCommand(label=op.label, undoFn=_undo, redoFn=_redo, mergeId=op.merge_id),
            documentId=self.document_id,
            execute=False,
        )
        self.changeCommitted.emit(changeset)
        return changeset

    def undo(self) -> bool:
        return bool(self._undo_manager.undo(self.document_id))

    def redo(self) -> bool:
        return bool(self._undo_manager.redo(self.document_id))

    def can_undo(self) -> bool:
        return self._undo_manager.canUndo(self.document_id)

    def can_redo(self) -> bool:
        return self._undo_manager.canRedo(self.document_id)

    def clear_history(self) -> None:
        self._undo_manager.clear(self.document_id)

    def history_counts(self) -> Tuple[int, int]:
        stack = self._undo_manager.stack(self.document_id)
        return (stack.undoCount(), stack.redoCount())

    def replace_from(self, other: "DrawingDocument") -> None:
        """Replace document state in place while preserving object identity and signal links."""
        old_doc_id = self.document_id
        self._undo_manager.clear(old_doc_id)
        self.document_id = other.document_id
        self.revision = other.revision
        self.unit = other.unit
        self.frame_id = other.frame_id
        self.layers = {lid: lyr.clone() for lid, lyr in other.layers.items()}
        self._layer_order = list(other._layer_order)
        self._layer_entity_order = {lid: list(ids) for lid, ids in other._layer_entity_order.items()}
        self.entities = {eid: ent.clone() for eid, ent in other.entities.items()}
        self.relations = {rid: rel.clone() for rid, rel in other.relations.items()}
        self.metadata = copy.deepcopy(other.metadata)
        if self.document_id != old_doc_id:
            self._undo_manager.removeDocument(old_doc_id)
        self._undo_manager.setActiveDocument(self.document_id)
        self._undo_manager.clear(self.document_id)

    # ---------- convenience operation builders ----------

    def make_add_operation(self, data: PrimitiveData, layer_id: str, label: str = "添加对象") -> EditOperation:
        validate_primitive_data(data)
        snapshot = _clone_primitive_data(data)
        snapshot.layer_id = layer_id
        eid = snapshot.id

        def _apply(doc: DrawingDocument) -> ChangeSet:
            ent = EntityRecord(id=eid, kind=snapshot.type_name, data=_clone_primitive_data(snapshot), layer_id=layer_id)
            doc._put_entity(ent)
            return ChangeSet(revision=doc.revision, added=[eid], affected_layers=[layer_id])

        def _revert(doc: DrawingDocument) -> ChangeSet:
            removed, _ = doc._pop_entity(eid)
            if removed is None:
                return ChangeSet(revision=doc.revision)
            return ChangeSet(
                revision=doc.revision,
                removed=[eid],
                affected_layers=[layer_id],
                removed_entities={eid: removed},
            )

        return EditOperation(label=label, apply_fn=_apply, revert_fn=_revert, target_ids=(eid,))

    def make_remove_operation(self, entity_ids: Sequence[str], label: str = "删除对象") -> EditOperation:
        ids = [eid for eid in dict.fromkeys(entity_ids) if eid in self.entities]
        saved: List[Tuple[EntityRecord, int]] = []
        for eid in ids:
            ent = self.entities[eid]
            idx = self.entity_index_in_layer(eid)
            saved.append((ent.clone(), idx))
        id_set = set(ids)
        saved_relations = [
            rel.clone()
            for rel in self.relations.values()
            if rel.source_id in id_set
            or rel.target_id in id_set
            or rel.metadata.get("pathId") in id_set
        ]

        def _apply(doc: DrawingDocument) -> ChangeSet:
            removed_ids: List[str] = []
            removed_map: Dict[str, EntityRecord] = {}
            layers: List[str] = []
            for ent_snap, _ in saved:
                popped, _ = doc._pop_entity(ent_snap.id)
                if popped is not None:
                    removed_ids.append(popped.id)
                    removed_map[popped.id] = popped
                    if popped.layer_id not in layers:
                        layers.append(popped.layer_id)
            rem_rels: List[str] = []
            for rel in saved_relations:
                if rel.id in doc.relations:
                    del doc.relations[rel.id]
                    rem_rels.append(rel.id)
            return ChangeSet(
                revision=doc.revision,
                removed=removed_ids,
                affected_layers=layers,
                removed_entities=removed_map,
                removed_relations=rem_rels,
            )

        def _revert(doc: DrawingDocument) -> ChangeSet:
            added_ids: List[str] = []
            layers: List[str] = []
            # Restore in ascending index order to preserve original layer order
            for ent_snap, idx in sorted(saved, key=lambda pair: pair[1]):
                doc._put_entity(ent_snap.clone(), index=idx if idx >= 0 else None)
                added_ids.append(ent_snap.id)
                if ent_snap.layer_id not in layers:
                    layers.append(ent_snap.layer_id)
            add_rels: List[str] = []
            for rel in saved_relations:
                doc.relations[rel.id] = rel.clone()
                add_rels.append(rel.id)
            return ChangeSet(
                revision=doc.revision,
                added=added_ids,
                affected_layers=layers,
                added_relations=add_rels,
            )

        return EditOperation(label=label, apply_fn=_apply, revert_fn=_revert, target_ids=tuple(ids))

    def make_update_operation(
        self,
        entity_id: str,
        new_data: PrimitiveData,
        changed_fields: Optional[Sequence[str]] = None,
        label: str = "更新对象",
        merge_id: Optional[str] = None,
    ) -> EditOperation:
        if entity_id not in self.entities:
            raise KeyError(f"对象不存在: {entity_id}")
        validate_primitive_data(new_data)
        before = self.entities[entity_id].clone()
        after_data = _clone_primitive_data(new_data)
        after_data.layer_id = before.layer_id
        fields = list(changed_fields or [])
        geom_changed = any(f not in ("style", "visible", "locked", "name", "userData") for f in fields) or not fields
        style_changed = ("style" in fields) or not fields

        def _apply(doc: DrawingDocument) -> ChangeSet:
            cur = doc.entities.get(entity_id)
            if cur is None:
                return ChangeSet(revision=doc.revision)
            cur.data = _clone_primitive_data(after_data)
            if geom_changed:
                cur.geom_revision += 1
            if style_changed:
                cur.style_revision += 1
            return ChangeSet(
                revision=doc.revision,
                updated=[entity_id],
                affected_layers=[cur.layer_id],
                affected_fields={entity_id: fields},
            )

        def _revert(doc: DrawingDocument) -> ChangeSet:
            cur = doc.entities.get(entity_id)
            if cur is None:
                return ChangeSet(revision=doc.revision)
            cur.data = _clone_primitive_data(before.data)
            cur.geom_revision = before.geom_revision
            cur.style_revision = before.style_revision
            return ChangeSet(
                revision=doc.revision,
                updated=[entity_id],
                affected_layers=[cur.layer_id],
                affected_fields={entity_id: fields},
            )

        return EditOperation(
            label=label,
            apply_fn=_apply,
            revert_fn=_revert,
            merge_id=merge_id,
            target_ids=(entity_id,),
        )

    def make_batch_update_operation(
        self,
        updates: Dict[str, Tuple[PrimitiveData, List[str]]],
        label: str = "批量更新",
        extra_relations_add: Optional[List[RelationRecord]] = None,
        extra_relations_remove: Optional[List[str]] = None,
    ) -> EditOperation:
        before_map: Dict[str, EntityRecord] = {}
        after_map: Dict[str, Tuple[PrimitiveData, List[str]]] = {}
        for eid, (new_data, fields) in updates.items():
            if eid not in self.entities:
                continue
            validate_primitive_data(new_data)
            before_map[eid] = self.entities[eid].clone()
            cp = _clone_primitive_data(new_data)
            cp.layer_id = before_map[eid].layer_id
            after_map[eid] = (cp, list(fields))

        def _apply(doc: DrawingDocument) -> ChangeSet:
            upd: List[str] = []
            layers: List[str] = []
            af: Dict[str, List[str]] = {}
            for eid, (ndata, fields) in after_map.items():
                cur = doc.entities.get(eid)
                if cur is None:
                    continue
                cur.data = _clone_primitive_data(ndata)
                cur.geom_revision += 1
                if "style" in fields or not fields:
                    cur.style_revision += 1
                upd.append(eid)
                af[eid] = fields
                if cur.layer_id not in layers:
                    layers.append(cur.layer_id)
            return ChangeSet(revision=doc.revision, updated=upd, affected_layers=layers, affected_fields=af)

        def _revert(doc: DrawingDocument) -> ChangeSet:
            upd: List[str] = []
            layers: List[str] = []
            af: Dict[str, List[str]] = {}
            for eid, prev in before_map.items():
                cur = doc.entities.get(eid)
                if cur is None:
                    continue
                cur.data = _clone_primitive_data(prev.data)
                cur.geom_revision = prev.geom_revision
                cur.style_revision = prev.style_revision
                upd.append(eid)
                af[eid] = after_map[eid][1]
                if cur.layer_id not in layers:
                    layers.append(cur.layer_id)
            return ChangeSet(revision=doc.revision, updated=upd, affected_layers=layers, affected_fields=af)

        return EditOperation(
            label=label,
            apply_fn=_apply,
            revert_fn=_revert,
            target_ids=tuple(after_map.keys()),
        )

    # ---------- versioned JSON-safe snapshot ----------

    def to_snapshot(self) -> Dict[str, Any]:
        """Serialize document into a JSON-safe versioned snapshot dict."""
        layers_out = []
        for lid in self._layer_order:
            layer = self.layers[lid]
            layers_out.append({
                "id": layer.id,
                "name": layer.name,
                "zorder": layer.zorder,
                "visible": bool(layer.visible),
                "locked": bool(layer.locked),
                "readonly": bool(layer.readonly),
                "metadata": copy.deepcopy(layer.metadata),
                "entityOrder": list(self._layer_entity_order.get(lid, [])),
            })

        entities_out = []
        for ent in self.ordered_entities(include_hidden=True):
            entities_out.append({
                "id": ent.id,
                "kind": ent.kind,
                "layerId": ent.layer_id,
                "data": _serialize_primitive(ent.data),
                "extensions": copy.deepcopy(ent.extensions),
            })

        relations_out = [
            {
                "id": rel.id,
                "kind": rel.kind,
                "sourceId": rel.source_id,
                "targetId": rel.target_id,
                "metadata": copy.deepcopy(rel.metadata),
            }
            for rel in self.relations.values()
        ]

        return {
            "schemaVersion": SNAPSHOT_SCHEMA_VERSION,
            "documentId": self.document_id,
            "revision": self.revision,
            "unit": self.unit,
            "frameId": self.frame_id,
            "metadata": copy.deepcopy(self.metadata),
            "layers": layers_out,
            "entities": entities_out,
            "relations": relations_out,
        }

    @classmethod
    def from_snapshot(cls, snapshot: Dict[str, Any]) -> "DrawingDocument":
        """Validate and construct a DrawingDocument from a versioned snapshot.

        Raises ValueError on schema mismatch, duplicate IDs, non-finite values,
        bad array shapes, or dangling references.
        """
        if not isinstance(snapshot, dict):
            raise ValueError("快照必须是 dict")
        ver = snapshot.get("schemaVersion")
        if ver != SNAPSHOT_SCHEMA_VERSION:
            raise ValueError(f"不支持的快照版本: {ver!r}（当前支持 {SNAPSHOT_SCHEMA_VERSION}）")

        doc = cls(
            document_id=str(snapshot.get("documentId") or uuid.uuid4().hex),
            unit=str(snapshot.get("unit") or "m"),
            frame_id=str(snapshot.get("frameId") or "world"),
        )
        doc.metadata = copy.deepcopy(snapshot.get("metadata") or {})

        seen_layers = set()
        for raw_layer in snapshot.get("layers", []):
            lid = str(raw_layer["id"])
            if lid in seen_layers:
                raise ValueError(f"重复的图层 ID: {lid}")
            seen_layers.add(lid)
            doc.ensure_layer(
                layer_id=lid,
                name=str(raw_layer.get("name", lid)),
                zorder=int(raw_layer.get("zorder", 0)),
                visible=bool(raw_layer.get("visible", True)),
                locked=bool(raw_layer.get("locked", False)),
                readonly=bool(raw_layer.get("readonly", False)),
                metadata=raw_layer.get("metadata") or {},
            )

        seen_entities = set()
        for raw_ent in snapshot.get("entities", []):
            eid = str(raw_ent["id"])
            if eid in seen_entities:
                raise ValueError(f"重复的对象 ID: {eid}")
            seen_entities.add(eid)
            lid = str(raw_ent["layerId"])
            if lid not in doc.layers:
                raise ValueError(f"对象 {eid} 引用了不存在的图层: {lid}")
            data = _deserialize_primitive(raw_ent["data"], eid, lid)
            validate_primitive_data(data)
            ent = EntityRecord(
                id=eid,
                kind=str(raw_ent.get("kind") or data.type_name),
                data=data,
                layer_id=lid,
                extensions=copy.deepcopy(raw_ent.get("extensions") or {}),
            )
            doc._put_entity(ent)

        # Reapply explicit per-layer entityOrder if provided
        for raw_layer in snapshot.get("layers", []):
            lid = str(raw_layer["id"])
            req_order = raw_layer.get("entityOrder")
            if isinstance(req_order, list):
                existing = set(doc._layer_entity_order.get(lid, []))
                ordered = [eid for eid in req_order if eid in existing]
                leftovers = [eid for eid in doc._layer_entity_order.get(lid, []) if eid not in ordered]
                doc._layer_entity_order[lid] = ordered + leftovers

        seen_rels = set()
        for raw_rel in snapshot.get("relations", []):
            rid = str(raw_rel["id"])
            if rid in seen_rels:
                raise ValueError(f"重复的关系 ID: {rid}")
            seen_rels.add(rid)
            src = str(raw_rel["sourceId"])
            tgt = raw_rel.get("targetId")
            if src not in doc.entities:
                raise ValueError(f"关系 {rid} 的 sourceId 不存在: {src}")
            if tgt is not None and str(tgt) not in doc.entities:
                raise ValueError(f"关系 {rid} 的 targetId 不存在: {tgt}")
            doc.relations[rid] = RelationRecord(
                id=rid,
                kind=str(raw_rel["kind"]),
                source_id=src,
                target_id=str(tgt) if tgt is not None else None,
                metadata=copy.deepcopy(raw_rel.get("metadata") or {}),
            )

        doc.revision = int(snapshot.get("revision", 0))
        return doc


def _serialize_style(style: StyleData) -> Dict[str, Any]:
    return {
        "lineWidth": float(style.lineWidth),
        "lineColor": [float(c) for c in style.lineColor],
        "filled": bool(style.filled),
        "fillColor": [float(c) for c in style.fillColor],
        "showBorder": bool(style.showBorder),
        "borderColor": [float(c) for c in style.borderColor],
        "borderWidth": float(style.borderWidth),
        "pointSize": float(style.pointSize),
    }


def _deserialize_style(raw: Dict[str, Any]) -> StyleData:
    def _rgba(v, default):
        if v is None:
            return default
        if not isinstance(v, (list, tuple)) or len(v) != 4:
            raise ValueError(f"样式颜色必须是 RGBA 四元数组: {v!r}")
        out = tuple(float(c) for c in v)
        if not all(math.isfinite(c) and 0.0 <= c <= 1.0 for c in out):
            raise ValueError(f"样式颜色分量必须在 [0, 1]: {out!r}")
        return out

    return StyleData(
        lineWidth=float(raw.get("lineWidth", 1.0)),
        lineColor=_rgba(raw.get("lineColor"), (1.0, 1.0, 1.0, 1.0)),
        filled=bool(raw.get("filled", True)),
        fillColor=_rgba(raw.get("fillColor"), (0.5, 0.5, 0.5, 0.8)),
        showBorder=bool(raw.get("showBorder", True)),
        borderColor=_rgba(raw.get("borderColor"), (1.0, 1.0, 1.0, 1.0)),
        borderWidth=float(raw.get("borderWidth", 1.0)),
        pointSize=float(raw.get("pointSize", 6.0)),
    )


def _serialize_primitive(data: PrimitiveData) -> Dict[str, Any]:
    base: Dict[str, Any] = {
        "type": data.type_name,
        "name": data.name,
        "visible": bool(data.visible),
        "locked": bool(data.locked),
        "withHandles": bool(data.with_handles),
        "style": _serialize_style(data.style),
        "userData": copy.deepcopy(data.userData or {}),
    }
    if isinstance(data, PointData):
        base.update({"x": float(data.x), "y": float(data.y), "radius": float(data.radius)})
    elif isinstance(data, RectangleData):
        base.update({"pos": [float(data.pos[0]), float(data.pos[1])], "size": [float(data.size[0]), float(data.size[1])]})
    elif isinstance(data, CircleData):
        r = data.radius if isinstance(data.radius, tuple) else (data.radius, data.radius)
        base.update({"center": [float(data.center[0]), float(data.center[1])], "radius": [float(r[0]), float(r[1])]})
    elif isinstance(data, ArcData):
        base.update({
            "center": [float(data.center[0]), float(data.center[1])],
            "radius": float(data.radius),
            "startAngle": float(data.start_angle),
            "endAngle": float(data.end_angle),
        })
    elif isinstance(data, LineData):
        base["points"] = [[float(p[0]), float(p[1])] for p in data.points]
    elif isinstance(data, BezierData):
        base["controlPoints"] = [[float(p[0]), float(p[1])] for p in data.control_points]
        base["degree"] = int(data.degree)
    elif isinstance(data, PolygonData):
        base["vertices"] = [[float(p[0]), float(p[1])] for p in data.vertices]
    elif isinstance(data, MarkersData):
        base["positions"] = [[float(p[0]), float(p[1])] for p in data.positions]
        base["sizes"] = [float(s) for s in (data.sizes if not np.isscalar(data.sizes) else [data.sizes])]
        base["symbol"] = str(data.symbol)
    elif isinstance(data, ImageData):
        base["pos"] = [float(data.pos[0]), float(data.pos[1])]
        base["interpolation"] = str(data.interpolation)
        base["imagePath"] = data.image_path
    return base


def _deserialize_primitive(raw: Dict[str, Any], entity_id: str, layer_id: str) -> PrimitiveData:
    t = str(raw.get("type", ""))
    style = _deserialize_style(raw.get("style") or {})
    common = dict(
        id=entity_id,
        name=str(raw.get("name", "")),
        layer_id=layer_id,
        style=style,
        visible=bool(raw.get("visible", True)),
        locked=bool(raw.get("locked", False)),
        with_handles=bool(raw.get("withHandles", False)),
        userData=copy.deepcopy(raw.get("userData") or {}),
    )
    arr_fn = (lambda v: np.asarray(v, dtype=np.float64)) if np is not None else (lambda v: v)
    if t == "point":
        return PointData(x=float(raw["x"]), y=float(raw["y"]), radius=float(raw.get("radius", 3.0)), **common)
    if t == "rectangle":
        return RectangleData(pos=(float(raw["pos"][0]), float(raw["pos"][1])), size=(float(raw["size"][0]), float(raw["size"][1])), **common)
    if t == "circle":
        r = raw["radius"]
        rad = (float(r[0]), float(r[1])) if isinstance(r, (list, tuple)) else (float(r), float(r))
        return CircleData(center=(float(raw["center"][0]), float(raw["center"][1])), radius=rad, **common)
    if t == "arc":
        return ArcData(
            center=(float(raw["center"][0]), float(raw["center"][1])),
            radius=float(raw["radius"]),
            start_angle=float(raw["startAngle"]),
            end_angle=float(raw["endAngle"]),
            **common,
        )
    if t == "line":
        return LineData(points=arr_fn(raw["points"]), **common)
    if t == "bezier":
        return BezierData(control_points=arr_fn(raw["controlPoints"]), degree=int(raw.get("degree", 2)), **common)
    if t == "polygon":
        return PolygonData(vertices=arr_fn(raw["vertices"]), **common)
    if t == "markers":
        return MarkersData(
            positions=arr_fn(raw["positions"]),
            sizes=arr_fn(raw.get("sizes", [5.0])),
            symbol=str(raw.get("symbol", "o")),
            **common,
        )
    if t == "image":
        return ImageData(
            data=None,
            pos=(float(raw.get("pos", [0, 0])[0]), float(raw.get("pos", [0, 0])[1])),
            interpolation=str(raw.get("interpolation", "nearest")),
            image_path=raw.get("imagePath"),
            **common,
        )
    raise ValueError(f"未知的图元类型: {t!r}")


class EditorSession(QObject):
    """Per-viewport editor state (selection, gesture, tool, viewport, defaults)."""

    selectionChanged = Signal(list)  # ordered unique IDs
    toolChanged = Signal(str)
    gestureChanged = Signal(str)

    def __init__(self, initial_tool: str = "select"):
        super().__init__()
        self._tool: str = initial_tool
        self._gesture_state: str = "idle"
        self._gesture_id: int = 0
        self._selected_ids: List[str] = []
        self._primary_id: Optional[str] = None
        self.hover_id: Optional[str] = None
        self.active_handles: List[HandleRef] = []
        self.viewport: Dict[str, Any] = {}
        self.tool_defaults: Dict[str, StyleData] = {}
        self.continuous_draw: bool = False

    @property
    def tool(self) -> str:
        return self._tool

    @tool.setter
    def tool(self, name: str) -> None:
        if name != self._tool:
            self._tool = name
            self.toolChanged.emit(name)

    @property
    def gesture_state(self) -> str:
        return self._gesture_state

    def begin_gesture(self, state: str) -> int:
        self._gesture_id += 1
        self._gesture_state = state
        self.gestureChanged.emit(state)
        return self._gesture_id

    def end_gesture(self, gesture_id: Optional[int] = None) -> bool:
        if gesture_id is not None and gesture_id != self._gesture_id:
            return False
        if self._gesture_state != "idle":
            self._gesture_state = "idle"
            self.gestureChanged.emit("idle")
        return True

    @property
    def gesture_id(self) -> int:
        return self._gesture_id

    @property
    def selected_ids(self) -> List[str]:
        return list(self._selected_ids)

    @property
    def primary_id(self) -> Optional[str]:
        return self._primary_id

    def set_selection(self, ids: Iterable[str], primary_id: Optional[str] = None) -> bool:
        """Single authoritative selection setter. Emits once iff selection changed."""
        ordered = list(dict.fromkeys(ids))
        changed = ordered != self._selected_ids
        if primary_id is not None and primary_id in ordered:
            new_primary = primary_id
        else:
            new_primary = ordered[-1] if ordered else None
        primary_changed = new_primary != self._primary_id
        self._selected_ids = ordered
        self._primary_id = new_primary
        if changed:
            self.selectionChanged.emit(list(ordered))
        return changed or primary_changed

    def trim_selection(self, document: DrawingDocument) -> bool:
        """Drop deleted, hidden, or locked-layer entities from selection."""
        kept: List[str] = []
        for eid in self._selected_ids:
            ent = document.entities.get(eid)
            if ent is None or not ent.data.visible or ent.data.locked:
                continue
            layer = document.layers.get(ent.layer_id)
            if layer is None or not layer.visible or layer.locked:
                continue
            kept.append(eid)
        return self.set_selection(kept, self._primary_id)
