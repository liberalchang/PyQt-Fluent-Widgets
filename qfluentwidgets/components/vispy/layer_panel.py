# coding:utf-8
"""
三维场景图层面板 LayerPanel

复用 M2 设计体系与 M3 状态组件（StatusBadge / Tag / EmptyState）：
- 与 VispySceneView 双向同步：显隐勾选、选择高亮、定位适配、上下排序、移除
- 展示加载中 / 失败 / 警告 / 降级状态
- 适配浅深主题、三档密度（不重建控件）、键盘操作与无障碍命名
- 双行卡片布局避免 340px 窄面板下 Tag/StatusBadge 被挤压成空椭圆或截断
- 监听 scene.destroyed 自动解绑并清空旧行，杜绝失效对象信号崩溃
"""

from dataclasses import dataclass
from typing import Dict, Optional, Tuple
import weakref

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    DensityMode,
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
    widgetDensity,
)
from ...common.font import getFont
from ...common.icon import FluentIcon
from ...common.theme_qss_adapter import build_scrollbar_qss
from ..widgets.button import TransparentToolButton
from ..widgets.check_box import CheckBox
from ..widgets.state_view import EmptyState
from ..widgets.status_badge import StatusBadge, StatusLevel
from ..widgets.tag import Tag, TagVariant
from .scene_assets import AssetFormat
from .scene_view import LayerStatus, SceneLayerInfo, VispySceneView, is_scene_alive


_FORMAT_TAG_MAP: Dict[Optional[AssetFormat], Tuple[str, TagVariant]] = {
    AssetFormat.PCD: ("PCD", TagVariant.INFO),
    AssetFormat.STL: ("STL", TagVariant.NEUTRAL),
    AssetFormat.PLY: ("PLY", TagVariant.ACCENT),
    AssetFormat.GLB: ("GLB", TagVariant.SUCCESS),
    AssetFormat.IMAGE: ("IMG", TagVariant.WARNING),
    None: ("DATA", TagVariant.NEUTRAL),
}

_STATUS_BADGE_MAP: Dict[LayerStatus, Tuple[str, StatusLevel]] = {
    LayerStatus.LOADING: ("加载中", StatusLevel.INFO),
    LayerStatus.READY: ("就绪", StatusLevel.SUCCESS),
    LayerStatus.WARNING: ("警告", StatusLevel.WARNING),
    LayerStatus.ERROR: ("错误", StatusLevel.ERROR),
    LayerStatus.DEGRADED: ("降级", StatusLevel.WARNING),
}


@dataclass
class _JobEntry:
    job_id: str
    source: str
    name: str
    status: LayerStatus
    detail: str = ""


class _LayerRowWidget(QWidget):
    """双行响应式图层卡片控件（确保格式 Tag 与状态 Badge 不收缩、中文名省略完整可读）"""

    visibilityToggled = Signal(str, bool)
    fitRequested = Signal(str)
    moveUpRequested = Signal(str)
    moveDownRequested = Signal(str)
    removeRequested = Signal(str)

    def __init__(
        self,
        *,
        layer_id: str,
        name: str,
        fmt: Optional[AssetFormat],
        visible: bool,
        status: LayerStatus,
        tooltip: str,
        selected: bool,
        meta_text: str = "",
        is_job: bool = False,
        can_move_up: bool = True,
        can_move_down: bool = True,
        parent=None,
    ):
        super().__init__(parent)
        self.layer_id = layer_id
        self.is_job = is_job
        self._selected = selected
        self._status = status
        self._name = name
        self._meta_text = meta_text

        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAccessibleName(f"图层项 {name}")
        self.setToolTip(tooltip)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 4, 8, 4)
        outer.setSpacing(2)
        self._outer_layout = outer

        # 第一行：勾选 + 文件名 + 快捷操作按钮
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(4)
        self._top_layout = top

        self.checkBox = CheckBox(self)
        self.checkBox.setChecked(visible)
        self.checkBox.setEnabled(not is_job)
        self.checkBox.setAccessibleName(f"显示图层 {name}")
        self.checkBox.setToolTip("切换图层显隐（空格）")
        self.checkBox.setFixedWidth(22)
        self.checkBox.stateChanged.connect(
            lambda state: self.visibilityToggled.emit(self.layer_id, state == Qt.Checked.value or bool(state))
        )
        top.addWidget(self.checkBox)

        self.nameLabel = QLabel(name, self)
        self.nameLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.nameLabel.setToolTip(tooltip)
        self.nameLabel.setAccessibleName(name)
        top.addWidget(self.nameLabel, 1)

        self.fitButton = TransparentToolButton(FluentIcon.FIT_PAGE, self)
        self.fitButton.setToolTip("定位并适配此图层（Enter）")
        self.fitButton.setAccessibleName(f"定位图层 {name}")
        self.fitButton.setEnabled(not is_job)
        self.fitButton.clicked.connect(lambda: self.fitRequested.emit(self.layer_id))
        top.addWidget(self.fitButton)

        self.upButton = TransparentToolButton(FluentIcon.UP, self)
        self.upButton.setToolTip("上移图层")
        self.upButton.setAccessibleName(f"上移图层 {name}")
        self.upButton.setEnabled(not is_job and can_move_up)
        self.upButton.clicked.connect(lambda: self.moveUpRequested.emit(self.layer_id))
        top.addWidget(self.upButton)

        self.downButton = TransparentToolButton(FluentIcon.DOWN, self)
        self.downButton.setToolTip("下移图层")
        self.downButton.setAccessibleName(f"下移图层 {name}")
        self.downButton.setEnabled(not is_job and can_move_down)
        self.downButton.clicked.connect(lambda: self.moveDownRequested.emit(self.layer_id))
        top.addWidget(self.downButton)

        self.removeButton = TransparentToolButton(FluentIcon.DELETE, self)
        self.removeButton.setToolTip("移除图层（Delete）")
        self.removeButton.setAccessibleName(f"移除图层 {name}")
        self.removeButton.clicked.connect(lambda: self.removeRequested.emit(self.layer_id))
        top.addWidget(self.removeButton)

        outer.addLayout(top)

        # 第二行：格式 Tag（固定最小宽绝不挤压）+ 状态 Badge + 辅助元信息
        bottom = QHBoxLayout()
        bottom.setContentsMargins(26, 0, 0, 0)
        bottom.setSpacing(6)
        self._bottom_layout = bottom

        tag_text, tag_variant = _FORMAT_TAG_MAP.get(fmt, ("DATA", TagVariant.NEUTRAL))
        self.formatTag = Tag(tag_text, variant=tag_variant, parent=self)
        self.formatTag.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.formatTag.setAccessibleName(f"格式 {tag_text}")
        self.formatTag.setToolTip(f"格式：{tag_text}")
        bottom.addWidget(self.formatTag)

        badge_text, badge_level = _STATUS_BADGE_MAP.get(status, ("就绪", StatusLevel.NEUTRAL))
        self.statusBadge = StatusBadge(badge_text, level=badge_level, parent=self)
        self.statusBadge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.statusBadge.setToolTip(tooltip)
        self.statusBadge.setAccessibleName(f"状态 {badge_text}")
        bottom.addWidget(self.statusBadge)

        self.metaLabel = QLabel(meta_text, self)
        self.metaLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.metaLabel.setToolTip(tooltip)
        bottom.addWidget(self.metaLabel, 1)

        outer.addLayout(bottom)

        self.apply_style(selected)

    def _update_elided_text(self) -> None:
        w = max(40, self.nameLabel.width())
        elided = self.nameLabel.fontMetrics().elidedText(self._name, Qt.ElideMiddle, w)
        self.nameLabel.setText(elided if elided else self._name)
        if self._meta_text:
            mw = max(20, self.metaLabel.width())
            self.metaLabel.setText(self.metaLabel.fontMetrics().elidedText(self._meta_text, Qt.ElideRight, mw))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_elided_text()

    def apply_style(self, selected: bool) -> None:
        self._selected = selected
        mode = widgetDensity(self)
        if mode == DensityMode.COMPACT:
            row_h, btn_sz, icon_sz, font_sz, meta_sz, pad_y, gap = 50, 22, 12, 12, 10, 3, 4
        elif mode == DensityMode.COMFORTABLE:
            row_h, btn_sz, icon_sz, font_sz, meta_sz, pad_y, gap = 68, 28, 16, 14, 12, 6, 6
        else:
            row_h, btn_sz, icon_sz, font_sz, meta_sz, pad_y, gap = 58, 24, 14, 13, 11, 4, 4

        self.setMinimumHeight(row_h)
        self._outer_layout.setContentsMargins(8, pad_y, 8, pad_y)
        self._outer_layout.setSpacing(2)
        self._top_layout.setSpacing(gap)
        self.nameLabel.setFont(getFont(font_sz))
        self.metaLabel.setFont(getFont(meta_sz))

        for btn in (self.fitButton, self.upButton, self.downButton, self.removeButton):
            btn.setFixedSize(btn_sz, btn_sz)
            btn.setIconSize(QSize(icon_sz, icon_sz))

        # 强制 Tag 与 StatusBadge 保留最小完整文字宽度，绝不压成空椭圆或 "..."
        tag_hint = self.formatTag.sizeHint()
        self.formatTag.setMinimumSize(max(36, tag_hint.width()), max(18, tag_hint.height()))
        badge_hint = self.statusBadge.sizeHint()
        self.statusBadge.setMinimumSize(max(44, badge_hint.width()), max(18, badge_hint.height()))

        text_color = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        meta_color = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        border_color = colorToQss(
            semanticColor(SemanticColor.ACCENT if selected else SemanticColor.BORDER_SUBTLE, widget=self)
        )
        bg_color = colorToQss(
            semanticColor(SemanticColor.BG_SELECTED if selected else SemanticColor.BG_SURFACE, widget=self)
        )
        self.nameLabel.setStyleSheet(f"color: {text_color}; background: transparent;")
        self.metaLabel.setStyleSheet(f"color: {meta_color}; background: transparent;")
        self.setStyleSheet(
            f"_LayerRowWidget {{"
            f" background-color: {bg_color};"
            f" border: 1px solid {border_color};"
            f" border-radius: 6px;"
            f"}}"
        )
        self._update_elided_text()


class LayerPanel(QWidget):
    """与 VispySceneView 同步的三维图层管理面板"""

    layerSelected = Signal(str)
    layerFitRequested = Signal(str)
    layerRemoveRequested = Signal(str)
    layerVisibilityToggled = Signal(str, bool)

    def __init__(self, scene_view: Optional[VispySceneView] = None, parent=None):
        super().__init__(parent)
        self._scene_view: Optional[VispySceneView] = None
        self._scene_destroyed_slot = None
        self._job_entries: Dict[str, _JobEntry] = {}
        self._row_widgets: Dict[str, _LayerRowWidget] = {}
        self._syncing = False

        self.setAccessibleName("图层面板")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._init_ui()
        designTokens.subscribe(self, self._on_tokens_changed)
        self._apply_theme_and_density()

        if scene_view is not None:
            self.bind_scene(scene_view)

    def _init_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        self._root_layout = root

        # 头部
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)
        self.titleLabel = QLabel("图层", self)
        self.titleLabel.setAccessibleName("图层面板标题")
        header.addWidget(self.titleLabel)

        self.summaryLabel = QLabel("0 个图层 · 0 个可见", self)
        self.summaryLabel.setAccessibleName("图层数量统计")
        header.addWidget(self.summaryLabel, 1)

        self.clearButton = TransparentToolButton(FluentIcon.DELETE, self)
        self.clearButton.setToolTip("清空全部图层")
        self.clearButton.setAccessibleName("清空全部图层")
        self.clearButton.clicked.connect(self._on_clear_clicked)
        header.addWidget(self.clearButton)
        root.addLayout(header)

        # 内容区：空态 / 列表
        self.contentStack = QStackedWidget(self)
        self.emptyState = EmptyState(
            title="暂无图层",
            description="打开文件或加载合成样例后，可在此控制显隐、顺序与定位。",
            icon=FluentIcon.FOLDER,
            parent=self.contentStack,
        )
        self.emptyState.setAccessibleName("空图层状态")
        self.contentStack.addWidget(self.emptyState)

        self.layerList = QListWidget(self.contentStack)
        self.layerList.setAccessibleName("图层列表")
        self.layerList.setFocusPolicy(Qt.StrongFocus)
        self.layerList.setSpacing(4)
        self.layerList.setSelectionMode(QListWidget.SingleSelection)
        self.layerList.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.layerList.setUniformItemSizes(False)
        self.layerList.currentRowChanged.connect(self._on_current_row_changed)
        self.layerList.installEventFilter(self)
        self.contentStack.addWidget(self.layerList)

        root.addWidget(self.contentStack, 1)

    # ==================== 场景绑定 ====================

    def _active_scene(self) -> Optional[VispySceneView]:
        sv = self._scene_view
        if sv is None:
            return None
        if not is_scene_alive(sv):
            self._scene_view = None
            self._scene_destroyed_slot = None
            self._job_entries.clear()
            return None
        return sv

    def bind_scene(self, scene_view: VispySceneView) -> None:
        if not is_scene_alive(scene_view):
            self.unbind_scene()
            return
        if self._scene_view is scene_view:
            return
        self.unbind_scene()
        self._scene_view = scene_view
        scene_view.layersChanged.connect(self.refresh)
        scene_view.layerSelectionChanged.connect(self._on_scene_selection_changed)
        scene_view.loadStarted.connect(self._on_load_started)
        scene_view.loadFinished.connect(self._on_load_finished)
        scene_view.loadFailed.connect(self._on_load_failed)
        scene_view.loadCancelled.connect(self._on_load_cancelled)

        self_ref = weakref.ref(self)

        def _on_scene_destroyed(*_args):
            panel = self_ref()
            if panel is not None and is_scene_alive(panel):
                panel._scene_view = None
                panel._scene_destroyed_slot = None
                panel._job_entries.clear()
                panel.refresh()

        self._scene_destroyed_slot = _on_scene_destroyed
        scene_view.destroyed.connect(_on_scene_destroyed)
        self.refresh()

    def unbind_scene(self) -> None:
        sv = self._scene_view
        slot_destroyed = self._scene_destroyed_slot
        self._scene_view = None
        self._scene_destroyed_slot = None
        self._job_entries.clear()

        if sv is not None and is_scene_alive(sv):
            for sig, slot in (
                (sv.layersChanged, self.refresh),
                (sv.layerSelectionChanged, self._on_scene_selection_changed),
                (sv.loadStarted, self._on_load_started),
                (sv.loadFinished, self._on_load_finished),
                (sv.loadFailed, self._on_load_failed),
                (sv.loadCancelled, self._on_load_cancelled),
            ):
                try:
                    sig.disconnect(slot)
                except (RuntimeError, TypeError):
                    pass
            if slot_destroyed is not None:
                try:
                    sv.destroyed.disconnect(slot_destroyed)
                except (RuntimeError, TypeError):
                    pass

        if is_scene_alive(self):
            self.refresh()

    def _on_load_started(self, job_id: str, source: str) -> None:
        name = source.replace("\\", "/").split("/")[-1] or source
        self._job_entries[job_id] = _JobEntry(
            job_id=job_id,
            source=source,
            name=name,
            status=LayerStatus.LOADING,
            detail=f"正在加载：{source}",
        )
        self.refresh()

    def _on_load_finished(self, job_id: str, layer_id: str) -> None:
        self._job_entries.pop(job_id, None)
        self.refresh()

    def _on_load_failed(self, job_id: str, source: str, reason: str, hint: str) -> None:
        name = source.replace("\\", "/").split("/")[-1] or source
        detail = f"加载失败：{reason}"
        if hint:
            detail += f"\n建议：{hint}"
        self._job_entries[job_id] = _JobEntry(
            job_id=job_id,
            source=source,
            name=name,
            status=LayerStatus.ERROR,
            detail=detail,
        )
        self.refresh()

    def _on_load_cancelled(self, job_id: str, source: str) -> None:
        self._job_entries.pop(job_id, None)
        self.refresh()

    # ==================== 刷新与交互 ====================

    def _row_height(self) -> int:
        mode = widgetDensity(self)
        if mode == DensityMode.COMPACT:
            return 54
        if mode == DensityMode.COMFORTABLE:
            return 72
        return 62

    def _build_meta_text(self, info: SceneLayerInfo) -> str:
        meta = info.metadata or {}
        if info.asset_format == AssetFormat.PCD and "point_count" in meta:
            return f"{meta['point_count']} 点"
        if info.asset_format in (AssetFormat.STL, AssetFormat.PLY, AssetFormat.GLB) and "face_count" in meta:
            subs = meta.get("submesh_count")
            if subs and subs > 1:
                return f"{subs} 子网格 · {meta['face_count']} 面"
            return f"{meta['face_count']} 面"
        if info.asset_format == AssetFormat.IMAGE and "width" in meta and "height" in meta:
            return f"{meta['width']}×{meta['height']}"
        return ""

    def _build_layer_tooltip(self, info: SceneLayerInfo) -> str:
        lines = [info.name]
        if info.source:
            lines.append(f"来源：{info.source}")
        lines.append(f"图层 ID：{info.layer_id}（对象数：{len(info.visual_ids)}）")
        lines.append(f"坐标：{info.source_up} -> {info.target_up}" + ("（已转换）" if info.axis_converted else ""))
        if info.warnings:
            lines.append("警告：" + "；".join(info.warnings))
        if info.error:
            lines.append(f"错误：{info.error}")
        if info.is_degraded:
            lines.append("运行于降级模式（未安装 Vispy）")
        return "\n".join(lines)

    def refresh(self) -> None:
        if self._syncing or not is_scene_alive(self):
            return
        self._syncing = True
        try:
            sv = self._active_scene()
            layers = sv.layers() if sv is not None else []
            selected_id = sv.selected_layer_id if sv is not None else ""
            visible_count = sum(1 for item in layers if item.visible)
            self.summaryLabel.setText(f"{len(layers)} 个图层 · {visible_count} 个可见")

            for i in range(self.layerList.count()):
                old_item = self.layerList.item(i)
                old_widget = self.layerList.itemWidget(old_item)
                if old_widget is not None:
                    self.layerList.removeItemWidget(old_item)
                    old_widget.hide()
                    old_widget.setParent(None)
                    old_widget.deleteLater()
            self.layerList.clear()
            self._row_widgets.clear()

            total_rows = len(layers) + len(self._job_entries)
            if total_rows == 0:
                self.contentStack.setCurrentWidget(self.emptyState)
                return

            self.contentStack.setCurrentWidget(self.layerList)
            row_h = self._row_height()
            selected_row = -1

            for idx, info in enumerate(layers):
                is_sel = info.layer_id == selected_id
                if is_sel:
                    selected_row = idx
                item = QListWidgetItem(self.layerList)
                item.setData(Qt.UserRole, info.layer_id)
                item.setData(Qt.UserRole + 1, False)  # is_job
                item.setSizeHint(QSize(0, row_h))
                row = _LayerRowWidget(
                    layer_id=info.layer_id,
                    name=info.name,
                    fmt=info.asset_format,
                    visible=info.visible,
                    status=info.status,
                    tooltip=self._build_layer_tooltip(info),
                    selected=is_sel,
                    meta_text=self._build_meta_text(info),
                    is_job=False,
                    can_move_up=(idx > 0),
                    can_move_down=(idx < len(layers) - 1),
                    parent=None,
                )
                row.visibilityToggled.connect(self._on_visibility_toggled)
                row.fitRequested.connect(self._on_fit_requested)
                row.moveUpRequested.connect(lambda lid: self._on_move_requested(lid, -1))
                row.moveDownRequested.connect(lambda lid: self._on_move_requested(lid, 1))
                row.removeRequested.connect(self._on_remove_requested)
                self.layerList.addItem(item)
                self.layerList.setItemWidget(item, row)
                self._row_widgets[info.layer_id] = row

            for job in self._job_entries.values():
                item = QListWidgetItem(self.layerList)
                item.setData(Qt.UserRole, job.job_id)
                item.setData(Qt.UserRole + 1, True)  # is_job
                item.setSizeHint(QSize(0, row_h))
                row = _LayerRowWidget(
                    layer_id=job.job_id,
                    name=job.name,
                    fmt=None,
                    visible=False,
                    status=job.status,
                    tooltip=job.detail,
                    selected=False,
                    meta_text="异步任务",
                    is_job=True,
                    can_move_up=False,
                    can_move_down=False,
                    parent=None,
                )
                row.removeRequested.connect(self._on_dismiss_job)
                self.layerList.addItem(item)
                self.layerList.setItemWidget(item, row)
                self._row_widgets[job.job_id] = row

            if selected_row >= 0:
                self.layerList.setCurrentRow(selected_row)
        finally:
            self._syncing = False

    def row_widget(self, layer_or_job_id: str) -> Optional[_LayerRowWidget]:
        return self._row_widgets.get(layer_or_job_id)

    def _on_scene_selection_changed(self, layer_id: str) -> None:
        if self._syncing:
            return
        self._syncing = True
        try:
            for row_idx in range(self.layerList.count()):
                item = self.layerList.item(row_idx)
                lid = item.data(Qt.UserRole)
                is_job = bool(item.data(Qt.UserRole + 1))
                widget = self._row_widgets.get(lid)
                is_sel = (not is_job) and (lid == layer_id)
                if widget is not None:
                    widget.apply_style(is_sel)
                if is_sel:
                    self.layerList.setCurrentRow(row_idx)
        finally:
            self._syncing = False

    def _on_current_row_changed(self, row: int) -> None:
        if self._syncing or row < 0 or row >= self.layerList.count():
            return
        item = self.layerList.item(row)
        if bool(item.data(Qt.UserRole + 1)):
            return
        lid = str(item.data(Qt.UserRole) or "")
        if lid:
            for key, widget in self._row_widgets.items():
                widget.apply_style(key == lid)
            sv = self._active_scene()
            if sv is not None:
                sv.select_layer(lid)
            self.layerSelected.emit(lid)

    def _on_visibility_toggled(self, layer_id: str, visible: bool) -> None:
        sv = self._active_scene()
        if sv is not None:
            sv.set_layer_visible(layer_id, visible)
        self.layerVisibilityToggled.emit(layer_id, visible)

    def _on_fit_requested(self, layer_id: str) -> None:
        sv = self._active_scene()
        if sv is not None:
            sv.fit_layer(layer_id)
        self.layerFitRequested.emit(layer_id)

    def _on_move_requested(self, layer_id: str, delta: int) -> None:
        sv = self._active_scene()
        if sv is not None:
            sv.move_layer(layer_id, delta)

    def _on_remove_requested(self, layer_id: str) -> None:
        sv = self._active_scene()
        if sv is not None:
            sv.remove_layer(layer_id)
        self.layerRemoveRequested.emit(layer_id)

    def _on_dismiss_job(self, job_id: str) -> None:
        entry = self._job_entries.pop(job_id, None)
        sv = self._active_scene()
        if entry is not None and entry.status == LayerStatus.LOADING and sv is not None:
            sv.cancel_load(job_id)
        self.refresh()

    def _on_clear_clicked(self) -> None:
        self._job_entries.clear()
        sv = self._active_scene()
        if sv is not None:
            sv.clear_scene()
        else:
            self.refresh()

    # ==================== 键盘操作 ====================

    def eventFilter(self, obj, event) -> bool:
        if obj is self.layerList and event.type() == QEvent.KeyPress:
            key = event.key()
            item = self.layerList.currentItem()
            if item is not None and not bool(item.data(Qt.UserRole + 1)):
                lid = str(item.data(Qt.UserRole) or "")
                if key == Qt.Key_Space and lid:
                    sv = self._active_scene()
                    if sv is not None:
                        info = sv.get_layer(lid)
                        if info is not None:
                            sv.set_layer_visible(lid, not info.visible)
                            self.layerVisibilityToggled.emit(lid, not info.visible)
                    return True
                if key in (Qt.Key_Delete, Qt.Key_Backspace) and lid:
                    self._on_remove_requested(lid)
                    return True
                if key in (Qt.Key_Return, Qt.Key_Enter) and lid:
                    self._on_fit_requested(lid)
                    return True
        return super().eventFilter(obj, event)

    # ==================== 主题与密度 ====================

    def _on_tokens_changed(self, *args) -> None:
        self._apply_theme_and_density()

    def _apply_theme_and_density(self) -> None:
        if not is_scene_alive(self):
            return
        mode = widgetDensity(self)
        if mode == DensityMode.COMPACT:
            pad, gap, title_sz, sub_sz, btn_sz = 6, 4, 13, 11, 24
        elif mode == DensityMode.COMFORTABLE:
            pad, gap, title_sz, sub_sz, btn_sz = 8, 8, 15, 13, 30
        else:
            pad, gap, title_sz, sub_sz, btn_sz = 8, 6, 14, 12, 28

        self._root_layout.setContentsMargins(pad, pad, pad, pad)
        self._root_layout.setSpacing(gap)
        self.titleLabel.setFont(getFont(title_sz))
        self.summaryLabel.setFont(getFont(sub_sz))
        self.clearButton.setFixedSize(btn_sz, btn_sz)

        bg = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        text_primary = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        text_secondary = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))

        self.setStyleSheet(
            f"LayerPanel {{"
            f" background-color: {bg};"
            f" border: 1px solid {border};"
            f" border-radius: {designMetric('cardRadius', self, 8)}px;"
            f"}}"
        )
        self.titleLabel.setStyleSheet(f"color: {text_primary}; font-weight: 600; background: transparent;")
        self.summaryLabel.setStyleSheet(f"color: {text_secondary}; background: transparent;")
        self.layerList.setStyleSheet(
            "QListWidget { background: transparent; border: none; outline: none; }\n"
            "QListWidget::item { background: transparent; border: none; padding: 0px; }\n"
            + build_scrollbar_qss(self, scope="QListWidget")
        )

        # 更新现有行高与样式而不重建
        row_h = self._row_height()
        sv = self._active_scene()
        selected_id = sv.selected_layer_id if sv is not None else ""
        for idx in range(self.layerList.count()):
            item = self.layerList.item(idx)
            item.setSizeHint(QSize(0, row_h))
            lid = str(item.data(Qt.UserRole) or "")
            is_job = bool(item.data(Qt.UserRole + 1))
            widget = self._row_widgets.get(lid)
            if widget is not None:
                widget.apply_style((not is_job) and (lid == selected_id))
