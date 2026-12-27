# coding:utf-8
"""AGV map extension providers and basemap calibration for DrawingView (Phase G, §7.1–§7.3).

All calibration math is completely independent of camera ``scale_factor``.
Unknown extension fields and references are preserved round-trip so disabling
the map extension never corrupts document data.
"""
from __future__ import annotations

import copy
import math
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

from .data_models import LineData, PointData, PolygonData, RectangleData, StyleData
from .document import (
    ChangeSet,
    DrawingDocument,
    EditOperation,
    EntityRecord,
    RelationRecord,
    clone_primitive_snapshot,
)
from .extensions import (
    ConstraintProvider,
    ConstraintResult,
    DocumentAdapter,
    RelationProvider,
    SnapCandidate,
    SnapProvider,
    ValidationIssue,
)


@dataclass
class BasemapCalibration:
    """Basemap <-> world 2D registration metadata (§7.1).

    When ``origin_is_pixel_center=False`` (outer bottom-left boundary origin O):
        world = O + R(theta) * ((u + 0.5) * r, (H - v - 0.5) * r)
    When ``origin_is_pixel_center=True`` (origin already at bottom-left pixel center):
        world = O + R(theta) * (u * r, (H - v - 1) * r)
    """

    width: int
    height: int
    resolution: Optional[float] = None          # meters per pixel
    origin: Optional[Tuple[float, float]] = None
    rotation_deg: float = 0.0
    origin_is_pixel_center: bool = False
    unit: Optional[str] = "m"
    frame_id: Optional[str] = "map"
    image_path: Optional[str] = None

    def is_georeferenced(self) -> bool:
        return (
            self.width > 0
            and self.height > 0
            and self.resolution is not None
            and math.isfinite(float(self.resolution))
            and float(self.resolution) > 0
            and self.origin is not None
            and len(self.origin) == 2
            and all(math.isfinite(float(c)) for c in self.origin)
            and bool(self.unit)
            and bool(self.frame_id)
        )

    def _require_valid(self) -> Tuple[float, float, float, float, float]:
        if not self.is_georeferenced():
            raise ValueError("底图配准元数据不明确（缺少分辨率、原点、单位或坐标系），已阻止绝对坐标导出")
        r = float(self.resolution)  # type: ignore[arg-type]
        ox, oy = float(self.origin[0]), float(self.origin[1])  # type: ignore[index]
        rad = math.radians(float(self.rotation_deg))
        return (r, ox, oy, math.cos(rad), math.sin(rad))

    def pixel_to_world(self, u: float, v: float) -> Tuple[float, float]:
        r, ox, oy, c, s = self._require_valid()
        if self.origin_is_pixel_center:
            lx = float(u) * r
            ly = (float(self.height) - float(v) - 1.0) * r
        else:
            lx = (float(u) + 0.5) * r
            ly = (float(self.height) - float(v) - 0.5) * r
        return (ox + c * lx - s * ly, oy + s * lx + c * ly)

    def world_to_pixel(self, wx: float, wy: float) -> Tuple[float, float]:
        r, ox, oy, c, s = self._require_valid()
        dx = float(wx) - ox
        dy = float(wy) - oy
        lx = c * dx + s * dy
        ly = -s * dx + c * dy
        if self.origin_is_pixel_center:
            u = lx / r
            v = float(self.height) - 1.0 - ly / r
        else:
            u = lx / r - 0.5
            v = float(self.height) - 0.5 - ly / r
        return (u, v)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "width": int(self.width),
            "height": int(self.height),
            "resolution": self.resolution,
            "origin": list(self.origin) if self.origin is not None else None,
            "rotationDeg": float(self.rotation_deg),
            "originIsPixelCenter": bool(self.origin_is_pixel_center),
            "unit": self.unit,
            "frameId": self.frame_id,
            "imagePath": self.image_path,
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "BasemapCalibration":
        orig = raw.get("origin")
        return cls(
            width=int(raw["width"]),
            height=int(raw["height"]),
            resolution=float(raw["resolution"]) if raw.get("resolution") is not None else None,
            origin=(float(orig[0]), float(orig[1])) if orig is not None else None,
            rotation_deg=float(raw.get("rotationDeg", 0.0)),
            origin_is_pixel_center=bool(raw.get("originIsPixelCenter", False)),
            unit=raw.get("unit"),
            frame_id=raw.get("frameId"),
            image_path=raw.get("imagePath"),
        )


def plan_basemap_replacement(
    old_cal: BasemapCalibration,
    new_cal: BasemapCalibration,
    check_pixels: Sequence[Tuple[float, float]] = ((0.0, 0.0), (10.0, 10.0)),
) -> Dict[str, Any]:
    """Compare old and new basemap metadata with >=2 verifiable anchor points.

    Does NOT mutate any document entity. The host/user must explicitly choose
    ``"keep_world"`` or ``"migrate_by_registration"`` before applying.
    """
    anchors = []
    for u, v in list(check_pixels):
        anchors.append({
            "pixel": (float(u), float(v)),
            "old_world": old_cal.pixel_to_world(u, v) if old_cal.is_georeferenced() else None,
            "new_world": new_cal.pixel_to_world(u, v) if new_cal.is_georeferenced() else None,
        })
    return {
        "old": old_cal.to_dict(),
        "new": new_cal.to_dict(),
        "anchors": anchors,
        "choices": ("keep_world", "migrate_by_registration"),
        "confirmed": False,
    }


def add_station(
    doc: DrawingDocument,
    station_id: str,
    name: str,
    x: float,
    y: float,
    yaw_deg: float = 0.0,
    layer_id: str = "stations",
    extra: Optional[Dict[str, Any]] = None,
) -> str:
    doc.ensure_layer(layer_id, name="站点", zorder=3)
    pd = PointData(
        id=station_id,
        name=name,
        x=float(x),
        y=float(y),
        radius=0.35,
        style=StyleData(
            fillColor=(1.0, 1.0, 1.0, 1.0),
            borderColor=(0.03, 0.55, 0.51, 1.0),
            borderWidth=3.0,
            showBorder=True,
            pointSize=16.0,
        ),
    )
    ext = {"map": {"role": "station", "yawDeg": float(yaw_deg), **(extra or {})}}

    def _apply(d: DrawingDocument) -> ChangeSet:
        ent = EntityRecord(id=station_id, kind="station", data=clone_primitive_snapshot(pd), layer_id=layer_id, extensions=copy.deepcopy(ext))
        d._put_entity(ent)
        return ChangeSet(revision=d.revision, added=[station_id], affected_layers=[layer_id])

    def _revert(d: DrawingDocument) -> ChangeSet:
        removed, _ = d._pop_entity(station_id)
        return ChangeSet(revision=d.revision, removed=[station_id] if removed else [], affected_layers=[layer_id])

    doc.commit(EditOperation(label=f"添加站点 {name}", apply_fn=_apply, revert_fn=_revert, target_ids=(station_id,)))
    return station_id


PATH_DIRECTION_FORWARD = "forward"
PATH_DIRECTION_REVERSE = "reverse"
PATH_DIRECTION_BIDIRECTIONAL = "bidirectional"
PATH_DIRECTIONS = (
    PATH_DIRECTION_FORWARD,
    PATH_DIRECTION_REVERSE,
    PATH_DIRECTION_BIDIRECTIONAL,
)
PATH_DIRECTION_LABELS: Dict[str, str] = {
    PATH_DIRECTION_FORWARD: "正向",
    PATH_DIRECTION_REVERSE: "反向",
    PATH_DIRECTION_BIDIRECTIONAL: "双向",
}


def validate_path_direction(direction: str) -> str:
    """Validate and return a canonical path direction ('forward' | 'reverse' | 'bidirectional')."""
    if not isinstance(direction, str) or direction not in PATH_DIRECTIONS:
        raise ValueError(
            f"不支持的路径方向: {direction!r}（仅支持 {', '.join(PATH_DIRECTIONS)}）"
        )
    return direction


def next_station_name(doc: DrawingDocument, prefix: str = "S", extra_used: Optional[Sequence[str]] = None) -> str:
    """Return the smallest collision-free readable station name (e.g. S1, S2, ...)."""
    existing = {ent.data.name for ent in doc.entities.values() if getattr(ent.data, "name", None)}
    if extra_used:
        existing.update(extra_used)
    idx = 1
    while f"{prefix}{idx}" in existing:
        idx += 1
    return f"{prefix}{idx}"


def add_path_with_auto_stations(
    doc: DrawingDocument,
    start_station_id: Optional[str] = None,
    start_pos: Optional[Tuple[float, float]] = None,
    end_station_id: Optional[str] = None,
    end_pos: Optional[Tuple[float, float]] = None,
    path_id: Optional[str] = None,
    station_layer_id: str = "stations",
    path_layer_id: str = "paths",
    direction: str = "forward",
    persistent_fixed_length_m: Optional[float] = None,
) -> Dict[str, Any]:
    """Create a path and any missing endpoint station(s) in ONE atomic undoable operation.

    Pre-existing stations are preserved on undo; only stations auto-created by this
    operation are removed together with the path and its relation.
    """
    direction = validate_path_direction(direction)
    auto_stations: List[Tuple[str, EntityRecord]] = []
    used_names: List[str] = []

    if start_station_id is not None:
        if start_station_id not in doc.entities:
            raise ValueError("起点站不存在")
        sa_data = doc.entities[start_station_id].data
        a_xy = (float(sa_data.x), float(sa_data.y))
        a_name = sa_data.name
        sid = start_station_id
    else:
        if start_pos is None or len(start_pos) != 2 or not all(math.isfinite(float(c)) for c in start_pos):
            raise ValueError("自动创建起点站需要有效坐标")
        sid = f"st_{uuid.uuid4().hex[:6]}"
        while sid in doc.entities:
            sid = f"st_{uuid.uuid4().hex[:6]}"
        a_name = next_station_name(doc, extra_used=used_names)
        used_names.append(a_name)
        a_xy = (float(start_pos[0]), float(start_pos[1]))
        pd_a = PointData(
            id=sid,
            name=a_name,
            x=a_xy[0],
            y=a_xy[1],
            radius=0.35,
            style=StyleData(
                fillColor=(1.0, 1.0, 1.0, 1.0),
                borderColor=(0.03, 0.55, 0.51, 1.0),
                borderWidth=3.0,
                showBorder=True,
                pointSize=16.0,
            ),
        )
        auto_stations.append((
            sid,
            EntityRecord(id=sid, kind="station", data=clone_primitive_snapshot(pd_a), layer_id=station_layer_id, extensions={"map": {"role": "station", "yawDeg": 0.0, "autoCreated": True}}),
        ))

    if end_station_id is not None:
        if end_station_id not in doc.entities:
            raise ValueError("终点站不存在")
        sb_data = doc.entities[end_station_id].data
        b_xy = (float(sb_data.x), float(sb_data.y))
        b_name = sb_data.name
        eid = end_station_id
    else:
        if end_pos is None or len(end_pos) != 2 or not all(math.isfinite(float(c)) for c in end_pos):
            raise ValueError("自动创建终点站需要有效坐标")
        eid = f"st_{uuid.uuid4().hex[:6]}"
        while eid in doc.entities or eid == sid:
            eid = f"st_{uuid.uuid4().hex[:6]}"
        b_name = next_station_name(doc, extra_used=used_names)
        used_names.append(b_name)
        b_xy = (float(end_pos[0]), float(end_pos[1]))
        pd_b = PointData(
            id=eid,
            name=b_name,
            x=b_xy[0],
            y=b_xy[1],
            radius=0.35,
            style=StyleData(
                fillColor=(1.0, 1.0, 1.0, 1.0),
                borderColor=(0.03, 0.55, 0.51, 1.0),
                borderWidth=3.0,
                showBorder=True,
                pointSize=16.0,
            ),
        )
        auto_stations.append((
            eid,
            EntityRecord(id=eid, kind="station", data=clone_primitive_snapshot(pd_b), layer_id=station_layer_id, extensions={"map": {"role": "station", "yawDeg": 0.0, "autoCreated": True}}),
        ))

    if sid == eid:
        raise ValueError("路径起点和终点不能相同")
    length_m = math.hypot(b_xy[0] - a_xy[0], b_xy[1] - a_xy[1])
    if length_m < 1e-4:
        raise ValueError("起点和终点位置重合，无法创建路径")

    if start_station_id is not None and end_station_id is not None:
        pair = {sid, eid}
        for rel in doc.relations.values():
            if rel.kind == "path_endpoints" and {rel.source_id, rel.target_id} == pair:
                raise ValueError(f"重复路径: {sid} 与 {eid} 之间已存在路径，请直接修改其方向")

    if auto_stations:
        doc.ensure_layer(station_layer_id, name="站点", zorder=3)
    doc.ensure_layer(path_layer_id, name="路径", zorder=2)

    pid = path_id or f"path_{uuid.uuid4().hex[:6]}"
    while pid in doc.entities:
        pid = f"path_{uuid.uuid4().hex[:6]}"
    pts = np.array([[a_xy[0], a_xy[1]], [b_xy[0], b_xy[1]]], dtype=np.float64) if np is not None else [[a_xy[0], a_xy[1]], [b_xy[0], b_xy[1]]]
    ld = LineData(id=pid, name=f"{a_name} → {b_name}", points=pts, style=StyleData(lineColor=(0.05, 0.58, 0.53, 1.0), lineWidth=3.0))
    rel = RelationRecord(
        id=f"rel:{pid}",
        kind="path_endpoints",
        source_id=sid,
        target_id=eid,
        metadata={
            "pathId": pid,
            "direction": direction,
            "lengthM": length_m,
            "persistentFixedLengthM": persistent_fixed_length_m,
        },
    )
    ext = {"map": {"role": "path", "startId": sid, "endId": eid, "direction": direction, "lengthM": length_m}}
    auto_ids = [aid for aid, _ in auto_stations]
    affected = list(dict.fromkeys(([station_layer_id] if auto_stations else []) + [path_layer_id]))

    def _apply(d: DrawingDocument) -> ChangeSet:
        added_ids: List[str] = []
        for aid, aent in auto_stations:
            d._put_entity(aent.clone())
            added_ids.append(aid)
        ent = EntityRecord(id=pid, kind="path", data=clone_primitive_snapshot(ld), layer_id=path_layer_id, extensions=copy.deepcopy(ext))
        d._put_entity(ent)
        d.relations[rel.id] = rel.clone()
        added_ids.append(pid)
        return ChangeSet(revision=d.revision, added=added_ids, affected_layers=list(affected), added_relations=[rel.id])

    def _revert(d: DrawingDocument) -> ChangeSet:
        removed_ids: List[str] = []
        removed_p, _ = d._pop_entity(pid)
        if removed_p:
            removed_ids.append(pid)
        d.relations.pop(rel.id, None)
        for aid, _aent in reversed(auto_stations):
            rm_a, _ = d._pop_entity(aid)
            if rm_a:
                removed_ids.append(aid)
        return ChangeSet(revision=d.revision, removed=removed_ids, affected_layers=list(affected), removed_relations=[rel.id])

    label = f"创建路径 {a_name}→{b_name}" + (f"（含 {len(auto_ids)} 个自动站点）" if auto_ids else "")
    doc.commit(EditOperation(label=label, apply_fn=_apply, revert_fn=_revert, target_ids=tuple(auto_ids + [pid])))
    return {
        "path_id": pid,
        "start_station_id": sid,
        "end_station_id": eid,
        "auto_created_station_ids": auto_ids,
    }


def add_path(
    doc: DrawingDocument,
    start_station_id: str,
    end_station_id: str,
    path_id: Optional[str] = None,
    layer_id: str = "paths",
    direction: str = "forward",
    persistent_fixed_length_m: Optional[float] = None,
) -> str:
    direction = validate_path_direction(direction)
    if start_station_id not in doc.entities or end_station_id not in doc.entities:
        raise ValueError("起点或终点站不存在")
    if start_station_id == end_station_id:
        raise ValueError("路径起点和终点不能相同")
    # Prevent duplicate undirected path between the same station pair (use direction instead)
    pair = {start_station_id, end_station_id}
    for rel in doc.relations.values():
        if rel.kind == "path_endpoints" and {rel.source_id, rel.target_id} == pair:
            raise ValueError(f"重复路径: {start_station_id} 与 {end_station_id} 之间已存在路径，请直接修改其方向")

    doc.ensure_layer(layer_id, name="路径", zorder=2)
    a = doc.entities[start_station_id].data
    b = doc.entities[end_station_id].data
    pid = path_id or f"path_{uuid.uuid4().hex[:6]}"
    length_m = math.hypot(b.x - a.x, b.y - a.y)
    pts = np.array([[a.x, a.y], [b.x, b.y]], dtype=np.float64) if np is not None else [[a.x, a.y], [b.x, b.y]]
    ld = LineData(id=pid, name=f"{a.name} → {b.name}", points=pts, style=StyleData(lineColor=(0.05, 0.58, 0.53, 1.0), lineWidth=3.0))
    rel = RelationRecord(
        id=f"rel:{pid}",
        kind="path_endpoints",
        source_id=start_station_id,
        target_id=end_station_id,
        metadata={
            "pathId": pid,
            "direction": direction,
            "lengthM": length_m,
            "persistentFixedLengthM": persistent_fixed_length_m,
        },
    )
    ext = {"map": {"role": "path", "startId": start_station_id, "endId": end_station_id, "direction": direction, "lengthM": length_m}}

    def _apply(d: DrawingDocument) -> ChangeSet:
        ent = EntityRecord(id=pid, kind="path", data=clone_primitive_snapshot(ld), layer_id=layer_id, extensions=copy.deepcopy(ext))
        d._put_entity(ent)
        d.relations[rel.id] = rel.clone()
        return ChangeSet(revision=d.revision, added=[pid], affected_layers=[layer_id], added_relations=[rel.id])

    def _revert(d: DrawingDocument) -> ChangeSet:
        removed, _ = d._pop_entity(pid)
        d.relations.pop(rel.id, None)
        return ChangeSet(revision=d.revision, removed=[pid] if removed else [], affected_layers=[layer_id], removed_relations=[rel.id])

    doc.commit(EditOperation(label=f"创建路径 {a.name}→{b.name}", apply_fn=_apply, revert_fn=_revert, target_ids=(pid,)))
    return pid


def find_path_relation_for_entity(doc: DrawingDocument, path_id: str) -> Optional[RelationRecord]:
    """Return the ``path_endpoints`` relation bound to ``path_id``, if any."""
    if doc is None:
        return None
    rel = doc.relations.get(f"rel:{path_id}")
    if rel is not None and rel.kind == "path_endpoints":
        return rel
    for candidate in doc.relations.values():
        if candidate.kind == "path_endpoints" and candidate.metadata.get("pathId") == path_id:
            return candidate
    return None


def get_path_direction(doc: DrawingDocument, path_id: str) -> Optional[str]:
    """Return the current path direction, or None if ``path_id`` is not a path."""
    if doc is None:
        return None
    ent = doc.entities.get(path_id)
    rel = find_path_relation_for_entity(doc, path_id)
    if ent is None or (ent.kind != "path" and rel is None):
        return None
    if rel is not None and rel.metadata.get("direction") in PATH_DIRECTIONS:
        return str(rel.metadata["direction"])
    ext_dir = ent.extensions.get("map", {}).get("direction")
    if ext_dir in PATH_DIRECTIONS:
        return str(ext_dir)
    return PATH_DIRECTION_FORWARD


def set_path_direction(
    doc: DrawingDocument,
    path_id: str,
    direction: str,
    layer_locked_fn=None,
) -> bool:
    """Update a path's direction atomically in ONE undoable step.

    Updates both ``relation.metadata['direction']`` and
    ``entity.extensions['map']['direction']``. Returns ``False`` (without
    pushing history) if the direction is unchanged or the path/layer is locked.
    Raises ``ValueError`` for invalid directions or missing/non-path entities.
    """
    direction = validate_path_direction(direction)
    ent = doc.entities.get(path_id)
    rel = find_path_relation_for_entity(doc, path_id)
    if ent is None or (ent.kind != "path" and rel is None):
        raise ValueError(f"路径不存在: {path_id}")
    if _is_entity_or_layer_locked(doc, ent, layer_locked_fn=layer_locked_fn):
        return False

    old_rel_dir = rel.metadata.get("direction") if rel is not None else None
    old_ext_dir = ent.extensions.get("map", {}).get("direction")
    if (rel is None or old_rel_dir == direction) and old_ext_dir == direction:
        return False

    rel_id = rel.id if rel is not None else None
    layer_id = ent.layer_id
    dir_lbl = PATH_DIRECTION_LABELS.get(direction, direction)

    def _apply(d: DrawingDocument) -> ChangeSet:
        pe = d.entities.get(path_id)
        if pe is not None:
            pe.extensions.setdefault("map", {})["direction"] = direction
            pe.style_revision += 1
        if rel_id is not None and rel_id in d.relations:
            d.relations[rel_id].metadata["direction"] = direction
        return ChangeSet(
            revision=d.revision,
            updated=[path_id],
            affected_layers=[layer_id],
            affected_fields={path_id: ["direction"]},
        )

    def _revert(d: DrawingDocument) -> ChangeSet:
        pe = d.entities.get(path_id)
        if pe is not None:
            map_ext = pe.extensions.setdefault("map", {})
            if old_ext_dir is None:
                map_ext.pop("direction", None)
            else:
                map_ext["direction"] = old_ext_dir
            pe.style_revision += 1
        if rel_id is not None and rel_id in d.relations:
            if old_rel_dir is None:
                d.relations[rel_id].metadata.pop("direction", None)
            else:
                d.relations[rel_id].metadata["direction"] = old_rel_dir
        return ChangeSet(
            revision=d.revision,
            updated=[path_id],
            affected_layers=[layer_id],
            affected_fields={path_id: ["direction"]},
        )

    doc.commit(
        EditOperation(
            label=f"修改路径方向为{dir_lbl}",
            apply_fn=_apply,
            revert_fn=_revert,
            target_ids=(path_id,),
        ),
        source="map",
    )
    return True


def find_linked_path_relations(doc: DrawingDocument, station_ids: Sequence[str]) -> List[RelationRecord]:
    """Return unique ``path_endpoints`` relations touching any station in ``station_ids``."""
    id_set = set(station_ids)
    out: List[RelationRecord] = []
    seen = set()
    for rel in doc.relations.values():
        if rel.kind != "path_endpoints" or rel.id in seen:
            continue
        if rel.source_id in id_set or rel.target_id in id_set:
            seen.add(rel.id)
            out.append(rel)
    return out


def _is_entity_or_layer_locked(
    doc: DrawingDocument,
    entity: EntityRecord,
    layer_locked_fn=None,
) -> bool:
    if entity.data.locked:
        return True
    doc_lyr = doc.layers.get(entity.layer_id)
    if doc_lyr is not None and doc_lyr.locked:
        return True
    if layer_locked_fn is not None and layer_locked_fn(entity.layer_id):
        return True
    return False


def commit_linked_move(
    doc: DrawingDocument,
    station_positions: Dict[str, Tuple[float, float]],
    other_updates: Optional[Dict[str, Tuple[Any, List[str]]]] = None,
    label: Optional[str] = None,
    source: str = "user",
    station_data_overrides: Optional[Dict[str, Any]] = None,
    station_changed_fields: Optional[Dict[str, List[str]]] = None,
    layer_locked_fn=None,
) -> ChangeSet:
    """Atomically move stations, linked paths, and optional unbound entities in ONE undo step.

    Validates locked linked paths and ``persistentFixedLengthM`` constraints using
    the proposed new positions of ALL moving stations BEFORE mutating anything.
    Shared paths between two moving stations are updated once with exact length metadata.
    """
    other_updates = other_updates or {}
    station_data_overrides = station_data_overrides or {}
    station_changed_fields = station_changed_fields or {}

    for sid, (nx, ny) in station_positions.items():
        ent = doc.entities.get(sid)
        if ent is None or not isinstance(ent.data, PointData):
            raise ValueError(f"站点不存在: {sid}")
        if not (math.isfinite(float(nx)) and math.isfinite(float(ny))):
            raise ValueError(f"站点 {sid} 坐标必须为有限数值")

    linked_rels = find_linked_path_relations(doc, list(station_positions.keys()))

    # Validate linked path lock & persistent fixed-length constraints BEFORE mutating
    conflicts = []
    locked_paths = []
    path_targets: List[Tuple[RelationRecord, str, Tuple[float, float], Tuple[float, float], float]] = []
    for rel in linked_rels:
        pid = rel.metadata.get("pathId")
        if pid and pid in doc.entities:
            pe = doc.entities[pid]
            if _is_entity_or_layer_locked(doc, pe, layer_locked_fn=layer_locked_fn):
                locked_paths.append(pid)
                continue

        if rel.source_id in station_positions:
            a_pos = (float(station_positions[rel.source_id][0]), float(station_positions[rel.source_id][1]))
        else:
            src_ent = doc.entities.get(rel.source_id)
            if src_ent is None:
                continue
            a_pos = (float(src_ent.data.x), float(src_ent.data.y))

        if rel.target_id and rel.target_id in station_positions:
            b_pos = (float(station_positions[rel.target_id][0]), float(station_positions[rel.target_id][1]))
        elif rel.target_id:
            dst_ent = doc.entities.get(rel.target_id)
            if dst_ent is None:
                continue
            b_pos = (float(dst_ent.data.x), float(dst_ent.data.y))
        else:
            b_pos = a_pos

        new_len = math.hypot(b_pos[0] - a_pos[0], b_pos[1] - a_pos[1])
        pfl = rel.metadata.get("persistentFixedLengthM")
        if pfl is not None and abs(new_len - float(pfl)) > 1e-4:
            conflicts.append((pid or rel.id, new_len, float(pfl)))
            continue

        if pid and pid in doc.entities:
            path_targets.append((rel, pid, a_pos, b_pos, new_len))

    if locked_paths:
        raise ValueError(f"关联路径已锁定，无法移动绑定站点: {', '.join(locked_paths)}")
    if conflicts:
        desc = ", ".join(f"{pid} (新长 {nl:.2f}m != 定长 {fl:.2f}m)" for pid, nl, fl in conflicts)
        raise ValueError(f"移动站点违背持续定长约束，受影响连接: {desc}")

    old_stations = {sid: doc.entities[sid].clone() for sid in station_positions}
    old_paths = {pid: doc.entities[pid].clone() for _rel, pid, _a, _b, _l in path_targets}
    old_rel_meta = {rel.id: copy.deepcopy(rel.metadata) for rel, _pid, _a, _b, _l in path_targets}
    old_others = {eid: doc.entities[eid].clone() for eid in other_updates if eid in doc.entities}

    # Pre-clone normalized override data and other updates
    new_station_data = {}
    for sid, (nx, ny) in station_positions.items():
        ov = station_data_overrides.get(sid)
        if ov is not None:
            nd = clone_primitive_snapshot(ov)
            nd.x = float(nx)
            nd.y = float(ny)
            nd.layer_id = old_stations[sid].layer_id
            new_station_data[sid] = nd
        else:
            nd = clone_primitive_snapshot(old_stations[sid].data)
            nd.x = float(nx)
            nd.y = float(ny)
            new_station_data[sid] = nd

    new_others = {}
    for eid, (ndata, fields) in other_updates.items():
        if eid not in old_others:
            continue
        cp = clone_primitive_snapshot(ndata)
        cp.layer_id = old_others[eid].layer_id
        new_others[eid] = (cp, list(fields))

    if label is None:
        if len(station_positions) == 1 and not new_others:
            only_sid = next(iter(station_positions))
            label = f"移动站点 {old_stations[only_sid].data.name}"
        else:
            total = len(station_positions) + len(new_others)
            label = f"移动 {total} 个对象"

    def _apply(d: DrawingDocument) -> ChangeSet:
        upd: List[str] = []
        layers: List[str] = []
        af: Dict[str, List[str]] = {}

        def _mark(eid: str, lid: str, fields: List[str]) -> None:
            if eid not in upd:
                upd.append(eid)
            if lid not in layers:
                layers.append(lid)
            af[eid] = fields

        for sid, nd in new_station_data.items():
            st = d.entities.get(sid)
            if st is None:
                continue
            fields = list(station_changed_fields.get(sid) or ["position"])
            geom_changed = any(f not in ("style", "visible", "locked", "name", "userData") for f in fields) or not fields
            style_changed = ("style" in fields) or not fields
            st.data = clone_primitive_snapshot(nd)
            if geom_changed:
                st.geom_revision += 1
            if style_changed:
                st.style_revision += 1
            _mark(sid, st.layer_id, fields)

        for rel, pid, a_pos, b_pos, new_len in path_targets:
            pe = d.entities.get(pid)
            if pe is None:
                continue
            pe.data.points = (
                np.array([[a_pos[0], a_pos[1]], [b_pos[0], b_pos[1]]], dtype=np.float64)
                if np is not None
                else [[a_pos[0], a_pos[1]], [b_pos[0], b_pos[1]]]
            )
            pe.geom_revision += 1
            if rel.id in d.relations:
                d.relations[rel.id].metadata["lengthM"] = new_len
            pe.extensions.setdefault("map", {})["lengthM"] = new_len
            _mark(pid, pe.layer_id, ["points", "lengthM"])

        for eid, (nd, fields) in new_others.items():
            cur = d.entities.get(eid)
            if cur is None:
                continue
            cur.data = clone_primitive_snapshot(nd)
            cur.geom_revision += 1
            if "style" in fields or not fields:
                cur.style_revision += 1
            _mark(eid, cur.layer_id, fields)

        return ChangeSet(revision=d.revision, updated=upd, affected_layers=layers, affected_fields=af)

    def _revert(d: DrawingDocument) -> ChangeSet:
        upd: List[str] = []
        layers: List[str] = []
        af: Dict[str, List[str]] = {}

        def _restore(eid: str, snap: EntityRecord, fields: List[str]) -> None:
            d.entities[eid] = snap.clone()
            if eid not in upd:
                upd.append(eid)
            if snap.layer_id not in layers:
                layers.append(snap.layer_id)
            af[eid] = fields

        for sid, snap in old_stations.items():
            _restore(sid, snap, list(station_changed_fields.get(sid) or ["position"]))
        for pid, snap in old_paths.items():
            _restore(pid, snap, ["points", "lengthM"])
        for rid, meta in old_rel_meta.items():
            if rid in d.relations:
                d.relations[rid].metadata = copy.deepcopy(meta)
        for eid, snap in old_others.items():
            _restore(eid, snap, new_others[eid][1])

        return ChangeSet(revision=d.revision, updated=upd, affected_layers=layers, affected_fields=af)

    target_ids = tuple(list(station_positions.keys()) + list(new_others.keys()))
    return doc.commit(EditOperation(label=label, apply_fn=_apply, revert_fn=_revert, target_ids=target_ids), source=source)


def move_station_with_linked_paths(
    doc: DrawingDocument,
    station_id: str,
    new_x: float,
    new_y: float,
) -> ChangeSet:
    """Move a bound station and update every connected path in ONE undoable step (§7.3).

    By default fixed length applies only at creation, so adjacent paths recompute
    length. If a path explicitly enabled ``persistentFixedLengthM``, a conflicting
    move is rejected without mutating the document.
    """
    return commit_linked_move(doc, {station_id: (float(new_x), float(new_y))})


def delete_station(doc: DrawingDocument, station_id: str, cascade: bool = False) -> Tuple[bool, List[str]]:
    """Delete a station. Blocked by default if referenced by paths; cascade=True is one undo step."""
    if station_id not in doc.entities:
        return (False, [])
    referencing_rels = [
        rel for rel in doc.relations.values()
        if rel.kind == "path_endpoints" and (rel.source_id == station_id or rel.target_id == station_id)
    ]
    ref_path_ids = [rel.metadata.get("pathId", rel.id) for rel in referencing_rels]
    if ref_path_ids and not cascade:
        return (False, ref_path_ids)
    to_remove = [station_id] + [pid for pid in ref_path_ids if pid in doc.entities]
    op = doc.make_remove_operation(to_remove, label=f"删除站点及 {len(ref_path_ids)} 条关联路径" if cascade else "删除站点")
    doc.commit(op, source="map")
    return (True, ref_path_ids)


class MapSnapProvider(SnapProvider):
    """Snap to legal stations with higher priority than engineering features & grid (§7.3)."""

    provider_id = "map.snap"

    def find_candidates(
        self,
        document: Any,
        world_pos: Tuple[float, float],
        px_to_world: float,
        radius_px: float = 16.0,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SnapCandidate]:
        wx, wy = float(world_pos[0]), float(world_pos[1])
        scale = max(float(px_to_world), 1e-12)
        radius_w = float(radius_px) * scale
        out: List[SnapCandidate] = []
        if document is None:
            return out
        exclude_ids = set((context or {}).get("exclude_ids", ()))
        for ent in document.ordered_entities(include_hidden=False):
            if ent.kind != "station" or ent.id in exclude_ids:
                continue
            d = ent.data
            dist_w = math.hypot(d.x - wx, d.y - wy)
            if dist_w <= radius_w:
                out.append(
                    SnapCandidate(
                        id=f"station:{ent.id}",
                        world_pos=(float(d.x), float(d.y)),
                        screen_dist_px=dist_w / scale,
                        source="station",
                        priority=100,  # > endpoint (50) > grid (10)
                        label=f"吸附站点 {d.name}",
                        target_entity_id=ent.id,
                    )
                )
        out.sort(key=lambda c: (-c.priority, c.screen_dist_px, c.id))
        return out


class MapConstraintProvider(ConstraintProvider):
    """Validates path uniqueness and length-vs-station binding conflicts (§7.3)."""

    provider_id = "map.constraint"

    def evaluate(
        self,
        document: Any,
        candidate: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> ConstraintResult:
        issues: List[ValidationIssue] = []
        src = candidate.get("start_station_id")
        dst = candidate.get("end_station_id")
        if src and dst:
            if src == dst:
                issues.append(ValidationIssue("error", "SELF_PATH", "路径起点和终点不能为同一站点"))
            elif document is not None:
                pair = {src, dst}
                for rel in document.relations.values():
                    if rel.kind == "path_endpoints" and {rel.source_id, rel.target_id} == pair:
                        issues.append(ValidationIssue("error", "DUPLICATE_PATH", f"站点 {src} 与 {dst} 之间已存在路径，可直接修改方向"))
                        break

        fixed_len = candidate.get("fixed_length_m")
        if fixed_len is not None:
            a_pos: Optional[Tuple[float, float]] = None
            b_pos: Optional[Tuple[float, float]] = None
            if src and document is not None and src in document.entities:
                sa = document.entities[src].data
                a_pos = (float(sa.x), float(sa.y))
            elif candidate.get("origin") is not None:
                orig = candidate["origin"]
                a_pos = (float(orig[0]), float(orig[1]))
            if dst and document is not None and dst in document.entities:
                sb = document.entities[dst].data
                b_pos = (float(sb.x), float(sb.y))
            elif candidate.get("point") is not None:
                pt = candidate["point"]
                b_pos = (float(pt[0]), float(pt[1]))
            if a_pos is not None and b_pos is not None:
                actual_len = math.hypot(b_pos[0] - a_pos[0], b_pos[1] - a_pos[1])
                diff = actual_len - float(fixed_len)
                if abs(diff) > 1e-4:
                    issues.append(
                        ValidationIssue(
                            "error",
                            "STATION_LENGTH_CONFLICT",
                            f"站点距离 {actual_len:.2f} m 与定长 {float(fixed_len):.2f} m 相差 {diff:+.2f} m",
                            entity_ids=tuple(x for x in (src, dst) if x),
                            options=(
                                f"采用站点距离 {actual_len:.2f} m",
                                f"保留 {float(fixed_len):.2f} m 并重新选点",
                            ),
                            metadata={"actual_length_m": actual_len, "fixed_length_m": float(fixed_len), "diff_m": diff},
                        )
                    )
        return ConstraintResult(ok=not issues, issues=issues)


class MapRelationProvider(RelationProvider):
    """Prevents dangling station deletions by listing referencing path IDs."""

    provider_id = "map.relation"

    def validate_delete(self, document: Any, entity_ids: Sequence[str]) -> List[ValidationIssue]:
        target_set = set(entity_ids)
        issues: List[ValidationIssue] = []
        for eid in entity_ids:
            refs = [
                rel.metadata.get("pathId", rel.id)
                for rel in document.relations.values()
                if rel.kind == "path_endpoints"
                and (rel.source_id == eid or rel.target_id == eid)
                and rel.metadata.get("pathId") not in target_set
            ]
            if refs:
                issues.append(
                    ValidationIssue(
                        "error",
                        "STATION_REFERENCED",
                        f"站点 {eid} 被 {len(refs)} 条路径引用: {', '.join(refs)}",
                        entity_ids=(eid, *refs),
                        options=("取消删除", "级联删除站点及关联路径"),
                    )
                )
        return issues


class MapDocumentAdapter(DocumentAdapter):
    """Versioned round-trip adapter preserving basemap calibration & unknown extension data."""

    adapter_id = "map.adapter"

    def export_payload(self, document: DrawingDocument) -> Dict[str, Any]:
        cal_raw = document.metadata.get("basemapCalibration")
        if cal_raw is not None:
            cal = BasemapCalibration.from_dict(cal_raw)
            if not cal.is_georeferenced():
                raise ValueError("底图配准元数据不完整，已阻止依赖绝对坐标的业务导出")
        return document.to_snapshot()

    def import_payload(self, payload: Dict[str, Any]) -> DrawingDocument:
        return DrawingDocument.from_snapshot(payload)
