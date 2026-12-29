import importlib
import importlib.util
import sys
from typing import TYPE_CHECKING as _TYPE_CHECKING

from .. import _lazy_exports as _lazy
from . import date_time as _date_time
from . import dialog_box as _dialog_box
from . import layout as _layout
from . import navigation as _navigation
from . import settings as _settings
from . import widgets as _widgets

if _TYPE_CHECKING:
    # isort: off
    from .dialog_box import *
    from .layout import *
    from .settings import *
    from .widgets import *
    from .navigation import *
    from .date_time import *
    from .widgets.feedback_cards import (
        AccentCardWidget as AccentCardWidget, ArticleSkeleton as ArticleSkeleton,
        CirclePersonaSkeleton as CirclePersonaSkeleton,
        ContentDashboardCardWidget as ContentDashboardCardWidget,
        DashboardCardWidget as DashboardCardWidget, SquarePersonaSkeleton as SquarePersonaSkeleton,
    )
    from .widgets.feedback_color import (
        ColorPaletteSettingCard as ColorPaletteSettingCard,
        ColorPickerSettingCard as ColorPickerSettingCard,
        CustomColorPaletteSettingCard as CustomColorPaletteSettingCard,
        CustomColorPickerSettingCard as CustomColorPickerSettingCard,
        CustomDropDownColorPalette as CustomDropDownColorPalette,
        CustomDropDownColorPicker as CustomDropDownColorPicker,
        FlowCircleColorPicker as FlowCircleColorPicker,
        HorizontalCircleColorPicker as HorizontalCircleColorPicker,
        VerticalCircleColorPicker as VerticalCircleColorPicker,
    )
    from .widgets.feedback_notification import (
        IndeterminateProgressToast as IndeterminateProgressToast, Pager as Pager,
        ProgressInfoBar as ProgressInfoBar, ProgressToast as ProgressToast,
        RoundProgressInfoBar as RoundProgressInfoBar, SimpleToastView as SimpleToastView, Toast as Toast,
    )
    from .widgets.feedback_progress import (
        FilledProgressBar as FilledProgressBar,
        IndeterminateProgressPushButton as IndeterminateProgressPushButton,
        IndeterminateProgressRingDialog as IndeterminateProgressRingDialog,
        MultiSegmentProgressRing as MultiSegmentProgressRing, ProgressPushButton as ProgressPushButton,
        RadialGauge as RadialGauge, StepProgressBar as StepProgressBar,
    )
    from .widgets.feedback_score import (
        MultiScoreWidget as MultiScoreWidget, SingleScoreWidget as SingleScoreWidget,
        StarWidget as StarWidget,
    )
    from .widgets.inputs_buttons import (
        FilledPushButton as FilledPushButton, FilledToolButton as FilledToolButton,
        GlassPushButton as GlassPushButton, HyperlinkToolButton as HyperlinkToolButton,
        LuminaPushButton as LuminaPushButton, OutlinedPushButton as OutlinedPushButton,
        OutlinedToolButton as OutlinedToolButton, RoundPushButton as RoundPushButton,
        RoundToolButton as RoundToolButton, TextPushButton as TextPushButton,
        TextToolButton as TextToolButton, TransparentCircleToolButton as TransparentCircleToolButton,
    )
    from .widgets.inputs_combos import (
        FontComboBox as FontComboBox, MultiSelectionComboBox as MultiSelectionComboBox,
        MultiSelectionTreeComboBox as MultiSelectionTreeComboBox,
        TransparentComboBox as TransparentComboBox, TreeComboBox as TreeComboBox,
    )
    from .widgets.inputs_editors import (
        CodeEdit as CodeEdit, OutlinedPlainTextEdit as OutlinedPlainTextEdit,
        OutlinedTextBrowser as OutlinedTextBrowser, OutlinedTextEdit as OutlinedTextEdit, PinBox as PinBox,
        TokenLineEdit as TokenLineEdit,
    )
    from .widgets.inputs_selection import (
        Chip as Chip, RangeSlider as RangeSlider, SubtitleCheckBox as SubtitleCheckBox,
        SubtitleRadioButton as SubtitleRadioButton,
    )
    from .widgets.inputs_settings import (
        MultiSelectionComboBoxSettingCard as MultiSelectionComboBoxSettingCard,
        ShortcutSettingCard as ShortcutSettingCard,
    )
    from .widgets.inputs_shortcuts import (
        ShortcutDialog as ShortcutDialog, ShortcutPicker as ShortcutPicker,
    )
    from .widgets.media_audio_waveform import AudiowaveformWidget as AudiowaveformWidget
    from .widgets.media_calendar_pickers import (
        CalendarTimePicker as CalendarTimePicker, ProCalendarPicker as ProCalendarPicker,
        RangeCalendarPicker as RangeCalendarPicker,
    )
    from .widgets.media_carousel import (
        HorizontalCarousel as HorizontalCarousel, SqueezeCarousel as SqueezeCarousel,
        VerticalCarousel as VerticalCarousel,
    )
    from .widgets.media_drop_widgets import (
        DropMultiFilesWidget as DropMultiFilesWidget, DropMultiFoldersWidget as DropMultiFoldersWidget,
        DropSingleFileWidget as DropSingleFileWidget, DropSingleFolderWidget as DropSingleFolderWidget,
    )
    from .widgets.media_image_tools import (
        AvatarPicker as AvatarPicker, ImageComparisonSlider as ImageComparisonSlider,
        ImageCropper as ImageCropper, ImageMagnifierWidget as ImageMagnifierWidget,
        ImageWatermarkWidget as ImageWatermarkWidget, TextWatermarkWidget as TextWatermarkWidget,
    )
    from .widgets.media_timeline import TimeLineCard as TimeLineCard, TimeLineWidget as TimeLineWidget
    from .widgets.media_waterfall_layout import WaterfallLayout as WaterfallLayout
    from .widgets.views_containers import (
        NoInternetStatusWidget as NoInternetStatusWidget, ToolBox as ToolBox,
    )
    from .widgets.views_data import (
        CategoryCardListView as CategoryCardListView, CategoryCardListWidget as CategoryCardListWidget,
        GridTableView as GridTableView, GridTableWidget as GridTableWidget, LineTableView as LineTableView,
        LineTableWidget as LineTableWidget, RoundListView as RoundListView,
        RoundListWidget as RoundListWidget, RoundTableView as RoundTableView,
        RoundTableWidget as RoundTableWidget, TransparentRoundListView as TransparentRoundListView,
        TransparentRoundListWidget as TransparentRoundListWidget,
    )
    from .widgets.views_dialogs import (
        FlyoutDialog as FlyoutDialog, TopNavigationDialog as TopNavigationDialog,
    )
    from .widgets.views_filters import (
        ExclusiveLiteFilter as ExclusiveLiteFilter, MultiSelectionLiteFilter as MultiSelectionLiteFilter,
        OutlinedExclusiveLiteFilter as OutlinedExclusiveLiteFilter,
        OutlinedMultiSelectionLiteFilter as OutlinedMultiSelectionLiteFilter,
    )
    from .widgets.views_navigation import (
        FilledMSNavigationBar as FilledMSNavigationBar, FilledNavigationBar as FilledNavigationBar,
    )
    from .widgets.views_tabs import RoundTabBar as RoundTabBar, RoundTabWidget as RoundTabWidget
    from .widgets.views_windows import (
        FilledFluentWindow as FilledFluentWindow, FilledMSFluentWindow as FilledMSFluentWindow,
        FilledSplitFluentWindow as FilledSplitFluentWindow, FluentMainWindow as FluentMainWindow,
        GuideWindow as GuideWindow,
    )
    # isort: on

_LAZY_EXPORTS = _lazy.build_lazy_map(
    {},
    modules=("dialog_box", "layout", "settings", "widgets", "navigation", "date_time", "material"),
)
for _subpkg in (_dialog_box, _layout, _settings, _widgets, _navigation, _date_time):
    _exclude = _widgets._SUBPKG_ONLY_MODULES if _subpkg is _widgets else ()
    _lazy.extend_lazy_map(_LAZY_EXPORTS, _subpkg.__name__, _subpkg._LAZY_EXPORTS, exclude=_exclude)
del _subpkg, _exclude
_lazy.extend_lazy_map(_LAZY_EXPORTS, _widgets.__name__, _lazy.build_lazy_map(_widgets._COMPOSITE_EXPORTS))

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


_BASE_EXPORTS = tuple(_LAZY_EXPORTS)

__all__ = list(_BASE_EXPORTS)
if _has_optional_numpy():
    __all__.append('vispy')
    __all__.extend(_VISPY_EXPORTS)


def __getattr__(name: str):
    if name == 'vispy':
        return importlib.import_module('.vispy', __name__)
    if name in _VISPY_EXPORTS:
        vispy_mod = importlib.import_module('.vispy', __name__)
        return getattr(vispy_mod, name)
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS, extra=('vispy',) + _VISPY_EXPORTS)
