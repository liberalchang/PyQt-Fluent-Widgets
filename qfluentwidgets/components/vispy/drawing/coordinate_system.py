# coding:utf-8
"""
坐标系统模块

实现屏幕坐标与世界坐标的双向转换，集成 vispy 相机的变换矩阵。
"""
import numpy as np
from typing import Tuple, Optional


class CoordinateSystem:
    """坐标系统类
    
    管理屏幕坐标（像素坐标）与世界坐标（逻辑坐标）之间的转换。
    
    - 屏幕坐标：以像素为单位，原点在左上角，Y轴向下
    - 世界坐标：逻辑坐标，支持缩放和平移，原点和方向由相机控制
    """
    
    def __init__(self, view=None, canvas=None, scale_factor=1.0, origin_offset=(0.0, 0.0)):
        """初始化坐标系统
        
        Args:
            view: vispy ViewBox 对象
            canvas: vispy Canvas 对象
            scale_factor: 像素与物理尺寸比例 (1像素 = N物理单位)
            origin_offset: 原点世界坐标值 (Screen(0,0)对应的世界坐标)
        """
        self.view = view
        self.canvas = canvas
        self.scale_factor = scale_factor
        self.origin_offset = origin_offset
        self._render_origin: Tuple[float, float] = (0.0, 0.0)
        self._initialized = False

    def set_render_origin(self, ox: float, oy: float) -> None:
        """Set float64 local rendering origin subtracted before GPU float32 upload."""
        self._render_origin = (float(ox), float(oy))

    def get_render_origin(self) -> Tuple[float, float]:
        return self._render_origin

    def to_gpu_xy(self, points) -> np.ndarray:
        """Convert float64 world XY points to local float32 GPU coordinates."""
        arr = np.asarray(points, dtype=np.float64)
        ox, oy = self._render_origin
        if ox != 0.0 or oy != 0.0:
            arr = arr - np.array([ox, oy], dtype=np.float64)
        return arr.astype(np.float32)

    def get_world_per_pixel(self) -> Tuple[float, float]:
        """Return (world_units_per_px_x, world_units_per_px_y) for current view."""
        try:
            if self.view is None or self.canvas is None:
                return (float(self.scale_factor), float(self.scale_factor))
            cs = self.canvas.size
            if cs is None or len(cs) != 2 or cs[0] <= 0 or cs[1] <= 0:
                return (float(self.scale_factor), float(self.scale_factor))
            cw, ch = float(cs[0]), float(cs[1])
            cam = getattr(self.view, "camera", None)
            if cam is not None and hasattr(cam, "rect"):
                r = cam.rect
                rw, rh = abs(float(r.width)), abs(float(r.height))
                if rw > 1e-12 and rh > 1e-12 and np.isfinite(rw) and np.isfinite(rh):
                    return (rw / cw, rh / ch)
        except Exception:
            pass
        sf = float(self.scale_factor) if self.scale_factor > 1e-12 else 0.02
        return (sf, sf)
        
    def initialize_view(self):
        """根据配置初始化相机视图"""
        if self._initialized:
            return
            
        if self.view is None or self.canvas is None:
            return
            
        try:
            # 获取 Canvas 尺寸
            canvas_size = self.canvas.size
            if canvas_size is None or len(canvas_size) != 2:
                return
                
            w, h = canvas_size
            if w <= 0 or h <= 0:
                return
                
            # 设置相机范围
            # Screen(0,0) -> Top-Left -> World(Ox, Oy)
            # Screen(w,h) -> Bottom-Right -> World(Ox + w*scale, Oy - h*scale)
            # Camera Rect (x, y, w, h) 通常定义 Bottom-Left, Width, Height
            
            ox, oy = self.origin_offset
            scale = self.scale_factor
            
            # Rect Bottom-Left
            rect_x = ox
            rect_y = oy - h * scale
            rect_w = w * scale
            rect_h = h * scale
            
            if hasattr(self.view, 'camera'):
                self.view.camera.rect = (rect_x, rect_y, rect_w, rect_h)
                self._initialized = True
                
        except Exception as e:
            print(f"初始化视图失败: {e}")

    def setView(self, view):
        """设置 ViewBox
        
        Args:
            view: vispy ViewBox 对象
        """
        self.view = view
        
    def setCanvas(self, canvas):
        """设置 Canvas
        
        Args:
            canvas: vispy Canvas 对象
        """
        self.canvas = canvas
        
    def screenToWorld(self, x: float, y: float) -> Tuple[float, float]:
        """将屏幕坐标转换为世界坐标
        
        Args:
            x: 屏幕 X 坐标（像素）
            y: 屏幕 Y 坐标（像素）
            
        Returns:
            世界坐标 (world_x, world_y)
        """
        if self.view is None or self.canvas is None:
            # 降级处理：直接返回屏幕坐标
            return (x, y)
            
        try:
            # 获取 Canvas 尺寸
            canvas_size = self.canvas.size
            if canvas_size is None or len(canvas_size) != 2:
                return (x, y)
                
            canvas_width, canvas_height = canvas_size
            
            # 检查画布尺寸是否有效
            if canvas_width <= 0 or canvas_height <= 0:
                print(f"无效的画布尺寸: {canvas_width}x{canvas_height}")
                return (x, y)
            
            # 归一化设备坐标 (NDC)：范围 [-1, 1]
            # vispy 坐标系统：左下角为原点，Y轴向上
            ndc_x = (2.0 * x / canvas_width) - 1.0  # noqa: F841
            ndc_y = 1.0 - (2.0 * y / canvas_height)  # 翻转 Y 轴  # noqa: F841
            
            # 使用简化的坐标转换，但考虑相机的基本变换
            # 世界坐标系：原点在画布中心，X轴向右，Y轴向上
            # 基础转换：屏幕坐标到以画布中心为原点的坐标系
            base_x = x - canvas_width / 2
            base_y = canvas_height / 2 - y  # 翻转 Y 轴
            
            # 尝试获取相机的基本变换参数
            if hasattr(self.view, 'camera'):
                camera = self.view.camera
                
                # 对于PanZoomCamera，尝试获取实际的视口信息
                if hasattr(camera, 'rect'):
                    rect = camera.rect
                    # 使用rect来调整坐标
                    # rect通常表示当前可见的矩形区域
                    if hasattr(rect, 'left') and hasattr(rect, 'width'):
                        # 简单的线性映射（加回 float64 局部渲染原点）
                        ox, oy = self._render_origin
                        world_x = rect.left + (x / canvas_width) * rect.width + ox
                        world_y = rect.bottom + (1.0 - y / canvas_height) * rect.height + oy
                        return (world_x, world_y)
                
                # 如果有center和scale信息，使用它们
                if hasattr(camera, 'center') and hasattr(camera, 'scale_factor'):
                    center = camera.center
                    scale = camera.scale_factor if hasattr(camera, 'scale_factor') else 1.0
                    
                    # 处理scale可能是单个值或元组的情况
                    if isinstance(scale, (tuple, list)) and len(scale) >= 2:
                        scale_x, scale_y = scale[0], scale[1]
                    else:
                        scale_x = scale_y = float(scale)
                    
                    # 应用缩放和平移（加回 float64 局部渲染原点）
                    ox, oy = self._render_origin
                    world_x = base_x * scale_x + center[0] + ox
                    world_y = base_y * scale_y + center[1] + oy
                    return (world_x, world_y)
            
            # 默认情况：使用基础转换
            return (base_x, base_y)
            
        except Exception as e:
            print(f"screenToWorld 转换错误: {e}")
            return (x, y)
            
    def is_transform_valid(self) -> bool:
        """检查当前视口与相机坐标变换是否有效（可用于提交校验）。"""
        if self.view is None or self.canvas is None:
            return True
        canvas_size = self.canvas.size
        if canvas_size is None or len(canvas_size) != 2:
            return False
        w, h = float(canvas_size[0]), float(canvas_size[1])
        if w <= 0 or h <= 0 or not (np.isfinite(w) and np.isfinite(h)):
            return False
        if hasattr(self.view, 'camera') and hasattr(self.view.camera, 'rect'):
            rect = self.view.camera.rect
            if hasattr(rect, 'width') and hasattr(rect, 'height'):
                rw, rh = float(rect.width), float(rect.height)
                if not (np.isfinite(rw) and np.isfinite(rh)) or abs(rw) <= 1e-12 or abs(rh) <= 1e-12:
                    return False
        return True

    def worldToScreen(self, world_x: float, world_y: float) -> Tuple[float, float]:
        """将世界坐标转换为屏幕坐标（与 screenToWorld 严格互逆）。"""
        if self.view is None or self.canvas is None:
            return (float(world_x), float(world_y))

        try:
            canvas_size = self.canvas.size
            if canvas_size is None or len(canvas_size) != 2:
                return (float(world_x), float(world_y))

            canvas_width, canvas_height = float(canvas_size[0]), float(canvas_size[1])
            if canvas_width <= 0 or canvas_height <= 0:
                return (float(world_x), float(world_y))

            # 优先使用与 screenToWorld 完全一致的 camera.rect 线性映射
            if hasattr(self.view, 'camera'):
                camera = self.view.camera
                if hasattr(camera, 'rect'):
                    rect = camera.rect
                    if hasattr(rect, 'left') and hasattr(rect, 'width') and hasattr(rect, 'bottom') and hasattr(rect, 'height'):
                        rw = float(rect.width)
                        rh = float(rect.height)
                        if abs(rw) > 1e-12 and abs(rh) > 1e-12 and np.isfinite(rw) and np.isfinite(rh):
                            ox, oy = self._render_origin
                            screen_x = (((float(world_x) - ox) - float(rect.left)) / rw) * canvas_width
                            screen_y = (1.0 - ((float(world_y) - oy) - float(rect.bottom)) / rh) * canvas_height
                            return (float(screen_x), float(screen_y))

                # 备用：使用 center + scale_factor，与 screenToWorld 互逆
                if hasattr(camera, 'center') and hasattr(camera, 'scale_factor'):
                    center = camera.center
                    scale = camera.scale_factor
                    if isinstance(scale, (tuple, list)) and len(scale) >= 2:
                        scale_x, scale_y = float(scale[0]), float(scale[1])
                    else:
                        scale_x = scale_y = float(scale)
                    if abs(scale_x) > 1e-12 and abs(scale_y) > 1e-12:
                        ox, oy = self._render_origin
                        base_x = ((float(world_x) - ox) - float(center[0])) / scale_x
                        base_y = ((float(world_y) - oy) - float(center[1])) / scale_y
                        return (base_x + canvas_width / 2.0, canvas_height / 2.0 - base_y)

            return (float(world_x) + canvas_width / 2.0, canvas_height / 2.0 - float(world_y))

        except Exception as e:
            print(f"worldToScreen 转换错误: {e}")
            return (float(world_x), float(world_y))
            
    def screenToWorldArray(self, points: np.ndarray) -> np.ndarray:
        """批量将屏幕坐标转换为世界坐标
        
        Args:
            points: 屏幕坐标数组，形状 (N, 2)
            
        Returns:
            世界坐标数组，形状 (N, 2)
        """
        world_points = np.array([self.screenToWorld(p[0], p[1]) for p in points])
        return world_points
        
    def worldToScreenArray(self, points: np.ndarray) -> np.ndarray:
        """批量将世界坐标转换为屏幕坐标
        
        Args:
            points: 世界坐标数组，形状 (N, 2)
            
        Returns:
            屏幕坐标数组，形状 (N, 2)
        """
        screen_points = np.array([self.worldToScreen(p[0], p[1]) for p in points])
        return screen_points
        
    def getViewBounds(self) -> Optional[Tuple[float, float, float, float]]:
        """获取当前视口的世界坐标边界
        
        Returns:
            边界 (min_x, min_y, max_x, max_y) 或 None
        """
        if self.canvas is None:
            return None
            
        try:
            canvas_size = self.canvas.size
            if canvas_size is None:
                return None
                
            width, height = canvas_size
            
            # 将四个角的屏幕坐标转换为世界坐标
            top_left = self.screenToWorld(0, 0)
            top_right = self.screenToWorld(width, 0)
            bottom_left = self.screenToWorld(0, height)
            bottom_right = self.screenToWorld(width, height)
            
            # 计算边界
            all_x = [top_left[0], top_right[0], bottom_left[0], bottom_right[0]]
            all_y = [top_left[1], top_right[1], bottom_left[1], bottom_right[1]]
            
            min_x = min(all_x)
            max_x = max(all_x)
            min_y = min(all_y)
            max_y = max(all_y)
            
            return (min_x, min_y, max_x, max_y)
            
        except Exception as e:
            print(f"getViewBounds 错误: {e}")
            return None
            
    def distanceScreenToWorld(self, screen_distance: float) -> float:
        """将屏幕距离转换为世界坐标距离
        
        Args:
            screen_distance: 屏幕距离（像素）
            
        Returns:
            世界坐标距离
        """
        if self.canvas is None or self.view is None:
            return screen_distance
            
        try:
            # 使用两个点的转换来计算距离比例
            p1_screen = (0.0, 0.0)
            p2_screen = (screen_distance, 0.0)
            
            p1_world = self.screenToWorld(*p1_screen)
            p2_world = self.screenToWorld(*p2_screen)
            
            world_distance = np.sqrt((p2_world[0] - p1_world[0])**2 + (p2_world[1] - p1_world[1])**2)
            return world_distance
            
        except Exception:
            return screen_distance
            
    def distanceWorldToScreen(self, world_distance: float) -> float:
        """将世界坐标距离转换为屏幕距离
        
        Args:
            world_distance: 世界坐标距离
            
        Returns:
            屏幕距离（像素）
        """
        if self.canvas is None or self.view is None:
            return world_distance
            
        try:
            # 使用两个点的转换来计算距离比例
            p1_world = (0.0, 0.0)
            p2_world = (world_distance, 0.0)
            
            p1_screen = self.worldToScreen(*p1_world)
            p2_screen = self.worldToScreen(*p2_world)
            
            screen_distance = np.sqrt((p2_screen[0] - p1_screen[0])**2 + (p2_screen[1] - p1_screen[1])**2)
            return screen_distance
            
        except Exception:
            return world_distance
