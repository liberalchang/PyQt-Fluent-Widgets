# coding:utf-8
"""Internal demo scene initialization and viewport fitting mixin for DrawingViewWorkbench."""
from __future__ import annotations

import math
from typing import Tuple

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

from ._workbench_widgets import _LAYER_SPECS, _to_world, _theme_palette
from .color_utils import rgba_from_hex
from .data_models import LineData, RectangleData, StyleData
from .interaction_manager import InteractionMode
from .map_extension import BasemapCalibration


class _WorkbenchSceneMixin:
    """Plain Python mixin for semantic layer setup, demo/blank scenes, and viewport fit.

    Declares NO PySide6 Signal attributes.
    """

    def _ensure_layer_id(self, layer_id: str, name: str, zorder: int, locked: bool = False):
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        if cv.layer_manager.getLayer(layer_id) is None:
            lyr = cv.layer_manager.addLayer(name, zorder=zorder)
            cv.layer_manager.layers.pop(lyr.id, None)
            if lyr.id in cv.layer_manager._order:
                cv.layer_manager._order.remove(lyr.id)
            lyr.id = layer_id
            lyr.locked = locked
            cv.layer_manager.layers[layer_id] = lyr
            cv.layer_manager._order.append(layer_id)
            cv.layer_manager._sortLayers()
        cv.document.ensure_layer(layer_id, name=name, zorder=zorder, visible=True, locked=locked)

    def _clear_and_init_semantic_layers(self):
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        prev_sup = self._suppress_refresh
        self._suppress_refresh = True
        try:
            if self.color_popover.is_open:
                self.color_popover.cancel()
            if cv.interaction_manager.isBusy():
                cv.interaction_manager.cancelCurrentOperation()
            cv._drag_preview_snapshots.clear()
            self.drawingWidget.clearAll()
            # Drop the auto-created empty unnamed default layer so only the 4 semantic layers exist
            semantic_ids = {lid for lid, *_ in self._layer_specs}
            for extra_lid in list(cv.layer_manager.layers.keys()):
                if extra_lid not in semantic_ids and len(cv.layer_manager.layers[extra_lid]) == 0:
                    cv.layer_manager.layers.pop(extra_lid, None)
                    if extra_lid in cv.layer_manager._order:
                        cv.layer_manager._order.remove(extra_lid)
                    cv.document.layers.pop(extra_lid, None)
                    if extra_lid in cv.document._layer_order:
                        cv.document._layer_order.remove(extra_lid)
                    cv.document._layer_entity_order.pop(extra_lid, None)
            for lid, lname, z, _col, readonly in self._layer_specs:
                self._ensure_layer_id(lid, lname, z, locked=readonly)
            cv.default_drawing_layer_id = "zones"
            if getattr(cv, "grid", None) is not None:
                cv.grid.visible = False
        finally:
            self._suppress_refresh = prev_sup

    def _populate_demo_basemap(self):
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        if "bm_walls" in cv.document.entities:
            return
        self._ensure_layer_id("basemap", self._t("仓库底图", "Warehouse Basemap"), 0, locked=True)
        self.drawingWidget.setBasemapCalibration(
            BasemapCalibration(
                width=880,
                height=602,
                resolution=0.025,
                origin=(0.0, 0.0),
                rotation_deg=0.0,
                unit="m",
                frame_id="warehouse_frame",
            )
        )
        pal = _theme_palette(self.is_dark)
        rack_st = StyleData(
            borderColor=rgba_from_hex(pal["rack_line"]),
            borderWidth=1.0,
            fillColor=rgba_from_hex(pal["rack_fill"], 0.85),
            filled=True,
        )
        floor_fill = rgba_from_hex(pal["floor_fill"], 0.88 if self.is_dark else 0.72)
        with cv.batch_build():
            wall_frame = RectangleData(
                id="bm_walls",
                name=self._t("仓库外墙", "Warehouse Walls"),
                pos=(0.0, 0.0),
                size=(22.0, 15.05),
                style=StyleData(
                    borderColor=rgba_from_hex(pal["wall"]),
                    borderWidth=3.5,
                    fillColor=floor_fill,
                    filled=True,
                ),
            )
            cv.addPrimitive(wall_frame, layer_id="basemap", record_history=False)
            for j in range(3):
                rx = 1.65 + j * 6.575
                for k in range(2):
                    ry = 12.3 - k * 1.375
                    cv.addPrimitive(
                        RectangleData(
                            id=f"bm_rack_{j}_{k}",
                            name=self._t(f"货架 {j+1}-{k+1}", f"Rack {j+1}-{k+1}"),
                            pos=(rx, ry),
                            size=(5.525, 1.075),
                            style=rack_st.copy(),
                        ),
                        layer_id="basemap",
                        record_history=False,
                    )
            aisle_st = StyleData(lineColor=rgba_from_hex(pal["aisle"]), lineWidth=1.2)
            for idx, y_m in enumerate((10.2, 7.625)):
                cv.addPrimitive(
                    LineData(
                        id=f"bm_aisle_h{idx}",
                        name=self._t("通道参考线", "Aisle Guide"),
                        points=np.array([[0.5, y_m], [21.5, y_m]]),
                        style=aisle_st.copy(),
                    ),
                    layer_id="basemap",
                    record_history=False,
                )

    def load_demo_basemap_only(self) -> bool:
        """Load the warehouse floorplan basemap into the empty 'basemap' layer."""
        cv = self.drawingWidget.canvas
        if cv is None:
            return False
        if "bm_walls" in cv.document.entities:
            self.show_toast(self._t("当前已存在示例底图", "Demo basemap already loaded"))
            return False
        prev_sup = self._suppress_refresh
        self._suppress_refresh = True
        try:
            self._populate_demo_basemap()
        finally:
            self._suppress_refresh = prev_sup
        self.drawingWidget.setLayerVisible("basemap", True)
        self.show_toast(self._t("已载入一号仓库示例底图", "Loaded Warehouse 01 demo basemap"))
        self.refresh_ui()
        self.overlay.update()
        return True

    def is_blank_scene(self) -> bool:
        return bool(self._is_blank_scene)

    def new_blank_scene(self):
        """Clear all entities, relations, calibration, and history into a blank 4-layer canvas."""
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        self._suppress_refresh = True
        try:
            self._clear_and_init_semantic_layers()
            self.drawingWidget.setBasemapCalibration(None)
            self._active_zone_tool = False
            self._zone_counters.clear()
            self._pending_zone_counter = None
            self._pending_conflict = None
            self.conflictOpt1Btn.hide()
            self.conflictOpt2Btn.hide()
            self._last_cursor_world = None
            self._signal_counts = {"added": 0, "removed": 0, "selection": 0, "conflict": 0, "blocked": 0}
            self._log_lines.clear()
            self.logText.clear()
            self.logStatsLabel.setText("add=0 rem=0 sel=0 conflict=0")
            self.drawingWidget.setDefaultStyle(self._base_default_style.copy())
            cv.document.clear_history()
            self.drawingWidget.setInteractionMode(InteractionMode.MOVE)
            cv.selection_manager.clearSelection()
            self._is_blank_scene = True
            self.docTitleLabel.setText(self._t("空白画布", "Blank Canvas"))
            self.flag_eng = True
            self.flag_agv = True
            self.engSwitch.blockSignals(True); self.engSwitch.setChecked(True); self.engSwitch.blockSignals(False)
            self.agvSwitch.blockSignals(True); self.agvSwitch.setChecked(True); self.agvSwitch.blockSignals(False)
            self.drawingWidget.setEngineeringEnabled(True)
            self.drawingWidget.setMapEnabled(True)
        finally:
            self._suppress_refresh = False
        self._sync_active_handles()
        self._has_user_view = False
        self._initial_fit_pending = True
        self._apply_fit_rect()
        self.refresh_ui()
        self.overlay.update()

    def _load_demo_scene(self):
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        self._suppress_refresh = True
        try:
            self._clear_and_init_semantic_layers()
            self._active_zone_tool = False
            self._zone_counters.clear()
            self._pending_zone_counter = None
            self._pending_conflict = None
            self.conflictOpt1Btn.hide()
            self.conflictOpt2Btn.hide()
            self._is_blank_scene = False
            self.docTitleLabel.setText(self._t("一号仓库布局", "Warehouse 01 Layout"))
            self.drawingWidget.setDefaultStyle(self._base_default_style.copy())

            with cv.batch_build():
                self._populate_demo_basemap()
                # Functional zones
                cv.addPrimitive(RectangleData(id="zone_a", name=self._t("备货区 A", "Staging Zone A"), pos=(1.75, 2.50), size=(6.00, 3.60), style=StyleData(borderColor=rgba_from_hex("#2372EA"), borderWidth=2.0, fillColor=rgba_from_hex("#468CFF", 0.18), filled=True), userData={"role": "zone", "zoneType": "staging"}), layer_id="zones", record_history=False)
                cv.addPrimitive(RectangleData(id="zone_review", name=self._t("复核区", "Review Zone"), pos=(14.25, 4.00), size=(6.00, 2.625), style=StyleData(borderColor=rgba_from_hex("#D58924"), borderWidth=2.0, fillColor=rgba_from_hex("#F6AC38", 0.15), filled=True), userData={"role": "zone", "zoneType": "review"}), layer_id="zones", record_history=False)
                cv.addPrimitive(RectangleData(id="zone_charge", name=self._t("充电区", "Charging Zone"), pos=(14.25, 1.125), size=(6.00, 1.875), style=StyleData(borderColor=rgba_from_hex("#169674"), borderWidth=2.0, fillColor=rgba_from_hex("#45C79B", 0.14), filled=True), userData={"role": "zone", "zoneType": "charge"}), layer_id="zones", record_history=False)

                # Stations (real PointData + map extensions)
                for sid, name, px, py in (
                    ("st_a01", "A01", 250, 314),
                    ("st_a02", "A02", 500, 314),
                    ("st_a03", "A03", 750, 314),
                    ("st_b01", "B01", 500, 500),
                    ("st_b02", "B02", 500, 616),
                ):
                    wx, wy = _to_world(px, py)
                    cv.addStation(wx, wy, name=name, station_id=sid, layer_id="stations")

                # Bound paths (real LineData + RelationRecord 'path_endpoints')
                for pid, a, b in (
                    ("p_1", "st_a01", "st_a02"),
                    ("p_2", "st_a02", "st_a03"),
                    ("p_3", "st_a02", "st_b01"),
                    ("p_4", "st_b01", "st_b02"),
                ):
                    cv.addPath(a, b, path_id=pid, layer_id="paths")

            cv.document.clear_history()
            self.drawingWidget.setInteractionMode(InteractionMode.MOVE)
            cv.selection_manager.setSelection(["zone_a"])
        finally:
            self._suppress_refresh = False
        self._sync_active_handles()
        self._has_user_view = False
        self._initial_fit_pending = True
        self._apply_fit_rect()
        self.overlay.update()

    def reset_demo_scene(self):
        self._load_demo_scene()
        self.engSwitch.setChecked(True)
        self.agvSwitch.setChecked(True)
        self.show_toast(self._t("已恢复演示场景", "Demo scene restored"))
        self.refresh_ui()

    def _compute_scene_bounds(self) -> Tuple[float, float, float, float]:
        cv = self.drawingWidget.canvas
        doc = cv.document if cv else self.document
        min_x = math.inf
        min_y = math.inf
        max_x = -math.inf
        max_y = -math.inf
        for ent in doc.ordered_entities(include_hidden=False):
            lyr = doc.layers.get(ent.layer_id)
            if lyr is None or not lyr.visible:
                continue
            try:
                b = np.asarray(ent.data.bounds, dtype=float)
            except Exception:
                continue
            if b.shape == (2, 2) and np.all(np.isfinite(b)):
                min_x = min(min_x, float(b[0, 0]))
                min_y = min(min_y, float(b[0, 1]))
                max_x = max(max_x, float(b[1, 0]))
                max_y = max(max_y, float(b[1, 1]))
        if not (math.isfinite(min_x) and math.isfinite(min_y) and math.isfinite(max_x) and math.isfinite(max_y)):
            return (0.0, 0.0, 22.0, 15.05)
        if max_x - min_x < 1e-3:
            min_x -= 1.0; max_x += 1.0
        if max_y - min_y < 1e-3:
            min_y -= 1.0; max_y += 1.0
        return (min_x, min_y, max_x, max_y)

    def _current_canvas_size(self) -> Tuple[int, int]:
        cv = self.drawingWidget.canvas
        if cv is not None and cv.canvas is not None and cv.canvas.size and len(cv.canvas.size) == 2:
            sw, sh = int(cv.canvas.size[0]), int(cv.canvas.size[1])
            if sw > 40 and sh > 40:
                return (sw, sh)
        return (int(self.canvasStage.width()), int(self.canvasStage.height()))

    def _on_settled_canvas_resize(self):
        if self._is_shutdown:
            return
        cw, ch = self._current_canvas_size()
        if cw <= 60 or ch <= 60:
            return
        if not self._has_user_view:
            self._apply_fit_rect()
        else:
            self._preserve_user_view_on_resize(cw, ch)
        self._position_overlays()

    def _preserve_user_view_on_resize(self, new_w: int, new_h: int):
        cv = self.drawingWidget.canvas
        if cv is None or cv.view is None or new_w <= 60 or new_h <= 60:
            return
        r = cv.view.camera.rect
        cx = float(r.left) + float(r.width) * 0.5
        cy = float(r.bottom) + float(r.height) * 0.5
        old_size = self._last_canvas_size
        if old_size is not None and old_size[0] > 40 and old_size[1] > 40:
            scale = float(r.width) / float(old_size[0])
        else:
            scale = float(r.width) / float(new_w)
        if not (math.isfinite(scale) and scale > 1e-9):
            return
        nw = float(new_w) * scale
        nh = float(new_h) * scale
        cv.view.camera.rect = (cx - nw * 0.5, cy - nh * 0.5, nw, nh)
        self._last_canvas_size = (int(new_w), int(new_h))
        if cv.canvas:
            cv.canvas.update()
        self.refresh_ui()
        self.overlay.update()

    def _apply_fit_rect(self):
        cv = self.drawingWidget.canvas
        if cv is None or cv.view is None:
            return
        min_x, min_y, max_x, max_y = self._compute_scene_bounds()
        bw = max_x - min_x
        bh = max_y - min_y
        # Add generous world padding so borders, labels, and axis triad stay comfortably inside viewport
        pad_x = max(0.8, bw * 0.06)
        pad_y = max(0.8, bh * 0.08)
        cx = (min_x + max_x) * 0.5
        cy = (min_y + max_y) * 0.5
        target_w = bw + pad_x * 2.0
        target_h = bh + pad_y * 2.0

        cw, ch = self._current_canvas_size()
        ruler_px = 24.0 if self.flag_eng else 0.0
        if cw > 80 and ch > 80:
            avail_w = max(40.0, cw - ruler_px)
            avail_h = max(40.0, ch - ruler_px)
            # Keep the bottom of the scene above the floating zoom controls.
            # Reuse existing world padding when there is already enough space.
            clearance = self.zoomBar.sizeHint().height() + 16.0 + 6.0
            usable_h = max(40.0, avail_h - clearance - 12.0)
            scale = max(target_w / avail_w, target_h / avail_h, bh / usable_h)
            rect_w = cw * scale
            rect_h = ch * scale
            left = cx - (avail_w * 0.5 + ruler_px) * scale
            bottom = min(cy - (avail_h * 0.5) * scale, min_y - clearance * scale)
            self._last_canvas_size = (cw, ch)
        else:
            rect_w = max(25.0, target_w)
            rect_h = max(18.0, target_h)
            left = cx - rect_w * 0.5
            bottom = cy - rect_h * 0.5

        cv.view.camera.rect = (left, bottom, rect_w, rect_h)
        if cv.coordinate_system is not None:
            # Prevent Vispy's first _onResize -> initialize_view() from clobbering fitted rect
            cv.coordinate_system._initialized = True
        self._fit_rect_width = rect_w
        if cv.canvas:
            cv.canvas.update()
        self.refresh_ui()
        self.overlay.update()

    def fit_view(self, *_args):
        self._initial_fit_pending = False
        self._has_user_view = True
        self._apply_fit_rect()

    def _zoom_by(self, factor: float):
        cv = self.drawingWidget.canvas
        if cv is None or cv.view is None:
            return
        self._mark_user_view()
        r = cv.view.camera.rect
        cx, cy = r.left + r.width * 0.5, r.bottom + r.height * 0.5
        nw, nh = max(1.0, r.width / factor), max(1.0, r.height / factor)
        cv.view.camera.rect = (cx - nw * 0.5, cy - nh * 0.5, nw, nh)
        if cv.canvas:
            cv.canvas.update()
        self.refresh_ui()
        self.overlay.update()
