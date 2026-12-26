# coding:utf-8
"""Shared exact 2D geometry, hit-testing, and edit-handle helpers (float64).

Rendering, snapping, picking, and box-selection all consume the same geometry
definitions here so visual output and hit boundaries stay consistent.
"""
from __future__ import annotations

import math
from typing import Any, List, Optional, Sequence, Tuple

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

from .color_utils import is_transparent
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
)
from .document import HandleRef


Point2D = Tuple[float, float]
BBox = Tuple[float, float, float, float]  # (min_x, min_y, max_x, max_y)


def primitive_world_bbox(data: PrimitiveData) -> Optional[BBox]:
    """Return axis-aligned world-space bounding box (min_x, min_y, max_x, max_y)."""
    if isinstance(data, PointData):
        return (float(data.x), float(data.y), float(data.x), float(data.y))
    if isinstance(data, RectangleData):
        x, y = float(data.pos[0]), float(data.pos[1])
        w, h = float(data.size[0]), float(data.size[1])
        return (min(x, x + w), min(y, y + h), max(x, x + w), max(y, y + h))
    if isinstance(data, CircleData):
        cx, cy = float(data.center[0]), float(data.center[1])
        r = data.radius if isinstance(data.radius, tuple) else (data.radius, data.radius)
        rx, ry = abs(float(r[0])), abs(float(r[1]))
        return (cx - rx, cy - ry, cx + rx, cy + ry)
    if isinstance(data, ArcData):
        pts = sample_arc_points(data)
        if len(pts) == 0:
            return None
        return (float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max()))
    if isinstance(data, LineData):
        pts = np.asarray(data.points, dtype=np.float64)
        if len(pts) == 0:
            return None
        return (float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max()))
    if isinstance(data, BezierData):
        pts = sample_bezier_points(data)
        if len(pts) == 0:
            return None
        return (float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max()))
    if isinstance(data, PolygonData):
        pts = np.asarray(data.vertices, dtype=np.float64)
        if len(pts) == 0:
            return None
        return (float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max()))
    if isinstance(data, MarkersData):
        pts = np.asarray(data.positions, dtype=np.float64)
        if len(pts) == 0:
            return None
        return (float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max()))
    if isinstance(data, ImageData):
        if data.data is None:
            return None
        h, w = data.data.shape[:2]
        x, y = float(data.pos[0]), float(data.pos[1])
        return (x, y, x + float(w), y + float(h))
    return None


def bbox_intersects(b1: BBox, b2: BBox) -> bool:
    return not (b1[2] < b2[0] or b1[0] > b2[2] or b1[3] < b2[1] or b1[1] > b2[3])


def bbox_contains(outer: BBox, inner: BBox) -> bool:
    return inner[0] >= outer[0] and inner[1] >= outer[1] and inner[2] <= outer[2] and inner[3] <= outer[3]


def point_to_segment_distance(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx = x2 - x1
    dy = y2 - y1
    len_sq = dx * dx + dy * dy
    if len_sq <= 1e-18:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / len_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def sample_bezier_points(data: BezierData, max_error: Optional[float] = None, default_samples: int = 48) -> np.ndarray:
    """Adaptive or fixed sampling of Bezier curve in float64."""
    cp = np.asarray(data.control_points, dtype=np.float64)
    n = len(cp) - 1
    if n < 1:
        return cp
    if n == 1:
        return cp
    # Estimate chord deviation to pick sample count cleanly
    chord_len = float(np.linalg.norm(cp[-1] - cp[0]))
    poly_len = float(np.sum(np.linalg.norm(np.diff(cp, axis=0), axis=1)))
    deviation = max(0.0, poly_len - chord_len)
    if max_error is not None and max_error > 0:
        est = int(math.ceil(math.sqrt(deviation / max_error) * 4.0))
        num_samples = max(12, min(256, est))
    else:
        num_samples = max(16, min(128, max(default_samples, int(deviation * 4.0))))

    t = np.linspace(0.0, 1.0, num_samples, dtype=np.float64)
    pts = np.zeros((num_samples, 2), dtype=np.float64)
    for i in range(n + 1):
        coeff = math.comb(n, i)
        basis = coeff * ((1.0 - t) ** (n - i)) * (t ** i)
        pts += np.outer(basis, cp[i])
    return pts


def sample_arc_points(data: ArcData, num_samples: int = 48) -> np.ndarray:
    start_rad = math.radians(float(data.start_angle))
    end_rad = math.radians(float(data.end_angle))
    angles = np.linspace(start_rad, end_rad, max(8, num_samples), dtype=np.float64)
    cx, cy = float(data.center[0]), float(data.center[1])
    r = float(data.radius)
    return np.column_stack([cx + r * np.cos(angles), cy + r * np.sin(angles)])


def sample_ellipse_points(center: Point2D, radius: Tuple[float, float], num_samples: int = 64) -> np.ndarray:
    angles = np.linspace(0.0, 2.0 * math.pi, max(16, num_samples) + 1, dtype=np.float64)
    cx, cy = float(center[0]), float(center[1])
    rx, ry = float(radius[0]), float(radius[1])
    return np.column_stack([cx + rx * np.cos(angles), cy + ry * np.sin(angles)])


def _is_fill_visible(data: PrimitiveData) -> bool:
    st = data.style
    if st is None or not getattr(st, "filled", False):
        return False
    return not is_transparent(st.fillColor)


def _is_stroke_visible(data: PrimitiveData, is_line: bool = False) -> bool:
    st = data.style
    if st is None:
        return True
    if is_line:
        return float(st.lineWidth) > 0 and not is_transparent(st.lineColor)
    return bool(getattr(st, "showBorder", True)) and float(st.borderWidth) > 0 and not is_transparent(st.borderColor)


def point_in_polygon(px: float, py: float, vertices: np.ndarray) -> bool:
    verts = np.asarray(vertices, dtype=np.float64)
    n = len(verts)
    if n < 3:
        return False
    inside = False
    x1, y1 = verts[0]
    for i in range(1, n + 1):
        x2, y2 = verts[i % n]
        if (y1 > py) != (y2 > py):
            x_intersect = (py - y1) * (x2 - x1) / (y2 - y1) + x1
            if px <= x_intersect:
                inside = not inside
        x1, y1 = x2, y2
    return inside


def _point_to_polyline_distance(px: float, py: float, pts: np.ndarray, closed: bool = False) -> float:
    n = len(pts)
    if n == 0:
        return float("inf")
    if n == 1:
        return math.hypot(px - float(pts[0, 0]), py - float(pts[0, 1]))
    best = float("inf")
    end = n if closed else n - 1
    for i in range(end):
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        d = point_to_segment_distance(px, py, float(p1[0]), float(p1[1]), float(p2[0]), float(p2[1]))
        if d < best:
            best = d
    return best


def hit_test_primitive(
    data: PrimitiveData,
    wx: float,
    wy: float,
    pixel_tolerance_world: float,
    px_to_world: float = 1.0,
) -> bool:
    """Exact hit test respecting fill visibility, stroke half-width, and screen tolerances."""
    tol = max(0.0, float(pixel_tolerance_world))

    if isinstance(data, PointData):
        radius_px = max(float(data.style.pointSize) * 0.5, float(data.radius))
        radius_world = radius_px * px_to_world
        return math.hypot(wx - float(data.x), wy - float(data.y)) <= max(radius_world, tol)

    if isinstance(data, MarkersData):
        pts = np.asarray(data.positions, dtype=np.float64)
        if len(pts) == 0:
            return False
        sizes = data.sizes
        if np.isscalar(sizes):
            r_world = (float(sizes) * 0.5) * px_to_world
            dists = np.hypot(pts[:, 0] - wx, pts[:, 1] - wy)
            return bool(np.any(dists <= max(r_world, tol)))
        s_arr = np.asarray(sizes, dtype=np.float64)
        r_arr = np.maximum((s_arr * 0.5) * px_to_world, tol)
        if len(r_arr) != len(pts):
            r_val = max(float(np.max(s_arr)) * 0.5 * px_to_world if len(s_arr) else 0.0, tol)
            dists = np.hypot(pts[:, 0] - wx, pts[:, 1] - wy)
            return bool(np.any(dists <= r_val))
        dists = np.hypot(pts[:, 0] - wx, pts[:, 1] - wy)
        return bool(np.any(dists <= r_arr))

    if isinstance(data, LineData):
        pts = np.asarray(data.points, dtype=np.float64)
        half_w = float(data.style.lineWidth) * 0.5 * px_to_world
        return _point_to_polyline_distance(wx, wy, pts, closed=False) <= max(half_w, tol)

    if isinstance(data, BezierData):
        pts = sample_bezier_points(data, max_error=max(tol * 0.25, 1e-4))
        half_w = float(data.style.lineWidth) * 0.5 * px_to_world
        return _point_to_polyline_distance(wx, wy, pts, closed=False) <= max(half_w, tol)

    if isinstance(data, ArcData):
        pts = sample_arc_points(data)
        half_w = float(data.style.lineWidth) * 0.5 * px_to_world
        return _point_to_polyline_distance(wx, wy, pts, closed=False) <= max(half_w, tol)

    if isinstance(data, RectangleData):
        x, y = float(data.pos[0]), float(data.pos[1])
        w, h = float(data.size[0]), float(data.size[1])
        x0, x1 = min(x, x + w), max(x, x + w)
        y0, y1 = min(y, y + h), max(y, y + h)
        fill_vis = _is_fill_visible(data)
        stroke_vis = _is_stroke_visible(data, is_line=False)
        if not fill_vis and not stroke_vis:
            return False
        if fill_vis and (x0 <= wx <= x1 and y0 <= wy <= y1):
            return True
        if stroke_vis:
            half_w = float(data.style.borderWidth) * 0.5 * px_to_world
            corners = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=np.float64)
            return _point_to_polyline_distance(wx, wy, corners, closed=True) <= max(half_w, tol)
        return False

    if isinstance(data, CircleData):
        cx, cy = float(data.center[0]), float(data.center[1])
        r = data.radius if isinstance(data.radius, tuple) else (data.radius, data.radius)
        rx, ry = abs(float(r[0])), abs(float(r[1]))
        if rx <= 1e-12 or ry <= 1e-12:
            return False
        fill_vis = _is_fill_visible(data)
        stroke_vis = _is_stroke_visible(data, is_line=False)
        if not fill_vis and not stroke_vis:
            return False
        norm_sq = ((wx - cx) / rx) ** 2 + ((wy - cy) / ry) ** 2
        if fill_vis and norm_sq <= 1.0:
            return True
        if stroke_vis:
            half_w = float(data.style.borderWidth) * 0.5 * px_to_world
            edge_tol = max(half_w, tol)
            # For exact circle: exact radial distance; for ellipse: polyline fallback
            if abs(rx - ry) <= 1e-9:
                return abs(math.hypot(wx - cx, wy - cy) - rx) <= edge_tol
            pts = sample_ellipse_points((cx, cy), (rx, ry), num_samples=72)
            return _point_to_polyline_distance(wx, wy, pts, closed=True) <= edge_tol
        return False

    if isinstance(data, PolygonData):
        verts = np.asarray(data.vertices, dtype=np.float64)
        if len(verts) < 3:
            return False
        fill_vis = _is_fill_visible(data)
        stroke_vis = _is_stroke_visible(data, is_line=False)
        if not fill_vis and not stroke_vis:
            return False
        if fill_vis and point_in_polygon(wx, wy, verts):
            return True
        if stroke_vis:
            half_w = float(data.style.borderWidth) * 0.5 * px_to_world
            return _point_to_polyline_distance(wx, wy, verts, closed=True) <= max(half_w, tol)
        return False

    if isinstance(data, ImageData):
        if data.data is None:
            return False
        b = primitive_world_bbox(data)
        if b is None:
            return False
        return b[0] <= wx <= b[2] and b[1] <= wy <= b[3]

    return False


# ==================== Segment / Box exact intersection ====================

def _orientation(ax, ay, bx, by, cx, cy) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _on_segment(ax, ay, bx, by, cx, cy) -> bool:
    return (
        min(ax, cx) - 1e-12 <= bx <= max(ax, cx) + 1e-12
        and min(ay, cy) - 1e-12 <= by <= max(ay, cy) + 1e-12
    )


def segments_intersect(p1: Point2D, p2: Point2D, q1: Point2D, q2: Point2D) -> bool:
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = q1
    x4, y4 = q2
    o1 = _orientation(x1, y1, x2, y2, x3, y3)
    o2 = _orientation(x1, y1, x2, y2, x4, y4)
    o3 = _orientation(x3, y3, x4, y4, x1, y1)
    o4 = _orientation(x3, y3, x4, y4, x2, y2)
    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
        return True
    if abs(o1) <= 1e-12 and _on_segment(x1, y1, x3, y3, x2, y2):
        return True
    if abs(o2) <= 1e-12 and _on_segment(x1, y1, x4, y4, x2, y2):
        return True
    if abs(o3) <= 1e-12 and _on_segment(x3, y3, x1, y1, x4, y4):
        return True
    if abs(o4) <= 1e-12 and _on_segment(x3, y3, x2, y2, x4, y4):
        return True
    return False


def segment_intersects_box(p1: Point2D, p2: Point2D, box: BBox) -> bool:
    min_x, min_y, max_x, max_y = box
    x1, y1 = p1
    x2, y2 = p2
    # Endpoint inside box
    if (min_x <= x1 <= max_x and min_y <= y1 <= max_y) or (min_x <= x2 <= max_x and min_y <= y2 <= max_y):
        return True
    # Quick reject
    if max(x1, x2) < min_x or min(x1, x2) > max_x or max(y1, y2) < min_y or min(y1, y2) > max_y:
        return False
    # Check 4 edges of box
    tl, tr, br, bl = (min_x, max_y), (max_x, max_y), (max_x, min_y), (min_x, min_y)
    return (
        segments_intersect(p1, p2, bl, br)
        or segments_intersect(p1, p2, br, tr)
        or segments_intersect(p1, p2, tr, tl)
        or segments_intersect(p1, p2, tl, bl)
    )


def _polyline_intersects_box(pts: np.ndarray, box: BBox, closed: bool = False) -> bool:
    n = len(pts)
    if n == 0:
        return False
    if n == 1:
        x, y = float(pts[0, 0]), float(pts[0, 1])
        return box[0] <= x <= box[2] and box[1] <= y <= box[3]
    end = n if closed else n - 1
    for i in range(end):
        p1 = (float(pts[i, 0]), float(pts[i, 1]))
        p2 = (float(pts[(i + 1) % n, 0]), float(pts[(i + 1) % n, 1]))
        if segment_intersects_box(p1, p2, box):
            return True
    return False


def box_test_primitive(data: PrimitiveData, box: BBox, mode: str = "intersect") -> bool:
    """Exact box selection test.

    Args:
        data: primitive data
        box: normalized (min_x, min_y, max_x, max_y)
        mode: ``"contain"`` (left-to-right window) or ``"intersect"`` (right-to-left crossing)
    """
    b = primitive_world_bbox(data)
    if b is None:
        return False
    if mode == "contain":
        return bbox_contains(box, b)

    # Intersect mode: bbox coarse filter first
    if not bbox_intersects(box, b):
        return False
    # If entirely inside, always intersects
    if bbox_contains(box, b):
        return True

    if isinstance(data, PointData):
        return box[0] <= float(data.x) <= box[2] and box[1] <= float(data.y) <= box[3]

    if isinstance(data, MarkersData):
        pts = np.asarray(data.positions, dtype=np.float64)
        inside = (
            (pts[:, 0] >= box[0]) & (pts[:, 0] <= box[2]) & (pts[:, 1] >= box[1]) & (pts[:, 1] <= box[3])
        )
        return bool(np.any(inside))

    if isinstance(data, LineData):
        return _polyline_intersects_box(np.asarray(data.points, dtype=np.float64), box, closed=False)

    if isinstance(data, BezierData):
        return _polyline_intersects_box(sample_bezier_points(data), box, closed=False)

    if isinstance(data, ArcData):
        return _polyline_intersects_box(sample_arc_points(data), box, closed=False)

    if isinstance(data, RectangleData):
        x, y = float(data.pos[0]), float(data.pos[1])
        w, h = float(data.size[0]), float(data.size[1])
        x0, x1 = min(x, x + w), max(x, x + w)
        y0, y1 = min(y, y + h), max(y, y + h)
        if _is_fill_visible(data):
            return bbox_intersects(box, (x0, y0, x1, y1))
        corners = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=np.float64)
        return _polyline_intersects_box(corners, box, closed=True)

    if isinstance(data, CircleData):
        cx, cy = float(data.center[0]), float(data.center[1])
        r = data.radius if isinstance(data.radius, tuple) else (data.radius, data.radius)
        rx, ry = abs(float(r[0])), abs(float(r[1]))
        if _is_fill_visible(data):
            # Closest point on box to center
            qx = max(box[0], min(cx, box[2]))
            qy = max(box[1], min(cy, box[3]))
            if rx <= 1e-12 or ry <= 1e-12:
                return False
            return ((qx - cx) / rx) ** 2 + ((qy - cy) / ry) ** 2 <= 1.0
        pts = sample_ellipse_points((cx, cy), (rx, ry), num_samples=72)
        return _polyline_intersects_box(pts, box, closed=True)

    if isinstance(data, PolygonData):
        verts = np.asarray(data.vertices, dtype=np.float64)
        if _polyline_intersects_box(verts, box, closed=True):
            return True
        if _is_fill_visible(data):
            # Check if any box corner lies inside polygon (concave-safe!)
            corners = (
                (box[0], box[1]),
                (box[2], box[1]),
                (box[2], box[3]),
                (box[0], box[3]),
            )
            return any(point_in_polygon(cx, cy, verts) for cx, cy in corners)
        return False

    if isinstance(data, ImageData):
        return bbox_intersects(box, b)

    return True


def is_non_collinear_polygon(points: Sequence[Point2D], eps: float = 1e-9) -> bool:
    """Return True if at least 3 points with non-zero signed area."""
    if len(points) < 3:
        return False
    area2 = 0.0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1
    return abs(area2) > eps


def extract_edit_handles(data: PrimitiveData) -> List[HandleRef]:
    """Extract temporary edit handles (entity_id, role, index, world_pos)."""
    eid = data.id
    if isinstance(data, RectangleData):
        x, y = float(data.pos[0]), float(data.pos[1])
        w, h = float(data.size[0]), float(data.size[1])
        return [
            HandleRef(eid, "corner", 0, (x, y), "nesw"),
            HandleRef(eid, "edge", 0, (x + w / 2, y), "ns"),
            HandleRef(eid, "corner", 1, (x + w, y), "nwse"),
            HandleRef(eid, "edge", 1, (x + w, y + h / 2), "ew"),
            HandleRef(eid, "corner", 2, (x + w, y + h), "nesw"),
            HandleRef(eid, "edge", 2, (x + w / 2, y + h), "ns"),
            HandleRef(eid, "corner", 3, (x, y + h), "nwse"),
            HandleRef(eid, "edge", 3, (x, y + h / 2), "ew"),
        ]
    if isinstance(data, CircleData):
        cx, cy = float(data.center[0]), float(data.center[1])
        r = data.radius if isinstance(data.radius, tuple) else (data.radius, data.radius)
        rx, ry = float(r[0]), float(r[1])
        if data.is_circle:
            return [
                HandleRef(eid, "center", 0, (cx, cy), "move"),
                HandleRef(eid, "radius", 0, (cx + rx, cy), "ew"),
            ]
        return [
            HandleRef(eid, "center", 0, (cx, cy), "move"),
            HandleRef(eid, "radius_x", 0, (cx + rx, cy), "ew"),
            HandleRef(eid, "radius_y", 1, (cx, cy + ry), "ns"),
        ]
    if isinstance(data, LineData):
        return [
            HandleRef(eid, "vertex", i, (float(p[0]), float(p[1])), "move")
            for i, p in enumerate(data.points)
        ]
    if isinstance(data, BezierData):
        return [
            HandleRef(eid, "control", i, (float(p[0]), float(p[1])), "move")
            for i, p in enumerate(data.control_points)
        ]
    if isinstance(data, PolygonData):
        return [
            HandleRef(eid, "vertex", i, (float(p[0]), float(p[1])), "move")
            for i, p in enumerate(data.vertices)
        ]
    return []


def apply_handle_drag(
    original: PrimitiveData,
    handle: HandleRef,
    new_world_pos: Point2D,
    min_size: float = 1e-4,
) -> PrimitiveData:
    """Compute updated primitive geometry from original snapshot + dragged handle."""
    import copy
    updated = copy.deepcopy(original)
    nx, ny = float(new_world_pos[0]), float(new_world_pos[1])

    if isinstance(updated, RectangleData):
        x, y = float(original.pos[0]), float(original.pos[1])
        w, h = float(original.size[0]), float(original.size[1])
        x0, x1, y0, y1 = x, x + w, y, y + h
        if handle.role == "corner":
            # Fix opposite corner
            if handle.index == 0:
                x0, y0 = min(nx, x1 - min_size), min(ny, y1 - min_size)
            elif handle.index == 1:
                x1, y0 = max(nx, x0 + min_size), min(ny, y1 - min_size)
            elif handle.index == 2:
                x1, y1 = max(nx, x0 + min_size), max(ny, y0 + min_size)
            elif handle.index == 3:
                x0, y1 = min(nx, x1 - min_size), max(ny, y0 + min_size)
        elif handle.role == "edge":
            if handle.index == 0:
                y0 = min(ny, y1 - min_size)
            elif handle.index == 1:
                x1 = max(nx, x0 + min_size)
            elif handle.index == 2:
                y1 = max(ny, y0 + min_size)
            elif handle.index == 3:
                x0 = min(nx, x1 - min_size)
        updated.pos = (x0, y0)
        updated.size = (x1 - x0, y1 - y0)
    elif isinstance(updated, CircleData):
        cx, cy = float(original.center[0]), float(original.center[1])
        r = original.radius if isinstance(original.radius, tuple) else (original.radius, original.radius)
        rx, ry = float(r[0]), float(r[1])
        if handle.role == "center":
            updated.center = (nx, ny)
        elif handle.role == "radius":
            nr = max(min_size, math.hypot(nx - cx, ny - cy))
            updated.radius = (nr, nr)
        elif handle.role == "radius_x":
            updated.radius = (max(min_size, abs(nx - cx)), ry)
        elif handle.role == "radius_y":
            updated.radius = (rx, max(min_size, abs(ny - cy)))
    elif isinstance(updated, LineData):
        pts = np.asarray(original.points, dtype=np.float64).copy()
        if 0 <= handle.index < len(pts):
            pts[handle.index] = [nx, ny]
        updated.points = pts
    elif isinstance(updated, BezierData):
        pts = np.asarray(original.control_points, dtype=np.float64).copy()
        if 0 <= handle.index < len(pts):
            pts[handle.index] = [nx, ny]
        updated.control_points = pts
    elif isinstance(updated, PolygonData):
        pts = np.asarray(original.vertices, dtype=np.float64).copy()
        if 0 <= handle.index < len(pts):
            pts[handle.index] = [nx, ny]
        updated.vertices = pts
    return updated


def translate_primitive_data(original: PrimitiveData, dx: float, dy: float) -> PrimitiveData:
    """Return a translated copy of primitive data without mutating the original."""
    import copy
    updated = copy.deepcopy(original)
    if isinstance(updated, PointData):
        updated.x = float(original.x) + dx
        updated.y = float(original.y) + dy
    elif isinstance(updated, RectangleData):
        updated.pos = (float(original.pos[0]) + dx, float(original.pos[1]) + dy)
    elif isinstance(updated, (CircleData, ArcData)):
        updated.center = (float(original.center[0]) + dx, float(original.center[1]) + dy)
    elif isinstance(updated, LineData):
        updated.points = np.asarray(original.points, dtype=np.float64) + np.array([dx, dy], dtype=np.float64)
    elif isinstance(updated, BezierData):
        updated.control_points = np.asarray(original.control_points, dtype=np.float64) + np.array([dx, dy], dtype=np.float64)
    elif isinstance(updated, PolygonData):
        updated.vertices = np.asarray(original.vertices, dtype=np.float64) + np.array([dx, dy], dtype=np.float64)
    elif isinstance(updated, MarkersData):
        updated.positions = np.asarray(original.positions, dtype=np.float64) + np.array([dx, dy], dtype=np.float64)
    elif isinstance(updated, ImageData):
        updated.pos = (float(original.pos[0]) + dx, float(original.pos[1]) + dy)
    return updated
