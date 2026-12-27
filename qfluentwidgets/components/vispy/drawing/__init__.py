# coding:utf-8
"""
交互式绘图模块

提供基于 Vispy 的交互式 2D 绘图功能，支持：
- 多种基础图元（线条、贝塞尔曲线、圆弧、矩形、多边形等）
- 文档/会话/变更集/撤销重做/版本化快照架构
- 样式控制（sRGB 直通 Alpha 浮点 RGBA、线宽、颜色、填充）
- 交互管理（选择、移动、手柄编辑、方向框选、工程/地图扩展）
- 图层管理（显式层内顺序、可见与锁定过滤）
- 坐标系统（屏幕坐标与世界坐标严格互逆转换）
"""

from .data_models import (
    StyleData,
    PrimitiveData,
    PointData,
    LineData,
    BezierData,
    ArcData,
    CircleData,
    RectangleData,
    PolygonData,
    MarkersData,
    ImageData,
    style_to_visual_kwargs,
)

from .color_utils import (
    rgba_float,
    rgba_u8,
    rgba_from_hex,
    rgba_to_hex,
    rgba_to_qcolor,
    qcolor_to_rgba,
    normalize_legacy_color,
)

from .document import (
    DrawingDocument,
    EditorSession,
    EntityRecord,
    LayerRecord,
    RelationRecord,
    ChangeSet,
    EditOperation,
    HandleRef,
    ViewCache,
    clone_primitive_snapshot,
    validate_primitive_data,
)

from .extensions import (
    MIXED_VALUE,
    SnapCandidate,
    ValidationIssue,
    ConstraintResult,
    PropertyField,
    ToolProvider,
    SnapProvider,
    ConstraintProvider,
    PropertyProvider,
    RelationProvider,
    DocumentAdapter,
    ExtensionRegistry,
    summarize_selection_styles,
)

from .engineering import (
    UNIT_TO_METERS,
    convert_length,
    format_length,
    parse_length_input,
    parse_size_input,
    parse_polar_endpoint,
    apply_ortho_constraint,
    segment_intersection,
    DimensionAnnotation,
    EngineeringSnapProvider,
    EngineeringConstraintProvider,
    EngineeringRelationProvider,
)

from .map_extension import (
    PATH_DIRECTION_FORWARD,
    PATH_DIRECTION_REVERSE,
    PATH_DIRECTION_BIDIRECTIONAL,
    PATH_DIRECTIONS,
    PATH_DIRECTION_LABELS,
    validate_path_direction,
    add_path_with_auto_stations,
    get_path_direction,
    set_path_direction,
    BasemapCalibration,
    plan_basemap_replacement,
    MapSnapProvider,
    MapConstraintProvider,
    MapRelationProvider,
    MapDocumentAdapter,
)

from .drawing_widget import InteractiveDrawingWidget
from .interaction_manager import InteractionMode
from .layer_manager import Primitive, PrimitiveGroup, Layer, LayerManager

__all__ = [
    # 数据模型
    'StyleData',
    'PrimitiveData',
    'PointData',
    'LineData',
    'BezierData',
    'ArcData',
    'CircleData',
    'RectangleData',
    'PolygonData',
    'MarkersData',
    'ImageData',
    'style_to_visual_kwargs',

    # 颜色工具
    'rgba_float',
    'rgba_u8',
    'rgba_from_hex',
    'rgba_to_hex',
    'rgba_to_qcolor',
    'qcolor_to_rgba',
    'normalize_legacy_color',

    # 文档与会话核心
    'DrawingDocument',
    'EditorSession',
    'EntityRecord',
    'LayerRecord',
    'RelationRecord',
    'ChangeSet',
    'EditOperation',
    'HandleRef',
    'ViewCache',
    'clone_primitive_snapshot',
    'validate_primitive_data',

    # 扩展协议与汇总
    'MIXED_VALUE',
    'SnapCandidate',
    'ValidationIssue',
    'ConstraintResult',
    'PropertyField',
    'ToolProvider',
    'SnapProvider',
    'ConstraintProvider',
    'PropertyProvider',
    'RelationProvider',
    'DocumentAdapter',
    'ExtensionRegistry',
    'summarize_selection_styles',

    # 工程扩展
    'UNIT_TO_METERS',
    'convert_length',
    'format_length',
    'parse_length_input',
    'parse_size_input',
    'parse_polar_endpoint',
    'apply_ortho_constraint',
    'segment_intersection',
    'DimensionAnnotation',
    'EngineeringSnapProvider',
    'EngineeringConstraintProvider',
    'EngineeringRelationProvider',

    # 地图扩展
    'PATH_DIRECTION_FORWARD',
    'PATH_DIRECTION_REVERSE',
    'PATH_DIRECTION_BIDIRECTIONAL',
    'PATH_DIRECTIONS',
    'PATH_DIRECTION_LABELS',
    'validate_path_direction',
    'add_path_with_auto_stations',
    'get_path_direction',
    'set_path_direction',
    'BasemapCalibration',
    'plan_basemap_replacement',
    'MapSnapProvider',
    'MapConstraintProvider',
    'MapRelationProvider',
    'MapDocumentAdapter',

    # 主控件
    'InteractiveDrawingWidget',

    # 交互模式
    'InteractionMode',

    # 层级管理
    'Primitive',
    'PrimitiveGroup',
    'Layer',
    'LayerManager',
]
