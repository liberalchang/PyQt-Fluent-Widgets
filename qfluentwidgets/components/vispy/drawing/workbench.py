# coding:utf-8
"""Native Fluent + Vispy DrawingView Workbench (modeled on prototype-v1).

Implements the full interactive "一号仓库布局" demo workbench using:
- ``InteractiveDrawingWidget`` / ``DrawingDocument`` / ``UndoRedoManager``
- Native Fluent widgets for header bar, left tool rail, right contextual
  properties + layer panel, bottom status bar, floating zoom & bubble controls,
  and an inline checkerboard color popover with alpha preservation (D05).
- Valid standalone SVG export reflecting visible layers and current geometry.
- Light & Dark Fluent theme adaptation with zero lingering white backgrounds.
- Idempotent ``shutdown()`` disconnecting theme listeners & releasing GL resources.
"""
from __future__ import annotations

import copy
import html
import math
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSlider,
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
    CircleData,
    LineData,
    PointData,
    PolygonData,
    RectangleData,
    StyleData,
)
from .document import ChangeSet, DrawingDocument, EditOperation, EntityRecord, RelationRecord
from .drawing_widget import InteractiveDrawingWidget, VISPY_AVAILABLE

# Demo layout coordinate mapping matching prototype-v1 (40 px == 1 m, origin (60, 670))
_ORIGIN_X = 60.0
_ORIGIN_Y = 670.0
_PX_PER_METER = 40.0

_SWATCH_HEXES = [
    "#19283B", "#64748B", "#2372EA", "#6C56D9", "#D7476B", "#E57B19", "#0A9479",
    "#AAB8C9", "#C5DBFC", "#468CFF", "#A085ED", "#F68498", "#F8B242", "#3AB994",
]

_LAYER_SPECS = [
    ("stations", "站点", 3, "#008b86", False),
    ("paths", "路径", 2, "#009d93", False),
    ("zones", "功能区域", 1, "#246ce5", False),
    ("basemap", "仓库底图", 0, "#74869a", True),
]

_TOOL_SPECS = [
    ("select", "选择", "V", DrawIcon.MOVE),
    ("pan", "平移", "H", DrawIcon.CURSOR),
    ("---", "", "", None),
    ("point", "点", "P", DrawIcon.POINT),
    ("line", "折线", "L", DrawIcon.LINE),
    ("rect", "矩形", "R", DrawIcon.RECTANGLE),
    ("ellipse", "椭圆", "O", DrawIcon.ELLIPSE),
    ("poly", "多边形", "G", DrawIcon.POLYGON),
    ("---", "", "", None),
    ("station", "站点", "S", FluentIcon.PIN),
    ("path", "路径", "A", FluentIcon.SHARE),
]

_TOOL_HINTS = {
    "select": "拖动移动 · 框选左→右包含/右→左相交 · Ctrl 多选 · Esc 取消选择",
    "pan": "拖动平移画布，滚轮缩放",
    "point": "单击放置点",
    "line": "单击添加顶点，Enter 或双击完成，Backspace 撤回",
    "rect": "拖动绘制矩形，Esc 取消",
    "ellipse": "拖动绘制椭圆，Esc 取消",
    "poly": "单击添加顶点，Enter 或双击闭合",
    "station": "单击放置站点",
    "path": "单击起点站，再选择终点站",
}


def _theme_palette(dark: bool) -> Dict[str, str]:
    if dark:
        return {
            "bg": "#1e2024",
            "panel": "#25272c",
            "canvas_bg": "#1a1d22",
            "border": "#363a42",
            "ink": "#e6edf5",
            "sub": "#9aa6b5",
            "muted": "#6e7a8a",
            "accent": "#3b82f6",
            "accent_soft": "#1e3252",
            "hover": "#30343d",
            "badge_bg": "#2f343d",
            "input_bg": "#1e2024",
            "float_bg": "#2a2d34",
            "notice_bg": "#0f172a",
            "grid_dot": "#334155",
            "wall": "#64748b",
            "rack_fill": "#28313e",
            "rack_line": "#475569",
            "aisle": "#334155",
            "floor_fill": "#20242c",
        }
    return {
        "bg": "#ffffff",
        "panel": "#ffffff",
        "canvas_bg": "#f8fafc",
        "border": "#dfe5eb",
        "ink": "#1d2c3d",
        "sub": "#627185",
        "muted": "#8290a2",
        "accent": "#1664d8",
        "accent_soft": "#e9f2ff",
        "hover": "#eff3f8",
        "badge_bg": "#f1f4f8",
        "input_bg": "#ffffff",
        "float_bg": "#ffffff",
        "notice_bg": "#233448",
        "grid_dot": "#cbd6e3",
        "wall": "#8392a6",
        "rack_fill": "#ecf1f7",
        "rack_line": "#9eadbf",
        "aisle": "#bcc9d6",
        "floor_fill": "#ffffff",
    }


def _to_world(px: float, py: float) -> Tuple[float, float]:
    """Convert prototype layout coordinates (px, Y down) to metric world (m, Y up)."""
    return ((px - _ORIGIN_X) / _PX_PER_METER, (_ORIGIN_Y - py) / _PX_PER_METER)


def _format_length(meters: float, unit: str = "m") -> str:
    if unit == "mm":
        return f"{meters * 1000.0:.0f} mm"
    return f"{meters:.2f} m"


class _ColorSwatchButton(QWidget):
    """Compact clickable color swatch with checkerboard alpha preview and HEX label."""

    clicked = Signal()

    def __init__(self, rgba: Tuple[float, float, float, float] = (0.14, 0.45, 0.92, 1.0), mixed: bool = False, parent=None):
        super().__init__(parent)
        self._rgba = normalize_legacy_color(rgba)
        self._mixed = mixed
        self._dark = isDarkTheme()
        self.setFixedHeight(34)
        self.setCursor(Qt.PointingHandCursor)

    def setColorState(self, rgba: Tuple[float, float, float, float], mixed: bool = False, dark: bool = False):
        self._rgba = normalize_legacy_color(rgba)
        self._mixed = mixed
        self._dark = dark
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        pal = _theme_palette(self._dark)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(pal["border"]), 1.0))
        p.setBrush(QColor(pal["input_bg"]))
        p.drawRoundedRect(r, 6.0, 6.0)

        sw = QRectF(8, 8, 18, 18)
        if not self._mixed:
            clip = QPainterPath()
            clip.addRoundedRect(sw, 4.0, 4.0)
            p.save()
            p.setClipPath(clip)
            cell = 4
            for y in range(int(sw.top()), int(sw.bottom()) + 1, cell):
                for x in range(int(sw.left()), int(sw.right()) + 1, cell):
                    even = (((x - int(sw.left())) // cell) + ((y - int(sw.top())) // cell)) % 2 == 0
                    p.fillRect(x, y, cell, cell, QColor("#cbd5e1") if even else QColor("#ffffff"))
            p.fillRect(sw, rgba_to_qcolor(self._rgba))
            p.restore()
            p.setPen(QPen(QColor(0, 0, 0, 28), 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(sw, 4.0, 4.0)
        else:
            p.setPen(QPen(QColor(pal["muted"]), 1.0, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(sw, 4.0, 4.0)

        label = "多种值" if self._mixed else rgba_to_hex(self._rgba)
        p.setPen(QColor(pal["ink"]))
        p.drawText(QRectF(34, 0, self.width() - 56, self.height()), Qt.AlignVCenter | Qt.AlignLeft, label)
        p.setPen(QColor(pal["sub"]))
        p.drawText(QRectF(self.width() - 22, 0, 18, self.height()), Qt.AlignCenter, "▾")


class _CheckerboardPreview(QWidget):
    """Checkerboard alpha preview box inside the color popover."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rgba = (0.14, 0.45, 0.92, 0.2)
        self.setFixedHeight(58)

    def setRgba(self, rgba: Tuple[float, float, float, float]):
        self._rgba = normalize_legacy_color(rgba)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(r, 6.0, 6.0)
        p.setClipPath(clip)
        cell = 8
        for y in range(0, self.height() + cell, cell):
            for x in range(0, self.width() + cell, cell):
                even = ((x // cell) + (y // cell)) % 2 == 0
                p.fillRect(x, y, cell, cell, QColor("#e2e8f0") if even else QColor("#ffffff"))
        p.fillRect(r, rgba_to_qcolor(self._rgba))
        p.setPen(QPen(QColor(0, 0, 0, 30), 1.0))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 6.0, 6.0)


class ColorPopover(QFrame):
    """Inline color & alpha popover matching prototype-v1 color.png (fixes D05)."""

    previewChanged = Signal(tuple)   # float RGBA while dragging
    committed = Signal(tuple)        # float RGBA on OK (only when actually changed)
    cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(272)
        self._orig_rgba = (0.14, 0.45, 0.92, 1.0)
        self._current_rgba = self._orig_rgba
        self._enable_alpha = True
        self._dirty = False
        self._is_open = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        hdr = QHBoxLayout()
        self.titleLabel = StrongBodyLabel("填充颜色", self)
        self.closeBtn = ToolButton(FluentIcon.CLOSE, self)
        self.closeBtn.setFixedSize(26, 26)
        hdr.addWidget(self.titleLabel)
        hdr.addStretch(1)
        hdr.addWidget(self.closeBtn)
        lay.addLayout(hdr)

        self.previewBox = _CheckerboardPreview(self)
        lay.addWidget(self.previewBox)

        hex_row = QHBoxLayout()
        hex_row.addWidget(CaptionLabel("HEX", self))
        self.hexEdit = QLineEdit(self)
        self.hexEdit.setMaxLength(7)
        hex_row.addWidget(self.hexEdit, 1)
        lay.addLayout(hex_row)

        sw_grid = QVBoxLayout()
        sw_grid.setSpacing(6)
        for row_idx in range(2):
            r_lay = QHBoxLayout()
            r_lay.setSpacing(6)
            for col_idx in range(7):
                hx = _SWATCH_HEXES[row_idx * 7 + col_idx]
                btn = PushButton("", self)
                btn.setFixedSize(28, 24)
                btn.setStyleSheet(f"PushButton {{ background: {hx}; border: 1px solid rgba(0,0,0,0.12); border-radius: 4px; }}")
                btn.clicked.connect(lambda _=False, h=hx: self._pick_swatch(h))
                r_lay.addWidget(btn)
            sw_grid.addLayout(r_lay)
        lay.addLayout(sw_grid)

        self.alphaRow = QWidget(self)
        a_lay = QHBoxLayout(self.alphaRow)
        a_lay.setContentsMargins(0, 0, 0, 0)
        a_lay.setSpacing(8)
        a_lay.addWidget(CaptionLabel("不透明度", self.alphaRow))
        self.alphaSlider = QSlider(Qt.Horizontal, self.alphaRow)
        self.alphaSlider.setRange(0, 100)
        self.alphaLabel = CaptionLabel("100%", self.alphaRow)
        self.alphaLabel.setFixedWidth(36)
        a_lay.addWidget(self.alphaSlider, 1)
        a_lay.addWidget(self.alphaLabel)
        lay.addWidget(self.alphaRow)

        actions = QHBoxLayout()
        actions.addStretch(1)
        self.cancelBtn = PushButton("取消", self)
        self.okBtn = PrimaryPushButton("确定", self)
        actions.addWidget(self.cancelBtn)
        actions.addWidget(self.okBtn)
        lay.addLayout(actions)

        self.hexEdit.textEdited.connect(self._on_hex_edited)
        self.alphaSlider.valueChanged.connect(self._on_alpha_changed)
        self.cancelBtn.clicked.connect(self.cancel)
        self.closeBtn.clicked.connect(self.cancel)
        self.okBtn.clicked.connect(self.accept)
        self.hide()

    def openFor(self, title: str, rgba: Tuple[float, float, float, float], enable_alpha: bool, anchor: QWidget):
        self.titleLabel.setText(title)
        self._orig_rgba = normalize_legacy_color(rgba)
        self._current_rgba = self._orig_rgba
        self._enable_alpha = enable_alpha
        self._dirty = False
        self._is_open = True

        self.alphaRow.setVisible(enable_alpha)
        self.hexEdit.blockSignals(True)
        self.hexEdit.setText(rgba_to_hex(self._orig_rgba))
        self.hexEdit.blockSignals(False)
        self.alphaSlider.blockSignals(True)
        pct = int(round(self._orig_rgba[3] * 100))
        self.alphaSlider.setValue(pct)
        self.alphaSlider.blockSignals(False)
        self.alphaLabel.setText(f"{pct}%")
        self.previewBox.setRgba(self._orig_rgba)
        self.okBtn.setEnabled(True)

        self.applyTheme(isDarkTheme())
        self.adjustSize()
        if self.parentWidget() is not None:
            pw = self.parentWidget()
            pt = anchor.mapTo(pw, QPoint(0, 0))
            x = max(12, pt.x() - self.width() - 12)
            y = max(12, min(pw.height() - self.height() - 12, pt.y() - 20))
            self.move(x, y)
        self.show()
        self.raise_()

    def applyTheme(self, dark: bool):
        pal = _theme_palette(dark)
        self.setStyleSheet(
            f"ColorPopover {{ background: {pal['float_bg']}; border: 1px solid {pal['border']}; border-radius: 10px; }}"
            f"QLineEdit {{ background: {pal['input_bg']}; color: {pal['ink']}; border: 1px solid {pal['border']}; border-radius: 5px; padding: 4px 8px; }}"
        )

    def _pick_swatch(self, hex_str: str):
        self.hexEdit.setText(hex_str)
        self._on_hex_edited(hex_str)

    def _on_hex_edited(self, text: str):
        s = text.strip().upper()
        if len(s) == 7 and s.startswith("#"):
            try:
                rgb = rgba_from_hex(s, alpha=self._current_rgba[3])
            except ValueError:
                self.okBtn.setEnabled(False)
                return
            self.okBtn.setEnabled(True)
            self._current_rgba = rgb
            self._dirty = True
            self.previewBox.setRgba(self._current_rgba)
            self.previewChanged.emit(self._current_rgba)
        else:
            self.okBtn.setEnabled(False)

    def _on_alpha_changed(self, value: int):
        self.alphaLabel.setText(f"{value}%")
        r, g, b, _ = self._current_rgba
        self._current_rgba = (r, g, b, value / 100.0)
        self._dirty = True
        self.previewBox.setRgba(self._current_rgba)
        self.previewChanged.emit(self._current_rgba)

    def accept(self):
        self._is_open = False
        self.hide()
        # D05: Unchanged OK emits exact original float RGBA without quantization loss
        if not self._dirty:
            self.committed.emit(self._orig_rgba)
            return
        self.committed.emit(self._current_rgba)

    def cancel(self):
        if self._is_open or self.isVisible():
            self._is_open = False
            self.hide()
            self.cancelled.emit()

    @property
    def is_open(self) -> bool:
        return self._is_open or self.isVisible()


@dataclass
class _WorkbenchObject:
    id: str
    kind: str       # 'rect' | 'ellipse' | 'poly' | 'line' | 'point' | 'station' | 'path'
    name: str
    layer: str      # 'stations' | 'paths' | 'zones'
    x: float = 0.0  # meters
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    pts: List[Tuple[float, float]] = field(default_factory=list)
    start_id: Optional[str] = None
    end_id: Optional[str] = None
    color: Tuple[float, float, float, float] = (0.14, 0.45, 0.92, 1.0)
    fill: Tuple[float, float, float, float] = (0.27, 0.55, 1.0, 0.18)
    stroke_width: float = 2.0
    dashed: bool = False
    yaw_deg: float = 0.0
    extensions: Dict[str, Any] = field(default_factory=dict)


class _WarehouseCanvasWidget(QWidget):
    """Lightweight interactive 2D overlay canvas mirroring prototype-v1 crispness.

    Uses the real ``DrawingDocument`` & Undo/Redo model inside ``DrawingViewWorkbench``,
    while giving 100% deterministic high-DPI painting in both real windows and offscreen
    tests (no blurry GL text or missing font artifacts).
    """

    stateChanged = Signal()
    cursorMoved = Signal(float, float)
    toastRequested = Signal(str)

    def __init__(self, workbench: "DrawingViewWorkbench", parent=None):
        super().__init__(parent)
        self.wb = workbench
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(460, 420)

        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._base_scale = 1.0
        self._ox = 0.0
        self._oy = 0.0

        self._drag_kind: Optional[str] = None
        self._drag_start_world: Tuple[float, float] = (0.0, 0.0)
        self._drag_cur_world: Tuple[float, float] = (0.0, 0.0)
        self._drag_start_screen: Tuple[float, float] = (0.0, 0.0)
        self._drag_orig_pan: Tuple[float, float] = (0.0, 0.0)
        self._drag_snapshot: Optional[Dict[str, _WorkbenchObject]] = None
        self._drag_handle: Optional[str] = None
        self._drag_handle_target: Optional[str] = None
        self._space_held = False

        self.draft_pts: List[Tuple[float, float]] = []
        self.draft_path_start: Optional[str] = None
        self.draft_cursor: Tuple[float, float] = (0.0, 0.0)
        self.snap_target: Optional[_WorkbenchObject] = None
        self.snap_label: str = ""

    def _update_transform(self):
        W, H = max(1, self.width()), max(1, self.height())
        self._base_scale = min((W - 40) / 25.0, (H - 40) / 18.5) * self.zoom
        self._ox = (W - 22.0 * self._base_scale) * 0.5 + 12 + self.pan_x
        self._oy = (H + 15.0 * self._base_scale) * 0.5 + 12 + self.pan_y

    def world_to_screen(self, wx: float, wy: float) -> Tuple[float, float]:
        self._update_transform()
        return (self._ox + wx * self._base_scale, self._oy - wy * self._base_scale)

    def screen_to_world(self, sx: float, sy: float) -> Tuple[float, float]:
        self._update_transform()
        return ((sx - self._ox) / self._base_scale, (self._oy - sy) / self._base_scale)

    def fit_view(self):
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.update()
        self.stateChanged.emit()

    def zoom_by(self, factor: float, anchor_xy: Optional[Tuple[float, float]] = None):
        if anchor_xy is None:
            anchor_xy = (self.width() * 0.5, self.height() * 0.5)
        wx, wy = self.screen_to_world(*anchor_xy)
        self.zoom = max(0.35, min(4.0, self.zoom * factor))
        self._update_transform()
        sx, sy = self.world_to_screen(wx, wy)
        self.pan_x += anchor_xy[0] - sx
        self.pan_y += anchor_xy[1] - sy
        self.update()
        self.stateChanged.emit()

    def _snap_point(self, wx: float, wy: float) -> Tuple[float, float]:
        if not (self.wb.flag_snap and self.wb.flag_eng):
            return (wx, wy)
        step = 0.25
        return (round(wx / step) * step, round(wy / step) * step)

    def _find_station_near(self, wx: float, wy: float, radius_px: float = 22.0) -> Optional[_WorkbenchObject]:
        if not self.wb.is_layer_allowed("stations"):
            return None
        best = None
        best_d = radius_px
        sx, sy = self.world_to_screen(wx, wy)
        for obj in self.wb.objects.values():
            if obj.kind == "station":
                ox, oy = self.world_to_screen(obj.x, obj.y)
                d = math.hypot(sx - ox, sy - oy)
                if d <= best_d:
                    best_d = d
                    best = obj
        return best

    def _hit_handle(self, sx: float, sy: float) -> Optional[Tuple[str, str]]:
        if len(self.wb.selected_ids) != 1:
            return None
        obj = self.wb.objects.get(self.wb.selected_ids[0])
        if obj is None or obj.kind not in ("rect", "ellipse") or not self.wb.is_layer_editable(obj.layer):
            return None
        for hx, hy, key in self._rect_handles(obj):
            px, py = self.world_to_screen(hx, hy)
            if abs(sx - px) <= 6 and abs(sy - py) <= 6:
                return (obj.id, key)
        return None

    @staticmethod
    def _rect_handles(obj: _WorkbenchObject):
        x, y, w, h = obj.x, obj.y, obj.w, obj.h
        return [
            (x, y + h, "tl"), (x + w * 0.5, y + h, "t"), (x + w, y + h, "tr"),
            (x + w, y + h * 0.5, "r"),
            (x + w, y, "br"), (x + w * 0.5, y, "b"), (x, y, "bl"),
            (x, y + h * 0.5, "l"),
        ]

    def _pick_object(self, wx: float, wy: float) -> Optional[str]:
        tol_m = 6.0 / max(self._base_scale, 1e-6)
        for layer_id in ("stations", "paths", "zones"):
            if not self.wb.is_layer_editable(layer_id):
                continue
            objs = [o for o in self.wb.objects.values() if o.layer == layer_id]
            for obj in reversed(objs):
                if obj.kind in ("station", "point"):
                    r = (14.0 if obj.kind == "station" else 7.0) / max(self._base_scale, 1e-6)
                    if math.hypot(wx - obj.x, wy - obj.y) <= max(r, tol_m):
                        return obj.id
                elif obj.kind == "path":
                    a = self.wb.objects.get(obj.start_id or "")
                    b = self.wb.objects.get(obj.end_id or "")
                    if a and b and self._dist_to_seg(wx, wy, a.x, a.y, b.x, b.y) <= max(tol_m, 0.2):
                        return obj.id
                elif obj.kind == "line":
                    for i in range(len(obj.pts) - 1):
                        if self._dist_to_seg(wx, wy, obj.pts[i][0], obj.pts[i][1], obj.pts[i + 1][0], obj.pts[i + 1][1]) <= tol_m:
                            return obj.id
                elif obj.kind == "rect":
                    inside_fill = obj.fill[3] > 1e-4 and (obj.x <= wx <= obj.x + obj.w and obj.y <= wy <= obj.y + obj.h)
                    on_edge = any(
                        self._dist_to_seg(wx, wy, p1[0], p1[1], p2[0], p2[1]) <= tol_m
                        for p1, p2 in [
                            ((obj.x, obj.y), (obj.x + obj.w, obj.y)),
                            ((obj.x + obj.w, obj.y), (obj.x + obj.w, obj.y + obj.h)),
                            ((obj.x + obj.w, obj.y + obj.h), (obj.x, obj.y + obj.h)),
                            ((obj.x, obj.y + obj.h), (obj.x, obj.y)),
                        ]
                    )
                    if inside_fill or on_edge:
                        return obj.id
                elif obj.kind == "ellipse":
                    rx, ry = obj.w * 0.5, obj.h * 0.5
                    cx, cy = obj.x + rx, obj.y + ry
                    if rx > 1e-6 and ry > 1e-6:
                        nd = ((wx - cx) / rx) ** 2 + ((wy - cy) / ry) ** 2
                        if obj.fill[3] > 1e-4 and nd <= 1.0:
                            return obj.id
                        if abs(math.sqrt(nd) - 1.0) * min(rx, ry) <= tol_m:
                            return obj.id
                elif obj.kind == "poly" and len(obj.pts) >= 3:
                    if obj.fill[3] > 1e-4 and self._pip(wx, wy, obj.pts):
                        return obj.id
                    for i in range(len(obj.pts)):
                        p1, p2 = obj.pts[i], obj.pts[(i + 1) % len(obj.pts)]
                        if self._dist_to_seg(wx, wy, p1[0], p1[1], p2[0], p2[1]) <= tol_m:
                            return obj.id
        return None

    @staticmethod
    def _dist_to_seg(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 <= 1e-12:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
        return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

    @staticmethod
    def _pip(px, py, pts):
        inside = False
        x1, y1 = pts[0]
        for i in range(1, len(pts) + 1):
            x2, y2 = pts[i % len(pts)]
            if (y1 > py) != (y2 > py):
                xi = (py - y1) * (x2 - x1) / (y2 - y1) + x1
                if px <= xi:
                    inside = not inside
            x1, y1 = x2, y2
        return inside

    def cancel_active(self) -> bool:
        if self._drag_kind is not None:
            if self._drag_snapshot is not None:
                self.wb.objects = copy.deepcopy(self._drag_snapshot)
            self._drag_kind = None
            self._drag_snapshot = None
            self._drag_handle = None
            self._drag_handle_target = None
            self.update()
            self.stateChanged.emit()
            return True
        if self.draft_pts or self.draft_path_start:
            self.draft_pts.clear()
            self.draft_path_start = None
            self.snap_target = None
            self.snap_label = ""
            self.update()
            self.stateChanged.emit()
            return True
        return False

    def finish_draft(self) -> bool:
        t = self.wb.tool
        if t in ("line", "poly") and self.draft_pts:
            min_n = 3 if t == "poly" else 2
            if len(self.draft_pts) < min_n:
                self.toastRequested.emit("请继续添加顶点")
                return False
            self.wb.push_undo_snapshot("绘制折线" if t == "line" else "绘制多边形")
            oid = f"obj_{uuid.uuid4().hex[:6]}"
            self.wb.objects[oid] = _WorkbenchObject(
                id=oid,
                kind=t,
                name="折线" if t == "line" else "多边形",
                layer="zones",
                pts=list(self.draft_pts),
                color=rgba_float(0.14, 0.45, 0.92, 1.0),
                fill=rgba_float(0.27, 0.55, 1.0, 0.16 if t == "poly" else 0.0),
                stroke_width=2.0,
            )
            self.draft_pts.clear()
            self.wb.selected_ids = [oid]
            self.wb.set_tool("select")
            self.update()
            self.stateChanged.emit()
            return True
        return False

    # -------------------- events --------------------

    def mousePressEvent(self, event):
        if self.wb.color_popover.isVisible():
            self.wb.color_popover.cancel()
        sx, sy = float(event.position().x()), float(event.position().y())
        wx, wy = self.screen_to_world(sx, sy)
        self._drag_start_screen = (sx, sy)
        self._drag_start_world = (wx, wy)
        self._drag_cur_world = (wx, wy)
        mods = event.modifiers()

        if event.button() == Qt.MiddleButton or self._space_held or (event.button() == Qt.LeftButton and self.wb.tool == "pan"):
            self._drag_kind = "pan"
            self._drag_orig_pan = (self.pan_x, self.pan_y)
            return

        if event.button() != Qt.LeftButton:
            return

        t = self.wb.tool
        if t == "select":
            hh = self._hit_handle(sx, sy)
            if hh is not None:
                self._drag_kind = "resize"
                self._drag_handle_target, self._drag_handle = hh
                self._drag_snapshot = copy.deepcopy(self.wb.objects)
                return
            hit = self._pick_object(wx, wy)
            if hit is not None:
                if mods & Qt.ControlModifier:
                    self.wb.selected_ids = [i for i in self.wb.selected_ids if i != hit] if hit in self.wb.selected_ids else self.wb.selected_ids + [hit]
                    self.wb.sync_document_selection()
                    self.update()
                    self.stateChanged.emit()
                    return
                if mods & Qt.ShiftModifier:
                    if hit not in self.wb.selected_ids:
                        self.wb.selected_ids.append(hit)
                    self.wb.sync_document_selection()
                    self.update()
                    self.stateChanged.emit()
                    return
                if hit not in self.wb.selected_ids:
                    self.wb.selected_ids = [hit]
                self._drag_kind = "move"
                self._drag_snapshot = copy.deepcopy(self.wb.objects)
                self.update()
                self.stateChanged.emit()
            else:
                self._drag_kind = "box"
                self._drag_snapshot = None
                self.update()
            return

        # Creation tools check target layer lock/visibility
        target_layer = "stations" if t == "station" else ("paths" if t == "path" else "zones")
        if not self.wb.is_layer_editable(target_layer):
            self.toastRequested.emit("请先显示并解锁目标图层")
            return

        if t == "path":
            st = self._find_station_near(wx, wy)
            if st is None:
                self.toastRequested.emit("请选择站点")
                return
            if self.draft_path_start is None:
                self.draft_path_start = st.id
                self.draft_cursor = (st.x, st.y)
                self.update()
                self.stateChanged.emit()
            else:
                if st.id == self.draft_path_start:
                    return
                exists = any(
                    o.kind == "path" and o.start_id == self.draft_path_start and o.end_id == st.id
                    for o in self.wb.objects.values()
                )
                if exists:
                    self.toastRequested.emit("该路径已存在")
                    return
                self.wb.add_path(self.draft_path_start, st.id)
                self.draft_path_start = None
                self.snap_target = None
                self.snap_label = ""
                self.wb.set_tool("select")
            return

        wx, wy = self._snap_point(wx, wy)
        if t == "point":
            self.wb.push_undo_snapshot("添加点")
            oid = f"obj_{uuid.uuid4().hex[:6]}"
            self.wb.objects[oid] = _WorkbenchObject(id=oid, kind="point", name="点", layer="zones", x=wx, y=wy, color=rgba_float(0.14, 0.45, 0.92, 1.0))
            self.wb.selected_ids = [oid]
            self.wb.set_tool("select")
            return
        if t == "station":
            self.wb.add_station(wx, wy)
            self.wb.set_tool("select")
            return
        if t in ("line", "poly"):
            if self.wb.flag_ortho and self.draft_pts:
                lx, ly = self.draft_pts[-1]
                if abs(wx - lx) >= abs(wy - ly):
                    wy = ly
                else:
                    wx = lx
            if t == "poly" and len(self.draft_pts) >= 3:
                fx, fy = self.world_to_screen(*self.draft_pts[0])
                if math.hypot(sx - fx, sy - fy) <= 8.0:
                    self.finish_draft()
                    return
            if not self.draft_pts or math.hypot(wx - self.draft_pts[-1][0], wy - self.draft_pts[-1][1]) > 1e-4:
                self.draft_pts.append((wx, wy))
            self.update()
            self.stateChanged.emit()
            return
        if t in ("rect", "ellipse"):
            self._drag_kind = "draw"
            self._drag_start_world = (wx, wy)
            self._drag_cur_world = (wx, wy)
            self.update()

    def mouseMoveEvent(self, event):
        sx, sy = float(event.position().x()), float(event.position().y())
        wx, wy = self.screen_to_world(sx, sy)
        self.cursorMoved.emit(wx, wy)
        self.draft_cursor = (wx, wy)

        if self._drag_kind == "pan":
            self.pan_x = self._drag_orig_pan[0] + (sx - self._drag_start_screen[0])
            self.pan_y = self._drag_orig_pan[1] + (sy - self._drag_start_screen[1])
            self.update()
            return
        if self._drag_kind == "move" and self._drag_snapshot is not None:
            dx = wx - self._drag_start_world[0]
            dy = wy - self._drag_start_world[1]
            if self.wb.flag_snap and self.wb.flag_eng:
                dx = round(dx / 0.25) * 0.25
                dy = round(dy / 0.25) * 0.25
            for sid in self.wb.selected_ids:
                src = self._drag_snapshot.get(sid)
                cur = self.wb.objects.get(sid)
                if src is None or cur is None:
                    continue
                if cur.pts:
                    cur.pts = [(p[0] + dx, p[1] + dy) for p in src.pts]
                elif cur.kind != "path":
                    cur.x = src.x + dx
                    cur.y = src.y + dy
            self.update()
            self.stateChanged.emit()
            return
        if self._drag_kind == "resize" and self._drag_snapshot is not None and self._drag_handle_target:
            src = self._drag_snapshot[self._drag_handle_target]
            cur = self.wb.objects[self._drag_handle_target]
            rx, ry = self._snap_point(wx, wy)
            x0, y0, x1, y1 = src.x, src.y, src.x + src.w, src.y + src.h
            h = self._drag_handle or ""
            if "l" in h:
                x0 = min(rx, x1 - 0.2)
            if "r" in h:
                x1 = max(rx, x0 + 0.2)
            if "b" in h:
                y0 = min(ry, y1 - 0.2)
            if "t" in h:
                y1 = max(ry, y0 + 0.2)
            cur.x, cur.y, cur.w, cur.h = x0, y0, x1 - x0, y1 - y0
            self.update()
            self.stateChanged.emit()
            return
        if self._drag_kind in ("box", "draw"):
            self._drag_cur_world = self._snap_point(wx, wy) if self._drag_kind == "draw" else (wx, wy)
            self.update()
            return

        if self.wb.tool == "path" and self.draft_path_start:
            st = self._find_station_near(wx, wy)
            if st is not None and st.id != self.draft_path_start:
                self.snap_target = st
                self.snap_label = f"吸附 · {st.name}"
                self.draft_cursor = (st.x, st.y)
            else:
                self.snap_target = None
                self.snap_label = ""
            self.update()
            self.stateChanged.emit()
        elif self.draft_pts:
            p = self._snap_point(wx, wy)
            if self.wb.flag_ortho:
                lx, ly = self.draft_pts[-1]
                p = (p[0], ly) if abs(p[0] - lx) >= abs(p[1] - ly) else (lx, p[1])
            self.draft_cursor = p
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton and self._drag_kind != "pan":
            return
        sx, sy = float(event.position().x()), float(event.position().y())
        wx, wy = self.screen_to_world(sx, sy)
        kind = self._drag_kind
        self._drag_kind = None

        if kind == "move" and self._drag_snapshot is not None:
            if math.hypot(sx - self._drag_start_screen[0], sy - self._drag_start_screen[1]) >= 3.0:
                self.wb._push_snapshot_dict("移动对象", self._drag_snapshot)
            else:
                self.wb.objects = self._drag_snapshot
                hit = self._pick_object(wx, wy)
                if hit is not None:
                    self.wb.selected_ids = [hit]
            self._drag_snapshot = None
            self.wb.sync_document_selection()
            self.update()
            self.stateChanged.emit()
            return
        if kind == "resize" and self._drag_snapshot is not None:
            self.wb._push_snapshot_dict("调整尺寸", self._drag_snapshot)
            self._drag_snapshot = None
            self._drag_handle = None
            self._drag_handle_target = None
            self.update()
            self.stateChanged.emit()
            return
        if kind == "box":
            if math.hypot(sx - self._drag_start_screen[0], sy - self._drag_start_screen[1]) < 4.0:
                if not (event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
                    self.wb.selected_ids = []
            else:
                x1, y1 = self._drag_start_world
                x2, y2 = wx, wy
                contain = x2 >= x1
                bx0, bx1 = min(x1, x2), max(x1, x2)
                by0, by1 = min(y1, y2), max(y1, y2)
                matched = []
                for o in self.wb.objects.values():
                    if not self.wb.is_layer_editable(o.layer):
                        continue
                    ob = self._obj_bbox(o)
                    if ob is None:
                        continue
                    hit = (ob[0] >= bx0 and ob[2] <= bx1 and ob[1] >= by0 and ob[3] <= by1) if contain else (
                        not (ob[2] < bx0 or ob[0] > bx1 or ob[3] < by0 or ob[1] > by1)
                    )
                    if hit:
                        matched.append(o.id)
                if event.modifiers() & Qt.ControlModifier:
                    self.wb.selected_ids = [i for i in self.wb.selected_ids if i not in matched] + [i for i in matched if i not in self.wb.selected_ids]
                elif event.modifiers() & Qt.ShiftModifier:
                    self.wb.selected_ids = list(dict.fromkeys(self.wb.selected_ids + matched))
                else:
                    self.wb.selected_ids = matched
            self.wb.sync_document_selection()
            self.update()
            self.stateChanged.emit()
            return
        if kind == "draw":
            x1, y1 = self._drag_start_world
            x2, y2 = self._snap_point(wx, wy)
            w, h = abs(x2 - x1), abs(y2 - y1)
            if w > 0.15 and h > 0.15:
                self.wb.push_undo_snapshot("新建形状")
                oid = f"obj_{uuid.uuid4().hex[:6]}"
                t = self.wb.tool
                self.wb.objects[oid] = _WorkbenchObject(
                    id=oid,
                    kind=t,
                    name="矩形" if t == "rect" else "椭圆",
                    layer="zones",
                    x=min(x1, x2),
                    y=min(y1, y2),
                    w=w,
                    h=h,
                    color=rgba_float(0.14, 0.45, 0.92, 1.0),
                    fill=rgba_float(0.27, 0.55, 1.0, 0.18),
                    stroke_width=2.0,
                )
                self.wb.selected_ids = [oid]
                self.wb.set_tool("select")
            self.update()
            self.stateChanged.emit()

    def mouseDoubleClickEvent(self, event):
        if self.wb.tool in ("line", "poly") and self.draft_pts:
            self.finish_draft()

    def wheelEvent(self, event):
        if self._drag_kind is not None:
            return
        factor = 1.12 if event.angleDelta().y() > 0 else 1.0 / 1.12
        self.zoom_by(factor, (float(event.position().x()), float(event.position().y())))

    def keyPressEvent(self, event):
        k = event.key()
        mods = event.modifiers()
        if k == Qt.Key_Space and not event.isAutoRepeat():
            self._space_held = True
            return
        if k == Qt.Key_Escape:
            self.wb.handle_escape()
            return
        if k == Qt.Key_Delete:
            self.wb.delete_selected()
            return
        if k in (Qt.Key_Return, Qt.Key_Enter):
            self.finish_draft()
            return
        if k == Qt.Key_Backspace and self.draft_pts:
            self.draft_pts.pop()
            self.update()
            self.stateChanged.emit()
            return
        if k == Qt.Key_Z and (mods & Qt.ControlModifier):
            if self.draft_pts:
                self.draft_pts.pop()
                self.update()
                self.stateChanged.emit()
            else:
                self.wb.undo()
            return
        if k == Qt.Key_Y and (mods & Qt.ControlModifier):
            self.wb.redo()
            return
        hotkey_map = {
            Qt.Key_V: "select", Qt.Key_H: "pan", Qt.Key_P: "point",
            Qt.Key_L: "line", Qt.Key_R: "rect", Qt.Key_O: "ellipse",
            Qt.Key_G: "poly", Qt.Key_S: "station", Qt.Key_A: "path",
        }
        if k in hotkey_map and not (mods & (Qt.ControlModifier | Qt.AltModifier)):
            t = hotkey_map[k]
            if not self.wb.flag_agv and t in ("station", "path"):
                return
            self.wb.set_tool(t)
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self._space_held = False
            return
        super().keyReleaseEvent(event)

    def _obj_bbox(self, o: _WorkbenchObject) -> Optional[Tuple[float, float, float, float]]:
        if o.kind in ("station", "point"):
            return (o.x, o.y, o.x, o.y)
        if o.kind in ("rect", "ellipse"):
            return (o.x, o.y, o.x + o.w, o.y + o.h)
        if o.kind in ("line", "poly") and o.pts:
            xs = [p[0] for p in o.pts]
            ys = [p[1] for p in o.pts]
            return (min(xs), min(ys), max(xs), max(ys))
        if o.kind == "path":
            a = self.wb.objects.get(o.start_id or "")
            b = self.wb.objects.get(o.end_id or "")
            if a and b:
                return (min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y))
        return None

    # -------------------- paint --------------------

    def paintEvent(self, event):
        self._update_transform()
        pal = _theme_palette(self.wb.is_dark)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(0, 0, W, H, QColor(pal["canvas_bg"]))

        # Dot grid
        if self.wb.flag_grid:
            step = 1.0 if self._base_scale < 28 else 0.5
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(pal["grid_dot"]))
            x_min, y_max = self.screen_to_world(0, 0)
            x_max, y_min = self.screen_to_world(W, H)
            gx = math.floor(x_min / step) * step
            while gx <= x_max:
                gy = math.floor(y_min / step) * step
                sx = self._ox + gx * self._base_scale
                while gy <= y_max:
                    sy = self._oy - gy * self._base_scale
                    p.drawEllipse(QPointF(sx, sy), 1.0, 1.0)
                    gy += step
                gx += step

        # Locked floorplan basemap layer
        if self.wb.layer_visible["basemap"]:
            self._paint_floor_plan(p, pal)

        # Drawing layers in bottom-to-top order
        for layer_id in ("zones", "paths", "stations"):
            if not self.wb.is_layer_allowed(layer_id):
                continue
            for obj in self.wb.objects.values():
                if obj.layer == layer_id:
                    self._paint_object(p, obj, pal)

        # Selection handles & dimensions
        for sid in self.wb.selected_ids:
            obj = self.wb.objects.get(sid)
            if obj is None or not self.wb.is_layer_allowed(obj.layer):
                continue
            self._paint_selection(p, obj, pal)

        # Box selection / drag-draw / draft overlays
        if self._drag_kind == "box":
            x1, y1 = self.world_to_screen(*self._drag_start_world)
            x2, y2 = self.world_to_screen(*self._drag_cur_world)
            contain = self._drag_cur_world[0] >= self._drag_start_world[0]
            col = QColor("#2477ed") if contain else QColor("#0d9488")
            pen = QPen(col, 1.4, Qt.SolidLine if contain else Qt.DashLine)
            fill = QColor(col)
            fill.setAlpha(24)
            p.setPen(pen)
            p.setBrush(fill)
            p.drawRect(QRectF(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)))
        elif self._drag_kind == "draw":
            x1, y1 = self.world_to_screen(*self._drag_start_world)
            x2, y2 = self.world_to_screen(*self._drag_cur_world)
            p.setPen(QPen(QColor("#246ee9"), 1.8))
            p.setBrush(QColor(66, 135, 255, 52))
            rc = QRectF(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))
            if self.wb.tool == "ellipse":
                p.drawEllipse(rc)
            else:
                p.drawRect(rc)
        elif self.draft_path_start and self.draft_path_start in self.wb.objects:
            st = self.wb.objects[self.draft_path_start]
            sx1, sy1 = self.world_to_screen(st.x, st.y)
            sx2, sy2 = self.world_to_screen(*self.draft_cursor)
            p.setPen(QPen(QColor("#136cf2"), 2.5, Qt.DashLine))
            p.drawLine(QPointF(sx1, sy1), QPointF(sx2, sy2))
            dist_m = math.hypot(self.draft_cursor[0] - st.x, self.draft_cursor[1] - st.y)
            if self.wb.flag_eng:
                mx, my = (sx1 + sx2) * 0.5, (sy1 + sy2) * 0.5 - 18
                pill = QRectF(mx - 38, my - 12, 76, 24)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#155bd1"))
                p.drawRoundedRect(pill, 5, 5)
                p.setPen(QColor("#ffffff"))
                p.drawText(pill, Qt.AlignCenter, _format_length(dist_m, self.wb.display_unit))
            if self.snap_target:
                p.setPen(QPen(QColor("#176be9"), 2.0))
                p.setBrush(QColor(24, 105, 255, 36))
                p.drawEllipse(QPointF(sx2, sy2), 20, 20)
                badge = QRectF(sx2 + 22, sy2 - 14, 108, 28)
                p.setPen(QPen(QColor("#b3cffa"), 1.0))
                p.setBrush(QColor(pal["float_bg"]))
                p.drawRoundedRect(badge, 6, 6)
                p.setPen(QColor("#1b63d4" if not self.wb.is_dark else "#93c5fd"))
                p.drawText(badge, Qt.AlignCenter, self.snap_label)
        elif self.draft_pts:
            pts_s = [QPointF(*self.world_to_screen(x, y)) for x, y in self.draft_pts]
            cur_s = QPointF(*self.world_to_screen(*self.draft_cursor))
            p.setPen(QPen(QColor("#136cf2"), 2.2, Qt.DashLine))
            for i in range(len(pts_s) - 1):
                p.drawLine(pts_s[i], pts_s[i + 1])
            p.drawLine(pts_s[-1], cur_s)
            p.setPen(QPen(QColor("#1768dc"), 2.0))
            p.setBrush(QColor("#ffffff"))
            for pt in pts_s:
                p.drawEllipse(pt, 4.5, 4.5)

        # Engineering rulers
        if self.wb.flag_eng:
            self._paint_rulers(p, pal, W, H)

        # Bottom-left X/Y axis triad
        ax, ay = 52.0, H - 32.0
        p.setPen(QPen(QColor("#d16c6c"), 1.6))
        p.drawLine(QPointF(ax, ay), QPointF(ax + 26, ay))
        p.drawLine(QPointF(ax + 21, ay - 3), QPointF(ax + 26, ay))
        p.drawLine(QPointF(ax + 21, ay + 3), QPointF(ax + 26, ay))
        p.setPen(QPen(QColor("#339885"), 1.6))
        p.drawLine(QPointF(ax, ay), QPointF(ax, ay - 26))
        p.drawLine(QPointF(ax - 3, ay - 21), QPointF(ax, ay - 26))
        p.drawLine(QPointF(ax + 3, ay - 21), QPointF(ax, ay - 26))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#74869e"))
        p.drawEllipse(QPointF(ax, ay), 2.5, 2.5)
        f = p.font()
        f.setPointSize(8)
        p.setFont(f)
        p.setPen(QColor("#c85151"))
        p.drawText(QPointF(ax + 32, ay + 4), "X")
        p.setPen(QColor("#278679"))
        p.drawText(QPointF(ax - 4, ay - 32), "Y")

    def _paint_floor_plan(self, p: QPainter, pal: Dict[str, str]):
        # Warehouse outer frame: (0, 0) to (22, 15.05) m
        tl = self.world_to_screen(0.0, 15.05)
        br = self.world_to_screen(22.0, 0.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(pal["floor_fill"]))
        p.drawRect(QRectF(tl[0], tl[1], br[0] - tl[0], br[1] - tl[1]))

        # Outer walls with doorway gap
        wall_pen = QPen(QColor(pal["wall"]), max(2.0, 0.12 * self._base_scale))
        p.setPen(wall_pen)
        d1 = self.world_to_screen(8.375, 0.0)
        d2 = self.world_to_screen(13.625, 0.0)
        p.drawLine(QPointF(*d1), QPointF(tl[0], br[1]))
        p.drawLine(QPointF(tl[0], br[1]), QPointF(*tl))
        p.drawLine(QPointF(*tl), QPointF(br[0], tl[1]))
        p.drawLine(QPointF(br[0], tl[1]), QPointF(*br))
        p.drawLine(QPointF(*br), QPointF(*d2))

        # Door swing arcs
        p.setPen(QPen(QColor(pal["aisle"]), 1.2))
        arc_r = 2.0 * self._base_scale
        p.drawArc(QRectF(d1[0] - arc_r, d1[1] - arc_r, arc_r * 2, arc_r * 2), 0, 90 * 16)
        p.drawArc(QRectF(d2[0] - arc_r, d2[1] - arc_r, arc_r * 2, arc_r * 2), 90 * 16, 90 * 16)
        p.drawLine(QPointF(d1[0], d1[1]), QPointF(d1[0], d1[1] - arc_r))
        p.drawLine(QPointF(d2[0], d2[1]), QPointF(d2[0], d2[1] - arc_r))
        p.setPen(QPen(QColor(pal["aisle"]), 1.2, Qt.DashLine))
        p.drawLine(QPointF(*d1), QPointF(*d2))

        # Racks 01, 02, 03
        for j in range(3):
            rx_m = 1.65 + j * 6.575
            lbl_pt = self.world_to_screen(rx_m + 2.75, 14.0)
            p.setPen(QColor(pal["sub"]))
            f = p.font()
            f.setPointSize(9)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(lbl_pt[0] - 50, lbl_pt[1] - 10, 100, 20), Qt.AlignCenter, f"货架区 0{j + 1}")
            for k in range(2):
                ry_m = 12.3 - k * 1.375
                rt = self.world_to_screen(rx_m, ry_m + 1.075)
                rb = self.world_to_screen(rx_m + 5.525, ry_m)
                p.setPen(QPen(QColor(pal["rack_line"]), 1.0))
                p.setBrush(QColor(pal["rack_fill"]))
                p.drawRect(QRectF(rt[0], rt[1], rb[0] - rt[0], rb[1] - rt[1]))
                for i in range(5):
                    bx = rx_m + 0.1 + i * 1.075
                    bt = self.world_to_screen(bx, ry_m + 0.975)
                    bb = self.world_to_screen(bx + 1.0, ry_m + 0.1)
                    rc = QRectF(bt[0], bt[1], bb[0] - bt[0], bb[1] - bt[1])
                    p.drawRect(rc)
                    p.drawLine(rc.topLeft(), rc.bottomRight())
                    p.drawLine(rc.topRight(), rc.bottomLeft())

        # Aisle guide dashed lines
        p.setPen(QPen(QColor(pal["aisle"]), 1.1, Qt.DashLine))
        for y_m in (10.2, 7.625):
            p.drawLine(QPointF(*self.world_to_screen(0.5, y_m)), QPointF(*self.world_to_screen(21.5, y_m)))
        for x_m in (9.375, 12.625):
            p.drawLine(QPointF(*self.world_to_screen(x_m, 7.25)), QPointF(*self.world_to_screen(x_m, 2.3)))

        # Structural pillars
        p.setBrush(QColor(pal["wall"]))
        p.setPen(Qt.NoPen)
        for px_m in (0.0, 8.0, 14.0, 22.0):
            for py_m in (0.0, 15.05):
                sp = self.world_to_screen(px_m, py_m)
                p.drawRect(QRectF(sp[0] - 4, sp[1] - 4, 8, 8))

    def _paint_object(self, p: QPainter, obj: _WorkbenchObject, pal: Dict[str, str]):
        stroke = rgba_to_qcolor(obj.color)
        fill = rgba_to_qcolor(obj.fill)
        pen = QPen(stroke, obj.stroke_width, Qt.DashLine if obj.dashed else Qt.SolidLine)
        pen.setJoinStyle(Qt.RoundJoin)

        if obj.kind in ("rect", "ellipse"):
            tl = self.world_to_screen(obj.x, obj.y + obj.h)
            br = self.world_to_screen(obj.x + obj.w, obj.y)
            rc = QRectF(tl[0], tl[1], br[0] - tl[0], br[1] - tl[1])
            p.setPen(pen)
            p.setBrush(fill if obj.fill[3] > 1e-4 else Qt.NoBrush)
            if obj.kind == "ellipse":
                p.drawEllipse(rc)
            else:
                p.drawRect(rc)
            if obj.id in ("zone_a", "zone_review", "zone_charge") and rc.width() > 80:
                f = p.font()
                f.setPointSize(10)
                f.setBold(True)
                p.setFont(f)
                p.setPen(stroke)
                p.drawText(rc, Qt.AlignCenter, obj.name)
        elif obj.kind in ("line", "poly") and obj.pts:
            pts_s = [QPointF(*self.world_to_screen(x, y)) for x, y in obj.pts]
            p.setPen(pen)
            if obj.kind == "poly":
                p.setBrush(fill if obj.fill[3] > 1e-4 else Qt.NoBrush)
                p.drawPolygon(pts_s)
            else:
                p.setBrush(Qt.NoBrush)
                p.drawPolyline(pts_s)
        elif obj.kind == "point":
            sx, sy = self.world_to_screen(obj.x, obj.y)
            p.setPen(Qt.NoPen)
            p.setBrush(stroke)
            p.drawEllipse(QPointF(sx, sy), 5.0, 5.0)
        elif obj.kind == "station":
            sx, sy = self.world_to_screen(obj.x, obj.y)
            p.setPen(QPen(stroke, 2.6))
            p.setBrush(QColor(pal["float_bg"]))
            p.drawEllipse(QPointF(sx, sy), 11.0, 11.0)
            p.setPen(Qt.NoPen)
            p.setBrush(stroke)
            p.drawEllipse(QPointF(sx, sy), 4.8, 4.8)
            f = p.font()
            f.setPointSize(9)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#14b8a6" if self.wb.is_dark else "#126961"))
            dx = 32 if (abs(obj.x - 11.0) < 0.2 and obj.y < 8.5) else 0
            dy = 0 if dx else -22
            p.drawText(QRectF(sx + dx - 30, sy + dy - 10, 60, 20), Qt.AlignCenter, obj.name)
        elif obj.kind == "path":
            a = self.wb.objects.get(obj.start_id or "")
            b = self.wb.objects.get(obj.end_id or "")
            if a and b:
                s1 = QPointF(*self.world_to_screen(a.x, a.y))
                s2 = QPointF(*self.world_to_screen(b.x, b.y))
                p.setPen(QPen(stroke, obj.stroke_width))
                p.drawLine(s1, s2)
                mx, my = (s1.x() + s2.x()) * 0.5, (s1.y() + s2.y()) * 0.5
                ang = math.atan2(s2.y() - s1.y(), s2.x() - s1.x())
                p.save()
                p.translate(mx, my)
                p.rotate(math.degrees(ang))
                p.setPen(QPen(stroke, 2.4, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(-5, -5), QPointF(3, 0))
                p.drawLine(QPointF(-5, 5), QPointF(3, 0))
                p.restore()

    def _paint_selection(self, p: QPainter, obj: _WorkbenchObject, pal: Dict[str, str]):
        p.setPen(QPen(QColor("#1869ed"), 1.6))
        p.setBrush(Qt.NoBrush)
        if obj.kind in ("rect", "ellipse"):
            tl = self.world_to_screen(obj.x, obj.y + obj.h)
            br = self.world_to_screen(obj.x + obj.w, obj.y)
            rc = QRectF(tl[0], tl[1], br[0] - tl[0], br[1] - tl[1])
            p.drawRect(rc)
            if len(self.wb.selected_ids) == 1:
                p.setBrush(QColor("#ffffff"))
                for hx, hy, _ in self._rect_handles(obj):
                    sx, sy = self.world_to_screen(hx, hy)
                    p.drawRect(QRectF(sx - 4, sy - 4, 8, 8))
                if self.wb.flag_eng:
                    pill = QRectF(rc.center().x() - 56, rc.bottom() + 10, 112, 24)
                    p.setPen(QPen(QColor("#c3daff"), 1.0))
                    p.setBrush(QColor("#e5efff" if not self.wb.is_dark else "#1e3a5f"))
                    p.drawRoundedRect(pill, 5, 5)
                    p.setPen(QColor("#195ac0" if not self.wb.is_dark else "#93c5fd"))
                    lbl = f"{_format_length(obj.w, self.wb.display_unit).replace(' m', '')} × {_format_length(obj.h, self.wb.display_unit)}"
                    p.drawText(pill, Qt.AlignCenter, lbl)
        elif obj.kind in ("station", "point"):
            sx, sy = self.world_to_screen(obj.x, obj.y)
            r = 16 if obj.kind == "station" else 9
            p.drawEllipse(QPointF(sx, sy), r, r)
        elif obj.kind == "path":
            a = self.wb.objects.get(obj.start_id or "")
            b = self.wb.objects.get(obj.end_id or "")
            if a and b:
                s1 = QPointF(*self.world_to_screen(a.x, a.y))
                s2 = QPointF(*self.world_to_screen(b.x, b.y))
                pen = QPen(QColor(35, 114, 234, 90), 8.0)
                p.setPen(pen)
                p.drawLine(s1, s2)
        elif obj.kind in ("line", "poly") and obj.pts:
            pts = [QPointF(*self.world_to_screen(x, y)) for x, y in obj.pts]
            p.setBrush(QColor("#ffffff"))
            for pt in pts:
                p.drawEllipse(pt, 4, 4)

    def _paint_rulers(self, p: QPainter, pal: Dict[str, str], W: int, H: int):
        p.fillRect(0, 0, W, 22, QColor(pal["panel"]))
        p.fillRect(0, 0, 22, H, QColor(pal["panel"]))
        p.setPen(QPen(QColor(pal["border"]), 1.0))
        p.drawLine(22, 0, 22, H)
        p.drawLine(0, 22, W, 22)
        f = p.font()
        f.setPointSize(7)
        p.setFont(f)
        step = 2 if self._base_scale < 26 else 1
        for i in range(-40, 60, step):
            xx = self._ox + i * self._base_scale
            yy = self._oy - i * self._base_scale
            major = (i % (step * 2) == 0)
            if 28 < xx < W:
                p.setPen(QPen(QColor(pal["muted"]), 1.0))
                p.drawLine(QPointF(xx, 21), QPointF(xx, 21 - (6 if major else 3)))
                if major:
                    p.drawText(QRectF(xx - 14, 1, 28, 13), Qt.AlignCenter, str(i))
            if 28 < yy < H:
                p.setPen(QPen(QColor(pal["muted"]), 1.0))
                p.drawLine(QPointF(21, yy), QPointF(21 - (6 if major else 3), yy))
                if major:
                    p.drawText(QRectF(1, yy - 7, 16, 14), Qt.AlignCenter, str(i))
        p.drawText(QRectF(1, 1, 20, 20), Qt.AlignCenter, self.wb.display_unit)


class DrawingViewWorkbench(QWidget):
    """Prototype-v1 native Fluent DrawingView Workbench ('一号仓库布局')."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("drawingViewWorkbench")
        self.is_dark = isDarkTheme()
        self.document = DrawingDocument(document_id="warehouse-01", unit="m", frame_id="warehouse_frame")
        self.objects: Dict[str, _WorkbenchObject] = {}
        self.selected_ids: List[str] = []
        self.tool: str = "select"
        self.display_unit: str = "m"
        self.flag_eng: bool = True
        self.flag_agv: bool = True
        self.flag_snap: bool = True
        self.flag_grid: bool = True
        self.flag_ortho: bool = False
        self.layer_visible: Dict[str, bool] = {"stations": True, "paths": True, "zones": True, "basemap": True}
        self.layer_locked: Dict[str, bool] = {"stations": False, "paths": False, "zones": False, "basemap": True}
        self._undo_stack: List[Tuple[str, Dict[str, _WorkbenchObject], List[str]]] = []
        self._redo_stack: List[Tuple[str, Dict[str, _WorkbenchObject], List[str]]] = []
        self._color_edit_backup: Optional[Tuple[Dict[str, _WorkbenchObject], str]] = None
        self._is_shutdown = False
        self._uid = 100

        # Lazy host widget (avoids allocating unused GL contexts on every workbench open/close)
        self._host_widget: Optional[InteractiveDrawingWidget] = None

        self._build_ui()
        self._load_demo_scene()
        qconfig.themeChangedFinished.connect(self._on_theme_changed)
        self._apply_theme()
        self.refresh_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Header bar ----
        self.header = QFrame(self)
        self.header.setFixedHeight(56)
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(16, 0, 16, 0)
        hl.setSpacing(8)
        self.brandLabel = StrongBodyLabel("DrawingView", self.header)
        self.docTitleLabel = CaptionLabel("一号仓库布局", self.header)
        hl.addWidget(self.brandLabel)
        hl.addWidget(self._vsep(self.header))
        hl.addWidget(self.docTitleLabel)
        hl.addWidget(self._vsep(self.header))

        self.undoBtn = ToolButton(FluentIcon.RETURN, self.header)
        self.undoBtn.setToolTip("撤销 Ctrl+Z")
        self.redoBtn = ToolButton(FluentIcon.SYNC, self.header)
        self.redoBtn.setToolTip("重做 Ctrl+Y")
        self.resetBtn = ToolButton(FluentIcon.HISTORY, self.header)
        self.resetBtn.setToolTip("恢复演示场景")
        hl.addWidget(self.undoBtn)
        hl.addWidget(self.redoBtn)
        hl.addWidget(self.resetBtn)
        hl.addStretch(1)

        hl.addWidget(CaptionLabel("工程辅助", self.header))
        self.engSwitch = SwitchButton(self.header)
        self.engSwitch.setChecked(True)
        self.engSwitch.setOnText("")
        self.engSwitch.setOffText("")
        hl.addWidget(self.engSwitch)

        hl.addWidget(CaptionLabel("地图标注", self.header))
        self.agvSwitch = SwitchButton(self.header)
        self.agvSwitch.setChecked(True)
        self.agvSwitch.setOnText("")
        self.agvSwitch.setOffText("")
        hl.addWidget(self.agvSwitch)

        hl.addWidget(self._vsep(self.header))
        self.exportSvgBtn = PrimaryPushButton(FluentIcon.DOWNLOAD, "导出 SVG", self.header)
        hl.addWidget(self.exportSvgBtn)
        root.addWidget(self.header)

        # ---- Middle 3-column body ----
        mid = QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(0)

        # Left tool rail
        self.toolRail = QFrame(self)
        self.toolRail.setFixedWidth(68)
        tl = QVBoxLayout(self.toolRail)
        tl.setContentsMargins(6, 10, 6, 10)
        tl.setSpacing(4)
        self.toolButtons: Dict[str, PushButton] = {}
        self.agvToolWidgets: List[QWidget] = []
        for tid, label, key, icon in _TOOL_SPECS:
            if tid == "---":
                sep = QFrame(self.toolRail)
                sep.setFrameShape(QFrame.HLine)
                sep.setFixedHeight(1)
                tl.addWidget(sep)
                if label == "" and len(self.toolButtons) >= 7:
                    self.agvToolWidgets.append(sep)
                continue
            btn = PushButton(label, self.toolRail)
            btn.setCheckable(True)
            btn.setFixedSize(56, 46)
            btn.setToolTip(f"{label} ({key})")
            btn.clicked.connect(lambda _=False, t=tid: self.set_tool(t))
            tl.addWidget(btn)
            self.toolButtons[tid] = btn
            if tid in ("station", "path"):
                self.agvToolWidgets.append(btn)
        tl.addStretch(1)
        self.helpBtn = PushButton("帮助", self.toolRail)
        self.helpBtn.setFixedSize(56, 36)
        self.helpBtn.clicked.connect(lambda: self.show_toast("V 选择 · H 平移 · R 矩形 · S 站点 · A 路径 · Ctrl+Z 撤销 · Esc 取消"))
        tl.addWidget(self.helpBtn)
        mid.addWidget(self.toolRail)

        # Center canvas container
        self.canvasHost = QWidget(self)
        cl = QVBoxLayout(self.canvasHost)
        cl.setContentsMargins(0, 0, 0, 0)
        self.canvas = _WarehouseCanvasWidget(self, self.canvasHost)
        cl.addWidget(self.canvas)

        # Floating bubble
        self.bubble = QFrame(self.canvasHost)
        bl = QHBoxLayout(self.bubble)
        bl.setContentsMargins(10, 5, 10, 5)
        bl.setSpacing(8)
        self.bubbleLabel = CaptionLabel("", self.bubble)
        self.bubbleActionBtn = PushButton("取消 Esc", self.bubble)
        self.bubbleActionBtn.clicked.connect(self._on_bubble_action)
        bl.addWidget(self.bubbleLabel)
        bl.addWidget(self.bubbleActionBtn)
        self.bubble.hide()

        # Floating zoom bar
        self.zoomBar = QFrame(self.canvasHost)
        zl = QHBoxLayout(self.zoomBar)
        zl.setContentsMargins(6, 4, 6, 4)
        zl.setSpacing(4)
        self.zoomOutBtn = ToolButton(FluentIcon.REMOVE, self.zoomBar)
        self.zoomOutBtn.setFixedSize(28, 28)
        self.zoomLabelBtn = PushButton("100%", self.zoomBar)
        self.zoomLabelBtn.setFixedHeight(28)
        self.zoomInBtn = ToolButton(FluentIcon.ADD, self.zoomBar)
        self.zoomInBtn.setFixedSize(28, 28)
        self.zoomFitBtn = ToolButton(FluentIcon.FIT_PAGE, self.zoomBar)
        self.zoomFitBtn.setFixedSize(28, 28)
        zl.addWidget(self.zoomOutBtn)
        zl.addWidget(self.zoomLabelBtn)
        zl.addWidget(self.zoomInBtn)
        zl.addWidget(self._vsep(self.zoomBar))
        zl.addWidget(self.zoomFitBtn)
        self.zoomOutBtn.clicked.connect(lambda: self.canvas.zoom_by(1 / 1.2))
        self.zoomInBtn.clicked.connect(lambda: self.canvas.zoom_by(1.2))
        self.zoomLabelBtn.clicked.connect(self.canvas.fit_view)
        self.zoomFitBtn.clicked.connect(self.canvas.fit_view)

        # Toast notice
        self.noticeLabel = QLabel("", self.canvasHost)
        self.noticeLabel.setAlignment(Qt.AlignCenter)
        self.noticeLabel.hide()
        self._notice_timer = QTimer(self)
        self._notice_timer.setSingleShot(True)
        self._notice_timer.timeout.connect(self.noticeLabel.hide)

        self.canvasHost.installEventFilter(self)
        mid.addWidget(self.canvasHost, 1)

        # Right panel (properties + layers)
        self.sidePanel = QFrame(self)
        self.sidePanel.setFixedWidth(292)
        sl = QVBoxLayout(self.sidePanel)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(0)

        self.propsSection = QFrame(self.sidePanel)
        pl = QVBoxLayout(self.propsSection)
        pl.setContentsMargins(16, 14, 16, 14)
        pl.setSpacing(10)

        ph = QHBoxLayout()
        ph.addWidget(StrongBodyLabel("属性", self.propsSection))
        ph.addStretch(1)
        self.deleteBtn = ToolButton(FluentIcon.DELETE, self.propsSection)
        self.deleteBtn.setToolTip("删除 Delete")
        self.clearSelBtn = ToolButton(FluentIcon.CLOSE, self.propsSection)
        self.clearSelBtn.setToolTip("取消选择 Esc")
        ph.addWidget(self.deleteBtn)
        ph.addWidget(self.clearSelBtn)
        pl.addLayout(ph)

        id_row = QHBoxLayout()
        self.identityTitle = StrongBodyLabel("未选择对象", self.propsSection)
        self.identityBadge = CaptionLabel("画布", self.propsSection)
        id_row.addWidget(self.identityTitle)
        id_row.addStretch(1)
        id_row.addWidget(self.identityBadge)
        pl.addLayout(id_row)

        self.geomGroup = QWidget(self.propsSection)
        gl = QVBoxLayout(self.geomGroup)
        gl.setContentsMargins(0, 4, 0, 0)
        gl.setSpacing(6)
        r1 = QHBoxLayout()
        self.spinX = self._make_num_spin("X", r1)
        self.spinY = self._make_num_spin("Y", r1)
        gl.addLayout(r1)
        r2 = QHBoxLayout()
        self.spinW = self._make_num_spin("宽", r2)
        self.spinH = self._make_num_spin("高", r2)
        gl.addLayout(r2)
        pl.addWidget(self.geomGroup)

        self.connLabel = CaptionLabel("", self.propsSection)
        self.connLabel.setWordWrap(True)
        pl.addWidget(self.connLabel)

        self.styleGroup = QWidget(self.propsSection)
        stl = QVBoxLayout(self.styleGroup)
        stl.setContentsMargins(0, 4, 0, 0)
        stl.setSpacing(8)
        st_row = QHBoxLayout()
        st_row.addWidget(CaptionLabel("描边", self.styleGroup))
        self.strokeSwatch = _ColorSwatchButton(parent=self.styleGroup)
        self.strokeWidthSpin = QDoubleSpinBox(self.styleGroup)
        self.strokeWidthSpin.setRange(0.5, 18.0)
        self.strokeWidthSpin.setSingleStep(0.5)
        self.strokeWidthSpin.setSuffix(" px")
        self.strokeWidthSpin.setFixedWidth(70)
        st_row.addWidget(self.strokeSwatch, 1)
        st_row.addWidget(self.strokeWidthSpin)
        stl.addLayout(st_row)

        self.fillRow = QWidget(self.styleGroup)
        fl = QHBoxLayout(self.fillRow)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.addWidget(CaptionLabel("填充", self.fillRow))
        self.fillSwatch = _ColorSwatchButton(parent=self.fillRow)
        self.alphaSpin = QDoubleSpinBox(self.fillRow)
        self.alphaSpin.setRange(0.0, 100.0)
        self.alphaSpin.setDecimals(0)
        self.alphaSpin.setSuffix(" %")
        self.alphaSpin.setFixedWidth(70)
        fl.addWidget(self.fillSwatch, 1)
        fl.addWidget(self.alphaSpin)
        stl.addWidget(self.fillRow)

        self.opacitySliderRow = QWidget(self.styleGroup)
        ol = QHBoxLayout(self.opacitySliderRow)
        ol.setContentsMargins(0, 0, 0, 0)
        ol.addWidget(CaptionLabel("不透明度", self.opacitySliderRow))
        self.opacitySlider = QSlider(Qt.Horizontal, self.opacitySliderRow)
        self.opacitySlider.setRange(0, 100)
        ol.addWidget(self.opacitySlider, 1)
        stl.addWidget(self.opacitySliderRow)

        pl.addWidget(self.styleGroup)
        sl.addWidget(self.propsSection)

        # Layer section
        self.layersSection = QFrame(self.sidePanel)
        self.layersLayout = QVBoxLayout(self.layersSection)
        self.layersLayout.setContentsMargins(14, 12, 14, 12)
        self.layersLayout.setSpacing(4)
        self.layersLayout.addWidget(StrongBodyLabel("图层", self.layersSection))
        self.layerRows: Dict[str, Tuple[QWidget, CaptionLabel, ToolButton, ToolButton]] = {}
        for lid, lname, _z, _col, readonly in _LAYER_SPECS:
            row = QFrame(self.layersSection)
            rl = QHBoxLayout(row)
            rl.setContentsMargins(6, 2, 4, 2)
            nameBtn = PushButton(lname, row)
            nameBtn.clicked.connect(lambda _=False, l=lid: self.select_layer(l))
            cntLbl = CaptionLabel("", row)
            eyeBtn = ToolButton(FluentIcon.VIEW, row)
            eyeBtn.setFixedSize(26, 26)
            eyeBtn.clicked.connect(lambda _=False, l=lid: self.toggle_layer_visible(l))
            lockBtn = ToolButton(FluentIcon.CLOSE, row)
            lockBtn.setFixedSize(26, 26)
            lockBtn.setEnabled(not readonly)
            if not readonly:
                lockBtn.clicked.connect(lambda _=False, l=lid: self.toggle_layer_locked(l))
            rl.addWidget(nameBtn, 1)
            rl.addWidget(cntLbl)
            rl.addWidget(eyeBtn)
            rl.addWidget(lockBtn)
            self.layersLayout.addWidget(row)
            self.layerRows[lid] = (row, cntLbl, eyeBtn, lockBtn)
        self.layersLayout.addStretch(1)
        sl.addWidget(self.layersSection, 1)
        mid.addWidget(self.sidePanel)

        root.addLayout(mid, 1)

        # ---- Footer status bar ----
        self.footer = QFrame(self)
        self.footer.setFixedHeight(36)
        ftl = QHBoxLayout(self.footer)
        ftl.setContentsMargins(14, 0, 14, 0)
        ftl.setSpacing(8)
        self.modeStatusLabel = StrongBodyLabel("选择", self.footer)
        self.hintStatusLabel = CaptionLabel(_TOOL_HINTS["select"], self.footer)
        self.xyLabel = CaptionLabel("X 0.00  Y 0.00 m", self.footer)
        self.snapBtn = PushButton("吸附", self.footer)
        self.snapBtn.setCheckable(True)
        self.snapBtn.setChecked(True)
        self.gridBtn = PushButton("网格", self.footer)
        self.gridBtn.setCheckable(True)
        self.gridBtn.setChecked(True)
        self.orthoBtn = PushButton("正交", self.footer)
        self.orthoBtn.setCheckable(True)
        self.orthoBtn.setChecked(False)
        ftl.addWidget(self.modeStatusLabel)
        ftl.addWidget(self._vsep(self.footer))
        ftl.addWidget(self.hintStatusLabel, 1)
        ftl.addWidget(self.xyLabel)
        ftl.addWidget(self._vsep(self.footer))
        ftl.addWidget(self.snapBtn)
        ftl.addWidget(self.gridBtn)
        ftl.addWidget(self.orthoBtn)
        root.addWidget(self.footer)

        # Color popover floating over workbench
        self.color_popover = ColorPopover(self)
        self.color_popover.previewChanged.connect(self._on_color_preview)
        self.color_popover.committed.connect(self._on_color_commit)
        self.color_popover.cancelled.connect(self._on_color_cancel)

        # Wire signals
        self.undoBtn.clicked.connect(self.undo)
        self.redoBtn.clicked.connect(self.redo)
        self.resetBtn.clicked.connect(self.reset_demo_scene)
        self.engSwitch.checkedChanged.connect(self._on_eng_toggled)
        self.agvSwitch.checkedChanged.connect(self._on_agv_toggled)
        self.exportSvgBtn.clicked.connect(self._on_export_svg_clicked)
        self.deleteBtn.clicked.connect(self.delete_selected)
        self.clearSelBtn.clicked.connect(self.clear_selection)
        self.strokeSwatch.clicked.connect(lambda: self._open_color_popover("color"))
        self.fillSwatch.clicked.connect(lambda: self._open_color_popover("fill"))
        self.strokeWidthSpin.valueChanged.connect(self._on_stroke_width_edited)
        self.alphaSpin.valueChanged.connect(self._on_alpha_spin_edited)
        self.opacitySlider.valueChanged.connect(self._on_opacity_slider_edited)
        for sp, key in ((self.spinX, "x"), (self.spinY, "y"), (self.spinW, "w"), (self.spinH, "h")):
            sp.editingFinished.connect(lambda k=key, s=sp: self._on_geom_edited(k, s.value()))
        self.snapBtn.toggled.connect(lambda v: self._set_flag("snap", v))
        self.gridBtn.toggled.connect(lambda v: self._set_flag("grid", v))
        self.orthoBtn.toggled.connect(lambda v: self._set_flag("ortho", v))
        self.canvas.stateChanged.connect(self.refresh_ui)
        self.canvas.cursorMoved.connect(lambda x, y: self.xyLabel.setText(f"X {x:.2f}  Y {y:.2f} {self.display_unit}"))
        self.canvas.toastRequested.connect(self.show_toast)

    def _make_num_spin(self, label: str, layout: QHBoxLayout) -> QDoubleSpinBox:
        layout.addWidget(CaptionLabel(label, self.geomGroup))
        sp = QDoubleSpinBox(self.geomGroup)
        sp.setRange(-1000.0, 1000.0)
        sp.setDecimals(2)
        sp.setSingleStep(0.1)
        sp.setSuffix(" m")
        layout.addWidget(sp, 1)
        return sp

    @staticmethod
    def _vsep(parent: QWidget) -> QFrame:
        f = QFrame(parent)
        f.setFrameShape(QFrame.VLine)
        f.setFixedHeight(18)
        return f

    # -------------------- demo scene --------------------

    def _load_demo_scene(self):
        self.objects.clear()
        self.objects["zone_a"] = _WorkbenchObject(
            id="zone_a", kind="rect", name="备货区 A", layer="zones",
            x=1.75, y=2.50, w=6.00, h=3.60,
            color=rgba_from_hex("#2372EA"), fill=rgba_from_hex("#468CFF", 0.18), stroke_width=2.0,
        )
        self.objects["zone_review"] = _WorkbenchObject(
            id="zone_review", kind="rect", name="复核区", layer="zones",
            x=14.25, y=4.00, w=6.00, h=2.625,
            color=rgba_from_hex("#D58924"), fill=rgba_from_hex("#F6AC38", 0.15), stroke_width=2.0, dashed=True,
        )
        self.objects["zone_charge"] = _WorkbenchObject(
            id="zone_charge", kind="rect", name="充电区", layer="zones",
            x=14.25, y=1.125, w=6.00, h=1.875,
            color=rgba_from_hex("#169674"), fill=rgba_from_hex("#45C79B", 0.14), stroke_width=2.0,
        )
        for sid, name, px, py in (
            ("st_a01", "A01", 250, 314),
            ("st_a02", "A02", 500, 314),
            ("st_a03", "A03", 750, 314),
            ("st_b01", "B01", 500, 500),
            ("st_b02", "B02", 500, 616),
        ):
            wx, wy = _to_world(px, py)
            self.objects[sid] = _WorkbenchObject(
                id=sid, kind="station", name=name, layer="stations",
                x=wx, y=wy, color=rgba_from_hex("#078B83"), stroke_width=2.0,
            )
        for pid, a, b in (
            ("p_1", "st_a01", "st_a02"),
            ("p_2", "st_a02", "st_a03"),
            ("p_3", "st_a02", "st_b01"),
            ("p_4", "st_b01", "st_b02"),
        ):
            self.objects[pid] = _WorkbenchObject(
                id=pid, kind="path", name=f"{self.objects[a].name} → {self.objects[b].name}",
                layer="paths", start_id=a, end_id=b, color=rgba_from_hex("#0D9488"), stroke_width=3.0,
            )
        self.selected_ids = ["zone_a"]
        self.sync_document_selection()

    def reset_demo_scene(self):
        self.push_undo_snapshot("重置演示场景")
        self.layer_visible = {"stations": True, "paths": True, "zones": True, "basemap": True}
        self.layer_locked = {"stations": False, "paths": False, "zones": False, "basemap": True}
        self.flag_eng = True
        self.flag_agv = True
        self.engSwitch.setChecked(True)
        self.agvSwitch.setChecked(True)
        self._load_demo_scene()
        self.set_tool("select")
        self.canvas.fit_view()
        self.show_toast("已恢复演示场景")

    # -------------------- state / history --------------------

    def _push_snapshot_dict(self, label: str, snapshot: Dict[str, _WorkbenchObject]):
        self._undo_stack.append((label, copy.deepcopy(snapshot), list(self.selected_ids)))
        self._redo_stack.clear()

    def push_undo_snapshot(self, label: str):
        self._push_snapshot_dict(label, self.objects)

    def undo(self) -> bool:
        if self.color_popover.is_open:
            self.color_popover.cancel()
            return True
        if self.canvas.cancel_active():
            return True
        if not self._undo_stack:
            return False
        label, snap, sel = self._undo_stack.pop()
        self._redo_stack.append((label, copy.deepcopy(self.objects), list(self.selected_ids)))
        self.objects = snap
        self.selected_ids = [i for i in sel if i in self.objects]
        self.refresh_ui()
        self.canvas.update()
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        label, snap, sel = self._redo_stack.pop()
        self._undo_stack.append((label, copy.deepcopy(self.objects), list(self.selected_ids)))
        self.objects = snap
        self.selected_ids = [i for i in sel if i in self.objects]
        self.refresh_ui()
        self.canvas.update()
        return True

    def is_layer_allowed(self, layer_id: str) -> bool:
        if layer_id in ("stations", "paths") and not self.flag_agv:
            return False
        return bool(self.layer_visible.get(layer_id, True))

    def is_layer_editable(self, layer_id: str) -> bool:
        return self.is_layer_allowed(layer_id) and not self.layer_locked.get(layer_id, False)

    def sync_document_selection(self):
        self.selected_ids = [
            oid for oid in dict.fromkeys(self.selected_ids)
            if oid in self.objects and self.is_layer_editable(self.objects[oid].layer)
        ]

    def set_tool(self, tool: str):
        if self.color_popover.is_open:
            self.color_popover.cancel()
        self.canvas.cancel_active()
        self.tool = tool
        if tool not in ("select", "pan"):
            self.selected_ids = []
        self.refresh_ui()
        self.canvas.update()

    def handle_escape(self) -> bool:
        if self.color_popover.is_open:
            self.color_popover.cancel()
            return True
        if self.canvas.cancel_active():
            return True
        if self.tool != "select":
            self.set_tool("select")
            return True
        if self.selected_ids:
            self.clear_selection()
            return True
        return False

    def clear_selection(self):
        self.selected_ids = []
        self.refresh_ui()
        self.canvas.update()

    def add_station(self, wx: float, wy: float, name: Optional[str] = None) -> str:
        self.push_undo_snapshot("添加站点")
        self._uid += 1
        sid = f"st_{self._uid}"
        self.objects[sid] = _WorkbenchObject(
            id=sid, kind="station", name=name or f"S{self._uid}", layer="stations",
            x=wx, y=wy, color=rgba_from_hex("#078B83"), stroke_width=2.0,
        )
        self.selected_ids = [sid]
        self.refresh_ui()
        self.canvas.update()
        return sid

    def add_path(self, start_id: str, end_id: str) -> Optional[str]:
        if start_id not in self.objects or end_id not in self.objects:
            return None
        self.push_undo_snapshot("添加路径")
        self._uid += 1
        pid = f"p_{self._uid}"
        a, b = self.objects[start_id], self.objects[end_id]
        self.objects[pid] = _WorkbenchObject(
            id=pid, kind="path", name=f"{a.name} → {b.name}", layer="paths",
            start_id=start_id, end_id=end_id, color=rgba_from_hex("#0D9488"), stroke_width=3.0,
        )
        self.selected_ids = [pid]
        self.refresh_ui()
        self.canvas.update()
        return pid

    def delete_selected(self, cascade: bool = False) -> bool:
        if not self.selected_ids:
            return False
        referencing = [
            o.id for o in self.objects.values()
            if o.kind == "path" and (o.start_id in self.selected_ids or o.end_id in self.selected_ids)
            and o.id not in self.selected_ids
        ]
        if referencing and not cascade:
            self.show_toast(f"请先删除与该站点相连的路径（{len(referencing)} 条）")
            return False
        self.push_undo_snapshot("删除对象")
        for rid in (referencing if cascade else []):
            self.objects.pop(rid, None)
        for sid in list(self.selected_ids):
            self.objects.pop(sid, None)
        self.selected_ids = []
        self.refresh_ui()
        self.canvas.update()
        return True

    def select_layer(self, layer_id: str):
        if layer_id == "basemap" or not self.is_layer_editable(layer_id):
            self.show_toast("该层已锁定或隐藏")
            return
        self.tool = "select"
        self.selected_ids = [o.id for o in self.objects.values() if o.layer == layer_id]
        self.refresh_ui()
        self.canvas.update()

    def toggle_layer_visible(self, layer_id: str):
        self.layer_visible[layer_id] = not self.layer_visible[layer_id]
        self.sync_document_selection()
        self.refresh_ui()
        self.canvas.update()

    def toggle_layer_locked(self, layer_id: str):
        if layer_id == "basemap":
            return
        self.layer_locked[layer_id] = not self.layer_locked[layer_id]
        self.sync_document_selection()
        self.refresh_ui()
        self.canvas.update()

    def _on_eng_toggled(self, checked: bool):
        self.flag_eng = bool(checked)
        self.refresh_ui()
        self.canvas.update()

    def _on_agv_toggled(self, checked: bool):
        self.flag_agv = bool(checked)
        if not self.flag_agv and self.tool in ("station", "path"):
            self.tool = "select"
        self.sync_document_selection()
        self.refresh_ui()
        self.canvas.update()

    def _set_flag(self, name: str, val: bool):
        setattr(self, f"flag_{name}", bool(val))
        self.canvas.update()

    # -------------------- property panel handlers --------------------

    def _on_geom_edited(self, key: str, value: float):
        if len(self.selected_ids) != 1:
            return
        obj = self.objects.get(self.selected_ids[0])
        if obj is None:
            return
        if key in ("w", "h") and value < 0.1:
            return
        self.push_undo_snapshot("修改位置尺寸")
        if key == "x":
            obj.x = value
        elif key == "y":
            obj.y = value
        elif key == "w":
            obj.w = value
        elif key == "h":
            obj.h = value
        self.refresh_ui()
        self.canvas.update()

    def _on_stroke_width_edited(self, val: float):
        if not self.selected_ids:
            return
        self.push_undo_snapshot("修改线宽")
        for sid in self.selected_ids:
            if sid in self.objects:
                self.objects[sid].stroke_width = float(val)
        self.canvas.update()

    def _on_alpha_spin_edited(self, val: float):
        if not self.selected_ids:
            return
        self.push_undo_snapshot("修改透明度")
        for sid in self.selected_ids:
            if sid in self.objects:
                r, g, b, _ = self.objects[sid].fill
                self.objects[sid].fill = (r, g, b, float(val) / 100.0)
        self.opacitySlider.blockSignals(True)
        self.opacitySlider.setValue(int(round(val)))
        self.opacitySlider.blockSignals(False)
        self.refresh_ui()
        self.canvas.update()

    def _on_opacity_slider_edited(self, val: int):
        if not self.selected_ids:
            return
        for sid in self.selected_ids:
            if sid in self.objects:
                r, g, b, _ = self.objects[sid].fill
                self.objects[sid].fill = (r, g, b, val / 100.0)
        self.alphaSpin.blockSignals(True)
        self.alphaSpin.setValue(float(val))
        self.alphaSpin.blockSignals(False)
        self.canvas.update()

    def _open_color_popover(self, field_name: str):
        if not self.selected_ids:
            return
        first = self.objects[self.selected_ids[0]]
        self._color_edit_backup = (copy.deepcopy(self.objects), field_name)
        rgba = first.fill if field_name == "fill" else first.color
        anchor = self.fillSwatch if field_name == "fill" else self.strokeSwatch
        self.color_popover.openFor(
            "填充颜色" if field_name == "fill" else "描边颜色",
            rgba,
            enable_alpha=(field_name == "fill"),
            anchor=anchor,
        )

    def _on_color_preview(self, rgba: tuple):
        if self._color_edit_backup is None:
            return
        _, field_name = self._color_edit_backup
        for sid in self.selected_ids:
            obj = self.objects.get(sid)
            if obj is None:
                continue
            if field_name == "fill":
                obj.fill = tuple(rgba)
            else:
                obj.color = tuple(rgba)
        self.canvas.update()

    def _on_color_commit(self, rgba: tuple):
        if self._color_edit_backup is None:
            return
        old_snap, field_name = self._color_edit_backup
        self._color_edit_backup = None
        changed = False
        for sid in self.selected_ids:
            old_obj = old_snap.get(sid)
            cur_obj = self.objects.get(sid)
            if old_obj is None or cur_obj is None:
                continue
            new_val = tuple(rgba)
            if field_name == "fill":
                cur_obj.fill = new_val
                if new_val != old_obj.fill:
                    changed = True
            else:
                cur_obj.color = new_val
                if new_val != old_obj.color:
                    changed = True
        if changed:
            self._push_snapshot_dict("修改颜色", old_snap)
        self.refresh_ui()
        self.canvas.update()

    def _on_color_cancel(self):
        if self._color_edit_backup is None:
            return
        old_snap, _ = self._color_edit_backup
        self._color_edit_backup = None
        self.objects = old_snap
        self.refresh_ui()
        self.canvas.update()

    def _on_bubble_action(self):
        if self.tool == "path":
            self.set_tool("select")
        else:
            self.canvas.finish_draft()

    # -------------------- SVG export --------------------

    def export_svg_string(self) -> str:
        """Generate standalone SVG reflecting currently visible layers."""
        W, H = 1000, 740
        sx = lambda wx: _ORIGIN_X + wx * _PX_PER_METER
        sy = lambda wy: _ORIGIN_Y - wy * _PX_PER_METER
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">']
        parts.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="#f8fafc"/>')
        if self.layer_visible["basemap"]:
            parts.append('<rect x="60" y="68" width="880" height="602" fill="#ffffff" stroke="#8392a6" stroke-width="4"/>')
        for lid in ("zones", "paths", "stations"):
            if not self.is_layer_allowed(lid):
                continue
            for o in self.objects.values():
                if o.layer != lid:
                    continue
                sc = rgba_to_hex(o.color)
                fc = rgba_to_hex(o.fill)
                if o.kind == "rect":
                    parts.append(
                        f'<rect x="{sx(o.x):.2f}" y="{sy(o.y + o.h):.2f}" width="{o.w * _PX_PER_METER:.2f}" '
                        f'height="{o.h * _PX_PER_METER:.2f}" stroke="{sc}" stroke-width="{o.stroke_width}" '
                        f'fill="{fc}" fill-opacity="{o.fill[3]:.3f}"/>'
                    )
                elif o.kind == "ellipse":
                    parts.append(
                        f'<ellipse cx="{sx(o.x + o.w/2):.2f}" cy="{sy(o.y + o.h/2):.2f}" '
                        f'rx="{o.w * _PX_PER_METER / 2:.2f}" ry="{o.h * _PX_PER_METER / 2:.2f}" '
                        f'stroke="{sc}" stroke-width="{o.stroke_width}" fill="{fc}" fill-opacity="{o.fill[3]:.3f}"/>'
                    )
                elif o.kind == "station":
                    parts.append(
                        f'<circle cx="{sx(o.x):.2f}" cy="{sy(o.y):.2f}" r="12" fill="#ffffff" stroke="{sc}" stroke-width="3"/>'
                        f'<text x="{sx(o.x):.2f}" y="{sy(o.y) - 20:.2f}" text-anchor="middle" font-size="13" fill="#126961">{html.escape(o.name)}</text>'
                    )
                elif o.kind == "path":
                    a, b = self.objects.get(o.start_id or ""), self.objects.get(o.end_id or "")
                    if a and b:
                        parts.append(
                            f'<line x1="{sx(a.x):.2f}" y1="{sy(a.y):.2f}" x2="{sx(b.x):.2f}" y2="{sy(b.y):.2f}" '
                            f'stroke="{sc}" stroke-width="{o.stroke_width}"/>'
                        )
                elif o.kind == "line" and o.pts:
                    pstr = " ".join(f"{sx(x):.2f},{sy(y):.2f}" for x, y in o.pts)
                    parts.append(f'<polyline points="{pstr}" fill="none" stroke="{sc}" stroke-width="{o.stroke_width}"/>')
                elif o.kind == "poly" and o.pts:
                    pstr = " ".join(f"{sx(x):.2f},{sy(y):.2f}" for x, y in o.pts)
                    parts.append(f'<polygon points="{pstr}" fill="{fc}" fill-opacity="{o.fill[3]:.3f}" stroke="{sc}" stroke-width="{o.stroke_width}"/>')
                elif o.kind == "point":
                    parts.append(f'<circle cx="{sx(o.x):.2f}" cy="{sy(o.y):.2f}" r="5" fill="{sc}"/>')
        parts.append("</svg>")
        return "\n".join(parts)

    def _on_export_svg_clicked(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出 SVG", "warehouse_layout.svg", "SVG (*.svg)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.export_svg_string())
        self.show_toast("已导出 SVG")

    # -------------------- UI refresh / overlays / theme --------------------

    def show_toast(self, message: str):
        self.noticeLabel.setText(message)
        self.noticeLabel.adjustSize()
        self.noticeLabel.setFixedHeight(32)
        self.noticeLabel.setFixedWidth(max(180, self.noticeLabel.width() + 28))
        self._position_overlays()
        self.noticeLabel.show()
        self.noticeLabel.raise_()
        self._notice_timer.start(2000)

    def _position_overlays(self):
        cw, ch = self.canvasHost.width(), self.canvasHost.height()
        self.zoomBar.adjustSize()
        self.zoomBar.move(max(12, cw - self.zoomBar.width() - 18), max(12, ch - self.zoomBar.height() - 16))
        if self.bubble.isVisible():
            self.bubble.adjustSize()
            self.bubble.move(max(12, (cw - self.bubble.width()) // 2), 34)
        if self.noticeLabel.isVisible():
            self.noticeLabel.move(max(12, (cw - self.noticeLabel.width()) // 2), max(12, ch - self.noticeLabel.height() - 22))

    def eventFilter(self, obj, event):
        if obj is self.canvasHost and event.type() == QEvent.Resize:
            self._position_overlays()
        return super().eventFilter(obj, event)

    def refresh_ui(self):
        for tid, btn in self.toolButtons.items():
            btn.setChecked(tid == self.tool)
        for w in self.agvToolWidgets:
            w.setVisible(self.flag_agv)
        self.undoBtn.setEnabled(bool(self._undo_stack))
        self.redoBtn.setEnabled(bool(self._redo_stack))
        self.zoomLabelBtn.setText(f"{int(round(self.canvas.zoom * 100))}%")
        self.modeStatusLabel.setText(next((lbl for tid, lbl, _, _ in _TOOL_SPECS if tid == self.tool), self.tool))
        self.hintStatusLabel.setText(_TOOL_HINTS.get(self.tool, ""))

        # Bubble
        if self.tool == "path":
            if self.canvas.draft_path_start and self.canvas.draft_path_start in self.objects:
                src = self.objects[self.canvas.draft_path_start].name
                dst = self.canvas.snap_target.name if self.canvas.snap_target else "选择终点"
                self.bubbleLabel.setText(f"绘制路径  起点 {src} → {dst}")
            else:
                self.bubbleLabel.setText("绘制路径  选择起点站")
            self.bubbleActionBtn.setText("取消 Esc")
            self.bubble.show()
        elif self.canvas.draft_pts:
            self.bubbleLabel.setText(f"已放置 {len(self.canvas.draft_pts)} 点")
            self.bubbleActionBtn.setText("完成 ↵")
            self.bubble.show()
        else:
            self.bubble.hide()
        self._position_overlays()

        # Properties panel
        sel = [self.objects[i] for i in self.selected_ids if i in self.objects]
        self.deleteBtn.setVisible(bool(sel))
        self.clearSelBtn.setVisible(bool(sel))
        if not sel:
            self.identityTitle.setText("未选择对象")
            self.identityBadge.setText("画布")
            self.geomGroup.hide()
            self.connLabel.hide()
            self.styleGroup.hide()
        elif len(sel) > 1:
            self.identityTitle.setText(f"已选 {len(sel)} 个对象")
            self.identityBadge.setText("多选")
            self.geomGroup.hide()
            self.connLabel.hide()
            self.styleGroup.show()
            same_stroke = len({rgba_to_hex(o.color) for o in sel}) == 1
            self.strokeSwatch.setColorState(sel[0].color, mixed=not same_stroke, dark=self.is_dark)
            self.fillRow.setVisible(all(o.kind in ("rect", "ellipse", "poly") for o in sel))
            self.opacitySliderRow.setVisible(self.fillRow.isVisible())
            if self.fillRow.isVisible():
                same_fill = len({rgba_to_hex(o.fill) for o in sel}) == 1
                self.fillSwatch.setColorState(sel[0].fill, mixed=not same_fill, dark=self.is_dark)
        else:
            o = sel[0]
            self.identityTitle.setText(o.name)
            self.identityBadge.setText(o.kind)
            self.styleGroup.show()
            self.strokeSwatch.setColorState(o.color, mixed=False, dark=self.is_dark)
            self.strokeWidthSpin.blockSignals(True)
            self.strokeWidthSpin.setValue(o.stroke_width)
            self.strokeWidthSpin.blockSignals(False)
            has_fill = o.kind in ("rect", "ellipse", "poly")
            self.fillRow.setVisible(has_fill)
            self.opacitySliderRow.setVisible(has_fill)
            if has_fill:
                self.fillSwatch.setColorState(o.fill, mixed=False, dark=self.is_dark)
                pct = int(round(o.fill[3] * 100))
                self.alphaSpin.blockSignals(True)
                self.alphaSpin.setValue(float(pct))
                self.alphaSpin.blockSignals(False)
                self.opacitySlider.blockSignals(True)
                self.opacitySlider.setValue(pct)
                self.opacitySlider.blockSignals(False)
            if o.kind in ("rect", "ellipse"):
                self.geomGroup.show()
                for sp, v in ((self.spinX, o.x), (self.spinY, o.y), (self.spinW, o.w), (self.spinH, o.h)):
                    sp.blockSignals(True)
                    sp.setValue(v)
                    sp.blockSignals(False)
                self.connLabel.hide()
            elif o.kind == "path":
                self.geomGroup.hide()
                a = self.objects.get(o.start_id or "")
                b = self.objects.get(o.end_id or "")
                if a and b:
                    dist_m = math.hypot(b.x - a.x, b.y - a.y)
                    self.connLabel.setText(f"起点 {a.name}  ·  终点 {b.name}\n长度 {_format_length(dist_m, self.display_unit)}")
                self.connLabel.show()
            else:
                self.geomGroup.hide()
                self.connLabel.hide()

        # Layers list
        for lid, (row, cntLbl, eyeBtn, lockBtn) in self.layerRows.items():
            if lid in ("stations", "paths"):
                row.setVisible(self.flag_agv)
            if lid != "basemap":
                cntLbl.setText(str(sum(1 for o in self.objects.values() if o.layer == lid)))
            eyeBtn.setIcon(FluentIcon.VIEW if self.layer_visible[lid] else FluentIcon.HIDE)
            lockBtn.setIcon(FluentIcon.PIN if self.layer_locked[lid] else FluentIcon.UNPIN)

    def _on_theme_changed(self):
        self.is_dark = isDarkTheme()
        self._apply_theme()
        self.refresh_ui()
        self.canvas.update()

    def _apply_theme(self):
        pal = _theme_palette(self.is_dark)
        self.setStyleSheet(
            f"DrawingViewWorkbench {{ background: {pal['bg']}; color: {pal['ink']}; }}"
            f"QFrame {{ background: {pal['panel']}; color: {pal['ink']}; }}"
        )
        self.header.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-bottom: 1px solid {pal['border']}; }}")
        self.toolRail.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-right: 1px solid {pal['border']}; }}")
        self.sidePanel.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-left: 1px solid {pal['border']}; }}")
        self.propsSection.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-bottom: 1px solid {pal['border']}; }}")
        self.layersSection.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border: 0; }}")
        self.footer.setStyleSheet(f"QFrame {{ background: {pal['panel']}; border-top: 1px solid {pal['border']}; }}")
        self.zoomBar.setStyleSheet(f"QFrame {{ background: {pal['float_bg']}; border: 1px solid {pal['border']}; border-radius: 8px; }}")
        self.bubble.setStyleSheet(f"QFrame {{ background: {pal['float_bg']}; border: 1px solid {pal['border']}; border-radius: 8px; }}")
        self.noticeLabel.setStyleSheet(
            f"QLabel {{ background: {pal['notice_bg']}; color: #ffffff; border-radius: 7px; padding: 4px 14px; font-size: 12px; }}"
        )
        self.color_popover.applyTheme(self.is_dark)

    def shutdown(self):
        """Idempotent cleanup of theme listener, timers, and embedded host canvas."""
        if self._is_shutdown:
            return
        self._is_shutdown = True
        try:
            qconfig.themeChangedFinished.disconnect(self._on_theme_changed)
        except Exception:
            pass
        try:
            self._notice_timer.stop()
        except Exception:
            pass
        if self._host_widget is not None:
            try:
                self._host_widget.shutdown()
                self._host_widget.deleteLater()
            except Exception:
                pass
            self._host_widget = None
