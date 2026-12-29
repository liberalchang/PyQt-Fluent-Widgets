# coding:utf-8
"""Internal SVG export mixin for DrawingViewWorkbench."""
from __future__ import annotations

import html
import math
from typing import List

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

from PySide6.QtWidgets import QFileDialog

from ._workbench_widgets import _ORIGIN_X, _ORIGIN_Y, _PX_PER_METER, _is_zone_entity
from .color_utils import normalize_legacy_color, rgba_to_hex
from .data_models import (
    ArcData,
    BezierData,
    CircleData,
    LineData,
    MarkersData,
    PointData,
    PolygonData,
    RectangleData,
    StyleData,
)
from .geometry import sample_arc_points, sample_bezier_points
from .map_extension import (
    PATH_DIRECTION_BIDIRECTIONAL,
    PATH_DIRECTION_FORWARD,
    PATH_DIRECTION_REVERSE,
    get_path_direction,
)


class _WorkbenchExportMixin:
    """Plain Python mixin for exporting visible document primitives to SVG.

    Declares NO PySide6 Signal attributes.
    """

    @staticmethod
    def _svg_fill_attrs(style: StyleData) -> str:
        if not getattr(style, "filled", True):
            return 'fill="none"'
        rgba = normalize_legacy_color(style.fillColor)
        return f'fill="{rgba_to_hex(rgba)}" fill-opacity="{rgba[3]:.3f}"'

    @staticmethod
    def _svg_stroke_attrs(style: StyleData, *, is_line: bool = False) -> str:
        if is_line:
            w = float(style.lineWidth)
            if w <= 0.0:
                return 'stroke="none"'
            rgba = normalize_legacy_color(style.lineColor)
            return f'stroke="{rgba_to_hex(rgba)}" stroke-opacity="{rgba[3]:.3f}" stroke-width="{w:g}"'
        if not getattr(style, "showBorder", True):
            return 'stroke="none"'
        w = float(style.borderWidth)
        if w <= 0.0:
            return 'stroke="none"'
        rgba = normalize_legacy_color(style.borderColor)
        return f'stroke="{rgba_to_hex(rgba)}" stroke-opacity="{rgba[3]:.3f}" stroke-width="{w:g}"'

    @classmethod
    def _svg_marker_element(cls, cx: float, cy: float, size_px: float, symbol: str, style: StyleData) -> str:
        r = max(1.5, float(size_px) * 0.5)
        f_attr = cls._svg_fill_attrs(style)
        s_attr = cls._svg_stroke_attrs(style, is_line=False)
        sym = str(symbol or "o").strip()
        if sym in ("s", "square"):
            return f'<rect x="{cx - r:.2f}" y="{cy - r:.2f}" width="{r * 2:.2f}" height="{r * 2:.2f}" {f_attr} {s_attr}/>'
        if sym in ("d", "D", "diamond"):
            pts = f"{cx:.2f},{cy - r:.2f} {cx + r:.2f},{cy:.2f} {cx:.2f},{cy + r:.2f} {cx - r:.2f},{cy:.2f}"
            return f'<polygon points="{pts}" {f_attr} {s_attr}/>'
        if sym in ("^", "triangle_up"):
            pts = f"{cx:.2f},{cy - r:.2f} {cx + r:.2f},{cy + r:.2f} {cx - r:.2f},{cy + r:.2f}"
            return f'<polygon points="{pts}" {f_attr} {s_attr}/>'
        if sym in ("v", "triangle_down"):
            pts = f"{cx - r:.2f},{cy - r:.2f} {cx + r:.2f},{cy - r:.2f} {cx:.2f},{cy + r:.2f}"
            return f'<polygon points="{pts}" {f_attr} {s_attr}/>'
        return f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" {f_attr} {s_attr}/>'

    def export_svg_string(self) -> str:
        """Export visible document entities as SVG.

        Supported vector primitives:
        - ``RectangleData``, ``CircleData`` (circle/ellipse), ``PolygonData``
        - ``LineData`` (polylines and bound AGV ``path`` arrows)
        - ``BezierData`` (native Q/C for degree 2/3, sampled path otherwise)
        - ``ArcData`` (sampled polyline path matching canvas geometry)
        - ``PointData`` (plain points and AGV ``station`` circles + labels)
        - ``MarkersData`` (circle/square/diamond/triangle symbols)

        Respects ``filled``, ``showBorder``, stroke/border widths, and RGBA
        alpha (``fill-opacity`` / ``stroke-opacity``). Expands ``viewBox``
        dynamically so out-of-bounds entities are never clipped.

        Unsupported: raster ``ImageData`` layers and interactive overlays
        (rulers, grid dots, snap badges, selection highlights).
        """
        cv = self.drawingWidget.canvas
        doc = cv.document if cv else self.document
        base_w, base_h = 1000.0, 740.0
        sx = lambda wx: _ORIGIN_X + float(wx) * _PX_PER_METER
        sy = lambda wy: _ORIGIN_Y - float(wy) * _PX_PER_METER

        min_x = math.inf
        min_y = math.inf
        max_x = -math.inf
        max_y = -math.inf

        def _expand_xy(x: float, y: float, pad: float = 0.0) -> None:
            nonlocal min_x, min_y, max_x, max_y
            if math.isfinite(x) and math.isfinite(y):
                min_x = min(min_x, x - pad)
                min_y = min(min_y, y - pad)
                max_x = max(max_x, x + pad)
                max_y = max(max_y, y + pad)

        body: List[str] = []
        bm_lyr = doc.layers.get("basemap")
        has_demo_basemap = bm_lyr is not None and bm_lyr.visible and "bm_walls" in doc.entities
        if has_demo_basemap:
            _expand_xy(0.0, 0.0)
            _expand_xy(base_w, base_h)
            body.append('<rect x="60" y="68" width="880" height="602" fill="#ffffff" stroke="#8392a6" stroke-width="4"/>')
            # Structural pillars
            for px_m in (0.0, 8.0, 14.0, 22.0):
                for py_m in (0.0, 15.05):
                    body.append(f'<rect x="{sx(px_m)-5:.1f}" y="{sy(py_m)-5:.1f}" width="10" height="10" fill="#7d8da1"/>')
            # Door swing arcs
            body.append('<path d="M395 670 V590 M605 670 V590 M395 590 A80 80 0 0 1 475 670 M605 590 A80 80 0 0 0 525 670" fill="none" stroke="#acb9cb" stroke-width="1.4"/>')
            # Racks
            for j in range(3):
                rx_m = 1.65 + j * 6.575
                for k in range(2):
                    ry_m = 12.3 - k * 1.375
                    body.append(f'<rect x="{sx(rx_m):.1f}" y="{sy(ry_m+1.075):.1f}" width="{5.525*_PX_PER_METER:.1f}" height="{1.075*_PX_PER_METER:.1f}" fill="#ecf1f7" stroke="#9eadbf"/>')

        for ent in doc.ordered_entities(include_hidden=False):
            if ent.layer_id == "basemap":
                continue
            lyr = doc.layers.get(ent.layer_id)
            if lyr is None or not lyr.visible:
                continue
            d = ent.data
            st = d.style
            if isinstance(d, RectangleData):
                rx = sx(d.pos[0])
                ry = sy(d.pos[1] + d.size[1])
                rw = float(d.size[0]) * _PX_PER_METER
                rh = float(d.size[1]) * _PX_PER_METER
                sw_pad = float(st.borderWidth) if getattr(st, "showBorder", True) else 0.0
                _expand_xy(rx, ry, pad=sw_pad)
                _expand_xy(rx + rw, ry + rh, pad=sw_pad)
                body.append(
                    f'<rect x="{rx:.2f}" y="{ry:.2f}" width="{rw:.2f}" height="{rh:.2f}" '
                    f'{self._svg_stroke_attrs(st, is_line=False)} {self._svg_fill_attrs(st)}/>'
                )
                if _is_zone_entity(ent) and d.name:
                    bc = normalize_legacy_color(st.borderColor)
                    body.append(
                        f'<text x="{rx + rw * 0.5:.2f}" y="{ry + rh * 0.5 + 4:.2f}" '
                        f'text-anchor="middle" font-size="13" font-weight="bold" fill="{rgba_to_hex(bc)}">{html.escape(d.name)}</text>'
                    )
            elif isinstance(d, CircleData):
                r = d.radius if isinstance(d.radius, tuple) else (d.radius, d.radius)
                cx, cy = sx(d.center[0]), sy(d.center[1])
                rx, ry = float(r[0]) * _PX_PER_METER, float(r[1]) * _PX_PER_METER
                sw_pad = float(st.borderWidth) if getattr(st, "showBorder", True) else 0.0
                _expand_xy(cx - rx, cy - ry, pad=sw_pad)
                _expand_xy(cx + rx, cy + ry, pad=sw_pad)
                body.append(
                    f'<ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" '
                    f'{self._svg_stroke_attrs(st, is_line=False)} {self._svg_fill_attrs(st)}/>'
                )
            elif ent.kind == "station" and isinstance(d, PointData):
                cx, cy = sx(d.x), sy(d.y)
                _expand_xy(cx, cy, pad=24.0)
                fill_rgba = normalize_legacy_color(st.fillColor)
                body.append(
                    f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="12" fill="#ffffff" '
                    f'stroke="{rgba_to_hex(fill_rgba)}" stroke-opacity="{fill_rgba[3]:.3f}" stroke-width="3"/>'
                    f'<text x="{cx:.2f}" y="{cy-18:.2f}" text-anchor="middle" font-size="13" fill="#126961">{html.escape(d.name)}</text>'
                )
            elif isinstance(d, PointData):
                cx, cy = sx(d.x), sy(d.y)
                size_px = max(float(getattr(d, "radius", 3.0)) * 2.0, float(getattr(st, "pointSize", 6.0)))
                sw_pad = float(st.borderWidth) if getattr(st, "showBorder", True) else 0.0
                _expand_xy(cx, cy, pad=max(2.0, size_px * 0.5) + sw_pad)
                body.append(self._svg_marker_element(cx, cy, size_px, "o", st))
            elif isinstance(d, MarkersData):
                pos_arr = np.asarray(d.positions, dtype=float).reshape(-1, 2) if len(d.positions) else np.zeros((0, 2))
                raw_sizes = d.sizes
                sw_pad = float(st.borderWidth) if getattr(st, "showBorder", True) else 0.0
                for idx, pt in enumerate(pos_arr):
                    cx, cy = sx(pt[0]), sy(pt[1])
                    if np.isscalar(raw_sizes):
                        sz = float(raw_sizes)
                    elif len(raw_sizes) > idx:
                        sz = float(raw_sizes[idx])
                    else:
                        sz = float(getattr(st, "pointSize", 6.0))
                    _expand_xy(cx, cy, pad=max(2.0, sz * 0.5) + sw_pad)
                    body.append(self._svg_marker_element(cx, cy, sz, d.symbol, st))
            elif ent.kind == "path" and isinstance(d, LineData) and len(d.points) >= 2:
                pts = np.asarray(d.points, dtype=float)
                sw_pad = max(6.0, float(st.lineWidth))
                for pt in pts:
                    _expand_xy(sx(pt[0]), sy(pt[1]), pad=sw_pad)
                pdir = get_path_direction(doc, ent.id) or PATH_DIRECTION_FORWARD
                marker_attrs = ""
                if pdir == PATH_DIRECTION_REVERSE:
                    marker_attrs = ' marker-start="url(#arrow-start)"'
                elif pdir == PATH_DIRECTION_BIDIRECTIONAL:
                    marker_attrs = ' marker-start="url(#arrow-start)" marker-end="url(#arrow)"'
                else:
                    marker_attrs = ' marker-end="url(#arrow)"'
                if len(pts) == 2:
                    body.append(
                        f'<line x1="{sx(pts[0][0]):.2f}" y1="{sy(pts[0][1]):.2f}" x2="{sx(pts[1][0]):.2f}" y2="{sy(pts[1][1]):.2f}" '
                        f'{self._svg_stroke_attrs(st, is_line=True)}{marker_attrs}/>'
                    )
                else:
                    pstr = " ".join(f"{sx(pt[0]):.2f},{sy(pt[1]):.2f}" for pt in pts)
                    body.append(
                        f'<polyline points="{pstr}" fill="none" {self._svg_stroke_attrs(st, is_line=True)}{marker_attrs}/>'
                    )
            elif isinstance(d, LineData) and len(d.points) >= 2:
                pts = np.asarray(d.points, dtype=float)
                sw_pad = float(st.lineWidth)
                for pt in pts:
                    _expand_xy(sx(pt[0]), sy(pt[1]), pad=sw_pad)
                pstr = " ".join(f"{sx(pt[0]):.2f},{sy(pt[1]):.2f}" for pt in pts)
                body.append(f'<polyline points="{pstr}" fill="none" {self._svg_stroke_attrs(st, is_line=True)}/>')
            elif isinstance(d, BezierData) and len(d.control_points) >= 2:
                cp = np.asarray(d.control_points, dtype=float)
                sw_pad = float(st.lineWidth)
                sampled = sample_bezier_points(d)
                for pt in sampled:
                    _expand_xy(sx(pt[0]), sy(pt[1]), pad=sw_pad)
                if d.degree == 2 and len(cp) >= 3:
                    d_attr = (
                        f"M {sx(cp[0][0]):.2f},{sy(cp[0][1]):.2f} "
                        f"Q {sx(cp[1][0]):.2f},{sy(cp[1][1]):.2f} {sx(cp[2][0]):.2f},{sy(cp[2][1]):.2f}"
                    )
                elif d.degree == 3 and len(cp) >= 4:
                    d_attr = (
                        f"M {sx(cp[0][0]):.2f},{sy(cp[0][1]):.2f} "
                        f"C {sx(cp[1][0]):.2f},{sy(cp[1][1]):.2f} {sx(cp[2][0]):.2f},{sy(cp[2][1]):.2f} {sx(cp[3][0]):.2f},{sy(cp[3][1]):.2f}"
                    )
                else:
                    coords = [f"{sx(pt[0]):.2f},{sy(pt[1]):.2f}" for pt in sampled]
                    d_attr = f"M {coords[0]} " + " ".join(f"L {c}" for c in coords[1:])
                body.append(f'<path d="{d_attr}" fill="none" {self._svg_stroke_attrs(st, is_line=True)}/>')
            elif isinstance(d, ArcData):
                sampled = sample_arc_points(d, num_samples=64)
                if len(sampled) >= 2:
                    sw_pad = float(st.lineWidth)
                    for pt in sampled:
                        _expand_xy(sx(pt[0]), sy(pt[1]), pad=sw_pad)
                    coords = [f"{sx(pt[0]):.2f},{sy(pt[1]):.2f}" for pt in sampled]
                    d_attr = f"M {coords[0]} " + " ".join(f"L {c}" for c in coords[1:])
                    body.append(f'<path d="{d_attr}" fill="none" {self._svg_stroke_attrs(st, is_line=True)}/>')
            elif isinstance(d, PolygonData) and len(d.vertices) >= 2:
                verts = np.asarray(d.vertices, dtype=float)
                sw_pad = float(st.borderWidth) if getattr(st, "showBorder", True) else 0.0
                for pt in verts:
                    _expand_xy(sx(pt[0]), sy(pt[1]), pad=sw_pad)
                pstr = " ".join(f"{sx(pt[0]):.2f},{sy(pt[1]):.2f}" for pt in verts)
                body.append(
                    f'<polygon points="{pstr}" {self._svg_fill_attrs(st)} {self._svg_stroke_attrs(st, is_line=False)}/>'
                )
                if _is_zone_entity(ent) and d.name and len(verts) >= 3:
                    bc = normalize_legacy_color(st.borderColor)
                    cx_p = sx(float(np.mean(verts[:, 0])))
                    cy_p = sy(float(np.mean(verts[:, 1])))
                    body.append(
                        f'<text x="{cx_p:.2f}" y="{cy_p + 4:.2f}" '
                        f'text-anchor="middle" font-size="13" font-weight="bold" fill="{rgba_to_hex(bc)}">{html.escape(d.name)}</text>'
                    )

        if not (math.isfinite(min_x) and math.isfinite(min_y) and math.isfinite(max_x) and math.isfinite(max_y)):
            vx, vy, vw, vh = 0.0, 0.0, base_w, base_h
        else:
            pad = 20.0
            vx = min(0.0, min_x - pad) if has_demo_basemap else (min_x - pad)
            vy = min(0.0, min_y - pad) if has_demo_basemap else (min_y - pad)
            right = max(base_w, max_x + pad) if has_demo_basemap else (max_x + pad)
            bottom = max(base_h, max_y + pad) if has_demo_basemap else (max_y + pad)
            vw = max(100.0, right - vx)
            vh = max(100.0, bottom - vy)

        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx:.2f} {vy:.2f} {vw:.2f} {vh:.2f}" width="{vw:.0f}" height="{vh:.0f}">',
            '<defs>'
            '<marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">'
            '<path d="M0,1 L6,4 L0,7" fill="none" stroke="#0D9488" stroke-width="1.6"/></marker>'
            '<marker id="arrow-start" markerWidth="8" markerHeight="8" refX="2" refY="4" orient="auto">'
            '<path d="M8,1 L2,4 L8,7" fill="none" stroke="#0D9488" stroke-width="1.6"/></marker>'
            '</defs>',
            f'<rect x="{vx:.2f}" y="{vy:.2f}" width="{vw:.2f}" height="{vh:.2f}" fill="#f8fafc"/>',
        ]
        parts.extend(body)
        parts.append("</svg>")
        return "\n".join(parts)

    def export_svg_to_file(self, path: str) -> bool:
        """Write SVG export to ``path``; returns False and shows an error toast on I/O failure."""
        try:
            content = self.export_svg_string()
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        except OSError as exc:
            self._last_export_error = str(exc)
            self._record_event("export_error", f"导出 SVG 失败: {exc}")
            self.show_toast(f"导出 SVG 失败: {exc}")
            return False
        self._last_export_error = ""
        self.show_toast("已导出 SVG")
        return True

    def _on_export_svg_clicked(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出 SVG", "warehouse_layout.svg", "SVG (*.svg)")
        if not path:
            return
        self.export_svg_to_file(path)
