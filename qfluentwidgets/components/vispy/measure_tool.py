# coding:utf-8
"""
三维场景测量工具 MeasureTool

支持在三维场景中选点测距（坐标、各轴偏移、分段距离与累计总距离），
管理测量标记与数值标签，与 VispySceneView 图层隔离（不影响 fit_visible），
并在无 Vispy 环境下完整支持离屏几何计算与状态验证。

屏幕拾取约定（首版）：
- pick_from_screen(screen_x, screen_y) 接收 Qt 控件左上原点逻辑像素坐标，
  按 DPR 与 Y 轴翻转映射到视口坐标，再反投影射线与世界 Z=0 平面求交。
- 若需无 GPU 环境单测，可直接调用纯函数 qt_to_viewport_coords / unproject_screen_point_to_plane。
"""

from dataclasses import dataclass
import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import weakref

import numpy as np
from PySide6.QtCore import QObject, Signal

from .scene_view import VispySceneView, is_scene_alive


def qt_to_viewport_coords(
    screen_x: float,
    screen_y: float,
    viewport_width: float,
    viewport_height: float,
    device_pixel_ratio: float = 1.0,
) -> Tuple[float, float]:
    """将 Qt 左上原点逻辑像素坐标转换为视口左下原点物理像素坐标（含 Y 翻转与 DPR 缩放）"""
    dpr = max(1e-6, float(device_pixel_ratio))
    vp_h = max(1.0, float(viewport_height)) * dpr
    px = float(screen_x) * dpr
    py_top = float(screen_y) * dpr
    py_bottom = vp_h - py_top
    return (px, py_bottom)


def unproject_screen_point_to_plane(
    screen_x: float,
    screen_y: float,
    viewport_width: float,
    viewport_height: float,
    unproject_fn: Callable[[Tuple[float, float, float, float]], Sequence[float]],
    *,
    plane_z: float = 0.0,
    device_pixel_ratio: float = 1.0,
) -> Optional[Tuple[float, float, float]]:
    """纯函数：将 Qt 屏幕坐标经视口映射与反投影射线与指定水平面 Z=plane_z 求交"""
    if viewport_width <= 0 or viewport_height <= 0:
        return None
    vx, vy = qt_to_viewport_coords(
        screen_x,
        screen_y,
        viewport_width,
        viewport_height,
        device_pixel_ratio=device_pixel_ratio,
    )
    near = unproject_fn((vx, vy, 0.0, 1.0))
    far = unproject_fn((vx, vy, 1.0, 1.0))
    nw = float(near[3]) if len(near) >= 4 else 1.0
    fw = float(far[3]) if len(far) >= 4 else 1.0
    if abs(nw) < 1e-12 or abs(fw) < 1e-12:
        return None
    n = np.asarray(near[:3], dtype=np.float64) / nw
    f = np.asarray(far[:3], dtype=np.float64) / fw
    direction = f - n
    if abs(direction[2]) < 1e-8:
        return None
    t = (float(plane_z) - n[2]) / direction[2]
    hit = n + t * direction
    if not np.isfinite(hit).all():
        return None
    return (float(hit[0]), float(hit[1]), float(hit[2]))


@dataclass
class MeasurementPoint:
    """测量采样点"""

    index: int
    position: Tuple[float, float, float]


@dataclass
class MeasurementSegment:
    """相邻两点测量段"""

    start: Tuple[float, float, float]
    end: Tuple[float, float, float]
    distance: float
    delta: Tuple[float, float, float]
    cumulative_distance: float


class MeasureTool(QObject):
    """三维测距交互与编程控制器"""

    activeChanged = Signal(bool)
    pointAdded = Signal(object)  # MeasurementPoint
    measurementChanged = Signal(object)  # summary dict
    cleared = Signal()

    def __init__(
        self,
        scene_view: Optional[VispySceneView] = None,
        *,
        unit: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self._scene_view: Optional[VispySceneView] = None
        self._scene_destroyed_slot = None
        self._active = False
        self._unit = str(unit or "")
        self._points: List[MeasurementPoint] = []
        self._segments: List[MeasurementSegment] = []
        self._overlay_visual_ids: List[str] = []
        self._destroyed = False

        if scene_view is not None:
            self.bind_scene(scene_view)

    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def unit(self) -> str:
        return self._unit

    @property
    def points(self) -> List[MeasurementPoint]:
        return list(self._points)

    @property
    def segments(self) -> List[MeasurementSegment]:
        return list(self._segments)

    @property
    def total_distance(self) -> float:
        return self._segments[-1].cumulative_distance if self._segments else 0.0

    @property
    def overlay_visual_ids(self) -> List[str]:
        return list(self._overlay_visual_ids)

    def _active_scene(self) -> Optional[VispySceneView]:
        sv = self._scene_view
        if sv is None:
            return None
        if not is_scene_alive(sv):
            self._scene_view = None
            self._scene_destroyed_slot = None
            self._overlay_visual_ids.clear()
            return None
        return sv

    def set_active(self, active: bool) -> None:
        val = bool(active)
        if self._active != val:
            self._active = val
            self.activeChanged.emit(val)

    def set_unit(self, unit: str) -> None:
        self._unit = str(unit or "")
        self._emit_change()

    def bind_scene(self, scene_view: VispySceneView) -> None:
        if not is_scene_alive(scene_view):
            self.unbind_scene()
            return
        if self._scene_view is scene_view:
            return
        self.unbind_scene()
        self._scene_view = scene_view
        self_ref = weakref.ref(self)

        def _on_dead(*_args):
            tool = self_ref()
            if tool is not None:
                tool._scene_view = None
                tool._scene_destroyed_slot = None
                tool._overlay_visual_ids.clear()

        self._scene_destroyed_slot = _on_dead
        scene_view.destroyed.connect(_on_dead)
        self._sync_overlays()

    def unbind_scene(self) -> None:
        sv = self._scene_view
        slot_dead = self._scene_destroyed_slot
        self._clear_overlays()
        self._scene_view = None
        self._scene_destroyed_slot = None
        if sv is not None and is_scene_alive(sv) and slot_dead is not None:
            try:
                sv.destroyed.disconnect(slot_dead)
            except (RuntimeError, TypeError):
                pass

    def _validate_point(self, xyz: Sequence[float]) -> Tuple[float, float, float]:
        if len(xyz) != 3:
            raise ValueError(f"测量点必须包含 3 个坐标值 (x, y, z)，当前为 {xyz!r}")
        x, y, z = float(xyz[0]), float(xyz[1]), float(xyz[2])
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            raise ValueError(f"测量点坐标必须为有限值，当前为 {(x, y, z)}")
        return (x, y, z)

    def add_point(self, xyz: Sequence[float]) -> MeasurementPoint:
        """添加一个三维测量点并计算与上一点的距离、偏移及累计长度"""
        pos = self._validate_point(xyz)
        pt = MeasurementPoint(index=len(self._points), position=pos)
        self._points.append(pt)

        if len(self._points) >= 2:
            prev = self._points[-2].position
            dx = pos[0] - prev[0]
            dy = pos[1] - prev[1]
            dz = pos[2] - prev[2]
            dist = math.sqrt(dx * dx + dy * dy + dz * dz)
            cum = self.total_distance + dist
            seg = MeasurementSegment(
                start=prev,
                end=pos,
                distance=dist,
                delta=(dx, dy, dz),
                cumulative_distance=cum,
            )
            self._segments.append(seg)

        self._sync_overlays()
        self.pointAdded.emit(pt)
        self._emit_change()
        return pt

    def undo_last_point(self) -> bool:
        """撤销最后一个测量点"""
        if not self._points:
            return False
        self._points.pop()
        if self._segments:
            self._segments.pop()
        self._sync_overlays()
        self._emit_change()
        return True

    def clear(self) -> None:
        """清空所有测量点、分段、标记与标签（可安全重复调用）"""
        self._points.clear()
        self._segments.clear()
        self._clear_overlays()
        self.cleared.emit()
        self._emit_change()

    def pick_from_screen(
        self,
        screen_x: float,
        screen_y: float,
        *,
        plane_z: float = 0.0,
    ) -> Optional[Tuple[float, float, float]]:
        """将 Qt 左上原点屏幕坐标反投影到世界水平面 Z=plane_z；无 Vispy 画布时返回 None"""
        sv = self._active_scene()
        if sv is None or sv.is_degraded or sv.canvas is None or sv.canvas.view is None:
            return None
        try:
            view = sv.canvas.view
            canvas_obj = sv.canvas.canvas
            tr = view.scene.transform
            if tr is None or canvas_obj is None:
                return None
            vp_w, vp_h = canvas_obj.size
            dpr = float(sv.devicePixelRatioF()) if hasattr(sv, "devicePixelRatioF") else 1.0
            return unproject_screen_point_to_plane(
                screen_x,
                screen_y,
                vp_w,
                vp_h,
                lambda pt4: tr.imap(pt4),
                plane_z=plane_z,
                device_pixel_ratio=dpr,
            )
        except Exception:
            return None

    def format_distance(self, value: float) -> str:
        return f"{value:.3f} {self._unit}".strip() if self._unit else f"{value:.3f}"

    def summary(self) -> Dict[str, Any]:
        last_delta = self._segments[-1].delta if self._segments else (0.0, 0.0, 0.0)
        return {
            "active": self._active,
            "point_count": len(self._points),
            "segment_count": len(self._segments),
            "total_distance": self.total_distance,
            "formatted_total": self.format_distance(self.total_distance),
            "last_delta": last_delta,
            "unit": self._unit,
            "points": list(self._points),
            "segments": list(self._segments),
        }

    def _emit_change(self) -> None:
        snap = self.summary()
        self.measurementChanged.emit(snap)
        sv = self._active_scene()
        if sv is not None and not self._destroyed:
            try:
                sv.measurementChanged.emit(snap)
            except RuntimeError:
                self._scene_view = None
                self._scene_destroyed_slot = None

    def _clear_overlays(self) -> None:
        sv = self._active_scene()
        if sv is not None and not sv.is_degraded and sv.canvas is not None:
            for vid in self._overlay_visual_ids:
                try:
                    sv.canvas.remove_visual(vid)
                except Exception:
                    pass
        self._overlay_visual_ids.clear()

    def _sync_overlays(self) -> None:
        self._clear_overlays()
        sv = self._active_scene()
        if sv is None or sv.is_degraded or sv.canvas is None or not self._points:
            return

        # 覆盖对象直接挂载于 canvas，不进入 _layers，因此不会影响 fit_visible
        coords = np.array([pt.position for pt in self._points], dtype=np.float32)
        pt_vid = sv.add_points(coords, colors=(1.0, 0.35, 0.2, 1.0), sizes=8.0, symbol="disc")
        if pt_vid:
            self._overlay_visual_ids.append(pt_vid)

        if len(coords) >= 2:
            line_vid = sv.add_line3d(coords, color=(1.0, 0.6, 0.1, 1.0), width=2.0)
            if line_vid:
                self._overlay_visual_ids.append(line_vid)

        for idx, pt in enumerate(self._points):
            t_vid = sv.add_text3d(
                f"P{idx + 1} ({pt.position[0]:.2f}, {pt.position[1]:.2f}, {pt.position[2]:.2f})",
                pt.position,
                font_size=10,
                color=(1.0, 0.45, 0.2, 1.0),
            )
            if t_vid:
                self._overlay_visual_ids.append(t_vid)

        for seg in self._segments:
            mid = (
                (seg.start[0] + seg.end[0]) * 0.5,
                (seg.start[1] + seg.end[1]) * 0.5,
                (seg.start[2] + seg.end[2]) * 0.5,
            )
            s_vid = sv.add_text3d(
                self.format_distance(seg.distance),
                mid,
                font_size=11,
                color=(1.0, 0.85, 0.2, 1.0),
            )
            if s_vid:
                self._overlay_visual_ids.append(s_vid)

    def destroy(self) -> None:
        """安全释放覆盖对象与场景引用（可重复调用）"""
        if self._destroyed:
            return
        self._destroyed = True
        self.unbind_scene()
        self._points.clear()
        self._segments.clear()
