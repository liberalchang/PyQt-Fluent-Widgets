# coding: utf-8
"""Reusable test helpers for DrawingView baseline and refactor tests."""
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple
import numpy as np

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def ensure_qapp() -> QApplication:
    """Return the existing QApplication or create one."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@dataclass
class SignalRecorder:
    """Record emissions of a Qt signal in order."""

    events: List[tuple] = field(default_factory=list)

    def slot(self, *args: Any) -> None:
        self.events.append(args)

    def connect(self, signal) -> "SignalRecorder":
        signal.connect(self.slot)
        return self

    def clear(self) -> None:
        self.events.clear()

    @property
    def count(self) -> int:
        return len(self.events)

    def last(self) -> Optional[tuple]:
        return self.events[-1] if self.events else None


def world_to_screen(canvas_obj, wx: float, wy: float) -> Tuple[float, float]:
    """Convert world coordinates to canvas screen coordinates."""
    return canvas_obj.coordinate_system.worldToScreen(wx, wy)


def screen_to_world(canvas_obj, sx: float, sy: float) -> Tuple[float, float]:
    """Convert canvas screen coordinates to world coordinates."""
    return canvas_obj.coordinate_system.screenToWorld(sx, sy)


def replay_mouse_drag(
    widget,
    start_xy: Tuple[float, float],
    end_xy: Tuple[float, float],
    steps: int = 4,
    button: Qt.MouseButton = Qt.LeftButton,
    modifiers: Qt.KeyboardModifier = Qt.NoModifier,
    cancel_key: Optional[Qt.Key] = None,
) -> None:
    """Replay press -> intermediate moves -> optional key -> release on a QWidget."""
    sx, sy = start_xy
    ex, ey = end_xy
    QTest.mousePress(widget, button, modifiers, QPoint(int(round(sx)), int(round(sy))))
    QApplication.processEvents()
    for i in range(1, max(1, steps) + 1):
        t = i / max(1, steps)
        mx = sx + (ex - sx) * t
        my = sy + (ey - sy) * t
        QTest.mouseMove(widget, QPoint(int(round(mx)), int(round(my))))
        QApplication.processEvents()
    if cancel_key is not None:
        QTest.keyClick(widget, cancel_key)
        QApplication.processEvents()
    QTest.mouseRelease(widget, button, modifiers, QPoint(int(round(ex)), int(round(ey))))
    QApplication.processEvents()


def replay_click(
    widget,
    xy: Tuple[float, float],
    button: Qt.MouseButton = Qt.LeftButton,
    modifiers: Qt.KeyboardModifier = Qt.NoModifier,
) -> None:
    """Replay a single click on a QWidget."""
    pt = QPoint(int(round(xy[0])), int(round(xy[1])))
    QTest.mouseClick(widget, button, modifiers, pt)
    QApplication.processEvents()


def replay_key(
    widget,
    key: Qt.Key,
    modifiers: Qt.KeyboardModifier = Qt.NoModifier,
) -> None:
    """Replay a key click on a QWidget."""
    QTest.keyClick(widget, key, modifiers)
    QApplication.processEvents()


def read_color_rgba(color: Any) -> Tuple[float, float, float, float]:
    """Read a color tuple / QColor as normalized float RGBA (0-1)."""
    if isinstance(color, QColor):
        return (color.redF(), color.greenF(), color.blueF(), color.alphaF())
    arr = tuple(float(c) for c in color)
    if len(arr) == 3:
        arr = (arr[0], arr[1], arr[2], 1.0)
    return arr  # type: ignore[return-value]


def make_two_station_scene() -> Dict[str, Any]:
    """Return synthetic metric map fixture: A=(1,2), B=(3.5,2), target path 2500mm @ 0deg."""
    return {
        "unit": "m",
        "frameId": "map_synthetic",
        "basemap": {
            "width": 200,
            "height": 100,
            "resolution": 0.05,
            "origin": (0.0, 0.0),
            "rotation_deg": 0.0,
            "origin_is_pixel_center": False,
        },
        "stations": [
            {"id": "A", "name": "A", "x": 1.0, "y": 2.0, "yaw_deg": 0.0},
            {"id": "B", "name": "B", "x": 3.5, "y": 2.0, "yaw_deg": 0.0},
        ],
        "expected_path_length_m": 2.5,
        "input_length_mm": 2500.0,
        "input_angle_deg": 0.0,
    }


def make_segment_grid(count: int) -> List[np.ndarray]:
    """Build deterministic grid of two-point line segments matching design §2.4."""
    segments: List[np.ndarray] = []
    for i in range(count):
        x0 = float(i % 100)
        y0 = float(i // 100)
        segments.append(np.array([[x0, y0], [x0 + 0.6, y0 + 0.6]], dtype=np.float32))
    return segments
