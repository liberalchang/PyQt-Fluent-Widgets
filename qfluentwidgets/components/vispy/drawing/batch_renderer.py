# coding:utf-8
"""Batched 2D OpenGL renderer with strict per-layer painter's order.

Design guarantees (§5.1, §5.2, §6.3, §6.5, §9.3):
- Strictly disables depth testing on ALL 2D drawing visuals so painter's order
  (layer zorder -> per-layer entity order) and translucent blending always match
  the model and picking order without touching any Vispy 3D component.
- Preserves exact per-layer entity order across fills, strokes of ANY width,
  markers of ANY symbol, and registered external visuals (e.g. ``ImageEntry``):
  - Consecutive vector entities (fills + stroke ribbons triangulated in screen-
    pixel width via miter-clamped quads) merge into ONE ``visuals.Mesh`` run so
    triangle index order enforces strict painter's order with zero double-alpha
    corner overlap and ~1 draw call for 1,000 mixed shapes.
  - Consecutive ``PointData`` / ``MarkersData`` sharing ``(symbol, edge_width)``
    merge into ONE ``visuals.Markers`` run at their exact layer slot, preserving
    ``MarkersData.symbol`` (including matplotlib shorthand like ``'d'``).
  - Registered external visuals (e.g. ``ImageData``) receive the exact next
    ``order`` slot between runs.
- Tracks ``entity_id -> (run_idx, vertex/marker slice)`` so dragging 20 of
  1,000 objects performs ONLY in-place numpy slice updates + targeted GPU
  upload (no visual destruction/recreation, no full scene-graph rebuild).
- Applies a float64 local rendering origin offset (``set_origin`` /
  ``get_origin``) before casting GPU vertex buffers to ``float32``, while
  keeping document geometry, commits, and picking in full ``float64`` world
  coordinates.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    from vispy.scene import visuals
    VISPY_AVAILABLE = True
except ImportError:  # pragma: no cover
    visuals = None  # type: ignore[assignment]
    VISPY_AVAILABLE = False

from .data_models import (
    ArcData,
    BezierData,
    CircleData,
    LineData,
    MarkersData,
    PointData,
    PolygonData,
    PrimitiveData,
    RectangleData,
)
from .geometry import sample_arc_points, sample_bezier_points, sample_ellipse_points

# Order stride per layer (overlays sit at >= 10_000_000; grid at -10_000_000).
LAYER_ORDER_STRIDE = 10_000

_MARKER_SYMBOL_ALIASES: Dict[str, str] = {
    "d": "diamond",
    "D": "diamond",
    "p": "pentagon",
    "circle": "disc",
    "dot": "disc",
    ".": "disc",
}

_VALID_VISPY_SYMBOLS = {
    "disc", "arrow", "ring", "clobber", "square", "x", "diamond",
    "vbar", "hbar", "cross", "tailed_arrow", "triangle_up", "triangle_down",
    "star", "cross_lines", "o", "+", "++", "s", "-", "|", "->", ">", "^", "v", "*",
}


def normalize_marker_symbol(symbol: Optional[str]) -> str:
    """Map user/matplotlib marker symbols to valid Vispy marker names."""
    if not symbol:
        return "disc"
    sym = str(symbol).strip()
    sym = _MARKER_SYMBOL_ALIASES.get(sym, sym)
    if sym in _VALID_VISPY_SYMBOLS:
        return sym
    return "disc"


def apply_2d_painter_gl_state(visual: Any, order: int = 0) -> None:
    """Configure a 2D Vispy visual for strict painter's-order alpha blending."""
    if visual is None:
        return
    try:
        visual.order = int(order)
    except Exception:
        pass
    try:
        visual.set_gl_state(
            preset="translucent",
            depth_test=False,
            depth_mask=False,
            blend=True,
            blend_func=("src_alpha", "one_minus_src_alpha"),
        )
    except Exception:
        try:
            visual.set_gl_state(depth_test=False, depth_mask=False, blend=True)
        except Exception:
            pass


def _rgba_tuple(color: Any, default=(1.0, 1.0, 1.0, 1.0)) -> Tuple[float, float, float, float]:
    if color is None:
        return default
    arr = tuple(float(c) for c in color)
    if len(arr) == 3:
        return (arr[0], arr[1], arr[2], 1.0)
    return (arr[0], arr[1], arr[2], arr[3])


def _triangulate_polygon(verts: np.ndarray) -> np.ndarray:
    """Triangulate a simple polygon; returns (T, 3) uint32."""
    n = len(verts)
    if n < 3:
        return np.zeros((0, 3), dtype=np.uint32)
    if n == 3:
        return np.array([[0, 1, 2]], dtype=np.uint32)
    if n == 4:
        # Check convexity quickly for fast quad path
        e = np.roll(verts, -1, axis=0) - verts
        cross = e[:, 0] * np.roll(e, -1, axis=0)[:, 1] - e[:, 1] * np.roll(e, -1, axis=0)[:, 0]
        if np.all(cross >= -1e-12) or np.all(cross <= 1e-12):
            return np.array([[0, 1, 2], [0, 2, 3]], dtype=np.uint32)
    try:
        from vispy.geometry.triangulation import Triangulation
        tri = Triangulation(
            verts.astype(np.float64),
            np.array([[i, (i + 1) % n] for i in range(n)], dtype=np.uint32),
        )
        tri.triangulate()
        if tri.tris is not None and len(tri.tris) > 0:
            return np.asarray(tri.tris, dtype=np.uint32)
    except Exception:
        pass
    faces = np.empty((n - 2, 3), dtype=np.uint32)
    for i in range(n - 2):
        faces[i] = (0, i + 1, i + 2)
    return faces


def _polyline_to_ribbon_mesh(
    pts: np.ndarray,
    width_px: float,
    wpp_x: float,
    wpp_y: float,
    closed: bool = False,
) -> Tuple[np.ndarray, np.ndarray]:
    """Convert a float64 polyline/ring into a miter-clamped triangle ribbon.

    Returns ``(verts_float64, faces_uint32)`` with zero double-alpha overlap
    at interior corners and exact screen-pixel stroke thickness.
    """
    n = len(pts)
    if n < 2:
        return (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32))

    half_px = max(1.0, float(width_px)) * 0.5
    wx = max(1e-12, float(wpp_x))
    wy = max(1e-12, float(wpp_y))

    # Fast path for single 2-point segment (very common for lines/paths)
    if n == 2 and not closed:
        dx = (float(pts[1, 0]) - float(pts[0, 0])) / wx
        dy = (float(pts[1, 1]) - float(pts[0, 1])) / wy
        seg_len = (dx * dx + dy * dy) ** 0.5
        if seg_len < 1e-12:
            return (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32))
        ox = (-dy / seg_len) * half_px * wx
        oy = (dx / seg_len) * half_px * wy
        p0x, p0y = float(pts[0, 0]), float(pts[0, 1])
        p1x, p1y = float(pts[1, 0]), float(pts[1, 1])
        verts = np.array(
            [
                [p0x - ox, p0y - oy],
                [p0x + ox, p0y + oy],
                [p1x + ox, p1y + oy],
                [p1x - ox, p1y - oy],
            ],
            dtype=np.float64,
        )
        faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.uint32)
        return (verts, faces)

    # Filter consecutive duplicate points to keep normals well-defined
    pts_s = np.empty((n, 2), dtype=np.float64)
    pts_s[:, 0] = pts[:, 0] / wx
    pts_s[:, 1] = pts[:, 1] / wy
    if closed:
        diffs = np.linalg.norm(np.roll(pts_s, -1, axis=0) - pts_s, axis=1)
        keep = diffs > 1e-9
        if np.count_nonzero(keep) < 3:
            return (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32))
        if not np.all(keep):
            pts = pts[keep]
            pts_s = pts_s[keep]
            n = len(pts)
        seg_vec = np.roll(pts_s, -1, axis=0) - pts_s
        seg_len = np.linalg.norm(seg_vec, axis=1, keepdims=True)
        seg_dir = seg_vec / np.maximum(seg_len, 1e-12)
        seg_nrm = np.column_stack([-seg_dir[:, 1], seg_dir[:, 0]])
        prev_nrm = np.roll(seg_nrm, 1, axis=0)
        miter = prev_nrm + seg_nrm
        miter_len = np.linalg.norm(miter, axis=1, keepdims=True)
        bad = (miter_len[:, 0] < 1e-6)
        miter_unit = np.where(bad[:, None], seg_nrm, miter / np.maximum(miter_len, 1e-12))
        denom = np.sum(miter_unit * seg_nrm, axis=1, keepdims=True)
        scale = np.clip(half_px / np.where(np.abs(denom) < 0.25, 0.25, denom), -half_px * 2.5, half_px * 2.5)
        offset_s = miter_unit * scale
        offset_w = np.empty_like(offset_s)
        offset_w[:, 0] = offset_s[:, 0] * wx
        offset_w[:, 1] = offset_s[:, 1] * wy
        verts = np.empty((2 * n, 2), dtype=np.float64)
        verts[0::2] = pts - offset_w
        verts[1::2] = pts + offset_w
        idx = np.arange(n, dtype=np.uint32)
        nxt = (idx + 1) % n
        faces = np.empty((2 * n, 3), dtype=np.uint32)
        faces[0::2, 0] = 2 * idx
        faces[0::2, 1] = 2 * idx + 1
        faces[0::2, 2] = 2 * nxt + 1
        faces[1::2, 0] = 2 * idx
        faces[1::2, 1] = 2 * nxt + 1
        faces[1::2, 2] = 2 * nxt
        return (verts, faces)

    # Open polyline (n >= 3)
    diffs = np.linalg.norm(pts_s[1:] - pts_s[:-1], axis=1)
    keep = np.concatenate(([True], diffs > 1e-9))
    if np.count_nonzero(keep) < 2:
        return (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32))
    if not np.all(keep):
        pts = pts[keep]
        pts_s = pts_s[keep]
        n = len(pts)
        if n == 2:
            return _polyline_to_ribbon_mesh(pts, width_px, wx, wy, closed=False)

    seg_vec = pts_s[1:] - pts_s[:-1]
    seg_len = np.linalg.norm(seg_vec, axis=1, keepdims=True)
    seg_dir = seg_vec / np.maximum(seg_len, 1e-12)
    seg_nrm = np.column_stack([-seg_dir[:, 1], seg_dir[:, 0]])

    offset_s = np.empty((n, 2), dtype=np.float64)
    offset_s[0] = seg_nrm[0] * half_px
    offset_s[-1] = seg_nrm[-1] * half_px
    prev_n = seg_nrm[:-1]
    next_n = seg_nrm[1:]
    miter = prev_n + next_n
    mlen = np.linalg.norm(miter, axis=1, keepdims=True)
    bad = mlen[:, 0] < 1e-6
    munit = np.where(bad[:, None], next_n, miter / np.maximum(mlen, 1e-12))
    denom = np.sum(munit * next_n, axis=1, keepdims=True)
    scale = np.clip(half_px / np.where(np.abs(denom) < 0.25, 0.25, denom), -half_px * 2.5, half_px * 2.5)
    offset_s[1:-1] = munit * scale

    offset_w = np.empty_like(offset_s)
    offset_w[:, 0] = offset_s[:, 0] * wx
    offset_w[:, 1] = offset_s[:, 1] * wy
    verts = np.empty((2 * n, 2), dtype=np.float64)
    verts[0::2] = pts - offset_w
    verts[1::2] = pts + offset_w

    idx = np.arange(n - 1, dtype=np.uint32)
    faces = np.empty((2 * (n - 1), 3), dtype=np.uint32)
    faces[0::2, 0] = 2 * idx
    faces[0::2, 1] = 2 * idx + 1
    faces[0::2, 2] = 2 * idx + 3
    faces[1::2, 0] = 2 * idx
    faces[1::2, 1] = 2 * idx + 3
    faces[1::2, 2] = 2 * idx + 2
    return (verts, faces)


def _extract_fill_geometry(data: PrimitiveData) -> Tuple[np.ndarray, np.ndarray, Tuple[float, float, float, float]]:
    """Return ``(verts_f64, faces_u32, fill_rgba)`` for filled closed shapes."""
    st = data.style
    if st is None or not getattr(st, "filled", False):
        return (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32), (0, 0, 0, 0))
    rgba = _rgba_tuple(st.fillColor)
    if rgba[3] <= 1e-5:
        return (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32), rgba)

    if isinstance(data, RectangleData):
        x, y = float(data.pos[0]), float(data.pos[1])
        w, h = float(data.size[0]), float(data.size[1])
        verts = np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], dtype=np.float64)
        faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.uint32)
        return (verts, faces, rgba)
    if isinstance(data, CircleData):
        r = data.radius if isinstance(data.radius, tuple) else (data.radius, data.radius)
        ring = sample_ellipse_points(data.center, (float(r[0]), float(r[1])), num_samples=48)[:-1]
        cx, cy = float(data.center[0]), float(data.center[1])
        verts = np.vstack([np.array([[cx, cy]], dtype=np.float64), ring])
        n = len(ring)
        faces = np.array([[0, 1 + i, 1 + (i + 1) % n] for i in range(n)], dtype=np.uint32)
        return (verts, faces, rgba)
    if isinstance(data, PolygonData):
        verts = np.asarray(data.vertices, dtype=np.float64)
        faces = _triangulate_polygon(verts)
        return (verts, faces, rgba)
    return (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32), rgba)


def _extract_stroke_ribbon(
    data: PrimitiveData, wpp_x: float, wpp_y: float
) -> Tuple[np.ndarray, np.ndarray, Tuple[float, float, float, float]]:
    """Return ``(verts_f64, faces_u32, stroke_rgba)`` for lines and borders."""
    st = data.style
    if st is None:
        return (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32), (1, 1, 1, 1))

    empty = (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32), (0, 0, 0, 0))
    if isinstance(data, LineData):
        rgba = _rgba_tuple(st.lineColor)
        w = float(st.lineWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return empty
        v, f = _polyline_to_ribbon_mesh(np.asarray(data.points, dtype=np.float64), w, wpp_x, wpp_y, closed=False)
        return (v, f, rgba)
    if isinstance(data, BezierData):
        rgba = _rgba_tuple(st.lineColor)
        w = float(st.lineWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return empty
        v, f = _polyline_to_ribbon_mesh(sample_bezier_points(data), w, wpp_x, wpp_y, closed=False)
        return (v, f, rgba)
    if isinstance(data, ArcData):
        rgba = _rgba_tuple(st.lineColor)
        w = float(st.lineWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return empty
        v, f = _polyline_to_ribbon_mesh(sample_arc_points(data), w, wpp_x, wpp_y, closed=False)
        return (v, f, rgba)
    if isinstance(data, RectangleData):
        if not getattr(st, "showBorder", True):
            return empty
        rgba = _rgba_tuple(st.borderColor)
        w = float(st.borderWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return empty
        x, y = float(data.pos[0]), float(data.pos[1])
        sw, sh = float(data.size[0]), float(data.size[1])
        corners = np.array([[x, y], [x + sw, y], [x + sw, y + sh], [x, y + sh]], dtype=np.float64)
        v, f = _polyline_to_ribbon_mesh(corners, w, wpp_x, wpp_y, closed=True)
        return (v, f, rgba)
    if isinstance(data, CircleData):
        if not getattr(st, "showBorder", True):
            return empty
        rgba = _rgba_tuple(st.borderColor)
        w = float(st.borderWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return empty
        r = data.radius if isinstance(data.radius, tuple) else (data.radius, data.radius)
        ring = sample_ellipse_points(data.center, (float(r[0]), float(r[1])), num_samples=48)[:-1]
        v, f = _polyline_to_ribbon_mesh(ring, w, wpp_x, wpp_y, closed=True)
        return (v, f, rgba)
    if isinstance(data, PolygonData):
        if not getattr(st, "showBorder", True):
            return empty
        rgba = _rgba_tuple(st.borderColor)
        w = float(st.borderWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return empty
        v, f = _polyline_to_ribbon_mesh(np.asarray(data.vertices, dtype=np.float64), w, wpp_x, wpp_y, closed=True)
        return (v, f, rgba)
    return empty


def _extract_entity_mesh(
    data: PrimitiveData, wpp_x: float, wpp_y: float
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Optional[Tuple[int, int]], Optional[Tuple[int, int]]]:
    """Return ``(verts_f64, colors_f32, faces_u32, fill_sub_slice, stroke_sub_slice)``."""
    v_parts: List[np.ndarray] = []
    c_parts: List[np.ndarray] = []
    f_parts: List[np.ndarray] = []
    cursor = 0
    fill_sub: Optional[Tuple[int, int]] = None
    stroke_sub: Optional[Tuple[int, int]] = None

    fv, ff, frgba = _extract_fill_geometry(data)
    if len(fv) > 0 and len(ff) > 0:
        nv = len(fv)
        v_parts.append(fv)
        c_parts.append(np.repeat(np.array([frgba], dtype=np.float32), nv, axis=0))
        f_parts.append(ff + cursor)
        fill_sub = (cursor, cursor + nv)
        cursor += nv

    sv, sf, srgba = _extract_stroke_ribbon(data, wpp_x, wpp_y)
    if len(sv) > 0 and len(sf) > 0:
        nv = len(sv)
        v_parts.append(sv)
        c_parts.append(np.repeat(np.array([srgba], dtype=np.float32), nv, axis=0))
        f_parts.append(sf + cursor)
        stroke_sub = (cursor, cursor + nv)
        cursor += nv

    if not v_parts:
        return (
            np.zeros((0, 2), dtype=np.float64),
            np.zeros((0, 4), dtype=np.float32),
            np.zeros((0, 3), dtype=np.uint32),
            None,
            None,
        )
    return (
        np.vstack(v_parts),
        np.vstack(c_parts),
        np.vstack(f_parts).astype(np.uint32),
        fill_sub,
        stroke_sub,
    )


class BatchedPrimitiveProxy:
    """Lightweight VisualEntry-compatible proxy backed by Batched2DRenderer slices."""

    def __init__(self, renderer: "Batched2DRenderer", entity_id: str, data: PrimitiveData, layer_id: str):
        self._renderer = renderer
        self.visual_id = entity_id
        self.layer_id = layer_id
        self.visible = bool(data.visible)
        self.visual = None
        self.fill_color = _rgba_tuple(data.style.fillColor)
        self.border_color = _rgba_tuple(data.style.borderColor)
        self.color = _rgba_tuple(data.style.lineColor)
        self.width = float(data.style.lineWidth)
        self.symbol = normalize_marker_symbol(getattr(data, "symbol", "disc")) if isinstance(data, MarkersData) else "disc"
        self._sync_attrs(data)

    def _sync_attrs(self, data: PrimitiveData) -> None:
        st = data.style
        self.fill_color = _rgba_tuple(st.fillColor)
        self.border_color = _rgba_tuple(st.borderColor)
        self.color = _rgba_tuple(st.lineColor)
        self.width = float(st.lineWidth)
        if isinstance(data, MarkersData):
            self.symbol = normalize_marker_symbol(data.symbol)

    def set_visible(self, visible: bool) -> None:
        self.visible = bool(visible)
        self._renderer.set_entity_visible(self.visual_id, self.visible)

    def update_data(self, **kwargs) -> None:
        if "fill_color" in kwargs:
            self.fill_color = _rgba_tuple(kwargs["fill_color"])
        if "border_color" in kwargs:
            self.border_color = _rgba_tuple(kwargs["border_color"])
        if "color" in kwargs:
            self.color = _rgba_tuple(kwargs["color"])
        if "width" in kwargs:
            self.width = float(kwargs["width"])
        if "symbol" in kwargs:
            self.symbol = normalize_marker_symbol(kwargs["symbol"])
        self._renderer.apply_proxy_update(self.visual_id, kwargs)

    def destroy(self) -> None:
        self._renderer.remove_entity(self.visual_id)


@dataclass
class _EntitySlice:
    layer_id: str
    data: PrimitiveData
    visible: bool
    is_external: bool = False
    external_visual: Any = None
    # Ordered run index & buffer slice
    run_idx: int = -1
    run_kind: str = ""  # "mesh" | "marker" | "external"
    v_slice: Optional[Tuple[int, int]] = None
    fill_sub: Optional[Tuple[int, int]] = None
    stroke_sub: Optional[Tuple[int, int]] = None
    m_slice: Optional[Tuple[int, int]] = None


class _MeshRun:
    __slots__ = ("visual", "verts_f32", "colors_f32", "faces_u32", "dirty", "order")

    def __init__(self, visual: Any, verts_f32: np.ndarray, colors_f32: np.ndarray, faces_u32: np.ndarray, order: int):
        self.visual = visual
        self.verts_f32 = verts_f32
        self.colors_f32 = colors_f32
        self.faces_u32 = faces_u32
        self.dirty = False
        self.order = order

    def flush(self) -> None:
        if self.dirty and self.visual is not None:
            self.visual.set_data(
                vertices=self.verts_f32,
                faces=self.faces_u32,
                vertex_colors=self.colors_f32,
            )
            self.dirty = False

    def destroy(self) -> None:
        if self.visual is not None:
            self.visual.parent = None
            self.visual = None


class _MarkerRun:
    __slots__ = ("visual", "symbol", "edge_width", "pos_f32", "face_f32", "edge_f32", "sizes_f32", "dirty", "order")

    def __init__(
        self,
        visual: Any,
        symbol: str,
        edge_width: float,
        pos_f32: np.ndarray,
        face_f32: np.ndarray,
        edge_f32: np.ndarray,
        sizes_f32: np.ndarray,
        order: int,
    ):
        self.visual = visual
        self.symbol = symbol
        self.edge_width = edge_width
        self.pos_f32 = pos_f32
        self.face_f32 = face_f32
        self.edge_f32 = edge_f32
        self.sizes_f32 = sizes_f32
        self.dirty = False
        self.order = order

    def flush(self) -> None:
        if self.dirty and self.visual is not None:
            self.visual.set_data(
                pos=self.pos_f32,
                face_color=self.face_f32,
                edge_color=self.edge_f32,
                edge_width=self.edge_width,
                size=self.sizes_f32,
                symbol=self.symbol,
            )
            self.dirty = False

    def destroy(self) -> None:
        if self.visual is not None:
            self.visual.parent = None
            self.visual = None


class _LayerBatch:
    """Per-layer ordered run container enforcing strict entity painter's order."""

    def __init__(self, parent_scene: Any, layer_id: str, zorder: int):
        self.parent_scene = parent_scene
        self.layer_id = layer_id
        self.zorder = int(zorder)
        self.entities: List[str] = []
        self.visible: bool = True
        self.runs: List[Any] = []  # _MeshRun | _MarkerRun | ("external", visual, order)
        self.has_strokes: bool = False
        self.needs_rebuild: bool = False

    def set_zorder(self, zorder: int) -> None:
        self.zorder = int(zorder)
        base = self.zorder * LAYER_ORDER_STRIDE
        for idx, run in enumerate(self.runs):
            order = base + idx
            if isinstance(run, (_MeshRun, _MarkerRun)):
                run.order = order
                apply_2d_painter_gl_state(run.visual, order=order)
            elif isinstance(run, tuple) and run[0] == "external":
                apply_2d_painter_gl_state(run[1], order=order)

    def set_visible(self, visible: bool) -> None:
        self.visible = bool(visible)
        for run in self.runs:
            if isinstance(run, (_MeshRun, _MarkerRun)):
                if run.visual is not None:
                    run.visual.visible = self.visible
            elif isinstance(run, tuple) and run[0] == "external" and run[1] is not None:
                run[1].visible = self.visible and bool(run[2])

    def destroy(self) -> None:
        for run in self.runs:
            if isinstance(run, (_MeshRun, _MarkerRun)):
                run.destroy()
        self.runs.clear()

    def flush_gpu(self) -> None:
        for run in self.runs:
            if isinstance(run, (_MeshRun, _MarkerRun)):
                run.flush()


class Batched2DRenderer:
    """Manages ordered batched Vispy 2D layer visuals with float64 local origin."""

    SUPPORTED_TYPES = (
        RectangleData,
        CircleData,
        PolygonData,
        LineData,
        BezierData,
        ArcData,
        PointData,
        MarkersData,
    )

    def __init__(self, parent_view: Any, coord_system: Any = None):
        self.parent_view = parent_view
        self.coord_system = coord_system
        self._batches: Dict[str, _LayerBatch] = {}
        self._entries: Dict[str, _EntitySlice] = {}
        self._proxies: Dict[str, BatchedPrimitiveProxy] = {}
        self._layer_zorders: Dict[str, int] = {}
        self._layer_visible: Dict[str, bool] = {}
        self._suspend_rebuild = False
        self._origin: Tuple[float, float] = (0.0, 0.0)
        self._last_wpp: Tuple[float, float] = (0.02, 0.02)

    def supports(self, data: PrimitiveData) -> bool:
        return isinstance(data, self.SUPPORTED_TYPES)

    # ---------- local rendering origin (float64 -> float32 GPU) ----------

    def set_origin(self, ox: float, oy: float) -> None:
        new_o = (float(ox), float(oy))
        if new_o == self._origin:
            return
        self._origin = new_o
        if self.coord_system is not None and hasattr(self.coord_system, "set_render_origin"):
            self.coord_system.set_render_origin(new_o[0], new_o[1])
        for lid in list(self._batches.keys()):
            self.rebuild_layer(lid)

    def get_origin(self) -> Tuple[float, float]:
        return self._origin

    def _to_local_f32(self, verts_f64: np.ndarray) -> np.ndarray:
        if len(verts_f64) == 0:
            return np.zeros((0, 2), dtype=np.float32)
        ox, oy = self._origin
        if ox != 0.0 or oy != 0.0:
            return (verts_f64 - np.array([ox, oy], dtype=np.float64)).astype(np.float32)
        return verts_f64.astype(np.float32)

    def _get_wpp(self) -> Tuple[float, float]:
        if self.coord_system is not None and hasattr(self.coord_system, "get_world_per_pixel"):
            return self.coord_system.get_world_per_pixel()
        return self._last_wpp

    def sync_camera_scale(self) -> None:
        """Rebuild stroke-containing layers when viewport scale changes noticeably."""
        if self._suspend_rebuild:
            return
        nw, nh = self._get_wpp()
        ow, oh = self._last_wpp
        if ow <= 0 or oh <= 0:
            return
        if abs(nw / ow - 1.0) > 0.03 or abs(nh / oh - 1.0) > 0.03:
            self._last_wpp = (nw, nh)
            for lid, batch in list(self._batches.items()):
                if batch.has_strokes:
                    self.rebuild_layer(lid)

    # ---------- layer & entity management ----------

    def set_layer_meta(self, layer_id: str, zorder: int, visible: bool = True) -> None:
        z = int(zorder)
        vis = bool(visible)
        self._layer_zorders[layer_id] = z
        self._layer_visible[layer_id] = vis
        batch = self._batches.get(layer_id)
        if batch is not None:
            if batch.zorder != z:
                batch.set_zorder(z)
            if batch.visible != vis:
                batch.set_visible(vis)

    def _get_batch(self, layer_id: str) -> _LayerBatch:
        batch = self._batches.get(layer_id)
        if batch is None:
            z = self._layer_zorders.get(layer_id, 0)
            batch = _LayerBatch(self.parent_view.scene, layer_id, z)
            batch.visible = self._layer_visible.get(layer_id, True)
            self._batches[layer_id] = batch
        return batch

    def add_entity(self, data: PrimitiveData, layer_id: str) -> BatchedPrimitiveProxy:
        eid = data.id
        if eid in self._entries:
            self.remove_entity(eid)
        batch = self._get_batch(layer_id)
        batch.entities.append(eid)
        self._entries[eid] = _EntitySlice(layer_id=layer_id, data=data, visible=bool(data.visible))
        proxy = BatchedPrimitiveProxy(self, eid, data, layer_id)
        self._proxies[eid] = proxy
        batch.needs_rebuild = True
        if not self._suspend_rebuild:
            self.rebuild_layer(layer_id)
        return proxy

    def register_external(self, entity_id: str, layer_id: str, visual: Any, visible: bool = True) -> None:
        """Register an external visual (e.g. ImageEntry) so it respects layer entity order."""
        if entity_id in self._entries:
            self.remove_entity(entity_id)
        batch = self._get_batch(layer_id)
        batch.entities.append(entity_id)
        self._entries[entity_id] = _EntitySlice(
            layer_id=layer_id,
            data=None,  # type: ignore[arg-type]
            visible=bool(visible),
            is_external=True,
            external_visual=visual,
        )
        batch.needs_rebuild = True
        if not self._suspend_rebuild:
            self.rebuild_layer(layer_id)

    def remove_entity(self, entity_id: str) -> None:
        ent = self._entries.pop(entity_id, None)
        self._proxies.pop(entity_id, None)
        if ent is None:
            return
        batch = self._batches.get(ent.layer_id)
        if batch is not None:
            if entity_id in batch.entities:
                batch.entities.remove(entity_id)
            batch.needs_rebuild = True
            if not self._suspend_rebuild:
                self.rebuild_layer(ent.layer_id)

    def remove_entities(self, entity_ids) -> None:
        """Batch-remove entities in O(N) per affected layer and rebuild each layer once."""
        by_layer: Dict[str, set] = {}
        for eid in entity_ids:
            ent = self._entries.pop(eid, None)
            self._proxies.pop(eid, None)
            if ent is not None:
                by_layer.setdefault(ent.layer_id, set()).add(eid)
        for lid, rm_set in by_layer.items():
            batch = self._batches.get(lid)
            if batch is None:
                continue
            batch.entities = [eid for eid in batch.entities if eid not in rm_set]
            batch.needs_rebuild = True
            if not self._suspend_rebuild:
                self.rebuild_layer(lid)

    def remove_layer(self, layer_id: str) -> None:
        batch = self._batches.pop(layer_id, None)
        if batch is not None:
            for eid in list(batch.entities):
                self._entries.pop(eid, None)
                self._proxies.pop(eid, None)
            batch.destroy()

    def clear(self) -> None:
        for batch in self._batches.values():
            batch.destroy()
        self._batches.clear()
        self._entries.clear()
        self._proxies.clear()

    def set_entity_visible(self, entity_id: str, visible: bool) -> None:
        ent = self._entries.get(entity_id)
        if ent is None or ent.visible == visible:
            return
        ent.visible = bool(visible)
        batch = self._batches.get(ent.layer_id)
        if batch is not None:
            batch.needs_rebuild = True
            if not self._suspend_rebuild:
                self.rebuild_layer(ent.layer_id)

    def set_layer_order(self, layer_id: str, ordered_ids: List[str]) -> None:
        batch = self._batches.get(layer_id)
        if batch is None:
            return
        kept = [eid for eid in ordered_ids if eid in self._entries]
        leftover = [eid for eid in batch.entities if eid not in kept]
        batch.entities = kept + leftover
        batch.needs_rebuild = True
        if not self._suspend_rebuild:
            self.rebuild_layer(layer_id)

    # ---------- fast O(k) slice updates ----------

    def apply_proxy_update(self, entity_id: str, kwargs: Dict[str, Any]) -> None:
        ent = self._entries.get(entity_id)
        if ent is None or ent.is_external:
            return
        d = ent.data
        rebuild_needed = False

        if "pos" in kwargs:
            if isinstance(d, RectangleData):
                d.pos = (float(kwargs["pos"][0]), float(kwargs["pos"][1]))
            elif isinstance(d, LineData):
                d.points = np.asarray(kwargs["pos"], dtype=np.float64)
            elif isinstance(d, PointData):
                p = np.asarray(kwargs["pos"], dtype=np.float64).reshape(-1, 2)
                d.x, d.y = float(p[0, 0]), float(p[0, 1])
            elif isinstance(d, MarkersData):
                d.positions = np.asarray(kwargs["pos"], dtype=np.float64)
        if "size" in kwargs and isinstance(d, RectangleData):
            d.size = (float(kwargs["size"][0]), float(kwargs["size"][1]))
        if "sizes" in kwargs and isinstance(d, MarkersData):
            d.sizes = np.asarray(kwargs["sizes"], dtype=np.float64)
            rebuild_needed = True
        if "symbol" in kwargs and isinstance(d, MarkersData):
            d.symbol = str(kwargs["symbol"])
            rebuild_needed = True
        if "center" in kwargs and isinstance(d, (CircleData, ArcData)):
            d.center = (float(kwargs["center"][0]), float(kwargs["center"][1]))
        if "radius" in kwargs and isinstance(d, (CircleData, ArcData)):
            d.radius = kwargs["radius"]
        if "control_points" in kwargs and isinstance(d, BezierData):
            d.control_points = np.asarray(kwargs["control_points"], dtype=np.float64)
        if "vertices" in kwargs and isinstance(d, PolygonData):
            d.vertices = np.asarray(kwargs["vertices"], dtype=np.float64)
        if "fill_color" in kwargs:
            d.style.fillColor = _rgba_tuple(kwargs["fill_color"])
        if "border_color" in kwargs:
            d.style.borderColor = _rgba_tuple(kwargs["border_color"])
        if "color" in kwargs:
            d.style.lineColor = _rgba_tuple(kwargs["color"])
        if "colors" in kwargs:
            d.style.fillColor = _rgba_tuple(kwargs["colors"])
        if "border_width" in kwargs:
            d.style.borderWidth = float(kwargs["border_width"])
            rebuild_needed = True
        if "width" in kwargs:
            d.style.lineWidth = float(kwargs["width"])
            rebuild_needed = True
        if "filled" in kwargs:
            d.style.filled = bool(kwargs["filled"])
            rebuild_needed = True
        if "show_border" in kwargs:
            d.style.showBorder = bool(kwargs["show_border"])
            rebuild_needed = True

        batch = self._batches.get(ent.layer_id)
        if batch is None:
            return
        if batch.needs_rebuild or rebuild_needed:
            self.rebuild_layer(ent.layer_id)
            return

        wpp_x, wpp_y = self._get_wpp()
        if not self._update_entity_slice(batch, ent, wpp_x, wpp_y):
            self.rebuild_layer(ent.layer_id)
        else:
            batch.flush_gpu()

    def _update_entity_slice(self, batch: _LayerBatch, ent: _EntitySlice, wpp_x: float, wpp_y: float) -> bool:
        if ent.is_external or ent.run_idx < 0 or ent.run_idx >= len(batch.runs):
            return False
        d = ent.data
        run = batch.runs[ent.run_idx]

        if ent.run_kind == "mesh" and isinstance(run, _MeshRun) and ent.v_slice is not None:
            v0, v1 = ent.v_slice
            verts_f64, cols_f32, _faces, fill_sub, stroke_sub = _extract_entity_mesh(d, wpp_x, wpp_y)
            if len(verts_f64) != (v1 - v0):
                return False
            run.verts_f32[v0:v1] = self._to_local_f32(verts_f64)
            run.colors_f32[v0:v1] = cols_f32
            ent.fill_sub = fill_sub
            ent.stroke_sub = stroke_sub
            run.dirty = True
            return True

        if ent.run_kind == "marker" and isinstance(run, _MarkerRun) and ent.m_slice is not None:
            m0, m1 = ent.m_slice
            if isinstance(d, PointData) and (m1 - m0) == 1:
                run.pos_f32[m0] = self._to_local_f32(np.array([[float(d.x), float(d.y)]], dtype=np.float64))[0]
                run.face_f32[m0] = np.asarray(_rgba_tuple(d.style.fillColor), dtype=np.float32)
                run.edge_f32[m0] = np.asarray(
                    _rgba_tuple(d.style.borderColor) if d.style.showBorder else (0, 0, 0, 0),
                    dtype=np.float32,
                )
                run.dirty = True
                return True
            if isinstance(d, MarkersData) and len(d.positions) == (m1 - m0):
                if normalize_marker_symbol(d.symbol) != run.symbol:
                    return False
                run.pos_f32[m0:m1] = self._to_local_f32(np.asarray(d.positions, dtype=np.float64))
                run.face_f32[m0:m1] = np.asarray(_rgba_tuple(d.style.fillColor), dtype=np.float32)
                run.edge_f32[m0:m1] = np.asarray(
                    _rgba_tuple(d.style.borderColor) if d.style.showBorder else (0, 0, 0, 0),
                    dtype=np.float32,
                )
                run.dirty = True
                return True
        return False

    def _update_entity_colors_only(self, batch: _LayerBatch, ent: _EntitySlice) -> bool:
        """Fast O(verts) in-place color buffer update without re-triangulating geometry."""
        if ent.is_external or ent.run_idx < 0 or ent.run_idx >= len(batch.runs):
            return False
        d = ent.data
        run = batch.runs[ent.run_idx]
        if ent.run_kind == "mesh" and isinstance(run, _MeshRun) and ent.v_slice is not None:
            v0, _v1 = ent.v_slice
            st = d.style
            if st is None:
                return False
            # If fill/border visibility toggled, topology changed -> caller must rebuild
            if isinstance(d, (RectangleData, CircleData, PolygonData)):
                want_fill = bool(getattr(st, "filled", False)) and _rgba_tuple(st.fillColor)[3] > 1e-5
                want_stroke = bool(getattr(st, "showBorder", True)) and float(st.borderWidth) > 0 and _rgba_tuple(st.borderColor)[3] > 1e-5
                if (ent.fill_sub is not None) != want_fill or (ent.stroke_sub is not None) != want_stroke:
                    return False
                if ent.fill_sub is not None:
                    f0, f1 = ent.fill_sub
                    run.colors_f32[v0 + f0:v0 + f1] = _rgba_tuple(st.fillColor)
                if ent.stroke_sub is not None:
                    s0, s1 = ent.stroke_sub
                    run.colors_f32[v0 + s0:v0 + s1] = _rgba_tuple(st.borderColor)
            elif isinstance(d, (LineData, BezierData, ArcData)):
                want_stroke = float(st.lineWidth) > 0 and _rgba_tuple(st.lineColor)[3] > 1e-5
                if (ent.stroke_sub is not None) != want_stroke:
                    return False
                if ent.stroke_sub is not None:
                    s0, s1 = ent.stroke_sub
                    run.colors_f32[v0 + s0:v0 + s1] = _rgba_tuple(st.lineColor)
            else:
                return False
            run.dirty = True
            return True
        if ent.run_kind == "marker" and isinstance(run, _MarkerRun) and ent.m_slice is not None:
            m0, m1 = ent.m_slice
            st = d.style
            if st is None:
                return False
            edge_w = float(st.borderWidth) if st.showBorder else 0.0
            if abs(edge_w - run.edge_width) > 1e-6:
                return False
            run.face_f32[m0:m1] = _rgba_tuple(st.fillColor)
            run.edge_f32[m0:m1] = _rgba_tuple(st.borderColor) if st.showBorder else (0.0, 0.0, 0.0, 0.0)
            run.dirty = True
            return True
        return False

    def batch_update_entities(self, updates: Dict[str, PrimitiveData], *, style_only: bool = False) -> None:
        """Update multiple entities in-place and upload each modified GPU buffer ONCE."""
        wpp_x, wpp_y = self._get_wpp()
        touched_batches = set()
        for eid, new_data in updates.items():
            ent = self._entries.get(eid)
            if ent is None or ent.is_external:
                continue
            prev_data = ent.data
            ent.data = new_data
            proxy = self._proxies.get(eid)
            if proxy is not None:
                proxy._sync_attrs(new_data)
            batch = self._batches.get(ent.layer_id)
            if batch is None:
                continue
            if batch.needs_rebuild:
                touched_batches.add(ent.layer_id)
                continue
            updated = False
            if style_only and prev_data is not None and prev_data.style is not None and new_data.style is not None:
                ps, ns = prev_data.style, new_data.style
                widths_same = (
                    abs(float(ps.lineWidth) - float(ns.lineWidth)) <= 1e-6
                    and abs(float(ps.borderWidth) - float(ns.borderWidth)) <= 1e-6
                    and bool(ps.filled) == bool(ns.filled)
                    and bool(ps.showBorder) == bool(ns.showBorder)
                    and abs(float(ps.pointSize) - float(ns.pointSize)) <= 1e-6
                )
                if widths_same:
                    updated = self._update_entity_colors_only(batch, ent)
            if not updated:
                if not style_only:
                    updated = self._update_entity_slice(batch, ent, wpp_x, wpp_y)
                if not updated:
                    batch.needs_rebuild = True
            touched_batches.add(ent.layer_id)
        for lid in touched_batches:
            batch = self._batches.get(lid)
            if batch is None:
                continue
            if batch.needs_rebuild:
                if not self._suspend_rebuild:
                    self.rebuild_layer(lid)
            elif not self._suspend_rebuild:
                batch.flush_gpu()

    def batch_update_drag_preview(self, updates: Dict[str, PrimitiveData]) -> None:
        """Update multiple entities in-place and upload each modified GPU buffer ONCE."""
        self.batch_update_entities(updates, style_only=False)

    # ---------- strict entity-order run builder ----------

    def rebuild_layer(self, layer_id: str) -> None:
        if not VISPY_AVAILABLE or self.parent_view is None:
            return
        batch = self._batches.get(layer_id)
        if batch is None:
            return
        batch.needs_rebuild = False
        wpp_x, wpp_y = self._get_wpp()
        self._last_wpp = (wpp_x, wpp_y)
        base_order = batch.zorder * LAYER_ORDER_STRIDE

        # Build run descriptors in strict document entity order
        # Each spec: ("mesh", verts_list, cols_list, faces_list, ent_slices)
        #          | ("marker", symbol, edge_w, pos_list, face_list, edge_list, size_list, ent_slices)
        #          | ("external", ent)
        specs: List[Any] = []
        has_strokes = False

        def _flush_mesh():
            return None

        for eid in batch.entities:
            ent = self._entries.get(eid)
            if ent is None:
                continue
            ent.run_idx = -1
            ent.run_kind = ""
            ent.v_slice = None
            ent.fill_sub = None
            ent.stroke_sub = None
            ent.m_slice = None
            if not ent.visible:
                if ent.is_external and ent.external_visual is not None:
                    ent.external_visual.visible = False
                continue

            if ent.is_external:
                if ent.external_visual is not None:
                    specs.append(("external", ent))
                continue

            d = ent.data
            if isinstance(d, (PointData, MarkersData)):
                if isinstance(d, PointData):
                    pos_f64 = np.array([[float(d.x), float(d.y)]], dtype=np.float64)
                    sz = np.array([max(float(d.style.pointSize), float(d.radius) * 2.0)], dtype=np.float32)
                    sym = "disc"
                else:
                    pos_f64 = np.asarray(d.positions, dtype=np.float64)
                    if np.isscalar(d.sizes):
                        sz = np.full((len(pos_f64),), float(d.sizes), dtype=np.float32)
                    else:
                        sz = np.asarray(d.sizes, dtype=np.float32)
                        if len(sz) != len(pos_f64):
                            sz = np.full((len(pos_f64),), float(sz[0]) if len(sz) else 6.0, dtype=np.float32)
                    sym = normalize_marker_symbol(getattr(d, "symbol", "disc"))
                if len(pos_f64) == 0:
                    continue
                edge_w = float(d.style.borderWidth) if d.style.showBorder else 0.0
                fc = np.repeat(np.array([_rgba_tuple(d.style.fillColor)], dtype=np.float32), len(pos_f64), axis=0)
                ec = np.repeat(
                    np.array([_rgba_tuple(d.style.borderColor) if d.style.showBorder else (0, 0, 0, 0)], dtype=np.float32),
                    len(pos_f64),
                    axis=0,
                )
                if (
                    specs
                    and specs[-1][0] == "marker"
                    and specs[-1][1] == sym
                    and abs(specs[-1][2] - edge_w) < 1e-6
                ):
                    cur_len = specs[-1][7]
                    specs[-1][3].append(pos_f64)
                    specs[-1][4].append(fc)
                    specs[-1][5].append(ec)
                    specs[-1][6].append(sz)
                    specs[-1][7] = cur_len + len(pos_f64)
                    specs[-1][8].append((ent, cur_len, cur_len + len(pos_f64)))
                else:
                    specs.append(["marker", sym, edge_w, [pos_f64], [fc], [ec], [sz], len(pos_f64), [(ent, 0, len(pos_f64))]])
                continue

            # Vector shape -> merged into contiguous Mesh run (fill first, then stroke ribbon)
            verts_f64, cols_f32, faces_u32, fill_sub, stroke_sub = _extract_entity_mesh(d, wpp_x, wpp_y)
            if len(verts_f64) == 0 or len(faces_u32) == 0:
                continue
            if stroke_sub is not None:
                has_strokes = True
            if specs and specs[-1][0] == "mesh":
                cur_v = specs[-1][4]
                specs[-1][1].append(verts_f64)
                specs[-1][2].append(cols_f32)
                specs[-1][3].append(faces_u32 + cur_v)
                specs[-1][4] = cur_v + len(verts_f64)
                specs[-1][5].append((ent, cur_v, cur_v + len(verts_f64), fill_sub, stroke_sub))
            else:
                specs.append(["mesh", [verts_f64], [cols_f32], [faces_u32], len(verts_f64), [(ent, 0, len(verts_f64), fill_sub, stroke_sub)]])

        batch.has_strokes = has_strokes

        # Reuse existing Visuals in-place when run type/symbol matches
        old_runs = batch.runs
        new_runs: List[Any] = []

        for ridx, spec in enumerate(specs):
            order = base_order + ridx
            kind = spec[0]
            reusable = old_runs[ridx] if ridx < len(old_runs) else None

            if kind == "mesh":
                verts_f32 = self._to_local_f32(np.vstack(spec[1]))
                cols_f32 = np.vstack(spec[2])
                faces_u32 = np.vstack(spec[3]).astype(np.uint32)
                if isinstance(reusable, _MeshRun) and reusable.visual is not None:
                    reusable.visual.set_data(vertices=verts_f32, faces=faces_u32, vertex_colors=cols_f32)
                    reusable.verts_f32 = verts_f32
                    reusable.colors_f32 = cols_f32
                    reusable.faces_u32 = faces_u32
                    reusable.dirty = False
                    reusable.order = order
                    run_obj = reusable
                else:
                    if isinstance(reusable, (_MeshRun, _MarkerRun)):
                        reusable.destroy()
                    vis = visuals.Mesh(
                        vertices=verts_f32,
                        faces=faces_u32,
                        vertex_colors=cols_f32,
                        parent=self.parent_view.scene,
                    )
                    run_obj = _MeshRun(vis, verts_f32, cols_f32, faces_u32, order)
                apply_2d_painter_gl_state(run_obj.visual, order=order)
                run_obj.visual.visible = batch.visible
                new_runs.append(run_obj)
                for ent, v0, v1, fsub, ssub in spec[5]:
                    ent.run_idx = ridx
                    ent.run_kind = "mesh"
                    ent.v_slice = (v0, v1)
                    ent.fill_sub = fsub
                    ent.stroke_sub = ssub

            elif kind == "marker":
                sym = spec[1]
                edge_w = spec[2]
                pos_f32 = self._to_local_f32(np.vstack(spec[3]))
                face_f32 = np.vstack(spec[4])
                edge_f32 = np.vstack(spec[5])
                sizes_f32 = np.concatenate(spec[6])
                if isinstance(reusable, _MarkerRun) and reusable.visual is not None:
                    reusable.visual.set_data(
                        pos=pos_f32,
                        face_color=face_f32,
                        edge_color=edge_f32,
                        edge_width=edge_w,
                        size=sizes_f32,
                        symbol=sym,
                    )
                    reusable.symbol = sym
                    reusable.edge_width = edge_w
                    reusable.pos_f32 = pos_f32
                    reusable.face_f32 = face_f32
                    reusable.edge_f32 = edge_f32
                    reusable.sizes_f32 = sizes_f32
                    reusable.dirty = False
                    reusable.order = order
                    run_obj = reusable
                else:
                    if isinstance(reusable, (_MeshRun, _MarkerRun)):
                        reusable.destroy()
                    vis = visuals.Markers(
                        pos=pos_f32,
                        face_color=face_f32,
                        edge_color=edge_f32,
                        edge_width=edge_w,
                        size=sizes_f32,
                        symbol=sym,
                        parent=self.parent_view.scene,
                    )
                    run_obj = _MarkerRun(vis, sym, edge_w, pos_f32, face_f32, edge_f32, sizes_f32, order)
                apply_2d_painter_gl_state(run_obj.visual, order=order)
                run_obj.visual.visible = batch.visible
                new_runs.append(run_obj)
                for ent, m0, m1 in spec[8]:
                    ent.run_idx = ridx
                    ent.run_kind = "marker"
                    ent.m_slice = (m0, m1)

            elif kind == "external":
                if isinstance(reusable, (_MeshRun, _MarkerRun)):
                    reusable.destroy()
                ent = spec[1]
                ev = ent.external_visual
                apply_2d_painter_gl_state(ev, order=order)
                ev.visible = batch.visible and ent.visible
                ent.run_idx = ridx
                ent.run_kind = "external"
                new_runs.append(("external", ev, ent.visible))

        # Destroy any excess old runs
        for ridx in range(len(specs), len(old_runs)):
            old_r = old_runs[ridx]
            if isinstance(old_r, (_MeshRun, _MarkerRun)):
                old_r.destroy()

        batch.runs = new_runs
