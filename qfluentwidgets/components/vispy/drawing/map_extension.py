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


def add_path(
    doc: DrawingDocument,
    start_station_id: str,
    end_station_id: str,
    path_id: Optional[str] = None,
    layer_id: str = "paths",
    direction: str = "forward",
    persistent_fixed_length_m: Optional[float] = None,
) -> str:
    if start_station_id not in doc.entities or end_station_id not in doc.entities:
        raise ValueError("起点或终点站不存在")
    if start_station_id == end_station_id:
        raise ValueError("路径起点和终点不能相同")
    # Prevent duplicate directed path
    for rel in doc.relations.values():
        if rel.kind == "path_endpoints" and rel.source_id == start_station_id and rel.target_id == end_station_id:
            raise ValueError(f"重复路径: {start_station_id} -> {end_station_id}")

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
    ent = doc.entities.get(station_id)
    if ent is None or not isinstance(ent.data, PointData):
        raise ValueError(f"站点不存在: {station_id}")

    linked_rels = [
        rel for rel in doc.relations.values()
        if rel.kind == "path_endpoints" and (rel.source_id == station_id or rel.target_id == station_id)
    ]

    # Check persistent fixed-length constraints BEFORE mutating
    conflicts = []
    for rel in linked_rels:
        pfl = rel.metadata.get("persistentFixedLengthM")
        if pfl is None:
            continue
        other_id = rel.target_id if rel.source_id == station_id else rel.source_id
        other = doc.entities.get(other_id or "")
        if other is None:
            continue
        new_len = math.hypot(new_x - other.data.x, new_y - other.data.y)
        if abs(new_len - float(pfl)) > 1e-4:
            conflicts.append((rel.metadata.get("pathId", rel.id), new_len, float(pfl)))
    if conflicts:
        desc = ", ".join(f"{pid} (新长 {nl:.2f}m != 定长 {fl:.2f}m)" for pid, nl, fl in conflicts)
        raise ValueError(f"移动站点违背持续定长约束，受影响连接: {desc}")

    old_station = ent.clone()
    old_paths = {}
    old_rel_meta = {}
    for rel in linked_rels:
        pid = rel.metadata.get("pathId")
        if pid and pid in doc.entities:
            old_paths[pid] = doc.entities[pid].clone()
            old_rel_meta[rel.id] = copy.deepcopy(rel.metadata)

    def _apply(d: DrawingDocument) -> ChangeSet:
        st = d.entities[station_id]
        st.data.x = float(new_x)
        st.data.y = float(new_y)
        st.geom_revision += 1
        upd = [station_id]
        for rel in linked_rels:
            pid = rel.metadata.get("pathId")
            if not pid or pid not in d.entities:
                continue
            a = d.entities[rel.source_id].data
            b = d.entities[rel.target_id].data if rel.target_id else a
            pe = d.entities[pid]
            pe.data.points = np.array([[a.x, a.y], [b.x, b.y]], dtype=np.float64) if np is not None else [[a.x, a.y], [b.x, b.y]]
            pe.geom_revision += 1
            new_len = math.hypot(b.x - a.x, b.y - a.y)
            d.relations[rel.id].metadata["lengthM"] = new_len
            pe.extensions.setdefault("map", {})["lengthM"] = new_len
            upd.append(pid)
        return ChangeSet(revision=d.revision, updated=upd, affected_layers=[st.layer_id])

    def _revert(d: DrawingDocument) -> ChangeSet:
        d.entities[station_id] = old_station.clone()
        upd = [station_id]
        for pid, snap in old_paths.items():
            d.entities[pid] = snap.clone()
            upd.append(pid)
        for rid, meta in old_rel_meta.items():
            if rid in d.relations:
                d.relations[rid].metadata = copy.deepcopy(meta)
        return ChangeSet(revision=d.revision, updated=upd, affected_layers=[old_station.layer_id])

    return doc.commit(EditOperation(label=f"移动站点 {ent.data.name}", apply_fn=_apply, revert_fn=_revert, target_ids=(station_id,)))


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
                for rel in document.relations.values():
                    if rel.kind == "path_endpoints" and rel.source_id == src and rel.target_id == dst:
                        issues.append(ValidationIssue("error", "DUPLICATE_PATH", f"路径 {src}→{dst} 已存在"))
                        break

        fixed_len = candidate.get("fixed_length_m")
        if fixed_len is not None and src and dst and document is not None:
            sa = document.entities.get(src)
            sb = document.entities.get(dst)
            if sa and sb:
                actual_len = math.hypot(sb.data.x - sa.data.x, sb.data.y - sa.data.y)
                diff = actual_len - float(fixed_len)
                if abs(diff) > 1e-4:
                    issues.append(
                        ValidationIssue(
                            "error",
                            "STATION_LENGTH_CONFLICT",
                            f"站点距离 {actual_len:.2f} m 与定长 {float(fixed_len):.2f} m 相差 {diff:+.2f} m",
                            entity_ids=(src, dst),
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
