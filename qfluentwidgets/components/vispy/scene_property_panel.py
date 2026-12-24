# coding:utf-8
"""
三维场景图层属性绑定与面板 ScenePropertyBinder / ScenePropertyPanel

复用 M4 PropertyGrid 与 M3 状态组件（EmptyState / StatusBadge / Tag），
与 VispySceneView 双向同步选中图层的只读元数据与可编辑显示/变换属性：
- 自动跟随 layerSelectionChanged / layersChanged / layerRemoved / layerVisibilityChanged
- 监听 scene.destroyed 自动解绑并回到空态，杜绝失效对象信号崩溃
- 只读元数据：图层 ID、名称、来源、格式、源/目标坐标、轴向转换、状态、警告、世界包围盒、世界尺寸、渲染后端
- 可编辑属性：可见性、着色模式、单色、点大小（点云）、位置 XYZ、旋转 XYZ（度）、缩放 XYZ
- 写回 set_layer_visible / set_color_mode / set_layer_transform / reset_material 并即时刷新世界包围盒
- 无 Vispy 时在降级模式下完整可用
"""

from typing import Any, Dict, List, Optional, Sequence, Tuple
import math
import weakref

import numpy as np
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.font import getFont
from ...common.icon import FluentIcon
from ..widgets._m3_utils import isQtValid
from ..widgets.button import TransparentToolButton
from ..widgets.combo_box import ComboBox
from ..widgets.line_edit import LineEdit
from ..widgets.property_grid import PropertyGrid, PropertySpec, PropertyType
from ..widgets.state_view import EmptyState
from ..widgets.status_badge import StatusBadge, StatusLevel
from ..widgets.tag import Tag, TagVariant
from .scene_assets import AssetFormat, ColorMode, LayerTransform
from .scene_view import LayerStatus, SceneLayerInfo, VispySceneView, is_scene_alive


_COLOR_MODE_LABELS: Dict[ColorMode, str] = {
    ColorMode.ORIGINAL: "原始外观",
    ColorMode.SOLID: "单色覆盖",
    ColorMode.HEIGHT: "高度伪彩",
    ColorMode.INTENSITY: "强度伪彩",
    ColorMode.RGB: "原始 RGB",
    ColorMode.VERTEX: "顶点色",
}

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


_READONLY_KEYS = frozenset(
    {
        "name",
        "layer_id",
        "source",
        "asset_format",
        "status",
        "warnings",
        "render_backend",
        "source_up",
        "target_up",
        "axis_converted",
        "world_bounds",
        "world_size",
    }
)
_TRANSFORM_KEYS = (
    "pos_x", "pos_y", "pos_z",
    "rot_x", "rot_y", "rot_z",
    "scale_x", "scale_y", "scale_z",
)


def _decompose_transform(xform: LayerTransform) -> Tuple[
    Tuple[float, float, float],
    Tuple[float, float, float],
    Tuple[float, float, float],
    bool,
    str,
]:
    """Decompose LayerTransform into (position, rotation_deg_xyz, scale_xyz, editable, note).

    Matches scene_assets._euler_xyz_deg_to_mat4 convention: R = Rz(rz) @ Ry(ry) @ Rx(rx).
    Non-decomposable matrices (shear, reflection, singular scale) are flagged non-editable.
    """
    if xform.matrix is None:
        return xform.position, xform.rotation_deg, xform.scale, True, ""

    mat = np.asarray(xform.matrix, dtype=np.float64)
    if mat.shape != (4, 4) or not np.isfinite(mat).all():
        return xform.position, (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), False, "矩阵无效，已锁定只读"
    if not np.allclose(mat[3, :], [0.0, 0.0, 0.0, 1.0], atol=1e-4):
        return (
            (float(mat[0, 3]), float(mat[1, 3]), float(mat[2, 3])),
            (0.0, 0.0, 0.0),
            (1.0, 1.0, 1.0),
            False,
            "包含投影分量，无法分解为 TRS，已锁定只读",
        )

    pos = (float(mat[0, 3]), float(mat[1, 3]), float(mat[2, 3]))
    m = mat[:3, :3]
    c0, c1, c2 = m[:, 0], m[:, 1], m[:, 2]
    sx = float(np.linalg.norm(c0))
    sy = float(np.linalg.norm(c1))
    sz = float(np.linalg.norm(c2))
    if sx < 1e-9 or sy < 1e-9 or sz < 1e-9:
        return pos, (0.0, 0.0, 0.0), (max(0.001, sx), max(0.001, sy), max(0.001, sz)), False, "缩放退化（接近 0），已锁定只读"

    u0, u1, u2 = c0 / sx, c1 / sy, c2 / sz
    ortho_err = max(abs(float(np.dot(u0, u1))), abs(float(np.dot(u0, u2))), abs(float(np.dot(u1, u2))))
    if ortho_err > 1e-3:
        return pos, (0.0, 0.0, 0.0), (sx, sy, sz), False, "检测到剪切矩阵，无法无损分解为 TRS，已锁定只读"

    rot = np.column_stack((u0, u1, u2))
    det = float(np.linalg.det(rot))
    if det < 0.0:
        return pos, (0.0, 0.0, 0.0), (sx, sy, sz), False, "检测到镜像/负行列式矩阵，无法分解为正缩放 TRS，已锁定只读"

    # Inverse of R = Rz(rz) @ Ry(ry) @ Rx(rx)
    sy_sin = max(-1.0, min(1.0, float(-rot[2, 0])))
    ry = math.asin(sy_sin)
    cy = math.cos(ry)
    if abs(cy) > 1e-6:
        rx = math.atan2(float(rot[2, 1]), float(rot[2, 2]))
        rz = math.atan2(float(rot[1, 0]), float(rot[0, 0]))
    else:
        rx = math.atan2(float(-rot[1, 2]), float(rot[1, 1]))
        rz = 0.0

    def _clean_deg(rad: float) -> float:
        deg = math.degrees(rad)
        return 0.0 if abs(deg) < 1e-9 else round(deg, 6)

    return pos, (_clean_deg(rx), _clean_deg(ry), _clean_deg(rz)), (sx, sy, sz), True, ""


def _parse_solid_color_with_alpha(text: str, current_alpha: float) -> Optional[Tuple[float, float, float, float]]:
    """Parse hex/color text; preserve current_alpha when input specifies RGB only (#RGB/#RRGGBB)."""
    raw = str(text or "").strip()
    if not raw:
        return None
    qc = QColor(raw)
    if not qc.isValid():
        return None
    preserve_alpha = raw.startswith("#") and len(raw) in (4, 7)
    alpha = float(max(0.0, min(1.0, current_alpha))) if preserve_alpha else float(qc.alphaF())
    return (float(qc.redF()), float(qc.greenF()), float(qc.blueF()), alpha)


def _create_commit_hex_editor(spec: PropertySpec, parent: QWidget):
    """LineEdit that commits only on editingFinished (Enter/blur), never overwriting mid-typing."""
    editor = LineEdit(parent)
    editor.setPlaceholderText(spec.placeholder or "#RRGGBB")
    editor.setText("" if spec.value is None else str(spec.value))
    editor.setClearButtonEnabled(True)
    return (
        editor,
        lambda w=editor: str(w.text()),
        lambda v, w=editor: w.setText("" if v is None else str(v)),
        editor.editingFinished,
    )


class _ScenePropertyGrid(PropertyGrid):
    """PropertyGrid subclass that blocks external setValue() writes to readOnly metadata."""

    def __init__(self, *args, **kwargs):
        self._allow_readonly_sync = False
        super().__init__(*args, **kwargs)

    def setValue(self, key: str, value: Any, *, emitSignal: bool = True) -> bool:
        entry = self._entries.get(key)
        if entry is not None and entry.readOnly and not self._allow_readonly_sync:
            return False
        return super().setValue(key, value, emitSignal=emitSignal)


def _rgba_to_hex(rgba: Sequence[float]) -> str:
    try:
        r = int(round(max(0.0, min(1.0, float(rgba[0]))) * 255))
        g = int(round(max(0.0, min(1.0, float(rgba[1]))) * 255))
        b = int(round(max(0.0, min(1.0, float(rgba[2]))) * 255))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return "#3399f2"


def _format_bounds_pair(bounds: Optional[np.ndarray]) -> Tuple[str, str]:
    if bounds is None:
        return "—", "—"
    arr = np.asarray(bounds, dtype=np.float64)
    if arr.shape != (2, 3) or not np.isfinite(arr).all():
        return "—", "—"
    mn, mx = arr[0], arr[1]
    size = mx - mn
    bounds_text = (
        f"[{mn[0]:.3f}, {mn[1]:.3f}, {mn[2]:.3f}] ~ "
        f"[{mx[0]:.3f}, {mx[1]:.3f}, {mx[2]:.3f}]"
    )
    size_text = f"{size[0]:.3f} × {size[1]:.3f} × {size[2]:.3f}"
    return bounds_text, size_text


def _is_point_cloud_layer(info: SceneLayerInfo) -> bool:
    if info.asset_format == AssetFormat.PCD:
        return True
    return ColorMode.INTENSITY in info.available_color_modes or ColorMode.RGB in info.available_color_modes


class ScenePropertyBinder(QObject):
    """将 VispySceneView 的选中图层双向绑定到 PropertyGrid。"""

    boundLayerChanged = Signal(str)
    propertyApplied = Signal(str, str, object)  # layer_id, key, value
    sceneUnbound = Signal()

    def __init__(
        self,
        scene: Optional[VispySceneView] = None,
        property_grid: Optional[PropertyGrid] = None,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self._scene_ref: Optional[weakref.ReferenceType] = None
        self._grid_ref: Optional[weakref.ReferenceType] = None
        self._scene_connections: List[Tuple[Any, Any]] = []
        self._grid_connections: List[Tuple[Any, Any]] = []
        self._active_layer_id: str = ""
        self._syncing: bool = False
        self._destroyed_flag: bool = False

        if property_grid is not None:
            self.bindPropertyGrid(property_grid)
        if scene is not None:
            self.bindScene(scene)

    @staticmethod
    def buildSpecs() -> List[PropertySpec]:
        """构造标准三维图层属性 Schema（只读元数据 + 可编辑显示/变换）。"""
        return [
            # 只读元数据
            PropertySpec(
                key="name",
                name="名称",
                group="图层信息",
                valueType=PropertyType.TEXT,
                default="",
                readOnly=True,
            ),
            PropertySpec(
                key="layer_id",
                name="图层 ID",
                group="图层信息",
                valueType=PropertyType.TEXT,
                default="",
                readOnly=True,
            ),
            PropertySpec(
                key="source",
                name="来源",
                group="图层信息",
                valueType=PropertyType.TEXT,
                default="",
                readOnly=True,
            ),
            PropertySpec(
                key="asset_format",
                name="格式",
                group="图层信息",
                valueType=PropertyType.TEXT,
                default="",
                readOnly=True,
            ),
            PropertySpec(
                key="status",
                name="状态",
                group="图层信息",
                valueType=PropertyType.TEXT,
                default="",
                readOnly=True,
            ),
            PropertySpec(
                key="warnings",
                name="警告信息",
                group="图层信息",
                valueType=PropertyType.TEXT,
                default="无",
                readOnly=True,
            ),
            PropertySpec(
                key="render_backend",
                name="渲染后端",
                group="图层信息",
                valueType=PropertyType.TEXT,
                default="",
                readOnly=True,
            ),
            # 坐标与边界（只读）
            PropertySpec(
                key="source_up",
                name="源坐标轴",
                group="坐标与边界",
                valueType=PropertyType.TEXT,
                default="",
                readOnly=True,
            ),
            PropertySpec(
                key="target_up",
                name="目标坐标轴",
                group="坐标与边界",
                valueType=PropertyType.TEXT,
                default="",
                readOnly=True,
            ),
            PropertySpec(
                key="axis_converted",
                name="已轴向转换",
                group="坐标与边界",
                valueType=PropertyType.TEXT,
                default="否",
                readOnly=True,
            ),
            PropertySpec(
                key="world_bounds",
                name="世界包围盒",
                group="坐标与边界",
                valueType=PropertyType.TEXT,
                default="—",
                readOnly=True,
            ),
            PropertySpec(
                key="world_size",
                name="世界尺寸",
                group="坐标与边界",
                valueType=PropertyType.TEXT,
                default="—",
                readOnly=True,
            ),
            # 显示属性（可编辑）
            PropertySpec(
                key="visible",
                name="可见性",
                group="显示",
                valueType=PropertyType.BOOL,
                default=True,
            ),
            PropertySpec(
                key="color_mode",
                name="着色模式",
                group="显示",
                valueType=PropertyType.ENUM,
                default=ColorMode.ORIGINAL.value,
                options=[(m.value, _COLOR_MODE_LABELS[m]) for m in ColorMode],
            ),
            PropertySpec(
                key="solid_color",
                name="单色覆盖",
                group="显示",
                valueType=PropertyType.CUSTOM,
                default="#3399f2",
                placeholder="#RRGGBB",
                description="输入有效十六进制颜色（回车或失焦提交，保留当前透明度）。",
                editorFactory=_create_commit_hex_editor,
            ),
            PropertySpec(
                key="point_size",
                name="点大小",
                group="显示",
                valueType=PropertyType.FLOAT,
                default=3.0,
                minimum=0.5,
                maximum=50.0,
                step=0.5,
                decimals=1,
                unit="px",
            ),
            # 变换属性（可编辑）
            PropertySpec(
                key="pos_x",
                name="位置 X",
                group="变换",
                valueType=PropertyType.FLOAT,
                default=0.0,
                minimum=-1e6,
                maximum=1e6,
                step=0.1,
                decimals=3,
            ),
            PropertySpec(
                key="pos_y",
                name="位置 Y",
                group="变换",
                valueType=PropertyType.FLOAT,
                default=0.0,
                minimum=-1e6,
                maximum=1e6,
                step=0.1,
                decimals=3,
            ),
            PropertySpec(
                key="pos_z",
                name="位置 Z",
                group="变换",
                valueType=PropertyType.FLOAT,
                default=0.0,
                minimum=-1e6,
                maximum=1e6,
                step=0.1,
                decimals=3,
            ),
            PropertySpec(
                key="rot_x",
                name="旋转 X",
                group="变换",
                valueType=PropertyType.FLOAT,
                default=0.0,
                minimum=-360.0,
                maximum=360.0,
                step=1.0,
                decimals=1,
                unit="°",
            ),
            PropertySpec(
                key="rot_y",
                name="旋转 Y",
                group="变换",
                valueType=PropertyType.FLOAT,
                default=0.0,
                minimum=-360.0,
                maximum=360.0,
                step=1.0,
                decimals=1,
                unit="°",
            ),
            PropertySpec(
                key="rot_z",
                name="旋转 Z",
                group="变换",
                valueType=PropertyType.FLOAT,
                default=0.0,
                minimum=-360.0,
                maximum=360.0,
                step=1.0,
                decimals=1,
                unit="°",
            ),
            PropertySpec(
                key="scale_x",
                name="缩放 X",
                group="变换",
                valueType=PropertyType.FLOAT,
                default=1.0,
                minimum=0.001,
                maximum=1e4,
                step=0.1,
                decimals=3,
            ),
            PropertySpec(
                key="scale_y",
                name="缩放 Y",
                group="变换",
                valueType=PropertyType.FLOAT,
                default=1.0,
                minimum=0.001,
                maximum=1e4,
                step=0.1,
                decimals=3,
            ),
            PropertySpec(
                key="scale_z",
                name="缩放 Z",
                group="变换",
                valueType=PropertyType.FLOAT,
                default=1.0,
                minimum=0.001,
                maximum=1e4,
                step=0.1,
                decimals=3,
            ),
        ]

    # ------------------------------------------------------------------
    # Binding & lifecycle
    # ------------------------------------------------------------------
    def scene(self) -> Optional[VispySceneView]:
        s = self._scene_ref() if self._scene_ref is not None else None
        return s if is_scene_alive(s) else None

    def propertyGrid(self) -> Optional[PropertyGrid]:
        g = self._grid_ref() if self._grid_ref is not None else None
        return g if isQtValid(g) else None

    def activeLayerId(self) -> str:
        return self._active_layer_id

    def _disconnectSceneSignals(self):
        for sig, slot in self._scene_connections:
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._scene_connections.clear()

    def _disconnectGridSignals(self):
        for sig, slot in self._grid_connections:
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        self._grid_connections.clear()

    def bindPropertyGrid(self, grid: Optional[PropertyGrid]):
        self._disconnectGridSignals()
        if grid is None or not isQtValid(grid):
            self._grid_ref = None
            return
        self._grid_ref = weakref.ref(grid)
        if not grid.groups():
            grid.setProperties(self.buildSpecs())
        # Subscribe only to valueChanged to avoid duplicate write-back on PropertyGrid.resetProperty()
        pairs = [
            (grid.valueChanged, self._onPropertyEdited),
        ]
        for sig, slot in pairs:
            sig.connect(slot)
            self._grid_connections.append((sig, slot))
        self.refresh()

    def bindScene(self, scene: Optional[VispySceneView]):
        self._disconnectSceneSignals()
        self._scene_ref = None
        if scene is None or not is_scene_alive(scene):
            self._setActiveLayerId("")
            self.sceneUnbound.emit()
            return
        self._scene_ref = weakref.ref(scene)
        pairs = [
            (scene.layerSelectionChanged, self._onLayerSelectionChanged),
            (scene.layersChanged, self._onLayersChanged),
            (scene.layerRemoved, self._onLayerRemoved),
            (scene.layerVisibilityChanged, self._onLayerVisibilityChanged),
            (scene.destroyed, self._onSceneDestroyed),
        ]
        for sig, slot in pairs:
            sig.connect(slot)
            self._scene_connections.append((sig, slot))
        self.refresh()

    def unbind(self):
        self._disconnectSceneSignals()
        self._scene_ref = None
        self._setActiveLayerId("")
        self.sceneUnbound.emit()

    def destroy(self):
        if self._destroyed_flag:
            return
        self._destroyed_flag = True
        self._disconnectSceneSignals()
        self._disconnectGridSignals()
        self._scene_ref = None
        self._grid_ref = None
        self._active_layer_id = ""

    def _onSceneDestroyed(self, *_args):
        self._scene_connections.clear()
        self._scene_ref = None
        if self._destroyed_flag or not isQtValid(self):
            return
        self._setActiveLayerId("")
        self.sceneUnbound.emit()

    def _setActiveLayerId(self, layer_id: str):
        changed = layer_id != self._active_layer_id
        self._active_layer_id = layer_id
        if changed and isQtValid(self) and not self._destroyed_flag:
            self.boundLayerChanged.emit(layer_id)

    # ------------------------------------------------------------------
    # Scene -> PropertyGrid sync
    # ------------------------------------------------------------------
    def _onLayerSelectionChanged(self, _layer_id: str):
        self.refresh()

    def _onLayersChanged(self):
        if self._syncing:
            return
        self.refresh()

    def _onLayerRemoved(self, layer_id: str):
        if layer_id == self._active_layer_id:
            self.refresh()

    def _onLayerVisibilityChanged(self, layer_id: str, _visible: bool):
        if self._syncing:
            return
        if layer_id == self._active_layer_id:
            self.refresh()

    def _updateColorModeOptions(self, grid: PropertyGrid, modes: Sequence[ColorMode]):
        editor = grid.propertyEditor("color_mode")
        if not isinstance(editor, ComboBox):
            return
        desired = [(m.value, _COLOR_MODE_LABELS.get(m, m.value)) for m in modes] or [
            (ColorMode.ORIGINAL.value, _COLOR_MODE_LABELS[ColorMode.ORIGINAL])
        ]
        current = [(editor.itemData(i), editor.itemText(i)) for i in range(editor.count())]
        if current == desired:
            return
        editor.blockSignals(True)
        try:
            editor.clear()
            for val, label in desired:
                editor.addItem(label, userData=val)
        finally:
            editor.blockSignals(False)

    def refresh(self):
        """从当前绑定场景同步选中图层的全部元数据与属性。"""
        if self._destroyed_flag or not isQtValid(self):
            return
        scene = self.scene()
        grid = self.propertyGrid()
        if scene is None:
            self._setActiveLayerId("")
            return
        lid = scene.selected_layer_id
        info = scene.get_layer(lid) if lid else None
        if info is None:
            self._setActiveLayerId("")
            return

        self._setActiveLayerId(info.layer_id)
        if grid is None:
            return

        self._syncing = True
        try:
            self._populateGrid(grid, info)
        finally:
            self._syncing = False

    def _set_grid_value(self, grid: PropertyGrid, key: str, value: Any, *, emitSignal: bool = False):
        if isinstance(grid, _ScenePropertyGrid):
            prev = grid._allow_readonly_sync
            grid._allow_readonly_sync = True
            try:
                return grid.setValue(key, value, emitSignal=emitSignal)
            finally:
                grid._allow_readonly_sync = prev
        return grid.setValue(key, value, emitSignal=emitSignal)

    def _populateGrid(self, grid: PropertyGrid, info: SceneLayerInfo):
        bounds_text, size_text = _format_bounds_pair(info.world_bounds)
        status_text, _ = _STATUS_BADGE_MAP.get(info.status, (info.status.value, StatusLevel.INFO))
        tx_vec, rot_vec, scl_vec, xform_editable, xform_note = _decompose_transform(info.transform)

        all_warnings = list(info.warnings)
        if xform_note:
            all_warnings.append(xform_note)
        warnings_text = "无" if not all_warnings else f"{len(all_warnings)} 条：{'；'.join(all_warnings)}"
        fmt_text = info.asset_format.value.upper() if info.asset_format else "DATA"
        hex_color = _rgba_to_hex(info.solid_color)
        is_pc = _is_point_cloud_layer(info)
        can_solid = ColorMode.SOLID in info.available_color_modes

        self._updateColorModeOptions(grid, info.available_color_modes)
        grid.setPropertyVisible("point_size", is_pc)
        grid.setPropertyEnabled("solid_color", can_solid)
        for tk in _TRANSFORM_KEYS:
            grid.setPropertyEnabled(tk, xform_editable)

        ro_values = {
            "name": info.name,
            "layer_id": info.layer_id,
            "source": info.source,
            "asset_format": fmt_text,
            "status": status_text,
            "warnings": warnings_text,
            "render_backend": info.render_backend,
            "source_up": info.source_up,
            "target_up": info.target_up,
            "axis_converted": "是" if info.axis_converted else "否",
            "world_bounds": bounds_text,
            "world_size": size_text,
        }
        for key, val in ro_values.items():
            grid.setDefault(key, val)
            self._set_grid_value(grid, key, val, emitSignal=False)

        tx, ty, tz = tx_vec
        rx, ry, rz = rot_vec
        sx, sy, sz = scl_vec

        editable_defaults = {
            "visible": True,
            "color_mode": ColorMode.ORIGINAL.value,
            "solid_color": "#3399f2",
            "point_size": 3.0,
            "pos_x": 0.0,
            "pos_y": 0.0,
            "pos_z": 0.0,
            "rot_x": 0.0,
            "rot_y": 0.0,
            "rot_z": 0.0,
            "scale_x": 1.0,
            "scale_y": 1.0,
            "scale_z": 1.0,
        }
        editable_values = {
            "visible": bool(info.visible),
            "color_mode": info.color_mode.value,
            "solid_color": hex_color,
            "point_size": float(info.point_size),
            "pos_x": float(tx),
            "pos_y": float(ty),
            "pos_z": float(tz),
            "rot_x": float(rx),
            "rot_y": float(ry),
            "rot_z": float(rz),
            "scale_x": float(sx),
            "scale_y": float(sy),
            "scale_z": float(sz),
        }
        for key, default_val in editable_defaults.items():
            grid.setDefault(key, default_val)
            self._set_grid_value(grid, key, editable_values[key], emitSignal=False)

    # ------------------------------------------------------------------
    # PropertyGrid -> Scene write-back
    # ------------------------------------------------------------------
    def _onPropertyReset(self, key: str, default_value: Any):
        if self._syncing:
            return
        self._applyProperty(key, default_value)

    def _onPropertyEdited(self, key: str, value: Any):
        if self._syncing:
            return
        self._applyProperty(key, value)

    def _applyProperty(self, key: str, value: Any):
        scene = self.scene()
        grid = self.propertyGrid()
        lid = self._active_layer_id
        if scene is None or not lid:
            return
        info = scene.get_layer(lid)
        if info is None:
            return

        # Reject/rollback read-only or unknown keys without emitting propertyApplied
        if key in _READONLY_KEYS or key not in ("visible", "color_mode", "solid_color", "point_size", *_TRANSFORM_KEYS):
            if grid is not None:
                self._syncing = True
                try:
                    self._populateGrid(grid, info)
                finally:
                    self._syncing = False
            return

        self._syncing = True
        applied = False
        try:
            if key == "visible":
                applied = scene.set_layer_visible(lid, bool(value))
            elif key == "color_mode":
                mode = ColorMode(str(value).lower())
                if mode in info.available_color_modes:
                    kwargs: Dict[str, Any] = {}
                    if mode == ColorMode.SOLID:
                        kwargs["color"] = info.solid_color
                    if _is_point_cloud_layer(info):
                        kwargs["point_size"] = info.point_size
                    applied = scene.set_color_mode(lid, mode, **kwargs)
            elif key == "solid_color":
                rgba = _parse_solid_color_with_alpha(str(value), info.solid_color[3])
                if rgba is not None:
                    target_mode = (
                        ColorMode.SOLID
                        if ColorMode.SOLID in info.available_color_modes
                        else info.color_mode
                    )
                    applied = scene.set_color_mode(
                        lid,
                        target_mode,
                        color=rgba,
                        point_size=info.point_size if _is_point_cloud_layer(info) else None,
                    )
                elif grid is not None:
                    # 恢复为上次有效颜色
                    self._set_grid_value(grid, "solid_color", _rgba_to_hex(info.solid_color), emitSignal=False)
            elif key == "point_size":
                if _is_point_cloud_layer(info):
                    applied = scene.set_color_mode(
                        lid,
                        info.color_mode,
                        point_size=max(0.5, float(value)),
                    )
            elif key in _TRANSFORM_KEYS:
                tx_vec, rot_vec, scl_vec, xform_editable, _note = _decompose_transform(info.transform)
                if not xform_editable:
                    if grid is not None:
                        self._populateGrid(grid, info)
                    return
                pos = list(tx_vec)
                rot = list(rot_vec)
                scl = list(scl_vec)
                fv = float(value)
                if key == "pos_x":
                    pos[0] = fv
                elif key == "pos_y":
                    pos[1] = fv
                elif key == "pos_z":
                    pos[2] = fv
                elif key == "rot_x":
                    rot[0] = fv
                elif key == "rot_y":
                    rot[1] = fv
                elif key == "rot_z":
                    rot[2] = fv
                elif key == "scale_x":
                    scl[0] = max(0.001, fv)
                elif key == "scale_y":
                    scl[1] = max(0.001, fv)
                elif key == "scale_z":
                    scl[2] = max(0.001, fv)
                new_xform = LayerTransform(
                    position=tuple(pos),
                    rotation_deg=tuple(rot),
                    scale=tuple(scl),
                )
                applied = scene.set_layer_transform(lid, new_xform)

            if applied and grid is not None:
                updated = scene.get_layer(lid)
                if updated is not None:
                    self._populateGrid(grid, updated)
        except Exception:
            applied = False
        finally:
            self._syncing = False

        if applied and isQtValid(self) and not self._destroyed_flag:
            self.propertyApplied.emit(lid, key, value)

    # ------------------------------------------------------------------
    # Quick actions
    # ------------------------------------------------------------------
    def resetTransform(self) -> bool:
        scene = self.scene()
        lid = self._active_layer_id
        if scene is None or not lid or scene.get_layer(lid) is None:
            return False
        ok = scene.set_layer_transform(lid, LayerTransform())
        if ok:
            self.refresh()
        return ok

    def resetMaterial(self) -> bool:
        scene = self.scene()
        lid = self._active_layer_id
        if scene is None or not lid or scene.get_layer(lid) is None:
            return False
        ok = scene.reset_material(lid)
        if ok:
            self.refresh()
        return ok

    def fitActiveLayer(self) -> bool:
        scene = self.scene()
        lid = self._active_layer_id
        if scene is None or not lid or scene.get_layer(lid) is None:
            return False
        return scene.fit_layer(lid)


class ScenePropertyPanel(QWidget):
    """可复用的三维图层属性检查器面板（内置头部状态与空态切换）。"""

    boundLayerChanged = Signal(str)
    propertyApplied = Signal(str, str, object)

    def __init__(
        self,
        scene: Optional[VispySceneView] = None,
        parent: Optional[QWidget] = None,
        *,
        showSearch: bool = True,
    ):
        super().__init__(parent)
        self.setObjectName("ScenePropertyPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAccessibleName("图层属性面板")
        self._destroyed_flag = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)
        self._rootLayout = root

        # 头部标题 + 快捷操作
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)

        self.titleLabel = QLabel("属性", self)
        self.titleLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        header.addWidget(self.titleLabel, 1)

        self.formatTag = Tag("DATA", variant=TagVariant.NEUTRAL, parent=self)
        self.formatTag.hide()
        header.addWidget(self.formatTag)

        self.statusBadge = StatusBadge("就绪", level=StatusLevel.INFO, parent=self)
        self.statusBadge.hide()
        header.addWidget(self.statusBadge)

        self.fitButton = TransparentToolButton(FluentIcon.FIT_PAGE, self)
        self.fitButton.setToolTip("定位并适配选中图层")
        self.fitButton.setAccessibleName("定位选中图层")
        self.fitButton.setEnabled(False)
        header.addWidget(self.fitButton)

        self.resetMaterialButton = TransparentToolButton(FluentIcon.UPDATE, self)
        self.resetMaterialButton.setToolTip("恢复原始材质与颜色")
        self.resetMaterialButton.setAccessibleName("恢复材质")
        self.resetMaterialButton.setEnabled(False)
        header.addWidget(self.resetMaterialButton)

        self.resetTransformButton = TransparentToolButton(FluentIcon.SYNC, self)
        self.resetTransformButton.setToolTip("重置位置/旋转/缩放")
        self.resetTransformButton.setAccessibleName("重置变换")
        self.resetTransformButton.setEnabled(False)
        header.addWidget(self.resetTransformButton)

        root.addLayout(header)

        # 内容区：空态 / PropertyGrid
        self._stack = QStackedWidget(self)
        self.emptyState = EmptyState(
            title="未选择图层",
            description="加载并在左侧选择一个图层以查看和编辑其属性。",
            icon=FluentIcon.INFO,
            parent=self._stack,
        )
        self.propertyGrid = _ScenePropertyGrid(
            properties=ScenePropertyBinder.buildSpecs(),
            showSearch=showSearch,
            searchPlaceholder="搜索图层属性…",
            parent=self._stack,
        )
        self._stack.addWidget(self.emptyState)
        self._stack.addWidget(self.propertyGrid)
        root.addWidget(self._stack, 1)

        self.binder = ScenePropertyBinder(scene=None, property_grid=self.propertyGrid, parent=self)
        self.binder.boundLayerChanged.connect(self._onBoundLayerChanged)
        self.binder.propertyApplied.connect(self.propertyApplied.emit)
        self.binder.sceneUnbound.connect(self._syncHeader)

        self.fitButton.clicked.connect(self.fitActiveLayer)
        self.resetMaterialButton.clicked.connect(self.resetMaterial)
        self.resetTransformButton.clicked.connect(self.resetTransform)

        designTokens.subscribe(self, self._applyStyle)
        self._applyStyle()

        if scene is not None:
            self.bindScene(scene)
        else:
            self._syncHeader()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def bindScene(self, scene: Optional[VispySceneView]):
        self.binder.bindScene(scene)
        self._syncHeader()

    def scene(self) -> Optional[VispySceneView]:
        return self.binder.scene()

    def activeLayerId(self) -> str:
        return self.binder.activeLayerId()

    def refresh(self):
        self.binder.refresh()
        self._syncHeader()

    def resetTransform(self) -> bool:
        return self.binder.resetTransform()

    def resetMaterial(self) -> bool:
        return self.binder.resetMaterial()

    def fitActiveLayer(self) -> bool:
        return self.binder.fitActiveLayer()

    def unbind_scene(self) -> None:
        self.binder.unbind()
        self._syncHeader()

    def shutdown(self) -> None:
        if self._destroyed_flag:
            return
        self._destroyed_flag = True
        self.binder.destroy()

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _onBoundLayerChanged(self, layer_id: str):
        self._syncHeader()
        self.boundLayerChanged.emit(layer_id)

    def _syncHeader(self):
        if not isQtValid(self):
            return
        scene = self.binder.scene()
        lid = self.binder.activeLayerId()
        info = scene.get_layer(lid) if (scene is not None and lid) else None
        if info is None:
            self._stack.setCurrentWidget(self.emptyState)
            self.titleLabel.setText("属性")
            self.titleLabel.setToolTip("")
            self.formatTag.hide()
            self.statusBadge.hide()
            self.fitButton.setEnabled(False)
            self.resetMaterialButton.setEnabled(False)
            self.resetTransformButton.setEnabled(False)
            return

        self._stack.setCurrentWidget(self.propertyGrid)
        self.titleLabel.setText(info.name)
        self.titleLabel.setToolTip(f"{info.name}\n{info.source}")

        tag_text, tag_variant = _FORMAT_TAG_MAP.get(info.asset_format, ("DATA", TagVariant.NEUTRAL))
        self.formatTag.setText(tag_text)
        self.formatTag.setVariant(tag_variant)
        self.formatTag.show()

        st_text, st_level = _STATUS_BADGE_MAP.get(info.status, (info.status.value, StatusLevel.INFO))
        self.statusBadge.setText(st_text)
        self.statusBadge.setLevel(st_level)
        self.statusBadge.show()

        self.fitButton.setEnabled(True)
        self.resetMaterialButton.setEnabled(True)
        self.resetTransformButton.setEnabled(True)

    def _applyStyle(self, *_args):
        if not isQtValid(self):
            return
        bg = colorToQss(semanticColor(SemanticColor.BG_SURFACE, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        radius = designMetric("cardRadius", self, 8)
        self.setStyleSheet(
            f"#ScenePropertyPanel {{ background-color: {bg}; border: 1px solid {border}; border-radius: {radius}px; }}"
        )
        f = getFont(designMetric("formLabelFontSize", self, 13))
        f.setBold(True)
        self.titleLabel.setFont(f)
        self.titleLabel.setStyleSheet(f"color: {fg}; background: transparent;")
        # 确保状态变化后刷新
        self._syncHeader()
