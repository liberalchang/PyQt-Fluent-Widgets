# coding:utf-8
"""
交互管理器模块

实现模式化且具备完整生命周期的鼠标/键盘交互状态机：
- 区分「当前工具」「临时操作（gesture）」「选择集」
- 状态：idle / pending / moving / node_editing / box_selecting / draw_drag / draw_multi / temp_pan
- 按下 → 拖动阈值判定 → 接管指针；操作编号丢弃迟到释放事件
- 统一修饰键处理：Shift 追加，Ctrl 切换（同时按优先 Ctrl）(D02)
- 方向感知框选：左→右完全包含（contain），右→左相交（intersect）
- 拖动仅预览不改模型，Esc 完整回滚并保持原选择 (D03)
- 全部闭合/捕捉容差基于逻辑像素换算 (D10)
- 拖动建形始终使用释放点，拒绝退化形状与空历史 (D12)
- 严格分层 Esc：弹层 → 活动操作 → 绘制/节点工具回选择 → 清空选择 → 交给宿主
"""
from enum import Enum, auto
from typing import Callable, List, Optional, Set, Tuple
import math
import numpy as np
from PySide6.QtCore import QObject, Signal

from .coordinate_system import CoordinateSystem
from .selection_manager import SelectionManager
from .data_models import (
    PrimitiveData,
    LineData,
    BezierData,
    CircleData,
    RectangleData,
    PolygonData,
    MarkersData,
    StyleData,
)
from .document import HandleRef, clone_primitive_snapshot
from .geometry import (
    apply_handle_drag,
    extract_edit_handles,
    is_non_collinear_polygon,
)


class InteractionMode(Enum):
    """交互模式枚举（保留 DEFAULT 平移、MOVE 选择移动的显式调用语义）。"""
    DEFAULT = auto()            # 默认模式（平移/缩放）
    MOVE = auto()               # 选择和移动模式

    # 绘制模式
    DRAW_LINE = auto()          # 绘制多段线
    DRAW_RECTANGLE = auto()     # 绘制矩形
    DRAW_CIRCLE = auto()        # 绘制圆形
    DRAW_ELLIPSE = auto()       # 绘制椭圆
    DRAW_BEZIER = auto()        # 绘制贝塞尔曲线
    DRAW_POLYGON = auto()       # 绘制多边形
    DRAW_POINT = auto()         # 绘制点
    DRAW_STATION = auto()       # 放置站点（地图扩展）
    DRAW_PATH = auto()          # 绘制站点路径（地图扩展）

    # 高级模式
    EDIT_BEZIER = auto()        # 编辑贝塞尔曲线控制点


def _normalize_modifiers(modifiers: Optional[Set[str]]) -> Set[str]:
    if not modifiers:
        return set()
    out: Set[str] = set()
    for m in modifiers:
        s = str(m).lower()
        if s in ("control", "ctrl", "controlmodifier"):
            out.add("control")
        elif s in ("shift", "shiftmodifier"):
            out.add("shift")
        elif s in ("alt", "altmodifier", "meta"):
            out.add("alt")
    return out


class InteractionManager(QObject):
    """交互管理器类（状态机 + 临时手势 + 分层 Esc）。"""

    primitiveCreated = Signal(PrimitiveData)        # 图元创建完成
    primitiveMoved = Signal(list, float, float)     # 提交移动 (ids, total_dx, total_dy)（兼容模式下为增量并反向补偿）
    dragPreviewMoved = Signal(list, float, float)   # 拖动预览总位移 (ids, total_dx, total_dy)
    dragCancelled = Signal(list)                    # 拖动取消 (ids)
    handlePreviewUpdated = Signal(str, object)      # 手柄拖动预览 (entity_id, preview_data)
    handleCommitted = Signal(str, object)           # 手柄拖动提交 (entity_id, new_data)
    stationRequested = Signal(float, float)         # 请求创建站点 (wx, wy)
    pathRequested = Signal(str, str, object)        # 请求创建路径 (start_id, end_id, fixed_len_m_or_None)
    constraintConflict = Signal(object)             # ConstraintResult
    snapChanged = Signal(object)                    # Optional[SnapCandidate]
    panDeltaRequested = Signal(float, float)        # 临时平移屏幕位移 (dsx, dsy)
    interactionStateChanged = Signal(dict)          # 交互状态改变

    def __init__(
        self,
        coordinate_system: CoordinateSystem,
        selection_manager: SelectionManager,
        document=None,
        extension_registry=None,
    ):
        super().__init__()
        self.coordinate_system = coordinate_system
        self.selection_manager = selection_manager
        self.document = document
        self.extension_registry = extension_registry

        self._current_mode = InteractionMode.DEFAULT
        self._default_style = StyleData()
        self._create_handles = False                # 编辑辅助层开关（不生成独立点图元，D07）
        self._continuous_draw = False               # 连续绘制开关
        self._drag_threshold_px = 4.0               # 拖动判定阈值（逻辑像素）
        self._polygon_close_px = 6.0                # 多边形首点闭合半径（逻辑像素，D10）
        self._handle_hit_px = 8.0                   # 手柄命中半径（逻辑像素）
        self._snap_radius_px = 22.0                 # 捕捉半径（逻辑像素，对齐原型）
        self._snap_enabled = True
        self._ortho_enabled = False
        self._space_pressed = False
        self._legacy_incremental_move = False       # §8.1 旧实时增量兼容通道
        self._fixed_length_mm: Optional[float] = None
        self._fixed_angle_deg: Optional[float] = None
        self._world_unit = "m"
        self._on_close_popover: Optional[Callable[[], bool]] = None
        self._primitive_initializer: Optional[Callable[[PrimitiveData], None]] = None
        self._path_auto_commit_handler: Optional[Callable[..., dict]] = None
        self._auto_station_on_path: bool = True

        self._gesture_id = 0
        self._resetState()

    def _resetState(self):
        self._gesture_state = "idle"
        self._active_gesture_id = 0
        self._is_dragging = False
        self._is_box_selecting = False
        self._press_screen_pos: Optional[Tuple[float, float]] = None
        self._last_pan_screen: Optional[Tuple[float, float]] = None
        self._drag_start_pos: Optional[Tuple[float, float]] = None
        self._last_move_pos: Optional[Tuple[float, float]] = None
        self._current_pos: Optional[Tuple[float, float]] = None
        self._press_hit_id: Optional[str] = None
        self._press_was_selected = False
        self._press_modifiers: Set[str] = set()
        self._press_handle: Optional[HandleRef] = None
        self._handle_orig_data: Optional[PrimitiveData] = None
        self._orig_selection: List[str] = []
        self._points: List[Tuple[float, float]] = []
        self._path_start_station_id: Optional[str] = None
        self._snap_candidates: List[object] = []
        self._snap_index: int = 0
        self._active_snap = None
        self._last_emitted_delta: Tuple[float, float] = (0.0, 0.0)
        self._saved_state_before_pan: str = "idle"
        self._last_click_was_double_finish = False

    def _begin_gesture(self, state: str) -> int:
        self._gesture_id += 1
        self._active_gesture_id = self._gesture_id
        self._gesture_state = state
        return self._gesture_id

    @property
    def gesture_state(self) -> str:
        return self._gesture_state

    def isBusy(self) -> bool:
        return self._gesture_state in (
            "pending",
            "moving",
            "node_editing",
            "box_selecting",
            "draw_drag",
            "temp_pan",
        ) or bool(self._points)

    # ==================== 配置接口 ====================

    def setMode(self, mode: InteractionMode) -> None:
        if self.isBusy():
            self.cancelCurrentOperation()
        else:
            self._resetState()
        self._current_mode = mode

    def getMode(self) -> InteractionMode:
        return self._current_mode

    def setDefaultStyle(self, style: StyleData) -> None:
        self._default_style = style.copy()

    def getDefaultStyle(self) -> StyleData:
        return self._default_style.copy()

    def setCreateHandles(self, enabled: bool) -> None:
        self._create_handles = bool(enabled)
        self.interactionStateChanged.emit({"handles_enabled": self._create_handles})

    def getCreateHandles(self) -> bool:
        return self._create_handles

    def setContinuousDraw(self, enabled: bool) -> None:
        self._continuous_draw = bool(enabled)

    def getContinuousDraw(self) -> bool:
        return self._continuous_draw

    def setPolygonCloseRadiusPx(self, px: float) -> None:
        self._polygon_close_px = max(2.0, float(px))

    def setDragThresholdPx(self, px: float) -> None:
        self._drag_threshold_px = max(1.0, float(px))

    def setPopoverCloser(self, fn: Optional[Callable[[], bool]]) -> None:
        self._on_close_popover = fn

    def setPrimitiveInitializer(self, fn: Optional[Callable[[PrimitiveData], None]]) -> None:
        """Optional hook run on newly created PrimitiveData before committing."""
        self._primitive_initializer = fn

    def setPathAutoCommitHandler(self, fn: Optional[Callable[..., dict]]) -> None:
        """Synchronous handler used when DRAW_PATH auto-creates one or both endpoint stations."""
        self._path_auto_commit_handler = fn

    def setAutoStationOnPath(self, enabled: bool) -> None:
        """Enable/disable automatically creating stations when clicking empty space in DRAW_PATH."""
        self._auto_station_on_path = bool(enabled)

    def getAutoStationOnPath(self) -> bool:
        return bool(self._auto_station_on_path)

    def _emit_primitive_created(self, data: PrimitiveData) -> None:
        if self._primitive_initializer is not None:
            self._primitive_initializer(data)
        self.primitiveCreated.emit(data)

    def setDocumentAndExtensions(self, document, extension_registry) -> None:
        self.document = document
        self.extension_registry = extension_registry

    def setSnapEnabled(self, enabled: bool) -> None:
        self._snap_enabled = bool(enabled)
        if not self._snap_enabled:
            self._snap_candidates = []
            self._active_snap = None
            self.snapChanged.emit(None)

    def getSnapEnabled(self) -> bool:
        return self._snap_enabled

    def setOrthoEnabled(self, enabled: bool) -> None:
        self._ortho_enabled = bool(enabled)

    def getOrthoEnabled(self) -> bool:
        return self._ortho_enabled

    def setSnapRadiusPx(self, px: float) -> None:
        self._snap_radius_px = max(2.0, float(px))

    def setSpacePressed(self, pressed: bool) -> None:
        self._space_pressed = bool(pressed)
        if not self._space_pressed and self._gesture_state == "temp_pan":
            self._gesture_state = self._saved_state_before_pan
            self._last_pan_screen = None

    def setLegacyIncrementalMove(self, enabled: bool) -> None:
        """§8.1 兼容开关：True 时拖动发送增量并按累计预览量在提交时反向补偿，不重复总量。"""
        self._legacy_incremental_move = bool(enabled)

    def setPathConstraints(self, fixed_length_mm: Optional[float] = None, fixed_angle_deg: Optional[float] = None) -> None:
        self._fixed_length_mm = float(fixed_length_mm) if fixed_length_mm is not None else None
        self._fixed_angle_deg = float(fixed_angle_deg) if fixed_angle_deg is not None else None

    @property
    def active_snap(self):
        return self._active_snap

    @property
    def snap_candidates(self) -> List[object]:
        return list(self._snap_candidates)

    @property
    def path_start_station_id(self) -> Optional[str]:
        return self._path_start_station_id

    def querySnaps(self, world_x: float, world_y: float, exclude_ids: Tuple[str, ...] = ()):
        if not self._snap_enabled or self.extension_registry is None or self.document is None:
            self._snap_candidates = []
            self._active_snap = None
            self._snap_index = 0
            return None
        px_to_world = max(float(self.coordinate_system.distanceScreenToWorld(1.0)), 1e-12)
        cands = self.extension_registry.query_snaps(
            self.document,
            (world_x, world_y),
            px_to_world=px_to_world,
            radius_px=self._snap_radius_px,
            context={"exclude_ids": exclude_ids},
        )
        self._snap_candidates = cands
        self._snap_index = 0
        self._active_snap = cands[0] if cands else None
        self.snapChanged.emit(self._active_snap)
        return self._active_snap

    def cycleSnapCandidate(self):
        """Tab 循环当前捕捉半径内的候选点。"""
        if not self._snap_candidates:
            return None
        self._snap_index = (self._snap_index + 1) % len(self._snap_candidates)
        self._active_snap = self._snap_candidates[self._snap_index]
        if self._active_snap is not None:
            self._current_pos = self._active_snap.world_pos
        self.snapChanged.emit(self._active_snap)
        self.interactionStateChanged.emit({"snap_cycled": True, "snap": self._active_snap})
        return self._active_snap

    def _apply_snap_and_ortho(self, world_x: float, world_y: float, origin: Optional[Tuple[float, float]] = None) -> Tuple[float, float]:
        px, py = world_x, world_y
        if self._snap_enabled:
            cand = self.querySnaps(world_x, world_y)
            if cand is not None:
                px, py = cand.world_pos
        if self._ortho_enabled and origin is not None:
            from .engineering import apply_ortho_constraint
            px, py = apply_ortho_constraint(origin, (px, py))
        return (px, py)

    def _polar_target(self, origin: Tuple[float, float]) -> Optional[Tuple[float, float]]:
        if self._fixed_length_mm is None or self._fixed_angle_deg is None:
            return None
        from .engineering import parse_polar_endpoint
        return parse_polar_endpoint(origin, self._fixed_length_mm, self._fixed_angle_deg, length_unit="mm", world_unit=self._world_unit)

    # ==================== 手柄查询 ====================

    def getActiveHandles(self) -> List[HandleRef]:
        """返回当前选中对象（或开启编辑辅助层时）的临时控制手柄列表。"""
        selected = self.selection_manager.getSelectedPrimitives()
        if len(selected) != 1:
            return []
        if not (self._create_handles or self._current_mode == InteractionMode.EDIT_BEZIER):
            return []
        prim = self.selection_manager.layer_manager.getPrimitive(selected[0])
        if prim is None or prim.data.locked:
            return []
        lyr = self.selection_manager.layer_manager.getLayer(prim.layer_id)
        if lyr is None or not lyr.visible or lyr.locked:
            return []
        return extract_edit_handles(prim.data)

    def pickHandle(self, world_x: float, world_y: float) -> Optional[HandleRef]:
        handles = self.getActiveHandles()
        if not handles:
            return None
        tol = self.coordinate_system.distanceScreenToWorld(self._handle_hit_px)
        best: Optional[HandleRef] = None
        best_d = tol
        for h in handles:
            d = math.hypot(world_x - h.world_pos[0], world_y - h.world_pos[1])
            if d <= best_d:
                best_d = d
                best = h
        return best

    # ==================== 鼠标事件 ====================

    def handleMousePress(
        self,
        screen_x: float,
        screen_y: float,
        button: str = "left",
        modifiers: set = None,
    ) -> dict:
        mods = _normalize_modifiers(modifiers)
        world_x, world_y = self.coordinate_system.screenToWorld(screen_x, screen_y)
        self._current_pos = (world_x, world_y)
        self._last_click_was_double_finish = False

        if button == "middle" or (button == "left" and self._space_pressed):
            self._saved_state_before_pan = self._gesture_state if self._gesture_state != "temp_pan" else self._saved_state_before_pan
            self._begin_gesture("temp_pan")
            self._press_screen_pos = (screen_x, screen_y)
            self._last_pan_screen = (screen_x, screen_y)
            return {"handled": True, "action": "temp_pan_start"}

        if button != "left":
            return {"handled": False}

        if self._current_mode == InteractionMode.DEFAULT:
            return {"handled": False}

        if self._current_mode in (InteractionMode.MOVE, InteractionMode.EDIT_BEZIER):
            return self._handleSelectPress(screen_x, screen_y, world_x, world_y, mods)

        if self._current_mode in (
            InteractionMode.DRAW_RECTANGLE,
            InteractionMode.DRAW_CIRCLE,
            InteractionMode.DRAW_ELLIPSE,
        ):
            wx, wy = self._apply_snap_and_ortho(world_x, world_y)
            self._current_pos = (wx, wy)
            self._begin_gesture("draw_drag")
            self._is_dragging = True
            self._press_screen_pos = (screen_x, screen_y)
            self._drag_start_pos = (wx, wy)
            self._points = [(wx, wy)]
            return {"handled": True, "action": "start_draw_drag", "gesture_id": self._active_gesture_id}

        if self._current_mode in (InteractionMode.DRAW_LINE, InteractionMode.DRAW_BEZIER):
            origin = self._points[-1] if self._points else None
            wx, wy = self._apply_snap_and_ortho(world_x, world_y, origin=origin)
            self._current_pos = (wx, wy)
            if not self._points:
                self._begin_gesture("draw_multi")
            self._points.append((wx, wy))
            return {"handled": True, "action": "add_point"}

        if self._current_mode == InteractionMode.DRAW_POLYGON:
            origin = self._points[-1] if self._points else None
            return self._handlePolygonPress(world_x, world_y, origin=origin)

        if self._current_mode == InteractionMode.DRAW_POINT:
            wx, wy = self._apply_snap_and_ortho(world_x, world_y)
            return self._createPoint(wx, wy)

        if self._current_mode == InteractionMode.DRAW_STATION:
            wx, wy = self._apply_snap_and_ortho(world_x, world_y)
            self.stationRequested.emit(wx, wy)
            return {"handled": True, "created": True, "type": "station", "pos": (wx, wy)}

        if self._current_mode == InteractionMode.DRAW_PATH:
            return self._handlePathPress(world_x, world_y)

        return {"handled": False}

    def _handleSelectPress(
        self,
        screen_x: float,
        screen_y: float,
        world_x: float,
        world_y: float,
        mods: Set[str],
    ) -> dict:
        self._orig_selection = self.selection_manager.getSelectedPrimitives()
        self._press_screen_pos = (screen_x, screen_y)
        self._drag_start_pos = (world_x, world_y)
        self._last_move_pos = (world_x, world_y)
        self._press_modifiers = mods

        # 1. 优先命中编辑手柄
        handle = self.pickHandle(world_x, world_y)
        if handle is not None:
            prim = self.selection_manager.layer_manager.getPrimitive(handle.entity_id)
            if prim is not None:
                self._press_handle = handle
                self._handle_orig_data = clone_primitive_snapshot(prim.data)
                self._begin_gesture("node_editing")
                self._is_dragging = True
                return {"handled": True, "action": "handle_drag_start", "handle": handle}

        # 2. 命中可编辑图元（Alt 循环候选）
        if "alt" in mods:
            hit_id = self.selection_manager.cyclePick(world_x, world_y)
        else:
            hit_id = self.selection_manager.pickPrimitive(world_x, world_y)

        self._press_handle = None
        self._handle_orig_data = None
        self._press_hit_id = hit_id
        self._press_was_selected = bool(hit_id and self.selection_manager.isSelected(hit_id))

        # 进入 pending 判定态，按下瞬间不清空原选择（满足 §4.1/§4.2）
        self._begin_gesture("pending")
        return {"handled": True, "action": "pending", "hit_id": hit_id}

    def handleMouseMove(self, screen_x: float, screen_y: float) -> dict:
        world_x, world_y = self.coordinate_system.screenToWorld(screen_x, screen_y)
        self._current_pos = (world_x, world_y)

        if self._current_mode == InteractionMode.DEFAULT:
            return {"handled": False}

        if self._gesture_state == "temp_pan":
            if self._last_pan_screen is not None:
                dsx = screen_x - self._last_pan_screen[0]
                dsy = screen_y - self._last_pan_screen[1]
                self._last_pan_screen = (screen_x, screen_y)
                if abs(dsx) > 1e-6 or abs(dsy) > 1e-6:
                    self.panDeltaRequested.emit(dsx, dsy)
            return {"handled": True, "temp_pan": True}

        if self._gesture_state == "node_editing" and self._press_handle and self._handle_orig_data:
            preview = apply_handle_drag(self._handle_orig_data, self._press_handle, (world_x, world_y))
            self.handlePreviewUpdated.emit(self._press_handle.entity_id, preview)
            return {"handled": True, "node_editing": True, "preview": True}

        if self._gesture_state == "pending" and self._press_screen_pos is not None:
            moved_px = math.hypot(screen_x - self._press_screen_pos[0], screen_y - self._press_screen_pos[1])
            if moved_px >= self._drag_threshold_px:
                if self._press_hit_id is not None:
                    # 拖动对象：若按下对象尚未选中，则选中它；已选中则保留多选！
                    if not self._press_was_selected:
                        self.selection_manager.selectPrimitive(self._press_hit_id, append=False)
                    self._gesture_state = "moving"
                    self._is_dragging = True
                else:
                    # 空白拖动 → 框选
                    self._gesture_state = "box_selecting"
                    self._is_box_selecting = True
            else:
                return {"handled": True, "pending": True}

        if self._gesture_state == "moving" and self._drag_start_pos:
            total_dx = world_x - self._drag_start_pos[0]
            total_dy = world_y - self._drag_start_pos[1]
            self._last_move_pos = (world_x, world_y)
            selected_ids = self.selection_manager.getSelectedPrimitives()
            if selected_ids and (abs(total_dx) > 1e-9 or abs(total_dy) > 1e-9):
                if self._legacy_incremental_move:
                    inc_dx = total_dx - self._last_emitted_delta[0]
                    inc_dy = total_dy - self._last_emitted_delta[1]
                    if abs(inc_dx) > 1e-9 or abs(inc_dy) > 1e-9:
                        self._last_emitted_delta = (total_dx, total_dy)
                        self.primitiveMoved.emit(selected_ids, inc_dx, inc_dy)
                else:
                    self.dragPreviewMoved.emit(selected_ids, total_dx, total_dy)
            return {"handled": True, "moving": True, "dx": total_dx, "dy": total_dy, "preview": True}

        if self._gesture_state == "box_selecting" and self._drag_start_pos:
            return {"handled": True, "box_selecting": True, "preview": True}

        if self._gesture_state == "draw_drag" and self._is_dragging:
            return {"handled": True, "preview": True}

        if self._current_mode == InteractionMode.DRAW_PATH:
            excl = (self._path_start_station_id,) if self._path_start_station_id else ()
            if self._points and self._fixed_length_mm is not None and self._fixed_angle_deg is not None:
                try:
                    target = self._polar_target(self._points[0])
                    if target is not None:
                        self._current_pos = target
                        self.querySnaps(target[0], target[1], exclude_ids=excl)
                        return {"handled": True, "preview": True, "polar": True}
                except ValueError:
                    pass
            cand = self.querySnaps(world_x, world_y, exclude_ids=excl)
            raw_pos = cand.world_pos if cand is not None else (float(world_x), float(world_y))
            if self._points and (self._fixed_length_mm is not None or self._fixed_angle_deg is not None):
                if cand is not None and cand.source == "station":
                    self._current_pos = cand.world_pos
                else:
                    constrained = self._constrain_path_endpoint(self._points[0], raw_pos)
                    if constrained is not None:
                        self._current_pos = constrained
                    else:
                        self._current_pos = raw_pos
            elif cand is not None:
                self._current_pos = cand.world_pos
            elif self._ortho_enabled and self._points:
                from .engineering import apply_ortho_constraint
                self._current_pos = apply_ortho_constraint(self._points[0], (world_x, world_y))
            return {"handled": True, "preview": True}

        if self._current_mode in (
            InteractionMode.DRAW_LINE,
            InteractionMode.DRAW_BEZIER,
            InteractionMode.DRAW_POLYGON,
        ) and self._points:
            px, py = self._apply_snap_and_ortho(world_x, world_y, origin=self._points[-1])
            self._current_pos = (px, py)
            return {"handled": True, "preview": True}

        return {"handled": False}

    def handleMouseRelease(
        self,
        screen_x: float,
        screen_y: float,
        button: str = "left",
        modifiers: set = None,
        gesture_id: Optional[int] = None,
    ) -> dict:
        if gesture_id is not None and gesture_id != self._active_gesture_id:
            return {"handled": False, "stale": True}

        world_x, world_y = self.coordinate_system.screenToWorld(screen_x, screen_y)
        self._current_pos = (world_x, world_y)
        mods = _normalize_modifiers(modifiers) if modifiers is not None else self._press_modifiers

        if (button == "middle" or self._space_pressed) and self._gesture_state == "temp_pan":
            self._gesture_state = self._saved_state_before_pan if self._points else "idle"
            self._press_screen_pos = None
            self._last_pan_screen = None
            return {"handled": True, "action": "temp_pan_end"}

        if button != "left":
            return {"handled": False}

        if self._gesture_state == "node_editing" and self._press_handle and self._handle_orig_data:
            updated = apply_handle_drag(self._handle_orig_data, self._press_handle, (world_x, world_y))
            eid = self._press_handle.entity_id
            self._resetState()
            self.handleCommitted.emit(eid, updated)
            return {"handled": True, "node_edited": True, "id": eid}

        if self._gesture_state == "pending":
            hit_id = self._press_hit_id
            self._resetState()
            if hit_id is not None:
                # 修饰键规则：Ctrl 切换优先于 Shift 追加 (D02)
                if "control" in mods:
                    self.selection_manager.togglePrimitive(hit_id)
                elif "shift" in mods:
                    self.selection_manager.selectPrimitive(hit_id, append=True)
                else:
                    self.selection_manager.selectPrimitive(hit_id, append=False)
                return {"handled": True, "selected": True, "id": hit_id}
            else:
                # 空白单击：若未按 Shift/Ctrl，清空选择；否则保留原选择 (D02)
                if "control" not in mods and "shift" not in mods:
                    self.selection_manager.clearSelection()
                    return {"handled": True, "cleared": True}
                return {"handled": True, "preserved": True}

        if self._gesture_state == "moving" and self._drag_start_pos:
            total_dx = world_x - self._drag_start_pos[0]
            total_dy = world_y - self._drag_start_pos[1]
            selected_ids = self.selection_manager.getSelectedPrimitives()
            emitted_prev = self._last_emitted_delta
            legacy_inc = self._legacy_incremental_move
            self._resetState()
            if legacy_inc:
                rem_dx = total_dx - emitted_prev[0]
                rem_dy = total_dy - emitted_prev[1]
                if selected_ids and (abs(rem_dx) > 1e-6 or abs(rem_dy) > 1e-6):
                    self.primitiveMoved.emit(selected_ids, rem_dx, rem_dy)
                return {"handled": True, "moved": abs(total_dx) > 1e-6 or abs(total_dy) > 1e-6, "dx": total_dx, "dy": total_dy}
            if selected_ids and (abs(total_dx) > 1e-6 or abs(total_dy) > 1e-6):
                self.primitiveMoved.emit(selected_ids, total_dx, total_dy)
                return {"handled": True, "moved": True, "dx": total_dx, "dy": total_dy}
            return {"handled": True, "moved": False}

        if self._gesture_state == "box_selecting" and self._drag_start_pos:
            x1, y1 = self._drag_start_pos
            x2, y2 = world_x, world_y
            mode = "contain" if x2 >= x1 else "intersect"
            if "control" in mods:
                op = "toggle"
            elif "shift" in mods:
                op = "union"
            else:
                op = "replace"
            self._resetState()
            selected_ids = self.selection_manager.boxSelect(x1, y1, x2, y2, mode=mode, op=op)
            self.interactionStateChanged.emit({"box_select_end": True, "mode": mode})
            return {"handled": True, "selected": True, "count": len(selected_ids), "mode": mode}

        if self._gesture_state == "draw_drag" and self._is_dragging:
            self._is_dragging = False
            if self._current_mode == InteractionMode.DRAW_RECTANGLE:
                return self._finishRectangle()
            if self._current_mode == InteractionMode.DRAW_CIRCLE:
                return self._finishCircle()
            if self._current_mode == InteractionMode.DRAW_ELLIPSE:
                return self._finishEllipse()

        return {"handled": False}

    def handleDoubleClick(self, screen_x: float, screen_y: float) -> dict:
        if self._current_mode in (
            InteractionMode.DRAW_LINE,
            InteractionMode.DRAW_BEZIER,
            InteractionMode.DRAW_POLYGON,
        ):
            # 去掉双击第二次按下可能产生的重复尾点
            if len(self._points) >= 2:
                px, py = self.coordinate_system.screenToWorld(screen_x, screen_y)
                last = self._points[-1]
                prev = self._points[-2]
                dup_tol = self.coordinate_system.distanceScreenToWorld(2.5)
                if math.hypot(last[0] - prev[0], last[1] - prev[1]) <= dup_tol:
                    self._points.pop()
                elif math.hypot(last[0] - px, last[1] - py) <= dup_tol and len(self._points) >= (
                    3 if self._current_mode == InteractionMode.DRAW_POLYGON else 2
                ):
                    pass
            self._last_click_was_double_finish = True
            if self._current_mode == InteractionMode.DRAW_LINE:
                return self._finishLine()
            if self._current_mode == InteractionMode.DRAW_BEZIER:
                return self._finishBezier()
            if self._current_mode == InteractionMode.DRAW_POLYGON:
                return self._finishPolygon()
        return {"handled": False}

    # ==================== 键盘与取消分层 ====================

    def handleBackspace(self) -> bool:
        """多点绘制中撤回最后一个草稿点。"""
        if self._current_mode in (
            InteractionMode.DRAW_LINE,
            InteractionMode.DRAW_BEZIER,
            InteractionMode.DRAW_POLYGON,
        ) and self._points:
            self._points.pop()
            if not self._points:
                self._gesture_state = "idle"
            self.interactionStateChanged.emit({"draft_updated": True, "count": len(self._points)})
            return True
        return False

    def handleEnter(self) -> dict:
        if self._current_mode == InteractionMode.DRAW_LINE and len(self._points) >= 2:
            return self._finishLine()
        if self._current_mode == InteractionMode.DRAW_BEZIER and len(self._points) >= 2:
            return self._finishBezier()
        if self._current_mode == InteractionMode.DRAW_POLYGON and len(self._points) >= 3:
            return self._finishPolygon()
        return {"handled": False}

    def handleEscape(self) -> bool:
        """严格分层 Esc，每次只消耗一层。返回 True 表示已消费。"""
        # 1. 关闭弹层/取色器
        if self._on_close_popover is not None and self._on_close_popover():
            return True
        # 2. 取消活动手势或未完成草稿
        if self.isBusy():
            self.cancelCurrentOperation()
            return True
        # 3. 退出空闲绘制/节点编辑工具回选择
        if self._current_mode not in (InteractionMode.DEFAULT, InteractionMode.MOVE):
            self._current_mode = InteractionMode.MOVE
            self.interactionStateChanged.emit({"mode_reset_to_select": True})
            return True
        # 4. 清空选择
        if self.selection_manager.getSelectedPrimitives():
            self.selection_manager.clearSelection()
            return True
        # 5. 交给宿主
        return False

    def cancelCurrentOperation(self) -> None:
        """取消当前活动操作（可重复调用；回滚拖动/手柄预览并保持原选择，D03）。"""
        was_moving = self._gesture_state == "moving"
        was_node = self._gesture_state == "node_editing"
        orig_sel = list(self._orig_selection)
        handle_eid = self._press_handle.entity_id if self._press_handle else None
        handle_orig = self._handle_orig_data
        self._resetState()
        if was_moving:
            self.dragCancelled.emit(orig_sel or self.selection_manager.getSelectedPrimitives())
        elif was_node and handle_eid and handle_orig is not None:
            self.handlePreviewUpdated.emit(handle_eid, handle_orig)
        self.interactionStateChanged.emit({"cancelled": True})

    # ==================== 预览 ====================

    def getCurrentPreview(self) -> Optional[dict]:
        if not self._current_pos:
            return None
        if self._gesture_state == "box_selecting" and self._drag_start_pos:
            x1, y1 = self._drag_start_pos
            x2, y2 = self._current_pos
            return {
                "type": "box_select",
                "x1": x1,
                "y1": y1,
                "x2": x2,
                "y2": y2,
                "mode": "contain" if x2 >= x1 else "intersect",
            }
        if self._current_mode == InteractionMode.DRAW_LINE and self._points:
            return {"type": "line", "points": self._points + [self._current_pos]}
        if self._current_mode == InteractionMode.DRAW_RECTANGLE and self._gesture_state == "draw_drag" and self._points:
            x1, y1 = self._points[0]
            x2, y2 = self._current_pos
            return {"type": "rectangle", "x1": min(x1, x2), "y1": min(y1, y2), "width": abs(x2 - x1), "height": abs(y2 - y1)}
        if self._current_mode == InteractionMode.DRAW_CIRCLE and self._gesture_state == "draw_drag" and self._points:
            c = self._points[0]
            r = math.hypot(self._current_pos[0] - c[0], self._current_pos[1] - c[1])
            return {"type": "circle", "center": c, "radius": (r, r)}
        if self._current_mode == InteractionMode.DRAW_ELLIPSE and self._gesture_state == "draw_drag" and self._points:
            c = self._points[0]
            return {"type": "ellipse", "center": c, "radius": (abs(self._current_pos[0] - c[0]), abs(self._current_pos[1] - c[1]))}
        if self._current_mode == InteractionMode.DRAW_BEZIER and self._points:
            return {"type": "bezier", "points": self._points + [self._current_pos]}
        if self._current_mode == InteractionMode.DRAW_POLYGON and self._points:
            return {"type": "polygon", "points": self._points + [self._current_pos]}
        if self._current_mode == InteractionMode.DRAW_PATH and self._points:
            return {
                "type": "path",
                "points": [self._points[0], self._current_pos],
                "start_station_id": self._path_start_station_id,
                "start_is_auto": self._path_start_station_id is None,
                "snap": self._active_snap,
            }
        return None

    # ==================== 内部绘制完成 ====================

    def _constrain_path_endpoint(
        self,
        origin: Tuple[float, float],
        raw_end: Tuple[float, float],
    ) -> Optional[Tuple[float, float]]:
        """Apply single-axis path constraint (length-only or angle-only) to a free endpoint."""
        from .engineering import apply_ortho_constraint, convert_length

        ox, oy = float(origin[0]), float(origin[1])
        ex, ey = float(raw_end[0]), float(raw_end[1])
        if self._ortho_enabled and self._fixed_angle_deg is None:
            ex, ey = apply_ortho_constraint(origin, (ex, ey))

        if self._fixed_length_mm is not None and self._fixed_angle_deg is None:
            fixed_len_w = convert_length(self._fixed_length_mm, "mm", self._world_unit)
            if not math.isfinite(fixed_len_w) or fixed_len_w <= 0:
                return None
            dx, dy = ex - ox, ey - oy
            dist = math.hypot(dx, dy)
            if dist < 1e-6:
                return None
            return (ox + (dx / dist) * fixed_len_w, oy + (dy / dist) * fixed_len_w)

        if self._fixed_angle_deg is not None and self._fixed_length_mm is None:
            if not math.isfinite(self._fixed_angle_deg):
                return None
            rad = math.radians(self._fixed_angle_deg)
            ux, uy = math.cos(rad), math.sin(rad)
            proj = (ex - ox) * ux + (ey - oy) * uy
            if proj <= 1e-4:
                return None
            return (ox + ux * proj, oy + uy * proj)

        return (ex, ey)

    def _evaluate_path_constraints(
        self,
        start_id: Optional[str],
        start_pos: Tuple[float, float],
        end_id: Optional[str],
        end_pos: Tuple[float, float],
        fixed_len_m: Optional[float],
    ):
        """Run all registered ConstraintProviders for existing or auto-station paths."""
        from .extensions import ConstraintResult

        if self.extension_registry is None or self.document is None:
            return None
        all_issues = []
        payload = {
            "start_station_id": start_id,
            "end_station_id": end_id,
            "origin": start_pos,
            "point": end_pos,
            "fixed_length_m": fixed_len_m,
            "fixed_angle_deg": self._fixed_angle_deg,
        }
        for cp in self.extension_registry.constraints:
            cres = cp.evaluate(self.document, payload)
            if not cres.ok:
                all_issues.extend(cres.issues)
        if all_issues:
            return ConstraintResult(ok=False, issues=all_issues)
        return None

    def _handlePathPress(self, world_x: float, world_y: float) -> dict:
        """路径工具：优先捕捉合法站点；未命中站点时按需自动创建起点/终点站（原子撤销 + 完整约束校验）。"""
        from .engineering import apply_ortho_constraint, convert_length

        excl = (self._path_start_station_id,) if self._path_start_station_id else ()
        cand = self.querySnaps(world_x, world_y, exclude_ids=excl)

        # 第一击：确定起点（优先吸附已有站点，否则记录草稿坐标等待终点点击后原子建站）
        if not self._points:
            if cand is not None and cand.source == "station" and cand.target_entity_id:
                self._path_start_station_id = cand.target_entity_id
                self._points = [cand.world_pos]
                self._current_pos = cand.world_pos
                self._begin_gesture("draw_multi")
                self.interactionStateChanged.emit({"path_start": cand.target_entity_id, "snap": cand})
                return {"handled": True, "action": "path_start", "start_station_id": cand.target_entity_id, "snap": cand}
            if not self._auto_station_on_path:
                return {"handled": False, "error": "请先点击合法站点作为路径起点"}
            start_pos = cand.world_pos if cand is not None else (float(world_x), float(world_y))
            self._path_start_station_id = None
            self._points = [start_pos]
            self._current_pos = start_pos
            self._begin_gesture("draw_multi")
            self.interactionStateChanged.emit({"path_start": None, "path_start_auto": True, "start_pos": start_pos, "snap": cand})
            return {"handled": True, "action": "path_start", "start_station_id": None, "start_is_auto": True, "start_pos": start_pos, "snap": cand}

        # 第二击：确定终点（优先站点吸附与定长/定角约束，未命中站点且允许时自动建站）
        start_id = self._path_start_station_id
        start_pos = self._points[0]
        fixed_len_m = (
            convert_length(self._fixed_length_mm, "mm", self._world_unit)
            if self._fixed_length_mm is not None
            else None
        )
        end_station_id: Optional[str] = None
        end_pos: Optional[Tuple[float, float]] = None

        if cand is not None and cand.source == "station" and cand.target_entity_id:
            # 显式点击/吸附已有站点：必须对该站点执行完整定长/定角/重复校验
            end_station_id = cand.target_entity_id
            end_pos = cand.world_pos
            self._current_pos = end_pos
        elif self._fixed_length_mm is not None and self._fixed_angle_deg is not None:
            target = self._polar_target(start_pos)
            if target is not None:
                c2 = self.querySnaps(target[0], target[1], exclude_ids=excl)
                if c2 is not None and c2.source == "station" and c2.target_entity_id:
                    cand = c2
                    end_station_id = c2.target_entity_id
                    end_pos = c2.world_pos
                    self._current_pos = end_pos
                elif self._auto_station_on_path:
                    end_pos = (float(target[0]), float(target[1]))
                    self._current_pos = end_pos
        elif self._auto_station_on_path:
            raw_end = cand.world_pos if cand is not None else (float(world_x), float(world_y))
            if self._fixed_length_mm is not None or self._fixed_angle_deg is not None:
                constrained = self._constrain_path_endpoint(start_pos, raw_end)
                if constrained is None:
                    msg = (
                        "点击方向与指定角度相反或重合，请沿指定角度方向选点"
                        if self._fixed_angle_deg is not None
                        else "无法按指定长度确定终点位置，请重新选点"
                    )
                    return {"handled": False, "error": msg}
                c2 = self.querySnaps(constrained[0], constrained[1], exclude_ids=excl)
                if c2 is not None and c2.source == "station" and c2.target_entity_id:
                    cand = c2
                    end_station_id = c2.target_entity_id
                    end_pos = c2.world_pos
                else:
                    end_pos = (float(constrained[0]), float(constrained[1]))
                self._current_pos = end_pos
            else:
                if self._ortho_enabled:
                    raw_end = apply_ortho_constraint(start_pos, raw_end)
                end_pos = (float(raw_end[0]), float(raw_end[1]))

        if not end_station_id and end_pos is None:
            return {"handled": False, "error": "未捕捉到合法终点站点"}

        resolved_end_pos = end_pos if end_pos is not None else (float(world_x), float(world_y))

        # 重合校验（避免 0 长路径或孤立站）
        if (start_id is None or end_station_id is None) and math.hypot(resolved_end_pos[0] - start_pos[0], resolved_end_pos[1] - start_pos[1]) < 1e-4:
            return {"handled": False, "error": "起点和终点位置重合，无法创建路径"}

        # 统一执行全部注册的 ConstraintProvider 校验（两端已有站与任意端自动建站一致！）
        conflict = self._evaluate_path_constraints(start_id, start_pos, end_station_id, resolved_end_pos, fixed_len_m)
        if conflict is not None:
            self.constraintConflict.emit(conflict)
            return {"handled": True, "created": False, "conflict": conflict}

        # 两个端点均为已有站点：保留既有 pathRequested 信号路径
        if start_id is not None and end_station_id is not None:
            self._resetState()
            self.pathRequested.emit(start_id, end_id := end_station_id, fixed_len_m)
            return {"handled": True, "created": True, "type": "path", "start_station_id": start_id, "end_station_id": end_id}

        # 至少一端需要自动建站：经同步原子提交处理器写入
        if self._path_auto_commit_handler is not None:
            res = self._path_auto_commit_handler(start_id, start_pos, end_station_id, resolved_end_pos, fixed_len_m)
            if res.get("created"):
                self._resetState()
                return {
                    "handled": True,
                    "created": True,
                    "type": "path",
                    "path_id": res.get("path_id"),
                    "start_station_id": res.get("start_station_id"),
                    "end_station_id": res.get("end_station_id"),
                    "auto_created_station_ids": res.get("auto_created_station_ids", []),
                }
            return {"handled": True, "created": False, "error": res.get("error")}

        return {"handled": False, "error": "未配置自动建站提交处理器"}

    def confirmPathWithConstraint(self, override_length_m: Optional[float] = None) -> dict:
        """在当前路径起点与已输入定长/定角条件下确认终点（支持 §7.3 键盘 Enter 确认）。"""
        if self._current_mode != InteractionMode.DRAW_PATH or not self._points:
            return {"handled": False}
        orig_len = self._fixed_length_mm
        if override_length_m is not None:
            self._fixed_length_mm = float(override_length_m) * 1000.0
        try:
            target = self._polar_target(self._points[0]) if self._fixed_length_mm is not None and self._fixed_angle_deg is not None else self._current_pos
            if target is None:
                return {"handled": False, "error": "缺少目标位置或定长/定角参数"}
            return self._handlePathPress(target[0], target[1])
        finally:
            self._fixed_length_mm = orig_len

    def _handlePolygonPress(self, world_x: float, world_y: float, origin: Optional[Tuple[float, float]] = None) -> dict:
        if not self._points:
            wx, wy = self._apply_snap_and_ortho(world_x, world_y)
            self._begin_gesture("draw_multi")
            self._points.append((wx, wy))
            return {"handled": True, "action": "start_polygon"}

        start_point = self._points[0]
        dist = math.hypot(world_x - start_point[0], world_y - start_point[1])
        # D10: 闭合半径使用逻辑像素换算（默认 6 px）
        close_tol = self.coordinate_system.distanceScreenToWorld(self._polygon_close_px)
        if dist <= close_tol and len(self._points) >= 3:
            return self._finishPolygon()

        wx, wy = self._apply_snap_and_ortho(world_x, world_y, origin=origin)
        self._points.append((wx, wy))
        return {"handled": True, "action": "add_vertex"}

    def _createPoint(self, x: float, y: float) -> dict:
        data = MarkersData(
            positions=np.array([[x, y]], dtype=np.float32),
            sizes=np.array([self._default_style.pointSize]),
            style=self._default_style.copy(),
            with_handles=self._create_handles,
        )
        self._emit_primitive_created(data)
        return {"handled": True, "created": True, "type": "point"}

    def _finishLine(self) -> dict:
        pts = list(self._points)
        if len(pts) < 2:
            self._resetState()
            return {"handled": False, "error": "Not enough points"}
        # Reject all-identical points
        distinct = { (round(p[0], 9), round(p[1], 9)) for p in pts }
        if len(distinct) < 2:
            self._resetState()
            return {"handled": False, "error": "Degenerate line"}
        data = LineData(
            points=np.array(pts, dtype=np.float64),
            style=self._default_style.copy(),
            with_handles=self._create_handles,
        )
        self._resetState()
        self._emit_primitive_created(data)
        return {"handled": True, "created": True, "type": "line"}

    def _finishRectangle(self) -> dict:
        if not self._points or not self._current_pos:
            self._resetState()
            return {"handled": False}
        x1, y1 = self._points[0]
        x2, y2 = self._current_pos
        w, h = abs(x2 - x1), abs(y2 - y1)
        if not (math.isfinite(w) and math.isfinite(h)) or w < 1e-6 or h < 1e-6:
            self._resetState()
            return {"handled": False, "error": "Size too small"}
        data = RectangleData(
            pos=(min(x1, x2), min(y1, y2)),
            size=(w, h),
            style=self._default_style.copy(),
            with_handles=self._create_handles,
        )
        self._resetState()
        self._emit_primitive_created(data)
        return {"handled": True, "created": True, "type": "rectangle"}

    def _finishCircle(self) -> dict:
        if not self._points or not self._current_pos:
            self._resetState()
            return {"handled": False}
        center = self._points[0]
        radius = math.hypot(self._current_pos[0] - center[0], self._current_pos[1] - center[1])
        if not math.isfinite(radius) or radius < 1e-6:
            self._resetState()
            return {"handled": False, "error": "Size too small"}
        data = CircleData(
            center=center,
            radius=(radius, radius),
            style=self._default_style.copy(),
            with_handles=self._create_handles,
        )
        self._resetState()
        self._emit_primitive_created(data)
        return {"handled": True, "created": True, "type": "circle"}

    def _finishEllipse(self) -> dict:
        if not self._points or not self._current_pos:
            self._resetState()
            return {"handled": False}
        center = self._points[0]
        rx = abs(self._current_pos[0] - center[0])
        ry = abs(self._current_pos[1] - center[1])
        if not (math.isfinite(rx) and math.isfinite(ry)) or rx < 1e-6 or ry < 1e-6:
            self._resetState()
            return {"handled": False, "error": "Size too small"}
        data = CircleData(
            center=center,
            radius=(rx, ry),
            style=self._default_style.copy(),
            with_handles=self._create_handles,
        )
        self._resetState()
        self._emit_primitive_created(data)
        return {"handled": True, "created": True, "type": "ellipse"}

    def _finishBezier(self) -> dict:
        pts = list(self._points)
        if len(pts) < 2:
            self._resetState()
            return {"handled": False, "error": "Not enough control points"}
        data = BezierData(
            control_points=np.array(pts, dtype=np.float64),
            degree=len(pts) - 1,
            style=self._default_style.copy(),
            with_handles=self._create_handles,
        )
        self._resetState()
        self._emit_primitive_created(data)
        return {"handled": True, "created": True, "type": "bezier"}

    def _finishPolygon(self) -> dict:
        pts = list(self._points)
        if not is_non_collinear_polygon(pts):
            self._resetState()
            return {"handled": False, "error": "Polygon requires at least 3 non-collinear vertices"}
        data = PolygonData(
            vertices=np.array(pts, dtype=np.float64),
            style=self._default_style.copy(),
            with_handles=self._create_handles,
        )
        self._resetState()
        self._emit_primitive_created(data)
        return {"handled": True, "created": True, "type": "polygon"}
