import importlib
import importlib.util
import sys

from .dialog_box import *  # noqa: F403
from .layout import *  # noqa: F403
from .settings import *  # noqa: F403
from .widgets import *  # noqa: F403
from .navigation import *  # noqa: F403
from .date_time import *  # noqa: F403

# Keep vispy (which requires optional NumPy/Vispy dependencies) lazily imported
# while preserving existing public and wildcard import paths via PEP 562 + dynamic __all__.
_VISPY_EXPORTS = (
    'VispyCanvas2D',
    'VispyCanvas3D',
    'VISPY_AVAILABLE',
    'initialize_vispy',
    'VispyWidget2D',
    'VispyWidget3D',
    'VispySceneView',
    'DrawingView',
    'VisualEntry',
    'MarkersEntry',
    'LineEntry',
    'MeshEntry',
    'ImagePlane3DEntry',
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
    'LayerPanel',
    'ScenePropertyBinder',
    'ScenePropertyPanel',
    'AxisIndicator',
    'ViewCube',
    'ScaleBar',
    'MeasurementPoint',
    'MeasurementSegment',
    'MeasureTool',
    'InteractiveDrawingWidget',
    'InteractionMode',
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
    'Primitive',
    'PrimitiveGroup',
    'Layer',
    'LayerManager',
)


def _has_optional_numpy() -> bool:
    if 'numpy' in sys.modules:
        return sys.modules['numpy'] is not None
    try:
        return importlib.util.find_spec('numpy') is not None
    except (ImportError, ValueError, ModuleNotFoundError):
        return False


_BASE_EXPORTS = tuple(
    name for name in list(globals().keys())
    if not name.startswith('_') and name not in ('importlib', 'sys')
)

__all__ = list(_BASE_EXPORTS) + (
    ['vispy'] + list(_VISPY_EXPORTS) if _has_optional_numpy() else []
)


def __getattr__(name: str):
    if name == 'vispy':
        return importlib.import_module('.vispy', __name__)
    if name in _VISPY_EXPORTS:
        vispy_mod = importlib.import_module('.vispy', __name__)
        return getattr(vispy_mod, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()) | {'vispy'} | set(_VISPY_EXPORTS))
