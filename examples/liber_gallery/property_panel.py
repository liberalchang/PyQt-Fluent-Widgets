# coding:utf-8
"""Gallery right-side collapsible Property Editor panel (M17.2).

Uses ``PropertyGrid`` and ``FluentForm`` from ``qfluentwidgets`` to edit only
explicitly declared widget properties, validate before applying, roll back with
inline field error messages on failure, safely rebuild constructor-only options
while preserving state/focus, copy snippets or full runnable programs, and
export the active M13/designTokens theme configuration without introducing a
second color format.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    DataColumn,
    DataColumnType,
    FluentDataGrid,
    FluentForm,
    FluentIcon,
    FormFieldSpec,
    FormFieldType,
    NumberBox,
    PrimaryPushButton,
    PropertyGrid,
    PropertySpec,
    PropertyType,
    PushButton,
    SemanticColor,
    StatusLevel,
    Theme,
    colorToQss,
    density,
    designTokens,
    isDarkThemeMode,
    isReducedMotion,
    qconfig,
    semanticColor,
)

from .property_schemas import (
    ECHARTS_SCHEMA,
    FLUENT_DATA_GRID_SCHEMA,
    NUMBER_BOX_SCHEMA,
    WidgetPropertySchema,
    build_echarts_option_from_props,
    generate_full_program,
    generate_snippet,
    get_property_schema,
    validate_property_change,
)


def export_active_theme_payload(widget: Optional[QWidget] = None) -> Dict[str, Any]:
    """Export current designTokens / qconfig theme using the library's own format."""
    cur_theme = Theme.DARK if isDarkThemeMode() else Theme.LIGHT
    token_colors: Dict[str, str] = {}
    for tok in SemanticColor:
        try:
            token_colors[tok.name] = colorToQss(semanticColor(tok, theme=cur_theme, widget=widget))
        except Exception:
            continue
    return {
        "format": "qfluentwidgets.designTokens.v1",
        "theme": cur_theme.value,
        "themeColor": qconfig.themeColor.value.name().lower(),
        "density": density().value,
        "reducedMotion": bool(isReducedMotion()),
        "semanticColors": token_colors,
    }


def _to_property_spec(prop) -> PropertySpec:
    type_map = {
        "text": PropertyType.TEXT,
        "int": PropertyType.INT,
        "float": PropertyType.FLOAT,
        "bool": PropertyType.BOOL,
        "enum": PropertyType.ENUM,
    }
    return PropertySpec(
        key=prop.key,
        name=prop.label,
        group=prop.group,
        valueType=type_map[prop.valueType],
        default=prop.default,
        value=prop.default,
        description=prop.description,
        minimum=prop.minimum,
        maximum=prop.maximum,
        step=prop.step,
        decimals=prop.decimals,
        options=list(prop.options) if prop.options else None,
    )


class GalleryPropertyPanel(QWidget):
    """Collapsible property editor docked in LiberGalleryWindow's detailTabs."""

    propertyApplied = Signal(str, str, object)  # entry_id, key, value
    propertyRejected = Signal(str, str, str)    # entry_id, key, error_message
    codeUpdated = Signal(str)                   # new snippet code
    themeExported = Signal(str)                 # JSON string

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        on_code_updated: Optional[Callable[[str], None]] = None,
        on_status: Optional[Callable[[str], None]] = None,
    ):
        super().__init__(parent)
        self.setObjectName("GalleryPropertyPanel")
        self._on_code_updated = on_code_updated
        self._on_status = on_status

        self._entry_id: str = ""
        self._schema: Optional[WidgetPropertySchema] = None
        self._preview_widget: Optional[QWidget] = None
        self._values: Dict[str, Any] = {}
        # M11 reuse compatibility: remember user-edited property values per entry_id
        # so switching away and back keeps edits without storing untouched defaults.
        self._values_by_entry: Dict[str, Dict[str, Any]] = {}
        self._property_grid: Optional[PropertyGrid] = None
        self._note_form: Optional[FluentForm] = None
        self._grid_dirty = False
        self._updating_grid = False
        self._collapsed = False

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # Toolbar: collapse toggle, reset single/all, copy usage/full, export theme
        bar = QHBoxLayout()
        bar.setSpacing(6)

        self.toggleCollapseBtn = PushButton("收起属性", self)
        self.toggleCollapseBtn.setAccessibleName("收起或展开属性编辑区")
        self.toggleCollapseBtn.clicked.connect(self.toggleCollapsed)
        bar.addWidget(self.toggleCollapseBtn)

        self.titleLabel = BodyLabel("未选择可编辑控件", self)
        self.titleLabel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        bar.addWidget(self.titleLabel, 1)

        self.resetAllBtn = PushButton("恢复原例", self, FluentIcon.SYNC)
        self.resetAllBtn.setAccessibleName("恢复原例默认属性")
        self.resetAllBtn.clicked.connect(self.resetAll)
        bar.addWidget(self.resetAllBtn)

        self.copySnippetBtn = PushButton("复制用法", self, FluentIcon.COPY)
        self.copySnippetBtn.setAccessibleName("复制当前用法代码")
        self.copySnippetBtn.clicked.connect(self.copySnippet)
        bar.addWidget(self.copySnippetBtn)

        self.copyFullBtn = PrimaryPushButton("复制完整程序", self, FluentIcon.CODE)
        self.copyFullBtn.setAccessibleName("复制完整可运行程序")
        self.copyFullBtn.clicked.connect(self.copyFullProgram)
        bar.addWidget(self.copyFullBtn)

        self.exportThemeBtn = PushButton("导出主题", self, FluentIcon.PALETTE)
        self.exportThemeBtn.setAccessibleName("导出当前主题 JSON")
        self.exportThemeBtn.clicked.connect(self.copyThemeJson)
        bar.addWidget(self.exportThemeBtn)
        root.addLayout(bar)

        # Collapsible body containing PropertyGrid + FluentForm validation/summary bar
        self.bodyWidget = QWidget(self)
        self._body_layout = QVBoxLayout(self.bodyWidget)
        self._body_layout.setContentsMargins(0, 0, 0, 0)
        self._body_layout.setSpacing(6)

        self.emptyHintLabel = CaptionLabel(
            "当前条目暂未声明实时属性编辑项。首批支持：NumberBox、FluentDataGrid、EChartsWidget / ChartManager。",
            self.bodyWidget,
        )
        self.emptyHintLabel.setWordWrap(True)
        self._body_layout.addWidget(self.emptyHintLabel)

        self.errorLabel = CaptionLabel("", self.bodyWidget)
        self.errorLabel.setWordWrap(True)
        self.errorLabel.hide()
        self._body_layout.addWidget(self.errorLabel)

        # PropertyGrid and FluentForm are created lazily on first open (or explicit property access)
        # so switching Gallery entries on the default "代码" tab incurs zero editor construction cost.
        root.addWidget(self.bodyWidget, 1)
        self._set_controls_enabled(False)
        designTokens.subscribe(self, self._apply_theme_colors)
        self._apply_theme_colors()

    def _apply_theme_colors(self, *_args):
        err_color = colorToQss(semanticColor(SemanticColor.ERROR, widget=self))
        self.errorLabel.setStyleSheet(f"color: {err_color}; background: transparent;")

    @property
    def propertyGrid(self) -> PropertyGrid:
        self._ensure_editor_widgets()
        self._sync_ui_if_needed(force=True)
        assert self._property_grid is not None
        return self._property_grid

    @property
    def noteForm(self) -> FluentForm:
        self._ensure_editor_widgets()
        self._sync_ui_if_needed(force=True)
        assert self._note_form is not None
        return self._note_form

    def _is_editor_active(self) -> bool:
        return self.isVisible() and not self._collapsed

    def _ensure_editor_widgets(self):
        if self._property_grid is not None:
            return
        self._property_grid = PropertyGrid(
            showSearch=True,
            searchPlaceholder="搜索可编辑属性…",
            parent=self.bodyWidget,
        )
        self._property_grid.valueChanged.connect(self._on_grid_value_changed)
        self._property_grid.propertyReset.connect(self._on_grid_property_reset)
        self._property_grid.hide()
        self._body_layout.addWidget(self._property_grid, 1)

        self._note_form = FluentForm(
            fields=[
                FormFieldSpec(
                    key="hostNote",
                    label="运行前提",
                    fieldType=FormFieldType.TEXT,
                    default="",
                    readOnly=True,
                ),
            ],
            parent=self.bodyWidget,
        )
        self._note_form.hide()
        self._body_layout.addWidget(self._note_form)
        self._grid_dirty = self._schema is not None

    def _sync_ui_if_needed(self, *, force: bool = False):
        if not force and not self._is_editor_active():
            return
        if self._schema is None:
            if self._property_grid is not None:
                self._property_grid.clear()
                self._property_grid.hide()
            if self._note_form is not None:
                self._note_form.hide()
            self.emptyHintLabel.show()
            self._grid_dirty = False
            return

        if not self._grid_dirty and self._property_grid is not None:
            return

        self._ensure_editor_widgets()
        assert self._property_grid is not None and self._note_form is not None

        specs = [_to_property_spec(p) for p in self._schema.properties]
        self._updating_grid = True
        try:
            self._property_grid.setProperties(specs)
            self._property_grid.setValues(dict(self._values))
        finally:
            self._updating_grid = False

        note_parts: List[str] = []
        if self._schema.requiresParentWindow:
            note_parts.append("需要父窗口托管")
        if self._schema.optionalDep:
            note_parts.append(f"可选依赖：{self._schema.optionalDep}")
        if not note_parts:
            note_parts.append("基础依赖即可运行（无额外可选依赖）")
        self._note_form.setValues({"hostNote": " · ".join(note_parts)})

        self.emptyHintLabel.hide()
        self._property_grid.show()
        self._note_form.show()
        self._grid_dirty = False

    def showEvent(self, event):
        super().showEvent(event)
        if self._schema is not None and self._grid_dirty:
            self._sync_ui_if_needed()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def isCollapsed(self) -> bool:
        return self._collapsed

    def setCollapsed(self, collapsed: bool):
        self._collapsed = bool(collapsed)
        self.bodyWidget.setVisible(not self._collapsed)
        self.toggleCollapseBtn.setText("展开属性" if self._collapsed else "收起属性")
        if not self._collapsed and self._schema is not None and self._grid_dirty:
            self._sync_ui_if_needed()

    def toggleCollapsed(self):
        self.setCollapsed(not self._collapsed)

    def currentSchema(self) -> Optional[WidgetPropertySchema]:
        return self._schema

    def currentValues(self) -> Dict[str, Any]:
        return dict(self._values)

    def bindEntry(self, entry_id: str, preview_widget: Optional[QWidget]):
        """Bind a Gallery entry and its live preview widget to the property editor.

        When the property tab is hidden or collapsed, heavy PropertyGrid / FluentForm
        construction and population are deferred until the tab is actually shown.
        Previously edited values are still restored to the live preview and code view.
        """
        self._entry_id = str(entry_id or "")
        self._preview_widget = preview_widget
        self._schema = get_property_schema(self._entry_id)
        self.errorLabel.hide()
        self.errorLabel.setText("")

        if self._schema is None:
            self._values = {}
            self._grid_dirty = False
            if self._property_grid is not None:
                self._property_grid.clear()
                self._property_grid.hide()
            if self._note_form is not None:
                self._note_form.hide()
            self.emptyHintLabel.show()
            self.titleLabel.setText("无实时属性（可导出当前主题）")
            self._set_controls_enabled(False)
            return

        defaults = self._schema.defaults()
        saved = self._values_by_entry.get(self._entry_id)
        if saved is not None:
            merged = dict(defaults)
            for k, v in saved.items():
                ok, norm, _err = validate_property_change(self._schema, merged, k, v)
                if ok:
                    merged[k] = norm
            self._values = merged
            has_saved_edits = self._values != defaults
        else:
            self._values = dict(defaults)
            has_saved_edits = False

        self.emptyHintLabel.hide()
        self.titleLabel.setText(f"{self._schema.displayName} · 属性编辑")
        self._set_controls_enabled(True)
        self._grid_dirty = True

        if self._is_editor_active():
            self._sync_ui_if_needed()
            self._apply_all_to_preview(rebuild=False)
            self._emit_code()
        elif has_saved_edits:
            needs_rebuild = any(
                p.requiresRebuild and self._values.get(p.key) != defaults.get(p.key)
                for p in self._schema.properties
            )
            self._apply_all_to_preview(rebuild=needs_rebuild)
            self._emit_code()

    def setPropertyValue(self, key: str, value: Any) -> bool:
        """Programmatically validate & apply one declared property; returns False on rejection."""
        if self._schema is None:
            self._show_error("当前条目无可用属性定义")
            return False
        return self._try_apply_change(key, value, sync_grid=True)

    def resetProperty(self, key: str) -> bool:
        """Reset one declared property back to its schema default."""
        if self._schema is None:
            return False
        spec = self._schema.field_map().get(key)
        if spec is None:
            self._show_error(f"拒绝未声明的属性：{key}")
            return False
        return self._try_apply_change(key, spec.default, sync_grid=True)

    def resetAll(self):
        """Restore all properties of the active entry back to original defaults."""
        if self._schema is None:
            return
        self._values = self._schema.defaults()
        self._values_by_entry.pop(self._entry_id, None)
        if self._property_grid is not None and not self._grid_dirty:
            self._updating_grid = True
            try:
                self._property_grid.resetAll()
            finally:
                self._updating_grid = False
        self.errorLabel.hide()
        self.errorLabel.setText("")
        self._apply_all_to_preview(rebuild=True)
        self._emit_code()
        self._notify("已恢复原例默认属性")

    def currentSnippet(self) -> str:
        if self._schema is None:
            return ""
        return generate_snippet(self._schema, self._values)

    def currentFullProgram(self) -> str:
        if self._schema is None:
            return ""
        return generate_full_program(self._schema, self._values)

    def copySnippet(self) -> str:
        code = self.currentSnippet()
        if code:
            self._copy_to_clipboard(code)
            self._notify("已复制当前用法代码")
        return code

    def copyFullProgram(self) -> str:
        code = self.currentFullProgram()
        if code:
            self._copy_to_clipboard(code)
            self._notify("已复制完整可运行程序")
        return code

    def exportThemeJson(self) -> str:
        payload = export_active_theme_payload(self)
        return json.dumps(payload, ensure_ascii=False, indent=2)

    def copyThemeJson(self) -> str:
        raw = self.exportThemeJson()
        self._copy_to_clipboard(raw)
        self.themeExported.emit(raw)
        self._notify("已导出当前设计主题 JSON")
        return raw

    # ------------------------------------------------------------------
    # Validation & live preview synchronization
    # ------------------------------------------------------------------
    def _set_controls_enabled(self, enabled: bool):
        self.resetAllBtn.setEnabled(enabled)
        self.copySnippetBtn.setEnabled(enabled)
        self.copyFullBtn.setEnabled(enabled)

    def _show_error(self, message: str):
        self.errorLabel.setText(message)
        self.errorLabel.show()
        self._notify(message)

    def _notify(self, message: str):
        if callable(self._on_status):
            self._on_status(message)

    def _copy_to_clipboard(self, text: str):
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(text)

    def _emit_code(self):
        code = self.currentSnippet()
        if code:
            self.codeUpdated.emit(code)
            if callable(self._on_code_updated):
                self._on_code_updated(code)

    def _on_grid_value_changed(self, key: str, value: Any):
        if self._updating_grid or self._schema is None:
            return
        self._try_apply_change(key, value, sync_grid=False)

    def _on_grid_property_reset(self, key: str):
        if self._updating_grid or self._schema is None:
            return
        spec = self._schema.field_map().get(key)
        if spec is not None:
            self._try_apply_change(key, spec.default, sync_grid=False)

    def _rollback_grid_value(self, key: str, old_value: Any):
        if self._property_grid is None or self._grid_dirty:
            return
        self._updating_grid = True
        try:
            self._property_grid.setValue(key, old_value)
        finally:
            self._updating_grid = False

    def _try_apply_change(self, key: str, raw_value: Any, *, sync_grid: bool) -> bool:
        assert self._schema is not None
        ok, norm, err = validate_property_change(self._schema, self._values, key, raw_value)
        if not ok:
            old_val = self._values.get(key)
            if key in self._values:
                self._rollback_grid_value(key, old_val)
            self._show_error(err)
            self.propertyRejected.emit(self._entry_id, key, err)
            return False

        old_val = self._values.get(key)
        self._values[key] = norm
        self._values_by_entry[self._entry_id] = dict(self._values)
        spec = self._schema.field_map()[key]

        try:
            self._apply_all_to_preview(rebuild=bool(spec.requiresRebuild))
        except Exception as exc:
            # Roll back value on widget apply error
            self._values[key] = old_val
            self._values_by_entry[self._entry_id] = dict(self._values)
            self._rollback_grid_value(key, old_val)
            msg = f"应用属性 {spec.label} 失败，已回滚：{exc}"
            self._show_error(msg)
            self.propertyRejected.emit(self._entry_id, key, msg)
            return False

        if sync_grid and self._property_grid is not None and not self._grid_dirty:
            self._updating_grid = True
            try:
                self._property_grid.setValue(key, norm)
            finally:
                self._updating_grid = False

        self.errorLabel.hide()
        self.errorLabel.setText("")
        self._emit_code()
        self.propertyApplied.emit(self._entry_id, key, norm)
        return True

    def _apply_all_to_preview(self, *, rebuild: bool):
        if self._preview_widget is None or self._schema is None:
            return
        eid = self._schema.entryId
        if eid == NUMBER_BOX_SCHEMA.entryId:
            self._apply_number_box(self._preview_widget, self._values)
        elif eid == FLUENT_DATA_GRID_SCHEMA.entryId:
            self._apply_data_grid(self._preview_widget, self._values, rebuild=rebuild)
        elif eid == ECHARTS_SCHEMA.entryId:
            self._apply_echarts(self._preview_widget, self._values)

    @staticmethod
    def _apply_number_box(preview: QWidget, values: Dict[str, Any]):
        boxes = preview.findChildren(NumberBox)
        if not boxes:
            return
        box = boxes[0]
        box.setRange(float(values["minimum"]), float(values["maximum"]))
        box.setStep(float(values["step"]))
        box.setDecimals(int(values["decimals"]))
        box.setClampOnOutOfRange(bool(values["clampOnOutOfRange"]))
        box.setButtonsVisible(bool(values["buttonsVisible"]))
        box.setReadOnly(bool(values["readOnly"]))
        box.setPlaceholderText(str(values["placeholder"]))
        box.setValue(float(values["value"]))

    @staticmethod
    def _apply_data_grid(preview: QWidget, values: Dict[str, Any], *, rebuild: bool):
        grids = preview.findChildren(FluentDataGrid)
        if not grids:
            return
        grid = grids[0]
        want_checkable = bool(values["checkable"])
        src_model = grid.sourceModel()
        current_checkable = bool(src_model.isCheckable()) if hasattr(src_model, "isCheckable") else True

        if rebuild and want_checkable != current_checkable:
            # Preserve focus, records, filter, and selected IDs across rebuild
            fw = QApplication.focusWidget()
            had_focus = grid.hasFocus() or (fw is not None and grid.isAncestorOf(fw))
            saved_records = list(grid.records())
            saved_checked = list(grid.checkedRowIds()) if current_checkable else []
            layout = preview.layout()
            if layout is not None:
                cols = [
                    DataColumn("name", "名称", DataColumnType.TEXT, stretch=True, editable=True),
                    DataColumn("size_kb", "大小", DataColumnType.NUMBER, width=100, unit="KB", decimals=1, editable=True),
                    DataColumn(
                        "status",
                        "状态",
                        DataColumnType.STATUS,
                        width=96,
                        statusMap={"ready": "已就绪", "syncing": "同步中", "error": "异常"},
                        statusLevelMap={"ready": StatusLevel.SUCCESS, "syncing": StatusLevel.INFO, "error": StatusLevel.ERROR},
                    ),
                ]
                new_grid = FluentDataGrid(
                    columns=cols,
                    records=saved_records,
                    idField="id",
                    checkable=want_checkable,
                    editable=bool(values["editable"]),
                    showToolbar=bool(values["showToolbar"]),
                    showFooter=bool(values["showFooter"]),
                    parent=preview,
                )
                idx = layout.indexOf(grid)
                layout.removeWidget(grid)
                grid.setParent(None)
                grid.deleteLater()
                if idx >= 0:
                    layout.insertWidget(idx, new_grid, 1)
                else:
                    layout.addWidget(new_grid, 1)
                grid = new_grid
                if want_checkable and saved_checked:
                    grid.setCheckedIds(saved_checked)
                if had_focus:
                    grid.setFocus()

        grid.setEditable(bool(values["editable"]))
        grid.setToolbarVisible(bool(values["showToolbar"]))
        grid.setFooterVisible(bool(values["showFooter"]))
        grid.setAlternatingRowColors(bool(values["alternatingRowColors"]))
        grid.setShowHorizontalGridLines(bool(values["showHorizontalGridLines"]))
        grid.setShowVerticalGridLines(bool(values["showVerticalGridLines"]))
        grid.setRowHeight(int(values["rowHeight"]))
        col_keys = {c.key for c in grid.columns()}
        if "size_kb" in col_keys:
            grid.setColumnVisible("size_kb", bool(values["showSizeColumn"]))
        if "status" in col_keys:
            grid.setColumnVisible("status", bool(values["showStatusColumn"]))
        flt = str(values["filterText"])
        if grid.filterText() != flt:
            grid.setFilterText(flt)

    @staticmethod
    def _apply_echarts(preview: QWidget, values: Dict[str, Any]):
        opt = build_echarts_option_from_props(values, is_dark=isDarkThemeMode())
        # Record active option on preview so tests/UI inspect exact live config even in offscreen mode
        preview._active_echarts_option = opt
        mounted = getattr(preview, "_mounted_state", None)
        mgr = getattr(preview, "_chart_manager", None)
        info_lbl = getattr(preview, "_info_label", None)
        chart = mounted.get("chart") if isinstance(mounted, dict) else None
        if chart is not None and mgr is not None:
            mgr.update_chart("gallery_demo", opt)
            if info_lbl is not None:
                info_lbl.setText(f"已更新图表：{values['title']}（{values['chartType']}）")
        elif info_lbl is not None and not getattr(preview, "_cleaned", False):
            title = str(values["title"])
            ctype = str(values["chartType"])
            info_lbl.setText(
                f"当前待挂载图表配置：标题「{title}」· 类型 {ctype} · 系列「{values['seriesName']}」（挂载真实图表时即时应用）。"
            )
