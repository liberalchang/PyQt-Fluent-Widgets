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

# Prototype layout reference: 40 px == 1 m, origin (60, 670)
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

_ZONE_PRESETS: Dict[str, Tuple[str, str, str, float]] = {
    # key -> (display_label, border_hex, fill_hex, fill_alpha)
    "zone": ("功能区", "#2372EA", "#468CFF", 0.18),
    "staging": ("备货区", "#2372EA", "#468CFF", 0.18),
    "slot": ("库位", "#6C56D9", "#A085ED", 0.20),
    "review": ("复核区", "#D58924", "#F6AC38", 0.15),
    "charge": ("充电区", "#169674", "#45C79B", 0.14),
}


def _make_zone_icon(color: QColor, size: int = 20) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    fill = QColor(color)
    fill.setAlpha(46)
    pen = QPen(color, 1.6, Qt.DashLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(fill)
    p.drawRoundedRect(QRectF(2.5, 3.5, size - 5.0, size - 7.0), 3.0, 3.0)
    # Small corner anchor dots emphasize zone boundary
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    for cx, cy in ((2.5, 3.5), (size - 2.5, 3.5), (2.5, size - 3.5), (size - 2.5, size - 3.5)):
        p.drawEllipse(QPointF(cx, cy), 1.4, 1.4)
    p.end()
    return QIcon(pm)


class _ZoneIcon:
    """Theme-aware icon descriptor matching FluentIcon/DrawIcon `.icon(color=...)`."""

    def icon(self, color=None) -> QIcon:
        return _make_zone_icon(QColor(color) if color is not None else QColor("#2372EA"), 20)


_TOOL_SPECS = [
    ("select", "选择", "V", InteractionMode.MOVE, DrawIcon.MOVE),
    ("pan", "平移", "H", InteractionMode.DEFAULT, DrawIcon.CURSOR),
    ("---", "", "", None, None),
    ("zone", "功能区域", "Z", InteractionMode.DRAW_RECTANGLE, _ZoneIcon()),
    ("station", "站点", "S", InteractionMode.DRAW_STATION, FluentIcon.PIN),
    ("path", "路径", "A", InteractionMode.DRAW_PATH, FluentIcon.SHARE),
    ("---", "", "", None, None),
    ("rect", "矩形", "R", InteractionMode.DRAW_RECTANGLE, DrawIcon.RECTANGLE),
    ("poly", "多边形", "G", InteractionMode.DRAW_POLYGON, DrawIcon.POLYGON),
    ("line", "折线", "L", InteractionMode.DRAW_LINE, DrawIcon.LINE),
    ("ellipse", "椭圆", "O", InteractionMode.DRAW_ELLIPSE, DrawIcon.ELLIPSE),
    ("bezier", "曲线", "B", InteractionMode.DRAW_BEZIER, DrawIcon.CURVE),
    ("point", "点", "P", InteractionMode.DRAW_POINT, DrawIcon.POINT),
]

_MODE_TO_TOOL = {
    mode: tid for tid, _, _, mode, _ in _TOOL_SPECS if mode is not None and tid != "zone"
}

_TOOL_HINTS = {
    "select": "拖动移动 · 框选左→右包含/右→左相交 · Ctrl 多选 · 空格平移 · Esc 取消",
    "pan": "拖动平移画布，滚轮缩放",
    "point": "单击在「功能区域」层放置点",
    "line": "单击在「功能区域」层添加折线顶点，Enter/双击完成，Backspace/Ctrl+Z 撤回一点",
    "bezier": "单击在「功能区域」层添加曲线控制点，Enter/双击完成",
    "rect": "拖动在「功能区域」层绘制矩形，或在上方输入精确宽高后创建",
    "ellipse": "拖动在「功能区域」层绘制椭圆，Esc 取消",
    "poly": "单击在「功能区域」层添加多边形顶点，Enter/双击闭合",
    "zone": "在「功能区域」层绘制功能区（上方可切换矩形/多边形及备货区/库位/复核区/充电区预设）",
    "station": "单击在「站点」层放置站点",
    "path": "单击起点（已有站自动吸附，空白处自动建站），再单击或输入长度/角度确定终点（写入「路径」层，Esc 取消）",
}

_KIND_LABELS = {
    "rectangle": "矩形",
    "circle": "椭圆/圆",
    "ellipse": "椭圆",
    "line": "折线",
    "polygon": "多边形",
    "bezier": "贝塞尔曲线",
    "point": "点",
    "markers": "标记点",
    "arc": "圆弧",
    "station": "站点",
    "path": "路径",
    "image": "底图",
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
    return ((px - _ORIGIN_X) / _PX_PER_METER, (_ORIGIN_Y - py) / _PX_PER_METER)


def _make_brand_icon(size: int = 24) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 32.0
    p.scale(s, s)
    p.setPen(Qt.NoPen)
    top = QPainterPath()
    top.moveTo(2, 8); top.lineTo(16, 1); top.lineTo(30, 8); top.lineTo(16, 15); top.closeSubpath()
    p.fillPath(top, QColor("#1665dc"))
    left = QPainterPath()
    left.moveTo(2, 11); left.lineTo(14.5, 17.4); left.lineTo(14.5, 31); left.lineTo(2, 24); left.closeSubpath()
    p.fillPath(left, QColor("#75b9ff"))
    right = QPainterPath()
    right.moveTo(30, 11); right.lineTo(17.5, 17.4); right.lineTo(17.5, 31); right.lineTo(30, 24); right.closeSubpath()
    p.fillPath(right, QColor("#124bb0"))
    inner = QPainterPath()
    inner.moveTo(16, 5); inner.lineTo(22.5, 8); inner.lineTo(16, 11.2); inner.lineTo(9.5, 8); inner.closeSubpath()
    p.fillPath(inner, QColor("#ffffff"))
    p.end()
    return QIcon(pm)


def _make_lock_icon(locked: bool, color: str = "#627185", size: int = 16) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(QRectF(3.5, 7.5, 9.0, 6.5), 1.8, 1.8)
    if locked:
        p.drawArc(QRectF(5.0, 2.5, 6.0, 9.0), 0, 180 * 16)
    else:
        p.drawArc(QRectF(6.5, 2.0, 6.0, 9.0), 30 * 16, 150 * 16)
    p.setBrush(QColor(color))
    p.drawEllipse(QPointF(8.0, 10.8), 1.0, 1.0)
    p.end()
    return QIcon(pm)


class _ToolRailButton(QWidget):
    """Vertical icon-above-label tool button matching prototype-v1 left rail."""

    clicked = Signal()

    def __init__(self, icon, label: str, parent=None):
        super().__init__(parent)
        self._icon = icon
        self._label = label
        self._checked = False
        self._hovered = False
        self._dark = isDarkTheme()
        self.setFixedSize(62, 46)
        self.setCursor(Qt.PointingHandCursor)

    def setChecked(self, checked: bool):
        if self._checked != bool(checked):
            self._checked = bool(checked)
            self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setDark(self, dark: bool):
        self._dark = bool(dark)
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        pal = _theme_palette(self._dark)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 1, -2, -1)
        if self._checked:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(pal["accent_soft"]))
            p.drawRoundedRect(r, 7, 7)
        elif self._hovered:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(pal["hover"]))
            p.drawRoundedRect(r, 7, 7)

        fg = QColor(pal["accent"] if self._checked else pal["ink"])
        if self._icon is not None:
            ic = self._icon.icon(color=fg) if hasattr(self._icon, "icon") else self._icon
            if hasattr(ic, "paint"):
                ic.paint(p, (self.width() - 20) // 2, 5, 20, 20)
        f = p.font()
        f.setPointSize(8)
        f.setBold(self._checked)
        p.setFont(f)
        p.setPen(fg)
        p.drawText(QRectF(0, 26, self.width(), 20), Qt.AlignHCenter | Qt.AlignVCenter, self._label)


class _ColorSwatchButton(QWidget):
    """Clickable color swatch with checkerboard alpha preview and HEX label."""

    clicked = Signal()

    def __init__(self, rgba=(0.14, 0.45, 0.92, 1.0), mixed: bool = False, parent=None):
        super().__init__(parent)
        self._rgba = normalize_legacy_color(rgba)
        self._mixed = mixed
        self._dark = isDarkTheme()
        self.setFixedHeight(32)
        self.setMinimumHeight(32)
        self.setMinimumWidth(96)
        self.setCursor(Qt.PointingHandCursor)

    def setColorState(self, rgba, mixed: bool = False, dark: bool = False):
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

        sw = QRectF(7, 7, 18, 18)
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
        p.drawText(QRectF(32, 0, self.width() - 50, self.height()), Qt.AlignVCenter | Qt.AlignLeft, label)
        p.setPen(QColor(pal["sub"]))
        p.drawText(QRectF(self.width() - 20, 0, 16, self.height()), Qt.AlignCenter, "▾")


class _CheckerboardPreview(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rgba = (0.14, 0.45, 0.92, 0.2)
        self.setFixedHeight(54)

    def setRgba(self, rgba):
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

    previewChanged = Signal(tuple)
    committed = Signal(tuple)
    cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(272)
        self._orig_rgba = (0.14, 0.45, 0.92, 1.0)
        self._current_rgba = self._orig_rgba
        self._enable_alpha = True
        self._dirty = False
        self._rgb_dirty = False
        self._alpha_dirty = False
        self.last_dirty = False
        self.last_rgb_dirty = False
        self.last_alpha_dirty = False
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

    @property
    def is_open(self) -> bool:
        return self._is_open or self.isVisible()

    def openFor(self, title: str, rgba, enable_alpha: bool, anchor: QWidget):
        self.titleLabel.setText(title)
        self._orig_rgba = normalize_legacy_color(rgba)
        self._current_rgba = self._orig_rgba
        self._enable_alpha = enable_alpha
        self._dirty = False
        self._rgb_dirty = False
        self._alpha_dirty = False
        self.last_dirty = False
        self.last_rgb_dirty = False
        self.last_alpha_dirty = False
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
            self._rgb_dirty = True
            self.previewBox.setRgba(self._current_rgba)
            self.previewChanged.emit(self._current_rgba)
        else:
            self.okBtn.setEnabled(False)

    def _on_alpha_changed(self, value: int):
        self.alphaLabel.setText(f"{value}%")
        r, g, b, _ = self._current_rgba
        self._current_rgba = (r, g, b, value / 100.0)
        self._dirty = True
        self._alpha_dirty = True
        self.previewBox.setRgba(self._current_rgba)
        self.previewChanged.emit(self._current_rgba)

    def accept(self):
        self._is_open = False
        self.last_dirty = self._dirty
        self.last_rgb_dirty = self._rgb_dirty
        self.last_alpha_dirty = self._alpha_dirty
        self.hide()
        if not self._dirty:
            self.committed.emit(self._orig_rgba)
            return
        self.committed.emit(self._current_rgba)

    def cancel(self):
        if self._is_open or self.isVisible():
            self._is_open = False
            self.hide()
            self.cancelled.emit()


def _is_zone_entity(ent: EntityRecord) -> bool:
    if ent.id in ("zone_a", "zone_review", "zone_charge"):
        return True
    ud = getattr(ent.data, "userData", None)
    return isinstance(ud, dict) and ud.get("role") == "zone"


def _entity_badge_label(ent: EntityRecord) -> str:
    ud = getattr(ent.data, "userData", None)
    if isinstance(ud, dict) and ud.get("role") == "zone":
        zt = ud.get("zoneType")
        if zt in _ZONE_PRESETS:
            return _ZONE_PRESETS[zt][0]
        return "功能区域"
    if ent.id in ("zone_a", "zone_review", "zone_charge"):
        return "功能区域"
    return _KIND_LABELS.get(ent.kind, _KIND_LABELS.get(ent.data.type_name, ent.kind))


def _compute_path_arrow_segments(
    s1: Tuple[float, float],
    s2: Tuple[float, float],
    direction: str = PATH_DIRECTION_FORWARD,
    head_len: float = 8.0,
    head_half_w: float = 5.0,
) -> List[Tuple[Tuple[float, float], Tuple[float, float], Tuple[float, float]]]:
    """Return screen-space chevron triangles ``(wing1, tip, wing2)`` for a path direction."""
    x1, y1 = float(s1[0]), float(s1[1])
    x2, y2 = float(s2[0]), float(s2[1])
    dx, dy = x2 - x1, y2 - y1
    seg_len = math.hypot(dx, dy)
    if seg_len < 1e-3:
        return []
    ux, uy = dx / seg_len, dy / seg_len
    px, py = -uy, ux

    def _chevron(cx: float, cy: float, sign: float) -> Tuple[Tuple[float, float], Tuple[float, float], Tuple[float, float]]:
        dux, duy = ux * sign, uy * sign
        tip = (cx + dux * (head_len * 0.4), cy + duy * (head_len * 0.4))
        base_x = cx - dux * (head_len * 0.6)
        base_y = cy - duy * (head_len * 0.6)
        w1 = (base_x + px * head_half_w, base_y + py * head_half_w)
        w2 = (base_x - px * head_half_w, base_y - py * head_half_w)
        return (w1, tip, w2)

    mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
    if direction == PATH_DIRECTION_REVERSE:
        return [_chevron(mx, my, -1.0)]
    if direction == PATH_DIRECTION_BIDIRECTIONAL:
        offset = min(max(7.0, seg_len * 0.14), 16.0)
        return [
            _chevron(mx - ux * offset, my - uy * offset, -1.0),
            _chevron(mx + ux * offset, my + uy * offset, 1.0),
        ]
    return [_chevron(mx, my, 1.0)]


class _WorkbenchOverlayWidget(QWidget):
    """Read-only passive overlay painted over InteractiveDrawingWidget.

    Reads ONLY from ``DrawingDocument``, ``CoordinateSystem``, and
    ``InteractionManager``. Holds zero mutable document state or undo stacks.
    """

    def __init__(self, workbench: "DrawingViewWorkbench", parent=None):
        super().__init__(parent)
        self.wb = workbench
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self._dot_cache_key: Optional[tuple] = None
        self._dot_cache_pixmap: Optional[QPixmap] = None

    def _draw_cached_dot_grid(self, p: QPainter, cs, W: int, H: int, step: float, color_hex: str) -> None:
        x0, y_max = cs.screenToWorld(0, 0)
        x_max, y0 = cs.screenToWorld(W, H)
        key = (W, H, round(x0, 6), round(y0, 6), round(x_max, 6), round(y_max, 6), step, color_hex, self.wb.is_dark)
        if key != self._dot_cache_key or self._dot_cache_pixmap is None:
            pm = QPixmap(W, H)
            pm.fill(Qt.transparent)
            dp = QPainter(pm)
            dp.setRenderHint(QPainter.Antialiasing, False)
            gx0 = math.floor(x0 / step) * step
            gy0 = math.floor(y0 / step) * step
            xs_w = np.arange(gx0, x_max + step * 0.5, step, dtype=np.float64)
            ys_w = np.arange(gy0, y_max + step * 0.5, step, dtype=np.float64)
            if len(xs_w) > 0 and len(ys_w) > 0:
                px_per_m_x = (W / max(1e-9, x_max - x0))
                px_per_m_y = (H / max(1e-9, y_max - y0))
                sx_arr = (xs_w - x0) * px_per_m_x
                sy_arr = (y_max - ys_w) * px_per_m_y
                sx_arr = sx_arr[(sx_arr > 22.0) & (sx_arr < W)]
                sy_arr = sy_arr[(sy_arr > 22.0) & (sy_arr < H)]
                if len(sx_arr) > 0 and len(sy_arr) > 0:
                    dp.setPen(QPen(QColor(color_hex), 2.0, Qt.SolidLine, Qt.RoundCap))
                    pts = [QPointF(float(sx), float(sy)) for sx in sx_arr for sy in sy_arr]
                    dp.drawPoints(pts)
            dp.end()
            self._dot_cache_key = key
            self._dot_cache_pixmap = pm
        p.drawPixmap(0, 0, self._dot_cache_pixmap)

    def paintEvent(self, event):
        cv = self.wb.drawingWidget.canvas
        if cv is None:
            return
        cs = cv.coordinate_system
        if not cs.is_transform_valid():
            return
        pal = _theme_palette(self.wb.is_dark)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()

        # Subtle dot grid (cached QPixmap + vectorized drawPoints: ~50x faster than per-dot drawEllipse)
        if self.wb.show_dot_grid:
            px_per_m = max(1e-6, cs.distanceWorldToScreen(1.0))
            step = 2.0 if px_per_m < 14 else (1.0 if px_per_m < 28 else 0.5)
            self._draw_cached_dot_grid(p, cs, W, H, step, pal["grid_dot"])

        # Basemap architectural details (read-only overlay: only when demo basemap entities exist)
        doc = cv.document
        bm_lyr = doc.layers.get("basemap")
        if bm_lyr is not None and bm_lyr.visible and "bm_walls" in doc.entities:
            p.setPen(QPen(QColor(pal["aisle"]), 1.0))
            for j in range(3):
                rx_m = 1.65 + j * 6.575
                lbl_pt = cs.worldToScreen(rx_m + 2.75, 14.0)
                f = p.font(); f.setPointSize(9); f.setBold(True); p.setFont(f)
                p.setPen(QColor(pal["sub"]))
                p.drawText(QRectF(lbl_pt[0] - 48, lbl_pt[1] - 10, 96, 20), Qt.AlignCenter, f"货架区 0{j + 1}")
                p.setPen(QPen(QColor(pal["aisle"]), 0.9))
                for k in range(2):
                    ry_m = 12.3 - k * 1.375
                    for i in range(5):
                        bx = rx_m + 0.1 + i * 1.075
                        bt = cs.worldToScreen(bx, ry_m + 0.975)
                        bb = cs.worldToScreen(bx + 1.0, ry_m + 0.1)
                        rc = QRectF(bt[0], bt[1], bb[0] - bt[0], bb[1] - bt[1])
                        p.drawRect(rc)
                        p.drawLine(rc.topLeft(), rc.bottomRight())
                        p.drawLine(rc.topRight(), rc.bottomLeft())
            # Door swing arcs + pillars
            d1 = cs.worldToScreen(8.375, 0.0)
            d2 = cs.worldToScreen(13.625, 0.0)
            arc_r = abs(cs.worldToScreen(10.375, 0.0)[0] - d1[0])
            p.setPen(QPen(QColor(pal["aisle"]), 1.2))
            p.drawArc(QRectF(d1[0] - arc_r, d1[1] - arc_r, arc_r * 2, arc_r * 2), 0, 90 * 16)
            p.drawArc(QRectF(d2[0] - arc_r, d2[1] - arc_r, arc_r * 2, arc_r * 2), 90 * 16, 90 * 16)
            p.setPen(QPen(QColor(pal["aisle"]), 1.2, Qt.DashLine))
            p.drawLine(QPointF(*d1), QPointF(*d2))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(pal["wall"]))
            for px_m in (0.0, 8.0, 14.0, 22.0):
                for py_m in (0.0, 15.05):
                    sp = cs.worldToScreen(px_m, py_m)
                    p.drawRect(QRectF(sp[0] - 4, sp[1] - 4, 8, 8))

        # Labels & arrows for real document entities
        for ent in doc.ordered_entities(include_hidden=False):
            lyr = doc.layers.get(ent.layer_id)
            if lyr is None or not lyr.visible:
                continue
            d = ent.data
            if ent.kind == "station" and isinstance(d, PointData):
                sx, sy = cs.worldToScreen(d.x, d.y)
                f = p.font()
                f.setPointSize(9)
                f.setBold(True)
                p.setFont(f)
                p.setPen(QColor("#14b8a6" if self.wb.is_dark else "#126961"))
                # Keep B01/B02 off the vertical path line (matching prototype-v1)
                if d.name in ("B01", "B02"):
                    p.drawText(QRectF(sx + 10, sy - 8, 42, 16), Qt.AlignLeft | Qt.AlignVCenter, d.name)
                else:
                    p.drawText(QRectF(sx - 30, sy - 27, 60, 16), Qt.AlignCenter, d.name)
            elif ent.kind == "path" and isinstance(d, LineData) and len(d.points) >= 2:
                s1 = cs.worldToScreen(float(d.points[0][0]), float(d.points[0][1]))
                s2 = cs.worldToScreen(float(d.points[-1][0]), float(d.points[-1][1]))
                pdir = get_path_direction(doc, ent.id) or PATH_DIRECTION_FORWARD
                arrows = _compute_path_arrow_segments(s1, s2, direction=pdir)
                if arrows:
                    p.setPen(QPen(rgba_to_qcolor(d.style.lineColor), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                    for w1, tip, w2 in arrows:
                        p.drawLine(QPointF(*w1), QPointF(*tip))
                        p.drawLine(QPointF(*w2), QPointF(*tip))
            elif _is_zone_entity(ent):
                if isinstance(d, RectangleData):
                    tl = cs.worldToScreen(d.pos[0], d.pos[1] + d.size[1])
                    br = cs.worldToScreen(d.pos[0] + d.size[0], d.pos[1])
                    rc = QRectF(tl[0], tl[1], br[0] - tl[0], br[1] - tl[1])
                    if rc.width() > 48:
                        f = p.font()
                        f.setPointSize(9)
                        f.setBold(True)
                        p.setFont(f)
                        p.setPen(rgba_to_qcolor(d.style.borderColor))
                        p.drawText(rc, Qt.AlignCenter, d.name)
                elif isinstance(d, PolygonData) and len(d.vertices) >= 3:
                    verts = np.asarray(d.vertices, dtype=float)
                    cx_w = float(np.mean(verts[:, 0]))
                    cy_w = float(np.mean(verts[:, 1]))
                    sx_c, sy_c = cs.worldToScreen(cx_w, cy_w)
                    f = p.font()
                    f.setPointSize(9)
                    f.setBold(True)
                    p.setFont(f)
                    p.setPen(rgba_to_qcolor(d.style.borderColor))
                    p.drawText(QRectF(sx_c - 60, sy_c - 12, 120, 24), Qt.AlignCenter, d.name)

        # Empty-canvas guide (non-blocking; wraps cleanly in narrow embedded Gallery panes)
        if not doc.entities:
            hint_text = "空白画布 · 从左侧选择「功能区域(Z)」、「站点(S)」、「路径(A)」或基础图形开始绘制"
            f = p.font()
            f.setPointSize(10)
            p.setFont(f)
            fm = p.fontMetrics()
            max_text_w = max(180, W - 76)
            br_text = fm.boundingRect(QRectF(0, 0, max_text_w, 120).toRect(), Qt.AlignCenter | Qt.TextWordWrap, hint_text)
            pill_w = min(W - 36, max(160, br_text.width() + 36))
            pill_h = max(40, br_text.height() + 20)
            pill = QRectF((W - pill_w) * 0.5, (H - pill_h) * 0.5, pill_w, pill_h)
            p.setPen(QPen(QColor(pal["border"]), 1.0))
            bg = QColor(pal["float_bg"])
            bg.setAlpha(228)
            p.setBrush(bg)
            p.drawRoundedRect(pill, 10, 10)
            p.setPen(QColor(pal["sub"]))
            p.drawText(pill.adjusted(14, 6, -14, -6), Qt.AlignCenter | Qt.TextWordWrap, hint_text)

        # Draft auto-station start marker for DRAW_PATH before second click commits
        im = cv.interaction_manager
        if im.getMode() == InteractionMode.DRAW_PATH and im._points and im.path_start_station_id is None:
            sx, sy = cs.worldToScreen(*im._points[0])
            p.setPen(QPen(QColor("#0d9488"), 1.8, Qt.DashLine))
            p.setBrush(QColor(255, 255, 255, 220) if not self.wb.is_dark else QColor(30, 41, 59, 220))
            p.drawEllipse(QPointF(sx, sy), 9, 9)
            f = p.font(); f.setPointSize(8); p.setFont(f)
            p.setPen(QColor("#0d9488" if not self.wb.is_dark else "#5eead4"))
            p.drawText(QRectF(sx - 28, sy - 26, 56, 15), Qt.AlignCenter, "新起点")

        # Snap badge & path distance pill
        snap = im.active_snap
        if snap is not None and im.getSnapEnabled():
            sx, sy = cs.worldToScreen(*snap.world_pos)
            p.setPen(QPen(QColor("#176be9"), 2.0))
            p.setBrush(QColor(24, 105, 255, 36))
            p.drawEllipse(QPointF(sx, sy), 14, 14)
            badge = QRectF(sx + 16, sy - 13, 120, 26)
            p.setPen(QPen(QColor("#b3cffa"), 1.0))
            p.setBrush(QColor(pal["float_bg"]))
            p.drawRoundedRect(badge, 6, 6)
            p.setPen(QColor("#1b63d4" if not self.wb.is_dark else "#93c5fd"))
            f = p.font(); f.setPointSize(8); p.setFont(f)
            p.drawText(badge, Qt.AlignCenter, snap.label or snap.source)

        # Selection dimension pill (engineering helper)
        sel = self.wb.drawingWidget.getSelectedPrimitives()
        if self.wb.flag_eng and len(sel) == 1:
            ent = doc.entities.get(sel[0])
            if ent is not None and isinstance(ent.data, RectangleData):
                d = ent.data
                tl = cs.worldToScreen(d.pos[0], d.pos[1] + d.size[1])
                br = cs.worldToScreen(d.pos[0] + d.size[0], d.pos[1])
                pill = QRectF((tl[0] + br[0]) * 0.5 - 64, br[1] + 8, 128, 22)
                p.setPen(QPen(QColor("#c3daff"), 1.0))
                p.setBrush(QColor("#e5efff" if not self.wb.is_dark else "#1e3a5f"))
                p.drawRoundedRect(pill, 5, 5)
                p.setPen(QColor("#195ac0" if not self.wb.is_dark else "#93c5fd"))
                f = p.font(); f.setPointSize(8); p.setFont(f)
                w_txt = format_length(d.size[0], doc.unit, self.wb.display_unit)
                h_txt = format_length(d.size[1], doc.unit, self.wb.display_unit)
                p.drawText(pill, Qt.AlignCenter, f"{w_txt} × {h_txt}")

        # Rulers (engineering helper)
        if self.wb.flag_eng:
            p.fillRect(0, 0, W, 22, QColor(pal["panel"]))
            p.fillRect(0, 0, 22, H, QColor(pal["panel"]))
            p.setPen(QPen(QColor(pal["border"]), 1.0))
            p.drawLine(22, 0, 22, H)
            p.drawLine(0, 22, W, 22)
            f = p.font(); f.setPointSize(7); p.setFont(f)
            x0, y_max = cs.screenToWorld(0, 0)
            x_max, y0 = cs.screenToWorld(W, H)
            px_per_m = max(1e-6, cs.distanceWorldToScreen(1.0))
            step = 5 if px_per_m < 14 else (2 if px_per_m < 28 else 1)
            gx = math.floor(x0 / step) * step
            while gx <= x_max:
                sx, _ = cs.worldToScreen(gx, 0.0)
                if 28 < sx < W:
                    p.setPen(QPen(QColor(pal["muted"]), 1.0))
                    p.drawLine(QPointF(sx, 21), QPointF(sx, 15))
                    p.drawText(QRectF(sx - 14, 1, 28, 13), Qt.AlignCenter, f"{gx:.0f}")
                gx += step
            gy = math.floor(y0 / step) * step
            while gy <= y_max:
                _, sy = cs.worldToScreen(0.0, gy)
                if 28 < sy < H:
                    p.setPen(QPen(QColor(pal["muted"]), 1.0))
                    p.drawLine(QPointF(21, sy), QPointF(15, sy))
                    p.drawText(QRectF(1, sy - 7, 16, 14), Qt.AlignCenter, f"{gy:.0f}")
                gy += step
            p.drawText(QRectF(1, 1, 20, 20), Qt.AlignCenter, self.wb.display_unit)

        # Bottom-left X/Y axis triad
        ax, ay = 48.0, H - 28.0
        p.setPen(QPen(QColor("#d16c6c"), 1.6))
        p.drawLine(QPointF(ax, ay), QPointF(ax + 24, ay))
        p.setPen(QPen(QColor("#339885"), 1.6))
        p.drawLine(QPointF(ax, ay), QPointF(ax, ay - 24))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#74869e"))
        p.drawEllipse(QPointF(ax, ay), 2.5, 2.5)
        f = p.font(); f.setPointSize(8); p.setFont(f)
        p.setPen(QColor("#c85151"))
        p.drawText(QPointF(ax + 28, ay + 4), "X")
        p.setPen(QColor("#278679"))
        p.drawText(QPointF(ax - 4, ay - 28), "Y")


class DrawingViewWorkbench(QWidget):
    """Prototype-v1 native Fluent + Vispy DrawingView Workbench ('一号仓库布局')."""

    def __init__(self, parent=None, *, blank: bool = False):
        super().__init__(parent)
        self.setObjectName("drawingViewWorkbench")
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
        self.docTitleLabel = CaptionLabel("一号仓库布局", self._headerInner)
        hl.addWidget(self.brandLabel)
        hl.addWidget(self._vsep(self._headerInner))
        hl.addWidget(self.docTitleLabel)
        hl.addWidget(self._vsep(self._headerInner))

        self.undoBtn = ToolButton(FluentIcon.RETURN, self._headerInner)
        self.undoBtn.setToolTip("撤销 Ctrl+Z")
        self.redoBtn = ToolButton(FluentIcon.SYNC, self._headerInner)
        self.redoBtn.setToolTip("重做 Ctrl+Y")
        self.blankBtn = PushButton(FluentIcon.DOCUMENT, "空白", self._headerInner)
        self.blankBtn.setToolTip("新建空白画布（清空全部示例对象，保留四语义图层从零绘制）")
        self.resetBtn = ToolButton(FluentIcon.HISTORY, self._headerInner)
        self.resetBtn.setToolTip("恢复一号仓库示例场景")
        hl.addWidget(self.undoBtn)
        hl.addWidget(self.redoBtn)
        hl.addWidget(self.blankBtn)
        hl.addWidget(self.resetBtn)
        hl.addStretch(1)

        hl.addWidget(CaptionLabel("单位", self._headerInner))
        self.unitCombo = QComboBox(self._headerInner)
        self.unitCombo.addItems(["m", "mm"])
        self.unitCombo.setFixedWidth(66)
        hl.addWidget(self.unitCombo)

        hl.addWidget(CaptionLabel("工程辅助", self._headerInner))
        self.engSwitch = SwitchButton(self._headerInner)
        self.engSwitch.setChecked(True)
        self.engSwitch.setOnText("")
        self.engSwitch.setOffText("")
        hl.addWidget(self.engSwitch)

        hl.addWidget(CaptionLabel("地图标注", self._headerInner))
        self.agvSwitch = SwitchButton(self._headerInner)
        self.agvSwitch.setChecked(True)
        self.agvSwitch.setOnText("")
        self.agvSwitch.setOffText("")
        hl.addWidget(self.agvSwitch)

        hl.addWidget(self._vsep(self._headerInner))
        self.logToggleBtn = PushButton("记录", self._headerInner)
        self.logToggleBtn.setCheckable(True)
        self.logToggleBtn.setToolTip("显示/隐藏交互记录 (§9.2)")
        hl.addWidget(self.logToggleBtn)
        self.exportSvgBtn = PrimaryPushButton(FluentIcon.DOWNLOAD, "导出 SVG", self._headerInner)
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
        for tid, label, key, _mode, icon in _TOOL_SPECS:
            if tid == "---":
                sep = QFrame(self._toolRailInner)
                sep.setFrameShape(QFrame.HLine)
                sep.setFixedHeight(1)
                tl.addWidget(sep)
                continue
            btn = _ToolRailButton(icon, label, self._toolRailInner)
            if tid == "zone":
                btn.setToolTip(f"{label} ({key}) — 在「功能区域」图层绘制矩形或多边形区域（功能区、备货区、库位、复核区、充电区）")
            elif tid in ("point", "line", "bezier", "rect", "ellipse", "poly"):
                btn.setToolTip(f"{label} ({key}) — 写入「功能区域」图层")
            elif tid == "station":
                btn.setToolTip(f"{label} ({key}) — 写入「站点」图层")
            elif tid == "path":
                btn.setToolTip(f"{label} ({key}) — 写入「路径」图层")
            else:
                btn.setToolTip(f"{label} ({key})")
            btn.clicked.connect(lambda t=tid: self.set_tool(t))
            tl.addWidget(btn)
            self.toolButtons[tid] = btn
            if tid in ("station", "path"):
                self.agvToolWidgets.append(btn)
        tl.addStretch(1)
        self.helpBtn = _ToolRailButton(FluentIcon.INFO, "帮助", self._toolRailInner)
        self.helpBtn.setToolTip("快捷键与操作提示")
        self.helpBtn.clicked.connect(lambda: self.show_toast("V 选择 · H 平移 · R 矩形 · Z 功能区域 · S 站点 · A 路径 · Tab 切吸附 · Ctrl+Z 撤销"))
        tl.addWidget(self.helpBtn)
        self.toolRailScroll.setWidget(self._toolRailInner)
        tr_outer.addWidget(self.toolRailScroll, 1)
        self.toolRailMoreBtn = PushButton("↓ 更多工具", self.toolRail)
        self.toolRailMoreBtn.setFixedHeight(22)
        self.toolRailMoreBtn.setToolTip("向下滚动查看更多绘图工具")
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
        zbl.addWidget(CaptionLabel("功能区域", self.zoneOptionBar))
        self.zoneRectBtn = PushButton("矩形区域", self.zoneOptionBar)
        self.zoneRectBtn.setCheckable(True)
        self.zoneRectBtn.setChecked(True)
        self.zonePolyBtn = PushButton("多边形区域", self.zoneOptionBar)
        self.zonePolyBtn.setCheckable(True)
        zbl.addWidget(self.zoneRectBtn)
        zbl.addWidget(self.zonePolyBtn)
        zbl.addWidget(self._vsep(self.zoneOptionBar))
        zbl.addWidget(CaptionLabel("类型", self.zoneOptionBar))
        self.zonePresetCombo = QComboBox(self.zoneOptionBar)
        for pkey, (plabel, _bhex, _fhex, _fa) in _ZONE_PRESETS.items():
            self.zonePresetCombo.addItem(plabel, pkey)
        self.zonePresetCombo.setFixedWidth(98)
        zbl.addWidget(self.zonePresetCombo)
        zbl.addWidget(CaptionLabel("目标图层：功能区域", self.zoneOptionBar))
        zbl.addStretch(1)
        self.zoneOptionBar.hide()
        cl.addWidget(self.zoneOptionBar)

        # Engineering precision input bar (shown during rect/path/rect-zone drawing)
        self.engInputBar = QFrame(self.canvasHost)
        el = QHBoxLayout(self.engInputBar)
        el.setContentsMargins(12, 4, 12, 4)
        el.setSpacing(6)
        self.engInputTitle = CaptionLabel("精确输入", self.engInputBar)
        self.engEdit1Label = CaptionLabel("宽", self.engInputBar)
        self.engEdit1 = QLineEdit("2400", self.engInputBar); self.engEdit1.setFixedWidth(68)
        self.engEdit2Label = CaptionLabel("高", self.engInputBar)
        self.engEdit2 = QLineEdit("1200", self.engInputBar); self.engEdit2.setFixedWidth(68)
        self.engUnitCombo = QComboBox(self.engInputBar); self.engUnitCombo.addItems(["mm", "m"]); self.engUnitCombo.setFixedWidth(68)
        self.engApplyBtn = PrimaryPushButton("应用", self.engInputBar)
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
        lph.addWidget(StrongBodyLabel("交互记录", self.logPanel))
        self.logStatsLabel = CaptionLabel("", self.logPanel)
        lph.addWidget(self.logStatsLabel, 1)
        self.copyLogBtn = PushButton(FluentIcon.COPY, "复制", self.logPanel)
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
        ph.addWidget(StrongBodyLabel("属性", self.propsSection))
        ph.addStretch(1)
        self.deleteBtn = ToolButton(FluentIcon.DELETE, self.propsSection); self.deleteBtn.setToolTip("删除 Delete")
        self.clearSelBtn = ToolButton(FluentIcon.CLOSE, self.propsSection); self.clearSelBtn.setToolTip("取消选择 Esc")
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

        self.nameRow = QWidget(self.propsSection)
        nr_lay = QHBoxLayout(self.nameRow)
        nr_lay.setContentsMargins(0, 0, 0, 0)
        nr_lay.setSpacing(6)
        nr_lbl = CaptionLabel("名称", self.nameRow)
        nr_lbl.setFixedWidth(28)
        self.nameEdit = QLineEdit(self.nameRow)
        self.nameEdit.setPlaceholderText("对象名称")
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
        r2 = QHBoxLayout(); r2.setSpacing(4); self.spinW = self._make_num_spin("宽", r2); self.spinH = self._make_num_spin("高", r2); gl.addLayout(r2)
        pl.addWidget(self.geomGroup)

        self.connLabel = CaptionLabel("", self.propsSection)
        self.connLabel.setWordWrap(True)
        pl.addWidget(self.connLabel)

        self.pathDirRow = QWidget(self.propsSection)
        pd_lay = QHBoxLayout(self.pathDirRow)
        pd_lay.setContentsMargins(0, 0, 0, 0)
        pd_lay.setSpacing(6)
        pd_lbl = CaptionLabel("方向", self.pathDirRow)
        pd_lbl.setFixedWidth(28)
        self.pathDirCombo = QComboBox(self.pathDirRow)
        for dkey in PATH_DIRECTIONS:
            self.pathDirCombo.addItem(PATH_DIRECTION_LABELS[dkey], dkey)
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
        st_lbl = CaptionLabel("描边", self.styleGroup)
        st_lbl.setFixedWidth(28)
        st_row.addWidget(st_lbl)
        self.strokeSwatch = _ColorSwatchButton(parent=self.styleGroup)
        self.strokeWidthSpin = QDoubleSpinBox(self.styleGroup)
        self.strokeWidthSpin.setRange(0.5, 18.0); self.strokeWidthSpin.setDecimals(1); self.strokeWidthSpin.setSingleStep(0.5); self.strokeWidthSpin.setSuffix(" px"); self.strokeWidthSpin.setMinimumHeight(28)
        st_row.addWidget(self.strokeSwatch, 1); st_row.addWidget(self.strokeWidthSpin)
        stl.addLayout(st_row)

        self.fillRow = QWidget(self.styleGroup)
        fl = QHBoxLayout(self.fillRow); fl.setContentsMargins(0, 0, 0, 0); fl.setSpacing(6)
        fl_lbl = CaptionLabel("填充", self.fillRow)
        fl_lbl.setFixedWidth(28)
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
        ol.addWidget(CaptionLabel("不透明度", self.opacitySliderRow))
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
        lh.addWidget(StrongBodyLabel("图层", self.layersSection))
        lh.addStretch(1)
        self.loadBasemapBtn = PushButton("示例底图", self.layersSection)
        self.loadBasemapBtn.setToolTip("在空的「仓库底图」层载入一号仓库底图（保留已有区域/站点/路径）")
        self.loadBasemapBtn.setFixedHeight(24)
        lh.addWidget(self.loadBasemapBtn)
        ll.addLayout(lh)
        self.layerRows: Dict[str, Tuple[QWidget, CaptionLabel, ToolButton, ToolButton]] = {}
        for lid, lname, _z, _col, readonly in _LAYER_SPECS:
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
            lockBtn.setToolTip("底图只读" if readonly else "锁定 / 解锁")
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
        otl.addWidget(StrongBodyLabel("对象列表", self.objectTreeSection))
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
        self.modeStatusLabel = StrongBodyLabel("选择", self.footer)
        self.hintStatusLabel = CaptionLabel(_TOOL_HINTS["select"], self.footer)
        self.hintStatusLabel.setMinimumWidth(0)
        self.hintStatusLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.xyLabel = CaptionLabel("X 0.00  Y 0.00 m", self.footer)
        self.snapBtn = PushButton("吸附", self.footer); self.snapBtn.setCheckable(True); self.snapBtn.setChecked(True)
        self.gridBtn = PushButton("网格", self.footer); self.gridBtn.setCheckable(True); self.gridBtn.setChecked(True)
        self.orthoBtn = PushButton("正交", self.footer); self.orthoBtn.setCheckable(True); self.orthoBtn.setChecked(False)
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
        dw.primitiveRemoved.connect(lambda pid: self._record_event("removed", f"移除 {pid[:8]}"))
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

    # -------------------- demo scene (real DrawingDocument!) --------------------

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
            semantic_ids = {lid for lid, *_ in _LAYER_SPECS}
            for extra_lid in list(cv.layer_manager.layers.keys()):
                if extra_lid not in semantic_ids and len(cv.layer_manager.layers[extra_lid]) == 0:
                    cv.layer_manager.layers.pop(extra_lid, None)
                    if extra_lid in cv.layer_manager._order:
                        cv.layer_manager._order.remove(extra_lid)
                    cv.document.layers.pop(extra_lid, None)
                    if extra_lid in cv.document._layer_order:
                        cv.document._layer_order.remove(extra_lid)
                    cv.document._layer_entity_order.pop(extra_lid, None)
            for lid, lname, z, _col, readonly in _LAYER_SPECS:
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
        self._ensure_layer_id("basemap", "仓库底图", 0, locked=True)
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
                name="仓库外墙",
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
                            name=f"货架 {j+1}-{k+1}",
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
                        name="通道参考线",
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
            self.show_toast("当前已存在示例底图")
            return False
        prev_sup = self._suppress_refresh
        self._suppress_refresh = True
        try:
            self._populate_demo_basemap()
        finally:
            self._suppress_refresh = prev_sup
        self.drawingWidget.setLayerVisible("basemap", True)
        self.show_toast("已载入一号仓库示例底图")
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
            self.docTitleLabel.setText("空白画布")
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
            self.docTitleLabel.setText("一号仓库布局")
            self.drawingWidget.setDefaultStyle(self._base_default_style.copy())

            with cv.batch_build():
                self._populate_demo_basemap()
                # Functional zones
                cv.addPrimitive(RectangleData(id="zone_a", name="备货区 A", pos=(1.75, 2.50), size=(6.00, 3.60), style=StyleData(borderColor=rgba_from_hex("#2372EA"), borderWidth=2.0, fillColor=rgba_from_hex("#468CFF", 0.18), filled=True), userData={"role": "zone", "zoneType": "staging"}), layer_id="zones", record_history=False)
                cv.addPrimitive(RectangleData(id="zone_review", name="复核区", pos=(14.25, 4.00), size=(6.00, 2.625), style=StyleData(borderColor=rgba_from_hex("#D58924"), borderWidth=2.0, fillColor=rgba_from_hex("#F6AC38", 0.15), filled=True), userData={"role": "zone", "zoneType": "review"}), layer_id="zones", record_history=False)
                cv.addPrimitive(RectangleData(id="zone_charge", name="充电区", pos=(14.25, 1.125), size=(6.00, 1.875), style=StyleData(borderColor=rgba_from_hex("#169674"), borderWidth=2.0, fillColor=rgba_from_hex("#45C79B", 0.14), filled=True), userData={"role": "zone", "zoneType": "charge"}), layer_id="zones", record_history=False)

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
        self.show_toast("已恢复演示场景")
        self.refresh_ui()

    # -------------------- actions & history --------------------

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
        _label, bhex, fhex, falpha = _ZONE_PRESETS.get(key, _ZONE_PRESETS["zone"])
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
        prefix = _ZONE_PRESETS.get(key, _ZONE_PRESETS["zone"])[0]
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
        self._record_event("added", f"添加 {pid[:8]}")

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
        if preset_key not in _ZONE_PRESETS:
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
            self.show_toast(f"「{lyr.name}」图层当前已隐藏，请先显示后再绘制{tool_label}")
        elif lyr.locked:
            self.show_toast(f"「{lyr.name}」图层当前已锁定，请先解锁后再绘制{tool_label}")

    def set_tool(self, tool: str):
        if self.color_popover.is_open:
            self.color_popover.cancel()
        self._pending_zone_counter = None
        if tool == "zone":
            self._active_zone_tool = True
            target = InteractionMode.DRAW_RECTANGLE if self._zone_shape == "rect" else InteractionMode.DRAW_POLYGON
            self.drawingWidget.setInteractionMode(target)
            self.drawingWidget.setDefaultStyle(self._build_zone_style())
            self._warn_if_target_layer_unavailable("zones", "功能区域")
        else:
            if self._active_zone_tool:
                self._active_zone_tool = False
                self.drawingWidget.setDefaultStyle(self._base_default_style.copy())
            target = next((m for tid, _, _, m, _ in _TOOL_SPECS if tid == tool), InteractionMode.MOVE)
            self.drawingWidget.setInteractionMode(target)
            if tool in ("point", "line", "bezier", "rect", "ellipse", "poly"):
                self._warn_if_target_layer_unavailable("zones", "图形")
            elif tool == "station":
                self._warn_if_target_layer_unavailable("stations", "站点")
            elif tool == "path":
                self._warn_if_target_layer_unavailable("paths", "路径")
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
            self.show_toast("该层已锁定或隐藏")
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

    # -------------------- property & style editing (single command, no-op skip) --------------------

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
                    label = "功能区域" if tool == "zone" else "精确矩形"
                    self.show_toast(f"已在 ({anchor[0]:.2f}, {anchor[1]:.2f}) 创建{label}")
                    self._record_event("added", f"{label} {rid[:8]} @ ({anchor[0]:.2f},{anchor[1]:.2f})")
            elif tool == "path":
                length_val = float(self.engEdit1.text())
                angle_val = float(self.engEdit2.text())
                length_mm = convert_length(length_val, unit, "mm")
                self.drawingWidget.setPathConstraints(length_mm, angle_val)
                if self._confirm_path():
                    self.show_toast("已创建定长路径")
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
                self.show_toast(f"已采用实际距离 {length_m:.2f} m 创建路径")
                self._record_event("conflict_resolved", f"采用实际距离 {length_m:.2f} m")
        elif idx == 1:
            self.show_toast("已保留约束长度，请重新选择终点")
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
            self.show_toast(f"对象 {ent.data.name} 当前已隐藏（仅可在列表定位）")
            return
        if lyr.locked or ent.data.locked:
            self.show_toast(f"对象 {ent.data.name} 位于锁定图层（只读）")
            return
        cv.selection_manager.setSelection([eid])
        self.refresh_ui()

    # -------------------- SVG export (vector primitives, styles, dynamic viewBox) --------------------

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

    # -------------------- signals, logging, overlays, theme --------------------

    def _on_selection_changed(self, ids: List[str]):
        if self._suppress_refresh:
            return
        self._sync_active_handles()
        self._record_event("selection", f"选中 {len(ids)} 项: {ids}")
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
        self.show_toast("已复制交互记录")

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
            self.engInputTitle.setText("精确矩形")
            self.engEdit1Label.setText("宽"); self.engEdit2Label.setText("高")
            self.engApplyBtn.setText("创建")
        elif tool == "zone" and self._zone_shape == "rect":
            preset_lbl = _ZONE_PRESETS.get(self._zone_preset, _ZONE_PRESETS["zone"])[0]
            self.engInputTitle.setText(f"精确{preset_lbl}")
            self.engEdit1Label.setText("宽"); self.engEdit2Label.setText("高")
            self.engApplyBtn.setText("创建")
        elif tool == "path":
            self.engInputTitle.setText("路径定长/角")
            self.engEdit1Label.setText("长"); self.engEdit2Label.setText("角(°)")
            self.engApplyBtn.setText("确认终点")

        self.undoBtn.setEnabled(self.drawingWidget.canUndo())
        self.redoBtn.setEnabled(self.drawingWidget.canRedo())
        self.modeStatusLabel.setText(next((lbl for tid, lbl, _, _, _ in _TOOL_SPECS if tid == tool), tool))
        self.hintStatusLabel.setText(_TOOL_HINTS.get(tool, ""))

        self._update_zoom_label()

        # Contextual properties
        sel_ids = self.drawingWidget.getSelectedPrimitives()
        self.deleteBtn.setVisible(bool(sel_ids))
        self.clearSelBtn.setVisible(bool(sel_ids))
        if not sel_ids or cv is None:
            self.identityTitle.setText("未选择对象")
            self.identityBadge.setText("画布")
            self.nameRow.hide()
            self.geomGroup.hide()
            self.connLabel.hide()
            self.pathDirRow.hide()
            self.styleGroup.hide()
        elif len(sel_ids) > 1:
            prims = [cv.getPrimitive(pid) for pid in sel_ids if cv.getPrimitive(pid) is not None]
            summary = summarize_selection_styles(prims)
            self.identityTitle.setText(f"已选 {len(prims)} 个对象")
            self.identityBadge.setText("多选")
            self.nameRow.hide()
            self.geomGroup.hide()
            self.connLabel.hide()
            self.pathDirRow.hide()
            self.styleGroup.show()
            sc = summary.get("strokeColor")
            self.strokeSwatch.setColorState(sc if sc not in (None, MIXED_VALUE) else (0.5, 0.5, 0.5, 1.0), mixed=(sc is MIXED_VALUE), dark=self.is_dark)
            sw = summary.get("strokeWidth")
            if sw is MIXED_VALUE:
                self.strokeWidthSpin.setToolTip("多种线宽")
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
                    self.alphaSpin.setToolTip("多种不透明度")
                    self.opacitySlider.setToolTip("多种不透明度")
        else:
            ent = cv.document.entities.get(sel_ids[0])
            if ent is not None:
                d = ent.data
                self.identityTitle.setText(d.name)
                self.identityBadge.setText(_entity_badge_label(ent))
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
                    dir_lbl = PATH_DIRECTION_LABELS.get(pdir, pdir)
                    arrow_sym = {"forward": "→", "reverse": "←", "bidirectional": "↔"}.get(pdir, "→")
                    rel = cv.document.relations.get(f"rel:{ent.id}")
                    if rel is not None:
                        src = cv.document.entities.get(rel.source_id)
                        dst = cv.document.entities.get(rel.target_id or "")
                        lm = float(rel.metadata.get("lengthM", 0.0))
                        self.connLabel.setText(
                            f"起点 {src.data.name if src else rel.source_id} {arrow_sym} 终点 {dst.data.name if dst else rel.target_id}\n"
                            f"方向 {dir_lbl} · 长度 {format_length(lm, 'm', self.display_unit)}"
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
                    cntLbl.setText("底" if len(lyr) > 0 else "0")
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
                    flags.append("隐藏")
                if (lyr is not None and lyr.locked) or ent.data.locked:
                    flags.append("锁定")
                suffix = f" ({'/'.join(flags)})" if flags else ""
                kind_lbl = _entity_badge_label(ent)
                dir_suffix = ""
                if ent.kind == "path":
                    pdir = get_path_direction(cv.document, ent.id) or PATH_DIRECTION_FORWARD
                    dir_suffix = f" · {PATH_DIRECTION_LABELS.get(pdir, pdir)}"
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
            for tid, _lbl, shortcut, _mode, _icon in _TOOL_SPECS:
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
