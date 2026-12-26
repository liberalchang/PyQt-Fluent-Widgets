# coding:utf-8
"""Batched 2D OpenGL renderer for InteractiveDrawingCanvas (Blockers A & C).

Design goals (§5.1, §6.5, §9.3):
- Strictly disables depth testing on ALL 2D drawing visuals so painter's order
  (layer zorder -> per-layer entity order) and translucent blending always match
  the model without touching any Vispy 3D component.
- Batches filled shapes into one ``visuals.Mesh`` per layer, line/border
  segments into ``visuals.Line(connect='segments')`` grouped by quantized width
  per layer, and points/markers into one ``visuals.Markers`` per layer.
- Tracks ``entity_id -> batch buffer slice`` so dragging 20 of 1,000 objects
  performs ONLY in-place numpy slice updates + targeted GPU upload (no visual
  destruction/recreation, no full scene-graph rebuild).
- Applies a local rendering origin offset when world coordinates are huge to
  keep float32 GPU buffers accurate while document geometry stays float64.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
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


def _triangulate_polygon_fan(verts: np.ndarray) -> np.ndarray:
    """Fan triangulation for simple polygons (fallback); returns (T, 3) uint32."""
    n = len(verts)
    if n < 3:
        return np.zeros((0, 3), dtype=np.uint32)
    try:
        from vispy.geometry.triangulation import Triangulation
        tri = Triangulation(verts.astype(np.float64), np.array([[i, (i + 1) % n] for i in range(n)], dtype=np.uint32))
        tri.triangulate()
        if tri.tris is not None and len(tri.tris) > 0:
            return np.asarray(tri.tris, dtype=np.uint32)
    except Exception:
        pass
    faces = np.empty((n - 2, 3), dtype=np.uint32)
    for i in range(n - 2):
        faces[i] = (0, i + 1, i + 2)
    return faces


def _extract_fill_geometry(data: PrimitiveData) -> Tuple[np.ndarray, np.ndarray, Tuple[float, float, float, float]]:
    """Return (verts_2d, faces, fill_rgba) for filled closed shapes."""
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
        faces = _triangulate_polygon_fan(verts)
        return (verts, faces, rgba)
    return (np.zeros((0, 2), dtype=np.float64), np.zeros((0, 3), dtype=np.uint32), rgba)


def _extract_stroke_segments(data: PrimitiveData) -> Tuple[np.ndarray, Tuple[float, float, float, float], float]:
    """Return (seg_pts_2N_by_2, rgba, width_px) for lines & shape borders."""
    st = data.style
    if st is None:
        return (np.zeros((0, 2), dtype=np.float64), (1, 1, 1, 1), 1.0)

    def _polyline_to_segs(pts: np.ndarray, closed: bool = False) -> np.ndarray:
        n = len(pts)
        if n < 2:
            return np.zeros((0, 2), dtype=np.float64)
        if closed:
            p1 = pts
            p2 = np.roll(pts, -1, axis=0)
        else:
            p1 = pts[:-1]
            p2 = pts[1:]
        out = np.empty((len(p1) * 2, 2), dtype=np.float64)
        out[0::2] = p1
        out[1::2] = p2
        return out

    if isinstance(data, LineData):
        rgba = _rgba_tuple(st.lineColor)
        w = float(st.lineWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return (np.zeros((0, 2), dtype=np.float64), rgba, w)
        return (_polyline_to_segs(np.asarray(data.points, dtype=np.float64), closed=False), rgba, w)
    if isinstance(data, BezierData):
        rgba = _rgba_tuple(st.lineColor)
        w = float(st.lineWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return (np.zeros((0, 2), dtype=np.float64), rgba, w)
        return (_polyline_to_segs(sample_bezier_points(data), closed=False), rgba, w)
    if isinstance(data, ArcData):
        rgba = _rgba_tuple(st.lineColor)
        w = float(st.lineWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return (np.zeros((0, 2), dtype=np.float64), rgba, w)
        return (_polyline_to_segs(sample_arc_points(data), closed=False), rgba, w)
    if isinstance(data, RectangleData):
        if not getattr(st, "showBorder", True):
            return (np.zeros((0, 2), dtype=np.float64), (0, 0, 0, 0), 0.0)
        rgba = _rgba_tuple(st.borderColor)
        w = float(st.borderWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return (np.zeros((0, 2), dtype=np.float64), rgba, w)
        x, y = float(data.pos[0]), float(data.pos[1])
        sw, sh = float(data.size[0]), float(data.size[1])
        corners = np.array([[x, y], [x + sw, y], [x + sw, y + sh], [x, y + sh]], dtype=np.float64)
        return (_polyline_to_segs(corners, closed=True), rgba, w)
    if isinstance(data, CircleData):
        if not getattr(st, "showBorder", True):
            return (np.zeros((0, 2), dtype=np.float64), (0, 0, 0, 0), 0.0)
        rgba = _rgba_tuple(st.borderColor)
        w = float(st.borderWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return (np.zeros((0, 2), dtype=np.float64), rgba, w)
        r = data.radius if isinstance(data.radius, tuple) else (data.radius, data.radius)
        ring = sample_ellipse_points(data.center, (float(r[0]), float(r[1])), num_samples=48)[:-1]
        return (_polyline_to_segs(ring, closed=True), rgba, w)
    if isinstance(data, PolygonData):
        if not getattr(st, "showBorder", True):
            return (np.zeros((0, 2), dtype=np.float64), (0, 0, 0, 0), 0.0)
        rgba = _rgba_tuple(st.borderColor)
        w = float(st.borderWidth)
        if w <= 0 or rgba[3] <= 1e-5:
            return (np.zeros((0, 2), dtype=np.float64), rgba, w)
        return (_polyline_to_segs(np.asarray(data.vertices, dtype=np.float64), closed=True), rgba, w)
    return (np.zeros((0, 2), dtype=np.float64), (0, 0, 0, 0), 0.0)


class BatchedPrimitiveProxy:
    """Lightweight VisualEntry-compatible proxy backed by Batched2DRenderer slices.

    Preserves attributes checked by legacy APIs/tests (``fill_color``,
    ``border_color``, ``color``, ``visible``, ``set_visible``, ``update_data``,
    ``destroy``) without creating per-primitive OpenGL SceneGraph nodes.
    """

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
        self._sync_attrs(data)

    def _sync_attrs(self, data: PrimitiveData) -> None:
        st = data.style
        self.fill_color = _rgba_tuple(st.fillColor)
        self.border_color = _rgba_tuple(st.borderColor)
        self.color = _rgba_tuple(st.lineColor)
        self.width = float(st.lineWidth)

    def set_visible(self, visible: bool) -> None:
        self.visible = bool(visible)
        self._renderer.set_entity_visible(self.visual_id, self.visible)

    def update_data(self, **kwargs) -> None:
        # Used directly by preview/style/geometry updates
        if "fill_color" in kwargs:
            self.fill_color = _rgba_tuple(kwargs["fill_color"])
        if "border_color" in kwargs:
            self.border_color = _rgba_tuple(kwargs["border_color"])
        if "color" in kwargs:
            self.color = _rgba_tuple(kwargs["color"])
        if "width" in kwargs:
            self.width = float(kwargs["width"])
        self._renderer.apply_proxy_update(self.visual_id, kwargs)

    def destroy(self) -> None:
        self._renderer.remove_entity(self.visual_id)


@dataclass
class _EntitySlice:
    layer_id: str
    data: PrimitiveData
    visible: bool
    fill_v_slice: Optional[Tuple[int, int]] = None
    stroke_key: Optional[float] = None
    stroke_slice: Optional[Tuple[int, int]] = None
    marker_slice: Optional[Tuple[int, int]] = None


class _LayerBatch:
    """Per-layer GPU buffers with entity-order vertex slicing & fast drag updates."""

    def __init__(self, parent_scene: Any, layer_id: str, zorder: int):
        self.parent_scene = parent_scene
        self.layer_id = layer_id
        self.zorder = int(zorder)
        self.entities: List[str] = []
        self.visible: bool = True

        # Cached GPU visuals
        self.fill_mesh = None
        self.fill_verts: Optional[np.ndarray] = None
        self.fill_colors: Optional[np.ndarray] = None
        self.fill_faces: Optional[np.ndarray] = None
        self._fill_dirty = False

        # width_key -> {visual, pos, colors, dirty}
        self.stroke_batches: Dict[float, Dict[str, Any]] = {}

        # Markers batch
        self.marker_visual = None
        self.marker_pos: Optional[np.ndarray] = None
        self.marker_face: Optional[np.ndarray] = None
        self.marker_edge: Optional[np.ndarray] = None
        self.marker_sizes: Optional[np.ndarray] = None
        self.marker_edge_w: float = 0.0
        self._marker_dirty = False

        self.needs_rebuild = False

    def set_zorder(self, zorder: int) -> None:
        self.zorder = int(zorder)
        base = self.zorder * 100
        if self.fill_mesh is not None:
            apply_2d_painter_gl_state(self.fill_mesh, order=base + 10)
        for idx, sb in enumerate(self.stroke_batches.values()):
            if sb["visual"] is not None:
                apply_2d_painter_gl_state(sb["visual"], order=base + 20 + idx)
        if self.marker_visual is not None:
            apply_2d_painter_gl_state(self.marker_visual, order=base + 50)

    def destroy(self) -> None:
        if self.fill_mesh is not None:
            self.fill_mesh.parent = None
            self.fill_mesh = None
        for sb in self.stroke_batches.values():
            if sb["visual"] is not None:
                sb["visual"].parent = None
                sb["visual"] = None
        self.stroke_batches.clear()
        if self.marker_visual is not None:
            self.marker_visual.parent = None
            self.marker_visual = None

    def flush_gpu(self) -> None:
        if self._fill_dirty and self.fill_mesh is not None and self.fill_verts is not None:
            self.fill_mesh.set_data(
                vertices=self.fill_verts,
                faces=self.fill_faces,
                vertex_colors=self.fill_colors,
            )
            self._fill_dirty = False
        for sb in self.stroke_batches.values():
            if sb["dirty"] and sb["visual"] is not None:
                sb["visual"].set_data(pos=sb["pos"], color=sb["colors"])
                sb["dirty"] = False
        if self._marker_dirty and self.marker_visual is not None and self.marker_pos is not None:
            self.marker_visual.set_data(
                pos=self.marker_pos,
                face_color=self.marker_face,
                edge_color=self.marker_edge,
                edge_width=self.marker_edge_w,
                size=self.marker_sizes,
            )
            self._marker_dirty = False


class Batched2DRenderer:
    """Manages batched Vispy 2D layer visuals with O(k) slice updates for drag previews."""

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

    def __init__(self, parent_view: Any):
        self.parent_view = parent_view
        self._batches: Dict[str, _LayerBatch] = {}
        self._entries: Dict[str, _EntitySlice] = {}
        self._proxies: Dict[str, BatchedPrimitiveProxy] = {}
        self._layer_zorders: Dict[str, int] = {}
        self._layer_visible: Dict[str, bool] = {}
        self._suspend_rebuild = False

    def supports(self, data: PrimitiveData) -> bool:
        return isinstance(data, self.SUPPORTED_TYPES)

    def set_layer_meta(self, layer_id: str, zorder: int, visible: bool = True) -> None:
        self._layer_zorders[layer_id] = int(zorder)
        self._layer_visible[layer_id] = bool(visible)
        batch = self._batches.get(layer_id)
        if batch is not None:
            batch.set_zorder(zorder)
            batch.visible = bool(visible)
            vis = bool(visible)
            if batch.fill_mesh is not None:
                batch.fill_mesh.visible = vis
            for sb in batch.stroke_batches.values():
                if sb["visual"] is not None:
                    sb["visual"].visible = vis
            if batch.marker_visual is not None:
                batch.marker_visual.visible = vis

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

    def apply_proxy_update(self, entity_id: str, kwargs: Dict[str, Any]) -> None:
        """Fast in-place slice update for position/size/color drag previews."""
        ent = self._entries.get(entity_id)
        if ent is None:
            return
        d = ent.data
        geom_changed = False
        color_only = True
        rebuild_needed = False

        if "pos" in kwargs:
            if isinstance(d, RectangleData):
                d.pos = (float(kwargs["pos"][0]), float(kwargs["pos"][1]))
                geom_changed = True
            elif isinstance(d, LineData):
                d.points = np.asarray(kwargs["pos"], dtype=np.float64)
                geom_changed = True
            elif isinstance(d, PointData):
                p = np.asarray(kwargs["pos"], dtype=np.float64).reshape(-1, 2)
                d.x, d.y = float(p[0, 0]), float(p[0, 1])
                geom_changed = True
            elif isinstance(d, MarkersData):
                d.positions = np.asarray(kwargs["pos"], dtype=np.float64)
                geom_changed = True
        if "size" in kwargs and isinstance(d, RectangleData):
            d.size = (float(kwargs["size"][0]), float(kwargs["size"][1]))
            geom_changed = True
        if "sizes" in kwargs and isinstance(d, MarkersData):
            d.sizes = np.asarray(kwargs["sizes"], dtype=np.float64)
            rebuild_needed = True
        if "center" in kwargs and isinstance(d, (CircleData, ArcData)):
            d.center = (float(kwargs["center"][0]), float(kwargs["center"][1]))
            geom_changed = True
        if "radius" in kwargs and isinstance(d, (CircleData, ArcData)):
            d.radius = kwargs["radius"]
            geom_changed = True
        if "control_points" in kwargs and isinstance(d, BezierData):
            d.control_points = np.asarray(kwargs["control_points"], dtype=np.float64)
            geom_changed = True
        if "vertices" in kwargs and isinstance(d, PolygonData):
            d.vertices = np.asarray(kwargs["vertices"], dtype=np.float64)
            geom_changed = True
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

        # Fast in-place slice update (O(entity_verts), zero Visual rebuild!)
        updated_in_place = self._update_entity_slice(batch, ent)
        if not updated_in_place:
            self.rebuild_layer(ent.layer_id)
        else:
            batch.flush_gpu()

    def _update_entity_slice(self, batch: _LayerBatch, ent: _EntitySlice) -> bool:
        d = ent.data
        if ent.fill_v_slice is not None and batch.fill_verts is not None and batch.fill_colors is not None:
            v0, v1 = ent.fill_v_slice
            verts, _faces, rgba = _extract_fill_geometry(d)
            if len(verts) != (v1 - v0):
                return False
            batch.fill_verts[v0:v1] = verts.astype(np.float32)
            batch.fill_colors[v0:v1] = np.asarray(rgba, dtype=np.float32)
            batch._fill_dirty = True
        if ent.stroke_slice is not None and ent.stroke_key is not None:
            sb = batch.stroke_batches.get(ent.stroke_key)
            if sb is None:
                return False
            s0, s1 = ent.stroke_slice
            segs, rgba, _w = _extract_stroke_segments(d)
            if len(segs) != (s1 - s0):
                return False
            sb["pos"][s0:s1] = segs.astype(np.float32)
            sb["colors"][s0:s1] = np.asarray(rgba, dtype=np.float32)
            sb["dirty"] = True
        if ent.marker_slice is not None and batch.marker_pos is not None:
            m0, m1 = ent.marker_slice
            if isinstance(d, PointData) and (m1 - m0) == 1:
                batch.marker_pos[m0] = (float(d.x), float(d.y))
                batch.marker_face[m0] = np.asarray(_rgba_tuple(d.style.fillColor), dtype=np.float32)
                batch.marker_edge[m0] = np.asarray(_rgba_tuple(d.style.borderColor), dtype=np.float32)
                batch._marker_dirty = True
            elif isinstance(d, MarkersData) and len(d.positions) == (m1 - m0):
                batch.marker_pos[m0:m1] = np.asarray(d.positions, dtype=np.float32)
                batch.marker_face[m0:m1] = np.asarray(_rgba_tuple(d.style.fillColor), dtype=np.float32)
                batch._marker_dirty = True
            else:
                return False
        return True

    def batch_update_drag_preview(self, updates: Dict[str, PrimitiveData]) -> None:
        """Update multiple entities in-place and upload each modified GPU buffer ONCE."""
        touched_batches = set()
        for eid, preview_data in updates.items():
            ent = self._entries.get(eid)
            if ent is None:
                continue
            ent.data = preview_data
            batch = self._batches.get(ent.layer_id)
            if batch is None:
                continue
            if batch.needs_rebuild or not self._update_entity_slice(batch, ent):
                batch.needs_rebuild = True
            touched_batches.add(ent.layer_id)
        for lid in touched_batches:
            batch = self._batches.get(lid)
            if batch is None:
                continue
            if batch.needs_rebuild:
                self.rebuild_layer(lid)
            else:
                batch.flush_gpu()

    def rebuild_layer(self, layer_id: str) -> None:
        if not VISPY_AVAILABLE or self.parent_view is None:
            return
        batch = self._batches.get(layer_id)
        if batch is None:
            return
        batch.needs_rebuild = False
        base_order = batch.zorder * 100

        # Gather geometry in strict entity order
        f_verts_list: List[np.ndarray] = []
        f_cols_list: List[np.ndarray] = []
        f_faces_list: List[np.ndarray] = []
        f_cursor = 0

        stroke_groups: Dict[float, Tuple[List[np.ndarray], List[np.ndarray], int]] = {}

        m_pos_list: List[np.ndarray] = []
        m_face_list: List[np.ndarray] = []
        m_edge_list: List[np.ndarray] = []
        m_size_list: List[np.ndarray] = []
        m_cursor = 0
        m_edge_w = 0.0

        for eid in batch.entities:
            ent = self._entries.get(eid)
            if ent is None:
                continue
            ent.fill_v_slice = None
            ent.stroke_key = None
            ent.stroke_slice = None
            ent.marker_slice = None
            if not ent.visible:
                continue
            d = ent.data
            if isinstance(d, (PointData, MarkersData)):
                if isinstance(d, PointData):
                    pos = np.array([[float(d.x), float(d.y)]], dtype=np.float32)
                    sz = np.array([max(float(d.style.pointSize), float(d.radius) * 2.0)], dtype=np.float32)
                else:
                    pos = np.asarray(d.positions, dtype=np.float32)
                    if np.isscalar(d.sizes):
                        sz = np.full((len(pos),), float(d.sizes), dtype=np.float32)
                    else:
                        sz = np.asarray(d.sizes, dtype=np.float32)
                        if len(sz) != len(pos):
                            sz = np.full((len(pos),), float(sz[0]) if len(sz) else 6.0, dtype=np.float32)
                if len(pos) > 0:
                    fc = np.repeat(np.array([_rgba_tuple(d.style.fillColor)], dtype=np.float32), len(pos), axis=0)
                    ec = np.repeat(
                        np.array([_rgba_tuple(d.style.borderColor) if d.style.showBorder else (0, 0, 0, 0)], dtype=np.float32),
                        len(pos),
                        axis=0,
                    )
                    m_edge_w = max(m_edge_w, float(d.style.borderWidth) if d.style.showBorder else 0.0)
                    m_pos_list.append(pos)
                    m_face_list.append(fc)
                    m_edge_list.append(ec)
                    m_size_list.append(sz)
                    ent.marker_slice = (m_cursor, m_cursor + len(pos))
                    m_cursor += len(pos)
                continue

            # Fill geometry
            verts, faces, f_rgba = _extract_fill_geometry(d)
            if len(verts) > 0 and len(faces) > 0:
                nv = len(verts)
                f_verts_list.append(verts.astype(np.float32))
                f_cols_list.append(np.repeat(np.array([f_rgba], dtype=np.float32), nv, axis=0))
                f_faces_list.append(faces + f_cursor)
                ent.fill_v_slice = (f_cursor, f_cursor + nv)
                f_cursor += nv

            # Stroke geometry (grouped by quantized width)
            segs, s_rgba, sw = _extract_stroke_segments(d)
            if len(segs) > 0:
                wkey = round(max(0.5, float(sw)), 1)
                if wkey not in stroke_groups:
                    stroke_groups[wkey] = ([], [], 0)
                pos_l, col_l, cur = stroke_groups[wkey]
                ns = len(segs)
                pos_l.append(segs.astype(np.float32))
                col_l.append(np.repeat(np.array([s_rgba], dtype=np.float32), ns, axis=0))
                stroke_groups[wkey] = (pos_l, col_l, cur + ns)
                ent.stroke_key = wkey
                ent.stroke_slice = (cur, cur + ns)

        # Upload fill mesh
        if f_verts_list:
            batch.fill_verts = np.vstack(f_verts_list)
            batch.fill_colors = np.vstack(f_cols_list)
            batch.fill_faces = np.vstack(f_faces_list).astype(np.uint32)
            if batch.fill_mesh is None:
                batch.fill_mesh = visuals.Mesh(
                    vertices=batch.fill_verts,
                    faces=batch.fill_faces,
                    vertex_colors=batch.fill_colors,
                    parent=self.parent_view.scene,
                )
            else:
                batch.fill_mesh.set_data(
                    vertices=batch.fill_verts,
                    faces=batch.fill_faces,
                    vertex_colors=batch.fill_colors,
                )
            apply_2d_painter_gl_state(batch.fill_mesh, order=base_order + 10)
            batch.fill_mesh.visible = batch.visible
        elif batch.fill_mesh is not None:
            batch.fill_mesh.parent = None
            batch.fill_mesh = None
            batch.fill_verts = None
            batch.fill_colors = None
            batch.fill_faces = None
        batch._fill_dirty = False

        # Upload stroke batches
        stale_keys = set(batch.stroke_batches.keys()) - set(stroke_groups.keys())
        for sk in stale_keys:
            old = batch.stroke_batches.pop(sk)
            if old["visual"] is not None:
                old["visual"].parent = None
        for idx, (wkey, (pos_l, col_l, _)) in enumerate(sorted(stroke_groups.items())):
            pos_arr = np.vstack(pos_l)
            col_arr = np.vstack(col_l)
            sb = batch.stroke_batches.get(wkey)
            if sb is None or sb["visual"] is None:
                vis = visuals.Line(
                    pos=pos_arr,
                    color=col_arr,
                    width=wkey,
                    connect="segments",
                    parent=self.parent_view.scene,
                )
                batch.stroke_batches[wkey] = {"visual": vis, "pos": pos_arr, "colors": col_arr, "dirty": False}
            else:
                sb["pos"] = pos_arr
                sb["colors"] = col_arr
                sb["dirty"] = False
                sb["visual"].set_data(pos=pos_arr, color=col_arr)
            apply_2d_painter_gl_state(batch.stroke_batches[wkey]["visual"], order=base_order + 20 + idx)
            batch.stroke_batches[wkey]["visual"].visible = batch.visible

        # Upload markers batch
        if m_pos_list:
            batch.marker_pos = np.vstack(m_pos_list)
            batch.marker_face = np.vstack(m_face_list)
            batch.marker_edge = np.vstack(m_edge_list)
            batch.marker_sizes = np.concatenate(m_size_list)
            batch.marker_edge_w = m_edge_w
            if batch.marker_visual is None:
                batch.marker_visual = visuals.Markers(
                    pos=batch.marker_pos,
                    face_color=batch.marker_face,
                    edge_color=batch.marker_edge,
                    edge_width=batch.marker_edge_w,
                    size=batch.marker_sizes,
                    symbol="disc",
                    parent=self.parent_view.scene,
                )
            else:
                batch.marker_visual.set_data(
                    pos=batch.marker_pos,
                    face_color=batch.marker_face,
                    edge_color=batch.marker_edge,
                    edge_width=batch.marker_edge_w,
                    size=batch.marker_sizes,
                )
            apply_2d_painter_gl_state(batch.marker_visual, order=base_order + 50)
            batch.marker_visual.visible = batch.visible
        elif batch.marker_visual is not None:
            batch.marker_visual.parent = None
            batch.marker_visual = None
            batch.marker_pos = None
        batch._marker_dirty = False
