# coding:utf-8
"""Native Fluent + Vispy DrawingView Workbench (modeled on prototype-v1).

Backed 100% by the refactored core architecture:
- Single authoritative ``DrawingDocument`` inside ``InteractiveDrawingWidget.canvas``
- Vispy OpenGL 2D rendering via ``InteractiveDrawingCanvas`` & ``ViewCache``
- Selection via ``SelectionManager`` & picking via shared ``geometry.py``
- Gestures, snapping, Tab cycling, constraints, and Space/middle-button pan via
  ``InteractionManager`` & ``ExtensionRegistry`` (engineering + map providers)
- Undo/Redo via ``UndoRedoManager`` (no parallel object dict or snapshot stack)
- Passive ``QPainter`` overlay renders only high-DPI rulers, labels, snap badges,
  arrows, and axis triad by reading live document/camera/session state.
"""
from __future__ import annotations

import html
import math
from typing import Any, Dict, List, Optional, Tuple

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ....common.config import qconfig
from ....common.icon import DrawIcon, FluentIcon
from ....common.style_sheet import isDarkTheme
from ...widgets.button import PrimaryPushButton, PushButton, ToolButton
from ...widgets.label import CaptionLabel, StrongBodyLabel
from ...widgets.switch_button import SwitchButton
from .color_utils import (
    normalize_legacy_color,
    rgba_float,
    rgba_from_hex,
    rgba_to_hex,
    rgba_to_qcolor,
)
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
    style_to_visual_kwargs,
)
from .document import DrawingDocument, EntityRecord, clone_primitive_snapshot
from .drawing_widget import InteractiveDrawingWidget, VISPY_AVAILABLE
from .engineering import convert_length, format_length, parse_size_input
from .extensions import MIXED_VALUE, summarize_selection_styles
from .geometry import sample_arc_points, sample_bezier_points
from .interaction_manager import InteractionMode
from .map_extension import (
    BasemapCalibration,
    PATH_DIRECTION_BIDIRECTIONAL,
    PATH_DIRECTION_FORWARD,
    PATH_DIRECTION_LABELS,
    PATH_DIRECTION_REVERSE,
    PATH_DIRECTIONS,
    get_path_direction,
)


from ._workbench_export import _WorkbenchExportMixin
from ._workbench_inspector import _WorkbenchInspectorMixin
from ._workbench_scene import _WorkbenchSceneMixin
from ._workbench_widgets import (
    ColorPopover,
    _CheckerboardPreview,
    _ColorSwatchButton,
    _KIND_LABELS,
    _LAYER_SPECS,
    _MODE_TO_TOOL,
    _ORIGIN_X,
    _ORIGIN_Y,
    _PX_PER_METER,
    _SWATCH_HEXES,
    _TOOL_HINTS,
    _TOOL_SPECS,
    _ToolRailButton,
    _WorkbenchOverlayWidget,
    _ZONE_PRESETS,
    _ZoneIcon,
    _compute_path_arrow_segments,
    _entity_badge_label,
    _is_zone_entity,
    _make_brand_icon,
    _make_lock_icon,
    _make_zone_icon,
    _theme_palette,
    _to_world,
    overlay_text_inventory,
    workbench_tables,
)


class DrawingViewWorkbench(QWidget, _WorkbenchSceneMixin, _WorkbenchInspectorMixin, _WorkbenchExportMixin):
    """Prototype-v1 native Fluent + Vispy DrawingView Workbench ('一号仓库布局')."""

    def __init__(self, parent=None, *, blank: bool = False, language: str = "zh"):
        super().__init__(parent)
        self.setObjectName("drawingViewWorkbench")
        self.language: str = "en" if str(language).lower().startswith("en") else "zh"
        _tables = workbench_tables(self.language)
        self._layer_specs = _tables["layer"]
        self._zone_presets = _tables["zone"]
        self._tool_specs = _tables["tool"]
        self._tool_hints = _tables["hint"]
        self._kind_labels = _tables["kind"]
        self._path_direction_labels = _tables["direction"]
        self.is_dark = isDarkTheme()
        self.display_unit: str = "m"
        self.flag_eng: bool = True
        self.flag_agv: bool = True
        self.show_dot_grid: bool = True
        self._last_cursor_world: Optional[Tuple[float, float]] = None
        self._last_cursor_screen: Optional[Tuple[float, float]] = None
        self._is_shutdown = False
        self._color_edit_backup: Optional[Tuple[str, Dict[str, StyleData]]] = None
        self._opacity_drag_backup: Optional[Dict[str, StyleData]] = None
        self._opacity_slider_dragging: bool = False
        self._signal_counts: Dict[str, int] = {"added": 0, "removed": 0, "selection": 0, "conflict": 0, "blocked": 0}
        self._log_lines: List[str] = []
        self._pending_conflict = None
        self._has_user_view: bool = False
        self._initial_fit_pending: bool = True
        self._fit_rect_width: float = 25.0
        self._last_canvas_size: Optional[Tuple[int, int]] = None
        self._active_zone_tool: bool = False
        self._zone_shape: str = "rect"
        self._zone_preset: str = "zone"
        self._zone_counters: Dict[str, int] = {}
        self._pending_zone_counter: Optional[Tuple[str, str, int]] = None
        self._is_blank_scene: bool = bool(blank)
        self._suppress_refresh: bool = False

        # Single real Vispy editor widget & document (disable floating coordLabel; footer status bar already shows X/Y)
        self.drawingWidget = InteractiveDrawingWidget(
            self,
            scale_factor=1.0 / _PX_PER_METER,
            origin_offset=(-1.5, 16.5),
            grid_size=200.0,
            grid_spacing=1.0,
            show_coord_label=False,
        )
        self.document: DrawingDocument = self.drawingWidget.canvas.document if self.drawingWidget.canvas else DrawingDocument()
        self._base_default_style: StyleData = self.drawingWidget.getDefaultStyle()

        self._build_ui()
        self._connect_editor_signals()
        if blank:
            self.new_blank_scene()
        else:
            self._load_demo_scene()
        qconfig.themeChangedFinished.connect(self._on_theme_changed)
        self._apply_theme()
        self.refresh_ui()

    def _t(self, zh: str, en: str) -> str:
        return en if self.language == "en" else zh

    def shot_text_inventory(self) -> List[str]:
        """Return accessible widget texts plus painted canvas/scene texts for audit."""
        from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel, QLineEdit, QPlainTextEdit, QWidget

        texts: List[str] = []

        def add(value) -> None:
            if isinstance(value, str) and value.strip():
                texts.append(value)

        for w in [self] + list(self.findChildren(QWidget)):
            try:
                if not w.isVisible():
                    continue
                if isinstance(w, QLabel):
                    add(w.text())
                elif isinstance(w, QAbstractButton):
                    add(w.text())
                elif isinstance(w, QLineEdit):
                    add(w.placeholderText())
                    add(w.text())
                elif isinstance(w, QComboBox):
                    for i in range(w.count()):
                        add(w.itemText(i))
                elif isinstance(w, QPlainTextEdit):
                    add(w.toPlainText())
                elif hasattr(w, "text") and callable(getattr(w, "text", None)):
                    add(w.text())
                add(w.toolTip())
            except Exception:
                continue
        for btn in getattr(self, "toolButtons", {}).values():
            add(getattr(btn, "_label", ""))
            add(btn.toolTip())
        add(self.docTitleLabel.text() if hasattr(self, "docTitleLabel") else "")
        add(self.modeStatusLabel.text() if hasattr(self, "modeStatusLabel") else "")
        add(self.hintStatusLabel.text() if hasattr(self, "hintStatusLabel") else "")
        texts.extend([str(lbl) for _, lbl, *_ in self._tool_specs if lbl])
        texts.extend([str(v) for v in self._tool_hints.values()])
        texts.extend([str(name) for _, name, *_ in self._layer_specs])
        texts.extend([str(v[0]) for v in self._zone_presets.values()])
        texts.extend([str(v) for v in self._path_direction_labels.values()])
        try:
            texts.extend(overlay_text_inventory(self, self.overlay))
        except Exception:
            pass
        seen = set()
        out: List[str] = []
        for item in texts:
            if item not in seen:
                seen.add(item)
                out.append(item)
        return out

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Header bar (horizontally scrollable on narrow Gallery viewports) ----
        self.header = QFrame(self)
        self.header.setFixedHeight(52)
        hdr_outer = QHBoxLayout(self.header)
        hdr_outer.setContentsMargins(0, 0, 0, 0)
        hdr_outer.setSpacing(0)
        self.headerScroll = QScrollArea(self.header)
        self.headerScroll.setWidgetResizable(True)
        self.headerScroll.setFrameShape(QFrame.NoFrame)
        self.headerScroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.headerScroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._headerInner = QWidget(self.headerScroll)
        hl = QHBoxLayout(self._headerInner)
        hl.setContentsMargins(12, 0, 12, 0)
        hl.setSpacing(6)
        brandIcon = QLabel(self._headerInner)
        brandIcon.setPixmap(_make_brand_icon(22).pixmap(22, 22))
        hl.addWidget(brandIcon)
        self.brandLabel = StrongBodyLabel("DrawingView", self._headerInner)
        self.docTitleLabel = CaptionLabel(self._t("一号仓库布局", "Warehouse 01 Layout"), self._headerInner)
        hl.addWidget(self.brandLabel)
        hl.addWidget(self._vsep(self._headerInner))
        hl.addWidget(self.docTitleLabel)
        hl.addWidget(self._vsep(self._headerInner))

        self.undoBtn = ToolButton(FluentIcon.RETURN, self._headerInner)
        self.undoBtn.setToolTip(self._t("撤销 Ctrl+Z", "Undo Ctrl+Z"))
        self.redoBtn = ToolButton(FluentIcon.SYNC, self._headerInner)
        self.redoBtn.setToolTip(self._t("重做 Ctrl+Y", "Redo Ctrl+Y"))
        self.blankBtn = PushButton(FluentIcon.DOCUMENT, self._t("空白", "Blank"), self._headerInner)
        self.blankBtn.setToolTip(self._t("新建空白画布（清空全部示例对象，保留四语义图层从零绘制）", "New blank canvas (clear demo objects, keep 4 semantic layers)"))
        self.resetBtn = ToolButton(FluentIcon.HISTORY, self._headerInner)
        self.resetBtn.setToolTip(self._t("恢复一号仓库示例场景", "Restore Warehouse 01 demo scene"))
        hl.addWidget(self.undoBtn)
        hl.addWidget(self.redoBtn)
        hl.addWidget(self.blankBtn)
        hl.addWidget(self.resetBtn)
        hl.addStretch(1)

        hl.addWidget(CaptionLabel(self._t("单位", "Units"), self._headerInner))
        self.unitCombo = QComboBox(self._headerInner)
        self.unitCombo.addItems(["m", "mm"])
        self.unitCombo.setFixedWidth(66)
        hl.addWidget(self.unitCombo)

        hl.addWidget(CaptionLabel(self._t("工程辅助", "Engineering"), self._headerInner))
        self.engSwitch = SwitchButton(self._headerInner)
        self.engSwitch.setChecked(True)
        self.engSwitch.setOnText("")
        self.engSwitch.setOffText("")
        hl.addWidget(self.engSwitch)

        hl.addWidget(CaptionLabel(self._t("地图标注", "Map"), self._headerInner))
        self.agvSwitch = SwitchButton(self._headerInner)
        self.agvSwitch.setChecked(True)
        self.agvSwitch.setOnText("")
        self.agvSwitch.setOffText("")
        hl.addWidget(self.agvSwitch)

        hl.addWidget(self._vsep(self._headerInner))
        self.logToggleBtn = PushButton(self._t("记录", "Log"), self._headerInner)
        self.logToggleBtn.setCheckable(True)
        self.logToggleBtn.setToolTip(self._t("显示/隐藏交互记录 (§9.2)", "Show/hide interaction log (§9.2)"))
        hl.addWidget(self.logToggleBtn)
        self.exportSvgBtn = PrimaryPushButton(FluentIcon.DOWNLOAD, self._t("导出 SVG", "Export"), self._headerInner)
        hl.addWidget(self.exportSvgBtn)
        self.headerScroll.setWidget(self._headerInner)
        hdr_outer.addWidget(self.headerScroll)
        root.addWidget(self.header)

        # ---- Middle 3-column body ----
        mid = QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(0)

        # Left tool rail (vertically scrollable so icon + label never overlap on compact heights)
        self.toolRail = QFrame(self)
        self.toolRail.setFixedWidth(82)
        tr_outer = QVBoxLayout(self.toolRail)
        tr_outer.setContentsMargins(0, 0, 0, 0)
        tr_outer.setSpacing(0)
        self.toolRailScroll = QScrollArea(self.toolRail)
        self.toolRailScroll.setWidgetResizable(True)
        self.toolRailScroll.setFrameShape(QFrame.NoFrame)
        self.toolRailScroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.toolRailScroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._toolRailInner = QWidget(self.toolRailScroll)
        tl = QVBoxLayout(self._toolRailInner)
        tl.setContentsMargins(4, 4, 4, 4)
        tl.setSpacing(2)
        tl.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.toolButtons: Dict[str, _ToolRailButton] = {}
        self.agvToolWidgets: List[QWidget] = []
        for tid, label, key, _mode, icon in self._tool_specs:
            if tid == "---":
                sep = QFrame(self._toolRailInner)
                sep.setFrameShape(QFrame.HLine)
                sep.setFixedHeight(1)
                tl.addWidget(sep)
                continue
            btn = _ToolRailButton(icon, label, self._toolRailInner)
            if tid == "zone":
                btn.setToolTip(self._t(f"{label} ({key}) — 在「功能区域」图层绘制矩形或多边形区域（功能区、备货区、库位、复核区、充电区）", f"{label} ({key}) — Draw rectangle/polygon zones on the Functional Zones layer"))
            elif tid in ("point", "line", "bezier", "rect", "ellipse", "poly"):
                btn.setToolTip(self._t(f"{label} ({key}) — 写入「功能区域」图层", f"{label} ({key}) — Write to Functional Zones layer"))
            elif tid == "station":
                btn.setToolTip(self._t(f"{label} ({key}) — 写入「站点」图层", f"{label} ({key}) — Write to Stations layer"))
            elif tid == "path":
                btn.setToolTip(self._t(f"{label} ({key}) — 写入「路径」图层", f"{label} ({key}) — Write to Paths layer"))
            else:
                btn.setToolTip(f"{label} ({key})")
            btn.clicked.connect(lambda t=tid: self.set_tool(t))
            tl.addWidget(btn)
            self.toolButtons[tid] = btn
            if tid in ("station", "path"):
                self.agvToolWidgets.append(btn)
        tl.addStretch(1)
        self.helpBtn = _ToolRailButton(FluentIcon.INFO, self._t("帮助", "Help"), self._toolRailInner)
        self.helpBtn.setToolTip(self._t("快捷键与操作提示", "Shortcuts and tips"))
        self.helpBtn.clicked.connect(lambda: self.show_toast(self._t("V 选择 · H 平移 · R 矩形 · Z 功能区域 · S 站点 · A 路径 · Tab 切吸附 · Ctrl+Z 撤销", "V Select · H Pan · R Rect · Z Zones · S Station · A Path · Tab Snap · Ctrl+Z Undo")))
        tl.addWidget(self.helpBtn)
        self.toolRailScroll.setWidget(self._toolRailInner)
        tr_outer.addWidget(self.toolRailScroll, 1)
        self.toolRailMoreBtn = PushButton(self._t("↓ 更多工具", "↓ More tools"), self.toolRail)
        self.toolRailMoreBtn.setFixedHeight(22)
        self.toolRailMoreBtn.setToolTip(self._t("向下滚动查看更多绘图工具", "Scroll down for more drawing tools"))
        self.toolRailMoreBtn.clicked.connect(self._scroll_tool_rail_more)
        self.toolRailMoreBtn.hide()
        tr_outer.addWidget(self.toolRailMoreBtn)
        self.toolRailScroll.verticalScrollBar().rangeChanged.connect(lambda _lo, _hi: self._update_tool_rail_more_cue())
        self.toolRailScroll.verticalScrollBar().valueChanged.connect(lambda _v: self._update_tool_rail_more_cue())
        mid.addWidget(self.toolRail)

        # Center canvas host: real InteractiveDrawingWidget + passive overlay
        self.canvasHost = QWidget(self)
        cl = QVBoxLayout(self.canvasHost)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)

        # Functional zone contextual options bar (shown when 'zone' tool is active)
        self.zoneOptionBar = QFrame(self.canvasHost)
        zbl = QHBoxLayout(self.zoneOptionBar)
        zbl.setContentsMargins(12, 4, 12, 4)
        zbl.setSpacing(6)
        zbl.addWidget(CaptionLabel(self._t("功能区域", "Functional Zones"), self.zoneOptionBar))
        self.zoneRectBtn = PushButton(self._t("矩形区域", "Rect zone"), self.zoneOptionBar)
        self.zoneRectBtn.setCheckable(True)
        self.zoneRectBtn.setChecked(True)
        self.zonePolyBtn = PushButton(self._t("多边形区域", "Polygon zone"), self.zoneOptionBar)
        self.zonePolyBtn.setCheckable(True)
        zbl.addWidget(self.zoneRectBtn)
        zbl.addWidget(self.zonePolyBtn)
        zbl.addWidget(self._vsep(self.zoneOptionBar))
        zbl.addWidget(CaptionLabel(self._t("类型", "Type"), self.zoneOptionBar))
        self.zonePresetCombo = QComboBox(self.zoneOptionBar)
        for pkey, (plabel, _bhex, _fhex, _fa) in self._zone_presets.items():
            self.zonePresetCombo.addItem(plabel, pkey)
        self.zonePresetCombo.setFixedWidth(98)
        zbl.addWidget(self.zonePresetCombo)
        zbl.addWidget(CaptionLabel(self._t("目标图层：功能区域", "Target layer: Functional Zones"), self.zoneOptionBar))
        zbl.addStretch(1)
        self.zoneOptionBar.hide()
        cl.addWidget(self.zoneOptionBar)

        # Engineering precision input bar (shown during rect/path/rect-zone drawing)
        self.engInputBar = QFrame(self.canvasHost)
        el = QHBoxLayout(self.engInputBar)
        el.setContentsMargins(12, 4, 12, 4)
        el.setSpacing(6)
        self.engInputTitle = CaptionLabel(self._t("精确输入", "Precise input"), self.engInputBar)
        self.engEdit1Label = CaptionLabel(self._t("宽", "W"), self.engInputBar)
        self.engEdit1 = QLineEdit("2400", self.engInputBar); self.engEdit1.setFixedWidth(68)
        self.engEdit2Label = CaptionLabel(self._t("高", "H"), self.engInputBar)
        self.engEdit2 = QLineEdit("1200", self.engInputBar); self.engEdit2.setFixedWidth(68)
        self.engUnitCombo = QComboBox(self.engInputBar); self.engUnitCombo.addItems(["mm", "m"]); self.engUnitCombo.setFixedWidth(68)
        self.engApplyBtn = PrimaryPushButton(self._t("应用", "Apply"), self.engInputBar)
        self.conflictOpt1Btn = PushButton("", self.engInputBar); self.conflictOpt1Btn.hide()
        self.conflictOpt2Btn = PushButton("", self.engInputBar); self.conflictOpt2Btn.hide()
        for w in (self.engInputTitle, self.engEdit1Label, self.engEdit1, self.engEdit2Label, self.engEdit2, self.engUnitCombo, self.engApplyBtn, self.conflictOpt1Btn, self.conflictOpt2Btn):
            el.addWidget(w)
        el.addStretch(1)
        self.engInputBar.hide()
        cl.addWidget(self.engInputBar)

        self.canvasStage = QWidget(self.canvasHost)
        csl = QVBoxLayout(self.canvasStage)
        csl.setContentsMargins(0, 0, 0, 0)
        csl.addWidget(self.drawingWidget, 1)
        self.overlay = _WorkbenchOverlayWidget(self, self.canvasStage)
        self.canvasStage.installEventFilter(self)
        cl.addWidget(self.canvasStage, 1)

        # Collapsible interaction log (§9.2)
        self.logPanel = QFrame(self.canvasHost)
        self.logPanel.setFixedHeight(130)
        lpl = QVBoxLayout(self.logPanel)
        lpl.setContentsMargins(10, 6, 10, 6)
        lpl.setSpacing(4)
        lph = QHBoxLayout()
        lph.addWidget(StrongBodyLabel(self._t("交互记录", "Interaction log"), self.logPanel))
        self.logStatsLabel = CaptionLabel("", self.logPanel)
        lph.addWidget(self.logStatsLabel, 1)
        self.copyLogBtn = PushButton(FluentIcon.COPY, self._t("复制", "Copy"), self.logPanel)
        lph.addWidget(self.copyLogBtn)
        lpl.addLayout(lph)
        self.logText = QPlainTextEdit(self.logPanel)
        self.logText.setReadOnly(True)
        lpl.addWidget(self.logText, 1)
        self.logPanel.hide()
        cl.addWidget(self.logPanel)

        # Floating zoom bar
        self.zoomBar = QFrame(self.canvasStage)
        zl = QHBoxLayout(self.zoomBar)
        zl.setContentsMargins(6, 4, 6, 4)
        zl.setSpacing(4)
        self.zoomOutBtn = ToolButton(FluentIcon.REMOVE, self.zoomBar); self.zoomOutBtn.setFixedSize(28, 28)
        self.zoomLabelBtn = PushButton("100%", self.zoomBar); self.zoomLabelBtn.setFixedHeight(28)
        self.zoomInBtn = ToolButton(FluentIcon.ADD, self.zoomBar); self.zoomInBtn.setFixedSize(28, 28)
        self.zoomFitBtn = ToolButton(FluentIcon.FIT_PAGE, self.zoomBar); self.zoomFitBtn.setFixedSize(28, 28)
        for w in (self.zoomOutBtn, self.zoomLabelBtn, self.zoomInBtn, self._vsep(self.zoomBar), self.zoomFitBtn):
            zl.addWidget(w)

        # Toast notice
        self.noticeLabel = QLabel("", self.canvasStage)
        self.noticeLabel.setAlignment(Qt.AlignCenter)
        self.noticeLabel.hide()
        self._notice_timer = QTimer(self)
        self._notice_timer.setSingleShot(True)
        self._notice_timer.timeout.connect(self.noticeLabel.hide)
        self._fit_timer = QTimer(self)
        self._fit_timer.setSingleShot(True)
        self._fit_timer.timeout.connect(self._on_settled_canvas_resize)

        mid.addWidget(self.canvasHost, 1)

        # Right panel: Properties + Layers + Object tree (vertically scrollable to avoid squishing)
        self.sidePanel = QFrame(self)
        self.sidePanel.setFixedWidth(308)
        sp_outer = QVBoxLayout(self.sidePanel)
        sp_outer.setContentsMargins(0, 0, 0, 0)
        sp_outer.setSpacing(0)
        self.sidePanelScroll = QScrollArea(self.sidePanel)
        self.sidePanelScroll.setWidgetResizable(True)
        self.sidePanelScroll.setFrameShape(QFrame.NoFrame)
        self.sidePanelScroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sidePanelScroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._sidePanelInner = QWidget(self.sidePanelScroll)
        sl = QVBoxLayout(self._sidePanelInner)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(0)

        self.propsSection = QFrame(self._sidePanelInner)
        pl = QVBoxLayout(self.propsSection)
        pl.setContentsMargins(12, 10, 12, 10)
        pl.setSpacing(6)
        ph = QHBoxLayout()
        ph.addWidget(StrongBodyLabel(self._t("属性", "Properties"), self.propsSection))
        ph.addStretch(1)
        self.deleteBtn = ToolButton(FluentIcon.DELETE, self.propsSection); self.deleteBtn.setToolTip(self._t("删除 Delete", "Delete"))
        self.clearSelBtn = ToolButton(FluentIcon.CLOSE, self.propsSection); self.clearSelBtn.setToolTip(self._t("取消选择 Esc", "Clear selection Esc"))
        ph.addWidget(self.deleteBtn)
        ph.addWidget(self.clearSelBtn)
        pl.addLayout(ph)

        id_row = QHBoxLayout()
        self.identityTitle = StrongBodyLabel(self._t("未选择对象", "No selection"), self.propsSection)
        self.identityBadge = CaptionLabel(self._t("画布", "Canvas"), self.propsSection)
        id_row.addWidget(self.identityTitle)
        id_row.addStretch(1)
        id_row.addWidget(self.identityBadge)
        pl.addLayout(id_row)

        self.nameRow = QWidget(self.propsSection)
        nr_lay = QHBoxLayout(self.nameRow)
        nr_lay.setContentsMargins(0, 0, 0, 0)
        nr_lay.setSpacing(6)
        nr_lbl = CaptionLabel(self._t("名称", "Name"), self.nameRow)
        nr_lbl.setFixedWidth(52)
        self.nameEdit = QLineEdit(self.nameRow)
        self.nameEdit.setPlaceholderText(self._t("对象名称", "Object name"))
        self.nameEdit.setMinimumHeight(28)
        nr_lay.addWidget(nr_lbl)
        nr_lay.addWidget(self.nameEdit, 1)
        self.nameRow.hide()
        pl.addWidget(self.nameRow)

        self.geomGroup = QWidget(self.propsSection)
        gl = QVBoxLayout(self.geomGroup)
        gl.setContentsMargins(0, 2, 0, 0)
        gl.setSpacing(4)
        r1 = QHBoxLayout(); r1.setSpacing(4); self.spinX = self._make_num_spin("X", r1); self.spinY = self._make_num_spin("Y", r1); gl.addLayout(r1)
        r2 = QHBoxLayout(); r2.setSpacing(4); self.spinW = self._make_num_spin(self._t("宽", "W"), r2); self.spinH = self._make_num_spin(self._t("高", "H"), r2); gl.addLayout(r2)
        pl.addWidget(self.geomGroup)

        self.connLabel = CaptionLabel("", self.propsSection)
        self.connLabel.setWordWrap(True)
        pl.addWidget(self.connLabel)

        self.pathDirRow = QWidget(self.propsSection)
        pd_lay = QHBoxLayout(self.pathDirRow)
        pd_lay.setContentsMargins(0, 0, 0, 0)
        pd_lay.setSpacing(6)
        pd_lbl = CaptionLabel(self._t("方向", "Direction"), self.pathDirRow)
        pd_lbl.setFixedWidth(52)
        self.pathDirCombo = QComboBox(self.pathDirRow)
        for dkey in PATH_DIRECTIONS:
            self.pathDirCombo.addItem(self._path_direction_labels[dkey], dkey)
        self.pathDirCombo.setMinimumHeight(28)
        pd_lay.addWidget(pd_lbl)
        pd_lay.addWidget(self.pathDirCombo, 1)
        self.pathDirRow.hide()
        pl.addWidget(self.pathDirRow)

        self.styleGroup = QWidget(self.propsSection)
        stl = QVBoxLayout(self.styleGroup)
        stl.setContentsMargins(0, 2, 0, 0)
        stl.setSpacing(6)
        st_row = QHBoxLayout()
        st_row.setSpacing(6)
        st_lbl = CaptionLabel(self._t("描边", "Stroke"), self.styleGroup)
        st_lbl.setFixedWidth(52)
        st_row.addWidget(st_lbl)
        self.strokeSwatch = _ColorSwatchButton(parent=self.styleGroup)
        self.strokeWidthSpin = QDoubleSpinBox(self.styleGroup)
        self.strokeWidthSpin.setRange(0.5, 18.0); self.strokeWidthSpin.setDecimals(1); self.strokeWidthSpin.setSingleStep(0.5); self.strokeWidthSpin.setSuffix(" px"); self.strokeWidthSpin.setMinimumHeight(28)
        st_row.addWidget(self.strokeSwatch, 1); st_row.addWidget(self.strokeWidthSpin)
        stl.addLayout(st_row)

        self.fillRow = QWidget(self.styleGroup)
        fl = QHBoxLayout(self.fillRow); fl.setContentsMargins(0, 0, 0, 0); fl.setSpacing(6)
        fl_lbl = CaptionLabel(self._t("填充", "Fill"), self.fillRow)
        fl_lbl.setFixedWidth(52)
        fl.addWidget(fl_lbl)
        self.fillSwatch = _ColorSwatchButton(parent=self.fillRow)
        self.alphaSpin = QDoubleSpinBox(self.fillRow)
        self.alphaSpin.setRange(0.0, 100.0); self.alphaSpin.setDecimals(0); self.alphaSpin.setSuffix(" %"); self.alphaSpin.setMinimumHeight(28)
        field_width = max(94, self.strokeWidthSpin.sizeHint().width(), self.alphaSpin.sizeHint().width())
        self.strokeWidthSpin.setFixedWidth(field_width)
        self.alphaSpin.setFixedWidth(field_width)
        fl.addWidget(self.fillSwatch, 1); fl.addWidget(self.alphaSpin)
        stl.addWidget(self.fillRow)

        self.opacitySliderRow = QWidget(self.styleGroup)
        ol = QHBoxLayout(self.opacitySliderRow); ol.setContentsMargins(0, 0, 0, 0); ol.setSpacing(6)
        ol.addWidget(CaptionLabel(self._t("不透明度", "Opacity"), self.opacitySliderRow))
        self.opacitySlider = QSlider(Qt.Horizontal, self.opacitySliderRow)
        self.opacitySlider.setRange(0, 100)
        self.opacitySlider.setMinimumHeight(22)
        ol.addWidget(self.opacitySlider, 1)
        stl.addWidget(self.opacitySliderRow)
        pl.addWidget(self.styleGroup)
        sl.addWidget(self.propsSection)

        # Layer section
        self.layersSection = QFrame(self._sidePanelInner)
        ll = QVBoxLayout(self.layersSection)
        ll.setContentsMargins(12, 8, 12, 8)
        ll.setSpacing(4)
        lh = QHBoxLayout()
        lh.addWidget(StrongBodyLabel(self._t("图层", "Layers"), self.layersSection))
        lh.addStretch(1)
        self.loadBasemapBtn = PushButton(self._t("示例底图", "Demo basemap"), self.layersSection)
        self.loadBasemapBtn.setToolTip(self._t("在空的「仓库底图」层载入一号仓库底图（保留已有区域/站点/路径）", "Load Warehouse 01 basemap into empty basemap layer (keep existing zones/stations/paths)"))
        self.loadBasemapBtn.setFixedHeight(24)
        lh.addWidget(self.loadBasemapBtn)
        ll.addLayout(lh)
        self.layerRows: Dict[str, Tuple[QWidget, CaptionLabel, ToolButton, ToolButton]] = {}
        for lid, lname, _z, _col, readonly in self._layer_specs:
            row = QFrame(self.layersSection)
            rl = QHBoxLayout(row); rl.setContentsMargins(4, 2, 4, 2); rl.setSpacing(6)
            nameBtn = PushButton(lname, row)
            nameBtn.clicked.connect(lambda _=False, l=lid: self.select_layer(l))
            cntLbl = CaptionLabel("", row)
            cntLbl.setFixedWidth(20)
            cntLbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            eyeBtn = ToolButton(FluentIcon.VIEW, row); eyeBtn.setFixedSize(26, 26)
            eyeBtn.clicked.connect(lambda _=False, l=lid: self.toggle_layer_visible(l))
            lockBtn = ToolButton(row); lockBtn.setFixedSize(26, 26); lockBtn.setEnabled(not readonly)
            lockBtn.setToolTip(self._t("底图只读", "Basemap read-only") if readonly else self._t("锁定 / 解锁", "Lock / Unlock"))
            if not readonly:
                lockBtn.clicked.connect(lambda _=False, l=lid: self.toggle_layer_locked(l))
            rl.addWidget(nameBtn, 1); rl.addWidget(cntLbl); rl.addWidget(eyeBtn); rl.addWidget(lockBtn)
            ll.addWidget(row)
            self.layerRows[lid] = (row, cntLbl, eyeBtn, lockBtn)
        sl.addWidget(self.layersSection)

        # Object list/tree (allows locating hidden/locked entities!)
        self.objectTreeSection = QFrame(self._sidePanelInner)
        otl = QVBoxLayout(self.objectTreeSection)
        otl.setContentsMargins(12, 8, 12, 10)
        otl.setSpacing(4)
        otl.addWidget(StrongBodyLabel(self._t("对象列表", "Object list"), self.objectTreeSection))
        self.objectList = QListWidget(self.objectTreeSection)
        self.objectList.setMinimumHeight(140)
        self.objectList.itemClicked.connect(self._on_object_list_clicked)
        otl.addWidget(self.objectList, 1)
        sl.addWidget(self.objectTreeSection, 1)
        self.sidePanelScroll.setWidget(self._sidePanelInner)
        sp_outer.addWidget(self.sidePanelScroll)
        mid.addWidget(self.sidePanel)
        root.addLayout(mid, 1)

        # ---- Footer status bar ----
        self.footer = QFrame(self)
        self.footer.setFixedHeight(34)
        ftl = QHBoxLayout(self.footer); ftl.setContentsMargins(12, 0, 12, 0); ftl.setSpacing(6)
        self.modeStatusLabel = StrongBodyLabel(self._t("选择", "Select"), self.footer)
        self.hintStatusLabel = CaptionLabel(self._tool_hints["select"], self.footer)
        self.hintStatusLabel.setMinimumWidth(0)
        self.hintStatusLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.xyLabel = CaptionLabel("X 0.00  Y 0.00 m", self.footer)
        self.snapBtn = PushButton(self._t("吸附", "Snap"), self.footer); self.snapBtn.setCheckable(True); self.snapBtn.setChecked(True)
        self.gridBtn = PushButton(self._t("网格", "Grid"), self.footer); self.gridBtn.setCheckable(True); self.gridBtn.setChecked(True)
        self.orthoBtn = PushButton(self._t("正交", "Ortho"), self.footer); self.orthoBtn.setCheckable(True); self.orthoBtn.setChecked(False)
        for w in (self.modeStatusLabel, self._vsep(self.footer), self.hintStatusLabel, self.xyLabel, self._vsep(self.footer), self.snapBtn, self.gridBtn, self.orthoBtn):
            ftl.addWidget(w, 1 if w is self.hintStatusLabel else 0)
        root.addWidget(self.footer)

        # Inline color popover
        self.color_popover = ColorPopover(self)
        self.color_popover.previewChanged.connect(self._on_color_preview)
        self.color_popover.committed.connect(self._on_color_commit)
        self.color_popover.cancelled.connect(self._on_color_cancel)

        # Wire UI signals
        self.undoBtn.clicked.connect(self.undo)
        self.redoBtn.clicked.connect(self.redo)
        self.blankBtn.clicked.connect(self.new_blank_scene)
        self.resetBtn.clicked.connect(self.reset_demo_scene)
        self.zoneRectBtn.clicked.connect(lambda: self.set_zone_shape("rect"))
        self.zonePolyBtn.clicked.connect(lambda: self.set_zone_shape("polygon"))
        self.zonePresetCombo.currentIndexChanged.connect(
            lambda _idx: self.set_zone_preset(self.zonePresetCombo.currentData() or "zone")
        )
        self.loadBasemapBtn.clicked.connect(self.load_demo_basemap_only)
        self.nameEdit.editingFinished.connect(self._on_name_edited)
        self.pathDirCombo.currentIndexChanged.connect(self._on_path_direction_changed)
        self.unitCombo.currentTextChanged.connect(self._on_unit_changed)
        self.engSwitch.checkedChanged.connect(self._on_eng_toggled)
        self.agvSwitch.checkedChanged.connect(self._on_agv_toggled)
        self.logToggleBtn.toggled.connect(self.logPanel.setVisible)
        self.copyLogBtn.clicked.connect(self._copy_log)
        self.exportSvgBtn.clicked.connect(self._on_export_svg_clicked)
        self.deleteBtn.clicked.connect(self.delete_selected)
        self.clearSelBtn.clicked.connect(self.clear_selection)
        self.strokeSwatch.clicked.connect(lambda: self._open_color_popover("strokeColor"))
        self.fillSwatch.clicked.connect(lambda: self._open_color_popover("fillColor"))
        self.strokeWidthSpin.editingFinished.connect(self._on_stroke_width_committed)
        self.alphaSpin.editingFinished.connect(self._on_alpha_spin_committed)
        self.opacitySlider.sliderPressed.connect(self._on_opacity_slider_pressed)
        self.opacitySlider.valueChanged.connect(self._on_opacity_slider_preview)
        self.opacitySlider.sliderReleased.connect(self._on_opacity_slider_released)
        for sp, key in ((self.spinX, "x"), (self.spinY, "y"), (self.spinW, "w"), (self.spinH, "h")):
            sp.editingFinished.connect(lambda k=key, s=sp: self._on_geom_edited(k, s.value()))
        self.engApplyBtn.clicked.connect(self._on_eng_input_apply)
        self.conflictOpt1Btn.clicked.connect(lambda: self._resolve_conflict(0))
        self.conflictOpt2Btn.clicked.connect(lambda: self._resolve_conflict(1))
        self.snapBtn.toggled.connect(self._on_snap_toggled)
        self.gridBtn.toggled.connect(self._on_grid_toggled)
        self.orthoBtn.toggled.connect(self._on_ortho_toggled)
        self.zoomOutBtn.clicked.connect(lambda: self._zoom_by(1 / 1.2))
        self.zoomInBtn.clicked.connect(lambda: self._zoom_by(1.2))
        self.zoomLabelBtn.clicked.connect(self.fit_view)
        self.zoomFitBtn.clicked.connect(self.fit_view)

    def _connect_editor_signals(self):
        dw = self.drawingWidget
        dw.primitiveAdded.connect(self._on_primitive_added)
        dw.primitiveRemoved.connect(lambda pid: self._record_event("removed", self._t(f"移除 {pid[:8]}", f"Removed {pid[:8]}")))
        dw.selectionChanged.connect(self._on_selection_changed)
        dw.changeSetCommitted.connect(self._on_changeset_committed)
        dw.constraintConflict.connect(self._on_constraint_conflict)
        dw.deleteBlocked.connect(self._on_delete_blocked)
        dw.mouseMoved.connect(self._on_mouse_moved) if hasattr(dw, "mouseMoved") else None
        if dw.canvas is not None:
            dw.canvas.mouseMoved.connect(self._on_canvas_mouse_moved)
            dw.canvas.cameraChanged.connect(self._on_camera_changed)
            dw.canvas.interaction_manager.setPopoverCloser(self._close_popover_if_open)
            dw.canvas.interaction_manager.setPrimitiveInitializer(self._initialize_created_primitive)
            dw.canvas.interaction_manager.snapChanged.connect(lambda _s: self.overlay.update())
            dw.canvas.interaction_manager.interactionStateChanged.connect(self._on_interaction_state_changed)
            dw.canvas.interaction_manager.panDeltaRequested.connect(lambda _dx, _dy: self._mark_user_view())
            if dw.canvas.canvas is not None and hasattr(dw.canvas.canvas, "events"):
                try:
                    dw.canvas.canvas.events.mouse_wheel.connect(lambda _e: self._mark_user_view())
                except Exception:
                    pass
            if dw.canvas.view is not None and hasattr(dw.canvas.view, "events"):
                try:
                    dw.canvas.view.events.mouse_move.connect(self._on_view_mouse_move_mark_user)
                except Exception:
                    pass

    def _mark_user_view(self):
        self._has_user_view = True
        self._initial_fit_pending = False

    def _on_view_mouse_move_mark_user(self, event):
        cv = self.drawingWidget.canvas
        if cv is None or cv.view is None or not getattr(cv.view.camera, "interactive", False):
            return
        if getattr(event, "is_dragging", False) or getattr(event, "button", None) is not None:
            self._mark_user_view()

    def _make_num_spin(self, label: str, layout: QHBoxLayout) -> QDoubleSpinBox:
        layout.addWidget(CaptionLabel(label, self.geomGroup))
        sp = QDoubleSpinBox(self.geomGroup)
        sp.setRange(-100000.0, 100000.0)
        sp.setDecimals(2)
        sp.setSingleStep(0.1)
        sp.setSuffix(" m")
        sp.setMinimumHeight(28)
        sp.setMinimumWidth(78)
        layout.addWidget(sp, 1)
        return sp

    @staticmethod
    def _vsep(parent: QWidget) -> QFrame:
        f = QFrame(parent); f.setFrameShape(QFrame.VLine); f.setFixedHeight(18); return f

    def _sync_active_handles(self):
        """Enable temporary edit handles only for a single editable non-AGV/non-basemap geometry."""
        cv = self.drawingWidget.canvas
        want = False
        if cv is not None and self.current_tool() == "select":
            sel_ids = self.drawingWidget.getSelectedPrimitives()
            if len(sel_ids) == 1:
                ent = cv.document.entities.get(sel_ids[0])
                if ent is not None and ent.layer_id != "basemap" and not ent.data.locked:
                    lyr = cv.layer_manager.getLayer(ent.layer_id)
                    if (
                        lyr is not None
                        and lyr.visible
                        and not lyr.locked
                        and ent.kind not in ("station", "path")
                        and ent.data.type_name in ("rectangle", "circle", "polygon", "line", "bezier", "arc")
                    ):
                        want = True
        if self.drawingWidget.getCreateHandles() != want:
            self.drawingWidget.setCreateHandles(want)

    def _build_zone_style(self, preset_key: Optional[str] = None) -> StyleData:
        key = preset_key or self._zone_preset
        _label, bhex, fhex, falpha = self._zone_presets.get(key, self._zone_presets["zone"])
        return StyleData(
            borderColor=rgba_from_hex(bhex),
            borderWidth=2.0,
            fillColor=rgba_from_hex(fhex, falpha),
            filled=True,
            showBorder=True,
        )

    def _peek_zone_name(self, preset_key: Optional[str] = None) -> Tuple[str, str, int]:
        """Compute next non-colliding zone name WITHOUT advancing counter."""
        key = preset_key or self._zone_preset
        prefix = self._zone_presets.get(key, self._zone_presets["zone"])[0]
        existing = {ent.data.name for ent in self.document.entities.values()}
        idx = self._zone_counters.get(key, 0) + 1
        while f"{prefix} {idx}" in existing:
            idx += 1
        return (f"{prefix} {idx}", key, idx)

    def _commit_zone_counter(self, key: str, idx: int) -> None:
        if idx > self._zone_counters.get(key, 0):
            self._zone_counters[key] = idx

    def _on_primitive_added(self, pid: str) -> None:
        if self._pending_zone_counter is not None:
            p_name, p_key, p_idx = self._pending_zone_counter
            ent = self.document.entities.get(pid)
            if ent is not None and ent.data.name == p_name and _is_zone_entity(ent):
                self._commit_zone_counter(p_key, p_idx)
                self._pending_zone_counter = None
        self._record_event("added", self._t(f"添加 {pid[:8]}", f"Added {pid[:8]}"))

    def _initialize_created_primitive(self, data) -> None:
        """Stamp semantic zone style/name/metadata BEFORE commit (counter advances only on success)."""
        if not self._active_zone_tool:
            return
        if isinstance(data, (RectangleData, PolygonData)):
            data.style = self._build_zone_style()
            name, key, idx = self._peek_zone_name()
            data.name = name
            self._pending_zone_counter = (name, key, idx)
            ud = dict(data.userData or {})
            ud["role"] = "zone"
            ud["zoneType"] = self._zone_preset
            data.userData = ud

    def set_zone_shape(self, shape: str):
        """Select zone drawing geometry: 'rect' or 'polygon'."""
        if shape not in ("rect", "polygon"):
            raise ValueError(f"Unsupported zone shape: {shape}")
        self._zone_shape = shape
        self.zoneRectBtn.blockSignals(True); self.zoneRectBtn.setChecked(shape == "rect"); self.zoneRectBtn.blockSignals(False)
        self.zonePolyBtn.blockSignals(True); self.zonePolyBtn.setChecked(shape == "polygon"); self.zonePolyBtn.blockSignals(False)
        if self._active_zone_tool:
            target = InteractionMode.DRAW_RECTANGLE if shape == "rect" else InteractionMode.DRAW_POLYGON
            self.drawingWidget.setInteractionMode(target)
            self.drawingWidget.setDefaultStyle(self._build_zone_style())
        self.refresh_ui()

    def set_zone_preset(self, preset_key: str):
        """Select functional zone preset ('zone', 'staging', 'slot', 'review', 'charge')."""
        if preset_key not in self._zone_presets:
            raise ValueError(f"Unsupported zone preset: {preset_key}")
        self._zone_preset = preset_key
        idx = self.zonePresetCombo.findData(preset_key)
        if idx >= 0 and self.zonePresetCombo.currentIndex() != idx:
            self.zonePresetCombo.blockSignals(True)
            self.zonePresetCombo.setCurrentIndex(idx)
            self.zonePresetCombo.blockSignals(False)
        if self._active_zone_tool:
            self.drawingWidget.setDefaultStyle(self._build_zone_style(preset_key))
        self.refresh_ui()

    def _on_interaction_state_changed(self, info: dict):
        if info.get("mode_reset_to_select") and self._active_zone_tool:
            self._active_zone_tool = False
            self.drawingWidget.setDefaultStyle(self._base_default_style.copy())
        if not self._suppress_refresh:
            self.refresh_ui()

    def _warn_if_target_layer_unavailable(self, layer_id: str, tool_label: str):
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        lyr = cv.layer_manager.getLayer(layer_id)
        if lyr is None:
            return
        if not lyr.visible:
            self.show_toast(self._t(f"「{lyr.name}」图层当前已隐藏，请先显示后再绘制{tool_label}", f"Layer {lyr.name} is hidden; show it before drawing {tool_label}"))
        elif lyr.locked:
            self.show_toast(self._t(f"「{lyr.name}」图层当前已锁定，请先解锁后再绘制{tool_label}", f"Layer {lyr.name} is locked; unlock it before drawing {tool_label}"))

    def set_tool(self, tool: str):
        if self.color_popover.is_open:
            self.color_popover.cancel()
        self._pending_zone_counter = None
        if tool == "zone":
            self._active_zone_tool = True
            target = InteractionMode.DRAW_RECTANGLE if self._zone_shape == "rect" else InteractionMode.DRAW_POLYGON
            self.drawingWidget.setInteractionMode(target)
            self.drawingWidget.setDefaultStyle(self._build_zone_style())
            self._warn_if_target_layer_unavailable("zones", self._t("功能区域", "Functional Zones"))
        else:
            if self._active_zone_tool:
                self._active_zone_tool = False
                self.drawingWidget.setDefaultStyle(self._base_default_style.copy())
            target = next((m for tid, _, _, m, _ in self._tool_specs if tid == tool), InteractionMode.MOVE)
            self.drawingWidget.setInteractionMode(target)
            if tool in ("point", "line", "bezier", "rect", "ellipse", "poly"):
                self._warn_if_target_layer_unavailable("zones", self._t("图形", "shapes"))
            elif tool == "station":
                self._warn_if_target_layer_unavailable("stations", self._t("站点", "Stations"))
            elif tool == "path":
                self._warn_if_target_layer_unavailable("paths", self._t("路径", "Paths"))
        self._pending_conflict = None
        self.conflictOpt1Btn.hide()
        self.conflictOpt2Btn.hide()
        self._sync_active_handles()
        self.refresh_ui()

    def current_tool(self) -> str:
        mode = self.drawingWidget.getInteractionMode()
        if self._active_zone_tool and mode in (InteractionMode.DRAW_RECTANGLE, InteractionMode.DRAW_POLYGON):
            return "zone"
        return _MODE_TO_TOOL.get(mode, "select")

    def undo(self) -> bool:
        if self.color_popover.is_open:
            self.color_popover.cancel()
            return True
        if self.drawingWidget.canvas and self.drawingWidget.canvas.interaction_manager.isBusy():
            self.drawingWidget.canvas.interaction_manager.cancelCurrentOperation()
            return True
        ok = self.drawingWidget.undo()
        self.refresh_ui()
        self.overlay.update()
        return ok

    def redo(self) -> bool:
        ok = self.drawingWidget.redo()
        self.refresh_ui()
        self.overlay.update()
        return ok

    def clear_selection(self):
        self.drawingWidget.clearSelection()
        self.refresh_ui()
        self.overlay.update()

    def delete_selected(self, cascade: bool = False) -> bool:
        ids = self.drawingWidget.getSelectedPrimitives()
        if not ids:
            return False
        removed = self.drawingWidget.removePrimitives(ids, cascade=cascade)
        self.refresh_ui()
        self.overlay.update()
        return removed > 0

    def select_layer(self, layer_id: str):
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        lyr = cv.layer_manager.getLayer(layer_id)
        if lyr is None or not lyr.visible or lyr.locked or layer_id == "basemap":
            self.show_toast(self._t("该层已锁定或隐藏", "Layer is locked or hidden"))
            return
        ids = [p.id for p in lyr.getAllPrimitives() if p.data.visible and not p.data.locked]
        self.drawingWidget.setInteractionMode(InteractionMode.MOVE)
        cv.selection_manager.setSelection(ids)
        self.refresh_ui()

    def toggle_layer_visible(self, layer_id: str):
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        lyr = cv.layer_manager.getLayer(layer_id)
        if lyr is None:
            return
        self.drawingWidget.setLayerVisible(layer_id, not lyr.visible)
        self._sync_active_handles()
        self.refresh_ui()
        self.overlay.update()

    def toggle_layer_locked(self, layer_id: str):
        if layer_id == "basemap":
            return
        cv = self.drawingWidget.canvas
        if cv is None:
            return
        lyr = cv.layer_manager.getLayer(layer_id)
        if lyr is None:
            return
        self.drawingWidget.setLayerLocked(layer_id, not lyr.locked)
        self._sync_active_handles()
        self.refresh_ui()
        self.overlay.update()

    def _on_selection_changed(self, ids: List[str]):
        if self._suppress_refresh:
            return
        self._sync_active_handles()
        self._record_event("selection", self._t(f"选中 {len(ids)} 项: {ids}", f"Selected {len(ids)} items: {ids}"))
        self.refresh_ui()
        self.overlay.update()

    def _on_changeset_committed(self, cs):
        if self._suppress_refresh:
            return
        if self._is_blank_scene and cs.added:
            # Lock camera after the first user-drawn object so bar toggles don't auto-zoom away
            self._mark_user_view()
        self._record_event("commit", f"rev={cs.revision} {cs.source} {cs.label}")
        self.refresh_ui()
        self.overlay.update()

    def _update_zoom_label(self):
        cv = self.drawingWidget.canvas
        if cv is not None and cv.view is not None and hasattr(cv.view.camera, "rect"):
            base_w = max(1e-3, float(getattr(self, "_fit_rect_width", 25.0)))
            pct = int(round((base_w / max(1e-3, float(cv.view.camera.rect.width))) * 100))
            txt = f"{pct}%"
            if self.zoomLabelBtn.text() != txt:
                self.zoomLabelBtn.setText(txt)

    def _on_camera_changed(self):
        if self._is_shutdown:
            return
        self._update_zoom_label()
        cv = self.drawingWidget.canvas
        if cv is not None and self._last_cursor_screen is not None and cv.coordinate_system.is_transform_valid():
            wx, wy = cv.coordinate_system.screenToWorld(self._last_cursor_screen[0], self._last_cursor_screen[1])
            self._last_cursor_world = (float(wx), float(wy))
            dx = convert_length(wx, self.document.unit, self.display_unit)
            dy = convert_length(wy, self.document.unit, self.display_unit)
            self.xyLabel.setText(f"X {dx:.2f}  Y {dy:.2f} {self.display_unit}")
        self.overlay.update()

    def _on_canvas_mouse_moved(self, screen, world):
        if screen is not None and len(screen) >= 2:
            self._last_cursor_screen = (float(screen[0]), float(screen[1]))
        wx, wy = float(world[0]), float(world[1])
        self._last_cursor_world = (wx, wy)
        dx = convert_length(wx, self.document.unit, self.display_unit)
        dy = convert_length(wy, self.document.unit, self.display_unit)
        self.xyLabel.setText(f"X {dx:.2f}  Y {dy:.2f} {self.display_unit}")
        # Skip full overlay repaint during idle mouse hover (snapChanged & cameraChanged already repaint overlay)
        cv = self.drawingWidget.canvas
        if cv is not None:
            im = cv.interaction_manager
            if im.isBusy() or im.active_snap is not None:
                self.overlay.update()

    def _record_event(self, key: str, msg: str):
        if key in self._signal_counts:
            self._signal_counts[key] += 1
        cv = self.drawingWidget.canvas
        rev = cv.document.revision if cv else 0
        gesture = cv.interaction_manager.gesture_state if cv else "idle"
        line = f"[rev {rev} | {self.current_tool()}/{gesture}] {msg}"
        self._log_lines.append(line)
        if len(self._log_lines) > 120:
            self._log_lines = self._log_lines[-120:]
        if self.logToggleBtn.isChecked() or self.logPanel.isVisible():
            self.logText.setPlainText("\n".join(self._log_lines))
        self.logStatsLabel.setText(
            f"add={self._signal_counts['added']} rem={self._signal_counts['removed']} sel={self._signal_counts['selection']} conflict={self._signal_counts['conflict']}"
        )

    def _copy_log(self):
        QApplication.clipboard().setText("\n".join(self._log_lines))
        self.show_toast(self._t("已复制交互记录", "Interaction log copied"))

    def show_toast(self, message: str):
        self.noticeLabel.setText(message)
        max_w = max(180, self.canvasStage.width() - 40) if self.canvasStage.width() > 0 else 640
        target_w = min(max_w, max(180, self.noticeLabel.fontMetrics().horizontalAdvance(message) + 36))
        self.noticeLabel.setFixedSize(target_w, 32)
        self.noticeLabel.show()
        self._position_overlays()
        self.noticeLabel.raise_()
        self._notice_timer.start(2200)

    def _update_tool_rail_more_cue(self):
        sb = self.toolRailScroll.verticalScrollBar()
        has_more = sb.maximum() > 0 and sb.value() < sb.maximum()
        self.toolRailMoreBtn.setVisible(has_more)

    def _scroll_tool_rail_more(self):
        sb = self.toolRailScroll.verticalScrollBar()
        sb.setValue(min(sb.maximum(), sb.value() + max(120, sb.pageStep())))

    def _position_overlays(self):
        self._update_tool_rail_more_cue()
        cw, ch = self.canvasStage.width(), self.canvasStage.height()
        self.overlay.setGeometry(0, 0, cw, ch)
        self.overlay.raise_()
        self.zoomBar.adjustSize()
        self.zoomBar.move(max(12, cw - self.zoomBar.width() - 18), max(12, ch - self.zoomBar.height() - 16))
        self.zoomBar.raise_()
        if self.noticeLabel.isVisible():
            nx = max(12, (cw - self.noticeLabel.width()) // 2)
            ny = max(12, ch - self.noticeLabel.height() - 22)
            nrect = QRectF(nx, ny, self.noticeLabel.width(), self.noticeLabel.height())
            zrect = QRectF(self.zoomBar.geometry()).adjusted(-10, -6, 10, 6)
            if nrect.intersects(zrect):
                ny = max(12, self.zoomBar.y() - self.noticeLabel.height() - 10)
            self.noticeLabel.move(nx, ny)
            self.noticeLabel.raise_()

    def event(self, event):
        if event.type() in (QEvent.ShortcutOverride, QEvent.KeyPress) and event.key() == Qt.Key_Escape:
            popover = getattr(self, 'color_popover', None)
            if popover is not None and popover.is_open:
                if event.type() == QEvent.KeyPress:
                    popover.cancel()
                event.accept()
                return True
        return super().event(event)

    def eventFilter(self, obj, event):
        if obj is self.canvasStage and event.type() in (QEvent.Resize, QEvent.Show):
            cw, ch = self._current_canvas_size()
            if cw > 60 and ch > 60:
                if not self._has_user_view:
                    self._apply_fit_rect()
                else:
                    self._preserve_user_view_on_resize(cw, ch)
                # Coalesce deferred layout passes (e.g. Gallery initial sizing, engInputBar toggle)
                self._fit_timer.start(0)
            self._position_overlays()
        return super().eventFilter(obj, event)

    def refresh_ui(self):
        cv = self.drawingWidget.canvas
        tool = self.current_tool()
        for tid, btn in self.toolButtons.items():
            btn.setChecked(tid == tool)
        for w in self.agvToolWidgets:
            w.setVisible(self.flag_agv)

        # Contextual zone options bar visible when 'zone' tool is active
        self.zoneOptionBar.setVisible(tool == "zone")
        if tool == "zone":
            self.zoneRectBtn.blockSignals(True); self.zoneRectBtn.setChecked(self._zone_shape == "rect"); self.zoneRectBtn.blockSignals(False)
            self.zonePolyBtn.blockSignals(True); self.zonePolyBtn.setChecked(self._zone_shape == "polygon"); self.zonePolyBtn.blockSignals(False)

        # Engineering input bar visible when drawing rect/path/rect-zone with eng enabled
        show_input = self.flag_eng and (tool in ("rect", "path") or (tool == "zone" and self._zone_shape == "rect"))
        self.engInputBar.setVisible(show_input)
        if tool == "rect":
            self.engInputTitle.setText(self._t("精确矩形", "Exact rectangle"))
            self.engEdit1Label.setText(self._t("宽", "W")); self.engEdit2Label.setText(self._t("高", "H"))
            self.engApplyBtn.setText(self._t("创建", "Create"))
        elif tool == "zone" and self._zone_shape == "rect":
            preset_lbl = self._zone_presets.get(self._zone_preset, self._zone_presets["zone"])[0]
            self.engInputTitle.setText(self._t(f"精确{preset_lbl}", f"Exact {preset_lbl}"))
            self.engEdit1Label.setText(self._t("宽", "W")); self.engEdit2Label.setText(self._t("高", "H"))
            self.engApplyBtn.setText(self._t("创建", "Create"))
        elif tool == "path":
            self.engInputTitle.setText(self._t("路径定长/角", "Path length / angle"))
            self.engEdit1Label.setText(self._t("长", "Length")); self.engEdit2Label.setText(self._t("角(°)", "Angle (°)"))
            self.engApplyBtn.setText(self._t("确认终点", "Confirm end"))

        self.undoBtn.setEnabled(self.drawingWidget.canUndo())
        self.redoBtn.setEnabled(self.drawingWidget.canRedo())
        self.modeStatusLabel.setText(next((lbl for tid, lbl, _, _, _ in self._tool_specs if tid == tool), tool))
        self.hintStatusLabel.setText(self._tool_hints.get(tool, ""))

        self._update_zoom_label()

        # Contextual properties
        sel_ids = self.drawingWidget.getSelectedPrimitives()
        self.deleteBtn.setVisible(bool(sel_ids))
        self.clearSelBtn.setVisible(bool(sel_ids))
        if not sel_ids or cv is None:
            self.identityTitle.setText(self._t("未选择对象", "No selection"))
            self.identityBadge.setText(self._t("画布", "Canvas"))
            self.nameRow.hide()
            self.geomGroup.hide()
            self.connLabel.hide()
            self.pathDirRow.hide()
            self.styleGroup.hide()
        elif len(sel_ids) > 1:
            prims = [cv.getPrimitive(pid) for pid in sel_ids if cv.getPrimitive(pid) is not None]
            summary = summarize_selection_styles(prims)
            self.identityTitle.setText(self._t(f"已选 {len(prims)} 个对象", f"{len(prims)} objects selected"))
            self.identityBadge.setText(self._t("多选", "Multi"))
            self.nameRow.hide()
            self.geomGroup.hide()
            self.connLabel.hide()
            self.pathDirRow.hide()
            self.styleGroup.show()
            sc = summary.get("strokeColor")
            self.strokeSwatch.setColorState(sc if sc not in (None, MIXED_VALUE) else (0.5, 0.5, 0.5, 1.0), mixed=(sc is MIXED_VALUE), dark=self.is_dark)
            sw = summary.get("strokeWidth")
            if sw is MIXED_VALUE:
                self.strokeWidthSpin.setToolTip(self._t("多种线宽", "Mixed stroke widths"))
            elif sw is not None:
                self.strokeWidthSpin.setToolTip("")
                self.strokeWidthSpin.blockSignals(True)
                self.strokeWidthSpin.setValue(float(sw))
                self.strokeWidthSpin.blockSignals(False)
            fc = summary.get("fillColor")
            has_fill = fc is not None
            self.fillRow.setVisible(has_fill)
            self.opacitySliderRow.setVisible(has_fill)
            if has_fill:
                self.fillSwatch.setColorState(fc if fc is not MIXED_VALUE else (0.5, 0.5, 0.5, 0.5), mixed=(fc is MIXED_VALUE), dark=self.is_dark)
                alphas = {int(round(p.data.style.fillColor[3] * 100)) for p in prims if p.data.type_name not in ("line", "bezier", "arc")}
                if len(alphas) == 1:
                    pct = next(iter(alphas))
                    self.alphaSpin.setToolTip("")
                    self.opacitySlider.setToolTip("")
                    self.alphaSpin.blockSignals(True); self.alphaSpin.setValue(float(pct)); self.alphaSpin.blockSignals(False)
                    self.opacitySlider.blockSignals(True); self.opacitySlider.setValue(pct); self.opacitySlider.blockSignals(False)
                else:
                    self.alphaSpin.setToolTip(self._t("多种不透明度", "Mixed opacity"))
                    self.opacitySlider.setToolTip(self._t("多种不透明度", "Mixed opacity"))
        else:
            ent = cv.document.entities.get(sel_ids[0])
            if ent is not None:
                d = ent.data
                self.identityTitle.setText(d.name)
                self.identityBadge.setText(_entity_badge_label(ent, self.language))
                self.nameRow.show()
                if not self.nameEdit.hasFocus():
                    self.nameEdit.blockSignals(True)
                    self.nameEdit.setText(d.name)
                    self.nameEdit.blockSignals(False)
                lyr = cv.layer_manager.getLayer(ent.layer_id)
                self.nameEdit.setEnabled(not d.locked and (lyr is None or not lyr.locked))
                self.styleGroup.show()
                is_line = d.type_name in ("line", "bezier", "arc")
                self.strokeSwatch.setColorState(d.style.lineColor if is_line else d.style.borderColor, mixed=False, dark=self.is_dark)
                self.strokeWidthSpin.blockSignals(True)
                self.strokeWidthSpin.setValue(d.style.lineWidth if is_line else d.style.borderWidth)
                self.strokeWidthSpin.blockSignals(False)
                has_fill = d.type_name in ("rectangle", "circle", "polygon")
                self.fillRow.setVisible(has_fill)
                self.opacitySliderRow.setVisible(has_fill)
                if has_fill:
                    self.fillSwatch.setColorState(d.style.fillColor, mixed=False, dark=self.is_dark)
                    pct = int(round(d.style.fillColor[3] * 100))
                    self.alphaSpin.blockSignals(True); self.alphaSpin.setValue(float(pct)); self.alphaSpin.blockSignals(False)
                    self.opacitySlider.blockSignals(True); self.opacitySlider.setValue(pct); self.opacitySlider.blockSignals(False)
                if isinstance(d, RectangleData):
                    self.geomGroup.show()
                    for sp, v in ((self.spinX, d.pos[0]), (self.spinY, d.pos[1]), (self.spinW, d.size[0]), (self.spinH, d.size[1])):
                        dv = convert_length(v, cv.document.unit, self.display_unit)
                        sp.blockSignals(True)
                        sp.setSuffix(f" {self.display_unit}")
                        sp.setValue(dv)
                        sp.blockSignals(False)
                    self.connLabel.hide()
                    self.pathDirRow.hide()
                elif ent.kind == "path":
                    self.geomGroup.hide()
                    pdir = get_path_direction(cv.document, ent.id) or PATH_DIRECTION_FORWARD
                    dir_lbl = self._path_direction_labels.get(pdir, pdir)
                    arrow_sym = {"forward": "→", "reverse": "←", "bidirectional": "↔"}.get(pdir, "→")
                    rel = cv.document.relations.get(f"rel:{ent.id}")
                    if rel is not None:
                        src = cv.document.entities.get(rel.source_id)
                        dst = cv.document.entities.get(rel.target_id or "")
                        lm = float(rel.metadata.get("lengthM", 0.0))
                        self.connLabel.setText(
                            self._t(
                                f"起点 {src.data.name if src else rel.source_id} {arrow_sym} 终点 {dst.data.name if dst else rel.target_id}\n方向 {dir_lbl} · 长度 {format_length(lm, 'm', self.display_unit)}",
                                f"Start {src.data.name if src else rel.source_id} {arrow_sym} End {dst.data.name if dst else rel.target_id}\nDirection {dir_lbl} · Length {format_length(lm, 'm', self.display_unit)}",
                            )
                        )
                        self.connLabel.show()
                    else:
                        self.connLabel.hide()
                    didx = self.pathDirCombo.findData(pdir)
                    if didx >= 0:
                        self.pathDirCombo.blockSignals(True)
                        self.pathDirCombo.setCurrentIndex(didx)
                        self.pathDirCombo.blockSignals(False)
                    self.pathDirCombo.setEnabled(not d.locked and (lyr is None or not lyr.locked))
                    self.pathDirRow.show()
                else:
                    self.geomGroup.hide()
                    self.connLabel.hide()
                    self.pathDirRow.hide()

        # Layer rows
        has_demo_bm = cv is not None and "bm_walls" in cv.document.entities
        self.loadBasemapBtn.setEnabled(not has_demo_bm)
        self.loadBasemapBtn.setVisible(not has_demo_bm)
        lock_color = "#9aa6b5" if self.is_dark else "#627185"
        for lid, (row, cntLbl, eyeBtn, lockBtn) in self.layerRows.items():
            if lid in ("stations", "paths"):
                row.setVisible(self.flag_agv)
            lyr = cv.layer_manager.getLayer(lid) if cv else None
            if lyr is not None:
                if lid == "basemap":
                    cntLbl.setText(self._t("底", "BM") if len(lyr) > 0 else "0")
                else:
                    cntLbl.setText(str(len(lyr)))
                eyeBtn.setIcon(FluentIcon.VIEW if lyr.visible else FluentIcon.HIDE)
                lockBtn.setIcon(_make_lock_icon(lyr.locked, lock_color))

        # Object list (includes hidden/locked entities for locate!)
        self.objectList.blockSignals(True)
        self.objectList.clear()
        if cv is not None:
            for ent in cv.document.ordered_entities(include_hidden=True):
                if ent.layer_id == "basemap":
                    continue
                lyr = cv.layer_manager.getLayer(ent.layer_id)
                flags = []
                if lyr is None or not lyr.visible or not ent.data.visible:
                    flags.append(self._t("隐藏", "hidden"))
                if (lyr is not None and lyr.locked) or ent.data.locked:
                    flags.append(self._t("锁定", "locked"))
                suffix = f" ({'/'.join(flags)})" if flags else ""
                kind_lbl = _entity_badge_label(ent, self.language)
                dir_suffix = ""
                if ent.kind == "path":
                    pdir = get_path_direction(cv.document, ent.id) or PATH_DIRECTION_FORWARD
                    dir_suffix = f" · {self._path_direction_labels.get(pdir, pdir)}"
                it = QListWidgetItem(f"[{kind_lbl}] {ent.data.name}{dir_suffix}{suffix}")
                it.setData(Qt.UserRole, ent.id)
                self.objectList.addItem(it)
                if ent.id in sel_ids:
                    it.setSelected(True)
        self.objectList.blockSignals(False)

        self._position_overlays()

    def _on_theme_changed(self):
        self.is_dark = isDarkTheme()
        self._apply_theme()
        self.refresh_ui()
        self.overlay.update()

    def _apply_theme(self):
        pal = _theme_palette(self.is_dark)
        self.setStyleSheet(
            f"DrawingViewWorkbench {{ background: {pal['bg']}; color: {pal['ink']}; }}"
            f"QFrame {{ background: {pal['panel']}; color: {pal['ink']}; }}"
            f"QListWidget {{ background: {pal['input_bg']}; color: {pal['ink']}; border: 1px solid {pal['border']}; border-radius: 6px; }}"
            f"QPlainTextEdit {{ background: {pal['input_bg']}; color: {pal['ink']}; border: 1px solid {pal['border']}; border-radius: 6px; font-family: Consolas, monospace; font-size: 11px; }}"
        )
        self.header.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-bottom: 1px solid {pal['border']}; }}")
        self._headerInner.setStyleSheet(f"QWidget {{ background: {pal['panel']}; color: {pal['ink']}; }}")
        self.headerScroll.setStyleSheet(
            f"QScrollArea {{ background: {pal['panel']}; border: 0; }}"
            f"QScrollBar:horizontal {{ background: transparent; height: 6px; margin: 0 2px; border: none; }}"
            f"QScrollBar::handle:horizontal {{ background: {pal['muted']}; border-radius: 3px; min-width: 24px; }}"
            f"QScrollBar::handle:horizontal:hover {{ background: {pal['sub']}; }}"
            f"QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; background: transparent; border: none; }}"
            f"QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}"
        )
        self.toolRail.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-right: 1px solid {pal['border']}; }}")
        self._toolRailInner.setStyleSheet(f"QWidget {{ background: {pal['panel']}; color: {pal['ink']}; }}")
        self.toolRailScroll.setStyleSheet(
            f"QScrollArea {{ background: {pal['panel']}; border: 0; }}"
            f"QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px 0; border: none; }}"
            f"QScrollBar::handle:vertical {{ background: {pal['muted']}; border-radius: 3px; min-height: 24px; }}"
            f"QScrollBar::handle:vertical:hover {{ background: {pal['sub']}; }}"
            f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; background: transparent; border: none; }}"
            f"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}"
        )
        self.toolRailMoreBtn.setStyleSheet(
            f"PushButton {{ background: {pal['panel']}; color: {pal['sub']}; border: 0; "
            f"border-top: 1px solid {pal['border']}; font-size: 11px; padding: 0px; border-radius: 0px; }}"
            f"PushButton:hover {{ background: {pal['hover']}; color: {pal['ink']}; }}"
        )
        self.sidePanel.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-left: 1px solid {pal['border']}; }}")
        self._sidePanelInner.setStyleSheet(f"QWidget {{ background: {pal['panel']}; color: {pal['ink']}; }}")
        self.sidePanelScroll.setStyleSheet(
            f"QScrollArea {{ background: {pal['panel']}; border: 0; }}"
            f"QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px 0; border: none; }}"
            f"QScrollBar::handle:vertical {{ background: {pal['muted']}; border-radius: 3px; min-height: 24px; }}"
            f"QScrollBar::handle:vertical:hover {{ background: {pal['sub']}; }}"
            f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; background: transparent; border: none; }}"
            f"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}"
        )
        self.objectList.setStyleSheet(
            f"QListWidget {{ background: {pal['input_bg']}; color: {pal['ink']}; border: 1px solid {pal['border']}; border-radius: 6px; }}"
            f"QListWidget::item:selected {{ background: {pal['accent_soft']}; color: {pal['ink']}; }}"
            f"QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px 0; border: none; }}"
            f"QScrollBar::handle:vertical {{ background: {pal['muted']}; border-radius: 3px; min-height: 24px; }}"
            f"QScrollBar::handle:vertical:hover {{ background: {pal['sub']}; }}"
            f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; background: transparent; border: none; }}"
            f"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}"
        )
        self.propsSection.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-bottom: 1px solid {pal['border']}; }}")
        self.layersSection.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-bottom: 1px solid {pal['border']}; }}")
        self.objectTreeSection.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border: 0; }}")
        self.zoneOptionBar.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-bottom: 1px solid {pal['border']}; }}")
        self.engInputBar.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-bottom: 1px solid {pal['border']}; }}")
        self.logPanel.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-top: 1px solid {pal['border']}; }}")
        self.footer.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-top: 1px solid {pal['border']}; }}")
        self.zoomBar.setStyleSheet(f"QFrame {{ background: {pal['float_bg']}; border: 1px solid {pal['border']}; border-radius: 8px; }}")
        self.noticeLabel.setStyleSheet(f"QLabel {{ background: {pal['notice_bg']}; color: #ffffff; border-radius: 7px; padding: 4px 14px; font-size: 12px; }}")
        self.drawingWidget.set_theme(self.is_dark)
        # Update basemap architectural layer fill/stroke for Light/Dark without touching user objects!
        cv = self.drawingWidget.canvas
        if cv is not None and cv.batch_renderer is not None and "bm_walls" in cv.document.entities:
            bm_updates = {}
            bm_walls = cv.document.entities["bm_walls"].data
            bm_walls.style.borderColor = rgba_from_hex(pal["wall"])
            bm_walls.style.fillColor = rgba_from_hex(pal["floor_fill"], 0.88 if self.is_dark else 0.72)
            bm_updates["bm_walls"] = bm_walls
            for j in range(3):
                for k in range(2):
                    rk = f"bm_rack_{j}_{k}"
                    if rk in cv.document.entities:
                        rd = cv.document.entities[rk].data
                        rd.style.borderColor = rgba_from_hex(pal["rack_line"])
                        rd.style.fillColor = rgba_from_hex(pal["rack_fill"], 0.85)
                        bm_updates[rk] = rd
            for idx in (0, 1):
                ak = f"bm_aisle_h{idx}"
                if ak in cv.document.entities:
                    ad = cv.document.entities[ak].data
                    ad.style.lineColor = rgba_from_hex(pal["aisle"])
                    bm_updates[ak] = ad
            cv.batch_renderer.batch_update_drag_preview(bm_updates)
            if cv.canvas:
                cv.canvas.update()
        for btn in self.toolButtons.values():
            btn.setDark(self.is_dark)
        self.helpBtn.setDark(self.is_dark)
        self.color_popover.applyTheme(self.is_dark)

    def keyPressEvent(self, event):
        focus = QApplication.focusWidget()
        if isinstance(focus, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)):
            super().keyPressEvent(event)
            return
        if event.modifiers() & Qt.ControlModifier:
            if event.key() == Qt.Key_Z:
                self.redo() if (event.modifiers() & Qt.ShiftModifier) else self.undo()
                event.accept()
                return
            if event.key() == Qt.Key_Y:
                self.redo()
                event.accept()
                return
        if event.modifiers() == Qt.NoModifier:
            key_text = (event.text() or "").upper()
            for tid, _lbl, shortcut, _mode, _icon in self._tool_specs:
                if shortcut and key_text == shortcut:
                    if tid in ("station", "path") and not self.flag_agv:
                        return
                    self.set_tool(tid)
                    event.accept()
                    return
            if event.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.current_tool() == "select":
                if self.drawingWidget.getSelectedPrimitives():
                    self.delete_selected()
                    event.accept()
                    return
        super().keyPressEvent(event)

    def shutdown(self):
        """Idempotent cleanup of theme listener, timers, and real Vispy canvas."""
        if self._is_shutdown:
            return
        self._is_shutdown = True
        try:
            qconfig.themeChangedFinished.disconnect(self._on_theme_changed)
        except Exception:
            pass
        try:
            self._notice_timer.stop()
            self._fit_timer.stop()
        except Exception:
            pass
        try:
            self.drawingWidget.shutdown()
        except Exception:
            pass
