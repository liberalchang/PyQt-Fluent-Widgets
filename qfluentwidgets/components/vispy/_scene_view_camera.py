# coding:utf-8
"""Internal camera preset, bounds fitting, and view sync mixin for VispySceneView."""

import math
from typing import TYPE_CHECKING, Any, Dict, Optional, Tuple

import numpy as np

from ._scene_view_loader import is_scene_alive

if TYPE_CHECKING:
    from .scene_view import CameraState


_VIEW_PRESETS: Dict[str, Tuple[float, float]] = {
    "top": (90.0, 0.0),
    "bottom": (-90.0, 0.0),
    "front": (0.0, 0.0),
    "back": (0.0, 180.0),
    "side": (0.0, 90.0),
    "right": (0.0, 90.0),
    "left": (0.0, -90.0),
    "free": (30.0, 45.0),
}


class _SceneViewCameraMixin:
    """Plain Python mixin providing camera state sync and bounds fitting helpers.

    Declares NO PySide6 Signal attributes (all Signals live on VispySceneView).
    """

    @property
    def camera_state(self) -> "CameraState":
        if not self._is_degraded and self.canvas is not None:
            raw = self.canvas.get_camera_state()
            self._camera_state.center = raw["center"]
            self._camera_state.distance = raw["distance"]
            self._camera_state.elevation = raw["elevation"]
            self._camera_state.azimuth = raw["azimuth"]
            self._camera_state.fov = raw["fov"]
            self._camera_state.scale_factor = raw["scale_factor"]
        return self._camera_state.copy()

    def _on_canvas_camera_changed(self, raw_state: Optional[Dict[str, Any]] = None) -> None:
        """响应 Vispy 画布鼠标拖动/滚轮缩放，同步 _camera_state 并通知辅助控件"""
        if self._destroyed_flag or self._suppress_camera_notify or not is_scene_alive(self):
            return
        raw = raw_state if isinstance(raw_state, dict) else (
            self.canvas.get_camera_state() if self.canvas is not None else None
        )
        if not raw:
            return
        prev_el, prev_az = self._camera_state.elevation, self._camera_state.azimuth
        new_el = float(raw.get("elevation", prev_el))
        new_az = float(raw.get("azimuth", prev_az))
        self._camera_state.center = tuple(float(v) for v in raw.get("center", self._camera_state.center))
        self._camera_state.distance = float(raw.get("distance", self._camera_state.distance))
        self._camera_state.elevation = new_el
        self._camera_state.azimuth = new_az
        self._camera_state.fov = float(raw.get("fov", self._camera_state.fov))
        self._camera_state.scale_factor = float(raw.get("scale_factor", self._camera_state.scale_factor))
        if abs(new_el - prev_el) > 1e-4 or abs(new_az - prev_az) > 1e-4:
            self._camera_state.view_mode = "free"
        self.cameraChanged.emit(self._camera_state.copy())

    def _fit_bounds(self, bounds: Optional[np.ndarray]) -> bool:
        if bounds is None:
            # 空场景保持稳定默认视角
            self._camera_state.center = (0.0, 0.0, 0.0)
            self._camera_state.distance = 100.0
            self._camera_state.scale_factor = 1.0
            self.cameraChanged.emit(self._camera_state.copy())
            return False

        b = np.asarray(bounds, dtype=np.float64)
        if b.shape != (2, 3) or not np.isfinite(b).all():
            return False

        center = (b[0] + b[1]) / 2.0
        extent = float(np.linalg.norm(b[1] - b[0]))
        if not math.isfinite(extent) or extent < 1e-6:
            extent = 1.0
            distance = 10.0
        else:
            distance = extent * 1.5

        self._camera_state.center = (float(center[0]), float(center[1]), float(center[2]))
        self._camera_state.distance = float(distance)
        self._camera_state.scale_factor = float(extent)

        if not self._is_degraded and self.canvas is not None:
            self._suppress_camera_notify = True
            try:
                self.canvas.set_camera_state(
                    center=self._camera_state.center,
                    distance=self._camera_state.distance,
                    scale_factor=self._camera_state.scale_factor,
                )
            finally:
                self._suppress_camera_notify = False

        self.cameraChanged.emit(self._camera_state.copy())
        return True

    def fit_visible(self) -> bool:
        """适配所有可见数据图层（排除隐藏图层、参考网格、坐标轴及测量覆盖）"""
        bounds = self.get_scene_bounds(visible_only=True)
        return self._fit_bounds(bounds)

    def fit_layer(self, layer_id: str) -> bool:
        """定位并适配指定图层"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        self.select_layer(layer_id)
        return self._fit_bounds(rec.world_bounds)

    def set_camera_state(
        self,
        *,
        center: Optional[Tuple[float, float, float]] = None,
        distance: Optional[float] = None,
        elevation: Optional[float] = None,
        azimuth: Optional[float] = None,
        fov: Optional[float] = None,
    ) -> None:
        if center is not None:
            self._camera_state.center = (float(center[0]), float(center[1]), float(center[2]))
        if distance is not None:
            self._camera_state.distance = max(0.1, float(distance))
        if elevation is not None:
            self._camera_state.elevation = max(-90.0, min(90.0, float(elevation)))
        if azimuth is not None:
            self._camera_state.azimuth = float(azimuth)
        if fov is not None:
            self._camera_state.fov = max(1.0, min(170.0, float(fov)))

        if not self._is_degraded and self.canvas is not None:
            self._suppress_camera_notify = True
            try:
                self.canvas.set_camera_state(
                    center=center,
                    distance=distance,
                    elevation=elevation,
                    azimuth=azimuth,
                    fov=fov,
                )
            finally:
                self._suppress_camera_notify = False
        self.cameraChanged.emit(self._camera_state.copy())
