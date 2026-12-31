# coding:utf-8
"""Internal constants, icons, color popover, tool buttons, and passive overlay for DrawingViewWorkbench."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ....common.icon import DrawIcon, FluentIcon
from ....common.style_sheet import isDarkTheme
from ...widgets.button import PrimaryPushButton, PushButton, ToolButton
from ...widgets.label import CaptionLabel, StrongBodyLabel
from .color_utils import (
    normalize_legacy_color,
    rgba_from_hex,
    rgba_to_hex,
    rgba_to_qcolor,
)
from .data_models import LineData, PointData, PolygonData, RectangleData
from .document import EntityRecord
from .engineering import format_length
from .interaction_manager import InteractionMode
from .map_extension import (
    PATH_DIRECTION_BIDIRECTIONAL,
    PATH_DIRECTION_FORWARD,
    PATH_DIRECTION_REVERSE,
    get_path_direction,
)

if TYPE_CHECKING:
    from .workbench import DrawingViewWorkbench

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


_LAYER_SPECS_EN = [
    ("stations", "Stations", 3, "#008b86", False),
    ("paths", "Paths", 2, "#009d93", False),
    ("zones", "Functional Zones", 1, "#246ce5", False),
    ("basemap", "Warehouse Basemap", 0, "#74869a", True),
]

_ZONE_PRESETS_EN: Dict[str, Tuple[str, str, str, float]] = {
    "zone": ("Zone", "#2372EA", "#468CFF", 0.18),
    "staging": ("Staging Zone", "#2372EA", "#468CFF", 0.18),
    "slot": ("Storage Slot", "#6C56D9", "#A085ED", 0.20),
    "review": ("Review Zone", "#D58924", "#F6AC38", 0.15),
    "charge": ("Charging Zone", "#169674", "#45C79B", 0.14),
}

_TOOL_SPECS_EN = [
    ("select", "Select", "V", InteractionMode.MOVE, DrawIcon.MOVE),
    ("pan", "Pan", "H", InteractionMode.DEFAULT, DrawIcon.CURSOR),
    ("---", "", "", None, None),
    ("zone", "Zones", "Z", InteractionMode.DRAW_RECTANGLE, _ZoneIcon()),
    ("station", "Station", "S", InteractionMode.DRAW_STATION, FluentIcon.PIN),
    ("path", "Path", "A", InteractionMode.DRAW_PATH, FluentIcon.SHARE),
    ("---", "", "", None, None),
    ("rect", "Rect", "R", InteractionMode.DRAW_RECTANGLE, DrawIcon.RECTANGLE),
    ("poly", "Polygon", "G", InteractionMode.DRAW_POLYGON, DrawIcon.POLYGON),
    ("line", "Polyline", "L", InteractionMode.DRAW_LINE, DrawIcon.LINE),
    ("ellipse", "Ellipse", "O", InteractionMode.DRAW_ELLIPSE, DrawIcon.ELLIPSE),
    ("bezier", "Curve", "B", InteractionMode.DRAW_BEZIER, DrawIcon.CURVE),
    ("point", "Point", "P", InteractionMode.DRAW_POINT, DrawIcon.POINT),
]

_TOOL_HINTS_EN = {
    "select": "Drag to move · box-select L→R contain / R→L intersect · Ctrl multi-select · Space pan · Esc cancel",
    "pan": "Drag to pan the canvas, wheel to zoom",
    "point": "Click to place a point on the Functional Zones layer",
    "line": "Click to add polyline vertices; Enter/double-click to finish, Backspace/Ctrl+Z removes last point",
    "bezier": "Click to add curve control points; Enter/double-click to finish",
    "rect": "Drag to draw a rectangle on Functional Zones, or type exact width/height above",
    "ellipse": "Drag to draw an ellipse on Functional Zones; Esc cancels",
    "poly": "Click to add polygon vertices; Enter/double-click closes the polygon",
    "zone": "Draw functional zones on the Zones layer (switch rect/polygon and presets above)",
    "station": "Click to place a station on the Stations layer",
    "path": "Click start (snaps to stations; auto-creates one on blank), then click or enter length/angle to set end (Paths layer; Esc cancels)",
}

_KIND_LABELS_EN = {
    "rectangle": "Rectangle",
    "circle": "Ellipse/Circle",
    "ellipse": "Ellipse",
    "line": "Polyline",
    "polygon": "Polygon",
    "bezier": "Bezier Curve",
    "point": "Point",
    "markers": "Markers",
    "arc": "Arc",
    "station": "Station",
    "path": "Path",
    "image": "Basemap",
}

_PATH_DIRECTION_LABELS_EN = {
    PATH_DIRECTION_FORWARD: "Forward",
    PATH_DIRECTION_REVERSE: "Reverse",
    PATH_DIRECTION_BIDIRECTIONAL: "Bidirectional",
}


def workbench_tables(language: str = "zh") -> Dict[str, object]:
    """Return localized layer/zone/tool/kind tables for the workbench."""
    if str(language).lower().startswith("en"):
        return {
            "layer": _LAYER_SPECS_EN,
            "zone": _ZONE_PRESETS_EN,
            "tool": _TOOL_SPECS_EN,
            "hint": _TOOL_HINTS_EN,
            "kind": _KIND_LABELS_EN,
            "direction": _PATH_DIRECTION_LABELS_EN,
        }
    return {
        "layer": _LAYER_SPECS,
        "zone": _ZONE_PRESETS,
        "tool": _TOOL_SPECS,
        "hint": _TOOL_HINTS,
        "kind": _KIND_LABELS,
        "direction": {PATH_DIRECTION_FORWARD: "正向", PATH_DIRECTION_REVERSE: "反向", PATH_DIRECTION_BIDIRECTIONAL: "双向"},
    }


_SNAP_LABELS_EN = {
    "端点": "Endpoint",
    "中点": "Midpoint",
    "中心": "Center",
    "圆心": "Center",
    "交点": "Intersection",
    "网格": "Grid",
}


def _localize_snap_text(text: str, language: str = "zh") -> str:
    if not str(language).lower().startswith("en"):
        return text
    out = str(text)
    if out in _SNAP_LABELS_EN:
        return _SNAP_LABELS_EN[out]
    out = out.replace("点 ", "Point ")
    return out


def overlay_text_inventory(workbench, overlay) -> List[str]:
    """Return painted canvas labels currently visible in the workbench overlay."""
    en = str(getattr(workbench, "language", "zh")).lower().startswith("en")
    texts: List[str] = []
    try:
        doc = workbench.document
        for ent in doc.ordered_entities(include_hidden=False):
            lyr = doc.layers.get(ent.layer_id)
            if lyr is None or not lyr.visible:
                continue
            if ent.kind in ("station", "path") or _is_zone_entity(ent):
                if getattr(ent.data, "name", ""):
                    texts.append(str(ent.data.name))
        if not doc.entities:
            texts.append("Blank canvas · pick Zones (Z), Station (S), Path (A) or a shape on the left to start drawing" if en else "空白画布 · 从左侧选择「功能区域(Z)」、「站点(S)」、「路径(A)」或基础图形开始绘制")
        bm = doc.layers.get("basemap")
        if bm is not None and bm.visible and "bm_walls" in doc.entities:
            texts.extend([f"Rack 0{j + 1}" if en else f"货架区 0{j + 1}" for j in range(3)])
        texts.append("New start" if en else "新起点")
        # snap label candidates in current language
        texts.extend(list(_SNAP_LABELS_EN.keys()) if False else [])
    except Exception:
        pass
    return texts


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


def _entity_badge_label(ent: EntityRecord, language: str = "zh") -> str:
    en = str(language).lower().startswith("en")
    presets = _ZONE_PRESETS_EN if en else _ZONE_PRESETS
    kind_labels = _KIND_LABELS_EN if en else _KIND_LABELS
    ud = getattr(ent.data, "userData", None)
    if isinstance(ud, dict) and ud.get("role") == "zone":
        zt = ud.get("zoneType")
        if zt in presets:
            return presets[zt][0]
        return "Functional Zone" if en else "功能区域"
    if ent.id in ("zone_a", "zone_review", "zone_charge"):
        return "Functional Zone" if en else "功能区域"
    return kind_labels.get(ent.kind, kind_labels.get(ent.data.type_name, ent.kind))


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
                rack_label = f"Rack 0{j + 1}" if str(getattr(self.wb, "language", "zh")).startswith("en") else f"货架区 0{j + 1}"
                p.drawText(QRectF(lbl_pt[0] - 48, lbl_pt[1] - 10, 96, 20), Qt.AlignCenter, rack_label)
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
            hint_text = (
                "Blank canvas · pick Zones (Z), Station (S), Path (A) or a shape on the left to start drawing"
                if str(getattr(self.wb, "language", "zh")).startswith("en")
                else "空白画布 · 从左侧选择「功能区域(Z)」、「站点(S)」、「路径(A)」或基础图形开始绘制"
            )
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
            start_label = "New start" if str(getattr(self.wb, "language", "zh")).startswith("en") else "新起点"
            p.drawText(QRectF(sx - 28, sy - 26, 56, 15), Qt.AlignCenter, start_label)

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
            snap_text = snap.label or snap.source
            snap_text = _localize_snap_text(snap_text, getattr(self.wb, "language", "zh"))
            p.drawText(badge, Qt.AlignCenter, snap_text)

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
