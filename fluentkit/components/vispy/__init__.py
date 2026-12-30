# coding:utf-8
"""
Vispy 组件模块

提供基于 Vispy 的高性能 2D/3D 可视化组件，支持：
- 2D/3D 场景渲染
- 实时数据可视化
- 交互式相机控制
- 丰富的图形元素
- 交互式绘图框架
"""

from .vispy_canvas import VispyCanvas2D, VispyCanvas3D, VISPY_AVAILABLE, initialize_vispy
from .vispy_widget import VispyWidget2D, VispyWidget3D
from .vispy_visuals import VisualEntry, MarkersEntry, LineEntry, MeshEntry, ImagePlane3DEntry
from .drawing_view import DrawingView
from .scene_assets import (
    AssetFormat,
    AxisUp,
    ColorMode,
    ReadOptions,
    SceneError,
    LayerTransform,
    PointCloudData,
    SubMeshData,
    MeshData,
    ImagePlaneData,
    SceneAsset,
    read_asset,
)
from .scene_view import (
    LayerStatus,
    CameraState,
    SceneLayerInfo,
    VispySceneView,
)
from .layer_panel import LayerPanel
from .scene_property_panel import ScenePropertyBinder, ScenePropertyPanel
from .scene_overlays import AxisIndicator, ColorBar, ScaleBar, ViewCube
from .measure_tool import MeasurementPoint, MeasurementSegment, MeasureTool
from .drawing import (
    InteractiveDrawingWidget,
    InteractionMode,
    StyleData,
    PrimitiveData,
    LineData,
    BezierData,
    ArcData,
    CircleData,
    RectangleData,
    PolygonData,
    MarkersData,
    ImageData,
    Primitive,
    PrimitiveGroup,
    Layer,
    LayerManager
)

__all__ = [
    # Canvas 层
    'VispyCanvas2D',
    'VispyCanvas3D', 
    'VISPY_AVAILABLE',
    'initialize_vispy',
    
    # Widget 层
    'VispyWidget2D',
    'VispyWidget3D',
    'VispySceneView',
    'DrawingView',
    
    # M7 场景数据与读取器
    'AssetFormat',
    'AxisUp',
    'ColorMode',
    'ReadOptions',
    'SceneError',
    'LayerTransform',
    'PointCloudData',
    'SubMeshData',
    'MeshData',
    'ImagePlaneData',
    'SceneAsset',
    'read_asset',
    'LayerStatus',
    'CameraState',
    'SceneLayerInfo',
    
    # M7 面板、辅助与测量
    'LayerPanel',
    'ScenePropertyBinder',
    'ScenePropertyPanel',
    'AxisIndicator',
    'ViewCube',
    'ScaleBar',
    'ColorBar',
    'MeasurementPoint',
    'MeasurementSegment',
    'MeasureTool',
    
    # Visual 元素
    'VisualEntry',
    'MarkersEntry', 
    'LineEntry',
    'MeshEntry',
    'ImagePlane3DEntry',
    
    # 交互式绘图
    'InteractiveDrawingWidget',
    'InteractionMode',
    
    # 数据模型
    'StyleData',
    'PrimitiveData',
    'LineData',
    'BezierData',
    'ArcData',
    'CircleData',
    'RectangleData',
    'PolygonData',
    'MarkersData',
    'ImageData',
    
    # 层级管理
    'Primitive',
    'PrimitiveGroup',
    'Layer',
    'LayerManager',
]
