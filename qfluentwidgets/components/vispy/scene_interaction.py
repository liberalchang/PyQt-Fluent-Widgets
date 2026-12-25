# coding:utf-8
"""
M15 三维场景扩展交互模块（标注、剖切面、变换操控器、多视口联动与视口事件编排）

面向现有 VispySceneView 接入，不修改 scene_view.py：
- Annotation3D / AnnotationManager：三维锚点标注、序列化、失效校验与画布覆盖
- ClipPlaneController：命名剖切面管理、轴预设、翻转、预览框覆盖及拾取联动
- TransformGizmoController：平移/旋转/缩放三轴操控、撤销/重做与轴线覆盖
- MultiViewportSync：多视口相机/预设正交视图/选区/显隐/剖切面联动（含防重入与自动解绑）
- ViewportInteractionController：整合拾取、多选、框选、测量、标注与过期请求丢弃
"""

from dataclasses import dataclass, field
import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
import uuid
import weakref

import numpy as np
from PySide6.QtCore import QEvent, QObject, Qt, Signal

from .measure_tool import MeasureTool
from .scene_assets import ImagePlaneData, LayerTransform, MeshData, PointCloudData
from .scene_view import CameraState, VispySceneView, is_scene_alive
from .surface_picker import (
    BoxSelectResult,
    ClipPlane,
    PickMode,
    PickOptions,
    PickResult,
    SurfacePicker,
)


# ==================== 三维标注 ====================


@dataclass
class Annotation3D:
    """可序列化的三维锚点标注（不含任何 GPU 句柄或活跃 Python 对象）"""

    annotation_id: str
    text: str
    position: Tuple[float, float, float]
    layer_id: str = ""
    primitive_index: int = -1
    raw_point_index: Optional[int] = None
    normal: Optional[Tuple[float, float, float]] = None
    category: str = "note"
    color: Tuple[float, float, float, float] = (0.2, 0.85, 1.0, 1.0)
    visible: bool = True
    approximate: bool = False
    stale: bool = False
    stale_reason: str = ""
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "annotation_id": self.annotation_id,
            "text": self.text,
            "position": list(self.position),
            "layer_id": self.layer_id,
            "primitive_index": self.primitive_index,
            "raw_point_index": self.raw_point_index,
            "normal": list(self.normal) if self.normal is not None else None,
            "category": self.category,
            "color": list(self.color),
            "visible": self.visible,
            "approximate": self.approximate,
            "stale": self.stale,
            "stale_reason": self.stale_reason,
            "meta": dict(self.meta),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Annotation3D":
        pos = data.get("position", (0.0, 0.0, 0.0))
        norm = data.get("normal")
        col = data.get("color", (0.2, 0.85, 1.0, 1.0))
        return cls(
            annotation_id=str(data.get("annotation_id") or uuid.uuid4().hex[:12]),
            text=str(data.get("text", "")),
            position=(float(pos[0]), float(pos[1]), float(pos[2])),
            layer_id=str(data.get("layer_id", "")),
            primitive_index=int(data.get("primitive_index", -1)),
            raw_point_index=(
                int(data["raw_point_index"]) if data.get("raw_point_index") is not None else None
            ),
            normal=(float(norm[0]), float(norm[1]), float(norm[2])) if norm is not None else None,
            category=str(data.get("category", "note")),
            color=tuple(float(v) for v in col),  # type: ignore[arg-type]
            visible=bool(data.get("visible", True)),
            approximate=bool(data.get("approximate", False)),
            stale=bool(data.get("stale", False)),
            stale_reason=str(data.get("stale_reason", "")),
            meta=dict(data.get("meta", {})),
        )


class AnnotationManager(QObject):
    """三维标注管理与画布覆盖同步器（覆盖对象不进入 _layers，不影响 fit_visible）"""

    annotationsChanged = Signal()
    annotationAdded = Signal(object)  # Annotation3D
    annotationRemoved = Signal(str)

    def __init__(self, scene_view: Optional[VispySceneView] = None, parent=None):
        super().__init__(parent)
        self._scene_view: Optional[VispySceneView] = None
        self._scene_destroyed_slot = None
        self._annotations: Dict[str, Annotation3D] = {}
        self._order: List[str] = []
        self._overlay_visual_ids: List[str] = []
        self._destroyed = False
        if scene_view is not None:
            self.bind_scene(scene_view)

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
            obj = self_ref()
            if obj is not None:
                obj._scene_view = None
                obj._scene_destroyed_slot = None
                obj._overlay_visual_ids.clear()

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

    def annotations(self) -> List[Annotation3D]:
        return [self._annotations[aid] for aid in self._order if aid in self._annotations]

    def get(self, annotation_id: str) -> Optional[Annotation3D]:
        return self._annotations.get(annotation_id)

    def add_annotation(
        self,
        text: str,
        position: Sequence[float],
        *,
        layer_id: str = "",
        primitive_index: int = -1,
        raw_point_index: Optional[int] = None,
        normal: Optional[Sequence[float]] = None,
        category: str = "note",
        color: Tuple[float, float, float, float] = (0.2, 0.85, 1.0, 1.0),
        approximate: bool = False,
        annotation_id: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Annotation3D:
        if len(position) != 3:
            raise ValueError("标注位置必须包含 3 个坐标值")
        pos = (float(position[0]), float(position[1]), float(position[2]))
        if not all(math.isfinite(v) for v in pos):
            raise ValueError("标注位置必须为有限数值")
        aid = str(annotation_id or f"ann_{uuid.uuid4().hex[:8]}")
        norm = (float(normal[0]), float(normal[1]), float(normal[2])) if normal is not None else None
        ann = Annotation3D(
            annotation_id=aid,
            text=str(text),
            position=pos,
            layer_id=str(layer_id or ""),
            primitive_index=int(primitive_index),
            raw_point_index=int(raw_point_index) if raw_point_index is not None else None,
            normal=norm,
            category=str(category or "note"),
            color=tuple(float(v) for v in color),  # type: ignore[arg-type]
            approximate=bool(approximate),
            meta=dict(meta or {}),
        )
        self._annotations[aid] = ann
        if aid not in self._order:
            self._order.append(aid)
        self._sync_overlays()
        self.annotationAdded.emit(ann)
        self.annotationsChanged.emit()
        return ann

    def add_from_pick(
        self,
        text: str,
        result: PickResult,
        *,
        category: str = "pick",
        color: Tuple[float, float, float, float] = (0.2, 0.85, 1.0, 1.0),
    ) -> Optional[Annotation3D]:
        if result is None or not result.hit or result.position is None:
            return None
        return self.add_annotation(
            text=text,
            position=result.position,
            layer_id=result.layer_id,
            primitive_index=result.primitive_index,
            raw_point_index=result.raw_point_index,
            normal=result.normal,
            category=category,
            color=color,
            approximate=result.approximate,
            meta={"precision": result.precision.value, "mode": result.mode.value},
        )

    def remove_annotation(self, annotation_id: str) -> bool:
        if annotation_id not in self._annotations:
            return False
        self._annotations.pop(annotation_id, None)
        if annotation_id in self._order:
            self._order.remove(annotation_id)
        self._sync_overlays()
        self.annotationRemoved.emit(annotation_id)
        self.annotationsChanged.emit()
        return True

    def set_visible(self, annotation_id: str, visible: bool) -> bool:
        ann = self._annotations.get(annotation_id)
        if ann is None:
            return False
        ann.visible = bool(visible)
        self._sync_overlays()
        self.annotationsChanged.emit()
        return True

    def validate_against_scene(self, scene_view: Optional[VispySceneView] = None) -> int:
        """校验标注绑定的图层与几何索引有效性，返回失效标注数量"""
        sv = scene_view if scene_view is not None else self._active_scene()
        stale_count = 0
        layers = getattr(sv, "_layers", {}) if sv is not None else {}
        for ann in self.annotations():
            if not ann.layer_id:
                ann.stale = False
                ann.stale_reason = ""
                continue
            rec = layers.get(ann.layer_id)
            if rec is None:
                ann.stale = True
                ann.stale_reason = f"关联图层 {ann.layer_id} 不存在或已移除"
                stale_count += 1
                continue
            payload = rec.asset.payload
            valid_idx = True
            if ann.primitive_index >= 0:
                if isinstance(payload, PointCloudData):
                    valid_idx = ann.primitive_index < payload.point_count
                elif isinstance(payload, MeshData):
                    valid_idx = ann.primitive_index < payload.face_count
                elif isinstance(payload, ImagePlaneData):
                    valid_idx = ann.primitive_index < 2
            if not valid_idx:
                ann.stale = True
                ann.stale_reason = f"几何索引 {ann.primitive_index} 超出当前图层范围"
                stale_count += 1
            else:
                ann.stale = False
                ann.stale_reason = ""
        self._sync_overlays()
        self.annotationsChanged.emit()
        return stale_count

    def to_list(self) -> List[Dict[str, Any]]:
        return [ann.to_dict() for ann in self.annotations()]

    def load_list(self, items: Sequence[Dict[str, Any]], *, clear_existing: bool = True) -> None:
        if clear_existing:
            self._annotations.clear()
            self._order.clear()
        for raw in items:
            ann = Annotation3D.from_dict(raw)
            self._annotations[ann.annotation_id] = ann
            if ann.annotation_id not in self._order:
                self._order.append(ann.annotation_id)
        self._sync_overlays()
        self.annotationsChanged.emit()

    def clear(self) -> None:
        self._annotations.clear()
        self._order.clear()
        self._clear_overlays()
        self.annotationsChanged.emit()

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
        if sv is None or sv.is_degraded or sv.canvas is None:
            return
        vis = [ann for ann in self.annotations() if ann.visible]
        if not vis:
            return
        coords = np.array([ann.position for ann in vis], dtype=np.float32)
        colors = np.array(
            [
                (0.95, 0.35, 0.35, 1.0) if ann.stale else ann.color
                for ann in vis
            ],
            dtype=np.float32,
        )
        p_vid = sv.add_points(coords, colors=colors, sizes=9.0, symbol="diamond")
        if p_vid:
            self._overlay_visual_ids.append(p_vid)
        for ann in vis:
            suffix = " [失效]" if ann.stale else (" [近似]" if ann.approximate else "")
            t_vid = sv.add_text3d(
                f"{ann.text}{suffix}",
                ann.position,
                font_size=10,
                color=(0.95, 0.35, 0.35, 1.0) if ann.stale else ann.color,
            )
            if t_vid:
                self._overlay_visual_ids.append(t_vid)

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        self.unbind_scene()
        self._annotations.clear()
        self._order.clear()


# ==================== 剖切面控制器 ====================


class ClipPlaneController(QObject):
    """命名剖切面控制器（联动 SurfacePicker 跳过剖切掉的表面，并在画布绘制线框预览）"""

    clipPlanesChanged = Signal(object)  # tuple of ClipPlane

    def __init__(
        self,
        scene_view: Optional[VispySceneView] = None,
        picker: Optional[SurfacePicker] = None,
        parent=None,
    ):
        super().__init__(parent)
        self._scene_view: Optional[VispySceneView] = None
        self._scene_destroyed_slot = None
        self._planes: Dict[str, ClipPlane] = {}
        self._order: List[str] = []
        self._pickers: List[SurfacePicker] = []
        self._show_preview = True
        self._overlay_visual_ids: List[str] = []
        self._destroyed = False

        if scene_view is not None:
            self.bind_scene(scene_view)
        if picker is not None:
            self.attach_picker(picker)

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
            obj = self_ref()
            if obj is not None:
                obj._scene_view = None
                obj._scene_destroyed_slot = None
                obj._overlay_visual_ids.clear()

        self._scene_destroyed_slot = _on_dead
        scene_view.destroyed.connect(_on_dead)
        self._sync_preview()

    def unbind_scene(self) -> None:
        sv = self._scene_view
        slot_dead = self._scene_destroyed_slot
        self._clear_preview()
        self._scene_view = None
        self._scene_destroyed_slot = None
        if sv is not None and is_scene_alive(sv) and slot_dead is not None:
            try:
                sv.destroyed.disconnect(slot_dead)
            except (RuntimeError, TypeError):
                pass

    def attach_picker(self, picker: SurfacePicker) -> None:
        if picker not in self._pickers:
            self._pickers.append(picker)
            picker.set_clip_planes(self.planes())

    def detach_picker(self, picker: SurfacePicker) -> None:
        if picker in self._pickers:
            self._pickers.remove(picker)

    def planes(self) -> Tuple[ClipPlane, ...]:
        return tuple(self._planes[k] for k in self._order if k in self._planes)

    def get_plane(self, name: str) -> Optional[ClipPlane]:
        return self._planes.get(name)

    def set_show_preview(self, show: bool) -> None:
        self._show_preview = bool(show)
        self._sync_preview()

    def set_axis_plane(
        self,
        axis: str,
        offset: float,
        *,
        name: Optional[str] = None,
        flip: bool = False,
        enabled: bool = True,
    ) -> ClipPlane:
        ax = str(axis or "z").lower()
        normals = {
            "x": (1.0, 0.0, 0.0),
            "y": (0.0, 1.0, 0.0),
            "z": (0.0, 0.0, 1.0),
        }
        if ax not in normals:
            raise ValueError(f"不支持的剖切轴: {axis!r}，可选: x / y / z")
        n = normals[ax]
        if flip:
            n = (-n[0], -n[1], -n[2])
        pt = (
            float(offset) if ax == "x" else 0.0,
            float(offset) if ax == "y" else 0.0,
            float(offset) if ax == "z" else 0.0,
        )
        pname = name or f"clip_{ax}"
        plane = ClipPlane(point=pt, normal=n, name=pname, enabled=enabled)
        return self.set_plane(plane)

    def set_plane(self, plane: ClipPlane) -> ClipPlane:
        pname = plane.name or f"clip_{len(self._order) + 1}"
        normalized = ClipPlane(point=plane.point, normal=plane.normal, name=pname, enabled=plane.enabled)
        self._planes[pname] = normalized
        if pname not in self._order:
            self._order.append(pname)
        self._notify()
        return normalized

    def set_plane_enabled(self, name: str, enabled: bool) -> bool:
        p = self._planes.get(name)
        if p is None:
            return False
        self._planes[name] = ClipPlane(point=p.point, normal=p.normal, name=p.name, enabled=bool(enabled))
        self._notify()
        return True

    def flip_plane(self, name: str) -> bool:
        p = self._planes.get(name)
        if p is None:
            return False
        self._planes[name] = p.flipped()
        self._notify()
        return True

    def remove_plane(self, name: str) -> bool:
        if name not in self._planes:
            return False
        self._planes.pop(name, None)
        if name in self._order:
            self._order.remove(name)
        self._notify()
        return True

    def clear(self) -> None:
        self._planes.clear()
        self._order.clear()
        self._notify()

    def to_list(self) -> List[Dict[str, Any]]:
        return [p.to_dict() for p in self.planes()]

    def load_list(self, items: Sequence[Dict[str, Any]], *, clear_existing: bool = True) -> None:
        if clear_existing:
            self._planes.clear()
            self._order.clear()
        for raw in items:
            p = ClipPlane.from_dict(raw)
            pname = p.name or f"clip_{len(self._order) + 1}"
            self._planes[pname] = ClipPlane(point=p.point, normal=p.normal, name=pname, enabled=p.enabled)
            if pname not in self._order:
                self._order.append(pname)
        self._notify()

    def _notify(self) -> None:
        all_planes = self.planes()
        for pk in list(self._pickers):
            pk.set_clip_planes(all_planes)
        self._sync_preview()
        self.clipPlanesChanged.emit(all_planes)

    def _clear_preview(self) -> None:
        sv = self._active_scene()
        if sv is not None and not sv.is_degraded and sv.canvas is not None:
            for vid in self._overlay_visual_ids:
                try:
                    sv.canvas.remove_visual(vid)
                except Exception:
                    pass
        self._overlay_visual_ids.clear()

    def _sync_preview(self) -> None:
        self._clear_preview()
        if not self._show_preview:
            return
        sv = self._active_scene()
        if sv is None or sv.is_degraded or sv.canvas is None:
            return
        enabled_planes = [p for p in self.planes() if p.enabled]
        if not enabled_planes:
            return
        bounds = sv.get_scene_bounds(visible_only=True)
        if bounds is not None:
            size = float(np.linalg.norm(bounds[1] - bounds[0]))
            half = max(1.0, size * 0.65)
        else:
            half = 10.0

        for plane in enabled_planes:
            p0 = np.asarray(plane.point, dtype=np.float64)
            n = np.asarray(plane.normal, dtype=np.float64)
            ref = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
            u = np.cross(n, ref)
            u /= np.linalg.norm(u)
            v = np.cross(n, u)
            quad = np.array(
                [
                    p0 - u * half - v * half,
                    p0 + u * half - v * half,
                    p0 + u * half + v * half,
                    p0 - u * half + v * half,
                    p0 - u * half - v * half,
                ],
                dtype=np.float32,
            )
            vid = sv.add_line3d(quad, color=(0.2, 0.85, 1.0, 0.85), width=1.8)
            if vid:
                self._overlay_visual_ids.append(vid)

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        self.unbind_scene()
        self._pickers.clear()
        self._planes.clear()
        self._order.clear()


# ==================== 坐标变换操控器 ====================


class TransformGizmoController(QObject):
    """轻量三维坐标变换操控器（平移 / 旋转 / 缩放，含撤销/重做与轴线覆盖）"""

    transformApplied = Signal(str, object)  # layer_id, LayerTransform
    attachedLayerChanged = Signal(str)

    def __init__(self, scene_view: Optional[VispySceneView] = None, parent=None):
        super().__init__(parent)
        self._scene_view: Optional[VispySceneView] = None
        self._scene_destroyed_slot = None
        self._layer_id = ""
        self._mode = "translate"
        self._axis_length = 2.0
        self._undo_stack: List[Tuple[str, LayerTransform, LayerTransform]] = []
        self._redo_stack: List[Tuple[str, LayerTransform, LayerTransform]] = []
        self._overlay_visual_ids: List[str] = []
        self._destroyed = False
        if scene_view is not None:
            self.bind_scene(scene_view)

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def attached_layer_id(self) -> str:
        return self._layer_id

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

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
            obj = self_ref()
            if obj is not None:
                obj._scene_view = None
                obj._scene_destroyed_slot = None
                obj._overlay_visual_ids.clear()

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

    def set_mode(self, mode: str) -> None:
        m = str(mode or "translate").lower()
        if m not in ("translate", "rotate", "scale"):
            raise ValueError(f"不支持的操控模式: {mode!r}，可选: translate / rotate / scale")
        self._mode = m

    def attach_layer(self, layer_id: str) -> bool:
        sv = self._active_scene()
        if not layer_id:
            self._layer_id = ""
            self._clear_overlays()
            self.attachedLayerChanged.emit("")
            return True
        if sv is None or sv.get_layer(layer_id) is None:
            return False
        self._layer_id = layer_id
        self._sync_overlays()
        self.attachedLayerChanged.emit(layer_id)
        return True

    def apply_axis_delta(self, axis: str, delta: float, *, mode: Optional[str] = None) -> Optional[LayerTransform]:
        """沿指定坐标轴应用平移、旋转（度）或缩放增量，并记录撤销栈"""
        sv = self._active_scene()
        if sv is None or not self._layer_id:
            return None
        info = sv.get_layer(self._layer_id)
        if info is None:
            return None
        ax = str(axis or "x").lower()
        if ax not in ("x", "y", "z"):
            raise ValueError(f"axis 必须为 x / y / z，当前为 {axis!r}")
        idx = {"x": 0, "y": 1, "z": 2}[ax]
        op = str(mode or self._mode).lower()
        old = info.transform.copy()
        new = old.copy()
        # 显式矩阵先清空以便通过 TRS 更新
        if new.matrix is not None:
            new.matrix = None
        d = float(delta)
        if op == "translate":
            pos = list(new.position)
            pos[idx] += d
            new.position = (pos[0], pos[1], pos[2])
        elif op == "rotate":
            rot = list(new.rotation_deg)
            rot[idx] += d
            new.rotation_deg = (rot[0], rot[1], rot[2])
        elif op == "scale":
            scl = list(new.scale)
            scl[idx] = max(1e-4, scl[idx] + d)
            new.scale = (scl[0], scl[1], scl[2])
        else:
            raise ValueError(f"不支持的操控模式: {op!r}")

        sv.set_layer_transform(self._layer_id, new)
        self._undo_stack.append((self._layer_id, old, new.copy()))
        self._redo_stack.clear()
        self._sync_overlays()
        self.transformApplied.emit(self._layer_id, new.copy())
        return new

    def undo(self) -> bool:
        sv = self._active_scene()
        if sv is None or not self._undo_stack:
            return False
        lid, old, new = self._undo_stack.pop()
        if sv.get_layer(lid) is None:
            return False
        sv.set_layer_transform(lid, old.copy())
        self._redo_stack.append((lid, old, new))
        self._sync_overlays()
        self.transformApplied.emit(lid, old.copy())
        return True

    def redo(self) -> bool:
        sv = self._active_scene()
        if sv is None or not self._redo_stack:
            return False
        lid, old, new = self._redo_stack.pop()
        if sv.get_layer(lid) is None:
            return False
        sv.set_layer_transform(lid, new.copy())
        self._undo_stack.append((lid, old, new))
        self._sync_overlays()
        self.transformApplied.emit(lid, new.copy())
        return True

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
        if sv is None or sv.is_degraded or sv.canvas is None or not self._layer_id:
            return
        bounds = sv.get_layer_bounds(self._layer_id)
        if bounds is not None:
            origin = (bounds[0] + bounds[1]) * 0.5
            extent = float(np.linalg.norm(bounds[1] - bounds[0]))
            length = max(0.5, extent * 0.45)
        else:
            origin = np.zeros(3, dtype=np.float64)
            length = self._axis_length

        axes = (
            (np.array([length, 0.0, 0.0]), (0.95, 0.25, 0.25, 1.0)),
            (np.array([0.0, length, 0.0]), (0.2, 0.85, 0.35, 1.0)),
            (np.array([0.0, 0.0, length]), (0.2, 0.55, 0.98, 1.0)),
        )
        for vec, col in axes:
            pts = np.vstack([origin, origin + vec]).astype(np.float32)
            vid = sv.add_line3d(pts, color=col, width=3.0)
            if vid:
                self._overlay_visual_ids.append(vid)

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        self.unbind_scene()
        self._undo_stack.clear()
        self._redo_stack.clear()


# ==================== 多视口联动 ====================


@dataclass
class _LinkedViewport:
    scene_view: VispySceneView
    sync_orientation: bool = True
    sync_zoom: bool = True
    cam_slot: Any = None
    sel_slot: Any = None
    vis_slot: Any = None
    dead_slot: Any = None


class MultiViewportSync(QObject):
    """多视口联动控制器（支持自由视角全同步与三视图仅同步中心/距离）"""

    def __init__(
        self,
        *,
        sync_camera: bool = True,
        sync_selection: bool = True,
        sync_visibility: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self._sync_camera = bool(sync_camera)
        self._sync_selection = bool(sync_selection)
        self._sync_visibility = bool(sync_visibility)
        self._viewports: List[_LinkedViewport] = []
        self._clip_controllers: List[ClipPlaneController] = []
        self._in_sync = False
        self._enabled = True

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)

    @property
    def viewports(self) -> List[VispySceneView]:
        return [lv.scene_view for lv in self._viewports if is_scene_alive(lv.scene_view)]

    def add_viewport(
        self,
        scene_view: VispySceneView,
        *,
        sync_orientation: bool = True,
        sync_zoom: bool = True,
    ) -> None:
        if not is_scene_alive(scene_view):
            return
        if any(lv.scene_view is scene_view for lv in self._viewports):
            return

        lv = _LinkedViewport(
            scene_view=scene_view,
            sync_orientation=bool(sync_orientation),
            sync_zoom=bool(sync_zoom),
        )
        self_ref = weakref.ref(self)
        sv_ref = weakref.ref(scene_view)

        def _on_cam(state: CameraState):
            sync = self_ref()
            src = sv_ref()
            if sync is not None and src is not None:
                sync._propagate_camera(src, state)

        def _on_sel(layer_id: str):
            sync = self_ref()
            src = sv_ref()
            if sync is not None and src is not None:
                sync._propagate_selection(src, layer_id)

        def _on_vis(layer_id: str, visible: bool):
            sync = self_ref()
            src = sv_ref()
            if sync is not None and src is not None:
                sync._propagate_visibility(src, layer_id, visible)

        def _on_dead(*_args):
            sync = self_ref()
            if sync is not None:
                sync._viewports = [x for x in sync._viewports if x is not lv]

        lv.cam_slot = _on_cam
        lv.sel_slot = _on_sel
        lv.vis_slot = _on_vis
        lv.dead_slot = _on_dead
        scene_view.cameraChanged.connect(_on_cam)
        scene_view.layerSelectionChanged.connect(_on_sel)
        scene_view.layerVisibilityChanged.connect(_on_vis)
        scene_view.destroyed.connect(_on_dead)
        self._viewports.append(lv)

    def remove_viewport(self, scene_view: VispySceneView) -> bool:
        target = None
        for lv in self._viewports:
            if lv.scene_view is scene_view:
                target = lv
                break
        if target is None:
            return False
        self._disconnect_entry(target)
        self._viewports.remove(target)
        return True

    def add_clip_controller(self, controller: ClipPlaneController) -> None:
        if controller in self._clip_controllers:
            return
        self._clip_controllers.append(controller)
        self_ref = weakref.ref(self)
        ctrl_ref = weakref.ref(controller)

        def _on_clips(planes):
            sync = self_ref()
            src = ctrl_ref()
            if sync is None or src is None or sync._in_sync or not sync._enabled:
                return
            sync._in_sync = True
            try:
                for other in list(sync._clip_controllers):
                    if other is not src:
                        other.load_list([p.to_dict() for p in planes], clear_existing=True)
            finally:
                sync._in_sync = False

        controller.clipPlanesChanged.connect(_on_clips)

    def _disconnect_entry(self, lv: _LinkedViewport) -> None:
        sv = lv.scene_view
        if is_scene_alive(sv):
            for sig, slot in (
                (sv.cameraChanged, lv.cam_slot),
                (sv.layerSelectionChanged, lv.sel_slot),
                (sv.layerVisibilityChanged, lv.vis_slot),
                (sv.destroyed, lv.dead_slot),
            ):
                if slot is not None:
                    try:
                        sig.disconnect(slot)
                    except (RuntimeError, TypeError):
                        pass

    def _propagate_camera(self, source: VispySceneView, state: CameraState) -> None:
        if not self._enabled or not self._sync_camera or self._in_sync:
            return
        self._in_sync = True
        try:
            for lv in list(self._viewports):
                target = lv.scene_view
                if target is source or not is_scene_alive(target):
                    continue
                kwargs: Dict[str, Any] = {"center": state.center}
                if lv.sync_zoom:
                    kwargs["distance"] = state.distance
                if lv.sync_orientation:
                    kwargs["elevation"] = state.elevation
                    kwargs["azimuth"] = state.azimuth
                    kwargs["fov"] = state.fov
                target.set_camera_state(**kwargs)
        finally:
            self._in_sync = False

    def _propagate_selection(self, source: VispySceneView, layer_id: str) -> None:
        if not self._enabled or not self._sync_selection or self._in_sync:
            return
        self._in_sync = True
        try:
            for lv in list(self._viewports):
                target = lv.scene_view
                if target is source or not is_scene_alive(target):
                    continue
                if layer_id == "" or target.get_layer(layer_id) is not None:
                    target.select_layer(layer_id)
        finally:
            self._in_sync = False

    def _propagate_visibility(self, source: VispySceneView, layer_id: str, visible: bool) -> None:
        if not self._enabled or not self._sync_visibility or self._in_sync:
            return
        self._in_sync = True
        try:
            for lv in list(self._viewports):
                target = lv.scene_view
                if target is source or not is_scene_alive(target):
                    continue
                if target.get_layer(layer_id) is not None:
                    target.set_layer_visible(layer_id, visible)
        finally:
            self._in_sync = False

    def detach_all(self) -> None:
        for lv in list(self._viewports):
            self._disconnect_entry(lv)
        self._viewports.clear()
        self._clip_controllers.clear()

    def destroy(self) -> None:
        self.detach_all()


# ==================== 视口交互编排器 ====================


class ViewportInteractionController(QObject):
    """将 VispySceneView 指针交互与 SurfacePicker / MeasureTool / 标注编排起来。

    支持：
    - select：单击真实表面拾取；Shift+单击追加多选；Ctrl+单击切换选中
    - box_select：拖拽矩形框选
    - measure：按当前 pick_mode 在真实表面或水平面上加点测距/角度/面积
    - annotate：在命中表面放置三维锚点标注
    - 视角变化后丢弃过期悬停/拾取请求
    """

    pickCompleted = Signal(object)  # PickResult
    hoverChanged = Signal(object)  # PickResult
    boxSelectCompleted = Signal(object)  # BoxSelectResult
    modeChanged = Signal(str)

    def __init__(
        self,
        scene_view: VispySceneView,
        *,
        picker: Optional[SurfacePicker] = None,
        measure_tool: Optional[MeasureTool] = None,
        annotation_manager: Optional[AnnotationManager] = None,
        hover_interval_ms: int = 40,
        parent=None,
    ):
        super().__init__(parent)
        self._scene_view = scene_view
        self._picker = picker if picker is not None else SurfacePicker(scene_view)
        self._measure_tool = measure_tool
        self._annotations = annotation_manager
        self._mode = "select"
        self._hover_interval_s = max(0.0, float(hover_interval_ms) / 1000.0)
        self._last_hover_ts = 0.0
        self._discarded_stale_count = 0
        self._drag_start: Optional[Tuple[float, float]] = None
        self._event_target = None
        self._installed = False
        self._pick_options = PickOptions(mode=PickMode.AUTO)

        self.install_event_filter()

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def picker(self) -> SurfacePicker:
        return self._picker

    @property
    def discarded_stale_count(self) -> int:
        return self._discarded_stale_count

    def set_mode(self, mode: str) -> None:
        m = str(mode or "select").lower()
        if m not in ("select", "box_select", "measure", "annotate", "orbit"):
            raise ValueError(f"不支持的交互模式: {mode!r}")
        if self._mode != m:
            self._mode = m
            self._drag_start = None
            self.modeChanged.emit(m)

    def set_pick_options(self, options: PickOptions) -> None:
        self._pick_options = options

    def install_event_filter(self) -> bool:
        if self._installed or not is_scene_alive(self._scene_view):
            return False
        canvas = getattr(self._scene_view, "canvas", None)
        target = getattr(canvas, "native_widget", None) if canvas is not None else None
        if target is None or not is_scene_alive(target):
            return False
        target.installEventFilter(self)
        self._event_target = target
        self._installed = True
        return True

    def uninstall_event_filter(self) -> None:
        if self._installed and self._event_target is not None and is_scene_alive(self._event_target):
            try:
                self._event_target.removeEventFilter(self)
            except (RuntimeError, TypeError):
                pass
        self._event_target = None
        self._installed = False

    def handle_click(
        self,
        screen_x: float,
        screen_y: float,
        *,
        modifiers: Qt.KeyboardModifiers = Qt.NoModifier,
        expected_camera_version: Optional[int] = None,
        annotation_text: str = "标注点",
    ) -> PickResult:
        """执行一次点击交互（便于测试与键盘/无障碍触发）"""
        opts = PickOptions(
            mode=self._pick_options.mode,
            point_radius_px=self._pick_options.point_radius_px,
            point_depth_bias_px=self._pick_options.point_depth_bias_px,
            include_translucent=self._pick_options.include_translucent,
            include_image_planes=self._pick_options.include_image_planes,
            include_hidden=self._pick_options.include_hidden,
            excluded_layer_ids=self._pick_options.excluded_layer_ids,
            selectable_layer_ids=self._pick_options.selectable_layer_ids,
            clip_planes=self._pick_options.clip_planes,
            plane_z=self._pick_options.plane_z,
            backface_culling=self._pick_options.backface_culling,
            max_distance=self._pick_options.max_distance,
            require_camera_version=expected_camera_version,
            approximate_if_sampled=self._pick_options.approximate_if_sampled,
        )

        if self._mode == "measure" and self._measure_tool is not None:
            res = self._measure_tool.add_picked_point_from_screen(screen_x, screen_y, options=opts)
            if res.reason == "stale_camera":
                self._discarded_stale_count += 1
            self.pickCompleted.emit(res)
            return res

        res = self._picker.pick_from_screen(screen_x, screen_y, opts, emit=True)
        if res.reason == "stale_camera":
            self._discarded_stale_count += 1
            self.pickCompleted.emit(res)
            return res

        if self._mode == "select":
            if modifiers & Qt.ShiftModifier:
                self._picker.apply_selection(res, mode="add")
            elif modifiers & Qt.ControlModifier:
                self._picker.apply_selection(res, mode="toggle")
            else:
                self._picker.apply_selection(res, mode="replace")
            if res.hit and res.layer_id and is_scene_alive(self._scene_view):
                self._scene_view.select_layer(res.layer_id)
        elif self._mode == "annotate" and self._annotations is not None and res.hit:
            self._annotations.add_from_pick(annotation_text, res)

        self.pickCompleted.emit(res)
        return res

    def handle_box_drag(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        *,
        additive: bool = False,
        expected_camera_version: Optional[int] = None,
    ) -> BoxSelectResult:
        opts = PickOptions(
            mode=self._pick_options.mode,
            include_translucent=self._pick_options.include_translucent,
            include_image_planes=self._pick_options.include_image_planes,
            include_hidden=self._pick_options.include_hidden,
            excluded_layer_ids=self._pick_options.excluded_layer_ids,
            selectable_layer_ids=self._pick_options.selectable_layer_ids,
            clip_planes=self._pick_options.clip_planes,
            require_camera_version=expected_camera_version,
        )
        res = self._picker.box_select(x0, y0, x1, y1, opts, update_selection=True, additive=additive)
        if res.reason == "stale_camera":
            self._discarded_stale_count += 1
        self.boxSelectCompleted.emit(res)
        return res

    def handle_hover(
        self,
        screen_x: float,
        screen_y: float,
        *,
        force: bool = False,
        expected_camera_version: Optional[int] = None,
    ) -> Optional[PickResult]:
        now = time.monotonic()
        if not force and (now - self._last_hover_ts) < self._hover_interval_s:
            return None
        self._last_hover_ts = now
        opts = PickOptions(
            mode=self._pick_options.mode,
            point_radius_px=self._pick_options.point_radius_px,
            include_translucent=self._pick_options.include_translucent,
            include_image_planes=self._pick_options.include_image_planes,
            include_hidden=self._pick_options.include_hidden,
            excluded_layer_ids=self._pick_options.excluded_layer_ids,
            selectable_layer_ids=self._pick_options.selectable_layer_ids,
            clip_planes=self._pick_options.clip_planes,
            require_camera_version=expected_camera_version,
        )
        res = self._picker.pick_from_screen(screen_x, screen_y, opts, emit=False)
        if res.reason == "stale_camera":
            self._discarded_stale_count += 1
            return res
        self.hoverChanged.emit(res)
        return res

    def eventFilter(self, watched, event) -> bool:
        if watched is not self._event_target or self._mode == "orbit":
            return False
        etype = event.type()
        if etype == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            pos = event.position()
            if self._mode == "box_select":
                self._drag_start = (float(pos.x()), float(pos.y()))
                return True
            if self._mode in ("select", "measure", "annotate"):
                self.handle_click(pos.x(), pos.y(), modifiers=event.modifiers())
                return True
        elif etype == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            if self._mode == "box_select" and self._drag_start is not None:
                x0, y0 = self._drag_start
                self._drag_start = None
                pos = event.position()
                additive = bool(event.modifiers() & Qt.ShiftModifier)
                self.handle_box_drag(x0, y0, pos.x(), pos.y(), additive=additive)
                return True
        elif etype == QEvent.MouseMove and self._mode in ("select", "measure"):
            pos = event.position()
            self.handle_hover(pos.x(), pos.y())
        return False

    def destroy(self) -> None:
        self.uninstall_event_filter()
