# coding:utf-8
"""
选择管理器模块

实现精确的图元拾取、框选、选择集管理与高亮渲染：
- 有序且唯一的选中集合，记录主选中对象，批量操作仅发一次 selectionChanged (D04)
- 统一的图层可见/锁定过滤，覆盖点选、框选、程序化选择与移动 (D08)
- 向量化 NumPy 包围盒粗筛 + 共享几何精确检测，支持空心形状与凹多边形 (D09)
- 全部容差、点高亮外扩与手柄尺寸基于逻辑像素换算 (D10)
- 支持左→右包含（contain）与右→左相交（intersect）框选及 Alt 循环拾取
"""
from typing import Dict, Iterable, List, Optional, Tuple
import numpy as np
from PySide6.QtCore import QObject, Signal

try:
    from vispy.scene import visuals  # noqa: F401
    VISPY_AVAILABLE = True
except ImportError:
    VISPY_AVAILABLE = False

from .layer_manager import LayerManager, Primitive
from .coordinate_system import CoordinateSystem
from .data_models import (
    ArcData,
    BezierData,
    CircleData,
    LineData,
    MarkersData,
    PointData,
    PolygonData,
    RectangleData,
)
from .geometry import (
    box_test_primitive,
    hit_test_primitive,
    primitive_world_bbox,
)


class SelectionManager(QObject):
    """选择管理器类（单一权威选择集 + 空间粗筛 + 精确命中）"""

    selectionChanged = Signal(list)  # 有序且唯一的选中图元 ID 列表

    def __init__(
        self,
        layer_manager: LayerManager,
        coordinate_system: CoordinateSystem,
        parent_view=None,
    ):
        super().__init__()
        self.layer_manager = layer_manager
        self.coordinate_system = coordinate_system
        self.parent_view = parent_view

        self._selected_ids: List[str] = []      # 有序且唯一
        self._primary_id: Optional[str] = None
        self._highlight_visuals: Dict[str, object] = {}
        self._highlight_batch_line = None       # 合批选中描边（避免每帧销毁/更新数十个 Rectangle）
        self._highlight_batch_fill = None       # 合批半透明选中底
        self._selection_threshold = 5.0         # 点选容差（逻辑像素）
        self._highlight_padding_px = 3.0        # 高亮外扩（逻辑像素）
        self._handle_diameter_px = 8.0          # 手柄直径（逻辑像素）

        # Alt 循环候选缓存
        self._cycle_anchor: Optional[Tuple[float, float]] = None
        self._cycle_candidates: List[str] = []
        self._cycle_index: int = 0

        # 按图层的 NumPy bbox 粗筛缓存: layer_id -> (ids, mins_xy, maxs_xy, extra_px, prims)
        self._bbox_cache: Dict[str, Tuple[List[str], np.ndarray, np.ndarray, np.ndarray, List[Primitive]]] = {}
        self._bbox_cache_dirty: bool = True

    def invalidateSpatialIndex(self) -> None:
        """在图元增删改后标记 bbox 粗筛索引失效。"""
        self._bbox_cache_dirty = True
        self._cycle_anchor = None
        self._cycle_candidates.clear()

    @staticmethod
    def _primitive_extra_px(prim: Primitive) -> float:
        """返回图元在世界 bbox 之外还需按屏幕逻辑像素扩展的半径（避免大点/大 marker/粗线漏检）。"""
        d = prim.data
        st = getattr(d, "style", None)
        if isinstance(d, PointData):
            ps = float(st.pointSize) * 0.5 if st is not None else 0.0
            return max(ps, float(d.radius))
        if isinstance(d, MarkersData):
            sizes = d.sizes
            if np.isscalar(sizes):
                return max(0.0, float(sizes) * 0.5)
            arr = np.asarray(sizes, dtype=np.float64)
            return max(0.0, float(np.max(arr)) * 0.5) if len(arr) else 0.0
        if isinstance(d, (LineData, BezierData, ArcData)):
            return max(0.0, float(st.lineWidth) * 0.5) if st is not None else 0.0
        if isinstance(d, (RectangleData, CircleData, PolygonData)):
            return max(0.0, float(st.borderWidth) * 0.5) if st is not None else 0.0
        return 0.0

    def _rebuild_layer_index(self, layer) -> Tuple[List[str], np.ndarray, np.ndarray, np.ndarray, List[Primitive]]:
        prims = layer.getAllPrimitives()
        ids: List[str] = []
        kept: List[Primitive] = []
        mins: List[Tuple[float, float]] = []
        maxs: List[Tuple[float, float]] = []
        extra_px: List[float] = []
        for p in prims:
            b = primitive_world_bbox(p.data)
            if b is None:
                continue
            ids.append(p.id)
            kept.append(p)
            mins.append((b[0], b[1]))
            maxs.append((b[2], b[3]))
            extra_px.append(self._primitive_extra_px(p))
        if not ids:
            empty = np.zeros((0, 2), dtype=np.float64)
            empty1 = np.zeros((0,), dtype=np.float64)
            return ([], empty, empty, empty1, [])
        return (
            ids,
            np.asarray(mins, dtype=np.float64),
            np.asarray(maxs, dtype=np.float64),
            np.asarray(extra_px, dtype=np.float64),
            kept,
        )

    def _get_layer_index(self, layer) -> Tuple[List[str], np.ndarray, np.ndarray, np.ndarray, List[Primitive]]:
        if self._bbox_cache_dirty:
            self._bbox_cache.clear()
            self._bbox_cache_dirty = False
        cached = self._bbox_cache.get(layer.id)
        if cached is not None and len(cached[4]) == len(layer):
            return cached
        built = self._rebuild_layer_index(layer)
        self._bbox_cache[layer.id] = built
        return built

    def _is_editable(self, primitive: Optional[Primitive]) -> bool:
        """统一检查图元及其所属图层的可见性与锁定状态 (D08)。"""
        if primitive is None:
            return False
        if not primitive.data.visible or primitive.data.locked:
            return False
        layer = self.layer_manager.getLayer(primitive.layer_id)
        if layer is None or not layer.visible or layer.locked:
            return False
        return True

    def _px_to_world(self) -> float:
        try:
            d = float(self.coordinate_system.distanceScreenToWorld(1.0))
            return d if np.isfinite(d) and d > 1e-12 else 1.0
        except Exception:
            return 1.0

    # ==================== 选择集唯一写入入口 ====================

    def setSelection(
        self,
        primitive_ids: Iterable[str],
        primary_id: Optional[str] = None,
    ) -> bool:
        """原子替换选择集，过滤隐藏/锁定/不存在对象，仅在变化时发一次 selectionChanged (D04/D08)。"""
        new_ids: List[str] = []
        seen = set()
        for pid in primitive_ids:
            if pid in seen:
                continue
            prim = self.layer_manager.getPrimitive(pid)
            if not self._is_editable(prim):
                continue
            seen.add(pid)
            new_ids.append(pid)

        changed = (new_ids != self._selected_ids)
        old_set = set(self._selected_ids)
        new_set = set(new_ids)

        # 取消不再选中的图元
        for pid in old_set - new_set:
            prim = self.layer_manager.getPrimitive(pid)
            if prim:
                prim.selected = False

        # 激活新选中的图元
        for pid in new_set - old_set:
            prim = self.layer_manager.getPrimitive(pid)
            if prim:
                prim.selected = True

        self._selected_ids = new_ids
        if primary_id is not None and primary_id in new_set:
            self._primary_id = primary_id
        else:
            self._primary_id = new_ids[-1] if new_ids else None

        self.updateHighlights()
        if changed:
            self.selectionChanged.emit(list(self._selected_ids))
        return changed

    def trimSelection(self) -> bool:
        """同步修剪已删除、隐藏或所属图层锁定的选中对象。"""
        return self.setSelection(self._selected_ids, self._primary_id)

    def selectPrimitive(self, primitive_id: str, append: bool = False) -> bool:
        primitive = self.layer_manager.getPrimitive(primitive_id)
        if not self._is_editable(primitive):
            return False
        if append:
            if primitive_id in self._selected_ids:
                self._primary_id = primitive_id
                return True
            self.setSelection(self._selected_ids + [primitive_id], primary_id=primitive_id)
        else:
            self.setSelection([primitive_id], primary_id=primitive_id)
        return True

    def togglePrimitive(self, primitive_id: str) -> bool:
        primitive = self.layer_manager.getPrimitive(primitive_id)
        if not self._is_editable(primitive):
            return False
        if primitive_id in self._selected_ids:
            updated = [pid for pid in self._selected_ids if pid != primitive_id]
            self.setSelection(updated)
        else:
            self.setSelection(self._selected_ids + [primitive_id], primary_id=primitive_id)
        return True

    def deselectPrimitive(self, primitive_id: str) -> bool:
        if primitive_id not in self._selected_ids:
            return False
        updated = [pid for pid in self._selected_ids if pid != primitive_id]
        return self.setSelection(updated)

    def clearSelection(self) -> None:
        if self._selected_ids:
            self.setSelection([])

    def getSelectedPrimitives(self) -> List[str]:
        return list(self._selected_ids)

    def getPrimaryPrimitive(self) -> Optional[str]:
        return self._primary_id

    def isSelected(self, primitive_id: str) -> bool:
        return primitive_id in self._selected_ids

    # ==================== 拾取与框选（粗筛 + 精测） ====================

    def pickCandidates(self, world_x: float, world_y: float) -> List[str]:
        """返回命中位置的所有可编辑图元 ID（从最上层到最下层）。"""
        px_to_world = self._px_to_world()
        threshold = max(1e-6, self._selection_threshold * px_to_world)
        hits: List[str] = []

        layers = self.layer_manager.getAllLayers()
        for layer in reversed(layers):
            if not layer.visible or layer.locked:
                continue
            ids, mins, maxs, extra_px, prims = self._get_layer_index(layer)
            if not ids:
                continue
            # 向量化 bbox + 每个实体自身可视半径/半线宽 + 选择容差粗筛（修复大点/大 marker 漏检）
            pad = np.maximum(threshold, extra_px * px_to_world)
            mask = (
                (mins[:, 0] - pad <= world_x)
                & (maxs[:, 0] + pad >= world_x)
                & (mins[:, 1] - pad <= world_y)
                & (maxs[:, 1] + pad >= world_y)
            )
            cand_indices = np.nonzero(mask)[0]
            if len(cand_indices) == 0:
                continue
            # 逆序遍历候选（后绘制的在上层）
            for idx in cand_indices[::-1]:
                prim = prims[int(idx)]
                if not prim.data.visible or prim.data.locked:
                    continue
                if hit_test_primitive(prim.data, world_x, world_y, threshold, px_to_world=px_to_world):
                    hits.append(prim.id)

        return hits

    def pickPrimitive(self, world_x: float, world_y: float) -> Optional[str]:
        """点选最上层可编辑对象。"""
        hits = self.pickCandidates(world_x, world_y)
        return hits[0] if hits else None

    def cyclePick(self, world_x: float, world_y: float) -> Optional[str]:
        """Alt 单击循环命中候选对象；指针离开容差区后重置。"""
        tol = self._selection_threshold * self._px_to_world()
        candidates = self.pickCandidates(world_x, world_y)
        if not candidates:
            self._cycle_anchor = None
            self._cycle_candidates.clear()
            return None
        same_spot = (
            self._cycle_anchor is not None
            and np.hypot(world_x - self._cycle_anchor[0], world_y - self._cycle_anchor[1]) <= max(tol, 1e-6)
            and candidates == self._cycle_candidates
        )
        if same_spot:
            self._cycle_index = (self._cycle_index + 1) % len(candidates)
        else:
            self._cycle_anchor = (world_x, world_y)
            self._cycle_candidates = list(candidates)
            self._cycle_index = 0
        return candidates[self._cycle_index]

    def boxSelect(
        self,
        world_x1: float,
        world_y1: float,
        world_x2: float,
        world_y2: float,
        append: bool = False,
        mode: Optional[str] = None,
        op: Optional[str] = None,
    ) -> List[str]:
        """精确框选。

        Args:
            world_x1, world_y1: 框选起点
            world_x2, world_y2: 框选终点
            append: 兼容参数（True 等同 op='union'）
            mode: 'contain'（左→右完全包含）或 'intersect'（右→左相交/包含）；
                  为 None 时按方向自动决定（x2 >= x1 -> contain, x2 < x1 -> intersect）。
            op: 'replace' | 'union' | 'toggle'；为 None 时由 append 决定。
        """
        if mode is None:
            mode = "contain" if world_x2 >= world_x1 else "intersect"
        if op is None:
            op = "union" if append else "replace"

        box = (
            min(world_x1, world_x2),
            min(world_y1, world_y2),
            max(world_x1, world_x2),
            max(world_y1, world_y2),
        )

        matched: List[str] = []
        for layer in self.layer_manager.getAllLayers():
            if not layer.visible or layer.locked:
                continue
            ids, mins, maxs, extra_px, prims = self._get_layer_index(layer)
            if not ids:
                continue
            # bbox 粗筛（考虑可视化点径/半线宽）
            pad_w = extra_px * self._px_to_world()
            mask = (
                (maxs[:, 0] + pad_w >= box[0])
                & (mins[:, 0] - pad_w <= box[2])
                & (maxs[:, 1] + pad_w >= box[1])
                & (mins[:, 1] - pad_w <= box[3])
            )
            for idx in np.nonzero(mask)[0]:
                prim = prims[int(idx)]
                if not prim.data.visible or prim.data.locked:
                    continue
                if box_test_primitive(prim.data, box, mode=mode):
                    matched.append(prim.id)

        if op == "union":
            final_ids = list(dict.fromkeys(self._selected_ids + matched))
        elif op == "toggle":
            cur_set = set(self._selected_ids)
            match_set = set(matched)
            kept = [pid for pid in self._selected_ids if pid not in match_set]
            added = [pid for pid in matched if pid not in cur_set]
            final_ids = kept + added
        else:
            final_ids = matched

        # 只发布一次最终选择 (D04)
        self.setSelection(final_ids)
        return list(self._selected_ids)

    # ==================== 高亮渲染（屏幕像素换算，D10） ====================

    def _compute_highlight_rect(self, primitive: Primitive) -> Optional[Tuple[float, float, float, float]]:
        b = primitive_world_bbox(primitive.data)
        if b is None:
            return None
        px_to_world = self._px_to_world()
        pad = self._highlight_padding_px * px_to_world
        x_min, y_min, x_max, y_max = b
        if isinstance(primitive.data, PointData):
            half_pt = max(float(primitive.data.style.pointSize) * 0.5, float(primitive.data.radius)) * px_to_world
            x_min = primitive.data.x - half_pt
            x_max = primitive.data.x + half_pt
            y_min = primitive.data.y - half_pt
            y_max = primitive.data.y + half_pt
        width = max(x_max - x_min, 1e-6) + pad * 2.0
        height = max(y_max - y_min, 1e-6) + pad * 2.0
        cx = (x_min + x_max) * 0.5
        cy = (y_min + y_max) * 0.5
        return (cx, cy, width, height)

    def _createHighlight(self, primitive: Primitive) -> None:
        if not VISPY_AVAILABLE or not self.parent_view:
            return
        rect_params = self._compute_highlight_rect(primitive)
        if rect_params is None:
            return
        cx, cy, width, height = rect_params
        existing = self._highlight_visuals.get(primitive.id)
        if existing is not None:
            # 复用现有高亮 Visual，更新顶点而非每帧销毁重建
            try:
                existing.center = (cx, cy)
                existing.width = width
                existing.height = height
                existing.visible = True
                return
            except Exception:
                self._removeHighlight(primitive.id)
        from vispy.scene.visuals import Rectangle
        from .batch_renderer import apply_2d_painter_gl_state
        rect = Rectangle(
            center=(cx, cy),
            width=width,
            height=height,
            color=(0.14, 0.45, 0.92, 0.08),
            border_color=(0.14, 0.45, 0.92, 0.95),
            border_width=1.5,
            parent=self.parent_view.scene,
        )
        apply_2d_painter_gl_state(rect, order=1_000_000)
        self._highlight_visuals[primitive.id] = rect

    def _removeHighlight(self, primitive_id: str) -> None:
        visual = self._highlight_visuals.pop(primitive_id, None)
        if visual is not None:
            visual.parent = None

    def updateHighlights(self) -> None:
        if not VISPY_AVAILABLE or not self.parent_view:
            return
        # Update all selected highlight boxes in ONE batched Line + optional fill Mesh
        seg_list = []
        ox, oy = (
            self.coordinate_system.get_render_origin()
            if hasattr(self.coordinate_system, "get_render_origin")
            else (0.0, 0.0)
        )
        f_verts = []
        f_faces = []
        v_cur = 0
        for primitive_id in list(self._selected_ids):
            primitive = self.layer_manager.getPrimitive(primitive_id)
            if not (primitive and self._is_editable(primitive)):
                continue
            rect_params = self._compute_highlight_rect(primitive)
            if rect_params is None:
                continue
            cx, cy, w, h = rect_params
            x0, x1 = (cx - w * 0.5) - ox, (cx + w * 0.5) - ox
            y0, y1 = (cy - h * 0.5) - oy, (cy + h * 0.5) - oy
            seg_list.append(np.array([
                [x0, y0], [x1, y0],
                [x1, y0], [x1, y1],
                [x1, y1], [x0, y1],
                [x0, y1], [x0, y0],
            ], dtype=np.float32))
            f_verts.append(np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=np.float32))
            f_faces.append(np.array([[v_cur, v_cur + 1, v_cur + 2], [v_cur, v_cur + 2, v_cur + 3]], dtype=np.uint32))
            v_cur += 4

        if not seg_list:
            if self._highlight_batch_line is not None:
                self._highlight_batch_line.visible = False
            if self._highlight_batch_fill is not None:
                self._highlight_batch_fill.visible = False
            return

        from vispy.scene import visuals
        from .batch_renderer import apply_2d_painter_gl_state

        seg_arr = np.vstack(seg_list)
        if self._highlight_batch_line is None:
            self._highlight_batch_line = visuals.Line(
                pos=seg_arr,
                color=(0.14, 0.45, 0.92, 0.95),
                width=1.5,
                connect="segments",
                parent=self.parent_view.scene,
            )
            apply_2d_painter_gl_state(self._highlight_batch_line, order=10_000_010)
        else:
            self._highlight_batch_line.set_data(pos=seg_arr, color=(0.14, 0.45, 0.92, 0.95))
            self._highlight_batch_line.visible = True

        verts_arr = np.vstack(f_verts)
        faces_arr = np.vstack(f_faces)
        cols_arr = np.repeat(np.array([[0.14, 0.45, 0.92, 0.08]], dtype=np.float32), len(verts_arr), axis=0)
        if self._highlight_batch_fill is None:
            self._highlight_batch_fill = visuals.Mesh(
                vertices=verts_arr,
                faces=faces_arr,
                vertex_colors=cols_arr,
                parent=self.parent_view.scene,
            )
            apply_2d_painter_gl_state(self._highlight_batch_fill, order=10_000_000)
        else:
            self._highlight_batch_fill.set_data(vertices=verts_arr, faces=faces_arr, vertex_colors=cols_arr)
            self._highlight_batch_fill.visible = True

    def clearHighlights(self) -> None:
        for pid in list(self._highlight_visuals.keys()):
            self._removeHighlight(pid)
        if self._highlight_batch_line is not None:
            self._highlight_batch_line.parent = None
            self._highlight_batch_line = None
        if self._highlight_batch_fill is not None:
            self._highlight_batch_fill.parent = None
            self._highlight_batch_fill = None

    def setSelectionThreshold(self, threshold: float) -> None:
        self._selection_threshold = max(1.0, float(threshold))

    def getSelectionThreshold(self) -> float:
        return self._selection_threshold

    def setHighlightPaddingPx(self, px: float) -> None:
        self._highlight_padding_px = max(0.0, float(px))
        self.updateHighlights()
