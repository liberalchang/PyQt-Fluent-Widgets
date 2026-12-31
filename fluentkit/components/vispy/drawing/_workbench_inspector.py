# coding:utf-8
"""Internal property/style editing, precision input bar, conflicts, and toggle handlers mixin."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidgetItem

from .data_models import RectangleData, StyleData, style_to_visual_kwargs
from .document import clone_primitive_snapshot
from .engineering import convert_length, parse_size_input


class _WorkbenchInspectorMixin:
    """Plain Python mixin for inspector edits, color popover wiring, eng bar, and toggles.

    Declares NO PySide6 Signal attributes.
    """

    def _on_name_edited(self):
        ids = self.drawingWidget.getSelectedPrimitives()
        if len(ids) != 1 or self.drawingWidget.canvas is None:
            return
        pid = ids[0]
        ent = self.drawingWidget.canvas.document.entities.get(pid)
        if ent is None:
            return
        new_name = self.nameEdit.text().strip()
        if not new_name:
            self.nameEdit.blockSignals(True)
            self.nameEdit.setText(ent.data.name)
            self.nameEdit.blockSignals(False)
            return
        if new_name == ent.data.name:
            return
        self.drawingWidget.updatePrimitive(pid, name=new_name)
        self.refresh_ui()
        self.overlay.update()

    def _on_path_direction_changed(self, _index: int = -1):
        ids = self.drawingWidget.getSelectedPrimitives()
        if len(ids) != 1 or self.drawingWidget.canvas is None:
            return
        pid = ids[0]
        direction = self.pathDirCombo.currentData()
        if not direction:
            return
        try:
            self.drawingWidget.setPathDirection(pid, str(direction))
        except ValueError as exc:
            self.show_toast(str(exc))
        self.refresh_ui()
        self.overlay.update()

    def _on_geom_edited(self, key: str, value: float):
        ids = self.drawingWidget.getSelectedPrimitives()
        if len(ids) != 1 or self.drawingWidget.canvas is None:
            return
        pid = ids[0]
        snap = self.drawingWidget.getPrimitiveSnapshot(pid)
        if not isinstance(snap, RectangleData):
            return
        val_m = convert_length(value, self.display_unit, self.document.unit)
        x, y = snap.pos
        w, h = snap.size
        if key == "x" and abs(val_m - x) <= 1e-6:
            return
        if key == "y" and abs(val_m - y) <= 1e-6:
            return
        if key == "w" and (val_m <= 0.01 or abs(val_m - w) <= 1e-6):
            return
        if key == "h" and (val_m <= 0.01 or abs(val_m - h) <= 1e-6):
            return
        new_pos = (val_m if key == "x" else x, val_m if key == "y" else y)
        new_size = (val_m if key == "w" else w, val_m if key == "h" else h)
        self.drawingWidget.updatePrimitive(pid, pos=new_pos, size=new_size)
        self.refresh_ui()
        self.overlay.update()

    def _on_stroke_width_committed(self):
        ids = self.drawingWidget.getSelectedPrimitives()
        if not ids:
            return
        new_w = float(self.strokeWidthSpin.value())
        # Skip no-op (no undo entry when unchanged)
        changed = False
        for pid in ids:
            snap = self.drawingWidget.getPrimitiveSnapshot(pid)
            if snap is None:
                continue
            cur = snap.style.lineWidth if snap.type_name in ("line", "bezier", "arc") else snap.style.borderWidth
            if abs(cur - new_w) > 1e-6:
                changed = True
                break
        if not changed:
            return
        self.drawingWidget.applyCommonStyleChanges({"strokeWidth": new_w})
        self.refresh_ui()

    def _commit_per_entity_style(
        self,
        ids: List[str],
        *,
        field_key: str,
        update_rgb: Optional[Tuple[float, float, float]] = None,
        update_alpha: Optional[float] = None,
        backups: Optional[Dict[str, StyleData]] = None,
        label: str = "修改对象样式",
    ) -> bool:
        """Commit RGB and/or alpha independently per entity in ONE undo step.

        Preserves every entity's existing RGB when updating only alpha, and
        every entity's existing alpha when updating only RGB.
        """
        cv = self.drawingWidget.canvas
        if cv is None or not ids or (update_rgb is None and update_alpha is None):
            return False
        line_types = {"line", "bezier", "arc"}
        updates = {}
        for pid in ids:
            prim = cv.getPrimitive(pid)
            if prim is None:
                continue
            lyr = cv.layer_manager.getLayer(prim.layer_id)
            if prim.data.locked or (lyr is not None and lyr.locked):
                continue
            if field_key == "fillColor" and prim.data.type_name in line_types:
                continue
            base_style = backups[pid] if (backups is not None and pid in backups) else prim.data.style
            if field_key == "fillColor":
                cur = tuple(float(c) for c in base_style.fillColor)
            elif prim.data.type_name in line_types:
                cur = tuple(float(c) for c in base_style.lineColor)
            else:
                cur = tuple(float(c) for c in base_style.borderColor)
            new_c = (
                float(update_rgb[0]) if update_rgb is not None else cur[0],
                float(update_rgb[1]) if update_rgb is not None else cur[1],
                float(update_rgb[2]) if update_rgb is not None else cur[2],
                max(0.0, min(1.0, float(update_alpha))) if update_alpha is not None else cur[3],
            )
            if all(abs(a - b) <= 1e-5 for a, b in zip(cur, new_c)):
                continue
            snap = clone_primitive_snapshot(prim.data)
            if field_key == "fillColor":
                snap.style.fillColor = new_c
            elif snap.type_name in line_types:
                snap.style.lineColor = new_c
            else:
                snap.style.borderColor = new_c
            updates[pid] = (snap, ["style"])
        if not updates:
            return False
        op = cv.document.make_batch_update_operation(updates, label=label)
        cv.document.commit(op, source="style_panel")
        cv._batch_sync_visuals_from_data({pid: ndata for pid, (ndata, _) in updates.items()}, style_only=True)
        if cv.canvas:
            cv.canvas.update()
        return True

    def _on_alpha_spin_committed(self):
        ids = self.drawingWidget.getSelectedPrimitives()
        if not ids:
            return
        new_a = max(0.0, min(1.0, float(self.alphaSpin.value()) / 100.0))
        self._commit_per_entity_style(
            ids,
            field_key="fillColor",
            update_alpha=new_a,
            label=f"修改 {len(ids)} 个对象不透明度",
        )
        self.refresh_ui()

    def _on_opacity_slider_pressed(self):
        self._opacity_slider_dragging = True
        ids = self.drawingWidget.getSelectedPrimitives()
        self._opacity_drag_backup = {}
        for pid in ids:
            snap = self.drawingWidget.getPrimitiveSnapshot(pid)
            if snap is not None:
                self._opacity_drag_backup[pid] = snap.style.copy()

    def _on_opacity_slider_preview(self, value: int):
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        ids = self.drawingWidget.getSelectedPrimitives()
        if not ids:
            return
        alpha = max(0.0, min(1.0, value / 100.0))
        self.alphaSpin.blockSignals(True)
        self.alphaSpin.setValue(float(value))
        self.alphaSpin.blockSignals(False)
        if not self._opacity_slider_dragging:
            # Non-drag edits (keyboard Right/Left/Home/End, wheel, track click) commit immediately
            self._commit_per_entity_style(
                ids,
                field_key="fillColor",
                update_alpha=alpha,
                label=f"修改 {len(ids)} 个对象不透明度",
            )
            self.refresh_ui()
            return
        # Live visual-only preview during drag (does NOT mutate document or push undo stack!)
        preview_map = {}
        fallback = []
        br = getattr(cv, "batch_renderer", None)
        for pid in ids:
            prim = cv.getPrimitive(pid)
            if prim is None or prim.visual is None or prim.data.type_name in ("line", "bezier", "arc"):
                continue
            st = prim.data.style.copy()
            r, g, b, _ = st.fillColor
            st.fillColor = (r, g, b, alpha)
            tmp = clone_primitive_snapshot(prim.data)
            tmp.style = st
            if br is not None and getattr(prim.visual, "_renderer", None) is br:
                preview_map[pid] = tmp
            else:
                fallback.append((prim, tmp))
        if preview_map and br is not None:
            br.batch_update_entities(preview_map, style_only=True)
        for prim, tmp in fallback:
            try:
                prim.visual.update_data(**style_to_visual_kwargs(tmp))
            except Exception:
                pass
        if cv.canvas:
            cv.canvas.update()

    def _on_opacity_slider_released(self):
        self._opacity_slider_dragging = False
        backup = self._opacity_drag_backup
        self._opacity_drag_backup = None
        if not backup:
            return
        alpha = max(0.0, min(1.0, self.opacitySlider.value() / 100.0))
        changed = self._commit_per_entity_style(
            list(backup.keys()),
            field_key="fillColor",
            update_alpha=alpha,
            backups=backup,
            label=f"修改 {len(backup)} 个对象不透明度",
        )
        if not changed:
            self._restore_backup_visuals(backup)
        self.refresh_ui()

    def _close_popover_if_open(self) -> bool:
        if self.color_popover.is_open:
            self.color_popover.cancel()
            return True
        return False

    def _open_color_popover(self, field_key: str):
        ids = self.drawingWidget.getSelectedPrimitives()
        if not ids:
            return
        self._color_edit_backup = (field_key, {})
        for pid in ids:
            snap = self.drawingWidget.getPrimitiveSnapshot(pid)
            if snap is not None:
                self._color_edit_backup[1][pid] = snap.style.copy()
        if not self._color_edit_backup[1]:
            self._color_edit_backup = None
            return
        first_pid, first = next(iter(self._color_edit_backup[1].items()))
        first_snap = self.drawingWidget.getPrimitiveSnapshot(first_pid)
        is_line = first_snap is not None and first_snap.type_name in ("line", "bezier", "arc")
        rgba = first.fillColor if field_key == "fillColor" else (first.lineColor if is_line else first.borderColor)
        anchor = self.fillSwatch if field_key == "fillColor" else self.strokeSwatch
        self.color_popover.openFor(
            "填充颜色" if field_key == "fillColor" else "描边颜色",
            rgba,
            enable_alpha=(field_key == "fillColor"),
            anchor=anchor,
        )

    def _on_color_preview(self, rgba: tuple):
        if not self._color_edit_backup or self.drawingWidget.canvas is None:
            return
        field_key, backups = self._color_edit_backup
        rgb_dirty = bool(getattr(self.color_popover, "_rgb_dirty", True))
        alpha_dirty = bool(getattr(self.color_popover, "_alpha_dirty", True)) and field_key == "fillColor"
        line_types = {"line", "bezier", "arc"}
        preview_map = {}
        fallback = []
        br = getattr(self.drawingWidget.canvas, "batch_renderer", None)
        for pid, orig in backups.items():
            prim = self.drawingWidget.canvas.getPrimitive(pid)
            if prim is None or prim.visual is None:
                continue
            if field_key == "fillColor" and prim.data.type_name in line_types:
                continue
            tmp = clone_primitive_snapshot(prim.data)
            if field_key == "fillColor":
                cur = orig.fillColor
                tmp.style.fillColor = (
                    rgba[0] if rgb_dirty else cur[0],
                    rgba[1] if rgb_dirty else cur[1],
                    rgba[2] if rgb_dirty else cur[2],
                    rgba[3] if alpha_dirty else cur[3],
                )
            elif tmp.type_name in line_types:
                cur = orig.lineColor
                tmp.style.lineColor = (
                    rgba[0] if rgb_dirty else cur[0],
                    rgba[1] if rgb_dirty else cur[1],
                    rgba[2] if rgb_dirty else cur[2],
                    cur[3],
                )
            else:
                cur = orig.borderColor
                tmp.style.borderColor = (
                    rgba[0] if rgb_dirty else cur[0],
                    rgba[1] if rgb_dirty else cur[1],
                    rgba[2] if rgb_dirty else cur[2],
                    cur[3],
                )
            if br is not None and getattr(prim.visual, "_renderer", None) is br:
                preview_map[pid] = tmp
            else:
                fallback.append((prim, tmp))
        if preview_map and br is not None:
            br.batch_update_entities(preview_map, style_only=True)
        for prim, tmp in fallback:
            try:
                prim.visual.update_data(**style_to_visual_kwargs(tmp))
            except Exception:
                pass
        if self.drawingWidget.canvas.canvas:
            self.drawingWidget.canvas.canvas.update()

    def _on_color_commit(self, rgba: tuple):
        if not self._color_edit_backup:
            return
        field_key, backups = self._color_edit_backup
        self._color_edit_backup = None
        if not getattr(self.color_popover, "last_dirty", False):
            # Unchanged OK on single or mixed selection must make ZERO edits and push ZERO history
            self._restore_backup_visuals(backups)
            self.refresh_ui()
            return
        rgb_dirty = bool(getattr(self.color_popover, "last_rgb_dirty", False))
        alpha_dirty = bool(getattr(self.color_popover, "last_alpha_dirty", False)) and field_key == "fillColor"
        changed = self._commit_per_entity_style(
            list(backups.keys()),
            field_key=field_key,
            update_rgb=tuple(rgba[:3]) if rgb_dirty else None,
            update_alpha=float(rgba[3]) if alpha_dirty else None,
            backups=backups,
            label=f"修改 {len(backups)} 个对象颜色",
        )
        if not changed:
            self._restore_backup_visuals(backups)
        self.refresh_ui()

    def _on_color_cancel(self):
        if not self._color_edit_backup:
            return
        _, backups = self._color_edit_backup
        self._color_edit_backup = None
        self._restore_backup_visuals(backups)
        self.refresh_ui()

    def _restore_backup_visuals(self, backups: Dict[str, StyleData]):
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        restore_map = {}
        fallback = []
        br = getattr(cv, "batch_renderer", None)
        for pid, st in backups.items():
            prim = cv.getPrimitive(pid)
            if prim is not None and prim.visual is not None:
                tmp = clone_primitive_snapshot(prim.data)
                tmp.style = st.copy()
                if br is not None and getattr(prim.visual, "_renderer", None) is br:
                    restore_map[pid] = tmp
                else:
                    fallback.append((prim, tmp))
        if restore_map and br is not None:
            br.batch_update_entities(restore_map, style_only=True)
        for prim, tmp in fallback:
            try:
                prim.visual.update_data(**style_to_visual_kwargs(tmp))
            except Exception:
                pass
        if cv.canvas:
            cv.canvas.update()

    # -------------------- engineering input bar & conflicts --------------------

    def _on_eng_input_apply(self):
        tool = self.current_tool()
        unit = self.engUnitCombo.currentText()
        try:
            if tool == "rect" or (tool == "zone" and self._zone_shape == "rect"):
                # Anchor at last cursor position if inside view, otherwise viewport center
                cv = self.drawingWidget.canvas
                if self._last_cursor_world is not None:
                    anchor = self._last_cursor_world
                elif cv is not None and cv.view is not None:
                    r = cv.view.camera.rect
                    anchor = (r.left + r.width * 0.5, r.bottom + r.height * 0.5)
                else:
                    anchor = (0.0, 0.0)
                if tool == "zone":
                    w_m, h_m = parse_size_input(self.engEdit1.text(), self.engEdit2.text(), default_unit=unit, target_unit=self.document.unit)
                    z_name, z_key, z_idx = self._peek_zone_name()
                    zdata = RectangleData(
                        pos=(float(anchor[0]), float(anchor[1])),
                        size=(w_m, h_m),
                        name=z_name,
                        style=self._build_zone_style(),
                        userData={"role": "zone", "zoneType": self._zone_preset},
                    )
                    rid = cv.addPrimitive(zdata) if cv is not None else ""
                    if rid:
                        self._commit_zone_counter(z_key, z_idx)
                        self._pending_zone_counter = None
                else:
                    rid = self.drawingWidget.createRectangleWithSize(anchor, self.engEdit1.text(), self.engEdit2.text(), default_unit=unit)
                if rid:
                    self.drawingWidget.selectPrimitive(rid, append=False)
                    label = self._t("功能区域", "Functional Zone") if tool == "zone" else self._t("精确矩形", "Exact rectangle")
                    self.show_toast(self._t(f"已在 ({anchor[0]:.2f}, {anchor[1]:.2f}) 创建{label}", f"Created {label} at ({anchor[0]:.2f}, {anchor[1]:.2f})"))
                    self._record_event("added", f"{label} {rid[:8]} @ ({anchor[0]:.2f},{anchor[1]:.2f})")
            elif tool == "path":
                length_val = float(self.engEdit1.text())
                angle_val = float(self.engEdit2.text())
                length_mm = convert_length(length_val, unit, "mm")
                self.drawingWidget.setPathConstraints(length_mm, angle_val)
                if self._confirm_path():
                    self.show_toast(self._t("已创建定长路径", "Fixed-length path created"))
                    self.conflictOpt1Btn.hide()
                    self.conflictOpt2Btn.hide()
        except ValueError as exc:
            self.show_toast(f"输入无效: {exc}")
        self.refresh_ui()

    def _confirm_path(self, override_length_m=None) -> bool:
        # pathRequested is synchronous. The canvas may reject the request after snapping.
        before = self.document.revision
        result = self.drawingWidget.canvas.interaction_manager.confirmPathWithConstraint(
            override_length_m=override_length_m
        )
        if not result.get("handled"):
            self.show_toast(result.get("error") or "请先选择起点站点")
        return bool(result.get("created") and self.document.revision != before)

    def _on_constraint_conflict(self, conflict):
        self._pending_conflict = conflict
        if any(i.code == "TARGET_LAYER_UNAVAILABLE" for i in conflict.issues):
            self._pending_zone_counter = None
        self._record_event("conflict", "; ".join(i.message for i in conflict.issues))
        if conflict.issues:
            iss = conflict.issues[0]
            self.show_toast(iss.message)
            if len(iss.options) >= 2:
                self.conflictOpt1Btn.setText(iss.options[0])
                self.conflictOpt2Btn.setText(iss.options[1])
                self.conflictOpt1Btn.show()
                self.conflictOpt2Btn.show()

    def _resolve_conflict(self, idx: int):
        conflict = self._pending_conflict
        self._pending_conflict = None
        self.conflictOpt1Btn.hide()
        self.conflictOpt2Btn.hide()
        if not conflict or not conflict.issues:
            return
        iss = conflict.issues[0]
        if idx == 0 and iss.metadata.get("actual_length_m") is not None and self.drawingWidget.canvas:
            length_m = float(iss.metadata["actual_length_m"])
            if self._confirm_path(length_m):
                self.show_toast(self._t(f"已采用实际距离 {length_m:.2f} m 创建路径", f"Created path using actual distance {length_m:.2f} m"))
                self._record_event("conflict_resolved", f"采用实际距离 {length_m:.2f} m")
        elif idx == 1:
            self.show_toast(self._t("已保留约束长度，请重新选择终点", "Constraint length kept; select the end point again"))
            self._record_event("conflict_resolved", "保留约束长度并等待重新选点")
        self.refresh_ui()

    def _on_delete_blocked(self, issues):
        self._record_event("blocked", "; ".join(i.message for i in issues))
        if issues:
            self.show_toast(issues[0].message)

    # -------------------- toggles & object list --------------------

    def _on_unit_changed(self, unit: str):
        self.display_unit = unit
        self.refresh_ui()
        self.overlay.update()

    def _on_eng_toggled(self, checked: bool):
        self.flag_eng = bool(checked)
        self.drawingWidget.setEngineeringEnabled(self.flag_eng)
        self.refresh_ui()
        self.overlay.update()

    def _on_agv_toggled(self, checked: bool):
        self.flag_agv = bool(checked)
        self.drawingWidget.setMapEnabled(self.flag_agv)
        if not self.flag_agv and self.current_tool() in ("station", "path"):
            self.set_tool("select")
        self.drawingWidget.setLayerVisible("stations", self.flag_agv)
        self.drawingWidget.setLayerVisible("paths", self.flag_agv)
        self.refresh_ui()
        self.overlay.update()

    def _on_snap_toggled(self, checked: bool):
        self.drawingWidget.setSnapEnabled(checked)

    def _on_grid_toggled(self, checked: bool):
        self.show_dot_grid = bool(checked)
        self.overlay.update()

    def _on_ortho_toggled(self, checked: bool):
        self.drawingWidget.setOrthoEnabled(checked)

    def _on_object_list_clicked(self, item: QListWidgetItem):
        eid = item.data(Qt.UserRole)
        cv = self.drawingWidget.canvas
        if not eid or cv is None:
            return
        ent = cv.document.entities.get(eid)
        if ent is None:
            return
        lyr = cv.layer_manager.getLayer(ent.layer_id)
        if lyr is None or not lyr.visible or not ent.data.visible:
            self.show_toast(self._t(f"对象 {ent.data.name} 当前已隐藏（仅可在列表定位）", f"Object {ent.data.name} is hidden (locate via list only)"))
            return
        if lyr.locked or ent.data.locked:
            self.show_toast(self._t(f"对象 {ent.data.name} 位于锁定图层（只读）", f"Object {ent.data.name} is on a locked layer (read-only)"))
            return
        cv.selection_manager.setSelection([eid])
        self.refresh_ui()
