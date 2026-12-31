# coding:utf-8
"""
三维场景坐标与视角辅助控件：
- AxisIndicator：随相机方向旋转的三轴指示器（X/Y/Z）
- ViewCube：可点击交互切换预设视角并同步朝向的视角立方体
- ScaleBar：随相机距离与视口缩放更新的世界长度比例尺

三者均使用纯 QPainter 绘制，零 Vispy/GPU 依赖，支持浅深主题、三档密度、无障碍命名与离屏测试。
"""

import math
from typing import Dict, List, Optional, Tuple
import weakref

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QLinearGradient, QMouseEvent, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from ...common.design_tokens import (
    DensityMode,
    SemanticColor,
    designTokens,
    semanticColor,
    widgetDensity,
)
from ...common.font import getFont
from .scene_view import CameraState, VispySceneView, is_scene_alive, sample_scalar_colormap


def _camera_basis(azimuth_deg: float, elevation_deg: float) -> Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]:
    """根据 Z-up Turntable 方位角/仰角计算相机 (right, up, forward) 正交基"""
    az = math.radians(float(azimuth_deg))
    el = math.radians(float(elevation_deg))
    ce, se = math.cos(el), math.sin(el)
    ca, sa = math.cos(az), math.sin(az)

    # 相机视线朝向原点：相机位于 (ce*sa, -ce*ca, se)
    cam_pos = (ce * sa, -ce * ca, se)
    forward = (-cam_pos[0], -cam_pos[1], -cam_pos[2])

    # right = (ca, sa, 0)
    right = (ca, sa, 0.0)

    # up = right x forward
    up = (
        right[1] * forward[2] - right[2] * forward[1],
        right[2] * forward[0] - right[0] * forward[2],
        right[0] * forward[1] - right[1] * forward[0],
    )
    return right, up, cam_pos


def _dot3(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _nice_scale_length(raw_value: float) -> float:
    if not math.isfinite(raw_value) or raw_value <= 0.0:
        return 1.0
    exp = math.floor(math.log10(raw_value))
    base = 10.0 ** exp
    frac = raw_value / base
    if frac < 1.5:
        nice = 1.0
    elif frac < 3.5:
        nice = 2.0
    elif frac < 7.5:
        nice = 5.0
    else:
        nice = 10.0
    return nice * base


class AxisIndicator(QWidget):
    """随相机方向实时同步的三轴指示器"""

    def __init__(self, scene_view: Optional[VispySceneView] = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._azimuth = 45.0
        self._elevation = 30.0
        self._scene_view: Optional[VispySceneView] = None

        self.setAccessibleName("坐标轴指示器")
        self.setToolTip("当前三维相机坐标轴方向（红 X / 绿 Y / 蓝 Z）")
        designTokens.subscribe(self, lambda *_: self._apply_density())
        self._apply_density()

        if scene_view is not None:
            self.bind_scene(scene_view)

    @property
    def azimuth(self) -> float:
        return self._azimuth

    @property
    def elevation(self) -> float:
        return self._elevation

    def _apply_density(self) -> None:
        mode = widgetDensity(self)
        size = 64 if mode == DensityMode.COMPACT else (88 if mode == DensityMode.COMFORTABLE else 76)
        self.setFixedSize(size, size)
        self.update()

    def bind_scene(self, scene_view: VispySceneView) -> None:
        self.unbind_scene()
        if not is_scene_alive(scene_view):
            return
        self._scene_view = scene_view
        scene_view.cameraChanged.connect(self._on_camera_changed)
        self_ref = weakref.ref(self)

        def _on_dead(*_args):
            obj = self_ref()
            if obj is not None:
                obj._scene_view = None
                obj._scene_destroyed_slot = None

        self._scene_destroyed_slot = _on_dead
        scene_view.destroyed.connect(_on_dead)
        self._on_camera_changed(scene_view.camera_state)

    def unbind_scene(self) -> None:
        sv = self._scene_view
        slot_dead = getattr(self, "_scene_destroyed_slot", None)
        self._scene_view = None
        self._scene_destroyed_slot = None
        if sv is not None and is_scene_alive(sv):
            try:
                sv.cameraChanged.disconnect(self._on_camera_changed)
            except (RuntimeError, TypeError):
                pass
            if slot_dead is not None:
                try:
                    sv.destroyed.disconnect(slot_dead)
                except (RuntimeError, TypeError):
                    pass

    def _on_camera_changed(self, state: CameraState) -> None:
        self.set_camera_orientation(state.azimuth, state.elevation)

    def set_camera_orientation(self, azimuth: float, elevation: float) -> None:
        self._azimuth = float(azimuth)
        self._elevation = float(elevation)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        radius = min(w, h) * 0.34

        bg = semanticColor(SemanticColor.BG_ELEVATED, widget=self)
        bg = QColor(bg)
        bg.setAlpha(210)
        border = semanticColor(SemanticColor.BORDER_DEFAULT, widget=self)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawEllipse(QRectF(2.0, 2.0, w - 4.0, h - 4.0))

        right, up, cam_pos = _camera_basis(self._azimuth, self._elevation)
        axes = [
            ("X", (1.0, 0.0, 0.0), QColor("#E04F5F")),
            ("Y", (0.0, 1.0, 0.0), QColor("#2BA84A")),
            ("Z", (0.0, 0.0, 1.0), QColor("#2F80ED")),
        ]
        projected = []
        for label, vec, color in axes:
            sx = _dot3(vec, right)
            sy = _dot3(vec, up)
            sz = _dot3(vec, cam_pos)
            projected.append((sz, label, sx, sy, color))
        projected.sort(key=lambda item: item[0])

        font = getFont(9 if widgetDensity(self) == DensityMode.COMPACT else 10)
        font.setBold(True)
        painter.setFont(font)

        for _, label, sx, sy, color in projected:
            ex = cx + sx * radius
            ey = cy - sy * radius
            painter.setPen(QPen(color, 2.2, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(cx, cy), QPointF(ex, ey))
            painter.setBrush(color)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(ex, ey), 7.5, 7.5)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(QRectF(ex - 8, ey - 8, 16, 16), Qt.AlignCenter, label)

        painter.setBrush(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, cy), 2.5, 2.5)


_CUBE_VERTS: List[Tuple[float, float, float]] = [
    (-1, -1, -1),
    (1, -1, -1),
    (1, 1, -1),
    (-1, 1, -1),
    (-1, -1, 1),
    (1, -1, 1),
    (1, 1, 1),
    (-1, 1, 1),
]

_CUBE_FACES: List[Tuple[str, str, Tuple[int, int, int, int], Tuple[float, float, float]]] = [
    ("top", "顶", (4, 5, 6, 7), (0, 0, 1)),
    ("bottom", "底", (0, 3, 2, 1), (0, 0, -1)),
    ("front", "前", (0, 1, 5, 4), (0, -1, 0)),
    ("back", "后", (2, 3, 7, 6), (0, 1, 0)),
    ("side", "右", (1, 2, 6, 5), (1, 0, 0)),
    ("left", "左", (3, 0, 4, 7), (-1, 0, 0)),
]

_CUBE_FACES_EN: List[Tuple[str, str, Tuple[int, int, int, int], Tuple[float, float, float]]] = [
    ("top", "Top", (4, 5, 6, 7), (0, 0, 1)),
    ("bottom", "Bottom", (0, 3, 2, 1), (0, 0, -1)),
    ("front", "Front", (0, 1, 5, 4), (0, -1, 0)),
    ("back", "Back", (2, 3, 7, 6), (0, 1, 0)),
    ("side", "Right", (1, 2, 6, 5), (1, 0, 0)),
    ("left", "Left", (3, 0, 4, 7), (-1, 0, 0)),
]


class ViewCube(QWidget):
    """可点击交互切换预设视角并同步相机方向的视角立方体"""

    viewSelected = Signal(str)

    def __init__(self, scene_view: Optional[VispySceneView] = None, parent: Optional[QWidget] = None, *, language: str = "zh") -> None:
        super().__init__(parent)
        self._language = "en" if str(language).lower().startswith("en") else "zh"
        self._cube_faces = _CUBE_FACES_EN if self._language == "en" else _CUBE_FACES
        self._azimuth = 45.0
        self._elevation = 30.0
        self._current_view = "free"
        self._hovered_face: Optional[str] = None
        self._rendered_faces: List[Tuple[str, QPolygonF]] = []
        self._scene_view: Optional[VispySceneView] = None

        if self._language == "en":
            self.setAccessibleName("View cube")
            self.setToolTip("Click cube faces to switch Top/Front/Side/Back/Left/Bottom views; press R for free view")
        else:
            self.setAccessibleName("视角立方体")
            self.setToolTip("点击立方体面切换顶/前/侧/后/左/底视角，按 R 恢复自由视角")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        designTokens.subscribe(self, lambda *_: self._apply_density())
        self._apply_density()

        if scene_view is not None:
            self.bind_scene(scene_view)

    @property
    def azimuth(self) -> float:
        return self._azimuth

    @property
    def elevation(self) -> float:
        return self._elevation

    @property
    def current_view(self) -> str:
        return self._current_view

    def _apply_density(self) -> None:
        mode = widgetDensity(self)
        size = 76 if mode == DensityMode.COMPACT else (104 if mode == DensityMode.COMFORTABLE else 90)
        self.setFixedSize(size, size)
        self.update()

    def bind_scene(self, scene_view: VispySceneView) -> None:
        self.unbind_scene()
        if not is_scene_alive(scene_view):
            return
        self._scene_view = scene_view
        scene_view.cameraChanged.connect(self._on_camera_changed)
        self_ref = weakref.ref(self)

        def _on_dead(*_args):
            obj = self_ref()
            if obj is not None:
                obj._scene_view = None
                obj._scene_destroyed_slot = None

        self._scene_destroyed_slot = _on_dead
        scene_view.destroyed.connect(_on_dead)
        self._on_camera_changed(scene_view.camera_state)

    def unbind_scene(self) -> None:
        sv = self._scene_view
        slot_dead = getattr(self, "_scene_destroyed_slot", None)
        self._scene_view = None
        self._scene_destroyed_slot = None
        if sv is not None and is_scene_alive(sv):
            try:
                sv.cameraChanged.disconnect(self._on_camera_changed)
            except (RuntimeError, TypeError):
                pass
            if slot_dead is not None:
                try:
                    sv.destroyed.disconnect(slot_dead)
                except (RuntimeError, TypeError):
                    pass

    def _on_camera_changed(self, state: CameraState) -> None:
        self._current_view = state.view_mode
        self.set_camera_orientation(state.azimuth, state.elevation)

    def set_camera_orientation(self, azimuth: float, elevation: float) -> None:
        self._azimuth = float(azimuth)
        self._elevation = float(elevation)
        self.update()

    def select_view(self, mode: str) -> None:
        """编程或交互触发预设视角切换（未知名称规范为 'free'）"""
        presets = {
            "top": (90.0, 0.0),
            "bottom": (-90.0, 0.0),
            "front": (0.0, 0.0),
            "back": (0.0, 180.0),
            "side": (0.0, 90.0),
            "right": (0.0, 90.0),
            "left": (0.0, -90.0),
            "free": (30.0, 45.0),
        }
        raw_key = str(mode or "free").lower()
        key = raw_key if raw_key in presets else "free"
        self._current_view = key
        sv = self._scene_view
        if sv is not None and is_scene_alive(sv):
            sv.set_view(key)
        else:
            if sv is not None:
                self._scene_view = None
            el, az = presets[key]
            self.set_camera_orientation(az, el)
        self.viewSelected.emit(key)

    def _compute_faces(self) -> List[Tuple[float, str, str, QPolygonF]]:
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        scale = min(w, h) * 0.27
        right, up, cam_pos = _camera_basis(self._azimuth, self._elevation)

        proj_verts: List[QPointF] = []
        for vx, vy, vz in _CUBE_VERTS:
            sx = _dot3((vx, vy, vz), right)
            sy = _dot3((vx, vy, vz), up)
            proj_verts.append(QPointF(cx + sx * scale, cy - sy * scale))

        visible_faces: List[Tuple[float, str, str, QPolygonF]] = []
        for mode, label, idxs, normal in getattr(self, "_cube_faces", _CUBE_FACES):
            depth = _dot3(normal, cam_pos)
            if depth <= -0.02:
                continue
            poly = QPolygonF([proj_verts[i] for i in idxs])
            visible_faces.append((depth, mode, label, poly))
        visible_faces.sort(key=lambda item: item[0])
        return visible_faces

    def face_center(self, mode: str) -> Optional[QPointF]:
        """返回当前可见面中心坐标（便于无障碍/测试精确定位点击）"""
        faces = self._compute_faces()
        for _, f_mode, _, poly in faces:
            if f_mode == mode:
                return poly.boundingRect().center()
        return None

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        faces = self._compute_faces()
        self._rendered_faces = [(mode, poly) for _, mode, _, poly in faces]

        base_bg = semanticColor(SemanticColor.BG_SURFACE, widget=self)
        hover_bg = semanticColor(SemanticColor.ACCENT, widget=self)
        border = semanticColor(SemanticColor.BORDER_STRONG, widget=self)
        text_color = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        text_on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, widget=self)

        font = getFont(10 if widgetDensity(self) == DensityMode.COMPACT else 11)
        font.setBold(True)
        painter.setFont(font)

        for depth, mode, label, poly in faces:
            is_active = mode == self._current_view or mode == self._hovered_face
            if is_active:
                fill = QColor(hover_bg)
                fill.setAlpha(230)
                fg = text_on_accent
            else:
                fill = QColor(base_bg)
                shade = int(max(-20, min(20, (depth - 0.5) * 28)))
                fill = fill.lighter(100 + shade) if shade >= 0 else fill.darker(100 - shade)
                fill.setAlpha(235)
                fg = text_color

            painter.setBrush(fill)
            painter.setPen(QPen(border, 1.2))
            painter.drawPolygon(poly)

            rect = poly.boundingRect()
            painter.setPen(fg)
            painter.drawText(rect, Qt.AlignCenter, label)

    def _hit_test(self, pos: QPointF) -> Optional[str]:
        for mode, poly in reversed(self._rendered_faces):
            if poly.containsPoint(pos, Qt.OddEvenFill):
                return mode
        return None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        hit = self._hit_test(event.position())
        if hit != self._hovered_face:
            self._hovered_face = hit
            self.setCursor(Qt.PointingHandCursor if hit else Qt.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hovered_face is not None:
            self._hovered_face = None
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._rendered_faces = [(mode, poly) for _, mode, _, poly in self._compute_faces()]
            hit = self._hit_test(event.position())
            if hit:
                self.select_view(hit)
                event.accept()
                return
            self.select_view("free")
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key_map = {
            Qt.Key_T: "top",
            Qt.Key_1: "top",
            Qt.Key_F: "front",
            Qt.Key_2: "front",
            Qt.Key_S: "side",
            Qt.Key_3: "side",
            Qt.Key_R: "free",
            Qt.Key_0: "free",
        }
        mode = key_map.get(event.key())
        if mode is not None:
            self.select_view(mode)
            event.accept()
            return
        super().keyPressEvent(event)


class ScaleBar(QWidget):
    """随相机距离与视口高度更新的世界长度比例尺"""

    def __init__(
        self,
        scene_view: Optional[VispySceneView] = None,
        *,
        unit: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._unit = str(unit or "")
        self._world_length = 1.0
        self._pixel_length = 80.0
        self._distance = 100.0
        self._fov = 45.0
        self._viewport_height = 600
        self._scene_view: Optional[VispySceneView] = None

        self.setAccessibleName("世界比例尺")
        self.setToolTip("当前视角下对应的世界长度比例尺")
        designTokens.subscribe(self, lambda *_: self._apply_density())
        self._apply_density()
        self._recalculate()

        if scene_view is not None:
            self.bind_scene(scene_view)

    @property
    def world_length(self) -> float:
        return self._world_length

    @property
    def pixel_length(self) -> float:
        return self._pixel_length

    @property
    def label_text(self) -> str:
        val = self._world_length
        if val >= 100.0:
            num = f"{val:.0f}"
        elif val >= 1.0:
            num = f"{val:g}"
        else:
            num = f"{val:.3g}"
        return f"{num} {self._unit}".strip() if self._unit else num

    def set_unit(self, unit: str) -> None:
        self._unit = str(unit or "")
        self.update()

    def _apply_density(self) -> None:
        mode = widgetDensity(self)
        h = 26 if mode == DensityMode.COMPACT else (36 if mode == DensityMode.COMFORTABLE else 30)
        self.setMinimumSize(110, h)
        self.setFixedHeight(h)
        self.update()

    def bind_scene(self, scene_view: VispySceneView) -> None:
        self.unbind_scene()
        if not is_scene_alive(scene_view):
            return
        self._scene_view = scene_view
        scene_view.cameraChanged.connect(self._on_camera_changed)
        self_ref = weakref.ref(self)

        def _on_dead(*_args):
            obj = self_ref()
            if obj is not None:
                obj._scene_view = None
                obj._scene_destroyed_slot = None

        self._scene_destroyed_slot = _on_dead
        scene_view.destroyed.connect(_on_dead)
        self._on_camera_changed(scene_view.camera_state)

    def unbind_scene(self) -> None:
        sv = self._scene_view
        slot_dead = getattr(self, "_scene_destroyed_slot", None)
        self._scene_view = None
        self._scene_destroyed_slot = None
        if sv is not None and is_scene_alive(sv):
            try:
                sv.cameraChanged.disconnect(self._on_camera_changed)
            except (RuntimeError, TypeError):
                pass
            if slot_dead is not None:
                try:
                    sv.destroyed.disconnect(slot_dead)
                except (RuntimeError, TypeError):
                    pass

    def _on_camera_changed(self, state: CameraState) -> None:
        sv = self._scene_view
        if sv is not None and not is_scene_alive(sv):
            self._scene_view = None
            sv = None
        vp_h = sv.height() if (sv is not None and sv.height() > 0) else 600
        self.update_from_camera(state, viewport_height=vp_h)

    def update_from_camera(self, state: CameraState, viewport_height: int = 600) -> None:
        self._distance = max(1e-3, float(state.distance))
        self._fov = max(1.0, min(170.0, float(state.fov)))
        self._viewport_height = max(1, int(viewport_height))
        self._recalculate()
        self.update()

    def _recalculate(self) -> None:
        fov_rad = math.radians(self._fov)
        world_height = 2.0 * self._distance * math.tan(fov_rad / 2.0)
        world_per_px = world_height / float(max(1, self._viewport_height))
        target_px = 90.0
        raw_world = target_px * world_per_px
        self._world_length = _nice_scale_length(raw_world)
        self._pixel_length = max(24.0, min(150.0, self._world_length / max(world_per_px, 1e-12)))

    def sizeHint(self) -> QSize:
        return QSize(max(120, int(self._pixel_length) + 28), self.height())

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        bar_w = self._pixel_length
        x0 = 10.0
        x1 = x0 + bar_w
        y_base = self.height() - 6.0
        tick_h = 6.0

        bg = semanticColor(SemanticColor.BG_ELEVATED, widget=self)
        bg = QColor(bg)
        bg.setAlpha(200)
        border = semanticColor(SemanticColor.BORDER_SUBTLE, widget=self)
        fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(QRectF(1.0, 1.0, x1 + 9.0, self.height() - 2.0), 4.0, 4.0)

        painter.setPen(QPen(fg, 2.0))
        painter.drawLine(QPointF(x0, y_base), QPointF(x1, y_base))
        painter.drawLine(QPointF(x0, y_base - tick_h), QPointF(x0, y_base))
        painter.drawLine(QPointF(x1, y_base - tick_h), QPointF(x1, y_base))

        font = getFont(9 if widgetDensity(self) == DensityMode.COMPACT else 10)
        painter.setFont(font)
        painter.drawText(QRectF(x0, 2.0, bar_w, y_base - tick_h - 1.0), Qt.AlignCenter, self.label_text)


class ColorBar(QWidget):
    """随选中图层标量场同步更新的伪彩梯度色阶条（纯 QPainter，零 GPU 依赖）"""

    _FIELD_LABELS = {
        "height": "高程 Z",
        "intensity": "强度",
    }

    def __init__(
        self,
        scene_view: Optional[VispySceneView] = None,
        *,
        orientation: str = "vertical",
        tick_count: int = 5,
        unit: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self._vmin: Optional[float] = None
        self._vmax: Optional[float] = None
        self._label: str = ""
        self._unit: str = str(unit or "")
        self._orientation: str = "horizontal" if str(orientation).lower() == "horizontal" else "vertical"
        self._tick_count: int = max(2, int(tick_count))
        self._scene_view: Optional[VispySceneView] = None
        self._scene_destroyed_slot = None

        self.setAccessibleName("标量场色阶条")
        self.setToolTip("显示当前标量场伪彩映射与数值范围")
        designTokens.subscribe(self, lambda *_: self._apply_density())
        self._apply_density()

        if scene_view is not None:
            self.bind_scene(scene_view)

    @property
    def vmin(self) -> Optional[float]:
        return self._vmin

    @property
    def vmax(self) -> Optional[float]:
        return self._vmax

    @property
    def label(self) -> str:
        return self._label

    @property
    def unit(self) -> str:
        return self._unit

    @property
    def orientation(self) -> str:
        return self._orientation

    @property
    def has_active_range(self) -> bool:
        return self._vmin is not None and self._vmax is not None

    def set_orientation(self, orientation: str) -> None:
        self._orientation = "horizontal" if str(orientation).lower() == "horizontal" else "vertical"
        self._apply_density()

    def set_tick_count(self, count: int) -> None:
        self._tick_count = max(2, int(count))
        self.update()

    def set_range(
        self,
        vmin: float,
        vmax: float,
        *,
        label: Optional[str] = None,
        unit: Optional[str] = None,
    ) -> None:
        lo, hi = float(vmin), float(vmax)
        if not (math.isfinite(lo) and math.isfinite(hi)):
            raise ValueError(f"色阶条范围必须为有限数值: ({vmin!r}, {vmax!r})")
        if hi < lo:
            lo, hi = hi, lo
        self._vmin = lo
        self._vmax = hi
        if label is not None:
            self._label = str(label)
        if unit is not None:
            self._unit = str(unit)
        self.update()

    def clear_range(self) -> None:
        self._vmin = None
        self._vmax = None
        self._label = ""
        self.update()

    def _apply_density(self) -> None:
        mode = widgetDensity(self)
        if self._orientation == "vertical":
            w = 68 if mode == DensityMode.COMPACT else (88 if mode == DensityMode.COMFORTABLE else 78)
            h = 160 if mode == DensityMode.COMPACT else (220 if mode == DensityMode.COMFORTABLE else 190)
            self.setMinimumSize(w, h)
        else:
            w = 180 if mode == DensityMode.COMPACT else (260 if mode == DensityMode.COMFORTABLE else 220)
            h = 42 if mode == DensityMode.COMPACT else (54 if mode == DensityMode.COMFORTABLE else 48)
            self.setMinimumSize(w, h)
        self.update()

    def bind_scene(self, scene_view: VispySceneView) -> None:
        self.unbind_scene()
        if not is_scene_alive(scene_view):
            return
        self._scene_view = scene_view
        scene_view.layerSelectionChanged.connect(self._on_scene_updated)
        scene_view.layersChanged.connect(self._on_scene_updated)
        self_ref = weakref.ref(self)

        def _on_dead(*_args):
            obj = self_ref()
            if obj is not None:
                obj._scene_view = None
                obj._scene_destroyed_slot = None

        self._scene_destroyed_slot = _on_dead
        scene_view.destroyed.connect(_on_dead)
        self._sync_from_scene()

    def unbind_scene(self) -> None:
        sv = self._scene_view
        slot_dead = self._scene_destroyed_slot
        self._scene_view = None
        self._scene_destroyed_slot = None
        if sv is not None and is_scene_alive(sv):
            for sig in (sv.layerSelectionChanged, sv.layersChanged):
                try:
                    sig.disconnect(self._on_scene_updated)
                except (RuntimeError, TypeError):
                    pass
            if slot_dead is not None:
                try:
                    sv.destroyed.disconnect(slot_dead)
                except (RuntimeError, TypeError):
                    pass

    def _on_scene_updated(self, *_args) -> None:
        self._sync_from_scene()

    def _sync_from_scene(self) -> None:
        sv = self._scene_view
        if sv is None or not is_scene_alive(sv):
            self._scene_view = None
            self.clear_range()
            return
        lid = sv.selected_layer_id
        info = sv.get_layer(lid) if lid else None
        if info is None:
            self.clear_range()
            return
        s_range = info.metadata.get("scalar_range")
        s_field = info.metadata.get("scalar_field")
        if s_range is not None and len(s_range) == 2:
            label = self._FIELD_LABELS.get(str(s_field or "").lower(), str(s_field or "标量"))
            self.set_range(float(s_range[0]), float(s_range[1]), label=label)
        else:
            self.clear_range()

    @staticmethod
    def _format_value(val: float) -> str:
        av = abs(val)
        if av >= 1000.0 or (0.0 < av < 0.01):
            return f"{val:.2e}"
        if av >= 10.0:
            return f"{val:.1f}"
        return f"{val:.2f}"

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        bg = QColor(semanticColor(SemanticColor.BG_ELEVATED, widget=self))
        bg.setAlpha(215)
        border = semanticColor(SemanticColor.BORDER_SUBTLE, widget=self)
        fg = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        fg_dim = semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)

        w, h = self.width(), self.height()
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 6.0, 6.0)

        font = getFont(8 if widgetDensity(self) == DensityMode.COMPACT else 9)
        painter.setFont(font)

        if not self.has_active_range:
            painter.setPen(fg_dim)
            painter.drawText(QRectF(4.0, 4.0, w - 8.0, h - 8.0), Qt.AlignCenter, "无标量场")
            return

        title = f"{self._label} ({self._unit})" if (self._label and self._unit) else (self._label or self._unit)
        vmin = float(self._vmin)  # type: ignore[arg-type]
        vmax = float(self._vmax)  # type: ignore[arg-type]
        span = vmax - vmin

        if self._orientation == "vertical":
            top_pad = 22.0 if title else 10.0
            bot_pad = 10.0
            bar_x = 10.0
            bar_w = 14.0
            bar_h = max(20.0, h - top_pad - bot_pad)
            if title:
                painter.setPen(fg)
                painter.drawText(QRectF(6.0, 3.0, w - 12.0, 16.0), Qt.AlignLeft | Qt.AlignVCenter, title)
            grad = QLinearGradient(bar_x, top_pad + bar_h, bar_x, top_pad)
            for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                r, g, b = sample_scalar_colormap(t)
                grad.setColorAt(t, QColor.fromRgbF(r, g, b, 1.0))
            painter.setBrush(grad)
            painter.setPen(QPen(border, 0.8))
            painter.drawRect(QRectF(bar_x, top_pad, bar_w, bar_h))

            painter.setPen(fg)
            for i in range(self._tick_count):
                frac = i / float(self._tick_count - 1)
                y = top_pad + (1.0 - frac) * bar_h
                val = vmin + frac * span
                painter.drawLine(QPointF(bar_x + bar_w, y), QPointF(bar_x + bar_w + 3.0, y))
                painter.drawText(
                    QRectF(bar_x + bar_w + 5.0, y - 7.0, w - bar_x - bar_w - 8.0, 14.0),
                    Qt.AlignLeft | Qt.AlignVCenter,
                    self._format_value(val),
                )
        else:
            top_pad = 16.0 if title else 6.0
            bar_x = 12.0
            bar_w = max(20.0, w - 24.0)
            bar_h = 12.0
            if title:
                painter.setPen(fg)
                painter.drawText(QRectF(bar_x, 2.0, bar_w, 13.0), Qt.AlignCenter, title)
            grad = QLinearGradient(bar_x, top_pad, bar_x + bar_w, top_pad)
            for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                r, g, b = sample_scalar_colormap(t)
                grad.setColorAt(t, QColor.fromRgbF(r, g, b, 1.0))
            painter.setBrush(grad)
            painter.setPen(QPen(border, 0.8))
            painter.drawRect(QRectF(bar_x, top_pad, bar_w, bar_h))

            painter.setPen(fg)
            for i in range(self._tick_count):
                frac = i / float(self._tick_count - 1)
                x = bar_x + frac * bar_w
                val = vmin + frac * span
                painter.drawLine(QPointF(x, top_pad + bar_h), QPointF(x, top_pad + bar_h + 3.0))
                align = Qt.AlignLeft if i == 0 else (Qt.AlignRight if i == self._tick_count - 1 else Qt.AlignCenter)
                tx = x if i == 0 else (x - 36.0 if i == self._tick_count - 1 else x - 20.0)
                tw = 36.0 if i in (0, self._tick_count - 1) else 40.0
                painter.drawText(QRectF(tx, top_pad + bar_h + 3.0, tw, 14.0), align, self._format_value(val))
