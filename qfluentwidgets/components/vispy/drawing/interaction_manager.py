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
    primitiveMoved = Signal(list, float, float)     # 提交移动 (ids, total_dx, total_dy)
    dragPreviewMoved = Signal(list, float, float)   # 拖动预览总位移 (ids, total_dx, total_dy)
    dragCancelled = Signal(list)                    # 拖动取消 (ids)
    handlePreviewUpdated = Signal(str, object)      # 手柄拖动预览 (entity_id, preview_data)
    handleCommitted = Signal(str, object)           # 手柄拖动提交 (entity_id, new_data)
    interactionStateChanged = Signal(dict)          # 交互状态改变

    def __init__(
        self,
        coordinate_system: CoordinateSystem,
        selection_manager: SelectionManager,
    ):
        super().__init__()
        self.coordinate_system = coordinate_system
        self.selection_manager = selection_manager

        self._current_mode = InteractionMode.DEFAULT
        self._default_style = StyleData()
        self._create_handles = False                # 编辑辅助层开关（不生成独立点图元，D07）
        self._continuous_draw = False               # 连续绘制开关
        self._drag_threshold_px = 4.0               # 拖动判定阈值（逻辑像素）
        self._polygon_close_px = 6.0                # 多边形首点闭合半径（逻辑像素，D10）
        self._handle_hit_px = 8.0                   # 手柄命中半径（逻辑像素）
        self._on_close_popover: Optional[Callable[[], bool]] = None

        self._gesture_id = 0
        self._resetState()

    def _resetState(self):
        self._gesture_state = "idle"
        self._active_gesture_id = 0
        self._is_dragging = False
        self._is_box_selecting = False
        self._press_screen_pos: Optional[Tuple[float, float]] = None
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

        if button == "middle":
            self._begin_gesture("temp_pan")
            self._press_screen_pos = (screen_x, screen_y)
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
            self._begin_gesture("draw_drag")
            self._is_dragging = True
            self._press_screen_pos = (screen_x, screen_y)
            self._drag_start_pos = (world_x, world_y)
            self._points = [(world_x, world_y)]
            return {"handled": True, "action": "start_draw_drag", "gesture_id": self._active_gesture_id}

        if self._current_mode in (InteractionMode.DRAW_LINE, InteractionMode.DRAW_BEZIER):
            if not self._points:
                self._begin_gesture("draw_multi")
            self._points.append((world_x, world_y))
            return {"handled": True, "action": "add_point"}

        if self._current_mode == InteractionMode.DRAW_POLYGON:
            return self._handlePolygonPress(world_x, world_y)

        if self._current_mode == InteractionMode.DRAW_POINT:
            return self._createPoint(world_x, world_y)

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
                self.dragPreviewMoved.emit(selected_ids, total_dx, total_dy)
            return {"handled": True, "moving": True, "dx": total_dx, "dy": total_dy, "preview": True}

        if self._gesture_state == "box_selecting" and self._drag_start_pos:
            return {"handled": True, "box_selecting": True, "preview": True}

        if self._gesture_state == "draw_drag" and self._is_dragging:
            return {"handled": True, "preview": True}

        if self._current_mode in (
            InteractionMode.DRAW_LINE,
            InteractionMode.DRAW_BEZIER,
            InteractionMode.DRAW_POLYGON,
        ) and self._points:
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

        if button == "middle" and self._gesture_state == "temp_pan":
            self._gesture_state = "draw_multi" if self._points else "idle"
            self._press_screen_pos = None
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
            self._resetState()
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
        return None

    # ==================== 内部绘制完成 ====================

    def _handlePolygonPress(self, world_x: float, world_y: float) -> dict:
        if not self._points:
            self._begin_gesture("draw_multi")
            self._points.append((world_x, world_y))
            return {"handled": True, "action": "start_polygon"}

        start_point = self._points[0]
        dist = math.hypot(world_x - start_point[0], world_y - start_point[1])
        # D10: 闭合半径使用逻辑像素换算（默认 6 px）
        close_tol = self.coordinate_system.distanceScreenToWorld(self._polygon_close_px)
        if dist <= close_tol and len(self._points) >= 3:
            return self._finishPolygon()

        self._points.append((world_x, world_y))
        return {"handled": True, "action": "add_vertex"}

    def _createPoint(self, x: float, y: float) -> dict:
        data = MarkersData(
            positions=np.array([[x, y]], dtype=np.float32),
            sizes=np.array([self._default_style.pointSize]),
            style=self._default_style.copy(),
            with_handles=self._create_handles,
        )
        self.primitiveCreated.emit(data)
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
        self.primitiveCreated.emit(data)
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
        self.primitiveCreated.emit(data)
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
        self.primitiveCreated.emit(data)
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
        self.primitiveCreated.emit(data)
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
        self.primitiveCreated.emit(data)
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
        self.primitiveCreated.emit(data)
        return {"handled": True, "created": True, "type": "polygon"}
