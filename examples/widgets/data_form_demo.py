# coding:utf-8
"""M4 数据与表单组合示例：安全内存文件管理页（FluentDataGrid + PropertyGrid + FluentForm）。"""
from datetime import datetime
from enum import Enum
from pathlib import Path
import sys
from typing import Any, Dict, List

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    CardWidget,
    ComboBox,
    DataColumn,
    DataColumnType,
    DensityMode,
    FluentDataGrid,
    FluentForm,
    FluentIcon,
    FormFieldSpec,
    FormFieldType,
    PrimaryPushButton,
    PropertyGrid,
    PropertySpec,
    PropertyType,
    PushButton,
    SemanticColor,
    StatusBar,
    StatusLevel,
    Theme,
    colorToQss,
    designTokens,
    semanticColor,
    toggleTheme,
    setDensity,
    setTheme,
)


class FileCategory(Enum):
    DOCUMENT = "文档"
    CONFIG = "配置"
    POINT_CLOUD = "点云"
    IMAGE = "图像"
    LOG = "日志"


class FileStatus(Enum):
    READY = "ready"
    SYNCING = "syncing"
    LOCKED = "locked"
    ERROR = "error"


STATUS_LABELS = {
    FileStatus.READY.value: "已就绪",
    FileStatus.SYNCING.value: "同步中",
    FileStatus.LOCKED.value: "已锁定",
    FileStatus.ERROR.value: "异常",
}

STATUS_LEVELS = {
    FileStatus.READY.value: StatusLevel.SUCCESS,
    FileStatus.SYNCING.value: StatusLevel.INFO,
    FileStatus.LOCKED.value: StatusLevel.WARNING,
    FileStatus.ERROR.value: StatusLevel.ERROR,
}


def build_sample_files() -> List[Dict[str, Any]]:
    """Return safe in-memory mock file records (no real filesystem access)."""
    return [
        {
            "id": 101,
            "name": "config.json",
            "category": FileCategory.CONFIG,
            "size_kb": 12.5,
            "mtime": datetime(2026, 12, 22, 18, 10),
            "status": FileStatus.READY.value,
            "readonly": False,
            "retention_days": 30,
            "owner": "liber",
        },
        {
            "id": 102,
            "name": "warehouse_map.pcd",
            "category": FileCategory.POINT_CLOUD,
            "size_kb": 4280.0,
            "mtime": datetime(2026, 12, 23, 10, 30),
            "status": FileStatus.SYNCING.value,
            "readonly": False,
            "retention_days": 90,
            "owner": "lidar-team",
        },
        {
            "id": 103,
            "name": "calibration_report.pdf",
            "category": FileCategory.DOCUMENT,
            "size_kb": 318.2,
            "mtime": datetime(2026, 12, 21, 9, 45),
            "status": FileStatus.LOCKED.value,
            "readonly": True,
            "retention_days": 180,
            "owner": "qa",
        },
        {
            "id": 104,
            "name": "frame_0042.png",
            "category": FileCategory.IMAGE,
            "size_kb": 956.8,
            "mtime": datetime(2026, 12, 23, 14, 15),
            "status": FileStatus.READY.value,
            "readonly": False,
            "retention_days": 14,
            "owner": "vision",
        },
        {
            "id": 105,
            "name": "nav_runtime.log",
            "category": FileCategory.LOG,
            "size_kb": 88.0,
            "mtime": datetime(2026, 12, 24, 8, 5),
            "status": FileStatus.ERROR.value,
            "readonly": False,
            "retention_days": 7,
            "owner": "system",
        },
        {
            "id": 106,
            "name": "readme_zh.md",
            "category": FileCategory.DOCUMENT,
            "size_kb": 6.4,
            "mtime": datetime(2026, 12, 20, 16, 20),
            "status": FileStatus.READY.value,
            "readonly": False,
            "retention_days": 365,
            "owner": "docs",
        },
    ]


class FileManagerM4Demo(QWidget):
    """Runnable M4 file-management demo combining FluentDataGrid, PropertyGrid, and FluentForm."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("M4 数据与表单组合示例 — 文件管理（内存数据）")
        self.resize(1240, 760)
        self._next_id = 200
        self._active_row_id = None
        self._initial_records = build_sample_files()
        self._syncing_props = False
        self._last_prop_size_unit = "KB"

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 0)
        root.setSpacing(10)

        root.addWidget(self._build_header_bar())

        splitter = QSplitter(Qt.Horizontal, self)
        splitter.setChildrenCollapsible(False)

        # Left: FluentDataGrid
        grid_card = CardWidget(splitter)
        grid_layout = QVBoxLayout(grid_card)
        grid_layout.setContentsMargins(12, 12, 12, 12)
        grid_layout.setSpacing(8)

        action_bar = QHBoxLayout()
        action_bar.addWidget(QLabel("文件列表（双击可编辑大小/保留天数，点击表头三态排序）"))
        action_bar.addStretch(1)

        self.mark_ready_btn = PushButton("批选设为就绪", grid_card, FluentIcon.ACCEPT)
        self.mark_ready_btn.clicked.connect(self._batch_mark_ready)
        action_bar.addWidget(self.mark_ready_btn)

        self.delete_checked_btn = PushButton("删除勾选", grid_card, FluentIcon.DELETE)
        self.delete_checked_btn.clicked.connect(self._batch_delete_checked)
        action_bar.addWidget(self.delete_checked_btn)

        self.restore_demo_btn = PushButton("恢复示例数据", grid_card, FluentIcon.SYNC)
        self.restore_demo_btn.clicked.connect(self._restore_all_data)
        action_bar.addWidget(self.restore_demo_btn)
        grid_layout.addLayout(action_bar)

        self.grid = FluentDataGrid(
            columns=self._build_columns(),
            records=self._initial_records,
            idField="id",
            checkable=True,
            editable=True,
            parent=grid_card,
        )
        self.grid.setSearchPlaceholder("搜索文件名、负责人、状态…")
        self.grid.currentRecordChanged.connect(self._on_current_record_changed)
        self.grid.cellEdited.connect(self._on_cell_edited)
        self.grid.editRejected.connect(
            lambda rid, col, err: self.status_bar.showMessage(f"编辑被拒绝 (ID={rid}, {col}): {err}", 4000)
        )
        self.grid.checkedChanged.connect(
            lambda ids: self.status_bar.showMessage(f"当前已勾选 {len(ids)} 项：{ids}", 2500)
        )
        grid_layout.addWidget(self.grid, 1)

        # Right: PropertyGrid + FluentForm
        right_panel = QWidget(splitter)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        prop_card = CardWidget(right_panel)
        pc_layout = QVBoxLayout(prop_card)
        pc_layout.setContentsMargins(12, 10, 12, 10)
        pc_layout.setSpacing(6)

        prop_head = QHBoxLayout()
        self.prop_title = QLabel("选中文件属性")
        prop_head.addWidget(self.prop_title)
        prop_head.addStretch(1)
        self.reset_props_btn = PushButton("恢复默认", prop_card)
        self.reset_props_btn.clicked.connect(self._reset_active_properties)
        prop_head.addWidget(self.reset_props_btn)
        pc_layout.addLayout(prop_head)

        self.prop_grid = PropertyGrid(properties=self._build_properties(), parent=prop_card)
        self.prop_grid.valueChanged.connect(self._on_property_changed)
        self.prop_grid.unitChanged.connect(self._on_property_unit_changed)
        self.prop_grid.propertyReset.connect(self._on_property_reset)
        pc_layout.addWidget(self.prop_grid, 1)
        right_layout.addWidget(prop_card, 1)

        form_card = CardWidget(right_panel)
        fc_layout = QVBoxLayout(form_card)
        fc_layout.setContentsMargins(12, 10, 12, 10)
        fc_layout.setSpacing(6)
        fc_layout.addWidget(QLabel("新建文件记录（必填校验与字段联动）"))

        self.form_scroll = QScrollArea(form_card)
        self.form_scroll.setWidgetResizable(True)
        self.form_scroll.setFrameShape(QScrollArea.NoFrame)
        self.create_form = FluentForm(fields=self._build_form_fields(), parent=self.form_scroll)
        self.form_scroll.setWidget(self.create_form)
        fc_layout.addWidget(self.form_scroll, 1)

        form_btns = QHBoxLayout()
        self.submit_btn = PrimaryPushButton("校验并添加", form_card)
        self.submit_btn.clicked.connect(self._submit_new_file)
        self.reset_form_btn = PushButton("重置表单", form_card)
        self.reset_form_btn.clicked.connect(self.create_form.reset)
        form_btns.addStretch(1)
        form_btns.addWidget(self.reset_form_btn)
        form_btns.addWidget(self.submit_btn)
        fc_layout.addLayout(form_btns)
        right_layout.addWidget(form_card, 1)

        self._splitter = splitter
        splitter.addWidget(grid_card)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([740, 460])
        root.addWidget(splitter, 1)

        self.status_bar = StatusBar(self)
        self.status_bar.setPersistentMessage("就绪：所有操作仅在内存中执行。")
        root.addWidget(self.status_bar)

        designTokens.subscribe(self, self._apply_theme)
        self._apply_theme()

        # Select first record to populate PropertyGrid
        if self._initial_records:
            self.grid.selectRecordById(self._initial_records[0]["id"])

    def _apply_theme(self):
        bg_base = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        self.setStyleSheet(
            f"FileManagerM4Demo {{ background: {bg_base}; color: {fg}; }}"
            f"FileManagerM4Demo QLabel {{ color: {fg}; background: transparent; }}"
            f"QSplitter::handle {{ background: {border}; width: 1px; }}"
        )
        self.form_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.form_scroll.viewport().setStyleSheet("background: transparent;")
        self.create_form.setStyleSheet(
            f"FluentForm {{ background: transparent; }}"
            f"FluentForm QLineEdit {{ color: {fg}; }}"
        )

    def _build_header_bar(self) -> QWidget:
        bar = QWidget(self)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(QLabel("文件管理 · M4 组合示例"))
        lay.addStretch(1)

        theme_btn = PushButton("切换主题", bar)
        theme_btn.clicked.connect(toggleTheme)
        lay.addWidget(theme_btn)

        density_combo = ComboBox(bar)
        for mode, label in (
            (DensityMode.COMPACT, "紧凑"),
            (DensityMode.STANDARD, "标准"),
            (DensityMode.COMFORTABLE, "宽松"),
        ):
            density_combo.addItem(label, userData=mode)
        density_combo.setCurrentIndex(1)
        density_combo.currentIndexChanged.connect(
            lambda i: setDensity(density_combo.itemData(i))
        )
        lay.addWidget(density_combo)

        loading_btn = PushButton("模拟加载态", bar)
        loading_btn.setCheckable(True)
        loading_btn.toggled.connect(lambda checked: self.grid.setLoading(checked))
        lay.addWidget(loading_btn)
        return bar

    def _build_columns(self) -> List[DataColumn]:
        return [
            DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER, width=64, editable=False),
            DataColumn(key="name", title="名称", columnType=DataColumnType.TEXT, editable=True, stretch=True),
            DataColumn(
                key="category",
                title="类别",
                columnType=DataColumnType.TEXT,
                width=90,
                formatter=lambda v, _r: v.value if isinstance(v, FileCategory) else str(v or ""),
            ),
            DataColumn(
                key="size_kb",
                title="大小",
                columnType=DataColumnType.NUMBER,
                width=100,
                decimals=1,
                unit="KB",
                minimum=0.0,
                editable=True,
            ),
            DataColumn(
                key="mtime",
                title="修改时间",
                columnType=DataColumnType.DATE,
                width=145,
                dateFormat="%Y-%m-%d %H:%M",
            ),
            DataColumn(
                key="status",
                title="状态",
                columnType=DataColumnType.STATUS,
                width=100,
                statusMap=STATUS_LABELS,
                statusLevelMap=STATUS_LEVELS,
            ),
            DataColumn(
                key="retention_days",
                title="保留(天)",
                columnType=DataColumnType.NUMBER,
                width=85,
                decimals=0,
                minimum=0,
                maximum=3650,
                editable=True,
            ),
            DataColumn(key="owner", title="负责人", columnType=DataColumnType.TEXT, width=96, editable=True),
        ]

    def _build_properties(self) -> List[PropertySpec]:
        return [
            PropertySpec(key="name", name="文件名", group="基础信息", valueType=PropertyType.TEXT, default=""),
            PropertySpec(
                key="category",
                name="文件类别",
                group="基础信息",
                valueType=PropertyType.ENUM,
                default=FileCategory.DOCUMENT,
                options=[(c, c.value) for c in FileCategory],
            ),
            PropertySpec(
                key="status",
                name="状态",
                group="基础信息",
                valueType=PropertyType.ENUM,
                default=FileStatus.READY.value,
                options=STATUS_LABELS,
            ),
            PropertySpec(
                key="size_kb",
                name="文件大小",
                group="存储策略",
                valueType=PropertyType.FLOAT,
                default=0.0,
                minimum=0.0,
                maximum=102400.0,
                decimals=4,
                units=[("KB", 1.0), ("MB", 1024.0)],
                convertOnUnitChange=True,
            ),
            PropertySpec(
                key="retention_days",
                name="保留天数",
                group="存储策略",
                valueType=PropertyType.INT,
                default=30,
                minimum=0,
                maximum=3650,
                step=1,
                unit="天",
                description="设为 0 表示仅保留当前会话。",
            ),
            PropertySpec(
                key="readonly",
                name="只读保护",
                group="安全与权限",
                valueType=PropertyType.BOOL,
                default=False,
            ),
            PropertySpec(
                key="owner",
                name="负责人",
                group="安全与权限",
                valueType=PropertyType.TEXT,
                default="liber",
            ),
        ]

    def _build_form_fields(self) -> List[FormFieldSpec]:
        def _validate_filename(val: str):
            if any(ch in val for ch in ('/', '\\', ':', '*', '?', '"', '<', '>', '|')):
                return "文件名不能包含非法路径字符"
            return None

        return [
            FormFieldSpec(
                key="name",
                label="文件名",
                fieldType=FormFieldType.TEXT,
                required=True,
                placeholder="例如：sensor_dump.pcd",
                helpText="必填，不含路径分隔符。",
                validator=_validate_filename,
            ),
            FormFieldSpec(
                key="category",
                label="类别",
                fieldType=FormFieldType.ENUM,
                default=FileCategory.CONFIG,
                options=[(c, c.value) for c in FileCategory],
            ),
            FormFieldSpec(
                key="size_kb",
                label="大小",
                fieldType=FormFieldType.UNIT_NUMBER,
                default=0.0,
                required=True,
                minimum=0.0,
                maximum=102400.0,
                decimals=4,
                units=[("KB", 1.0), ("MB", 1024.0)],
                helpText="允许为 0（空文件）。",
            ),
            FormFieldSpec(
                key="retention_days",
                label="保留天数",
                fieldType=FormFieldType.INT,
                default=30,
                required=True,
                minimum=0,
                maximum=3650,
                helpText="0 表示仅当前会话有效。",
            ),
            FormFieldSpec(
                key="readonly",
                label="启用只读保护",
                fieldType=FormFieldType.BOOL,
                default=False,
                required=True,
            ),
            FormFieldSpec(
                key="lock_reason",
                label="锁定原因",
                fieldType=FormFieldType.TEXT,
                placeholder="说明为何设置为只读",
                visibleWhen=lambda vals: bool(vals.get("readonly")),
                requiredWhen=lambda vals: bool(vals.get("readonly")),
                helpText="仅在开启只读保护时显示并必填。",
            ),
            FormFieldSpec(
                key="owner",
                label="负责人",
                fieldType=FormFieldType.TEXT,
                default="liber",
                required=True,
            ),
        ]

    # ------------------------------------------------------------------
    # Coordination slots
    # ------------------------------------------------------------------
    def _on_current_record_changed(self, record):
        if record is None:
            self._active_row_id = None
            self.prop_title.setText("选中文件属性（未选择）")
            return
        self._active_row_id = record["id"]
        self.prop_title.setText(f"选中文件属性 · #{record['id']} {record['name']}")
        self._syncing_props = True
        try:
            # Always load canonical KB value in KB unit first so prior MB view never scales a new record
            size_editor = self.prop_grid.propertyEditor("size_kb")
            if size_editor is not None and hasattr(size_editor, "setUnit") and size_editor.unit() != "KB":
                size_editor.setUnit("KB", convert=True)
            self._last_prop_size_unit = "KB"
            for key in ("name", "category", "status", "size_kb", "retention_days", "readonly", "owner"):
                if key == "size_kb":
                    self.prop_grid.setDefault(key, record.get(key), unit="KB")
                else:
                    self.prop_grid.setDefault(key, record.get(key))
                self.prop_grid.setValue(key, record.get(key), emitSignal=False)
        finally:
            self._syncing_props = False

    def _on_property_unit_changed(self, key: str, unit: str):
        if key == "size_kb":
            self._last_prop_size_unit = unit

    def _on_property_reset(self, key: str, default_value: Any):
        if self._syncing_props or self._active_row_id is None:
            return
        if key == "size_kb":
            self._last_prop_size_unit = self.prop_grid.unit("size_kb")
        self.grid.updateRecord(self._active_row_id, {key: default_value})
        self.status_bar.showMessage(f"属性 {key} 已恢复默认：{default_value}", 2500)

    def _on_property_changed(self, key: str, value: Any):
        if self._syncing_props or self._active_row_id is None:
            return
        store_value = value
        if key == "size_kb":
            cur_unit = self.prop_grid.unit("size_kb")
            if cur_unit != self._last_prop_size_unit:
                # Pure display-unit toggle must not overwrite stored KB value due to rounding
                self._last_prop_size_unit = cur_unit
                return
            base_val = self.prop_grid.baseValue("size_kb")
            if base_val is not None:
                store_value = float(base_val)
        ok, err = self.grid.updateRecord(self._active_row_id, {key: store_value})
        if ok:
            self.status_bar.showMessage(f"已更新 #{self._active_row_id}.{key} = {store_value!r}", 2500)
        else:
            self.status_bar.showMessage(f"更新失败：{err}", 4000)

    def _on_cell_edited(self, row_id, key: str, _old_val, new_val):
        self.status_bar.showMessage(f"已编辑 #{row_id}.{key} → {new_val!r}", 2500)
        if row_id == self._active_row_id and key in self.prop_grid.values():
            self._syncing_props = True
            try:
                if key == "size_kb":
                    editor = self.prop_grid.propertyEditor("size_kb")
                    unit = self.prop_grid.unit("size_kb")
                    factor = editor.unitFactors().get(unit) if editor is not None else 1.0
                    display_val = float(new_val) / float(factor) if factor else float(new_val)
                    self.prop_grid.setValue(key, display_val, emitSignal=False)
                else:
                    self.prop_grid.setValue(key, new_val, emitSignal=False)
            finally:
                self._syncing_props = False

    def _reset_active_properties(self):
        count = self.prop_grid.resetAll()
        self.status_bar.showMessage(f"已恢复 {count} 项修改为默认值。", 2500)

    def _batch_mark_ready(self):
        ids = self.grid.checkedRowIds()
        if not ids:
            self.status_bar.showMessage("请先勾选至少一条记录。", 2500)
            return
        for rid in ids:
            self.grid.updateRecord(rid, {"status": FileStatus.READY.value})
        self.status_bar.showMessage(f"已将 {len(ids)} 条勾选记录设为就绪。", 3000)

    def _batch_delete_checked(self):
        ids = self.grid.checkedRowIds()
        if not ids:
            self.status_bar.showMessage("请先勾选需要删除的记录。", 2500)
            return
        removed = self.grid.removeRecordsByIds(ids)
        self.status_bar.showMessage(f"已安全删除 {removed} 条勾选记录（仅内存数据）。", 3000)

    def _restore_all_data(self):
        self.grid.clearFilter()
        self.grid.clearSort()
        self.grid.setRecords(self._initial_records, idField="id")
        if self._initial_records:
            self.grid.selectRecordById(self._initial_records[0]["id"])
        self.status_bar.showMessage("已恢复初始示例数据。", 2500)

    def _submit_new_file(self):
        if not self.create_form.validate(focusFirstError=True):
            self.status_bar.showMessage("表单校验未通过，已定位到首个错误字段。", 3500)
            return
        vals = self.create_form.values()
        new_id = self._next_id
        self._next_id += 1
        size_widget = self.create_form.fieldWidget("size_kb")
        size_kb = float(size_widget.baseValue()) if hasattr(size_widget, "baseValue") else float(vals["size_kb"])
        rec = {
            "id": new_id,
            "name": vals["name"],
            "category": vals["category"],
            "size_kb": size_kb,
            "mtime": datetime.now(),
            "status": FileStatus.READY.value,
            "readonly": bool(vals["readonly"]),
            "retention_days": int(vals["retention_days"]),
            "owner": vals["owner"],
        }
        self.grid.appendRecord(rec)
        self.grid.selectRecordById(new_id)
        self.create_form.reset()
        self.status_bar.showMessage(f"已添加新记录 #{new_id}：{rec['name']}", 3000)


def main():
    app = QApplication(sys.argv)
    setTheme(Theme.LIGHT)
    win = FileManagerM4Demo()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
