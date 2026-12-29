from typing import TYPE_CHECKING as _TYPE_CHECKING

from ... import _lazy_exports as _lazy

if _TYPE_CHECKING:
    # isort: off
    from .ai_cards import (
        ApprovalCard as ApprovalCard, ApprovalStatus as ApprovalStatus, CitationItem as CitationItem,
        CitationView as CitationView, SuggestionCard as SuggestionCard,
        SuggestionCardGroup as SuggestionCardGroup, SuggestionItem as SuggestionItem,
        SuggestionLayout as SuggestionLayout, ToolCallCard as ToolCallCard,
        ToolCallStatus as ToolCallStatus,
    )
    from .assistant_panel import (
        AssistantMessage as AssistantMessage, AssistantMessageRole as AssistantMessageRole,
        AssistantPanel as AssistantPanel, AssistantState as AssistantState,
    )
    from .button import (
        DropDownPushButton as DropDownPushButton, DropDownToolButton as DropDownToolButton,
        HyperlinkButton as HyperlinkButton, PillPushButton as PillPushButton,
        PillToolButton as PillToolButton, PrimaryDropDownPushButton as PrimaryDropDownPushButton,
        PrimaryDropDownToolButton as PrimaryDropDownToolButton, PrimaryPushButton as PrimaryPushButton,
        PrimarySplitPushButton as PrimarySplitPushButton, PrimarySplitToolButton as PrimarySplitToolButton,
        PrimaryToolButton as PrimaryToolButton, PushButton as PushButton, RadioButton as RadioButton,
        SplitPushButton as SplitPushButton, SplitToolButton as SplitToolButton,
        SplitWidgetBase as SplitWidgetBase, ToggleButton as ToggleButton,
        TogglePushButton as TogglePushButton, ToggleToolButton as ToggleToolButton,
        ToolButton as ToolButton, TransparentDropDownPushButton as TransparentDropDownPushButton,
        TransparentDropDownToolButton as TransparentDropDownToolButton,
        TransparentPushButton as TransparentPushButton,
        TransparentTogglePushButton as TransparentTogglePushButton,
        TransparentToggleToolButton as TransparentToggleToolButton,
        TransparentToolButton as TransparentToolButton,
    )
    from .card_widget import (
        CardGroupWidget as CardGroupWidget, CardWidget as CardWidget,
        ElevatedCardWidget as ElevatedCardWidget, GroupHeaderCardWidget as GroupHeaderCardWidget,
        HeaderCardWidget as HeaderCardWidget, SimpleCardWidget as SimpleCardWidget,
    )
    from .chat import (
        ChatBubble as ChatBubble, ChatConversationView as ChatConversationView,
        ChatMessageActionBar as ChatMessageActionBar, ChatMessageWidget as ChatMessageWidget,
        ChatRole as ChatRole, ChatTimestampLabel as ChatTimestampLabel, CodeBlock as CodeBlock,
        CodeBlockWidget as CodeBlockWidget,
    )
    from .chat_input import ChatInput as ChatInput, SendShortcutMode as SendShortcutMode
    from .check_box import CheckBox as CheckBox
    from .combo_box import ComboBox as ComboBox, EditableComboBox as EditableComboBox
    from .command_bar import (
        CommandBar as CommandBar, CommandBarView as CommandBarView, CommandButton as CommandButton,
        DockPosition as DockPosition, MovableCommandBar as MovableCommandBar,
        ResponsiveCommandBar as ResponsiveCommandBar, VerticalCommandBar as VerticalCommandBar,
    )
    from .command_manager import (
        CommandManager as CommandManager, CommandRegistration as CommandRegistration,
    )
    from .command_palette import CommandPalette as CommandPalette
    from .cycle_list_widget import CycleListWidget as CycleListWidget
    from .data_grid import (
        DataColumn as DataColumn, DataColumnType as DataColumnType,
        DataGridDateDelegate as DataGridDateDelegate, DataGridDelegateBase as DataGridDelegateBase,
        DataGridNumberDelegate as DataGridNumberDelegate, DataGridStatusDelegate as DataGridStatusDelegate,
        DataGridTextDelegate as DataGridTextDelegate, FluentDataGrid as FluentDataGrid,
        FluentDataGridModel as FluentDataGridModel, FluentDataGridProxyModel as FluentDataGridProxyModel,
    )
    from .diff_view import (
        DiffFile as DiffFile, DiffHunk as DiffHunk, DiffLine as DiffLine, DiffLineType as DiffLineType,
        DiffView as DiffView, DiffViewMode as DiffViewMode, parseUnifiedDiff as parseUnifiedDiff,
    )
    from .flip_view import (
        FlipImageDelegate as FlipImageDelegate, FlipView as FlipView,
        HorizontalFlipView as HorizontalFlipView, VerticalFlipView as VerticalFlipView,
    )
    from .fluent_form import (
        FluentForm as FluentForm, FormFieldSpec as FormFieldSpec, FormFieldType as FormFieldType,
    )
    from .flyout import (
        Flyout as Flyout, FlyoutAnimationManager as FlyoutAnimationManager,
        FlyoutAnimationType as FlyoutAnimationType, FlyoutView as FlyoutView,
        FlyoutViewBase as FlyoutViewBase,
    )
    from .icon_widget import IconWidget as IconWidget
    from .info_badge import (
        DotInfoBadge as DotInfoBadge, IconInfoBadge as IconInfoBadge, InfoBadge as InfoBadge,
        InfoBadgeManager as InfoBadgeManager, InfoBadgePosition as InfoBadgePosition,
        InfoLevel as InfoLevel,
    )
    from .info_bar import (
        InfoBar as InfoBar, InfoBarIcon as InfoBarIcon, InfoBarManager as InfoBarManager,
        InfoBarPosition as InfoBarPosition,
    )
    from .label import (
        AvatarWidget as AvatarWidget, BodyLabel as BodyLabel, CaptionLabel as CaptionLabel,
        DisplayLabel as DisplayLabel, FluentLabelBase as FluentLabelBase, HyperlinkLabel as HyperlinkLabel,
        ImageLabel as ImageLabel, LargeTitleLabel as LargeTitleLabel, PixmapLabel as PixmapLabel,
        StrongBodyLabel as StrongBodyLabel, SubtitleLabel as SubtitleLabel, TitleLabel as TitleLabel,
    )
    from .label_line_edit import LabelLineEdit as LabelLineEdit
    from .line_edit import (
        LineEdit as LineEdit, LineEditButton as LineEditButton, PasswordLineEdit as PasswordLineEdit,
        PlainTextEdit as PlainTextEdit, SearchLineEdit as SearchLineEdit, TextBrowser as TextBrowser,
        TextEdit as TextEdit,
    )
    from .list_view import (
        ListItemDelegate as ListItemDelegate, ListView as ListView, ListWidget as ListWidget,
    )
    from .menu import (
        CheckableMenu as CheckableMenu, CheckableSystemTrayMenu as CheckableSystemTrayMenu,
        DWMMenu as DWMMenu, IndicatorMenuItemDelegate as IndicatorMenuItemDelegate,
        LineEditMenu as LineEditMenu, MenuAnimationManager as MenuAnimationManager,
        MenuAnimationType as MenuAnimationType, MenuIndicatorType as MenuIndicatorType,
        MenuItemDelegate as MenuItemDelegate, RoundMenu as RoundMenu,
        ShortcutMenuItemDelegate as ShortcutMenuItemDelegate, SystemTrayMenu as SystemTrayMenu,
    )
    from .menu_bar import MenuBar as MenuBar, MenuBarItem as MenuBarItem
    from .model_combo_box import (
        EditableModelComboBox as EditableModelComboBox, ModelComboBox as ModelComboBox,
    )
    from .number_box import NumberBox as NumberBox
    from .path_picker import PathMode as PathMode, PathPicker as PathPicker
    from .pips_pager import (
        HorizontalPipsPager as HorizontalPipsPager, PipsPager as PipsPager,
        PipsScrollButtonDisplayMode as PipsScrollButtonDisplayMode, VerticalPipsPager as VerticalPipsPager,
    )
    from .progress_bar import (
        IndeterminateProgressBar as IndeterminateProgressBar, ProgressBar as ProgressBar,
    )
    from .progress_ring import (
        IndeterminateProgressRing as IndeterminateProgressRing, ProgressRing as ProgressRing,
    )
    from .property_grid import (
        PropertyGrid as PropertyGrid, PropertySpec as PropertySpec, PropertyType as PropertyType,
    )
    from .scroll_area import (
        ScrollArea as ScrollArea, SingleDirectionScrollArea as SingleDirectionScrollArea,
        SmoothScrollArea as SmoothScrollArea,
    )
    from .scroll_bar import (
        ScrollBar as ScrollBar, ScrollBarHandleDisplayMode as ScrollBarHandleDisplayMode,
        SmoothScrollBar as SmoothScrollBar, SmoothScrollDelegate as SmoothScrollDelegate,
    )
    from .separator import (
        HorizontalSeparator as HorizontalSeparator, VerticalSeparator as VerticalSeparator,
    )
    from .skeleton import Skeleton as Skeleton, SkeletonShape as SkeletonShape
    from .slider import (
        ClickableSlider as ClickableSlider, HollowHandleStyle as HollowHandleStyle, Slider as Slider,
        ToolTipSlider as ToolTipSlider,
    )
    from .spin_box import (
        CompactDateEdit as CompactDateEdit, CompactDateTimeEdit as CompactDateTimeEdit,
        CompactDoubleSpinBox as CompactDoubleSpinBox, CompactSpinBox as CompactSpinBox,
        CompactTimeEdit as CompactTimeEdit, DateEdit as DateEdit, DateTimeEdit as DateTimeEdit,
        DoubleSpinBox as DoubleSpinBox, SpinBox as SpinBox, TimeEdit as TimeEdit,
    )
    from .stacked_widget import (
        DrillInTransitionStackedWidget as DrillInTransitionStackedWidget,
        EntranceTransitionStackedWidget as EntranceTransitionStackedWidget,
        OpacityAniStackedWidget as OpacityAniStackedWidget, PopUpAniStackedWidget as PopUpAniStackedWidget,
        TransitionStackedWidget as TransitionStackedWidget,
    )
    from .state_tool_tip import StateToolTip as StateToolTip
    from .state_view import EmptyState as EmptyState, StateView as StateView, ViewState as ViewState
    from .status_badge import StatusBadge as StatusBadge, StatusLevel as StatusLevel
    from .status_bar import StatusBar as StatusBar
    from .switch_button import IndicatorPosition as IndicatorPosition, SwitchButton as SwitchButton
    from .tab_view import (
        TabBar as TabBar, TabCloseButtonDisplayMode as TabCloseButtonDisplayMode, TabItem as TabItem,
        TabWidget as TabWidget,
    )
    from .table_view import (
        SortableHeaderView as SortableHeaderView, SortableTableView as SortableTableView,
        SortableTableWidget as SortableTableWidget, TableItemDelegate as TableItemDelegate,
        TableView as TableView, TableWidget as TableWidget,
        create_file_sort_adapter as create_file_sort_adapter, get_file_sort_key as get_file_sort_key,
        make_table_sortable as make_table_sortable,
    )
    from .tag import Tag as Tag, TagVariant as TagVariant
    from .teaching_tip import (
        PopupTeachingTip as PopupTeachingTip, TeachingTip as TeachingTip,
        TeachingTipTailPosition as TeachingTipTailPosition, TeachingTipView as TeachingTipView,
    )
    from .tool_panel import MoreToolsButton as MoreToolsButton, VerticalToolPanel as VerticalToolPanel
    from .tool_tip import (
        ToolTip as ToolTip, ToolTipFilter as ToolTipFilter, ToolTipPosition as ToolTipPosition,
    )
    from .tree_view import (
        TreeItemDelegate as TreeItemDelegate, TreeView as TreeView, TreeWidget as TreeWidget,
    )
    from .unit_spin_box import UnitSpinBox as UnitSpinBox
    # isort: on

_EXPORTS = {
    ".button": (
        "DropDownPushButton", "DropDownToolButton", "PrimaryPushButton", "PushButton", "RadioButton",
        "HyperlinkButton", "ToolButton", "TransparentToolButton", "ToggleButton", "SplitWidgetBase",
        "SplitPushButton", "SplitToolButton", "PrimaryToolButton", "PrimarySplitPushButton",
        "PrimarySplitToolButton", "PrimaryDropDownPushButton", "PrimaryDropDownToolButton",
        "TogglePushButton", "ToggleToolButton", "TransparentPushButton", "TransparentTogglePushButton",
        "TransparentToggleToolButton", "TransparentDropDownPushButton", "TransparentDropDownToolButton",
        "PillPushButton", "PillToolButton",
    ),
    ".card_widget": ("CardWidget", "ElevatedCardWidget", "SimpleCardWidget", "HeaderCardWidget", "CardGroupWidget", "GroupHeaderCardWidget"),
    ".check_box": ("CheckBox",),
    ".combo_box": ("ComboBox", "EditableComboBox"),
    ".model_combo_box": ("ModelComboBox", "EditableModelComboBox"),
    ".command_bar": (
        "CommandBar", "CommandButton", "CommandBarView", "VerticalCommandBar",
        "ResponsiveCommandBar", "MovableCommandBar", "DockPosition",
    ),
    ".command_manager": ("CommandManager", "CommandRegistration"),
    ".command_palette": ("CommandPalette",),
    ".tool_panel": ("VerticalToolPanel", "MoreToolsButton"),
    ".flip_view": ("FlipView", "HorizontalFlipView", "VerticalFlipView", "FlipImageDelegate"),
    ".line_edit": ("LineEdit", "TextEdit", "PlainTextEdit", "LineEditButton", "SearchLineEdit", "PasswordLineEdit", "TextBrowser"),
    ".label_line_edit": ("LabelLineEdit",),
    ".icon_widget": ("IconWidget",),
    ".label": (
        "PixmapLabel", "CaptionLabel", "StrongBodyLabel", "BodyLabel", "SubtitleLabel", "TitleLabel",
        "LargeTitleLabel", "DisplayLabel", "FluentLabelBase", "ImageLabel", "AvatarWidget", "HyperlinkLabel",
    ),
    ".list_view": ("ListWidget", "ListView", "ListItemDelegate"),
    ".menu": (
        "DWMMenu", "LineEditMenu", "RoundMenu", "MenuAnimationManager", "MenuAnimationType", "IndicatorMenuItemDelegate",
        "MenuItemDelegate", "ShortcutMenuItemDelegate", "CheckableMenu", "MenuIndicatorType", "SystemTrayMenu",
        "CheckableSystemTrayMenu",
    ),
    ".menu_bar": ("MenuBar", "MenuBarItem"),
    ".info_bar": ("InfoBar", "InfoBarIcon", "InfoBarPosition", "InfoBarManager"),
    ".info_badge": ("InfoBadge", "InfoLevel", "DotInfoBadge", "IconInfoBadge", "InfoBadgePosition", "InfoBadgeManager"),
    ".scroll_area": ("SingleDirectionScrollArea", "SmoothScrollArea", "ScrollArea"),
    ".slider": ("Slider", "HollowHandleStyle", "ClickableSlider", "ToolTipSlider"),
    ".spin_box": (
        "SpinBox", "DoubleSpinBox", "DateEdit", "DateTimeEdit", "TimeEdit", "CompactSpinBox",
        "CompactDoubleSpinBox", "CompactDateEdit", "CompactDateTimeEdit", "CompactTimeEdit",
    ),
    ".stacked_widget": ("PopUpAniStackedWidget", "OpacityAniStackedWidget", "TransitionStackedWidget", "EntranceTransitionStackedWidget", "DrillInTransitionStackedWidget"),
    ".state_tool_tip": ("StateToolTip",),
    ".switch_button": ("SwitchButton", "IndicatorPosition"),
    ".table_view": (
        "TableView", "TableWidget", "TableItemDelegate", "SortableTableWidget", "SortableTableView",
        "SortableHeaderView", "make_table_sortable", "get_file_sort_key", "create_file_sort_adapter",
    ),
    ".tool_tip": ("ToolTip", "ToolTipFilter", "ToolTipPosition"),
    ".tree_view": ("TreeWidget", "TreeView", "TreeItemDelegate"),
    ".cycle_list_widget": ("CycleListWidget",),
    ".progress_bar": ("IndeterminateProgressBar", "ProgressBar"),
    ".progress_ring": ("ProgressRing", "IndeterminateProgressRing"),
    ".scroll_bar": ("ScrollBar", "SmoothScrollBar", "SmoothScrollDelegate", "ScrollBarHandleDisplayMode"),
    ".teaching_tip": ("TeachingTip", "TeachingTipTailPosition", "TeachingTipView", "PopupTeachingTip"),
    ".flyout": ("FlyoutView", "FlyoutViewBase", "Flyout", "FlyoutAnimationType", "FlyoutAnimationManager"),
    ".tab_view": ("TabBar", "TabItem", "TabCloseButtonDisplayMode", "TabWidget"),
    ".pips_pager": ("PipsPager", "VerticalPipsPager", "HorizontalPipsPager", "PipsScrollButtonDisplayMode"),
    ".separator": ("HorizontalSeparator", "VerticalSeparator"),
    ".chat": (
        "ChatRole", "CodeBlockWidget", "CodeBlock", "ChatTimestampLabel", "ChatBubble",
        "ChatMessageActionBar", "ChatMessageWidget", "ChatConversationView",
    ),
    ".chat_input": ("ChatInput", "SendShortcutMode"),
    ".diff_view": (
        "DiffView", "DiffViewMode", "DiffLineType", "DiffLine", "DiffHunk",
        "DiffFile", "parseUnifiedDiff",
    ),
    ".ai_cards": (
        "SuggestionCard", "SuggestionCardGroup", "SuggestionItem", "SuggestionLayout",
        "ToolCallCard", "ToolCallStatus",
        "ApprovalCard", "ApprovalStatus",
        "CitationView", "CitationItem",
    ),
    ".assistant_panel": (
        "AssistantPanel", "AssistantState", "AssistantMessageRole",
        "AssistantMessage",
    ),
    ".status_badge": ("StatusBadge", "StatusLevel"),
    ".tag": ("Tag", "TagVariant"),
    ".skeleton": ("Skeleton", "SkeletonShape"),
    ".status_bar": ("StatusBar",),
    ".state_view": ("StateView", "EmptyState", "ViewState"),
    ".number_box": ("NumberBox",),
    ".unit_spin_box": ("UnitSpinBox",),
    ".path_picker": ("PathPicker", "PathMode"),
    ".data_grid": (
        "FluentDataGrid", "FluentDataGridModel", "FluentDataGridProxyModel",
        "DataColumn", "DataColumnType", "DataGridDelegateBase",
        "DataGridTextDelegate", "DataGridNumberDelegate",
        "DataGridDateDelegate", "DataGridStatusDelegate",
    ),
    ".property_grid": ("PropertyGrid", "PropertySpec", "PropertyType"),
    ".fluent_form": ("FluentForm", "FormFieldSpec", "FormFieldType"),
}

# Composite controls exported at `qfluentwidgets.components` (and top-level),
# kept here as the single source of truth so module aliases cannot drift.
_COMPOSITE_EXPORTS = {
    ".feedback_cards": (
        "AccentCardWidget", "ArticleSkeleton", "CirclePersonaSkeleton",
        "ContentDashboardCardWidget", "DashboardCardWidget", "SquarePersonaSkeleton",
    ),
    ".feedback_color": (
        "ColorPaletteSettingCard", "ColorPickerSettingCard", "CustomColorPaletteSettingCard",
        "CustomColorPickerSettingCard", "CustomDropDownColorPalette", "CustomDropDownColorPicker",
        "FlowCircleColorPicker", "HorizontalCircleColorPicker", "VerticalCircleColorPicker",
    ),
    ".feedback_notification": (
        "IndeterminateProgressToast", "Pager", "ProgressInfoBar", "ProgressToast",
        "RoundProgressInfoBar", "SimpleToastView", "Toast",
    ),
    ".feedback_progress": (
        "FilledProgressBar", "IndeterminateProgressPushButton", "IndeterminateProgressRingDialog",
        "MultiSegmentProgressRing", "ProgressPushButton", "RadialGauge", "StepProgressBar",
    ),
    ".feedback_score": ("MultiScoreWidget", "SingleScoreWidget", "StarWidget"),
    ".inputs_buttons": (
        "FilledPushButton", "FilledToolButton", "GlassPushButton", "HyperlinkToolButton",
        "LuminaPushButton", "OutlinedPushButton", "OutlinedToolButton", "RoundPushButton",
        "RoundToolButton", "TextPushButton", "TextToolButton", "TransparentCircleToolButton",
    ),
    ".inputs_combos": (
        "FontComboBox", "MultiSelectionComboBox", "MultiSelectionTreeComboBox",
        "TransparentComboBox", "TreeComboBox",
    ),
    ".inputs_editors": (
        "CodeEdit", "OutlinedPlainTextEdit", "OutlinedTextBrowser", "OutlinedTextEdit",
        "PinBox", "TokenLineEdit",
    ),
    ".inputs_selection": ("Chip", "RangeSlider", "SubtitleCheckBox", "SubtitleRadioButton"),
    ".inputs_settings": ("MultiSelectionComboBoxSettingCard", "ShortcutSettingCard"),
    ".inputs_shortcuts": ("ShortcutDialog", "ShortcutPicker"),
    ".media_audio_waveform": ("AudiowaveformWidget",),
    ".media_calendar_pickers": ("CalendarTimePicker", "ProCalendarPicker", "RangeCalendarPicker"),
    ".media_carousel": ("HorizontalCarousel", "SqueezeCarousel", "VerticalCarousel"),
    ".media_drop_widgets": (
        "DropMultiFilesWidget", "DropMultiFoldersWidget", "DropSingleFileWidget", "DropSingleFolderWidget",
    ),
    ".media_image_tools": (
        "AvatarPicker", "ImageComparisonSlider", "ImageCropper",
        "ImageMagnifierWidget", "ImageWatermarkWidget", "TextWatermarkWidget",
    ),
    ".media_timeline": ("TimeLineCard", "TimeLineWidget"),
    ".media_waterfall_layout": ("WaterfallLayout",),
    ".views_containers": ("NoInternetStatusWidget", "ToolBox"),
    ".views_data": (
        "CategoryCardListView", "CategoryCardListWidget", "GridTableView", "GridTableWidget",
        "LineTableView", "LineTableWidget", "RoundListView", "RoundListWidget",
        "RoundTableView", "RoundTableWidget", "TransparentRoundListView", "TransparentRoundListWidget",
    ),
    ".views_dialogs": ("FlyoutDialog", "TopNavigationDialog"),
    ".views_filters": (
        "ExclusiveLiteFilter", "MultiSelectionLiteFilter",
        "OutlinedExclusiveLiteFilter", "OutlinedMultiSelectionLiteFilter",
    ),
    ".views_navigation": ("FilledMSNavigationBar", "FilledNavigationBar"),
    ".views_tabs": ("RoundTabBar", "RoundTabWidget"),
    ".views_windows": (
        "FilledFluentWindow", "FilledMSFluentWindow", "FilledSplitFluentWindow",
        "FluentMainWindow", "GuideWindow",
    ),
}

# Submodule names exposed on `widgets` for wildcard/dir parity but excluded from
# `components.__all__` (and top-level `qfluentwidgets.__all__`).
_SUBPKG_ONLY_MODULES = ("frameless_window",) + tuple(m[1:] for m in _COMPOSITE_EXPORTS)
_MODULE_EXPORTS = tuple(m[1:] for m in _EXPORTS) + ("acrylic_label",) + _SUBPKG_ONLY_MODULES
_LAZY_EXPORTS = _lazy.build_lazy_map(_EXPORTS, modules=_MODULE_EXPORTS)
__all__ = list(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__():
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
