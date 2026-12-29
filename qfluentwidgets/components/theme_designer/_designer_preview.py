# coding:utf-8
"""Internal compat JSON helpers, preview status, responsive layout, and chrome theme mixin."""

import json
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtWidgets import QFileDialog, QLineEdit, QMessageBox

from ...common.config import Theme, isDarkThemeMode, qconfig
from ...common.design_tokens import (
    MOTION_DURATIONS,
    MaterialMode,
    MotionToken,
    SemanticColor,
    colorToQss,
)
from ...common.theme_a11y import (
    audit_theme_contrast,
    detect_material_support,
    dpi_scale_snapshot,
)
from ...common.theme_draft import (
    BASIC_CONFIG_FIELDS,
    DraftValidationError,
    ThemeDraft,
    ValidationIssue,
    evaluate_draft_color,
    evaluate_draft_metric,
    save_draft_json,
    validate_draft,
    validate_draft_dict,
)
from .catalog import CATALOG_BY_PATH, MOTION_LABELS
from .editors import chrome_palette
from .material_bridge import (
    enum_supports_extended_modes,
    get_surface_color,
    normalize_legacy_draft_dict,
    probe_local_blur_dependencies,
    probe_system_restrictions,
)


def _validate_draft_compat(draft: ThemeDraft) -> List[ValidationIssue]:
    """Validate draft while tolerating extended contract material modes (auto/mica_alt) pre-merge."""
    if enum_supports_extended_modes() or draft.materialMode not in ("auto", "mica_alt"):
        return validate_draft(draft)
    probe = draft.copy()
    probe.materialMode = MaterialMode.MICA.value if draft.materialMode == "mica_alt" else MaterialMode.SOLID.value
    return validate_draft(probe)


def parse_compat_draft_json(text: str) -> Tuple[Optional[ThemeDraft], List[ValidationIssue]]:
    """Parse draft JSON with legacy field compatibility (missing materialMode stays inherit)."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [ValidationIssue("error", "$", f"JSON 解析失败：{exc.msg}（第 {exc.lineno} 行第 {exc.colno} 列）")]
    normalized, notes = normalize_legacy_draft_dict(raw)
    ext_mode: Optional[str] = None
    if isinstance(normalized, dict) and not enum_supports_extended_modes():
        mat_val = normalized.get("materialMode")
        if isinstance(mat_val, str) and mat_val in ("auto", "mica_alt"):
            ext_mode = mat_val
            normalized = dict(normalized)
            normalized["materialMode"] = MaterialMode.MICA.value if mat_val == "mica_alt" else MaterialMode.SOLID.value
    draft, issues = validate_draft_dict(normalized)
    if draft is not None and ext_mode is not None:
        draft.materialMode = ext_mode
    for note in notes:
        issues.append(ValidationIssue("warning", "materialMode", note))
    return draft, issues


def load_compat_draft_json(path: str) -> Tuple[Optional[ThemeDraft], List[ValidationIssue]]:
    p = Path(path)
    if not p.exists():
        return None, [ValidationIssue("error", str(p), "文件不存在")]
    try:
        content = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return None, [ValidationIssue("error", str(p), f"读取文件失败：{exc}")]
    return parse_compat_draft_json(content)


class _DesignerPreviewMixin:
    """Plain Python mixin for preview header, inspection, status bar, I/O, responsive layout, and chrome theme.

    Declares NO PySide6 Signal attributes (all Signals live on ThemeDesignerWidget).
    """

    def _update_preview_header(self) -> None:
        eff_theme = self._effective_preview_theme(self._active_preview_draft())
        theme_zh = "深色" if eff_theme == Theme.DARK else "浅色"
        if self._active_category == "motion":
            exp = self._expanded_by_category.get("motion") or "motionMs.PRESS"
            tok_name = exp.split(".", 1)[-1]
            if tok_name in MotionToken.__members__:
                zh = MOTION_LABELS[MotionToken[tok_name]][0]
                self.previewScopeLabel.setText(f"实时预览 · {zh}")
                return
        self.previewScopeLabel.setText(f"实时预览 · {theme_zh}")

    def _update_inspection_info(self) -> None:
        d = self._active_preview_draft()
        eff_theme = self._effective_preview_theme(d)
        theme_zh = "深色" if eff_theme == Theme.DARK else "浅色"
        checks = audit_theme_contrast(eff_theme, widget=self.previewContainer)
        failed = [c for c in checks if not c.passed]
        if failed:
            self.inspectBtn.setText(f"检查详情（{len(failed)} 项提醒）")
            self.inspectBtn.setToolTip(f"有 {len(failed)} 项对比度提醒，点击查看")
        else:
            self.inspectBtn.setText("检查详情")
            self.inspectBtn.setToolTip("对比度、DPI、字体与材质检查（只读）")

        if self.inspectionDrawer.isVisible():
            caps = detect_material_support()
            eff_mat, note = self._format_material_status(d.materialMode)
            entry = CATALOG_BY_PATH.get(self._active_entry_path)
            key_info = f"{entry.path} ({entry.zhName})" if entry else self._active_entry_path
            self.inspectionDrawer.updateInfo(
                theme_label=theme_zh,
                checks=checks,
                dpi=dpi_scale_snapshot(self.previewContainer),
                requested_material=d.materialMode,
                effective_material=eff_mat,
                material_note=note,
                caps=caps,
                active_key_info=key_info,
                material_snapshot=self._material_snapshot,
                window_reports=self._window_apply_reports,
                local_blur_info=probe_local_blur_dependencies(),
                restrictions=probe_system_restrictions(
                    self,
                    caps=caps,
                    snapshot=self._material_snapshot,
                    effects_checker=self._effects_checker,
                ),
            )

    def _update_narrow_feedback(self) -> None:
        d = self._active_preview_draft()
        eff_theme = self._effective_preview_theme(d)
        c = evaluate_draft_color(d, SemanticColor.ACCENT, eff_theme)
        self.narrowSwatch.setStyleSheet(
            f"background: {c.name()}; border: 1px solid rgba(128,128,128,0.5); border-radius: 4px;"
        )
        entry = CATALOG_BY_PATH.get(self._active_entry_path)
        if entry and entry.category == "motion" and entry.key in MotionToken.__members__:
            tok = MotionToken[entry.key]
            ms = 0 if d.reducedMotion else d.motionMs.get(tok.name, MOTION_DURATIONS[tok])
            self.narrowSummaryLabel.setText(f"{entry.zhName}：{ms} ms")
        elif entry and entry.category == "metrics":
            val = evaluate_draft_metric(d, entry.key, 0)
            self.narrowSummaryLabel.setText(f"{entry.zhName}：{val} px")
        else:
            self.narrowSummaryLabel.setText(f"主题色 {d.accentColor or ''} · {'深色' if eff_theme == Theme.DARK else '浅色'}")

    def _update_status_bar(self, issues: List[ValidationIssue]) -> None:
        diffs = self._pending_diffs()
        n_diff = len(diffs)
        self.pendingLabel.setText(f"待应用变更：{n_diff} 项")
        if n_diff == 0:
            self.changeListBtn.setText("暂无修改")
            self.changeListBtn.setEnabled(False)
            if self.changeListPanel.isVisible():
                self.changeListBtn.setChecked(False)
        else:
            self.changeListBtn.setText(f"查看 {n_diff} 项修改")
            self.changeListBtn.setEnabled(True)
            if self.changeListPanel.isVisible():
                self.changeListPanel.setDiffs(diffs)

        errors = [i for i in issues if i.severity == "error"]
        has_inline_err = bool(self._inline_errors)
        has_any_err = bool(errors) or has_inline_err

        # Determine dynamic config-save applicability
        changed_roots = {item.path.split(".", 1)[0] for item in diffs}
        has_basic = bool(changed_roots & BASIC_CONFIG_FIELDS)
        has_non_basic = bool(changed_roots - BASIC_CONFIG_FIELDS)

        if n_diff == 0:
            self.saveConfigCheck.setEnabled(True)
            self.saveConfigCheck.setToolTip("仅保存外观模式、主题色与字体栈；其余设置请导出草稿")
        elif has_basic:
            self.saveConfigCheck.setEnabled(True)
            if has_non_basic:
                self.saveConfigCheck.setToolTip("仅外观模式、主题色与字体栈会写入配置；其余设置请导出草稿")
        else:
            self.saveConfigCheck.setEnabled(False)
            self.saveConfigCheck.setToolTip("当前修改不包含基础配置字段；要保留这些设置，请导出草稿")

        # Bottom status text priority: config save failure > input error > save scope hint
        self.locateErrorBtn.setVisible(has_any_err)
        self.retrySaveBtn.setVisible(bool(self._config_save_failed_error))

        pal = self._chrome_pal
        if self._config_save_failed_error:
            self.validationLabel.setText(f"已应用，配置未保存：{self._config_save_failed_error}")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['error']};")
        elif has_inline_err:
            first_msg = next(iter(self._inline_errors.values()))
            self.validationLabel.setText(f"输入有误：{first_msg}")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['error']};")
        elif errors:
            self.validationLabel.setText(f"校验失败：{errors[0].message}")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['error']};")
        elif n_diff > 0 and has_basic and has_non_basic:
            self.validationLabel.setText("其余设置请导出草稿")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        elif n_diff > 0 and not has_basic:
            self.validationLabel.setText("要保留这些设置，请导出草稿")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        elif self._exported_since_last_change:
            self.validationLabel.setText("已导出草稿，尚未应用到当前界面")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['warning']};")
        else:
            self.validationLabel.setText("")
            self.validationLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")

        self.applyBtn.setEnabled(n_diff > 0 and not has_any_err)
        self.exportBtn.setEnabled(not has_any_err)
        self.undoBtn.setEnabled(self._history.canUndo())
        self.redoBtn.setEnabled(self._history.canRedo())

    def _on_preview_mode_changed(self, _idx: int) -> None:
        self._preview_theme_mode = str(self.previewModeCombo.currentData() or "follow")
        # Strictly view-only — zero draft mutation, zero history!
        self._sync_all_views()
        self._apply_preview()

    def _on_compare_toggled(self, checked: bool) -> None:
        # Strictly view-only — zero draft mutation, zero history!
        self._comparing_original = bool(checked)
        self.compareBtn.setText("返回修改后" if checked else "查看原效果")
        self.originalBanner.setVisible(checked)
        self._apply_preview()

    def _on_inspect_toggled(self, checked: bool) -> None:
        self.inspectionDrawer.setVisible(bool(checked))
        if checked:
            self._update_inspection_info()

    def _on_change_list_toggled(self, checked: bool) -> None:
        self.changeListPanel.setVisible(bool(checked))
        if checked:
            self.changeListPanel.setDiffs(self._pending_diffs())

    def _on_example_state_clicked(self, state: str) -> None:
        # Only affects sample visuals — zero draft mutation, zero history!
        self.specimenPanel.setExampleState(state)

    def _switch_preview_source(self, idx: int) -> None:
        if idx < self.previewStack.count():
            self.previewStack.setCurrentIndex(idx)

    # ------------------------------------------------------------------
    # Keyboard shortcuts (respect text input undo/redo priority)
    # ------------------------------------------------------------------
    def _focus_search(self) -> None:
        if self.isNarrowMode() and self._narrow_page != "settings":
            self.showNarrowPage("settings")
        self.tokenSearch.setFocus()
        self.tokenSearch.selectAll()

    def _handle_undo_shortcut(self) -> None:
        fw = self.focusWidget()
        if isinstance(fw, QLineEdit) and fw.isUndoAvailable():
            fw.undo()
            return
        self.undo()

    def _handle_redo_shortcut(self) -> None:
        fw = self.focusWidget()
        if isinstance(fw, QLineEdit) and fw.isRedoAvailable():
            fw.redo()
            return
        self.redo()

    # ------------------------------------------------------------------
    # Import / Export / Retry save
    # ------------------------------------------------------------------
    def _on_import_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入主题草稿 JSON", "", "JSON 文件 (*.json)")
        if not path:
            return
        draft, issues = load_compat_draft_json(path)
        errors = [i for i in issues if i.severity == "error"]
        warns = [i for i in issues if i.severity == "warning"]
        if draft is None or errors:
            msg = "\n".join(i.format() for i in errors) or "无法解析主题草稿文件"
            QMessageBox.warning(self, "导入被拒绝", msg)
            return
        self.importDraftObject(draft, warnings=warns, confirm=True)

    def _on_export_clicked(self) -> None:
        if self._inline_errors:
            QMessageBox.warning(self, "无法导出", "请先修正当前输入错误后再导出草稿。")
            self._locate_first_error()
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出主题草稿 JSON", "theme-draft.json", "JSON 文件 (*.json)")
        if not path:
            return
        try:
            issues = _validate_draft_compat(self._history.current)
            if any(i.severity == "error" for i in issues):
                raise DraftValidationError(issues)
            save_draft_json(self._history.current, path, validate=False)
            self._exported_since_last_change = True
            self._update_status_bar(issues)
        except (DraftValidationError, OSError) as exc:
            QMessageBox.warning(self, "导出失败", f"保存 JSON 草稿失败：{exc}\n草稿已保留，可稍后重试。")

    def _retry_config_save(self) -> None:
        try:
            qconfig.save()
            self._config_save_failed_error = None
        except Exception as exc:
            self._config_save_failed_error = str(exc)
        self._update_status_bar(validate_draft(self._history.current))

    # ------------------------------------------------------------------
    # Responsive layout across ≥1080 / 860–1079 / <860
    # ------------------------------------------------------------------
    def _toggle_narrow_drawer(self) -> None:
        if self._narrow_page == "settings":
            self.showNarrowPage("preview")
        else:
            self.showNarrowPage("settings")

    def _update_responsive_layout(self) -> None:
        w = self.width()
        if w >= self.WIDE_BREAKPOINT:
            tier = "wide"
        elif w >= self.NARROW_BREAKPOINT:
            tier = "medium"
        else:
            tier = "narrow"

        if tier == self._active_layout_tier:
            return
        self._active_layout_tier = tier

        if tier == "wide":
            self.narrowSwitchWrap.hide()
            self.drawerToggleBtn.hide()
            self.narrowFeedbackBar.hide()
            self.importBtn.show()
            self.exportBtn.show()
            self.moreMenuBtn.hide()
            self.leftPane.setMinimumWidth(320)
            self.leftPane.setMaximumWidth(440)
            self.leftPane.show()
            self.rightPane.show()
            self.splitter.setSizes([360, max(500, w - 390)])
        elif tier == "medium":
            self.narrowSwitchWrap.hide()
            self.drawerToggleBtn.hide()
            self.narrowFeedbackBar.hide()
            self.importBtn.hide()
            self.exportBtn.hide()
            self.moreMenuBtn.show()
            self.leftPane.setMinimumWidth(290)
            self.leftPane.setMaximumWidth(340)
            self.leftPane.show()
            self.rightPane.show()
            self.splitter.setSizes([312, max(400, w - 340)])
        else:
            self.narrowSwitchWrap.show()
            self.drawerToggleBtn.hide()
            self.narrowFeedbackBar.show()
            self.importBtn.hide()
            self.exportBtn.hide()
            self.moreMenuBtn.show()
            self.leftPane.setMinimumWidth(0)
            self.leftPane.setMaximumWidth(16777215)
            self.showNarrowPage(self._narrow_page)

    def _apply_host_chrome_theme(self) -> None:
        """Keep designer chrome aligned with the HOST app theme (never the local preview toggle)."""
        if self._cleaned:
            return
        dark = isDarkThemeMode()
        pal = chrome_palette(dark)
        self._chrome_pal = pal
        # If native Mica/Acrylic backdrop is active on the window, resolve translucent surfaces via surface bridge
        if self._backdrop_translucent:
            host_theme = Theme.DARK if dark else Theme.LIGHT
            bg = "transparent"
            panel_c, _ = get_surface_color(
                self, "card", "normal", theme=host_theme,
                resolver=self._surface_resolver, effects_checker=lambda _w: True,
            )
            btn_c, _ = get_surface_color(
                self, "input", "normal", theme=host_theme,
                resolver=self._surface_resolver, effects_checker=lambda _w: True,
            )
            hover_c, _ = get_surface_color(
                self, "popup", "normal", theme=host_theme,
                resolver=self._surface_resolver, effects_checker=lambda _w: True,
            )
            panel_bg = colorToQss(panel_c)
            btn_bg = colorToQss(btn_c)
            btn_hover = colorToQss(hover_c)
        else:
            bg = pal["bg"]
            panel_bg = pal["panelBg"]
            btn_bg = pal["btnBg"]
            btn_hover = pal["btnHover"]
        fg = pal["fg"]
        muted = pal["muted"]
        border = pal["border"]
        sel_bg = pal["selBg"]
        sel_fg = pal["selFg"]
        sel_border = pal["selBorder"]

        from ...common.material_surface import is_high_contrast
        from ...common.theme_qss_adapter import build_scrollbar_qss

        eff_theme = Theme.DARK if dark else Theme.LIGHT
        is_hc = is_high_contrast(self)
        tbl_bw = 2 if is_hc else 1
        self.setStyleSheet(
            f"#M13ThemeDesignerWidget {{ background-color: {bg}; color: {fg}; }}"
            f"#M13DesignerTopBar, #M13DesignerBottomBar {{ background-color: {panel_bg}; color: {fg}; border: 1px solid {border}; border-radius: 6px; }}"
            f"#M13DesignerLeftPane {{ background-color: {panel_bg}; color: {fg}; border: 1px solid {border}; border-radius: 6px; padding: 6px; }}"
            f"#M13DesignerLeftPane QScrollArea, #M13DesignerLeftPane QScrollArea > QWidget > QWidget {{ background-color: transparent; color: {fg}; }}"
            f"#M13DesignerRightPane {{ background-color: transparent; color: {fg}; }}"
            f"#M13DesignerTopBar QLabel, #M13DesignerBottomBar QLabel, #M13DesignerLeftPane QLabel, "
            f"#M13DesignerRightPane > QLabel, #M13InspectionDrawer QLabel, #M13ChangeListPanel QLabel {{ color: {fg}; }}"
            f"#M13DesignerTopBar QPushButton, "
            f"#M13DesignerLeftPane QPushButton, #M13DesignerRightPane > QPushButton, "
            f"#M13DesignerBottomBar QPushButton {{ background-color: {btn_bg}; color: {fg}; border: 1px solid {border}; border-radius: 5px; padding: 4px 10px; }}"
            f"#M13DesignerTopBar QPushButton:hover, #M13DesignerLeftPane QPushButton:hover, "
            f"#M13DesignerBottomBar QPushButton:hover {{ background-color: {btn_hover}; }}"
            f"#M13DesignerTopBar QPushButton:checked, #M13DesignerLeftPane QPushButton:checked, "
            f"#M13DesignerRightPane QPushButton:checked {{ background-color: {sel_bg}; color: {sel_fg}; border: 1px solid {sel_border}; font-weight: 600; }}"
            f"#M13DesignerTopBar QPushButton:disabled, #M13DesignerBottomBar QPushButton:disabled {{ color: {muted}; opacity: 0.6; }}"
            f"#M13DesignerLeftPane QLineEdit {{ background-color: {btn_bg}; color: {fg}; border: 1px solid {border}; border-radius: 4px; padding: 4px 8px; }}"
            f"#M13DesignerLeftPane QLineEdit:focus {{ border: 2px solid {sel_border}; }}"
            f"#M13DesignerLeftPane QCheckBox, #M13DesignerBottomBar QCheckBox, "
            f"#M13ThemeDesignerWidget QCheckBox {{ color: {fg}; spacing: 6px; }}"
            f"#M13ChangeListPanel QTableWidget, #M13InspectionDrawer QTableWidget {{ background-color: {panel_bg}; alternate-background-color: {pal['bg']}; color: {fg}; border: {tbl_bw}px solid {border}; gridline-color: {border}; selection-background-color: {sel_bg}; selection-color: {sel_fg}; }}"
            f"#M13ChangeListPanel QTableWidget::item, #M13InspectionDrawer QTableWidget::item {{ color: {fg}; padding: 2px 6px; }}"
            f"#M13ChangeListPanel QHeaderView::section, #M13InspectionDrawer QHeaderView::section {{ background-color: {pal['bg']}; color: {fg}; border: none; border-bottom: 1px solid {border}; border-right: 1px solid {border}; padding: 4px 6px; }}"
            f"#M13ChangeListPanel QTableCornerButton::section, #M13InspectionDrawer QTableCornerButton::section {{ background-color: {pal['bg']}; border: none; border-bottom: 1px solid {border}; }}\n"
            + build_scrollbar_qss(self, theme=eff_theme, scope="#M13ThemeDesignerWidget")
        )
        # Ensure checkbox text & indicator remain clearly visible under Windows native style in dark mode
        cb_ind = (
            f"QCheckBox {{ color: {fg}; spacing: 6px; }}"
            f"QCheckBox::indicator {{ width: 15px; height: 15px; border: 1px solid {pal['checkboxBorder']}; "
            f"border-radius: 3px; background: {pal['checkboxBg']}; }}"
            f"QCheckBox::indicator:checked {{ background: #0078D4; border: 1px solid #0078D4; }}"
        )
        for cb in (self.onlyModifiedCheck, self.reducedMotionCheck, self.motionReducedCheck, self.saveConfigCheck):
            cb.setStyleSheet(cb_ind)

        # Dynamic semantic colors for secondary hints, links, warnings, errors, and banners
        muted_css = f"font-size: 12px; color: {muted};"
        self.previewNoteLabel.setStyleSheet(muted_css)
        self.previewSourceNote.setStyleSheet(f"font-size: 11px; color: {muted};")
        self.accentHexLabel.setStyleSheet(muted_css)
        self._ac_hint_label.setStyleSheet(muted_css)
        self._rm_hint_label.setStyleSheet(muted_css)
        self.materialStatusLabel.setStyleSheet(f"font-size: 12px; color: {muted}; background: transparent;")
        self.searchResultHeader.setStyleSheet(muted_css)
        self.commonFontValueLabel.setStyleSheet(f"color: {muted};")
        self.commonMaterialValueLabel.setStyleSheet(f"color: {muted};")
        for mb in self._material_btns.values():
            d_lbl = mb.property("_m13DescLabel")
            t_lbl = mb.property("_m13TitleLabel")
            if d_lbl is not None:
                d_lbl.setStyleSheet(f"font-size: 11px; color: {muted}; border: none; background: transparent;")
            if t_lbl is not None:
                t_lbl.setStyleSheet(f"color: {sel_fg if mb.isChecked() else fg}; border: none; background: transparent;")
        self.viewCustomMetricsBtn.setStyleSheet(
            f"text-align: left; color: {pal['link']}; font-size: 12px; padding: 2px 0; border: none; background: transparent;"
        )
        self.locateErrorBtn.setStyleSheet(f"color: {pal['error']}; font-weight: 600;")
        self.originalBanner.setStyleSheet(
            f"background: {pal['warningBg']}; color: {pal['warningFgOnBg']}; "
            f"border: 1px solid {pal['warningBorder']}; border-radius: 5px; padding: 4px 8px; font-weight: 600;"
        )
        self.commonAccentOverrideNote.setStyleSheet(
            f"background: {pal['warningBg']}; border: 1px solid {pal['warningBorder']}; border-radius: 5px;"
        )
        self.commonAccentOverrideLabel.setStyleSheet(
            f"border: none; background: transparent; font-size: 12px; color: {pal['warningFgOnBg']};"
        )

        # Update all existing inline rows & nested editor widgets immediately
        for row, ctx in self._color_rows.values():
            row.applyTheme(pal)
            ctx["overrideBanner"].setStyleSheet(f"font-size: 12px; color: {pal['warning']};")
            ctx["errLabel"].setStyleSheet(f"font-size: 12px; color: {pal['error']};")
        for row, _ctx in self._metric_rows.values():
            row.applyTheme(pal)
        for row, ctx in self._motion_rows.values():
            row.applyTheme(pal)
            ctx["slider"].applyTheme(pal)
            ctx["note"].setStyleSheet(f"font-size: 12px; color: {pal['warning']};")

        # Update existing search result buttons if visible
        sr_css = (
            f"QPushButton {{ text-align: left; padding: 8px 10px; border: none; "
            f"border-bottom: 1px solid {border}; background: transparent; color: {fg}; }}"
            f"QPushButton:hover {{ background: {btn_hover}; }}"
        )
        for btn in self._search_result_buttons:
            try:
                btn.setStyleSheet(sr_css)
            except RuntimeError:
                pass

        self.fontStackEditor.applyTheme(pal)
        self.inspectionDrawer.applyTheme(pal)

        # Keep primary Apply button & accent swatches styled cleanly over chrome QSS
        self.applyBtn.setStyleSheet(
            "QPushButton { background-color: #0078D4; color: #FFFFFF; border: none; "
            "border-radius: 5px; padding: 6px 16px; font-weight: 600; }"
            "QPushButton:disabled { background-color: rgba(128,128,128,0.28); color: rgba(128,128,128,0.85); }"
            "QPushButton:hover:!disabled { background-color: #106EBE; }"
            f"QPushButton:focus {{ border: 2px solid {pal['selBorder']}; }}"
        )
        self.accentPicker.setDarkChrome(dark)
        self.colorsAccentPicker.setDarkChrome(dark)
        # Re-sync legacy backdrop dark/light mode only when unified controller is not attached
        self._apply_legacy_backdrop_if_needed(dark)
        # Re-apply dynamic status label color
        self._update_status_bar(_validate_draft_compat(self._history.current))
