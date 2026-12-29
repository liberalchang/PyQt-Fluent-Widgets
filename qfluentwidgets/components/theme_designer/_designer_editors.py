# coding:utf-8
"""Internal view-sync, editor handlers, navigation, and search mixin for ThemeDesignerWidget."""

from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QColorDialog, QPushButton

from ...common.config import Theme, qconfig
from ...common.design_tokens import (
    DENSITY_METRICS,
    MOTION_DURATIONS,
    DensityMode,
    MotionToken,
    SemanticColor,
)
from ...common.theme_draft import (
    DEFAULT_METRIC_RANGE,
    ThemeDraft,
    evaluate_draft_color,
    evaluate_draft_metric,
    format_qcolor,
    parse_color_string,
    validate_draft,
)
from .catalog import (
    BASE_THEME_LABELS,
    CATALOG_BY_PATH,
    DENSITY_LABELS,
    SettingEntry,
    material_mode_label,
    search_catalog,
)
from .material_bridge import normalize_material_value


class _DesignerEditorsMixin:
    """Plain Python mixin for surgical row refresh, editor callbacks, jumping, and search.

    Declares NO PySide6 Signal attributes (all Signals live on ThemeDesignerWidget).
    """

    def _sync_all_views(self) -> None:
        self._syncing = True
        try:
            d = self._history.current
            bt = (d.baseTheme or "auto").lower()
            for k, btn in self._base_theme_btns.items():
                btn.setChecked(k == bt)

            ac = (d.accentColor or "#009FAA").upper()
            self.accentHexLabel.setText(ac)
            self.accentPicker.setCurrentColor(ac)
            self.colorsAccentPicker.setCurrentColor(ac)

            # Check if ACCENT has an explicit slot override
            eff_slot = "dark" if self._effective_preview_theme(d) == Theme.DARK else "light"
            acc_ov = d.colors.get(SemanticColor.ACCENT.name, {})
            if acc_ov.get(eff_slot):
                slot_zh = "深色" if eff_slot == "dark" else "浅色"
                self.commonAccentOverrideLabel.setText(
                    f"{slot_zh}主按钮使用单独配色（{acc_ov[eff_slot]}）"
                )
                self.commonAccentOverrideNote.show()
            else:
                self.commonAccentOverrideNote.hide()

            dm = d.density or DensityMode.STANDARD.value
            for k, btn in self._density_btns.items():
                btn.setChecked(k == dm)
            self.densityMiniPreview.setDensityMode(
                DensityMode(dm),
                dark=(self._effective_preview_theme(d) == Theme.DARK),
            )
            custom_metrics_cnt = len(d.metrics)
            if custom_metrics_cnt:
                self.viewCustomMetricsBtn.setText(f"查看单独设置的尺寸（{custom_metrics_cnt} 项） ›")
                self.viewCustomMetricsBtn.show()
            else:
                self.viewCustomMetricsBtn.hide()

            fams = d.fontFamilies or list(qconfig.get(qconfig.fontFamilies))
            pref = fams[0] if fams else "系统默认"
            self.commonFontValueLabel.setText(f"{pref}  ›")
            self.fontStackEditor.setFamilies(fams)

            req_key = normalize_material_value(d.materialMode) or "inherit"
            req_zh = material_mode_label(d.materialMode)[0]
            arrow = "▾" if self.materialInlineFrame.isVisible() else "›"
            self.commonMaterialValueLabel.setText(f"{req_zh}  {arrow}")
            for k, btn in self._material_btns.items():
                checked = (k == req_key)
                btn.setChecked(checked)
                t_lbl = btn.property("_m13TitleLabel")
                if t_lbl is not None:
                    t_lbl.setStyleSheet(
                        f"color: {self._chrome_pal['selFg'] if checked else self._chrome_pal['fg']}; "
                        f"border: none; background: transparent;"
                    )
            _, status_text = self._format_material_status(d.materialMode)
            self.materialStatusLabel.setText(status_text)

            rm = bool(d.reducedMotion)
            self.reducedMotionCheck.setChecked(rm)
            self.motionReducedCheck.setChecked(rm)

            # Update inline rows in-place
            for path in self._color_rows:
                self._refresh_single_color_row(path)
            for path in self._metric_rows:
                self._refresh_single_metric_row(path)
            for path in self._motion_rows:
                self._refresh_single_motion_row(path)

            self._apply_modified_filter()

            # Sync active motion context preview if visible
            if self._active_category == "motion" or (
                self.specimenPanel.motionContextPreview.isVisible()
            ):
                exp = self._expanded_by_category.get("motion") or "motionMs.PRESS"
                tok_name = exp.split(".", 1)[-1]
                if tok_name in MotionToken.__members__:
                    tok = MotionToken[tok_name]
                    base_ms = self._base_draft.motionMs.get(tok.name, MOTION_DURATIONS[tok])
                    draft_ms = d.motionMs.get(tok.name, MOTION_DURATIONS[tok])
                    self.specimenPanel.showMotionContext(tok, baseMs=base_ms, draftMs=draft_ms)
        finally:
            self._syncing = False

    def _refresh_single_color_row(self, path: str) -> None:
        row, ctx = self._color_rows[path]
        entry = row.entry
        tok = SemanticColor[entry.key]
        d = self._history.current
        b_pair = self._base_draft.colors.get(tok.name, {})
        c_pair = d.colors.get(tok.name, {})
        preview_slot = "dark" if self._effective_preview_theme(d) == Theme.DARK else "light"
        slot = ctx["slot"]
        ctx["lightBtn"].setChecked(slot == "light")
        ctx["darkBtn"].setChecked(slot == "dark")

        eff_color = evaluate_draft_color(d, tok, Theme.DARK if preview_slot == "dark" else Theme.LIGHT)
        edit_color = evaluate_draft_color(d, tok, Theme.DARK if slot == "dark" else Theme.LIGHT)
        modified = b_pair != c_pair
        custom_active = bool(c_pair.get(slot))

        row.updateSummary(
            valueText=eff_color.name().upper(),
            modified=modified,
            swatchColor=eff_color,
        )
        ctx["swatch"].setStyleSheet(
            f"background: {edit_color.name()}; border: 1px solid rgba(128,128,128,0.6); border-radius: 4px;"
        )
        # Preserve invalid text user is currently fixing
        if path not in self._inline_errors:
            ctx["edit"].setText(c_pair.get(slot, ""))
            ctx["errLabel"].hide()
        else:
            ctx["errLabel"].setText(self._inline_errors[path])
            ctx["errLabel"].show()

        # Special guidance when ACCENT slot has an explicit override
        if tok == SemanticColor.ACCENT and custom_active:
            slot_zh = "深色" if slot == "dark" else "浅色"
            ctx["overrideBanner"].setText(f"{slot_zh}主按钮使用单独配色（{c_pair[slot]}），未跟随主题色 {d.accentColor or ''}")
            ctx["overrideBanner"].show()
            ctx["followBtn"].show()
        else:
            ctx["overrideBanner"].hide()
            ctx["followBtn"].hide()

        orig_val = b_pair.get(slot) or "(跟随默认)"
        row.origLabel.setText(f"原值：{orig_val}")
        row.restoreOrigBtn.setEnabled(b_pair.get(slot) != c_pair.get(slot))
        row.useDefaultBtn.setEnabled(bool(c_pair.get(slot)))
        def_l = format_qcolor(tok.color(Theme.LIGHT))
        def_d = format_qcolor(tok.color(Theme.DARK))
        src_txt = "自定义" if c_pair else "默认"
        row.techInfoLabel.setText(
            f"键名：SemanticColor.{tok.name} · 来源：{src_txt}\n默认：浅 {def_l} / 深 {def_d}"
        )

    def _refresh_single_metric_row(self, path: str) -> None:
        row, ctx = self._metric_rows[path]
        entry = row.entry
        key = entry.key
        d = self._history.current
        dmode = DensityMode(d.density or DensityMode.STANDARD.value)
        def_val = DENSITY_METRICS[dmode].get(key, 0)
        cur_val = d.metrics.get(key, def_val)
        b_has = key in self._base_draft.metrics
        c_has = key in d.metrics
        b_val = self._base_draft.metrics.get(key, def_val)
        modified = (b_has != c_has) or (b_has and b_val != d.metrics.get(key))

        row.updateSummary(valueText=f"{cur_val} px", modified=modified)
        old_sync = self._syncing
        self._syncing = True
        try:
            ctx["spin"].setValue(int(cur_val))
            lo = entry.bounds[0] if entry.bounds else DEFAULT_METRIC_RANGE[0]
            ctx["slider"].setValue(min(max(int(cur_val), lo), ctx["sliderHi"]))
        finally:
            self._syncing = old_sync
        orig_txt = f"{b_val} px" if b_has else f"跟随密度 ({def_val} px)"
        row.origLabel.setText(f"原值：{orig_txt}")
        row.restoreOrigBtn.setEnabled(modified)
        row.useDefaultBtn.setEnabled(c_has)
        lo, hi = entry.bounds or DEFAULT_METRIC_RANGE
        src_txt = "自定义" if c_has else f"跟随{DENSITY_LABELS[dmode][0]}密度"
        row.techInfoLabel.setText(f"键名：metrics.{key} · 来源：{src_txt}\n默认：{def_val} px · 范围：{lo}–{hi} px")

    def _refresh_single_motion_row(self, path: str) -> None:
        row, ctx = self._motion_rows[path]
        entry = row.entry
        tok = MotionToken[entry.key]
        d = self._history.current
        def_ms = MOTION_DURATIONS[tok]
        draft_ms = d.motionMs.get(tok.name, def_ms)
        b_has = tok.name in self._base_draft.motionMs
        c_has = tok.name in d.motionMs
        b_ms = self._base_draft.motionMs.get(tok.name, def_ms)
        modified = (b_has != c_has) or (b_has and b_ms != d.motionMs.get(tok.name))
        reduced = bool(d.reducedMotion)

        if reduced:
            badge_txt, badge_role = "已暂停", "warning"
            ctx["note"].setText(f"已开启减少动效，实际时长为 0 ms。关闭后恢复为 {draft_ms} ms")
        elif draft_ms == 0:
            badge_txt, badge_role = "已设为立即完成", "warning"
            ctx["note"].setText("已设为立即完成（0 ms）")
        else:
            badge_txt, badge_role = ("● 已修改" if modified else ""), "accent"
            ctx["note"].setText("")

        row.updateSummary(
            valueText=f"{draft_ms} ms",
            modified=modified,
            badgeText=badge_txt,
            badgeRole=badge_role,
        )
        old_sync = self._syncing
        self._syncing = True
        try:
            ctx["spin"].setValue(int(draft_ms))
            ctx["slider"].setValueMs(int(draft_ms))
        finally:
            self._syncing = old_sync
        row.origLabel.setText(f"原值：{b_ms} ms")
        row.restoreOrigBtn.setEnabled(modified)
        row.useDefaultBtn.setEnabled(c_has)
        src_txt = "自定义" if c_has else "默认"
        row.techInfoLabel.setText(f"键名：MotionToken.{tok.name} · 来源：{src_txt}\n默认：{def_ms} ms · 范围：0–5000 ms")

    def _apply_modified_filter(self) -> None:
        only_mod = self.onlyModifiedCheck.isChecked()
        d = self._history.current
        for path, (row, _ctx) in self._color_rows.items():
            tok = row.entry.key
            mod = self._base_draft.colors.get(tok, {}) != d.colors.get(tok, {})
            row.setVisible(not only_mod or mod or row.isExpanded())
        for path, (row, _ctx) in self._metric_rows.items():
            k = row.entry.key
            mod = (k in self._base_draft.metrics) != (k in d.metrics) or (
                k in d.metrics and self._base_draft.metrics.get(k) != d.metrics.get(k)
            )
            row.setVisible(not only_mod or mod or row.isExpanded())
        for path, (row, _ctx) in self._motion_rows.items():
            k = row.entry.key
            mod = (k in self._base_draft.motionMs) != (k in d.motionMs) or (
                k in d.motionMs and self._base_draft.motionMs.get(k) != d.motionMs.get(k)
            )
            row.setVisible(not only_mod or mod or row.isExpanded())

    # ------------------------------------------------------------------
    # Handlers: common / inline editors / search
    # ------------------------------------------------------------------
    def _set_base_theme(self, val: str) -> None:
        d = self._history.current
        d.baseTheme = val
        self.setDraft(d)

    def _set_accent_color(self, hex_val: str) -> None:
        d = self._history.current
        d.accentColor = hex_val.upper()
        self._active_entry_path = "accentColor"
        self.setDraft(d)
        self.specimenPanel.highlightTarget("accent_btn")

    def _set_density(self, val: str) -> None:
        d = self._history.current
        d.density = val
        self._active_entry_path = "density"
        self.setDraft(d)
        self.specimenPanel.highlightTarget("grid_row")

    def _set_material(self, val: Optional[str]) -> None:
        d = self._history.current
        d.materialMode = normalize_material_value(val)
        self._active_entry_path = "materialMode"
        self.setDraft(d)

    def _on_acrylic_opacity_changed(self, value: int) -> None:
        self._acrylic_opacity = max(0.15, min(0.95, float(value) / 100.0))
        self.acrylicOpacityValueLabel.setText(f"{int(round(self._acrylic_opacity * 100))}%")
        if self.acrylicOpacitySlider.isEnabled() and not self._cleaned:
            self._sync_window_material_preview()

    def _toggle_material_inline(self) -> None:
        vis = not self.materialInlineFrame.isVisible()
        self.materialInlineFrame.setVisible(vis)
        req_zh = material_mode_label(self._history.current.materialMode)[0]
        self.commonMaterialValueLabel.setText(f"{req_zh}  {'▾' if vis else '›'}")

    def _on_reduced_motion_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        self._set_reduced_motion(checked)

    def _set_reduced_motion(self, enabled: bool) -> None:
        d = self._history.current
        d.reducedMotion = bool(enabled)
        self.setDraft(d)

    def _clear_active_accent_slot_override(self) -> None:
        eff_slot = "dark" if self._effective_preview_theme() == Theme.DARK else "light"
        self._clear_color_slot_for_path(f"colors.{SemanticColor.ACCENT.name}", eff_slot)

    def _clear_color_slot_for_path(self, path: str, slot: str) -> None:
        tok_name = path.split(".", 1)[1]
        d = self._history.current
        if tok_name in d.colors and slot in d.colors[tok_name]:
            del d.colors[tok_name][slot]
            if not d.colors[tok_name]:
                del d.colors[tok_name]
            self._inline_errors.pop(path, None)
            self.setDraft(d)

    def _on_color_edit_finished(self, path: str) -> None:
        if self._syncing:
            return
        row, ctx = self._color_rows[path]
        slot = ctx["slot"]
        raw = ctx["edit"].text().strip()
        tok_name = path.split(".", 1)[1]
        d = self._history.current
        if not raw:
            self._inline_errors.pop(path, None)
            ctx["errLabel"].hide()
            if tok_name in d.colors and slot in d.colors[tok_name]:
                del d.colors[tok_name][slot]
                if not d.colors[tok_name]:
                    del d.colors[tok_name]
                self.setDraft(d)
            else:
                self._update_status_bar(validate_draft(d))
            return
        try:
            c = parse_color_string(raw)
        except ValueError as exc:
            # Preserve invalid input & last valid preview; show inline error
            self._inline_errors[path] = f"{exc}（示例：#0078D4 或 rgba(0, 120, 212, 0.8)）"
            ctx["errLabel"].setText(self._inline_errors[path])
            ctx["errLabel"].show()
            self._update_status_bar(validate_draft(d))
            return
        self._inline_errors.pop(path, None)
        ctx["errLabel"].hide()
        d.colors.setdefault(tok_name, {})[slot] = format_qcolor(c)
        self.setDraft(d)

    def _on_color_pick(self, path: str) -> None:
        row, ctx = self._color_rows[path]
        tok = SemanticColor[row.entry.key]
        slot = ctx["slot"]
        theme_enum = Theme.DARK if slot == "dark" else Theme.LIGHT
        cur = evaluate_draft_color(self._history.current, tok, theme_enum)
        chosen = QColorDialog.getColor(cur, self, f"选择 {row.entry.zhName}", QColorDialog.ShowAlphaChannel)
        if not chosen.isValid():
            return
        self._inline_errors.pop(path, None)
        d = self._history.current
        d.colors.setdefault(tok.name, {})[slot] = format_qcolor(chosen)
        self.setDraft(d)

    def _on_metric_changed(self, key: str, value: int, *, coalesce: bool) -> None:
        d = self._history.current
        d.metrics[key] = int(value)
        ckey = f"metrics.{key}" if coalesce else None
        self._active_token_key = key
        self._active_entry_path = f"metrics.{key}"
        self._history.push(d, coalesceKey=ckey)
        if self._comparing_original:
            self._comparing_original = False
            self.compareBtn.blockSignals(True)
            self.compareBtn.setChecked(False)
            self.compareBtn.blockSignals(False)
        # Surgical local update only — zero list rebuild, zero scroll/focus jump!
        self._refresh_single_metric_row(f"metrics.{key}")
        self._apply_preview()
        entry = CATALOG_BY_PATH.get(f"metrics.{key}")
        if entry:
            self.specimenPanel.setOverlaySampleVisible(entry.previewTarget == "overlay_popup")
            self.specimenPanel.highlightTarget(entry.previewTarget)

    def _on_motion_changed(self, key: str, ms: int, *, coalesce: bool) -> None:
        d = self._history.current
        d.motionMs[key] = int(ms)
        ckey = f"motion.{key}" if coalesce else None
        self._active_token_key = key
        self._active_entry_path = f"motionMs.{key}"
        self._history.push(d, coalesceKey=ckey)
        if self._comparing_original:
            self._comparing_original = False
            self.compareBtn.blockSignals(True)
            self.compareBtn.setChecked(False)
            self.compareBtn.blockSignals(False)
        # Surgical local update only — zero list rebuild, zero scroll/focus jump!
        self._refresh_single_motion_row(f"motionMs.{key}")
        tok = MotionToken[key]
        base_ms = self._base_draft.motionMs.get(key, MOTION_DURATIONS[tok])
        self.specimenPanel.showMotionContext(tok, baseMs=base_ms, draftMs=int(ms))
        self._apply_preview()

    def _on_fonts_changed(self, fams: List[str]) -> None:
        self._inline_errors.pop("fontFamilies", None)
        d = self._history.current
        d.fontFamilies = list(fams)
        self._active_entry_path = "fontFamilies"
        self.setDraft(d)

    def _on_font_validation_error(self, msg: str) -> None:
        if msg:
            self._inline_errors["fontFamilies"] = msg
        else:
            self._inline_errors.pop("fontFamilies", None)
        self._update_status_bar(validate_draft(self._history.current))

    def _toggle_row(self, cat: str, path: str) -> None:
        rows_map = {"colors": self._color_rows, "metrics": self._metric_rows, "motion": self._motion_rows}[cat]
        prev = self._expanded_by_category.get(cat)
        if prev == path:
            rows_map[path][0].setExpanded(False)
            self._expanded_by_category[cat] = None
            return
        if prev and prev in rows_map:
            rows_map[prev][0].setExpanded(False)
        rows_map[path][0].setExpanded(True)
        self._expanded_by_category[cat] = path
        self._active_token_key = rows_map[path][0].entry.key
        self._active_entry_path = path
        self._activate_entry_context(path)
        self._update_preview_header()
        self._update_inspection_info()
        self._update_narrow_feedback()

    def _activate_entry_context(self, path: str) -> None:
        entry = CATALOG_BY_PATH.get(path)
        if entry is None:
            return
        if entry.category == "motion" and entry.key in MotionToken.__members__:
            tok = MotionToken[entry.key]
            d = self._history.current
            base_ms = self._base_draft.motionMs.get(tok.name, MOTION_DURATIONS[tok])
            draft_ms = d.motionMs.get(tok.name, MOTION_DURATIONS[tok])
            self.specimenPanel.showMotionContext(tok, baseMs=base_ms, draftMs=draft_ms)
            self.specimenPanel.setOverlaySampleVisible(False)
            self.specimenPanel.setContextNotice("")
        else:
            self.specimenPanel.showMotionContext(None)
            self.specimenPanel.setOverlaySampleVisible(entry.previewTarget == "overlay_popup")
            if entry.previewTarget == "component_only":
                assoc = f"（关联组件：{entry.associatedWidget}）" if entry.associatedWidget else ""
                self.specimenPanel.setContextNotice(f"此项需在实际组件中查看 {assoc}")
            else:
                self.specimenPanel.setContextNotice("")
                self.specimenPanel.highlightTarget(entry.previewTarget)

    def _restore_original_for_path(self, path: str) -> None:
        d = self._history.current
        if path == "fontFamilies":
            d.fontFamilies = list(self._base_draft.fontFamilies) if self._base_draft.fontFamilies else None
        elif path == "baseTheme":
            d.baseTheme = self._base_draft.baseTheme
        elif path == "accentColor":
            d.accentColor = self._base_draft.accentColor
        elif path == "density":
            d.density = self._base_draft.density
        elif path == "materialMode":
            d.materialMode = self._base_draft.materialMode
        elif path == "reducedMotion":
            d.reducedMotion = self._base_draft.reducedMotion
        elif path.startswith("colors."):
            parts = path.split(".")
            tok_name = parts[1]
            b_pair = self._base_draft.colors.get(tok_name, {})
            if len(parts) == 3:
                slot = parts[2]
                if slot in b_pair:
                    d.colors.setdefault(tok_name, {})[slot] = b_pair[slot]
                elif tok_name in d.colors:
                    d.colors[tok_name].pop(slot, None)
                    if not d.colors[tok_name]:
                        d.colors.pop(tok_name, None)
            else:
                if b_pair:
                    d.colors[tok_name] = dict(b_pair)
                else:
                    d.colors.pop(tok_name, None)
        elif path.startswith("metrics."):
            key = path.split(".", 1)[1]
            if key in self._base_draft.metrics:
                d.metrics[key] = self._base_draft.metrics[key]
            else:
                d.metrics.pop(key, None)
        elif path.startswith("motionMs."):
            key = path.split(".", 1)[1]
            if key in self._base_draft.motionMs:
                d.motionMs[key] = self._base_draft.motionMs[key]
            else:
                d.motionMs.pop(key, None)
        self._inline_errors.pop(path, None)
        self.setDraft(d)

    def _use_default_for_path(self, path: str) -> None:
        d = self._history.current
        if path.startswith("colors."):
            tok_name = path.split(".", 1)[1]
            d.colors.pop(tok_name, None)
        elif path.startswith("metrics."):
            d.metrics.pop(path.split(".", 1)[1], None)
        elif path.startswith("motionMs."):
            d.motionMs.pop(path.split(".", 1)[1], None)
        self._inline_errors.pop(path, None)
        self.setDraft(d)

    def _revert_diff_path(self, path: str) -> None:
        self._restore_original_for_path(path)

    def _revert_all_changes(self) -> None:
        self._inline_errors.clear()
        self.setDraft(self._base_draft.copy())

    def _jump_to_custom_metrics(self) -> None:
        self.onlyModifiedCheck.setChecked(True)
        self.selectCategory("metrics")

    def _jump_to_color_token(self, tok_name: str) -> None:
        self._jump_to_entry(f"colors.{tok_name}")

    def _jump_to_diff_path(self, path: str) -> None:
        if path.startswith("colors.") and len(path.split(".")) == 3:
            _, tok, slot = path.split(".")
            entry_path = f"colors.{tok}"
            if entry_path in self._color_rows:
                self._color_rows[entry_path][1]["slot"] = slot
            self._jump_to_entry(entry_path)
            return
        self._jump_to_entry(path)

    def _jump_to_entry(self, path: str) -> None:
        entry = CATALOG_BY_PATH.get(path)
        if entry is None:
            return
        # Clear search first if active so user lands inside the real category
        if self.tokenSearch.text().strip():
            self.tokenSearch.blockSignals(True)
            self.tokenSearch.clear()
            self.tokenSearch.blockSignals(False)

        self.selectCategory(entry.category)
        if entry.category in ("colors", "metrics", "motion"):
            rows_map = {"colors": self._color_rows, "metrics": self._metric_rows, "motion": self._motion_rows}[entry.category]
            if path in rows_map:
                row, ctx = rows_map[path]
                prev = self._expanded_by_category.get(entry.category)
                if prev and prev != path and prev in rows_map:
                    rows_map[prev][0].setExpanded(False)
                row.setExpanded(True)
                self._expanded_by_category[entry.category] = path
                self._active_token_key = entry.key
                self._active_entry_path = path
                self._activate_entry_context(path)
                self._update_preview_header()
                scroll = self._cat_scrolls[entry.category]
                scroll.ensureWidgetVisible(row, 0, 40)
                # Focus primary inline editor control
                focus_target = ctx.get("edit") or ctx.get("spin")
                if focus_target is not None:
                    focus_target.setFocus()
        elif entry.category == "common" and entry.key == "materialMode":
            self.materialInlineFrame.show()
            self.commonMaterialBtn.setFocus()
        elif entry.category == "fonts":
            self.fontStackEditor.toggleFallbackBtn.setFocus()

    def _locate_first_error(self) -> None:
        if self._inline_errors:
            first_path = next(iter(self._inline_errors.keys()))
            self._jump_to_entry(first_path)
            return
        issues = validate_draft(self._history.current)
        for i in issues:
            if i.severity == "error":
                self._jump_to_diff_path(i.path)
                return

    # ------------------------------------------------------------------
    # Search across all categories
    # ------------------------------------------------------------------
    def _on_search_changed(self, text: str) -> None:
        q = text.strip()
        if not q:
            self.selectCategory(self._category_before_search)
            return
        if self.leftStack.currentIndex() != 5:
            self._category_before_search = self._active_category
        results = search_catalog(q, entries=self._catalog)
        if self.onlyModifiedCheck.isChecked():
            d = self._history.current
            results = [e for e in results if self._is_entry_modified(e, d)]

        # Clear old search result items cleanly
        self._search_result_buttons.clear()
        while self._search_results_layout.count():
            it = self._search_results_layout.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

        pal = self._chrome_pal
        if not results:
            self.searchResultHeader.setText(f"搜索「{q}」")
            self.searchEmptyFrame.show()
        else:
            self.searchEmptyFrame.hide()
            self.searchResultHeader.setText(f"找到 {len(results)} 项与「{q}」相关的设置")
            d = self._history.current
            for e in results[:60]:
                val = self._current_entry_display_value(e, d)
                mod = "  ● 已修改" if self._is_entry_modified(e, d) else ""
                btn = QPushButton(f"{e.fullPathLabel}\n当前：{val}{mod}", self._search_results_host)
                btn.setStyleSheet(
                    f"QPushButton {{ text-align: left; padding: 8px 10px; border: none; "
                    f"border-bottom: 1px solid {pal['border']}; background: transparent; color: {pal['fg']}; }}"
                    f"QPushButton:hover {{ background: {pal['btnHover']}; }}"
                )
                btn.setAccessibleName(f"{e.fullPathLabel}，当前 {val}")
                btn.clicked.connect(lambda _c=False, p=e.path: self._jump_to_entry(p))
                self._search_results_layout.addWidget(btn)
                self._search_result_buttons.append(btn)
            self._search_results_layout.addStretch(1)

        self.leftStack.setCurrentIndex(5)

    def _on_filter_modified_toggled(self, _checked: bool) -> None:
        if self.tokenSearch.text().strip():
            self._on_search_changed(self.tokenSearch.text())
        else:
            self._apply_modified_filter()

    def _is_entry_modified(self, e: SettingEntry, d: ThemeDraft) -> bool:
        if e.category == "colors":
            return self._base_draft.colors.get(e.key, {}) != d.colors.get(e.key, {})
        if e.category == "metrics":
            return (e.key in self._base_draft.metrics) != (e.key in d.metrics) or (
                e.key in d.metrics and self._base_draft.metrics.get(e.key) != d.metrics.get(e.key)
            )
        if e.category == "motion":
            return (e.key in self._base_draft.motionMs) != (e.key in d.motionMs) or (
                e.key in d.motionMs and self._base_draft.motionMs.get(e.key) != d.motionMs.get(e.key)
            )
        if e.key == "fontFamilies":
            return d.fontFamilies != self._base_draft.fontFamilies
        return getattr(d, e.key, None) != getattr(self._base_draft, e.key, None)

    def _current_entry_display_value(self, e: SettingEntry, d: ThemeDraft) -> str:
        if e.category == "colors":
            eff_theme = self._effective_preview_theme(d)
            return evaluate_draft_color(d, SemanticColor[e.key], eff_theme).name().upper()
        if e.category == "metrics":
            return f"{evaluate_draft_metric(d, e.key, 0)} px"
        if e.category == "motion":
            tok = MotionToken[e.key]
            ms = d.motionMs.get(tok.name, MOTION_DURATIONS[tok])
            return f"{ms} ms（已暂停）" if d.reducedMotion else f"{ms} ms"
        if e.key == "baseTheme":
            return BASE_THEME_LABELS.get(d.baseTheme or "auto", str(d.baseTheme))
        if e.key == "accentColor":
            return d.accentColor or ""
        if e.key == "density":
            return DENSITY_LABELS.get(DensityMode(d.density or "standard"), ("标准", ""))[0]
        if e.key == "materialMode":
            return material_mode_label(d.materialMode)[0]
        if e.key == "reducedMotion":
            return "开启" if d.reducedMotion else "关闭"
        if e.key == "fontFamilies":
            return ", ".join(d.fontFamilies or [])
        return ""
