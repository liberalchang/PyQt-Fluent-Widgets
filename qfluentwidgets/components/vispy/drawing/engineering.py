# coding:utf-8
"""Engineering extension providers for DrawingView (Phase F, design §7.2).

Provides:
- Unit conversion (``m``, ``cm``, ``mm``, ``in``) without mutating world geometry
- Precise coordinate, size (e.g. ``2400x1200 mm``), and polar (``2500 mm, 0°``) input parsing
- Orthogonal constraint helper
- ``EngineeringSnapProvider``: grid, endpoint, midpoint, center, and segment-intersection snapping
- ``EngineeringConstraintProvider``: single-shot length/angle/horizontal/vertical checks
- Measurement & dimension readout linked to entity IDs
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

from .data_models import CircleData, LineData, PointData, PolygonData, RectangleData
from .extensions import (
    ConstraintProvider,
    ConstraintResult,
    RelationProvider,
    SnapCandidate,
    SnapProvider,
    ValidationIssue,
)

# Conversion factors to meters
UNIT_TO_METERS: Dict[str, float] = {
    "m": 1.0,
    "cm": 0.01,
    "mm": 0.001,
    "in": 0.0254,
}


def convert_length(value: float, from_unit: str, to_unit: str) -> float:
    """Convert a scalar length between supported units (m/cm/mm/in)."""
    if not math.isfinite(float(value)):
        raise ValueError(f"长度值必须是有限数值: {value!r}")
    if from_unit not in UNIT_TO_METERS:
        raise ValueError(f"不支持的源单位: {from_unit!r}")
    if to_unit not in UNIT_TO_METERS:
        raise ValueError(f"不支持的目标单位: {to_unit!r}")
    return float(value) * UNIT_TO_METERS[from_unit] / UNIT_TO_METERS[to_unit]


def format_length(value_world: float, world_unit: str = "m", display_unit: str = "m", decimals: Optional[int] = None) -> str:
    val = convert_length(value_world, world_unit, display_unit)
    if decimals is None:
        decimals = 0 if display_unit == "mm" else 2
    return f"{val:.{decimals}f} {display_unit}"


def parse_length_input(text: str, default_unit: str = "m", target_unit: str = "m") -> float:
    """Parse inputs like '2500 mm', '2.5m', '120 cm', or '3.2' into target_unit."""
    s = str(text).strip().lower()
    m = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*(mm|cm|m|in)?", s)
    if not m:
        raise ValueError(f"无法解析长度输入: {text!r}")
    val = float(m.group(1))
    unit = m.group(2) or default_unit
    if not math.isfinite(val):
        raise ValueError(f"长度值无效: {text!r}")
    return convert_length(val, unit, target_unit)


def parse_size_input(width_text: str, height_text: str, default_unit: str = "mm", target_unit: str = "m") -> Tuple[float, float]:
    w = parse_length_input(width_text, default_unit=default_unit, target_unit=target_unit)
    h = parse_length_input(height_text, default_unit=default_unit, target_unit=target_unit)
    if w <= 0 or h <= 0:
        raise ValueError(f"矩形宽高必须大于 0: ({w}, {h})")
    return (w, h)


def parse_polar_endpoint(
    origin: Tuple[float, float],
    length_value: float,
    angle_deg: float,
    length_unit: str = "mm",
    world_unit: str = "m",
) -> Tuple[float, float]:
    """Compute endpoint from origin, polar length (in length_unit), and CCW angle in degrees."""
    if not (math.isfinite(float(length_value)) and math.isfinite(float(angle_deg))):
        raise ValueError("长度和角度必须是有限数值")
    if float(length_value) <= 0:
        raise ValueError(f"长度必须大于 0: {length_value}")
    dist = convert_length(float(length_value), length_unit, world_unit)
    rad = math.radians(float(angle_deg))
    return (float(origin[0]) + dist * math.cos(rad), float(origin[1]) + dist * math.sin(rad))


def apply_ortho_constraint(origin: Tuple[float, float], cursor: Tuple[float, float]) -> Tuple[float, float]:
    """Snap cursor horizontally or vertically relative to origin."""
    dx = cursor[0] - origin[0]
    dy = cursor[1] - origin[1]
    if abs(dx) >= abs(dy):
        return (cursor[0], origin[1])
    return (origin[0], cursor[1])


def segment_intersection(
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    q1: Tuple[float, float],
    q2: Tuple[float, float],
    eps: float = 1e-9,
) -> Optional[Tuple[float, float]]:
    """Return intersection point of two finite segments, or None."""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = q1
    x4, y4 = q2
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) <= eps:
        return None
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denom
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / denom
    if -eps <= t <= 1.0 + eps and -eps <= u <= 1.0 + eps:
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    return None


@dataclass
class DimensionAnnotation:
    """Read-only measurement readout linked to one or more document entities."""

    id: str
    kind: str  # "length" | "angle" | "rect_size"
    source_ids: Tuple[str, ...]
    value_world: float
    world_unit: str = "m"

    def formatted(self, display_unit: str = "m") -> str:
        if self.kind == "angle":
            return f"{self.value_world:.1f}°"
        return format_length(self.value_world, self.world_unit, display_unit)


class EngineeringSnapProvider(SnapProvider):
    """Snap to endpoints, midpoints, centers, segment intersections, and grid.

    Priorities (lower than legal map stations which use priority >= 100):
    - endpoint: 50
    - center: 45
    - midpoint: 40
    - intersection: 35
    - grid: 10
    """

    provider_id = "engineering.snap"

    def __init__(
        self,
        grid_spacing: float = 0.25,
        enable_grid: bool = True,
        enable_endpoints: bool = True,
        enable_midpoints: bool = True,
        enable_centers: bool = True,
        enable_intersections: bool = True,
    ):
        self.grid_spacing = float(grid_spacing)
        self.enable_grid = enable_grid
        self.enable_endpoints = enable_endpoints
        self.enable_midpoints = enable_midpoints
        self.enable_centers = enable_centers
        self.enable_intersections = enable_intersections

    def find_candidates(
        self,
        document: Any,
        world_pos: Tuple[float, float],
        px_to_world: float,
        radius_px: float = 12.0,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SnapCandidate]:
        wx, wy = float(world_pos[0]), float(world_pos[1])
        scale = max(float(px_to_world), 1e-12)
        radius_w = float(radius_px) * scale
        candidates: List[SnapCandidate] = []
        segments: List[Tuple[str, Tuple[float, float], Tuple[float, float]]] = []

        def _try_add(cid: str, pt: Tuple[float, float], source: str, priority: int, label: str, eid: Optional[str] = None):
            d_w = math.hypot(pt[0] - wx, pt[1] - wy)
            if d_w <= radius_w:
                candidates.append(
                    SnapCandidate(
                        id=cid,
                        world_pos=(float(pt[0]), float(pt[1])),
                        screen_dist_px=d_w / scale,
                        source=source,
                        priority=priority,
                        label=label,
                        target_entity_id=eid,
                    )
                )

        if document is not None:
            for ent in document.ordered_entities(include_hidden=False):
                d = ent.data
                if isinstance(d, PointData):
                    if self.enable_endpoints:
                        _try_add(f"pt:{ent.id}", (d.x, d.y), "endpoint", 50, f"点 {d.name}", ent.id)
                elif isinstance(d, RectangleData):
                    x, y = float(d.pos[0]), float(d.pos[1])
                    w, h = float(d.size[0]), float(d.size[1])
                    corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
                    for i, c in enumerate(corners):
                        if self.enable_endpoints:
                            _try_add(f"ep:{ent.id}:{i}", c, "endpoint", 50, "端点", ent.id)
                        p2 = corners[(i + 1) % 4]
                        segments.append((ent.id, c, p2))
                        if self.enable_midpoints:
                            mid = ((c[0] + p2[0]) * 0.5, (c[1] + p2[1]) * 0.5)
                            _try_add(f"mid:{ent.id}:{i}", mid, "midpoint", 40, "中点", ent.id)
                    if self.enable_centers:
                        _try_add(f"ctr:{ent.id}", (x + w * 0.5, y + h * 0.5), "center", 45, "中心", ent.id)
                elif isinstance(d, CircleData):
                    if self.enable_centers:
                        _try_add(f"ctr:{ent.id}", (float(d.center[0]), float(d.center[1])), "center", 45, "圆心", ent.id)
                elif isinstance(d, LineData):
                    pts = [(float(p[0]), float(p[1])) for p in d.points]
                    for i, p in enumerate(pts):
                        if self.enable_endpoints:
                            _try_add(f"ep:{ent.id}:{i}", p, "endpoint", 50, "端点", ent.id)
                        if i + 1 < len(pts):
                            segments.append((ent.id, p, pts[i + 1]))
                            if self.enable_midpoints:
                                mid = ((p[0] + pts[i + 1][0]) * 0.5, (p[1] + pts[i + 1][1]) * 0.5)
                                _try_add(f"mid:{ent.id}:{i}", mid, "midpoint", 40, "中点", ent.id)
                elif isinstance(d, PolygonData):
                    pts = [(float(p[0]), float(p[1])) for p in d.vertices]
                    for i, p in enumerate(pts):
                        if self.enable_endpoints:
                            _try_add(f"ep:{ent.id}:{i}", p, "endpoint", 50, "端点", ent.id)
                        p2 = pts[(i + 1) % len(pts)]
                        segments.append((ent.id, p, p2))
                        if self.enable_midpoints:
                            mid = ((p[0] + p2[0]) * 0.5, (p[1] + p2[1]) * 0.5)
                            _try_add(f"mid:{ent.id}:{i}", mid, "midpoint", 40, "中点", ent.id)

        if self.enable_intersections and len(segments) <= 200:
            for i in range(len(segments)):
                for j in range(i + 1, len(segments)):
                    if segments[i][0] == segments[j][0]:
                        continue
                    inter = segment_intersection(segments[i][1], segments[i][2], segments[j][1], segments[j][2])
                    if inter is not None:
                        _try_add(f"ix:{i}:{j}", inter, "intersection", 35, "交点")

        if self.enable_grid and self.grid_spacing > 0:
            gx = round(wx / self.grid_spacing) * self.grid_spacing
            gy = round(wy / self.grid_spacing) * self.grid_spacing
            _try_add(f"grid:{gx:.4f}:{gy:.4f}", (gx, gy), "grid", 10, "网格")

        candidates.sort(key=lambda c: (-c.priority, c.screen_dist_px, c.id))
        return candidates


class EngineeringConstraintProvider(ConstraintProvider):
    """Single-shot constraint checks for fixed length, angle, horizontal, vertical."""

    provider_id = "engineering.constraint"

    def evaluate(
        self,
        document: Any,
        candidate: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> ConstraintResult:
        origin = candidate.get("origin")
        point = candidate.get("point")
        if origin is None or point is None:
            return ConstraintResult(ok=True)
        fixed_length = candidate.get("fixed_length_m")
        fixed_angle = candidate.get("fixed_angle_deg")
        tol = float(candidate.get("tolerance_m", 1e-4))
        ox, oy = float(origin[0]), float(origin[1])
        px, py = float(point[0]), float(point[1])
        actual_len = math.hypot(px - ox, py - oy)
        issues: List[ValidationIssue] = []

        if fixed_length is not None:
            fl = float(fixed_length)
            if fl <= 0 or not math.isfinite(fl):
                issues.append(ValidationIssue("error", "INVALID_LENGTH", f"非法定长值: {fl}"))
            elif abs(actual_len - fl) > tol:
                diff = actual_len - fl
                issues.append(
                    ValidationIssue(
                        "error",
                        "LENGTH_CONFLICT",
                        f"目标点距离 {actual_len:.2f} m 与定长 {fl:.2f} m 相差 {diff:+.2f} m",
                        options=(f"采用实际距离 {actual_len:.2f} m", f"保留 {fl:.2f} m 并重新选点"),
                        metadata={"actual_length_m": actual_len, "fixed_length_m": fl, "diff_m": diff},
                    )
                )

        if fixed_angle is not None:
            fa = float(fixed_angle)
            if not math.isfinite(fa):
                issues.append(ValidationIssue("error", "INVALID_ANGLE", f"非法角度值: {fa}"))
            elif actual_len > 1e-9:
                actual_ang = math.degrees(math.atan2(py - oy, px - ox))
                delta = abs((actual_ang - fa + 180.0) % 360.0 - 180.0)
                if delta > 0.5:
                    issues.append(
                        ValidationIssue(
                            "error",
                            "ANGLE_CONFLICT",
                            f"实际角度 {actual_ang:.1f}° 与指定角度 {fa:.1f}° 不一致",
                        )
                    )

        return ConstraintResult(ok=not issues, issues=issues)


class EngineeringRelationProvider(RelationProvider):
    """Computes read-only measurement annotations linked to entities."""

    provider_id = "engineering.relation"

    def compute_line_dimension(self, entity_id: str, p1: Tuple[float, float], p2: Tuple[float, float], world_unit: str = "m") -> DimensionAnnotation:
        length = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        return DimensionAnnotation(id=f"dim:{entity_id}", kind="length", source_ids=(entity_id,), value_world=length, world_unit=world_unit)
