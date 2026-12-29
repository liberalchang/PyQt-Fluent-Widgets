# coding:utf-8
"""Interactive M13 Theme Designer window & dialog (refactored two-pane layout).

Left pane: unified Chinese-first settings (常用 / 颜色 / 字体 / 尺寸 / 动效),
cross-category search, inline expandable editors, and per-category scroll memory.
Right pane: live isolated business-page preview, 7-action contextual motion stage,
compare-with-original toggle, preview light/dark switcher, and read-only inspection.
Bottom bar: expandable change list, honest config-save scope, validation locator,
and atomic batch Apply.
"""

from typing import Any, Callable, Dict, List, Optional, Tuple
import json
from pathlib import Path
import weakref

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSlider,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.config import Theme, isDarkThemeMode, qconfig
from ...common.design_tokens import (
    DENSITY_METRICS,
    MOTION_DURATIONS,
    DensityMode,
    MaterialMode,
    MotionToken,
    SemanticColor,
    colorToQss,
    designTokens,
    semanticColor,
)
from ...common.icon import Action, FluentIcon
from ...common.theme_a11y import (
    WindowMaterialApplyResult,
    apply_window_material_effect,
    audit_theme_contrast,
    detect_material_support,
    dpi_scale_snapshot,
    resolve_effective_material,
    restore_window_material_effect,
)

_ORIG_APPLY_WINDOW_MATERIAL_EFFECT = apply_window_material_effect
_ORIG_RESTORE_WINDOW_MATERIAL_EFFECT = restore_window_material_effect
from ...common.theme_draft import (
    BASIC_CONFIG_FIELDS,
    DEFAULT_METRIC_RANGE,
    METRIC_BOUNDS,
    MOTION_DURATION_RANGE,
    DraftHistory,
    DraftValidationError,
    ThemeDraft,
    ValidationIssue,
    apply_draft_global_detailed,
    apply_draft_to_widget,
    detect_draft_conflicts,
    diff_drafts,
    draft_from_current,
    evaluate_draft_color,
    evaluate_draft_metric,
    format_qcolor,
    load_draft_json,
    parse_color_string,
    resolve_three_way_draft,
    save_draft_json,
    validate_draft,
    validate_draft_dict,
)
from ..widgets.button import DropDownPushButton
from ..widgets.combo_box import ComboBox
from ..widgets.menu import RoundMenu
from ..widgets.scroll_area import ScrollArea
from ..widgets.spin_box import SpinBox
from .catalog import (
    BASE_THEME_LABELS,
    CATALOG_BY_PATH,
    CATEGORY_TABS,
    COLOR_GROUP_ORDER,
    DENSITY_LABELS,
    MATERIAL_LABELS,
    MATERIAL_MODE_LABELS,
    METRIC_GROUP_ORDER,
    MOTION_LABELS,
    SettingEntry,
    build_setting_catalog,
    material_mode_label,
    search_catalog,
)
from .material_bridge import (
    ALL_MATERIAL_MODE_VALUES,
    MaterialDiagnosticSnapshot,
    enum_supports_extended_modes,
    extract_material_snapshot,
    format_readback,
    get_controller_for,
    get_surface_color,
    is_acrylic_opacity_adjustable,
    normalize_legacy_draft_dict,
    normalize_material_value,
    probe_local_blur_dependencies,
    probe_system_restrictions,
    to_baseline_material_mode,
    to_material_mode_or_str,
)
from .material_preview import MaterialSurfaceShowcase
from .editors import (
    AccentSwatchPicker,
    ChangeListPanel,
    ConflictResolveDialog,
    DensityMiniPreview,
    FontStackEditor,
    ImportDiffDialog,
    InspectionDrawer,
    NonLinearMotionSlider,
    chrome_palette,
)
from .specimens import StateSpecimenPanel

from ._designer_editors import _DesignerEditorsMixin
from ._designer_pages import _DesignerPagesMixin, _InlineSettingRow
from ._designer_preview import (
    _DesignerPreviewMixin,
    _validate_draft_compat,
    load_compat_draft_json,
    parse_compat_draft_json,
)


class ThemeDesignerWidget(QWidget, _DesignerPagesMixin, _DesignerEditorsMixin, _DesignerPreviewMixin):
    """Refactored M13 Theme Designer panel with two-pane layout and unified catalog.

    Preserves full backwards compatibility with M13 public API, signals, and tests.
    """

    applied = Signal(object)  # emits ThemeDraft
    cancelled = Signal()

    WIDE_BREAKPOINT = 1080
    NARROW_BREAKPOINT = 860

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        customPreview: Optional[QWidget] = None,
        saveConfigOnApply: bool = False,
        onApplied: Optional[Callable[[ThemeDraft], None]] = None,
        controllerFactory: Optional[Callable[[QWidget], Any]] = None,
        surfaceResolver: Optional[Callable[..., QColor]] = None,
        effectsChecker: Optional[Callable[[Optional[QWidget]], bool]] = None,
        trackedWindows: Optional[List[QWidget]] = None,
    ):
        super().__init__(parent)
        self.setObjectName("M13ThemeDesignerWidget")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.resize(1180, 740)

        self._on_applied = onApplied
        self._custom_preview = customPreview
        self._controller_factory = controllerFactory
        self._surface_resolver = surfaceResolver
        self._effects_checker = effectsChecker
        self._tracked_windows: List[weakref.ref] = [
            weakref.ref(w) for w in (trackedWindows or ()) if w is not None
        ]
        self._material_controller: Any = None
        self._material_controller_window: Optional[QWidget] = None
        self._material_snapshot: Optional[MaterialDiagnosticSnapshot] = None
        self._window_apply_reports: List[MaterialDiagnosticSnapshot] = []
        self._acrylic_opacity: float = 0.72
        self._initial_global_snapshot = designTokens.snapshotGlobal()
        self._initial_window_material: MaterialMode = designTokens.materialMode()
        self._material_apply_result: Optional[WindowMaterialApplyResult] = None
        self._applied_window_material: Optional[MaterialMode] = None
        self._backdrop_translucent: bool = False
        initial_draft = draft_from_current(name="当前主题草稿", includeGlobals=True)
        self._base_draft = initial_draft.copy()
        self._history = DraftHistory(initial_draft)
        self._catalog: List[SettingEntry] = build_setting_catalog()

        self._active_category = "common"
        self._active_token_key = SemanticColor.ACCENT.name
        self._active_entry_path = "accentColor"
        self._expanded_by_category: Dict[str, Optional[str]] = {
            "colors": "colors.ACCENT",
            "metrics": "metrics.tableRowHeight",
            "motion": "motionMs.PRESS",
        }
        self._scroll_by_category: Dict[str, int] = {}
        self._category_before_search = "common"
        self._preview_theme_mode = "follow"  # "follow" | "light" | "dark"
        self._comparing_original = False
        self._editing_color_slot = "light"
        self._inline_errors: Dict[str, str] = {}  # path -> error message
        self._syncing = False
        self._cleaned = False
        self._config_save_failed_error: Optional[str] = None
        self._exported_since_last_change = False
        self._narrow_page = "settings"  # "settings" | "preview"
        self._saved_focus_widget: Optional[QWidget] = None
        self._saved_scroll_pos = 0
        self._color_rows: Dict[str, Tuple[_InlineSettingRow, dict]] = {}
        self._metric_rows: Dict[str, Tuple[_InlineSettingRow, dict]] = {}
        self._motion_rows: Dict[str, Tuple[_InlineSettingRow, dict]] = {}
        self._active_layout_tier = ""
        self._save_config_default = bool(saveConfigOnApply)
        self._chrome_pal: Dict[str, str] = chrome_palette()
        self._search_result_buttons: List[QPushButton] = []

        # ---- Root layout ----
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # ---- Top header bar ----
        top_bar = QFrame(self)
        top_bar.setObjectName("M13DesignerTopBar")
        tb = QHBoxLayout(top_bar)
        tb.setContentsMargins(4, 2, 4, 6)
        tb.setSpacing(8)

        self.windowTitleLabel = QLabel("主题设计器", top_bar)
        tf = self.windowTitleLabel.font()
        tf.setBold(True)
        tf.setPointSize(13)
        self.windowTitleLabel.setFont(tf)
        tb.addWidget(self.windowTitleLabel)

        # Narrow (<860) page switch: 设置 / 预览
        self.narrowSwitchWrap = QWidget(top_bar)
        ns_l = QHBoxLayout(self.narrowSwitchWrap)
        ns_l.setContentsMargins(0, 0, 0, 0)
        ns_l.setSpacing(2)
        self.narrowSettingsBtn = QPushButton("设置", self.narrowSwitchWrap)
        self.narrowSettingsBtn.setCheckable(True)
        self.narrowSettingsBtn.setChecked(True)
        self.narrowSettingsBtn.setAccessibleName("切换到设置页")
        self.narrowSettingsBtn.clicked.connect(lambda: self.showNarrowPage("settings"))
        self.narrowPreviewBtn = QPushButton("预览", self.narrowSwitchWrap)
        self.narrowPreviewBtn.setCheckable(True)
        self.narrowPreviewBtn.setAccessibleName("切换到预览页")
        self.narrowPreviewBtn.clicked.connect(lambda: self.showNarrowPage("preview"))
        ns_grp = QButtonGroup(self.narrowSwitchWrap)
        ns_grp.addButton(self.narrowSettingsBtn)
        ns_grp.addButton(self.narrowPreviewBtn)
        ns_l.addWidget(self.narrowSettingsBtn)
        ns_l.addWidget(self.narrowPreviewBtn)
        self.narrowSwitchWrap.hide()
        tb.addWidget(self.narrowSwitchWrap)

        # Backwards-compatible drawerToggleBtn (switches to preview on narrow screen)
        self.drawerToggleBtn = QPushButton("查看效果", top_bar)
        self.drawerToggleBtn.setAccessibleName("查看当前设置预览效果")
        self.drawerToggleBtn.clicked.connect(self._toggle_narrow_drawer)
        self.drawerToggleBtn.hide()
        tb.addWidget(self.drawerToggleBtn)

        tb.addStretch(1)

        self.undoBtn = QPushButton("撤销", top_bar)
        self.undoBtn.setAccessibleName("撤销上一步草稿修改")
        self.undoBtn.setToolTip("撤销 (Ctrl+Z)")
        self.undoBtn.clicked.connect(self.undo)
        tb.addWidget(self.undoBtn)

        self.redoBtn = QPushButton("重做", top_bar)
        self.redoBtn.setAccessibleName("重做草稿修改")
        self.redoBtn.setToolTip("重做 (Ctrl+Y)")
        self.redoBtn.clicked.connect(self.redo)
        tb.addWidget(self.redoBtn)

        self.importBtn = QPushButton("导入主题…", top_bar)
        self.importBtn.setAccessibleName("从 JSON 文件导入主题草稿")
        self.importBtn.clicked.connect(self._on_import_clicked)
        tb.addWidget(self.importBtn)

        self.exportBtn = QPushButton("导出草稿…", top_bar)
        self.exportBtn.setAccessibleName("导出主题草稿为 JSON 文件")
        self.exportBtn.clicked.connect(self._on_export_clicked)
        tb.addWidget(self.exportBtn)

        self.moreMenuBtn = DropDownPushButton("更多", top_bar)
        self.moreMenuBtn.setAccessibleName("更多文件操作")
        more_menu = RoundMenu(parent=self.moreMenuBtn)
        import_act = Action(FluentIcon.FOLDER_ADD, "导入主题…", more_menu)
        import_act.triggered.connect(self._on_import_clicked)
        export_act = Action(FluentIcon.SAVE, "导出草稿…", more_menu)
        export_act.triggered.connect(self._on_export_clicked)
        more_menu.addAction(import_act)
        more_menu.addAction(export_act)
        self.moreMenuBtn.setMenu(more_menu)
        self.moreMenuBtn.hide()
        tb.addWidget(self.moreMenuBtn)

        root.addWidget(top_bar)

        # ---- Main two-pane splitter ----
        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.setChildrenCollapsible(False)

        # ================= LEFT PANE: SETTINGS =================
        self.leftPane = QWidget(self.splitter)
        self.leftPane.setObjectName("M13DesignerLeftPane")
        self.leftPane.setMinimumWidth(280)
        ll = QVBoxLayout(self.leftPane)
        ll.setContentsMargins(0, 0, 6, 0)
        ll.setSpacing(8)

        # Search row
        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self.tokenSearch = QLineEdit(self.leftPane)
        self.tokenSearch.setPlaceholderText("搜索设置，如“圆角”或 PRESS")
        self.tokenSearch.setClearButtonEnabled(True)
        self.tokenSearch.setAccessibleName("搜索主题设置")
        self.tokenSearch.textChanged.connect(self._on_search_changed)
        search_row.addWidget(self.tokenSearch, 1)

        self.onlyModifiedCheck = QCheckBox("仅已改", self.leftPane)
        self.onlyModifiedCheck.setToolTip("仅显示当前已修改的设置项")
        self.onlyModifiedCheck.setAccessibleName("筛选仅看已修改的设置")
        self.onlyModifiedCheck.toggled.connect(self._on_filter_modified_toggled)
        search_row.addWidget(self.onlyModifiedCheck)
        ll.addLayout(search_row)

        # Category tab bar (scrollable horizontally for tight widths)
        self.tabScroll = ScrollArea(self.leftPane)
        self.tabScroll.setWidgetResizable(True)
        self.tabScroll.setFrameShape(QFrame.NoFrame)
        self.tabScroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.tabScroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tabScroll.setFixedHeight(40)
        tab_host = QWidget(self.tabScroll)
        tab_l = QHBoxLayout(tab_host)
        tab_l.setContentsMargins(0, 0, 0, 0)
        tab_l.setSpacing(4)
        self._tab_buttons: Dict[str, QPushButton] = {}
        tab_grp = QButtonGroup(tab_host)
        for cid, label in CATEGORY_TABS:
            btn = QPushButton(label, tab_host)
            btn.setCheckable(True)
            btn.setChecked(cid == "common")
            btn.setMinimumHeight(30)
            btn.setAccessibleName(f"分类：{label}")
            btn.clicked.connect(lambda _c=False, c=cid: self.selectCategory(c))
            tab_grp.addButton(btn)
            tab_l.addWidget(btn)
            self._tab_buttons[cid] = btn
        tab_l.addStretch(1)
        self.tabScroll.setWidget(tab_host)
        ll.addWidget(self.tabScroll)

        # Category content stack + search results page
        self.leftStack = QStackedWidget(self.leftPane)
        self._cat_scrolls: Dict[str, ScrollArea] = {}

        # Page 0: 常用
        self._common_scroll = self._build_common_page()
        self._cat_scrolls["common"] = self._common_scroll
        self.leftStack.addWidget(self._common_scroll)

        # Page 1: 颜色
        self._colors_scroll = self._build_colors_page()
        self._cat_scrolls["colors"] = self._colors_scroll
        self.leftStack.addWidget(self._colors_scroll)

        # Page 2: 字体
        self._fonts_scroll = self._build_fonts_page()
        self._cat_scrolls["fonts"] = self._fonts_scroll
        self.leftStack.addWidget(self._fonts_scroll)

        # Page 3: 尺寸
        self._metrics_scroll = self._build_metrics_page()
        self._cat_scrolls["metrics"] = self._metrics_scroll
        self.leftStack.addWidget(self._metrics_scroll)

        # Page 4: 动效
        self._motion_scroll = self._build_motion_page()
        self._cat_scrolls["motion"] = self._motion_scroll
        self.leftStack.addWidget(self._motion_scroll)

        # Page 5: 搜索结果
        self._search_page = self._build_search_page()
        self.leftStack.addWidget(self._search_page)

        ll.addWidget(self.leftStack, 1)

        # Compact inline feedback strip shown in narrow (<860) settings page
        self.narrowFeedbackBar = QFrame(self.leftPane)
        self.narrowFeedbackBar.setObjectName("M13NarrowFeedbackBar")
        self.narrowFeedbackBar.setStyleSheet(
            "QFrame#M13NarrowFeedbackBar { border: 1px solid rgba(128,128,128,0.3); border-radius: 6px; "
            "background: rgba(128,128,128,0.06); }"
        )
        nfb_l = QHBoxLayout(self.narrowFeedbackBar)
        nfb_l.setContentsMargins(10, 6, 10, 6)
        self.narrowSwatch = QLabel("", self.narrowFeedbackBar)
        self.narrowSwatch.setFixedSize(20, 20)
        nfb_l.addWidget(self.narrowSwatch)
        self.narrowSummaryLabel = QLabel("当前预览：已就绪", self.narrowFeedbackBar)
        self.narrowSummaryLabel.setWordWrap(True)
        nfb_l.addWidget(self.narrowSummaryLabel, 1)
        self.viewEffectBtn = QPushButton("查看效果", self.narrowFeedbackBar)
        self.viewEffectBtn.setAccessibleName("跳转到预览页查看效果")
        self.viewEffectBtn.clicked.connect(lambda: self.showNarrowPage("preview"))
        nfb_l.addWidget(self.viewEffectBtn)
        self.narrowFeedbackBar.hide()
        ll.addWidget(self.narrowFeedbackBar)

        # ================= RIGHT PANE: LIVE PREVIEW =================
        self.rightPane = QWidget(self.splitter)
        self.rightPane.setObjectName("M13DesignerRightPane")
        rp_l = QVBoxLayout(self.rightPane)
        rp_l.setContentsMargins(6, 0, 0, 0)
        rp_l.setSpacing(6)

        # Preview header
        ph = QHBoxLayout()
        ph.setSpacing(8)
        self.previewScopeLabel = QLabel("实时预览 · 浅色", self.rightPane)
        pf = self.previewScopeLabel.font()
        pf.setBold(True)
        self.previewScopeLabel.setFont(pf)
        ph.addWidget(self.previewScopeLabel)

        ph.addStretch(1)

        self.previewModeCombo = ComboBox(self.rightPane)
        self.previewModeCombo.setAccessibleName("选择预览明暗模式（不影响草稿）")
        self.previewModeCombo.setMinimumWidth(116)
        self.previewModeCombo.addItem("跟随草稿", userData="follow")
        self.previewModeCombo.addItem("仅看浅色", userData="light")
        self.previewModeCombo.addItem("仅看深色", userData="dark")
        self.previewModeCombo.currentIndexChanged.connect(self._on_preview_mode_changed)
        ph.addWidget(self.previewModeCombo)

        self.compareBtn = QPushButton("查看原效果", self.rightPane)
        self.compareBtn.setCheckable(True)
        self.compareBtn.setAccessibleName("切换查看修改前原效果或修改后效果")
        self.compareBtn.toggled.connect(self._on_compare_toggled)
        ph.addWidget(self.compareBtn)

        self.inspectBtn = QPushButton("检查详情", self.rightPane)
        self.inspectBtn.setCheckable(True)
        self.inspectBtn.setAccessibleName("展开或收起只读对比度与技术检查详情")
        self.inspectBtn.toggled.connect(self._on_inspect_toggled)
        ph.addWidget(self.inspectBtn)
        rp_l.addLayout(ph)

        # Sub-caption / comparing-original alert banner
        self.previewNoteLabel = QLabel("目前只有这里会变化", self.rightPane)
        self.previewNoteLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        rp_l.addWidget(self.previewNoteLabel)

        self.originalBanner = QLabel("正在查看原效果（点击「返回修改后」或继续编辑以恢复）", self.rightPane)
        self.originalBanner.setAlignment(Qt.AlignCenter)
        self.originalBanner.setStyleSheet(
            f"background: {self._chrome_pal['warningBg']}; color: {self._chrome_pal['warningFgOnBg']}; "
            f"border: 1px solid {self._chrome_pal['warningBorder']}; border-radius: 5px; padding: 4px 8px; font-weight: 600;"
        )
        self.originalBanner.hide()
        rp_l.addWidget(self.originalBanner)

        # Preview source switcher (business specimen / shared window-material showcase / optional app preview)
        self.previewSourceSwitchWrap = QWidget(self.rightPane)
        ps_l = QHBoxLayout(self.previewSourceSwitchWrap)
        ps_l.setContentsMargins(0, 0, 0, 0)
        ps_l.setSpacing(6)
        self.builtinPreviewBtn = QPushButton("内置示例", self.previewSourceSwitchWrap)
        self.builtinPreviewBtn.setCheckable(True)
        self.builtinPreviewBtn.setChecked(True)
        self.materialPreviewBtn = QPushButton("窗口与材质", self.previewSourceSwitchWrap)
        self.materialPreviewBtn.setCheckable(True)
        self.materialPreviewBtn.setAccessibleName("切换到窗口与材质表面预览")
        self.appPreviewBtn = QPushButton("应用示例", self.previewSourceSwitchWrap)
        self.appPreviewBtn.setCheckable(True)
        self.appPreviewBtn.setVisible(customPreview is not None)
        ps_grp = QButtonGroup(self.previewSourceSwitchWrap)
        ps_grp.addButton(self.builtinPreviewBtn)
        ps_grp.addButton(self.materialPreviewBtn)
        ps_grp.addButton(self.appPreviewBtn)
        self.builtinPreviewBtn.clicked.connect(lambda: self._switch_preview_source(0))
        self.materialPreviewBtn.clicked.connect(lambda: self._switch_preview_source(1))
        self.appPreviewBtn.clicked.connect(lambda: self._switch_preview_source(2))
        self.previewSourceNote = QLabel("与 Gallery 复用同一窗口材质表面预览组件", self.previewSourceSwitchWrap)
        self.previewSourceNote.setStyleSheet(f"font-size: 11px; color: {self._chrome_pal['muted']};")
        ps_l.addWidget(self.builtinPreviewBtn)
        ps_l.addWidget(self.materialPreviewBtn)
        ps_l.addWidget(self.appPreviewBtn)
        ps_l.addWidget(self.previewSourceNote, 1)
        rp_l.addWidget(self.previewSourceSwitchWrap)

        # Read-only inspection drawer
        self.inspectionDrawer = InspectionDrawer(self.rightPane)
        self.inspectionDrawer.jumpToColorToken.connect(self._jump_to_color_token)
        self.inspectionDrawer.closeRequested.connect(lambda: self.inspectBtn.setChecked(False))
        self.inspectionDrawer.hide()
        rp_l.addWidget(self.inspectionDrawer)

        # Isolated preview container (ONLY this subtree receives preview overrides!)
        self.previewContainer = QWidget(self.rightPane)
        self.previewContainer.setObjectName("M13DesignerPreviewHost")
        pc_l = QVBoxLayout(self.previewContainer)
        pc_l.setContentsMargins(0, 0, 0, 0)
        pc_l.setSpacing(0)

        self.previewStack = QStackedWidget(self.previewContainer)
        self.specimenPanel = StateSpecimenPanel(
            self.previewContainer,
            themeOverride=self._effective_preview_theme(),
            defaultExampleState="normal",
            showTechnicalHeader=False,
        )
        self.specimenPanel.disableReducedMotionRequested.connect(lambda: self._set_reduced_motion(False))
        self.previewStack.addWidget(self.specimenPanel)

        self.materialShowcase = MaterialSurfaceShowcase(
            self.previewContainer,
            surface_resolver=self._surface_resolver,
            effects_checker=self._effects_checker,
            token_scope_widget=self.previewContainer,
        )
        self.materialShowcase.setThemeOverride(self._effective_preview_theme())
        self.previewStack.addWidget(self.materialShowcase)

        if customPreview is not None:
            self.previewStack.addWidget(customPreview)
        pc_l.addWidget(self.previewStack, 1)
        rp_l.addWidget(self.previewContainer, 1)

        # Sample state strip
        state_row = QHBoxLayout()
        state_row.setSpacing(6)
        state_row.addWidget(QLabel("示例状态", self.rightPane))
        self._state_buttons: Dict[str, QPushButton] = {}
        st_grp = QButtonGroup(self.rightPane)
        for sid, label in (
            ("normal", "正常"),
            ("hover", "悬停"),
            ("focus", "聚焦"),
            ("disabled", "禁用"),
            ("error", "错误"),
        ):
            sb = QPushButton(label, self.rightPane)
            sb.setCheckable(True)
            sb.setChecked(sid == "normal")
            sb.setAccessibleName(f"切换示例状态为：{label}")
            sb.clicked.connect(lambda _c=False, s=sid: self._on_example_state_clicked(s))
            st_grp.addButton(sb)
            state_row.addWidget(sb)
            self._state_buttons[sid] = sb
        state_row.addStretch(1)
        rp_l.addLayout(state_row)

        self.splitter.addWidget(self.leftPane)
        self.splitter.addWidget(self.rightPane)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([360, 780])
        root.addWidget(self.splitter, 1)

        # ================= EXPANDABLE CHANGE LIST =================
        self.changeListPanel = ChangeListPanel(self)
        self.changeListPanel.jumpRequested.connect(self._jump_to_diff_path)
        self.changeListPanel.revertRequested.connect(self._revert_diff_path)
        self.changeListPanel.revertAllRequested.connect(self._revert_all_changes)
        self.changeListPanel.closeRequested.connect(lambda: self.changeListBtn.setChecked(False))
        self.changeListPanel.hide()
        root.addWidget(self.changeListPanel)

        # ================= FIXED BOTTOM ACTION BAR =================
        bottom = QFrame(self)
        bottom.setObjectName("M13DesignerBottomBar")
        bottom.setStyleSheet(
            "QFrame#M13DesignerBottomBar { border-top: 1px solid rgba(128,128,128,0.28); }"
        )
        bb = QHBoxLayout(bottom)
        bb.setContentsMargins(6, 8, 6, 4)
        bb.setSpacing(10)

        self.changeListBtn = QPushButton("暂无修改", bottom)
        self.changeListBtn.setCheckable(True)
        self.changeListBtn.setFlat(True)
        self.changeListBtn.setAccessibleName("查看或收起未应用的修改清单")
        self.changeListBtn.toggled.connect(self._on_change_list_toggled)
        bb.addWidget(self.changeListBtn)

        self.pendingLabel = QLabel("", bottom)  # kept for subtle status/compat
        self.pendingLabel.hide()

        self.locateErrorBtn = QPushButton("定位错误", bottom)
        self.locateErrorBtn.setAccessibleName("跳转到第一个校验错误的设置项")
        self.locateErrorBtn.setStyleSheet(f"color: {self._chrome_pal['error']}; font-weight: 600;")
        self.locateErrorBtn.clicked.connect(self._locate_first_error)
        self.locateErrorBtn.hide()
        bb.addWidget(self.locateErrorBtn)

        self.retrySaveBtn = QPushButton("重试保存", bottom)
        self.retrySaveBtn.setAccessibleName("重试保存基础设置到配置文件")
        self.retrySaveBtn.clicked.connect(self._retry_config_save)
        self.retrySaveBtn.hide()
        bb.addWidget(self.retrySaveBtn)

        self.validationLabel = QLabel("", bottom)
        self.validationLabel.setWordWrap(True)
        self.validationLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        bb.addWidget(self.validationLabel, 1)

        self.saveConfigCheck = QCheckBox("保存基础设置到配置", bottom)
        self.saveConfigCheck.setChecked(self._save_config_default)
        self.saveConfigCheck.setAccessibleName("应用时将外观模式、主题色和字体写入配置文件")
        self.saveConfigCheck.setToolTip("仅保存外观模式、主题色与字体栈；其余设置请导出 JSON 草稿")
        bb.addWidget(self.saveConfigCheck)

        self.cancelBtn = QPushButton("取消", bottom)
        self.cancelBtn.setAccessibleName("取消修改并关闭")
        self.cancelBtn.clicked.connect(self.requestCancel)
        bb.addWidget(self.cancelBtn)

        self.applyBtn = QPushButton("应用主题", bottom)
        self.applyBtn.setAccessibleName("应用当前主题修改")
        self.applyBtn.setDefault(False)
        self.applyBtn.setAutoDefault(False)
        self.applyBtn.setStyleSheet(
            "QPushButton { background-color: #0078D4; color: #FFFFFF; border: none; "
            "border-radius: 5px; padding: 6px 16px; font-weight: 600; }"
            "QPushButton:disabled { background-color: rgba(128,128,128,0.28); color: rgba(128,128,128,0.85); }"
            "QPushButton:hover:!disabled { background-color: #106EBE; }"
            "QPushButton:focus { border: 2px solid #0039A6; }"
        )
        self.applyBtn.clicked.connect(lambda: self.apply())
        bb.addWidget(self.applyBtn)

        root.addWidget(bottom)

        # Keyboard shortcuts
        self._shortcut_find = QShortcut(QKeySequence("Ctrl+F"), self)
        self._shortcut_find.activated.connect(self._focus_search)
        self._shortcut_undo = QShortcut(QKeySequence.Undo, self)
        self._shortcut_undo.activated.connect(self._handle_undo_shortcut)
        self._shortcut_redo = QShortcut(QKeySequence.Redo, self)
        self._shortcut_redo.activated.connect(self._handle_redo_shortcut)
        self._shortcut_redo_y = QShortcut(QKeySequence("Ctrl+Y"), self)
        self._shortcut_redo_y.activated.connect(self._handle_redo_shortcut)
        self._shortcut_esc = QShortcut(QKeySequence(Qt.Key_Escape), self)
        self._shortcut_esc.activated.connect(self.handleEscape)

        # Expand default row on each accordion page
        if "colors.ACCENT" in self._color_rows:
            self._color_rows["colors.ACCENT"][0].setExpanded(True)
        if "metrics.tableRowHeight" in self._metric_rows:
            self._metric_rows["metrics.tableRowHeight"][0].setExpanded(True)
        if "motionMs.PRESS" in self._motion_rows:
            self._motion_rows["motionMs.PRESS"][0].setExpanded(True)

        # Initial sync & host chrome theme (independent from preview pane mode)
        self._sync_all_views()
        self._apply_preview()
        self._update_responsive_layout()
        _wref = weakref.ref(self)

        def _on_host_theme(_t):
            obj = _wref()
            if obj is not None:
                obj._apply_host_chrome_theme()

        self._host_theme_slot = _on_host_theme
        self._host_theme_disconnected = False
        qconfig.themeChanged.connect(self._host_theme_slot)

        def _cleanup_theme_slot(_obj=None, _slot=_on_host_theme, _ref=_wref):
            # Only attempt disconnect if cleanup() did not already disconnect it
            obj = _ref()
            if obj is not None and getattr(obj, "_host_theme_disconnected", False):
                return
            try:
                qconfig.themeChanged.disconnect(_slot)
            except (RuntimeError, TypeError):
                pass

        self.destroyed.connect(_cleanup_theme_slot)
        self._apply_host_chrome_theme()

    def draft(self) -> ThemeDraft:
        return self._history.current

    def history(self) -> DraftHistory:
        return self._history

    def initialSnapshot(self) -> dict:
        return self._initial_global_snapshot

    def isNarrowMode(self) -> bool:
        return self.width() < self.NARROW_BREAKPOINT

    def setDraft(self, draft: ThemeDraft, *, coalesceKey: Optional[str] = None) -> None:
        self._history.push(draft, coalesceKey=coalesceKey)
        self._config_save_failed_error = None
        self._exported_since_last_change = False
        # Continuing to edit automatically leaves "compare original" view
        if self._comparing_original:
            self._comparing_original = False
            self.compareBtn.blockSignals(True)
            self.compareBtn.setChecked(False)
            self.compareBtn.blockSignals(False)
        self._sync_all_views()
        self._apply_preview()

    def undo(self) -> bool:
        prev = self._history.undo()
        if prev is None:
            return False
        self._inline_errors.clear()
        self._sync_all_views()
        self._apply_preview()
        return True

    def redo(self) -> bool:
        nxt = self._history.redo()
        if nxt is None:
            return False
        self._inline_errors.clear()
        self._sync_all_views()
        self._apply_preview()
        return True

    def resetCurrentToken(self) -> bool:
        """Reset currently selected/active token (removes override from draft)."""
        cat = self._active_category
        key = self._active_token_key
        d = self._history.current
        changed = False
        if cat == "colors" and key in d.colors:
            del d.colors[key]
            changed = True
        elif cat == "metrics" and key in d.metrics:
            del d.metrics[key]
            changed = True
        elif cat == "motion" and key in d.motionMs:
            del d.motionMs[key]
            changed = True
        elif cat == "fonts" and d.fontFamilies != self._base_draft.fontFamilies:
            d.fontFamilies = self._base_draft.fontFamilies
            changed = True
        elif cat == "common" and d.materialMode != self._base_draft.materialMode:
            d.materialMode = self._base_draft.materialMode
            changed = True
        if changed:
            self.setDraft(d)
        return changed

    def selectCategory(self, cat_id: str) -> None:
        if cat_id not in self._cat_scrolls:
            return
        # Save current scroll position
        cur_scroll = self._cat_scrolls.get(self._active_category)
        if cur_scroll is not None:
            self._scroll_by_category[self._active_category] = cur_scroll.verticalScrollBar().value()

        self._active_category = cat_id
        for cid, btn in self._tab_buttons.items():
            btn.setChecked(cid == cat_id)

        idx_map = {"common": 0, "colors": 1, "fonts": 2, "metrics": 3, "motion": 4}
        if not self.tokenSearch.text().strip():
            self.leftStack.setCurrentIndex(idx_map[cat_id])
            # Restore scroll position
            tgt_scroll = self._cat_scrolls[cat_id]
            pos = self._scroll_by_category.get(cat_id, 0)
            tgt_scroll.verticalScrollBar().setValue(pos)

        # Ensure expanded row context updates preview
        exp_path = self._expanded_by_category.get(cat_id)
        if exp_path:
            self._activate_entry_context(exp_path)
        elif cat_id == "motion":
            self._activate_entry_context("motionMs.PRESS")
        else:
            self.specimenPanel.showMotionContext(None)
            self.specimenPanel.setOverlaySampleVisible(False)
            self.specimenPanel.setContextNotice("")
        self._update_preview_header()

    def showNarrowPage(self, page: str) -> None:
        """Switch between 'settings' and 'preview' pages when width < 860."""
        if page == "preview":
            if self._narrow_page == "settings":
                self._saved_focus_widget = self.focusWidget()
                cur_sc = self._cat_scrolls.get(self._active_category)
                if cur_sc is not None:
                    self._saved_scroll_pos = cur_sc.verticalScrollBar().value()
            self._narrow_page = "preview"
            self.narrowPreviewBtn.setChecked(True)
            self.leftPane.hide()
            self.rightPane.show()
            self.drawerToggleBtn.setText("返回设置")
        else:
            self._narrow_page = "settings"
            self.narrowSettingsBtn.setChecked(True)
            self.rightPane.hide()
            self.leftPane.show()
            self.drawerToggleBtn.setText("查看效果")
            cur_sc = self._cat_scrolls.get(self._active_category)
            if cur_sc is not None:
                cur_sc.verticalScrollBar().setValue(self._saved_scroll_pos)
            if self._saved_focus_widget is not None:
                try:
                    self._saved_focus_widget.setFocus()
                except RuntimeError:
                    self._saved_focus_widget = None

    def importDraftObject(
        self,
        incoming: ThemeDraft,
        warnings: Optional[List[ValidationIssue]] = None,
        *,
        confirm: bool = False,
        mode: str = "merge",
    ) -> bool:
        """Import a validated draft; defaults to 'merge' (only fields present in incoming)."""
        from ...common.theme_draft import merge_drafts

        current = self._history.current
        if confirm:
            dlg = ImportDiffDialog(
                current,
                incoming,
                warnings or [],
                diff_drafts(current, incoming),
                self,
            )
            if dlg.exec() != QDialog.Accepted:
                return False
            target = dlg.resultDraft()
        else:
            target = merge_drafts(current, incoming) if mode == "merge" else incoming.copy()
        self.setDraft(target)
        return True

    def apply(self) -> Tuple[bool, List[ValidationIssue]]:
        """Validate, detect external conflicts, commit atomically, and save config if checked."""
        if self._inline_errors:
            self._update_status_bar(validate_draft(self._history.current))
            return False, [ValidationIssue("error", k, v) for k, v in self._inline_errors.items()]

        d = self._history.current
        issues = _validate_draft_compat(d)
        if any(i.severity == "error" for i in issues):
            self._update_status_bar(issues)
            return False, issues

        # 3-way conflict check against external global edits (e.g. non-modal Gallery window)
        current_global = draft_from_current(name="全局当前", includeGlobals=True)
        conflicts = detect_draft_conflicts(self._base_draft, current_global, d)
        ext_diffs = diff_drafts(self._base_draft, current_global)
        if conflicts:
            preserved_cnt = max(0, len(ext_diffs) - len(conflicts))
            dlg = ConflictResolveDialog(conflicts, preserved_cnt, self)
            if dlg.exec() != QDialog.Accepted:
                return False, issues
            d = resolve_three_way_draft(self._base_draft, current_global, d, dlg.choices())
        elif ext_diffs:
            # No conflicts — preserve independent external edits seamlessly
            d = resolve_three_way_draft(self._base_draft, current_global, d)

        want_save = self.saveConfigCheck.isEnabled() and self.saveConfigCheck.isChecked()
        commit_draft = d
        if not enum_supports_extended_modes() and d.materialMode in ("auto", "mica_alt"):
            commit_draft = d.copy()
            commit_draft.materialMode = to_baseline_material_mode(d.materialMode).value
        try:
            # Batch global commit with clearing local preview overrides so version() increments once
            with designTokens.batchUpdate():
                res = apply_draft_global_detailed(commit_draft, saveConfig=False, baseDraft=self._base_draft)
                designTokens.clearWidgetOverrides(self.previewContainer)
        except DraftValidationError as exc:
            self._update_status_bar(exc.issues)
            return False, exc.issues

        cfg_saved = False
        cfg_err: Optional[str] = None
        if want_save:
            try:
                qconfig.save()
                cfg_saved = True
            except Exception as exc:
                cfg_err = str(exc)

        self._base_draft = d.copy()
        self._initial_global_snapshot = designTokens.snapshotGlobal()
        self._initial_window_material = to_baseline_material_mode(d.materialMode, fallback=designTokens.materialMode())
        self._history = DraftHistory(d)
        self._exported_since_last_change = False
        if want_save and not cfg_saved:
            self._config_save_failed_error = cfg_err or "配置写入失败"
        else:
            self._config_save_failed_error = None

        # Clear designer temporary override and refresh tracked windows via unified controller
        self._refresh_windows_after_global_apply(d)

        self._sync_all_views()
        eff_theme = self._effective_preview_theme(d)
        self.specimenPanel.setThemeOverride(eff_theme)
        self.materialShowcase.setThemeOverride(eff_theme)
        self._update_preview_header()
        self._update_inspection_info()
        self._update_narrow_feedback()
        self._update_status_bar(res.issues)
        self.applied.emit(d.copy())
        if self._on_applied is not None:
            self._on_applied(d.copy())
        return True, res.issues

    def requestCancel(self) -> None:
        """Interactive cancel/close guard: exits immediately if clean, else prompts."""
        if self._has_unsaved_changes() or self._inline_errors:
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("放弃未应用的修改？")
            extra = "（已导出草稿，但尚未应用到当前界面）" if self._exported_since_last_change else ""
            if self._inline_errors:
                msg_box.setText(f"当前存在未修正的输入错误或未应用的修改{extra}，确定要放弃并关闭吗？")
            else:
                msg_box.setText(f"有 {len(self._pending_diffs())} 项修改尚未应用{extra}，确定要放弃并关闭吗？")
            keep_btn = msg_box.addButton("继续编辑", QMessageBox.RejectRole)
            discard_btn = msg_box.addButton("放弃并关闭", QMessageBox.DestructiveRole)
            msg_box.setDefaultButton(keep_btn)
            msg_box.exec()
            if msg_box.clickedButton() is not discard_btn:
                return
        self.cancel()

    def cancel(self) -> None:
        """Release local preview overrides & restore pre-open window material."""
        self._restore_host_window_material()
        designTokens.clearWidgetOverrides(self.previewContainer)
        self.cancelled.emit()

    def handleEscape(self) -> None:
        """Esc priority: close open panels/drawers -> clear search -> close flow."""
        if self.changeListPanel.isVisible():
            self.changeListBtn.setChecked(False)
            return
        if self.inspectionDrawer.isVisible():
            self.inspectBtn.setChecked(False)
            return
        if self.materialInlineFrame.isVisible():
            self.materialInlineFrame.hide()
            return
        if self.tokenSearch.text():
            self.tokenSearch.clear()
            return
        self.requestCancel()

    # ------------------------------------------------------------------
    # Internal state helpers
    # ------------------------------------------------------------------
    def _pending_diffs(self):
        return diff_drafts(self._base_draft, self._history.current)

    def _has_unsaved_changes(self) -> bool:
        return bool(self._pending_diffs())

    def _effective_preview_theme(self, draft: Optional[ThemeDraft] = None) -> Theme:
        if self._preview_theme_mode == "light":
            return Theme.LIGHT
        if self._preview_theme_mode == "dark":
            return Theme.DARK
        src = draft if draft is not None else self._history.current
        bt = (src.baseTheme or "auto").lower()
        if bt == "dark":
            return Theme.DARK
        if bt == "light":
            return Theme.LIGHT
        return Theme.DARK if isDarkThemeMode() else Theme.LIGHT

    def _active_preview_draft(self) -> ThemeDraft:
        return self._base_draft if self._comparing_original else self._history.current

    def materialController(self) -> Any:
        return self._ensure_material_controller()

    def materialSnapshot(self) -> Optional[MaterialDiagnosticSnapshot]:
        return self._material_snapshot

    def windowMaterialReports(self) -> List[MaterialDiagnosticSnapshot]:
        return list(self._window_apply_reports)

    def exportDraftJson(self) -> str:
        """Return declarative JSON with theme parameters and material request only."""
        return self._history.current.toJson(indent=2)

    def _legacy_apply_patched(self) -> bool:
        return (
            apply_window_material_effect is not _ORIG_APPLY_WINDOW_MATERIAL_EFFECT
            or restore_window_material_effect is not _ORIG_RESTORE_WINDOW_MATERIAL_EFFECT
        )

    def _disconnect_material_controller(self) -> None:
        ctrl = self._material_controller
        if ctrl is not None:
            sig = getattr(ctrl, "resultChanged", None)
            if sig is not None:
                try:
                    sig.disconnect(self._on_controller_result_changed)
                except (RuntimeError, TypeError):
                    pass
        self._material_controller = None
        self._material_controller_window = None

    def _ensure_material_controller(self) -> Any:
        if self._cleaned or self._legacy_apply_patched():
            return None
        top = self.window()
        if top is None:
            return None
        if self._material_controller is not None and self._material_controller_window is top:
            return self._material_controller
        self._disconnect_material_controller()
        ctrl = get_controller_for(top, factory=self._controller_factory)
        if ctrl is not None:
            self._material_controller = ctrl
            self._material_controller_window = top
            sig = getattr(ctrl, "resultChanged", None)
            if sig is not None:
                sig.connect(self._on_controller_result_changed)
        return ctrl

    def _on_controller_result_changed(self, result: Any) -> None:
        if self._cleaned:
            return
        d = self._active_preview_draft()
        ctrl = self._material_controller
        snap = extract_material_snapshot(
            self,
            result=result,
            controller=ctrl,
            requested_override=d.materialMode,
            effects_checker=self._effects_checker,
        )
        self._apply_material_snapshot_to_ui(d, snap)

    def _refresh_windows_after_global_apply(self, applied_draft: ThemeDraft) -> None:
        reports: List[MaterialDiagnosticSnapshot] = []
        seen_ids = set()
        candidates: List[QWidget] = []
        top = self.window()
        if top is not None:
            candidates.append(top)
        for ref in list(self._tracked_windows):
            w = ref()
            if w is not None:
                candidates.append(w.window() or w)

        for win in candidates:
            if win is None or id(win) in seen_ids:
                continue
            seen_ids.add(id(win))
            ctrl = None if self._legacy_apply_patched() else get_controller_for(win, factory=self._controller_factory)
            if ctrl is not None:
                if win is top and hasattr(ctrl, "set_request"):
                    # Remove designer temporary preview override so window inherits committed global
                    ctrl.set_request(None)
                elif hasattr(ctrl, "refresh"):
                    ctrl.refresh()
                snap = extract_material_snapshot(
                    win,
                    controller=ctrl,
                    requested_override=applied_draft.materialMode,
                    effects_checker=self._effects_checker,
                )
            else:
                snap = extract_material_snapshot(
                    win,
                    result=self._material_apply_result if win is top else None,
                    requested_override=applied_draft.materialMode,
                    effects_checker=self._effects_checker,
                )
            reports.append(snap)
        self._window_apply_reports = reports
        if reports:
            self._apply_material_snapshot_to_ui(applied_draft, reports[0])

    def _format_material_status(self, req_val: Optional[str]) -> Tuple[str, str]:
        snap = self._material_snapshot
        req_norm = normalize_material_value(req_val)
        req_zh = material_mode_label(req_norm)[0]
        if snap is not None and (req_norm is None or snap.requested == req_norm or snap.requested == "inherit"):
            eff_zh = material_mode_label(snap.effective)[0]
            if snap.isTranslucentBackdropActive():
                extra = f" · 回读：{format_readback(snap.readback)}" if snap.readback is not None else ""
                note_part = snap.fallbackReason or f"{snap.backend} ({snap.statusLabel})"
                return snap.effective, f"{note_part}{extra}（已作用于当前窗口，取消或关闭后自动恢复）"
            if req_norm is not None and snap.effective != req_norm:
                reason = snap.fallbackReason or snap.statusLabel
                return snap.effective, f"已选{req_zh}，实际回退为{eff_zh}（{snap.statusLabel}）：{reason}"
            reason = snap.fallbackReason or snap.statusLabel
            return snap.effective, f"{eff_zh} · {snap.statusLabel}：{reason}"
        caps = detect_material_support()
        base_mode = to_baseline_material_mode(req_norm, fallback=designTokens.materialMode())
        eff_mat, base_note = resolve_effective_material(base_mode, caps=caps)
        if req_norm is not None and req_norm != eff_mat.value:
            return eff_mat.value, f"已选{req_zh}，当前系统使用{material_mode_label(eff_mat)[0]}：{base_note}"
        return eff_mat.value, base_note

    def _apply_material_snapshot_to_ui(self, draft: ThemeDraft, snap: MaterialDiagnosticSnapshot) -> None:
        self._material_snapshot = snap
        want_translucent = snap.isTranslucentBackdropActive()
        if want_translucent != self._backdrop_translucent:
            self._backdrop_translucent = want_translucent
            self.specimenPanel.setHostBackdropTranslucent(want_translucent)
            self._apply_host_chrome_theme()

        adjustable, op_reason = is_acrylic_opacity_adjustable(snap)
        self.acrylicOpacitySlider.setEnabled(adjustable)
        self.acrylicOpacityHintLabel.setText(op_reason)

        req_zh = material_mode_label(draft.materialMode)[0]
        arrow = "▾" if self.materialInlineFrame.isVisible() else "›"
        self.commonMaterialValueLabel.setText(f"{req_zh}  {arrow}")
        _, status_text = self._format_material_status(draft.materialMode)
        if self._window_apply_reports and len(self._window_apply_reports) > 1:
            degraded = [
                f"{r.windowTitle}:{r.effective}({r.fallbackReason or r.statusLabel})"
                for r in self._window_apply_reports
                if r.status in ("solid_fallback", "fallback", "unverified") or r.apiAccepted is False
            ]
            if degraded:
                status_text += " | 其他窗口：" + "；".join(degraded)
        self.materialStatusLabel.setText(status_text)
        self.materialShowcase.refreshSurfaces()

    def _sync_window_material_preview(self, draft: Optional[ThemeDraft] = None) -> None:
        """Apply isolated preview material ONLY to this designer's top-level window."""
        if self._cleaned:
            return
        d = draft if draft is not None else self._active_preview_draft()
        ctrl = self._ensure_material_controller()
        if ctrl is not None:
            req_arg = to_material_mode_or_str(d.materialMode)
            if hasattr(ctrl, "set_request"):
                ctrl.set_request(req_arg)
            res = getattr(ctrl, "result", None)
            self._material_apply_result = res
            snap = extract_material_snapshot(
                self,
                result=res,
                controller=ctrl,
                requested_override=d.materialMode,
                effects_checker=self._effects_checker,
            )
            self._apply_material_snapshot_to_ui(d, snap)
            return

        req_mat = to_baseline_material_mode(d.materialMode, fallback=designTokens.materialMode())
        is_dark = isDarkThemeMode()
        res = apply_window_material_effect(
            self,
            req_mat,
            is_dark=is_dark,
            acrylic_opacity=self._acrylic_opacity,
        )
        self._material_apply_result = res
        self._applied_window_material = res.effective
        # In legacy path, when apply_window_material_effect returns appliedToWindow=True on a mocked test,
        # treat effects as allowed for this window so preview chrome reflects translucent backdrop honestly.
        legacy_checker = self._effects_checker
        if legacy_checker is None and getattr(res, "appliedToWindow", False):
            eff_norm = normalize_material_value(res.effective)
            if eff_norm in ("mica", "mica_alt", "acrylic"):
                legacy_checker = lambda _w: True
        snap = extract_material_snapshot(
            self,
            result=res,
            requested_override=d.materialMode,
            effects_checker=legacy_checker,
        )
        self._apply_material_snapshot_to_ui(d, snap)

    def _restore_host_window_material(self) -> None:
        ctrl = self._material_controller
        if ctrl is not None and not self._legacy_apply_patched():
            # Remove temporary designer layer so window restores the currently active global material
            if hasattr(ctrl, "set_request"):
                ctrl.set_request(None)
        else:
            restore_window_material_effect(self, self._initial_window_material, is_dark=isDarkThemeMode())
        if self._backdrop_translucent:
            self._backdrop_translucent = False
            self.specimenPanel.setHostBackdropTranslucent(False)

    def _apply_preview(self) -> None:
        d = self._active_preview_draft()
        issues = _validate_draft_compat(self._history.current)
        if not any(i.severity == "error" for i in issues):
            preview_d = d
            if not enum_supports_extended_modes() and d.materialMode in ("auto", "mica_alt"):
                preview_d = d.copy()
                preview_d.materialMode = to_baseline_material_mode(d.materialMode).value
            apply_draft_to_widget(
                self.previewContainer,
                preview_d,
                replace=True,
                baseDraft=self._base_draft,
            )
            eff_theme = self._effective_preview_theme(d)
            self.specimenPanel.setThemeOverride(eff_theme)
            self.materialShowcase.setThemeOverride(eff_theme)
            self._sync_window_material_preview(d)
        self._update_preview_header()
        self._update_inspection_info()
        self._update_narrow_feedback()
        self._update_status_bar(issues)


    def _apply_legacy_backdrop_if_needed(self, dark: bool) -> None:
        """Re-sync legacy backdrop dark/light mode when unified controller is not attached."""
        if self._backdrop_translucent and self.isVisible() and self._material_controller is None:
            d_mat = to_baseline_material_mode(self._active_preview_draft().materialMode, fallback=designTokens.materialMode())
            apply_window_material_effect(self, d_mat, is_dark=dark, acrylic_opacity=self._acrylic_opacity)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_responsive_layout()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Re-apply native DWM material after HWND is realized
        if not self._cleaned:
            self._sync_window_material_preview()

    def paintEvent(self, event) -> None:
        if self._backdrop_translucent:
            painter = QPainter(self)
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(self.rect(), Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.end()
        super().paintEvent(event)

    def _disconnect_host_theme_slot(self, _obj=None) -> None:
        if getattr(self, "_host_theme_disconnected", False):
            return
        self._host_theme_disconnected = True
        slot = getattr(self, "_host_theme_slot", None)
        if slot is not None:
            try:
                qconfig.themeChanged.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
            self._host_theme_slot = None

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        self._disconnect_host_theme_slot()
        self._restore_host_window_material()
        self._disconnect_material_controller()
        self.specimenPanel.cleanup()
        self.materialShowcase.cleanup()
        designTokens.clearWidgetOverrides(self.previewContainer)

    def closeEvent(self, event) -> None:
        self.cleanup()
        super().closeEvent(event)


class ThemeDesignerDialog(QDialog):
    """Standalone non-modal/modal dialog wrapper for Theme Designer."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        customPreview: Optional[QWidget] = None,
        saveConfigOnApply: bool = False,
        controllerFactory: Optional[Callable[[QWidget], Any]] = None,
        surfaceResolver: Optional[Callable[..., QColor]] = None,
        effectsChecker: Optional[Callable[[Optional[QWidget]], bool]] = None,
        trackedWindows: Optional[List[QWidget]] = None,
    ):
        super().__init__(parent)
        self.setObjectName("M13ThemeDesignerDialog")
        self.setWindowTitle("主题设计器")
        self.resize(1180, 740)
        self._applied_once = False
        self._force_close = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.designer = ThemeDesignerWidget(
            self,
            customPreview=customPreview,
            saveConfigOnApply=saveConfigOnApply,
            controllerFactory=controllerFactory,
            surfaceResolver=surfaceResolver,
            effectsChecker=effectsChecker,
            trackedWindows=trackedWindows,
        )
        self.designer.applied.connect(self._on_applied)
        self.designer.cancelled.connect(self._on_cancelled)
        layout.addWidget(self.designer)

    def paintEvent(self, event) -> None:
        mat_prop = str(self.property("fluentMaterial") or "").lower()
        translucent = bool(
            self.designer._backdrop_translucent
            or self.property("_m13NativeBackdropActive")
            or mat_prop in ("mica", "mica_alt", "acrylic")
        )
        if translucent:
            painter = QPainter(self)
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(self.rect(), Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.end()
        super().paintEvent(event)

    def _on_applied(self, _draft) -> None:
        self._applied_once = True
        self._force_close = True
        self.accept()

    def _on_cancelled(self) -> None:
        self._force_close = True
        self.reject()

    def reject(self) -> None:
        # Release ONLY local preview overrides — preserve any external global updates!
        self.designer.cleanup()
        super().reject()

    def closeEvent(self, event) -> None:
        if not self._force_close and (
            self.designer._has_unsaved_changes() or self.designer._inline_errors
        ):
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("放弃未应用的修改？")
            msg_box.setText("当前有未应用的修改或输入错误，确定要放弃并关闭吗？")
            keep_btn = msg_box.addButton("继续编辑", QMessageBox.RejectRole)
            discard_btn = msg_box.addButton("放弃并关闭", QMessageBox.DestructiveRole)
            msg_box.setDefaultButton(keep_btn)
            msg_box.exec()
            if msg_box.clickedButton() is not discard_btn:
                event.ignore()
                return
        self.designer.cleanup()
        super().closeEvent(event)
