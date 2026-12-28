import importlib
import importlib.util
import sys

from .dialog_box import *  # noqa: F403
from .layout import *  # noqa: F403
from .settings import *  # noqa: F403
from .widgets import *  # noqa: F403
from .navigation import *  # noqa: F403
from .date_time import *  # noqa: F403

# Load composite controls after their dialog, settings and navigation bases.
from .widgets.feedback_cards import (  # noqa: F401
    AccentCardWidget,
    ArticleSkeleton,
    CirclePersonaSkeleton,
    ContentDashboardCardWidget,
    DashboardCardWidget,
    SquarePersonaSkeleton,
)
from .widgets.feedback_color import (  # noqa: F401
    ColorPaletteSettingCard,
    ColorPickerSettingCard,
    CustomColorPaletteSettingCard,
    CustomColorPickerSettingCard,
    CustomDropDownColorPalette,
    CustomDropDownColorPicker,
    FlowCircleColorPicker,
    HorizontalCircleColorPicker,
    VerticalCircleColorPicker,
)
from .widgets.feedback_notification import (  # noqa: F401
    IndeterminateProgressToast,
    Pager,
    ProgressInfoBar,
    ProgressToast,
    RoundProgressInfoBar,
    SimpleToastView,
    Toast,
)
from .widgets.feedback_progress import (  # noqa: F401
    FilledProgressBar,
    IndeterminateProgressPushButton,
    IndeterminateProgressRingDialog,
    MultiSegmentProgressRing,
    ProgressPushButton,
    RadialGauge,
    StepProgressBar,
)
from .widgets.feedback_score import (  # noqa: F401
    MultiScoreWidget,
    SingleScoreWidget,
    StarWidget,
)
from .widgets.inputs_buttons import (  # noqa: F401
    FilledPushButton,
    FilledToolButton,
    GlassPushButton,
    HyperlinkToolButton,
    LuminaPushButton,
    OutlinedPushButton,
    OutlinedToolButton,
    RoundPushButton,
    RoundToolButton,
    TextPushButton,
    TextToolButton,
    TransparentCircleToolButton,
)
from .widgets.inputs_combos import (  # noqa: F401
    FontComboBox,
    MultiSelectionComboBox,
    MultiSelectionTreeComboBox,
    TransparentComboBox,
    TreeComboBox,
)
from .widgets.inputs_editors import (  # noqa: F401
    CodeEdit,
    OutlinedPlainTextEdit,
    OutlinedTextBrowser,
    OutlinedTextEdit,
    PinBox,
    TokenLineEdit,
)
from .widgets.inputs_selection import (  # noqa: F401
    Chip,
    RangeSlider,
    SubtitleCheckBox,
    SubtitleRadioButton,
)
from .widgets.inputs_settings import (  # noqa: F401
    MultiSelectionComboBoxSettingCard,
    ShortcutSettingCard,
)
from .widgets.inputs_shortcuts import (  # noqa: F401
    ShortcutDialog,
    ShortcutPicker,
)
from .widgets.media_audio_waveform import (  # noqa: F401
    AudiowaveformWidget,
)
from .widgets.media_calendar_pickers import (  # noqa: F401
    CalendarTimePicker,
    ProCalendarPicker,
    RangeCalendarPicker,
)
from .widgets.media_carousel import (  # noqa: F401
    HorizontalCarousel,
    SqueezeCarousel,
    VerticalCarousel,
)
from .widgets.media_drop_widgets import (  # noqa: F401
    DropMultiFilesWidget,
    DropMultiFoldersWidget,
    DropSingleFileWidget,
    DropSingleFolderWidget,
)
from .widgets.media_image_tools import (  # noqa: F401
    AvatarPicker,
    ImageComparisonSlider,
    ImageCropper,
    ImageMagnifierWidget,
    ImageWatermarkWidget,
    TextWatermarkWidget,
)
from .widgets.media_timeline import (  # noqa: F401
    TimeLineCard,
    TimeLineWidget,
)
from .widgets.media_waterfall_layout import (  # noqa: F401
    WaterfallLayout,
)
from .widgets.views_containers import (  # noqa: F401
    NoInternetStatusWidget,
    ToolBox,
)
from .widgets.views_data import (  # noqa: F401
    CategoryCardListView,
    CategoryCardListWidget,
    GridTableView,
    GridTableWidget,
    LineTableView,
    LineTableWidget,
    RoundListView,
    RoundListWidget,
    RoundTableView,
    RoundTableWidget,
    TransparentRoundListView,
    TransparentRoundListWidget,
)
from .widgets.views_dialogs import (  # noqa: F401
    FlyoutDialog,
    TopNavigationDialog,
)
from .widgets.views_filters import (  # noqa: F401
    ExclusiveLiteFilter,
    MultiSelectionLiteFilter,
    OutlinedExclusiveLiteFilter,
    OutlinedMultiSelectionLiteFilter,
)
from .widgets.views_navigation import (  # noqa: F401
    FilledMSNavigationBar,
    FilledNavigationBar,
)
from .widgets.views_tabs import (  # noqa: F401
    RoundTabBar,
    RoundTabWidget,
)
from .widgets.views_windows import (  # noqa: F401
    FilledFluentWindow,
    FilledMSFluentWindow,
    FilledSplitFluentWindow,
    FluentMainWindow,
    GuideWindow,
)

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
