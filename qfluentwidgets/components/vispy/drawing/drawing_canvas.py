# coding:utf-8
"""
交互式绘图Canvas模块

扩展VispyCanvas2D，集成所有管理器，提供完整的交互式绘图功能。
"""
import numpy as np
import math
from typing import Optional, List, Union, Tuple
from PySide6.QtCore import QObject, Signal

from ..vispy_canvas import VispyCanvas2D, VISPY_AVAILABLE
from ..vispy_visuals import LineEntry, MarkersEntry, ImageEntry
from .coordinate_system import CoordinateSystem
from .layer_manager import LayerManager, Primitive

try:
    from vispy.scene.cameras import PanZoomCamera
except ImportError:
    PanZoomCamera = None

from .selection_manager import SelectionManager
from .interaction_manager import InteractionManager, InteractionMode
from .drawing_visuals import (
    BezierCurveEntry, ArcEntry, StyledPolygonEntry,
    StyledRectangleEntry, StyledEllipseEntry
)
from .data_models import (
    PrimitiveData, PointData, LineData, BezierData, ArcData, CircleData,
    RectangleData, PolygonData, MarkersData, ImageData, StyleData,
    style_to_visual_kwargs
)
from .document import (
    DrawingDocument, EditorSession, ViewCache, ChangeSet,
    clone_primitive_snapshot, validate_primitive_data
)
from .geometry import translate_primitive_data
from .batch_renderer import Batched2DRenderer, apply_2d_painter_gl_state
from .extensions import ExtensionRegistry
from .engineering import (
    EngineeringSnapProvider,
    EngineeringConstraintProvider,
    EngineeringRelationProvider,
    parse_size_input,
)
from .map_extension import (
    BasemapCalibration,
    MapSnapProvider,
    MapConstraintProvider,
    MapRelationProvider,
    MapDocumentAdapter,
    add_station as map_add_station,
    add_path as map_add_path,
    add_path_with_auto_stations as map_add_path_with_auto_stations,
    get_path_direction as map_get_path_direction,
    set_path_direction as map_set_path_direction,
    commit_linked_move,
    find_linked_path_relations,
    find_path_relation_for_entity,
    move_station_with_linked_paths,
    delete_station as map_delete_station,
    plan_basemap_replacement,
)
import weakref

_LIVE_DRAWING_CANVASES = weakref.WeakSet()


def active_drawing_canvas_count() -> int:
    """Return count of currently live (non-shutdown) InteractiveDrawingCanvas instances."""
    return sum(1 for c in list(_LIVE_DRAWING_CANVASES) if not getattr(c, '_is_shutdown', False))


class InteractiveDrawingCanvas(QObject, VispyCanvas2D):
    """交互式绘图Canvas类
    
    扩展VispyCanvas2D，添加交互式绘图特性：
    - 集成所有管理器
    - 处理鼠标事件
    - 管理预览图元
    - 提供图元CRUD接口
    """
    
    # 信号
    mouseMoved = Signal(object, object)  # 鼠标移动 (screen_pos, world_pos)
    primitiveAdded = Signal(str)
    primitiveRemoved = Signal(str)
    primitiveUpdated = Signal(str)
    changeSetCommitted = Signal(object)  # ChangeSet
    constraintConflict = Signal(object)  # ConstraintResult
    deleteBlocked = Signal(object)       # List[ValidationIssue]
    cameraChanged = Signal()             # 相机变换/视口矩形变化

    def __init__(self, scale_factor=1.0, origin_offset=(0.0, 0.0), grid_size=100.0, grid_spacing=10.0):
        """初始化交互式绘图Canvas
        
        Args:
            scale_factor: 像素与物理尺寸比例
            origin_offset: 原点世界坐标值
            grid_size: 网格半径大小
            grid_spacing: 网格间距
        """
        # QObject.__init__(self) # implicit in super() if QObject is first
        # But VispyCanvas2D needs init too.
        # super() with multiple inheritance calls MRO.
        # QObject init is safe. VispyCanvasBase init is safe.
        super().__init__()
        # VispyCanvas2D.__init__(self) # Handled by MRO if VispyCanvas2D calls super?
        # VispyCanvasBase does NOT call super().__init__().
        # So super().__init__() calls QObject.__init__.
        # I need to explicitly call VispyCanvas2D.__init__(self).
        VispyCanvas2D.__init__(self, grid_size=grid_size, grid_spacing=grid_spacing, keys=None)
        
        if not VISPY_AVAILABLE:
            return
            
        # 创建核心文档、会话、渲染缓存与扩展注册表
        self.document = DrawingDocument()
        self.session = EditorSession(initial_tool="pan")
        self.view_cache = ViewCache()
        self.batch_renderer = Batched2DRenderer(self.view) if self.view else None
        self.extensions = ExtensionRegistry()
        self._eng_snap = EngineeringSnapProvider(grid_spacing=grid_spacing)
        self._eng_constraint = EngineeringConstraintProvider()
        self._eng_relation = EngineeringRelationProvider()
        self._map_snap = MapSnapProvider()
        self._map_constraint = MapConstraintProvider()
        self._map_relation = MapRelationProvider()
        self._map_adapter = MapDocumentAdapter()
        self._eng_enabled = True
        self._map_enabled = True
        self._basemap_calibration: Optional[BasemapCalibration] = None
        self.default_drawing_layer_id: Optional[str] = None
        self._sync_extensions()
        _LIVE_DRAWING_CANVASES.add(self)

        # 创建管理器
        self.coordinate_system = CoordinateSystem(
            self.view, 
            self.canvas,
            scale_factor=scale_factor,
            origin_offset=origin_offset
        )
        if self.batch_renderer is not None:
            self.batch_renderer.coord_system = self.coordinate_system
        self._last_camera_state = None
        if self.canvas is not None and hasattr(self.canvas, 'events') and hasattr(self.canvas.events, 'draw'):
            try:
                self.canvas.events.draw.connect(self._onCameraTransformChanged)
            except Exception:
                pass
        if self.view is not None and hasattr(self.view, 'camera'):
            try:
                cam_tf = getattr(self.view.camera, 'transform', None)
                if cam_tf is not None and hasattr(cam_tf, 'changed'):
                    cam_tf.changed.connect(self._onCameraTransformChanged)
                elif cam_tf is not None and hasattr(cam_tf, 'events') and hasattr(cam_tf.events, 'changed'):
                    cam_tf.events.changed.connect(self._onCameraTransformChanged)
            except Exception:
                pass
            try:
                if hasattr(self.view.camera, 'events') and hasattr(self.view.camera.events, 'transform_change'):
                    self.view.camera.events.transform_change.connect(self._onCameraTransformChanged)
            except Exception:
                pass
        self.layer_manager = LayerManager()
        # 同步默认图层到 document
        for lyr in self.layer_manager.getAllLayers():
            self.document.ensure_layer(lyr.id, name=lyr.name, zorder=lyr.zorder, visible=lyr.visible, locked=lyr.locked)
        self.selection_manager = SelectionManager(
            self.layer_manager,
            self.coordinate_system,
            self.view
        )
        self.interaction_manager = InteractionManager(
            self.coordinate_system,
            self.selection_manager,
            document=self.document,
            extension_registry=self.extensions,
        )
        
        # 连接交互信号
        self.interaction_manager.primitiveCreated.connect(self._onPrimitiveCreated)
        self.interaction_manager.primitiveMoved.connect(self._onPrimitiveMoved)
        self.interaction_manager.dragPreviewMoved.connect(self._onDragPreviewMoved)
        self.interaction_manager.dragCancelled.connect(self._onDragCancelled)
        self.interaction_manager.handlePreviewUpdated.connect(self._onHandlePreviewUpdated)
        self.interaction_manager.handleCommitted.connect(self._onHandleCommitted)
        self.interaction_manager.stationRequested.connect(self._onStationRequested)
        self.interaction_manager.pathRequested.connect(self._onPathRequested)
        self.interaction_manager.setPathAutoCommitHandler(self._commit_auto_station_path)
        self.interaction_manager.constraintConflict.connect(self.constraintConflict.emit)
        self.interaction_manager.panDeltaRequested.connect(self._onPanDeltaRequested)
        self.interaction_manager.interactionStateChanged.connect(self._onInteractionStateChanged)
        self.selection_manager.selectionChanged.connect(lambda _: self._updateHandleOverlay())
        self.document.changeCommitted.connect(self._onDocumentChangeCommitted)
        if getattr(self, 'grid', None) is not None:
            apply_2d_painter_gl_state(self.grid, order=-10_000_000)
        self._drag_preview_snapshots = {}
        self._preview_active = False
        self._handle_overlay_visual = None
        self._is_shutdown = False
        
        # 启用鼠标追踪，确保移动事件在未按键时也能触发（用于预览）
        if self.native_widget:
            self.native_widget.setMouseTracking(True)
            
        # 绑定Vispy事件预览图元
        self._preview_visual: Optional[object] = None
        self._preview_aux_visual: Optional[object] = None
        self._preview_type: Optional[str] = None
        
        # 绑定鼠标事件
        # 优先绑定到 view 的事件
        if self.view:
            self.view.events.mouse_press.connect(self._onMousePress)
            self.view.events.mouse_move.connect(self._onMouseMove)
            self.view.events.mouse_release.connect(self._onMouseRelease)
            self.view.events.mouse_wheel.connect(self._onMouseWheel)
            
        if self.canvas:
            # 双击事件保留在 canvas 上（view 可能不支持）
            self.canvas.events.mouse_double_click.connect(self._onMouseDoubleClick)
            # 绑定 Canvas 级别的鼠标移动事件，用于实时坐标显示（解决仅在按键时更新的问题）
            self.canvas.events.mouse_move.connect(self._onCanvasMouseMove)
            
            # 确保 ESC 键处理不冲突
            # 不连接Vispy键盘事件，避免与Qt键盘事件冲突
            # ESC键处理由Qt层面的drawing_widget.py负责
            
            # 连接 Resize 事件以初始化视图
            self.canvas.events.resize.connect(self._onResize)
            
    def _onResize(self, event):
        """处理Canvas大小改变"""
        if self.coordinate_system:
            self.coordinate_system.initialize_view()
        self._onCameraTransformChanged()
            
    # ==================== 图元CRUD接口 ====================

    def _is_layer_locked(self, layer_id: str) -> bool:
        lm_lyr = self.layer_manager.getLayer(layer_id) if hasattr(self, 'layer_manager') else None
        doc_lyr = self.document.layers.get(layer_id) if hasattr(self, 'document') else None
        return bool((lm_lyr is not None and lm_lyr.locked) or (doc_lyr is not None and doc_lyr.locked))

    def _is_layer_visible(self, layer_id: str) -> bool:
        lm_lyr = self.layer_manager.getLayer(layer_id) if hasattr(self, 'layer_manager') else None
        doc_lyr = self.document.layers.get(layer_id) if hasattr(self, 'document') else None
        if lm_lyr is not None and not lm_lyr.visible:
            return False
        if doc_lyr is not None and not doc_lyr.visible:
            return False
        return True

    def _is_layer_editable(self, layer_id: str) -> bool:
        return self._is_layer_visible(layer_id) and not self._is_layer_locked(layer_id)

    def _emit_constraint_error(self, code: str, message: str, entity_ids: Tuple[str, ...] = ()) -> None:
        from .extensions import ConstraintResult, ValidationIssue
        self.constraintConflict.emit(
            ConstraintResult(ok=False, issues=[ValidationIssue("error", code, message, entity_ids=entity_ids)])
        )

    def _sync_layer_to_document(self, layer_id: Optional[str]) -> str:
        """Ensure target layer exists in both LayerManager and DrawingDocument."""
        if layer_id is None:
            layers = self.layer_manager.getAllLayers()
            layer_id = layers[0].id
        lyr = self.layer_manager.getLayer(layer_id)
        if lyr is None:
            raise ValueError(f"图层不存在: {layer_id}")
        self.document.ensure_layer(lyr.id, name=lyr.name, zorder=lyr.zorder, visible=lyr.visible, locked=lyr.locked)
        return layer_id

    def _onDocumentChangeCommitted(self, changeset: ChangeSet) -> None:
        """Sync LayerManager, Visuals, ViewCache, and selection from committed ChangeSet."""
        if changeset.source in ("undo", "redo"):
            self._sync_from_document_changeset(changeset)
        self.changeSetCommitted.emit(changeset)

    from contextlib import contextmanager as _cm

    @_cm
    def batch_build(self):
        """Context manager suspending per-entity GPU rebuilds during bulk add/remove."""
        br = getattr(self, 'batch_renderer', None)
        if br is None:
            yield
            return
        prev = br._suspend_rebuild
        br._suspend_rebuild = True
        try:
            yield
        finally:
            br._suspend_rebuild = prev
            if not prev:
                for lid, batch in list(br._batches.items()):
                    if batch.needs_rebuild:
                        br.rebuild_layer(lid)
                if self.canvas:
                    self.canvas.update()

    def _sync_from_document_changeset(self, changeset: ChangeSet) -> None:
        """Apply undo/redo changeset to LayerManager and Visuals keeping IDs & order."""
        with self.batch_build():
            # Remove deleted entities
            if changeset.removed:
                if hasattr(self, 'selection_manager'):
                    for eid in changeset.removed:
                        self.selection_manager.deselectPrimitive(eid)
                if self.batch_renderer is not None:
                    self.batch_renderer.remove_entities(changeset.removed)
                for eid in changeset.removed:
                    prim = self.layer_manager.removePrimitive(eid)
                    if prim and prim.visual and getattr(prim.visual, '_renderer', None) is None:
                        prim.visual.destroy()
                    self.view_cache.remove(eid)
                    self.primitiveRemoved.emit(eid)

            # Re-add restored entities
            for eid in changeset.added:
                ent = self.document.entities.get(eid)
                if ent is None:
                    continue
                lyr = self.layer_manager.getLayer(ent.layer_id)
                if lyr is None:
                    doc_lyr = self.document.layers.get(ent.layer_id)
                    lyr = self.layer_manager.addLayer(
                        name=doc_lyr.name if doc_lyr else ent.layer_id,
                        zorder=doc_lyr.zorder if doc_lyr else 0,
                    )
                data_copy = clone_primitive_snapshot(ent.data)
                visual = self._createVisual(data_copy, layer_id=ent.layer_id)
                prim = Primitive(id=eid, data=data_copy, visual=visual, type_name=data_copy.type_name, layer_id=ent.layer_id)
                if self.layer_manager.getPrimitive(eid) is None:
                    self.layer_manager.addPrimitive(prim, ent.layer_id)
                if visual is not None and getattr(visual, '_renderer', None) is None:
                    visual.set_visible(lyr.visible and data_copy.visible)
                self.view_cache.put(eid, visual, ent.geom_revision, ent.style_revision)
                self.primitiveAdded.emit(eid)

            # Reorder layers to match document order
            for lid in changeset.affected_layers:
                lyr = self.layer_manager.getLayer(lid)
                if lyr is not None and lid in self.document._layer_entity_order:
                    ord_ids = list(self.document._layer_entity_order[lid])
                    lyr._entity_order = ord_ids
                    if self.batch_renderer is not None:
                        self.batch_renderer.set_layer_order(lid, ord_ids)

            # Refresh updated entities (batch GPU upload for style/geometry)
            if changeset.updated:
                batched_updates = {}
                for eid in changeset.updated:
                    ent = self.document.entities.get(eid)
                    prim = self.layer_manager.getPrimitive(eid)
                    if ent is None or prim is None:
                        continue
                    prim.data = clone_primitive_snapshot(ent.data)
                    if self.batch_renderer is not None and getattr(prim.visual, '_renderer', None) is self.batch_renderer:
                        batched_updates[eid] = clone_primitive_snapshot(prim.data)
                    else:
                        self._sync_visual_from_data(prim)
                    self.view_cache.put(eid, prim.visual, ent.geom_revision, ent.style_revision)
                    self.primitiveUpdated.emit(eid)
                if batched_updates and self.batch_renderer is not None:
                    self.batch_renderer.batch_update_entities(batched_updates, style_only=False)

        if hasattr(self, 'selection_manager'):
            self.selection_manager.invalidateSpatialIndex()
            self.selection_manager.trimSelection()
            self.selection_manager.updateHighlights()
        self._updateHandleOverlay()
        if self.canvas:
            self.canvas.update()

    def _geometry_visual_kwargs(self, data: PrimitiveData) -> dict:
        if isinstance(data, PointData):
            return {'pos': np.array([[data.x, data.y]], dtype=np.float32)}
        if isinstance(data, LineData):
            return {'pos': np.asarray(data.points, dtype=np.float32)}
        if isinstance(data, BezierData):
            return {'control_points': np.asarray(data.control_points, dtype=np.float32), 'degree': data.degree}
        if isinstance(data, ArcData):
            return {'center': data.center, 'radius': data.radius, 'start_angle': data.start_angle, 'end_angle': data.end_angle}
        if isinstance(data, CircleData):
            return {'center': data.center, 'radius': data.radius}
        if isinstance(data, RectangleData):
            return {'pos': data.pos, 'size': data.size}
        if isinstance(data, PolygonData):
            return {'vertices': np.asarray(data.vertices, dtype=np.float32)}
        if isinstance(data, MarkersData):
            return {'pos': np.asarray(data.positions, dtype=np.float32), 'sizes': data.sizes}
        if isinstance(data, ImageData):
            return {'pos': data.pos}
        return {}

    def _sync_visual_from_data(self, primitive: Primitive, fields: Optional[List[str]] = None) -> None:
        if not primitive.visual:
            return
        kwargs = {}
        kwargs.update(self._geometry_visual_kwargs(primitive.data))
        kwargs.update(style_to_visual_kwargs(primitive.data))
        try:
            primitive.visual.update_data(**kwargs)
            primitive.visual.set_visible(bool(primitive.data.visible))
        except Exception as exc:
            # GPU update failed -> try rebuild from committed model
            new_vis = self._createVisual(primitive.data)
            if new_vis is not None:
                try:
                    primitive.visual.destroy()
                except Exception:
                    pass
                primitive.visual = new_vis
            else:
                raise RuntimeError(f"无法同步图元 Visual ({primitive.id}): {exc}") from exc

    def _batch_sync_visuals_from_data(self, updates: dict, *, style_only: bool = False) -> None:
        """Sync many modified primitives in ONE batched GPU update/rebuild."""
        br = getattr(self, 'batch_renderer', None)
        batched = {}
        fallback = []
        for pid, ndata in updates.items():
            prim = self.layer_manager.getPrimitive(pid)
            if prim is None:
                continue
            prim.data = ndata
            if br is not None and getattr(prim.visual, '_renderer', None) is br:
                batched[pid] = clone_primitive_snapshot(ndata)
            else:
                fallback.append(prim)
            ent = self.document.entities.get(pid)
            self.view_cache.put(pid, prim.visual, ent.geom_revision if ent else 1, ent.style_revision if ent else 1)
        if batched and br is not None:
            br.batch_update_entities(batched, style_only=style_only)
        for prim in fallback:
            self._sync_visual_from_data(prim, fields=['style'] if style_only else None)

    def addPrimitive(self, data: PrimitiveData, layer_id: str = None, record_history: bool = True) -> str:
        """添加图元（统一提交链路，触发一次 primitiveAdded）"""
        validate_primitive_data(data)
        if layer_id is None and self.default_drawing_layer_id is not None:
            target_layer_id = self.default_drawing_layer_id
            if self.layer_manager.getLayer(target_layer_id) is None:
                raise ValueError(f"默认绘图图层不存在: {target_layer_id}")
            if not self._is_layer_editable(target_layer_id):
                self._emit_constraint_error(
                    "TARGET_LAYER_UNAVAILABLE",
                    f"目标图层 {target_layer_id} 已隐藏或锁定，无法创建对象",
                )
                return ""
            target_layer_id = self._sync_layer_to_document(target_layer_id)
        else:
            target_layer_id = self._sync_layer_to_document(layer_id)
        data.layer_id = target_layer_id

        # 同步目标图层元数据到批渲染器（zorder / visible；已短路无变化项）
        if self.batch_renderer is not None:
            tlyr = self.layer_manager.getLayer(target_layer_id)
            if tlyr is not None:
                self.batch_renderer.set_layer_meta(tlyr.id, tlyr.zorder, tlyr.visible)

        # 创建visual
        visual = self._createVisual(data, layer_id=target_layer_id)
        if visual is None:
            if VISPY_AVAILABLE and self.view:
                raise ValueError(f"无法创建visual: {data.type_name}")

        # 创建Primitive对象（深拷贝避免外部修改绕过提交入口）
        data_copy = clone_primitive_snapshot(data)
        primitive = Primitive(
            id=data_copy.id,
            data=data_copy,
            visual=visual,
            type_name=data_copy.type_name,
            layer_id=target_layer_id,
        )

        # 添加到图层管理器
        self.layer_manager.addPrimitive(primitive, target_layer_id)

        # 同步到 DrawingDocument
        if record_history:
            op = self.document.make_add_operation(data_copy, target_layer_id, label=f"添加 {data_copy.type_name}")
            self.document.commit(op, source="user")
        else:
            from .document import EntityRecord
            self.document._put_entity(EntityRecord(id=data_copy.id, kind=data_copy.type_name, data=clone_primitive_snapshot(data_copy), layer_id=target_layer_id))
            self.document.revision += 1

        ent = self.document.entities.get(data_copy.id)
        self.view_cache.put(data_copy.id, visual, ent.geom_revision if ent else 1, ent.style_revision if ent else 1)

        if hasattr(self, 'selection_manager'):
            self.selection_manager.invalidateSpatialIndex()
        # 更新Canvas
        if self.canvas:
            self.canvas.update()

        self.primitiveAdded.emit(data_copy.id)
        return data_copy.id

    def generateHandlePoints(self, primitive_id: str, layer_id: str = None) -> List[str]:
        """显式命令：为指定图元生成独立的端点图元（不自动绑定/删除）。"""
        prim = self.layer_manager.getPrimitive(primitive_id)
        if prim is None:
            return []
        data = prim.data
        points = []
        if isinstance(data, LineData):
            points = list(data.points)
        elif isinstance(data, RectangleData):
            x, y = data.pos
            w, h = data.size
            points = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        elif isinstance(data, CircleData):
            cx, cy = data.center
            rx, ry = data.radius if isinstance(data.radius, tuple) else (data.radius, data.radius)
            points = [(cx, cy), (cx + float(rx), cy)]
        elif isinstance(data, BezierData):
            points = list(data.control_points)
        elif isinstance(data, PolygonData):
            points = list(data.vertices)

        target_layer = layer_id or prim.layer_id
        handle_style = data.style.copy()
        handle_style.lineColor = (1.0, 0.5, 0.0, 1.0)
        handle_style.fillColor = (1.0, 1.0, 1.0, 1.0)
        created_ids: List[str] = []
        for pt in points:
            pd = PointData(x=float(pt[0]), y=float(pt[1]), radius=4.0, style=handle_style.copy(), with_handles=False)
            created_ids.append(self.addPrimitive(pd, target_layer))
        return created_ids

    def _createHandles(self, data: PrimitiveData, layer_id: str = None):
        """编辑辅助层开关不再生成独立 PointData 图元（D07）。"""
        return None

    def removePrimitive(self, primitive_id: str, record_history: bool = True) -> bool:
        """移除图元（统一提交链路，触发一次 primitiveRemoved）"""
        return self.removePrimitives([primitive_id], record_history=record_history) > 0

    def _sync_extensions(self) -> None:
        self.extensions.snaps.clear()
        self.extensions.constraints.clear()
        self.extensions.relations.clear()
        self.extensions.adapters.clear()
        if self._map_enabled:
            self.extensions.register_snap(self._map_snap)
            self.extensions.register_constraint(self._map_constraint)
            self.extensions.register_relation(self._map_relation)
            self.extensions.register_adapter(self._map_adapter)
        if self._eng_enabled:
            self.extensions.register_snap(self._eng_snap)
            self.extensions.register_constraint(self._eng_constraint)
            self.extensions.register_relation(self._eng_relation)

    def setEngineeringEnabled(self, enabled: bool) -> None:
        self._eng_enabled = bool(enabled)
        self._sync_extensions()

    def setMapEnabled(self, enabled: bool) -> None:
        self._map_enabled = bool(enabled)
        self._sync_extensions()

    def setBasemapCalibration(self, calibration: Optional[BasemapCalibration]) -> None:
        self._basemap_calibration = calibration
        if calibration is not None:
            self.document.metadata["basemapCalibration"] = calibration.to_dict()
        else:
            self.document.metadata.pop("basemapCalibration", None)

    def getBasemapCalibration(self) -> Optional[BasemapCalibration]:
        return self._basemap_calibration

    def planBasemapReplacement(self, new_cal: BasemapCalibration, check_pixels=((0, 0), (10, 10))) -> dict:
        if self._basemap_calibration is None:
            raise ValueError("当前文档未设置底图配准元数据")
        return plan_basemap_replacement(self._basemap_calibration, new_cal, check_pixels=check_pixels)

    def _ensure_semantic_layer(self, layer_id: str, name: str, zorder: int) -> None:
        if self.layer_manager.getLayer(layer_id) is None:
            lyr = self.layer_manager.addLayer(name, zorder=zorder)
            self.layer_manager.layers.pop(lyr.id, None)
            if lyr.id in self.layer_manager._order:
                self.layer_manager._order.remove(lyr.id)
            lyr.id = layer_id
            self.layer_manager.layers[layer_id] = lyr
            self.layer_manager._order.append(layer_id)
            self.layer_manager._sortLayers()

    def addStation(self, x: float, y: float, name: str = "", station_id: str = None, layer_id: str = "stations", yaw_deg: float = 0.0) -> str:
        import uuid
        sid = station_id or f"st_{uuid.uuid4().hex[:6]}"
        st_name = name or sid
        self._ensure_semantic_layer(layer_id, "站点", zorder=3)
        map_add_station(self.document, sid, st_name, float(x), float(y), yaw_deg=yaw_deg, layer_id=layer_id)
        ent = self.document.entities[sid]
        data_copy = clone_primitive_snapshot(ent.data)
        vis = self._createVisual(data_copy, layer_id=layer_id)
        prim = Primitive(id=sid, data=data_copy, visual=vis, type_name=data_copy.type_name, layer_id=layer_id)
        self.layer_manager.addPrimitive(prim, layer_id)
        self.view_cache.put(sid, vis, ent.geom_revision, ent.style_revision)
        self.selection_manager.invalidateSpatialIndex()
        self.selection_manager.selectPrimitive(sid, append=False)
        if self.canvas:
            self.canvas.update()
        self.primitiveAdded.emit(sid)
        return sid

    def addPath(
        self,
        start_station_id: str,
        end_station_id: str,
        path_id: str = None,
        layer_id: str = "paths",
        direction: str = "forward",
        persistent_fixed_length_m: float = None,
    ) -> str:
        self._ensure_semantic_layer(layer_id, "路径", zorder=2)
        pid = map_add_path(
            self.document,
            start_station_id,
            end_station_id,
            path_id=path_id,
            layer_id=layer_id,
            direction=direction,
            persistent_fixed_length_m=persistent_fixed_length_m,
        )
        ent = self.document.entities[pid]
        data_copy = clone_primitive_snapshot(ent.data)
        vis = self._createVisual(data_copy, layer_id=layer_id)
        prim = Primitive(id=pid, data=data_copy, visual=vis, type_name=data_copy.type_name, layer_id=layer_id)
        self.layer_manager.addPrimitive(prim, layer_id)
        self.view_cache.put(pid, vis, ent.geom_revision, ent.style_revision)
        self.selection_manager.invalidateSpatialIndex()
        self.selection_manager.selectPrimitive(pid, append=False)
        if self.canvas:
            self.canvas.update()
        self.primitiveAdded.emit(pid)
        return pid

    def getPathDirection(self, path_id: str) -> Optional[str]:
        """获取路径方向（'forward' | 'reverse' | 'bidirectional'），非路径返回 None。"""
        return map_get_path_direction(self.document, path_id)

    def setPathDirection(self, path_id: str, direction: str) -> bool:
        """设置路径方向（单步可撤销，无变化或锁定时返回 False）。"""
        changed = map_set_path_direction(
            self.document,
            path_id,
            direction,
            layer_locked_fn=self._is_layer_locked,
        )
        if changed:
            if self.canvas:
                self.canvas.update()
            self.primitiveUpdated.emit(path_id)
        return changed

    def createRectangleWithSize(self, pos: tuple, width_text: str, height_text: str, default_unit: str = "mm", layer_id: str = None) -> str:
        w, h = parse_size_input(width_text, height_text, default_unit=default_unit, target_unit=self.document.unit)
        data = RectangleData(pos=(float(pos[0]), float(pos[1])), size=(w, h), style=self.getDefaultStyle())
        return self.addPrimitive(data, layer_id=layer_id)

    def removePrimitives(self, primitive_ids: List[str], record_history: bool = True, cascade: bool = False) -> int:
        """批量移除图元（一次删除一步历史；若站点被路径引用且 cascade=False 则阻止并发出 deleteBlocked）。"""
        valid_ids = [pid for pid in dict.fromkeys(primitive_ids) if self.layer_manager.getPrimitive(pid) is not None]
        if not valid_ids:
            return 0

        editable_ids = []
        for pid in valid_ids:
            prim = self.layer_manager.getPrimitive(pid)
            lyr = self.layer_manager.getLayer(prim.layer_id) if prim else None
            if prim and not prim.data.locked and (lyr is None or not lyr.locked):
                editable_ids.append(pid)
        if not editable_ids:
            return 0

        # 扩展依赖校验（如删除被路径引用的站点）
        issues = self.extensions.validate_delete(self.document, editable_ids)
        if issues and not cascade:
            self.deleteBlocked.emit(issues)
            return 0

        # cascade=True 时把关联路径一并加入同一撤销事务（若级联目标锁定则整批拒绝）
        if issues and cascade:
            extra = []
            locked_cascade = []
            for iss in issues:
                for eid in iss.entity_ids:
                    if eid in editable_ids:
                        continue
                    prim = self.layer_manager.getPrimitive(eid)
                    if prim is None:
                        continue
                    if prim.data.locked or self._is_layer_locked(prim.layer_id):
                        if eid not in locked_cascade:
                            locked_cascade.append(eid)
                    elif eid not in extra:
                        extra.append(eid)
            if locked_cascade:
                self._emit_constraint_error(
                    "CASCADE_TARGET_LOCKED",
                    f"级联目标对象或其所在图层已锁定，已拒绝删除: {', '.join(locked_cascade)}",
                    entity_ids=tuple(locked_cascade),
                )
                return 0
            editable_ids.extend(extra)

        if record_history:
            op = self.document.make_remove_operation(editable_ids, label=f"删除 {len(editable_ids)} 个对象")
            self.document.commit(op, source="user")
        else:
            rm_set = set(editable_ids)
            for pid in editable_ids:
                self.document._pop_entity(pid)
            for rid in [
                k for k, rel in self.document.relations.items()
                if rel.source_id in rm_set
                or rel.target_id in rm_set
                or rel.metadata.get("pathId") in rm_set
            ]:
                del self.document.relations[rid]
            self.document.revision += 1

        if hasattr(self, 'selection_manager'):
            remaining = [pid for pid in self.selection_manager.getSelectedPrimitives() if pid not in editable_ids]
            if len(remaining) != len(self.selection_manager.getSelectedPrimitives()):
                self.selection_manager.setSelection(remaining)

        with self.batch_build():
            if self.batch_renderer is not None:
                self.batch_renderer.remove_entities(editable_ids)
            for pid in editable_ids:
                prim = self.layer_manager.removePrimitive(pid)
                if prim and prim.visual and getattr(prim.visual, '_renderer', None) is None:
                    prim.visual.destroy()
                self.view_cache.remove(pid)
                self.primitiveRemoved.emit(pid)

        if hasattr(self, 'selection_manager'):
            self.selection_manager.invalidateSpatialIndex()
        if self.canvas:
            self.canvas.update()
        return len(editable_ids)

    def updatePrimitive(self, primitive_id: str, **kwargs) -> bool:
        """更新图元数据与 Visual（校验字段与数值合法性，D06；维护站点与路径绑定约束）。"""
        primitive = self.layer_manager.getPrimitive(primitive_id)
        if primitive is None:
            return False
        if not kwargs:
            return True

        lyr = self.layer_manager.getLayer(primitive.layer_id)
        if primitive.data.locked or (lyr is not None and lyr.locked):
            return False

        # 校验未知字段，明确失败
        allowed_fields = set(primitive.data.__dataclass_fields__.keys()) - {'id', 'type_name', 'layer_id'}
        unknown = [k for k in kwargs.keys() if k not in allowed_fields]
        if unknown:
            raise ValueError(f"图元 {primitive.data.type_name} 不支持的字段: {unknown}")

        candidate = clone_primitive_snapshot(primitive.data)
        changed_fields: List[str] = []
        for key, value in kwargs.items():
            if key == 'style':
                if not isinstance(value, StyleData):
                    raise TypeError(f"style 必须是 StyleData 实例，实际: {type(value).__name__}")
                candidate.style = value.copy()
            else:
                setattr(candidate, key, value)
            changed_fields.append(key)

        validate_primitive_data(candidate)

        doc_ent = self.document.entities.get(primitive_id)
        # 禁止直接修改绑定路径的 points 使其脱离站点
        bound_rel = find_path_relation_for_entity(self.document, primitive_id)
        if bound_rel is not None and 'points' in changed_fields:
            src_ent = self.document.entities.get(bound_rel.source_id)
            dst_ent = self.document.entities.get(bound_rel.target_id or "")
            if src_ent is not None and dst_ent is not None:
                pts = np.asarray(candidate.points, dtype=np.float64)
                expected = np.array(
                    [[float(src_ent.data.x), float(src_ent.data.y)], [float(dst_ent.data.x), float(dst_ent.data.y)]],
                    dtype=np.float64,
                )
                if pts.shape != expected.shape or not np.allclose(pts, expected, atol=1e-6, rtol=0.0):
                    raise ValueError(
                        f"绑定路径 {primitive_id} 端点受站点约束 ({bound_rel.source_id}, {bound_rel.target_id})，禁止脱离站点"
                    )

        # 站点位置更新统一走联动事务（一步撤销 + 持续定长/路径锁定校验）
        if doc_ent is not None and doc_ent.kind == "station" and ('x' in changed_fields or 'y' in changed_fields):
            cs = commit_linked_move(
                self.document,
                {primitive_id: (float(candidate.x), float(candidate.y))},
                label="更新属性",
                source="api",
                station_data_overrides={primitive_id: candidate},
                station_changed_fields={primitive_id: changed_fields},
                layer_locked_fn=self._is_layer_locked,
            )
            for eid in cs.updated:
                ent = self.document.entities.get(eid)
                prim = self.layer_manager.getPrimitive(eid)
                if ent is not None and prim is not None:
                    prim.data = clone_primitive_snapshot(ent.data)
                    self._sync_visual_from_data(prim, fields=cs.affected_fields.get(eid))
                    self.view_cache.put(eid, prim.visual, ent.geom_revision, ent.style_revision)
            if hasattr(self, 'selection_manager'):
                self.selection_manager.invalidateSpatialIndex()
                self.selection_manager.updateHighlights()
            self._updateHandleOverlay()
            if self.canvas:
                self.canvas.update()
            for eid in cs.updated:
                self.primitiveUpdated.emit(eid)
            return True

        # 提交到文档并记录一步历史
        op = self.document.make_update_operation(primitive_id, candidate, changed_fields=changed_fields, label="更新属性")
        self.document.commit(op, source="api")

        primitive.data = candidate
        self._sync_visual_from_data(primitive, fields=changed_fields)
        ent = self.document.entities.get(primitive_id)
        self.view_cache.put(primitive_id, primitive.visual, ent.geom_revision if ent else 1, ent.style_revision if ent else 1)

        if hasattr(self, 'selection_manager'):
            self.selection_manager.invalidateSpatialIndex()
            self.selection_manager.updateHighlights()
        if self.canvas:
            self.canvas.update()
        self.primitiveUpdated.emit(primitive_id)
        return True

    def getPrimitiveSnapshot(self, primitive_id: str) -> Optional[PrimitiveData]:
        """返回图元数据的隔离快照（不暴露内部可变引用）。"""
        prim = self.layer_manager.getPrimitive(primitive_id)
        return clone_primitive_snapshot(prim.data) if prim else None

    def undo(self) -> bool:
        return self.document.undo()

    def redo(self) -> bool:
        return self.document.redo()

    def canUndo(self) -> bool:
        return self.document.can_undo()

    def canRedo(self) -> bool:
        return self.document.can_redo()

    def getPrimitive(self, primitive_id: str) -> Optional[Primitive]:
        """获取图元"""
        return self.layer_manager.getPrimitive(primitive_id)

    def getAllPrimitives(self, include_hidden: bool = False) -> List[Primitive]:
        """获取所有图元"""
        return self.layer_manager.getAllPrimitives(include_hidden=include_hidden)

    def clearAll(self) -> None:
        """清空所有图元（包含隐藏图层中的对象，并按 §8.1 对每个移除 ID 发一次 primitiveRemoved）。"""
        removed_ids = []
        for primitive in self.layer_manager.getAllPrimitives(include_hidden=True):
            removed_ids.append(primitive.id)
            if primitive.visual:
                primitive.visual.destroy()

        if self.batch_renderer is not None:
            self.batch_renderer.clear()
        self.view_cache.clear()
        self.layer_manager.clear()
        self.document.entities.clear()
        self.document.relations.clear()
        self.document.layers.clear()
        self.document._layer_order.clear()
        self.document._layer_entity_order.clear()
        self.document.clear_history()
        for lyr in self.layer_manager.getAllLayers():
            self.document.ensure_layer(lyr.id, name=lyr.name, zorder=lyr.zorder, visible=lyr.visible, locked=lyr.locked)

        self.selection_manager.clearSelection()
        self.selection_manager.invalidateSpatialIndex()
        self._clearHandleOverlay()

        for pid in removed_ids:
            self.primitiveRemoved.emit(pid)

        if self.canvas:
            self.canvas.update()
            
    # ==================== Visual创建 ====================
    
    def _createVisual(self, data: PrimitiveData, layer_id: Optional[str] = None):
        """根据数据创建 Visual 对象（默认走 Batched2DRenderer 合批 + depth_test=False）。"""
        if not VISPY_AVAILABLE or not self.view:
            return None

        target_layer = layer_id or data.layer_id or (self.layer_manager.getAllLayers()[0].id if self.layer_manager.getAllLayers() else "default")
        lyr = self.layer_manager.getLayer(target_layer)
        zorder = lyr.zorder if lyr is not None else 0
        if self.batch_renderer is not None and self.batch_renderer.supports(data):
            self.batch_renderer.set_layer_meta(target_layer, zorder, lyr.visible if lyr is not None else True)
            return self.batch_renderer.add_entity(clone_primitive_snapshot(data), target_layer)

        style = data.style
        visual_id = self._generate_visual_id()
        
        try:
            if isinstance(data, ImageData):
                if data.data is not None:
                    ox, oy = self.getRenderOrigin()
                    pos_local = (float(data.pos[0]) - ox, float(data.pos[1]) - oy)
                    entry = ImageEntry(
                        self.view, visual_id,
                        data=data.data,
                        pos=pos_local,
                        interpolation=data.interpolation
                    )
                    if self.batch_renderer is not None:
                        self.batch_renderer.set_layer_meta(target_layer, zorder, lyr.visible if lyr is not None else True)
                        self.batch_renderer.register_external(data.id, target_layer, entry.visual, visible=bool(data.visible))
                    else:
                        apply_2d_painter_gl_state(entry.visual, order=zorder * 10000)
                    return entry
                    
        except Exception as e:
            print(f"创建Visual失败: {e}")
            
        return None
        
    # ==================== 鼠标事件处理 ====================
    
    def _onMousePress(self, event):
        """鼠标按下事件"""
        if not self.canvas:
            return
            
        # 检查event.pos是否有效
        if event.pos is None:
            return
            
        # 获取按钮类型
        button_map = {1: 'left', 2: 'right', 3: 'middle'}
        button = button_map.get(event.button, 'left')
        
        # 获取修饰键
        modifiers = set()
        event_modifiers = getattr(event, 'modifiers', None)
        if event_modifiers:
            if hasattr(event_modifiers, '__iter__'):
                for mod in event_modifiers:
                    if hasattr(mod, 'name'):
                        modifiers.add(mod.name.lower())
                        
        # 处理事件
        result = self.interaction_manager.handleMousePress(
            event.pos[0], event.pos[1],
            button=button,
            modifiers=modifiers
        )
        
        # 更新预览
        self._updatePreview()
        
        # 更新Canvas
        if result.get('handled'):
            event.handled = True
            if self.canvas:
                self.canvas.update()
                
    def _onCanvasMouseMove(self, event):
        """处理Canvas级别的鼠标移动，仅用于坐标更新"""
        if event.pos is None:
            return
            
        # 发送坐标更新信号
        if self.coordinate_system:
            world_pos = self.coordinate_system.screenToWorld(event.pos[0], event.pos[1])
            self.mouseMoved.emit(event.pos, world_pos)

    def _onMouseMove(self, event):
        """鼠标移动事件"""
        if not self.canvas:
            return
            
        # 检查event.pos是否有效
        if event.pos is None:
            return
            
        # 处理事件
        result = self.interaction_manager.handleMouseMove(
            event.pos[0], event.pos[1]
        )
        
        # 更新预览
        self._updatePreview()
        
        # 更新Canvas（如果有变化）
        if result.get('handled') or result.get('moving') or result.get('dragging'):
            event.handled = True
            if self.canvas:
                self.canvas.update()
                
    def _onMouseRelease(self, event):
        """鼠标释放事件"""
        if not self.canvas:
            return
            
        # 检查event.pos是否有效
        if event.pos is None:
            return
            
        # 移除图元
        # ... ensure removeLayer cleans visuals & selection too (done in drawing_widget.removeLayer)
        button_map = {1: 'left', 2: 'right', 3: 'middle'}
        button = button_map.get(event.button, 'left')

        # 处理事件
        if button == 'left':
            self._updatePreview()
        # 获取释放时的修饰键
        modifiers = set()
        event_modifiers = getattr(event, 'modifiers', None)
        if event_modifiers:
            if hasattr(event_modifiers, '__iter__'):
                for mod in event_modifiers:
                    if hasattr(mod, 'name'):
                        modifiers.add(mod.name.lower())
        result = self.interaction_manager.handleMouseRelease(
            event.pos[0], event.pos[1],
            button=button,
            modifiers=modifiers,
        )
        
        # 更新预览
        self._updatePreview()
        
        # 更新Canvas
        if result.get('handled') or result.get('moved') or result.get('created'):
            event.handled = True
            if self.canvas:
                self.canvas.update()
                
    def _onMouseWheel(self, event):
        """鼠标滚轮事件"""
        if not self.canvas or not self.view:
            return
            
        # 检查event.pos是否有效
        if event.pos is None:
            return
            
        # 如果相机交互被禁用（非默认模式），手动处理缩放
        if not self.view.camera.interactive:
            # 获取缩放因子
            # delta通常是(0, 1)或(0, -1)
            delta = event.delta[1]
            scale_factor = 1.1
            
            if delta > 0:
                # 滚轮向上，放大 (Zoom In)，缩小可视区域
                scale = 1.0 / scale_factor
            else:
                # 滚轮向下，缩小 (Zoom Out)，扩大可视区域
                scale = scale_factor
                
            # 获取鼠标位置作为中心点
            # 注意：camera.zoom 需要世界坐标作为中心点，而 event.pos 是屏幕坐标
            center = event.pos
            if self.coordinate_system:
                center = self.coordinate_system.screenToWorld(event.pos[0], event.pos[1])
            
            # 应用缩放
            self.view.camera.zoom(scale, center)
            self._onCameraTransformChanged()
            event.handled = True
            if self.canvas:
                self.canvas.update()
                
    def _onMouseDoubleClick(self, event):
        """鼠标双击事件"""
        if not self.canvas:
            return
            
        # 处理事件
        result = self.interaction_manager.handleDoubleClick(
            event.pos[0], event.pos[1]
        )
        
        # 清除预览
        self._clearPreview()
        
        # 更新Canvas
        if result.get('handled'):
            if self.canvas:
                self.canvas.update()
                
    # ==================== 预览管理 ====================
    
    def _updatePreview(self) -> None:
        """更新预览图元"""
        if not VISPY_AVAILABLE:
            return
            
        # 获取预览数据
        preview_data = self.interaction_manager.getCurrentPreview()
        if preview_data is None:
            self._clearPreview()
            return
            
        try:
            preview_type = preview_data.get('type')
            from vispy.scene import visuals
            
            # 检查是否需要重建visual
            if self._preview_type != preview_type:
                self._clearPreview()
                self._preview_type = preview_type
                
                # 创建新的visual
                if preview_type == 'line':
                    self._preview_visual = visuals.Line(
                        pos=np.zeros((0, 2), dtype=np.float32),
                        color=(0.5, 0.5, 0.5, 0.6),
                        width=1.0,
                        parent=self.view.scene
                    )
                elif preview_type == 'path':
                    self._preview_visual = visuals.Line(
                        pos=np.zeros((0, 2), dtype=np.float32),
                        color=(0.07, 0.42, 0.95, 0.9),
                        width=2.5,
                        parent=self.view.scene
                    )
                elif preview_type == 'rectangle':
                    # 使用Line绘制矩形边框作为预览
                    self._preview_visual = visuals.Line(
                        pos=np.zeros((0, 2), dtype=np.float32),
                        color=(0.5, 0.5, 0.5, 0.6),
                        width=1.0,
                        parent=self.view.scene
                    )
                elif preview_type == 'circle':
                    self._preview_visual = visuals.Ellipse(
                        center=(0, 0), radius=1,
                        color=(0.5, 0.5, 0.5, 0.3),
                        border_color=(0.5, 0.5, 0.5, 0.6),
                        parent=self.view.scene
                    )
                elif preview_type == 'ellipse':
                    self._preview_visual = visuals.Ellipse(
                        center=(0, 0), radius=(1, 1),
                        color=(0.5, 0.5, 0.5, 0.3),
                        border_color=(0.5, 0.5, 0.5, 0.6),
                        parent=self.view.scene
                    )
                elif preview_type == 'box_select':
                    self._preview_visual = visuals.Line(
                        pos=np.zeros((0, 2), dtype=np.float32),
                        color=(0.3, 0.7, 1.0, 0.8),
                        width=1.0,
                        parent=self.view.scene
                    )
                elif preview_type == 'bezier':
                    # 主visual显示曲线
                    self._preview_visual = visuals.Line(
                        pos=np.zeros((0, 2), dtype=np.float32),
                        color=(0.5, 0.5, 0.5, 0.8),
                        width=1.0,
                        parent=self.view.scene
                    )
                    # 辅助visual显示控制多边形
                    self._preview_aux_visual = visuals.Line(
                        pos=np.zeros((0, 2), dtype=np.float32),
                        color=(0.5, 0.5, 0.5, 0.4),
                        width=1.0,
                        parent=self.view.scene
                    )
                elif preview_type == 'polygon':
                    self._preview_visual = visuals.Line(
                        pos=np.zeros((0, 2), dtype=np.float32),
                        color=(0.5, 0.5, 0.5, 0.6),
                        width=1.0,
                        connect='strip',
                        parent=self.view.scene
                    )

            # 更新数据（扣除 float64 局部渲染原点后上传 float32）
            ox, oy = self.getRenderOrigin()
            if preview_type in ('line', 'path'):
                points = self._to_gpu_xy(preview_data['points'])
                self._preview_visual.set_data(pos=points)
                
            elif preview_type == 'rectangle':
                x, y = preview_data['x1'], preview_data['y1']
                w, h = preview_data['width'], preview_data['height']
                vertices = self._to_gpu_xy([
                    [x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y]
                ])
                self._preview_visual.set_data(pos=vertices)
                
            elif preview_type == 'circle':
                center = preview_data['center']
                radius = preview_data['radius']
                self._preview_visual.center = (float(center[0]) - ox, float(center[1]) - oy)
                self._preview_visual.radius = radius[0] # Vispy Ellipse radius can be float or tuple, but CircleData uses tuple now for consistency

            elif preview_type == 'ellipse':
                center = preview_data['center']
                radius = preview_data['radius']
                self._preview_visual.center = (float(center[0]) - ox, float(center[1]) - oy)
                self._preview_visual.radius = radius
                
            elif preview_type == 'box_select':
                x1, y1 = preview_data['x1'], preview_data['y1']
                x2, y2 = preview_data['x2'], preview_data['y2']
                mode = preview_data.get('mode', 'contain')
                vertices = self._to_gpu_xy([
                    [x1, y1], [x2, y1], [x2, y2], [x1, y2], [x1, y1]
                ])
                # 左→右包含用蓝实线，右→左相交用绿/青色虚线效果（通过分段点模拟虚线兼容所有 GL）
                if mode == 'intersect':
                    color = (0.05, 0.58, 0.53, 0.9)
                    dash_pts = []
                    segs = [(vertices[i], vertices[i + 1]) for i in range(4)]
                    for a, b in segs:
                        length = float(np.linalg.norm(b - a))
                        steps = max(2, int(length / max(self.coordinate_system.distanceScreenToWorld(10.0), 1e-4)))
                        for s in range(0, steps, 2):
                            t0 = s / steps
                            t1 = min(1.0, (s + 1) / steps)
                            dash_pts.append(a + (b - a) * t0)
                            dash_pts.append(a + (b - a) * t1)
                    self._preview_visual.set_data(
                        pos=np.array(dash_pts, dtype=np.float32) if dash_pts else vertices,
                        color=color,
                        connect='segments',
                    )
                else:
                    self._preview_visual.set_data(
                        pos=vertices,
                        color=(0.14, 0.47, 0.93, 0.95),
                        connect='strip',
                    )
                
            elif preview_type == 'bezier':
                points = self._to_gpu_xy(preview_data['points'])
                
                # 更新控制多边形
                if self._preview_aux_visual:
                    self._preview_aux_visual.set_data(pos=points)
                
                # 计算并更新曲线
                n = len(points) - 1
                if n < 1:
                    curve_points = points
                else:
                    num_samples = 50
                    t_values = np.linspace(0, 1, num_samples)
                    curve_points = np.zeros((num_samples, 2))
                    combinations = [math.comb(n, i) for i in range(n + 1)]
                    for i in range(n + 1):
                        basis = combinations[i] * ((1 - t_values) ** (n - i)) * (t_values ** i)
                        curve_points += np.outer(basis, points[i])
                    curve_points = curve_points.astype(np.float32)
                
                self._preview_visual.set_data(pos=curve_points)

            elif preview_type == 'polygon':
                points = self._to_gpu_xy(preview_data['points'])
                self._preview_visual.set_data(pos=points)
            
            # 确保创建后立即更新Canvas
            if self._preview_visual is not None:
                apply_2d_painter_gl_state(self._preview_visual, order=10_050_000)
            if self._preview_aux_visual is not None:
                apply_2d_painter_gl_state(self._preview_aux_visual, order=10_049_000)
            if self.canvas:
                self.canvas.update()
                
        except Exception as e:
            print(f"更新预览失败: {e}")
            import traceback
            traceback.print_exc()
            
    def _camera_state_key(self) -> Optional[tuple]:
        if self.view is None or not hasattr(self.view, 'camera'):
            return None
        cam = self.view.camera
        rect = getattr(cam, 'rect', None)
        if rect is None or not hasattr(rect, 'left') or not hasattr(rect, 'width'):
            return None
        ox, oy = self.getRenderOrigin()
        cs = self.canvas.size if (self.canvas is not None and self.canvas.size is not None and len(self.canvas.size) == 2) else (0, 0)
        return (
            round(float(rect.left) + ox, 9),
            round(float(rect.bottom) + oy, 9),
            round(float(rect.width), 9),
            round(float(rect.height), 9),
            int(cs[0]),
            int(cs[1]),
        )

    def _onCameraTransformChanged(self, _event=None) -> None:
        if getattr(self, '_is_shutdown', False):
            return
        if self.batch_renderer is not None:
            self.batch_renderer.sync_camera_scale()
        state = self._camera_state_key()
        if state != getattr(self, '_last_camera_state', None):
            self._last_camera_state = state
            self.cameraChanged.emit()

    def setRenderOrigin(self, ox: float, oy: float) -> None:
        """Set float64 local rendering origin while keeping world coordinates exact."""
        if hasattr(self, 'coordinate_system') and self.coordinate_system is not None:
            self.coordinate_system.set_render_origin(ox, oy)
        if self.batch_renderer is not None:
            self.batch_renderer.set_origin(ox, oy)
        if hasattr(self, 'selection_manager'):
            self.selection_manager.updateHighlights()
        self._updateHandleOverlay()
        self._onCameraTransformChanged()
        if self.canvas:
            self.canvas.update()

    def getRenderOrigin(self) -> Tuple[float, float]:
        if hasattr(self, 'coordinate_system') and self.coordinate_system is not None:
            return self.coordinate_system.get_render_origin()
        return (0.0, 0.0)

    def setWorldViewRect(self, left: float, bottom: float, width: float, height: float, auto_origin: bool = True) -> None:
        """Set camera view rect in float64 world coords; automatically picks local origin at >=1e4."""
        cx = float(left) + float(width) * 0.5
        cy = float(bottom) + float(height) * 0.5
        if auto_origin and (abs(cx) >= 1e4 or abs(cy) >= 1e4):
            ox, oy = round(cx), round(cy)
        elif auto_origin:
            ox, oy = (0.0, 0.0)
        else:
            ox, oy = self.getRenderOrigin()
        self.setRenderOrigin(ox, oy)
        if self.view is not None and hasattr(self.view, 'camera'):
            self.view.camera.rect = (float(left) - ox, float(bottom) - oy, float(width), float(height))
        if self.batch_renderer is not None:
            self.batch_renderer.sync_camera_scale()

    def getWorldViewRect(self) -> Tuple[float, float, float, float]:
        """Return camera view rect in float64 world coordinates."""
        ox, oy = self.getRenderOrigin()
        if self.view is not None and hasattr(self.view, 'camera') and hasattr(self.view.camera, 'rect'):
            r = self.view.camera.rect
            return (float(r.left) + ox, float(r.bottom) + oy, float(r.width), float(r.height))
        return (ox, oy, 1.0, 1.0)

    def _to_gpu_xy(self, pts) -> np.ndarray:
        if hasattr(self, 'coordinate_system') and self.coordinate_system is not None:
            return self.coordinate_system.to_gpu_xy(pts)
        return np.asarray(pts, dtype=np.float32)

    def _clearPreview(self) -> None:
        """清除预览图元"""
        try:
            # 清除主预览
            if self._preview_visual:
                if hasattr(self._preview_visual, 'parent'):
                    self._preview_visual.parent = None
                self._preview_visual = None
                
            # 清除辅助预览
            if self._preview_aux_visual:
                if hasattr(self._preview_aux_visual, 'parent'):
                    self._preview_aux_visual.parent = None
                self._preview_aux_visual = None
            
            self._preview_type = None
            
            # 立即更新scene以确保移除生效
            if hasattr(self, 'canvas') and self.canvas:
                self.canvas.update()
                
        except Exception as e:
            print(f"清除预览图元失败: {e}")
            self._preview_visual = None
            self._preview_aux_visual = None
            self._preview_type = None
            
    # ==================== 信号处理 ====================
    
    def _onPrimitiveCreated(self, data: PrimitiveData):
        """处理交互式图元创建信号：统一提交并自动选中新对象。"""
        try:
            pid = self.addPrimitive(data)
            if pid and hasattr(self, 'selection_manager'):
                self.selection_manager.selectPrimitive(pid, append=False)
        except Exception as e:
            print(f"添加图元失败: {e}")

    def _classify_move_targets(self, primitive_ids: List[str]):
        """Split unique selected IDs into moving stations, moving unbound entities, and bound paths."""
        moving_station_ids: List[str] = []
        moving_unbound_ids: List[str] = []
        bound_paths_selected: List[str] = []
        for pid in dict.fromkeys(primitive_ids):
            primitive = self.layer_manager.getPrimitive(pid)
            if primitive is None:
                continue
            if find_path_relation_for_entity(self.document, pid) is not None:
                bound_paths_selected.append(pid)
                continue
            if primitive.data.locked or self._is_layer_locked(primitive.layer_id):
                continue
            ent = self.document.entities.get(pid)
            if ent is not None and ent.kind == "station":
                moving_station_ids.append(pid)
            else:
                moving_unbound_ids.append(pid)
        station_set = set(moving_station_ids)
        unattached_bound_paths = []
        for pid in bound_paths_selected:
            rel = find_path_relation_for_entity(self.document, pid)
            if rel is None:
                continue
            if rel.source_id not in station_set and (rel.target_id not in station_set):
                unattached_bound_paths.append(pid)
        return moving_station_ids, moving_unbound_ids, bound_paths_selected, unattached_bound_paths

    def _onDragPreviewMoved(self, primitive_ids: List[str], total_dx: float, total_dy: float):
        """拖动预览：仅从冻结快照平移 Visual（含绑定站点联动路径），不写模型或历史（D03）。"""
        moving_station_ids, moving_unbound_ids, _bound_sel, _unattached = self._classify_move_targets(primitive_ids)
        if not moving_station_ids and not moving_unbound_ids:
            return

        linked_rels = find_linked_path_relations(self.document, moving_station_ids) if moving_station_ids else []
        # 如果任意联动路径已锁定，整组手势禁止预览偏移（与原子提交拒绝保持一致）
        for rel in linked_rels:
            pid = rel.metadata.get("pathId")
            if pid and pid in self.document.entities:
                pe = self.document.entities[pid]
                if pe.data.locked or self._is_layer_locked(pe.layer_id):
                    return

        batch_updates = {}
        proposed_station_pos = {}

        for sid in moving_station_ids:
            primitive = self.layer_manager.getPrimitive(sid)
            if primitive is None:
                continue
            if sid not in self._drag_preview_snapshots:
                self._drag_preview_snapshots[sid] = clone_primitive_snapshot(primitive.data)
            orig = self._drag_preview_snapshots[sid]
            preview = translate_primitive_data(orig, total_dx, total_dy)
            batch_updates[sid] = preview
            proposed_station_pos[sid] = (float(preview.x), float(preview.y))

        for rel in linked_rels:
            pid = rel.metadata.get("pathId")
            if not pid:
                continue
            path_prim = self.layer_manager.getPrimitive(pid)
            if path_prim is None:
                continue
            if pid not in self._drag_preview_snapshots:
                self._drag_preview_snapshots[pid] = clone_primitive_snapshot(path_prim.data)
            src_pos = proposed_station_pos.get(rel.source_id)
            if src_pos is None:
                src_ent = self.document.entities.get(rel.source_id)
                if src_ent is None:
                    continue
                src_pos = (float(src_ent.data.x), float(src_ent.data.y))
            dst_pos = proposed_station_pos.get(rel.target_id or "")
            if dst_pos is None and rel.target_id:
                dst_ent = self.document.entities.get(rel.target_id)
                if dst_ent is None:
                    continue
                dst_pos = (float(dst_ent.data.x), float(dst_ent.data.y))
            elif dst_pos is None:
                dst_pos = src_pos
            path_preview = clone_primitive_snapshot(self._drag_preview_snapshots[pid])
            path_preview.points = np.array([[src_pos[0], src_pos[1]], [dst_pos[0], dst_pos[1]]], dtype=np.float64)
            batch_updates[pid] = path_preview

        for primitive_id in moving_unbound_ids:
            primitive = self.layer_manager.getPrimitive(primitive_id)
            if primitive is None:
                continue
            if primitive_id not in self._drag_preview_snapshots:
                self._drag_preview_snapshots[primitive_id] = clone_primitive_snapshot(primitive.data)
            orig = self._drag_preview_snapshots[primitive_id]
            batch_updates[primitive_id] = translate_primitive_data(orig, total_dx, total_dy)

        if self.batch_renderer is not None:
            if batch_updates:
                self.batch_renderer.batch_update_drag_preview(batch_updates)
        else:
            for primitive_id, preview in batch_updates.items():
                primitive = self.layer_manager.getPrimitive(primitive_id)
                if primitive is not None and primitive.visual:
                    try:
                        primitive.visual.update_data(**self._geometry_visual_kwargs(preview))
                    except Exception:
                        pass
        if hasattr(self, 'selection_manager'):
            self.selection_manager.updateHighlights()
        if self.canvas:
            self.canvas.update()

    def _onDragCancelled(self, primitive_ids: List[str]):
        """取消拖动：从快照恢复 Visual，不改模型、不产生历史（D03）。"""
        if self.batch_renderer is not None and self._drag_preview_snapshots:
            self.batch_renderer.batch_update_drag_preview(dict(self._drag_preview_snapshots))
        else:
            for primitive_id, orig in list(self._drag_preview_snapshots.items()):
                primitive = self.layer_manager.getPrimitive(primitive_id)
                if primitive is not None and primitive.visual:
                    try:
                        primitive.visual.update_data(**self._geometry_visual_kwargs(orig))
                    except Exception:
                        pass
        self._drag_preview_snapshots.clear()
        if hasattr(self, 'selection_manager'):
            self.selection_manager.updateHighlights()
        if self.canvas:
            self.canvas.update()

    def _onStationRequested(self, wx: float, wy: float) -> None:
        if "stations" in self.layer_manager.layers and not self._is_layer_editable("stations"):
            self._emit_constraint_error("TARGET_LAYER_UNAVAILABLE", "目标图层 stations 已隐藏或锁定，无法创建站点")
            return
        try:
            self.addStation(wx, wy)
        except Exception as e:
            print(f"添加站点失败: {e}")

    def _commit_auto_station_path(
        self,
        start_station_id: Optional[str],
        start_pos: Optional[Tuple[float, float]],
        end_station_id: Optional[str],
        end_pos: Optional[Tuple[float, float]],
        fixed_len_m,
    ) -> dict:
        """Atomically create missing endpoint station(s) + path + relation in ONE undo step."""
        need_station = (start_station_id is None) or (end_station_id is None)
        if need_station and "stations" in self.layer_manager.layers and not self._is_layer_editable("stations"):
            msg = "目标图层 stations 已隐藏或锁定，无法自动创建站点"
            self._emit_constraint_error("TARGET_LAYER_UNAVAILABLE", msg)
            return {"created": False, "error": msg}
        if "paths" in self.layer_manager.layers and not self._is_layer_editable("paths"):
            msg = "目标图层 paths 已隐藏或锁定，无法创建路径"
            self._emit_constraint_error("TARGET_LAYER_UNAVAILABLE", msg)
            return {"created": False, "error": msg}
        try:
            if need_station:
                self._ensure_semantic_layer("stations", "站点", zorder=3)
            self._ensure_semantic_layer("paths", "路径", zorder=2)
            result = map_add_path_with_auto_stations(
                self.document,
                start_station_id=start_station_id,
                start_pos=start_pos,
                end_station_id=end_station_id,
                end_pos=end_pos,
                station_layer_id="stations",
                path_layer_id="paths",
            )
        except Exception as e:
            self._emit_constraint_error("PATH_ERROR", str(e))
            return {"created": False, "error": str(e)}

        auto_ids = result["auto_created_station_ids"]
        pid = result["path_id"]
        created_ids = list(auto_ids) + [pid]
        with self.batch_build():
            for eid in created_ids:
                ent = self.document.entities[eid]
                data_copy = clone_primitive_snapshot(ent.data)
                vis = self._createVisual(data_copy, layer_id=ent.layer_id)
                prim = Primitive(id=eid, data=data_copy, visual=vis, type_name=data_copy.type_name, layer_id=ent.layer_id)
                self.layer_manager.addPrimitive(prim, ent.layer_id)
                self.view_cache.put(eid, vis, ent.geom_revision, ent.style_revision)
        self.selection_manager.invalidateSpatialIndex()
        self.selection_manager.selectPrimitive(pid, append=False)
        if self.canvas:
            self.canvas.update()
        for eid in created_ids:
            self.primitiveAdded.emit(eid)
        return {"created": True, **result}

    def _onPathRequested(self, start_id: str, end_id: str, fixed_len_m) -> None:
        if "paths" in self.layer_manager.layers and not self._is_layer_editable("paths"):
            self._emit_constraint_error("TARGET_LAYER_UNAVAILABLE", "目标图层 paths 已隐藏或锁定，无法创建路径")
            return
        try:
            self.addPath(start_id, end_id)
        except Exception as e:
            self._emit_constraint_error("PATH_ERROR", str(e))

    def _onPanDeltaRequested(self, dsx: float, dsy: float) -> None:
        """空格或中键临时平移：平移相机 rect，保留当前多点草稿。"""
        if not self.view or not hasattr(self.view, 'camera') or not hasattr(self.view.camera, 'rect'):
            return
        dx_w = self.coordinate_system.distanceScreenToWorld(dsx)
        dy_w = self.coordinate_system.distanceScreenToWorld(dsy)
        r = self.view.camera.rect
        self.view.camera.rect = (r.left - dx_w, r.bottom + dy_w, r.width, r.height)
        self._onCameraTransformChanged()
        if self.canvas:
            self.canvas.update()

    def _onPrimitiveMoved(self, primitive_ids: List[str], dx: float, dy: float):
        """提交移动：一手势一次原子提交与撤销（含混合选择、共用路径、定长冲突回滚与锁定约束）。"""
        if abs(dx) <= 1e-12 and abs(dy) <= 1e-12:
            self._onDragCancelled(primitive_ids)
            return

        moving_station_ids, moving_unbound_ids, _bound_sel, unattached_bound_paths = self._classify_move_targets(primitive_ids)
        if not moving_station_ids and not moving_unbound_ids:
            self._onDragCancelled(primitive_ids)
            if unattached_bound_paths:
                self._emit_constraint_error(
                    "BOUND_PATH_MOVE_BLOCKED",
                    f"绑定路径受站点约束，不能单独移动: {', '.join(unattached_bound_paths)}",
                    entity_ids=tuple(unattached_bound_paths),
                )
            return

        other_updates = {}
        for primitive_id in moving_unbound_ids:
            primitive = self.layer_manager.getPrimitive(primitive_id)
            if primitive is None:
                continue
            base = self._drag_preview_snapshots.get(primitive_id) or primitive.data
            moved = translate_primitive_data(base, dx, dy)
            other_updates[primitive_id] = (moved, ['position'])

        if moving_station_ids:
            station_positions = {}
            for sid in moving_station_ids:
                base = self._drag_preview_snapshots.get(sid) or self.document.entities[sid].data
                station_positions[sid] = (float(base.x) + dx, float(base.y) + dy)
            try:
                cs = commit_linked_move(
                    self.document,
                    station_positions,
                    other_updates=other_updates,
                    label=f"移动 {len(station_positions) + len(other_updates)} 个对象",
                    source="user",
                    layer_locked_fn=self._is_layer_locked,
                )
            except ValueError as exc:
                self._onDragCancelled(primitive_ids)
                code = "LINKED_PATH_LOCKED" if "已锁定" in str(exc) else "PERSISTENT_LENGTH_CONFLICT"
                self._emit_constraint_error(code, str(exc), entity_ids=tuple(moving_station_ids))
                return

            self._drag_preview_snapshots.clear()
            for eid in cs.updated:
                ent = self.document.entities.get(eid)
                prim = self.layer_manager.getPrimitive(eid)
                if ent is not None and prim is not None:
                    prim.data = clone_primitive_snapshot(ent.data)
                    self._sync_visual_from_data(prim)
                    self.view_cache.put(eid, prim.visual, ent.geom_revision, ent.style_revision)
        else:
            self._drag_preview_snapshots.clear()
            if not other_updates:
                if unattached_bound_paths:
                    self._emit_constraint_error(
                        "BOUND_PATH_MOVE_BLOCKED",
                        f"绑定路径受站点约束，不能单独移动: {', '.join(unattached_bound_paths)}",
                        entity_ids=tuple(unattached_bound_paths),
                    )
                return
            op = self.document.make_batch_update_operation(other_updates, label=f"移动 {len(other_updates)} 个对象")
            self.document.commit(op, source="user")
            for pid, (moved_data, _) in other_updates.items():
                primitive = self.layer_manager.getPrimitive(pid)
                if primitive is None:
                    continue
                primitive.data = moved_data
                if primitive.visual:
                    try:
                        primitive.visual.update_data(**self._geometry_visual_kwargs(moved_data))
                    except Exception as e:
                        print(f"更新visual失败: {e}")
                ent = self.document.entities.get(pid)
                self.view_cache.put(pid, primitive.visual, ent.geom_revision if ent else 1, ent.style_revision if ent else 1)

        if unattached_bound_paths:
            self._emit_constraint_error(
                "BOUND_PATH_MOVE_BLOCKED",
                f"绑定路径受站点约束，不能单独移动: {', '.join(unattached_bound_paths)}",
                entity_ids=tuple(unattached_bound_paths),
            )

        # 更新高亮与空间索引
        self.selection_manager.invalidateSpatialIndex()
        self.selection_manager.updateHighlights()
        self._updateHandleOverlay()

        # 更新Canvas
        if self.canvas:
            self.canvas.update()

    def _onInteractionStateChanged(self, info: dict) -> None:
        if info.get("handles_enabled") is not None:
            self._updateHandleOverlay()
        if info.get("cancelled") or info.get("box_select_end"):
            self._clearPreview()
            self._updateHandleOverlay()

    def _onHandlePreviewUpdated(self, entity_id: str, preview_data: PrimitiveData) -> None:
        if find_path_relation_for_entity(self.document, entity_id) is not None:
            return
        prim = self.layer_manager.getPrimitive(entity_id)
        if prim is not None and prim.visual:
            try:
                prim.visual.update_data(**self._geometry_visual_kwargs(preview_data))
            except Exception:
                pass
        if self.canvas:
            self.canvas.update()

    def _onHandleCommitted(self, entity_id: str, new_data: PrimitiveData) -> None:
        if find_path_relation_for_entity(self.document, entity_id) is not None:
            self._emit_constraint_error(
                "BOUND_PATH_MOVE_BLOCKED",
                f"绑定路径 {entity_id} 端点受站点约束，禁止直接拖动端点手柄",
                entity_ids=(entity_id,),
            )
            return
        prim = self.layer_manager.getPrimitive(entity_id)
        if prim is None:
            return
        op = self.document.make_update_operation(entity_id, new_data, changed_fields=['geometry'], label="编辑节点")
        self.document.commit(op, source="handle")
        prim.data = clone_primitive_snapshot(new_data)
        self._sync_visual_from_data(prim)
        ent = self.document.entities.get(entity_id)
        self.view_cache.put(entity_id, prim.visual, ent.geom_revision if ent else 1, ent.style_revision if ent else 1)
        self.selection_manager.invalidateSpatialIndex()
        self.selection_manager.updateHighlights()
        self._updateHandleOverlay()
        if self.canvas:
            self.canvas.update()
        self.primitiveUpdated.emit(entity_id)

    def _updateHandleOverlay(self) -> None:
        if not VISPY_AVAILABLE or not self.view:
            return
        handles = self.interaction_manager.getActiveHandles() if hasattr(self, 'interaction_manager') else []
        if not handles:
            self._clearHandleOverlay()
            return
        pts = self._to_gpu_xy([h.world_pos for h in handles])
        if self._handle_overlay_visual is None:
            try:
                from vispy.scene import visuals
                self._handle_overlay_visual = visuals.Markers(
                    pos=pts,
                    face_color=(1.0, 1.0, 1.0, 1.0),
                    edge_color=(0.09, 0.40, 0.89, 1.0),
                    edge_width=1.8,
                    size=8.0,
                    symbol='square',
                    parent=self.view.scene,
                )
                apply_2d_painter_gl_state(self._handle_overlay_visual, order=10_100_000)
            except Exception:
                self._handle_overlay_visual = None
                return
        else:
            self._handle_overlay_visual.set_data(
                pos=pts,
                face_color=(1.0, 1.0, 1.0, 1.0),
                edge_color=(0.09, 0.40, 0.89, 1.0),
                edge_width=1.8,
                size=8.0,
                symbol='square',
            )
            self._handle_overlay_visual.visible = True
        if self.canvas:
            self.canvas.update()

    def _clearHandleOverlay(self) -> None:
        if self._handle_overlay_visual is not None:
            try:
                self._handle_overlay_visual.parent = None
            except Exception:
                pass
            self._handle_overlay_visual = None

    def shutdown(self) -> None:
        """幂等释放全部覆盖层、图层 Visual（含隐藏对象）与画布资源。"""
        if getattr(self, '_is_shutdown', False):
            return
        self._is_shutdown = True
        try:
            if self.canvas is not None and hasattr(self.canvas, 'events') and hasattr(self.canvas.events, 'draw'):
                self.canvas.events.draw.disconnect(self._onCameraTransformChanged)
        except Exception:
            pass
        try:
            if self.view is not None and hasattr(self.view, 'camera'):
                cam_tf = getattr(self.view.camera, 'transform', None)
                if cam_tf is not None and hasattr(cam_tf, 'changed'):
                    cam_tf.changed.disconnect(self._onCameraTransformChanged)
                elif cam_tf is not None and hasattr(cam_tf, 'events') and hasattr(cam_tf.events, 'changed'):
                    cam_tf.events.changed.disconnect(self._onCameraTransformChanged)
                if hasattr(self.view.camera, 'events') and hasattr(self.view.camera.events, 'transform_change'):
                    self.view.camera.events.transform_change.disconnect(self._onCameraTransformChanged)
        except Exception:
            pass
        try:
            if hasattr(self, 'interaction_manager') and self.interaction_manager:
                self.interaction_manager.cancelCurrentOperation()
        except Exception:
            pass
        try:
            self._clearPreview()
            self._clearHandleOverlay()
            if hasattr(self, 'selection_manager') and self.selection_manager:
                self.selection_manager.clearHighlights()
        except Exception:
            pass
        try:
            if hasattr(self, 'layer_manager') and self.layer_manager:
                for prim in self.layer_manager.getAllPrimitives(include_hidden=True):
                    if prim.visual:
                        try:
                            prim.visual.destroy()
                        except Exception:
                            pass
                self.layer_manager.clear()
        except Exception:
            pass
        try:
            if hasattr(self, 'batch_renderer') and self.batch_renderer is not None:
                self.batch_renderer.clear()
        except Exception:
            pass
        try:
            if hasattr(self, 'view_cache') and self.view_cache:
                self.view_cache.clear()
        except Exception:
            pass
        # 断开事件连接，确保 shutdown 后不再触发已销毁对象
        try:
            if self.view:
                self.view.events.mouse_press.disconnect(self._onMousePress)
                self.view.events.mouse_move.disconnect(self._onMouseMove)
                self.view.events.mouse_release.disconnect(self._onMouseRelease)
                self.view.events.mouse_wheel.disconnect(self._onMouseWheel)
        except Exception:
            pass
        try:
            if self.canvas:
                self.canvas.events.mouse_double_click.disconnect(self._onMouseDoubleClick)
                self.canvas.events.mouse_move.disconnect(self._onCanvasMouseMove)
                self.canvas.events.resize.disconnect(self._onResize)
        except Exception:
            pass
        try:
            _LIVE_DRAWING_CANVASES.discard(self)
        except Exception:
            pass
        try:
            if hasattr(self, 'canvas') and self.canvas:
                self.canvas.close()
        except Exception:
            pass
            
    # ==================== 交互模式 ====================
    
    def setInteractionMode(self, mode: Union[InteractionMode, str]) -> None:
        """设置交互模式
        
        Args:
            mode: 交互模式
        """
        # 切换模式前强制清除预览
        self._clearPreview()

        # 0. 统一转换为枚举，增强健壮性
        target_mode = mode
        if isinstance(mode, str):
            try:
                # 尝试通过名字查找枚举 (支持 'DEFAULT', 'default' 等)
                mode_upper = mode.upper()
                if hasattr(InteractionMode, mode_upper):
                    target_mode = InteractionMode[mode_upper]
                else:
                    # 备用映射
                    mode_map = {
                        'default': InteractionMode.DEFAULT,
                        'move': InteractionMode.MOVE,
                        'draw_line': InteractionMode.DRAW_LINE,
                        'draw_rectangle': InteractionMode.DRAW_RECTANGLE,
                        'draw_circle': InteractionMode.DRAW_CIRCLE,
                        'draw_ellipse': InteractionMode.DRAW_ELLIPSE,
                        'draw_bezier': InteractionMode.DRAW_BEZIER,
                        'draw_polygon': InteractionMode.DRAW_POLYGON,
                        'draw_point': InteractionMode.DRAW_POINT,
                        'edit_bezier': InteractionMode.EDIT_BEZIER,
                    }
                    target_mode = mode_map.get(mode.lower(), InteractionMode.DEFAULT)
            except Exception:
                target_mode = InteractionMode.DEFAULT

        # 1. 确保取消当前正在进行的操作（如绘制过程中的状态）
        if self.interaction_manager:
            self.interaction_manager.cancelCurrentOperation()
        
        # 2. 清除预览图元
        self._clearPreview()
        
        # 3. 设置新模式
        if self.interaction_manager:
            self.interaction_manager.setMode(target_mode)
        
        # 4. 根据模式启用/禁用相机交互
        # 当非默认模式时，禁用相机交互，防止移动画布
        if self.view and self.view.camera:
            # 只有在默认模式下才允许相机交互（平移/缩放）
            self.view.camera.interactive = (target_mode == InteractionMode.DEFAULT)
            
        # 5. 强制更新Canvas和Native Widget
        # 解决ESC切换模式后可能导致的画布内容不可见问题
        if self.canvas:
            self.canvas.update()
            
        if self.native_widget:
            # 仅在不可见时显示，避免不必要的窗口重置
            if not self.native_widget.isVisible():
                self.native_widget.show()
            
            self.native_widget.update()
            self.native_widget.setMouseTracking(True) # 确保鼠标追踪开启
            self.native_widget.setFocus() # 确保获取焦点，否则滚轮缩放等可能失效
            
            # 如果切换到绘制模式，自动获取焦点以便接收键盘事件（如ESC）
            # 在默认模式下不强制抢占，以免影响工具栏操作
            if target_mode != InteractionMode.DEFAULT:
                self.native_widget.setFocus()
        
    def getInteractionMode(self) -> InteractionMode:
        """获取当前交互模式
        
        Returns:
            交互模式
        """
        return self.interaction_manager.getMode()
        
    def setDefaultStyle(self, style: StyleData) -> None:
        """设置默认样式
        
        Args:
            style: 样式数据
        """
        self.interaction_manager.setDefaultStyle(style)
        
    def getDefaultStyle(self) -> StyleData:
        """获取默认样式
        
        Returns:
            样式数据
        """
        return self.interaction_manager.getDefaultStyle()
