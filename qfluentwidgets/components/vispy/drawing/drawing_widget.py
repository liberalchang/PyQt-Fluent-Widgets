# coding:utf-8
"""
交互式绘图Widget模块

提供InteractiveDrawingWidget控件，封装InteractiveDrawingCanvas，
提供高层API接口和信号，便于用户使用。
"""
from typing import Union, Tuple, Optional, List
import numpy as np
from PySide6.QtCore import Qt, Signal, QEvent
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QFileDialog
from PySide6.QtGui import QKeyEvent
from qfluentwidgets.common import DrawIcon

try:
    from vispy import app as vispy_app  # noqa: F401
    VISPY_AVAILABLE = True
except ImportError:
    VISPY_AVAILABLE = False

from .drawing_canvas import InteractiveDrawingCanvas
from .interaction_manager import InteractionMode
from .data_models import (
    PrimitiveData, LineData, BezierData, ArcData, CircleData,
    RectangleData, PolygonData, MarkersData, ImageData, StyleData
)
from qfluentwidgets.common import isDarkTheme


class InteractiveDrawingWidget(QWidget):
    """交互式绘图Widget
    
    提供完整的2D交互式绘图功能，支持：
    - 多种图元绘制
    - 图层管理
    - 选择和移动
    - 样式控制
    - 与ToolPanel集成
    """
    
    # 信号
    primitiveAdded = Signal(str)                    # 图元添加 (primitive_id)
    primitiveRemoved = Signal(str)                  # 图元移除 (primitive_id)
    selectionChanged = Signal(list)                 # 选择改变 (selected_ids)
    interactionModeChanged = Signal(InteractionMode)  # 交互模式改变
    primitiveMoved = Signal(list, float, float)     # 图元移动 (ids, dx, dy)
    changeSetCommitted = Signal(object)             # 统一提交变更集 (ChangeSet)
    constraintConflict = Signal(object)             # 约束/业务冲突 (ConstraintResult)
    deleteBlocked = Signal(object)                  # 删除被引用阻止 (List[ValidationIssue])
    
    def __init__(self, parent=None, scale_factor=1.0, origin_offset=(0.0, 0.0), grid_size=100.0, grid_spacing=10.0, show_coord_label: bool = True):
        """初始化交互式绘图Widget
        
        Args:
            parent: 父控件
            scale_factor: 像素与物理尺寸比例
            origin_offset: 原点世界坐标值
            grid_size: 网格大小
            grid_spacing: 网格间距
            show_coord_label: 是否显示画布右下角浮动坐标标签（工作台等已有状态栏的宿主可设为 False）
        """
        super().__init__(parent)
        self._coord_label_enabled: bool = bool(show_coord_label)
        
        if not VISPY_AVAILABLE:
            self._init_fallback_ui()
            return
            
        # 创建布局
        self.vBoxLayout = QVBoxLayout(self)
        self.vBoxLayout.setContentsMargins(0, 0, 0, 0)
        
        # 创建Canvas
        self.canvas = InteractiveDrawingCanvas(
            scale_factor=scale_factor, 
            origin_offset=origin_offset,
            grid_size=grid_size,
            grid_spacing=grid_spacing
        )
        
        if self.canvas.native_widget:
            self.vBoxLayout.addWidget(self.canvas.native_widget)
            # 安装事件过滤器以捕获按键事件（因为点击画布时native_widget会获得焦点）
            self.canvas.native_widget.installEventFilter(self)
            
        # 坐标显示标签
        self.coordLabel = QLabel(self)
        self.coordLabel.setStyleSheet(
            "QLabel { background-color: rgba(0, 0, 0, 150); color: white; "
            "padding: 4px; border-radius: 4px; font-family: Consolas, monospace; }"
        )
        self.coordLabel.hide()
        
        # 连接信号
        self.canvas.selection_manager.selectionChanged.connect(self._onSelectionChanged)
        self.canvas.primitiveAdded.connect(self.primitiveAdded.emit)
        self.canvas.primitiveRemoved.connect(self.primitiveRemoved.emit)
        self.canvas.changeSetCommitted.connect(self.changeSetCommitted.emit)
        self.canvas.constraintConflict.connect(self.constraintConflict.emit)
        self.canvas.deleteBlocked.connect(self.deleteBlocked.emit)
        self.canvas.interaction_manager.primitiveMoved.connect(self._onPrimitiveMoved)
        self.canvas.mouseMoved.connect(self._onMouseMoved)
        
        # 初始化主题
        self.set_theme(isDarkTheme())
        
        # 启用键盘事件
        self.setFocusPolicy(Qt.StrongFocus)
        
    def event(self, event):
        # Reserve Esc ahead of window shortcuts only while the editor can consume it.
        if event.type() == QEvent.ShortcutOverride and event.key() == Qt.Key_Escape:
            im = getattr(getattr(self, "canvas", None), "interaction_manager", None)
            if im is not None and (
                im.isBusy()
                or im.getMode() not in (InteractionMode.DEFAULT, InteractionMode.MOVE)
                or im.selection_manager.getSelectedPrimitives()
            ):
                event.accept()
                return True
        return super().event(event)

    def eventFilter(self, obj, event):
        """事件过滤器：处理 Delete / Enter / Backspace / Ctrl+Z / Ctrl+Y / Esc / FocusOut。"""
        if self.canvas and obj is self.canvas.native_widget:
            im = self.canvas.interaction_manager
            if event.type() == QEvent.FocusOut:
                # 仅回滚活动拖拽手势（保留多点绘制/路径起点草稿以便用户在精确输入条继续输入）
                if im.gesture_state in ("pending", "moving", "node_editing", "box_selecting", "draw_drag", "temp_pan"):
                    im.cancelCurrentOperation()
                return False
            if event.type() == QEvent.KeyRelease:
                if event.key() == Qt.Key_Space and not event.isAutoRepeat():
                    im.setSpacePressed(False)
                    return True
            if event.type() == QEvent.KeyPress:
                key = event.key()
                mods = event.modifiers()
                if key == Qt.Key_Escape:
                    # Blocker B: 拦截 Esc 只消费一层，禁止冒泡导致重复消耗或关闭画布
                    if im.handleEscape():
                        if hasattr(self.canvas, '_clearPreview'):
                            self.canvas._clearPreview()
                        if self.canvas.canvas:
                            self.canvas.canvas.update()
                        event.accept()
                        return True
                    return False
                elif key == Qt.Key_Space and not event.isAutoRepeat():
                    im.setSpacePressed(True)
                    return True
                elif key == Qt.Key_Tab:
                    if im.cycleSnapCandidate() is not None:
                        self.canvas._updatePreview()
                        return True
                elif key == Qt.Key_Delete:
                    if not im.isBusy():
                        selected_ids = self.canvas.selection_manager.getSelectedPrimitives()
                        if selected_ids:
                            self.canvas.removePrimitives(selected_ids)
                            return True
                elif key == Qt.Key_Backspace:
                    if im.handleBackspace():
                        self.canvas._updatePreview()
                        return True
                elif key in (Qt.Key_Return, Qt.Key_Enter):
                    res = im.confirmPathWithConstraint() if im.getMode() == InteractionMode.DRAW_PATH else im.handleEnter()
                    if res.get('handled'):
                        if res.get('created'):
                            self.canvas._clearPreview()
                        return True
                elif key == Qt.Key_Z and (mods & Qt.ControlModifier):
                    # 多点绘制中 Ctrl+Z 优先撤回草稿点；拖动中禁用撤销（Esc 取消）
                    if im.handleBackspace():
                        self.canvas._updatePreview()
                        return True
                    if im.isBusy():
                        return True
                    if self.canvas.undo():
                        return True
                elif key == Qt.Key_Y and (mods & Qt.ControlModifier):
                    if not im.isBusy() and self.canvas.redo():
                        return True
        return super().eventFilter(obj, event)

    def shutdown(self) -> None:
        """幂等释放画布与资源。"""
        if self.canvas and hasattr(self.canvas, 'shutdown'):
            self.canvas.shutdown()

    def _init_fallback_ui(self):
        """Vispy 不可用时的降级 UI"""
        self.vBoxLayout = QVBoxLayout(self)
        label = QLabel("Vispy 未安装，无法使用交互式绘图\n请使用: pip install vispy", self)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("color: #666; font-size: 14px;")
        self.vBoxLayout.addWidget(label)
        self.canvas = None
        
    def set_theme(self, is_dark: bool) -> None:
        """设置主题
        
        Args:
            is_dark: 是否为暗色主题
        """
        if self.canvas:
            self.canvas.set_theme(is_dark)
            
    def setCoordLabelVisible(self, visible: bool) -> None:
        """启用或禁用右下角浮动坐标标签。"""
        self._coord_label_enabled = bool(visible)
        if hasattr(self, 'coordLabel') and not self._coord_label_enabled:
            self.coordLabel.hide()

    def isCoordLabelVisible(self) -> bool:
        """返回右下角浮动坐标标签是否启用。"""
        return bool(getattr(self, '_coord_label_enabled', False))

    def _onMouseMoved(self, screen_pos, world_pos):
        """鼠标移动处理"""
        if not hasattr(self, 'coordLabel') or not getattr(self, '_coord_label_enabled', True):
            return
            
        # 格式化显示: 【(base_x, base_y):(world_x, world_y)】
        try:
            bx, by = int(screen_pos[0]), int(screen_pos[1])
            wx, wy = world_pos[0], world_pos[1]
            text = f"【({bx},{by}):({wx:.2f},{wy:.2f})】"
            self.coordLabel.setText(text)
            self.coordLabel.adjustSize()
            self._updateLabelPosition()
            if self.coordLabel.isHidden():
                self.coordLabel.show()
        except Exception:
            pass
            
    def resizeEvent(self, event):
        """重设大小时更新标签位置"""
        super().resizeEvent(event)
        self._updateLabelPosition()
        
    def _updateLabelPosition(self):
        """更新标签位置到右下角"""
        if hasattr(self, 'coordLabel') and getattr(self, '_coord_label_enabled', True) and self.coordLabel.isVisible():
            m = 10  # 边距
            x = self.width() - self.coordLabel.width() - m
            y = self.height() - self.coordLabel.height() - m
            self.coordLabel.move(x, y)
            
    # ==================== 图元绘制接口 ====================
    
    def addLine(self, points: np.ndarray, style: StyleData = None) -> str:
        """添加直线/折线
        
        Args:
            points: 点坐标数组，形状 (N, 2)
            style: 样式数据，如果为None则使用默认样式
            
        Returns:
            图元ID
        """
        if not self.canvas:
            return ""
            
        data = LineData(
            points=points,
            style=style if style else self.canvas.getDefaultStyle()
        )
        return self.canvas.addPrimitive(data)
        
    def addBezierCurve(self, control_points: np.ndarray, degree: int = 2, 
                       style: StyleData = None) -> str:
        """添加贝塞尔曲线
        
        Args:
            control_points: 控制点，形状 (3, 2) 或 (4, 2)
            degree: 阶数，2=二阶，3=三阶
            style: 样式数据
            
        Returns:
            图元ID
        """
        if not self.canvas:
            return ""
            
        data = BezierData(
            control_points=control_points,
            degree=degree,
            style=style if style else self.canvas.getDefaultStyle()
        )
        return self.canvas.addPrimitive(data)
        
    def addArc(self, center: Tuple[float, float], radius: float,
               start_angle: float, end_angle: float, style: StyleData = None) -> str:
        """添加圆弧
        
        Args:
            center: 中心点 (x, y)
            radius: 半径
            start_angle: 起始角度（度数）
            end_angle: 结束角度（度数）
            style: 样式数据
            
        Returns:
            图元ID
        """
        if not self.canvas:
            return ""
            
        data = ArcData(
            center=center,
            radius=radius,
            start_angle=start_angle,
            end_angle=end_angle,
            style=style if style else self.canvas.getDefaultStyle()
        )
        return self.canvas.addPrimitive(data)
        
    def addCircle(self, center: Tuple[float, float], radius: Union[float, Tuple[float, float]],
                  style: StyleData = None) -> str:
        """添加圆形/椭圆
        
        Args:
            center: 中心点 (x, y)
            radius: 半径（圆）或 (rx, ry)（椭圆）
            style: 样式数据
            
        Returns:
            图元ID
        """
        if not self.canvas:
            return ""
            
        data = CircleData(
            center=center,
            radius=radius if isinstance(radius, tuple) else (radius, radius),
            style=style if style else self.canvas.getDefaultStyle()
        )
        return self.canvas.addPrimitive(data)
        
    def addRectangle(self, pos: Tuple[float, float], size: Tuple[float, float],
                     style: StyleData = None) -> str:
        """添加矩形
        
        Args:
            pos: 左上角位置 (x, y)
            size: 尺寸 (width, height)
            style: 样式数据
            
        Returns:
            图元ID
        """
        if not self.canvas:
            return ""
            
        data = RectangleData(
            pos=pos,
            size=size,
            style=style if style else self.canvas.getDefaultStyle()
        )
        return self.canvas.addPrimitive(data)
        
    def addPolygon(self, vertices: np.ndarray, style: StyleData = None) -> str:
        """添加多边形
        
        Args:
            vertices: 顶点坐标数组，形状 (N, 2)
            style: 样式数据
            
        Returns:
            图元ID
        """
        if not self.canvas:
            return ""
            
        data = PolygonData(
            vertices=vertices,
            style=style if style else self.canvas.getDefaultStyle()
        )
        return self.canvas.addPrimitive(data)
        
    def addMarkers(self, positions: np.ndarray, sizes: np.ndarray = None, 
                   symbol: str = 'o', style: StyleData = None) -> str:
        """添加标记点
        
        Args:
            positions: 点位置数组，形状 (N, 2)
            sizes: 点大小数组，形状 (N,)
            symbol: 符号类型
            style: 样式数据
            
        Returns:
            图元ID
        """
        if not self.canvas:
            return ""
            
        if sizes is None:
            sizes = np.array([5.0] * len(positions))
            
        data = MarkersData(
            positions=positions,
            sizes=sizes,
            symbol=symbol,
            style=style if style else self.canvas.getDefaultStyle()
        )
        return self.canvas.addPrimitive(data)
        
    def addImage(self, data: np.ndarray, pos: Tuple[float, float] = (0, 0),
                 interpolation: str = 'nearest', image_path: str = None,
                 style: StyleData = None) -> str:
        """添加图像
        
        Args:
            data: 图像数据，形状 (H, W) 或 (H, W, 3/4)
            pos: 左下角位置 (x, y)
            interpolation: 插值方式
            image_path: 图像文件路径（可选，用于记录来源）
            style: 样式数据
            
        Returns:
            图元ID
        """
        if not self.canvas:
            return ""
            
        image_data = ImageData(
            data=data,
            pos=pos,
            interpolation=interpolation,
            image_path=image_path,
            style=style if style else self.canvas.getDefaultStyle()
        )
        return self.canvas.addPrimitive(image_data)
        
    def addImageFromFile(self, file_path: str = None, pos: Tuple[float, float] = None) -> str:
        """从文件添加图像
        
        Args:
            file_path: 图像文件路径，如果为None则打开文件对话框
            pos: 位置，如果为None则放置在中心
            
        Returns:
            图元ID
        """
        if not self.canvas:
            return ""
            
        # 如果没有提供路径，打开文件对话框
        if file_path is None:
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "选择图像文件",
                "",
                "图像文件 (*.png *.jpg *.jpeg *.bmp *.gif);;所有文件 (*.*)"
            )
            if not file_path:
                return ""
                
        # 加载图像
        try:
            from PIL import Image
            img = Image.open(file_path)
            img_array = np.array(img)
            
            # 计算位置（如果未指定则放置在中心）
            if pos is None:
                bounds = self.canvas.coordinate_system.getViewBounds()
                if bounds:
                    center_x = (bounds[0] + bounds[2]) / 2
                    center_y = (bounds[1] + bounds[3]) / 2
                    h, w = img_array.shape[:2]
                    pos = (center_x - w/2, center_y - h/2)
                else:
                    pos = (0, 0)
                    
            return self.addImage(img_array, pos=pos, image_path=file_path)
            
        except Exception as e:
            print(f"加载图像失败: {e}")
            return ""
            
    # ==================== 图元管理接口 ====================
    
    def removePrimitive(self, primitive_id: str) -> bool:
        """移除图元（由 canvas 统一触发 primitiveRemoved）"""
        if not self.canvas:
            return False
        return self.canvas.removePrimitive(primitive_id)

    def removePrimitives(self, primitive_ids: List[str], cascade: bool = False) -> int:
        """批量移除图元（一次删除一步历史；站点被引用时默认阻止，cascade=True 级联删除）。"""
        if not self.canvas:
            return 0
        return self.canvas.removePrimitives(primitive_ids, cascade=cascade)

    def addStation(self, x: float, y: float, name: str = "", station_id: str = None, layer_id: str = "stations", yaw_deg: float = 0.0) -> str:
        return self.canvas.addStation(x, y, name=name, station_id=station_id, layer_id=layer_id, yaw_deg=yaw_deg) if self.canvas else ""

    def addPath(self, start_station_id: str, end_station_id: str, path_id: str = None, layer_id: str = "paths", direction: str = "forward", persistent_fixed_length_m: float = None) -> str:
        return self.canvas.addPath(start_station_id, end_station_id, path_id=path_id, layer_id=layer_id, direction=direction, persistent_fixed_length_m=persistent_fixed_length_m) if self.canvas else ""

    def getPathDirection(self, path_id: str) -> Optional[str]:
        return self.canvas.getPathDirection(path_id) if self.canvas else None

    def setPathDirection(self, path_id: str, direction: str) -> bool:
        return self.canvas.setPathDirection(path_id, direction) if self.canvas else False

    def createRectangleWithSize(self, pos: tuple, width_text: str, height_text: str, default_unit: str = "mm", layer_id: str = None) -> str:
        return self.canvas.createRectangleWithSize(pos, width_text, height_text, default_unit=default_unit, layer_id=layer_id) if self.canvas else ""

    def setEngineeringEnabled(self, enabled: bool) -> None:
        if self.canvas:
            self.canvas.setEngineeringEnabled(enabled)

    def setMapEnabled(self, enabled: bool) -> None:
        if self.canvas:
            self.canvas.setMapEnabled(enabled)

    def setSnapEnabled(self, enabled: bool) -> None:
        if self.canvas:
            self.canvas.interaction_manager.setSnapEnabled(enabled)

    def setOrthoEnabled(self, enabled: bool) -> None:
        if self.canvas:
            self.canvas.interaction_manager.setOrthoEnabled(enabled)

    def setLegacyIncrementalMove(self, enabled: bool) -> None:
        if self.canvas:
            self.canvas.interaction_manager.setLegacyIncrementalMove(enabled)

    def setBasemapCalibration(self, calibration) -> None:
        if self.canvas:
            self.canvas.setBasemapCalibration(calibration)

    def planBasemapReplacement(self, new_cal, check_pixels=((0, 0), (10, 10))) -> dict:
        if not self.canvas:
            raise ValueError("画布不可用")
        return self.canvas.planBasemapReplacement(new_cal, check_pixels=check_pixels)

    def setPathConstraints(self, fixed_length_mm: Optional[float] = None, fixed_angle_deg: Optional[float] = None) -> None:
        if self.canvas:
            self.canvas.interaction_manager.setPathConstraints(fixed_length_mm, fixed_angle_deg)

    def exportMapSnapshot(self) -> dict:
        """通过 MapDocumentAdapter 导出（校验底图配准元数据完整性）。"""
        if not self.canvas:
            return {}
        return self.canvas._map_adapter.export_payload(self.canvas.document)

    def getPrimitiveSnapshot(self, primitive_id: str) -> Optional[PrimitiveData]:
        """获取图元数据的只读/隔离快照"""
        if not self.canvas:
            return None
        return self.canvas.getPrimitiveSnapshot(primitive_id)

    def generateHandlePoints(self, primitive_id: str, layer_id: str = None) -> List[str]:
        """显式生成独立端点图元（不自动绑定/删除）"""
        if not self.canvas:
            return []
        return self.canvas.generateHandlePoints(primitive_id, layer_id=layer_id)

    def undo(self) -> bool:
        """撤销上一步文档操作"""
        return self.canvas.undo() if self.canvas else False

    def redo(self) -> bool:
        """重做下一步文档操作"""
        return self.canvas.redo() if self.canvas else False

    def canUndo(self) -> bool:
        return self.canvas.canUndo() if self.canvas else False

    def canRedo(self) -> bool:
        return self.canvas.canRedo() if self.canvas else False

    def updateSelectedStyle(self, **style_fields) -> int:
        """按字段更新当前选中对象的样式（仅写入显式指定的字段，一步历史）。"""
        if not self.canvas:
            return 0
        ids = self.getSelectedPrimitives()
        if not ids:
            return 0
        allowed = set(StyleData.__dataclass_fields__.keys())
        unknown = [k for k in style_fields.keys() if k not in allowed]
        if unknown:
            raise ValueError(f"不支持的样式字段: {unknown}")
        updates = {}
        for pid in ids:
            prim = self.canvas.getPrimitive(pid)
            if prim is None:
                continue
            lyr = self.canvas.layer_manager.getLayer(prim.layer_id)
            if prim.data.locked or (lyr is not None and lyr.locked):
                continue
            from .document import clone_primitive_snapshot
            snap = clone_primitive_snapshot(prim.data)
            for k, v in style_fields.items():
                setattr(snap.style, k, tuple(v) if isinstance(v, list) else v)
            updates[pid] = (snap, ['style'])
        if not updates:
            return 0
        op = self.canvas.document.make_batch_update_operation(updates, label=f"修改 {len(updates)} 个对象样式")
        self.canvas.document.commit(op, source="style_panel")
        self.canvas._batch_sync_visuals_from_data({pid: ndata for pid, (ndata, _) in updates.items()}, style_only=True)
        if self.canvas.canvas:
            self.canvas.canvas.update()
        return len(updates)
        
    def updatePrimitive(self, primitive_id: str, **kwargs) -> bool:
        """更新图元
        
        Args:
            primitive_id: 图元ID
            **kwargs: 更新参数
            
        Returns:
            是否成功更新
        """
        if not self.canvas:
            return False
            
        return self.canvas.updatePrimitive(primitive_id, **kwargs)
        
    def getPrimitiveData(self, primitive_id: str) -> Optional[PrimitiveData]:
        """获取图元数据
        
        Args:
            primitive_id: 图元ID
            
        Returns:
            图元数据，如果不存在返回None
        """
        if not self.canvas:
            return None
            
        primitive = self.canvas.getPrimitive(primitive_id)
        return primitive.data if primitive else None
        
    def clearAll(self) -> None:
        """清空所有图元"""
        if self.canvas:
            self.canvas.clearAll()
            
    # ==================== 交互模式 ====================
    
    def setInteractionMode(self, mode: InteractionMode) -> None:
        """设置交互模式
        
        Args:
            mode: 交互模式
        """
        if self.canvas:
            self.canvas.setInteractionMode(mode)
            # 切换模式时强制清除预览，防止跨工具的视觉残留
            if hasattr(self.canvas, '_clearPreview'):
                self.canvas._clearPreview()
            self.interactionModeChanged.emit(mode)
            
    def getInteractionMode(self) -> InteractionMode:
        """获取当前交互模式
        
        Returns:
            交互模式
        """
        if self.canvas:
            return self.canvas.getInteractionMode()
        return InteractionMode.DEFAULT

    def setCreateHandles(self, enabled: bool) -> None:
        """设置是否创建控制端点
        
        Args:
            enabled: 是否创建
        """
        if self.canvas and hasattr(self.canvas, 'interaction_manager'):
            self.canvas.interaction_manager.setCreateHandles(enabled)
            
    def getCreateHandles(self) -> bool:
        """获取是否创建控制端点
        
        Returns:
            是否创建
        """
        if self.canvas and hasattr(self.canvas, 'interaction_manager'):
            return self.canvas.interaction_manager.getCreateHandles()
        return False
        
    # ==================== 选择管理 ====================
    
    def getSelectedPrimitives(self) -> List[str]:
        """获取当前选中的图元ID列表
        
        Returns:
            图元ID列表
        """
        if not self.canvas:
            return []
            
        return self.canvas.selection_manager.getSelectedPrimitives()
        
    def selectPrimitive(self, primitive_id: str, append: bool = False) -> bool:
        """选中图元
        
        Args:
            primitive_id: 图元ID
            append: 是否追加到当前选择
            
        Returns:
            是否成功选中
        """
        if not self.canvas:
            return False
            
        return self.canvas.selection_manager.selectPrimitive(primitive_id, append)
        
    def clearSelection(self) -> None:
        """清除所有选择"""
        if self.canvas:
            self.canvas.selection_manager.clearSelection()
            
    # ==================== 样式设置 ====================
    
    def setDefaultStyle(self, style: StyleData) -> None:
        """设置默认样式
        
        Args:
            style: 样式数据
        """
        if self.canvas:
            self.canvas.setDefaultStyle(style)
            
    def getDefaultStyle(self) -> StyleData:
        """获取默认样式
        
        Returns:
            样式数据
        """
        if self.canvas:
            return self.canvas.getDefaultStyle()
        return StyleData()
        
    def applyCommonStyleChanges(self, changes: dict) -> int:
        """按公共字段更新当前选中对象（如异类多选改 strokeColor 自动映射 lineColor / borderColor）。"""
        if not self.canvas or not changes:
            return 0
        ids = self.getSelectedPrimitives()
        if not ids:
            return 0
        allowed = {"strokeColor", "strokeWidth", "fillColor", "filled", "showBorder", "pointSize"}
        unknown = [k for k in changes.keys() if k not in allowed]
        if unknown:
            raise ValueError(f"不支持的公共样式字段: {unknown}")
        from .document import clone_primitive_snapshot
        updates = {}
        line_types = {"line", "bezier", "arc"}
        shape_types = {"rectangle", "circle", "polygon"}
        for pid in ids:
            prim = self.canvas.getPrimitive(pid)
            if prim is None:
                continue
            lyr = self.canvas.layer_manager.getLayer(prim.layer_id)
            if prim.data.locked or (lyr is not None and lyr.locked):
                continue
            snap = clone_primitive_snapshot(prim.data)
            t = snap.type_name
            modified = False
            if "strokeColor" in changes:
                c = tuple(changes["strokeColor"])
                if t in line_types:
                    snap.style.lineColor = c
                else:
                    snap.style.borderColor = c
                modified = True
            if "strokeWidth" in changes:
                w = float(changes["strokeWidth"])
                if t in line_types:
                    snap.style.lineWidth = w
                else:
                    snap.style.borderWidth = w
                modified = True
            if "fillColor" in changes and t not in line_types:
                snap.style.fillColor = tuple(changes["fillColor"])
                modified = True
            if "filled" in changes and t in shape_types:
                snap.style.filled = bool(changes["filled"])
                modified = True
            if "showBorder" in changes and t not in line_types:
                snap.style.showBorder = bool(changes["showBorder"])
                modified = True
            if "pointSize" in changes and t in ("point", "markers"):
                snap.style.pointSize = float(changes["pointSize"])
                modified = True
            if modified:
                updates[pid] = (snap, ["style"])
        if not updates:
            return 0
        op = self.canvas.document.make_batch_update_operation(updates, label=f"修改 {len(updates)} 个对象样式")
        self.canvas.document.commit(op, source="style_panel")
        self.canvas._batch_sync_visuals_from_data({pid: ndata for pid, (ndata, _) in updates.items()}, style_only=True)
        if self.canvas.canvas:
            self.canvas.canvas.update()
        return len(updates)

    # ==================== 图层管理 ====================
    
    def addLayer(self, name: str = "", zorder: int = None):
        """添加新图层"""
        if not self.canvas:
            return None
        lyr = self.canvas.layer_manager.addLayer(name, zorder)
        self.canvas.document.ensure_layer(lyr.id, name=lyr.name, zorder=lyr.zorder, visible=lyr.visible, locked=lyr.locked)
        return lyr

    def setLayerVisible(self, layer_id: str, visible: bool) -> bool:
        """设置图层可见性并同步文档、选择集与空间索引。"""
        if not self.canvas:
            return False
        lyr = self.canvas.layer_manager.getLayer(layer_id)
        if lyr is None:
            return False
        lyr.setVisible(bool(visible))
        if self.canvas.batch_renderer is not None:
            self.canvas.batch_renderer.set_layer_meta(layer_id, lyr.zorder, bool(visible))
        if layer_id in self.canvas.document.layers:
            self.canvas.document.layers[layer_id].visible = bool(visible)
        self.canvas.selection_manager.trimSelection()
        self.canvas.selection_manager.invalidateSpatialIndex()
        self.canvas._updateHandleOverlay()
        if self.canvas.canvas:
            self.canvas.canvas.update()
        return True

    def setLayerLocked(self, layer_id: str, locked: bool) -> bool:
        """设置图层锁定状态并同步文档、选择集与编辑手柄。"""
        if not self.canvas:
            return False
        lyr = self.canvas.layer_manager.getLayer(layer_id)
        if lyr is None:
            return False
        lyr.locked = bool(locked)
        if layer_id in self.canvas.document.layers:
            self.canvas.document.layers[layer_id].locked = bool(locked)
        self.canvas.selection_manager.trimSelection()
        self.canvas._updateHandleOverlay()
        if self.canvas.canvas:
            self.canvas.canvas.update()
        return True
        
    def removeLayer(self, layer_id: str):
        """移除图层（销毁前校验末层与跨层引用，随后同步清理 Visual、文档、缓存与选择）。"""
        if not self.canvas:
            return None
        target = self.canvas.layer_manager.getLayer(layer_id)
        if target is None:
            return None
        # 破坏前校验：禁止删除最后一个图层
        if len(self.canvas.layer_manager.layers) <= 1:
            raise ValueError("不能删除最后一个图层")
        removed_ids = [p.id for p in target.getAllPrimitives()]
        removed_set = set(removed_ids)
        if removed_ids:
            issues = self.canvas.extensions.validate_delete(self.canvas.document, removed_ids)
            if not issues:
                # 即使扩展关闭，也不允许移除站点层破坏跨层路径引用
                from .extensions import ValidationIssue
                dangling = []
                for eid in removed_ids:
                    refs = [
                        rel.metadata.get("pathId", rel.id)
                        for rel in self.canvas.document.relations.values()
                        if rel.kind == "path_endpoints"
                        and (rel.source_id == eid or rel.target_id == eid)
                        and rel.metadata.get("pathId") not in removed_set
                    ]
                    if refs:
                        dangling.append(
                            ValidationIssue(
                                "error",
                                "STATION_REFERENCED",
                                f"站点 {eid} 被跨层路径引用: {', '.join(refs)}",
                                entity_ids=(eid, *refs),
                                options=("取消删除", "先删除关联路径"),
                            )
                        )
                issues = dangling
            if issues:
                self.deleteBlocked.emit(issues)
                return None

        for prim in target.getAllPrimitives():
            if prim.visual:
                try:
                    prim.visual.destroy()
                except Exception:
                    pass
            self.canvas.view_cache.remove(prim.id)
        if self.canvas.batch_renderer is not None:
            self.canvas.batch_renderer.remove_layer(layer_id)
        removed_layer = self.canvas.layer_manager.removeLayer(layer_id)
        if removed_layer is None:
            return None
        for pid in removed_ids:
            self.canvas.document._pop_entity(pid)
        for rid in [
            k for k, rel in self.canvas.document.relations.items()
            if rel.source_id in removed_set
            or rel.target_id in removed_set
            or rel.metadata.get("pathId") in removed_set
        ]:
            del self.canvas.document.relations[rid]
        self.canvas.document.layers.pop(layer_id, None)
        if layer_id in self.canvas.document._layer_order:
            self.canvas.document._layer_order.remove(layer_id)
        self.canvas.document._layer_entity_order.pop(layer_id, None)
        self.canvas.selection_manager.trimSelection()
        self.canvas.selection_manager.invalidateSpatialIndex()
        self.canvas._updateHandleOverlay()
        for pid in removed_ids:
            self.primitiveRemoved.emit(pid)
        if self.canvas.canvas:
            self.canvas.canvas.update()
        return removed_layer
        
    def getAllLayers(self):
        """获取所有图层"""
        if not self.canvas:
            return []
        return self.canvas.layer_manager.getAllLayers()
        
    # ==================== 数据导出与版本化快照 ====================
    
    def exportLayerData(self) -> dict:
        """保留旧运行时导出字典格式。"""
        if not self.canvas:
            return {'layers': []}
        return self.canvas.layer_manager.exportData()

    def saveDocumentSnapshot(self) -> dict:
        """导出版本化 JSON 安全文档快照。"""
        if not self.canvas:
            return {}
        return self.canvas.document.to_snapshot()

    def loadDocumentSnapshot(self, snapshot: dict) -> bool:
        """原子加载版本化文档快照：先校验临时文档，再原地替换原文档实例以保持全部引用一致。"""
        if not self.canvas:
            return False
        from .document import ChangeSet, DrawingDocument, clone_primitive_snapshot
        from .layer_manager import Layer, Primitive
        from .map_extension import BasemapCalibration

        temp_doc = DrawingDocument.from_snapshot(snapshot)
        # 校验通过后才取消活动手势并清空重建活动视口
        if hasattr(self.canvas, 'interaction_manager') and self.canvas.interaction_manager is not None:
            self.canvas.interaction_manager.cancelCurrentOperation()
        self.canvas._drag_preview_snapshots.clear()
        self.clearAll()

        # 原地替换原 DrawingDocument 实例内容，确保 workbench / canvas / interaction_manager 引用一致且信号连接不断开
        doc = self.canvas.document
        doc.replace_from(temp_doc)

        # 同步底图配准元数据
        cal_raw = doc.metadata.get("basemapCalibration")
        self.canvas._basemap_calibration = BasemapCalibration.from_dict(cal_raw) if cal_raw is not None else None

        self.canvas.layer_manager.layers.clear()
        self.canvas.layer_manager._order.clear()
        self.canvas.layer_manager._primitive_index.clear()
        with self.canvas.batch_build():
            for dlyr in doc.ordered_layers():
                lyr = Layer(layer_id=dlyr.id, name=dlyr.name, zorder=dlyr.zorder)
                lyr.visible = dlyr.visible
                lyr.locked = dlyr.locked
                self.canvas.layer_manager.layers[lyr.id] = lyr
                self.canvas.layer_manager._order.append(lyr.id)
                if self.canvas.batch_renderer is not None:
                    self.canvas.batch_renderer.set_layer_meta(dlyr.id, dlyr.zorder, dlyr.visible)
            self.canvas.layer_manager._sortLayers()
            for ent in doc.ordered_entities(include_hidden=True):
                data_copy = clone_primitive_snapshot(ent.data)
                vis = self.canvas._createVisual(data_copy, layer_id=ent.layer_id)
                prim = Primitive(id=ent.id, data=data_copy, visual=vis, type_name=data_copy.type_name, layer_id=ent.layer_id)
                self.canvas.layer_manager.addPrimitive(prim, ent.layer_id)
                lyr = self.canvas.layer_manager.getLayer(ent.layer_id)
                if vis is not None and lyr is not None:
                    vis.set_visible(lyr.visible and data_copy.visible)
                self.canvas.view_cache.put(ent.id, vis, ent.geom_revision, ent.style_revision)
            for dlyr in doc.ordered_layers():
                ord_ids = list(doc._layer_entity_order.get(dlyr.id, []))
                lyr = self.canvas.layer_manager.getLayer(dlyr.id)
                if lyr is not None:
                    lyr._entity_order = ord_ids
                if self.canvas.batch_renderer is not None:
                    self.canvas.batch_renderer.set_layer_order(dlyr.id, ord_ids)

        self.canvas.selection_manager.invalidateSpatialIndex()
        self.canvas.selection_manager.clearSelection()
        self.canvas._updateHandleOverlay()
        doc.changeCommitted.emit(
            ChangeSet(
                revision=doc.revision,
                source="snapshot",
                label="加载快照",
                added=list(doc.entities.keys()),
                affected_layers=list(doc._layer_order),
            )
        )
        if self.canvas.canvas:
            self.canvas.canvas.update()
        return True
        
    # ==================== 视图控制 ====================
    
    def autoRange(self) -> None:
        """自动调整视图范围"""
        if self.canvas:
            self.canvas.auto_range()
            
    # ==================== 信号处理 ====================
    
    def _onSelectionChanged(self, selected_ids: List[str]):
        """处理选择改变信号"""
        self.selectionChanged.emit(selected_ids)
        
    def _onPrimitiveCreated(self, data: PrimitiveData):
        """处理图元创建信号"""
        # 信号已经在addPrimitive中发送
        pass
        
    def _onPrimitiveMoved(self, primitive_ids: List[str], dx: float, dy: float):
        """处理图元移动信号"""
        self.primitiveMoved.emit(primitive_ids, dx, dy)
        
    # ==================== 与ToolPanel集成的便捷方法 ====================
    
    def createDrawingToolsData(self) -> List[dict]:
        """创建绘图工具数据，用于ToolPanel
        
        Returns:
            工具数据列表
        """
        tools = [
            {
                'icon': DrawIcon.CURSOR,
                'name': '默认',
                'tooltip': '默认模式（Vispy原生交互）',
                'userData': {'mode': InteractionMode.DEFAULT}
            },
            {
                'icon': DrawIcon.MOVE,
                'name': '移动',
                'tooltip': '移动模式（选择和移动图元）',
                'userData': {'mode': InteractionMode.MOVE}
            },
            {
                'icon': DrawIcon.LINE,
                'name': '多段线',
                'tooltip': '绘制多段线',
                'userData': {'mode': InteractionMode.DRAW_LINE}
            },
            {
                'icon': DrawIcon.RECTANGLE,
                'name': '矩形',
                'tooltip': '绘制矩形',
                'userData': {'mode': InteractionMode.DRAW_RECTANGLE}
            },
            {
                'icon': DrawIcon.CIRCLE,
                'name': '圆形',
                'tooltip': '绘制圆形',
                'userData': {'mode': InteractionMode.DRAW_CIRCLE}
            },
            {
                'icon': DrawIcon.CURVE,
                'name': '贝塞尔曲线',
                'tooltip': '绘制贝塞尔曲线',
                'userData': {'mode': InteractionMode.DRAW_BEZIER}
            },
            {
                'icon': DrawIcon.POLYGON,
                'name': '多边形',
                'tooltip': '绘制多边形',
                'userData': {'mode': InteractionMode.DRAW_POLYGON}
            },
            {
                'icon': DrawIcon.POINT,
                'name': '点',
                'tooltip': '绘制点',
                'userData': {'mode': InteractionMode.DRAW_POINT}
            },
            {
                'icon': DrawIcon.CURSOR,
                'name': '编辑贝塞尔',
                'tooltip': '编辑贝塞尔曲线控制点',
                'userData': {'mode': InteractionMode.EDIT_BEZIER}
            },
        ]
        
        return tools
        
    def onToolPanelChanged(self, tool_button):
        """处理ToolPanel工具改变事件
        
        Args:
            tool_button: ToolPanelButton对象
        """
        # 获取工具的用户数据
        tool_data = tool_button.toolData()
        user_data = tool_data.get('userData', {})
        
        # 获取交互模式
        mode = user_data.get('mode')
        if mode:
            self.setInteractionMode(mode)

    def keyPressEvent(self, event: QKeyEvent):
        """键盘事件处理
        
        Args:
            event: 键盘事件
        """
        key = event.key()
        
        # ESC键：严格分层取消
        if key == Qt.Key_Escape:
            if self.canvas and hasattr(self.canvas, 'interaction_manager'):
                if self.canvas.interaction_manager.handleEscape():
                    if hasattr(self.canvas, '_clearPreview'):
                        self.canvas._clearPreview()
                    if self.canvas.canvas:
                        self.canvas.canvas.update()
                    event.accept()
                    return
        
        # 调用父类方法
        super().keyPressEvent(event)
