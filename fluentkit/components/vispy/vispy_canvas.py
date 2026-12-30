# coding:utf-8
"""
Vispy Canvas 画布层模块

负责创建和管理 Vispy SceneCanvas，处理 OpenGL 上下文、相机控制、主题管理。
"""
from typing import Any, Dict, Optional, Union
import weakref
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QOpenGLContext
from PySide6.QtWidgets import QWidget

def _release_secondary_context_if_current(ctx_or_ref: Any) -> bool:
    """Release a VisPy backend ``_secondary_context`` only if valid and still current.

    Upstream VisPy's Qt backend creates ``_secondary_context`` and calls
    ``makeCurrent(self._surface)`` during canvas init, but ``_vispy_close()``
    only releases the widget's primary context. Leaving a destroyed secondary
    context bound in Qt TLS causes SIGSEGV in ``QSurface::~QSurface()`` or
    ``QCoreApplicationPrivate::cleanupThreadData()``.
    """
    ctx = ctx_or_ref() if isinstance(ctx_or_ref, weakref.ReferenceType) else ctx_or_ref
    if ctx is None or not isQtValid(ctx):
        return False
    current = None
    try:
        current = QOpenGLContext.currentContext()
        if current is None or not isQtValid(current):
            return False
        if current is ctx or current == ctx:
            ctx.doneCurrent()
            return True
    except RuntimeError:
        if not isQtValid(ctx) or (current is not None and not isQtValid(current)):
            return False
        raise
    return False

try:
    from vispy import app as vispy_app
    from vispy.scene import SceneCanvas
    from vispy.scene.visuals import Line
    VISPY_AVAILABLE = True
except ImportError:
    VISPY_AVAILABLE = False
    SceneCanvas = QWidget  # 降级为普通Widget

if VISPY_AVAILABLE:
    class _DepthSafeSceneCanvas(SceneCanvas):
        """SceneCanvas that guarantees GL depth_mask=True before clearing and after drawing.

        In OpenGL, glClear(GL_DEPTH_BUFFER_BIT) is masked by glDepthMask(GL_FALSE).
        Without resetting depth_mask, translucent visuals leave it disabled across
        frames and Qt6 QOpenGLWidget FBO reallocations during resize/maximize,
        causing every fragment to fail depth_test and the entire canvas to go blank.
        """

        def _draw_scene(self, bgcolor=None):
            if self.context is not None:
                self.context.set_depth_mask(True)
            try:
                super()._draw_scene(bgcolor=bgcolor)
            finally:
                if self.context is not None:
                    self.context.set_depth_mask(True)

        def close(self):
            native = getattr(self, "native", None)
            if native is not None:
                _release_secondary_context_if_current(getattr(native, "_secondary_context", None))
            return super().close()
else:
    _DepthSafeSceneCanvas = QWidget

from .vispy_visuals import VisualEntry
from ..widgets._m3_utils import isQtValid
from ..widgets.table_view import _resolve_effective_material, _resolve_surface_color


def _normalize_opaque_hex(color: Union[str, QColor, tuple, list]) -> str:
    """Normalize any valid color representation to an explicitly opaque #RRGGBB hex string."""
    if isinstance(color, QColor):
        qc = QColor(color)
    elif isinstance(color, (tuple, list)) and len(color) >= 3:
        vals = list(color[:3])
        if all(isinstance(v, float) and 0.0 <= v <= 1.0 for v in vals):
            qc = QColor.fromRgbF(vals[0], vals[1], vals[2], 1.0)
        else:
            qc = QColor(int(vals[0]), int(vals[1]), int(vals[2]), 255)
    else:
        qc = QColor(str(color))
    if not qc.isValid():
        raise ValueError(f"Invalid canvas background color: {color!r}")
    qc.setAlpha(255)
    return qc.name(QColor.NameFormat.HexRgb).upper()


def _resolve_opaque_canvas_hex(
    widget: Optional[QWidget],
    is_dark: bool,
    custom_hex: Optional[str] = None,
) -> str:
    """Resolve explicit opaque VisPy/Drawing canvas background color.

    Preserves business custom background colors across theme/material changes.
    Uses high-contrast surface in high_contrast mode and keeps stable opaque
    canvas defaults (#202020 / #F5F5F5) otherwise.
    """
    if custom_hex:
        return custom_hex
    if widget is not None and _resolve_effective_material(widget) == "high_contrast":
        hc_bg = _resolve_surface_color(widget, "data", "normal")
        hc_bg.setAlpha(255)
        return hc_bg.name(QColor.NameFormat.HexRgb).upper()
    return "#202020" if is_dark else "#F5F5F5"


def initialize_vispy() -> None:
    """初始化Vispy后端"""
    if VISPY_AVAILABLE:
        try:
            # 设置 PySide6 后端
            vispy_app.use_app('pyside6')
        except Exception as e:
            print(f"Failed to set vispy backend: {e}")


class VispyCanvasBase:
    """Vispy Canvas 基类
    
    管理 SceneCanvas、相机、网格、主题等基础功能。
    """
    
    def __init__(self, camera_mode: str = 'turntable', keys='interactive'):
        """初始化画布和场景
        
        Args:
            camera_mode: 相机模式 ('panzoom', 'turntable', 'arcball', 'fly')
            keys: Vispy 默认键位绑定（2D 绘图编辑器传 None 以禁用 escape->close）
        """
        if not VISPY_AVAILABLE:
            self.canvas = None
            self.view = None
            self.native_widget = None
            self.entries = {}
            return
        
        # 初始化 Vispy 后端
        initialize_vispy()
        
        # 创建 Canvas（确保帧首 clear 前与帧末均恢复 depth_mask=True）
        self.canvas = _DepthSafeSceneCanvas(keys=keys, show=False)
        self.native_widget = self.canvas.native
        secondary_ctx = getattr(self.native_widget, "_secondary_context", None)
        self._secondary_context_ref = weakref.ref(secondary_ctx) if secondary_ctx is not None else None
        if secondary_ctx is not None and hasattr(self.native_widget, "destroyed"):
            sec_ref = self._secondary_context_ref

            def _on_native_destroyed() -> None:
                _release_secondary_context_if_current(sec_ref)

            self.native_widget.destroyed[()].connect(_on_native_destroyed)
        self._custom_bgcolor: Optional[str] = None
        self._current_bgcolor: str = '#F5F5F5'
        self._last_is_dark: bool = False
        self.canvas.bgcolor = self._current_bgcolor  # 默认亮色不透明画布
        self.native_widget.setAttribute(Qt.WA_AlwaysStackOnTop, False)
        self.native_widget.setAttribute(Qt.WA_TranslucentBackground, False)
        
        # 创建 ViewBox
        self.view = self.canvas.central_widget.add_view()
        self.view.camera = camera_mode
        
        # Visual 元素管理
        self.entries: Dict[str, VisualEntry] = {}
        self._visual_id_counter = 0
        
        # 网格
        self.grid = None

    def set_background_color(self, color: Optional[Union[str, QColor, tuple, list]]) -> None:
        """Explicitly set opaque canvas background color, or None to follow theme."""
        if color is None:
            self._custom_bgcolor = None
            self.set_theme(self._last_is_dark)
            return
        self._custom_bgcolor = _normalize_opaque_hex(color)
        self._current_bgcolor = self._custom_bgcolor
        if VISPY_AVAILABLE and self.canvas:
            self.canvas.bgcolor = self._current_bgcolor
            self.canvas.update()

    def background_color(self) -> str:
        """Return current effective opaque #RRGGBB canvas background color."""
        return getattr(self, "_current_bgcolor", "#F5F5F5")

    def has_custom_background_color(self) -> bool:
        """Return True when a business custom canvas background color is active."""
        return getattr(self, "_custom_bgcolor", None) is not None

    def set_theme(self, is_dark: bool, *, surface_color: Optional[Union[str, QColor, tuple, list]] = None) -> None:
        """设置主题（亮色/暗色），保留显式自定义画布底色并保持画布不透明。

        Args:
            is_dark: 是否为暗色主题
            surface_color: 可选覆盖底色（无自定义底色时生效，将强制不透明）
        """
        self._last_is_dark = bool(is_dark)
        if getattr(self, "_custom_bgcolor", None):
            target = self._custom_bgcolor
        elif surface_color is not None:
            target = _normalize_opaque_hex(surface_color)
        else:
            target = '#202020' if is_dark else '#F5F5F5'
        self._current_bgcolor = target
        if not VISPY_AVAILABLE or not self.canvas:
            return
        self.canvas.bgcolor = target
        self.canvas.update()
        
    def add_visual(self, visual_entry: VisualEntry) -> str:
        """添加 Visual 元素
        
        Args:
            visual_entry: Visual 元素对象
            
        Returns:
            唯一标识符
        """
        visual_id = visual_entry.visual_id
        self.entries[visual_id] = visual_entry
        return visual_id
        
    def remove_visual(self, visual_id: str) -> bool:
        """移除指定 Visual 元素
        
        Args:
            visual_id: Visual 元素 ID
            
        Returns:
            是否成功移除
        """
        if visual_id in self.entries:
            self.entries[visual_id].destroy()
            del self.entries[visual_id]
            if self.canvas:
                self.canvas.update()
            return True
        return False
        
    def set_visible(self, visual_id: str, visible: bool) -> bool:
        """设置 Visual 元素可见性
        
        Args:
            visual_id: Visual 元素 ID
            visible: 是否可见
            
        Returns:
            是否成功设置
        """
        if visual_id in self.entries:
            self.entries[visual_id].set_visible(visible)
            if self.canvas:
                self.canvas.update()
            return True
        return False
        
    def update_visual(self, visual_id: str, **kwargs) -> bool:
        """更新 Visual 元素数据
        
        Args:
            visual_id: Visual 元素 ID
            **kwargs: 更新参数
            
        Returns:
            是否成功更新
        """
        if visual_id in self.entries:
            self.entries[visual_id].update_data(**kwargs)
            if self.canvas:
                self.canvas.update()
            return True
        return False
        
    def clear_all(self) -> None:
        """清空所有 Visual 元素"""
        for entry in self.entries.values():
            entry.destroy()
        self.entries.clear()
        if self.canvas:
            self.canvas.update()
        
    def auto_range(self) -> None:
        """自动调整相机以适应场景范围"""
        if not VISPY_AVAILABLE or not self.view or not self.entries:
            return
        
        try:
            # 收集所有可见元素的边界
            bounds_list = []
            for entry in self.entries.values():
                if entry.visible:
                    bounds = entry.bounds
                    if bounds is not None:
                        bounds_list.append(bounds)
            
            if not bounds_list:
                return
            
            # 计算总边界
            all_bounds = np.array(bounds_list)
            min_bounds = all_bounds[:, 0, :].min(axis=0)
            max_bounds = all_bounds[:, 1, :].max(axis=0)
            
            # 检查是否包含 NaN/Inf
            if not (np.isfinite(min_bounds).all() and np.isfinite(max_bounds).all()):
                return
            
            center = (min_bounds + max_bounds) / 2
            extent = np.linalg.norm(max_bounds - min_bounds)
            
            if not np.isfinite(extent) or extent == 0:
                extent = 1.0
            
            # 转换为tuple（相机需要tuple格式）
            self.view.camera.center = tuple(center.tolist())
            self.view.camera.distance = extent * 1.5
            
            # 设置 scale_factor（确保平移操作灵敏度）
            if hasattr(self.view.camera, 'scale_factor'):
                self.view.camera.scale_factor = extent
                
        except Exception as e:
            print(f"Error in auto_range: {e}")
    
    def _release_secondary_context(self) -> bool:
        """Release VisPy's offscreen ``_secondary_context`` if valid and still current."""
        ctx_ref = getattr(self, "_secondary_context_ref", None)
        if ctx_ref is not None:
            return _release_secondary_context_if_current(ctx_ref)
        native = getattr(self, "native_widget", None)
        if native is None:
            return False
        return _release_secondary_context_if_current(getattr(native, "_secondary_context", None))

    def _generate_visual_id(self) -> str:
        """生成唯一的 Visual ID"""
        self._visual_id_counter += 1
        return f"visual_{self._visual_id_counter}"


class VispyCanvas2D(VispyCanvasBase):
    """2D Vispy Canvas
    
    相机模式为 PanZoomCamera（平移、缩放）
    官方默认操作：
    - LMB（左键）: 平移视图
    - RMB 或滚轮: 缩放视图
    """
    
    def __init__(self, grid_size: float = 100.0, grid_spacing: float = 10.0, keys: Any = 'interactive') -> None:
        """初始化 2D 画布
        
        Args:
            grid_size: 网格半径大小（总宽度为 2*grid_size）
            grid_spacing: 网格间距
            keys: Vispy 默认键位绑定
        """
        super().__init__(camera_mode='panzoom', keys=keys)
        
        if not VISPY_AVAILABLE:
            return
        
        # 初始化 2D 网格
        self._init_grid(grid_size, grid_spacing)
        
    def _init_grid(self, size=100.0, spacing=10.0):
        """初始化 2D 网格"""
        if not VISPY_AVAILABLE:
            return
        
        # 创建简单的 2D 网格线
        
        # 生成网格线段
        lines = []
        num_lines = int(size / spacing)
        
        # 垂直线
        for i in range(-num_lines, num_lines + 1):
            x = i * spacing
            lines.append([[x, -size, 0], [x, size, 0]])
        
        # 水平线
        for i in range(-num_lines, num_lines + 1):
            y = i * spacing
            lines.append([[-size, y, 0], [size, y, 0]])
        
        # 连接所有线段
        pos = []
        for line in lines:
            pos.extend(line)
        
        pos = np.array(pos, dtype=np.float32)
        
        self.grid = Line(
            pos=pos,
            color=(0.6, 0.6, 0.6, 0.4),
            method='gl',
            connect='segments',
            parent=self.view.scene
        )
        self.grid.interactive = False
        
    def update_grid(self, scale: tuple = (1, 1)):
        """更新网格范围和间距
        
        Args:
            scale: 网格间距 (dx, dy)
        """
        if not VISPY_AVAILABLE or not self.grid:
            return
        
        try:
            # 根据当前场景范围动态调整网格
            if self.entries:
                bounds_list = []
                for entry in self.entries.values():
                    if entry.visible:
                        bounds = entry.bounds
                        if bounds is not None:
                            bounds_list.append(bounds)
                
                if bounds_list:
                    all_bounds = np.array(bounds_list)
                    min_bounds = all_bounds[:, 0, :2]
                    max_bounds = all_bounds[:, 1, :2]
                    
                    mn = min_bounds.min(axis=0)
                    mx = max_bounds.max(axis=0)
                    
                    # 处理 NaN/Inf
                    mn = np.nan_to_num(mn, nan=0.0, posinf=100.0, neginf=-100.0)
                    mx = np.nan_to_num(mx, nan=0.0, posinf=100.0, neginf=-100.0)
                    
                    size = max(float(mx[0] - mn[0]), float(mx[1] - mn[1]), 1.0) * 1.2
                    spacing = max(1.0, size / 20.0)
                    
                    center = (mn + mx) / 2
                    
                    # 重新生成网格
                    lines = []
                    num_lines = int(size / spacing / 2)
                    
                    for i in range(-num_lines, num_lines + 1):
                        x = center[0] + i * spacing
                        lines.append([[x, center[1] - size/2, 0], [x, center[1] + size/2, 0]])
                    
                    for i in range(-num_lines, num_lines + 1):
                        y = center[1] + i * spacing
                        lines.append([[center[0] - size/2, y, 0], [center[0] + size/2, y, 0]])
                    
                    pos = []
                    for line in lines:
                        pos.extend(line)
                    
                    pos = np.array(pos, dtype=np.float32)
                    self.grid.set_data(pos=pos)
                    
        except Exception as e:
            print(f"Error updating 2D grid: {e}")


class VispyCanvas3D(VispyCanvasBase):
    """3D Vispy Canvas
    
    相机模式为 TurntableCamera（固定轴旋转）或 ArcballCamera（自由旋转）
    """
    
    def __init__(self, camera_mode: str = 'turntable'):
        """初始化 3D 画布
        
        Args:
            camera_mode: 相机模式 ('turntable', 'arcball', 'fly')
        """
        super().__init__(camera_mode=camera_mode)
        
        if not VISPY_AVAILABLE:
            return
        
        # 设置 3D 相机参数
        self.view.camera.fov = 45
        self.view.camera.distance = 100
        self._camera_changed_callback = None
        self._in_camera_callback = False
        self._camera_events_connected = False
        
        # 初始化 3D 网格
        self._init_grid()
        self._connect_camera_events()

    def _connect_camera_events(self) -> None:
        """连接 Vispy 相机/画布交互事件，确保拖动与缩放可同步外部辅助控件"""
        if not VISPY_AVAILABLE or not self.view or self._camera_events_connected:
            return
        self._camera_events_connected = True
        cam = self.view.camera
        if hasattr(cam, 'view_changed'):
            # 监听相机自身 view_changed（若存在）
            try:
                cam.view_changed_callback = self._on_camera_interaction
            except Exception:
                pass
        if self.canvas is not None and hasattr(self.canvas, 'events'):
            for ev_name in ('mouse_move', 'mouse_wheel', 'mouse_release'):
                ev = getattr(self.canvas.events, ev_name, None)
                if ev is not None and hasattr(ev, 'connect'):
                    try:
                        ev.connect(self._on_canvas_pointer_event)
                    except Exception:
                        pass

    def set_camera_changed_callback(self, callback) -> None:
        """注册相机状态变化回调（无参数或接收 state dict）"""
        self._camera_changed_callback = callback

    def _on_canvas_pointer_event(self, event=None) -> None:
        # 仅在鼠标拖动、滚轮缩放或释放时同步，避免悬停空转
        if event is not None:
            ev_type = getattr(event, 'type', '')
            if ev_type == 'mouse_move' and not getattr(event, 'is_dragging', False):
                return
        self.notify_camera_changed()

    def _on_camera_interaction(self, *_args) -> None:
        self.notify_camera_changed()

    def notify_camera_changed(self) -> None:
        """主动触发相机变化回调（带重入保护）"""
        cb = getattr(self, '_camera_changed_callback', None)
        if cb is None or getattr(self, '_in_camera_callback', False):
            return
        self._in_camera_callback = True
        try:
            cb(self.get_camera_state())
        finally:
            self._in_camera_callback = False
        
    def _init_grid(self):
        """初始化 3D 网格"""
        if not VISPY_AVAILABLE:
            return
        
        # 创建简单的 3D 网格线（XY 平面）
        size = 100.0
        spacing = 10.0
        
        lines = []
        num_lines = int(size / spacing)
        
        # X 方向线（Y 固定）
        for i in range(-num_lines, num_lines + 1):
            y = i * spacing
            lines.append([[-size, y, 0], [size, y, 0]])
        
        # Y 方向线（X 固定）
        for i in range(-num_lines, num_lines + 1):
            x = i * spacing
            lines.append([[x, -size, 0], [x, size, 0]])
        
        pos = []
        for line in lines:
            pos.extend(line)
        
        pos = np.array(pos, dtype=np.float32)
        
        self.grid = Line(
            pos=pos,
            color=(0.6, 0.6, 0.6, 0.4),
            method='gl',
            connect='segments',
            parent=self.view.scene
        )
        self.grid.interactive = False
        
    def update_grid(self, scale: tuple = (1, 1, 1)):
        """更新网格范围和间距
        
        Args:
            scale: 网格间距 (dx, dy, dz)
        """
        if not VISPY_AVAILABLE or not self.grid:
            return
        
        try:
            # 根据当前场景范围动态调整网格
            if self.entries:
                bounds_list = []
                for entry in self.entries.values():
                    if entry.visible:
                        bounds = entry.bounds
                        if bounds is not None:
                            bounds_list.append(bounds)
                
                if bounds_list:
                    all_bounds = np.array(bounds_list)
                    mn = all_bounds[:, 0, :].min(axis=0)
                    mx = all_bounds[:, 1, :].max(axis=0)
                    
                    # 处理 NaN/Inf
                    mn = np.nan_to_num(mn, nan=0.0, posinf=100.0, neginf=-100.0)
                    mx = np.nan_to_num(mx, nan=0.0, posinf=100.0, neginf=-100.0)
                    
                    size_x = float(max(1.0, mx[0] - mn[0]))
                    size_y = float(max(1.0, mx[1] - mn[1]))
                    size = float(max(size_x, size_y)) * 1.2
                    spacing = max(1.0, size / 20.0)
                    
                    center_x = (mn[0] + mx[0]) / 2.0
                    center_y = (mn[1] + mx[1]) / 2.0
                    
                    # 重新生成网格
                    lines = []
                    num_lines = int(size / spacing / 2)
                    
                    for i in range(-num_lines, num_lines + 1):
                        x = center_x + i * spacing
                        lines.append([[x, center_y - size/2, 0], [x, center_y + size/2, 0]])
                    
                    for i in range(-num_lines, num_lines + 1):
                        y = center_y + i * spacing
                        lines.append([[center_x - size/2, y, 0], [center_x + size/2, y, 0]])
                    
                    pos = []
                    for line in lines:
                        pos.extend(line)
                    
                    pos = np.array(pos, dtype=np.float32)
                    self.grid.set_data(pos=pos)
                    
        except Exception as e:
            print(f"Error updating 3D grid: {e}")
    
    def set_view(self, mode: str) -> None:
        """设置相机视角
        
        Args:
            mode: 视角模式 ('free', 'top', 'bottom', 'front', 'back', 'side', 'left', 'right')
        """
        if not VISPY_AVAILABLE or not self.view:
            return
        
        presets = {
            'top': (90, 0),
            'bottom': (-90, 0),
            'front': (0, 0),
            'back': (0, 180),
            'side': (0, 90),
            'right': (0, 90),
            'left': (0, -90),
            'free': (30, 45),
        }
        elev, azim = presets.get(mode, (30, 45))
        self.view.camera.elevation = elev
        self.view.camera.azimuth = azim
        
        if self.canvas:
            self.canvas.update()

    def get_camera_state(self) -> dict:
        """返回当前相机参数快照"""
        if not VISPY_AVAILABLE or not self.view:
            return {
                'center': (0.0, 0.0, 0.0),
                'distance': 100.0,
                'elevation': 30.0,
                'azimuth': 45.0,
                'fov': 45.0,
                'scale_factor': 1.0,
            }
        cam = self.view.camera
        center = getattr(cam, 'center', (0.0, 0.0, 0.0))
        if hasattr(center, 'tolist'):
            center = tuple(float(v) for v in center.tolist())
        else:
            center = tuple(float(v) for v in center)
        return {
            'center': center,
            'distance': float(getattr(cam, 'distance', 100.0) or 100.0),
            'elevation': float(getattr(cam, 'elevation', 30.0) or 0.0),
            'azimuth': float(getattr(cam, 'azimuth', 45.0) or 0.0),
            'fov': float(getattr(cam, 'fov', 45.0) or 45.0),
            'scale_factor': float(getattr(cam, 'scale_factor', 1.0) or 1.0),
        }

    def set_camera_state(self, *, center=None, distance=None, elevation=None,
                         azimuth=None, fov=None, scale_factor=None) -> None:
        """设置相机参数并刷新画布"""
        if not VISPY_AVAILABLE or not self.view:
            return
        cam = self.view.camera
        if center is not None:
            cam.center = tuple(float(v) for v in center)
        if distance is not None and hasattr(cam, 'distance'):
            cam.distance = float(distance)
        if elevation is not None and hasattr(cam, 'elevation'):
            cam.elevation = float(elevation)
        if azimuth is not None and hasattr(cam, 'azimuth'):
            cam.azimuth = float(azimuth)
        if fov is not None and hasattr(cam, 'fov'):
            cam.fov = float(fov)
        if scale_factor is not None and hasattr(cam, 'scale_factor'):
            cam.scale_factor = float(scale_factor)
        if self.canvas:
            self.canvas.update()
